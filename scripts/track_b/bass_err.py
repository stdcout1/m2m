"""Bass timing error per SoundFont and patch, matched pairs at 50 ms (docs/tracks/B.md 3.6). Run from the checkout: python -I scripts/track_b/bass_err.py"""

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
    E = collections.defaultdict(list)
    for f in sorted((CH / var).glob("*.json.gz")):
        iid = f.name[:-8].replace("__", "/")
        if iid not in idx:
            continue
        doc = json.load(gzip.open(f, "rt"))
        sr = doc["audio"]["sample_rate"]
        ch = [c for c in doc["charts"] if c["id"] == "bass.expert"]
        if not ch:
            continue
        case = (
            read_json(ds / idx[iid]["file"].replace("mix.flac", "case.json"))
            if (ds / idx[iid]["file"].replace("mix.flac", "case.json")).exists()
            else {}
        )
        sf = (case.get("soundfont") or {}).get("key", "slakh")
        progs = (
            sorted({i["program"] for i in case.get("instruments", []) if i.get("part") == "bass"})
            if case
            else []
        )
        tr = read_json(ds / idx[iid]["truth"])
        by = {e["id"]: e for e in doc["events"]}
        co = sm.chart_onsets(ch[0], by, doc["tempo_map"], sr).onsets
        to = sm.truth_onsets(tr["events"], "bass", sr)
        for i, j in sm._pairs(to, co, sr, 50.0):
            e = (co[j].sample - to[i].sample) * 1000 / sr
            E[sf].append(e)
            E[f"{sf} prog {progs}"].append(e)
    for k, v in sorted(E.items()):
        v = np.array(v)
        if len(v) < 100:
            continue
        print(
            name,
            k.ljust(40),
            len(v),
            f"median {np.median(v):+.1f}",
            f"within5 {np.mean(np.abs(v) <= 5):.2f} within10 {np.mean(np.abs(v) <= 10):.2f}",
            f"p95 abs {np.percentile(np.abs(v), 95):.1f}",
        )
