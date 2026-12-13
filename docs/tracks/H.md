# Track H: human-made charts as a closeness target

Status, 2026-12-13. The track's brief: `tracks/H-human-charts.md`.

## H14: the confirmatory run (the first look at the fresh songs)

**Verdict: `split_pool_sparse` goes into the default.** By the fixed rule (docs/DECISIONS.md,
2026-12-13), no gate is lost by its margin on any of the four sets.

- The sets: Clone Hero 30, StepMania 33, BMS 60 and osu!mania 4K 12 held-out songs. Their
  runs are all cached with profile `v3_layered`, and all ok.
- The scorecard used `default,split_pool_sparse` on each set's held-out songs, all at
  `09ee742`. Then `search_table.py confirm FILES --margins scripts/track_h/margins_h13.json`.
- Tables: `shared/results/H/h14_confirm.md`.
- The fresh songs have now been looked at once.

### Gates against their margins

Candidate minus default, paired by song, with a 95 % interval. A gate is lost when the interval's
bound passes its margin.

| gate (margin) | Clone Hero (30) | StepMania (33) | BMS (60) | osu! (12) |
|---|---|---|---|---|
| keysound precision 10 ms (lower ≥ −0.005) | – | – | +0.003 [+0.001, +0.005] | – |
| keysound timing p95 (upper ≤ +1.0 ms) | – | – | −0.205 [−0.490, −0.025] | – |
| flam rate (upper ≤ +0.1) | −0.000 [−0.000, +0.000] | −0.000 [−0.001, −0.000] | −0.002 [−0.004, −0.000] | −0.001 [−0.002, +0.000] |
| gap violations a minute (upper ≤ +0.25) | 0 | 0 | 0 | 0 |
| hard limits (lower ≥ 0) | 0 | 0 | 0 | 0 |
| tier order (lower ≥ −0.10) | – | +0.000 [+0.000, +0.000] | +0.033 [+0.000, +0.083] | +0.083 [+0.000, +0.250] |

No gate comes near its margin. Clone Hero has no whole-song ladder. No gate was lost, so no
songs or tiers carry a loss.

### Reported, not gated

**Closeness F1, by density pairing:**

| set | 5 ms | 10 ms | 20 ms | 50 ms |
|---|---|---|---|---|
| StepMania | +0.000 [−0.001, +0.001] | +0.000 [−0.001, +0.001] | +0.000 [−0.001, +0.001] | **+0.002 [+0.001, +0.004]** |
| BMS | −0.000 [−0.002, +0.001] | −0.001 [−0.002, +0.001] | −0.001 [−0.002, +0.001] | −0.000 [−0.002, +0.001] |
| osu! | +0.003 [−0.001, +0.007] | +0.002 [−0.001, +0.007] | +0.003 [−0.000, +0.007] | +0.003 [−0.000, +0.007] |

- The default's F1 at 5 ms is 0.52 (StepMania), 0.53 (BMS) and 0.59 (osu!). StepMania's 0.52
  is on a level with BMS, which is a sign that the MP3 fix below put the pack in sync.
- Clone Hero's closeness is per instrument: bass, drums, guitar, piano and vocals. Each is
  exactly unchanged at every tolerance, because the candidate changes only the whole-song
  charts.

**Headlines:**

| set | difficulty | musicality | overall |
|---|---|---|---|
| Clone Hero | +0.001 [−0.002, +0.005] | −0.000 [−0.001, +0.000] | +0.000 [−0.001, +0.001] |
| StepMania | **+0.003 [+0.000, +0.009]** | +0.000 | **+0.001 [+0.000, +0.002]** |
| BMS | −0.001 [−0.001, +0.000] | **−0.010 [−0.021, −0.002]** | −0.001 [−0.003, +0.000] |
| osu! | +0.013 [−0.004, +0.039] | **−0.022 [−0.041, −0.005]** | −0.001 [−0.005, +0.003] |

- **Musicality loses on BMS and osu!.** That headline is the band score of `coverage_gap_s`
  and `notes_in_silence`, and the gaps grow in easy and normal only:
  - BMS: easy +0.45 s on average over the 60 songs (longer on 16), normal +0.11 s (longer
    on 11);
  - osu!: easy +0.43 s over the 12 (longer on 4), normal +0.37 s (longer on 7);
  - hard and expert are unchanged.

  This is the stricter floors the human chose ("Stricter: no stray notes").

**BMS keysound precision per tier** (every interval excludes zero):

| tier | 10 ms | 20 ms | 50 ms |
|---|---|---|---|
| easy | +0.009 [+0.002, +0.018] | +0.009 [+0.003, +0.017] | +0.004 [+0.000, +0.008] |
| normal | +0.006 [+0.002, +0.010] | +0.006 [+0.002, +0.011] | +0.004 [+0.001, +0.010] |
| hard | −0.002 [−0.003, −0.000] | −0.001 [−0.003, −0.000] | −0.001 [−0.002, −0.000] |
| expert | −0.002 [−0.003, −0.001] | −0.001 [−0.003, −0.000] | −0.001 [−0.002, −0.000] |

- Easy and normal now gain, which they lost in H11: the floors removed the stray notes.
- Hard and expert lose a little, from the sparse bass's 8ths, which work only there.

### The StepMania MP3 reader (option (a))

- **The reader:** `m2m.human.simfile` times a chart over an MP3 as StepMania 5 decodes it
  (`stepmania_mp3_lead`, `09ee742`). The lead is ffmpeg's start trim, plus one frame where
  ffmpeg drops a CBR "Info" header frame.
  - It is read from the file alone. Whether ffmpeg drops the frame is seen in where its first
    packet starts.
  - The lead is recorded in case.json (`stepmania_mp3_lead`), for MP3 songs only.
  - Test: synthetic MP3s (CBR with an Info frame, VBR with a Xing frame, one with no header
    frame) and a chart over each.
  - Source: [H/sources.md](H/sources.md).
- **Train songs:**
  - The 99 files of the 33 train items are unchanged (checked by hash).
  - Main's reader and the new one give equal charts for all 33 (all Opus).
  - Every stored note's sample, lane, kind, end and beat equals a re-write with the new
    reader. A full re-write is not byte-identical, because the writer moved from 0.1.0 to
    0.2.0 before H13 (human.json 0.2 adds each note's sound and attributes).
- **The 33 held-out songs were rebuilt**, still held out. The H13 build had been neither run
  nor scored.
  - The measured lag, a dataset check: median **+0.05 ms**, IQR [−1.0, +1.0]. Before the fix
    it was +50.6 ms, and the train songs measure −2.0 ms.
  - 30 of 33 songs are within 6 ms. Three are not: −17.0, −13.9 and +17.3 ms, and they stay
    as they are.
  - **A correction:** H13 said 31 of 33 and two at ±17 ms, because it read only a range's
    extremes. docs/DECISIONS.md (2026-12-13) quotes the 31.

### A test fix

The musicality tests on real songs ("up to 3 StepMania train songs") took the first three ok runs
by item id, whatever the split. Once the held-out StepMania songs had runs, one of them came
second, and check.sh failed (2 tests).
- Now that fixture, and the difficulty and instrument tests that read runs, take train songs
  only.
- They use the same train songs as before, and no test reads a held-out song.

## H13: fresh held-out songs and the gate margins

- **Fresh held-out songs:** Clone Hero 30 (H12), StepMania 33, BMS 60, osu!mania 4K **12**
  (40 asked). Every one has been held out since its first build, and no result of theirs has
  been read.
- **Runs:** Clone Hero's are cached (H12). osu! and BMS are queued (`queue6`). StepMania waits
  for question 1, because the answer may move its excerpts.
- **Gate margins proposed** from train spread only: `scripts/track_h/margins_h13.json`. The
  confirmatory run waits for your approval of them.
- **Two questions** for you: the StepMania pack's MP3 sync (1) and osu!'s 12 songs (2).

### The fresh held-out songs

| set | asked | built | from | derived |
|---|---|---|---|---|
| Clone Hero | 30 | 30 | Chorus Encore (H12) | 835 MiB |
| StepMania | 30 | **33** | "#1 Extra-Terrestrial Secret Training Box" | 251 MiB |
| BMS | 60 | **60** | BOFXV, one song per team | 428 MiB |
| osu!mania 4K | 40 | **12** | the human's `search-0cccb0b8` | 94 MiB |

Terms and deduplication are in [H/sources.md](H/sources.md), "2026-12-13: the human's downloads".

- **Terms:**
  - The StepMania pack has no readme or licence file.
  - BOFXV has no event-level readme. All 47 entry readmes were read. One team's readme
    forbids use outside BMS, so its 2 songs are left out.
  - The osu! songs are under osu!'s rules, as before.
- **Deduplication against every song we hold**, by audio and by title:
  - StepMania 33 fresh, 0 left out; BMS 149 fresh, 0 left out.
  - osu! 74 of 100 sets were already in our download (same beatmapset id), so 26 are fresh,
    and none is left out against another set.
- **StepMania:** `sm-pack-add`. The pack has 34 song folders, and one has no single-play
  chart. `tier_h_sm` now holds 66 songs (33 train, 33 held out), with the frozen convention
  (+2.07 ms).
- **BMS:**
  - `bms-add` (`sets.add_bms`) takes one song per team, with teams and their songs in hash
    order of their keys. A song counts only if it has a single-play chart that passes the
    render check.
  - Each song renders from a temporary keysound cache, deleted afterwards (the first set's
    cache had reached 3.4 GB for 51 songs).
  - 75 teams were eligible and 60 were taken. `tier_h_bms` now holds 111 songs (51 train,
    60 held out).
  - Measured lag median −2.4 ms (train −2.5 ms). That is the render against its own charts,
    so a dataset check.
  - **A fix on the way:** an existing but undecodable keysound raised a `KeyError` in
    `truth_render`. It is now silent, as a missing keysound is (344aa84, with a test). One of
    the 60 songs has one.
- **osu!:**
  - `osu-add 0cccb0b8 40` gives the new search folder its own quota. 19 of the 26 sets have two
    4K charts, and 12 of those have at least 90 s of audio.
  - `tier_h_osu` now holds 72 songs (60 train, 12 held out). The 60 old items are
    byte-identical (checked by hash), and the convention stays the first build's.
  - `build_osu` now keeps the split metadata and records the addition, as the other sets do.
- **Size:** 2.5 GiB of new derived data before separations, below the 5 GB limit:
  - the items, 773 MiB;
  - the decoded-audio cache, 1.35 GiB;
  - osu!'s audio cache, 395 MiB.

### The gate margins (proposed)

Per set, candidate minus default, paired by song, with a 95 % bootstrap interval (seed 0). A gate
is lost when the interval's bound passes its margin: the lower bound for a rising measure, the
upper bound for a falling one. The train spread is `split_pool_sparse` (C's `e90_n80`) against
the default:
- BMS 51, osu! 60 and StepMania 33 songs from C's `c30_floor` scorecards;
- Clone Hero 40 from `shared/results/H/scorecard/tier_h_ch/20261213T085058Z_344aa84.json`.

| gate | margin | what a player would notice | train spread (change, per-song SD) |
|---|---|---|---|
| keysound precision 10 ms (BMS) | lower bound ≥ −0.005 | fixed by you | +0.0005 [−0.0005, +0.0015], SD 0.004 |
| flam rate (per 100 notes) | upper bound ≤ +0.1 | about one more flammed note per three-minute tier (3.3 onsets a second on train) | −0.0002 to −0.0015, SD ≤ 0.009 |
| gap violations a minute | upper bound ≤ +0.25 | about one more awkward gap a song | 0 in every set, SD 0 |
| hard limits (share of tiers clean) | lower bound ≥ 0 | every one: an unplayable spot | 0 in every set, SD 0 |
| tier order (share of songs) | lower bound ≥ −0.10 | a broken ladder; one net song in 30 to 40, two in 60 | +0.03 to +0.07, SD 0.17 to 0.36 |
| keysound timing p95 (BMS) | upper bound ≤ +1.0 ms | a fifth of the default's 5.2 ms, far inside judgement windows | +0.014 [−0.028, +0.076] ms, SD 0.21 ms |

- **Tier order's bounds** when k songs lose their order and none gain:
  - 33 songs: −0.091 at k = 1, −0.152 at k = 2;
  - 40 songs: −0.125 at k = 2;
  - 60 songs: −0.083 at k = 2, −0.117 at k = 3.

  Clone Hero has no whole-song ladder, so no tier order.
- **The run, once you fix the margins:** the scorecard on each set's held-out songs with
  `default,split_pool_sparse`, then `search_table.py confirm FILES --margins
  scripts/track_h/margins_h13.json`.
  - `confirm` is the held-out table plus BMS keysound precision per tier at 10, 20 and 50 ms
    (reported, not gated).
  - Without `--margins` the old rule holds.

### Question 1: the StepMania pack's human notes sit about 51 ms late

The build measures each song's human notes against our onset envelope, a dataset check made
for every set. The pack's median is **+50.6 ms**, against −2.0 ms for the train songs. I looked
into it with numbers only: no chart contents, and none of our charts.

- **The cause is the decoder.** All 33 songs are MP3, and every train song is Opus.
  - StepMania 5's `RageSoundReader_MP3` (branch `5_1-new`, read once from GitHub) decodes a
    CBR "Info" header frame as audio: 1152 samples of silence, "to match DWI/BASS". It skips
    a VBR "Xing" frame, and it never trims LAME's encoder delay.
  - ffmpeg (stage 0) drops the header frame and trims the delay (1105 samples here, 529 in
    two files).
- **The prediction from each file alone:** StepMania's start is later by ffmpeg's start trim,
  plus one frame when ffmpeg drops an Info header (ffmpeg's packets equal the tag's frame
  count).
  - 30 of 33 songs measure within 6 ms of it, median residual 0.0 ms. The other 3 are at
    −17.0, −13.9 and +17.3 ms. (Corrected in H14: this said 31 and 2.)
  - The one Info file at 0 ms is the one file where ffmpeg also decodes the header frame.
  - osu!'s train songs show no such split: MP3s with ffmpeg's trim at −20.8 and −24.5 ms,
    Ogg at −24.8 ms.
  - Tables: `shared/results/H/fresh/sm_mp3_sync.txt`, scripts beside it.
- **What it changes:**
  - Only these 33 songs' human note times. So closeness (reported, not gated) would be off
    by 51 ms; no gate uses human times.
  - But each excerpt is centred on the human notes, so a fix moves the excerpts by about
    51 ms, and with them the audio our pipeline separates. That is why StepMania's runs wait.
- **Options:**
  - **(a) A reader fix (I recommend it):** StepMania MP3s timed as StepMania decodes them,
    from the rule above. It comes from StepMania's source, not fitted to these songs, and no
    train song is affected (all Opus). Then the 33 are rebuilt, still held out, and run.
  - **(b) Leave them as built:** StepMania's closeness at 50 ms or less is meaningless for
    this pack.
  - **(c) A pack convention:** it could only be measured on these held-out songs, so it is
    against our rules.

### Question 2: osu! has 12 fresh songs, not 40

74 of the 100 sets the human downloaded were already in our download. Of the other 26, 7 lack
two 4K charts and 7 have less than 90 s of audio.

- With 12 songs, one song losing its tier order fails the −0.10 margin (bound −0.25 at k = 1).
- Options:
  - the human downloads another search, avoiding the beatmapsets we hold (`dedupe_osu.json`
    lists the duplicates' files);
  - or the osu! verdict rests on 12 songs.

The other three sets are not waiting on this.

### The queue

`queue6.sh` (scratchpad) runs profile `v3_layered` on the held-out songs, the profile every
train song was run with. It records throughput only:
- osu!'s 12, into `shared/cache/track_h/work_osu`;
- then BMS's 60, into `shared/cache/track_h/work_bms`.

One song per lock hold, at least 3 GB free before each song, and a 30 s pause after each
separation. No tracked file changes while it runs.

## H12: split version 2 and fresh held-out sets

### The split

The held-out songs had been looked at twice (deliverable 5 part 2, H11), so they join train
(docs/DECISIONS.md, 2026-12-13).

- **The registry:** `src/m2m/human/splits.json` lists the item ids of every song built so far.
  It holds ids, not titles, so nothing of osu! enters the repository.
- **The rule:** `m2m.human.build.split_of` makes a listed song train and **any other song held
  out from the moment it is built**. Version 1's hash rule stays as `split_v1`.
- **The conventions are frozen:** each set's convention stays measured on version 1's train
  songs (`build.convention_keys`). So songs added later never move it, nor the truth of the
  items built before. Every builder now uses it; osu! already kept its first build's.
- **`build_sets.py resplit`** rewrote every item's split in `case.json` and `index.json`. Every
  set's index now carries `"split": {"version": 2}`. The moves:

  | set | moved to train | train now |
  |---|---|---|
  | StepMania | 11 | 33 |
  | BMS | 19 | 51 |
  | Clone Hero | 12 | 40 |
  | osu! | 18 | 60 |

  `--split train` in `run_items.py`, `scorecard.py` and `score.py` now takes every one of them,
  and `--split heldout` only the new songs.
- **New songs are added, not rebuilt:**
  - `build_sets.py ch-add RAW` and `sm-add RAW COMMIT` (`sets.add_ch`, `sets.add_serenity_sm`)
    write only the new items, with the set's frozen convention.
  - A song with the same audio as an item already there is dropped.
  - The index keeps the set's metadata and gains an `additions` entry.
- Tests: `tests/test_human_splits.py`.

### The fresh held-out songs

| set | asked | got | from | downloaded |
|---|---|---|---|---|
| Clone Hero | 30 | **30** | Chorus Encore, `shared/datasets/h_chorus_raw_h12` | 370 MB, 49 requests |
| StepMania | 30 | **0** | OutFox Serenity: no new free-licensed song (below) | 5.8 MB, held back |
| BMS | 60 | **0** | Serenity and Bemuse: no new song | none |
| osu!mania 4K | 40 | waits | the human's download | |

In all, 376 MB downloaded, far below the 5 GB limit. Sources, requests and terms:
[H/sources.md](H/sources.md), "2026-12-13".

- **Clone Hero, by the first set's rules:**
  - full band (drums, guitar and bass at all four difficulties, vocals), 2 to 6 minutes;
  - full stems, all 30;
  - genre quotas: pop 6, electronic 5, rap 5, rock 14;
  - at most one song per artist.

  It also shares **no song and no artist** with the first 40. All 30 are built into `tier_h_ch`
  (now 70 songs: 40 train, 30 held out), with the frozen convention (+2.19 ms). Each item has
  4 to 6 stems. No item failed, and none had the same audio as another.
- **StepMania:**
  - Serenity's newest release is still v3.0s3, the one the set was built from.
  - Its unreleased branch `v3.5` adds 5 new songs with audio. Their `license.txt` is the
    OpenTaiko Default License: All Rights Reserved outside OpenTaiko, "you need to obtain the
    permission of the rights owner".
  - So they are not built into the set (question 1). Fetched and checked, 5.8 MB, in
    `shared/datasets/h_serenity_v35_raw`.
- **BMS:**
  - Bemuse's repository has not changed since 2016, and we hold all 42 of its songs.
  - Serenity's 10 BMS songs are in the set.
  - The BOF venue refuses agents by name and links to the artists' own hosts.
  - Bemuse's list of community music servers is a 404.

### Nobody looks at the new songs

- Their runs are only cached: `run_items.py ... --split heldout` with profile `v3_layered`, the
  profile every train song was run with. It records throughput only.
- No replay, scorecard, clip or chart of theirs is opened before the confirmatory run.
- The build logged each song's measured sync against its own chart (a dataset diagnostic, as
  for every set); nothing was compared with our charts.

### The queue

`queue5.sh` runs Clone Hero's 30 new songs into `shared/cache/track_h/work_ch`:
- one song per lock hold, with a 30 s pause after each separation;
- at least 3 GB free before each song.

Done, 2026-12-13, 00:55 to 04:41 UTC:
- all 30 runs ok, 6 to 11 minutes each (median 6.4);
- complete work dirs, with no empty file;
- no runner left.

Their runs are cached, and no result of theirs has been read.

### Questions for the coordinator

1. **StepMania and BMS need another source.** The same sources are exhausted. Options:
   - **The human downloads**, as with osu!:
     - StepMania: packs from StepMania Online, Club Fantastic (32 original tracks) or
       Sockpuppet: Song and Dance (8 songs, CC BY-SA 4.0). All three refuse agents or their
       download paths, so they are not mine to fetch.
     - BMS: entries of a BMS event (the BOF venue lists the artists' own links).

     Our readers take `.sm`/`.ssc` and `.bms`/`.bme`/`.pms` with keysounds. A folder of song
     folders under a new `shared/datasets/` directory is enough. `sm-add` exists; a BMS add is
     a short function on the same pattern, which I would write when the songs are there.
   - **The 5 OpenTaiko songs**, only if the human accepts local research use under that
     licence. If not, I delete the 5.8 MB.
2. **osu!:** when the human's 40 songs are there, tell me the directory. The builder grows the
   set, and every new song is held out from its first build.
3. **A gate margin for the confirmatory run** (H11, point 4): with 30 or more songs per set, a
   gate of "nothing that excludes zero" fails any real loss, however small. A margin fixed
   before the run (for example keysound precision at 10 ms may fall by at most 0.005) would
   keep it a statement about size.

## H11: the second look on the held-out songs

**This is the second look at these songs.** The first was deliverable 5, part 2. The coordinator
fixed the decision rule before any result:
- `mix_b_beats` if it loses no gate;
- else `mix_bv_beats` if it loses none;
- else neither, and the question goes back to the human.

Closeness is reported, not gated.

How it was run:
- replays only, on main 773b475;
- `default` is `split` 0.13.2; the candidates are from C's spec
  `shared/results/C/search_specs/c28_pool.json`;
- the same songs and gates as part 2 (osu!mania 4K 18, StepMania 11, BMS 19).

Results under `shared/results/H/scorecard/search/c28_pool/tier_h_{osu,sm,bms}/`:
`20261212T234052Z_773b475.json`, `20261212T234159Z_773b475.json` and
`20261212T234403Z_773b475.json`. Clone Hero:
`shared/results/H/scorecard/tier_h_ch/20261212T234441Z_773b475.json`. Full tables:
`scripts/track_h/search_table.py heldout FILE`.

### The rule's answer: `mix_b_beats`

Neither candidate loses a gate on any set, so by the rule the choice is `mix_b_beats`.

Closeness and overall, each candidate minus `default` (bold: the 95 % interval excludes zero):

| set (songs) | variant | F1 5 ms | F1 10 ms | F1 20 ms | F1 50 ms | overall |
|---|---|---|---|---|---|---|
| osu! (18) | `default` | 0.357 | 0.532 | 0.624 | 0.654 | 0.764 |
| | `mix_b_beats` | **+0.018** | **+0.032** | **+0.040** | **+0.044** | **+0.026** |
| | `mix_bv_beats` | **+0.013** | **+0.026** | **+0.033** | **+0.036** | **+0.022** |
| StepMania (11) | `default` | 0.561 | 0.595 | 0.596 | 0.603 | 0.910 |
| | `mix_b_beats` | +0.002 | +0.004 | +0.004 | +0.002 | **+0.009** |
| | `mix_bv_beats` | +0.000 | +0.003 | +0.003 | +0.001 | **+0.009** |
| BMS (19) | `default` | 0.428 | 0.536 | 0.580 | 0.588 | 0.915 |
| | `mix_b_beats` | **+0.016** | **+0.038** | **+0.038** | **+0.038** | **+0.019** |
| | `mix_bv_beats` | **+0.016** | **+0.037** | **+0.038** | **+0.038** | **+0.018** |

The gates, `mix_b_beats` minus `default`. `mix_bv_beats` is within 0.002 of it except osu!'s
tier order (+0.111), StepMania's flam rate (**−0.016**) and its gap violations (0):

| gate | osu! | StepMania | BMS |
|---|---|---|---|
| tier order | +0.056 | 0 | −0.053 [−0.158, +0.000]: one song |
| flam rate | −0.003 | **−0.020** (better) | 0 |
| gap violations | 0 | −0.023 | 0 |
| hard violations | 0 | 0 | 0 |
| keysound timing p95 | | | −0.05 ms [−0.15, +0.03] |
| keysound precision 10 ms | | | −0.0036 [−0.0081, +0.0002] |

Outside the gates:
- The ladder moves toward the human tiers on every set.
- StepMania: the hand-balance band falls by 0.055 (clear, both candidates), and precision at
  50 ms by 0.012 (clear for `mix_bv_beats` only).

### It passes narrowly

1. **The keysound gate passes by 0.0002.** That is the interval's upper bound at seed 0, the seed
   of every table. Its upper bound stays at or above zero for all of seeds 0 to 199.
   - The trim shrank the first look's loss by about a third: `win_mix`, against the old default,
     lost 0.005. It did not remove it.
   - At 20 and 50 ms: −0.0028 and −0.0021, not clear.
2. **Per tier, easy and normal still lose clearly** at 10 ms, and normal at 20 and 50 ms. The gate
   averages the tiers of a song. Below: BMS keysound precision per tier, each candidate minus
   `default`.

| tier | ms | default | mix_b_beats | mix_bv_beats |
|---|---|---|---|---|
| easy | 10 | 0.951 (n 19) | **-0.005 [-0.011, -0.001]** | **-0.005 [-0.011, -0.001]** |
| easy | 20 | 0.999 (n 19) | -0.003 [-0.008, +0.000] | -0.003 [-0.008, +0.000] |
| easy | 50 | 1.000 (n 19) | -0.002 [-0.006, +0.000] | -0.002 [-0.006, +0.000] |
| normal | 10 | 0.955 (n 19) | **-0.006 [-0.012, -0.001]** | **-0.005 [-0.012, -0.000]** |
| normal | 20 | 0.998 (n 19) | **-0.004 [-0.010, -0.001]** | **-0.004 [-0.009, -0.000]** |
| normal | 50 | 0.999 (n 19) | **-0.003 [-0.008, -0.000]** | -0.003 [-0.007, +0.000] |
| hard | 10 | 0.944 (n 19) | -0.003 [-0.007, +0.001] | -0.003 [-0.007, +0.001] |
| hard | 20 | 0.992 (n 19) | -0.003 [-0.006, +0.000] | -0.002 [-0.006, +0.000] |
| hard | 50 | 0.995 (n 19) | **-0.002 [-0.005, -0.000]** | -0.002 [-0.005, +0.000] |
| expert | 10 | 0.928 (n 19) | -0.000 [-0.005, +0.005] | -0.000 [-0.005, +0.005] |
| expert | 20 | 0.978 (n 19) | -0.001 [-0.005, +0.004] | -0.001 [-0.005, +0.004] |
| expert | 50 | 0.986 (n 19) | -0.001 [-0.005, +0.003] | -0.001 [-0.005, +0.003] |

3. **Two songs carry it.** Six (song, tier) pairs lose more than 0.01 at 50 ms, the same six in
   both candidates:
   - `0f4818be` in every tier: easy 1.000 → 0.965, normal → 0.959, hard → 0.976, expert → 0.976.
     - It is also the one song whose tiers fall out of order.
     - The pool lifts its easy tier from 0.69 to 1.18 times the human density, and normal from
       1.02 to 1.29.
     - The first look had it at −0.037 (against the old default); the tiers' mean here is
       about −0.031. The bass on
       beats barely moved it, and the vocals on beats not at all.
   - `e5fa7f2d` in hard (1.000 → 0.989) and expert (0.981 → 0.968).
   - `326806b4`, the first look's third song, no longer loses.

   The cut that matches both findings is the pool's admission in easy and normal: where the loss
   is, and where `0f4818be` gains the most notes. It would be chosen on train.
4. **More songs would likely fail this gate.**
   - The per-song spread of the difference is 0.0098, so the same −0.0036 would exclude zero at
     about 29 songs.
   - A gate of "loses nothing that excludes zero" gets stricter as the set grows.
   - For the next decision, a margin fixed in advance (for example, keysound precision at 10 ms
     may fall by at most 0.005) would make the gate a statement about size, not about the
     number of songs.

### Vocals' keep rule on Clone Hero (also a second look)

`split` 0.13.2 (vocals keep `first`) against `split_onset_gap_v9` (`confidence`), both with
`merge`. Guitar is identical in the two: every guitar cell is +0.000.

| songs | F1 5 ms | F1 10 ms | F1 20 ms | F1 50 ms | by name | flams | gap violations per min |
|---|---|---|---|---|---|---|---|
| all 12 | +0.001 | −0.004 | −0.003 | +0.002 | +0.001 | 0 → 0 | 0.69 → 0.56 |
| in sync, 9 | +0.002 | −0.003 | +0.001 | +0.004 | +0.003 | 0 → 0 | 0.67 → 0.61 |

- Nothing is clear, and flams are 0 in every tier of both, so the keep rule is neutral held out.
- The first look's 5 ms loss on the in-sync songs (−0.010, gap against no gap) comes from the
  merge, not from which onset is kept.

### Fresh held-out songs for the next decision

**After this look, every held-out song has been looked at twice.**
- They are tuning data now, and could join train once a fresh held-out set exists.
- Sizes: n = ((1.96 + 0.84) × SD / d)², 80 % power at a two-sided 5 %, where SD is the spread of
  the per-song paired difference on these songs.

| set | held out now | SD of the per-song difference | songs to see 0.02 | songs to see 0.01 | suggested |
|---|---|---|---|---|---|
| osu! | 18 | pool 0.040–0.043; `win` 0.004–0.005 | 31–37 | 124–146 | 40 |
| BMS | 19 | pool 0.052–0.057; `win` 0.010; keysound precision 0.010–0.012 | 53–65; keysound, to see 0.005: 31–45 | 209–259 | 60 |
| StepMania | 11 | 0.011–0.021 | 3–9 | 9–34 | 30 |
| Clone Hero | 12 | part gaps 0.009–0.023 | 2–11 | 6–42 | 30 |

The pool's effects are 0.02 to 0.05, so 0.02 sizes the osu! and BMS sets. StepMania and Clone
Hero's effects are 0.005 to 0.01, so their sets are sized near the 0.01 column. osu! needs the
human's download; the others come from the sources already in use.

## How to score a candidate (for track C)

Every song of every set has a cached run (profile `v3_layered`), listed in
`shared/cache/track_h/work_<set>/runs.jsonl`. The scorecard replays each variant from those runs
with `m2m.replay` and writes nothing to the work dirs.

1. **A spec**: JSON `{"name": N, "variants": {V: ["default", PARAMS]}}`.
   - PARAMS are split_v1 settings over `split`'s. Each key replaces split's whole, except
     `derive` and `ladder`, which merge.
   - Since main 96edd97, `default` is the osu! winner plus the onset gaps. So a pool
     candidate is `["default", {"mix_pool": "parts", "mix_pool_divisors": [1], ...}]`.
   - Example: `python scripts/track_h/search_specs.py pool` (`POOLS` in
     `scripts/track_h/search_specs.py`).
2. **Score the BMS train songs** (32), all variants in one run so that they are paired on the
   same songs:

   ```sh
   direnv exec . python scripts/track_h/scorecard.py shared/datasets/tier_h_bms \
     shared/cache/track_h/work_bms --spec SPEC.json --no-parts \
     --families timing,closeness,difficulty,playability,musicality
   ```

   - It takes a few minutes and writes
     `shared/results/H/scorecard/search/<name>/tier_h_bms/<UTC>_<sha>.json`.
   - Commit first: the stamp says `-dirty` otherwise.
   - Never pass `--split heldout`: the held-out songs are the second look, mine.
   - The same command works on `tier_h_osu`/`work_osu` and `tier_h_sm`/`work_sm`. osu!: the
     tables and aggregates are fine to read, the maps' contents are not.
3. **The table**: `python scripts/track_h/search_table.py heldout RESULT.json`.
   - The candidates against `default` at 5, 10, 20 and 50 ms, with the headlines and the
     search's gates: keysound p95 and precision at 10 ms on BMS, flams, gaps, hard violations
     and tier order.
   - Bold: the paired 95 % interval excludes zero. ✗: a gate lost.
   - Add `--against V` to compare with another variant.
4. **Where the stray notes are**: `Results(read_json(F)).per_song("keysound_precision_10ms",
   variant=V, kind="chart", group="whole", tier=T)` (`m2m.scorecard.table`) gives per song and
   tier. Held out, the loss sat in three songs and in easy and normal. A note far from any
   keysound shows at 50 ms as well as at 10.
5. **Clips**: `python scripts/track_h/clip_windows.py SPEC.json V WORK_DIR... --against default
   --tiers easy,normal`.

## The queue, 2026-12-12: two runners side by side

My stop of the first reordered queue (07:01) did not take: its guard read `/proc/PID/cmdline`
with `grep -q`, which fails on that file, so the kill never ran.
- **What happened:** until 17:40, two queues worked through the same lists: osu! held out, the
  rest of osu! train and BMS train.
- **Data:** none lost. Each song was separated once. The second runner waited on the heavy lock,
  then found all 7 stages cached and reused them (`runs.jsonl`: `reused` 7, nothing computed).
  No empty or partial cache files apart from the expected empty vocal candidate lists of
  instrumental songs.
- **Cost:** wall time, and a second waiter on the heavy lock behind each separation. That waiter
  held the lock only to check the cache, but tracks C and E may have waited a little longer.
- **Fixed:** the orphan was stopped and confirmed gone, and the guard is now `tr '\0' ' '` with
  `kill -0` after.

## Deliverable 5, part 2: the held-out ranking

The frozen candidates (`shared/results/H/search_specs/final3.json`), each against the old default
(main 74ab84d's `split`, before the winner), on every held-out song:
- osu!mania 4K: 18 songs;
- StepMania: 11 songs;
- BMS: 19 songs (single play).

The gates are the search's:
- tier order;
- `flam_rate`;
- gap violations;
- hard violations;
- keysound timing p95 and precision at 10 ms (BMS).

Closeness is the objective, reported at 5, 10, 20 and 50 ms.

Results under `shared/results/H/scorecard/search/final3/tier_h_{osu,sm,bms}/`:
`20261212T165321Z_ee9b31c.json`, `20261212T120335Z_859d699.json` and
`20261212T132106Z_ee9b31c.json`. Clone Hero's 12 held-out songs:
`shared/results/H/scorecard/search/gap/tier_h_ch/20261212T193429Z_ee9b31c.json`. Tables:
`scripts/track_h/search_table.py heldout FILE`.

### Summary

1. **`win` (the winner, now going into the default) holds on held-out songs.**
   - osu!: overall +0.010, closeness by name +0.011, difficulty +0.049, chord band +0.099, all
     clear.
   - BMS: +0.006 at every tolerance.
   - StepMania loses 0.008 to 0.009 at every tolerance, as on train (reported beside).
   - No gate lost on any set.
2. **`win_mix` gains the most, but loses one gate.**
   - Closeness at 5, 10, 20 and 50 ms: osu! +0.023 to +0.052; BMS +0.023 to +0.046.
   - StepMania ties (−0.003 to −0.005, not clear).
   - Overall: osu! +0.039, BMS +0.021.
   - **BMS keysound precision at 10 ms: −0.005 [−0.010, −0.000]**, lost; −0.004 at 20 and 50 ms
     too. Timing p95 is unchanged (4.89 → 4.83 ms). On train it was −0.004, not clear.
   - Three songs carry the loss (−0.037, −0.031, −0.019). Their drop is as large at 50 ms as at
     10, so a few added notes sit far from any keysound: false notes, not late ones. It is
     largest in easy and normal (−0.006 and −0.008), smallest in expert (−0.002).
   - By the plan's rule, `win_mix` does not reach the default as it stands (question 1).
3. **The guitar gap holds:** F1 at 50 ms +0.006 (train +0.007; not clear on 12 songs), precision
   +0.020 (clear), flams 3.5 → 0 per 100 in expert, gap violations 9.1 → 1.6 per minute. Nothing
   lost at 5 or 10 ms.
4. **The vocal gap removes flams and gaps again**, ties at 50 ms (+0.003), and wins by name
   (+0.005, clear). On the in-sync songs it loses 0.010 at 5 ms, at the edge of clear
   (question 2).

### Tables

**`win` minus the old default, held-out songs** (paired by song; bold: the interval excludes zero; ✗: a gate lost):

| key | osu!mania 4K (18) | StepMania (11) | BMS (19) |
|---|---|---|---|
| closeness F1 5 ms (density) | +0.001 [−0.001, +0.004] | **−0.008 [−0.014, −0.003]** | **+0.006 [+0.003, +0.011]** |
| closeness F1 10 ms (density) | +0.001 [−0.001, +0.003] | **−0.008 [−0.014, −0.003]** | **+0.006 [+0.002, +0.011]** |
| closeness F1 20 ms (density) | +0.001 [−0.001, +0.003] | **−0.008 [−0.014, −0.003]** | **+0.006 [+0.002, +0.011]** |
| closeness F1 50 ms (density) | +0.001 [−0.001, +0.003] | **−0.009 [−0.015, −0.003]** | **+0.006 [+0.002, +0.010]** |
| closeness F1 50 ms (name) | **+0.011 [+0.003, +0.019]** | −0.007 [−0.017, +0.001] | +0.006 [−0.001, +0.013] |
| precision 50 ms (density) | **+0.005 [+0.001, +0.010]** | **−0.016 [−0.028, −0.005]** | −0.003 [−0.008, +0.003] |
| recall 50 ms (density) | **−0.003 [−0.007, −0.000]** | **+0.013 [+0.005, +0.025]** | **+0.018 [+0.010, +0.028]** |
| ladder_log_err | **−0.034 [−0.056, −0.013]** | **+0.052 [+0.002, +0.103]** | −0.008 [−0.050, +0.031] |
| ladder_ratio_expert | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] |
| difficulty headline (sr_1lane band) | **+0.049 [+0.023, +0.079]** | **−0.029 [−0.052, −0.009]** | −0.000 [−0.000, +0.000] |
| musicality headline | **+0.001 [+0.000, +0.002]** | **+0.011 [+0.002, +0.026]** | **−0.004 [−0.007, −0.002]** |
| overall (equal weights) | **+0.010 [+0.005, +0.017]** | −0.005 [−0.011, +0.001] | +0.001 [−0.000, +0.002] |
| chord_share, band score | **+0.099 [+0.086, +0.115]** | **−0.164 [−0.209, −0.104]** | **−0.065 [−0.085, −0.043]** |
| hand_balance, band score | −0.015 [−0.093, +0.068] | **−0.074 [−0.155, −0.002]** | **−0.062 [−0.088, −0.032]** |
| tier_order_ok (gate) | +0.056 [+0.000, +0.167] | +0.000 [+0.000, +0.000] | −0.053 [−0.158, +0.000] |
| flam_rate (whole) (gate) | +0.004 [−0.004, +0.016] | −0.003 [−0.008, +0.000] | +0.000 [+0.000, +0.000] |
| gap_violations_per_min (whole) (gate) | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] |
| hard_ok (whole) (gate) | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] |
| keysound_timing_p95_ms (gate) |  |  | −0.001 [−0.002, +0.000] |
| keysound_precision_5ms |  |  | +0.001 [−0.001, +0.003] |
| keysound_precision_10ms (gate) |  |  | +0.000 [−0.001, +0.001] |
| keysound_precision_20ms |  |  | −0.000 [−0.001, +0.000] |
| keysound_precision_50ms |  |  | −0.000 [−0.001, +0.000] |

**`win_mix` minus the old default, held-out songs** (paired by song; bold: the interval excludes zero; ✗: a gate lost):

| key | osu!mania 4K (18) | StepMania (11) | BMS (19) |
|---|---|---|---|
| closeness F1 5 ms (density) | **+0.023 [+0.008, +0.041]** | −0.005 [−0.013, +0.004] | **+0.023 [+0.013, +0.036]** |
| closeness F1 10 ms (density) | **+0.038 [+0.021, +0.060]** | −0.003 [−0.014, +0.009] | **+0.044 [+0.024, +0.068]** |
| closeness F1 20 ms (density) | **+0.047 [+0.030, +0.068]** | −0.003 [−0.014, +0.009] | **+0.046 [+0.025, +0.069]** |
| closeness F1 50 ms (density) | **+0.052 [+0.035, +0.071]** | −0.004 [−0.013, +0.007] | **+0.045 [+0.024, +0.068]** |
| closeness F1 50 ms (name) | **+0.062 [+0.044, +0.080]** | −0.004 [−0.016, +0.010] | **+0.049 [+0.029, +0.071]** |
| precision 50 ms (density) | −0.008 [−0.024, +0.007] | **−0.032 [−0.052, −0.013]** | +0.008 [−0.004, +0.020] |
| recall 50 ms (density) | **+0.072 [+0.045, +0.102]** | **+0.028 [+0.016, +0.042]** | **+0.075 [+0.048, +0.107]** |
| ladder_log_err | **−0.188 [−0.239, −0.137]** | +0.006 [−0.056, +0.072] | **−0.064 [−0.127, −0.001]** |
| ladder_ratio_expert | **+0.076 [+0.048, +0.107]** | **+0.067 [+0.031, +0.113]** | **+0.081 [+0.043, +0.125]** |
| difficulty headline (sr_1lane band) | **+0.077 [+0.045, +0.110]** | **−0.027 [−0.045, −0.010]** | **+0.006 [+0.001, +0.013]** |
| musicality headline | **+0.062 [+0.032, +0.096]** | **+0.059 [+0.002, +0.141]** | **+0.057 [+0.026, +0.090]** |
| overall (equal weights) | **+0.039 [+0.028, +0.051]** | +0.006 [−0.007, +0.025] | **+0.021 [+0.012, +0.029]** |
| chord_share, band score | **+0.105 [+0.096, +0.119]** | **−0.196 [−0.253, −0.125]** | **−0.055 [−0.076, −0.034]** |
| hand_balance, band score | +0.107 [−0.005, +0.216] | **−0.145 [−0.222, −0.070]** | **−0.069 [−0.109, −0.025]** |
| tier_order_ok (gate) | +0.111 [+0.000, +0.278] | +0.000 [+0.000, +0.000] | −0.053 [−0.263, +0.105] |
| flam_rate (whole) (gate) | +0.001 [−0.010, +0.015] | **−0.025 [−0.049, −0.006]** | +0.000 [+0.000, +0.000] |
| gap_violations_per_min (whole) (gate) | +0.000 [+0.000, +0.000] | −0.023 [−0.068, +0.000] | +0.000 [+0.000, +0.000] |
| hard_ok (whole) (gate) | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] |
| keysound_timing_p95_ms (gate) |  |  | −0.057 [−0.163, +0.014] |
| keysound_precision_5ms |  |  | −0.002 [−0.008, +0.004] |
| keysound_precision_10ms (gate) |  |  | **−0.005 [−0.010, −0.000] ✗** |
| keysound_precision_20ms |  |  | **−0.004 [−0.009, −0.000]** |
| keysound_precision_50ms |  |  | **−0.004 [−0.008, −0.000]** |

Default values (held out): osu!mania 4K F1 50 0.653, overall 0.754; StepMania F1 50 0.611, overall 0.915; BMS F1 50 0.583, overall 0.915.

**The gaps on Clone Hero's held-out songs** (12 songs; in sync: 9), `gap35_confident` minus `piano35`:

| key | guitar | vocals |
|---|---|---|
| F1 50 ms by density (objective) | 0.537 → +0.006 [−0.001, +0.012] | 0.638 → +0.003 [−0.001, +0.008] |
| F1 5 ms | 0.131 → −0.000 [−0.005, +0.004] | 0.138 → −0.007 [−0.017, +0.001] |
| F1 10 ms | 0.249 → +0.003 [−0.002, +0.008] | 0.283 → −0.007 [−0.020, +0.004] |
| F1 20 ms | 0.401 → +0.007 [−0.001, +0.016] | 0.460 → −0.011 [−0.030, +0.004] |
| F1 50 ms by name | 0.521 → +0.001 [−0.013, +0.012] | 0.642 → **+0.005 [+0.001, +0.009]** |
| precision 50 ms | 0.571 → **+0.020 [+0.011, +0.030]** | 0.637 → −0.004 [−0.030, +0.012] |
| recall 50 ms | 0.527 → −0.006 [−0.014, +0.001] | 0.651 → +0.010 [−0.008, +0.036] |
| flams per 100, expert | 3.510 → **−3.510 [−5.200, −2.080]** | 2.577 → **−2.577 [−3.941, −1.380]** |
| gap violations per minute | 9.146 → **−7.542 [−11.083, −4.188]** | 7.250 → **−6.562 [−9.562, −4.271]** |
| F1 5 ms, in sync | 0.134 → −0.002 [−0.008, +0.003] | 0.135 → **−0.010 [−0.023, −0.000]** |
| F1 10 ms, in sync | 0.241 → +0.000 [−0.004, +0.005] | 0.274 → −0.011 [−0.029, +0.002] |

### Questions for the coordinator

1. **`win_mix` and the keysound gate.** The pool's false notes are few, but the gate is lost on
   held-out songs. For C, before another look:
   - admit the parts' onsets on beats only (`mix_pool_divisors: [1]`);
   - or with a confidence floor of their own;
   - or only in hard and expert, where the loss is smallest and the density gap largest.

   A revised pool would be chosen on the train songs. Its held-out result would be a second
   look at these songs, and I would report it as such.
2. **The vocal gap's keep rule.** On train, `confidence` was the vocal setting with the lowest
   5 and 10 ms (in sync −0.004 and −0.003), and `first` and `grid` cost nothing there. Held out,
   `confidence` loses 0.010 at 5 ms. If `onset_gap_keep` were per part, like C's
   `onset_gap_same_position`, vocals could keep `first` with `merge`. On train that gave +0.006
   at 50 ms, +0.005 by name (clear), flams 0, and 5 and 10 ms unchanged. A small point: the
   decision on playability stands either way.

Not rebased since 74ab84d: the ranking needed the old default as `default`. I rebase when you
say C's commits have landed. The queue goes on with the rest of the osu! and BMS train songs,
one per lock hold.

## Deliverable 5, part 1: the onset gap, C's denser pool, `keys.voices` (train songs)

The held-out ranking (part 2) waits for the human's answer on the winner. The candidates are
frozen in `shared/results/H/search_specs/final3.json`. The held-out songs are being separated
(StepMania 6 of 11, then BMS 19, then osu! 18).

On main 74ab84d: piano's gap is in the default, and split_v1 0.13.0 has the pool.

### Summary

1. **A better candidate: the winner with C's `mix_parts` pool** (`final3.json`, `win_mix`):
   - closeness gains at 5, 10, 20 and 50 ms on all three sets;
   - every gate passed on all three, the BMS keysound gate included;
   - it also removes the winner's StepMania loss.

   It needs its own clips (below).
2. **`keys.voices: position`** brings the winner's chord share into osu!'s band. Over
   `win_mix` it adds nothing: the denser pool does that already. Not proposed.
3. **Guitar's onset gap:** `gap35_confident` (35 ms, `confidence`, `merge`) wins Clone Hero's
   guitar closeness (+0.007 [+0.003, +0.012]) and loses no gate. Its `merge` conflicts with
   piano's `keep`, and that rule is one setting for every part (question 1).
4. **The vocal gap** ties the objective (+0.006, interval touching zero) and wins by name. It
   takes flams and gap violations to the human charts' level. My recommendation is to take it
   (question 2).
5. **Piano's gap in the default** loses nothing on Clone Hero (3 songs with a human piano
   chart): flams 0.21 → 0 per 100.

### 1. C's denser whole-song pool (spec `pool.json`, then `final3.json`)

C's three options, over the default and over the winner. Train songs: osu! 23, StepMania 22,
BMS 10.

| option, over the default | osu! F1 50 / overall | StepMania F1 50 / overall | BMS F1 50 / overall | gates lost |
|---|---|---|---|---|
| `mix_parts` (beats and 8ths) | **+0.039 / +0.022** | **+0.036 / +0.022** | **+0.027 / +0.015** | none |
| `mix_parts16` (and 16ths) | **+0.044 / +0.027** | **+0.045 / +0.023** | **+0.024 / +0.016** | osu! flams and gaps; BMS keysound precision at 10 ms (−0.016) |
| `mix_floor03` (floor 0.3) | **+0.032 / +0.018** | **+0.026 / +0.011** | **+0.049 / +0.020** | BMS keysound precision at 10 ms (−0.005) |

The same holds over the winner. **The winner with `mix_parts` (`win_mix`) minus the default**,
paired by song (bold: the interval excludes zero):

| key | osu!mania 4K (23) | StepMania (22) | BMS (10) |
|---|---|---|---|
| closeness F1 by density, 5 / 10 / 20 / 50 ms | **+0.029 / +0.037 / +0.039 / +0.041** | **+0.029 / +0.030 / +0.033 / +0.031** | **+0.025 / +0.028 / +0.028 / +0.027** |
| closeness F1 50 ms by name | **+0.061** | **+0.032** | **+0.030** |
| precision / recall at 50 ms | +0.001 / **+0.054** | **−0.015 / +0.083** | −0.009 / **+0.054** |
| expert onsets, ours / human's | **0.62 → 0.67** | **0.70 → 0.83** | **0.44 → 0.48** |
| `ladder_log_err` | **−0.184** | −0.018 | −0.076 |
| difficulty / musicality headlines | **+0.014 / +0.108** | **−0.054 / +0.068** | −0.013 / **+0.044** |
| overall (equal weights) | **+0.033** (0.864 → 0.897) | +0.009 (0.909 → 0.918) | **+0.013** (0.836 → 0.850) |
| `chord_share` / `hand_balance` band scores | **+0.054 / +0.076** | **−0.091 / −0.067** | (7 keys) |
| gates: flams, gaps, hard, tier order | none lost (flams lower) | none lost (flams lower; tier order −0.045, not clear) | none lost |
| keysound p95; precision at 5 / 10 / 20 / 50 ms (gates) | | | 5.25 → 4.79 ms; −0.005 / −0.004 / −0.003 / −0.003, none clear |

- **Where the gain comes from:** the parts' onsets on beats and 8ths. Recall rises (+0.05 to
  +0.08 at 50 ms) at nearly the same precision. The gain holds at 5 ms (+0.025 to +0.029), so the
  added notes are on time.
- **StepMania** still prefers fewer chords and lower difficulty. With the pool, its closeness
  and overall improve on the default's.
- **16ths and the lower floor** add flams or keysound misses: not proposed.

**Clips for `mix_parts`** (`win_mix` against `win`; osu! train songs; `clip_windows.py`):

| # | work dir | tier | window | what changes | listen for |
|---|---|---|---|---|---|
| 5 | `f0e857eb9f87060b` | expert | 7.9–22.9 s | 56 → 93 positions, 76 → 132 notes | Do the added notes land on sounds you hear (the parts' onsets on beats and 8ths)? |
| 6 | `291cdd82c8ca2f23` | expert | 2.6–17.6 s | 53 → 78 positions, 68 → 115 notes | the same, on another song |
| 7 | `a0d52e5059cbc134` | hard | 29.7–44.7 s | 56 → 70 positions, 76 → 91 notes | Is hard still hard? |

### 2. `keys.voices: position` (spec `voices.json`, then `final3.json`)

Over the winner alone, on osu!:
- the chord-share band score goes 0.963 → 0.990 (clear);
- expert chord share goes 0.36 → 0.41;
- the songs under osu!'s band go 5 → 1 at hard and 3 → 1 at expert;
- hand balance improves at hard and expert (clear).

Only lanes move, and no gate is lost on any set. StepMania loses (chord band −0.044, hand
balance −0.051).

Over `win_mix` it adds nothing clear: chord band 0.989 → 0.991, hand balance band 0.959 →
0.940. The denser pool gives more positions with two voices by itself. **Not proposed with
the pool.**

If the pool is not taken, `win_voices` is the variant to clip:
- `064941a7558d85ea`, hard, 21.8–36.8 s: the same 102 positions, 137 → 162 notes;
- `f9c2b2ab5d947cee`, expert, 27.8–42.8 s: 148 → 173 notes.

### 3. The onset gap on Clone Hero (28 train songs; spec `gap.json`)

Each of C's six gap settings on guitar alone and on vocals alone, against `piano35` (piano's
setting of the default). The whole-song charts are identical in every variant.
- Results: `shared/results/H/scorecard/search/gap/tier_h_ch/20261212T095255Z_af6c933.json`;
  tables with `search_table.py gap_guitar|gap_vocals ... --against piano35 --only guitar_`.
- In sync: the 21 songs within 5 ms of their own sync (5 and 10 ms only).
- Bold: the paired interval excludes zero.

**Guitar** (objective: F1 at 50 ms by density):

| setting (ms, keep, one position) | F1 50 density | F1 5 / 10 / 20 (all) | F1 5 / 10 (in sync) | F1 50 by name | precision / recall 50 | flams per 100 (expert) | gaps per min |
|---|---|---|---|---|---|---|---|
| piano35 (no guitar gap) | 0.442 | 0.082 / 0.158 / 0.290 | 0.093 / 0.177 | 0.417 | 0.506 / 0.417 | 0.68 (2.71) | 5.42 |
| gap20 (first, merge) | −0.000 | 0 / −0.001 / 0 | 0 / −0.001 | **−0.001** | +0.003 / −0.001 | **0.59** (2.37) | **4.00** |
| gap35 (first, merge) | +0.005 | 0 / −0.003 / −0.002 | +0.002 / −0.001 | −0.003 | **+0.023** / −0.005 | **0** | **0.78** |
| **gap35_confident (confidence, merge)** | **+0.007 [+0.003, +0.012]** | −0.003 / −0.004 / −0.002 | −0.001 / −0.001 | −0.001 | **+0.014** / +0.003 | **0** | **1.01** |
| gap35_confident_chords (confidence, keep) | −0.000 | **−0.002 / −0.003 / −0.004** | **−0.002** / −0.001 | **−0.004** | **+0.007 / −0.005** | **0** | **3.95** |
| gap35_grid (grid, merge) | −0.004 | +0.002 / +0.002 / −0.005 | +0.005 / +0.005 | **−0.013** | **+0.018 / −0.016** | **0** | **0.90** |
| gap35_grid_chords (grid, keep) | −0.006 | 0 / 0 / **−0.007** | +0.001 / +0.001 | **−0.013** | +0.005 / **−0.012** | **0** | **3.84** |

**Vocals** (objective: F1 at 50 ms by density):

| setting | F1 50 density | F1 5 / 10 / 20 (all) | F1 5 / 10 (in sync) | F1 50 by name | flams per 100 (expert) | gaps per min |
|---|---|---|---|---|---|---|
| piano35 (no vocal gap) | 0.526 | 0.101 / 0.202 / 0.363 | 0.104 / 0.208 | 0.538 | 0.73 (2.92) | 5.21 |
| gap20 | +0.002 | +0.001 / 0 / −0.002 | +0.001 / 0 | 0 | **0.40** (1.60) | **1.71** |
| gap35 | +0.006 | 0 / +0.001 / −0.001 | +0.001 / 0 | **+0.005** | **0** | **0.45** |
| gap35_confident | +0.007 [−0.001, +0.018] | −0.004 / −0.003 / −0.005 | −0.004 / −0.003 | **+0.007** | **0** | **0.46** |
| gap35_confident_chords | +0.006 | −0.003 / −0.003 / −0.005 | −0.003 / −0.003 | **+0.005** | **0** | **3.95** |
| gap35_grid | +0.005 | +0.002 / +0.002 / −0.003 | +0.002 / +0.002 | +0.002 | **0** | **0.49** |
| gap35_grid_chords | +0.001 | +0.001 / +0.002 / −0.001 | +0.001 / +0.003 | +0.002 | **0** | **3.90** |

**The human charts** (the same 28 songs) have no guitar or vocal flams at all, and 0 to 0.18 gap
violations per minute. Ours have about 5 in both parts. With `keep`, the onsets of one grid
position stay apart in time (a strum), and the gap violations stay near 4 per minute.

**The timing guard** (Tier B tight truth, C's runs, not rerun; `scripts/track_h/tight_gate.py`):
C's six profiles against `split` on the Slakh test split and B's rock, true and separated stems,
per tier.
- **Expert** (rule 2's tier): no profile loses. `gap35_confident` wins F1 tight at 10 ms on the
  Slakh test split with both stem kinds (+0.013 and +0.010) and ties rock. Timing p95 is never
  clearly worse.
- **Other tiers:** `gap35_confident` loses one cell, rock separated at normal (F1 tight
  −0.005). `gap35_confident_chords` loses three, rock at normal and hard (−0.003 to −0.004).
- **Vocals** have no truth on these sets. Their timing view is Clone Hero's 5 and 10 ms on the
  in-sync songs: no clear change for any setting.

**Piano, the new default** (`piano35` against the default of before; 3 songs with a human piano
chart):
- F1 at 50 ms +0.001 [0.000, +0.002];
- 5 to 20 ms unchanged;
- flams 0.21 → 0 per 100 (expert 0.84 → 0);
- gap violations 3.5 → 3.2 per minute.

Under `merge` (from the `guitar_gap35_confident` run, where the rule is shared), on the same 3
songs:
- piano F1 at 50 ms +0.001;
- at 10 ms −0.014 [−0.028, 0.000];
- gap violations 3.2 → 1.9 per minute.

Too few songs to judge. C's Slakh result favoured `merge` for piano (rule 2's larger gain).

### Tools added

- `search_specs.py`: `gap`, `voices`, `pool` and `final3`.
- `search_table.py`: `gap_guitar` and `gap_vocals`, `--only`, and `--in-sync` (Clone Hero
  songs within 5 ms of their own sync).
- `tight_gate.py`: Tier B tight truth on C's results, any part and tier.

### Questions for the coordinator

1. **Guitar's gap and the shared rule.** Guitar wins with `merge`, and piano's default has
   `keep`. Either:
   - move piano to `merge` too: `split_onset_gap35_confident`, which passed C's rules 1 and 2
     for piano with the larger gain;
   - or make `onset_gap_same_position` per part (a small change for C).

   Then `onset_gap_ms: {piano: 35, guitar: 35}` with `confidence`. `keep` for guitar ties the
   objective and loses a little at 5 to 20 ms: not proposed.
2. **Vocals:** take `{vocals: 35}` with the same rule? It ties the objective, wins by name, and
   brings flams and gap violations to the human charts' level. By rule 3 a tie keeps the
   default, so this is a playability call.
3. **The candidates for the ear and the held-out ranking:** the winner (clips 1 to 4, cut) and
   the winner with `mix_parts` (clips 5 to 7, to cut). I would rank `default`, `win` and
   `win_mix` on the held-out songs once the human has answered.

A small note for C: `profiles/split_mix_parts16.yaml` sets `mix_pool_divisors` twice. The later
`[1, 2, 4]` wins, but a strict YAML loader would refuse the file.

## Deliverable 4: the ladder and 4-key searches (train songs), and the next table

On main 6099cfe: C's version 7 default (4 keys, `pattern`) and E's version 5. Every run was
refreshed on this code; the stems are cached, so nothing was separated again.

**The search.**
- **Songs:** train only.
  - osu!mania 4K: 23 songs, the target (the human: "feel like osu!mania 4K");
  - StepMania: 22 songs, reported beside;
  - BMS: 10 songs, for the timing gate on exact keysound truth.
- **Variants:** each is the default profile with selector settings over it, replayed on the
  cached runs (`m2m.replay`), so no time moves and no event is made.
  - Specs: `scripts/track_h/search_specs.py` writes `shared/results/H/search_specs/*.json`.
  - Scoring: `scripts/track_h/scorecard.py --spec`.
  - Tables: `scripts/track_h/search_table.py` (objective and gates against the default, paired
    by song).
- **Gates,** as in the plan: the variant may not be worse than the default with the paired
  interval excluding zero on any of these:
  - keysound timing p95 and precision at 10 ms (BMS);
  - `flam_rate`;
  - gap violations;
  - hard violations;
  - `tier_order_ok`.
- **Results:** `shared/results/H/scorecard/search/<search>/<set>/`. The final table is under
  `final2/`.

### The winner (both searches; every gate passed on all three sets)

| setting | default | winner |
|---|---|---|
| whole-song tier targets (heuristic_v1 `tiers`, notes per second; easy / normal / hard / expert) | 1.5 / 3 / 5 / 7.5 | 1.875 / 3.75 / 6.25 / 7.5 |
| `keys.chord_share` (easy / normal / hard / expert) | 0.15 / 0.2 / 0.25 / 0.3 | 0.17 / 0.32 / 0.43 / 0.45 (the osu! band's middle) |
| `keys.max_keys` | 2 / 2 / 3 / 3 | unchanged |
| `keys.weights` (over `pattern`'s) | balance 0.6, one_hand 0.6 | balance 2.4, one_hand 1.2 |

The spec is `shared/results/H/search_specs/final2.json`, variant `win_keys_e7.5`. The part maps
are unchanged: replays compared chart by chart.

**The winner minus the default, paired by song** (bold: the interval excludes zero):

| key | osu!mania 4K (23) | StepMania (22, beside) | BMS (10) |
|---|---|---|---|
| closeness F1 50 ms, by density (headline) | +0.002 [−0.002, +0.006] | **−0.010** [−0.017, −0.004] | +0.001 |
| closeness F1 50 ms, by name | **+0.021** [+0.014, +0.029] | **−0.009** | +0.000 |
| `ladder_log_err` | **−0.078** [−0.104, −0.054] | **+0.049** | −0.001 |
| difficulty headline | **+0.007** | **−0.062** | **−0.003** |
| musicality headline | **+0.025** [+0.011, +0.041] | 0.000 | +0.001 |
| `chord_share` band score | **+0.027** [+0.019, +0.034] | **−0.043** | (7 keys: not comparable) |
| `hand_balance` band score | +0.017 [−0.041, +0.078] | −0.013 | (not comparable) |
| `anchor_rate`, `jack_rate` band scores | **+0.002**, 0 (inside the band before and after) | 0, 0 | |
| lane contour agreement / reversal rate | +0.006 / −0.010 | −0.010 / +0.016 | **+0.061** / −0.046 |
| lane repeat agreement | **−0.092** [−0.212, −0.011] | −0.018 | **+0.071** |
| overall (equal weights) | **+0.007** (0.864 → 0.870) | **−0.015** (0.909 → 0.895) | −0.001 |
| gates: timing p95, flams, gaps, hard, tier order | equal or better | equal, except `tier_order_ok` −0.136 [−0.273, 0.000] (not clear: 3 more songs of 22) | p95 4.98 against 5.25 ms; the rest equal |

**The winner's 4-key charts on osu!** (default → winner; easy / normal / hard / expert):

| key | values | osu! train band |
|---|---|---|
| `chord_share` | 0.14 → 0.15 / 0.19 → 0.27 / 0.23 → 0.36 / 0.27 → 0.36 | 0.02–0.26 / 0.14–0.34 / 0.29–0.50 / 0.26–0.58 |
| `anchor_rate` | 0 / 0 / 0.7 → 1.1 / 2.9 → 3.3 | 0 / 0–2.5 / 0–17.8 / 3.6–29.4 |
| `jack_rate` | 0 / 0 / 0 / 0.03 → 0.07 | 0 / 0 / 0–2.5 / 0–11.2 |
| `hand_balance` | 0.92 → 0.94 / 0.95 → 0.96 / 0.96 → 0.96 / 0.96 → 0.96 | 0.91–0.96 / 0.94–0.97 / 0.95–0.98 / 0.95–0.98 |

**The costs:**
- **Lane repeats on osu!:** where the human chart repeats a lane, ours stays less often (0.12
  → 0.03). More chords give a repeated sound another lane.
- **StepMania:** its charts are sparser at easy, use fewer chords (under 16 %) and less even
  hands. The two games disagree; StepMania is reported, not targeted.

### The ladder search

1. **C's ladder** (heuristic_v1 `ladder`: easy at `easy_nps`, expert every eligible position,
   the middle bent by `curve`). Grids: `easy_nps` 0.75 to 1.5 and `curve` 0.25 to 1.25.
   It loses on osu! and on BMS at every setting, clearly. On osu! with easy 1, curve 0.6:
   - ladder error +0.22;
   - closeness by name −0.07;
   - difficulty −0.13;
   - musicality −0.04.

   On StepMania it fixes easy (1.62 → 1.06× the human) and the spread (band score 0.82 →
   1.00), but its middle tiers fall to 0.70 to 0.76× the human, and no curve lowers the
   ladder error clearly. Curve 0.25 loses the tier-order gate. Its sparse easy is
   StepMania's, not osu!'s.
2. **osu!'s charts are denser than ours at every tier:** 0.55 / 0.61 / 0.66 / 0.62 of their
   onsets. Their spread is narrower (band 0.70 to 1.33 against StepMania's 1.10 to 2.02).
   - So the default's fixed targets were scaled (×1.25, ×1.5, ×2, expert at its target or at
     every eligible position).
   - ×1.25 is the largest scale that keeps osu!'s spread inside its band. It also loses no
     gate on StepMania: ×1.5 and ×2 lose `tier_order_ok` there.
   - Expert scaled took onsets under 35 ms apart on three songs (gap violations, all in
     expert). Kept at 7.5, it gives the same gains with no gap violation (`final2`).
3. **Expert cannot reach the human density.** Expert is 0.63× osu!'s, 0.71× StepMania's and
   0.49× BMS's, under any setting. It already takes nearly every eligible position.
   - The whole-song pool is the lattice's own events (heuristic_v1 on the grid, confidence ≥
     0.5), without the split-only events of the parts.
   - The event ceiling (recall at 50 ms 0.97) says the onsets are there.
   - This is the largest closeness gap left, and it is upstream of every setting searched here
     (for track C: a denser eligible pool for the whole-song charts).

### The 4-key search (`pattern`, toward osu!mania 4K)

- **The default `pattern` was already inside osu!'s band** for jacks, anchors and flams. Its
  chords were at or under the band's bottom at hard and expert.
- **Stage 1** (`keys1`): the chord caps (C's, the band's middle, its top, free) by `max_keys`
  (2/2/3/3, 2/3/3/4).
  - The middle caps bring chord share into the band: band score 0.94 → 0.97, clear.
  - The top caps and free chords overshoot at easy.
  - `max_keys` changes nothing: chords are limited by the sounds a note merges, not by the
    cap.
  - Hand balance dropped (−0.06, clear).
- **Stage 2** (`keys2`, over the ladder winner): `balance` 0.6 / 1.2 / 2.4 by `one_hand` 0.6 /
  1.2 by `direction` 0.3 / 1.0.
  - Balance 2.4 with one_hand 1.2 restores the hand balance (+0.03 over the ladder winner)
    and keeps the contour.
  - A higher `direction` weight lowers the hand balance and the contour.

### Clips for the human (osu! train songs; the coordinator or C cuts them)

Default against the winner (`final2.json`, `win_keys_e7.5`). Windows from
`scripts/track_h/clip_windows.py`. The work dirs are under `shared/cache/track_h/work_osu/`.

| # | work dir | tier | window | what changes | listen for |
|---|---|---|---|---|---|
| 1 | `9d5781cddb5fe084` | normal | 14.6–29.6 s | 45 → 60 positions, 57 → 76 notes | Is normal still normal with a quarter more notes and some chords? |
| 2 | `357d2df746e44d49` | hard | 19.1–34.1 s | 87 → 110 positions, 112 → 172 notes | Do the added chords land on accents, as osu! hard does? |
| 3 | `f9c2b2ab5d947cee` | expert | 27.4–42.4 s | the same 91 positions, 128 → 147 notes | The chords and lanes alone: chords where several sounds hit. |
| 4 | `41f60d42a8516530` | expert | 33.3–48.3 s | the same 175 notes, lanes moved | The lanes alone: the hands even. |

### The instrument headline (Clone Hero, 10 train songs, the default)

Results: `shared/results/H/scorecard/tier_h_ch/20261212T055629Z_25699df.json`. Groups:
`scripts/track_h/ch_groups.py`. Of the 10 songs, 3 have their sync more than 5 ms off and 2 are
Harmonix-credited.

| | all (10) | in sync (7), 5 and 10 ms only | Harmonix (2) | others (8) |
|---|---|---|---|---|
| instrument headline | 0.66 [0.61, 0.72] | 0.66 | 0.67 | 0.66 |
| drums F1 5 / 10 / 50 ms | 0.46 / 0.63 / 0.81 | 0.59 / 0.75 | 0.37 / 0.63 / 0.78 | 0.48 / 0.63 / 0.81 |
| bass F1 50 ms | 0.46 | | 0.40 | 0.48 |
| guitar F1 50 ms | 0.44 | | 0.52 | 0.42 |
| vocals F1 50 ms | 0.51 | | 0.37 | 0.54 |
| drum pad agreement / recall | 0.85 / 0.85 | 0.87 / 0.86 | 0.84 / 0.93 | 0.85 / 0.84 |
| vocal pitch: voicing F1 / cents | 0.67 / 42 | 0.69 / 46 | 0.67 / 91 | 0.67 / 30 |

- The drums are the parts closest to the human charts.
- At 5 ms the off-sync songs pull the drums' F1 from 0.59 to 0.46, as the decision expected.
- The Harmonix group is 2 songs: too few to read.

### Done from the coordinator's decisions

- **`flam_rate`:** notes at one grid position (equal exact beats) on a chart with lanes are
  one chord, whatever their measured spread. On one lane, or with a beat unknown (osu!), the
  times decide. Its corruptions now move a note's beat when they mean a flam, and keep it when
  they mean a chord. The tests pass (b0df5bd).
- **BMS** pairs single play (5 and 7 keys) only. `--modes` scores the 14-key and 9-button
  charts apart (ee99cb7).
- **Clone Hero:** with and without the off-sync songs at 5 and 10 ms; the Harmonix group
  apart; the vocal chart paired by density (`ch_groups.py`).

### Not done yet

- **C's `onset_gap_ms` against `flam_rate`:** the third search, next.
- **Held out:** once these settings are accepted.
- **The queue:** 30 of 42 osu! train songs are separated. The 7 separated during the rebase ran
  on the old code and get a cheap refresh (no separation) before they are scored. Then come the
  osu! held-out songs and the rest of BMS and Clone Hero, one song per lock hold.

## Deliverable 3: the first scorecard table (all families; 22 StepMania songs, BMS timing)

The plan is approved (docs/DECISIONS.md, version 2), and the scorecard is built
(`src/m2m/scorecard/`). This is its first table, on main 78c221c's default (`ride_lane`).
The 4K lane keys' human bands for track C's `pattern` rule are below.

**What was scored.**
- **Songs:** the 22 train songs of `tier_h_sm` (StepMania 4-panel, mostly electronic and
  chiptune, 60 s excerpts), and 8 train songs of `tier_h_bms` for timing on exact truth.
  Held-out songs are untouched.
- **Variants:** the default as it now is, and track C's five whole-song rules (on
  `v3_layered`'s events). Each is replayed with `m2m.replay` (0.3 s per song) on one cached
  run per song, so every variant chooses among the same events at the same times.
- **Families** (seven in the plan): timing, closeness, difficulty, playability, musicality and
  cost. Per instrument is built ([H/instrument.md](H/instrument.md)). It is scored on
  only 3 Clone Hero runs so far, so it is not in the table; more are separating now.
  Sub-agents built four families, each with corruption tests on synthetic charts and real
  songs:
  - [H/difficulty.md](H/difficulty.md);
  - [H/playability.md](H/playability.md);
  - [H/musicality.md](H/musicality.md);
  - [H/instrument.md](H/instrument.md).
- **Results:** `shared/results/H/scorecard/tier_h_sm/20261211T223049Z_d03f49b.{json,md}` and
  `shared/results/H/scorecard/tier_h_bms/20261211T225809Z_b22d56d.{json,md}`. Each row is one song, variant and chart or pair, so any interval can be
  recomputed.
- **Commands:**
  - score: `scripts/track_h/scorecard.py SET WORK_ROOT`;
  - table: `python -m m2m.scorecard.table RESULTS.json`.
- **Reading:** mean over songs, 95 % bootstrap interval over songs, differences paired by
  song. A band is the human charts' 10th to 90th percentile on the same set and tier.

### Headlines (StepMania, 22 songs; 0 to 1, equal weights as the human chose)

| variant | timing | closeness | difficulty | playability | musicality | instrument | cost | overall |
|---|---|---|---|---|---|---|---|---|
| default | (BMS below) | 0.79 [0.71, 0.86] | 0.96 [0.94, 0.98] | 0.74 [0.68, 0.81] | 0.81 [0.74, 0.90] | – | 1.00 | 0.86 [0.83, 0.90] |
| layered | | 0.83 [0.75, 0.89] | 0.97 [0.95, 0.99] | 0.63 [0.59, 0.68] | 0.88 [0.81, 0.95] | – | 1.00 | 0.86 [0.84, 0.89] |
| prominent | | 0.83 [0.75, 0.89] | 0.97 [0.95, 0.99] | 0.63 [0.59, 0.68] | 0.88 [0.81, 0.95] | – | 1.00 | 0.86 [0.84, 0.89] |
| pulse_changes | | 0.83 [0.76, 0.89] | 0.97 [0.95, 0.99] | 0.63 [0.59, 0.68] | 0.88 [0.81, 0.95] | – | 1.00 | 0.86 [0.84, 0.89] |
| melody | | 0.82 [0.75, 0.88] | 0.97 [0.95, 0.99] | 0.63 [0.59, 0.68] | 0.88 [0.81, 0.95] | – | 1.00 | 0.86 [0.84, 0.89] |
| pulse_lead | | 0.81 [0.73, 0.87] | 0.97 [0.95, 0.99] | 0.63 [0.59, 0.68] | 0.88 [0.81, 0.94] | – | 1.00 | 0.86 [0.83, 0.89] |

How each headline is mapped to 0 to 1 (`m2m.scorecard.table`'s docstring):
- **Closeness:** `close_f1_50ms` paired by density, as a share of the human ceiling.
- **Difficulty:** `sr_1lane` against the human band of its tier.
- **Playability:** the mean of two parts. First, the share of our maps with no hard violation
  (per-part maps: the whole song has no lanes yet). Second, `flam_rate` of the whole-song
  tiers against the human band.
- **Musicality:** `coverage_gap_s` and `notes_in_silence` against the band.
- **Cost:** every variant is a replay of one run, so it is equal.

**The overall number is the same for all six variants (0.86), and it hides opposite
results.** The rules win closeness and musicality and lose playability; the default the
reverse. It should be read beside the headlines, never alone, as the plan warned.

### Timing on exact truth (BMS keysounds; the gate)

Our whole-song notes against the exact attacks of the rendered keysounds (−30 dB of each
keysound's peak), on 8 BMS train songs, one to one:

| key | default | the five rules (range of means) | human charts |
|---|---|---|---|
| `keysound_precision_5ms` | 0.755 [0.525, 0.979] | 0.456 to 0.484 | 0.971 |
| `keysound_precision_10ms` | 0.900 [0.728, 0.993] | 0.674 to 0.692 | 0.996 |
| `keysound_precision_20ms` | 0.905 | 0.822 to 0.829 | 0.999 |
| `keysound_precision_50ms` | 0.912 | 0.862 to 0.866 | 0.999 |
| **`keysound_timing_p95_ms`** | 5.96 [2.77, 9.75] | 17.4 to 17.9 (layered 17.48 [13.71, 21.06]) | 1.39 (band 0 to 2.8) |
| `keysound_timing_bias_ms` | +2.9 [+1.4, +4.7] | +3.8 to +4.5 | −0.4 |
| before selection (every event): recall at 10 / 50 ms, p95 | 0.72 / 0.90, 26.8 ms | | |

- **The rules fail the timing gate.** Their notes' p95 error is three times the default's, with
  intervals far apart, and a third fewer notes sit within 10 ms of a sound.
  - This is the cost track C described: derived notes keep their part's Basic Pitch times.
  - On exact truth it is 18 ms at p95, not the 2.4 ms MAD the closeness pairs suggested.
- **Our notes sit about 3 ms after the attack** (−30 dB) on real material, every variant. That
  is the onset envelope's convention (the BMS sub-agent measured 2.4 ms); it is not a fault.
- **The timing headline (0 to 1 against the human band):** default 0.47 [0.23, 0.70]; the
  rules 0.05.
- **On BMS the rules do not win closeness either.** Against the default by density they are
  +0.001 to +0.010 at 50 ms (no interval clear). By name they lose −0.041 to −0.049 (all
  clear). The BMS ceiling is 0.692.
- **The BMS overall number:** default 0.78 [0.72, 0.84], the rules 0.68 to 0.69.

### Closeness (StepMania, 22 songs, paired by density)

| key | default | the five rules (range of means) | human |
|---|---|---|---|
| `close_f1_5ms` | 0.453 [0.361, 0.534] | 0.348 to 0.369 | – |
| `close_f1_10ms` | 0.476 [0.397, 0.543] | 0.478 to 0.497 | – |
| `close_f1_20ms` | 0.533 [0.487, 0.572] | 0.560 to 0.571 | – |
| **`close_f1_50ms`** | 0.542 [0.495, 0.581] | 0.577 to 0.589 | ceiling 0.650 [0.570, 0.712] |
| `close_pair_mad_ms` | 0.53 | 2.6 to 3.0 | – |
| `close_hold_recall` | 0.03 | 0.10 to 0.13 | – |
| event ceiling (recall) | 5 ms 0.437, 50 ms 0.971 | | |

**Each rule minus the default, paired by song.** Bold: the interval excludes zero.

| | layered | prominent | pulse_changes | melody | pulse_lead |
|---|---|---|---|---|---|
| F1 5 ms | **−0.091** | **−0.084** | **−0.089** | **−0.105** | **−0.102** |
| F1 10 ms | +0.013 | +0.021 | +0.020 | +0.002 | +0.009 |
| F1 20 ms | **+0.037** | **+0.036** | **+0.039** | +0.031 | +0.027 |
| F1 50 ms | **+0.043** [+0.010, +0.085] | **+0.044** | **+0.047** [+0.016, +0.087] | **+0.044** | **+0.035** [+0.001, +0.078] |
| F1 50 ms, paired by name | +0.018 | +0.018 | +0.022 | +0.018 | +0.008 |

With 22 songs the rules' gain at 50 ms is half what 10 songs showed (+0.08). It is still clear
of zero, and the rules still cannot be told apart. At 5 ms the default's tighter drum and
onset times win clearly.

### Difficulty (StepMania)

- **The rating:** osu!mania's star rating, ported from ppy/osu (MIT). It equals rosu-pp on all
  1,820 osu! maps.
  - Within a song it ranks the human charts as people did on every source: StepMania 0.99,
    BMS 0.92, Clone Hero 0.95 to 1.00, osu! 0.97.
  - It ranks them no better than onsets per second. So it is a band score, never an objective.
- **Our tiers:** every variant's `sr_1lane` sits inside the human band (all variants 0.96 to
  0.97 as a headline).
- **The ladders differ:**

  | | default | the rules | human (StepMania band) |
  |---|---|---|---|
  | `tier_spread` (log of expert over easy onsets per second) | 0.99 | 1.78 | 1.10 to 2.02 |
  | `tier_order_ok` | 0.91 (2 songs fail) | 1.00 | – |
  | `ladder_ratio` easy / normal / hard / expert | 1.62 / 0.98 / 0.89 / 0.70 | 1.15 / 0.68 / 0.79 / 1.15 | 1 |
  | `ladder_log_err` | 0.51 | 0.39 | 0 |

  C's ladder has the right spread, but its normal and hard are light. Track C's ladder `curve`
  (now on its branch) is the first search variant.

### Playability (StepMania; human band zero unless shown)

| key | default | the rules | human |
|---|---|---|---|
| whole song: `flam_rate` (per 100 notes) | 0.12 | 1.37 to 1.39 | 0 |
| whole song: `gap_violations_per_min` | 0.24 | 6.6 to 6.8 | 0 |
| whole song: `snap_violations` | 0.08 | 0 | up to 0.67 |
| per-part maps: no hard violation (`hard_ok`) | 0.55 | 0.51 | 0.98 |
| per-part maps: `flam_rate` | 6.8 | 2.5 | 0 |

- **Whole song.** The rules' notes flam, mostly 20 to 35 ms apart: adjacent grid positions
  taken from two parts. The default's whole-song chart barely does.
- **Per part:**
  - Every hard violation is an empty lane, mostly drums' tom and cymbal lanes.
  - The drum maps flam on one beat: each drum piece is timed on its own band, so a kick-and-hat
    chord lands a few ms apart.
  - The default's part maps flam more than v3's.
- C's per-part minimum gap (coordinator, 2026-12-11) is what `flam_rate` will gate.

### Musicality (StepMania)

| key | default | the rules | human band |
|---|---|---|---|
| **`coverage_gap_s`** (longest uncharted loud stretch) | 2.32 | 1.67 to 1.74 | 0.3 to 2.3 (mean 1.0) |
| `notes_in_silence` | 0 | 0 | 0 (these excerpts have almost no silence) |
| `loudness_corr` | 0.47 | 0.42 to 0.43 | −0.11 to 0.68 |
| `loop_rate` | 0.57 | 0.31 to 0.33 | 0.50 to 0.89 |
| `repeat_consistency` (S, guarded) | 0.64 | 0.50 to 0.52 | 0.14 to 0.97 |
| `close_repeat_agreement` | 0.77 | 0.70 to 0.72 | – |

- The rules cover the loud passages better.
- Both choose less repetitive patterns than people do, the rules much less: their charts spread
  over many intervals, where human charts reuse one or two.
- The loop guard flags 5 of the default's 88 tiers (`loop_rate` above the human band), where
  `repeat_consistency` would reward looping; it flags none of the rules'.

### The 4K lane keys' human bands (for C's `pattern` rule)

10th to 90th percentile over charts, by tier (easy / normal / hard / expert).
- **StepMania:** 106 charts, from `scripts/track_h/playability_table.py` ([H/playability.md](H/playability.md)).
- **osu!mania 4K:** all 621 sets, 194 to 306 charts per tier, content-blind
  (`scripts/track_h/osu_lane_bands.py`).

| key | StepMania dance-single | osu!mania 4K |
|---|---|---|
| `chord_share` | 0–0.16 / 0–0.11 / 0–0.09 / 0–0.07 | 0.02–0.32 / 0.17–0.46 / 0.28–0.58 / 0.24–0.65 |
| `jack_rate` (per 100 notes) | 0 / 0 / 0–0.22 / 0–4.8 | 0 / 0 / 0–6.6 / 0–21 |
| `anchor_rate` (per 100 notes) | 0 / 0–3.8 / 0–7.7 / 1.2–13.3 | 0 / 0–6.0 / 0.8–20 / 6.5–28 |
| `hand_balance` (1 even) | 0.65–0.90 / 0.83–0.93 / 0.88–0.95 / 0.87–0.96 | 0.92–0.96 / 0.94–0.97 / 0.95–0.98 / 0.96–0.98 |
| `flam_rate` (per 100 notes) | 0 | 0 / 0 / 0 / 0–1.6 |

The two games disagree on chords:
- StepMania's chord share falls with the tier and stays under 16 %;
- osu!'s rises to 24 to 65 % at expert.

C's caps (15 / 20 / 25 / 30 %) sit between the two, and no single cap fits both. Which game
the 4-key chart should feel like is the human's choice. The tuning then targets that game's
band, with the other reported beside it. Sent to track C.

### What it says

1. **C's rules choose better notes and cost timing and playability.**
   - On StepMania, closeness at 50 ms is +0.035 to +0.047 over the default, clear of zero.
     That is 0.81 to 0.83 of the human ceiling as a headline, against the default's 0.79.
   - They lose at 5 ms (−0.08 to −0.11, clear).
   - On exact keysound truth their note timing is 17 to 18 ms at p95, against 6 ms for the
     default. On BMS their closeness gain vanishes.
   - Their whole-song charts flam and break the 35 ms gap rule, which human charts never do.
   - The plan's gate is no timing or flam loss beyond the default's interval, so by it no rule
     may replace the default as it stands. The fixes are upstream: C's per-part minimum gap
     for flams, and tighter pitched onsets for timing.
2. **The five rules still tie** on every family. This source cannot choose among them.
3. **The ladder is the clearest gap.** The default's spread is too narrow and C's middle is
   light; the curve variant comes first.
4. **Musicality:** the rules cover loud passages better. Both are less repetitive than human
   charts.
5. **The overall number ties everything (0.86).** Equal weights let opposite strengths cancel.
   The headlines and gates, not the overall number, should decide.

**Caveats.**
- These are train songs from one source, mostly electronic.
- BMS timing rests on 8 songs.
- The bands come from the same set's human charts, so they say "like these charts", not
  "good".

### Found along the way

- **Clone Hero reader (fixed, ff2c651).** `m2m.midifile` paired a note-off with a note of any
  track on the same channel and pitch. Clone Hero puts every part on channel 0, and HARM1
  repeats PART VOCALS. The result was 1-tick vocal notes in 23 of 40 vocal charts, and holds
  flipped on 6 to 13 % of the bass, guitar, keys and rhythm notes. The instrument sub-agent found it.
  - The fix: `parse(..., per_track=True)`, off by default, so track B's renders do not change.
    Track B has been told.
  - `tier_h_ch`'s `human.json` has been rewritten, of 105,074 notes:
    - the onsets are unchanged;
    - hold or tap flipped on 4,837 notes;
    - 1,157 ends moved;
    - 2,867 vocal releases changed.

    The audio was not rebuilt. The old files are in `shared/cache/track_h/ch_human_v1/`.
- **For the coordinator:** `m2m bench`'s `f1_10ms` interval is the mean of per-song F1, set
  around F1 pooled over songs, so it need not contain its point. Bootstrap the pooled value by
  resampling songs, as `split_bench.py` does.
- **For the coordinator:** the drum maps' flams come from each drum piece being timed on its
  own band (`timing_source: stem_band`): a kick-and-hat chord lands a few ms apart. Whether the
  exporter or the lattice merges them is a decision for you or track C (see
  [H/playability.md](H/playability.md)).
- **Track E** fixed the crash holds that were counted as spill (merged).

### The osu! set (`tier_h_osu`, 60 songs, built content-blind)

- **Genres per folder,** worked out from the share of sets whose tags or source name a genre:
  - `5afa1ca5` electronic (100 %);
  - `496274c1` pop (98 %);
  - `ef2f1dac` rock (100 %);
  - `c85b0510` hip hop (100 %).

  Each folder's next genre reaches 48 % at most, so the assignment is clear.
- **The set:** 60 songs of 90 s or more with at least two 4K charts, one per audio file, split
  70/30 by hash per genre:

  | genre | train | held out |
  |---|---|---|
  | electronic | 11 | 4 |
  | hip hop | 12 | 3 |
  | pop | 8 | 7 |
  | rock | 11 | 4 |

  There are 344 candidates in all, so batches can grow it.
- **Convention:** +23.6 ms, with a lag interval of [−25.5, −20.8] and a MAD of 3.9 ms. The
  human notes are early by the MP3 encoder delay, which osu! keeps and ffmpeg removes. It was
  frozen at the first build and is the same in every genre within 3 ms.
- **The human ceiling** (adjacent charts by density, all sets):

  | | F1 at 5 ms | F1 at 50 ms |
  |---|---|---|
  | electronic | 0.84 | 0.88 |
  | hip hop | 0.84 | 0.88 |
  | pop | 0.86 | 0.89 |
  | rock | 0.87 | 0.90 |
- **Runs:** the osu! songs separate after the BMS and Clone Hero train songs, one song per lock
  hold, with a 30 s yield after each separation.

### Next (unchanged order; the coordinator's message of 2026-12-11)

1. **The search,** on train songs, with gates as in the plan:
   - track C's ladder `curve`;
   - `pattern`'s 4-key settings (`m2m.keys` weights, `max_keys`, `chord_share` per tier)
     toward the human 4K band. This uses `replay.select(inputs, "split", {"keys": {...}})` once
     I rebase on 1e8896b;
   - C's per-part minimum gap, scored by `flam_rate`.

   A tuned setting reaches the default only with its gates passed and a clip for the human.
2. **Instrument headline:** on the Clone Hero train songs as their runs finish. The family
   is merged ([H/instrument.md](H/instrument.md)): drum pads and pieces against Clone Hero's
   pro drums, the vocal pitch line against the charted notes, and Clone Hero's own ceilings.
   - On 3 songs, our expert drums' pad agreement (0.985) and pad recall (0.90) match the human
     tiers' own.
   - pYIN on our separated vocal stem gives voicing F1 0.69 and 30 cents, as on the true stem.
   - Drum pairs carry no hold keys, because Clone Hero drums never hold.
3. **Held out:** the ranking on held-out songs once the search is frozen.

## Deliverable 2: the first table, C's five rules and the default (10 StepMania songs)

**What was scored.**
- **Songs:** the first 10 train songs of `tier_h_sm` (OutFox Serenity; mostly electronic and
  chiptune), 60 s excerpts.
- **Human charts:** every `dance-single` chart with at least 16 notes in the excerpt: 4 to 6
  per song, and one for two songs.
- **Ours:** the whole-song tiers of each variant, replayed on one cached run of `v3_layered` per
  song, so every variant chooses among the same events at the same times.
- **Variants:**
  - `default`: the default profile;
  - C's five rules: `v3_layered`, `v3_prominent`, `v3_pulse_changes` and `v3_melody` as
    committed, and `pulse_lead` on v3's events;
  - each rule `+other`, with the synth/pad stem as a part (split leaves it out: it fails its
    Tier A timing gate). It was measured at track C's suggestion, as a diagnostic.
- **Times:** human times carry the source's measured convention (+2.07 ms).

**How to read it.**
- Results file: `shared/results/H/tier_h_sm/20261211T194444Z_863788b.json`. Tables:
  `python scripts/track_h/table.py <file> shared/datasets/tier_h_sm shared/cache/track_h/work_sm`.
- Each value is the mean over songs, with a 95 % bootstrap interval over songs. A song's value is
  the mean over its human charts.
- These are train songs, so this is a first reading, not a ranking: ranking waits for the
  held-out songs.

### Closeness F1, each human chart paired with our tier of nearest density

| variant | F1 5 ms | F1 10 ms | F1 20 ms | F1 50 ms |
|---|---|---|---|---|
| default | 0.402 [0.255, 0.528] | 0.430 [0.295, 0.541] | 0.504 [0.419, 0.571] | 0.510 [0.423, 0.579] |
| layered | 0.375 [0.237, 0.488] | 0.496 [0.342, 0.620] | 0.580 [0.480, 0.665] | 0.593 [0.491, 0.678] |
| prominent | 0.375 [0.240, 0.485] | 0.494 [0.345, 0.617] | 0.579 [0.479, 0.665] | 0.595 [0.492, 0.679] |
| pulse_changes | 0.368 [0.231, 0.482] | 0.494 [0.344, 0.618] | 0.578 [0.478, 0.664] | 0.595 [0.492, 0.681] |
| melody | 0.353 [0.228, 0.459] | 0.480 [0.336, 0.602] | 0.576 [0.476, 0.664] | 0.593 [0.491, 0.679] |
| pulse_lead | 0.365 [0.230, 0.474] | 0.492 [0.342, 0.614] | 0.577 [0.477, 0.663] | 0.590 [0.488, 0.675] |
| *human ceiling: their adjacent levels against each other (8 songs)* | 0.701 [0.669, 0.741] | 0.701 | 0.701 | 0.701 |
| *event ceiling: human onsets with any event of ours (recall)* | 0.398 [0.249, 0.566] | 0.638 [0.465, 0.795] | 0.870 [0.743, 0.960] | 0.977 [0.961, 0.990] |

**Each rule minus the default,** paired over songs. Bold: the interval excludes zero.

| variant | ΔF1 5 ms | ΔF1 10 ms | ΔF1 20 ms | ΔF1 50 ms |
|---|---|---|---|---|
| layered | −0.028 [−0.076, +0.020] | **+0.065** [+0.004, +0.128] | **+0.075** [+0.018, +0.144] | **+0.084** [+0.025, +0.152] |
| prominent | −0.027 [−0.083, +0.034] | **+0.063** [+0.001, +0.132] | **+0.074** [+0.015, +0.146] | **+0.085** [+0.027, +0.152] |
| pulse_changes | −0.034 [−0.084, +0.017] | **+0.064** [+0.004, +0.129] | **+0.073** [+0.015, +0.144] | **+0.085** [+0.027, +0.152] |
| melody | −0.049 [−0.101, +0.005] | +0.049 [−0.013, +0.115] | **+0.072** [+0.014, +0.143] | **+0.084** [+0.026, +0.151] |
| pulse_lead | −0.038 [−0.089, +0.013] | **+0.062** [+0.003, +0.125] | **+0.073** [+0.014, +0.142] | **+0.081** [+0.022, +0.149] |
| layered+other | **−0.120** [−0.205, −0.035] | +0.020 [−0.070, +0.098] | +0.057 [−0.050, +0.151] | **+0.090** [+0.006, +0.171] |
| pulse_changes+other | **−0.098** [−0.173, −0.028] | +0.029 [−0.054, +0.102] | +0.057 [−0.041, +0.142] | **+0.096** [+0.020, +0.168] |
| pulse_lead+other | **−0.117** [−0.203, −0.028] | +0.027 [−0.055, +0.097] | +0.066 [−0.036, +0.153] | **+0.098** [+0.021, +0.173] |

`prominent+other` and `melody+other` read like the other `+other` rows, slightly lower (in the
results file).

**Paired by name** (their Hard with our hard), the rules gain +0.05 at 50 ms over the default,
with every interval including zero. The ladder's density differences (below) weigh on that
pairing.

### Diagnostics (density pairing)

| variant | density ratio (ours / theirs) | density corr (8 s windows) | matched pairs: MAD ms | hold recall | onset support 10 ms |
|---|---|---|---|---|---|
| default | 0.99 | 0.38 | 0.6 | 0.01 | 0.88 |
| the five rules | 1.07 | 0.48 to 0.50 | 2.3 to 2.6 | 0.07 to 0.09 | 0.80 to 0.81 |
| the rules +other | 1.18 | 0.56 to 0.60 | 3.9 to 4.1 | 0.09 to 0.14 | 0.72 to 0.74 |
| *the human charts* | – | – | – | – | 0.76 |

**The ladder, paired by name:** our onsets per second over the human chart's, mean over songs
with that difficulty (8 or 9 songs each).

| variant | easy (their Beginner/Easy) | normal (Medium) | hard (Hard) | expert (Challenge) |
|---|---|---|---|---|
| default | 1.54 | 0.95 | 0.81 | 0.55 |
| the five rules (one ladder) | 1.14 | 0.67 | 0.70 | 0.94 |
| the rules +other | 1.28 | 0.89 | 1.04 | 1.37 |

### Per song (F1 at 50 ms, density pairing)

| song | parts with energy | default | the five rules | the rules +other |
|---|---|---|---|---|
| mmry - After The Ending | bass, drums, other | 0.579 | 0.583 | 0.491–0.588 |
| SiLiS - PLANETES | bass, drums, other, piano | 0.558 | 0.846–0.848 | 0.800–0.801 |
| Jack5 - Nexen II (Phase Two) | bass, drums, other | 0.611 | 0.653–0.689 | 0.692–0.708 |
| Seo - brokenHeart resurrection | bass, drums, other, vocals | 0.601 | 0.591–0.595 | 0.535–0.587 |
| Sevish - What Year Is This | bass, drums, other | 0.573 | 0.559 | 0.665–0.679 |
| Aspid Cat - Abandoned Doll | drums, other, piano | 0.559 | 0.634–0.663 | 0.631–0.658 |
| AAquatek - TR1CKST3RZ | bass, drums, other, piano, vocals | 0.506 | 0.630 | 0.783–0.784 |
| Zenth - Relaxation Piece of Conclusion | bass, drums, guitar, other | 0.299 | 0.562–0.565 | 0.549–0.589 |
| Pekoneko - Umi's Secret (Chiptune Mix) | drums, other, vocals | 0.221 | 0.218 | 0.091–0.111 |
| Lagoona - Into My Dream | bass, drums, other, vocals | 0.590 | 0.599–0.644 | 0.568–0.649 |

### What it says

1. **C's rules choose notes closer to the human charts than the default does.** They gain
   +0.07 to +0.085 F1 at 20 and 50 ms, every interval clear of zero, and +0.05 to +0.065 at
   10 ms (four of five clear). At 5 ms the default is ahead by 0.03 to 0.05, with no interval
   clear.
   - The default's whole-song notes are drum events refined on the mix: tight (matched pairs'
     MAD 0.6 ms).
   - The rules add bass and piano notes timed by Basic Pitch (MAD 2.4 ms).
   - So the rules win on choice and lose a little on timing, which is the split the scorecard's
     headline at 50 ms, with 5 to 20 ms beside it, is meant to show.
2. **The five rules cannot be told apart here.** At 50 ms they span 0.590 to 0.595; per song
   at most 0.045. These songs have two to four parts with energy, mostly drums, bass and
   `other`, so the rules choose among the same few parts. On this source, closeness cannot
   choose among C's rules; the human's ear (C's version 4) or a fuller set (Clone Hero, rock)
   has to.
3. **Adding `other` does not close the gap, and costs timing.**
   - At 50 ms it scores like the plain rules (+0.01, within noise).
   - At 5 ms it is clearly worse than the default (−0.10 to −0.17).
   - It is 18 % denser than the human charts, and its matched pairs spread 4 ms.
   - Per song it helps two songs much (Sevish +0.11, AAquatek +0.15) and hurts two (Pekoneko
     −0.11, PLANETES −0.05).

   So track C's lead, that the electronic songs' gap is the missing `other` part, does not
   hold over these ten.
4. **The ceilings.**
   - Two human charts of one song at adjacent levels agree at F1 0.70, the same at every
     tolerance because they share one grid. The rules reach 85 % of that at 50 ms.
   - Our events hold 98 % of the human onsets within 50 ms, so at 50 ms the limit is
     selection, not detection.
   - Within 5 ms only 40 % of human onsets have any event of ours (the grid against measured
     sound, and per-song chart offsets up to 14 ms). So F1 at 5 ms measures timing agreement
     with the charter, not choice.
5. **The ladder is the clearest gap.**
   - The default is too dense in easy (1.5×) and too sparse in expert (0.55×).
   - C's ladder is near the human at the ends (1.14×, 0.94×) but too sparse in normal and hard
     (0.67×, 0.70× of Medium and Hard).
   - The first search variant: denser middle tiers. Equal ratios cannot lift normal and hard
     without moving easy and expert. Track C's ladder `curve` can (split_v1 0.10.2, commit
     2184905 on track C's branch; tier k of n at easy × (expert/easy)^((k/(n−1))^curve)). Below 1
     it lifts normal and hard and leaves the ends. Track C suggests 0.4 to 0.6 for these gaps; I
     run it once it is on main.
6. **Holds:** we hold far less than the charters do (hold recall 0.07 to 0.09).
7. **Timing on exact truth:** the five rules share one event set; their Tier A timing is track
   C's (docs/tracks/C.md), and `other` fails split's Tier A gate (docs/tracks/SPLIT.md). The
   BMS set gives exact timing on whole real songs next.

**Outlier to check:** Pekoneko scores about 0.22 under every variant. Its per-song lag is
6.5 ms, too little to explain it; a beat-level or lead-following mismatch is likely.

## Deliverable 1: the scorecard plan

**[docs/tracks/H/scorecard.md](H/scorecard.md)**, for the human. It rests on two sub-agents'
surveys:
- [scorecard_survey.md](H/scorecard_survey.md): games and papers;
- [scorecard_inventory.md](H/scorecard_inventory.md): this repo's measures.

It ends with four questions for the human:
1. the closeness headline tolerance;
2. an overall number and its weights;
3. the osu! subset size;
4. a 4-key lane assignment for the whole-song maps.

## Where things stand

- **Sources' terms:** [H/sources.md](H/sources.md).
  - Used: OutFox Serenity (StepMania, BMS), Bemuse (BMS), Chorus Encore (Clone Hero, politely),
    FoF Debian.
  - Not used by an agent: StepMania Online, ZIV, manbow, RhythmVerse, YARG.
  - osu!: the human's download only; its contents never enter an agent's context.
- **Readers** (`src/m2m/human/`), with exact rational times, lanes, holds, levels and audio files:
  - StepMania `.sm`/`.ssc`: split timing, stops, delays, warps, fakes;
  - BMS/BME/PMS: measure lengths, BPM changes, stops, long notes, `#RANDOM`, keysounds;
  - Clone Hero `.chart`, `notes.mid`, `.sng`, checked against the site's scanner on 40 packages;
  - osu!mania.

  Tests: `tests/test_human_readers.py`, `tests/test_human_render.py`.
- **Closeness** (`m2m.closeness`):
  - keys at 5/10/20/50 ms, density, holds, lanes (splitmetrics' rule);
  - tier pairing by name and by density;
  - corruption tests in `tests/test_closeness.py`.
- **Sets**, each split train and held out by a hash of the song before any result:
  - `tier_h_sm`: 33 songs (22 train, 11 held out), StepMania 4-panel. Convention +2.07 ms (lag
    interval [−2.32, −1.28], MAD 1.0 ms).
  - `tier_h_bms` ([H/bms.md](H/bms.md)): 51 songs (32, 19), 277 BMS and PMS charts, rendered
    sample-exact from their own keysounds, so the offset is 0 and note times are exact.
    - Our onset envelope sits a median 2.4 ms after the keysounds' attacks, and up to 10 ms on
      slow attacks. Its bias was calibrated on clicks; this set can measure it on real material.
  - `tier_h_ch` ([H/ch.md](H/ch.md)): 40 Clone Hero songs (28, 12) with a separate audio file
    per part (true stems); drums (pro), guitar, bass, keys and pitched vocals. Convention
    +2.19 ms; the drums against their own stem agree.
- **Scoring:** the scorecard (`m2m.scorecard`, `scripts/track_h/scorecard.py`,
  `python -m m2m.scorecard.table`).
  - A registry of metrics by family, each key with a direction, a reference and the needs it
    has. A metric is skipped, and recorded as skipped, when a need is missing.
  - Every variant is replayed with `m2m.replay` on one cached run per song.
  - The scores are per song, with a bootstrap over songs and human bands per set and tier.
  - Corruption tests: `tests/test_scorecard_*.py`. Deliverable 2's `scripts/track_h/score.py` is
    kept for its table.
- **Running,** one song at a time under the heavy lock (`scripts/track_h/run_items.py`, with a
  30 s yield after each separation):
  - done, 2026-12-12: every song of every set, on main 74ab84d's code or earlier:
    - StepMania 33 (22 train, 11 held out);
    - BMS 51 (32, 19);
    - osu! 60 (42, 18);
    - Clone Hero 40 (28, 12).

    The search used 23 of osu!'s train songs, those run on main 6099cfe.
  - The queue is finished; no runner is left.
  - Split version 2 (H12): every song above is train; new songs are held out from their first build.
- **osu!:** `tier_h_osu` (60 songs), built content-blind from `shared/datasets/osu/` (above).

## Questions from deliverable 4

Answered (docs/DECISIONS.md, 2026-12-12, "flams, the onset gap, and the osu! search's winner"):
the winner goes to the human by ear (C cut the clips), and C built the denser pool.
