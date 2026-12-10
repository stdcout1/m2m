# Benchmark protocol

Every parallel track measures its variants with this protocol and writes results in
one shape, so variants built in different worktrees can be ranked on one leaderboard.
Change this file only on `main`.

Why it exists: the research found no published measurement of beat, onset or
separation timing below 50 ms, and no head-to-head comparison of modular and
end-to-end charting (`research/report.md`). The decisions this project needs are
exactly those numbers, so the pipeline has to produce them itself.

## Accuracy budget

Working targets inferred in the report from rhythm-game judgement windows (top windows
are about 16 to 22 ms). They are engineering targets, not published thresholds.

| Quantity | Target |
|---|---|
| Global offset error | within 3 ms |
| BPM error on constant-tempo music | within 0.01 BPM |
| Per-event timing error, standard deviation | about 5 ms |
| Per-event timing error, 99th percentile | under 12 ms |

## Datasets

Three tiers. Tier A gates merges. Tiers B and C decide winners.

### Tier A: synthetic, generated in the repo

Built in Phase 0 by the coordinator (`bench/synth`). No downloads, deterministic from a
seed, ground truth exact to the sample and stored in the canonical chart format.

Required cases:

| Case | Purpose |
|---|---|
| Click track at integer BPM (120, 150, 174) | Tempo and offset recovery; backend bias calibration |
| Click track at fractional BPM (93.5, 128.37) | Tempo fit without integer snapping |
| Synthetic song: drums + bass + pad + lead, 4/4 | End-to-end: events, sections with repeats, intensity |
| Same with a tempo change mid-song | Multi-anchor tempo map |
| Same in 3/4, and with swing or triplets | Metre and snap-divisor choice |
| Same with a pickup before beat 0 | Negative beats, downbeat phase |
| Soft-attack material (slow pads, bowed-style envelopes) | Honest failure case for onset timing |
| Each of the above encoded to MP3 at 128 and 320 kbps | Stage 0 decode alignment |

Synthesise drum sounds in code (sine-sweep kick, filtered-noise snare and hats) so no
sample packs are needed. Randomise levels and add mild reverb or compression in some
cases, or every variant will look perfect.

Synthetic scores overstate real performance. Use them to catch regressions and
calibrate bias, not to pick winners.

### Tier B: real audio with exact ground truth

Download only what a track needs, into `shared/datasets/`. Confirm each licence on the
dataset's own page before use, and ask the human before any download over about 5 GB.

| Dataset | Use | Notes from the research |
|---|---|---|
| E-GMD | Drum onset timing at tight tolerances | 444.5 hours, audio aligned to MIDI within 2 ms, CC BY 4.0. Use a fixed random subset. |
| Slakh2100 | Events inside mixes, separation effect | Synthesised mixes with MIDI. Slakh2100-redux: Zenodo 4599666, CC BY 4.0, one 104 GB tarball of 44.1 kHz FLAC (1,289 train, 270 validation, 151 test songs; 390 omitted duplicates). Basic Pitch trained on the train split. |
| MDB Drums, ENST | Drum classes in real mixes | Annotation timing is looser; report at 20 and 50 ms only. |
| `tier_b_slakh_split` | Split charts: each instrument's notes in a mix | 20 BabySlakh excerpts (CC BY 4.0), 60 s, true parts as stems, per-stem MIDI truth shifted by each stem's measured onset latency (docs/tracks/SPLIT.md). Truth notes end at the excerpt's last sample (0.2.0), as chart lengths do. Timing at 5 and 10 ms on aligned stems only. Training split of Slakh: Basic Pitch saw it. |
| `tier_b_slakh_test_split` | Split charts on songs Basic Pitch did not train on | 32 excerpts of 60 s from the Slakh2100-redux test split (CC BY 4.0) at 44.1 kHz, chosen by a seeded shuffle; true parts as stems; truth as `tier_b_slakh_split` (ends included), with each stem's latency measured at 44.1 kHz (docs/tracks/SPLIT.md). Timing at 5 and 10 ms on aligned stems only. The separator's training data is not disclosed. |
| `tier_b_rwc_p_split` | Split charts on recorded pop songs, vocals above all | 30 excerpts of 45 s of RWC-P (RWC 2.0, Zenodo 18656623; annotations rwc-music/rwc-annotations; both CC BY-NC 4.0, non-commercial use only). No stems: separated runs only. Vocal notes paired with a voicing onset of AIST's hand-adjusted F0 are timed by it (5 and 10 ms on these only); every other event is DTW-aligned MIDI, MAD about 20 ms against the F0: report it at 20 and 50 ms only. Truth notes end at the excerpt's last sample. Beat This! trained on RWC pop: the detected tempo is in-sample. |

To test separation, build mixes whose drum part comes from E-GMD and whose backing
comes from Tier A or Slakh, so the drum ground truth stays exact.

### Tier C: human charts as reference

Supplied by the human in `shared/datasets/user_songs/`: audio plus, where available,
a human chart (`.osu`, `.sm`/`.ssc`). Do not download copyrighted audio.

- Timing points in `.osu` files and BPM/offset in simfiles are human-verified tempo
  maps. They are the most relevant sync ground truth available.
- Hit objects and steps are reference charts for selection metrics.
- Human sync follows a perceptual convention that can sit a few milliseconds from any
  detector. Report the signed offset; do not treat a small constant as error until it
  has been characterised.

## Metrics

Names are fixed. Report `null` for a metric a track cannot compute.

### Tempo and sync

| Key | Definition |
|---|---|
| `bpm_abs_err` | Absolute error of derived segment BPM against ground truth, mean over segments. |
| `offset_err_ms` | Signed error of the first anchor's time. |
| `grid_err_ms_median`, `grid_err_ms_p95`, `grid_err_ms_p99` | For every ground-truth beat, absolute distance to the predicted grid position of the same beat index. |
| `grid_hit_5ms`, `grid_hit_10ms`, `grid_hit_20ms`, `grid_hit_50ms` | Share of those ground-truth beats whose distance is within the tolerance. |
| `grid_err_t_ms_median`, `grid_err_t_ms_p95`, `grid_hit_t_5ms` ... `grid_hit_t_50ms` | The same ground-truth beats, each measured to the nearest predicted grid beat whatever its index. For real songs (Tier B), whose beat numbering rarely matches the truth's. Blind to octave and whole-beat phase errors, which `octave_ok` and `downbeat_phase_ok` report. Human-annotated truth carries a per-song convention offset, included here. |
| `downbeat_phase_ok` | Fraction of songs where beat 0 lands on a true downbeat. |
| `meter_ok` | Fraction of songs with the right beats per bar. |
| `octave_ok` | Fraction of songs at the right metrical level (not half or double tempo). |

### Events

Match predictions to ground truth one-to-one per class (`mir_eval.onset.f_measure`
style matching) at each tolerance.

| Key | Definition |
|---|---|
| `f1_5ms`, `f1_10ms`, `f1_20ms`, `f1_50ms` | F-measure at each tolerance. Also `precision_*`, `recall_*`. Report per class and micro-averaged. |
| `timing_bias_ms` | Mean signed error of pairs matched at 50 ms. |
| `timing_mad_ms` | Median absolute error of those pairs, after removing the bias. |
| `timing_sd_ms`, `timing_p95_ms`, `timing_p99_ms` | Spread of those pairs, after removing the bias. |

Report raw-detector times and refined times separately, so the refinement step can be
judged apart from the detector.

### Charts

| Key | Definition |
|---|---|
| `anchored_offset_ms` | Global offset of chart notes against the audio's onset envelope (cross-correlate note times with the envelope over a small lag range). |
| `density_err` | Relative error of notes per second against the tier's target. |
| `subset_consistency` | Fraction of an easier tier's notes that also appear in the next harder tier. |
| `repeat_consistency` | Agreement of bar-relative note patterns between sections sharing a repeat cluster. |
| `supported_notes` | Fraction of notes whose event has `confidence` above the selector's threshold. |
| `ref_f1_25ms` | Note-onset F-measure against a human chart of similar density, where one exists. |

Validate each chart metric before trusting it: inject a known corruption (shift all
notes by 15, 30, 60 ms; loop one bar; delete a tier's downbeats) and confirm the metric
moves. A metric that does not react to its corruption is not reported. This follows the
ChartGenEval finding that chart-only statistics can miss whole-chart shifts and reward
looping.

### Split charts

For files with per-instrument charts (`instrument` set). A chart of instrument X is matched
one-to-one only against truth events of part X. An onset is a chart's notes, or a part's
truth events, within 20 ms of the first of them (a chord, a strum, a flam); a chart's notes
are timed by its `time_basis`. Keys carry the instrument and tier:
`<key>@<instrument>.<tier>`.

| Key | Definition |
|---|---|
| `part_precision_*ms`, `part_recall_*ms`, `part_f1_*ms` | At 5, 10, 20, 50 ms, against the chart's own part. `*_tight`: truth whose timing is known to 3 ms only (others and their matches ignored). |
| `part_timing_bias_ms`, `part_timing_p95_ms`, `part_timing_p99_ms` | Of pairs matched at 50 ms, as in Events; `_tight` as above. |
| `part_precision_pitched_*ms` | Pitched charts against every pitched part: the gap to `part_precision` is notes given to the wrong instrument. |
| `bleed_rate` | Unmatched chart onsets within 50 ms of another part's truth. Busy songs put onsets of some part near any time, so report it beside the same variant on true stems (`--oracle stems`), its floor. |
| `presence_precision`, `presence_recall` | Over (song, part): charted versus playing (at least 16 truth onsets). |
| `lane_contour_agreement`, `lane_reversal_rate` | Successive single-note onsets where the true pitch moves: the lane moves the same way; the opposite way. |
| `drum_lane_accuracy` | Drum notes whose lane's kit piece sounds at that onset. |
| `part_hold_precision_*ms`, `part_hold_recall_*ms`, `part_sustain_coverage`, `part_hold_spill` | Track C's hold metrics (`m2m.chartmetrics`: a hold matches a sustained truth sound whose onset is within the tolerance of its start and whose end is within max(100 ms, 20 %) of its end; recall over sounds at least the tier's minimum length), with a chart's holds matched only to its own part's sustained sounds, and a drum chart's kick holds to the bass part's (the 808 or bass note the kick starts). |

### Cost and licence

| Key | Definition |
|---|---|
| `wall_s_per_audio_min` | Wall-clock seconds per minute of audio, with device named. |
| `peak_rss_mb`, `peak_vram_mb` | Peak memory. |
| `download_mb` | Model weights fetched. |
| `license_class` | `permissive`, `non_commercial`, or `unverified`, taking the most restrictive component. |

## Result files

One JSON file per run, matching `bench/result.schema.json`, written to

```
shared/results/<track>/<variant>/<UTC timestamp>_<git short sha>.json
```

`shared/` is one directory linked into every worktree, so results from all tracks are
visible everywhere without merging. The coordinator copies the result files behind
each decision into `bench/results/` on `main` and regenerates
`docs/LEADERBOARD.md` from them.

Each result names the dataset, its tier, the item count and the exact item list hash,
so two variants are only ranked against each other on identical items.

## Decision rules

1. A variant must pass every Tier A gate to be eligible. Split charts take the event
   timing gate per instrument instead: `part_timing_p99_ms_tight` of the instrument's hardest
   chart, on the clean cases, under the same limit. A variant is eligible for the
   instruments that pass; the tempo gates apply to it whole. An instrument without Tier A
   truth (today guitar, piano, vocals) is not gated, and results say so.
2. Rank on Tier B and C. Primary: `timing_p95_ms` (events) or `grid_err_ms_p95`
   (tempo; `grid_err_t_ms_p95` on real songs). Then `f1_10ms`. Then cost. Then licence class.
   Split charts rank per instrument on the hardest tier, on truth known to 3 ms:
   `part_timing_p95_ms_tight`, then `part_f1_tight_10ms`, then cost, then licence class.
   A variant may win some instruments only.
3. A variant wins only if its lead exceeds the bootstrap 95% interval over songs.
   Otherwise keep the simpler or more permissive one.
4. Keep every eligible variant selectable as a backend. Profiles choose among them.
5. Record each decision, with the numbers, in `docs/DECISIONS.md`.

## Whole-pipeline profiles

A profile is one backend per stage (`profiles/*.yaml`). Benchmark profiles end to end
on the same items as well as stage by stage. At minimum:

| Profile | What it tests |
|---|---|
| `dsp_only` | No neural models: HPSS, spectral-flux onsets, comb-filter tempo. The floor. |
| `no_separation` | Neural tracker and transcribers on the mixture only. |
| `modular_full` | Separation, neural tracker, transcribers, refinement, structure. The report's recommendation. |
| `permissive_only` | Best chain using only permissively licensed code and weights. |
| `e2e_reference` | An end-to-end generator's output converted into the canonical format. |

Comparing `modular_full`, `no_separation` and `e2e_reference` on identical songs is the
head-to-head the literature lacks.
