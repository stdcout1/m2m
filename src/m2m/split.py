"""Split charts: one chart set per instrument (track SPLIT, docs/tracks/SPLIT.md).

The m2m-chart/0.1 contract has no instrument field on a chart (spec/FORMAT.md; the chart
object takes no extra properties). Until it does, a split chart is written within it:

- its `id` is "<instrument>.<tier>", e.g. "bass.hard"; whole-song charts keep a plain tier
  id ("hard") and belong to the instrument MIX;
- its `stats.instrument` names the instrument (the authoritative copy);
- its notes follow lattice events of that instrument's stem (`event.stem`), except for a
  LEAD chart, whose notes may come from any pitched stem.

Tiers are ordered by `level` within one instrument only: subset consistency and the like
compare "bass.easy" with "bass.normal", never "bass.expert" with "drums.easy".

Lanes. A lane is an integer >= 0 or null (FORMAT.md). Drum charts use DRUM_LANES (kick,
snare, hi-hat, tom, cymbal: the order of a Rock Band drum kit's pads); pitched charts number
lanes upward in pitch, as a selector defines them and records in stats.lanes.
"""

from __future__ import annotations

from collections.abc import Iterable

INSTRUMENTS = ("drums", "bass", "guitar", "piano", "vocals", "other")
MIX = "mix"  # the whole song: charts without an instrument
LEAD = "lead"  # the most salient pitched line, from any pitched stem
CHARTED = (*INSTRUMENTS, LEAD)
PITCHED = ("bass", "guitar", "piano", "vocals", "other")
DRUM_LANES = {"kick": 0, "snare": 1, "hihat": 2, "tom": 3, "cymbal": 4}


def chart_id(instrument: str, tier: str) -> str:
    return tier if instrument == MIX else f"{instrument}.{tier}"


def chart_instrument(chart: dict) -> str:
    """The instrument a chart plays: its `instrument` field (FORMAT.md), else
    stats.instrument (files before the field), else its id's prefix, else MIX."""
    inst = chart.get("instrument") or (chart.get("stats") or {}).get("instrument")
    if inst:
        return str(inst)
    head, dot, _ = str(chart.get("id", "")).partition(".")
    return head if dot and head in CHARTED else MIX


def group_by_instrument(charts: Iterable[dict], pieces: bool = False) -> dict[str, list[dict]]:
    """Charts per instrument, each list sorted by level (easiest first); MIX first, then
    CHARTED order, then any other name. Drum-piece charts (a `piece`: spec/FORMAT.md; the
    sources of a drums chart, track C) are left out, or with `pieces` in their instrument's
    list."""
    groups: dict[str, list[dict]] = {}
    for c in charts:
        if c.get("piece") and not pieces:
            continue
        groups.setdefault(chart_instrument(c), []).append(c)
    order = {name: i for i, name in enumerate((MIX, *CHARTED))}
    return {
        k: sorted(v, key=lambda c: c["level"])
        for k, v in sorted(groups.items(), key=lambda kv: (order.get(kv[0], len(order)), kv[0]))
    }


def consecutive_tiers(charts: Iterable[dict]) -> list[tuple[dict, dict]]:
    """(easier, harder) pairs of consecutive tiers within each instrument, then within each
    drum piece."""
    charts = list(charts)
    pairs = []
    for group in group_by_instrument(charts).values():
        pairs += list(zip(group, group[1:], strict=False))
    by_piece: dict[tuple[str, str], list[dict]] = {}
    for c in charts:
        if c.get("piece"):
            by_piece.setdefault((chart_instrument(c), c["piece"]), []).append(c)
    for group in by_piece.values():
        group.sort(key=lambda c: c["level"])
        pairs += list(zip(group, group[1:], strict=False))
    return pairs


def main_chart(charts: Iterable[dict]) -> dict | None:
    """The chart stage 6 times the song by: the hardest MIX chart; without one, the hardest
    drums chart; else the hardest chart of the first instrument charted."""
    groups = group_by_instrument(charts)
    for name in (MIX, "drums", *groups):
        if groups.get(name):
            return groups[name][-1]
    return None
