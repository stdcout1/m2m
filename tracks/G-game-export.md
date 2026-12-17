# Track G: game export (beatmaps for the human's own game)

Read `tracks/_COMMON.md` first, then `handoff.md`, `spec/FORMAT.md`, `docs/DECISIONS.md`
("Version 2: split beatmaps" and "Version 2: long notes") and `docs/tracks/SPLIT.md`.

## Goal

The human is building their own rhythm game and wants its input from this pipeline (their
words, 2026-12-10): "an output that is split by instrument and for drums split by kicks,
snares, etc. in the beat map form". The answers they gave:
- **Format: our own neutral JSON.** It is a format for their game, which we design, document
  and version. It is not osu!, Clone Hero or StepMania.
- **Drums: both.**
  - One drum map with a lane per piece (kick, snare, hi-hat, tom, cymbal).
  - Separate maps per piece: a kick map, a snare map, a hi-hat map, and so on.

Build `m2m export`, an exporter from the canonical chart (`chart.json`) to a beatmap package.
The package holds:
- one map per (instrument, tier);
- for drums, the kit map plus one map per piece, per tier;
- the whole-song maps;
- a manifest naming the song, the audio file and every map.

## Where things stand

- **Split charts exist.** `--profile split` (soon the default, being done by track C) writes
  per-instrument charts `drums.easy` ... `vocals.expert`. These are beside the whole-song
  charts `easy` ... `expert`, with `instrument` and `lanes` set.
- **Lanes.** Drum charts use kit lanes: kick 0, snare 1, hi-hat 2, tom 3, cymbal 4
  (`m2m.split.DRUM_LANES`). Pitched charts use pitch-rank lanes.
- **Holds** are notes with `end_beat`: the 808s in the drums and bass charts.
- **A real file to work from:** `shared/cache/phase3/user_song_1_split_bpm150/chart.json`, the
  human's song at 150 BPM. It is private: never commit, copy out of `shared/` or upload it,
  or anything derived from its audio.
- **Holds are changing.** Tracks E and C are making long notes continue through kicks inside
  them, so the exporter must not assume how holds and taps sit together.
- **A per-instrument split set** with timing truth exists: `tier_b_slakh_split`
  (BabySlakh). The split agent is building a full-rate Slakh set.

## Invariants that bind you

- **Invariant 4.** Nothing is quantised except inside an exporter to another game's format.
  The exporter is that place.
  - Take each note's time from the canonical sample (`time_basis: measured` uses the event's
    `sample`; `grid` uses `grid_sample(beat)` through the exact `TempoMap`), then convert to
    the game's unit once.
  - State the rounding, and measure the export's timing error against the canonical samples.
    A round trip must be within your stated rounding everywhere.
- **Invariant 2.** The exporter never moves a time or invents a note. Splitting the kit map
  into piece maps is a filter.
  - If you decide that per-piece maps need their own selection (density per piece and tier),
    that is selection: it belongs in a selector, and it may need new canonical charts.
  - Propose any contract change to the coordinator as an exact diff. `spec/` changes only on
    main, by the coordinator.

## What to design (brainstorm first, then decide by measurement)

1. **The format** (`docs/formats/` and a JSON Schema in the package code).
   - Learn from existing games' conventions: osu!mania, Clone Hero `.chart`, StepMania,
     BMS, Beat Saber, and others you find. Cover timing points for scroll speed, audio
     offset, lane counts, hold encoding, difficulty naming and versioning.
   - Do not copy any game's assets.
   - Include what a game engine needs:
     - format version;
     - the audio file and its offset convention;
     - times in milliseconds (decide integer or float, and say why);
     - lanes and their names;
     - note type, tap or hold, with end time;
     - difficulty name and level;
     - the beat grid (bar and beat lines in ms, from the tempo map) for visuals;
     - provenance back to the canonical chart.
2. **The package layout and naming**: a manifest plus files per map, or one file. Decide what
   a game loads easily.
3. **Per-piece drum maps.** Brainstorm at least:
   - a filter of each drums tier (so `drums.kick.easy` is the kicks of `drums.easy`);
   - per-piece selection with its own density targets.

   Compare them on playability metrics: notes per second per map and tier, the minimum gap on
   a lane, the tier subset property, and holds kept. Pick a winner, and keep the loser
   selectable if it is eligible.
4. **Playability checks** the exporter runs and reports, as warnings:
   - overlapping notes on a lane;
   - a tap inside a hold on the same lane;
   - gaps under a threshold;
   - an empty map.
5. **CLI.** `m2m export CHART --out DIR`. Decide whether `m2m run` also writes the package
   (for example `--export`). Document it in CLAUDE.md's command table, in your branch.
6. **Something the human can check by ear or eye.** For example, an audition per piece map
   (`m2m audition` can render one tier), or a small, self-contained preview.

## Make future integration easy (the human, 2026-12-10)

"It's a custom format, so you can make the agent think about all the things we can give to
make the future integration of this format easier." Treat this as a first-class part of the
design.
- **Brainstorm widely** about what a game developer integrating this format later will want.
- **Decide what to include.** Ship what is cheap and useful; list the rest as optional
  extensions with a reason.
- **Ideas to weigh** (not a checklist; add your own):
  - **Versioning.** A semantic format version, a compatibility policy (readers ignore
    unknown fields, namespaced extensions), a changelog, and the JSON Schema published
    beside the docs.
  - **Exact timing beside ms.** Keep the canonical sample index and sample rate so an engine
    can be sample-accurate. State the audio offset convention (when time 0 is), and give
    guidance on output-latency calibration.
  - **Musical context.**
    - The tempo map with time signatures, and bar and beat lines.
    - Sections (verse, chorus, drop, from the structure stage) for lighting and events.
    - A preview window, a loudness or energy curve for visuals, and downbeats.
  - **Per-note detail.**
    - Strength or velocity, detection confidence and timing confidence.
    - Pitch for pitched parts, the drum piece, and a stable id that is the same across
      tiers and maps (the canonical event id).
    - Grid position as an exact beat as well as ms.
  - **Difficulty data.**
    - Notes per second, a density curve, and the tier subset relation (each tier contained
      in the next, useful for adaptive difficulty).
    - Hold counts.
    - Suggested hit windows informed by the measured timing accuracy.
  - **Audio for the game.** Optionally the separated stems per instrument (to mute or
    isolate a part, or punish a miss by dropping that stem). They come from the canonical
    audio, and the manifest names them with checksums.
  - **Integrity.** Checksums of the audio and every map, deterministic output, and
    provenance back to the canonical chart and the pipeline version.
  - **Reference code.** A small reference loader in Python (and possibly a second language
    a game engine uses, such as TypeScript, C# or GDScript), with a conformance test suite.
    Golden example packages built from Tier A (synthetic, licensable, not the human's audio)
    serve as fixtures any implementation can test against.
  - **An integration guide.** How to schedule notes against the audio clock, how to judge
    hits, how to render holds, how to pick a map, and what to do with unknown fields.
- **Keep the core small.** A game that reads only the essentials (notes with times, lanes and
  holds) should need very little code. Everything else is optional and clearly marked.

## Tests and benchmarks

- **Round trip:** canonical, then export, then parse. Every note's time is within the stated
  rounding of its canonical sample. Report at 5/10/20/50 ms anyway (invariant 6); expect
  100 %.
- The schema validates every exported file.
- Piece maps partition the kit map, when the filter design wins.
- Playability metrics on user song 1 (150 BPM), Tier A, `tier_a_struct` and `tier_b_slakh_split`.
- check.sh passes. Test its exit status; do not pipe it into tail.

## Orchestration (the human asked for workmux)

You lead this track. Where it helps, run parallel sub-tasks as workmux worktree agents of
your own. For example: the format research, the exporter with its round-trip tests, the
per-piece selection variants, and the preview tooling.
- **Branching.** Branch sub-tasks from your branch:
  `workmux add <sub-branch> --base track-g-game-export -b -P <prompt-file> --parent-session 0`.
- **Merging.** Merge them into your branch, never into main:
  `workmux merge <sub-branch> --into track-g-game-export`.
- **Load.** At most two sub-agents at once. The machine (15 GB RAM) is shared with tracks E,
  C and SPLIT. This work is light; nothing here needs the heavy lock unless you separate
  audio. If you do, never wrap a separating `m2m` run in `flock`.
- **Hooks.** Do not run `workmux setup`, and do not add hooks.
- **Your brief to each sub-agent** must carry these invariants and the privacy rule.

## Report

Write `docs/tracks/G.md`. It covers:
- the format spec, with examples drawn from Tier A, not the human's audio;
- the ideas you tried, with their numbers;
- the winner;
- the files changed outside the exporter;
- how to reproduce.

Commit on your branch and tell the coordinator (`workmux` status done, with a short summary).
