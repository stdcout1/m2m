"""Phase 2: compare whole-pipeline profiles on like-for-like event sets, with paired
bootstrap intervals over songs (bench/BENCHMARK.md decision rule 3).

`m2m bench` pools every event class a profile emits, so profiles that detect different sets
(drums only, drums and notes, generic onsets) are not comparable on its top-level keys
(track E's contract question). This script scores each profile on fixed subsets of the
truth: drums (kick, snare, hihat, cymbal, tom), pitched notes, and everything. Predictions
are restricted to the same classes, matched one-to-one per class at 5, 10, 20, 50 ms
(m2m.metrics.events_song). Timing is |error| of the 50 ms matches, pooled over songs.

Intervals: songs (cases) are resampled with replacement, the same resample for every
profile, and the difference between two profiles is recomputed on each resample; a lead
counts when the 95% interval of the difference excludes 0.

It reads each profile's charts by re-running the pipeline without force on a work
directory that `m2m bench --keep-work DIR --reuse-work` filled, so every stage is served
from the cache (only the lattice and later stages, which keep one directory per stage,
are recomputed when the profile changes). Do not run it while a bench uses DIR.

    python scripts/phase2_compare.py --dataset shared/datasets/tier_b_egmd_mix \\
        --variants flac --work shared/cache/phase2/work \\
        --profiles no_separation,modular_drums,modular_full --baseline no_separation \\
        --out shared/cache/phase2/compare_egmd_mix.json
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path

import numpy as np

from m2m import metrics
from m2m.jsonio import read_json, write_json
from m2m.pipeline import Pipeline, load_profile

DRUMS = frozenset({"kick", "snare", "hihat", "cymbal", "tom"})
NOTES = frozenset({"note", "vocal_note"})
SUBSETS = {"drums": DRUMS, "notes": NOTES, "all": None}
TOLS = metrics.TOLERANCES_MS


def score_item(truth: list[dict], pred: list[dict], sr: int, classes) -> dict:
    """Counts per tolerance and |errors| (ms) for one song on one class subset."""
    t = [e for e in truth if classes is None or e["class"] in classes]
    if classes is None:
        t = [e for e in t if e["class"] not in metrics.SOFT_CLASSES]
    p = [e for e in pred if classes is None or e["class"] in classes]
    if not t:
        return {"n_true": 0, "counts": {tol: (0, len(p), 0) for tol in TOLS}, "abs_err": []}
    s = metrics.events_song(t, p, sr, "sample")
    return {
        "n_true": len(t),
        "counts": {tol: tuple(int(x) for x in s["counts"][tol]) for tol in TOLS},
        "abs_err": [abs(x) for x in s["errors_ms"]],
    }


def pooled(items: list[dict]) -> dict:
    """f1, precision, recall per tolerance and timing p95 / p99 over the given songs."""
    out = {}
    for tol in TOLS:
        tp = sum(i["counts"][tol][0] for i in items)
        fp = sum(i["counts"][tol][1] for i in items)
        fn = sum(i["counts"][tol][2] for i in items)
        prec = tp / (tp + fp) if tp + fp else None
        rec = tp / (tp + fn) if tp + fn else None
        out[f"f1_{tol}ms"] = 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else None
        out[f"precision_{tol}ms"], out[f"recall_{tol}ms"] = prec, rec
    err = np.concatenate([np.asarray(i["abs_err"], dtype=float) for i in items] + [np.array([])])
    out["timing_p95_ms"] = float(np.percentile(err, 95)) if err.size else None
    out["timing_p99_ms"] = float(np.percentile(err, 99)) if err.size else None
    out["n_matched_50ms"] = int(err.size)
    out["n_true"] = int(sum(i["n_true"] for i in items))
    return out


def paired_ci(a: dict, b: dict, cases: list[str], key: str, n_boot: int, seed: int = 0):
    """95% interval of metric(a) - metric(b), resampling cases (songs) with replacement."""
    rng = np.random.default_rng(seed)
    diffs = []
    for _ in range(n_boot):
        pick = rng.integers(0, len(cases), size=len(cases))
        ia = [x for k in pick for x in a[cases[k]]]
        ib = [x for k in pick for x in b[cases[k]]]
        va, vb = pooled(ia)[key], pooled(ib)[key]
        if va is not None and vb is not None:
            diffs.append(va - vb)
    if len(diffs) < n_boot // 2:
        return None
    return [float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--variants", help="comma-separated (default all)")
    ap.add_argument("--cases", help="comma-separated case ids (default all)")
    ap.add_argument("--skip-excluded", action="store_true", help="drop items marked excluded")
    ap.add_argument("--profiles", required=True)
    ap.add_argument("--baseline", required=True, help="profile the others are compared with")
    ap.add_argument("--work", required=True, help="the bench's --keep-work directory")
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    ds = Path(a.dataset)
    index = read_json(ds / "index.json")
    variants = set(a.variants.split(",")) if a.variants else None
    cases = set(a.cases.split(",")) if a.cases else None
    items = [
        i
        for i in index["items"]
        if (variants is None or i["variant"] in variants)
        and (cases is None or i["case"] in cases)
        and not (a.skip_excluded and i.get("excluded"))
    ]
    profiles = a.profiles.split(",")
    if a.baseline not in profiles:
        profiles.insert(0, a.baseline)

    # per profile, subset, case: list of item scores (variants of a case resample together)
    scores: dict = {p: {s: defaultdict(list) for s in SUBSETS} for p in profiles}
    for p in profiles:
        prof = load_profile(p)
        for it in items:
            truth = read_json(ds / it["truth"])
            res = Pipeline(prof, Path(a.work), truth=ds / it["truth"]).run(ds / it["file"])
            sr = res.chart["audio"]["sample_rate"]
            for s, classes in SUBSETS.items():
                scores[p][s][it["case"]].append(
                    score_item(truth["events"], res.chart["events"], sr, classes)
                )
        print(f"{p}: {len(items)} items", flush=True)

    case_ids = sorted({it["case"] for it in items})
    report = {
        "dataset": index["dataset"],
        "n_items": len(items),
        "n_cases": len(case_ids),
        "items": [it["id"] for it in items],
        "skip_excluded": a.skip_excluded,
        "boot": a.boot,
        "profiles": {},
    }
    keys = ("timing_p95_ms", "f1_5ms", "f1_10ms", "f1_20ms", "f1_50ms")
    for p in profiles:
        report["profiles"][p] = {}
        for s in SUBSETS:
            flat = [x for c in case_ids for x in scores[p][s][c]]
            row = {"pooled": pooled(flat)}
            if p != a.baseline:
                row["minus_" + a.baseline] = {
                    k: paired_ci(scores[p][s], scores[a.baseline][s], case_ids, k, a.boot)
                    for k in keys
                }
            report["profiles"][p][s] = row
    write_json(Path(a.out), report)

    for s in SUBSETS:
        print(f"\n[{s}] {index['dataset']}, {len(items)} items, {len(case_ids)} songs")
        for p in profiles:
            r = report["profiles"][p][s]
            m = r["pooled"]

            def f(x):
                return "-" if x is None else f"{x:.3f}"

            line = (
                f"  {p:22s} F1 5/10/20/50 {f(m['f1_5ms'])}/{f(m['f1_10ms'])}/"
                f"{f(m['f1_20ms'])}/{f(m['f1_50ms'])}  p95 {f(m['timing_p95_ms'])} ms"
                f"  (n true {m['n_true']})"
            )
            d = r.get("minus_" + a.baseline)
            if d:
                ci = d["timing_p95_ms"]
                ci10 = d["f1_10ms"]
                line += (
                    f"  | vs {a.baseline}: p95 diff {f(ci[0]) if ci else '-'}..{f(ci[1]) if ci else '-'}"
                    f", F1@10 diff {f(ci10[0]) if ci10 else '-'}..{f(ci10[1]) if ci10 else '-'}"
                )
            print(line)
    print(f"\nwritten {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
