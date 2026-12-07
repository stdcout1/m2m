"""Track S evaluation harness (`m2m sepeval`): does separation help timing below 50 ms?

Subcommands
- `sources`: per (timing source, class), the distance from envelope peak to true attack,
  measured on Tier A with the true stems; written to calibration/timing_source.json and
  removed by m2m.timing_source.refine.
- `separator KEY`: a separator's timing fidelity against the true stems (the brief's "constant
  bias and spread of attack times against true stems, found by comparing onset envelopes of
  separated and true stems"); written to calibration/stems.<key>.json, the bias store entry
  `m2m backends --check` looks for. Also per-stem SDR.
- `matrix`: separator x timing source. Every true event of the dataset is placed by a fixed
  "detector" (the true time plus seeded uniform jitter of +-jitter_ms, so detection plays no
  part) and refined by each cell's timing source on each separator's output. One result file
  per cell in shared/results/S/<separator>+<source>/, plus per-item detail.
- `repeat KEY`: determinism (two fresh runs, identical PCM) and a shift test for segment
  boundaries (the same audio delayed by a non-round offset; event times on the two outputs
  must agree).

Classes are reported by stem for pitched sounds (bass_note, other_note, other_pad) and by
drum class for drums (kick, snare, hihat, tom, cymbal). Pooled metrics exclude the soft
classes (pad, bowed: no sharp attack), which are reported per class only.
"""

from __future__ import annotations

import hashlib
import shutil
import tempfile
import time
from collections import defaultdict
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from m2m import audio as audio_io
from m2m import metrics, stage0
from m2m.jsonio import read_json, sha256_file, utc_now, write_json
from m2m.paths import calibration_dir, results_dir, shared_dir, tier_a_dir
from m2m.pipeline import BackendSpec, Pipeline, git_sha, load_profile
from m2m.stages import STAGE_DIRS, StageInputs, calibration_path, make_backend
from m2m.synth import items_sha256
from m2m.timing_source import BANDS_HZ, SOURCES, BiasTable, EnvelopeBank, bias_label, refine
from m2m.timing_source import DEFAULTS as TS_DEFAULTS
from m2m.timing_source import stem_offsets as ts_stem_offsets
from m2m.validate import result_errors

SONG_CASES = ("song_44", "song_tempo_change", "song_34", "song_swing", "song_pickup", "soft_attack")
CALIBRATION_CASES = ("song_44", "song_tempo_change", "song_34", "song_swing", "song_pickup")
SEPARATORS = ("none", "hpss", "htdemucs_ft", "bs_roformer_sw", "oracle")
SOURCES_FILE = "timing_source.json"
SUBSTEM_FILE = "timing_source.substem.json"  # biases of source `substem` (calibrate_substems)
SOURCES_VERSION = "0.1.0"
DEVICE = "cpu: Intel i7-1260P, torch 6 threads"
STABLE_SPREAD_MS = 1.0


def work_root() -> Path:
    d = shared_dir() / "cache" / "track_s" / "work"
    d.mkdir(parents=True, exist_ok=True)
    return d


def label(stem: str, cls: str) -> str:
    return bias_label(stem, cls)


def is_soft(lab: str) -> bool:
    return lab.split("_")[-1] in metrics.SOFT_CLASSES


def _fmt(x: float | None) -> str:
    return "-" if x is None else f"{x:.2f}"


def tier_a_name() -> str:
    """Tier A's versioned dataset name (tier_a@<generator version>), from its index."""
    return read_json(tier_a_dir() / "index.json")["dataset"]


def load_source_biases() -> BiasTable:
    p = calibration_dir() / SOURCES_FILE
    table = BiasTable.from_json(read_json(p)["biases"]) if p.exists() else BiasTable()
    sub = calibration_dir() / SUBSTEM_FILE
    if sub.exists():
        table.ms["substem"] = dict(read_json(sub)["biases_ms"])
    return table


def stem_offsets(sep_key: str) -> dict[str, float]:
    """A separator's measured per-stem shift (separated minus true), from its calibration.
    `sep_key` is the backend key (a named instance shares its backend's calibration)."""
    return ts_stem_offsets(f"stems.{sep_key}")


# ------------------------------------------------------------------------------------ #
# Items, stems, envelopes
# ------------------------------------------------------------------------------------ #


@dataclass
class Item:
    id: str
    case: str
    variant: str
    truth_path: Path
    truth: dict
    inp: StageInputs
    k_audio: str
    pipe: Pipeline
    mix_bank: EnvelopeBank | None = None


@dataclass
class SepOut:
    key: str
    stems: dict[str, Path]  # stems with energy (what later stages see)
    all_stems: dict[str, Path]
    meta: dict
    wall_s: float | None
    banks: dict[str, EnvelopeBank] = field(default_factory=dict)


def dataset_items(
    dataset: Path, variants: tuple[str, ...], cases: tuple[str, ...] | None
) -> tuple[dict, list[dict]]:
    index = read_json(dataset / "index.json")
    items = [
        i
        for i in index["items"]
        if i["variant"] in variants
        and (cases is None or i["case"] in cases)
        and i.get("kind") != "click"
        and not i.get("excluded")
    ]
    if not items:
        raise ValueError("no dataset items match")
    return index, items


def prepare(dataset: Path, item: dict, root: Path) -> Item:
    truth_path = dataset / item["truth"]
    pipe = Pipeline(load_profile("dsp_only"), root, truth=truth_path)
    src = dataset / item["file"]
    sha = sha256_file(src)
    work = root / sha[:16]
    meta = stage0.run(src, work / STAGE_DIRS["audio"], sha)
    audio = audio_io.load(work / STAGE_DIRS["audio"] / stage0.CANONICAL_NAME)
    inp = StageInputs(
        audio=audio, audio_meta=meta, work_dir=work, truth=pipe.truth, truth_dir=truth_path.parent
    )
    return Item(
        item["id"],
        item["case"],
        item["variant"],
        truth_path,
        pipe.truth,
        inp,
        meta["cache_key"],
        pipe,
    )


def separate(it: Item, sep_key: str, params: dict | None = None, name: str | None = None) -> SepOut:
    inp = replace(it.inp, stems={}, stems_meta=None)
    spec = BackendSpec(sep_key, dict(params or {}), name)
    it.pipe.run_stems(inp, it.k_audio, spec)
    d = inp.work_dir / STAGE_DIRS["stems"] / (name or sep_key)
    manifest = read_json(d / "stage.json")
    all_stems = {n: d / s["file"] for n, s in inp.stems_meta["stems"].items()}
    return SepOut(
        name or sep_key,
        dict(inp.stems),
        all_stems,
        inp.stems_meta,
        manifest.get("info", {}).get("separate_wall_s"),
    )


def mono(path: Path) -> np.ndarray:
    pcm, _ = audio_io.read_pcm16(path)
    return pcm.astype(np.float64).mean(axis=1) / 32768.0


def banks_for(sep: SepOut, sr: int, cfg: dict, which: str = "energy") -> dict[str, EnvelopeBank]:
    stems = sep.stems if which == "energy" else sep.all_stems
    return {n: EnvelopeBank(mono(p), sr, cfg) for n, p in sorted(stems.items())}


def candidates(it: Item, jitter_ms: float, include_soft: bool = True) -> list[dict]:
    """True events with a seeded uniform jitter: the fixed 'detector' of the matrix."""
    sr = it.inp.audio.sample_rate
    seed = int(hashlib.sha256(it.id.encode()).hexdigest()[:8], 16)
    rng = np.random.default_rng(seed)
    out = []
    for e in it.truth["events"]:
        lab = label(e["stem"], e["class"])
        if not include_soft and is_soft(lab):
            continue
        j = int(round(rng.uniform(-jitter_ms, jitter_ms) * sr / 1000.0)) if jitter_ms > 0 else 0
        out.append(
            {
                "truth": int(e["sample"]),
                "start": int(e["sample"]) + j,
                "stem": e["stem"],
                "class": e["class"],
                "label": lab,
            }
        )
    return out


# ------------------------------------------------------------------------------------ #
# sources: envelope bias per (source, class) on true stems
# ------------------------------------------------------------------------------------ #


def calibrate_sources(
    dataset: Path | None = None, cases=CALIBRATION_CASES, write: bool = True, log=print
) -> dict:
    dataset = Path(dataset or tier_a_dir())
    cfg = dict(TS_DEFAULTS)
    _, items = dataset_items(dataset, ("flac",), tuple(cases))
    zero = BiasTable()
    errs: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    per_case: dict[str, dict[str, float]] = defaultdict(dict)
    for item in items:
        it = prepare(dataset, item, work_root())
        sr = it.inp.audio.sample_rate
        sep = separate(it, "oracle")
        mix = EnvelopeBank(it.inp.audio.mono(), sr, cfg)
        banks = banks_for(sep, sr, cfg)
        cands = candidates(it, 0.0, include_soft=False)
        for src in ("mixture_full", "mixture", "stem", "stem_band"):
            case_errs = []
            for c in cands:
                r = refine(c["truth"], c["stem"], c["class"], src, mix, banks, zero, cfg)
                if r.source == "detector":
                    continue
                e = (r.sample - c["truth"]) * 1000.0 / sr
                errs[src][c["label"]].append(e)
                case_errs.append(e)
            per_case[src][it.case] = float(np.median(case_errs)) if case_errs else None
        log(f"  {it.case}: " + ", ".join(f"{s} {per_case[s][it.case]:+.2f}" for s in per_case))
    table = {
        src: {lab: float(np.median(v)) for lab, v in sorted(d.items())} for src, d in errs.items()
    }
    for src, d in errs.items():
        table[src]["*"] = float(np.median([x for v in d.values() for x in v]))
    record = {
        "model_id": "timing_source",
        "version": SOURCES_VERSION,
        "settings": cfg,
        "biases": BiasTable(table, 0.0).to_json(),
        "n": {src: {lab: len(v) for lab, v in d.items()} for src, d in errs.items()},
        "mad_ms": {
            src: {
                lab: float(np.median(np.abs(np.asarray(v) - np.median(v)))) for lab, v in d.items()
            }
            for src, d in errs.items()
        },
        "per_case_median_ms": per_case,
        "dataset": {
            "name": tier_a_name(),
            "cases": list(cases),
            "variant": "flac",
            "stems": "oracle (true)",
        },
        "method": "refine from the true time with no bias; median signed error (peak minus true attack) "
        "per (source, class); '*' pools classes and is the fallback for classes not in Tier A",
        "created_utc": utc_now(),
    }
    if write:
        write_json(calibration_dir() / SOURCES_FILE, record)
    return record


# ------------------------------------------------------------------------------------ #
# separator: fidelity against the true stems (the separator's own timing bias)
# ------------------------------------------------------------------------------------ #


def _sdr(ref: np.ndarray, est: np.ndarray) -> float | None:
    p_ref = float(np.sum(ref**2))
    if p_ref <= 0:
        return None
    return float(10 * np.log10(p_ref / max(float(np.sum((ref - est) ** 2)), 1e-20)))


def _dist(v: list[float]) -> dict:
    if not v:
        return {"n": 0, "median_ms": None}
    a = np.asarray(v)
    med = float(np.median(a))
    dev = np.abs(a - med)
    return {
        "n": len(v),
        "median_ms": med,
        "mean_ms": float(a.mean()),
        "mad_ms": float(np.median(dev)),
        "p95_abs_dev_ms": float(np.percentile(dev, 95)),
        "p99_abs_dev_ms": float(np.percentile(dev, 99)),
        "frac_over_1ms": float(np.mean(np.abs(a) > 1.0)),
        "frac_over_5ms": float(np.mean(np.abs(a) > 5.0)),
    }


def separator_fidelity(
    sep_key: str,
    dataset: Path,
    items: list[dict],
    params: dict | None = None,
    name: str | None = None,
    log=print,
) -> dict:
    cfg = dict(TS_DEFAULTS)
    radius = cfg["window_ms"]
    deltas: dict[str, list[float]] = defaultdict(list)
    by_class: dict[str, list[float]] = defaultdict(list)
    missing: dict[str, int] = defaultdict(int)
    per_case: dict[str, dict] = {}
    sdr: dict[str, list[float]] = defaultdict(list)
    energy: dict[str, dict] = {}
    cost = []
    from m2m import dsp

    for item in items:
        it = prepare(dataset, item, work_root())
        sr = it.inp.audio.sample_rate
        true = separate(it, "oracle")
        est = separate(it, sep_key, params, name)
        if est.wall_s:
            cost.append((est.wall_s, it.inp.audio.duration_s))
        energy[it.id] = {
            n: {k: s[k] for k in ("rel_db", "active_fraction", "energy")}
            for n, s in est.meta["stems"].items()
        }
        case_d: dict[str, list[float]] = defaultdict(list)
        for stem in sorted(set(true.all_stems) & set(est.all_stems)):
            ref, x = mono(true.all_stems[stem]), mono(est.all_stems[stem])
            s = _sdr(ref, x)
            if s is not None:
                sdr[stem].append(s)
            if not np.any(ref):
                continue
            eb_t, eb_s = EnvelopeBank(ref, sr, cfg), EnvelopeBank(x, sr, cfg)
            env_t, env_s = eb_t.envelope(None), eb_s.envelope(None)
            for e in it.truth["events"]:
                lab = label(e["stem"], e["class"])
                if e["stem"] != stem or is_soft(lab):
                    continue
                a = dsp.refine_peak(env_t, e["sample"], radius * sr / 1000)
                b = dsp.refine_peak(env_s, e["sample"], radius * sr / 1000)
                if a is None:
                    continue
                if b is None:
                    missing[stem] += 1
                    continue
                d = (b[0] - a[0]) * 1000.0 / sr
                deltas[stem].append(d)
                by_class[lab].append(d)
                case_d[stem].append(d)
        per_case[it.id] = {s: (float(np.median(v)) if v else None) for s, v in case_d.items()}
        log(
            f"  {it.id}: "
            + ", ".join(f"{s} {np.median(v):+.3f} ms (n={len(v)})" for s, v in case_d.items() if v)
        )
    per_stem = {s: {**_dist(v), "missing": missing[s]} for s, v in deltas.items()}
    drum_case_medians = [c["drums"] for c in per_case.values() if c.get("drums") is not None]
    spread = (max(drum_case_medians) - min(drum_case_medians)) if drum_case_medians else None
    return {
        "per_stem": per_stem,
        "per_class": {k: _dist(v) for k, v in sorted(by_class.items())},
        "per_case_median_ms": per_case,
        "sdr_db": {s: {"mean": float(np.mean(v)), "per_item": v} for s, v in sdr.items()},
        "energy": energy,
        "spread_between_cases_ms": spread,
        "wall_s_per_audio_min": (sum(w for w, _ in cost) / (sum(a for _, a in cost) / 60))
        if cost
        else None,
    }


def calibrate_separator(
    model_id: str,
    dataset: Path | None = None,
    cases=CALIBRATION_CASES,
    params: dict | None = None,
    write: bool = True,
    log=print,
) -> dict:
    stage, key = model_id.split(".", 1)
    assert stage == "stems"
    dataset = Path(dataset or tier_a_dir())
    index, items = dataset_items(dataset, ("flac",), tuple(cases))
    b = make_backend("stems", key, params)
    fid = separator_fidelity(key, dataset, items, params, log=log)
    drums = fid["per_stem"].get("drums", {})
    bias = drums.get("median_ms")
    if bias is None:  # a separator without a drum stem: pool what it has
        pooled = [
            v["median_ms"] for v in fid["per_stem"].values() if v.get("median_ms") is not None
        ]
        bias = float(np.median(pooled)) if pooled else 0.0
    spread = fid["spread_between_cases_ms"] or 0.0
    record = {
        "model_id": model_id,
        "version": b.info.version,
        "bias_ms": float(bias),
        "bias_samples_at_44100": round(float(bias) * 44.1),
        "n": drums.get("n", 0),
        "mad_ms": drums.get("mad_ms"),
        "stable": spread <= STABLE_SPREAD_MS,
        "spread_between_cases_ms": spread,
        **fid,
        "params": params or "defaults",
        "dataset": {
            "name": index["dataset"],
            "generator_version": index.get("generator_version"),
            "cases": list(cases),
            "variant": "flac",
        },
        "method": "per true event: onset-envelope peak (flux n_fft 512, 1 ms hop, +-30 ms around the "
        "true time) on the separated stem minus the same on the true stem; bias_ms is the drum "
        "stem's median, per_stem holds every stem. The envelope's own bias cancels in the difference.",
        "created_utc": utc_now(),
    }
    if write:
        write_json(calibration_path(model_id), record)
    return record


# ------------------------------------------------------------------------------------ #
# matrix
# ------------------------------------------------------------------------------------ #


def _class_stats(errors: dict[str, list[float]]) -> dict[str, float | None]:
    out: dict[str, float | None] = {}
    for lab, v in sorted(errors.items()):
        st = metrics.timing_stats([x for x in v if abs(x) <= 50.0])
        for k, val in st.items():
            out[f"{k}.{lab}"] = val
    return out


def run_matrix(
    dataset: Path,
    variants: tuple[str, ...] = ("flac",),
    cases: tuple[str, ...] | None = None,
    separators: tuple[str, ...] = SEPARATORS,
    sources: tuple[str, ...] = SOURCES,
    jitter_ms: float = 10.0,
    write: bool = True,
    out_root: Path | None = None,
    sep_params: dict[str, tuple[str, dict]] | None = None,
    log=print,
    substem_bases: tuple[str, ...] | None = None,
) -> dict[str, dict]:
    """sep_params: extra separator instances, {instance name: (backend key, params)}.
    substem_bases: the separators whose drum stem DrumSep splits for source `substem`
    (default: every separator in the run; DrumSep is slow)."""
    dataset = Path(dataset)
    index, items = dataset_items(dataset, variants, cases)
    cfg = dict(TS_DEFAULTS)
    biases = load_source_biases()
    sep_params = sep_params or {}
    cells: dict[tuple[str, str], dict] = {}

    def cell(sep, src):
        return cells.setdefault(
            (sep, src),
            {
                "songs": [],
                "clean": [],
                "class_err": defaultdict(list),
                "per_song": [],
                "rows": [],
                "wall": 0.0,
                "refine_s": 0.0,
                "audio_s": 0.0,
                "from_mixture": 0,
                "fallback": 0,
                "n": 0,
                "agree": [],
            },
        )

    raw_songs, raw_clean = [], []
    # Per-item partial results, so a stopped run keeps the items it finished.
    partial_dir = (
        shared_dir()
        / "cache"
        / "track_s"
        / "partial"
        / time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    )
    for item in items:
        it = prepare(dataset, item, work_root())
        sr = it.inp.audio.sample_rate
        mix = EnvelopeBank(it.inp.audio.mono(), sr, cfg)
        cands = candidates(it, jitter_ms)
        truth_events = [{**e, "class": label(e["stem"], e["class"])} for e in it.truth["events"]]
        raw = [{"sample": c["start"], "raw_sample": c["start"], "class": c["label"]} for c in cands]
        raw_songs.append(metrics.events_song(truth_events, raw, sr))
        raw_clean.append(clean_song(truth_events, raw, sr))
        for sep in separators:
            key, params = sep_params.get(sep, (sep, {}))
            out = separate(it, key, params, sep if sep in sep_params else None)
            banks = banks_for(out, sr, cfg)
            offsets = stem_offsets(key) if key not in ("oracle", "none") else {}
            substem_wall = 0.0
            use_sub = (
                "substem" in sources
                and sep not in sep_params
                and key != "none"
                and (substem_bases is None or sep in substem_bases)
            )
            if use_sub:
                subs, substem_wall = drum_substems(it, key, log)
                for name, path in subs.items():
                    banks[f"drums:{name}"] = EnvelopeBank(mono(path), sr, cfg)
            for src in sources:
                if src == "substem" and not use_sub:
                    continue
                if sep == "none" and src not in ("mixture_full", "mixture"):
                    continue
                c = cell(sep, src)
                t0 = time.perf_counter()
                pred, errs = [], defaultdict(list)
                for cd in cands:
                    r = refine(
                        cd["start"], cd["stem"], cd["class"], src, mix, banks, biases, cfg, offsets
                    )
                    pred.append(
                        {"sample": r.sample, "raw_sample": cd["start"], "class": cd["label"]}
                    )
                    errs[cd["label"]].append((r.sample - cd["truth"]) * 1000.0 / sr)
                    c["n"] += 1
                    c["from_mixture"] += r.source in ("mixture", "mixture_full")
                    c["fallback"] += r.source == "detector"
                    if r.agreement_ms is not None:
                        c["agree"].append(r.agreement_ms)
                c["refine_s"] += time.perf_counter() - t0
                song = metrics.events_song(truth_events, pred, sr)
                clean = clean_song(truth_events, pred, sr)
                c["songs"].append(song)
                c["clean"].append(clean)
                for lab, v in errs.items():
                    c["class_err"][lab] += v
                agg = metrics.aggregate_events([clean])
                c["per_song"].append((agg["timing_p95_ms"], agg["f1_5ms"]))
                c["wall"] += (out.wall_s or 0.0) + (substem_wall if src == "substem" else 0.0)
                c["audio_s"] += it.inp.audio.duration_s
                c["rows"].append(
                    {
                        "id": it.id,
                        "f1_5ms": agg["f1_5ms"],
                        "f1_10ms": agg["f1_10ms"],
                        "timing_bias_ms": agg["timing_bias_ms"],
                        "timing_p95_ms": agg["timing_p95_ms"],
                        "timing_p99_ms": agg["timing_p99_ms"],
                        "per_class_median_ms": {
                            lab: float(np.median(v)) for lab, v in errs.items()
                        },
                        "stems_energy": {
                            n: {k: s[k] for k in ("rel_db", "active_fraction", "energy")}
                            for n, s in out.meta.get("stems", {}).items()
                        },
                    }
                )
            log(
                f"  {it.id} {sep}: "
                + ", ".join(
                    f"{src} p95 {_fmt(cells[(sep, src)]['per_song'][-1][0])}"
                    for src in sources
                    if (sep, src) in cells
                    and cells[(sep, src)]["rows"]
                    and cells[(sep, src)]["rows"][-1]["id"] == it.id
                )
            )
        if write:
            done = {
                f"{sep}+{src}": c["rows"][-1]
                for (sep, src), c in sorted(cells.items())
                if c["rows"] and c["rows"][-1]["id"] == it.id
            }
            path = partial_dir / f"{it.id.replace('/', '_')}.json"
            write_json(path, {"dataset": index.get("dataset"), "item": it.id, "cells": done})
            log(f"  partial: {path}")

    results = {}
    raw_m = metrics.aggregate_events(raw_clean, prefix="raw_")
    for (sep, src), c in sorted(cells.items()):
        m: dict[str, float | None] = {}
        m.update(metrics.aggregate_events(c["clean"]))
        allm = metrics.aggregate_events(c["songs"])
        m.update({k: v for k, v in allm.items() if "." in k})  # per class, soft classes included
        m.update(_class_stats(c["class_err"]))
        m.update(raw_m)
        m["gate_timing_p99_ms"] = m.get("timing_p99_ms")
        m["share_timed_by_mixture"] = c["from_mixture"] / c["n"] if c["n"] else None
        m["share_detector_fallback"] = c["fallback"] / c["n"] if c["n"] else None
        if c["agree"]:
            m["hybrid_agreement_ms_median"] = float(np.median(c["agree"]))
        intervals = {}
        for k, idx in (("timing_p95_ms", 0), ("f1_5ms", 1)):
            ci = metrics.bootstrap_ci([v[idx] for v in c["per_song"]])
            if ci:
                intervals[k] = ci
        variant = f"{sep}+{src}"
        key = sep_params.get(sep, (sep, {}))[0]
        b = make_backend("stems", key, sep_params.get(sep, (sep, {}))[1])
        sep_cost = c["wall"] / (c["audio_s"] / 60) if c["audio_s"] else 0.0
        result = {
            "schema": "m2m-bench-result/0.1",
            "track": "S",
            "variant": variant,
            "git_sha": git_sha(),
            "created_utc": utc_now(),
            "dataset": {
                "name": index["dataset"],
                "tier": index.get("tier", "A"),
                "n_items": len(items),
                "items_sha256": items_sha256(i["id"] for i in items),
            },
            "metrics": {k: (None if v is None else float(v)) for k, v in m.items()},
            "intervals": intervals,
            "cost": {
                "wall_s_per_audio_min": sep_cost + c["refine_s"] / (c["audio_s"] / 60),
                "device": DEVICE,
                "peak_rss_mb": None,
                "peak_vram_mb": None,
                "download_mb": None,
            },
            "license_class": b.info.license_class,
            "components": [
                {"name": b.model_id, "version": b.info.version, "license": b.info.license},
                {"name": f"timing_source.{src}", "version": SOURCES_VERSION, "license": "MIT"},
            ],
            "notes": f"Track S matrix cell. Detection fixed: true events + uniform jitter +-{jitter_ms:g} ms "
            f"(seeded per item); timing source '{src}' on separator '{sep}'; refinement flux n_fft "
            f"{cfg['n_fft']}, hop {cfg['hop_ms']} ms, window +-{cfg['window_ms']} ms, per-(source, class) "
            "biases from calibration/timing_source.json, separator shift from calibration/stems.<key>.json. "
            "Pooled metrics exclude soft classes (pad, bowed); per-class keys include them. "
            "Classes: drum classes, and <stem>_<class> for pitched sounds. Cost: separation + refinement.",
        }
        errors = result_errors(result)
        if errors:
            raise RuntimeError(f"{variant}: result does not match the schema: {errors[:5]}")
        if write:
            stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
            path = Path(out_root or results_dir()) / "S" / variant / f"{stamp}_{git_sha()}.json"
            write_json(path, result)
            write_json(
                path.with_name(path.stem + ".items.json"),
                {"result": path.name, "variant": variant, "items": c["rows"]},
            )
            result["_path"] = str(path)
        results[variant] = result
    return results


def _soft_labels(truth_events: list[dict]) -> frozenset[str]:
    return frozenset(e["class"] for e in truth_events if is_soft(e["class"]))


def clean_song(truth_events: list[dict], pred: list[dict], sr: int) -> dict:
    """Pooled-metric counts without soft classes: their truth and their candidates both go
    (metrics.events_song drops only the truth, which would count every soft candidate as a
    false positive)."""
    soft = _soft_labels(truth_events)
    kept = [p for p in pred if p["class"] not in soft]
    return metrics.events_song(truth_events, kept, sr, exclude_classes=soft)


# ------------------------------------------------------------------------------------ #
# repeat: determinism and segment boundaries
# ------------------------------------------------------------------------------------ #


def repeat_check(
    sep_key: str, dataset: Path, case: str, shift_s: float = 1.2345, log=print
) -> dict:
    """Two fresh runs must give identical PCM. Then (unless shift_s is 0) the same audio
    delayed by shift_s: event times measured on its stems, minus the delay, must match the
    undelayed run's (a check on the separator's segment boundaries)."""
    from m2m import dsp

    dataset = Path(dataset)
    cfg = dict(TS_DEFAULTS)
    src = dataset / case / "mix.flac"
    truth = read_json(dataset / case / "truth.chart.json")
    with tempfile.TemporaryDirectory(dir=shared_dir() / "cache") as tmp:
        tmp = Path(tmp)
        runs = []
        for k, delay in enumerate((0, 0, shift_s) if shift_s else (0, 0)):
            d = tmp / f"run{k}"
            pcm, sr = audio_io.read_pcm16(src)
            n_delay = int(round(delay * sr))
            if n_delay:
                pcm = np.concatenate([np.zeros((n_delay, pcm.shape[1]), dtype=pcm.dtype), pcm])
            audio_io.write_flac16(d / "in.flac", pcm, sr)
            meta = stage0.run(d / "in.flac", d / "00_audio")
            audio = audio_io.load(d / "00_audio" / stage0.CANONICAL_NAME)
            inp = StageInputs(audio=audio, audio_meta=meta, work_dir=d)
            b = make_backend("stems", sep_key)
            (d / "stems").mkdir()
            t0 = time.perf_counter()
            files = b.separate(inp, d / "stems")
            wall = time.perf_counter() - t0
            stems = {n: audio_io.read_pcm16(d / "stems" / f)[0] for n, f in files.items()}
            runs.append(
                {"delay": n_delay, "stems": stems, "wall_s": wall, "audio_s": audio.duration_s}
            )
            log(f"  run {k} (delay {n_delay} samples): {wall:.1f} s")
        identical = {
            n: bool(np.array_equal(runs[0]["stems"][n], runs[1]["stems"][n]))
            for n in runs[0]["stems"]
        }
        max_diff = {
            n: int(
                np.max(
                    np.abs(
                        runs[0]["stems"][n].astype(np.int32) - runs[1]["stems"][n].astype(np.int32)
                    )
                )
            )
            for n in runs[0]["stems"]
        }
        shift = {}
        nd = runs[2]["delay"] if len(runs) > 2 else 0
        for n, a in runs[0]["stems"].items() if len(runs) > 2 else ():
            b2 = runs[2]["stems"][n][nd : nd + a.shape[0]]
            xa, xb = a.astype(np.float64).mean(1) / 32768, b2.astype(np.float64).mean(1) / 32768
            if not np.any(xa):
                continue
            diff_db = 10 * np.log10(max(np.sum((xa - xb) ** 2), 1e-20) / max(np.sum(xa**2), 1e-20))
            ea = EnvelopeBank(xa, sr, cfg).envelope(None)
            eb = EnvelopeBank(xb, sr, cfg).envelope(None)
            d_ms = []
            for e in truth["events"]:
                if e["stem"] != n or is_soft(label(e["stem"], e["class"])):
                    continue
                pa = dsp.refine_peak(ea, e["sample"], cfg["window_ms"] * sr / 1000)
                pb = dsp.refine_peak(eb, e["sample"], cfg["window_ms"] * sr / 1000)
                if pa and pb:
                    d_ms.append((pb[0] - pa[0]) * 1000 / sr)
            shift[n] = {
                "residual_energy_db": float(diff_db),
                **(
                    {"events": _dist(d_ms), "max_abs_ms": float(np.max(np.abs(d_ms)))}
                    if d_ms
                    else {}
                ),
            }
    return {
        "separator": sep_key,
        "case": case,
        "deterministic": all(identical.values()),
        "identical_per_stem": identical,
        "max_abs_diff_int16": max_diff,
        "shift_s": shift_s,
        "shift_test": shift,
        "wall_s_per_audio_min": float(np.mean([r["wall_s"] / (r["audio_s"] / 60) for r in runs])),
        "created_utc": utc_now(),
    }


def write_diagnostic(name: str, doc: dict) -> Path:
    path = results_dir() / "S" / "diagnostics" / f"{name}.json"
    write_json(path, doc)
    return path


def clear_work() -> None:
    shutil.rmtree(work_root(), ignore_errors=True)


# ------------------------------------------------------------------------------------ #
# summary tables for the report
# ------------------------------------------------------------------------------------ #

SUMMARY_KEYS = (
    "timing_bias_ms",
    "timing_mad_ms",
    "timing_p95_ms",
    "timing_p99_ms",
    "f1_5ms",
    "f1_10ms",
    "f1_20ms",
    "f1_50ms",
)
CLASS_KEYS = ("kick", "snare", "hihat", "tom", "cymbal", "bass_note", "other_note")


def latest_results(dataset_name: str, items_sha: str | None = None) -> dict[str, dict]:
    """Latest track S result per variant on one dataset (and item list, when given)."""
    from m2m.leaderboard import load_results

    out: dict[str, tuple[str, dict]] = {}
    for path, doc in load_results(results_dir() / "S"):
        ds = doc["dataset"]
        if ds["name"] != dataset_name or (items_sha and ds["items_sha256"] != items_sha):
            continue
        # The filename stamp, not created_utc: result files written before main's fb889d6
        # carry a created_utc pinned to 1980 by the Nix shell's SOURCE_DATE_EPOCH.
        prev = out.get(doc["variant"])
        if prev is None or Path(path).name >= prev[0]:
            out[doc["variant"]] = (Path(path).name, {**doc, "_path": str(path)})
    return {k: v[1] for k, v in sorted(out.items())}


def _result_name(r: dict) -> str:
    """A result file's path under shared/results, for citing it in a report."""
    p = Path(r["_path"])
    try:
        return str(p.relative_to(results_dir()))
    except ValueError:
        return p.name


def summary_markdown(dataset_name: str, items_sha: str | None = None) -> str:
    res = latest_results(dataset_name, items_sha)
    if not res:
        return f"(no track S results for {dataset_name})\n"
    shas = {r["dataset"]["items_sha256"] for r in res.values()}
    lines = [f"Dataset `{dataset_name}`, item lists {', '.join(s[:12] for s in sorted(shas))}.", ""]
    head = "| cell | " + " | ".join(SUMMARY_KEYS) + " | sep cost s/min | result file |"
    lines += [head, "|" + "---|" * (len(SUMMARY_KEYS) + 3)]
    for v, r in res.items():
        m = r["metrics"]
        cells = [
            "-" if m.get(k) is None else f"{m[k]:.3f}" if k.startswith("f1") else f"{m[k]:.2f}"
            for k in SUMMARY_KEYS
        ]
        lines.append(
            f"| {v} | "
            + " | ".join(cells)
            + f" | {r['cost']['wall_s_per_audio_min']:.1f} | `{_result_name(r)}` |"
        )
    lines += ["", "timing_p95_ms per class (bias removed per class):", ""]
    present = [
        c for c in CLASS_KEYS if any(f"timing_p95_ms.{c}" in r["metrics"] for r in res.values())
    ]
    lines += ["| cell | " + " | ".join(present) + " |", "|" + "---|" * (len(present) + 1)]
    for v, r in res.items():
        m = r["metrics"]
        vals = [m.get(f"timing_p95_ms.{c}") for c in present]
        lines.append(
            f"| {v} | " + " | ".join("-" if x is None else f"{x:.2f}" for x in vals) + " |"
        )
    lines += ["", "f1_5ms per class:", ""]
    lines += ["| cell | " + " | ".join(present) + " |", "|" + "---|" * (len(present) + 1)]
    for v, r in res.items():
        m = r["metrics"]
        vals = [m.get(f"f1_5ms.{c}") for c in present]
        lines.append(
            f"| {v} | " + " | ".join("-" if x is None else f"{x:.3f}" for x in vals) + " |"
        )
    return "\n".join(lines) + "\n"


# ------------------------------------------------------------------------------------ #
# Tier C: real songs, no truth
# ------------------------------------------------------------------------------------ #


def tier_c(song: Path, separators: tuple[str, ...], log=print) -> dict:
    """Qualitative checks on a real song (no ground truth; no audio leaves shared/).

    Separators run one at a time (each under the heavy-job lock; stems are cached, so a stop
    loses only the separator in flight). Per separator: cost and every stem's energy record.
    Then per (separator, stem, flagged or not): spectral-flux onsets detected on that stem
    (events.flux, its bias removed); for each onset, the stem's peak and the full-band
    mixture's peak (each corrected by its timing-source bias for that stem), and the peak on
    every other separator's stem of the same name. Agreement between two separators bounds
    the timing noise either adds; agreement with the mixture shows how often `hybrid` would
    take the mixture, and where a stem's peak cannot be trusted."""
    from m2m import dsp
    from m2m.timing_source import bias_label

    cfg = dict(TS_DEFAULTS)
    biases = load_source_biases()
    song = Path(song)
    pipe = Pipeline(load_profile("dsp_only"), work_root())
    sha = sha256_file(song)
    work = work_root() / sha[:16]
    meta = stage0.run(song, work / STAGE_DIRS["audio"], sha)
    audio = audio_io.load(work / STAGE_DIRS["audio"] / stage0.CANONICAL_NAME)
    sr = audio.sample_rate
    inp = StageInputs(audio=audio, audio_meta=meta, work_dir=work)
    it = Item(song.name, song.stem, "source", song, {"events": []}, inp, meta["cache_key"], pipe)
    mix = EnvelopeBank(audio.mono(), sr, cfg).envelope(None)
    radius = cfg["window_ms"] * sr / 1000
    report: dict = {"song_id": sha[:16], "sample_rate": sr, "duration_s": audio.duration_s}
    report["loudness"] = meta.get("loudness")
    outs: dict[str, SepOut] = {}
    envs: dict[tuple[str, str], dsp.Envelope] = {}
    for key in separators:
        out = separate(it, key)
        outs[key] = out
        report.setdefault("separators", {})[key] = {
            "wall_s_per_audio_min": (out.wall_s / (audio.duration_s / 60)) if out.wall_s else None,
            "stems": {
                n: {k: s[k] for k in ("rms_dbfs", "rel_db", "active_fraction", "energy")}
                for n, s in out.meta["stems"].items()
            },
            "separator": {k: v for k, v in out.meta.get("separator", {}).items() if k != "runner"},
        }
        for n, path in out.all_stems.items():  # flagged stems too: the flags are on trial
            envs[(key, n)] = EnvelopeBank(mono(path), sr, cfg).envelope(None)
        log(f"  {key}: {report['separators'][key]['stems']}")

    def agree(v: list[float]) -> dict:
        a = np.abs(np.asarray(v))
        return {f"within_{t}ms": float(np.mean(a <= t)) if len(a) else None for t in (1, 3, 5, 10)}

    for (key, n), env in envs.items():
        lab = "onset" if n == "drums" else bias_label(n, "note")  # drums: the pooled bias
        b_stem = biases.get("stem", lab) * sr / 1000
        b_mix = biases.get("mixture_full", lab) * sr / 1000
        vs_mix, vs_other = [], defaultdict(list)
        n_onsets = n_peak = 0
        for s0 in _flux_onsets(mono(outs[key].all_stems[n]), sr):
            n_onsets += 1
            a = dsp.refine_peak(env, s0 + b_stem, radius)
            if a is None:
                continue
            n_peak += 1
            t = a[0] - b_stem
            m = dsp.refine_peak(mix, s0 + b_mix, radius)
            if m is not None:
                vs_mix.append((m[0] - b_mix - t) * 1000 / sr)
            for other in separators:
                if other != key and (other, n) in envs:
                    o = dsp.refine_peak(envs[(other, n)], s0 + b_stem, radius)
                    if o is not None:
                        vs_other[other].append((o[0] - b_stem - t) * 1000 / sr)
        report.setdefault("stem_onsets", {}).setdefault(key, {})[n] = {
            "energy": bool(outs[key].meta["stems"][n]["energy"]),
            "onsets": n_onsets,
            "with_peak": n_peak,
            "onsets_per_s": n_onsets / audio.duration_s,
            "mixture_minus_stem_ms": _dist(vs_mix),
            "mixture_agreement": agree(vs_mix),
            "other_separator_minus_this_ms": {o: _dist(v) for o, v in vs_other.items()},
            "other_separator_agreement": {o: agree(v) for o, v in vs_other.items()},
        }
        log(
            f"  {key}/{n}: {n_onsets} onsets, mixture within 3 ms "
            f"{report['stem_onsets'][key][n]['mixture_agreement']['within_3ms']}"
        )
    report["created_utc"] = utc_now()
    return report


# ------------------------------------------------------------------------------------ #
# matrix with a real detector: spectral flux on the stem (or the mixture)
# ------------------------------------------------------------------------------------ #

DETECTOR_GROUPS = ("drums", "bass")


DETECTOR_MERGE_MS = 5.0


def _flux_onsets(x: np.ndarray, sr: int, band_hz: tuple[float, float] | None = None) -> list[int]:
    """events.flux's detector with its calibrated bias removed (its default parameters),
    optionally on one band of the signal (the bias was measured full band; refinement
    re-times every onset within +-30 ms, so a band's different peak lag does not matter)."""
    from m2m import dsp
    from m2m.backends.events_flux import FluxOnsets
    from m2m.stages import load_bias
    from m2m.timing_source import band_bins

    p = FluxOnsets().params
    hop = max(1, round(sr * p["hop_ms"] / 1000.0))
    env = dsp.spectral_flux(x, p["n_fft"], hop, band=band_bins(band_hz, p["n_fft"], sr))
    peaks = dsp.pick_peaks(
        env,
        min_distance=max(1, round(p["min_distance_ms"] * sr / 1000 / hop)),
        mean_radius=max(1, round(p["mean_radius_ms"] * sr / 1000 / hop)),
        rel_threshold=p["rel_threshold"],
    )
    bias = load_bias("events.flux", FluxOnsets.info.version).samples(sr)
    return [int(round(float(env.sample_of(pk.frame)))) - bias for pk in peaks]


def onset_truth(events: list[dict], stem: str, sr: int) -> list[dict]:
    """One stem's true onsets for a class-agnostic detector: hits within DETECTOR_MERGE_MS of
    an earlier one (a kick and a hi-hat together) are one onset, at the earliest hit."""
    out: list[dict] = []
    merge = DETECTOR_MERGE_MS * sr / 1000.0
    for s in sorted(e["sample"] for e in events if e["stem"] == stem):
        if out and s - out[-1]["first"] <= merge:
            continue
        out.append({"sample": s, "class": stem, "first": s})
    return [{"sample": o["sample"], "class": o["class"]} for o in out]


def run_detector_matrix(
    dataset: Path,
    variants: tuple[str, ...] = ("flac",),
    cases: tuple[str, ...] | None = None,
    separators: tuple[str, ...] = SEPARATORS,
    sources: tuple[str, ...] = ("mixture_full", "stem", "hybrid"),
    write: bool = True,
    log=print,
) -> dict[str, dict]:
    """events.flux on each separator's drum and bass stems (`none`: on the mixture, the bass
    on its BANDS_HZ band), each group matched class-agnostically against that stem's true
    onsets (onset_truth). Shows detection on a stem against detection on the mixture, then
    each timing source on the detected events."""
    dataset = Path(dataset)
    index, items = dataset_items(dataset, variants, cases)
    cfg = dict(TS_DEFAULTS)
    biases = load_source_biases()
    cells: dict[tuple[str, str], dict] = {}
    for item in items:
        it = prepare(dataset, item, work_root())
        sr = it.inp.audio.sample_rate
        mix = EnvelopeBank(it.inp.audio.mono(), sr, cfg)
        mix_onsets = {
            g: _flux_onsets(it.inp.audio.mono(), sr, BANDS_HZ[f"stem:{g}"]) for g in DETECTOR_GROUPS
        }
        for sep in separators:
            out = separate(it, sep)
            banks = banks_for(out, sr, cfg)
            offsets = stem_offsets(sep) if sep not in ("oracle", "none") else {}
            for group in DETECTOR_GROUPS:
                truth = onset_truth(it.truth["events"], group, sr)
                if not truth:
                    continue
                if sep == "none":
                    starts = mix_onsets[group]
                elif group in out.stems:
                    starts = _flux_onsets(mono(out.stems[group]), sr)
                else:
                    continue  # no stem with energy: nothing to detect on
                for src in sources:
                    if sep == "none" and src != "mixture_full":
                        continue
                    c = cells.setdefault(
                        (sep, src),
                        {"songs": [], "rows": [], "n": 0, "group_err": defaultdict(list)},
                    )
                    pred = []
                    cls = "onset" if group == "drums" else "note"
                    for s in starts:
                        r = refine(s, group, cls, src, mix, banks, biases, cfg, offsets)
                        pred.append({"sample": r.sample, "raw_sample": s, "class": group})
                    song = metrics.events_song(truth, pred, sr)
                    c["songs"].append(song)
                    c["group_err"][group] += song["errors_ms"]
                    agg = metrics.aggregate_events([song])
                    c["rows"].append(
                        {
                            "id": it.id,
                            "group": group,
                            "n_pred": len(pred),
                            "n_true": len(truth),
                            **{
                                k: agg[k] for k in ("f1_5ms", "f1_10ms", "f1_50ms", "timing_p95_ms")
                            },
                        }
                    )
        log(f"  {it.id}: done")
    results = {}
    for (sep, src), c in sorted(cells.items()):
        m = metrics.aggregate_events(c["songs"])
        for group, errs in c["group_err"].items():
            for k, v in metrics.timing_stats(errs).items():
                m[f"{k}.{group}"] = v
        variant = f"{sep}+{src}+flux"
        b = make_backend("stems", sep)
        result = {
            "schema": "m2m-bench-result/0.1",
            "track": "S",
            "variant": variant,
            "git_sha": git_sha(),
            "created_utc": utc_now(),
            "dataset": {
                "name": index["dataset"],
                "tier": index.get("tier", "A"),
                "n_items": len(items),
                "items_sha256": items_sha256(i["id"] for i in items),
            },
            "metrics": {k: (None if v is None else float(v)) for k, v in m.items()},
            "cost": {
                "wall_s_per_audio_min": 0.0,
                "device": DEVICE,
                "peak_rss_mb": None,
                "peak_vram_mb": None,
                "download_mb": None,
            },
            "license_class": b.info.license_class,
            "components": [
                {"name": b.model_id, "version": b.info.version, "license": b.info.license},
                {"name": "events.flux", "version": "0.1.0", "license": "MIT"},
                {"name": f"timing_source.{src}", "version": SOURCES_VERSION, "license": "MIT"},
            ],
            "notes": "Track S matrix with a real detector: events.flux (calibrated bias removed) on the "
            "separator's drum and bass stems ('none': on the mixture, full band for drums, "
            f"30-400 Hz for bass), refined by timing source '{src}'; per-class keys are the groups "
            "drums and bass, each matched class-agnostically against that stem's true onsets "
            f"(hits within {DETECTOR_MERGE_MS:g} ms merged to the earliest), so detections of other "
            "instruments count as false positives. Separation cost is in the oracle-candidate "
            "cells of the same separator.",
        }
        errors = result_errors(result)
        if errors:
            raise RuntimeError(f"{variant}: {errors[:5]}")
        if write:
            stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
            path = results_dir() / "S" / variant / f"{stamp}_{git_sha()}.json"
            write_json(path, result)
            write_json(
                path.with_name(path.stem + ".items.json"),
                {"result": path.name, "variant": variant, "items": c["rows"]},
            )
            result["_path"] = str(path)
        results[variant] = result
    return results


# ------------------------------------------------------------------------------------ #
# drum sub-stems (MDX23C DrumSep): a timing signal only
# ------------------------------------------------------------------------------------ #

DRUMSEP_CKPT = "MDX23C-DrumSep-aufr33-jarredou.ckpt"


def _drumsep_class():
    from m2m.backends.stems_audio_separator import AudioSeparatorStems, model_dir
    from m2m.stages import BackendInfo

    class DrumSepStems(AudioSeparatorStems):
        """MDX23C DrumSep on a drum stem: kick, snare, toms, hh, ride, crash. Not registered:
        the chart's stem vocabulary (spec/FORMAT.md) has no drum sub-stems, so here they
        are only a timing signal (timing source `substem`). Input is not loudness-normalised
        (a drum stem has no loudness of its own in stage 0)."""

        key = "drumsep_mdx23c"
        model_filename = DRUMSEP_CKPT
        stem_map = {}
        defaults = {**AudioSeparatorStems.defaults, "input_lufs": None}
        info = BackendInfo(
            name="MDX23C DrumSep (aufr33, jarredou) via audio-separator 0.49.1",
            version="0.1.0",
            role="drum sub-stems (kick, snare, toms, hh, ride, crash); timing signal only",
            license="unverified",
            license_class="unverified",
            environment="shared/envs/audio-separator",
            measures_time=True,
            notes="Listed by audio-separator as 'MDX23C DrumSep by aufr33-jarredou'; no licence "
            "stated where it is published; training data undisclosed.",
        )

        def weight_files(self) -> list[Path]:
            return [model_dir() / DRUMSEP_CKPT, model_dir() / "config_drumsep_mdx23c.yaml"]

    return DrumSepStems


def drum_substems(it: Item, base: str, log=print) -> tuple[dict[str, Path], float]:
    """DrumSep on `base`'s drum stem (cached next to it). Returns ({sub-stem: flac}, the
    DrumSep wall time when it ran now, else its recorded one). `cymbals` = ride + crash."""
    from m2m import separation
    from m2m.backends.stems_audio_separator import MODEL_RATE

    cls = _drumsep_class()
    out = separate(it, base)
    src = out.stems.get("drums")  # a drum stem the energy flags removed has nothing to split
    if src is None:
        log(f"    drumsep skipped: {base} has no drum stem with energy")
        return {}, 0.0
    d = it.inp.work_dir / STAGE_DIRS["stems"] / base / "drumsep"
    done = d / "substems.json"
    drums_sha = sha256_file(src)
    if done.exists():
        meta = read_json(done)
        if meta.get("drums_sha256") == drums_sha and meta.get("version") == cls.info.version:
            return {k: d / v for k, v in meta["files"].items()}, float(meta["wall_s"])
    d.mkdir(parents=True, exist_ok=True)
    pcm, sr = audio_io.read_pcm16(src)
    x = pcm.astype(np.float64) / 32768.0
    if x.shape[1] == 1:
        x = np.repeat(x, 2, axis=1)
    b = cls()
    work = Path(tempfile.mkdtemp(prefix="sep-", dir=shared_dir() / "cache"))
    try:
        raw, result = b.run_model(separation.resample(x, sr, MODEL_RATE), work)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    files, ys = {}, {}
    for k, arr in sorted(raw.items()):
        name = k.lower()
        ys[name] = separation.resample(arr.astype(np.float64), MODEL_RATE, sr, n_out=len(x))
    if "ride" in ys and "crash" in ys:
        ys["cymbals"] = ys["ride"] + ys["crash"]
    for name, y in ys.items():
        audio_io.write_flac16(d / f"{name}.flac", y, sr)
        files[name] = f"{name}.flac"
    meta = {
        "version": cls.info.version,
        "base": base,
        "drums_sha256": drums_sha,
        "files": files,
        "wall_s": float(result["wall_s"]),
        "runner": result,
    }
    write_json(done, meta)
    log(f"    drumsep on {base} drums: {result['wall_s']:.0f} s")
    return {k: d / v for k, v in files.items()}, float(result["wall_s"])


def calibrate_substems(
    cases: tuple[str, ...] = CALIBRATION_CASES, write: bool = True, log=print
) -> dict:
    """Bias of source `substem` per drum class: DrumSep on the true drum stem, refined from the
    true time with no bias, median of (peak - true attack). Tier A song cases, flac."""
    from m2m.timing_source import SUBSTEM_OF, substem_key

    cfg = dict(TS_DEFAULTS)
    _, items = dataset_items(tier_a_dir(), ("flac",), cases)
    errs: dict[str, list[float]] = defaultdict(list)
    per_case: dict[str, dict[str, float]] = {}
    missing: dict[str, int] = defaultdict(int)
    zero = BiasTable()
    for item in items:
        it = prepare(tier_a_dir(), item, work_root())
        sr = it.inp.audio.sample_rate
        subs, _ = drum_substems(it, "oracle", log)
        banks = {f"drums:{n}": EnvelopeBank(mono(p), sr, cfg) for n, p in subs.items()}
        mix = EnvelopeBank(it.inp.audio.mono(), sr, cfg)
        case_errs: dict[str, list[float]] = defaultdict(list)
        for e in it.truth["events"]:
            if e["stem"] != "drums" or e["class"] not in SUBSTEM_OF:
                continue
            if substem_key("drums", e["class"]) not in banks:
                missing[e["class"]] += 1
                continue
            r = refine(e["sample"], "drums", e["class"], "substem", mix, banks, zero, cfg)
            if r.source != "substem":
                missing[e["class"]] += 1
                continue
            d_ms = (r.sample - e["sample"]) * 1000.0 / sr
            errs[e["class"]].append(d_ms)
            case_errs[e["class"]].append(d_ms)
        per_case[it.id] = {c: float(np.median(v)) for c, v in case_errs.items()}
        log(
            f"  {it.id}: "
            + ", ".join(f"{c} {np.median(v):+.2f}" for c, v in sorted(case_errs.items()))
        )
    pooled = [x for v in errs.values() for x in v]
    biases = {c: float(np.median(v)) for c, v in errs.items()}
    biases["*"] = float(np.median(pooled)) if pooled else 0.0
    rec = {
        "model_id": "timing_source.substem",
        "drumsep": _drumsep_class().info.version,
        "settings": cfg,
        "biases_ms": biases,
        "n": {c: len(v) for c, v in errs.items()},
        "mad_ms": {
            c: float(np.median(np.abs(np.asarray(v) - np.median(v)))) for c, v in errs.items()
        },
        "p95_abs_dev_ms": {
            c: float(np.percentile(np.abs(np.asarray(v) - np.median(v)), 95))
            for c, v in errs.items()
        },
        "missing": dict(missing),
        "per_case_median_ms": per_case,
        "dataset": {
            "name": tier_a_name(),
            "cases": list(cases),
            "variant": "flac",
            "stems": "DrumSep on the true drum stem",
        },
        "method": "DrumSep (MDX23C) on the true drum stem; each drum event refined from its true time on its own "
        "sub-stem (kick, snare, hh, toms, ride+crash) with no bias; median of (peak - true attack) per class",
        "created_utc": utc_now(),
    }
    if write:
        write_json(calibration_dir() / SUBSTEM_FILE, rec)
    return rec
