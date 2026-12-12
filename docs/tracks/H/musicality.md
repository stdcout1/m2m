# The scorecard's musicality family (track H, sub-agent report)

Track H's scorecard, family 5 (`docs/tracks/H/scorecard.md`): does the chart follow the music,
and is it consistent? 2026-12-11, branch `track-h-sc-musicality`.

- Module: `src/m2m/scorecard/musicality.py`, family `musicality`, version 0.1.0.
- Tests: `tests/test_scorecard_musicality.py`. Synthetic tests always run; real-song tests skip
  when the data is absent.
- Scripts:
  - `scripts/track_h/musicality_corruptions.py`: every key under every corruption;
  - `scripts/track_h/musicality_table.py`: our charts against the human bands, and the cost;
  - `scripts/track_h/musicality_common.py`: loading, with a retry on a JSON error.
- Outputs: `shared/cache/track_h/track-h-sc-musicality/`.

## In short

1. **Eleven plan keys, seven metrics.** Each key has the direction and reference letter the plan
   gives it. Two `info` keys sit beside the checks, holding the shares (`supported_notes_share`,
   `subset_consistency_share`).
2. **Corruption tests.** Every key falls the right way under the corruptions that guard it, on
   a synthetic song and on 22 StepMania songs.
   - Two keys move the wrong way under a loop: `repeat_consistency` (the known fault) and
     `loop_rate`'s own band score.
   - `close_repeat_agreement` moves either way under a loop.
   - All three get one guard: flag the key when our chart's `loop_rate` is above the human
     band's 90th percentile for the tier. Of the rows a loop improved, it flags 100 % for
     `repeat_consistency`, 96 % for `close_repeat_agreement` and 93 % for `loop_rate`, with no
     false flags on unlooped charts.
3. **Our charts against the human bands (StepMania, train split):**
   - Our charts follow the mix's loudness as human charts do: `loudness_corr` 0.33 to 0.49,
     inside the band for 55 to 91 % of songs.
   - They leave longer loud stretches uncharted than humans do from normal up:
     `coverage_gap_s` 1.0 to 1.8 s, against band tops of 0.8 to 1.3 s.
   - They are far less repetitive: `loop_rate` 0.10 to 0.49, against a band of 0.46 to 0.91;
     BMS and Clone Hero agree. Human charts use one or two intervals for most notes. Ours
     spread over seven or more intervals, and 12 % of our expert intervals are triplets,
     against 1 % of theirs.
4. **`notes_in_silence` is 0 for every chart on every set**, ours and human. These 60 s
   excerpts hold almost no near-silent audio. The key is a fault detector, and its corruption
   test runs on a Clone Hero song that has silence.
5. **Cost.** The whole family takes 1.45 s per StepMania song and 2.35 s per BMS song. That
   covers 12 charts of ours and 5 human charts, with the audio loaded and measured once
   (0.31 s of it).

## The keys

**Reference letters** (the plan's): X exact truth, H a human chart, B the human band, S our own
analysis, I intrinsic. **Our analysis** means our tempo map, bar grid, sections, repeat clusters
or intensity.

| key | kind | ref | dir | measured from | guarded by |
|---|---|---|---|---|---|
| `coverage_gap_s` | chart | I | down, headline | the audio alone | drop, into_silence, reverse_density |
| `notes_in_silence` | chart | I | down, headline | the audio alone | into_silence |
| `loudness_corr` | chart | I | up | the audio; windows are our bars where we have a tempo map (2 s otherwise), the same for ours and the human charts | reverse_density, loop_bar, into_silence, drop |
| `loop_rate` | chart | B | band, guarded | the chart; beats from our grid where we have one, else the chart's own | loop_bar (one-sided guard) |
| `repeat_consistency` | chart | S | up, guarded | our repeat clusters and grid | drop, reverse_density, into_silence; loop_bar raises it (guard) |
| `close_repeat_agreement` | pair | H, on our clusters | up, guarded | the human chart, on our repeat clusters and grid | drop, reverse_density, into_silence |
| `pacing_corr` | chart | S | up | our sections' intensity | loop_bar, reverse_density, into_silence |
| `downbeat_coverage` | chart | S | band | our bar grid | drop, into_silence, reverse_density, loop_bar |
| `layer_purity` | chart | I | band (no band exists: below) | our notes' stems | a local shuffle of the parts; double |
| `supported_notes` (+ `_share`) | chart | I | check | our events' confidence | double, into_silence, shift |
| `subset_consistency` (+ `_share`) | ladder | I | check | our tiers | swap_tiers |

**Self-referential (S).** Three keys rest on our own analysis: `repeat_consistency`,
`pacing_corr` and `downbeat_coverage`. `close_repeat_agreement` judges against a human chart,
but only inside our repeat clusters.

**Measured from the audio alone:** `coverage_gap_s` and `notes_in_silence`. `loudness_corr` is
audio against the chart. Only its windows come from our bar grid, and on a song without our
tempo map it uses 2 s windows.

**Our tempo map in `loop_rate`.** It supplies the beat unit for the intervals, the same for both
charts of a song. On Clone Hero, which has no run of ours, the chart's own beats replace it.

### The mix's level (shared by the audio keys)

1. **K-weighting.** The canonical audio's mono mixdown is K-weighted (ITU-R BS.1770-4: a high
   shelf, then a high pass). The coefficients are designed per sample rate with libebur128's
   constants (MIT, Copyright (c) 2011 Jan Kokemüller): a bilinear transform of the analog
   prototypes behind the standard's table. At 48 kHz they reproduce the standard's table to
   1e-9, and a test checks it.
2. **Block power.** The mean power is taken in 10 ms blocks.
3. **Momentary loudness.** Per block, BS.1770's 400 ms window, from 100 ms before the block to
   300 ms after it. A note's value then covers the sound it starts.
4. **Integrated loudness.** BS.1770-4's gated value: 400 ms blocks at 75 % overlap, absolute
   gate −70 LUFS, relative gate −10 LU.
5. **Loud.** A block is loud when its momentary loudness is above its median over the audio
   (the plan's "above its median level").
6. **Near silent.** A block is near silent when its momentary loudness is more than 30 LU under
   the integrated loudness, or under −70 LUFS. The next section justifies the 30 LU.
7. **Cost.** All of it is computed once per song and cached in `Song.extra`.

### Near silent: why 30 LU

Measured on every human chart of the three sets:

| set | songs | human notes | quietest human note, relative to the song's integrated loudness | notes under −20 / −25 / −30 LU | songs with any near-silent audio at −20 / −30 LU |
|---|---|---|---|---|---|
| tier_h_sm | 33 | 29,225 | −18.3 LU (5th percentile of charts' quietest: −9.9) | 0 / 0 / 0 | 2 / 0 |
| tier_h_bms | 51 | 105,213 | −19.4 LU (−14.7) | 0 / 0 / 0 | 4 / 2 |
| tier_h_ch | 40 | 104,996 | −14.7 LU (−11.0) | 0 / 0 / 0 | 7 / 4 |

- **The margin.** No human note sits more than 19.4 LU under its song's loudness. At 30 LU the
  margin is 10 LU.
- **The standard.** 30 LU is also 10 LU past EBU Tech 3342's −20 LU relative gate, the line
  below which material no longer counts toward a programme's loudness range.
- **Why not −20 LU.** It would sit 0.6 LU from a real BMS note.
- **Our charts today.** Of our 61,332 StepMania notes (every chart), 7 sit under −20 LU and
  none under −25 LU.

### `coverage_gap_s`

The most loud time (seconds) inside one stretch with no note.

- **Covered time.** A note covers its start; a hold covers its whole length.
- **Stretches** run from the audio's start to the first note, between notes, and from the last
  note to the audio's end.
- **What it measures.** The loud time inside a stretch, not the stretch's length, so a long
  gap over a quiet bridge costs nothing.
- **Direction: down.** The plan names it one of the two faults a listener hears at once.

### `notes_in_silence`

The share of notes whose momentary loudness is near silent. Every note counts, so a chord
counts as several.

### `loudness_corr`

Spearman correlation, over windows, of onsets per second with the mix's loudness (the mean
K-weighted power). Notes within 20 ms of each other are one onset (`m2m.closeness.onsets`), so
lanes and chords do not matter.

**Windows.** Our tempo map's full bars inside the audio where the song has our run, else 2 s
windows. Ours and the human charts of one song use the same windows.

**ChartGenEval's density-energy response.** ChartGenEval is MIT licensed; we follow
JacobLinCool/ChartGenEval at commit 686328524b4f59080f3fd1a53e3c64063a5a8792 (2026-09-23),
`metrics/coupling.py`, `density_energy_response`:
- at least 8 windows;
- None when the loudness's p90 − p10 range is under 5 % of its median.

Departures from it:
- loudness in place of mel power;
- a chart whose onset rate never changes gets 0, not NaN (it follows nothing, and a loop must
  not drop out of the mean);
- no detrended or lagged companions.

### `loop_rate`

ChartGenEval's `repeat_4gram_rate` (same commit, `metrics/common.py`,
`compute_chart_features`): (M − U)/M over the M 4-grams of the token stream, with U of them
distinct.

**Tokens.** Each token is an onset's inter-onset interval in beats, binned as ChartGenEval's
`snap_ioi_bin`: its 13 bins from 1/12 to 4 beats, 18 % relative tolerance, the nearest bin by
relative distance, `short`, `long` or `off` otherwise, and `start` first. Our code keeps their
copyright notice beside the bins.

Departures:
- **No colour or size.** ChartGenEval's tokens also carry Taiko's colour and size folds. Ours
  do not, since our whole-song tiers have one lane and no chords; the token is the interval
  alone.
- **Grid beats, not a single BPM.** Intervals come from grid beats on our tempo map (the next
  item but one) where the song has one, for ours and the human charts alike; ChartGenEval uses
  one BPM per chart. Measured times would not do: they sit up to 12 ms (the lattice's tau) off
  the grid, which at 200 BPM moves a 1/4-beat interval past the bins' 18 %. Without our tempo
  map, the chart's own beats are used (StepMania, BMS, Clone Hero); osu! has none, so None.

### `repeat_consistency`

Stage 6's `metrics.repeat_consistency`, called through an adapter (below): the mean Jaccard of
section-relative note beats between sections of one repeat cluster, over equal-length pairs.

- **Coverage.** On these 60 s excerpts it is defined on only 9 of 22 StepMania songs; the other
  songs' clusters have no equal-length pair.
- **The guard.** See "Guards".

### `close_repeat_agreement` (pair)

For every pair of sections in one repeat cluster of our analysis, compared over their common
length:
- J is that pair's `repeat_consistency` for one chart: the stage-6 function called on the two
  sections alone;
- the key is the mean of 1 − |J_ours − J_human|.

So ours repeats where the human chart repeats, and varies where theirs varies.

**Why two-sided.** The brief's wording is one-sided ("where the human repeats, ours does too").
A one-sided form is 1.0 for any loop, so the two-sided form is used.

**Coverage.** Pairs need not be of equal length, so it is defined on more songs (12 to 16 of 22
per tier) than `repeat_consistency`.

### `pacing_corr`, `downbeat_coverage`, `layer_purity`

These are `m2m.chartmetrics`, called through the adapter.

**`layer_purity` has no band.** The plan gives it `band`, but no human chart on any source
carries a stem per note, so its band is always empty. It is descriptive (see "Proposed core
changes").

### `supported_notes`, `subset_consistency`

These are stage 6's invariant checks: 1 when they hold, 0 when not. The shares sit beside them
as `info` keys.

**`supported_notes`.** Passes when at least 80 % of the notes' events are above the selector's
support threshold (stage 6's warning line).
- Notes are matched to events by sample and stem, so a moved or added note counts as
  unsupported.
- It needs our chart document's events on the Song (see "Proposed core changes").

**`subset_consistency`.** Passes when every easier tier's notes are all in the next harder tier.
A note's identity is its sample and stem.

### The adapter: beats on our grid

`m2m.chartmetrics` and stage 6's metrics take chart documents with exact beats. `_doc` builds
one from the Notes, and `grid_beats` gives each note its beat on our tempo map:

1. **Our notes** keep their own exact beats.
2. **A human chart's notes**, and ours that a corruption moved or added:
   1. *Offset.* A human chart first loses its constant offset from our grid: its notes' median
      residual against our quarter-beat grid. One StepMania song's charter sits 13.6 ms off,
      past the lattice's 12 ms tolerance; without this step none of that chart's notes reached
      our bar lines, and its `downbeat_coverage` read 0.
   2. *Snap.* Each note then takes the beat the lattice would give it (`lattice.Snapper`: the
      coarsest allowed divisor within tau), or its exact off-grid beat when none fits.

This is for scoring only. No chart is written and no time moves; the selector never sees it.

## Corruption results

**Rows.** 22 StepMania train songs (`v3_layered`), every whole-song tier with at least 8
notes: 88 rows per chart key. Pair rows pair each tier with the human charts named for it.

**Cells.** The share of rows where the key got worse / better, and the mean before → after.
- *Worse* means against the key's direction: falls for up, rises for down, fails for check,
  and leaves the human band (or a lower band score) for band.
- The rest of each row's share is unchanged.
- Keys with no band or direction show the means alone.

**Corruptions** (from `m2m.scorecard.corrupt`):
- `loop_bar`: our first full bar from the first note, repeated;
- `into_silence`: half the notes moved to the quietest 10 % of 50 ms frames;
- `drop`: half the notes removed;
- `double`: a second note half way to the next;
- `shift_30ms`: every note 30 ms later;
- `swap_tiers`: easy and expert exchanged.

| key | loop_bar | into_silence | reverse_density | drop | double | shift_30ms | swap_tiers |
|---|---|---|---|---|---|---|---|
| `coverage_gap_s` | 0.25 / 0.59 (1.70 → 1.40) | **0.89** / 0.08 (1.70 → 2.41) | **0.78** / 0.17 (1.70 → 3.12) | **0.91** / 0.00 (1.70 → 2.83) | 0.00 / 0.91 (1.70 → 1.15) | 0.09 / 0.15 | values exchanged |
| `notes_in_silence` | 0 → 0 | 0 → 0 (no silence on these songs; see below) | 0 → 0 | 0 → 0 | 0 → 0 | 0 → 0 | 0 → 0 |
| `loudness_corr` | **0.78** / 0.12 (0.43 → 0.04) | **1.00** / 0.00 (0.43 → −0.25) | **0.78** / 0.22 (0.43 → 0.04) | **0.83** / 0.17 (0.43 → 0.32) | 0.35 / 0.65 (0.43 → 0.44) | 0.36 / 0.58 (0.43 → 0.44) | values exchanged |
| `loop_rate` (band) | 0.11 / **0.77** (0.33 → 0.88); above p90 0 → 0.82 | 0.98 / 0.00 (0.33 → 0.03) | 0.81 / 0.10 | 0.92 / 0.07 | 0.01 / 0.90 (0.33 → 0.57) | unchanged | above p90 0 → 0.05 |
| `repeat_consistency` | 0.22 / **0.69** (0.51 → 0.67) | **0.97** / 0.00 (0.51 → 0.15) | **1.00** / 0.00 (0.51 → 0.04) | **0.97** / 0.03 (0.51 → 0.18) | 0.78 / 0.17 | unchanged | values exchanged |
| `close_repeat_agreement` | 0.42 / 0.32 (0.70 → 0.66) | **0.79** / 0.09 (0.71 → 0.48) | **0.74** / 0.11 (0.70 → 0.48) | **0.78** / 0.10 (0.71 → 0.53) | 0.54 / 0.30 | unchanged | – |
| `pacing_corr` | **0.82** / 0.06 (0.77 → 0.01) | **0.94** / 0.05 (0.77 → −0.29) | **0.88** / 0.09 (0.77 → 0.11) | 0.67 / 0.19 (0.77 → 0.64) | 0.09 / 0.17 | unchanged | values exchanged |
| `downbeat_coverage` (band) | **0.67** / 0.06; above p90 0.08 → 0.50 | **0.97** / 0.03 (0.73 → 0.35) | **0.93** / 0.00 (0.73 → 0.22) | **0.95** / 0.03 (0.73 → 0.37) | 0.05 / 0.24 | unchanged | values exchanged |
| `layer_purity` (no band) | undefined (a loop carries no stems) | 0.79 → 0.75 | 0.79 → 0.78 | 0.79 → 0.80 | 0.79 → 0.50 | unchanged | values exchanged |
| `supported_notes` | **0.91** / 0 | **1.00** / 0 | **1.00** / 0 | 0 / 0 (still 1: dropped notes stay supported) | **1.00** / 0 | **1.00** / 0 | unchanged |
| `subset_consistency` | – | – | – | – | – | – | **1.00** (1 → 0; share 1 → 0.29) |

What the table shows, key by key:

- **Each key falls under its guarding corruptions** (bold), in 67 to 100 % of rows.
- **`coverage_gap_s` improves under `loop_bar` and `double`.** Both add notes where the chart
  had gaps; coverage asks only whether loud music has notes. Loops are left to `loop_rate`,
  `loudness_corr` and `pacing_corr`, and density to the difficulty family.
- **`notes_in_silence`** cannot move on these songs: none of the 22 holds near-silent audio,
  so `into_silence` moves notes into quiet frames that are not silent. Its real-song test
  instead uses a Clone Hero train song (`d7acedeb194d`, 6.4 % near silent) with a human chart:
  0 before, above 0 after.
- **`layer_purity`.** Its corruption is a local one in the test file, every note given a random
  one of the chart's stems: 1.0 → under 0.6 on the synthetic song. `double` (new notes, no
  stem) also lowers it, 0.79 → 0.50.
- **`supported_notes`** drops to 0 whenever notes move or are added, `shift_30ms` included: a
  moved note no longer sits on an event of ours.

### Guards

1. **`repeat_consistency` rises under a loop** (the plan's warning): 69 % of rows, mean 0.51 →
   0.67, and the synthetic test asserts it.
2. **`loop_rate`'s band score also rises under a loop.** Our charts sit far under the human band
   (next section), so a loop moves them toward it: the band score improves in 77 % of rows.
3. **`close_repeat_agreement`** rises in 32 % of rows under a loop: wherever the human chart
   repeats exactly.

**The guard the runner should apply** (`musicality.GUARDS`, rule in `musicality.flagged`):
for a chart of ours, if its `loop_rate` is above the human band's 90th percentile for its tier,
then
- its `repeat_consistency`, `close_repeat_agreement` and `loop_rate` are **flagged**: their
  values are kept and reported, but they are never ranked or scored for that chart;
- the flag is reported beside them.

`loop_rate` is a one-sided limit kept apart from its band score, as ChartGenEval keeps
one-sided limits apart.

How well it works on the 22 songs:

| key | rows | rows a loop made better | of those, flagged | unlooped rows flagged |
|---|---|---|---|---|
| `repeat_consistency` | 36 | 25 | 100 % | 0 % |
| `close_repeat_agreement` | 81 | 26 | 96 % | 0 % |
| `loop_rate` | 88 | 68 | 93 % | 0 % |

**A second rule for comparing profiles.** In a paired comparison of two profiles (`m2m
scorecard --against`), a variant whose `repeat_consistency` rises while its `loop_rate` rises
with its paired interval clear of zero should also be flagged. The per-chart rule misses the
loops that stay under the human 90th percentile (up to 7 % of those a loop improved), while on
the 22 songs a loop raises `loop_rate` by 0.55 on average.

The absence of false flags today rests on our charts sitting far under the human band. A variant
that approaches human repetition would start to meet the line, which is the intent.

## Our charts against the human bands

**Data.**
- `tier_h_sm`: the train split, 22 songs, all with our chart (`v3_layered`).
- `tier_h_bms`: the train split, 32 songs; 4 of them had our chart when this ran, since the
  runner is still adding them.

**Human bands.** The 10th to 90th percentile over the human charts named for the tier (counts in
brackets).
- StepMania's Beginner and Easy both map to easy, hence its 43 easy charts.
- Keys that need our analysis have bands only on songs with our chart.

**Our values.**
- *ours*: the whole-song tier's mean over songs, with the share of songs inside the band;
- *parts*: our per-part maps (drums, bass, guitar, piano, vocals; no drum pieces), pooled over
  parts by tier.

Per-part maps against whole-song bands are a loose comparison: a part rests while the mix
plays. The Clone Hero table below is the fairer reference.

### `coverage_gap_s` (s, down)

| tier | SM band | ours (inside) | parts (inside) | BMS band | ours (inside) | parts (inside) |
|---|---|---|---|---|---|---|
| easy | 0.69 to 3.04 (43) | 2.41 (0.82) | 6.17 (0.18) | 0.90 to 3.58 (21) | 2.49 (1.00) | 5.41 (0.50) |
| normal | 0.37 to 1.27 (20) | 1.84 (0.45) | 6.17 (0.00) | 0.39 to 1.53 (41) | 1.83 (0.25) | 5.09 (0.25) |
| hard | 0.20 to 1.23 (22) | 1.52 (0.64) | 5.23 (0.05) | 0.29 to 1.08 (38) | 1.27 (0.25) | 4.27 (0.25) |
| expert | 0.21 to 0.82 (19) | 1.03 (0.68) | 3.97 (0.00) | 0.20 to 0.60 (51) | 0.69 (0.50) | 3.08 (0.00) |

### `loudness_corr` (up)

| tier | SM band | ours (inside) | parts (inside) | BMS band | ours (inside) | parts (inside) |
|---|---|---|---|---|---|---|
| easy | −0.08 to 0.60 (43) | 0.33 (0.91) | 0.24 (0.95) | 0.08 to 0.55 (21) | 0.26 (1.00) | 0.25 (0.75) |
| normal | −0.01 to 0.70 (20) | 0.43 (0.82) | 0.25 (0.91) | 0.04 to 0.71 (41) | 0.40 (1.00) | 0.29 (1.00) |
| hard | −0.14 to 0.75 (22) | 0.49 (0.86) | 0.28 (0.95) | −0.05 to 0.80 (38) | 0.44 (1.00) | 0.34 (1.00) |
| expert | −0.13 to 0.58 (19) | 0.46 (0.55; the rest above) | 0.29 (0.91) | −0.07 to 0.74 (51) | 0.40 (1.00) | 0.24 (1.00) |

### `loop_rate` (band, guarded)

| tier | SM band | ours (inside) | parts (inside) | BMS band | ours (inside) | parts (inside) |
|---|---|---|---|---|---|---|
| easy | 0.46 to 0.80 (43) | 0.10 (0.00) | 0.13 (0.00) | 0.33 to 0.69 (21) | 0.04 (0.00) | 0.06 (0.00) |
| normal | 0.63 to 0.84 (20) | 0.30 (0.00) | 0.19 (0.00) | 0.48 to 0.78 (41) | 0.19 (0.00) | 0.16 (0.00) |
| hard | 0.57 to 0.91 (22) | 0.42 (0.32) | 0.22 (0.00) | 0.63 to 0.85 (38) | 0.21 (0.25) | 0.16 (0.00) |
| expert | 0.71 to 0.90 (19) | 0.49 (0.09) | 0.35 (0.05) | 0.70 to 0.93 (51) | 0.26 (0.00) | 0.25 (0.00) |

**Why ours is so low.** Token counts on 8 of the StepMania songs (whole-song tiers):
- *Human charts* put most intervals on one or two values: easy 44 % 1 beat and 25 % 2 beats;
  expert 59 % 1/4 and 25 % 1/2.
- *Ours* spread wider: easy has seven intervals between 10 and 19 % each; expert is 38 % 1/4,
  20 % 1/2, and 12 % triplet intervals (1/3, 1/6), against 1 % in the human charts.

Our selection follows the measured onsets; human charters keep a steady rhythm. This is a
finding for selection (track C), not a fault of the key.

### `notes_in_silence` (down)

0 for every chart, ours and human, on both sets (bands 0 to 0).

### `repeat_consistency` (S, up, guarded)

| tier | SM human (snapped) | ours (inside) | parts | BMS ours (2 songs) | BMS parts |
|---|---|---|---|---|---|
| easy | 0.03 to 0.97 (19) | 0.44 (1.00), 9 songs | 0.37 | 0.09 | 0.10 |
| normal | 0.21 to 0.96 (8) | 0.53 (1.00) | 0.38 | 0.12 | 0.11 |
| hard | 0.29 to 0.86 (10) | 0.56 (0.78) | 0.42 | 0.14 | 0.12 |
| expert | 0.30 to 0.97 (7) | 0.50 (0.78) | 0.41 | 0.15 | 0.11 |

### `pacing_corr` (S, up) and `downbeat_coverage` (S, band)

| tier | `pacing_corr` SM band | ours (inside) | parts | `downbeat_coverage` SM band | ours (inside) | parts (inside) |
|---|---|---|---|---|---|---|
| easy | −0.51 to 0.82 (43) | 0.82 (0.45) | 0.57 | 0.54 to 0.97 (43) | 0.62 (0.77) | 0.36 (0.09) |
| normal | 0.08 to 0.89 (20) | 0.83 (0.64) | 0.51 | 0.67 to 0.95 (20) | 0.71 (0.50) | 0.41 (0.05) |
| hard | −0.28 to 0.83 (22) | 0.81 (0.45) | 0.47 | 0.52 to 0.96 (22) | 0.77 (0.68) | 0.43 (0.32) |
| expert | −0.05 to 0.81 (19) | 0.60 (0.64) | 0.38 | 0.74 to 1.00 (19) | 0.82 (0.77) | 0.44 (0.05) |

- **`pacing_corr` sits high by construction.** Our selector reads the same intensity it is
  judged on; the human charts, judged on our intensity, spread from −0.5 to 0.9.
- **On BMS** (4 songs of ours) there is one band for each key, at normal, from 5 human charts:
  - `pacing_corr` 0.02 to 0.71, ours 0.61;
  - `downbeat_coverage` 0.67 to 0.92, ours 0.56.
- **Ours on BMS, easy to expert:** `pacing_corr` 0.54 / 0.61 / 0.64 / 0.52, `downbeat_coverage`
  0.47 / 0.56 / 0.63 / 0.67.

### Pair, ladder and checks

- **`close_repeat_agreement`, paired by name.**
  - StepMania: easy 0.62 (16 songs), normal 0.73 (14), hard 0.78 (16), expert 0.75 (12).
  - BMS: 0.54, 0.69, 0.62, 0.73, on 1 or 2 songs each.
- **`layer_purity`.** Whole song: SM 0.85 / 0.81 / 0.76 / 0.72, BMS 0.77 / 0.71 / 0.65 / 0.63
  (easy to expert). Per-part maps: 1.0 by construction. No band.
- **`subset_consistency`.** 1.0 on all 85 StepMania ladders and 15 BMS ladders (whole song and
  each part).
- **`supported_notes`.** 1.0 on every chart.

### Our per-part maps against Clone Hero's human charts of the same part

Clone Hero has no run of ours. So its human bands (train split, 28 songs) are set beside our
StepMania per-part maps, on different songs, for the keys that need none of our analysis.
`loop_rate` here uses each chart's own beats for Clone Hero and our grid for ours.

| map | `coverage_gap_s` CH band | ours (inside) | `loop_rate` CH band | ours (inside) | `loudness_corr` CH band | ours (inside) |
|---|---|---|---|---|---|---|
| drums.easy | 0.41 to 1.51 | 3.86 (0.14) | 0.68 to 0.99 | 0.15 (0.00) | −0.12 to 0.73 | 0.37 (1.00) |
| drums.normal | 0.39 to 1.51 | 3.51 (0.36) | 0.79 to 0.98 | 0.28 (0.00) | −0.09 to 0.71 | 0.40 (0.95) |
| drums.hard | 0.28 to 1.51 | 3.20 (0.55) | 0.79 to 0.99 | 0.39 (0.05) | −0.16 to 0.79 | 0.45 (0.95) |
| drums.expert | 0.25 to 1.51 | 1.90 (0.50) | 0.80 to 0.97 | 0.61 (0.23) | −0.15 to 0.69 | 0.46 (0.77) |
| bass.easy | 0.77 to 2.00 | 4.87 (0.10) | 0.49 to 0.90 | 0.12 (0.05) | −0.16 to 0.57 | 0.21 (0.90) |
| bass.expert | 0.41 to 2.24 | 2.63 (0.40) | 0.46 to 0.92 | 0.13 (0.05) | −0.12 to 0.63 | 0.36 (0.80) |
| guitar.expert (4 songs) | 0.59 to 3.72 | 4.20 (0.25) | 0.62 to 0.92 | 0.20 (0.00) | −0.45 to 0.74 | 0.12 (1.00) |
| vocals.expert (9 songs) | 0.73 to 8.58 | 10.7 (0.33) | 0.22 to 0.65 | 0.03 (0.00) | −0.35 to 0.68 | −0.09 (1.00) |

`notes_in_silence` is 0 for every map on both sides. The full table, every part and tier, is in
`table_train.json`.

What it shows:
- **Coverage.** Our part maps leave longer loud stretches uncharted than Clone Hero's charters
  do: at easy, about two and a half times the band's top for drums and bass.
- **Repetition.** Our drums repeat far less than human drum charts (0.15 to 0.61, against 0.68
  to 0.99).

## Cost

One song's whole family, timed from a fresh Song (`musicality_table.py`, `cost`): 12 charts of
ours (4 whole-song tiers, 8 per-part maps) and 5 human charts, all keys, with the pair and
ladder keys.

| set | audio | load | level (once) | keys | total |
|---|---|---|---|---|---|
| tier_h_sm | 60 s | 0.02 s | 0.31 s | 1.13 s | 1.45 s |
| tier_h_bms | 60 s | 0.02 s | 0.37 s | 1.96 s | 2.35 s |

Where the time goes:
- **Audio, once.** The audio is read once (`Song.audio`), and the level once (cached in
  `Song.extra`).
- **Snapping human notes.** Most of the key time is the lattice snap of the human charts'
  notes, in Fractions: BMS charts are denser.
- **The corruption matrix** (22 songs, 7 corruptions, every key) took 147 s.

## Proposed core changes (for the track H agent to apply to core)

1. **Cache the mono mixdown in `Song.mono()`.** It caches the audio, but each call converts and
   averages the channels again. The level and `corrupt.into_silence` each call it.
2. **Our events on the Song.** `core.song(..., chart_doc)` should keep the chart document's
   events and its charts' `support_threshold`, for example as `Song.events`, with a need
   `events` in `NEEDS`. Until then `supported_notes` reads `song.extra["events"]` or
   `song.extra["chart_doc"]`, which the runner sets, and returns None otherwise.
3. **Guards in the registry.** A `Key.guard` (partner key, percentile), so the runner applies
   them for every family. Until then it reads `musicality.GUARDS` and calls `musicality.flagged`.
4. **Two corruptions for `corrupt.py`:**
   - `loop_our_bar(n, tempo_map)`: `loop_bar` with our grid's bar from the first bar line at or
     after the first note, as `_bar_loop` in the tests and scripts does;
   - `shuffle_parts(n, seed)`: every note on a random one of the chart's stems, `layer_purity`'s
     corruption.
5. **`layer_purity` should be `info`, not `band`.** No human chart on any source carries a stem
   per note, so its band is always empty. It is registered as `band`, as the plan's table says,
   pending that change.

## Open questions

- **Is `loop_rate`'s band the right target?** Human StepMania, BMS and Clone Hero charts repeat
  4-grams of intervals far more than ours. Matching the band would mean charting steadier
  rhythms than the music's onsets, which is a design question for the human and track C, not a
  scoring one. Until then it is a monitor, never an objective (the plan says so).
- **Which human charts set `coverage_gap_s`'s band?** At expert the StepMania band top is
  0.82 s and ours averages 1.03 s. Whether those stretches are deliberate rests (a breakdown
  over a loud pad) or missed notes needs the ear.
- **Short excerpts limit the S keys.** On 60 s excerpts, `repeat_consistency` is defined on
  only 9 of 22 StepMania songs and 2 of 4 BMS songs. Whole songs (osu!) would give it more
  pairs.

## Reproducing

Scripts write only under `shared/cache/track_h/track-h-sc-musicality/`, and read the work
directories without writing.
- `direnv exec . python scripts/track_h/musicality_corruptions.py --set sm --out
  shared/cache/track_h/track-h-sc-musicality/corruptions_sm.json`
- `direnv exec . python scripts/track_h/musicality_table.py --sets sm,bms --split train --out
  shared/cache/track_h/track-h-sc-musicality/table_train.json`
- `direnv exec . python -m pytest tests/test_scorecard_musicality.py`
