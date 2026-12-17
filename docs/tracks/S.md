# Track S: separation and its effect on timing

Status: final for Phase 1 (2026-12-07). Tier B was cut to seven grooves (Datasets); the
limited mixes and the loudness test are deferred to Phase 2. Version 2 task 2 (2026-12-09,
a kick layered on an 808: the level gate) is the first section below, and task 1
(2026-12-08, kick timing on 808s: the band guard and the 808 set) is the second; the rest of
the report is Phase 1's.

## Version 2: a kick layered on an 808 (the level gate)

Version 2 task 2 (2026-12-09), open question 8. Code at 2baf825 on main 202fb7f; every
measurement below is at that commit. After the rebase onto 0ae98c0 (`m2m run`'s tempo-level
flags; no file in common) that commit is 48f7d0b, and result files keep the name 2baf825.
They ran in track S's own hard-linked work directories
(`shared/cache/track_s/work`, `shared/cache/track_s/work_user_song_1`). Comparisons and user song 1
charts are in `shared/cache/track_s/layered/`, the evidence in
`shared/results/S/diagnostics/level_gate.json` (`scripts/s_level_gate.py`).

**Recommended default: `profiles/modular_drums_guard_gate.yaml`.** It is the current default
(`modular_drums_guard`) with one setting added (`timing_level_gate_db: 15`).

- **`layered_130`:** it puts the kicks back (kick F1@5 0.788 -> 0.909, p95 10.95 -> 3.69 ms;
  `no_separation` 0.889 / 4.67 ms).
- **Tier B:** drums are better at 5, 10 and 20 ms and equal at 50 ms (paired intervals: F1@5
  +0.004 to +0.010, p95 -1.17 to -0.20 ms on 32 songs, and the same on the 26 unflagged),
  kicks and snares most.
- **Everything else:** Tier A, the structured songs, the four other 808 cases, and user song 1's
  kicks and snares are unchanged or better.
- **The one cost:** one Tier B cymbal (F1@5 interval -0.003 to 0).

### Cause: the separator smears the kick backwards

`layered_130`'s 46 kicks that ADTOF finds within 50 ms of a true kick, timed each way and
compared with the true kick:

| timing | within 2 ms | within 5 ms | median | p95 of the absolute error |
|---|---|---|---|---|
| ADTOF (the detector) | 0.63 | 0.96 | -1.47 ms | 4.7 ms |
| `stem_band`, separated drum stem | 0.59 | 0.85 | -0.41 ms | 10.9 ms |
| `stem_band`, true drum stem | 0.91 | **1.00** | -0.03 ms | 2.1 ms |
| `stem` (full band), separated drum stem | 0.93 | 0.96 | -0.15 ms | 2.2 ms |
| `mixture` (kick band) | 0.76 | 0.80 | +0.62 ms | 15.2 ms |
| `mixture_full` | 1.00 | 1.00 | -0.09 ms | 1.1 ms |

- **Not 808 bleed.** At each kick, the separated drum stem's kick band holds the same power
  as the true drum stem's (median -0.3 dB; p10 -0.9 dB, p90 +0.3 dB).
- **Not the bias.** `stem_band` with the same bias is within 5 ms on every kick of the true
  drum stem.
- **The separated stem's attack.** All seven misses are early, by 7.4 to 15.6 ms. In the true
  drum stem the kick band is silent until the kick, then reaches within 12 dB of its peak in
  4 ms. BS-RoFormer's drum stem ramps up over the 20 ms before the kick, starting from silence.

The kick at 4.292 s, where `stem_band` is 13.1 ms early (band level: kick-band power summed
over +-2 ms, dB):

| ms from the kick | -20 | -16 | -12 | -8 | -4 | 0 | +4 |
|---|---|---|---|---|---|---|---|
| band level, separated drum stem | -22.0 | -8.1 | +1.9 | +9.6 | +22.9 | +32.0 | +35.3 |
| band level, true drum stem | silent | silent | silent | -34.3 | +25.9 | +35.7 | +37.7 |
| flux, separated | 0.09 | **1.15** | 0.30 | 0.16 | 0.41 | 0.29 | 0.07 |
| flux, true | 0 | 0 | 0 | 0 | **11.78** | 0.83 | 0.05 |

**Why the maximum lands early.** The envelope is a log flux (log1p(100 x magnitude)). So the
first rise out of silence at -16 ms, at -8 dB, counts for more than the smeared attack, and
the maximum lands there.

**When it happens.** The separator smears where the kick starts with an 808 in another stem.
In the other four 808 cases the drum stem holds no kick (the guard keeps ADTOF's time
there). On Tier A's separated drum stems, the gate below moves 8 of 762 kicks the same way:
about 8 ms later, onto the kick.

**Why not the full band.** The full-band drum stem gets these kicks right (0.96 within 5 ms),
but on Tier B it gives up the kick gain (version 1: kicks F1@5 0.55 against 0.77). So the fix
stays in the band.

### The fix: the level gate

**The setting.** `timing_source.refine(..., level_gate_db)`, lattice setting
`timing_level_gate_db` (default `None`: off), applies to `stem` and `stem_band`. The envelope
maximum is taken only among the frames after which the band is loud.

**The rule.** For a candidate frame, take the band level of the frame half an FFT later: 256
samples, 6 frames at the 1 ms hop. That is the window that begins at the candidate frame, so
it holds the attack. Its level must be within `level_gate_db` of the loudest frame in the
refinement window.

**Why a lag.** A plain threshold on the candidate frame's own level does not work. With
centred 11.6 ms frames, the flux peaks while the attack is still at the window's edge, so on
true stems the chosen frame sits a median 28.5 dB under the window's loudest frame (Tier A
kicks). Any useful
threshold would then move true-stem times.

**What it changes.** Where the gate rejects nothing, the result is exactly the plain
maximum. `lattice.json` counts the hits it moves per class (`level_gate`).

**Why 15 dB.** It is the lowest gate that moves no time on any true stem of the synthetic
sets. So `calibration/timing_source.json`, measured on Tier A's true stems without the gate,
still holds. Share of true-stem `stem_band` times each gate moves by more than 0.5 ms:

| true drum stem | 10 dB | 12 dB | 15 dB | 20 dB |
|---|---|---|---|---|
| Tier A and the structured songs (kick, snare, hi-hat) | 0.002 or less | 0.001 or less | 0 | 0 |
| 808 set: the four 808 cases' kicks (186) | 0.032 | 0.011 | 0 | 0 |
| 808 set: `layered_130` | 0 | 0 | 0 | 0 |
| Tier B (real drums): kick / snare | 0.076 / 0.074 | 0.051 / 0.051 | 0.028 / 0.034 | 0.009 / 0.010 |

**The trade-off.** On the separated stems, the gate's effect on `layered_130` is flat from 12
to 20 dB. Tier B's gains grow as the gate drops. A proxy for that (errors to the nearest true
hit of the class, not one-to-one matching), with the band guard on throughout:

| separated drum stem, within 5 ms / p95 (ms) | detector | no gate | 10 dB | 12 dB | **15 dB** | 20 dB |
|---|---|---|---|---|---|---|
| `layered_130` kick (46) | 0.957 / 4.7 | 0.848 / 10.9 | 0.957 / 2.8 | 0.957 / 2.8 | **0.978 / 3.7** | 0.957 / 4.2 |
| Tier A kick (762) | 0.996 / 3.2 | 0.974 / 2.2 | 0.980 / 2.1 | 0.980 / 2.1 | **0.980 / 2.1** | 0.980 / 2.1 |
| Tier B kick (1479) | 0.538 / 16.4 | 0.853 / 18.2 | 0.876 / 16.0 | 0.876 / 16.0 | **0.870 / 16.5** | 0.860 / 17.2 |
| Tier B snare (1364) | 0.770 / 11.2 | 0.888 / 11.6 | 0.935 / 5.8 | 0.921 / 8.3 | **0.908 / 9.2** | 0.894 / 10.7 |
| Tier B hi-hat (2258) | 0.569 / 14.7 | 0.845 / 14.0 | 0.860 / 13.4 | 0.851 / 13.7 | **0.846 / 14.0** | 0.845 / 14.0 |
| Tier B cymbal (1210) | 0.525 / 17.4 | 0.813 / 19.9 | 0.817 / 18.9 | 0.813 / 19.8 | **0.812 / 19.9** | 0.813 / 19.9 |
| Tier B tom (143) | 0.776 / 7.3 | 0.783 / 19.1 | 0.769 / 19.1 | 0.776 / 20.0 | **0.783 / 19.1** | 0.783 / 19.1 |
| user song 1 hi-hat (667, to the grid) | 0.876 / 10.2 | 0.901 / 11.8 | 0.921 / 11.6 | 0.912 / 11.6 | **0.907 / 11.6** | 0.903 / 11.8 |

10 or 12 dB would gain more on Tier B snares, but they move true-stem 808 kicks, so 15 dB was
chosen. The 808 set's other kicks, snares and hi-hats, Tier A's snares and hi-hats, the
structured songs, and user song 1's kicks and snares are the same at every gate (within 0.001).

**Where the 15 dB gate fires on the separated drum stem.** Rarely: 3 % of hits at most. 100 of
its 110 firings move the time later:

| set | class | moved / hits | median move | within 5 ms: before / after / detector |
|---|---|---|---|---|
| `layered_130` | kick | 8 / 46 | +8.5 ms | 0.25 / **1.00** / 1.00 |
| Tier A | kick | 8 / 762 | +8.0 ms | 0.38 / **1.00** / 1.00 |
| structured songs | kick | 1 / 806 | +8.6 ms | 0.00 / **1.00** / 1.00 |
| Tier B | kick | 44 / 1479 | +17.8 ms | 0.11 / **0.64** / 0.45 |
| Tier B | snare | 35 / 1364 | +13.1 ms | 0.06 / **0.86** / 0.60 |
| Tier B | hi-hat | 6 / 2258 | +4.9 ms | 0.00 / 0.50 / 0.17 |
| Tier B | cymbal | 1 / 1210 | +10.6 ms | 1.00 / 0.00 / 0.00 |
| user song 1 | hi-hat | 7 / 667 | +5.4 ms | 0.00 / 0.57 / 0.71 |

**On real drums it also fires on the true stem.** On Tier B's true drum stems the gate fires
on 43 kicks and 52 snares (2.8 % and 3.4 %), and those times improve. True-stem time within
5 ms of the true hit:

- kicks: 0.14 -> 0.63;
- snares: 0.12 -> 0.87.

**What precedes those hits.** In the truth, 30 of the 52 snares and 23 of the 43 kicks have
another drum hit (mostly hi-hats and cymbals) within 30 ms before them. The rest have none
annotated. This fits a quieter onset in the band rising out of silence ahead of the louder
hit, but it was not checked hit by hit.

**What that means.** On real kits the gate does more than undo the separator: it keeps the
maximum on the loud hit and off a quieter onset just before it. The biases are unaffected:
the gate never fires on Tier A's true stems, where they are measured.

### Measurements (before: `modular_drums_guard`; after: `modular_drums_guard_gate`; 2baf825)

**Tier A gates:** `m2m bench --track S --keep-work shared/cache/track_s/work --reuse-work`.
Result files: `shared/results/S/<profile>/20261209T18*_2baf825.json`.

| set | profile | F1 5 / 10 / 20 / 50 ms | p95 | gate p99 | gates |
|---|---|---|---|---|---|
| tier_a (33) | guard | 0.675 / 0.676 / 0.676 / 0.679 | 1.45 ms | 2.28 ms | pass |
| | gate | 0.676 / 0.676 / 0.676 / 0.679 | 1.40 ms | 2.17 ms | pass |
| tier_a_struct, flac (6) | guard | 0.704 / 0.705 / 0.705 / 0.705 | 1.18 ms | 2.58 ms | pass |
| | gate | 0.704 / 0.705 / 0.705 / 0.705 | 1.18 ms | 2.54 ms | pass |

- **Tier A kicks** (the 8 hits above): F1@5 0.968 -> 0.975, p95 1.72 -> 1.56 ms.
- **Structured songs** (`phase2_compare`): drums F1@5 0.9213 -> 0.9215, p95 1.70 ms both.

**Tier B drums:** `scripts/phase2_compare.py`, flac, paired song-resampled intervals.

| songs | profile | F1 5 / 10 / 20 / 50 ms | p95 | F1@5 diff | p95 diff |
|---|---|---|---|---|---|
| 32 | guard | 0.673 / 0.721 / 0.770 / 0.793 | 14.82 ms | | |
| 32 | gate | **0.680 / 0.726 / 0.772** / 0.793 | **14.29 ms** | +0.004 to +0.010 | -1.17 to -0.20 ms |
| 26 unflagged | guard | 0.753 / 0.802 / 0.847 / 0.863 | 12.60 ms | | |
| 26 unflagged | gate | **0.760 / 0.807 / 0.849** / 0.863 | **12.13 ms** | +0.004 to +0.009 | -1.07 to -0.14 ms |

The F1@10 and F1@20 intervals are above zero too (32 songs: +0.003 to +0.009, and +0.001 to
+0.003).

**Tier B per class:** `scripts/s_compare_classes.py`, 32 songs.

| class | guard: F1 5 / 10 / 20 / 50, p95 | gate: F1 5 / 10 / 20 / 50, p95 | F1@5 diff | p95 diff |
|---|---|---|---|---|
| kick | 0.728 / 0.771 / 0.815 / 0.853, 17.88 ms | **0.742 / 0.786 / 0.820** / 0.854, **16.47 ms** | +0.007 to +0.021 | -4.78 to -0.02 ms |
| snare | 0.629 / 0.669 / 0.702 / 0.709, 11.58 ms | **0.644 / 0.679 / 0.705** / 0.709, **9.18 ms** | +0.006 to +0.026 | -4.25 to -0.34 ms |
| hi-hat | 0.679 / 0.734 / 0.788 / 0.804, 14.05 ms | 0.680 / 0.734 / 0.788 / 0.804, 14.04 ms | 0 to +0.002 | -0.16 to 0 ms |
| cymbal | 0.704 / 0.750 / 0.823 / 0.865, 19.56 ms | 0.704 / 0.749 / 0.823 / 0.865, 19.56 ms | -0.003 to 0 | 0 |
| tom | 0.411 / 0.481 / 0.499 / 0.525, 19.11 ms | identical | 0 | 0 |

- **Unflagged 26:** kicks 0.790 -> 0.807 (+0.010 to +0.024), p95 14.56 -> 12.27 ms. Snares
  0.718 -> 0.728 (+0.003 to +0.017), p95 9.23 -> 8.33 ms. Hi-hats +0.001. Cymbals and toms
  identical.
- **The cymbal cost** is in a flagged song. The gate moves one cymbal on Tier B (table
  above).

**808 set:** `phase2_compare`, 5 cases, flac.

| profile | drums F1 5 / 10 / 20 / 50 ms | p95 | kicks F1@5 | kicks p95 |
|---|---|---|---|---|
| guard | 0.959 / 0.962 / 0.965 / 0.965 | 2.96 ms | 0.896 | 4.51 ms |
| gate | **0.964 / 0.964** / 0.965 / 0.965 | **2.82 ms** | **0.920** | **4.07 ms** |
| `no_separation` | 0.963 / 0.965 / 0.965 / 0.965 | 2.94 ms | 0.916 | 4.19 ms |

- **Paired intervals** (gate minus guard): drums F1@5 0 to +0.017; kicks 0 to +0.073. Only 5
  cases.
- **The other four 808 cases** are identical item for item in the bench: same F1 and p95.
- **Bench:** every profile fails only the tempo gate (beat_this's 75 BPM on the two 150 BPM
  cases, open question 9). Timing p99 4.30 -> 3.78 ms.

`layered_130` alone, kicks scored from each profile's chart (`phase2_compare`'s matching):

| profile | F1 5 / 10 / 20 / 50 ms | p95 |
|---|---|---|
| guard | 0.788 / 0.869 / 0.929 / 0.929 | 10.95 ms |
| gate | **0.909** / 0.909 / 0.929 / 0.929 | **3.69 ms** |
| `no_separation` | 0.889 / 0.929 / 0.929 / 0.929 | 4.67 ms |

**user song 1:** `m2m run ... --bpm 150 --work shared/cache/track_s/work_user_song_1`. Each event's
distance from the grid sample of its snapped beat:

| class | guard: median / p95, within 2 ms | gate |
|---|---|---|
| kick (239) | 0.69 / 3.86 ms, 0.862 | identical |
| snare (47) | 0.38 / 0.98 ms, 0.979 | identical |
| hi-hat (667) | 0.94 / 8.91 ms, 0.858 | 0.94 / **8.62** ms, **0.864** |
| tom (2) | 0.42 / 0.75 ms | identical |
| all events: residual p95 / p99 | 7.12 / 17.57 ms | **6.76 / 16.57** ms |
| off-grid events | 17 | 16 |

- **What stays the same:** the 955 events, the notes per tier, the offsets, the sections,
  and repeat consistency (easy 0.917).
- **What changes:** 7 hi-hats move.
- **The guard at this commit** reproduces task 1's chart event for event.

### Versions and caches, and the lattice

- **No version bumps or recalibration.** The gate is an opt-in setting (default `None`), so
  no backend version changes. `calibration/timing_source.json` is not re-measured, since at
  15 dB the gate moves no time on Tier A's true stems.
- **`lattice.py` changed** (track E also works there):
  - the new key `timing_level_gate_db` in `DEFAULTS`;
  - its validation in `settings()`: a positive number, with `timing_source` `stem` or
    `stem_band`;
  - one more argument to `ts.refine`;
  - a per-class count and the stats key `level_gate`.

  Nothing else in the lattice changed; the rule itself is in `timing_source.py`.
- **Caches:** both files' hashes are in the lattice's cache key, so every profile re-runs its
  lattice and later stages once after the merge (seconds per song). Separations, tempo and
  events stay cached.

### Not covered

- **No real song with a layered kick has been measured.** user song 1's 808s carry no kick in
  the drum stem (the gate moves no kick there). In `layered_130` the kick and the 808 start
  on the same sample; real productions may offset the layers by a few ms.
- **The firing analysis is a proxy.** The tables of where the gate fires use errors to the
  nearest true hit, not one-to-one matching. The profile comparisons use matching.

## Version 2: kick timing on 808s (the band guard)

Version 2 task 1 (2026-12-08): on user song 1 the default (`modular_drums`) moves kicks off
the beat (docs/tier_c/user_song_1.md, "The failure"). Fix and measurements at 15d2b66, on main
55422ab; after the rebase onto 3df7890 (docs/DECISIONS.md only) that commit is c470365, and
result files keep the name 15d2b66.

**Recommended default: `profiles/modular_drums_guard.yaml`.** It is
`modular_drums` with one setting added (`timing_band_floor_db: -20`). Every drum hit is still
timed on BS-RoFormer's drum stem in its own band, except where that band of the drum stem
holds less than -20 dB of the mixture's power around the hit; there ADTOF's time stays. On
user song 1 it puts the kicks back on the grid (median 0.69 ms, as without separation). On the
808 set it recovers almost all of the loss (drums F1@5 0.832 -> 0.959; `no_separation`
0.963). On Tier A and the structured songs it changes nothing. On Tier B it keeps the kick
gain exactly and is equal or better on every key, except a 0.08 ms rise in snare p95
(interval 0 to +0.49 ms); the paired intervals are below.

### Cause: the 808 is not in the drum stem

BS-RoFormer puts user song 1's 808s in the bass stem. Power in the kick band (20-250 Hz) within
+-30 ms of each of the 239 kicks, each stem relative to the mixture
(`diagnostics/band_guard.json`):

| stem | median | p10 / p90 |
|---|---|---|
| bass | -0.1 dB | -0.2 / 0.0 |
| vocals | -22.1 dB | -37.3 / -17.1 |
| other | -50.4 dB | -63.8 / -43.2 |
| **drums** | **-71.8 dB** | -85.2 / -31.7 |
| guitar, piano | under -100 dB | |

So `stem_band` looks for each kick's attack in a band that holds only bleed, 27 to 93 dB
under the mixture, and the envelope maximum it finds is noise: 80 of the 239 kicks move by
more than 10 ms, both ways. There is no 808 body peaking late in the drum stem; there is no
808 there at all. The per-class biases are not the cause (they were measured on Tier A with
true stems, and no bias can put a missing kick back), so `calibration/timing_source.json`
stays as it is.

The same happens, less often, to other classes and on real kits: 56 of user song 1's 667 hi-hats
and 13 % of Tier B's toms have no energy in their band of the drum stem, and `stem_band`
moves those wrongly too (the guard table below).

### The fix: the band guard

`m2m.timing_source.refine(..., band_floor_db)`: before timing an event on its stem (`stem`
or `stem_band`), it compares the stem's power in the event's band with the mixture's, over
the frames of the refinement window around the detector's time
(`timing_source.band_rel_db`). Under the floor, the event keeps the detector's time
(`timing_source: "detector"` in the chart). In the lattice this is the setting
`timing_band_floor_db` (default null, off; it requires `timing_source` `stem` or
`stem_band`); `lattice.json` counts the guarded events per class (`band_guard`). With the
setting off nothing changes: `modular_drums` at 15d2b66 gives user song 1 the same 955 events,
sample for sample, as the coordinator's run at ef41e64, and identical Tier A and
structured-song metrics.

**Why -20 dB.** The drum stem's power in each ADTOF hit's band relative to the mixture's
(+-30 ms), every hit of every item in the Phase 2 work directory and user song 1:

| set | class | hits | 1st percentile | median | max | under -20 dB |
|---|---|---|---|---|---|---|
| user song 1 | kick | 239 | -91.1 | -71.8 | **-27.1** | 1.000 |
| user song 1 | hi-hat | 667 | -78.8 | -0.6 | 0.0 | 0.084 |
| user song 1 | snare | 47 | -17.5 | -5.1 | -1.7 | 0 |
| user song 1 | tom | 2 | | -55.1 | -20.3 | 1.000 |
| tier_a_808 | kick | 239 | -116.5 | -92.9 | -1.4 | 0.799 |
| tier_a_808 | snare / hi-hat | 72 / 724 | -200 / -0.1 | -0.1 / 0.0 | 0.0 | 0.028 / 0 |
| Tier B | kick | 1547 | **-7.2** | -1.1 | 1.4 | 0.001 |
| Tier B | snare | 1442 | -18.1 | -1.8 | 0.2 | 0.003 |
| Tier B | hi-hat | 2941 | -11.8 | 0.0 | 0.0 | 0.001 |
| Tier B | cymbal | 1314 | -8.6 | -0.4 | 0.0 | 0 |
| Tier B | tom | 365 | -100.1 | -5.4 | 0.0 | 0.129 |
| tier_a | kick / snare / hi-hat | 771 / 530 / 2485 | -2.8 / -1.8 / 0.0 | -0.4 / -0.3 / 0.0 | 1.0 | 0.003 / 0 / 0 |
| tier_a_struct | kick / snare / hi-hat / tom | 850 / 690 / 3248 / 53 | -3.6 or higher | -0.9 to 0.0 | 1.2 | 0 |

(The 808 set's kicks that pass are the layered control's, whose drum stem keeps its kick.)

Real kicks sit within a few dB of the mixture (Tier B's 1st percentile -7.2 dB) and user song 1's
808 kicks at -27 dB or less, so -20 dB leaves 7 dB of margin to the highest 808 and 13 dB
to the 1st percentile of real kits. It catches at most 0.3 % of the kicks, snares, hi-hats
and cymbals on Tier A, the structured songs and Tier B.

**What the guard catches is better at the detector's time.** Error to the nearest true event
of the same class (user song 1: to the nearest 16th of the 150 BPM grid), for hits with a target
within 50 ms; a proxy, not one-to-one matching:

| set | class | guarded | hits | within 5 ms: detector / `stem_band` | median ms | p95 ms |
|---|---|---|---|---|---|---|
| user song 1 | kick | yes | 239 | **0.962** / 0.477 | 0.69 / 5.29 | 3.9 / 23.5 |
| user song 1 | hi-hat | yes | 56 | **0.607** / 0.071 | 2.75 / 23.62 | 38.8 / 45.9 |
| user song 1 | hi-hat | no | 611 | 0.900 / **0.928** | 1.40 / 0.94 | 8.0 / 8.0 |
| user song 1 | tom | yes | 2 | **1.000** / 0.000 | 0.42 / 12.51 | |
| tier_a_808 | kick | yes | 186 | **1.000** / 0.274 | 2.03 / 18.68 | 4.1 / 28.1 |
| Tier B | tom | yes | 38 | **0.579** / 0.184 | 4.54 / 16.08 | 7.5 / 28.1 |
| Tier B | tom | no | 105 | 0.848 / 0.857 | 2.11 / 0.59 | 6.9 / 20.6 |
| Tier B | snare | yes | 4 | 0.250 / 0.000 | 6.93 / 7.24 | |
| Tier B | hi-hat / kick | yes | 2 / 1 | equal | | |
| Tier B | kick | no | 1478 | 0.539 / **0.854** | 4.54 / 1.54 | 16.4 / 17.9 |

Wherever the guard fires, the detector's time is at least as good, and on user song 1, the 808
set and Tier B's toms much better; where it does not fire, nothing changes.

**Rejected.**
- An agreement guard (keep the detector's time when `stem_band` moves a kick more than G
  ms) fixes user song 1 only by giving up Tier B: there the moves that help are 3 to 12 ms, the
  same size as the harmful ones on user song 1. Kicks within 5 ms of a target:

| set | kicks | detector | `stem_band` | band guard | agree 3 ms | agree 5 ms | agree 8 ms | agree 12 ms |
|---|---|---|---|---|---|---|---|---|
| user song 1 | 239 | 0.962 | 0.477 | **0.962** | 0.958 | 0.950 | 0.841 | 0.741 |
| tier_a_808 | 232 | 0.991 | 0.388 | **0.970** | 0.991 | 0.987 | 0.953 | 0.927 |
| Tier B | 1479 | 0.538 | 0.853 | **0.853** | 0.547 | 0.588 | 0.703 | 0.790 |
| tier_a | 762 | 0.996 | 0.974 | 0.974 | 0.996 | 1.000 | 1.000 | 0.997 |
| tier_a_struct | 806 | 0.993 | 0.998 | 0.998 | 0.993 | 0.995 | 0.996 | 0.998 |

- `hybrid` or full-band `stem` for kicks: fine on user song 1 (`hybrid` median 0.73 ms from the
  grid, p95 3.59), because both fall back to the full-band drum stem, which holds hi-hats
  and clicks on the grid there; on Tier B the full band keeps little of the kick gain
  (kicks within 5 ms of a target: `stem` 0.58, `stem_band` 0.85, the detector 0.54).
- The band-limited mixture for kicks: its kick band is the 808 itself, and on user song 1 it puts
  kicks a median 8.35 ms off the grid (p95 30.5). Why its flux peaks there was not
  investigated.
- Not tried: timing kicks on the rise of the envelope, or a narrower or higher kick band.
  The drum stem's kick band is empty on user song 1, so no feature of it can help there, and a
  higher band (the beater click) is where the drum stem's hi-hats and snares are.

### The 808 set (`tier_a_808@0.1.0`)

`m2m synth808` (`src/m2m/synth_808.py`) writes five trap-style songs to
`shared/datasets/tier_a_808/` in Tier A's layout, 16 bars each (2.4 minutes, 263 kicks, 212
of them 808s), with Tier A's hi-hat, snare and pad sounds; Tier A's generator is unchanged. Each 808
is a `kick` on the `drums` stem with its truth at the tone's first sample: a sine whose
pitch falls from 2.5 times the note to the note in about 30 ms, decaying with a time constant of 0.6 to 0.9 s,
cut by the next 808 (monophonic, 5 ms fade).

| case | BPM | 808 |
|---|---|---|
| `sine_150` | 150 | clean sine (user song 1's tempo) |
| `dist_140` | 140 | saturated (tanh, drive 4) |
| `click_160` | 160 | with a 1.5-6 kHz click on top |
| `layered_130` | 130 | control: a Tier A kick on the drum stem, the 808 on the bass stem (truth: bass notes) |
| `limited_150` | 150 | `sine_150`'s kind of material 12 dB into a look-ahead limiter: -8.6 LUFS, true peak +1.2 dBTP (user song 1: -7.0, +0.7) |

BS-RoFormer behaves as on user song 1: every 808 goes to the bass stem (drum stem's kick band
92 to 95 dB under the mixture, median per case), and the guard catches every kick of the
four 808 cases. In the control, the drum stem keeps the Tier A kick (-5.2 dB) and the guard
rightly does not fire; there `stem_band` is worse than the detector (kicks within 5 ms of a
true kick 0.81 against 0.92, p95 14.7 against 9.6 ms), which the guard does not fix (Open
questions 8; task 2's level gate, the section above, does).

| case | kicks (truth / ADTOF) | guarded | within 5 ms: detector / `stem_band` / guard |
|---|---|---|---|
| `sine_150` | 53 / 42 | 42 | 1.00 / 0.33 / 1.00 |
| `dist_140` | 53 / 50 | 50 | 1.00 / 0.20 / 1.00 |
| `click_160` | 54 / 50 | 50 | 1.00 / 0.34 / 1.00 |
| `limited_150` | 52 / 49 | 49 | 0.90 / 0.20 / 0.90 |
| `layered_130` | 51 / 48 | 0 | 0.92 / 0.81 / 0.81 |

(Per detected kick, to the nearest true kick; `limited_150`'s other 10 % are ADTOF kicks with
no true kick within 50 ms, the same for every rule.)

### Measurements (before: `modular_drums`; after: `modular_drums_guard`; same commit)

Tier A gates (`m2m bench --track S --keep-work shared/cache/phase2/work --reuse-work`):

| set | profile | F1 5 / 10 / 20 / 50 ms | timing p95 | gate p99 | gates |
|---|---|---|---|---|---|
| tier_a (33) | `modular_drums` | 0.675 / 0.676 / 0.676 / 0.679 | 1.45 ms | 2.28 ms | pass |
| tier_a (33) | `modular_drums_guard` | identical (every metric) | 1.45 ms | 2.28 ms | pass |
| tier_a_struct flac (6) | `modular_drums` | 0.704 / 0.705 / 0.705 / 0.705 | 1.18 ms | 2.58 ms | pass |
| tier_a_struct flac (6) | `modular_drums_guard` | identical (every metric) | 1.18 ms | 2.58 ms | pass |
| tier_a_808 flac (5) | `modular_drums` | 0.731 / 0.740 / 0.779 / 0.849 | 24.20 ms | 27.54 ms | fail: timing, tempo |
| tier_a_808 flac (5) | `modular_drums_guard` | 0.843 / 0.847 / 0.849 / 0.849 | 2.53 ms | 4.30 ms | fail: tempo |
| tier_a_808 flac (5) | `no_separation` | 0.847 / 0.849 / 0.849 / 0.849 | 2.92 ms | 4.22 ms | fail: tempo |

Result files in `shared/results/S/`: `modular_drums/20261208T135520Z`, `T135609Z`,
`T141219Z`; `modular_drums_guard/20261208T135713Z`, `T135801Z`, `T141229Z`;
`no_separation/20261208T141300Z` (all `_15d2b66.json`). The
tempo failure on the 808 set is beat_this reading 75 BPM on both 150 BPM cases, the same
octave as on user song 1 (track T's question, not the guard's).

Drums only (`scripts/phase2_compare.py`, kick, snare, hi-hat, cymbal, tom; paired 95 %
intervals over songs, guard minus `modular_drums`; `shared/cache/track_s/kick/compare_*.json`):

| set | profile | F1 5 / 10 / 20 / 50 ms | p95 | F1@5 diff | F1@10 diff | p95 diff |
|---|---|---|---|---|---|---|
| Tier B, 32 songs | `modular_drums` | 0.671 / 0.718 / 0.768 / 0.793 | 15.58 ms | | | |
| | `modular_drums_guard` | 0.673 / 0.721 / 0.770 / 0.793 | 14.82 ms | 0.000 to +0.005 | -0.000 to +0.007 | -1.53 to 0.00 ms |
| Tier B, 26 unflagged | `modular_drums` | 0.751 / 0.799 / 0.844 / 0.863 | 13.16 ms | | | |
| | `modular_drums_guard` | 0.753 / 0.802 / 0.847 / 0.863 | 12.60 ms | 0.000 to +0.006 | -0.000 to +0.009 | -1.52 to +0.04 ms |
| tier_a_struct flac, 6 | both | 0.921 / 0.922 / 0.922 / 0.922 | 1.70 ms | 0 | 0 | 0 |
| tier_a_808 flac, 5 | `modular_drums` | 0.832 / 0.841 / 0.886 / 0.965 | 23.76 ms | | | |
| | `modular_drums_guard` | 0.959 / 0.962 / 0.965 / 0.965 | 2.96 ms | +0.062 to +0.170 | +0.058 to +0.163 | -23.70 to -13.92 ms |
| | `no_separation` | 0.963 / 0.965 / 0.965 / 0.965 | 2.94 ms | +0.076 to +0.170 | +0.066 to +0.163 | -23.67 to -14.12 ms |

Per class (`scripts/s_compare_classes.py`, the same matching and intervals per class;
`shared/cache/track_s/kick/classes_*.json`):

| set, class | `no_separation` | `modular_drums` | `modular_drums_guard` | guard minus `modular_drums`: F1@5 / p95 |
|---|---|---|---|---|
| Tier B 32, kick | 0.459 / 0.701 / 0.829 / 0.854, p95 16.44 | 0.728 / 0.771 / 0.815 / 0.853, p95 17.88 | **identical** | 0 / 0 |
| Tier B 26 unflagged, kick | 0.482 / 0.726 / 0.860 / 0.886, p95 16.33 | 0.790 / 0.817 / 0.861 / 0.885, p95 14.56 | **identical** | 0 / 0 |
| Tier B 32, snare | 0.546 / 0.661 / 0.705 / 0.709, p95 11.20 | 0.629 / 0.669 / 0.702 / 0.709, p95 11.50 | 0.629 / 0.669 / 0.702 / 0.709, p95 11.58 | 0.000 to +0.002 / 0.00 to +0.49 ms |
| Tier B 32, tom | 0.407 / 0.517 / 0.525 / 0.525, p95 7.29 | 0.356 / 0.400 / 0.437 / 0.525, p95 24.67 | 0.411 / 0.481 / 0.499 / 0.525, p95 19.11 | 0.000 to +0.127 / -14.00 to 0.00 ms |
| tier_a_808, kick | 0.916 / 0.924 / 0.924 / 0.924, p95 4.19 | 0.359 / 0.398 / 0.590 / 0.924, p95 27.76 | 0.896 / 0.912 / 0.924 / 0.924, p95 4.51 | +0.267 to +0.713 / -25.15 to -17.28 ms |

F1 at 5 / 10 / 20 / 50 ms. Hi-hats and cymbals on Tier B, and snares and hi-hats on the 808
set, are identical with and without the guard. The Tier B kick gain over `no_separation`
(F1@5 0.459 -> 0.728, interval of `no_separation` minus `modular_drums` -0.318 to -0.219) is
untouched. The one cost is 4 guarded Tier B snares (p95 +0.08 ms, interval up to +0.49).
On the 808 set the guard ends 0.020 F1@5 under `no_separation` because of the layered case
(above).

user song 1 at 150 BPM (`m2m run ... --bpm 150 --work shared/cache/phase3/work`, outputs in
`shared/cache/track_s/user_song_1_<profile>_bpm150/`): each event's sample minus the grid sample
of its snapped beat.

| distance from the grid | `no_separation` | `modular_drums` | `modular_drums_guard` |
|---|---|---|---|
| kick median / p95 | 0.69 / 3.86 ms | 5.29 / 22.24 ms | **0.69 / 3.86 ms** |
| kicks within 2 ms | 0.86 | 0.22 | **0.86** |
| snare median / p95 | 0.73 / 2.22 ms | 0.38 / 0.98 ms | **0.38 / 0.98 ms** |
| hi-hat median / p95 | 0.58 / 14.10 ms | 0.96 / 10.84 ms | **0.94 / 8.91 ms** |
| hi-hats within 2 ms | 0.70 | 0.83 | **0.86** |
| all events, p95 (stage 6 residual) | 10.92 ms | 17.37 ms | **7.12 ms** |
| off-grid events | 42 | 85 | **17** |
| repeat consistency, easy | 0.917 | 0.769 | **0.917** |

(`no_separation` from the coordinator's run at ef41e64; `modular_drums` re-run at 15d2b66,
identical to the coordinator's.) The guard keeps ADTOF's time for all 239 kicks, 56
hi-hats and both toms (301 events at the detector's time, 654 on the drum stem). The kicks
equal `no_separation`'s, the snares keep `stem_band`'s gain, and the hi-hats have the lowest
p95 and the most within 2 ms of the three (`no_separation`'s median is lower). The tiers
change a little: normal 433 -> 440, hard 478 -> 491, expert 488 -> 495 notes.

### Versions and caches

- The guard is a new opt-in setting: no existing setting behaves differently, so no
  backend version changes, and `calibration/timing_source.json` is not re-measured (the
  biases are measured on true stems, where the guard never fires).
- The lattice's cache key holds its settings (which gain the key `timing_band_floor_db`)
  and `lattice.py`'s hash, and with `timing_source` set also `timing_source.py`'s hash, so
  every profile re-runs its lattice and later stages once after the merge (seconds per
  song); separations, tempo and events stay cached. The chart names the profile and hashes
  its configuration (`provenance.pipeline.config_sha256`).
- `tier_a_808` has its own generator version (0.1.0) and dataset name.

## Recommendation

**Separate with BS-RoFormer SW, then detect and time the drums on its drum stem, each class
in its own band.** On real recorded drums this is the one place where separation pays for
timing; on Tier A's synthetic drums nothing could show it, because every source lands
within 1 ms there.

1. **Should stems come before onset timing?** Yes, for drums.
   - With ADTOF's hits (the drum transcriber on main) on Tier B's real drums, `stem_band`
     on a neural drum stem gives f1 at 5 ms 0.756-0.771, against 0.631 refined on the full
     mixture and 0.527 unrefined: kicks 0.52-0.55 -> 0.77-0.85, snares 0.47 -> 0.69-0.72,
     p95 16.5-18.9 -> 12.0-12.2 ms. The separated stems equal the true drum stem. Results,
     "ADTOF's drum hits on Tier B".
   - The oracle-candidate matrix says the same (kicks 0.55 -> 0.89, snares 0.47 -> 0.69-0.72).
     The flux detector does not (every source within 0.03), because flux onsets already sit
     on an envelope peak. So the gain is for a detector whose times start a few ms off, as a
     100-frames-per-second transcriber's do.
   - The gain is the band on a clean drum signal: full-band `stem` gets little of it, the
     band-limited mixture about 40 %.
   - On the user's song (user song 1), htdemucs' and RoFormer's drum onsets agree to a MAD of
     0.15 ms; the full mixture's peak is elsewhere for a third of them.
2. **Which separator: `stems.bs_roformer_sw`**, with `stems.htdemucs_ft` as its equal for
   drums.
   - For drums the two are interchangeable: within 0.004 pooled and 0.03 per class on
     Tier B with every detector, and their drum onsets agree to a MAD of 0.15 ms on user song 1.
   - The bass decides. RoFormer's bass stem detects bass notes about twice as well (flux,
     Tier B f1 at 5 ms 0.60 against 0.33; Tier A precision 0.94 against 0.47), and its SDR is
     higher on every stem (drums / bass / other 26.0 / 15.0 / 9.7 dB against 22.9 / 14.9 /
     5.0).
   - Cost is about the same when each holds the heavy-job lock: RoFormer 341 s per audio
     minute in its repeatability runs and 447 on user song 1 (20 minutes for the song), htdemucs
     243-405. Under contention on Tier A, RoFormer took twice as long (839 against 405).
   - Against it: it puts a synth lead in its piano stem (a kept stem, so the notes are there
     under another name).
   - Both repeat bit for bit, every stem, on a Tier A and a Tier B item (Results,
     Repeatability). Licences `unverified`, allowed in the default profile by DECISIONS
     answer 1.
   - **HPSS** (MIT, no weights) is the licence-clean fallback for drum *detection* only: its
     percussive stem removes false onsets on Tier A (precision 0.945 -> 0.980) and silences a
     drumless song. It does not help timing on real drums, and its harmonic stem must never be
     timed (median 33 ms late).
   - **Not DrumSep.** Sub-stems are not chart stems (Notes for the coordinator), it adds 627 s
     per audio minute on top of the separator, and its licence is unverified. A band-limited
     drum stem already equals the true drum stem, so sub-stems could only help where the
     true stem fails too (DrumSep on the seven Tier B grooves was not run; one groove's
     numbers are in Results, Tier B).
3. **Which timing source.** `stem_band` for drums: each class refined on the drum stem in
   its band, with the per-class biases of `calibration/timing_source.json`. In the lattice
   this is `timing_source: stem_band` (built here, opt-in, default off); switching it on is
   the lattice owner's call. `hybrid` brings nothing over `stem` in any matrix; its
   end-to-end gain on Tier A came from per-class biases, which every source can use.
   Version 2: with the band guard (`timing_band_floor_db: -20`), so that a class the drum
   stem lacks (808 kicks) keeps the detector's time (first section).
4. **Bass timing is unsolved.** No source tested works on both tiers. The full mixture works
   when bass notes sit on drum hits (Tier A, p95 2.6 ms) and fails when the drummer plays off
   the grid (Tier B). The true bass stem works at about 151 Hz (Tier B) and fails at about
   115 Hz (Tier A); separated bass stems are poor on both (the best, RoFormer's, f1 at 5 ms
   0.60-0.63 on Tier B, 0.48 on Tier A). On user song 1, two separators' bass
   stems agree on 35 % of onsets. Detect bass on RoFormer's bass stem; time it on the full
   mixture until the lattice has an envelope for pitched stems (Open questions 1); that is
   right at least where a bass note sits on a drum hit.
5. **Is separation worth its cost?** For drum timing, yes: +0.13 f1 at 5 ms on real drums
   over refining on the full mixture (the lattice's current rule), +0.08 over a band-limited
   mixture, for 6-7.5 minutes of wall time per audio minute (RoFormer on 6 CPU threads; no
   GPU here). For identity, yes as well: the energy flags drop the instruments a song
   lacks, and the stems tell the selector which instrument each event belongs to. For bass and pitched timing, not shown: bass is unsolved and the lead was
   measured only on synthetic notes.

## What was built

| Piece | Where | Notes |
|---|---|---|
| `stems.hpss` | `src/m2m/backends/stems_hpss.py` | Median-filter HPSS (Fitzgerald 2010) in scipy: percussive -> `drums`, harmonic -> `other`. MIT, no weights. STFT/iSTFT pair is sample-exact, so stems are aligned by construction. |
| `stems.htdemucs_ft` | `src/m2m/backends/stems_audio_separator.py` | Demucs v4 fine-tuned via audio-separator 0.49.1. Weights licence `unverified` (Demucs archived, weight licence disputed). Four stems. |
| `stems.bs_roformer_sw` | same | BS-RoFormer SW (six stems: vocals, drums, bass, guitar, piano, other) via audio-separator. Licence `unverified`. |
| energy flags | `src/m2m/stem_flags.py`, `pipeline.Pipeline.run_stems` | Per stem and per band: rms dBFS, level relative to the mixture, share of active 100 ms frames; stems that fail are listed in `stems.json` and skipped by later stages. Computed after the cached separation (Energy flags). |
| timing sources | `src/m2m/timing_source.py` | `mixture_full`, `mixture` (band-limited to the instrument), `stem`, `stem_band`, `hybrid`; per-(source, class) biases in `calibration/timing_source.json`. |
| lattice hook | `src/m2m/lattice.py` setting `timing_source` | Opt-in; default `None` keeps the lattice's own rule unchanged. With a source set, the separator's per-stem shift (its calibration file) is removed too. |
| harness | `src/m2m/sepeval.py`, `m2m sepeval ...` | Source calibration, separator calibration (`m2m calibrate stems.<key>`), the matrix (oracle candidates and a real detector), determinism and shift checks, Tier C diagnostic, summary tables. |
| Tier B | `src/m2m/egmd.py`, `m2m egmd` | E-GMD grooves (real recorded drums) mixed with synthesized backing on each groove's own grid, plain and look-ahead limited. |
| drum sub-stems | `sepeval.drum_substems`, `m2m sepeval substems` | Harness only: MDX23C DrumSep (aufr33, jarredou) via audio-separator splits a drum stem into kick, snare, toms, hi-hat, ride, crash (ride and crash summed as `cymbals`); licence `unverified`. Timing source `substem` refines each drum class on its own sub-stem; biases in `calibration/timing_source.substem.json`. Not a chart stem (see Notes for the coordinator). |
| ADTOF on Tier B | `scripts/s_adtof_tierb.py` | ADTOF's drum hits (main's `events_adtof`) on Tier B, refined by each timing source, scored per class; writes `diagnostics/adtof_tierb.json`. |
| band guard (version 2) | `timing_source.band_rel_db`, `refine(..., band_floor_db)`; lattice setting `timing_band_floor_db` | Off by default. Under the floor (stem's power in the event's band relative to the mixture's, +-30 ms) the event keeps the detector's time; `lattice.json` `band_guard` counts them per class. Profile `modular_drums_guard`. |
| 808 set (version 2) | `src/m2m/synth_808.py`, `m2m synth808` | `tier_a_808@0.1.0`: five trap-style cases whose kicks are 808s, truth at the tone's first sample; Tier A's generator unchanged. |
| guard evidence (version 2) | `scripts/s_band_guard.py`, `scripts/s_compare_classes.py` | Band placement and guarded-hit errors on every cached item (`diagnostics/band_guard.json`); `phase2_compare` per drum class with paired intervals. |
| level gate (version 2 task 2) | `timing_source.gated_peak`, `EnvelopeBank.level_db`, `refine(..., level_gate_db)`; lattice setting `timing_level_gate_db` | Off by default. The envelope maximum is taken only among frames whose band, half an FFT later, is within the gate of the window's loudest frame; `lattice.json` `level_gate` counts the hits it moved per class. Profile `modular_drums_guard_gate` (15 dB). |
| gate evidence (version 2 task 2) | `scripts/s_level_gate.py` | `layered_130` per timing source on separated and true stems, true-stem moves per gate value, where the gate fires, and a gate sweep on every cached item (`diagnostics/level_gate.json`). |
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

### Two matrices and one real drum detector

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
3. **ADTOF's hits** (`scripts/s_adtof_tierb.py`, Tier B only). The drum transcriber on main,
   whose frame times start a few ms off, between the two matrices' extremes; its hits go
   through the same refinement and are matched class-aware per drum class.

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
    the plain matrix left the drum-stem question open; it did not, so they were not run
    (Results, Tier B).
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
full band (`separation.stem_energy`). On user song 1, an 808-heavy song, htdemucs puts the 808
in its bass stem (0.3 dB under the whole mixture), and its drum stem (hi-hats, snares) is
24.2 dB under the mixture full band and in no frame within 12 dB of it: flagged. But it is
5.2 dB under the mixture above 2 kHz, has 789 onsets (4.9 per second), and 90 % of them sit
within 10 ms of an HPSS percussive onset (97 % within 30 ms). A real drum stem, dropped.
Tier A's drums are loud, so the full-band thresholds had never met this.

The band rule, run on every cached stem (Tier A's six songs and the Tier B grooves cached at
the time, `egmd01`-`03` and part of `05`, for hpss, htdemucs_ft and bs_roformer_sw, plus user song 1), changes that one decision and no
other:

| | best band, dB under the mixture | active frames |
|---|---|---|
| weakest kept stem (htdemucs `other`, `song_pickup`) | -12.3 | 57 % |
| least active kept stem (RoFormer `piano`, `song_44`) | -6.6 | 36 % |
| user song 1, htdemucs drums (now kept) | -5.2 | 47 % |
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

- **Drums: on Tier A the separator does not matter** (on Tier B's real drums it does,
  below). Kick, snare and hi-hat land at p95 0.7-3.6 ms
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

### Matrix, oracle candidates, Tier B 0.1.1 (seven plain grooves, flac)

Real recorded drums (E-GMD) with synthesized backing; the seven grooves of the scope cut
(Datasets). One run, code 4b67551 (d137d23 after the rebase onto main):
`shared/results/S/<cell>/20261207T17135[12]Z_4b67551.json`; per-groove partial results,
written as each groove finished, in `shared/cache/track_s/partial/20261207T161030Z/`. The
floor, the jittered candidates themselves: f1 0.483 / 1.000 / 1.000 / 1.000, p95 9.58 ms.
Same conventions as the Tier A matrix. True events: kick 411, snare 539, hi-hat 594,
cymbal 251, tom 5 (left out of the tables), bass 840, lead 940. The pooled rows mix drum,
bass and lead timing; the per-class table is the one to read. Separator costs here are wall
times from runs that shared the CPU with other tracks' jobs (`egmd01`-`03` were separated
hours before the rest), so they are upper bounds and do not compare separators.

| cell | f1 5 / 10 / 20 / 50 ms | bias ms | MAD / p95 / p99 ms | sep s per audio min |
|---|---|---|---|---|
| none+mixture_full | 0.441 / 0.611 / 0.851 / 1.000 | 0.80 | 6.05 / 27.54 / 33.88 | 0 |
| none+mixture | 0.624 / 0.741 / 0.872 / 1.000 | 0.37 | 3.19 / 26.13 / 34.36 | 0 |
| oracle+stem | 0.813 / 0.891 / 0.970 / 1.000 | -0.20 | 0.42 / 15.80 / 27.04 | 1 |
| oracle+stem_band | 0.788 / 0.840 / 0.925 / 1.000 | -0.77 | 1.65 / 25.13 / 33.42 | 0 |
| oracle+hybrid | 0.813 / 0.888 / 0.968 / 1.000 | -0.00 | 0.63 / 15.96 / 27.30 | 0 |
| hpss+stem | 0.497 / 0.650 / 0.866 / 1.000 | 0.75 | 4.93 / 26.75 / 33.29 | 13 |
| hpss+stem_band | 0.417 / 0.625 / 0.872 / 1.000 | 0.05 | 7.34 / 26.76 / 33.10 | 13 |
| hpss+hybrid | 0.526 / 0.661 / 0.857 / 1.000 | 0.47 | 4.23 / 26.84 / 34.56 | 12 |
| htdemucs_ft+stem | 0.611 / 0.751 / 0.893 / 1.000 | -0.37 | 3.60 / 26.86 / 34.75 | 1270 |
| htdemucs_ft+stem_band | 0.523 / 0.805 / 0.930 / 1.000 | 1.01 | 4.73 / 24.62 / 34.60 | 1269 |
| htdemucs_ft+hybrid | 0.612 / 0.738 / 0.885 / 1.000 | -0.35 | 3.70 / 26.95 / 34.78 | 1269 |
| bs_roformer_sw+stem | 0.757 / 0.826 / 0.934 / 1.000 | 0.84 | 1.76 / 22.98 / 31.89 | 1478 |
| bs_roformer_sw+stem_band | 0.668 / 0.846 / 0.937 / 1.000 | 0.83 | 2.98 / 23.36 / 32.44 | 1477 |
| bs_roformer_sw+hybrid | 0.759 / 0.820 / 0.932 / 1.000 | 0.93 | 1.86 / 23.74 / 32.00 | 1477 |

Per class, p95 ms (own bias removed) and f1 at 5 / 10 ms:

| cell | kick | snare | hihat | cymbal | bass_note |
|---|---|---|---|---|---|
| none+mixture_full | 26.43 (0.55/0.73) | 25.60 (0.47/0.60) | 13.77 (0.80/0.88) | 9.33 (0.90/0.94) | 30.34 (0.20/0.43) |
| none+mixture | 30.14 (0.55/0.64) | 24.25 (0.63/0.78) | 12.62 (0.82/0.90) | 7.66 (0.92/0.95) | 31.50 (0.32/0.50) |
| oracle+stem | 20.84 (0.67/0.82) | 24.08 (0.60/0.71) | 14.60 (0.76/0.86) | 9.51 (0.89/0.93) | 13.80 (0.93/0.93) |
| oracle+stem_band | 18.43 (0.88/0.91) | 17.83 (0.73/0.87) | 12.60 (0.82/0.90) | 8.96 (0.91/0.94) | 30.99 (0.50/0.54) |
| oracle+hybrid | 21.06 (0.67/0.81) | 25.26 (0.60/0.70) | 14.32 (0.77/0.86) | 9.31 (0.90/0.93) | 13.68 (0.93/0.93) |
| hpss+stem | 23.52 (0.61/0.77) | 25.47 (0.54/0.66) | 13.86 (0.79/0.88) | 9.33 (0.90/0.94) | 30.34 (0.20/0.43) |
| hpss+stem_band | 29.78 (0.29/0.54) | 23.90 (0.68/0.82) | 12.33 (0.83/0.90) | 7.65 (0.92/0.95) | 30.34 (0.20/0.43) |
| hpss+hybrid | 23.74 (0.62/0.76) | 25.89 (0.53/0.65) | 13.71 (0.80/0.87) | 9.36 (0.91/0.94) | 31.50 (0.32/0.50) |
| htdemucs_ft+stem | 22.02 (0.66/0.81) | 26.01 (0.55/0.68) | 14.20 (0.77/0.86) | 9.14 (0.90/0.94) | 31.32 (0.34/0.53) |
| htdemucs_ft+stem_band | 15.87 (0.89/0.92) | 26.02 (0.69/0.83) | 12.38 (0.83/0.90) | 8.84 (0.91/0.94) | 30.86 (0.45/0.56) |
| htdemucs_ft+hybrid | 22.28 (0.66/0.80) | 26.15 (0.54/0.66) | 14.08 (0.78/0.86) | 9.28 (0.90/0.94) | 30.97 (0.33/0.50) |
| bs_roformer_sw+stem | 21.91 (0.66/0.81) | 25.39 (0.59/0.70) | 14.41 (0.77/0.86) | 9.39 (0.90/0.94) | 26.22 (0.63/0.67) |
| bs_roformer_sw+stem_band | 17.07 (0.89/0.92) | 22.14 (0.72/0.86) | 12.56 (0.82/0.90) | 8.89 (0.91/0.94) | 29.93 (0.53/0.60) |
| bs_roformer_sw+hybrid | 22.04 (0.66/0.80) | 25.79 (0.59/0.69) | 14.24 (0.78/0.86) | 9.33 (0.90/0.94) | 26.21 (0.62/0.66) |

Reading:

- **On real drums the refinement makes errors the jitter did not.** The jittered candidates
  are at p95 9.58 ms; every refined cell is at 16-28 ms. The +-30 ms window holds other
  hits, and the envelope's largest peak can be one of them.
- **Kicks and snares: a band-limited neural drum stem does as well as the true drum stem.**
  f1 at 5 ms for kicks: 0.55 on the full mixture, 0.89 with `stem_band` on htdemucs' or
  RoFormer's drum stem, 0.88 on the true stem. Snares: 0.47 (full mixture), 0.63
  (band-limited mixture), 0.69 (htdemucs), 0.72 (RoFormer), 0.73 (true stem). Full-band
  `stem` gets part of it (kicks 0.66-0.67): most of the gain is the band on a clean
  drum signal. HPSS's percussive stem with `stem_band` loses kicks (0.29), as on Tier A.
  Hi-hats (0.76-0.83) and cymbals (0.89-0.92) change little with the source.
- **Bass: the opposite of Tier A.** The true bass stem times well here (p95 13.8 ms, f1 at
  5 ms 0.93), RoFormer's bass stem less well (0.63), htdemucs' and the full mixture poorly
  (0.34, 0.20). Tier B's bass is at about 151 Hz, so the 11.6 ms window spans almost
  two periods, and on the true stem the envelope's largest peak in the window is the first
  for 253 of 352 notes in `egmd01`-`03` (on Tier A, near 115 Hz, 103 of 193). The full
  mixture fails because the drummer plays off the backing's grid: in `egmd01` and `egmd02`,
  82-87 % of bass notes have a drum hit 1-30 ms away (`egmd03`: 30 %). That the mixture's
  peak is that drum hit is likely, not checked. (Scratch computations with the harness's
  functions, not result files.)

Where the misses go. For each candidate refined more than 10 ms from its true time: is
there another true event within 3 ms of where it landed? (All seven grooves, the matrix's
candidates; a scratch computation with the harness's functions, not a result file.)

| cell | kicks off > 10 ms | landed on | snares off > 10 ms | landed on | hi-hats off > 10 ms | landed on |
|---|---|---|---|---|---|---|
| none+mixture_full | 110 / 411 | hi-hat 27, cymbal 24, bass 6, snare 2, nothing 51 | 218 / 539 | hi-hat 32, kick 7, other 9, nothing 170 | 70 / 594 | snare 37, kick 30, bass 2, nothing 1 |
| oracle+stem | 73 / 411 | cymbal 24, hi-hat 21, bass 6, snare 2, nothing 20 | 159 / 539 | hi-hat 23, kick 9, other 6, nothing 121 | 83 / 594 | snare 45, kick 34, bass 3, nothing 1 |
| oracle+stem_band | 35 / 411 | hi-hat 5, snare 3, bass 2, nothing 25 | 71 / 539 | hi-hat 13, kick 12, other 4, nothing 42 | 62 / 594 | snare 35, kick 26, nothing 1 |
| htdemucs_ft+stem_band | 31 / 411 | hi-hat 3, snare 2, bass 2, nothing 24 | 96 / 539 | hi-hat 17, kick 11, other 6, nothing 62 | 60 / 594 | snare 33, kick 26, nothing 1 |

- On full-band signals, kick misses go mostly to *another drum class's hit* in the window
  (hi-hats and cymbals: 51 of the mixture's 110, 45 of the true stem's 73). Band limiting
  removes those; the 24-25 left land on nothing. Bass notes take 6 of the mixture's 110, so
  the backing is not what pulls kicks. Hi-hat misses go almost all to snares and kicks, in
  every cell (snares and kicks are loud above 2 kHz too).
- Most snare misses land where *no* true event is, even on the true drum stem. Why is not
  checked: a later peak of the snare's own sound (its wires) or the E-GMD truth for snares
  are both possible.
- So what is left after separation is the refinement rule's: a window shared by every class
  and "largest peak wins". That belongs to the lattice owner (Open questions).
- **DrumSep sub-stems were not run on the seven grooves** (plan step 5: only if the drum
  stem question stayed open, and it did not: a band-limited separated drum stem equals the
  true drum stem). One groove's cached sub-stems (`egmd01`, DrumSep on the true drum stem,
  the matrix's candidates; a scratch computation, not a result file): kicks p95 1.36 ms and
  f1 at 5 ms 0.99, against 6.86 / 0.94 on the true stem and 16.0 / 0.86 with `stem_band`;
  snares 28.3 / 0.52 and hi-hats 18.4 / 0.75, no better than the true stem. Sub-stems remove
  the other classes' hits from a kick's window; they do not explain the snare misses.

### Matrix, fixed real detector, Tier B 0.1.1 (seven plain grooves, flac)

One run, `shared/results/S/<cell>+flux/20261207T171437Z_4b67551.json` (code 4b67551, d137d23
after the rebase). Same conventions as the Tier A detector matrix.

Drums:

| cell | P / R @5 | f1 5 / 10 / 20 / 50 ms | bias | MAD / p95 / p99 ms |
|---|---|---|---|---|
| bs_roformer_sw+hybrid+flux | 0.863 / 0.627 | 0.727 / 0.742 / 0.787 / 0.794 | 0.28 | 0.84 / 12.65 / 18.67 |
| bs_roformer_sw+mixture_full+flux | 0.832 / 0.604 | 0.700 / 0.716 / 0.781 / 0.794 | 0.67 | 1.10 / 13.22 / 25.31 |
| bs_roformer_sw+stem+flux | 0.863 / 0.627 | 0.727 / 0.741 / 0.788 / 0.794 | 0.22 | 0.81 / 12.65 / 18.54 |
| hpss+hybrid+flux | 0.848 / 0.609 | 0.709 / 0.726 / 0.777 / 0.787 | 0.52 | 1.05 / 12.84 / 21.59 |
| hpss+mixture_full+flux | 0.837 / 0.601 | 0.700 / 0.713 / 0.777 / 0.787 | 0.65 | 1.06 / 13.14 / 21.84 |
| hpss+stem+flux | 0.848 / 0.609 | 0.709 / 0.727 / 0.777 / 0.787 | 0.48 | 1.05 / 12.95 / 21.66 |
| htdemucs_ft+hybrid+flux | 0.855 / 0.619 | 0.718 / 0.735 / 0.784 / 0.793 | 0.41 | 0.95 / 12.86 / 20.46 |
| htdemucs_ft+mixture_full+flux | 0.833 / 0.604 | 0.700 / 0.716 / 0.779 / 0.793 | 0.62 | 1.05 / 13.28 / 25.38 |
| htdemucs_ft+stem+flux | 0.855 / 0.620 | 0.719 / 0.734 / 0.785 / 0.793 | 0.31 | 0.93 / 12.84 / 20.24 |
| none+mixture_full+flux | 0.840 / 0.601 | 0.700 / 0.714 / 0.773 / 0.783 | 0.48 | 0.93 / 13.15 / 21.72 |
| oracle+hybrid+flux | 0.863 / 0.626 | 0.726 / 0.739 / 0.785 / 0.793 | 0.18 | 0.77 / 12.79 / 19.35 |
| oracle+mixture_full+flux | 0.833 / 0.604 | 0.701 / 0.716 / 0.778 / 0.793 | 0.54 | 1.00 / 13.31 / 25.49 |
| oracle+stem+flux | 0.863 / 0.626 | 0.726 / 0.739 / 0.785 / 0.793 | 0.10 | 0.72 / 12.73 / 19.23 |

Bass:

| cell | P / R @5 | f1 5 / 10 / 20 / 50 ms | bias | MAD / p95 / p99 ms |
|---|---|---|---|---|
| bs_roformer_sw+hybrid+flux | 0.603 / 0.615 | 0.609 / 0.640 / 0.753 / 0.990 | 8.44 | 8.92 / 31.65 / 32.12 |
| bs_roformer_sw+mixture_full+flux | 0.166 / 0.169 | 0.167 / 0.383 / 0.717 / 0.990 | 7.47 | 12.60 / 28.02 / 31.15 |
| bs_roformer_sw+stem+flux | 0.597 / 0.610 | 0.603 / 0.639 / 0.763 / 0.990 | 8.40 | 8.83 / 31.69 / 32.17 |
| htdemucs_ft+hybrid+flux | 0.283 / 0.417 | 0.337 / 0.471 / 0.594 / 0.718 | 2.74 | 4.02 / 38.19 / 47.18 |
| htdemucs_ft+mixture_full+flux | 0.098 / 0.144 | 0.116 / 0.247 / 0.486 / 0.724 | 7.77 | 13.61 / 33.90 / 46.73 |
| htdemucs_ft+stem+flux | 0.277 / 0.408 | 0.330 / 0.472 / 0.599 / 0.718 | 3.06 | 3.88 / 37.94 / 47.51 |
| none+mixture_full+flux | 0.085 / 0.173 | 0.114 / 0.241 / 0.450 / 0.657 | 7.58 | 12.64 / 32.12 / 39.79 |
| oracle+hybrid+flux | 0.925 / 0.925 | 0.925 / 0.926 / 0.960 / 1.000 | 2.23 | 2.20 / 17.43 / 32.72 |
| oracle+mixture_full+flux | 0.158 / 0.158 | 0.158 / 0.369 / 0.727 / 1.000 | 7.61 | 12.82 / 28.04 / 30.77 |
| oracle+stem+flux | 0.921 / 0.921 | 0.921 / 0.921 / 0.960 / 1.000 | 2.23 | 2.23 / 17.43 / 32.71 |

Reading:

- **With flux as the detector the source does not matter for drums**: p95 12.7-13.3 ms in
  every cell, f1 at 5 ms 0.700 on the mixture and 0.709-0.727 on any stem. Flux onsets sit
  on an envelope peak already, so the refinement keeps them there. Flux finds only 60-63 %
  of the drum hits within 5 ms, and f1 stays under 0.80 even at 50 ms, on the true stem as
  much as on the mixture (ghost notes and soft hits are likely; not checked).
- **Bass**: RoFormer's bass stem detects and times bass about twice as well as htdemucs'
  (f1 at 5 ms 0.60 against 0.33; htdemucs' precision is 0.28 at recall 0.41), and the full mixture's timing fails (0.11-0.17), as in the oracle matrix.

### ADTOF's drum hits on Tier B (`diagnostics/adtof_tierb.json`)

The two matrices bracket the real case: oracle candidates start +-10 ms off, flux onsets
start on a peak. ADTOF, on main (`events_adtof.py`) and the drum transcriber Phase 3 is
likely to use, reports frame times (100 frames per second, sub-frame interpolated), so its
hits start a few ms off. `scripts/s_adtof_tierb.py` runs it on the same seven grooves (on the
mixture, and on htdemucs' drum stem), removes its calibrated bias, refines each hit with
each timing source, and scores each drum class against the drum truth, class-aware, at
5 / 10 / 20 / 50 ms. One run, commit d137d23, ADTOF under the heavy-job lock (4-5 s per
audio minute). Per class: f1 at 5 / 10 ms.

ADTOF on the mixture (`events.adtof_mix`):

| refined by | f1 5 / 10 / 20 / 50 ms | P / R @5 | MAD / p95 / p99 ms | kick | snare | hi-hat | cymbal |
|---|---|---|---|---|---|---|---|
| unrefined | 0.527 / 0.751 / 0.859 / 0.872 | 0.553 / 0.504 | 4.07 / 14.24 / 23.74 | 0.46 / 0.71 | 0.63 / 0.74 | 0.51 / 0.77 | 0.47 / 0.78 |
| none+mixture_full | 0.631 / 0.715 / 0.840 / 0.872 | 0.662 / 0.603 | 1.24 / 16.52 / 27.70 | 0.52 / 0.66 | 0.47 / 0.55 | 0.71 / 0.77 | 0.89 / 0.92 |
| none+mixture | 0.681 / 0.748 / 0.823 / 0.872 | 0.714 / 0.651 | 1.64 / 20.07 / 33.40 | 0.51 / 0.60 | 0.64 / 0.71 | 0.73 / 0.79 | 0.89 / 0.93 |
| hpss+stem | 0.644 / 0.729 / 0.844 / 0.872 | 0.676 / 0.616 | 1.42 / 16.00 / 27.61 | 0.54 / 0.68 | 0.52 / 0.60 | 0.70 / 0.77 | 0.88 / 0.92 |
| htdemucs_ft+stem | 0.650 / 0.733 / 0.845 / 0.872 | 0.682 / 0.621 | 1.37 / 15.89 / 27.88 | 0.56 / 0.70 | 0.54 / 0.62 | 0.68 / 0.76 | 0.88 / 0.92 |
| htdemucs_ft+stem_band | 0.756 / 0.805 / 0.858 / 0.872 | 0.793 / 0.722 | 1.55 / 11.99 / 22.59 | 0.79 / 0.81 | 0.69 / 0.76 | 0.73 / 0.79 | 0.89 / 0.93 |
| htdemucs_ft+hybrid | 0.653 / 0.733 / 0.844 / 0.872 | 0.685 / 0.624 | 1.33 / 15.71 / 27.66 | 0.56 / 0.70 | 0.55 / 0.62 | 0.69 / 0.76 | 0.88 / 0.92 |
| bs_roformer_sw+stem | 0.653 / 0.735 / 0.843 / 0.872 | 0.685 / 0.624 | 1.58 / 16.31 / 27.81 | 0.55 / 0.69 | 0.57 / 0.64 | 0.68 / 0.76 | 0.87 / 0.91 |
| bs_roformer_sw+stem_band | 0.756 / 0.804 / 0.856 / 0.872 | 0.793 / 0.722 | 1.68 / 12.07 / 24.09 | 0.77 / 0.80 | 0.71 / 0.76 | 0.73 / 0.79 | 0.89 / 0.93 |
| oracle+stem | 0.649 / 0.731 / 0.842 / 0.872 | 0.680 / 0.620 | 1.57 / 16.41 / 27.77 | 0.56 / 0.69 | 0.56 / 0.63 | 0.67 / 0.75 | 0.87 / 0.91 |
| oracle+stem_band | 0.754 / 0.803 / 0.856 / 0.872 | 0.791 / 0.721 | 1.57 / 12.02 / 22.81 | 0.78 / 0.80 | 0.70 / 0.76 | 0.73 / 0.79 | 0.89 / 0.93 |

ADTOF on htdemucs_ft's drum stem (`events.adtof_drumstem`):

| refined by | f1 5 / 10 / 20 / 50 ms | P / R @5 | MAD / p95 / p99 ms | kick | snare | hi-hat | cymbal |
|---|---|---|---|---|---|---|---|
| unrefined | 0.583 / 0.784 / 0.872 / 0.890 | 0.602 / 0.566 | 3.18 / 13.49 / 23.52 | 0.62 / 0.82 | 0.66 / 0.80 | 0.52 / 0.72 | 0.56 / 0.87 |
| none+mixture_full | 0.631 / 0.719 / 0.847 / 0.890 | 0.651 / 0.612 | 1.19 / 18.86 / 30.66 | 0.55 / 0.70 | 0.47 / 0.55 | 0.69 / 0.76 | 0.89 / 0.93 |
| none+mixture | 0.682 / 0.758 / 0.836 / 0.890 | 0.703 / 0.662 | 1.36 / 22.07 / 29.46 | 0.54 / 0.64 | 0.64 / 0.74 | 0.71 / 0.77 | 0.90 / 0.93 |
| hpss+stem | 0.648 / 0.738 / 0.853 / 0.890 | 0.669 / 0.629 | 1.18 / 17.46 / 30.41 | 0.59 / 0.73 | 0.51 / 0.61 | 0.69 / 0.76 | 0.89 / 0.92 |
| htdemucs_ft+stem | 0.654 / 0.744 / 0.855 / 0.890 | 0.675 / 0.635 | 1.06 / 16.75 / 28.69 | 0.61 / 0.75 | 0.54 / 0.63 | 0.67 / 0.75 | 0.88 / 0.92 |
| htdemucs_ft+stem_band | 0.767 / 0.825 / 0.875 / 0.890 | 0.791 / 0.744 | 1.47 / 12.09 / 23.79 | 0.85 / 0.88 | 0.69 / 0.79 | 0.72 / 0.78 | 0.90 / 0.93 |
| htdemucs_ft+hybrid | 0.657 / 0.743 / 0.855 / 0.890 | 0.678 / 0.638 | 1.12 / 16.56 / 28.79 | 0.61 / 0.75 | 0.54 / 0.63 | 0.68 / 0.75 | 0.89 / 0.92 |
| bs_roformer_sw+stem | 0.661 / 0.747 / 0.856 / 0.890 | 0.682 / 0.641 | 1.31 / 16.63 / 28.64 | 0.61 / 0.75 | 0.57 / 0.65 | 0.67 / 0.75 | 0.88 / 0.92 |
| bs_roformer_sw+stem_band | 0.771 / 0.825 / 0.874 / 0.890 | 0.795 / 0.748 | 1.61 / 12.20 / 24.51 | 0.84 / 0.87 | 0.72 / 0.80 | 0.71 / 0.77 | 0.90 / 0.93 |
| oracle+stem | 0.658 / 0.745 / 0.857 / 0.890 | 0.679 / 0.639 | 1.35 / 16.74 / 27.98 | 0.62 / 0.76 | 0.57 / 0.64 | 0.66 / 0.74 | 0.88 / 0.92 |
| oracle+stem_band | 0.768 / 0.823 / 0.873 / 0.890 | 0.792 / 0.745 | 1.52 / 12.22 / 25.46 | 0.84 / 0.86 | 0.72 / 0.79 | 0.71 / 0.77 | 0.90 / 0.93 |

Reading:

- **This is the case that decides, and here separation pays for timing.** ADTOF's hits
  refined with `stem_band` on either neural drum stem: f1 at 5 ms 0.756 (0.767-0.771 when
  ADTOF reads the drum stem too), against 0.631 on the full mixture and 0.527 unrefined.
  Kicks 0.52-0.55 -> 0.77-0.85, snares 0.47 -> 0.69-0.72, p95 16.5-18.9 -> 12.0-12.2 ms. The separated
  stems equal the true drum stem (0.754 / 0.768). The band-limited mixture gets about
  40 % of the way (0.681); full-band `stem` gets little (0.650-0.661).
- **Refining on the full mixture (the lattice's current rule) hurts snares**: 0.63
  unrefined, 0.47 refined; and at 10 ms it loses overall (0.751 -> 0.715). Notes for the
  coordinator.
- ADTOF on the drum stem rather than the mixture finds more hits (recall at 50 ms 0.872 ->
  0.890) and starts closer (unrefined f1 at 5 ms 0.527 -> 0.583). Which input ADTOF reads
  is track E's question; this is only what Tier B says.
- htdemucs and RoFormer are within 0.004 of each other pooled and within 0.03 per class.
  HPSS's percussive stem is no better than the mixture.

### Tier C: user song 1 (real song, no truth; `shared/results/S/diagnostics/tierc_cb488d4b517c0821.json`)

160.5 s, -7.0 LUFS integrated. The three separators run one at a time under the heavy-job
lock (code 4b67551, d137d23 after the rebase: the band flags of 7fb5f92; the stems stay in
`shared/cache/`). For each stem, flagged or not: `events.flux` onsets on that stem, each
refined on the stem and on the full mixture (each with its timing-source bias), and on
every other separator's stem of the same name. With no truth, agreement is the
measurement: where two signals put an onset in the same place, neither adds an error the
other lacks; where they disagree, at least one is wrong.

| separator | wall s per audio min |
|---|---|
| hpss | 27 |
| htdemucs_ft | 985 |
| bs_roformer_sw | 447 |

| separator | stem | kept | dB under mix (full band) | active frames | onsets | per s | mixture peak within 1 / 3 / 5 / 10 ms | median mix - stem ms |
|---|---|---|---|---|---|---|---|---|
| hpss | drums | yes | -13.5 | 98 % | 1423 | 8.9 | 92 / 93 / 93 / 94 % | +0.15 |
| hpss | other | yes | -1.1 | 100 % | 2374 | 14.8 | 1 / 6 / 9 / 23 % | +10.23 |
| htdemucs_ft | bass | yes | -0.3 | 86 % | 943 | 5.9 | 2 / 12 / 28 / 48 % | +3.54 |
| htdemucs_ft | drums | yes | -24.2 | 47 % | 789 | 4.9 | 59 / 69 / 73 / 80 % | +0.40 |
| htdemucs_ft | other | yes | -23.5 | 51 % | 2752 | 17.2 | 2 / 8 / 12 / 27 % | +1.86 |
| htdemucs_ft | vocals | yes | -13.0 | 89 % | 1542 | 9.6 | 45 / 50 / 52 / 60 % | +0.12 |
| bs_roformer_sw | bass | yes | -0.3 | 86 % | 491 | 3.1 | 1 / 5 / 25 / 48 % | +4.50 |
| bs_roformer_sw | drums | yes | -23.9 | 48 % | 735 | 4.6 | 57 / 66 / 71 / 79 % | +0.50 |
| bs_roformer_sw | guitar | no | -37.1 | 1 % | 1804 | 11.2 | 5 / 12 / 18 / 33 % | +2.72 |
| bs_roformer_sw | other | yes | -23.0 | 55 % | 1567 | 9.8 | 2 / 7 / 11 / 26 % | +10.01 |
| bs_roformer_sw | piano | no | -107.7 | 0 % | 677 | 4.2 | 5 / 17 / 27 / 48 % | +2.87 |
| bs_roformer_sw | vocals | yes | -12.7 | 89 % | 1583 | 9.9 | 71 / 73 / 73 / 78 % | +0.10 |

Cross-separator, same stem name (share of this separator's onsets where the other's peak is within 3 / 10 ms; median other - this):

| stem | this | other | within 3 / 10 ms | median ms | MAD ms |
|---|---|---|---|---|---|
| drums | hpss | htdemucs_ft | 53 / 66 % | -0.12 | 2.05 |
| drums | hpss | bs_roformer_sw | 46 / 60 % | -0.31 | 4.25 |
| other | hpss | htdemucs_ft | 24 / 41 % | +0.44 | 14.32 |
| other | hpss | bs_roformer_sw | 33 / 43 % | +0.22 | 13.74 |
| bass | htdemucs_ft | bs_roformer_sw | 36 / 42 % | -0.84 | 15.43 |
| drums | htdemucs_ft | hpss | 71 / 82 % | +0.22 | 0.38 |
| drums | htdemucs_ft | bs_roformer_sw | 87 / 95 % | -0.12 | 0.16 |
| other | htdemucs_ft | hpss | 24 / 40 % | -0.22 | 15.94 |
| other | htdemucs_ft | bs_roformer_sw | 20 / 37 % | -0.05 | 16.73 |
| vocals | htdemucs_ft | bs_roformer_sw | 48 / 59 % | -0.02 | 4.71 |
| bass | bs_roformer_sw | htdemucs_ft | 35 / 47 % | +0.95 | 12.38 |
| drums | bs_roformer_sw | hpss | 68 / 81 % | +0.32 | 0.34 |
| drums | bs_roformer_sw | htdemucs_ft | 91 / 97 % | +0.12 | 0.15 |
| other | bs_roformer_sw | hpss | 41 / 50 % | +0.19 | 9.57 |
| other | bs_roformer_sw | htdemucs_ft | 22 / 39 % | +0.74 | 15.01 |
| vocals | bs_roformer_sw | htdemucs_ft | 43 / 56 % | +0.01 | 7.99 |

Reading:

- **Drums: the two neural separators agree with each other almost exactly.** For 87-91 %
  of their drum onsets the other's drum-stem peak is within 3 ms (MAD 0.15 ms). The full
  mixture agrees with them less often (66-69 % within 3 ms). On Tier B, where there is
  truth, the mixture's misses are its peak going to another hit in the window (above);
  here that is likely but not checked, and without truth which one is right cannot be
  told. That two different separators agree to 0.15 ms points the way of the stems.
- **HPSS's percussive stem is not a drum stem here.** It has 1,423 onsets (8.9 per second)
  against 735-789 for the neural drum stems, and its peaks are the mixture's (93 % within
  3 ms): most likely the attacks of every instrument, not only the drums (which ones was
  not checked). It agrees with the neural drum stems on 68-71 % of their onsets.
- **Bass: no bass stem agrees with anything.** The two separators' bass stems agree on 35-36 %
  of onsets within 3 ms (MAD 12-15 ms), and with the mixture on 5-12 %. The envelope's
  per-period peaks (Tier A) are one known cause; whether the 808's long notes add others
  was not checked. Bass timing on this song is unsolved (Open questions 1).
- **The flags matter on real music.** RoFormer's guitar stem (bleed, -37.1 dB, 1 % of frames)
  gives 1,804 onsets and its piano stem (silent, -107.7 dB) 677, of which 12-17 % agree with
  the mixture's peak within 3 ms; both are flagged. htdemucs' drum stem, which the full-band rule had dropped, is kept by the band
  rule.
- **Cost depends on contention.** RoFormer ran holding the heavy-job lock with no other
  heavy job (447 s per audio minute, 20 minutes for the song); htdemucs' 985 s is from a
  run while other tracks' jobs shared the CPU. Holding the lock, htdemucs took 243-405 s
  per audio minute in the repeatability runs and RoFormer 341; on Tier A, under the same
  contention, 405 against RoFormer's 839 (calibration table).

### Repeatability (invariant 5; `shared/results/S/diagnostics/repeat_<separator>_<case>.json`)

Each candidate separator run twice from scratch on two items (`m2m sepeval repeat
--shift-s 0`; the separator's `separate` directly, no cache, holding the heavy-job lock).
HPSS and htdemucs at code 4b67551 (d137d23 after the rebase); RoFormer at d137d23, added
once the ADTOF result made it the recommendation:

| separator | item | stems | identical PCM | largest sample difference | s per audio min |
|---|---|---|---|---|---|
| hpss | Tier A `song_44` | drums, other | yes | 0 | 12 |
| hpss | Tier B `egmd01` | drums, other | yes | 0 | 11 |
| htdemucs_ft | Tier A `song_44` | bass, drums, other, vocals | yes | 0 | 243 |
| htdemucs_ft | Tier B `egmd01` | bass, drums, other, vocals | yes | 0 | 405 |
| bs_roformer_sw | Tier A `song_44` | bass, drums, guitar, other, piano, vocals | yes | 0 | 341 |
| bs_roformer_sw | Tier B `egmd01` | bass, drums, guitar, other, piano, vocals | yes | 0 | 341 |

All three are bit-for-bit repeatable at 6 threads with the runner's seeds. DrumSep was not
checked (not recommended). htdemucs' two `egmd01` runs took 313 and 163 s: light jobs from
other tracks still share the CPU under the lock, so single wall times vary by up to 2x. The chunk-boundary (shift) test was skipped: no matrix
result pointed at segment edges (the coordinator's condition), and audio-separator's
long-file chunk mode is never used.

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
   bass signal near 115 Hz, so on Tier A no bass stem, true or separated, gives usable
   timing with it (p95 23-30 ms). At Tier B's 151 Hz the true bass stem does (13.8 ms) and
   separated stems still do not. A period-robust envelope (a longer window on the low bins,
   flux smoothed over a period, or the first peak above a threshold instead of the maximum)
   was not tried; it is the lattice's rule, not the stems stage's. Until then bass is best
   timed on the full-band mixture, which is right where a bass note sits on a drum hit and
   wrong where it does not (Tier B).
2. **The refinement rule on real drums (lattice owner).** One +-30 ms window for every class
   and "largest peak wins": on Tier B, kick misses go to other classes' hits (bands remove
   most), hi-hat misses to snares and kicks (bands do not), and most snare misses land where
   no true event is (cause not checked). Per-class windows, or the nearest peak (track E's
   `refine_rule`), were not tried here. Refining ADTOF's hits on the full mixture, the
   current rule, lowers snare f1 at 5 ms from 0.63 to 0.47.
3. **The lattice's single refine bias.** `lattice.refine` removes -4.19 ms, measured on click
   tracks. Drum hits peak 3.4-3.9 ms early in every source and pitched notes elsewhere
   (`timing_source.json`), and most of `hybrid`'s end-to-end gain came from removing the
   bias per class. Per-class refine biases need no separator; the lattice owner may want
   them regardless of this track.
4. **Licences.** HPSS is MIT (our code, no weights). htdemucs_ft's weights (the MIT tag on
   them is disputed), BS-RoFormer SW and DrumSep (no licence stated where published) are
   all recorded `unverified`; DECISIONS answer 1 allows them in the default profile. A
   licence-clean pipeline has HPSS and nothing else from this track.
5. **Pitched timing on real recordings is unmeasured.** Tier A's pitched notes are
   synthetic with linear attacks; Tier B's backing is synthesized by the same renderer.
   Only the drums are real. On user song 1, with no truth, only agreement between signals is
   measured (Results, Tier C).
6. **Not run (Phase 2):** Tier B's other six plain grooves, the limited `_lim` mixes, the
   loudness-normalisation test, DrumSep on Tier B, and a `m2m bench` profile for the
   recommendation (RoFormer + ADTOF + `stem_band`), which would separate every Tier A
   MP3 variant.
7. **GPU cost** is not measured; the machine has none.
8. **A kick layered with an 808 (version 2; addressed by task 2's level gate, first
   section).** When the kick and an 808 sound together, the
   drum stem keeps the kick (-5.2 dB in the kick band) and the guard does not fire, but
   `stem_band` is worse than ADTOF's own time there (`layered_130`: kicks within 5 ms 0.81
   against 0.92, p95 14.7 against 9.6 ms). Task 2 found the cause (BS-RoFormer smears the
   kick into the 20 ms before it, and the log flux peaks on that quiet ramp) and the level
   gate fixes it (kick F1@5 0.788 -> 0.909). Still open: a real song with a layered kick. Tier A's kicks show a little of it: fewer within
   5 ms on `stem_band` than at ADTOF's time (0.974 against 0.996), though a lower p95 (2.2
   against 3.2 ms). A second rule,
   "the drum stem's kick band holds less than the bass stem's", fixes the layered case but
   costs Tier B (kicks within 5 ms 0.853 -> 0.801; at a -3 dB margin 0.829), because on real
   kits the bass stem often holds as much kick-band power as the drum stem (5th percentile of
   drums minus bass -1.9 dB, against -4.6 to -3.1 dB on `layered_130`). Not adopted. The 808
   in a real song may also be partly in the drum stem, which neither the set nor user song 1 has.
9. **Tempo octave on 808 songs (track T).** beat_this reads 75 BPM on the 808 set's two
   150 BPM cases as on user song 1, so every profile fails the 808 set's tempo gate; the guard's
   events are unaffected (they are scored by sample).

## Notes for the coordinator

Changes outside the stems stage, all needed for it; please review them at merge:

- `pipeline.py`: stage 1 moved into `Pipeline.run_stems(inp, k_audio, spec=None)`, so the
  harness can run a separator on a prepared item without the rest of the pipeline. It
  now computes energy flags per stem (`m2m.stem_flags`, from the stem files, after the
  cached separation) and merges them into `stems.json` as later stages see it.
  `separation.py` is part of the stems cache key; it keeps its older full-band
  `stem_energy` byte-identical on purpose, so that no cached separation re-runs. The key
  `run_stems` returns now includes the flag code and the flags, so every profile's later
  stages (`stems: none` included) re-run once after the merge. Behaviour for `stems: none` and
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
  If it switches, use the percussive stem only (`stems.hpss` with `emit: [drums]`, as in
  `s_hpss_drums`): on Tier A it raises precision (0.945 -> 0.980 on the songs) and silences
  the drumless case; it does not help timing on real drums. Never run a detector on HPSS's
  harmonic stem.
- **Drum sub-stems are not chart stems.** The chart's stems are the separator's (FORMAT's
  stem names); DrumSep's kick / snare / toms / hi-hat / cymbals split one of them, so they
  exist only in the harness (`timing_source: substem` is refused by the lattice). If a later
  phase wants them, the contract needs a place for sub-stems first.
- **The lattice's current refinement on real drums** (full mixture, largest peak within
  +-30 ms) lowers ADTOF's snare f1 at 5 ms from 0.63 to 0.47 on Tier B and its overall f1
  at 10 ms from 0.751 to 0.715 (Results, ADTOF). `timing_source: stem_band` fixes most of it
  when a drum stem exists; without one, per-class bands on the mixture (`mixture`) get about
  40 % of the gain. Open questions 2.
- **Rebase onto main 498499b** (2026-12-07, after every Tier B and Tier C run). Result files
  keep the commit they were run at; the same commits after the rebase: 0685ac3 -> d8605d0,
  83a1b18 -> 0dec53f, b3b2d15 -> 16fac62, e8f1184 -> c5adbef, f72b966 -> afe111d, dc60e5b
  -> 0b34603, 9fe2dd7 -> 8767ad9, d48a453 -> 524e86e, 1179bb8 -> ce54806, 99ba466 -> 07e7d85,
  06acae5 -> bbd14c0, 4b67551 -> d137d23. Main's `stems.oracle` 0.1.1 (7ecf4fc) re-runs the
  oracle stems once; the neural and HPSS separations stay cached (their code is unchanged).
- `scripts/s_adtof_tierb.py` is a harness script, not a pipeline stage: it imports ADTOF
  from main's `events_adtof` and changes nothing there.
- **Version 2 (band guard), for review:** `lattice.py` gains the setting
  `timing_band_floor_db` (default null; validated to need `timing_source` `stem` or
  `stem_band`) and the stat `band_guard`; `timing_source.py` gains `EnvelopeBank.band_power`,
  `band_rel_db` and `refine(..., band_floor_db)` (with the argument unset, `refine` is
  unchanged), and `Refined` two fields. Every profile's lattice re-runs once after the merge
  (its settings gain the key). New: `profiles/modular_drums_guard.yaml` (`default.yaml` and
  `modular_drums.yaml` untouched), `m2m synth808` (`cli.py`), `src/m2m/synth_808.py`, the
  two scripts, tests in `tests/test_separation.py` and `tests/test_synth_808.py`. Outputs:
  `shared/datasets/tier_a_808/`, `shared/cache/track_s/kick/`,
  `shared/cache/track_s/user_song_1_<profile>_bpm150/`, `shared/results/S/diagnostics/band_guard.json`.
- **Version 2 task 2 (level gate), for review.** `lattice.py` needed a change: track E may
  touch the same file.
  - **`lattice.py`:** the setting `timing_level_gate_db` (default null; validated to be a
    positive number and to need `timing_source` `stem` or `stem_band`), one more argument
    to `ts.refine`, a per-class count, and the stat `level_gate`.
  - **`timing_source.py`:** gains `EnvelopeBank.level_db`, `gated_peak` and
    `refine(..., level_gate_db)`. With the argument unset, `refine` is unchanged; where the
    gate rejects nothing, the result is exactly the plain maximum. `Refined` gains one field
    (`level_gated`).
  - **Re-runs:** every profile's lattice re-runs once after the merge.
  - **New files:** `profiles/modular_drums_guard_gate.yaml` (`default.yaml` and the other
    profiles untouched), `scripts/s_level_gate.py`, and a test in
    `tests/test_separation.py`.
  - **Work directories:** benches ran only in `shared/cache/track_s/work` and
    `shared/cache/track_s/work_user_song_1` (hard-linked copies, as asked). Every stage cache miss
    deletes its directory before writing, and charts are replaced atomically, so nothing
    wrote through the links into `phase2/work` or `phase3/work`. Track S's earlier
    `shared/cache/track_s/work` (version 1's separation evaluation, stems only) was moved
    to `shared/cache/track_s/work_v1_sepeval` to make room.
  - **Outputs:** `shared/cache/track_s/layered/` and
    `shared/results/S/diagnostics/level_gate.json`.
- E-GMD's audio and MIDI are offset by a constant per file (-18 to +22 ms). Anyone else
  using E-GMD for timing truth needs the same correction (`egmd.alignment_offset`).
