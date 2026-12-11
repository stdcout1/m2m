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
- **A reader bug blocks half the vocal set and skews every part's sustains.** `m2m.midifile`
  pairs a note-off with the oldest open note of the same channel and pitch *in any track*.
  Clone Hero MIDI files hold each part in its own track, all on channel 0, and HARM1 repeats
  PART VOCALS note for note. So in 23 of 40 songs every vocal note ends one tick (about 1 ms)
  after it starts. Paired per track, none does. The same cross-track pairing flips hold/tap on
  5.8 % of bass, 6.1 % of guitar and 10 % of keys chart notes. The pitch keys skip charts
  whose notes have no release (median length under 20 ms) until the reader is fixed. The fix
  is under "For the lead".
- Results:
  - **The Clone Hero tiers' own agreement.** At 50 ms, adjacent difficulties agree on F1
    0.73 to 0.94 per part. Their drum pads agree on 0.99 (recall 0.89) at shared onsets.
  - **pYIN on the true vocal stems** (the floor, with no separation): voicing F1 0.72
    [0.67, 0.76] and 28 cents [19, 40] after the octave check, on the 16 songs with
    releases.
  - **Ours:** OURS_SUMMARY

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
under 20 ms (no releases: the reader bug), or with fewer than 50 frames both voice (cents).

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
| transpose +1 octave (−1 on the real chart) | unchanged | unchanged within 1 cent | +1 (−1) |
| contour 150 ms late | falls by more than 0.1 (synthetic: 0.62) | | |
| half the voiced frames unvoiced | falls by more than 0.1 (0.68) | | |
| every frame voiced | falls by more than 0.1 (0.79) | | |
| the slide left out of the chart | | `within_50c` falls (the slide's pitch is the line over its span) | |
| every note 1 ms long | None | None | |

`corrupt.double` at its default does nothing to a drum kit. It places each double half way
to the next note, and in a chord the next note has the same start, so the double lands one
sample later, inside the same onset. The tests double with a fixed 60 ms gap. Proposed change
to core below.

## Results

Means over songs, with 95 % bootstrap intervals over songs (m2m.metrics.bootstrap_ci; a song
weighs once). The Clone Hero set has 40 songs: 28 train, 12 held out. These tables pool both
splits, since no variant is chosen on them.

### What the Clone Hero tiers agree on (the ceilings)

Adjacent difficulties of one part, the easier in our place, m2m.closeness.song over the harder
chart's span (`instrument_report.py humans`). F1 at 10 and 20 ms equals F1 at 5 ms: both
tiers come from one grid and one tempo map. Hold columns: over onset pairs matched at 50 ms,
on songs where either side holds. They are biased by the reader bug (item 1 of "For the
lead").

| instrument | pair | songs | F1 5 ms | F1 50 ms | hold precision (songs) | hold recall (songs) |
|---|---|---|---|---|---|---|
| drums | easy-normal | 40 | 0.934 [0.902, 0.963] | 0.934 [0.902, 0.963] | – (Clone Hero drums never hold) | – |
| drums | normal-hard | 40 | 0.773 [0.742, 0.805] | 0.773 [0.742, 0.805] | – | – |
| drums | hard-expert | 40 | 0.914 [0.890, 0.935] | 0.915 [0.891, 0.936] | – | – |
| bass | easy-normal | 39 | 0.742 [0.712, 0.772] | 0.742 [0.712, 0.772] | 0.48 [0.34, 0.62] (21) | 0.60 [0.45, 0.75] (20) |
| bass | normal-hard | 39 | 0.831 [0.803, 0.861] | 0.831 [0.803, 0.861] | 0.69 [0.54, 0.83] (22) | 0.44 [0.30, 0.58] (26) |
| bass | hard-expert | 39 | 0.937 [0.920, 0.953] | 0.937 [0.920, 0.953] | 0.66 [0.53, 0.78] (27) | 0.75 [0.60, 0.88] (30) |
| guitar | easy-normal | 40 | 0.726 [0.694, 0.760] | 0.726 [0.694, 0.760] | 0.61 [0.46, 0.74] (28) | 0.46 [0.33, 0.58] (32) |
| guitar | normal-hard | 40 | 0.807 [0.774, 0.839] | 0.807 [0.774, 0.839] | 0.75 [0.63, 0.86] (33) | 0.50 [0.37, 0.62] (33) |
| guitar | hard-expert | 40 | 0.902 [0.878, 0.925] | 0.904 [0.880, 0.926] | 0.79 [0.69, 0.88] (34) | 0.75 [0.62, 0.86] (36) |
| keys (our piano) | easy-normal | 15 | 0.769 [0.720, 0.821] | 0.769 [0.720, 0.821] | 0.59 [0.36, 0.79] (12) | 0.68 [0.46, 0.86] (10) |
| keys | normal-hard | 17 | 0.885 [0.831, 0.936] | 0.885 [0.831, 0.936] | 0.72 [0.54, 0.87] (12) | 0.55 [0.36, 0.74] (12) |
| keys | hard-expert | 18 | 0.935 [0.895, 0.970] | 0.935 [0.895, 0.970] | 0.71 [0.51, 0.86] (13) | 0.78 [0.58, 0.95] (14) |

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
| skipped: no releases (the reader bug) | 22 | |
| `close_pitch_voicing_f1` | 0.716 [0.671, 0.764] | 16 |
| voicing precision / recall | 0.630 [0.577, 0.689] / 0.851 [0.790, 0.913] | 16 |
| `close_pitch_cents_mad` | 27.7 [18.6, 39.8] | 16 |
| the same without the octave check | 174.7 [23.6, 393.7] | 16 |
| frames within 50 cents | 0.703 [0.633, 0.771] | 16 |
| `close_pitch_octave_shift` ≠ 0 | 2 of 16 (both −1: the chart an octave above what pYIN hears) | |

How to read these:
- The octave check decides 2 of the 16 songs. Without it those two read about 1200 cents and
  the mean triples.
- Voicing precision is the weak side. The vocal stem holds backing vocals, breaths and tails
  that a lead-vocal chart leaves out; the harmony parts (HARM1 to 3) are not read.
- **Resolution.** librosa's pYIN reports pitch on a 10-cent grid anchored at its 65 Hz floor
  (MIDI 36.19). So an in-tune frame reads 0.8 or 9.2 cents off an integer note, and the
  song medians land on that grid (7 of 16 songs at exactly 19.2 cents). Differences under
  10 cents are not resolved. CREPE (the export's default) is continuous; it would need
  shared/envs/crepe, which was not needed here.

### Ours

OURS


### The StepMania table
The brief's common report asks for per-tier values against the human band on the StepMania
songs. It does not apply to this family. StepMania charts are whole-song, single-player
charts with no instrument, drum pad or vocal line, so each key here returns nothing on them.
Every key of this family is a pair key against Clone Hero, and the tables above give it.

## `close_hold_*` on part pairs

- **Drums:** `close_hold_*` is 0 or None by format. Clone Hero drums never hold, and our
  kick 808s do, so `close_hold_precision` is 0 wherever we hold. Read it only on pitched
  parts.
- **Bass, guitar, keys:** the keys are defined and computed (onset pairs at 50 ms; ends at
  5 to 100 ms), and the Clone Hero tiers among themselves reach hold precision 0.48 to 0.79
  and recall 0.44 to 0.78. But the human side is wrong on about 6 % of bass and guitar notes
  (10 % of keys): the reader bug flips them between hold and tap and cuts more sustains
  short. Until the set is rebuilt, `close_hold_*` and `close_hold_end_within_*` on part
  pairs measure partly the reader.
- HOLDS_OURS

## For the lead

1. **Reader bug (m2m.midifile, used by m2m.human.clonehero).** `midifile.parse` keys open notes
   by (channel, pitch) across all tracks. That is right for playing a file through one synth
   (Tier B renders), wrong for a chart file whose tracks are separate parts. In the 40
   packages, comparing the parse with a per-track pairing of the same events
   (`_read_events`):
   - vocal notes (36 to 84) change length in 36 songs (64 % of notes, 29 % flip hold/tap); in
     23 songs every vocal note is one tick long;
   - chart notes flip hold/tap: bass 5.8 % (39 songs), guitar 6.1 % (39), keys 10 % (16 of
     21), rhythm 12.8 %; drums none (drum notes never hold);
   - onset counts are unchanged, so ch.md's count check against the site's scanner could not
     see it.
   The cause: HARM1 repeats PART VOCALS, and Easy and Medium notes (60 to 64, 72 to 76) of
   several parts sit at the same tick and pitch. A note-on then "re-strikes" another track's
   note (length 0, kept as one tick) or a note-off ends the wrong one. The fix: a `per_track`
   option to `midifile.parse` that keys `sounding` (and the pedal's `held`) by (track,
   channel, pitch), passed by `clonehero.parse_mid`; then rebuild tier_h_ch's human.json
   (onsets stay as they are; holds and vocal releases change). Until then:
   - the pitch keys skip the 23 affected vocal charts;
   - `close_hold_*` and the hold columns of the Clone Hero ceilings are biased for bass,
     guitar and keys.
2. **Runner** (src/m2m/scorecard/run.py):
   - add `"instrument"` to `FAMILY_MODULES`;
   - in `score_item`, set `song.extra["work_dir"] = work_dir` (the pitch keys find the run's
     vocal stem there, through `replay._stems_dir`) and `song.extra["human_doc"] = hdoc`
     (saves a second read of human.json).
   Without the work dir the pitch metric raises a clear error, which the runner records in
   the row's `errors`.
3. **Core** (src/m2m/scorecard/core.py): `Notes` gains `sound` and `attrs` (human.json
   positions 5 and 6: the cymbal flag, `unpitched`, a tap's `release_sample`). `from_human`
   fills them, and `corrupt._take` and `corrupt._sorted` carry them like `part`. My module
   reads them from `notes.attrs` when present and falls back to re-reading human.json in
   from_human's order, checking that the starts agree. Vocal slides would stay in the
   document (`song.extra["human_doc"]`), since they are no onsets.
4. **Corruptions** (src/m2m/scorecard/corrupt.py): `double` should measure "half way to the
   next onset" to the next *different* start. Today a chord note's double lands one sample
   after it, inside the onset, so the corruption is a no-op on drum kits and chorded charts.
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
