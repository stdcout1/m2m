"""Guitar F1 at 50 ms with a floor on Basic Pitch's onset confidence, replayed on the kept charts (docs/tracks/B.md 3.5). Run from the checkout: python -I scripts/track_b/guitar_conf.py"""

import gzip
import json
from pathlib import Path

import numpy as np

from m2m import splitmetrics as sm
from m2m.jsonio import read_json

CH = Path("shared/cache/split/charts")
sets = {
    "pop": ("split+pop+oracle_stems", "shared/datasets/tier_b_pop"),
    "rock": ("split+rock+oracle_stems", "shared/datasets/tier_b_rock"),
    "slakh": ("split+slakhtest+oracle_stems", "shared/datasets/tier_b_slakh_test_split"),
}
for name, (var, ds) in sets.items():
    ds = Path(ds)
    idx = {i["id"]: i for i in read_json(ds / "index.json")["items"]}
    V = {"tp": [], "fp": []}
    ntruth = 0
    for f in sorted((CH / var).glob("*.json.gz")):
        iid = f.name[:-8].replace("__", "/")
        if iid not in idx:
            continue
        doc = json.load(gzip.open(f, "rt"))
        sr = doc["audio"]["sample_rate"]
        ch = [c for c in doc["charts"] if c["id"] == "guitar.expert"]
        if not ch:
            continue
        tr = read_json(ds / idx[iid]["truth"])
        by = {e["id"]: e for e in doc["events"]}
        notes = sorted(ch[0]["notes"], key=lambda n: by[n["event"]]["sample"])
        co = sm.chart_onsets(ch[0], by, doc["tempo_map"], sr).onsets
        to = sm.truth_onsets(tr["events"], "guitar", sr)
        ntruth += len(to)
        used = {j for _i, j in sm._pairs(to, co, sr, 50.0)}
        # onset confidence: max over the onset's events (match by sample proximity)
        es = np.array([by[n["event"]]["sample"] for n in notes])
        cf = np.array([by[n["event"]].get("confidence", 0) for n in notes])
        for j, o in enumerate(co):
            m = np.abs(es - o.sample) <= 0.02 * sr
            V["tp" if j in used else "fp"].append(cf[m].max() if m.any() else np.nan)
    tp = np.array(V["tp"])
    fp = np.array(V["fp"])
    print(
        name,
        "tp",
        len(tp),
        "fp",
        len(fp),
        "conf pct25/50/75 tp",
        np.round(np.nanpercentile(tp, [25, 50, 75]), 2),
        "fp",
        np.round(np.nanpercentile(fp, [25, 50, 75]), 2),
    )
    for th in (0.55, 0.6, 0.65, 0.7):
        ktp = (tp >= th).sum()
        kfp = (fp >= th).sum()
        P = ktp / (ktp + kfp)
        Rr = ktp / ntruth
        print(
            f"   keep conf>={th}: P50 {P:.3f} R50 {Rr:.3f} F1 {2 * P * Rr / (P + Rr):.3f}  (all: P {len(tp) / (len(tp) + len(fp)):.3f} R {len(tp) / ntruth:.3f})"
        )
