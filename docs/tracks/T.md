# Track T report: tempo map and sync

Branch `track-t-tempo-sync`. Every number in the tables below is copied from the result files
named in the last column (`shared/results/...`), produced by `m2m bench`. Numbers in the text
that do not come from a result file say where they come from.

Commit ids. The result files of the first five commits say `44684cd`. The branch was then
rebased onto main (135f62d, then 3a19981), and the same code is now `f92ce65`: main changed
event matching, events and structure, and no tempo code. The DBN variant was added after the
rebase, at `7e432e0`, and its result files carry that id.

## Recommendation

Make **`tempo.beat_this`** (`beat_this+lsq+comb`, profile `t_beat_this`) the default
tempo backend.

- On Tier A 0.1.1, all 30 gated items land within 1 ms of the true beat 0 (flac and both
  MP3 rates). BPM error is at most 0.00011, and downbeat phase and metre are correct on all.
  Its calibrated bias is −3.95 ms with a spread of 0.07 ms across 120, 150 and 174 BPM.
- On real music it locks: the Tier C song's map puts every beat on the onset envelope at
  the calibrated bias (median −3.94 ms, MAD 1.0 ms, drift 0.8 ms/min).
- `dsp_comb` (no neural model, MIT) is as precise once it has the right tempo level. It
  makes octave errors (click_174 read as 87 BPM, song_34 as 69), and on those two the bar
  phase is wrong too. Its phase on drum grooves is poor (10 of 43 E-GMD clips). Keep it as
  the permissive variant and as an octave cross-check.
- Of the challengers, none beats it on Tier A.
  - The DBN decoder (`beat_this_dbn`) fails only the tempo-change song.
  - Refinement on the drum stem is slightly tighter (median 0.07 against 0.18 ms) but
    needs a separator.
  - Sub-frame peaks change nothing once refined.
- The no-refinement variants (`beat_this+lsq`, `beat_this_frames+subframe+lsq`) fail
  calibration: their bias moves by 14.4 ms between tempos, because Beat This! works in
  20 ms frames.

On 32 real songs with human beats (Harmonix, "Follow-up" below), the recommendation holds:
- the level matches on 32 of 32;
- the grid runs parallel to the annotations (within-song MAD 0.04 ms);
- bar lines are right on 27 of 32, and the misses are 6/8, 4 + 7 and 5-beat bars.

The licence of the Beat This! checkpoint is not stated: the code is MIT, the weights are
recorded as `unverified`. DECISIONS.md item 1 allows that for the private default profile.

## What was built

### Method (`src/m2m/tempofit.py`)

One fitting module serves every detector. A backend only supplies beat times, optional
downbeat probabilities and an onset envelope.

1. **Beat indices.** Each beat is placed by the local median period. A beat at a
   non-integer step (more than 0.3 period off) is an extra beat and is dropped; a gap of n
   periods means n − 1 missed beats. Since 0.4.0, intervals of 2 to 4 periods count towards
   the local period (as interval / m), double detections do not, and of a close pair the
   beat nearer the grid is kept ("Phase 2 fix" below).
2. **Piecewise-linear fit.** Time against beat index, split by dynamic programming.
   - The cost of each segment is its least-squares residual over σ². Each extra segment
     costs 3 × ln(n), and a segment must span at least 16 beats.
   - σ is the detector jitter, estimated from second differences, with a floor of 6 ms
     (a 20 ms frame / √12).
   - Then a continuous spline fit, and 4 rounds of outlier rejection at max(25 ms, 4σ).
   - Since 0.4.0, an index slip check: a segment one beat off its neighbours' common tempo
     is tried as an inserted or dropped beat, and kept as one when re-indexing lowers the
     penalised misfit ("Phase 2 fix" below).
3. **Envelope refinement.** For each segment, a coarse-to-fine grid search over centre
   time and period maximises the mean onset envelope on the grid's beats.
   - The envelope is spectral flux at a 1 ms hop with an 11.6 ms window, Gaussian-smoothed
     at 6, then 2, then 0.75 ms. The search ranges are ±35, ±4 and ±0.8 ms, with up to
     ±15 ms of drift over the segment.
   - Neighbours merge when one refined line stays within 3 ms of both, or loses at most
     20 % of either side's envelope score. Each tempo change then moves (at most 3 beats)
     to where the two refined lines cross.
4. **Simple BPM.** Try the nearest integer BPM, then the nearest .5. Accept it if its grid
   stays within 2 ms of the refined grid over the segment, or scores at least as well on
   the envelope. Neighbours that snapped to the same BPM merge when one phase serves both;
   a phase jump at the same tempo stays a knot. An exact BPM is emitted exactly: the end
   anchor is placed at a beat count that makes the derived tempo exact.
5. **Metre and downbeat.** Vote over metres 3 and 4 and every phase.
   - The score is the mean evidence on bar lines minus the mean elsewhere, with +0.05 for
     4/4.
   - The evidence is the model's downbeat probability, plus 1.5 × a loudness accent: a beat
     louder than both neighbours by 3 dB counts fully.
   - The accent's 2-beat-periodic part is removed first. A backbeat (snare on 2 and 4)
     accents every other beat and is not a bar line; a bar accent has no accent 2 beats
     away and passes unchanged.
6. **Beat 0.** The first downbeat at or after the first beat where music is present. A beat
   is present when its level is within 30 dB of the song's 95th percentile and at least 2
   of the next 4 beats are present too. Beats up to 40 ms before sample 0, as the detector
   sees them, count. Music that starts at sample 0 keeps its first downbeat, even when the
   player is ahead of the beat where the clip was cut.
7. **Self-check and fallback.** Over windows of 8 beats, find the shift (±40 ms) that best
   aligns the map to the onset envelope. If those shifts spread more than 8 ms (1.4826 MAD),
   or there are more than 2 tempo changes a minute, the map falls back to
   `anchored_per_bar` and adds a warning. The per-window shifts are kept in the backend's
   raw output.

### Backends

| key | variant name | detector input | refinement | simple BPM | bias (ms) | spread (ms) | licence |
|---|---|---|---|---|---|---|---|
| `beat_this` | `beat_this+lsq+comb` | Beat This! `minimal` peaks | mix envelope | yes | −3.946 | 0.068 | unverified (weights), MIT (code) |
| `beat_this_lsq` | `beat_this+lsq` | same | none | no | +1.043 | 14.433 **unstable** | same |
| `beat_this_subframe` | `beat_this_frames+subframe+lsq+comb` | framewise logits, parabolic sub-frame peaks | mix envelope | yes | −3.968 | 0.045 | same |
| `beat_this_subframe_lsq` | `beat_this_frames+subframe+lsq` | same | none | no | +1.814 | 14.546 **unstable** | same |
| `beat_this_nosnap` | `beat_this+lsq+comb-snap` | Beat This! | mix envelope | no | −3.968 | 0.045 | same |
| `beat_this_noaccent` | `beat_this+lsq+comb-accent` | Beat This!, downbeats from the model only | mix envelope | yes | −3.946 | 0.068 | same |
| `beat_this_drums` | `beat_this+lsq+comb@drum_stem` | Beat This! on the mix | drum-stem envelope | yes | −3.946 | 0.068 | same |
| `dsp_comb` | `dsp_comb` | enhanced autocorrelation (harmonics 1 to 4, log-normal prior at 120 BPM) + Ellis DP beats, 10 ms hop | mix envelope | yes | −3.991 | 0.045 | MIT |
| `beat_this_dbn` | `beat_this+coherent_decoder` | Beat This! activations decoded by madmom's DBN (beats and bar lines jointly) | mix envelope | yes | −3.991 | 0.045 | same, plus madmom (see below) |
| `override` | user tempo | see below | | | (exact) | | MIT |

Biases come from `src/m2m/calibration/tempo.<key>.json`: `m2m calibrate` on the click cases
of Tier A 0.1.1, measured twice with identical results. The bias of the refined variants is
a property of the envelope: a spectral-flux peak sits about 4 ms before a click's first
sample. Beat This! runs in `shared/envs/beat_this` through a worker
(`src/m2m/workers/beat_this_worker.py`) with torch 2.11 CPU, 6 threads, and a peak RSS of
about 0.6 GB per 3-minute song.

The DBN variant runs `Postprocessor("dbn")` of Beat This! in the same worker, which calls
madmom's `DBNDownBeatTrackingProcessor` (beats per bar 3 or 4). Its beats go into the same
fit; its bar lines replace the framewise downbeat probability in the metre vote (the accent
term stays). madmom 0.16.1 on PyPI does not support Python 3.10 or later, so it is installed
from git at commit `27f032e` (the backend's `MADMOM_PIN`), with numpy and torch held at the
env's versions; it added scipy 1.17.1 and mido 1.3.3. The worker records madmom's version
and commit in its metadata. Licence: madmom's source code is BSD; its data and model files
are CC BY-NC-SA 4.0, and the DBN uses none of them (madmom's `LICENSE`).

### Override (`tempo.override` 0.2.1, `m2m run --bpm / --offset-ms / --tempo-map`)

- `--tempo-map FILE` (a `tempo_map` or a chart): used as is.
- `--bpm` and `--offset-ms`: an exact constant grid, beat 0 at the offset.
- `--bpm` only: the phase is the one that best aligns the envelope to that exact period over
  the whole song. The metre is voted over 3 and 4 (unless `beats_per_bar` is set in the
  profile) from accents and low-band onsets; beat 0 follows the same rule as the detector.
- `--offset-ms` only: beat 0 is pinned. The period comes from `dsp_comb`, is refined with
  beat 0 fixed, and is then tested against integer and .5 BPM.

Measured on the 11 flac cases of Tier A 0.1.1, giving each case its true BPM or its true
beat 0 (dev script, not a result file; `m2m run` takes the same code path):

| input | offset | BPM | downbeat and metre | wrong |
|---|---|---|---|---|
| `--bpm` only | 0.00 to +0.70 ms on 8 of 10 | exact (given) | right on 8 of 10 | song_34: metre 3 right, bar phase one beat late (+435 ms). soft_attack: +1560 ms (beat 0 on a later beat). |
| `--offset-ms` only | exact (pinned) | within 0.01 on 7 of 10 | right on 9 of 10 | click_174 read as 87 BPM, song_34 as 69 (and metre 4): the `dsp_comb` octave problem. soft_attack 0.44 BPM off. |

song_tempo_change is left out of the counts: a constant override cannot follow it (6 BPM
off by design); it needs `--tempo-map`.

### Tools

- `python -m m2m.tempo_check CHART [--click OUT.flac]`: the sync fingerprint of a chart
  against its own audio, for songs without truth (Tier C). It reports each beat's lag to
  the nearest onset peak (median, MAD, drift per minute, median per third), and can render
  a metronome over the audio to judge by ear.
- `scripts/make_tier_b_slakh.py`: Tier B tempo truth from BabySlakh (Zenodo 4603870,
  CC BY 4.0). The 20 songs' MIDI are rendered at 16 kHz, with exact tempo maps and time
  signatures. Each song gets grid statistics from its MIDI, and a song is `soft`
  (reported, not gated) when its performance does not follow its own grid (fewer than
  60 % of note-ons within 5 ms of a 16th or 16th-triplet position) or when it sits on a
  triplet grid. 10 of the 20 songs are gated.

## Results

Column notes:

- "gated n": items not marked soft by the dataset.
- "\|offset\|": the error of beat 0.
- "\|beat offset\|": the median error of all beats of an item. Its columns give the share
  of gated items within 5, 10, 20 and 50 ms.
- "tempo gates": the tempo part of the Tier A gate, recomputed from the per-item rows:
  \|offset\| ≤ 3 ms, BPM error ≤ 0.01, and downbeat phase and metre right on every gated item.
  Tier B has no gate; the column only applies the same rule there.

The `dsp_only` row is the Phase 0 baseline (`comb` tempo) at 135f62d.

The default was re-run at `7e432e0` on Tier A
(`T/beat_this+lsq+comb/20261207T105156Z_7e432e0.json`). Every per-item tempo number is the
same as at `44684cd`, and that file's `gates_passed` is true with the current event
matching.

### Tier A 0.1.1 (`tier_a@0.1.1`, 33 items: 11 cases as flac, MP3 128 and MP3 320)

| variant | gated n | \|offset\| ≤ 3 ms | median \|offset\| ms | \|beat offset\| ≤ 5 / 10 / 20 / 50 ms | BPM err ≤ 0.01 | downbeat phase | metre | octave | tempo gates | file |
|---|---|---|---|---|---|---|---|---|---|---|
| beat_this+coherent_decoder | 30 | 1.00 | 0.33 | 1.00 / 1.00 / 1.00 / 1.00 | 0.90 | 1.00 | 1.00 | 1.00 | fail | `T/beat_this+coherent_decoder/20261207T104407Z_7e432e0.json` |
| beat_this+lsq | 30 | 0.27 | 9.73 | 0.37 / 0.57 / 0.93 / 1.00 | 0.20 | 1.00 | 1.00 | 1.00 | fail | `T/beat_this+lsq/20261207T072129Z_44684cd.json` |
| beat_this+lsq+comb | 30 | 1.00 | 0.20 | 1.00 / 1.00 / 1.00 / 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | pass | `T/beat_this+lsq+comb/20261207T071416Z_44684cd.json` |
| beat_this+lsq+comb-accent | 30 | 0.50 | 172.85 | 1.00 / 1.00 / 1.00 / 1.00 | 1.00 | 0.50 | 1.00 | 1.00 | fail | `T/beat_this+lsq+comb-accent/20261207T075115Z_44684cd.json` |
| beat_this+lsq+comb-snap | 30 | 1.00 | 0.19 | 1.00 / 1.00 / 1.00 / 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | pass | `T/beat_this+lsq+comb-snap/20261207T074442Z_44684cd.json` |
| beat_this_frames+subframe+lsq | 30 | 0.30 | 8.79 | 0.30 / 0.50 / 1.00 / 1.00 | 0.07 | 1.00 | 1.00 | 1.00 | fail | `T/beat_this_frames+subframe+lsq/20261207T073748Z_44684cd.json` |
| beat_this_frames+subframe+lsq+comb | 30 | 1.00 | 0.23 | 1.00 / 1.00 / 1.00 / 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | pass | `T/beat_this_frames+subframe+lsq+comb/20261207T072951Z_44684cd.json` |
| dsp_comb | 30 | 0.80 | 0.57 | 0.93 / 0.93 / 0.93 / 0.93 | 0.80 | 0.80 | 1.00 | 0.80 | fail | `T/dsp_comb/20261207T075850Z_44684cd.json` |
| dsp_only | 30 | 0.20 | 689.37 | 0.80 / 0.80 / 0.90 / 0.90 | 0.40 | 0.33 | 0.90 | 0.80 | fail | `P/dsp_only/20261207T083345Z_135f62d.json` |

Soft (ungated) items: 3; all-item rates per variant:

| variant | all n | \|beat offset\| ≤ 10 ms | BPM err ≤ 0.01 | phase | metre | octave | median beat offset ms |
|---|---|---|---|---|---|---|---|
| beat_this+coherent_decoder | 33 | 0.91 | 0.85 | 0.94 | 0.94 | 1.00 | +0.52 |
| beat_this+lsq | 33 | 0.52 | 0.18 | 1.00 | 1.00 | 1.00 | +9.80 |
| beat_this+lsq+comb | 33 | 0.91 | 0.94 | 1.00 | 1.00 | 1.00 | +0.41 |
| beat_this+lsq+comb-accent | 33 | 0.91 | 0.94 | 0.55 | 1.00 | 1.00 | +0.41 |
| beat_this+lsq+comb-snap | 33 | 0.91 | 0.91 | 1.00 | 1.00 | 1.00 | +0.50 |
| beat_this_frames+subframe+lsq | 33 | 0.45 | 0.06 | 1.00 | 1.00 | 1.00 | +10.32 |
| beat_this_frames+subframe+lsq+comb | 33 | 0.91 | 0.94 | 1.00 | 1.00 | 1.00 | +0.48 |
| dsp_comb | 33 | 0.85 | 0.76 | 0.76 | 1.00 | 0.79 | +0.32 |
| dsp_only | 33 | 0.73 | 0.36 | 0.36 | 0.91 | 0.73 | -0.20 |

### Tier B: BabySlakh (`tier_b_babyslakh@0.2.0`, 20 songs; truth is MIDI time)

| variant | gated n | \|offset\| ≤ 3 ms | median \|offset\| ms | \|beat offset\| ≤ 5 / 10 / 20 / 50 ms | BPM err ≤ 0.01 | downbeat phase | metre | octave | tempo gates | file |
|---|---|---|---|---|---|---|---|---|---|---|
| beat_this+coherent_decoder | 10 | 0.40 | 3.69 | 0.60 / 0.80 / 1.00 / 1.00 | 0.60 | 0.90 | 0.80 | 0.70 | fail | `T/beat_this+coherent_decoder/20261207T111306Z_7e432e0.json` |
| beat_this+lsq | 10 | 0.10 | 6.28 | 0.50 / 0.70 / 0.90 / 1.00 | 0.30 | 0.90 | 0.80 | 0.70 | fail | `T/beat_this+lsq/20261207T092720Z_44684cd.json` |
| beat_this+lsq+comb | 10 | 0.50 | 3.66 | 0.60 / 0.80 / 1.00 / 1.00 | 0.60 | 0.90 | 0.80 | 0.70 | fail | `T/beat_this+lsq+comb/20261207T083106Z_44684cd.json` |
| beat_this+lsq+comb-accent | 10 | 0.50 | 3.66 | 0.60 / 0.80 / 1.00 / 1.00 | 0.60 | 0.90 | 0.80 | 0.70 | fail | `T/beat_this+lsq+comb-accent/20261207T095923Z_44684cd.json` |
| beat_this+lsq+comb-snap | 10 | 0.40 | 4.25 | 0.50 / 0.80 / 1.00 / 1.00 | 0.60 | 0.90 | 0.80 | 0.70 | fail | `T/beat_this+lsq+comb-snap/20261207T090329Z_44684cd.json` |
| dsp_comb | 10 | 0.10 | 1086.22 | 0.60 / 0.70 / 0.80 / 0.80 | 0.60 | 0.30 | 0.80 | 0.70 | fail | `T/dsp_comb/20261207T094155Z_44684cd.json` |

Soft (ungated) items: 10; all-item rates per variant:

| variant | all n | \|beat offset\| ≤ 10 ms | BPM err ≤ 0.01 | phase | metre | octave | median beat offset ms |
|---|---|---|---|---|---|---|---|
| beat_this+coherent_decoder | 20 | 0.55 | 0.60 | 0.85 | 0.75 | 0.70 | +8.59 |
| beat_this+lsq | 20 | 0.55 | 0.30 | 0.85 | 0.75 | 0.70 | +3.12 |
| beat_this+lsq+comb | 20 | 0.55 | 0.60 | 0.85 | 0.75 | 0.70 | +8.53 |
| beat_this+lsq+comb-accent | 20 | 0.55 | 0.60 | 0.85 | 0.75 | 0.70 | +8.53 |
| beat_this+lsq+comb-snap | 20 | 0.55 | 0.55 | 0.85 | 0.75 | 0.70 | +8.31 |
| dsp_comb | 20 | 0.55 | 0.60 | 0.40 | 0.75 | 0.70 | +3.06 |

### Tier B: E-GMD drummers (`tier_b_egmd@0.2.0`, 43 clips, `mix` variant; truth is the metronome)

| variant | gated n | \|offset\| ≤ 3 ms | median \|offset\| ms | \|beat offset\| ≤ 5 / 10 / 20 / 50 ms | BPM err ≤ 0.01 | downbeat phase | metre | octave | tempo gates | file |
|---|---|---|---|---|---|---|---|---|---|---|
| beat_this+coherent_decoder | 43 | 0.09 | 12.93 | 0.19 / 0.37 / 0.70 / 1.00 | 0.14 | 0.98 | 1.00 | 0.98 | fail | `T/beat_this+coherent_decoder/20261207T112102Z_7e432e0.json` |
| beat_this+lsq+comb | 43 | 0.09 | 12.83 | 0.21 / 0.40 / 0.70 / 0.98 | 0.14 | 0.98 | 1.00 | 0.98 | fail | `T/beat_this+lsq+comb/20261207T100527Z_44684cd.json` |
| beat_this+lsq+comb-snap | 43 | 0.12 | 12.86 | 0.23 / 0.37 / 0.74 / 0.98 | 0.09 | 0.98 | 1.00 | 0.98 | fail | `T/beat_this+lsq+comb-snap/20261207T101755Z_44684cd.json` |
| dsp_comb | 43 | 0.00 | 449.16 | 0.26 / 0.33 / 0.67 / 0.91 | 0.09 | 0.23 | 0.98 | 0.65 | fail | `T/dsp_comb/20261207T102714Z_44684cd.json` |

### Tier B: E-GMD drums in synthetic mixes, MP3 128 kbps (`tier_b_egmd_mix@0.1.1`, 32 items, half of them limited to about −8 LUFS)

| variant | gated n | \|offset\| ≤ 3 ms | median \|offset\| ms | \|beat offset\| ≤ 5 / 10 / 20 / 50 ms | BPM err ≤ 0.01 | downbeat phase | metre | octave | tempo gates | file |
|---|---|---|---|---|---|---|---|---|---|---|
| beat_this+coherent_decoder | 32 | 0.03 | 14.35 | 0.19 / 0.31 / 0.72 / 0.94 | 0.09 | 1.00 | 1.00 | 1.00 | fail | `T/beat_this+coherent_decoder/20261207T112538Z_7e432e0.json` |
| beat_this+lsq+comb | 32 | 0.03 | 13.70 | 0.19 / 0.31 / 0.69 / 0.94 | 0.09 | 1.00 | 1.00 | 1.00 | fail | `T/beat_this+lsq+comb/20261207T101112Z_44684cd.json` |
| beat_this+lsq+comb-snap | 32 | 0.03 | 13.70 | 0.22 / 0.34 / 0.69 / 0.94 | 0.06 | 1.00 | 1.00 | 1.00 | fail | `T/beat_this+lsq+comb-snap/20261207T102338Z_44684cd.json` |
| dsp_comb | 32 | 0.00 | 257.29 | 0.06 / 0.25 / 0.56 / 0.81 | 0.09 | 0.53 | 0.88 | 0.78 | fail | `T/dsp_comb/20261207T103220Z_44684cd.json` |

### Drum stem against the mix (Tier A 0.1.1, flac only, 11 items; the drum stem is the oracle truth stem)

| variant | gated n | \|offset\| ≤ 3 ms | median \|offset\| ms | \|beat offset\| ≤ 5 / 10 / 20 / 50 ms | BPM err ≤ 0.01 | downbeat phase | metre | octave | tempo gates | file |
|---|---|---|---|---|---|---|---|---|---|---|
| beat_this+lsq+comb | 10 | 1.00 | 0.18 | 1.00 / 1.00 / 1.00 / 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | pass | `T/beat_this+lsq+comb/20261207T105618Z_7e432e0.json` |
| beat_this+lsq+comb@drum_stem | 10 | 1.00 | 0.07 | 1.00 / 1.00 / 1.00 / 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | pass | `T/beat_this+lsq+comb@drum_stem/20261207T105400Z_7e432e0.json` |

Soft (ungated) items: 1; all-item rates per variant:

| variant | all n | \|beat offset\| ≤ 10 ms | BPM err ≤ 0.01 | phase | metre | octave | median beat offset ms |
|---|---|---|---|---|---|---|---|
| beat_this+lsq+comb | 11 | 0.91 | 1.00 | 1.00 | 1.00 | 1.00 | +0.29 |
| beat_this+lsq+comb@drum_stem | 11 | 0.91 | 1.00 | 1.00 | 1.00 | 1.00 | +0.07 |

### What the challengers showed

- **`beat_this_frames+subframe`.** Sub-frame peaks alone do not help: 9 of 30 within 3 ms
  against 8 of 30, and the same unstable bias. With refinement it equals the baseline
  (30 of 30, median 0.23 ms). The 50 fps frame rate does limit the raw fit, and the envelope
  removes the limit; interpolating the logits does not.
- **`dsp_comb`.** Exact when it finds the right tempo level, with the same −3.99 ms envelope
  bias.
  - On Tier A it gets the octave and the bar phase wrong on the same 6 of 30 gated items
    (click_174 and song_34, all three encodings).
  - On drum grooves its phase is mostly wrong: 10 of 43 E-GMD clips right.
  - It is the floor, and a useful octave cross-check: on Tier C it disagrees with Beat
    This! (150 against 75).
- **`beat_this+coherent_decoder` (madmom DBN).**
  - **Tier A:** fails the gate, on song_tempo_change only (BPM error 0.05 to 0.20; offset
    within 2.2 ms). The DBN spreads the 120 → 132 BPM change over about 4 beats. The fit
    puts the knot at beat 60 instead of 56, which pulls the first segment's line 29 ms off,
    and refinement cannot recover that. The self-check then falls back to per-bar anchors
    (onsets drift 22 ms). The default gets this song exact. Every other gated item is
    within 3 ms (median 0.33 ms) with the right phase and metre.
  - **Downbeats:** the DBN's bar lines did not change the voted phase or metre on any gated
    item of any set. The vote already gets them right where the DBN does, because its
    accent term corrects the model's downbeats. On the worker's own output the DBN's bar
    lines are better than Beat This!'s minimal downbeats: on true bar lines 1.00 against
    0.95 (song_swing) and 1.00 against 0.78 (song_34).
  - **Tier B:**
    - It fixes BabySlakh Track00019, a tracker failure: BPM error 2.36 to 0.0002, and no
      per-bar fallback.
    - It is worse on Track00005 (0.0009 to 0.033).
    - E-GMD: phase, metre and octave are the same on all 43 clips; the BPM is closer on 4.
    - E-GMD in MP3 mixes: closer on 1, further on 3.
  - **Verdict:** not the default. A good second opinion when the default falls back to
    per-bar anchors or reports low confidence.
- **`drum_stem_input`.** Beat This! on the mix, with refinement on the drum stem.
  - With the oracle drum stem, the median \|offset\| on Tier A flac drops from 0.18 to
    0.07 ms. The largest gain is song_pickup (0.48 to 0.07 ms). Phase, metre and BPM are
    unchanged.
  - Both are far inside 3 ms, so the drum stem is not needed on Tier A. It may matter on
    dense real mixes, but that needs a real separator (track S) and real-music truth.
  - The MP3 variants could not run (see the coordinator notes).
- **Simple-BPM prior and accent term.** `-snap` and `-accent` are the ablations.
  - Without the snap, Tier A still passes (see the answers below).
  - Without the accent, the bar phase is right on only 15 of 30 Tier A items: the click
    tracks, whose model downbeat falls one beat late. It changes nothing on BabySlakh.

### Tier C (user song 1, no truth): `m2m.tempo_check`

These runs are not result files. They use `m2m run` and the fingerprint at commit `44684cd`;
the audio stays in `shared/`.

| map | BPM | beat 0 (s) | lag median (ms) | lag MAD (ms) | drift (ms/min) | lag by third (ms) | off-grid events |
|---|---|---|---|---|---|---|---|
| Phase 0 `comb` | 150.042 | 0.406 | −22.4 | 9.9 | 6.3 | −25.9, −29.3, −14.1 | 620 / 1536 |
| `beat_this` | 75 (exact) | 0.356 | −3.94 | 1.0 | 0.80 | −3.94, −3.94, −3.94 | 362 / 1536 |
| `beat_this_noaccent` | 75 (exact) | 0.356 | −3.94 | 1.0 | 0.80 | −3.94, −3.94, −3.94 | 362 / 1536 |
| `dsp_comb` | 150 (exact) + 149.52 (last 17 beats) | 0.356 | −4.21 | 1.1 | 0.88 | −4.17, −4.33, −3.65 | 352 / 1536 |
| `--bpm 150` | 150 (exact) | 0.356 | −4.21 | 1.0 | 1.51 | −4.21, −4.21, −3.21 | 357 / 1536 |
| `--bpm 75` | 75 (exact) | 0.356 | −4.21 | 1.0 | 1.14 | −4.21, −4.21, −4.21 | 357 / 1536 |

A lag equal to the calibrated envelope bias (−3.9 to −4.2 ms) means the grid sits on the
attacks. All the new maps agree on beat 0 to within 0.3 ms and differ only in beat level:
Beat This! counts this song at 75, the comb and the DSP backend at 150. Which level the
charts want is a human decision (see "Override"). The Phase 0 comb was 22 ms early and
drifting, and forcing 150 BPM on it was worse (820 off-grid, DECISIONS.md), because its
phase was wrong. Off-grid events fell from 620 to about 355; the rest are events the
lattice does not snap (track E's question, not a tempo error).

## Answers to the brief's questions

### Does envelope refinement reach the 3 ms offset target on Tier A, B and C?

- **Tier A: yes.** Every refined variant puts all 30 gated items within 3 ms of the true
  beat 0, with a median of 0.19 to 0.23 ms. On every item, every beat is within 5 ms.
  Without refinement, only 8 of 30 (`beat_this+lsq`) and 9 of 30
  (`beat_this_frames+subframe+lsq`) are within 3 ms, with medians of 9.7 and 8.8 ms.
  Sub-frame peak interpolation does not remove the 20 ms frame limit; the envelope does.
- **Tier B: cannot be checked, because neither truth is the sound.**
  - BabySlakh's truth is MIDI time. Correct-level maps sit at a constant per-song offset
    from it: median +4.7 ms, interquartile range +2.9 to +10.3 ms over 13 songs. That offset
    is the sampled instruments' latency and attack. 5 of 10 gated songs land within 3 ms.
  - E-GMD's truth is the metronome the drummer heard. The maps sit on the drummer's hits,
    a median 7.6 ms ahead of the click, interquartile range −20.1 to +4.1 ms (42 clips).
- **Tier C: yes on the one song, as far as an audio-only check can tell.** The default map's
  lag to the onset peaks is −3.94 ms, the calibrated envelope bias to within 0.01 ms. The
  MAD is 1.0 ms and the drift 0.8 ms/min, and the three thirds of the song agree to 0.01 ms.
  Without human taps this says the grid is on the attacks, not that it is where a player
  would put it.

### What is each detector's constant bias against human sync, and is it stable across songs?

No human taps or charts exist for any song yet. "Human sync" therefore has two proxies
here: the attacks in the audio (what charters line up with), and E-GMD drummers against
their click. The Harmonix follow-up below adds human beat annotations on 32 songs, which
sit 20 ms before the maps on median, with a per-song spread that the annotators set.

- **After refinement every detector has the same bias, the envelope's:** −3.95 to −3.99 ms
  on Tier A clicks (spread at most 0.07 ms across 120, 150 and 174 BPM), and a −3.94 ms lag
  on Tier C. It is constant for sharp attacks. It is not constant for slow ones:
  soft_attack's bowed notes come out 68 to 131 ms after the note start.
- **The raw detector is not stable across songs.** Raw Beat This! (`beat_this+lsq`) minus
  the refined map, per song, each with its own calibration:
  - E-GMD: median +6.9 ms, interquartile range −0.9 to +12.3 ms (42 clips);
  - BabySlakh: median −6.1 ms, interquartile range −9.0 to +13.1 ms (13 songs);
  - Tier A clicks: its calibrated bias moves 14.4 ms between tempos.

  No constant correction brings it within 3 ms. The raw beats sit close to E-GMD's click
  (median +0.2 ms), but with a 10 ms interquartile range: they agree with the click on
  average and with no single performance.
- **`dsp_comb`** (−3.99 ms, spread 0.045 ms) and **`beat_this_dbn`** (−3.99 ms, 0.045 ms)
  end at the envelope too; they differ in tempo level, phase and metre, not in bias.
- **Open:** whether players want notes on the attack or a few ms later. That needs taps on
  Tier C songs (see the coordinator notes).

### When does the simple-BPM prior help, and when does it hurt (live drummers)?

The prior changes the BPM only when the snapped grid stays within 2 ms of the refined grid
over the segment, or scores at least as well on the envelope. Per item, snap against no
snap (`beat_this+lsq+comb` against `-snap`):

| set | BPM error smaller with snap | larger | equal | beat offset |
|---|---|---|---|---|
| Tier A (33) | 22 | 0 | 11 | at most 0.50 ms better, at most 0.05 ms worse |
| BabySlakh (20) | 6 | 4 (by at most 0.002 BPM) | 10 | 2.06 ms better to 0.88 ms worse |
| E-GMD mixes (43, live drummers) | 6 | 0 | 37 | changes on 6 clips; not comparable (below) |
| E-GMD in mixes, MP3 (32) | 3 | 3 | 26 | egmd15_lim −3.0 → −12.1 ms; others within 0.02 ms |

- **It helps** when the music is on a click. Every Tier A tempo comes out as an exact
  rational. 6 of 43 drummer clips that held their click come out at its exact tempo
  (for example egmd_drummer1_4_19, from 0.052 BPM off to exact).
- **It hurts rarely, and only on live drumming.** On one performance (egmd15, both MP3
  mixes) the snapped grid matched the envelope as well as the refined one. It moved the BPM
  further from the click (0.42 → 0.51 and 0.07 → 0.29) and, on the limited mix, the offset
  from −3.0 to −12.1 ms. Both variants pass Tier A: the prior is about exact numbers, not
  the gate.
- **On E-GMD the offset changes cannot be scored.** The truth is the click and the drummer
  leads it, so a grid that moves toward the drummer looks worse.
- **Live drummers mostly bypass it.** 16 of 43 E-GMD clips drift 8 to 19 ms against any
  constant grid. The self-check sends those to per-bar anchors, so no exact BPM is imposed
  on a performance that does not hold one.

### How are real tempo changes told apart from tracker jitter?

Three gates, in order:

1. The segmentation prices jitter. σ is measured from second differences of the beats
   (floor 6 ms). A split must pay 3 ln n in residual over σ², and a segment must span 16
   beats. Since 0.4.0, a segment that is one beat off its neighbours is first tried as an
   index slip (an inserted or dropped beat).
2. After envelope refinement, neighbours merge when one line fits both within 3 ms or loses
   at most 20 % of the envelope score. Jitter that survived step 1 rarely survives this: the
   envelope does not jitter.
3. The self-check: if the envelope drifts from the map by more than 8 ms over 8-beat
   windows, or there are more than 2 changes a minute, the map falls back to per-bar
   anchors.

Counts from the `beat_this+lsq+comb` result files:

| set | truth changes tempo | change reported | truth constant | change reported | per-bar fallback |
|---|---|---|---|---|---|
| Tier A | 3 | 3 (one change each, at the right beat) | 30 | 0 | 0 |
| BabySlakh | 6 | 4 | 14 | 4 | 1 |
| E-GMD mixes | 0 | – | 43 | 8 | 16 |
| E-GMD in mixes, MP3 | 0 | – | 32 | 15 | 11 |

- **BabySlakh misses:** Track00007 and Track00010 have ritardandi of a few beats, below the
  16-beat minimum. Our beats stay on the MIDI grid for 82 to 96 % of the song.
- **BabySlakh false changes:** three are on soft songs, where the performance leaves its own
  grid (Track00003, 00009, 00013). The fourth is the tracker failure on Track00019, the one
  per-bar fallback.
- **E-GMD:** the truth is a constant click, but the drummers are not constant. Per-bar
  anchors there follow the drummer, which is what the player hears. The click truth cannot
  say whether a reported change there is wrong.

### Which failure cases need a human override, and what should it look like?

| failure | where it was seen | override that fixes it |
|---|---|---|
| Beat level (half or double) | Tier C (75 or 150), BabySlakh Track00018 (half-time), `dsp_comb` on click_174 and song_34 | `--bpm N` alone: phase within 0.7 ms on Tier A |
| Bar phase or metre | song_34 with `--bpm` alone (one beat late); BabySlakh Track00005 and 00017 (inserted 2/4 bars); Track00011 (two beats off) | `--bpm N --offset-ms T`, with T the first downbeat; `beats_per_bar` in a profile |
| Slow attacks | soft_attack (+68 to +131 ms) | `--offset-ms`, once someone decides the convention |
| Short tempo changes | BabySlakh ritardandi | `--tempo-map FILE` from an editor |

The override should have three levels, all in `m2m run` now:

1. `--bpm`: the common fix, cheap to give.
2. `--bpm` with `--offset-ms`: an exact grid.
3. `--tempo-map`: anything else.

Missing pieces:

- a `--beats-per-bar` flag (it needs `cli.py`, which is shared);
- a chart-level "nudge all by n ms" for players' taste, which is a game-side setting, not a
  tempo map.

The pipeline should ask for an override when its own warnings fire:

- `low tempo confidence`;
- the per-bar fallback;
- a tempo level that disagrees with `dsp_comb`. That is a cheap octave check: on Tier C,
  Beat This! says 75 and `dsp_comb` says 150.

## Follow-up: real songs with human beats (Harmonix)

Track R's `tier_b_harmonix@0.2.0` has 32 studio songs annotated between 65.7 and 154 BPM:
8 Dance/Electronic, 8 Hip-Hop, 8 Pop, 2 R&B, 4 Rock/Alternative/Metal, 2 Country. Each has
the Harmonix Set's human beats, downbeats and metre, and audio aligned to the set's
reference spectrograms.

The benches ran at `b5e80db`, with `--keep-work` so that each song's predicted chart
stays readable. `m2m bench` compares beat k of one map with beat k of the other (see the
coordinator notes), so `scripts/tempo_vs_annotated_beats.py` (at `975683e`) matches beats
by time instead. Every number below comes from these files:

| backend | bench result | analysis |
|---|---|---|
| `beat_this` | `T/beat_this+lsq+comb/20261207T204908Z_b5e80db.json` | `T/harmonix/tempo_vs_annotated_20261207T212422Z_975683e.json` |
| `beat_this_dbn` | `T/beat_this+coherent_decoder/20261207T210636Z_b5e80db.json` | same file |
| `dsp_comb` | `T/dsp_comb/20261207T212050Z_b5e80db.json` | same file |

**Beat This! has seen these songs.** Its data loader lists `harmonix/` among its training
sets, and the default checkpoint `final0` is trained on everything except GTZAN.

- Affected: beat level, downbeat phase and metre for `beat_this` and `beat_this_dbn` are
  measured on training data, so they are upper bounds.
- Not affected:
  - timing, because refinement puts the beats on the onset envelope, which never saw the
    annotations;
  - `dsp_comb`, which has no training.

### Beat level

| backend | annotated level | double | half | 4:3 |
|---|---|---|---|---|
| `beat_this` | 32 | 0 | 0 | 0 |
| `beat_this_dbn` | 32 | 0 | 0 | 0 |
| `dsp_comb` | 27 | 1 (72 → 144) | 1 (132 → 66) | 3 (90 → 120 twice, 65.7 → 88) |

- **Beat This! matches the annotators across the whole range.** That includes the 4 songs
  annotated at 143 to 154 BPM and the 4 at 65.7 to 80 BPM.
- **No support for a general level rule for user song 1.** Nothing here backs a rule such as
  "prefer the faster level near 150 BPM" (user song 1: Beat This! said 75, the human chose
  150): the model already agrees with the annotators at both ends.
  - The agreement may be learned from these very annotations.
  - User song 1 stays a per-song decision: `--bpm 150`.
- **The octave cross-check would be a warning, not a switch.** The check proposed above
  (warn when `dsp_comb` and Beat This! pick different levels) fires on 5 of these 32 songs,
  where Beat This! is right, and it fires on user song 1.

### Timing at the annotated level

Signed error = predicted beat − annotated beat, at the nearest predicted beat. "Constant
removed" subtracts one offset for all songs; "per-song constant removed" subtracts each
song's own median.

| backend | songs | pooled median | per-song median p10 / p25 / p50 / p75 / p90 | within-song MAD | within 5 / 10 / 20 / 50 ms: raw | constant removed | per-song constant removed |
|---|---|---|---|---|---|---|---|
| `beat_this` | 32 | +20.4 ms | +6.3 / +11.4 / +20.1 / +27.1 / +31.0 | 0.04 ms | 0.08 / 0.18 / 0.47 / 0.97 | 0.38 / 0.64 / 0.87 / 0.99 | 0.88 / 0.94 / 0.97 / 0.99 |
| `beat_this_dbn` | 32 | +20.6 ms | +6.3 / +12.8 / +20.1 / +26.4 / +31.1 | 0.04 ms | 0.08 / 0.18 / 0.47 / 0.97 | 0.38 / 0.67 / 0.86 / 0.99 | 0.88 / 0.93 / 0.97 / 0.99 |
| `dsp_comb` | 29 | +17.2 ms | −43.7 / +8.1 / +17.2 / +21.4 / +28.7 | 1.04 ms | 0.07 / 0.25 / 0.45 / 0.82 | 0.31 / 0.51 / 0.77 / 0.85 | 0.75 / 0.84 / 0.92 / 0.94 |

- **The constant is the annotators' convention, and it varies by song.** The maps sit a
  pooled 20.4 ms after the annotated beats, with an interquartile range of 11.4 to 27.1 ms
  across songs.
  - Track R measured independently where the annotated beats sit relative to the
    spectral-flux onset peaks (`case.json` `beat_onset_lag_ms`). Our per-song offset
    correlates with that at r = 0.98.
  - Against those onset peaks, our maps sit at +6.3 ms, with an interquartile range of 5.5
    to 6.9 ms over the 32 songs.
  - So our position relative to the sound is constant to about ±0.7 ms. The ±8 ms spread
    is where the annotators put their beats.
- **Within a song, our grid runs parallel to the annotated one.** The median within-song
  MAD is 0.04 ms.
- **The 3 ms target cannot be scored against these annotations.** Only 8 % of beats are
  within 5 ms raw, and 38 % after removing one constant. After removing each song's own
  constant it is 88 % within 5 ms and 94 % within 10 ms.
- **The human chose the audible attack, and the maps follow it.** Harmonix's beats are 20 ms
  earlier on average and not consistent from song to song, so they are not a convention to
  copy.
- **Drift is in the annotations, not the maps.** On 20 of 32 songs the offset changes by at
  most 1 ms between the first and last third; on 21, by at most 2 ms. The other 11 drift 3 to
  11 ms against the annotations.
  - Six of them were checked with `m2m.tempo_check`: technologic, comeongethigher,
    allaroundme, venus, alligator and nohands. On these our lag to the song's own onsets
    varies by only 0.3 to 3.5 ms across thirds.
  - The alignment's own drift is at most 2.8 ms.
  - So the annotated grid is slightly off the recording there. The annotations are not
    always a constant grid either: only 18 of 32 songs have every annotated interval
    within 1 % of their median period.
- **The DBN equals the default** to within 0.2 ms on every summary number.
- **`dsp_comb`:**
  - On 3 songs its beats sit on the off-beat, 209 to 304 ms out.
  - After octave correction, its 2 octave songs sit where the default does: 0517
    (half-level) at +6.0 ms against +6.1, and 0374 (double-level) at +26.1 ms against
    +25.3.
- **Spurious tempo changes cost no timing.** The default's maps report a tempo change on 8
  songs, the DBN's on 13. Inside the annotated part, the default's within-song MAD stays at
  most 3.5 ms on those songs. The exception is 0233 (6.8 ms), the alternating 4 + 7 song,
  which fell back to per-bar anchors.

### Downbeat phase and metre

Bar lines are matched to annotated downbeats within 70 ms. "Right" means recall and
precision are both at least 0.9.

| backend | bars right | partly | other bar length | shifted 1 or 2 beats | median downbeat recall / precision |
|---|---|---|---|---|---|
| `beat_this` | 27 | 4 | 1 (3 against 6) | 0 | 1.00 / 1.00 |
| `beat_this_dbn` | 28 | 3 | 1 (3 against 6) | 0 | 1.00 / 1.00 |
| `dsp_comb` | 10 | 5 | 6 | 11 | 0.13 / 0.10 |

Every song the default misses has a metre the vote cannot express:

- **0782 lifeafteryou:** annotated 6 beats per bar (154 BPM in eighths). The vote chose 3;
  it only considers 3 and 4. It finds every annotated bar line (recall 1.00), but half of
  its own are mid-bar.
- **0233 rocknrollnightmare and 0142 indestructible:** bars alternate between 4 and 7
  beats; recall is 0.41 and 0.50. The DBN gets 0233 right (recall 0.97): after the per-bar
  fallback, the anchors follow its bar lines.
- **0474 pleasedontgo:** a single 5-beat bar. After it, our bars are one beat off (recall
  0.80).
- **0724 hotmessdj:** recall 0.90, precision 0.91 (one section shifted).

`dsp_comb` has no downbeat model and shifts the bar by 1 or 2 beats on 11 songs.

### What Tier A could not show

- **Beat level on real music.** Tier A fixes one level per case. On real songs Beat This!
  agrees with human annotators 32 of 32 times (seen data), and `dsp_comb` 27 times.
- **The convention between human beat marks and the sound.** Annotated beats sit about
  20 ms before our attack-aligned maps, with an interquartile range of 16 ms across songs.
  The annotators set it (r = 0.98), not the maps.
- **Real metres.** Tier A has 3/4 and 4/4; BabySlakh adds inserted 2/4 bars. Here 5 of 32
  songs have a 6/8 bar, alternating 4 + 7 bars or a single 5-beat bar, and the global vote
  over 3 and 4 gets all five at least partly wrong.
- **Whole studio songs against a human grid.** Our grid stays parallel to it (median MAD
  0.04 ms). Where the two drift, the measurements point to the annotation.

### Does anything change the recommendation?

No: `beat_this` stays the default.

- **The DBN is still not worth switching to.** It equals the default on level and timing,
  and gets one more song's bars right. But it reports more spurious tempo changes here (13
  maps against 8), and it fails Tier A's tempo-change song.
- **Two priorities change.**
  1. **Metre per segment, with 2 to 7 beats per bar,** is now the largest measured tempo
     gap on real songs (5 of 32). It was a BabySlakh-only issue before.
  2. **Beat level:** keep the override for user song 1 and add no level rule. Add the
     `dsp_comb` disagreement as a warning.
- **The level and bar results for Beat This! are upper bounds** (training data). An unseen
  test needs GTZAN, its held-out set, or new annotations.

## Phase 2 fix: an inserted beat read as a tempo change (`beat_this` 0.4.0)

**The defect** (found by the coordinator on `tier_a_struct@0.2.0`, case `trap`).
- The truth is constant 145 BPM in 4/4.
- The map had three segments: 145, then 151 (the simple-BPM snap; 150.3 between its anchors)
  for beats 124 to 153, then 145 again.
- The middle segment holds 29 beats where the truth has 28. So every bar line after 63.5 s
  was a beat late (index-matched grid_hit 0.49), and the BPM gate failed (5.34).

**Cause: the beat indexing, not the fit.**
- Beat This! hears trap's hi-hat rolls as two beats about 80 ms apart, the first about 50 ms
  early. Right after the rolls it follows every other beat for a stretch, and misses one of
  those beats.
- The local period was the median of nearby intervals between 0.6 and 1.6 periods. In the
  half-time stretch only three such intervals were left, all shortened by the rolls (0.77 to
  0.97 beat). Their median, 0.82 beat, read a 4-beat gap as 5 beats.
- A continuous piecewise-linear fit cannot jump a whole period. So the segmentation absorbed
  the extra beat in a 29-beat segment, one beat off its neighbours: two knots (2 × 3 ln n)
  cost less than the residual of one line.

**Fix (`src/m2m/tempofit.py`).** There are two parts, and each fixes `trap` on its own.
1. **Indexing (`local_periods`, `index_beats`).**
   - The local period now also counts intervals of 2 to 4 periods, as interval / m. A
     half-time stretch therefore keeps its estimates.
   - A double detection (two beats under half a period apart) gives no estimate, and neither
     do the two intervals beside it.
   - Of such a pair, the beat nearer the grid is kept.
2. **Slip check (`find_slip`, `repair_slips`), the safety net the coordinator asked for.**
   It runs after the segmentation, on any segment whose span holds one beat more or fewer
   than its neighbours' common tempo predicts. The neighbours must agree within 1.5 %; a
   first or last segment uses its one neighbour.
   - The slip is placed where a line through the neighbours fits best (Cauchy loss).
   - The beats are re-indexed from there and the fit is redone.
   - The slip is kept only when the penalised misfit is lower. The misfit is the residuals
     capped at max(25 ms, 4σ), over σ². The penalties are 3 ln n per segment and 1 ln n per
     slip.
   - It handles one beat only. A real change survives, because re-indexing does not
     straighten it. The tests use 139 BPM for 6 bars between 145s, and 151 BPM for the last
     24 beats.

With both parts, the slip check fired on none of the 71 benched items (`index_slips` in each
run's `beats.json`), because the new indexing no longer slips on them. With the old indexing
it finds `trap`'s slip at beat 154 and Harmonix 0142's at beat 322.

**Results.** All are `beat_this+lsq+comb` (profile `t_beat_this`). Before is `bc74618`
(main), after is `cbd7f79`. grid_hit matches beat k with beat k; grid_hit_t matches each
true beat with the nearest predicted beat.

| set | commit | gates | bpm_abs_err | downbeat | metre | grid_hit 5/10/20/50 ms | grid_hit_t 5/10/20/50 ms | file |
|---|---|---|---|---|---|---|---|---|
| tier_a_struct@0.2.0 (6) | bc74618 | fail | 0.8908 | 1.000 | 1.000 | 0.875/0.902/0.902/0.903 | 0.875/0.982/0.982/0.985 | `beat_this+lsq+comb/20261208T001454Z_bc74618.json` |
| tier_a_struct@0.2.0 (6) | cbd7f79 | pass | 0.0000 | 1.000 | 1.000 | 1.000/1.000/1.000/1.000 | 1.000/1.000/1.000/1.000 | `beat_this+lsq+comb/20261208T005347Z_cbd7f79.json` |
| tier_a@0.1.1 (33) | bc74618 | pass | 0.0076 | 1.000 | 1.000 | 0.939/0.939/0.939/0.939 | 0.939/0.939/0.939/0.939 | `beat_this+lsq+comb/20261208T002623Z_bc74618.json` |
| tier_a@0.1.1 (33) | cbd7f79 | pass | 0.0076 | 1.000 | 1.000 | 0.939/0.939/0.939/0.939 | 0.939/0.939/0.939/0.939 | `beat_this+lsq+comb/20261208T005841Z_cbd7f79.json` |
| tier_b_harmonix@0.2.0 (32) | bc74618 | – | 0.1209 | 0.844 | 0.875 | 0.072/0.132/0.289/0.655 | 0.073/0.174/0.461/0.940 | `beat_this+lsq+comb/20261208T004740Z_bc74618.json` |
| tier_b_harmonix@0.2.0 (32) | cbd7f79 | – | 0.1120 | 0.844 | 0.875 | 0.072/0.132/0.289/0.654 | 0.073/0.174/0.465/0.945 | `beat_this+lsq+comb/20261208T011904Z_cbd7f79.json` |

- **tier_a (33 items):** the fitted maps are identical on all 33, `song_tempo_change`
  included.
- **tier_a_struct:** only `trap` changes. It now has one segment at exactly 145 BPM, the
  metre margin rises from 0.08 to 1.00, and there are no warnings.
- **Harmonix:** 26 of 32 maps are unchanged and four moved by 1 to 2 samples.
  - 0142_indestructible had a spurious 93.4 BPM segment from 239 s to the end; the
    annotations are constant 90. It is now constant 90.
  - 0233 is still anchored per bar. It lost a 159 BPM segment before the annotations start.
- **Harmonix against the annotations** (`scripts/tempo_vs_annotated_beats.py` on the kept
  charts):
  - the level matches on 32 of 32, and bars are right on 27, before and after;
  - hit rates after removing each song's median go from 0.884 / 0.936 / 0.975 / 0.991 to
    0.887 / 0.939 / 0.978 / 0.993.

**Versions.** The `beat_this` variants go from 0.3.0 to 0.4.0 and `dsp_comb` from 0.2.0 to
0.3.0: both fit through `fit_tempo_map`. All nine are recalibrated on the Tier A clicks, and
the biases are unchanged:
- `beat_this` is −3.95 ms with a spread of 0.07 ms;
- the DBN variant and `dsp_comb` are −3.99 ms;
- the two no-refinement variants are still unstable.

`dsp_comb` and the other variants were not re-benched. The kept work directories are
`shared/cache/track_t/p2_{before,after}/{struct,tier_a,harmonix}` (1.1 GB each).

## What failed or was not built

- **No refinement.** Beat This! peaks, even sub-frame interpolated, give a bias that moves
  by 14.4 ms between 120, 150 and 174 BPM. The 20 ms frame grid aliases differently at each
  tempo. The `+lsq` variants are flagged unstable, not tuned.
- **Beat This! downbeats on clicks, and the accent that fixed them.** Without accent
  evidence, the model's downbeat falls on the beat after the accented click on the Tier A
  click tracks. A loudness-accent term fixes all 30 gated items, for any weight between
  about 1.03 and 2.2 (dev sweep).
  - The plain accent broke human drum grooves: the backbeat snare is the loudest beat. On
    E-GMD mixes, only 19 of 43 clips got the right downbeat with the accent, against 42
    of 43 without it (dev runs, commit `211271e`).
  - Cancelling the 2-beat-periodic part keeps both: 42 of 43 on E-GMD, 33 of 33 on Tier A
    (dev runs, then the result files above).
  - The remaining risk is music whose loudest beat is a single off-beat accent once per bar
    (a one-drop); `beat_this_noaccent` is the variant that measures it.
- **`dsp_comb` octave and phase errors.** It reads click_174 as 87 BPM and song_34 as 69 BPM,
  and both then get the wrong bar phase. On Tier A 0.1.0 it also put song_swing's downbeat
  on the wrong beat; on 0.1.1 that case is right. Equal harmonic weights fixed one case and
  broke song_44; the inverse weights stay.
- **soft_attack (Tier A, ungated).** On the 0.1.1 audio, both Beat This! and the onset
  envelope place the bowed notes' beats 68 to 131 ms after the note starts. The refined
  grid is only 13 ms from the detector's own line. The perceptual attack of a slow bowed
  note is late; whether charts should follow the note start (the truth convention) or the
  attack needs human taps to decide. In 0.1.0 the note-off step put a false onset just
  before each note, which hid this (+4.6 ms then).
- **Per-bar fallback on detector RMS.** The first rule fell back when the detector's
  residual RMS exceeded 20 ms. It fired on soft_attack, where the detector wanders but the
  music does not, and per-bar anchors from those beats were worse than the constant grid.
  It was replaced by the envelope self-check (step 7).
- **`beat_this+coherent_decoder` and tempo changes.** madmom's DBN smooths a step change in
  tempo over about 4 beats. The segmentation then misplaces the knot, and the map falls
  back to per-bar anchors on song_tempo_change, the variant's only Tier A failure. Two
  possible fixes, neither tried:
  - relocate knots before refinement, not after;
  - let the refinement search the period further from the least-squares line.

  The semi-Markov and masked-diffusion decoders from the notes were not built.
- **`learned_timing` (optional)** was not built: `redline-v1`'s licence is not stated and the
  refinement already reaches the target on Tier A.
- **Metre per segment.** The brief asks for the downbeat phase and beats per bar per segment.
  The vote is global: one metre and one phase per song. Songs with inserted 2/4 bars
  (BabySlakh Track00005 and Track00017) get the metre wrong after the first irregular bar.

## Open questions and notes for the coordinator

- **Tempo tolerances in the bench.** `bench/BENCHMARK.md` asks for 5, 10, 20 and 50 ms,
  but the tempo metrics are means and percentiles. The tolerance columns above are shares
  of items, computed from the per-item `beat_offset_err_ms` in the `.items.json` files.
  Proposal for `main`: `grid_hit_{5,10,20,50}ms`, the share of truth beats within the
  tolerance of the predicted grid, pooled over items.
- **Tier B truth is not the sound.**
  - BabySlakh truth is MIDI time; the sampled instruments add latency and attack time.
    Songs at the right tempo level show a constant per-song beat offset (median +4.7 ms,
    interquartile range +2.9 to +10.3 ms, 13 songs), which is the renderer, not the map.
  - E-GMD truth is the metronome, and drummers play ahead of it.
  - So neither set can check 3 ms against the audio. That needs onset-annotated beats or
    human taps (Tier C charts).
- **Beat 0 on clips.** E-GMD clips start on a click, and a drummer ahead of the click
  starts before sample 0. Beats up to 40 ms before the start now count; whole-bar offsets
  remain on a few clips (see the table).
- **Metre per segment and irregular bars** are not produced: one metre and phase per song.
  The format supports several `time_signatures`; a bar-level decoder that allows 2- and
  3-beat bars with a change penalty would fix BabySlakh Track00005 and Track00017.
- **`gates_passed` in the `44684cd` files** includes Tier A's event-timing gate (p99 under
  12 ms), computed with the matching from before 135f62d. Tempo does not depend on it.
  - The tables' "tempo gates" column recomputes the tempo part from the per-item rows:
    offset, BPM, downbeat and metre on every gated item. It agrees with the files'
    `gates_passed` for every Tier A variant.
  - The default was re-run at `7e432e0`, after the matching change, so its file carries a
    current `gates_passed`.
- **Oracle stems against MP3 audio (stage 0 or Tier A, not tempo).**
  `m2m bench --oracle stems` stops on song_34's MP3 variants:
  `true stem .../song_34/stems/drums.flac is not aligned with the canonical audio`.
  - The MP3 decodes to 1,243,055 samples and the stem has 1,243,045: the decoder adds 10
    samples.
  - The drum-stem variant was therefore benched on the flac variants only (`--variants
    flac`).
  - Either the alignment check should allow the decoder's padding, or the oracle should
    trim it.
- **Real-music beat truth.** Done with track R's `tier_b_harmonix@0.2.0`; see "Follow-up"
  above. Beat This! was trained on the Harmonix Set, so an unseen real-music test still
  needs GTZAN or new annotations.
- **Human taps for Tier C.** The sync question that remains needs ears. A few people
  tapping along to the Tier C songs, or a charter syncing them, would give the human-sync
  offset; `python -m m2m.tempo_check --click` renders the map's metronome over the audio for
  a by-ear check.
- **`m2m bench` on real songs (Harmonix).**
  - **`soft` flag:** the bench stopped with `KeyError: 'soft'`, because the Harmonix index
    has no `soft` key. `b5e80db` reads a missing flag as gated (`bench.py`, two lines).
  - **Beat numbering:** the bench's tempo metrics compare beat k of the prediction with
    beat k of the truth: `offset_err_ms`, `grid_err_*` and `grid_hit_*`. On real uploads
    the numbering rarely agrees. 0483's video has 16 s before the annotated audio, and our
    beat 0 is the first downbeat of the whole upload. So the default reads
    `grid_hit_{5,10,20,50}ms` = 0.07 / 0.13 / 0.29 / 0.66, although its grid is within
    0.04 ms (MAD) of the annotations.
  - **`bpm_abs_err`** averages over every annotated interval, so one irregular interval
    dominates: 0483's first annotated interval is 113 BPM in a 90 BPM song.
  - **Proposal:** time-matched hit rates and a median BPM, as in
    `scripts/tempo_vs_annotated_beats.py`.
- **Harmonix work directories.** `shared/cache/track_t/harmonix_work/` (2.6 GB) holds the
  kept per-song work for the three runs. That includes each song's canonical audio, inside
  `shared/` as the rules require. The analysis reads only `chart.json`, so the
  `00_audio/audio.flac` files can be deleted when space is needed.
- **Licences.** The Beat This! checkpoint `final0` (sha256 `8c328b45…8331`) is
  `unverified`; the code is MIT. madmom (DBN variant only) is BSD for code; its CC BY-NC-SA
  data and model files are not used. BabySlakh is CC BY 4.0 (Zenodo 4603870): 757 MB
  downloaded, md5 checked against Zenodo, extracted to `shared/datasets/babyslakh_16k`
  (1.7 GB), archive deleted.
- **`dsp_comb` on Tier C** splits off the last 17 beats (an outro with weak onsets) at
  149.52 BPM. Harmless (the lag stays within 0.6 ms) but untidy.
- **Shared code I did not change.** `--beats-per-bar` is not on the CLI; the override reads
  `beats_per_bar` from its params (profile or `with_overrides`). Adding the flag means
  editing `cli.py` and `pipeline.py`, which are shared.
