"""Track R: structure metrics, the structure benchmark and tempo-map perturbations.

bench/BENCHMARK.md names no structure metric, so this module fixes them (track R brief,
"Measurements"). Everything is compared in the sample domain, so a prediction made on a
different (perturbed or estimated) tempo map is still scored against the truth bar grid.

Boundaries (internal section starts only; the song's first start and last end are trimmed,
as mir_eval does). A predicted boundary matches a true one, one to one, when it lies within
the tolerance:

  boundary_{p,r,f}_bar0   within half a true bar: the same bar line (bar resolution)
  boundary_{p,r,f}_bar1   within one and a half true bars: off by at most one bar
  boundary_{p,r,f}_0.5s   within 0.5 s (the MSA literature's HR.5F)
  boundary_{p,r,f}_3s     within 3 s (HR3F)

Repeats, per true bar (the predicted section is the one containing the bar's midpoint):

  repeat_pair_{p,r,f}     pairwise clustering F over pairs of bars: two bars are "the same"
                          when their sections share a repeat cluster (a section without one
                          is its own cluster). Same as mir_eval.segment.pairwise at bar rate.
  repeat_aligned_{p,r,f}  the selector's question: pairs of bars that are the same material
                          at the same position, i.e. same repeat cluster and the same bar
                          offset from their section starts, with the cluster occurring in
                          at least two sections. This is what pattern reuse would copy.

Labels and intensity, per true bar:

  label_acc               exact label match
  peak_{p,r,f}            bars labelled chorus or drop, against true chorus/drop bars
  intensity_spearman      rank correlation of section intensity across bars
  intensity_mae           mean absolute difference of intensity (both are 0-1 within song)

  n_sections_ratio        predicted sections inside the true span / true sections

Song-level means are reported; a metric a song cannot define (no true repeats, constant
intensity) is skipped for that song.
"""

from __future__ import annotations

import copy
import resource
import time
from datetime import UTC, datetime
from fractions import Fraction
from pathlib import Path

import numpy as np

from m2m.jsonio import read_json, utc_now, write_json
from m2m.paths import results_dir, shared_dir, tier_a_dir
from m2m.timebase import BarGrid, TempoMap, beat_to_fraction, fraction_to_beat

PEAK_LABELS = ("chorus", "drop")
PERTURBATIONS = ("shift_beat", "wrong_meter", "double_tempo", "half_tempo")


# ------------------------------------------------------------------------------------ #
# Per-song metrics
# ------------------------------------------------------------------------------------ #


def _spans(sections: list[dict], tm: TempoMap) -> list[tuple[int, int]]:
    return [
        (
            tm.grid_sample(beat_to_fraction(s["start_beat"])),
            tm.grid_sample(beat_to_fraction(s["end_beat"])),
        )
        for s in sections
    ]


def _match(ref: np.ndarray, est: np.ndarray, window: float) -> int:
    """Size of a maximum one-to-one matching of |ref - est| <= window (sorted inputs)."""
    if len(ref) == 0 or len(est) == 0:
        return 0
    import mir_eval

    return len(mir_eval.util.match_events(ref, est, window))


def _prf(hits: int, n_est: int, n_ref: int) -> tuple[float | None, float | None, float | None]:
    """P, R, F; F is 0 when either side is non-empty and nothing matches, None when both
    are empty (a song with no true and no predicted items says nothing)."""
    p = hits / n_est if n_est else None
    r = hits / n_ref if n_ref else None
    if not n_est and not n_ref:
        f = None
    elif hits == 0:
        f = 0.0
    else:
        f = 2 * p * r / (p + r)
    return p, r, f


def _pairs_prf(true_keys: list, pred_keys: list) -> tuple[float | None, ...]:
    """Pairwise P/R/F of 'same key' relations; None keys never pair."""
    n = len(true_keys)
    ids: dict = {}
    t = np.array([ids.setdefault(k, len(ids)) for k in true_keys])
    p = np.array([ids.setdefault(("pred", k), len(ids)) for k in pred_keys])
    tv = np.array([k is not None for k in true_keys])
    pv = np.array([k is not None for k in pred_keys])
    iu = np.triu_indices(n, 1)
    same_t = (t[:, None] == t[None, :]) & tv[:, None] & tv[None, :]
    same_p = (p[:, None] == p[None, :]) & pv[:, None] & pv[None, :]
    st, sp = same_t[iu], same_p[iu]
    return _prf(int((st & sp).sum()), int(sp.sum()), int(st.sum()))


def true_bars(truth: dict) -> list[dict]:
    """One row per bar inside the true sections: span, section index, cluster, label."""
    tm = TempoMap(truth["tempo_map"]["anchors"])
    grid = BarGrid(truth["tempo_map"]["time_signatures"])
    rows = []
    for si, s in enumerate(truth["sections"]):
        a, b = beat_to_fraction(s["start_beat"]), beat_to_fraction(s["end_beat"])
        lines = grid.bar_lines(a, b)
        for k in range(len(lines) - 1):
            s0, s1 = tm.grid_sample(lines[k]), tm.grid_sample(lines[k + 1])
            rows.append(
                {
                    "start": s0,
                    "end": s1,
                    "mid": (s0 + s1) // 2,
                    "section": si,
                    "offset": k,
                    "cluster": s.get("repeat_cluster"),
                    "label": s["label"],
                    "intensity": s.get("intensity"),
                }
            )
    return rows


def _cluster_key(s: dict, si: int):
    c = s.get("repeat_cluster")
    return ("c", c) if c is not None else ("u", si)


def structure_song(truth: dict, pred: dict, sample_rate: int) -> dict:
    """Metrics of one predicted chart (tempo_map + sections) against one truth chart."""
    tt = TempoMap(truth["tempo_map"]["anchors"])
    tp = TempoMap(pred["tempo_map"]["anchors"])
    pgrid = BarGrid(pred["tempo_map"]["time_signatures"])
    tsec, psec = truth["sections"], pred["sections"]
    out: dict[str, float | None] = {}
    if not tsec:
        return out
    bars = true_bars(truth)
    bar_len = float(np.median([b["end"] - b["start"] for b in bars]))
    t_start, t_end = _spans(tsec[:1], tt)[0][0], _spans(tsec[-1:], tt)[0][1]

    # Boundaries
    t_b = np.array([s for s, _ in _spans(tsec, tt)[1:]], dtype=float)
    p_spans = _spans(psec, tp)
    p_b = np.array(
        [s for s, _ in p_spans[1:] if t_start + 0.5 * bar_len < s < t_end - 0.5 * bar_len],
        dtype=float,
    )
    for name, window in (
        ("bar0", 0.5 * bar_len),
        ("bar1", 1.5 * bar_len),
        ("0.5s", 0.5 * sample_rate),
        ("3s", 3.0 * sample_rate),
    ):
        p, r, f = _prf(_match(t_b, p_b, window), len(p_b), len(t_b))
        out[f"boundary_p_{name}"], out[f"boundary_r_{name}"], out[f"boundary_f_{name}"] = p, r, f
    n_pred_inside = sum(1 for a, b in p_spans if b > t_start and a < t_end)
    out["n_sections_ratio"] = n_pred_inside / len(tsec)

    # Per true bar: the predicted section containing its midpoint
    def pred_at(sample: int) -> int | None:
        for i, (a, b) in enumerate(p_spans):
            if a <= sample < b:
                return i
        return None

    p_idx = [pred_at(b["mid"]) for b in bars]
    t_clu = [_cluster_key(tsec[b["section"]], b["section"]) for b in bars]
    p_clu = [None if i is None else _cluster_key(psec[i], i) for i in p_idx]
    out["repeat_pair_p"], out["repeat_pair_r"], out["repeat_pair_f"] = _pairs_prf(t_clu, p_clu)

    t_counts: dict = {}
    for s in tsec:
        if s.get("repeat_cluster") is not None:
            t_counts[s["repeat_cluster"]] = t_counts.get(s["repeat_cluster"], 0) + 1
    p_counts: dict = {}
    for s in psec:
        if s.get("repeat_cluster") is not None:
            p_counts[s["repeat_cluster"]] = p_counts.get(s["repeat_cluster"], 0) + 1
    t_al = [
        (b["cluster"], b["offset"]) if t_counts.get(b["cluster"], 0) >= 2 else None for b in bars
    ]
    p_al = []
    for b, i in zip(bars, p_idx, strict=True):
        if i is None or p_counts.get(psec[i].get("repeat_cluster"), 0) < 2:
            p_al.append(None)
            continue
        start = beat_to_fraction(psec[i]["start_beat"])
        mid_beat = tp.beat_exact(b["mid"])
        offset = len(pgrid.bar_lines(start, mid_beat)) - 1
        p_al.append((psec[i]["repeat_cluster"], offset))
    if any(k is not None for k in t_al):
        a = _pairs_prf(t_al, p_al)
        out["repeat_aligned_p"], out["repeat_aligned_r"], out["repeat_aligned_f"] = a
    else:
        out["repeat_aligned_p"] = out["repeat_aligned_r"] = out["repeat_aligned_f"] = None

    # Labels
    t_lab = [b["label"] for b in bars]
    p_lab = [None if i is None else psec[i]["label"] for i in p_idx]
    out["label_acc"] = float(np.mean([a == b for a, b in zip(t_lab, p_lab, strict=True)]))
    t_pk = np.array([lab in PEAK_LABELS for lab in t_lab])
    p_pk = np.array([lab in PEAK_LABELS for lab in p_lab])
    p, r, f = _prf(int((t_pk & p_pk).sum()), int(p_pk.sum()), int(t_pk.sum()))
    out["peak_p"], out["peak_r"], out["peak_f"] = p, r, f

    # Intensity
    t_int = np.array([b["intensity"] if b["intensity"] is not None else np.nan for b in bars])
    p_int = np.array(
        [
            np.nan if i is None or psec[i].get("intensity") is None else psec[i]["intensity"]
            for i in p_idx
        ]
    )
    ok = ~np.isnan(t_int) & ~np.isnan(p_int)
    out["intensity_spearman"] = None
    out["intensity_mae"] = None
    if ok.sum() >= 3:
        out["intensity_mae"] = float(np.mean(np.abs(t_int[ok] - p_int[ok])))
        if np.ptp(t_int[ok]) > 0 and np.ptp(p_int[ok]) > 0:
            from scipy.stats import spearmanr

            out["intensity_spearman"] = float(spearmanr(t_int[ok], p_int[ok]).statistic)
    return out


# ------------------------------------------------------------------------------------ #
# Tempo-map perturbations (sensitivity to tempo-map errors)
# ------------------------------------------------------------------------------------ #


def perturb_tempo_map(tempo_map: dict, kind: str) -> dict:
    """A deliberately wrong copy of a tempo map.

    shift_beat    beat 0 moves one beat later (downbeat phase off by one beat)
    wrong_meter   4 beats per bar becomes 3, anything else becomes 4
    double_tempo  every beat is split in two (tracker at twice the tempo)
    half_tempo    every other beat is dropped (tracker at half the tempo)
    """
    tm = copy.deepcopy(tempo_map)
    if kind == "shift_beat":
        for a in tm["anchors"]:
            a["beat"] = fraction_to_beat(beat_to_fraction(a["beat"]) - 1)
        if len(tm["time_signatures"]) > 1:
            raise ValueError("shift_beat supports one time signature")
    elif kind == "wrong_meter":
        for t in tm["time_signatures"]:
            t["numerator"] = 3 if t["numerator"] == 4 else 4
        if len(tm["time_signatures"]) > 1:
            raise ValueError("wrong_meter supports one time signature")
    elif kind in ("double_tempo", "half_tempo"):
        factor = Fraction(2) if kind == "double_tempo" else Fraction(1, 2)
        for a in tm["anchors"]:
            a["beat"] = fraction_to_beat(beat_to_fraction(a["beat"]) * factor)
            a.pop("display_bpm", None)
        for t in tm["time_signatures"]:
            t["beat"] = fraction_to_beat(beat_to_fraction(t["beat"]) * factor)
    else:
        raise ValueError(f"unknown perturbation {kind!r} (known: {', '.join(PERTURBATIONS)})")
    tm["warnings"] = [*tm.get("warnings", []), f"perturbed for track R: {kind}"]
    return tm


# ------------------------------------------------------------------------------------ #
# Benchmark
# ------------------------------------------------------------------------------------ #

HEADLINE = (
    "boundary_f_bar0",
    "boundary_f_bar1",
    "boundary_f_3s",
    "repeat_pair_f",
    "repeat_aligned_f",
    "label_acc",
    "peak_f",
    "intensity_spearman",
)


def _mean(rows: list[dict], key: str) -> float | None:
    vals = [r[key] for r in rows if r.get(key) is not None]
    return float(np.mean(vals)) if vals else None


def run_structbench(
    profile_name: str,
    dataset: Path | None = None,
    variants: tuple[str, ...] | None = ("flac",),
    cases: tuple[str, ...] | None = None,
    variant: str | None = None,
    oracle: tuple[str, ...] = ("tempo",),
    perturb: str | None = None,
    work: Path | None = None,
    out_root: Path | None = None,
    notes: str = "",
    write: bool = True,
    log=print,
    bpm: str | None = None,
) -> tuple[Path | None, dict, list[dict]]:
    """Run a profile over the song cases of a dataset and score its sections.

    Only the lossless variant by default: structure does not depend on the codec, and
    counting each song three times would narrow the bootstrap interval for nothing.
    Stages are cached in `work` (default shared/cache/track_r/work), so re-running after a
    structure change only recomputes the structure stage. `perturb` replaces the tempo map
    with a perturbed copy of the true one, and `bpm` with the user override (`m2m run
    --bpm`: that exact BPM, phase and bar lines found in the audio); both imply no tempo
    oracle.
    """
    from m2m.bench import profile_license_class
    from m2m.metrics import bootstrap_ci
    from m2m.pipeline import Pipeline, git_sha, load_profile, with_overrides
    from m2m.synth import items_sha256
    from m2m.validate import result_errors

    dataset = Path(dataset or tier_a_dir())
    index = read_json(dataset / "index.json")
    items = [
        i
        for i in index["items"]
        if i.get("kind", "song") != "click"
        and (not variants or i["variant"] in variants)
        and (not cases or i["case"] in cases)
    ]
    if not items:
        raise ValueError("no dataset items match the selection")
    work = Path(work or shared_dir() / "cache" / "track_r" / "work")
    tm_dir = work.parent / "tempo_maps"
    base = load_profile(profile_name)
    if perturb and bpm:
        raise ValueError("perturb and bpm both replace the tempo map: give one")
    if perturb or bpm:
        oracle = tuple(s for s in oracle if s != "tempo")
    profile_for_license = with_overrides(base, bpm=bpm, oracle=oracle)
    license_class, components, has_weights = profile_license_class(profile_for_license)
    name = variant or (
        base.name
        + "".join(f"+oracle_{s}" for s in oracle)
        + (f"+{perturb}" if perturb else "")
        + (f"+bpm{bpm}" if bpm else "")
    )

    rows: list[dict] = []
    wall, audio_s = 0.0, 0.0
    for item in items:
        truth_path = dataset / item["truth"]
        truth = read_json(truth_path)
        tm_file = None
        if perturb:
            tm_file = tm_dir / item["case"] / f"{perturb}.json"
            write_json(tm_file, perturb_tempo_map(truth["tempo_map"], perturb))
        profile = with_overrides(
            base, bpm=bpm, tempo_map=str(tm_file) if tm_file else None, oracle=oracle
        )
        t0 = time.perf_counter()
        res = Pipeline(profile, work, truth=truth_path).run(dataset / item["file"])
        wall += time.perf_counter() - t0
        chart = res.chart
        sr, n = chart["audio"]["sample_rate"], chart["audio"]["num_samples"]
        audio_s += n / sr
        if not res.valid:
            raise RuntimeError(f"{item['id']}: chart does not validate: {res.errors[:3]}")
        m = structure_song(truth, chart, sr)
        rows.append(
            {
                "id": item["id"],
                "n_sections": len(chart["sections"]),
                "labels": [s["label"] for s in chart["sections"]],
                "clusters": [s.get("repeat_cluster") for s in chart["sections"]],
                **m,
            }
        )
        log(
            f"  {item['id']}: "
            + ", ".join(
                f"{k.replace('boundary_', 'b_')} {m[k]:.2f}"
                for k in HEADLINE
                if m.get(k) is not None
            )
            + f"  [{' '.join(s['label'][:3] + (s.get('repeat_cluster') or '') for s in chart['sections'])}]"
        )

    keys = [k for k in rows[0] if k not in ("id", "n_sections", "labels", "clusters")]
    metrics = {k: _mean(rows, k) for k in keys}
    intervals = {}
    for k in HEADLINE:
        ci = bootstrap_ci([r.get(k) for r in rows])
        if ci:
            intervals[k] = ci
    result = {
        "schema": "m2m-bench-result/0.1",
        "track": "R",
        "variant": name,
        "profile": base.name,
        "git_sha": git_sha(),
        "created_utc": utc_now(),
        "dataset": {
            "name": index["dataset"] + "/songs",
            "tier": index.get("tier", "A"),
            "n_items": len(items),
            "items_sha256": items_sha256(i["id"] for i in items),
        },
        "metrics": metrics,
        "intervals": intervals,
        "cost": {
            "wall_s_per_audio_min": wall / (audio_s / 60.0),
            "device": "cpu",
            "peak_rss_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0,
            "peak_vram_mb": None,
            "download_mb": None if has_weights else 0.0,
        },
        "license_class": license_class,
        "components": components,
        "notes": "; ".join(
            x
            for x in [
                notes,
                f"oracle: {','.join(oracle) or 'none'}",
                f"tempo map perturbed: {perturb}" if perturb else "",
                f"tempo: user override --bpm {bpm}" if bpm else "",
                "wall time includes cached upstream stages",
            ]
            if x
        ),
    }
    errors = result_errors(result)
    if errors:
        raise RuntimeError(f"result does not match bench/result.schema.json: {errors[:5]}")
    path = None
    if write:
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        path = Path(out_root or results_dir()) / "R" / name / f"{stamp}_{git_sha()}.json"
        write_json(path, result)
        write_json(
            path.with_name(path.stem + ".items.json"),
            {"result": path.name, "variant": name, "items": rows},
        )
    return path, result, rows
