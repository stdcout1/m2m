"""Closeness of whole-song charts under selector settings, by replay on the cached train songs.

Usage: sweep.py SPEC.json OUT.json [--sets bms,sm,osu] [--jobs 10]

SPEC: {variant: split_v1 params over the default profile's}; `base` ({}) is always added.
Per song: the mean over its human charts of onset F1 paired by density, as the scorecard's
headline. Prints each variant's paired difference from `base` with a 95 % bootstrap over songs,
and how many of our notes lie in the charts (a density change would confound the comparison).
"""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from m2m import closeness as cl
from m2m import replay
from m2m.jsonio import read_json
from m2m.metrics import _match
from m2m.scorecard import core, run

TOLS = (10, 20, 50)


def song(job):
    name, item, work, spec = job
    set_dir = Path(f"shared/datasets/tier_h_{name}")
    hdoc = read_json(set_dir / item["human"])
    humans = [h for h in core.humans(hdoc, run.SET_MODES[f"tier_h_{name}"]) if not h.instrument]
    if not humans:
        return name, item["id"], None
    inp = replay.inputs(Path(work), profile="default")
    sr = inp.audio.sample_rate
    events = [*inp.events, *(inp.split_events or [])]
    out = {}
    for v, params in spec.items():
        whole, _ = run._notes(
            replay.select(inp, "split_wide_pool", params), events, inp.tempo_map, sr
        )
        ons = {t: cl.onsets(n.start, None, sr)[0] for t, n in whole.items()}
        row = {f"n_{t}": len(o) for t, o in ons.items()}
        f = {t: [] for t in TOLS}
        for h, how, tier in run.pairings(whole, humans, sr):
            if how != "density":
                continue
            hs = cl.onsets(h.start, None, sr)[0]
            o = ons[tier]
            o = o[(o >= hs[0] - sr) & (o <= hs[-1] + sr)]
            for t in TOLS:
                f[t].append(2 * len(_match(hs, o, sr, t)) / max(1, len(hs) + len(o)))
        row.update({f"f1_{t}": float(np.mean(f[t])) for t in TOLS})
        out[v] = row
    return name, item["id"], out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--sets", default="bms,sm,osu")
    ap.add_argument("--jobs", type=int, default=10)
    a = ap.parse_args()
    spec = {"base": {}, **json.loads(a.spec.read_text())}
    jobs = []
    for name in a.sets.split(","):
        work = Path(f"shared/cache/track_h/work_{name}")
        rows = [json.loads(x) for x in (work / "runs.jsonl").read_text().splitlines()]
        works = {r["item"]: r["work"] for r in rows if r["ok"]}
        for it in read_json(Path(f"shared/datasets/tier_h_{name}") / "index.json")["items"]:
            if it["split"] == "train" and it["id"] in works:
                jobs.append((name, it, works[it["id"]], spec))
    res = {}
    with ProcessPoolExecutor(a.jobs) as ex:
        for name, i, out in ex.map(song, jobs):
            if out:
                res.setdefault(name, {})[i] = out
    a.out.write_text(json.dumps(res))
    rng = np.random.default_rng(0)
    print(
        f"{'variant':22s}"
        + "".join(f"{n + ' ' + str(len(res[n])):>26s}" for n in res)
        + "   mean@20  @50  notes"
    )
    for v in spec:
        cells, m20, m50, ratio = [], [], [], []
        for n in res:
            d = np.array([s[v]["f1_20"] - s["base"]["f1_20"] for s in res[n].values()])
            lvl = np.mean([s[v]["f1_20"] for s in res[n].values()])
            b = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(2000)]
            lo, hi = np.percentile(b, [2.5, 97.5])
            cells.append(f"{lvl:.3f} {d.mean():+.3f}[{lo:+.3f},{hi:+.3f}]")
            m20.append(d.mean())
            m50.append(np.mean([s[v]["f1_50"] - s["base"]["f1_50"] for s in res[n].values()]))
            keys = [k for k in next(iter(res[n].values()))["base"] if k.startswith("n_")]
            tot = [sum(s[u][k] for s in res[n].values() for k in keys) for u in (v, "base")]
            ratio.append(tot[0] / tot[1])
        print(
            f"{v:22s}"
            + "".join(f"{c:>26s}" for c in cells)
            + f"   {np.mean(m20):+.4f} {np.mean(m50):+.4f} {np.mean(ratio):.3f}"
        )


if __name__ == "__main__":
    main()
