"""Bass events' place on the lattice: residual from the grid and the on-grid share, per set and
per song beside the drums' (docs/tracks/B.md 3.2). Run from the checkout:
python -I scripts/track_b/bass_grid.py"""

import glob
import gzip
import json

import numpy as np

for var in ("split+rock+oracle_stems", "split+pop+oracle_stems", "split+slakhtest+oracle_stems"):
    res, on, rows = [], [], []
    for f in sorted(glob.glob(f"shared/cache/split/charts/{var}/*.json.gz")):
        doc = json.load(gzip.open(f, "rt"))
        b = [e for e in doc["events"] if e.get("stem") == "bass"]
        d = [e for e in doc["events"] if e.get("class") in ("kick", "snare", "hihat")]
        res += [e.get("residual_samples", np.nan) / 44.1 for e in b]
        on += [bool(e.get("on_grid")) for e in b]
        if b and d:
            rows.append(
                (
                    round(np.mean([bool(e.get("on_grid")) for e in b]), 2),
                    round(np.mean([bool(e.get("on_grid")) for e in d]), 2),
                )
            )
    r = np.array(res, dtype=float)
    r = r[np.isfinite(r)]
    print(
        var,
        "bass on grid",
        round(float(np.mean(on)), 3),
        "residual ms p10/p50/p90",
        np.round(np.percentile(r, [10, 50, 90]), 1),
        "beyond 12 ms",
        round(float(np.mean(np.abs(r) > 12)), 3),
    )
    print("  songs (bass on grid, drums on grid), lowest first:", sorted(rows)[:8])
