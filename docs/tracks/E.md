# Track E: event extraction and the lattice

Branch `track-e-events`. All numbers below are copied from result files under
`shared/results/E/` (paths at the end of each table) or from calibration files under
`src/m2m/calibration/`. Every benchmark used oracle tempo (and oracle stems where marked),
so the numbers measure the events stage and the lattice alone.

## Answers

Definitions (from `m2m.metrics`): F@t is the class-aware F-measure at ±t ms; **spread** is
the p95 of |error − the class's mean error| over pairs matched within 50 ms, so it excludes a
constant bias; "raw" is the detector's time after its calibrated bias is removed, "refined"
the lattice's. Tier B (E-GMD, real drum recordings) is the evidence for drums; Tier A is
synthetic and, as shown below, flatters refinement.

1. **F-measure and spread per class, raw versus refined**: tables under "Results". In short,
   for ADTOF on real drums (Tier B, oracle tempo and stems):

   | class | raw F@5 / F@20 / p95 | best refined (rule) F@5 / F@20 / p95 | effect of refinement |
   |---|---|---|---|
   | hihat | 0.54 / 0.84 / 14.9 ms | 0.74 / 0.84 / 13.0 ms (max) | helps |
   | cymbal | 0.45 / 0.89 / 17.0 ms | 0.69 / 0.85 / 25.6 ms (nearest) | helps at 5–10 ms, costs at 20 ms |
   | snare | 0.69 / 0.81 / 9.4 ms | 0.71 / 0.80 / 10.3 ms (nearest); max 0.64 / 0.79 / 15.5 | neutral (nearest), harmful (max) |
   | kick | 0.52 / 0.84 / 17.3 ms | 0.58 / 0.79 / 24.8 ms (nearest) | gains at 5 ms, loses 0.05 F@20 |
   | tom | 0.60 / 0.76 / 6.6 ms | 0.50 / 0.74 / 6.9 ms (rise) | harmful |

   Pitched notes are better unrefined (Basic Pitch on Tier B: F@5 0.50 raw, 0.35 refined;
   p95 13.4 against 20.4 ms). Generic mixture onsets gain (dsp_only on Tier B: F@5 0.41 raw,
   0.65 refined).

2. **Does refinement meet the 5 ms spread target?**
   - **Drums: on synthetic drums yes, on real drums no.** Tier A: ADTOF refined p95 3.6 ms
     (kick), 2.4 (snare), 0.8 (hi-hat); clean-case p99 4.07 ms. Tier B: the best spread per
     class is 6.4 ms (tom, raw, drum stem), 9.3 (snare, raw, drum stem), 12.1 (hi-hat, refined on
     the mixture), 15.6
     (kick, raw, drum stem), 17.0 (cymbal, raw). The typical hit is close (F@5 0.74 for hi-hats,
     0.71 for snares); the tail is not. Tier A renders "simultaneous" hits on the
     same sample, so taking the largest envelope peak within ±30 ms costs nothing there; a
     drummer's kick and hi-hat are a few ms apart, and a full-band envelope hands the kick the
     louder hit's time.
   - **Bass: no.** Refinement widens the bass spread to p95 15.8–24.8 ms. Unrefined SuperFlux
     on a clean bass stem has the spread (p95 3.1 ms on Tier A, 4.9 ms on Tier B) but its
     bias depends on phrasing: +7.7 to +9.5 ms on these legato lines, +0.5 ms on detached
     calibration tones. Basic Pitch unrefined: bias −1.4 ms, p95 9.0 ms (Tier B).
   - **Vocals: only for detached notes, and only on a synthetic proxy.** On a clean vocal
     stem, detached notes refined from SuperFlux reach p95 2.8 ms (bias +2.8 ms, F@5 0.61,
     F@50 0.68); Basic Pitch refined p95 18.8 ms. Legato pitch changes: p95 29–30 ms, bias
     +18 ms, F@5 at most 0.21. An onset envelope cannot time a pitch change without a new
     attack. There is no real vocal ground truth in this project.

3. **Not worth timing-critical use**: cymbals (F@5 at most 0.69, spread 17–26 ms, and placed
   4–5 ms early relative to the other ADTOF classes); legato vocal and lead notes; pads and
   bowed or soft attacks (Tier A, `adtof_bp`: bowed notes raw sd 8.7 ms and p95 19.3 ms,
   refined sd 19.0 ms; pads are hardly detected at all, recall at 50 ms 0.04); Basic Pitch
   `note` on the `other` stem, where pad chords come out as notes (F@50 0.50 for that
   stem). Kicks are found reliably (F@20 0.84–0.90) but their tail makes them a poor sync
   reference. Snares and hi-hats are the best timing references among the drums.


## What was built

**Event backends** (`src/m2m/backends/`):

| Key | What | Licence | Bias (calibration) |
|---|---|---|---|
| `events.dsp_onsets` | Baseline. SuperFlux onsets per stem at 200 fps (hop 5 ms). Drum stem: band envelopes (kick 30–150 Hz, snare 1–5 kHz, hi-hat 7–20 kHz) peak-picked separately, each band peak timed on the nearest full-band peak; kick kept only where the kick band dominates the 150–400 Hz body; a hi-hat coinciding with a stronger snare keeps confidence ×0.3. Pitched stems: class `note` (`vocal_note` on vocals) with a duration from the energy drop. Mixture without stems: generic `onset`. | MIT (own code) | −16.009 ms, stable (clicks) |
| `events.adtof_mix`, `events.adtof_drumstem` | ADTOF Frame_RNN (5 drum classes, 100 fps) through the PyTorch port, on the mixture or on the drum stem; the port's peak picker plus parabolic sub-frame interpolation. Runs in `shared/envs/adtof` via `src/m2m/envs/adtof_runner.py`; peak RSS 615 MB, about 4 s per 30 s song on 6 threads. | Weights CC BY-NC-SA 4.0; port code **unverified** (no licence file) | −5.283 ms, **unstable** (2.49 ms between cases) |
| `events.basic_pitch_stems` | Basic Pitch 0.4.0 (ICASSP 2022 model, ONNX) on the pitched stems (or the mixture without separation): notes with pitch and duration. Runs in `shared/envs/basic_pitch` via `src/m2m/envs/basic_pitch_runner.py`, which computes frame times from the exact window geometry instead of basic-pitch's approximate per-window correction. | Apache-2.0 | −0.794 ms, stable (pitched tones) |

**Lattice** (`src/m2m/lattice.py`): refine → merge → snap.

- Refinement rules, each with its own calibrated bias (clicks): `max` (envelope maximum
  within ±30 ms, the Phase 0 rule, −4.188 ms), `nearest` (the local maximum nearest the
  detector time, −4.188 ms), `rise` (steepest rise before the peak, −5.136 ms), `centroid`
  (energy-weighted centre of the lobe, −4.062 ms). `refine_on: auto` refines on the event's
  stem when there is one, `mix` always on the mixture. `refine_classes` (default: all)
  limits refinement to the listed classes; the rest keep the detector's time.
- Same-instrument duplicates within 20 ms merge into the event with the better
  `timing_confidence`. The format allows one `source` per event, so a merged event names a
  composite provenance key (`events.a+events.b`) whose entry lists both models and both
  licences (see "Contract questions").
- Nothing is thresholded away; durations become `duration_samples`/`end_beat`; snapping is
  the Phase 0 snapper (coarsest divisor within tolerance, feel voted per bar).

**Profiles** (`profiles/`): `dsp_onsets` and its rule variants `dsp_onsets_{nearest,rise,centroid}`,
`dsp_onsets_mixrefine`; `adtof_mix`, `adtof_drumstem`, `adtof_mix_{nearest,rise,centroid}`;
`basic_pitch_stems`; combinations `adtof_bp` (ADTOF drums + Basic Pitch notes) and
`adtof_dsp` (ADTOF drums + SuperFlux notes); `permissive_drums` (dsp_onsets drums + Basic
Pitch notes, permissive only); and the two recommendations, `adtof_bp_selrefine` and
`permissive_selrefine` (the same events, with selective `nearest` refinement).

**Datasets** (generators in the package, data in `shared/datasets/`):

- `tier_b_egmd@0.2.0` (`python -m m2m.tier_b_egmd build`): 43 E-GMD sequences, one per
  kit (test split, 4/4 "beat" sequences of 20–60 s, seeded selection), read from the 96 GB
  archive with HTTP range requests (257 MB fetched). Each sequence gives two items: `drums`
  (the recording alone) and `mix` (plus a synthesized bass, lead and pad backing at the MIDI
  tempo, −3 to +3 dB). Drum truth from the MIDI with GMD's TD-11 class table. E-GMD is
  CC BY 4.0 (Callender, Hawthorne, Engel 2020, arXiv:2004.00188).
- `vocal_proxy@0.1.0` (`python -m m2m.synth_vocals`): 6 synthetic sung lines (191 notes):
  source-filter voice with formants, jitter and delayed vibrato; three detached cases (attacks
  25–80 ms, a third with a consonant burst) and three legato cases (40 ms pitch glides, level
  held). `vox` (voice alone) and `mix` (with the Tier B backing) variants.
- `calib_tones@0.1.0` (`python -m m2m.tier_b_egmd calib`): pitched calibration tones (bass
  and lead, one note per beat), because note detectors ignore Tier A's sine clicks.

**Metrics** (`src/m2m/metrics.py`, additive): per-class timing (`timing_{bias,sd,p95}_ms.<class>`,
raw and refined) next to the existing per-class precision, recall and F1.

## Results

All runs: `m2m bench ... --oracle tempo,stems` (and `--oracle tempo` where marked "on
mixture"), commit 51d7fb6 unless noted. In each class block the first row ("raw") is the
detector's time from the first run listed; the raw rows of the other runs are identical,
because only the lattice differs.

### Tier B, ADTOF on the mixture (43 recordings × drums/mix = 86 items)

| class | time | F@5 | F@10 | F@20 | F@50 | bias ms | sd ms | p95 ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| kick | raw | 0.52 | 0.72 | 0.84 | 0.87 | -0.00 | 8.03 | 17.3 |
|  | max | 0.52 | 0.63 | 0.77 | 0.86 | 1.59 | 11.3 | 26.2 |
|  | nearest | 0.58 | 0.68 | 0.79 | 0.87 | 1.21 | 10.2 | 24.8 |
|  | rise | 0.58 | 0.68 | 0.79 | 0.87 | 0.56 | 10.1 | 24.9 |
|  | centroid | 0.58 | 0.68 | 0.79 | 0.87 | 1.23 | 10.2 | 24.9 |
|  | max, on mixture | 0.49 | 0.61 | 0.76 | 0.86 | 1.88 | 11.7 | 26.8 |
| snare | raw | 0.69 | 0.78 | 0.81 | 0.81 | 0.56 | 4.50 | 9.40 |
|  | max | 0.64 | 0.70 | 0.79 | 0.81 | 0.45 | 6.67 | 15.5 |
|  | nearest | 0.71 | 0.77 | 0.80 | 0.81 | 0.23 | 4.40 | 10.3 |
|  | rise | 0.71 | 0.77 | 0.80 | 0.81 | -0.17 | 4.30 | 9.94 |
|  | centroid | 0.70 | 0.76 | 0.80 | 0.81 | 0.32 | 4.71 | 11.5 |
|  | max, on mixture | 0.61 | 0.68 | 0.79 | 0.81 | 0.78 | 7.36 | 16.3 |
| hihat | raw | 0.54 | 0.75 | 0.84 | 0.85 | 0.33 | 7.37 | 14.9 |
|  | max | 0.74 | 0.80 | 0.84 | 0.85 | 0.36 | 5.92 | 13.0 |
|  | nearest | 0.71 | 0.78 | 0.84 | 0.85 | 0.34 | 6.47 | 14.9 |
|  | rise | 0.71 | 0.78 | 0.84 | 0.85 | -0.14 | 6.47 | 15.0 |
|  | centroid | 0.71 | 0.78 | 0.84 | 0.85 | 0.34 | 6.44 | 14.8 |
|  | max, on mixture | 0.75 | 0.81 | 0.84 | 0.85 | 0.49 | 5.68 | 12.1 |
| tom | raw | 0.60 | 0.75 | 0.76 | 0.76 | 1.82 | 3.62 | 6.55 |
|  | max | 0.50 | 0.71 | 0.74 | 0.76 | 2.53 | 6.65 | 8.66 |
|  | nearest | 0.50 | 0.72 | 0.74 | 0.76 | 2.87 | 6.08 | 7.13 |
|  | rise | 0.50 | 0.73 | 0.74 | 0.76 | 2.30 | 5.93 | 6.90 |
|  | centroid | 0.50 | 0.72 | 0.74 | 0.76 | 2.85 | 6.06 | 7.08 |
|  | max, on mixture | 0.49 | 0.70 | 0.74 | 0.76 | 2.64 | 6.67 | 8.68 |
| cymbal | raw | 0.45 | 0.70 | 0.89 | 0.94 | -4.39 | 9.08 | 17.0 |
|  | max | 0.67 | 0.70 | 0.80 | 0.93 | -5.04 | 11.3 | 25.4 |
|  | nearest | 0.69 | 0.76 | 0.85 | 0.94 | -3.32 | 10.0 | 25.6 |
|  | rise | 0.68 | 0.75 | 0.85 | 0.94 | -3.98 | 10.1 | 25.9 |
|  | centroid | 0.69 | 0.75 | 0.85 | 0.94 | -3.44 | 10.3 | 25.6 |
|  | max, on mixture | 0.67 | 0.70 | 0.80 | 0.93 | -5.17 | 11.5 | 25.4 |

"max, on mixture": `--oracle tempo` only, so ADTOF events are refined on the mixture rather
than the drum stem. Files: `shared/results/E/adtof_mix+oracle_tempo+oracle_stems/20261207T065023Z_51d7fb6.json`,
`adtof_mix_nearest+.../20261207T065503Z_51d7fb6.json`, `adtof_mix_rise+.../20261207T071558Z_51d7fb6.json`,
`adtof_mix_centroid+.../20261207T073444Z_51d7fb6.json`, `adtof_mix+oracle_tempo/20261207T062947Z_51d7fb6.json`.

### Tier B, ADTOF on the drum stem

| class | time | F@5 | F@10 | F@20 | F@50 | bias ms | sd ms | p95 ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| kick | raw | 0.61 | 0.80 | 0.90 | 0.92 | -1.44 | 7.08 | 15.6 |
|  | max | 0.55 | 0.67 | 0.82 | 0.92 | 1.33 | 11.4 | 26.6 |
| snare | raw | 0.71 | 0.78 | 0.81 | 0.82 | -0.69 | 4.40 | 9.28 |
|  | max | 0.64 | 0.70 | 0.79 | 0.82 | 0.60 | 7.05 | 15.7 |
| hihat | raw | 0.58 | 0.76 | 0.84 | 0.85 | -0.98 | 7.11 | 14.7 |
|  | max | 0.74 | 0.80 | 0.84 | 0.85 | 0.34 | 5.88 | 12.8 |
| tom | raw | 0.66 | 0.80 | 0.80 | 0.80 | 1.11 | 3.39 | 6.42 |
|  | max | 0.52 | 0.74 | 0.78 | 0.80 | 2.53 | 6.80 | 8.69 |
| cymbal | raw | 0.46 | 0.72 | 0.89 | 0.95 | -5.32 | 9.01 | 17.2 |
|  | max | 0.68 | 0.71 | 0.81 | 0.95 | -5.23 | 11.5 | 25.4 |

The oracle drum stem helps kicks (raw F@10 0.80 against 0.72 on the mixture); real
separation (track S) will land between the two. File:
`shared/results/E/adtof_drumstem+oracle_tempo+oracle_stems/20261207T071155Z_51d7fb6.json`.

### Tier B, dsp_onsets (band classes on the drum stem)

| class | time | F@5 | F@10 | F@20 | F@50 | bias ms | sd ms | p95 ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| kick | raw | 0.32 | 0.68 | 0.76 | 0.77 | 4.99 | 5.27 | 11.6 |
|  | max | 0.48 | 0.59 | 0.71 | 0.77 | 1.95 | 10.0 | 23.3 |
|  | nearest | 0.50 | 0.62 | 0.73 | 0.77 | 1.93 | 8.83 | 21.7 |
|  | rise | 0.50 | 0.63 | 0.73 | 0.77 | 1.42 | 8.65 | 21.3 |
|  | centroid | 0.52 | 0.62 | 0.73 | 0.77 | 1.66 | 8.89 | 21.6 |
|  | max, on mixture | 0.44 | 0.56 | 0.70 | 0.77 | 2.17 | 10.6 | 24.0 |
| snare | raw | 0.50 | 0.53 | 0.54 | 0.55 | 1.08 | 3.50 | 5.98 |
|  | max | 0.48 | 0.52 | 0.54 | 0.55 | -0.89 | 4.37 | 9.67 |
|  | nearest | 0.49 | 0.53 | 0.54 | 0.55 | -0.21 | 3.72 | 8.11 |
|  | rise | 0.49 | 0.53 | 0.54 | 0.55 | -0.44 | 3.68 | 8.07 |
|  | centroid | 0.49 | 0.53 | 0.54 | 0.55 | -0.29 | 3.69 | 7.89 |
|  | max, on mixture | 0.46 | 0.51 | 0.54 | 0.55 | -0.66 | 4.87 | 12.5 |
| hihat | raw | 0.43 | 0.73 | 0.83 | 0.84 | 4.21 | 7.14 | 14.4 |
|  | max | 0.69 | 0.76 | 0.81 | 0.84 | 0.96 | 7.78 | 17.9 |
|  | nearest | 0.70 | 0.77 | 0.82 | 0.84 | 1.17 | 7.17 | 15.7 |
|  | rise | 0.70 | 0.77 | 0.82 | 0.84 | 0.73 | 7.04 | 15.4 |
|  | centroid | 0.70 | 0.77 | 0.82 | 0.84 | 1.10 | 7.12 | 15.4 |
|  | max, on mixture | 0.70 | 0.77 | 0.81 | 0.84 | 1.04 | 7.55 | 17.1 |

dsp_onsets has no tom or cymbal class and finds snares poorly (F@50 0.55 against ADTOF's 0.81).
Files (under `shared/results/E/`): `dsp_onsets+oracle_tempo+oracle_stems/20261207T062804Z_51d7fb6.json`, `dsp_onsets_nearest+oracle_tempo+oracle_stems/20261207T063924Z_51d7fb6.json`, `dsp_onsets_rise+oracle_tempo+oracle_stems/20261207T065239Z_51d7fb6.json`, `dsp_onsets_centroid+oracle_tempo+oracle_stems/20261207T070531Z_51d7fb6.json`, `dsp_onsets_mixrefine+oracle_tempo+oracle_stems/20261207T071612Z_51d7fb6.json`; the last is `refine_on: mix`, shown as "max, on mixture".

Generic onsets on the mixture (`dsp_only`, class-agnostic matching), Tier B: F@5/10/20/50
0.65/0.67/0.68/0.69 refined against 0.41/0.62/0.68/0.69 raw
(`shared/results/E/dsp_only+oracle_tempo/20261207T061816Z_51d7fb6.json`).

### Tier A 0.1.1, drums (11 songs and click tracks, flac)

| class | time | F@5 | F@10 | F@20 | F@50 | bias ms | sd ms | p95 ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| kick | ADTOF raw | 0.99 | 0.99 | 0.99 | 0.99 | 0.09 | 1.74 | 3.15 |
|  | adtof max | 0.97 | 0.99 | 0.99 | 0.99 | 0.71 | 1.36 | 3.57 |
| snare | ADTOF raw | 0.99 | 0.99 | 0.99 | 0.99 | 1.08 | 1.95 | 3.60 |
|  | adtof max | 0.99 | 0.99 | 0.99 | 0.99 | 0.28 | 0.99 | 2.39 |
| hihat | ADTOF raw | 0.97 | 0.98 | 0.98 | 0.98 | -0.19 | 1.93 | 3.84 |
|  | adtof max | 0.98 | 0.98 | 0.98 | 0.98 | 0.86 | 0.49 | 0.82 |
| kick | dsp_onsets raw | 0.83 | 0.87 | 0.87 | 0.87 | 1.64 | 1.68 | 3.56 |
|  | dsp_onsets max | 0.85 | 0.87 | 0.87 | 0.87 | 0.72 | 1.42 | 3.62 |
|  | dsp nearest | 0.85 | 0.87 | 0.87 | 0.87 | 0.73 | 1.41 | 3.62 |
| snare | dsp_onsets raw | 0.74 | 0.74 | 0.74 | 0.74 | 0.62 | 1.15 | 2.03 |
|  | dsp_onsets max | 0.74 | 0.74 | 0.74 | 0.74 | 0.13 | 0.92 | 2.48 |
|  | dsp nearest | 0.74 | 0.74 | 0.74 | 0.74 | 0.20 | 0.80 | 1.30 |
| hihat | dsp_onsets raw | 0.92 | 0.99 | 0.99 | 0.99 | 2.54 | 1.64 | 3.28 |
|  | dsp_onsets max | 0.99 | 0.99 | 0.99 | 0.99 | 0.84 | 0.51 | 0.81 |
|  | dsp nearest | 0.99 | 0.99 | 0.99 | 0.99 | 0.86 | 0.55 | 0.84 |

Clicks (dsp_onsets, Tier A): spread p95 0.98 ms raw, 0.24 (max, nearest), 0.47 (rise), 0.23
(centroid). Files: `shared/results/E/adtof_mix+oracle_tempo+oracle_stems/20261207T062228Z_51d7fb6.json`,
`dsp_onsets+.../20261207T061228Z_51d7fb6.json`, `dsp_onsets_nearest+.../20261207T061344Z_51d7fb6.json`.
ADTOF passes the Tier A gate (clean-case p99 4.07 ms; Phase 0 `dsp_only` 4.03 ms). Every
profile with pitched notes fails it because of the note class: p99 29–49 ms with notes
refined, 19.8 and 23.1 ms for the two selective-refinement profiles.

### Why refinement fails on real drums

`scripts/track_e/neighbour.py adtof_mix drums 8` (8 Tier B drum recordings, 2305 matched
hits), split by the distance to the nearest other candidate:

| nearest other candidate | n | raw: within 5 ms / spread p95 | refined (max): within 5 ms / spread p95 |
|---|---:|---|---|
| 0–2 ms (detected together, e.g. kick + hi-hat) | 1269 | 0.60 / 16.4 ms | 0.68 / 22.4 ms |
| 2–10 ms | 105 | 0.39 / 23.4 ms | 0.58 / 33.3 ms |
| more than 30 ms | 923 | 0.77 / 12.1 ms | 0.92 / 13.3 ms |

Refinement puts more hits within 5 ms in every group and lengthens the tail in every group,
most where hits coincide. Narrowing the window does not fix it
(`scripts/track_e/refine_eval.py` on the first 20 Tier B items, ADTOF): ±10 ms instead of ±30
ms brings snare p95 from 14.9 to 12.2 ms (raw 8.9) and kick from 26.8 to 23.5 ms (raw 19.2),
but lowers hi-hat F@5 from 0.77 to 0.71 and cymbal F@5 from 0.80 to 0.64. The `nearest` rule,
which stays on the detector's own peak, is what helps snares; for kicks nothing beat the
detector.

### Pitched notes per stem

Class `note` is shared by bass and lead, so these come from `scripts/track_e/stem_timing.py`
(same matching as the bench, events filtered by stem). Oracle stems.

| stem, detector, data | F@5 | F@10 | F@20 | F@50 | raw F@5 | raw F@10 | raw F@20 | raw F@50 | spread p95 | raw spread p95 | raw bias |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| bass, dsp_onsets, Tier A | 0.19 | 0.89 | 0.90 | 1.00 | 0.00 | 0.45 | 1.00 | 1.00 | 24.8 | 3.06 | +9.52 |
| bass, dsp_onsets, Tier B mix (16) | 0.44 | 0.76 | 0.84 | 1.00 | 0.34 | 0.70 | 1.00 | 1.00 | 24.3 | 4.92 | +7.67 |
| bass, Basic Pitch, Tier A | 0.13 | 0.63 | 0.64 | 0.68 | 0.48 | 0.61 | 0.68 | 0.68 | 18.6 | 14.4 | −2.02 |
| bass, Basic Pitch, Tier B mix (16) | 0.33 | 0.58 | 0.65 | 0.74 | 0.61 | 0.72 | 0.74 | 0.74 | 15.8 | 8.95 | −1.38 |
| lead, Basic Pitch, Tier B mix (16) | 0.28 | 0.46 | 0.49 | 0.50 | 0.31 | 0.44 | 0.49 | 0.50 | 21.7 | 15.2 | −4.77 |
| vocals detached, dsp_onsets, proxy `vox` | 0.61 | 0.68 | 0.68 | 0.68 | 0.28 | 0.68 | 0.68 | 0.68 | 2.78 | 3.65 | +4.91 |
| vocals detached, Basic Pitch, proxy `vox` | 0.58 | 0.67 | 0.76 | 0.83 | 0.37 | 0.58 | 0.67 | 0.80 | 18.8 | 39.3 | +7.64 |
| vocals legato, dsp_onsets, proxy `vox` | 0.13 | 0.16 | 0.21 | 0.45 | 0.00 | 0.14 | 0.31 | 0.44 | 29.4 | 29.1 | +15.2 |
| vocals legato, Basic Pitch, proxy `vox` | 0.21 | 0.25 | 0.32 | 0.70 | 0.08 | 0.17 | 0.30 | 0.66 | 30.4 | 32.5 | +12.5 |

Bench files for the same runs, by class: Tier B `note`:
`shared/results/E/basic_pitch_stems+oracle_tempo+oracle_stems/20261207T072358Z_51d7fb6.json`
(F@5/10/20/50 0.35/0.54/0.59/0.64 refined, 0.50/0.62/0.64/0.64 raw); vocal proxy
`vocal_note`: `shared/results/E/dsp_onsets+oracle_tempo+oracle_stems/20261207T063050Z_51d7fb6.json`
and `basic_pitch_stems+.../20261207T063525Z_51d7fb6.json` (`vox` and `mix` variants together):

| class | time | F@5 | F@10 | F@20 | F@50 | bias ms | sd ms | p95 ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| vocal_note | dsp_onsets raw | 0.10 | 0.32 | 0.44 | 0.52 | 10.7 | 12.7 | 31.0 |
|  | dsp max | 0.29 | 0.34 | 0.37 | 0.53 | 11.5 | 17.0 | 32.1 |
|  | dsp nearest | 0.24 | 0.33 | 0.41 | 0.53 | 10.2 | 14.2 | 32.4 |
| vocal_note | Basic Pitch raw | 0.20 | 0.35 | 0.46 | 0.72 | 10.3 | 17.9 | 36.5 |
|  | basic_pitch max | 0.37 | 0.43 | 0.50 | 0.76 | 12.3 | 17.0 | 32.4 |

### Confidence, for the selector

`scripts/track_e/conf_bins.py adtof_bp shared/datasets/tier_b_egmd mix 12`: precision at 50
ms (at 10 ms in brackets) by the event's `confidence`.

| class | 0.2–0.4 | 0.4–0.6 | 0.6–0.8 | 0.8–1.0 |
|---|---|---|---|---|
| cymbal | 0.33 (0.33), n=3 | 0.20 (0.17), n=35 | 0.67 (0.64), n=114 | 0.76 (0.76), n=67 |
| hihat | 0.75 (0.69), n=52 | 0.88 (0.78), n=215 | 0.99 (0.94), n=1102 | 1.00 (0.90), n=428 |
| kick | 0.95 (0.67), n=60 | 0.98 (0.79), n=125 | 1.00 (0.71), n=248 | 1.00 (0.87), n=144 |
| snare | 0.76 (0.43), n=21 | 0.97 (0.54), n=39 | 1.00 (0.73), n=99 | 1.00 (0.97), n=322 |
| note (Basic Pitch; also 0.09 below 0.2, n=398) | 0.13 (0.07), n=335 | 0.29 (0.26), n=443 | 0.56 (0.50), n=576 | 0.66 (0.54), n=1849 |

Detector confidence is informative and the selector should use it. `timing_confidence` (the
refinement peak's prominence) is not: 98% of events have it above 0.8, so it separates
nothing.

### Real music (Tier C, no ground truth)

`m2m run` on the song in `shared/datasets/user_songs/`, without separation (refinement on the
mixture): with `adtof_bp` (every class refined, `max`) 63% of notes and 14–21% of kicks,
snares and hi-hats moved by more than 10 ms; with `adtof_bp_selrefine` only 6% of hi-hats
did, and nothing else moved. The same 1399 events in both cases. No conclusion about
accuracy is possible without truth, but it agrees with Tier B.

### Cost

ADTOF + Basic Pitch: 21.8 s of wall time per minute of audio on the CPU (6 threads each),
peak RSS 717 MB, so no heavy lock is needed. dsp_onsets: 8.9 s per minute. Basic Pitch
alone: 12.5 s per minute.


## E-GMD alignment (a dataset finding)

The E-GMD page says the audio is aligned within 2 ms of the MIDI. Measured per recording
(lag of best fit between MIDI onsets and the audio's onset envelope, then the attack-start
threshold crossing on isolated hits), the offset is constant inside a recording (per-hit
MAD about 0.3 ms) but differs between recordings: 22 of 43 lie between −4.2 and +2.2 ms (14 of
them early), the other 21 at −70, −61, −55, −29, −12 (×3), −11, +11 to +18 (×10), +55, +67 (×2) ms.
Two kits of the same performance usually share an offset, but not always (drummer8 session
4: −1.5 to −3.0 ms on three kits, −54.8 ms on "Nu RNB"). Before correction ADTOF's per-item
bias tracked these offsets exactly (for example +48 ms with p95 2 ms on drummer8_7_14), so
they are in the dataset, not the detectors.

`tier_b_egmd@0.2.0` measures each recording's offset and moves its drum truth, tempo map
and backing by it (`case.json` → `alignment`; one recording, drummer5_1_1, is flagged with a
3.6 ms per-hit spread). After the rebuild the re-estimated offset is at most 0.07 ms on all
86 items. Consequence: Tier B measures spread and detection against attack starts; its
absolute bias is defined by the alignment method, not independent of it. Absolute bias
comes from the Tier A calibration. Anyone else using E-GMD timing should know this.

## Calibration

| Model | Bias | n | MAD | Spread between cases | Stable | Calibrated on |
|---|---:|---:|---:|---:|---|---|
| `events.dsp_onsets` | −16.009 ms | 240 | 0.544 | 0.045 | yes | Tier A clicks 120/150/174 |
| `lattice.refine` (max) | −4.188 ms | 240 | 0.122 | 0.001 | yes | Tier A clicks |
| `lattice.refine_nearest` | −4.188 ms | 240 | 0.122 | 0.001 | yes | Tier A clicks |
| `lattice.refine_rise` | −5.136 ms | 240 | 0.261 | 0.045 | yes | Tier A clicks |
| `lattice.refine_centroid` | −4.062 ms | 240 | 0.072 | 0.035 | yes | Tier A clicks |
| `events.adtof_mix` / `adtof_drumstem` | −5.283 ms | 656 | 1.315 | 2.494 | **no** | Tier A 0.1.1 songs 44, 34, swing, tempo_change (ADTOF detects nothing on sine clicks) |
| `events.basic_pitch_stems` | −0.794 ms | 128 | 3.243 | 0.862 | yes | `calib_tones` bass 120 BPM, lead 150 BPM |

ADTOF's per-song medians are −3.73, −4.99, −5.12 and −6.22 ms: its bias depends on the
material by about ±1.2 ms, and it is flagged, not tuned. The refinement bias is a property
of the sound too: on the pitched calibration tones (dry run, not stored) `lattice.refine`
gives −4.06 ms on bass and −3.00 ms on lead against −4.19 ms on clicks; `rise` is the most
consistent (−4.97/−4.34 against −5.14).

Basic Pitch's 3.2 ms MAD is its frame quantisation (11.6 ms frames give ±5.8 ms uniform
error). That was the reason to refine its notes, but refinement made them worse (Results), so
the recommended profiles keep Basic Pitch's own times.

## Recommendation

**Default events stage: `profiles/adtof_bp_selrefine.yaml`.** ADTOF (on the mixture) for
drums, Basic Pitch for pitched notes on each pitched stem (on the mixture when there is no
separation), and the lattice's `nearest` rule refining only `hihat`, `cymbal`, `onset`,
`click` and `vocal_note`. Kicks, snares, toms and pitched notes keep their detector times.

Why:
- **Drums:** ADTOF is far ahead of the DSP band classifier on real drums (Tier B F@50: kick
  0.87 against 0.77, snare 0.81 against 0.55; it also has toms and cymbals) and passes the
  Tier A gate on its own (clean-case p99 4.07 ms).
- **Notes:** Basic Pitch is the better note detector on the `other` stem (F@50 0.50 against
  0.17 per stem), and its pitches come for free.
- **Refinement:** selective refinement keeps each class at its better time source. Against
  refining everything (`adtof_bp`), on Tier B micro F@5/10/20/50 goes from
  0.56/0.66/0.73/0.77 to 0.60/0.71/0.76/0.77, and the spread p95 from 21.6 to 14.5 ms.
  On Tier A it goes from 0.53/0.66/0.68/0.69 to 0.63/0.67/0.69/0.69.
- **One rule for every refined class:** `nearest`. `max` would give hi-hats 0.03 more F@5
  (0.74 against 0.71) but costs cymbals 0.05 F@20 (0.80 against 0.85). A per-class rule is
  a small lattice change that I did not make.
- **Licence:** ADTOF's weights are CC BY-NC-SA 4.0, which the default profile may use
  (`handoff.md`, decision 9: the game and charts are private). The port's code has no
  licence file, so the profile's licence class is `unverified`.

Tier B, oracle tempo and stems
(`shared/results/E/adtof_bp_selrefine+oracle_tempo+oracle_stems/20261207T075710Z_8876860.json`
against `adtof_bp+oracle_tempo+oracle_stems/20261207T073612Z_51d7fb6.json`):

| class | time | F@5 | F@10 | F@20 | F@50 | bias ms | sd ms | p95 ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| kick | raw | 0.52 | 0.72 | 0.84 | 0.87 | -0.00 | 8.03 | 17.3 |
|  | adtof_bp (all, max) | 0.52 | 0.63 | 0.77 | 0.86 | 1.59 | 11.3 | 26.2 |
|  | adtof_bp_selrefine | 0.52 | 0.72 | 0.84 | 0.87 | -0.00 | 8.03 | 17.3 |
| snare | raw | 0.69 | 0.78 | 0.81 | 0.81 | 0.56 | 4.50 | 9.40 |
|  | adtof_bp (all, max) | 0.64 | 0.70 | 0.79 | 0.81 | 0.45 | 6.67 | 15.5 |
|  | adtof_bp_selrefine | 0.69 | 0.78 | 0.81 | 0.81 | 0.56 | 4.50 | 9.40 |
| hihat | raw | 0.54 | 0.75 | 0.84 | 0.85 | 0.33 | 7.37 | 14.9 |
|  | adtof_bp (all, max) | 0.74 | 0.80 | 0.84 | 0.85 | 0.36 | 5.92 | 13.0 |
|  | adtof_bp_selrefine | 0.71 | 0.78 | 0.84 | 0.85 | 0.34 | 6.47 | 14.9 |
| tom | raw | 0.60 | 0.75 | 0.76 | 0.76 | 1.82 | 3.62 | 6.55 |
|  | adtof_bp (all, max) | 0.50 | 0.71 | 0.74 | 0.76 | 2.53 | 6.65 | 8.66 |
|  | adtof_bp_selrefine | 0.60 | 0.75 | 0.76 | 0.76 | 1.82 | 3.62 | 6.55 |
| cymbal | raw | 0.45 | 0.70 | 0.89 | 0.94 | -4.39 | 9.08 | 17.0 |
|  | adtof_bp (all, max) | 0.67 | 0.70 | 0.80 | 0.93 | -5.04 | 11.3 | 25.4 |
|  | adtof_bp_selrefine | 0.69 | 0.76 | 0.85 | 0.94 | -3.32 | 10.0 | 25.6 |
| note | raw | 0.50 | 0.62 | 0.64 | 0.64 | -1.58 | 7.52 | 13.4 |
|  | adtof_bp (all, max) | 0.35 | 0.54 | 0.59 | 0.64 | 4.84 | 9.10 | 20.4 |
|  | adtof_bp_selrefine | 0.50 | 0.62 | 0.64 | 0.64 | -2.76 | 6.67 | 11.4 |

Results on the other datasets:
- **Tier A** (`.../adtof_bp_selrefine+oracle_tempo+oracle_stems/20261207T075914Z_8876860.json`):
  gate fails, clean-case p99 23.1 ms, because of pitched notes. The drum classes alone pass
  (see `adtof_mix`).
- **Vocal proxy** (`.../20261207T080227Z_8876860.json`): `vocal_note` F@5/10/20/50
  0.36/0.43/0.46/0.72 refined against 0.20/0.35/0.46/0.72 raw.
- **Cost** (Tier B run): 19.4 s per audio minute, peak RSS 789 MB.

Options and caveats:
- **`adtof_drumstem`** reads the drum stem instead. With oracle stems it finds more kicks
  (F@10 0.80 against 0.72). Switch when track S's drum stem is measured to be clean.
- **Pitched-note timing is not solved.** Basic Pitch times are frame-quantised (spread p95
  11–17 ms). SuperFlux times on a clean bass stem are tight but their bias depends on
  phrasing. Treat pitched notes as 20 ms material.
- **For sync and calibration,** use snares and hi-hats, not kicks or cymbals.
- **ADTOF's bias is unstable** (2.5 ms between songs). It is applied as measured and flagged
  in every chart's warnings.

**Permissive events stage: `profiles/permissive_selrefine.yaml`.** `dsp_onsets` band
classes on the drum stem (MIT) plus Basic Pitch (Apache-2.0), with the same lattice
settings. It needs a drum stem; without separation it produces no drum events. The brief
suggests a drum transcriber with permissive weights (for example one trained on E-GMD). I
neither searched for one nor trained one, so this gap remains. Tier B
(`.../permissive_selrefine+oracle_tempo+oracle_stems/20261207T074847Z_8876860.json` against
`permissive_drums+.../20261207T073748Z_51d7fb6.json`):

| class | time | F@5 | F@10 | F@20 | F@50 | bias ms | sd ms | p95 ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| kick | raw | 0.32 | 0.68 | 0.76 | 0.77 | 4.99 | 5.27 | 11.6 |
|  | permissive_drums (all, max) | 0.48 | 0.59 | 0.71 | 0.77 | 1.95 | 10.0 | 23.3 |
|  | permissive_selrefine | 0.32 | 0.68 | 0.76 | 0.77 | 4.99 | 5.27 | 11.6 |
| snare | raw | 0.50 | 0.53 | 0.54 | 0.55 | 1.08 | 3.50 | 5.98 |
|  | permissive_drums (all, max) | 0.48 | 0.52 | 0.54 | 0.55 | -0.89 | 4.37 | 9.67 |
|  | permissive_selrefine | 0.50 | 0.53 | 0.54 | 0.55 | 1.08 | 3.50 | 5.98 |
| hihat | raw | 0.43 | 0.73 | 0.83 | 0.84 | 4.21 | 7.14 | 14.4 |
|  | permissive_drums (all, max) | 0.69 | 0.76 | 0.81 | 0.84 | 0.96 | 7.78 | 17.9 |
|  | permissive_selrefine | 0.70 | 0.77 | 0.82 | 0.84 | 1.17 | 7.17 | 15.7 |
| note | raw | 0.50 | 0.62 | 0.64 | 0.64 | -1.58 | 7.52 | 13.4 |
|  | permissive_drums (all, max) | 0.35 | 0.54 | 0.59 | 0.64 | 4.84 | 9.10 | 20.4 |
|  | permissive_selrefine | 0.50 | 0.62 | 0.64 | 0.64 | -2.76 | 6.67 | 11.4 |

Micro F@5/10/20/50 0.52/0.64/0.68/0.69, spread p95 13.4 ms (all-class refinement:
0.50/0.60/0.65/0.69, 21.2 ms). Tier A
(`.../permissive_selrefine+oracle_tempo+oracle_stems/20261207T075010Z_8876860.json`):
clean-case p99 19.8 ms, gate fails on notes. Cost 10.5 s per audio minute. Its kicks keep
the SuperFlux detector time, which sits +5.0 ms late against Tier B's attack starts (ADTOF's
kicks: 0.0 ms). The click calibration does not transfer to real kicks.


## What failed or misled

- **Tier A as evidence for refinement.** On Tier A every refinement rule looks excellent
  for drums (hi-hat spread 3.3 → 0.8 ms). On real drums the same rule lengthens the tail for
  kicks, snares, toms and cymbals (previous section). Synthetic hits that coincide to the
  sample cannot show the failure; any future refinement work should be judged on Tier B.
- **Refining pitched notes.** Refinement widens the spread for bass and lead on Tier A and
  Tier B with both detectors (SuperFlux bass: p95 3–5 ms to 24–25 ms). SuperFlux bass gains
  F@5 and F@10 only because its raw time carries the +8 to +10 ms legato bias. Only
  detached notes from silence (the vocal proxy's detached cases) really gain.
- **The four refinement rules on drums from a full-band envelope.** `nearest`, `rise` and
  `centroid` are within noise of one another and better than `max` for kicks and snares;
  none fixes kicks. A narrower window (±10 or ±15 ms) trades hi-hat and cymbal gains for a
  little snare and kick gain.
- **dsp_onsets as a drum transcriber.** Band envelopes have no tom or cymbal class and find
  snares poorly (Tier B snare F@50 0.55, kick 0.77, against ADTOF's 0.81 and 0.87). It is
  still the permissive drum option.
- **SuperFlux notes on the `other` stem.** Pads and lead share the stem, and every pad chord
  onset becomes a `note` (Tier B lead F@50 0.17 per stem). Basic Pitch does better
  (0.50) but also reports pad chords as notes.
- **ADTOF calibration.** Calibrating on Tier A's click tracks is impossible: ADTOF detects
  nothing on sine clicks. On Tier A's songs the bias is −5.28 ms but varies by 2.5 ms
  between songs, so it is flagged as unstable, not tuned.
- **Tier A 0.1.0 note-off click** (found here, fixed by the coordinator in 0.1.1) and
  **E-GMD's per-recording offsets** (fixed in `tier_b_egmd@0.2.0`) each invalidated a first
  round of note and drum numbers; only results on `tier_a@0.1.1` and `tier_b_egmd@0.2.0` are
  reported.
- **`timing_confidence` as a selector input.** The refinement prominence saturates near 1.
- **YAML 1.1 `on:` keys.** Profile parameters named `on` were read as the boolean true until
  quoted (`"on": [stems]`); a backend then rejects the unknown parameter `True`.

## Open questions

1. **Band-limited refinement per class** (kick on a low band of the drum stem, snare on a
   mid band, hi-hat and cymbal on a high band) should stop a kick inheriting a hi-hat's time.
   It needs a calibration source per band: Tier A's sine clicks have no energy below 1 kHz.
   Calibrating on Tier B would leak into its own benchmark unless the cases are split.
2. **Pitched-note bias depends on phrasing** (+0.5 ms detached, +8 to +10 ms legato for
   SuperFlux on bass). A pitch-track onset (Basic Pitch's contour) or a phrasing-aware bias
   could fix it; neither is measured yet.
3. **Real vocal ground truth.** The vocal answer rests on a synthetic proxy. A dataset with
   annotated sung note onsets (and a licence that allows use) is needed for a real answer;
   I did not look for or download one.
4. **Separated stems.** Every number here uses oracle stems. ADTOF on the drum stem and Basic
   Pitch per stem should be re-measured on track S's stems once they exist.
5. **The ADTOF port's licence** is unverified (no licence file in xavriley/ADTOF-pytorch).
   Ask its author, or run the original ADTOF (TensorFlow, CC BY-NC-SA 4.0) instead.
6. **A refinement rule per class** (`max` for hi-hats, `nearest` for cymbals) would gain
   about 0.03 hi-hat F@5 on Tier B; small, not done.
7. **A permissive drum transcriber** (for example one trained on E-GMD's CC BY 4.0 data)
   would close the gap between the two profiles; not attempted.
8. **E-GMD's alignment** is fixed here by measurement. Whether the offsets come from the
   recording setup or from the released archive could be reported upstream.


## Changes outside the events stage (for review)

All additive; no change to `spec/`, `bench/BENCHMARK.md` or the result schema
(`scripts/check.sh` passes).

- `src/m2m/metrics.py`: per-class timing statistics (`timing_*_ms.<class>`, raw and refined).
- `src/m2m/pipeline.py`: the lattice stage records the refinement model of the chosen rule
  (`lattice.refine_<rule>`) and provenance entries for composite keys of merged events.
- `src/m2m/cli.py`, `src/m2m/calibrate.py`: calibrate and check every refinement rule.
- New: `src/m2m/envs/` (runner scripts executed inside backend environments),
  `src/m2m/tier_b_egmd.py`, `src/m2m/synth_vocals.py`, `scripts/track_e/` (the analysis
  scripts quoted above).

## Contract questions

- **One `source` per event.** A merged event can name only one source; the lattice writes
  `events.a+events.b` and a provenance entry listing both models and both licences. Already
  in `docs/DECISIONS.md` for Phase 2: should `spec/FORMAT.md` allow a list?
- **Matching picks arbitrary pairs.** `metrics.events_song` passes predictions to
  `mir_eval.util.match_events` in chart order. That maximises the number of matches but
  not their closeness. When several predictions lie within 50 ms of one truth event, which
  pair gets matched, and so the timing statistics, depend on the order of events, and
  refinement changes that order. Example: Basic Pitch `note` on Tier B has raw sd 7.52 ms
  in `permissive_drums` and 6.67 ms in `permissive_selrefine`. The two runs have the same
  event count on all 86 items and the same raw precision and recall for `note` at every
  tolerance; only the pairs differ. Bass and lead notes share the class and often coincide,
  so they are ambiguous. Drum classes, whose events rarely change order, were unaffected.
  Suggested fix: sort predictions by the time key before matching, and prefer a
  minimum-total-error matching among maximum matchings. This changes every track's numbers,
  so it is the coordinator's call.
- **Event classes.** Pitched notes from different stems share the class `note`, so the
  class-aware metrics cannot separate bass from lead (the `stem` field can). A per-stem
  breakdown in `metrics.py` would answer "bass" directly; I did not add it because the
  matching rules are the coordinator's (`metrics.py` docstring).

## Reproducing

```sh
# Environments (outside the core venv; never `uv sync` for these)
git clone https://github.com/xavriley/ADTOF-pytorch.git shared/models/adtof-pytorch
git -C shared/models/adtof-pytorch checkout 85c192e
uv venv shared/envs/adtof --python 3.11
uv pip install --python shared/envs/adtof/bin/python torch --index-url https://download.pytorch.org/whl/cpu
uv pip install --python shared/envs/adtof/bin/python numpy librosa pretty_midi
uv pip install --python shared/envs/adtof/bin/python --no-deps shared/models/adtof-pytorch
uv venv shared/envs/basic_pitch --python 3.11
uv pip install --python shared/envs/basic_pitch/bin/python --no-deps basic-pitch==0.4.0
uv pip install --python shared/envs/basic_pitch/bin/python "librosa>=0.8.0" "mir-eval>=0.6" \
  "pretty-midi>=0.2.9" "resampy>=0.2.2,<0.4.3" scikit-learn scipy typing-extensions onnxruntime \
  "setuptools<80"   # resampy 0.4.2 imports pkg_resources

# Datasets
python -m m2m.tier_b_egmd build      # about 6 minutes, 257 MB of range reads
python -m m2m.tier_b_egmd calib
python -m m2m.synth_vocals

# Benchmarks (examples)
m2m bench --profile adtof_bp_selrefine --oracle tempo,stems --dataset shared/datasets/tier_b_egmd --track E
m2m bench --profile adtof_bp_selrefine --oracle tempo,stems --dataset shared/datasets/vocal_proxy --track E
m2m bench --profile dsp_onsets --oracle tempo,stems --variants flac --track E
```
