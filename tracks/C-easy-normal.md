# Track C: easy and normal's musicality, without stray notes

You are track C (selection). Read `CLAUDE.md`, `handoff.md` and `tracks/_COMMON.md` first, then
docs/DECISIONS.md from "the denser whole-song pool" (2026-12-12) to the end, and
docs/tracks/C.md (versions 11 to 14) and docs/tracks/H.md (H11 and H14, and "How to score a
candidate"). Report to the coordinator in `docs/tracks/C.md` on your branch, under a new
version heading, then stop. Keep the report short and structured.

## The problem

The default's whole-song charts take a pool of part onsets (`split_pool_sparse`, C31). To keep
stray notes out of easy and normal, the human chose "Stricter: no stray notes": confidence
floors of `mix_pool_tier_confidence: {easy: 0.9, normal: 0.8}`. The confirmatory run (H14)
measured what that cost:
- **The musicality headline fell:** BMS −0.010, osu! −0.022.
- **Why:** longer loud stretches without notes in easy (+0.4 s on average) and in normal (+0.1
  to +0.4 s). Hard and expert are unchanged.

The human now asks: **"fix the easy and normal musicality first"**.

## The goal

Close easy and normal's loud gaps again **without bringing back stray notes**.
- **Stray notes stay out.** Easy and normal's BMS keysound precision per tier, at 10 ms, stays
  within 0.001 of today's default on train. The human's choice of strict floors stands.
- **Leave the others alone.** Hard and expert stay note for note as today. The approved clips
  5 to 7 (`shared/cache/ear_check/2026-12-12/osu_pool/`, expert and hard) must not change.
- **The selector chooses among events.** It never creates or moves a time.
- **Candidates are yours to find.** For example:
  - in a loud stretch that is empty at a tier, admit the strongest pool position below the
    floor, on beats only;
  - support from the full mix's lattice (a drum or bass onset on the same position);
  - a floor that depends on the gap's length;
  - fill from the tier above.

  First find out where the gaps are, by set, tier and the cause of the gap. A candidate that
  only shifts notes inside a tier's density target is fine.

## Data and scoring

- **Tune on train only,** plus the `seen_once` songs (H14's fresh songs, looked at once). Use
  `src/m2m/human/splits.json` and track H's tools, as H.md's "How to score a candidate" says:
  - `scorecard.py ... --spec SPEC.json --no-parts` on `tier_h_bms`, `tier_h_osu` and
    `tier_h_sm`;
  - `search_table.py heldout RESULT.json`;
  - per-song lookups with `Results.per_song`.
- **For `seen_once`:** pass `--split heldout --ids FILE`, where FILE lists exactly the
  `seen_once` item ids of `splits.json`. Check that FILE holds no pooled song.
- **Never read pool A or pool B before your confirmatory run:** no `--pool`, and no
  `--split heldout` without that ids file.
- **Caches:** track H's cached runs (`shared/cache/track_h/work_*`) are read-only for you; the
  scorecard replays and writes nothing there. They were made at `tempo.beat_this` 0.4.0. If a
  replay at main insists on recomputing the tempo stage, stop and tell me before recomputing
  anything.
- **osu! rules:**
  - osu! never trains the AI.
  - Keep the maps' contents out of your context: tables and aggregates only, no per-song note
    lists, titles or excerpts.
  - Never fetch osu! data.

## The confirmatory run (pool A)

The confirmatory look is **track F's pool A** (StepMania 40, BMS 70, osu! 78). Its charts have
not been looked at; only its tempo was compared with the charters' BPM (track O). Pool B stays
untouched for a later decision.
1. **Send me your confirmatory rule** before you run it. I fix it in DECISIONS:
   - the candidate, frozen at a commit;
   - the gates and their margins (start from `scripts/track_h/margins_h13.json`);
   - how the musicality gain is judged.
2. **Run it only after F's pool A full runs are cached.** They should finish around
   2026-12-17 14:00; I will tell you.
3. Update `pool_use` in `splits.json` in your branch: A serves O's tempo run and this run, and B
   is the next chart decision.

## By ear

The human judges by ear before anything goes into the default. Before your confirmatory run,
make clips (`scripts/track_h/clip_windows.py ... --tiers easy,normal --against default`) of 2
or 3 loud passages that gain notes, on train songs only. Follow the ear-clip settings:
- music about −15 dB under loud clicks (35 ms bursts at −3 dBFS, −1 dBFS peak);
- a clicks-only file beside each clip;
- loops of a few seconds, with what to listen for.

The clips stay in `shared/cache/ear_check/`. List their paths in your report; I take them to the
human.

## Report

- **Where the gaps come from:** by set and tier, in counts.
- **The candidate:**
  - its train table against the default at 5, 10, 20 and 50 ms, with the gates;
  - easy and normal's keysound precision per tier;
  - the musicality headline and `coverage_gap_s` per tier.
- **Proof that hard and expert are unchanged.**
- **The clips.**
- **Your proposed confirmatory rule.**
- **Cost.**

The candidate goes into `split` only by my merge, after the human's ear and the confirmatory
run. Run `scripts/check.sh > log; rc=$?` before your last commit, and test its exit status.

## Rules

- **Heavy work:** inference over 1 GB runs under `shared/cache/heavy.lock`, and the separator
  takes the lock itself, so never wrap `m2m` in `flock`. You should need no inference: selector
  replays only. Start any bench only with at least 3 GB of memory available, in your own work
  dir (`cp -al` copies).
- **Working practice:**
  - no tracked edits while a scorecard run, bench or check.sh runs in your worktree (the stamp
    says `-dirty`);
  - `direnv exec .` in non-interactive shells;
  - end commit messages with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- **Contract:** `spec/` and `bench/BENCHMARK.md` are the coordinator's. Send any diff in your
  report.
- **Track F runs in parallel** (pool A's full runs, under the heavy lock). Do not touch
  `shared/cache/track_f/` before I tell you its runs are cached.
