"""`split_v1`: one chart set per instrument (track SPLIT, docs/tracks/SPLIT.md).

Charts are written within m2m-chart/0.1 as m2m.split describes ("bass.hard", stats.instrument).
The selector only chooses among lattice events (invariant 2); every choice of positions is
heuristic_v1's (track C), run once per instrument on that instrument's events:

1. Instruments. An instrument's events are the lattice events of its stems (`stems_of`),
   the profile's split-only events included (StageInputs.split_events). It gets charts when
   at least one of its stems has energy (the separator's stems not flagged empty, when the
   run has stems) and its eligible events (heuristic_v1's eligibility: on grid, confidence
   and timing confidence floors) number at least `min_slots` distinct grid positions and
   `min_nps` per second over the song's eligible span (presence; split.json records every
   decision).
2. Density per instrument. Each tier's target is relative to the instrument's own activity:
   min(`cap` notes per second, `frac` times the instrument's eligible positions per second),
   with the tier's finest subdivision as in heuristic_v1. A sparse bass part keeps its shape
   on every tier instead of being filled to a whole-song target it cannot reach.
   `tier_targets` (instrument -> tier -> notes per second) replaces a relative target with an
   absolute one. When that lifts a tier above its relative target, each harder tier without
   its own keeps its relative spacing between the lifted one and the instrument's activity:
   lifted + (frac - lifted frac) / (1 - lifted frac) * (activity - lifted), if that is more
   than its relative target. A part no denser than the lifted tier leaves no room to spread:
   its harder tiers take their caps and play the whole part, as the default's harder tiers
   do (0.6.1; at the lifted target they were one chart with it). A tier's target is never
   below the easier tier's. By default the drums' easy tier takes the default profile's easy
   target (heuristic_v1's DEFAULT_TIERS, 1.5 per second; 0.6.0): the drums chart is the
   default's whole-song chart's material, its easy tier then mostly the default's easy
   positions, and the 808s the default holds in easy are held there too (rule 5). A busy
   part (from 6 positions per second) keeps its relative ladder; a sparse one (user song 1's
   drums, 3.1) gets the default's easy and its harder tiers spread above it.
3. Positions per tier: heuristic_v1 with those targets on the instrument's events alone
   (phrases, intensity pacing, repeats, strict subset tiers; one stem, so no layer switching).
4. Notes per chosen position. Without lanes: heuristic_v1's note (one per position, the other
   events in `merged_events`). With lanes (`lanes: true`), a position may become a chord:
   - drums: one note per kit lane (m2m.split.DRUM_LANES), at most `drum_max_hits[tier]`,
     kick and snare first;
   - pitched: at most `max_chord[tier]` notes, the representative first, then the highest and
     the lowest pitch; lanes from the pitch's rank among the distinct pitches the tier plays
     in its `lane_window_bars`-bar window, `lanes_per_tier[tier]` lanes, so the same pitch
     keeps its lane and the contour keeps its direction within a window (Rock Band authoring:
     frets follow the relative contour, re-mapped per section). Notes landing on one lane
     merge.
   Events of the position left out are listed in a kept note's `merged_events`. Easier tiers
   pick from the same ordered list, so chord tones stay subsets of the tier above.
5. Holds (0.3.0): heuristic_v1's hold planner (track C, docs/tracks/C.md "Long notes"), run
   per instrument with the default profile's settings (`heuristic`, DEFAULT_HOLDS: `replace`,
   minimum 1.5 / 1.5 / 1 / 1 beats from easy to expert, taps replaced in easy only, kicks may
   hold, and in easy an 808 holds through the kicks inside it, `hold_absorb`). It chooses which positions hold and until when: a hold ends at its event's measured
   end (`end_beat`), and no other note of the tier starts inside it. A kick holds when the
   lattice gave it a length (track E's `sustain`: the 808 it starts in the bass stem), so the
   drums chart holds the 808s where the default's whole-song chart does (in easy, on the
   default's easy target, rule 2), and the bass chart holds the bass stem's own long notes.
   With lanes, the hold goes to the held event's lane;
   chord tones and other pads at its position stay taps, and a held drum lane is kept before
   `drum_priority` (easy: snare and cymbal before the kick) picks the others.
   `instrument_holds` (instrument -> heuristic_v1 settings over `heuristic`) changes how taps
   sit inside an instrument's holds, e.g. for drums `hold_overlap: lanes` with `hold_absorb`:
   a kick inside a kick's 808 goes (the hold's own lane), the snare and hi-hats stay on
   theirs. By default (0.7.0, DEFAULT_INSTRUMENT_HOLDS) the drums chart does that from normal
   up and absorbs in easy too; every other instrument is as `heuristic`. (0.2.x used
   Rock Band Network holds on pitched notes only: longer than a dotted 8th above 100 BPM and a
   gap before the next position.)
6. Time basis. Split charts are judged on `time_basis` (default grid, as heuristic_v1).
   With `off_grid: true` an event off the grid is eligible too (its `beat` is still the
   nearest grid position; heuristic_v1 alone takes on-grid events only); meant for
   `time_basis: measured`, where a note is judged at its measured sample, so an instrument
   that sits behind the beat (a renderer's latency, a laid-back bass) keeps its own time.
   `off_grid` may also list instruments: only their events are eligible off the grid (an
   event's instrument is the one whose stems hold it), e.g. every pitched part but the drums.
   `late_window` (0.9.1; track B, docs/tracks/B.md section 8) lists instruments that may sit
   behind the beat by a measured amount: per song, the instrument's lag is the median
   `residual_samples` of its events that pass the confidence floors (at least
   `late_window_min_events` of them). When the lag is positive, an event of that instrument
   late by up to the lag plus `late_window_tau_ms` (the lattice's tau) is eligible too. Only
   late events are added, and only when the instrument as a whole is late: on a song whose
   part sits on the beat (Tier A) the charts are those without it. No time moves.
7. Optional charts: `mix_charts` adds the whole-song charts (plain tier ids): heuristic_v1
   with `heuristic` (the default profile's selector settings) on the lattice's `events`
   alone, never on split-only events (m2m.lattice, step 4). On the default's lattice they
   are the default profile's charts, byte for byte, `selector` heuristic_v1 included (the
   pipeline records it through `inner_backends`). Two settings widen their pool (0.13.0;
   track H: the whole-song expert tier at 0.49 to 0.71 of the human charts' onsets while
   taking nearly every eligible position), both off by default:
   - `mix_pool`: `lattice` (the default, as above) or `parts`: each charted part's split-only
     events join the whole-song candidates as that part would take them (over its own floors,
     `instrument_holds` included, outside its onset gap) and only where the lattice put them
     on the grid (`on_grid`, their own flag: `off_grid` and `late_window` admit a part's
     events, never the whole song's). They join as taps (their `end_beat` set aside: the
     whole-song charts hold kicks only), and the whole-song charts stay on the grid time
     basis, so a part's measured time (Basic Pitch's late onsets) is never a whole-song
     note's time: the note sounds at its grid position, within tau of the event.
     `mix_pool_divisors` limits the grid levels a part's event may join at (its beat's
     denominator in the list; None: any): beats and 8ths ([1, 2]) by default. On the grid is a
     loose test for a part's onset: with tau 12 ms and steps down to 36 ms, a stray or late
     Basic Pitch onset is often within tau of a 1/8 or 1/12 position. On B's rock and the
     Slakh test split (docs/tracks/C.md, "Version 8") the parts' notes on beats and 8ths
     kept the whole-song expert tier's precision at every tolerance; on 16ths 77 and 88 % of
     the added notes were true onsets at 10 ms, between 16ths 20 to 32 %.
     Per part (0.13.2): a dict instrument -> levels (a list, None for any, an empty list
     leaving the part out of the pool), `default` for the parts it does not name ([1, 2] if
     it has no `default`). On track H's BMS train songs the added notes with no keysound
     within 50 ms were 8ths, nearly all (139 of 146; beats 7 of 1535): bass and vocal 8ths in
     a few songs where that part's onsets between beats were spurious (docs/tracks/C.md,
     "Version 11").
     Four more settings (0.14.0; docs/tracks/C.md, "Version 13"), off by default:
     `mix_pool_offbeat_max`, instrument -> a share: in a song where that part's candidates
     between beats (finer than its beat level, within its `mix_pool_divisors`) number more
     than that share of the song's beats, the part joins on beats alone. A part that plays
     most 8ths is a pulse the drums already carry; one that plays few is syncopating. On the
     BMS train songs every chosen 8th of a bass under 0.1 per beat was within 50 ms of a
     keysound; above it, 9 to 20 % per band were not (docs/tracks/C.md, "Version 13").
     `mix_pool_offbeat_tiers`: the whole-song tiers that take a kept part's onsets between
     beats; the others (heuristic_v1's `part_offbeat: false`) set those events aside: a
     position they alone offer is not taken, and one they share is ranked by its other events.
     `mix_pool_tier_confidence`, tier -> a confidence: the whole-song tier takes a position
     only the parts offer (no lattice event there) only when a part's event there is at least
     that confident (heuristic_v1's `part_min_confidence`, on events this rule marks
     `from_part`).
     `mix_pool_gap_grid`: a close group of rule 13 whose kept onset is off the grid (a part in
     `off_grid` charts it at its measured time) cannot join the whole-song pool, which takes
     on-grid events only; with this setting it joins through its most confident on-grid
     member, so the group's onset is not lost to the whole song (C30: a guitar 8th of clip 5).
     `mix_pool_fill` (0.15.0), tier -> {gap_s, divisors, min_confidence, max_residual_ms,
     lattice, parts, slot_residual_ms}: after the holds, the whole-song tier takes the tier
     above's positions in each stretch without a note longer than `gap_s` seconds, longest
     stretch first, the best-ranked in the stretch's middle half (0.15.1), until none is left
     or none has a position (heuristic_v1's `part_fill`). A position only the parts offer
     qualifies at the grid levels `divisors` ([1]: beats) with `min_confidence`, measured
     within `max_residual_ms` of its grid time, below the tier's floor; with `lattice: false`
     the fill takes only those, and with `parts: false` (0.15.2) none of them: lattice
     positions only, each with an event measured within `slot_residual_ms` of its grid time
     when that is set (track C's C33: on BMS the parts-only positions were where pool A's
     stray notes were). The floors kept stray part onsets out of easy and normal but left
     their parts-only passages empty (track H's H14: the musicality headline fell); the fill
     takes back their beats there. Only positions of the tier above join, after its holds:
     the tiers stay subsets, no other tier changes, and no time moves (docs/tracks/C.md,
     "Version 15" and "Version 16").
   - `mix_heuristic`: heuristic_v1 settings over `heuristic` for the whole-song charts only
     (a lower `min_confidence`, say); the parts' charts keep `heuristic`'s.
   `lead_chart` adds a LEAD chart set: per `lead_window_bars` window the pitched instrument
   (of `lead_instruments`) with the most salient eligible events (sum of strength times
   confidence), kept unless another beats it by `lead_switch_margin`; heuristic_v1 then
   chooses among those events only.
8. Ladder (0.8.0, `ladder`; track C, docs/tracks/C.md "Version 3"): m2m.ladder's targets over
   each part's activity replace rule 2's (`tier_targets` still override a tier): easy about 1
   note per second, expert every eligible position, normal and hard in equal ratios between,
   for every instrument, drum piece and derived whole-song chart alike.
9. Piece charts (`piece_charts`): one chart per drum-kit piece, heuristic_v1 on that piece's
   hits (the drums' holds; targets from the piece's own activity; a piece with fewer than
   `piece_min_slots` eligible positions gets none), and the drums chart per tier made from the
   piece charts of that tier (m2m.backends.derive with kit lanes): positions paced as
   heuristic_v1 at the drums' targets, at each one its piece notes on their lanes
   (`drum_max_hits`, a held lane first, then `drum_priority`), holds as in the piece chart.
   The piece charts are charts of the file (`drums.<piece>.<tier>`, `instrument` drums,
   `piece`; spec/FORMAT.md), after the drums charts; a piece with no note in any tier is left
   out. Each drums-chart note names its piece note (`from`); the beatmap export makes the
   drum-piece maps from the piece charts.
10. Derived whole-song charts (`mix_rule`): in place of rule 7's, the whole-song charts per tier
   from the instrument charts of that tier (lead excluded) by a rule of derive.RULES: one
   lane, every note an instrument chart's note (`from` names it), a long note stopping at the
   next note; their time basis is the instruments'. Tiers: the ladder over the positions the instrument charts
   play, or `heuristic`'s tiers without it.
11. Crash and ride (0.10.0, `ride_lane`; track E's crash/ride per cymbal hit, E20, read by
   m2m.split.cymbal_kind): the ride plays on the hi-hat's lane and a crash on the cymbal's, so
   a crash holds to the next crash while the ride taps go on under it (the human, Dream On:
   "Long notes, ride stays"; on a keyboard a tap cannot sit on a lane being held). A ride
   never holds, and a crash's hold does not absorb it (heuristic_v1's `ride_lane`). A hi-hat
   and a ride at one position are one note on that lane (`drum_priority` picks it, the other
   is in its merged_events). With `piece_charts` the ride has its own piece chart,
   `drums.ride.<tier>`; `drums.cymbal.<tier>` is the crash. A cymbal hit E20 has not named
   stays on the cymbal lane, as without it.
12. Keys (0.11.0, `keys`; m2m.keys): the whole-song charts on `count` (4) keys, as an
   osu!mania 4K or StepMania chart is played (the human, docs/DECISIONS.md: "the whole-song chart
   gets 4 keys"). Lanes only: no note moves, no event is added or dropped. A position with sounds
   of several voices may become a chord of up to `max_keys` (2 in easy and normal) keys, its
   extra keys following the position's own event. A rule picks the lanes: `contour`,
   `piece_melody` or `pattern`. Scheme `keys`; off (None) by default.
13. Onset gap (0.12.0, `onset_gap_ms`: instrument -> ms; empty by default): two onsets of one
   part no further apart than the gap are one onset. The part's eligible events are taken in
   `onset_gap_keep` order (0.12.1): `first`, by time; `confidence`, the most confident first
   (Basic Pitch's note confidence, then strength); or `grid`, the nearest its grid position
   first (the smallest residual, then confidence). Per part (0.13.2): a dict instrument ->
   order, a part it does not name taking `first`; a string is every part's. Each is timed at its judged time (its
   sample on `measured`, its beat's on `grid`). An event 1 ms to `gap` (inclusive) from an
   event that stays leaves the candidates before the tiers are chosen; one within 1 ms of
   those it meets is a chord tone and stays. So no two onsets that stay are 1 ms to `gap`
   apart. A left-out event on the grid position of the nearest onset that stays is named in
   that onset's note's `merged_events` (after lanes and chords, so it never becomes a chord
   tone of its own); one on another position is dropped. The tier targets come from the
   part's activity before the gap, as without it; every tier chooses from the same
   candidates, so the tiers still nest. No time moves. A Basic Pitch onset detected twice 14
   to 33 ms apart, or a chord tone with its own onset a few ms late, is a flam a player
   cannot play (track H's `flam_rate`: a note 1 to 35 ms after a note on another lane). Not
   meant for drums: a kit chord's later piece would leave the piece charts too.
   `onset_gap_same_position` (0.12.2): `merge` (the default, as above) or `keep`. With
   `keep`, an event on the grid position of an onset that stays near it is a chord tone and
   stays too: only an event at another position leaves (a part's notes at one grid position
   are one chord, and `flam_rate` counts only notes at different positions; DECISIONS,
   2026-12-12). So no two onsets that stay at different positions are 1 ms to `gap` apart.
   Per part (0.13.1): a dict instrument -> `merge` or `keep`, a part it does not name merging;
   a string is every part's (piano's chord tones are notes of one chord, a guitar or vocal
   onset 1 to 35 ms after another on its position is the same note detected twice).
A chord tone that a harder tier merged into another note on its lane (pitch-rank lanes put two
pitches on one lane when its window holds more pitches) is merged in the easier tiers too, so
the tiers nest by event (0.8.0).
"""

from __future__ import annotations

import bisect
import copy
import statistics
from collections import defaultdict
from dataclasses import replace
from fractions import Fraction
from pathlib import Path

from m2m import keys, ladder, split
from m2m.backends import derive, select_heuristic
from m2m.backends.derive import Deriver, Source
from m2m.backends.select_heuristic import DEFAULT_TIERS, HeuristicSelector
from m2m.jsonio import write_json
from m2m.ladder import ladder_targets
from m2m.stages import BackendInfo, SelectorBackend, StageInputs, register
from m2m.timebase import BarGrid, TempoMap, beat_to_fraction

# frac: share of the instrument's own eligible positions per second; cap: notes per second.
SPLIT_TIERS = [
    {"tier": "easy", "level": 2, "frac": 0.25, "cap": 1.5, "max_divisor": 2},
    {"tier": "normal", "level": 4, "frac": 0.45, "cap": 3.0, "max_divisor": 2},
    {"tier": "hard", "level": 7, "frac": 0.7, "cap": 5.0, "max_divisor": 4},
    {"tier": "expert", "level": 9, "frac": 1.0, "cap": 8.0, "max_divisor": None},
]
DRUM_PRIORITY = ("kick", "snare", "cymbal", "ride", "hihat", "tom")  # ride: with `ride_lane`
# The default profile's easy target (heuristic_v1's tiers): the drums' easy tier (rule 2).
DEFAULT_EASY_NPS = next(t["nps"] for t in DEFAULT_TIERS if t["tier"] == "easy")
# The default profile's hold settings (profiles/holds_kick808_absorb.yaml), for the inner
# heuristic_v1 runs. `heuristic` replaces them as a whole: repeat them when setting it.
DEFAULT_HOLDS = {
    "hold_mode": "replace",
    "hold_min_beats": {"easy": 1.5, "normal": 1.5, "hard": 1, "expert": 1},
    "hold_replace_tiers": ["easy"],
    "hold_drum_classes": ["kick"],
    "hold_absorb": {"easy": True},  # 0.7.0: easy's 808s hold through the kicks inside them
}
# 0.7.0 (track C, "Taps inside a long note"): the drums chart's 808s continue through the kicks
# inside them in every tier, and from normal up the other pieces stay inside on their lanes.
DEFAULT_INSTRUMENT_HOLDS = {
    "drums": {
        "hold_overlap": {"easy": "none", "normal": "lanes", "hard": "lanes", "expert": "lanes"},
        "hold_absorb": {"easy": True, "normal": True, "hard": True, "expert": True},
    }
}


@register
class SplitSelector(SelectorBackend):
    key = "split_v1"
    info = BackendInfo(
        name="split selector v1 (heuristic_v1 per instrument)",
        # 0.7.0: holds continue through the kicks inside them (the human: "it should
        #        continue"): `hold_absorb` in easy (whole-song and every part), and the drums
        #        chart holds its 808s on the kick lane from normal up (DEFAULT_INSTRUMENT_HOLDS);
        # 0.6.1: a part no denser than a lifted tier: its harder tiers at their caps;
        # 0.6.0: drums' easy tier at the default's easy target, harder tiers spread above
        #        it (`tier_targets`), so it holds the default's easy 808s;
        # 0.5.0: whole-song charts are heuristic_v1's own on the lattice's events alone (no
        #        split-only events, grid time basis, selector heuristic_v1); an instrument
        #        whose stems are all flagged empty gets no charts;
        # 0.4.0: `instrument` and `lanes` fields (the contract's split charts);
        # 0.3.0: holds from heuristic_v1's planner (the default's settings), kicks included;
        # 0.2.1: `off_grid` may list instruments (same charts otherwise)
        # 0.8.0: `ladder` (tier targets from each part's activity), `piece_charts` (the drums
        #        chart made from drum-piece charts), `mix_rule` (the whole-song charts made from
        #        the instrument charts; m2m.backends.derive); the same charts without them;
        # 0.9.0: with `piece_charts`, the piece charts are charts of the file (`piece`), not
        #        `stats.pieces`; derived notes name their source (`from`), as the contract
        #        allows since 2e37ac3; `mix_rule: pulse_lead` (version 4); the same notes
        #        otherwise, and the default's charts;
        # 0.9.1: `late_window` (track B: late events of a part that sits behind the beat,
        #        up to its own measured lag plus tau); the same charts without it;
        # 0.10.0: `ride_lane` (rule 11: the ride on the hi-hat's lane, its own piece chart;
        #        track E's crash/ride, E20); two hits on one kit lane merge into that lane's
        #        note; the same charts without it (no two hits shared a lane before);
        # 0.10.1: with `ride_lane`, easy ranks the ride where the cymbal was and absorbs by
        #        class (heuristic_v1 1.4.2): easy changes only lanes;
        # 0.10.2: `ladder.curve` (m2m.ladder: denser or sparser middle tiers, for track H's
        #        search); the same charts without it;
        # 0.11.0: `keys` (rule 12: the whole-song charts on 4 keys); the same charts without it;
        # 0.11.1: `keys`: a chord never takes more keys than its lane-gap window has lanes for;
        #        the lane search merges only states every later cost sees alike
        # 0.11.2: `keys` contour and piece_melody: a height aims at its share of the window's
        #        keys (even hands); piece_melody keeps the piece lanes in every window
        # 0.12.0: `onset_gap_ms` (rule 13: two onsets of one part closer than the gap are
        #        one); without it the charts are 0.11.2's
        # 0.12.1: `onset_gap_keep` (the most confident onset of a close group, or the one
        #        nearest the grid, may stay instead of the first);
        #        every onset that stays, chord tones included, holds the gap
        # 0.12.2: `onset_gap_same_position: keep` (an onset on a kept onset's grid position
        #        is a chord tone and stays); without it the charts are 0.12.1's
        # 0.12.3: `keys.voices: position` (a whole-song position's chord may take the sounds
        #        its tier's part charts play there); without it the charts are 0.12.2's
        # 0.13.0: rule 7's `mix_pool` (the parts' on-grid events as whole-song taps) and
        #        `mix_heuristic`; without them the charts are 0.12.3's
        # 0.13.1: `onset_gap_same_position` per part (a dict); a string gives 0.13.0's charts
        # 0.13.2: `onset_gap_keep` and `mix_pool_divisors` per part (dicts); a string and a
        #        list give 0.13.1's charts
        # 0.14.0: `mix_pool_offbeat_max` (a part's onsets between beats only where it plays
        #        few) and `mix_pool_tier_confidence` (a confidence for the positions only the
        #        parts offer, per whole-song tier); without them the charts are 0.13.2's
        # 0.15.0: `mix_pool_fill` (a whole-song tier fills its long stretches from the tier
        #        above, heuristic_v1's `part_fill`); without it the charts are 0.14.0's
        # 0.15.1: `mix_pool_fill` takes a stretch's best-ranked position in its middle half
        #        (heuristic_v1 1.6.1); without it the charts are 0.14.0's
        # 0.15.2: `mix_pool_fill`'s `parts` and `slot_residual_ms` (heuristic_v1 1.7.0): the
        #        fill may take lattice positions only, each measured near its grid time;
        #        without them the charts are 0.15.1's
        version="0.15.2",
        role="note selection: one chart set per instrument, relative density, lanes",
        license="MIT",
        license_class="permissive",
    )
    defaults = {
        "instruments": list(split.INSTRUMENTS),
        "stems_of": {},  # instrument -> stems; default: the stem of the same name
        "tiers": SPLIT_TIERS,
        "min_slots": 16,
        "min_nps": 0.2,
        "lanes": True,
        "lanes_per_tier": {"easy": 3, "normal": 4, "hard": 5, "expert": 5},
        "max_chord": {"easy": 1, "normal": 2, "hard": 2, "expert": 3},
        "drum_max_hits": {"easy": 1, "normal": 2, "hard": 3, "expert": 3},
        "drum_priority": {
            "easy": ["snare", "cymbal", "ride", "kick", "hihat", "tom"],
            "default": list(DRUM_PRIORITY),
        },
        "lane_window_bars": 4,
        "time_basis": "grid",
        "off_grid": False,
        # rule 6 (0.9.1): instruments eligible up to their own measured lag (plus tau) late
        "late_window": [],
        # rule 13 (0.12.0): instrument -> ms; an onset closer than that to the last kept one
        # leaves the part's candidates (empty: none)
        "onset_gap_ms": {},
        # rule 13 (0.12.1): which onset of a close group stays: the first, the most confident
        # (Basic Pitch's note confidence, then strength) or the nearest its grid position
        "onset_gap_keep": "first",  # (0.13.2) or a dict instrument -> order, `first` unnamed
        # rule 13 (0.12.2): an onset on the grid position of a kept one near it: `merge` (it
        # leaves and is named in that note) or `keep` (a chord tone; it stays); every part's,
        # or (0.13.1) a dict instrument -> rule, a part not named merging
        "onset_gap_same_position": "merge",
        "late_window_tau_ms": 12.0,  # the lattice's tau
        "late_window_min_events": 16,  # fewer candidates: no lag measured, no window
        "mix_charts": True,
        # rule 7 (0.13.0): the whole-song pool, `lattice` (the lattice's events) or `parts` (and
        # the charted parts' split-only events on the grid, as taps)
        "mix_pool": "lattice",
        # rule 7 (0.13.0), `parts`: the grid denominators a part's event may join at (its beat's
        # denominator in the list; None: any position on the grid): beats and 8ths
        # (0.13.2) or a dict instrument -> levels, `default` for the rest; [] leaves a part out
        "mix_pool_divisors": [1, 2],
        # rule 7 (0.14.0), `parts`: instrument -> share of the song's beats; a part with more
        # candidates between beats than that joins on beats alone ({}: no limit)
        "mix_pool_offbeat_max": {},
        # rule 7 (0.14.0), `parts`: whole-song tier -> confidence a position only the parts
        # offer needs ({}: none)
        "mix_pool_tier_confidence": {},
        # rule 7 (0.14.0), `parts`: a rule-13 group kept off the grid joins through its most
        # confident on-grid member
        "mix_pool_gap_grid": False,
        # rule 7 (0.14.0), `parts`: the whole-song tiers that may take a sparse part's onsets
        # between beats (`mix_pool_offbeat_max`; None: every tier)
        "mix_pool_offbeat_tiers": None,
        # rule 7 (0.15.0), `parts`: whole-song tier -> {gap_s, divisors, min_confidence}: the
        # tier takes the tier above's slots in its stretches longer than gap_s, a position only
        # the parts offer at those grid levels and confidence (heuristic_v1's `part_fill`; {}:
        # none)
        "mix_pool_fill": {},
        # rule 7 (0.13.0): heuristic_v1 settings over `heuristic`, the whole-song charts only
        "mix_heuristic": {},
        "lead_chart": False,
        "lead_instruments": ["vocals", "guitar", "piano", "other"],
        "lead_window_bars": 4,
        "lead_switch_margin": 0.2,
        "heuristic": dict(DEFAULT_HOLDS),  # parameters for the inner heuristic_v1 runs
        # instrument -> heuristic_v1 settings over `heuristic` for that instrument's charts
        # (rule 5: how taps sit inside holds on its lanes); replaced as a whole when set
        "instrument_holds": DEFAULT_INSTRUMENT_HOLDS,
        # instrument -> tier -> absolute notes per second (rule 2)
        "tier_targets": {"drums": {"easy": DEFAULT_EASY_NPS}},
        # rule 8 (0.8.0): {easy_nps, min_ratio, expert_cap, curve} (m2m.ladder), or None
        "ladder": None,
        # rule 9: the drums chart from drum-piece charts (one per kit piece with enough hits)
        "piece_charts": False,
        "piece_min_slots": 1,  # a piece with fewer eligible positions gets no chart
        # rule 10: the whole-song charts from the instrument charts, by this rule (derive.RULES),
        # or None (rule 7: heuristic_v1's own)
        "mix_rule": None,
        "derive": {},  # derive.Deriver settings over `heuristic` (switch_db, melody_parts, ...)
        # rule 11 (0.10.0): the ride on the hi-hat's lane, a crash on the cymbal's (track E's
        # crash/ride per cymbal hit, m2m.split.cymbal_kind); False: every cymbal on the cymbal's
        "ride_lane": False,
        # rule 12 (0.11.0): the whole-song charts on keys (m2m.keys settings: {"rule": "contour"
        # | "piece_melody" | "pattern", "count": 4, ...}), or None (one lane)
        "keys": None,
    }

    # ---------------------------------------------------------------------------------- #

    def code_files(self) -> list[Path]:
        """heuristic_v1, m2m.split and the derivation decide these charts too: the cache key."""
        files = {*super().code_files(), Path(select_heuristic.__file__), Path(split.__file__)}
        return sorted({*files, Path(derive.__file__), Path(ladder.__file__), Path(keys.__file__)})

    def inner_backends(self) -> list:
        """The whole-song charts' selector (rule 7), for provenance.models; derived whole-song
        charts (rule 10) are this selector's own."""
        p = self.params
        return [self._mix()] if p["mix_charts"] and not p["mix_rule"] else []

    def _inner(self, tiers: list[dict] | None = None, inst: str | None = None) -> HeuristicSelector:
        """heuristic_v1 with this selector's settings; `tiers=None` gives the whole-song
        (MIX) selector, exactly heuristic_v1 with `heuristic` parameters. An instrument's
        `instrument_holds` go over `heuristic` for its charts."""
        return HeuristicSelector(self._inner_params(tiers, inst))

    def _mix(self) -> HeuristicSelector:
        """Rule 7's whole-song selector: heuristic_v1 with `heuristic`, `mix_heuristic` over it
        (equal to `_inner()` when `mix_heuristic` is empty)."""
        params = self._inner_params()
        params.update(copy.deepcopy(self.params["mix_heuristic"] or {}))
        floors = self.params["mix_pool_tier_confidence"] or {}
        offbeat = self.params["mix_pool_offbeat_tiers"]
        fill = self.params["mix_pool_fill"] or {}
        if self.params["mix_pool"] == "parts" and (floors or offbeat is not None or fill):
            tiers = []  # 0.14.0, 0.15.0
            for t in params.get("tiers", HeuristicSelector.defaults["tiers"]):
                t = dict(t)
                if t["tier"] in floors:
                    t["part_min_confidence"] = floors[t["tier"]]
                if offbeat is not None and t["tier"] not in offbeat:
                    t["part_offbeat"] = False
                if fill.get(t["tier"]):
                    t["part_fill"] = dict(fill[t["tier"]])
                tiers.append(t)
            params["tiers"] = tiers
        return HeuristicSelector(params)

    def _pool_levels(self, inst: str) -> set[int] | None:
        """Rule 7's `mix_pool_divisors` for `inst`: a list (or None, any level) is every part's;
        a dict names a part's (0.13.2), `default` the rest ([1, 2] without one)."""
        dens = self.params["mix_pool_divisors"]
        if isinstance(dens, dict):
            dens = dens.get(inst, dens.get("default", [1, 2]))
        return None if dens is None else {int(d) for d in dens}

    def _gap_keep(self, inst: str) -> str:
        """Rule 13's `onset_gap_keep` for `inst`: a string is every part's; a dict names a
        part's (0.13.2), and a part it does not name takes `first`."""
        keep = self.params["onset_gap_keep"]
        rules = keep if isinstance(keep, dict) else {inst: keep}
        for v in rules.values():
            if v not in ("first", "confidence", "grid"):
                raise ValueError(f"onset_gap_keep: {v!r} (first, confidence or grid)")
        return rules.get(inst, "first")

    def _part_candidates(
        self, inst: str, evs: list[dict], split_ids: set, absorbed, beats: float = 0.0
    ) -> tuple[list, dict | None]:
        """Rule 7, `mix_pool: parts`: the part's split-only events that its own charts could
        choose and that sit on the grid, as taps (no `end_beat`), marked `from_part`; and,
        under `mix_pool_offbeat_max` (0.14.0), the part's off-beat test over the song's
        `beats`."""
        ip = self._inner(None, inst).params
        dens = self._pool_levels(inst)

        def admissible(e: dict) -> bool:
            return (
                e["id"] in split_ids
                and e["on_grid"]
                and (dens is None or beat_to_fraction(e["beat"]).denominator in dens)
                and e["timing_confidence"] >= ip["min_timing_confidence"]
                and e["confidence"] >= ip["min_confidence"]
            )

        chosen = [e for e in evs if e["id"] not in absorbed and admissible(e)]
        if self.params["mix_pool_gap_grid"] and absorbed:  # 0.14.0
            by_id = {e["id"]: e for e in evs}
            members: dict[str, list[dict]] = {}
            for a, k in absorbed.items():
                if not by_id[k]["on_grid"] and admissible(by_id[a]):
                    members.setdefault(k, []).append(by_id[a])
            for group in members.values():
                chosen.append(max(group, key=lambda e: (e["confidence"], -e["sample"])))
            chosen.sort(key=lambda e: (e["sample"], e["id"]))
        cand = [
            {**{k: v for k, v in e.items() if k != "end_beat"}, "from_part": True} for e in chosen
        ]
        limit = (self.params["mix_pool_offbeat_max"] or {}).get(inst)
        if limit is None:
            return cand, None
        off = sum(beat_to_fraction(e["beat"]).denominator > 1 for e in cand)
        per_beat = off / beats if beats > 0 else 0.0
        test = {"between_beats": off, "per_beat": round(per_beat, 4), "max": float(limit)}
        if per_beat > float(limit):
            cand = [e for e in cand if beat_to_fraction(e["beat"]).denominator == 1]
            test["beats_only"] = True
        else:  # kept: marked for the tiers outside `mix_pool_offbeat_tiers`
            cand = [
                {**e, "from_part": "offbeat"} if beat_to_fraction(e["beat"]).denominator > 1 else e
                for e in cand
            ]
            test["beats_only"] = False
        return cand, test

    def _inner_params(self, tiers: list[dict] | None = None, inst: str | None = None) -> dict:
        params = copy.deepcopy(self.params["heuristic"])
        if inst is not None:
            params.update(copy.deepcopy(self.params["instrument_holds"].get(inst) or {}))
        if inst == "drums" and self.params["ride_lane"]:
            params["ride_lane"] = True  # rule 11: a ride never holds, a crash's hold keeps it
        if tiers is not None:
            params["tiers"] = tiers
            params["time_basis"] = self.params["time_basis"]
        return params

    def _same_position(self, inst: str) -> str:
        """Rule 13's `onset_gap_same_position` for `inst`: a string is every part's; a dict
        names a part's (0.13.1), and a part it does not name merges."""
        same = self.params["onset_gap_same_position"]
        rules = same if isinstance(same, dict) else {inst: same}
        for v in rules.values():
            if v not in ("merge", "keep"):
                raise ValueError(f"onset_gap_same_position: {v!r} (merge or keep)")
        return rules.get(inst, "merge")

    def _onset_gap(self, inst: str, evs: list[dict], eligible, tm: TempoMap, sr: int) -> dict:
        """Rule 13: the part's eligible events that leave its candidates, each mapped to the
        nearest onset that stays within the gap of it (event id -> event id)."""
        gap = (self.params["onset_gap_ms"] or {}).get(inst)
        if not gap:
            return {}
        keep = self._gap_keep(inst)
        same = self._same_position(inst)
        grid = self.params["time_basis"] == "grid"

        def judged(e: dict) -> int:
            return int(tm.grid_sample(beat_to_fraction(e["beat"]))) if grid else int(e["sample"])

        lo, hi = sr / 1000.0, float(gap) * sr / 1000.0
        cand = [(judged(e), e) for e in evs if eligible(e)]
        if keep == "confidence":
            cand.sort(key=lambda te: (-te[1]["confidence"], -te[1]["strength"], te[0], te[1]["id"]))
        elif keep == "grid":
            cand.sort(
                key=lambda te: (
                    abs(te[1]["residual_samples"]),
                    -te[1]["confidence"],
                    te[0],
                    te[1]["id"],
                )
            )
        else:
            cand.sort(key=lambda te: (te[0], te[1]["id"]))
        times: list[int] = []  # judged times of the events that stay, ascending
        ids: list[str] = []
        beats: list[Fraction] = []
        out: dict[str, str] = {}
        for t, e in cand:
            b = beat_to_fraction(e["beat"])
            near = None
            j = bisect.bisect_left(times, t - hi)
            while j < len(times) and times[j] <= t + hi:
                d = abs(times[j] - t)
                chord = same == "keep" and beats[j] == b
                if d >= lo and not chord and (near is None or d < abs(times[near] - t)):
                    near = j
                j += 1
            if near is not None:
                out[e["id"]] = ids[near]
            else:
                k = bisect.bisect_left(times, t)
                times.insert(k, t)
                ids.insert(k, e["id"])
                beats.insert(k, b)
        return out

    @staticmethod
    def _merge_left_out(chart: dict, absorbed: dict, by_id: dict) -> None:
        """Rule 13: a left-out event on its kept onset's grid position joins the merged
        events of the note that plays the kept onset."""
        note_of = {}
        for n in chart["notes"]:
            for eid in (n["event"], *n.get("merged_events", [])):
                note_of.setdefault(eid, n)
        for a, k in sorted(absorbed.items()):
            n = note_of.get(k)
            if n is not None and by_id[a]["beat"] == by_id[k]["beat"]:
                n.setdefault("merged_events", []).append(a)

    def _late_windows(self, events: list[dict], inst_of: dict, hp: dict, sr: int) -> dict:
        """Rule 6, `late_window`: per listed instrument, its lag (median residual of its
        events that pass the confidence floors) and, when the lag is positive, the latest
        residual (in samples) that is still eligible."""
        p = self.params
        out: dict = {}
        for inst in p["late_window"]:
            ip = {**hp, **(p["instrument_holds"].get(inst) or {})}
            cand = [
                e
                for e in events
                if inst_of.get(e["stem"], e["stem"]) == inst
                and e["timing_confidence"] >= ip["min_timing_confidence"]
                and e["confidence"] >= ip["min_confidence"]
            ]
            row: dict = {"events": len(cand), "lag_ms": None, "limit_ms": None, "added": 0}
            if len(cand) >= p["late_window_min_events"]:
                lag = float(statistics.median(e["residual_samples"] for e in cand))
                row["lag_ms"] = round(lag * 1000.0 / sr, 3)
                if lag > 0:
                    limit = lag + p["late_window_tau_ms"] * sr / 1000.0
                    row["limit_samples"] = limit
                    row["limit_ms"] = round(limit * 1000.0 / sr, 3)
                    row["added"] = sum(
                        1 for e in cand if not e["on_grid"] and 0 < e["residual_samples"] <= limit
                    )
            out[inst] = row
        return out

    def _stems(self, inst: str) -> set[str]:
        return set(self.params["stems_of"].get(inst, [inst]))

    def select(self, inp: StageInputs, out_dir: Path) -> list[dict]:
        p = self.params
        tm = TempoMap(inp.tempo_map["anchors"])
        bars = BarGrid(inp.tempo_map["time_signatures"])
        sr = inp.audio.sample_rate
        if p["ride_lane"]:  # rule 11: E20's crash/ride names, from the events or the lattice stats
            labels = split.cymbal_labels(inp.work_dir)
            inp = replace(
                inp,
                events=split.with_cymbal_kinds(inp.events, labels),
                split_events=split.with_cymbal_kinds(inp.split_events, labels),
            )
        events = sorted(
            [*(inp.events or []), *(inp.split_events or [])], key=lambda e: (e["sample"], e["id"])
        )
        probe = self._inner()
        hp = probe.params
        inst_of = {s: i for i in (*split.INSTRUMENTS, *p["instruments"]) for s in self._stems(i)}

        late = self._late_windows(events, inst_of, hp, sr)

        def off(e: dict) -> bool:
            """Whether this event may be charted off the grid (`off_grid`, `late_window`,
            rule 6)."""
            og = p["off_grid"]
            inst = inst_of.get(e["stem"], e["stem"])
            if og is True or (not isinstance(og, bool) and inst in og):
                return True
            hi = late.get(inst, {}).get("limit_samples")
            return hi is not None and 0 < e["residual_samples"] <= hi

        def eligible(e: dict) -> bool:
            return (
                (e["on_grid"] or off(e))
                and e["timing_confidence"] >= hp["min_timing_confidence"]
                and e["confidence"] >= hp["min_confidence"]
            )

        elig = [e for e in events if eligible(e)]
        span = (
            max((max(e["sample"] for e in elig) - min(e["sample"] for e in elig)) / sr, 1.0)
            if elig
            else 1.0
        )
        charts: list[dict] = []
        report: dict = {
            "span_s": span,
            "events": len(inp.events or []),
            "split_only_events": len(inp.split_events or []),
            "instruments": {},
        }
        if late:
            report["late_window"] = {
                i: {k: v for k, v in w.items() if k != "limit_samples"} for i, w in late.items()
            }

        if p["mix_pool"] not in ("lattice", "parts"):
            raise ValueError(f"mix_pool: {p['mix_pool']!r} (lattice or parts)")
        mix = p["mix_charts"] and not p["mix_rule"]
        if mix and p["mix_pool"] == "lattice":  # rule 7: heuristic_v1's own, inp.events alone
            d = out_dir / "mix"
            d.mkdir(parents=True, exist_ok=True)
            charts += self._mix().select(replace(inp, split_events=None), d)
        split_ids = {e["id"] for e in inp.split_events or []}
        from_parts: dict[str, dict] = {}  # rule 7, mix_pool parts: event id -> event
        pool_rows: dict[str, int] = {}
        offbeat_rows: dict[str, dict] = {}  # 0.14.0, mix_pool_offbeat_max
        song_beats = float(tm.beat_exact(inp.audio.num_samples) - tm.beat_exact(0))

        # Stems with energy (rule 1); None when the run has no separated stems to judge.
        energy = None
        if inp.stems_meta and inp.stems_meta.get("stems"):
            energy = {n: bool(m.get("energy", True)) for n, m in inp.stems_meta["stems"].items()}

        groups: dict[str, list[dict]] = {}
        for inst in p["instruments"]:
            stems = self._stems(inst)
            groups[inst] = [e for e in events if e["stem"] in stems]
        if p["lead_chart"]:
            groups[split.LEAD] = self._lead_events(events, eligible, bars, tm, report)

        for inst, evs in groups.items():
            positions = {beat_to_fraction(e["beat"]) for e in evs if eligible(e)}
            nps = len(positions) / span
            row = {"events": len(evs), "eligible_positions": len(positions), "nps": nps}
            row["charted"] = len(positions) >= p["min_slots"] and nps >= p["min_nps"]
            if energy is not None and inst != split.LEAD:
                row["stems_with_energy"] = sorted(s for s in self._stems(inst) if energy.get(s))
                if not row["stems_with_energy"]:
                    row["charted"] = False  # every stem of it flagged empty, or absent
            report["instruments"][inst] = row
            if not row["charted"]:
                continue
            tiers = self._targets(inst, nps)
            row["target_nps"] = {t["tier"]: t["nps"] for t in tiers}
            d = out_dir / inst
            d.mkdir(parents=True, exist_ok=True)
            pool = [{**e, "on_grid": True} if off(e) else e for e in evs]
            by_id = {e["id"]: e for e in evs}
            absorbed = self._onset_gap(inst, evs, eligible, tm, sr)  # rule 13
            if absorbed:
                pool = [e for e in pool if e["id"] not in absorbed]
                row["onset_gap"] = {
                    "ms": float(p["onset_gap_ms"][inst]),
                    "keep": self._gap_keep(inst),
                    "same_position_rule": self._same_position(inst),
                    "left_out": len(absorbed),
                    "same_position": sum(
                        by_id[a]["beat"] == by_id[k]["beat"] for a, k in absorbed.items()
                    ),
                }
            if mix and p["mix_pool"] == "parts" and inst != split.LEAD:
                cand, test = self._part_candidates(inst, evs, split_ids, absorbed, song_beats)
                pool_rows[inst] = len(cand)
                if test is not None:
                    offbeat_rows[inst] = test
                from_parts.update((e["id"], e) for e in cand)
            kit = inst == "drums" and p["piece_charts"]
            piece_charts: list[dict] = []
            if kit:  # rule 9
                sub, piece_charts = self._kit_from_pieces(
                    inp, pool, eligible, span, tiers, d, row, by_id
                )
            else:
                sub = self._inner(tiers, inst).select(replace(inp, events=pool), d)
            mine = []
            for c in sub:
                c = self._own(c)
                c["id"] = split.chart_id(inst, c["tier"])
                c["stats"]["instrument"] = inst
                c["instrument"] = inst  # FORMAT.md, charts: instrument (since d9a6710)
                if kit:
                    self._kit_lanes(c, split.kit_lanes(p["ride_lane"]))
                elif p["lanes"]:
                    self._lanes(c, inst, by_id, bars)
                mine.append(c)
            if p["lanes"] and not kit:
                row["chord_tones_nested"] = self._nest_chords(mine, by_id)
            if absorbed:
                for c in mine:
                    self._merge_left_out(c, absorbed, by_id)
            charts += mine + piece_charts
        if mix and p["mix_pool"] == "parts":  # rule 7 on the lattice's events and the parts'
            d = out_dir / "mix"
            d.mkdir(parents=True, exist_ok=True)
            own = {beat_to_fraction(e["beat"]) for e in inp.events or []}
            pool = sorted(
                [*(inp.events or []), *from_parts.values()], key=lambda e: (e["sample"], e["id"])
            )
            charts = self._mix().select(replace(inp, events=pool, split_events=None), d) + charts
            report["mix_pool"] = {
                "pool": "parts",
                "events_from_parts": pool_rows,
                **({"offbeat": offbeat_rows} if offbeat_rows else {}),
                **(
                    {"tier_confidence": dict(p["mix_pool_tier_confidence"])}
                    if p["mix_pool_tier_confidence"]
                    else {}
                ),
                "positions_without_a_lattice_event": len(
                    {beat_to_fraction(e["beat"]) for e in from_parts.values()} - own
                ),
            }
        if p["mix_charts"] and p["mix_rule"]:  # rule 10: from the instrument charts
            d = out_dir / "mix"
            d.mkdir(parents=True, exist_ok=True)
            charts = self._derived_mix(inp, charts, events, span, d, report) + charts
        if p["mix_charts"] and p["keys"] is not None:  # rule 12: the whole-song charts on keys
            whole = {c["id"] for c in charts if c.get("instrument") is None}
            charts = [
                keys.assign(c, events, inp.tempo_map, sr, p["keys"], charts)
                if c["id"] in whole
                else c
                for c in charts
            ]
            report["keys"] = {c["tier"]: c["stats"]["keys"] for c in charts if c["id"] in whole}
        write_json(out_dir / "split.json", report)
        return charts

    # -- derived charts (0.8.0) ---------------------------------------------------------- #

    def _kit_from_pieces(
        self, inp, pool, eligible, span, tiers, d, row, by_id
    ) -> tuple[list[dict], list[dict]]:
        """Rule 9: a chart per drum piece (heuristic_v1 on that piece's hits, the drums'
        holds), then the drums chart per tier from the pieces' charts of that tier. Returns
        the drums charts and the piece charts (DRUM_LANES order, then tier), each a chart of
        the file; a piece with no note in any tier is left out."""
        p = self.params
        ride = bool(p["ride_lane"])
        pieces: dict[str, dict[str, dict]] = {}
        rows = {}
        for piece in split.DRUM_PIECES if ride else split.DRUM_LANES:
            pev = [e for e in pool if split.drum_piece(e, ride) == piece]
            positions = {beat_to_fraction(e["beat"]) for e in pev if eligible(e)}
            nps = len(positions) / span
            r = {"events": len(pev), "eligible_positions": len(positions), "nps": round(nps, 4)}
            r["charted"] = len(positions) >= p["piece_min_slots"]
            rows[piece] = r
            if not r["charted"]:
                continue
            ptiers = self._targets(f"drums.{piece}", nps)
            r["target_nps"] = {t["tier"]: t["nps"] for t in ptiers}
            dd = d / piece
            dd.mkdir(parents=True, exist_ok=True)
            sub = self._inner(ptiers, "drums").select(replace(inp, events=pev), dd)
            pieces[piece] = {c["tier"]: c for c in sub}
        row["pieces"] = rows
        sources = {
            t["tier"]: [
                Source(piece, f"drums.{piece}.{t['tier']}", n, by_id[n["event"]])
                for piece, cs in pieces.items()
                for n in cs[t["tier"]]["notes"]
            ]
            for t in tiers
        }
        params = {
            **self._inner_params(tiers, "drums"),
            **copy.deepcopy(p["derive"]),
            "rule": "layered",
            "lanes": "drum_kit",
            "kit_lanes": split.kit_lanes(ride),
            "drum_max_hits": p["drum_max_hits"],
            "drum_priority": p["drum_priority"],
        }
        params = {k: v for k, v in params.items() if k in Deriver.defaults}
        res = Deriver(params).derive(inp, sources, tiers, d)
        made = []
        for piece, cs in pieces.items():
            if not any(c["notes"] for c in cs.values()):
                continue
            for t in tiers:
                c = self._own(cs[t["tier"]])
                c["id"] = f"drums.{piece}.{t['tier']}"
                c["instrument"] = "drums"
                c["piece"] = piece
                c["stats"]["instrument"] = "drums"
                made.append(c)
        kit = [
            {
                "id": t["tier"],
                "tier": t["tier"],
                "level": t["level"],
                "time_basis": p["time_basis"],
                "selector": self.model_id,
                "notes": res[t["tier"]]["notes"],
                "stats": res[t["tier"]]["stats"],
            }
            for t in tiers
        ]
        return kit, made

    @staticmethod
    def _kit_lanes(chart: dict, lanes: dict[str, int]) -> None:
        chart["stats"]["lanes"] = {"scheme": "drum_kit", "map": dict(lanes)}
        chart["lanes"] = {"count": len(split.DRUM_LANES), "scheme": "drum_kit"}
        chart["stats"]["chord_notes"] = len(chart["notes"]) - chart["stats"]["positions"]

    def _derived_mix(self, inp, charts, events, span, d, report) -> list[dict]:
        """Rule 10: the whole-song charts per tier from the instrument charts of that tier."""
        p = self.params
        by_id = {e["id"]: e for e in events}
        sources: dict[str, list[Source]] = defaultdict(list)
        for c in charts:
            inst = c.get("instrument")
            if inst in (None, split.LEAD) or c.get("piece"):
                continue
            for n in c["notes"]:
                sources[c["tier"]].append(Source(inst, c["id"], n, by_id[n["event"]]))
        base = (
            p["tiers"]
            if p["ladder"] is not None
            else self.params["heuristic"].get("tiers", DEFAULT_TIERS)
        )
        hardest = max(base, key=lambda t: t["level"])["tier"]
        positions = {beat_to_fraction(x.event["beat"]) for x in sources.get(hardest, [])}
        activity = len(positions) / span
        if p["ladder"] is not None:
            tiers = ladder_targets(activity, p["tiers"], **p["ladder"])
        else:
            tiers = [dict(t) for t in base]
        params = {
            **self._inner_params(tiers),
            **copy.deepcopy(p["derive"]),
            "rule": p["mix_rule"],
            "lanes": None,
            "stems_of": {i: sorted(self._stems(i)) for i in p["instruments"]},
        }
        params = {k: v for k, v in params.items() if k in Deriver.defaults}
        res = Deriver(params).derive(inp, sources, tiers, d)
        report["mix"] = {
            "rule": p["mix_rule"],
            "activity_nps": round(activity, 4),
            "target_nps": {t["tier"]: t["nps"] for t in tiers},
        }
        return [
            {
                "id": t["tier"],
                "tier": t["tier"],
                "level": t["level"],
                "time_basis": p["time_basis"],
                "selector": self.model_id,
                "notes": res[t["tier"]]["notes"],
                "stats": res[t["tier"]]["stats"],
            }
            for t in tiers
        ]

    def _targets(self, inst: str, nps: float) -> list[dict]:
        """The instrument's tiers for heuristic_v1 (rule 2), in `tiers` order; with `ladder`
        (rule 8), derive.ladder_targets over its activity, `tier_targets` over them."""
        p = self.params
        fixed = p["tier_targets"].get(inst, {})
        if p["ladder"] is not None:
            tiers = ladder_targets(nps, p["tiers"], **p["ladder"])
            for t in tiers:
                if t["tier"] in fixed:
                    t["nps"] = float(fixed[t["tier"]])
                    t.pop("all", None)
            return tiers
        target: dict[str, float] = {}
        floor = 0.0
        pin = None  # (frac, target) of the last tier an absolute target lifted
        for t in sorted(p["tiers"], key=lambda t: t["level"]):
            v = fixed.get(t["tier"])
            frac, cap = float(t["frac"]), float(t["cap"])
            rel = min(cap, frac * nps)
            if v is not None:
                value = float(v)
                if value > rel and frac < 1:
                    pin = (frac, value)
            elif pin is not None:  # keep the relative spacing between the pin and the top
                f0, t0 = pin
                if nps <= t0:  # no room above the pin: the whole part, as the default plays it
                    value = cap
                else:
                    value = max(rel, min(cap, t0 + (frac - f0) / (1 - f0) * (nps - t0)))
            else:
                value = rel
            target[t["tier"]] = floor = max(round(value, 4), floor)
        return [
            {
                "tier": t["tier"],
                "level": t["level"],
                "nps": target[t["tier"]],
                "max_divisor": t.get("max_divisor"),
            }
            for t in p["tiers"]
        ]

    def _own(self, chart: dict) -> dict:
        chart = copy.deepcopy(chart)
        chart["selector"] = self.model_id
        return chart

    # -- lead ----------------------------------------------------------------------------- #

    def _lead_events(self, events, eligible, bars: BarGrid, tm: TempoMap, report: dict):
        p = self.params
        insts = [i for i in p["lead_instruments"]]
        stems = {i: self._stems(i) for i in insts}
        windows: dict[Fraction, dict[str, float]] = defaultdict(lambda: defaultdict(float))
        win_of = {}
        n = max(1, int(p["lead_window_bars"]))
        for e in events:
            inst = next((i for i in insts if e["stem"] in stems[i]), None)
            if inst is None or not eligible(e):
                continue
            b = beat_to_fraction(e["beat"])
            w = self._window_start(b, bars, n)
            win_of[e["id"]] = w
            windows[w][inst] += float(e["strength"]) * float(e["confidence"])
        chosen: dict[Fraction, str] = {}
        prev = None
        for w in sorted(windows):
            sal = windows[w]
            best = max(sorted(sal), key=lambda i: sal[i])
            if prev in sal and sal[best] <= sal[prev] * (1 + p["lead_switch_margin"]):
                best = prev
            chosen[w] = prev = best
        report["lead"] = [
            {"window_beat": str(w), "instrument": i} for w, i in sorted(chosen.items())
        ]
        out = []
        for e in events:
            w = win_of.get(e["id"])
            if w is not None and e["stem"] in stems[chosen[w]]:
                out.append(e)
        return out

    @staticmethod
    def _window_start(beat: Fraction, bars: BarGrid, n_bars: int) -> Fraction:
        """Start of the n-bar window holding `beat`, counting bars from beat 0."""
        start = bars.bar_start(beat)
        k = 0
        b = Fraction(0)
        lines = []
        while b <= start:  # bar lines from 0 to the beat's bar
            lines.append(b)
            b = b + bars.numerator_at(b)
            k += 1
        idx = len(lines) - 1
        return lines[idx - idx % n_bars] if beat >= 0 else start

    # -- lanes and chords ------------------------------------------------------------------ #

    def _lanes(self, chart: dict, inst: str, by_id: dict, bars: BarGrid) -> None:
        p = self.params
        tier = chart["tier"]
        drums = inst == "drums"
        out = []
        positions = []
        for note in chart["notes"]:
            ids = [note["event"], *note.get("merged_events", [])]
            evs = [by_id[i] for i in ids if i in by_id]
            positions.append((beat_to_fraction(by_id[note["event"]]["beat"]), note, evs))
        if drums:
            limit = int(p["drum_max_hits"].get(tier, 3))
            prio = p["drum_priority"].get(tier, p["drum_priority"]["default"])
            ride = bool(p["ride_lane"])
            for _b, note, evs in positions:
                out += self._drum_notes(note, evs, limit, prio, ride)
            chart["stats"]["lanes"] = {"scheme": "drum_kit", "map": split.kit_lanes(ride)}
            chart["lanes"] = {"count": len(split.DRUM_LANES), "scheme": "drum_kit"}
        else:
            limit = int(p["max_chord"].get(tier, 1))
            n_lanes = int(p["lanes_per_tier"].get(tier, 5))
            picked = [(b, note, self._chord(note, evs, limit)) for b, note, evs in positions]
            lane_of = self._lane_map(picked, n_lanes, bars)
            for _b, note, chord in picked:
                out += self._pitched_notes(note, chord, lane_of)
            chart["stats"]["lanes"] = {
                "scheme": "pitch_rank",
                "count": n_lanes,
                "window_bars": int(p["lane_window_bars"]),
            }
            chart["lanes"] = {"count": n_lanes, "scheme": "pitch_rank"}
        out.sort(key=lambda x: (x[0], x[1], x[2]["lane"] if x[2]["lane"] is not None else -1))
        chart["notes"] = [n for _s, _i, n in out]
        chart["stats"]["chord_notes"] = len(chart["notes"]) - len(positions)
        chart["stats"]["holds"] = sum(1 for n in chart["notes"] if n["type"] == "hold")

    @staticmethod
    def _nest_chords(charts: list[dict], by_id: dict) -> int:
        """Tiers nest by event (0.8.0): a chord tone of an easier tier that the next harder
        tier merged into another note (two pitches on one lane of its window) is merged into
        the note it shares its position with. Returns how many notes that moved."""
        order = sorted(charts, key=lambda c: -c["level"])
        moved = 0
        for harder, easier in zip(order, order[1:], strict=False):
            played = {n["event"] for n in harder["notes"]}
            at: dict = defaultdict(list)
            for n in easier["notes"]:
                at[tuple(by_id[n["event"]]["beat"])].append(n)
            gone = set()
            for notes in at.values():
                head = next((n for n in notes if n["event"] in played), None)
                for n in notes:
                    if n["event"] in played or head is None:
                        continue
                    head["merged_events"] = list(
                        dict.fromkeys(
                            [
                                *head.get("merged_events", []),
                                n["event"],
                                *n.get("merged_events", []),
                            ]
                        )
                    )
                    gone.add(id(n))
            if gone:
                moved += len(gone)
                easier["notes"] = [n for n in easier["notes"] if id(n) not in gone]
                st = easier["stats"]
                st["chord_notes"] = st.get("chord_notes", 0) - len(gone)
                st["holds"] = sum(1 for n in easier["notes"] if n["type"] == "hold")
        return moved

    @staticmethod
    def _held(note: dict, e: dict) -> dict:
        """The lane note of event `e`: heuristic_v1's hold when `e` is the held event."""
        n = {"event": e["id"], "type": "tap", "lane": None}
        if note["type"] == "hold" and e["id"] == note["event"]:
            n["type"] = "hold"
            n["end_beat"] = note["end_beat"]
        return n

    @classmethod
    def _drum_notes(
        cls, note: dict, evs: list[dict], limit: int, prio, ride: bool = False
    ) -> list[tuple]:
        """One note per kit lane at a position (rule 4), at most `limit`: the held hit's lane
        first, then the lanes in `prio` order of their pieces. Two hits on one lane (with
        `ride`, a hi-hat and a ride) are one note: the piece first in `prio`, the other in its
        merged_events; hits on lanes past the limit, or without a lane, merge into the first
        note."""
        rep = evs[0] if evs else None
        prio = list(prio)

        def rank(e: dict) -> int:
            piece = split.drum_piece(e, ride)
            return prio.index(piece) if piece in prio else len(prio)

        by_lane: dict[int, list[dict]] = defaultdict(list)
        for e in evs:
            lane = split.drum_lane(e, ride)
            if lane is not None:
                by_lane[lane].append(e)
        if not by_lane:  # a generic onset: no kit lane
            return [(rep["sample"], rep["id"], note)] if rep else []
        order = sorted(by_lane, key=lambda ln: min(rank(e) for e in by_lane[ln]))
        held_lane = split.drum_lane(rep, ride) if note["type"] == "hold" else None
        if held_lane is not None:  # the held hit's pad first: the hold is the position's note
            order = [held_lane] + [ln for ln in order if ln != held_lane]
        keep = order[:limit]
        notes = []
        for ln in keep:
            first = rep if ln == held_lane else min(by_lane[ln], key=lambda e: (rank(e), e["id"]))
            n = {**cls._held(note, first), "lane": ln}
            notes.append([first, n])
        played = {e["id"] for e, _n in notes}
        on_lane = {n["lane"]: n for _e, n in notes}
        for e in evs:
            if e["id"] in played:
                continue
            target = on_lane.get(split.drum_lane(e, ride), notes[0][1])
            target.setdefault("merged_events", []).append(e["id"])
        return [(e["sample"], e["id"], n) for e, n in notes]

    @staticmethod
    def _chord(note: dict, evs: list[dict], limit: int) -> list[dict]:
        """The position's events in chord order: the representative, then the highest and
        the lowest pitch, alternately; the first `limit` play."""
        if not evs:
            return []
        rep = evs[0]
        rest = sorted(
            (e for e in evs[1:] if e.get("pitch_midi") is not None),
            key=lambda e: (e["pitch_midi"], e["id"]),
        )
        order = [rep]
        lo, hi = 0, len(rest) - 1
        take_hi = True
        while lo <= hi:
            if take_hi:
                order.append(rest[hi])
                hi -= 1
            else:
                order.append(rest[lo])
                lo += 1
            take_hi = not take_hi
        order += [e for e in evs[1:] if e.get("pitch_midi") is None]
        return order[: max(1, limit)] + [{"_merged": e} for e in order[max(1, limit) :]]

    def _lane_map(self, picked, n_lanes: int, bars: BarGrid) -> dict[str, int]:
        """event id -> lane: the pitch's rank among the distinct pitches played in its
        window, spread over n_lanes (centred when there are fewer pitches than lanes)."""
        n_bars = max(1, int(self.params["lane_window_bars"]))
        win: dict[Fraction, list[dict]] = defaultdict(list)
        for b, _note, chord in picked:
            w = self._window_start(b, bars, n_bars)
            win[w] += [e for e in chord if "_merged" not in e]
        lane_of: dict[str, int] = {}
        for evs in win.values():
            pitches = sorted({e["pitch_midi"] for e in evs if e.get("pitch_midi") is not None})
            k = len(pitches)
            for e in evs:
                if e.get("pitch_midi") is None:
                    lane_of[e["id"]] = n_lanes // 2
                    continue
                r = pitches.index(e["pitch_midi"])
                if k <= n_lanes:
                    lane_of[e["id"]] = (n_lanes - k) // 2 + r
                else:
                    lane_of[e["id"]] = min(n_lanes - 1, r * n_lanes // k)
        return lane_of

    def _pitched_notes(self, note: dict, chord: list[dict], lane_of: dict) -> list[tuple]:
        """One note per lane; the held event (the representative, first in chord order)
        keeps heuristic_v1's hold, the other chord tones are taps."""
        plays = [e for e in chord if "_merged" not in e]
        merged = [e["_merged"]["id"] for e in chord if "_merged" in e]
        notes: dict[int, list] = {}
        for e in plays:
            lane = lane_of.get(e["id"], 0)
            if lane in notes:  # same lane: one note
                merged.append(e["id"])
                continue
            notes[lane] = [e, {**self._held(note, e), "lane": lane}]
        if not notes:
            return []
        first = min(notes.values(), key=lambda x: x[0]["id"] != note["event"])
        if merged:
            first[1]["merged_events"] = sorted(set(merged))
        return [(e["sample"], e["id"], n) for e, n in notes.values()]
