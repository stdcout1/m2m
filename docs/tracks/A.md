# Track A: version 1 acceptance, re-checked against today's default

Status, 2026-12-16. Brief: `tracks/A-acceptance.md`.

- **Commit:** the final numbers are at `a7f548d`. That is main with track O's beat level merged:
  `tempo.beat_this` 0.5.0 doubles a song read under 95 BPM when the half-beats and the hats
  agree.
  - Every run and bench was made on a clean tree, rebased once at a safe point.
  - Rows marked **before** are the same benches at `12be35a` (`beat_this` 0.4.0). They are kept
    where they differ.
- **Work dirs:** hard-linked copies (`cp -al`) of finished tracks' work dirs, in
  `shared/cache/track_a/`. The default runs in `w_*`, the baselines in `c_*`. Every bench used
  `--reuse-work`.
- **Results:** `shared/results/A/<profile>+<set>/<UTC>_<sha>.json`, each with a `.split.json`
  beside it (`scripts/split_bench.py run`). The files say track `P`, because the result schema
  has no track A.
- **Load:** the machine was shared with tracks O and F (load average 7 to 24 on 16 threads),
  so cost figures are high. Cost decides nothing here.

## The nine items

| # | Item | Verdict | Evidence |
|---|---|---|---|
| 1 | `m2m run` on an arbitrary MP3, no other input: 3 files, `--strict` | **pass** | user song 1 (now 150 BPM) and SALAMI 1358 |
| 2 | Every Tier A gate, default | **pass** (before: `tier_a_808` failed on tempo) | all four sets; per-instrument gate at every tier |
| 3 | Tier B at 5/10/20/50 ms: default, `no_separation`, `dsp_only`, `permissive_only` | **pass, gaps stated** | 11 event sets and Harmonix, 4 profiles each, all at `a7f548d`; 3 sets on true stems for the default |
| 4 | T, S, E: two or more variants, result files, recommendations | **pass** | all 93 cited result files exist |
| 5 | DECISIONS: separation, winners, end to end | **conclusions hold; numbers and winners table stale** | proposal P1 |
| 6 | `m2m audition`, any tier; a package map | **pass** | every isolated click on its note's sample |
| 7 | Second run byte-identical but for a timestamp | **pass** | user song 1 and SALAMI, at both commits |
| 8 | Licences in provenance; `permissive_only`; `backends --check` | **pass, gap stated** | below; proposals P4, P5 |
| 9 | `scripts/check.sh` on main | **pass** | rc 0 at `a7f548d`: 854 passed, 2 skipped (by design) |

No non-determinism or other bug in my lane turned up, so this branch changes no code.

## Proposals for the coordinator

- **P1. DECISIONS** (item 5): add an "Acceptance re-check (2026-12-16, `a7f548d`)" paragraph
  under "Phase 2 results". Its text and tables are in section 5.
- **P2. BENCHMARK.md, the `dsp_only` row** says "HPSS, spectral-flux onsets, comb-filter
  tempo", but the profile has no HPSS. It never got it: its own comment says track S would
  add it. Either:
  - change the row to "No neural models: spectral-flux onsets on the mixture, comb-filter
    tempo. The floor." This is smaller, and keeps Phase 0's results comparable; or
  - add `stems: {backend: hpss, params: {emit: [drums]}}` to the profile.
- **P3. `no_separation`'s selection** (optional) is still `heuristic_v1` with its own defaults:
  one lane, the targets before the osu! winner, no long notes. Its event metrics compare with
  the default's; its chart metrics (density, pacing, tiers) do not. To make them comparable,
  give it the default's whole-song selection.
- **P4. `bench.profile_license_class`** (latent; fixed, see "P4, fixed" at the end) covered stems, tempo, events, structure and
  select. It leaves out the lattice's backends (`lattice.refine`, `lattice.bass808` with Basic
  Pitch, `lattice.ring`) and ffmpeg.
  - No class is wrong today: all are permissive.
  - A non-commercial model in the lattice would go unnoticed.
  - Smallest fix: walk the profile's lattice backends too.
- **P5. handoff.md:405** says Mapperatorinator's "code licence unverified". The backend
  records MIT, from the repository's LICENSE at `d31a634`, read 2026-12-07
  (`src/m2m/backends/e2e_mapperatorinator.py`).

## 1. `m2m run` on an arbitrary MP3

`m2m run SONG --out DIR --work W`, default profile, no other input. Every run wrote
`audio.flac`, `chart.json` and `validation.json`, and `spec/validate_chart.py --strict` passed
with rc 0. Outputs are in `shared/cache/track_a/out_*`; the audio stays in `shared/`.

| Song | Work dir | Wall | Tempo | Charts |
|---|---|---|---|---|
| `user_songs/<user song 1>` (2:40) | separation cached (phase 3, 2026-12-08) | 112 s | **150 BPM**: "twice the tracker's 75 (beat level rule) … rerun with `--half-tempo`" (before: 75 BPM) | 4 whole-song tiers; drums, bass, vocals × 4; guitar and piano skipped (no usable energy) |
| `tier_b_salami/1358/source.mp3` (2:38, live) | empty (at `12be35a`); its stems reused at `a7f548d` | 68 min (the separation, under load); 127 s | 94.7 BPM, per-bar map (62 segments), confidence 0.24, beat-level warning | 4 whole-song tiers; drums, bass, guitar, vocals × 4 |

- SALAMI's map is anchored per bar, and O's rule only acts on a piecewise-constant fit. Its
  `tempo_map`, events and charts at `a7f548d` equal those at `12be35a` exactly.
- user song 1 at 150 BPM gets denser easy tiers, because the beat-level grid now has twice the
  positions: whole-song hard 734 → 893 notes, `drums.kick.easy` 111 → 208.

## 2. Tier A gates, default

`scripts/split_bench.py run` per set. The whole-song gates come from `m2m bench`. The
per-instrument gate (`split_bench.py gate`, easy to expert) is in
`shared/cache/track_a/gate_a7f548d.txt`.

| Set (items) | Whole-song gates | Clean p99 | Per instrument, every tier (expert drums / bass p99) | File (`default+…`) |
|---|---|---|---|---|
| `tier_a` (33) | pass | 2.17 ms | pass (2.34 / 11.42 ms) | `a/20261216T204912Z_a7f548d.json` |
| `tier_a_struct` flac (6) | pass | 2.54 ms | pass (2.65 / 8.05 ms) | `a_struct/20261216T205615Z_a7f548d.json` |
| `tier_a_808` flac (5) | **pass** (before: fail, BPM error 75 on `sine_150` and `limited_150`) | 3.78 ms | pass (3.53 / 1.72 ms) | `a_808/20261216T205845Z_a7f548d.json` |
| `tier_a_ring` flac (3) | pass | 1.57 ms | pass (1.61 / 8.39 ms) | `a_ring/20261216T210010Z_a7f548d.json` |

- **What changed:** only `tier_a_808`, and only its two 150 BPM songs. BPM error is now 0 and
  octave 1.0, and the grid p95 is 0.34 ms (it was 400 ms).
- **What did not:** `tier_a`, `tier_a_struct` and `tier_a_ring` are identical on every key at
  both commits (815, 839 and 677 keys). `tier_a` and `tier_a_struct` also equal track C's
  `split` results at `f19e736`.
- **Thin margin:** bass on `tier_a`, 11.42 ms at expert and 11.00 ms at easy, against 12.
- **Ungated:**
  - guitar, piano and vocals have no tight Tier A truth (rule 1);
  - `soft_attack` is reported only;
  - `vocal_proxy` has no cached separation and was only ever run on oracle stems.

## 3. Tier B: four profiles

### The baselines still run and, but for one row, match their names

| Profile | Tier A (33) | Clean p99 | Against BENCHMARK.md's row |
|---|---|---|---|
| `no_separation` | pass | 4.34 ms | Beat This! and ADTOF on the mixture: as named. Selection differs from the default's (P3). |
| `dsp_only` | fail: comb tempo (downbeat phase right on 4 of 11 cases, octave on 8, BPM error 14.8) | 1.68 ms | **No HPSS**, though the row says HPSS (P2). |
| `permissive_only` | fail: `dsp_comb` octave and phase (e.g. `click_174` at 87 BPM) | 28.74 ms | MIT code and ffmpeg only: as named. Drums only: no permissive separator for pitched stems. |

**Before and after.** 57 results exist at both commits, and they were compared key by key:
- `dsp_only` and `permissive_only` are identical on every one. Their tempo backends never
  take the level rule.
- The default and `no_separation` share the Beat This! map. They differ only on the four items
  whose level moved (below), and their event and per-instrument metrics are unchanged.

### How to read the tables

- **Whole-song F1 is low by construction.** `m2m bench` scores a whole-song chart's events
  against every true event, including the pitched parts' notes. No whole-song profile emits
  those: the default's pitched notes are split-only and serve the per-instrument charts.
- **`dsp_only` (a) emits only the generic `onset` class**, so it is matched class-agnostically
  (`metrics.py`): a pitched onset counts for it. Its F1 does not compare with the others'. It
  has no drum classes, so it gets no row in the drums table.
- **(b):** the default on true stems (`--oracle stems`). `electronic`, `rap` and
  `tier_b_egmd` drums have no cached separation; separating them would take about 5 to 7 h
  each at this load. The baselines need no stems.
- **`rwc_p_split`'s truth is DTW-aligned MIDI**, so its events are reported at 20 and 50 ms
  only. Vocals are reported at 10 ms on the F0-timed notes (d).
- **`slakh_split` is BabySlakh at 16 kHz.** Nothing is above 8 kHz, and ADTOF (the default,
  `no_separation`) finds about 3 % of the hi-hats.

### Whole-song events, as `m2m bench` scores them

F1 at 5 / 10 / 20 / 50 ms, then timing p95. Each cell is one result, `shared/results/A/<profile>+<set>/<UTC>_a7f548d.json`.

| Set (items) | `default` | `no_separation` | `dsp_only` (a) | `permissive_only` |
|---|---|---|---|---|
| `tier_b_egmd` drums (43) | 0.778 / 0.816 / 0.846 / 0.865 · 11.0 ms (b) | 0.687 / 0.783 / 0.845 / 0.865 · 13.9 ms | 0.731 / 0.741 / 0.756 / 0.764 · 3.1 ms | 0.550 / 0.643 / 0.690 / 0.704 · 13.4 ms |
| `egmd_mix` (32) | 0.422 / 0.451 / 0.479 / 0.492 · 13.5 ms | 0.363 / 0.435 / 0.480 / 0.492 · 15.1 ms | 0.489 / 0.526 / 0.573 / 0.612 · 25.9 ms | 0.242 / 0.297 / 0.327 / 0.337 · 16.7 ms |
| `slakh_test_split` (32) | 0.222 / 0.229 / 0.233 / 0.234 · 4.6 ms | 0.199 / 0.228 / 0.233 / 0.234 · 6.2 ms | 0.337 / 0.351 / 0.364 / 0.374 · 12.7 ms | 0.185 / 0.226 / 0.235 / 0.238 · 8.1 ms |
| `slakh_split` (16 kHz) (20) | 0.139 / 0.145 / 0.146 / 0.147 · 4.6 ms | 0.118 / 0.145 / 0.147 / 0.147 · 5.6 ms | 0.290 / 0.320 / 0.340 / 0.373 · 27.5 ms | 0.146 / 0.200 / 0.214 / 0.218 · 9.8 ms |
| `rwc_p_split` (30) | – / – / 0.165 / 0.259 · – | – / – / 0.161 / 0.260 · – | – / – / 0.443 / 0.624 · – | – / – / 0.137 / 0.225 · – |
| `rock` (25) | 0.283 / 0.293 / 0.294 / 0.295 · 3.5 ms | 0.276 / 0.293 / 0.295 / 0.295 · 4.2 ms | 0.237 / 0.244 / 0.255 / 0.266 · 15.4 ms | 0.190 / 0.215 / 0.221 / 0.223 · 7.7 ms |
| `rock_live` (25) | 0.294 / 0.310 / 0.314 / 0.316 · 6.0 ms | 0.271 / 0.306 / 0.315 / 0.316 · 7.8 ms | 0.262 / 0.270 / 0.280 / 0.289 · 12.9 ms | 0.191 / 0.223 / 0.235 / 0.237 · 11.2 ms |
| `pop` (25) | 0.327 / 0.336 / 0.337 / 0.338 · 3.6 ms | 0.305 / 0.330 / 0.337 / 0.338 · 6.4 ms | 0.287 / 0.294 / 0.304 / 0.317 · 15.8 ms | 0.211 / 0.243 / 0.255 / 0.262 · 11.5 ms |
| `electronic` (25) | 0.333 / 0.336 / 0.338 / 0.339 · 2.8 ms (b) | 0.321 / 0.338 / 0.339 / 0.339 · 3.8 ms | 0.300 / 0.303 / 0.307 / 0.311 · 3.4 ms | 0.251 / 0.269 / 0.271 / 0.274 · 4.2 ms |
| `rap` (25) | 0.331 / 0.333 / 0.335 / 0.337 · 2.0 ms (b) | 0.317 / 0.333 / 0.335 / 0.337 · 4.6 ms | 0.321 / 0.327 / 0.334 / 0.343 · 7.8 ms | 0.254 / 0.270 / 0.272 / 0.282 · 6.6 ms |
| `vocal_construct` (eval) (20) | 0.209 / 0.220 / 0.226 / 0.227 · 6.3 ms | 0.190 / 0.219 / 0.226 / 0.227 · 6.9 ms | 0.336 / 0.351 / 0.365 / 0.385 · 20.2 ms | 0.181 / 0.224 / 0.232 / 0.234 · 7.4 ms |

### Drums only, like for like

`scripts/phase2_compare.py`'s scoring (kick, snare, hi-hat, cymbal, tom; predictions of other classes left out) on the charts each bench kept (`shared/cache/split/charts/`), with paired 95 % intervals over songs (1000 draws). F1 at 5 / 10 / 20 / 50 ms · p95.

| Set (songs) | `no_separation` | default | default − `no_separation`: F1@5, F1@10, p95 (ms) | `permissive_only` |
|---|---|---|---|---|
| `tier_b_egmd` drums (43) | 0.687 / 0.783 / 0.845 / 0.865 · 14.2 | 0.778 / 0.816 / 0.846 / 0.865 · 11.1 (b) | +0.074 to +0.108; +0.021 to +0.045; -5.3 to -0.1 | 0.550 / 0.643 / 0.690 / 0.704 · 13.2 |
| `egmd_mix` (32) | 0.585 / 0.700 / 0.773 / 0.793 · 15.6 | 0.680 / 0.726 / 0.772 / 0.793 · 14.3 | +0.077 to +0.114; +0.013 to +0.041; -2.8 to +0.9 | 0.376 / 0.462 / 0.508 / 0.524 · 16.4 |
| `slakh_test_split` (32) | 0.518 / 0.594 / 0.608 / 0.609 · 7.8 | 0.579 / 0.596 / 0.607 / 0.609 · 5.0 | +0.042 to +0.086; -0.002 to +0.006; -3.7 to -1.5 | 0.438 / 0.535 / 0.557 / 0.564 · 10.1 |
| `slakh_split` (16 kHz) (20) | 0.341 / 0.418 / 0.424 / 0.424 · 7.8 | 0.403 / 0.418 / 0.422 / 0.424 · 5.0 | +0.032 to +0.098; -0.008 to +0.008; -4.7 to +1.4 | 0.367 / 0.503 / 0.539 / 0.548 · 12.1 |
| `rwc_p_split` (30) | – / – / 0.458 / 0.739 · – | – / – / 0.467 / 0.736 · – | F1@20 -0.004 to +0.027; F1@50 -0.009 to +0.000 | – / – / 0.335 / 0.557 · – |
| `rock` (25) | 0.814 / 0.863 / 0.870 / 0.871 · 5.4 | 0.835 / 0.865 / 0.869 / 0.871 · 4.3 | -0.017 to +0.057; -0.007 to +0.012; -2.6 to +1.1 | 0.519 / 0.589 / 0.604 / 0.609 · 8.4 |
| `rock_live` (25) | 0.711 / 0.803 / 0.826 / 0.829 · 8.0 | 0.770 / 0.813 / 0.825 / 0.829 · 5.9 | +0.027 to +0.096; +0.003 to +0.019; -3.7 to -1.1 | 0.452 / 0.534 / 0.562 / 0.567 · 10.7 |
| `pop` (25) | 0.753 / 0.816 / 0.832 / 0.835 · 6.7 | 0.806 / 0.829 / 0.832 / 0.835 · 4.4 | +0.024 to +0.088; +0.001 to +0.033; -5.8 to -1.2 | 0.492 / 0.567 / 0.594 / 0.609 · 12.4 |
| `electronic` (25) | 0.745 / 0.785 / 0.788 / 0.788 · 5.1 | 0.774 / 0.782 / 0.785 / 0.788 · 2.8 (b) | +0.014 to +0.048; -0.011 to +0.001; -3.1 to -1.6 | 0.554 / 0.593 / 0.599 / 0.606 · 6.0 |
| `rap` (25) | 0.693 / 0.728 / 0.733 / 0.737 · 5.4 | 0.723 / 0.729 / 0.732 / 0.737 · 2.3 (b) | +0.013 to +0.047; -0.003 to +0.003; -4.0 to -2.0 | 0.528 / 0.560 / 0.565 / 0.585 · 7.8 |
| `vocal_construct` (eval) (20) | 0.478 / 0.552 / 0.570 / 0.572 · 8.3 | 0.527 / 0.556 / 0.570 / 0.572 · 6.2 | +0.023 to +0.084; -0.001 to +0.008; -2.8 to -0.2 | 0.416 / 0.515 / 0.533 / 0.538 · 9.5 |

### The default's per-instrument charts, expert tier

`.split.json` beside each result (`scripts/split_bench.py`): F1 at 5 / 10 / 20 / 50 ms, then p95 on tightly timed truth (ms); songs in brackets.

| Set | drums | bass | guitar | piano | vocals |
|---|---|---|---|---|---|
| `tier_b_egmd` drums (b) | 0.574 / 0.605 / 0.644 / 0.650 (10.9) [43] | – | – | – | – |
| `egmd_mix` | 0.546 / 0.574 / 0.620 / 0.630 (13.3) [32] | 0.582 / 0.802 / 0.818 / 0.830 (6.2) [28] | – | – | – |
| `slakh_test_split` | 0.749 / 0.789 / 0.803 / 0.803 (5.4) [31] | 0.464 / 0.629 / 0.740 / 0.844 (11.1) [32] | 0.258 / 0.440 / 0.560 / 0.676 (21.5) [30] | 0.375 / 0.712 / 0.809 / 0.818 (11.1) [28] | – |
| `slakh_split` (16 kHz) | 0.632 / 0.703 / 0.733 / 0.734 (7.9) [19] | 0.378 / 0.583 / 0.703 / 0.782 (16.3) [19] | 0.298 / 0.479 / 0.571 / 0.710 (18.9) [16] | 0.446 / 0.778 / 0.853 / 0.865 (11.3) [19] | – |
| `rwc_p_split` | – / – / 0.568 / 0.841 (–) [28] | – / – / 0.291 / 0.623 (–) [28] | – / – / 0.279 / 0.534 (–) [27] | – / – / 0.473 / 0.771 (–) [20] | – / 0.351 (d) / 0.437 / 0.648 (25.6) [30] |
| `rock` | 0.931 / 0.936 / 0.937 / 0.937 (2.1) [24] | 0.415 / 0.560 / 0.693 / 0.828 (34.6) [25] | 0.279 / 0.516 / 0.626 / 0.772 (26.1) [24] | 0.340 / 0.585 / 0.643 / 0.673 (17.3) [13] | – |
| `rock_live` | 0.809 / 0.835 / 0.842 / 0.844 (4.6) [25] | 0.464 / 0.617 / 0.710 / 0.777 (29.3) [25] | 0.227 / 0.486 / 0.604 / 0.780 (23.9) [24] | 0.580 / 0.724 / 0.761 / 0.767 (10.4) [14] | – |
| `pop` | 0.876 / 0.896 / 0.897 / 0.898 (3.2) [25] | 0.407 / 0.509 / 0.672 / 0.760 (29.2) [24] | 0.249 / 0.486 / 0.595 / 0.689 (19.4) [16] | 0.424 / 0.718 / 0.786 / 0.791 (13.2) [15] | – |
| `electronic` (b) | 0.866 / 0.878 / 0.879 / 0.880 (2.3) [25] | 0.689 / 0.764 / 0.796 / 0.850 (24.1) [25] | 0.419 / 0.562 / 0.675 / 0.863 (20.2) [21] | 0.543 / 0.833 / 0.869 / 0.887 (8.6) [15] | – |
| `rap` (b) | 0.827 / 0.829 / 0.833 / 0.834 (1.9) [25] | 0.674 / 0.716 / 0.753 / 0.804 (31.3) [24] | 0.413 / 0.755 / 0.814 / 0.865 (23.9) [15] | 0.559 / 0.915 / 0.927 / 0.928 (7.2) [18] | – |
| `vocal_construct` (eval) | 0.732 / 0.768 / 0.788 / 0.789 (6.6) [19] | 0.423 / 0.592 / 0.709 / 0.831 (13.5) [20] | 0.292 / 0.490 / 0.592 / 0.758 (15.8) [19] | 0.328 / 0.664 / 0.802 / 0.823 (12.6) [17] | 0.347 / 0.437 / 0.522 / 0.628 (13.8) [20] |

### Harmonix: beats on real songs (no event truth)

| Profile (tempo backend) | Grid hit 5 / 10 / 20 / 50 ms | Grid error p95 | Octave right | Downbeat phase right | BPM error | File |
|---|---|---|---|---|---|---|
| `no_separation` (`beat_this`: the default's tempo) | 0.073 / 0.174 / 0.465 / 0.945 | 52.6 ms | 1.000 | 0.844 | 0.112 | `20261216T225008Z_a7f548d.json` |
| `dsp_only` (`comb`) | 0.077 / 0.228 / 0.443 / 0.683 | 289.3 ms | 0.750 | 0.312 | 15.059 | `20261216T230207Z_a7f548d.json` |
| `permissive_only` (`dsp_comb`) | 0.093 / 0.229 / 0.407 / 0.736 | 245.4 ms | 0.844 | 0.438 | 7.179 | `20261216T234550Z_a7f548d.json` |

### The beat level, before (`12be35a`) and after (`a7f548d`)

The only items that moved. Each moved the same way for the default and for `no_separation`:

| Set | Item | Read BPM / true BPM | Octave right | Downbeat phase right | |
|---|---|---|---|---|---|
| `tier_a_808` | `sine_150` | 0.5 → 1.0 | no → yes | yes | fixed |
| `tier_a_808` | `limited_150` | 0.5 → 1.0 | no → yes | yes | fixed |
| `rap` | `983e1f9d1432` | 0.5 → 1.0 | no → yes | no | fixed |
| `pop` | `32c47297950b` | 1.0 → 2.0 | yes → no | no | **broken** |

- No song moved in `egmd_mix`, `tier_b_egmd`, the Slakh sets, `rwc_p_split`, `rock`,
  `rock_live`, `electronic`, `vocal_construct` (mixes) or Harmonix.
- This matches docs/tracks/O.md: of the full mixes, 2 fixed and 1 broken, the broken one a pop
  song at 89 BPM. O's third mix fix is in `tier_b_babyslakh`, which was not benched here.
- The rule's known weakness, solo voice, is outside these sets: only the
  `vocal_construct` mixes are benched, not its voice-only items.

### What the numbers say

- **Separation still pays for drums at tight tolerances, on nearly every set.** The default against
  `no_separation`, paired intervals:
  - F1@5: leads on 9 of the 10 sets with tight truth; ties on `rock`.
  - F1@10: leads on 4 (`tier_b_egmd`, `egmd_mix`, `rock_live`, `pop`); ties on 6.
  - F1@20: ties on 8; trails by under 0.01 on 3 (`slakh_test_split`, `slakh_split`,
    `electronic`).
  - F1@50: ties, except on `tier_b_egmd`, where it trails by under 0.001.
  - Drum timing p95: lower on 7; ties on 3.
- **`permissive_only`'s drums are 0.1 to 0.3 below `no_separation`'s** at 10 ms on most sets.
  The exception is the 16 kHz `slakh_split`: its point estimates are higher at 10 to 50 ms
  (intervals include 0), because there ADTOF finds 3 % of the band-limited hi-hats and
  `permissive_only`'s onsets 70 %.
- **The default's parts, expert tier, F1@10 on separated stems:**
  - drums 0.70 to 0.94 (0.57 on `egmd_mix`, where the expert chart is scored against every
    drum hit);
  - bass 0.51 to 0.63 (0.80 on `egmd_mix`);
  - guitar 0.44 to 0.52;
  - piano 0.59 to 0.78;
  - vocals 0.44 on `vocal_construct` (tight p95 13.8 ms), and 0.35 on RWC-P's F0-timed notes.

  Genre parity with bootstrap intervals, per BENCHMARK.md: `shared/cache/track_a/parity_default_a7f548d.md`.
- **Tempo on real songs (Harmonix, 32):** Beat This!, the default's tempo backend, today:
  - octave right on all 32 songs, downbeat phase on 0.84;
  - 0.945 of the annotated beats within 50 ms, p95 52.6 ms (including Harmonix's annotation
    offset).

  The comb trackers:
  - `comb`: octave 0.75, phase 0.31, 0.683 of beats within 50 ms, p95 289 ms;
  - `dsp_comb`: octave 0.84, phase 0.44, 0.736 within 50 ms, p95 245 ms.

  The comb grids hit a few more beats at 5 and 10 ms. That key is blind to octave and phase
  errors (BENCHMARK.md), which they make often. Track T's tempo decision holds at today's code,
  and no Harmonix song changed level.

**Not benched:**
- `tier_b_babyslakh`: the same 20 songs as `slakh_split`, whole, with no cached separation.
- `tier_b_rock_whole`: 5 whole songs, no cached separation.
- `tier_b_egmd` mix: superseded by `tier_b_egmd_mix`.
- `tier_b_salami`: sections only; item 1 runs one of its songs.
- `tier_b_user_rock`: not in `shared/datasets/`.
- The default itself on Harmonix: 116 audio minutes of separation. Its tempo and grid equal
  `no_separation`'s, because Beat This! listens to the mixture (`tracker_source: mix`).
  The stems enter only its cache key.

## 4. Tracks T, S and E

Every result file the three reports cite exists (`shared/results` or `bench/results`):

| Report | Files cited | Variant directories | Recommendation section |
|---|---|---|---|
| `docs/tracks/T.md` | 35 | 10 (`beat_this` variants, `dsp_comb`, `dsp_only`) | "Recommendation" |
| `docs/tracks/S.md` | 10 | 21 (BS-RoFormer, HT-Demucs, HPSS × timing sources) | "Recommendation" |
| `docs/tracks/E.md` | 48 | 28 (ADTOF, Basic Pitch, DSP, refinement rules) | "Recommendation" |

Three more paths in E.md do not exist (`…/long_notes/P__tier_a_808__SHA.json` and two
others). They are command templates with `SHA` placeholders, not citations.

## 5. DECISIONS: the proposed re-check paragraph (P1)

"Phase 2 results (9cb1dac)" states the three facts for `modular_drums`, the default of
2026-12-08. Each conclusion holds for today's default. Most numbers and the winners table are
stale. Proposed text:

**(a) Separation precedes timing, for drums.** `tier_b_egmd_mix` flac, 32 songs, drum classes
only, paired 95 % intervals over songs (`scripts/phase2_compare.py`;
`shared/cache/track_a/compare_egmd_mix.json`). Recomputed from each commit's kept charts, the
numbers are the same at `12be35a` and `a7f548d`, the pitched notes below included.

| Drums, 32 songs | F1 5 / 10 / 20 / 50 ms | p95 |
|---|---|---|
| `no_separation` | 0.585 / 0.700 / 0.773 / 0.793 | 15.60 ms |
| default | **0.680 / 0.726** / 0.772 / 0.793 | 14.29 ms |
| default − `no_separation` | F1@5 **+0.077 to +0.114**; F1@10 **+0.013 to +0.041**; F1@20 −0.006 to +0.005; F1@50 −0.0004 to 0 | −2.84 to +0.86 ms |
| `permissive_only` | 0.376 / 0.462 / 0.508 / 0.524 | 16.44 ms |

The default leads at 5 and 10 ms and ties at 20 ms, 50 ms and p95, as `modular_drums` did,
with a larger lead (Phase 2: F1@5 +0.068 to +0.105). The same holds across Tier B (section
3): with tight drum truth, the default leads at 5 ms on 9 of 10 sets, and never trails by more
than 0.01.

One sentence is stale: "no pitched-note backend is yet eligible". Today:
- bass passes the per-instrument Tier A gate on all four sets;
- guitar, piano and vocals ship ungated, as rule 1 allows;
- the default's split-only pitched notes on the same 32 songs score 0.466 / 0.647 / 0.656 /
  0.663, p95 7.5 ms. Phase 2's `modular_full` scored 0.147 / 0.522 / 0.642 / 0.656, p95
  13.8 ms, and failed rule 1.

**(b) Winners per stage, the default column, today:**

| Stage | Default (`default` → `split`) | Where decided |
|---|---|---|
| 0 decode | ffmpeg 9.0.2 to canonical FLAC | Phase 0 |
| 1 stems | `bs_roformer_sw` 0.1.0 (weights unverified) | S; Phase 2 |
| 2 tempo | `beat_this` 0.5.0 (checkpoint unverified) with the beat-level rule; `--double-tempo` / `--half-tempo`; `level_off` keeps the tracker's level | T; O |
| 3 events | `adtof_mix` 0.1.0 (drums; ADTOF weights CC-BY-NC-SA-4.0); split-only `bp_attack` 0.1.0 (Basic Pitch on the bass, other, guitar and piano stems) and `vocal_bp_periodic` 0.3.0 | E; SPLIT; V |
| lattice | `stem_band` drum timing, band guard −20 dB, level gate 15 dB; 808 lengths (`lattice.bass808` 0.5.0); crash rings (`lattice.ring` 0.4.0) | S; E |
| 4 structure | `bars_selfsim` 0.4.1 | R |
| 5 select | `split_v1` 0.14.0. Whole song: `heuristic_v1` 1.5.0, osu! targets 1.875 / 3.75 / 6.25 / 7.5 notes per second, 4 keys `pattern`, the trimmed parts pool | C; H |

**(c) Modular against end to end: still better on every measure, at lower cost.** Same 12
items as Phase 2. The default's results are identical at both commits
(`default+a_songs/20261216T204934Z_a7f548d.json`, `default+a_struct/20261216T205615Z_a7f548d.json`).
`e2e_reference` was not rerun; its numbers are C's `39408cb` results.

| tier_a songs / tier_a_struct | `e2e_reference` | `modular_drums` (Phase 2) | default today |
|---|---|---|---|
| F1 at 10 ms | 0.612 / 0.495 | 0.746 / 0.705 | 0.747 / 0.705 |
| Precision at 10 ms | 0.583 / 0.505 | 0.989 / 0.979 | 0.990 / 0.979 |
| Timing p95 | 8.73 / 10.31 ms | 1.53 / 1.18 ms | 1.44 / 1.18 ms |
| Tier subset consistency | 0.370 / 0.274 | 1.000 / 1.000 | 1.000 / 1.000 |
| Repeat consistency | 0.715 / 0.464 | 0.994 / 0.945 | 0.996 / 0.948 |
| Pacing | 0.555 / 0.784 | 0.865 / 0.956 | 0.849 / 0.947 |
| Density error | 0.474 / 0.359 | 0.145 / 0.058 | 0.192 / 0.094 |
| Tier A gates | fail / fail | pass / pass | pass / pass |
| s per audio min | 481 / 752 | 374 / 362 | 396 / 385 |

- **Density error rose in easy, normal and hard only.** The osu! winner's targets there are
  1.25 times heuristic_v1's, and these short songs do not fill them: hard 0.110 → 0.237 on the
  songs, 0.007 → 0.080 on the struct set. Expert's target and error are unchanged
  (0.364 / 0.208). The total is still under half the reference's.
- **Pacing fell** by 0.009 to 0.016.

## 6. `m2m audition`

Rendered from user song 1's run at `a7f548d` and from its exported package (`m2m export`, format
1.1); every command returned rc 0. To check the clicks:
- each render was made again with `--mode split --no-holds`, where the right channel holds only
  the clicks;
- the first sample of every isolated click (a click starts at sin 0 = 0, so one sample before
  its first non-zero sample) was compared with the note's sample.

| Render | Notes | Distinct positions | Isolated | On the note's sample |
|---|---|---|---|---|
| chart, whole-song `hard` (4 keys) | 893 | 548 | 548 | 548 (1.000) |
| chart, `vocals.expert` (a part tier) | 558 | 537 | 520 | 520 (1.000) |
| package, `--map drums.kick.easy` | 208 | 208 | 208 | 208 (1.000) |

The bass part tier was also rendered with holds sounded (`bass.normal --mode split`), and the
package map in the default mix. All files are in `shared/cache/track_a/audition_n/`. The same
check at `12be35a` was also exact (472, 520 and 111 clicks).

## 7. Repeatability

Each song was run twice into separate `--work` and `--out` dirs, and the two were diffed:
`audio.flac`, `validation.json`, `chart.json`, and every stage's key and output hashes.

| Commit | Song | Runs | Result |
|---|---|---|---|
| `12be35a` | SALAMI 1358 | from an empty work dir; again with `--force` | only `provenance.created_utc` differs |
| `12be35a` | user song 1 | phase 3's cached stems; `--force` from an empty dir | only `provenance.created_utc` differs |
| `a7f548d` | user song 1, SALAMI | each from the two dirs above (separations made independently, tempo onward recomputed) | only `provenance.created_utc` differs |

- **Same at every stage:** the key and every output byte, including the six stem FLACs.
  user song 1's forced separation on 2026-12-16 reproduces phase 3's of 2026-12-08 byte for byte.
- **The only differing files are bookkeeping, and no chart reads them:**
  - `separation.json` and `stems.json` hold the separator's timing record (wall seconds, peak
    RSS);
  - `bp_attack/job.json` and `vocal_bp_periodic/job.json` hold the stems' absolute paths,
    which name the work dir.

## 8. Licences

- **`m2m backends --check`:** rc 0 at `a7f548d`, "40 timing backends calibrated for their
  current versions".
- **user song 1's `provenance.models`:** 13 entries, each with a licence.

  | Licence | Components |
  |---|---|
  | GPL-3.0-or-later | ffmpeg 9.0.2 |
  | CC-BY-NC-SA-4.0 weights, port code unverified | `events.adtof_mix` |
  | Apache-2.0 | `events.bp_attack`, `events.vocal_bp_periodic`; `events.bp_attack+lattice.bass808` is "Apache-2.0 AND MIT" |
  | MIT | `lattice.bass808`, `lattice.refine`, `lattice.ring`, `structure.bars_selfsim`, `select.heuristic_v1`, `select.split_v1` |
  | unverified | `stems.bs_roformer_sw`, `tempo.beat_this` 0.5.0 |

  The default's class is `unverified`.
- **`permissive_only`:**
  - Its results and its charts' provenance list only MIT components (`stems.hpss`,
    `tempo.dsp_comb`, `events.dsp_onsets`, `lattice.refine_nearest`, `bars_selfsim`,
    `heuristic_v1`) plus ffmpeg. Its class is `permissive`.
  - Nothing in it is tagged non-commercial or unverified.
- **The gap, as DECISIONS states it, still holds.** `permissive_only` fails Tier A (`dsp_comb`).
  It has no pitched notes and no split charts, because no permissive separator exists for
  pitched stems.
- See P4 (licence class) and P5 (handoff line).

## 9. `scripts/check.sh`

Run with `scripts/check.sh > log; rc=$?` on a clean tree. At `a7f548d` it ran beside the last
baseline bench (`permissive_only` on Harmonix), at load average about 1.

| Commit | rc | Contract, format, lint, calibration | Tests |
|---|---|---|---|
| `a7f548d` (main today) | 0 | unchanged against main; OK; clean (329 files formatted); 40 backends calibrated | 854 passed, 2 skipped, 2:00 |
| `12be35a` (before) | 0 | the same | 838 passed, 2 skipped, 9:39 (load average 24) |

The two skips are by design: a parametrised case marked "piece_melody only"
(`tests/test_keys.py:294`). No test is skipped for a missing environment.

## P4, fixed (after the merge, on `2b266c4`)

- **The change:** `bench.profile_backends` lists everything a run records in
  `provenance.models`, except merged duplicate events, whose licences are their parts'.
  `profile_license_class` takes a result's class and component list from it, for both
  `m2m bench` and `structeval`. It adds:
  - the lattice's refinement rule, plus `lattice.bass808` and `lattice.ring` where switched on;
  - the selector's inner backends (`split_v1` runs `heuristic_v1`), the same gap;
  - ffmpeg, whose (L)GPL licence counts as `permissive` (DECISIONS, "Licences"); any other
    licence counts as `unverified`.

  The change is in `bench.py` alone, which feeds no cache key. `lattice.py` and `stage0.py`
  do: editing them would invalidate every work dir.
- **Tests** (`tests/test_bench_license.py`; all six fail on the old code):
  - the component list equals a real run's provenance: the default and `permissive_only`,
    with every analysis stage from ground truth;
  - a non-commercial refinement rule, 808 backend or ring backend makes the class
    `non_commercial`, but only while that backend is switched on;
  - an unknown ffmpeg licence makes it `unverified`.
- **No class changes today.**
  - Every component the walk adds is permissive today: all four refinement rules,
    `lattice.bass808`, `lattice.ring`, `heuristic_v1`, and ffmpeg 9.0.2 (GPL-3.0-or-later).
  - The old and new functions agree on all 164 profiles, under each of the 16 combinations
    of oracle stages.
  - All 1248 results in `shared/results/` whose profile still loads keep their recorded class.
  - The other files there:
    - 46 name profiles that no longer exist;
    - 116 are track S's separator evaluations, which `sepeval.py` classes by itself;
    - 843 are not bench results.
