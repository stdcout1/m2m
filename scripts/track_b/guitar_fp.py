"""The guitar chart's false onsets by distance to the nearest truth onset, and the worst songs (docs/tracks/B.md 3.5). Run from the checkout: python -I scripts/track_b/guitar_fp.py"""

import collections
import gzip
import json
from pathlib import Path

import numpy as np

from m2m import splitmetrics as sm
from m2m.jsonio import read_json

CH = Path("shared/cache/split/charts")
sets = {
    "rock": ("split+rock+oracle_stems", "shared/datasets/tier_b_rock"),
    "pop": ("split+pop+oracle_stems", "shared/datasets/tier_b_pop"),
    "slakh": ("split+slakhtest+oracle_stems", "shared/datasets/tier_b_slakh_test_split"),
}
for name, (var, ds) in sets.items():
    ds = Path(ds)
    idx = {i["id"]: i for i in read_json(ds / "index.json")["items"]}
    C = collections.Counter()
    N = 0
    per_song = []
    for f in sorted((CH / var).glob("*.json.gz")):
        iid = f.name[:-8].replace("__", "/")
        if iid not in idx:
            continue
        doc = json.load(gzip.open(f, "rt"))
        tr = read_json(ds / idx[iid]["truth"])
        sr = doc["audio"]["sample_rate"]
        ch = [c for c in doc["charts"] if c["id"] == "guitar.expert"]
        if not ch:
            continue
        by = {e["id"]: e for e in doc["events"]}
        co = sm.chart_onsets(ch[0], by, doc["tempo_map"], sr).onsets
        to = sm.truth_onsets(tr["events"], "guitar", sr)
        pairs = sm._pairs(to, co, sr, 50.0)
        used = {j for _i, j in pairs}
        ts = np.array([o.sample for o in to])
        tused = np.zeros(len(to), bool)
        for i, _j in pairs:
            tused[i] = True
        fp = 0
        for j, o in enumerate(co):
            N += 1
            if j in used:
                C["matched"] += 1
                continue
            fp += 1
            d = np.abs(ts - o.sample) / sr * 1000 if len(ts) else np.array([1e9])
            k = int(np.argmin(d))
            if d[k] <= 50:
                C["fp: truth onset within 50 ms already taken (double)"] += 1
            elif d[k] <= 150:
                C["fp: nearest truth 50-150 ms"] += 1
            else:
                C["fp: no truth onset within 150 ms"] += 1
        per_song.append((fp / len(co) if co else 0, iid, len(co), len(to)))
    print(name, N, {k: f"{v / N:.3f}" for k, v in sorted(C.items())})
    per_song.sort(reverse=True)
    print(
        "  worst songs (fp share, id, chart, truth):",
        [(round(a, 2), b[-20:], c, d) for a, b, c, d in per_song[:5]],
    )
