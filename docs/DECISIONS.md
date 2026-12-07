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

## Phase 0 baseline (commit e45d123)

| Profile | Tier A gates | Notes |
|---|---|---|
| `dsp_only` | fail | Comb tempo: downbeat phase wrong on 7 of 11 songs, soft-attack case about 60 BPM off. |
| `dsp_only` + oracle tempo | pass | Event timing p95 2.2 ms, clean-case p99 5.3 ms, f1_10ms 0.78. Refinement and snapping are sound. |

Measured biases: `events.flux` -16.0 ms, `lattice.refine` -4.19 ms (stable to 0.001 ms across
cases), `tempo.comb` -16.1 ms but unstable (-21.2 ms at 174 BPM, probably a half-tempo pick).
