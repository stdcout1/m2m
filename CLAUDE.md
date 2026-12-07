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

## Commands

| Command | Purpose |
|---|---|
| `scripts/check.sh` | Format contract, lint, tests. Must pass before a merge. |
| `python spec/validate_chart.py FILE` | Validate a chart document. |
| `pytest spec` | Tests that pin the format and the beat/sample arithmetic. |
| `scripts/launch_tracks.sh` | Start the parallel tracks with workmux (after Phase 0). |

Phase 0 adds the pipeline commands (`m2m run`, `m2m bench`, ...) to this table.

## Hooks

`.claude/settings.json` holds workmux's status-tracking hooks, scoped to this project.
They only report agent state (working, waiting, done) to the tmux window; they never
touch files. Details are in `handoff.md`, "workmux status hooks".

Do not run `workmux setup`, and do not add hooks to `~/.claude/` or to this project
without asking. The human removed global hooks on purpose.
