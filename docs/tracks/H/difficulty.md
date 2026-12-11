# Scorecard family 3: difficulty

Track H sub-agent, branch `track-h-sc-difficulty`, 2026-12-11. Spec: `docs/tracks/H/scorecard.md`,
family 3. Module `src/m2m/scorecard/difficulty.py` (family `difficulty`), tests
`tests/test_scorecard_difficulty.py`, scripts `scripts/track_h/difficulty_{crosscheck, bands,
report}.py`, bands `src/m2m/scorecard/bands/difficulty.json`. Every number below is an aggregate;
no osu! map's contents, names or metadata were printed or read by me.

## In short

- **The port is exact.** On all 1,820 human osu!mania maps of the 621 sets, given osu!'s own note
  order, it equals rosu-pp-py 4.0.2 to 1.8e-15 stars, and on 20 synthetic maps our code writes
  (chords, jacks, long notes, 4 and 7 keys) to 4.4e-16. Through `Notes`, which sorts a chord by
  lane, 2 maps move by more than 0.01 stars (0.012, 0.024): osu!'s rating depends on the order of
  simultaneous long notes.
- **Does the rating rank the human charts as people did? Yes, within a song,** on every source:
  - StepMania 0.99 [0.98, 1.00] (30 songs);
  - BMS 0.92 [0.85, 0.97] (49 songs);
  - Clone Hero: drums 1.00, guitar 0.98, bass 0.95 [0.90, 0.99], keys 0.92;
  - osu!mania 4K 0.97 [0.96, 0.98] (258 sets; 99 % of sets at 0.8 or more).

  The one-lane form ranks almost as well (0.88 to 0.99), and the two forms order charts alike
  (Spearman 0.89 to 0.99 per source).
- **But the rating ranks no better than onset rate.** Within a song, onset rate ranks the human
  charts as well as the rating does, except on Clone Hero drums, where the rating wins by 0.027
  [0.019, 0.036]. Across songs, against the StepMania meter, the rating, the one-lane rating and
  onset rate all reach 0.97 [0.96, 0.98]. Against the BMS level the rating reaches 0.86 and onset
  rate 0.84 (difference +0.02 [−0.01, +0.05]). On these 60 s excerpts the rating's extra
  structure (jacks, chords, holds) is not yet shown to matter. It stays a band score.
- **Where our tiers fall** (v3_layered, 22 StepMania train songs, one-lane form):
  - easy (1.0 onsets/s, as the human asked) sits inside the StepMania and BMS bands;
  - **normal and hard are light:** 0.68 [0.57, 0.79] and 0.79 [0.65, 0.93] of the human
    StepMania chart's onsets of the same name, at the bottom of the bands;
  - expert matches StepMania's onsets (1.15 [0.88, 1.51]) and is inside the band on 50 % of songs
    by rating (the rest above or below its 2.22 to 4.21);
  - every ladder rises (`tier_order_ok` 22 of 22); `tier_spread` 1.78 [1.63, 1.92] is inside
    StepMania's band (1.10 to 2.02) on 82 % of songs;
  - osu!mania charts are denser at every tier (their easy: 1.9 to 3.7 onsets/s), so against osu!
    our easy, normal and hard sit below the band.
- **Per-part maps** against Clone Hero: drums easy is light (27 % inside; 0.97 onsets/s against
  1.5 to 2.5), drums expert near the top; bass inside on 50 to 70 %.

## The keys

Kinds: `chart` runs on our charts and on every human chart; `pair` on our tier against one human
chart; `ladder` on our four whole-song tiers with the song's human charts. Reference letters and
directions as the plan's legend.

| key | kind | ref | dir | definition | guarded by |
|---|---|---|---|---|---|
| `sr` | chart, needs lanes | I | band | osu!mania's star rating (port), the chart's lanes as columns | double ↑, drop ↓ |
| `sr_1lane` | chart | I | band | the same on the chart's onsets in one column, each hold cut at the next onset | double ↑, drop ↓ |
| `onset_rate` | chart | I | band | onsets per second, first to last onset ±1 s (as `closeness` measures `nps_human`) | double ↑, drop ↓ |
| `radar_stream`, `radar_air`, `radar_freeze` | chart | I | info | StepMania's groove radar: notes/s / 7; rows of 2+ notes per s; holds per s | double, drop; drop_holds → 0 |
| `radar_voltage`, `radar_chaos` | chart, needs beats | I | info | densest 8 beats (notes/beat × beats/s / 10); rows off the 8th grid per s / 2 | drop ↓; offgrid ↑ (chaos) |
| `sr_gap` | pair | H | →0 | our `sr_1lane` minus the human chart's | double ↑, drop ↓, swap_tiers ↑ |
| `sr_gap_lanes` | pair | H | →0 | `sr` minus `sr`, where both charts have lanes | double ↑, drop ↓ |
| `tier_order_ok` | ladder | I | check | `sr_1lane` and `onset_rate` rise easy → expert, no onset-rate step (log) above the human ladders' 90th percentile | swap_tiers → 0; a thinned easy → 0 |
| `tier_spread` | ladder | B | band | log(expert's onset rate / easy's) | swap_tiers → negative |
| `ladder_ratio_{easy,normal,hard,expert}` | ladder | H | →1 | our tier's onsets over the human chart's of the same name, over its span ±1 s (several: median) | double ×2, drop ×½ |
| `ladder_log_err` | ladder | H | ↓ | mean \|log ladder_ratio\| over the tiers paired | double, drop, swap_tiers ↑ |
| `sr_rank_corr` (headline) | ladder | H | ↑ | Spearman within a song and mode between `sr` and the human labels | swap_tiers ↓ |
| `sr_1lane_rank_corr` | ladder | H | ↑ | the same for `sr_1lane` | swap_tiers ↓ |

Human labels: the StepMania meter and the BMS `#PLAYLEVEL` as written; osu! and Clone Hero by the
order of the difficulty's name (`m2m.closeness.tier_by_name`: easy 0 to expert 3). A song's value is
the mean over its modes (Clone Hero: parts); a mode with fewer than two distinct labels is left out.

### Corruption results

Every key moved the right way under every corruption it names. None was dropped, and none needed
a guard (`tests/test_scorecard_difficulty.py`, 18 tests; they pass).
- **Synthetic** (always runs): a four-tier ladder at 120 BPM (easy 1 note/s with holds, normal 2,
  hard 4, expert 8 with chords):
  - `sr`, `sr_1lane`, `onset_rate` rise under `double` and fall under `drop` on every tier;
  - stream and air fall under `drop`; freeze goes to 0 under `drop_holds`;
  - voltage and chaos fall under `drop` (voltage is pinned to 38/8 × 2 / 10 on expert, chaos to
    240 off-grid rows over 70 s); `offgrid` gives hard (all 8ths, chaos 0) a chaos above 0;
  - `sr_gap` and `sr_gap_lanes` are 0 for identical charts, positive under `double`, negative
    under `drop`, and above 1 star when `swap_tiers` puts expert in easy's place;
  - the ladder: `tier_order_ok` is 1, then 0 under `swap_tiers` and 0 when easy is thinned to a
    step wider than the human ladders' 90th percentile; `tier_spread` turns negative under
    `swap_tiers`; `ladder_ratio_*` are 1, then 2.0 under `double` and 0.4 to 0.6 under `drop`;
    `ladder_log_err` rises from 0 under all three;
  - `sr_rank_corr` and `sr_1lane_rank_corr` are 1.0, then below 0.5 when the easy and expert
    charts' notes are exchanged under their labels.
- **A real song** (the first StepMania train song with a chart; skipped on a fresh clone):
  - our four whole-song tiers (`sr_1lane`, `onset_rate`) and `drums.expert` (`sr`) under
    `double` and `drop`;
  - the radar on our expert (stream under `double` and `drop`; freeze under `drop_holds`; voltage
    and chaos under `drop`; chaos under `offgrid`);
  - `sr_gap` against each human chart paired by name under `double` and `drop`;
  - the ladder under `swap_tiers` (check 0, spread negative) and `double` (ratios rise);
  - `sr_rank_corr` falls when the lowest- and highest-rated human charts swap notes.
- **Blind spots, by design:**
  - `sr` and `onset_rate` do not move under `reverse_density` or `loop_bar`: they are a peak
    measure and a rate, used as bands, not as closeness;
  - `sr` rises with one dense burst (osu!mania's mapping guide says so), which is why it is never
    a search objective;
  - the radar keys are descriptive (`info`) and rank nothing.

## The star rating: port and cross-check

**Source.** ppy/osu at `6de01889181489597befc0aa2e6b2477b8cfd571` (master, 2026-12-11),
`ManiaDifficultyCalculator.Version => 20241007`:
- `osu.Game.Rulesets.Mania/Difficulty/`: `ManiaDifficultyCalculator.cs`, `Skills/Strain.cs`,
  `Evaluators/IndividualStrainEvaluator.cs`, `Evaluators/OverallStrainEvaluator.cs`,
  `Preprocessing/ManiaDifficultyHitObject.cs`; `MathUtils/LegacySortHelper.cs`;
- `osu.Game/Rulesets/Difficulty/`: `Skills/StrainSkill.cs`, `Skills/StrainDecaySkill.cs`,
  `Preprocessing/DifficultyHitObject.cs`, `Utils/DiffUtils.cs`;
- `Precision.DefinitelyBigger` from ppy/osu-framework at `fe47c276c0e980b9e5eee2ac27bcf2a33ee281b3`.

Licence: MIT ("Copyright (c) 2025 ppy Pty Ltd"); the notice and the licence text head the module.
The algorithm's last change was #33411 (2025-06-27, the evaluators); the later commits to these
files (#37850, 2026-07-01, and #38818, 2026-09-15) only rename helpers and move the clock rate.

**What the port keeps exactly:**
- osu!'s legacy sort (.NET 4.0's unstable depth-limited quicksort on the rounded start time,
  banker's rounding), so simultaneous notes end up in osu!'s order;
- the first object is no difficulty object; `ColumnStrainTime` is the absolute start time for a
  column's first difficulty object;
- the 400 ms sections aligned to absolute time from the first difficulty object, each starting
  from the decayed strain carried in, sections at 0 left out, the 0.9 weighting and × 0.018;
- `StrainDecaySkill`'s arithmetic as written (`current += (h + o − current) × 1`), so results
  match to the last bits.

**Cross-check with rosu-pp-py 4.0.2** (MIT; `shared/envs/rosu-pp`), on `.osu` files our own code
writes and on the human maps (`scripts/track_h/difficulty_crosscheck.py`):

| maps | order fed to the port | n | correlation | \|Δ\| median | p95 | max | over 0.01 |
|---|---|---|---|---|---|---|---|
| synthetic: streams, jacks, chords, long notes, release spacing, ties, breaks; 4K and 7K | the file's | 20 | 1.000000 | 0 | 2.2e-17 | 4.4e-16 | 0 |
| the same | the repo's reader (start, then lane) | 20 | 0.999964 | 1.9e-5 | 0.023 | 0.023 | 5 |
| human osu!mania, all 621 sets (1,820 mania maps; 4K 1,720, 5 to 18 keys 100) | the file's, stably by time | 1,820 | 1.000000 | 0 | 0 | 1.8e-15 | 0 |
| the same | the repo's reader (start, then lane) | 1,820 | 1.000000 | 0 | 1.0e-6 | 0.024 | 2 |

- **The port is exact**: given osu!'s order it equals rosu-pp to rounding on every map.
- **The only differences come from the order of simultaneous notes.** `Notes` (and
  `m2m.human.osumania`) sort a chord by lane, osu! keeps the file's order, and osu!'s rating
  depends on that order in two places: which note of the first chord is dropped, and the closest
  release among chord-mates already processed (`OverallStrainEvaluator`). 93 of 1,820 maps move
  by more than 1e-6 stars; the 2 over 0.01 (0.012 and 0.024) are both 4K, over 20 % long notes,
  with chords of long notes (1,461 of the 1,820 maps have a long note in a chord). Nothing else
  (old formats, zero-length holds, fractional milliseconds: none in the set) is involved.
- For our own charts no file exists; the order (start, then lane) is the one an exporter writing
  notes by lane would give osu!, so `sr` is what osu! would compute on that export.

## The groove radar

StepMania's `NoteDataUtil::CalculateRadarValues`, stepmania/stepmania branch `5_1-new` at
`7cbaff8ce2dcbede32dd3d6f3f2d8fafeafd674e` (`src/NoteDataUtil.cpp`, `src/NoteTypes.cpp`). README:
"All of our source code is under the MIT license"; the file's own notice ("(c) 2001-2004 Chris
Danford, Glenn Maynard", MIT-style) heads the module. As written there:
- stream `= notes / seconds / 7`; air `= jumps / seconds` (a row's second note makes a jump);
  freeze `= holds / seconds`; chaos `= rows off the 8th grid / seconds × 0.5`;
- voltage `= (most notes in a window of 8 beats / 8) × average beats per second / 10`; the window
  ends on a row and keeps notes at most 8 beats older (both ends in).

Adaptations, all in the module's docstring:
- **Seconds** are the item's audio length; every chart of an item (ours and the human ones) shares
  it, so they compare.
- **Average beats per second.** StepMania divides the chart's last beat by the song's seconds. An
  excerpt starts mid-song on a human chart's grid (its first beat is not 0), so here it is the
  chart's own beats over its own seconds, first note to last.
- **Chaos from exact beats:** a row is off the 8th grid when twice its beat is not whole, which is
  StepMania's `GetNoteType(row) >= NOTE_TYPE_12TH` without the 1/48 quantisation.
- Rolls count as freezes (the readers keep a roll's end like a hold's); mines, lifts and fakes are
  not in the human charts.

## The human bands

`src/m2m/scorecard/bands/difficulty.json` (29 KB, numbers only; `scripts/track_h/difficulty_bands.py`,
309 s). `difficulty.band_for(source, tier, key)` reads it. Each band covers one source:
- `sm`: tier_h_sm, dance-single; `bms`: tier_h_bms, bms-7k (lanes: 8 with the scratch);
- `ch.drums`, `ch.guitar`, `ch.bass`: tier_h_ch per part;
- `osu`, pooled over all 621 sets, and one band per folder `search-*`.

The tier_h bands use train songs only and 60 s excerpts. The osu! bands use whole maps, 4K only
(1,720 of 1,820 mania maps; the rest are 5 to 18 keys). Tiers are by name, so charts with
unnamed tiers are left out: 719 of the 1,720 osu! 4K maps, 18 of 115 BMS and 2 of 106 StepMania
charts.

**`sr`**, p10–p90 (n charts)

| tier | sm | bms | ch.drums | ch.guitar | ch.bass | osu |
|---|---|---|---|---|---|---|
| easy | 0.59–1.20 (43) | 0.65–1.48 (14) | 0.91–1.58 (28) | 0.63–1.08 (28) | 0.60–1.09 (28) | 1.03–1.62 (194) |
| normal | 1.03–1.73 (20) | 1.08–2.16 (26) | 1.27–1.97 (28) | 0.98–2.11 (28) | 0.73–1.69 (28) | 1.67–2.35 (206) |
| hard | 1.30–2.26 (22) | 1.71–3.33 (23) | 1.76–2.47 (28) | 1.30–2.53 (28) | 0.98–1.81 (28) | 2.40–3.44 (306) |
| expert | 1.62–2.78 (19) | 2.41–5.14 (34) | 2.02–3.29 (28) | 1.58–3.01 (28) | 1.04–1.99 (28) | 3.39–4.86 (295) |

**`sr_1lane`**, p10–p90 (n charts)

| tier | sm | bms | ch.drums | ch.guitar | ch.bass | osu |
|---|---|---|---|---|---|---|
| easy | 0.60–1.19 (43) | 0.72–1.83 (14) | 0.93–1.35 (28) | 0.64–1.16 (28) | 0.61–1.12 (28) | 1.19–2.02 (194) |
| normal | 1.17–2.37 (20) | 1.31–2.87 (26) | 0.97–1.65 (28) | 0.97–1.60 (28) | 0.80–1.70 (28) | 1.89–2.84 (206) |
| hard | 1.76–3.24 (22) | 2.33–4.07 (23) | 1.53–2.32 (28) | 1.27–1.97 (28) | 1.22–1.91 (28) | 2.44–4.21 (306) |
| expert | 2.22–4.21 (19) | 2.33–4.69 (34) | 1.86–3.14 (28) | 1.63–2.78 (28) | 1.36–2.22 (28) | 3.04–5.71 (295) |

**`onset_rate`** (onsets per second), p10–p90 (n charts)

| tier | sm | bms | ch.drums | ch.guitar | ch.bass | osu |
|---|---|---|---|---|---|---|
| easy | 0.50–2.00 (43) | 0.70–2.38 (14) | 1.49–2.54 (28) | 0.59–1.67 (28) | 0.60–1.59 (28) | 1.88–3.67 (194) |
| normal | 1.77–3.74 (20) | 1.86–4.09 (26) | 1.70–3.09 (28) | 1.19–2.72 (28) | 1.04–2.78 (28) | 3.31–5.24 (206) |
| hard | 2.73–5.69 (22) | 3.76–6.45 (23) | 3.08–4.33 (28) | 1.53–3.81 (28) | 1.52–3.62 (28) | 4.49–7.70 (306) |
| expert | 3.55–7.32 (19) | 3.84–8.69 (34) | 3.78–5.21 (28) | 1.87–4.75 (28) | 1.68–4.22 (28) | 5.69–10.87 (295) |

**Ladders** (per song and mode, or per osu! set), p10–p90 (n)

| key | sm | bms | ch.drums | ch.guitar | ch.bass | osu | pooled |
|---|---|---|---|---|---|---|---|
| tier_spread | 1.10–2.02 (16) | 1.07–1.81 (11) | 0.57–1.15 (28) | 0.65–1.65 (28) | 0.47–1.42 (28) | 0.55–1.26 (90) | 0.56–1.61 (201) |
| step_log_rate | 0.22–1.08 (54) | 0.12–0.86 (56) | 0.00–0.64 (84) | 0.04–0.67 (84) | 0.03–0.68 (84) | 0.07–0.55 (522) | 0.05–0.65 (884) |
| step_sr_1lane | 0.34–1.28 (54) | 0.29–1.35 (56) | 0.00–0.91 (84) | 0.03–0.79 (84) | 0.04–0.63 (84) | 0.12–1.46 (522) | 0.07–1.34 (884) |

- The four osu! folders agree: their expert `sr_1lane` medians are 4.0 to 4.8.
- The osu! maps are denser than the other sources at every tier. They are whole maps, while the
  other sets are 60 s excerpts. And osu! names its tiers differently: tier_by_name maps "Insane"
  to expert, and osu!'s easy charts have a median of 2.9 onsets/s.
- `tier_order_ok` takes its step limit from the song's source (`step_log_rate` p90; StepMania
  1.08), or from `pooled` when the source has no band.

## Does the rating rank the human charts as people did?

`sr_rank_corr` and `sr_1lane_rank_corr` (mean over songs, 95 % bootstrap over songs, 2000
draws), every song of each set (the rating is not tuned on anything, so held-out songs are
used too). The last column: Spearman between `sr` and `sr_1lane` over the source's charts, pooled
and within a song.

| source | modes | sr_rank_corr | sr_1lane_rank_corr | sr vs sr_1lane |
|---|---|---|---|---|
| StepMania | dance-single | 0.99 [0.98, 1.00] (30 songs) | 0.99 [0.98, 1.00] | pooled 0.99, within song 0.99 |
| BMS | all modes | 0.92 [0.85, 0.97] (49) | 0.90 [0.82, 0.95] | 0.94, 0.95 |
| BMS | bms-7k | 0.91 [0.84, 0.97] (48) | 0.88 [0.81, 0.95] | 0.94, 0.94 |
| Clone Hero | drums | 1.00 [1.00, 1.00] (40) | 0.97 [0.96, 0.98] | 0.94, 0.97 |
| Clone Hero | guitar | 0.98 [0.97, 1.00] (40) | 0.99 [0.97, 0.99] | 0.91, 0.99 |
| Clone Hero | bass | 0.95 [0.90, 0.99] (39) | 0.98 [0.96, 1.00] | 0.97, 0.99 |
| Clone Hero | keys | 0.92 [0.83, 0.98] (18) | 0.96 [0.93, 0.99] (15) | 0.89, 0.97 |
| osu!mania | 4K, order by name | 0.97 [0.96, 0.98] (258 sets) | 0.96 [0.95, 0.97] (256) | pooled 0.92 (1,720 maps) |

- **Yes, within a song.** On osu!, 99 % of sets rank at 0.8 or more. BMS is the loosest: a
  `#PLAYLEVEL` is the chart's author's own number (the survey, 1.6).
- **The two forms agree.** Collapsing to one lane changes the order of a song's charts little. On
  osu! 4K the one-lane rating runs 0.32 stars below the lane rating (median; p10 −1.19, p90
  +0.40): chords merge, but jacks appear.
- **The rating ranks no better than onset rate** on these sets:

  | source | onset_rate's rank corr (within song) | sr minus onset_rate |
  |---|---|---|
  | StepMania | 0.99 [0.98, 1.00] | −0.006 [−0.015, +0.001] |
  | BMS | 0.93 [0.85, 0.98] | −0.008 [−0.019, −0.001] |
  | Clone Hero drums | 0.97 [0.96, 0.98] | +0.027 [+0.019, +0.036] |
  | Clone Hero guitar | 0.99 [0.97, 0.99] | −0.002 [−0.015, +0.011] |
  | Clone Hero bass | 0.98 [0.96, 1.00] | −0.029 [−0.064, +0.000] |

  Across songs (pooled charts, bootstrap over songs), against the StepMania meter (155 charts):
  `sr` 0.97 [0.96, 0.98], `sr_1lane` 0.97, onset rate 0.97, difference −0.00 [−0.01, +0.01].
  Against the BMS level (bms-7k, 193 charts): `sr` 0.86 [0.76, 0.93], `sr_1lane` 0.83, onset
  rate 0.84, difference +0.02 [−0.01, +0.05].

  So `sr_rank_corr` validates the rating as an order, but these sets cannot tell it from note
  density. Sets with charts of equal density and different patterns would show what it adds
  (Etterna-style packs, or the osu! sets by key count).

## Where our tiers fall

Our v3_layered charts of the 22 StepMania train songs (`shared/cache/track_h/work_sm`, read
2026-12-11 about 16:30), per tier: the median over songs (p10 to p90), each source's band, and
the share of songs inside it (`scripts/track_h/difficulty_report.py`).

**`sr_1lane`**, our whole-song tiers

| tier | ours: median (p10–p90) | sm band | inside | bms band | inside | osu band | inside |
|---|---|---|---|---|---|---|---|
| easy | 0.98 (0.91–1.10) | 0.60–1.19 | 95% | 0.72–1.83 | 100% | 1.19–2.02 | 5% |
| normal | 1.42 (1.26–1.56) | 1.17–2.37 | 91% | 1.31–2.87 | 68% | 1.89–2.84 | 0% |
| hard | 2.28 (1.58–2.67) | 1.76–3.24 | 77% | 2.33–4.07 | 45% | 2.44–4.21 | 27% |
| expert | 3.88 (2.55–4.84) | 2.22–4.21 | 50% | 2.33–4.69 | 77% | 3.04–5.71 | 73% |

**`onset_rate`**, our whole-song tiers

| tier | ours: median (p10–p90) | sm band | inside | bms band | inside | osu band | inside |
|---|---|---|---|---|---|---|---|
| easy | 0.98 (0.91–1.00) | 0.50–2.00 | 100% | 0.70–2.38 | 100% | 1.88–3.67 | 0% |
| normal | 1.83 (1.35–2.04) | 1.77–3.74 | 55% | 1.86–4.09 | 41% | 3.31–5.24 | 0% |
| hard | 3.38 (1.82–4.24) | 2.73–5.69 | 64% | 3.76–6.45 | 23% | 4.49–7.70 | 9% |
| expert | 6.35 (3.13–8.68) | 3.55–7.32 | 64% | 3.84–8.69 | 68% | 5.69–10.87 | 55% |

**`sr` with lanes**, our per-part maps against Clone Hero's parts

| map | songs | ours: median (p10–p90) | CH band | inside | onset_rate ours | CH band |
|---|---|---|---|---|---|---|
| drums.easy | 22 | 0.82 (0.73–0.94) | 0.91–1.58 | 27% | 0.97 (0.64–0.99) | 1.49–2.54 |
| drums.normal | 22 | 1.29 (1.10–1.64) | 1.27–1.97 | 55% | 1.47 (0.92–1.75) | 1.70–3.09 |
| drums.hard | 22 | 1.89 (1.30–2.53) | 1.76–2.47 | 41% | 2.26 (1.23–2.88) | 3.08–4.33 |
| drums.expert | 22 | 3.23 (2.07–4.04) | 2.02–3.29 | 45% | 4.01 (2.12–6.36) | 3.78–5.21 |
| bass.easy | 20 | 0.64 (0.47–0.93) | 0.60–1.09 | 70% | 0.46 (0.18–0.98) | 0.60–1.59 |
| bass.normal | 20 | 0.81 (0.51–1.43) | 0.73–1.69 | 60% | 0.56 (0.19–1.43) | 1.04–2.78 |
| bass.hard | 20 | 1.02 (0.69–2.01) | 0.98–1.81 | 50% | 0.84 (0.30–2.14) | 1.52–3.62 |
| bass.expert | 20 | 1.60 (1.14–2.41) | 1.04–1.99 | 65% | 1.55 (0.63–3.19) | 1.68–4.22 |
| guitar.easy | 4 | 0.90 (0.52–0.96) | 0.63–1.08 | 75% | 0.89 (0.37–0.96) | 0.59–1.67 |
| guitar.normal | 4 | 1.50 (0.84–1.71) | 0.98–2.11 | 75% | 1.31 (0.51–1.92) | 1.19–2.72 |
| guitar.hard | 4 | 1.90 (1.02–2.59) | 1.30–2.53 | 50% | 1.76 (0.65–3.59) | 1.53–3.81 |
| guitar.expert | 4 | 2.72 (1.43–3.83) | 1.58–3.01 | 25% | 2.78 (1.10–6.78) | 1.87–4.75 |

Our per-part maps have 3 to 5 lanes (`pitch_rank`, `drum_kit`), and Clone Hero's have 5 (6 on 8
guitar charts), so `sr` with lanes compares like with like only for drums.

**The ladder keys and `sr_gap`** (mean over songs, 95 % bootstrap; human charts paired by name)

| key | ours | human band (StepMania) |
|---|---|---|
| tier_order_ok | 1.00 [1.00, 1.00] (22 songs) | |
| tier_spread | 1.78 [1.63, 1.92]; inside the band on 82 % | 1.10–2.02 |
| ladder_ratio_easy | 1.15 [0.96, 1.34] (20) | |
| ladder_ratio_normal | 0.68 [0.57, 0.79] (18) | |
| ladder_ratio_hard | 0.79 [0.65, 0.93] (20) | |
| ladder_ratio_expert | 1.15 [0.88, 1.51] (18) | |
| ladder_log_err | 0.39 [0.30, 0.49] (22) | |
| sr_gap, easy | +0.14 [+0.02, +0.23] (20) | |
| sr_gap, normal | −0.32 [−0.53, −0.12] (18) | |
| sr_gap, hard | −0.24 [−0.56, +0.06] (20) | |
| sr_gap, expert | +0.38 [−0.10, +0.86] (18) | |

**The groove radar**, medians over songs: ours | the human StepMania charts of the tier

| tier | stream | voltage | air | freeze | chaos |
|---|---|---|---|---|---|
| easy | 0.14 \| 0.14 | 0.22 \| 0.20 | 0.00 \| 0.03 | 0.02 \| 0.07 | 0.00 \| 0.00 |
| normal | 0.27 \| 0.38 | 0.36 \| 0.44 | 0.00 \| 0.11 | 0.03 \| 0.27 | 0.00 \| 0.01 |
| hard | 0.50 \| 0.58 | 0.59 \| 0.67 | 0.00 \| 0.11 | 0.09 \| 0.34 | 0.21 \| 0.28 |
| expert | 0.93 \| 0.80 | 1.19 \| 0.99 | 0.00 \| 0.17 | 0.07 \| 0.32 | 1.34 \| 0.63 |

**Reading.**
- **The ladder's ends match the human's, its middle sags.** Easy sits at the human's wish (about
  1 onset/s: DECISIONS, "the human's game design") and inside the StepMania and BMS bands. Expert
  matches the human StepMania expert's onsets. Normal and hard carry about 0.7 and 0.8 of the
  human chart's onsets, and their ratings sit 0.3 and 0.2 stars below. A ladder search could aim
  normal and hard at the human ladder's middle (`ladder_ratio_*` → 1).
- **Our expert is busier off the beat than human expert charts:** chaos 1.34 against 0.63.
  StepMania counts 16ths as chaos, so ours has about twice as many rows off the 8th grid.
- **No jumps, few holds.** Air is 0: our whole-song tiers never put two notes at one start.
  Freeze (holds per second) is a third of the human charts' or less from normal up.
- **Against osu! our charts are light at every tier but expert.** The osu! bands come from whole
  maps, and their tiers are named differently, so for us they are the outer reference, not a
  target.
- **Drums against Clone Hero:** easy and hard are light (onsets 0.97 and 2.26 per second
  against bands of 1.49 to 2.54 and 3.08 to 4.33), while expert reaches the top of the band.

## Proposed changes to core (for the track H agent)

1. **A corruption for chaos.** `difficulty.offgrid(notes, share)` moves a share of the notes a third
   of a beat later, in beat and in samples. It belongs in `m2m.scorecard.corrupt`; none of the
   existing corruptions keeps exact beats while moving notes.
2. **The registry overwrites silently.** `core.metric` checks key names for duplicates, not metric
   (function) names: two families with a function `ladder` would replace each other in `REGISTRY`.
   I named mine `tier_ladder`; core should raise on a duplicate metric name too.
3. **`corruption=` is one string.** I pass a comma-separated list (`"double,drop"`); a tuple would
   say it better.
4. **Ladder band keys need a human distribution.** `tier_spread` is a band key of a ladder metric,
   so the runner cannot get its band by running the metric on human charts. Two ways: run ladder
   metrics on each human ladder too (tiers = a song's human charts of one mode by name; the module's
   `tier_rates` and `ladder_steps` do this), or score against the stored bands
   (`difficulty.band_for(source, None, "tier_spread")`). The bands file holds both for every source.
5. **`sr_rank_corr` does not depend on our charts.** It validates the estimate on the human charts;
   the runner can compute it once per set rather than once per variant.
6. **Chord order.** `core.from_human` sorts a chord by lane. If exact agreement with osu!'s own
   rating on human maps ever matters (it moves 2 of 1,820 maps by more than 0.01 stars), the osu!
   reader would have to keep the file's order and `from_human` sort by start alone, stably.
7. **Registration on import.** `m2m.scorecard/__init__.py` must import `difficulty` for its metrics
   to register (I did not edit it).

## Open questions

1. **What the rating adds over density** is unproven on these sets (see above). Should the
   difficulty headline stay `sr_rank_corr`, or become the ladder keys (`tier_order_ok`, then
   `ladder_log_err`), which measure what the human asked for (easy about 1 onset/s, a wider
   spread)?
2. **osu! tiers by name** leave out 42 % of the 4K maps, whose names are custom. Ranking a set's
   4K maps by their own rating would tier them all, but that would make the rating validate
   itself. I kept names.
3. **Excerpts against whole maps.** The tier_h bands come from 60 s excerpts and the osu! bands
   from whole maps. A dense burst raises `sr` more often in a whole map. When tier_h_osu exists
   (60 s excerpts of the osu! subset), its bands should replace the whole-map ones.
4. **Bands use train songs only** (tier_h). The osu! bands use all 621 sets, as the brief asked.
   Once our pipeline scores the osu! subset, its held-out songs should leave the osu! bands too.
