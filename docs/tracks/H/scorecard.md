# The scorecard: how we judge the beatmaps our code makes (plan)

Track H, 2026-12-11. The human asked for "a list of "scores" that we can judge how well our code
is doing at making the beatmaps". This is the plan, for the human to read before it is built.

It rests on three documents:
- [scorecard_survey.md](scorecard_survey.md): how rhythm games and the chart-generation
  literature judge charts, with sources and licences;
- [scorecard_inventory.md](scorecard_inventory.md): what this repo already measures, on which
  sets, with which corruption checks, and what is broken;
- [sources.md](sources.md): the terms of each human-chart source.

## In one page

1. **Seven families of scores:** timing, closeness to human charts, difficulty, playability,
   musicality, per instrument, cost.
2. **Every score states its reference**:
   - exact truth (Tier A, Tier B, BMS keysounds);
   - a human chart of the same song;
   - the human band (charts of the same tier on other songs);
   - our own analysis (our sections, bar grid, intensity: *self-referential*, marked so);
   - nothing (intrinsic).
3. **One table per profile and set.** Each score has a direction and a 95 % bootstrap interval
   over songs. Two profiles are compared score by score, paired on the same songs. Sets are never
   pooled: each source and each genre is its own column.
4. **Gates, then headlines, then the rest.**
   - Hard limits (timing, unplayable notes) are gates: pass or fail, never averaged away.
   - One headline per family.
   - The other scores are listed beside their headline.
   - The 5, 10, 20 and 50 ms keys always appear together; no score averages over tolerances.
5. **No single number decides.** The literature found no automatic chart score that has been
   checked against human judgement, and several that reward the wrong thing when optimised:
   - self-similarity rewards looping;
   - pattern likelihood rewards common patterns;
   - star ratings reward one dense burst.

   The variant search optimises one headline at a time, under the gates, and every score must
   pass a corruption test before it may rank anything. An overall number is offered for the
   human to weight, as a summary to read.
6. **The human ceiling.** Two human charts of one song agree on only about three quarters of
   their onsets (a 2026 paper: F1 0.75 to 0.80 at 25 ms between adjacent difficulties). We
   measure that ceiling on our own sets and report closeness beside it.

## The families

Columns:
- **ref**: X exact truth, H human chart, B human band, S self-referential, I intrinsic;
- **dir**: ↑ higher is better, ↓ lower, →1 or →0 nearest that value, *band* inside the human
  band, *check* pass or fail;
- **new**: the key does not exist yet.

### 1. Timing: does every note sit on its sound?

| key | ref | dir | new | note |
|---|---|---|---|---|
| `note_precision_{5,10,20,50}ms` | X | ↑ | | Tier A and B; our notes on true onsets |
| `note_timing_p95_ms`, `note_timing_bias_ms` | X | ↓, →0 | | |
| `keysound_precision_{5,10,20,50}ms`, `keysound_timing_p95_ms` | X | ↑, ↓ | new | BMS: notes on the composer's own keysounds, rendered sample-exact. The only exact truth on whole real songs |
| `timing_p95_ms`, `f1_{5,10,20,50}ms` | X | ↓, ↑ | | events, before selection |
| `part_timing_p95_ms_tight`, `part_f1_tight_*ms` | X | ↓, ↑ | | per instrument |
| `grid_err_t_ms_p95`, `octave_ok` | X | ↓, ↑ | | the beat grid |
| `anchored_offset_ms`, `onset_support_{10,20}ms` | I | →0, ↑ | | sanity checks: our notes come from the envelope they are judged on, so they score high by construction. Computed on the human charts too |

- **Headline:** `note_timing_p95_ms` on Tier A and on the BMS keysounds.
- **Gate:** no variant may move it, or `note_precision_10ms`, outside the default's interval
  (bench/BENCHMARK.md rules 1 to 3). The selector never takes a time from a human chart.

### 2. Closeness: do we choose the notes a person would?

`m2m.closeness`, per source, per tier pairing. Every key at 5, 10, 20 and 50 ms where it has a
tolerance.

| key | ref | dir | new | note |
|---|---|---|---|---|
| `close_{precision,recall,f1}_{5,10,20,50}ms` | H | ↑ | | onsets (notes within 20 ms of the first are one), matched one to one, after the source's measured convention offset |
| `close_ceiling_f1_*ms` | H | – | new | the same F1 between two human charts of the song at adjacent difficulties: the ceiling |
| `close_density_ratio` | H | →1 | | our onsets per second over theirs |
| `close_density_corr` | H | ↑ | | correlation of onset counts in 8 s windows: busy where they are busy |
| `close_hold_{precision,recall}`, `close_hold_end_within_{5..100}ms` | H | ↑ | | holds by start at 50 ms; ends judged at the human's 100 ms |
| `close_lane_contour`, `close_lane_reversal_rate` | H | ↑, ↓ | | where both have lanes: our lane moves the way theirs does (splitmetrics' rule) |
| `close_offset_ms`, `close_pair_mad_ms` | H | – | | diagnostics: bias and spread of matched pairs, which separate timing from choice |
| `event_ceiling_recall_*ms` | H | – | new | the human's onsets within reach of any event of ours: the most any selection can reach |

Each human chart is paired with one of our tiers in two ways, both reported:
- **by name** (their Hard with our hard), which tests the ladder;
- **by density** (our tier with the nearest onsets per second), which tests the choice of notes
  at a matched density.

**Headline: `close_f1_50ms` paired by density,** as a share of the human ceiling and raw, with
5, 10 and 20 ms beside it.
- At 50 ms, timing barely matters: ours (p95 about 3 ms on Tier A) and theirs (charts snap to a
  grid). So the number measures choice, and the tighter keys add timing agreement.
- Per-song chart offsets reach 14 ms on the StepMania set (one charter's offset; the source's
  convention is tight: its spread over songs, the MAD, is 1 ms). At 20 ms such songs would lose on timing what they
  win on choice.
- Open: if the matched pairs' spread (`close_pair_mad_ms`) stays under 5 ms on a source, F1 at
  20 ms measures choice there too.

**What each source scores:**
- StepMania, osu!mania and BMS score the whole-song tiers.
- Clone Hero scores the per-instrument charts:
  - drums, guitar, bass and vocals;
  - the drum pads, with the cymbal flag against our pieces and crash holds;
  - the vocal pitch.

**Closeness is relative to our attack convention.** Each source's offset is measured against our
own onset envelope. So a constant lateness shared by our envelope and our refiner is invisible
to closeness; Tier A and the BMS keysounds catch it.

### 3. Difficulty: is each tier as hard as its name, and the ladder like a human's?

| key | ref | dir | new | note |
|---|---|---|---|---|
| `sr_{tier}` | I | band | new | osu!mania's star rating (strain) of our tier |
| `sr_rank_corr` | H | ↑ | new | Spearman, per source, between the estimate and the human labels (SM meter, BMS level, osu! difficulty order, CH tier): validates the estimate on human charts before we use it on ours |
| `sr_gap` | H | band, →0 | new | our tier's rating minus that of the human chart paired by name |
| `tier_order_ok` | I | check | new | ratings and onsets per second rise from easy to expert, with no gap larger than the human ladders show |
| `tier_spread` | B | band | new | log ratio of expert to easy onsets per second, against the human ladders of the source |
| `groove_radar` (stream, voltage, air, freeze, chaos) | I | descriptive | new | StepMania's five formulas (MIT); chaos from our exact beats |
| `density_err` | S | check | | against our own ladder's target, so it is a check |

**The estimate.** We port osu!mania's star rating:
- it is MIT (ppy/osu; we keep ppy's notice in the ported file), about 150 lines of Python;
- it needs only each note's lane, start and end;
- `rosu-pp-py` (MIT) checks the port on our own exported maps.

The alternatives are worse:
- Etterna's MinaCalc is large and still retuned;
- Quaver's is MPL;
- Star Rating Rebirth has no licence, so we do not copy it.

Two forms:
- **with lanes**, for per-part maps and the human charts;
- **one lane** (every note in one column, chords merged), for the whole-song tiers against human
  charts collapsed the same way. Our whole-song maps have no lanes (inventory, 3.4).

The survey warns that a star rating "becomes really high just because of one really dense part".
So the rating is a band score, never a search objective.

**Headline:** `sr_rank_corr` (does the estimate rank human charts as people did), then
`tier_order_ok`, then the share of our tiers inside the human band.

### 4. Playability on a keyboard

The whole-song maps are one lane by design (`lanes.scheme: single`). The per-part maps have lanes
(`drum_kit`; `pitch_rank` with 3 to 5 lanes). So lane-based scores run on per-part maps; gap
scores run on all maps. The thresholds come from osu!mania's ranking criteria (numbers are facts;
the wiki's text is CC BY-NC), Etterna and Clone Hero's scanner (MIT).

| key | ref | dir | new | note |
|---|---|---|---|---|
| `hard_violations` | I | check, 0 | new | two notes on one lane at once; a hold under 24 ms; more than 6 keys at once; an empty lane |
| `flam_rate` | I | ↓ | new | notes 1 to 35 ms apart that are not one chord, per 100 notes. The specific risk of an unquantised multi-stem chart: two stems' notes land a few ms apart |
| `gap_violations_per_min` | I | ↓ | new | objects under 35 ms apart; a hold's end under 24 ms before the next note on its lane; holds under 28 ms |
| `snap_violations_{tier}` | I | ↓ | new | per tier, the criteria's limits scaled to tempo: easy no consecutive 1/4, at most 5 consecutive 1/2, chords of 2; normal no 1/6 |
| `check_rate_{short_gap,note_in_hold,lane_overlap}` | I | ↓ | | the export's checks (beatmap/checks.py) per 100 notes, pooled with intervals |
| `jack_rate`, `anchor_rate`, `chord_share`, `hand_balance` | B | band | new | per-part maps; descriptive (no published threshold for hand balance) |
| `peak_nps`, `density_spike` | B | band | | the highest 1 s onsets per second; the 95th percentile jump in local density, against the human band (ChartGenEval's definition, MIT) |

- **Headline:** the share of maps with no hard violation, then `flam_rate`.
- **Gate:** no hard violation, and `flam_rate` no worse than the default's interval.

### 5. Musicality and consistency

| key | ref | dir | new | note |
|---|---|---|---|---|
| `coverage_gap_s` | I | ↓ | new | the longest stretch with no note while the mix is loud (above its median level) |
| `notes_in_silence` | I | ↓ | new | the share of notes where the mix is near silent |
| `loudness_corr` | I | ↑ | new | rank correlation of onsets per bar with the mix's loudness per bar, measured from the audio (independent of our sections) |
| `repeat_consistency` | S | ↑, guarded | | sections of one repeat cluster charted alike. It rises when a chart loops one bar (inventory, section 7), so it is reported only beside `loop_rate` |
| `loop_rate` | B | band | new | 4-gram repetition of inter-onset patterns, against the human band (ChartGenEval's definition) |
| `close_repeat_agreement` | H | ↑ | new | where the human chart repeats a section's pattern, ours does too |
| `pacing_corr`, `downbeat_coverage` | S | ↑, band | | against our own intensity and bar grid |
| `layer_purity` | I | band | | descriptive |
| `subset_consistency`, `supported_notes` | I | check | | 1.0 on today's selectors: invariant checks, not scores |

**Headline:** `coverage_gap_s` and `notes_in_silence` (the two faults a listener hears at once),
then `loudness_corr`.

### 6. Per instrument

| key | ref | dir | new | note |
|---|---|---|---|---|
| `part_f1_{5..50}ms@<part>.<tier>`, `presence_f1`, `drum_lane_accuracy` | X | ↑ | | Tier B |
| `crash_recall`, `crash_precision` | X | ↑ | | track E's event keys |
| `piece_f1_*ms@drums.<piece>.<tier>` | X | ↑ | new | each drum-piece chart against its own piece's truth (today against every onset) |
| `close_part_f1_*ms@<part>.<tier>` | H | ↑ | new | Clone Hero parts |
| `close_drum_pad_agreement` | H | ↑ | new | our pad against theirs (kick, snare, toms, cymbals) at matched onsets |
| `close_pitch_cents_mad`, `close_pitch_voicing_f1` | H | ↓, ↑ | new | our pitch lines against Clone Hero's charted vocal notes |

**Headline:** `part_f1_10ms` per part (rule 2), and `close_part_f1_50ms` per part on Clone Hero.

### 7. Cost

| key | dir | note |
|---|---|---|
| `wall_s_per_audio_min` | ↓ | per song, per stage; the runner logs it |
| `peak_rss_mb` | ↓ | per song: each item in its own process, so the maximum is the song's (new) |
| `replay_s_per_song` | ↓ | a selection replay, which is what the search costs (new) |

## Noise

- **Per song first.** A song's value is the mean over its charts (over its human charts, for
  closeness), so a song with eight difficulties weighs no more than one with two.
- **Bootstrap:** 95 % percentile, 2000 resamples of songs, paired between profiles. A pooled value
  is recomputed per draw, as `scripts/split_bench.py` does, so its interval contains the point.
- **Rows are kept:** per-song rows go into the results file, so any interval can be recomputed.
- **Corruption checks** gate every score (bench/BENCHMARK.md). A score is reported only after it
  moves under its corruption. The corruptions:
  - shift all notes 15, 30 and 60 ms;
  - loop one bar;
  - drop and double notes;
  - reverse the density sections;
  - drop holds, halve their ends;
  - shuffle and mirror the lanes;
  - move notes into silence;
  - swap two tiers.

  Closeness's checks are written and pass (`tests/test_closeness.py`). A score that moves the
  wrong way, as `repeat_consistency` does under a loop, gets a guard or is dropped.

## How the scores combine

1. **Gates:** timing (family 1), hard playability violations and flams (family 4), and the
   checks. A variant that fails a gate is not ranked.
2. **Rank** on one headline at a time, on held-out songs, with bench/BENCHMARK.md's paired
   bootstrap: a win needs its interval clear of zero. The search's objective is closeness; every
   other headline is reported beside it, and a variant that wins closeness but loses another
   family's headline beyond its interval is flagged to the human, not adopted.
3. **For the human, a profile:** the seven headlines as band scores on one 0 to 1 scale
   (ChartGenEval's form: 1 inside the human band, falling off outside it). An overall number is
   the weighted mean of those, with weights the human sets (equal per family to start). It is a
   summary, never a rule; no source has validated any weighting against people's judgement, so
   the weights should come from the human's ear tests.

## Sets, and what each scores

| set | reference | songs | families |
|---|---|---|---|
| Tier A | exact truth | synthetic cases | timing, per instrument, intrinsic |
| Tier B | exact truth, stems and MIDI | per genre sets | timing, per instrument, intrinsic |
| `tier_h_sm` (OutFox Serenity) | human, StepMania 4-panel | 33: 22 train, 11 held out | closeness, difficulty, bands |
| `tier_h_bms` (Bemuse; sub-agent at work) | exact keysounds + human | being built | timing, closeness, difficulty |
| `tier_h_ch` (Chorus Encore; sub-agent at work) | human, per part, true stems | about 40 | per instrument, closeness |
| `tier_h_osu` (the human's download) | human, osu!mania 4K | about 621 beatmapsets | closeness, difficulty, bands |

**Throughput, measured.**
- An item (a 60 s excerpt) costs about 570 to 600 s of wall time through the pipeline today,
  93 % of it separation, with tracks C and E sharing the machine.
- A selection replay costs 10 to 20 s per variant per song (C's five rules and the default:
  77 s per song, or 116 s with the intrinsic keys).
- So the search is cheap once a song is separated, and the number of separated songs is the
  limit: about 6 per hour, one at a time under the heavy lock.

**osu! sizing.**
- **Human-only scores need no separation:** the human ceiling, the human bands (star rating,
  jacks, peak density, loop rate) and the tier ladders. They run on every chart of all 621 sets,
  in minutes.
- **A scoring subset for our charts:** 15 songs per genre (electronic, pop, rock) and 15 hip hop,
  60 songs, about 10 hours: one night.
  - It is chosen by our code, content-blind: one set per audio file, sets with at least two 4K
    difficulties, at least 90 s of audio, taken in hash order.
  - Each genre is split 70 % train and 30 % held out by a hash of the song, before any result is
    seen.
- **A second night** adds 15 per genre only if the first table's intervals cannot separate the
  variants. The songs needed are computed from those intervals.

## Building it

- **`m2m.scorecard`:** a registry of scores (key, family, reference, direction, needs, corruption,
  function), reusing the existing metrics rather than copying them.
- **`m2m scorecard --profile P --set S [--split heldout] [--against P2]`:** writes one JSON per
  (profile, set) under `shared/results/H/scorecard/`, with per-song rows, and a markdown table.
- **Already running:** `scripts/track_h/score.py` replays C's five rules and the default on a set,
  with the closeness keys under both pairings, the event ceiling, the intrinsic keys per tier
  and the human charts' own values. It becomes the scorecard's first module.
- **Work packages for sub-agents,** at most three at once:
  1. difficulty: the star-rating port, its cross-check, the groove radar, the ladder keys;
  2. playability: the hard limits, flams, gap and snap violations, the lane rates;
  3. musicality: coverage, loudness correlation, loop rate, repeat agreement, and the corruption
     tests;
  4. the scorecard runner and tables, with the cost keys.

  The readers and sets continue meanwhile: BMS and Clone Hero now, osu! when the data is moved.

## Contract changes to propose (on main, by the coordinator)

From the inventory, section 8. They are exact diffs there; I will finalise them with the first
results.
1. `bench/result.schema.json`: `track` H and `tier` H.
2. `bench/BENCHMARK.md`, "Charts": replace `ref_f1_25ms` (one tolerance; null in all 950 result
   files) with the closeness keys at 5, 10, 20 and 50 ms, and a section defining them.

## Found along the way, for other tracks

From the inventory, section 7:
- Split hold metrics match a drums chart's holds to bass sustains only, so crash holds count as
  spill, against the contract (tracks E and SPLIT).
- `boundary_*_0.5s` holds a dot, which the schema reserves for classes (track R).
- `m2m bench`'s `f1_10ms` interval is of the mean per-song F1 around a pooled point.
- `osu.star_rating` is parsed from the difficulty name, not computed: rename it.

## Questions for the human

1. **Closeness headline:** F1 at 50 ms (choice alone) or at 20 ms (choice and timing)?
2. **The overall number:** wanted? If so, with which weights per family?
3. **osu! subset:** 60 songs (one night) to start: enough, or more nights?
4. **Whole-song lanes:** our whole-song maps are one lane, while the human sets are 4K. Should the
   whole song get a 4-key lane assignment (an exporter step that moves no time), so keyboard
   playability and lane closeness apply to it as well?
