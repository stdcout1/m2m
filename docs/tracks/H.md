# Track H: human-made charts as a closeness target

Status, 2026-12-11. The track's brief: `tracks/H-human-charts.md`.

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
- **Scoring** (`scripts/track_h/score.py`, `m2m.human.score`, `scripts/track_h/table.py`).
  - It replays C's five rules (all on `v3_layered`'s events, as track C's
    `m2m.replay.whole_song` does), the `+other` variants and the default, on cached work dirs.
    `m2m.replay` replaces this replay once it is on main.
  - It reports closeness under both pairings, the human and event ceilings, the intrinsic keys
    per tier, and the human charts' own values.
- **Running,** one song at a time, about 10 minutes each (`scripts/track_h/run_items.py`): the
  StepMania train songs (10 of 22 done), then the BMS train songs (queued).
- **osu!:** waiting for the coordinator to move the download to `shared/datasets/osu/`. The
  inventory code is ready and content-blind (`m2m.human.sets.osu_inventory`).

## Questions from the sets, for the coordinator

From [H/bms.md](H/bms.md):
1. Timing truth: the note's sample or its keysound's attack? My suggestion is the sub-agent's:
   samples for closeness, attacks for timing keys.
2. Should the 7 charts left out for tempo tricks get renders of their own?
3. Which BMS modes count for density and tier matching (14-key and 9-button)?

From [H/ch.md](H/ch.md):

4. Keep the 6 Harmonix-credited songs (official Rock Band charts shared on Chorus Encore)?
   I would keep them, as the most careful charts, and report them as their own group.
5. Drop the 5 and 10 ms keys for the 10 items whose own sync is more than 5 ms off, or report
   with and without?
6. One vocal chart per song: pair it with each of our vocal tiers by density?

Contract diffs, for main:
- Tier H in `bench/result.schema.json`, and closeness keys in place of `ref_f1_25ms`
  ([H/scorecard_inventory.md](H/scorecard_inventory.md), section 8).
- Dataset rows for `tier_h_bms` and `tier_h_ch` (in their documents).
