"""Drum recall by truth strength and class, and the detector's candidate recall (docs/tracks/B.md 3.4). Run from the checkout: python -I scripts/track_b/drum_recall.py"""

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
    "rock_live": ("split+rock_live+oracle_stems", "shared/datasets/tier_b_rock_live"),
}
for name, (var, ds) in sets.items():
    ds = Path(ds)
    idx = {i["id"]: i for i in read_json(ds / "index.json")["items"]}
    C = collections.defaultdict(lambda: [0, 0])
    cand = [0, 0]
    for f in sorted((CH / var).glob("*.json.gz")):
        iid = f.name[:-8].replace("__", "/")
        if iid not in idx:
            continue
        doc = json.load(gzip.open(f, "rt"))
        sr = doc["audio"]["sample_rate"]
        ch = [c for c in doc["charts"] if c["id"] == "drums.expert"]
        if not ch:
            continue
        tr = read_json(ds / idx[iid]["truth"])
        by = {e["id"]: e for e in doc["events"]}
        co = sm.chart_onsets(ch[0], by, doc["tempo_map"], sr).onsets
        tev = sorted([e for e in tr["events"] if e["stem"] == "drums"], key=lambda e: e["sample"])
        to = sm.truth_onsets(tr["events"], "drums", sr)
        hit = {i for i, _j in sm._pairs(to, co, sr, 50.0)}
        # candidates: all drum events in the doc (before selection)
        cs = np.array(
            sorted(
                e["sample"]
                for e in doc["events"]
                if e.get("stem") in ("drums", None)
                and e["class"] in ("kick", "snare", "hihat", "cymbal", "tom", "click")
            )
        )
        for i, o in enumerate(to):
            st = max(e["strength"] for e in tev if abs(e["sample"] - o.sample) <= 0.02 * sr)
            q = "soft<0.4" if st < 0.4 else ("mid<0.7" if st < 0.7 else "loud")
            C[q][0] += i in hit
            C[q][1] += 1
            for c in o.classes:
                C["class " + c][0] += i in hit
                C["class " + c][1] += 1
            near = len(cs) and np.min(np.abs(cs - o.sample)) <= 0.05 * sr
            cand[0] += bool(near)
            cand[1] += 1
    print(
        name,
        "candidate recall@50",
        round(cand[0] / cand[1], 3),
        {k: (round(v[0] / v[1], 3), v[1]) for k, v in sorted(C.items())},
    )
