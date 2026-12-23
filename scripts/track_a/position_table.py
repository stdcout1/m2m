"""One row per candidate position and human chart: features, and whether the human charted it.

Usage: position_table.py SET OUT.npz [PARAMS.json]   (bms or sm: osu! maps never fit a model, docs/DECISIONS.md)

Candidates are every event grouped within 20 ms, on the grid or not, at any confidence, so the
table also says what the eligibility floors cost. Train songs with a cached run only.
"""

import json
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np

from m2m import closeness as cl
from m2m import replay
from m2m.jsonio import read_json
from m2m.metrics import _match
from m2m.scorecard import core, run
from m2m.timebase import BarGrid, TempoMap, beat_to_fraction

CLASSES = ("kick", "snare", "hihat", "tom", "cymbal")
STEMS = ("vocals", "bass", "guitar", "piano", "other")
COLS = (
    ["song", "chart", "sample", "label", "human_nps", "n_human", "chosen"]
    + [f"c_{c}" for c in CLASSES]
    + [f"s_{s}" for s in STEMS]
    + ["conf", "strength", "timing", "n_events", "on_grid", "residual_ms"]
    + ["bar", "den", "phase", "gap_prev", "gap_next", "dens_1s", "dens_4s", "intensity"]
    + ["rep_bar", "rel_strength"]
)

name, out = sys.argv[1], sys.argv[2]
PARAMS = json.loads(Path(sys.argv[3]).read_text()) if len(sys.argv) > 3 else {}
if name not in ("bms", "sm"):
    raise SystemExit("bms or sm only")
set_dir = Path(f"shared/datasets/tier_h_{name}")
work = Path(f"shared/cache/track_h/work_{name}")
runs = [json.loads(x) for x in (work / "runs.jsonl").read_text().splitlines()]
works = {r["item"]: r["work"] for r in runs if r["ok"]}
rows = []
items = [i for i in read_json(set_dir / "index.json")["items"] if i["split"] == "train"]
for si, it in enumerate(items):
    if it["id"] not in works:
        continue
    hdoc = read_json(set_dir / it["human"])
    humans = [h for h in core.humans(hdoc, run.SET_MODES[f"tier_h_{name}"]) if not h.instrument]
    if not humans:
        continue
    inp = replay.inputs(Path(works[it["id"]]), profile="default")
    sr = inp.audio.sample_rate
    events = sorted(
        [*inp.events, *(inp.split_events or [])], key=lambda e: (e["sample"], e["id"])
    )
    whole, _ = run._notes(replay.select(inp, "default", PARAMS), events, inp.tempo_map, sr)
    tier_of = {h.id: t for h, how, t in run.pairings(whole, humans, sr) if how == "density"}
    tm, bars = TempoMap(inp.tempo_map["anchors"]), BarGrid(inp.tempo_map["time_signatures"])
    groups, w = [], 0.02 * sr
    for e in events:
        if groups and e["sample"] - groups[-1][0]["sample"] <= w:
            groups[-1].append(e)
        else:
            groups.append([e])
    t = np.array([g[0]["sample"] for g in groups])
    st = np.array([max(e["strength"] for e in g) for g in groups])
    sig = [frozenset((e["stem"], e["class"]) for e in g) for g in groups]
    beats = [beat_to_fraction(max(g, key=lambda e: e["confidence"])["beat"]) for g in groups]
    where = dict(zip(beats, sig, strict=True))
    secs = inp.sections or []
    feats = []
    for i, g in enumerate(groups):
        b = beats[i]
        best = max(g, key=lambda e: e["confidence"])
        near = np.abs(t - t[i])
        peers = [where.get(b + Fraction(4 * k)) for k in (-2, -1, 1, 2)]
        inten = next(
            (
                float(s.get("intensity", 1))
                for s in secs
                if beat_to_fraction(s["start_beat"]) <= b < beat_to_fraction(s["end_beat"])
            ),
            0.5,
        )
        loc = st[near <= 2 * sr]
        feats.append(
            [max((e["confidence"] for e in g if e["class"] == c), default=0) for c in CLASSES]
            + [max((e["confidence"] for e in g if e["stem"] == s), default=0) for s in STEMS]
            + [best["confidence"], st[i], max(e["timing_confidence"] for e in g), len(g)]
            + [float(any(e["on_grid"] for e in g))]
            + [min(abs(e["residual_samples"]) for e in g) * 1000 / sr]
            + [float(bars.is_bar_line(b)), b.denominator, float(b % 4)]
            + [(t[i] - t[i - 1]) / sr if i else 2, (t[i + 1] - t[i]) / sr if i + 1 < len(t) else 2]
            + [(near <= sr / 2).sum(), (near <= 2 * sr).sum() / 4, inten]
            + [sum(1 for p in peers if p and p & sig[i]) / 4, float((loc <= st[i]).mean())]
        )
    feats = np.array(feats, float)
    for ci, h in enumerate(humans):
        hs = cl.onsets(h.start, None, sr)[0]
        k = (t >= hs[0] - sr) & (t <= hs[-1] + sr)
        lab, cho = np.zeros(len(t)), np.zeros(len(t))
        lab[[j for _, j in _match(hs, t, sr, 20)]] = 1
        ours = cl.onsets(whole[tier_of[h.id]].start, None, sr)[0]
        cho[[j for _, j in _match(ours, t, sr, 20)]] = 1
        nps = len(hs) / ((hs[-1] - hs[0]) / sr)
        head = np.column_stack(
            [np.full(len(t), si), np.full(len(t), ci), t, lab]
            + [np.full(len(t), nps), np.full(len(t), len(hs)), cho]
        )
        rows.append(np.hstack([head, feats])[k])
x = np.vstack(rows)
np.savez_compressed(out, x=x, cols=np.array(COLS))
print(name, x.shape, "songs", len(set(x[:, 0])), "charted", x[:, 3].mean().round(3))
