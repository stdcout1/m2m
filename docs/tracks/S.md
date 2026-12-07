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
| profiles | `profiles/s_*.yaml` | `s_hpss`, `s_hpss_hybrid`, `s_htdemucs_ft`, `s_bs_roformer`: flux onsets on the stems. |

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

(pending)

## What failed, and caveats

- **Tier A's pitched notes have envelope corners.** `synth.render_sound` gives a note a
  linear attack, a step from 1.0 to 0.85 at the end of the attack, and a linear release.
  On a clean stem, log-compressed flux turns the faint broadband splatter at each corner
  into a large peak: flux on the true bass stem fires on every note's release corner,
  43 ms before the next note, as strongly as on its attack. In a mixture the drums mask
  this. So bass and other-note timing on Tier A (and on Tier B's backing, which uses the
  same renderer) partly measures the synth, not music. The conclusions below lean on drums.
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
  stats `timing_source_rule` and `stem_offset_ms`.
- `calibrate.py`: `m2m calibrate stems.<key>` is routed to `sepeval.calibrate_separator`
  (separated against true stems), since a separator's bias is not measured on click
  tracks. `--all` includes the stems stage.
- `cli.py`: `m2m sepeval ...` and `m2m egmd ...`.
- **Tier A synth (`src/m2m/synth.py`)**: pitched notes have envelope corners (above, "What
  failed"). A raised-cosine attack and release, without the step to 0.85, would make
  pitched-note timing on clean stems measure the music rather than the synth. Track S did not
  change it: Tier A belongs to the benchmark.
- **`created_utc` is 1980-01-01 in every result file**, on every track: the devenv shell
  exports `SOURCE_DATE_EPOCH=315532800`, and `jsonio.utc_now` honours it. Result filenames
  use the real clock, so sorting by filename works; anything that sorts by `created_utc`
  (track S's own summary did, now fixed) picks an arbitrary file.
- **`dsp_only` and HPSS**: `bench/BENCHMARK.md` lists HPSS in `dsp_only`; the profile still
  has `stems: none`, and track S left it that way because every track compares against it.
  The recommendation above says whether to switch.
- E-GMD's audio and MIDI are offset by a constant per file (-18 to +22 ms). Anyone else
  using E-GMD for timing truth needs the same correction (`egmd.alignment_offset`).
