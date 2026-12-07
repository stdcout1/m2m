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
  The matrices and calibrations use flac only, by design (each variant would repeat every
  separator run). This is not because of `--oracle stems` stopping on `song_34`'s MP3
  items (fixed on main, 7ecf4fc); no track S run hit that error. The end-to-end benches use
  all 33 items with `--oracle tempo` only, which never loads true stems.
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
  - Scope, cut for cost while every track shared the heavy-job lock (about an hour per
    groove) and after a memory-pressure stop of the first attempt: the plain matrix runs
    every separator and source on the first seven non-excluded grooves in index order
    (`egmd01`, `02`, `03`, `05`, `06`, `07`, `08`; `egmd00`, `04` and `09` are the excluded
    ones), a rule fixed before their results were seen. The other six plain grooves are
    built but not run. DrumSep sub-stems on Tier B were to run on the same seven only if
    the plain matrix left the drum-stem question open (see Results).
  - Deferred to Phase 2, not run: the look-ahead limited mixes (`_lim`) and the
    loudness-normalisation test (separator input at -14 LUFS against no normalisation).
    Every separator run here uses the -14 LUFS input; whether that choice matters is
    unmeasured.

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
  half the notes are more than 5 ms off and the p95 is 25-29 ms. This is not the
  separator's doing: the same envelope on the *true* bass stem fires a train of peaks
  through each note's attack (matrix below), so a small change in level picks a different
  peak of the train. RoFormer leaves 32 of 393 notes without any peak within 30 ms.
- **Other: the median is the bleed, not the instrument.** The pads' 350 ms attacks have no
  sharp peak, so the nearest drum-bleed transient wins: -5 to -9 ms, varying by song.
  The per-stem medians are stored (`per_stem`) and removed by the lattice hook, as the
  pipeline does for every measured bias; for non-drum stems they correct an average and
  not the individual note.
- Wall times were measured while other tracks' heavy jobs shared the CPU (torch capped at
  6 threads); treat them as upper bounds. HPSS's cost is scipy's median filter.

### Energy flags (`m2m.stem_flags`, every separator run)

A stem is kept when its RMS is above -60 dBFS, its *best band* is no more than 24 dB under
the mixture in that band, and it is active in more than 5 % of the mixture's non-silent
100 ms frames. Bands: under 150 Hz, 150-2000 Hz, over 2 kHz; a band counts only where the
mixture puts at least 0.3 % of its power (overall for the level test, within 25 dB of the
frame's full-band power for the activity test). Active: within 12 dB of the mixture in a
band that counts; non-silent: mixture above -50 dBFS. Flagged stems stay on disk and in
`stems.json`; later stages do not see them.

**The first rule failed on the real song.** Until 7fb5f92 the level and activity tests were
full band (`separation.stem_energy`). On bladee, an 808-heavy song, htdemucs puts the 808
in its bass stem (0.3 dB under the whole mixture), and its drum stem (hi-hats, snares) is
24.2 dB under the mixture full band and in no frame within 12 dB of it: flagged. But it is
5.2 dB under the mixture above 2 kHz, has 789 onsets (4.9 per second), and 90 % of them sit
within 10 ms of an HPSS percussive onset (97 % within 30 ms). A real drum stem, dropped.
Tier A's drums are loud, so the full-band thresholds had never met this.

The band rule, run on every cached stem (Tier A's six songs and the Tier B grooves cached at
the time, `egmd01`-`03` and part of `05`, for hpss, htdemucs_ft and bs_roformer_sw, plus bladee), changes that one decision and no
other:

| | best band, dB under the mixture | active frames |
|---|---|---|
| weakest kept stem (htdemucs `other`, `song_pickup`) | -12.3 | 57 % |
| least active kept stem (RoFormer `piano`, `song_44`) | -6.6 | 36 % |
| bladee, htdemucs drums (now kept) | -5.2 | 47 % |
| loudest flagged stem (HPSS percussive, drumless `soft_attack`) | -22.9 | 0 % |
| next loudest flagged (RoFormer `piano`, `song_tempo_change`) | -33.4 | 0 % |
| most active flagged (htdemucs `vocals`, `song_44`) | -45.6 | 0.6 % |

- On the relative tests alone (ignoring the -60 dBFS floor, which a loud song would not
  trip), every bleed-only stem is 33 dB or more under its mixture and active in at most
  0.6 % of frames; every kept stem is within 12.3 dB and active in at least 36 %. On
  drumless `soft_attack` both neural separators' drum and bass stems are flagged.
- HPSS's percussive stem on `soft_attack` is the close call on level (-22.9 dB, 1.1 dB inside
  the floor) and is removed by the activity test alone (0 % of frames), and with it the 490
  false onsets `dsp_only` makes on that case (end-to-end table below). The band settings
  were chosen to keep it at 0 %: allowing bands down to 0.1 % of the mixture's power raised
  it to 4 %, next to the 5 % floor.
- RoFormer's piano stem is kept on `song_44` (-6.6 dB, 36 % of frames): it holds the synth
  lead, which is why RoFormer's `other` stem misses lead notes (matrix below).
- The flags are computed from the cached stems after separation (`Pipeline.run_stems`), so
  changing them re-runs no separator; the stems stage's key, as later stages see it,
  includes the flag code and the flags. Runs before 7fb5f92 used the full-band rule; on their
  items both rules make the same decisions, so their results stand. Later runs use the band
  rule.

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

### Matrix, oracle candidates, Tier A 0.1.1 (six song cases, flac)

One run, commit 1179bb8: `shared/results/S/<cell>/20261207T10474[67]Z_1179bb8.json` (the
stamp's second differs between cells of the same run; `m2m sepeval summary` lists each
file). The floor, the jittered candidates themselves: f1 0.503 / 1.000 / 1.000 / 1.000,
p95 9.48 ms. Pooled rows exclude the soft classes (pad, bowed); `bias` is pooled, and
per-class p95 has each class's own bias removed. Cost is the separator's wall time
(contended; DrumSep's for `substem`). `hpss` has no bass stem, so its `stem` and
`stem_band` cells time bass on the full-band mixture, and its `hybrid` on the band-limited
one. The earlier run at d48a453 (same directories) predates the fix to pooled precision
(1179bb8: soft-class candidates counted as false positives); its per-class keys are
identical, its pooled rows are not.

| cell | f1 5 / 10 / 20 / 50 ms | bias ms | MAD / p95 / p99 ms | sep s per audio min |
|---|---|---|---|---|
| none+mixture_full | 0.993 / 0.997 / 1.000 / 1.000 | 0.07 | 0.25 / 2.12 / 4.61 | 0 |
| none+mixture | 0.935 / 0.951 / 0.979 / 1.000 | -0.38 | 0.52 / 9.52 / 24.95 | 0 |
| hpss+stem | 0.987 / 0.994 / 0.996 / 1.000 | 0.02 | 0.25 / 2.29 / 5.35 | 19 |
| hpss+stem_band | 0.895 / 0.928 / 0.964 / 1.000 | -0.78 | 0.98 / 13.55 / 27.18 | 19 |
| hpss+hybrid | 0.931 / 0.950 / 0.977 / 1.000 | -0.42 | 0.56 / 9.80 / 26.90 | 18 |
| htdemucs_ft+stem | 0.935 / 0.959 / 0.982 / 1.000 | 0.35 | 0.46 / 5.96 / 26.16 | 404 |
| htdemucs_ft+stem_band | 0.878 / 0.926 / 0.965 / 1.000 | 0.01 | 0.35 / 15.68 / 29.36 | 404 |
| htdemucs_ft+hybrid | 0.936 / 0.959 / 0.982 / 1.000 | 0.35 | 0.53 / 5.96 / 26.16 | 404 |
| bs_roformer_sw+stem | 0.864 / 0.890 / 0.945 / 1.000 | 1.78 | 1.85 / 20.76 / 32.59 | 943 |
| bs_roformer_sw+stem_band | 0.863 / 0.908 / 0.955 / 1.000 | 0.15 | 0.51 / 17.55 / 29.63 | 942 |
| bs_roformer_sw+hybrid | 0.864 / 0.887 / 0.944 / 1.000 | 1.72 | 1.83 / 20.86 / 32.92 | 942 |
| oracle+stem | 0.965 / 0.976 / 0.986 / 1.000 | 0.56 | 0.60 / 4.97 / 26.70 | 1 |
| oracle+stem_band | 0.896 / 0.914 / 0.955 / 1.000 | 0.47 | 0.58 / 17.79 / 31.11 | 1 |
| oracle+hybrid | 0.965 / 0.976 / 0.986 / 1.000 | 0.56 | 0.63 / 4.89 / 26.70 | 0 |
| oracle+substem | 0.965 / 0.973 / 0.983 / 1.000 | 0.64 | 0.71 / 5.05 / 26.66 | 627 |

Per class, p95 ms (own bias removed) and f1 at 5 / 10 ms:

| cell | kick | snare | hihat | bass_note | other_note |
|---|---|---|---|---|---|
| none+mixture_full | 3.51 (0.98/1.00) | 2.54 (0.99/1.00) | 0.82 (1.00/1.00) | 2.62 (1.00/1.00) | 9.67 (0.91/0.93) |
| none+mixture | 1.81 (0.98/0.98) | 1.43 (1.00/1.00) | 0.78 (1.00/1.00) | 23.40 (0.76/0.81) | 15.34 (0.88/0.94) |
| hpss+stem | 3.47 (0.98/1.00) | 2.53 (0.99/1.00) | 0.75 (1.00/1.00) | 2.62 (1.00/1.00) | 27.73 (0.79/0.86) |
| hpss+stem_band | 19.81 (0.54/0.67) | 1.31 (1.00/1.00) | 0.76 (1.00/1.00) | 2.62 (1.00/1.00) | 30.85 (0.12/0.44) |
| hpss+hybrid | 3.02 (0.98/1.00) | 2.45 (0.99/1.00) | 0.78 (1.00/1.00) | 23.40 (0.76/0.81) | 27.53 (0.80/0.86) |
| htdemucs_ft+stem | 3.50 (0.98/1.00) | 2.49 (0.99/1.00) | 0.70 (1.00/1.00) | 25.08 (0.75/0.83) | 5.95 (0.94/0.96) |
| htdemucs_ft+stem_band | 1.25 (0.98/0.98) | 1.15 (1.00/1.00) | 0.70 (1.00/1.00) | 27.92 (0.66/0.75) | 23.24 (0.12/0.72) |
| htdemucs_ft+hybrid | 3.02 (0.98/1.00) | 2.46 (0.99/1.00) | 0.78 (1.00/1.00) | 24.97 (0.76/0.83) | 5.43 (0.94/0.96) |
| bs_roformer_sw+stem | 3.50 (0.98/1.00) | 2.53 (0.99/1.00) | 0.79 (1.00/1.00) | 26.90 (0.49/0.56) | 23.07 (0.72/0.84) |
| bs_roformer_sw+stem_band | 1.75 (0.97/0.98) | 1.38 (1.00/1.00) | 0.77 (1.00/1.00) | 29.29 (0.57/0.68) | 27.28 (0.29/0.71) |
| bs_roformer_sw+hybrid | 3.01 (0.98/1.00) | 2.47 (0.99/1.00) | 0.78 (1.00/1.00) | 27.83 (0.49/0.55) | 23.28 (0.72/0.84) |
| oracle+stem | 3.57 (0.98/1.00) | 2.37 (1.00/1.00) | 0.86 (1.00/1.00) | 23.44 (0.86/0.90) | 0.18 (1.00/1.00) |
| oracle+stem_band | 2.09 (0.98/0.98) | 1.72 (1.00/1.00) | 0.78 (1.00/1.00) | 30.21 (0.59/0.66) | 6.84 (0.89/0.96) |
| oracle+hybrid | 3.00 (0.98/1.00) | 2.46 (1.00/1.00) | 0.78 (1.00/1.00) | 23.46 (0.86/0.90) | 2.81 (1.00/1.00) |
| oracle+substem | 2.24 (0.98/0.98) | 1.28 (1.00/1.00) | 1.22 (1.00/1.00) | 23.44 (0.86/0.90) | 0.18 (1.00/1.00) |

Reading:

- **Drums: the separator does not matter.** Kick, snare and hi-hat land at p95 0.7-3.6 ms
  and f1 at 5 ms of at least 0.97 for every separator and source, true stems included, with
  one exception: HPSS `stem_band` loses kicks (p95 19.8 ms, f1 at 5 ms 0.54), because the
  kick's tonal body goes to HPSS's harmonic stem and the percussive stem has almost nothing
  under 250 Hz. Band-limited signals are best on kick and snare (1.2-2.1 ms against 3.5),
  for every separator *and for the mixture* (`none+mixture` 1.81 / 1.43 ms): on Tier A a
  hi-hat sits on most kicks, and the band keeps them apart. DrumSep sub-stems do the same
  (2.24 / 1.28 ms) and cost 627 s per audio minute on top of the separator.
- **Bass: time it on the full-band mixture.** `mixture_full` gives p95 2.62 ms and f1 at
  5 ms of 1.00. Every source built on a bass signal is at 23-30 ms: the true stem (23.44 ms,
  f1 at 5 ms 0.86), every separator's stem, and the band-limited mixture (23.40 ms). On Tier A
  most bass notes coincide with a drum hit, so the drum transient could be what the mixture
  times; it is not. The 42 bass notes in `song_pickup` that are off any drum hit give:

  | cell | bass notes | n | median ms | p95 \|dev\| ms | within 5 ms |
  |---|---|---|---|---|---|
  | oracle+mixture_full | off a drum hit | 42 | -0.05 | 4.48 | 98 % |
  | oracle+mixture_full | on a drum hit | 383 | +0.00 | 1.08 | 100 % |
  | oracle+stem (true bass stem) | off a drum hit | 42 | -0.29 | 27.54 | 81 % |
  | oracle+stem (true bass stem) | on a drum hit | 383 | +0.00 | 25.07 | 87 % |
  | htdemucs_ft+stem | off a drum hit | 42 | -0.01 | 25.84 | 76 % |

  (Five calibration songs, from the same candidates; a scratch computation with the
  harness's functions, not a result file.) The failure is the envelope on an isolated bass
  signal. Tier A's bass notes are at 87-262 Hz (median about 115 Hz, period 8-9 ms), so the
  512-sample window (11.6 ms) spans only one to two periods and the magnitude spectrum
  ripples with the waveform's phase: flux on the true bass stem shows a median of 3 peaks
  within +-30 ms of a note, a median 9.0 ms apart (one per period), and the largest is the
  first in only 103 of 193 notes (`song_44`, `song_pickup`). On the mixture the same
  envelope has one peak there, the first, in 193 of 193. Why the full mixture escapes it
  is not tested; a likely reason is that the other instruments fill those bins, so the
  bass's periodic modulation is a small log-magnitude change and the attack's broadband
  step wins. Separation cannot fix
  this; a period-robust envelope for pitched stems might (Open questions).
- **Lead notes: the separator matters, and only one helps.** On the true stem a lead note
  is timed at p95 0.18 ms; on the full mixture 9.67 ms. htdemucs' `other` stem gets 5.95 ms
  (5.43 with `hybrid`). RoFormer's `other` is at 23 ms because RoFormer puts the synth
  lead in its piano stem (kept on `song_44`, energy section). HPSS's harmonic stem is at
  27.7 ms (late onsets, What failed). Tier A's lead has a synthetic 10 ms linear attack.
- **`hybrid` is not a matrix winner.** With oracle candidates it equals `stem` on drums
  and bass, and is worse on lead (2.81 against 0.18 ms) when it takes the mixture's peak.
  Its end-to-end gain (above) came from its per-class drum biases, which the matrix applies
  to every source.
- **Pooled, the best cell is the cheapest**: `none+mixture_full`, f1 0.993 / 0.997 / 1.000 /
  1.000, p99 4.61 ms. The true stems (`oracle+stem`) reach p99 26.7 ms, all of it bass.

### Matrix, fixed real detector, Tier A 0.1.1 (six song cases, flac)

`events.flux` (default parameters, its bias removed) detects onsets on each separator's drum
and bass stems (`none`: the mixture, full band for drums, 30-400 Hz for bass); each source
then refines them. Matched per group, class-agnostically, against that stem's true onsets
(hits within 5 ms merged). One run, `shared/results/S/<cell>+flux/20261207T134038Z_06acae5.json`
(code 99ba466; the file's commit is a report-only commit on top of it).

Drums:

| cell | P / R @5 | f1 5 / 10 / 20 / 50 ms | bias | MAD / p95 / p99 ms |
|---|---|---|---|---|
| bs_roformer_sw+hybrid+flux | 0.938 / 0.993 | 0.965 / 0.965 / 0.965 / 0.965 | 0.05 | 0.27 / 0.82 / 2.82 |
| bs_roformer_sw+mixture_full+flux | 0.937 / 0.992 | 0.964 / 0.965 / 0.965 / 0.965 | 0.17 | 0.27 / 0.82 / 2.82 |
| bs_roformer_sw+stem+flux | 0.938 / 0.993 | 0.965 / 0.965 / 0.965 / 0.965 | 0.02 | 0.27 / 0.82 / 2.79 |
| hpss+hybrid+flux | 0.981 / 0.993 | 0.987 / 0.987 / 0.987 / 0.987 | 0.05 | 0.27 / 0.82 / 2.82 |
| hpss+mixture_full+flux | 0.979 / 0.992 | 0.986 / 0.987 / 0.987 / 0.987 | 0.17 | 0.27 / 0.82 / 2.82 |
| hpss+stem+flux | 0.981 / 0.993 | 0.987 / 0.987 / 0.987 / 0.987 | 0.02 | 0.27 / 0.81 / 2.79 |
| htdemucs_ft+hybrid+flux | 0.992 / 0.993 | 0.992 / 0.992 / 0.992 / 0.992 | 0.05 | 0.27 / 0.82 / 2.82 |
| htdemucs_ft+mixture_full+flux | 0.991 / 0.992 | 0.991 / 0.992 / 0.992 / 0.992 | 0.17 | 0.27 / 0.82 / 2.82 |
| htdemucs_ft+stem+flux | 0.992 / 0.993 | 0.992 / 0.992 / 0.992 / 0.992 | 0.02 | 0.25 / 0.75 / 2.78 |
| none+mixture_full+flux | 0.944 / 0.992 | 0.967 / 0.968 / 0.968 / 0.968 | 0.17 | 0.27 / 0.82 / 2.82 |
| oracle+hybrid+flux | 0.920 / 0.993 | 0.955 / 0.955 / 0.955 / 0.955 | 0.05 | 0.27 / 0.82 / 2.82 |
| oracle+mixture_full+flux | 0.919 / 0.992 | 0.954 / 0.955 / 0.955 / 0.955 | 0.17 | 0.27 / 0.82 / 2.82 |
| oracle+stem+flux | 0.920 / 0.993 | 0.955 / 0.955 / 0.955 / 0.955 | 0.02 | 0.29 / 0.89 / 2.81 |

Bass:

| cell | P / R @5 | f1 5 / 10 / 20 / 50 ms | bias | MAD / p95 / p99 ms |
|---|---|---|---|---|
| bs_roformer_sw+hybrid+flux | 0.473 / 0.499 | 0.486 / 0.554 / 0.696 / 0.962 | 10.31 | 11.24 / 29.81 / 30.53 |
| bs_roformer_sw+mixture_full+flux | 0.935 / 0.986 | 0.960 / 0.962 / 0.962 / 0.962 | 0.03 | 0.27 / 2.62 / 4.14 |
| bs_roformer_sw+stem+flux | 0.464 / 0.489 | 0.477 / 0.550 / 0.699 / 0.962 | 10.72 | 11.57 / 29.40 / 30.09 |
| htdemucs_ft+hybrid+flux | 0.364 / 0.769 | 0.494 / 0.541 / 0.585 / 0.642 | 2.42 | 5.91 / 27.19 / 33.97 |
| htdemucs_ft+mixture_full+flux | 0.472 / 0.998 | 0.641 / 0.642 / 0.642 / 0.642 | 0.03 | 0.28 / 2.62 / 4.14 |
| htdemucs_ft+stem+flux | 0.360 / 0.760 | 0.488 / 0.537 / 0.587 / 0.642 | 2.34 | 6.02 / 26.88 / 34.04 |
| none+mixture_full+flux | 0.551 / 0.986 | 0.707 / 0.708 / 0.708 / 0.708 | 0.04 | 0.29 / 2.63 / 4.15 |
| oracle+hybrid+flux | 0.856 / 0.856 | 0.856 / 0.892 / 0.906 / 1.000 | 2.87 | 3.03 / 24.52 / 32.85 |
| oracle+mixture_full+flux | 0.998 / 0.998 | 0.998 / 1.000 / 1.000 / 1.000 | 0.03 | 0.28 / 2.62 / 4.14 |
| oracle+stem+flux | 0.854 / 0.854 | 0.854 / 0.889 / 0.906 / 1.000 | 2.92 | 2.99 / 24.47 / 32.80 |

Reading:

- **Drum timing does not depend on the separator or the source.** p95 0.75-0.89 ms and p99
  2.8 ms in every cell, the bare mixture included. The stem changes what is *detected*:
  precision at 5 ms is 0.992 on htdemucs' drum stem, 0.981 on HPSS's percussive stem, 0.944
  on the mixture and 0.938 on RoFormer's drum stem, with recall 0.99 everywhere. Flux on the
  true drum stem is the least precise (0.920); why was not checked (a likely reason: decays
  and small transients a mixture or a separator's mask hides). Tier A's synthetic drums, though; Tier B is the real test.
- **Bass: detect on a stem, time on the mixture.** With `mixture_full` timing, every
  separator's bass onsets land at p95 2.62 ms; with `stem` or `hybrid` timing at 24-30 ms
  (the envelope, Tier A matrix above). What the stem decides is detection: RoFormer's bass
  stem gives precision 0.935 and recall 0.986, the true stem 0.998 / 0.998, htdemucs' only
  0.472 / 0.998 (about two detections per note), the 30-400 Hz band of the mixture 0.551 /
  0.986. HPSS has no bass stem.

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

1. **An envelope for pitched stems (lattice owner).** The refinement envelope (SuperFlux,
   512-sample window, maximum within +-30 ms) fires once per waveform period on an isolated
   bass signal, so no bass stem, true or separated, gives usable timing with it (p95
   23-30 ms on Tier A). A period-robust envelope (a longer window on the low bins, or flux
   smoothed over a period, or the maximum replaced by the first peak above a threshold) was
   not tried; it is the lattice's rule, not the stems stage's. Until then pitched events are
   best timed on the full-band mixture.
2. **The lattice's single refine bias.** `lattice.refine` removes -4.19 ms, measured on click
   tracks. Drum hits peak 3.4-3.9 ms early in every source and pitched notes elsewhere
   (`timing_source.json`), and most of `hybrid`'s end-to-end gain came from removing the
   bias per class. Per-class refine biases need no separator; the lattice owner may want
   them regardless of this track.
3. **Licences.** HPSS is MIT (our code, no weights). htdemucs_ft's weights (the MIT tag on
   them is disputed), BS-RoFormer SW and DrumSep (no licence stated where published) are
   all recorded `unverified`. A licence-clean pipeline has HPSS and nothing else from this
   track.
4. **Pitched timing on real recordings is unmeasured.** Tier A's pitched notes are
   synthetic with linear attacks; Tier B's backing is synthesized by the same renderer.
   Only the drums are real. Tier C (the user's song) is audition only.
5. **GPU cost** is not measured; the machine has none.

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
