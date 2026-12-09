"""Development harness for track SPLIT's note timing (m2m.backends.events_split_notes).

Runs Basic Pitch once per item (cached, with onset context), then times its notes with each
method configuration through the backends' own `retime`, and scores each stem's notes against
the truth of the part of the same name. Not a benchmark: no selector, no lattice, no bias
removed except a per-method constant (the median over every part, so a method's offset does
not hide its spread). The formal numbers come from scripts/split_bench.py.

Scores per method and part:
- onsets: the stem's notes with confidence >= 0.5 (the selector's floor), distinct times
  (splitmetrics treats notes at one time as one onset) against the part's truth onsets
  (splitmetrics.truth_onsets, tight only): P/R/F1 at 5/10/20/50 ms, and |error - bias|
  p50/p95/p99 of pairs matched at 50 ms;
- notes: every note against truth notes of the same pitch (pairs at 50 ms): the same error
  statistics, per note (no chord merging).

Usage:
  notetiming.py run --dataset D --source true|sep:WORKDIR [--variants flac] [--cases a,b]
                    [--methods m1,m2] [--cache DIR] [--out FILE.json]
"""

from __future__ import annotations

import argparse
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

from m2m import metrics, stem_flags
from m2m import splitmetrics as sm
from m2m.audio import read_pcm16
from m2m.backends import events_split_notes as esn
from m2m.jsonio import read_json, sha256_file, write_json
from m2m.stages import make_backend

PITCHED = ("bass", "guitar", "piano", "other", "vocals")
BP_PARAMS = {k: esn.BP_DEFAULTS[k] for k in esn.BP_DEFAULTS if k != "chord"}
NB15 = {"reference": "frame", "window_ms": 15.0}

# name -> (backend key or None for Basic Pitch's own time, params)
METHODS: dict[str, tuple[str | None, dict]] = {
    "bp": (None, {"chord": "none"}),
    "sub_inf_par": ("bp_subframe", {"matrix": "inferred", "rule": "parabolic", "chord": "none"}),
    "sub_inf_par_ch": ("bp_subframe", {"matrix": "inferred", "rule": "parabolic"}),
    "sub_ons_par": ("bp_subframe", {"matrix": "onset", "rule": "parabolic", "chord": "none"}),
    "sub_inf_cen": ("bp_subframe", {"matrix": "inferred", "rule": "centroid", "chord": "none"}),
    "sub_ons_cen": ("bp_subframe", {"matrix": "onset", "rule": "centroid", "chord": "none"}),
    # first round: Basic Pitch's frame time as the reference, +-15 ms
    "nb_max": ("bp_noteband", {**NB15, "rule": "max", "anchor": "none", "chord": "none"}),
    "nb_rise": ("bp_noteband", {**NB15, "rule": "rise", "anchor": "none", "chord": "none"}),
    "nb_half": ("bp_noteband", {**NB15, "rule": "half", "anchor": "none", "chord": "none"}),
    "nb_max_a": ("bp_noteband", {**NB15, "rule": "max", "chord": "none"}),
    "nb_rise_a": ("bp_noteband", {**NB15, "rule": "rise", "chord": "none"}),
    "nb_half_a": ("bp_noteband", {**NB15, "rule": "half", "chord": "none"}),
    "nb_rise_a_ch": ("bp_noteband", {**NB15, "rule": "rise"}),
    "fp": ("bp_fluxpair", {"window_ms": 15.0, "anchor": "none", "chord": "none"}),
    "fp_a": ("bp_fluxpair", {"window_ms": 15.0, "chord": "none"}),
    "fp_a_ch": ("bp_fluxpair", {"window_ms": 15.0}),
    # fluxpair variants: window, pick rule, reference
    "fp_w10": ("bp_fluxpair", {"window_ms": 10.0}),
    "fp_w20": ("bp_fluxpair", {"window_ms": 20.0}),
    "fp_w25": ("bp_fluxpair", {"window_ms": 25.0}),
    "fp_strong": ("bp_fluxpair", {"window_ms": 15.0, "pick": "strongest"}),
    "fp_sub": ("bp_fluxpair", {"window_ms": 15.0, "reference": "subframe"}),
    "fp_sub_w20": ("bp_fluxpair", {"reference": "subframe", "window_ms": 20.0}),
    # noteband variants (before the defaults became reference subframe, window 10)
    "nb_sub": ("bp_noteband", {"reference": "subframe", "window_ms": 15.0}),
    "nb_sub_w10": ("bp_noteband", {"reference": "subframe", "window_ms": 10.0}),
    "nb_noguard": ("bp_noteband", {"reference": "frame", "window_ms": 15.0, "band_floor_db": None}),
    "nb_fft1024": ("bp_noteband", {"reference": "frame", "window_ms": 15.0, "n_fft": 1024}),
    "nb_fft2048": ("bp_noteband", {"reference": "frame", "window_ms": 15.0, "n_fft": 2048}),
    # the defaults of each backend as registered
    "subframe": ("bp_subframe", {}),
    "noteband": ("bp_noteband", {}),
    "noteband_max": ("bp_noteband", {"rule": "max"}),
    "fluxpair": ("bp_fluxpair", {}),
    "attack": ("bp_attack", {}),
    "attack_all": ("bp_attack", {"attack_stems": list(PITCHED)}),
    "attack_all_g6": ("bp_attack", {"attack_stems": list(PITCHED), "gate_ms": 6.0}),
}


def stems_of(item: dict, dataset: Path, source: str) -> dict[str, Path]:
    if source == "true":
        d = dataset / item["case"] / "stems"
        return {p.stem: p for p in sorted(d.glob("*.flac")) if p.stem in PITCHED}
    if source.startswith("sep:"):
        song_id = sha256_file(dataset / item["file"])[:16]
        d = Path(source[4:]) / song_id / "10_stems" / "bs_roformer_sw"
        meta = read_json(d / "stems.json")
        return {n: d / s["file"] for n, s in sorted(meta["stems"].items()) if n in PITCHED}
    raise ValueError(source)


def load_item(item, dataset, source, cache: Path, log):
    pcm, sr = read_pcm16(dataset / item["file"])
    mix = pcm.astype(np.float64).mean(axis=1) / 32768.0
    signals = {}
    for name, path in stems_of(item, dataset, source).items():
        p2, sr2 = read_pcm16(path)
        x = p2.astype(np.float64).mean(axis=1) / 32768.0
        if sr2 != sr or len(x) != len(mix):
            raise ValueError(f"{item['id']} {name}: not aligned")
        if source != "true" and not stem_flags.stem_energy(x, mix, sr)["energy"]:
            continue
        signals[name] = x
    tag = source if source == "true" else "sep"
    f = cache / f"{item['id'].replace('/', '_')}.{tag}.json"
    if f.exists():
        result = read_json(f)
    else:
        t0 = time.perf_counter()
        with tempfile.TemporaryDirectory() as tmp:
            result = esn.run_basic_pitch(signals, sr, BP_PARAMS, Path(tmp), esn.CONTEXT_FRAMES)
        write_json(f, result)
        log(f"  {item['id']}: Basic Pitch {time.perf_counter() - t0:.1f} s")
    return signals, esn.parse_notes(result, sr), sr


def method_times(name, signals, notes_by_stem, sr, sf_cache):
    key, params = METHODS[name]
    out = {}
    if key is None:
        return {s: [n.start for n in notes] for s, notes in notes_by_stem.items()}
    b = make_backend("events", key, params)
    for stem, notes in notes_by_stem.items():
        if key in ("bp_fluxpair", "bp_attack") and notes:  # the onsets once per stem
            if stem not in sf_cache:
                sf_cache[stem] = esn.superflux_onsets(signals[stem], sr, stem)
            orig = esn.superflux_onsets
            esn.superflux_onsets = lambda x, sr_, st: sf_cache[st]
            try:
                times, _how, _info = b.note_times(stem, signals[stem], sr, notes)
            finally:
                esn.superflux_onsets = orig
        else:
            times, _how, _info = b.note_times(stem, signals[stem], sr, notes)
        out[stem] = times
    return out


def score(truth: dict, notes_by_stem, times_by_stem, sr) -> dict:
    """Per part: onset counts per tolerance, onset errors (tight), note errors (pitch-aware)."""
    rows = {}
    for stem, notes in notes_by_stem.items():
        evs = [e for e in truth["events"] if e["stem"] == stem]
        if not evs:
            continue
        t_on = [o for o in sm.truth_onsets(evs, stem, sr) if o.tight]
        times = times_by_stem[stem]
        est = sorted({round(t) for t, n in zip(times, notes, strict=True) if n.onset >= 0.5})
        ref = np.array([o.sample for o in t_on])
        e = np.array(est, dtype=np.float64)
        counts = {}
        for tol in metrics.TOLERANCES_MS:
            m = metrics._match(ref, e, sr, tol)
            counts[tol] = (len(m), len(e) - len(m), len(ref) - len(m))
        m50 = metrics._match(ref, e, sr, 50)
        on_err = [(e[j] - ref[i]) * 1000.0 / sr for i, j in m50]
        note_err = []
        tight = [
            x
            for x in evs
            if x.get("source") not in sm.LOOSE_SOURCES and x["class"] not in metrics.SOFT_CLASSES
        ]
        for pitch in sorted({x.get("pitch_midi") for x in tight if "pitch_midi" in x}):
            r = np.array([x["sample"] for x in tight if x.get("pitch_midi") == pitch], dtype=float)
            q = np.array([t for t, n in zip(times, notes, strict=True) if n.pitch == pitch])
            for i, j in metrics._match(r, q, sr, 50):
                note_err.append((q[j] - r[i]) * 1000.0 / sr)
        rows[stem] = {"counts": counts, "onset_err": on_err, "note_err": note_err}
    return rows


def stats(err: list[float], bias: float | None = None) -> dict:
    if not err:
        return {"n": 0}
    e = np.asarray(err)
    b = float(np.median(e)) if bias is None else bias
    a = np.abs(e - b)
    return {
        "n": len(e),
        "median": float(np.median(e)),
        "p50": float(np.percentile(a, 50)),
        "p95": float(np.percentile(a, 95)),
        "p99": float(np.percentile(a, 99)),
        "w5": float(np.mean(a <= 5)),
    }


def summarize(per_item: dict, methods: list[str]) -> dict:
    out = {}
    for m in methods:
        parts: dict[str, dict] = {}
        for _item, rows in per_item[m].items():
            for part, r in rows.items():
                agg = parts.setdefault(
                    part, {"counts": {}, "onset_err": [], "note_err": [], "note_ws": []}
                )
                for tol, c in r["counts"].items():
                    tol = int(tol)  # str after a JSON round trip
                    old = agg["counts"].get(tol, (0, 0, 0))
                    agg["counts"][tol] = tuple(a + b for a, b in zip(old, c, strict=True))
                agg["onset_err"] += r["onset_err"]
                agg["note_err"] += r["note_err"]
                if r["note_err"]:  # within the song: its own median removed
                    med = float(np.median(r["note_err"]))
                    agg["note_ws"] += [x - med for x in r["note_err"]]
        all_note = [x for a in parts.values() for x in a["note_err"]]
        bias = float(np.median(all_note)) if all_note else 0.0
        res = {"bias_ms": bias, "parts": {}}
        for part, a in sorted(parts.items()):
            f1 = {}
            for tol, (tp, fp, fn) in sorted(a["counts"].items()):
                f1[tol] = 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else None
            res["parts"][part] = {
                "f1": f1,
                "onset": stats(a["onset_err"], bias),
                "note": stats(a["note_err"], bias),
                "note_own": stats(a["note_err"]),
                "note_ws": stats(a["note_ws"], 0.0),
            }
        res["pooled_note"] = stats(all_note, bias)
        res["pooled_ws"] = stats([x for a in parts.values() for x in a["note_ws"]], 0.0)
        out[m] = res
    return out


def _g(d, k, fmt="{:.2f}"):
    v = d.get(k)
    return "-" if v is None else fmt.format(v)


def render(summary: dict) -> str:
    """Onset columns: F1 and |error - bias| p95 (tight truth, confidence >= 0.5). Note columns:
    pitch-aware pairs, |error - the method's median| p95/p99 and the share within 5 ms; `ws`:
    each song's own median removed (within-song spread)."""
    lines = [
        "| method | part | F1@5 | F1@10 | F1@20 | F1@50 | onset n | onset p95 | "
        "note n | note med | note p95 | note p99 | note w5 | ws p95 | ws p99 | ws w5 |",
        "|" + "---|" * 16,
    ]
    for m, res in summary.items():
        for part, r in res["parts"].items():
            f, o, n, ws = r["f1"], r["onset"], r["note"], r["note_ws"]
            lines.append(
                f"| {m} | {part} | {_g(f, 5, '{:.3f}')} | {_g(f, 10, '{:.3f}')} | "
                f"{_g(f, 20, '{:.3f}')} | {_g(f, 50, '{:.3f}')} | {o['n']} | {_g(o, 'p95')} | "
                f"{n['n']} | {_g(n, 'median')} | {_g(n, 'p95')} | {_g(n, 'p99')} | "
                f"{_g(n, 'w5')} | {_g(ws, 'p95')} | {_g(ws, 'p99')} | {_g(ws, 'w5')} |"
            )
        pn, pw = res["pooled_note"], res["pooled_ws"]
        lines.append(
            f"| {m} | ALL | | | | | | | {pn['n']} | {_g(pn, 'median')} | {_g(pn, 'p95')} | "
            f"{_g(pn, 'p99')} | {_g(pn, 'w5')} | {_g(pw, 'p95')} | {_g(pw, 'p99')} | "
            f"{_g(pw, 'w5')} |"
        )
    return "\n".join(lines)


def cmd_run(a) -> int:
    dataset = Path(a.dataset)
    index = read_json(dataset / "index.json")
    items = [
        i
        for i in index["items"]
        if (not a.variants or i["variant"] in a.variants.split(","))
        and (not a.cases or i["case"] in a.cases.split(","))
    ]
    cache = Path(a.cache)
    cache.mkdir(parents=True, exist_ok=True)
    methods = a.methods.split(",") if a.methods else list(METHODS)
    per_item: dict[str, dict] = {m: {} for m in methods}
    for item in items:
        truth = read_json(dataset / item["truth"])
        if not any(e["stem"] in PITCHED for e in truth["events"]):
            continue
        signals, notes, sr = load_item(item, dataset, a.source, cache, print)
        sf_cache: dict = {}
        for m in methods:
            times = method_times(m, signals, notes, sr, sf_cache)
            per_item[m][item["id"]] = score(truth, notes, times, sr)
    summary = summarize(per_item, methods)
    print(render(summary))
    if a.out:
        write_json(a.out, {"args": vars(a), "summary": summary, "per_item": per_item})
    return 0


def cmd_table(a) -> int:
    """Re-render saved runs (their per-item errors), optionally a subset of methods."""
    for path in a.files:
        doc = read_json(path)
        per_item = doc["per_item"]
        methods = a.methods.split(",") if a.methods else list(per_item)
        print(f"### {path}")
        print(render(summarize(per_item, [m for m in methods if m in per_item])))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("table")
    t.add_argument("files", nargs="+")
    t.add_argument("--methods")
    r = sub.add_parser("run")
    r.add_argument("--dataset", required=True)
    r.add_argument("--source", default="true")
    r.add_argument("--variants", default="flac")
    r.add_argument("--cases")
    r.add_argument("--methods")
    r.add_argument("--cache", default="shared/cache/split/timing/bp")
    r.add_argument("--out")
    a = ap.parse_args(argv)
    return {"run": cmd_run, "table": cmd_table}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
