"""Track E analysis (docs/tracks/E.md). Run from the repository root inside the dev shell.
Does refinement go wrong when another candidate is within the refinement radius?"""

import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np
from mir_eval.util import match_events

from m2m.jsonio import read_json
from m2m.pipeline import Pipeline, load_profile, with_overrides

prof, variant, n = sys.argv[1], sys.argv[2], int(sys.argv[3])
ds = Path("shared/datasets/tier_b_egmd")
items = [i for i in read_json(ds / "index.json")["items"] if i["variant"] == variant][:n]
profile = with_overrides(load_profile(prof), oracle=("tempo", "stems"))
work = Path(tempfile.mkdtemp(prefix="bench-neigh-", dir="shared/cache"))
rows = []  # cls, gap_ms, raw_err, ref_err
try:
    for it in items:
        tp = ds / it["truth"]
        truth = read_json(tp)
        ch = Pipeline(profile, work, force=True, truth=tp).run(ds / it["file"]).chart
        sr = ch["audio"]["sample_rate"]
        ms = sr / 1000
        allraw = np.array(sorted(e["raw_sample"] for e in ch["events"]))
        for cls in ("kick", "snare", "hihat", "cymbal", "tom"):
            t = np.array(sorted(e["sample"] for e in truth["events"] if e["class"] == cls))
            pe = sorted(
                (e for e in ch["events"] if e["class"] == cls), key=lambda e: e["raw_sample"]
            )
            if not len(t) or not pe:
                continue
            raw = np.array([e["raw_sample"] for e in pe])
            for i, j in match_events(t / sr, raw / sr, 0.05):
                e = pe[j]
                d = np.abs(allraw - e["raw_sample"])
                d = d[d > 0]
                gap = d.min() / ms if len(d) else 999
                rows.append((cls, gap, (e["raw_sample"] - t[i]) / ms, (e["sample"] - t[i]) / ms))
finally:
    shutil.rmtree(work, ignore_errors=True)
r = np.array([(g, a, b) for _c, g, a, b in rows])
print(f"{prof} tier_b/{variant} {n} items, {len(rows)} matched drum events")
for lo, hi in ((0, 2), (2, 10), (10, 30), (30, 999)):
    m = (r[:, 0] >= lo) & (r[:, 0] < hi)
    if m.sum() < 5:
        continue
    a, b = r[m, 1], r[m, 2]

    def p95(x):
        return np.percentile(np.abs(x - np.median(x)), 95)

    print(
        f"  nearest other candidate {lo:>3}-{hi:<3} ms: n={m.sum():5d}  raw |err|<5ms {np.mean(np.abs(a) < 5):.2f} p95c {p95(a):5.1f}   refined |err|<5ms {np.mean(np.abs(b) < 5):.2f} p95c {p95(b):5.1f}"
    )
