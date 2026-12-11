"""The musicality family's keys under every corruption, on real songs (track H).

Usage: musicality_corruptions.py [--set sm] [--out FILE.json]

For each song with our chart: each whole-song tier and each human chart of the song paired with
it by name, damaged by each corruption (m2m.scorecard.corrupt); each key's value before and after.
A key gets *worse* when it moves against its direction (falls for `up`, rises for `down`, leaves
the human band for `band`, fails for `check`). Prints, per key and corruption, the share of rows
worse / unchanged / better and the mean before and after. Aggregates only.
"""

import argparse
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
from musicality_common import items, read_retry, song_of

from m2m.jsonio import write_json
from m2m.scorecard import core, corrupt
from m2m.scorecard import musicality as mu
from m2m.timebase import BarGrid, TempoMap

CORRUPTIONS = ("loop_bar", "into_silence", "reverse_density", "drop", "double", "shift_30ms")


def bar_loop(n: core.Notes, song: core.Song) -> core.Notes:
    """corrupt.loop_bar with our bar: the first full bar of our grid from the first note."""
    tm = TempoMap(song.tempo_map["anchors"])
    bars = BarGrid(song.tempo_map["time_signatures"])
    b0 = bars.bar_start(tm.beat_exact(int(n.start[0])))
    if tm.grid_sample(b0) < n.start[0]:
        b0 += bars.numerator_at(b0)
    first = tm.grid_sample(b0)
    return corrupt.loop_bar(n, tm.grid_sample(b0 + bars.numerator_at(b0)) - first, first)


def damage(n: core.Notes, song: core.Song) -> dict[str, core.Notes]:
    return {
        "loop_bar": bar_loop(n, song),
        "into_silence": corrupt.into_silence(n, song.mono(), 0.5),
        "reverse_density": corrupt.reverse_density(n),
        "drop": corrupt.drop(n, 0.5),
        "double": corrupt.double(n),
        "shift_30ms": corrupt.shift(n, 30),
    }


def verdict(key: str, before, after, band) -> str | None:
    if before is None or after is None:
        return None
    d = core.KEYS[key].direction
    if d == "band":
        if band is None:
            return None
        inside = lambda x: band[0] <= x <= band[1]  # noqa: E731
        sb, sa = core.band_score(before, band), core.band_score(after, band)
        if sa < sb or (inside(before) and not inside(after)):
            return "worse"
        return "better" if sa > sb else "same"
    if abs(after - before) < 1e-12:
        return "same"
    if d in ("up", "check"):
        return "worse" if after < before else "better"
    if d == "down":
        return "worse" if after > before else "better"
    return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default="sm")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    fam = [m for m in core.REGISTRY.values() if m.family == mu.FAMILY]
    chart_ms = [m for m in fam if m.kind == "chart"]
    pair_ms = [m for m in fam if m.kind == "pair"]
    ladder_ms = [m for m in fam if m.kind == "ladder"]
    rows = []  # (key, corruption, tier, before, after)
    guard_rows = []  # (tier, key, before, after, our loop_rate after a loop)
    human_vals: dict[tuple[str, str], list[float]] = defaultdict(list)
    t0 = time.time()
    n_songs = 0
    for it, set_dir, doc in items(a.set, with_ours=True):
        song = song_of(set_dir, it, doc)
        tiers = core.whole_song(doc)
        humans = core.humans(read_retry(set_dir / it["human"]))
        n_songs += 1
        for h in humans:
            for m in chart_ms:
                if core.unmet(m.needs, h, song):
                    continue
                for k, v in m.fn(h, song).items():
                    if v is not None and h.tier:
                        human_vals[(k, h.tier)].append(v)
        for tier, n in tiers.items():
            if len(n) < 8:
                continue
            bad = damage(n, song)
            lr_loop = mu.loops(bad["loop_bar"], song)["loop_rate"]
            lr_base = mu.loops(n, song)["loop_rate"]
            for m in chart_ms:
                if core.unmet(m.needs, n, song):
                    continue
                base = m.fn(n, song)
                for c, d in bad.items():
                    for k, v in m.fn(d, song).items():
                        rows.append((k, c, tier, base.get(k), v))
                        if c == "loop_bar" and k in mu.GUARDS:
                            guard_rows.append((tier, k, base.get(k), v, lr_base, lr_loop))
            paired = [h for h in humans if h.tier == tier]
            for m in pair_ms:
                for h in paired:
                    base = m.fn(n, h, song)
                    for c, d in bad.items():
                        for k, v in m.fn(d, h, song).items():
                            rows.append((k, c, tier, base.get(k), v))
                            if c == "loop_bar" and k in mu.GUARDS:
                                guard_rows.append((tier, k, base.get(k), v, lr_base, lr_loop))
        for m in ladder_ms:
            base = m.fn(tiers, humans, song)
            if {"easy", "expert"} <= set(tiers):
                for k, v in m.fn(corrupt.swap_tiers(tiers), humans, song).items():
                    rows.append((k, "swap_tiers", "ladder", base.get(k), v))
        # band keys under swap_tiers: our easy now holds expert's notes and the reverse
        if {"easy", "expert"} <= set(tiers):
            sw = corrupt.swap_tiers(tiers)
            for m in chart_ms:
                for tier in ("easy", "expert"):
                    if core.unmet(m.needs, sw[tier], song):
                        continue
                    base = m.fn(tiers[tier], song)
                    for k, v in m.fn(sw[tier], song).items():
                        rows.append((k, "swap_tiers", tier, base.get(k), v))
        print(f"song {n_songs} done, {time.time() - t0:.0f} s", flush=True)
    bands = {kt: core.band(v) for kt, v in human_vals.items()}
    table: dict[str, dict[str, dict]] = defaultdict(dict)
    acc: dict[tuple[str, str], list] = defaultdict(list)
    for k, c, tier, before, after in rows:
        acc[(k, c)].append((tier, before, after))
    for (k, c), rs in sorted(acc.items()):
        both = [(t, b, x) for t, b, x in rs if b is not None and x is not None]
        vs = [verdict(k, b, x, bands.get((k, t))) for t, b, x in both]
        vs = [v for v in vs if v is not None]
        r = {
            "n": len(both),
            "worse": vs.count("worse") / len(vs) if vs else None,
            "same": vs.count("same") / len(vs) if vs else None,
            "better": vs.count("better") / len(vs) if vs else None,
            "mean_before": float(np.mean([b for _, b, _ in both])) if both else None,
            "mean_after": float(np.mean([x for _, _, x in both])) if both else None,
        }
        if core.KEYS[k].direction == "band":
            hi = [(bands.get((k, t)) or (None, None))[1] for t, _, _ in both]
            ok = [(h, b, x) for h, (_, b, x) in zip(hi, both, strict=True) if h is not None]
            if ok:
                r["above_p90_before"] = float(np.mean([b > h for h, b, _ in ok]))
                r["above_p90_after"] = float(np.mean([x > h for h, _, x in ok]))
        table[k][c] = r
    print(f"\n{n_songs} songs, {time.time() - t0:.0f} s")
    print("cells: share of rows worse / unchanged / better (mean before -> after)")
    cols = (*CORRUPTIONS, "swap_tiers")
    print("| key | " + " | ".join(cols) + " |")
    print("|---|" + "---|" * len(cols))
    for k in sorted(table):
        cells = []
        for c in cols:
            r = table[k].get(c)
            if not r or not r["n"]:
                cells.append("–")
                continue
            means = f"({r['mean_before']:.3g}→{r['mean_after']:.3g})"
            if r["worse"] is None:
                cells.append(means)
            else:
                cells.append(f"{r['worse']:.2f}/{r['same']:.2f}/{r['better']:.2f} {means}")
            if "above_p90_after" in r:
                cells[-1] += f" >p90 {r['above_p90_before']:.2f}→{r['above_p90_after']:.2f}"
        print(f"| `{k}` | " + " | ".join(cells) + " |")
    # The guard (GUARDS): among the rows a loop made better, the share our loop_rate flags
    # (above the tier's human p90); and the share of unlooped rows it flags (false flags).
    guard = {}
    for k in mu.GUARDS:
        rs = [r for r in guard_rows if r[1] == k and r[2] is not None and r[3] is not None]
        up = [r for r in rs if verdict(k, r[2], r[3], bands.get((k, r[0]))) == "better"]
        p90 = {t: (bands.get(("loop_rate", t)) or (None, None))[1] for t in core.TIERS}
        caught = [r for r in up if p90[r[0]] is not None and r[5] is not None and r[5] > p90[r[0]]]
        false = [r for r in rs if p90[r[0]] is not None and r[4] is not None and r[4] > p90[r[0]]]
        guard[k] = {
            "rows": len(rs),
            "better_under_loop": len(up),
            "flagged_of_better": len(caught) / len(up) if up else None,
            "false_flags_unlooped": len(false) / len(rs) if rs else None,
        }
        print(f"guard {k}: {guard[k]}")
    if a.out:
        write_json(
            a.out,
            {
                "set": a.set,
                "songs": n_songs,
                "table": table,
                "guard": guard,
                "bands": {f"{k}@{t}": b for (k, t), b in bands.items()},
            },
        )


if __name__ == "__main__":
    main()
