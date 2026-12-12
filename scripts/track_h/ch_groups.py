"""Clone Hero's groups (coordinator, 2026-12-12): per part, closeness at 5, 10, 20 and 50 ms
for every song, and at 5 and 10 ms without the songs whose own sync is off; the 6
Harmonix-credited songs as their own group; the instrument family's keys.

Usage: python scripts/track_h/ch_groups.py RESULTS.json [--set shared/datasets/tier_h_ch]
    [--out FILE]

A song's sync is off where its drum chart's onsets lag `stems/drums.flac` by more than 5 ms on
the excerpt (case.json `excerpt_measured_lag_ms.drums`; the mix where the song has no drum
stem). Harmonix-credited: Chorus Encore's charter field names Harmonix. Only counts and means
are printed: no chart content.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from m2m.jsonio import read_json
from m2m.scorecard.table import Results, fmt, headline_per_song, summary

TOLS = (5, 10, 20, 50)
SYNC_MS = 5.0
INSTRUMENT_KEYS = (
    "close_drum_pad_agreement",
    "close_drum_pad_recall",
    "close_pitch_voicing_f1",
    "close_pitch_cents_mad",
)


def groups(set_dir: Path, items: list[str]) -> dict[str, set[str]]:
    index = {i["id"]: i for i in read_json(set_dir / "index.json")["items"]}
    off, harmonix = set(), set()
    for iid in items:
        case = read_json(set_dir / index[iid]["case"] / "case.json")
        lag = case.get("excerpt_measured_lag_ms") or {}
        x = lag.get("drums") if lag.get("drums") is not None else lag.get("mix")
        if x is not None and abs(x) > SYNC_MS:
            off.add(iid)
        if "harmonix" in str((case.get("chorus") or {}).get("charter", "")).lower():
            harmonix.add(iid)
    every = set(items)
    return {
        "all": every,
        "in sync": every - off,
        "Harmonix": harmonix,
        "others": every - harmonix,
    }


def cell(per_song: dict[str, float], keep: set[str]) -> str:
    m, ci, n = summary({i: v for i, v in per_song.items() if i in keep})
    return f"{fmt(m, ci, 3)} ({n})" if m is not None else "–"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("results", type=Path)
    ap.add_argument("--set", type=Path, default=Path("shared/datasets/tier_h_ch"))
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    doc = read_json(a.results)
    res = Results(doc)
    g = groups(a.set, res.items)
    names = list(g)
    lines = [
        f"Clone Hero, {doc['split']}, {len(res.items)} songs: {len(g['all'] - g['in sync'])} with "
        f"sync more than {SYNC_MS:g} ms off, {len(g['Harmonix'])} Harmonix-credited. Each cell: "
        "mean [95 % interval] (songs).",
        "",
    ]
    for v in res.variants:
        lines += [
            f"**{v}**",
            "",
            "| measure | " + " | ".join(names) + " |",
            "|---|" + "---|" * len(names),
        ]
        h = headline_per_song(res, "instrument", v)
        lines.append("| instrument headline | " + " | ".join(cell(h, g[k]) for k in names) + " |")
        insts = sorted(
            {r.get("instrument") for r in res.select(kind="pair", group="part", variant=v)} - {None}
        )
        for inst in insts:
            for t in TOLS:
                ps = res.per_song(
                    f"close_f1_{t}ms",
                    kind="pair",
                    group="part",
                    variant=v,
                    instrument=inst,
                    pairing="density",
                )
                cells = []
                for k in names:
                    # the in-sync column only at 5 and 10 ms: the 50 ms headline uses every song
                    cells.append(cell(ps, g[k]) if (k != "in sync" or t in (5, 10)) else "")
                lines.append(f"| {inst} F1 {t} ms (density) | " + " | ".join(cells) + " |")
        for key in INSTRUMENT_KEYS:
            ps = res.per_song(key, kind="pair", group="part", variant=v, pairing="density")
            if ps:
                lines.append(f"| {key} | " + " | ".join(cell(ps, g[k]) for k in names) + " |")
        lines.append("")
    text = "\n".join(lines)
    if a.out:
        a.out.write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
