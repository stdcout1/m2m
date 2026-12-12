"""Paired bootstrap over songs of two ring bench runs on one set (docs/tracks/E.md, version 5).

    python scripts/track_e/ring_paired.py RESULT_DIR DATASET TAG [--base v031] [--new v040]
        [--n 2000] [--cases ID ...] [--json OUT]

Reads RESULT_DIR/DATASET__TAG__{BASE,NEW}.json and their .rows.json (ring_bench.py --out and
--dump, same songs). Both runs are scored on the same resample of songs (ring_bench.crash_score
on the pooled rows of the resampled songs, minutes summed; 2000 resamples, seed 20261211), and
each metric gets the 95 % percentile interval of NEW minus BASE: `gain` or `loss` if it lies
wholly on one side of 0, else `within`. A resample where a metric is undefined (no such hit)
is left out (`n_boot`). The rows keep the keys `v031` (BASE) and `v040` (NEW) of the version 5
result files.
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ring_bench as rb  # noqa: E402

METRICS = [
    # (label, getter, higher is better)
    ("names: crash recall", lambda c: (c.get("names") or {}).get("crash_recall"), True),
    (
        "names: crash recall in a run",
        lambda c: (c.get("names") or {}).get("crash_recall_run"),
        True,
    ),
    (
        "names: crash recall, accents",
        lambda c: (c.get("names") or {}).get("crash_recall_accent"),
        True,
    ),
    ("names: crash precision", lambda c: (c.get("names") or {}).get("crash_precision"), True),
    ("names: ride recall", lambda c: (c.get("names") or {}).get("ride_recall"), True),
    ("names: ride precision", lambda c: (c.get("names") or {}).get("ride_precision"), True),
    ("holds: crash recall", lambda c: c.get("crash_recall"), True),
    ("holds: crash recall in a run", lambda c: c.get("crash_recall_run"), True),
    ("holds: crash recall, accents", lambda c: c.get("crash_recall_accent"), True),
    ("holds: crash precision", lambda c: c.get("crash_precision"), True),
    ("holds: ends within 100 ms", lambda c: c.get("end_within_100ms"), True),
    ("holds: ride holds per min", lambda c: c.get("ride_holds_per_min"), False),
    ("holds: other holds per min", lambda c: c.get("other_holds_per_min"), False),
]


def load(d: Path, ds: str, tag: str, v: str):
    res = json.loads((d / f"{ds}__{tag}__{v}.json").read_text())
    rows = json.loads((d / f"{ds}__{tag}__{v}.rows.json").read_text())
    return res, rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("dataset")
    ap.add_argument("tag")
    ap.add_argument("--n", type=int, default=2000)
    ap.add_argument("--base", default="v031")
    ap.add_argument("--new", default="v040")
    ap.add_argument("--json")
    ap.add_argument("--cases", nargs="*", help="resample these songs only (default: every one)")
    a = ap.parse_args()
    d = Path(a.dir)
    r31, rows31 = load(d, a.dataset, a.tag, a.base)
    r40, rows40 = load(d, a.dataset, a.tag, a.new)
    assert sorted(r40["cases"]) == sorted(r31["cases"])
    cases = sorted(c for c in r40["cases"] if not a.cases or c in a.cases)
    minutes = {c: r40["cases"][c]["minutes"] for c in cases}
    has_ends = all(
        any(x.get("t_end") is not None for x in rows40[v]) for v in rows40
    )  # B's renders: true stems, ends known
    out = {}
    rng = np.random.default_rng(20261211)
    for var in rows40:
        by31 = {c: [x for x in rows31[var] if x["case"] == c] for c in cases}
        by40 = {c: [x for x in rows40[var] if x["case"] == c] for c in cases}

        def both(sample, by31=by31, by40=by40):
            m = sum(minutes[c] for c in sample)
            a31 = [x for c in sample for x in by31[c]]
            a40 = [x for c in sample for x in by40[c]]
            return rb.crash_score(a31, m, has_ends), rb.crash_score(a40, m, has_ends)

        full31, full40 = both(cases)
        boots = []
        for _ in range(a.n):
            s = list(rng.choice(cases, size=len(cases), replace=True))
            boots.append(both(s))
        rows = []
        for label, get, up in METRICS:
            v31, v40 = get(full31), get(full40)
            diffs = [
                get(b40) - get(b31)
                for b31, b40 in boots
                if get(b31) is not None and get(b40) is not None
            ]
            lo, hi = np.percentile(diffs, [2.5, 97.5]) if diffs else (None, None)
            verdict = "-"
            if lo is not None:
                gain = lo > 0 if up else hi < 0
                loss = hi < 0 if up else lo > 0
                verdict = "gain" if gain else "loss" if loss else "within"
            rows.append(
                {
                    "metric": label,
                    "v031": v31,
                    "v040": v40,
                    "diff": None if v31 is None or v40 is None else v40 - v31,
                    "ci95": None if lo is None else [float(lo), float(hi)],
                    "n_boot": len(diffs),
                    "verdict": verdict,
                }
            )
        n = full40.get("names") or {}
        out[var] = {
            "rows": rows,
            "n_songs": len(cases),
            "n_true_crash": n.get("n_true_crash"),
            "n_true_crash_run": n.get("n_true_crash_run"),
            "n_true_ride": n.get("n_true_ride"),
            "n_crash_holds": full40.get("n_crash_holds"),
            "n_run_crash_holds": full40.get("n_run_crashes"),
            "minutes": full40.get("minutes"),
        }
        f = lambda x: "-" if x is None else f"{x:.2f}"  # noqa: E731
        print(
            f"== {a.dataset} {a.tag} {var}: {len(cases)} songs, {out[var]['minutes']} min; true crashes"
            f" {n.get('n_true_crash')} (in a run {n.get('n_true_crash_run')}), rides {n.get('n_true_ride')};"
            f" crash holds {full40.get('n_crash_holds')} (in a run {full40.get('n_run_crashes')})"
        )
        for r in rows:
            ci = "-" if r["ci95"] is None else f"[{r['ci95'][0]:+.2f}, {r['ci95'][1]:+.2f}]"
            dd = "-" if r["diff"] is None else f"{r['diff']:+.2f}"
            print(
                f"   {r['metric']:32s} {f(r['v031'])} -> {f(r['v040'])}  {dd} {ci} {r['verdict']}"
            )
    if a.json:
        Path(a.json).write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
