# Track E: event extraction and the lattice

Branch `track-e-events`. Numbers come from result files under `shared/results/E/` (listed
under "Result files"), from calibration files under `src/m2m/calibration/`, or, where marked,
from the analysis scripts in `scripts/track_e/`. Every benchmark uses oracle tempo, and oracle
stems where marked, so the numbers measure the events stage and the lattice alone.

**Re-measured on 2026-12-07 with the new matching.** Main 135f62d changed `metrics._match`
from `mir_eval.util.match_events` (the most pairs, but arbitrary ones among them) to the
most pairs and then the least total |error|. F-measures barely change; timing statistics do,
most for classes whose events crowd together (pitched notes: Basic Pitch on Tier B had raw
spread p95 13.4 ms before and 8.8 ms now). Every number below uses the new matching.

Results were made at six commits whose events code is identical, because main moved three
times while the benches ran and I rebased between benches. Each result file's name ends in
the commit it ran at; the profile commits were rewritten by the rebases, so:

| Result sha | What it is | In the branch as committed |
|---|---|---|
| 135f62d | main, after the merge of my first report | 135f62d |
| 632566c | adds `adtof_mix_selrefine` (before the rebase onto b34234c) | 08ee09a |
| 276e7be | adds `permissive_drums_selrefine` (before the rebase onto b34234c) | cc089e4 |
| a6a469e | the same commit after the rebase onto b34234c | cc089e4 |
| 8235ed0 | adds `adtof_dsp_selrefine` (before the rebase onto 498499b) | 491d6fe |
| 0ba91fc | the same commit after the rebase onto 498499b | 491d6fe |

Between 135f62d and 498499b main merged tracks R and T and changed nothing in the events
backends, the lattice, `pipeline.py`, `bench.py` or the event matching. `metrics.py` only
gained tempo `grid_hit_*` keys, and `stems.oracle` 0.1.1 still copies a stem unchanged when
its length matches the canonical audio (every FLAC item); it only fits MP3 items' stems to
length.

The last rebase, onto 25390ba (after every run), brings in track S, track R's second merge
and track T's follow-up. Three changes touch this stage, and none moves these numbers. The
lattice gains `timing_source`, whose default (`None`) keeps the rules used here. The bench
tolerates items without a `soft` flag. Stage 1 moved into `Pipeline.run_stems`, and S's
band-aware energy flags (`m2m.stem_flags` 0.2.0) now decide which stems later stages see. I
checked those flags on every oracle stem of the benched FLAC items (`tier_b_egmd`, Tier A
flac and `vocal_proxy`: 240 stems): they keep exactly the stems the old −60 dBFS floor kept.
The MP3 items use the same stem files.

Tier A per-class tables use the 11 flac items with oracle stems: until main 7ecf4fc,
`stems.oracle` refused song_34's MP3 items, so those runs used `--variants flac`. I did not
re-run them on all 33 items. The gate table has 33-item rows for every profile I recommend.

**Version 2, long notes** (events with a measured end) is the last section, "Long notes".

## Answers

Definitions (from `m2m.metrics`): F@t is the class-aware F-measure at ±t ms; **spread** is
the p95 of |error − the class's mean error| over pairs matched within 50 ms, so it excludes a
constant bias; "raw" is the detector's time after its calibrated bias is removed, "refined"
the lattice's. Tier B (E-GMD, real drum recordings) is the evidence for drums; Tier A is
synthetic and flatters refinement.

1. **F-measure and spread per class, raw versus refined.** Full tables under "Results". For
   ADTOF on real drums (Tier B, oracle tempo and stems):

   | class | raw F@5 / F@20 / spread p95 | best refined (rule) | effect of refinement |
   |---|---|---|---|
   | hihat | 0.54 / 0.84 / 13.6 ms | 0.74 / 0.84 / 11.1 ms (`max`) | helps |
   | cymbal | 0.45 / 0.89 / 16.8 ms | 0.69 / 0.85 / 25.1 ms (`centroid`; `nearest` 25.2) | helps at 5–10 ms, costs at 20 ms and in the tail |
   | snare | 0.69 / 0.81 / 9.25 ms | 0.71 / 0.80 / 9.71 ms (`rise`); `max` 0.64 / 0.79 / 15.4 | neutral (`nearest`, `rise`), harmful (`max`) |
   | kick | 0.52 / 0.84 / 17.3 ms | 0.58 / 0.79 / 24.8 ms (`nearest`, `centroid`) | gains at 5 ms, loses 0.05 F@20, longer tail |
   | tom | 0.60 / 0.76 / 6.55 ms | 0.50 / 0.74 / 6.90 ms (`rise`) | harmful |

   Pitched notes are better unrefined: Basic Pitch on Tier B F@5 0.50 raw against 0.35
   refined (`max`), spread p95 8.8 against 17.4 ms. Generic onsets on the mixture
   (class-agnostic matching) gain the most: F@5 0.41 → 0.65 and spread p95 10.0 → 5.0 ms on
   Tier B. So refinement does find a true attack within a few ms. What fails on real drums
   is attribution: a kick takes the time of a louder neighbouring hit (see "Why refinement
   fails on real drums").

2. **Does refinement meet the 5 ms spread target?**
   - **Drums: on synthetic drums yes, on real drums no.** Tier A (all 33 items,
     `adtof_mix_selrefine` on the mixture): spread p95 3.1 ms (kick, raw), 3.7 (snare, raw),
     0.9 (hi-hat, refined). Tier B, best spread per class: kick 15.6 ms (unrefined, ADTOF
     reading the drum stem; 17.3 on the mixture), snare 9.2 (unrefined, either input),
     hi-hat 11.0 (`max`, drum stem; 11.1 on the mixture), tom 6.4 (unrefined, drum stem) and
     cymbal 16.8 (unrefined). The typical hit is close (F@5 0.71–0.74 for hi-hats and
     snares); the tail is not.
   - **Bass: not by refinement.** Refining widens bass notes (Basic Pitch on Tier B: spread
     p95 6.4 → 17.2 ms with `max`). Unrefined Basic Pitch is closest: bass bias +0.2 ms,
     spread p95 6.4 ms, recall at 5 ms 0.83 (Tier B per-stem keys). Unrefined SuperFlux on
     the bass stem is as tight (p95 8.3 ms Tier B, 6.7 ms Tier A) but late by +5.4 and +8.0 ms,
     a bias that depends on the phrasing.
   - **Vocals: only for detached notes, on a synthetic proxy.** Detached notes refined from
     SuperFlux: spread p95 2.8 ms (bias +2.8 ms, F@5 0.61, F@50 0.68); legato pitch changes
     27.6 ms. Basic Pitch with `nearest`: 37.2 ms detached, 24.6 ms legato. An onset envelope
     cannot time a pitch change without a new attack. There is no real vocal ground truth in
     this project.

3. **Not worth timing-critical use**: cymbals (F@5 at most 0.70, spread 17–25 ms, and
   placed 3–5 ms early relative to the other ADTOF classes); legato vocal and lead notes;
   SuperFlux notes, whose bias depends on phrasing (+5 to +15 ms by stem); slow attacks
   (bowed, pads). Under the audible-attack decision (`docs/DECISIONS.md` item 6), Tier A's
   note-start truth is not the target for these, so this project cannot score them and
   `soft_attack` stays ungated. What the numbers do show: Basic Pitch puts bowed notes 3–4.5
   ms after the note start, while the audible attack comes 68–131 ms after it (track T), so
   its bowed notes sit some 60–130 ms before what a player hears. Refinement cannot close
   that gap within its ±30 ms window. Kicks are found reliably (F@20 0.84) but their tail
   makes them a poor sync reference; snares and hi-hats are the best drum timing references.

4. **Eligibility (BENCHMARK rule 1).** Basic Pitch notes fail the Tier A timing gate in
   every configuration (note p99 15.9–23.5 ms against the 12 ms gate), so
   `adtof_bp_selrefine`, the previous recommendation, is not eligible. The eligible default
   is **`adtof_mix_selrefine`**: ADTOF drums only, with selective refinement (gate p99 4.34
   ms on all 33 items without stems, 4.17 ms with oracle stems). Details under "Tier A gates"
   and "Recommendation".

## Tier A gates (eligibility)

All rows: oracle tempo. Gate: offset, BPM, downbeat and metre on every clean item (oracle
tempo passes them), and clean-case event timing p99 < 12 ms (soft classes excluded). The
33-item rows cover flac, mp3_128 and mp3_320. Without stems, ADTOF and Basic Pitch run on
the mixture and `dsp_onsets` with `"on": [stems]` produces nothing. With oracle stems,
Basic Pitch runs per stem and `dsp_onsets` runs on the drum and pitched stems.

| profile | items | oracle | gate p99 ms | gate | per-class timing p99 ms | result file |
|---|---:|---|---:|---|---|---|
| `adtof_bp_selrefine` | 33 | tempo | 13.87 | fail | note 23.5, snare 5.1, kick 4.4, hihat 2.5 | `adtof_bp_selrefine+oracle_tempo/20261207T090442Z_135f62d.json` |
| `adtof_mix` | 33 | tempo | 4.24 | pass | kick 5.3, snare 4.5, hihat 1.9 | `adtof_mix+oracle_tempo/20261207T093744Z_632566c.json` |
| `adtof_mix_selrefine` | 33 | tempo | 4.34 | pass | snare 5.1, kick 4.4, hihat 2.5 | `adtof_mix_selrefine+oracle_tempo/20261207T092035Z_632566c.json` |
| `dsp_only` | 33 | tempo | 1.68 | pass | kick 5.3, snare 4.5, note 4.3, hihat 2.1, click 0.3 | `dsp_only+oracle_tempo/20261207T084016Z_135f62d.json` |
| `permissive_selrefine` | 33 | tempo | 23.54 | fail | note 23.5 | `permissive_selrefine+oracle_tempo/20261207T091535Z_632566c.json` |
| `adtof_bp_selrefine` | 33 | tempo, stems | 14.05 | fail | note 16.0, snare 5.1, kick 4.4, hihat 2.1 | `adtof_bp_selrefine+oracle_tempo+oracle_stems/20261207T124706Z_8235ed0.json` |
| `adtof_dsp_selrefine` | 33 | tempo, stems | 9.25 | pass | note 11.1, snare 5.1, kick 4.4, hihat 2.1 | `adtof_dsp_selrefine+oracle_tempo+oracle_stems/20261207T124946Z_8235ed0.json` |
| `adtof_mix_selrefine` | 33 | tempo, stems | 4.17 | pass | snare 5.1, kick 4.4, hihat 2.1 | `adtof_mix_selrefine+oracle_tempo+oracle_stems/20261207T122218Z_a6a469e.json` |
| `permissive_drums_selrefine` | 33 | tempo, stems | 3.77 | pass | kick 5.4, snare 4.3, hihat 2.5, click 0.3 | `permissive_drums_selrefine+oracle_tempo+oracle_stems/20261207T115657Z_a6a469e.json` |
| `permissive_selrefine` | 33 | tempo, stems | 13.18 | fail | note 16.0, kick 5.4, snare 4.3, hihat 2.5, click 0.3 | `permissive_selrefine+oracle_tempo+oracle_stems/20261207T132803Z_8235ed0.json` |
| `adtof_bp` | 11 | tempo, stems | 20.52 | fail | note 22.2, kick 5.2, snare 4.1, hihat 1.5 | `adtof_bp+oracle_tempo+oracle_stems/20261207T202547Z_0ba91fc.json` |
| `adtof_bp_selrefine` | 11 | tempo, stems | 13.91 | fail | note 15.9, snare 5.1, kick 4.2, hihat 2.1 | `adtof_bp_selrefine+oracle_tempo+oracle_stems/20261207T101316Z_632566c.json` |
| `adtof_mix` | 11 | tempo, stems | 4.07 | pass | kick 5.2, snare 4.1, hihat 1.5 | `adtof_mix+oracle_tempo+oracle_stems/20261207T202449Z_0ba91fc.json` |
| `adtof_mix_selrefine` | 11 | tempo, stems | 4.19 | pass | snare 5.1, kick 4.2, hihat 2.1 | `adtof_mix_selrefine+oracle_tempo+oracle_stems/20261207T094047Z_632566c.json` |
| `dsp_onsets` | 11 | tempo, stems | 23.33 | fail | note 28.9, kick 5.3, snare 4.0, hihat 1.7, click 0.3 | `dsp_onsets+oracle_tempo+oracle_stems/20261207T084446Z_135f62d.json` |
| `dsp_onsets_centroid` | 11 | tempo, stems | 9.62 | pass | note 11.4, kick 5.3, snare 3.6, hihat 1.7, click 0.3 | `dsp_onsets_centroid+oracle_tempo+oracle_stems/20261207T085604Z_135f62d.json` |
| `dsp_onsets_nearest` | 11 | tempo, stems | 9.64 | pass | note 11.1, kick 5.2, snare 4.1, hihat 2.3, click 0.3 | `dsp_onsets_nearest+oracle_tempo+oracle_stems/20261207T084634Z_135f62d.json` |
| `dsp_onsets_rise` | 11 | tempo, stems | 9.08 | pass | note 11.2, kick 5.4, snare 4.7, hihat 1.3, click 0.5 | `dsp_onsets_rise+oracle_tempo+oracle_stems/20261207T085110Z_135f62d.json` |
| `permissive_drums` | 11 | tempo, stems | 15.74 | fail | note 22.2, kick 5.3, snare 4.0, hihat 1.7, click 0.3 | `permissive_drums+oracle_tempo+oracle_stems/20261207T205928Z_0ba91fc.json` |
| `permissive_drums_selrefine` | 11 | tempo, stems | 3.76 | pass | kick 5.1, snare 3.7, hihat 2.3, click 0.3 | `permissive_drums_selrefine+oracle_tempo+oracle_stems/20261207T111306Z_276e7be.json` |
| `permissive_selrefine` | 11 | tempo, stems | 13.11 | fail | note 15.9, kick 5.1, snare 3.7, hihat 2.3, click 0.3 | `permissive_selrefine+oracle_tempo+oracle_stems/20261207T202406Z_0ba91fc.json` |

- **Drums pass everywhere** (p99 ≤ 5.4 ms). **Basic Pitch notes fail** with and without
  stems: p99 23.5 ms on the mixture, 15.9 ms per stem (bass 16.1, other 13.7 on flac).
- **SuperFlux notes pass only refined** (`nearest`, `rise` or `centroid`: note p99 11.1–11.4
  ms; raw 18.5 ms, `max` 28.9 ms). The gate measures spread after removing each class's
  mean error. SuperFlux notes are consistently late (+6.6 ms on Tier A), so they pass while
  being late; `adtof_dsp_selrefine` is eligible for that reason.
- `vocal_proxy` and `calib_tones` are synthetic and labelled tier A in their index, so the
  bench reports gates for them too. I do not treat them as gates (see "Contract questions").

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

**Profiles** (`profiles/`): `dsp_onsets` and its rule variants
`dsp_onsets_{nearest,rise,centroid}`, `dsp_onsets_mixrefine`; `adtof_mix`, `adtof_drumstem`,
`adtof_mix_{nearest,rise,centroid}`; `basic_pitch_stems`; combinations `adtof_bp` (ADTOF
drums + Basic Pitch notes) and `adtof_dsp` (ADTOF drums + SuperFlux notes);
`permissive_drums` (dsp_onsets drums + Basic Pitch notes, permissive only); the
selective-refinement profiles `adtof_bp_selrefine` and `permissive_selrefine` (the same
events, `nearest` refinement of hihat, cymbal, onset, click and vocal_note only); and the
eligible ones, `adtof_mix_selrefine` (ADTOF drums only), `permissive_drums_selrefine`
(dsp_onsets drums only) and `adtof_dsp_selrefine` (ADTOF drums + SuperFlux notes, notes
refined too).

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

All runs: `m2m bench ... --oracle tempo,stems` unless marked "on the mixture" (`--oracle
tempo`). In each class block the first row ("raw") is the detector's time; the raw rows of
the other runs are identical because only the lattice differs.

### Tier B, ADTOF (43 recordings × drums/mix = 86 items)

| class | time | F@5 | F@10 | F@20 | F@50 | bias ms | sd ms | p95 ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| kick | raw | 0.52 | 0.72 | 0.84 | 0.87 | 0.00 | 8.02 | 17.3 |
|  | max | 0.52 | 0.63 | 0.77 | 0.86 | 1.50 | 11.3 | 26.2 |
|  | nearest | 0.58 | 0.68 | 0.79 | 0.87 | 1.15 | 10.2 | 24.8 |
|  | rise | 0.58 | 0.68 | 0.79 | 0.87 | 0.54 | 10.1 | 24.9 |
|  | centroid | 0.58 | 0.68 | 0.79 | 0.87 | 1.17 | 10.2 | 24.8 |
| snare | raw | 0.69 | 0.78 | 0.81 | 0.81 | 0.53 | 4.41 | 9.25 |
|  | max | 0.64 | 0.70 | 0.79 | 0.81 | 0.33 | 6.59 | 15.4 |
|  | nearest | 0.71 | 0.77 | 0.80 | 0.81 | 0.20 | 4.30 | 10.1 |
|  | rise | 0.71 | 0.77 | 0.80 | 0.81 | -0.20 | 4.20 | 9.71 |
|  | centroid | 0.70 | 0.76 | 0.80 | 0.81 | 0.29 | 4.62 | 11.3 |
| hihat | raw | 0.54 | 0.75 | 0.84 | 0.85 | -0.16 | 6.61 | 13.6 |
|  | max | 0.74 | 0.80 | 0.84 | 0.85 | -0.07 | 4.92 | 11.1 |
|  | nearest | 0.71 | 0.78 | 0.84 | 0.85 | -0.13 | 5.55 | 12.7 |
|  | rise | 0.71 | 0.78 | 0.84 | 0.85 | -0.60 | 5.55 | 12.8 |
|  | centroid | 0.71 | 0.78 | 0.84 | 0.85 | -0.13 | 5.52 | 12.7 |
| tom | raw | 0.60 | 0.75 | 0.76 | 0.76 | 1.82 | 3.62 | 6.55 |
|  | max | 0.50 | 0.71 | 0.74 | 0.76 | 2.53 | 6.65 | 8.66 |
|  | nearest | 0.50 | 0.72 | 0.74 | 0.76 | 2.87 | 6.08 | 7.13 |
|  | rise | 0.50 | 0.73 | 0.74 | 0.76 | 2.30 | 5.93 | 6.90 |
|  | centroid | 0.50 | 0.72 | 0.74 | 0.76 | 2.85 | 6.06 | 7.08 |
| cymbal | raw | 0.45 | 0.70 | 0.89 | 0.94 | -4.25 | 8.82 | 16.8 |
|  | max | 0.67 | 0.70 | 0.80 | 0.93 | -4.99 | 11.2 | 25.4 |
|  | nearest | 0.69 | 0.76 | 0.85 | 0.94 | -3.21 | 9.82 | 25.2 |
|  | rise | 0.68 | 0.75 | 0.85 | 0.94 | -3.87 | 9.95 | 25.6 |
|  | centroid | 0.69 | 0.75 | 0.85 | 0.94 | -3.32 | 10.1 | 25.1 |

All classes pooled (micro), refining every class: spread p95 18.8 ms with `max`, 16.4 with
`nearest`, 16.6 with `rise` and 16.6 with `centroid`; F@10 0.632, 0.647, 0.647 and 0.645.
`nearest`, `rise` and `centroid` are equivalent and all beat `max`; none beats leaving
kicks, snares and toms unrefined (raw rows; `adtof_mix_selrefine`: micro p95 14.3 ms).

Refinement on the mixture instead of the drum stem: see `adtof_mix_selrefine` "mixture
only" under "Recommendation" (hi-hats and cymbals) and `dsp_onsets` "max, on the mixture"
below.

### Tier B, ADTOF on the drum stem

| class | time | F@5 | F@10 | F@20 | F@50 | bias ms | sd ms | p95 ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| kick | raw | 0.61 | 0.80 | 0.90 | 0.92 | -1.44 | 7.08 | 15.6 |
|  | max | 0.55 | 0.67 | 0.82 | 0.92 | 1.28 | 11.4 | 26.6 |
| snare | raw | 0.71 | 0.78 | 0.81 | 0.82 | -0.72 | 4.31 | 9.19 |
|  | max | 0.64 | 0.70 | 0.79 | 0.82 | 0.46 | 6.95 | 15.8 |
| hihat | raw | 0.58 | 0.76 | 0.84 | 0.85 | -1.46 | 6.28 | 13.0 |
|  | max | 0.74 | 0.80 | 0.84 | 0.85 | -0.10 | 4.89 | 11.0 |
| tom | raw | 0.66 | 0.80 | 0.80 | 0.80 | 1.11 | 3.39 | 6.42 |
|  | max | 0.52 | 0.74 | 0.78 | 0.80 | 2.53 | 6.80 | 8.69 |
| cymbal | raw | 0.46 | 0.72 | 0.89 | 0.95 | -5.10 | 8.59 | 16.8 |
|  | max | 0.68 | 0.71 | 0.81 | 0.95 | -5.18 | 11.4 | 25.4 |

`adtof_drumstem` is ADTOF reading the oracle drum stem instead of the mixture; "raw" is
its own detector time, `max` refines every class. Against ADTOF on the mixture (the "raw"
rows of the table above) it finds more hits and starts closer for kicks and toms: raw F@5 /
F@50 kick 0.61 / 0.92 against 0.52 / 0.87, tom 0.66 / 0.80 against 0.60 / 0.76. Snare, hi-hat
and cymbal stay within 0.04. Raw spread p95 changes little (kick 15.6 against 17.3 ms; the
other classes within 0.6 ms). Its hits come earlier than on the mixture for kick, snare and
hi-hat (bias −1.4, −0.7 and −1.5 ms with the mixture's calibration, against 0.0, +0.5 and
−0.2), so it would need its own calibration. Refining every class with `max` costs as much
as on the mixture. The stem is the true drum stem; track S ran ADTOF on separated drum stems
and found the same direction (`docs/tracks/S.md`, "ADTOF's drum hits on Tier B": F@5 0.527
→ 0.583 unrefined on htdemucs_ft's drum stem). I did not run `adtof_drumstem` through the
Tier A gate.

### Tier B, dsp_onsets (band classes on the drum stem)

| class | time | F@5 | F@10 | F@20 | F@50 | bias ms | sd ms | p95 ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| kick | raw | 0.32 | 0.68 | 0.76 | 0.77 | 5.05 | 5.04 | 11.5 |
|  | max | 0.48 | 0.59 | 0.71 | 0.77 | 1.88 | 9.98 | 23.1 |
|  | nearest | 0.50 | 0.62 | 0.73 | 0.77 | 1.93 | 8.72 | 21.6 |
|  | rise | 0.50 | 0.63 | 0.73 | 0.77 | 1.42 | 8.59 | 21.3 |
|  | centroid | 0.52 | 0.62 | 0.73 | 0.77 | 1.69 | 8.68 | 21.6 |
|  | max, on mixture | 0.44 | 0.56 | 0.70 | 0.77 | 2.11 | 10.6 | 23.8 |
| snare | raw | 0.50 | 0.53 | 0.54 | 0.55 | 1.07 | 3.44 | 5.97 |
|  | max | 0.48 | 0.52 | 0.54 | 0.55 | -0.90 | 4.34 | 9.61 |
|  | nearest | 0.49 | 0.53 | 0.54 | 0.55 | -0.22 | 3.64 | 8.10 |
|  | rise | 0.49 | 0.53 | 0.54 | 0.55 | -0.45 | 3.64 | 8.04 |
|  | centroid | 0.49 | 0.53 | 0.54 | 0.55 | -0.30 | 3.60 | 7.90 |
|  | max, on mixture | 0.46 | 0.51 | 0.54 | 0.55 | -0.68 | 4.84 | 12.4 |
| hihat | raw | 0.43 | 0.73 | 0.83 | 0.84 | 4.10 | 6.63 | 13.4 |
|  | max | 0.69 | 0.76 | 0.81 | 0.84 | 0.82 | 7.20 | 15.9 |
|  | nearest | 0.70 | 0.77 | 0.82 | 0.84 | 1.06 | 6.56 | 14.4 |
|  | rise | 0.70 | 0.77 | 0.82 | 0.84 | 0.62 | 6.43 | 14.0 |
|  | centroid | 0.70 | 0.77 | 0.82 | 0.84 | 0.99 | 6.51 | 14.1 |
|  | max, on mixture | 0.70 | 0.77 | 0.81 | 0.84 | 0.89 | 6.98 | 15.2 |

dsp_onsets has no tom or cymbal class and finds snares poorly (F@50 0.55 against ADTOF's
0.81). "max, on the mixture" is `dsp_onsets_mixrefine` (`refine_on: mix`).

Generic onsets on the mixture (`dsp_only`, class-agnostic matching):

| variant | F@5 | F@10 | F@20 | F@50 | raw F@5 | raw F@10 | raw F@20 | raw F@50 | bias | sd | p95 | raw sd | raw p95 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| dsp_only | 0.65 | 0.67 | 0.68 | 0.69 | 0.41 | 0.62 | 0.68 | 0.69 | 1.60 | 4.00 | 4.98 | 5.05 | 9.97 |

### Tier A 0.1.1, drums and clicks (11 flac items, oracle stems)

ADTOF (`adtof_mix`, every class refined with `max`):

| class | time | F@5 | F@10 | F@20 | F@50 | bias ms | sd ms | p95 ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| kick | raw | 0.99 | 0.99 | 0.99 | 0.99 | 0.09 | 1.74 | 3.15 |
|  | adtof max | 0.97 | 0.99 | 0.99 | 0.99 | 0.71 | 1.36 | 3.57 |
| snare | raw | 0.99 | 0.99 | 0.99 | 0.99 | 1.08 | 1.95 | 3.60 |
|  | adtof max | 0.99 | 0.99 | 0.99 | 0.99 | 0.28 | 0.99 | 2.39 |
| hihat | raw | 0.97 | 0.98 | 0.98 | 0.98 | -0.19 | 1.93 | 3.84 |
|  | adtof max | 0.98 | 0.98 | 0.98 | 0.98 | 0.86 | 0.49 | 0.82 |

dsp_onsets band classes:

| class | time | F@5 | F@10 | F@20 | F@50 | bias ms | sd ms | p95 ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| kick | raw | 0.83 | 0.87 | 0.87 | 0.87 | 1.64 | 1.68 | 3.56 |
|  | dsp_onsets max | 0.85 | 0.87 | 0.87 | 0.87 | 0.72 | 1.42 | 3.62 |
|  | dsp nearest | 0.85 | 0.87 | 0.87 | 0.87 | 0.73 | 1.41 | 3.62 |
| snare | raw | 0.74 | 0.74 | 0.74 | 0.74 | 0.62 | 1.15 | 2.03 |
|  | dsp_onsets max | 0.74 | 0.74 | 0.74 | 0.74 | 0.13 | 0.92 | 2.48 |
|  | dsp nearest | 0.74 | 0.74 | 0.74 | 0.74 | 0.20 | 0.80 | 1.30 |
| hihat | raw | 0.92 | 0.99 | 0.99 | 0.99 | 2.54 | 1.64 | 3.28 |
|  | dsp_onsets max | 0.99 | 0.99 | 0.99 | 0.99 | 0.84 | 0.51 | 0.81 |
|  | dsp nearest | 0.99 | 0.99 | 0.99 | 0.99 | 0.86 | 0.55 | 0.84 |

Clicks (dsp_onsets):

| class | time | F@5 | F@10 | F@20 | F@50 | bias ms | sd ms | p95 ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| click | raw | – | – | – | – | -0.06 | 0.59 | 0.98 |
|  | max | – | – | – | – | 0.01 | 0.13 | 0.24 |
|  | nearest | – | – | – | – | 0.01 | 0.13 | 0.24 |
|  | rise | – | – | – | – | -0.03 | 0.29 | 0.47 |
|  | centroid | – | – | – | – | -0.03 | 0.12 | 0.23 |

### Why refinement fails on real drums

`scripts/track_e/neighbour.py adtof_mix drums 8` (8 Tier B drum recordings, 2305 matched
hits), split by the distance to the nearest other candidate:

| nearest other candidate | n | raw: within 5 ms / spread p95 | refined (max): within 5 ms / spread p95 |
|---|---:|---|---|
| 0–2 ms (detected together, e.g. kick + hi-hat) | 1269 | 0.60 / 14.9 ms | 0.68 / 20.6 ms |
| 2–10 ms | 105 | 0.39 / 23.4 ms | 0.58 / 33.3 ms |
| 10–30 ms | 8 | 0.25 / 9.3 ms | 0.62 / 28.6 ms |
| more than 30 ms | 923 | 0.77 / 12.1 ms | 0.92 / 13.2 ms |

Refinement puts more hits within 5 ms in every group and lengthens the tail in every group,
most where hits coincide. A narrower window does not fix it (`scripts/track_e/refine_eval.py`,
first 20 Tier B items, ADTOF): ±10 ms instead of ±30 ms brings snare spread p95 from 14.9 to
11.4 ms (raw 8.8) and kick from 26.8 to 23.5 ms (raw 19.2), but lowers hi-hat F@5 from 0.77
to 0.71 and cymbal F@5 from 0.80 to 0.64.

### Pitched notes

Class `note` is shared by bass and lead; the per-stem rows use the bench's per-stem keys
(`recall_*ms.note@bass`, `timing_*_ms.note@bass`): recall (R@t) and timing by the true
note's stem, from the same class matching. Tier B (backing synthesized under the E-GMD
drums, oracle stems):

SuperFlux (`dsp_onsets`):

| class | time | F@5 | F@10 | F@20 | F@50 | bias ms | sd ms | p95 ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| note | raw | 0.21 | 0.35 | 0.41 | 0.41 | 5.85 | 3.81 | 7.24 |
|  | dsp max | 0.21 | 0.34 | 0.37 | 0.41 | 5.65 | 8.61 | 23.4 |

Basic Pitch:

| class | time | F@5 | F@10 | F@20 | F@50 | bias ms | sd ms | p95 ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| note | raw | 0.50 | 0.62 | 0.64 | 0.64 | -0.28 | 4.44 | 8.77 |
|  | adtof_bp (max) | 0.35 | 0.54 | 0.59 | 0.64 | 5.74 | 7.05 | 17.4 |
|  | adtof_bp_selrefine | 0.50 | 0.62 | 0.64 | 0.64 | -0.28 | 4.44 | 8.77 |

SuperFlux, per stem:

| class@stem | time | R@5 | R@10 | R@20 | R@50 | bias ms | sd ms | p95 ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| note@bass | raw | 0.56 | 0.87 | 1.00 | 1.00 | 5.35 | 3.97 | 8.26 |
|  | dsp_onsets max | 0.58 | 0.86 | 0.94 | 1.00 | 4.37 | 7.75 | 20.5 |
|  | dsp nearest | 0.48 | 0.87 | 0.98 | 1.00 | 5.15 | 4.85 | 9.73 |
| note@other | raw | 0.38 | 0.78 | 1.00 | 1.00 | 7.04 | 3.12 | 5.25 |
|  | dsp_onsets max | 0.32 | 0.73 | 0.86 | 1.00 | 8.71 | 9.71 | 24.2 |
|  | dsp nearest | 0.27 | 0.80 | 0.97 | 1.00 | 7.43 | 4.15 | 6.68 |

Basic Pitch, per stem:

| class@stem | time | R@5 | R@10 | R@20 | R@50 | bias ms | sd ms | p95 ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| note@bass | raw | 0.83 | 0.99 | 1.00 | 1.00 | 0.18 | 3.84 | 6.37 |
|  | adtof_bp (max) | 0.54 | 0.85 | 0.92 | 1.00 | 5.93 | 7.04 | 17.2 |
|  | adtof_bp_selrefine | 0.83 | 0.99 | 1.00 | 1.00 | 0.18 | 3.84 | 6.37 |
| note@other | raw | 0.64 | 0.92 | 0.99 | 0.99 | -1.40 | 5.45 | 11.0 |
|  | adtof_bp (max) | 0.52 | 0.84 | 0.93 | 0.99 | 5.31 | 7.07 | 17.7 |
|  | adtof_bp_selrefine | 0.64 | 0.92 | 0.99 | 0.99 | -1.40 | 5.45 | 11.0 |

Tier A (11 flac items, oracle stems):

SuperFlux (`dsp_onsets`):

| class | time | F@5 | F@10 | F@20 | F@50 | bias ms | sd ms | p95 ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| note | raw | 0.02 | 0.17 | 0.34 | 0.34 | 9.08 | 4.56 | 7.08 |
|  | dsp max | 0.08 | 0.27 | 0.33 | 0.34 | 6.22 | 6.92 | 12.8 |
|  | dsp nearest | 0.07 | 0.27 | 0.34 | 0.34 | 6.60 | 3.57 | 6.17 |

Basic Pitch:

| class | time | F@5 | F@10 | F@20 | F@50 | bias ms | sd ms | p95 ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| note | raw | 0.39 | 0.50 | 0.54 | 0.54 | -0.16 | 5.29 | 11.6 |
|  | adtof_bp (max) | 0.11 | 0.48 | 0.52 | 0.54 | 6.28 | 5.13 | 10.9 |
|  | adtof_bp_selrefine | 0.39 | 0.50 | 0.54 | 0.54 | -0.16 | 5.29 | 11.6 |

SuperFlux, per stem:

| class@stem | time | R@5 | R@10 | R@20 | R@50 | bias ms | sd ms | p95 ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| note@bass | raw | 0.07 | 0.60 | 1.00 | 1.00 | 7.99 | 4.14 | 6.66 |
|  | dsp_onsets max | 0.28 | 0.93 | 0.97 | 1.00 | 4.79 | 6.11 | 8.68 |
|  | dsp nearest | 0.23 | 0.94 | 1.00 | 1.00 | 5.66 | 3.08 | 5.64 |
| note@other | raw | 0.00 | 0.00 | 1.00 | 1.00 | 14.9 | 0.51 | 0.90 |
|  | dsp_onsets max | 0.00 | 0.00 | 0.88 | 1.00 | 13.8 | 5.93 | 19.0 |
|  | dsp nearest | 0.00 | 0.00 | 1.00 | 1.00 | 11.6 | 0.11 | 0.18 |

Basic Pitch, per stem:

| class@stem | time | R@5 | R@10 | R@20 | R@50 | bias ms | sd ms | p95 ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| note@bass | raw | 0.72 | 0.92 | 1.00 | 1.00 | -0.08 | 5.41 | 12.2 |
|  | adtof_bp (max) | 0.24 | 0.93 | 0.96 | 1.00 | 5.89 | 5.02 | 10.5 |
|  | adtof_bp_selrefine | 0.72 | 0.92 | 1.00 | 1.00 | -0.08 | 5.41 | 12.2 |
| note@other | raw | 0.76 | 0.96 | 1.00 | 1.00 | -0.56 | 4.59 | 8.44 |
|  | adtof_bp (max) | 0.07 | 0.69 | 0.95 | 1.00 | 8.36 | 5.20 | 7.47 |
|  | adtof_bp_selrefine | 0.76 | 0.96 | 1.00 | 1.00 | -0.56 | 4.59 | 8.44 |

SuperFlux on Tier A's `other` stem is late by a constant 12–15 ms (sd 0.1–0.5 ms): the
lead's attack, which the click calibration cannot know. Basic Pitch finds more notes and
is nearly unbiased, but its tail is wider; neither is improved by refinement on Tier B.

### Vocal notes (synthetic proxy)

Bench, `vocal_note`, `vox` and `mix` variants together:

SuperFlux (`dsp_onsets`):

| class | time | F@5 | F@10 | F@20 | F@50 | bias ms | sd ms | p95 ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| vocal_note | raw | 0.10 | 0.32 | 0.44 | 0.52 | 10.7 | 12.7 | 31.0 |
|  | dsp max | 0.29 | 0.34 | 0.37 | 0.53 | 12.4 | 16.2 | 30.8 |

Basic Pitch:

| class | time | F@5 | F@10 | F@20 | F@50 | bias ms | sd ms | p95 ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| vocal_note | raw | 0.20 | 0.35 | 0.46 | 0.72 | 10.3 | 17.9 | 36.5 |
|  | basic_pitch max | 0.37 | 0.43 | 0.50 | 0.76 | 12.7 | 16.8 | 31.2 |
|  | adtof_bp_selrefine | 0.36 | 0.43 | 0.46 | 0.72 | 12.3 | 15.4 | 30.9 |

By phrasing (`scripts/track_e/stem_timing.py` with `M2M_ITEM_FILTER`, `vox` variant, the
same matching):

| phrasing, detector (rule) | F@5 | F@10 | F@20 | F@50 | raw F@5 | raw F@50 | bias ms | spread p95 ms | raw spread p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| detached, SuperFlux (`max`) | 0.61 | 0.68 | 0.68 | 0.68 | 0.28 | 0.68 | +2.77 | 2.78 | 3.65 |
| legato, SuperFlux (`max`) | 0.13 | 0.16 | 0.21 | 0.45 | 0.00 | 0.44 | +19.9 | 27.6 | 29.1 |
| detached, Basic Pitch (`nearest`, `adtof_bp_selrefine`) | 0.56 | 0.67 | 0.67 | 0.79 | 0.37 | 0.80 | +7.01 | 37.2 | 39.3 |
| legato, Basic Pitch (`nearest`, `adtof_bp_selrefine`) | 0.20 | 0.26 | 0.30 | 0.67 | 0.08 | 0.66 | +16.9 | 24.6 | 32.5 |

### Confidence, for the selector

`scripts/track_e/conf_bins.py adtof_bp shared/datasets/tier_b_egmd mix 12`: precision at 50
ms (at 10 ms in brackets) by the event's `confidence`.

| class | 0.0–0.2 | 0.2–0.4 | 0.4–0.6 | 0.6–0.8 | 0.8–1.0 |
|---|---|---|---|---|---|
| cymbal | – | 0.33 (0.33), n=3 | 0.20 (0.17), n=35 | 0.67 (0.64), n=114 | 0.76 (0.76), n=67 |
| hihat | – | 0.75 (0.69), n=52 | 0.88 (0.78), n=215 | 0.99 (0.94), n=1102 | 1.00 (0.90), n=428 |
| kick | – | 0.95 (0.67), n=60 | 0.98 (0.79), n=125 | 1.00 (0.71), n=248 | 1.00 (0.87), n=144 |
| snare | – | 0.76 (0.43), n=21 | 0.97 (0.54), n=39 | 1.00 (0.73), n=99 | 1.00 (0.97), n=322 |
| note (Basic Pitch) | 0.04 (0.04), n=398 | 0.08 (0.07), n=335 | 0.29 (0.26), n=443 | 0.56 (0.50), n=576 | 0.67 (0.54), n=1849 |

Detector confidence is informative and the selector should use it. `timing_confidence` (the
refinement peak's prominence) is not: 98% of events (6530 of 6691) have it at 0.8 or above.

### Real music (Tier C, no ground truth)

`m2m run` on the song in `shared/datasets/user_songs/`, without separation (refinement on the
mixture): with `adtof_bp` (every class refined, `max`) 63% of notes and 14–21% of kicks,
snares and hi-hats moved by more than 10 ms; with `adtof_bp_selrefine` only 6% of hi-hats
did, and nothing else moved. The same 1399 events in both cases. No conclusion about
accuracy is possible without truth, but it agrees with Tier B.

### Cost

Tier B runs, wall time per minute of audio on the CPU (peak RSS, the larger of the bench
process and its children): `adtof_mix_selrefine` 10.7 s (767 MB), `adtof_bp_selrefine`
11.9 s (777 MB), `adtof_dsp_selrefine` 19.3 s (750 MB), `permissive_drums_selrefine` 6.0 s
(783 MB), `permissive_selrefine` 3.9 s (790 MB), `dsp_onsets` 13.4 s (779 MB). Wall time
varies two to three times with the machine's load (other tracks share the CPU; the first
version of this report measured 21.8 s for ADTOF + Basic Pitch under a load average near
48). The bench process and a model runner together exceed 1 GB, so the model benches ran
under the heavy lock.

### Result files

| data | what | result files (under `shared/results/E/`) |
|---|---|---|
| Tier B | ADTOF, four rules | `adtof_mix+oracle_tempo+oracle_stems/20261207T131624Z_8235ed0.json`<br>`adtof_mix_nearest+oracle_tempo+oracle_stems/20261207T141158Z_8235ed0.json`<br>`adtof_mix_rise+oracle_tempo+oracle_stems/20261207T144414Z_8235ed0.json`<br>`adtof_mix_centroid+oracle_tempo+oracle_stems/20261207T164424Z_0ba91fc.json` |
| Tier B | ADTOF on the drum stem | `adtof_drumstem+oracle_tempo+oracle_stems/20261207T221805Z_0ba91fc.json` |
| Tier B | dsp_onsets, four rules and mixture refinement | `dsp_onsets+oracle_tempo+oracle_stems/20261207T090855Z_135f62d.json`<br>`dsp_onsets_nearest+oracle_tempo+oracle_stems/20261207T092029Z_632566c.json`<br>`dsp_onsets_rise+oracle_tempo+oracle_stems/20261207T093448Z_632566c.json`<br>`dsp_onsets_centroid+oracle_tempo+oracle_stems/20261207T094641Z_632566c.json`<br>`dsp_onsets_mixrefine+oracle_tempo+oracle_stems/20261207T095554Z_632566c.json` |
| Tier B | generic onsets | `dsp_only+oracle_tempo/20261207T100051Z_632566c.json` |
| Tier B | recommendation and comparisons | `adtof_mix_selrefine+oracle_tempo+oracle_stems/20261207T102403Z_632566c.json`<br>`adtof_dsp_selrefine+oracle_tempo+oracle_stems/20261207T134621Z_8235ed0.json`<br>`adtof_bp_selrefine+oracle_tempo+oracle_stems/20261207T113004Z_276e7be.json`<br>`adtof_bp+oracle_tempo+oracle_stems/20261207T121237Z_a6a469e.json`<br>`permissive_drums_selrefine+oracle_tempo+oracle_stems/20261207T111852Z_276e7be.json`<br>`permissive_selrefine+oracle_tempo+oracle_stems/20261207T114912Z_276e7be.json`<br>`permissive_drums+oracle_tempo+oracle_stems/20261207T123746Z_8235ed0.json`<br>`adtof_mix_selrefine+oracle_tempo/20261207T111042Z_632566c.json` |
| Tier A, flac | per-class tables | `adtof_mix+oracle_tempo+oracle_stems/20261207T202449Z_0ba91fc.json`<br>`dsp_onsets+oracle_tempo+oracle_stems/20261207T084446Z_135f62d.json`<br>`dsp_onsets_nearest+oracle_tempo+oracle_stems/20261207T084634Z_135f62d.json`<br>`dsp_onsets_rise+oracle_tempo+oracle_stems/20261207T085110Z_135f62d.json`<br>`dsp_onsets_centroid+oracle_tempo+oracle_stems/20261207T085604Z_135f62d.json`<br>`adtof_bp+oracle_tempo+oracle_stems/20261207T202547Z_0ba91fc.json`<br>`adtof_bp_selrefine+oracle_tempo+oracle_stems/20261207T101316Z_632566c.json`<br>`permissive_drums+oracle_tempo+oracle_stems/20261207T205928Z_0ba91fc.json`<br>`permissive_selrefine+oracle_tempo+oracle_stems/20261207T202406Z_0ba91fc.json` |
| vocal proxy | vocal notes | `dsp_onsets+oracle_tempo+oracle_stems/20261207T100144Z_632566c.json`<br>`basic_pitch_stems+oracle_tempo+oracle_stems/20261207T214709Z_0ba91fc.json`<br>`adtof_bp_selrefine+oracle_tempo+oracle_stems/20261207T213011Z_0ba91fc.json` |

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
the selective profiles keep Basic Pitch's own times.

## Recommendation

**Default events stage: `profiles/adtof_mix_selrefine.yaml`.** ADTOF drums on the mixture
(kick, snare, hi-hat, tom, cymbal) with `nearest` refinement of hi-hats and cymbals only; no
pitched notes. It replaces `adtof_bp_selrefine`, which is not eligible.

Why:
- **Eligible.** It passes every Tier A gate on all 33 items, on the mixture alone (clean-case
  p99 4.34 ms) and with oracle stems (4.17 ms).
- **Drums.** ADTOF is well ahead of the DSP band classifier on real drums (Tier B F@50 kick
  0.87 against 0.77, snare 0.81 against 0.55, plus toms and cymbals). Selective refinement
  keeps kicks, snares and toms at the detector's time, where they are best, and refines
  hi-hats and cymbals, which gain at 5–10 ms. Against refining every class (`adtof_mix`):
  micro spread p95 18.8 → 14.3 ms, F@10 0.63 → 0.66.
- **No separation needed.** Refined on the mixture or on the oracle drum stem, the drum rows
  agree within 0.01 F and 0.2 ms (table below).
- **Licence.** ADTOF's weights are CC BY-NC-SA 4.0, allowed in the default (`handoff.md`,
  decision 9). The port's code has no licence file, so the licence class is `unverified`.

Tier B, per class:

| class | time | F@5 | F@10 | F@20 | F@50 | bias ms | sd ms | p95 ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| kick | raw | 0.52 | 0.72 | 0.84 | 0.87 | 0.00 | 8.02 | 17.3 |
|  | adtof_mix (all, max) | 0.52 | 0.63 | 0.77 | 0.86 | 1.50 | 11.3 | 26.2 |
|  | adtof_mix_selrefine | 0.52 | 0.72 | 0.84 | 0.87 | 0.00 | 8.02 | 17.3 |
|  | adtof_mix_selrefine, mixture only | 0.52 | 0.72 | 0.84 | 0.87 | 0.00 | 8.02 | 17.3 |
| snare | raw | 0.69 | 0.78 | 0.81 | 0.81 | 0.53 | 4.41 | 9.25 |
|  | adtof_mix (all, max) | 0.64 | 0.70 | 0.79 | 0.81 | 0.33 | 6.59 | 15.4 |
|  | adtof_mix_selrefine | 0.69 | 0.78 | 0.81 | 0.81 | 0.53 | 4.41 | 9.25 |
|  | adtof_mix_selrefine, mixture only | 0.69 | 0.78 | 0.81 | 0.81 | 0.53 | 4.41 | 9.25 |
| hihat | raw | 0.54 | 0.75 | 0.84 | 0.85 | -0.16 | 6.61 | 13.6 |
|  | adtof_mix (all, max) | 0.74 | 0.80 | 0.84 | 0.85 | -0.07 | 4.92 | 11.1 |
|  | adtof_mix_selrefine | 0.71 | 0.78 | 0.84 | 0.85 | -0.13 | 5.55 | 12.7 |
|  | adtof_mix_selrefine, mixture only | 0.72 | 0.79 | 0.84 | 0.85 | -0.05 | 5.39 | 12.5 |
| tom | raw | 0.60 | 0.75 | 0.76 | 0.76 | 1.82 | 3.62 | 6.55 |
|  | adtof_mix (all, max) | 0.50 | 0.71 | 0.74 | 0.76 | 2.53 | 6.65 | 8.66 |
|  | adtof_mix_selrefine | 0.60 | 0.75 | 0.76 | 0.76 | 1.82 | 3.62 | 6.55 |
|  | adtof_mix_selrefine, mixture only | 0.60 | 0.75 | 0.76 | 0.76 | 1.82 | 3.62 | 6.55 |
| cymbal | raw | 0.45 | 0.70 | 0.89 | 0.94 | -4.25 | 8.82 | 16.8 |
|  | adtof_mix (all, max) | 0.67 | 0.70 | 0.80 | 0.93 | -4.99 | 11.2 | 25.4 |
|  | adtof_mix_selrefine | 0.69 | 0.76 | 0.85 | 0.94 | -3.21 | 9.82 | 25.2 |
|  | adtof_mix_selrefine, mixture only | 0.70 | 0.76 | 0.85 | 0.94 | -3.35 | 9.89 | 25.4 |

**Ranking of the eligible variants on Tier B** (rule 2: `timing_p95_ms`, then `f1_10ms`;
the interval is the bench's bootstrap over per-song F@10, so it need not contain the pooled
F@10):

| profile | spread p95 ms | F@10 | F@10 per-song 95% interval | F@5 / F@20 / F@50 | s per audio min |
|---|---:|---:|---|---|---:|
| `permissive_drums_selrefine` | 13.0 | 0.575 | [0.553, 0.625] | 0.48 / 0.62 / 0.63 | 6.0 |
| `adtof_dsp_selrefine` | 14.2 | 0.591 | [0.611, 0.683] | 0.47 / 0.65 / 0.66 | 19.3 |
| `adtof_mix_selrefine` | 14.3 | 0.656 | [0.636, 0.705] | 0.57 / 0.71 / 0.73 | 10.7 |
| `adtof_mix` | 18.8 | 0.632 | [0.612, 0.685] | 0.57 / 0.70 / 0.73 | 10.5 |

`dsp_only` (also eligible) emits only the generic class, is matched class-agnostically and
cannot be ranked against these. By the primary key alone `permissive_drums_selrefine`
ranks first, 1.3 ms ahead. That lead comes from detecting less: it has no cymbal class (the
widest-tailed class) and no toms, and its snare F@50 is 0.55. Its F@10 interval [0.553,
0.625] lies wholly below `adtof_mix_selrefine`'s [0.636, 0.705]. The result files carry no
interval for `timing_p95_ms`, so rule 3 cannot judge the 1.3 ms. I recommend
`adtof_mix_selrefine`; if rule 2 is applied literally, `permissive_drums_selrefine` wins, and
it needs a drum stem from track S. `adtof_dsp_selrefine` is 0.1 ms ahead of
`adtof_mix_selrefine` on spread (a tie) and behind on pooled F@10 (0.59 against 0.66; the
per-song intervals overlap), because SuperFlux notes add false positives (note F@50 0.41).

**Rule change I now recommend: `rise` instead of `nearest`** in the selective profiles,
because of the audible-attack decision (`docs/DECISIONS.md` item 6). On a slow attack,
`nearest` and `max` land on the envelope peak, the end of the rise. `rise` lands on the
steepest part of the rise, earlier, which is the usual stand-in for a perceived attack (a
perceived attack generally falls between the start of the rise and the peak). Neither is
measured against an audible-attack truth; none exists yet. On drums the choice hardly
matters, because drum attacks rise within a few ms. On the classes the selective profiles
refine, `rise` against `nearest` on Tier B: hi-hat F@5 0.71 with both, spread 12.8 against
12.7 ms; cymbal F@5/10/20 0.68/0.75/0.85 against 0.69/0.76/0.85, spread 25.6 against 25.2
ms. So the cost is at most 0.01 F and 0.4 ms. SuperFlux notes do slightly better with `rise`
(Tier A gate p99 9.08 against 9.64 ms; Tier B note spread 9.7 against 10.1 ms). The decision
therefore changes the rule I recommend but not the profile. The profiles in this branch
still use `nearest`, because every result above was measured with it. Switching needs a
re-bench, which I have not run.

**Track S's `timing_source: stem_band` (main 8a0429c; no new runs here).** Track S reports
that refining ADTOF's hits on the full mixture lowers snare F@5 from 0.63 to 0.47 on its
Tier B grooves, and that refining each drum class on the drum stem in its own band, with
per-class biases, fixes most of it (`docs/tracks/S.md`, "ADTOF's drum hits on Tier B"). It
bears on the recommendation in three ways:
- **It agrees with the selective rule.** My Tier B shows the same direction (snare F@5 0.69
  raw, 0.64 with `max`). `adtof_mix_selrefine` avoids the loss by leaving kicks, snares and
  toms unrefined. Without a drum stem nothing changes: selective refinement stays the
  default.
- **With a drum stem, `stem_band` should replace it.** In S's table (ADTOF on the mixture,
  refined with `stem_band` on the true drum stem) F@5 is 0.754 against 0.527 unrefined: kick
  0.46 → 0.78, snare 0.63 → 0.70, hi-hat 0.51 → 0.73, cymbal 0.47 → 0.89, and S's p95 error
  14.2 → 12.0 ms. Selective refinement cannot gain on kicks and snares at all; this is the
  band-limited refinement of open question 3. I would make ADTOF with `timing_source:
  stem_band` on the drum classes the default for runs that have a drum stem, once it has
  been benched under the protocol (the Tier A gate on all 33 items and `tier_b_egmd@0.2.0`).
  I have not run it, so by rule 1 it is not yet eligible. S's numbers come from its own
  script on seven grooves of `tier_b_egmd_mix`, with a different alignment, so they do not
  compare one-to-one with mine (S's unrefined snare F@5 is 0.63, mine 0.69).
- **It does not combine with `rise`.** The lattice refuses `timing_source` together with a
  non-default `refine_rule`, because `stem_band` picks its own peak; `refine_classes` still
  applies. The `rise` recommendation is for the selective profiles as they stand, without
  `timing_source`.

**Pitched notes (opt-in, not the default):**
- `adtof_bp_selrefine` has the best notes. On Tier B: note F@50 0.64, bias −0.3 ms, spread
  p95 8.8 ms (bass 6.4, other 11.0). It is ineligible: Tier A note p99 is 15.9–23.5 ms. Keep it
  selectable for charts that want melodic notes, marked as failing the gate.
- `adtof_dsp_selrefine` is eligible (gate p99 9.25 ms with oracle stems), but its notes are
  worse: Tier B F@50 0.41, late by 5.8 ms, the delay depending on phrasing. It produces notes
  only when stems exist.

**Permissive (`permissive_only`): `profiles/permissive_drums_selrefine.yaml`** (MIT only):
dsp_onsets band classes on the drum stem with the same selective refinement. It is eligible
with stems (gate p99 3.77 ms on all 33 items) and produces no events without a drum stem.
`permissive_selrefine` adds Basic Pitch notes (Apache-2.0) and is ineligible for the same
reason as `adtof_bp_selrefine`. Both keep dsp_onsets' kick time unrefined, and it is 5.1
ms late on real kicks (Tier B), where ADTOF's kicks sit at 0.0 ms.

Tier B, permissive profiles:

| class | time | F@5 | F@10 | F@20 | F@50 | bias ms | sd ms | p95 ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| kick | raw | 0.32 | 0.68 | 0.76 | 0.77 | 5.05 | 5.04 | 11.5 |
|  | permissive_drums (all, max) | 0.48 | 0.59 | 0.71 | 0.77 | 1.88 | 9.98 | 23.1 |
|  | permissive_selrefine | 0.32 | 0.68 | 0.76 | 0.77 | 5.05 | 5.04 | 11.5 |
|  | permissive_drums_selrefine | 0.32 | 0.68 | 0.76 | 0.77 | 5.05 | 5.04 | 11.5 |
| snare | raw | 0.50 | 0.53 | 0.54 | 0.55 | 1.07 | 3.44 | 5.97 |
|  | permissive_drums (all, max) | 0.48 | 0.52 | 0.54 | 0.55 | -0.90 | 4.34 | 9.61 |
|  | permissive_selrefine | 0.50 | 0.53 | 0.54 | 0.55 | 1.07 | 3.44 | 5.97 |
|  | permissive_drums_selrefine | 0.50 | 0.53 | 0.54 | 0.55 | 1.07 | 3.44 | 5.97 |
| hihat | raw | 0.43 | 0.73 | 0.83 | 0.84 | 4.10 | 6.63 | 13.4 |
|  | permissive_drums (all, max) | 0.69 | 0.76 | 0.81 | 0.84 | 0.82 | 7.20 | 15.9 |
|  | permissive_selrefine | 0.70 | 0.77 | 0.82 | 0.84 | 1.06 | 6.56 | 14.4 |
|  | permissive_drums_selrefine | 0.70 | 0.77 | 0.82 | 0.84 | 1.06 | 6.56 | 14.4 |
| note | raw | 0.50 | 0.62 | 0.64 | 0.64 | -0.28 | 4.44 | 8.77 |
|  | permissive_drums (all, max) | 0.35 | 0.54 | 0.59 | 0.64 | 5.74 | 7.05 | 17.4 |
|  | permissive_selrefine | 0.50 | 0.62 | 0.64 | 0.64 | -0.28 | 4.44 | 8.77 |

Options and caveats:
- **`adtof_drumstem`** reads the drum stem instead of the mixture. On Tier B with the true
  drum stem it finds more kicks and toms (raw F@50 kick 0.92 against 0.87, tom 0.80 against
  0.76; kick F@5 0.61 against 0.52), but its times are 0.7–1.5 ms earlier than the mixture's
  calibration assumes and it has no Tier A gate run, so it is not eligible yet. When a drum
  stem exists, ADTOF on the drum stem with `timing_source: stem_band` is the combination to
  bench next.
- **For sync and calibration**, use snares and hi-hats, not kicks or cymbals.
- **ADTOF's bias is unstable** (2.5 ms between songs). It is applied as measured and flagged
  in every chart's warnings.

## What failed or misled

- **Tier A as evidence for refinement.** On Tier A every refinement rule looks excellent
  for drums (hi-hat spread 3.3 → 0.8 ms). On real drums it lengthens the tail for kicks,
  snares, toms and cymbals. Synthetic hits that coincide to the sample cannot show the
  failure; refinement work should be judged on Tier B.
- **Basic Pitch notes and the Tier A gate.** Basic Pitch is the better note detector on
  Tier B (F@50 0.64 against SuperFlux's 0.41, nearly unbiased), but its timing tail on Tier A
  (note p99 15.9–23.5 ms) fails the 12 ms gate, so no profile with Basic Pitch notes is
  eligible. Refining them does not help (Tier B spread p95 8.8 → 17.4 ms with `max`).
- **Refining pitched notes.** Refinement widens the spread for bass and lead with both
  detectors on Tier B. On Tier A, SuperFlux notes refined with `nearest`, `rise` or
  `centroid` tighten (note p99 18.5 → 11.1–11.4 ms) but stay 6–12 ms late, which the gate
  does not see.
- **The four refinement rules on drums from a full-band envelope.** None fixes kicks; a
  narrower window trades hi-hat and cymbal gains for a little snare and kick gain.
- **dsp_onsets as a drum transcriber.** No tom or cymbal class, and weak on snares (Tier B
  snare F@50 0.55, kick 0.77, against ADTOF's 0.81 and 0.87). It is still the permissive
  drum option.
- **ADTOF calibration.** ADTOF detects nothing on sine clicks, so it is calibrated on Tier A
  songs: −5.28 ms, varying by 2.5 ms between songs, flagged as unstable, not tuned.
- **Earlier numbers that had to be withdrawn**: the Tier A 0.1.0 note-off click (fixed by the
  coordinator in 0.1.1), E-GMD's per-recording offsets (fixed in `tier_b_egmd@0.2.0`) and the
  matching's arbitrary pairs (fixed on main in 135f62d). Only the current numbers are
  reported.
- **`timing_confidence` as a selector input.** The refinement prominence saturates near 1.
- **YAML 1.1 `on:` keys.** Profile parameters named `on` were read as the boolean true until
  quoted (`"on": [stems]`).
- **Two analysis scripts bypassed the official matching** (`conf_bins.py`, `neighbour.py`
  called `mir_eval` directly); fixed, and their numbers re-run.

## Open questions

1. **Basic Pitch's timing tail** is what keeps pitched notes out of the eligible default.
   Candidates: sub-frame onset times from Basic Pitch's onset activation (parabolic, as for
   ADTOF), or timing each Basic Pitch note by a SuperFlux onset on the same stem within a few
   frames (Basic Pitch decides that a note exists, SuperFlux when). Neither is built.
2. **Slow attacks.** The audible-attack decision makes the note start the wrong target for
   bowed and pad notes, and Tier A has no attack-time truth to measure against. Needed: a
   perceptual attack definition for Tier A's soft cases, and a refinement that can move
   later than 30 ms when the envelope rises slowly (a window that depends on rise time).
3. **Band-limited refinement per class** (kick on a low band of the drum stem, snare on a
   mid band, hi-hat and cymbal on a high band), to stop a kick taking a hi-hat's time. Track
   S built it as `timing_source: stem_band`, with per-class biases calibrated on drum sounds
   (`calibration/timing_source.json`); see "Recommendation". Still open: a bench under the
   protocol, and what to do without a drum stem (S's band-limited mixture gets about 40 % of
   the gain).
4. **A refinement rule per class**: `max` gives hi-hats the best spread (11.1 against 12.7
   ms for `nearest`), and `nearest`, `rise` and `centroid` tie on cymbals (25.1–25.6 ms).
   The lattice has one rule per profile.
5. **Drums-only charts leave drumless passages empty** (intros, breaks, a cappella). Generic
   onsets refined on the mixture are tight on Tier B (class-agnostic spread p95 5.0 ms) and
   pass the gate (`dsp_only`); adding them as class `onset` beside ADTOF's drums is not
   measured.
6. **Real vocal ground truth.** The vocal answer rests on a synthetic proxy.
7. **Separated stems.** Every stems number here uses oracle stems; re-measure on track S's
   stems.
8. **The ADTOF port's licence** is unverified (no licence file in xavriley/ADTOF-pytorch).
9. **A permissive drum transcriber** (for example trained on E-GMD's CC BY 4.0 data) would
   give the permissive profile toms, cymbals and better snares; not attempted.
10. **E-GMD's alignment** is fixed here by measurement; the offsets could be reported
    upstream.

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
- `scripts/track_e/conf_bins.py` and `neighbour.py` now use `m2m.metrics._match` (they
  called `mir_eval` directly before, contrary to the README).

## Contract questions

- **Matching** (raised in the first version of this report): adopted on main in 135f62d;
  every number here is re-measured with it.
- **One `source` per event**: deferred to Phase 2 (`docs/DECISIONS.md`).
- **Per-stem keys** (`.note@bass`): added on main; used here for bass and lead.
- **Synthetic datasets labelled tier A.** `vocal_proxy@0.1.0` and `calib_tones@0.1.0` say
  `"tier": "A"` in their index (they are synthetic and generated in the repo), so the bench
  reports `gates_passed` for them. They are not the BENCHMARK's Tier A, and I have not
  treated them as gates. Relabel them (for example `"tier": "A-aux"`), or have the bench
  gate only on `tier_a@`: the coordinator's call.
- **Rule 3 cannot be applied to rule 2's primary key.** Result files carry a bootstrap
  interval for `f1_10ms` (and the tempo keys) but none for `timing_p95_ms`, the primary
  ranking key for events. A per-song bootstrap of the pooled p95 would need per-item errors
  in `.items.json`.
- **The gate is blind to bias.** The timing gate is a spread (p99 after removing the mean
  error), so a detector that is consistently late passes: SuperFlux notes on Tier A, refined,
  are 6–12 ms late (by stem) and pass. Absolute bias is controlled only by calibration, which uses
  clicks and pitched tones and does not see phrasing. A per-class bias limit on Tier A
  (for example |bias| < 3 ms on clean cases) would close this; it changes the gate, so it
  is the coordinator's call.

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
# Gates (all 33 Tier A items) and the recommended profile. On the shared machine, prefix each
# model bench with: flock "$M2M_SHARED/cache/heavy.lock"
m2m bench --profile adtof_mix_selrefine --oracle tempo --variants flac,mp3_128,mp3_320 --track E   # gate, mixture
m2m bench --profile adtof_mix_selrefine --oracle tempo,stems --variants flac,mp3_128,mp3_320 --track E
m2m bench --profile adtof_mix_selrefine --oracle tempo,stems --dataset shared/datasets/tier_b_egmd --track E
```

## Long notes (version 2, part A: events with a measured end)

(The kick sustain's ends were fixed afterwards, in `m2m.sustain` 0.2.0: "Part A follow-up"
at the end of this report.)

The human: "For easy, I can hear some things that should be long notes." Part A is events
whose end is measured, with onsets that keep the Tier A gate; part B (which become holds) is
track C's. Every profile below writes `duration_samples` (measured, an integer sample count
from the event's sample) and `end_beat` (the lattice's existing `Snapper.end_beat`) on
events. No profile changes the selector, so the charts' notes are still taps. Each idea is a
profile that extends `modular_drums_guard`. Results were made at 146bbc4 (`long_kick808_voice`
at 5620900, which only adds that profile and the scorer).

The branch was then rebased onto main deaba58 (S's level gate, the `--double-tempo` work, C's
holds). 146bbc4 is now cb610aa and 5620900 is now 4af5b9b. The two conflicts (lattice settings
and stats, the pipeline's import line) keep both sides. `modular_drums_guard` did not change,
and the level gate stays off unless a profile sets it. `long_kick808` re-benched at the rebased
commit (tier_a_struct and tier_a_808, flac) gives every earlier metric and long-note score
identically; only C's new hold metrics are added, with no holds, since these profiles
make none.

### The ideas

| Profile | Idea | Events that carry a length | Onsets |
|---|---|---|---|
| `long_kick808` | 1: kick + 808 sustain | the default's `kick` events: the length of the sound each starts in the bass stem | the default's, unchanged |
| `long_bp` | 2: Basic Pitch on stems | new `note` (struck; bass and vocal stems only; kept when the stem's flux peaks 0–16 ms before Basic Pitch's onset) and `pad`/`bowed` (slow attack, any stem); 1 beat or more | struck: Basic Pitch's onset; soft: the audible attack |
| `long_env` | 3: envelope segmentation per stem | new `note`/`pad`/`bowed` from level jumps of each stem; 1 beat or more | struck: flux peak; soft: audible attack |
| `long_voice` | 4: voiced segments on the vocal stem | new `vocal_note`/`bowed`: pYIN voiced, pitch-stable runs of the vocal stem; 1 beat or more | struck: the nearest flux peak within 30 ms; soft: audible attack |
| `long_kick808_voice` | 1 + 4 | both of the above | as above |

Idea 5 (Mapperatorinator's long notes as candidates) was not tried: its output is a game
map, so it can propose where holds go but cannot give a measured end.

**Classing.** A sound's attack is measured from the valley 15 dB under its peak to within
1 dB of the peak. Longer than 100 ms is soft: `pad`, or `bowed` on the vocal stem, timed at
the audible attack (the first frame within 6 dB of the peak; DECISIONS answer 6). Otherwise
it is struck: `note`, or `vocal_note` on the vocal stem. Struck notes are kept only on the
bass and vocal stems (and the mixture when no stem has energy): in the prototype, struck
notes from the other and piano stems matched bass truth across stems with p99 25–50 ms.

**How an end is measured.**
- Kick sustain (`m2m.sustain`): the bass stem's 20–300 Hz level (STFT 2048, hop 5 ms). A
  kick gets a length only if a band onset lies within 40 ms of it and the sound's peak is
  within 15 dB of the stem's loud level. The sound stops at the earliest of the next kick, a
  retrigger (a band onset at least 80 ms later whose level jumps 2 dB or more), and the end
  of the audio. The retrigger's time is moved by −16 ms: band flux peaks lead the sound they
  mark by that much on track S's 808 set (interquartile range within 2 ms). The end is the
  start of the first 50 ms run 10 dB under the peak, else the stop. A length under 100 ms
  is dropped. (This is `m2m.sustain` 0.1.0, which the results of this part use. Version
  0.2.0 changed the end rules: see "Part A follow-up" at the end.)
- `sustain_bp`: Basic Pitch's note end. Chord tones that start together (struck within
  40 ms; soft within 500 ms while the first still sounds) merge into one event, with the
  loudest tone's onset and pitch and the latest end.
- `sustain_env`: the kick sustain's rule on each stem's broadband level, with cuts at level
  jumps of 3 dB or more.
- `sustain_voice`: the end of the voiced run (pYIN, hop 256 at 22.05 kHz; gaps under 50 ms
  bridged, runs split where the pitch moves 0.75 semitone).
- Truth: note-off. The synthesizer then releases linearly (bass 40 ms, other notes 60 ms,
  pads 500 ms, bowed 300 ms), so an end found from the level lands after note-off: 10 dB
  down a linear release is 68 % of it (+27 ms on bass, +340 ms on pads). On the 808 set the
  truth end is the next 808, which cuts the last one.

**Calibration** (`m2m calibrate` on calib_tones, half-beat struck tones on the mixture):
`events.sustain_bp` −3.27 ms, flagged unstable (spread 1.4 ms between the two cases);
`events.sustain_env` and `events.sustain_voice` −15.56 ms (their struck onsets are flux
peaks, as for SuperFlux). Ends are not calibrated. The pipeline removes a backend's bias
from `sample` only, so a backend event's end moves with its onset (+3.3 ms for
`sustain_bp`, +15.6 ms for the other two). The kick sustain is measured in the lattice from
the corrected, refined kick, so its ends are not shifted.

### Results

Scored by `scripts/track_e/long_notes.py` (its docstring has the definitions), in
`shared/results/E/long_notes/` (a first, class-agnostic scoring of the same charts is in
`superseded_v1/` there: it paired a kick's 808 with the pad on the same downbeat). Truth sustained sounds are truth events with a duration,
one per stem and onset (a pad chord is one sound). On the 808 set the 808s are derived as
above, and its pads are added. Sounds match only within a stem family: bass (with the kicks
whose length was measured in the bass stem), or melodic (other, guitar, piano, vocals). The
separator puts tier_a_struct's synthetic bowed "vocals" into the other and piano stems.
Recall and precision use an onset window of 50 ms for struck truth and 250 ms for soft
truth (soft events are timed at the audible attack, 50–170 ms after the truth's start of
the ramp). A found sound's end is right within max(50 ms, 20 % of the true duration)
(mir_eval's offset rule): "end recall" and "end precision" count those. For the long
subset, recall counts truth sounds of a beat or more found by an estimate of any length,
and precision counts estimates of a beat or more that found a truth sound of any length;
end precision is the number that says a hold would be right. Onset F1 is for struck sounds
only; soft ones have no 5–50 ms onset score.

**Gates with these events in the chart** (oracle-free benches, `shared/results/E/<profile>/`).
The 808 set fails its gates for every profile, as for the default: Beat This reads its
150 BPM cases at 75.

| Profile | tier_a (33) gate p99 | tier_a_struct (6) gate p99 | tier_a `note` p95 / p99 / bias | struct `note` p95 / p99 / bias | egmd_mix F1 at 5 / 10 / 20 / 50 ms |
|---|---|---|---|---|---|
| `modular_drums_guard` | 2.28 ms (pass) | 2.58 ms (pass) | – | – | 0.418 / 0.447 / 0.478 / 0.492 |
| `long_kick808` | 2.28 ms (pass) | 2.58 ms (pass) | – | – | 0.418 / 0.447 / 0.478 / 0.492 |
| `long_bp` | 11.27 ms (pass) | 4.53 ms (pass) | 9.15 / 11.70 / +5.66 ms | 10.08 / 11.62 / +2.60 ms | 0.403 / 0.433 / 0.468 / 0.490 |
| `long_env` | 3.96 ms (pass) | 3.83 ms (pass) | 27.86 / 27.90 / +11.30 ms | 9.96 / 11.69 / +6.38 ms | 0.415 / 0.445 / 0.476 / 0.492 |
| `long_voice` | 2.28 ms (pass) | 2.58 ms (pass) | – | – | 0.418 / 0.447 / 0.478 / 0.492 |
| `long_kick808_voice` | 2.28 ms (pass) | 2.58 ms (pass) | – | – | 0.418 / 0.447 / 0.478 / 0.492 |
| diagnostic: `long_bp` without the 1-beat limit | **12.82 ms (fails)** | 8.50 ms (pass) | 10.05 / 14.05 / +4.76 ms | 11.34 / 18.31 / +4.44 ms | 0.425 / 0.487 / 0.531 / 0.555 |
| diagnostic: `long_env` without the 1-beat limit | 8.21 ms (pass) | 5.93 ms (pass) | 9.87 / 30.29 / +8.88 ms | 9.77 / 11.23 / +6.54 ms | 0.403 / 0.433 / 0.464 / 0.481 |

The kick sustain and the voice segments add no onset on Tier A and B (the synthetic vocals
leave every vocal stem silent), so those rows equal the default to the digit. Basic Pitch's
struck notes pass with the one-beat limit and fail without it: shorter bass notes carry the
tail. Their bias on Tier A (+5.7 ms, +2.6 on struct, +0.2 on egmd_mix) is not the
calibrated one: the tone calibration does not transfer to separated stems.

**Sustained sounds of a beat or more** (estimates and truth each of at least one beat).

| Set | Profile | truth / estimates | struck onset F1 5 / 10 / 20 / 50 ms | recall / precision | end recall / end precision | end error median / p95 (signed median) | ends within 50 / 100 / 200 ms, mir |
|---|---|---|---|---|---|---|---|
| tier_a_808 (5) | `long_kick808` | 257 / 133 | 0.90 / 0.90 / 0.91 / 0.91 | 0.58 / 0.99 | 0.54 / 0.89 | 2 / 344 (−2) ms | 0.93 / 0.93 / 0.93, 0.93 |
| | `long_bp` | 257 / 99 | 0.02 / 0.02 / 0.02 / 0.02 | 0.05 / 0.12 | 0.02 / 0.04 | 924 / 1969 (−187) ms | 0.00 / 0.17 / 0.17, 0.33 |
| | `long_env` | 257 / 25 | 0.11 / 0.11 / 0.11 / 0.11 | 0.04 / 1.00 | 0.04 / 0.40 | 1 / 2 (+1) ms | 1.00 / 1.00 / 1.00, 1.00 |
| tier_a_struct (6) | `long_kick808` | 701 / 113 | 0.93 / 0.93 / 0.93 / 0.93 | 0.10 / 1.00 | 0.08 / 0.85 | 31 / 412 (+1) ms | 0.77 / 0.77 / 0.77, 0.77 |
| | `long_bp` | 701 / 1042 | 0.43 / 0.60 / 0.62 / 0.62 | 0.51 / 0.64 | 0.12 / 0.12 | 326 / 1507 (+249) ms | 0.09 / 0.11 / 0.17, 0.24 |
| | `long_env` | 701 / 169 | 0.48 / 0.60 / 0.78 / 0.78 | 0.14 / 0.80 | 0.05 / 0.27 | 639 / 1150 (+47) ms | 0.34 / 0.36 / 0.38, 0.36 |
| tier_a (33) | `long_kick808` | 330 / 269 | – | 0.00 / 1.00 | 0.00 / 0.82 | – | – |
| | `long_bp` | 330 / 1047 | – | 0.28 / 0.63 | 0.10 / 0.27 | 388 / 3101 (+256) ms | 0.03 / 0.04 / 0.11, 0.35 |
| | `long_env` | 330 / 75 | – | 0.01 / 0.55 | 0.00 / 0.01 | 1204 / 1225 (−1204) ms | 0.00 / 0.00 / 0.00, 0.00 |
| egmd_mix (32) | `long_kick808` | 498 / 140 | – | 0.00 / 0.96 | 0.00 / 0.00 | – | – |
| | `long_bp` | 498 / 2064 | – | 0.15 / 0.67 | 0.00 / 0.00 | 1434 / 1765 (−1434) ms | 0.00 / 0.00 / 0.00, 0.00 |
| | `long_env` | 498 / 187 | – | 0.01 / 0.81 | 0.00 / 0.00 | 1663 / 2004 (−1663) ms | 0.00 / 0.00 / 0.00, 0.00 |

`long_voice` has no events on these sets, and `long_kick808_voice` scores exactly as
`long_kick808` on all four. Long truth by set: 808 set, 177 808s and 80
pads; struct, 80 bass notes of 2 beats, 348 pads, 273 bowed; tier_a, 306 pads and 24
bowed (no struck sound lasts a beat); egmd_mix, 498 pads (its bass notes are 0.2 s
staccato).

By truth class (long subset, recall and share of found ends within the mir tolerance,
signed median end error):
- `long_kick808`: 808s 0.84, 0.93, −2 ms; struct bass notes under a kick 0.88, 0.77, +1 ms.
  On tier_a and egmd_mix its long estimates sit on bass notes shorter than a beat; on
  tier_a 82 % of those ends are still within the tolerance (its longest bass notes last
  0.9 beat).
- `long_bp`: tier_a bowed 0.92, 0.27, +308 ms; tier_a pads 0.23, 0.38, +12 ms; struct
  bowed 0.57, 0.03, +339 ms; struct pads 0.46, 0.39, +3 ms; struct bass 0.56, 0.42,
  +174 ms; egmd_mix pads 0.15, 0.00, −1434 ms.
- `long_env`: struct bass 0.70, 0.57, +49 ms; pads and bowed 0.00–0.08.

**All sustained sounds** (any length; the profiles emit only sounds of a beat or more, so
the diagnostic rows without that limit are the fair ones here).

| Set | Profile | truth / estimates | struck onset F1 5 / 10 / 20 / 50 ms | recall / precision | end recall / end precision | end error median / p95 (signed median) | ends within 50 / 100 / 200 ms, mir |
|---|---|---|---|---|---|---|---|
| tier_a_808 (5) | `long_kick808` | 343 / 231 | 0.89 / 0.90 / 0.91 / 0.91 | 0.66 / 0.98 | 0.60 / 0.90 | 2 / 480 (−2) ms | 0.92 / 0.92 / 0.92, 0.92 |
| tier_a (33) | `long_kick808` | 1803 / 650 | 0.61 / 0.61 / 0.61 / 0.61 | 0.36 / 1.00 | 0.28 / 0.77 | 62 / 258 (+61) ms | 0.35 / 0.80 / 0.83, 0.77 |
| | `long_bp`, no limit | 1803 / 1726 | 0.30 / 0.48 / 0.57 / 0.57 | 0.60 / 0.63 | 0.25 / 0.26 | 121 / 1388 (+77) ms | 0.10 / 0.47 / 0.57, 0.41 |
| | `long_env`, no limit | 1803 / 249 | 0.02 / 0.04 / 0.06 / 0.06 | 0.09 / 0.66 | 0.02 / 0.16 | 140 / 11601 (+54) ms | 0.23 / 0.48 / 0.54, 0.25 |
| tier_a_struct (6) | `long_kick808` | 2359 / 252 | 0.26 / 0.26 / 0.26 / 0.26 | 0.10 / 0.96 | 0.08 / 0.70 | 42 / 412 (+29) ms | 0.63 / 0.81 / 0.86, 0.73 |
| | `long_bp`, no limit | 2359 / 1422 | 0.12 / 0.22 / 0.25 / 0.25 | 0.38 / 0.63 | 0.10 / 0.17 | 301 / 1642 (+241) ms | 0.18 / 0.26 / 0.31, 0.28 |
| egmd_mix (32) | `long_kick808` | 6294 / 756 | 0.03 / 0.06 / 0.12 / 0.20 | 0.11 / 0.88 | 0.06 / 0.47 | 51 / 371 (+46) ms | 0.49 / 0.55 / 0.67, 0.53 |
| | `long_bp`, no limit | 6294 / 4127 | 0.29 / 0.43 / 0.45 / 0.45 | 0.47 / 0.71 | 0.08 / 0.12 | 324 / 1114 (+315) ms | 0.17 / 0.23 / 0.31, 0.17 |

**Vocals** (vocal_proxy, 12 items, oracle tempo and stems; diagnostic profiles with only
the long-note backend and no length limit; long subset). Its truth is 168 vocal notes and
72 pads of a beat or more.

| Profile | estimates | struck onset F1 5 / 10 / 20 / 50 ms | vocal notes: recall, ends within mir (signed median) | precision / end precision | `vocal_note` timing p95 / p99 / bias (bench) |
|---|---|---|---|---|---|
| `sustain_voice` alone | 136 | 0.10 / 0.46 / 0.52 / 0.58 | 0.46, 0.88 (+60 ms) | 0.89 / 0.55 | 28.6 / 30.9 / +8.4 ms |
| `sustain_bp` alone | 318 | 0.21 / 0.33 / 0.36 / 0.42 | 0.31, 0.71 (+32 ms) | 0.77 / 0.42 | 19.0 / 29.2 / +7.5 ms |

pYIN's voiced segments give the best ends of any idea on non-drum sounds, but its struck
onsets are loose: a voice `vocal_note` would not pass a 12 ms gate. Nothing on Tier A tests
this (no item has a vocal stem with energy), so the gate rows above cannot show it.

**user song 1** (`m2m run ... --bpm 150`, events of a beat or more; at 150 BPM a beat is
0.4 s). The hold overlays are `shared/cache/track_e/user_song_1_<profile>_bpm150/holds_split.flac`
(music left; right, a click at each onset and a tone held to the measured end, pitched by
stem: bass 440 Hz, other 660, vocals 880, drums 330).

| Profile | Sustained events (≥ 1 beat) | By stem and class | Median length |
|---|---|---|---|
| `long_kick808` | 239 (197) | every kick: drums/kick 239 | 1.5 beats (each 808 rings to the next kick) |
| `long_voice` | 91 (91) | vocals/bowed 74, vocals/vocal_note 17 | 1.4 beats |
| `long_kick808_voice` | 330 (288) | drums/kick 239, vocals/bowed 74, vocals/vocal_note 17 | as the two above |
| `long_bp` | 227 (227) | other/pad 144, vocals/bowed 50, bass/pad 29, bass/note 3, vocals/vocal_note 1 | 1.5–1.75 beats |
| `long_env` | 134 (134) | bass/note 29, other/pad 33, vocals/bowed 36, vocals/vocal_note 36 | bass 12.5 beats |

Where, by section (events of a beat or more):

| Section (start) | `long_kick808` | `long_voice` | `long_bp` |
|---|---|---|---|
| 0:00.4 intro | 41 | 11 | 31 |
| 0:26.0 build | 15 | 11 | 14 |
| 0:38.8 drop | 19 | 7 | 19 |
| 0:51.6 build | 1 | 4 | 10 |
| 0:58.0 drop | 45 | 21 | 45 |
| 1:30.0 bridge | 53 | 18 | 49 |
| 2:08.4 build | 0 | 4 | 4 |
| 2:14.8 drop | 20 | 7 | 25 |
| 2:27.6 outro | 3 | 8 | 30 |

First held vocals (`long_voice`): 0:07.0 (2.2 beats), 0:07.9, 0:08.9, 0:12.9, 0:14.0
(`vocal_note`, 2.6 beats), 0:19.0, 0:21.6, 0:23.7, 0:23.9, 0:25.1 (4.2 beats), 0:26.7
(3.2 beats). The 808s: from 0:00.4 every kick, 174 of them about 1.5 beats (dotted quarters), the
others 0.5 or 1 beat where the next kick comes sooner. `long_env` shows the failure the kick sustain avoids:
the 808 line keeps a flat level and retriggers at each kick, so the envelope finds no cut
and makes 29 bass "notes" with a median of 12.5 beats (up to 15.6).

### Winner: `long_kick808` (with `long_kick808_voice` for the human's ear)

`long_kick808` is the only idea whose ends are right where the truth has the sound it is
built for:
- on track S's 808 set it finds 84 % of the 808s of a beat or more, with precision 0.99,
  and 93 % of their ends within 50 ms (median 2 ms);
- under the struct songs' 2-beat bass notes it finds 88 %, with 77 % of the ends within
  50 ms (signed median +1 ms);
- it creates and moves no onset, so every gate and F1 is the default's to the digit;
- it is what user song 1 has: the bass stem holds most of the energy, and an 808 starts at
  every kick (docs/tier_c/user_song_1.md).

What it does not do: it gives a kick the length of whatever starts with it in the bass
stem. Over a band's bass line that is a bass note: ends run +46 to +61 ms (the release).
On egmd_mix it finds 17 % of the bass notes this way. So "has a length" does not mean
"is an 808"; the selector should make holds only where the length is long, as C decides.

For pads, bowed sounds and voices no idea is good enough to be a default:
- `long_bp` finds the most soft sounds (bowed 0.57–0.92, pads 0.15–0.46), but most of
  its ends are wrong: 24–35 % of the long sounds it finds end within the tolerance
  (signed median about +250 ms), because Basic Pitch's ends include the release and merge
  repeated notes; egmd_mix pads are cut when a struck chord repeats a pad pitch. Its struck notes leave the tier_a gate at 11.27 ms, and at 12.82 ms (fail)
  without the one-beat limit.
- `long_env` finds few sounds anywhere (recall 0.01–0.14 of a beat or more), and its
  struck notes are 6–14 ms late.
- `long_voice` has the best non-drum ends (vocal_proxy: 88 % of the vocal notes it finds
  end within the tolerance) but finds half of them, with loose onsets (p95 29 ms). On
  user song 1 it holds 91 vocal phrases, 74 of them `bowed` (ungated). Whether those are the
  long notes the human hears is for the ear: `long_kick808_voice` is the profile to try.

### Changes outside the events stage (version 2)

- `src/m2m/lattice.py` (minimal, opt-in): settings key `sustain` (default `None`, off).
  When set, `m2m.sustain.apply` runs after the merge and before snapping. It sets
  `duration_samples` on events of the listed classes and adds `sustain` stats. It creates
  and moves no time; `end_beat` comes from the existing `Snapper.end_beat`.
- `src/m2m/pipeline.py`: the lattice cache key includes the hash of `src/m2m/sustain.py`
  when `sustain` is set (one line).
- New: `src/m2m/sustain.py`, `src/m2m/backends/events_sustain.py`,
  `src/m2m/envs/pyin_runner.py` (runs in `shared/envs/basic_pitch`, which has librosa),
  calibration files for the three backends, five profiles, `scripts/track_e/long_notes.py`
  and `hold_overlay.py`, tests in `tests/test_track_e.py`.

### Reproducing (version 2)

```sh
# Work directories: hard-linked copies of the cached work (no new separations)
cp -al shared/cache/phase2/work shared/cache/track_e/work
cp -al shared/cache/phase3/work shared/cache/track_e/work_user_song_1
# Per profile P and set (tier_a; tier_a_struct, tier_a_808, tier_b_egmd_mix with --variants flac);
# score right away, the next profile overwrites the charts:
m2m bench --profile P --dataset shared/datasets/tier_a_struct --variants flac --track E \
  --keep-work shared/cache/track_e/work --reuse-work
python scripts/track_e/long_notes.py --dataset shared/datasets/tier_a_struct --variants flac \
  --work shared/cache/track_e/work --profile P --out shared/results/E/long_notes/P__tier_a_struct__SHA.json
# Diagnostics: the profile without `min_beats: 1`; for vocal_proxy, `events: [{backend: sustain_voice}]`
# (or sustain_bp) alone, with --oracle tempo,stems.
# user song 1 (under the heavy lock):
m2m run shared/datasets/user_songs/<user song 1> --bpm 150 --profile P \
  --work shared/cache/track_e/work_user_song_1 --out shared/cache/track_e/user_song_1_P_bpm150
python scripts/track_e/long_notes.py --chart shared/cache/track_e/user_song_1_P_bpm150/chart.json --out ...
python scripts/track_e/hold_overlay.py shared/cache/track_e/user_song_1_P_bpm150/chart.json --min-beats 1
```

## Part A follow-up: lengths that stop where the bass sound stops (`m2m.sustain` 0.2.0)

Request (coordinator, after C's step 2, which ran holds on `long_kick808`). Three kinds of
length error in `m2m.sustain` made wrong holds:
1. Staccato bass: on E-GMD the kicks got lengths of 1 to 2 beats over a 0.2 s bass.
2. Ring-outs: the measure stopped about 0.8 s before the derived end, and some lengths ran
   past the next 808.
3. Struct's 2-beat bass notes came out shorter.

Fix the measure; keep the 808 set's and trap's recall and end accuracy. Only the lattice
and the selection rerun.

Results are at de67e18 on a clean tree, in my hard-linked work directories. The branch was
then rebased onto main 5ab59dd, where de67e18 is f4e6bc5. Main had made
`holds_kick808_replace_easy1p5` the default and merged the split track; neither touches
`m2m.sustain`, the lattice or the scorer. The work directories are
`shared/cache/track_e/work` and `work_user_song_1`. The before numbers are:
- C's step 2 result files (`shared/results/C/`, at 0da5117 and 78cfa1e);
- `long_kick808`'s 0.1.0 charts, rescored by the current scorer, so that both versions face
  the same truth.

### What was wrong

1. **E-GMD's staccato bass.** The bass stem behaves exactly like the true one, so this is
   not separation bleed.
   - The bass plays eighths of 0.196 s, and the next note starts 20 to 40 ms after each
     note-off. Every one of the 3952 consecutive pairs changes pitch.
   - Each note's 40 ms release overlaps the next note, so the band level falls only 3 to
     6 dB between notes. The 10 dB drop never comes.
   - The band flux misses the retrigger. The bass alternates an octave (velocity 0.8 low,
     0.6 high), and the low note's second harmonic already sounds where the high note goes.
     The high note's onset therefore jumps 0 to 1.5 dB (the rule needs 2 dB), or the flux
     shows no onset at all.
   - So a length ran to the next loud note or the next kick: 140 kick lengths of a beat or
     more on the set, none with a right end.
2. **Ring-outs and overruns** (808 set).
   - A ring-out is the last 808, with nothing after it. The 0.1.0 measure ended it 10 dB
     down (1.15 decay times). The derived truth ran 4 decay times, capped by the file's end;
     4 of the 5 are capped, so the truth was in effect "until the file ends".
   - The overruns (the 0.75 s on `dist_140` among them) are 808s the lattice did not detect,
     for example one a sixteenth after another. With no kick there and no flux jump, the
     measure ran to the next detected kick.
   - Of 0.1.0's 37 lengths of 1.5 beats or more on the set, 7 were such overruns and 5 were
     ring-outs.
3. **Struct's 2-beat notes.** Only `trap` has bass notes of a beat or more: 56 of 1.5 beats
   and 24 of 2 beats.
   - Every 2-beat note has a second kick 1 beat in, and "a new kick ends the sound" stops it
     there: 1 of the 24 reached 2 beats.
   - `waltz`'s wrong easy hold was a 0.9-beat note that ran on.

### The fix

`m2m.sustain` 0.2.0 makes these the defaults (the docstring has the full rules):

- **Shape-change cut** (`change`).
  - The measure: one minus the cosine similarity of the band's magnitude spectra 30 ms
    apart. A cut needs 0.15 or more, at least 80 ms after the hit, while the level is still
    within the drop depth of the peak.
  - A new note at another pitch changes the band's shape; an 808 that only decays does not.
    The table below gives the change measure itself, from the true sounds on each set.
  - A change within 30 ms before the next kick is that kick's attack seen early, so the
    kick's measured time stays the end. Without this rule, an 808 cut by the next one
    measured 1.48 to 1.49 beats instead of 1.50.
- **Drop 20 dB** instead of 10 (ring-outs, below).
- **Every next kick still ends a kick's sound.** A new kick is a hit the player hears.
  `next_hit_needs_onset` (off) makes a next kick count only if the stem starts a sound with
  it (measured below).
- The lattice stats count lengths by end rule (`sustain.ends`). `sustain.VERSION` is in
  the stats and in the lattice cache key.

| Set | change inside sounds (p95 / p99) | at the next note's start, pitch change (p5 / median) | same pitch (p5 / median) |
|---|---|---|---|
| egmd_mix | 0.005 / 0.022 | 0.39 / 0.52 | – |
| tier_a | 0.003 / 0.014 | 0.30 / 0.50 | 0.12 / 0.24 |
| 808 set (any next 808) | 0.013 / 0.025 | 0.25 / 0.45 | – |
| tier_a_struct | 0.11 / 0.19 | 0.30 / 0.50 | 0.07 / 0.28 |

Where a note changes pitch, the cut lands at the next note's start (thresholds 0.15 to 0.2).
- Median offset: egmd_mix −1 ms, tier_a −3 ms, struct's songs −5 to +1 ms.
- So the cut is 24 to 36 ms after the truth's note-off, inside the scorer's 50 ms tolerance.

The exception is struct's `pop_long`, where the change also fires early inside notes that
sit under a kick. Tier A's kick (a sweep from 155 to 45 Hz, decaying over 180 ms) leaks into
the bass stem and moves the band's shape for about 150 ms after the hit. Those notes are
shorter than a beat, so no hold is affected, and struct's end precision over all lengths
stays 0.70.

Tried and rejected (offline, on the lattice kicks):
- **STFT 1024.** It finds E-GMD's notes: lengths of a beat or more fall from 140 to 21. But
  on trap's 55 Hz notes the shorter window makes the level ripple 5 dB every 55 ms, the flux
  fires on that ripple, and struct's long ends come out a median 469 ms early.
- **Ignoring changes at the lattice's snares and toms.** On E-GMD the note changes fall on
  snares, so 30 wrong lengths of a beat or more come back.
- **Requiring the hit's strongest bin to fall.** True changes fall a median 22 dB on E-GMD
  but only 4.7 dB on struct, so the fall does not separate them.
- **`next_hit_needs_onset` on** (benched at 7a8c620). Struct's notes of 2 beats or more go
  from 0 to 18, 14 of them right.
  - It also merges 4 of trap's 1.5-beat notes with the same-pitch note that follows with no
    gap. The audio is one tone (no onset, level within 1 dB), so the merged note measures
    3.57 beats where the truth counts two.
  - In `holds_kick808_replace_easy1p5` the merged holds swallow a kick tap, and the easy
    taps change: struct notes per song 151.8 → 150.5, pacing 0.975 → 0.951, precision 0.92.
  - So it stays an option, off.
- **Thresholds.** A change threshold of 0.2 instead of 0.15 is the same on every set but
  struct, where it catches 6 fewer same-pitch restarts; on user song 1 it differs by one kick.

### Ring-outs: the truth and the measure (agreed with track C)

How far down a decaying 808 "ends" has no perceptual measurement here, so the human's ear
decides.
- 10 dB down (loudness about halved) is too early: the 808 is plainly still sounding.
- 35 dB down (4 decay times) is near silence under any accompaniment, and the cap makes the
  truth depend on where the file ends.
- **Agreed with C: 20 dB down** (amplitude a tenth), for both the truth and the measure.

C pointed out that `synth_808` saturates (tanh of drive times the tone), which holds the
level up, so the 20 dB point must include the drive:
- `decay_end_s` is identical in C's `m2m.chartmetrics` (their commit 7a991de, not yet on
  main) and in `scripts/track_e/long_notes.py`.
- Every 808 ends at the next 808's start, at its 20 dB point, or at the file's end,
  whichever comes first. On today's set only the ring-outs reach their 20 dB point.

Seconds after the ring-out's start:

| Case | decay | truth before (4 decay times, capped) | truth now (20 dB) | measure 0.1.0 (10 dB) | measure 0.2.0 (20 dB) |
|---|---|---|---|---|---|
| sine_150 | 0.9 | 2.40 (capped, −23 dB) | 2.07 | 1.04 | right |
| dist_140 (drive 4) | 0.7 | 2.43 (capped) | 2.43 (its 20 dB point, 2.58, is past the file's end) | 0.81 | right |
| click_160 | 0.6 | 2.40 (−35 dB) | 1.38 | 0.69 | right |
| layered_130 | 0.9 | 2.58 (capped, −25 dB) | 2.07 | 1.04 | right |
| limited_150 | 0.9 | 2.40 (capped, −23 dB) | 2.07 | 1.04 | right |

With the new truth, all 5 ring-outs are right at 0.2.0 and none at 0.1.0. ("Right" is the
scorer's tolerance: the larger of 50 ms and 20 % of the duration.)

### Results

**Holds** (no oracles). Each cell gives the holds in the whole set and how many are right
at 50 ms; precision is the same at 5, 10, 20 and 50 ms throughout. Before: C's files.
After: de67e18. C's chartmetrics on main still derives the 808s with 4 decay times; under
the agreed 20 dB truth the 808 set's holds stay right.

| Set | profile (`m2m.sustain`) | easy | normal | hard | expert | easy notes/song, `pacing_corr.easy` | gate p99 |
|---|---|---|---|---|---|---|---|
| tier_a (33) | every row | 0 | 0 | 0 | 0 | 24.9, 0.923 | 2.17 ms |
| tier_a_struct (6) | `default` | 0 | 0 | 0 | 0 | 151.8, 0.975 | 2.54 ms |
| | `replace` 0.1.0 | 1, 0 right | 0 | 5, 5 right | 5, 5 right | 151.8, 0.975 | 2.54 ms |
| | `replace` 0.2.0 | 0 | 0 | 5, 5 right | 5, 5 right | 151.8, 0.975 | 2.54 ms |
| | `easy1p5` 0.1.0 | 49, 48 right | 0 | 5, 5 right | 5, 5 right | 151.8, 0.975 | 2.54 ms |
| | `easy1p5` 0.2.0 | 48, 48 right | 0 | 5, 5 right | 5, 5 right | 151.8, 0.975 | 2.54 ms |
| tier_a_808 (5) | `default` | 0 | 0 | 0 | 0 | 39.8, 1.000 | 3.78 ms (fails) |
| | `replace` 0.1.0 | 3, 0 right | 2, 0 right | 1, 1 right | 0 | 39.6, 0.933 | 3.78 ms (fails) |
| | `replace` 0.2.0 | 3, 3 right | 3, 3 right | 1, 1 right | 0 | 39.8, 1.000 | 3.78 ms (fails) |
| | `easy1p5` 0.1.0 | 25, 21 right | 2, 0 right | 1, 1 right | 0 | 39.6, 0.933 | 3.78 ms (fails) |
| | `easy1p5` 0.2.0 | 24, 24 right | 3, 3 right | 1, 1 right | 0 | 39.8, 1.000 | 3.78 ms (fails) |
| tier_b_egmd_mix (32) | `default` | 0 | 0 | 0 | 0 | 48.9, 0.799 | – |
| | `replace` 0.1.0 | 5, 0 right | 6, 0 right | 33, 0 right | 31, 0 right | 48.8, 0.799 | – |
| | `replace` 0.2.0 | 0 | 0 | 0 | 0 | 48.9, 0.799 | – |
| | `easy1p5` 0.1.0 | 7, 0 right | 6, 0 right | 33, 0 right | 31, 0 right | 48.8, 0.799 | – |
| | `easy1p5` 0.2.0 | 0 | 0 | 0 | 0 | 48.9, 0.799 | – |

(`replace` is `holds_kick808_replace`; `easy1p5` is `holds_kick808_replace_easy1p5`. C's
report quotes `pacing_corr` over all tiers instead, 0.950 for `default` on the 808 set; at
0.2.0 both keys are the default's.)

- **Every hold at 0.2.0 is right**, on every set and in every tier: 103 holds in all. At
  0.1.0, 91 of 256 were right. E-GMD and `waltz` get no holds.
- **The taps are the default's.** Compared with `default`'s files, every non-hold metric of
  both profiles is identical on all four sets. The one exception is `easy1p5`'s anchored
  offset on the 808 set: −0.0586 against −0.0584 ms.
- The 808 set fails its gates as the default does (Beat This reads its 150 BPM cases
  at 75).

**Long-note scores of `long_kick808`** (`scripts/track_e/long_notes.py`; both versions
scored against the agreed truth):

| Set | subset | version | truth / estimates | recall / precision | end recall / end precision | end error median / p95 (signed median) | within 50 / 100 / 200 ms, mir |
|---|---|---|---|---|---|---|---|
| 808 set (5) | ≥ 1 beat | 0.1.0 | 257 / 133 | 0.58 / 0.99 | 0.54 / 0.89 | 2 / 344 (−2) ms | 0.93 / 0.93 / 0.93, 0.93 |
| | | 0.2.0 | 257 / 126 | 0.58 / 0.99 | 0.56 / 0.99 | 2 / 9 (−2) ms | 0.96 / 0.97 / 0.97, 0.97 |
| | all | 0.1.0 | 343 / 231 | 0.66 / 0.98 | 0.60 / 0.90 | 2 / 480 (−2) ms | 0.92 / 0.92 / 0.92, 0.92 |
| | | 0.2.0 | 343 / 230 | 0.66 / 0.98 | 0.64 / 0.95 | 2 / 9 (−1) ms | 0.96 / 0.97 / 0.98, 0.97 |
| tier_a_struct (6) | ≥ 1 beat | 0.1.0 | 701 / 113 | 0.10 / 1.00 | 0.08 / 0.85 | 31 / 412 (+1) ms | 0.77 / 0.77 / 0.77, 0.77 |
| | | 0.2.0 | 701 / 110 | 0.10 / 1.00 | 0.08 / 0.87 | 45 / 412 (+1) ms | 0.70 / 0.77 / 0.77, 0.77 |
| | all | 0.1.0 | 2359 / 252 | 0.10 / 0.96 | 0.08 / 0.70 | 42 / 412 (+29) ms | 0.63 / 0.81 / 0.86, 0.73 |
| | | 0.2.0 | 2359 / 259 | 0.11 / 0.96 | 0.08 / 0.70 | 48 / 412 (+28) ms | 0.61 / 0.81 / 0.87, 0.73 |
| tier_a (33) | ≥ 1 beat | 0.1.0 | 330 / 269 | 0.00 / 1.00 | 0.00 / 0.82 | – | – |
| | | 0.2.0 | 330 / 220 | 0.00 / 1.00 | 0.00 / 1.00 | – | – |
| | all | 0.1.0 | 1803 / 650 | 0.36 / 1.00 | 0.28 / 0.77 | 62 / 258 (+61) ms | 0.35 / 0.80 / 0.83, 0.77 |
| | | 0.2.0 | 1803 / 650 | 0.36 / 1.00 | 0.34 / 0.94 | 47 / 84 (+44) ms | 0.52 / 0.95 / 0.98, 0.94 |
| egmd_mix (32) | ≥ 1 beat | 0.1.0 | 498 / 140 | 0.00 / 0.96 | 0.00 / 0.00 | – | – |
| | | 0.2.0 | 498 / 0 | – | – | – | – |
| | all | 0.1.0 | 6294 / 756 | 0.11 / 0.88 | 0.06 / 0.47 | 51 / 371 (+46) ms | 0.49 / 0.55 / 0.67, 0.53 |
| | | 0.2.0 | 6294 / 748 | 0.11 / 0.89 | 0.10 / 0.83 | 34 / 112 (+33) ms | 0.89 / 0.94 / 1.00, 0.93 |

- **808 set.** Recall is unchanged: 84 % of the 808s of a beat or more are found, bounded by
  the lattice's kicks. 97 % of their ends are within the tolerance (93 % before), and the
  p95 error falls from 344 to 9 ms.
  - The 7 overruns are cut at the missed 808's pitch sweep.
  - Of the lengths of 1.5 beats or more, all 31 are right (25 of 37 before).
  - The one wrong length of a beat or more is a kick the lattice found in `limited_150`'s
    intro where the truth has no 808 (1.01 beats).
- **Struct.** Trap's 1.5-beat notes are all right: 42 of 42 lengths of 1.5 beats or more.
  - The 24 two-beat notes still measure 1 beat, cut by the second kick: 14 of them reach a
    beat and are wrong. That is item 3, and it is the cost of "a new kick ends the sound"
    (the alternative is above).
  - The struck notes' signed end error is +45 ms, against +31 ms before: 20 dB down a 40 ms
    linear release is 90 % of it.
- **tier_a and egmd_mix.** Every length now ends at its own bass note: 94 % and 93 % within
  the tolerance (77 % and 53 % before). None reaches a beat on egmd_mix, where the bass is
  0.2 s.

**The human's song** (`--bpm 150`; per tier: holds, all kicks):

| Profile | easy | normal | hard | expert |
|---|---|---|---|---|
| `replace` 0.1.0 (C) | 3: 0:25.8 and 1:36.2 (2 beats), 2:37.2 (5 beats) | 37 | 46 | 45 |
| `replace` 0.2.0 | 0 | 37 | 45 | 44 |
| `easy1p5` 0.1.0 (C) | 144 (88.4 s held) | 37 | 46 | 45 |
| `easy1p5` 0.2.0 | 142 (85.5 s held), all 1.5 beats | 37 | 45 | 44 |

All 239 kicks still get a length. Their ends come from the next kick (202), a drop (23), a
change (13) and a retrigger (1). As before, 175 lengths measure a dotted quarter (174 at
0.1.0).

The three long holds are gone, and in each the audio says the 808 did not sustain:
- **0:25.8 and 1:36.2.** About 0.2 s after the kick the 808 moves to a new note, with no
  kick on it: the bass stem's dominant frequency goes from 29 to 41 Hz.
- **2:37.2 (the outro).** The 808 is retriggered at the same pitch every dotted quarter,
  0.6 s apart. The lattice finds a kick only under the first, so 0.1.0's "5 beats" was four
  808s; 0.2.0 measures the first at 1.5 beats.

In the harder tiers only two holds change. The outro's 5-beat hold becomes 1.5 beats. The
1-beat hold at 0:34.2 in hard and expert drops out: a change cuts its kick to 0.75 beats.

Since cbbd498 `holds_kick808_replace_easy1p5` is the default (the human's choice by ear:
"the 808s are exactly what the longs are"). So 0.2.0 changes the default's charts. On user song 1,
two of the 144 easy holds the human heard go (0:25.8 and 1:36.2), and the outro's hold
becomes 1.5 beats. On the four sets the default's holds are the `easy1p5` 0.2.0 rows above:
86 holds, all right (80 of 164 at 0.1.0), and the taps are unchanged.

The easy-tier audition of the fixed `easy1p5`, to compare with C's 0.1.0 one:
`shared/cache/track_e/v2f_user_song_1_holds_kick808_replace_easy1p5_bpm150/audition_easy_{mix,split}.flac`.

### What is left

- **Trap's 2-beat notes measure 1 beat**, because a second kick 1 beat in ends them. Whether
  a kick hold may run through a kick the player hears is the selector's (and the ear's)
  question. With `next_hit_needs_onset` the measure gives it, at the cost above.
- **The ring-out convention needs the ear.** 20 dB is a reasoned choice, not a measured one.
  User song 1's outro has no ring-out left to judge: its 808s retrigger.
- **Split charts change too.** Since split_v1 0.3.0 every split profile extends the default,
  so the drums chart's kick holds carry these lengths. SPLIT.md's hold numbers (Slakh kick
  holds 61 to 79 % right; user song 1's drums chart) were made at 0.1.0. I have not rerun them.
- C's 7a991de (`decay_end_s` in `chartmetrics`) is not on main yet. Once both branches are
  merged, `long_notes.py` should import it instead of keeping its copy (they are identical
  today).

### Changes outside the events stage (follow-up)

- `src/m2m/pipeline.py`: the lattice cache key also carries `sustain.VERSION` (one line).
- `src/m2m/sustain.py` 0.2.0 (the rules above) and `scripts/track_e/long_notes.py`
  (`decay_end_s`, the 20 dB truth) are mine, and so are the new tests: a staccato bass ends
  at the next note, a kick inside a held note ends it unless `next_hit_needs_onset` is on,
  and the 20 dB ring-out.

### Reproducing (follow-up)

```sh
# For P in long_kick808 holds_kick808_replace holds_kick808_replace_easy1p5, and each set
# (tier_a; tier_a_struct, tier_a_808, tier_b_egmd_mix with --variants flac):
m2m bench --profile P --dataset shared/datasets/tier_a_808 --variants flac --track E \
  --variant P --keep-work shared/cache/track_e/work --reuse-work
python scripts/track_e/long_notes.py --dataset shared/datasets/tier_a_808 --variants flac \
  --work shared/cache/track_e/work --profile P \
  --out shared/results/E/long_notes/P__tier_a_808__SHA.json
# user song 1, under the heavy lock (only the lattice and the selection rerun):
m2m run shared/datasets/user_songs/<user song 1> --bpm 150 --profile P \
  --work shared/cache/track_e/work_user_song_1 --out shared/cache/track_e/v2f_user_song_1_P_bpm150
m2m audition shared/cache/track_e/v2f_user_song_1_P_bpm150/chart.json --tier easy --mode split \
  --out shared/cache/track_e/v2f_user_song_1_P_bpm150/audition_easy_split.flac
```

The result files are:
- at de67e18: `shared/results/E/{long_kick808,holds_kick808_replace,holds_kick808_replace_easy1p5}/*_de67e18.json`
  and `shared/results/E/long_notes/*__de67e18.json`;
- the 0.1.0 charts rescored: `long_notes/long_kick808__*__146bbc4_rescored_de67e18.json`;
- at 7a8c620: the same profiles with `next_hit_needs_onset` on, scored against the 4 decay
  times truth.

## Bass-stem 808 events (`lattice.bass808` 0.3.0, profile `split_bass808`)

Request (coordinator, after the split track merged). The split bass chart misses most 808s:
- Basic Pitch's 808 onsets are late: `bp_attack` a median +28 ms after the kick,
  `bp_fluxpair` +62 ms.
- Its confidence on the 808 set's clean 808s has a median of 0.18 to 0.40, so few notes
  pass the selector's 0.5 floor.
- On user song 1 the bass chart had 19 to 51 notes per tier and held 23 of the default's easy
  808s.

Spec I9 keeps the kick out of the bass chart: a stem chart's events must be on that stem.
The ask:
- a bass-stem `note` for each measured 808, at the bass stem's own measured attack
  (calibrated, invariant 5), with the 808's measured length and its pitch where measurable;
- no double events where Basic Pitch also found the 808.

A second message (after main 56f94de) made the notes split-only: they must leave the
default's whole-song charts and events alone, and the profile extends `split`.

**Answer.** `m2m.sustain`'s `bass_events` makes the notes in the lattice, in its split-only
layer. A Basic Pitch note on the same 808 **merges** into the note: my time and length,
Basic Pitch's pitch and strength. Profile `split_bass808` is `split` with
`lattice.sustain.bass_events: true` and nothing else.

All results below are at d9b7112 on a clean tree. That is the branch rebased onto main
94fbcdb, with `split` (split_v1 0.6.1) as the before. The work directories are my hard-linked
`shared/cache/track_e/work_split808`, `work_split_a`, `work_split` and `work_split_user_song_1`.

### What the bass stem gives

Measured on the 808 set's separated bass stems (`bs_roformer_sw`) against each 808's first
sample (232 808s that have a kick):

| Rule | finds | median | MAD | p95 \|dev\| | within 5 ms |
|---|---|---|---|---|---|
| the kick detector (drum stem; I9 rules it out) | 232 | −1.8 ms | 1.2 ms | 4.5 ms | 0.97 |
| attack start (`events_split_notes.attack_starts`, `bp_attack`'s settings) | 29 | +1.3 ms | 0.2 ms | 1.0 ms | 1.00 |
| log-flux peak, n_fft 1024, 1 ms hop, 20–1200 Hz, ±15 ms | 232 | −8.0 ms | 0.9 ms | 10.7 ms | 0.20 (bias not removed) |
| `m2m.sustain`'s own band envelope | 232 | +0.4 ms | 1.0 ms | 12.6 ms | 0.77 |
| n_fft 512 peak | 222 | −1.8 ms | 12.6 ms | 29.7 ms | 0.39 |

- **The attack start is the most precise rule, but it rarely fires here.** It needs the
  stem to be quiet just before the attack. On the 808 set one 808 runs into the next, so
  only 29 have that. Where a bass part has gaps (Slakh, tier_a, struct) it is the path most
  notes take.
- **The flux peak finds every 808.** Its offset is mostly a constant, which the calibration
  removes. This table was the first look, with a scratch script; the shipped settings'
  numbers are the calibration's and the bench's below.
- **Basic Pitch is late on user song 1 too.** Its bass notes start a median 26.7 ms after mine
  where the two merge (p10 −1.0 ms, p90 +36.9 ms, 173 notes).

### The rule (`m2m.sustain`, docstring "Bass events")

1. **Which kicks.** Every kick that gets a length from `m2m.sustain` is a candidate.
2. **Time.** The bass stem's attack near the kick: the attack start where the stem is quiet
   before it, otherwise the flux peak. Each path's bias is removed.
3. **Only where the stem starts a sound with the kick.** A note is made only if that attack
   lies within 5 ms of the kick (`bass_agree_ms`). A kick over a held bass note, or with no
   bass, makes none; the stem's own notes stand there.
4. **Length.** The stem's own sound: the 0.2.0 rules with `next_hit_needs_onset`, so a next
   kick ends the note only where the stem starts a sound. The kick keeps its own length for
   the drums chart, where a next kick ends it.
5. **Pitch.** Basic Pitch's where they merge. Otherwise it is measured: the strongest peak
   between 25 and 300 Hz over 250 ms from 40 ms after the attack (the 808's pitch sweep is
   left out), or a sub-octave peak within 10 dB of it.
6. **Merge.** A Basic Pitch note on the stem starting from −30 to +80 ms around the note is
   the same sound. The two become one event:
   - my time and length;
   - Basic Pitch's pitch and strength;
   - the larger confidence;
   - source `events.bp_attack+lattice.bass808`. Its provenance role says which part comes
     from which.

   I chose merge over "prefer mine" so the pitch comes from the detector that measures
   pitch.
7. **Timing confidence.**
   - A flux peak gets its prominence, as the lattice gives a refined time.
   - An attack start gets 0.3, which is what `bp_attack` gives a time from the same rule.
     At 1.0 (0.2.0), those notes outranked Basic Pitch's (0.3) in split_v1's slot scores.
     Slakh's easy bass charts then lost 13 of 87 holds to short notes a kick starts (hold
     recall at 50 ms fell from 0.391 to 0.290).
8. **Split-only.** The notes go into the lattice's split-only layer (step 4 of
   `m2m.lattice`), so its other events are as without them. They merge only with split-only
   notes, continue the split-only ids, and `split_events.json` is written whenever
   `bass_events` is on.

**Versions.**
- 0.1.0 (e8d0d66, never merged) gave the note the kick's length.
- 0.2.0 gave it the stem's own length.
- 0.3.0 has the timing confidence and strength above.

The length choice was measured offline on the 0.1.0 lattices: the share of notes, at a
sustained true bass sound, whose end is right.

| Set | kick's length | stem's own (0.2.0 on) | Basic Pitch's where one merged, else the stem's |
|---|---|---|---|
| 808 set (220 notes) | 0.973 | 0.982 | 0.873 |
| tier_a_struct (191) | 0.791 | 0.812 | 0.681 |
| tier_a (126) | 0.905 | 0.984 | 0.730 |
| tier_b_slakh_split (262) | 0.737 | 0.851 | 0.557 |
| Slakh, sounds of 0.4 s or more (98) | 0.459 | 0.724 | 0.653 |

### Calibration (invariant 5)

`scripts/track_e/calibrate_bass808.py` runs `bass_attacks` with no bias, searching around
the true onsets of the 808 set's 808s on the separated bass stems. It writes
`src/m2m/calibration/lattice.bass808.json`. The same measure on the true stems gives the
separator's shift.

| Path | n | bias | MAD | p95 \|dev\| | spread between cases | stable | on the true stem |
|---|---|---|---|---|---|---|---|
| flux peak | 233 | −8.89 ms | 0.18 ms | 0.84 ms | 0.56 ms | yes | −9.40 ms |
| attack start | 30 | +1.21 ms | 0.27 ms | 0.95 ms | 1.21 ms | no | +1.41 ms |

- The attack path is unstable: its case medians run from +0.27 to +1.49 ms, and three of
  them rest on a single 808 each (click_160 has 10, layered_130 17). Its bias is removed
  anyway, and the file says unstable.
- Provenance records `lattice.bass808` with the flux path's `bias_samples`. The pipeline
  adds a notice when the calibration is missing or stale.
- `m2m backends` lists `lattice.bass808` beside the registered backends: its licence class,
  the flux path's bias and the attack path's. `--check` fails when its calibration is
  missing or stale and names the script that measures it. It is still not a registered
  stage backend (follow-up after the merge).

### Results

**Whole-song charts are the default's.** The check is the split agent's:
- the charts without `instrument`;
- `sections`;
- `tempo_map`;
- the events with the default's ids;
- the `select.heuristic_v1` provenance entry.

Each is compared with `--profile default` at d9b7112. They are identical, byte for byte, on
all 44 Tier A items (the 11 `tier_a` cases as FLAC and both MP3s, the 6 `tier_a_struct`
songs, the 5 cases of the 808 set) and on user song 1 at 150 BPM. User song 1's file holds the
default's 955 events plus 2,796 split-only ones, 224 of them `lattice.bass808`. The
whole-song gate passes on `tier_a` and `tier_a_struct` with the default's numbers (p99 2.17
and 2.54 ms).

**Bass onsets, expert, `split` → `split_bass808`** (no oracles except where stated):

| Set | notes | F1 5 ms | F1 10 ms | F1 20 ms | F1 50 ms | P 10 ms | R 50 ms | bias | p95 |
|---|---|---|---|---|---|---|---|---|---|
| tier_a_808 (5) | – → 165 | – → 0.743 | – → 0.757 | – → 0.757 | – → 0.762 | – → 0.982 | – → 0.620 | +0.2 ms | 1.1 ms |
| tier_a_808, true tempo | – → 166 | – → 0.741 | – → 0.755 | – → 0.755 | – → 0.760 | – → 0.976 | – → 0.620 | +0.2 ms | 1.1 ms |
| tier_a_struct (6) | 365 → 365 | 0.529 → 0.547 | 0.625 → 0.625 | 0.629 → 0.629 | 0.629 → 0.629 | 0.942 → 0.942 | 0.470 → 0.470 | −1.8 → −1.2 ms | 6.5 → 6.2 ms |
| tier_a (33) | 960 → 1010 | 0.546 → 0.609 | 0.799 → 0.835 | 0.856 → 0.881 | 0.859 → 0.883 | 0.930 → 0.945 | 0.753 → 0.791 | −3.5 → −2.5 ms | 9.2 → 8.5 ms |
| tier_b_slakh_split (20) | 1644 → 1650 | 0.360 → 0.374 | 0.560 → 0.566 | 0.632 → 0.635 | 0.699 → 0.700 | 0.685 → 0.692 | 0.591 → 0.592 | −0.2 → −0.1 ms | 25.8 → 25.8 ms |

- **The 808 set gets a bass chart.** `split` has none, with the tempo detected or true.
  - The drums chart is unchanged: F1 0.933 at every tolerance, 0.941 with the true tempo.
  - Pitch is exact on 219 of 220 notes matched to an 808 (one is an octave off, in
    `layered_130`). The lanes follow the contour (0.86, no reversals).
  - Recall stops at 0.62:
    - 42 of the 224 notes carry the kick's confidence, which is below the selector's 0.5
      floor (no Basic Pitch note merged to raise it);
    - 19 are left out by the selector's pacing;
    - 6 kicks sit more than 5 ms off the stem's attack;
    - the drums chart's recall is 0.875 at 50 ms, so some 808s have no kick to start from.
- **Slakh: no onset regression.** `split_bench.py compare` puts the gains at 5 and 10 ms
  outside zero (95 % intervals [+0.0005, +0.031] and [+0.0008, +0.015]). The F1s at 20 and
  50 ms differ by less than 0.003.
- **Lanes on struct** take 68 pitch steps instead of 9. They follow the contour on 0.85 of
  them (0.56 of 9 before); 4 reverse (3 in trap, 1 in waltz).

**Per-instrument Tier A gate** (`split_bench.py gate`, expert bass p99 against 12 ms): tier_a
11.42 → 10.07 ms, tier_a_struct 8.05 → 8.35 ms. Both pass.

**Bass holds** (`--holds`). HP and HR are hold precision and recall at 50 ms; the 10 ms
values differ little.

| Set | tier | holds | HP 50 | HR 50 | coverage |
|---|---|---|---|---|---|
| tier_a_808 | easy / normal / hard / expert | 11 / 19 / 54 / 71 (none before) | 1.000 throughout | 0.000 / 0.203 / 0.282 / 0.373 | 0.000 / 0.231 / 0.307 / 0.403 |
| tier_a_808, true tempo | easy / normal / hard / expert | 17 / 25 / 74 / 102 | 1.000 throughout | 0.000 / 0.305 / 0.395 / 0.548 | 0.000 / 0.279 / 0.409 / 0.556 |
| tier_a_struct | easy | 29 → 28 | 0.414 → 0.821 | 0.000 → 0.000 | 0.001 → 0.077 |
| | normal | 43 → 43 | 0.442 → 0.860 | 0.170 → 0.319 | 0.310 → 0.382 |
| | hard | 162 → 144 | 0.753 → 0.889 | 0.362 → 0.575 | 0.682 → 0.678 |
| | expert | 200 → 186 | 0.765 → 0.903 | 0.425 → 0.650 | 0.891 → 0.754 |
| tier_a (no sustained truth) | hard / expert | 442 → 437 / 559 → 520 | 0.846 → 0.888 / 0.873 → 0.940 | – | – |
| tier_b_slakh_split | easy | 84 → 75 | 0.810 → 0.827 | 0.348 → 0.333 | 0.362 → 0.351 |
| | normal | 122 → 109 | 0.869 → 0.881 | 0.410 → 0.377 | 0.420 → 0.391 |
| | hard | 273 → 269 | 0.842 → 0.851 | 0.408 → 0.392 | 0.455 → 0.439 |
| | expert | 314 → 309 | 0.809 → 0.835 | 0.443 → 0.438 | 0.509 → 0.497 |

- **Every bass hold on the 808 set is right.** The easy tier's HR is 0 because only 5 sounds
  last the easy minimum of 1.5 beats, and the easy tier picks none of them.
- **Trap (struct's only song with sustained bass truth): right holds 34 → 52 of 80.**
  - 39 sounds that `split` played as taps are now holds with the right end.
  - Coverage falls (0.891 → 0.754). `split`'s Basic Pitch holds covered more because they
    ran 2.25 to 2.5 beats over sounds of 0.83 s: trap's spill goes from 0.185 to 0.085.
  - Five right holds are gone because the selector left their notes out, which is pacing:
    a hold counts against a tier's notes by its length. The notes are still in the lattice,
    unchanged (for example 11.15 s, confidence 0.72, on the grid).
- **Slakh is a trade.**
  - Hold precision rises in every tier.
  - Right holds: easy 68 → 62, normal 106 → 96, hard 230 → 229, expert 254 → 258.
  - Wrong holds: 16 → 13, 16 → 13, 43 → 40, 60 → 51.
  - A replay of split_v1 on the same lattices traces this to the length alone. Restoring
    Basic Pitch's confidence on the merged notes changes nothing. Restoring its length brings
    normal's HR back to 0.404 and its right holds to 106, but hold precision falls below the
    as-run values in every tier (normal 0.862).
  - The stem's own length is right more often (table above). Where it goes wrong, a kick's
    bleed into the separated bass stem looks like a new sound and cuts a long bass note.
    Slakh's long bass notes are mostly not 808s, as the request expected.

**End accuracy** (my scorer, as in part A): expert bass notes with a length, matched to a
true sustained bass sound within 50 ms; the end is right within max(50 ms, 20 % of the
sound).

| Set | notes | end right | sounds ≥ 0.4 s: end right | signed end error, median / p95 \|err\| |
|---|---|---|---|---|
| tier_a_808 | – → 163 | – → 0.98 | – → 0.99 (95) | −1.2 ms / 5.3 ms |
| tier_a_struct | 346 → 346 | 0.82 → 0.85 | 0.60 → 0.82 (98) | +41 ms / 238 → 253 ms |
| tier_a | 313 → 325 | 0.62 → 0.69 | 0.94 → 0.94 (145 → 143) | +60 → +62 ms / 259 ms |

**User song 1 at 150 BPM** (no truth). The bass chart, easy / normal / hard / expert:

| | notes | holds | default's 142 easy 808 holds also held in the bass tier |
|---|---|---|---|
| `split` | 19 / 22 / 33 / 51 | 13 / 14 / 32 / 46 | 10 / 11 / 15 / 14 |
| `split_bass808` | 63 / 107 / 160 / 228 | 38 / 71 / 133 / 186 | 28 / 59 / 93 / 135 |

- The bass stem's events on the grid go from 111 of 262 to 275 of 298.
- The lattice made 224 notes:
  - 196 timed by the flux peak and 28 by an attack start;
  - 173 merged with Basic Pitch notes (188 notes absorbed);
  - 51 with a measured pitch;
  - 218 pass the 0.5 floor.
- 12 kicks sit more than 5 ms off the stem's attack, and 3 have no attack.
- Easy's 38 holds are all 1.5 beats long (expert: 165 of 186).
- Nobody has listened to it yet. To hear it:
  `m2m audition shared/cache/track_e/b808_user_song_1_split_bass808_bpm150/chart.json --tier bass.easy --mode split`.

### What is left

- **Notes below the confidence floor.** An unmerged note has the kick's confidence: 19 % of
  the 808 set's notes (6 of 224 on user song 1) fall under the selector's 0.5 floor. A
  confidence for "a kick and a stem attack agree" would lift them. That needs its own
  decision and benchmark.
- **Slakh's easy and normal holds (above).** A bleed-proof "the stem starts a sound" test
  would serve both length rules. (Done in `m2m.sustain` 0.3.0: "Kick lengths that continue
  through kicks inside them", below.)
- **The 808 set calibrates and evaluates.** The biases (two numbers) and the flux path's
  settings (n_fft, band, radius) were chosen on it. Tier A, struct and Slakh are the
  independent checks.
- **Notes Basic Pitch starts early.** On `sine_150` it starts 3 notes 45 to 75 ms before the
  808, with confidence around 0.5. They fall outside the −30 ms merge window and stay
  separate.
- Pitch on struct and Slakh is Basic Pitch's (2 and 13 notes measured). Slakh's truth often
  writes bass an octave above what sounds, so pitch is not scored there.

### Changes outside the events stage (bass events)

- `src/m2m/lattice.py`: `sustain.apply` gets the lattice's `merged_models` and the split-only
  layer. The split-only layer is sorted again after it. Docstring, step 4.
- `src/m2m/pipeline.py`:
  - registers `lattice.bass808` (licence, bias) and adds a notice when its calibration is not
    measured;
  - the lattice key carries its code, version and biases;
  - a merged model's role says that time and length come from `lattice.bass808`, pitch and
    strength from the other;
  - `split_events.json` is written and read when `bass_events` is on.
- Nothing in `select_split`, `bench`, `chartmetrics`, `splitmetrics` or `spec/` changed.
- Mine:
  - `src/m2m/sustain.py` (`bass_events`, `bass_attacks`, `pitch_midi`) and the calibration
    file;
  - `scripts/track_e/calibrate_bass808.py`;
  - `scripts/track_e/bass808_bench.py`: `bench.run_bench`, then split_bench's scoring. On
    the 808 set each non-layered 808 also becomes a bass note in the truth, with its pitch
    and derived end;
  - `profiles/split_bass808.yaml`;
  - tests: the notes at the stem's attack, the merge, a note running through a kick that
    starts no sound, and the lattice's other layer unchanged with `bass_events` on.

### Reproducing (bass events)

```sh
python scripts/track_e/calibrate_bass808.py --work shared/cache/track_e/work_split808
# For P in default split split_bass808 (work directories: hard-linked copies of the split
# track's, with Basic Pitch cached):
python scripts/track_e/bass808_bench.py --profile P --dataset shared/datasets/tier_a_808 \
  --variants flac --work shared/cache/track_e/work_split808 --variant P
#   ... --variant P+oracle_tempo --oracle tempo (808 set, true tempo)
python scripts/track_e/bass808_bench.py --profile P --dataset shared/datasets/tier_a_struct \
  --variants flac --work shared/cache/track_e/work_split_a --variant P
python scripts/track_e/bass808_bench.py --profile P --dataset shared/datasets/tier_a \
  --work shared/cache/track_e/work_split_a --variant P
python scripts/track_e/bass808_bench.py --profile P --dataset shared/datasets/tier_b_slakh_split \
  --variants flac --work shared/cache/track_e/work_split --variant P
python scripts/split_bench.py pivot A.split.json B.split.json --names split,split_bass808 [--holds --tier T]
python scripts/split_bench.py gate A.split.json B.split.json --dataset shared/datasets/tier_a
# user song 1, under the heavy lock:
flock "$M2M_SHARED/cache/heavy.lock" m2m run shared/datasets/user_songs/<user song 1> --bpm 150 \
  --profile P --work shared/cache/track_e/work_split_user_song_1 \
  --out shared/cache/track_e/b808_user_song_1_P_bpm150
```

The result files are at d9b7112, under `shared/results/E/`; each `*.json` has a
`*.split.json` beside it:
- `default/`: 20261210T010611Z (the 808 set), T010706Z (struct), T010817Z (tier_a);
- `split/`: T010840Z, T010947Z, T011109Z, T011712Z (Slakh);
- `split_bass808/`: T011125Z, T011235Z, T011402Z, T012009Z;
- `split+oracle_tempo/`: T011441Z;
- `split_bass808+oracle_tempo/`: T011730Z.

User song 1's charts are in `shared/cache/track_e/b808_user_song_1_{default,split,split_bass808}_bpm150/`.

## Kick lengths that continue through kicks inside them (`m2m.sustain` 0.3.0)

Request (coordinator, with the human's decisions of 2026-12-10):
- "fading 808s are fine": the 20 dB ring-out convention stands.
- "it should continue": a long note continues through a kick the player hears inside it,
  where the 808 or bass sound goes on (no new bass sound starts).

So:
- make a kick's length end where the bass sound ends (`next_hit_needs_onset` on by default);
- make "the stem starts a sound" robust to the kick's bleed into the separated bass stem;
- say how the truth counts same-pitch notes with no gap and no onset, agreed with track C;
- measure on tier_a, tier_a_struct, the 808 set, E-GMD, tier_b_slakh_split (bass holds) and
  user song 1 at 150 BPM.

### What the bleed does

At each of the lattice's kicks, the truth says whether a bass sound starts there (a true
onset within 30 ms), or one goes on through it (started more than 30 ms before, ends more
than 100 ms after), on the separated bass stem the lattice measures.

0.2.0's "the stem starts a sound" was any band-flux onset within 40 ms. A kick's bleed into
the separated stem is such an onset, so:
- a kick inside a held note got a length of its own;
- with `next_hit_needs_onset`, it still ended the note before it;
- through the `retrigger` rule (any onset that raises the level 2 dB), even a kick that was
  not the next hit could cut the note.

At the lattice's kicks on the separated bs_roformer_sw bass stems, 0.2.0 → 0.3.0:

| set | kicks | inside a sound, counted as a start | where a sound starts, missed | at a tie, counted as a start |
|---|---|---|---|---|
| tier_a | 258 | 0 → 0 of 10 | 1 → 4 of 225 | – |
| tier_a_struct | 850 | 16 → 8 of 54 | 119 → 121 of 656 | 14 → 0 of 24 |
| tier_a_808 | 239 | 5 → 2 of 7 | 0 → 0 of 232 | – |
| tier_b_egmd_mix | 1539 | 74 → 8 of 387 | 187 → 187 of 726 | – |
| tier_b_slakh_split | 1631 | 32 → 1 of 328 | 87 → 95 of 1089 | 19 → 18 of 20 |

A tie is a note that starts where a note of the same pitch ends (below). Slakh's sampler
re-attacks them, so there a tie is a start.

("Missed" includes starts the flux never marks. On struct, the separated bass stem is silent
at those kicks. On E-GMD, they are the octave notes whose onset the flux misses (part A
follow-up); their shape change still ends the note before.)

### The start test

The features at the kicks that the flux marks, where something already sounds:

| | shape change within 120 ms | peak over 0–60 ms against 60–10 ms before | level 60–110 ms after against before |
|---|---|---|---|
| a sound goes on (bleed) | p95 0.05 (Slakh), 0.19 (E-GMD), 0.20 (struct) | p95 1.2 dB (Slakh, E-GMD), 11 dB (struct, whose synthetic kick leaks most) | median −3.5 to −0.4 dB |
| a sound starts | p5 0.12 (Slakh) to 0.37 (E-GMD); 808 set 0.25 | median +2.4 (E-GMD) to +6.8 dB (Slakh); 808 set +3.1 | median 0 (struct) to +4.0 dB (Slakh) |
| struct's ties | 0.05 to 0.09 | −0.4 to +2.7 dB | 0 dB |

An onset starts a sound only if one of these holds:
- the stem was quiet before it (30 dB under its loud level);
- the peak over the 60 ms from it rises 3 dB over the level 60 to 10 ms before;
- the level 60 to 110 ms after, once a kick's bleed has faded, is 3 dB up;
- the band's shape change reaches 0.1 within 120 ms.

The last test is the one that keeps the 808 set's starts. An 808 retriggered at the same
pitch before it has decayed rises only 1 to 3 dB, but its pitch sweep changes the band's
shape (0.25 or more).

The same test serves three rules:
- whether a hit gets a length (test 1);
- whether a next hit ends one (`next_hit_needs_onset`, now on);
- whether an onset cuts it as a retrigger.

With the test on, an onset within 40 ms of a listed hit belongs to that hit, and the hit's
own test decides. A retrigger is a new sound no hit was found for.

Chosen by a grid over the four thresholds (start-change 0.1 to 0.25, rise 2 to 4 dB, after
3 dB or off). 0.1 / 3 / 3 gives the fewest false starts for the fewest new misses.
`start_change: null` restores 0.2.0's rule. The thresholds were set on the same kicks they
are scored on here. The benches below are the end-to-end check.

### Ties: how the truth counts a continuous tone (agreed with track C)

Same-pitch notes with no gap and no onset are one sound to the ear, so by the human's rule
they are one long note. Agreed with track C on 2026-12-10. C implements it in
`m2m.chartmetrics.merge_ties` (4238e78, on C's branch); `scripts/track_e/long_notes.py` has
the same rule (`merge_ties`, identical on all 74 truth files of the five sets):
- a truth note that starts within 2 ms (either side) of the end of a note with the same stem,
  class and pitch continues it, and a chain of ties is one sound, merged before the
  (stem, class, onset) chord dedup;
- bass stem only, and only where the truth's renderer does not re-attack a tie: sources
  `truth.synth` and `truth.egmd`. Slakh's sampler re-attacks (above), so `truth.slakh*`
  keeps its notes apart;
- the 808 set is unchanged: its 808s are derived from the starts (a drum kick that starts no
  bass sound never ends one; C writes this rule out).

Ties in the truth: struct 24 of 1360 bass notes (all trap's), E-GMD 0 bass notes, Slakh 285
of 2606 (kept apart). Pads and other stems have more (struct pad 202, Slakh guitar 825); the
rule leaves them alone for now.

**Trap's "2-beat 808s".** Trap's chorus bass is a 1.5-beat note at beat 0 and a 2-beat note
at 1.5, same pitch, no gap, with kicks at 0, 1.5 and 2.5. All 24 of trap's 2-beat notes are
the second half of such a tie. Under the agreed rule they are 24 sounds of 3.5 beats that
start on the bar's first kick, so there is no 2-beat 808 to measure: the request's "should
measure 2 beats" becomes "should measure 3.5 beats from the bar's first kick, and the kicks
at 1.5 and 2.5 get no length". C reports the same to the coordinator.

### Results

Benches at 877f0fc, the same code with three sets of settings (scratch profiles that differ
from the shipped one only in `sustain`):
- **0.2.0**: `next_hit_needs_onset: false, start_change: null` (0.2.0's rules);
- **needs only**: `start_change: null` (the next-hit rule without the start test);
- **0.3.0**: the shipped profile.

`default` was then holds_kick808_replace_easy1p5; since 8a660c2 `default` writes split charts
and its whole-song charts are byte for byte that profile's, so `default` here is the new
default's whole-song charts and `split` its split charts. The rebase onto main touched no file
these benches run. Rescored with C's chartmetrics at 4238e78 (ties merged, easy minimum 1.5
beats); rescoring with main's chartmetrics reproduces the benches' own hold metrics for all
20 runs (to their 6 decimals).

**End accuracy** (`long_notes.py`, ties merged; mir: end within max(50 ms, 20 %)):

| set | charts | bass sounds: ends within mir | long kicks: precision | long bass sounds: recall, ends within mir |
|---|---|---|---|---|
| tier_a | default | 0.938 / 0.985 / 0.984 | – (none) | – (none) |
| tier_a_struct | default | 0.675 / 0.692 / 0.802 | 0.873 / 0.873 / 1.000 | 1.000, 0.536 / 0.607 / 0.893 (56) |
| tier_a_struct | split | 0.534 → 0.589 | 0.336 → 0.379 | 1.000, 0.554 → 0.893 |
| tier_a_808 | default | 0.973 / 0.982 / 0.991 | 0.992 / 0.992 / 1.000 | 0.842, 0.973 / 0.987 / 1.000 (177) |
| tier_b_egmd_mix | default | 0.927 / 0.973 / 0.980 | – (none) | – (none) |
| tier_b_slakh_split | split | 0.639 → 0.686 | 0.328 → 0.440 | 0.998, 0.694 → 0.879 (423) |

(0.2.0 / needs only / 0.3.0; split charts 0.2.0 → 0.3.0. Recall of bass sounds by any
estimate is unchanged within 0.01. On tier_a and E-GMD no kick length reaches a beat.)

**Holds** (C's metrics, ties merged; precision and recall at 5/10/20/50 ms; 0.2.0 → 0.3.0;
the full table, every tier and the needs-only rows: `k030_rescore/ctable.md`):

| set | chart | holds per song | hold precision | hold recall (50 ms) | coverage |
|---|---|---|---|---|---|
| tier_a_struct | easy | 8.0 → 5.5 | 0.50 → 0.79 (all four) | 0.03 → 0.03 | 0.03 → 0.01 |
| tier_a_struct | bass.easy | 7.0 → 7.2 | 0.61 → 0.93 (all four) | 0.03 → 0.06 | 0.03 → 0.05 |
| tier_a_struct | bass.normal | 10.8 → 10.8 | 0.58 → 0.81 (all four) | 0.04 → 0.08 | 0.04 → 0.06 |
| tier_a_struct | bass.hard | 36.0 → 36.8 | 0.67/0.75/0.76/0.76 → 0.74/0.82/0.83/0.83 | 0.06 → 0.08 | 0.08 → 0.09 |
| tier_b_slakh_split | drums.easy | 2.3 → 2.7 | 0.43/0.61/0.80/0.82 → 0.42/0.62/0.94/0.96 | 0.02 → 0.02 | 0.04 → 0.05 |
| tier_b_slakh_split | drums.normal | 1.1 → 0.8 | 0.25/0.30/0.55/0.60 → 0.40/0.47/0.87/0.93 | 0.01 → 0.01 | 0.02 → 0.02 |
| tier_b_slakh_split | drums.hard | 8.4 → 6.3 | 0.18/0.31/0.64/0.72 → 0.24/0.41/0.85/0.95 | 0.02 → 0.02 | 0.05 → 0.04 |
| tier_b_slakh_split | drums.expert | 6.9 → 5.1 | 0.18/0.30/0.61/0.70 → 0.23/0.39/0.81/0.94 | 0.02 → 0.02 | 0.04 → 0.03 |
| tier_b_slakh_split | bass.expert | 17.2 → 17.3 | 0.44/0.67/0.79/0.83 → 0.44/0.68/0.79/0.84 | 0.07 → 0.07 | 0.14 → 0.14 |

- **E-GMD stays free of wrong holds**: 0 holds in every tier, before and after; no kick length
  reaches a beat.
- The 808 set's and tier_a's holds are unchanged in every chart (808 set: precision 1.00).
- Slakh's bass holds are unchanged (Basic Pitch's notes dominate them). Its drum holds (kicks
  holding their 808) lose the kicks inside a sounding bass note that the bleed gave a length
  of their own (32 of 328 such kicks before, 1 after): precision at 50 ms rises from 0.60–0.82
  to 0.93–0.96 per tier.
- **Struct's easy tier loses holds.** In trap the bar's first kick now carries the 3.6-beat
  tied sound. In easy (heuristic_v1 `replace`) that hold must outscore the kicks at 1.5 and
  2.5 it would displace, and it loses: 18 chorus holds became taps. 0.2.0 gave a 1.5-beat
  hold there, which ends early against the tied truth (hence the precision). Holding the
  808 through the kicks inside it is the selection side, track C's (hold_absorb and the
  other inner-tap options of 4238e78); C has these numbers.

**Trap, per sound** (tier_a_struct, ties merged; truth beats → the kick length at its start,
in beats, with the 20 dB ring-out):

| truth sound | 0.2.0 | 0.3.0 |
|---|---|---|
| 1.5 beats (32, verse) | 30 at 1.60–1.62, 2 at 0.94 | 32 at 1.60–1.62 |
| 3.5 beats (24, chorus ties) | 24 at 1.50 | 18 at 3.59–3.61, 6 at 1.51–1.52 |

The 6 short ones end by the `change` rule, not at a kick: the band's shape change at the join
is 0.16 to 0.17, just over the 0.15 cut, with no onset and the level 2 dB under loud. The
start test calls all 24 joins continuous; the change cut, which looks at every frame of the
sound, does not. See "What is left".

**User song 1 at 150 BPM** (`shared/cache/track_e/k030_user_song_1_{default,split}_bpm150`): no hold
changes. Against `shared/cache/phase3/user_song_1_default_bpm150` (0.2.0) the whole-song charts
and events are byte for byte the same; the split charts are the same under 0.2.0's rules and
0.3.0 (easy to expert: 142/37/45/44 whole-song holds; bass 38/71/133/186; drums
142/99/63/44). Recomputed from the cached bass stem, the 239 kick lengths and their end
rules are identical (202 next_hit, 23 drop, 13 change, 1 retrigger). Every one of the 202
kicks that ends a length passes the start test by the shape change (0.24 or more, median
0.31; the level rises only 1 dB, median, as the 808 before it is still loud): 81 change the
pitch, 121 keep it (MIDI 27), so those are 808s re-struck at the same pitch, or a kick's
bleed above anything measured on Tier A or B (bleed's shape change p95 at most 0.20). To
judge by ear: `m2m audition shared/cache/track_e/k030_user_song_1_split_bpm150/chart.json --tier
bass.easy --mode split` around 0:29.2–0:29.8, 1:18.9–1:19.6 or 1:38.2–1:38.8 (a hold that
ends on a kick at the same pitch).

### Ends past the audio (track G)

Track G's exporter found 103 events whose `end_beat` lies past the end of the audio, up to
163 ms (4 on the 808 set, 99 on Slakh, in split charts). The same 103 are in this section's
charts:
- 91 Basic Pitch notes (`events.bp_attack`) whose length runs past the audio;
- 12 ends inside the audio whose nearest grid position (the lattice snaps an end to a grid of
  at least four per beat) lies past it; the 808 set's 4 are kick and bass-808 lengths that
  stop at the last sample (`audio_end`) and round up.

The lattice now cuts a length at the audio's last sample, and an `end_beat` whose nearest
grid position lies past it takes the position below, or the end's exact beat if that is not
after the start (`lattice.py`, docstring step 5; 1148ec5). Ends inside the audio keep their
grid position, and a `Snapper` built without the audio's length (the truth builders) works
as before. Test: `test_no_length_or_end_beat_past_the_audio` (fails on the old lattice).

Rerun with `split` at 1148ec5 on the 808 set and Slakh (the only sets with such ends; struct,
tier_a, E-GMD and user song 1 have none): no length and no `end_beat` past the last sample
(103 → 0). Against the 877f0fc runs, only hold keys move:
- the 808 set: hold time, spill and coverage only (spill falls, e.g. bass.normal
  0.022 → 0.009); every hold precision and recall is unchanged;
- Slakh: bass hold precision rises slightly (expert 0.839 → 0.841 at 50 ms; 2 holds fewer);
  piano and guitar lose about one matched hold per tier (piano easy precision at 50 ms
  0.549 → 0.537). The Slakh truth itself runs past its excerpts: 183 notes (81 other, 58
  piano, 26 guitar, 18 bass) end after the audio, by up to 7.2 s. A hold that matched such a
  note only because both ran past the audio now ends 100 ms or more before it. The truth
  builder (`tier_b_slakh_split`) or the scorer could end truth notes at the audio as well;
  neither is mine.
- (The pooled keys without a tier, such as `density_err` and `downbeat_coverage`, also differ
  from the 877f0fc files: main now pools them over the whole-song charts only, fab01d6.)

### What is left

- **The change cut at a tie.** 6 of trap's 24 tied sounds are cut at the join by a shape
  change of 0.16 to 0.17, just over the 0.15 cut. A new pitch changes the band's shape for
  good; a continuing tone under a kick changes it for a moment. Testing the shape 60–110 ms
  after against 60–10 ms before (as the start test does for the level) would tell them
  apart. It needs measuring against the E-GMD octave notes the change cut catches today
  (change median 0.44), so it is not in 0.3.0.
- **Holds through kicks in the selection.** Track C's side (above): with 0.3.0 the easy tier
  needs to keep the 808's hold and drop the kicks inside it. C's `hold_absorb` (0ecb0c4, on
  C's branch) does that in a single-lane replace tier: a kick inside its own 808's hold
  costs nothing in the score test. C reports, from lengths taken from the truth (ties
  merged): struct easy holds per song 4.3 → 8.3, precision 1.00, recall 0.03 → 0.09. C
  reruns on main once this merges.
- **User song 1's same-pitch ends** (121 of 202): re-struck 808s or bleed. An ear can tell; the
  times are above.
- **The thresholds were set on the kicks they are scored on.** The benches are the
  end-to-end check; no held-out set has kicks inside held bass notes yet.
- Unchanged by 0.3.0: struct's starts where the separated bass stem is silent (119, a
  separation matter) and E-GMD's octave notes the flux misses (187; their shape change still
  ends the note before).
- Ties are merged on the bass stem only. Pads and Slakh's guitars have many (above); the
  convention can extend to them when a scorer needs it.

### Changes outside the events stage (0.3.0)

- `src/m2m/lattice.py`: no length or `end_beat` past the audio's last sample (`Snapper` takes
  the audio's length, `end_beat`, `_event`; docstring step 5). The coordinator asked for it,
  after track G's report.
- Nothing in `chartmetrics`, `splitmetrics`, `split_bench`, the selectors, `bench` or `spec/`
  changed. C's tie rule is C's (4238e78); the rescoring loads that file from the results
  directory, not from the tree.
- Mine:
  - `src/m2m/sustain.py` 0.3.0 (the start test, `next_hit_needs_onset` on) and
    `lattice.bass808` 0.4.0 (recalibrated, biases unchanged);
  - `scripts/track_e/long_notes.py`: `merge_ties`, `--no-ties`;
  - `scripts/track_e/bass808_bench.py`: `--profile` may be a file path;
  - tests: a kick inside a held note does not end it, same-pitch notes with no gap are one
    sound, a bass event runs through a kick that starts no sound, no length or end past the
    audio.

### Reproducing (0.3.0)

```sh
# Scratch profiles (shared/results/E/k030_rescore/profiles/): default or split plus, under
# sustain, next_hit_needs_onset: false and start_change: null (0.2.0's rules), or
# start_change: null (needs only). Each restates the lattice block (extends merges shallowly).
# Per profile P, variant V and set D (work W: work_split808 for tier_a_808, work_split_a for
# tier_a and tier_a_struct, work for tier_b_egmd_mix, work_split for tier_b_slakh_split, all
# hard-linked copies under shared/cache/track_e/; --variants flac except on tier_a):
python scripts/track_e/bass808_bench.py --profile P --dataset shared/datasets/D \
  --variants flac --work W --variant V
python scripts/track_e/long_notes.py --dataset shared/datasets/D --variants flac --work W \
  --profile V --out shared/results/E/long_notes/V__D__SHA_ties.json   # --no-ties: apart
# C's hold metrics with ties merged, on the kept charts (k030_rescore/charts/V/D/):
python shared/results/E/k030_rescore/rescore.py V D [--split] [--plain]
# user song 1, under the heavy lock:
flock "$M2M_SHARED/cache/heavy.lock" m2m run shared/datasets/user_songs/<user song 1> --bpm 150 \
  --profile P --work shared/cache/track_e/work_split_user_song_1 \
  --out shared/cache/track_e/k030_user_song_1_V_bpm150
```

Result files, under `shared/results/E/` (each `*.json` with a `*.split.json` beside it):
- at 877f0fc (0.3.0's code; rebased since, unchanged): `default/` 20261210T063618Z (the 808
  set), T063740Z (struct), T063936Z (tier_a), T070432Z (E-GMD); `default_s020/` T063959Z,
  T064133Z, T064328Z, T070846Z; `default_needs/` T064348Z, T064523Z, T064758Z, T071240Z;
  `split/` T064957Z, T065416Z, T065633Z, T071900Z (Slakh); `split_s020/` T065655Z, T065824Z,
  T070104Z, T072833Z;
- `long_notes/V__D__877f0fc_{ties,noties}.json` (`noties` reproduces the chain's
  `V__D__877f0fc.json`);
- `k030_rescore/`: the rescored hold metrics (`whole_V_D.json`, `split_V_D.split.json`;
  `_plain` with main's chartmetrics), `ctable.md`, `long_notes_table.md`, the kept charts and
  the scripts as run;
- the end clamp at 1148ec5: `split/` 20261210T075340Z (the 808 set), T075905Z (Slakh).

User song 1's charts: `shared/cache/track_e/k030_user_song_1_{default,default_s020,split,split_s020}_bpm150/`.

## Version 2: drums that ring, kick lengths only from an 808, ends at a loose tolerance (`m2m.sustain` 0.4.0, `m2m.ring` 0.2.1)

Request (coordinator, from the human's answers in `docs/DECISIONS.md`, "Version 2: the
human's game design", main 6f2cf9f):
- user song 1's same-pitch 808s with kicks are "three separate hits": 0.3.0's start test stands;
- on RWC_P037 the drums chart held the kick at 7.51 s for 2.26 s because the bass guitar
  sustains, while the crash was a tap: "the crash should be a long note, with separate lanes
  where the kicks etc are mapped";
- "the release of a long note is judged loosely, at about 100 ms or a fraction of a beat".

Three tasks: lengths for drums that ring (crash, ride, open hi-hat); kick lengths only from an
808-type bass; end accuracy at 5/10/20/50/100 ms with a proposed BENCHMARK.md change.

### Kick lengths only from an 808 (`m2m.sustain` 0.4.0, 6fe360c)

A kick takes a length from the bass stem only when kick and bass are one sound. Step 4 of
`m2m.sustain` (the one-sound test, `one_sound: true` by default) keeps a kick's 0.3.0 length
if either holds:
- **drum**: the kick's own stem (drums) holds at least `one_sound_db` (20 dB) less power
  than the bass stem in 20–250 Hz over the first 80 ms after the hit. The separator put the
  kick's low end in the bass stem: kick and bass are one sound, an 808. A missing drum stem
  passes.
- **sub**: the bass sound's body (40 ms after the hit to 340 ms or its end; 15–100 ms for a
  short sound) is a sub: at least 95 % of its 20–4000 Hz energy lies under 120 Hz, and
  harmonics 2 to 8 sum at least 25 dB under the fundamental (the strongest peak in 25–300
  Hz, or its sub-octave if within 10 dB). This catches an 808 layered with a separate kick
  sample (the 808 set's `layered_130`), where the kick stays in the drum stem.

A bass guitar fails both: the kick stays in the drum stem, and the note has harmonics.
`lattice.bass808`'s bass notes (`bass_events`) are made from the kicks that keep a length.
So a kick that fails also gives no 808 note, and the bass guitar's notes come from the split's
bass part alone. `lattice.bass808` went to 0.5.0 with the code change: I recalibrated it,
and the biases are unchanged.

Bench (`scripts/track_e/kick808_bench.py`, result
`shared/results/E/kick808/20261210T204856Z_96d49b9.json`). It recomputes 0.3.0's kick
lengths on each song's separated stems and applies the test. Kicks are the lattice's
(detected). "On true kicks" means a true kick lies within 50 ms.

| Group | Songs | Kick lengths kept / 0.3.0's | Kept on true kicks | Passed by |
|---|---|---|---|---|
| 808 set (`tier_a_808`) | 5 | 227 / 227 | | drum 181, sub 46 (`layered_130`) |
| user song 1 (the human's, 150 BPM) | 1 | 239 / 239 | (no truth) | |
| Slakh electric bass (test split and BabySlakh) | 51 | 42 / 2665 (1.6 %) | 1 / 2526 | |
| RWC-P live bass guitar | 14 | 12 / 746 | 0 / 682 | |
| RWC-P sequenced electric bass | 7 | 7 / 351 | 0 / 283 | |
| RWC-P synth bass (programs 38 and up) | 7 | 7 / 410 | 0 / 305 | |
| `tier_a_struct` synth bass | 6 | 0 / 259 | | |
| RWC_P037 (the human's example) | 1 | 0 / 86 | | |

- Every kept length off the 808 sets sits on a false kick (an ADTOF kick on a bass note, no
  true kick within 50 ms) except one Slakh kick: the test runs per kick, and no song-level
  gate is needed. Slakh's 52 songs have no synth-bass programs (38 or 39), so synth basses
  are reported from RWC-P and Tier A only.
- Synth basses fail like bass guitars: struct's saw bass has harmonics, and RWC-P's synth
  basses pass neither test at a true kick (I did not break down which part fails). Whether a synth bass under a kick should hold is
  the human's call; today it does not.
- RWC_P037: the kick at 7.508 s no longer holds 2.26 s. With `lattice.ring` its crash gets
  1.03 s, ended by its fade (the separated drum stem of `split/work_rwc_p`,
  the lattice's own cymbal hit at 7.509 s; no truth: RWC-P has no stems) (below).

### Lengths for drums that ring (`m2m.ring` 0.2.1)

With `lattice.ring` set (profile `long_ring`; off in the default profile until the human has
heard it), each drum hit of a listed class gets the length of its ring-out on the separated
drum stem. Its time is untouched (invariant 2). The rule (`src/m2m/ring.py`, docstring):
- **Band level.** STFT (n_fft 512, hop 2.5 ms) power summed over the class's band (cymbal
  4–16 kHz, hi-hat 6–16 kHz), averaged over 5 ms, in dB. The peak is the maximum over the
  40 ms after the hit. A peak more than 30 dB under the band's loud level (95th percentile)
  gets no length: bleed or a ghost note.
- **The end** is the first of:
  - `fade`: the level stays (30 ms) 20 dB under the peak (the human's fade rule);
  - `choke`: from 100 ms after the peak, the level falls 12 dB within 40 ms;
  - `next_hit`: the next hit of the same class;
  - the audio's end.

  For the hi-hat, which sits under the cymbal's ring:
  - its fade threshold is at least 3 dB over the level before the hit;
  - a cymbal hit more than 30 ms after it ends its ring;
  - a hi-hat struck within 30 ms of a cymbal hit gets no length.
- **Bias.** With `end_bias: true`, fade and choke ends move by the class's calibrated end
  bias. It is off by default because the bias is unstable (below). Next-hit ends are hit
  times.
- **Minimum.** Lengths under the class's minimum are dropped: 150 ms, and 300 ms for the
  hi-hat (below).
- **The hi-hat is opt-in** (`classes: [cymbal, hihat]`). The default class is the cymbal,
  meaning crash and ride.

**The classes are not pieces.** The drum detector (ADTOF) names a `cymbal`, not a crash or a
ride, and a `hihat`, not an open or a closed one. Two limits follow, both measured below:
- a crash played over a ride pattern ends at the next ride tap;
- a closed hi-hat that rings as long as an open one gets a length.

**Truth with known ends.**
- `tier_a_ring`: new, `m2m.synth_ring` 0.1.0, `python -m m2m.synth_ring`, deterministic,
  `shared/datasets/tier_a_ring`. Three 16-bar songs (rock_120, pop_96, fast_160) with
  synthesized crash, ride, and open and closed hi-hats over Tier A's kick, snare and bass.
  Each ringing hit's true end is exact by construction:
  - its envelope's 20 dB point;
  - a choke (τ 6 ms);
  - a pedal closing the open hi-hat at the next hi-hat hit;
  - or the next hit of the same piece.

  `case.json` lists them: rock_120 has 60 rings (7 fade, 6 choke, 47 next hit), pop_96 has
  15 (5, 10, 0), and fast_160 has 36 (7, 6, 23).
- E-GMD (`tier_b_egmd_mix`, 32 items) and the Slakh test split
  (`tier_b_slakh_test_split`, 32 songs at 44.1 kHz). Each ring-out is measured by the same
  rules on the true drum stem (clean audio), with no bias, at the true hits. The true
  pieces come from the MIDI, so the next-hit rule ends a crash at the next crash, not at a
  ride tap:
  - E-GMD's TD-17 notes and Slakh's General MIDI notes name crash 1, crash 2, splash,
    china, ride and hi-hat;
  - the notes are paired to the truth events by one offset per file, within 3 ms;
  - hi-hat pedal notes end an open hi-hat;
  - only open hi-hat notes (46, and E-GMD's 26) ring.

  BabySlakh is band-limited at 8 kHz: its cymbal band is mostly empty, so it is not used.

**Variants** (`scripts/track_e/ring_bench.py`):
- `clean_class`: the true hits on the true stem with classes only. It isolates the cost of
  classes instead of pieces; on `tier_a_ring` it is also the rules' own error.
- `sep_class`: the same on the separated stem (BS-RoFormer SW), adding the separation's
  cost.
- `detected`: the lattice's own cymbal and hi-hat events on the separated stem, adding the
  detector's times, classes, misses and false hits. This is the full pipeline.

Estimates pair with truth hits one to one per class within 50 ms. Recall counts ringing
truth hits whose estimate has a length; precision counts estimated lengths on ringing truth
hits; the end tolerances are over the pairs. A truth ring counts if it reaches the class's
minimum (150 ms, hi-hat 300 ms). Both classes are scored, the hi-hat as when opted in.

**Calibration** (`scripts/track_e/calibrate_ring.py`, `src/m2m/calibration/lattice.ring.json`,
at 0.2.1). Hits are scored where truth and estimate both end by a fade or a choke, with the
true hits and classes, on tier_a_ring's separated drum stem (`track_e/work_ring`):

| Class | Bias | Ends | MAD | Case medians | Stable | True stem |
|---|---|---|---|---|---|---|
| cymbal | +35.1 ms | 15 | 76.4 ms | rock_120 −52.8, fast_160 +27.0, pop_96 +111.5 ms | no (spread 164 ms) | +111.5 ms (15) |
| hi-hat | 0 (none measured) | 0 | | | no | |

- The bias is unstable, and the true stem's is larger: it is the set's busy band (hits
  struck with the crash raise its peak by about 1 dB, and a loud snare tail delays the
  fade), not the rule or the separator.
- On E-GMD and Slakh the rule matches its own clean-stem truth at a median of 0 ms. Removing
  +35 ms there would move every fade and choke end by 35 ms. Tried with ±50 ms on E-GMD's
  true stem: fade ends within 20 ms fall from 0.98 to 0.00, and choke ends from 0.70 to
  0.08.
- So the bias is recorded and listed (`m2m backends`: "not removed:
  lattice.ring.end_bias") but not removed. `lattice.ring.end_bias: true` removes it.
- `m2m backends --check` passes.

**Results** (`shared/results/E/ring/<set>__ba914ab.json`; raw ends, as the lattice gives
them):

| Set | Variant | Class | True rings | Lengths | Recall | Precision | 5 / 10 / 20 / 50 / 100 ms | Signed median |
|---|---|---|---|---|---|---|---|---|
| tier_a_ring | `clean_class` | cymbal | 87 | 87 | 1.00 | 1.00 | 0.72 / 0.72 / 0.72 / 0.79 / 0.80 | +0.0 ms |
| tier_a_ring | `clean_class` | hihat | 10 | 8 | 0.80 | 1.00 | 1.00 / 1.00 / 1.00 / 1.00 / 1.00 | -5.0 ms |
| tier_a_ring | `sep_class` | cymbal | 87 | 43 | 0.49 | 1.00 | 0.37 / 0.37 / 0.42 / 0.53 / 0.60 | +0.0 ms |
| tier_a_ring | `sep_class` | hihat | 10 | 8 | 0.80 | 1.00 | 1.00 / 1.00 / 1.00 / 1.00 / 1.00 | -5.0 ms |
| tier_a_ring | `detected` | cymbal | 87 | 23 | 0.25 | 0.96 | 0.05 / 0.09 / 0.18 / 0.32 / 0.45 | +16.1 ms |
| tier_a_ring | `detected` | hihat | 10 | 8 | 0.80 | 1.00 | 1.00 / 1.00 / 1.00 / 1.00 / 1.00 | -3.1 ms |
| E-GMD | `clean_class` | cymbal | 1069 | 1063 | 0.99 | 1.00 | 0.96 / 0.96 / 0.97 / 0.97 / 0.97 | +0.0 ms |
| E-GMD | `clean_class` | hihat | 19 | 64 | 1.00 | 0.30 | 0.26 / 0.26 / 0.26 / 0.47 / 0.47 | +106.0 ms |
| E-GMD | `sep_class` | cymbal | 1069 | 1051 | 0.98 | 1.00 | 0.94 / 0.94 / 0.95 / 0.97 / 0.97 | +0.0 ms |
| E-GMD | `sep_class` | hihat | 19 | 64 | 1.00 | 0.30 | 0.26 / 0.26 / 0.26 / 0.47 / 0.47 | +106.0 ms |
| E-GMD | `detected` | cymbal | 1069 | 932 | 0.79 | 0.91 | 0.71 / 0.76 / 0.83 / 0.91 / 0.93 | -0.7 ms |
| E-GMD | `detected` | hihat | 19 | 46 | 0.37 | 0.15 | 0.00 / 0.00 / 0.14 / 0.86 / 0.86 | +31.2 ms |
| Slakh test | `clean_class` | cymbal | 847 | 842 | 0.99 | 1.00 | 0.93 / 0.93 / 0.93 / 0.93 / 0.93 | +0.0 ms |
| Slakh test | `clean_class` | hihat | 38 | 86 | 1.00 | 0.44 | 1.00 / 1.00 / 1.00 / 1.00 / 1.00 | +0.0 ms |
| Slakh test | `sep_class` | cymbal | 847 | 703 | 0.83 | 1.00 | 0.74 / 0.76 / 0.78 / 0.82 / 0.85 | +0.0 ms |
| Slakh test | `sep_class` | hihat | 38 | 74 | 0.79 | 0.41 | 0.70 / 0.73 / 0.80 / 0.90 / 0.90 | +0.0 ms |
| Slakh test | `detected` | cymbal | 847 | 1320 | 0.39 | 0.25 | 0.27 / 0.32 / 0.46 / 0.52 / 0.58 | -9.1 ms |
| Slakh test | `detected` | hihat | 38 | 39 | 0.08 | 0.08 | 0.33 / 0.67 / 0.67 / 0.67 / 0.67 | -10.0 ms |

By true end rule and piece (sep_class, cymbal and hi-hat together):
| Set | Rule or piece | True rings | Recall | 5 / 10 / 20 / 50 / 100 ms | Signed median |
|---|---|---|---|---|---|
| tier_a_ring | choke | 14 | 1.00 | 0.57 / 0.57 / 0.57 / 0.64 / 0.64 | -5.0 ms |
| tier_a_ring | fade | 19 | 0.79 | 0.00 / 0.00 / 0.13 / 0.33 / 0.40 | +13.3 ms |
| tier_a_ring | next_hit | 64 | 0.34 | 0.73 / 0.73 / 0.73 / 0.77 / 0.86 | +0.0 ms |
| tier_a_ring | crash | 21 | 1.00 | 0.00 / 0.00 / 0.10 / 0.29 / 0.33 | +19.0 ms |
| tier_a_ring | open_hh | 10 | 0.80 | 1.00 / 1.00 / 1.00 / 1.00 / 1.00 | -5.0 ms |
| tier_a_ring | ride | 66 | 0.33 | 0.73 / 0.73 / 0.73 / 0.77 / 0.86 | +0.0 ms |
| E-GMD | audio_end | 1 | 1.00 | 0.00 / 0.00 / 0.00 / 0.00 / 0.00 | -6652.7 ms |
| E-GMD | choke | 74 | 0.93 | 0.62 / 0.64 / 0.68 / 0.78 / 0.78 | +0.0 ms |
| E-GMD | fade | 102 | 0.93 | 0.78 / 0.80 / 0.87 / 0.94 / 0.95 | +0.0 ms |
| E-GMD | next_hit | 911 | 0.99 | 0.97 / 0.97 / 0.97 / 0.97 / 0.98 | +0.0 ms |
| E-GMD | crash1 | 38 | 0.89 | 0.29 / 0.29 / 0.38 / 0.53 / 0.56 | -42.8 ms |
| E-GMD | crash2 | 16 | 1.00 | 0.38 / 0.44 / 0.44 / 0.62 / 0.62 | -32.3 ms |
| E-GMD | hihat | 19 | 1.00 | 0.26 / 0.26 / 0.26 / 0.47 / 0.47 | +106.0 ms |
| E-GMD | ride | 1015 | 0.99 | 0.97 / 0.97 / 0.98 / 0.99 / 0.99 | +0.0 ms |
| Slakh test | choke | 153 | 0.92 | 0.58 / 0.59 / 0.59 / 0.60 / 0.61 | +0.0 ms |
| Slakh test | fade | 282 | 0.67 | 0.47 / 0.55 / 0.62 / 0.74 / 0.81 | -2.5 ms |
| Slakh test | next_hit | 450 | 0.90 | 0.92 / 0.92 / 0.92 / 0.93 / 0.95 | +0.0 ms |
| Slakh test | crash1 | 80 | 0.94 | 0.35 / 0.37 / 0.40 / 0.43 / 0.49 | -72.3 ms |
| Slakh test | crash2 | 38 | 0.74 | 0.18 / 0.21 / 0.29 / 0.43 / 0.46 | -201.9 ms |
| Slakh test | hihat | 38 | 0.79 | 0.70 / 0.73 / 0.80 / 0.90 / 0.90 | +0.0 ms |
| Slakh test | ride | 706 | 0.82 | 0.82 / 0.84 / 0.85 / 0.88 / 0.91 | +0.0 ms |
| Slakh test | splash | 23 | 1.00 | 0.70 / 0.70 / 0.70 / 0.91 / 0.96 | +0.0 ms |

- **Cymbal ends on real stems are right where the hit is known.** E-GMD on the separated
  stem: recall 0.98, precision 1.00, 0.94/0.94/0.95/0.97/0.97 within 5/10/20/50/100 ms.
  Slakh: 0.83 and 1.00, 0.74 to 0.85.
- **Crash over ride.** Crash ends are the weak part: within 100 ms, 0.56 (E-GMD crash 1)
  and 0.49 (Slakh crash 1), against the ride's 0.99 and 0.91. Their signed medians (−43 and
  −72 ms) show the cause: a ride tap ends the crash early. With pieces, the same rules on
  the clean stem are the truth itself; the classes cost this.
- **tier_a_ring's separated stem loses ride taps.** BS-RoFormer puts part of the synthetic
  ride in `other` (fast_160: 6 of 24 ride taps 60 dB down in the drum stem). Ride recall
  there is 0.33; real rides keep 0.98 (E-GMD) and 0.82 (Slakh). Its fade ends are
  poor even on the true stem: 0.24 within 50 ms, 0.29 within 100 ms (choke 0.64, next hit
  1.00), for the calibration's reasons above.
- **The full pipeline (`detected`).** On E-GMD: cymbal recall 0.79, precision 0.91, ends
  0.71 to 0.93.
  - On Slakh, precision is 0.25: ADTOF on the mix puts 1,260 of its 2,550 cymbal hits at
    true hi-hat hits, and those take a crash's minimum.
  - On tier_a_ring, ADTOF finds 7 or 8 cymbal hits per song (recall 0.25).

  Both are the detector's.
- **The hi-hat (opt-in).**
  - Without a minimum, closed hi-hats give most lengths: on E-GMD 234 of 349 hi-hat lengths
    on the true stem, on Slakh 415 of 601 (precision 0.31).
  - The 300 ms minimum lifts the whole ring precision on the separated stem from 0.83 to
    0.96 (E-GMD) and from 0.68 to 0.94 (Slakh). The hi-hat's own stays at 0.30 and 0.41.
  - E-GMD's open hi-hat ends run late (+106 ms median), past the pedal that closes them.

  Hence opt-in.
- **RWC_P037**, the human's example: the crash at 7.509 s rings 1.03 s (fade).

### Ends at a loose tolerance

End error is the estimate minus the true end, over lengths whose start pairs one to one with
a true sound's within 50 ms. The fraction within 5/10/20/50/100 ms is given; 100 ms is the
human's play tolerance. Sources:
- `scripts/track_e/long_notes.py` (now `end_within_{5,10,20,50,100,200}ms`, by truth class
  and by estimate kind, with `lattice.bass808` notes apart);
- `shared/results/E/ends/kick_ends.py` for kicks against the 808 they are one sound with;
- the ring bench for cymbals.

Result files: `shared/results/E/ends/*__df41a8c.json`, and the ring files below. The charts
scored here are the `split` profile's charts in the work directories. Their lattice ran
`m2m.sustain` 0.3.0 (git 1148ec5 and de07f9c):
- on the 808 set, 0.4.0 keeps every kick length unchanged (227/227, above), so those kick
  and 808 ends are 0.4.0's;
- on Slakh, 0.4.0 drops 98.4 % of the kick lengths, so Slakh's kick row shows what 0.4.0
  removed.

| Lengths | Set | Pairs | 5 ms | 10 ms | 20 ms | 50 ms | 100 ms | Signed median |
|---|---|---|---|---|---|---|---|---|
| Kick (one sound with the 808) | 808 set | 225 of 227 | 0.960 | 0.978 | 0.982 | 0.982 | 0.987 | −1.3 ms |
| 808 note (`lattice.bass808`) | 808 set | 207 | 0.966 | 0.981 | 0.986 | 0.986 | 0.986 | −1.4 ms |
| Every 808 (truth side: kick or bass note) | 808 set | 232 of 263 | 0.931 | 0.948 | 0.957 | 0.961 | 0.966 | −1.3 ms |
| Bass note (split, Basic Pitch) | Slakh test split | 3099 | 0.053 | 0.105 | 0.191 | 0.460 | 0.726 | +47.6 ms |
| Bass note (split, Basic Pitch) | BabySlakh | 1703 | 0.097 | 0.173 | 0.289 | 0.544 | 0.763 | +35.2 ms |
| Bass note (`lattice.bass808` on an electric bass; 0.3.0, 0.4.0 drops these) | Slakh test split | 357 | 0.154 | 0.387 | 0.672 | 0.894 | 0.958 | +10.4 ms |
| Kick from a bass guitar (0.3.0; 0.4.0 drops these) | Slakh test split | 649 | 0.146 | 0.265 | 0.427 | 0.733 | 0.917 | +23.2 ms |
| Cymbal ring-out (`m2m.ring`, true hits) | E-GMD, separated stem | 1051 | 0.938 | 0.941 | 0.951 | 0.967 | 0.970 | 0.0 ms |
| Cymbal ring-out (`m2m.ring`, true hits) | Slakh test split, separated stem | 702 | 0.741 | 0.761 | 0.776 | 0.818 | 0.849 | 0.0 ms |
| Cymbal ring-out (full pipeline) | E-GMD | 845 | 0.710 | 0.757 | 0.834 | 0.908 | 0.930 | −0.7 ms |
| Cymbal ring-out (full pipeline) | Slakh test split | 327 | 0.272 | 0.315 | 0.465 | 0.523 | 0.578 | −9.1 ms |
| Cymbal ring-out (true hits, exact truth) | tier_a_ring, separated stem | 43 | 0.372 | 0.372 | 0.419 | 0.535 | 0.605 | 0.0 ms |

- 808 ends are sample-tight: the 808's own fade is the end.
- Cymbal ends on E-GMD and Slakh are measured against the same rule on the clean stem. They
  measure the separation and the detector, not the rule's own error. That error is
  tier_a_ring's, measured against exact ends and noisy: 0.54 within 50 ms.
- Bass-guitar notes end late (+36 to +48 ms median), and only half are within 50 ms. At the
  human's 100 ms, three in four pass. The split's bass notes are Basic Pitch's (not this
  stage's). 0.3.0's `lattice.bass808` notes on the same bass guitars ended better (0.96
  within 100 ms, a twelfth of the notes). 0.4.0 no longer makes them there.

**Proposed BENCHMARK.md change** (for the coordinator to apply on main; exact diff against
1aba759):

```diff
--- a/bench/BENCHMARK.md
+++ b/bench/BENCHMARK.md
@@ -111,6 +111,23 @@
 Report raw-detector times and refined times separately, so the refinement step can be
 judged apart from the detector.
 
+#### Ends
+
+For events with a length (`duration_samples`): kick and 808 lengths, bass and other notes,
+cymbal ring-outs. Truth with known ends only: synthesized sets (exact by construction) and
+true stems, where each end is measured on the clean audio by the stated rule (MIDI note-offs
+for pitched notes; the 20 dB fade point, a choke or the next hit of the same piece for drums
+that ring). Pair starts one-to-one per class within 50 ms, as above; score the ends of the
+pairs. The human judges a long note's release loosely, at about 100 ms or a fraction of a
+beat, so ends add a 100 ms tolerance: 100 ms is the play tolerance, 5 to 50 ms the
+engineering ones.
+
+| Key | Definition |
+|---|---|
+| `end_within_5ms`, `end_within_10ms`, `end_within_20ms`, `end_within_50ms`, `end_within_100ms` | Fraction of paired lengths whose end is within the tolerance of the true end. Report per class (kick, 808, bass note, cymbal, hi-hat) and per true end rule where the truth has one (fade, choke, next hit). |
+| `end_err_ms_signed_median`, `end_err_ms_median`, `end_err_ms_p95` | Signed median, and median and 95th percentile of the absolute end error (estimate minus truth), over the same pairs. |
+| `length_recall`, `length_precision` | True lengths whose paired estimate has a length; estimated lengths whose start pairs with a true length. A length on a hit whose truth has none (a closed hi-hat, a kick under a bass guitar) counts against precision. |
+
 ### Charts
 
 | Key | Definition |
@@ -145,7 +162,8 @@
 | `presence_precision`, `presence_recall` | Over (song, part): charted versus playing (at least 16 truth onsets). |
 | `lane_contour_agreement`, `lane_reversal_rate` | Successive single-note onsets where the true pitch moves: the lane moves the same way; the opposite way. |
 | `drum_lane_accuracy` | Drum notes whose lane's kit piece sounds at that onset. |
-| `part_hold_precision_*ms`, `part_hold_recall_*ms`, `part_sustain_coverage`, `part_hold_spill` | Track C's hold metrics (`m2m.chartmetrics`: a hold matches a sustained truth sound whose onset is within the tolerance of its start and whose end is within max(100 ms, 20 %) of its end; recall over sounds at least the tier's minimum length), with a chart's holds matched only to its own part's sustained sounds, and a drum chart's kick holds to the bass part's (the 808 or bass note the kick starts). |
+| `part_hold_precision_*ms`, `part_hold_recall_*ms`, `part_sustain_coverage`, `part_hold_spill` | Track C's hold metrics (`m2m.chartmetrics`: a hold matches a sustained truth sound whose onset is within the tolerance of its start and whose end is within max(100 ms, 20 %) of its end; recall over sounds at least the tier's minimum length), with a chart's holds matched only to its own part's sustained sounds, and a drum chart's kick holds to the bass part's (the 808 or bass note the kick starts), and its cymbal and hi-hat holds to the drum part's ringing hits (Ends). |
+| `part_hold_end_within_5ms` ... `part_hold_end_within_100ms` | Of the holds matched by start alone (the onset tolerance, no end condition): fraction whose end is within each tolerance of the true end, at 5, 10, 20, 50 and 100 ms. |
 
 ### Cost and licence
 
```

### What is left (version 2)

- **Crash over ride.** With classes only, a crash's ring ends at the next ride tap: the
  cymbal class is one lane of hits. The rules themselves are right when they know the
  pieces (`clean_class` against piece truth, above). The remedy is a crash/ride split:
  - from the detector (a model with crash and ride classes), or
  - from the hit's own spectrum (a crash is broadband and louder than a ride tap: the next
    cymbal hit ends a ring only if it rises over it by enough).

  I did not try the second: the rise of a ride tap over a crash's ring (Slakh median 5 dB,
  10th percentile 2 dB) overlaps a cymbal re-struck over its own ring (median 25 dB, 10th
  percentile 5 dB), so it needs its own measurement.
- **Open versus closed hi-hat.** By level alone they overlap at every delay after the peak.
  On Slakh, 9 % of closed hi-hats (411 of 4,367, in 17 of 24 songs) ring 150 ms or more,
  with the same length spread as open ones. The 300 ms minimum fixes E-GMD but not Slakh.
  On E-GMD the open hi-hat's end is late: the truth's pedal notes close it, and the level
  shows no choke there. An open-hi-hat class (and the pedal) from the drum detector would
  fix both. Until then the hi-hat is opt-in.
- **The detector's cymbals on Slakh.** ADTOF on the Slakh mixes puts 1,260 of its 2,550
  `cymbal` hits on true hi-hat hits, so detected cymbal precision is 0.25 there (E-GMD 0.91).
  That is the drum detector's error, not the ring rule's.
- **No held-out set for the hi-hat minimum.** 300 ms was read off E-GMD and the Slakh test
  split, the sets it is scored on.
- **Ears.** Neither the crash lengths nor the absence of kick lengths under bass guitars has
  been heard by the human. A clip pair (RWC_P037 at 7.5 s with `long_ring`, and user song 1) would
  settle `lattice.ring`'s default.

### Changes outside the events stage (version 2)

- `src/m2m/lattice.py`: the `ring` setting (`None` by default) and the call after
  `m2m.sustain`; the stats carry `ring`.
- `src/m2m/pipeline.py`: the `lattice.ring` model in the provenance when `ring` is set (with
  a notice if its bias is not measured). The lattice cache key includes the ring code,
  version and biases.
- `src/m2m/cli.py`: `m2m backends` lists `lattice.ring` with its per-class end bias;
  `--check` checks its calibration.
- `src/m2m/synth_ring.py` (new): the `tier_a_ring` generator.
- `profiles/long_ring.yaml` (new): the default plus `lattice.ring: {}`.
- Mine:
  - `src/m2m/sustain.py` 0.4.0 (the one-sound test);
  - `lattice.bass808` 0.5.0 (recalibrated);
  - `src/m2m/ring.py` 0.2.0 and its calibration `src/m2m/calibration/lattice.ring.json`;
  - scripts `kick808_bench.py`, `ring_bench.py` and `calibrate_ring.py`, and `long_notes.py`'s
    end tolerances;
  - tests for the one-sound test, the ring rules, the lattice setting and the synthetic truth.
- Nothing in `spec/`, `bench/BENCHMARK.md` (the change above is a proposal), `chartmetrics`,
  `splitmetrics`, `split_bench` or the selectors changed.

### Reproducing (version 2)

```sh
# Kick lengths only from an 808 (work directories as listed in the script):
python scripts/track_e/kick808_bench.py --out shared/results/E/kick808/<UTC>_<sha>.json
# The cymbal set, its separation and lattice, and the ring calibration (the separator takes
# the heavy lock itself: do not wrap these in flock):
python -m m2m.synth_ring
m2m bench --profile long_ring --dataset shared/datasets/tier_a_ring --variants flac --track E \
  --variant long_ring --keep-work shared/cache/track_e/work_ring --reuse-work
python scripts/track_e/calibrate_ring.py --work shared/cache/track_e/work_ring
# Ring-out ends (add --bias to remove the calibrated end bias, as the lattice does):
python scripts/track_e/ring_bench.py --dataset tier_a_ring --work shared/cache/track_e/work_ring --out R.json
python scripts/track_e/ring_bench.py --dataset tier_b_egmd_mix --work shared/cache/phase2/work --out R.json
python scripts/track_e/ring_bench.py --dataset tier_b_slakh_test_split --work shared/cache/split/work_slakh_test_sep --out R.json
# Kick, 808 and bass ends:
python scripts/track_e/long_notes.py --dataset shared/datasets/tier_a_808 --work shared/cache/track_e/work_split808 --profile split --variants flac --out R.json
python scripts/track_e/long_notes.py --dataset shared/datasets/tier_b_slakh_test_split --work shared/cache/split/work_slakh_test_sep --profile split --variants flac --out R.json
python shared/results/E/ends/kick_ends.py shared/datasets/tier_a_808 shared/cache/track_e/work_split808
```

Result files (version 2), under `shared/results/E/`:
- `kick808/20261210T204856Z_96d49b9.json`: the one-sound test by group;
- `ring/<set>__ba914ab.json` (and `.log`): the ring bench on tier_a_ring, E-GMD and the Slakh
  test split;
- `long_ring/20261210T235734Z_ba914ab.json`: `m2m bench --profile long_ring` on tier_a_ring
  (the gates pass; the lengths are scored by the ring bench);
- `ends/long_notes__{a808,babyslakh,slakh_test}__df41a8c.json`,
  `ends/kick_ends__a808__df41a8c.json` and `ends/kick_ends.py`: kick, 808 and bass ends.

## Version 3: crashes only (`m2m.ring` 0.3.0)

Request (coordinator, main 72f682f; `docs/DECISIONS.md`, "Version 2: the human's ear on
whole-song rules and crash long notes"). The human heard RWC_P037 with `long_ring` (0.2.1):
- A_2, the crash at 7.51 s held 1.03 s: wanted;
- B_2 (26.7 to 34.7 s), a ride pattern became ten 0.32 s long notes, one every 0.65 s: not
  wanted.

The answer was **"Crashes only"**: long notes for crashes, while ride hits stay taps.
`lattice.ring` stays off until crash and ride are told apart. The task:
1. truth with the two apart;
2. a discriminator on the cymbal events;
3. the report, with clips at the same RWC_P037 windows;
4. `long_ring` with the discriminator, and a proposal for the default.

### Truth with crash and ride apart

Every set below names each cymbal hit's piece from its MIDI. A crash is crash 1 or 2, splash
or china (General MIDI 49, 57, 55, 52; E-GMD's TD-17 pads 49/55, 57/52). A ride is ride, ride
2 or bell (51, 59, 53).

| Set | Kit | Crash hits | Ride hits | Ends known | How the piece is known |
|---|---|---|---|---|---|
| E-GMD (32 items) | Roland TD-17, played | 66 | 1,414 | yes (true stem) | the MIDI, paired by one offset per file (version 2) |
| Slakh test split (32) | sampled kits | 259 | 1,000 | yes (true stem) | the MIDI, as E-GMD |
| B's rock (25) | SoundFont kits | 530 notes | 897 notes | yes (true stem) | `cymbal_pieces.py` (new): the GigaMIDI file, by each truth event's note-on |
| B's rock played live (25) | SoundFont kits | 190 notes | 975 notes | yes (true stem) | as rock |
| RWC-P (30 excerpts) | recorded drums | 235 notes | 472 notes | **no** (no stems) | `cymbal_pieces.py`: the aligned MIDI (DTW, loose) |
| tier_a_ring (3) | synthetic | 21 | 66 | exact | case.json |

- **B's renders.** Their truth names classes only, so `scripts/track_e/cymbal_pieces.py`
  reads each song's MIDI the way the builder did and pairs every drum truth event with the
  note whose note-on is its `raw_sample`. All 4,536 (rock) and 3,673 (rock played live)
  cymbal and hi-hat events found their note; none was left unpaired. The output stays in
  `shared/cache/track_e/v3/pieces/` (GigaMIDI is CC BY-NC 4.0 and gated).
- **What RWC-P's MIDI gives.** The aligned MIDI of rwc-annotations has General MIDI drum
  notes on channel 10 (or a track named DRUM), so the pieces are there. All 5,274 cymbal and
  hi-hat truth events of the 30 excerpts paired with their notes. The rides are mostly bow
  (51, 257) and bell (53, 215); the crashes are 49 (119) and 57 (98), with a few splashes and
  chinas. There are no stems, so no ring ends; the MIDI is DTW-aligned, so pairing at 50 ms is
  loose there. RWC-P is scored on which hits hold, not on their ends.
- **RWC_P037.** The excerpt's MIDI holds 57 ride-bell and 40 ride notes and 8 crashes. The B
  window is a ride-bell pattern; the A crash at 7.51 s is a 49.

The crash hold truth is the version 2 ring truth with pieces: a crash whose ring on the true
stem (20 dB fade, a choke, or the next hit of the same piece) reaches 150 ms. On RWC-P every
crash hit counts.

### The discriminator: four crash cues (`m2m.ring` 0.3.0)

The drum detector (ADTOF) names one `cymbal` class. On its cymbal hits, measured on the
separated drum stem's 4 to 16 kHz level (the ring rule's), a crash and a ride tap differ in
four ways. Detected cymbal hits, labelled by the truth they pair with (crashes: those with a
ring of at least 150 ms):

| Set | Piece | Hits | Decay in 100 ms, median | Decays at most 5 dB | Room, median | Room of 400 ms | With a kick | Alone | 3 of 4 votes |
|---|---|---|---|---|---|---|---|---|---|
| E-GMD | crash | 41 | 2.2 dB | 0.66 | 452 ms | 0.56 | 0.88 | 0.44 | 0.59 |
| E-GMD | ride | 1,167 | 12.7 dB | 0.07 | 212 ms | 0.01 | 0.29 | 0.02 | 0.01 |
| Slakh test split | crash | 88 | 8.0 dB | 0.31 | 419 ms | 0.56 | 0.88 | 0.55 | 0.41 |
| Slakh test split | ride | 501 | 16.1 dB | 0.05 | 150 ms | 0.11 | 0.36 | 0.33 | 0.04 |
| B's rock | crash | 388 | 0.9 dB | 0.92 | 400 ms | 0.50 | 0.77 | 0.35 | 0.47 |
| B's rock | ride | 719 | 9.6 dB | 0.00 | 203 ms | 0.01 | 0.34 | 0.02 | 0.00 |
| RWC-P | crash | 138 | 1.5 dB | 0.72 | 599 ms | 0.72 | 0.99 | 0.64 | 0.72 |
| RWC-P | ride | 294 | 14.8 dB | 0.04 | 178 ms | 0.02 | 0.52 | 0.03 | 0.00 |

The detector's cymbal hits on true hi-hats (Slakh 1,353, RWC-P 383) get three votes 1 % and
6 % of the time.

- **Decay**: a crash washes on, falling a median 1 to 2 dB in the 100 ms after its peak
  (Slakh 8 dB); a ride tap's ping dies away, 10 to 16 dB.
- **Room**: a crash is let ring; a ride tap's ring is cut by the next tap (median 150 to 210
  ms to the next cymbal hit or the fade).
- **Kick**: 77 to 99 % of crashes are struck with a kick, against 29 to 52 % of ride taps.
- **Alone**: a ride repeats on the beat. 2 to 33 % of ride taps have at most two other
  cymbal hits within 1 s, against 35 to 64 % of crashes.

The rule: a cymbal hit is a crash with three of the four votes. The settings are under
`lattice.ring.crash` (`m2m.ring.CRASH_DEFAULTS`):

| Cue | Setting | Vote when |
|---|---|---|
| decay | `decay_db` 5, `decay_ms` 100 | the level falls at most 5 dB in the 100 ms after its peak |
| room | `room_ms` 400 | its ring-out, the next cymbal hit of any kind ending it, lasts 400 ms |
| kick | `kick_ms` 30 | a kick event within 30 ms |
| alone | `run_s` 1, `run_max` 2 | at most two other cymbal hits within 1 s either side |
| | `min_votes` 3 | crash |

- **Everything else is a tap.** A crash's ring then ends at the next *crash*, its fade or a
  choke, not at the ride taps over it (`ended_by: crash`, the truth's own rule). `crash: null`
  gives 0.2.1's behaviour (every cymbal hit rings, ended by the next cymbal hit).
- **Where the values come from.** I read them off E-GMD and the Slakh test split (the
  cue quantiles above), then checked them on rock and RWC-P while choosing between rules. B's
  rock played live is the only set I had not looked at.
- **Why not a trained classifier.** A logistic regression on the same cues and five more
  (spectral balance, inter-onset times, loudness), trained leave-one-set-out, was no better at
  any threshold, and its threshold did not carry over between sets: the crash share of detected
  cymbal hits is 4 % on E-GMD and 30 % on rock, and the intercept learns the training set's.
  The vote needs no training and states its reasons.
- **Not a measuring backend.** It moves no time: it picks which cymbal hits get a length, so
  it needs no calibration. The end rule is unchanged: its calibration was rerun at 0.3.0 with
  the cues off and gives the same +35.1 ms over 15 ends (unstable, not removed). Own code
  (MIT), deterministic; the version is in the lattice stats and cache key.

### Results

`scripts/track_e/ring_bench.py` at 6b01d1b, three rules on the same hits:
- 0.2.1: every cymbal hit rings, ended by the next cymbal hit (`crash: null`);
- **0.3.0: three of the four cues** (the default of `m2m.ring`);
- two of the four cues (`crash: {min_votes: 2}`), for comparison.

"Accents / in a run" splits the crash recall: an accent crash has at most two other truth
cymbal hits within 1 s either side; a crash in a run has more (a crash ridden like a ride, or
struck among ride taps). Holds per minute count every estimated cymbal length, over the
minutes of audio: those on a ride hit, on a true hi-hat (the detector's class error), and
every one that is not a crash hold ("other", which includes the first two).

**The full pipeline** (`detected`: ADTOF's cymbal and kick hits, the separated drum stem):

| Set | Rule | Crash recall | Accents / in a run | Crash precision | Ride holds/min | Hi-hat holds/min | Other holds/min | Crash ends within 5/10/20/50/100 ms |
|---|---|---|---|---|---|---|---|---|
| E-GMD | 0.2.1 | 0.76 | 0.64 / 0.88 | 0.04 | 43.9 | 1.5 | 46.4 | 0.24/0.27/0.29/0.41/0.49 |
| E-GMD | **0.3.0** | 0.44 | 0.54 / 0.35 | 0.46 | 0.4 | 0.9 | 1.5 | 0.67/0.71/0.75/0.83/0.83 |
| E-GMD | 2 of 4 | 0.61 | 0.57 / 0.65 | 0.39 | 1.2 | 1.2 | 2.7 | 0.64/0.67/0.70/0.82/0.85 |
| Slakh test split | 0.2.1 | 0.57 | 0.61 / 0.47 | 0.06 | 7.8 | 16.0 | 38.7 | 0.11/0.21/0.23/0.27/0.33 |
| Slakh test split | **0.3.0** | 0.26 | 0.23 / 0.33 | 0.53 | 0.6 | 0.2 | 1.0 | 0.47/0.50/0.50/0.50/0.61 |
| Slakh test split | 2 of 4 | 0.44 | 0.45 / 0.42 | 0.32 | 1.7 | 1.2 | 4.2 | 0.37/0.40/0.42/0.48/0.55 |
| B's rock | 0.2.1 | 0.92 | 0.87 / 0.94 | 0.30 | 28.1 | 4.8 | 36.7 | 0.42/0.52/0.55/0.57/0.59 |
| B's rock | **0.3.0** | 0.43 | 0.84 / 0.21 | 0.95 | 0.0 | 0.2 | 0.4 | 0.47/0.54/0.59/0.62/0.66 |
| B's rock | 2 of 4 | 0.78 | 0.85 / 0.74 | 0.82 | 0.3 | 0.5 | 3.0 | 0.51/0.58/0.61/0.64/0.66 |
| RWC-P | 0.2.1 | 0.76 | 0.77 / 0.68 | 0.18 | 9.1 | 13.6 | 28.0 | no ends |
| RWC-P | **0.3.0** | 0.55 | 0.62 / 0.19 | 0.76 | 0.0 | 1.0 | 1.4 | no ends |
| RWC-P | 2 of 4 | 0.69 | 0.72 / 0.52 | 0.50 | 0.6 | 3.5 | 5.4 | no ends |

**The cues alone** (`sep_class`: the true hits and true kicks on the separated stem, so no
detector errors):

| Set | Rule | Crash recall | Accents / in a run | Crash precision | Ride holds/min | Crash ends within 5/10/20/50/100 ms |
|---|---|---|---|---|---|---|
| E-GMD | 0.2.1 | 0.93 | 0.93 / 0.92 | 0.05 | 52.1 | 0.32/0.34/0.40/0.56/0.58 |
| E-GMD | **0.3.0** | 0.50 | 0.82 / 0.15 | 0.75 | 0.5 | 0.74/0.78/0.81/0.89/0.89 |
| Slakh test split | 0.2.1 | 0.89 | 0.92 / 0.82 | 0.18 | 18.0 | 0.37/0.40/0.43/0.52/0.57 |
| Slakh test split | **0.3.0** | 0.48 | 0.61 / 0.12 | 0.93 | 0.2 | 0.49/0.52/0.57/0.64/0.73 |
| B's rock | 0.2.1 | 0.99 | 0.99 / 0.98 | 0.36 | 30.1 | 0.60/0.62/0.65/0.68/0.69 |
| B's rock | **0.3.0** | 0.53 | 0.91 / 0.32 | 1.00 | 0.0 | 0.66/0.69/0.73/0.76/0.78 |
| RWC-P | 0.2.1 | 0.95 | 0.97 / 0.87 | 0.39 | 12.0 | no ends |
| RWC-P | **0.3.0** | 0.73 | 0.85 / 0.13 | 1.00 | 0.0 | no ends |

Sizes: E-GMD 19.2 min, 54 crash holds (28 accents, 26 in a run); Slakh 32.0 min, 141 (101, 40);
B's rock 25.0 min, 423 (148, 275); RWC-P 22.5 min, 180 crash hits (149, 31). On
`tier_a_ring` the detector finds 23 of the synthetic cymbal hits, 21 of them crashes, and all
three rules give the same: recall 1.00, precision 0.91.

Findings:
- **Ride holds are gone.** On the full pipeline, ride holds per minute fall from 28.1 to 0.0
  on B's rock, 9.1 to 0.0 on RWC-P, 43.9 to 0.4 on E-GMD and 7.8 to 0.6 on Slakh. Every false
  cymbal hold (rides, hi-hats, false hits) falls from 28 to 46 per minute to 0.4 to 1.5.
  Crash precision goes from 0.04 to 0.30 (by set) to 0.46 to 0.95.
- **Crashes in a run become taps.** Accent crashes keep their length (0.84 on rock, 0.62 on
  RWC-P, 0.54 on E-GMD with the detector; 0.82 to 0.91 with true hits, Slakh 0.61). Crashes in a run
  mostly do not (0.19 to 0.35). On B's rock, 275 of the 423 crash holds are in a run: rock
  files often ride the crash. Whether a ridden crash should be a long note is the human's
  call (What is left).
- **Slakh is the weak set.** Its crashes decay a median 8 dB in 100 ms on the separated stem
  (0.9 to 2.2 dB elsewhere), so the decay cue misses two thirds of them. With the detector,
  accent recall is 0.23 (0.61 with true hits).
- **Crash ends improve** where they are known, because a ride tap no longer cuts a crash's
  ring. Within 100 ms, with the detector: E-GMD 0.49 to 0.83, Slakh 0.33 to 0.61, rock 0.59 to
  0.66; signed medians -0.5, -2.5 and -0.6 ms. The tail is long (95th percentile 0.4 to 3.2
  s): an estimate and a truth that end at different crashes, when the detector misses one.
- **Two of four cues** trades the other way: rock recall 0.78 at precision 0.82, but on
  RWC-P 5.4 false holds per minute (3.5 of them on hi-hats) and 0.6 ride holds per minute.
- **B's rock played live** (the one set I had not looked at) is not in the table. Its
  separation was still running when I wrote this (2 of 25 songs after an hour, alternating with
  track B's separations under the heavy lock). The command is under Reproducing.

How many ride hits still become holds: the table counts lattice lengths, the most holds any
tier can have (the selector drops lengths under a tier's minimum, never adds one). On
RWC_P037's expert drums chart it is 19 ride holds before and none after (next section).

### RWC_P037: the clips

Rendered as A and B were: `m2m run` with `profiles/v3_layered_crash.yaml` (track C's
`v3_layered` plus `lattice.ring: {}`) on the RWC_P037 excerpt, `m2m audition --tier
drums.expert --mode split`, then 4.4 s for 5.9 s looped 3 times and 26.7 s for 8 s looped
twice. In `shared/cache/ear_check/2026-12-11/crash_long_notes/`:
- `A_3_crashes_only_4.4s.flac`: **sample for sample the same as A_2**. The crash at 7.51 s
  holds 1.03 s (it ends at its fade).
- `B_3_crashes_only_26.7s.flac`: **sample for sample the same as B_1**. The ride-bell pattern
  is all taps.
- `rwc_p037_v3_layered_crash/`: the chart, its validation, the audio and the full audition.

So the human has already heard both outcomes: A_2 was wanted and B_1 had no ride holds.

What changed in the chart:
- `drums.expert` has 1 hold where 0.2.1 had 22. The other 21 were short holds of 0.31 to
  0.34 s: 19 on ride hits (16 bell, 3 bow; the B pattern, and the same pattern at 10.4 s, 18 s
  and from 37 s on), and 2 on crashes struck inside the ride pattern (25.77 s and 36.19 s,
  each cut by the next tap). All 21 are taps now.
- The crash at 7.51 s holds in every drums tier and in the whole-song easy, normal and hard
  charts. Nothing else changes: same events, same times, same notes.
- My `v3_layered` at 2418894 gives the same drums chart as the coordinator's at bd6e755 (299
  notes), so the rule is the only difference.
- In the lattice, the cues name 2 of 142 cymbal hits crashes: 4.90 s and 7.51 s, four votes
  each. The vote counts are 0: 37, 1: 89, 2: 14, 3: 0, 4: 2; the hit at 10.11 s, a crash in
  the MIDI, has two (a cymbal hit 0.33 s later).
- The 4.90 s crash has its length but no drums note: the selector keeps the kick at 4.88 s
  there, with or without the rule (track C's).

### User song 1: no cymbals

ADTOF finds no cymbal on user song 1 (2.67 minutes, 0 cymbal events), so the cues have nothing to
decide: `v3_layered` and `v3_layered_crash` (with `--bpm 150`) give the same charts, note for
note, including the 808 kick holds (65 in drums easy, 178 in expert). Version 2's `long_ring`
had no cymbal lengths there either.

### The profile and the proposal for the default

- **`long_ring`** is the default plus `lattice.ring: {}`, which is now crashes only (the
  cues are `m2m.ring`'s default). `v3_layered_crash` is the same on track C's candidate.
- **Proposal:** add `ring: {}` to the lattice block that `split` inherits
  (`profiles/split_bass808.yaml`), so the default, `split` and the `v3_*` candidates get crash
  long notes. I have not changed the default.
- **Rule 1 (Tier A gates):** `m2m bench --profile long_ring` on Tier A at 2418894 (33 items)
  passes every gate, as the default does
  (`shared/results/E/v3_tier_a_long_ring/20261211T084001Z_2418894.json`; the default's:
  `v3_tier_a_default/20261211T083603Z_2418894.json`).
- **Rule 2 (ranking keys):** all 816 metrics of the two Tier A results are identical. The rule
  moves no time and adds no note: it only gives lengths. So `part_timing_p95_ms_tight` and
  `part_f1_tight_10ms` are unchanged on every set, and the event keys too.
- **Rule 3 (bootstrap):** there is no lead to test on the ranking keys. The case rests on
  the hold numbers above and the ear:
  - ride holds per minute fall to 0.0 to 0.6;
  - crash precision rises from 0.04 to 0.30 (by set) to 0.46 to 0.95;
  - crash ends within 100 ms improve;
  - accent crashes keep their length (0.54 to 0.84 with the detector, except Slakh);
  - A_3 = A_2 and B_3 = B_1.
- **The cost:** crashes in a run become taps, and the human has not ruled on them.

### What is left (version 3)

- **Ridden crashes.** A crash played like a ride (a hit every beat or eighth) is a tap under
  three of four cues. That is 65 % of the crash holds on B's rock and 17 to 48 % elsewhere. If
  the human wants those long, `min_votes: 2` keeps 0.74 of them on rock, but costs 5.4 false
  holds per minute on RWC-P. A ridden crash's holds would be as short as the ride's in B_2 (a
  beat or less): the selector's minimum length decides whether any tier shows them.
- **B's rock played live** is still separating (the bench below; it alternates with track B
  under the heavy lock). Its ring bench is one command once it is done.
- **Slakh's crashes** decay fast on the separated stem, so the decay cue misses most of them.
  A detector with crash and ride classes would not need the cue.
- **Hi-hats called cymbals** still give 0.2 to 1.0 holds per minute (RWC-P 1.0). That is the
  detector's class error, as in version 2.
- **The last tap of a ride pattern**, let ring, can pass with room, a kick and a slow decay.
  The test shows it on the synthetic ride, which decays like a crash. Real rides fall 10 to 16
  dB in 100 ms, so it is rare (ride holds per minute 0.0 to 0.6 above).
- **Values read off the scored sets.** The cue thresholds come from E-GMD and Slakh, and were
  checked on rock and RWC-P while I compared rules; only rock played live is held out.
- **The 4.90 s crash on RWC_P037** has a length but no drums note: the selector's choice
  (track C).

### Changes outside the events stage (version 3)

- `profiles/long_ring.yaml`: its comments; `ring: {}` now means crashes only (the cues are
  on by default in `m2m.ring`).
- `profiles/v3_layered_crash.yaml` (new): track C's `v3_layered` with `lattice.ring: {}`,
  for the clips.
- Mine: `src/m2m/ring.py` 0.3.0 and its calibration file (version only);
  `scripts/track_e/ring_bench.py` (crash scores, the rock sets and RWC-P),
  `scripts/track_e/cymbal_pieces.py` (new), `scripts/track_e/calibrate_ring.py` (cues off);
  a test for the crash cues.
- Nothing in `spec/`, `bench/BENCHMARK.md` (the change below is a proposal), the lattice,
  the pipeline, `chartmetrics`, `splitmetrics` or the selectors changed.

### Proposed change to `bench/BENCHMARK.md`

For the coordinator to apply on main. It scores cymbal lengths against crashes only and adds
the ride holds per minute:

```diff
--- a/bench/BENCHMARK.md
+++ b/bench/BENCHMARK.md
@@ -131,6 +131,17 @@
 | `end_err_ms_signed_median`, `end_err_ms_median`, `end_err_ms_p95` | Signed median, and median and 95th percentile of the absolute end error (estimate minus truth), over the same pairs. |
 | `length_recall`, `length_precision` | True lengths whose paired estimate has a length; estimated lengths whose start pairs with a true length. A length on a hit whose truth has none (a closed hi-hat, a kick under a bass guitar) counts against precision. |
 
+Cymbals take lengths for crashes only (the human, 2026-12-11: "Crashes only"; ride hits stay
+taps). The truth names the piece (General MIDI: crash 49 and 57, splash 55, china 52; ride 51,
+59 and bell 53); a crash hold is a crash whose ring reaches the lattice's minimum length (150
+ms). Where the truth has pieces but no ends (RWC-P's aligned MIDI), every crash hit is a crash
+hold and only `crash_recall`, `crash_precision` and the per-minute keys are scored.
+
+| Key | Definition |
+|---|---|
+| `crash_recall`, `crash_precision` | Crash holds whose paired cymbal estimate has a length; cymbal lengths whose start pairs with a crash hold. Ends as above, over the same pairs. |
+| `ride_holds_per_min`, `other_holds_per_min` | Cymbal lengths whose start pairs with a ride hit, and cymbal lengths that pair with no crash hold (rides, hi-hats, false hits), per minute of audio. |
+
 ### Charts
 
 | Key | Definition |
@@ -165,7 +176,7 @@
 | `presence_precision`, `presence_recall` | Over (song, part): charted versus playing (at least 16 truth onsets). |
 | `lane_contour_agreement`, `lane_reversal_rate` | Successive single-note onsets where the true pitch moves: the lane moves the same way; the opposite way. |
 | `drum_lane_accuracy` | Drum notes whose lane's kit piece sounds at that onset. |
-| `part_hold_precision_*ms`, `part_hold_recall_*ms`, `part_sustain_coverage`, `part_hold_spill` | Track C's hold metrics (`m2m.chartmetrics`: a hold matches a sustained truth sound whose onset is within the tolerance of its start and whose end is within max(100 ms, 20 %) of its end; recall over sounds at least the tier's minimum length), with a chart's holds matched only to its own part's sustained sounds, and a drum chart's kick holds to the bass part's (the 808 or bass note the kick starts), and its cymbal and hi-hat holds to the drum part's ringing hits (Ends). |
+| `part_hold_precision_*ms`, `part_hold_recall_*ms`, `part_sustain_coverage`, `part_hold_spill` | Track C's hold metrics (`m2m.chartmetrics`: a hold matches a sustained truth sound whose onset is within the tolerance of its start and whose end is within max(100 ms, 20 %) of its end; recall over sounds at least the tier's minimum length), with a chart's holds matched only to its own part's sustained sounds, and a drum chart's kick holds to the bass part's (the 808 or bass note the kick starts), and its cymbal holds to the drum part's crash holds and its hi-hat holds to its ringing open hi-hats (Ends). |
 | `part_hold_end_within_5ms` ... `part_hold_end_within_100ms` | Of the holds matched by start alone (the onset tolerance, no end condition): fraction whose end is within each tolerance of the true end, at 5, 10, 20, 50 and 100 ms. |
 
 Genre parity. Report each genre set (`tier_b_rock`, `tier_b_rock_live`, `tier_b_pop`,
```

### Reproducing (version 3)

```sh
# Pieces for B's renders and RWC-P (GigaMIDI from the local parquet; RWC's aligned MIDI):
python scripts/track_e/cymbal_pieces.py tier_b_rock tier_b_rock_live tier_b_rwc_p_split
# Work directories: hard-linked copies (cp -al) of track B's work_rock_sep, split's work_rwc_p
# and work_slakh_test_sep, and E-GMD's items of phase2/work, in shared/cache/track_e/v3/.
# The ring bench, per set and rule (rules: none = 0.3.0; '{"crash": {"min_votes": 2}}';
# '{"crash": null}' = 0.2.1):
python scripts/track_e/ring_bench.py --dataset tier_b_rock --work shared/cache/track_e/v3/work_rock_sep \
  --settings '{"crash": null}' --out R.json
# B's rock played live: separate first (the separator takes the heavy lock itself; no flock):
m2m bench --profile long_ring --dataset shared/datasets/tier_b_rock_live --variants flac \
  --keep-work shared/cache/track_e/work_rock_live --reuse-work --track E --variant long_ring_rock_live
python scripts/track_e/ring_bench.py --dataset tier_b_rock_live --work shared/cache/track_e/work_rock_live --out R.json
# Tier A gates and keys (rule 1 and 2):
m2m bench --profile long_ring --keep-work shared/cache/track_e/v3/work_tier_a --reuse-work --track E --variant v3_tier_a_long_ring
m2m bench --profile default --keep-work shared/cache/track_e/v3/work_tier_a --reuse-work --track E --variant v3_tier_a_default
# The clips (RWC_P037 excerpt; user song 1 with --bpm 150):
m2m run shared/datasets/tier_b_rwc_p_split/RWC_P037/mix.flac --profile v3_layered_crash \
  --work shared/cache/track_e/v3/work_clips --out OUT
m2m audition OUT/chart.json --tier drums.expert --mode split --out OUT/audition_drums.expert.split.flac
python -c "import sys, numpy as np, soundfile as sf; a, sr = sf.read(sys.argv[1], dtype='int16'); \
s, n = round(float(sys.argv[2]) * sr), round(float(sys.argv[3]) * sr); \
sf.write(sys.argv[5], np.tile(a[s:s + n], (int(sys.argv[4]), 1)), sr, subtype='PCM_16')" \
  OUT/audition_drums.expert.split.flac 4.4 5.9 3 A_3_crashes_only_4.4s.flac   # B: 26.7 8 2
```

Result files (version 3), under `shared/results/E/`:
- `ring_v3/<set>__{crash,votes2,v2}__6b01d1b.json` (and `.log`): the ring bench with 0.3.0,
  two of four cues and 0.2.1, on E-GMD, the Slakh test split, B's rock, RWC-P and
  tier_a_ring;
- `v3_tier_a_long_ring/20261211T084001Z_2418894.json` and
  `v3_tier_a_default/20261211T083603Z_2418894.json`: Tier A, rule 1 and 2;
- the clips and charts in `shared/cache/ear_check/2026-12-11/crash_long_notes/` and
  `shared/cache/track_e/v3/clips/`.

## Version 3, follow-up: a clip for ridden crashes, and crash holds that do not end

Request (coordinator, main dcf64e9, after `lattice.ring: {}` went into `split`): a clip to ask
the human whether ridden crashes should be long notes. They are taps today; `min_votes: 2` would
make them holds. One rock render, 8 to 10 s with a ridden crash and an accent nearby. Expert
drums, `m2m audition --mode split`: (a) the default, (b) the default with
`lattice.ring.crash.min_votes: 2` (a profile in the work dir, not committed). Both cut at the
same window and looped twice.

### What a ridden crash is in the chart

The expert and hard tiers hold a note of at least 1 beat; easy and normal need 1.5 beats
(`split_v1`'s `hold_min_beats`). A crash's length runs to the next crash or its fade. That
decides more than the vote count does:
- **A crash ridden in eighths** is a tap whatever the votes, because each length is half a
  beat. On B's rock, 82 % of the detected crash hits in a run have another cymbal hit within
  0.6 beat.
- **A crash ridden on every beat** often holds 1 beat each in the default already. It has the
  decay, the room (a beat is at least 400 ms below 150 BPM) and a kick. Examples: Dream On (3)
  at 80 BPM, 10.75 to 13.75 s; Live With Me at 126 BPM, 12.43 to 14.81 s.
- **A crash among a ride or hi-hat pattern** is where `min_votes: 2` changes the chart. The
  next ride tap comes within 400 ms, so the crash has no room and the hits around it make it
  not alone; it keeps two votes (decay, kick). With two votes it holds to the next crash. Its
  hold then takes in the ride taps under it, because a drum hold absorbs its lane and ride and
  crash share the cymbal lane.

Offline count on B's rock (track B's lattice events, scan script in the scratch directory):
of 262 detected crash hits in a run, the default holds 42 (1 beat or more) and `min_votes: 2`
holds 74.

### The clip

Aerosmith, "Dream On" (B's render `356dd782d0a4`, "Dream On (3)", SoundFont `fluidr3_gm`, 80
BPM), the full pipeline on the mix. Window 15.5 to 25.5 s, looped twice (20 s). In
`shared/cache/ear_check/2026-12-11/ridden_crash/`:
- `1_default_taps.flac`: the default as on main (dcf64e9);
- `2_min_votes2_holds.flac`: the same with `min_votes: 2`;
- `charts/`: both charts with their validation, and the profile file.

In the window, the drummer plays ride eighths with a crash (with the ride) on beats 1 and 3,
after a tom fill:
- **16.0 s, the accent:** two crashes and the ride together. Both charts hold it 1.5 s.
- **6 crashes of the pattern:** 17.5, 19.0, 20.5, 22.0, 23.5 and 25.0 s, every 2 beats.
  - (a): taps.
  - (b): holds of 1.50, 1.31, 1.50, 1.31, 1.50 and 1.31 s, each to the next crash. The last
    one runs past the window's end.
- **19 ride-only hits between the crashes:**
  - (a): 16 are taps; the 3 under the 16.0 s hold are absorbed.
  - (b): every one is absorbed by the crash holds. Expert drums has 28 notes in the window
    instead of 44, and the cymbal lane is 7 holds and no taps.
- No ride or hi-hat hit becomes a hold in (b). The holds are the crash hits; the ride is
  struck with each of them.
- The clips differ from 17.5 s on, and nowhere before.

### A defect in the default: crash rings that do not end

While looking for the window I found crash holds of 4 s to 48 s in the default. A crash's ring
ends at the next crash, at a choke, or where the 4 to 16 kHz band falls 20 dB below its
peak. When something keeps that band up, the fade never comes and the ring runs to the next
crash:
- **Crash taps after a crash.** The ridden crash taps are not crashes, so they do not end the
  ring, and they keep the band up. In Live With Me's default chart (expert drums), the crash
  at 15.29 s holds 15.2 s and absorbs 62 cymbal hits: the lane is empty under it. Holds of
  4.3 s and 6.2 s later in the song absorb 17 and 25.
- **A hi-hat pattern or bleed after a crash.** Ramble On (45 and 48 s in the two renders), Go
  Down (28 s), Sink The Pink (23 s), and on RWC-P one excerpt (RWC_P096: 7.4 s and 14.8 s).
  They take in at most one cymbal hit, but a hold of tens of seconds is not a crash.

Offline on the separated stems (the same scan, track B's lattice events): B's rock has 12
lengths of 4 s or more in 25 minutes (0.48 per minute), with 265 cymbal hits under them; RWC-P
has 2 in 22.5 minutes. `min_votes: 2` does not remove them (13 on rock).

The ring bench now counts them (`long_holds_per_min`, `est_length_ms_max`, `end_late_1s`).
Ending a crash at the next cymbal hit of any kind (`ended_by: cymbal`) does not fix it:

The full pipeline (`detected`):

| Set | Crash ends at | Lengths of 4 s or more per minute | Longest | Crash ends over 1 s late | Crash ends within 5/10/20/50/100 ms |
|---|---|---|---|---|---|
| B's rock | next crash (main) | 0.48 | 48.0 s | 0.06 | 0.47/0.54/0.59/0.62/0.66 |
| B's rock | next cymbal hit | 0.28 | 48.0 s | 0.00 | 0.48/0.54/0.59/0.62/0.66 |
| E-GMD | next crash (main) | 0.16 | 7.0 s | 0.04 | 0.67/0.71/0.75/0.83/0.83 |
| E-GMD | next cymbal hit | 0.00 | 2.1 s | 0.00 | 0.33/0.38/0.42/0.58/0.58 |
| Slakh test split | next crash (main) | 0.00 | 1.9 s | 0.00 | 0.47/0.50/0.50/0.50/0.61 |
| Slakh test split | next cymbal hit | 0.00 | 1.7 s | 0.00 | 0.14/0.36/0.39/0.39/0.50 |
| RWC-P | next crash (main) | 0.09 | 14.8 s | - | no ends |
| RWC-P | next cymbal hit | 0.09 | 14.8 s | - | no ends |

The end scores see the first kind: the truth ends a crash at the next hit of the same
piece, so 6 % of rock's paired crash ends are over 1 s late. They do not see the second
kind: the true ends come from the same fade rule on the whole kit's stem, so a ring a hi-hat
keeps from fading is long in the truth too, and only `long_holds_per_min` counts it.
`ended_by: cymbal` removes the first kind (none over 1 s late) but leaves the second (48 s on
rock, 14.8 s on RWC-P). It also cuts crashes at ride taps, which costs crash ends: within
100 ms, E-GMD falls from 0.83 to 0.58 and Slakh from 0.61 to 0.50. A fix needs an end rule that does not
rest on the 20 dB fade alone, and a truth that does not either:
- end a crash at the next cymbal hit that sounds like a crash struck again (its own decay cue,
  whatever its votes). In the clip's song the ride taps under the 16.0 s crash have none, and
  the ridden crash taps in Live With Me have it;
- end a ring where the band stops falling (the crash has decayed into the hi-hat or the
  bleed), not only 20 dB below the peak;
- for the truth, the GM crash sample's own length in B's SoundFonts bounds the ring.

Not done: it changes the default's lengths, so it waits for the coordinator.

Result files: `shared/results/E/ring_v3b/5dac120/<set>__{crash,endcy}.json`, the current
rule and `ended_by: cymbal`, on B's rock, E-GMD, the Slakh test split and RWC-P.

### B's rock played live, the held-out set

Its separation finished after the version 3 write-up (`m2m bench --profile long_ring` from a
detached worktree at 72f682f; `shared/results/E/long_ring_rock_live/20261211T125705Z_72f682f.json`).
The ring bench at 42bb4e9 (scoring unchanged since 6b01d1b) gives, on 25.0 minutes with 184
crash holds (144 accents, 40 in a run):

| Variant | Rule | Crash recall | Accents / in a run | Crash precision | Ride holds/min | Hi-hat holds/min | Other holds/min | Crash ends within 5/10/20/50/100 ms | Lengths of 4 s or more/min |
|---|---|---|---|---|---|---|---|---|---|
| detected | 0.2.1 | 0.89 | 0.97 / 0.62 | 0.19 | 25.8 | 0.9 | 27.6 | 0.43/0.50/0.55/0.69/0.76 | 0.00 |
| detected | **0.3.0** | 0.78 | 0.91 / 0.30 | 0.88 | 0.2 | 0.1 | 0.8 | 0.48/0.57/0.63/0.77/0.85 | 0.00 |
| detected | 2 of 4 | 0.88 | 0.97 / 0.57 | 0.74 | 1.1 | 0.6 | 2.3 | 0.45/0.52/0.59/0.72/0.79 | 0.00 |
| sep_class | 0.2.1 | 0.90 | 1.00 / 0.55 | 0.18 | 31.2 | 0.0 | 31.2 | 0.53/0.58/0.63/0.74/0.83 | 0.00 |
| sep_class | **0.3.0** | 0.83 | 1.00 / 0.20 | 0.99 | 0.1 | 0.0 | 0.1 | 0.54/0.60/0.64/0.76/0.86 | 0.00 |

The cue values were never looked at on this set, and it agrees with the others: ride holds go
from 25.8 to 0.2 per minute, crash precision from 0.19 to 0.88, accents keep their length
(0.91), crashes in a run mostly do not (0.30), and crash ends within 100 ms improve (0.76 to
0.85). Fewer of its crashes are in a run than on B's rock (40 of 184 against 275 of 423), so
its recall is higher (0.78 against 0.43). No ring reaches 4 s (the longest 3.8 s). Result files:
`shared/results/E/ring_v3/tier_b_rock_live__{crash,votes2,v2}__42bb4e9.json`.

## Version 3.1: crash rings that end (`m2m.ring` 0.3.1)

Request (coordinator, after main dcf64e9 put `lattice.ring: {}` in the default): the crash
rings that do not end are a defect in the default; an end rule that does not rest on the
20 dB fade alone. Try ending a crash at a cymbal hit that sounds like the crash struck again,
and where the band stops falling; consider a cap and say what it costs. Bound B's crash ring
truth by the crash sample's own length, and say which sets keep fade-based ends.

### The end rules

A crash's ring (step 2 of `m2m.ring`'s docstring) now also stops at the first of:
- **restrike**: a cymbal tap that is the crash struck again. Its level falls at most 5 dB in
  the 100 ms after its peak, rises 1 to 8 dB over the level 30 to 5 ms before it, and leaves
  the band at least 1.5 dB over that level (rise minus decay). A ride tap over a ringing crash
  either dies away, falls back to the crash's own falling ring, or jumps 10 dB or more over it.
- **plateau**: where the band stops falling. From 200 ms after the peak, the first frame at
  least 10 dB under the peak whose lower envelope (the minimum over 100 ms) is within 3 dB of
  the lowest the band gets over the next second. It is judged only on the stretch before the
  hit that ends the ring.
- **cap**: 4 s after the hit.

The crash cues are unchanged. Room is measured with 0.3.0's ends, so the same hits are
crashes and recall and precision equal 0.3.0's on every set.

Tried and dropped:
- **Restrike on decay alone.** It cut E-GMD crashes at a ride tap (decay 3.0 dB, rise 10.8 dB)
  and at a false hit (rise 0.2 dB), which led to the rise window.
- **Restrike without the rise-minus-decay cue.** Five ride taps on the Slakh test split ended
  crashes 0.4 to 0.9 s early. Their rise minus decay is -2.0 to +1.5 dB; on B's rock, 95 % of
  a crash's same-piece re-strikes have 1.5 dB or more (p10 1.7, median 2.6). The margin is
  thin: two of the Slakh taps have 1.45 and 1.48 dB. At 2.0 dB a re-strike that ends a Slakh
  crash correctly is lost.
- **Plateau over the whole ring.** It ended crashes struck on every beat before the next one
  (rock played live: ends within 100 ms fell from 0.72 to 0.64).
- **Plateau from the peak.** It fired on the dip after the attack of some E-GMD crashes,
  which led to the 200 ms guard.
- **A floor taken before the hit.** Ramble On and Go Down have silence before their crashes.
- **Room measured with the new ends.** Plateau shortened some crashes' room under 400 ms, so
  they lost a vote: rock recall went from 0.43 to 0.42 and four Slakh crashes lost lengths.

### The truth: B's renders bounded by each crash note alone

`scripts/track_e/crash_iso.py` renders each crash note of B's rock and rock played live alone
with B's renderer (`m2m.sf2`) and the case's SoundFont. It writes two bounds per note to
`shared/cache/track_e/v31/iso/<set>.json`:
- `iso`, the ring bench's default: the note's own 20 dB fade, alone;
- `sample`: the note's sounding length. This is the bound as asked, but it is long: FluidR3's
  crash sample sounds 8.5 s and GeneralUser's 4.3 s. It bounds the 48 s rings but not what is
  heard.

A true crash ring ends at the earlier of the bound and its fade on the true stem.

Which sets keep fade-based ends:
- **E-GMD and the Slakh test split** keep fade-based ends. The fade runs on the whole kit's
  true stem, and there is no renderer to bound it.
- **RWC-P** has no ends.
- **tier_a_ring**'s ends are exact.

True crash rings:

| Set | Truth | Median | Longest | Over 4 s |
|---|---|---|---|---|
| B's rock | iso | 0.48 s | 1.28 s | 0 % |
| B's rock played live | iso | 0.92 s | 1.71 s | 0 % |
| tier_a_ring | exact | 1.25 s | 1.94 s | 0 % |
| E-GMD | fade | 0.84 s | 7.0 s | 7.4 % |
| Slakh test split | fade | 0.84 s | 19.1 s | 5.0 % |

### Results

Ring bench at 3e66879, 0.3.0's end rules (`{"plateau": null, "max_ms": null, "crash":
{"restrike_db": null}}`) against 0.3.1's defaults, same code and truth. `detected`: the full
pipeline's cymbal hits on the separated stem. `sep_class`: true hits, class only.

| Set (truth) | Variant | Rule | Lengths ≥ 4 s/min | Longest | Crash ends > 1 s late | Crash ends within 5/10/20/50/100 ms | Crash recall (accents / in a run) | Crash precision | Ride holds/min |
|---|---|---|---|---|---|---|---|---|---|
| B's rock (iso) | detected | 0.3.0 | 0.48 | 48.0 s | 0.17 | 0.30/0.33/0.34/0.40/0.46 | 0.43 (0.84 / 0.21) | 0.95 | 0.0 |
| B's rock (iso) | detected | **0.3.1** | 0.00 | 1.9 s | 0.00 | 0.36/0.40/0.42/0.50/0.56 | 0.43 (0.84 / 0.21) | 0.95 | 0.0 |
| B's rock (iso) | sep_class | 0.3.0 | 0.36 | 48.0 s | 0.10 | 0.52/0.55/0.56/0.60/0.65 | 0.53 (0.91 / 0.32) | 1.00 | 0.0 |
| B's rock (iso) | sep_class | **0.3.1** | 0.00 | 1.9 s | 0.00 | 0.52/0.55/0.56/0.63/0.67 | 0.53 (0.91 / 0.32) | 1.00 | 0.0 |
| Rock played live (iso, held out) | detected | 0.3.0 | 0.00 | 3.8 s | 0.01 | 0.29/0.34/0.41/0.53/0.72 | 0.78 (0.91 / 0.30) | 0.88 | 0.2 |
| Rock played live (iso, held out) | detected | **0.3.1** | 0.00 | 1.7 s | 0.00 | 0.29/0.34/0.41/0.53/0.72 | 0.78 (0.91 / 0.30) | 0.88 | 0.2 |
| Rock played live (iso, held out) | sep_class | 0.3.0 | 0.00 | 3.6 s | 0.01 | 0.36/0.38/0.43/0.54/0.72 | 0.83 (1.00 / 0.20) | 0.99 | 0.1 |
| Rock played live (iso, held out) | sep_class | **0.3.1** | 0.00 | 1.6 s | 0.00 | 0.36/0.38/0.43/0.55/0.73 | 0.83 (1.00 / 0.20) | 0.99 | 0.1 |
| E-GMD (fade) | detected | 0.3.0 | 0.16 | 7.0 s | 0.04 | 0.67/0.71/0.75/0.83/0.83 | 0.44 (0.54 / 0.35) | 0.46 | 0.4 |
| E-GMD (fade) | detected | **0.3.1** | 0.00 | 2.1 s | 0.00 | 0.54/0.58/0.62/0.71/0.71 | 0.44 (0.54 / 0.35) | 0.46 | 0.4 |
| E-GMD (fade) | sep_class | 0.3.0 | 0.00 | 2.1 s | 0.00 | 0.74/0.78/0.81/0.89/0.89 | 0.50 (0.82 / 0.15) | 0.75 | 0.5 |
| E-GMD (fade) | sep_class | **0.3.1** | 0.00 | 2.1 s | 0.00 | 0.67/0.70/0.74/0.85/0.89 | 0.50 (0.82 / 0.15) | 0.75 | 0.5 |
| Slakh test split (fade) | detected | 0.3.0 | 0.00 | 1.9 s | 0.00 | 0.47/0.50/0.50/0.50/0.61 | 0.26 (0.23 / 0.33) | 0.53 | 0.6 |
| Slakh test split (fade) | detected | **0.3.1** | 0.00 | 1.7 s | 0.00 | 0.47/0.50/0.50/0.50/0.61 | 0.26 (0.23 / 0.33) | 0.53 | 0.6 |
| Slakh test split (fade) | sep_class | 0.3.0 | 0.16 | 9.6 s | 0.01 | 0.49/0.52/0.57/0.64/0.73 | 0.48 (0.61 / 0.12) | 0.93 | 0.2 |
| Slakh test split (fade) | sep_class | **0.3.1** | 0.00 | 2.3 s | 0.00 | 0.42/0.45/0.49/0.57/0.66 | 0.48 (0.61 / 0.12) | 0.93 | 0.2 |
| RWC-P (no ends) | detected | 0.3.0 | 0.09 | 14.8 s | - | no ends | 0.55 (0.62 / 0.19) | 0.76 | 0.0 |
| RWC-P (no ends) | detected | **0.3.1** | 0.00 | 1.8 s | - | no ends | 0.55 (0.62 / 0.19) | 0.76 | 0.0 |
| RWC-P (no ends) | sep_class | 0.3.0 | 0.13 | 7.4 s | - | no ends | 0.73 (0.85 / 0.13) | 1.00 | 0.0 |
| RWC-P (no ends) | sep_class | **0.3.1** | 0.00 | 1.9 s | - | no ends | 0.73 (0.85 / 0.13) | 1.00 | 0.0 |
| tier_a_ring (exact) | detected | 0.3.0 | 0.00 | 2.1 s | 0.00 | 0.05/0.10/0.19/0.33/0.48 | 1.00 (1.00 / 1.00) | 0.91 | 0.6 |
| tier_a_ring (exact) | detected | **0.3.1** | 0.00 | 2.1 s | 0.00 | 0.05/0.10/0.19/0.33/0.48 | 1.00 (1.00 / 1.00) | 0.91 | 0.6 |

Minutes and crash holds: rock 25.0 and 423, rock played live 25.0 and 184, E-GMD 19.2 and
54, Slakh 32.0 and 141, RWC-P 22.5 and 180, tier_a_ring 1.8 and 21.

- **No ring reaches 4 s on any set, and no crash ends over 1 s late.** On B's rock, ends
  within 100 ms go from 0.46 to 0.56 (detected).
- **Recall, precision and ride holds per minute are unchanged everywhere.**
- **E-GMD, detected:** 3 of 24 matched ends are lost.
  - Two are in `egmd07_lim`, where a ride pattern holds the band so the fade truth runs
    6.8 to 7.0 s.
  - One is a real early end: in `egmd07`, the crash at 6.32 s is choked at 1.58 s and plateau
    ends it at 0.98 s (-606 ms).
  - On `sep_class`, 2 of 27 ends come 30 and 55 ms early (plateau shortly before a choke or
    fade).
- **Slakh test split, sep_class:** the loss is all in the 7 songs whose drum part plays hand
  percussion that the truth leaves out: tambourine, shaker, clap (`left_out_drum_notes` in
  `case.json`). It holds the band, so the truth's own fade does not come. In Track01986,
  40 tambourine and shaker notes sound in the 3 s after each crash, and the band sits 16 to
  18 dB under the crash's peak for 5 s; the fade truth gives 2.5 to 6.9 s. In the 10 songs
  without it, ends equal 0.3.0's (0.46/0.51/0.51/0.65/0.73). `detected` is unchanged.
- **Rock played live (held out)** does not change, except that the longest ring goes from
  3.8 s to 1.7 s.

The truth bound on B's sets (ends within 5/10/20/50/100 ms, detected | sep_class):

| Set | Truth | 0.3.0 | 0.3.1 |
|---|---|---|---|
| B's rock | iso | 0.30/0.33/0.34/0.40/0.46 \| 0.52/0.55/0.56/0.60/0.65 | 0.36/0.40/0.42/0.50/0.56 \| 0.52/0.55/0.56/0.63/0.67 |
| B's rock | sample | 0.45/0.51/0.56/0.60/0.63 \| 0.64/0.67/0.71/0.74/0.76 | 0.44/0.49/0.53/0.57/0.64 \| 0.58/0.61/0.64/0.67/0.71 |
| B's rock | none (fade alone) | 0.47/0.54/0.59/0.62/0.66 \| 0.66/0.69/0.73/0.76/0.78 | 0.44/0.49/0.53/0.57/0.64 \| 0.58/0.61/0.64/0.67/0.71 |
| Rock played live | iso | 0.29/0.34/0.41/0.53/0.72 \| 0.36/0.38/0.43/0.54/0.72 | 0.29/0.34/0.41/0.53/0.72 \| 0.36/0.38/0.43/0.55/0.73 |
| Rock played live | sample | 0.48/0.57/0.63/0.77/0.85 \| 0.54/0.60/0.64/0.76/0.86 | 0.48/0.57/0.64/0.77/0.85 \| 0.54/0.59/0.64/0.76/0.86 |
| Rock played live | none | 0.48/0.57/0.63/0.77/0.85 \| 0.54/0.60/0.64/0.76/0.86 | 0.48/0.57/0.64/0.77/0.85 \| 0.54/0.59/0.64/0.76/0.86 |

Against the fade truth alone, 0.3.0 looks better on rock, because that truth rings 48 s
along with 0.3.0. The bound is what makes the ends comparable.

### The cap

No estimated ring reaches 4 s (the longest is 2.3 s), so the cap changes nothing measured. It
would cost only true rings over 4 s. The bounded truths have none (the longest is 1.94 s).
The fade truths of E-GMD and Slakh do (7.4 % and 5.0 % of crash holds), but there other
pieces hold the band. The cap is in seconds, not beats, because a ring's length belongs to the
cymbal, not the tempo: 8 beats is 2.4 s at 200 BPM and 8 s at 60 BPM.

### Spot checks

The full pipeline on the mix: the default, against the default with 0.3.0's end rules (a
profile in the spot directory, not committed). Both runs use the same separations (hard-link
copies of track B's and my work dirs). Each ring's rule was recomputed offline and equals the
chart's length. "Alone" is the crash note rendered alone (iso bound).

| Song, crash | 0.3.0 ring | 0.3.1 ring | Alone | Holds (easy/normal/hard/expert), 0.3.0 → 0.3.1 |
|---|---|---|---|---|
| Live With Me, 15.29 s | 15.24 s (next crash) | 0.48 s (re-strike one beat later) | 1.17 s | expert only: 15.24 → 0.47 s |
| Ramble On, 14.59 s | 45.41 s (choke) | 0.41 s (plateau) | 0.90 s | 45.35 → 0.43 s in every tier |
| Ramble On.2, 10.60 s | 48.00 s (next crash) | 1.00 s (plateau) | 1.23 s | normal/hard/expert 48.00 → 1.05 s; easy a tap |
| RWC_P096, 15.76 s | 7.38 s (next crash) | 0.53 s (plateau) | - | not charted in either |
| RWC_P096, 23.14 s | 14.76 s (next crash) | 0.53 s (plateau) | - | normal 14.76 s → a tap; hard/expert 14.76 → 0.57 s |
| RWC_P037, 7.51 s | 1.03 s (fade) | 1.03 s (fade) | - | 0.99 s in every tier, unchanged |
| Dream On (3), 16.0 s accent | 1.41 s (fade) | 1.01 s (plateau) | 1.15 s | 1.50 s → easy/normal a tap, hard/expert 0.94 s |

- **Live With Me's expert chart has its cymbal lane back:** 129 cymbal notes instead of 28
  (496 notes instead of 395).
- **Dream On's accent is the cost.** Its ring ends where the band has fallen 19 dB and holds
  for 0.25 s before the next crash. Alone it lasts 1.15 s; 0.3.0 was 0.26 s late, 0.3.1 is
  0.14 s early. 1.01 s is under easy and normal's 1.5 beats at 80 BPM (1.125 s), so those
  tiers lose the hold.

Every chart validates. Charts and logs: `shared/cache/track_e/v31/spot2/`.

### What is left (version 3.1)

- **The re-strike's rise-minus-decay threshold** (1.5 dB) has a thin margin on Slakh's ride
  taps. A crash/ride class per hit (next) replaces it: a ring then ends at the next crash.
- **Plateau ends early before a choke.** It ends a ring that sinks into a floor and then is
  choked (E-GMD `egmd07`: -606 ms). A choke after the plateau could take precedence, but
  no other set has a case.
- **The fade truth of E-GMD and Slakh** has no bound. Excluding hand percussion left out of
  Slakh's truth would need the notes rendered without it.

### Reproducing (version 3.1)

```
python scripts/track_e/crash_iso.py tier_b_rock tier_b_rock_live
python scripts/track_e/ring_bench.py --dataset <set> --work <work dir> --settings '{}' \
  [--truth-bound iso|sample|none] --out <file>
python scripts/track_e/ring_bench.py ... \
  --settings '{"plateau": null, "max_ms": null, "crash": {"restrike_db": null}}'   # 0.3.0's ends
python scripts/track_e/calibrate_ring.py --work shared/cache/track_e/work_ring
```

Work dirs: B's rock `shared/cache/track_e/v3/work_rock_sep`; rock played live
`shared/cache/track_e/work_rock_live`; E-GMD `v3/work_egmd`; Slakh `v3/work_slakh_test_sep`;
RWC-P `v3/work_rwc_p`; tier_a_ring `shared/cache/track_e/work_ring`. Result files:
`shared/results/E/ring_v31/3e66879/<set>__{v030,v031}[__truth_{sample,none}].json`. The
end-bias calibration is unchanged (+35.079 ms over 15 ends, not removed).
`shared/results/E/ring_v31/superseded_8b15877/` holds a first try, superseded before it was
sent: there, room was measured with the new ends and restrike had no rise-minus-decay cue.

## Version 4: every cymbal hit named crash or ride (`m2m.ring` 0.4.0)

Request (coordinator, after main 4b49045 merged 0.3.1): E20's crash/ride name for every cymbal
hit, ridden crashes included, which also ends 0.3.1's 1.5 dB re-strike margin. Send the spec
diff for the field and an I9 check that a `drums.ride.*` chart's events are named `ride`. Then
the Dream On clip `3_crash_holds_ride_taps.flac` with `split_ride_lane`. Also fix track H's
finding: split hold metrics match a drums chart's holds to bass sustains only, so crash holds
count as spill.

### The names

`m2m.ring` 0.4.0 names each cymbal hit (step 3 of its docstring):
- **crash**, if it has 0.3's crash votes (three of four: decay, room, a kick, alone), or if it
  **sustains**:
  - it falls at most 4 dB in the 100 ms after its peak (7 dB with a kick under it);
  - its band stays at least 1.5 dB over the level just before it (rise minus decay);
  - and it falls at most 10 dB in 200 ms (a ride's ping keeps falling).
  A crash ridden like a ride has no room and is not alone, but it sustains.
- **ride** otherwise. A ride is a tap (the human: "Long notes, ride stays").

A crash named by sustain alone **holds only with two of the four votes** (`hold_votes`). With
one vote (its decay; no kick, no room, not alone) it is a crash and a tap.

A crash's ring ends at the next hit named crash, so a crash struck again ends it. 0.3.1's
re-strike rule is off (`restrike_db: null`), and with it the 1.5 dB margin on Slakh's ride
taps.

The sustain cues were read off all five sets, rock played live included: no set is held out
in this version.

Where the names go:
- The lattice stats: `35_lattice/lattice.json` → `ring` → `cymbal` = {event id: `crash` |
  `ride`}. `m2m.split.cymbal_labels` reads them there (track C's `ride_lane`).
- The event field `cymbal`, once the contract has it (the diff below). Until then the events
  carry no field.

Settings for the earlier behaviour:
- 0.3.1: `{"crash": {"sustain_db": null, "restrike_db": 5.0}}`.
- 0.3.0: `{"plateau": null, "max_ms": null, "crash": {"sustain_db": null}}`.

Tried and dropped:
- **The sustain branch without `hold_votes`** (3ebed05, not sent). Rides that sustain were
  named crashes and held. Detected, E-GMD: crash hold precision 0.30, ride holds 2.4 per
  minute. RWC-P: precision 0.58. Of the one-vote crashes by sustain that rang 0.5 s or more,
  hits that are no crash outnumber true crashes on every set but B's rock: rock played live
  6 rides and no crash; E-GMD 18 rides and no crash; Slakh 3 rides, 6 unpaired, no crash;
  RWC-P 1 ride, 5 unpaired, 2 crashes; B's rock 1 crash and nothing else (detected). With `hold_votes`: E-GMD 0.48 and 0.6 per minute; B's rock's crash hold recall
  goes from 0.83 to 0.76.
- **Two votes as a condition of the name itself.** The names lose ridden crashes. sep_class,
  crash recall in a run: B's rock 0.85 → 0.59, Slakh 0.39 → 0.09. So the name keeps the
  sustain branch; only the hold needs the votes.

### Results: the names, per hit

Ring bench at fa09d22, 0.3.1 (`{"crash": {"sustain_db": null, "restrike_db": 5.0}}`: a crash by
votes, every other hit a ride) against 0.4.0's defaults, same code and truth. True crash and
ride hits paired one to one with an estimated cymbal hit within 50 ms. Accents: at most two
other truth cymbal hits within 1 s either side. Runs: more.

| Set | Variant | Rule | Crash recall | Accents / in a run | Crash precision | Ride recall | Ride precision | True crashes (accents/runs) / rides |
|---|---|---|---|---|---|---|---|---|
| B's rock | detected | 0.3.1 | 0.47 | 0.95 / 0.23 | 1.00 | 1.00 | 0.77 | 393 (131/262) / 719 |
| B's rock | detected | **0.4.0** | 0.90 | 0.96 / 0.87 | 1.00 | 1.00 | 0.95 | |
| B's rock | sep_class | 0.3.1 | 0.47 | 0.89 / 0.27 | 1.00 | 1.00 | 0.77 | 477 (152/325) / 838 |
| B's rock | sep_class | **0.4.0** | 0.86 | 0.89 / 0.85 | 1.00 | 1.00 | 0.93 | |
| Rock played live | detected | 0.3.1 | 0.87 | 0.94 / 0.48 | 0.96 | 0.99 | 0.98 | 165 (140/25) / 897 |
| Rock played live | detected | **0.4.0** | 0.99 | 0.99 / 1.00 | 0.88 | 0.98 | 1.00 | |
| Rock played live | sep_class | 0.3.1 | 0.82 | 1.00 / 0.19 | 0.99 | 1.00 | 0.97 | 188 (146/42) / 971 |
| Rock played live | sep_class | **0.4.0** | 0.99 | 1.00 / 0.95 | 0.85 | 0.97 | 1.00 | |
| E-GMD | detected | 0.3.1 | 0.59 | 0.83 / 0.39 | 0.77 | 0.99 | 0.99 | 41 (18/23) / 1167 |
| E-GMD | detected | **0.4.0** | 0.78 | 0.83 / 0.74 | 0.39 | 0.96 | 0.99 | |
| E-GMD | sep_class | 0.3.1 | 0.41 | 0.57 / 0.15 | 0.75 | 0.99 | 0.97 | 66 (40/26) / 1414 |
| E-GMD | sep_class | **0.4.0** | 0.62 | 0.57 / 0.69 | 0.32 | 0.94 | 0.98 | |
| Slakh test split | detected | 0.3.1 | 0.32 | 0.26 / 0.50 | 0.65 | 0.96 | 0.86 | 114 (88/26) / 501 |
| Slakh test split | detected | **0.4.0** | 0.36 | 0.30 / 0.58 | 0.61 | 0.95 | 0.87 | |
| Slakh test split | sep_class | 0.3.1 | 0.26 | 0.48 / 0.04 | 0.93 | 0.99 | 0.84 | 259 (132/127) / 1000 |
| Slakh test split | sep_class | **0.4.0** | 0.45 | 0.50 / 0.39 | 0.66 | 0.94 | 0.87 | |
| RWC-P | detected | 0.3.1 | 0.72 | 0.81 / 0.26 | 1.00 | 1.00 | 0.88 | 138 (115/23) / 294 |
| RWC-P | detected | **0.4.0** | 0.88 | 0.92 / 0.70 | 0.95 | 0.98 | 0.95 | |
| RWC-P | sep_class | 0.3.1 | 0.73 | 0.85 / 0.13 | 1.00 | 1.00 | 0.90 | 180 (149/31) / 437 |
| RWC-P | sep_class | **0.4.0** | 0.86 | 0.88 / 0.74 | 0.85 | 0.94 | 0.94 | |
| tier_a_ring | sep_class | 0.3.1 | 0.67 | 0.93 / 0.00 | 1.00 | 1.00 | 0.90 | 21 (15/6) / 66 |
| tier_a_ring | sep_class | **0.4.0** | 0.86 | 1.00 / 0.50 | 0.82 | 0.94 | 0.95 | |

- **Crashes in a run are found:** detected, 0.23 → 0.87 on B's rock, 0.48 → 1.00 on rock
  played live, 0.26 → 0.70 on RWC-P, 0.39 → 0.74 on E-GMD.
- **Ride recall stays 0.94 or more everywhere.**
- **E-GMD's crash precision falls to 0.39 (detected).** It has 1167 ride hits against
  41 crashes, so a 2 % error on rides is most of the named crashes. Most of them do not hold
  (the holds below).
- **Slakh stays weak** (crash recall 0.36 detected), as in every version. I have not found
  why.
- **tier_a_ring, detected** pairs one true ride hit, so its names are not in the table. Its
  synthetic ride (1.4 s decay) sustains like a crash, so the names there say little about real
  rides, which fall 10 to 20 dB in 100 ms.

### Results: the crash holds

Same runs, scored as in version 3.1 (crash rings; B's sets bounded by the crash note alone).

| Set (truth) | Variant | Rule | Crash hold recall (accents / in a run) | Precision | Ends within 5/10/20/50/100 ms | Ends > 1 s late | Longest | Ride / hi-hat / all other holds per min |
|---|---|---|---|---|---|---|---|---|
| B's rock (iso) | detected | 0.3.1 | 0.43 (0.84 / 0.21) | 0.95 | 0.36/0.40/0.42/0.50/0.56 | 0.00 | 1.9 s | 0.0 / 0.2 / 0.4 |
| B's rock (iso) | detected | **0.4.0** | 0.76 (0.85 / 0.71) | 0.97 | 0.51/0.57/0.58/0.63/0.68 | 0.00 | 1.9 s | 0.0 / 0.2 / 0.4 |
| B's rock (iso) | sep_class | 0.3.1 | 0.53 (0.91 / 0.32) | 1.00 | 0.52/0.55/0.56/0.63/0.67 | 0.00 | 1.9 s | 0.0 / 0.0 / 0.0 |
| B's rock (iso) | sep_class | **0.4.0** | 0.75 (0.91 / 0.66) | 0.99 | 0.61/0.63/0.64/0.69/0.74 | 0.00 | 1.9 s | 0.1 / 0.0 / 0.1 |
| Rock played live (iso) | detected | 0.3.1 | 0.78 (0.91 / 0.30) | 0.88 | 0.29/0.34/0.41/0.53/0.72 | 0.00 | 1.7 s | 0.2 / 0.1 / 0.8 |
| Rock played live (iso) | detected | **0.4.0** | 0.88 (0.96 / 0.57) | 0.88 | 0.29/0.34/0.41/0.53/0.70 | 0.00 | 1.6 s | 0.4 / 0.1 / 0.9 |
| Rock played live (iso) | sep_class | 0.3.1 | 0.83 (1.00 / 0.20) | 0.99 | 0.36/0.38/0.43/0.55/0.73 | 0.00 | 1.6 s | 0.1 / 0.0 / 0.1 |
| Rock played live (iso) | sep_class | **0.4.0** | 0.90 (1.00 / 0.55) | 0.95 | 0.37/0.40/0.46/0.57/0.73 | 0.00 | 1.6 s | 0.4 / 0.0 / 0.4 |
| E-GMD (fade) | detected | 0.3.1 | 0.44 (0.54 / 0.35) | 0.46 | 0.54/0.58/0.62/0.71/0.71 | 0.00 | 2.1 s | 0.4 / 0.9 / 1.5 |
| E-GMD (fade) | detected | **0.4.0** | 0.57 (0.54 / 0.62) | 0.48 | 0.55/0.58/0.61/0.71/0.74 | 0.00 | 2.1 s | 0.6 / 0.9 / 1.7 |
| E-GMD (fade) | sep_class | 0.3.1 | 0.50 (0.82 / 0.15) | 0.75 | 0.67/0.70/0.74/0.85/0.89 | 0.00 | 2.1 s | 0.5 / 0.0 / 0.5 |
| E-GMD (fade) | sep_class | **0.4.0** | 0.69 (0.82 / 0.54) | 0.66 | 0.62/0.65/0.68/0.76/0.78 | 0.00 | 2.1 s | 1.0 / 0.0 / 1.0 |
| Slakh test split (fade) | detected | 0.3.1 | 0.26 (0.23 / 0.33) | 0.53 | 0.47/0.50/0.50/0.50/0.61 | 0.00 | 1.7 s | 0.6 / 0.2 / 1.0 |
| Slakh test split (fade) | detected | **0.4.0** | 0.28 (0.25 / 0.35) | 0.47 | 0.44/0.46/0.46/0.51/0.62 | 0.00 | 1.7 s | 0.7 / 0.3 / 1.4 |
| Slakh test split (fade) | sep_class | 0.3.1 | 0.48 (0.61 / 0.12) | 0.93 | 0.42/0.45/0.49/0.57/0.66 | 0.00 | 2.3 s | 0.2 / 0.0 / 0.2 |
| Slakh test split (fade) | sep_class | **0.4.0** | 0.55 (0.64 / 0.30) | 0.92 | 0.42/0.44/0.48/0.57/0.65 | 0.00 | 2.3 s | 0.2 / 0.0 / 0.2 |
| RWC-P (no ends) | detected | 0.3.1 | 0.55 (0.62 / 0.19) | 0.76 | no ends | - | 1.8 s | 0.0 / 1.0 / 1.4 |
| RWC-P (no ends) | detected | **0.4.0** | 0.67 (0.70 / 0.52) | 0.63 | no ends | - | 1.8 s | 0.2 / 1.9 / 3.1 |
| RWC-P (no ends) | sep_class | 0.3.1 | 0.73 (0.85 / 0.13) | 1.00 | no ends | - | 1.9 s | 0.0 / 0.0 / 0.0 |
| RWC-P (no ends) | sep_class | **0.4.0** | 0.83 (0.88 / 0.58) | 0.96 | no ends | - | 1.9 s | 0.3 / 0.0 / 0.3 |
| tier_a_ring (exact) | detected | 0.3.1 | 1.00 (1.00 / 1.00) | 0.91 | 0.05/0.10/0.19/0.33/0.48 | 0.00 | 2.1 s | 0.6 / 0.6 / 1.1 |
| tier_a_ring (exact) | detected | **0.4.0** | 1.00 (1.00 / 1.00) | 0.91 | 0.05/0.10/0.19/0.33/0.48 | 0.00 | 2.1 s | 0.6 / 0.6 / 1.1 |
| tier_a_ring (exact) | sep_class | 0.3.1 | 0.67 (0.93 / 0.00) | 1.00 | 0.00/0.00/0.14/0.43/0.50 | 0.00 | 2.1 s | 0.0 / 0.0 / 0.0 |
| tier_a_ring (exact) | sep_class | **0.4.0** | 0.76 (1.00 / 0.17) | 1.00 | 0.00/0.00/0.12/0.38/0.50 | 0.00 | 2.1 s | 0.0 / 0.0 / 0.0 |

No estimated length reaches 4 s on any set, as in 0.3.1.

- **Crash holds in a run, detected:** 0.21 → 0.71 on B's rock, 0.30 → 0.57 on rock played
  live, 0.35 → 0.62 on E-GMD, 0.19 → 0.52 on RWC-P. Accents do not change.
- **B's rock's ends improve:** within 100 ms 0.56 → 0.68 (detected), 0.67 → 0.74
  (sep_class). A ridden crash's ring now ends at the next crash.
- **RWC-P pays the most:** crash hold precision 0.76 → 0.63 (detected), and hi-hat holds go
  from 1.0 to 1.9 per minute. These are hits the drum detector calls cymbals at a true
  hi-hat; 0.4.0 names more of them crashes.
- **E-GMD, sep_class:** precision 0.75 → 0.66, with ride holds 0.5 → 1.0 per minute. Ends
  within 100 ms fall 0.89 → 0.78. A ride hit named crash ends the ring before it, which would
  explain the ends, but I have not checked which rings end earlier.
- **Slakh, detected:** precision 0.53 → 0.47, the cost of 0.4 hold per minute.
- **Ride holds stay at 1.0 per minute or fewer everywhere.**

### Dream On, clip 3

The full pipeline on the mix of Dream On (B's render `356dd782d0a4`, "Dream On (3)", 80 BPM),
with the default and with track C's `split_ride_lane` (rule 11 of split_v1: the ride on the
hi-hat's lane, a crash on the cymbal's). It is the same window as clips 1 and 2 (15.5 to
25.5 s, looped twice). Both runs share a copy of version 3's work dir; only the lattice and the
selection are recomputed.

In `shared/cache/ear_check/2026-12-11/ridden_crash/`:
- `3_crash_holds_ride_taps.flac`: expert drums with `split_ride_lane`, music left and clicks
  right (`m2m audition --mode split`; a tone through each hold);
- `charts/split_ride_lane/` (the chart and its validation, valid) and
  `charts/split_ride_lane.yaml`.

What the window holds (expert drums):
- **7 crash holds on the cymbal lane**: the accent at 16.0 s and the 6 crashes of the pattern
  at 17.5, 19.0, 20.5, 22.0, 23.5 and 25.0 s. They last 1.50 s and 1.31 s alternately, each to
  the next crash.
- **19 ride taps on the hi-hat lane**, three between each pair of crashes and one after the
  last. None is absorbed by a hold.
- 47 notes in the window. Clip 2 has 28 and clip 1 has 44.

Over the whole song, the lattice names 20 crashes and 103 rides:
- expert drums holds all 20 crashes, the longest 1.50 s;
- no ride hit is a hold;
- `split_ride_lane` keeps 95 ride taps at expert, the default 62. The default absorbs the rest
  into the crash holds.

**With 0.4.0, the default without `ride_lane` sounds like clip 2.** It holds the crash pattern
and absorbs the ride taps under each hold: in the window, 7 crash holds, no ride tap and 28
notes. The human asked for "Long notes, ride stays", which only `split_ride_lane` gives. The
choice of the default is not mine (track C's rule 11, the coordinator).

### Track H's finding: crash holds in the split hold metrics

`splitmetrics.hold_scores` matched a drums chart's holds to the bass part's sustains alone,
and `chartmetrics.sound_family` put every drum class in the bass family. bench/BENCHMARK.md
(`part_hold_*`) matches a drums chart's cymbal holds to the drum part's crash rings and its
hi-hat holds to its ringing open hi-hats. So since the default holds crashes, every crash hold
was scored against the bass part.

The fix:
- **`chartmetrics.sound_family`:** a cymbal's or hi-hat's length is a drum sound
  (`DRUM_RING_CLASSES`, family `drums`). A kick's stays a bass sound.
- **`splitmetrics.hold_scores`:** a drums chart's sustains are the bass part's plus the drum
  part's rings, each hold matched within its own family.
- **Unscored holds:** a truth that measures no drum ring cannot judge a cymbal or hi-hat hold.
  This is every Tier B truth; only tier_a_ring gives cymbals a length.
  - `chartmetrics.scored_families` and `hold_rows(scored=...)` leave those holds out of
    precision and spill.
  - A row's `holds_unscored` counts them, and `pooled_holds` reports `n_holds_unscored`.
  - Whole-song charts follow the same rule. The default's whole-song charts hold kicks only.

Test: `tests/test_split.py::test_a_drum_charts_crash_holds_match_the_drum_parts_rings`:
- with no ring in the truth, the crash hold is unscored, and the kick holds keep precision 1.0
  and spill under 1 %;
- with the ring in the truth, the crash hold matches it and recall gains that one sound;
- with a ring that ends a beat early, the hold misses and spills;
- the ring given to the bass part instead does not match the crash hold.

On HEAD's code, the test fails at its first check.

Dream On's charts against B's truth, before and after (drums, `split_ride_lane`; the default
gives the same):

| Tier | Code | Holds | Unscored | Precision 5/10/20/50 ms | Recall 50 ms | Spill |
|---|---|---|---|---|---|---|
| easy | before | 10 | - | 0.00/0.00/0.20/0.30 | - | 0.06 |
| easy | after | 10 | 10 | - | - | - |
| expert | before | 20 | - | 0.00/0.00/0.20/0.25 | 0.18 | 0.14 |
| expert | after | 20 | 20 | - | 0.00 | - |

Before, the crash holds were credited with bass guitar notes that started near them: a quarter
of them matched one at 50 ms, and they matched 18 % of the bass notes. Spill stayed low only
because they overlapped the bass notes in time.

What the fix does not change: the drums chart's recall is still over the bass part's sustains,
here 28 bass guitar notes that no kick holds. The contract asks for this, because on track S's
808 set the 808s are the kicks' sounds.

### The contract diff (sent, not applied)

Two files, `git apply` from the repository root (both checked: `pytest spec
tests/test_timebase_port.py tests/test_track_e.py tests/test_split.py`, 102 passed;
`spec/example.chart.json` validates):
- `docs/tracks/E/cymbal-field-contract.diff`:
  - the event field `cymbal` (`crash` | `ride`) in the schema (and `src/m2m/schemas/`'s copy)
    and in FORMAT.md's events table;
  - I5: `cymbal` only on events of class `cymbal`;
  - I9: a `ride` piece chart's events, merged ones included, are named `ride` (a hit not named
    fails, because without a name it plays as a crash);
  - the same checks in `spec/validate_chart.py` and its port `src/m2m/validate.py`, with
    tests in `spec/test_validate_chart.py`.
- `docs/tracks/E/cymbal-field-lattice.diff`, to apply with it: the lattice copies each cymbal
  hit's name onto its event, and the lattice test checks the field.

The `piece` row's wording follows the field: a `ride` chart follows `cymbal` events named
rides, and a `cymbal` chart follows the other cymbal hits (crashes, and hits not named). I9
does not require a `cymbal` chart's hits to be crashes: without `ride_lane`, every cymbal hit
plays on the cymbal lane.

### What is left (version 4)

- **The default and `ride_lane`:** with 0.4.0 the default absorbs the ride taps under crash
  holds (clip 2). The human's "ride stays" needs `ride_lane` on.
- **Ride hits named crashes:** E-GMD (crash precision 0.39) and Slakh (0.61). `hold_votes`
  keeps most of them from holding.
- **Split benches cannot score crash holds on Tier B:** the truths have no ring ends. The ring
  bench's crash rings (B's iso bound, the fade truths) could be written as truth sustains for
  `m2m bench` if the coordinator wants `part_hold_*` on crash holds there.
- **tier_a_ring's truth could name its cymbals** once the field is in the contract; its
  synthetic ride, which sustains, would then need a real ride's fall.

### Reproducing (version 4)

```
python scripts/track_e/ring_bench.py --dataset <set> --work <work dir> --settings '{}' --out <file>
python scripts/track_e/ring_bench.py ... \
  --settings '{"crash": {"sustain_db": null, "restrike_db": 5.0}}'   # 0.3.1
python scripts/track_e/calibrate_ring.py --work shared/cache/track_e/work_ring
m2m run shared/datasets/tier_b_rock/356dd782d0a4/mix.flac --profile split_ride_lane \
  --work shared/cache/track_e/v4/ridden/work_dream --out shared/cache/track_e/v4/ridden/dream_split_ride_lane
m2m audition <out>/chart.json --tier drums.expert --mode split
```

Work dirs as in version 3.1. Result files:
`shared/results/E/ring_v40/fa09d22/<set>__{v031,v040}.json` (`.rows.json` beside them; names
in `crash.<variant>.names`). `shared/results/E/ring_v40/superseded_3ebed05/` holds the run
without `hold_votes`. The end-bias calibration is unchanged (+35.079 ms over 15 ends, not
removed). Dream On's runs and logs: `shared/cache/track_e/v4/ridden/`.

## Version 5: a held-out check of 0.4.0, crash holds scored on Tier B, tier_a_ring's names

Request (coordinator, after main 78c221c made `ride_lane` the default), in this order:
1. a held-out check of 0.4.0's sustain cues, on cymbal hits no version has tuned on, reported
   as rule 2 would (paired intervals against 0.3.1), saying plainly if the gain does not hold;
2. crash holds on Tier B in `m2m bench`: the ring bench's crash rings as truth sustains, so
   `part_hold_*` scores the default's crash holds;
3. rides named crashes (E-GMD crash precision 0.39, Slakh 0.61), only if they can be cut
   without losing ridden crashes on the held-out songs;
4. tier_a_ring: its cymbals named in the truth, with a ride that falls like a real one (10 to
   20 dB in 100 ms).

### 1. Held out, 0.4.0's gain does not hold on the default's own hits

**The verdict.** On the cymbal hits the default detects, 0.4.0's gain over 0.3.1 does not
exceed its 95 % interval on any held-out set, for names or for holds.
- **By rule 3, the held-out evidence alone would keep the simpler rule:** 0.3.1's names, with
  no sustain cues.
- **On true hits the gain holds on pop and electronic, not on rap.**
- **No guard loses beyond its interval anywhere.** Rap's crash precision comes closest.
- **The gain rests on the five sets the cues were read off, and on the human's ear (clip 3,
  Dream On, a song of B's rock).**

**What the cues never saw.** The cues were read off five sets in version 4: B's rock, rock
played live, E-GMD, the Slakh test split and RWC-P. The held-out sets are track B's GigaMIDI
renders `tier_b_pop`, `tier_b_electronic` and `tier_b_rap`: all 25 songs of each, a one-minute
excerpt per song.
- **Songs:** none shares a MIDI file (md5), a title or an artist with a song of the five sets.
  None is a Lakh MIDI, so none is a Slakh song.
- **Sounds, pop:** pop is rendered with the same two SoundFonts (Fluid R3 GM, GeneralUser GS)
  and the same standard drum kit as B's rock and rock played live. Its crash and ride samples
  are ones the cues were read off: pop holds out the songs, not the sounds.
- **Sounds, electronic and rap:** these use the SoundFonts' TR-808 or Electronic kit (track B's
  `KITS`), which no tuning set uses. They hold out both the songs and the cymbal sounds.
- **Hits, pop:** pop's `detected` hits are the default's own, from track B's separations of
  the default (`m_pop_sep_split`).
- **Hits, electronic and rap:** these ran on their true stems only (track B's oracle runs,
  `ring_bench.py --stems oracle`), so `detected` there is the drum detector on the true stem.
  Their separated runs were stopped for memory after 2 of 34 songs and then dropped (the
  coordinator: the heavy lock is better spent on track H). The default's own condition is
  measured on pop alone.

**Fixed before any held-out number was seen.**
- **Primary:** crash recall in a run, of the names and of the holds. The gain holds on a set if
  the 95 % percentile bootstrap interval over songs of 0.4.0 minus 0.3.1 lies above 0. There
  are 2000 resamples of songs, and both rules are scored on the same resample. A resample with
  no such hit is left out.
- **Guards:** crash precision, ride recall, crash hold precision, ride holds per minute and ends
  within 100 ms. A loss is real if its interval lies on the wrong side of 0.
- **Small sets:** a set with under 20 true crashes in a run is reported but cannot decide.
- **Rules compared:** both rules run with the same code, truth and hits (0.3.1:
  `{"crash": {"sustain_db": null, "restrike_db": 5.0}}`). Pieces come from the MIDI
  (`cymbal_pieces.py`), and the crash rings are bounded by the note alone (`crash_iso.py`), as
  on B's rock.

**The names.** Each cell reads 0.3.1 → 0.4.0 [95 % interval of the difference].
- **Hits:** `detected` is the default's hits on pop, and the detector on the true stem for
  electronic and rap. "True hits" is the truth's hits with the classes as the lattice sees
  them, on the separated stem for pop and on the true stem for electronic and rap.
- **Accents:** at most two other truth cymbal hits within 1 s either side. **Runs:** more than
  two.

| Set | Hits | True crashes (in a run) / rides | Crash recall in a run | Crash recall, accents | Crash precision | Ride recall | Ride precision |
|---|---|---|---|---|---|---|---|
| Pop | detected | 319 (230) / 323 | 0.29 → 0.57 [+0.00, +0.68] | 0.92 → 0.94 [+0.00, +0.05] | 0.99 → 0.98 [−0.03, +0.01] | 0.99 → 0.99 [−0.01, +0.00] | 0.65 → 0.75 [+0.00, +0.26] |
| Pop | true hits | 455 (328) / 399 | 0.05 → 0.36 [+0.08, +0.88] | 0.86 → 0.86 [+0.00, +0.00] | 0.98 → 0.98 [−0.03, +0.03] | 0.99 → 0.99 [−0.01, +0.00] | 0.55 → 0.63 [+0.01, +0.24] |
| Electronic | detected | 78 (43) / 248 | 0.88 → 0.95 [+0.00, +0.50] | 0.66 → 0.74 [+0.00, +0.23] | 0.98 → 0.99 [+0.00, +0.02] | 1.00 → 1.00 [+0.00, +0.00] | 0.94 → 0.96 [+0.00, +0.28] |
| Electronic | true hits | 257 (71) / 704 | 0.44 → 0.69 [+0.07, +0.76] | 0.39 → 0.40 [+0.00, +0.02] | 0.99 → 0.98 [−0.05, +0.01] | 1.00 → 1.00 [−0.01, +0.00] | 0.82 → 0.84 [+0.00, +0.06] |
| Rap | detected | 55 (23) / 327 | 0.04 → 0.09 [+0.00, +0.10] | 0.94 → 0.94 [+0.00, +0.00] | 1.00 → 0.94 [−0.31, +0.00] | 1.00 → 0.99 [−0.02, +0.00] | 0.93 → 0.93 [−0.00, +0.01] |
| Rap | true hits | 219 (134) / 614 | 0.01 → 0.16 [+0.00, +0.36] | 0.41 → 0.41 [+0.00, +0.00] | 0.95 → 0.85 [−0.31, +0.01] | 1.00 → 0.98 [−0.03, +0.00] | 0.77 → 0.79 [−0.01, +0.06] |

**The holds.** The default's crash holds, as in version 4's holds table.

| Set | Hits | Crash recall in a run | Crash recall, accents | Crash precision | Ends within 100 ms | Ends within 5/10/20/50/100 ms | Ride holds per min |
|---|---|---|---|---|---|---|---|
| Pop | detected | 0.26 → 0.32 [+0.00, +0.14] | 0.66 → 0.68 [+0.00, +0.04] | 0.96 → 0.94 [−0.08, +0.02] | 0.69 → 0.70 [−0.02, +0.06] | 0.26/0.33/0.47/0.61/0.69 → 0.29/0.35/0.48/0.63/0.70 | 0.08 → 0.08 |
| Pop | true hits | 0.06 → 0.21 [+0.04, +0.91] | 0.85 → 0.85 | 0.97 → 0.98 [+0.00, +0.02] | 0.62 → 0.66 [−0.01, +0.10] | 0.37/0.41/0.45/0.53/0.62 → 0.44/0.46/0.50/0.58/0.66 | 0.12 → 0.12 |
| Electronic | detected | 0.58 → 0.63 [+0.00, +0.21] | 0.12 → 0.13 [+0.00, +0.07] | 0.86 → 0.79 [−0.14, +0.02] | 0.83 → 0.83 [−0.01, +0.12] | 0.80/0.80/0.80/0.81/0.83 → 0.72/0.72/0.72/0.82/0.83 | 0.04 → 0.04 |
| Electronic | true hits | 0.48 → 0.71 [+0.06, +0.70] | 0.38 → 0.39 [+0.00, +0.02] | 0.99 → 0.99 [+0.00, +0.01] | 0.78 → 0.81 [−0.02, +0.08] | 0.67/0.67/0.67/0.74/0.78 → 0.72/0.72/0.72/0.78/0.81 | 0.04 → 0.04 |
| Rap | detected | 0.01 → 0.01 | 0.36 → 0.36 | 0.69 → 0.66 [−0.11, +0.00] | 0.55 → 0.55 | 0.55/0.55/0.55/0.55/0.55 → 0.55/0.55/0.55/0.55/0.55 | 0.00 → 0.08 [+0.00, +0.20] |
| Rap | true hits | 0.02 → 0.03 [+0.00, +0.05] | 0.42 → 0.42 | 0.95 → 0.93 [−0.10, +0.01] | 0.59 → 0.61 [+0.00, +0.09] | 0.59/0.59/0.59/0.59/0.59 → 0.61/0.61/0.61/0.61/0.61 | 0.08 → 0.08 |

The interval is given for ends within 100 ms, the pre-registered guard. A cell without an
interval did not change in any resample.

**Reading.**
- **Pop, the default's own hits:** crashes in a run named crash go 0.29 → 0.57, but the
  interval reaches +0.00. Held, they go 0.26 → 0.32. On B's rock, with the same sounds and the
  tuning songs, the same holds went 0.21 → 0.71 (version 4).
- **The lower bounds sit at exactly +0.00 because ridden crashes are rare and bunched:**
  - pop's 328 true crashes in a run are in 6 songs: one holds 149, the top three 88 %;
  - electronic's 71 are in 7 songs (top three 75 %), and rap's 134 in 4 (top three 93 %);
  - a resample that misses those songs moves nothing.
  
  Twenty-five songs decide little about ridden crashes. The intervals say the gain is unproven
  out of sample, not that it is absent. No point estimate of a primary goes against 0.4.0.
- **On the sets with new sounds:**
  - Electronic's gain on true hits holds: names 0.44 → 0.69, holds 0.48 → 0.71.
  - Rap's does not. Most of rap's crashes in a run stay named ride under both rules (0.01 →
    0.16), and 0.4.0 holds almost none of them.
  - Rap's crash precision moves against 0.4.0 (1.00 → 0.94 detected, 0.95 → 0.85 true hits),
    with intervals down to −0.31 that touch 0 without crossing. By the pre-registered rule
    that is no loss, but it is the closest to one.

### 2. Crash holds on Tier B (`truth.rings.json`, ebfc53c)

Tier B's truths give cymbals no length, so `part_hold_*` could not score a drum chart's crash
holds there. Version 4 marked them unscored rather than spill.

**The truth.** `scripts/track_e/ring_truth.py` writes `truth.rings.json` beside each case's
truth. It holds the ring bench's crash rings: `m2m.ring`'s fade and choke rules on the true
drum stem, bounded on B's renders by the crash note rendered alone (`crash_iso.py`).
- **What it lists:** each crash piece's hit, picked by sample and class. Where several events
  share a sample, it takes the one whose MIDI notes include a crash (49, 57, 55, 52). The entry
  holds the hit's `duration_samples` and its end rule.
- **What it records:** the truth's PCM hash, the `m2m.ring` version and the bound.
- **Where there is none:** a case with no true drum stem gets no file.

| Set | Cases | Crash rings written |
|---|---|---|
| B's rock | 25 | 423 |
| Rock played live | 25 | 184 |
| Pop | 25 | 375 |
| Electronic | 25 | 245 |
| Rap | 25 | 174 |
| Slakh test split | 32 | 141 |
| E-GMD | 32 | 54 |
| Slakh split | 20 | 197 |
| RWC-P | 30 | 0 (no true drum stem) |

The counts equal the ring bench's crash holds.

**How the split metrics use it.** `splitmetrics.with_ring_truth` merges the file into the
truth and marks it as measuring every drum ring.
- **Where the file exists:**
  - every family's holds are scored;
  - a drums chart's cymbal holds are matched to these crash rings;
  - a crash hold where no crash rings counts as a false hold, and an empty file makes every
    crash hold one.
- **Where it does not:** cymbal and hi-hat holds stay unscored (`holds_unscored`), never spill.
- **Errors:** a file made for other audio (PCM hash) or naming a non-cymbal event is an error.
- **Elsewhere:** `split_bench.py run` and `rescore` read it, and report per item how many rings
  they merged (`ring_truth`).
- **The test:** `test_ring_truth_beside_the_truth_scores_tier_bs_crash_holds`.
- **Rides:** `chartmetrics.truth_sustains` skips a truth cymbal hit named `ride`. A ride rings,
  but the human's "ride stays" makes it a tap.

**The default on Tier B, with and without it.** I ran `split_bench.py run --profile default
--variants flac` at b785358 on B's rock, rock played live, pop and the Slakh test split. These
are real copies of the work dirs, with their separations cached. I then rescored each result
with main 78c221c's code, which has no ring truth, on a copy. This is the drums chart at each
tier, before → after.
- **Holds:** the drums chart's holds (unscored in brackets).
- **Sustains:** the truth sustains a drums hold can match, at least the tier's minimum length:
  - before, the bass part's notes a kick hold starts;
  - after, those plus the crash rings.
- **Precision and recall:** onset within 5/10/20/50 ms, and end within max(100 ms, 20 %).

| Set | Tier | Holds (unscored) | Sustains | Precision 5/10/20/50 ms | Recall 5/10/20/50 ms | Coverage | Spill |
|---|---|---|---|---|---|---|---|
| B's rock | easy | 89 (88) → 89 (0) | 59 → 169 | 1.00/1.00/1.00/1.00 → 0.74/0.75/0.75/0.75 | 0.00/0.00/0.00/0.00 → 0.31/0.31/0.31/0.31 | 0.00 → 0.31 | 0.01 → 0.07 |
| B's rock | normal | 112 (111) → 112 (0) | 59 → 169 | 1.00/1.00/1.00/1.00 → 0.78/0.79/0.79/0.79 | 0.00/0.00/0.00/0.00 → 0.38/0.39/0.39/0.39 | 0.00 → 0.38 | 0.01 → 0.07 |
| B's rock | hard | 249 (243) → 249 (0) | 249 → 471 | 0.17/0.17/0.67/1.00 → 0.75/0.76/0.78/0.78 | 0.00/0.00/0.00/0.00 → 0.33/0.33/0.33/0.33 | 0.00 → 0.35 | 0.04 → 0.06 |
| B's rock | expert | 257 (251) → 257 (0) | 249 → 471 | 0.17/0.17/0.67/1.00 → 0.74/0.74/0.76/0.77 | 0.00/0.00/0.00/0.00 → 0.33/0.34/0.34/0.34 | 0.00 → 0.36 | 0.04 → 0.07 |
| Rock played live | easy | 41 (41) → 41 (0) | 184 → 287 | –/–/–/– → 0.54/0.61/0.61/0.61 | 0.00/0.00/0.00/0.00 → 0.06/0.07/0.07/0.07 | 0.00 → 0.07 | – → 0.14 |
| Rock played live | normal | 75 (75) → 75 (0) | 184 → 287 | –/–/–/– → 0.65/0.69/0.69/0.69 | 0.00/0.00/0.00/0.00 → 0.15/0.16/0.16/0.16 | 0.00 → 0.13 | – → 0.12 |
| Rock played live | hard | 123 (123) → 123 (0) | 354 → 500 | –/–/–/– → 0.58/0.63/0.67/0.67 | 0.00/0.00/0.00/0.00 → 0.11/0.13/0.13/0.13 | 0.00 → 0.17 | – → 0.09 |
| Rock played live | expert | 136 (136) → 136 (0) | 354 → 500 | –/–/–/– → 0.57/0.62/0.65/0.66 | 0.00/0.00/0.00/0.00 → 0.13/0.14/0.15/0.15 | 0.00 → 0.19 | – → 0.10 |
| Pop | easy | 26 (26) → 26 (0) | 323 → 384 | –/–/–/– → 0.88/0.88/0.88/0.88 | 0.00/0.00/0.00/0.00 → 0.04/0.04/0.04/0.04 | 0.00 → 0.03 | – → 0.06 |
| Pop | normal | 42 (42) → 42 (0) | 323 → 384 | –/–/–/– → 0.83/0.83/0.83/0.83 | 0.00/0.00/0.00/0.00 → 0.07/0.07/0.07/0.07 | 0.00 → 0.05 | – → 0.13 |
| Pop | hard | 85 (85) → 85 (0) | 428 → 550 | –/–/–/– → 0.81/0.81/0.81/0.81 | 0.00/0.00/0.00/0.00 → 0.10/0.10/0.10/0.10 | 0.00 → 0.09 | – → 0.11 |
| Pop | expert | 86 (86) → 86 (0) | 428 → 550 | –/–/–/– → 0.81/0.81/0.81/0.81 | 0.00/0.00/0.00/0.00 → 0.11/0.11/0.11/0.11 | 0.00 → 0.09 | – → 0.11 |
| Slakh test split | easy | 13 (13) → 13 (0) | 296 → 352 | –/–/–/– → 0.54/0.54/0.62/0.62 | 0.00/0.00/0.00/0.00 → 0.02/0.02/0.02/0.02 | 0.00 → 0.02 | – → 0.11 |
| Slakh test split | normal | 16 (16) → 16 (0) | 296 → 352 | –/–/–/– → 0.44/0.44/0.50/0.50 | 0.00/0.00/0.00/0.00 → 0.02/0.02/0.02/0.02 | 0.00 → 0.03 | – → 0.09 |
| Slakh test split | hard | 44 (44) → 44 (0) | 636 → 739 | –/–/–/– → 0.45/0.48/0.50/0.50 | 0.00/0.00/0.00/0.00 → 0.03/0.03/0.03/0.03 | 0.00 → 0.03 | – → 0.28 |
| Slakh test split | expert | 45 (45) → 45 (0) | 636 → 739 | –/–/–/– → 0.47/0.49/0.51/0.51 | 0.00/0.00/0.00/0.00 → 0.03/0.03/0.03/0.03 | 0.00 → 0.03 | – → 0.27 |

- **Before:** all but a handful of a drums chart's holds were unscored. The few scored ones
  were B's rock's kick holds: 1 at easy and normal, 6 at hard and expert.
- **After:** none is unscored. Every song of the four sets has a `truth.rings.json`.
- **Precision is almost all crash holds** (B's rock adds 6 kick holds at hard and expert). It
  is 0.74–0.79 on B's rock, 0.81–0.88 on pop, 0.54–0.69 on rock played live and 0.44–0.62 on
  the Slakh test split.
  - Precision barely moves from 5 to 50 ms, so the starts are right.
  - What fails is the end: the ring bench found about 0.68 of B's rock's crash holds ending
    within 100 ms (version 4).
- **Recall is low because it pools:** the denominator holds every bass note a kick hold could
  match (59–636 per tier) next to the crash rings (56–222), and the default holds a kick only
  over an 808.
- **Slakh's spill** rises to 0.27–0.28 at hard and expert: crash holds that outlast the ring
  or hold where no crash rings, as the ring bench's crash hold precision of 0.47 there showed.
- **Ends:** `bench/BENCHMARK.md` lists `part_hold_end_within_5ms` ... `100ms`, but at b785358
  neither `split_bench.py` nor `m2m.chartmetrics` computes them. That gap predates this work.
  The crash holds' ends at 5/10/20/50/100 ms are the ring bench's (section 1 and version 4).
- **`m2m bench`:** it computes no split-chart metrics (`m2m.bench`'s docstring), so
  `part_hold_*` exists only in `split_bench.py`, which is where the ring truth is read.

**BENCHMARK.md.** The `part_hold_*` row needs a sentence on this truth's source. The diff is
`docs/tracks/E/benchmark-ring-truth.diff`, sent and not applied.

### 3. Rides named crashes (`crash.name_votes`, off)

Version 4's false crash names are mostly hits named crash by sustain alone (under 3 votes,
most with one).
- **E-GMD:** 44 of 51 detected, 80 of 89 true hits.
- **Slakh test split:** 55 of 60 true hits.

`hold_votes: 2` already keeps them from holding, so they cost no holds. They put ride hits on
the crash lane.

`m2m.ring` now has `crash.name_votes`, default None (no change). A hit named crash by sustain
alone keeps the name only with that many votes, as `hold_votes` does for the hold. With 2 it
is named ride. Tried on the five tuning sets first; each cell is the default → `name_votes` 2,
paired over songs.

| Set | Hits | Crash precision | Crash recall in a run | Crash recall | Ride recall |
|---|---|---|---|---|---|
| B's rock | detected | 1.00 → 1.00 | 0.87 → 0.76 [−0.41, +0.00] | 0.90 → 0.83 [−0.23, +0.00] | 1.00 → 1.00 |
| B's rock | true hits | 1.00 → 0.99 [−0.01, +0.00] | 0.85 → 0.59 [−0.48, −0.01] | 0.86 → 0.69 [−0.31, −0.00] | 1.00 → 1.00 |
| Rock played live | detected | 0.88 → 0.95 [−0.00, +0.18] | 1.00 → 0.92 [−0.33, +0.00] | 0.99 → 0.98 [−0.04, +0.00] | 0.98 → 0.99 [+0.00, +0.03] |
| Rock played live | true hits | 0.85 → 0.93 [+0.00, +0.15] | 0.95 → 0.76 [−0.50, +0.00] | 0.99 → 0.95 [−0.11, +0.00] | 0.97 → 0.99 [+0.00, +0.04] |
| E-GMD | detected | 0.39 → 0.74 [+0.16, +0.54] | 0.74 → 0.70 [−0.13, +0.00] | 0.78 → 0.76 [−0.08, +0.00] | 0.96 → 0.99 [+0.02, +0.06] |
| E-GMD | true hits | 0.32 → 0.66 [+0.23, +0.46] | 0.69 → 0.62 [−0.17, +0.00] | 0.62 → 0.59 [−0.08, +0.00] | 0.94 → 0.99 [+0.03, +0.07] |
| Slakh test split | detected | 0.61 → 0.64 [−0.03, +0.06] | 0.58 → 0.54 [−0.14, +0.00] | 0.36 → 0.34 [−0.05, +0.00] | 0.95 → 0.96 [+0.00, +0.03] |
| Slakh test split | true hits | 0.66 → 0.91 [−0.03, +0.57] | 0.39 → 0.09 [−0.47, −0.03] | 0.45 → 0.30 [−0.28, −0.01] | 0.94 → 0.99 [+0.00, +0.13] |
| RWC-P | detected | 0.95 → 0.97 [−0.00, +0.05] | 0.70 → 0.70 | 0.88 → 0.87 [−0.05, +0.00] | 0.98 → 0.99 [+0.00, +0.02] |
| RWC-P | true hits | 0.85 → 0.95 [+0.01, +0.26] | 0.74 → 0.68 [−0.20, +0.00] | 0.86 → 0.84 [−0.03, +0.00] | 0.94 → 0.98 [+0.00, +0.09] |

- **What it gains:** E-GMD's crash precision doubles (0.39 → 0.74 detected).
- **What it costs:** ridden crashes, on the sets it was tuned on.
  - Named crash in a run on B's rock (true hits): 0.85 → 0.59.
  - On the Slakh test split: 0.39 → 0.09.
  - Both intervals lie below 0.
- **Holds:** unchanged on every set, since `hold_votes` already made these hits taps.
- **The verdict:** it fails the coordinator's condition on the tuning sets already, so it was
  not run on the held-out songs and the default is unchanged.
- **Why the cues cannot separate them:** the ride hits named crash and the ridden crashes named
  by sustain overlap in every cue measured (decay, rise, fall, the bands, room, run length).
  On E-GMD they differ mostly in the kick under them (0.14 of the false crashes against 0.91
  of the true ones). A kick is already a vote, and on the Slakh test split it separates
  nothing (0.02 against 0.23).

### 4. tier_a_ring 0.2.0 (b785358)

**The generator.** `m2m.synth_ring` 0.2.0 (`GENERATOR_VERSION`) changes two things.
- **The ride falls as a real one:** its envelope is 90 % ping (`ride_ping`, 30 ms), so it
  falls 11 to 17 dB in the 100 ms after its peak in eighths, about 15 dB alone. 0.1.0's fell
  3 to 5 dB, as a crash does, and `m2m.ring` named most of its hits crashes.
- **The truth names every cymbal hit** by its piece (the contract's `cymbal` field):
  - rock_120: 7 crash hits and 48 ride hits;
  - pop_96: 7 crash hits;
  - fast_160: 7 crash hits and 24 ride hits.

The test is `test_tier_a_ring_names_its_cymbals_and_its_ride_falls_as_a_real_one`. The
0.1.0 set is kept as `shared/datasets/tier_a_ring@0.1.0`.

**The set's runs.** I ran `m2m bench --profile long_ring` at b785358 (`work_ring_v2`). Then I
ran the ring bench, 0.3.1 against 0.4.0, on the same hits. Three songs, so no intervals:
21 true crashes (15 accents, 6 in a run) and 66 true rides paired with a cymbal hit.

| Hits | Rule | Crash recall (accents / in a run) | Crash precision | Ride recall | Ride precision | Crash holds: recall, precision | Ends within 5/10/20/50/100 ms |
|---|---|---|---|---|---|---|---|
| true, true stem | 0.3.1 | 0.67 (0.93 / 0.00) | 1.00 | 1.00 | 0.90 | 0.67, 1.00 | 0.00/0.00/0.00/0.36/0.43 |
| true, true stem | **0.4.0** | 1.00 (1.00 / 1.00) | 1.00 | 1.00 | 1.00 | 0.76, 1.00 | 0.00/0.00/0.00/0.31/0.44 |
| true, separated | 0.3.1 | 0.67 (0.93 / 0.00) | 1.00 | 1.00 | 0.90 | 0.67, 1.00 | 0.00/0.00/0.07/0.29/0.43 |
| true, separated | **0.4.0** | 1.00 (1.00 / 1.00) | 1.00 | 1.00 | 1.00 | 0.86, 1.00 | 0.00/0.00/0.06/0.28/0.44 |
| detected | 0.3.1 | 1.00 (1.00 / 1.00) | 1.00 | – | – | 1.00, 0.95 | 0.00/0.00/0.10/0.33/0.48 |
| detected | **0.4.0** | 1.00 (1.00 / 1.00) | 1.00 | – | – | 1.00, 0.95 | 0.00/0.00/0.10/0.33/0.48 |

- **With the ride falling as a real one, 0.4.0 names every true hit right,** the 6 crashes in a
  run included. 0.3.1 names those 6 crashes ride.
- **The default's detector calls 0.2.0's ride a hi-hat.**
  - In rock_120, the detected events within 50 ms of the 48 true ride hits are hi-hats (37) or
    nothing (8). No true hi-hat is played within 50 ms of a ride.
  - So `detected` has no ride hit to name, and the two rules agree there.
  - On B's rock, real rides come out as cymbals: detected ride recall is 1.00 over 719 rides
    (version 4).
  - So the synthetic ride now falls like a real one, but it does not sound like one to the
    detector.
- **The ends are as before:** within 100 ms for about 0.44, and none within 10 ms.

**The calibration** (`calibrate_ring.py`; `src/m2m/calibration/lattice.ring.json`).

| Calibration | Ends | Bias | MAD | Case medians | Spread |
|---|---|---|---|---|---|
| tier_a_ring 0.1.0, committed | 15 | +35.1 ms | 76.4 ms | rock_120 −52.8, fast_160 +27.0, pop_96 +111.5 | 164.3 ms |
| tier_a_ring 0.2.0, new | 19 | +87.3 ms | 52.3 ms | rock_120 +25.7, fast_160 +65.9, pop_96 +111.5 | 85.8 ms |

- **It is still unstable:** the spread between cases is far over `calibrate.STABLE_SPREAD_MS`
  (1 ms).
- **So nothing changes in the default:** `m2m.ring`'s `end_bias` stays off, and the bias is
  reported, not removed.
- **Where it moves:** the two songs with a ride moved (rock_120 and fast_160). pop_96 has no
  ride and did not move.

### What is left (version 5)

- **The default's sustain cues are unproven out of sample (section 1).** This is the
  coordinator's decision. Rule 3 on the held-out sets alone keeps 0.3.1's names; the tuning
  sets and the human's ear (clip 3) favour 0.4.0.
- **A decisive held-out test needs more songs with ridden crashes, and more separated ones.**
  Ridden crashes sit in 4 to 7 songs per set of 25.
- **Rides named crashes are not cut.** No cue measured here tells them from ridden crashes
  without losing the latter.
- **tier_a_ring's ride falls like a real one but is detected as a hi-hat,** so the set tests
  ride names on true hits only. Why the detector hears a hi-hat in it is not examined.

### Reproducing (version 5)

```sh
# 1. Held out: track B's work dirs; the pieces and iso bounds first (cymbal_pieces.py, crash_iso.py)
python scripts/track_e/ring_bench.py --dataset tier_b_pop --work <copy of shared/cache/track_b/m_pop_sep_split> \
  --stems bs_roformer_sw --settings '{}' --out R/tier_b_pop__sep__v040.json --dump R/tier_b_pop__sep__v040.rows.json
python scripts/track_e/ring_bench.py ... --settings '{"crash": {"sustain_db": null, "restrike_db": 5.0}}'  # v031
python scripts/track_e/ring_bench.py --dataset tier_b_electronic --work <track B's true-stem work> --stems oracle ...
# 2. Ring truth beside each Tier B case, then the split bench reads it
python scripts/track_e/ring_truth.py tier_b_rock tier_b_rock_live tier_b_pop tier_b_electronic tier_b_rap \
  tier_b_slakh_test_split tier_b_egmd_mix tier_b_slakh_split tier_b_rwc_p_split
python scripts/split_bench.py run --profile default --dataset shared/datasets/tier_b_rock --work <cp -a copy> \
  --variants flac --variant e5_default_ringtruth --results-track E
# 3. name_votes 2 against the default
python scripts/track_e/ring_bench.py ... --settings '{"crash": {"name_votes": 2}}'
# 4. tier_a_ring 0.2.0, its runs and the ring calibration
python -m m2m.synth_ring
m2m bench --profile long_ring --dataset shared/datasets/tier_a_ring --variants flac --track E \
  --variant long_ring_v2 --keep-work shared/cache/track_e/v5/work_ring_v2
python scripts/track_e/calibrate_ring.py --work shared/cache/track_e/v5/work_ring_v2
```

The paired intervals are `scripts/track_e/ring_paired.py RESULT_DIR DATASET TAG [--base v031]
[--new v040] --json OUT` (2000 resamples of songs, both runs on the same resample, seed
20261211). It reproduces the `__paired.json` files below exactly; for `name_votes`, `--base
v040 --new nv2`.

Result files:
- held out: `shared/results/E/ring_heldout/e6b4d79/<set>__<tag>__{v031,v040}.json`, with
  `.rows.json` and `__paired.json` beside them;
- `name_votes`: `shared/results/E/ring_namevotes/b785358/`;
- tier_a_ring 0.2.0: `shared/results/E/ring_v50/b785358/`;
- split benches: `shared/results/E/e5_default_ringtruth/20261211T{231404,232312,233416,235533}Z_b785358.split.json`
  (B's rock, rock played live, pop, Slakh test split). The same results rescored without ring
  truth (`split_bench.py rescore` from main 78c221c, on copies) are in
  `shared/cache/track_e/v5/split_without_ring_truth/`.

## Version 6: Clone Hero, a held-out test of 0.4.0 on real recordings (`tier_h_ch`)

Request (coordinator, after main merged version 5 and the human answered "Keep it, test more"):
0.4.0 and `ride_lane` stay in the default, `crash.name_votes` stays off.
- Test 0.3.1 against 0.4.0 on track H's Clone Hero set, as in version 5: real band
  recordings, true drum stems, and the charters' cymbal pads.
- First check, content-blind and per song, that the charts follow Rock Band's colours (yellow
  hi-hat, blue ride, green crash), and drop the songs that do not.
- Score on the true drum stem, then on mixes track H has already separated (no separation of
  my own).
- Match at 50 ms, and use the charts for names only, never for timing.
- Report hip hop and electronic apart.

### The verdict: the gain does not hold

On the deciding condition (the default's detected hits on the true stems, 19 songs), 0.4.0's
gain on crashes in a run does not exceed its 95 % interval:
- **Names:** 0.52 → 0.91 [+0.00, +0.67].
- **Holds:** 0.43 → 0.68 [+0.00, +0.50].

That is version 5's result again. The point estimates are large and favour 0.4.0, but the
intervals reach 0.
- **What does hold:** crash recall over all crashes, for names (0.72 → 0.82 [+0.01, +0.21])
  and holds (0.53 → 0.58 [+0.01, +0.14]), and ride precision (0.90 → 0.93 [+0.00, +0.06]).
- **Guards:** no pre-registered guard loses.
- **One count moves against 0.4.0:** holds on hits that are not a charted crash, 1.00 → 1.26
  per minute [+0.05, +0.53]. That is 5 holds in 19 minutes: 2 on ride pads and 3 on hits
  within 50 ms of a charted hi-hat. This count was not a pre-registered guard.
- **The test is not larger in ridden crashes than version 5's.** After the convention check,
  19 songs hold 28 charted crashes in a run (version 5's pop: 328 true crashes in a run, 88 % of
  them in three songs). They are spread more evenly, though: 9 songs, the top three holding
  57 %.
- **No electronic or hip hop song tests ridden crashes.** The 4 electronic and rap songs that
  follow the colours have 4 crashes in a run (all rap). The two rules give identical rows on
  every one of their hits.

### What the test is

**The songs.** `tier_h_ch` holds 40 songs from Chorus Encore (track H, `docs/tracks/H/ch.md`).
Each item is a 60 s excerpt of the mix of the package's part audio, with the true drum stem
beside it and an Expert pro drums chart with cymbal flags. No version of `m2m.ring` has seen
any of them. They are real recordings, where version 5's sets were Tier B renders.

**The colours** (`scripts/track_e/ch_convention.py`, fixed before any ring score). These
counts are content-blind, on each Expert chart's 60 s.
- **Blue on a steady pulse:** at least 8 blue cymbals, at least 60 % of them with 2 or more
  other blue cymbals within 1 s, and at least half of the successive intervals inside those
  runs within 5 % of the one before.
- **Green on accents:** at least 2 green cymbals, and at least half of them not in such a run
  of greens.
- **A song follows** if green is on accents and blue either is on a steady pulse or has fewer
  than 8 cymbals (no ride charted).

| Verdict | Songs | Rock | Pop | Electronic | Rap |
|---|---|---|---|---|---|
| Follows: blue on a pulse, green on accents | 9 | | | | |
| Follows: no ride charted | 10 | | | | |
| Follows, all | 19 | 12 | 3 | 2 | 2 |
| Dropped: green not on accents | 8 | | | | |
| Dropped: blue not on a steady pulse | 6 | | | | |
| Dropped, all | 14 | 10 | 3 | 1 | 0 |
| No crash (under 2 green cymbals) | 7 | 2 | 0 | 2 | 3 |

- **What the check can and cannot tell:** "green not on accents" (8 songs) is either a crash
  ridden through a section or a ride charted on green, and a content-blind count cannot tell
  them apart. So the songs most likely to hold ridden crashes are the ones the rule drops.
  That was stated in the pre-registration.
- **Only counts are reported.** No chart content leaves `shared/`; the verdicts per song are
  in `shared/cache/track_e/v6/ch_convention.json`.

**The charts name; the stems time.** I first tried to move each charted note to the true
stem's attack (`ring_bench_ch.py snapcheck`: the steepest rise of `m2m.ring`'s band level
within ±50 ms). On B's rock, with each exact hit jittered by up to ±30 ms, these shares landed
within each tolerance of the true time:

| Hit | n | Within 2.5 ms | 5 ms | 10 ms | 20 ms | p95 of the error |
|---|---|---|---|---|---|---|
| Crash | 530 | 43.8 % | 61.5 % | 64.1 % | 65.1 % | 49.37 ms |
| Ride | 897 | 83.7 % | 90.0 % | 94.0 % | 97.8 % | 11.5 ms |
| Hi-hat, closed | 2187 | 61.9 % | 96.6 % | 99.0 % | 99.5 % | 4.38 ms |
| Hi-hat, other (`hihat`) | 1020 | 83.5 % | 88.5 % | 89.0 % | 94.7 % | 45.15 ms |
| Kick | 2591 | 56.1 % | 92.0 % | 94.3 % | 96.1 % | 11.36 ms |

Crashes fail the pre-registered bar (90 % within 5 ms): 35 % of the snapped crashes land
more than 20 ms from the true attack. As fixed beforehand:
- **True hits are not scored.** Those conditions put cues at the truth's times: a late
  placement would move the kick and rise cues.
- **Only the default's own hits are scored.** Their times come from the detector on the stem,
  and they are paired with the chart's pads per class within 50 ms. 50 ms is the only
  tolerance here, as the coordinator set it: the charts' times are placements, so a tighter
  window would measure the charter, not the rule.
- **Holds and ends:** with no attack there is no true ring. So every charted crash counts as a
  crash hold, as on RWC-P, and no end is scored.
- **Runs** are counted on the chart's cymbal times (other pads within 1 s), where a few ms do
  not matter.

**Conditions.**
- **True stems (deciding):** I ran the default with the true stems (`m2m run --profile default
  --truth human.json --oracle stems`) on the 19 songs. That takes 58 s and 1 GB per song, with
  no separation and no heavy lock. The detector's hits and rings are on the true drum stem.
- **Separated:** track H's runs (`work_ch`, profile `v3_layered`, whose events and lattice equal
  the default's), copied. Of the 10 songs H had separated, 3 follow the colours.

The pre-registration (`docs/tracks/E/prereg-v6.md`) was written before the convention check
and any score. Its last section was added after the two checks and before any ring score. It
fixed:
- the primaries: crash recall in a run, names and holds;
- the guards: crash precision, ride recall, crash hold precision, ride holds per minute;
- the paired bootstrap over songs (2000 resamples, `ring_paired.py`);
- that a condition with under 20 crashes in a run cannot decide;
- that the true stems decide.

### Results

Each cell reads 0.3.1 → 0.4.0 [95 % interval of the difference]. No interval is given where
the two rules agree on every hit.

The names: the default's detected cymbal hits paired with a charted crash or ride.

| Condition | Songs | Crashes (in a run) / rides | Crash recall in a run | Crash recall, accents | Crash precision | Ride recall | Ride precision |
|---|---|---|---|---|---|---|---|
| True stems | 19 | 119 (23) / 310 | 0.52 → 0.91 [+0.00, +0.67] | 0.77 → 0.79 [+0.00, +0.06] | 0.91 → 0.89 [−0.08, +0.01] | 0.97 → 0.96 [−0.04, +0.00] | 0.90 → 0.93 [+0.00, +0.06] |
| True stems, electronic and rap | 4 | 18 (4) / 3 | 1.00 → 1.00 | 1.00 → 1.00 | 0.86 → 0.86 | 0.00 → 0.00 | – |
| Separated (track H's) | 3 | 21 (0) / 1 | – | 0.90 → 0.95 [+0.00, +0.11] | 0.95 → 0.95 [+0.00, +0.01] | 0.00 → 0.00 | 0.00 → 0.00 |

The holds: every charted crash counts as a crash hold. "Other holds" are holds on a hit that is
not a charted crash.

| Condition | Charted crashes (in a run) | Crash hold recall in a run | Accents | All | Crash hold precision | Ride holds per min | Other holds per min |
|---|---|---|---|---|---|---|---|
| True stems | 161 (28) | 0.43 → 0.68 [+0.00, +0.50] | 0.55 → 0.56 [+0.00, +0.04] | 0.53 → 0.58 [+0.01, +0.14] | 0.82 → 0.80 [−0.06, +0.00] | 0.42 → 0.53 [+0.00, +0.26] | 1.00 → 1.26 [+0.05, +0.53] |
| True stems, electronic and rap | 33 (4) | 1.00 → 1.00 | 0.48 → 0.48 | 0.55 → 0.55 | 0.86 → 0.86 | 0.75 → 0.75 | 0.75 → 0.75 |
| Separated (track H's) | 30 (1) | 0.00 → 0.00 | 0.66 → 0.69 [+0.00, +0.09] | 0.63 → 0.67 [+0.00, +0.09] | 0.83 → 0.83 [+0.00, +0.03] | 0.33 → 0.33 | 1.33 → 1.33 |

**Reading.**
- **Where the crashes in a run are:** the true stems' 28 sit in 9 songs (6, 5, 5, 4, 4 and four
  songs with 1): 24 in rock, 4 in rap.
  - That is enough to decide by the pre-registered count (23 named, 28 held), and not enough
    for the interval to clear 0.
- **0.4.0 names more crashes overall** (+0.09, interval above 0), and the ride's precision
  rises. Crash precision and ride recall dip within their intervals.
- **The separated condition cannot decide:** 3 rock songs, with no charted crash in a run
  among the names and one among the holds.
- **Electronic and rap:** 2 electronic songs and 2 rap songs follow the colours. Their 4
  crashes in a run (rap) are named crash by both rules. The electronic songs chart no crash in
  a run. That is too few to test version 5's weak spot.
- **Track H's split:** of the 19 songs, 14 are in H's train split and 5 in H's held-out one.
  Nothing here was tuned, so both count.

### What is left (version 6)

- **0.4.0 stays in the default (the human's "Keep it, test more").** On detected hits, in
  both held-out tests, the point estimates for crashes in a run favour it, but no interval
  clears 0. A test that can decide needs more ridden crashes, in more songs, than either set
  held.
- **The 8 dropped "green not on accents" songs are the likeliest source.** A content-blind rule
  cannot tell a ridden crash from a ride charted green. Someone listening to those sections, or
  a check against the true stem that does not use `m2m.ring`'s own cues, would decide which
  they are.
- **True ends on real recordings need the crash's attack, and the snap is too coarse for
  crashes.** A crash's onset within ±50 ms is not reliably its band's steepest rise.
- **Rap, version 5's weak set, is not tested on real recordings:** 4 crashes in a run in 2
  rap songs, and none in electronic.

### Reproducing (version 6)

```sh
python scripts/track_e/ch_convention.py --out shared/cache/track_e/v6/ch_convention.json
python scripts/track_e/ring_bench_ch.py snapcheck --dataset tier_b_rock \
  --out shared/cache/track_e/v6/snapcheck_tier_b_rock.json
# the default with the true stems (main 6099cfe), per song that follows the colours:
m2m run shared/datasets/tier_h_ch/<case>/audio.flac --truth shared/datasets/tier_h_ch/<case>/human.json \
  --oracle stems --profile default --work shared/cache/track_e/v6/work_ch_true --out <dir>
python scripts/track_e/ring_bench_ch.py run --work shared/cache/track_e/v6/work_ch_true --stems oracle \
  --convention shared/cache/track_e/v6/ch_convention.json --settings '{}' --out R/tier_h_ch__true__v040.json \
  --dump R/tier_h_ch__true__v040.rows.json
python scripts/track_e/ring_bench_ch.py run ... --settings '{"crash": {"sustain_db": null, "restrike_db": 5.0}}'  # v031
python scripts/track_e/ring_bench_ch.py run --work shared/cache/track_e/v6/work_ch_sep --stems bs_roformer_sw ...
python scripts/track_e/ring_paired.py R tier_h_ch true --json R/tier_h_ch__true__paired.json
python scripts/track_e/ring_paired.py R tier_h_ch true --cases <the electronic and rap songs> --json ...
```

Results are in `shared/results/E/ring_ch/16ba78d/` (R above). The true-stem runs are in
`shared/cache/track_e/v6/work_ch_true`, and the copies of track H's separated runs in
`shared/cache/track_e/v6/work_ch_sep`.
