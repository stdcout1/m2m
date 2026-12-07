"""Track E analysis (docs/tracks/E.md). Run from the repository root inside the dev shell.
Precision of events by confidence bin (and timing_confidence), per class, on a dataset subset.
usage: conf_bins.py PROFILE DATASET VARIANT N_CASES [oracle,...]"""

import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np
from mir_eval.util import match_events

from m2m.jsonio import read_json
from m2m.pipeline import Pipeline, load_profile, with_overrides

prof, ds, variant, ncases = sys.argv[1], Path(sys.argv[2]), sys.argv[3], int(sys.argv[4])
oracle = tuple(sys.argv[5].split(",")) if len(sys.argv) > 5 else ("tempo", "stems")
idx = read_json(ds / "index.json")
items = [i for i in idx["items"] if i["variant"] == variant][:ncases]
profile = with_overrides(load_profile(prof), oracle=oracle)
work = Path(tempfile.mkdtemp(prefix="bench-confbins-", dir="shared/cache"))
rows = []  # (class, conf, tconf, matched10, matched50)
try:
    for it in items:
        tp = ds / it["truth"]
        truth = read_json(tp)
        chart = Pipeline(profile, work, force=True, truth=tp).run(ds / it["file"]).chart
        sr = chart["audio"]["sample_rate"]
        for cls in sorted({e["class"] for e in chart["events"]}):
            t = np.array(sorted(e["sample"] for e in truth["events"] if e["class"] == cls)) / sr
            pe = sorted(
                (e for e in chart["events"] if e["class"] == cls), key=lambda e: e["sample"]
            )
            p = np.array([e["sample"] for e in pe]) / sr
            m10 = {j for _i, j in match_events(t, p, 0.010)} if len(t) and len(p) else set()
            m50 = {j for _i, j in match_events(t, p, 0.050)} if len(t) and len(p) else set()
            for j, e in enumerate(pe):
                rows.append((cls, e["confidence"], e["timing_confidence"], j in m10, j in m50))
        print("done", it["id"], file=sys.stderr)
finally:
    shutil.rmtree(work, ignore_errors=True)
bins = [0, 0.2, 0.4, 0.6, 0.8, 1.01]
for key, k in (("confidence", 1), ("timing_confidence", 2)):
    print(f"\n{prof} {ds.name}/{variant}: precision@50ms (precision@10ms) by {key}")
    for cls in sorted({r[0] for r in rows}):
        rs = [r for r in rows if r[0] == cls]
        cells = []
        for lo, hi in zip(bins[:-1], bins[1:], strict=False):
            b = [r for r in rs if lo <= r[k] < hi]
            cells.append(
                f"[{lo:.1f},{min(hi, 1):.1f}) n={len(b):4d} {np.mean([r[4] for r in b]) if b else float('nan'):.2f} ({np.mean([r[3] for r in b]) if b else float('nan'):.2f})"
            )
        print(f"  {cls:7} " + " | ".join(cells))
