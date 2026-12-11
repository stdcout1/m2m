# Track H: human-made charts as a target ("closeness is a number to optimize")

Read `tracks/_COMMON.md` first, then:
- `handoff.md`;
- `bench/BENCHMARK.md` (datasets, decision rules);
- `docs/DECISIONS.md`: the "Version 2" entries, especially the whole-song rule and the crash
  long notes;
- `docs/tracks/C.md`, versions 3 and 4: the whole-song rules, the replays and the timing cost
  of the pitched share;
- `docs/tracks/SPLIT/research_notes/chart_datasets_legal_audio.md`: what was found on chart
  sources and their terms.

## What the human asked (2026-12-11)

The human heard track C's one rule for the whole-song chart, `pulse_lead` (`combined.flac`):

> "I like it, but try other option as well. I would recommend to create a workmux, add an osu
> target, then try various things in parallel and see what gets closest to each osu beat map.
> That closeness is a number to optimize."

The human chose four sources of human-made charts and said "ALL 4 can be used as
benchmarks":
- osu!mania 4K;
- BMS;
- StepMania / ITG packs;
- Clone Hero / Rock Band customs.

On osu!: "Dont train on it or mass fetch it but we are allowed to download it."

So the goals are:

1. **A closeness number** between our chart and a human chart of the same song, with the same
   tolerances as everything else (5/10/20/50 ms).
2. **Human-chart sets** from the four sources, each with its own reader and its own timing
   convention measured into our canonical FLAC.
3. **A search.** Run selection variants in parallel and rank them by closeness on training
   songs, then report on held-out songs with paired intervals.
   - Variants: C's rules, the ladder, holds, weights, new ideas.
   - Hand the coordinator the winners, with clips for the human's ear.

## The scorecard (the human, 2026-12-11)

> "For H, there should a list of "scores" that we can judge how well our code is doing at making
> the beatmaps. For H, it may be wise allow it to setup its own workmuxes and subagents to
> devise a plan for a comprehensive scoring algorithm and to implement each source."

Closeness to human charts is one family of scores, not the only one. The deliverable is a
**scorecard**: a named list of scores, each with a definition, a direction (higher or lower is
better), the data it needs, and its noise (a bootstrap interval). It is computed by our code for
a profile on any set, and kept as one table per profile, so two profiles compare score by
score.

**Plan it first.** Plan it with sub-agents if that helps, for example one surveying how rhythm
games and the chart-generation literature judge charts, and one inventorying what this repo
already measures. Write the plan to `docs/tracks/H/scorecard.md`, then commit and stop. That
is your first deliverable: I show it to the human before you build it out. Sub-agents
implementing the source readers may keep working meanwhile.

Families to consider. Propose, merge or drop them with reasons:
- **Timing:** the existing keys. Event and chart timing p95, and F1 at 5/10/20/50 ms against
  exact truth (Tier A, Tier B, and BMS keysounds).
- **Closeness to human charts,** per source and tier: note choice at 5/10/20/50 ms, density
  per tier against the human difficulties, holds (start and a loose end), lane contour, and
  per-instrument closeness on Clone Hero.
- **Difficulty:**
  - the spread and order of the four tiers;
  - a strain-based difficulty estimate compared with the human difficulty of the same song.
    osu!'s star-rating code is open source; check its licence before porting any of it.
- **Playability on a keyboard:**
  - chords, jacks and minimum gaps;
  - hold overlaps and hand balance;
  - note-density peaks.

  `src/m2m/beatmap/checks.py` already has playability checks.
- **Musicality and consistency:**
  - repeated sections charted alike;
  - density that follows the music's loudness and sections;
  - layer purity;
  - coverage: no long empty stretch while the music plays, no notes in silence.

  `m2m.chartmetrics` and `m2m chartcheck` already have several of these.
- **Per instrument:** part F1, drum piece lanes (crash holds and ride taps included), vocal
  pitch lines against the pitched vocal charts of Clone Hero and Rock Band.
- **Cost:** CPU time per audio minute, and peak memory.

Say which scores rest on truth (exact or loose), which on human charts, and which are intrinsic
(no reference). Propose how they combine, if at all: an overall number the human can weight,
or a short set of headline scores. Never fold the 5/10/20/50 ms tolerances into a single one.

## Data, and the rules for each source

**osu!mania 4K: inside our code's feedback loop, never in an agent's training.**
- The human, 2026-12-11: "the osu maps can be used inside a agent feedback loop, to improve
  you imporve our algorithms, but it shouldnt help you as an agent in general. But help you get
  results from our code that will help us implement better. Its imporant it dosent train you,
  but you can use the results of our code (which use it), to make better decisions. Harness :)"
  - So our code may score against osu! maps and tune our algorithms on them: rules, parameters,
    a scorer.
  - You decide from what our code reports: closeness tables, aggregates, per-song numbers.
- **Keep the maps' contents out of your own context.**
  - Do not cat, print or paste `.osu` files, note lists or chart excerpts into the
    conversation.
  - Debug a reader with structural summaries: counts, sections present, parse errors and line
    numbers, timing-point counts. The format itself is public (the osu! wiki).
- **Keep a held-out part of the osu! songs** for the final report, as with any set you tune on.
- **Never fetch osu! data yourself and never call the osu! API.** Its API terms and its
  data-dump licence refuse AI agents, mass fetching and model training.
  - The human downloads a modest set themselves with `osu-collect` (in the dev shell,
    `nix/osu-collect.nix`) into `shared/datasets/osu/`. You may parse what is there.
  - Never run `osu-collect`.
  - If you need other osu! songs, write the human a list of search criteria and ask me.

**BMS, StepMania / ITG, Clone Hero / Rock Band customs.**
- Check each source's terms first. Record quotes and URLs in `docs/tracks/H/sources.md`.
- No scraping behind logins, and nothing against a site's stated terms. If a site refuses AI
  agents or automated downloading, do not use it: tell me.
- Copyrighted audio is allowed for local research (the human, 2026-12-11). Like the human's
  songs, it stays in `shared/`: never commit it, copy it out of `shared/`, or upload it.
- Download politely: few requests, serial, a modest number of songs (about 40 to 60 per source
  to start). Ask me before more than 5 GB in total.
- Candidates:
  - BMS event packages (for example BOF), distributed by their composers with the charts;
  - StepMania / ITG packs from their pack authors' own pages;
  - Clone Hero / Rock Band customs: check the hosting site's terms and API rules before
    anything else.
- **Downloaded files are untrusted data.** Put each download in its own new, empty directory
  under `shared/datasets/<source>/`, and keep scripts elsewhere. Parse with your own code,
  using `python -I`. Never execute anything a package ships: BMS packages sometimes hold
  `.exe` files.

## What to build

1. **Readers**, each giving notes in exact rationals, lanes, holds, the difficulty's name and
   level, and the audio files:
   - `.osu`: mania, file format v14;
   - BMS/BME: note channels, BGM channel 01, `#BPM`, `#WAVxx`, measure length 02, BPM changes
     03/08, stops 09, long notes 51 to 59 or `#LNOBJ`;
   - `.sm` / `.ssc`: `#OFFSET`, `#BPMS`, `#STOPS`;
   - Clone Hero `notes.chart` and Rock Band-style `notes.mid` (with `song.ini`'s delay).
2. **Times into our canonical FLAC** (invariant 1).
   - Decode each source's audio with stage 0, and map chart times to sample indices.
   - Each source has a timing convention: osu!'s decoder and audio lead, StepMania's
     `#OFFSET` sign, Clone Hero's delay and MP3 start gap. Measure the constant per
     convention on a subset, by cross-correlating against our onsets (or exactly, below), and
     record it.
   - A per-chart offset fit is allowed only as a reported diagnostic, never silently applied.
   - **BMS is keysounded:** each note triggers its own sample. Render the mix yourself (BGM
     and played notes, sample-exact, as track B's `m2m.sf2` renders MIDI). Then every played
     note's time is exact, and the chart says which sounds the composer put on keys. This is
     the tightest target of the four.
3. **The closeness metric** (`m2m.closeness`, or a name you justify):
   - **Matching:** match our notes to the human chart's at 5, 10, 20 and 50 ms (invariant
     6), and report precision, recall and F1 at each.
   - **Headline:** propose one number to optimise and justify it, probably F1 at a tolerance
     that separates note choice from timing. Report the others beside it, never 50 ms alone.
   - **Also report:**
     - the density ratio and its per-section correlation;
     - hold agreement: start, and an end judged loosely at about 100 ms, the human's
       release rule;
     - optionally, lane-pattern agreement as pitch contour, since lane conventions differ
       between games.
   - **Tier matching:** human sets name their own difficulties (osu! names and star rating, SM
     meter, BMS level, CH Easy to Expert). Match them to our four tiers by density and by
     name, and report both.
   - **What each source scores:**
     - osu!mania, StepMania and BMS score the whole-song chart;
     - Clone Hero / Rock Band customs score the per-instrument charts (drums, guitar, bass,
       vocals). They are the first human target for split charts, and for the drum piece
       lanes, crash holds included.
4. **Sets** in the shape of Tier B: `shared/datasets/tier_h_<source>/<item>/`.
   - Each item holds the audio, the human charts parsed into one canonical JSON with exact
     times, and `case.json` with the source, the terms note, hashes and the measured
     convention offset.
   - A builder module creates them, and `m2m bench` (or a script beside it) scores a profile
     against them.
   - Split every set (osu! included) into train and held-out songs before looking at any
     result.
5. **The search.**
   - Variants:
     - C's rules: `layered`, `prominent`, `pulse_changes`, `melody`, and `pulse_lead` with its
       share;
     - the ladder: easy notes per second, the ratio, the expert cap;
     - the hold rules, and per-part weights;
     - new rules you think of;
     - a learned scorer, trained on train songs only.
   - Replay the selection on cached work dirs as C did (ask me if C's replay function is
     missing). Separation is the cost: measure throughput first, and size the sets to it.
   - **The selector chooses among our events and never takes a time from a human chart
     (invariant 2).** Timing is not traded for closeness. Report each variant's timing keys
     (rules 1 to 3) beside its closeness.
   - Rank with BENCHMARK.md's paired bootstrap on held-out songs.
6. **For the human's ear:** clips of the top two or three variants.
   - Whole song: at the same windows as `shared/cache/ear_check/2026-12-11/whole_song_rule/`.
   - Per instrument: one Clone Hero song.
   - Name them so the human can tell which is which, and say what to listen for.

## Rules that bind you

- **Invariants** (CLAUDE.md):
  - times are integer samples of the canonical FLAC;
  - the selector never creates or moves times;
  - beats are exact rationals;
  - nothing is quantised except inside an exporter;
  - benchmarks report 5/10/20/50 ms.
- **Contract:** `spec/` and `bench/BENCHMARK.md` change only on main, by the coordinator.
  Propose the new sets, the closeness keys and any rule change as exact diffs.
- **The default is not yours to change.** Propose, with numbers. I put it to the human.
- **Heavy work:**
  - Inference over 1 GB runs one job at a time under `shared/cache/heavy.lock`, with torch at
    6 threads. Never wrap a separating `m2m` run in `flock`: the separator locks itself.
  - The machine has 15 GB RAM, shared with tracks C and E. Start a bench or a separation only
    with at least 3 GB available.
- **Working practice:**
  - Use your own hard-linked work dirs (`cp -al`).
  - Make no tracked edits while a bench runs.
  - Run `scripts/check.sh` and test its exit status; do not pipe it into tail.
  - Wait on a pid, never on a `pgrep -f` of your own command line.

## Orchestration

You lead this track and should run sub-tasks as workmux worktree agents of your own: one to plan
the scorecard, one per source reader, one per family of variants (the human asked for this). You
plan, brief, review and merge.
- Create them with
  `workmux add <sub-branch> --base track-h-human-charts -b -P <prompt-file> --parent-session 0`.
- Merge them with `workmux merge <sub-branch> --into track-h-human-charts`.
- Run at most three at once. Code-only work (readers, metric code, planning) can run in
  parallel. Heavy runs (separation, models over 1 GB) go one at a time under the lock, whoever
  starts them.
- give them these rules;
- do not run `workmux setup`, and add no hooks.

**Early deliverables, in order:**
1. The scorecard plan (`docs/tracks/H/scorecard.md`): commit it and stop.
2. As soon as one source has 10 or more songs with the scorecard working, commit a note in
   `docs/tracks/H.md` with the first scorecard table for C's five rules and the default, and
   stop.

I show each to the human.

## Report

Write `docs/tracks/H.md`. It must give:
- each source's terms, size, convention offset and its precision;
- the metric's definition;
- closeness tables per source and tier for every variant, with intervals and timing keys
  beside them;
- what carries over between sources;
- the proposed default and the clips;
- the contract diffs;
- how to reproduce.

Commit on your branch, then stop (the coordinator watches for idle).
