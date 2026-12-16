"""Score selection variants against a Tier H set (track H; m2m.human.score).

Usage: score.py SET_DIR WORK_ROOT [--split train] [--pool A|B] [--variants default,layered,...]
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

from m2m import chartmetrics, closeness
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


def _mean(v):
    v = [x for x in v if x is not None]
    return float(np.mean(v)) if v else None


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
    ap.add_argument("--pool", choices=("A", "B"), help="a held-out pool of split version 3")
    ap.add_argument("--variants", default=",".join(score.VARIANTS))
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
    if a.pool:
        items = [i for i in items if i.get("pool") == a.pool]
    variants = a.variants.split(",")
    modes = tuple(m for m in a.modes.split(",") if m)
    rows = []
    ceilings = []
    intrinsic_rows = []
    human_bands = []
    replays = {}
    for it in items:
        human = read_json(a.set_dir / it["human"])
        sr = human["sample_rate"]
        humans = score.human_charts(human, modes)
        for v in variants:
            rep = score.replay(a.set_dir, it, a.work_root, v)
            replays[(it["id"], v)] = rep["recomputed"]
            ours = score.whole_song_tiers(rep["chart"])
            if v == variants[0]:
                env = chartmetrics.envelope_for(rep["chart_path"])
                for c in score.event_ceiling(rep["chart"], humans, sr):
                    ceilings.append({**c, "item": it["id"], "song": it["song"]})
                for c in score.human_intrinsic(humans, env, sr):
                    human_bands.append({**c, "item": it["id"], "song": it["song"]})
            for tier, r in score.intrinsic(rep["chart"], env).items():
                intrinsic_rows.append({**r, "tier": tier, "item": it["id"], "variant": v})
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
            "event_ceiling": ceilings,
            "intrinsic": intrinsic_rows,
            "human_intrinsic": human_bands,
        },
    )
    print(out)
    if ceilings:
        keys = [f"event_recall_{t}ms" for t in closeness.TOLERANCES_MS]
        print(
            "event ceiling (human onsets with any event of ours, mean over charts): "
            + "  ".join(
                f"{k}={np.mean([c[k] for c in ceilings if c[k] is not None]):.3f}" for k in keys
            )
        )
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
            out = []
            for k in ("f1_20ms", "f1_50ms"):
                d = closeness.paired([s[k] for s in per[v]], [s[k] for s in per["default"]])
                if d["mean"] is None:
                    continue
                ci = (
                    ""
                    if not d["ci"] or d["ci"][0] is None
                    else f" [{d['ci'][0]:+.3f}, {d['ci'][1]:+.3f}]"
                )
                out.append(f"{k} {d['mean']:+.3f}{ci}")
            print(f"  {v} - default: " + "  ".join(out))
    print("\nintrinsic, whole-song tiers pooled (mean over songs of the mean over tiers)")
    ik = list(score.INTRINSIC_KEYS)
    print(f"{'variant':14s} " + " ".join(f"{k[:14]:>14s}" for k in ik))
    for v in [*variants, "human"]:
        songs = []
        for it in items:
            src = human_bands if v == "human" else [r for r in intrinsic_rows if r["variant"] == v]
            rr = [r for r in src if r["item"] == it["id"]]
            songs.append({k: _mean([r.get(k) for r in rr]) for k in ik})
        print(
            f"{v:14s} "
            + " ".join(
                f"{x:14.3f}" if (x := _mean([s[k] for s in songs])) is not None else f"{'-':>14s}"
                for k in ik
            )
        )


if __name__ == "__main__":
    main()
