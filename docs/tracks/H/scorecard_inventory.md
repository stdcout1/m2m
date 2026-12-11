# Scorecard inventory: what this repo already measures

Track H sub-task (branch `track-h-inventory`), 2026-12-11. This is the inside survey behind
`docs/tracks/H/scorecard.md`; a second survey covers games and the literature.

**Method.**
- Read: `bench/BENCHMARK.md`, `bench/result.schema.json`, `src/m2m/{metrics, chartmetrics,
  splitmetrics, structeval, sepeval, stage6, bench, leaderboard, cli, closeness, ladder, osu}.py`,
  `src/m2m/human/`, `src/m2m/beatmap/{checks, export}.py`, `scripts/split_bench.py`,
  `scripts/track_e/{long_notes, ring_bench}.py`, `scripts/g_pitch_eval.py` and
  `scripts/g_export_stats.py` (docstrings only), and the key definitions in `docs/tracks/*.md`.
- Ran two read-only scripts over `shared/results/`. They read 1,168 result files of schema
  `m2m-bench-result/0.1`, 591 `.split.json` files (339 under `SPLIT/`, the rest under B, C and
  E) and track E's own end and crash files.
- Ran no pipeline.
- **(inferred)** marks what I concluded without reading it stated in code or a doc.

**Legend.**
- Direction: ↑ higher is better, ↓ lower is better, →0 nearest zero is best, →1 nearest one is
  best, ~ descriptive (no better value).
- Reference:
  - **X**: exact truth (Tier A, Tier B renders and synthesized sets, true stems);
  - **L**: loose truth (aligned MIDI, AIST F0, annotated beats);
  - **H**: a human chart;
  - **I**: intrinsic (the audio only, no reference);
  - **S**: self-referential (scored against another output of our own pipeline: our sections,
    our intensity, our bar grid, our ladder's targets, our selector's confidence threshold).
- Grain: **W** whole-song chart, **I** per instrument, **P** per drum-piece chart, **T** per
  tier, **C** per event class (detector level).
- Corruption: ✓ the metric moves under its corruption (test or track C's table); ✗ no check;
  **wrong** it moves the wrong way.

## 1. Summary for the lead

1. **Timing is well covered.**
   - Tempo, events, chart notes and split charts all report 5/10/20/50 ms against exact truth.
   - Ends are scored at the event level only, by track E's scripts, outside `m2m bench`.
2. **Closeness exists as code and has never run.**
   - `m2m.closeness` exists, and the set `tier_h_sm` is built (33 songs: 22 train, 11 held out).
   - There is no test, no corruption check and no result file.
   - `m2m bench` cannot score a Tier H set as it stands:
     - the result schema's `tier` enum is A/B/C, and its `track` enum has no H;
     - Tier H index items have `human`, not `truth`.
3. **Difficulty is measured only against our own plan.**
   - `density_err` compares a tier with the ladder's own target.
   - Nothing estimates strain, and nothing compares a tier with a human level.
   - `m2m.osu.star_rating` parses a number out of the difficulty name; it is not a star rating.
4. **Keyboard playability cannot be measured on the whole-song chart: it has no lanes.**
   - Its notes carry `lane: null`, and the exporter puts them all on lane 0.
   - So jacks, chord shapes and hand balance are undefined for the chart osu!, StepMania and
     BMS would be compared with.
   - The export's checks (`short_gap`, `note_in_hold`, ...) run per map. Their results are
     never pooled into a result file.
5. **Musicality is measured only intrinsically or against our own structure.**
   - `repeat_consistency` *rises* when a chart loops one bar.
   - `subset_consistency`, `supported_notes` and `layer_purity` sit at 1.0 (median over files):
     they are invariant checks rather than scores.
6. **Per instrument is strong on F1, timing, lanes and presence. Three holes:**
   - drum-piece charts are scored only against every truth onset (any class);
   - split hold metrics match a drums chart's holds to bass sustains only, so its crash holds
     count as spill. BENCHMARK.md says cymbal holds match crash rings;
   - vocal pitch lines are scored against AIST F0 by a script, never against a human pitched
     vocal chart.
7. **Cost:**
   - `wall_s_per_audio_min`, and `peak_rss_mb` per run (a process-wide maximum);
   - no memory per stage or per song;
   - no interval.
8. **Noise:**
   - `m2m bench` writes bootstrap intervals for three keys only.
   - Chart metrics keep no per-song rows, so no interval can be derived from result files
     afterwards.
   - `split_bench.py` (`ci`, `compare`, `rank`, `parity`) and `closeness.paired` already do
     proper paired bootstraps over songs.

## 2. The tools that compute scores

| Tool | Code | Writes | Sets with results today (result files per dataset, all tracks) | Intervals |
|---|---|---|---|---|
| `m2m bench` | `bench.py`, `metrics.py`, `chartmetrics.aggregate_bench`, stage 6 rows | result JSON, `.items.json` (per song: tempo and event keys only) | tier_a (379 files), tier_a_808 (116), tier_a_struct (187), tier_a_ring (2), tier_b_slakh_split (108), tier_b_egmd(_mix) (141), tier_b_slakh_test_split (33), tier_b_vocal_construct (32), genre sets (79), tier_b_rwc_p_split (21), Harmonix (15), vocal_proxy (19) | `offset_err_ms`, `bpm_abs_err`, `f1_10ms` |
| Stage 6 (every `m2m run`) | `stage6.py` | `chart.json` `validation`, `validation.json` | every run, the human's songs (Tier C) included | none |
| `m2m chartcheck` | `cli.py`, `chartmetrics.corruption_table` | stdout table | by hand, one chart at a time (track C: `pop_long`) | none |
| `scripts/split_bench.py` | `splitmetrics.py` | `.split.json` (per-song counts) | 591 files: tier_a (84), 808 (59), struct (60), slakh_split (111), slakh_test (33), rwc_p (28), vocal_construct (132), genre sets (74), egmd_mix (3), vocal_proxy (7) | `ci`, `compare`, `rank`, `parity`: bootstrap over songs, pooled values recomputed per draw; printed, not stored |
| `m2m structbench` | `structeval.py` | result JSON (track R) | tier_a_struct, tier_c_struct, SALAMI, Harmonix | its headline keys |
| `m2m sepeval` | `sepeval.py` | result JSON (track S), calibration | tier_a, egmd_mix | `timing_p95_ms`, `f1_5ms` |
| Track E scripts | `scripts/track_e/long_notes.py`, `ring_bench.py` | their own JSON (not the result schema) | 808, tier_a_ring, slakh splits, egmd_mix, rock, rwc_p | none (inferred from their fields) |
| Export checks | `beatmap/checks.py` | per map in the package manifest (`checks`, `stats`) | every export; `scripts/g_export_stats.py` prints summaries | none |
| `scripts/g_pitch_eval.py` | `vocal_pitch.py` | its own JSON, `calibration/pitch.*.json` | synthetic singing; RWC-P vocal stems against AIST F0 | not read |
| `m2m.closeness` | `closeness.py` | nothing yet (functions only) | none run. `tier_h_sm` is built: convention +2.07 ms, lag CI [-2.32, -1.28] ms over 22 train songs | `aggregate`: a bootstrap per key; `paired`: a paired bootstrap of differences |
| `m2m leaderboard` | `leaderboard.py` | `docs/LEADERBOARD.md` | every result file | none: ranks on point values |

## 3. Inventory by family

### 3.1 Timing

**Tempo and sync.**
- Code: `metrics.tempo_song` and `aggregate_tempo`.
- Run by `m2m bench` and the structure bench, on every set with a tempo map in its truth.
- Grain: per song, pooled over songs.

| Key | Definition | Dir | Ref | Noise and notes |
|---|---|---|---|---|
| `bpm_abs_err` | \|predicted BPM at each true segment's midpoint − true BPM\|, mean over segments, then over songs | ↓ | X, L | CI ✓. Tier A gate: 0.01 BPM |
| `offset_err_ms` | Predicted time of the truth's first anchor beat minus its true time; mean over songs | →0 | X, L | CI ✓. Gate: \|offset\| ≤ 3 ms per song. A wrong downbeat phase shows up here |
| `offset_abs_err_ms_max` | Largest \|offset\| over songs | ↓ | X, L | Not in BENCHMARK.md |
| `beat_offset_err_ms` | Offset to the nearest predicted beat (sync without phase) | →0 | X, L | Diagnostic |
| `grid_err_ms_{median,p95,p99}`, `grid_hit_{5,10,20,50}ms` | Per true beat: \|predicted − true\| at the same beat index; share within each tolerance | ↓ / ↑ | X | Insensitive to tolerance on Tier A: `grid_hit_5ms` equals `grid_hit_50ms` in 431 of 439 files (beats land within 5 ms or a whole beat off). On Tier B: 74 of 347 |
| `grid_err_t_ms_{median,p95}`, `grid_hit_t_{5,10,20,50}ms` | The same beats against the nearest predicted beat, whatever its index | ↓ / ↑ | L | Rule 2's primary key on real songs; blind to octave and phase |
| `downbeat_phase_ok`, `meter_ok`, `octave_ok` | Share of songs with the right bar phase, metre, metrical level | ↑ | X, L | Phase and metre are Tier A gates |
| `gate_timing_p99_ms` | `timing_p99_ms` over clean cases (soft classes excluded) | ↓ | X | Gate: under 12 ms |

**Events: the whole-song charts' events, not their notes.**
- Code: `metrics.events_song` and `aggregate_events`.
- Matching: one-to-one per class.
- Grain: pooled, and per class (C).

| Key | Definition | Dir | Ref | Noise and notes |
|---|---|---|---|---|
| `precision_*`, `recall_*`, `f1_{5,10,20,50}ms` (`.class`; `recall_*.class@stem`) | One-to-one matching: most pairs, then least total error | ↑ | X, L | CI for `f1_10ms` only. Per class |
| `timing_bias_ms`, `timing_mad_ms`, `timing_sd_ms`, `timing_p95_ms`, `timing_p99_ms` (`.class`) | Pairs at 50 ms: mean signed error; the rest after removing it | →0 / ↓ | X, L | `timing_p95_ms` is rule 2's primary key |
| `raw_*` (all of the above) | The same on raw detector times | as above | X, L | Judges the refinement step |
| `events_class_aware` | 1 if the detector names classes | ~ | none | Diagnostic |

**Chart-note timing.**
- Code: `chartmetrics`, via `m2m bench`.
- Keys are written per chart (`.easy`, `.drums.expert`, `.drums.kick.easy`) and pooled over the
  whole-song tiers.

| Key | Definition | Dir | Ref | Noise and notes |
|---|---|---|---|---|
| `note_precision_{5,10,20,50}ms` | Share of a chart's notes matched one-to-one to a distinct true onset (any class), at the time a player is judged against | ↑ | X, L | ✓ shift, loop. Precision only: a chart is a selection, so recall against every onset means nothing. Median 0.98 at 10 ms (pooled, 796 files) |
| `note_timing_bias_ms`, `note_timing_p95_ms` | Pairs at 50 ms | →0 / ↓ | X, L | Median p95 3.1 ms |
| `anchored_offset_ms` | Lag of note times against stage 6's bias-corrected onset envelope (cross-correlation, ±80 ms) | →0 | I | ✓ shift 15/30/60 ms reads +15/+30/+60 exactly |
| `onset_support_{10,20}ms` | Mean over notes of the envelope's maximum within ±tolerance, over the song's 99th percentile, clipped to 1 | ↑ | I | ✓ shift, loop. Median 0.94 |

**Ends: event lengths, BENCHMARK.md "Ends".**
- Computed by track E's scripts into their own files, not by `m2m bench`.
- Grain: per class, per piece and per true end rule (C).

| Key | Definition | Dir | Ref |
|---|---|---|---|
| `end_within_{5,10,20,50,100}ms`, `end_err_ms_{signed_median,median,p95}`, `end_late_1s` | Of starts paired within 50 ms: the end error (estimate − truth) | ↑ / ↓ | X (synthesized sets, true stems) |
| `recall`, `precision` (BENCHMARK's `length_recall`, `length_precision`) | True lengths whose paired estimate has a length; estimated lengths that pair with a true length | ↑ | X |
| `crash_recall`, `crash_precision`, `crash_recall_accent`, `crash_recall_run` | Crash holds (ring ≥ 150 ms) paired with estimated cymbal lengths | ↑ | X; L on RWC-P (which hits ring, not where they end) |
| `ride_holds_per_min`, `hihat_holds_per_min`, `other_holds_per_min`, `long_holds_per_min`, `est_length_ms_max` | Lengths that are not crash holds, per minute of audio | ↓ | X |

The export copies E's measured end accuracy into each package manifest as a constant
(`beatmap/export.py`, `END_ACCURACY`). It is not measured per run.

### 3.2 Closeness to human charts

**`m2m.closeness.song`.**
- Our chart against one human chart of the same audio. Both are timed in samples of
  `audio.flac`; the human chart's times include the source's convention offset.
- Notes within 20 ms of the first of them are one onset.
- Reference: H. Grain: per (human chart, our tier) pair, as tier matching pairs them, then
  averaged over songs (each song weighs the same).
- Noise: `aggregate` gives a mean and a 95 % bootstrap per key; `paired` gives a paired bootstrap
  of the difference between two variants. No corruption check (✗) and no test (inferred:
  `tests/` has no file for it, and the track H commits added none).

| Key | Definition | Dir |
|---|---|---|
| `precision_*`, `recall_*`, `f1_{5,10,20,50}ms` | One-to-one onset matching (`metrics._match`). Precision is over our onsets, recall over the human's | ↑ |
| `offset_ms`, `pair_mad_ms`, `pair_p95_ms` | Pairs at 50 ms: the *median* signed error (ours − human), and the spread around it | →0 / ↓ |
| `nps_ours`, `nps_human`, `density_ratio` | Onsets per second over the span (the human's first to last onset, ±1 s); the ratio is ours over theirs | →1 (ratio) |
| `density_corr` | Pearson correlation of onset counts in 8 s windows | ↑ |
| `holds_ours`, `holds_human`, `hold_precision`, `hold_recall` | Over the 50 ms pairs: our holds paired with a human hold, and the human's holds paired with ours | ↑ |
| `hold_end_within_{5,10,20,50,100}ms` | Pairs where both hold: the ends agree within the tolerance | ↑ |
| `lane_contour_agreement` (optional) | Successive single-note onset pairs: our lane moves the same way as the human's (up, down, or same) | ↑ |
| `tier_by_name`, `tier_by_density` | Tier matching: by the human difficulty's name, and by onset rate on a log scale | – |

**Older pieces.**
- `ref_f1_25ms`:
  - BENCHMARK.md "Charts"; written as `null` in all 950 result files that carry it;
  - its function, `chartmetrics.ref_f1`, is tested but never wired into a bench.

**Sets and needs.**
- Built: `tier_h_sm` only: OutFox Serenity `dance-single`, 60 s excerpts.
- Readers exist for BMS, Clone Hero (`.chart`, `.mid`, `.sng`) and osu!mania. No other
  `tier_h_*` set exists yet (inferred from `shared/datasets/`).
- Needs: our chart (whole-song; per instrument for Clone Hero), `human.json`, and the convention
  offset in `case.json`. Closeness itself needs no separation; the profile being scored may
  separate.

**Coupling (inferred, from `human/build.py`).**
- The per-source convention offset is measured with `metrics.anchored_offset_ms` against stage
  6's onset envelope: the same envelope our notes are checked against, and the same family the
  refiner uses.
- So a constant bias shared by our envelope and our refiner moves the human notes onto it, and
  `closeness.offset_ms` cannot show it.
- This is allowed: the offset is one constant per source, measured on train songs. The plan
  should still say that closeness is relative to our attack convention.

### 3.3 Difficulty

| Key | Definition | Where | Dir | Ref | Grain | Noise and notes |
|---|---|---|---|---|---|---|
| `notes.<chart>` | Mean notes per song | `chartmetrics.aggregate_bench` | ~ | none | per chart (W, I, P × T) | No pooled key |
| `density_err` | \|notes per second − `target_nps`\| / `target_nps` | stage 6, `metrics.density_err` | ↓ | S: the target is the ladder's plan from the part's own activity (`ladder.py`) | W, I, P × T; pooled | ✓ loop (test asserts only that it moves). Median 0.25 |
| `density_err_holds` | The same, counting a hold as 1 + length / 2 beats | `chartmetrics.hold_rows` | ↓ | S | per tier only | ✓ hold corruptions |
| `subset_consistency` | Share of an easier tier's notes also in the next harder tier | stage 6 | ↑ | I | W, I, P × T | ✓ drop downbeats. Median 1.0: the selectors keep strict subsets |
| `hold_time_share` | Held time over the tier's span | `chartmetrics` | ~ | I | per tier | ✓ hold corruptions |
| `map_stats`: `nps`, `peak_nps` (1 s window), `density.counts` (per 1 s), `notes`, `taps`, `holds`, `chords`, `lanes_used`, `min_lane_gap_ms`, `hold_ms` | Statistics of one exported map | `beatmap/checks.py` | ~ | I | every map (part, piece, tier) | Manifest only; `g_export_stats.py` prints medians and maxima |
| Human levels | `Chart.level` (SM meter, BMS `#PLAYLEVEL`) and `Chart.difficulty` (name) | `m2m.human` readers | – | H | per human chart | Read, but not compared with anything yet |
| `osu.star_rating` | The leading number of the `.osu` `Version` line | `osu.py:247` | – | – | – | Misnamed: not a star rating |

Ladder measurements:
- track C measured notes per second per tier, and the expert/hard ratio, with replays
  (`docs/tracks/C.md`, "The ladder, measured");
- the replay script (`v3_boot.py`) is not in git (inferred: `git ls-files` and `shared/cache`
  have no such file). The track H brief says to ask the coordinator if C's replay is missing.

### 3.4 Playability on a keyboard

| Key | Definition | Where | Dir | Ref | Grain | Noise and notes |
|---|---|---|---|---|---|---|
| `empty` | The map has no notes | `checks.check_map` | ↓ | I | per exported map | Unit tests (`tests/test_beatmap.py`) |
| `lane_overlap` | Two notes on one lane at one sample | same | ↓ | I | per map | as above |
| `note_in_hold` | A note on a lane starts while a hold on that lane is held (decided on beats) | same | ↓ | I | per map | as above |
| `short_gap` | On one lane, a note less than 60 ms after the previous tap | same | ↓ | I | per map | as above. On the whole-song map (one lane): any two notes within 60 ms |
| `hold_release` (info) | The next press on a hold's lane is less than 60 ms after its release | same | ~ | I | per map | as above |
| `degenerate_hold`, `outside_audio` | A hold that does not end after it starts; a note outside the audio | same | ↓ | I | per map | as above |
| `link_end` | A derived hold ends after its source note | `checks.check_links` | ↓ | I | per derived map | as above |
| `hold_overlap` | Share of holds inside which another note of the tier starts | `chartmetrics` | ↓ | I | per tier | ✓ ends doubled, drum taps held (0 → 0.96, 0.82) |
| `hold_lane_overlap` | The same, on the hold's own lane | `chartmetrics` | ↓ | I | per tier | Tested on hand-made charts. Not among `chartcheck`'s printed keys. Equals `hold_overlap` on whole-song charts |
| `min_lane_gap_ms`, `peak_nps`, `chords` | See 3.3 | `checks.map_stats` | ↓ / ~ | I | per map | Manifest only |

**Whole-song charts have no lanes.** Their notes carry `lane: null`, and the exporter puts them
on lane 0. Nothing in the pipeline assigns them four keys (inferred: no lane assignment for
whole-song charts in `select_*` or `beatmap/export.py`).

### 3.5 Musicality and consistency

| Key | Definition | Where | Dir | Ref | Grain | Noise and notes |
|---|---|---|---|---|---|---|
| `repeat_consistency` | Mean Jaccard of section-relative note beats between equal-length sections of one repeat cluster | stage 6, `metrics.py` | ↑ | S: our structure's clusters, true ones only under `--oracle structure` | W, I, P × T; pooled | ✓ thin repeats (0.84 → 0.53). **Wrong** under loop (0.84 → 1.0). Null in 250 of 950 files (no repeat cluster) |
| `hold_repeat_consistency` | The same, on holds' (start, end) | `chartmetrics` | ↑ | S | per tier | ✓ one repeat's holds removed (1.0 → 0.0) |
| `pacing_corr` | Spearman correlation over sections of `intensity` against notes per second | `chartmetrics` | ↑ | S: our structure stage's intensity | W, I, P × T; pooled | ✓ thin loud sections (unit test). Track C calls it descriptive. Median 0.83 |
| `layer_purity` | Share of each 4-bar phrase's notes on its most common stem | `chartmetrics` | ~ | I | W, I, P × T; pooled | ✓ swap layers (unit test). Median 1.0 |
| `downbeat_coverage` | Share of bar lines in the chart's span that carry a note | `chartmetrics` | ↑ | S: our bar grid | W, I, P × T; pooled | ✓ drop downbeats (1.0 → 0.0). Median 0.91 |
| `supported_notes` | Share of notes whose event confidence is above the selector's threshold | stage 6 | ↑ | S | W, I, P × T; pooled | ✓ unsupported (0.81 → 0.11). Median 1.0 |
| `onset_support_*` | See 3.1. Catches notes in silence, in part | | | | | |
| `closeness.density_corr` | See 3.2. The only density-following key with an outside reference | | | | | |

The structure metrics (`structeval.py`, track R) score our sections, which `repeat_consistency`
and `pacing_corr` rest on. They say how far to trust those two keys:
- `boundary_{p,r,f}_{bar0,bar1,0.5s,3s}`;
- `repeat_pair_{p,r,f}`, `repeat_aligned_{p,r,f}`;
- `label_acc`, `peak_{p,r,f}`;
- `intensity_spearman`, `intensity_mae`;
- `n_sections_ratio`.

They run on tier_a_struct, tier_c_struct, SALAMI and Harmonix, with bootstrap intervals on their
headline keys. Medians over files: `repeat_aligned_f` 0.49, `intensity_spearman` 0.83.

### 3.6 Per instrument

**Split charts.**
- Code: `splitmetrics.py`, written by `split_bench.py` to `.split.json`.
- Keys are written as `summary[instrument][tier][key]` in those files; nothing goes into
  result files.
- Notes and truth events within 20 ms are one onset.
- A chart of instrument X is matched only against part X's truth.
- Grain: I × T. Drum-piece charts are left out (`group_by_instrument`).

| Key | Definition | Dir | Ref | Noise and notes |
|---|---|---|---|---|
| `precision_*`, `recall_*`, `f1_{5,10,20,50}ms`; `*_tight_*` | Against the part's own truth; tight: only truth timed to 3 ms | ↑ | X; L for loose sources | ✓ shift, jitter ±10/20/30 ms, drop (`tests/test_split.py`). Bootstrap in `split_bench.py` |
| `timing_bias_ms`, `timing_p50_ms`, `timing_p95_ms`, `timing_p99_ms` (`_tight`) | Pairs at 50 ms, bias removed | →0 / ↓ | X, L | ✓ shift +3 ms reads +3 ms; jitter widens p95 |
| `precision_pitched_{tol}` | Against every pitched part | ↑ | X, L | The gap to `precision_*` is notes given to the wrong instrument |
| `bleed_rate` | Unmatched onsets within 50 ms of another part's truth | ↓ | X, L | ✓ another part's chart. Needs a true-stems run as its floor |
| `presence_{precision,recall,f1}` | Over (song, part): charted against playing (≥ 16 truth onsets) | ↑ | X, L | Tested |
| `lane_contour_agreement`, `lane_reversal_rate`, `lane_repeat_agreement` | Pitched charts: successive matched single-note onsets; the lane moves as the pitch moves, moves the other way, or stays when the pitch repeats | ↑ / ↓ / ↑ | X, L (pitch) | ✓ random lanes |
| `drum_lane_accuracy` | Drum notes whose lane's class sounds at the matched onset | ↑ | X, L | ✓ random lanes (< 0.7) |
| `hold_precision` (no tolerance) | Holds at matched onsets whose truth note lasts at least half the hold | ↑ | X | ✓ every onset held |
| `hold_precision_*`, `hold_recall_*`, `sustain_coverage`, `hold_spill`, `hold_overlap`, `hold_time_share`, `n_holds`, `n_sustains` | Track C's hold metrics, against the part's own sustains | as 3.1 / 3.4 | X | Track C's hold corruptions (on the whole-song charts) |
| `split_bench.py gate` | Per instrument: p99 of tight timing on Tier A's clean cases | ↓ | X | Decision rule 1 |

**`m2m bench` also writes chart metrics for every split and piece chart** (keys
`<key>.<instrument>.<tier>` and `<key>.drums.<piece>.<tier>`). They include `note_precision_*`,
matched against *every* truth onset, not the part's or piece's own.

**Drum pieces.**
- Piece charts (`drums.kick.easy` ...) are scored only by the class-agnostic chartmetrics above.
- Event-level per-class F1 (`f1_10ms.kick`) scores the detector, not the piece chart.
- `drum_lane_accuracy` scores the kit chart's lanes.

**Crash holds.**
- Scored at the event level by `ring_bench.py`.
- At the chart level, `splitmetrics.hold_scores` (line 281) matches a drums chart's holds only
  to the bass stem's sustains, and `chartmetrics.sound_family` (line 236) puts every drum class
  in the bass family.
- BENCHMARK.md ("Split charts", `part_hold_*`) says a drums chart's cymbal holds match the drum
  part's crash holds, and its hi-hat holds the ringing open hi-hats.
- (inferred) Since the default put crash holds on the drums chart (`dcf64e9`), the drums
  `hold_precision_*` and `hold_spill` in split files count every crash hold as a miss.

**Vocals.**
- Note timing and F1 run on tier_b_vocal_construct and RWC-P (track V; the split keys above).
- Pitch lines: `scripts/g_pitch_eval.py` reports mir_eval's raw pitch and chroma accuracy,
  voicing recall and false alarm, overall accuracy and cents error. It runs on synthetic singing
  with exact F0, and on RWC-P stems against AIST F0 (L).
- Nothing compares them with a human pitched vocal chart. The Clone Hero reader reads
  `PART VOCALS`, with the pitch in `Note.sound`.

### 3.7 Cost and licence

| Key | Definition | Where | Dir | Noise and notes |
|---|---|---|---|---|
| `wall_s_per_audio_min` | Total wall time, plus reused stages' recorded compute time, over minutes of audio | `bench.py`, every bench | ↓ | Per run, no interval. With reused stages that recorded no time, a lower bound (the notes say so) |
| `peak_rss_mb` | Largest `ru_maxrss` of the bench process and of its largest waited-for child, over the whole run | `bench.py` | ↓ | Approximate (inferred): one maximum for the whole run, not per song or stage; concurrent children are not summed |
| `peak_vram_mb` | Always null (CPU) | | | |
| `download_mb` | 0 when no backend has weights, else null | | | Never measured |
| `license_class` | The most restrictive component | `profile_license_class` | permissive best | |
| `runs.jsonl` (track H) | Per song: `wall_s`, `stage_seconds`, reused stages | `scripts/track_h/run_items.py` | ↓ | No memory |

### 3.8 Diagnostics (not scores)

- Stage 6:
  - `residual_ms` (median, p95, p99 of \|sample − grid\|);
  - the share of off-grid events;
  - events by source, stem, class, timing source and snap divisor;
  - warnings, such as `supported_notes` under 0.8 and low tempo confidence.
- `sepeval`: `share_timed_by_mixture`, `share_detector_fallback`, `hybrid_agreement_ms_median`,
  per-stem SDR, and the determinism and shift test (`repeat`).
- Track B: `local_corr_share` (quality of the aligner behind `truth.aligned_midi`).
- Tier H:
  - per source: the measured lag, its CI and its MAD;
  - per song: `song_measured_lag_ms` (reported, never applied).
- Qualitative tools: `m2m chartplot` (HTML), `m2m audition` (click overlays), `m2m preview`
  (states its own sync accuracy).

## 4. Granularity

| Key group | Whole-song chart | Per instrument | Per drum piece | Per tier | Per-song rows saved |
|---|---|---|---|---|---|
| Tempo and sync | per song (not per chart) | – | – | – | yes (`.items.json`) |
| Event F1 and timing | the whole-song charts' events; per class | recall per stem only | per class (detector) | – | `f1_5/10/50ms`, bias, p95, p99 |
| `note_precision_*`, note timing | ✓ | ✓, against all truth | ✓, against all truth | ✓ | no |
| Split F1, timing, lanes, presence, bleed | – | ✓ | – (skipped) | ✓ | yes (counts per song) |
| Musicality keys (stage 6, chartmetrics) | ✓ | ✓ | ✓ | ✓ | no |
| Hold metrics (track C) | ✓ | ✓ (drums against bass only) | – | ✓ | no (split: yes) |
| Ends and crash (track E) | – | event level | per class and piece (event) | – | per variant |
| Closeness | ✓ (SM, osu!, BMS) | planned (Clone Hero) | not yet | per matched tier pair | per song (to be written) |
| Export checks and map stats | ✓ (one lane) | ✓ | ✓ | ✓ | per map in the manifest |
| Cost | per run | – | – | – | wall per item |

## 5. Noise

**Bootstrap intervals.** `metrics.bootstrap_ci` is a 95 % percentile bootstrap of the *mean* of
per-song values (2,000 draws, seed 0).
- `m2m bench`:
  - intervals for `offset_err_ms`, `bpm_abs_err` and `f1_10ms` only;
  - the `f1_10ms` interval is of the mean of per-song F1, while the point value is F1 pooled
    over songs, so the interval need not contain the point (inferred);
  - nothing for chart metrics. `.items.json` keeps tempo and event keys per song, but no chart
    metric, so chart-metric intervals cannot be derived from result files.
- `split_bench.py`:
  - keeps per-song counts, and the charts gzipped under `shared/cache/split/charts/`, so it can
    rescore;
  - `ci`, `compare`, `rank` and `parity` resample songs and recompute pooled values; draws are
    paired across variants in `compare` and `rank`;
  - intervals are printed, not stored.
- `structbench`: its headline keys. `sepeval`: `timing_p95_ms`, `f1_5ms`.
- `closeness.aggregate` and `closeness.paired`: per key, and paired differences.
- `m2m leaderboard` ranks on point values and shows no interval, though decision rule 3 needs
  one.

**Corruption checks (BENCHMARK.md: "a metric that does not react to its corruption is not
reported").**

| Metric | Corruption | Result | Where |
|---|---|---|---|
| `anchored_offset_ms` | shift 15/30/60 ms | ✓ exact | C.md table; `tests/test_selection.py` |
| `note_precision_*` | shift, loop | ✓ | as above |
| `onset_support_*` | shift, loop | ✓ | as above |
| `density_err` | loop | ✓ (the test asserts only that it moves) | as above |
| `downbeat_coverage`, `subset_consistency` | drop expert's downbeats | ✓ | as above |
| `repeat_consistency` | thin a repeat; loop | ✓; **wrong** (rises) | C.md |
| `supported_notes` | half unsupported | ✓ | as above |
| `layer_purity`, `pacing_corr` | swap layers; thin the loud sections | ✓ (unit tests) | as above |
| Hold keys (track C) | holds to taps, ends halved and doubled, drum taps held, cross-family, one repeat's holds removed | ✓ | C.md tables; `tests/test_selection.py` |
| Split keys | shift, jitter, drop, random lanes, every onset held, another part's chart | ✓ | `tests/test_split.py` |
| Closeness keys | – | ✗ none | – |
| Export checks | – | unit tests per check (counts, not scores) | `tests/test_beatmap.py` |

Also:
- Track C found the loop corruption only weakly detected on Tier A's loop-built songs.
- No corruption adds notes in silence, or empties a section while the music plays.

## 6. Gaps, per family

**Timing.**
- `part_hold_end_within_{5..100}ms` (BENCHMARK.md, "Split charts") is computed nowhere. Only
  `closeness` scores chart hold ends, and only against a human chart.
- Ends are scored at the event level (track E) and never on a chart's holds against truth.
- `m2m bench` cannot carry them.

**Closeness.**
1. Never run: no result file, no test, no corruption check.
2. `m2m bench` cannot score Tier H:
   - the schema has no tier H and no track H (diff 1, section 8);
   - Tier H index items have no `truth`.

   A scorer beside the bench is needed (the track H brief allows one).
3. No per-instrument closeness for Clone Hero yet:
   - parts;
   - drum pads, with the pro-drums cymbal flag against our pieces and crash holds;
   - `PART VOCALS` pitch.
4. `lane_contour_agreement` cannot run on whole-song charts (no lanes).
5. The brief asks for density correlation per section; the code uses 8 s windows.
6. The tier-matching functions exist, but no report compares matching by name with matching by
   density.

**Difficulty.**
- No strain or star estimate.
- No comparison with human levels (SM meter, BMS level, osu! difficulty, CH difficulty).
- No key for the tiers' spread and order:
  - notes per second per tier;
  - the ratios hard/normal and expert/hard;
  - a check that the tiers rise.

  `notes.<tier>` counts exist; track C's ratios came from an uncommitted replay.
- Peak density exists only in export manifests.

**Playability on a keyboard.**
- The whole-song chart needs a four-key lane assignment before chords, jacks, trills, minimum
  same-lane gaps and hand balance mean anything.
  - The assignment belongs in an exporter or a lane stage; lanes are not times, so it keeps
    invariant 2.
- The export checks are counts per map:
  - not pooled into a result;
  - no rate per minute of notes;
  - no interval.
- Nothing counts simultaneous held keys, or hand occupancy across lanes.

**Musicality and consistency.**
- Repeats are judged only against our own clusters. Missing:
  - against true clusters (tier_a_struct, Harmonix);
  - against human charts: do the human charts repeat where ours do?
- No loop penalty: nothing falls when a chart loops one bar.
- Density is not checked against loudness measured from the audio (independent of our
  structure stage). Only against our own section intensity, and against the human's density.
- Coverage: nothing measures the longest empty stretch while the music plays, or notes where the
  audio is near silent. `onset_support` catches the second only in part.

**Per instrument.**
- Drum-piece charts are not scored against their own piece's truth.
- Crash holds are not scored at the chart level against crash rings: the contract says so, the
  code does not (section 3.6).
- Vocal pitch lines and vocal notes are not compared with human pitched vocals (CH, RB).
- Guitar and bass lanes are compared only with MIDI pitch contour, never with human fret
  choices.

**Cost.**
- No wall time or memory per stage per song (only per run, plus `stage_seconds` in track H's
  runner).
- No peak memory per song.
- No interval.
- No separate cost for a selection-only replay, which is what the H search will run.

## 7. Redundant, broken or misleading keys

| # | Key | Problem | Suggestion |
|---|---|---|---|
| 1 | `ref_f1_25ms` | `null` in all 950 files that carry it. One 25 ms tolerance breaks invariant 6. Superseded by `closeness` | Drop it from BENCHMARK.md (diff 2) |
| 2 | `boundary_{p,r,f}_0.5s` | The key holds a dot. The schema says a dot separates `key.class`, so a generic parser reads key `boundary_f_0`, class `5s` (mine did) | Rename `_500ms` (code, track R) |
| 3 | `hold_precision` (split, no tolerance) beside `hold_precision_{tol}ms` | Two definitions in one summary: truth lasts half the hold; versus start and end matched | Rename the first, e.g. `hold_truth_long_share` |
| 4 | `lane_contour_agreement` | splitmetrics counts steps where the true pitch moves (repeats apart); closeness counts every successive pair, "same" included. One name, two definitions | Rename one, or adopt splitmetrics' rule in closeness |
| 5 | `timing_p50_ms` (split) and `timing_mad_ms` (events) | The same quantity under two names. Closeness's `offset_ms` and `pair_*` centre on the median; `timing_bias_ms` on the mean | One name; state the centre |
| 6 | `part_*@<instrument>.<tier>` | BENCHMARK.md's names. The code writes `f1_10ms` and others into `.split.json` summaries, never into result files | Make the contract say where and how they are written |
| 7 | Drums chart holds | Matched to bass sustains only; the contract says crash rings (section 3.6) | Fix in splitmetrics (track E or SPLIT) |
| 8 | `part_hold_end_within_*` | In the contract, computed nowhere | Implement, or drop from the contract |
| 9 | `length_recall`, `length_precision` | Contract names; track E writes `recall` and `precision` in its own files | Align the names |
| 10 | `osu.star_rating` | A number parsed from the difficulty name | Rename `version_number` |
| 11 | `subset_consistency`, `supported_notes`, `layer_purity` | Saturated at 1.0 (median) on today's selectors | Keep as checks (pass or fail), not scores |
| 12 | `density_err` | Our tier against our own ladder target: zero when the selector does what the ladder says, whatever the ladder says | A check, not a difficulty score |
| 13 | `repeat_consistency` | Rewards looping; judged against our own clusters | Pair it with a loop penalty, and score it against true clusters |
| 14 | `pacing_corr`, `downbeat_coverage` | Their reference is our own intensity and bar grid | Mark them self-referential on the scorecard |
| 15 | `onset_support`, `anchored_offset_ms` | Our own onset envelope, from the family the refiner snaps notes to, so refined notes score high by construction (inferred) | Intrinsic sanity checks, not quality scores |
| 16 | `f1_10ms` interval in `m2m bench` | The interval of the mean per-song F1 around the pooled F1 | Bootstrap the pooled value by resampling songs (as `split_bench.py` does) |
| 17 | `grid_hit_*` on Tier A | Tolerance-insensitive in 431 of 439 files | Fine as a gate; uninformative as a 5-vs-50 ms comparison there |
| 18 | `peak_rss_mb` | One process-wide maximum over a whole run | Measure per song and per stage |
| 19 | `split_bench.py` docstring | Says the schema has no track SPLIT; it has one | Fix the comment |

## 8. Proposed contract diffs (for the lead; not applied)

**Diff 1: Tier H results in the shared schema** (`bench/result.schema.json`).

```diff
-    "track": { "description": "T (tempo/sync), S (separation), E (events), R (structure), C (charts), P (whole-pipeline profile), SPLIT (per-instrument charts).", "enum": ["T", "S", "E", "R", "C", "P", "SPLIT"] },
+    "track": { "description": "T (tempo/sync), S (separation), E (events), R (structure), C (charts), P (whole-pipeline profile), SPLIT (per-instrument charts), H (closeness to human charts).", "enum": ["T", "S", "E", "R", "C", "P", "SPLIT", "H"] },
@@
-        "tier": { "enum": ["A", "B", "C"] },
+        "tier": { "description": "A synthetic, B real audio with exact or loose truth, C the human's songs, H human-made charts (docs/tracks/H.md).", "enum": ["A", "B", "C", "H"] },
```

**Diff 2: replace `ref_f1_25ms`** (`bench/BENCHMARK.md`, "Charts"). The closeness keys would get
their own section, which the scorecard plan defines.

```diff
-| `ref_f1_25ms` | Note-onset F-measure against a human chart of similar density, where one exists. |
+| `ref_{precision,recall,f1}_{5,10,20,50}ms` | Against a human chart of the same audio (Tier H), onsets matched one-to-one at each tolerance (`m2m.closeness`); per source and matched tier, mean over songs. |
```

The other contract issues (rows 6 to 9 in section 7) need a decision on which side changes,
contract or code, before a diff makes sense.

## 9. Usable as they stand

These keys could go on a scorecard without new code. Each needs only an interval wherever it
lacks one.
- **Timing:**
  - `timing_p95_ms` and `f1_{5,10,20,50}ms` (events);
  - `note_precision_{5,10,20,50}ms` and `note_timing_p95_ms` (chart notes);
  - `grid_err_t_ms_p95` (tempo);
  - the split timing keys.
- **Holds:** `hold_precision_*`, `hold_recall_*`, `hold_spill` (whole-song), and track E's
  crash keys.
- **Per instrument:** split F1, `presence_f1`, `drum_lane_accuracy`, `lane_contour_agreement`,
  `bleed_rate`.
- **Closeness:** every key in section 3.2, once it runs.
- **Checks (pass or fail, not scores):**
  - the export checks;
  - `subset_consistency` = 1;
  - `supported_notes` above 0.8;
  - `density_err` below a bound;
  - `downbeat_coverage`.
