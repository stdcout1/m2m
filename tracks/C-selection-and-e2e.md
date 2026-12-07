# Track C: note selection, difficulty tiers and the end-to-end reference

Read `tracks/_COMMON.md` first.

## Goal

Turn the lattice into `charts`: one selection of events per difficulty tier. Also
bring an end-to-end generator's output into the same format so the two architectures
can be compared on the same songs.

There is no game yet. Notes carry `lane: null`; tiers are generic. Density targets
below are placeholders the human will retune once a game exists.

## Baseline to build first: `heuristic_v1`

A rule-based selector. It stands in for a learned selector, which the research
recommends but which needs chart data in this project's own format.

1. Group events by grid position into slots. Score each slot: instrument weight
   (kick, snare, lead vocal, melody above pads and hats), `strength`, `confidence`,
   metric weight (downbeat above beat above off-beat), and novelty.
2. Follow one layer per phrase: pick the stem that carries the phrase and prefer its
   events, instead of mixing every instrument. Human charters follow a layer.
3. Build the hardest tier first under a density target that scales with section
   `intensity` and a maximum subdivision per tier.
4. Derive each easier tier by removing the lowest-scoring slots from the tier above,
   so easier charts are strict subsets of harder ones.
5. Reuse selections across sections in the same `repeat_cluster` when their events
   line up; vary only where the music varies.
6. Long pitched or vocal events become holds.
7. Only `on_grid` events with adequate `timing_confidence` are eligible by default.

Placeholder tiers:

| Tier | Level | Notes per second (mean target) | Finest subdivision |
|---|---|---|---|
| easy | 2 | 1.5 | half beat |
| normal | 4 | 3 | half beat |
| hard | 7 | 5 | quarter beat |
| expert | 9 | 7.5 | any |

## Challengers

| Variant | Idea |
|---|---|
| `e2e_reference` | Run Mapperatorinator (osu! generator, MIT weights, no published evaluation) on the same songs. Convert its `.osu` output to the canonical format: timing points become anchors, hit objects become events and notes. Benchmark it as a whole-pipeline profile. |
| `learned_selector` | A small model that scores lattice slots, trained on human charts aligned to lattices (osu! data is the only large corpus; check its terms). Stretch goal. |
| `hybrid_teacher` | Use the end-to-end generator's note choices as a prior over lattice slots, keeping lattice times. Stretch goal. |

## Tools the human needs, because there is no game

- `m2m audition`: render the canonical audio mixed with a click at every note of a
  chosen tier, so sync and selection can be judged by ear.
- A plot of the lattice and each tier's notes over the onset envelope, per section.

## Measurements

Chart metrics from `bench/BENCHMARK.md`, each validated against its injected
corruption before use. `ref_f1_25ms` against human charts on Tier C where the human
supplied them. For reference, two human charts of the same song agree at about 0.67 to
0.75 onset F-measure at 25 ms, so do not chase a score above that.

## Deliverables

- Selector backends behind the stage interface; the `.osu` importer; the audition
  tool.
- Result files and `docs/tracks/C.md`.
