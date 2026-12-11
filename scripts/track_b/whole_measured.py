"""Whole-song chart precision with grid times and with the events' measured times (docs/tracks/B.md 3.3). Run from the checkout: python -I scripts/track_b/whole_measured.py"""

import gzip
import json
from pathlib import Path

import numpy as np

from m2m import chartmetrics
from m2m.jsonio import read_json

CH = Path("shared/cache/split/charts")
sets = {
    "rock": ("split+rock+oracle_stems", "shared/datasets/tier_b_rock"),
    "rock_live": ("split+rock_live+oracle_stems", "shared/datasets/tier_b_rock_live"),
    "pop": ("split+pop+oracle_stems", "shared/datasets/tier_b_pop"),
}
for name, (var, ds) in sets.items():
    ds = Path(ds)
    idx = {i["id"]: i for i in read_json(ds / "index.json")["items"]}
    acc = {"grid": [], "measured": []}
    for f in sorted((CH / var).glob("*.json.gz")):
        iid = f.name[:-8].replace("__", "/")
        if iid not in idx:
            continue
        doc = json.load(gzip.open(f, "rt"))
        by = {e["id"]: e for e in doc["events"]}
        sr = doc["audio"]["sample_rate"]
        c = next(c for c in doc["charts"] if c["id"] == "expert")
        tr = read_json(ds / idx[iid]["truth"])
        on = np.array([e["sample"] for e in tr["events"]], float)
        grid = np.asarray(chartmetrics.note_times(c, by, doc["tempo_map"]), float)
        meas = np.array([by[n["event"]]["sample"] for n in c["notes"]], float)
        acc["grid"].append(chartmetrics.onset_match(grid, on, sr))
        acc["measured"].append(chartmetrics.onset_match(meas, on, sr))
    for k, rows in acc.items():
        n = sum(r["n"] for r in rows)
        print(
            name.ljust(10),
            k.ljust(9),
            " ".join(f"P{t} {sum(r['matched'][t] for r in rows) / n:.3f}" for t in (5, 10, 20, 50)),
        )
