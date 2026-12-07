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

## Chart metrics and their corruption checks

`m2m bench` adds these per tier (`<metric>.<tier>`) and pooled over tiers; `m2m chartcheck
CHART --truth T` prints the corruption table for one chart.

| Metric | Meaning | Needs truth |
|---|---|---|
| `note_precision_{5,10,20,50}ms` | Share of notes within the tolerance of a true onset (one-to-one, `metrics._match`). | yes |
| `note_timing_bias_ms`, `note_timing_p95_ms` | Signed mean and 95th percentile of the matched notes' error at 50 ms. | yes |
| `onset_support_{10,20}ms` | Mean over notes of the onset envelope's maximum within the tolerance, divided by the song's 99th percentile, clipped at 1. | no |
| `downbeat_coverage` | Share of bar lines inside the chart's span that carry a note. | no |
| `layer_purity` | Share of each 4-bar phrase's notes on its most common stem, pooled over notes. Descriptive: says whether a chart follows one layer at a time. | no |
| `pacing_corr` | Spearman correlation over sections between `intensity` and notes per second. Descriptive. | no |
| `subset_consistency` | Share of a tier's notes also in the next harder tier (BENCHMARK.md's `subset_of_next`). | no |
| stage 6's `density_err`, `supported_notes`, `repeat_consistency`, `anchored_offset_ms` | Unchanged; reported per tier. | no |
| `ref_f1_25ms` | Note-onset F at 25 ms against a human chart (`chartmetrics.ref_f1`). No Tier C human charts exist yet, so it stays `null`. | human chart |

Each metric must react to a corruption injected into a real chart (BENCHMARK.md's three plus
four of track C's). On `pop_long` with track E's events (`m2m chartcheck`, hardest tier
unless noted):

| Corruption | What moves |
|---|---|
| shift 15 / 30 / 60 ms | `anchored_offset_ms` reads +15.0 / +30.0 / +60.0 ms exactly (from -1.0); note precision drops to 0 at every tolerance below the shift; `onset_support_10ms` 0.77 to 0.21 at 15 ms. |
| loop one bar over the song | `note_precision_*` 0.78 to 0.43, `onset_support_10ms` 0.77 to 0.44, `density_err` 0.18 to 0.51, `supported_notes` 0.81 to 0.70. `repeat_consistency` *rises* (0.84 to 1.0): a looped chart is perfectly repetitive. |
| delete expert's downbeats | `downbeat_coverage` 1.0 to 0.0; the next easier tier's `subset_consistency` drops. |
| thin one section per repeat cluster | `repeat_consistency` 0.84 to 0.53 (easy 1.0 to 0.63). |
| mark half the notes' events unsupported | `supported_notes` 0.81 to 0.11 (easy 0.995 to 0.05). |
| move every other note to a co-located event of another stem | `layer_purity` falls (unit test). |
| thin every other note in the louder half of the sections | `pacing_corr` falls (unit test). |

The loop corruption is detected only where the music changes from bar to bar. On Tier A's
loop-built synthetic songs a looped bar still lands mostly on real onsets (easy precision
0.92 on `song_44`); on real songs it should be stronger, untested.

## Mapperatorinator: setup, licence, cost

- **Code:** github.com/OliBomby/Mapperatorinator, commit `d31a634`, MIT. Cloned to
  `shared/models/mapperatorinator`.
- **Weights:** huggingface.co/OliBomby/Mapperatorinator-v32, revision `74f2258`, MIT (model
  card). 219M parameters. Only the root model and the osu!standard (`gamemode=0`)
  fine-tune are downloaded: 1.7 GB in `shared/models/mapperatorinator-v32`, SHA-256s in the
  backend.
- **Backbone configs:** the model's config builds its Whisper backbone from
  `openai/whisper-small` (and, for its defaults, `openai/whisper-base`) on the Hub. Only
  their `config.json` files are needed (Apache-2.0, a few KB), pinned at `973afd2` and
  `e37978b` in `shared/models/hf_cache`; the backend points `HF_HUB_CACHE` there.
- **One upstream bug, worked around:** at `d31a634`, a local model directory with a
  `gamemode=0` subfolder resolves to `subfolder=None`, which transformers 4.57.3 (the
  pinned version) rejects. The Hub path upstream normally uses is not affected.
  `src/m2m/mapperatorinator_launch.py` runs `inference.py` unchanged except for turning
  that `None` into `""`.
- **Training data:** `project-riz/osu-beatmaps`, community osu! beatmaps. The weights' MIT
  licence covers our use of the model; whether a selector of ours may be *trained* on that
  data is a separate question (see open questions).
- **Environment:** `shared/envs/mapperatorinator`, 1.6 GB, Python 3.11, torch and torchaudio 2.10.0+cpu,
  transformers 4.57.3, `slider` at `ea28c48`, the repository's `requirements.txt` without
  its GUI packages (pywebview, pyqtwebengine, flask). wandb and tensorboard are needed at
  import time; the backend sets `WANDB_MODE=disabled`, `HF_HUB_OFFLINE=1`,
  `TRANSFORMERS_OFFLINE=1`, so a run makes no network calls. To rebuild:

  ```sh
  uv venv --python 3.11 shared/envs/mapperatorinator
  uv pip install --python shared/envs/mapperatorinator/bin/python \
      --index-url https://download.pytorch.org/whl/cpu torch==2.10.0 torchaudio==2.10.0
  uv pip install --python shared/envs/mapperatorinator/bin/python \
      -r <requirements.txt minus pywebview, pyqtwebengine, flask, torch_tb_profiler> \
      wandb==0.24.2 tensorboard==2.20.0
  ```
