# Track R: structure, repetition and intensity

Read `tracks/_COMMON.md` first.

## Goal

Fill `sections` in the chart format: bar-aligned boundaries, labels, repeat clusters
and an intensity value per section. The selector uses these to pace density and to
reuse patterns where the music repeats. No peer-reviewed chart generator consumes
structure yet, so this is the most open part of the design
(`research/notes/structure_segmentation.md`, section 6).

## Baseline to build first: `bars_selfsim`

Label-free and licence-free.

1. Bar-synchronous features from the tempo map (chroma, timbre, per-stem energy,
   onset density).
2. Bar-level self-similarity; find repeated runs of bars; assign `repeat_cluster`.
3. Boundaries only on bar lines, preferring 4, 8 and 16-bar multiples.
4. `intensity` from stem energy and onset density, normalised within the song.
5. Simple labels from position and intensity (`intro`, `outro`, high-intensity
   repeated cluster as `chorus` or `drop`); mark `label_source` as heuristic.

## Challengers

| Variant | Idea |
|---|---|
| `songformer+snap` | SongFormer labels and boundaries, snapped to the nearest bar line. Needs Python 3.10 and MuQ and MusicFM weights; MuQ weights are non-commercial. Its pop labels scored 0.148 accuracy zero-shot on EDM in one study, so treat labels as a prior. |
| `allin1` | All-In-One: beats, downbeats and sections together on demixed input. Useful as a cross-check on downbeats too. Optional. |
| `build_drop` | Detect build-ups and drops from stem energy (drums dropping out, risers) for electronic music. Optional. |

## Measurements

- Tier A: exact section and repeat ground truth; report boundary hit rate at bar
  resolution and repeat-cluster agreement.
- Tier C: no ground truth; produce a per-song text summary and an image of the
  self-similarity matrix with boundaries for the human to review.
- Sensitivity to tempo-map errors: repeat with a tempo map shifted by one beat and
  with the wrong metre.

## Deliverables

- Structure backends behind the stage interface.
- Result files and `docs/tracks/R.md`, including which labels are trustworthy enough
  to drive the selector and which are only display.
