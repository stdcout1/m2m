# Track R: structure, repetition and intensity

Branch `track-r-structure`. Question: are sections and repeats reliable enough to drive
selection? Short answer:
- **Boundaries and repeat clusters:** yes, when the tempo map's bar lines and metre are
  right. On real songs SongFormer's are the ones to use. On 32 Harmonix pop songs its
  boundaries land within 3 s of an annotated one 80% of the time and find 85% of them.
- **Intensity:** yes.
- **Functional labels:** SongFormer's `chorus` with a check, on verse-chorus songs; the
  rest display only.

- **The recommendation changed with the real songs: `songformer_snap` (profile
  `r_songformer`) for the `research` default.** `bars_selfsim` 0.4.1 stays as the
  permissive structure and the fallback for songs too long for memory. On both real
  annotated sets and with either tempo map, SongFormer + bar snap beats `bars_selfsim`
  on every measure:

  | 32 Harmonix songs, true beats | SongFormer | `bars_selfsim` | Phase 0 floor |
  |---|---|---|---|
  | boundary F at the bar line | 0.75 | 0.60 | 0.29 |
  | boundary F within 3 s | 0.80 | 0.66 | 0.41 |
  | repeat pair F | 0.80 | 0.63 | 0.47 |
  | repeat aligned F | 0.56 | 0.42 | 0.11 |
  | label accuracy | 0.77 | 0.39 | 0.37 |
  | sections per annotated section | 1.13 | 1.50 | 0.54 |

  It is ahead on 27 of the 32 songs (boundary F within 3 s). On 16 SALAMI live
  recordings it scores 0.62 within 3 s (`bars_selfsim` 0.48, a second human annotator
  0.74) and label accuracy 0.59 (0.15; the second annotator 0.67). It never trained on
  these Harmonix songs; its sources do not mention SALAMI.
- **Its cost is memory.** Peak memory grows with the song's length, about 2.7 GiB per
  audio minute: 10 GiB at 4 minutes, 13 GiB at 5, about 15.6 GiB at 6. This machine has
  15.3 GiB. It runs at about real time on 6 threads, holding the shared heavy lock. Its
  weights are non-commercial, which `docs/DECISIONS.md` allows for this project. A
  length guard that falls back to `bars_selfsim` is not built yet.
- **Where SongFormer is behind.**
  - On the synthetic structure set, which is out of its domain: boundary F 0.77
    against 0.95.
  - On `user song 1`, the one song the human annotated by ear: it finds 4 of 7 confirmed
    boundaries against 7 of 7, and repeat-aligned F is 0.20 against 1.00.

  That is one song, but it is the human's own music. A few more Tier C songs would show
  whether the human's library is closer to it or to Harmonix.
- **`bars_selfsim` 0.4.1** (permissive, no weights, a few seconds per song) is the best
  on synthetic songs. With the true map and stems, on Tier A and on the six-song
  structure set, it scores boundary F 0.97 to 0.98 on the exact bar line and
  repeat-aligned F 0.98 to 1.00. On real songs it cuts too finely: 1.5× the Harmonix
  annotators' sections, mostly 4-bar loops inside one section.
- **At the human's tempo for `user song 1` (150 BPM)**, 0.3.0 cut the song into 24
  sections. 0.4.1 counts in bar pairs when bars are short and its bar-level cut shows
  loops. It then finds 9 sections and every confirmed boundary, as on the 75 BPM map
  (boundary F 0.93). The repeats are weaker there (aligned F 0.33 against 1.00).
- **The tempo map decides `bars_selfsim`'s results.** A wrong metre wipes out repeat
  alignment (aligned F 1.00 to 0.00 on Tier A). A doubled tempo doubled the number of
  sections until 0.4.0. Now short bars that cut sections into their own loops are
  counted in pairs.
- **SongFormer's boundaries do not depend on the map**, but its snap does. With the comb
  tracker's own map instead of the true beats, it still scores F 0.80 within 3 s. But
  its boundaries land a beat or two off: F 0.44 within 0.5 s, against 0.75 with the
  true beats.
- **Labels for the selector:** see "What the selector can trust" below.

## What was built

| Piece | Where | What it does |
|---|---|---|
| `bars_selfsim` 0.4.1 | `src/m2m/structure.py`, `src/m2m/backends/structure_selfsim.py` | The baseline the brief asks for, label-free and licence-free (MIT, no weights). |
| `bars_phase0` | `src/m2m/backends/structure_bars.py` | The Phase 0 floor, renamed from `bars_selfsim` and kept for comparison. |
| `songformer_snap` | `src/m2m/backends/structure_songformer.py`, `src/m2m/songformer_worker.py` | Challenger: SongFormer sections and labels snapped to bar lines. Two variants (clusters from labels, or from bar self-similarity). |
| Structure metrics and `m2m structbench` | `src/m2m/structeval.py` | Boundary hit rate at bar resolution, repeat-cluster agreement, labels, intensity, tempo-map perturbations, and `--bpm` (track T's user override, for a song charted at a chosen BPM). |
| Synthetic structure set and `m2m structsynth` | `src/m2m/synth_structure.py` | Six longer song forms on Tier A's sound generator, with exact truth. |
| `m2m structreview` | `src/m2m/structreview.py` | Tier C review: self-similarity image with boundaries, labelled SVG, text summary. |
| Profiles | `profiles/r_*.yaml` | `r_phase0`, `r_selfsim`, `r_selfsim_nostems`, `r_songformer`, `r_songformer_hybrid`. `dsp_only` (and so `default`) now runs `bars_selfsim` 0.4.1. |
| Tests | `tests/test_structure.py` | Metrics with corruption checks, perturbations, segmentation pieces, the backend on a small A B A B song, the review image, the structure set's truth. |
| Tier C reference and `m2m structref` | `src/m2m/tierc_struct.py` | The human's answers on `user song 1` as structure truth. |
| Tier B builders from real annotated sets | `src/m2m/tier_b_harmonix.py`, `src/m2m/tier_b_salami.py` | Harmonix songs with human beats, downbeats and sections, aligned to the set's reference spectrograms (edited uploads rebuilt); SALAMI live recordings with two annotators. |
| Tests for the builders | `tests/test_tier_b_real.py` | Harmonix truth (pickups, metre change, snapping), alignment with a constant offset and with an inserted edit, SALAMI truth and pseudo map. |

Nothing in `spec/`, `bench/BENCHMARK.md` or another stage was changed. `src/m2m/cli.py`
gained four subcommands (`structbench`, `structsynth`, `structreview`, `structref`).

## `bars_selfsim`: how it works

Everything is on the tempo map's bar grid; a boundary is always a bar line, and no time is
measured (the tempo map fixed every bar line).

1. **Bar-synchronous features.** Per bar: a 16th-step rhythm profile (spectral flux in
   three bands, 2048-point frames), a per-beat chroma (8192-point frames, 55 Hz to 2 kHz,
   flat floor removed), mean log band energies (24 bands; compared as DCT coefficients 1 to
   8, an MFCC-like envelope), loudness, low-band energy, spectral fullness, per-stem energy
   when stems exist, and onset density from the lattice.
2. **Bar self-similarity.** Mean of rhythm (cosine, step by step), harmony (cosine, beat
   by beat, half weight), timbre (Gaussian kernel) and stem energy (Gaussian kernel).
   Bars with the same number of beats are compared position by position, so "similar"
   means the same pattern at the same place in the bar.
3. **Boundary evidence at every bar line**, each source on its own song-relative scale
   (divided by the mean of its strongest peaks, about one per 10 bars), then summed:
   Foote checkerboard novelty with Gaussian-tapered kernels at 2, 4 and 8 bars
   (homogeneity); the change of each bar's lag profile (repetition, Serra et al.'s
   structure features); and the jump in bar intensity.
4. **Fill and stop bars.** A bar unlike both neighbours while the neighbours are alike (a
   drum fill, a one-bar beat stop) is blended into its previous bar before the novelty is
   computed, and the line after it gets a small bonus: such bars end sections.
5. **Segmentation by dynamic programming** over bar lines: sum of novelty minus a
   per-boundary cost (1.0), plus a phrase-length prior: 8 and 16 bars free, 4, 12 and 32
   almost free (0.05), 2 bars 0.45, other even lengths 0.30, odd lengths 0.60. No boundary
   at the last bar line when the audio ends inside that bar (a reverb tail).
   - **Phrase scale (0.4).** These settings assume bars of about 2 s. Some bars are
     shorter than 1.75 s. If the bar-level segmentation of such bars has at least two
     runs of adjacent segments in the same repeat cluster (a section cut into its own
     loops), steps 3 and 5 count in bar pairs. The kernels become 4, 8 and 16 bars and
     the prior's lengths count in pairs (16 and 32 bars free). Boundaries can still fall
     on any bar line; an odd-length section pays the odd prior. `structure_detail.json`
     records `phrase_scale` and `loop_runs_at_bar_level`.
6. **Repeat clusters.** Segments are compared bar t against bar t (start-aligned
   diagonals of the matrix) and grouped by average linkage while the similarity is at least
   halfway from the song's background (median similarity of non-silent bars two or more
   apart) to identical. A section that is two back-to-back copies of a shorter member of
   its cluster is split (two identical choruses in a row look like one homogeneous block).
7. **Intensity.** Robust z-scores (median, IQR) of loudness, onset density, fullness and
   drum and bass energy (or low-band energy without stems), averaged per bar, then per
   section, then min-max within the song.
8. **Labels** (`label_source: heuristic`). The most intense repeated cluster is `chorus`,
   or `drop` when in at least half of its occurrences the section before has its kick or
   bass 10 dB below the drop and the low end jumps back by 6 dB (and that section is not
   the song's first). Quiet unrepeated sections at either end are `intro` and `outro`
   (also a cluster found only at the two ends). A section before a drop is `build`; a
   repeated non-peak cluster is `verse`, or `pre-chorus` when it always precedes the peak
   and is short; an unrepeated middle section is `bridge`, or `breakdown` when quiet and
   right after a peak; mostly silent is `silence`.

`structure_detail.json` beside `sections.json` holds the per-bar features, the novelty
curves and the similarity matrices, for review and for a selector that wants phrase-level
detail the format has no field for.

### How it got there (what failed on the way)

Each step was measured on Tier A plus the synthetic structure set with oracle inputs
(`/tmp`-only tuning script; the committed numbers are from `m2m structbench`):

- Phase 0's novelty with a hard 4-bar grid and a 4-bar minimum could not place Tier A's
  2-bar intros and outros: boundary F 0.00 on Tier A.
- First rewrite: novelty normalised by its 95th percentile. The silent tail and the intro
  set the scale and flattened every verse/chorus boundary to 0.2 to 0.4; averaging the
  three sources diluted boundaries only one source sees. Fixed by per-source peak scaling
  and summing.
- Clustering threshold on a z-scale (median, 10 to 90 percentile spread): silent bars
  widened the spread so even identical repeats (similarity 1.0) stayed unclustered. Fixed
  by excluding silent bars and using "halfway from background to identical".
- Untapered 8-bar checkerboards smeared every contrast over 8 bars: trap was cut every 2
  bars. Fixed by Gaussian tapering and scaling by the strongest peaks only.
- The drop rule (any 6 dB low-end jump) called trap's first hook a drop and its verses
  builds. Fixed by requiring a thin section before the drop, in most occurrences.
- Sharper chroma (floor removed) made harmony informative, but at full weight it pulled
  verse and chorus together whenever they share a progression (Tier A, trap): aligned
  repeat F fell from 0.99 to 0.87. Half weight kept the gain without the loss.
- The human chose 150 BPM for `user song 1`, so its bars are 1.6 s. 0.3.0 cut every 4-bar
  loop there: 24 sections against the human's 8. 0.4.0 counted in bar pairs whenever
  bars were under 1.75 s. That fixed the song and the doubled-tempo maps. It cost Tier
  A's `song_34` (3/4 at 1.3 s bars, real 4-bar sections: boundary F 1.00 to 0.57) and
  every wrong-metre map. 0.4.1 adds the loop test, which tells the two apart: user song 1's
  4-bar segments repeat back to back, while `song_34`'s alternate A B A B. Measured in
  dry runs on all sets before committing; the tables below are 0.4.1.

## Measurements

### Datasets

- **Tier A** (`tier_a@0.1.1`, song cases only, FLAC variant): six 20-bar songs, all the
  same pop form (intro 2, verse 4, chorus 4, verse 4, chorus 4, outro 2); `soft_attack`
  has pads only and no repeats.
- **Synthetic structure set** (`tier_a_struct@0.2.0`, `m2m structsynth`): Tier A's
  sound generator, six songs of 44 to 72 bars: `pop_long` (pre-chorus, bridge, key change
  on the last chorus), `edm` (build, drop, breakdown), `trap` (one chord loop all song;
  sections differ only in drums, 808 and vocal), `waltz` (3/4), `irregular` (2-, 6- and
  8-bar sections, pickup), `pop_varied` (a varied repeat, two choruses back to back,
  compression, humanised drums). Same label means same material, so truth repeat clusters
  are exact. Synthetic: it catches errors and calibrates choices; it cannot pick winners.
- **Tier C**: `shared/datasets/user_songs/<user song 1>`, no ground truth; review image and
  summary only.

Only the FLAC variant is benchmarked by default: structure does not depend on the codec,
and counting each song three times would narrow the bootstrap interval for nothing.

### Metrics (`src/m2m/structeval.py`)

bench/BENCHMARK.md names no structure metrics, so these are track R's. All comparisons are
in samples, so a prediction made on another tempo map is still scored on the true bars.

| Key | Meaning |
|---|---|
| `boundary_{p,r,f}_bar0` | Internal boundaries matched one to one within half a true bar (the same bar line). The brief's "hit rate at bar resolution". |
| `boundary_{p,r,f}_bar1` | Within 1.5 bars: off by at most one bar. |
| `boundary_{p,r,f}_0.5s`, `_3s` | The MSA literature's HR.5F and HR3F, for comparison. |
| `repeat_pair_{p,r,f}` | Pairwise clustering F over bars: two bars are "the same" when their sections share a repeat cluster. |
| `repeat_aligned_{p,r,f}` | The selector's question: pairs of bars with the same cluster and the same bar offset from their section starts, cluster occurring at least twice. What pattern reuse would copy. |
| `label_acc` | Per-bar label match. |
| `peak_{p,r,f}` | Bars labelled chorus or drop against true chorus or drop bars. |
| `intensity_spearman`, `intensity_mae` | Per bar, rank correlation and mean absolute difference of section intensity. |

Each metric was checked against a corruption in `tests/test_structure.py` (boundaries one
bar late: `bar0` drops to 0, `bar1` stays 1, aligned F drops; clusters merged: pair
precision drops; clusters removed: aligned recall 0; labels flattened: accuracy and peak F
drop; intensity reversed: negative Spearman; the same sections on a double-tempo map
score 1).

### Results

All numbers are copied from the result files in `shared/results/R/<variant>/`, written
by `m2m structbench`. Every `bars_selfsim` row is `bars_selfsim` 0.4.1 at commit
`f7c4a7b`, re-run after the phrase-scale change. On Tier A every number is identical
to 0.3.0. The `bars_phase0` and SongFormer rows are from commits `e269355`, `6adc7af`
and `7103745`, before two rebases onto main. Neither rebase changed the structure code
those backends run, and SongFormer keeps its novelty per bar in 0.4.1. Main changed
event matching and the tempo backends. Structure is scored with `mir_eval` and reports
no event timing. Six songs per
set, FLAC variant. 95% bootstrap intervals are in brackets. "Bound F" is boundary F at
the bar line (`boundary_f_bar0`), and "±1 bar" is `boundary_f_bar1`. The 3 s hit rate
equals ±1 bar in every row and is left out. 0.5 s equals "bound F" because bar lines
are exact. "Sections" is estimated / reference.

Inputs: "oracle t, s, e" means the true tempo map, true stems and true events (the
stage alone). "Oracle tempo" means true tempo map, with `dsp_only`'s stems (none) and
flux events. "No oracle" means `dsp_only` throughout (comb tempo, no stems, flux events).

**Tier A** (`tier_a@0.1.1/songs`)

| backend | inputs | bound F | ±1 bar | repeat pair F | repeat aligned F | label acc | peak F | intensity ρ | sections |
|---|---|---|---|---|---|---|---|---|---|
| `bars_phase0` | oracle t, s, e | 0.00 [0.00, 0.00] | 0.00 | 0.47 | 0.00 [0.00, 0.00] | 0.44 | 0.00 | 0.29 | 0.40 |
| `bars_phase0` | oracle tempo | 0.00 [0.00, 0.00] | 0.00 | 0.47 | 0.00 [0.00, 0.00] | 0.44 | 0.00 | 0.29 | 0.40 |
| **`bars_selfsim`** | oracle t, s, e | **0.97** [0.90, 1.00] | 0.97 | 0.93 | **1.00** [1.00, 1.00] | 0.86 | 0.83 | 0.93 | 0.96 |
| `bars_selfsim`, no stems or events | oracle t, s, e | 0.93 [0.83, 1.00] | 0.93 | 0.81 | 0.90 [0.70, 1.00] | 0.73 | 0.72 | 0.85 | 0.90 |
| `bars_selfsim` | oracle tempo | 0.88 [0.79, 0.97] | 0.88 | 0.81 | 1.00 [1.00, 1.00] | 0.73 | 0.72 | 0.80 | 0.85 |
| `bars_selfsim` | no oracle | 0.58 [0.28, 0.87] | 0.88 | 0.77 | 0.64 [0.28, 0.96] | 0.65 | 0.61 | 0.74 | 0.93 |
| `songformer_snap` (labels) | oracle t, s, e | 0.61 [0.47, 0.72] | 0.61 | 0.60 | 0.60 [0.20, 1.00] | 0.48 | 0.55 | 0.56 | 0.56 |
| `songformer_snap` (hybrid) | oracle t, s, e | 0.61 [0.47, 0.72] | 0.61 | 0.60 | 0.60 [0.20, 1.00] | 0.48 | 0.55 | 0.56 | 0.56 |
| `songformer_snap` (labels) | no oracle | 0.56 [0.39, 0.71] | 0.61 | 0.60 | 0.56 [0.16, 0.96] | 0.47 | 0.54 | 0.53 | 0.56 |

The Tier A SongFormer rows came last (result files at `6adc7af` and, after the rebase,
`7103745`; same code). On these 20-bar songs SongFormer finds about half the sections
(0.56 of the truth's count), merging the 4-bar verses and choruses. The hybrid's
clustering has nothing to add when the sections are that coarse.

**Synthetic structure set** (`tier_a_struct@0.2.0/songs`)

| backend | inputs | bound F | ±1 bar | repeat pair F | repeat aligned F | label acc | peak F | intensity ρ | sections |
|---|---|---|---|---|---|---|---|---|---|
| `bars_phase0` | oracle t, s, e | 0.73 [0.59, 0.87] | 0.73 | 0.73 | 0.30 [0.00, 0.63] | 0.48 | 0.57 | 0.83 | 0.65 |
| `bars_phase0` | oracle tempo | 0.73 [0.59, 0.87] | 0.73 | 0.72 | 0.30 [0.00, 0.63] | 0.44 | 0.46 | 0.82 | 0.65 |
| **`bars_selfsim`** | oracle t, s, e | **0.98** [0.94, 1.00] | 0.98 | 0.97 | **0.98** [0.93, 1.00] | 0.96 | 1.00 | 0.93 | 0.97 |
| `bars_selfsim`, no stems or events | oracle t, s, e | 0.95 [0.91, 0.99] | 0.95 | 0.93 | 0.78 [0.63, 0.93] | 0.80 | 0.93 | 0.93 | 0.92 |
| `bars_selfsim` | oracle tempo | 0.95 [0.91, 0.99] | 0.95 | 0.93 | 0.78 [0.63, 0.93] | 0.78 | 0.93 | 0.91 | 0.92 |
| `bars_selfsim` | no oracle | 0.94 [0.90, 0.97] | 0.94 | 0.89 | 0.75 [0.60, 0.90] | 0.75 | 0.91 | 0.90 | 0.93 |
| `songformer_snap` (labels) | oracle t, s, e | 0.77 [0.65, 0.90] | 0.77 | 0.60 | 0.28 [0.08, 0.55] | 0.32 | 0.32 | 0.76 | 0.89 |
| `songformer_snap` (hybrid) | oracle t, s, e | 0.77 [0.65, 0.90] | 0.77 | 0.79 | 0.58 [0.31, 0.81] | 0.32 | 0.32 | 0.76 | 0.89 |
| `songformer_snap` (labels) | no oracle | 0.77 [0.65, 0.90] | 0.77 | 0.59 | 0.27 [0.08, 0.55] | 0.32 | 0.32 | 0.73 | 0.92 |

Per song, `bars_selfsim` with oracle inputs gets every boundary and repeat on all
twelve songs except three. `soft_attack` (pads only, nothing rhythmic) scores boundary
F 0.80 and label accuracy 0.17. `pop_long` merges its 4-bar pre-chorus into the verse
(boundary F 0.88). `edm` puts its sparse intro and outro in one cluster (aligned F
0.86). On `irregular` one label is off (0.91).

Without stems, repeat-aligned F falls from 0.98 to 0.78 on the structure set. The drums
and bass energies are what tell two sections with the same chords apart (`trap` is
built that way). Events add little. The "oracle tempo" rows (flux events, no stems)
equal the "no stems or events" rows within the intervals.

Without any oracle, the Tier A boundaries are mostly right but one bar off (0.58 at the
bar line, 0.88 within a bar). That comes from the comb tracker's map, not the structure
stage. On `song_swing` the downbeat phase is wrong (0.00 at the bar line, 0.91 within a
bar). On `song_34` the 3/4 song is read in 4/4 (0.29, aligned F 0.00). Structure is only
as good as the downbeats and metre it is given, which the sensitivity runs show directly.

**Sensitivity to the tempo map.** `bars_selfsim` with oracle stems and events, on a
deliberately wrong copy of the true map (`structeval.perturb_tempo_map`). `shift_beat`:
every bar line one beat late. `wrong_meter`: 4 beats per bar read as 3, and 3 as 4.
`double_tempo` / `half_tempo`: a tracker at twice or half the tempo. Scored in samples
against the true bars.

| set | map | bound F | ±1 bar | repeat pair F | repeat aligned F | label acc | peak F | intensity ρ | sections |
|---|---|---|---|---|---|---|---|---|---|
| Tier A | true | 0.97 [0.90, 1.00] | 0.97 | 0.93 | 1.00 [1.00, 1.00] | 0.86 | 0.83 | 0.93 | 0.96 |
| Tier A | shift_beat | 0.74 [0.73, 0.76] | 0.89 | 0.86 | 0.93 [0.93, 0.93] | 0.78 | 0.78 | 0.83 | 1.10 |
| Tier A | wrong_meter | 0.48 [0.26, 0.64] | 0.71 | 0.55 | **0.00** [0.00, 0.00] | 0.14 | 0.00 | 0.79 | 0.94 |
| Tier A | double_tempo | 0.91 [0.84, 0.97] | 0.91 | 0.92 | 0.96 [0.93, 0.99] | 0.81 | 0.94 | 0.88 | 1.28 |
| Tier A | half_tempo | 0.76 [0.75, 0.78] | 0.76 | 0.63 | 0.50 [0.50, 0.50] | 0.53 | 0.56 | 0.61 | 0.68 |
| structure set | true | 0.98 [0.94, 1.00] | 0.98 | 0.97 | 0.98 [0.93, 1.00] | 0.96 | 1.00 | 0.93 | 0.97 |
| structure set | shift_beat | 0.97 [0.92, 1.00] | 0.97 | 0.93 | 0.84 [0.66, 0.98] | 0.94 | 0.93 | 0.92 | 0.95 |
| structure set | wrong_meter | 0.82 [0.74, 0.89] | 0.82 | 0.76 | **0.43** [0.21, 0.65] | 0.60 | 0.84 | 0.78 | 0.97 |
| structure set | double_tempo | 0.89 [0.79, 0.98] | 0.89 | 0.99 | 0.80 [0.67, 0.93] | 0.78 | 1.00 | 0.89 | 1.26 |
| structure set | half_tempo | 0.95 [0.90, 1.00] | 0.95 | 0.95 | 0.49 [0.43, 0.55] | 0.96 | 0.99 | 0.92 | 0.93 |
| structure set, `songformer_snap` | shift_beat | 0.77 [0.65, 0.90] | 0.77 | 0.60 | 0.28 [0.08, 0.55] | 0.32 | 0.32 | 0.76 | 0.89 |
| structure set, `songformer_snap` | wrong_meter | 0.77 [0.65, 0.90] | 0.77 | 0.60 | 0.21 [0.06, 0.41] | 0.32 | 0.32 | 0.75 | 0.89 |

- **Wrong metre is the damaging error.** Bars of the wrong length straddle the real
  phrase, so no two bars line up. On the 20-bar Tier A songs every repeat is lost
  (aligned F 0.00) and labels collapse to "bridge". Longer songs keep 0.43.
- **A one-beat shift costs boundaries on the short songs.** Tier A drops to 0.74 at
  the bar line and 0.89 within a bar; the longer songs keep 0.97. Section content barely suffers (aligned F 0.93): the bars are
  still the right length, so repeats still line up.
- **Double tempo used to over-segment; the phrase scale fixes most of it.** In 0.3.0,
  twice the bar lines at the same per-line cost gave twice the sections on the longer
  songs (2.02×, boundary F 0.65). In 0.4.1 every longer song at double tempo shows loop
  runs, so it counts in bar pairs: 1.26× sections, boundary F 0.89, aligned F 0.80 (from
  0.59). Tier A's 20-bar songs show no loop runs and keep 1.28×. The Tier C song at
  150 BPM, the tempo the human chose, is the real case (below).
- **Half tempo merges short sections.** On Tier A each 4-bar verse and chorus becomes
  2 estimated bars, and the length prior joins every verse-chorus pair into one 4-bar
  section. Boundary precision stays 1.00 and recall drops to 0.60. The longer songs, with
  8-bar sections, keep their boundaries (0.95). Aligned F halves
  everywhere, because one estimated bar spans two true ones.
- **SongFormer is untouched by the map** (same 0.77 boundary F under every
  perturbation): its boundaries come from the audio, and any bar grid fine enough to
  contain them gives the same snap. Only its aligned F moves, because aligned F needs
  bar offsets.

**Cost.** `bars_selfsim` takes 2.7 to 8.6 s per audio minute in the result files, which
includes loading the cached upstream stages, with a peak RSS of 0.7 GB. SongFormer
inference alone took 1.3× to 1.7× real time (about 80 to 100 s per audio minute) with
6 threads, and 3.8 to 6.4 GB peak RSS (worker's own timings, eight songs). On the
real songs of Tier B it needed up to 13 GiB: see "SongFormer's memory and time". Two runs on
`pop_long` gave identical segments. The `songformer_snap` result files' wall times are
not comparable with each other. The first run of each song includes waiting for the
shared heavy lock (155.9 s per audio minute). Later variants reuse the saved raw output
(`shared/cache/track_r/songformer/`, keyed by PCM hash, model revision and worker
hash) and show only the core's time.

**SongFormer on the structure set, per song.** It under-segments `waltz` (4 sections
for 8) and `irregular` (5 for 8). It swaps verse and chorus on `pop_varied` (label
accuracy 0.08). It names the `edm` sections verse, inst and chorus: its vocabulary has no
build, drop or breakdown. These songs are out of its training domain (no vocals,
synthesised instruments), so this does not show SongFormer is worse on real music. It
shows only that the synthetic set cannot vouch for it. Using `bars_selfsim`'s clustering
on SongFormer's sections (hybrid) doubles aligned F (0.28 to 0.58).

### Tier C: `user song 1`

Cloud rap / electronic, 2:40, a heavily limited master (loudness range 3.8 LU,
`docs/DECISIONS.md`). Tempo map: track T's `beat_this` map from its own run on this song
(75 BPM, 51 bars, confidence 0.44), copied to
`shared/cache/track_r/tierc/user_song_1.tempo_map.beat_this.json`. Every run's review files are
in `shared/cache/track_r/tierc/<run>/structure.{png,svg,txt}` (open the SVG for labels).
Nothing there leaves `shared/`.

`bars_selfsim` 0.3.0 on the 75 BPM map (`tierc/user_song_1/structure.txt`; 0.4.1 gives the
same sections, since 3.2 s bars never trigger the phrase scale):

| bars | start | label | cluster | intensity |
|---|---|---|---|---|
| 0-8 | 0:00.4 | drop | A | 0.98 |
| 8-12 | 0:26.0 | bridge | - | 0.86 |
| 12-16 | 0:38.8 | verse | B | 0.93 |
| 16-18 | 0:51.6 | build | - | 0.00 |
| 18-28 | 0:58.0 | drop | A | 1.00 |
| 28-40 | 1:30.0 | bridge | - | 0.95 |
| 40-42 | 2:08.4 | bridge | - | 0.14 |
| 42-47 | 2:14.8 | verse | B | 0.82 |
| 47-51 | 2:30.8 | outro | - | 0.64 |

Background similarity (median over non-silent bar pairs) is 0.81, against 0.64 to 0.73
for the twelve synthetic songs under the same settings (no stems): sections differ less
from each other than in the synthetic songs, as the 3.8 LU loudness range suggests. What
stands out is the two 2-bar
stops (0:51.6, 2:08.4; intensity near 0), the 0:00-0:26 / 0:58-1:30 repeat (cluster A,
diagonal runs at 0.95) and the 0:38.8 / 2:14.8 repeat (cluster B). The 1:30-2:08 passage
is one homogeneous block unlike the rest (the bright square in the image).

**Same song, tempo octave changed (0.3.0).** With the map doubled to 150 BPM
(`tierc/user_song_1_x2`) and with the pipeline's own comb tempo (150.04 BPM, confidence 0.11,
`tierc/user_song_1_owntempo`), scored against the 75 BPM chart with the benchmark's metrics:

| run | boundary P / R (same bar line) | sections | repeat pair F | peak F |
|---|---|---|---|---|
| ×2 map | 0.35 / 1.00 | 24 vs 9 | 0.65 | 0.00 |
| own comb tempo | 0.35 / 1.00 | 24 vs 9 | 0.65 | 0.00 |

Every 75 BPM boundary reappears at 150 BPM, which adds 15 more (the boundary cost is per
bar line, and there are twice as many). Repeat clusters partly agree. The peak label
moves entirely: at 150 BPM the 1:30-2:08 block splits into 4-bar pieces that cluster with
each other, so it counts as repeated, and with mean intensity 0.91 against cluster A's
0.90 it takes "chorus". On a song this flat the peak choice is a coin toss;
`m2m structreview` now warns when the top two repeated clusters are within 0.1. (The
human later named both passages as high points, so here the toss was between two right
answers: see the reference below.)

The human has since chosen **150 BPM** for this song (`docs/DECISIONS.md`, answers to
track T): it will be charted on 1.6 s bars. That made the over-segmentation above the
case that matters, and led to the phrase scale in 0.4. On the `--bpm 150` map, 0.4.1's
bar-level pass finds three loop runs, so it counts in bar pairs. It cuts at 0:26, 0:38.8,
0:51.6, 0:58, 1:30, 2:08.4, 2:14.8 and 2:27.6: the 75 BPM cuts, except that the last one
moves 3.2 s earlier.

**SongFormer on the same song** (`tierc/user_song_1_r_songformer`, `_hybrid`,
`user_song_1_r_songformer_x2`; 255 s of inference for 2:40 of audio, 6.4 GB peak memory).
Raw segments: intro 0-6.6 s; verse 6.6, 19.3; chorus 38.6, 51.2; verse 64.2, 77.3, 89.9,
102.8; chorus 134.6, 147.2 (to the end). Every raw boundary is within 0.4 s of a 75 BPM
bar line (a bar is 3.2 s), so snapping moves nothing far.

- **Tempo octave.** SongFormer's sections do not depend on the map: the 75 BPM and
  150 BPM runs agree exactly (boundary F 1.00, repeat pair F 0.99). The boundaries come
  from the audio, and both grids contain those bar lines.
- **Against `bars_selfsim`** (75 BPM): 4 of SongFormer's 10 boundaries (0:38.8, 0:51.6,
  1:30.0, 2:14.8) are among `bars_selfsim`'s 8 (F 0.44 at the bar line, 0.56 within a
  bar). Per-bar label agreement is 0.00, and peak F 0.11.
- **What repeats.** On this, the two partly agree. SongFormer's "chorus" holds
  `bars_selfsim`'s cluster B (0:38.8-0:51.6 and 2:14.8-2:30.8, which `bars_selfsim`
  calls "verse"). SongFormer's "verse" holds most of cluster A (0:00.4-0:26 and
  0:58-1:30, which `bars_selfsim` calls "drop"). Repeat pair F between them is 0.46, or
  0.59 when clusters come from bar similarity (hybrid).
- **Where each splits.** SongFormer runs the beat stop at 0:51.6 and the hook after it
  into one "chorus", and calls the last 13 s, from a one-bar stop to the fade, "chorus"
  as well. `bars_selfsim` cuts after each stop, as it is built to.

#### Reference from the human's ears

The human listened with `bars_selfsim`'s sections in hand (`docs/DECISIONS.md`, answers
to track R):
- Boundaries: section changes at 0:26, 0:38.8, 0:51.6, 0:58, 1:30, 2:08.4 and 2:14.8,
  yes; at 2:30.8, "not really".
- Repeats: 0:00-0:26 and 0:58-1:30 are the same part, and so are 0:38.8-0:51.6 and
  2:14.8-2:30.8.
- High point: "both" 1:30-2:08 and 0:00-0:26.

`m2m structref` turns these answers into a truth document,
`shared/datasets/tier_c_struct/user_song_1/truth.structure.json` (`tier_c_struct@0.1.0`), on
the 75 BPM map the questions were asked on. Its sections are 0:00 (A, peak), 0:26, 0:38.8
(B), 0:51.6, 0:58 (A, peak), 1:30 (peak), 2:08.4 and 2:14.8 (B, to the end). The index
points at the song in `user_songs/`, so nothing is copied. Scoring:

```
m2m structbench --profile P --dataset shared/datasets/tier_c_struct --variants mp3 --oracle tempo
```

`--oracle tempo` means the 75 BPM map. "150 BPM (`--bpm 150`)" is track T's user override,
the human's choice: it finds beat 0 at 0.356 s, 0.3 ms from the 75 BPM map's, and votes
4/4. Every other 150 BPM bar line is therefore a 75 BPM bar line. The doubled map is
`--perturb double_tempo`, and "own tempo" is `--oracle ''` (the comb tracker finds
150.04 BPM, beat 0 50 ms later). `bars_selfsim` and hybrid rows are 0.4.1 at `f7c4a7b`.
The 0.3.0 row and the other `--bpm 150` rows are at `a65ad7a`, and the rest at
`5a6ada1`.

| backend | tempo map | boundary P / R / F (bar line) | sections (ref 8) | repeat pair F | repeat aligned P / R / F | peak P / R / F |
|---|---|---|---|---|---|---|
| `bars_phase0` | 75 BPM | 0.67 / 0.29 / 0.40 | 4 | 0.59 | – / 0.00 / 0.00 | – / 0.00 / 0.00 |
| **`bars_selfsim`** | 75 BPM | 0.88 / **1.00** / **0.93** | 9 | **0.94** | 1.00 / 1.00 / **1.00** | 1.00 / 0.60 / **0.75** |
| `songformer_snap` (labels) | 75 BPM | 0.40 / 0.57 / 0.47 | 11 | 0.52 | 0.12 / 0.83 / 0.20 | 0.12 / 0.07 / 0.09 |
| `songformer_snap` (hybrid) | 75 BPM | 0.40 / 0.57 / 0.47 | 11 | 0.56 | 0.33 / 0.67 / 0.44 | 0.12 / 0.07 / 0.09 |
| `bars_phase0` | 150 BPM (`--bpm 150`) | 0.80 / 0.57 / 0.67 | 6 | 0.53 | – / 0.00 / 0.00 | – / 0.00 / 0.00 |
| **`bars_selfsim`** | 150 BPM (`--bpm 150`) | 0.88 / **1.00** / **0.93** | 9 | 0.65 | 0.33 / 0.33 / 0.33 | 0.56 / 0.33 / 0.42 |
| `bars_selfsim` 0.3.0 | 150 BPM (`--bpm 150`) | 0.30 / 1.00 / 0.47 | 24 | 0.61 | 0.12 / 0.67 / 0.20 | 1.00 / 0.20 / 0.33 |
| `songformer_snap` (labels) | 150 BPM (`--bpm 150`) | 0.40 / 0.57 / 0.47 | 11 | 0.52 | 0.12 / 0.83 / 0.20 | 0.12 / 0.07 / 0.09 |
| `songformer_snap` (hybrid) | 150 BPM (`--bpm 150`) | 0.40 / 0.57 / 0.47 | 11 | 0.56 | 0.33 / 0.67 / 0.44 | 0.12 / 0.07 / 0.09 |
| `bars_selfsim` | 150 BPM (doubled) | 0.88 / 1.00 / 0.93 | 9 | 0.64 | 0.33 / 0.33 / 0.33 | 0.56 / 0.33 / 0.42 |
| `bars_selfsim` | own comb tempo | 0.88 / 1.00 / 0.93 | 9 | 0.65 | 0.33 / 0.33 / 0.33 | 0.56 / 0.33 / 0.42 |
| `songformer_snap` (labels) | 150 BPM (doubled) | 0.40 / 0.57 / 0.47 | 11 | 0.51 | 0.12 / 0.83 / 0.20 | 0.12 / 0.07 / 0.09 |
| `songformer_snap` (labels) | own comb tempo | 0.40 / 0.57 / 0.47 | 11 | 0.52 | 0.12 / 0.83 / 0.20 | 0.12 / 0.07 / 0.09 |

How to read it:

- **Recall is fair; precision favours `bars_selfsim`.** The reference was built by
  checking `bars_selfsim`'s boundaries, so it only knows about those. SongFormer's six
  other boundaries (0:06.8, 0:19.6, 1:04.4, 1:17.2, 1:42.8, 2:27.6) were never asked
  about. They count as false here but may be real. On recall, which is fair to both,
  `bars_selfsim` finds all 7 confirmed changes and SongFormer finds 4.
- **Repeats and peaks do not have that bias**: the human named the passages. With the
  right map, `bars_selfsim`'s clusters match exactly (aligned F 1.00). Its peak label
  covers the 0:00 and 0:58 passages but not 1:30-2:08 (peak recall 0.60). SongFormer
  calls the B passages "chorus" and the high points "verse" (peak F 0.09).
- **At 150 BPM, the human's tempo**, 0.4.1 places the same boundaries as at 75 BPM
  (P / R 0.88 / 1.00, 9 sections); 0.3.0 added 16 more. What it does not keep is the
  repeats. Section similarities on this master sit between 0.87 and 0.92, around the
  clustering threshold of 0.89. At 1.6 s bars, average linkage first joins the second A
  passage (0:58) with both B passages (0:38.8, 2:14.8), and the opening A (0:00) is
  left alone. Repeat pair F drops from 0.94 to 0.65 and aligned F from 1.00 to 0.33.
  The peak becomes that merged cluster (precision 0.56, recall 0.33). The doubled map
  and the comb's own 150.04 BPM give the same result. SongFormer and the hybrid do not
  move. The Phase 0 floor scores better at 150 BPM than at 75 (boundary F 0.67, from
  0.40). Its fixed 4-bar grid is simply finer there.

One song, and a reference built partly from one method's output. But where the
reference is unbiased (repeats, high points, boundary recall), `bars_selfsim` on the
right map is clearly ahead. This agrees with the synthetic results and with the
recommendation below.

### Real annotated songs (Tier B: Harmonix Set and SALAMI)

The human approved both public sets (`docs/DECISIONS.md`). Two builders write them into
`shared/datasets/`; audio and annotations stay there, and only code is committed.

**`tier_b_harmonix@0.2.0`** (`python -m m2m.tier_b_harmonix build`, seed 0, 898 MB): 32
studio songs with human beats, downbeats and functional sections. By genre group: 8
Dance/Electronic, 8 Hip-Hop, 8 Pop, 2 R&B, 4 Rock/Alternative/Metal, 2 Country. All are
5 minutes or shorter.

- **Only songs SongFormer never saw.** SongFormer was trained and validated on 712 of
  the set's 912 songs (SongFormDB-HX: 512 train, 200 val). Its published split list is
  kept in `shared/datasets/songformdb_hx/`, with its hash in the builder. A random draw
  would have been about 78% training songs. The builder draws only from the other 200,
  which are SongFormBench's Harmonix part: same ids as `SongFormBench.jsonl`, and none of
  them in SongFormDB-HX. `bars_selfsim` was tuned on synthetic songs and one Tier C song,
  so both methods meet these songs for the first time.
- **Audio** comes from YouTube with yt-dlp. The set's own URL is tried first, then up to
  four search results for artist and title. Harmonix does not distribute audio. It does
  publish mel spectrograms of the audio it annotated, and every download is aligned to
  those:
  - The download is decoded by stage 0 and turned into the same spectrogram.
  - Each 12 s window of the reference finds its best lag anywhere in the download, by
    Pearson correlation.
  - A sub-frame shift search, in 0.7 ms steps with interpolation, gives each window's
    offset.

  An item is accepted only when no confident window prefers another lag and the window
  offsets agree. When windows disagree, the upload is usually a music video with an edit.
  The builder then finds the pieces, rebuilds the annotated edit from the download (cuts
  at annotated downbeats, 5 ms crossfades), and checks the rebuilt audio again from the
  start.
- **What alignment found.**
  - 45 songs tried: 32 accepted, 13 dropped because no upload matched. Uploads failed as
    other versions or mixes, as edits made of many short pieces, or as slightly
    different speeds. Four uploads of two songs drifted 13 to 21 ms across the song; one
    of those songs then aligned from another upload.
  - Of the 32: 19 aligned from the set's own URL and 13 from a search result. 7 were
    rebuilt from an edited upload; in 6 of those the edit had 2 to 5 pieces.
  - Within-song agreement after alignment: median absolute deviation (MAD) 0.06 ms
    (worst song 1.7 ms), largest single-window deviation 4 ms, largest drift 7 ms.
  - Harmonix's own alignment score does not catch edits. `0001_12step` scores 0.998, yet
    its official video inserts 34 s after the second chorus.
- **Truth per song** (an m2m chart, validated strictly; in `case.json`, the raw labels,
  alignment evidence and every upload tried):
  - **Tempo map:** an anchor on every annotated beat. Beat 0 is the first downbeat and
    pickups are negative. A time-signature entry is added wherever the beats per bar
    change (3 songs).
  - **Sections:** boundaries moved to the nearest annotated downbeat. The median move is
    0 ms. The largest is 1.24 s, where annotators marked a boundary half a bar early, at a
    vocal pickup.
  - **Labels** are mapped to the format's vocabulary (chorus, verse, pre-chorus,
    post-chorus, bridge, inst, breakdown, intro, outro, silence). Repeat clusters come
    from identical raw labels: "chorus" and "chorus2" are different clusters.
- **For track T and Phase 2:** these are real tempo maps with human beats and downbeats.
  The alignment fixes where the annotated audio sits in the download to about 1 ms. It
  does not fix where the annotators put a beat relative to the sound. As a diagnostic
  only, the annotated beats come a median 13.5 ms before the peaks of a spectral-flux
  onset envelope (`case.json` `beat_onset_lag_ms`; IQR 5 to 21 ms, range -20 to +49 ms).

**`tier_b_salami@0.1.0`** (`python -m m2m.tier_b_salami build`, seed 0, 82 MB): 16 live
recordings from SALAMI's public subset (Internet Archive, Live Music Archive). Each has
two annotators' sections and no beats.

- **Selection:** 132 of the 476 songs have both annotators' files and last at most
  5.5 minutes. 17 were drawn; one returned HTTP 403 and was dropped.
- **Audio:** none of the 16 annotated `_vbr.mp3` files is still served (404). archive.org
  has re-derived its MP3s, so the builder takes the item's current VBR MP3 of the same
  original track. Both URLs are recorded per song.
- **Alignment:** there is no reference signal to align against. The check is the file's
  length: every decode ends between 0.22 s before and 0.09 s after the annotated end.
  That bounds any offset well below SALAMI's tolerances (0.5 s and 3 s).
- **Truth:** from annotator 1. Boundaries are the union of the letter and function
  layers. Each section takes the function as its label and the letter as its repeat
  cluster, and A' stays distinct from A, as in MIREX. A pseudo tempo map puts an anchor
  on every boundary, with 1/4 "bars" of about 0.5 s between them.
  - The metrics that mean something here are the ones in seconds: boundaries at 0.5 s
    and 3 s, repeat pairs over 0.5 s frames, and labels. Bar-resolution and
    aligned-repeat metrics do not.
  - The pipeline runs with its own tempo map; there is no oracle.
- **Human ceiling:** annotator 2 scored against annotator 1 gives boundary F 0.68 at
  0.5 s and 0.74 at 3 s, repeat pair F 0.74, and label accuracy 0.67.

| Source | Licence (from the project's own page) | Use |
|---|---|---|
| Harmonix Set annotations, github.com/urinieto/harmonixset at `64abeb5` | MIT | truth |
| Harmonix mel spectrograms (`Harmonix_melspecs.tgz`, sha256 in the builder) | own licence: no modification or reverse engineering | read only, as the alignment reference |
| SongFormDB-HX and SongFormBench split lists (Hugging Face, ASLP-lab) | CC-BY-4.0 | which songs SongFormer trained on |
| Harmonix audio: YouTube uploads (URL per song in the index) | copyrighted recordings | private use only, never committed, copied out or uploaded |
| SALAMI v2.0 annotations, github.com/DDMAL/salami-data-public at `8e4f95d` | CC0 1.0 | truth |
| SALAMI audio: archive.org Live Music Archive (URL per song in the index) | none stated in any of the 16 items' metadata | private use only, as above |

#### Results on real songs

Result files are at `f7c4a7b` for `bars_selfsim` 0.4.1 and for `bars_phase0` without
oracle on Harmonix. `bars_phase0` with true beats is at `2f3df3f`, and on SALAMI at
`4916cc7`. Both are earlier commits whose structure code is the same. The SongFormer
rows are at `1539da3`, whose code is that of `f7c4a7b`. The columns follow the tables
above, but the boundary hit rate is given three ways:
- **bar line:** within half a true bar;
- **0.5 s:** within 0.5 s;
- **3 s:** within 3 s, as P / R / F.

95% bootstrap intervals are in brackets. "True beats" feeds the Harmonix beats and
downbeats as the tempo map (`--oracle tempo`). "Own tempo" is `dsp_only`'s comb tracker.

**Harmonix** (`tier_b_harmonix@0.2.0/songs`, 32 songs SongFormer never trained on, one
annotator):

| backend | tempo map | bound F (bar line) | 0.5 s | 3 s P / R / F | repeat pair F | repeat aligned F | label acc | peak F | sections |
|---|---|---|---|---|---|---|---|---|---|
| `bars_phase0` | true beats | 0.29 | 0.29 | 0.66 / 0.32 / 0.41 [0.33, 0.48] | 0.47 [0.44, 0.50] | 0.11 | 0.37 | 0.36 | 0.54 |
| `bars_selfsim` | true beats | 0.60 | 0.60 | 0.57 / 0.82 / 0.66 [0.61, 0.70] | 0.63 [0.59, 0.68] | 0.42 | 0.39 | 0.66 | 1.50 |
| **`songformer_snap` (labels)** | true beats | 0.75 | 0.75 | 0.80 / 0.85 / 0.80 [0.76, 0.85] | 0.80 [0.74, 0.85] | 0.56 | 0.77 | 0.87 | 1.13 |
| `songformer_snap` (hybrid) | true beats | 0.75 | 0.75 | 0.80 / 0.85 / 0.80 [0.76, 0.85] | 0.71 [0.66, 0.75] | 0.54 | 0.77 | 0.87 | 1.13 |
| `bars_phase0` | own tempo | 0.23 | 0.10 | 0.54 / 0.30 / 0.36 [0.28, 0.43] | 0.46 [0.43, 0.49] | 0.05 | 0.38 | 0.32 | 0.59 |
| `bars_selfsim` | own tempo | 0.49 | 0.33 | 0.56 / 0.79 / 0.63 [0.58, 0.68] | 0.57 [0.52, 0.62] | 0.33 | 0.40 | 0.55 | 1.55 |
| **`songformer_snap` (labels)** | own tempo | 0.70 | 0.44 | 0.79 / 0.85 / 0.80 [0.75, 0.85] | 0.79 [0.73, 0.84] | 0.47 | 0.77 | 0.87 | 1.15 |
| `songformer_snap` (hybrid) | own tempo | 0.70 | 0.44 | 0.79 / 0.85 / 0.80 [0.75, 0.85] | 0.67 [0.62, 0.71] | 0.48 | 0.77 | 0.87 | 1.15 |

**SALAMI** (`tier_b_salami@0.1.0/songs`, 16 live recordings, own tempo only; scored
against annotator 1. The bar-line and aligned columns use a pseudo map and mean little
here):

| backend | tempo map | bound F (bar line) | 0.5 s | 3 s P / R / F | repeat pair F | repeat aligned F | label acc | peak F | sections |
|---|---|---|---|---|---|---|---|---|---|
| annotator 2 (human ceiling) | – | – | 0.68 | – / – / 0.74 | 0.74 | – | 0.67 | – | – |
| `bars_phase0` | own tempo | 0.04 | 0.06 | 0.38 / 0.24 / 0.28 [0.21, 0.36] | 0.51 [0.47, 0.55] | 0.01 | 0.31 | 0.22 | 0.73 |
| `bars_selfsim` | own tempo | 0.11 | 0.17 | 0.39 / 0.71 / 0.48 [0.41, 0.54] | 0.37 [0.30, 0.45] | 0.05 | 0.15 | 0.10 | 1.87 |
| **`songformer_snap` (labels)** | own tempo | 0.22 | 0.33 | 0.61 / 0.70 / 0.62 [0.56, 0.66] | 0.64 [0.59, 0.69] | 0.10 | 0.59 | 0.54 | 1.22 |
| `songformer_snap` (hybrid) | own tempo | 0.22 | 0.33 | 0.61 / 0.70 / 0.62 [0.56, 0.66] | 0.46 [0.37, 0.54] | 0.08 | 0.59 | 0.54 | 1.22 |

What these say about `bars_selfsim`:

- **Real songs are much harder than the synthetic ones.** With the true beats,
  `bars_selfsim` scores boundary F 0.60 at the bar line and 0.66 within 3 s. The
  structure set gave 0.95. It still doubles the floor's boundary F (0.29 at the bar
  line) and nearly quadruples its aligned repeats (0.42 against 0.11).
- **It cuts too finely, and mostly into its own loops.** It places 1.5× as many
  sections as the Harmonix annotators and 1.9× as many as SALAMI's annotator 1. Recall
  within 3 s is 0.82 on Harmonix and 0.71 on SALAMI; precision is 0.57 and 0.39. On
  Harmonix the extra cuts are mostly 4-bar pieces inside one annotated section, and
  they repeat back to back in one cluster. `0525_venus`'s 12-bar choruses come out as a
  4-bar "pre-chorus" and two 4-bar "chorus" pieces. Its outro becomes four 4-bar pieces
  of one cluster. In `0001_12step` the last 16 bars of chorus are cut at every fourth
  bar. 22 of the 32 songs have at least two such back-to-back pairs (84 pairs among 532
  sections); 5 of the 16 SALAMI songs do. This is user song 1's problem at 150 BPM, but at
  ordinary bar lengths (1.9 to 2.1 s), where the phrase scale is off by design.
- **The phrase scale changed little here.** It engaged on 2 of the 16 SALAMI songs. On
  Harmonix with true beats it changed one song: `0512`, at 1.68 s bars, went from 22 to
  16 sections. Two other short-bar songs (`0233`, `0555`) are still cut at 2.7× and
  2.3×. Their bar-level segmentation shows one loop run, not two. In the dry runs,
  pairing on bar length alone fixed them as well (boundary F 0.47 to 0.61 on `0555`),
  but it broke `song_34` and the wrong-metre maps (see "How it got there"). The loop
  test at any bar length is the obvious next step. It was not tried: these 32 songs
  are the test set. Tuning belongs on Harmonix songs outside it (open question 6).
- **Own tempo: right beats, wrong bar lines.** The comb tracker gets the BPM within 4%
  on 24 of the 32 songs; 3 are doubled, 2 halved and 3 wrong. On 18 of those 24, at
  least 80% of its beats are within 70 ms of a true beat. But its bar lines almost
  never start on the true downbeat: the median song has none within 70 ms. So the
  boundaries keep their place within 3 s (F 0.63 against 0.66) but are a beat or two
  off. That gives F 0.49 at the bar line (within half a bar) and 0.33 within 0.5 s.
  Aligned repeats fall from 0.42 to 0.33.
  This is `dsp_only`'s Phase 0 comb; track T's merged backends were not run here.
- **Repeats on SALAMI.** Repeat pair F 0.37 is below the floor's 0.51. Pair F counts
  frame pairs in the same cluster. Cut a repeated part into small sections that cluster
  separately, and its pairs are lost.
- **Labels stay display-only.** Label accuracy is 0.39 on Harmonix and 0.15 on SALAMI.
  The peak (chorus or drop) scores F 0.66 on Harmonix with true beats and 0.55 with own
  tempo.

What these say about SongFormer:

- **Better on every measure, on both sets.** Per song, with the true beats, it beats
  `bars_selfsim` on 27 of the 32 Harmonix songs for boundary F within 3 s, 26 for repeat
  pair F and 31 for labels. On SALAMI it is ahead on 11 of 16 within 3 s, 15 for pairs
  and all 16 for labels. The SALAMI numbers are still below the second annotator's:
  0.62 against 0.74 within 3 s, 0.64 against 0.74 for pairs, 0.59 against 0.67 for
  labels.
- **It does not cut into loops.** It places 1.13× as many sections as the Harmonix
  annotators and 1.22× as many as SALAMI's annotator 1 (`bars_selfsim`: 1.50× and
  1.87×). The largest gains, within 3 s:
  - `0001_12step`: 1.00 against 0.52;
  - `0374_drunkonyou`: 0.84 against 0.43;
  - `0233_rocknrollnightmare`: 0.80 against 0.40.

  These are songs `bars_selfsim` cut into 4-bar pieces. It is behind on 4 songs; the
  largest gap is `0332_alejandro`, 0.50 against 0.82.
- **Its labels work as clusters on real songs.** On the synthetic set, the hybrid
  (SongFormer's boundaries, `bars_selfsim`'s clusters) doubled aligned F. On real songs
  it goes the other way. SongFormer's own labels give repeat pair F 0.80 against the
  hybrid's 0.71 on Harmonix, and 0.64 against 0.46 on SALAMI. Aligned F is about the
  same (0.56 and 0.54).
- **The peak.** Its "chorus" is the annotated chorus:
  - Harmonix: peak P 0.87, R 0.90;
  - SALAMI: P 0.54, R 0.86, against `bars_selfsim`'s F 0.10.
- **Own tempo.** Within 3 s nothing changes (F 0.80), because its boundaries come from
  the audio. Snapped to the comb's bar lines, which start on the wrong beat, they land a
  beat or two off: F 0.44 within 0.5 s against 0.75 with the true beats, and aligned F
  0.47 against 0.56. A map with the right downbeat should recover most of this. Track
  T's `beat_this` is the candidate; it was not run here.
- **Caveats.**
  - The 32 Harmonix songs are SongFormBench's Harmonix part, the benchmark SongFormer's
    authors report on. It never trained on them: its paper says the benchmark was
    checked against the training set by audio fingerprint. But it is the test its
    design was judged by.
  - Harmonix is pop, dance, hip-hop and rock with verse-chorus forms, SongFormer's home
    ground. SALAMI's live recordings are further from it, and the gap to `bars_selfsim`
    holds there too.

#### SongFormer's memory and time

On this machine SongFormer's limit is memory, and its peak grows with the song's length.
Peak resident memory (`VmHWM`, the kernel's high-water mark for the worker process) was
recorded for 37 of the 48 Tier B songs; the other 11 had run before recording started.
Peak RSS is 2.41 to 2.71 GiB per audio minute (median 2.55). A line fits every song to
within 1.0 GiB:

    peak RSS ≈ 2.69 GiB × audio minutes − 0.5 GiB

So a 4-minute song needs about 10 GiB, 5 minutes 13 GiB and 6 minutes 15.6 GiB. The
machine has 15.3 GiB. Claude Code's memory guard stopped the runs three times, with
other tracks' jobs beside them. Each time SongFormer was on one of the two longest
songs: SALAMI 1111 (5:27, 13.2 GiB) or SALAMI 956 (5:20, 13.0 GiB). The worker reaches
its peak early: on 956 it was at 12.9 GiB 71 s into the run.

Time, without waiting for the lock: 0.9 to 1.2× the audio's length on 6 threads
(median about 1.05×). The earlier figures above (1.3× to 1.7×, 3.8 to 6.4 GB) are from
the synthetic songs and `user song 1`.

<details><summary>Peak RSS per song (37 songs)</summary>

| song | audio | peak RSS | GiB per audio minute |
|---|---|---|---|
| `0001_12step` (harmonix) | 2:22 | 5.9 GiB | 2.47 |
| `1358` (salami) | 2:38 | 6.4 GiB | 2.45 |
| `0272_teachmehowtojerk` (harmonix) | 2:41 | 6.5 GiB | 2.43 |
| `0081_downonme` (harmonix) | 2:42 | 6.6 GiB | 2.44 |
| `0557_alligator` (harmonix) | 2:49 | 6.9 GiB | 2.45 |
| `0516_thisorthat` (harmonix) | 3:05 | 7.6 GiB | 2.46 |
| `0474_pleasedontgo` (harmonix) | 3:16 | 8.0 GiB | 2.45 |
| `0555_allaroundme` (harmonix) | 3:21 | 8.4 GiB | 2.52 |
| `0782_lifeafteryou` (harmonix) | 3:25 | 8.6 GiB | 2.50 |
| `0477_poundthealarm` (harmonix) | 3:26 | 8.7 GiB | 2.52 |
| `1000_yourloveismydrug` (harmonix) | 3:28 | 8.7 GiB | 2.52 |
| `0623_comeongethigher` (harmonix) | 3:31 | 8.9 GiB | 2.53 |
| `1315` (salami) | 3:32 | 9.0 GiB | 2.53 |
| `0794_lovegamedave` (harmonix) | 3:32 | 8.5 GiB | 2.41 |
| `0374_drunkonyou` (harmonix) | 3:35 | 9.1 GiB | 2.55 |
| `0525_venus` (harmonix) | 3:37 | 9.2 GiB | 2.55 |
| `0799_lovesexmagic` (harmonix) | 3:40 | 9.4 GiB | 2.55 |
| `0922_suffocate` (harmonix) | 3:40 | 9.3 GiB | 2.54 |
| `0406_honeybee` (harmonix) | 3:40 | 9.4 GiB | 2.56 |
| `1420` (salami) | 3:45 | 9.6 GiB | 2.57 |
| `0886_rudeboy` (harmonix) | 3:45 | 9.6 GiB | 2.57 |
| `0517_tilltheworldends` (harmonix) | 3:56 | 10.3 GiB | 2.63 |
| `0346_birthdaydress` (harmonix) | 3:57 | 10.2 GiB | 2.57 |
| `1435` (salami) | 3:57 | 10.3 GiB | 2.61 |
| `0233_rocknrollnightmare` (harmonix) | 3:58 | 10.4 GiB | 2.63 |
| `0484_rockthatbody` (harmonix) | 3:58 | 10.4 GiB | 2.62 |
| `1362` (salami) | 3:60 | 10.4 GiB | 2.61 |
| `0512_theshowgoeson` (harmonix) | 4:00 | 10.6 GiB | 2.65 |
| `1414` (salami) | 4:00 | 10.6 GiB | 2.64 |
| `0453_mygirl` (harmonix) | 4:05 | 10.9 GiB | 2.66 |
| `0724_hotmessdj` (harmonix) | 4:08 | 11.1 GiB | 2.68 |
| `1415` (salami) | 4:11 | 11.2 GiB | 2.67 |
| `0456_nohands` (harmonix) | 4:23 | 11.9 GiB | 2.71 |
| `0142_indestructible` (harmonix) | 4:38 | 12.3 GiB | 2.65 |
| `0415_illbewaiting` (harmonix) | 4:41 | 12.4 GiB | 2.64 |
| `956` (salami) | 5:20 | 13.0 GiB | 2.44 |
| `1111` (salami) | 5:27 | 13.2 GiB | 2.42 |

</details>

## What the selector can trust

Under one condition first: the tempo map's metre and downbeat are right. When the map's
confidence is low (the Tier C song: 0.44), treat everything below as display, or use
only what two independent methods agree on.

| Output | Use | Why |
|---|---|---|
| Section boundaries | **Drive**, as places where density **may** change or a pattern **may** restart | SongFormer on Harmonix (true beats): precision 0.75 and recall 0.80 at the bar line, 0.80 and 0.85 within 3 s, 1.13 sections per annotated one. `bars_selfsim` there: 0.52 and 0.73 at the bar line, 1.5 sections per annotated one, the extra ones mostly 4-bar loop cuts inside a section; 0.95 to 0.98 on synthetic songs. Every boundary is a bar line by construction, so the map's downbeat must be right. |
| `repeat_cluster` | **Drive** pattern reuse, copying bar *k* of one section to bar *k* of another in the same cluster, only when both have the same bar count | Synthetic: aligned F 0.98 to 1.00 with stems, 0.78 to 1.00 without; 0.00 to 0.43 with a wrong metre. Real songs: two bars the stage puts in one cluster are in one annotated cluster 77% (Harmonix) and 80% (SALAMI) of the time (repeat pair precision). Bar-for-bar alignment is right 45% of the time; part of the rest is 4-bar loop pieces aligned at a 4-bar offset, which the annotation cannot confirm. SongFormer's labels as clusters on Harmonix: pair precision 0.78, aligned P / R 0.52 / 0.68. `structure_detail.json` has the segment similarity for a stricter threshold. |
| `intensity` | **Drive** density pacing, as an order within the song (not across songs) | Spearman 0.93 with stems, 0.74 to 0.93 without. The low end (stops, breaks: intensity near 0) is the most robust. A flat master compresses the rest (Tier C: 0.8 to 1.0 for nearly every section). |
| `silence` | **Drive**: no notes | From signal level, not a guess. |
| `chorus` / `drop` (the peak) | **Only with a check**: use it when `m2m structreview` gives no "peak label uncertain" warning (the top two repeated clusters at least 0.1 apart in intensity); otherwise use intensity directly | Synthetic: peak F 0.83 to 1.00 with oracle inputs, 0.61 to 0.91 without. `bars_selfsim` on Harmonix: precision 0.70, recall 0.65 with true beats (F 0.55 with own tempo); SALAMI F 0.10. SongFormer's `chorus`: P 0.87, R 0.90 on Harmonix; 0.54 and 0.86 on SALAMI. On the Tier C song both missed: `bars_selfsim`'s peak changed with the tempo octave and caught one of the two high points each time (peak recall 0.60 at 75 BPM, 0.33 at 150); SongFormer called the high points "verse" (peak F 0.09). |
| `drop` vs `chorus` | Display | One synthetic EDM song behind the rule. On `trap` without oracle inputs, chorus and verse came out as drop and build (label accuracy 0.12). |
| `intro`, `outro` | Display (a weak prior at most) | Position plus "quiet and unrepeated". Right on the synthetic songs; on real songs they are part of the label accuracy below. |
| `verse`, `pre-chorus`, `bridge`, `breakdown`, `build` | Display only | Heuristic names for "repeated, not the peak" and "unrepeated". Label accuracy 0.65 to 0.75 on the synthetic forms the heuristics were written for, 0.39 on Harmonix and 0.15 on SALAMI. |
| SongFormer labels | `chorus`: the peak row above. The others: display | Label accuracy 0.77 on Harmonix and 0.59 on SALAMI (second annotator 0.67), but 0.32 on the synthetic set and wrong on the Tier C song's high points. No build, drop or breakdown in its vocabulary. |
| `confidence` | Do not threshold on it yet | A mix of boundary novelty and within-cluster similarity. Never calibrated against errors. |

## Recommendation

**For the `research` default: `songformer_snap` with its own labels as clusters (profile
`r_songformer`).** Real songs are what the pipeline is for. On both real annotated sets
it beats `bars_selfsim` on every measure, by a wide margin:
- boundary F within 3 s: 0.80 against 0.66 on Harmonix, 0.62 against 0.48 on SALAMI;
- label accuracy: 0.77 against 0.39 on Harmonix.

Three conditions:

1. **A length guard, not built yet.** Peak memory is about 2.7 GiB per audio minute.
   The stage should fall back to `bars_selfsim` when a song is longer than about
   5 minutes on this machine, or when less memory is free than the song needs. Until
   then, a long song can be stopped by Claude Code's memory guard, or exhaust the
   machine.
2. **The heavy lock.** It runs at about real time on 6 threads and holds the shared lock
   for that long.
3. **A tempo map with the right downbeat.** Its boundaries are right within 3 s whatever
   the map, but they are snapped to the map's bar lines. With the comb tracker's map
   they land a beat or two off (F 0.44 within 0.5 s, against 0.75 with the true beats).
   Pair it with track T's tempo, not `dsp_comb`.

Use its labels as clusters, not the hybrid. On real songs `bars_selfsim`'s clustering
lowers repeat pair F: 0.80 to 0.71 on Harmonix, 0.64 to 0.46 on SALAMI. The hybrid was
ahead only on the synthetic set.

Keep `bars_selfsim` 0.4.1 for `permissive_only`, for the fallback and for synthetic
material. Its open problem on real songs is cutting into loops (open question 6). Its
boundaries are places where density may change, not where it must.

The one caution is `user song 1`, the only song the human annotated. There SongFormer
found 4 of 7 confirmed boundaries and `bars_selfsim` all 7. If the human's songs are
more like it than like Harmonix pop, the choice could flip back. A few more Tier C songs
would settle it cheaply.

Stems matter more than anything else inside `bars_selfsim` (aligned F 0.78 to 0.98 on
the structure set). SongFormer reads the mix. With either backend, stems feed only the
intensity, computed from the same bar features.

## What failed

Beyond the dead ends under "How it got there":

- **Pads-only music** (`soft_attack`): with no rhythm, the rhythm and energy features
  carry nothing. Label accuracy 0.17, and the verse is clustered with the outro.
- **A 4-bar pre-chorus between an 8-bar verse and a chorus** (`pop_long`) is merged into
  the verse twice. The boundary between them is real but weak, and a 12-bar section is
  almost free under the length prior.
- **Intro and outro from similar sparse material** (`edm`) land in one cluster. Labels
  are still right; aligned precision suffers.
- **Wrong metre and doubled tempo** (sensitivity table). The stage cannot detect either
  by itself.
- **Real music with a flat master** (Tier C): the peak label moves with the tempo
  octave, and it finds only one of the song's two high points either way. Section names
  disagree completely with SongFormer's. The cut at 2:30.8 is not a section change by
  ear.
- **Real songs: too many sections.** 1.5× the Harmonix annotators' count and 1.9×
  SALAMI's, mostly 4-bar loop pieces inside one annotated section (see "Results on real
  songs"). The synthetic set has no loops shorter than a section, so it never showed
  this.
- **Own tempo on real songs: the downbeat.** The comb tracker's beats are right on most
  Harmonix songs, but its bar lines start on the wrong beat. Boundaries land a beat or
  two off (F 0.33 within 0.5 s, against 0.60 with the true beats).
- **Clusters at 150 BPM on the Tier C song.** The boundaries survive the faster beat
  level; the repeats do not (aligned F 1.00 to 0.33).
- **SongFormer's memory on long songs.** About 2.7 GiB per audio minute. Claude Code's
  memory guard stopped the Tier B runs three times on the two longest songs (5:20 and
  5:27, 13 GiB), with other tracks' jobs running.
- **SongFormer on synthetic songs**: under-segments the waltz and the irregular form,
  swaps verse and chorus on `pop_varied`. Setting it up also cost three fixes: a CPU
  torchvision build, msaf's `scipy.inf`, and a Hub config MusicFM reads at load time.

## Open questions

1. **Answered by the human**: `user song 1` by ear (the Tier C reference above).
2. **Answered by measurement**: on real annotated songs SongFormer + bar snap is ahead
   of `bars_selfsim` on every measure ("Real annotated songs" above). Still open is
   whether that holds for the human's own songs (one Tier C song says no).
3. **Tempo confidence as a gate.** Should the selector ignore `repeat_cluster` when the
   tempo map's confidence is below some level? Track T's confidence would need
   calibrating against downbeat and metre errors first. On Harmonix the comb's bar
   lines miss the true downbeat on most songs even when its beats are right, so the
   gate would be about downbeat phase more than tempo.
4. **Phrase level and per-bar intensity in the format** (contract note 1).
5. **`allin1`** as a downbeat cross-check for track T as well as structure, if NATTEN
   can be built here.
6. **Tuning `bars_selfsim` on real songs.** Two candidates came out of the Harmonix
   runs:
   - the loop test at any bar length, so that a section cut into back-to-back copies of
     its own 4-bar loop counts in bar pairs;
   - a higher boundary cost.

   Neither was tried, because the 32 Harmonix songs here are the test set. SongFormer's
   712 training songs are fair for tuning `bars_selfsim`, which never saw them. Their
   audio would need the same download and alignment, about 28 MB per song. A dev split
   of 32 songs is about 0.9 GB, within the approved budget, but it is a new download.
7. **Clusters at the faster beat level.** At the human's 150 BPM, user song 1's boundaries
   match the 75 BPM run, but its repeats do not (aligned F 0.33 against 1.00). The
   bar-level similarity at 1.6 s bars puts the two hooks and the second drop in one
   cluster. If more songs are charted at the faster level, clustering on bar pairs
   too is the next thing to try.
8. **SongFormer's length guard and tempo.** Two things are needed before it is the
   default:
   - a fallback to `bars_selfsim` above a memory budget (about 2.7 GiB per audio minute);
   - its snap measured on track T's `beat_this` map instead of the comb's.

   Neither needs SongFormer to run again: the scoring reuses its saved output.

## Reproduce

```
m2m structsynth                     # tier_a_struct@0.2.0 into shared/datasets/ (deterministic)
m2m structbench --profile r_selfsim --dataset shared/datasets/tier_a_struct --oracle tempo,stems,events
m2m structbench --profile r_selfsim --dataset shared/datasets/tier_a --oracle stems,events --perturb wrong_meter
m2m structbench --profile r_songformer_hybrid --dataset shared/datasets/tier_a_struct --oracle tempo,stems,events
m2m run SONG --out DIR [--tempo-map MAP] && m2m structreview DIR   # structure.png/.svg/.txt
python -m m2m.tier_b_harmonix build  # needs shared/datasets/harmonixset/{repo,melspecs,melspecs_download}, songformdb_hx/, envs/ytdlp
python -m m2m.tier_b_salami build    # needs shared/datasets/salami/repo
m2m structbench --profile r_selfsim --dataset shared/datasets/tier_b_harmonix --variants yt --oracle tempo
m2m structbench --profile r_selfsim --dataset shared/datasets/tier_b_salami --variants mp3 --oracle ''
m2m structbench --profile r_songformer --dataset shared/datasets/tier_b_harmonix --variants yt --oracle tempo
m2m structbench --profile r_selfsim --dataset shared/datasets/tier_c_struct --variants mp3 --bpm 150
```

`--oracle ''` runs without oracle inputs. `--perturb` replaces the true map with a
perturbed copy, and `--bpm` with track T's user override at that BPM. Results go to `shared/results/R/<variant>/` by default.

## Not done: `allin1` and `build_drop`

- **`allin1`** (optional) was not attempted. Time went to SongFormer, the brief's main
  challenger. All-In-One needs NATTEN and runs Demucs internally; whether NATTEN builds
  on this CPU-only machine is unverified, and building it may need a system-level
  toolchain, which the rules say to ask about first.
- **`build_drop`** (optional) has no detector of its own. `bars_selfsim` covers part of
  it in its labels: a drop needs its low end back by 6 dB after a section with kick or
  bass 10 dB lower, and the section before a drop is a build. On `edm` this labels every
  section right (label accuracy 1.00; aligned-repeat F 0.86, because the sparse intro and
  outro land in one cluster). There is no riser or snare-roll detection,
  and the drop rule has seen one synthetic EDM song and no real one.

## Contract notes for the coordinator

1. **One flat level.** `sections` has no phrase level and no per-bar intensity. A
   selector pacing density within a 16-bar chorus has nothing to go on. `bars_selfsim`
   writes `structure_detail.json` beside `sections.json` (per-bar intensity and novelty,
   segment similarities, the similarity matrix) as a sidecar. If the selector needs it,
   an optional per-bar `intensity_curve` (or `phrases`) in `spec/` would be the clean
   way.
2. **No structure metrics in `bench/BENCHMARK.md`.** The ones here are track R's own
   (`src/m2m/structeval.py`, with their interpretation in its docstring). Invariant 6
   (5/10/20/50 ms tolerances) does not bite: the structure stage measures no time, and
   every boundary is a tempo-map bar line, so its timing error is the tempo map's (track
   T's metric). Boundaries are scored by whether the right bar line was chosen.
3. **Leaderboard.** `m2m leaderboard` has no primary metric for R (`PRIMARY` in
   `src/m2m/leaderboard.py`), and its primary is lower-is-better, so R variants would
   rank by cost alone. A suggested primary is `repeat_aligned_f` or `boundary_f_bar0`,
   higher-is-better. I did not change shared code.
4. **`bars_selfsim` replaced in place.** The Phase 0 class keeps its code as
   `bars_phase0`; the key `bars_selfsim` now names the new backend (version 0.4.1), so
   `dsp_only` and `default` pick it up without a profile change.
5. **Tier A structure set.** `tier_a_struct@0.2.0` sits beside Tier A in
   `shared/datasets/` and is generated by `m2m structsynth` (deterministic). If it
   belongs in `bench/` as an official tier, that is the coordinator's call.

## SongFormer environment

Kept outside the core, as `CLAUDE.md` requires:

```
uv venv shared/envs/songformer --python python3.11
uv pip install --python shared/envs/songformer/bin/python \
  --index-url https://download.pytorch.org/whl/cpu torch==2.4.0 torchaudio==2.4.0 torchvision==0.19.0
uv pip install --python shared/envs/songformer/bin/python numpy==1.26.4 scipy==1.15.2 \
  transformers==4.51.1 huggingface-hub==0.30.1 safetensors==0.5.3 librosa==0.11.0 \
  soundfile==0.13.1 omegaconf==2.3.0 einops==0.8.1 x-transformers==2.4.14 \
  ema-pytorch==0.7.7 loguru tqdm muq msaf==0.1.80
# weights (2.76 GB) at a pinned revision, and the one config MusicFM reads from the Hub:
shared/envs/songformer/bin/python -c "from huggingface_hub import snapshot_download, hf_hub_download; \
  snapshot_download('ASLP-lab/SongFormer', revision='a75880ed1b7375ac71860ec6c4fc9c899cf99515', \
  local_dir='shared/models/songformer/a75880e', ignore_patterns=['SongFormer.pt','SongFormer.safetensors','musicfm/figs/*']); \
  hf_hub_download('facebook/wav2vec2-conformer-rope-large-960h-ft', 'config.json', revision='6b36ef01c6443c67ae7ed0822876d091ab50e4aa')"
```

(`HF_HOME` points at `shared/models/huggingface` in this shell.) Python 3.11 instead of
the 3.10 SongFormer names: the shell forbids uv Python downloads, every other backend
environment is 3.11, and SongFormer's own README says to loosen pins if installation
fails. Two fixes were needed: torchvision must be the CPU build matching torch 2.4.0, and
msaf (imported by SongFormer's `model.py`) needs `scipy.inf`, which the worker patches
the same way SongFormer's `modeling_songformer.py` does.

Licences, from the projects' own pages (2026-12-07): SongFormer code CC BY 4.0 (model card
badge); MuQ weights CC BY-NC 4.0 (OpenMuQ/MuQ-large-msd-iter model card and the MuQ
README); MusicFM's MSD checkpoint licence not stated (unverified); the
`facebook/wav2vec2-conformer-rope-large-960h-ft` config (no weights used) Apache-2.0. The
backend is `non_commercial`, which `docs/DECISIONS.md` allows for this private project.
The weights hash (`8dcabf4e...`) matches the Hub's LFS object id.
