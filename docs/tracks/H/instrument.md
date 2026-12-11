# Track H scorecard: the per-instrument family against Clone Hero's part charts

Sub-agent of track H (branch `track-h-sc-instrument`), 2026-12-11. Plan: docs/tracks/H/scorecard.md,
family 6. Module `src/m2m/scorecard/instrument.py` (family `instrument`), tests
`tests/test_scorecard_instrument.py`, script `scripts/track_h/instrument_report.py`.

**In short.**
- Pair keys for our drum maps against Clone Hero's pro drums: pad agreement and pad recall at
  onsets matched at 50 ms, and F1 per pad (kick, snare, cymbals, toms) at 5, 10, 20 and 50 ms.
  For the vocals: our pYIN pitch line against the charted notes, as voicing F1 and the median
  cents error after a whole-song octave check. Ceilings come from the Clone Hero tiers against
  each other.
- Every key moves the right way under its corruptions, on synthetic charts and on a real
  Clone Hero chart. No key needed a guard or was dropped. One property is by design: pad
  agreement does not move under shifts, drops or doubles, because it judges pads at matched
  onsets only.
- The pad mapping is defined once. On the true drum stems it reads as Rock Band's convention:
  a lone yellow cymbal dies at once (a hi-hat), a green one rings on (a crash), blue sits
  between (a ride). Green rings longer than yellow in all 18 songs that have both.
- **A reader bug, found here and fixed by the lead (ff2c651 on track-h-human-charts).**
  `m2m.midifile` paired a note-off with the oldest open note of the same channel and pitch
  *in any track*. Clone Hero MIDI files hold each part in its own track, all on channel 0,
  and HARM1 repeats PART VOCALS note for note. So in 23 of 40 songs every vocal note ended one
  tick after it started, and hold/tap flipped on 5.8 % of bass, 6.1 % of guitar and 10 % of
  keys chart notes. The lead rewrote tier_h_ch's human.json with per-track pairing (onsets
  unchanged). Every number below is on the rebuilt files. The pitch keys keep a guard
  (pitched notes' median length under 20 ms gives None) that no rebuilt chart trips.
- Results:
  - **The Clone Hero tiers' own agreement.** At 50 ms, adjacent difficulties agree on F1
    0.73 to 0.94 per part. Their drum pads agree on 0.99 (recall 0.89) at shared onsets.
  - **pYIN on the true vocal stems** (the floor, with no separation): voicing F1 0.72
    [0.67, 0.77] and 32 cents [25, 41] after the octave check, on 38 songs (2 are spoken).
    The octave check decides 4 of them.
  - **Hold agreement between Clone Hero tiers**, on the rebuilt files: precision 0.91 to
    1.00 and recall 0.64 to 0.99 on bass, guitar and keys (both 0.44 to 0.79 before the fix).
  - **Ours:** 3 of the 10 queued Clone Hero songs scored (profile v3_layered, code 04f0ed7).
    - Drums: paired by name, close F1 at 50 ms is 0.55 (easy) to 0.86 (expert). At Expert,
      pad agreement 0.985 and pad recall 0.90 match the Clone Hero tiers' own ceiling.
    - Bass and guitar: 0.30 to 0.55, with few holds where Clone Hero sustains.
    - Vocal pitch on our separated stem: voicing F1 0.69 and 30 cents, the same as the true
      stem on those songs.
    - Three songs give directions, not rankings. The lead rescores the set on the merged code.

## Keys

All keys are `pair` keys (our map of one instrument against Clone Hero's chart of it; the
runner pairs by name and by density, group `part`), plus `humans` ceilings. Each returns
nothing on whole-song pairs or on another instrument's pairs.

| key | kind | ref | dir | definition | guarded by |
|---|---|---|---|---|---|
| `close_drum_pad_agreement` | pair | H | ↑ | onsets of both drum charts (m2m.closeness.onsets: notes within 20 ms of the first are one), matched one to one at 50 ms (m2m.metrics._match); over matched onsets, the share of our pads (each onset's pads as a set) that are among theirs | shuffle and mirror lanes |
| `close_drum_pad_recall` | pair | H | ↑ | the same share over their pads. Added: agreement alone rewards one pad everywhere (all hits on the hi-hat scores 0.94 on the synthetic kit; recall 0.63) | shuffle and mirror lanes, one pad everywhere |
| `close_piece_f1_{5,10,20,50}ms@{kick,snare,cymbals,toms}` | pair | H | ↑ | our notes of one pad against theirs, m2m.closeness.song over the human drum chart's span (first onset − 1 s to last + 1 s). None where they have no note of the pad | shift 15/30/60 ms, drop, double, shuffle and mirror lanes |
| `close_drum_pad_ceiling_{agreement,recall}`, `close_piece_ceiling_f1_*ms@<pad>` | humans | H | info | the same between the song's Clone Hero drum charts adjacent in difficulty, the easier in our place; mean over the adjacent pairs | none: human charts only |
| `close_pitch_voicing_f1` | pair | H | ↑ | over our contour's frames in the vocal chart's span: F1 of "we say voiced" against "they chart a pitched note"; frames inside a spoken (`unpitched`) note count neither way | late 150 ms, half unvoiced, all voiced |
| `close_pitch_cents_mad` | pair | H | ↓ | median of the absolute difference in cents over frames both voice, after the octave check | transpose +1 semitone |
| `close_pitch_octave_shift` | pair | H | info | whole octaves our line moved: the nearest to the median difference (Rock Band charts a part in a convenient octave and judges a singer in any) | transpose ±1 octave: cents unchanged, shift ±1 |

The pitch keys are per song: the pitch line is the vocal stem's, not a tier's, so a song's
vocal pairs all carry the same values. They are None where the chart has fewer than 8 pitched
notes (rap and screamed parts are mostly spoken), where its pitched notes' median length is
under 20 ms (no releases: a guard against the reader bug, which no rebuilt chart trips), or
with fewer than 50 frames both voice (cents).

### The pad mapping (defined once: `instrument.PADS`, `OUR_LANE_PAD`, `human_pads`)

| pad | ours (`drum_kit`, m2m.split.DRUM_LANES; docs/formats/m2m-beatmap.md) | Clone Hero pro drums (m2m.human.clonehero) |
|---|---|---|
| kick | lane 0 | lane 0 (double kick included) |
| snare | lane 1 | lane 1, red (Rock Band's disco flip already undone by the reader) |
| cymbals | lane 2 hi-hat (with track C's ride lane also the ride), lane 4 cymbal (the crash) | lanes 2, 3, 4 (yellow, blue, green) with `cymbal` |
| toms | lane 3 | lanes 2, 3, 4 without `cymbal` (a tom marker), the five-lane kit's floor tom |

- A chart counts as non-pro when no note of any of the song's drum charts carries `cymbal`.
  It cannot tell a cymbal from a tom, so the pad keys skip it. All 40 songs here are pro.
- Hi-hat, ride and crash are one pad, `cymbals`, as the brief's four pads have it. The finer
  reading (Rock Band's pro-drum practice: yellow cymbal the hi-hat, blue the ride, green the
  crash) is used only in the report's fine confusion.
- **The check on the true stems** (`instrument_report.py cymbals`): for each Clone Hero Expert
  drum chart, every onset with exactly one cymbal and no other hit within 300 ms. The measure
  is the drum stem's 5 to 16 kHz band, its level 150 to 300 ms after the hit against 0 to
  30 ms:

| Clone Hero cymbal | songs | hits | median over songs | 10th to 90th percentile | reading |
|---|---|---|---|---|---|
| yellow | 25 | 425 | −11.4 dB | −28.8 to −2.8 | dies at once: a closed hi-hat |
| blue | 12 | 204 | −5.4 dB | −13.3 to +5.2 | between: a ride |
| green | 18 | 213 | +1.4 dB | −3.8 to +6.4 | rings on: a crash |

Green rings longer than yellow in all 18 songs that chart both.

### Sources and licences
- Matching and onsets: m2m.closeness, m2m.metrics (this repo).
- Pitch: m2m.vocal_pitch with pYIN (Mauch and Dixon, ICASSP 2014), librosa 0.11 (ISC), run in
  shared/envs/basic_pitch. The calibrated bias (`pitch.pyin`, +0.25 ms, measured) is removed.
  CREPE (the export's default) is not needed. pYIN takes 25 to 48 s per 60 s stem here, cached
  by content in shared/cache/pitch.
- The human charts: Chorus Encore customs (docs/tracks/H/sources.md). Their music is
  copyrighted, local only.
- No code was copied from anywhere.

## Corruption results

On a synthetic kit (16 bars of rock with ride bars, crashes and tom fills; a Clone Hero pro
chart and our drum_kit map of the same hits) and on a real Clone Hero Expert drum chart (the
first train song's, put on our lanes: a perfect pairing, so 1.0 before damage). The test is
`check_pad_corruptions`, the same on both.

| corruption | `close_drum_pad_agreement`, `_recall` | `close_piece_f1_*ms@<pad>` |
|---|---|---|
| shuffle lanes | falls (synthetic: 1.0 to 0.49 and 0.45) | 50 ms mean over pads falls by more than 0.2 (kick 0.30, snare 0.24, cymbals 0.70, toms 0.08) |
| mirror lanes | falls (0.81, 0.69) | falls (kick 0.22, snare 0.20, toms 0.20; cymbals 1.0: the mirrored kicks and crashes land on onsets that already hold a hi-hat) |
| shift 15 ms | holds (onsets still match: by design) | 5 and 10 ms fall |
| shift 30 ms | holds | 5, 10 and 20 ms fall |
| shift 60 ms | (no onset matched) | every tolerance falls |
| drop half | agreement holds (by design); recall falls (0.81: chords lose pads) | falls (0.64 to 0.77) |
| double (60 ms after) | holds | falls (0.67) |
| one pad everywhere (all hi-hat) | agreement 0.94, recall 0.63 | |
| hi-hats relabelled toms | the confusion's toms/cymbals cell takes them | |

Vocals: a synthetic chart (32 notes over a melody, taps with releases, one slide, two spoken
notes) and the real chart of the first train song with at least 40 pitched notes. Each is
scored against an exact pitch line of its own chart with 20 cents of 5 Hz vibrato.

| corruption | `close_pitch_voicing_f1` | `close_pitch_cents_mad` | `close_pitch_octave_shift` |
|---|---|---|---|
| none | 1.0 (synthetic; test: above 0.97), above 0.9 (real) | 14 (synthetic: the vibrato) | 0 |
| transpose +1 semitone | unchanged | rises by more than 60 (synthetic: 100) | 0 |
| transpose +1 octave (−1 on the real chart) | unchanged | unchanged within 1 cent (synthetic) | +1 (−1) |
| contour 150 ms late | falls by more than 0.1 (synthetic: 0.62) | | |
| half the voiced frames unvoiced | falls by more than 0.1 (0.68) | | |
| every frame voiced | falls by more than 0.1 (0.79) | | |
| the slide left out of the chart | | `within_50c` falls (the slide's pitch is the line over its span) | |
| every note 1 ms long | None | None | |

`corrupt.double` at its default does nothing to a drum kit. It places each double half way
to the next note, and in a chord the next note has the same start, so the double lands one
sample later, inside the same onset. The tests double with a fixed 60 ms gap. The lead has
since changed `double` to step to the next distinct start (item 4 of "For the lead").

## Results

Means over songs, with 95 % bootstrap intervals over songs (m2m.metrics.bootstrap_ci; a song
weighs once). The Clone Hero set has 40 songs: 28 train, 12 held out. These tables pool both
splits, since no variant is chosen on them.

### What the Clone Hero tiers agree on (the ceilings)

Adjacent difficulties of one part, the easier in our place, m2m.closeness.song over the harder
chart's span (`instrument_report.py humans`). F1 at 10 and 20 ms equals F1 at 5 ms: both
tiers come from one grid and one tempo map. Hold columns: over onset pairs matched at 50 ms,
on songs where either side holds (the rebuilt human.json; before the reader fix they read
precision 0.48 to 0.79 and recall 0.44 to 0.78).

| instrument | pair | songs | F1 5 ms | F1 50 ms | hold precision (songs) | hold recall (songs) |
|---|---|---|---|---|---|---|
| drums | easy-normal | 40 | 0.934 [0.902, 0.963] | 0.934 [0.902, 0.963] | – (Clone Hero drums never hold) | – |
| drums | normal-hard | 40 | 0.773 [0.742, 0.805] | 0.773 [0.742, 0.805] | – | – |
| drums | hard-expert | 40 | 0.914 [0.890, 0.935] | 0.915 [0.891, 0.936] | – | – |
| bass | easy-normal | 39 | 0.742 [0.712, 0.772] | 0.742 [0.712, 0.772] | 0.95 [0.86, 1.00] (25) | 0.98 [0.96, 1.00] (24) |
| bass | normal-hard | 39 | 0.831 [0.803, 0.861] | 0.831 [0.803, 0.861] | 0.97 [0.93, 1.00] (27) | 0.66 [0.53, 0.79] (30) |
| bass | hard-expert | 39 | 0.937 [0.920, 0.953] | 0.937 [0.920, 0.953] | 0.91 [0.83, 0.97] (31) | 0.79 [0.65, 0.90] (35) |
| guitar | easy-normal | 40 | 0.726 [0.694, 0.760] | 0.726 [0.694, 0.760] | 0.96 [0.90, 1.00] (33) | 0.86 [0.76, 0.95] (33) |
| guitar | normal-hard | 40 | 0.807 [0.774, 0.839] | 0.807 [0.774, 0.839] | 0.97 [0.93, 0.99] (34) | 0.64 [0.54, 0.74] (36) |
| guitar | hard-expert | 40 | 0.902 [0.878, 0.925] | 0.904 [0.880, 0.926] | 0.93 [0.89, 0.97] (37) | 0.77 [0.64, 0.87] (39) |
| keys (our piano) | easy-normal | 15 | 0.769 [0.720, 0.821] | 0.769 [0.720, 0.821] | 1.00 [1.00, 1.00] (12) | 0.99 [0.97, 1.00] (12) |
| keys | normal-hard | 17 | 0.885 [0.831, 0.936] | 0.885 [0.831, 0.936] | 1.00 [1.00, 1.00] (14) | 0.91 [0.82, 0.98] (14) |
| keys | hard-expert | 18 | 0.935 [0.895, 0.970] | 0.935 [0.895, 0.970] | 1.00 [0.99, 1.00] (15) | 0.89 [0.73, 1.00] (16) |

Drum pads between adjacent Clone Hero tiers (`drum_pad_ceiling`; mean over a song's three
adjacent pairs, then over songs):

| key | value [95 % interval] | songs |
|---|---|---|
| `close_drum_pad_ceiling_agreement` | 0.991 [0.984, 0.996] | 40 |
| `close_drum_pad_ceiling_recall` | 0.889 [0.875, 0.903] | 40 |
| `close_piece_ceiling_f1_50ms@kick` | 0.745 [0.708, 0.783] | 40 |
| `close_piece_ceiling_f1_50ms@snare` | 0.938 [0.913, 0.958] | 39 |
| `close_piece_ceiling_f1_50ms@cymbals` | 0.851 [0.821, 0.878] | 40 |
| `close_piece_ceiling_f1_50ms@toms` | 0.825 [0.794, 0.853] | 31 |

How to read these:
- An easier tier plays a subset of the harder one's pads, so agreement is near 1. Recall
  (0.89) is what an easier tier leaves out at shared onsets, mostly the hi-hat under a kick
  or snare.
- The kick is the least kept pad between tiers (0.75): Expert's double-bass runs thin out
  first.
- At 5 ms the piece ceilings equal those at 50 ms. Two tiers of one chart share a grid, so a
  human ceiling says nothing about timing. Our 5 and 10 ms keys measure timing against the
  charter's grid, which is off by more than 5 ms on 10 of the 40 items (ch.md, "Per song").

### pYIN on the true vocal stems: the floor of the pitch keys

The song's own `stems/vocals.flac` (the package's vocal audio, read in place), pYIN, against
its Clone Hero vocal chart (`instrument_report.py truth`). Separation plays no part, so our
separated stem can only do worse. Three causes set this floor: the tracker, backing vocals in
the stem, and the charter's notes against what is sung.

| | value [95 % interval] | songs |
|---|---|---|
| songs with a vocal chart | 40 | |
| skipped: fewer than 8 pitched notes (spoken) | 2 | |
| `close_pitch_voicing_f1` | 0.720 [0.669, 0.765] | 38 |
| voicing precision / recall | 0.663 [0.613, 0.709] / 0.828 [0.770, 0.880] | 38 |
| `close_pitch_cents_mad` | 31.8 [24.8, 40.6] | 38 |
| the same without the octave check | 156.1 [60.3, 281.2] | 38 |
| frames within 50 cents | 0.674 [0.627, 0.716] | 38 |
| `close_pitch_octave_shift` ≠ 0 | 4 of 38 (all −1: the chart an octave above what pYIN hears) | |

On the original human.json, only 16 of these songs had releases. They read 0.716 and
27.7 cents.

How to read these:
- The octave check decides 4 of the 38 songs. Without it those four read about 1200 cents,
  and the mean is five times as large.
- Voicing precision is the weak side. The vocal stem holds backing vocals, breaths and tails
  that a lead-vocal chart leaves out; the harmony parts (HARM1 to 3) are not read.
- **Resolution.** librosa's pYIN reports pitch on a 10-cent grid anchored at its 65 Hz floor
  (MIDI 36.19). So an in-tune frame reads 0.8 or 9.2 cents off an integer note, and the
  song medians land on that grid (10 of 38 songs at exactly 19.2 cents). Differences under
  10 cents are not resolved. CREPE (the export's default) is continuous; it would need
  shared/envs/crepe, which was not needed here.

### Ours

**3 songs scored** (all train): the Clone Hero runs finished when this report was written,
out of the 10 queued. They are the runs' own chart.json: profile `v3_layered`, code 04f0ed7
(the lead's queue), split_v1 0.10.1. Each cell is the mean over songs [95 % bootstrap
interval] (songs). With three songs the intervals are wide and only the large differences
read. Every song has our drums, bass, guitar and vocals maps, and none has keys (piano).
`close_f1_*`, `close_density_ratio` and `close_hold_*` come from the closeness family on
part pairs; the drum and pitch keys from this module.

#### Part closeness, paired by density

| instrument | tier | F1 5 | F1 10 | F1 20 | F1 50 | density ratio | hold P | hold R | hold end 100 ms |
|---|---|---|---|---|---|---|---|---|---|
| drums | normal | 0.570 (1) | 0.726 (1) | 0.737 (1) | 0.737 (1) | 1.16 (1) | – | – | – |
| drums | hard | 0.303 [0.151, 0.582] (3) | 0.560 [0.441, 0.725] (3) | 0.659 [0.569, 0.739] (3) | 0.670 [0.580, 0.739] (3) | 0.95 [0.90, 1.00] (3) | 0.00 [0.00, 0.00] (3) | – | – |
| drums | expert | 0.393 [0.198, 0.710] (3) | 0.649 [0.484, 0.865] (3) | 0.808 [0.731, 0.898] (3) | 0.832 [0.779, 0.898] (3) | 0.90 [0.78, 1.01] (3) | 0.00 [0.00, 0.00] (3) | – | – |
| bass | hard | 0.159 [0.090, 0.229] (2) | 0.302 [0.216, 0.389] (2) | 0.363 [0.234, 0.491] (2) | 0.369 [0.234, 0.503] (2) | 0.85 [0.79, 0.90] (2) | 0.00 [0.00, 0.00] (2) | 0.00 (1) | – |
| bass | expert | 0.147 [0.048, 0.232] (3) | 0.242 [0.084, 0.386] (3) | 0.320 [0.150, 0.519] (3) | 0.453 [0.352, 0.650] (3) | 0.77 [0.68, 0.88] (3) | 0.17 [0.09, 0.25] (3) | 0.40 [0.02, 0.84] (3) | 0.08 [0.00, 0.25] (3) |
| guitar | easy | 0.103 (1) | 0.291 (1) | 0.444 (1) | 0.462 (1) | 1.05 (1) | 0.12 (1) | 0.25 (1) | 0.00 (1) |
| guitar | normal | 0.093 [0.041, 0.144] (3) | 0.189 [0.095, 0.303] (3) | 0.331 [0.162, 0.529] (3) | 0.410 [0.284, 0.569] (3) | 1.00 [0.86, 1.11] (3) | 0.00 (1) | 0.00 [0.00, 0.00] (3) | – |
| guitar | hard | 0.118 [0.047, 0.173] (3) | 0.221 [0.099, 0.293] (3) | 0.365 [0.160, 0.513] (3) | 0.453 [0.297, 0.581] (3) | 1.10 [0.94, 1.22] (3) | 0.10 (1) | 0.03 [0.00, 0.09] (3) | 1.00 (1) |
| guitar | expert | 0.099 [0.048, 0.149] (2) | 0.169 [0.104, 0.234] (2) | 0.278 [0.213, 0.343] (2) | 0.556 [0.531, 0.582] (2) | 1.34 [1.11, 1.58] (2) | – | 0.00 [0.00, 0.00] (2) | – |
| vocals | hard | 0.127 (1) | 0.159 (1) | 0.270 (1) | 0.381 (1) | 0.73 (1) | 1.00 (1) | 0.13 (1) | 0.33 (1) |
| vocals | expert | 0.096 [0.086, 0.107] (2) | 0.138 [0.129, 0.148] (2) | 0.310 [0.257, 0.362] (2) | 0.486 [0.371, 0.601] (2) | 0.82 [0.56, 1.08] (2) | 1.00 (1) | 0.04 [0.00, 0.08] (2) | 0.00 (1) |

#### Part closeness, paired by name

| instrument | tier | F1 5 | F1 10 | F1 20 | F1 50 | density ratio | hold P | hold R | hold end 100 ms |
|---|---|---|---|---|---|---|---|---|---|
| drums | easy | 0.281 [0.066, 0.643] (3) | 0.465 [0.287, 0.699] (3) | 0.537 [0.385, 0.713] (3) | 0.547 [0.385, 0.713] (3) | 0.50 [0.33, 0.72] (3) | 0.00 [0.00, 0.00] (2) | – | – |
| drums | normal | 0.285 [0.102, 0.610] (3) | 0.520 [0.354, 0.755] (3) | 0.609 [0.469, 0.771] (3) | 0.619 [0.476, 0.771] (3) | 0.58 [0.52, 0.63] (3) | 0.00 [0.00, 0.00] (2) | – | – |
| drums | hard | 0.346 [0.163, 0.683] (3) | 0.566 [0.439, 0.811] (3) | 0.695 [0.629, 0.822] (3) | 0.705 [0.645, 0.822] (3) | 0.64 [0.57, 0.74] (3) | 0.00 [0.00, 0.00] (3) | – | – |
| drums | expert | 0.392 [0.204, 0.673] (3) | 0.666 [0.493, 0.867] (3) | 0.834 [0.754, 0.916] (3) | 0.861 [0.807, 0.916] (3) | 0.77 [0.70, 0.84] (3) | 0.00 [0.00, 0.00] (3) | – | – |
| bass | easy | 0.131 [0.070, 0.212] (3) | 0.236 [0.116, 0.348] (3) | 0.291 [0.186, 0.424] (3) | 0.296 [0.186, 0.439] (3) | 0.45 [0.43, 0.47] (3) | 0.00 (1) | 0.00 (1) | – |
| bass | normal | 0.189 [0.078, 0.246] (3) | 0.295 [0.125, 0.390] (3) | 0.380 [0.219, 0.507] (3) | 0.389 [0.234, 0.517] (3) | 0.33 [0.25, 0.39] (3) | 0.00 (1) | 0.00 (1) | – |
| bass | hard | 0.164 [0.055, 0.243] (3) | 0.267 [0.101, 0.397] (3) | 0.344 [0.166, 0.522] (3) | 0.354 [0.175, 0.544] (3) | 0.33 [0.20, 0.44] (3) | 0.17 [0.00, 0.50] (3) | 0.07 (1) | 0.00 (1) |
| bass | expert | 0.146 [0.055, 0.240] (3) | 0.252 [0.104, 0.396] (3) | 0.329 [0.159, 0.535] (3) | 0.468 [0.352, 0.673] (3) | 0.52 [0.42, 0.57] (3) | 0.42 [0.00, 1.00] (3) | 0.39 [0.00, 0.84] (3) | 0.12 [0.00, 0.25] (2) |
| guitar | easy | 0.060 [0.016, 0.103] (3) | 0.170 [0.078, 0.291] (3) | 0.295 [0.155, 0.444] (3) | 0.369 [0.279, 0.462] (3) | 0.93 [0.84, 1.05] (3) | 0.12 (1) | 0.08 [0.00, 0.25] (3) | 0.00 (1) |
| guitar | normal | 0.129 [0.051, 0.190] (3) | 0.242 [0.122, 0.313] (3) | 0.395 [0.184, 0.534] (3) | 0.485 [0.337, 0.565] (3) | 0.78 [0.65, 1.02] (3) | 0.00 (1) | 0.00 [0.00, 0.00] (3) | – |
| guitar | hard | 0.132 [0.053, 0.199] (3) | 0.237 [0.101, 0.317] (3) | 0.388 [0.175, 0.510] (3) | 0.476 [0.324, 0.570] (3) | 1.00 [0.74, 1.45] (3) | 0.00 (1) | 0.00 [0.00, 0.00] (3) | – |
| guitar | expert | 0.098 [0.048, 0.149] (3) | 0.184 [0.104, 0.234] (3) | 0.316 [0.213, 0.390] (3) | 0.534 [0.488, 0.582] (3) | 1.72 [1.11, 2.46] (3) | 0.33 (1) | 0.01 [0.00, 0.04] (3) | 1.00 (1) |
| vocals | expert | 0.100 [0.086, 0.107] (3) | 0.144 [0.129, 0.156] (3) | 0.294 [0.257, 0.362] (3) | 0.483 [0.371, 0.601] (3) | 1.15 [0.56, 1.81] (3) | 1.00 [1.00, 1.00] (2) | 0.07 [0.00, 0.13] (3) | 0.17 [0.00, 0.33] (2) |

#### Drum pads, paired by density

| tier | pad agreement | pad recall | F1 50 kick | F1 50 snare | F1 50 cymbals | F1 50 toms | F1 10 kick | F1 10 snare |
|---|---|---|---|---|---|---|---|---|
| normal | 0.850 (1) | 0.825 (1) | 0.914 (1) | 0.714 (1) | 0.636 (1) | 0.250 (1) | 0.914 (1) | 0.714 (1) |
| hard | 0.853 [0.744, 1.000] (3) | 0.844 [0.771, 0.933] (3) | 0.450 [0.367, 0.551] (3) | 0.774 [0.730, 0.803] (3) | 0.583 [0.468, 0.765] (3) | 0.515 [0.485, 0.545] (2) | 0.317 [0.197, 0.522] (3) | 0.618 [0.450, 0.761] (3) |
| expert | 0.918 [0.908, 0.925] (3) | 0.909 [0.860, 0.980] (3) | 0.843 [0.726, 1.000] (3) | 0.878 [0.845, 0.930] (3) | 0.745 [0.691, 0.820] (3) | 0.691 [0.670, 0.711] (2) | 0.574 [0.280, 0.986] (3) | 0.690 [0.485, 0.907] (3) |

#### Drum pads, paired by name

| tier | pad agreement | pad recall | F1 50 kick | F1 50 snare | F1 50 cymbals | F1 50 toms | F1 10 kick | F1 10 snare |
|---|---|---|---|---|---|---|---|---|
| easy | 0.802 [0.698, 0.941] (3) | 0.640 [0.561, 0.766] (3) | 0.637 [0.359, 0.914] (2) | 0.463 [0.361, 0.560] (3) | 0.292 [0.209, 0.391] (3) | 0.170 [0.091, 0.250] (2) | 0.560 [0.205, 0.914] (2) | 0.396 [0.246, 0.560] (3) |
| normal | 0.943 [0.838, 1.000] (3) | 0.743 [0.652, 0.878] (3) | 0.683 [0.500, 1.000] (3) | 0.607 [0.556, 0.635] (3) | 0.504 [0.300, 0.786] (3) | 0.261 [0.250, 0.273] (2) | 0.490 [0.238, 0.947] (3) | 0.499 [0.358, 0.635] (3) |
| hard | 0.908 [0.885, 0.954] (3) | 0.825 [0.762, 0.930] (3) | 0.693 [0.588, 0.813] (3) | 0.722 [0.670, 0.778] (3) | 0.580 [0.488, 0.762] (3) | 0.546 [0.521, 0.571] (2) | 0.466 [0.248, 0.797] (3) | 0.580 [0.413, 0.750] (3) |
| expert | 0.985 [0.980, 0.991] (3) | 0.899 [0.841, 0.975] (3) | 0.908 [0.841, 1.000] (3) | 0.878 [0.845, 0.930] (3) | 0.800 [0.720, 0.905] (3) | 0.704 [0.696, 0.712] (2) | 0.615 [0.339, 0.986] (3) | 0.689 [0.485, 0.907] (3) |

#### Pad confusion at matched onsets, pairs by name (summed over the 3 songs; rows ours, columns theirs)

| tier | kick→kick | snare→snare | cymbals→cymbals | toms→toms | our kick, their cymbal | ours none, theirs a pad | our pad, theirs none |
|---|---|---|---|---|---|---|---|
| easy | 23 | 58 | 38 | 2 | 20 | 43 | 0 |
| normal | 63 | 97 | 148 | 7 | 10 | 93 | 4 |
| hard | 162 | 139 | 203 | 23 | 7 | 98 | 37 |
| expert | 311 | 201 | 515 | 45 | 0 | 127 | 13 |

The finer confusion splits our cymbal lane from their three cymbals. At Expert our hi-hat
lane meets their hi-hat 338 times, and their crash and ride 3 times. Our cymbal (crash) lane
meets their hi-hat 106 times, crash 32 and ride 14. No ride lands on our hi-hat lane, so
these runs chart the ride on the cymbal lane.

#### Vocal pitch: our separated stem against the true stem, same 3 songs

| song | ours: voicing F1 (P / R), cents | true stem: voicing F1 (P / R), cents |
|---|---|---|
| 1 | 0.813 (0.731 / 0.915), 19.2 | 0.814 (0.735 / 0.912), 19.2 |
| 2 | 0.670 (0.598 / 0.764), 20.8 | 0.662 (0.645 / 0.680), 20.8 |
| 3 | 0.571 (0.720 / 0.473), 49.2 | 0.558 (0.711 / 0.459), 59.2 |
| mean | 0.685 [0.571, 0.813], 29.7 [19.2, 49.2] | 0.678, 33.1 |

No octave shift on any of the three songs.

**Reading (3 songs; directions, not rankings):**
- **Drums are closest to a person.**
  - Paired by name, close F1 at 50 ms rises from 0.55 (easy) to 0.86 (expert), and pad
    agreement from 0.80 to 0.985.
  - At Expert, pad agreement (0.985) and pad recall (0.90) reach the Clone Hero tiers' own
    ceiling (0.991 and 0.889). Kick F1 at 50 ms is 0.91. For comparison, two adjacent Clone Hero tiers share kicks at
    0.75: they differ in kicks more than our Expert differs from theirs.
  - Our easier tiers are sparser than theirs: density ratio 0.50 to 0.77 by name.
  - Easy is where the pads part: 20 of our 22 easy kicks that disagree sit where their Easy
    has a cymbal and no kick.
  - At 5 and 10 ms, F1 falls well under the 50 ms value (Expert 0.39 / 0.67 / 0.86 at 5 / 10
    / 50 ms). Two of the three songs are off-sync charts: case.json's excerpt lag for their
    drums is −6.4 and −7.0 ms. Our matched drum pairs on them sit +7.3 and +5.8 ms from the
    chart (`close_offset_ms`), against +0.1 ms on the in-sync song. There the tight keys
    judge the charter's sync, not ours (ch.md, open question 2).
- **Bass and guitar are far from a person.**
  - Bass F1 at 50 ms is 0.30 to 0.47 at a density ratio of 0.33 to 0.52: we chart half as
    many bass onsets or fewer. Guitar F1 is 0.37 to 0.53.
  - Both hold far less than Clone Hero: bass hold recall 0 to 0.39, guitar 0 to 0.08.
- **Vocals:** onset F1 0.48 at 50 ms and 0.14 at 10 ms. The matched pairs spread 12 to 18 ms
  (`close_pair_mad_ms`), against 1 to 5 ms on drums. Rock Band charts a syllable at its vowel
  (ch.md), so the tight vocal keys measure that convention as much as our timing. On pitch, our separated stem
  is as good as the true stem on these songs, so the pitch keys measure the tracker and the
  chart, not separation.


### The StepMania table
The brief's common report asks for per-tier values against the human band on the StepMania
songs. It does not apply to this family. StepMania charts are whole-song, single-player
charts with no instrument, drum pad or vocal line, so each key here returns nothing on them.
Every key of this family is a pair key against Clone Hero, and the tables above give it.

## `close_hold_*` on part pairs

- **Drums:** `close_hold_*` is 0 or None by format. Clone Hero drums never hold, and our
  kick 808s do, so `close_hold_precision` is 0 wherever we hold. Read it only on pitched
  parts.
- **Bass, guitar, keys:** the keys are defined and computed: onset pairs at 50 ms, ends at
  5 to 100 ms. On the rebuilt human.json the Clone Hero tiers among themselves reach hold
  precision 0.91 to 1.00 and recall 0.64 to 0.99. An easier tier keeps its sustains, a harder
  one adds some. Before the reader fix the same pairs read 0.48 to 0.79 and 0.44 to 0.78,
  which was the reader, not the charters.
- **On our runs (3 songs):** the keys are sensible on bass, guitar and vocals. They say that
  we hold far less than Clone Hero (bass hold recall 0 to 0.39; guitar and vocals under
  0.1), with few ends to compare (`close_hold_end_within_100ms` on 1 or 2 songs per cell).
  On drums `close_hold_precision` is 0.00 in every cell, as the format predicts. The table
  should leave drums out of the hold keys (or the closeness family should skip holds where
  the human chart has none).

## For the lead

Items 1 to 4 were sent while this branch was open. The lead reports them applied on
track-h-human-charts.

1. **Reader bug (m2m.midifile, used by m2m.human.clonehero): fixed in ff2c651.**
   `midifile.parse` keyed open notes by (channel, pitch) across all tracks. That is right for
   playing a file through one synth (Tier B renders), wrong for a chart file whose tracks are
   separate parts. In the 40 packages, against a per-track pairing of the same events:
   - vocal notes (36 to 84) changed length in 36 songs (64 % of notes, 29 % flipped hold/tap);
     in 23 songs every vocal note was one tick long;
   - chart notes flipped hold/tap: bass 5.8 % (39 songs), guitar 6.1 % (39), keys 10 % (16
     of 21), rhythm 12.8 %; drums none (drum notes never hold);
   - onset counts were unchanged, so ch.md's count check against the site's scanner could not
     see it.
   The cause: HARM1 repeats PART VOCALS, and Easy and Medium notes (60 to 64, 72 to 76) of
   several parts sit at the same tick and pitch. A note-on then "re-strikes" another track's
   note (length 0, kept as one tick), or a note-off ends the wrong one. The lead added
   `midifile.parse(data, per_track=True)` for `clonehero.parse_mid` and rewrote tier_h_ch's
   human.json. Onsets are unchanged, hold/tap flipped on 1,809 guitar, 1,070 bass and 708
   keys notes, and releases changed on 2,867 vocal notes. The old files are kept in
   shared/cache/track_h/ch_human_v1/.
2. **Runner** (src/m2m/scorecard/run.py; applied):
   - `"instrument"` in `FAMILY_MODULES`;
   - `song.extra["work_dir"] = work_dir`: the pitch keys find the run's vocal stem there,
     through `replay._stems_dir`;
   - `song.extra["human_doc"] = hdoc`: saves a second read of human.json.
   Without the work dir the pitch metric raises a clear error, which the runner records in
   the row's `errors`.
3. **Core** (src/m2m/scorecard/core.py; applied): `Notes` gains `sound` and `attrs`
   (human.json positions 5 and 6: the cymbal flag, `unpitched`, a tap's `release_sample`).
   `from_human` fills them, and the corruptions carry them. My module reads `notes.attrs`
   when present and otherwise re-reads human.json in from_human's order, checking that the
   starts agree. Vocal slides stay in the document (`song.extra["human_doc"]`), since they are
   no onsets.
4. **Corruptions** (src/m2m/scorecard/corrupt.py; applied): `double` steps to the next
   *distinct* start. Before, a chord note's double landed one sample after it, inside the
   onset, so the corruption did nothing to drum kits and chorded charts. My tests double
   with a fixed 60 ms gap, which passes either way.
5. **Closeness family on part pairs:**
   - `close_lane_contour_*` compares lane numbers. Clone Hero's open note is lane 5 on guitar
     and bass but the lowest pitch, so every open note reads as a jump up (1970 open notes in
     13 songs, ch.md). Drum lanes are kit positions, not pitch.
   - `close_hold_*` on drums is 0 or None by format: Clone Hero drums never hold, our kick
     808s do.

## Reproduce

All light CPU work, no separation. Per-song rows go to
`shared/cache/track_h/track-h-sc-instrument/`.

- `direnv exec . python scripts/track_h/instrument_report.py humans`: the Clone Hero tiers
  against each other, 8 s.
- `... cymbals`: the pad mapping on the true drum stems, 3 s.
- `... truth`: pYIN on the 40 true vocal stems, about 30 min the first time, then cached.
- `... ours`: our runs listed in shared/cache/track_h/work_ch/runs.jsonl.
- `... summary`: the tables.
- `direnv exec . python -m pytest tests/test_scorecard_instrument.py`
