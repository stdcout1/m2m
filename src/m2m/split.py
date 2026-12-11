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

Crash and ride (2026-12-11). The drum detector names one `cymbal` class; track E's E20 names
each cymbal hit a crash or a ride (`cymbal_kind`): the class stays `cymbal`, with a field
`cymbal: crash | ride` (absent: not named). Until the contract has that field, E carries the
names in the lattice stats (`cymbal_labels`), and split_v1 puts them on its own copies of the
events. A kit piece (`drum_piece`) is then `ride` for a ride and the class otherwise (a crash
is the `cymbal` piece). With `ride` (split_v1's
`ride_lane`) the ride plays on the hi-hat's lane (RIDE_LANES): on a keyboard a tap cannot sit
on a lane being held, and a crash holds to the next crash while the ride taps go on under it
(the human: "Long notes, ride stays"). Without it, or before E20, every cymbal hit is on the
cymbal lane, as before.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path

INSTRUMENTS = ("drums", "bass", "guitar", "piano", "vocals", "other")
MIX = "mix"  # the whole song: charts without an instrument
LEAD = "lead"  # the most salient pitched line, from any pitched stem
CHARTED = (*INSTRUMENTS, LEAD)
PITCHED = ("bass", "guitar", "piano", "vocals", "other")
DRUM_LANES = {"kick": 0, "snare": 1, "hihat": 2, "tom": 3, "cymbal": 4}
RIDE = "ride"
RIDE_LANES = {**DRUM_LANES, RIDE: DRUM_LANES["hihat"]}  # piece -> lane with the ride lane
DRUM_PIECES = ("kick", "snare", "hihat", RIDE, "tom", "cymbal")  # piece charts, maps: this order


CYMBAL_KINDS = ("crash", RIDE)
# Where track E's E20 keeps the names until the event field is in the contract: the lattice
# stats (35_lattice/lattice.json), ring -> LABELS_KEY -> {event id: crash | ride}. E names the
# exact path when E20 starts; this is the stub's.
LATTICE_STATS = Path("35_lattice") / "lattice.json"
LABELS_KEY = "cymbal"


def cymbal_kind(e: dict) -> str | None:
    """'crash', 'ride' or None (not a cymbal hit, or not named): the event's `cymbal` field
    (track E's E20; the class stays `cymbal`)."""
    if e.get("class") == "cymbal" and e.get("cymbal") in CYMBAL_KINDS:
        return e["cymbal"]
    return None


def cymbal_labels(work_dir: Path | None) -> dict[str, str]:
    """E20's names from the lattice stats of a song's work dir (the stub's second place):
    event id -> crash | ride; empty when there are none."""
    if work_dir is None:
        return {}
    f = Path(work_dir) / LATTICE_STATS
    if not f.exists():
        return {}
    ring = json.loads(f.read_text()).get("ring") or {}
    labels = ring.get(LABELS_KEY) or {}
    return (
        {k: v for k, v in labels.items() if v in CYMBAL_KINDS} if isinstance(labels, dict) else {}
    )


def with_cymbal_kinds(events: list[dict] | None, labels: dict[str, str]) -> list[dict] | None:
    """The events, each cymbal hit that `labels` names and that has no `cymbal` field of its
    own a copy with it (the selector's copies: the chart's events stay the lattice's)."""
    if events is None or not labels:
        return events
    return [
        {**e, "cymbal": labels[e["id"]]}
        if e.get("class") == "cymbal" and "cymbal" not in e and e["id"] in labels
        else e
        for e in events
    ]


def drum_piece(e: dict, ride: bool = True) -> str | None:
    """The kit piece of a drum event: a DRUM_LANES key, or `ride` (with `ride`) for a ride;
    a crash, or a cymbal hit E20 has not named, is the `cymbal` piece. None: no kit piece."""
    kind = cymbal_kind(e)
    if kind == RIDE and ride:
        return RIDE
    if kind is not None:
        return "cymbal"
    cls = e.get("class")
    return cls if cls in DRUM_LANES else None


def drum_lane(e: dict, ride: bool = False) -> int | None:
    """The kit lane of a drum event; with `ride`, a ride on the hi-hat's lane."""
    piece = drum_piece(e, ride)
    return None if piece is None else RIDE_LANES[piece]


def kit_lanes(ride: bool = False) -> dict[str, int]:
    """piece -> lane of a drums chart (its stats.lanes.map)."""
    return dict(RIDE_LANES if ride else DRUM_LANES)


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
