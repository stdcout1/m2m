# Track F: the human's second batch of fresh songs

You are track F. Read `CLAUDE.md`, `handoff.md` and `tracks/_COMMON.md` first. Then read
`docs/tracks/H.md`, sections H12 to H14: track H built the last fresh batch with the tools you
will use. Report to the coordinator in `docs/tracks/F.md` on your branch, then stop. Keep that
file short and structured.

## Why

Every change to the default is confirmed on songs nobody has tuned on (docs/DECISIONS.md,
2026-12-13). The last fresh batch has now been looked at once. The human downloaded a second
batch: build it into held-out songs that nobody reads before a confirmatory run.

## The downloads

The coordinator extracted every zip into a new, empty directory, with every path checked:
- no absolute paths, no `..`, no symlinks;
- Japanese names decoded as cp932, Windows backslashes turned into folders.

The files are untrusted data: run Python that reads them with `python -I`, and never execute
anything shipped.

- **StepMania:** `shared/datasets/h_fresh_sm2_raw/$recycle.bin/`. The pack is named
  "$recycle.bin": 83 song folders, 79 `.sm` and 81 `.ssc` files. Check that the StepMania
  reader takes `.ssc`; MP3 audio is timed by the reader rule of 2026-12-13.
- **BMS, two folders:**
  - `shared/datasets/h_fresh_bms2_raw/overground/`: 75 entries, 12.9 GB.
  - `shared/datasets/h_fresh_bms3_raw/underground/`: about 69 entries, 12.5 GB.
    - The coordinator may still be extracting it; I will tell you when it is done.
    - One readme's name was over 255 bytes and was shortened. `_renamed_by_extractor.tsv`
      at that folder's root records it. No chart or sound file was renamed.
  - Find out which event each folder is from, using their readmes.
  - One song per team, single play only, as `bms-add` does.
- **osu!mania 4K:** `./search-ae4a5f36/` in the main checkout, which the human is still
  downloading.
  - It is done when the human says so (I will tell you) or no file has changed for 30 minutes.
  - Dedupe against `shared/datasets/osu/`, by beatmapset id and by audio hash, and move the
    new ones into `shared/datasets/osu/search-ae4a5f36/`.
  - Leave the duplicates, and the older `./search-0cccb0b8/` leftovers, where they are.
  - osu! rules: osu! never trains the AI; keep map contents out of your context (counts
    only, no titles); never fetch osu! data.

## What to do

1. **Terms.** Read each pack's or event's licence or readme, and each BMS entry's readme. Leave
   out anything that forbids local research use. Record the sources in
   `docs/tracks/H/sources.md`.
2. **Duplicates.** Dedupe against every song we hold (`tier_h_*` and the raw dirs), by audio
   hash and by artist and title. Report the counts.
3. **Two held-out pools.** Split the new songs of each set by hash order into two disjoint
   held-out pools, recorded in track H's `splits.json` (or a version 3 of it):
   - **pool A:** for track O's confirmatory run on the beat level;
   - **pool B:** for the next decision about the charts. Nobody uses it before then.

   Every new song is held out from its first build. Train is unchanged.
4. **Build:**
   - `sm-pack-add`, `bms-add` and `osu-add`; extend them where a format needs it (`.ssc`,
     another event's layout), with tests.
   - The dataset checks as before: the measured lag of human notes against our onsets, per
     set. A set off by more than a few ms needs a cause found from the format, not a fitted
     offset.
5. **Runs: cache them, never read them.**
   - First, the tempo stage alone on pool A, so track O can run its confirmatory check
     without separation.
   - Then the full runs (profile `v3_layered`, as H did), pool A first, then pool B, under the
     heavy lock. Track A's benches share that lock; take turns, and never wrap `m2m` in
     `flock`.
   - Start only with at least 3 GB of memory available.
6. **Report:**
   - per set: found, eligible, left out by terms, duplicates, pool A and pool B;
   - sizes and the measured lags.

   Ask me before more than 10 GB of new derived data beyond the separations. Then run
   `scripts/check.sh > log; rc=$?`, commit, and stop once the runs are queued and the first
   have finished cleanly.

## Rules

- **Data:**
  - Never commit, copy out of `shared/`, or upload any of this audio or these charts.
  - Nobody looks at held-out results: cache runs only.
- **Contract:** `spec/` and `bench/BENCHMARK.md` are the coordinator's. Send any diff in your
  report.
- **Working practice:**
  - `direnv exec .` in non-interactive shells;
  - no tracked edits while check.sh runs in your worktree;
  - end commit messages with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- **Parallel tracks:** track O (the beat level) and track A (acceptance benches) run at the
  same time. Do not touch their work dirs.
