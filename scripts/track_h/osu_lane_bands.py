"""osu!mania 4K human bands of the playability family's lane keys, per tier, content-blind.

Usage: python -I scripts/track_h/osu_lane_bands.py shared/datasets/osu

Runs every chart metric of m2m.scorecard.playability on every 4K chart of every set (tier by
the difficulty's name, m2m.closeness.tier_by_name; charts with no tier name are left out) and
prints the 10th to 90th percentile per tier and genre. Numbers only.
"""

import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from m2m.closeness import tier_by_name
from m2m.human.sets import OSU_GENRES, osu_inventory
from m2m.scorecard import (
    core,
    playability,  # noqa: F401 - registers the family
)

SR = 44100
KEYS = ("jack_rate", "anchor_rate", "chord_share", "hand_balance", "flam_rate", "peak_nps")


def notes_of(c) -> core.Notes:
    rows = sorted(
        (
            round(n.time * SR),
            n.lane,
            round(n.end_time * SR) if n.end_time is not None else -1,
        )
        for n in c.notes
    )
    return core.Notes(
        id="x",
        source="human",
        sample_rate=SR,
        start=np.array([r[0] for r in rows], dtype=np.int64),
        end=np.array([r[2] for r in rows], dtype=np.int64),
        lane=np.array([r[1] for r in rows], dtype=np.int64),
        n_lanes=c.lanes,
        tier=tier_by_name(c.difficulty or ""),
    )


def main() -> None:
    vals = defaultdict(list)
    metrics = [m for m in core.REGISTRY.values() if m.family == "playability" and m.kind == "chart"]
    for r in osu_inventory(Path(sys.argv[1])):
        if "error" in r:
            continue
        g = OSU_GENRES.get(r["genre"], r["genre"])
        for c in r["charts"]:
            n = notes_of(c)
            if n.tier is None:
                continue
            last = int(n.end.max()) if (n.end >= 0).any() else 0
            song = core.Song(
                item="x",
                sample_rate=SR,
                num_samples=max(int(n.start[-1]), last) + SR,
                audio_path=None,
            )
            out = {}
            for m in metrics:
                if core.unmet(m.needs, n, song):
                    continue
                try:
                    out.update(m.fn(n, song))
                except Exception:  # noqa: BLE001 - counted by absence, never printed
                    pass
            for k in KEYS:
                if out.get(k) is not None:
                    vals[(k, n.tier, "all")].append(out[k])
                    vals[(k, n.tier, g)].append(out[k])
    for k in KEYS:
        print(f"\n{k} (osu!mania 4K, 10th to 90th percentile; charts)")
        print("| genre | easy | normal | hard | expert |")
        print("|---|---|---|---|---|")
        for g in ("all", "electronic", "pop", "rock", "hip hop"):
            cells = []
            for t in core.TIERS:
                v = vals.get((k, t, g), [])
                cells.append(
                    f"{np.percentile(v, 10):.2f} to {np.percentile(v, 90):.2f} ({len(v)})"
                    if len(v) >= 5
                    else "–"
                )
            print(f"| {g} | " + " | ".join(cells) + " |")


if __name__ == "__main__":
    main()
