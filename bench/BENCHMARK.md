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
| `tier_b_rwc_p_split` | Split charts on recorded pop songs, vocals above all | 30 excerpts of 45 s of RWC-P (RWC 2.0, Zenodo 18656623; annotations rwc-music/rwc-annotations; both CC BY-NC 4.0, non-commercial use only). No stems: separated runs only. Vocal notes paired with a voicing onset of AIST's hand-adjusted F0 are timed by it (10 ms and above on these only: 10 ms frames bound the onset to about ±5 ms, docs/tracks/V/truth.md section 7); every other event is DTW-aligned MIDI, MAD about 20 ms against the F0: report it at 20 and 50 ms only. Truth notes end at the excerpt's last sample. Beat This! trained on RWC pop: the detected tempo is in-sample. |
| `tier_b_vocal_construct` | Vocal onsets in a mix, to 5 ms and below | 40 songs of 60 s on Slakh test-split backings (as `tier_b_slakh_test_split`), each with a lead vocal of real sung phrases (20 from vocadito, 20 from VocalSet's straight excerpts; both CC BY 4.0) moved by whole samples onto beats, gain −6 to +2 dB; true stems and a voice-only variant. Vocal truth is measured on the written vocal stem by `m2m.vocal_ref` (relative-level vowel onset, 10 dB below the attack peak): `truth.vocal_ref` where robust (vocadito: both annotators have the note, VocalSet: a segmented note; ±1 dB of level moves it ≤ 3 ms; same within 1 ms at either polarity), else `truth.vocal_ref_loose` (20 and 50 ms only). Singers split into calibration and evaluation groups: calibrate on the first, report on the second. Rebuilt from a committed manifest (docs/tracks/V/truth.md). |
| `tier_b_rock`, `tier_b_rock_live`, `tier_b_pop`, `tier_b_electronic`, `tier_b_rap` | Genre parity: split and whole-song charts per genre | 25 excerpts of 60 s each from GigaMIDI's curated styles (CC BY-NC 4.0, gated; non-commercial), whole songs only, at most 4 per artist, none from Lakh's matched set (Slakh rendered those). Rendered by m2m.sf2 (sample-exact) with FluidR3 GM or GeneralUser GS; true parts as stems. Truth: each note's attack start rendered alone (`truth.render`); notes rising slower than 10 to 50 % of peak in 25 ms are `truth.render_soft`, scored at 20 and 50 ms only. Tempo truth only for grid-timed MIDI; `rock_live` (drums played in) has none. No vocals (docs/tracks/B.md). |
| `tier_b_user_rock` | Rock on real recordings | The human's recordings of the rock shortlist (private: never committed or copied out of `shared/`), timed by their GigaMIDI files through m2m.align. Truth `truth.aligned_midi`: 20 and 50 ms only (aligner within 20 ms: 0.74 of RWC-P's beats). An alignment that fails the arrangement check gets no truth. |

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

### Tier H: human-made charts of the same audio

Built by our code from rhythm-game charts whose terms allow it (docs/tracks/H/sources.md):
StepMania (`tier_h_sm`), BMS rendered sample-exact from their own keysounds (`tier_h_bms`),
Clone Hero with true stems (`tier_h_ch`) and osu!mania 4K (`tier_h_osu`, the human's
download: no agent reads its contents).

- Each item is a 60 s excerpt of the song's audio in the canonical timebase, with every chart's
  notes in integer samples (`human.json`).
- Songs are split 70/30 into train and held out by a hash of the song, before any result.
  Variants may be tuned on train songs; a ranking uses held-out songs only.
- Each source's convention offset (the median lag of its notes against our onset envelope, on
  its train songs) is measured once and applied to its notes, and reported with its interval
  and spread. BMS needs none: its renders are the chart's own sounds.
- Sources are never pooled: each source, and each osu! genre, is its own column.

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

#### Ends

For events with a length (`duration_samples`): kick and 808 lengths, bass and other notes,
cymbal ring-outs. Truth with known ends only: synthesized sets (exact by construction) and
true stems, where each end is measured on the clean audio by the stated rule (MIDI note-offs
for pitched notes; the 20 dB fade point, a choke or the next hit of the same piece for drums
that ring). Pair starts one-to-one per class within 50 ms, as above; score the ends of the
pairs. The human judges a long note's release loosely, at about 100 ms or a fraction of a
beat, so ends add a 100 ms tolerance: 100 ms is the play tolerance, 5 to 50 ms the
engineering ones.

| Key | Definition |
|---|---|
| `end_within_5ms`, `end_within_10ms`, `end_within_20ms`, `end_within_50ms`, `end_within_100ms` | Fraction of paired lengths whose end is within the tolerance of the true end. Report per class (kick, 808, bass note, cymbal, hi-hat) and per true end rule where the truth has one (fade, choke, next hit). |
| `end_err_ms_signed_median`, `end_err_ms_median`, `end_err_ms_p95` | Signed median, and median and 95th percentile of the absolute end error (estimate minus truth), over the same pairs. |
| `length_recall`, `length_precision` | True lengths whose paired estimate has a length; estimated lengths whose start pairs with a true length. A length on a hit whose truth has none (a closed hi-hat, a kick under a bass guitar) counts against precision. |

Cymbals take lengths for crashes only (the human, 2026-12-11: "Crashes only"; ride hits stay
taps). The truth names the piece (General MIDI: crash 49 and 57, splash 55, china 52; ride 51,
59 and bell 53); a crash hold is a crash whose ring reaches the lattice's minimum length (150
ms). Where the truth has pieces but no ends (RWC-P's aligned MIDI), every crash hit is a crash
hold and only `crash_recall`, `crash_precision` and the per-minute keys are scored.

| Key | Definition |
|---|---|
| `crash_recall`, `crash_precision` | Crash holds whose paired cymbal estimate has a length; cymbal lengths whose start pairs with a crash hold. Ends as above, over the same pairs. |
| `ride_holds_per_min`, `other_holds_per_min` | Cymbal lengths whose start pairs with a ride hit, and cymbal lengths that pair with no crash hold (rides, hi-hats, false hits), per minute of audio. |

### Charts

| Key | Definition |
|---|---|
| `anchored_offset_ms` | Global offset of chart notes against the audio's onset envelope (cross-correlate note times with the envelope over a small lag range). |
| `density_err` | Relative error of notes per second against the tier's target. |
| `subset_consistency` | Fraction of an easier tier's notes that also appear in the next harder tier. |
| `repeat_consistency` | Agreement of bar-relative note patterns between sections sharing a repeat cluster. |
| `supported_notes` | Fraction of notes whose event has `confidence` above the selector's threshold. |
| `close_*` | Closeness to the human charts of the same audio (Tier H): see below. |

Validate each chart metric before trusting it: inject a known corruption (shift all
notes by 15, 30, 60 ms; loop one bar; delete a tier's downbeats) and confirm the metric
moves. A metric that does not react to its corruption is not reported. This follows the
ChartGenEval finding that chart-only statistics can miss whole-chart shifts and reward
looping.

### Closeness to human charts (Tier H)

Implemented in `m2m.closeness` and `m2m.scorecard` (docs/tracks/H/scorecard.md).

- **Onsets.** The notes of a chart within 20 ms of the first of them are one onset (a chord, a
  flam), as for split charts. An onset holds when any of its notes holds.
- **Matching.** Our onsets and the human chart's are matched one to one at each tolerance
  (`m2m.metrics._match`), over the human chart's first to last onset padded by 1 s.
- **Pairing.** Each human chart is paired with one of our tiers twice: by name (their Hard
  with our hard) and by density (our tier of nearest onsets per second, on a log scale). Both
  are reported.
- **Per song first.** A song's value is the mean over its human charts; intervals are 95 %
  bootstrap intervals over songs, paired between variants.

| Key | Definition |
|---|---|
| `close_{precision,recall,f1}_{5,10,20,50}ms` | Onsets matched one to one; precision over ours, recall over theirs. Headline: `close_f1_50ms` paired by density, with the other tolerances beside it. |
| `close_ceiling_f1_{5,10,20,50}ms` | The same F1 between the song's human charts adjacent in level (the easier standing in for ours): the human ceiling. |
| `event_ceiling_recall_{5,10,20,50}ms` | The share of the human onsets that any event of ours (before selection) matches: what no selection can exceed. |
| `close_density_ratio`, `close_density_corr` | Our onsets per second over theirs; correlation of onset counts in 8 s windows. |
| `close_hold_{precision,recall}`, `close_hold_end_within_{5,10,20,50,100}ms` | Holds over onset pairs matched at 50 ms; ends of pairs where both hold. |
| `close_offset_ms`, `close_pair_mad_ms`, `close_pair_p95_ms` | Median and spread of the matched pairs' signed error at 50 ms: diagnostics separating timing from choice. |
| `keysound_{precision,recall}_{5,10,20,50}ms`, `keysound_timing_p95_ms`, `keysound_timing_bias_ms` | BMS: our onsets against the exact attacks of the rendered keysounds (−30 dB of each keysound's peak). Exact truth on whole real songs. |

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
| `part_hold_precision_*ms`, `part_hold_recall_*ms`, `part_sustain_coverage`, `part_hold_spill` | Track C's hold metrics (`m2m.chartmetrics`: a hold matches a sustained truth sound whose onset is within the tolerance of its start and whose end is within max(100 ms, 20 %) of its end; recall over sounds at least the tier's minimum length), with a chart's holds matched only to its own part's sustained sounds, and a drum chart's kick holds to the bass part's (the 808 or bass note the kick starts), and its cymbal holds to the drum part's crash holds and its hi-hat holds to its ringing open hi-hats (Ends). A ride rings but is a tap: a truth cymbal hit named `ride` is no sustained sound. Tier B's truths give cymbals no length: there the crash holds are track E's ring truth beside the case's truth (`truth.rings.json`, `scripts/track_e/ring_truth.py`: the ring bench's crash rings, `m2m.ring`'s fade and choke rules on the true drum stem, bounded on B's renders by the crash note rendered alone), and a song with ring truth scores every hold, a crash hold where no crash rings counting as a false one. Where a truth measures no drum ring (no true drum stem: RWC-P), cymbal and hi-hat holds are unscored, counted as `holds_unscored`, never spill. |
| `part_hold_end_within_5ms` ... `part_hold_end_within_100ms` | Of the holds matched by start alone (the onset tolerance, no end condition): fraction whose end is within each tolerance of the true end, at 5, 10, 20, 50 and 100 ms. |

Genre parity. Report each genre set (`tier_b_rock`, `tier_b_rock_live`, `tier_b_pop`,
`tier_b_electronic`, `tier_b_rap`) beside `tier_b_slakh_test_split` and `tier_b_rwc_p_split`,
with the same profile, tier and oracle, at 5, 10, 20 and 50 ms, per part and for the
whole-song chart, each with a 95 % percentile bootstrap interval over that set's own songs
(`scripts/split_bench.py parity`). Sets are compared side by side, never pooled.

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
   Where tight truth is under half of a part's truth onsets, the second key is
   `part_f1_10ms` (all truth) instead, and `part_f1_tight_10ms` is reported beside it.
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
| `dsp_only` | No neural models: spectral-flux onsets on the mixture, comb-filter tempo. The floor. |
| `no_separation` | Neural tracker and transcribers on the mixture only. |
| `modular_full` | Separation, neural tracker, transcribers, refinement, structure. The report's recommendation. |
| `permissive_only` | Best chain using only permissively licensed code and weights. |
| `e2e_reference` | An end-to-end generator's output converted into the canonical format. |

Comparing `modular_full`, `no_separation` and `e2e_reference` on identical songs is the
head-to-head the literature lacks.
