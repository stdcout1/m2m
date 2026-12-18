# Handoff: build the MP3-to-map pipeline

Written 2026-12-06 for a coding agent. You are the **coordinator**. You set up the
shared foundation, launch parallel agents that try competing approaches for each
stage, benchmark them, and assemble the winners.

## Mission

Build a command-line tool that takes one MP3 and writes a rhythm-game chart:

```
m2m run song.mp3 --out out/
  -> out/audio.flac        canonical audio; its sample 0 is the time origin
  -> out/chart.json        m2m-chart/1.0 (spec/FORMAT.md)
  -> out/validation.json   what was checked and how it scored
```

There is no game yet. The chart is game-agnostic: a timed, labelled lattice of musical
events plus a selection of them per difficulty tier, with lanes left empty. The human
will write the game later and wants the most timing-accurate representation possible,
not conformance to an existing game's format.

"Done" for version 1 is defined in [Acceptance](#acceptance).

## Where things stand (2026-12-10)

This document is the original plan. It stays as written, except for this section, the
decisions table and the questions at the end. What was decided since, with the numbers, is in
`docs/DECISIONS.md`. Each track's report is in `docs/tracks/`.

- **Phases 0 to 3 are done.** Tracks T, S, R were merged and their worktrees removed.
- **The default profile** separates the stems (BS-RoFormer), charts drums from ADTOF hits
  timed on the drum stem, and uses the 808s as long notes. Human chart reviews are in
  `docs/tier_c/user_song_1.md`.
- **Split charts.** The default writes per-instrument charts (`drums.easy` ...
  `vocals.expert`) beside the whole-song charts, since 2026-12-10 (the human said yes).
  `--profile holds_kick808_absorb_osu` gives whole-song charts alone, on one lane, without
  Basic Pitch (`holds_kick808_absorb` before the osu! winner's tier targets, 2026-12-12;
  `holds_kick808_replace_easy1p5` before split_v1 0.7.0). They come from the lattice's events
  alone, so they are sparser than the default's, whose pool also takes the parts' onsets on
  beats and 8ths (`mix_pool: parts`, 2026-12-12; trimmed 2026-12-13: a bass's 8ths only where
  it plays few, in hard and expert, and floors in easy and normal; `split_lattice_pool` gives
  the same notes on 4 keys). Since 2026-12-18 easy and normal also fill their long stretches
  from the tier above at lattice positions (`mix_pool_fill`, C33; `split_no_fill` without).
- **Running now:**
  - **Track SPLIT** (an Agent-tool subagent): a full-rate Slakh benchmark and the route to
    RWC-P.
- **Game export (track G, done):** `m2m export` / `m2m run --export` write an `m2m-beatmap`
  package for the human's own game (docs/formats/m2m-beatmap.md, the integration guide beside
  it), with maps per instrument and tier, and for drums a kit map plus a map per piece.
- **Contract changes since Phase 0** (on main, by the coordinator):
  - charts gained `instrument` and `lanes`;
  - BENCHMARK.md gained the split metrics and a per-instrument gate.

## What is in this package

| Path | What it is | Status |
|---|---|---|
| `handoff.md` | This brief | Read first |
| `CLAUDE.md` | Invariants and commands, loaded by every agent | Keep current |
| `spec/FORMAT.md` | The output format, field by field, with the arithmetic rules | Contract |
| `spec/canonical-chart.schema.json` | JSON Schema for the format | Contract |
| `spec/validate_chart.py` | Validator plus the reference beat/sample arithmetic | Tested, 19 tests pass |
| `spec/example.chart.json` | A small valid chart | Hand-built illustration |
| `spec/test_validate_chart.py` | Tests that pin the contract | Keep passing |
| `bench/BENCHMARK.md` | Datasets, metric definitions, result format, decision rules | Contract |
| `bench/result.schema.json` | Shape of one benchmark result | Contract |
| `tracks/_COMMON.md`, `tracks/*.md` | Rules and one brief per parallel track | Prompts for worktree agents |
| `scripts/launch_tracks.sh` | Starts the tracks with workmux | Flags checked against the workmux 0.1.286 source; not run against a real install |
| `scripts/worktree_setup.sh`, `scripts/check.sh` | Worktree setup and pre-merge checks | Tested in a plain git worktree |
| `.workmux.yaml` | Project settings for workmux | Keys checked against the workmux 0.1.286 source; not run against a real install |
| `.claude/settings.json` | workmux status hooks, scoped to this project | Copied unchanged from workmux 0.1.286; not run inside a live session |
| `ruff.toml`, `.gitignore` | Lint settings, ignores | |
| `research/report.md` | The research synthesis behind every decision here | Reference |
| `research/notes/*.md` | Seven long source-by-source notes files | Reference; search, do not read end to end |

Reading order: this file, `spec/FORMAT.md`, `bench/BENCHMARK.md`, then
`research/report.md` sections "The pipeline" and "Modular or end-to-end". Open a notes
file only when a decision needs its evidence; each track brief names the relevant
sections.

## Scope

In scope: decoding, stem separation, tempo map, event extraction, structure,
note selection per difficulty tier, validation, a benchmark harness, and an audition
tool so a human can judge results by ear.

Out of scope: any game, renderer or input handling; lane assignment; exporters to
other games' formats (one importer, for `.osu`, is needed for benchmarking); training
large models; real-time operation.

## Decisions already made

Status: **E** means supported by evidence in the report. **I** means a design
inference the report makes from that evidence, not a published result; measure it.
**P** means a placeholder default chosen for the human; change it if told otherwise.

| # | Decision | Status |
|---|---|---|
| 1 | Hybrid architecture: analysis stages fix *when* things happen; a selector only chooses *which* events become notes. | I. No published head-to-head exists; track C builds one. |
| 2 | Output is the superset format in `spec/`: integer sample index plus exact rational beat per event, anchored tempo map, quantise only on export. | I |
| 3 | Decode once to a canonical FLAC. Everything is timed against it. The game plays that file. | E. Decoders shift MP3 audio by 20 to 40 ms relative to each other. |
| 4 | Sync comes from fitting a tempo map and refining it against the audio, not from a tracker's raw beats. | I. Trackers are scored at 70 ms and emit 50 frames per second. |
| 5 | Detectors decide that an event exists; a second pass on a high-rate envelope decides its exact time. | I |
| 6 | Stems decide instrument identity. Whether stems or the mixture decide timing is open; track S measures it. Default until then: hybrid. | Open |
| 7 | No generative or latent-space separators, and no audio LLMs, anywhere near timing. | E |
| 8 | Version 1 selector is rule-based and makes easier tiers strict subsets of harder ones. A learned selector comes later. | P |
| 9 | Licence profiles. `research` (default) may use non-commercial weights, clearly tagged. `permissive_only` must also exist and be benchmarked. | Answered 2026-12-07: the game and charts are private, so non-commercial weights are allowed in the default. See `docs/DECISIONS.md`. |
| 10 | Python 3.11 for the core. Heavy backends run in their own environments and talk through files. | P |
| 11 | Offline batch tool. Must run on CPU; GPU optional. | Answered 2026-12-07: CPU only (16 threads, 15 GB RAM, no CUDA). |
| 12 | Four generic tiers with placeholder densities; `lane` is `null`. | P. Since 2026-12-09 split charts assign lanes (drum kit, pitch rank); the game's format is our own neutral JSON (track G, the human's choice 2026-12-10). |

## Rules that hold everything together

These are also in `CLAUDE.md`. Each exists because breaking it silently costs tens of
milliseconds.

1. **One time origin.** Sample 0 of the canonical FLAC. No stage opens the MP3 except
   stage 0. No library is allowed to decode or resample behind your back.
2. **Measure every backend's bias.** Frame-centre conventions, resamplers and model
   receptive fields all shift time. Do not reason about them; run each backend on
   audio with known event times, store the median signed error as its bias, subtract
   it, and record it in provenance. A mistaken frame-centre assumption alone is worth
   about 46 ms at common settings.
3. **Time is measured once.** The selector and any generative model may only pick
   events from the lattice.
4. **Exact arithmetic for musical time.** Use the `TempoMap` reference; port it, do
   not rewrite it with floats.
5. **Keep everything.** Low-confidence events stay in the lattice with their scores.
   Raw detector times stay next to refined ones.
6. **Repeatable.** Same input and configuration give the same chart. Fix seeds; reject
   backends that cannot be made repeatable.

## Architecture

### Stages and artifacts

Each stage reads files and writes files under a per-song working directory. A stage is
a pure function of its input files and configuration, so results can be cached by
hash, backends can live in separate environments, and parallel agents can swap one
stage without touching the others.

```
work/<song_id>/                      song_id = first 16 hex chars of the source file's SHA-256
  00_audio/      audio.flac, audio.json
  10_stems/<backend>/      drums.flac bass.flac vocals.flac other.flac, stems.json
  20_tempo/<backend>/      beats.json (raw tracker output), tempo_map.json
  30_events/<backend>/     candidates.jsonl (one detector's events, bias removed)
  35_lattice/              events.json (merged, refined, snapped)
  40_structure/<backend>/  sections.json
  50_charts/<backend>/     charts.json
  chart.json, validation.json
```

`tempo_map.json`, `events.json`, `sections.json` and `charts.json` hold exactly the
corresponding parts of the chart format, so assembling `chart.json` is concatenation
plus validation.

Every backend ships a small metadata record: name, version, licence, measured bias,
whether it is deterministic, and which environment it runs in.

Design the exact Python interfaces in Phase 0. The properties above are required; the
class names are yours.

### Profiles

A profile names one backend per stage (`profiles/*.yaml`). `m2m run --profile NAME`
runs it. Profiles are how whole pipelines are compared; the required set is in
`bench/BENCHMARK.md`.

### Backend environments

Model backends run in their own environments under `shared/envs/<name>`, outside the core
venv (never `uv sync` for them). `m2m run` checks the profile's environments before it
decodes anything; if one is missing it names it, points to `m2m setup` and stops (exit 2).

Since track N, `m2m setup [--profile P] [--dry-run]` creates them (`src/m2m/envsetup.py`):
each from its hash-pinned lock, `src/m2m/envs/locks/<name>.txt` (the versions below, frozen
2026-12-16), and fetches the weights with their checksums; `m2m backends --check` says what is
missing. The commands below are how the environments were first made, kept for reference.
Weights download on first use otherwise (the separator's into `shared/models/audio-separator/`,
Beat This!'s checkpoint into `shared/models/beat_this/`); Basic Pitch's model ships with its
package. The default profile needs four, created once per machine from the checkout's root:

```sh
# BS-RoFormer separation (stems_audio_separator.py)
uv venv shared/envs/audio-separator --python 3.11
uv pip install --python shared/envs/audio-separator/bin/python torch torchvision \
  --index-url https://download.pytorch.org/whl/cpu
uv pip install --python shared/envs/audio-separator/bin/python "audio-separator[cpu]==0.49.1"
# Beat This! tempo (tempo_beat_this.py)
uv venv shared/envs/beat_this --python 3.11
uv pip install --python shared/envs/beat_this/bin/python --index-url \
  https://download.pytorch.org/whl/cpu --extra-index-url https://pypi.org/simple \
  --index-strategy unsafe-best-match torch==2.11.0+cpu torchaudio==2.11.0+cpu \
  beat-this==1.1.0 soundfile
# ADTOF drums (events_adtof.py; docs/tracks/E.md, "Reproducing")
git clone https://github.com/xavriley/ADTOF-pytorch.git shared/models/adtof-pytorch
git -C shared/models/adtof-pytorch checkout 85c192e
uv venv shared/envs/adtof --python 3.11
uv pip install --python shared/envs/adtof/bin/python torch --index-url https://download.pytorch.org/whl/cpu
uv pip install --python shared/envs/adtof/bin/python numpy librosa pretty_midi
uv pip install --python shared/envs/adtof/bin/python --no-deps shared/models/adtof-pytorch
# Basic Pitch, for the split charts (events_basic_pitch.py; about 500 MB)
uv venv shared/envs/basic_pitch --python 3.11
uv pip install --python shared/envs/basic_pitch/bin/python --no-deps basic-pitch==0.4.0
uv pip install --python shared/envs/basic_pitch/bin/python "librosa>=0.8.0" "mir-eval>=0.6" \
  "pretty-midi>=0.2.9" "resampy>=0.2.2,<0.4.3" scikit-learn scipy typing-extensions onnxruntime \
  "setuptools<80"   # resampy 0.4.2 imports pkg_resources
```

Only the default's split charts need Basic Pitch: without it,
`--profile holds_kick808_absorb_osu` writes whole-song charts from the lattice's events alone
(on one lane; the default's also take the parts' onsets) and no split charts. `--profile no_separation` needs none of the separator's environment.

### Stage notes

**Stage 0, audio.** Decode with a pinned `ffmpeg` to 16-bit FLAC at the source's
sample rate and channel count. Record the decoder version and command, the source
hash, and the PCM hash defined in `FORMAT.md`. Compute loudness for later
normalisation of the separator's input copy; never modify the canonical file.

**Stage 1, stems.** See `tracks/S-separation-timing.md`. Stems are optional inputs to
later stages. Each stem gets an energy flag so empty stems are skipped.

**Stage 2, tempo map.** See `tracks/T-tempo-sync.md`. Output is anchors and time
signatures with beat 0 on the first downbeat. A user-supplied BPM, offset or full
tempo map must be able to bypass detection, because some songs will need it.

**Stage 3, events.** See `tracks/E-events.md`. After refinement, snap each event:

- Allowed divisors per beat: 1, 2, 3, 4, 6, 8, 12, 16.
- Snap tolerance `tau`, default 12 ms.
- Only divisors whose grid step is at least `3 * tau` are candidates, so a fine grid
  cannot swallow every event.
- Choose the coarsest candidate within `tau`. Decide binary versus triplet feel per
  bar by vote before choosing per event.
- If none fits, use the finest candidate and set `on_grid` to false.

These numbers are starting values, not findings.

**Stage 4, structure.** See `tracks/R-structure.md`. Boundaries only on bar lines.

**Stage 5, selection.** See `tracks/C-selection-and-e2e.md`.

**Stage 6, validation.** Schema and invariants; global offset of each chart against
the audio's onset envelope; distribution of `residual_samples`; density per tier
against target; subset consistency between tiers; share of notes with weak support;
warnings for off-grid events, weak stems, low tempo confidence, tempo changes. Write
the summary into `chart.json` under `validation` and the detail into
`validation.json`.

## Parallel work

The human runs agents in parallel with **workmux** (one git worktree, tmux window and
agent per branch) and wants competing pipelines tried and benchmarked wherever that
would settle an open question. Use it.

### Phase 0: foundation (you, on `main`, before any parallel work)

Nothing can run in parallel until the contract and the harness exist.

1. `git init`, first commit of this package as is. Create `shared/` with
   `datasets`, `models`, `results`, `envs`, `cache`.
2. Project skeleton: `pyproject.toml`, package `m2m`, the CLI, configuration and
   profile loading, the artifact layout, caching by hash.
3. Port `TempoMap` and the validator into the package; keep `spec/` as the contract
   and keep its tests passing.
4. Stage 0, fully.
5. Stage interfaces and backend metadata. One trivial DSP backend per stage (energy
   or spectral-flux onsets, comb tempo, bar-level self-similarity, density selector),
   so `m2m run` produces a valid chart end to end. Quality is irrelevant here.
6. Tier A synthetic generator with exact ground truth in the canonical format.
7. Metric functions exactly as defined in `bench/BENCHMARK.md`, the bias calibration
   harness, `m2m bench` writing result files, and a leaderboard generator.
8. `m2m audition`.
9. Extend `scripts/check.sh` and `scripts/worktree_setup.sh` for the real project.
   Update the command table in `CLAUDE.md`.

Exit test: on a Tier A MP3, `m2m run` writes a chart that validates;
`m2m bench` writes a result file that validates; `scripts/check.sh` passes; a second
run is byte-identical.

### Phase 1: tracks (parallel)

| Track | Brief | Question it settles | Priority |
|---|---|---|---|
| T | `tracks/T-tempo-sync.md` | Can a fitted, refined tempo map reach 3 ms offset? Which tracker and decoder? | Highest |
| S | `tracks/S-separation-timing.md` | Does separation help or hurt timing below 50 ms? Which separator? | High |
| E | `tracks/E-events.md` | Which detectors per instrument, and does refinement reach about 5 ms spread? | High |
| R | `tracks/R-structure.md` | Are sections and repeats reliable enough to drive selection? | Medium |
| C | `tracks/C-selection-and-e2e.md` | Is the rule-based selector acceptable, and how does an end-to-end generator compare on the same songs? | Medium |

Launch from the main worktree, inside tmux:

```
scripts/launch_tracks.sh                # all five
scripts/launch_tracks.sh T-tempo-sync   # or a subset
```

which runs `workmux add track-<name> --base main -b -P tracks/<name>.md` for each. If
the workmux skills are installed, `/worktree` does the same from a conversation. The
flags match the workmux 0.1.286 source but were not run here; check `workmux add --help`
if the installed version differs.

How the tracks stay independent:

- **Oracle inputs.** Tier A fixtures include true stems, true tempo maps and true
  event lists. Each track feeds its stage the true upstream artifacts first, so no
  track waits for another.
- **One contract.** Tracks implement backends behind the Phase 0 interfaces and do
  not edit `spec/`, `bench/BENCHMARK.md` or other stages. `scripts/check.sh` refuses
  to merge a branch that changed the contract. Contract changes go through you, on
  `main`, followed by a rebase of open branches.
- **Shared results.** Every benchmark run writes to `shared/results/`, which is
  linked into every worktree, so you can rank variants without merging anything.
- **Shared downloads.** Datasets, weights and backend environments live in `shared/`
  so they are fetched once.

Tracks may add variants beyond their briefs. More tracks are welcome where a question
splits cleanly; fewer are fine if the machine cannot run five at once. Tracks T, S and
E must each benchmark at least two variants, because the research leaves their central
questions unmeasured.

### Phase 2: integration (you)

1. Read each `docs/tracks/<track>.md` and the result files. Apply the decision rules
   in `bench/BENCHMARK.md`.
2. Merge winning branches (`workmux merge`; `scripts/check.sh` runs as a pre-merge
   check). Keep eligible losers as selectable backends when that is cheap.
3. Re-run each stage with real upstream backends instead of oracle inputs. Errors
   compound; expect rankings to move.
4. Benchmark the whole-pipeline profiles on identical items, including
   `e2e_reference`.
5. Copy the result files behind each decision into `bench/results/`, regenerate
   `docs/LEADERBOARD.md`, and write `docs/DECISIONS.md` with the numbers.
6. Set the default profile.

### Phase 3: real music

Run the default profile on the human's own songs (Tier C). Produce audition renders
and a one-page summary per song. Collect the failures; they define version 2.

## workmux status hooks

The human uninstalled workmux's Claude Code hooks from their global settings, so this
project carries them in `.claude/settings.json`. The file is committed, so every
worktree gets it.

They are workmux's own status-tracking hooks, copied unchanged from
`.claude-plugin/plugin.json` in the workmux repository (version 0.1.286, commit
`26da71d`, 2026-12-01):

| Claude Code event | Command | Effect |
|---|---|---|
| `SessionStart` | `workmux register-agent` | Registers the agent in its tmux pane |
| `UserPromptSubmit`, `PostToolUse` | `workmux set-window-status working` | Window shows the agent as working |
| `Notification` (permission and question prompts) | `workmux set-window-status waiting` | Window shows it is waiting for input |
| `Stop` | `workmux set-window-status done` | Window shows it has finished |

Rules:

- Do not run `workmux setup` or `workmux setup --hooks`, and decline if workmux offers
  to install status tracking. Both write to the global settings the human cleared on
  purpose. workmux only looks at the global file, so it may report the hooks as not
  installed; that is expected.
- Do not add anything to `~/.claude/`, and do not add other hooks to this project's
  settings without asking. The human finds hooks intrusive.
- If a hook command fails because the installed workmux is older than the version
  above, tell the human instead of working around it.

The settings file was not exercised in a live session. `/hooks` shows whether Claude
Code has registered it, and Claude Code may ask the human to approve project hooks
the first time.

## Acceptance

Version 1 is done when all of these hold.

1. `m2m run song.mp3 --out out/` works on an arbitrary MP3 with no other input and
   writes the three files. `chart.json` passes `spec/validate_chart.py --strict`.
2. All Tier A gates pass for the default profile: offset within 3 ms, BPM within
   0.01, correct downbeat phase and metre, event timing 99th percentile under 12 ms on
   the clean cases. The soft-attack cases are reported, not gated.
3. Tier B numbers exist at 5, 10, 20 and 50 ms for the default profile and for
   `no_separation`, `dsp_only` and `permissive_only`.
4. Tracks T, S and E each compared at least two variants, with result files and a
   written recommendation.
5. `docs/DECISIONS.md` states, with numbers, whether separation precedes timing,
   which backend won each stage, and how the modular pipeline compared with the
   end-to-end reference.
6. `m2m audition` renders a click overlay for any tier.
7. A second run on the same input is byte-identical, apart from a timestamp.
8. Every model used appears in provenance with its licence. The `permissive_only`
   profile contains nothing tagged non-commercial or unverified, or the gap is stated.
9. `scripts/check.sh` passes on `main`.

## Library quick reference

Facts marked *checked* were read from the project's own page on 2026-12-06. Treat
everything else as a lead, and confirm entry points against the installed version.

| Tool | Role | What was checked | Not confirmed |
|---|---|---|---|
| `beat-this` 1.1.0 | Beats and downbeats | `pip install beat-this`; needs PyTorch 2.0 or later. `from beat_this.inference import File2Beats`; `File2Beats(checkpoint_path="final0", device=..., dbn=False)` returns `(beats, downbeats)`. `Audio2Beats` takes a tensor and sample rate; `Audio2Frames` returns framewise logits. Code MIT. | Units of the returned times; output frame rate (the paper says 50 per second); weight licence. |
| `audio-separator` 0.49.1 | Runs Demucs, MDX and RoFormer checkpoints | Python 3.10 or later. `from audio_separator.separator import Separator`; `load_model(model_filename=...)`; `separate(path)` returns output paths. Model names include `htdemucs_ft.yaml` and `model_bs_roformer_ep_317_sdr_12.9755.ckpt`. `audio-separator --list_models`. Its chunk mode joins segments with no crossfade. MIT. | SCNet and drum-kit model names; licence of each checkpoint. |
| ADTOF | Drum transcription, five classes | Repository content is CC BY-NC-SA 4.0. Tested by its authors on Python 3.10. A PyTorch port, `xavriley/ADTOF-pytorch`, needs no TensorFlow or madmom and loses about 0.2% F-measure. | Class list and MIDI mapping; output time resolution; the port's install steps. |
| `basic-pitch` | Pitched notes from single-instrument audio | `from basic_pitch.inference import predict`; returns `(model_output, midi_data, note_events)`. Resamples to 22050 Hz mono. Lists Python 3.7 to 3.11. Apache-2.0. | Layout of each note event; hop size. |
| SongFormer | Section labels and boundaries | Python 3.10; depends on MuQ and MusicFM as submodules; outputs start time and label per line; labels `intro, verse, chorus, bridge, inst, outro, silence, pre-chorus`. Code CC BY 4.0. | Weight licence. The research notes say MuQ weights are non-commercial. |
| `madmom` | DBN decoding, classic onset detectors | Not rechecked today. The research notes say code BSD, models CC BY-NC-SA, last release 2018. | Whether it installs on current Python; expect to need the repository head. |
| Mapperatorinator | End-to-end osu! generator, the reference for track C | Not rechecked today. The notes say v32 weights are MIT and no evaluation is published. Code licence MIT, from the repository's LICENSE at `d31a634` (read 2026-12-07; `src/m2m/backends/e2e_mapperatorinator.py`). | Install, inference command, output handling. |
| workmux | Parallel worktrees, agent status | `.workmux.yaml` keys, `workmux add` flags and the status hooks, against the 0.1.286 source. | Behaviour on the human's installed version. |

Licences that matter (from the research notes; reconfirm before relying on them):
ADTOF, madmom's models, MERT, MuQ and Essentia's models are non-commercial. Demucs
weights are disputed. A fully permissive chain exists for pitched notes but not, off
the shelf, for drum transcription; training one on E-GMD (CC BY 4.0) is the clean route.

## Known risks

- **Soft onsets.** Vocals, pads and bowed sounds have no sharp attack. Expect their
  timing spread to miss the budget. Report it per class and let the selector prefer
  sharp events.
- **Music without steady tempo.** Live drummers and rubato break piecewise-constant
  fits. The `anchored_per_bar` map and manual override are the escape hatch.
- **Metre.** Every tracker reviewed is weak on changing time signatures.
- **Human sync is a convention.** Charts made by people can sit a constant few
  milliseconds from any detector. Characterise that constant on Tier C before calling
  it error.
- **Synthetic data flatters.** Tier A cannot choose winners.
- **Dependency conflicts.** Backends want different Python versions and frameworks.
  That is why they are isolated and file-based.
- **What the research could not verify** is listed at the end of each notes file and
  flagged in the report. Several licences are among them.

## Questions for the human

None of these block Phase 0. Defaults are in the decisions table.

1. Will the game or its charts be distributed or sold? *Answered 2026-12-07: private; see
   decision 9.*
2. What hardware runs this (GPU model and memory, or CPU only)? *Answered: CPU only.*
3. Can you put 10 to 20 of your own MP3s in `shared/datasets/user_songs/`, ideally
   with human charts (`.osu`, `.sm`) for some? They become the real test set. *One song
   so far (`user song 1`); 2026-12-10: GigaMIDI (rock MIDI, CC BY-NC); the human will supply
   recordings of a 35-song rock shortlist (`shared/datasets/gigamidi/rock_shortlist.json`).*
4. Which genres matter most? Structure labels trained on pop fail on electronic music.
   *Answered 2026-12-10: all of trap and rap, electronic, pop, rock and band; rock and band
   first-class; equal benchmarks across genres, or a proof that they cannot be. DECISIONS,
   "the human's game design".*
5. How many tiers, and roughly how dense, once you know the game? *Answered 2026-12-10: four, a
   wider spread (easy about 1 note/s, expert every note heard), the same steps for every part;
   band and single player first-class; keyboard; vocals by microphone or buttons.*
