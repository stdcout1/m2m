# Track H scorecard survey: how rhythm games and the chart-generation literature judge charts

Sub-task of track H, 2026-12-11. The outside survey behind the scorecard plan
(`docs/tracks/H/scorecard.md`). A second sub-agent inventories what this repo already measures, so
this survey names repo code only where it helps place an outside idea.

## How this was read

- **Primary sources were opened** for every quote marked with a URL: source code on GitHub
  (`raw.githubusercontent.com`, GitHub's REST API for directory listings and licences), arXiv full
  text (`arxiv.org/html`, `ar5iv`) and project READMEs. Quotes are verbatim; `[...]` marks a cut.
- **osu!:** only GitHub was read: `ppy/osu` (code) and `ppy/osu-wiki` (the ranking criteria and
  news posts, as Markdown source). Nothing was fetched from osu.ppy.sh. No osu! API, no maps, no
  `osu-collect`.
- **Earlier research is reused, not repeated.** `docs/tracks/SPLIT/research_notes/` already covers
  the generators and the Rock Band authoring rules in depth (`chart_generation_research.md`,
  `games_and_charting_conventions.md`). Facts taken from those notes say "(via SPLIT notes)": they
  were not re-opened here.
- **Markers:** *Inference:* marks my own reading. "(not opened)" and "(snippet only)" mark
  claims that rest on a search result or a listing alone. Nothing here is legal advice.
- Commit hashes and versions are those served on 2026-12-11.

## Summary

1. **Difficulty.** Four open estimators exist for keyboard charts:
   - osu!mania's star rating: MIT, about 360 lines of mania-specific C# (plus about 200 of shared
     base classes), input is columns plus start and end times only;
   - Etterna's MinaCalc (MSD): MIT, large, retuned often;
   - Quaver's: MPL-2.0;
   - StepMania's groove radar: MIT, five one-line formulas over beats and times.

   osu!mania's is the cheapest to port, and its own game's charts (osu!mania 4K) are one of our
   human sets. A newer community algorithm, sunnyxxy's "Star Rating Rebirth", has no licence
   file. BMS, StepMania and Clone Hero levels are human labels: chart authors' numbers, plus BMS
   tables curated by community vote.
2. **Papers measure closeness, not quality.** They report onset P/R/F1 against one human chart, at
   one tolerance each, from 10 ms (Mapperatorinator's script) to ±100 ms after a per-song offset
   search (STRUM). Two findings matter most here:
   - one 2026 paper scores human charts against each other: adjacent difficulties of one song
     reach an onset F1 of only about 0.75 to 0.80 at 25 ms. That is a ceiling for any closeness
     score.
   - ChartGenEval (2026) shows that chart-only statistics miss whole-chart shifts, perplexity
     rewards common-pattern rewriting, and self-similarity rewards looping. It concludes "no
     single number should become the reward".
3. **No study was found that correlates an automatic chart metric with human judgement of chart
   quality.** The only human evidence is:
   - a demo survey (DDC: n = 22);
   - a production deployment (GenéLive!, via SPLIT notes);
   - an informal community comparison for a *difficulty* estimator from player scores (BiRating,
     Beat Saber).
4. **Playability has published numbers.** osu!mania's ranking criteria give floors (rules and
   guidelines):
   - long notes held at least 24 ms (rule) or 28 ms (guideline);
   - at least 35 ms between objects (guideline);
   - at least 24 ms from a long-note end to the next object in that column;
   - at most 6 simultaneous notes up to Insane;
   - no empty column.

   They also give per-difficulty snap limits, referenced to 180 BPM. Other sources add:
   - Etterna treats rows within 35 ms as a possible "flam" (hit as a chord);
   - Clone Hero's chart scanner flags notes 15 ms or less apart, sustains under 100 ms, and gaps
     under 40 ms after a sustain;
   - Rock Band's authoring docs give note-value gaps per difficulty (via SPLIT notes).

   No published threshold for hand balance was found.
5. **Musicality is judged by rules, not measures.** Community rules say every note should
   correlate to a sound, the followed layer must be discernible, the same sound should get the
   same pattern, and difficulty should follow the song's intensity. Few measures exist; one is
   ChartGenEval's exploratory density–energy rank correlation and onset support. Several of these
   already exist in this repo (`m2m.chartmetrics`).
6. **Combining.** Every game folds difficulty over time into one number, with documented failure
   modes:
   - Etterna: "files with multiple skillsets tend to get significantly underrated";
   - osu!mania's mapping guide: star rating "becomes really high just because of one really dense
     part";
   - SRR's author fitted weights by loss minimisation, gave up and "set the values by hand".

   No chart-generation paper combines quality metrics into one number with a validated weighting.
   ChartGenEval argues against doing so, and keeps one-sided limits apart "because a severe local
   overload should not be canceled by another high score".

---

## 1. Difficulty estimators used by games

### 1.1 osu!mania star rating (strain), `ppy/osu`

**Source and licence.**
- Files read in `osu.Game.Rulesets.Mania/Difficulty/`:
  - `ManiaDifficultyCalculator.cs`;
  - `Skills/Strain.cs`;
  - `Preprocessing/ManiaDifficultyHitObject.cs`;
  - `Evaluators/IndividualStrainEvaluator.cs` and `Evaluators/OverallStrainEvaluator.cs`.
- Shared base classes: `osu.Game/Rulesets/Difficulty/Skills/StrainSkill.cs` and
  `StrainDecaySkill.cs`.
- https://github.com/ppy/osu/tree/master/osu.Game.Rulesets.Mania/Difficulty
- Every file is headed with ppy Pty Ltd's copyright line and "Licensed under the MIT
  Licence." (any file in the folder above). The repository's `LICENCE` (https://github.com/ppy/osu/blob/master/LICENCE) is MIT:
  "Copyright (c) 2025 ppy Pty Ltd", and "The above copyright notice and this permission notice
  shall be included in all copies or substantial portions of the Software."
- Caveat: the game's *assets* (osu-resources) are licensed separately. Only the code matters here.

**Status.**
- `ManiaDifficultyCalculator.Version => 20241007`.
- The last change to the algorithm's structure was "Implement difficulty evaluators in the osu!
  mania ruleset (#33411)", 2025-06-27. The 2025-10-29 news post lists it under osu!mania as "A
  refactor [...] to bring osu!mania difficulty calculation structure up to modern standards"
  (https://github.com/ppy/osu-wiki/blob/master/news/2025/2025-10-29-performance-points-star-rating-updates.md).
- The 2026 Q2 release PR (#37850) says "osu, taiko and catch have deployable changes this time
  around" (https://github.com/ppy/osu/pull/37850).
- *Inference:* the live mania star rating is the strain model below, unchanged in substance
  since 2024.

**The algorithm (read from the code).**
1. **Objects.**
   - Hit objects are sorted by rounded start time. Every object after the first becomes a
     difficulty object; each column keeps its own list.
   - Times are divided by the clock rate (rate mods).
   - `ColumnStrainTime` is the time since the previous note in the same column. `DeltaTime` is
     the time since the previous note in any column.
2. **Strain per note** (`Strain.cs`). There are two strains, each decayed exponentially by elapsed
   time: `value * Pow(decayBase, deltaTime / 1000)`.
   - **Individual strain**, one per column, has `individual_decay_base = 0.125`: it falls to
     12.5% in one second of that column's own gap. Each note adds 2.0 (`IndividualStrainEvaluator`),
     ×1.25 "if this note starts and ends before the end of another hold note".
   - **Overall strain**, one for the chart, has `overall_decay_base = 0.30`. Each note adds
     `(1 + holdAddition) × holdFactor`, where `holdFactor = 1.25` while something else is held.
     `holdAddition` is a logistic in how far this note's release is from the nearest other
     release (`release_threshold = 30` ms); it applies only when the note's body is overlapped.
     The comment reads: "Releasing multiple notes is just as easy as releasing 1."
   - **Chords:** "Take the hardest individualStrain for notes that happen at the same time (in a
     chord)" (`DeltaTime <= 1` ms).
   - The note's strain is `highestIndividualStrain + overallStrain`.
3. **Sections** (`StrainSkill.cs`):
   - `SectionLength => 400` ms. The peak strain in each section is kept, and a section's initial
     level is the decayed strain carried in from before.
   - "Sections with 0 strain are excluded".
4. **Aggregation:** "Difficulty is the weighted sum of the highest strains from every section.
   We're sorting from highest to lowest strain." The weight starts at 1 and is multiplied by
   `DecayWeight => 0.9` for each next peak.
5. **Scale:** `StarRating = DifficultyValue() * 0.018` (`difficulty_multiplier`).

**What it needs:** each note's column, start time and end time (holds), and the key count.
- No audio, no beats, no hit sounds. The hit window (OD) does not enter the star rating.
- *Inference:* our tier charts give all of these exactly. The lane-to-column mapping is the only
  choice, and our 4-lane keyboard tiers map one to one.

**Star-rating bands (from the osu-wiki source).**
- https://github.com/ppy/osu-wiki/blob/master/wiki/Beatmap/Difficulty/en.md: "In some instances,
  such as AIMod, difficulty is classified into six level ranges based on star rating as follows":
  Easy 0.0★–1.99★, Normal 2.0★–2.69★, Hard 2.7★–3.99★, Insane 4.0★–5.29★, Expert 5.3★–6.49★,
  Expert+ 6.5★ and above.
- It adds: "some may deviate significantly [...] This is why the ranking criteria offers more
  decisive ground rules to determine a beatmap's actual difficulty level".
- *Inference:* that list is drawn with the osu! (standard) mode's icons, so these bands are a
  loose guide for mania, not a mania rule.

**Known weaknesses, as the community states them.**
- osu!mania mapping guide (https://github.com/ppy/osu-wiki/blob/master/wiki/Guides/osu%21mania_mapping_guide/en.md):
  "it is very important to look at the pattern spread, not at the star rating! It can happen that
  the star rating becomes really high just because of one really dense part in your map."
- SRR paper (§1.2): "It is well-known that the earlier versions of osu!mania star rating rely
  heavily on the peak density, whereas Malody relies on the average density."

**Precedent for using it in a generator.** GenerationMania (BMS, 2018) took this calculator as
its "challenge model":
- "Adapted from the Osu! framework. Their reference implementation is available at
  https://github.com/ppy/osu/tree/master/osu.Game.Rulesets.Mania/Difficulty";
- "We first calculate a strain value for each playable event, then max pool it over 400ms
  intervals" (https://ar5iv.labs.arxiv.org/html/1806.11170).

**Existing ports.**
- `rosu-pp` (Rust, MIT, https://github.com/MaxOhn/rosu-pp): "A large part of `rosu-pp` is a port
  of osu!lazer's difficulty and performance calculation", pinned to "osu!lazer: `28c846b4...`
  (2025-10-13)".
- `rosu-pp-py` (MIT, https://github.com/MaxOhn/rosu-pp-py) gives it Python bindings that read a
  `.osu` file.
- Mapperatorinator's evaluation script calls it (§2).
- *Inference:* a port of our own (about 150 lines of Python) avoids a Rust wheel and any `.osu`
  round trip. rosu-pp-py would serve as a cross-check on our own exports.

### 1.2 Star Rating Rebirth (sunnyxxy, community; not adopted by osu!)

**Source and status.**
- https://github.com/sunnyxxy/Star-Rating-Rebirth: `algorithm.py` and the paper
  `Star_Rating_Rebirth.pdf`, "Star Rating Rebirth: A VSRG Difficulty-Rating Framework (Feb 2025
  Update)", last pushed 2025-04-15.
- **The repository has no licence file**; GitHub's licence API returns none.
- Ports exist:
  - C#: https://github.com/zzzzv/StarRatingRebirth, MIT;
  - Go: https://github.com/Siflorite/Star-Rating-Reborn-Go, "directly translated from the
    2025-04-15 Python version through DeepSeek";
  - Rust: Osef-me/SSRRR, which points to "Metron" (not opened).
- *Inference:* MIT on a port cannot license the original author's expression. Copying the
  Python, or a port of it, needs the author's permission. Re-implementing from the paper's
  mathematics is a separate question, and I am not answering it.

**Scope.** "we propose a generalised algorithm for 1-10K including long notes, using osu!mania
mechanism as a proxy (which could be easily generalised to other games)".

**Features.** Five per-time curves:
- J̄(s): same-column pressure;
- X̄(s): cross-column pressure;
- P̄(s): pressing intensity;
- Ā(s): unevenness;
- R̄(s): release factor.

Each is computed at every millisecond s and smoothed over ±500 ms.

**Aggregation.**
- Strain S(s), "twist" T(s) and difficulty D(s) = w1·S^½·T^p1 + w2·S.
- The 93rd and 83rd density-weighted percentiles of D, plus a power mean (λn = 5) weighted by
  local note count.
- SR = Q(0.97 · [0.25(0.88·D93) + 0.20(0.94·D83) + 0.55·µ] ...), with a note-count factor.

**Parameters set by hand.** "Originally we attempted to use a ground-truth model of ranked
beatmaps [...] to learn the parameters by minimising a loss function. However, I was always a bit
unhappy with the scaling and some other nuances. Thus, we finally decided to abandon the
systematic approach and set the values by hand."

**Inputs.**
- Notes as (column k, head h, tail t) in integer ms, tail −1 for a tap; the key count K.
- The "300-window" from OD: "if od = 8, then we use q = 0.081".

**On gaming a difficulty metric.** "selecting a ton of mini-features is highly prone to a
(non-zero-effort) attack where an attacker studies the algorithm and maps in a way that
intentionally inflates or deflates the rating."
- *Inference:* our selector search is exactly such an optimiser, so any difficulty score we tune
  against needs a guard.

### 1.3 Etterna MSD (MinaCalc)

**Source and licence.**
- `src/Etterna/MinaCalc/` in https://github.com/etternagame/etterna: `MinaCalc.cpp` (33 KB),
  `MinaCalc.h`, `Ulbu*.h` (4K, 5K, 6K, 7K), and about 30 pattern-mod headers.
- Repository `LICENSE`: MIT, copyright 2016-2023 Etterna
  (https://github.com/etternagame/etterna/blob/master/LICENSE).
- Last commits on the calc are dated 2026-07-21 ("reapply the egregious cj nerf pmods"), so it is
  still being retuned.

**Input.**
- `struct NoteInfo { unsigned int notes; float rowTime; }`: one bitmask of pressed columns per
  row, plus the row's time.
- The key count, the music rate, and a score goal: "Given score value percentage - 1.0 is 100%".
- *Inference from the struct:* no hold lengths reach the calculator through this interface.

**Outline (read from `MinaCalc.cpp` and `.h`).**
- **Intervals:** "Each interval is one half second." Base difficulties are computed per interval
  *per hand*, then multiplied by pattern mods. The mod files' names:
  - hand-dependent: `Minijack`, `OHJ`, `Roll`, `RunningMan`, `WideRangeAnchor`,
    `WideRangeJumptrill`, `Balance`;
  - hand-agnostic: `HandBalance`, `FlamJam`, `CJ`, `JS`, `HS`, `Stream`.
- **A stamina model**, `StamAdjust`.
- **Skillsets:** Overall, Stream, Jumpstream, Handstream, Stamina, JackSpeed, Chordjack,
  Technical (`enum Skillset`).
- **Chisel:** a search for the lowest player skill `x` at which the points kept reach
  `score_goal`. An interval of difficulty `d` with `pts` points loses
  `pts - pts * (x/d)^1.7` when `x < d`. The exponent is 1.8 for Chordjack and 2.0 for Technical
  (`CalcInternal`).
- **Overall:** "set overall using sigmoidal aggregation, but only let it buff files, don't set
  anything below the highest skillset". The call is
  `aggregate_skill(values, 0.25, 1.11, 0.0, 10.24)`, floored at the maximum skillset.

**Its stated weakness.** "The main drawback of this approach is files with multiple skillsets
tend to get significantly underrated" (`MinaCalc.h`, `CalcMain`).

**Use in a generator.** Mug Diffusion (MIT, https://github.com/Keytoyze/Mug-Diffusion)
conditions on "both osu! star rating system and Etterna MSD system", including patterns
"chordjack, stamina, stream, jumpstream, handstream and technical".

### 1.4 Quaver

**Source and licence.**
- `Quaver.API/Maps/Processors/Difficulty/Rulesets/Keys/DifficultyProcessorKeys.cs` in
  https://github.com/Quaver/Quaver.API.
- Repository licence MPL-2.0; the file header reads "This Source Code Form is subject to the terms
  of the Mozilla Public License, v. 2.0."

**Outline.**
- Chords are merged and finger and hand states assigned. Finger actions are classified as
  trill/roll, simple jack, tech jack and bracket.
- Pattern detectors:
  - roll manipulation: "notes in sequence "A -> B -> A" with one action at least twice as long
    as the other";
  - jack manipulation, with the comment "83.3ms = 180bpm 1/4 vibro";
  - an LN-layering multiplier.
- Strain is averaged, then adjusted for "continuity" against the "Average of the hardest 40% of
  the map" in 1 s bins, then "Nerf short maps below 60 seconds of true drain time".
- Odd key counts average the two hand assignments.

**Inputs:** lanes, start and end times, the key count.

### 1.5 StepMania groove radar

**Source and licence.**
- `NoteDataUtil::CalculateRadarValues` in `src/NoteDataUtil.cpp`, branch `5_1-new`
  (https://github.com/stepmania/stepmania/blob/5_1-new/src/NoteDataUtil.cpp).
- README: "All of our source code is under the MIT license." `Docs/Licenses.txt` holds an
  MIT-style text for the sm-ssc additions. Only builds with MAD or FFmpeg fall under the GPL.

**Definitions (verbatim code; `fSongSeconds` is the song length).**
- **Stream:** `(total_taps / fSongSeconds) / 7.0f`.
- **Voltage:** `((max_notes_in_voltage_window / voltage_window_beats) * avg_bps) / 10.0f`, with
  `voltage_window_beats = 8.0f` and `avg_bps = in.GetLastBeat() / fSongSeconds`. The comment
  says: "Don't use the timing data, just pretend the beats are evenly spaced."
- **Air:** `out[RadarCategory_Jumps] / fSongSeconds`.
- **Freeze:** `out[RadarCategory_Holds] / fSongSeconds`.
- **Chaos:** `num_chaos_rows / fSongSeconds * .5f`. A row counts when
  `GetNoteType(curr_row) >= NOTE_TYPE_12TH`, that is, when it is off the 4th and 8th grid.

**Inputs:** note rows with beat positions (for voltage and chaos), jumps (rows of 2 or more),
holds, and the song length.
- *Inference:* our exact rational beats give chaos exactly. The radar describes a chart's
  character, not its difficulty, and is pad-oriented; "jumps" is a keyboard chord count all the
  same.

**SM meters are human labels.** GOCT notes that of DDC's two sets, Fraxtil "provides algorithmic
chart difficulty assessments as a floating-point number, the latter [ITG] provides human-labeled
integers" (https://arxiv.org/html/2311.13687v1).

### 1.6 BMS: `#PLAYLEVEL` and difficulty tables

**Who sets the level.** Source: the beatoraja English guide,
https://github.com/wcko87/beatoraja-english-guide/wiki/Difficulty-Tables, read as the GitHub
wiki's Markdown source. It says:
- "The level indicated on the chart itself is set by the chart creator, and this level may not be
  accurate."
- "The levels in the difficulty tables are decided by the creator of the table, and often has gone
  through some discussion within the community."
- "Difficulty tables are curated lists of "recommended" charts to play. These tables do not contain
  the charts or songs themselves. They are simply lists of charts (containing chart hashes [...])."
- "beatoraja tables use the same table format as glassist/BeMusicSeeker. Tables are hosted on
  webpages, and these pages have embedded .json data files containing the table data."

**The scales.**
- "the standard scale goes from ☆1 to ☆12, then ★1 to ★25, and ★★1 to ★★7".
- Satellite (sl0–sl12) and Stella (st0–st11) map onto them in the guide's comparison table.
- Satellite and Stella: "New songs are added every two weeks by a system of community voting."

**No algorithm sets BMS levels.**
- Community analysers exist, for example https://github.com/KEIZ2924/bms-analyzer, "sl/st &
  sunnyxxy & pattern analyzer for bms" (not opened; no licence listed).
- GenerationMania dropped BMS's own labels: "We discarded human-made difficulty labels due to its
  ambiguity."
- `#DIFFICULTY` 1–5 names the slot (BEGINNER..INSANE; via SPLIT notes, hitkey's memo).
- *Inference:* for our BMS sets (OutFox Serenity, Bemuse), `#PLAYLEVEL` is the author's number.
  Table levels exist only for charts that a table lists by hash; I did not check whether any of
  ours are listed.

### 1.7 Clone Hero / Rock Band

**The labels.**
- Per-part `diff_*` numbers in `song.ini` are set by charters. Scan-chart's README says each is
  "Usually an integer between 0 and 6 (inclusive)" (https://github.com/Geomitron/scan-chart).
- Rock Band uses tiers, and "The band difficulty rating should usually be an average" of the
  parts (via SPLIT notes, RBN docs).

**No algorithmic estimator** for Clone Hero parts was found.

**scan-chart.** Chorus Encore's scanner (MIT per `package.json`; the repository has no LICENSE
file) reports per track and difficulty:
- `maxNps`: "The one-second region in each track where the notes-per-second is highest";
- `noteCounts`;
- the issue list in §3.

### 1.8 Estimators from player data (not usable here)

BiRating (Beat Saber; https://arxiv.org/abs/2502.19742) estimates map difficulty "using scores
only as input".
- It reports an "informal qualitative evaluation involving experienced Beat Saber community
  members", with "significant alignment with player perceived perceptions of difficulty".
- It also reports "problematic estimations for certain families of maps where the assumptions on
  the meaning of scores were inadequate".
- BMS internet-ranking clear rates are of the same kind.
- *Inference:* we have no player scores, so this family is out of reach.

### 1.9 What could be ported, and what each needs

The licence quotes:
- MIT keeps "the above copyright notice and this permission notice" with "all copies or
  substantial portions".
- MPL-2.0 is file-level: "All distribution of Covered Software in Source Code Form [...] must be
  under the terms of this License" (§3.1, https://www.mozilla.org/MPL/2.0/); a "Larger Work" may
  use other terms (§3.3).
- GPL-3.0 (https://www.gnu.org/licenses/gpl-3.0.txt) says "You may make, run and propagate
  covered works that you do not convey, without conditions", and defines conveying as "any kind
  of propagation that enables other parties to make or receive copies".
- The game and charts are private (`docs/DECISIONS.md`, via `tracks/_COMMON.md` rule 11).

| Estimator | Code licence | Port into our code? (*inference*, not legal advice) | Input it needs | Effort (*estimate*) |
|---|---|---|---|---|
| osu!mania SR (`ppy/osu`) | MIT | Yes; keep ppy's notice in the ported file | column, start, end per note; key count | small (~150 lines Python) |
| rosu-pp / rosu-pp-py | MIT | Yes, as a cross-check dependency; it reads `.osu` | a `.osu` text of our chart | none (pip wheel) |
| Etterna MinaCalc | MIT | Yes legally; large and still retuned (July 2026), so wrap a pinned build rather than port | row bitmask + row time; key count; rate; score goal | large |
| Quaver | MPL-2.0 | Yes; if we port a file, that file stays MPL and its source goes with any distribution; private use triggers nothing | lanes, start, end | medium |
| StepMania groove radar | MIT | Yes (five formulas; arguably not even "substantial") | beats, times, holds, song length | trivial |
| Star Rating Rebirth | **none** | Not the code. Re-implementing the paper's maths: ask the human | column, head, tail in ms; K; OD | medium |
| ChartGenEval (§2) | MIT | Yes | chart + authored grid or audio | medium |
| DeepSaber (§2) | GPL-3.0 | Usable privately (no conveying); nothing in it is an estimator we need | — | — |

---

## 2. How chart-generation papers evaluate

Each row: what is scored, at what tolerance, against what, and whether people were asked.
"Agreement" is whether the paper measured how its metrics agree with human judgement.

| System (year) | Metrics | Tolerance | Reference | Human study | Agreement measured |
|---|---|---|---|---|---|
| DDC (ICML 2017) | placement F-score (per chart, micro), PR-AUC; selection perplexity, per-token accuracy | ±20 ms on 10 ms frames | one human chart (Fraxtil, ITG) | demo survey: "The 22 respondents reported an average satisfaction of 3.87" (1–5) | no |
| GenerationMania (BMS, 2018) | P/R/F1 of "playable" sample selection | n/a (events are keysounds) | the BMS chart's own playable/BGM split | none found | no |
| TaikoNation (FDG 2021) | DCRand, DCHuman, OCHuman, Over. P-Space, HI P-Space | 23 ms steps; OCHuman ±1 step (±23 ms) | 10 human charts | none: "we still need to confirm this with a human subject study" | no |
| GenéLive! (AAAI 2023; via SPLIT notes) | F1 micro/per chart; Wilcoxon | ±50 ms | proprietary human charts | production deployment: hours per chart, notes kept, added and removed | partial (editing effort) |
| GOCT / beat-aligned Transformer (ISMIR LBD 2023) | micro-F1 "calculated from temporal locations of chart events" | 30 ms in the ablation (via SPLIT notes) | human charts (osu!mania 4K, Fraxtil, ITG) | none | no |
| AutoOsu (ISMIR LBD 2023; via SPLIT notes) | perplexity; qualitative | — | osu!mania 4K | qualitative only | no |
| DDCL (2025), ITGPT (2026) | F1, Max-F1, PR-AUC; selection accuracy, top-k, hold accuracy | beat grid of 48 per beat, no ms window | Fraxtil (expanded) | none found | no |
| Transfer learning (arXiv 2610.14955, 2026) | onset P/R/F1; event F1 (type must match); type accuracy; NLL; hold start/end F1 | 25 ms, one-to-one in time order | one human chart; **human-vs-human pairs as a ceiling** | none | no |
| STRUM (arXiv 2605.12135, 2026) | onset P/R/F1 per instrument; lane accuracy separately | ±100 ms after a per-song ±200 ms offset search | community Clone Hero charts | none | no |
| ChartGenEval (arXiv 2607.12857, 2026) | 7 core axes + exploratory monitors; corruption tests | 6 ms clean rate; 6/12/18 ms diagnostics | official chart's authored grid (never its notes); same-course human distribution | none | corruption tests instead |
| Mapperatorinator `calc_fid.py` (MIT) | FID on CM3P embeddings; rhythm P/R; BPM MSE; star rating via rosu; self-similarity-matrix RMSE | 10 ms "leniency" | the real beatmap of each song | none | no |
| BeatLearning, osuT5, osu-diffusion, DeepSaber, Beat Sage, InfernoSaber | none published (via SPLIT notes; READMEs checked here) | — | — | — | — |
| Mug Diffusion (MIT) | none published; conditions on osu! SR and Etterna MSD | — | — | — | — |
| kwoolford Beat Saber automapper | "playability + style-closeness composite", written to a leaderboard | not stated | per-mapper style cohorts | none | no |
| BiRating (Beat Saber difficulty, 2025) | difficulty from scores | n/a | player scores | informal comparison with community members | informal |

### Notes, with quotes

**DDC** (https://ar5iv.labs.arxiv.org/html/1703.06891).
- Figure 6's caption shows the matching rule: "(E) : misaligned peak accepted as true positive by
  ±20ms tolerance".
- Selection is scored "as measured by perplexity and per-token accuracy".

**GenerationMania** (https://ar5iv.labs.arxiv.org/html/1806.11170).
- "For a rhythm action game chart, one needs both high precision and high recall" because
  "perfect recall can be achieved by classifying all sound events as playable".
- On placement it gave up on a per-note metric: "since this metric is per-note based, it will not
  award reconstruction of patterns where groups of notes are placed in a certain shape, if the
  pattern is misplaced. Due to these reasons, such a metric will offset drastically from human
  players' perception".

**TaikoNation** (https://ar5iv.labs.arxiv.org/html/2107.12506).
- Its pattern metric: "We measure patterns by using a sliding window over 8 time stamps (8 x
  23ms), counting each unique ordered combination of 8 that appears."
- TaikoNation beats DDC on pattern space but loses on onset agreement (OCHuman 79.3% vs 83.45%;
  via SPLIT notes). A single combined number would have hidden the trade.

**ITGPT** (https://arxiv.org/html/2607.14148v1).
- Top-k accuracy is reported because "some sequential step choices (left then down vs left then
  up for example) are genuinely a choice".
- Its placement/selection split: "Step placement, on the other hand, is much closer to onset
  detection and is thus a task with mostly right and wrong answers."

**Transfer learning (2026)** (https://arxiv.org/html/2610.14955).
- Matching: "We match onsets one to one in time order, each generated onset taking the earliest
  unmatched reference onset".
- "Since many charts are valid for one song, we also report the negative log-likelihood (NLL) the
  model assigns to the reference chart."
- The human ceiling: "The same metrics score pairs of human charts of one song, where the easier
  chart stands in for the generated one. We use a pair at adjacent star ratings (Human_adj.)
  [...] and a pair of any two charts of the song (Human_any)."
- Table 2 at 25 ms gives, for onset F1 / event F1 / type accuracy:

  | Pair | standard | taiko |
  |---|---|---|
  | Human_adj | 0.752 / 0.549 / 0.721 | 0.796 / 0.580 / 0.725 |
  | Human_any | 0.673 / 0.456 / 0.660 | 0.657 / 0.451 / 0.672 |

  The best model scored onset F1 0.657 (standard) and 0.746 (taiko).
- On mania (Table 3), holds are the weak point: hold-start F1 is 0.096–0.122 and hold-end F1
  0.054–0.072 at 25 ms.
- "A Clone Hero chart follows the melody of a single instrument part, most often the guitar,
  whereas the osu! modes follow the beat of the whole song and move between instruments."
- *Inference:* two human charts of adjacent difficulty agree on only about three quarters of
  their onsets. A closeness F1 near 0.75 is therefore at the human ceiling, not a failure. The
  scorecard should compute this ceiling on our own sets (osu! songs with several difficulties)
  and report closeness beside it.

**STRUM** (https://arxiv.org/html/2605.12135).
- "We report onset-level precision, recall, and F1 at a tolerance of ±100 ms [...] Matching does
  not require the same lane; we report lane accuracy as a separate column".
- The offset search: "We therefore allow a per-song global offset search of ±200 ms at 10 ms
  resolution before computing the final F1. The best offset per song is the one that maximises
  drums F1; the same offset is applied to all instruments for that song."
- Ground-truth timing: "Only 89.0% of ground-truth events lie within ±100 ms of any audio onset
  peak", so "a perfect transcriber that matches the audio cannot exceed ~0.89 recall against
  community ground truth".
- Lanes: "lane accuracy is ≈0.20 for both [guitar and bass]. The rule-based 5-fret mapper
  produces playable charts but does not reliably reproduce the lane patterns chosen by human
  charters, which encode visual and ergonomic considerations beyond the underlying pitch."
- *Inference:* the offset is fitted on the scored truth, so it removes and can flatter any
  constant error. Our invariant 1 and the fixed per-source convention offset are the opposite
  choice, and the right one for a 5 ms tolerance.

**ChartGenEval** (https://arxiv.org/html/2607.12857; code https://github.com/JacobLinCool/ChartGenEval, MIT).
- Why single-chart F1 falls short: "A placement F1 score measures reconstruction: a valid
  alternative loses credit in the same way as an error."
- Shifts: "our phase estimate recovers 15–60 ms chart-wide shifts that chart-only statistics
  miss"; "After shifting every note by 15, 30, or 60 ms, no primary [chart-only] output" moved.
- Wrong-way proxies:
  - "LM perplexity rewards common-pattern rewriting: on the development panel, mean perplexity
    falls by 37%, from 9.44 to 5.98";
  - "If self-similarity is maximized as a quality objective, it rewards loop collapse.
    Repeating the dominant 4-gram raises mean self-similarity by 62%".
- Band score per axis, against the middle 80% of same-difficulty human charts:
  `d(x) = (l−x)/h` below the 10th percentile `l`, `(x−u)/h` above the 90th `u`, and 0 inside,
  with `h = (u−l)/2`; then `s(x) = 1/(1+d²)`.
- Repetition: "For M 4-gram windows with U unique windows, the raw repetition rate is (M−U)/M
  before band calibration."
- Density spikes: "The density-spike score is exp(−e/1.5), where e is the amount by which a
  chart's 95th-percentile local density jump exceeds the same-course limit."
- Exploratory monitors (Appendix C):
  - "Density–energy response is the rank correlation between bar-level note density and mel
    energy";
  - "Run-head onset support asks whether the first note of a rhythmic group lies near strong
    spectral flux";
  - "Human-chart distance measures the mean distance to the 20 nearest same-course training
    charts in a standardized 32-feature representation" and "does not say whether an unusual
    chart is poor or creative".
- On combining, see §5.

**Mapperatorinator `calc_fid.py`** (https://github.com/OliBomby/Mapperatorinator/blob/main/calc_fid.py, MIT).
- `calculate_rhythm_stats` uses "a leniency of 10 ms". It counts a real beat as found if *any*
  generated beat is within 10 ms, and a generated beat as false only if no real beat is.
  *Inference:* the matching is not one-to-one, so a doubled note costs nothing.
- It also reports:
  - `_bpm_mse_for_pair`: the integral of the squared BPM difference;
  - `_sr_stars`: "Star rating via rosu_pp_py";
  - `_ssm_rmse_for_pair`: the RMSE between self-similarity matrices of learned (CM3P) features;
  - FID over CM3P embeddings.

  It does not combine them.

---

## 3. Playability on a keyboard: what counts as bad, with numbers

### 3.1 osu!mania ranking criteria (the most detailed published thresholds)

Source: https://github.com/ppy/osu-wiki/blob/master/wiki/Ranking_criteria/osu%21mania/en.md, the
Markdown behind the wiki page. The osu-wiki's `LICENCE.md` is **CC BY-NC 4.0**.
*Inference:* a number such as "35 ms" is a fact and can be used; quoting the text needs
attribution.

The criteria split into rules (must) and guidelines (should).

**Rules for every difficulty:**
- "Two notes cannot be placed in a single column at the same timestamp."
- "No column can be left empty."
- "There must not be more than 6 notes pressed at any given moment in Insane or lower
  difficulties."
- "Long notes must be held for at least 24 milliseconds."

**Guidelines for every difficulty:**
- "Every note should correlate to a sound present in the music."
- "Long notes should be held for at least 28 milliseconds."
- "There should be at least 35 milliseconds between objects, and at least 24 milliseconds between
  the end of a long note and the next object on the same column."

**Tempo reference.**
- "Rhythm-related rules and guidelines apply to approximately 180 BPM beatmaps."
- The Scaling BPM page (https://github.com/ppy/osu-wiki/blob/master/wiki/Ranking_criteria/Scaling_BPM/en.md)
  adds: "120 BPM and 240 BPM act as breaking points for when a map's rhythm should be doubled
  and halved according to guidelines".
- At 180 BPM (computed): 1/1 = 333 ms, 1/2 = 167 ms, 1/4 = 83.3 ms, 1/6 = 55.6 ms,
  1/8 = 41.7 ms.

The difficulty-specific guidelines, as numbers. "4K" or "7K" marks a key-mode-specific line; the
rest apply to all key modes.

| Tier | Fastest consecutive snap | Long notes | Chords | Jacks / anchors / trills | Density |
|---|---|---|---|---|---|
| Easy | no consecutive 1/4; at most 5 consecutive 1/2 | held ≥ 1 beat; releases ≥ 1 beat apart; nothing during a 1/1 LN | ≤ 2 notes; none inside consecutive 1/2 | — | "mostly 1/1, occasional 1/2" |
| Normal | no consecutive 1/6; at most 5 consecutive 1/4 | held ≥ 1/2 beat; releases ≥ 1/2 beat apart | 4K ≤ 2, 7K ≤ 3 | no 1/4 minijacks or jacks; anchors < 3 notes; no 1/4 shields | "mostly 1/1 and 1/2, occasional 1/4"; a 1/1 pause after each phrase of 1/2 streams |
| Hard | no consecutive 1/8 (3 grace notes excepted) | held ≥ 1/4 beat | 4K ≤ 3, 7K ≤ 4; chords in 1/4 streams ≥ 1/1 apart | "1/4 Jack usage is discouraged"; anchors < 5 notes; trills ≤ 9 notes | a 1/2 pause after each phrase of 1/4 streams |
| Insane | complicated 1/8 streams ≤ 4 beats; no LN streams at 1/6+ | — | 4K: no chords inside 1/8 streams | 4K: split-jumptrills ≤ 9 notes | 7K: "avoid exceeding an average of 7 notes per beat" in chordstreams; "Avoid unjustified spikes in difficulty" |
| Expert | — | — | — | — | "Avoid unjustified spikes in difficulty. Difficulty should be representative of the song's intensity." |

**Spread (rules).**
- "the spread cannot skip any difficulty levels and there cannot be any drastically large
  difficulty gaps between any two difficulties" (general criteria).
- Mania ties the lowest required difficulty to drain time: under 2:00 a Normal or lower is
  needed, "or provide a proper spread containing at least 4 difficulties".

**Glossary (patterns).**
- "Anchor: A pattern that has a relatively high amount of notes in one column compared with
  another column".
- "Jack: Three or more consecutive notes in the same column"; "Minijack: Two consecutive notes in
  the same column, usually pressed at a faster pace compared to surrounding notes".
- "Shield: A note that appears in the same column immediately before the beginning of a long
  note".
- "Grace: Two or more notes pressed in rapid succession, generally using snaps at or above 1/6".
- "Chordstream (Jumpstream, Handstream, Quadstream)", "Bracket", "Split-jumptrill".

### 3.2 Etterna, Quaver, Clone Hero and Rock Band constants

**Etterna** (MIT; files under `src/Etterna/MinaCalc/`).
- **Flams:** `FlamJam.h`: "Flams are n taps which are close enough to be hit as a chord", with
  `group_tol = 35.F` ms for the whole flam and `step_tol = 17.5F` ms per step (`FlamSequencing.h`:
  "a flam of 2-4 taps").
- **Minijacks:** `Minijack.h` defines them as "simply cases of 11 or 22" (two taps on one finger).
  The constants: `minijack_speed_increase_factor = 1.9F` ("2.0 is equivalent to 8th -> 16th"),
  `minijack_confirmation_factor = 1.3F`, `slow_minijack_cutoff_ms = 149.5F` ("150ms is a 100 bpm
  16th").
- **Hand balance:** `HandBalance.h`, "Hand-Agnostic PatternMod weighing the balance of notes across
  hands". No threshold is published as a rule; it is a difficulty modifier.

**Quaver** (MPL-2.0). Jack "vibro" detection: "83.3ms = 180bpm 1/4 vibro", "35f = 35ms tolerance
before hitting vibro point (88.2ms, 170bpm vibro)".

**Clone Hero, scan-chart** (MIT, `src/chart/scan-parsed-chart.ts`).
- **Broken note:** "This note is so close to the previous note that this was likely a charting
  mistake", which fires at `distance > 0 && distance <= 15` ms.
- **Sustains:** `MIN_SUSTAIN_GAP_MS = 40` ("badSustainGap: This note is not far enough ahead of the
  previous sustain") and `MIN_SUSTAIN_MS = 100` ("babySustain: The sustain on this note is too
  short").
- **Invalid chords:** drums with 3 or more non-kick notes; 5-fret with all five; Easy drums with
  two hands plus kick ("difficultyForbiddenNote").
- **Reductions:** "difficultyNotReduced: The notes of this difficulty are identical to the notes of
  a higher difficulty".
- **Leading silence:** "smallLeadingSilence: This track has a note that is less than 2000ms after
  the start of the track".

**Rock Band Network docs** (via SPLIT notes, `games_and_charting_conventions.md` Q2).
- "There needs to be at least 1/32 note between the end of a sustain tail and the beginning of the
  next note. 1/16 note gap is standard."
- Easy: "There are no chords in easy"; sustains pulled back to leave "at least a 1/4 note gap".
- Easy: "Don't leave giant empty sections in your song".
- Drums: "No gems should be paired with a kick" on Easy.
- Trill and tremolo lanes use a hard-coded 160 ms threshold.

**osu!taiko** (https://github.com/ppy/osu-wiki/blob/master/wiki/Ranking_criteria/osu%21taiko/en.md),
lowest difficulties: "Notes must be at least 1/2 of a beat apart" (1/3 for swing). It is a
single-lane game, so this is a gap between any two notes.

### 3.3 What was not found

- **Hand balance** has no published threshold in osu!mania's, Quaver's or Etterna's
  documentation. It appears only as a difficulty modifier (Etterna) or a hand-assignment
  heuristic (Quaver).
- **Per-hand minimum gaps:** none published. osu!mania's 35 ms applies "between objects" with no
  column condition; Etterna's 35 ms flam window is the closest per-hand notion.
- **Pad-specific rules** (DDR crossovers, footswitches) exist in the StepMania literature but do
  not apply to a keyboard. *Inference.*
- *Inference about our charts:* a merged multi-stem chart without quantisation can put two notes
  on different lanes 5–30 ms apart. That is a "flam" by Etterna's 35 ms and below osu!'s 35 ms
  "between objects". The repo's `checks.py` measures `short_gap` per lane only (default 60 ms), so
  a cross-lane near-coincidence check is missing.

---

## 4. Musicality and consistency

**Following the music** (rules, not measures).
- osu!mania: "Every note should correlate to a sound present in the music. This should be a
  distinct sound, but can also coherently represent a continuous sound with an indistinguishable
  start or end."
- osu!taiko: "Every note must be clearly assignable to a musical layer or layer unit it tries to
  represent". Also: "Avoid following multiple layers of the song if it is unclear which rhythm is
  being prioritised. Players should be able to discern what part of the song is being followed."
- Over-mapping
  (https://github.com/ppy/osu-wiki/blob/master/wiki/Beatmapping/Overmapping/en.md): "a technique
  where hit objects are deliberately placed in a way that creates a higher gameplay intensity
  compared to what the song (or the rest of the map) conceivably calls for. This is mainly done
  by mapping to inaudible or non-existent sounds".
- osu-wiki has no "under-mapping" page (404). RBN's Easy rule ("Don't leave giant empty
  sections") is the nearest written counterpart.
- Breaks: "Breaks should only be used when a section of music is extremely calm or silent."
- Intensity: "Avoid unjustified spikes in difficulty. Difficulty should be representative of the
  song's intensity". Also "Slider velocity changes should follow the general intensity of the
  song."

**Consistency.**
- osu!mania mapping guide: "**Be consistent!** [...] Do not use different kinds of patterns for
  exactly the same sound in your map. [...] if you use a chord for drums or snare, keep it like
  that! Do not change it to a single note later on."
- The same guide on two styles: "DCP-Style charting cares more about the songs rhythm and its
  pitch and yolomania-style cares more about the players and how they'd respond to certain
  pattern choices." It also mentions "pitch relevancy" (higher pitch further right) and "jack
  theory".
- RBN (via SPLIT notes): "keep the same gems representing the same notes".

**Measures in the literature.**
- **Repetition and form** (ChartGenEval):
  - 4-gram repetition rate, banded against same-difficulty human charts;
  - "Reciprocity [...] rewards material that returns after an intervening phrase without rewarding
    adjacent copying";
  - "Stagnation–alienation marks active bars in long repeated runs or without a related bar within
    a 32-bar neighborhood".

  The last two are exploratory. The warning that applies to all of them: raw self-similarity
  rewards loop collapse.
- **Density following energy:** ChartGenEval's exploratory rank correlation of bar-level note
  density with mel energy "detects shuffled bars but is weak for short bursts".
- **Onset support:** ChartGenEval's run-head onset support "detects whole-chart shifts".
- **Pattern space:** TaikoNation's Over. P-Space (novelty) and HI P-Space (overlap with the human
  chart's patterns).
- **Structure against the reference:** Mapperatorinator's SSM RMSE between real and generated
  self-similarity matrices.
- **Layer choice:**
  - STRUM's lane-accuracy finding (§2), that human lanes encode "visual and ergonomic
    considerations beyond the underlying pitch";
  - the transfer paper's single-instrument (Clone Hero) versus whole-song (osu!) distinction.
- **Coverage:** no published measure was found beyond scan-chart's `smallLeadingSilence` and the
  rules above.

*Inference:* `m2m.chartmetrics` already computes most of these intrinsic measures:
`onset_support`, `pacing_corr` (density against intensity), `layer_purity`, and the repeat and
subset consistency keys of stage 6. Its corruption checks (`corrupt_shift`, `corrupt_loop_bar`,
`corrupt_thin_repeats`) follow ChartGenEval's design. What the outside work adds:
- a band against human charts of the same difficulty, rather than a fixed direction;
- the loop-collapse guard on any consistency score;
- an explicit coverage score (longest stretch of audible music without notes).

---

## 5. Combining scores: who does it, how, and what went wrong

| Who | What is combined | How | What went wrong or was warned |
|---|---|---|---|
| osu!mania SR | strain over time | sorted 400 ms section peaks, weights 0.9^i | peak-driven: "the star rating becomes really high just because of one really dense part" (mapping guide) |
| Etterna | 7 skillsets → Overall | sigmoidal aggregate, "only let it buff files", floored at the highest skillset | "files with multiple skillsets tend to get significantly underrated" (`MinaCalc.h`) |
| Quaver | strain → one rating | mean strain × continuity adjustment × short-map nerf | manipulation detectors (roll, jack "vibro") were needed because patterns inflated the rating |
| SRR | five feature curves → SR | percentiles + power mean (λn = 5) + hand-set weights | learned weights abandoned ("I was always a bit unhappy with the scaling"); warns that many features invite "an attack" that inflates or deflates the rating |
| GenerationMania | precision, recall | F1 | "perfect recall can be achieved by classifying all sound events as playable" (why both are needed) |
| TaikoNation | none (five metrics side by side) | — | its model wins patterning and loses onset agreement; a sum would hide the trade (*inference*) |
| STRUM | offset + F1 | per-song offset maximising drums F1, then F1 | the reported F1 is shift-invariant within ±200 ms and fitted on the scored truth (*inference*, via SPLIT notes) |
| Mapperatorinator `calc_fid.py` | none | separate outputs | — |
| kwoolford automapper | playability + style closeness | "composite", ranked on a leaderboard | no failure analysis published |
| ChartGenEval | none, on purpose | a profile of band scores; one-sided limits kept apart | "Optimization may use selected signals after task-specific stress testing, but no single number should become the reward"; one-sided limits stay separate "because a severe local overload should not be canceled by another high score" |

*Inference: lessons for the scorecard.*
- Our selector search is an optimiser, so any single reward invites Goodhart effects of the kinds
  ChartGenEval (perplexity, self-similarity) and SRR ("attack") document.
- Before any score becomes a search objective, it should pass a corruption test aimed at the
  failure it is meant to catch.
- Hard playability limits belong in gates (pass/fail counts), not in a weighted sum.
- The tolerances stay separate (invariant 6).
- If the human wants one number, a rank-based composite over a short headline set, with weights
  the human sets, is the least fragile option found. ChartGenEval's band score gives a common
  0–1 scale for two-sided properties. No source validates any weighting against human judgement.

---

## 6. Candidate scores

**Reference types:**
- *exact truth*: Tier A, Tier B, and BMS keysound times;
- *loose truth*: a community chart's timing, or an authored grid;
- *human chart*: the same song's human chart, as a choice to compare against;
- *human distribution*: same-difficulty human charts of other songs;
- *intrinsic*: no reference, only the chart and optionally its audio.

"Exists" points at repo code, for the inventory sub-agent to confirm. The recommendation column is
my inference.

| # | Candidate score | Family | Reference | Needs as input | Code to port, licence | Recommendation |
|---|---|---|---|---|---|---|
| 1 | Note/event F1, precision, recall at 5/10/20/50 ms | timing | exact truth | our notes; truth onsets | own (exists: stage 6, `chartmetrics.note_precision_*`) | keep: the timing headline |
| 2 | Timing bias and p95 of matched pairs | timing | exact truth | as 1 | own (exists) | keep |
| 3 | Whole-chart phase / constant offset estimate | timing | loose truth (authored grid) or audio | chart; tempo map or onsets | ChartGenEval, MIT | add as a diagnostic beside closeness; separates constant shift from jitter |
| 4 | Onset support (notes on audible onsets) | timing / musicality | intrinsic (audio) | notes; onset envelope | own (exists: `onset_support`) | keep; the overmapping proxy on Tier C and human sets |
| 5 | Note-choice F1 vs a human chart at 5/10/20/50 ms, per source and tier | closeness | human chart | our tier; human chart in canonical samples; convention offset | own (exists: `m2m.closeness`) | keep; one-to-one matching (not Mapperatorinator's any-match); headline at a tolerance above the source's timing precision |
| 6 | Human ceiling: the same F1 between two human charts of one song | closeness (calibration) | human charts | songs with 2+ human difficulties | own | add; report closeness as a share of the ceiling as well as raw |
| 7 | Density ratio per tier, and per-window density correlation | closeness | human chart | as 5 | own (exists: `closeness.density_ratio`, `density_corr`) | keep; add a per-section version when sections are known |
| 8 | Hold start F1 and loose end (about 100 ms) | closeness | human chart | holds | own (exists: `closeness` hold keys) | keep; expect low values (transfer paper: hold F1 about 0.1 at 25 ms) |
| 9 | Lane contour agreement (sign of pitch/lane motion) | closeness | human chart | lanes of matched pairs | own (exists: `_contour`) | keep as secondary; absolute lane accuracy is about 0.2 even for STRUM |
| 10 | Tier matching by name and by density | closeness | human labels | human difficulty names, NPS | own (exists) | keep; report both |
| 11 | Per-instrument part F1 and drum-piece lane accuracy (Clone Hero / RB) | per-instrument | human chart (loose timing) | split charts; CH parts | own | keep; per-class confusion as STRUM does |
| 12 | Vocal pitch-line agreement vs CH/RB vocals | per-instrument | human chart | pitch lines; vocal part | own (`vocal_pitch`) | add when a CH set exists |
| 13 | osu!mania star rating of each tier | difficulty | intrinsic | lanes, start, end | `ppy/osu` Mania/Difficulty, MIT | add (port); cross-check with rosu-pp-py (MIT) |
| 14 | Tier spread and order: SR strictly rising, no large gap | difficulty | intrinsic | 13 for all tiers | as 13 | add as a gate plus the gap sizes |
| 15 | \|ΔSR\| to the human chart of the same song and tier | difficulty | human chart | 13 on both charts | as 13 | add for osu!, SM and BMS (columns 1:1 on 4K; 7K for BMS) |
| 16 | Rank correlation of our SR with human labels (SM meter, `#PLAYLEVEL`, table level, CH `diff_*`) | difficulty | human labels | labels + 13 | as 13 | add; labels are ordinal and noisy, so use Spearman only |
| 17 | Etterna skillset vector (MSD) | difficulty | intrinsic | row bitmask + time | MinaCalc, MIT, large and moving | defer; only via a pinned build if the lead approves |
| 18 | Star Rating Rebirth | difficulty | intrinsic | column, head, tail; OD | **no licence** | do not port the code; ask before re-implementing from the paper |
| 19 | Groove radar (stream, voltage, air, freeze, chaos) | difficulty (descriptive) | intrinsic | beats, times, holds | StepMania, MIT | add as a cheap descriptive profile; chaos uses our exact beats |
| 20 | Hard-limit violations: same-lane same time; LN < 24 ms; > 6 simultaneous; empty lane | playability | intrinsic | lanes, times, holds | facts from the osu!mania criteria (text CC BY-NC) | add as zero-tolerance gates |
| 21 | Guideline violations: objects < 35 ms apart (any lanes); LN end → next same lane < 24 ms; LN < 28 ms | playability | intrinsic | as 20 | as 20 | add as counts per minute |
| 22 | Cross-lane flams: notes on different lanes 1–35 ms apart that are not one chord | playability | intrinsic | lanes, sample times | Etterna constants, MIT | add; the specific risk of unquantised multi-stem charts |
| 23 | Tier snap limits: consecutive-snap runs, chord sizes, LN lengths in beats, BPM-scaled (§3.1) | playability | intrinsic | exact beats, lanes | facts from the criteria | add as violation rates per tier |
| 24 | Jack, minijack and anchor rates and speeds | playability | intrinsic | lanes, times | definitions from the criteria; Etterna constants | add as descriptive rates; gate only on Easy and Normal |
| 25 | Hand balance (left/right share, per section) | playability | intrinsic | lane → hand map | Etterna `HandBalance` idea | add as descriptive; no published threshold |
| 26 | Hold overlaps, notes inside holds, release gaps | playability | intrinsic | holds | own (exists: `checks.py`) | keep; align thresholds to osu! (24 ms) and CH (40 ms gap, 100 ms minimum sustain) |
| 27 | Peak NPS (1 s window) and voltage; density-spike vs same-tier human band | playability / difficulty | intrinsic + human distribution | times | scan-chart (MIT) definition; ChartGenEval (MIT) band | add |
| 28 | Coverage: longest note-free stretch while the music is above a loudness floor; notes in silence | musicality | intrinsic (audio) | notes; loudness | own | add |
| 29 | Density–loudness/section correlation | musicality | intrinsic | sections, loudness | own (exists: `pacing_corr`) | keep, labelled exploratory |
| 30 | Repeated sections charted alike | musicality | intrinsic + structure | sections, notes | own (exists: repeat and subset consistency) | keep only with a loop-collapse guard (corruption test) |
| 31 | Layer purity | musicality (descriptive) | intrinsic | note stems | own (exists) | keep, descriptive |
| 32 | Pattern typicality vs same-tier human band (4-gram repetition, transitions) | musicality / closeness | human distribution | lanes, intervals | ChartGenEval, MIT | add as a monitor, never as a search objective |
| 33 | Corruption response of each score (shift, loop, thinning, density ×2) | meta | intrinsic | the scorer | own (exists: `corrupt_*`) | add as a test that every score must pass before it can rank variants |
| 34 | CPU seconds per audio minute; peak RSS | cost | intrinsic | run logs | own | keep |

Not recommended:
- **Perplexity or likelihood** under a model of human charts: ChartGenEval shows it rewards
  common-pattern rewriting, and we have no model to score with.
- **FID on learned embeddings:** it needs a learned chart encoder trained on osu! maps
  (Mapperatorinator's CM3P), which the osu! terms and our rules keep out of reach.
- **Player-score estimators** (BiRating, IR clear rates): we have no players.

## Gaps

- No study correlates any automatic chart metric with human quality judgements, in any game.
  The scorecard's weights cannot be borrowed and must come from the human's ear tests.
- The STRUM fine print and GenéLive!'s deployment numbers, and the RBN rules, were reused from
  the SPLIT notes, not re-opened.
- Not opened:
  - the TCP paper (AIIDE 2025);
  - the Mania Archetype paper;
  - DeepSaber's and Beat Sage's evaluation, if any;
  - the Satellite/Stella site's voting rules (stellabms.xyz);
  - the BMS table JSON format's original specification;
  - "Metron";
  - KEIZ2924/bms-analyzer.
- Whether any OutFox Serenity or Bemuse BMS chart is listed in a community difficulty table was
  not checked.
- Etterna's hold handling was read only from the `NoteInfo` interface; `SerializeNoteData2`
  itself was not opened.
