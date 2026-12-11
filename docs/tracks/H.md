# Track H: human-made charts as a closeness target

Status, 2026-12-11. The track's brief: `tracks/H-human-charts.md`.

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
  - Clone Hero `.chart`, `notes.mid`, `.sng`;
  - osu!mania.

  Tests: `tests/test_human_readers.py`.
- **Closeness** (`m2m.closeness`):
  - keys at 5/10/20/50 ms, density, holds, lanes (splitmetrics' rule);
  - tier pairing by name and by density;
  - corruption tests in `tests/test_closeness.py`.
- **Set `tier_h_sm`** (`shared/datasets/tier_h_sm/`):
  - 33 songs (22 train, 11 held out), 60 s excerpts, StepMania 4-panel charts;
  - convention offset +2.07 ms applied: the lag's interval is [−2.32, −1.28] ms and its MAD over
    22 train songs 1.0 ms.
- **Scoring** (`scripts/track_h/score.py`, `m2m.human.score`):
  - replays C's five rules (`layered`, `prominent`, `pulse_changes`, `melody`, `pulse_lead`),
    all on `v3_layered`'s events as track C's `m2m.replay.whole_song` does, and the default, on
    cached work dirs. `m2m.replay` replaces this replay once it is on main;
  - closeness under both pairings, the event ceiling, the intrinsic keys per tier, and the human
    charts' own values.
- **Running:** the StepMania train songs through `v3_layered`, one at a time, about 10 minutes
  each (`scripts/track_h/run_items.py`). The first table for C's rules and the default
  (deliverable 2) follows at 10 songs.
- **Sub-agents** (workmux, branches off this one):
  - `track-h-bms`: Bemuse download, a sample-exact keysound renderer, `tier_h_bms`;
  - `track-h-ch`: Chorus Encore download (about 40 full-band songs), `tier_h_ch` with true stems.
- **osu!:** waiting for the coordinator to move the download to `shared/datasets/osu/`. The
  inventory code is ready and content-blind (`m2m.human.sets.osu_inventory`).

## A first observation

One song only, so a lead to check, not a result. On the first StepMania song (electronic), C's
five rules score the same closeness to three decimals; only `layer_purity` differs a little.
Split's parts are drums, bass, guitar, piano and vocals. This song's guitar, piano and vocal stems
are silent, and its synths sit in `other`, which is no part. So the rules can only choose between
drums and bass. If that holds over the set, C's rules cannot follow a synth lead, and an `other`
part would be the change to test.
