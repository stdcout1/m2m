# Scorecard family 4: playability on a keyboard

Track H sub-agent report, 2026-12-11. Branch `track-h-sc-playability`, on `track-h-human-charts`
at 90186ea. The plan is [scorecard.md](scorecard.md), family 4; the sources are in
[scorecard_survey.md](scorecard_survey.md), sections 2 and 3.

- Module: `src/m2m/scorecard/playability.py`, family `playability`. It registers 7 chart
  metrics and 23 keys.
- Tests: `tests/test_scorecard_playability.py`, 21 tests. Each key has a test on a synthetic
  chart, which always runs, and one on real charts, which is skipped when the Tier H data is
  absent.
- Scripts:
  - `scripts/track_h/playability_table.py` computes the tables below;
  - `scripts/track_h/playability_corruptions.py` computes the corruption results.

  The per-chart rows are in `shared/cache/track_h/track-h-sc-playability/playability_rows.json`.
  They hold values only, with no titles and no notes.

## Summary

1. **Hard violations (headline).**
   - 0.51 of our per-part maps have none (mean over the 22 songs; 95 % interval 0.40 to 0.60;
     pooled, 137 of 251 maps).
   - Every violation is an empty lane (drums 83 % of maps, vocals 37 %, bass 34 %):
     - drums: the tom lane is empty on 58 of 88 maps, the cymbal lane on 46;
     - bass: the top pitch lane is empty on 19 of 40 five-lane maps.
   - Without the empty-lane rule, every map of ours passes. No map has:
     - two notes on one lane at once;
     - a note inside a hold on its lane;
     - a hold under 24 ms;
     - more than 6 keys at once.
   - The human charts' share with no hard violation: StepMania 0.98, BMS 7-key 0.97, Clone
     Hero 0.62. Clone Hero's Easy and Medium charts leave frets unused by design.
2. **Flams.** The human band is zero almost everywhere. Our maps flam at the expert tier of
   the whole song, and on every part's map from normal up, most of all on drums.
   - StepMania and Clone Hero charts have no flam at all.
   - BMS 7-key reaches 0.5 to 5 flammed notes per 100 at its 90th percentile, from easy to
     expert: charted grace notes, mostly 5 to 10 ms apart or 20 to 35 ms apart.
   - Our whole-song tiers have none from easy to hard. Expert has 5.6 per 100 (interval 3.6 to
     7.9), 77 % of them 20 to 35 ms apart, never on one beat. They are adjacent grid
     positions, 71 % of them from two stems. At the tempo scaled into [120, 240) BPM, 55 % are
     1/8 of a beat apart, 31 % 1/12 and 12 % 1/24.
   - Our drum maps have 18 to 20 per 100 from normal to expert. 92 % are under 10 ms (median
     4.2 ms), and 98 % are two notes on **one beat**:
     - kick with hi-hat (1203 flams), kick with snare (907), snare with hi-hat (409);
     - each drum class is timed on its own band, so a grid chord becomes a flam of a few ms.
3. **Snap guidelines.** Every chart of ours meets the osu!mania guidelines of its tier, scaled
   to tempo: 0 violations on all 22 songs. Human charts break them on easy and normal (the 90th
   percentile per 100 notes):

   | source | easy | normal |
   |---|---|---|
   | StepMania | 2.6 | 0.65 |
   | BMS | 8.5 | 5.7 |
   | Clone Hero | 3.6 | 0 |

   osu!'s easy is stricter than those games' conventions.
4. **Lane patterns** are bands. The nearest human charts to a per-part map are Clone Hero's
   parts. The share of our maps inside Clone Hero's band (all parts pooled, per tier):

   | | drums | bass | guitar | piano |
   |---|---|---|---|---|
   | `chord_share` | 1.00 | 0.99 | 1.00 | 1.00 |
   | `jack_rate` | 0.92 | 0.82 | 0.75 | 0.94 |
   | `hand_balance` | 0.45 | 0.72 | 0.93 | 0.56 |

   Against StepMania's band, ours are far out: our expert parts have 8 to 15 jacks per 100
   notes against StepMania's 0 to 4.8. The drum kit's lanes put kick and snare on the left and
   tom and cymbal on the right, so drum `hand_balance` is 0.1 to 0.2. Clone Hero drums are low
   too: their bands span 0.04 to 0.68.

## The keys

All keys are intrinsic: each reads one chart. A row (chord) is the notes within 1 ms of its
first note: a human chord shares one sample.

| key | dir, ref | needs | what it counts | source of the numbers (licence) |
|---|---|---|---|---|
| `hard_ok` (headline) | check, I | lanes | 1 when `hard_violations` is 0 | |
| `hard_violations` | zero, I | lanes | the sum of the five below | |
| `hard_lane_overlap` | zero, I | lanes | two notes on one lane at one sample: the export's `lane_overlap` | osu!mania ranking criteria (RC) rule; numbers are facts, the wiki's text is CC BY-NC 4.0 and is not quoted |
| `hard_note_in_hold` | zero, I | lanes | a note inside a hold on its lane: the export's `note_in_hold`, decided on beats where both carry them, else more than 10 ms before the hold's end | RC rule; m2m.beatmap.checks |
| `hard_short_hold` | zero, I | lanes | holds under 24 ms | RC rule |
| `hard_over_6_keys` | zero, I | lanes | rows where more than 6 lanes are pressed: the row's lanes and those of holds held through it | RC rule (Insane or lower) |
| `hard_empty_lanes` | zero, I | lanes | empty lanes of a chart of 4 or more lanes | RC rule; the 4-lane floor is the brief's |
| `flam_rate` | down, I | – | per 100 notes: notes 1 to 35 ms after the nearest earlier note on another lane, not in their chord. On a lane-less chart, after any earlier note | Etterna `FlamJam.h` `group_tol` 35 ms (MIT); RC guideline of 35 ms between objects |
| `flam_rate_1_5ms`, `_5_10ms`, `_10_20ms`, `_20_35ms` | info, I | – | `flam_rate` split by that gap; the last bin is closed at 35 ms | |
| `gap_violations_per_min` | down, I | – | per minute of the song, the sum of three counts: rows under 35 ms after the previous row (any lanes); a note on a hold's lane under 24 ms after its end (the export's `hold_release` at 24 ms; lane charts only); holds under 28 ms | RC guidelines |
| `snap_violations` | down, I | beats | per 100 notes, the guidelines of the chart's tier (see below) | RC difficulty guidelines; the Scaling BPM page |
| `check_rate_short_gap`, `_note_in_hold`, `_lane_overlap` | down, I | lanes | the export's warnings per 100 notes, at its defaults (60 ms gap) | m2m.beatmap.checks (ours) |
| `jack_rate` | band, B | lanes | per 100 notes: a note on a lane the previous row used, at most 149.5 ms later | Etterna `Minijack.h` `slow_minijack_cutoff_ms` (MIT); the RC glossary's jack and minijack |
| `anchor_rate` | band, B | lanes | per 100 notes: a note on a lane the row two back used, where the previous row did not use it. The two notes are within 2 × 149.5 ms, and the previous row is not the same as the row three back (that would be a trill) | the RC glossary's anchor; the counting rule is ours |
| `chord_share` | band, B | lanes | the share of rows with notes on two or more lanes | |
| `hand_balance` | band, B | lanes | 1 − Σ\|L − R\| / Σ(L + R) over 8 s windows. L and R are the notes on the lower and upper half of the lanes; the middle lane of an odd count is in neither | no published threshold (survey 3.3); the window is closeness's `WINDOW_S` |
| `peak_nps` | band, B | – | the maximum of ChartGenEval's local density: onsets per second in 2 s windows every 0.5 s (`local_nps_max`) | ChartGenEval `metrics/common.py`, MIT, commit 686328524b4f59080f3fd1a53e3c64063a5a8792 (2026-09-24) |
| `density_spike` | band, B | – | the 95th percentile of the absolute steps of that series (`local_nps_delta_p95`) | the same |

**Snap limits** are the RC's difficulty guidelines at 180 BPM. Following the Scaling BPM page,
the chart's tempo is doubled or halved into [120, 240) BPM. The tempo is the mean over the
chart: its beats over its seconds, first row to last. Intervals are then measured in beats of
that tempo. Rows here are notes on one beat.

| tier | runs | chords | holds |
|---|---|---|---|
| easy | no consecutive 1/4 (a run of 3+ rows at ≤ 1/4); at most 5 rows at ≤ 1/2 | at most 2 notes | at least 1 beat |
| normal | no consecutive 1/6; at most 5 rows at ≤ 1/4 | 2 (under 7 lanes), 3 | at least 1/2 beat |
| hard | at most 3 rows at ≤ 1/8 (the grace notes allowed) | 3 (under 7 lanes), 4 | at least 1/4 beat |
| expert (the RC's Insane) | 1/8 streams of at most 4 beats | – | – |

A violation counts:
- each row past a run's limit;
- each note past a chord's limit;
- each short hold.

A hold's length is exact from its end beat (ours). Human charts carry no end beat, so theirs
comes from samples, with 2 ms of tolerance. Not counted:
- the RC's chords inside 1/2 streams;
- release spacing;
- pauses after phrases;
- the 7K density guideline.

**Choices the sources leave open, made here:**
- "Consecutive 1/4" is read as three or more rows in a row, each at most 1/4 after the last.
- A flam on a lane chart needs another lane. A second note on the same lane is a gap
  violation, not a flam.
- Density counts onsets, as m2m.closeness groups them (notes within 20 ms are one), so it
  agrees with `close_density_ratio`. ChartGenEval counts hits, because Taiko has no chords.
- The jack cutoff is Etterna's absolute 149.5 ms, not scaled to tempo.

**Which charts.**
- Lane keys (`needs=("lanes",)`) run on our per-part maps (`drum_kit` and `pitch_rank`, 3 to 5
  lanes) and on every human chart. They take any lane count, so they apply unchanged to a
  4-key assignment of our whole-song tiers.
- Lane patterns are None under 2 lanes (Clone Hero vocals).
- Our whole-song tiers get flams, gaps, snaps and density now.
- Snaps need exact beats: ours, StepMania, BMS and Clone Hero have them; osu! does not.
- Our drum-piece maps (`drums.kick.*` ...) have no lanes field. They appear as `piece` in the
  flam, gap and density tables.

## Corruption tests

Every key moves the expected way under the corruption named in its registration. The tests
assert it on synthetic charts and on real ones: StepMania charts with holds and jumps, a dense
BMS 7-key chart, and our whole-song, drums and piano maps.

The table below runs every case on all charts:
- our 22 songs' tiers (88 whole-song charts) and per-part maps (232);
- StepMania's 106 train charts.

For each case it gives the share of charts that moved as expected (strictly, or not at all for
an invariance) and the share that moved the other way. A share under 1 with no wrong way means
the corruption had nothing to act on, for example a chart without chords, without fast rows,
or with long holds.

| key | corruption | charts | expected | before | after | as expected | wrong way |
|---|---|---|---|---|---|---|---|
| `hard_lane_overlap` | double(0 ms) | ours:part (232) | up | 0 | 125 | 1.00 | 0.00 |
| `hard_lane_overlap` | double(0 ms) | sm (106) | up | 0 | 187 | 1.00 | 0.00 |
| `hard_note_in_hold` | double() [charts with holds] | ours:part (232) | up | 0 | 5.96 | 0.72 | 0.00 |
| `hard_note_in_hold` | double() [charts with holds] | sm (106) | up | 0 | 13.1 | 0.74 | 0.00 |
| `hard_short_hold` | cut_holds(10 ms) [holds] | ours:part (179) | up | 0 | 9.68 | 1.00 | 0.00 |
| `hard_short_hold` | cut_holds(10 ms) [holds] | sm (82) | up | 0 | 21.1 | 1.00 | 0.00 |
| `hard_empty_lanes` | fold_lanes(2) | ours:part (232) | up | 0.677 | 2.44 | 0.83 | 0.00 |
| `hard_empty_lanes` | fold_lanes(2) | sm (106) | up | 0.0377 | 2 | 0.98 | 0.00 |
| `hard_violations` | double(0 ms) | ours:part (232) | up | 0.677 | 126 | 1.00 | 0.00 |
| `hard_violations` | double(0 ms) | sm (106) | up | 0.0377 | 187 | 1.00 | 0.00 |
| `hard_ok` | double(0 ms) | ours:part (232) | down | 0.552 | 0 | 0.55 | 0.00 |
| `hard_ok` | double(0 ms) | sm (106) | down | 0.981 | 0 | 0.98 | 0.00 |
| `hard_violations` | mirror_lanes | ours:part (232) | same | 0.677 | 0.677 | 1.00 | 0.00 |
| `hard_violations` | mirror_lanes | sm (106) | same | 0.0377 | 0.0377 | 1.00 | 0.00 |
| `flam_rate` | split_chords(10 ms) | ours:whole (88) | up | 1.39 | 1.39 | 0.00 | 0.00 |
| `flam_rate` | split_chords(10 ms) | ours:part (232) | up | 6.31 | 17.2 | 0.69 | 0.00 |
| `flam_rate` | split_chords(10 ms) | sm (106) | up | 0 | 4.28 | 0.70 | 0.00 |
| `flam_rate` | jitter(20 ms) | ours:whole (88) | up | 1.39 | 1.56 | 0.17 | 0.06 |
| `flam_rate` | jitter(20 ms) | ours:part (232) | up | 6.31 | 16 | 0.61 | 0.06 |
| `flam_rate` | jitter(20 ms) | sm (106) | up | 0 | 4.07 | 0.71 | 0.00 |
| `flam_rate` | shift(30 ms) | ours:whole (88) | same | 1.39 | 1.39 | 1.00 | 0.00 |
| `flam_rate` | shift(30 ms) | ours:part (232) | same | 6.31 | 6.31 | 1.00 | 0.00 |
| `flam_rate` | shift(30 ms) | sm (106) | same | 0 | 0 | 1.00 | 0.00 |
| `flam_rate_1_5ms` | lane-less, double(3 ms) | ours:whole (88) | up | 0.0245 | 50 | 1.00 | 0.00 |
| `flam_rate_1_5ms` | lane-less, double(3 ms) | ours:part (232) | up | 3.13 | 52.2 | 1.00 | 0.00 |
| `flam_rate_1_5ms` | lane-less, double(3 ms) | sm (106) | up | 0 | 50 | 1.00 | 0.00 |
| `flam_rate_5_10ms` | lane-less, double(7 ms) | ours:whole (88) | up | 0.0377 | 50 | 1.00 | 0.00 |
| `flam_rate_5_10ms` | lane-less, double(7 ms) | ours:part (232) | up | 2.05 | 48 | 1.00 | 0.00 |
| `flam_rate_5_10ms` | lane-less, double(7 ms) | sm (106) | up | 0 | 50 | 1.00 | 0.00 |
| `flam_rate_10_20ms` | lane-less, double(15 ms) | ours:whole (88) | up | 0.242 | 50.4 | 1.00 | 0.00 |
| `flam_rate_10_20ms` | lane-less, double(15 ms) | ours:part (232) | up | 0.707 | 46.4 | 1.00 | 0.00 |
| `flam_rate_10_20ms` | lane-less, double(15 ms) | sm (106) | up | 0 | 50 | 1.00 | 0.00 |
| `flam_rate_20_35ms` | lane-less, double(30 ms) | ours:whole (88) | up | 1.08 | 50.4 | 1.00 | 0.00 |
| `flam_rate_20_35ms` | lane-less, double(30 ms) | ours:part (232) | up | 0.494 | 46.9 | 1.00 | 0.00 |
| `flam_rate_20_35ms` | lane-less, double(30 ms) | sm (106) | up | 0 | 50 | 1.00 | 0.00 |
| `gap_violations_per_min` | double(20 ms) | ours:whole (88) | up | 6.75 | 195 | 1.00 | 0.00 |
| `gap_violations_per_min` | double(20 ms) | ours:part (232) | up | 16.8 | 124 | 1.00 | 0.00 |
| `gap_violations_per_min` | double(20 ms) | sm (106) | up | 0 | 180 | 1.00 | 0.00 |
| `gap_violations_per_min` | cut_holds(10 ms) [holds] | ours:whole (69) | up | 4.13 | 10 | 1.00 | 0.00 |
| `gap_violations_per_min` | cut_holds(10 ms) [holds] | ours:part (179) | up | 16.8 | 23.3 | 0.99 | 0.00 |
| `gap_violations_per_min` | cut_holds(10 ms) [holds] | sm (82) | up | 0 | 21.1 | 1.00 | 0.00 |
| `snap_violations` | double_beats x3 | ours:whole (88) | up | 0 | 79.7 | 1.00 | 0.00 |
| `snap_violations` | double_beats x3 | ours:part (232) | up | 0 | 51.3 | 0.90 | 0.00 |
| `snap_violations` | double_beats x3 | sm (104) | up | 0.958 | 86.4 | 1.00 | 0.00 |
| `snap_violations` | halve_holds x2 [holds] | ours:whole (69) | up | 0 | 1.5 | 0.49 | 0.00 |
| `snap_violations` | halve_holds x2 [holds] | ours:part (179) | up | 0 | 3.01 | 0.36 | 0.00 |
| `snap_violations` | halve_holds x2 [holds] | sm (80) | up | 1.25 | 7.33 | 0.66 | 0.00 |
| `check_rate_short_gap` | double(30 ms) | ours:part (232) | up | 0.309 | 44.8 | 1.00 | 0.00 |
| `check_rate_short_gap` | double(30 ms) | sm (106) | up | 0 | 45.2 | 1.00 | 0.00 |
| `check_rate_note_in_hold` | double() [holds] | ours:part (179) | up | 0 | 4.58 | 0.93 | 0.00 |
| `check_rate_note_in_hold` | double() [holds] | sm (82) | up | 0 | 4.76 | 0.95 | 0.00 |
| `check_rate_lane_overlap` | double(0 ms) | ours:part (232) | up | 0 | 50 | 1.00 | 0.00 |
| `check_rate_lane_overlap` | double(0 ms) | sm (106) | up | 0 | 50 | 1.00 | 0.00 |
| `jack_rate` | fold_lanes(1) | ours:part (232) | up | 4.88 | 14.4 | 0.64 | 0.00 |
| `jack_rate` | fold_lanes(1) | sm (106) | up | 0.292 | 14 | 0.39 | 0.00 |
| `jack_rate` | mirror_lanes | ours:part (232) | same | 4.88 | 4.88 | 1.00 | 0.00 |
| `jack_rate` | mirror_lanes | sm (106) | same | 0.292 | 0.292 | 1.00 | 0.00 |
| `anchor_rate` | anchor_rows | ours:part (232) | up | 2.45 | 6.1 | 0.53 | 0.00 |
| `anchor_rate` | anchor_rows | sm (106) | up | 2.54 | 7.53 | 0.33 | 0.00 |
| `chord_share` | merge_rows(2) | ours:part (232) | up | 0.146 | 0.681 | 1.00 | 0.00 |
| `chord_share` | merge_rows(2) | sm (106) | up | 0.0473 | 0.877 | 1.00 | 0.00 |
| `chord_share` | fold_lanes(1) | ours:part (232) | down | 0.146 | 0 | 0.69 | 0.00 |
| `chord_share` | fold_lanes(1) | sm (106) | down | 0.0473 | 0 | 0.70 | 0.00 |
| `hand_balance` | fold_lanes(half) | ours:part (232) | down | 0.392 | 0 | 0.82 | 0.00 |
| `hand_balance` | fold_lanes(half) | sm (106) | down | 0.864 | 0 | 1.00 | 0.00 |
| `hand_balance` | mirror_lanes | ours:part (232) | same | 0.392 | 0.392 | 1.00 | 0.00 |
| `hand_balance` | mirror_lanes | sm (106) | same | 0.864 | 0.864 | 1.00 | 0.00 |
| `peak_nps` | double() | ours:whole (88) | up | 5.95 | 11.4 | 1.00 | 0.00 |
| `peak_nps` | double() | ours:part (232) | up | 4.01 | 7.69 | 1.00 | 0.00 |
| `peak_nps` | double() | sm (106) | up | 5.11 | 10 | 1.00 | 0.00 |
| `peak_nps` | drop(0.5) | ours:whole (88) | down | 5.95 | 3.77 | 0.94 | 0.00 |
| `peak_nps` | drop(0.5) | ours:part (232) | down | 4.01 | 2.83 | 0.90 | 0.00 |
| `peak_nps` | drop(0.5) | sm (106) | down | 5.11 | 3.43 | 0.79 | 0.00 |
| `density_spike` | burst (8 s, x4) | ours:whole (88) | up | 1.17 | 2.37 | 0.89 | 0.00 |
| `density_spike` | burst (8 s, x4) | ours:part (232) | up | 0.941 | 1.88 | 0.82 | 0.00 |
| `density_spike` | burst (8 s, x4) | sm (106) | up | 0.971 | 2.12 | 0.81 | 0.00 |

**Moved the wrong way, and what was done:**
- `flam_rate` under `jitter(20 ms)` falls on 6 % of our charts: jitter also pulls existing
  flams apart. Jitter is kept as a check on clean charts only (StepMania: never the wrong way).
  `split_chords(10 ms)` became the guard: each chord's notes 10 ms apart, as two stems of one
  beat are measured. It never moves the key the wrong way.
- `anchor_rate`, under the first form of `anchor_rows` (every other row on lane 0), fell on
  13 % of our charts and 6 % of StepMania's. The cause was phase. With short-short-long rhythms,
  successive anchors fall on different lanes, which one fixed lane cannot follow. `anchor_rows`
  now makes every row an anchor that the timing allows, greedily from the left. On single
  notes that is the most anchors the rhythm allows, so the count cannot fall. It no longer
  falls on any chart.
- No key was dropped.

**Corruptions this family adds** (in the module, for tests only; proposed for
`m2m.scorecard.corrupt`):
- `jitter(ms)`: every note gets its own uniform offset; beats are kept;
- `split_chords(ms)`: the k-th note of a row moves k × ms later;
- `double_beats`: a tap at every midpoint beat, with an exact beat (`corrupt.double` gives its
  new notes no beat, so the `beats` need fails);
- `merge_rows(k)`: every k rows start together;
- `fold_lanes(k)`: lane mod k;
- `anchor_rows`: anchors wherever the rhythm allows (above);
- `burst(at_s)`: one 8 s window four times as dense;
- `cut_holds(ms)`: every hold `ms` long.

## Results on the StepMania train songs

Data:
- Ours: the 22 train songs of `tier_h_sm`, profile `v3_layered` (track H's runner, read on
  2026-12-11 at 16:30), 60 s excerpts. Groups:
  - `whole`: the four whole-song tiers, no lanes;
  - `part:<instrument>`: per-part maps with lanes;
  - `piece`: drum-piece maps.

  Values are means over songs with a 95 % bootstrap interval (2000 resamples of songs).
- Humans: the train split of each source, every chart with at least 16 notes, at the tier its
  difficulty name maps to:
  - StepMania: 22 songs, 106 charts;
  - BMS: 32 songs, 169 charts, of them 115 7-key;
  - Clone Hero: 28 songs, 409 charts.

  The human band is the 10th to 90th percentile over charts.
- `bms` is all of BMS's modes; `bms:bms-7k` is the 7-key charts alone. The 14-key charts
  always have two empty lanes (see "For other tracks").

### Hard violations

Share of maps with no hard violation (ours: mean over songs [95 % interval]; humans: share of charts):

| group | easy | normal | hard | expert | all |
|---|---|---|---|---|---|
| ours part:bass | 1.00 [1.00, 1.00] | 0.60 [0.40, 0.80] | 0.45 [0.25, 0.65] | 0.60 [0.40, 0.80] | 0.66 [0.50, 0.81] |
| ours part:drums | 0.05 [0.00, 0.14] | 0.09 [0.00, 0.23] | 0.09 [0.00, 0.23] | 0.45 [0.23, 0.68] | 0.17 [0.08, 0.28] |
| ours part:guitar | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 0.75 [0.25, 1.00] | 1.00 [1.00, 1.00] | 0.94 [0.81, 1.00] |
| ours part:piano | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] |
| ours part:vocals | 1.00 [1.00, 1.00] | 0.33 [0.00, 0.67] | 0.33 [0.00, 0.67] | 0.89 [0.67, 1.00] | 0.61 [0.39, 0.78] |
| sm | 0.95 | 1.00 | 1.00 | 1.00 | 0.98 |
| bms | 0.95 | 0.85 | 0.79 | 0.78 | 0.85 |
| bms:bms-7k | 1.00 | 1.00 | 1.00 | 0.91 | 0.97 |
| ch | 0.20 | 0.39 | 0.89 | 0.90 | 0.62 |

Share of maps with at least one violation of each kind:

| group | maps | lane_overlap | note_in_hold | short_hold | over_6_keys | empty_lanes |
|---|---|---|---|---|---|---|
| ours part:bass | 80 | 0.00 | 0.00 | 0.00 | 0.00 | 0.34 |
| ours part:drums | 88 | 0.00 | 0.00 | 0.00 | 0.00 | 0.83 |
| ours part:guitar | 16 | 0.00 | 0.00 | 0.00 | 0.00 | 0.06 |
| ours part:piano | 32 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| ours part:vocals | 35 | 0.00 | 0.00 | 0.00 | 0.00 | 0.37 |
| sm | 106 | 0.00 | 0.00 | 0.00 | 0.00 | 0.02 |
| bms | 169 | 0.00 | 0.00 | 0.00 | 0.02 | 0.14 |
| bms:bms-7k | 115 | 0.00 | 0.00 | 0.00 | 0.03 | 0.00 |
| ch | 409 | 0.00 | 0.00 | 0.00 | 0.00 | 0.38 |

### Flams

**`flam_rate`** (flammed notes per 100 notes). Ours: mean over songs [95 % interval]; humans: 10th to 90th percentile over charts.

| who | easy | normal | hard | expert |
|---|---|---|---|---|
| ours whole | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 5.55 [3.59, 7.87] |
| ours part:bass | 0.00 [0.00, 0.00] | 0.93 [0.24, 1.75] | 0.87 [0.32, 1.54] | 0.98 [0.52, 1.55] |
| ours part:drums | 0.00 [0.00, 0.00] | 17.93 [13.49, 22.34] | 19.52 [15.59, 23.53] | 19.29 [16.05, 22.69] |
| ours part:guitar | 0.00 [0.00, 0.00] | 2.73 [0.52, 5.88] | 2.50 [0.52, 4.48] | 5.35 [0.32, 11.34] |
| ours part:piano | 0.00 [0.00, 0.00] | 0.68 [0.24, 1.18] | 0.50 [0.15, 0.85] | 3.72 [1.69, 6.12] |
| ours part:vocals | 0.00 [0.00, 0.00] | 1.88 [0.00, 3.77] | 2.39 [0.43, 4.38] | 6.72 [3.49, 10.21] |
| ours piece | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.01 [0.00, 0.02] |
| sm | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 0.00 |
| bms | 0.00 to 0.00 | 0.00 to 1.57 | 0.00 to 2.37 | 0.00 to 5.01 |
| bms:bms-7k | 0.00 to 0.50 | 0.00 to 1.73 | 0.00 to 2.10 | 0.00 to 5.14 |
| ch | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 0.00 |

The flam gaps (1 to 35 ms), pooled over all charts of a group:

| group | flams | notes | per 100 notes | gap p10 / p50 / p90 ms | share at 1-5 / 5-10 / 10-20 / 20-35 ms | on one beat |
|---|---|---|---|---|---|---|
| ours whole | 595 | 15924 | 3.74 | 13.0 / 26.5 / 33.8 | 0.01 / 0.03 / 0.19 / 0.77 | 0.00 |
| ours part:bass | 83 | 5564 | 1.49 | 1.3 / 8.8 / 21.9 | 0.42 / 0.24 / 0.18 / 0.16 | 0.88 |
| ours part:drums | 2929 | 14849 | 19.73 | 1.3 / 4.2 / 9.5 | 0.57 / 0.35 / 0.07 / 0.01 | 0.98 |
| ours part:guitar | 158 | 2538 | 6.23 | 11.6 / 23.2 / 34.6 | 0.01 / 0.00 / 0.30 / 0.70 | 0.54 |
| ours part:piano | 105 | 4499 | 2.33 | 11.6 / 23.6 / 32.0 | 0.00 / 0.00 / 0.17 / 0.83 | 0.36 |
| ours part:vocals | 125 | 1654 | 7.56 | 3.1 / 12.9 / 27.5 | 0.25 / 0.18 / 0.30 / 0.28 | 0.66 |
| ours piece | 1 | 16304 | 0.01 | 33.6 / 33.6 / 33.6 | 0.00 / 0.00 / 0.00 / 1.00 | 0.00 |
| sm | 0 | 19854 | 0 | – | – | – |
| bms | 640 | 67462 | 0.95 | 7.7 / 15.6 / 30.9 | 0.00 / 0.44 / 0.18 / 0.38 | 0.00 |
| bms:bms-7k | 545 | 46080 | 1.18 | 8.3 / 15.6 / 29.4 | 0.00 / 0.48 / 0.17 / 0.36 | 0.00 |
| ch | 0 | 70834 | 0 | – | – | – |

### Gaps and snaps

**`gap_violations_per_min`** (per minute of the song). Ours: mean over songs [95 % interval]; humans: 10th to 90th percentile over charts.

| who | easy | normal | hard | expert |
|---|---|---|---|---|
| ours whole | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 27.00 [13.32, 46.36] |
| ours part:bass | 0.40 [0.10, 0.75] | 1.35 [0.40, 2.60] | 8.40 [3.55, 14.30] | 13.15 [6.35, 21.15] |
| ours part:drums | 0.00 [0.00, 0.00] | 22.59 [16.22, 29.32] | 39.41 [27.68, 52.60] | 70.41 [51.50, 92.18] |
| ours part:guitar | 0.50 [0.00, 1.00] | 5.50 [1.25, 11.25] | 8.50 [1.75, 18.25] | 31.00 [3.00, 76.75] |
| ours part:piano | 1.12 [0.25, 2.38] | 1.62 [0.75, 2.50] | 5.25 [2.50, 8.38] | 15.38 [8.75, 23.00] |
| ours part:vocals | 0.12 [0.00, 0.38] | 1.44 [0.00, 3.67] | 4.11 [0.11, 11.44] | 12.11 [3.00, 26.45] |
| ours piece | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.01 [0.00, 0.03] |
| sm | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 0.00 |
| bms | 0.00 to 0.00 | 0.00 to 3.00 | 0.00 to 10.00 | 0.00 to 20.00 |
| bms:bms-7k | 0.00 to 0.70 | 0.00 to 3.50 | 0.00 to 7.80 | 0.00 to 24.50 |
| ch | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 0.00 |

**`snap_violations`** (per 100 notes, the tier's own limits). Ours: mean over songs [95 % interval]; humans: 10th to 90th percentile over charts.

| who | easy | normal | hard | expert |
|---|---|---|---|---|
| ours whole | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| ours part:bass | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| ours part:drums | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| ours part:guitar | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| ours part:piano | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| ours part:vocals | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| ours piece | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] |
| sm | 0.00 to 2.62 | 0.00 to 0.65 | 0.00 to 0.00 | 0.00 to 0.00 |
| bms | 0.00 to 8.53 | 0.00 to 5.68 | 0.00 to 0.53 | 0.00 to 0.00 |
| bms:bms-7k | 0.00 to 8.56 | 0.00 to 4.73 | 0.00 to 0.63 | 0.00 to 0.00 |
| ch | 0.00 to 3.55 | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 0.00 |

The export's checks are rare on every chart:
- `lane_overlap` and `note_in_hold` are 0 everywhere;
- `short_gap` (60 ms, same lane) is 0 on every human chart and appears only on our expert
  parts:

**`check_rate_short_gap`** (per 100 notes). Ours: mean over songs [95 % interval]; humans: 10th to 90th percentile over charts.

| who | easy | normal | hard | expert |
|---|---|---|---|---|
| ours part:bass | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 1.47 [0.76, 2.19] |
| ours part:drums | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.66 [0.20, 1.22] |
| ours part:guitar | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.15 [0.00, 0.46] | 1.16 [0.00, 2.60] |
| ours part:piano | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 1.84 [0.74, 3.00] |
| ours part:vocals | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.88 [0.14, 1.76] |
| sm | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 0.00 |
| bms | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 0.00 |
| bms:bms-7k | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 0.00 |
| ch | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 0.00 |
| ch:ch-bass | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 0.00 |
| ch:ch-drums | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 0.00 |
| ch:ch-guitar | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 0.00 |
| ch:ch-keys | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 0.00 |

### Lane patterns

**`jack_rate`** (per 100 notes). Ours: mean over songs [95 % interval]; humans: 10th to 90th percentile over charts.

| who | easy | normal | hard | expert |
|---|---|---|---|---|
| ours part:bass | 0.32 [0.00, 0.88] | 0.34 [0.00, 0.86] | 4.92 [2.69, 7.72] | 15.38 [12.02, 18.63] |
| ours part:drums | 0.08 [0.00, 0.23] | 0.05 [0.00, 0.14] | 2.31 [1.15, 3.59] | 14.85 [10.10, 20.05] |
| ours part:guitar | 0.85 [0.00, 2.54] | 1.69 [0.00, 5.08] | 6.67 [1.04, 13.74] | 12.97 [5.05, 21.21] |
| ours part:piano | 0.00 [0.00, 0.00] | 0.17 [0.00, 0.50] | 2.91 [1.35, 4.86] | 14.95 [10.38, 19.14] |
| ours part:vocals | 0.00 [0.00, 0.00] | 0.30 [0.00, 0.91] | 2.40 [0.30, 5.10] | 8.35 [4.71, 12.49] |
| sm | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 0.22 | 0.00 to 4.76 |
| bms | 0.00 to 0.00 | 0.00 to 1.16 | 0.00 to 2.21 | 0.00 to 7.63 |
| bms:bms-7k | 0.00 to 0.00 | 0.00 to 1.53 | 0.00 to 4.61 | 0.00 to 7.50 |
| ch | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 4.80 | 0.00 to 32.25 |
| ch:ch-bass | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 0.17 | 0.00 to 7.39 |
| ch:ch-drums | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 4.67 | 0.00 to 20.43 |
| ch:ch-guitar | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 9.32 | 0.00 to 40.98 |
| ch:ch-keys | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 0.00 |

**`anchor_rate`** (per 100 notes). Ours: mean over songs [95 % interval]; humans: 10th to 90th percentile over charts.

| who | easy | normal | hard | expert |
|---|---|---|---|---|
| ours part:bass | 0.00 [0.00, 0.00] | 0.08 [0.00, 0.21] | 0.30 [0.02, 0.65] | 0.95 [0.32, 1.66] |
| ours part:drums | 0.00 [0.00, 0.00] | 1.50 [0.88, 2.21] | 5.26 [3.39, 7.41] | 12.24 [10.04, 14.38] |
| ours part:guitar | 0.00 [0.00, 0.00] | 0.42 [0.00, 1.27] | 2.11 [0.00, 5.93] | 6.77 [1.27, 14.07] |
| ours part:piano | 0.00 [0.00, 0.00] | 0.07 [0.00, 0.21] | 0.93 [0.29, 1.67] | 6.12 [3.61, 8.72] |
| ours part:vocals | 0.00 [0.00, 0.00] | 0.08 [0.00, 0.23] | 0.45 [0.00, 1.05] | 2.77 [0.29, 6.07] |
| sm | 0.00 to 0.00 | 0.00 to 3.83 | 0.00 to 7.73 | 1.22 to 13.28 |
| bms | 0.00 to 0.64 | 0.00 to 3.43 | 0.00 to 9.75 | 0.00 to 18.43 |
| bms:bms-7k | 0.00 to 1.28 | 0.00 to 2.08 | 0.10 to 10.30 | 0.42 to 18.42 |
| ch | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 4.26 |
| ch:ch-bass | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 0.96 |
| ch:ch-drums | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 0.08 | 0.00 to 6.35 |
| ch:ch-guitar | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 3.56 |
| ch:ch-keys | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 0.00 |

**`chord_share`** (share of rows). Ours: mean over songs [95 % interval]; humans: 10th to 90th percentile over charts.

| who | easy | normal | hard | expert |
|---|---|---|---|---|
| ours part:bass | 0.00 [0.00, 0.00] | 0.14 [0.06, 0.24] | 0.12 [0.05, 0.21] | 0.10 [0.05, 0.17] |
| ours part:drums | 0.00 [0.00, 0.00] | 0.06 [0.03, 0.08] | 0.08 [0.05, 0.11] | 0.10 [0.07, 0.13] |
| ours part:guitar | 0.00 [0.00, 0.00] | 0.53 [0.37, 0.67] | 0.50 [0.31, 0.63] | 0.43 [0.27, 0.56] |
| ours part:piano | 0.00 [0.00, 0.00] | 0.57 [0.51, 0.64] | 0.53 [0.46, 0.59] | 0.48 [0.40, 0.55] |
| ours part:vocals | 0.00 [0.00, 0.00] | 0.12 [0.03, 0.24] | 0.11 [0.04, 0.20] | 0.11 [0.05, 0.20] |
| sm | 0.00 to 0.16 | 0.00 to 0.11 | 0.00 to 0.09 | 0.00 to 0.07 |
| bms | 0.00 to 0.12 | 0.03 to 0.31 | 0.10 to 0.42 | 0.25 to 0.62 |
| bms:bms-7k | 0.01 to 0.13 | 0.03 to 0.33 | 0.09 to 0.39 | 0.25 to 0.61 |
| ch | 0.00 to 0.36 | 0.00 to 0.83 | 0.00 to 0.73 | 0.00 to 0.67 |
| ch:ch-bass | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 0.00 | 0.00 to 0.00 |
| ch:ch-drums | 0.00 to 0.48 | 0.32 to 0.86 | 0.26 to 0.64 | 0.23 to 0.67 |
| ch:ch-guitar | 0.00 to 0.00 | 0.05 to 0.85 | 0.03 to 0.84 | 0.02 to 0.82 |
| ch:ch-keys | 0.00 to 0.00 | 0.00 to 0.92 | 0.00 to 0.93 | 0.00 to 0.91 |

**`hand_balance`** (1 is even). Ours: mean over songs [95 % interval]; humans: 10th to 90th percentile over charts.

| who | easy | normal | hard | expert |
|---|---|---|---|---|
| ours part:bass | 0.39 [0.27, 0.52] | 0.54 [0.45, 0.63] | 0.46 [0.33, 0.58] | 0.45 [0.33, 0.55] |
| ours part:drums | 0.12 [0.04, 0.23] | 0.11 [0.04, 0.19] | 0.12 [0.05, 0.20] | 0.19 [0.11, 0.27] |
| ours part:guitar | 0.49 [0.39, 0.64] | 0.66 [0.59, 0.72] | 0.51 [0.41, 0.64] | 0.56 [0.34, 0.74] |
| ours part:piano | 0.52 [0.33, 0.67] | 0.81 [0.76, 0.86] | 0.76 [0.69, 0.82] | 0.75 [0.69, 0.82] |
| ours part:vocals | 0.25 [0.07, 0.44] | 0.46 [0.27, 0.63] | 0.43 [0.28, 0.55] | 0.63 [0.51, 0.77] |
| sm | 0.65 to 0.90 | 0.83 to 0.93 | 0.88 to 0.95 | 0.87 to 0.96 |
| bms | 0.58 to 0.86 | 0.70 to 0.91 | 0.74 to 0.91 | 0.77 to 0.93 |
| bms:bms-7k | 0.57 to 0.85 | 0.73 to 0.90 | 0.81 to 0.92 | 0.82 to 0.92 |
| ch | 0.00 to 0.52 | 0.16 to 0.75 | 0.19 to 0.85 | 0.18 to 0.86 |
| ch:ch-bass | 0.00 to 0.25 | 0.21 to 0.78 | 0.37 to 0.85 | 0.37 to 0.87 |
| ch:ch-drums | 0.06 to 0.56 | 0.05 to 0.68 | 0.04 to 0.66 | 0.07 to 0.64 |
| ch:ch-guitar | 0.00 to 0.28 | 0.24 to 0.78 | 0.36 to 0.84 | 0.42 to 0.81 |
| ch:ch-keys | 0.00 to 0.46 | 0.50 to 0.79 | 0.50 to 0.88 | 0.50 to 0.89 |

### Density

**`peak_nps`** (onsets per second). Ours: mean over songs [95 % interval]; humans: 10th to 90th percentile over charts.

| who | easy | normal | hard | expert |
|---|---|---|---|---|
| ours whole | 2.48 [2.30, 2.68] | 3.66 [3.43, 3.89] | 6.16 [5.55, 6.75] | 11.50 [10.16, 12.68] |
| ours part:bass | 1.68 [1.38, 1.98] | 1.98 [1.65, 2.30] | 2.95 [2.45, 3.45] | 4.95 [4.25, 5.60] |
| ours part:drums | 2.40 [2.24, 2.57] | 3.25 [2.91, 3.55] | 4.89 [4.23, 5.50] | 8.93 [7.89, 10.05] |
| ours part:guitar | 2.25 [1.00, 3.50] | 3.00 [1.75, 4.00] | 4.88 [2.38, 7.50] | 6.88 [3.38, 11.00] |
| ours part:piano | 2.19 [1.75, 2.62] | 2.62 [2.12, 3.12] | 4.25 [3.37, 5.25] | 8.75 [7.06, 10.38] |
| ours part:vocals | 1.19 [0.87, 1.50] | 1.56 [0.94, 2.38] | 2.06 [1.17, 3.06] | 4.22 [3.22, 5.39] |
| ours piece | 1.70 [1.50, 1.90] | 1.99 [1.72, 2.27] | 2.69 [2.30, 3.14] | 4.49 [3.92, 5.10] |
| sm | 1.00 to 3.00 | 2.50 to 7.00 | 5.00 to 9.40 | 6.00 to 12.30 |
| bms | 1.50 to 5.00 | 3.00 to 10.00 | 5.85 to 12.50 | 5.50 to 14.00 |
| bms:bms-7k | 1.50 to 5.00 | 3.25 to 8.50 | 7.00 to 12.50 | 6.25 to 14.35 |
| ch | 1.50 to 3.00 | 2.00 to 4.50 | 3.00 to 6.00 | 3.50 to 8.50 |

**`density_spike`** (onsets per second). Ours: mean over songs [95 % interval]; humans: 10th to 90th percentile over charts.

| who | easy | normal | hard | expert |
|---|---|---|---|---|
| ours whole | 0.77 [0.67, 0.88] | 0.93 [0.84, 1.00] | 1.20 [1.10, 1.30] | 1.78 [1.61, 1.97] |
| ours part:bass | 0.61 [0.53, 0.71] | 0.68 [0.58, 0.78] | 0.88 [0.79, 0.96] | 1.11 [1.01, 1.22] |
| ours part:drums | 0.68 [0.58, 0.77] | 0.86 [0.77, 0.95] | 1.05 [0.96, 1.14] | 1.49 [1.31, 1.66] |
| ours part:guitar | 0.75 [0.50, 1.00] | 0.82 [0.62, 1.00] | 1.12 [0.62, 1.75] | 1.24 [0.74, 1.75] |
| ours part:piano | 0.69 [0.50, 0.88] | 0.73 [0.59, 0.88] | 0.88 [0.75, 1.00] | 1.52 [1.27, 1.77] |
| ours part:vocals | 0.52 [0.50, 0.57] | 0.59 [0.50, 0.71] | 0.72 [0.54, 0.92] | 1.14 [0.91, 1.43] |
| ours piece | 0.55 [0.50, 0.61] | 0.62 [0.57, 0.67] | 0.71 [0.65, 0.77] | 0.90 [0.81, 0.99] |
| sm | 0.50 to 1.00 | 0.50 to 1.05 | 1.00 to 1.50 | 1.00 to 2.20 |
| bms | 0.50 to 1.00 | 0.50 to 1.50 | 1.00 to 2.50 | 1.00 to 2.50 |
| bms:bms-7k | 0.50 to 1.00 | 0.82 to 1.50 | 1.00 to 2.43 | 1.00 to 2.50 |
| ch | 0.50 to 0.50 | 0.50 to 1.00 | 0.50 to 1.00 | 0.50 to 1.50 |

### Share of our maps inside the human band

All tiers together: each map of ours against its own tier's band. A band of [0, 0] counts a
value of 0 as inside.

| our group | source | jack_rate | anchor_rate | chord_share | hand_balance | peak_nps | density_spike | flam_rate |
|---|---|---|---|---|---|---|---|---|
| whole | sm | – | – | – | – | 0.83 | 0.97 | 0.76 |
| whole | bms:bms-7k | – | – | – | – | 0.72 | 0.97 | 0.89 |
| whole | ch | – | – | – | – | 0.65 | 0.59 | 0.76 |
| part:bass | sm | 0.54 | 0.82 | 0.71 | 0.05 | 0.44 | 0.91 | 0.69 |
| part:bass | bms:bms-7k | 0.62 | 0.65 | 0.23 | 0.11 | 0.23 | 0.75 | 0.90 |
| part:bass | ch | 0.82 | 0.90 | 0.99 | 0.72 | 0.68 | 0.93 | 0.69 |
| part:drums | sm | 0.59 | 0.80 | 0.72 | 0.01 | 0.82 | 0.98 | 0.27 |
| part:drums | bms:bms-7k | 0.77 | 0.83 | 0.22 | 0.01 | 0.62 | 0.91 | 0.30 |
| part:drums | ch | 0.92 | 0.41 | 1.00 | 0.45 | 0.80 | 0.72 | 0.27 |
| part:guitar | sm | 0.50 | 0.81 | 0.25 | 0.00 | 0.50 | 0.81 | 0.44 |
| part:guitar | bms:bms-7k | 0.56 | 0.81 | 0.31 | 0.13 | 0.50 | 0.75 | 0.62 |
| part:guitar | ch | 0.75 | 0.69 | 1.00 | 0.93 | 0.56 | 0.75 | 0.44 |
| part:piano | sm | 0.56 | 0.97 | 0.25 | 0.25 | 0.72 | 0.94 | 0.53 |
| part:piano | bms:bms-7k | 0.72 | 0.88 | 0.25 | 0.47 | 0.50 | 0.78 | 0.91 |
| part:piano | ch | 0.94 | 0.66 | 1.00 | 0.56 | 0.72 | 0.81 | 0.53 |
| part:vocals | sm | 0.66 | 0.83 | 0.71 | 0.00 | 0.26 | 0.79 | 0.60 |
| part:vocals | bms:bms-7k | 0.83 | 0.66 | 0.26 | 0.06 | 0.18 | 0.59 | 0.66 |
| part:vocals | ch | 0.91 | 0.86 | 1.00 | 0.75 | 0.47 | 0.85 | 0.60 |
| piece | sm | – | – | – | – | 0.39 | 0.71 | 1.00 |
| piece | bms:bms-7k | – | – | – | – | 0.25 | 0.54 | 1.00 |
| piece | ch | – | – | – | – | 0.52 | 0.90 | 1.00 |

## For the track H agent: proposed changes to the core

1. **`m2m.scorecard.corrupt`:** add the eight corruptions above.
2. **`core.Notes.holds`** is `end > start`, so a zero-length hold (`end == start`) is a tap
   there. This module counts every note with an end as a hold (`is_hold`: `end >= 0`), so a
   degenerate hold counts as a short hold. Either keep the two apart on purpose, or make
   `holds` `end >= 0`.
3. **Human end beats.** `human.json` carries no end beat, so `from_human` sets `end_beat`
   None. A hold's length in beats then comes from samples, with a tolerance. The readers know
   the end beat; a format 0.3 field `end_beat` would make the snap hold limits exact on human
   charts.
4. **Bands per source and mode.** The runner should band BMS lane keys on `bms-7k` alone, or
   per mode. The 14-key charts have 18 lanes, and lanes 8 and 17 (the free-zone channels 17 and
   27) are empty on all 22 of them; 3 have one more empty lane.

## For other tracks (through the track H agent)

1. **Drum flams (tracks C, G and S).** 98 % of the flams in our drum maps are two notes of one
   beat, kick with hi-hat or kick with snare. The `split` profile's `timing_source: stem_band`
   times each drum class in its own band, so the two land apart, 92 % of them under 10 ms. A player hears one chord and sees two notes a few ms apart, which the RC's 35 ms rule
   would reject. Invariant 2 forbids the selector to move a time. So the choice is in the
   exporter, which may quantise (invariant 4): give the notes of one beat in one part one
   sample (`time_basis: grid` for chords, or the chord's earliest measured sample). This is a
   question for the coordinator, not a fix made here.
2. **Empty lanes (track C, split).**
   - The `drum_kit` scheme gives the tom a lane of its own, and toms are absent from 58 of 88
     excerpts.
   - `pitch_rank` with 5 lanes leaves the top lane empty on 19 of 40 bass maps.

   On a keyboard an empty lane is a dead key; osu!'s rules reject the map. Clone Hero's lower
   difficulties also leave frets unused, by design. Whether to fold an unused lane is a design
   question for the human.
3. **Whole-song expert flams (track C).** They come from adjacent grid positions, 71 % of them
   from two stems: at the scaled tempo, 1/8, 1/12 and 1/24 of a beat apart. 77 % are 20 to
   35 ms apart. The lower tiers have none.

## Open questions and limits

- **Excerpts.** All sets are 60 s excerpts, which inflates empty lanes on human charts and on
  ours alike. A full song would show fewer.
- **Thresholds that are our own.** The 1 ms chord window, the anchor counting rule, the 8 s
  balance window and the hand split at the middle lane are not published thresholds. They are
  bands, compared like with like.
- **Readings of the RC.** The RC's per-difficulty limits are guidelines, read here as counts.
  StepMania, BMS and Clone Hero charts break the easy limits routinely, so `snap_violations`
  measures closeness to osu!'s ladder, not playability as such.
- **No osu! band yet.** osu!mania 4K is the game whose criteria these are. When the human's
  osu! set is in, its band is the most relevant, and this family needs no change: osu! has no
  beats, so `snap_violations` is skipped there.
