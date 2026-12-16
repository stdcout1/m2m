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
  - the full runs (`v3_layered`) of pool A are queued, and the first ones finished cleanly.
    **Pool B waits** until a chart decision needs it (the coordinator, 2026-12-16).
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
- The full runs' work dirs (about 29 MB a song, about 11 GB for all 374) are the separations.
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
- **The full runs** (`v3_layered`, as H's), into `shared/cache/track_f/work_{sm,bms,osu}/`:
  - The chain: `shared/cache/track_f/chain_f.sh`, log `shared/cache/track_f/logs/chain_f.log`.
    It runs **pool A only** (StepMania, BMS, osu!; `POOLS`, default `A`) and stops. Each set
    waits until no other runner works in its work root.
  - Pool B waits until a chart decision needs it. To run it, from the main checkout's root
    (a clean detached worktree of main, then the chain on pool B):

    ```sh
    git worktree add --detach .worktrees/track-f-runs main && (cd .worktrees/track-f-runs && scripts/worktree_setup.sh) && RUNNER=$PWD/.worktrees/track-f-runs POOLS=B setsid nohup bash shared/cache/track_f/chain_f.sh >> shared/cache/track_f/logs/chain_f.log 2>&1 < /dev/null &
    ```
  - It runs from a detached worktree, `.worktrees/track-f-runs` at `c4aeeb8`, so tracked edits
    here never stamp a run dirty. The worktree is removed when pool A's runs end.
  - One song at a time, with at least 3 GB available. The separator takes the heavy lock
    itself (no `flock` around it), and there is a 30 s yield after each separation.
  - At 20:15 UTC, StepMania 8 of 40 ok, with complete work dirs and no empty file.
  - **Cost:** about 17 minutes a song so far, most of it waiting for the heavy lock (track
    A's benches); pool A's 188 songs then take about 50 hours. With the lock free, H's 6 to
    11 minutes a song would make it 20 to 35.
  - The chain was restarted for pool A only at 18:45 UTC; the StepMania run already going
    finished its songs under the old chain. That run writes to `chain_f.log` at its own
    offset, so it overwrote the restarted chain's first line.
  - To stop it: kill `chain_f.sh` and its `run_items.py`. To resume: start the chain again;
    songs already ok are skipped.

## For the coordinator

Decided (the coordinator, 2026-12-16):
1. **LostPuppet stays out** (above): the pools are fixed.
2. **The chain stops after pool A's full runs.** Pool B waits for a chart decision; the
   command above resumes it. Pool A's full runs stay, because a new beat level changes the
   charts, and track O's confirmation may need them.
3. **`Pipeline(until="tempo")` is accepted** (opt-in; default runs unchanged).

Still true:
- **Not two events:** the brief's two BMS folders are the two divisions of G2R2018.
- **Contract:** no diff to `spec/` or `bench/BENCHMARK.md`.
