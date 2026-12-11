"""The musicality family on a Tier H set: our tiers and per-part maps against the human band
(track H, docs/tracks/H/musicality.md).

Usage: musicality_table.py [--sets sm,bms] [--split train] [--out FILE.json]

Per set: the human band of every chart key per tier (10th to 90th percentile over the human
charts named for that tier, on the split's songs; keys that need our analysis only on songs
with our chart), and per tier our whole-song charts' mean over songs and the share of our songs
inside the band; the same for our per-part maps (pooled over parts, tier by the chart's own).
Also the pair and ladder keys, and the cost of one song's whole family. Aggregates only.
"""

import argparse
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
from musicality_common import items, part_maps, read_retry, song_of

from m2m.jsonio import write_json
from m2m.scorecard import core
from m2m.scorecard import musicality as mu

FAM = [m for m in core.REGISTRY.values() if m.family == mu.FAMILY]
CHART = [m for m in FAM if m.kind == "chart"]
PAIR = [m for m in FAM if m.kind == "pair"]
LADDER = [m for m in FAM if m.kind == "ladder"]


def chart_keys(n: core.Notes, song: core.Song) -> dict:
    out = {}
    for m in CHART:
        if core.unmet(m.needs, n, song):
            continue
        out.update({k: v for k, v in m.fn(n, song).items() if v is not None})
    return out


def score_set(name: str, split: str) -> dict:
    human = defaultdict(list)  # (key, tier) -> values
    ours = defaultdict(dict)  # (key, tier) -> item -> value (whole song)
    parts = defaultdict(lambda: defaultdict(list))  # (key, tier) -> item -> values (part maps)
    pairs = defaultdict(lambda: defaultdict(list))  # (key, tier) -> item -> values
    ladder = defaultdict(list)  # key -> values over songs and ladders
    n_songs = n_ours = 0
    t0 = time.time()
    for it, set_dir, doc in items(name):
        if split != "all" and it["split"] != split:
            continue
        n_songs += 1
        song = song_of(set_dir, it, doc)
        humans = core.humans(read_retry(set_dir / it["human"]))
        for h in humans:
            if h.tier:
                for k, v in chart_keys(h, song).items():
                    human[(k, h.tier)].append(v)
        if doc is None:
            continue
        n_ours += 1
        tiers = core.whole_song(doc)
        for tier, n in tiers.items():
            for k, v in chart_keys(n, song).items():
                ours[(k, tier)][it["id"]] = v
            for m in PAIR:
                for h in humans:
                    if h.tier == tier and not core.unmet(m.needs, n, song):
                        for k, v in m.fn(n, h, song).items():
                            if v is not None:
                                pairs[(k, tier)][it["id"]].append(v)
        by_part = defaultdict(dict)
        for cid, n in part_maps(doc).items():
            for k, v in chart_keys(n, song).items():
                parts[(k, n.tier)][it["id"]].append(v)
            by_part[cid.rsplit(".", 1)[0]][n.tier] = n
        for m in LADDER:
            for lad in [tiers, *by_part.values()]:
                for k, v in m.fn(lad, humans, song).items():
                    if v is not None:
                        ladder[k].append(v)
        print(f"{name}: song {n_songs} ({n_ours} ours), {time.time() - t0:.0f} s", flush=True)
    return {
        "songs": n_songs,
        "songs_ours": n_ours,
        "human": {f"{k}@{t}": v for (k, t), v in human.items()},
        "ours": {f"{k}@{t}": v for (k, t), v in ours.items()},
        "parts": {
            f"{k}@{t}": {i: float(np.mean(v)) for i, v in d.items()} for (k, t), d in parts.items()
        },
        "pairs": {
            f"{k}@{t}": {i: float(np.mean(v)) for i, v in d.items()} for (k, t), d in pairs.items()
        },
        "ladder": dict(ladder),
    }


AUDIO_KEYS = ("coverage_gap_s", "notes_in_silence", "loudness_corr", "loop_rate")


def ch_part_bands(split: str) -> dict:
    """Clone Hero's human charts per instrument: the audio-only keys and loop_rate (on the
    chart's own beats: no tempo map of ours there), (key, instrument, tier) -> values."""
    out = defaultdict(list)
    for it, set_dir, _ in items("ch"):
        if split != "all" and it["split"] != split:
            continue
        song = song_of(set_dir, it, None)
        for h in core.humans(read_retry(set_dir / it["human"])):
            inst = (h.mode or "").removeprefix("ch-")
            if h.tier and inst:
                for k, v in chart_keys(h, song).items():
                    if k in AUDIO_KEYS:
                        out[f"{k}@{inst}.{h.tier}"].append(v)
    return dict(out)


def our_part_values(name: str, split: str) -> dict:
    """Our per-part maps' values per (key, instrument, tier), mean per song."""
    out = defaultdict(lambda: defaultdict(list))
    for it, set_dir, doc in items(name, with_ours=True):
        if split != "all" and it["split"] != split:
            continue
        song = song_of(set_dir, it, doc)
        for cid, n in part_maps(doc).items():
            for k, v in chart_keys(n, song).items():
                if k in AUDIO_KEYS:
                    out[f"{k}@{cid}"][it["id"]].append(v)
    return {k: {i: float(np.mean(v)) for i, v in d.items()} for k, d in out.items()}


def cost(name: str) -> dict:
    """Wall time of one song's whole family: level, every key on our charts and on the human
    charts (a fresh Song, so the audio is loaded and analysed once inside the timing)."""
    it, set_dir, doc = next(items(name, with_ours=True))
    t0 = time.perf_counter()
    song = song_of(set_dir, it, doc)
    humans = core.humans(read_retry(set_dir / it["human"]))
    charts = [*core.whole_song(doc).values(), *part_maps(doc).values()]
    t_load = time.perf_counter()
    mu.level(song)
    t_level = time.perf_counter()
    for n in charts + humans:
        chart_keys(n, song)
    tiers = core.whole_song(doc)
    for m in PAIR:
        for h in humans:
            if h.tier in tiers:
                m.fn(tiers[h.tier], h, song)
    for m in LADDER:
        m.fn(tiers, humans, song)
    t_end = time.perf_counter()
    return {
        "set": name,
        "audio_s": song.num_samples / song.sample_rate,
        "charts_ours": len(charts),
        "charts_human": len(humans),
        "load_s": t_load - t0,
        "level_s": t_level - t_load,
        "keys_s": t_end - t_level,
        "total_s": t_end - t0,
    }


def fmt(x):
    return "–" if x is None else f"{x:.3g}"


def table(results: dict) -> None:
    keys = sorted({k.split("@")[0] for r in results.values() for k in r["ours"]})
    for k in keys:
        d = core.KEYS[k]
        print(f"\n`{k}` ({d.ref}, {d.direction})")
        cols = []
        for name in results:
            cols += [
                f"{name} band",
                f"{name} ours",
                f"{name} in",
                f"{name} parts",
                f"{name} parts in",
            ]
        print("| tier | " + " | ".join(cols) + " |")
        print("|---|" + "---|" * len(cols))
        for tier in core.TIERS:
            cells = []
            for r in results.values():
                band = core.band(r["human"].get(f"{k}@{tier}", []))
                ours = list(r["ours"].get(f"{k}@{tier}", {}).values())
                parts = list(r["parts"].get(f"{k}@{tier}", {}).values())
                cells += [
                    f"{band[0]:.3g} to {band[1]:.3g} ({len(r['human'].get(f'{k}@{tier}', []))})"
                    if band
                    else "–",
                    f"{fmt(np.mean(ours)) if ours else '–'} ({len(ours)})",
                    f"{np.mean([band[0] <= v <= band[1] for v in ours]):.2f}"
                    if band and ours
                    else "–",
                    f"{fmt(np.mean(parts)) if parts else '–'} ({len(parts)})",
                    f"{np.mean([band[0] <= v <= band[1] for v in parts]):.2f}"
                    if band and parts
                    else "–",
                ]
            print(f"| {tier} | " + " | ".join(cells) + " |")
    for name, r in results.items():
        for k, d in r["pairs"].items():
            v = list(d.values())
            print(f"{name} pair {k}: mean {np.mean(v):.3f} over {len(v)} songs")
        for k, v in r["ladder"].items():
            print(f"{name} ladder {k}: mean {np.mean(v):.3f} over {len(v)} ladders")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sets", default="sm,bms")
    ap.add_argument("--split", default="train")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    results = {name: score_set(name, a.split) for name in a.sets.split(",")}
    costs = [cost(name) for name in a.sets.split(",")]
    ch = ch_part_bands(a.split)
    parts_sm = our_part_values("sm", a.split)
    table(results)
    print("\nOur StepMania per-part maps against Clone Hero's human charts of the same part")
    print("| key | map | CH band (charts) | ours SM (songs) | ours inside |")
    print("|---|---|---|---|---|")
    for kk in sorted(parts_sm):
        band = core.band(ch.get(kk, []))
        v = list(parts_sm[kk].values())
        k, cid = kk.split("@")
        inside = f"{np.mean([band[0] <= x <= band[1] for x in v]):.2f}" if band else "–"
        b = f"{band[0]:.3g} to {band[1]:.3g} ({len(ch[kk])})" if band else "–"
        print(f"| `{k}` | {cid} | {b} | {np.mean(v):.3g} ({len(v)}) | {inside} |")
    for c in costs:
        print(
            f"cost {c['set']}: {c['audio_s']:.0f} s of audio, {c['charts_ours']} charts of ours"
            f" + {c['charts_human']} human: load {c['load_s']:.2f} s, level {c['level_s']:.2f} s,"
            f" keys {c['keys_s']:.2f} s, total {c['total_s']:.2f} s"
        )
    if a.out:
        write_json(
            a.out,
            {
                "split": a.split,
                "results": results,
                "cost": costs,
                "ch_part_bands": ch,
                "sm_part_values": parts_sm,
            },
        )


if __name__ == "__main__":
    main()
