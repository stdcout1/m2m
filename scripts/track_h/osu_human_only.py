"""Human-only scores on every osu! set (no separation needed), content-blind.

Usage: python -I scripts/track_h/osu_human_only.py shared/datasets/osu

Per song (one per distinct audio file, at least two 4K charts): the human ceiling, F1 at 5, 10,
20 and 50 ms between charts adjacent in density (the sparser standing in for ours; osu! has no
level), mean over the song's adjacent pairs; and the ladder of onsets per second. Prints
per-genre means with 95 % bootstrap intervals over songs: no title, name or note leaves it.
"""

import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from m2m import closeness as cl
from m2m.human.sets import OSU_GENRES, osu_inventory
from m2m.metrics import bootstrap_ci

SR = 44100


def arrays(c) -> dict:
    s = np.array([round(n.time * SR) for n in c.notes], dtype=np.int64)
    e = np.array([round(n.end_time * SR) if n.end_time is not None else -1 for n in c.notes])
    o = np.argsort(s, kind="stable")
    return {"start": s[o], "end": e[o]}


def main() -> None:
    per = defaultdict(lambda: defaultdict(list))
    for r in osu_inventory(Path(sys.argv[1])):
        if "error" in r or len(r["charts"]) < 2:
            continue
        g = OSU_GENRES.get(r["genre"], r["genre"])
        cs = [arrays(c) for c in r["charts"]]
        nps = []
        for c in cs:
            on = cl.onsets(c["start"], None, SR)[0]
            nps.append(len(on) / max(1e-9, (on[-1] - on[0]) / SR))
        order = np.argsort(nps)
        pairs = []
        for a, b in zip(order, order[1:], strict=False):
            pairs.append(cl.song(cs[a], cs[b], SR))
        for t in cl.TOLERANCES_MS:
            per[g][f"f1_{t}ms"].append(float(np.mean([p[f"f1_{t}ms"] for p in pairs])))
        per[g]["charts"].append(len(cs))
        per[g]["nps_min"].append(float(min(nps)))
        per[g]["nps_max"].append(float(max(nps)))
        per[g]["adjacent_ratio"].append(float(np.median(np.diff(np.log(sorted(nps))))))
    print(
        "| genre | songs | charts per song | ceiling F1 5 ms | 10 ms | 20 ms | 50 ms | "
        "nps sparsest | nps densest | step between adjacent (x) |"
    )
    print("|---|---|---|---|---|---|---|---|---|---|")
    for g, d in sorted(per.items()):

        def f(k, dp=3, d=d):
            m = float(np.mean(d[k]))
            ci = bootstrap_ci(d[k])
            return f"{m:.{dp}f} [{ci[0]:.{dp}f}, {ci[1]:.{dp}f}]" if ci else f"{m:.{dp}f}"

        step = float(np.exp(np.mean(d["adjacent_ratio"])))
        print(
            f"| {g} | {len(d['charts'])} | {np.mean(d['charts']):.1f} | {f('f1_5ms')} | "
            f"{f('f1_10ms')} | {f('f1_20ms')} | {f('f1_50ms')} | {f('nps_min', 2)} | "
            f"{f('nps_max', 2)} | {step:.2f} |"
        )


if __name__ == "__main__":
    main()
