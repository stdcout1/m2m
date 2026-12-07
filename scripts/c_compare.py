"""Track C: per-tier chart metrics of several result files, side by side.

usage: python scripts/c_compare.py RESULT.json [RESULT.json ...] [--keys k1,k2]
"""

import argparse
import json
from pathlib import Path

TIERS = ("easy", "normal", "hard", "expert")
KEYS = (
    "notes",
    "density_err",
    "note_precision_5ms",
    "note_precision_10ms",
    "note_precision_20ms",
    "note_precision_50ms",
    "note_timing_p95_ms",
    "onset_support_10ms",
    "downbeat_coverage",
    "repeat_consistency",
    "subset_consistency",
    "supported_notes",
    "layer_purity",
    "pacing_corr",
    "anchored_offset_ms",
)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("results", nargs="+", type=Path)
    ap.add_argument("--keys", help="comma-separated metric names")
    a = ap.parse_args()
    keys = a.keys.split(",") if a.keys else KEYS
    docs = [json.loads(p.read_text()) for p in a.results]
    for d, p in zip(docs, a.results, strict=True):
        print(
            f"[{docs.index(d)}] {d['variant']} on {d['dataset']['name']} "
            f"({d['dataset']['n_items']} items) {p.name}"
        )
    for k in keys:
        print(f"\n{k}")
        print(f"  {'tier':<8}" + "".join(f"{f'[{i}]':>10}" for i in range(len(docs))))
        for t in (*TIERS, "all"):
            key = k if t == "all" else f"{k}.{t}"
            vals = [d["metrics"].get(key) for d in docs]
            if all(v is None for v in vals):
                continue
            print(f"  {t:<8}" + "".join(f"{'-' if v is None else f'{v:.3f}':>10}" for v in vals))


if __name__ == "__main__":
    main()
