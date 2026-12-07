# Track C: note selection, difficulty tiers and the end-to-end reference

Branch `track-c-selection-and-e2e`. Brief: `tracks/C-selection-and-e2e.md`.

<!-- SUMMARY -->

## What was built

| Piece | Where | What it does |
|---|---|---|
| `heuristic_v1` | `src/m2m/backends/select_heuristic.py` | The baseline selector the brief asks for (rule-based, MIT, no weights). |
| `hybrid_teacher` | `src/m2m/backends/select_hybrid.py` | Stretch variant: `heuristic_v1` plus Mapperatorinator's note choices as a prior over lattice slots. Times stay the lattice's. |
| Chart metrics, corruption checks, `m2m chartcheck` | `src/m2m/chartmetrics.py` | Note precision against true onsets, onset support, downbeat coverage, `ref_f1`; every chart metric run on injected corruptions. `m2m bench` reports all chart metrics per tier. |
| `.osu` importer | `src/m2m/osu.py` | osu! beatmaps (generated or human) into the canonical timebase: red lines to anchors, hit objects to samples, slider and spinner ends to durations. |
| `e2e_reference` | `src/m2m/backends/e2e_mapperatorinator.py`, `profiles/e2e_reference.yaml` | Mapperatorinator v32 run on the canonical audio, one star rating per tier; its timing points, hit objects and notes in the canonical format. |
| `m2m chartplot` | `src/m2m/chartplot.py` | HTML page per chart: the lattice (one row per stem and class) and every tier's notes over the onset envelope, one panel per section, with the phrase layer the selector followed. |
| `m2m audition` | `src/m2m/audition.py` (Phase 0) | Click overlay of one tier. Unchanged; used for the Tier C listening notes. |
| Profiles | `profiles/c_*.yaml`, `profiles/e2e_reference.yaml` | One per variant below. |
| Tests | `tests/test_selection.py`, `tests/test_osu.py` | Selector rules on a hand-built lattice, metric corruption checks, importer, the Mapperatorinator conversion with fixed `.osu` files. |
| Comparison script | `scripts/c_compare.py` | Per-tier chart metrics of several result files side by side. |

Nothing in `spec/`, `bench/BENCHMARK.md` or another stage changed. Shared files touched:
`src/m2m/bench.py` (seven added lines: track C's chart metrics per tier) and `src/m2m/cli.py`
(`chartcheck`, `chartplot`).

## `heuristic_v1`: how it works

The module docstring has the rules; in short:

1. **Eligible events:** `on_grid`, `timing_confidence >= 0.1`, `confidence >= min_confidence`.
   Sections labelled `silence` get no notes (track R: "silence" is measured).
2. **Slots:** events grouped by exact `beat`. A slot's score comes from its best event:
   instrument weight (kick, snare, click 1.0; vocals 0.9; melody notes 0.8; tom 0.75; bass
   0.6; generic onset 0.6; cymbal 0.5; hi-hat 0.3; bowed 0.25; pad 0.2), strength,
   confidence, timing confidence, metric weight (bar line 1.0, beat 0.8, half 0.6, triplet
   0.5, quarter 0.45, finer 0.35) and novelty (a stem/class/pitch not heard in the last bar,
   or a note after a rest). Weights are placeholders, all in the backend's `defaults`.
3. **One layer per phrase:** phrases are 4-bar spans from each section's first bar line.
   The layer is the stem whose best K slots score highest, K being the hardest tier's
   budget for the phrase (a layer must sound good *and* be dense enough to carry it), kept
   from the previous phrase unless another beats it by 10%. Slots containing the layer get
   +0.25 and are represented by the layer's event.
4. **Pacing:** a tier's mean target is spread over phrases by duration times
   `0.35 + 0.65 * I`, I being the section's intensity rescaled within the song (divided by at
   least 0.3, because a flat master compresses intensity; track R). Phrases that cannot fill
   their share pass it on, each capped at 1.5 times its own.
5. **Tiers, hardest first:** greedy by score per phrase, under the budget and the tier's
   finest subdivision (grid denominator at most `max_divisor`, consecutive notes at least
   1/`max_divisor` beat apart). Each easier tier is chosen the same way from the notes of the
   tier above, so it is a strict subset.
6. **Repeats:** sections in one `repeat_cluster` with the same length and slots that line up
   (Jaccard of (position, stem, class) at least 0.5) share one layer per phrase and one score
   per section-relative position. Track R: copy bar k to bar k only when the bar counts
   match; clusters are reliable when the tempo map's bars and metre are right.
7. **Holds:** a note whose event is pitched or vocal and lasts at least one beat becomes a
   hold to the event's `end_beat`, unless that would overlap the tier's next note.

It writes `selection.json` beside `charts.json`: the layer, its competitors' salience,
budgets and note counts per phrase, and the repeat groups.

<!-- RESULTS -->
