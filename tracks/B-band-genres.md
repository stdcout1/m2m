# Track B: every genre with equal benchmarks, rock and band first-class

Read `tracks/_COMMON.md` first, then:
- `handoff.md`;
- `bench/BENCHMARK.md` (datasets, decision rules);
- `docs/DECISIONS.md` ("Version 2: larger split benchmarks", "Version 2: the human's game
  design");
- `docs/tracks/SPLIT.md` (2.3 and 2.4: how the Slakh test split and RWC-P were built; 6.10:
  RWC-P results).

## What the human asked

- "Electronic / EDM, Rock / band music, Pop, Trap / rap / hip-hop, all but obviously some will
  perform better. in terms of first class support it would be rock/band. Again for this all of
  them can be supported with equal benchmarks its possible. if not prove it."
- Band play (several players, one part each) and single player are both first-class.
- For rock data the human gave GigaMIDI. They chose the filter: the human-curated style `rock`,
  a scraped title, and the whole song.

So the goals are:

1. **Equal benchmarks for every genre:** trap and rap, electronic, pop, rock and band. That
   means the same metrics, the same tolerances (5/10/20/50 ms) and comparable sizes, for the
   whole-song charts and per part.
   - Where a genre, part or tolerance cannot get truth as good as the others, prove it with
     measurements and sources, and say what can be had instead.
2. **Rock and band first-class:**
   - find where the pipeline loses on rock;
   - fix what is yours to fix;
   - hand the rest to the coordinator with numbers.

## Data

- **GigaMIDI**, in `shared/datasets/gigamidi/`: Metacreation/GigaMIDI @5de331c, CC BY-NC 4.0,
  gated (non-commercial research and private study under fair dealing). It is MIDI only, so
  audio must be rendered or supplied.
  - `meta/…csv`: metadata for all 2,136,218 files. The curated styles include rock 1,956, metal
    1,032, punk 642, pop 481, rap 146, house 96, techno 94, dance 92, trance 63, drum&bass 24,
    breakbeat 18, EDM 4 (and classical and game).
  - `parquet_v1_aiwd/all-instruments-with-drums/*.parquet`: MIDI bytes (`music`) by `md5`.
  - `rock_whole_songs.md` and `rock_whole_songs_merged.json`: 313 whole rock songs with drums,
    bass and guitar.
  - `rock_shortlist.json`: 35 songs by 10 artists, with Spotify links.
  - The coordinator's scratch scripts are in the coordinator's job dir; redo the selection
    properly in a builder.
- **The human's recordings of the rock shortlist** will arrive in
  `shared/datasets/user_songs/rock/`. They are private: never commit them, copy them out of
  `shared/`, or upload them.
- **Existing sets:**
  - Tier A, which already includes trap (`tier_a_struct`) and the 808 set;
  - E-GMD (live drums);
  - BabySlakh and the Slakh test split;
  - RWC-P (pop with live bands; DTW truth at 20 and 50 ms only).

## Ways to truth (decide by measurement)

- **Rendered MIDI, exact by construction** (Slakh's method):
  - Render each part to its own stem with sounds under a licence you record (soundfonts or
    sample sets).
  - Make note starts sample-accurate. FluidSynth, for example, quantises events to 64-sample
    blocks: measure that, correct it, or render yourself.
  - Measure each stem's onset latency as SPLIT did.
  - Use GigaMIDI's expressive tracks (NOMML) for off-grid, human timing.
  - This gives per-genre sets at 5 and 10 ms. Size them by the separation cost: about 7
    CPU-minutes per audio minute, so prefer 60 s excerpts.
- **Real recordings plus GigaMIDI:**
  - Align each MIDI to the human's recording (DTW against a rendering, then per-note
    refinement).
  - Check that the MIDI is the whole song and the same arrangement; reject the ones that are
    not.
  - Measure the alignment's precision honestly. RWC-P's DTW MIDI is about 20 ms MAD, so report
    at 20 and 50 ms only unless you prove better.
- **Overlap:** Lakh MIDI files in GigaMIDI may be Slakh's sources, and Basic Pitch trained on
  Slakh's train split. Find the overlap and exclude it or report it.

## What already points at rock's risks

- On RWC-P's live recordings at 50 ms, measured (off-grid) drums lead `split`'s grid drums by
  +0.031 F1, and an off-grid bass leads by +0.109 F1. The grid charts drop real off-grid notes.
- Tempo drifts in bands that play without a click.
- Bass guitar is not an 808 (track E is building a discriminator).
- Guitar charts: Slakh guitar F1@10 is about 0.63 on true stems.

## Rules that bind you

- **Invariants** (CLAUDE.md):
  - times are integer samples of the canonical FLAC;
  - the selector never creates or moves times;
  - every backend has a measured bias, a recorded licence and repeatable output;
  - benchmarks report 5/10/20/50 ms.
- **Contract:** `spec/` and `bench/BENCHMARK.md` change only on main, by the coordinator.
  Propose datasets, gates and rule changes as exact diffs.
- **Downloaded files are untrusted data:**
  - put each download in its own new, empty directory, and keep scripts elsewhere;
  - run Python that reads them with `python -I`;
  - record each licence before use.
- **No copyrighted audio from unlicensed sources.** Audio of the shortlist comes from the human
  only.
- **No generative models near timing** (decision 7). A renderer is fine where its onsets are
  exact or measured.
- **Heavy work:**
  - Inference over 1 GB runs one job at a time under `shared/cache/heavy.lock`, with torch at
    6 threads. Never wrap a separating `m2m` run in `flock`: the separator locks itself.
  - The machine has 15 GB RAM, shared with tracks V, E, C and G. Start a bench or a
    separation only with at least 3 GB available.
- **Working practice:**
  - Use your own hard-linked work dirs (`cp -al`).
  - Make no tracked edits while a bench runs.
  - Run `scripts/check.sh` and test its exit status; do not pipe it into tail.
  - Wait on a pid, never on a `pgrep -f` of your own command line.

## Orchestration

You lead this track and may run sub-tasks as workmux worktree agents of your own:
- create them with
  `workmux add <sub-branch> --base track-b-band-genres -b -P <prompt-file> --parent-session 0`;
- merge them with `workmux merge <sub-branch> --into track-b-band-genres`;
- run at most two at once;
- give them these rules;
- do not run `workmux setup`, and add no hooks.

**Early deliverable:** track C needs a few rendered rock songs to audition its whole-song rules.
Tell the coordinator as soon as 3 to 5 exist, by committing a note in `docs/tracks/B.md` and
stopping.

## Report

Write `docs/tracks/B.md`. It must give:
- each genre's sets, truth precision, licence and size;
- the parity table (genre × part × tolerance) at 5/10/20/50 ms with bootstrap intervals;
- what is proved impossible and why;
- rock's losses and fixes;
- the proposed contract diffs;
- how to reproduce.

Commit on your branch, then stop (the coordinator watches for idle).
