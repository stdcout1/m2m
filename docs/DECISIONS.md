# Decisions

Kept by the coordinator on `main`. Phase 2 adds the benchmark decisions, with the numbers and
the result files behind each one.

## Answers from the human (handoff, "Questions for the human")

| # | Question | Answer (2026-12-07) | Consequence |
|---|---|---|---|
| 1 | Will the game or its charts be distributed or sold? | No. The game and its charts are private, for the human's own play. | Non-commercial weights (ADTOF, madmom models, MERT, MuQ, Essentia models) may be used in the default `research` profile. They stay tagged with their licences in provenance. `permissive_only` is still built and benchmarked (acceptance item 3), but it no longer decides the default. Revisit before anything is ever shared. |
| 2 | Hardware? | CPU only: Intel i7-1260P (16 threads), 15 GB RAM, Intel iGPU, no CUDA. | Every backend must run on CPU. Memory is the constraint on parallel work; heavy inference is serialised (tracks/_COMMON.md, rule 10). |
| 3 | Own songs? | One so far: `shared/datasets/user_songs/<user song 1>`, no human chart. | Tier C starts with one song and no reference chart, so `ref_f1_25ms` stays null; judge by audition. Never commit or upload the audio. |
| 4 | Genres? | Not answered yet. The first song is cloud rap / electronic. | Treat pop-trained structure labels as a prior only (track R). |
| 5 | Tiers and densities? | Not answered yet. | Placeholder tiers from tracks/C-selection-and-e2e.md stay. |
| 6 | Slow attacks: should a note sit at the note's start or at its audible attack? (track T) | The audible attack. | Chart times follow what a player hears. On slow-attack sounds the Tier A truth (the note start) is not the target: `soft_attack` stays ungated, and its offsets (68 to 131 ms after note start on the bowed notes) are the intended behaviour, not an error. Onset refinement toward the attack is correct. A Tier A truth at the audible attack would need a perceptual attack definition; not built. |

## Tier C notes

### user song 1

48 kHz stereo MP3, 2:40, embedded cover art (ignored by stage 0). Heavily limited master:
-7.0 LUFS integrated, true peak +0.7 dBTP (clipped), loudness range 3.8 LU.

Phase 0 `default` profile (trivial backends): comb tempo 150.042 BPM, beat coherence 0.11,
620 of 1536 events off-grid, residual median 10.1 ms and p95 29.6 ms, every section labelled
"verse". Forcing exactly 150 BPM (`--bpm 150`) is worse: 820 off-grid. The tempo map does not
lock to this song; it is track T's first real-music case.

Beat level (human, 2026-12-07): **chart it at 150 BPM**. Track T's `tempo.beat_this` reads
75 BPM and `dsp_comb` 150, with the same beat 0 (0.356 s); the human chose 150. For this song
use `--bpm 150` (T's override keeps the detected beat 0 and votes metre and phase) until the
pipeline has a beat-level preference. Bars are then half as long as on the 75 BPM map that
track R's `user song 1` boundary check used.

Track C's charts of user song 1 (150 BPM, `bars_selfsim` 0.4.1: 9 sections, 0.3.0 gave 23):
easy and normal meet their densities; hard and expert are short of eligible notes (3.2 and 4.0
notes per second against 5 and 7.5) because only 59 % of the 150 BPM bar lines carry a usable
event (the kick lands on every other bar line), and the events were drums plus Basic Pitch
notes. Mapperatorinator chose 150 BPM by itself. Nobody has listened yet: click overlays and
plots are in `shared/cache/track_c/user_song_1_*_s041/`.

**Phase 3 (2026-12-08, the version 1 default at ef41e64): `docs/tier_c/user_song_1.md`.** The
default charts the song from the MP3 alone (75 BPM detected; 150 with `--bpm 150`), finds all
7 confirmed section boundaries within 0.1 s, and repeats byte for byte. Its kicks are the
failure: the drum-stem kick refinement (`stem_band`) moves this song's 808 kicks off the beat
(median 5.3 ms, p95 22.2 ms from the 150 BPM grid; 22 % within 2 ms) where ADTOF's own times
sit on it (0.69 ms, 86 %). Fixed below (version 2 task 1): the default at 1019e34 has
`no_separation`'s kicks and the drum stem's snares (all events p95 7.12 ms from the grid).
Hard and expert reach about 3.1 notes per second against 5 and 7.5 (drums only).

**The human's decision (2026-12-08): keep `modular_drums` as the default and fix its kick
timing.** Version 2 task 1, given to track S (brief: rebase, find the cause on user song 1, a fix a
profile can choose, measured against `modular_drums` on Tier A gates, Tier B drums with paired
intervals, user song 1's distance from the 150 BPM grid, and a synthetic 808 set if feasible). The
default switches after review.

**Done (700166c, default switched in 1019e34): the default is now `modular_drums_guard`.**
Cause (track S): BS-RoFormer puts user song 1's 808s in the bass stem; the drum stem's kick band
holds only bleed (median 72 dB under the mixture), so `stem_band` timed kicks on noise. Fix:
the band guard (`timing_band_floor_db: -20`, off by default): a drum hit keeps ADTOF's time
where the drum stem holds less than -20 dB of the mixture's power in the hit's band around it.
Real kits sit within a few dB (Tier B kicks' 1st percentile -7.2 dB), so it fires on at most
0.3 % of Tier A, structured-song and Tier B kicks, snares, hi-hats and cymbals. Measured
against `modular_drums` at one commit:

| Set | Effect of the guard |
|---|---|
| tier_a (33), tier_a_struct (6) | identical on every metric; gates pass |
| Tier B drums, 32 / 26 songs | F1 5/10/20/50 0.673/0.721/0.770/0.793 vs 0.671/0.718/0.768/0.793; p95 14.82 vs 15.58 ms (interval -1.53 to 0.00); kicks identical; toms better; snare p95 +0.08 ms (0 to +0.49) |
| tier_a_808 (track S's 808 set, 5 songs) | drums F1@5 0.959 vs 0.832, p95 2.96 vs 23.76 ms (`no_separation` 0.963, 2.94) |
| user song 1 at 150 BPM | kicks from the grid median 0.69 / p95 3.86 ms (was 5.29 / 22.24); all events p95 7.12 ms (was 17.37; `no_separation` 10.92); off-grid 17 (85; 42); repeat consistency 0.917 (0.769) |

An agreement guard (cap the move) was rejected: on Tier B the helpful moves are 3 to 12 ms,
the same size as the harmful ones on user song 1. The 808 set's tempo gate fails for every profile
(beat_this reads 75 BPM on the 150 BPM cases, as on user song 1: track T's beat-level question),
so it is not used for eligibility. `modular_drums` is kept unchanged under its name, so the
Phase 2 results keep their meaning.

## Tier A versions

| Version | Dataset name in results | Status |
|---|---|---|
| 0.1.0 | `tier_a` | Superseded 2026-12-07 05:58 UTC; kept in `shared/datasets/tier_a@0.1.0`. Pitched notes stepped up 1.4 dB at note-off, a false onset about 24 ms before the next note (found by track E). Pitched-note timing measured on it is contaminated; drum and click numbers are not. |
| 0.1.1 | `tier_a@0.1.1` | Current. Release falls from the held level. Truth events and the click cases are identical to 0.1.0, so calibrations stand. |

`items_sha256` covers only item ids, so the generator version is carried in the dataset name
and results on different versions never rank together.

## Phase 0 baseline (commit 135f62d, Tier A 0.1.1, minimum-error matching)

| Profile | Tier A gates | Result file | Notes |
|---|---|---|---|
| `dsp_only` | fail | `shared/results/P/dsp_only/20261207T083345Z_135f62d.json` | Comb tempo: downbeat phase right on 4 of 11 songs, bpm error 14.8. |
| `dsp_only` + oracle tempo | pass | `shared/results/E/dsp_only+oracle_tempo/20261207T084016Z_135f62d.json` | Event timing p95 1.17 ms, clean-case p99 1.68 ms, f1_10ms 0.766. |

The same oracle-tempo run on earlier code: Tier A 0.1.0 with the old matching gave p95 2.22 ms,
clean-case p99 5.28 ms, f1_10ms 0.769 (`.../20261207T043145Z_e45d123.json`); Tier A 0.1.1 with
the old matching gave 1.96 ms, 4.03 ms, 0.766 (`.../20261207T060501Z_6a949be.json`).

Measured biases: `events.flux` -16.0 ms, `lattice.refine` -4.19 ms (stable to 0.001 ms across
cases), `tempo.comb` -16.1 ms but unstable (-21.2 ms at 174 BPM, probably a half-tempo pick).

## Benchmark protocol changes

- **2026-12-07, 135f62d: event matching.** `metrics._match` takes the most pairs within the
  tolerance, then the least total |error|, solved exactly per cluster. It used
  `mir_eval.util.match_events`, which takes an arbitrary maximum matching, so timing
  statistics depended on event order (found by track E). Counts and every F1 are unchanged;
  timing tails were overstated (oracle-tempo baseline p99 25.4 to 7.3 ms). Timing numbers in
  result files from earlier commits are not comparable. Also new: per-stem keys
  (`timing_p95_ms.note@bass`) for classes whose truth spans several stems.
- **2026-12-07, fb889d6: timestamps.** Results before this commit say `created_utc`
  1980-01-01 (the Nix shell's SOURCE_DATE_EPOCH); their file names carry the real time.
- **2026-12-07, 7ecf4fc: oracle stems on MP3 items.** Tier A song_34's MP3s decode 10
  samples longer than its FLAC, start aligned; `stems.oracle` 0.1.1 pads or trims a true
  stem at the end (at most one MP3 frame). Before, `--oracle stems` stopped on those two
  items, so track T benched its drum-stem variant on flac only (found by track T).
- **2026-12-07, f80bdc3: tempo hit rates.** `grid_hit_{5,10,20,50}ms`, the share of true
  beats within each tolerance of the predicted grid (invariant 6 for tempo; asked for by
  track T). Results from earlier commits lack the keys; the per-item `grid_errs_ms` in
  their `.items.json` files give the same numbers.
- **2026-12-07, e49fdff: tempo hit rates matched by time.** `grid_err_t_ms_{median,p95}` and
  `grid_hit_t_{5,10,20,50}ms` measure each true beat to the nearest predicted beat, whatever
  its index; rule 2 ranks tempo on `grid_err_t_ms_p95` for real songs. Blind to octave and
  whole-beat phase errors (`octave_ok`, `downbeat_phase_ok` report those). The index-based
  keys are unchanged, so Tier A results stay comparable. Answers track T's contract question.
- **2026-12-07: `m2m bench --reuse-work`** (with `--keep-work`). The bench recomputed every
  stage of every item (`force`), so each separated profile separated every item again
  (BS-RoFormer about 13 s per audio second here). With the flag, stages whose cache keys
  match are served from the shared work directory; a key covers the backend's version,
  parameters, code files, bias and upstream keys. Cost stays the profile's own: each stage
  manifest now records its compute seconds, and a reused stage adds them back (stems
  manifests from before fall back to their recorded separation time). Results say so in
  `notes`. Also: an unreadable `stage.json` (a power cut) is now a cache miss, not an error.

## Phase 1 merges

| Track | Merged | What main gained | Status of its recommendation |
|---|---|---|---|
| E events | aa99678 | ADTOF, Basic Pitch and DSP onset backends; lattice `refine_rule` and `refine_classes` (defaults unchanged); Tier B from E-GMD (`tier_b_egmd@0.2.0`, per-recording offset correction). | Recommends `adtof_bp_selrefine` (drums ADTOF, notes Basic Pitch, refinement only for hi-hat, cymbal, onset, click, vocal). On the old matching it fails the Tier A gate on notes (clean-case p99 23.1 ms); ADTOF drums alone pass (4.07 ms). Not eligible under rule 1 until E's re-run on 135f62d says otherwise. No permissive drum transcriber exists yet. |
| T tempo | 9538236 | `tempo.beat_this` (Beat This! beats, piecewise fit, envelope refinement, simple-BPM snap, backbeat-cancelled accent vote for downbeats), DBN and no-refinement challengers, `dsp_comb` (no neural model), override with partial input (`--bpm` alone votes metre and phase), `m2m.tempo_check` for songs without truth, Tier B from BabySlakh (`tier_b_babyslakh@0.2.0`). | Recommends `tempo.beat_this` (profile `t_beat_this`): all 30 gated Tier A items within 1 ms of beat 0, BPM error at most 0.00011, phase and metre right, bias −3.95 ms stable to 0.07 ms across tempos. Passes the Tier A tempo gates. Checkpoint licence unverified (allowed, item 1). On `user song 1` it reads 75 BPM; `dsp_comb` and the comb read 150 with the same beat 0. `dsp_comb` is the permissive variant (octave errors on 2 of 11 cases). Not built: metre per segment (one metre per song), learned timing. |
| R structure | b2226bd | `bars_selfsim` 0.3.0 (now the default structure; the Phase 0 one is `bars_phase0`), SongFormer backend, `m2m structsynth`, `structbench`, `structreview`. | Default `bars_selfsim` 0.3.0: on synthetic songs with the true tempo map, 97 to 98% of boundaries on the exact bar line and 98 to 100% of repeated bar pairs. Depends on the tempo map's bars and metre. Labels are display-only. SongFormer kept selectable (non-commercial, 6.4 GB, about 25x slower). |

| S separation | 8a0429c | Separator backends `stems.bs_roformer_sw`, `stems.htdemucs_ft` (audio-separator, own env) and `stems.hpss` (with `emit`); band-aware energy flags (`m2m.stem_flags`); lattice `timing_source` (opt-in, default `None` keeps the current rule) with per-class biases (`calibration/timing_source.json`); `m2m sepeval`, `m2m egmd`; Tier B mixes from E-GMD (`tier_b_egmd_mix@0.1.1`). Stage 1 moved into `Pipeline.run_stems`; its key now includes the flags, so every profile's later stages re-run once. | Recommends `stems.bs_roformer_sw` and `timing_source: stem_band` for drums. With ADTOF's hits on Tier B's real drums, f1 at 5 ms 0.756-0.771 against 0.631 refined on the full mixture (the lattice's current rule): kicks 0.52-0.55 -> 0.77-0.85, snares 0.47 -> 0.69-0.72, p95 16.5-18.9 -> 12.0-12.2 ms; separated stems equal the true drum stem. On Tier A every source lands within 1 ms, so only real drums show it. Cost 6-7.5 min of wall time per audio minute on CPU. Bass timing unsolved (user song 1: two separators' bass stems agree on 35 % of onsets). The default profile is not switched yet: that is Phase 2's end-to-end run. |
| R structure, second merge | fcfdd08 (merge commit, so f7c4a7b and the other result commits stay on main) | `bars_selfsim` 0.4.1 (on bars under 1.75 s it counts in bar pairs when the segmentation shows back-to-back loops); Tier B from the Harmonix Set (32 songs outside SongFormDB-HX, human beats and downbeats) and SALAMI (16 songs); Tier C reference for user song 1 (`m2m structref`); `structbench --bpm`. | `bars_selfsim` 0.4.1 stays the default. user song 1 at 150 BPM: boundary F 0.93 with 9 sections (0.47 and 24 sections before 0.4.1), repeat aligned F 0.33 (1.00 on the 75 BPM map). Harmonix with true beats: boundary F 0.60 at the bar line, 0.66 within 3 s (floor 0.29 / 0.41), 1.5x the annotated sections: treat boundaries as places where density may change, not where it must. SongFormer on Tier B: 2 of 48 songs run; the rest waits for a quiet machine (6.4 GB peak). |

| T tempo, Harmonix follow-up | 0d7aa20 | `scripts/tempo_vs_annotated_beats.py` (beats matched by time); `bench.py`: an item without a `soft` flag counts as not soft (b5e80db; Harmonix has none). Results `shared/results/T/harmonix/tempo_vs_annotated_20261207T212422Z_975683e.json`. | Unchanged: `tempo.beat_this`. On 32 Harmonix songs it and the DBN pick the annotated beat level on 32 (4 songs at 143-154 BPM, 4 at 66-80), `dsp_comb` on 27, so Harmonix does not support a general "prefer the faster level" rule: user song 1 keeps `--bpm 150` as a per-song override. Beat This! was trained on Harmonix, so level and bar numbers are upper bounds; timing is not affected (refinement uses the onset envelope). Timing: the maps sit +20.4 ms after the annotated beats pooled (IQR +11.4 to +27.1 ms per song), and +6.3 ms after the song's own onsets (IQR 1.4 ms); the per-song spread is the annotators' (r = 0.98 with track R's onset measure). Beats within 5 / 10 / 20 / 50 ms: raw 0.08 / 0.18 / 0.47 / 0.97, one global offset removed 0.38 / 0.64 / 0.87 / 0.99, each song's offset removed 0.88 / 0.94 / 0.97 / 0.99. Bars right on 27 of 32 (DBN 28, `dsp_comb` 10); every miss is a metre the 3-or-4 vote cannot express (6/8, alternating 4+7, one 5-beat bar, a shifted section). Metre per segment (2 to 7 beats) is now the largest measured gap on real songs. |

| E events, second merge | 38e970b | Profiles `adtof_mix_selrefine`, `permissive_drums_selrefine`, `adtof_dsp_selrefine`; refinement rules `nearest`, `rise`, `centroid` benched on Tier B; report re-measured with the 135f62d matching (result commits mapped in docs/tracks/E.md). | **Events default: `adtof_mix_selrefine`** (ADTOF drums, refinement for hi-hat and cymbal only): Tier A gate p99 4.34 ms on all 33 items (4.17 ms with oracle stems). **Permissive: `permissive_drums_selrefine`** (gate p99 3.77 ms; needs a drum stem). `adtof_dsp_selrefine` is eligible (9.25 ms) but its notes are weak (F@50 0.41, about 6 ms late). Basic Pitch notes fail the gate in every configuration (note p99 15.9-23.5 ms), so `adtof_bp_selrefine` is not eligible and no pitched-note backend is yet. Ruling on rule 2: ranked literally on `timing_p95_ms`, `permissive_drums_selrefine` leads by 1.3 ms, but it detects fewer and easier events (no toms or cymbals, weak snares) and its F@10 interval lies wholly below the default's; p95 over different event sets is not a like-for-like lead, so it does not take the default. It is the events stage of `permissive_only`. Audible attack: E recommends the `rise` rule over `nearest` (Tier B cost at most 0.01 F and 0.4 ms); the profiles still use `nearest` until re-benched. `rise` cannot be combined with S's `timing_source`; Phase 2 benches ADTOF on the drum stem with `stem_band` against this default. |

| C selection and end-to-end | 844031c | Selector `heuristic_v1` 1.1.0 (rule-based, no weights) and `hybrid_teacher`; `e2e_reference` (Mapperatorinator v32 through `.osu` import, own env, bias -25.0 ms, flagged unstable: songs differ by 1.6 ms, measured on songs because it places almost no notes on click tracks); chart metrics with corruption checks (`m2m chartcheck`, `m2m chartplot`, per-tier `layer_purity`, `pacing_corr` in bench results). | **Selector: `heuristic_v1`.** On true events (Tier A structured songs) it meets the easy, normal and hard densities with each tier a strict subset of the next; repeated sections charted alike 0.998 (Phase 0 `density`: 0.903), one instrument per 4-bar phrase 1.0 (0.83), density following section loudness 0.97 (0.80). Each ablation lowers only the metric its rule targets. `hybrid_teacher` moves nothing by more than 0.02: not recommended. **End to end:** Mapperatorinator's notes are about as accurate as the modular pipeline's given the true tempo (0.979 against 0.976 within 10 ms), but its tiers are independent (27-37 % of a tier's notes in the next harder one), repeats are charted differently (0.46), its hardest tier reaches 2.8 notes per second against the 7.5 target, and it costs 10-20x real time on CPU (50-100x the modular pipeline). Kept as the reference, not a candidate. C's detected-event results used `adtof_bp_selrefine`, ruled ineligible by E afterwards: the selector's rules and the Mapperatorinator findings stand; precision on detected events and the whole-pipeline comparison are re-run in Phase 2. |

The human's answers to track R (2026-12-07):

- **`user song 1` by ear.** Section changes at 0:26, 0:38.8, 0:51.6, 0:58, 1:30, 2:08.4 and
  2:14.8: yes; 2:30.8: not really. 0:00-0:26 and 0:58-1:30 are the same part; so are
  0:38.8-0:51.6 and 2:14.8-2:30.8. The high point is both 1:30-2:08 and 0:00-0:26. Against
  this, `bars_selfsim` 0.3.0 on track T's 75 BPM map has 7 of 8 boundaries right and both
  repeats right; SongFormer shares 4 of its 10 boundaries with it. One song, but it agrees
  with R's recommendation.
- **Annotated real songs: get them** from the public sets (Harmonix Set, SALAMI). The audio
  is copyrighted: it stays in `shared/datasets/`, private, never committed or uploaded.
  Rule 7's 5 GB limit still applies per download.

## Phase 2 integration

Whole-pipeline profiles (bc74618), each from the merged tracks' recommendations:

| Profile | Stems | Tempo | Events | Lattice timing | Notes |
|---|---|---|---|---|---|
| `dsp_only` | none | comb | SuperFlux on the mixture | Phase 0 rule | Phase 0 baseline |
| `no_separation` | none | `beat_this` | ADTOF on the mixture | refine hi-hat, cymbal only (E) | |
| `modular_drums` | BS-RoFormer | `beat_this` | ADTOF on the mixture | every drum class on the drum stem, in its band (`stem_band`, S) | isolates what separation does to timing |
| `modular_full` | BS-RoFormer | `beat_this` | ADTOF + SuperFlux notes on the pitched stems | `stem_band` for drums; notes keep the detector's time | |
| `modular_full_e` | BS-RoFormer | `beat_this` | as `modular_full` | E's `adtof_dsp_selrefine` rules on separated stems | |
| `permissive_only` | HPSS percussive | `dsp_comb` | SuperFlux on the percussive stem | refine hi-hat, cymbal only | MIT code and ffmpeg (GPL-3.0) only |
| `e2e_reference` | | | Mapperatorinator | | the reference (C) |

All but `dsp_only` and `e2e_reference` use structure `bars_selfsim` and selector `heuristic_v1`.

| Merge | Commit | What | Decision |
|---|---|---|---|
| T tempo, Phase 2 fix | 54089cb | `tempofit`: the local period also counts intervals of 2 to 4 periods and ignores double detections; a slip check re-indexes a segment one beat off its neighbours' common tempo when that lowers the penalised misfit. `beat_this` 0.4.0, `dsp_comb` 0.3.0, all nine recalibrated (biases unchanged). | Found by the coordinator running `beat_this` on track R's structured songs: on `trap` (constant 145 BPM) the map inserted a 150.3 BPM segment (51.9 to 63.5 s, one beat inserted), so every later bar line was a beat late and the BPM gate failed (5.34). Cause: trap's hi-hat rolls read as double beats, and the local period read a 4-beat gap as 5. After the fix: `tier_a_struct` passes every gate (grid_hit 1.000 at every tolerance, was 0.875 / 0.902 / 0.902 / 0.903); `tier_a` maps identical on all 33 items; Harmonix 26 of 32 maps unchanged, one spurious 93.4 BPM tail removed (0142), level 32 of 32 and bars 27 of 32 as before. |
| R structure, SongFormer on Tier B | ca99c44 (report only) | SongFormer + bar snap (`songformer_snap`, profile `r_songformer`) and the hybrid on 32 Harmonix songs and 16 SALAMI recordings; peak memory per song (VmHWM, 37 songs). | **Default structure stays `bars_selfsim` 0.4.1 for version 1; SongFormer is the leading candidate for version 2.** On real songs SongFormer leads beyond the interval: Harmonix boundary F within 3 s 0.80 [0.76, 0.85] against 0.66 [0.61, 0.70], label accuracy 0.77 against 0.39, 1.13x the annotated sections against 1.50x; SALAMI 0.62 against 0.48 (second annotator 0.74). It loses on the synthetic structured songs (0.77 against 0.95) and on the human's own annotated song, `user song 1` (4 of 7 confirmed boundaries against 7 of 7; repeat-aligned F 0.20 against 1.00). Not the default yet because peak memory is about 2.69 GiB per audio minute minus 0.5 (13 GiB at 5:20, about 15.6 GiB at 6 minutes, on a 15.3 GiB machine), so `m2m run` on an arbitrary MP3 (acceptance 1) would fail on long songs; and the one Tier C song points the other way. To switch: a length guard that falls back to `bars_selfsim` by duration (deterministic, not by free memory), and a few more of the human's songs annotated by ear. |
| S separation, version 2 task 1 | 700166c | Band guard in `m2m.timing_source` and the lattice (`timing_band_floor_db`); profile `modular_drums_guard`; `m2m synth808` and `tier_a_808@0.1.0` (five trap-style songs: clean, saturated, clicky, limited 808s, and a layered control); `scripts/s_band_guard.py`, `scripts/s_compare_classes.py`. | **Default: `modular_drums_guard`** (Phase 3, below). Open (track S): in the layered control, where the drum stem keeps a real kick under an 808, `stem_band` is worse than the detector (kicks within 5 ms 0.81 against 0.92) and the guard does not fire. |
| S separation, version 2 task 2 | 8e327b5 | Level gate in `m2m.timing_source` and the lattice (`timing_level_gate_db`, off by default); profile `modular_drums_guard_gate`; `scripts/s_level_gate.py`. | **Default: `modular_drums_guard_gate`** (fd3e4f9; "Version 2: the layered kick", below). |
| E events, version 2 long notes | a41b28e | `m2m.sustain` (lattice key `sustain`, opt-in): a kick that starts a sound in the bass stem carries its measured length; `events_sustain` backends (Basic Pitch, envelope, pYIN voice); five `long_*` profiles; `scripts/track_e/long_notes.py`. | **Winner `long_kick808`** (in the default since cbbd498). |
| C selection, version 2 long notes | e0d6f19 | heuristic_v1 1.2.0 hold planner (`hold_mode` legacy/fit/replace/anchor, per-tier minimums, `hold_drum_classes`, `sustain_only`); hold metrics with corruption checks, matched within stem families; holds in `m2m audition`; `c_holds_*`, `holds_kick808_*` profiles. | **`replace`, easy minimum 1.5 beats** (the human's choice; default since cbbd498). |

### Phase 2 results (9cb1dac, every profile at one commit)

Result files are in `bench/results/P/` (and `C/e2e_reference*/` for the reference);
`docs/LEADERBOARD.md` ranks them. Separations were computed once and reused across profiles
(`--reuse-work`); costs are each profile's own. Like-for-like event subsets and paired
intervals come from `scripts/phase2_compare.py` (outputs in `shared/cache/phase2/compare/`).

**Winners per stage (version 1).** Every backend in the last column stays selectable
(rule 4); `m2m backends` lists licences and measured biases.

| Stage | Default (`modular_drums`) | Permissive (`permissive_only`) | Also selectable | Evidence |
|---|---|---|---|---|
| 0 decode | ffmpeg to canonical FLAC | the same | | Phase 0 |
| 1 stems | `bs_roformer_sw` (weights unverified) | `hpss`, percussive stem only | `htdemucs_ft`, `none` | S; Phase 2 below |
| 2 tempo | `beat_this` 0.4.0 (checkpoint unverified) | `dsp_comb` (fails Tier A: octave and phase) | `beat_this_dbn` and other variants, `comb`, `--bpm` / `--tempo-map` override | T; T's Phase 2 fix |
| 3 events | `adtof_mix`, ADTOF drums on the mixture (weights CC-BY-NC-SA-4.0) | `dsp_onsets` on the percussive stem | `adtof_drumstem`, `flux`; `basic_pitch_stems` (fails the gate) | E; Phase 2 below |
| lattice timing | `stem_band`: each drum class on the drum stem, in its band | `nearest` on hi-hat and cymbal | `rise`, `centroid`, `nearest` | S, E; Phase 2 below |
| 4 structure | `bars_selfsim` 0.4.1 | the same | `songformer_snap` (non-commercial; leads on real songs, needs a length guard) | R |
| 5 select | `heuristic_v1` 1.1.0 | the same | `density`, `hybrid_teacher` | C |
| end to end | | | `e2e_reference` (Mapperatorinator), the reference only | C; Phase 2 below |

**Rule 1, Tier A gates.** Only two profiles pass on all three item lists.

| Profile | tier_a (33) | tier_a songs (6) | tier_a_struct (6) | Clean p99 (33) | Why it fails |
|---|---|---|---|---|---|
| `no_separation` | pass | pass | pass | 4.34 ms | |
| `modular_drums` | pass | pass | pass | 2.28 ms | |
| `modular_full` | fail | fail | fail | 15.69 ms | SuperFlux notes on separated pitched stems (p99 24.0 ms on the structured songs) |
| `modular_full_e` | fail | fail | fail | 20.33 ms | the same notes, refined on their own stem |
| `permissive_only` | fail | fail | fail | 28.74 ms | `dsp_comb` octave and phase (click_174, song_34, edm, trap) and HPSS-stem timing |
| `dsp_only` | fail | fail | fail | 1.68 ms | comb tempo phase and octave (Phase 0) |

**Rule 2, Tier B** (`tier_b_egmd_mix` flac: E-GMD drummers under BabySlakh accompaniment, 32
songs; 26 without S's "ambiguous drum attacks" flag). Drum classes only, so profiles that add
notes are compared on the same events. Differences are against `no_separation` with the paired
95% interval over songs.

| Drums, 32 songs | F1 5 / 10 / 20 / 50 ms | p95 | F1@5 diff | F1@10 diff | p95 diff |
|---|---|---|---|---|---|
| `no_separation` | 0.585 / 0.700 / 0.773 / 0.793 | 15.60 ms | | | |
| `modular_drums` | 0.671 / 0.718 / 0.768 / 0.793 | 15.58 ms | +0.068 to +0.105 | +0.004 to +0.034 | -1.81 to +2.05 ms |
| `modular_full_e` | 0.581 / 0.698 / 0.772 / 0.793 | 15.79 ms | -0.006 to -0.001 | -0.005 to -0.001 | 0.00 to +0.57 ms |
| `permissive_only` | 0.376 / 0.462 / 0.508 / 0.524 | 16.44 ms | -0.279 to -0.145 | -0.310 to -0.172 | -1.09 to +4.97 ms |

On the 26 unflagged songs: `no_separation` 0.651 / 0.772 / 0.845 / 0.863, p95 14.30 ms;
`modular_drums` 0.751 / 0.799 / 0.844 / 0.863, p95 13.16 ms (F1@5 +0.083 to +0.117, F1@10
+0.012 to +0.044, p95 -2.93 to +0.18 ms). `modular_full` has the same drums as `modular_drums`;
its pitched notes reach 0.147 / 0.522 / 0.642 / 0.656 (p95 13.8 ms), but it fails rule 1. Tempo
is the same `beat_this` map in every eligible profile; Tier B tempo keys on E-GMD are not
meaningful (the truth is the MIDI's nominal tempo under a human drummer: `grid_err_t_ms_p95`
45 ms for every profile), so tempo on real songs rests on track T's Harmonix results.

**Default: `modular_drums`** (`profiles/default.yaml`). Ruling under rules 2 and 3: on the
primary key, `timing_p95_ms`, the interval includes 0 (a tie); on the next key, `f1_10ms`,
`modular_drums` leads and the interval excludes 0, on all 32 songs and on the 26 unflagged.
At 5 ms its lead is 7 to 12 points. Cost is the next key, so it does not decide: 355 to 450 s
of CPU per audio minute against 19 to 20 for `no_separation` (about 24x; 18 to 23 min for a
3-minute song here). `no_separation` stays the fast profile (`--profile no_separation`);
every other profile stays selectable.

**Does separation precede timing? Yes, for drums.** The same ADTOF hits timed on the
BS-RoFormer drum stem, each class in its own band (S's `stem_band`), beat the mixture at 5 and
10 ms on real drums, tie at 20 and 50 ms (same detector, same hits), and are 1.0 to 1.3 ms
better at p95 on the structured synthetic songs (interval -1.27 to -0.98 ms). E's rules applied
to separated stems (`modular_full_e`) gain nothing for drums, because they do not retime kicks
and snares. Separation also makes pitched notes possible, but no pitched-note backend is yet
eligible (E's finding, confirmed end to end): pitched notes are the largest gap for version 2.

**Modular pipeline against the end-to-end reference** (the 12 items C ran Mapperatorinator on;
`e2e_reference` results from 39408cb, track C's directory, so the leaderboard shows them in
separate tables):

| Same 12 items (tier_a songs / tier_a_struct) | `e2e_reference` | `no_separation` | `modular_drums` |
|---|---|---|---|
| F1 at 10 ms | 0.612 / 0.495 | 0.750 / 0.705 | 0.746 / 0.705 |
| Precision at 10 ms | 0.583 / 0.505 | 0.994 / 0.979 | 0.989 / 0.979 |
| Timing p95 | 8.73 / 10.31 ms | 2.81 / 2.28 ms | 1.53 / 1.18 ms |
| Tier subset consistency | 0.370 / 0.274 | 1.000 / 1.000 | 1.000 / 1.000 |
| Repeat consistency | 0.715 / 0.464 | 0.997 / 0.955 | 0.994 / 0.945 |
| Density follows sections (pacing) | 0.555 / 0.784 | 0.861 / 0.953 | 0.865 / 0.956 |
| Density error | 0.474 / 0.359 | 0.148 / 0.059 | 0.145 / 0.058 |
| Tier A gates | fail / fail | pass / pass | pass / pass |
| s per audio min | 481 / 752 | 10 / 7 | 374 / 362 |

The modular pipeline is better on every measure at lower cost. Mapperatorinator stays the
reference only.

**Licences (acceptance 8).** Every chart lists each backend with its licence in
`provenance.models`. The default's licence class is `unverified`: BS-RoFormer weights and the
Beat This! checkpoint are unverified, ADTOF's weights CC-BY-NC-SA-4.0 (allowed: the charts are
private). `permissive_only` contains MIT code and the ffmpeg decoder (GPL-3.0-or-later),
nothing non-commercial or unverified, but it fails the Tier A gates. **Stated gap:** no
permissive tempo backend passes them (`dsp_comb` makes octave and phase errors), and no
permissive pitched-note backend exists.

**Repeatability (acceptance 7).** `no_separation` run twice from empty work directories gives
byte-identical `audio.flac` and `validation.json`, and a `chart.json` that differs only in
`provenance.created_utc`. BS-RoFormer's stems for one song, separated twice in independent
runs, are byte-identical (only the timing records in `separation.json` differ). Checked end to
end on the default in Phase 3.

## Operations

- **2026-12-07 10:03 EST: power cut.** Every agent and job died; the agents were resumed with
  `workmux open --continue` and each restarted its chain from its log. Git was intact. One
  cache entry was damaged (track R's `30_events/flux` for one Harmonix song: an empty
  `stage.json`, a null-filled candidates file) and moved aside; `Pipeline._cached` raises on
  an unreadable manifest instead of recomputing.
- **11:50 EST: Claude Code's memory guard** stopped every idle session's background jobs while
  SongFormer (6.4 GB peak) held the heavy lock. The morning's stop of track S's chain also came
  during a SongFormer run. From here SongFormer runs only when nothing else heavy is queued.
- **18:39 EST:** the guard stopped track R's SongFormer batch again (a 327 s song peaks at
  9.3 GB). R then took the heavy lock per song. **20:55 EST to 01:51:** R's batch waited on
  `shared/cache/phase2/heavy_priority` so the Phase 2 separations ran first (flock is not FIFO).
- **2026-12-08 02:44 EST:** the guard stopped the coordinator's Phase 2 comparison while
  SongFormer held 11.7 GB. The Tier B and structured-song comparisons had finished; the Tier A
  rescoring had not and was not rerun (Tier A eligibility comes from the bench's gates).

## Contract questions for Phase 2

- **One `source` per event** (track E). A lattice event merged from two detectors can name
  only one source, so track E records a composite provenance key (`events.a+events.b`)
  carrying both licences. Decide whether `spec/FORMAT.md` should allow a list.
- **Sub-stems** (track S). DrumSep's kick, snare, hi-hat and cymbal stems split the drum stem;
  `spec/FORMAT.md` has no place for them, so they live only in the harness.
- **Structure detail** (track R). `sections` is one flat level; `bars_selfsim` writes per-bar
  intensity and novelty to a `structure_detail.json` sidecar. An optional per-bar intensity
  curve in `spec/` would let the selector pace density inside a section.
- **Tempo metrics on real songs** (track T). `bench/BENCHMARK.md` defines `grid_err_*` and
  `grid_hit_*` by beat index. On Tier A both maps number from the same downbeat; on real songs
  (pickups, video intros) they rarely do, so Harmonix showed `grid_hit` 0.07 / 0.13 / 0.29 /
  0.66 for a near-perfect grid. Tier B needs beats matched by time (as
  `scripts/tempo_vs_annotated_beats.py` does), with the index-based figure kept for Tier A.
  **Resolved in e49fdff** (`grid_err_t_*`, `grid_hit_t_*`; "Benchmark protocol changes").
  Also: human beat annotations carry a per-song convention offset (Harmonix: IQR about 16 ms),
  so Tier B tempo timing should be read with and without each song's offset removed.
- **Leaderboard primaries.** `m2m leaderboard` has no primary metric for structure (track R
  suggests `boundary_f_bar0` or `repeat_aligned_f`, higher is better), so R variants rank by
  cost alone.
- **Timing primaries compare different event sets** (track E). Rule 2 ranks on
  `timing_p95_ms` over matched events, so a detector that drops hard classes ranks higher.
  Result files carry no bootstrap interval for `timing_p95_ms`, so rule 3 cannot judge a lead
  either. Proposal: compare timing on the classes both variants detect, or require F@10 within
  the leader's interval before the timing primary counts; add an interval for the primary.
  **Phase 2 practice:** `scripts/phase2_compare.py` scores fixed truth subsets (drums, notes,
  all) with paired intervals for every key, and the default was decided on drums alone. The
  bench and `bench/BENCHMARK.md` are unchanged; folding this into the result files is open.
- **The gate does not see bias** (track E): a consistently late detector passes. `vocal_proxy`
  and `calib_tones` are labelled tier A, so the bench reports gates for them.

## Version 2: the layered kick (2026-12-09)

Track S, task 2 (docs/tracks/S.md, "Version 2: a kick layered on an 808"). **Cause:** where a
kick lands on an 808 in another stem, BS-RoFormer's drum stem ramps up in the kick band over
the 20 ms before the kick; the log-flux envelope's first rise from silence outweighs the
attack, so `stem_band` timed those kicks 7 to 16 ms early. Not bleed (the separated kick
band holds the true stem's power, median -0.3 dB) and not the bias. **Fix:** the level gate:
a frame can be the peak only if the band is within 15 dB of the window's loudest frame just
after it. 15 dB is the lowest gate that moves no true-stem time on the synthetic sets, so the
biases measured on Tier A still hold. It fires on at most 3 % of separated drum hits.

| Set | `modular_drums_guard` | `modular_drums_guard_gate` |
|---|---|---|
| tier_a (33) / tier_a_struct (6) | gates pass; F1@5 0.675 / 0.704 | gates pass; 0.676 / 0.704 |
| Tier B drums, 32 songs: F1 5/10/20/50, p95 | 0.673/0.721/0.770/0.793, 14.82 ms | **0.680/0.726/0.772**/0.793, **14.29 ms** (F1@5 +0.004 to +0.010, p95 -1.17 to -0.20 ms) |
| Tier B kicks / snares, F1@5 and p95 | 0.728, 17.88 ms / 0.629, 11.58 ms | **0.742, 16.47 ms / 0.644, 9.18 ms** (intervals exclude 0) |
| Tier B cymbals F1@5 | 0.704 | 0.704 (-0.003 to 0: one cymbal in a flagged song) |
| `layered_130` kicks F1@5, p95 (`no_separation` 0.889, 4.67 ms) | 0.788, 10.95 ms | **0.909, 3.69 ms** |
| 808 set drums F1@5, p95 | 0.959, 2.96 ms | 0.964, 2.82 ms |
| user song 1 at 150 BPM, all events residual p95 / p99 | 7.12 / 17.57 ms | **6.76 / 16.57 ms** (kicks, snares identical) |

On real kits the gate also fires on the true stems (2.8 % of Tier B kicks, 3.4 % of snares)
and improves them: there it keeps the maximum on the loud hit, off a quieter onset just before
it. **Decision (by the rules):** every Tier A gate passes, and the Tier B timing lead exceeds
the bootstrap interval, so the default becomes `modular_drums_guard_gate`. Open: no real song
with a kick layered on an 808 has been measured, and real productions may offset the two by a
few ms (track S's open question 8).

## Version 2: long notes (2026-12-09)

The human: "For easy, I can hear some things that should be long notes." Track E measured
events' ends (part A, docs/tracks/E.md "Long notes"), track C chose which become holds (part
B, docs/tracks/C.md "Version 2: long notes" and "Step 2"); the format already had holds.

- **Part A, ends.** `long_kick808` wins: on the 808 set it finds 84 % of the 808s of a beat or
  more (precision 0.99), 93 % of their ends within 50 ms (median 2 ms); under struct's 2-beat
  bass notes 88 %, 77 % of ends within 50 ms. It adds and moves no onset, so every gate and F1
  is the default's. Basic Pitch ends are wrong (24 to 35 % within tolerance, about +250 ms);
  envelope segmentation finds little; pYIN voice segments have the best vocal ends but half
  the recall and loose onsets.
- **Part B, holds.** On true events `replace` (in easy a hold replaces the taps inside it when
  it scores higher) gives the most held time of the single-lane styles with hold precision
  1.00. On E's detected lengths, with easy's minimum at 2 beats, the four sets get 9 easy
  holds, none right: user song 1's 808s are dotted quarters (174 of 239 last 1.5 beats).
- **The human's decision, by ear** (user song 1's easy tier with 3 holds against 144): "the 808s
  are exactly what the longs are". **Default since cbbd498: `holds_kick808_replace_easy1p5`**
  (modular_drums_guard_gate's drums, E's kick sustain, `replace` with minimum 1.5 / 1.5 / 1 / 1
  beats).

| Easy tier, no oracles (C at 78cfa1e) | tier_a (33) | tier_a_struct (6) | tier_a_808 (5) | tier_b_egmd_mix (32) |
|---|---|---|---|---|
| easy holds, precision (5 to 50 ms alike) | 0 | 49, 0.98 | 25, 0.84 | 7, 0.00 |
| taps against the previous default | identical | identical | 1 tap replaced; pacing 0.933 vs 0.950 | 48.8 vs 48.9 notes per song |

Gates, note precision, subset consistency, repeat consistency and events F1 are unchanged on
every set. On user song 1: easy 144 holds (88 s held), normal 37, hard 46, expert 45, every one a
kick's 808. **Known error:** where a kick sits over staccato bass (E-GMD, `waltz`) its measured
length runs past the bass note, so its holds are wrong (E-GMD: 7 easy holds in 32 songs, about
1 hard hold per song); track E is fixing it. Vocal holds would need a sound-based confidence
for E's voice events and holds that may start where no tap is (track C's report). Split
beatmaps must carry these holds (the human's request).

**Follow-up: `m2m.sustain` 0.2.0** (track E, 275f551..71fbe4f; track C's agreed truth,
a82a8e0). A length now stops where the bass sound stops: where the bass band's spectral shape
changes (a new note at another pitch; an 808 that only decays does not change it), at the next
kick, or 20 dB below the 808's peak (the ring-out convention E and C agreed; a
reasoned choice, not measured). Every hold of the default on the four sets is right at 0.2.0
(86 holds; 80 of 164 at 0.1.0): E-GMD's wrong holds are gone, the 808 set's easy holds are 24 of
24 right, and the taps are unchanged on every set. On the 808 set the p95 end error of a
beat-or-longer 808 falls from 344 to 9 ms. On user song 1 (150 BPM) the easy tier holds 142 (144
before): two holds go where the 808 changes note without a kick, and the outro's 5-beat hold
(four retriggered 808s) becomes 1.5 beats (docs/tier_c/user_song_1.md). Open: trap's 2-beat 808s
measure 1 beat when a second kick falls inside, and whether a hold may run through a heard kick
is for the ear (E's `next_hit_needs_onset`, off, would need its own benchmark).

## Version 2: split beatmaps (2026-12-09)

The human: "look into split beatmaps, i.e. beatmaps for each main stem line (instrument)";
then "when split beatmaps finishes, ensure you incorporate [the 808 long notes] into it".
Track SPLIT (an Opus agent with its own subagents and worktrees): docs/tracks/SPLIT.md, all
tables in docs/tracks/SPLIT/tables.md, research with sources in docs/tracks/SPLIT/research.md.

- **Research.** No legal benchmark of human per-instrument charts with audio exists (8 Frets
  on Fire guitar songs in Debian; YARG's setlist is licensed for YARG only; osu! forbids AI
  use and mass fetching; BMS has no terms). Conventions come from the Rock Band Network
  authoring guides (reduction by deletion, 5 pitch-contour lanes, kit lanes). STRUM (arXiv
  2605.12135) scores at +-100 ms after an offset search; nobody reports 5 to 50 ms.
- **Benchmark.** `tier_b_slakh_split`: 20 BabySlakh excerpts (CC BY 4.0), 60 s, parts drums,
  bass, guitar, piano, other, truth from each stem's MIDI shifted by its measured latency (1 to
  20 ms). Caveats: Basic Pitch was trained on Slakh; the timing backends were tuned on these
  songs' true stems (the separated stems were not used for tuning).
- **Built.** `split_v1` selector (each instrument its own tiers, density relative to the
  instrument, RBN reductions, pitch-rank and kit lanes, the default's hold planner and 808
  lengths), four Basic Pitch retiming backends (`bp_subframe`, `bp_noteband`, `bp_fluxpair`,
  `bp_attack`), per-instrument metrics including hold metrics matched within a part.
- **Contract change (coordinator, 5ab59dd + this commit).** Charts gain optional `instrument`
  and `lanes`; I9 checks `(instrument, tier)` unique, a stem chart's events on that stem, lanes
  below the count. BENCHMARK.md gains `tier_b_slakh_split`, the split-chart metrics, a
  per-instrument timing gate and per-instrument ranking; result.schema.json gains track SPLIT.
- **Gate: per instrument** (the coordinator's ruling). A split chart is played on its own, so
  a pooled gate would let a failing part hide behind good ones ("other" has p99 34 to 45 ms).
  An instrument without Tier A truth (guitar, piano, vocals) is not gated, and results say so.
- **Winner: `split_bp_attack_mixed` without "other"** (drums and bass on the grid, bass at
  its attack starts; guitar, piano, vocals may be off the grid). Its bass is the only pitched
  bass that passes Tier A on both sets (p99 11.44 and 8.01 ms). Against `split_bp_fluxpair_mixed`
  (the pooled-gate winner) on 20 separated songs, bass F1@10 +0.080 [+0.022, +0.160], F1@5
  +0.151 [+0.045, +0.266], tight p95 -11.5 ms [-13.0, -5.0]; it plays fewer bass notes (recall
  at 50 ms -0.32). Drums and piano tie.

| End to end (separated, detected), expert | F1 5 / 10 / 20 / 50 | p95 |
|---|---|---|
| drums | 0.624 / 0.696 / 0.721 / 0.721 | 7.7 ms |
| bass | 0.363 / 0.566 / 0.637 / 0.702 | 25.7 ms (12.3 on tight truth) |
| guitar | 0.301 / 0.498 / 0.594 / 0.739 | 29.5 ms |
| piano | 0.452 / 0.785 / 0.860 / 0.870 | 11.1 ms |

- **Shipped: `--profile split`** (split_v1 0.6.1, 56f94de). `split_bp_attack_mixed` without
  "other": drums, bass, guitar, piano and vocals, each skipped when its stems are flagged empty
  (user song 1: drums, bass, vocals). Basic Pitch's events are `split_only`: the lattice builds them
  as a second layer, so the file's whole-song charts and the default's events are the default
  profile's byte for byte (user song 1, Tier A, the 808 set; checked by the coordinator on user song 1).
  The whole-song gate passes again (p99 2.17 / 2.54 ms). Drums and bass pass the per-instrument
  gate; guitar, piano and vocals ship ungated.
- **The default writes split charts** (the human: "yes", 2026-12-10; track C, 9f1d958..5ab6968).
  `default` extends `split`. Its whole-song charts are `holds_kick808_replace_easy1p5`'s (the
  whole-song-only default of before, still selectable): on tier_a and tier_a_struct all 416 and
  440 shared metric keys and every whole-song chart are identical, the gates pass (2.17 / 2.54
  ms). Cost +1.2 % and +2.3 % per audio minute (Basic Pitch about 5 s of 450); separation stays
  most of it. `m2m bench` pools chart keys over whole-song charts only, so a split profile's
  pooled keys are its whole-song charts'. Without `shared/envs/basic_pitch`, `m2m run` stops
  before any work, names the environment and the whole-song-only profile, and handoff.md
  ("Backend environments") gives every environment's setup commands.
- **Bass 808s: `split` = `split_bass808`** (track E, `lattice.bass808` 0.3.0, 1156186..3b626c7;
  the Basic Pitch-only bass stays selectable as `split_bp_only`). Each kick that starts a sound
  in the bass stem within 5 ms gives a split-only bass-stem note at the stem's own attack
  (flux peak, bias -8.89 ms measured on the 808 set; attack start +1.21 ms, unstable), with the
  stem's own length and Basic Pitch's pitch where its note merges (-30 to +80 ms), else a
  measured one. Basis (rule 2, bass): Slakh F1@5 0.360 -> 0.374 and F1@10 0.560 -> 0.566, both
  beyond the interval, p95 25.8 ms both; Tier A bass p99 11.42 -> 10.07 and 8.05 -> 8.35 ms (pass);
  the 808 set gets a bass chart (F1@10 0.757, p95 1.1 ms, pitch exact on 219 of 220, every bass
  hold right); trap's right bass holds 34 -> 52 of 80. Cost: Slakh's long non-808 bass notes
  are held a little less in easy and normal (right holds 68 -> 62 and 106 -> 96; wrong ones
  16 -> 13 each), where a kick's bleed into the bass stem cuts a note. User song 1's bass chart: 63 /
  107 / 160 / 228 notes (19 / 22 / 33 / 51 before), holding 135 of the default's 142 easy 808s in
  expert. Open: unmerged notes carry the kick's confidence (19 % of the 808 set's fall under the
  0.5 floor); the 808 set both calibrates and evaluates the two biases. `m2m backends --check`
  covers `lattice.bass808` (7eb309e).
- **Holds in split charts.** Every split profile extends the default (808 lengths, holds
  from 1.5 beats in easy). The drums' easy tier takes the default's easy target (1.5 per
  second), so it holds the default's easy 808s: 142 of 142 on user song 1, all of them on Tier A and
  the 808 set, 87 of 91 on Slakh (one separated song keeps 2 of 6). Pinning normal at 3.0 as
  well would keep those 4, but brings normal within 5 % of expert on 9 of 20 songs (2 now);
  not done. Bass 808s: the next bullet.
- **Cost.** About 35 s per audio minute after separation; separation stays 95 % of it.

## Version 2: beat level (2026-12-09)

**The human's decision:** "I want a warning when confidence is low and the option to quickly
try to double/half it." Beat-level detection is not changed; the user chooses.

- `m2m run --double-tempo` / `--half-tempo` (profile key `tempo_scale`, `m2m.tempo_level`)
  multiply the detected tempo map's beat positions by 2 or 1/2. Anchor samples are kept, so
  no time is created or moved; the numerator stays (bars halve or double in time, bar lines
  on beat 0's). The separation and the tempo stage are reused; events onwards recompute
  (34 s on user song 1). On user song 1, `--double-tempo` gives the same chart as `--bpm 150`.
  `--bpm` and `--tempo-map` remain for any other tempo.
- `m2m run` prints the tempo on every run, and a beat-level warning naming both flags (with
  the BPM each gives) when the tempo confidence is under 0.5 or the tempo is under 90 or over
  180 BPM. Measured on all 87 songs with a true tempo that beat_this has run on (tier_a,
  tier_a_struct, tier_a_808, tier_b_egmd_mix, Harmonix, user song 1): 3 are at the wrong level
  (tier_a_808 sine_150 and limited_150, user song 1; all 150 read as 75).

| Warning when | Wrong level caught | False alarms (84 at the right level) | Harmonix false alarms (32) |
|---|---|---|---|
| confidence < 0.5 (the existing stage 6 warning) | 1 of 3 | 25 | 7 |
| tempo < 90 BPM | 3 of 3 | 11 | 5 |
| either (chosen) | 3 of 3 | 31 | 12 |

  Confidence alone misses both 808 songs (0.54, 0.61); Harmonix has real songs correctly at
  66 to 80 BPM, so the tempo rule cannot be tighter without a better signal. A false alarm
  costs one line and a 30 s rerun. A beat-level confidence from the tracker's own
  activations (half-beat strength) would be the next step if the false alarms annoy.

## Version 2: game export, `m2m-beatmap` 1.0.0 (2026-12-10)

The human: "an output that is split by instrument and for drums split by kicks, snares, etc.
in the beat map form", for their own game, in our own neutral JSON, drums both as a kit map and
as a map per piece; "make the agent think about all the things we can give to make the future
integration of this format easier". Track G (workmux, with sub-tracks G-preview and G-ts),
docs/tracks/G.md; format docs/formats/m2m-beatmap.md, guide docs/formats/m2m-beatmap-integration.md.

- **Shipped:** `m2m export CHART --out PKG [--preview]`, `m2m run ... --export PKG
  [--export-stems]`, `m2m audition PKG --map ID`, `m2m preview PKG`. A package is a directory:
  `manifest.json`, `song.json` (tempo, timing points, beats, sections, preview, energy),
  `maps/<part>[.<piece>].<tier>.json`, the canonical audio (and stems on request).
- **Times are integer ms, rounded half to even** from the exact sample, with the sample and the
  rational beat beside each note. This is the only quantisation (invariant 4): over 123,299
  exported times the largest error is 0.500 ms, 100 % within 5/10/20/50 ms.
- **Drum-piece maps filter the kit map** (variant A). Against per-piece selection (B): A
  partitions the kit map and keeps every hold; B lost user song 1's snare and kept 49 of its 142 easy
  808 holds, and 9 to 13 % of its notes were outside the same tier's kit map. B is a selection,
  so it would need canonical piece charts: G's contract diff
  (docs/tracks/G/piece-charts-contract.diff) is not applied.
- **Integration:** semver with unknown fields ignored and `ext` namespaces, published schemas,
  SHA-256 of every file and the PCM hash, deterministic output, advisory hit windows from each
  part's measured timing, a Python reader (standard library only) and a TypeScript reader that
  pass one 13-case conformance suite, and golden packages from Tier A.
- **Open:** 103 events' `end_beat` lie past the end of the audio (up to 163 ms; Slakh, the 808
  set), sent to track E; the preview page has not been opened in a browser yet.

## Version 2: long notes continue through the kicks inside them (2026-12-10)

The human, on the open long-note questions: "fading 808s are fine" (the 20 dB ring-out stands)
and "it should continue" (a long note continues through a kick heard inside it, where the 808
or bass sound goes on). Tracks E and C; docs/tracks/E.md ("Kick lengths that continue through
kicks inside them") and docs/tracks/C.md ("Version 2: taps inside a long note").

- **Lengths: `m2m.sustain` 0.3.0** (track E, fa7a6e2). A next kick ends a length only where the
  bass stem starts a sound (`next_hit_needs_onset`, now on). "Starts a sound" is tested against
  the kick's bleed into the separated bass stem: quiet before, a 3 dB rise, a 3 dB level after
  the bleed fades, or a shape change of 0.1 (an 808 re-struck at the same pitch). Bleed counted
  as a start: E-GMD 74 -> 8 of 387 kicks inside a sound, Slakh 32 -> 1 of 328. E-GMD stays free
  of wrong holds; the 808 set's holds are unchanged (precision 1.00). The lattice cuts lengths
  and ends at the audio's last sample (track G found 103 past it; now none).
- **Truth** (agreed by E and C): same-pitch bass notes with no gap (within 2 ms) are one sound
  on synthesized and E-GMD truth; Slakh's sampler re-attacks, so its notes stay apart. Trap's
  "2-beat 808s" are the second half of 3.5-beat tied sounds.
- **Selection: absorb** (track C, heuristic_v1 1.3.1, split_v1 0.7.0, 6e972a3..084f00d). In a
  single-lane easy tier a drum hold continues through the kicks inside it, which go; in split
  drum charts (kit lanes, normal up) the kicks inside the hold go and the other pieces stay on
  their lanes. It ties the previous default on every ranking key (Tier A gates, E-GMD, Slakh
  `part_timing_p95_ms_tight` and `part_f1_tight_10ms` expert); the human's rule decides the
  tie. Gains: trap's easy holds back (struct easy 5.5 -> 8.5 holds per song, precision 0.79 ->
  0.86); Slakh drums expert hold recall at 50 ms 0.11 -> 0.68. Costs: Slakh drums expert recall
  -0.011 (the inner kicks), drums easy F1@10 0.484 -> 0.473 (significant; easy is not ranked).
  Density floors and refill lost (density error and hold precision worse). The charts of before
  stay selectable: `split_no_absorb`, `holds_kick808_replace_easy1p5`; the whole-song-only
  profile without Basic Pitch is now `holds_kick808_absorb`.
- **User song 1 (150 BPM):** the whole-song charts and every chart but drums are unchanged; drums
  normal / hard / expert hold 160 / 178 / 178 (99 / 63 / 44 before), every new hold a kick tap
  that now holds its 808 for 1 to 1.5 beats. Selection is repeatable across Python hash seeds.
- **Open:** 6 of trap's 24 tied sounds are still cut at 1.5 beats by the shape-change rule at
  the join (E); 121 of user song 1's 202 kick-ended 808s end at a same-pitch kick, which E reads as
  re-struck 808s (the human's ear can confirm).

## Version 2: larger split benchmarks (2026-12-10)

The human: "yes" to full-rate Slakh and RWC-P. Track SPLIT, docs/tracks/SPLIT.md (2.3, 2.4,
6.8 to 6.10, 7.6); merged as 5959c76 (a merge, so the results' 1447f2b stays in history).

- **`tier_b_slakh_test_split@0.2.0`:** 32 excerpts of 60 s from Slakh2100-redux's test split
  at 44.1 kHz (Zenodo 4599666, CC BY 4.0; streamed, only `test/` kept: 7.5 GB raw, 362 MB
  built). Basic Pitch's released code trains on the train split only. Per-stem latencies match
  BabySlakh's, so its 16 kHz audio did not distort them.
- **`tier_b_rwc_p_split@0.2.0`:** 30 excerpts of 45 s of RWC-P. Its audio has been open since
  2026-02-16 as RWC 2.0 (Zenodo 18656623); audio and annotations are CC BY-NC 4.0, so it is
  non-commercial use only. Nothing derived from it is committed but a manifest of metadata and
  timing statistics. Vocal notes are timed by AIST's hand-adjusted F0 onsets (about 5 ms); every
  other part is DTW-aligned MIDI (about 20 ms), reported at 20 and 50 ms only.
- **Truth ends at the excerpt** (both Slakh sets 0.2.0), as chart lengths do since fa7a6e2.
  Only hold keys move, all upward; no ranking changes.
- **The winners hold out of training.** On the test split, true and separated stems, `split`
  is in the leading group for drums, guitar and piano, and first of the eligible basses. On
  separated stems its bass beats `split_bp_only` outright: p95 tied, F1@10 on tight truth
  +0.013 [+0.008, +0.018] (the 808 notes are 13 to 15 % of its bass). Every lead of track E's
  timing backends that was beyond its interval on BabySlakh (where they were tuned) holds or
  grows, except the piano's lead over the grid, which becomes a tie. "Other" stays ineligible.
- **Vocals on RWC-P's F0 truth** would pick a vocal-stem `bp_noteband` (F1@10 +0.020 [+0.005,
  +0.037] over the shipped vocals, p95 tied), but that truth is known to about 5 ms and rule 2
  asks for 3 ms. Whether vocals rank on it is the human's call (SPLIT.md decision 8); until then
  vocals stay unranked and ship as they are.
- **Recorded music, a caution that cannot rank:** against RWC-P's MIDI at 50 ms, measured
  (off-grid) drums lead `split`'s grid drums by +0.027 [+0.009, +0.049] and an off-grid bass
  leads by +0.109 [+0.071, +0.148]: real performances put notes off the grid that the grid
  charts drop.
- **Absorb confirmed on the larger sets** (SPLIT.md 6.11, e435c6b; `split` at split_v1 0.7.0
  against the 1447f2b rows, metrics rescored on one code). Only drums change; every leading
  group keeps its members on all four Slakh sets and RWC-P, and Tier A's per-instrument gate
  still passes (drums expert p99 2.34 / 2.65 / 3.53 ms). Drums expert F1@10 on tight truth ties
  everywhere; recall falls where kicks inside 808s are common (BabySlakh -0.011, 3.3 % of its
  drum notes; test split -0.001, 0.4 %). Drum holds from normal up are 2.4 to 9.6 times as
  many, every earlier hold kept, no tap on a hold's own lane; hold precision stays 0.94 to 0.99
  on Slakh, hold recall at 50 ms rises (test split 0.06 -> 0.80). To watch: on RWC-P (loose MIDI
  truth, cannot rank) drum hold precision falls to about 0.49: half the longer holds on
  recorded songs match no sustained bass note there. Worth an ear on recorded music.
- **Separator note:** on the separated test split the vocal stem has energy on 4 songs with no
  voice, so every profile charts 325 false vocal notes; the empty-stem flags do not catch it.

## Version 2: the human's game design (2026-12-10)

Answers to the coordinator's questions, with listening clips in
`shared/cache/ear_check/2026-12-10/` (user song 1's bass stem; RWC_P037, a live band, drums expert).

- **Play: band and single player are both first-class** ("band but also singles as well. they
  are both first class"). Several players each take a part at once, each at their own tier, so
  every part's maps must line up (they share the canonical FLAC's samples already).
- **Controls: keyboard.** Lanes stay 3 to 5 per part.
- **Vocals: the player picks the input**, a microphone (pitch and timing judged, so the vocal
  map needs pitch lines and phrases) or buttons (lane notes, as now). Both are needed.
- **Tiers: four, a wider spread, the same steps for every part.** Easy about 1 note per second,
  expert every note one can hear, hard clearly between. (On user song 1 today whole-song hard and
  expert differ by 4 notes.)
- **Long notes: the release is judged loosely** (about 100 ms or a fraction of a beat). Ends
  need a benchmark at loose tolerances beside the 5/10/20/50 ms report.
- **808 re-strikes confirmed by ear:** three same-pitch 808s, each with a kick, are three hits
  ("Three separate hits"). Track E's start test (`m2m.sustain` 0.3.0) stands.
- **A drum long note sits on the drum that rings.** Crash, ride and open hi-hat ring-outs hold
  on their own lanes, and an 808 holds on the kick lane. A kick under a bass guitar's note stays
  a tap. On RWC_P037 at 7.51 s the drums chart holds the kick for 2.26 s because the bass guitar
  sustains, while the crash hit with it is a tap: "the crash should be a long note, with
  separate lanes where the kicks etc are mapped". Cymbal lengths are not measured yet.
- **One way, two levels:** the drum-piece maps make the drum chart, and the instrument charts
  make the whole-song chart, which "holds the most significant/changing notes". In the
  whole-song (single-lane) chart a long note stops at the next note ("on the full it should
  get cut ... same logic to 808s on the full, it should stop"). In lane charts it continues
  through notes on other lanes ("on the lane splitting, there is value of it"). This
  supersedes absorb for whole-song charts (`holds_kick808_absorb`, the easy tier); absorb with
  lanes stays for split drum charts. Several rules for "significant" are to be built,
  benchmarked and rendered, and the human picks by ear.
- **Genres:** trap and rap, electronic, pop, rock and band, all supported, rock and band
  first-class. "all of them can be supported with equal benchmarks its possible. if not prove
  it." RWC-P already shows rock's risk: on live recordings, off-grid notes that grid charts
  drop.
- **Vocal timing to 3 ms** (track V, 0372508): "think we can get 3 or lower ... if its not
  possible prove it."
- **Rock data: GigaMIDI** (Metacreation/GigaMIDI @5de331c, CC BY-NC 4.0, gated: non-commercial
  research and private study). The human gave it and chose the filter: the human-curated
  style `rock` (1,956 files), a scraped title and artist, and the whole song. With drums, bass
  and guitar and a MIDI that covers a whole song (2 to 10 min, notes in 90 % and drums in 70 %
  of every 10 s), 313 unique songs by 13 artists remain (classic rock; The Beatles 119). A
  35-song shortlist over 10 artists (`shared/datasets/gigamidi/rock_shortlist.json`; MIDIs
  whose length is far from the record's left out) goes to the human, who will supply the
  recordings. Metadata CSV and the `all-instruments-with-drums` parquet (v1.0) are in
  `shared/datasets/gigamidi/`. `hf` and `duckdb` (for `hf datasets sql`) are in the dev group.

## Version 2: tracks V, E, C and B merged (2026-12-11)

Merged as merge commits (their results cite branch commits): E 8784a36, C d7d639f, V df10157,
B f8d13f3 (conflict in `splitmetrics.LOOSE_SOURCES`: the union). check.sh: 415 tests.

- **Vocal timing to 3 ms (track V; docs/tracks/V.md).** The human: "think we can get 3 or lower
  ... if its not possible prove it." Both halves came out:
  - **3 ms truth exists by construction.** `tier_b_vocal_construct` 0.3.0 puts real isolated
    singing (vocadito, VocalSet; CC BY 4.0) into Slakh test-split backings by whole-sample
    shifts, 40 songs. Its labeller (`m2m.vocal_ref`, vowel onset 10 dB under the attack peak)
    is within 3 ms of exact synthetic truth on 100 % of dry tight notes.
  - **No 3 ms truth for the onset of a sung note in a finished recording,** shown three ways:
    - the landmark moves by more than 3 ms with the consonant and the criterion;
    - annotators differ by 41 ms at p95;
    - RWC-P's 10 ms F0 frames place only 60 % of onsets within 3 ms, even with perfect voicing.
  - **Shipped: `events.vocal_bp_periodic` in `split`, and so in the default.** It wins rule 2
    on the ranking set (20 evaluation songs, separated, tempo detected). Against the old
    vocals, p95 on tight truth is −21.3 ms [−25.7, −17.1]; vocal F1 at 5/10/20/50 ms on tight
    truth goes from 0.154/0.260/0.357/0.441 to 0.483/0.521/0.548/0.571. It ties
    `vocal_voicing` on both keys and wins on cost.
  - **The old vocals stay selectable** as `split_vocal_fluxpair`.
  - **User song 1 (150 BPM):** vocals expert 716 to 606 notes. Bass notes move a little, because
    vocal events also feed the lattice's bar-feel vote and the selector's song span (V's 8.2;
    fixing those couplings is open). Drums and the whole-song charts are unchanged.
  - **No vocal gate yet:** a p99 under 12 ms would exclude every variant.
  - **Contract** (V's diffs 1 to 4):
    - the `tier_b_vocal_construct` row;
    - RWC-P's F0-timed vocals are 10 ms truth, not 5;
    - rule 2's second key is `part_f1_10ms` where tight truth is under half a part's onsets;
    - `sync_convention.per_instrument` in `spec/`. `split` writes vocals as
      `perceptual_attack` (vowel onset).
- **Drum lengths (track E; docs/tracks/E.md, "Version 2").**
  - **Kick lengths only from an 808** (`m2m.sustain` 0.4.0, default).
    - What it keeps: 227/227 on the 808 set and 239/239 on user song 1.
    - What it drops: Slakh electric bass 42 of 2,665 kept, RWC-P live bass guitar 12 of 746.
    - RWC_P037's 2.26 s kick hold is gone.
    - Synth basses fail the test like bass guitars. Whether they should hold is open for the
      human.
  - **Drums that ring** (`m2m.ring` 0.2.1, profile `long_ring`): cymbal ring-outs to the 20 dB
    fade, a choke or the next hit. RWC_P037's crash rings 1.03 s. It is **off by default until
    the human hears it.**
    - The detector names a `cymbal`, not crash or ride, so a ride tap can end a crash.
    - The hi-hat is opt-in, because open and closed are not told apart.
  - **Ends:** 808 ends are within 5 ms 96 % of the time. Basic Pitch bass ends are within
    100 ms 73 to 76 % of the time (median 35 to 48 ms late).
  - **Contract:** BENCHMARK.md gains an "Ends" section (5/10/20/50/100 ms, per class) and hold
    end keys.
- **Derived charts (track C; docs/tracks/C.md, "Version 3").**
  - **Built:**
    - the drum chart from per-piece charts;
    - the whole-song chart from the instrument charts, one way: every note is a source note
      with the same event;
    - whole-song long notes stop at the next note;
    - a tier ladder with the same steps for every part (easy 1 note/s, expert every eligible
      position, normal and hard in equal ratios between).
  - **Four candidate rules for "most significant":** `layered`, `prominent`, `pulse_changes`,
    `melody` (profiles `v3_*`). The cost: pitched parts are detected late (rock guitar median
    26 to 29 ms), so rules that put them first play late. `prominent` and `pulse_changes` cost
    least timing.
  - **The default is unchanged until the human picks a rule by ear.** Auditions are in
    `shared/cache/track_c/v3_*`.
  - **Drum piece maps** in the beatmap export now come from the piece charts.
- **Genres (track B; docs/tracks/B.md).**
  - **Five 25-song GigaMIDI sets:** rock, rock played live, pop, electronic, rap. They are
    rendered sample-exact by `m2m.sf2`, with per-note attack truth and Lakh overlap excluded.
  - **The parity table:** rock is not behind on drums or the whole-song chart. It is behind on
    bass recall and guitar precision.
  - **Two proposed fixes,** waiting for the rule 1 and 2 keys before they can become `split`'s
    settings:
    - `split_bass_offgrid`: expert bass F1@50 on rock 0.694 to 0.935;
    - `split_guitar_floor65`: rock guitar F1@50 0.745 to 0.848.
  - **Cannot be had:** tight vocals in rendered sets (that would need a generative voice), and
    tight truth on real recordings through MIDI alignment (20 and 50 ms only).
  - **The aligner** for the human's recordings is built, with an arrangement check.
  - **Contract:** the genre set rows, `tier_b_user_rock`, and the genre parity paragraph.
- **Track G** is rebasing format 1.1.0 onto these merges (conflicts with C's exporter). Its vocal
  maps must carry the per-instrument sync point.

## Version 2: the human's ear on whole-song rules and crash long notes (2026-12-11)

Clips: `shared/cache/ear_check/2026-12-11/` (whole_song_rule/, crash_long_notes/). Easy tier,
12 s windows where track C's four rules differ most; the drum clips are expert drums in split mode.

- **Whole-song rule ("most significant").** The human chose a different rule for each song:
  - user song 1 (trap): `pulse_changes`;
  - RWC_P037 (live band with a singer): `layered`;
  - User song 2 (track B's rock render, no vocal): "mix of 1 and 3", that is `layered`
    and `pulse_changes` together.

  Neither `prominent` nor `melody` was picked. The next step is track C's: one rule that
  reproduces all three picks, or a measured per-genre or per-song choice between the two. The
  human hears it before it becomes the default.
- **Crash long notes:** "Crashes only". Long notes for crashes, while ride hits stay taps. This
  waits on track E telling crash from ride: today's detector names only `cymbal`, so a ride
  pattern becomes a run of 0.32 s holds (clip B_2). `lattice.ring` stays off until then.
- **The derivation contract is applied** (2e37ac3, track G's diff): `piece` charts and
  `notes[].from` links. It is backward compatible, so the chart format stays m2m-chart 0.1.

## Version 2: crash long notes in the default; pulse_lead waits for the ear (2026-12-11)

Merged: E c9a203c (m2m.ring 0.3.0), C 8eb3472 (split_v1 0.9.0, rule `pulse_lead`).

- **Crash long notes are on in `split`, and so in the default** (`lattice.ring: {}`, m2m.ring
  0.3.0; docs/tracks/E.md, "Version 3"). It follows the human's "Crashes only". A cymbal hit
  is a crash when it gets three of four votes:
  - it decays at most 5 dB in 100 ms;
  - it has 400 ms of room to ring;
  - it is struck with a kick;
  - it is not one of a run of cymbal hits.

  Every other cymbal hit stays a tap.
  - **Ride holds per minute** fall from 9 to 44 to 0.0 to 0.6, and crash precision rises from
    0.04 to 0.30 (by set) to 0.46 to 0.95.
  - **RWC_P037:** A_3 is A_2 sample for sample (the wanted crash), and B_3 is B_1 (the ride
    stays taps).
  - **Rule 1** passes. **Rule 2:** every ranking key is identical, because the rule moves no
    time and adds no note.
  - **The drums chart holds cymbal lengths** (`split`'s `instrument_holds.drums.hold_drum_classes:
    [kick, cymbal]`), while the whole-song charts still hold kicks only. On RWC_P037 the
    default's drums chart now holds the 7.51 s crash for 1.03 s in every tier. There are no
    other cymbal holds, and the whole-song charts are unchanged. A selector that replaces
    `split`'s (for example `pulse_lead`) must keep that setting.
  - **`split_ring_off`** keeps the cymbals as taps.
  - **BENCHMARK.md:** crash and ride hold keys; cymbal hold precision is scored against crash
    holds (E's diff).
  - **Open:** a crash ridden like a ride (a hit every beat) becomes a tap. That is 65 % of the
    crash holds on B's rock renders. The human has not ruled on it; it needs a clip.
- **Drum-piece charts and links** are written when `piece_charts` is on (split_v1 0.9.0): the
  `v3_*` and `v4_*` profiles. The default still writes neither. The exporter reads piece
  charts from the chart's list and otherwise filters the drums chart as before.
- **The whole-song rule `pulse_lead`** (profile `v4_pulse_lead`) is one rule for all three of
  the human's picks: the drum pulse (kick, snare, crash) under the leading melodic part, in
  turns.
  - Its overlap with each pick is the highest in that pick's window.
  - In the easy tier, the tier the human heard, no 10 ms interval against `pulse_changes` on
    any set excludes 0. From normal up it is 0.011 to 0.017 behind `pulse_changes` on Slakh
    and rock, intervals excluding 0.
  - **The default is unchanged until the human hears `combined.flac`**
    (`shared/cache/ear_check/2026-12-11/whole_song_rule/<song>/`).

## Version 2: split takes track B's bass late window and guitar onset floor (2026-12-11)

Merged 40b4858 (split_v1 0.9.1; docs/tracks/B.md section 8).

The bass is charted late by up to the song's own bass lag plus the lattice's tau (12 ms). The lag
is the median residual of its eligible bass events, used when positive. Guitar notes under a
Basic Pitch onset confidence of 0.65 are left out.

- **Rule 1.** Tier A's charts are unchanged: the bass there sits on the beat (lag -11.8 to
  +2.2 ms), so no event is added. Bass passes at expert p99 11.42 (`tier_a`), 8.05
  (`tier_a_struct`) and 1.72 ms (`tier_a_808`). Guitar has no Tier A truth and is not gated.
- **Rules 2 and 3** (expert tier, paired bootstrap against `split` on the Slakh test split):
  - The late window wins with separated stems on F1 tight at 10 ms: +0.036 [+0.005, +0.080],
    with p95 tight tied. It ties with true stems.
  - The floor wins on F1 tight at 10 ms with true stems (+0.090 [+0.044, +0.149]) and separated
    stems (+0.068 [+0.017, +0.123]), with p95 tight tied.
  - On the six genre sets the late window wins six and the floor wins four and ties two. Neither
    loses anywhere.
- **Rejected: `split_bass_offgrid`** (every bass event off the grid). It failed rule 1: expert
  bass p99 14.29 ms on `tier_a` and 19.69 ms on `tier_a_struct`. Tier A's off-grid bass events
  are detector errors. It also lost p95 tight on the ranking set: +5.84 ms with true stems,
  +2.29 ms separated.
- **Kept selectable:** `split_late_floor_off` keeps the bass and guitar of before (rule 4).
- **Spot check** on rock song `e50fd0a7ca0b`: `split` gives round 2's charts, apart from two
  crash holds (track E's).

## Version 2: human-made charts as the target; ridden crashes (2026-12-11)

- **The whole-song rule.** The human heard `pulse_lead` (`combined.flac`): "I like it, but try
  other option as well. I would recommend to create a workmux, add an osu target, then try
  various things in parallel and see what gets closest to each osu beat map. That closeness is
  a number to optimize."
  - `pulse_lead` stays selectable (`v4_pulse_lead`) and is not the default.
  - Track H (`tracks/H-human-charts.md`) builds a closeness metric against human-made charts,
    from four sources the human named: "ALL 4 can be used as benchmarks".
  - It searches selection variants against them: train on part of the songs, report on the
    rest. Timing keys are reported beside closeness and never traded.
- **The sources.**
  - **osu!mania 4K: evaluation only.** The human: "Dont train on it or mass fetch it but we
    are allowed to download it."
    - osu!'s API terms and data-dump licence refuse AI agents, mass fetching and model
      training. So no agent fetches osu! data or calls its API.
    - The human downloads a modest set themselves with `osu-collect` into
      `shared/datasets/osu/`.
    - The coordinator reviewed `osu-collect`'s source (ad744cc). It contacts osu!collector,
      its mirrors, osu.ppy.sh (OAuth for search) and GitHub (checksummed self-update). It
      starts no process except `tmux display-message`, and deletes only its own temporary
      files.
    - Nothing is tuned on osu! maps.
  - **BMS, StepMania / ITG and Clone Hero / Rock Band customs.** Each source's terms are
    checked first: no scraping behind logins and nothing against stated terms.
    - Copyrighted audio is allowed for local research; like the human's songs, it stays in
      `shared/`.
    - BMS is keysounded, so its played notes are exact when rendered.
    - Clone Hero / Rock Band customs are the first human target for per-instrument charts.
  - **The earlier exclusion stands for agents.** SPLIT's research excluded osu!
    (`docs/tracks/SPLIT/research_notes/chart_datasets_legal_audio.md`, Q3). That still holds
    for any agent fetching; the human's own download is the human's decision.
- **Ridden crashes:** "Long notes, ride stays" (clip
  `shared/cache/ear_check/2026-12-11/ridden_crash/`). Each crash of a ridden pattern holds to
  the next crash, and the ride taps under it stay taps.
  - A tap cannot share a lane with a hold on a keyboard, so the ride moves to the hi-hat lane
    and the crash keeps the cymbal lane (track C).
  - Track E classifies every cymbal hit as crash or ride, ridden crashes included; it is a
    spec diff to come.
  - The default changes after the human hears `3_crash_holds_ride_taps.flac`.
- **Crash rings that do not end** (track E, found after dcf64e9): crash lengths of 4 to 48 s
  where hi-hats or crash taps keep the 4 to 16 kHz band up. That is 0.48 per minute on B's
  rock and 0.09 on RWC-P. Track E is fixing the end rule before anything else.
- Merged meanwhile: B 40b4858 (late bass window, guitar floor in `split`) and E's follow-up.

## Version 2: osu! maps inside our code's feedback loop (2026-12-11)

The human clarified "Dont train on it": "the osu maps can be used inside a agent feedback loop,
to improve you imporve our algorithms, but it shouldnt help you as an agent in general. But help
you get results from our code that will help us implement better. Its imporant it dosent train
you, but you can use the results of our code (which use it), to make better decisions. Harness :)"

This replaces "osu!mania 4K: evaluation only" above:
- **Our code may score against osu! maps and tune our algorithms on them**, with a held-out
  part for the report. Agents decide from what our code reports.
- **No agent puts the maps' contents in its own context.** No printing of `.osu` files, note
  lists or chart excerpts; readers are debugged with structural summaries.
- **No agent fetches osu! data or calls its API.** The human downloads the maps with
  `osu-collect`, now in the dev shell (`nix/osu-collect.nix`, d7ce7f8).

## Version 2: crash rings that end; the ride's own piece and lane (2026-12-11)

- **Crash rings end** (m2m.ring 0.3.1, track E, docs/tracks/E.md "Version 3.1"; in the default
  through `split`'s `lattice.ring: {}`). A crash's ring also stops at the first of:
  - the crash struck again (a cymbal tap that rises 1 to 8 dB and decays slowly);
  - where the 4 to 16 kHz band stops falling (from 200 ms on, at least 10 dB down);
  - 4 s.

  Results:
  - No ring reaches 4 s on any set, and no crash ends over 1 s late. The longest is 2.3 s
    (before: 48 s on B's rock, 14.8 s on RWC-P).
  - On B's rock, crash ends within 100 ms rise from 0.46 to 0.56.
  - Crash recall, precision and ride holds per minute are unchanged everywhere.
  - **The cost:**
    - On E-GMD (fade truth), 3 of 24 ends are lost: two to a truth that a ride keeps from
      fading, and one real early end before a choke (-606 ms).
    - Dream On's 16.0 s accent ends at 1.01 s (alone it rings 1.15 s), under easy and
      normal's 1.5 beats, so those two tiers lose that hold.
  - B's crash truth is now bounded by each crash note rendered alone (`crash_iso.py`).
- **The ride's lane** (split_v1 0.10.1, track C, docs/tracks/C.md "Version 5"): `ride_lane`,
  profile `split_ride_lane`.
  - A ride goes on the hi-hat's lane and never holds. A crash keeps the cymbal lane, and its
    hold no longer absorbs ride taps.
  - A hi-hat and a ride at one position are one note. Easy changes only lanes.
  - **Off by default** until track E names each cymbal hit crash or ride (E20) and the human
    hears `3_crash_holds_ride_taps.flac`.
- **Contract: the `ride` piece** (C's `ride-piece-contract.diff`, applied on main). Piece
  charts may be `drums.ride.*`; I9 checks that a ride chart's events are cymbal hits. The game
  export writes ride maps. It is backward compatible, so the chart format stays m2m-chart 0.1.

## Version 2: the scorecard's choices; the osu! set (2026-12-11)

Track H's scorecard plan (`docs/tracks/H/scorecard.md`) has seven families: timing, closeness
to human charts, difficulty, keyboard playability, musicality, per instrument and cost. Timing
and hard playability faults are gates; each family has a headline. The human answered its four
questions:
- **Closeness headline: F1 at 50 ms, paired by density** ("note choice"). 5, 10 and 20 ms are
  always reported beside it, and timing is guarded by the timing gates.
- **An overall number:** yes, the seven headlines weighted equally to start. It is a summary to
  read, not a decision rule.
- **osu! songs scored with our pipeline: "As many as possible".** Separation runs whenever the
  machine is free, one song at a time under the heavy lock, without starving other tracks.
- **The whole-song chart gets 4 keys:** a 4-lane assignment that moves no time (track C). Then
  keyboard playability and lane closeness score it against osu!mania and StepMania.

**The osu! set** (the human's download with `osu-collect` 0.6.1, every download finished, none
failed): 621 ranked osu!mania 4K beatmapsets, 3.9 GB, without video, moved to
`shared/datasets/osu/`.
- `search-c85b0510`: hip hop, 21 sets.
- `search-496274c1`, `search-5afa1ca5` and `search-ef2f1dac`: 200 sets each of electronic, pop
  and rock, in an order osu-collect did not record.

## Version 2: ridden crashes hold, the ride stays (2026-12-11)

Track E's m2m.ring 0.4.0 names every cymbal hit crash or ride:
- a crash by three of four crash votes, or by its sustain;
- a crash named by sustain alone holds only with two votes;
- a crash's ring ends at the next crash.

Crashes in a run are now found: detected, crash recall in a run 0.23 → 0.87 on B's rock, 0.48 → 1.00
on rock played live, 0.26 → 0.70 on RWC-P. Ride recall stays at least 0.94 on every set. The costs:
- E-GMD's crash precision 0.39, detected (1167 rides against 41 crashes);
- RWC-P's hi-hat holds 1.0 → 1.9 per minute, detected;
- Slakh stays weak (crash recall 0.36, detected).

Track E's report: docs/tracks/E.md, "Version 4".

The human heard Dream On's clip 3 (`ridden_crash/3_crash_holds_ride_taps.flac`: 7 crash long notes
on the cymbal lane, 19 ride taps on the hi-hat lane) and answered **"Yes, make it the default"**.
So:
- **`split` sets `ride_lane`** (split_v1 rule 11, track C). The ride goes on the hi-hat's lane and
  never holds, and a crash's hold does not absorb it. Without it, 0.4.0's default sounded like clip
  2: the crash holds swallowed the ride taps.
- **The contract** has the event field `cymbal` (`crash` | `ride`). I5 allows it only on class
  `cymbal`; I9 requires a `ride` piece chart's events to be named `ride`. The lattice copies each
  hit's name onto its event (E's two diffs, applied).
- **`split_ridden_taps`** keeps the cymbals of before (BENCHMARK.md rule 4): 0.3.1's names, with
  `crash: {sustain_db: null, restrike_db: 5.0}`, and no ride lane. `split_ride_lane` is removed:
  it is now `split`.
- **Split hold metrics** match a drums chart's crash holds to the drum part's rings, not to the
  bass (track H's finding, fixed by E). Tier B truths have no ring ends, so those holds are
  reported as unscored.

## Version 2: the whole-song chart's keys follow the player (2026-12-11)

Track C's version 6 (split_v1 0.11.1, `m2m.keys`, merged) puts the whole-song charts on 4 keys,
as option `keys`, with three lane rules: `contour`, `piece_melody` and `pattern`. Only the keys
differ: no time moves and no note is added.
- **Chords:** a chord's extra keys play sounds the one-lane note already merged.
- **Hard limits** are never broken: a lane gap per tier, nothing on a held lane, `max_keys`.

The contract has the lanes scheme `keys` and how a chord is written (C's diff, FORMAT.md's
`lanes` row).

The human heard the three rules' clips (`ear_check/2026-12-11/whole_song_keys/`) and answered:
"i want them to feel the notes so the playing should match what the human expect. thats why i
think 3 + 4 is good." That is **`pattern`** (even hands, the fewest fast jacks, no anchors),
**tuned by the scores** (track H). So:
- **`pattern` is the 4-key rule.** Track C makes `split` set `keys: {rule: pattern}` once
  BENCHMARK.md rule 1 shows that no ranking key on Tier A moves, or the move is explained.
- **Track H's search tunes it.** It tunes `m2m.keys`'s settings (weights, `max_keys`,
  `chord_share` per tier) toward the human 4K charts of osu!mania and StepMania: lane contour,
  reversals, jacks, anchors, chord share and hand balance against the human band. The target is
  what a player of human charts expects, not the pitch.
- **A change from the search reaches the default** with the scorecard's gates passed and a clip
  for the human.


## Version 2: the first scorecard; held-out crashes; the 4-key target (2026-12-12)

Merged on main: track C's version 7 (the whole-song charts on 4 keys by default, `pattern`;
`split_one_lane` keeps one lane; option `onset_gap_ms`, off), track E's version 5 and track H's
scorecard (`m2m.scorecard`, the human-chart readers and sets, closeness). Contract: Tier H and
the `close_*` keys replace `ref_f1_25ms` (H's diff), and the `part_hold_*` row names the crash
rings' truth (E's diff).

**Rule 1 for 4 keys.** On Tier A every aggregate key of `split` and `split_one_lane` is identical.
A keys chord counts as one onset in every metric (`metrics.one_per_event`). Counted per key,
note precision would have read 0.83 instead of 1.0.

**Ridden crashes, held out.** On 75 songs that m2m.ring 0.4.0's cues never saw (track B's pop,
electronic and rap), no primary key moves against 0.4.0 and no guard loses beyond its interval.
But no gain clears its interval on the default's own hits either:
- pop's crashes in a run named crash: 0.29 → 0.57 [+0.00, +0.68];
- ridden crashes sit in 4 to 7 songs per set;
- rap stays weak.

The human chose **"Keep it, test more"**. So 0.4.0 and `ride_lane` stay in the default, and
track E scores the names on the Clone Hero set: real band recordings with true drum stems, and
the charters' own crash and ride pads.

**The 4-key target: osu!mania 4K.** The human chose it over StepMania. Track H tunes `pattern`'s
settings toward osu!mania 4K's human band per tier and reports StepMania's beside it:
- chord share: 0.02–0.32 at easy, rising to 0.24–0.65 at expert;
- hand balance: 0.92–0.98;
- jacks and anchors.

**The first scorecard** (22 StepMania train songs, and 8 BMS songs for timing on exact keysound
truth) keeps the default's whole-song selection. C's five rules gain closeness at 50 ms (+0.035
to +0.047, clear of zero) but fail two gates:
- **timing:** keysound p95 of 17 to 18 ms against the default's 6 ms;
- **flams:** whole-song `flam_rate` 1.4 against 0.12, and gap violations 6.7 per minute against
  0.24.

So `pulse_lead` stays out of the default until its part times and flams are fixed upstream. The
five rules still tie with each other. The ladder is the clearest gap. With equal weights the
overall number ties every variant (0.86), so it stays a summary: the gates and headlines decide,
as the plan says.

**Coordinator decisions on track H's questions.**
- **Drum flams** (each piece timed on its own band, so one beat's kick and hat land a few ms
  apart): no time moves (invariants 1, 2 and 4).
  - A part's notes at one grid position are one chord. `flam_rate` counts only notes at
    different grid positions, or on one lane.
  - An exporter to another game may snap a chord to one time; that is quantisation inside the
    exporter, with the largest snap reported.
- **BMS:**
  - Timing keys use the keysound attacks, and closeness uses the notes' samples.
  - Single play (5 and 7 keys) is matched for density and tier.
  - 14-key and 9-button charts are reported apart.
  - The 7 charts with tempo tricks stay out.
- **Clone Hero:**
  - The 6 Harmonix-credited songs are kept as their own group, local only like all chart
    downloads.
  - Songs whose own sync is more than 5 ms off are reported with and without at 5 and 10 ms.
  - The vocal chart is paired with our vocal tier of nearest density, like every other pairing.

## Version 2: flams, the onset gap, and the osu! search's winner (2026-12-12)

Merged: track C's version 7, parts 2 and 3; track E's version 6; and track H's deliverable 4.
- C: split_v1 0.12.3, with `onset_gap_ms`, its keep rules and `keys.voices: position`, all off. C also added the `keys` golden package.
- E: the Clone Hero held-out test.
- H: the ladder and 4-key searches.

**Ridden crashes (E, version 6).** On 19 Clone Hero songs (real recordings, the charters' cymbal pads), crashes in a run named crash went 0.52 → 0.91 [+0.00, +0.67]: unproven, with 28 such crashes in 9 songs. All crashes named crash went 0.72 → 0.82, clear of zero, and no guard lost. 0.4.0 stays, as the human decided ("Keep it, test more"). Track E stops: the question has reached the data's limit.

**`flam_rate` reads the exact beat.** Notes at one exact grid position on a chart with lanes are one chord. Under that rule the drums' flams go from 14–28 per 100 notes to 0.02 or less: the selector keeps each kit chord on one beat.

Some pitched notes are left 14 to 35 ms after a note on a beat or an 8th. The lattice snapped them to a 1/48 or 1/64 position. A player meets two notes there, so they stay flams. Reading positions as cells would hide them.

**The onset gap (split_v1 rule 13).**
- **Piano passes rules 1 and 2:** `onset_gap_ms: {piano: 35}`, `onset_gap_keep: confidence`, `onset_gap_same_position: keep`. It wins the Slakh test split with true and separated stems, ties rock, never loses, and its expert flams go to 0. It goes into the default (track C).
- **Guitar:** no gap wins rule 2 on the Slakh test split. Its truth renders strummed chords as separate notes 20 to 35 ms apart, so all-truth F1 cannot judge a gap that writes a strum as one note, as human charts do. Track H decides the guitar on Clone Hero's guitar charts (`close_part_f1_50ms`), with `flam_rate` and Tier B's tight-truth keys as guards.

**The osu! search's winner (H, train songs, every gate passed):**
- whole-song tier targets ×1.25 for easy, normal and hard, with expert kept at 7.5 notes per second;
- `keys.chord_share` 0.17 / 0.32 / 0.43 / 0.45, the middle of osu!mania 4K's band;
- `keys.weights` balance 2.4 and one_hand 1.2.

On 23 osu! songs:
- closeness by name +0.021, clear of zero;
- ladder error −0.078;
- musicality +0.025;
- chord share inside osu!'s band.

StepMania, reported beside, loses a little (−0.010 at 50 ms by density), since the two games disagree. It reaches the default only with the human's ear on four clips (track C cuts them).

**The largest closeness gap left is upstream.** The whole-song expert tier takes nearly every eligible position, yet it has only 0.63× osu!'s onsets. Track C builds a denser eligible pool as an option, judged on the grid.

## Version 2: the osu! winner in the default; guitar and vocal gaps; the denser pool waits for the ear (2026-12-12)

Merged: track C's version 8. It adds piano's onset gap to the default, with `split_no_onset_gap`
keeping the parts of before, and split_v1 0.13.0's denser whole-song pool, off. C also cut the
osu! clips.

**The human heard the osu! winner's clips** (`ear_check/2026-12-12/osu_winner/`, the default
against `win_keys_e7.5`) and answered **"Yes, make it the default"**. Track C puts it in `split`,
with a profile that keeps the 4-key charts of before:
- whole-song tier targets 1.875 / 3.75 / 6.25 / 7.5 notes per second;
- `keys.chord_share` 0.17 / 0.32 / 0.43 / 0.45;
- `keys.weights` balance 2.4 and one_hand 1.2.

**The onset gap per part** (track H's Clone Hero search, 28 train songs; Tier B's tight truth as
the timing guard):
- **Guitar** takes `gap35_confident` (35 ms, the more confident onset staying, one position
  merged):
  - closeness +0.007 [+0.003, +0.012] at 50 ms by density;
  - flams to 0, gap violations 5.4 → 1.0 per minute;
  - no gate lost, and tight-truth F1 at 10 ms wins the Slakh test split at expert.
- **Vocals** take the same setting:
  - closeness ties (+0.007 [−0.001, +0.018]) and wins by name;
  - flams go to 0 and gap violations 5.2 → 0.5 per minute, the human charts' level (0 to 0.18).

  Rule 3 would keep the default on a tie. The coordinator takes the gap on playability, one of
  the seven families: vocal notes under 35 ms apart cannot be sung or played as separate notes.
- **Piano** keeps `keep` (chord tones at one position stay), as it went in.
- `onset_gap_same_position` becomes a per-part setting (track C).

**The denser pool, waiting for the ear.** `mix_parts` puts the parts' onsets on beats and 8ths
into the whole-song pool. Over the winner (`win_mix`), every gate passes on all three sets, the
BMS keysound gate included, and closeness gains at every tolerance:
- osu!: +0.029 to +0.041;
- StepMania: +0.029 to +0.033;
- BMS: +0.025 to +0.028.

Overall rises on all three sets, so it also removes the winner's StepMania loss. 16ths and a
lower confidence floor add flams or keysound misses, and are not proposed. Track C cuts H's
clips 5 to 7, and the human decides.

**`keys.voices: position`** is not proposed: over `win_mix` it adds nothing clear.

## Version 2: the denser whole-song pool in the default (2026-12-12)

The human heard clips 5 to 7 (`ear_check/2026-12-12/osu_pool/`). The first cut buried the clicks
under the loud osu! masters, so they were re-rendered with the music 15 dB down, plus clicks-only
files. The human answered: **"the two experts are amazing, make them as defaults. the hard is
still hard, just with some much needed needed new notes at the start. good job this is good make
it the default"**.

So `split` sets `mix_pool: parts` (split_v1 0.13.0). Each charted part's split-only onsets on
beats and 8ths join the whole-song pool:
- as taps;
- over the part's own floors and onset gap;
- judged on the grid, so a note sounds at its grid position, never at Basic Pitch's time.

The change applies at every tier. On the train songs (track H's `win_mix` against the default of
before), every gate passes on osu!, StepMania and BMS, and closeness gains at 5 to 50 ms on all
three. 16ths and a lower floor stay out: they add flams or keysound misses. A profile keeps the
whole-song pool of before (rule 4). Track H's held-out ranking of the old default, `win` and
`win_mix` runs independently. A clear held-out loss would reopen this.

## Version 2: the human's rock recordings are not benchmarked (2026-12-12)

The human put 18 recordings of the rock shortlist in `./mp3/` (git-ignored). Most of them are
covers:
- karaoke and instrumental re-recordings;
- three 8-bit chiptune covers;
- an orchestral arrangement;
- a rough mix of one song's intro and outro.

The coordinator advised against the `tier_b_user_rock` benchmark, and the human chose "Drop it
for now". The reasons:
- Covers often fail `align.accept` against the GigaMIDI arrangement.
- Aligned truth is good to about 20 ms (0.74 of RWC-P's beats), too coarse for 5 and 10 ms.
- Track H's Clone Hero set already gives human per-instrument charts on real rock recordings.
- It would take about 18 heavy separations during H's held-out ranking.

Track U (its brief, `aae50d0`) was removed before it changed anything. The recordings stay only
in `./mp3/`. `shared/datasets/user_songs/rock/pairs.json` keeps the file-to-shortlist pairing (16
by title, 2 by hand).

The builder has a known gap: `m2m.tier_b_user_rock` refuses recordings that are not 44.1 kHz,
because `tier_b_gigamidi.render` is fixed at its `SR`. All 18 recordings are 48 kHz. Stage 0 and
the pipeline keep a recording's own rate, so only the builder is affected. Fix it without
resampling the canonical audio if this set is ever built.

## Version 2: the held-out ranking; the denser pool waits for a fix (2026-12-12)

Track H ranked the frozen candidates on the held-out songs (docs/tracks/H.md, deliverable 5,
part 2; merged `ed15487`): osu!mania 4K 18, StepMania 11, BMS 19, and Clone Hero's 12 for the
gaps.

- **`win`, the default since `96edd97`, holds.**
  - osu!: overall +0.010 and by name +0.011, both clear.
  - BMS: +0.006 at every tolerance.
  - StepMania: −0.008 to −0.009, as on train.
  - No gate is lost.
- **`win_mix`, the denser pool, loses the BMS keysound gate.**
  - Precision at 10 ms: −0.005 [−0.010, −0.000]. At 20 and 50 ms: −0.004. These are added notes
    far from any keysound, mostly in easy and normal.
  - Closeness gains are large: osu! +0.023 to +0.052, BMS +0.023 to +0.046, StepMania ties.
  - `split_mix_floor03` was refused for the same loss on train.

  The coordinator put it back to the human, as the earlier entry promised. The human chose
  **"Fix first, then merge"**.
  - The default keeps the pool off. Track C's version 10 (the pool in `split`) is not merged.
  - Track C (C28) will:
    - find the stray pool notes on train songs only;
    - add the knobs they call for (no tier restriction);
    - choose a candidate on train that keeps BMS keysound precision within 0.001 at 10, 20 and
      50 ms and loses no gate.
  - Track H runs the held-out second look and reports it as one.
  - The pool goes in only if the gate holds there. New clips only if it sounds different from
    clips 5 to 7.
- **The gaps on Clone Hero's held-out songs:**
  - Guitar holds: precision at 50 ms +0.020 (clear); flams 3.5 → 0 per 100; nothing lost at 5 or
    10 ms.
  - Vocals tie at 50 ms and win by name, but `confidence` loses 0.010 at 5 ms on the in-sync
    songs (edge of clear).
  - Coordinator's decision: `onset_gap_keep` becomes per part, with vocals on `first` + `merge`
    and piano and guitar on `confidence`. On train it gave +0.006 at 50 ms and +0.005 by name
    (clear), flams 0, and 5 and 10 ms unchanged.

## Version 2: the trimmed pool goes in; clip 5 to be restored; fresh held-out sets (2026-12-12)

- **Track C's diagnosis** (C.md, version 11). The pool's stray notes are bass and vocal 8ths,
  from spurious onsets in a few songs; confidence and tier do not explain them. Knobs (split_v1
  0.13.2): `mix_pool_divisors` and `onset_gap_keep` per part. Vocals keep the first onset of a
  close group.
- **Track H's second look** (H.md, H11), by the rule fixed in advance:
  - `mix_b_beats` (bass on beats only) loses no gate held out;
  - closeness at 50 ms: osu! +0.044, BMS +0.038 (both clear), StepMania +0.002;
  - overall gains on all three sets;
  - the BMS keysound gate passes by 0.0002, but easy and normal still lose 0.005 to 0.006 at
    10 ms per tier, mostly in one song.
- **The human's answers:**
  - "All tiers now, trim later": the trimmed pool goes into `split` at every tier (C30, part 1).
  - On clip 5: "yea seconds 4 - 8 have noticabbly less notes. Fix it but dont comprimise the
    others." The trimmed chart still has far more notes in that window than the default before
    it (85 positions against 56, and 93 heard), so it goes in now. Track C designs the fix on
    train (C30, part 2):
    - a rule that keeps real off-beat part onsets, for example with support from the full mix's
      lattice;
    - easy and normal kept within 0.001 of the keysound precision per tier;
    - clips 6 and 7 keep every approved position.

    The fix goes in after the human's ear and a confirmatory look at fresh held-out songs.
- **The held-out songs have been looked at twice, so they join train.**
  - For the next confirmatory look, H sized fresh sets from the songs' own spread (80 % power):
    osu! 40, BMS 60, StepMania 30, Clone Hero 30.
  - Track H fetches BMS, StepMania and Clone Hero within each source's terms (H12); osu! is the
    human's to download.
  - Nobody looks at the fresh songs before that run.
  - H's advice is noted for the next gate: a margin fixed in advance, so the gate measures size,
    not the number of songs.

## Version 2: the confirmatory run's rule, margins and fresh songs (2026-12-13)

Fixed before any fresh held-out result was read.

- **The candidate:** `split_pool_sparse` (C.md, version 13). The human approved it by ear and
  chose its settings:
  - on clip 5: "Yes, it's back";
  - on easy and normal: "Stricter: no stray notes" (floors: easy 0.9, normal 0.8).
- **The rule:** it goes into the default if no gate is lost by its margin on any fresh
  held-out set. A gate is lost when the 95 % paired interval's bound (candidate minus default,
  seed 0) passes its margin.
  - Closeness at 5, 10, 20 and 50 ms, the headlines, and BMS keysound precision per tier are
    reported, not gated.
  - If a gate is lost, the decision goes back to the human.
- **The margins** (`scripts/track_h/margins_h13.json`). Track H proposed them from train spread
  only, and the coordinator approved them unchanged:

  | gate | margin |
  |---|---|
  | BMS keysound precision at 10 ms | lower bound ≥ −0.005 (the coordinator's) |
  | flam rate, per 100 notes | upper bound ≤ +0.1 |
  | gap violations a minute | upper bound ≤ +0.25 |
  | hard limits, share of tiers clean | lower bound ≥ 0 |
  | tier order, share of songs | lower bound ≥ −0.10 |
  | BMS keysound timing p95 | upper bound ≤ +1.0 ms |

  A gate's margin is a statement about size, not about the number of songs (track H, H11).
- **The fresh held-out sets** (H.md, H13; the human's downloads, extracted by the coordinator):
  - **Clone Hero:** 30.
  - **StepMania:** 33, from the pack "#1 Extra-Terrestrial Secret Training Box".
  - **BMS:** 60, from BOFXV, one song per team. One team's readme forbids use outside BMS, so
    its songs are out.
  - **osu!mania 4K:** 12. 74 of the human's 100 sets were already held. The human chose "Go
    with 12": with 12 songs, one song out of tier order fails that gate, and the decision then
    comes back to the human.
  - The 5 OpenTaiko songs are deleted (all rights reserved outside OpenTaiko).
- **The StepMania MP3 reader** (H13, question 1), coordinator's decision: option (a).
  - StepMania 5 decodes an MP3 with its CBR "Info" header frame as 1152 samples of silence,
    and never trims LAME's encoder delay; ffmpeg does both. So a StepMania chart over an MP3 is
    timed as StepMania decodes it.
  - The rule per file comes from StepMania's source (`RageSoundReader_MP3`), not from fitting
    songs. The pack's human notes measured +50.6 ms late before it; 30 of 33 songs fall within
    6 ms of the prediction (H13 said 31; corrected in H14: the other three are at −17.0,
    −13.9 and +17.3 ms and stay as they are). After the fix the pack's median lag is +0.05 ms.
  - No train song is affected: all are Opus. The 33 songs are rebuilt, still held out.

## Version 2: the confirmatory run: `split_pool_sparse` goes into the default (2026-12-13)

Track H ran the fixed rule (H.md, H14; tables `shared/results/H/h14_confirm.md`) on the fresh
held-out songs: Clone Hero 30, StepMania 33 (rebuilt with the MP3 reader rule), BMS 60 and
osu!mania 4K 12. **No gate is lost by its margin on any set, so `split_pool_sparse` goes into
the default**, as the human approved by ear.

- **Gates.** None comes near its margin.
  - BMS keysound precision at 10 ms: +0.003 [+0.001, +0.005].
  - BMS keysound timing p95: −0.21 ms.
  - Flam rate falls or holds on every set. Tier order holds or gains.
- **Closeness, reported:**
  - osu!: +0.002 to +0.003 at 5 to 50 ms (intervals touch zero).
  - StepMania: +0.002 at 50 ms (clear), +0.000 at 5 to 20 ms.
  - BMS: −0.001 to 0.000 (not clear).
  - Clone Hero: unchanged (only the whole-song charts change).
- **BMS keysound precision per tier:** easy and normal gain +0.004 to +0.009 at 10, 20 and
  50 ms, the tiers that lost in H11. Hard and expert lose 0.001 to 0.002.
- **The cost the human chose** ("Stricter: no stray notes"): the musicality headline falls on
  BMS (−0.010) and osu! (−0.022), from longer loud stretches without notes in easy (+0.4 s on
  average) and normal (+0.1 to +0.4 s). Hard and expert are unchanged.
- The fresh songs have now been looked at once.
- Track C puts the settings into `split` (C31), with a profile keeping today's default (rule 4).

## Version 2: the beat level's confirmatory rule (2026-12-16)

Track O (docs/tracks/O.md) makes the tempo stage choose the beat level: `tempo.beat_this`
0.5.0, `m2m.tempofit` step 4b.
- **The rule:** a tracker tempo under 95 BPM is doubled when all four tests hold: the beat
  logit at the half-beats, hi-hat onsets at the quarter-beats, onset density, and the tempo
  itself.
- **Doubling:** every measured beat keeps its sample, and a new beat falls exactly halfway, as
  `--double-tempo` does. Calibration is unchanged.
- **The evidence before the confirmatory run:**
  - Tier A: every gate holds, and `tier_a_808` goes from fail to pass (6 → 10 items).
  - Tier H train: 5 fixed and 0 broken.
  - Tier B mixes: 2 fixed and 1 broken.
  - user song 1's charts equal the old `--double-tempo`'s.
  - The known weakness: solo voice. Sibilance reads as hats, and 2 of 40 a cappella items
    break.

**The confirmatory rule, fixed before track F's pool A is opened:**
- **Data:** pool A (StepMania 40, BMS 70 from G2R2018, osu! 78), from F's tempo-only runs.
  Each fit is replayed with `level_rule: off` (before) and with the default (after), at
  commit `bffb739`. Nothing is tuned after pool A is opened.
- **Category:** the level against the charter's main BPM (within 4 %): same, charter double,
  charter half or other. osu! is aggregated only.
- **Pass:** pooled over pool A, both must hold:
  - the songs broken (moved away from "same") are no more than the songs fixed;
  - **at most 3 songs are broken** (about 1.6 % of 188).

  Each set and tempo band is reported. If fewer than 3 songs are doubled, the result is
  reported as low-information, but the two conditions still decide.
- **If it fails,** the coordinator takes it to the human.
- **Not gated, reported later:** when F's pool A full runs are cached, the scorecard of the
  doubled songs' charts, default against `level_off`.

## Version 2: the beat level goes into the default (2026-12-16)

Track O's confirmatory run on track F's pool A **passes** the rule fixed in `692cdbc`
(docs/tracks/O.md, "Confirmatory run"):
- 188 songs; the rule doubles 3;
- **2 fixed and 1 broken**, so broken ≤ fixed and broken ≤ 3;
- no song read above 95 BPM moves.

The broken song is a BMS chart under 100 BPM, read at the charter's level and doubled.

So `tempo.beat_this` 0.5.0 (`m2m.tempofit` step 4b) is in the default:
- A song read under 95 BPM is doubled when the tracker's half-beats and the hats agree.
  `m2m run` says so and points to `--half-tempo`.
- `tier_a_808` now passes every Tier A gate, so every Tier A set passes for the default.
- The user's `user song 1` is charted at 150 BPM, as `--double-tempo` gave before.
- The profile `level_off` keeps the tracker's level.
- The version bump recomputes each cached tempo stage, and the stages after it, once.
  Separation is reused.

**Open, not acted on:**
- solo voice (sibilance reads as hats; a mix never reaches the tempo stage without drums or
  music);
- charter doubles read at 95–140 BPM, where the charters' convention and Tier B's truth
  conflict;
- charter halves (the rule never halves).

The rule is cautious: of 13 pool A songs read under 95 BPM, the charters double 10, and the rule
doubles 3. Reported later, not gated: the doubled songs' charts against `level_off` once F's
pool A full runs are cached.

## Version 2: version 1 acceptance re-checked (2026-12-16, `a7f548d`)

Track A re-checked `handoff.md`'s nine acceptance items against today's default
(docs/tracks/A.md; results under `shared/results/A/`). **All nine pass**, with these gaps stated:
- `permissive_only` cannot reach the default's drum timing.
- Some weights are unverified or non-commercial, which is fine for the human's private game and
  recorded in provenance.

Since the beat level (track O), every Tier A set passes, `tier_a_808` included. A second run is
byte-identical apart from the timestamp. check.sh passes.

The Phase 2 facts still hold for today's default (A.md, section 5):
- **Separation precedes timing for drums.** On `tier_b_egmd_mix` (32 songs), default minus
  `no_separation`: F1 at 5 ms +0.077 to +0.114, at 10 ms +0.013 to +0.041, ties at 20 and
  50 ms and p95. That is a larger lead than Phase 2's. With tight drum truth, the default leads
  at 5 ms on 9 of 10 Tier B sets.
- **Pitched notes are now eligible.** This replaces "no pitched-note backend is yet eligible".
  - Bass passes the per-instrument Tier A gate on all four sets.
  - Guitar, piano and vocals ship ungated, as rule 1 allows.
  - The default's split-only pitched notes score 0.466 / 0.647 / 0.656 / 0.663 at 5 / 10 / 20 /
    50 ms (p95 7.5 ms), against Phase 2's `modular_full` at 0.147 / 0.522 / 0.642 / 0.656.
- **The winners per stage** (the default `split`):
  - stems: `bs_roformer_sw`;
  - tempo: `beat_this` 0.5.0 with the beat-level rule;
  - events: `adtof_mix` for drums, and split-only `bp_attack` and `vocal_bp_periodic`;
  - lattice: `stem_band` drum timing, `lattice.bass808` 0.5.0, `lattice.ring` 0.4.0;
  - structure: `bars_selfsim` 0.4.1;
  - selection: `split_v1` 0.14.0, with the whole song on `heuristic_v1` 1.5.0, osu! targets,
    4-key `pattern` lanes and the trimmed parts pool.

  A.md, section 5(b), has the table with where each was decided.
- **Modular against end to end:** still better on every measure, at lower cost.
  - On the same 12 items, F1 at 10 ms: 0.747 / 0.705 against `e2e_reference`'s 0.612 / 0.495.
  - Timing p95: 1.44 / 1.18 ms against 8.73 / 10.31 ms.
  - Gates pass where the reference fails.
  - Density error rose against Phase 2 (0.145 → 0.192 on the songs) because the osu! winner's
    easy-to-hard targets are 1.25 times higher than these short synthetic songs fill. It is
    still under half the reference's.

Track A's proposals:
- **P2 applied:** `bench/BENCHMARK.md`'s `dsp_only` row no longer names HPSS, which the profile
  never had.
- **P5 applied:** `handoff.md` gives Mapperatorinator's code licence as MIT.
- **P4 (latent): fixed by track A.** `bench.profile_license_class` will cover the lattice's
  backends and ffmpeg. No class is wrong today.
- **P3 declined.** `no_separation` keeps its own selection, because it is a benched baseline
  (rule 4). Only its event metrics compare with the default's; its chart metrics do not.

## Version 2: next, easy and normal's musicality; pool A for its confirmatory look (2026-12-16)

The human: "fix the easy and normal musicality first". Track C (brief `tracks/C-easy-normal.md`)
closes the loud gaps that the strict floors left in easy and normal (H14: musicality BMS −0.010,
osu! −0.022), within these limits:
- easy and normal's keysound precision stays within 0.001 per tier;
- hard and expert stay note for note;
- the approved clips 5 to 7 are unchanged.

It tunes on train and `seen_once`.

**Its confirmatory look is pool A, not pool B.**
- Pool A's charts have not been read: track O compared only its tempo with the charters' BPM,
  which tells nothing about selection.
- Pool A's full runs are already running (track F, about a day).
- Pool B stays untouched for the next chart decision after this one.
- The rule is fixed here before the run. The human judges clips first.

## Version 2: the easy and normal fill's confirmatory rule (2026-12-16)

Track C's candidate is `split_pool_fill` (C.md, version 15; split_v1 0.15.1, heuristic_v1
1.6.1, frozen at `00220e8`).
- **What it does:** after the holds, easy and normal take the tier above's positions in loud
  stretches longer than 1.0 s (easy) and 0.75 s (normal).
- **Which positions qualify:** a position only the parts offer must be on a beat, at least 0.65
  confident, and measured within 6 ms of its grid time.
- **On train and `seen_once`:**
  - no gate is lost;
  - easy and normal's BMS keysound precision at 10 ms stays within 0.001;
  - hard and expert are note for note the default's, and the approved clips 5 to 7 are
    sample-identical;
  - osu!'s musicality headline: +0.045 on train, +0.007 on `seen_once`;
  - BMS and StepMania: no clear gain. Their loss follows normal's gaps, which only the stray
    notes the floors keep out could fill.
  - Easy gets denser: +0.11 to +0.20 onsets a second.

**The confirmatory rule, fixed before pool A is opened**, as track C proposed:
- **Order:** the human hears the clips first
  (`shared/cache/ear_check/2026-12-16/easy_normal_fill/`). Pool A is read only after the
  human's approval and after track F's runs are cached.
- **Data and tools:** pool A (BMS 70, osu! 78, StepMania 40). Track H's scorecard with `--pool A
  --spec shared/results/C/search_specs/c32_candidate.json --no-parts --families
  timing,closeness,difficulty,playability,musicality`, then `search_table.py confirm --margins
  scripts/track_h/margins_h13.json`. Nothing is tuned after pool A is opened.

**Pass if all of these hold:**
1. **Identity, read first:** on every pool A song, hard and expert and every part chart equal
   the default's note for note. One difference fails.
2. **H13's six gates,** with their margins unchanged, on every set.
3. **Stray notes:** BMS keysound precision at 10 ms, easy and normal each, has its paired
   lower bound at or above −0.005. The point estimates are reported against the brief's 0.001.
4. **The gain:** osu!'s musicality headline has its paired 95 % lower bound above 0. BMS and
   StepMania lose nothing (lower bound at or above −0.005).
5. **Reported, not gated:** the ladder, easy's onset ratio, the difficulty headline, and
   `coverage_gap_s` per tier.

If any condition fails, the decision goes back to the human.

**The human's ear** (2026-12-16, clips in `shared/cache/ear_check/2026-12-16/easy_normal_fill/`):
- **Clip 1** (easy, guitar): "Yes, on the music".
- **Clip 2** (easy, drums, 3 beats filling a 1 s hole): "Good for easy".
- **Clip 3** (normal, bass): "Some feel stray because you cant really tell the bass in this.
  Maybe when merged this will be better." The bass is hard to hear under the mix, so this is
  not a rejection. Track C renders clip 3 over the bass stem alone, for a later listen; it does
  not block the run.
- **Overall:** "Yes, go ahead". The confirmatory run on pool A proceeds by the rule above once
  track F's runs are cached.

## Publishing: a Nix package, the docs, hardened specs, MIT (2026-12-16)

The human: "package this in nix. Provide a usage for which an Agent or human can learn how to
use it, a readme.md and then push it to https://github.com/stdcout1/m2m.git", and "provide a
hardended spec of the format. ensure the format has a version number in case we want to
change it". Push it once the current work is clear.

**The work** is track N's (brief `tracks/N-nix-package.md`):
- the flake's `m2m` package and app;
- an idempotent `m2m setup` for the heavy backends' environments and weights, which stay out
  of the Nix closure;
- `README.md` and `docs/USAGE.md`;
- both formats hardened, with their versioning rules stated first.

**The rules for publishing:**
- The code's licence is **MIT**, the human's choice.
- Model weights are not in the repository. `m2m setup` fetches them, each under its own licence,
  and prints it. ADTOF's weights are CC-BY-NC-SA-4.0.
- The coordinator's audit of 2026-12-16 found none of these in the tree or the history (567
  commits): no audio, chart, archive or weight file, no token or private key, and no osu! map
  content.
- Only the coordinator pushes: `main`, after track C's confirmatory run is settled and track
  N is merged, with the audit repeated.

**The Nix package's Python dependencies** (track N's question; the coordinator's decision):
**uv2nix from `uv.lock`**, with PyPI's binary wheels on nixpkgs' cached `python311`.
- nixpkgs' `python311Packages` are not in the binary cache, so every user would compile 72
  derivations.
- nixpkgs' cached `python3` is 3.14, against `requires-python <3.12`.
- uv2nix compiles nothing and uses the checkout's own versions, so a packaged run can equal the
  checkout's byte for byte (invariant 5).

**History and privacy** (the human's choice, 2026-12-17): **the full history goes up, with the
current files cleaned.**
- In every tracked file, the human's own songs are named neutrally ("user song 1", …), and
  third parties' email addresses copied from papers and dataset pages are removed.
- Old commits keep them, as they keep the author's name and address, so commit ids cited in
  the docs still resolve.
- Track N does the cleaning. The coordinator greps main again before the push, and no new text
  may name the human's songs.

## Version 2: the easy and normal fill fails its confirmatory run; opt-in for now (2026-12-17)

Track C ran the fixed rule (`52cc3b8`) on pool A (C.md, version 15; frozen code `00220e8`,
run at `434e448`, which differs only in C.md; rebased as `eb72f1b`).
- **Result: it fails condition 3.** BMS easy keysound precision at 10 ms: −0.0032 [−0.0060,
  −0.0009], below the −0.005 bound.
- **Everything else passes:**
  - normal: −0.0016 [−0.0027, −0.0006];
  - identity on all 188 songs;
  - H13's six gates;
  - osu!'s musicality headline: +0.045 [+0.035, +0.055].
- **Where the losses come from:** on pool A, one added normal onset in five misses a keysound by
  more than 10 ms, and three BMS songs carry half of easy's loss. Pool A's charts have now been
  read once.

**The human's choice: "Opt-in, push, retry stricter".**
- `split_pool_fill` merges as an opt-in profile, and `split` (the default) is unchanged.
- The GitHub push goes ahead now.
- Track C tries a stricter fill next:
  - It tunes on train, `seen_once` and pool A, which has now been read once.
  - Its confirmatory rule is fixed before **pool B**, the last fresh set, is opened. Pool B is
    the next chart decision, and its full runs come first (track F).

## Published (2026-12-17)

`main` was pushed to https://github.com/stdcout1/m2m.git at `f964821`, after these checks:
- **check.sh:** rc 0, 912 passed.
- **Audit of the tree and the whole history:** no audio, chart, archive or weight file, no
  secret, and no osu! map content.
- **Names:** no user song is named in a tracked file.
- **Addresses:** the only one left is ppy's, which the MIT notice in
  `scorecard/difficulty.py` requires.

**Tags pushed:**
- **111 `cited/<id>` tags** keep the commits these docs cite, which rebases left off `main`.
  Their contents were audited the same way.
- The 4 existing `split-provenance-*` tags.

From now on, the coordinator pushes `main` after each merge whose check.sh passes.

## Version 2: the stricter fill's confirmatory rule, fixed before pool B is opened (2026-12-17)

Track C's candidate is `split_pool_fill_lattice` (C.md, version 16; split_v1 0.15.2,
heuristic_v1 1.7.0; frozen at `1e17fdd`).
- **What it does:** `split_pool_fill` with `parts: false` and `slot_residual_ms: 6`. Easy and
  normal fill their long loud stretches only at lattice positions (drums, in practice) that the
  tier above holds, with an event measured within 6 ms of the grid.
- **Where the first fill lost:** on pool A, the misses came from positions only the parts offer:
  29 of the 30 far misses, often vocal onsets inside long background samples.
- **On train, `seen_once` and pool A:**
  - BMS easy and normal precision at 10 ms: −0.0001 to +0.0003 (lower bounds −0.0009 or above);
  - no gate lost;
  - hard, expert and every part chart note for note the default's on all 437 songs;
  - osu!'s musicality headline: +0.033, +0.007 and +0.034 (the first fill: +0.045);
  - easy's longest loud gap: −0.08 to −0.40 s. Normal barely fills.
- **The clips:** its added notes are a subset of the approved fill's in clips 1 to 3. Clip 2 is
  unchanged. Clips 1 and 3 gain nothing, because their added notes were parts-only. So no new
  clips are needed.

**The rule, as track C proposed it:**
- **Data:** pool B (BMS 69, osu! 77, StepMania 40), from track F's full runs in `work_b_*`;
  replays only.
- **Tools:** track H's scorecard with `--split heldout --pool B --spec
  shared/results/C/search_specs/c33_candidate.json --no-parts --families
  timing,closeness,difficulty,playability,musicality`, then `search_table.py confirm --margins
  scripts/track_h/margins_h13.json`.
- **Nothing is tuned after pool B is opened.**

**Pass if all of these hold:**
1. **Identity, read first:** hard, expert and every part chart equal the default's on every pool
   B song.
2. **H13's six gates,** with their margins unchanged, on every set.
3. **Stray notes:** BMS precision at 10 ms, easy and normal each, has its point estimate at or
   above −0.001 and its paired lower bound at or above −0.003. The first fill fails both on
   pool A.
4. **The gain:** osu!'s musicality headline has its lower bound above 0. BMS and StepMania lose
   nothing (lower bound at or above −0.005).
5. **Reported, not gated:** the ladder, the difficulty headline, `coverage_gap_s` per tier, and
   precision at 5, 20 and 50 ms.

If it passes, `split_pool_fill_lattice`'s settings go into `split`. If it fails, it goes back to
the human. Pool B is the last fresh set.

## Version 2: the stricter fill passes on pool B and goes into the default (2026-12-18)

Track C's confirmatory run on pool B **passes** the rule fixed in `6dc5ba2` (C.md, version 16,
"Pool B"; run at `9d43364`, which differs from the frozen `1e17fdd` only in C.md):
1. **Identity:** hard, expert and every part chart are unchanged on all 186 songs.
2. **H13's six gates:** none lost on any set. osu!'s tier order rises: +0.091 [+0.026,
   +0.156].
3. **BMS precision at 10 ms:** easy +0.0002 [−0.0003, +0.0006], normal +0.0000.
4. **Musicality:** osu!'s headline +0.024 [+0.017, +0.032]; BMS and StepMania +0.000.

Easy's longest loud gap falls 0.17 to 0.27 s, and easy gains 0.08 to 0.12 onsets a second.
Normal barely changes.

**So `split`, the default, takes the fill** (split_v1 0.15.2, heuristic_v1 1.7.0):
- **The fill:** after the holds, easy (stretches over 1.0 s) and normal (over 0.75 s) take a
  position the tier above holds, at lattice positions only, with an event within 6 ms of the
  grid.
- **The profiles:** `split_no_fill` keeps the charts of before (rule 4), and `split_pool_fill`
  (the first fill) stays opt-in.
- **Checked on all 623 tuning and held-out songs:**
  - the new default equals the screened candidate, and `split_no_fill` the old default, on every
    chart;
  - only whole-song easy and normal change;
  - the approved clips 5 to 7 replay sample for sample.
- **The clips:** the human's clip 2 (easy drums) is in. The guitar and bass fills of clips 1
  and 3 are not, because they were positions only the parts offer.

**No fresh held-out set is left.** Pool B has now been read, so a further change to the charts
needs new fresh songs to confirm it. The tags `cited/1e17fdd`, `cited/9d43364` and
`cited/06fb340` keep the commits cited here, which the rebase left off main.

**The beat level's doubled songs, reported** (2026-12-18; F.md, "The beat level's doubled
songs"; not gated):
- **The songs:** pool A's 3 doubled songs (2 BMS, 1 osu!), default against `level_off` at main.
- **Timing:** every old beat keeps its time, and the lattice holds the same events.
- **Easy and normal** gain 8th notes of the doubled beat, and normal roughly doubles: 123 → 254,
  24 → 46, 89 → 170.
- **Hard and expert** keep their notes in the dense song and nearly double in the two sparse
  ones.

This is the mechanism already seen on user song 1. Nothing changes.

## Open items to decide (2026-12-19)

Everything below is open and waits for the human. Each item says where its evidence is, what can
be decided, and what it would cost. Nothing here is in progress.

### Charts and selection
1. **New fresh held-out songs.** Pools A and B are both spent (C32, C33), so any further change
   to how charts are built cannot be confirmed.
   - Decide whether to download a new batch, and how big. Track H sized one from the songs' own
     spread (80 % power): osu! 40, BMS 60, StepMania 30, Clone Hero 30. Or freeze the charts as
     they are.
2. **Normal's long loud gaps.** The strict floors' gaps in normal stay open (C.md, version 16).
   Only the weak or late part onsets the floors keep out could fill them.
   - Decide whether to accept a few stray notes in normal for fuller coverage, or keep it as is.
3. **Easy's density.** Easy was already above the human easy charts on BMS (onset ratio about
   1.0 to 1.4) and StepMania (about 2.0), and the fill adds 0.06 to 0.12 onsets a second.
   - Untried option: a fill that drops the tier's weakest note for each one it adds.
4. **The guitar and bass fills the human liked** (clips 1 and 3 of 2026-12-16) are not in the
   default. They were positions only the parts offer, the kind that made the stray notes.
   - Option: let a parts-only position in when two parts agree, or when the lattice confirms
     it. It would need item 1's fresh songs.
5. **Drum positions whose BMS keysounds sit 13 to 18 ms away** pass every check. No measured
   quantity tells them apart (C.md, version 16, "Open"). This is reported, with nothing to
   decide unless it shows up by ear.

### Tempo (docs/tracks/O.md, "Open questions")
6. **Solo voice doubled wrongly.** Sibilance reads as hats. Possible cures, neither tried:
   - measure the hat band on the drum stem;
   - require hats at the quarter-beats rather than noise.

   Either needs a new confirmatory set (item 1). A mix without drums still reaches the tempo
   stage as a mix.
7. **Charter doubles read at 95 to 140 BPM.** The charters chart these songs at double speed,
   but Tier B's truth keeps the slower level.
   - Decide which convention the game wants: the charters' or the beat as measured.
8. **Halving.** The rule never halves. 6 Tier H train songs and 19 Tier B items (6 of them rock)
   are read faster than the charters or the truth.

### Vocals (docs/tracks/V.md, sections 8 and 9)
9. **No vocal timing gate.** Voice-only p99 is 32.4 ms; the tail is legato and scooped notes.
   Vocal events also feed the lattice's bar-feel vote and the selector's song span, so a vocal
   change moves other parts a little. Fixing those couplings is open.
10. **Ranking vocals on RWC-P's F0 truth,** which is known to about 5 ms while rule 2 asks for 3
    (SPLIT.md, decision 8). This is still the human's call.
11. **More vocal truth:** dataset applications (MedleyDB, Opencpop and others) and a tapping
    audition.

### Drums, holds and rings
12. **Synth basses fail the 808 hold test** as bass guitars do, so they get no holds. Should
    they hold?
13. **Ridden crashes:** the evidence is thin (28 crashes in a run, in 9 Clone Hero songs).
    - The 8 Clone Hero songs dropped as "green not on accents" are the lead: listen to them.
    - `part_hold_end_within_*` is not implemented.
    - The `tier_a_ring` calibration (+87.3 ms) is unstable.

### Game export (docs/tracks/G.md)
14. **Pitch lines.**
    - The pitch-line ear check (RWC_P048) is still unheard. Its clip was a cache, deleted on
      2026-12-19, so render it again with `m2m audition PKG --pitch vocals`.
    - The lines follow the whole vocal stem, backing vocals included.
    - The voicing gate was chosen on RWC-P only.
    - `preview.html` draws no pitch lines or band slots.

### Formats and benchmark
15. **Dataset writers still write `m2m-chart/0.1`:** `m2m synth` and the Tier B and Tier H truth
    builders.
    - Switching them to 1.0 changes the items' hashes and breaks the leaderboard's identical
      item lists. Decide when: for example, at the next Tier A version.
16. **20 BabySlakh truth files** have no `audio`, `sync_convention` or `provenance`, so they fail
    the chart spec (0.1 and 1.0 alike). Fix them, or mark the set as truth-only.
17. **Benchmark protocol:** the timing primary carries no bootstrap interval, and
    `scripts/phase2_compare.py`'s subset scoring is not folded into the result files. Both have
    been open since Phase 2.

### Licences
18. **Non-commercial parts of the default:**
    - ADTOF's weights (CC-BY-NC-SA-4.0) and diffq (CC-BY-NC-4.0), which the separator imports;
    - unverified weights (`bs_roformer_sw`, Beat This!'s checkpoint).

    `permissive_only` cannot reach the default's drum timing. This matters only if m2m is ever
    used commercially or redistributed with the models: decide whether to fund a permissive
    path.

### Environment (see AGENT.md, "Development environment: expect a change")
19. **What moves to the new environment.** Settled on 2026-12-19: the human moves the whole
    project, `shared/` included, to their desktop through their own server. See "Cleanup before
    the move", below.
20. **Agent configuration.** Resolved. Use the host's Herdr installation for track workspaces.
    The project no longer installs an agent or status hooks. Start agents manually.
21. **Disk:** settled on 2026-12-19: every cache was deleted (see "Cleanup before the move",
    below).

## Handover: agent-neutral instructions, a new environment (2026-12-19)

The human: "convert any CLAUDE.md to AGENT.md and any respository claude skills to generic
reporsitory skills", and "Im changing development enviorments so add a note to the future
agents to excpect that".
- **`CLAUDE.md` is now `AGENT.md`,** and every reference follows it.
  - `AGENTS.md` is a link to it, the name most agent CLIs look for.
  - Two new sections: "Development environment: expect a change", and "Working notes" (the
    coordinator's lessons, which would otherwise stay in its private notes).
- **The one repository skill,** `hf-cli`, lives in `.agents/skills/` (generic `SKILL.md`), and is
  now tracked. The Claude-only link `.claude/skills/` is removed. `.claude/settings.json` (the
  workmux hooks) stays: other agents ignore it (open item 20).
- **Cache keys:** the comment change moves the select and structure code hashes once, a few
  seconds per song.
- **The stale helper worktree** (`.claude/worktrees/agent-…`, 2026-12-10, fully merged) is
  removed.
- **A copy of the repository** goes to the human's server: a clone with the history and tags,
  without `shared/`. The open questions are "Open items to decide", above.

## Cleanup before the move (2026-12-19)

The human: "i want everything" on the new desktop, "clean up the repo first from reduntant zips
and files", "also delete the videos, we dont need them. and old artificats for things i tested
in the past". On the cache, they chose "Everything in shared/cache".
- **All of `shared/cache` is deleted** (82 GB): every track's and phase's work dirs, the held-out
  pools' full runs (`track_f/work_*`, `work_b_*`), the ear-check clips and the separator's
  leftovers. Only the empty `heavy.lock` remains.
  - Every number in the reports stays in `shared/results` and in the tracks' reports. Rerunning
    anything separates its songs again: hours of CPU per set.
  - 17 scorecard tests now skip until track H's StepMania work dirs are rebuilt.
- **Archives already unpacked, byte for byte (size and CRC-32 of every member):**
  - the human's BMS and StepMania downloads (`asked_items/`, 28 GB);
  - `RWC-P.zip`, `VocalSet11.zip` and `vocadito.zip` (only their macOS metadata was never
    unpacked);
  - the OutFox Serenity pack.

  The nested archives inside the BMS packs, never unpacked, are kept. So are the osu! archives:
  m2m reads `.osz` files directly.
- **Duplicates:** 78 osu! archives in `search-*`, byte-identical to files in
  `shared/datasets/osu`. The 2 that are not identical are kept.
- **Videos:** the background videos of the BMS and StepMania packs (306 files, 10.8 GB), each
  confirmed to hold a video stream. m2m never reads them. The Harmonix `.webm` files are audio
  and stay.
- **Left:** `shared/` is 81 GB (datasets 69, models 6, backend environments 5.2, results 1.5).

## Whole-song charts: `split_wide_pool` goes into the default (2026-12-23)

The human approved it after the check in `docs/accuracy.md`. Whole-song charts only; the part
charts do not change. `split` gives the charts of before.
- F1 at 20 ms on `seen_once`: BMS +0.023, StepMania +0.028, osu!mania 4K +0.014. No scorecard gate
  is lost.
- Tier A (commit 594c867): every gate passes, timing p99 2.17 ms.
- `seen_once` is spent for this choice. osu!'s `tier_order_ok` there fell on 2 of 12 songs.

## Whole-song charts: `learned_select` goes into the default (2026-12-23)

The human, after hearing old and new clips of user song 1: "yes the pace is better too"; on
publishing the weights: "yes". Whole-song charts only; the part charts do not change.
`split_wide_pool` gives the charts of before. docs/tracks/learned_select.md has the method.
- **Sealed test, run once, rule fixed first:** mean onset F1 at 20 ms +0.071 over
  `split_wide_pool` on 195 songs (BMS +0.079, StepMania +0.077, osu!mania +0.058; every 95 %
  interval above 0). Those songs are now spent.
- **Known costs:** BMS expert notes within 50 ms of a real sound -0.018 (at 20 ms +0.020). Easy is
  sparser, about half the notes on some full-length songs, and its longest rest grew on two of
  seven (2.5 to 6.6 s at worst). All the sealed songs are 60 s excerpts.
- **Weights:** the fit with osu!mania, the one the human heard, ships in the package (380 KB).
  The human confirmed osu! maps may be used for this. The fit without them stays local.
- **`--bpm`, `--tempo-map` and oracle tempo or events** leave out what the model reads:
  `split_wide_pool` selects there, and `m2m run` says so.
