# Track R: structure, repetition and intensity

Branch `track-r-structure`. Question: are sections and repeats reliable enough to drive
selection? Short answer: **bar-aligned boundaries and repeat clusters, yes, when the tempo
map's bar lines and metre are right; intensity, yes; functional labels, only as display.**

- **Recommended default: `bars_selfsim` 0.3.0** (permissive, no weights, a few seconds
  per song). With the true tempo map and stems it scores boundary F 0.97 to 0.98 on the
  exact bar line and repeat-aligned F 0.98 to 1.00, on Tier A and on a new six-song
  synthetic structure set. The Phase 0 floor scored boundary F 0.00 and 0.73.
- **The tempo map decides.** A wrong metre wipes out repeat alignment (aligned F 1.00 to
  0.00 on Tier A). A doubled tempo doubles the number of sections.
- **SongFormer + bar snap** works and is wired in, but it is not the default. On the
  synthetic set it is clearly behind (boundary F 0.77, aligned F 0.28, labels 0.32).
  That set is out of its domain, though. On the one real song the human annotated by
  ear, it is behind as well: 4 of 7 confirmed boundaries against `bars_selfsim`'s 7, and
  repeat-aligned F 0.20 against 1.00. It is 20 to 30× slower, needs 4 to 6 GB, and its
  weights are non-commercial.
  Its one measured strength is that its boundaries do not depend on the tempo map.
- **Labels for the selector:** see "What the selector can trust" below.

## What was built

| Piece | Where | What it does |
|---|---|---|
| `bars_selfsim` 0.3.0 | `src/m2m/structure.py`, `src/m2m/backends/structure_selfsim.py` | The baseline the brief asks for, label-free and licence-free (MIT, no weights). |
| `bars_phase0` | `src/m2m/backends/structure_bars.py` | The Phase 0 floor, renamed from `bars_selfsim` and kept for comparison. |
| `songformer_snap` | `src/m2m/backends/structure_songformer.py`, `src/m2m/songformer_worker.py` | Challenger: SongFormer sections and labels snapped to bar lines. Two variants (clusters from labels, or from bar self-similarity). |
| Structure metrics and `m2m structbench` | `src/m2m/structeval.py` | Boundary hit rate at bar resolution, repeat-cluster agreement, labels, intensity, and tempo-map perturbations. |
| Synthetic structure set and `m2m structsynth` | `src/m2m/synth_structure.py` | Six longer song forms on Tier A's sound generator, with exact truth. |
| `m2m structreview` | `src/m2m/structreview.py` | Tier C review: self-similarity image with boundaries, labelled SVG, text summary. |
| Profiles | `profiles/r_*.yaml` | `r_phase0`, `r_selfsim`, `r_selfsim_nostems`, `r_songformer`, `r_songformer_hybrid`. `dsp_only` (and so `default`) now runs `bars_selfsim` 0.3.0. |
| Tests | `tests/test_structure.py` | Metrics with corruption checks, perturbations, segmentation pieces, the backend on a small A B A B song, the review image, the structure set's truth. |

Nothing in `spec/`, `bench/BENCHMARK.md` or another stage was changed. `src/m2m/cli.py`
gained three subcommands (`structbench`, `structsynth`, `structreview`).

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
- **Tier C**: `shared/datasets/user_songs/bladee.mp3`, no ground truth; review image and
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
by `m2m structbench` at commits `e269355` and `6adc7af`. The second only added a warning
to `m2m structreview`. Both were made before the branch was rebased onto main (Track E,
`135f62d`), where they became `ac43d01` and `ed79f7f`. The structure code, the
structure metrics and the `r_*` and `dsp_only` profiles are byte-identical across the
rebase. Main changed event matching in `metrics._match` and the lattice (defaults kept).
The structure metrics match boundaries with `mir_eval` and report no event timing, so
nothing was re-run. Six songs per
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
| `bars_selfsim`, no stems or events | oracle t, s, e | 0.92 [0.87, 0.97] | 0.92 | 0.93 | 0.72 [0.60, 0.86] | 0.80 | 0.93 | 0.93 | 0.98 |
| `bars_selfsim` | oracle tempo | 0.92 [0.87, 0.97] | 0.92 | 0.93 | 0.72 [0.60, 0.86] | 0.78 | 0.93 | 0.91 | 0.98 |
| `bars_selfsim` | no oracle | 0.94 [0.90, 0.97] | 0.94 | 0.89 | 0.75 [0.60, 0.90] | 0.75 | 0.91 | 0.90 | 0.93 |
| `songformer_snap` (labels) | oracle t, s, e | 0.77 [0.65, 0.90] | 0.77 | 0.60 | 0.28 [0.08, 0.55] | 0.32 | 0.32 | 0.76 | 0.89 |
| `songformer_snap` (hybrid) | oracle t, s, e | 0.77 [0.65, 0.90] | 0.77 | 0.79 | 0.58 [0.31, 0.81] | 0.32 | 0.32 | 0.76 | 0.89 |
| `songformer_snap` (labels) | no oracle | 0.77 [0.65, 0.90] | 0.77 | 0.59 | 0.27 [0.08, 0.55] | 0.32 | 0.32 | 0.73 | 0.92 |

Per song, `bars_selfsim` with oracle inputs gets every boundary and repeat on all
twelve songs except three. `soft_attack` (pads only, nothing rhythmic) scores boundary
F 0.80 and label accuracy 0.17. `pop_long` merges its 4-bar pre-chorus into the verse
(boundary F 0.88). `edm` puts its sparse intro and outro in one cluster (aligned F
0.86). On `irregular` one label is off (0.91).

Without stems, repeat-aligned F falls from 0.98 to 0.72 on the structure set. The drums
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
| structure set | wrong_meter | 0.83 [0.75, 0.90] | 0.83 | 0.77 | **0.50** [0.31, 0.70] | 0.60 | 0.84 | 0.81 | 0.95 |
| structure set | double_tempo | 0.65 [0.57, 0.73] | 0.65 | 0.93 | 0.59 [0.44, 0.74] | 0.70 | 0.66 | 0.88 | **2.02** |
| structure set | half_tempo | 0.95 [0.90, 1.00] | 0.95 | 0.95 | 0.49 [0.43, 0.55] | 0.96 | 0.99 | 0.92 | 0.93 |
| structure set, `songformer_snap` | shift_beat | 0.77 [0.65, 0.90] | 0.77 | 0.60 | 0.28 [0.08, 0.55] | 0.32 | 0.32 | 0.76 | 0.89 |
| structure set, `songformer_snap` | wrong_meter | 0.77 [0.65, 0.90] | 0.77 | 0.60 | 0.21 [0.06, 0.41] | 0.32 | 0.32 | 0.75 | 0.89 |

- **Wrong metre is the damaging error.** Bars of the wrong length straddle the real
  phrase, so no two bars line up. On the 20-bar Tier A songs every repeat is lost
  (aligned F 0.00) and labels collapse to "bridge". Longer songs keep half.
- **A one-beat shift costs boundaries on the short songs.** Tier A drops to 0.74 at
  the bar line and 0.89 within a bar; the longer songs keep 0.97. Section content barely suffers (aligned F 0.93): the bars are
  still the right length, so repeats still line up.
- **Double tempo over-segments.** Twice the bar lines at the same per-line cost gives
  twice the sections on the longer songs (2.02×). Recall stays, precision goes. On the
  Tier C song the same thing happens (below).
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
6 threads, and 3.8 to 6.4 GB peak RSS (worker's own timings, eight songs). Two runs on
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

### Tier C: `bladee.mp3`

Cloud rap / electronic, 2:40, a heavily limited master (loudness range 3.8 LU,
`docs/DECISIONS.md`). Tempo map: track T's `beat_this` map from its own run on this song
(75 BPM, 51 bars, confidence 0.44), copied to
`shared/cache/track_r/tierc/bladee.tempo_map.beat_this.json`. Every run's review files are
in `shared/cache/track_r/tierc/<run>/structure.{png,svg,txt}` (open the SVG for labels).
Nothing there leaves `shared/`.

`bars_selfsim` 0.3.0 on the 75 BPM map (`tierc/bladee/structure.txt`):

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

**Same song, tempo octave changed.** With the map doubled to 150 BPM (`tierc/bladee_x2`)
and with the pipeline's own comb tempo (150.04 BPM, confidence 0.11,
`tierc/bladee_owntempo`), scored against the 75 BPM chart with the benchmark's metrics:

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

**SongFormer on the same song** (`tierc/bladee_r_songformer`, `_hybrid`,
`bladee_r_songformer_x2`; 255 s of inference for 2:40 of audio, 6.4 GB peak memory).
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
`shared/datasets/tier_c_struct/bladee/truth.structure.json` (`tier_c_struct@0.1.0`), on
the 75 BPM map the questions were asked on. Its sections are 0:00 (A, peak), 0:26, 0:38.8
(B), 0:51.6, 0:58 (A, peak), 1:30 (peak), 2:08.4 and 2:14.8 (B, to the end). The index
points at the song in `user_songs/`, so nothing is copied. Scoring:

```
m2m structbench --profile P --dataset shared/datasets/tier_c_struct --variants mp3 --oracle tempo
```

`--oracle tempo` means the 75 BPM map. The doubled map is `--perturb double_tempo`, and
"own tempo" is `--oracle ''` (the comb tracker finds 150.04 BPM). Result files are at
commit `5a6ada1`.

| backend | tempo map | boundary P / R / F (bar line) | sections (ref 8) | repeat pair F | repeat aligned P / R / F | peak P / R / F |
|---|---|---|---|---|---|---|
| `bars_phase0` | 75 BPM | 0.67 / 0.29 / 0.40 | 4 | 0.59 | – / 0.00 / 0.00 | – / 0.00 / 0.00 |
| **`bars_selfsim`** | 75 BPM | 0.88 / **1.00** / **0.93** | 9 | **0.94** | 1.00 / 1.00 / **1.00** | 1.00 / 0.60 / **0.75** |
| `songformer_snap` (labels) | 75 BPM | 0.40 / 0.57 / 0.47 | 11 | 0.52 | 0.12 / 0.83 / 0.20 | 0.12 / 0.07 / 0.09 |
| `songformer_snap` (hybrid) | 75 BPM | 0.40 / 0.57 / 0.47 | 11 | 0.56 | 0.33 / 0.67 / 0.44 | 0.12 / 0.07 / 0.09 |
| `bars_selfsim` | 150 BPM (doubled) | 0.30 / 1.00 / 0.47 | 24 | 0.60 | 0.12 / 0.67 / 0.20 | 1.00 / 0.20 / 0.33 |
| `bars_selfsim` | own comb tempo | 0.30 / 1.00 / 0.47 | 24 | 0.61 | 0.12 / 0.67 / 0.20 | 1.00 / 0.20 / 0.33 |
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
- **At 150 BPM**, `bars_selfsim` keeps every confirmed boundary but adds 16 more
  (precision 0.30, 7 of 23). Its peak moves to 1:49-2:08, which lies inside a real high point
  (precision 1.00, recall 0.20). SongFormer does not move.

One song, and a reference built partly from one method's output. But where the
reference is unbiased (repeats, high points, boundary recall), `bars_selfsim` on the
right map is clearly ahead. This agrees with the synthetic results and with the
recommendation below.

## What the selector can trust

Under one condition first: the tempo map's metre and downbeat are right. When the map's
confidence is low (the Tier C song: 0.44), treat everything below as display, or use
only what two independent methods agree on.

| Output | Use | Why |
|---|---|---|
| Section boundaries | **Drive** pacing: where density may change, where a pattern may restart | Boundary F 0.97 to 0.98 at the bar line with the true map and stems, 0.88 to 0.93 without stems. Every boundary is a bar line by construction. |
| `repeat_cluster` | **Drive** pattern reuse, copying bar *k* of one section to bar *k* of another in the same cluster, only when both have the same bar count | Aligned F 0.98 to 1.00 with stems, 0.72 to 1.00 without (the 0.72 is the longer songs). Falls to 0.00 to 0.50 with a wrong metre. `structure_detail.json` has the segment similarity for a stricter threshold. |
| `intensity` | **Drive** density pacing, as an order within the song (not across songs) | Spearman 0.93 with stems, 0.74 to 0.93 without. The low end (stops, breaks: intensity near 0) is the most robust. A flat master compresses the rest (Tier C: 0.8 to 1.0 for nearly every section). |
| `silence` | **Drive**: no notes | From signal level, not a guess. |
| `chorus` / `drop` (the peak) | **Only with a check**: use it when `m2m structreview` gives no "peak label uncertain" warning (the top two repeated clusters at least 0.1 apart in intensity); otherwise use intensity directly | Peak F 0.83 to 1.00 with oracle inputs, 0.61 to 0.91 without. On the Tier C song it moved to another part when the tempo octave changed. Both parts were real high points, but each run found only one (peak recall 0.60 and 0.20 against the human's reference). |
| `drop` vs `chorus` | Display | One synthetic EDM song behind the rule. On `trap` without oracle inputs, chorus and verse came out as drop and build (label accuracy 0.12). |
| `intro`, `outro` | Display (a weak prior at most) | Position plus "quiet and unrepeated". Right on the synthetic songs, unverified on real ones. |
| `verse`, `pre-chorus`, `bridge`, `breakdown`, `build` | Display only | Heuristic names for "repeated, not the peak" and "unrepeated". Label accuracy 0.65 to 0.75 without oracle inputs, on forms the heuristics were written for. |
| SongFormer labels | Display only | Label accuracy 0.32 on the synthetic set (out of domain). 0.00 agreement with `bars_selfsim` on the Tier C song. No build, drop or breakdown in its vocabulary. |
| `confidence` | Do not threshold on it yet | A mix of boundary novelty and within-cluster similarity. Never calibrated against errors. |

## Recommendation

`bars_selfsim` 0.3.0 as the structure stage of `default` (it already is, through
`dsp_only`). It is the best measured, permissive, needs no weights, and runs in seconds.
Keep `r_songformer_hybrid` as an opt-in profile. If a selector later wants a second
opinion when the tempo map's confidence is low, SongFormer's tempo-independent
boundaries are the natural cross-check (see the Tier C comparison). Do not use
SongFormer's labels as cluster identities: the hybrid, with `bars_selfsim`'s clustering,
doubles its aligned F.

Stems matter more than anything else inside this stage (aligned F 0.72 to 0.98 on the
structure set). The default profile should give the structure stage real stems once
track S has a separator.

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
- **SongFormer on synthetic songs**: under-segments the waltz and the irregular form,
  swaps verse and chorus on `pop_varied`. Setting it up also cost three fixes: a CPU
  torchvision build, msaf's `scipy.inf`, and a Hub config MusicFM reads at load time.

## Open questions

1. **Answered by the human**: `bladee.mp3` by ear (the Tier C reference above).
2. **Real annotated songs.** The human approved Harmonix Set and SALAMI: see "Real
   annotated songs" below.
3. **Tempo confidence as a gate.** Should the selector ignore `repeat_cluster` when the
   tempo map's confidence is below some level? Track T's confidence would need
   calibrating against downbeat and metre errors first.
4. **Phrase level and per-bar intensity in the format** (contract note 1).
5. **`allin1`** as a downbeat cross-check for track T as well as structure, if NATTEN
   can be built here.

## Reproduce

```
m2m structsynth                     # tier_a_struct@0.2.0 into shared/datasets/ (deterministic)
m2m structbench --profile r_selfsim --dataset shared/datasets/tier_a_struct --oracle tempo,stems,events
m2m structbench --profile r_selfsim --dataset shared/datasets/tier_a --oracle stems,events --perturb wrong_meter
m2m structbench --profile r_songformer_hybrid --dataset shared/datasets/tier_a_struct --oracle tempo,stems,events
m2m run SONG --out DIR [--tempo-map MAP] && m2m structreview DIR   # structure.png/.svg/.txt
```

`--oracle ''` runs without oracle inputs. `--perturb` replaces the true map with a
perturbed copy. Results go to `shared/results/R/<variant>/` by default.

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
   `bars_phase0`; the key `bars_selfsim` now names the new backend (version 0.3.0), so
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
