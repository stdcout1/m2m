"""Bass recall on repeated against changing pitches, and guitar chart onsets unmatched at 50 ms (docs/tracks/B.md 3.2). Run from the checkout: python -I scripts/track_b/rock_loss.py"""

import gzip
import json
import sys
from pathlib import Path

import numpy as np

from m2m import chartmetrics
from m2m.jsonio import read_json

CH = Path("shared/cache/split/charts")
sets = {
    "rock": ("split+rock+oracle_stems", "shared/datasets/tier_b_rock"),
    "pop": ("split+pop+oracle_stems", "shared/datasets/tier_b_pop"),
    "slakh": ("split+slakhtest+oracle_stems", "shared/datasets/tier_b_slakh_test_split"),
}
if len(sys.argv) > 1:
    sets = {k: v for k, v in sets.items() if k in sys.argv[1:]} | {
        k: tuple(a.split(":")) for k, a in [x.split("=") for x in sys.argv[1:] if "=" in x]
    }


def match(t, c, tol):
    # greedy nearest one-to-one
    c = np.sort(c)
    used = np.zeros(len(c), bool)
    hit = np.zeros(len(t), bool)
    for i in np.argsort(t):
        k = np.searchsorted(c, t[i])
        best = None
        for j in (k - 1, k):
            if (
                0 <= j < len(c)
                and not used[j]
                and abs(c[j] - t[i]) <= tol
                and (best is None or abs(c[j] - t[i]) < abs(c[best] - t[i]))
            ):
                best = j
        if best is not None:
            used[best] = True
            hit[i] = True
    return hit, used


for name, (var, ds) in sets.items():
    ds = Path(ds)
    idx = {i["id"]: i for i in read_json(ds / "index.json")["items"]}
    R = {"bass_rep": [0, 0], "bass_chg": [0, 0], "bass_rep_fast": [0, 0]}
    G = {"in_note": 0, "gap": 0, "n": 0, "unm": 0}
    for f in sorted((CH / var).glob("*.json.gz")):
        iid = f.name[:-8].replace("__", "/")
        if iid not in idx:
            continue
        doc = json.load(gzip.open(f, "rt"))
        tr = read_json(ds / idx[iid]["truth"])
        sr = doc["audio"]["sample_rate"]
        tol = 0.05 * sr
        by = {e["id"]: e for e in doc["events"]}
        ch = {c["id"]: c for c in doc["charts"]}
        if "bass.expert" in ch:
            cb = chartmetrics.note_times(ch["bass.expert"], by, doc["tempo_map"])
            tb = sorted([e for e in tr["events"] if e["stem"] == "bass"], key=lambda e: e["sample"])
            t = np.array([e["sample"] for e in tb], float)
            hit, _ = match(t, cb, tol)
            for k, e in enumerate(tb):
                prev = tb[k - 1] if k else None
                rep = (
                    prev is not None
                    and prev.get("pitch_midi") == e.get("pitch_midi")
                    and (e["sample"] - prev["sample"]) < 0.4 * sr
                )
                key = "bass_rep" if rep else "bass_chg"
                R[key][0] += hit[k]
                R[key][1] += 1
                if rep and (e["sample"] - prev["sample"]) < 0.2 * sr:
                    R["bass_rep_fast"][0] += hit[k]
                    R["bass_rep_fast"][1] += 1
        if "guitar.expert" in ch:
            cg = chartmetrics.note_times(ch["guitar.expert"], by, doc["tempo_map"])
            tg_ = [e for e in tr["events"] if e["stem"] == "guitar"]
            t = np.array([e["sample"] for e in tg_], float)
            _, used = match(t, cg, tol)
            cgs = np.sort(cg)
            spans = [(e["sample"], e["sample"] + e.get("duration_samples", 0)) for e in tg_]
            for j in np.nonzero(~used)[0]:
                x = cgs[j]
                inside = any(a < x < b for a, b in spans)
                G["in_note" if inside else "gap"] += 1
            G["n"] += len(cg)
            G["unm"] += int((~used).sum())
    print(
        name,
        {k: (f"{v[0] / v[1]:.3f}" if v[1] else "-", v[1]) for k, v in R.items()},
        "guitar unmatched",
        G["unm"],
        "of",
        G["n"],
        "inside a sounding guitar note",
        G["in_note"],
        "in gaps",
        G["gap"],
    )
