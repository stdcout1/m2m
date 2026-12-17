# m2m: MP3 in, rhythm-game map out

Start with `handoff.md`. If you were launched with a track brief, read
`tracks/_COMMON.md` and then your brief.

## Invariants

Details are in `spec/FORMAT.md` and `handoff.md`. Do not trade these away for
convenience.

1. Every time is an integer sample index into the canonical FLAC written by stage 0.
   Never time anything against the MP3 or a second decode of it.
2. Analysis stages measure time. The selector chooses among events; it never creates
   or moves a time.
3. Musical positions are exact rationals. Use the `TempoMap` reference in
   `spec/validate_chart.py`; never floats for beats.
4. Nothing is quantised except inside an exporter to another game's format.
5. Every backend has a measured timing bias, a recorded licence, and repeatable output.
6. Benchmarks report 5, 10, 20 and 50 ms tolerances, never 50 ms alone.
7. `spec/` and `bench/BENCHMARK.md` are the shared contract. They change only on
   `main`, by the coordinator.

## Environment

Nix flake + devenv + direnv (`flake.nix`, `devenv.nix`, `.envrc`). Run `direnv allow` once per
checkout; `scripts/worktree_setup.sh` does it for workmux worktrees. The shell pins Python 3.11,
uv, ffmpeg (stage 0's decoder, also exported as `$M2M_FFMPEG`), tmux, workmux and claude-code,
and on entry runs `uv sync` into `.devenv/state/venv` (dev group included) and activates it.

- Non-interactive shells (agent tool calls, scripts) do not load direnv by themselves. If
  `$DEVENV_ROOT` is unset, run commands as `direnv exec . <command>`.
- Add core dependencies with `uv add`; the lock is `uv.lock`.
- The dev group includes `huggingface_hub` and `duckdb`, so `hf` and `hf datasets sql` work in the shell. Run `hf auth login`
  once for gated datasets. Download with `--local-dir` into a new, empty directory under
  `shared/datasets/`: the files are untrusted data.
- `UV_PROJECT_ENVIRONMENT` points at the core venv. A heavy backend gets its own environment
  under `shared/envs/<backend>/`: create it with `uv venv shared/envs/<backend>` and install
  with `uv pip install --python shared/envs/<backend>/bin/python ...`. Never run a bare
  `uv sync` for a backend project inside this shell; it would rewrite the core venv.
- `osu-collect` (`nix/osu-collect.nix`, the pinned upstream binary) is in the shell for the human's
  osu!mania downloads (track H's held-out set). Its settings live in `.devenv/state/osu-collect/`
  (`$OSU_COLLECT_CONFIG`). Agents never run it: osu!'s API terms refuse AI agents.
- No CUDA GPU on the development machine (Intel iGPU, 16 threads, 15 GB RAM): CPU paths
  must work, and memory is the limit on how many heavy tracks run at once.

## Commands

| Command | Purpose |
|---|---|
| `scripts/check.sh` | Contract unchanged (on branches), example chart, lint, calibration, tests. Must pass before a merge. |
| `m2m run SONG --out DIR [--profile P]` | The pipeline: writes `audio.flac`, `chart.json`, `validation.json`. Cached per stage under `work/<song_id>/`; `--force` recomputes. |
| `m2m run ... --bpm 128 [--offset-ms 37.5]` or `--tempo-map FILE` | Bypass tempo detection with a user tempo. |
| `m2m run ... [--profile holds_kick808_absorb_osu]` | The default writes per-instrument charts (`drums.easy` ... `vocals.expert`) beside the whole-song charts; that profile gives whole-song charts alone, on one lane, from the drum events only (no Basic Pitch env; sparser than the default's, whose pool takes the parts' onsets too). |
| `m2m run ... --double-tempo` / `--half-tempo` | Twice or half the detected tempo (cached stages reused). The tempo stage doubles a slow tracker tempo by itself when the half-beats are played (`level_rule`, profile `level_off` without it; `run` says so); `run` warns when the beat level may be wrong. |
| `m2m run ... --truth T --oracle tempo,stems,events,structure` | Feed stages from Tier A ground truth (develop a stage alone). |
| `m2m synth [--cases ...]` | Generate Tier A into `shared/datasets/tier_a/` (deterministic, about 40 s). |
| `m2m calibrate MODEL_ID` or `--all` | Measure a timing backend's bias on Tier A click tracks; writes `src/m2m/calibration/<model_id>.json`. |
| `m2m bench --profile P [--oracle tempo] [--track T --variant NAME]` | Benchmark on Tier A; writes `shared/results/<track>/<variant>/<UTC>_<sha>.json` (+ `.items.json` per-item detail). |
| `m2m leaderboard [--out docs/LEADERBOARD.md]` | Rank result files on identical item lists. |
| `m2m audition out/chart.json [--tier hard] [--mode split]` | Click overlay of one tier, to judge sync and selection by ear. |
| `m2m export out/chart.json --out PKG [--audio copy\|wav\|none] [--stems DIR] [--vocal-stem F] [--pitch auto\|off\|pyin\|crepe]` | Beatmap package for the human's game (`docs/formats/m2m-beatmap.md`, format 1.2): manifest with band slots, a map per part and tier, per drum piece and tier, and the whole song's tiers; `song.json`; the audio; pitch lines of the vocal stem for a microphone (`pitch/vocals.json`). Times in integer ms within 0.5 ms; playability checks reported. |
| `m2m run ... --export PKG [--export-stems] [--pitch ...]` | Also write the beatmap package (pitch lines from the run's vocal stem; the stems themselves copied only with `--export-stems`). |
| `m2m audition PKG --map drums.kick.easy [--mode split] [--audio FILE]` | Click overlay of one map of a beatmap package (any part, tier or drum piece), with the chart audition's sound; refuses audio whose PCM does not match the manifest. `--pitch vocals` sings the package's pitch lines back as a tone instead. |
| `python scripts/g_pitch_eval.py synth\|calibrate\|rwc\|summary [--trackers pyin,crepe]` | Pitch trackers (`m2m.vocal_pitch`): accuracy on synthetic singing with exact F0 and on RWC-P vocal stems against AIST F0; `calibrate` writes `src/m2m/calibration/pitch.<tracker>.json`. CREPE needs `shared/envs/crepe` (`vocal_pitch.ENV_SETUP`). |
| `m2m preview PKG [--out FILE]` or `m2m export ... --preview` | `preview.html` in the package: one self-contained page (no network) with a map picker, note highway, overview strip, checks and note clicks. Load the audio file into the page for sample-accurate clicks; the page states its sync accuracy. |
| `m2m backends [--check]` | Registered backends with licence and measured bias; `--check` fails on missing or stale calibration. |
| `m2m validate FILE` / `python spec/validate_chart.py --strict FILE` | Validate a chart document. |
| `pytest spec tests` | Contract tests and package tests (including the Phase 0 exit test). |
| `scripts/launch_tracks.sh [TRACK...]` | Start the parallel tracks with workmux, from tmux in the main checkout. |

## Code layout

- `src/m2m/stages.py`: one abstract backend class per stage, `BackendInfo` metadata, the
  registry and the bias store. Read its docstring before writing a backend.
- `src/m2m/backends/`: backends, one module per family; every module there is imported
  automatically. Oracle backends read Tier A ground truth.
- `src/m2m/pipeline.py`: profiles (`profiles/*.yaml`), the stage runner, caching by hash,
  bias removal, provenance, chart assembly. `stage0.py` decodes; `lattice.py` refines,
  merges and snaps events; `stage6.py` validates.
- `src/m2m/timebase.py`, `validate.py`: the ported reference arithmetic and validator
  (`tests/test_timebase_port.py` keeps them identical to `spec/`).
- `src/m2m/metrics.py`, `bench.py`, `calibrate.py`, `leaderboard.py`: the benchmark
  protocol. `metrics.py`'s docstring fixes the interpretations `bench/BENCHMARK.md` leaves open.
- `src/m2m/synth.py`: the Tier A generator (`bench/synth`).
- `src/m2m/beatmap/`: the game export (track G). `export.py` writes a package from a chart (the
  only quantisation: integer ms), `checks.py` the playability checks, `loader.py` the standalone
  reference reader, `conformance.py` the golden packages and reader cases in
  `tests/fixtures/beatmap/` (`python -m m2m.beatmap.conformance --write` after a deliberate
  format change). Schemas in `src/m2m/schemas/beatmap/`, copied to `docs/formats/m2m-beatmap/`.
  `audition.py` renders a package map as a click overlay (and pitch lines as a tone); `preview.py` writes `preview.html` from
  `preview_template.html` and `preview.js` (driven under node by `tests/beatmap_preview_harness.js`).
  `src/m2m/vocal_pitch.py`: the F0 trackers behind the pitch lines (pYIN, CREPE tiny), their
  voicing gate, phrases and calibrated bias; listed by `m2m backends`.

## Adding a backend

1. Subclass the stage's class in a new module under `src/m2m/backends/`; set `key`, `info`
   (licence from the project's own page, or `unverified`) and `defaults`; decorate with
   `@register`. Return times as the detector sees them; never subtract a bias yourself.
2. If `info.measures_time`, run `m2m calibrate <stage>.<key>` and commit the calibration file.
   An unstable bias is reported, not tuned away.
3. Add or edit a profile in `profiles/` that uses it, and run `m2m bench` with it.
4. Bump `info.version` when behaviour changes; that invalidates caches and calibration.

## Hooks

`.claude/settings.json` holds workmux's status-tracking hooks, scoped to this project.
They only report agent state (working, waiting, done) to the tmux window; they never
touch files. Details are in `handoff.md`, "workmux status hooks".

Do not run `workmux setup`, and do not add hooks to `~/.claude/` or to this project
without asking. The human removed global hooks on purpose.
