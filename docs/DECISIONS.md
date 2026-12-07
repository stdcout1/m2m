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

## Tier C notes

### bladee.mp3

48 kHz stereo MP3, 2:40, embedded cover art (ignored by stage 0). Heavily limited master:
-7.0 LUFS integrated, true peak +0.7 dBTP (clipped), loudness range 3.8 LU.

Phase 0 `default` profile (trivial backends): comb tempo 150.042 BPM, beat coherence 0.11,
620 of 1536 events off-grid, residual median 10.1 ms and p95 29.6 ms, every section labelled
"verse". Forcing exactly 150 BPM (`--bpm 150`) is worse: 820 off-grid. The tempo map does not
lock to this song; it is track T's first real-music case.

## Tier A versions

| Version | Dataset name in results | Status |
|---|---|---|
| 0.1.0 | `tier_a` | Superseded 2026-12-07 05:58 UTC; kept in `shared/datasets/tier_a@0.1.0`. Pitched notes stepped up 1.4 dB at note-off, a false onset about 24 ms before the next note (found by track E). Pitched-note timing measured on it is contaminated; drum and click numbers are not. |
| 0.1.1 | `tier_a@0.1.1` | Current. Release falls from the held level. Truth events and the click cases are identical to 0.1.0, so calibrations stand. |

`items_sha256` covers only item ids, so the generator version is carried in the dataset name
and results on different versions never rank together.

## Phase 0 baseline (commit 6a949be, Tier A 0.1.1)

| Profile | Tier A gates | Result file | Notes |
|---|---|---|---|
| `dsp_only` | fail | `shared/results/P/dsp_only/20261207T060200Z_6a949be.json` | Comb tempo: downbeat phase right on 4 of 11 songs, bpm error 14.8. |
| `dsp_only` + oracle tempo | pass | `shared/results/E/dsp_only+oracle_tempo/20261207T060501Z_6a949be.json` | Event timing p95 1.96 ms, clean-case p99 4.03 ms, f1_10ms 0.766. Refinement and snapping are sound. |

On 0.1.0 the same run gave p95 2.22 ms, p99 5.28 ms, f1_10ms 0.769
(`shared/results/E/dsp_only+oracle_tempo/20261207T043145Z_e45d123.json`): the fix tightened
timing and left F1 essentially unchanged.

Measured biases: `events.flux` -16.0 ms, `lattice.refine` -4.19 ms (stable to 0.001 ms across
cases), `tempo.comb` -16.1 ms but unstable (-21.2 ms at 174 BPM, probably a half-tempo pick).

## Contract questions for Phase 2

- **One `source` per event** (track E). A lattice event merged from two detectors can name
  only one source, so track E records a composite provenance key (`events.a+events.b`)
  carrying both licences. Decide whether `spec/FORMAT.md` should allow a list.
