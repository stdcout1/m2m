# Track SPLIT: one chart per instrument ("split beatmaps")

Branch `worktree-agent-ab38ce39b01f02118`. Brief: the coordinator's message of 2026-12-09
(the human: "beatmaps for each main stem line (instrument) ... find online MP3s and their
associated beatmaps in research papers").

## Summary

(Filled in at the end: see "Winner".)

## 1. Research

The full report, with every source, is `SPLIT/research.md` (five research passes; their notes
are in `SPLIT/research_notes/`). What it changed here:

- **No benchmark of human split charts can be had legally.** The only clean per-instrument
  charts with audio are 8 Frets on Fire songs in Debian (guitar only, CC BY-SA 3.0 and Expat).
  YARG's 42-song setlist is licensed "for YARG specifically"; osu!'s terms refuse AI use and
  mass fetching; BMS packages carry no terms. Human charts would also measure agreement with
  one charter, not accuracy (offset conventions differ per format, and charters place notes
  early). So the benchmark is built from transcription data with exact note truth: rendered
  multitracks (Slakh, CC BY 4.0) are the only source exact enough for 5 and 10 ms.
- **Prior work scores loosely.** STRUM (arXiv 2605.12135, May 2026) is the only system that
  separates (htdemucs_6s) and then charts each instrument (drums, bass, guitar, vocals, keys),
  with rule-based lanes. It reports F1 0.84 (drums) to 0.54 (vocals) at ±100 ms, after a
  per-song offset search against its own truth that hides any bias. No chart generator reports
  5/10/20/50 ms. ChartGenEval (arXiv 2607.12857) shows that a whole-chart shift of 15 to 60 ms
  is invisible to chart statistics; its shift and jitter checks are among the corruption
  checks here (section 5).
- **Charting conventions come from the Rock Band Network authoring guides**
  (docs.c3universe.com/rbndocs): one chart per performer; tiers by deleting notes, never moving
  them; 5 lanes following the relative pitch contour, re-mapped per section; chord limits per
  tier; sustains only when long enough and followed by a gap; easy drums never pair the kick
  with a hand. `split_v1` follows these (section 4.2).
- **Truth needs calibrating like a backend.** Slakh's sampled instruments sound 1 to 20 ms
  after their MIDI note-on, differently per patch (measured here, section 2.2). The E-GMD
  audit (Zenodo 24662153, November 2026) found 13.8 % of E-GMD's test recordings more than
  25 ms from their labels. Basic Pitch was trained on Slakh, so BabySlakh is in-sample for it.

## 2. Data

### 2.1 What exists, and what we can use

| Source | Parts with note truth | Licence | Timing truth | Status here |
|---|---|---|---|---|
| BabySlakh (Zenodo 4603870), first 20 songs of Slakh2100 | drums, bass, guitar, piano, other (no vocals) | CC BY 4.0 | MIDI that drove each stem; 1 to 20 ms renderer latency per patch, measured and removed (2.2) | used: `tier_b_slakh_split` (local, fetched by track T, 1.7 GB) |
| Slakh2100 full rate (2,100 songs) | as above, 44.1 kHz | CC BY 4.0 | as above | not fetched: 104 GB tarball, shuffled (no partial fetch), or a gated Hugging Face mirror of unverified integrity (decision 1, section 9) |
| AAM (3,000 generated songs) | band instruments | CC BY 4.0 | generated MIDI | not fetched; zip byte ranges would work |
| E-GMD | drums | CC BY 4.0 | audit offsets per recording | used by track S (`tier_b_egmd_mix`); the split drums chart is the same pipeline |
| RWC-P | pop vocals, melody | CC BY-NC 4.0 (since 2026) | DTW-aligned | not fetched (4.07 GB); the only legal pop vocal notes (decision 2) |
| URMP, GuitarSet, MAESTRO, MDB Drums, vocadito | one instrument each | CC0; CC BY 4.0; CC BY-NC-SA 4.0; CC BY-NC-SA 4.0; CC BY 4.0 | hand-corrected or aligned: 20 and 50 ms | not fetched |
| Frets on Fire songs (8) | guitar chart + isolated stem | CC BY-SA 3.0, Expat | human chart: agreement only | not fetched |
| YARG setlist, osu!, BMS, DDC packs | charts | not licensed for this use | | excluded |

This track downloaded no new data. Tier A's synthetic songs (drums, bass, pad, lead; a bowed
"vocal" in `tier_a_struct`) carry the gate (section 6.1).

### 2.2 `tier_b_slakh_split` (built here)

Twenty 60-second excerpts of BabySlakh (Zenodo 4603870, CC BY 4.0: the first 20 songs of
Slakh2100, rendered from Lakh MIDI with sampled instruments, one stem per instrument, 16 kHz).
Builder: `src/m2m/tier_b_slakh_split.py`; committed manifest (no audio):
`docs/tracks/SPLIT/tier_b_slakh_split.manifest.json`; data in
`shared/datasets/tier_b_slakh_split/` (`python -m m2m.tier_b_slakh_split build` rebuilds it
from `shared/datasets/babyslakh_16k` in about 3 minutes).

- **Parts.** Slakh's instrument classes become five parts: drums, bass, guitar, piano (Slakh
  "Piano": acoustic and electric pianos) and other (organs, strings, brass, reeds, synths,
  chromatic percussion...). `stems/<part>.flac` is the sum of that part's Slakh stems, so
  `--oracle stems` gives the true parts. Slakh has no vocals.
- **Excerpt.** The 60 s window (starting 1 s before a bar line) where the most parts have at
  least 16 onsets, then the most onsets. All 20 songs have drums, guitar, piano; 19 have bass
  and other.
- **Audio.** Upsampled 16 kHz to 44.1 kHz (polyphase, linear phase), so every sample-domain
  setting and calibration of the pipeline means what it was measured for. Nothing above 8 kHz:
  hi-hats and cymbals lose their top (hurts drum classes, not timing truth).
- **Truth.** One event per MIDI note-on of each stem's own MIDI file (the file that was
  rendered; all_src.mid is Lakh's original), timed by that file's clock. Drums by the General
  MIDI percussion map (kick, snare, hihat, tom, cymbal; pedal hi-hat and hand percussion left
  out and counted). Pitched parts: class `note`, `pitch_midi`, `duration_samples`.
- **Alignment, measured per Slakh stem.** A sampled instrument does not sound at its note-on.
  On each isolated stem, the distance from note-on to the audible start of isolated notes
  (1 ms RMS reaching 10% of the note's peak, 20 dB above what precedes it) gives one constant
  shift per stem; the flux-peak method of `m2m.egmd` is recorded beside it. The two agree
  where attacks are sharp (organs: 1.0 to 2.2 ms by both; piano 3.6 against 4.2; guitar 7.9 to
  8.2 against 9.1): the renderer's patches really do start 1 to 8 ms late, and differently per
  patch. How well one constant fits is the MAD of those distances:

  | stem status | rule | events' source | timing_confidence |
  |---|---|---|---|
  | aligned | MAD <= 3 ms | `truth.slakh` | 1.0 |
  | loose | MAD > 3 ms (slow or velocity-dependent attacks: bowed strings, some basses and guitars) | `truth.slakh_loose` | 0.5 |
  | unaligned | fewer than 6 isolated notes and 8 flux peaks | `truth.slakh_unaligned` | 0.0 |

  Timing statistics at 5 and 10 ms use aligned stems only (`*_tight` metrics); recall and
  precision at 50 ms use everything.
- **Checks.** Every stem of a song must share one MIDI clock (their tempo values differ from
  all_src.mid's by a microsecond per quarter note in six songs: at most 0.44 ms of drift,
  recorded). BabySlakh's `audio_rendered` flags are false for stems whose audio exists and
  sounds; the builder trusts the files and copies the flags.
- **Caveat.** BabySlakh is from Slakh2100's training split, and Basic Pitch was trained on
  Slakh. Basic Pitch's numbers here may be optimistic.

## 3. Brainstorm

Five ways to get a chart per instrument, and why each was or was not built.

| # | Approach | Idea | Expected strength | Expected weakness | Built as |
|---|---|---|---|---|---|
| A | Transcribe each stem | Separate (BS-RoFormer SW, 6 stems), transcribe every pitched stem (Basic Pitch), drums by ADTOF; one selector run per instrument | Pitch gives lanes, durations give holds, chords come for free | Basic Pitch's frame timing (11.6 ms frames); bleed between stems becomes notes in the wrong chart | `split_bp` |
| B | Onsets per stem | Same separation, SuperFlux onsets per stem, no pitch | Cheap; continuous time | No pitch (no lanes); late on legato; one onset per strum or per chord | `split_flux` |
| C | Follow the lead | One "lead" chart: per 4-bar window the pitched instrument (not bass) with the most salient events | What a player of a vocal/lead part expects; immune to which stem the separator put the lead in | Only one melodic chart; no truth for "lead", so precision only | `split_bp_lead` |
| D | Each instrument on its own time | Split charts judged at measured samples, off-grid events eligible | An instrument that sits behind the beat (renderer latency here, a laid-back bass in real songs) keeps its own time | Detector noise lands directly in the judged time | `split_bp_measured` |
| E | Better note timing | Basic Pitch decides that a note exists, its pitch and its length; its time comes from finer evidence: sub-frame onset activations, flux in the note's own harmonic bands on the stem, the nearest SuperFlux onset, or (bass) the attack start of the stem's power | Attacks the one known blocker (Tier A gate) | Harmonic bands overlap in chords; flux is late on soft attacks | `events.bp_subframe`, `bp_noteband`, `bp_fluxpair`, `bp_attack` (`src/m2m/backends/events_split_notes.py`), each with `_timed` and `_measured` profiles |
| F | Mix onsets, stem attribution | Detect on the mixture (best timing), give each onset to the stem whose energy rises there | Timing free of separation artefacts | Most onsets are shared by several instruments (kick + bass + chord on the beat): attribution is ambiguous exactly where it matters | not built (track S measured mixture timing for notes: no source works for bass on both tiers) |
| G | End-to-end per instrument | A learned model per instrument (STRUM's chains, audio2chart, MT3 multi-instrument transcription) | Learns charting conventions | No legally distributable training audio with charts; MT3-class models are slow on CPU | not built |

Common to all: which instruments get charts (presence), how dense each instrument's tiers
are, lanes, chords and holds. These are the selector's (`split_v1`, section 4), shared by A to
E, so the approaches differ only in their events.

## 4. The contract prototype and the selector

### 4.1 Split charts within m2m-chart/0.1

`src/m2m/split.py`. The chart object takes no extra properties, so a split chart is written
within the format: `id` is `<instrument>.<tier>` ("bass.hard"), `stats.instrument` names the
instrument, and its notes follow lattice events of that instrument's stem (a `lead` chart:
any pitched stem). Whole-song charts keep plain tier ids (instrument `mix`). Tiers are ordered
by `level` within one instrument only: `stage6` and `chartmetrics` now pair consecutive tiers
per instrument (the only change to shared files, 6 lines). Lanes: drums by kit piece (kick 0,
snare 1, hi-hat 2, tom 3, cymbal 4, Rock Band's pad order); pitched parts by pitch rank
(below).

### 4.2 `split_v1`

`src/m2m/backends/select_split.py`. Every choice of positions is `heuristic_v1`'s (track C),
run once per instrument on that instrument's events. Rules follow the Rock Band Network
authoring guidelines where they exist (research report, section D):

- **Presence:** an instrument gets charts with at least 16 eligible grid positions and 0.2
  per second over the song.
- **Density relative to the instrument:** each tier's target is min(cap, fraction of the
  instrument's own eligible positions per second): easy 0.25 (cap 1.5/s), normal 0.45 (3/s),
  hard 0.7 (5/s), expert 1.0 (8/s); finest subdivision as heuristic_v1 (easy and normal 8th
  notes, hard 16ths). Lower tiers are reductions of expert (strict subsets), never stretched:
  "the space is just as important as the notes".
- **Lanes:** pitched parts get the pitch's rank among the distinct pitches the tier plays in
  its 4-bar window, spread over 3 lanes (easy), 4 (normal), 5 (hard, expert), centred when
  there are fewer pitches than lanes: the same pitch keeps its lane within a window and the
  contour never reverses (RBN: frets follow the relative contour, re-mapped per section).
- **Chords:** at most 1, 2, 2, 3 notes per position (easy to expert; RBN: no chords on easy,
  two-note chords on medium and hard, three on expert), the representative note first, then
  the highest and the lowest pitch. Drums: at most 1, 2, 3, 3 pads (RBN: medium has no
  three-limb hits); kick, snare, cymbal, hi-hat, tom in that order, except on easy, where the
  snare and the cymbal come before the kick (RBN: easy never pairs the kick with a hand, and
  the backbeat carries the part).
- **Holds** (0.2.0, RBN): a pitched note becomes a hold when its event lasts longer than a
  dotted 8th above 100 BPM (an 8th at or below, tempo read at the note), and the hold ends at
  least a quarter beat (hard, expert) or a beat (easy, normal) before the tier's next note.
  Otherwise the note stays a tap: a hold is dropped, never shortened, because its end is a
  measured time too. (0.1.0 used heuristic_v1's rule: at least a beat, ending at or before the
  next note.)
- **Options:** `mix_charts` (keep the whole-song charts, on by default), `lead_chart`,
  `time_basis` and `off_grid` (approach D).

## 5. Metrics

`src/m2m/splitmetrics.py`; harness `scripts/split_bench.py` (runs `m2m bench`, then scores
each instrument's charts of every item and writes `<result>.split.json` beside the standard
result; `compare` gives paired bootstrap intervals over songs).

- A chart of instrument X is matched one-to-one only against truth events of part X (m2m.bench
  matches by class across stems, so a bass note found in the guitar stem would count as found).
- Onsets: chart notes, and truth events of one part, within 20 ms of the first are one onset
  (a chord, a strum, a flam; the lattice merges at 20 ms too). Chart notes are timed by their
  `time_basis`. On the grid a chord's notes share a time; on measured time they sit a few ms
  apart, and before this merge (e9085d5) every note of a measured chord but one counted as a
  false onset.
- Tier A gate per instrument (`split_bench.py gate`): BENCHMARK.md gates a profile on its
  events' p99 timing on clean cases, so every variant with the same events gets the same gate,
  whatever its charts. A split chart is judged at its notes' times, so each instrument's
  expert chart is also gated on its own: p99 of |error − bias| of its notes matched at 50 ms to
  tight truth, on the non-soft items, against the same 12 ms.
- Precision, recall, F1 at 5, 10, 20, 50 ms; tight versions on aligned truth only; timing bias
  and p50/p95/p99 of |error| after removing the bias (pairs matched at 50 ms).
- `precision_pitched_*`: pitched charts against any pitched part: the gap to `precision_*` is
  the share of real notes given to the wrong instrument.
- `bleed_rate`: unmatched chart onsets within 50 ms of another part's truth.
- Presence precision and recall over (song, part); a part "plays" with at least 16 onsets.
- Lanes: `lane_contour_agreement` (where the true pitch moves, the lane moves the same way),
  `lane_reversal_rate` (the lane moves the other way), `lane_repeat_agreement`;
  `drum_lane_accuracy` (the lane's kit piece sounds there). `hold_precision` (the truth note
  lasts at least half the hold).
- **Corruption checks** (bench/BENCHMARK.md: a metric that does not react to its corruption is
  not reported), in `tests/test_split.py`: shifting a chart by 15/30/60 ms lowers precision at
  10/20/50 ms and moves the bias by the shift; jittering each note by up to 10/20/30 ms lowers
  F1 at 5 ms (and at 10 ms once the jitter can exceed it) and raises the timing p95 step by
  step (ChartGenEval's check); dropping half the notes lowers recall and keeps
  precision; scoring the guitar chart as bass drops precision below 0.6 and raises bleed above
  0.3; random lanes lower contour agreement and raise reversals above 0.2, and drop drum-lane
  accuracy below 0.7; holds where the truth is short drop hold precision below 0.2; removing a
  part's charts lowers presence recall, charting an absent part lowers presence precision.

## 6. Results

How to read the tables: the hardest tier (expert), pooled over songs; `F1 5` to `F1 50` against
the chart's own part at 5, 10, 20 and 50 ms; `F1t` on tight truth only (aligned stems);
`P`/`R` precision and recall; `bias` and `p95` (of |error| after removing the bias, matched at
50 ms; `p95t` on tight truth); `bleed` (unmatched onsets near another part's truth: on true
stems this is chance coincidence, the floor for separated stems); `contour`/`reversal` (lane
moves with/against the true pitch); `kit` (drum lane right); `holds ok`. Paired intervals are
95 % bootstrap intervals over songs (1000 draws). Result files: `shared/results/SPLIT/<variant>/`
(standard result, `.items.json`, `.split.json`); every split file was rescored at e9085d5
(chart notes within 20 ms are one onset, section 5).

### 6.1 Tier A: the gate

Tier A, all 33 items (11 cases, each as FLAC, MP3 128 and MP3 320), full pipeline (BS-RoFormer
stems and Beat This! tempo, reused from phase 2's cache in a copy), and `tier_a_struct` (FLAC).

**The gate as BENCHMARK.md has it** (clean-case p99 of every event of the profile) fails for
every variant, and for the same reason: pitched note events. The tempo gates pass.

| variant | gates_passed | clean-case event p99 ms | f1_10ms (events) | timing_p95_ms (events) |
|---|---|---|---|---|
| A, C, D1, D2 (the same events: ADTOF, Basic Pitch) | no | 15.35 | 0.629 | 7.14 |
| B (ADTOF, SuperFlux on stems) | no | 15.69 | 0.426 | 11.83 |
| for reference: modular_drums_guard (drums only) | yes | 2.28 | | |
| for reference: modular_full (SuperFlux notes, phase 2) | no | 15.27 | | |

It cannot tell the variants apart: A, C, D1 and D2 differ only in the selector, which never
changes an event. Per instrument (section 5), p99 ms of the expert chart (easy in
brackets), all 33 items:

| variant | drums | bass | other | lead | passes |
|---|---|---|---|---|---|
| A split_bp (grid) | 3.71 (3.58) | 0.37 (0.37) | **37.87** (0.33) | | drums, bass |
| B split_flux (grid) | 3.71 (3.57) | 0.37 (0.37) | **35.09** (0.34) | | drums, bass |
| C split_bp_lead (grid) | 3.71 (3.58) | 0.37 (0.37) | **37.87** (0.33) | **37.59** (0.34) | drums, bass |
| D1 split_bp_timed (measured, on-grid) | 2.60 (6.07) | **12.56** (9.03) | **43.75** (**14.40**) | | drums |
| D2 split_bp_measured (measured, off-grid too) | 2.80 (6.21) | **19.97** (10.99) | **39.01** (**27.33**) | | drums |

Bold: fails (12 ms). Tier A has no guitar or piano part (the separator's piano stem gets
bleed: 136 false notes, presence precision 0.90), so those two instruments have no gate.

- **Drums pass everywhere**, and better on measured time (2.6 ms) than on the detected grid
  (3.7 ms): ADTOF timed per band on the drum stem is closer to the truth than Beat This!'s
  grid is.
- **On the grid, bass passes at 0.37 ms**: Tier A's notes sit exactly on its grid, so a note
  snapped to the right position is exact, whatever the detector's jitter.
- **On measured time, bass fails**: the judged time is Basic Pitch's own, quantised to its
  11.6 ms frames (F1 at 5 ms falls from 0.88 on the grid to 0.55; at 50 ms D2 finds more,
  0.915 against 0.880).
- **"Other" fails everywhere at expert.** On the grid, 7 of 110 matched tight notes, all on
  MP3 variants, sit one grid step late (37 to 42 ms: Basic Pitch late enough on a pad or lead
  to snap to the next 1/12 or 1/16 beat); easy, with coarser positions only, passes. On measured
  time it is Basic Pitch's timing on soft attacks.

Tier A, expert, all 33 items (drums and bass; "other" is Tier A's pad and lead):

| variant | instrument | F1 5 | F1 10 | F1 20 | F1 50 | P 50 | R 50 | p95 ms | contour |
|---|---|---|---|---|---|---|---|---|---|
| A split_bp | drums | 0.990 | 0.995 | 0.995 | 0.995 | 1.000 | 0.990 | 2.4 | |
| D2 split_bp_measured | drums | 0.989 | 0.991 | 0.992 | 0.992 | 0.994 | 0.990 | 1.1 | |
| A split_bp | bass | 0.880 | 0.880 | 0.880 | 0.880 | 0.999 | 0.786 | 0.4 | 0.93 |
| B split_flux | bass | 0.586 | 0.586 | 0.586 | 0.586 | 0.976 | 0.419 | 0.4 | - |
| D1 split_bp_timed | bass | 0.578 | 0.846 | 0.880 | 0.880 | 0.999 | 0.786 | 9.8 | 0.93 |
| D2 split_bp_measured | bass | 0.554 | 0.810 | 0.904 | 0.915 | 0.995 | 0.846 | 13.4 | 1.00 |
| A split_bp | other | 0.357 | 0.377 | 0.396 | 0.414 | 0.406 | 0.423 | 12.4 | 0.86 |
| B split_flux | other | 0.391 | 0.391 | 0.391 | 0.406 | 0.549 | 0.322 | 0.7 | - |
| D2 split_bp_measured | other | 0.178 | 0.321 | 0.391 | 0.423 | 0.380 | 0.477 | 22.3 | 0.87 |

`tier_a_struct` (6 songs with verse/chorus structure, FLAC; whole-song gate: 13.65 ms for the
Basic Pitch variants, 24.01 ms for B), per-instrument p99 ms, expert (easy):

| variant | drums | bass | other | passes |
|---|---|---|---|---|
| A split_bp | 3.89 (4.27) | **39.51** (0.35) | **37.78** (0.34) | drums |
| B split_flux | 3.88 (4.25) | 0.55 (0.36) | 4.25 (0.35) | all three |
| D1 split_bp_timed | 2.72 (4.49) | **31.16** (8.63) | **31.66** (**14.22**) | drums |
| D2 split_bp_measured | 2.72 (4.49) | **26.57** (**17.24**) | **28.55** (**21.80**) | drums |

Here Basic Pitch is late enough on the bass to snap a grid step late at expert (A fails bass),
while SuperFlux onsets, which are precise wherever they fire, pass every instrument (B finds
fewer notes: bass F1 at 10 ms 0.52 against A's 0.68).

### 6.2 Slakh, true stems (`--oracle tempo,stems`): detection and selection alone

20 songs, 60 s each. Drums are the same pipeline in every variant (ADTOF on the mix, timed on
the drum stem per band); the variants differ in pitched events and in the selector's time
basis.

**drums**

| variant | notes | F1 5 | F1 10 | F1 20 | F1 50 | F1t 5 | F1t 10 | P 10 | P 50 | R 50 | bias ms | p95 ms | p95t ms | bleed | kit |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A split_bp | 2303 | 0.441 | 0.571 | 0.676 | 0.680 | 0.441 | 0.571 | 0.791 | 0.942 | 0.532 | -2.6 | 8.1 | 8.1 | 0.028 | 0.62 |
| B split_flux | 2295 | 0.438 | 0.568 | 0.673 | 0.678 | 0.438 | 0.568 | 0.789 | 0.941 | 0.529 | -2.6 | 8.1 | 8.1 | 0.029 | 0.62 |
| D1 split_bp_timed | 2304 | 0.599 | 0.654 | 0.674 | 0.680 | 0.599 | 0.654 | 0.906 | 0.942 | 0.532 | +0.9 | 7.6 | 7.6 | 0.028 | 0.62 |
| D2 split_bp_measured | 2796 | 0.662 | 0.726 | 0.751 | 0.758 | 0.662 | 0.726 | 0.892 | 0.932 | 0.638 | +1.0 | 8.5 | 8.5 | 0.033 | 0.63 |

**bass**

| variant | notes | F1 5 | F1 10 | F1 20 | F1 50 | F1t 5 | F1t 10 | P 10 | P 50 | R 50 | bias ms | p95 ms | p95t ms | bleed | contour | reversal | holds ok |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A split_bp | 1793 | 0.042 | 0.357 | 0.568 | 0.747 | 0.049 | 0.420 | 0.422 | 0.883 | 0.647 | +5.3 | 30.8 | 26.6 | 0.060 | 0.63 | 0.21 | 0.99 |
| B split_flux | 1278 | 0.078 | 0.295 | 0.504 | 0.694 | 0.078 | 0.350 | 0.390 | 0.919 | 0.557 | +11.1 | 26.0 | 21.3 | 0.056 | - | - | 1.00 |
| D1 split_bp_timed | 1785 | 0.274 | 0.419 | 0.588 | 0.749 | 0.346 | 0.507 | 0.497 | 0.887 | 0.648 | +5.8 | 27.9 | 24.6 | 0.057 | 0.63 | 0.21 | 0.99 |
| D2 split_bp_measured | 2722 | 0.379 | 0.599 | 0.784 | 0.909 | 0.449 | 0.699 | 0.568 | 0.863 | 0.960 | +4.3 | 25.7 | 19.4 | 0.085 | 0.74 | 0.11 | 1.00 |

**guitar**

| variant | notes | F1 5 | F1 10 | F1 20 | F1 50 | F1t 5 | F1t 10 | P 10 | P 50 | R 50 | bias ms | p95 ms | p95t ms | bleed | contour | reversal | holds ok |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A split_bp | 2632 | 0.163 | 0.346 | 0.487 | 0.672 | 0.249 | 0.490 | 0.426 | 0.829 | 0.565 | +5.6 | 39.7 | 22.0 | 0.049 | 0.61 | 0.21 | 0.88 |
| B split_flux | 1475 | 0.092 | 0.225 | 0.317 | 0.438 | 0.210 | 0.455 | 0.440 | 0.856 | 0.294 | +12.3 | 31.2 | 13.1 | 0.090 | - | - | 1.00 |
| D1 split_bp_timed | 2634 | 0.213 | 0.394 | 0.501 | 0.662 | 0.355 | 0.547 | 0.486 | 0.817 | 0.557 | +6.5 | 32.6 | 17.1 | 0.055 | 0.66 | 0.15 | 0.88 |
| D2 split_bp_measured | 3844 | 0.277 | 0.454 | 0.556 | 0.778 | 0.343 | 0.530 | 0.480 | 0.824 | 0.738 | +8.7 | 30.0 | 18.2 | 0.066 | 0.83 | 0.06 | 0.93 |

**piano**

| variant | notes | F1 5 | F1 10 | F1 20 | F1 50 | F1t 5 | F1t 10 | P 10 | P 50 | R 50 | bias ms | p95 ms | p95t ms | bleed | contour | reversal | holds ok |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A split_bp | 2002 | 0.313 | 0.620 | 0.790 | 0.804 | 0.313 | 0.620 | 0.732 | 0.949 | 0.698 | -3.8 | 14.8 | 14.8 | 0.021 | 0.64 | 0.06 | 0.87 |
| B split_flux | 1040 | 0.312 | 0.582 | 0.639 | 0.642 | 0.312 | 0.582 | 0.902 | 0.995 | 0.474 | +0.2 | 12.4 | 12.4 | 0.002 | - | - | 0.97 |
| D1 split_bp_timed | 1996 | 0.474 | 0.736 | 0.803 | 0.806 | 0.474 | 0.736 | 0.870 | 0.952 | 0.698 | -2.4 | 10.2 | 10.2 | 0.019 | 0.63 | 0.06 | 0.87 |
| D2 split_bp_measured | 2632 | 0.557 | 0.848 | 0.925 | 0.928 | 0.557 | 0.848 | 0.865 | 0.947 | 0.910 | -2.6 | 10.2 | 10.2 | 0.027 | 0.66 | 0.03 | 0.91 |

**other**

| variant | notes | F1 5 | F1 10 | F1 20 | F1 50 | F1t 5 | F1t 10 | P 10 | P 50 | R 50 | bias ms | p95 ms | p95t ms | bleed | contour | reversal | holds ok |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A split_bp | 3505 | 0.120 | 0.157 | 0.224 | 0.364 | 0.103 | 0.135 | 0.150 | 0.348 | 0.381 | +7.3 | 43.1 | 34.0 | 0.201 | 0.61 | 0.17 | 0.65 |
| B split_flux | 366 | 0.137 | 0.173 | 0.222 | 0.260 | 0.321 | 0.397 | 0.596 | 0.896 | 0.152 | +7.1 | 25.7 | 13.6 | 0.046 | - | - | 0.85 |
| D1 split_bp_timed | 3518 | 0.091 | 0.167 | 0.229 | 0.375 | 0.076 | 0.143 | 0.159 | 0.358 | 0.394 | +7.3 | 45.4 | 33.7 | 0.195 | 0.61 | 0.17 | 0.67 |
| D2 split_bp_measured | 4805 | 0.104 | 0.192 | 0.270 | 0.403 | 0.073 | 0.134 | 0.160 | 0.336 | 0.504 | +6.0 | 43.1 | 29.9 | 0.214 | 0.58 | 0.14 | 0.61 |

**lead** (C, `split_bp_lead`; its instrument charts equal A's): 4234 onsets, against every
pitched part but bass: F1 0.232 / 0.373 / 0.479 / 0.559 at 5/10/20/50 ms, P50 0.750, R50
0.446, p95t 22.9 ms, contour 0.50, reversal 0.29 (a window that switches instrument breaks
the contour; RBN switches only at section boundaries).

Paired differences on the primary keys (expert; A − B; 95 % interval):

| comparison | instrument | p95t ms | F1t 10 | F1 5 | F1 50 | P 50 | R 50 |
|---|---|---|---|---|---|---|---|
| D1 − A (time basis alone, same notes) | drums | −0.6 [−8.9, +2.6] | +0.083 [−0.017, +0.226] | +0.158 [−0.012, +0.354] | | −0.000 [−0.001, +0.000] | |
| | bass | −2.0 [−9.4, +1.6] | +0.087 [−0.001, +0.207] | +0.232 [+0.101, +0.359] | | +0.005 [+0.001, +0.010] | |
| | guitar | **−4.9 [−9.1, −1.8]** | +0.057 [−0.037, +0.129] | +0.050 [−0.032, +0.148] | | −0.012 [−0.034, +0.007] | |
| | piano | **−4.6 [−6.9, −2.2]** | +0.116 [+0.025, +0.230] | +0.161 [+0.051, +0.282] | | +0.003 [−0.003, +0.014] | |
| D2 − D1 (off-grid events eligible) | drums | +0.9 [−1.7, +1.7] | +0.072 [+0.008, +0.175] | +0.064 [+0.003, +0.160] | +0.078 [+0.016, +0.176] | −0.010 [−0.027, +0.005] | +0.107 [+0.028, +0.214] |
| | bass | **−5.2 [−8.9, −0.6]** | +0.192 [+0.116, +0.269] | +0.104 [+0.033, +0.180] | +0.160 [+0.119, +0.202] | −0.025 [−0.045, −0.009] | +0.313 [+0.259, +0.367] |
| | guitar | +1.1 [−3.8, +3.8] | −0.017 [−0.053, +0.018] | +0.064 [−0.019, +0.146] | +0.116 [+0.069, +0.171] | +0.007 [−0.032, +0.053] | +0.180 [+0.124, +0.244] |
| | piano | +0.0 [−1.0, +0.6] | +0.111 [+0.034, +0.208] | +0.083 [+0.008, +0.186] | +0.122 [+0.052, +0.210] | −0.005 [−0.015, +0.004] | +0.211 [+0.102, +0.332] |
| | other | −3.8 [−9.6, +1.4] | −0.009 [−0.029, +0.014] | +0.014 [−0.006, +0.042] | +0.028 [+0.002, +0.057] | −0.023 [−0.041, −0.001] | +0.110 [+0.083, +0.150] |
| A − B (Basic Pitch against SuperFlux) | bass | +5.4 [−2.4, +12.1] | +0.070 [−0.063, +0.230] | −0.035 [−0.078, −0.002] | +0.053 [−0.011, +0.130] | −0.037 [−0.083, +0.014] | +0.091 [+0.000, +0.175] |
| | guitar | **+8.9 [+0.7, +17.3]** | +0.036 [−0.242, +0.261] | +0.071 [+0.011, +0.133] | +0.235 [+0.132, +0.335] | −0.027 [−0.183, +0.213] | +0.271 [+0.184, +0.349] |
| | piano | +2.4 [−0.2, +5.6] | +0.038 [−0.186, +0.210] | +0.001 [−0.111, +0.085] | +0.162 [+0.028, +0.283] | −0.046 [−0.065, −0.030] | +0.224 [+0.054, +0.357] |
| | other | **+20.4 [+5.0, +30.7]** | −0.263 [−0.425, −0.055] | −0.017 [−0.086, +0.060] | +0.103 [−0.010, +0.214] | −0.548 [−0.640, −0.434] | +0.229 [+0.142, +0.314] |

Bold: a lead on the primary key (timing p95) beyond its interval.

## 7. Winner

(pending)

## 8. Cost

CPU only (16 threads, torch at 6), from the result files and stage records.

| what | seconds per audio minute | peak RSS | note |
|---|---|---|---|
| separation, BS-RoFormer SW (track S's `bs_roformer_sw`) | 376 (bladee) to 745 (Slakh excerpts, other heavy jobs running) | about 2.4 GB | under the heavy lock, one song at a time; every separating profile pays it already |
| ADTOF on the mix | 2.8 | | modular_drums_guard's |
| Basic Pitch on the pitched stems | 10.3 (4 stems with energy) | 461 MB (child process) | about 2.2 s per stem-minute |
| SuperFlux onsets on the pitched stems (B) | under 1 | | |
| lattice (snapping, merging, per-band drum timing) | 7.1 | | |
| `heuristic_v1` + `split_v1` | 1.7 | | |
| A, C, D1, D2 on true stems (Slakh, `--oracle tempo,stems`) | 32 to 35 | 823 to 829 MB | the variants share their detectors; the spread is noise |
| B on true stems | 24.3 | 818 MB | |
| any variant, Tier A, full pipeline | about 455 | 710 to 760 MB | separation reused, its recorded compute time added |

So the events, lattice and selectors of a split chart set cost about 22 s per audio minute
after separation for A, C, D1, D2 (B: about 12 s), and separation is about 95 % of the
total. Licence class:
`unverified` for every variant, from the shared backends (BS-RoFormer SW weights, Beat This!,
ADTOF); Basic Pitch (Apache 2.0), SuperFlux onsets and `split_v1` are permissive.

## 9. Open questions and decisions for the human

Decisions (the research report's "Five decisions belong to the human" has the detail):

1. **The contract change.** `instrument` and `lanes` on a chart, the I9 checks that go with
   them, the split-chart keys and decision rules in BENCHMARK.md, and track `SPLIT` in
   result.schema.json. Until then split charts live in `stats` and ids (section 4.1) and
   results say track `P`. The exact diff is in the track's report to the coordinator.
2. **Whether split charts are gated per instrument** (section 5). Under the current rule no
   variant with pitched notes is eligible, because the gate pools every event of the profile.
3. **Data above the 5 GB limit or under a non-commercial licence.** Full-rate Slakh (30 test
   songs, about 1.5 GB, from a gated Hugging Face mirror of unverified integrity, or the
   official 104 GB tarball): removes BabySlakh's 8 kHz bandwidth and its training-split overlap
   with Basic Pitch. RWC-P (CC BY-NC 4.0, 4.07 GB): the only legal pop vocals with note truth;
   vocals charts are untested on truth until then (Slakh has no vocals; Tier A's "vocal" is a
   bowed proxy).
4. **Feel**, by ear on `shared/cache/split/bladee/` (click overlays per instrument): how
   sparse Easy and Normal should be, holds, Easy drums, and whether vocals are judged by
   pitch or charted as lanes.
5. **Licence records** for the shared backends (BS-RoFormer SW, Beat This!, ADTOF:
   `unverified`) and for non-commercial data.

Open questions:

- **808 bass.** On bladee, 213 of 262 bass notes lie within 120 ms of a kick, a median 62 ms
  after it (quartiles 43 and 69 ms). In trap the 808 usually starts with the kick, so Basic
  Pitch probably fires once the 808's pitch settles, or the separator gives the 808's attack
  to the drum stem. Either way the bass chart of such a song is about 60 ms late on measured
  time, and on the grid its notes snap to 32nds and triplets, which empties Easy and Normal
  (4 notes each). No truth here has pitched 808s (`tier_a_808` has 808 kicks, no bass notes):
  a Tier A case with a pitched 808 under the kick would measure it.
- **"Other".** On true stems Basic Pitch charts "other" (organs, strings, synths, brass) at
  precision 0.34 at 50 ms: soft attacks and sustained notes become many onsets. SuperFlux
  onsets (B) are precise (0.90) but find 15 % of the notes and give no pitch, so no lanes.
  Whether "other" gets a chart at all, and from what, is open (research: GenerationMania's
  playable-keysound question).
- **Lanes** follow pitch rank in fixed 4-bar windows; RBN re-maps per section. The structure
  stage's sections would give the windows.
