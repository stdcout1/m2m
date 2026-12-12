"""Playability on a keyboard: the scorecard's family 4 (docs/tracks/H/scorecard.md; results and
corruption tests in docs/tracks/H/playability.md).

Every score here is intrinsic (it reads one chart) and runs on our charts and on every human
chart alike, so a `band` key gets the human charts' distribution. Times are the charts' integer
samples; nothing here moves, rounds or quantises one.

**Rows.** A chord is the notes within `CHORD_MS` (1 ms) of the first of them: a human chart's
chord shares one sample (its notes share a beat), and the flam window starts at 1 ms. For
flams, notes at one grid position (equal exact beats) on a chart with lanes are one chord
whatever their measured spread (coordinator, 2026-12-12): a part's drum pieces of one beat,
each timed on its own stem, are a chord, not a flam.

**Which charts.** Keys that read lanes (`needs=("lanes",)`: the hard limits, the export's check
rates and the lane patterns) run where every note has a lane: our per-part maps (`drum_kit`,
`pitch_rank`, 3 to 5 lanes) and the human charts (StepMania 4, BMS 5 to 18, Clone Hero 5 or 6,
1 for vocals). They take any lane count, so they apply unchanged to a 4-key assignment of our
whole-song tiers once it lands. Flams, gaps and density run on every chart; on a lane-less
chart a flam is any two onsets 1 to 35 ms apart. Snap limits need exact beats (ours, StepMania,
BMS and Clone Hero; not osu!).

**Thresholds and their sources** (the survey, docs/tracks/H/scorecard_survey.md, sections 2 and
3, extracted them; numbers are facts, the osu! wiki's text is CC BY-NC 4.0 and is not quoted):

| constant | value | source |
|---|---|---|
| `CHORD_MS` | 1 ms | the brief: flams are 1 to 35 ms apart; human chords share a sample |
| `FLAM_MS` | 35 ms | Etterna `FlamJam.h` `group_tol` (MIT); osu!mania ranking criteria (RC): 35 ms between objects |
| `OBJECT_GAP_MS` | 35 ms | osu!mania RC guideline, every difficulty |
| `HOLD_RELEASE_MS` | 24 ms | osu!mania RC guideline: long-note end to the next object on its column |
| `HOLD_RULE_MS` | 24 ms | osu!mania RC rule: long notes held at least 24 ms |
| `HOLD_GUIDE_MS` | 28 ms | osu!mania RC guideline: long notes held at least 28 ms |
| `MAX_KEYS` | 6 | osu!mania RC rule: at most 6 notes pressed at once (Insane or lower) |
| `EMPTY_LANE_MIN` | 4 lanes | osu!mania RC rule: no empty column; applied (the brief) to charts of 4+ lanes |
| `SNAP` | per tier | osu!mania RC difficulty guidelines at 180 BPM; Scaling BPM page: 120 and 240 BPM are the breaking points where rhythm doubles or halves |
| `JACK_MS` | 149.5 ms | Etterna `Minijack.h` `slow_minijack_cutoff_ms` ("150ms is a 100 bpm 16th"), MIT |
| `DENSITY_WINDOW_S`, `DENSITY_STEP_S` | 2 s, 0.5 s | ChartGenEval `metrics/common.py` `_local_density_series` (MIT, commit 6863285) |
| `BALANCE_WINDOW_S` | 8 s | m2m.closeness `WINDOW_S` (about four bars at 120 BPM); no published threshold (survey 3.3) |
| `checks.DEFAULT_GAP_MS` | 60 ms | the export's own `short_gap` (m2m.beatmap.checks) |
"""

from __future__ import annotations

from fractions import Fraction

import numpy as np

from m2m.scorecard.core import Notes, Song, metric

FAMILY = "playability"
VERSION = "0.1.0"

CHORD_MS = 1.0
FLAM_MS = 35.0
FLAM_BINS_MS = (1.0, 5.0, 10.0, 20.0, 35.0)
OBJECT_GAP_MS = 35.0
HOLD_RELEASE_MS = 24.0
HOLD_RULE_MS = 24.0
HOLD_GUIDE_MS = 28.0
MAX_KEYS = 6
EMPTY_LANE_MIN = 4
JACK_MS = 149.5
DENSITY_WINDOW_S = 2.0
DENSITY_STEP_S = 0.5
BALANCE_WINDOW_S = 8.0
CHARTGENEVAL_COMMIT = "686328524b4f59080f3fd1a53e3c64063a5a8792"
SCALE_BPM = (
    120,
    240,
)  # osu! Scaling BPM: the effective tempo is the chart's, doubled or halved into [120, 240)
HOLD_TOL_S = (
    0.002  # a hold's length in beats from samples (no exact end beat) may fall short by rounding
)

F = Fraction
# The osu!mania RC's per-difficulty guidelines, at 180 BPM (survey 3.1), in beats of the scaled
# tempo. runs: (interval, most rows, most beats): a run is consecutive rows each at most
# `interval` after the last; a row past `most rows` of its run, or more than `most beats` after
# the run's first, violates. chord: most notes in a row, (under 7 lanes, 7 or more lanes).
# hold: the shortest long note. Our tiers map to the criteria's Easy, Normal, Hard and Insane.
SNAP = {
    "easy": {
        # no consecutive 1/4; at most 5 consecutive 1/2; chords of at most 2; held >= 1 beat
        "runs": ((F(1, 4), 2, None), (F(1, 2), 5, None)),
        "chord": (2, 2),
        "hold": F(1),
    },
    "normal": {
        # no consecutive 1/6; at most 5 consecutive 1/4; 4K <= 2, 7K <= 3; held >= 1/2 beat
        "runs": ((F(1, 6), 2, None), (F(1, 4), 5, None)),
        "chord": (2, 3),
        "hold": F(1, 2),
    },
    "hard": {
        # no consecutive 1/8 (3 grace notes excepted); 4K <= 3, 7K <= 4; held >= 1/4 beat
        "runs": ((F(1, 8), 3, None),),
        "chord": (3, 4),
        "hold": F(1, 4),
    },
    "expert": {
        # Insane: 1/8 streams of at most 4 beats; no chord or hold guideline
        "runs": ((F(1, 8), None, F(4)),),
        "chord": None,
        "hold": None,
    },
}


# ------------------------------------------------------------------------------------ #
# Shared pieces
# ------------------------------------------------------------------------------------ #


def _samples(n: Notes, ms: float) -> float:
    return ms * n.sample_rate / 1000.0


def has_lanes(n: Notes) -> bool:
    """Every note has a lane (core.unmet's `lanes` need)."""
    return bool(n.n_lanes) and len(n) > 0 and bool(np.all(n.lane >= 0))


def is_hold(n: Notes) -> np.ndarray:
    """Long notes: every note with an end (a zero-length hold is the shortest hold)."""
    return n.end >= 0


def rows(start: np.ndarray, window: float) -> np.ndarray:
    """Row (chord) index per note of sorted starts: a row is the notes less than `window`
    samples after its first note."""
    out = np.empty(len(start), dtype=np.int64)
    r, first = -1, None
    for i, s in enumerate(start.tolist()):
        if first is None or s - first >= window:
            r += 1
            first = s
        out[i] = r
    return out


def _row_lists(n: Notes) -> tuple[np.ndarray, list[np.ndarray]]:
    """(each row's start, the note indices of each row)."""
    if len(n) == 0:
        return np.zeros(0, np.int64), []
    r = rows(n.start, _samples(n, CHORD_MS))
    idx = np.split(np.arange(len(n)), np.flatnonzero(np.diff(r)) + 1)
    return n.start[[i[0] for i in idx]], idx


def _minutes(n: Notes, song: Song | None) -> float:
    """The song's length in minutes (all charts of a song share it); the chart's span without
    a song."""
    if song is not None and song.num_samples and song.num_samples > 0:
        return song.num_samples / song.sample_rate / 60.0
    if len(n) == 0:
        return 0.0
    last = max(int(n.start[-1]), int(n.end.max()))
    return max(1.0, (last - int(n.start[0])) / n.sample_rate) / 60.0


def map_notes(n: Notes) -> list[dict]:
    """The notes as m2m.beatmap.checks reads them (sample, lane, type, end_sample, beats)."""
    from m2m.timebase import fraction_to_beat

    out = []
    for i in range(len(n)):
        b = n.beat[i] if n.beat is not None else None
        eb = n.end_beat[i] if n.end_beat is not None else None
        hold = bool(n.end[i] >= 0)
        d = {
            "event": f"{i:07d}",
            "sample": int(n.start[i]),
            "time_ms": int(n.start[i]) * 1000.0 / n.sample_rate,
            "lane": int(n.lane[i]),
            "type": "hold" if hold else "tap",
            "beat": None if b is None else fraction_to_beat(b),
        }
        if hold:
            d["end_sample"] = int(n.end[i])
            d["end_beat"] = None if eb is None else fraction_to_beat(eb)
        out.append(d)
    return out


def export_checks(n: Notes, song: Song | None, gap_ms: float | None = None) -> dict[str, int]:
    """Counts of m2m.beatmap.checks.check_map on this chart (its default gap, or `gap_ms`)."""
    from m2m.beatmap import checks

    num = song.num_samples if song is not None and song.num_samples else int(n.end.max(initial=0))
    kw = {} if gap_ms is None else {"gap_ms": gap_ms}
    found = checks.check_map(map_notes(n), n.sample_rate, max(num, 1), **kw)
    return {c["check"]: int(c["count"]) for c in found}


# ------------------------------------------------------------------------------------ #
# Hard limits (osu!mania RC rules): gates
# ------------------------------------------------------------------------------------ #


def over_keys(n: Notes) -> int:
    """Rows where more than MAX_KEYS lanes are pressed: the row's lanes and the lanes of holds
    held through its start."""
    if not n.n_lanes or n.n_lanes <= MAX_KEYS:
        return 0
    starts, idx = _row_lists(n)
    hs = np.flatnonzero(is_hold(n))
    count = 0
    for t, ii in zip(starts.tolist(), idx, strict=True):
        lanes = set(n.lane[ii].tolist())
        if len(hs):
            held = hs[(n.start[hs] < t) & (n.end[hs] > t)]
            lanes |= set(n.lane[held].tolist())
        count += len(lanes) > MAX_KEYS
    return count


def empty_lanes(n: Notes) -> int:
    """Lanes of a chart of EMPTY_LANE_MIN or more lanes with no note."""
    if not n.n_lanes or n.n_lanes < EMPTY_LANE_MIN:
        return 0
    return n.n_lanes - len(set(n.lane.tolist()) & set(range(n.n_lanes)))


def hard_parts(n: Notes, song: Song | None) -> dict[str, int]:
    c = export_checks(n, song)
    length = n.end - n.start
    return {
        "hard_lane_overlap": c.get("lane_overlap", 0),
        "hard_note_in_hold": c.get("note_in_hold", 0),
        "hard_short_hold": int(np.sum(is_hold(n) & (length < _samples(n, HOLD_RULE_MS)))),
        "hard_over_6_keys": over_keys(n),
        "hard_empty_lanes": empty_lanes(n),
    }


@metric(
    "playability",
    "chart",
    {
        "hard_ok": ("check", "I", True, "1 when the chart has no hard violation"),
        "hard_violations": ("zero", "I", False, "count of the five hard limits below"),
        "hard_lane_overlap": ("zero", "I", False, "two notes on one lane at one sample"),
        "hard_note_in_hold": ("zero", "I", False, "a note inside a hold on its lane"),
        "hard_short_hold": ("zero", "I", False, "holds under 24 ms"),
        "hard_over_6_keys": ("zero", "I", False, "rows with more than 6 lanes pressed"),
        "hard_empty_lanes": ("zero", "I", False, "empty lanes of a 4+ lane chart"),
    },
    needs=("lanes",),
    corruption="double(0 ms): lane_overlap; double(): note_in_hold; cut_holds(10 ms): "
    "short_hold; merge_rows: over_6_keys (8+ lanes); fold_lanes: empty_lanes; "
    "mirror_lanes: unchanged",
)
def hard_limits(notes: Notes, song: Song) -> dict:
    """The osu!mania RC rules for every difficulty, as counts: two notes on one lane at once
    (the export's `lane_overlap`: one sample), a note inside a hold on its lane (the export's
    `note_in_hold`: decided on beats where both carry them, else more than 10 ms before the
    end), a hold under 24 ms, a row with more than 6 lanes pressed, an empty lane (4+ lanes)."""
    parts = hard_parts(notes, song)
    total = sum(parts.values())
    return {"hard_ok": float(total == 0), "hard_violations": total, **parts}


# ------------------------------------------------------------------------------------ #
# Flams
# ------------------------------------------------------------------------------------ #


def flam_partners(n: Notes) -> np.ndarray:
    """Per note, the index of the nearest earlier note on another lane (any earlier note on a
    lane-less chart) that starts 1 to 35 ms before it; -1 where there is none.

    On a chart with lanes, two notes at one grid position (equal exact `beat`) are one chord
    whatever their measured spread: a part's notes of one beat, timed apart on their own
    stems, are no flam (coordinator's decision, 2026-12-12; no time moves). Where either beat
    is unknown (osu!) the times alone decide. On one lane every pair counts."""
    lo, hi = _samples(n, CHORD_MS), _samples(n, FLAM_MS)
    lanes = has_lanes(n)
    start = n.start.tolist()
    lane = n.lane.tolist()
    beat = n.beat if (lanes and n.beat is not None and len(n.beat) == len(n)) else None
    out = np.full(len(n), -1, dtype=np.int64)
    for i, s in enumerate(start):
        for j in range(i - 1, -1, -1):
            d = s - start[j]
            if d > hi:
                break
            if d < lo or (lanes and lane[j] == lane[i]):
                continue
            if beat is not None and beat[i] is not None and beat[i] == beat[j]:
                continue  # one grid position: a chord
            out[i] = j
            break
    return out


def flam_gaps(n: Notes) -> np.ndarray:
    """Per note, the samples since its flam partner (flam_partners); -1 where there is none."""
    j = flam_partners(n)
    return np.where(j >= 0, n.start - n.start[np.maximum(j, 0)], -1)


def _bin_key(lo: float, hi: float) -> str:
    return f"flam_rate_{lo:g}_{hi:g}ms"


FLAM_BIN_KEYS = tuple(_bin_key(a, b) for a, b in zip(FLAM_BINS_MS, FLAM_BINS_MS[1:], strict=False))


@metric(
    "playability",
    "chart",
    {
        "flam_rate": ("down", "I", False, "flammed notes per 100 notes"),
        **{k: ("info", "I", False, "flam_rate by the flam's gap") for k in FLAM_BIN_KEYS},
    },
    corruption="split_chords(10 ms) at grid positions of their own: up; split_chords and "
    "jitter keeping beats: unchanged on a chart with lanes; double(3/7/15/30 ms) on a "
    "lane-less chart: the bin of the gap up; shift: unchanged; jitter(20 ms) without beats: up "
    "on clean charts only",
)
def flams(notes: Notes, song: Song) -> dict:
    """Notes 1 to 35 ms after a note on another lane (any note, without lanes), not in its
    chord, per 100 notes; split by that gap at 1, 5, 10, 20 and 35 ms (the last bin closed)."""
    if len(notes) == 0:
        return {"flam_rate": None, **dict.fromkeys(FLAM_BIN_KEYS)}
    g = flam_gaps(notes)
    gms = g[g >= 0] * 1000.0 / notes.sample_rate
    out = {"flam_rate": 100.0 * len(gms) / len(notes)}
    edges = FLAM_BINS_MS
    for k, (a, b) in zip(FLAM_BIN_KEYS, zip(edges, edges[1:], strict=False), strict=True):
        last = b == edges[-1]
        sel = (gms >= a) & ((gms <= b) if last else (gms < b))
        out[k] = 100.0 * int(sel.sum()) / len(notes)
    return out


# ------------------------------------------------------------------------------------ #
# Gap violations (osu!mania RC guidelines)
# ------------------------------------------------------------------------------------ #


def gap_parts(n: Notes, song: Song | None) -> dict[str, int]:
    """Counts: rows less than 35 ms after the previous row (any lanes); notes on a hold's lane
    less than 24 ms after its end (the export's `hold_release` at 24 ms; lane charts only);
    holds under 28 ms."""
    if len(n) == 0:
        return {"objects": 0, "release": 0, "short_hold": 0}
    starts, _ = _row_lists(n)
    objects = int(np.sum(np.diff(starts) < _samples(n, OBJECT_GAP_MS)))
    release = export_checks(n, song, HOLD_RELEASE_MS).get("hold_release", 0) if has_lanes(n) else 0
    length = n.end - n.start
    short = int(np.sum(is_hold(n) & (length < _samples(n, HOLD_GUIDE_MS))))
    return {"objects": objects, "release": release, "short_hold": short}


@metric(
    "playability",
    "chart",
    {"gap_violations_per_min": ("down", "I", False, "osu!mania RC gap guidelines per minute")},
    corruption="double(20 ms): up; cut_holds(10 ms): up",
)
def gaps(notes: Notes, song: Song) -> dict:
    """Gap guideline violations (gap_parts) per minute of the song."""
    mins = _minutes(notes, song)
    if len(notes) == 0 or mins <= 0:
        return {"gap_violations_per_min": None}
    return {"gap_violations_per_min": sum(gap_parts(notes, song).values()) / mins}


# ------------------------------------------------------------------------------------ #
# Snap limits per tier (osu!mania RC difficulty guidelines, scaled to tempo)
# ------------------------------------------------------------------------------------ #


def scale_of(n: Notes) -> tuple[Fraction, float] | None:
    """(2**k, the chart's mean tempo in BPM), k the octave that brings the tempo into [120,
    240) (Scaling BPM). The mean tempo is the beats over the seconds between the first and the
    last row."""
    b = n.beat
    first = min(range(len(n)), key=lambda i: (b[i], n.start[i]))
    last = max(range(len(n)), key=lambda i: (b[i], n.start[i]))
    db = b[last] - b[first]
    dt = (int(n.start[last]) - int(n.start[first])) / n.sample_rate
    if db <= 0 or dt <= 0:
        return None
    bpm = 60.0 * float(db) / dt
    k = 0
    while bpm * 2.0**k < SCALE_BPM[0]:
        k += 1
    while bpm * 2.0**k >= SCALE_BPM[1]:
        k -= 1
    return Fraction(2) ** k, bpm


def snap_parts(n: Notes) -> dict[str, int] | None:
    """Violations of the chart's tier's guidelines (SNAP), on exact beats: rows past a run's
    limit, notes past a row's chord limit, holds shorter than the tier's least length. Rows
    here are notes on one beat. None without a tier, without exact beats or tempo."""
    rules = SNAP.get(n.tier or "")
    if rules is None or len(n) < 2 or n.beat is None or any(x is None for x in n.beat):
        return None
    sc = scale_of(n)
    if sc is None:
        return None
    scale, bpm = sc
    beats = sorted(set(n.beat))
    count = {b: 0 for b in beats}
    for b in n.beat:
        count[b] += 1
    bad_rows: set[int] = set()
    for interval, most_rows, most_beats in rules["runs"]:
        i = 0
        while i < len(beats):
            j = i
            while j + 1 < len(beats) and (beats[j + 1] - beats[j]) * scale <= interval:
                j += 1
            for r in range(i, j + 1):
                past_rows = most_rows is not None and r - i + 1 > most_rows
                past_beats = most_beats is not None and (beats[r] - beats[i]) * scale > most_beats
                if past_rows or past_beats:
                    bad_rows.add(r)
            i = j + 1
    chord = 0
    if rules["chord"] is not None:
        limit = rules["chord"][1 if (n.n_lanes or 4) >= 7 else 0]
        chord = sum(max(0, c - limit) for c in count.values())
    short = 0
    if rules["hold"] is not None:
        per_s = bpm / 60.0 * float(scale)  # scaled beats per second
        for i in np.flatnonzero(is_hold(n)).tolist():
            eb = n.end_beat[i] if n.end_beat is not None else None
            if eb is not None:
                short += (eb - n.beat[i]) * scale < rules["hold"]
            else:
                length = (int(n.end[i]) - int(n.start[i])) / n.sample_rate
                short += length * per_s < float(rules["hold"]) - HOLD_TOL_S * per_s
    return {"runs": len(bad_rows), "chord": chord, "hold": short}


@metric(
    "playability",
    "chart",
    {"snap_violations": ("down", "I", False, "tier snap guideline violations per 100 notes")},
    needs=("beats",),
    corruption="double_beats (a note at every midpoint beat; three times on real charts): up; "
    "halve_holds x2: up",
)
def snap(notes: Notes, song: Song) -> dict:
    """The osu!mania RC's per-difficulty guidelines for the chart's tier, scaled to tempo
    (snap_parts), per 100 notes."""
    parts = snap_parts(notes)
    if parts is None:
        return {"snap_violations": None}
    return {"snap_violations": 100.0 * sum(parts.values()) / len(notes)}


# ------------------------------------------------------------------------------------ #
# The export's checks (m2m.beatmap.checks) as rates
# ------------------------------------------------------------------------------------ #

CHECK_KEYS = {
    "check_rate_short_gap": "short_gap",
    "check_rate_note_in_hold": "note_in_hold",
    "check_rate_lane_overlap": "lane_overlap",
}


@metric(
    "playability",
    "chart",
    {k: ("down", "I", False, f"the export's {c} per 100 notes") for k, c in CHECK_KEYS.items()},
    needs=("lanes",),
    corruption="double(30 ms): short_gap; double(): note_in_hold; double(0 ms): lane_overlap",
)
def check_rates(notes: Notes, song: Song) -> dict:
    """m2m.beatmap.checks' warnings per 100 notes, at the export's defaults (60 ms gap)."""
    if len(notes) == 0:
        return dict.fromkeys(CHECK_KEYS)
    c = export_checks(notes, song)
    return {k: 100.0 * c.get(v, 0) / len(notes) for k, v in CHECK_KEYS.items()}


# ------------------------------------------------------------------------------------ #
# Lane patterns: descriptive, against the human band
# ------------------------------------------------------------------------------------ #

LANE_KEYS = ("jack_rate", "anchor_rate", "chord_share", "hand_balance")


def hands(n_lanes: int) -> tuple[set[int], set[int]]:
    """Left and right lanes: the lower and upper halves; the middle lane of an odd count is
    neither (a thumb, or either hand)."""
    h = n_lanes // 2
    return set(range(h)), set(range(n_lanes - h, n_lanes))


@metric(
    "playability",
    "chart",
    {
        "jack_rate": ("band", "B", False, "notes on a lane of the previous row within 149.5 ms"),
        "anchor_rate": ("band", "B", False, "notes on a lane of the row two back, not a trill"),
        "chord_share": ("band", "B", False, "rows with notes on two or more lanes"),
        "hand_balance": ("band", "B", False, "1 - |left - right| / (left + right) per 8 s"),
    },
    needs=("lanes",),
    corruption="fold_lanes(1): jack up, chord_share down; anchor_rows: anchor up; "
    "fold_lanes(half): hand_balance down; merge_rows: chord_share up; mirror_lanes: "
    "unchanged",
)
def lane_patterns(notes: Notes, song: Song) -> dict:
    """- `jack_rate`: per 100 notes, notes on a lane that the previous row also used, at most
      149.5 ms later (Etterna's minijack cutoff; the RC glossary's jack and minijack);
    - `anchor_rate`: per 100 notes, notes on a lane that the row two back used and the previous
      row did not, within 2 x 149.5 ms, where the previous row is not the lanes of the row three
      back (that is a trill): one finger kept on every other row of a stream (the RC
      glossary's anchor; this counting rule is our own);
    - `chord_share`: the share of rows with notes on two or more lanes;
    - `hand_balance`: 1 - sum |L - R| / sum (L + R) over 8 s windows, L and R the notes on the
      lower and upper half of the lanes (`hands`). 1 is even; 0 is one hand only.

    None on a chart of fewer than two lanes."""
    if not has_lanes(notes) or notes.n_lanes < 2:
        return dict.fromkeys(LANE_KEYS)
    starts, idx = _row_lists(notes)
    sets = [frozenset(notes.lane[ii].tolist()) for ii in idx]
    t = starts.astype(np.float64) * 1000.0 / notes.sample_rate
    jack = anchor = 0
    for i, lanes in enumerate(sets):
        if i >= 1 and t[i] - t[i - 1] <= JACK_MS:
            jack += len(lanes & sets[i - 1])
        if i >= 2 and t[i] - t[i - 2] <= 2 * JACK_MS:
            trill = i >= 3 and sets[i - 1] == sets[i - 3] and t[i - 1] - t[i - 3] <= 2 * JACK_MS
            if not trill:
                anchor += len((lanes & sets[i - 2]) - sets[i - 1])
    chords = sum(len(s) >= 2 for s in sets)
    left, right = hands(notes.n_lanes)
    w = int(BALANCE_WINDOW_S * notes.sample_rate)
    win = (notes.start - notes.start[0]) // w
    diff = tot = 0
    for k in np.unique(win).tolist():
        ln = notes.lane[win == k].tolist()
        a = sum(x in left for x in ln)
        b = sum(x in right for x in ln)
        diff += abs(a - b)
        tot += a + b
    return {
        "jack_rate": 100.0 * jack / len(notes),
        "anchor_rate": 100.0 * anchor / len(notes),
        "chord_share": chords / len(sets),
        "hand_balance": 1.0 - diff / tot if tot else None,
    }


# ------------------------------------------------------------------------------------ #
# Density (ChartGenEval's local density series, on onsets)
# ------------------------------------------------------------------------------------ #


def local_density(n: Notes) -> np.ndarray:
    """ChartGenEval's local density series (`_local_density_series`, MIT, commit 6863285):
    onsets per second in 2 s windows every 0.5 s, from the first onset to the last onset less
    the window. Onsets are m2m.closeness's (notes within 20 ms of the first are one), so a chord
    or a flam counts once, as in closeness's density keys. Times are exact samples (ChartGenEval
    rounds to microseconds first; nothing here depends on that)."""
    from m2m import closeness

    on, _, _ = closeness.onsets(n.start, None, n.sample_rate)
    if len(on) < 2:
        return np.zeros(0)
    t = (on - on[0]) / n.sample_rate
    end = float(t[-1])
    if end <= 0:
        return np.zeros(0)
    starts = np.arange(0.0, max(0.0, end - DENSITY_WINDOW_S) + DENSITY_STEP_S, DENSITY_STEP_S)
    counts = np.searchsorted(t, starts + DENSITY_WINDOW_S, "left") - np.searchsorted(
        t, starts, "left"
    )
    return counts / DENSITY_WINDOW_S


@metric(
    "playability",
    "chart",
    {
        "peak_nps": ("band", "B", False, "ChartGenEval local_nps_max (2 s windows)"),
        "density_spike": ("band", "B", False, "ChartGenEval local_nps_delta_p95"),
    },
    corruption="double(): peak up; drop(0.5): peak down; burst (one 8 s window four times as dense): spike up",
)
def density(notes: Notes, song: Song) -> dict:
    """`peak_nps`: the local density series' maximum (ChartGenEval's `local_nps_max`);
    `density_spike`: the 95th percentile of its absolute steps (`local_nps_delta_p95`). The
    scorecard bands both against the human charts of the tier; ChartGenEval's own spike score
    is a one-sided limit at the official charts' 95th percentile."""
    local = local_density(notes)
    if not len(local):
        return {"peak_nps": None, "density_spike": None}
    steps = np.abs(np.diff(local))
    return {
        "peak_nps": float(local.max()),
        "density_spike": float(np.percentile(steps, 95)) if len(steps) else 0.0,
    }


ALL_KEYS = (
    "hard_ok",
    "hard_violations",
    "hard_lane_overlap",
    "hard_note_in_hold",
    "hard_short_hold",
    "hard_over_6_keys",
    "hard_empty_lanes",
    "flam_rate",
    *FLAM_BIN_KEYS,
    "gap_violations_per_min",
    "snap_violations",
    *CHECK_KEYS,
    *LANE_KEYS,
    "peak_nps",
    "density_spike",
)


# ------------------------------------------------------------------------------------ #
# Corruptions this family's tests need beyond m2m.scorecard.corrupt (proposed for it,
# docs/tracks/H/playability.md). They damage charts for tests only; times move here only to
# build a wrong chart on purpose.
# ------------------------------------------------------------------------------------ #


def jitter(n: Notes, ms: float, seed: int = 0, keep_beats: bool = True) -> Notes:
    """Every note (and its end) moved by its own uniform offset in [-ms, ms]. With
    `keep_beats`, as a measured time keeps its grid beat: a chord's notes spread but stay one
    grid position (no flam on a chart with lanes). Without, the beats are dropped and the
    times alone decide: chords split into flams."""
    import copy

    from m2m.scorecard import corrupt

    rng = np.random.default_rng(seed)
    d = np.round(rng.uniform(-ms, ms, len(n)) * n.sample_rate / 1000.0).astype(np.int64)
    out = copy.copy(n)
    out.start = n.start + d
    out.end = np.where(n.end >= 0, n.end + d, -1)
    if not keep_beats:
        out.beat, out.end_beat = None, None
    return corrupt._sorted(out)


def double_beats(n: Notes) -> Notes:
    """A tap at the exact midpoint beat between each two consecutive beats of the chart, on
    the earlier beat's first lane, half way between their samples: every interval halves and
    keeps exact beats (corrupt.double gives its new notes no beat)."""
    import copy

    from m2m.scorecard import corrupt

    order = sorted(range(len(n)), key=lambda i: (n.beat[i], n.start[i]))
    firsts: dict = {}
    for i in order:
        firsts.setdefault(n.beat[i], i)
    beats = sorted(firsts)
    add = [(firsts[a], firsts[b], (a + b) / 2) for a, b in zip(beats, beats[1:], strict=False)]
    out = copy.copy(n)
    out.start = np.concatenate([n.start, [(n.start[i] + n.start[j]) // 2 for i, j, _ in add]])
    out.start = out.start.astype(np.int64)
    out.end = np.concatenate([n.end, np.full(len(add), -1)]).astype(np.int64)
    out.lane = np.concatenate([n.lane, [n.lane[i] for i, _, _ in add]]).astype(np.int64)
    out.beat = [*n.beat, *(b for _, _, b in add)]
    out.end_beat = None if n.end_beat is None else [*n.end_beat, *([None] * len(add))]
    out.part = None if n.part is None else [*n.part, *([None] * len(add))]
    return corrupt._sorted(out)


def merge_rows(n: Notes, k: int = 2) -> Notes:
    """Every k consecutive rows start together at the first one's sample and beat: chords
    grow (and may stack two notes on one lane)."""
    import copy

    from m2m.scorecard import corrupt

    r = rows(n.start, _samples(n, CHORD_MS))
    first_of_row = np.r_[0, np.flatnonzero(np.diff(r)) + 1]
    lead = first_of_row[(r // k) * k]
    out = copy.copy(n)
    out.start = n.start[lead]
    out.beat = None if n.beat is None else [n.beat[i] for i in lead]
    return corrupt._sorted(out)


def fold_lanes(n: Notes, k: int) -> Notes:
    """Every lane folded onto the first k (lane mod k); the lane count stays, so the others
    are empty."""
    import copy

    from m2m.scorecard import corrupt

    out = copy.copy(n)
    out.lane = np.where(n.lane >= 0, n.lane % k, -1)
    return corrupt._sorted(out)


def anchor_rows(n: Notes) -> Notes:
    """As many anchors as the rhythm allows, each row on one lane: a row repeats the lane of
    the row two back wherever lane_patterns would count that as an anchor (within 2 x 149.5
    ms, the previous row elsewhere, no trill); any other row takes the next lane of a cycle
    that skips the two rows before it (0 1 0 2 0 3 ... in a stream). No jack is made. On a
    chart of single notes the anchor count cannot fall: anchors never sit on adjacent rows,
    and choosing them greedily from the left gives the most the rhythm allows."""
    import copy

    from m2m.scorecard import corrupt

    if not n.n_lanes or n.n_lanes < 3:
        return n
    starts, idx = _row_lists(n)
    t = starts * 1000.0 / n.sample_rate
    lane = np.zeros(len(idx), dtype=np.int64)
    nxt = 0
    for i in range(len(idx)):
        anchor = (
            i >= 2
            and t[i] - t[i - 2] <= 2 * JACK_MS
            and lane[i - 2] != lane[i - 1]
            and not (i >= 3 and lane[i - 1] == lane[i - 3] and t[i - 1] - t[i - 3] <= 2 * JACK_MS)
        )
        if anchor:
            lane[i] = lane[i - 2]
            continue
        avoid = {int(lane[j]) for j in (i - 1, i - 2) if j >= 0}
        while nxt % n.n_lanes in avoid:
            nxt += 1
        lane[i] = nxt % n.n_lanes
        nxt += 1
    out = copy.copy(n)
    out.lane = np.concatenate([np.full(len(ii), lane[r]) for r, ii in enumerate(idx)])
    return corrupt._sorted(out)


SPLIT_BEAT_STEP = Fraction(1, 192)  # a grid finer than any chart's: a grace note's position


def split_chords(n: Notes, ms: float = 10.0, keep_beats: bool = True) -> Notes:
    """Every chord spread: the k-th note of a row (k = 0, 1, ...) `k * ms` later. With
    `keep_beats`, as two stems' notes of one beat measured apart: still one grid position, so
    no flam on a chart with lanes. Without, the k-th note is also charted `k` 192nds of a beat
    later, at a grid position of its own: a flam."""
    import copy

    from m2m.scorecard import corrupt

    r = rows(n.start, _samples(n, CHORD_MS))
    first = np.r_[0, np.flatnonzero(np.diff(r)) + 1]
    k = np.arange(len(n)) - first[r]
    d = np.round(k * ms * n.sample_rate / 1000.0).astype(np.int64)
    out = copy.copy(n)
    out.start = n.start + d
    out.end = np.where(n.end >= 0, n.end + d, -1)
    if not keep_beats:
        if n.beat is not None and len(n.beat) == len(n):
            out.beat = [
                None if b is None else b + int(kk) * SPLIT_BEAT_STEP
                for b, kk in zip(n.beat, k.tolist(), strict=True)
            ]
        else:
            out.beat = None
    return corrupt._sorted(out)


def burst(n: Notes, at_s: float, window_s: float = 8.0, k: int = 3) -> Notes:
    """The notes of one window [at_s, at_s + window_s) with `k` taps spread evenly between each
    and the next note: one passage (k + 1) times as dense, a density spike."""
    import copy

    from m2m.scorecard import corrupt

    t0 = int(at_s * n.sample_rate)
    t1 = t0 + int(window_s * n.sample_rate)
    nxt = np.append(n.start[1:], n.start[-1] + n.sample_rate // 2)
    sel = np.flatnonzero((n.start >= t0) & (n.start < t1) & (nxt > n.start))
    extra = np.concatenate(
        [n.start[sel] + (nxt[sel] - n.start[sel]) * j // (k + 1) for j in range(1, k + 1)]
    )
    m = k * len(sel)
    out = copy.copy(n)
    out.start = np.concatenate([n.start, extra]).astype(np.int64)
    out.end = np.concatenate([n.end, np.full(m, -1)]).astype(np.int64)
    out.lane = np.concatenate([n.lane, np.tile(n.lane[sel], k)]).astype(np.int64)
    for f in ("beat", "end_beat", "part"):
        v = getattr(n, f)
        setattr(out, f, None if v is None else [*v, *([None] * m)])
    return corrupt._sorted(out)


def cut_holds(n: Notes, ms: float = 10.0) -> Notes:
    """Every hold ends `ms` after its start: holds too short to hold."""
    import copy

    out = copy.copy(n)
    out.end = np.where(n.end >= 0, n.start + int(round(ms * n.sample_rate / 1000.0)), -1)
    out.end_beat = None
    return out
