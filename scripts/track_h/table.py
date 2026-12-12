"""Markdown tables from a track H scoring results file (scripts/track_h/score.py).

Usage: table.py RESULTS_JSON SET_DIR WORK_ROOT

Prints, for the variants in the file:
- closeness at 5/10/20/50 ms paired by density and by name (mean over songs, 95 % bootstrap
  interval over songs), and each variant minus the default (paired bootstrap);
- the human ceiling: the same F1 between a song's human charts at adjacent levels;
- the event ceiling, density, holds and the intrinsic keys;
- per song: which parts have energy, and whether the five rules' charts score alike.
"""

import argparse
import json
from pathlib import Path

import numpy as np

from m2m import closeness
from m2m.human import score
from m2m.jsonio import read_json

TOLS = closeness.TOLERANCES_MS


def fmt(x, ci=None, d=3, sign=False):
    if x is None:
        return "–"
    s = f"{x:+.{d}f}" if sign else f"{x:.{d}f}"
    if ci and ci[0] is not None:
        s += f" [{ci[0]:+.{d}f}, {ci[1]:+.{d}f}]" if sign else f" [{ci[0]:.{d}f}, {ci[1]:.{d}f}]"
    return s


def per_song(rows, items, variant, pairing, keys):
    out = []
    for it in items:
        rr = [
            r
            for r in rows
            if r["variant"] == variant and r["item"] == it and r["pairing"] == pairing
        ]
        out.append(
            {
                k: (
                    float(np.mean(v)) if (v := [r[k] for r in rr if r.get(k) is not None]) else None
                )
                for k in keys
            }
        )
    return out


def human_ceiling(set_dir: Path, items: list[str], modes: tuple[str, ...]) -> list[dict]:
    """Per song: F1 at each tolerance between human charts adjacent in level (the easier one
    stands in for ours), mean over the song's adjacent pairs."""
    index = {i["id"]: i for i in read_json(set_dir / "index.json")["items"]}
    out = []
    for item in items:
        human = read_json(set_dir / index[item]["human"])
        hs = sorted(
            score.human_charts(human, modes), key=lambda h: (h["level"] or 0, len(h["start"]))
        )
        sr = human["sample_rate"]
        pairs = []
        for a, b in zip(hs, hs[1:], strict=False):
            span = (int(b["start"].min()) - sr, int(b["start"].max()) + sr)
            pairs.append(closeness.song(a, b, sr, span=span))
        out.append(
            {
                f"f1_{t}ms": (float(np.mean([p[f"f1_{t}ms"] for p in pairs])) if pairs else None)
                for t in TOLS
            }
        )
    return out


def stems_with_energy(work_root: Path, song_id: str) -> list[str]:
    d = work_root / song_id / "10_stems"
    for s in d.glob("*/stems.json"):
        meta = read_json(s)
        return sorted(n for n, m in meta["stems"].items() if m.get("energy"))
    return []


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("results", type=Path)
    ap.add_argument("set_dir", type=Path)
    ap.add_argument("work_root", type=Path)
    a = ap.parse_args()
    res = read_json(a.results)
    rows, items, variants = res["rows"], res["items"], res["variants"]
    modes = tuple(res["modes"])
    f1 = [f"f1_{t}ms" for t in TOLS]
    print(f"{res['dataset']}, split {res['split']}, {len(items)} songs, modes {modes}\n")

    ceil = human_ceiling(a.set_dir, items, modes)
    agg_c = closeness.aggregate(ceil, f1)
    ev = res.get("event_ceiling", [])
    ev_song = [
        {
            f"r_{t}": float(np.mean([c[f"event_recall_{t}ms"] for c in ev if c["item"] == it]))
            for t in TOLS
        }
        for it in items
    ]
    agg_e = closeness.aggregate(ev_song, [f"r_{t}" for t in TOLS])

    for pairing in ("density", "name"):
        print(f"### Closeness F1, paired by {pairing} (mean over songs [95 % interval])\n")
        print("| variant | " + " | ".join(f"F1 {t} ms" for t in TOLS) + " |")
        print("|---|" + "---|" * len(TOLS))
        per = {
            v: per_song(
                rows,
                items,
                v,
                pairing,
                f1
                + [
                    "density_ratio",
                    "density_corr",
                    "pair_mad_ms",
                    "offset_ms",
                    "hold_recall",
                    "hold_precision",
                ],
            )
            for v in variants
        }
        for v in variants:
            ag = closeness.aggregate(per[v], f1)
            print(f"| {v} | " + " | ".join(fmt(ag[k], ag[k + "_ci"]) for k in f1) + " |")
        print(
            "| *human ceiling (adjacent levels)* | "
            + " | ".join(fmt(agg_c[k], agg_c[k + "_ci"]) for k in f1)
            + " |"
        )
        print(
            "| *event ceiling (recall)* | "
            + " | ".join(fmt(agg_e[f"r_{t}"], agg_e[f"r_{t}_ci"]) for t in TOLS)
            + " |"
        )
        print("\nEach variant minus the default (paired over songs):\n")
        print("| variant | " + " | ".join(f"ΔF1 {t} ms" for t in TOLS) + " |")
        print("|---|" + "---|" * len(TOLS))
        for v in variants:
            if v == "default":
                continue
            cells = []
            for k in f1:
                d = closeness.paired([s[k] for s in per[v]], [s[k] for s in per["default"]])
                cells.append(fmt(d["mean"], d["ci"], sign=True))
            print(f"| {v} | " + " | ".join(cells) + " |")
        print(
            "\n| variant | density ratio | density corr | pair MAD ms | offset ms | hold recall | hold precision |"
        )
        print("|---|---|---|---|---|---|---|")
        for v in variants:
            keys = [
                "density_ratio",
                "density_corr",
                "pair_mad_ms",
                "offset_ms",
                "hold_recall",
                "hold_precision",
            ]
            ag = closeness.aggregate(per[v], keys)
            print(f"| {v} | " + " | ".join(fmt(ag[k], ag[k + "_ci"], d=2) for k in keys) + " |")
        print()

    # Tiers paired by name: the ladder.
    print("### The ladder: our onsets per second over the human chart's, paired by name\n")
    print("| variant | easy | normal | hard | expert |")
    print("|---|---|---|---|---|")
    for v in variants:
        cells = []
        for t in closeness.TIERS:
            vals = []
            for it in items:
                rr = [
                    r["density_ratio"]
                    for r in rows
                    if r["variant"] == v
                    and r["item"] == it
                    and r["pairing"] == "name"
                    and r["tier"] == t
                    and r.get("density_ratio")
                ]
                if rr:
                    vals.append(float(np.mean(rr)))
            cells.append(f"{np.mean(vals):.2f} (n={len(vals)})" if vals else "–")
        print(f"| {v} | " + " | ".join(cells) + " |")

    print("\n### Intrinsic keys, whole-song tiers (mean over songs of the mean over tiers)\n")
    ik = list(score.INTRINSIC_KEYS)
    show = [
        "anchored_offset_ms",
        "onset_support_10ms",
        "onset_support_20ms",
        "layer_purity",
        "pacing_corr",
        "downbeat_coverage",
        "density_err",
    ]
    print("| variant | " + " | ".join(show) + " |")
    print("|---|" + "---|" * len(show))
    for v in [*variants, "human"]:
        src = (
            res["human_intrinsic"]
            if v == "human"
            else [r for r in res["intrinsic"] if r["variant"] == v]
        )
        songs = []
        for it in items:
            rr = [r for r in src if r["item"] == it]
            songs.append(
                {
                    k: (
                        float(np.mean(x))
                        if (x := [r.get(k) for r in rr if r.get(k) is not None])
                        else None
                    )
                    for k in ik
                }
            )
        ag = closeness.aggregate(songs, show)
        print(f"| {v} | " + " | ".join(fmt(ag[k], d=2) for k in show) + " |")

    print("\n### Per song (density pairing, F1 at 50 ms)\n")
    runs = {}
    for line in (a.work_root / "runs.jsonl").read_text().splitlines():
        r = json.loads(line)
        runs[r["item"]] = r
    print("| song | parts with energy | default | five rules (min–max) | rules +other (min–max) |")
    print("|---|---|---|---|---|")
    for it in items:
        song = runs[it]["song"]
        parts = stems_with_energy(a.work_root, runs[it]["song_id"])

        def f(v, it=it):
            rr = [
                r["f1_50ms"]
                for r in rows
                if r["variant"] == v and r["item"] == it and r["pairing"] == "density"
            ]
            return float(np.mean(rr)) if rr else None

        five = [f(v) for v in score.C_RULES if v in variants]
        oth = [f(v) for v in score.OTHER_VARIANTS if v in variants]
        rng = lambda xs: f"{min(xs):.3f}–{max(xs):.3f}" if xs and None not in xs else "–"  # noqa: E731
        print(
            f"| {song[:40]} | {', '.join(parts)} | {fmt(f('default'))} | {rng(five)} | {rng(oth)} |"
        )


if __name__ == "__main__":
    main()
