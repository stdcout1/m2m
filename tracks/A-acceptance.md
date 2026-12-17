# Track A: version 1 acceptance, re-checked against today's default

You are track A. Read `CLAUDE.md`, `handoff.md` (especially "Acceptance") and
`tracks/_COMMON.md` first. Report to the coordinator in `docs/tracks/A.md` on your branch, then
stop. Keep that file short and structured.

## Why

`handoff.md`'s "Acceptance" defines version 1 as done. The default (`split`) changed a lot from
2026-12-11 to 2026-12-13 (docs/DECISIONS.md):
- 4-key `pattern` lanes;
- the osu! winner's tier targets;
- onset gaps;
- the ride lane and crash rings;
- the trimmed whole-song pool.

Several items were last checked against an older default. Re-check all nine against main's
default, with evidence.

## The nine items

1. `m2m run` on an arbitrary MP3 with no other input writes the three files, and `chart.json`
   passes `spec/validate_chart.py --strict`.
   - Use the human's `shared/datasets/user_songs/<user song 1>`, plus one Tier B song.
   - Never copy audio out of `shared/`.
2. Every Tier A gate passes for the default.
   - Bench every Tier A set.
   - `tier_a_808`'s tempo gate fails for every profile: two items read at half tempo.
     **Track O is fixing that in parallel.** Report it, do not fix it.
3. Tier B numbers at 5, 10, 20 and 50 ms for the default and for `no_separation`, `dsp_only`
   and `permissive_only`.
   - Check first that those profiles still run and are in step with what their names promise.
   - Bench them on the Tier B sets in `bench/BENCHMARK.md`.
4. Tracks T, S and E compared at least two variants, with result files and written
   recommendations.
   - Check that the files exist and are cited from the docs.
5. `docs/DECISIONS.md` states, with numbers:
   - whether separation precedes timing;
   - which backend won each stage;
   - how the modular pipeline compared with the end-to-end reference.

   Check that this is still true for today's default. If a number is stale, send the
   corrected statement as a proposal; the coordinator edits DECISIONS.
6. `m2m audition` renders a click overlay for any tier. Check a whole-song tier and a part
   tier, and `m2m audition PKG --map ...` on an exported package.
7. A second run on the same input is byte-identical, apart from a timestamp.
   - Run twice with `--force` into separate dirs and diff.
   - Find the cause of any difference.
8. Every model is in provenance with its licence. `permissive_only` contains nothing tagged
   non-commercial or unverified, or the gap is stated. `m2m backends --check` passes.
9. `scripts/check.sh` passes on main.

## Report

- A table of the nine items: pass, fail or stale, with the evidence (a result file, command
  output or commit) and, for a failure, the cause and the smallest fix.
- Fix what is clearly a bug in your own lane, with tests: for example a non-determinism.
- Anything that changes the default's charts, `spec/` or `bench/BENCHMARK.md` goes to the
  coordinator as a proposal.

## Rules

- **Heavy benches:**
  - Inference over 1 GB runs under `shared/cache/heavy.lock`, and the separator takes the lock
    itself, so never wrap `m2m` in `flock`.
  - Start a bench only with at least 3 GB of memory available, in your own work dir (`cp -al`
    copies of existing work dirs where they match; never another track's live ones).
  - Use `--reuse-work` where the cached stages are valid. No tracked edits while a bench or
    check.sh runs in your worktree.
- **Data:** never commit, copy out of `shared/`, or upload any audio: the human's songs,
  RWC-P, GigaMIDI renders, or chart-game downloads. osu! data stays inside our code (no map
  contents in your context).
- **Practice:** `direnv exec .` in non-interactive shells. Test check.sh's exit status
  (`check.sh > log; rc=$?`). End commit messages with
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- **Track O runs in parallel** (the beat level; replays and some tempo inference). Do not
  touch its work dirs.
