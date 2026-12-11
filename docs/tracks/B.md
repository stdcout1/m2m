# Track B: every genre with equal benchmarks, rock and band first-class

Brief: `tracks/B-band-genres.md`. Status 2026-12-11: **report, round 3** (section 8: the proposals under the decision rules, at main; 8.7: in `split` since a2d76c2). Every number below comes from a
result file under `shared/results/B/` (or SPLIT's, named) and the commands in
"Reproduce".

## Summary

- **Five genre sets, one method.** Rock, rock played live, pop, electronic and rap each have 25
  excerpts of 60 s from GigaMIDI. They are rendered by our own sample-exact SoundFont
  renderer, and every note has its own attack-start truth. The parts are drums, bass,
  guitar, piano and other; there are no vocals. The band sets with real instrument samples
  (Slakh test split) and real recordings (RWC-P) stay in the table beside them.
- **Parity table** (section 2): F1 at 5, 10, 20 and 50 ms per genre and part, with bootstrap
  intervals over each set's songs. Rock is not behind on drums or on the whole-song chart.
  It is behind on **bass recall**, **guitar precision** and, when played live, on the
  **whole-song chart at 5 ms** and **soft drum hits**.
- **Rock's losses** (section 3):
  - **Fixed here: bass notes behind the beat.**
    - `split` charts the bass on the grid only, and 46 % of rock's bass notes sit more than the
      lattice's 12 ms behind it.
    - The `split_bass_offgrid` profile lets them in at their measured time. Expert bass F1 at
      50 ms rises on every set: rock 0.694 → 0.935, pop 0.713 → 0.863, Slakh test 0.836 →
      0.907.
    - **Round 2 (section 8): it fails Tier A's bass gate and loses p95 on the ranking set.**
    - Its replacement, `split_bass_late` (split_v1 0.8.3's `late_window`), admits only late
      notes of a song whose bass sits behind the beat. It passes the gate, wins or ties on the
      ranking set, and wins on every genre set. It is proposed for `split`.
  - **Fixed here: distorted-guitar false onsets.** A guitar onset-confidence floor of 0.65
    (`split_guitar_floor65`) raises guitar precision at 50 ms on rock from 0.694 to 0.869.
    Expert guitar F1 at 50 ms: rock 0.745 → 0.848, rock played live 0.792 → 0.851, Slakh
    test 0.712 → 0.812, pop flat (0.793 → 0.791), rap −0.008.
    - Round 2 (section 8): alone, it wins guitar on the ranking set (F1 tight at 10 ms, true
      and separated) and on separated rock. It is proposed for `split`; guitar is ungated.
- **Round 2: the proposals under the decision rules** (section 8, at main): each alone and
  both together, against `split`, on Tier A, the Slakh test split and every genre set.
- **Round 3: `split` takes both** (section 8.7, a2d76c2, split_v1 0.9.1): the bass's late
  window and the guitar floor of 0.65. Tier A's gate passes with the values of before; a rock
  song's charts are round 2's apart from track E's crash holds. `split_late_floor_off` keeps
  the bass and guitar of before.
  - **Handed over with numbers:**
    - the whole-song chart's grid time basis on live playing (track C);
    - soft drum hits in the expert tier (track C);
    - picked-bass attack timing (SPLIT).
- **Cannot be had:**
  - tight vocal truth in any genre set (rendering voices would need a generative model);
  - rap vocals with licensed, timed audio;
  - tight truth on real recordings through MIDI alignment.

  The numbers and alternatives are in section 4.
- **The aligner** for the human's recordings is built, measured and calibrated (section 5).
  Its truth is loose, scored at 20 and 50 ms only. Its arrangement check refuses another song
  and a missing section.
- **Contract:** two additions to `bench/BENCHMARK.md` (section 6). No change to `spec/`. Rounds
  2 and 3 add none; the change is to `profiles/split.yaml` and split_v1 (section 8.7).

## 1. The sets

| set | genre (GigaMIDI styles) | items | artists | timing of the MIDI | tempo truth | parts present (of 25) | truth events (tight share) | disk |
|---|---|---|---|---|---|---|---|---|
| `tier_b_rock` | rock | 25 × 60 s | 12 | grid 16, live 3, unclassified 6 | 19 | drums 25, bass 25, guitar 25, piano 7, other 22 | drums 9,344 (1.00), bass 4,741 (1.00), guitar 25,698 (0.92), other 3,974 (0.62), piano 2,204 (1.00) | 529 MB |
| `tier_b_rock_live` | rock, drums played in by hand | 25 × 60 s | 10 | live 25 | 0 | drums 25, bass 25, guitar 25, piano 11, other 22 | drums 8,575 (1.00), bass 3,868 (1.00), guitar 14,483 (0.88), other 5,869 (0.64), piano 3,447 (1.00) | 508 MB |
| `tier_b_pop` | pop | 25 × 60 s | 11 | grid 14, live 4, unclassified 7 | 15 | drums 25, bass 25, guitar 17, piano 13, other 22 | drums 8,564 (1.00), bass 3,481 (1.00), guitar 9,019 (0.84), other 9,286 (0.77), piano 3,361 (1.00) | 445 MB |
| `tier_b_electronic` | house 6, techno 10, downtempo 4, dance 2, breakbeat 2, EDM 1 | 25 × 60 s | 11 | grid 15, live 5, unclassified 5 | 18 | drums 25, bass 25, guitar 21, piano 16, other 25 | drums 12,312 (1.00), bass 6,214 (1.00), guitar 8,080 (0.94), other 11,294 (0.67), piano 6,090 (1.00) | 517 MB |
| `tier_b_rap` | rap | 25 × 60 s | 10 | grid 16, live 3, unclassified 6 | 18 | drums 25, bass 25, guitar 15, piano 18, other 24 | drums 8,325 (1.00), bass 3,098 (1.00), guitar 5,220 (1.00), other 7,023 (0.55), piano 4,277 (1.00) | 471 MB |
| `tier_b_slakh_test_split` (SPLIT) | band and pop, real-instrument samples (Slakh test split) | 32 × 60 s | – | – | yes | as Slakh | MIDI shifted by each stem's measured latency | 362 MB |
| `tier_b_rwc_p_split` (SPLIT) | Japanese pop, recorded | 30 × 45 s | – | – | yes | no stems | aligned MIDI (loose); vocals by F0 | 182 MB |

How the GigaMIDI sets are built (`m2m.tier_b_gigamidi build`):

- **Selection:**
  - The songs are whole songs from GigaMIDI's curated styles, with the parts the genre needs:
    drums, bass and guitar for rock; drums, bass and a harmony part for the others.
  - At most 4 songs per artist.
  - One 60 s excerpt per song, seeded.
  - Every file in Lakh's matched set is left out: Slakh rendered those, and Basic Pitch
    trained on Slakh. The count is 0 in every set.
  - `rock_live` excludes `tier_b_rock`'s songs.
  - Pop and rap are the limits: their whole songs with drums and bass come from 11 and 10
    artists.
- **Rendering:**
  - Our own SoundFont 2 renderer (`src/m2m/sf2.py`) starts each note at its exact MIDI time,
    to a fraction of a sample.
  - Each song is rendered with FluidR3 GM (MIT) or GeneralUser GS 2.0.3 (seeded per song, and
    recorded in case.json).
  - Drum kits: the files' own for rock and pop; Electronic or TR-808 for electronic; TR-808
    for rap.
- **Truth:**
  - Each note is rendered again alone. Its time is its attack start: the first sample whose
    trailing 1 ms RMS reaches 10 % of its peak. That is SPLIT's definition, applied note by
    note.
  - A note that rises from 10 % to 50 % of its peak within 25 ms is `truth.render` (tight).
  - Slower swells are `truth.render_soft`, loose: they count at 20 and 50 ms only. They are
    strings, pads, some distorted guitars and low bass notes.
  - The renderer is exact, so a tight note's truth error is the definition's own. A test
    checks four fractional starts.
- **Tempo truth:**
  - `tempo_truth` is set only where the MIDI's tempo map describes its notes: the
    `grid`-timed files, whose notes sit on the 32nd or 32nd-triplet grid.
  - Performance-timed MIDI (`rock_live`) has no tempo truth, so its tempo and beat metrics are
    not reported.
- **Vocals:** a track named as the vocal melody is rendered with its own General MIDI program
  and counted as `other`. Rock has 8 such tracks, rock_live 10, pop 4, electronic 4 and rap 3.
  This is not singing (section 4).
- **Licence:** non-commercial research only.
  - GigaMIDI is CC BY-NC 4.0 and gated. The audio stays in `shared/` and is never committed.
  - FluidR3 GM is MIT.
  - The GeneralUser GS licence allows use in music without restriction; its author cannot
    vouch for every sample's origin.
- **Size parity:**
  - The genre sets are all 25 × 60 s (25 min of audio).
  - The intervals in section 2 show what that buys:
    - about ±0.03 to ±0.06 on drums;
    - about ±0.1 on bass and guitar at 5 ms, wider for parts present in few songs (rock's
      piano: 7 songs).

## 2. Parity table

How to read the tables:

- Each cell is F1 at a tolerance, pooled over the set's songs, with the 95 % percentile
  interval of 1,000 bootstrap draws of that set's own songs in brackets.
- The tier is expert. The profile is `split`, the pipeline as it stands.
- `f1_tight_*` count only truth whose timing is known to 3 ms ("-" where a set has none).
- `songs` counts the songs where the part plays.
- Columns:
  - `truth`: the part's truth onsets;
  - `notes`: the chart's onsets.
- The whole-song chart is scored by note precision against every truth onset.
- `other` is not charted by `split` (strings, pads, the vocal-line patches).
- The Slakh test split has no vocals. Separation gives 5 of its songs a vocal chart (327
  notes, all false); that row is left out.
- Built by `scripts/track_b/parity_tables.sh split`.

#### `split`, true stems


**drums**

| set | songs | truth | notes | f1_5ms | f1_10ms | f1_20ms | f1_50ms | f1_tight_5ms | f1_tight_10ms |
|---|---|---|---|---|---|---|---|---|---|
| rock | 24 | 5514 | 5412 | 0.932 [0.898, 0.962] | 0.936 [0.904, 0.964] | 0.936 [0.904, 0.965] | 0.936 [0.904, 0.965] | 0.932 [0.898, 0.962] | 0.936 [0.904, 0.964] |
| rock_live | 25 | 5661 | 4459 | 0.804 [0.745, 0.861] | 0.833 [0.775, 0.886] | 0.842 [0.784, 0.894] | 0.842 [0.785, 0.894] | 0.804 [0.745, 0.861] | 0.833 [0.775, 0.886] |
| pop | 25 | 5575 | 4580 | 0.873 [0.828, 0.911] | 0.883 [0.839, 0.920] | 0.885 [0.843, 0.921] | 0.886 [0.845, 0.921] | 0.873 [0.827, 0.911] | 0.883 [0.839, 0.920] |
| electronic | 25 | 7202 | 6454 | 0.866 [0.816, 0.909] | 0.878 [0.829, 0.920] | 0.879 [0.830, 0.921] | 0.880 [0.831, 0.922] | 0.866 [0.816, 0.909] | 0.878 [0.829, 0.920] |
| rap | 25 | 4985 | 4568 | 0.821 [0.732, 0.890] | 0.825 [0.737, 0.892] | 0.828 [0.745, 0.893] | 0.829 [0.746, 0.893] | 0.821 [0.732, 0.890] | 0.825 [0.737, 0.892] |
| slakh_test | 31 | 6531 | 5065 | 0.763 [0.705, 0.819] | 0.793 [0.744, 0.840] | 0.804 [0.755, 0.849] | 0.805 [0.756, 0.849] | 0.765 [0.705, 0.824] | 0.795 [0.747, 0.843] |

**bass**

| set | songs | truth | notes | f1_5ms | f1_10ms | f1_20ms | f1_50ms | f1_tight_5ms | f1_tight_10ms |
|---|---|---|---|---|---|---|---|---|---|
| rock | 24 | 4261 | 2682 | 0.453 [0.312, 0.588] | 0.559 [0.431, 0.680] | 0.613 [0.494, 0.717] | 0.694 [0.592, 0.776] | 0.453 [0.312, 0.588] | 0.559 [0.431, 0.680] |
| rock_live | 25 | 3666 | 3030 | 0.635 [0.546, 0.716] | 0.682 [0.586, 0.766] | 0.734 [0.657, 0.802] | 0.793 [0.739, 0.839] | 0.635 [0.546, 0.716] | 0.682 [0.586, 0.766] |
| pop | 24 | 3079 | 2171 | 0.507 [0.362, 0.654] | 0.579 [0.436, 0.724] | 0.635 [0.519, 0.756] | 0.713 [0.619, 0.813] | 0.506 [0.361, 0.654] | 0.578 [0.435, 0.724] |
| electronic | 24 | 5417 | 4324 | 0.664 [0.540, 0.764] | 0.730 [0.634, 0.809] | 0.756 [0.683, 0.823] | 0.816 [0.764, 0.865] | 0.664 [0.540, 0.764] | 0.730 [0.634, 0.809] |
| rap | 24 | 2763 | 2089 | 0.635 [0.510, 0.734] | 0.669 [0.549, 0.767] | 0.697 [0.593, 0.781] | 0.757 [0.687, 0.821] | 0.635 [0.510, 0.734] | 0.669 [0.549, 0.767] |
| slakh_test | 31 | 4151 | 3395 | 0.590 [0.460, 0.709] | 0.661 [0.540, 0.775] | 0.746 [0.662, 0.820] | 0.822 [0.770, 0.875] | 0.750 [0.647, 0.833] | 0.801 [0.716, 0.876] |

**guitar**

| set | songs | truth | notes | f1_5ms | f1_10ms | f1_20ms | f1_50ms | f1_tight_5ms | f1_tight_10ms |
|---|---|---|---|---|---|---|---|---|---|
| rock | 25 | 6119 | 7892 | 0.338 [0.244, 0.441] | 0.555 [0.432, 0.675] | 0.676 [0.560, 0.782] | 0.782 [0.727, 0.833] | 0.359 [0.260, 0.466] | 0.588 [0.456, 0.701] |
| rock_live | 25 | 5550 | 5806 | 0.263 [0.184, 0.352] | 0.503 [0.380, 0.633] | 0.628 [0.525, 0.732] | 0.813 [0.774, 0.857] | 0.297 [0.201, 0.386] | 0.564 [0.427, 0.694] |
| pop | 17 | 3736 | 3203 | 0.251 [0.138, 0.421] | 0.512 [0.320, 0.745] | 0.679 [0.494, 0.843] | 0.806 [0.743, 0.866] | 0.318 [0.199, 0.459] | 0.649 [0.488, 0.801] |
| electronic | 21 | 3575 | 3294 | 0.411 [0.175, 0.634] | 0.559 [0.306, 0.786] | 0.681 [0.505, 0.841] | 0.850 [0.761, 0.915] | 0.418 [0.162, 0.639] | 0.565 [0.294, 0.791] |
| rap | 15 | 3013 | 2596 | 0.413 [0.285, 0.568] | 0.767 [0.634, 0.887] | 0.828 [0.709, 0.910] | 0.876 [0.834, 0.925] | 0.413 [0.285, 0.568] | 0.767 [0.634, 0.887] |
| slakh_test | 32 | 7351 | 6697 | 0.322 [0.246, 0.403] | 0.530 [0.447, 0.622] | 0.650 [0.580, 0.723] | 0.771 [0.726, 0.822] | 0.430 [0.282, 0.559] | 0.633 [0.479, 0.746] |

**piano**

| set | songs | truth | notes | f1_5ms | f1_10ms | f1_20ms | f1_50ms | f1_tight_5ms | f1_tight_10ms |
|---|---|---|---|---|---|---|---|---|---|
| rock | 7 | 1211 | 1116 | 0.505 [0.084, 0.829] | 0.865 [0.687, 0.957] | 0.931 [0.896, 0.957] | 0.932 [0.897, 0.958] | 0.505 [0.084, 0.829] | 0.865 [0.687, 0.957] |
| rock_live | 10 | 1668 | 1371 | 0.788 [0.597, 0.936] | 0.834 [0.654, 0.952] | 0.860 [0.728, 0.955] | 0.865 [0.732, 0.959] | 0.788 [0.597, 0.936] | 0.834 [0.654, 0.952] |
| pop | 13 | 1290 | 1334 | 0.525 [0.324, 0.701] | 0.832 [0.715, 0.905] | 0.872 [0.782, 0.927] | 0.872 [0.782, 0.927] | 0.525 [0.324, 0.701] | 0.832 [0.715, 0.905] |
| electronic | 15 | 2700 | 2341 | 0.542 [0.350, 0.745] | 0.832 [0.768, 0.887] | 0.866 [0.812, 0.910] | 0.884 [0.823, 0.923] | 0.542 [0.350, 0.745] | 0.832 [0.768, 0.887] |
| rap | 18 | 2569 | 2333 | 0.557 [0.412, 0.696] | 0.913 [0.874, 0.945] | 0.925 [0.888, 0.955] | 0.927 [0.891, 0.956] | 0.557 [0.412, 0.696] | 0.913 [0.874, 0.945] |
| slakh_test | 32 | 4358 | 4067 | 0.502 [0.390, 0.604] | 0.819 [0.758, 0.873] | 0.873 [0.820, 0.915] | 0.876 [0.824, 0.918] | 0.501 [0.387, 0.604] | 0.820 [0.759, 0.875] |

**whole-song chart (expert)**: note precision against every truth onset (and against the tight ones, where at least half the truth is tight)

| set | songs | notes | P5 | P10 | P20 | P50 | tight P5 | tight P10 | tight P20 | tight P50 |
|---|---|---|---|---|---|---|---|---|---|---|
| rock | 25 | 5550 | 0.962 [0.933, 0.985] | 0.986 [0.979, 0.993] | 0.992 [0.987, 0.996] | 0.993 [0.987, 0.997] | 0.961 [0.934, 0.984] | 0.986 [0.980, 0.993] | 0.992 [0.988, 0.996] | 0.993 [0.988, 0.997] |
| rock_live | 25 | 4651 | 0.890 [0.836, 0.937] | 0.959 [0.939, 0.977] | 0.982 [0.969, 0.994] | 0.984 [0.971, 0.996] | 0.886 [0.832, 0.931] | 0.957 [0.937, 0.976] | 0.980 [0.964, 0.993] | 0.984 [0.970, 0.995] |
| pop | 25 | 4893 | 0.954 [0.909, 0.988] | 0.986 [0.968, 0.996] | 0.996 [0.992, 0.998] | 0.998 [0.996, 0.999] | 0.953 [0.906, 0.987] | 0.985 [0.966, 0.997] | 0.996 [0.991, 0.998] | 0.998 [0.996, 0.999] |
| electronic | 25 | 6631 | 0.964 [0.929, 0.986] | 0.968 [0.935, 0.989] | 0.972 [0.946, 0.990] | 0.978 [0.952, 0.994] | 0.963 [0.928, 0.986] | 0.968 [0.934, 0.989] | 0.972 [0.944, 0.990] | 0.976 [0.948, 0.993] |
| rap | 25 | 4749 | 0.933 [0.884, 0.971] | 0.950 [0.912, 0.979] | 0.957 [0.922, 0.984] | 0.968 [0.943, 0.988] | 0.928 [0.880, 0.971] | 0.947 [0.912, 0.979] | 0.954 [0.917, 0.984] | 0.961 [0.930, 0.986] |
| slakh_test | 32 | 5270 | 0.951 [0.916, 0.979] | 0.970 [0.934, 0.994] | 0.979 [0.948, 0.997] | 0.986 [0.965, 0.998] | 0.914 [0.865, 0.957] | 0.954 [0.913, 0.986] | 0.967 [0.929, 0.993] | 0.974 [0.947, 0.994] |

#### `split`, separated stems


**drums**

| set | songs | truth | notes | f1_5ms | f1_10ms | f1_20ms | f1_50ms | f1_tight_5ms | f1_tight_10ms |
|---|---|---|---|---|---|---|---|---|---|
| slakh_test | 31 | 6531 | 5053 | 0.750 [0.687, 0.807] | 0.789 [0.739, 0.833] | 0.803 [0.756, 0.846] | 0.803 [0.756, 0.846] | 0.752 [0.688, 0.812] | 0.790 [0.739, 0.836] |
| rwc_p | 28 | 5546 | 4526 | 0.182 [0.092, 0.298] | 0.277 [0.165, 0.407] | 0.565 [0.424, 0.692] | 0.838 [0.789, 0.877] | - | - |

**bass**

| set | songs | truth | notes | f1_5ms | f1_10ms | f1_20ms | f1_50ms | f1_tight_5ms | f1_tight_10ms |
|---|---|---|---|---|---|---|---|---|---|
| slakh_test | 31 | 4151 | 3527 | 0.429 [0.332, 0.521] | 0.589 [0.473, 0.698] | 0.692 [0.594, 0.786] | 0.799 [0.743, 0.844] | 0.545 [0.456, 0.623] | 0.728 [0.645, 0.791] |
| rwc_p | 28 | 4161 | 2936 | 0.072 [0.042, 0.113] | 0.143 [0.084, 0.219] | 0.278 [0.203, 0.357] | 0.589 [0.523, 0.648] | - | - |

**guitar**

| set | songs | truth | notes | f1_5ms | f1_10ms | f1_20ms | f1_50ms | f1_tight_5ms | f1_tight_10ms |
|---|---|---|---|---|---|---|---|---|---|
| slakh_test | 30 | 7138 | 5911 | 0.264 [0.198, 0.334] | 0.451 [0.375, 0.531] | 0.580 [0.512, 0.649] | 0.700 [0.647, 0.750] | 0.328 [0.208, 0.438] | 0.538 [0.404, 0.646] |
| rwc_p | 27 | 5371 | 6462 | 0.088 [0.070, 0.105] | 0.169 [0.134, 0.202] | 0.306 [0.257, 0.350] | 0.570 [0.530, 0.605] | - | - |

**piano**

| set | songs | truth | notes | f1_5ms | f1_10ms | f1_20ms | f1_50ms | f1_tight_5ms | f1_tight_10ms |
|---|---|---|---|---|---|---|---|---|---|
| slakh_test | 28 | 3791 | 3444 | 0.373 [0.268, 0.483] | 0.709 [0.616, 0.796] | 0.805 [0.731, 0.865] | 0.814 [0.738, 0.875] | 0.371 [0.268, 0.482] | 0.709 [0.615, 0.798] |
| rwc_p | 20 | 1805 | 1919 | 0.086 [0.041, 0.134] | 0.229 [0.127, 0.336] | 0.473 [0.345, 0.582] | 0.767 [0.698, 0.830] | - | - |

**vocals**

| set | songs | truth | notes | f1_5ms | f1_10ms | f1_20ms | f1_50ms | f1_tight_5ms | f1_tight_10ms |
|---|---|---|---|---|---|---|---|---|---|
| rwc_p | 30 | 3141 | 4688 | 0.108 [0.094, 0.122] | 0.197 [0.176, 0.216] | 0.341 [0.307, 0.369] | 0.587 [0.548, 0.619] | 0.110 [0.091, 0.130] | 0.195 [0.161, 0.228] |

**whole-song chart (expert)**: note precision against every truth onset (and against the tight ones, where at least half the truth is tight)

| set | songs | notes | P5 | P10 | P20 | P50 | tight P5 | tight P10 | tight P20 | tight P50 |
|---|---|---|---|---|---|---|---|---|---|---|
| slakh_test | 32 | 5276 | 0.949 [0.910, 0.977] | 0.968 [0.931, 0.991] | 0.978 [0.947, 0.996] | 0.986 [0.966, 0.998] | 0.911 [0.857, 0.953] | 0.952 [0.907, 0.984] | 0.966 [0.927, 0.991] | 0.974 [0.946, 0.994] |
| rwc_p | 30 | 4727 | 0.290 [0.166, 0.433] | 0.475 [0.331, 0.620] | 0.737 [0.604, 0.850] | 0.970 [0.956, 0.983] | - | - | - | - |

**What the table says.**

- **Drums:**
  - Every genre is at or above the band reference. Rock is the best: F1@10 0.936 against Slakh
    test's 0.793.
  - Live rock (0.833) and rap's TR-808 kit (0.825) are the lowest of the genre sets.
  - The intervals of rock and Slakh test do not overlap.
- **Bass:** rock is the lowest at every tolerance: F1@50 0.694, against 0.713 to 0.822
  elsewhere. Section 3.2 finds why and fixes it.
- **Guitar:**
  - At 50 ms rock (0.782) is level with Slakh test (0.771) and pop (0.806). At 10 ms all sets
    are low, 0.50 to 0.77.
  - Rock's loss is precision on distorted guitars (section 3.5).
- **Piano:** level across genres (F1@10 0.83 to 0.91). Rock has piano in 7 songs, hence its
  wide interval.
- **Whole-song chart:**
  - On grid-written material every genre is within 0.93 to 0.96 at 5 ms and 0.97 to 0.99 at
    50 ms.
  - Live rock loses at 5 ms only (0.890), to the grid time basis (section 3.3).
- **Separated stems:**
  - On band audio (Slakh test) separation costs the pitched parts 0.07 to 0.11 at 10 ms and
    the drums almost nothing.
  - RWC-P's real recordings are scored on DTW-aligned MIDI and say little below 20 ms.
  - Separated rock and pop are in section 3.7.

#### The proposal, `split_guitar_floor65` (bass off the grid and guitar floor 0.65)

Only the bass and guitar charts change. For drums, piano and the whole-song chart the point
values are the same as `split`'s; at most 3 notes of a set differ. Built by
`scripts/track_b/parity_tables.sh split_guitar_floor65`.

True stems, **bass**:

| set | songs | truth | notes | f1_5ms | f1_10ms | f1_20ms | f1_50ms | f1_tight_5ms | f1_tight_10ms |
|---|---|---|---|---|---|---|---|---|---|
| rock | 25 | 4479 | 4834 | 0.567 [0.425, 0.690] | 0.684 [0.565, 0.784] | 0.817 [0.734, 0.879] | 0.935 [0.913, 0.955] | 0.567 [0.425, 0.690] | 0.684 [0.565, 0.784] |
| rock_live | 25 | 3666 | 3799 | 0.693 [0.628, 0.769] | 0.745 [0.678, 0.813] | 0.820 [0.762, 0.881] | 0.882 [0.847, 0.920] | 0.693 [0.628, 0.769] | 0.746 [0.678, 0.813] |
| pop | 25 | 3125 | 3154 | 0.597 [0.468, 0.734] | 0.667 [0.556, 0.791] | 0.755 [0.663, 0.856] | 0.863 [0.808, 0.908] | 0.596 [0.467, 0.734] | 0.667 [0.556, 0.791] |
| electronic | 25 | 5461 | 5394 | 0.682 [0.565, 0.784] | 0.760 [0.672, 0.834] | 0.818 [0.757, 0.876] | 0.905 [0.869, 0.937] | 0.682 [0.565, 0.784] | 0.760 [0.672, 0.834] |
| rap | 25 | 2798 | 2736 | 0.688 [0.615, 0.754] | 0.738 [0.681, 0.795] | 0.803 [0.748, 0.855] | 0.864 [0.820, 0.904] | 0.688 [0.615, 0.754] | 0.738 [0.681, 0.795] |
| slakh_test | 32 | 4226 | 4484 | 0.645 [0.536, 0.739] | 0.725 [0.625, 0.814] | 0.843 [0.761, 0.902] | 0.932 [0.917, 0.945] | 0.782 [0.692, 0.849] | 0.832 [0.751, 0.885] |

True stems, **guitar**:

| set | songs | truth | notes | f1_5ms | f1_10ms | f1_20ms | f1_50ms | f1_tight_5ms | f1_tight_10ms |
|---|---|---|---|---|---|---|---|---|---|
| rock | 25 | 6119 | 5989 | 0.371 [0.279, 0.481] | 0.609 [0.486, 0.721] | 0.734 [0.629, 0.825] | 0.860 [0.832, 0.891] | 0.407 [0.306, 0.518] | 0.667 [0.553, 0.767] |
| rock_live | 25 | 5550 | 4736 | 0.279 [0.198, 0.372] | 0.532 [0.399, 0.661] | 0.658 [0.551, 0.763] | 0.849 [0.811, 0.888] | 0.324 [0.226, 0.416] | 0.615 [0.473, 0.741] |
| pop | 17 | 3736 | 2777 | 0.255 [0.131, 0.410] | 0.520 [0.306, 0.751] | 0.673 [0.494, 0.845] | 0.803 [0.735, 0.868] | 0.330 [0.204, 0.457] | 0.678 [0.530, 0.813] |
| electronic | 21 | 3575 | 2943 | 0.415 [0.149, 0.624] | 0.561 [0.276, 0.787] | 0.681 [0.485, 0.831] | 0.849 [0.750, 0.919] | 0.428 [0.146, 0.647] | 0.576 [0.276, 0.794] |
| rap | 15 | 3013 | 2433 | 0.411 [0.271, 0.573] | 0.759 [0.637, 0.880] | 0.820 [0.717, 0.903] | 0.868 [0.821, 0.918] | 0.411 [0.271, 0.573] | 0.759 [0.637, 0.880] |
| slakh_test | 32 | 7351 | 5274 | 0.321 [0.234, 0.417] | 0.534 [0.439, 0.621] | 0.655 [0.575, 0.735] | 0.770 [0.718, 0.826] | 0.491 [0.333, 0.629] | 0.723 [0.587, 0.821] |

Separated stems, **bass**:

| set | songs | truth | notes | f1_5ms | f1_10ms | f1_20ms | f1_50ms | f1_tight_5ms | f1_tight_10ms |
|---|---|---|---|---|---|---|---|---|---|
| slakh_test | 32 | 4226 | 4552 | 0.470 [0.375, 0.558] | 0.642 [0.533, 0.741] | 0.768 [0.668, 0.849] | 0.896 [0.878, 0.914] | 0.579 [0.501, 0.649] | 0.766 [0.705, 0.812] |
| rwc_p | 28 | 4161 | 4293 | 0.082 [0.055, 0.114] | 0.166 [0.114, 0.225] | 0.341 [0.268, 0.418] | 0.726 [0.681, 0.763] | - | - |

Separated stems, **guitar**:

| set | songs | truth | notes | f1_5ms | f1_10ms | f1_20ms | f1_50ms | f1_tight_5ms | f1_tight_10ms |
|---|---|---|---|---|---|---|---|---|---|
| slakh_test | 30 | 7138 | 4438 | 0.263 [0.193, 0.338] | 0.449 [0.368, 0.530] | 0.569 [0.496, 0.642] | 0.678 [0.628, 0.738] | 0.375 [0.254, 0.498] | 0.606 [0.493, 0.705] |
| rwc_p | 27 | 5371 | 3927 | 0.083 [0.061, 0.104] | 0.157 [0.116, 0.197] | 0.285 [0.224, 0.339] | 0.534 [0.478, 0.584] | - | - |

With the proposal:

- Rock's bass is level with the other genres at every tolerance. F1@50 is 0.935 against
  0.863 to 0.932.
- Its guitar is second only to rap at 20 and 50 ms (0.734 and 0.860).
- `songs` and `truth` rise for bass on rock, pop and Slakh test, because the bass is now
  charted in songs where too few grid positions kept it out before (presence).


## 3. Rock's losses and fixes

Rock is measured against the other genres and against the Slakh test split, all with true
stems, to separate our losses from the separator's.

### 3.1 Not a loss: drums and the whole-song chart on rock written to the grid

- **Drums:** expert F1 within 10 ms is 0.936 on rock, 0.883 on pop and 0.793 on the Slakh
  test split.
- **Whole-song expert chart:** note precision within 5 ms is 0.962 on rock, 0.954 on pop and
  0.951 on Slakh test.

### 3.2 Fixed here: bass notes behind the beat (recall)

- **The loss.** Rock's bass recall at 50 ms is 0.565, against 0.747 on Slakh test (true stems,
  expert).
- **Not detection.** Basic Pitch's candidates are there, but the expert chart drops many of
  them (`scripts/track_b/bass_cand.py`, within 50 ms):

  | set | candidates cover: pitch changes / repeats | the chart keeps: pitch changes / repeats |
  |---|---|---|
  | rock | 0.994 / 0.960 | 0.599 / 0.493 |
  | pop | 0.951 / 0.805 | 0.620 / 0.449 |
  | Slakh test | 0.988 / 0.991 | 0.737 / 0.729 |

- **Selection.** `split` charts the bass on the grid only: its `off_grid` lists guitar, piano
  and vocals, not bass.
  - Rock's bass candidates are on the lattice 54 % of the time; pop's 69 %, Slakh test's 74 %.
  - The same songs' drums are on it 93 to 100 %, so the grid is right and the bass sits behind
    it. The residual from the grid is median +8.6 ms and p90 +22 ms, and 46 % of bass
    candidates are beyond the lattice's 12 ms (Slakh test: +3.6 ms, +17.4 ms, 26 %)
    (`scripts/track_b/bass_grid.py`).
  - Why the bass is late: a rendered bass's attack starts after its note-on by its patch's
    attack time, and a played bass sits behind the beat as well.
- **The fix.** The `split_bass_offgrid` profile is `split` with `off_grid: [bass, guitar,
  piano, vocals]`. The bass becomes eligible off the grid at its measured time, as the other
  pitched parts already are. Only selection changes: the events and the whole-song charts are
  `split`'s.
- **Round 2 (section 8): not eligible.** On Tier A the bass sits on the grid, so its off-grid
  events are timing errors: `split_bass_offgrid` fails the bass gate. The late window
  (section 8.4) keeps the late notes of a bass that sits behind the beat, and passes.
- **Result** (true stems, expert, bass; F1 against tight truth; P and R at 50 ms):

| set | stems | profile | notes | P50 | R50 | F1 5 | F1 10 | F1 20 | F1 50 | lane contour | lane reversals |
|---|---|---|---|---|---|---|---|---|---|---|---|
| rock | true | `split` | 2682 | 0.898 | 0.565 | 0.453 | 0.559 | 0.613 | 0.694 | 0.885 | 0.019 |
| rock | true | `split_bass_offgrid` | 4834 | 0.901 | 0.973 | 0.567 | 0.684 | 0.817 | 0.935 | 0.798 | 0.026 |
| rock_live | true | `split` | 3030 | 0.876 | 0.724 | 0.635 | 0.682 | 0.734 | 0.793 | 0.736 | 0.044 |
| rock_live | true | `split_bass_offgrid` | 3799 | 0.867 | 0.898 | 0.693 | 0.746 | 0.821 | 0.882 | 0.725 | 0.049 |
| pop | true | `split` | 2171 | 0.862 | 0.608 | 0.506 | 0.578 | 0.634 | 0.713 | 0.582 | 0.158 |
| pop | true | `split_bass_offgrid` | 3154 | 0.859 | 0.867 | 0.596 | 0.667 | 0.755 | 0.863 | 0.543 | 0.142 |
| electronic | true | `split` | 4324 | 0.919 | 0.734 | 0.664 | 0.730 | 0.756 | 0.816 | 0.668 | 0.050 |
| electronic | true | `split_bass_offgrid` | 5394 | 0.910 | 0.899 | 0.682 | 0.760 | 0.818 | 0.905 | 0.659 | 0.045 |
| rap | true | `split` | 2089 | 0.879 | 0.664 | 0.635 | 0.669 | 0.697 | 0.757 | 0.878 | 0.060 |
| rap | true | `split_bass_offgrid` | 2736 | 0.874 | 0.855 | 0.688 | 0.738 | 0.803 | 0.864 | 0.832 | 0.033 |
| Slakh test | true | `split` | 3395 | 0.913 | 0.747 | 0.750 | 0.801 | 0.828 | 0.836 | 0.754 | 0.090 |
| Slakh test | true | `split_bass_offgrid` | 4484 | 0.905 | 0.960 | 0.782 | 0.832 | 0.894 | 0.907 | 0.751 | 0.053 |
| Slakh test | separated | `split` | 3527 | 0.869 | 0.739 | 0.545 | 0.728 | 0.803 | 0.813 | 0.766 | 0.055 |
| Slakh test | separated | `split_bass_offgrid` | 4552 | 0.864 | 0.931 | 0.579 | 0.766 | 0.847 | 0.865 | 0.762 | 0.046 |
| RWC-P | separated | `split` | 2936 | 0.712 | 0.502 | - | - | - | - | 0.550 | 0.194 |
| RWC-P | separated | `split_bass_offgrid` | 4293 | 0.715 | 0.737 | - | - | - | - | 0.555 | 0.169 |

  - Recall rises on every set, true and separated; precision moves by at most 0.009; F1 rises at
    every tolerance.
  - On RWC-P's real recordings (DTW-aligned truth, so P and R at 50 ms only), recall goes from
    0.50 to 0.74 at the same precision.
  - The cost: lane contour agreement falls on rock (0.885 → 0.798), with more and faster notes
    in each lane window. Elsewhere it moves by 0.05 or less.

- **Also tried: cutting repeated notes.**
  - The idea: Basic Pitch merges some runs of one pitch. `events.bp_attack_split`
    (`src/m2m/backends/events_split_repeats.py`, profile `split_bass_repeats`) cuts a bass
    note at each SuperFlux onset inside it where the stem attacks again.
  - It cut 184 of rock's 7,924 bass candidates. Expert bass F1@50 moved from 0.694 to 0.697 on
    rock and from 0.713 to 0.718 on pop.
  - It is kept, calibrated (+2.26 ms, unstable as bp_attack's) and tested, but not proposed.
    The loss was eligibility, not merging.

### 3.3 Handed over: the whole-song chart's grid time basis on live playing (track C)

- **The loss.** On `rock_live` the whole-song expert chart's note precision within 5 ms is
  0.890. On rock written to the grid it is 0.962; at 20 ms the two are 0.982 and 0.992.
- **Why.** That chart's `time_basis` is `grid`.
  - Each note sits at its lattice time, not its measured time.
  - On live playing those times differ: per song p50 0.7 to 7.1 ms, p95 up to 11.5 ms (the
    lattice's tau bounds it).
  - The split charts use `measured` and do not lose this way.
- **Replay** on the kept charts, the same notes timed by their events' samples:

  | set | grid P5 / P10 | measured P5 / P10 |
  |---|---|---|
  | rock_live | 0.890 / 0.959 | **0.969 / 0.975** |
  | pop | 0.954 / 0.986 | 0.980 / 0.992 |
  | rock | 0.962 / 0.986 | 0.967 / 0.990 |

- **Proposal.** The whole-song chart takes `time_basis: measured`, or states the grid's cost.
  This is track C's decision (whole-song rules) and the coordinator's (it changes every
  default chart).

### 3.4 Handed over: soft drum hits in the expert tier (track C)

- **The loss.** `rock_live`'s drum recall at 50 ms is 0.753, against 0.928 on rock written to
  the grid. Precision is 0.956 and 0.945.
- **Soft hits.**
  - Live-played MIDI carries ghost notes. In rock_live, 714 truth onsets of 5,661 (12.6 %)
    have strength under 0.4; in grid rock, 98 of 5,514 (1.8 %).
  - The drum detector finds 94 % of all live onsets within 50 ms; on grid rock, 98 %.
  - The expert chart keeps 46 % of the soft ones and 60 % of those between 0.4 and 0.7.
  - Snare recall is 0.742 (ghost notes), against 0.972 on grid rock.
- **Proposal.** Whether expert drums should carry ghost notes is a charting choice (track
  C). If they should not, the metric should not count them; if they should, the selector
  drops them.

### 3.5 Fixed here: distorted-guitar false onsets (precision)

- **The loss.** Rock's guitar precision at 50 ms is 0.694, against 0.808 on Slakh test and
  0.873 on pop. Recall is 0.895.
  - The worst songs play overdriven and distortion guitar patches (GM 30 and 31). One song
    has 488 chart onsets against 135 truth onsets.
  - Of rock's 7,892 expert guitar onsets:
    - 16.9 % are 50 to 150 ms from any truth onset (retriggers inside sustained notes);
    - 9.7 % are second onsets at a truth onset already matched;
    - 4.1 % are more than 150 ms from any guitar truth.
- **What separates them.**
  - The stem's power rise at the onset does not: false onsets median 5.9 dB, true 9.7 dB,
    heavy overlap.
  - Basic Pitch's own onset confidence does. True onsets have quartiles 0.78 / 0.85 / 0.90 on
    rock; false ones 0.55 / 0.61 / 0.70.
- **The fix.** The `split_guitar_floor65` profile sets a guitar onset-confidence floor. It is
  `split_bass_offgrid` with heuristic_v1's `min_confidence` at 0.65 for the guitar charts
  only (split_v1's per-instrument `instrument_holds`). Every other part keeps 0.5.
- **Results.** Expert guitar, true stems: F1 against tight truth, and P and R at 50 ms. These
  are real selector runs; the selector refills density with other notes, so they beat the
  offline replay.

| set | stems | profile | notes | P50 | R50 | F1 5 | F1 10 | F1 20 | F1 50 | lane contour | lane reversals |
|---|---|---|---|---|---|---|---|---|---|---|---|
| rock | true | `split` | 7892 | 0.694 | 0.895 | 0.359 | 0.588 | 0.689 | 0.745 | 0.691 | 0.052 |
| rock | true | `split_guitar_floor55` | 7271 | 0.748 | 0.889 | 0.377 | 0.616 | 0.722 | 0.782 | 0.673 | 0.053 |
| rock | true | `split_guitar_floor60` | 6615 | 0.810 | 0.876 | 0.394 | 0.643 | 0.752 | 0.819 | 0.688 | 0.048 |
| rock | true | `split_guitar_floor65` | 5989 | 0.869 | 0.851 | 0.407 | 0.667 | 0.776 | 0.848 | 0.723 | 0.037 |
| rock | true | `split_guitar_floor70` | 5480 | 0.912 | 0.816 | 0.412 | 0.677 | 0.787 | 0.858 | 0.768 | 0.032 |
| pop | true | `split` | 3203 | 0.873 | 0.748 | 0.318 | 0.649 | 0.775 | 0.793 | 0.696 | 0.030 |
| pop | true | `split_guitar_floor55` | 3049 | 0.901 | 0.735 | 0.322 | 0.658 | 0.779 | 0.796 | 0.694 | 0.026 |
| pop | true | `split_guitar_floor60` | 2902 | 0.924 | 0.718 | 0.327 | 0.671 | 0.781 | 0.795 | 0.728 | 0.014 |
| pop | true | `split_guitar_floor65` | 2777 | 0.942 | 0.700 | 0.330 | 0.678 | 0.777 | 0.791 | 0.700 | 0.016 |
| pop | true | `split_guitar_floor70` | 2590 | 0.958 | 0.664 | 0.333 | 0.682 | 0.773 | 0.786 | 0.708 | 0.009 |
| Slakh test | true | `split` | 6697 | 0.808 | 0.736 | 0.430 | 0.633 | 0.687 | 0.712 | 0.730 | 0.046 |
| Slakh test | true | `split_guitar_floor55` | 6178 | 0.858 | 0.721 | 0.460 | 0.676 | 0.734 | 0.761 | 0.762 | 0.030 |
| Slakh test | true | `split_guitar_floor60` | 5705 | 0.894 | 0.694 | 0.478 | 0.702 | 0.762 | 0.791 | 0.802 | 0.020 |
| Slakh test | true | `split_guitar_floor65` | 5274 | 0.921 | 0.661 | 0.491 | 0.723 | 0.783 | 0.812 | 0.806 | 0.018 |
| Slakh test | true | `split_guitar_floor70` | 4827 | 0.940 | 0.617 | 0.493 | 0.728 | 0.789 | 0.818 | 0.822 | 0.017 |
| rock_live | true | `split` | 5806 | 0.795 | 0.832 | 0.297 | 0.564 | 0.697 | 0.792 | 0.641 | 0.053 |
| rock_live | true | `split_guitar_floor65` | 4736 | 0.921 | 0.786 | 0.324 | 0.615 | 0.753 | 0.851 | 0.734 | 0.053 |
| electronic | true | `split` | 3294 | 0.886 | 0.816 | 0.418 | 0.565 | 0.690 | 0.844 | 0.906 | 0.015 |
| electronic | true | `split_guitar_floor65` | 2943 | 0.940 | 0.774 | 0.428 | 0.576 | 0.702 | 0.855 | 0.887 | 0.013 |
| rap | true | `split` | 2596 | 0.947 | 0.816 | 0.413 | 0.767 | 0.828 | 0.876 | 0.793 | 0.009 |
| rap | true | `split_guitar_floor65` | 2433 | 0.972 | 0.785 | 0.411 | 0.759 | 0.820 | 0.868 | 0.802 | 0.005 |

  - The floor trades recall for precision. Guitar charts of `split` and
    `split_bass_offgrid` are the same, so the `split` rows are the floor's baseline.
  - Rock and Slakh test gain at every tolerance, about +0.1 at 50 ms and +0.08 to +0.09 at
    10 ms.
  - Rock played live gains +0.06 at 50 ms and +0.05 at 10 ms.
  - Electronic gains +0.01.
  - Pop is flat at 20 and 50 ms (its guitars are clean) and gains 0.03 at 10 ms.
  - Rap loses 0.008 at 10 and 50 ms. Its guitars are few and clean.
  - Up to 0.70 the gain continues on rock and Slakh, while pop and recall fall. 0.65 is the
    proposal; SPLIT and the coordinator decide.
  - A floor that rises with the stem's saturation might keep pop's and rap's recall. It is
    untested.
- **On separated stems the trade is less clear.** The floor removes more true notes there:
  recall falls further than on true stems. Expert guitar with the 0.65 floor:

  | set | P50 | R50 | F1@50, all truth | F1@50, tight truth | F1@10, tight truth |
  |---|---|---|---|---|---|
  | Slakh test, separated | 0.772 → 0.885 | 0.639 → 0.550 | 0.700 → 0.678 | 0.670 → 0.739 | 0.538 → 0.606 |
  | RWC-P, separated (loose truth) | 0.522 → 0.632 | 0.628 → 0.462 | 0.570 → 0.534 | – | – |

  - Precision rises by about 0.11 and recall falls by 0.09 to 0.17.
  - F1 against tight truth rises.
  - F1 against all truth falls, because Slakh's loose stems and RWC-P's aligned MIDI lose
    recall.
  - Separated rock (section 3.7) was to decide whether the floor belongs in the default.
    - It gains there at every key, F1 at 50 ms against all truth included (+0.038 [+0.006,
      +0.068]; section 8.5).
    - By the rules, which rank on tight truth, it wins on separated Slakh test too (section 8).

### 3.6 Handed over: picked-bass attack timing (SPLIT)

- **The loss.** Rock's bass F1 within 5 ms on tight truth is 0.453, against 0.750 on Slakh
  test.
- **By bass patch** (matched pairs at 50 ms, error = chart minus truth):

  | SoundFont | patch (GM) | pairs | median | within 5 ms | within 10 ms |
  |---|---|---|---|---|---|
  | FluidR3 | fingered (34) | 396 | −2.2 ms | 0.55 | 0.71 |
  | FluidR3 | picked (35) | 217 | −7.3 ms | 0.33 | 0.45 |
  | FluidR3 | fretless (36) | 574 | −0.8 ms | 0.93 | 0.98 |
  | GeneralUser | fingered (34) | 588 | −1.8 ms | 0.85 | 0.93 |
  | GeneralUser | picked (35) | 491 | +7.8 ms | 0.23 | 0.63 |
  | GeneralUser | fretless (36) | 143 | −0.1 ms | 0.97 | 0.98 |

- **Why.** The picked patch's click comes before its tone. Two rules disagree on where its
  attack starts, by opposite amounts in the two SoundFonts:
  - bp_attack's rule: 10 dB over the quiet point before it, in context;
  - the truth's rule: 10 % of the peak of the note alone.

  Picked bass is rock's common sound.
- **Proposal.** SPLIT (bp_attack) and the coordinator decide which onset a picked note has:
  the click or the tone. Then one rule serves both the truth and the detector.

### 3.7 Separated stems

- **Band audio** (SPLIT's runs at de07f9c, the same chart code, expert F1 within 10 ms; true →
  separated):
  - Slakh test drums: 0.793 → 0.789.
  - Bass: 0.661 → 0.589.
  - Guitar: 0.530 → 0.451.
  - Piano: 0.819 → 0.709.
  - So the separator costs the pitched parts 0.07 to 0.11 on band audio and the drums almost
    nothing.
- **Whole-song chart:** separation does not move it (P5 0.951 → 0.949).
- **RWC-P's real recordings** are far lower at 5 and 10 ms (drums 0.18 / 0.28, bass 0.07 /
  0.14), but their truth there is DTW-aligned MIDI. Only 20 and 50 ms say anything: drums
  0.57 / 0.84, bass 0.28 / 0.59, guitar 0.31 / 0.57, vocals 0.34 / 0.59.

- **Separated rock** (`split` at main, 3eb118c, so section 8's code; expert, true →
  separated stems, each pooled over the songs it charts):

  | part | songs, true / separated | F1 5 ms | F1 10 ms | F1 20 ms | F1 50 ms |
  |---|---|---|---|---|---|
  | drums | 24 / 24 | 0.933 → 0.931 | 0.937 → 0.936 | 0.938 → 0.937 | 0.938 → 0.937 |
  | bass | 24 / 24 | 0.452 → 0.340 | 0.559 → 0.453 | 0.614 → 0.545 | 0.690 → 0.702 |
  | guitar | 25 / 24 | 0.338 → 0.263 | 0.555 → 0.487 | 0.677 → 0.598 | 0.782 → 0.725 |
  | piano | 7 / 13 | 0.505 → 0.340 | 0.865 → 0.585 | 0.931 → 0.642 | 0.932 → 0.670 |
  | whole-song chart, note precision | 25 / 25 | 0.962 → 0.962 | 0.986 → 0.986 | 0.992 → 0.992 | 0.993 → 0.993 |

  - On rock the separator costs nothing on the drums and the whole-song chart.
  - At 10 ms it costs the bass 0.11 and the guitar 0.07, as on the Slakh test split.
  - Bass at 50 ms is level: the separated bass stem's notes are found, but timed worse.
  - Piano is charted in 6 songs that have none, from the piano stem's bleed. Vocals are charted
    in 2 songs of 25, with no vocals in the renders. Presence precision falls from 1.000 to
    0.908.
  - Built by `scripts/split_bench.py parity` on the `split+rock+oracle_stems+main` and
    `split+rock+sep+main` files (`@shared/datasets/tier_b_rock`).
- **The fixes on separated rock** (section 8):
  - The bass's late window wins on p95 tight (−2.77 ms [−7.43, −0.66]) and adds +0.097 of F1
    tight at 10 ms.
  - The guitar floor adds +0.051 [+0.018, +0.084] there and gains at every key (section 8.5).

<!-- SEPARATED_POP -->

- **What the other separated sets would add.**
  - The separator runs at about 7 to 8 minutes per minute of audio here (SPLIT's runs: 420 and
    479 s per audio minute, peak 1.1 GB). So each 25 × 60 s set takes about 3.3 hours, one at
    a time under `heavy.lock`.
  - Rock and pop come first, as asked. rock_live, electronic and rap would add about 10 hours.
  - What they would show:
    - rock_live: separation on hand-played drums;
    - electronic and rap: the separator on synth bass and 808 kits, whose bass and kick
      overlap. Track E's 808 work measures the same overlap on Tier A.
  - Command: section 7's `split_bench.py run` line without `--oracle`, variant
    `split+<set>+sep`. Results go under `shared/results/B/split+<set>+sep/`.

## 4. What cannot be had, and what can instead

| wanted | why it cannot be had | measured or sourced | what can be had instead |
|---|---|---|---|
| Vocal parts in the genre sets with tight truth | No renderer sings. A synthetic singer is a generative model, which is not allowed near timing. A vocal-melody MIDI track rendered with a GM patch is not a voice. | GigaMIDI holds no audio. 29 of the 125 genre excerpts have a vocal-line track, rendered as `other`. | Vocal timing is track V's (vocal onset truth to 3 ms or its measured limit). RWC-P's vocals: 1,267 notes paired with AIST's hand-adjusted F0 voicing onsets. |
| Rap vocals with licensed, timed audio | No licensed, freely downloadable set with rapped vocals and per-syllable times was found locally or in the research for this track. RWC has no rap. | – | **Candidate, unchecked:** JamendoLyrics MultiLang (80 songs in 4 languages, word-level start and end times; annotations MIT on a Hugging Face mirror). Check its genre list for hip hop and each song's Jamendo licence first. Word starts from lyric alignment are loose (20 and 50 ms). |
| Tight truth (5 and 10 ms) on real recordings by aligning a MIDI | Section 5 measures the aligner on RWC-P against AIST's beats: within 10 ms 0.37, within 20 ms 0.74, within 50 ms 0.95. | On renders with a known warp, within 10 ms: drums 0.74, guitar 0.52, bass 0.39. Bass is bounded by the difference between two instruments' attacks. | `truth.aligned_midi`, counted at 20 and 50 ms only (splitmetrics' `LOOSE_SOURCES`). Tight truth on real band audio stays E-GMD's drums and Slakh's stems. |
| Tempo truth on live playing | Performance-timed MIDI has no tempo map that describes its notes. | rock_live: 25 of 25 are `live`, so tempo_truth is 0. | Note and chart metrics, which need no tempo. |
| Equal artist counts | GigaMIDI's whole pop and rap songs with drums and bass come from 11 and 10 artists. | `stats` above | Equal song counts (25) and at most 4 songs per artist. The intervals carry the rest. |

## 5. The aligner: the human's recordings

`m2m.align` aligns a song's MIDI to its recording. `m2m.tier_b_user_rock build` turns the
human's shortlist recordings into a Tier B set when they arrive in
`shared/datasets/user_songs/rock/`. The recordings stay there: the builder writes only under
`shared/datasets/tier_b_user_rock/`.

**Method:**

1. Render the whole MIDI with FluidR3 (R).
2. Coarse map, R to the recording (X):
   - DTW at a 46 ms hop on chroma, DLNCO pitch-onset chroma and five drum-band onset curves;
   - steps (1,1), (2,1) and (1,2), with a penalty on the slanted ones;
   - a 2 s quadratic smoothing of the path.
3. Local passes: in 1 s windows, the onset envelopes of R (carried by the map) and X are
   cross-correlated, within ±100 ms and then ±40 ms. The median of three windows' lags
   corrects the map.
4. Each MIDI note is placed at its R attack time carried by the map. Per-onset refinement on
   X exists (`--refine-drums`) but is off, for the reasons below.

**Precision on renders.**

- The test material: 8 whole songs from the shortlist, rendered (X) and warped:
  - 3 % slower;
  - ±0.4 s sinusoidal drift with a 25 s period;
  - per-gesture jitter of 8 ms.
- R and X are rendered with the two different SoundFonts (seeded per song), so the attacks
  differ as a real instrument's would.
- Share of notes within 5/10/20/50 ms of X's exact truth (`align_eval render`):

| part | notes | map, jitter 8 ms | map, no jitter | refined drums, jitter 8 | refined drums, no jitter |
|---|---|---|---|---|---|
| drums | 9,761 | 0.50 / 0.74 / **0.93** / 0.97 | 0.93 / 0.96 / **0.97** / 0.97 | 0.64 / 0.79 / 0.91 / 0.97 | 0.77 / 0.87 / 0.94 / 0.97 |
| bass | 3,996 | 0.21 / 0.39 / 0.67 / 0.96 | 0.22 / 0.39 / 0.75 / 0.97 | | |
| guitar | 18,047 | 0.28 / 0.52 / 0.82 / 0.93 | 0.44 / 0.69 / 0.91 / 0.93 | | |
| other | 2,796 | 0.35 / 0.64 / 0.90 / 0.98 | 0.61 / 0.90 / 0.98 / 0.98 | | |
| piano | 675 | 0.45 / 0.71 / 0.97 / 1.00 | 0.97 / 1.00 / 1.00 / 1.00 | | |
| all | 35,275 | 0.34 / 0.58 / 0.84 / 0.95 | 0.58 / 0.75 / 0.92 / 0.95 | | |

- **Refinement.** Refining drum onsets gains at 5 and 10 ms only under jitter. It loses at
  20 ms either way, and with no jitter it also loses at 5 and 10 ms (it moves right notes onto
  neighbouring hits). The truth is scored at 20 and 50 ms, so the builder takes the map's
  times.
- **Bass.** Bass is the weakest part at 10 ms because R's and X's bass attacks differ. On one
  song the SoundFonts' attacks are 31 ms apart. Carrying R's attack start beats carrying the
  note-on for every part except bass.

**Precision on real recordings (RWC-P, 10 songs).** RWC's MIDI files are not the performance.

- AIST's beat annotations against the MIDI's beats carried by the map:
  - 4,773 beats;
  - within 5/10/20/50 ms: 0.20 / 0.37 / 0.74 / 0.95;
  - p50 12.9 ms, bias −12.3 ms.
- Vocal notes against AIST's F0 voicing onsets (1,267 paired):
  - the aligner: 0.14 / 0.28 / 0.52 / 0.90;
  - Balke et al.'s published alignment of the same MIDI: 0.11 / 0.24 / 0.44 / 0.82.

**Per song** (beats within 20 ms; the check's value; its verdict):

| song | P016 | P030 | P037 | P041 | P043 | P062 | P074 | P075 | P084 | P096 |
|---|---|---|---|---|---|---|---|---|---|---|
| beats ≤20 ms | 0.95 | 0.95 | 0.81 | 0.45 | 0.99 | 0.95 | 0.32 | 0.43 | 0.64 | 0.76 |
| local_corr_share | 0.97 | 0.95 | 0.89 | 0.99 | 0.99 | 0.96 | 0.78 | 0.54 | 0.86 | 0.95 |
| verdict | ok | ok | ok | ok | ok | ok | **rejected** | **rejected** | ok | ok |

**The arrangement check** (`align.accept`).

- **Rule.** After the map, in what share of 1 s windows do R's and X's onset envelopes
  correlate (peak ≥ 0.3)?
- **Limit.** Accept from 0.85, with the length ratio within 0.8 to 1.25.
- **Calibration** (`align_eval mismatch` and `mismatch --rwc`):

| pair | n | local_corr_share | contrast (path / typical cost) | slope spread |
|---|---|---|---|---|
| render vs its warped render | 8 | 0.953 – 0.998 | 0.54 – 0.73 | 0.046 – 0.057 |
| RWC MIDI vs its recording | 10 | 0.543 – 0.988 (8 of 10 ≥ 0.86) | 0.64 – 0.90 | 0.000 – 0.003 |
| render vs another song's render | 8 | 0.227 – 0.776 | 0.79 – 1.01 | 0.006 – 0.076 |
| RWC MIDI vs another song's recording | 10 | 0.173 – 0.646 | 0.85 – 1.03 | 0.005 – 0.087 |
| render vs its warped render with 20 s cut out | 8 | 0.505 – 0.828 | 0.66 – 0.83 | 0.026 – 0.113 |

- The two RWC songs it rejects (P074, P075) are the two whose beats it aligned worst.
- Neither the path's cost nor the steadiness of the tempo ratio separates the cases on real
  recordings:
  - RWC P037 against itself costs 0.90 of a typical pairing.
  - Renders with drift wander as much as another song.

  Both are recorded in case.json, not used.
- A recording with a section the MIDI lacks (or the reverse) is refused whole. Accepting the
  matching sections alone is the next step if the human's recordings need it.

**A missing section.** With 20 s cut out of the middle of X (8 songs; `render --cut 20`):

- The map fails over most of the song: within 50 ms 0.18 of notes, p50 error 3.5 s.
- DTW cannot jump. On a repetitive song it spreads the missing 20 s as a slip of a bar or more
  over long stretches.
- The check refuses all 8.
- Only 20 s cuts were tested. A shorter difference (one repeated bar) may pass the check and
  misplace the bars around it. Within 20 and 50 ms that would show as a local run of misses,
  not as a shift of the whole song.

**When the recordings arrive.**

- Run `python -I -m m2m.tier_b_user_rock build`. It matches files by `pairs.json` or by title,
  and decodes each with stage 0.
- Each accepted song gets `truth.aligned_midi` events (loose) and a tempo map anchored on
  every MIDI beat. A refused song gets case.json with the reasons.
- The builder ran end to end on a stand-in (a warped render of Highway to Hell):
  `local_corr_share` 0.995, 2,781 events, and its truth validates.

## 6. Proposed contract diffs (`bench/BENCHMARK.md`; for the coordinator on main)

1. In the Tier B table, after `tier_b_rwc_p_split`:

```diff
+| `tier_b_rock`, `tier_b_rock_live`, `tier_b_pop`, `tier_b_electronic`, `tier_b_rap` | Genre parity: split and whole-song charts per genre | 25 excerpts of 60 s each from GigaMIDI's curated styles (CC BY-NC 4.0, gated; non-commercial), whole songs only, at most 4 per artist, none from Lakh's matched set (Slakh rendered those). Rendered by m2m.sf2 (sample-exact) with FluidR3 GM or GeneralUser GS; true parts as stems. Truth: each note's attack start rendered alone (`truth.render`); notes rising slower than 10 to 50 % of peak in 25 ms are `truth.render_soft`, scored at 20 and 50 ms only. Tempo truth only for grid-timed MIDI; `rock_live` (drums played in) has none. No vocals (docs/tracks/B.md). |
+| `tier_b_user_rock` | Rock on real recordings | The human's recordings of the rock shortlist (private: never committed or copied out of `shared/`), timed by their GigaMIDI files through m2m.align. Truth `truth.aligned_midi`: 20 and 50 ms only (aligner within 20 ms: 0.74 of RWC-P's beats). An alignment that fails the arrangement check gets no truth. |
```

2. In "Split charts", after the table:

```diff
+Genre parity. Report each genre set (`tier_b_rock`, `tier_b_rock_live`, `tier_b_pop`,
+`tier_b_electronic`, `tier_b_rap`) beside `tier_b_slakh_test_split` and `tier_b_rwc_p_split`,
+with the same profile, tier and oracle, at 5, 10, 20 and 50 ms, per part and for the
+whole-song chart, each with a 95 % percentile bootstrap interval over that set's own songs
+(`scripts/split_bench.py parity`). Sets are compared side by side, never pooled.
```

`spec/` needs no change. The new truth source names live in `m2m.splitmetrics.LOOSE_SOURCES`
(`truth.render_soft` and `truth.aligned_midi`, beside Slakh's and RWC's).

## 7. Reproduce

```bash
# Sets (CPU only, about 1 GB; GigaMIDI and the two SoundFonts in shared/)
python -I -m m2m.tier_b_gigamidi build rock
python -I -m m2m.tier_b_gigamidi build pop
python -I -m m2m.tier_b_gigamidi build rock --timing live --exclude-index shared/datasets/tier_b_rock/index.json
python -I -m m2m.tier_b_gigamidi build electronic
python -I -m m2m.tier_b_gigamidi build rap
python -I -m m2m.tier_b_gigamidi stats shared/datasets/tier_b_{rock,rock_live,pop,electronic,rap}

# Benches (one at a time, from a clean detached worktree; --oracle stems for true stems)
python -I scripts/split_bench.py run --profile split --dataset shared/datasets/tier_b_rock \
  --work <own work dir> --oracle stems --variant split+rock+oracle_stems --results-track B
#   ... the same for rock_live, pop, electronic, rap; without --oracle for separated stems
#   (variant split+<set>+sep). The profiles of section 3 (split_bass_offgrid,
#   split_guitar_floor55/60/65/70, split_bass_repeats) rerun selection only on a hard-linked
#   copy (cp -al) of the same work dir: variant <profile>+<set>+oracle_stems.

# Parity tables (section 2): every set that has a result for the profile
scripts/track_b/parity_tables.sh split
scripts/track_b/parity_tables.sh split_bass_offgrid

# Aligner (renders cached in shared/cache/track_b_align)
python -I -m m2m.align_eval render --cache shared/cache/track_b_align --out ...            # jitter 8 ms
python -I -m m2m.align_eval render --cache shared/cache/track_b_align --jitter-ms 0 --out ...
python -I -m m2m.align_eval render --cache shared/cache/track_b_align --cut 20 --out ...
python -I -m m2m.align_eval rwc --n 10 --cache shared/cache/track_b_align --out ...
python -I -m m2m.align_eval mismatch --cache shared/cache/track_b_align --out ...
python -I -m m2m.align_eval mismatch --rwc --cache shared/cache/track_b_align --out ...

# The human's recordings, when they arrive
python -I -m m2m.tier_b_user_rock build

# Round 2 (section 8), from detached worktrees at 3eb118c and d43fc74, one run at a time.
# Per set, `split` first on a hard-linked copy of the set's work dir (it re-derives the
# lattice at main), then each proposal on a hard-linked copy of that:
python -I scripts/split_bench.py run --profile P --dataset shared/datasets/D --work W \
  [--oracle stems] [--variants flac] --variant P+SET[+oracle_stems|+sep]+main --results-track B
#   P: split, split_bass_offgrid, split_guitar_floor65_only, split_guitar_floor65,
#      split_bass_late, split_bass_late_floor65
#   SET: tiera (tier_a), tiera_struct and tiera808 (--variants flac, no --oracle),
#        slakhtest, rock, rock_live, pop, electronic, rap (true), slakhtest, rock, pop (separated)
python -I scripts/track_b/rules.py gate --sha 3eb118c,d43fc74          # 8.2
python -I scripts/track_b/rules.py pivot --sha 3eb118c,d43fc74 --instrument bass \
  --proposals split_bass_offgrid,split_guitar_floor65,split_bass_late,split_bass_late_floor65
python -I scripts/track_b/rules.py pivot --sha 3eb118c,d43fc74 --instrument guitar \
  --proposals split_guitar_floor65_only,split_guitar_floor65,split_bass_late_floor65
python -I scripts/track_b/rules.py rank --sha 3eb118c,d43fc74          # every part, long form

# Round 3 (section 8.7), from a detached worktree at a2d76c2: split and split_late_floor_off on
# hard-linked copies of round 2's tiera, tiera_struct and tiera808 split work dirs (variants
# P+SET+r3), and split on rock's true-stem work dir for one song (--cases e50fd0a7ca0b,
# variant split+rock+oracle_stems+r3spot).
python -I scripts/split_bench.py gate shared/results/B/split+tiera+r3/*.split.json \
  --dataset shared/datasets/tier_a --tier easy,expert   # and tiera_struct, tiera808
python -I scripts/track_b/same_charts.py \
  shared/cache/split/charts/split_bass_late_floor65+rock+oracle_stems+main/e50fd0a7ca0b__flac.json.gz \
  shared/cache/split/charts/split+rock+oracle_stems+r3spot/e50fd0a7ca0b__flac.json.gz
#   and per Tier A item, split_late_floor_off+SET+r3 against split+SET+r3
```

The analyses in section 3 read the kept charts (`shared/cache/split/charts/<variant>/`), the
work dirs' candidates and the truth with `m2m.splitmetrics`. Their scripts are in
`scripts/track_b/`:

| script | what it measures | section |
|---|---|---|
| `bass_cand.py` | candidates against the chart | 3.2 |
| `bass_grid.py` | grid residuals | 3.2 |
| `rock_loss.py` | repeats and guitar unmatched | 3.2, 3.5 |
| `whole_measured.py` | the whole-song chart, grid against measured times | 3.3 |
| `drum_recall.py` | drum recall by strength and class | 3.4 |
| `guitar_fp.py`, `guitar_rise.py`, `guitar_conf.py` | the guitar's false onsets | 3.5 |
| `bass_err.py` | bass timing by patch | 3.6 |
| `rules.py` | rules 1 to 3 for the proposals (gate, pivot tables, rank) | 8.2 to 8.5 |
| `same_charts.py` | two runs' charts of one song, note by note | 8.7 |

Each runs with `python -I` from the checkout.

## 8. Round 2: the proposals under the decision rules (at main)

After the merge (f8d13f3) the coordinator asked for the two proposals of section 3 to be judged
by `bench/BENCHMARK.md`'s decision rules before either becomes `split`'s setting:

- rule 1, the per-instrument Tier A gate (bass; guitar);
- rules 2 and 3 on the expert tier: `part_timing_p95_ms_tight`, then `part_f1_tight_10ms`,
  each a paired bootstrap interval of the difference against `split` on identical items, on
  the songs both files chart (`--charted-by-all`);
- on the Slakh test split (the ranking set), true and separated, and on each genre set;
- separated rock for the guitar floor;
- each proposal alone, and both together.

**In short:**

- **Bass off the grid (`split_bass_offgrid`) is not eligible.**
  - It fails Tier A's bass gate: expert p99 14.29 ms on `tier_a` and 19.69 ms on
    `tier_a_struct`, against 12 ms.
  - On the ranking set it also loses on the first key, p95 tight: +5.84 ms [+0.16, +10.67]
    on true stems and +2.29 ms [+0.49, +3.69] separated.
  - So `split_guitar_floor65`, which carries it, is not eligible for bass either.
- **A bass rule that passes: `split_bass_late`** (new, section 8.4).
  - The bass is eligible late, up to its own measured lag plus the lattice's tau, when the
    song's bass as a whole sits behind the beat.
  - On Tier A its charts are `split`'s: the bass there sits on the beat. So it passes rule 1.
  - On the ranking set it wins separated, on F1 tight at 10 ms: +0.036 [+0.005, +0.080],
    with p95 tied at +0.27 ms [−0.56, +0.92].
  - With true stems it is tied: p95 +1.06 ms [−1.36, +4.61], F1 +0.035 [−0.004, +0.089].
  - It wins on every genre set, and never loses. On separated rock it wins on p95 tight itself
    (−2.77 ms [−7.43, −0.66]).
- **The guitar floor (`split_guitar_floor65_only`) wins guitar on the ranking set.**
  - F1 tight at 10 ms: +0.090 [+0.044, +0.149] with true stems and +0.068 [+0.017, +0.123]
    separated, with p95 tight tied.
  - It also wins on rock (true, separated and live) and pop, is tied on electronic and rap,
    and never loses.
  - Guitar has no Tier A truth, so rule 1 does not gate it; results say so. The floor leaves
    every gated chart unchanged.
- **Together.** The two proposals change different parts' charts. They meet only in the song
  span over which split_v1 sets every part's notes per second (section 8.3). So "both" gives
  the bass and guitar verdicts of each alone.
- **Proposal:** `split` takes the late window for the bass and the guitar floor, which together
  were `split_bass_late_floor65`. Section 8.6 gives what each rule says. The coordinator
  accepted it, and since round 3 (section 8.7) it is `split` itself.
- **Profile names below are round 2's** (3eb118c, d43fc74), when `split` had neither change:
  - `split_bass_late` was `split` with the late window;
  - `split_guitar_floor65_only` was `split` with the floor;
  - `split_bass_late_floor65` had both.

  Since round 3 the first two are `split` without the other change, and the third is gone.

### 8.1 Method

- **Code.**
  - The runs are at main plus profiles only: 3eb118c is f8d13f3 plus
    `split_guitar_floor65_only`.
  - The late window's runs are at d43fc74, which adds split_v1 0.8.3's `late_window`.
  - Without it, 0.8.3 gives 0.8.2's charts. On rock (true stems), `split` at d43fc74 gives
    the same charts as at 3eb118c on all 25 songs (variant `split+rock+oracle_stems+check083`).
- **`split` itself is rerun at main.** Main's split_v1 0.8.2 nests chord tones across tiers,
  and the lattice has track E's changes. So `split`'s numbers here differ slightly from
  section 2's, which were made before the merge.
- **Selection reruns only.**
  - Each set's work directory was hard-linked (`cp -al`) from the one sections 2 and 3 used.
    `split` ran on it first at main, which re-derived the lattice. Every proposal then ran on
    a hard-linked copy of that.
  - So all variants share the items, the stems, the events and the lattice. Only the charts
    differ.
  - Separated pop was separated at main for this round (section 3.7).
- **Variants:**

  | profile | bass | guitar |
  |---|---|---|
  | `split` | on the grid | floor 0.5 (the default) |
  | `split_bass_offgrid` | off the grid | 0.5 |
  | `split_guitar_floor65_only` | on the grid | 0.65 |
  | `split_guitar_floor65` (both) | off the grid | 0.65 |
  | `split_bass_late` | the late window | 0.5 |
  | `split_bass_late_floor65` (both) | the late window | 0.65 |

- **Rule 1.**
  - `split_bench.py gate`: p99 of |error − bias| of each instrument's chart notes, matched at
    50 ms to tight truth, on non-soft items, against 12 ms. Tiers easy and expert.
  - Sets:
    - `tier_a`: 33 items;
    - `tier_a_struct`: 6 FLAC songs;
    - `tier_a_808`: 5 FLAC songs, tempo detected.
- **Rules 2 and 3.**
  - Expert tier.
  - Paired bootstrap over the songs both files chart: 1,000 draws, the same draws for both
    keys. The difference is proposal minus `split`.
  - A proposal wins or loses on the first key whose 95 % interval excludes zero. Otherwise it
    is tied, and rule 3 keeps the simpler variant, `split`.
- **Script:** `scripts/track_b/rules.py` (`gate`, `rank`, `pivot`).

### 8.2 Rule 1: the Tier A gate

| set | variant | drums p99 ms, easy / expert | bass p99 ms, easy / expert | passes |
|---|---|---|---|---|
| `tier_a` | `split` | 5.22 / 2.34 | 11.00 / 11.42 | yes |
| `tier_a` | off the grid | 5.22 / 2.34 | 16.55 **fail** / 14.29 **fail** | **no** (bass) |
| `tier_a` | guitar floor | 5.22 / 2.34 | 11.00 / 11.42 | yes |
| `tier_a` | both (off the grid, floor) | 5.22 / 2.34 | 16.55 **fail** / 14.29 **fail** | **no** (bass) |
| `tier_a` | late window | 5.22 / 2.34 | 11.00 / 11.42 | yes |
| `tier_a` | both (late window, floor) | 5.22 / 2.34 | 11.00 / 11.42 | yes |
| `tier_a_struct` | `split` | 4.47 / 2.65 | 8.22 / 8.05 | yes |
| `tier_a_struct` | off the grid | 4.47 / 2.65 | 20.23 **fail** / 19.69 **fail** | **no** (bass) |
| `tier_a_struct` | guitar floor | 4.47 / 2.65 | 8.22 / 8.05 | yes |
| `tier_a_struct` | both (off the grid, floor) | 4.47 / 2.65 | 20.23 **fail** / 19.69 **fail** | **no** (bass) |
| `tier_a_struct` | late window | 4.47 / 2.65 | 8.22 / 8.05 | yes |
| `tier_a_struct` | both (late window, floor) | 4.47 / 2.65 | 8.22 / 8.05 | yes |
| `tier_a_808` | `split` | 3.67 / 3.53 | 0.50 / 1.72 | yes |
| `tier_a_808` | off the grid | 3.67 / 3.53 | 0.50 / 1.72 | yes |
| `tier_a_808` | guitar floor | 3.67 / 3.53 | 0.50 / 1.72 | yes |
| `tier_a_808` | both (off the grid, floor) | 3.67 / 3.53 | 0.50 / 1.72 | yes |
| `tier_a_808` | late window | 3.67 / 3.53 | 0.50 / 1.72 | yes |
| `tier_a_808` | both (late window, floor) | 3.67 / 3.53 | 0.50 / 1.72 | yes |

Limit 12 ms (p99 of |error − bias| on tight truth, non-soft items). Guitar, piano and vocals
have no Tier A truth: not gated.

- **Off-grid bass fails on `tier_a` and `tier_a_struct`.** Tier A's bass sits exactly on its
  grid, so a bass event off the grid there is a timing error of the detector.
  - On `tier_a_struct`, 24 of the expert chart's 403 matched bass notes are off the grid.
    Their |error − bias| has median 16.7 ms, in both directions.
  - The on-grid notes have p99 8.1 ms.
- **On the 808 set off-grid bass passes.** It changes the bass charts of 3 of the 5 songs,
  but the gated values stay `split`'s, 0.50 and 1.72 ms.
- **The late window adds no event on Tier A.** Its charts are `split`'s on all 44 items,
  every part and tier.
  - The bass's lag there is −11.8 to +2.2 ms per song (median −3.8 ms): the detector's own
    small lead.
- **The guitar floor changes no gated chart.** Tier A has no guitar, so the guitar is not
  gated. Piano and vocals also have no Tier A truth.

### 8.3 Rules 2 and 3: the bass

Expert bass, against `split`:

| set | songs | `split`: p95 tight; F1 tight @10 | off the grid | late window | with the guitar floor |
|---|---|---|---|---|---|
| Slakh test, true (ranking) | 31 | 8.62 ms; 0.797 | +5.84 [+0.16, +10.67] ms; +0.028 [-0.033, +0.102]: **loses on p95t** | +1.06 [-1.36, +4.61] ms; +0.035 [-0.004, +0.089]: tied | the same |
| Slakh test, separated (ranking) | 31 | 10.88 ms; 0.715 | +2.29 [+0.49, +3.69] ms; +0.034 [-0.009, +0.086]: **loses on p95t** | +0.27 [-0.56, +0.92] ms; +0.036 [+0.005, +0.080]: **wins on F1t@10** | the same |
| rock, true | 24 | 24.71 ms; 0.559 | -0.17 [-6.01, +4.22] ms; +0.113 [+0.013, +0.229]: **wins on F1t@10** | -2.10 [-9.98, +0.41] ms; +0.135 [+0.044, +0.242]: **wins on F1t@10** | the same |
| rock, separated | 24 | 37.57 ms; 0.453 | -2.94 [-6.17, +0.89] ms; +0.083 [+0.012, +0.167]: **wins on F1t@10** | -2.77 [-7.43, -0.66] ms; +0.097 [+0.034, +0.175]: **wins on p95t** | the same |
| rock_live, true | 25 | 24.10 ms; 0.681 | -1.26 [-5.34, +2.72] ms; +0.064 [+0.020, +0.118]: **wins on F1t@10** | -0.84 [-2.91, +0.10] ms; +0.030 [+0.007, +0.058]: **wins on F1t@10** | the same |
| pop, true | 24 | 26.81 ms; 0.577 | +2.31 [-0.65, +20.70] ms; +0.093 [+0.018, +0.179]: **wins on F1t@10** | +2.07 [-1.58, +20.96] ms; +0.053 [+0.000, +0.121]: **wins on F1t@10** | the same |
| electronic, true | 24 | 24.53 ms; 0.729 | +0.10 [-2.55, +11.31] ms; +0.032 [-0.017, +0.091]: tied | -0.45 [-6.24, +0.22] ms; +0.034 [+0.002, +0.077]: **wins on F1t@10** | the same |
| rap, true | 24 | 35.24 ms; 0.663 | -10.63 [-15.63, +7.44] ms; +0.073 [+0.012, +0.162]: **wins on F1t@10** | -3.97 [-13.81, +3.15] ms; +0.053 [+0.014, +0.125]: **wins on F1t@10** | the same |

Each cell: the difference in p95 tight (ms), then in F1 tight at 10 ms, with their paired 95 %
intervals, then rules 2 and 3's verdict. "With the guitar floor": the proposal together with the
floor (`split_guitar_floor65`, `split_bass_late_floor65`), compared with `split` the same way.

- **Off the grid.**
  - On every genre set but electronic (tied) it wins on F1 tight at 10 ms, with p95 tied.
  - On the ranking set its p95 tight is worse beyond the interval, true and separated. These
    are the extra notes off the grid: on the Slakh test split, the off-grid notes' timing p95
    is 18.7 ms, against 8.2 ms for the on-grid notes (all truth, on section 3.2's kept charts).
- **The late window keeps part of the gain and none of the cost.**
  - It never loses. It wins on separated Slakh test and every genre set, and is tied on true
    Slakh test.
  - On pop the F1 interval's lower end is +0.0001, at the edge.
  - Its p95 tight on the ranking set stays within 1.1 ms of `split`'s, where off the grid adds
    2.3 to 5.8 ms.
- **What each gives** (expert bass; each file pooled over its own songs, so the p95 differs a
  little from the paired table):

  | set | profile | notes | P50 | R50 | F1t 5 | F1t 10 | F1t 20 | F1t 50 | p95 tight ms |
  |---|---|---|---|---|---|---|---|---|---|
  | Slakh test, true | `split` | 3396 | 0.910 | 0.745 | 0.746 | 0.797 | 0.825 | 0.834 | 8.62 |
  | Slakh test, true | `split_bass_offgrid` | 4492 | 0.903 | 0.960 | 0.778 | 0.827 | 0.890 | 0.905 | 14.31 |
  | Slakh test, true | `split_bass_late` | 3948 | 0.917 | 0.857 | 0.786 | 0.835 | 0.869 | 0.877 | 9.32 |
  | Slakh test, separated | `split` | 3508 | 0.866 | 0.732 | 0.531 | 0.715 | 0.796 | 0.807 | 10.88 |
  | Slakh test, separated | `split_bass_offgrid` | 4541 | 0.862 | 0.926 | 0.567 | 0.754 | 0.842 | 0.860 | 13.05 |
  | Slakh test, separated | `split_bass_late` | 3918 | 0.877 | 0.813 | 0.570 | 0.757 | 0.834 | 0.844 | 11.05 |
  | rock, true | `split` | 2647 | 0.901 | 0.559 | 0.452 | 0.559 | 0.614 | 0.690 | 24.71 |
  | rock, true | `split_bass_offgrid` | 4817 | 0.904 | 0.972 | 0.567 | 0.686 | 0.820 | 0.937 | 24.38 |
  | rock, true | `split_bass_late` | 4113 | 0.916 | 0.841 | 0.573 | 0.699 | 0.813 | 0.877 | 22.77 |
  | rock, separated | `split` | 2832 | 0.879 | 0.584 | 0.340 | 0.453 | 0.545 | 0.702 | 37.57 |
  | rock, separated | `split_bass_offgrid` | 4716 | 0.883 | 0.929 | 0.419 | 0.555 | 0.724 | 0.905 | 34.29 |
  | rock, separated | `split_bass_late` | 3882 | 0.893 | 0.774 | 0.415 | 0.560 | 0.694 | 0.829 | 34.62 |
  | rock_live, true | `split` | 2984 | 0.876 | 0.713 | 0.637 | 0.681 | 0.733 | 0.786 | 24.10 |
  | rock_live, true | `split_bass_offgrid` | 3753 | 0.867 | 0.887 | 0.696 | 0.746 | 0.821 | 0.877 | 22.85 |
  | rock_live, true | `split_bass_late` | 3163 | 0.880 | 0.759 | 0.665 | 0.711 | 0.764 | 0.816 | 23.26 |
  | pop, true | `split` | 2165 | 0.856 | 0.602 | 0.507 | 0.577 | 0.632 | 0.706 | 26.81 |
  | pop, true | `split_bass_offgrid` | 3158 | 0.855 | 0.864 | 0.599 | 0.667 | 0.754 | 0.859 | 28.99 |
  | pop, true | `split_bass_late` | 2569 | 0.870 | 0.726 | 0.561 | 0.630 | 0.702 | 0.791 | 28.88 |
  | electronic, true | `split` | 4327 | 0.915 | 0.731 | 0.665 | 0.729 | 0.756 | 0.813 | 24.53 |
  | electronic, true | `split_bass_offgrid` | 5423 | 0.904 | 0.898 | 0.685 | 0.763 | 0.821 | 0.901 | 24.63 |
  | electronic, true | `split_bass_late` | 4699 | 0.918 | 0.790 | 0.689 | 0.764 | 0.796 | 0.850 | 24.09 |
  | rap, true | `split` | 2078 | 0.871 | 0.655 | 0.634 | 0.663 | 0.692 | 0.747 | 35.24 |
  | rap, true | `split_bass_offgrid` | 2732 | 0.866 | 0.845 | 0.686 | 0.733 | 0.798 | 0.855 | 27.63 |
  | rap, true | `split_bass_late` | 2339 | 0.878 | 0.743 | 0.675 | 0.717 | 0.754 | 0.805 | 31.27 |

  - Off the grid recovers recall at 50 ms to 0.85 to 0.97. The late window recovers it to
    0.73 to 0.86.
  - At 10 ms the late window's F1 tight is at least the off-grid one's on Slakh test (true and
    separated), rock (true and separated) and electronic. It is lower on rock_live, pop and
    rap.
  - The late window's precision at 50 ms is the highest of the three on every set.
- **Together.** The bass columns with the guitar floor ("both") are the same as alone.
  - The guitar floor never changes a bass chart.
  - split_v1 sets each part's notes per second over the span of all eligible events. So a
    bass rule can move another part's chart where it widens that span.
  - That happened in one song of rock true stems, whose drums and guitar charts changed by
    less than 0.001 of F1.

### 8.4 The late window (`late_window`: split_v1 0.8.3 in round 2, 0.9.1 at main)

- **Rule.** Per song, the bass's lag is the median `residual_samples` of its events that pass
  the confidence floors. At least 16 events are needed, or no lag is measured.
  - When the lag is positive, a bass event late by up to the lag plus 12 ms (the lattice's
    tau) is eligible too.
  - Only late events are added, and only when the bass as a whole is late.
  - No time moves: a note is charted at its measured sample, as in `split`.
- **Why late only.**
  - The bass sits behind the beat for two reasons: a patch's attack (section 3.2) and a
    laid-back player. Both are late.
  - Early off-grid events are what fails Tier A.
- **Lags measured** (the `late_window` row of each song's `split.json`):

  | set | songs with a lag | lag > 0 | lag per song, median (range) ms | events added (of the candidates) |
  |---|---|---|---|---|
  | `tier_a`, `tier_a_struct` | 19 | 1 | −3.8 (−11.8 to +2.2) | 0 of 3,309 |
  | `tier_a_808` | 5 | 1 | −0.3 (−0.4 to +0.4) | 0 of 197 |
  | Slakh test, true | 32 | 25 | +3.3 (−9.2 to +15.8) | 1,168 of 8,346 (14.0 %) |
  | Slakh test, separated | 32 | 21 | +2.8 (−10.3 to +15.9) | 823 of 7,232 (11.4 %) |
  | rock, true | 25 | 23 | +7.7 (−4.3 to +24.0) | 2,670 of 8,093 (33.0 %) |
  | rock, separated | 25 | 23 | +4.9 (−5.1 to +22.9) | 1,505 of 6,735 (22.3 %) |
  | rock_live, true | 25 | 14 | +0.3 (−13.6 to +9.8) | 331 of 6,484 (5.1 %) |
  | pop, true | 25 | 21 | +3.5 (−2.7 to +17.7) | 714 of 5,551 (12.9 %) |
  | electronic, true | 25 | 13 | +0.2 (−9.0 to +17.3) | 562 of 8,801 (6.4 %) |
  | rap, true | 25 | 20 | +3.7 (−12.9 to +16.4) | 505 of 4,209 (12.0 %) |

  - The Tier A items without a bass part have no lag.
  - Rendered rock sits furthest behind, as section 3.2 found.
  - Live rock's bass has a median lag near zero. There the late window adds little, and the
    off-grid bass's gain there is mostly early or very late notes.
- **Tested:** `tests/test_split.py::test_late_window_adds_a_late_part_only`. A bass 20 ms
  late is charted within lag plus tau, and notes 45 ms late or 20 ms early stay out. A bass on
  the beat gets the charts it gets without the window, and other parts are untouched.

### 8.5 Rules 2 and 3: the guitar, and separated rock

Expert guitar, against `split`:

| set | songs | `split`: p95 tight; F1 tight @10 | guitar floor | with a bass rule (both) |
|---|---|---|---|---|
| Slakh test, true (ranking) | 32 | 19.42 ms; 0.633 | +0.42 [-1.99, +0.94] ms; +0.090 [+0.044, +0.149]: **wins on F1t@10** | the same |
| Slakh test, separated (ranking) | 30 | 21.47 ms; 0.538 | -1.32 [-4.95, +0.05] ms; +0.068 [+0.017, +0.123]: **wins on F1t@10** | the same |
| rock, true | 25 | 20.81 ms; 0.588 | +1.03 [-0.18, +7.73] ms; +0.078 [+0.040, +0.120]: **wins on F1t@10** | with off the grid, F1 +0.079 [+0.041, +0.120] (one song, through the span; section 8.3); with the late window, the same |
| rock, separated | 24 | 25.16 ms; 0.522 | +0.12 [-2.89, +5.95] ms; +0.051 [+0.018, +0.084]: **wins on F1t@10** | the same |
| rock_live, true | 25 | 22.57 ms; 0.564 | +0.02 [-1.24, +0.93] ms; +0.051 [+0.027, +0.080]: **wins on F1t@10** | the same |
| pop, true | 17 | 14.95 ms; 0.649 | -0.22 [-2.87, +0.84] ms; +0.029 [+0.005, +0.053]: **wins on F1t@10** | the same |
| electronic, true | 21 | 21.01 ms; 0.565 | -1.02 [-13.46, +1.14] ms; +0.011 [-0.007, +0.035]: tied | the same |
| rap, true | 15 | 23.54 ms; 0.767 | -0.09 [-1.60, +0.49] ms; -0.008 [-0.030, +0.017]: tied | the same |

Each cell: the difference in p95 tight (ms), then in F1 tight at 10 ms, with their paired 95 %
intervals, then rules 2 and 3's verdict. "With a bass rule": the floor together with a bass rule
(`split_guitar_floor65`, `split_bass_late_floor65`), compared with `split` the same way.

- **Separated rock** (the coordinator's item 3), expert guitar, 24 songs, paired:

  | key | `split` | floor 0.65 | difference [95 %] |
  |---|---|---|---|
  | precision at 50 ms | 0.703 | 0.869 | +0.166 [+0.108, +0.216] |
  | recall at 50 ms | 0.748 | 0.679 | −0.069 [−0.094, −0.048] |
  | F1 at 10 ms, all truth | 0.487 | 0.518 | +0.031 [+0.008, +0.054] |
  | F1 at 50 ms, all truth | 0.725 | 0.762 | +0.038 [+0.006, +0.068] |
  | F1 tight at 10 ms | 0.522 | 0.573 | +0.051 [+0.018, +0.084] |
  | F1 tight at 50 ms | 0.701 | 0.758 | +0.058 [+0.017, +0.100] |

  On separated rock the floor gains at every key, unlike separated Slakh against all truth
  (section 3.5). The rules rank on tight truth: there separated Slakh gains too.

### 8.6 What the rules say, per instrument

| part | variant | rule 1 (Tier A) | ranking set, true | ranking set, separated | genre sets | verdict |
|---|---|---|---|---|---|---|
| bass | off the grid (`split_bass_offgrid`; with the floor, `split_guitar_floor65`) | **fails** (14.29 and 19.69 ms) | loses on p95 | loses on p95 | wins 5, tied 1 | not eligible |
| bass | late window (`split_bass_late`; with the floor, `split_bass_late_floor65`) | passes (`split`'s charts) | tied | **wins** on F1t@10 | wins 6 of 6 | eligible; wins separated, tied true |
| guitar | floor 0.65 (`split_guitar_floor65_only`, and in both) | not gated (no truth) | **wins** on F1t@10 | **wins** on F1t@10 | wins 4, tied 2 | wins |
| drums, piano, vocals, lead | every variant | `split`'s values | the same charts | the same charts | the same charts (one rock song's drums under off the grid, through the span) | no change |

- **Bass.**
  - Off the grid is out by rule 1, whatever it gains on Tier B.
  - The late window is eligible. By rule 3 it wins the separated ranking set, which is what
    the pipeline charts from a song. With true stems it is tied, and rule 3 would keep
    `split` there.
  - Since the late window never loses anywhere, I propose it for `split`.
- **Guitar.** The floor wins on the ranking set, true and separated. It also wins on separated
  rock (section 8.5). Rule 1 cannot gate it, and that should be said wherever it ships.
- **Proposed `split` setting** (a profile change, not the contract): `split` with the late
  window for the bass and the guitar floor. The coordinator accepted it; round 3 (section 8.7)
  put it into `profiles/split.yaml`.
- **For `docs/DECISIONS.md`** (the coordinator's):
  - the late window and the floor, with sections 8.2 to 8.5's numbers;
  - and that `split_bass_offgrid` failed rule 1.


### 8.7 Round 3: in `split` (split_v1 0.9.1, a2d76c2)

The coordinator accepted round 2's proposal. Main (dcf64e9) had moved meanwhile: track C's
split_v1 0.9.0 (piece charts as charts, `from` links, `pulse_lead`) and track E's crash long
notes (m2m.ring 0.3.0) in `split`, whose `select` now holds the drums' cymbal lengths.

- **What changed** (a2d76c2, on dcf64e9):
  - split_v1 0.9.1 is C's 0.9.0 with the late window. Without `late_window` it gives 0.9.0's
    charts.
  - `profiles/split.yaml`'s `select` gains `late_window: [bass]` and
    `instrument_holds.guitar.min_confidence: 0.65`. Its drums entry is as it was, cymbal
    included. The header and history gain one line each for the bass and the guitar.
  - `split_late_floor_off` keeps the bass and guitar of before selectable (rule 4). It is `split`
    with neither change.
  - `split_bass_late_floor65` is gone: it is `split`. `split_bass_late` and
    `split_guitar_floor65_only` are now `split` without the floor and without the late window.
    `split_ring_off` keeps the late window and the floor.
  - C's hold candidates (`split_drums_absorb`, `split_absorb`, `split_floor90_drums_absorb`,
    `split_no_absorb`) repeat `split`'s top-level settings, so they take `late_window`.
  - Their `instrument_holds` stays their own: it replaces `split`'s whole. So they have no guitar
    floor, as they have no cymbal lengths.
  - The v3 candidates (round 1 of track C) take neither, as for E's cymbal lengths.
  - `scripts/check.sh` passes (exit status 0).
- **Rule 1 again** (`split` at a2d76c2, from a detached worktree, on hard-linked copies of round
  2's work dirs):

  | set | drums p99 ms, easy / expert | bass p99 ms, easy / expert | passes | charts equal `split_late_floor_off`'s |
  |---|---|---|---|---|
  | `tier_a` | 5.22 / 2.34 | 11.00 / 11.42 | yes | 33 of 33 items |
  | `tier_a_struct` | 4.47 / 2.65 | 8.22 / 8.05 | yes | 6 of 6 |
  | `tier_a_808` | 3.67 / 3.53 | 0.50 / 1.72 | yes | 5 of 5 |

  - These are round 2's values (section 8.2).
  - The late window adds no event on the 44 items: the bass's lag is −11.8 to +2.2 ms there.
  - Tier A has no guitar.
  - Compared: every note of every chart, by its event's sample and class, lane, type, hold end
    and merged events.
- **Spot check, rock** (song `e50fd0a7ca0b`, true stems, chosen for its 90 cymbal hits):
  - Compared `split` at a2d76c2 with round 2's `split_bass_late_floor65` (d43fc74): 16 charts,
    3,691 notes.
  - The only difference: 2 cymbal notes become holds in `drums.normal`, `drums.hard` and
    `drums.expert` (E's crash lengths), at the same samples and lanes.
  - The bass charts are round 2's: lag 2.8 ms, window to 14.8 ms, 26 late events eligible.
  - The guitar charts and the whole-song charts are round 2's too.
- **For `docs/DECISIONS.md`:**

  > **`split` takes track B's late window for the bass and guitar onset floor (2026-12-11;
  > split_v1 0.9.1).**
  >
  > The bass is charted late by up to the song's own bass lag plus the lattice's tau (12 ms).
  > The lag is the median residual of its eligible bass events, used when positive. Guitar
  > notes under a Basic Pitch onset confidence of 0.65 are left out.
  >
  > - **Rule 1.** Tier A's charts are unchanged: the bass there sits on the beat (lag −11.8 to
  >   +2.2 ms), so no event is added. Bass passes at expert p99 11.42 (`tier_a`), 8.05
  >   (`tier_a_struct`) and 1.72 ms (`tier_a_808`). Guitar has no Tier A truth and is not gated.
  > - **Rules 2 and 3** (expert tier, paired bootstrap against `split` on the Slakh test split):
  >   - The late window wins with separated stems on F1 tight at 10 ms: +0.036 [+0.005,
  >     +0.080], with p95 tight tied. It ties with true stems.
  >   - The floor wins on F1 tight at 10 ms with true stems (+0.090 [+0.044, +0.149]) and
  >     separated stems (+0.068 [+0.017, +0.123]), with p95 tight tied.
  >   - On the six genre sets the late window wins six and the floor wins four and ties two.
  >     Neither loses anywhere.
  > - **Rejected: `split_bass_offgrid`** (every bass event off the grid). It failed rule 1:
  >   expert bass p99 14.29 ms on `tier_a` and 19.69 ms on `tier_a_struct`. Tier A's off-grid
  >   bass events are detector errors. It also lost p95 tight on the ranking set: +5.84 ms with
  >   true stems, +2.29 ms separated.
  > - **Kept selectable:** `split_late_floor_off` keeps the bass and guitar of before (rule 4).
  >
  > Details: docs/tracks/B.md section 8.

## Appendix: five whole songs for track C (early deliverable, 2026-12-10)

Five whole songs from the human's rock shortlist, each with every part's exact note truth.
They are in `shared/datasets/tier_b_rock_whole/` (301 MB), laid out like Tier A.

| id | artist | title | length | SoundFont | truth events per part | tight / all | LMD-matched |
|---|---|---|---|---|---|---|---|
| `5638e191461f` | AC/DC | Highway to Hell | 187 s | GeneralUser GS | bass 219, drums 451, guitar 1,782, other 329 | 2,329 / 2,781 | yes |
| `4f26469a547f` | Aerosmith | Walk This Way | 199 s | FluidR3 GM | bass 1,648, drums 1,248, guitar 2,078 | 4,649 / 4,974 | no |
| `eaa5802b0cf6` | Creedence Clearwater Revival | Proud Mary | 200 s | GeneralUser GS | bass 795, drums 1,537, guitar 6,403, piano 1,080, other 821 | 10,516 / 10,636 | no |
| `d245dc86a385` | Creedence Clearwater Revival | Fortunate Son | 133 s | GeneralUser GS | bass 426, drums 1,164, guitar 1,086, other 1,038 | 3,714 / 3,714 | no |
| `d14a7883c655` | Pink Floyd | Another Brick in the Wall (Part 2) | 223 s | FluidR3 GM | bass 237, drums 1,459, guitar 1,863, other 185 | 3,671 / 3,744 | yes |

Each song holds:
- `mix.flac`;
- `stems/<part>.flac`, which sum to the mix within 16-bit rounding;
- `truth.chart.json`;
- `truth_detail.json`;
- `case.json`.

Reproduce:

```bash
python -m m2m.tier_b_gigamidi whole 5638e191461ff185edb629497ee9f875 \
  4f26469a547f8792b0659463312699f6 eaa5802b0cf689926f9fb2d4872bf13a \
  d245dc86a385b042ec2921ade9ef7321 d14a7883c6551a6f0db8c27beb73b9b1 \
  --genre rock --out shared/datasets/tier_b_rock_whole
```

Pitch bends are not rendered: guitar bends play at the written note.
