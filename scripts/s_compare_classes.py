"""Track S: scripts/phase2_compare.py per drum class (kick, snare, hihat, cymbal, tom).

phase2_compare pools the drum classes; the band guard is about kicks, so this scores each
class on its own, with the same matching, pooling and paired song-resampled intervals
(imported from phase2_compare). Like it, it reads charts by re-running the pipeline without
force on a work directory a bench filled.

    python scripts/s_compare_classes.py --dataset shared/datasets/tier_b_egmd_mix \\
        --variants flac --work shared/cache/phase2/work \\
        --profiles no_separation,modular_drums,modular_drums_guard --baseline modular_drums \\
        --out shared/cache/track_s/kick/classes_tierb.json
"""

from __future__ import annotations

import argparse
import importlib.util
from collections import defaultdict
from pathlib import Path

from m2m.jsonio import read_json, write_json
from m2m.pipeline import Pipeline, load_profile

_spec = importlib.util.spec_from_file_location(
    "phase2_compare", Path(__file__).with_name("phase2_compare.py")
)
pc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pc)

CLASSES = ("kick", "snare", "hihat", "cymbal", "tom")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--variants")
    ap.add_argument("--skip-excluded", action="store_true")
    ap.add_argument("--profiles", required=True)
    ap.add_argument("--baseline", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    ds = Path(a.dataset)
    index = read_json(ds / "index.json")
    variants = set(a.variants.split(",")) if a.variants else None
    items = [
        i
        for i in index["items"]
        if (variants is None or i["variant"] in variants)
        and not (a.skip_excluded and i.get("excluded"))
    ]
    profiles = a.profiles.split(",")
    scores = {p: {c: defaultdict(list) for c in CLASSES} for p in profiles}
    for p in profiles:
        prof = load_profile(p)
        for it in items:
            truth = read_json(ds / it["truth"])
            res = Pipeline(prof, Path(a.work), truth=ds / it["truth"]).run(ds / it["file"])
            sr = res.chart["audio"]["sample_rate"]
            for c in CLASSES:
                scores[p][c][it["case"]].append(
                    pc.score_item(truth["events"], res.chart["events"], sr, frozenset({c}))
                )
        print(f"{p}: {len(items)} items", flush=True)
    cases = sorted({it["case"] for it in items})
    report = {
        "dataset": index["dataset"],
        "n_items": len(items),
        "items": [i["id"] for i in items],
        "skip_excluded": a.skip_excluded,
        "boot": a.boot,
        "profiles": {},
    }
    keys = ("timing_p95_ms", "f1_5ms", "f1_10ms", "f1_20ms", "f1_50ms")
    for p in profiles:
        report["profiles"][p] = {}
        for c in CLASSES:
            row = {"pooled": pc.pooled([x for k in cases for x in scores[p][c][k]])}
            if p != a.baseline and row["pooled"]["n_true"]:
                row["minus_" + a.baseline] = {
                    k: pc.paired_ci(scores[p][c], scores[a.baseline][c], cases, k, a.boot)
                    for k in keys
                }
            report["profiles"][p][c] = row
    write_json(Path(a.out), report)

    def f(x, n=3):
        return "-" if x is None else f"{x:.{n}f}"

    print(f"\n{index['dataset']}, {len(items)} items")
    print("| class | profile | F1 5 / 10 / 20 / 50 ms | p95 | F1@5 diff | p95 diff |")
    for c in CLASSES:
        for p in profiles:
            r = report["profiles"][p][c]
            m = r["pooled"]
            if not m["n_true"]:
                continue
            d = r.get("minus_" + a.baseline) or {}
            ci5, cip = d.get("f1_5ms"), d.get("timing_p95_ms")
            print(
                f"| {c} | {p} | "
                + " / ".join(f(m[f"f1_{t}ms"]) for t in (5, 10, 20, 50))
                + f" | {f(m['timing_p95_ms'], 2)} ms | "
                + (f"{f(ci5[0])} to {f(ci5[1])}" if ci5 else "")
                + " | "
                + (f"{f(cip[0], 2)} to {f(cip[1], 2)}" if cip else "")
                + " |"
            )
    print(f"\nwritten {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
