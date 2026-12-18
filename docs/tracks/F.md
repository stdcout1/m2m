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
- **The beat level's doubled songs** (pool A, 3 songs): the default against `level_off`, at
  main, in copies. Easy and normal gain 8th notes in all 3. Hard and expert change only in
  the two sparse songs. Section below.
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

## The beat level's doubled songs (pool A): the default against `level_off`

DECISIONS ("the beat level goes into the default") left this "reported later, not gated". Pool A's
charts were opened for it only after track C's confirmatory run on pool A (DECISIONS,
2026-12-17).

- **The songs:** the 3 that the rule doubles in pool A, found from each full run's tempo stage
  (`level.factor` 2): 2 BMS (G2R2018) and 1 osu!mania 4K; no StepMania song. That agrees with
  O.md's table.
- **The runs:**
  - Both at main `5d3925a`, from a clean runner worktree (removed after): `default` (after)
    and `level_off` (before; the default with `level_rule: off`).
  - Each in its own `cp -al` copy of the 3 work dirs:
    `shared/cache/track_f/doubled/{default,level_off}_{bms,osu}/`.
  - Only the separation (`10_stems`) stays hard-linked. Every other file got its own copy
    first, because `jsonio.write_jsonl` rewrites a file in place and would reach the original
    through a link.
  - All 6 runs are ok, stamped `5d3925a` (not dirty), and each reused the separation. Under the
    default, the tempo and event stages also came from pool A's cache (same keys).
  - No separation ran, so the heavy lock was never needed; 11 GB of memory was available.
  - The originals are untouched: their 127 files keep their sha256 and mtime.
- **The tempo map:** factor 2 under the default, 1 under `level_off`. Every old beat keeps its
  time. For events on the grid in both, the new beat is:
  - twice the old one: BMS 1, 803 of 804;
  - or twice the old one plus 4: BMS 2, 352 of 356, and osu!, 250 of 250. The doubled map's
    beat 0 sits 4 new beats earlier.

  A whole-beat shift leaves every grid level as it was; 5 events moved by 1/24 of a beat. BMS
  display BPM: 80 → 160 (BMS 1) and 69.8–72 → 139.6–144 (BMS 2).
- **The lattice:** the same events at the same samples in all 3 songs. On the grid: unchanged
  for both BMS songs; osu! 637 → 653.
- **The tables, before (`level_off`) → after (`default`):**
  - Grid positions are in the doubled level's beats for both. "Triplet" is a denominator of 3
    or 6, "finer" is 1/8 of a beat or finer, and "off-grid" is measured time.
  - "Kept" is how many of the old notes still sit at the same time; their lanes may differ.
  - Notes per second are over the audio's length.
  - osu! is aggregated: 1 song, with no id, title or BPM.

**BMS 1** (`448b5959838a`, 80 → 160 BPM)

| chart | notes | notes/s | holds | kept | beat / 8th / 16th / triplet / finer / off-grid |
|---|---|---|---|---|---|
| easy | 117 → 133 | 1.95 → 2.22 | 0 → 0 | 100 | 117/0/0/0/0/0 → 103/30/0/0/0/0 |
| normal | 123 → 254 | 2.05 → 4.23 | 0 → 0 | 120 | 123/0/0/0/0/0 → 120/134/0/0/0/0 |
| hard | 271 → 292 | 4.52 → 4.87 | 0 → 0 | 261 | 126/141/0/4/0/0 → 123/134/29/6/0/0 |
| expert | 322 → 322 | 5.37 → 5.37 | 0 → 0 | 322 | 124/140/29/20/9/0 → 124/140/29/20/9/0 |
| drums.easy | 89 → 90 | 1.48 → 1.50 | 0 → 0 | 74 | 89/0/0/0/0/0 → 74/16/0/0/0/0 |
| drums.normal | 123 → 176 | 2.05 → 2.93 | 0 → 0 | 120 | 123/0/0/0/0/0 → 120/56/0/0/0/0 |
| drums.hard | 246 → 249 | 4.10 → 4.15 | 0 → 0 | 224 | 126/116/0/4/0/0 → 124/96/23/6/0/0 |
| drums.expert | 326 → 326 | 5.43 → 5.43 | 0 → 0 | 325 | 126/140/31/20/9/0 → 126/140/31/20/9/0 |

**BMS 2** (`554af7a330e6`, 69.8–72 → 139.6–144 BPM)

| chart | notes | notes/s | holds | kept | beat / 8th / 16th / triplet / finer / off-grid |
|---|---|---|---|---|---|
| easy | 13 → 24 | 0.22 → 0.40 | 0 → 0 | 13 | 13/0/0/0/0/0 → 13/11/0/0/0/0 |
| normal | 24 → 46 | 0.40 → 0.77 | 0 → 0 | 24 | 24/0/0/0/0/0 → 24/22/0/0/0/0 |
| hard | 48 → 83 | 0.80 → 1.38 | 0 → 0 | 45 | 42/5/0/1/0/0 → 42/40/0/1/0/0 |
| expert | 49 → 84 | 0.82 → 1.40 | 0 → 0 | 46 | 42/5/0/1/1/0 → 42/40/0/1/1/0 |
| piano.easy | 42 → 58 | 0.70 → 0.97 | 0 → 3 | 33 | 35/0/0/0/0/7 → 27/22/0/0/0/9 |
| piano.normal | 60 → 104 | 1.00 → 1.73 | 0 → 3 | 54 | 47/0/0/0/0/13 → 42/41/0/0/0/21 |
| piano.hard | 113 → 189 | 1.88 → 3.15 | 2 → 8 | 102 | 48/45/0/2/0/18 → 45/42/55/3/0/44 |
| piano.expert | 322 → 326 | 5.37 → 5.43 | 2 → 8 | 294 | 52/49/79/13/65/64 → 53/50/77/10/67/69 |

**osu!mania 4K** (1 song, aggregated)

| chart | notes | notes/s | holds | kept | beat / 8th / 16th / triplet / finer / off-grid |
|---|---|---|---|---|---|
| easy | 69 → 112 | 1.15 → 1.87 | 0 → 0 | 65 | 69/0/0/0/0/0 → 65/47/0/0/0/0 |
| normal | 89 → 170 | 1.48 → 2.83 | 0 → 0 | 89 | 89/0/0/0/0/0 → 89/81/0/0/0/0 |
| hard | 107 → 211 | 1.78 → 3.52 | 0 → 0 | 107 | 107/0/0/0/0/0 → 107/104/0/0/0/0 |
| expert | 107 → 211 | 1.78 → 3.52 | 0 → 0 | 107 | 107/0/0/0/0/0 → 107/104/0/0/0/0 |
| piano.easy | 57 → 50 | 0.95 → 0.83 | 1 → 15 | 38 | 57/0/0/0/0/0 → 44/6/0/0/0/0 |
| piano.normal | 150 → 176 | 2.50 → 2.93 | 0 → 8 | 109 | 149/0/0/0/0/1 → 121/55/0/0/0/0 |
| piano.hard | 272 → 268 | 4.53 → 4.47 | 3 → 16 | 232 | 164/107/0/0/0/1 → 160/104/2/0/0/2 |
| piano.expert | 445 → 445 | 7.42 → 7.42 | 0 → 9 | 422 | 227/200/5/4/1/8 → 230/197/5/4/4/5 |

**What moves:**
- **Easy and normal gain notes in all 3 songs,** and normal nearly doubles (123 → 254,
  24 → 46, 89 → 170). Almost every old note keeps its time (normal: 120 of 123, 24 of 24,
  89 of 89). The new notes are 8ths of the doubled beat, which were 16ths at the tracker's
  level. This is O's mechanism for user song 1: a tier's density targets fill 8th notes.
- **Hard and expert depend on the song:**
  - BMS 1, the dense one, barely changes: expert keeps the same notes, and drums.expert
    moves one.
  - In the two sparse songs, the whole-song hard and expert nearly double (BMS 2: 48 → 83
    and 49 → 84; osu!: 107 → 211). At the tracker's level they held only beats of the
    doubled grid.
- **Holds:** the whole-song and drum charts have none either way, unlike user song 1, where
  every tier gained holds. The piano charts gain a few: BMS 2, 4 → 22 over its four tiers;
  osu!, 4 → 48.
- **Lanes change with the density:** most notes keep their time, but many change lane.
- The comparison script (`compare.py`, counts only) is kept in the session scratchpad. The
  copies stay in `shared/cache/track_f/doubled/` (69 MiB, the separation shared).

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
