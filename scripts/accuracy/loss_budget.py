"""Where closeness to the human charts is lost: detection, timing, the grid, or selection.

Usage: loss_budget.py [PARAMS.json] SET [SET ...]   (bms, sm, osu; train songs with a cached run)

Per human chart, paired with our tier of nearest density (the scorecard's headline pairing),
shares of the human's onsets (recall side) and of ours (precision side), averaged over songs:
- hit20: matched by our tier within 20 ms;
- late50: matched within 50 ms only (timing or a source offset);
- unselected: an eligible event lies within 20 ms, and the tier left it out (selection);
- ineligible: only an event off the grid or under the confidence floors lies within 20 ms;
- unheard: no event within 20 ms (detection).
`f1_oracle_k` replaces selection alone: as many onsets as the human's, chosen perfectly from the
eligible positions; `f1_random_k` chooses them at random. Aggregates only: no chart's contents.
"""

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from m2m import closeness as cl
from m2m import replay
from m2m.jsonio import read_json
from m2m.metrics import _match
from m2m.scorecard import core, run

ROOT = Path("shared")
ARGS = sys.argv[1:]
PARAMS = json.loads(Path(ARGS.pop(0)).read_text()) if ARGS[0].endswith(".json") else {}


def near(x, ref, tol):
    if len(ref) == 0:
        return np.zeros(len(x), bool)
    i = np.clip(np.searchsorted(ref, x), 1, max(1, len(ref) - 1))
    lo = np.abs(ref[i - 1] - x)
    hi = np.abs(ref[np.minimum(i, len(ref) - 1)] - x)
    return np.minimum(lo, hi) <= tol


def one(set_dir, item, work, modes):
    hdoc = read_json(set_dir / item["human"])
    humans = [h for h in core.humans(hdoc, modes) if not h.instrument]
    if not humans:
        return []
    inp = replay.inputs(work, profile="default")
    sr = inp.audio.sample_rate
    events = list(inp.events) + list(inp.split_events or [])
    whole, _ = run._notes(replay.select(inp, "split_wide_pool", PARAMS), events, inp.tempo_map, sr)
    elig = np.unique([e["sample"] for e in events if e["on_grid"] and e["confidence"] >= 0.5])
    every = np.unique([e["sample"] for e in events])
    rng = np.random.default_rng(0)
    out = []
    for h, how, tier in run.pairings(whole, humans, sr):
        if how != "density":
            continue
        span = (int(h.start.min()) - sr, int(h.start.max()) + sr)
        hs = cl.onsets(h.start, None, sr)[0]
        os_ = cl.onsets(whole[tier].start, None, sr)[0]
        os_ = os_[(os_ >= span[0]) & (os_ <= span[1])]
        m20 = {i for i, _ in _match(hs, os_, sr, 20)}
        m50 = {i for i, _ in _match(hs, os_, sr, 50)}
        rest = np.array([i for i in range(len(hs)) if i not in m50], int)
        t20 = 0.02 * sr
        e = near(hs[rest], elig, t20)
        a = near(hs[rest], every, t20)
        pool = cl.onsets(elig[(elig >= span[0]) & (elig <= span[1])], None, sr)[0]
        k = min(len(hs), len(pool))
        reach = len(_match(hs, pool, sr, 20))
        pick = np.sort(rng.choice(pool, k, replace=False)) if k else pool
        n = len(hs)
        out.append(
            {
                "tier": tier,
                "hit20": len(m20) / n,
                "late50": (len(m50) - len(m20)) / n,
                "unselected": e.sum() / n,
                "ineligible": (a & ~e).sum() / n,
                "unheard": (~a).sum() / n,
                "precision20": len(m20) / max(1, len(os_)),
                "f1_20": 2 * len(m20) / (n + len(os_)),
                "f1_50": 2 * len(m50) / (n + len(os_)),
                "f1_oracle_k": 2 * reach / (n + max(k, reach)),
                "f1_random_k": 2 * len(_match(hs, pick, sr, 20)) / (n + k) if k else 0,
                "density_ratio": len(os_) / n,
                "pool_ratio": len(pool) / n,
            }
        )
    return out


for name in ARGS:
    set_dir, work = ROOT / f"datasets/tier_h_{name}", ROOT / f"cache/track_h/work_{name}"
    runs = [json.loads(x) for x in (work / "runs.jsonl").read_text().splitlines()]
    works = {r["item"]: r["work"] for r in runs if r["ok"]}
    items = [
        i
        for i in read_json(set_dir / "index.json")["items"]
        if i["split"] == "train" and i["id"] in works
    ]
    songs = defaultdict(list)
    for it in items:
        rows = one(set_dir, it, Path(works[it["id"]]), run.SET_MODES[f"tier_h_{name}"])
        if rows:
            keys = [k for k in rows[0] if k != "tier"]
            songs[it["id"]] = {k: np.mean([r[k] for r in rows]) for k in keys}
    print(f"\n{name}: {len(songs)} songs")
    for k in next(iter(songs.values())):
        v = np.array([s[k] for s in songs.values()])
        print(
            f"  {k:14s} {v.mean():.3f}  (songs p10 {np.percentile(v, 10):.3f}, p90 {np.percentile(v, 90):.3f})"
        )
