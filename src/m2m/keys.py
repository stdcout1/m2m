"""Keys: the whole-song chart on a keyboard's columns (track C, version 6; docs/tracks/C.md).

The whole-song chart is one lane (`lanes.scheme: single`). With split_v1's `keys` option each
whole-song tier gets `count` (4) keys, as an osu!mania 4K or StepMania chart is played, and
nothing else changes: no note moves and no event is added or dropped (invariant 2: lanes
only). The scheme is `keys`: lanes are the keys left to right, with no fixed meaning.

**Chords.** A whole-song note is one position. Its events (`event`, `merged_events`) are the
sounds there, from one part or several. Each sound belongs to a voice:
- in a derived chart (`from` links), the part's note it came from;
- otherwise its stem, and a drum hit its piece.

A position with two or more voices may become a chord:
- up to `max_keys` keys per tier (2 in easy and normal);
- on the positions with the strongest accents, at most `chord_share` of the tier's positions;
- no more keys than leave every window of the tier's `lane_gap_ms` with at most `count` keys
  (more could not keep the lane gap: a chord there would force a violation later).

`voices` says which sounds a position has: `named` (the default) takes the note's own
(`event`, `merged_events`); `position` adds the sounds that the same tier's part charts play
on the note's grid position and that no note of the chart names. Their share of positions with
two or more voices is about twice the named one (expert, 25 songs: 0.82 against 0.44), so
`chord_share` can reach osu!mania 4K's expert band (0.24 to 0.65; docs/DECISIONS.md,
2026-12-12). The grid position is the contract's own unit for `merged_events`.

A chord's extra key is a note that follows the position's own event. So it sounds with the
first key: a derived chart's parts sit up to 25 ms apart, and their own events would make
flams. The extra key names its voice's sounds in `merged_events`, and the position's first
note keeps the rest. The whole-song chart already played every one of these sounds at that
time; a chord only gives some of them keys. In a derived chart the key also names its part's
note (`from`), but only where that note is at the key's own time: a derived note never moves
(track G's exporter checks it).

**Lanes.** A beam search over the positions, in time order, picks every key's lane. It
minimises a rule's costs under hard limits.
- **Hard limits:**
  - no two notes on one lane closer than the tier's `lane_gap_ms`;
  - no note on a held lane until `release_ms` after the hold ends;
  - at most `max_keys` keys at once.

  A chord key that cannot meet them is dropped from its chord. A single note never is: it
  takes its best lane, and the violation is counted in the stats.
- **The rules** (`RULES`, weights over `COSTS`):
  - `contour`: lanes follow height across parts (pitch; a drum piece's nominal height), as
    the split charts' pitch rank. Each key aims at its height's place among the keys of its
    `window_bars` window, ordered by height: a height with a quarter of the keys may take one
    lane, a height with half of them two. So the lanes keep the order, each takes about a
    quarter of the keys, and the hands stay even (track H's `hand_balance`). Successive notes
    move the way the height does.
  - `piece_melody`: drum keys aim at their piece's lanes (`piece_lanes`: kick 0, tom 1,
    snare 2, crash 3, hi-hat and ride 1 or 3, so their streams alternate between the hands);
    the other parts aim at their contour place among the other parts' keys.
  - `pattern`: no aim. Fast jacks, one hand twice in a row, and anchors cost more; the
    height's direction counts only a little.
- **Every rule's playability costs:**
  - a jack under twice the gap;
  - one hand twice in a row under `hand_ms`;
  - a lane on 3 of the last 4 keys (an anchor);
  - uneven lane use;
  - a two-key chord on one hand.

Deterministic: ties go to the lower lanes.
"""

from __future__ import annotations

import copy
import math
from bisect import bisect_left, bisect_right
from collections import defaultdict
from dataclasses import dataclass, field
from fractions import Fraction
from itertools import combinations

from m2m import split
from m2m.timebase import BarGrid, TempoMap, beat_to_fraction

SCHEME = "keys"
TIERS = ("easy", "normal", "hard", "expert")
# A drum piece's nominal height (MIDI-like), so the contour rule can rank drums among pitches.
PIECE_HEIGHT = {
    "kick": 36.0,
    "tom": 45.0,
    "snare": 50.0,
    "hihat": 66.0,
    "ride": 70.0,
    "cymbal": 73.0,
}
COSTS = ("target", "direction", "jack", "hand", "anchor", "balance", "one_hand", "drop")
RULES: dict[str, dict] = {
    "contour": {
        "aim": "height",
        "weights": {
            "target": 1.0,
            "direction": 1.0,
            "jack": 0.6,
            "hand": 0.2,
            "anchor": 0.4,
            "balance": 0.3,
            "one_hand": 0.3,
            "drop": 3.0,
        },
    },
    "piece_melody": {
        "aim": "piece",
        "weights": {
            "target": 1.0,
            "direction": 0.6,
            "jack": 0.6,
            "hand": 0.2,
            "anchor": 0.4,
            "balance": 0.3,
            "one_hand": 0.3,
            "drop": 3.0,
        },
    },
    "pattern": {
        "aim": None,
        "weights": {
            "target": 0.0,
            "direction": 0.3,
            "jack": 2.0,
            "hand": 1.0,
            "anchor": 1.0,
            "balance": 0.6,
            "one_hand": 0.6,
            "drop": 3.0,
        },
    },
}
DEFAULTS: dict = {
    "rule": "contour",
    "count": 4,
    "max_keys": {"easy": 2, "normal": 2, "hard": 3, "expert": 3},
    "chord_share": {"easy": 0.15, "normal": 0.2, "hard": 0.25, "expert": 0.3},
    "lane_gap_ms": {"easy": 400.0, "normal": 250.0, "hard": 150.0, "expert": 120.0},
    "hand_ms": {"easy": 400.0, "normal": 250.0, "hard": 160.0, "expert": 120.0},
    "release_ms": 50.0,  # a hold's end to the next note on its lane (H: under 24 ms is a fault)
    "window_bars": 4,
    # a piece's lanes (the nearest is its aim): three dense pieces share four lanes
    "piece_lanes": {
        "kick": [0],
        "tom": [1],
        "snare": [2],
        "hihat": [1, 3],
        "ride": [1, 3],
        "cymbal": [3],
    },
    "beam": 24,
    "weights": {},  # over the rule's
    # a position's sounds: the note's own (`named`), or also those the same tier's part charts
    # play on its grid position (`position`)
    "voices": "named",
}
VIOLATION = 1e4  # the cost of breaking a hard limit (a single note with no lawful lane)


def settings(keys: dict | None) -> dict:
    """The keys settings: DEFAULTS, the rule's weights, then `keys` over them (per-tier dicts
    and weights key by key)."""
    keys = dict(keys or {})
    out = copy.deepcopy(DEFAULTS)
    rule = keys.get("rule", out["rule"])
    if rule not in RULES:
        raise ValueError(f"keys rule {rule!r} is not one of {sorted(RULES)}")
    for k, v in keys.items():
        if k not in out:
            raise ValueError(f"unknown keys setting {k!r}")
        out[k] = {**out[k], **v} if isinstance(out[k], dict) and isinstance(v, dict) else v
    out["weights"] = {**RULES[rule]["weights"], **(keys.get("weights") or {})}
    if set(out["weights"]) - set(COSTS):
        raise ValueError(f"unknown keys weights {sorted(set(out['weights']) - set(COSTS))}")
    if int(out["count"]) < 2:
        raise ValueError("keys count must be at least 2")
    if out["voices"] not in ("named", "position"):
        raise ValueError(f"keys voices {out['voices']!r} is not named or position")
    return out


def _tier(value, tier: str):
    if isinstance(value, dict):
        return value.get(tier, value.get("default"))
    return value


@dataclass
class Voice:
    events: list[str]
    height: float | None
    piece: str | None  # a drum voice's piece
    strength: float
    src: tuple[str, str] | None = None  # derived chart: (source chart id, source note event)


@dataclass
class Position:
    t: float  # judged time, ms
    beat: Fraction
    note: dict
    voices: list[Voice]  # the first is the note's own event's
    accent: float = 0.0
    keys: int = 1
    hold_end: float | None = None  # ms
    targets: list[tuple[float, ...] | None] = field(default_factory=list)  # a key's aims


def _height(evs: list[dict], piece: str | None) -> float | None:
    if piece is not None:
        return PIECE_HEIGHT.get(piece)
    p = sorted(float(e["pitch_midi"]) for e in evs if e.get("pitch_midi") is not None)
    return p[len(p) // 2] if p else None


def _owners(chart: dict, charts: list[dict]) -> dict[str, tuple[str, str]]:
    """event id -> (source chart, source note event) over the charts a derived whole-song
    chart's `from` links name (the same tier's instrument charts)."""
    names = {n["from"]["chart"] for n in chart["notes"] if "from" in n}
    out: dict[str, tuple[str, str]] = {}
    for c in charts:
        if c["id"] not in names:
            continue
        for n in c["notes"]:
            for i in [n["event"], *n.get("merged_events", [])]:
                out.setdefault(i, (c["id"], n["event"]))
    return out


def _at_position(chart: dict, charts: list[dict], by_id: dict) -> dict[Fraction, list[str]]:
    """`voices: position`: grid position -> the events the same tier's part charts play there
    (their notes' events and merged events) that no note of `chart` names."""
    named = {i for n in chart["notes"] for i in (n["event"], *n.get("merged_events", []))}
    tier = chart.get("tier")
    out: dict[Fraction, list[str]] = defaultdict(list)
    seen: set[str] = set()
    for c in charts:
        if c["id"] == chart["id"] or c.get("tier") != tier:
            continue
        if not c.get("instrument") or c.get("instrument") == split.LEAD or c.get("piece"):
            continue
        for n in c["notes"]:
            for i in (n["event"], *n.get("merged_events", [])):
                if i in by_id and i not in named and i not in seen:
                    seen.add(i)
                    out[beat_to_fraction(by_id[i]["beat"])].append(i)
    return out


def _voices(note: dict, by_id: dict, owners: dict, extra: list[str] = ()) -> list[Voice]:
    ids = [i for i in [note["event"], *note.get("merged_events", []), *extra] if i in by_id]
    groups: dict[tuple, list[str]] = {}
    srcs: dict[tuple, tuple[str, str] | None] = {}
    for i in ids:
        e = by_id[i]
        own = owners.get(i)
        piece = split.drum_piece(e) if e["stem"] == "drums" else None
        key = ("src", *own) if own else ("stem", e["stem"], piece or "")
        groups.setdefault(key, []).append(i)
        srcs[key] = own
    out = []
    for key, evs in groups.items():
        es = [by_id[i] for i in evs]
        drums = all(e["stem"] == "drums" for e in es)
        pieces = [split.drum_piece(e) for e in es] if drums else []
        piece = next((x for x in pieces if x is not None), None) if drums else None
        out.append(
            Voice(
                events=evs,
                height=_height(es, piece),
                piece=piece,
                strength=max(float(e.get("strength", 0.0)) for e in es),
                src=srcs[key],
            )
        )
    first = next(k for k, v in enumerate(out) if note["event"] in v.events)
    return [
        out[first],
        *sorted((v for k, v in enumerate(out) if k != first), key=lambda v: -v.strength),
    ]


def _positions(
    chart, by_id, owners, tm: TempoMap, bars: BarGrid, sr: int, at: dict | None = None
) -> list[Position]:
    grid = chart.get("time_basis") == "grid"
    at = dict(at or {})
    out = []
    for n in chart["notes"]:
        e = by_id[n["event"]]
        b = beat_to_fraction(e["beat"])
        t = (tm.grid_sample(b) if grid else int(e["sample"])) * 1000.0 / sr
        end = None
        if n["type"] == "hold":
            eb = beat_to_fraction(n["end_beat"])
            end = (
                tm.grid_sample(eb) * 1000.0 / sr
                if grid
                else t + (tm.grid_sample(eb) - tm.grid_sample(b)) * 1000.0 / sr
            )
        vs = _voices(n, by_id, owners, sorted(at.pop(b, [])))
        bar = bars.bar_start(b)
        accent = len(vs) + (1.0 if b == bar else 0.5 if b.denominator == 1 else 0.0)
        accent += max((v.strength for v in vs[1:]), default=0.0)
        out.append(Position(t=t, beat=b, note=n, voices=vs, accent=accent, hold_end=end))
    out.sort(key=lambda p: (p.t, p.note["event"]))
    return out


def _chords(pos: list[Position], s: dict, tier: str) -> None:
    """Chords on the strongest accents, up to `chord_share` of the positions. A chord takes
    no more keys than leave every window of `lane_gap_ms` with at most `count` keys: one more
    could not keep the lane gap anywhere (pigeonhole), and the next weaker candidate is tried."""
    count = int(s["count"])
    max_keys = max(1, min(int(_tier(s["max_keys"], tier)), count))
    share = float(_tier(s["chord_share"], tier))
    gap = float(_tier(s["lane_gap_ms"], tier))
    order = sorted(range(len(pos)), key=lambda k: (pos[k].t, k))
    times = [pos[k].t for k in order]

    def room(k: int) -> int:
        """The most keys position k may take: over the windows [t, t + gap) holding it."""
        free = count
        for a in range(bisect_right(times, pos[k].t - gap), bisect_right(times, pos[k].t)):
            hi = bisect_left(times, times[a] + gap)
            others = sum(pos[order[j]].keys for j in range(a, hi) if order[j] != k)
            free = min(free, count - others)
        return free

    cands = sorted(
        (k for k, p in enumerate(pos) if len(p.voices) >= 2), key=lambda k: (-pos[k].accent, k)
    )
    made, cap = 0, int(math.floor(share * len(pos) + 1e-9))
    for k in cands:
        if made >= cap:
            break
        keys = min(len(pos[k].voices), max_keys, room(k))
        if keys >= 2:
            pos[k].keys = keys
            made += 1


def _targets(pos: list[Position], s: dict, aim: str | None, bars: BarGrid) -> None:
    count = int(s["count"])
    n_bars = max(1, int(s["window_bars"]))
    for p in pos:
        p.targets = [None] * len(p.voices)
    if aim is None:
        return
    first = bars.bar_start(pos[0].beat) if pos else Fraction(0)
    win: dict[int, list[tuple[Position, int]]] = defaultdict(list)
    for p in pos:
        # window index: bars since the first note's bar (a 4/4 stand-in where meters change)
        w = int((bars.bar_start(p.beat) - first) / (n_bars * bars.numerator_at(p.beat)))
        for k in range(len(p.voices)):
            win[w].append((p, k))
    for items in win.values():
        ranked = [
            (p, k)
            for p, k in items
            if p.voices[k].height is not None and not (aim == "piece" and p.voices[k].piece)
        ]
        # each height aims at its share of the window's keys, in height order: the lanes whose
        # centres fall in its span (or the nearest point), so the lanes keep the order and each
        # takes about 1/count of the keys (a frequent low sound does not crowd one hand)
        ranked.sort(key=lambda pk: pk[0].voices[pk[1]].height)
        n = len(ranked)
        span: dict[float, tuple[int, int]] = {}
        for i, (p, k) in enumerate(ranked):
            h = p.voices[k].height
            span[h] = (span.get(h, (i, i))[0], i + 1)
        for p, k in ranked:
            lo, hi = span[p.voices[k].height]
            lanes = tuple(
                float(ln) for ln in range(count) if lo / n <= (ln + 0.5) / count <= hi / n
            )
            p.targets[k] = lanes or ((lo + hi) / 2 / n * count - 0.5,)
        if aim == "piece":
            for p, k in items:
                piece = p.voices[k].piece
                if piece is not None:
                    want = s["piece_lanes"].get(piece, [(count - 1) / 2])
                    want = want if isinstance(want, list | tuple) else [want]
                    p.targets[k] = tuple(float(min(x, count - 1)) for x in want)


@dataclass
class _State:
    cost: float
    last: tuple  # per lane: the last note's time (ms)
    held: tuple  # per lane: the time its lane is free again after a hold (ms)
    use: tuple  # per lane: keys so far
    hand_t: tuple  # per hand: the last key's time
    recent: tuple  # the last 4 keys' lanes
    prev: tuple | None  # (lane, height) of the last position's first key
    path: tuple | None  # (lanes, kept, parent path)
    violations: int


def _assign(
    pos: list[Position], s: dict, tier: str, fresh: bool = False
) -> tuple[list[tuple], int]:
    """The lanes of every position's keys (a tuple per position, in its voices' order, as long
    as the keys kept) and the hard-limit violations left."""
    count = int(s["count"])
    gap = float(_tier(s["lane_gap_ms"], tier))
    hand_ms = float(_tier(s["hand_ms"], tier))
    release = float(s["release_ms"])
    w = s["weights"]
    half = count // 2
    beam = max(1, int(s["beam"]))
    inf = -math.inf
    states = [
        _State(0.0, (inf,) * count, (inf,) * count, (0,) * count, (inf, inf), (), None, None, 0)
    ]
    for p in pos:
        options = []
        for kept in range(p.keys, 0, -1):
            vs = p.voices[:kept]
            # in a chord, voices go left to right by height (unknown heights keep their order)
            order = sorted(
                range(kept), key=lambda k: (vs[k].height is None, vs[k].height or 0.0, k)
            )
            for lanes in combinations(range(count), kept):
                lane_of = [0] * kept
                for slot, k in enumerate(order):
                    lane_of[k] = lanes[slot]
                options.append((kept, tuple(lane_of)))
        nxt: dict[tuple, _State] = {}
        for st in states:
            total = sum(st.use)
            for kept, lane_of in options:
                c = st.cost + w["drop"] * (p.keys - kept)
                bad = 0
                for k, ln in enumerate(lane_of):
                    if p.t - st.last[ln] < gap or p.t < st.held[ln]:
                        bad += 1
                    elif p.t - st.last[ln] < 2 * gap:
                        c += w["jack"]
                    tg = p.targets[k]
                    if tg is not None:
                        c += w["target"] * min(abs(ln - x) for x in tg)
                    if w["balance"] and total >= count:
                        c += w["balance"] * max(0.0, st.use[ln] - total / count) / (total / count)
                    if fresh and st.use[ln] and min(st.use) == 0:
                        c += w["balance"]  # a rebalance: an unused lane first
                    if sum(1 for r in st.recent[-3:] if r == ln) >= 2:
                        c += w["anchor"]
                if bad and kept > 1:
                    continue  # a chord key never breaks a hard limit: drop it instead
                c += VIOLATION * bad
                hands = {0 if ln < half else 1 for ln in lane_of}
                if kept == 1:
                    h = next(iter(hands))
                    if (
                        p.t - st.hand_t[h] < hand_ms
                        and st.recent
                        and (st.recent[-1] < half) == (h == 0)
                    ):
                        c += w["hand"]
                elif len(hands) == 1:
                    c += w["one_hand"]
                ln0, h0 = lane_of[0], p.voices[0].height
                if st.prev is not None and h0 is not None and st.prev[1] is not None:
                    dl, dh = ln0 - st.prev[0], h0 - st.prev[1]
                    if dh * dl < 0:
                        c += w["direction"]
                    elif dh != 0 and dl == 0:
                        c += 0.5 * w["direction"]
                    elif dh == 0 and dl != 0:
                        c += 0.25 * w["direction"]
                last = list(st.last)
                held = list(st.held)
                use = list(st.use)
                hand_t = list(st.hand_t)
                for k, ln in enumerate(lane_of):
                    last[ln] = p.t
                    use[ln] += 1
                    hand_t[0 if ln < half else 1] = p.t
                    if k == 0 and p.hold_end is not None:
                        held[ln] = p.hold_end + release
                        last[ln] = p.hold_end
                recent = (*st.recent, *sorted(lane_of))[-4:]
                new = _State(
                    c,
                    tuple(last),
                    tuple(held),
                    tuple(use),
                    tuple(hand_t),
                    recent,
                    (ln0, h0),
                    (lane_of, st.path),
                    st.violations + bad,
                )
                # states merge only where every later cost and limit sees them alike: the
                # last 4 keys, each lane's last note within the jack window, the held lanes,
                # each hand's last key within hand_ms (lane use, for balance, is left out)
                sig = (
                    recent,
                    lane_of,
                    tuple(x if p.t - x < 2 * gap else None for x in last),
                    tuple(x if x > p.t else None for x in held),
                    tuple(x if p.t - x < hand_ms else None for x in hand_t),
                )
                old = nxt.get(sig)
                if old is None or (new.cost, new.path[0]) < (old.cost, old.path[0]):
                    nxt[sig] = new
        states = sorted(nxt.values(), key=lambda x: (x.cost, x.path[0]))[:beam]
    best = states[0]
    out = []
    path = best.path
    while path is not None:
        out.append(path[0])
        path = path[1]
    return out[::-1], best.violations


def assign(
    chart: dict,
    events: list[dict],
    tempo_map: dict,
    sample_rate: int,
    keys: dict | None = None,
    charts: list[dict] | None = None,
) -> dict:
    """A copy of whole-song `chart` on keys: lanes, chords and `stats.keys`. `events`: every
    event the chart's notes may name; `charts`: the file's other charts (for a derived
    chart's `from` links)."""
    s = settings(keys)
    tier = chart.get("tier", "expert")
    by_id = {e["id"]: e for e in events}
    tm = TempoMap(tempo_map["anchors"])
    bars = BarGrid(tempo_map["time_signatures"])
    owners = _owners(chart, charts or [])
    basis = {c["id"]: c.get("time_basis") for c in charts or []}

    def judged(b: str | None, eid: str) -> int:
        e = by_id[eid]
        return tm.grid_sample(beat_to_fraction(e["beat"])) if b == "grid" else int(e["sample"])

    def same_time(src: tuple[str, str], eid: str) -> bool:
        """Whether a chord key may link its part's note (`from`): only where that note is at
        the key's own time, in the same time basis (a derived note never moves)."""
        b = chart.get("time_basis")
        return basis.get(src[0]) == b and judged(b, src[1]) == judged(b, eid)

    at = _at_position(chart, charts or [], by_id) if s["voices"] == "position" else None
    pos = _positions(chart, by_id, owners, tm, bars, sample_rate, at)
    _chords(pos, s, tier)
    _targets(pos, s, RULES[s["rule"]]["aim"], bars)
    lanes, violations = _assign(pos, s, tier) if pos else ([], 0)
    rebalanced = 0
    # An empty lane is a hard fault (track H): a tier with keys enough for every lane gets
    # them all, the balance weighed up until it does (a single-pitch stream aims at the middle).
    while pos and rebalanced < 3 and len({ln for ks in lanes for ln in ks}) < int(s["count"]):
        if sum(len(ks) for ks in lanes) < int(s["count"]):
            break
        rebalanced += 1
        w = {**s["weights"], "balance": max(s["weights"]["balance"], 0.25) * 4**rebalanced}
        lanes, violations = _assign(pos, {**s, "weights": w}, tier, fresh=True)
    notes = []
    chords = 0
    dropped = 0
    linked = 0
    for p, lane_of in zip(pos, lanes, strict=True):
        kept = len(lane_of)
        dropped += p.keys - kept
        chords += kept > 1
        moved = {i for v in p.voices[1:kept] for i in v.events}
        first = {**p.note, "lane": lane_of[0]}
        rest = [i for i in p.note.get("merged_events", []) if i not in moved]
        if rest:
            first["merged_events"] = rest
        else:
            first.pop("merged_events", None)
        notes.append(first)
        for v, ln in zip(p.voices[1:kept], lane_of[1:], strict=True):
            key = {
                "event": p.note["event"],
                "type": "tap",
                "lane": ln,
                "merged_events": list(v.events),
            }
            if v.src is not None and "from" in p.note and same_time(v.src, p.note["event"]):
                key["from"] = {"chart": v.src[0], "event": v.src[1]}
                linked += 1
            notes.append(key)
    out = copy.deepcopy({k: v for k, v in chart.items() if k != "notes"})
    out["notes"] = notes
    out["lanes"] = {"count": int(s["count"]), "scheme": SCHEME}
    use = [0] * int(s["count"])
    for n in notes:
        use[n["lane"]] += 1
    out["stats"] = {
        **out.get("stats", {}),
        "keys": {
            "rule": s["rule"],
            "count": int(s["count"]),
            "positions": len(pos),
            "chords": chords,
            "chord_keys": len(notes) - len(pos),
            "chords_dropped_keys": dropped,
            "chord_keys_linked": linked,
            "violations": violations,
            "rebalanced": rebalanced,
            "lane_use": use,
            "settings": {
                k: _tier(s[k], tier) for k in ("max_keys", "chord_share", "lane_gap_ms", "hand_ms")
            },
        },
    }
    return out


def _note_height(n: dict, by_id: dict, key: bool) -> float | None:
    """A note's height: its own event's, or for a chord key (`key`: a later note on the same
    event) its merged sounds'."""
    ids = n.get("merged_events", []) if key else [n["event"]]
    es = [by_id[i] for i in ids if i in by_id]
    drums = [e for e in es if e["stem"] == "drums"]
    if drums and len(drums) == len(es):
        return PIECE_HEIGHT.get(split.drum_piece(drums[0]) or "")
    return _height([e for e in es if e["stem"] != "drums"], None)


def measure(
    chart: dict, events: list[dict], tempo_map: dict, sample_rate: int, keys: dict | None = None
) -> dict:
    """A keys chart's playability, intrinsic (no reference): the hard limits this module keeps
    and track H's keyboard keys (docs/tracks/H/scorecard.md, family 4), with H's thresholds.

    - `lane_gap_violations`: a note on a lane under the tier's `lane_gap_ms` after the last
      one's start, or before `release_ms` after a hold on it ends (`held_lane_taps`: inside
      the hold); `chord_violations`: onsets with more keys than `max_keys`.
    - `hard_violations` (H): two notes on one lane at once, a hold under 24 ms, more than 6
      keys at once, a lane with no note.
    - `flam_rate` (H): per 100 notes, successive onsets 1 to 35 ms apart.
    - `gap_violations_per_min` (H): successive onsets under 35 ms apart, a hold ending under
      24 ms before the next note on its lane, holds under 28 ms.
    - `jack_rate`, `fast_jack_rate`: per 100 notes, a note on a lane the previous onset used
      (fast: under twice the tier's gap). `anchor_rate`: per 100 keys, a key whose lane took 2
      of the previous 3 keys. `chord_share`: onsets with two or more keys. `hand_balance`:
      the left half's share of keys. `lane_use`: each lane's share.
    - `contour_*`: over successive single-key onsets whose heights are known (pitch; a drum
      piece's nominal height): where the height moves, the lane moves the same way (agree),
      the other way (reversal) or stays; where it repeats, the lane stays (repeat).
    Onsets are notes at one judged time (ms)."""
    s = settings(keys)
    tier = chart.get("tier", "expert")
    gap = float(_tier(s["lane_gap_ms"], tier))
    max_keys = int(_tier(s["max_keys"], tier))
    release = float(s["release_ms"])
    count = int((chart.get("lanes") or {}).get("count") or s["count"])
    by_id = {e["id"]: e for e in events}
    tm = TempoMap(tempo_map["anchors"])
    grid = chart.get("time_basis") == "grid"
    rows = []
    seen: set[str] = set()
    for n in chart["notes"]:
        e = by_id[n["event"]]
        b = beat_to_fraction(e["beat"])
        t = (tm.grid_sample(b) if grid else int(e["sample"])) * 1000.0 / sample_rate
        end = None
        if n["type"] == "hold":
            eb = beat_to_fraction(n["end_beat"])
            end = t + (tm.grid_sample(eb) - tm.grid_sample(b)) * 1000.0 / sample_rate
        rows.append((t, n["lane"], end, _note_height(n, by_id, n["event"] in seen)))
        seen.add(n["event"])
    rows.sort(key=lambda r: (r[0], r[1] if r[1] is not None else -1))
    onsets: list[list[tuple]] = []
    for r in rows:
        if onsets and r[0] == onsets[-1][0][0]:
            onsets[-1].append(r)
        else:
            onsets.append([r])
    n_notes = len(rows)
    span_min = max((rows[-1][0] - rows[0][0]) / 60000.0, 1e-9) if rows else 1e-9
    per100 = 100.0 / n_notes if n_notes else 0.0
    # hard limits (this module's)
    lane_gap = held_taps = 0
    last: dict[int, tuple[float, float | None]] = {}
    for t, ln, end, _h in rows:
        if ln is None:
            continue
        if ln in last:
            t0, e0 = last[ln]
            if e0 is not None and t < e0:
                held_taps += 1
                lane_gap += 1
            elif t - t0 < gap or (e0 is not None and t < e0 + release):
                lane_gap += 1
        last[ln] = (t, end)
    chord_v = sum(1 for o in onsets if len(o) > max_keys)
    # H's hard violations
    same_time = sum(len(o) - len({r[1] for r in o}) for o in onsets)
    short_holds = sum(1 for t, _l, end, _h in rows if end is not None and end - t < 24.0)
    wide = sum(1 for o in onsets if len(o) > 6)
    used = {r[1] for r in rows if r[1] is not None}
    empty = sum(1 for ln in range(count) if ln not in used) if rows else 0
    # H's gaps and flams
    flams = sum(
        1 for a, b in zip(onsets, onsets[1:], strict=False) if 1.0 <= b[0][0] - a[0][0] <= 35.0
    )
    close = sum(1 for a, b in zip(onsets, onsets[1:], strict=False) if b[0][0] - a[0][0] < 35.0)
    hold_end_close = 0
    nxt_on_lane: dict[int, float] = {}
    for t, ln, end, _h in reversed(rows):
        if end is not None and ln in nxt_on_lane and 0 <= nxt_on_lane[ln] - end < 24.0:
            hold_end_close += 1
        if ln is not None:
            nxt_on_lane[ln] = t
    tiny_holds = sum(1 for t, _l, end, _h in rows if end is not None and end - t < 28.0)
    # patterns
    jacks = fast = 0
    for a, b in zip(onsets, onsets[1:], strict=False):
        prev = {r[1] for r in a}
        for r in b:
            if r[1] in prev:
                jacks += 1
                fast += (r[0] - a[0][0]) < 2 * gap
    flat = [r[1] for o in onsets for r in sorted(o, key=lambda x: x[1])]
    anchors = sum(1 for k in range(3, len(flat)) if flat[k - 3 : k].count(flat[k]) >= 2)
    left = sum(1 for ln in flat if ln is not None and ln < count // 2)
    agree = rev = stay = steps = rep = rsteps = 0
    singles = [o[0] for o in onsets if len(o) == 1]
    for (_t0, l0, _e0, h0), (_t1, l1, _e1, h1) in zip(singles, singles[1:], strict=False):
        if h0 is None or h1 is None or l0 is None or l1 is None:
            continue
        if h1 != h0:
            steps += 1
            dl = (l1 > l0) - (l1 < l0)
            dh = (h1 > h0) - (h1 < h0)
            agree += dl == dh
            rev += dl == -dh
            stay += dl == 0
        else:
            rsteps += 1
            rep += l1 == l0
    return {
        "notes": n_notes,
        "onsets": len(onsets),
        "lane_gap_violations": lane_gap,
        "held_lane_taps": held_taps,
        "chord_violations": chord_v,
        "hard_violations": same_time + short_holds + wide + empty,
        "empty_lanes": empty,
        "flam_rate": flams * per100,
        "gap_violations_per_min": (close + hold_end_close + tiny_holds) / span_min,
        "jack_rate": jacks * per100,
        "fast_jack_rate": fast * per100,
        "anchor_rate": anchors * 100.0 / len(flat) if flat else 0.0,
        "chord_share": sum(1 for o in onsets if len(o) > 1) / len(onsets) if onsets else 0.0,
        "hand_balance": left / len(flat) if flat else None,
        "lane_use": [sum(1 for ln in flat if ln == k) / len(flat) for k in range(count)]
        if flat
        else [],
        "contour_steps": steps,
        "contour_agree": agree / steps if steps else None,
        "contour_reversal": rev / steps if steps else None,
        "contour_stay": stay / steps if steps else None,
        "contour_repeat": rep / rsteps if rsteps else None,
    }
