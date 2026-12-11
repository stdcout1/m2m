"""Score selection variants against a Tier H set (track H; m2m.human.score).

Usage: score.py SET_DIR WORK_ROOT [--split train] [--variants default,layered,...]
                [--modes dance-single] [--out shared/results/H]

Needs each item already run once in WORK_ROOT (scripts/track_h/run_items.py); every variant
then replays only the selection. Writes shared/results/H/<dataset>/<UTC>_<sha>.json with the
rows per song, variant, human chart and pairing, and prints the table of means over songs.
"""

import argparse
import datetime
import json
import subprocess
from pathlib import Path

import numpy as np

from m2m import closeness
from m2m.human import score
from m2m.jsonio import read_json, write_json

KEYS = [
    *(f"f1_{t}ms" for t in closeness.TOLERANCES_MS),
    *(f"precision_{t}ms" for t in closeness.TOLERANCES_MS),
    *(f"recall_{t}ms" for t in closeness.TOLERANCES_MS),
    "density_ratio",
    "density_corr",
    "nps_ours",
    "nps_human",
    "offset_ms",
    "pair_mad_ms",
    "hold_precision",
    "hold_recall",
    "hold_end_within_100ms",
]


def git_sha() -> str:
    sha = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True
    ).stdout.strip()
    dirty = subprocess.run(
        ["git", "status", "--porcelain", "--untracked-files=no"], capture_output=True, text=True
    ).stdout.strip()
    return sha + ("-dirty" if dirty else "")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("set_dir", type=Path)
    ap.add_argument("work_root", type=Path)
    ap.add_argument("--split", default="train")
    ap.add_argument("--variants", default="default," + ",".join(score.C_RULES))
    ap.add_argument("--modes", default="dance-single")
    ap.add_argument("--out", type=Path, default=Path("shared/results/H"))
    a = ap.parse_args()
    index = read_json(a.set_dir / "index.json")
    runs = {}
    for line in (a.work_root / "runs.jsonl").read_text().splitlines():
        r = json.loads(line)
        if r.get("ok"):
            runs[r["item"]] = r
    items = [
        i for i in index["items"] if (a.split == "all" or i["split"] == a.split) and i["id"] in runs
    ]
    variants = a.variants.split(",")
    modes = tuple(m for m in a.modes.split(",") if m)
    rows = []
    replays = {}
    for it in items:
        human = read_json(a.set_dir / it["human"])
        sr = human["sample_rate"]
        humans = score.human_charts(human, modes)
        for v in variants:
            rep = score.replay(a.set_dir, it, a.work_root, v)
            replays[(it["id"], v)] = rep["recomputed"]
            ours = score.whole_song_tiers(rep["chart"])
            for r in score.score_song(ours, humans, sr):
                r.update(item=it["id"], song=it["song"], variant=v)
                rows.append(r)
            print(f"{it['song'][:30]:30s} {v:14s} recomputed {rep['recomputed']}", flush=True)
    stamp = datetime.datetime.now(datetime.UTC).strftime("%Y%m%dT%H%M%SZ")
    out = a.out / index["dataset"].split("@")[0] / f"{stamp}_{git_sha()}.json"
    write_json(
        out,
        {
            "dataset": index["dataset"],
            "split": a.split,
            "modes": list(modes),
            "variants": variants,
            "items": [i["id"] for i in items],
            "rows": rows,
        },
    )
    print(out)
    # Means over songs (each song: mean over its human charts), by pairing.
    for pairing in ("name", "density"):
        print(f"\npairing by {pairing}: mean over {len(items)} songs")
        print(f"{'variant':14s} " + " ".join(f"{k[:14]:>14s}" for k in KEYS[:4] + KEYS[12:17]))
        per = {}
        for v in variants:
            songs = []
            for it in items:
                rr = [r for r in rows if r["variant"] == v and r["item"] == it["id"]]
                songs.append(score.song_means(rr, pairing, KEYS))
            per[v] = songs
            agg = closeness.aggregate(songs, KEYS)
            print(
                f"{v:14s} "
                + " ".join(
                    f"{agg[k]:14.3f}" if agg[k] is not None else f"{'-':>14s}"
                    for k in KEYS[:4] + KEYS[12:17]
                )
            )
        for v in variants:
            if v == "default":
                continue
            d = closeness.paired(
                [s["f1_20ms"] for s in per[v]], [s["f1_20ms"] for s in per["default"]]
            )
            d50 = closeness.paired(
                [s["f1_50ms"] for s in per[v]], [s["f1_50ms"] for s in per["default"]]
            )
            print(
                f"  {v} - default: F1@20 {d['mean']:+.3f} {np.round(d['ci'], 3)}  F1@50 {d50['mean']:+.3f} {np.round(d50['ci'], 3)}"
            )


if __name__ == "__main__":
    main()
