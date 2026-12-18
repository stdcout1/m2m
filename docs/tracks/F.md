# Track F: the human's second batch of fresh songs

Status, 2026-12-16. Brief: `tracks/F-fresh-sets.md`. Sources and terms:
[H/sources.md](H/sources.md), "2026-12-16: the human's second batch".

## In short

- **374 new held-out songs** in two disjoint pools, held out from their first build. Train is
  unchanged.

  | set | new songs | pool A | pool B |
  |---|---|---|---|
  | StepMania | 80 | 40 | 40 |
  | BMS | 139 | 70 | 69 |
  | osu!mania 4K | 155 | 78 | 77 |

  - Pool A is for track O's confirmatory run on the beat level.
  - Pool B is for the next decision about the charts; nobody uses it before then.
- **Split version 3** in `src/m2m/human/splits.json`:
  - `train` is unchanged;
  - H12/H13's fresh songs, looked at once in H14, are listed as `seen_once` (Clone Hero 30,
    StepMania 33, BMS 60, osu! 12);
  - `pools.A` and `pools.B` hold the new songs.
- **Both BMS folders are one event**, G2R2018 CLIMAX ("GO BACK 2 YOUR ROOTS 2018"):
  `overground` and `underground` are its two divisions.
- **Left out:**
  - by terms, 2 BMS songs (one per division);
  - as duplicates of songs we hold: 1 StepMania, 8 BMS and 8 osu! songs;
  - 1 BMS song by an extraction artefact (LostPuppet; the coordinator: it stays out).
- **The lag checks pass.** Each set's new songs sit where its train songs do (median within
  0.6 ms). No set needed a cause found.
- **Runs, cached and never read:**
  - the tempo stage alone on pool A: **all 188 cached and ok** (StepMania 40, BMS 70,
    osu! 78), for track O;
  - the full runs (`v3_layered`) of pool A: **all 188 cached and ok**, at main (`2b266c4`,
    `tempo.beat_this` 0.5.0), finished 2026-12-17 at 19:30 UTC. Pool A is also the
    confirmatory set for track C's easy and normal fix (DECISIONS `983a5bb`): nobody scores or
    reads its charts before C's run, the 3 doubled songs included.
  - the full runs of pool B: **all 186 cached and ok**, at main (`b214313`), finished
    2026-12-18 at 21:19 UTC, in their own roots `work_b_{sm,bms,osu}`. Pool B is the
    confirmatory set for track C's stricter easy and normal fill: nobody scores or reads its
    charts before C's rule. Counts below.
- **Derived data:** about 5.7 GiB beyond the separations, under the 10 GB limit.

## Per set

| set | download | found | eligible | out by terms | duplicates | built |
|---|---|---|---|---|---|---|
| StepMania | pack "$recycle.bin", `h_fresh_sm2_raw` | 81 songs | 81 | 0 | 1 | 80 |
| BMS, overground | `h_fresh_bms2_raw` | 74 teams, 187 songs | 72 teams | 1 song | 5 songs | 72 |
| BMS, underground | `h_fresh_bms3_raw` | 68 teams, 171 songs | 68 teams | 1 song | 3 songs | 67 (1 team: extraction artefact) |
| osu!mania 4K | `search-ae4a5f36` | 250 sets | 163 songs | 0 | 6 sets + 8 songs | 155 |

- **StepMania:**
  - every folder has an `.ssc`, Ogg audio and a single-play chart;
  - the reader takes the `.ssc`, as StepMania 5 does (checked: where an `.sm` exists, it gives
    the same notes within 0.02 ms);
  - no MP3, so the MP3 rule does not apply;
  - `pack.ini` says `SyncOffset=NULL`.
- **BMS:**
  - one song per team, single play only, by `bms-add`'s hash order;
  - eligible teams are those with a song left after terms and duplicates;
  - overground has 75 team folders, one of them with no chart;
  - two songs could not be rendered, both for causes found in the files:
    - overground: one song's keysounds are 10-channel Vorbis, and stage 0 decodes to FLAC,
      which holds 8 channels at most. Its team gave its next song.
    - underground, 亞 神 / LostPuppet: **left out, an extraction artefact.** A Korean folder
      name decoded as cp932 swallowed the Windows backslash: the keysounds became files named
      `ﾇﾐﾒ・1.wav` ... `ﾇﾐﾒ・61.wav` in the song folder, and the chart's `1.wav` ... resolve to
      none of them. The team had no other song, so it gave none. The coordinator kept it out
      (2026-12-16): the pools are fixed, and one song is not worth reopening them.
- **osu!:**
  - 6 sets were already in `shared/datasets/osu/` (same beatmapset id) and stay in the main
    checkout's `search-ae4a5f36/`; the other 244 were moved to `shared/datasets/osu/`;
  - they hold 163 distinct songs with two or more 4K charts, all 90 s or longer;
  - 8 are left out by title, and 155 are built.
- **Duplicates** (`shared/results/F/fresh/dedupe_*.json`):
  - by audio hash and by normalised title, against every song we hold: the raw folders behind
    `tier_h_*`, H13's fresh downloads and the earlier downloads of this batch. Then against
    earlier songs of the same download.
  - The rule is H13's: a title alone leaves a song out, artist or not (stricter than artist
    and title).
  - StepMania: 1 title of an osu! song.
  - BMS overground: 5. Two songs are also charted in this batch's StepMania pack, which keeps
    them; 3 have osu! titles.
  - BMS underground: 3. One has the same audio as an overground entry of the same team, one
    has a BOFXV title, one has an osu! title.
  - osu!: by title, 5 against held sets and 4 within the download (8 of them are candidates).
    2 more are same-audio copies, which the builder counts once.

## The measured lag (a dataset check)

Each new song's human notes against our onset envelope (`song_measured_lag_ms`, as for every
set; never applied). This is not a result of our charts.

| set | new songs, median [IQR] | train | within 6 ms of train's median | after the frozen convention |
|---|---|---|---|---|
| StepMania | −2.13 [−2.68, −1.57] ms | −2.01 | 80 of 80 | −0.07 ms (+2.07) |
| BMS | −2.24 [−3.05, −1.81] ms | −2.49 | 132 of 139 | −2.24 ms (0: a render is exact) |
| osu! | −24.85 [−27.16, −21.61] ms | −24.21 | 126 of 155 | −1.23 ms (+23.62) |

- No set is off. BMS's −2.2 ms is the onset detector's own lag on real keysounds, as on train
  (`bms.md`, section 6). The two divisions agree: −2.14 and −2.31 ms.
- StepMania is in null sync, as its `pack.ini` says.

## Sizes

| what | MiB |
|---|---|
| StepMania items | 587 |
| StepMania decoded audio (cache, `cache/track_h/decoded`) | 1,573 |
| BMS items | 1,003 |
| osu! items | 1,173 |
| tempo-only runs, pool A (`cache/track_f/tempo_*`) | 1,353 |
| **total** | **about 5,700** |

- Temporary caches were deleted after each build:
  - BMS keysounds: one temporary cache per song, as in H13;
  - osu! audio: `osu-add` now removes the cache entries it adds (465 files, 3,763 MiB).
- The full runs' work dirs are the separations: pool A's 188 hold 5.0 GiB (27 MB a song).
- Also moved, not derived: 1.5 GB of osu! downloads into `shared/datasets/osu/search-ae4a5f36/`.

## Tools changed (with tests)

- `build.pool_of` and `sets.start_split_v3` / `sets.assign_pools`:
  - a set's new held-out songs (neither `seen_once` nor pooled), in hash order of item ids;
    the first half (rounded up) goes to pool A, the rest to B;
  - written once to the registry, then to each item's `case.json` and `index.json` (`pool`);
  - a set is pooled once: later songs are refused.
- `build_sets.py`:
  - `split-v3` and `pools SET`;
  - terms per StepMania pack (`SM_PACKS`) and per BMS event (`BMS_EVENTS`, left out by team
    or by song);
  - dedupe report paths;
  - `osu-add` keeps the earlier folders' quotas and removes the cache entries it adds.
- `sets.BMS_EVENT_PREFIX`: key prefixes `g2r2018-overground/`, `g2r2018-underground/`.
- `add_bms`:
  - a song with no decodable keysound (`render.NoKeysounds`) gives way to its team's next
    song; this stopped the first overground build;
  - an item an interrupted build finished is reused (`truth_render.json` is its last file).
- `fresh_dedupe.py`: any raw folder; held fresh downloads (`FRESH_RAWS`); copies within a
  download.
- `run_items.py`:
  - `--pool A|B`;
  - `--until tempo`: stage 0 and the tempo stage, stems `none`, no separation. It uses
    `Pipeline(until="tempo")`, a small opt-in change to `pipeline.py`.
- `scorecard.py`, `score.py`: `--pool A|B`.
- Tests: `tests/test_fresh_pools.py` and `tests/test_human_render.py`
  (`test_add_bms_skips_a_song_without_keysounds_and_resumes`); `test_the_registry` expects
  version 3.

## The runs (cached, never read)

Nothing of theirs is read but `runs.jsonl`'s ok flags and stage times, and a check for empty
files.

- **The tempo stage alone, pool A**
  (`run_items.py ... --split heldout --pool A --until tempo`), into
  `shared/cache/track_f/tempo_{sm,bms,osu}/`:
  - **all 188 ok** (StepMania 40, BMS 70, osu! 78; finished 20:13 UTC), labelled
    `v3_layered@tempo`, none stamped dirty, no empty file; 12 to 40 s a song;
  - BMS and osu! ran detached: `shared/cache/track_f/tempo_f.sh`, log `logs/tempo_f.log`.
  - Beat This! reads the mix in this profile, so these maps equal the full runs'. Only the
    cache key differs, because the stems are `none`.
- **Status, 2026-12-17 19:30 UTC: pool A's full runs are done** (counts only; no chart read or
  scored, per DECISIONS `983a5bb`):

  | set | pool A | ok | failed | work dirs complete | empty files (all declared outputs) | size |
  |---|---|---|---|---|---|---|
  | StepMania | 40 | 40 | 0 | 40 | 9 | 1,056 MiB |
  | BMS | 70 | 70 | 0 | 70 | 45 | 1,680 MiB |
  | osu! | 78 | 78 | 0 | 78 | 28 | 2,330 MiB |

  - Complete, by structural counts:
    - every work dir holds the same 8 cached stages: stems, tempo, three event backends,
      lattice, structure, charts;
    - all 5,106 declared outputs match the sha256 in their stage's manifest (the check the
      pipeline makes before it reuses a cache), so no file is partial;
    - no output is missing, no file sits beside a manifest unlisted, and no manifest is
      unreadable;
    - every work dir has an ok row and the same three top-level files;
    - every tempo stage is at `tempo.beat_this` 0.5.0.
  - **None stamped dirty:** read from each `chart.json`, only `provenance.pipeline`'s
    `git_sha` and profile. All 188 carry `2b266c4` and `v3_layered`, the 21 redone songs
    included.
  - The empty files are candidate lists whose manifests hold the empty file's hash: the
    vocal stage's `vocal_bp_periodic/candidates.jsonl` (79) and, on 3 osu! songs, the drum
    stage's `adtof_mix/candidates.jsonl`. No other file is empty.
  - The chain ran from 2026-12-16 23:52 UTC (`POOLS=A REDO=1`, a fresh detached worktree at
    `2b266c4`): StepMania until 02:41, BMS until 10:48, osu! until 19:29, each rc 0. The 21
    StepMania songs from 0.4.0 were redone at 0.5.0 with their separations reused.
  - No process is left, and `.worktrees/track-f-runs` is removed.
- **The full runs** (`v3_layered`, as H's), into `shared/cache/track_f/work_{sm,bms,osu}/`:
  paused from 22:28 to 23:52 UTC on 2026-12-16 (the coordinator: they slowed track A's
  benches through the heavy lock). The pause:
  - **Where it stopped:** 22:28 UTC, in the runner's pause after a song. StepMania has 21 of
    pool A's 40 ok; BMS and osu! never started (no work dir).
  - **Clean:** no process is left, and `.worktrees/track-f-runs` is removed. All 21 work dirs
    have an ok row and are complete: 8 stage manifests, `chart.json`, no output missing. Five
    empty files are declared outputs: `vocal_bp_periodic/candidates.jsonl`, whose manifest
    holds the empty file's hash (no vocal candidates). `work_sm` holds 557 MiB.
  - The chain: `shared/cache/track_f/chain_f.sh` (`POOLS`, default `A`; `REDO`), log
    `shared/cache/track_f/logs/chain_f.log`. Each set waits until no other runner works in
    its work root. One song at a time, with at least 3 GB available; the separator takes
    the heavy lock itself (no `flock` around it); a 30 s yield after each separation.
  - **Cost:** about 10 minutes a song in the separation step, most of it waiting for the
    lock while track A's benches hold it. The stages after it take 38 s (median; 89 s at
    most).
  - The 21 ran at `c4aeeb8`, with `tempo.beat_this` 0.4.0.
- **Resume pool A at main's tempo version (0.5.0), and redo the 21 songs cached at 0.4.0.**
  - Why main:
    - pool A's full runs now serve DECISIONS' later report (`a7f548d`): the doubled songs'
      charts against `level_off`. That report needs the default, 0.5.0;
    - a chart decision is made against the default.
  - Why redo: `run_items.py` skips a song that is ok under the same profile name, whatever
    the backend versions. A plain resume at main would leave the 21 at 0.4.0 and run the
    other 167 at 0.5.0, so one pool would hold two builds.
  - What the redo does to the runs already cached:
    - The backend version is in the tempo stage's cache key, and that key feeds every later
      stage. So tempo, events, lattice, structure, select and validate recompute: about 40 s
      a song, 15 minutes for the 21.
    - Stage 0 and the separation are reused.
    - Their 0.4.0 outputs are replaced in place; nobody reads them, so nothing is lost.
    - Only a song the rule doubles gets another tempo map; for the others 0.5.0 gives 0.4.0's
      map (`level_off`'s note). The redo is needed anyway, so that the pool is one build.
  - `REDO=1` is safe to repeat after another interruption: a song already current costs a hash
    check and no pause. Each pass adds one row per song to `runs.jsonl`.
  - The tempo-only caches (`tempo_*`, 0.4.0, track O's input) stay as they are.
  - **The command**, in bash from the main checkout's root. It makes a clean detached
    worktree of main (so the runs carry main's commit and are never stamped dirty), then runs
    the chain on pool A:

    ```sh
    git worktree add --detach .worktrees/track-f-runs main && (cd .worktrees/track-f-runs && scripts/worktree_setup.sh) && (RUNNER=$PWD/.worktrees/track-f-runs POOLS=A REDO=1 setsid nohup bash shared/cache/track_f/chain_f.sh >> shared/cache/track_f/logs/chain_f.log 2>&1 < /dev/null &)
    ```

    When the log says `chain_f done`, remove the worktree:
    `git worktree remove .worktrees/track-f-runs`.
  - To pause again cleanly: stop `chain_f.sh` first, then stop its `run_items.py` in the 30 s
    pause after a row is written (`runs.jsonl` gains a line, and the runner has no child).
- **Pool B's full runs** (`v3_layered`), started 2026-12-18 at 00:01 UTC (the coordinator: the
  confirmatory set for track C's stricter easy and normal fill).
  - At main `b214313`, not pool A's commit: main moved since pool A (the chart format is 1.0,
    and the lattice, structure and select keys changed).
  - **Own work roots**, `shared/cache/track_f/work_b_{sm,bms,osu}/` (`chain_f.sh`'s new
    `WORK`). `scorecard.py` without `--pool` scores every held-out item in a root, so with
    shared roots a scorecard of pool A that forgot `--pool A` would open pool B. The pools
    share no separation, so nothing is lost.
  - The command (bash, from the main checkout's root):

    ```sh
    git worktree add --detach .worktrees/track-f-runs main && (cd .worktrees/track-f-runs && scripts/worktree_setup.sh) && (RUNNER=$PWD/.worktrees/track-f-runs POOLS=B WORK=work_b setsid nohup bash shared/cache/track_f/chain_f.sh >> shared/cache/track_f/logs/chain_f.log 2>&1 < /dev/null &)
    ```

    It resumes the same way after an interruption: songs already ok are skipped.
  - **Status, 2026-12-18 21:19 UTC: pool B's full runs are done** (structural counts only;
    no chart read or scored):

    | set | pool B | ok | failed | outputs, sha256 checked | empty files (all declared) | size |
    |---|---|---|---|---|---|---|
    | StepMania | 40 | 40 | 0 | 1,098 | 11 | 1,026 MiB |
    | BMS | 69 | 69 | 0 | 1,862 | 35 | 1,743 MiB |
    | osu! | 77 | 77 | 0 | 2,110 | 23 | 2,497 MiB |

    - Complete:
      - every work dir has an ok row and holds the same 8 cached stages and three top-level
        files;
      - all 5,070 declared outputs match their manifest's sha256, so no file is partial;
      - no output is missing, none is unlisted, and every manifest is readable;
      - every tempo stage is at 0.5.0.
    - **None stamped dirty:** read from each `chart.json`, only `provenance.pipeline`'s
      `git_sha` and profile. All 186 carry `b214313` and `v3_layered`.
    - The 69 empty files are the vocal stage's `vocal_bp_periodic/candidates.jsonl`, whose
      manifests hold the empty file's hash (no vocal candidates). No other file is empty.
    - The chain ran from 00:01 UTC: StepMania until 05:08, BMS until 12:40, osu! until 21:18,
      each rc 0. Pool A's roots are untouched (no file changed there since pool B's start).
    - No process is left, and `.worktrees/track-f-runs` is removed.
- **For the `level_off` report:** run `level_off` in a copy (`cp -al` of `work_<set>` to a
  new root), never in `work_<set>`. Both profiles use the stage dir `20_tempo/beat_this`, so
  a `level_off` run there would replace the default's tempo stage and every stage after it.

## For the coordinator

Decided (the coordinator, 2026-12-16):
1. **LostPuppet stays out** (above): the pools are fixed.
2. **The chain stops after pool A's full runs.** Pool B waited for a chart decision; it
   started on 2026-12-18 as the confirmatory set for track C's stricter easy and normal fill.
3. **`Pipeline(until="tempo")` is accepted** (opt-in; default runs unchanged).
4. **Pool A's full runs were paused** until track A's benches were done, and resumed when the
   coordinator said (2026-12-16, 23:52 UTC). Track O's confirmatory run passed on the tempo-only runs; the full
   runs now serve DECISIONS' later `level_off` report. They resume at main's tempo version,
   with the 21 songs cached at 0.4.0 redone (above).

Still true:
- **Not two events:** the brief's two BMS folders are the two divisions of G2R2018.
- **Contract:** no diff to `spec/` or `bench/BENCHMARK.md`.
