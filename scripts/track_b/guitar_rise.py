"""The guitar stem's power rise at matched and false chart onsets (docs/tracks/B.md 3.5). Run from the checkout: python -I scripts/track_b/guitar_rise.py"""

import gzip
import json
from pathlib import Path

import numpy as np

from m2m import splitmetrics as sm
from m2m.audio import read_pcm16
from m2m.jsonio import read_json

CH = Path("shared/cache/split/charts")
sets = {
    "rock": ("split+rock+oracle_stems", "shared/datasets/tier_b_rock"),
    "pop": ("split+pop+oracle_stems", "shared/datasets/tier_b_pop"),
    "slakh": ("split+slakhtest+oracle_stems", "shared/datasets/tier_b_slakh_test_split"),
}


def rise_db(x, sr, t, back=60, gap=5, fwd=40, rms=5):
    w = int(rms * sr / 1000)
    a = int(t - back * sr / 1000)
    b = int(t - gap * sr / 1000)
    c = int(t)
    d = int(t + fwd * sr / 1000)
    if a - w < 0 or d > len(x):
        return np.nan
    p = np.convolve(x[a - w : d] ** 2, np.ones(w) / w, "valid")
    pre = p[: b - a].min() + 1e-12
    post = p[c - a :].max() + 1e-12
    return 10 * np.log10(post / pre)


out = {}
for name, (var, ds) in sets.items():
    ds = Path(ds)
    idx = {i["id"]: i for i in read_json(ds / "index.json")["items"]}
    R = {"tp": [], "fp": [], "fp_near": []}
    for f in sorted((CH / var).glob("*.json.gz")):
        iid = f.name[:-8].replace("__", "/")
        if iid not in idx:
            continue
        doc = json.load(gzip.open(f, "rt"))
        sr = doc["audio"]["sample_rate"]
        ch = [c for c in doc["charts"] if c["id"] == "guitar.expert"]
        if not ch:
            continue
        stem = ds / idx[iid]["file"].replace("mix.flac", "stems/guitar.flac")
        if not stem.exists():
            continue
        x = read_pcm16(stem)[0].astype(float).mean(axis=1) / 32768
        tr = read_json(ds / idx[iid]["truth"])
        by = {e["id"]: e for e in doc["events"]}
        co = sm.chart_onsets(ch[0], by, doc["tempo_map"], sr).onsets
        to = sm.truth_onsets(tr["events"], "guitar", sr)
        used = {j for _i, j in sm._pairs(to, co, sr, 50.0)}
        for j, o in enumerate(co):
            R["tp" if j in used else "fp"].append(rise_db(x, sr, o.sample))
    for k, v in R.items():
        v = np.array([u for u in v if np.isfinite(u)])
        if len(v):
            print(
                name,
                k,
                len(v),
                "rise dB pct10/25/50/75:",
                np.round(np.percentile(v, [10, 25, 50, 75]), 1),
                "share<3dB",
                round(float(np.mean(v < 3)), 3),
                "share<1.5dB",
                round(float(np.mean(v < 1.5)), 3),
            )
