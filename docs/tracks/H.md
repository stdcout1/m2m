# Track H: human-made charts as a closeness target

Status, 2026-12-11. The track's brief: `tracks/H-human-charts.md`.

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
  - done: the StepMania train songs (22, on main 78c221c's default);
  - running: the BMS train songs (8 of 10);
  - next: 10 Clone Hero train songs, then the 42 osu! songs, then the rest of BMS and Clone
    Hero.
- **osu!:** `tier_h_osu` (60 songs), built content-blind from `shared/datasets/osu/` (above).

## Questions from the scorecard (deliverable 3)

1. **Which game should the 4-key chart feel like?** StepMania's chord share stays under 16 %
   and falls with the tier; osu!mania 4K's rises to 24 to 65 % at expert. `pattern`'s tuning
   needs one band as its target (the other reported beside it), or a choice per tier.
2. **Drum flams:** each drum piece is timed on its own band, so one beat's chord lands a few
   ms apart. Should the exporter or the lattice merge them?
3. **Equal weights tie every variant (0.86 on StepMania).** Keep them and decide by the
   headlines and gates, as the plan says, or weight timing and playability as gates?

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

Contract diffs, for main: **final**, in [H/contract.diff](H/contract.diff). It applies cleanly
to main's `bench/result.schema.json` and `bench/BENCHMARK.md` (`git apply --check`):
- track and tier `H` in the result schema;
- a "Tier H" dataset section after Tier C;
- the `ref_f1_25ms` row replaced by the `close_*` keys;
- a "Closeness to human charts (Tier H)" section with the key table.

When it lands, `src/m2m/bench.py:224`, which writes `ref_f1_25ms: None`, should drop that key.
