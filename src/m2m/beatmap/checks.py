"""Playability checks and statistics of one exported map (docs/formats/m2m-beatmap.md).

Checks are reported, never fixed: the exporter does not move, drop or add a note to satisfy
one (invariant 2). Gaps and overlaps are measured on exact times (sample / sample_rate), not
on the rounded milliseconds, so a check never depends on the export's own rounding.

| Check | Severity | Fires when |
|---|---|---|
| `empty` | warning | the map has no notes |
| `lane_overlap` | warning | two notes on one lane start at the same sample |
| `note_in_hold` | warning | a note on a lane starts while a hold on that lane is held: its beat is before the hold's `end_beat` (without beats: it starts more than `joint_ms` before the hold ends) |
| `short_gap` | warning | on one lane, a note starts less than `gap_ms` after the previous tap there |
| `hold_release` | info | a note on a hold's lane is not inside it but starts less than `gap_ms` after its end (or a little before it, where the note's measured time is early of its beat): the release and the next press (nearly) coincide. Usual where an 808 rings until the next kick. |

A hold ends on the grid (its `end_beat`) while, with `time_basis: measured`, the next note's
time is its measured sound, which may sit up to ~30 ms before its beat. So whether a note is inside
a hold is decided on beats, exactly, when the notes carry them (full detail).

| `degenerate_hold` | warning | a hold does not end after it starts |
| `outside_audio` | warning | a note starts or ends outside the audio |
"""

from __future__ import annotations

from bisect import bisect_left
from collections import defaultdict
from fractions import Fraction

CHECKS = (
    "empty",
    "lane_overlap",
    "note_in_hold",
    "short_gap",
    "hold_release",
    "degenerate_hold",
    "outside_audio",
)
SEVERITY = {c: "info" if c == "hold_release" else "warning" for c in CHECKS}
DEFAULT_GAP_MS = 60.0
DEFAULT_JOINT_MS = 10.0
EXAMPLES = 5
DENSITY_WINDOW_MS = 1000


def _ms(sample: int, sr: int) -> float:
    return sample * 1000.0 / sr


def _beat(b) -> Fraction | None:
    return None if b is None else Fraction(b[0]) + Fraction(b[1], b[2])


def check_map(
    notes: list[dict],
    sr: int,
    num_samples: int,
    gap_ms: float = DEFAULT_GAP_MS,
    joint_ms: float = DEFAULT_JOINT_MS,
) -> list[dict]:
    """Checks of one map's notes (dicts with sample, lane, type, end_sample for holds).

    One entry per check that fired: {"check", "severity", "count", "detail", "examples"},
    the examples being the first few occurrences as {"time_ms", "lane", ...}."""
    found: dict[str, list[dict]] = defaultdict(list)
    if not notes:
        found["empty"].append({})
    by_lane: dict[int, list[dict]] = defaultdict(list)
    for n in notes:
        by_lane[n["lane"]].append(n)
        end = n.get("end_sample", n["sample"])
        if n["sample"] < 0 or n["sample"] >= num_samples or end > num_samples:
            found["outside_audio"].append({"time_ms": n["time_ms"], "lane": n["lane"]})
        if n["type"] == "hold" and n["end_sample"] <= n["sample"]:
            found["degenerate_hold"].append({"time_ms": n["time_ms"], "lane": n["lane"]})
    gap = gap_ms * sr / 1000.0  # in samples: exact comparisons below
    joint = joint_ms * sr / 1000.0
    for lane in sorted(by_lane):
        prev = None
        hold = None  # (start, end, end_beat) of the latest-ending hold so far on this lane
        for n in sorted(by_lane[lane], key=lambda n: (n["sample"], n.get("event", ""))):
            s = n["sample"]
            ex = {"time_ms": n["time_ms"], "lane": lane}
            inside = near = False
            if hold is not None and hold[0] < s:
                beat = _beat(n.get("beat"))
                if beat is not None and hold[2] is not None:
                    inside = beat < hold[2]
                else:
                    inside = s - hold[1] < -joint
                near = s - hold[1] < gap
            if prev is not None and s == prev["sample"]:
                found["lane_overlap"].append(ex)
            elif inside or near:
                row = {
                    **ex,
                    "hold_ms": round(_ms(hold[0], sr)),
                    "from_end_ms": round(_ms(s - hold[1], sr), 3),
                }
                found["note_in_hold" if inside else "hold_release"].append(row)
            elif prev is not None and prev["type"] == "tap" and s - prev["sample"] < gap:
                found["short_gap"].append({**ex, "gap_ms": round(_ms(s - prev["sample"], sr), 3)})
            if n["type"] == "hold" and (hold is None or n["end_sample"] > hold[1]):
                hold = (s, n["end_sample"], _beat(n.get("end_beat")))
            prev = n
    details = {
        "empty": "the map has no notes",
        "lane_overlap": "two notes on one lane start at the same time",
        "note_in_hold": "a note starts on a lane while a hold on that lane is held (its beat"
        f" is before the hold's end_beat; without beats: more than {joint_ms:g} ms before its"
        " end)",
        "short_gap": f"a note starts less than {gap_ms:g} ms after the previous tap on its lane",
        "hold_release": f"a note starts on a hold's lane less than {gap_ms:g} ms after the"
        " hold ends, or on its end beat: release and press (nearly) coincide",
        "degenerate_hold": "a hold does not end after it starts",
        "outside_audio": "a note lies outside the audio",
    }
    return [
        {
            "check": c,
            "severity": SEVERITY[c],
            "count": len(found[c]) if c != "empty" else 1,
            "detail": details[c],
            "examples": [x for x in found[c][:EXAMPLES] if x],
        }
        for c in CHECKS
        if found.get(c)
    ]


class LinkError(ValueError):
    """A derived-from link that does not resolve, points at its own map, or closes a cycle."""


def check_links(maps: list[dict]) -> tuple[dict[str, list[str]], dict[str, dict]]:
    """Derived-from links of one package's maps (notes with `from`: {map, event}).

    Returns (per map id, the sorted ids of the maps its notes come from; per map id, a
    `link_end` check entry where a derived hold ends after its source, or a source tap became a
    hold). Raises LinkError where a link names no exported map, its own map, no note of that
    event (or more than one), a note at another sample while both maps share a time basis
    (a moved time), or where the links between maps form a cycle (they are one way)."""
    by_id = {m["id"]: m for m in maps}
    index: dict[str, dict[str, list[dict]]] = {}
    for m in maps:
        idx: dict[str, list[dict]] = defaultdict(list)
        for n in m["notes"]:
            idx[n.get("event")].append(n)
        index[m["id"]] = idx
    derived: dict[str, list[str]] = {}
    ends: dict[str, dict] = {}
    for m in maps:
        sources: set[str] = set()
        long = []
        for n in m["notes"]:
            link = n.get("from")
            if not link:
                continue
            t = by_id.get(link.get("map"))
            if t is None or t["id"] == m["id"]:
                raise LinkError(
                    f"{m['id']}: a note at {n['time_ms']} ms names map {link.get('map')!r}"
                )
            found = index[t["id"]].get(link.get("event"), [])
            if len(found) != 1:
                raise LinkError(
                    f"{m['id']}: a note at {n['time_ms']} ms names event {link.get('event')!r} of "
                    f"{t['id']}, which has {len(found)} notes of it"
                )
            src = found[0]
            if t["time_basis"] == m["time_basis"] and src["sample"] != n["sample"]:
                raise LinkError(
                    f"{m['id']}: a note at sample {n['sample']} comes from {t['id']}'s note at "
                    f"sample {src['sample']}: a derived note never moves"
                )
            if n["type"] == "hold" and (
                src["type"] != "hold" or n["end_sample"] > src["end_sample"]
            ):
                long.append({"time_ms": n["time_ms"], "lane": n["lane"], "from": t["id"]})
            sources.add(t["id"])
        derived[m["id"]] = sorted(sources)
        if long:
            ends[m["id"]] = {
                "check": "link_end",
                "severity": "warning",
                "count": len(long),
                "detail": "a derived hold ends after the note it comes from (or that note is a tap)",
                "examples": long[:EXAMPLES],
            }
    # One way: no map may reach itself through links.
    state: dict[str, int] = {}

    def visit(mid: str, path: list[str]) -> None:
        if state.get(mid) == 2:
            return
        if state.get(mid) == 1:
            raise LinkError("derived-from links form a cycle: " + " -> ".join([*path, mid]))
        state[mid] = 1
        for nxt in derived.get(mid, []):
            visit(nxt, [*path, mid])
        state[mid] = 2

    for mid in derived:
        visit(mid, [])
    return derived, ends


def map_stats(notes: list[dict], sr: int, num_samples: int) -> dict:
    """Statistics of one map's notes (sorted by sample): counts, density, gaps, holds.

    nps is notes per second over the map's span (first to last note start, at least 1 s);
    peak_nps the most note starts in any 1 s window starting at a note; min_lane_gap_ms the
    shortest start-to-start interval between notes on one lane; density the note starts per
    1 s window from time 0 (window k covers [k, k + 1) s)."""
    n = len(notes)
    holds = [x for x in notes if x["type"] == "hold"]
    starts = sorted(x["sample"] for x in notes)
    out: dict = {
        "notes": n,
        "taps": n - len(holds),
        "holds": len(holds),
        "chords": 0,
        "lanes_used": len({x["lane"] for x in notes}),
        "first_ms": notes[0]["time_ms"] if notes else None,
        "last_ms": max(x["time_ms"] for x in notes) if notes else None,
        "nps": 0.0,
        "peak_nps": 0.0,
        "min_lane_gap_ms": None,
        "hold_ms": round(sum(_ms(x["end_sample"] - x["sample"], sr) for x in holds), 3),
    }
    if notes:
        span = max(1.0, (starts[-1] - starts[0]) / sr)
        out["nps"] = round(n / span, 4)
        win = sr  # 1 s
        out["peak_nps"] = float(max(bisect_left(starts, s + win) - i for i, s in enumerate(starts)))
        per_pos: dict[int, int] = defaultdict(int)
        for x in notes:
            per_pos[x["sample"]] += 1
        out["chords"] = sum(1 for v in per_pos.values() if v > 1)
        gaps = []
        by_lane: dict[int, list[int]] = defaultdict(list)
        for x in notes:
            by_lane[x["lane"]].append(x["sample"])
        for v in by_lane.values():
            v.sort()
            gaps += [b - a for a, b in zip(v, v[1:], strict=False)]
        if gaps:
            out["min_lane_gap_ms"] = round(_ms(min(gaps), sr), 3)
    windows = -(-num_samples // sr) if num_samples > 0 else 0
    counts = [0] * windows
    for s in starts:
        k = s // sr
        if 0 <= k < windows:
            counts[k] += 1
    out["density"] = {"window_ms": DENSITY_WINDOW_MS, "counts": counts}
    return out
