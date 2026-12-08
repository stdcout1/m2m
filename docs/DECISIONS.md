# Decisions

Kept by the coordinator on `main`. Phase 2 adds the benchmark decisions, with the numbers and
the result files behind each one.

## Answers from the human (handoff, "Questions for the human")

| # | Question | Answer (2026-12-07) | Consequence |
|---|---|---|---|
| 1 | Will the game or its charts be distributed or sold? | No. The game and its charts are private, for the human's own play. | Non-commercial weights (ADTOF, madmom models, MERT, MuQ, Essentia models) may be used in the default `research` profile. They stay tagged with their licences in provenance. `permissive_only` is still built and benchmarked (acceptance item 3), but it no longer decides the default. Revisit before anything is ever shared. |
| 2 | Hardware? | CPU only: Intel i7-1260P (16 threads), 15 GB RAM, Intel iGPU, no CUDA. | Every backend must run on CPU. Memory is the constraint on parallel work; heavy inference is serialised (tracks/_COMMON.md, rule 10). |
| 3 | Own songs? | One so far: `shared/datasets/user_songs/bladee.mp3`, no human chart. | Tier C starts with one song and no reference chart, so `ref_f1_25ms` stays null; judge by audition. Never commit or upload the audio. |
| 4 | Genres? | Not answered yet. The first song is cloud rap / electronic. | Treat pop-trained structure labels as a prior only (track R). |
| 5 | Tiers and densities? | Not answered yet. | Placeholder tiers from tracks/C-selection-and-e2e.md stay. |
| 6 | Slow attacks: should a note sit at the note's start or at its audible attack? (track T) | The audible attack. | Chart times follow what a player hears. On slow-attack sounds the Tier A truth (the note start) is not the target: `soft_attack` stays ungated, and its offsets (68 to 131 ms after note start on the bowed notes) are the intended behaviour, not an error. Onset refinement toward the attack is correct. A Tier A truth at the audible attack would need a perceptual attack definition; not built. |

## Tier C notes

### bladee.mp3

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
track R's `bladee.mp3` boundary check used.

Track C's charts of bladee (150 BPM, `bars_selfsim` 0.4.1: 9 sections, 0.3.0 gave 23):
easy and normal meet their densities; hard and expert are short of eligible notes (3.2 and 4.0
notes per second against 5 and 7.5) because only 59 % of the 150 BPM bar lines carry a usable
event (the kick lands on every other bar line), and the events were drums plus Basic Pitch
notes. Mapperatorinator chose 150 BPM by itself. Nobody has listened yet: click overlays and
plots are in `shared/cache/track_c/bladee_*_s041/`.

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
| T tempo | 9538236 | `tempo.beat_this` (Beat This! beats, piecewise fit, envelope refinement, simple-BPM snap, backbeat-cancelled accent vote for downbeats), DBN and no-refinement challengers, `dsp_comb` (no neural model), override with partial input (`--bpm` alone votes metre and phase), `m2m.tempo_check` for songs without truth, Tier B from BabySlakh (`tier_b_babyslakh@0.2.0`). | Recommends `tempo.beat_this` (profile `t_beat_this`): all 30 gated Tier A items within 1 ms of beat 0, BPM error at most 0.00011, phase and metre right, bias −3.95 ms stable to 0.07 ms across tempos. Passes the Tier A tempo gates. Checkpoint licence unverified (allowed, item 1). On `bladee.mp3` it reads 75 BPM; `dsp_comb` and the comb read 150 with the same beat 0. `dsp_comb` is the permissive variant (octave errors on 2 of 11 cases). Not built: metre per segment (one metre per song), learned timing. |
| R structure | b2226bd | `bars_selfsim` 0.3.0 (now the default structure; the Phase 0 one is `bars_phase0`), SongFormer backend, `m2m structsynth`, `structbench`, `structreview`. | Default `bars_selfsim` 0.3.0: on synthetic songs with the true tempo map, 97 to 98% of boundaries on the exact bar line and 98 to 100% of repeated bar pairs. Depends on the tempo map's bars and metre. Labels are display-only. SongFormer kept selectable (non-commercial, 6.4 GB, about 25x slower). |

| S separation | 8a0429c | Separator backends `stems.bs_roformer_sw`, `stems.htdemucs_ft` (audio-separator, own env) and `stems.hpss` (with `emit`); band-aware energy flags (`m2m.stem_flags`); lattice `timing_source` (opt-in, default `None` keeps the current rule) with per-class biases (`calibration/timing_source.json`); `m2m sepeval`, `m2m egmd`; Tier B mixes from E-GMD (`tier_b_egmd_mix@0.1.1`). Stage 1 moved into `Pipeline.run_stems`; its key now includes the flags, so every profile's later stages re-run once. | Recommends `stems.bs_roformer_sw` and `timing_source: stem_band` for drums. With ADTOF's hits on Tier B's real drums, f1 at 5 ms 0.756-0.771 against 0.631 refined on the full mixture (the lattice's current rule): kicks 0.52-0.55 -> 0.77-0.85, snares 0.47 -> 0.69-0.72, p95 16.5-18.9 -> 12.0-12.2 ms; separated stems equal the true drum stem. On Tier A every source lands within 1 ms, so only real drums show it. Cost 6-7.5 min of wall time per audio minute on CPU. Bass timing unsolved (bladee: two separators' bass stems agree on 35 % of onsets). The default profile is not switched yet: that is Phase 2's end-to-end run. |
| R structure, second merge | fcfdd08 (merge commit, so f7c4a7b and the other result commits stay on main) | `bars_selfsim` 0.4.1 (on bars under 1.75 s it counts in bar pairs when the segmentation shows back-to-back loops); Tier B from the Harmonix Set (32 songs outside SongFormDB-HX, human beats and downbeats) and SALAMI (16 songs); Tier C reference for bladee (`m2m structref`); `structbench --bpm`. | `bars_selfsim` 0.4.1 stays the default. bladee at 150 BPM: boundary F 0.93 with 9 sections (0.47 and 24 sections before 0.4.1), repeat aligned F 0.33 (1.00 on the 75 BPM map). Harmonix with true beats: boundary F 0.60 at the bar line, 0.66 within 3 s (floor 0.29 / 0.41), 1.5x the annotated sections: treat boundaries as places where density may change, not where it must. SongFormer on Tier B: 2 of 48 songs run; the rest waits for a quiet machine (6.4 GB peak). |

| T tempo, Harmonix follow-up | 0d7aa20 | `scripts/tempo_vs_annotated_beats.py` (beats matched by time); `bench.py`: an item without a `soft` flag counts as not soft (b5e80db; Harmonix has none). Results `shared/results/T/harmonix/tempo_vs_annotated_20261207T212422Z_975683e.json`. | Unchanged: `tempo.beat_this`. On 32 Harmonix songs it and the DBN pick the annotated beat level on 32 (4 songs at 143-154 BPM, 4 at 66-80), `dsp_comb` on 27, so Harmonix does not support a general "prefer the faster level" rule: bladee keeps `--bpm 150` as a per-song override. Beat This! was trained on Harmonix, so level and bar numbers are upper bounds; timing is not affected (refinement uses the onset envelope). Timing: the maps sit +20.4 ms after the annotated beats pooled (IQR +11.4 to +27.1 ms per song), and +6.3 ms after the song's own onsets (IQR 1.4 ms); the per-song spread is the annotators' (r = 0.98 with track R's onset measure). Beats within 5 / 10 / 20 / 50 ms: raw 0.08 / 0.18 / 0.47 / 0.97, one global offset removed 0.38 / 0.64 / 0.87 / 0.99, each song's offset removed 0.88 / 0.94 / 0.97 / 0.99. Bars right on 27 of 32 (DBN 28, `dsp_comb` 10); every miss is a metre the 3-or-4 vote cannot express (6/8, alternating 4+7, one 5-beat bar, a shifted section). Metre per segment (2 to 7 beats) is now the largest measured gap on real songs. |

| E events, second merge | 38e970b | Profiles `adtof_mix_selrefine`, `permissive_drums_selrefine`, `adtof_dsp_selrefine`; refinement rules `nearest`, `rise`, `centroid` benched on Tier B; report re-measured with the 135f62d matching (result commits mapped in docs/tracks/E.md). | **Events default: `adtof_mix_selrefine`** (ADTOF drums, refinement for hi-hat and cymbal only): Tier A gate p99 4.34 ms on all 33 items (4.17 ms with oracle stems). **Permissive: `permissive_drums_selrefine`** (gate p99 3.77 ms; needs a drum stem). `adtof_dsp_selrefine` is eligible (9.25 ms) but its notes are weak (F@50 0.41, about 6 ms late). Basic Pitch notes fail the gate in every configuration (note p99 15.9-23.5 ms), so `adtof_bp_selrefine` is not eligible and no pitched-note backend is yet. Ruling on rule 2: ranked literally on `timing_p95_ms`, `permissive_drums_selrefine` leads by 1.3 ms, but it detects fewer and easier events (no toms or cymbals, weak snares) and its F@10 interval lies wholly below the default's; p95 over different event sets is not a like-for-like lead, so it does not take the default. It is the events stage of `permissive_only`. Audible attack: E recommends the `rise` rule over `nearest` (Tier B cost at most 0.01 F and 0.4 ms); the profiles still use `nearest` until re-benched. `rise` cannot be combined with S's `timing_source`; Phase 2 benches ADTOF on the drum stem with `stem_band` against this default. |

| C selection and end-to-end | 844031c | Selector `heuristic_v1` 1.1.0 (rule-based, no weights) and `hybrid_teacher`; `e2e_reference` (Mapperatorinator v32 through `.osu` import, own env, bias -25.0 ms, flagged unstable: songs differ by 1.6 ms, measured on songs because it places almost no notes on click tracks); chart metrics with corruption checks (`m2m chartcheck`, `m2m chartplot`, per-tier `layer_purity`, `pacing_corr` in bench results). | **Selector: `heuristic_v1`.** On true events (Tier A structured songs) it meets the easy, normal and hard densities with each tier a strict subset of the next; repeated sections charted alike 0.998 (Phase 0 `density`: 0.903), one instrument per 4-bar phrase 1.0 (0.83), density following section loudness 0.97 (0.80). Each ablation lowers only the metric its rule targets. `hybrid_teacher` moves nothing by more than 0.02: not recommended. **End to end:** Mapperatorinator's notes are about as accurate as the modular pipeline's given the true tempo (0.979 against 0.976 within 10 ms), but its tiers are independent (27-37 % of a tier's notes in the next harder one), repeats are charted differently (0.46), its hardest tier reaches 2.8 notes per second against the 7.5 target, and it costs 10-20x real time on CPU (50-100x the modular pipeline). Kept as the reference, not a candidate. C's detected-event results used `adtof_bp_selrefine`, ruled ineligible by E afterwards: the selector's rules and the Mapperatorinator findings stand; precision on detected events and the whole-pipeline comparison are re-run in Phase 2. |

The human's answers to track R (2026-12-07):

- **`bladee.mp3` by ear.** Section changes at 0:26, 0:38.8, 0:51.6, 0:58, 1:30, 2:08.4 and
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

## Operations

- **2026-12-07 10:03 EST: power cut.** Every agent and job died; the agents were resumed with
  `workmux open --continue` and each restarted its chain from its log. Git was intact. One
  cache entry was damaged (track R's `30_events/flux` for one Harmonix song: an empty
  `stage.json`, a null-filled candidates file) and moved aside; `Pipeline._cached` raises on
  an unreadable manifest instead of recomputing.
- **11:50 EST: Claude Code's memory guard** stopped every idle session's background jobs while
  SongFormer (6.4 GB peak) held the heavy lock. The morning's stop of track S's chain also came
  during a SongFormer run. From here SongFormer runs only when nothing else heavy is queued.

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
- **The gate does not see bias** (track E): a consistently late detector passes. `vocal_proxy`
  and `calib_tones` are labelled tier A, so the bench reports gates for them.
