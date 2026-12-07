# Track S: separation and its effect on timing

Status: DRAFT (numbers pending: separator calibration, matrices, determinism).

## Recommendation

(pending)

## What was built

| Piece | Where | Notes |
|---|---|---|
| `stems.hpss` | `src/m2m/backends/stems_hpss.py` | Median-filter HPSS (Fitzgerald 2010) in scipy: percussive -> `drums`, harmonic -> `other`. MIT, no weights. STFT/iSTFT pair is sample-exact, so stems are aligned by construction. |
| `stems.htdemucs_ft` | `src/m2m/backends/stems_audio_separator.py` | Demucs v4 fine-tuned via audio-separator 0.49.1. Weights licence `unverified` (Demucs archived, weight licence disputed). Four stems. |
| `stems.bs_roformer_sw` | same | BS-RoFormer SW (six stems: vocals, drums, bass, guitar, piano, other) via audio-separator. Licence `unverified`. |
| energy flags | `src/m2m/separation.py`, `pipeline.Pipeline.run_stems` | Per stem: rms dBFS, level relative to the mixture, share of active 100 ms frames; stems that fail are listed in `stems.json` and skipped by later stages. |
| timing sources | `src/m2m/timing_source.py` | `mixture_full`, `mixture` (band-limited to the instrument), `stem`, `stem_band`, `hybrid`; per-(source, class) biases in `calibration/timing_source.json`. |
| lattice hook | `src/m2m/lattice.py` setting `timing_source` | Opt-in; default `None` keeps the lattice's own rule unchanged. With a source set, the separator's per-stem shift (its calibration file) is removed too. |
| harness | `src/m2m/sepeval.py`, `m2m sepeval ...` | Source calibration, separator calibration (`m2m calibrate stems.<key>`), the matrix (oracle candidates and a real detector), determinism and shift checks, Tier C diagnostic, summary tables. |
| Tier B | `src/m2m/egmd.py`, `m2m egmd` | E-GMD grooves (real recorded drums) mixed with synthesized backing on each groove's own grid, plain and look-ahead limited. |
| drum sub-stems | `sepeval.drum_substems`, `m2m sepeval substems` | Harness only: MDX23C DrumSep (aufr33, jarredou) via audio-separator splits a drum stem into kick, snare, toms, hi-hat, ride, crash (ride and crash summed as `cymbals`); licence `unverified`. Timing source `substem` refines each drum class on its own sub-stem; biases in `calibration/timing_source.substem.json`. Not a chart stem (see Notes for the coordinator). |
| profiles | `profiles/s_*.yaml` | `s_hpss`, `s_hpss_hybrid` (flux on both HPSS stems: the documented failure); `s_hpss_drums`, `s_hpss_drums_hybrid` (percussive stem only); `s_htdemucs_ft`, `s_bs_roformer` (flux on the neural stems). |

How the audio-separator backends run (every choice is about time or repeatability):

- In a separate environment, `shared/envs/audio-separator` (torch 2.15.0+cpu, torchvision
  0.29.2+cpu from the PyTorch CPU index; the PyPI torchvision wheel does not load against the
  CPU torch). A subprocess per call, under `flock shared/cache/heavy.lock`, torch capped at
  6 threads, one interop thread, deterministic algorithms requested, `random`/numpy/torch
  seeded.
- `Separator.separate_numpy` on the canonical audio as an array: no second decode of
  anything, and not the long-file chunk mode (which concatenates without crossfade). The
  models' own overlap-add segmenting (Demucs `overlap` 0.25, MDXC default overlap) is used.
- Input copy loudness-normalised to -14 LUFS (stage 0's measurement), capped so the sample
  peak stays at or below -1 dBFS; the gain is undone on the stems. Per-stem peak
  normalisation (`normalization_threshold`) is off, so stems stay at the mixture's scale.
- Resampled to 44.1 kHz with a linear-phase polyphase filter only when the canonical rate
  differs, and back to exactly the canonical length.

## Method

### Two matrices

1. **Oracle candidates** (`m2m sepeval matrix`). The candidates are the true events, each
   moved by seeded uniform jitter of +-10 ms, so the detector plays no part: each cell
   measures only how well a (separator, timing source) pair recovers the attack from a
   wrong start. The jitter is the same in every cell. The `raw_*` metrics in each result
   file are the jittered candidates themselves, the floor any source must beat.
2. **Fixed real detector** (`m2m sepeval matrix --detector flux`). `events.flux` (default
   parameters, its calibrated bias removed) runs on each separator's drum and bass stems
   (`none`: on the mixture, full band for drums, 30-400 Hz for bass), and the same timing
   sources then refine each onset. Matched class-agnostically per group against that
   stem's true onsets, with hits within 5 ms merged to the earliest (a kick and a hi-hat
   together are one onset for a class-agnostic detector). Detections of other instruments
   count as false positives, so this matrix also shows whether a stem cleans up detection.

Every cell refines with the lattice's rule (SuperFlux flux, n_fft 512, 1 ms hop, maximum
within +-30 ms, parabolic interpolation), so differences between cells come from the
signal and nothing else.

### Biases

- **Per timing source and class** (`m2m sepeval sources`, `calibration/timing_source.json`):
  each envelope peaks at its own distance from the attack. Measured on Tier A's five song
  cases with the true stems, starting from the true time. `hybrid` compares two
  bias-corrected times.
- **Per separator** (`m2m calibrate stems.<key>`, `calibration/stems.<key>.json`): the
  shift of each separated stem's envelope peak against the true stem's, near each true
  event, on the same five songs. `bias_ms` is the drum stem's median; `stable` means a
  spread between songs of at most 1 ms. The per-stem medians are removed from stem-derived
  times in the matrix and in the lattice hook.

### Datasets

- **Tier A** song cases (`song_44`, `song_tempo_change`, `song_34`, `song_swing`,
  `song_pickup`, `soft_attack`), flac. Calibration uses the first five; `soft_attack`
  (slow attacks, soft classes) is out of sample. Click cases have no stems and are skipped.
- **Tier B, E-GMD mixes** (`shared/datasets/tier_b_egmd_mix`, built by `m2m egmd`): 16
  E-GMD test-split 4/4 beat grooves, at least 25 s, distinct kits, cropped to at most 40 s.
  Drum truth from the MIDI (GMD mapping; pedal hi-hat excluded; velocity under 8 dropped;
  same-class hits within 5 ms merged). Backing (bass, pad, stabs, lead) synthesized on the
  groove's grid by Tier A's renderer, drums/backing ratio varied +-4 dB. Each groove twice:
  plain, and `_lim`: driven to -7 dB RMS through a look-ahead limiter applied identically
  to every stem (mixes at -7.6 to -9.6 LUFS).
  - E-GMD's audio is not sample-aligned with its MIDI: per file a constant offset of -18 to
    +22 ms, with no measurable drift. Each file is corrected by one constant, chosen so that
    the true drum stem's flux peaks sit where Tier A's do (-3.47 ms from the attack). So
    Tier B's *constant* timing bias is tied to Tier A by construction; its spreads, and
    the differences between cells, are independent evidence.
  - Three grooves (6 cases) whose drum onsets scatter more than 3 ms (MAD) around the MIDI
    even after the offset are excluded, by a rule fixed before any separator was run.
    26 cases remain.

## Results

### Calibration: timing sources (`calibration/timing_source.json`)

Median of (envelope peak - true attack), ms, refining from the true time with the true
stems, Tier A 0.1.1, five song cases. This is the constant each source's times are
corrected by.

| source | kick | snare | hihat | bass_note | other_note | pooled |
|---|---|---|---|---|---|---|
| mixture_full | -3.48 | -3.63 | -3.36 | -3.47 | -3.15 | -3.40 |
| mixture (band) | -2.63 | -3.63 | -3.38 | -2.76 | -1.34 | -3.27 |
| stem | -3.61 | -3.81 | -3.36 | +1.36 | +7.40 | -3.27 |
| stem_band | -3.88 | -3.99 | -3.38 | +1.27 | +2.17 | -3.38 |

Drums peak 3.4-3.9 ms before the attack in every source: the 512-sample window sees the
attack before its centre reaches it, and the difference between sources is at most 0.5 ms.
Pitched notes split. On their own stem, a lead note's 10 ms linear attack puts the flux
peak 7.4 ms late; in the mixture the coincident drum hit sets the peak, so the same note
reads -3.2 ms. That is the first sign of what the matrix shows: in a mixture, a pitched
event's timing usually comes from the drum hit it sits on.

### Calibration: drum sub-stems (`calibration/timing_source.substem.json`)

DrumSep (MDX23C) run on the true drum stem of the same five songs; each drum event refined
from its true time on its own sub-stem, no bias. Median (peak - attack), ms:

| class | n | median | MAD | p95 \|dev\| | per-song medians |
|---|---|---|---|---|---|
| kick | 254 | -3.61 | 0.20 | 2.34 | -3.51 to -3.72 |
| snare | 178 | -3.36 | 0.14 | 1.33 | -3.25 to -3.42 |
| hihat | 858 | -3.07 | 0.22 | 1.37 | -2.90 to -3.29 |

The same 3-4 ms early peak as every other source: DrumSep does not move drum attacks
either. Stable across songs (spread at most 0.39 ms).

### Calibration: separators against true stems (`calibration/stems.<key>.json`)

Per true event: the separated stem's envelope peak minus the true stem's (same envelope, so
its own bias cancels). Tier A 0.1.1, five song cases, flac. `bias_ms` (stored with the
backend) is the drum median. "p95/p99" are of |deviation from the median|.

| separator | stem | n | median ms | MAD ms | p95 ms | p99 ms | >1 ms | >5 ms | no peak |
|---|---|---|---|---|---|---|---|---|---|
| hpss | drums | 1290 | +0.088 | 0.087 | 0.36 | 0.55 | 0.3 % | 0 | 0 |
| hpss | other | 79 | -8.91 | 0.29 | 22.6 | 27.9 | 94 % | 92 % | 1 |
| htdemucs_ft | drums | 1290 | +0.145 | 0.085 | 0.40 | 0.53 | 0.2 % | 0 | 0 |
| htdemucs_ft | bass | 423 | +0.30 | 4.09 | 28.9 | 31.1 | 69 % | 44 % | 2 |
| htdemucs_ft | other | 80 | -8.49 | 0.58 | 7.0 | 17.9 | 99 % | 93 % | 0 |
| bs_roformer_sw | drums | 1290 | +0.035 | 0.043 | 0.28 | 0.42 | 0.3 % | 0 | 0 |
| bs_roformer_sw | bass | 393 | +0.56 | 4.95 | 25.4 | 30.4 | 56 % | 51 % | 32 |
| bs_roformer_sw | other | 79 | -5.17 | 2.54 | 28.1 | 29.6 | 91 % | 61 % | 1 |

| separator | drum bias ms | spread between songs ms | stable | SDR drums / bass / other dB | wall s per audio min |
|---|---|---|---|---|---|
| hpss | +0.088 | 0.083 | yes | 3.1 / - / -12.5 | 37.6 |
| htdemucs_ft | +0.145 | 0.119 | yes | 22.9 / 14.9 / 5.0 | 405 |
| bs_roformer_sw | +0.035 | 0.064 | yes | 26.0 / 15.0 / 9.7 | 839 |

Per drum class (median, p99 ms): hpss kick +0.10/0.52, snare +0.16/0.76, hihat +0.06/0.56;
htdemucs_ft kick +0.18/0.41, snare +0.24/0.52, hihat +0.12/0.50; bs_roformer_sw kick
+0.08/0.37, snare +0.11/0.61, hihat +0.01/0.41.

Reading:

- **Drums: no separator moves an attack.** Every drum stem's peaks sit within 0.15 ms of
  the true stem's at the median and within 0.8 ms at p99, for HPSS (SDR 3 dB) as much as
  for RoFormer (SDR 26 dB). For timing, drum separation quality hardly matters; for
  identity it does (SDR).
- **Bass: separated bass stems are not a timing source.** The medians are near zero, but
  half the notes are more than 5 ms off and the p95 is 25-29 ms. The separators put the
  pluck transient of a bass note into the drums or other stem and leave the bass stem
  a smoother onset, whose flux peak lands anywhere in the attack, or on drum bleed.
  RoFormer leaves 32 of 393 notes without any peak within 30 ms.
- **Other: the median is the bleed, not the instrument.** The pads' 350 ms attacks have no
  sharp peak, so the nearest drum-bleed transient wins: -5 to -9 ms, varying by song.
  The per-stem medians are stored (`per_stem`) and removed by the lattice hook, as the
  pipeline does for every measured bias; for non-drum stems they correct an average and
  not the individual note.
- Wall times were measured while other tracks' heavy jobs shared the CPU (torch capped at
  6 threads); treat them as upper bounds. HPSS's cost is scipy's median filter.

### Energy flags (`stems.json`, every separator run)

A stem is kept when its RMS is above -60 dBFS, it is no more than 24 dB under the mixture,
and it is active in more than 5 % of the mixture's non-silent 100 ms frames (active: within
12 dB of the mixture in that frame; non-silent: mixture above -50 dBFS). Flagged stems stay on disk and are listed in `stems.json`, but
later stages do not see them. Tier A 0.1.1, six song cases, flac (`m2m sepeval` cache):

| separator | stems kept | weakest kept stem (dB under mix, active frames) | stems flagged | loudest flagged stem (dB under mix, active frames) |
|---|---|---|---|---|
| hpss | 11 | drums, `song_44`: -8.4 dB, 31 % | 1 | drums, `soft_attack`: -23.6 dB, 0 % |
| htdemucs_ft | 16 | other, `song_pickup`: -18.1 dB, 15 % | 8 | vocals, `song_pickup`: -41.9 dB, 0 % |
| bs_roformer_sw | 17 | other, `song_44`: -17.1 dB, 17 % | 19 | piano, `song_tempo_change`: -39.6 dB, 0 % |

- On the neural separators the thresholds sit in a gap of more than 20 dB. Every stem with
  an instrument in it is at -18 dB or louder, and every bleed-only stem (htdemucs' vocals,
  RoFormer's vocals, guitar and, on four of six songs, piano) is at -40 dB or quieter and
  active in no frame. On drumless `soft_attack`, both flag drums and bass.
- HPSS's percussive stem on `soft_attack` is the close call: -23.6 dB, 0.4 dB inside the
  level floor, and flagged only because no frame is active. The frame test is what removes
  it, and with it the 490 false onsets `dsp_only` makes on that case (end-to-end table below).
- RoFormer's piano stem is kept on `song_44` (-12.8 dB, 26 % of frames): it holds the
  synth lead, which is why RoFormer's `other` stem misses lead notes (matrix below).

### End to end (`m2m bench --oracle tempo`, Tier A 0.1.1)

Tempo from truth, so only stems, events and timing differ. Run on main's matching (135f62d,
the most pairs and then the least total |error|). All files are under `shared/results/S/`.
All 33 items (11 cases x flac, mp3 320, mp3 128):

| profile | result file | f1 5 / 10 / 20 / 50 ms | precision 5 ms | recall 5 ms | timing bias ms | timing MAD / p95 / p99 ms | gate p99 ms | gates | s per audio min |
|---|---|---|---|---|---|---|---|---|---|
| dsp_only | `e2e_dsp_only_oracletempo/20261207T084342Z_dc60e5b.json` | 0.764 / 0.766 / 0.769 / 0.773 | 0.694 | 0.849 | +0.71 | 0.53 / 1.17 / 7.34 | 1.68 | pass | 9.6 |
| s_hpss (flux on both HPSS stems) | `e2e_s_hpss_oracletempo/20261207T085915Z_9fe2dd7.json` | 0.545 / 0.547 / 0.552 / 0.564 | 0.391 | 0.897 | +1.48 | 0.73 / 2.38 / 33.6 | 33.2 | fail | 45.1 |
| s_hpss_hybrid | `e2e_s_hpss_hybrid_oracletempo/20261207T090748Z_9fe2dd7.json` | 0.515 / 0.530 / 0.552 / 0.561 | 0.370 | 0.850 | +0.85 | 1.03 / 9.41 / 31.0 | 19.1 | fail | 24.9 |
| s_hpss_drums (percussive stem only) | `e2e_s_hpss_drums_oracletempo/20261207T091641Z_9fe2dd7.json` | 0.910 / 0.910 / 0.910 / 0.910 | 0.986 | 0.846 | +0.75 | 0.55 / 1.04 / 1.68 | 1.68 | pass | 25.7 |
| s_hpss_drums_hybrid | `e2e_s_hpss_drums_hybrid_oracletempo/20261207T092403Z_9fe2dd7.json` | 0.910 / 0.910 / 0.910 / 0.910 | 0.986 | 0.846 | -0.17 | 0.48 / 1.01 / 1.56 | 1.56 | pass | 20.8 |

Most of `s_hpss_drums`' lead comes from one case. On the drumless `soft_attack`, `dsp_only`
emits about 490 mixture onsets at f1 0.03, and the energy flag silences HPSS's percussive
stem (active in 0 % of frames), so `s_hpss_drums` emits nothing. On the five song cases
only (15 items):

| profile | result file | f1 5 / 10 / 20 / 50 ms | precision 5 ms | recall 5 ms | timing bias ms | timing MAD / p95 / p99 ms | s per audio min |
|---|---|---|---|---|---|---|---|
| dsp_only | `e2e_dsp_only_oracletempo_songs/20261207T092608Z_9fe2dd7.json` | 0.872 / 0.872 / 0.872 / 0.872 | 0.945 | 0.810 | +1.03 | 0.28 / 1.00 / 1.77 | 11.9 |
| s_hpss_drums | `e2e_s_hpss_drums_oracletempo_songs/20261207T093215Z_9fe2dd7.json` | 0.887 / 0.887 / 0.887 / 0.887 | 0.980 | 0.811 | +1.06 | 0.27 / 0.98 / 1.81 | 36.0 |
| s_hpss_drums_hybrid | `e2e_s_hpss_drums_hybrid_oracletempo_songs/20261207T093704Z_9fe2dd7.json` | 0.887 / 0.887 / 0.887 / 0.887 | 0.980 | 0.811 | +0.14 | 0.27 / 0.82 / 1.42 | 27.7 |

With drums present, the percussive stem removes false onsets (precision 0.945 -> 0.980)
and leaves timing where it was. `hybrid` takes the residual constant off (+1.06 -> +0.14 ms)
and trims the tail (p95 0.98 -> 0.82 ms, p99 1.81 -> 1.42 ms), because its biases are per
class and measured on drum sounds. The lattice's single refine bias (-4.19 ms) was measured
on click tracks, while drum sounds peak 3.4-3.9 ms early. Costs are wall times while other
tracks' jobs shared the CPU; HPSS's own cost is about 38 s per audio minute
(calibration table above), so the differences between rows are mostly contention.

`note@bass` keys: these benches use `events.flux`, which emits the generic class `onset`,
so matching is class-agnostic and main's per-stem keys are not produced. Bass timing is
measured in the matrices below instead, which split truth by stem themselves.

The matcher change. The pre-rebase files (same variant directories, commits 0685ac3 to
e8f1184) are kept as its record. Precision, recall and f1 are identical at every tolerance;
only the timing tail moved, because the old matcher could pair an event with a neighbour's
truth: `dsp_only` p99 25.4 -> 7.34 ms and gate p99 4.03 -> 1.68 ms, `s_hpss_drums` p99
4.03 -> 1.68 ms, `s_hpss` p95 32.4 -> 2.38 ms. `s_hpss` still fails its gate (p99 33.2 ms):
the harmonic stem's late onsets are real errors, not pairing artefacts.

### Matrix, oracle candidates, Tier A 0.1.1 (song cases, flac)

(pending)

## What failed, and caveats

- **A generic onset detector on every stem.** `s_hpss` (flux on HPSS's percussive and
  harmonic stems) failed the timing gate end to end: gate p99 33.2 ms against
  `dsp_only`'s 1.68 ms, precision at 10 ms 0.39 against 0.69. On `song_44`, the
  percussive stem's 206 events were 98 % within 5 ms of a true event. The harmonic
  stem's 356 events were 38 % within 5 ms, 28 % 5-50 ms off (median 33 ms late) and 33 %
  further. HPSS's harmonic mask needs continuity in time (a median over 31 frames, about
  360 ms), so every note's first frames go to the percussive stem and its harmonic onset
  builds up late. Nothing should be timed on an HPSS harmonic stem. `stems.hpss` now takes
  `emit`, and `s_hpss_drums` writes and times only the percussive stem.

- **Tier A 0.1.0's pitched notes clicked at note-off.** The release started from 1.0 after
  an 0.85 sustain, a 1.4 dB step up at every note-off (found by track E, fixed on main as
  generator 0.1.1). Track S saw it independently: flux on the true bass stem fired on every
  note-off, about 43 ms before the next note, as strongly as on the attack; in a mixture the
  drums mask it. Everything in this report is on Tier A 0.1.1 and on Tier B built with the
  fixed renderer (builder 0.1.1). Runs that touched 0.1.0 audio were discarded, not reported.
- **Tier A's pitched notes are still synthetic.** A 4 ms (bass) or 10 ms (lead) linear
  attack, then a sustain step from 1.0 to 0.85. Pitched-note timing on Tier A measures these
  envelopes, not real instruments. Tier B's drums are real recordings, so the conclusions
  lean on drums.
- **SCNet** is not in audio-separator 0.49.1, so the "roformer or scnet" row is RoFormer.
- **No GPU.** The machine has no CUDA device, only an Intel iGPU, and the environment's torch
  is the CPU build. Costs are CPU only (16 threads, torch capped at 6, shared with other tracks'
  jobs, so wall times are upper bounds).

## Open questions

(pending)

## Notes for the coordinator

Changes outside the stems stage, all needed for it; please review them at merge:

- `pipeline.py`: stage 1 moved into `Pipeline.run_stems(inp, k_audio, spec=None)`, so the
  harness can run a separator on a prepared item without the rest of the pipeline. It
  now writes energy flags per stem (`separation.stem_energy`) into `stems.json`, and
  `separation.py` is part of the stems cache key. Behaviour for `stems: none` and
  `stems: oracle` is unchanged (all tests pass). The lattice stage passes the separator's
  per-stem shift to `lattice.build`; when the lattice's `timing_source` is set, the
  timing-source code and calibration join the lattice cache key.
- `lattice.py`: new settings `timing_source` (default `None`, which keeps the current rule
  exactly) and `timing_agree_ms`; new optional argument `stem_offset_ms` to `build`; new
  stats `timing_source_rule` and `stem_offset_ms`. Merged with track E's `refine_rule`,
  `refine_on` and `refine_classes` (rebase onto 135f62d): `refine_classes` gates both
  paths; `timing_source` chooses its own signal and peak, so `settings()` rejects it
  together with a non-default `refine_rule` or `refine_on` rather than half-applying
  either. `substem` is not accepted there (the chart has no sub-stems).
- Pre-rebase result files: `shared/results/S/` keeps 30 result files from before the
  rebase onto 135f62d (old matching; git shas 0685ac3, 83a1b18, b3b2d15, e8f1184, f72b966 in
  their names) as the record of the matcher change. The leaderboard ranks the latest run per
  variant, so the re-runs supersede them. Every table here names the result file it is
  copied from.
- `calibrate.py`: `m2m calibrate stems.<key>` is routed to `sepeval.calibrate_separator`
  (separated against true stems), since a separator's bias is not measured on click
  tracks. `--all` includes the stems stage.
- `cli.py`: `m2m sepeval ...` and `m2m egmd ...`.
- Tier A 0.1.1 and the `created_utc` fix (main fb889d6) are in this branch by rebase; all
  track S calibration and results were re-run after the rebase. `egmd.BUILDER_VERSION` is
  0.1.1 and Tier B's index names the dataset `tier_b_egmd_mix@0.1.1`, following Tier A's
  convention, and records the synth version that rendered the backing.
- **`dsp_only` and HPSS**: `bench/BENCHMARK.md` lists HPSS in `dsp_only`; the profile still
  has `stems: none`, and track S left it that way because every track compares against it.
  The recommendation above says whether to switch.
- E-GMD's audio and MIDI are offset by a constant per file (-18 to +22 ms). Anyone else
  using E-GMD for timing truth needs the same correction (`egmd.alignment_offset`).
