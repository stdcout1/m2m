# The star rating below (`star_rating` and the helpers it calls) is a port of osu!mania's
# difficulty calculator from ppy/osu at commit 6de01889181489597befc0aa2e6b2477b8cfd571
# (2026-12-11): osu.Game.Rulesets.Mania/Difficulty/{ManiaDifficultyCalculator.cs,
# Skills/Strain.cs, Evaluators/IndividualStrainEvaluator.cs,
# Evaluators/OverallStrainEvaluator.cs, Preprocessing/ManiaDifficultyHitObject.cs},
# osu.Game.Rulesets.Mania/MathUtils/LegacySortHelper.cs and
# osu.Game/Rulesets/Difficulty/{Skills/StrainSkill.cs, Skills/StrainDecaySkill.cs,
# Preprocessing/DifficultyHitObject.cs, Utils/DiffUtils.cs}; `Precision.DefinitelyBigger` from
# ppy/osu-framework (MIT) at fe47c276c0e980b9e5eee2ac27bcf2a33ee281b3. Each of those files reads
# "Copyright (c) ppy Pty Ltd <contact@ppy.sh>. Licensed under the MIT Licence." The licence:
#
#   Copyright (c) 2025 ppy Pty Ltd <contact@ppy.sh>.
#
#   Permission is hereby granted, free of charge, to any person obtaining a copy
#   of this software and associated documentation files (the "Software"), to deal
#   in the Software without restriction, including without limitation the rights
#   to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
#   copies of the Software, and to permit persons to whom the Software is
#   furnished to do so, subject to the following conditions:
#
#   The above copyright notice and this permission notice shall be included in
#   all copies or substantial portions of the Software.
#
#   THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
#   IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
#   FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
#   AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
#   LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
#   OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
#   THE SOFTWARE.
#
# The groove radar (`groove_radar`) follows StepMania's NoteDataUtil::CalculateRadarValues,
# stepmania/stepmania branch 5_1-new at commit 7cbaff8ce2dcbede32dd3d6f3f2d8fafeafd674e
# (src/NoteDataUtil.cpp, src/NoteTypes.cpp). StepMania's README: "All of our source code is
# under the MIT license." The file's notice:
#
#   (c) 2001-2004 Chris Danford, Glenn Maynard
#   All rights reserved.
#
#   Permission is hereby granted, free of charge, to any person obtaining a
#   copy of this software and associated documentation files (the
#   "Software"), to deal in the Software without restriction, including
#   without limitation the rights to use, copy, modify, merge, publish,
#   distribute, and/or sell copies of the Software, and to permit persons to
#   whom the Software is furnished to do so, provided that the above
#   copyright notice(s) and this permission notice appear in all copies of
#   the Software and that both the above copyright notice(s) and this
#   permission notice appear in supporting documentation.
#
#   THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS
#   OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
#   MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT OF
#   THIRD PARTY RIGHTS. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR HOLDERS
#   INCLUDED IN THIS NOTICE BE LIABLE FOR ANY CLAIM, OR ANY SPECIAL INDIRECT
#   OR CONSEQUENTIAL DAMAGES, OR ANY DAMAGES WHATSOEVER RESULTING FROM LOSS
#   OF USE, DATA OR PROFITS, WHETHER IN AN ACTION OF CONTRACT, NEGLIGENCE OR
#   OTHER TORTIOUS ACTION, ARISING OUT OF OR IN CONNECTION WITH THE USE OR
#   PERFORMANCE OF THIS SOFTWARE.
"""The scorecard's difficulty family: is each tier as hard as its name, and is the ladder like a
human's? (docs/tracks/H/scorecard.md, family 3; report: docs/tracks/H/difficulty.md.)

**The estimate: osu!mania's star rating, ported** (`star_rating`; licence and commit above).
Its inputs are each note's column, start and end in milliseconds at clock rate 1; the hit
window does not enter it. Two forms:
- **with lanes** (`sr`): the chart's own lanes as osu!mania columns, for per-part maps and human
  charts;
- **one lane** (`sr_1lane`): the chart's onsets (`m2m.closeness.onsets`: notes within 20 ms of
  the first are one, held until the latest end among them) in one column, each hold cut at the
  next onset (in one column a note cannot sit inside a hold). Our whole-song tiers have no
  lanes, so they are compared with human charts collapsed the same way.

`rosu-pp-py` 4.0.2 (MIT) checks the port (`scripts/track_h/difficulty_crosscheck.py`): equal to
1.8e-15 stars on all 1,820 human osu!mania maps given osu!'s note order. osu!'s rating depends
on the order of simultaneous notes (its legacy sort is unstable); `Notes` sorts a chord by lane,
which moves 2 of those maps by more than 0.01 stars (at most 0.024).

**Onset rate** (`onset_rate`): onsets per second over the chart's first to last onset padded
by 1 s on each side, as `m2m.closeness` measures `nps_human`.

**The groove radar** (StepMania 5.1, licence and commit above), five descriptive values:
- stream: notes per second / 7;
- voltage: the most notes in any window of 8 beats (ending on a row, inclusive) / 8, times the
  average beats per second, / 10;
- air: rows of two or more notes (jumps) per second;
- freeze: holds per second;
- chaos: rows off the 8th-note grid (an exact beat whose double is not whole) per second / 2.

A row is one start sample (stream, air, freeze) or one exact beat (voltage, chaos). The song's
seconds are the item's audio length (an excerpt: our charts and the human ones share it).
Adaptation: StepMania's average beats per second is the chart's last beat over the song's
seconds; an excerpt starts mid-song on a human chart's grid, so here it is the chart's own
beats over its own seconds, first note to last. Holds and rolls both count as freezes (the
human readers keep a roll's end like a hold's).

**Ladder keys** (our whole-song tiers together, with the song's human charts): the tiers rise
(`tier_order_ok`), the spread of expert over easy (`tier_spread`), and per tier our onset rate
over that of the human charts paired by name (`ladder_ratio_<tier>`; several human charts of
one tier: the median ratio). `sr_rank_corr` validates the estimate on the human charts alone:
Spearman, within a song and mode, between the rating and the human labels (SM meter, BMS
level; osu! and Clone Hero: the order of the difficulty names, `m2m.closeness.tier_by_name`).

**Bands** (`bands/difficulty.json`, aggregates only, written by
`scripts/track_h/difficulty_bands.py`): the 10th to 90th percentile of `sr`, `sr_1lane` and
`onset_rate` per source and tier, and of the human ladders' steps and spreads. The star rating
"becomes really high just because of one really dense part" (osu!mania's mapping guide), so it
is a band score, never a search objective.
"""

from __future__ import annotations

import bisect
import copy
import json
import math
from collections import Counter
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

import numpy as np

from m2m import closeness
from m2m.scorecard import core
from m2m.scorecard.core import TIERS, Notes, Song

VERSION = "0.1.0"
FAMILY = "difficulty"
OSU_COMMIT = "6de01889181489597befc0aa2e6b2477b8cfd571"
OSU_FRAMEWORK_COMMIT = "fe47c276c0e980b9e5eee2ac27bcf2a33ee281b3"
OSU_CALCULATOR_VERSION = 20241007  # ManiaDifficultyCalculator.Version at OSU_COMMIT
STEPMANIA_COMMIT = "7cbaff8ce2dcbede32dd3d6f3f2d8fafeafd674e"
BANDS_PATH = Path(__file__).parent / "bands" / "difficulty.json"

# ------------------------------------------------------------------------------------ #
# osu!mania star rating (port; see the licence above)
# ------------------------------------------------------------------------------------ #

DIFFICULTY_MULTIPLIER = 0.018  # ManiaDifficultyCalculator.difficulty_multiplier
INDIVIDUAL_DECAY_BASE = 0.125  # Strain.individual_decay_base
OVERALL_DECAY_BASE = 0.30  # Strain.overall_decay_base
RELEASE_THRESHOLD = 30.0  # OverallStrainEvaluator.release_threshold
SECTION_LENGTH = 400  # StrainSkill.SectionLength
DECAY_WEIGHT = 0.9  # StrainSkill.DecayWeight
QUICK_SORT_DEPTH_THRESHOLD = 32  # LegacySortHelper.quick_sort_depth_threshold


def _legacy_sort(items: list, key) -> list:
    """LegacySortHelper<T>.Sort: .NET 4.0's unstable depth-limited quicksort, which orders ties
    as osu! does. `key(a) - key(b)` is the comparer."""
    a = list(items)
    if a:
        _quick_sort(a, 0, len(a) - 1, lambda x, y: key(x) - key(y), QUICK_SORT_DEPTH_THRESHOLD)
    return a


def _swap_if_greater(keys: list, cmp, a: int, b: int) -> None:
    if a != b and cmp(keys[a], keys[b]) > 0:
        keys[a], keys[b] = keys[b], keys[a]


def _quick_sort(keys: list, left: int, right: int, cmp, depth_limit: int) -> None:
    while True:
        if depth_limit == 0:
            _heapsort(keys, left, right, cmp)
            return
        i, j = left, right
        middle = i + ((j - i) >> 1)
        _swap_if_greater(keys, cmp, i, middle)
        _swap_if_greater(keys, cmp, i, j)
        _swap_if_greater(keys, cmp, middle, j)
        x = keys[middle]
        while True:
            while cmp(keys[i], x) < 0:
                i += 1
            while cmp(x, keys[j]) < 0:
                j -= 1
            if i > j:
                break
            if i < j:
                keys[i], keys[j] = keys[j], keys[i]
            i += 1
            j -= 1
            if i > j:
                break
        depth_limit -= 1
        if j - left <= right - i:
            if left < j:
                _quick_sort(keys, left, j, cmp, depth_limit)
            left = i
        else:
            if i < right:
                _quick_sort(keys, i, right, cmp, depth_limit)
            right = j
        if left >= right:
            return


def _heapsort(keys: list, lo: int, hi: int, cmp) -> None:
    n = hi - lo + 1
    for i in range(n // 2, 0, -1):
        _down_heap(keys, i, n, lo, cmp)
    for i in range(n, 1, -1):
        keys[lo], keys[lo + i - 1] = keys[lo + i - 1], keys[lo]
        _down_heap(keys, 1, i - 1, lo, cmp)


def _down_heap(keys: list, i: int, n: int, lo: int, cmp) -> None:
    d = keys[lo + i - 1]
    while i <= n // 2:
        child = 2 * i
        if child < n and cmp(keys[lo + child - 1], keys[lo + child]) < 0:
            child += 1
        if not cmp(d, keys[lo + child - 1]) < 0:
            break
        keys[lo + i - 1] = keys[lo + child - 1]
        i = child
    keys[lo + i - 1] = d


def _bigger(a: float, b: float) -> bool:
    """Precision.DefinitelyBigger(a, b, 1)."""
    return a - 1 > b


def star_rating(start_ms, end_ms, column, n_columns: int, clock_rate: float = 1.0) -> float:
    """osu!mania's star rating of one chart: notes in input order (ties keep it into osu!'s
    legacy sort), start and end in ms (a tap's end is its start), 0-based columns."""
    objs = list(zip((float(s) for s in start_ms), (float(e) for e in end_ms), column, strict=True))
    if len(objs) < 2:
        return 0.0
    # ManiaDifficultyCalculator.CreateDifficultyHitObjects: sort by rounded start time.
    objs = _legacy_sort(objs, lambda o: int(round(o[0])))
    n_columns = max(int(n_columns), 1 + max(int(o[2]) for o in objs))
    previous: list[tuple[float, float] | None] = [None] * n_columns  # PreviousHitObjects
    prev_start_in_column: list[float | None] = [None] * n_columns  # PrevInColumn(0)
    individual = [0.0] * n_columns
    highest = 0.0
    overall = 1.0
    current_strain = 0.0  # StrainDecaySkill.CurrentStrain
    peaks: list[float] = []
    section_peak = 0.0
    section_end = 0.0
    prev_start = 0.0  # current.Previous(0).StartTime
    for k in range(1, len(objs)):
        raw_start, raw_end, col = objs[k]
        col = int(col)
        start = raw_start / clock_rate
        end = raw_end / clock_rate
        delta = (raw_start - objs[k - 1][0]) / clock_rate
        p_col = prev_start_in_column[col]
        column_strain_time = start - p_col if p_col is not None else start
        # StrainSkill.ProcessInternal
        if k == 1:
            section_end = math.ceil(start / SECTION_LENGTH) * SECTION_LENGTH
        while start > section_end:
            peaks.append(section_peak)
            dt = section_end - prev_start  # Strain.CalculateInitialStrain
            section_peak = highest * INDIVIDUAL_DECAY_BASE ** (dt / 1000) + overall * (
                OVERALL_DECAY_BASE ** (dt / 1000)
            )
            section_end += SECTION_LENGTH
        # IndividualStrainEvaluator and OverallStrainEvaluator
        ind_factor = 1.0
        for p in previous:
            if p is not None and _bigger(p[1], end) and _bigger(start, p[0]):
                ind_factor = 1.25
                break
        overlapping = False
        closest_end = abs(end - start)
        hold_factor = 1.0
        for p in previous:
            if p is None:
                continue
            overlapping |= _bigger(p[1], start) and _bigger(end, p[1]) and _bigger(start, p[0])
            if _bigger(p[1], end) and _bigger(start, p[0]):
                hold_factor = 1.25
            closest_end = min(closest_end, abs(end - p[1]))
        hold_addition = (
            1.0 / (1.0 + math.exp(0.27 * (RELEASE_THRESHOLD - closest_end))) if overlapping else 0.0
        )
        # StrainDecaySkill.StrainValueAt with Strain.StrainValueOf (StrainDecayBase 1, multiplier 1)
        current_strain *= 1.0 ** (delta / 1000)
        individual[col] = individual[col] * INDIVIDUAL_DECAY_BASE ** (column_strain_time / 1000)
        individual[col] += 2.0 * ind_factor
        highest = max(highest, individual[col]) if delta <= 1 else individual[col]
        overall = overall * OVERALL_DECAY_BASE ** (delta / 1000)
        overall += (1 + hold_addition) * hold_factor
        current_strain += (highest + overall - current_strain) * 1
        section_peak = max(current_strain, section_peak)
        previous[col] = (start, end)
        prev_start_in_column[col] = start
        prev_start = start
    peaks.append(section_peak)
    difficulty, weight = 0.0, 1.0
    for p in sorted((p for p in peaks if p > 0), reverse=True):
        difficulty += p * weight
        weight *= DECAY_WEIGHT
    return difficulty * DIFFICULTY_MULTIPLIER


def _ms(samples: np.ndarray, sample_rate: int) -> np.ndarray:
    return np.asarray(samples, dtype=np.float64) * 1000.0 / sample_rate


def lanes_of(notes: Notes) -> int:
    top = int(notes.lane.max()) + 1 if len(notes) else 0
    return max(int(notes.n_lanes or 0), top, 1)


def sr_lanes(notes: Notes) -> float | None:
    """The star rating with the chart's own lanes as columns; None for a chart without lanes."""
    if not len(notes) or not np.all(notes.lane >= 0):
        return None
    start = _ms(notes.start, notes.sample_rate)
    end = np.where(notes.end > notes.start, _ms(notes.end, notes.sample_rate), start)
    return star_rating(start, end, notes.lane.tolist(), lanes_of(notes))


def one_lane(notes: Notes) -> tuple[np.ndarray, np.ndarray]:
    """The chart in one column: (onset samples, end samples or the start for a tap), each hold
    cut at the next onset."""
    s, e, _ = closeness.onsets(notes.start, notes.end, notes.sample_rate)
    if not len(s):
        return s, e
    nxt = np.append(s[1:], np.iinfo(np.int64).max)
    return s, np.where(e > s, np.minimum(e, nxt), s)


def sr_one_lane(notes: Notes) -> float | None:
    if not len(notes):
        return None
    s, e = one_lane(notes)
    return star_rating(_ms(s, notes.sample_rate), _ms(e, notes.sample_rate), [0] * len(s), 1)


def onset_rate(notes: Notes, span: tuple[int, int] | None = None) -> float | None:
    """Onsets per second over `span` (default: the chart's first to last onset, ±1 s)."""
    s, _, _ = closeness.onsets(notes.start, notes.end, notes.sample_rate)
    if not len(s):
        return None
    if span is None:
        span = (int(s[0]) - notes.sample_rate, int(s[-1]) + notes.sample_rate)
    n = int(np.count_nonzero((s >= span[0]) & (s <= span[1])))
    return n / max(1e-9, (span[1] - span[0]) / notes.sample_rate)


# ------------------------------------------------------------------------------------ #
# Groove radar (StepMania 5.1; see the licence above)
# ------------------------------------------------------------------------------------ #

VOLTAGE_WINDOW_BEATS = 8


def _song_seconds(notes: Notes, song: Song | None) -> float | None:
    if song is not None and song.num_samples:
        return song.num_samples / song.sample_rate
    if len(notes) < 2:
        return None
    return float(notes.start[-1] - notes.start[0]) / notes.sample_rate


def radar_time(notes: Notes, song: Song | None) -> dict:
    """Stream, air and freeze: rows are start samples."""
    secs = _song_seconds(notes, song)
    if not len(notes) or not secs:
        return {"radar_stream": None, "radar_air": None, "radar_freeze": None}
    _, per_row = np.unique(notes.start, return_counts=True)
    return {
        "radar_stream": len(notes) / secs / 7.0,
        "radar_air": int(np.count_nonzero(per_row >= 2)) / secs,
        "radar_freeze": int(np.count_nonzero(notes.holds)) / secs,
    }


def radar_beats(notes: Notes, song: Song | None) -> dict:
    """Voltage and chaos: rows are exact beats."""
    out = {"radar_voltage": None, "radar_chaos": None}
    secs = _song_seconds(notes, song)
    if not len(notes) or not secs or notes.beat is None or any(b is None for b in notes.beat):
        return out
    beats = sorted(notes.beat)
    rows = sorted(set(beats))
    out["radar_chaos"] = sum(1 for b in rows if (2 * b).denominator != 1) / secs * 0.5
    # The densest window of 8 beats ending on a row, inclusive of both ends.
    most = 0
    for r in rows:
        hi = bisect.bisect_right(beats, r)
        lo = bisect.bisect_left(beats, r - VOLTAGE_WINDOW_BEATS)
        most = max(most, hi - lo)
    order = np.argsort(notes.start, kind="stable")
    first, last = int(order[0]), int(order[-1])
    dt = float(notes.start[last] - notes.start[first]) / notes.sample_rate
    db = float(notes.beat[last] - notes.beat[first])
    if dt > 0 and db > 0:
        out["radar_voltage"] = most / VOLTAGE_WINDOW_BEATS * (db / dt) / 10.0
    return out


def offgrid(n: Notes, share: float = 0.5, seed: int = 0) -> Notes:
    """Corruption for chaos (proposed for m2m.scorecard.corrupt): a `share` of the notes a
    third of a beat later, in beat and in samples (the chart's mean samples per beat), so notes
    on the 8th grid leave it. For tests only."""
    from m2m.scorecard import corrupt

    if len(n) < 2 or n.beat is None or any(b is None for b in n.beat):
        return n
    order = np.argsort(n.start, kind="stable")
    span_b = float(n.beat[order[-1]] - n.beat[order[0]])
    if span_b <= 0:
        return n
    d = int(round((n.start[order[-1]] - n.start[order[0]]) / span_b / 3))
    rng = np.random.default_rng(seed)
    pick = np.zeros(len(n), dtype=bool)
    pick[rng.permutation(len(n))[: int(round(len(n) * share))]] = True
    out = copy.copy(n)
    out.start = np.where(pick, n.start + d, n.start)
    out.end = np.where(pick & (n.end >= 0), n.end + d, n.end)
    out.beat = [b + Fraction(1, 3) if p else b for b, p in zip(n.beat, pick, strict=True)]
    out.end_beat = None
    return corrupt._sorted(out)


# ------------------------------------------------------------------------------------ #
# Human labels, sources and bands
# ------------------------------------------------------------------------------------ #


def source_of(notes: Notes) -> str | None:
    m = notes.mode or ""
    if m.startswith("dance-"):
        return "sm"
    if m.startswith(("bms-", "pms-")):
        return "bms"
    if m.startswith("mania-"):
        return "osu"
    if m.startswith("ch-"):
        return "ch"
    return None


def human_label(notes: Notes) -> float | None:
    """The human's own difficulty label: SM meter and BMS level as written; osu! and Clone Hero
    by the order of the difficulty's name (easy 0 .. expert 3)."""
    src = source_of(notes)
    if src in ("sm", "bms"):
        return None if notes.level is None else float(notes.level)
    tier = notes.tier or closeness.tier_by_name(notes.difficulty or "")
    return float(TIERS.index(tier)) if tier in TIERS else None


def spearman(x: list[float], y: list[float]) -> float | None:
    """Spearman's rho with average ranks; None when either side has no spread."""
    from scipy.stats import rankdata

    if len(x) < 2 or len(set(x)) < 2 or len(set(y)) < 2:
        return None
    rx, ry = rankdata(x), rankdata(y)
    return float(np.corrcoef(rx, ry)[0, 1])


def tier_rates(charts: list[Notes]) -> dict[str, float]:
    """A ladder's onset rate per tier: the median over its charts of that tier."""
    by: dict[str, list[float]] = {}
    for c in charts:
        t = c.tier or closeness.tier_by_name(c.difficulty or "")
        r = onset_rate(c)
        if t in TIERS and r:
            by.setdefault(t, []).append(r)
    return {t: float(np.median(by[t])) for t in TIERS if t in by}


def ladder_steps(rates: dict[str, float]) -> list[float]:
    """Log ratios of onset rates between adjacent tiers present, easy to expert."""
    present = [t for t in TIERS if t in rates and rates[t] > 0]
    return [math.log(rates[b] / rates[a]) for a, b in zip(present, present[1:], strict=False)]


@lru_cache(maxsize=1)
def bands() -> dict:
    """The stored human bands (bands/difficulty.json), or {} before they are written."""
    if not BANDS_PATH.exists():
        return {}
    return json.loads(BANDS_PATH.read_text())


def band_for(source: str, tier: str | None, key: str) -> tuple[float, float] | None:
    """(p10, p90) of `key` for a source ("sm", "bms", "ch.drums", "ch.guitar", "osu", or an osu!
    folder) and tier; tier None for the ladder keys."""
    src = bands().get("sources", {}).get(source)
    if not src:
        return None
    rec = (src.get("ladder") if tier is None else src.get("tiers", {}).get(tier)) or {}
    b = rec.get(key)
    return (b["p10"], b["p90"]) if b and b.get("p10") is not None else None


def _step_limit(humans: list[Notes]) -> float | None:
    srcs = Counter(source_of(h) for h in humans if source_of(h))
    src = srcs.most_common(1)[0][0] if srcs else "pooled"
    rec = bands().get("sources", {}).get(src) or bands().get("sources", {}).get("pooled") or {}
    step = (rec.get("ladder") or {}).get("step_log_rate") or {}
    return step.get("p90")


# ------------------------------------------------------------------------------------ #
# Metrics
# ------------------------------------------------------------------------------------ #


@core.metric(
    FAMILY,
    "chart",
    {
        "sr": (
            "band",
            "I",
            False,
            "osu!mania star rating (ported) with the chart's lanes as columns",
        )
    },
    needs=("lanes",),
    corruption="double,drop",
)
def star_rating_lanes(notes: Notes, song: Song) -> dict:
    return {"sr": sr_lanes(notes)}


@core.metric(
    FAMILY,
    "chart",
    {
        "sr_1lane": (
            "band",
            "I",
            False,
            "osu!mania star rating (ported) of the chart's onsets in one column, holds cut at "
            "the next onset",
        )
    },
    corruption="double,drop",
)
def star_rating_one_lane(notes: Notes, song: Song) -> dict:
    return {"sr_1lane": sr_one_lane(notes)}


@core.metric(
    FAMILY,
    "chart",
    {"onset_rate": ("band", "I", False, "onsets per second, first to last onset ±1 s")},
    corruption="double,drop",
)
def onset_rate_metric(notes: Notes, song: Song) -> dict:
    return {"onset_rate": onset_rate(notes)}


@core.metric(
    FAMILY,
    "chart",
    {
        "radar_stream": ("info", "I", False, "StepMania radar: notes per second / 7"),
        "radar_air": ("info", "I", False, "StepMania radar: rows of 2+ notes per second"),
        "radar_freeze": ("info", "I", False, "StepMania radar: holds per second"),
    },
    corruption="double,drop,drop_holds",
)
def groove_radar(notes: Notes, song: Song) -> dict:
    return radar_time(notes, song)


@core.metric(
    FAMILY,
    "chart",
    {
        "radar_voltage": (
            "info",
            "I",
            False,
            "StepMania radar: densest 8 beats, as notes per beat times beats per second, / 10",
        ),
        "radar_chaos": ("info", "I", False, "StepMania radar: rows off the 8th grid per s / 2"),
    },
    needs=("beats",),
    corruption="drop,offgrid",
)
def groove_radar_beats(notes: Notes, song: Song) -> dict:
    return radar_beats(notes, song)


@core.metric(
    FAMILY,
    "pair",
    {
        "sr_gap": (
            "zero",
            "H",
            False,
            "our one-lane star rating minus the human chart's, collapsed the same way",
        ),
        "sr_gap_lanes": (
            "zero",
            "H",
            False,
            "the same with lanes, where both charts have them",
        ),
    },
    corruption="double,drop,swap_tiers",
)
def star_rating_gap(ours: Notes, human: Notes, song: Song) -> dict:
    a, b = sr_one_lane(ours), sr_one_lane(human)
    la, lb = sr_lanes(ours), sr_lanes(human)
    return {
        "sr_gap": None if a is None or b is None else a - b,
        "sr_gap_lanes": None if la is None or lb is None else la - lb,
    }


@core.metric(
    FAMILY,
    "ladder",
    {
        "tier_order_ok": (
            "check",
            "I",
            False,
            "one-lane star rating and onset rate rise from easy to expert, no step in onset "
            "rate above the human ladders' 90th percentile",
        ),
        "tier_spread": ("band", "B", False, "log of expert's onset rate over easy's"),
        **{
            f"ladder_ratio_{t}": (
                "one",
                "H",
                False,
                f"our {t} onsets over the human {t} chart's, over its span ±1 s",
            )
            for t in TIERS
        },
        "ladder_log_err": ("down", "H", False, "mean |log ladder_ratio| over the tiers paired"),
    },
    corruption="swap_tiers,double,drop",
)
def tier_ladder(tiers: dict[str, Notes], humans: list[Notes], song: Song) -> dict:
    present = [t for t in TIERS if t in tiers and len(tiers[t])]
    rates = {t: onset_rate(tiers[t]) for t in present}
    srs = {t: sr_one_lane(tiers[t]) for t in present}
    out: dict = {}
    if len(present) >= 2:
        pairs = list(zip(present, present[1:], strict=False))
        ok = all(rates[b] > rates[a] and srs[b] > srs[a] for a, b in pairs)
        limit = _step_limit(humans)
        if ok and limit is not None:
            ok = max(ladder_steps(rates)) <= limit
        out["tier_order_ok"] = 1.0 if ok else 0.0
    else:
        out["tier_order_ok"] = None
    out["tier_spread"] = (
        math.log(rates["expert"] / rates["easy"])
        if rates.get("easy") and rates.get("expert")
        else None
    )
    logs = []
    for t in TIERS:
        key = f"ladder_ratio_{t}"
        hs = [h for h in humans if (h.tier or closeness.tier_by_name(h.difficulty or "")) == t]
        if t not in tiers or not hs:
            out[key] = None
            continue
        ratios = []
        for h in hs:
            hs_on, _, _ = closeness.onsets(h.start, h.end, h.sample_rate)
            span = (int(hs_on[0]) - h.sample_rate, int(hs_on[-1]) + h.sample_rate)
            ours = onset_rate(tiers[t], span) or 0.0
            theirs = onset_rate(h, span)
            if theirs:
                ratios.append(ours / theirs)
        out[key] = float(np.median(ratios)) if ratios else None
        if out[key]:
            logs.append(abs(math.log(out[key])))
    out["ladder_log_err"] = float(np.mean(logs)) if logs else None
    return out


def rank_corr(humans: list[Notes], rating) -> float | None:
    """Mean over a song's modes (Clone Hero: parts) of Spearman between `rating` and the human
    labels; modes with fewer than two distinct labels or ratings are left out."""
    groups: dict[str, list[Notes]] = {}
    for h in humans:
        groups.setdefault(h.mode or "", []).append(h)
    vals = []
    for charts in groups.values():
        xs, ys = [], []
        for c in charts:
            lab, r = human_label(c), rating(c)
            if lab is not None and r is not None:
                xs.append(r)
                ys.append(lab)
        rho = spearman(xs, ys)
        if rho is not None:
            vals.append(rho)
    return float(np.mean(vals)) if vals else None


@core.metric(
    FAMILY,
    "ladder",
    {
        "sr_rank_corr": (
            "up",
            "H",
            True,
            "Spearman within a song between the star rating (lanes) and the human labels",
        ),
        "sr_1lane_rank_corr": (
            "up",
            "H",
            False,
            "the same for the one-lane star rating",
        ),
    },
    corruption="swap_tiers",
)
def rating_validity(tiers: dict[str, Notes], humans: list[Notes], song: Song) -> dict:
    return {
        "sr_rank_corr": rank_corr(humans, sr_lanes),
        "sr_1lane_rank_corr": rank_corr(humans, sr_one_lane),
    }
