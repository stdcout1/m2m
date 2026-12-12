# Track E analysis scripts

Each runs the pipeline on dataset items (oracle tempo and stems by default) in a temporary
work directory under `shared/cache/` and applies `m2m.metrics` matching. They complement the
bench result files; the numbers they print are quoted in `docs/tracks/E.md`.

| Script | Question |
|---|---|
| `stem_timing.py PROFILE DATASET [VARIANT\|-] [N]` | Pitched notes per stem (class `note` is shared by bass and lead). `M2M_ITEM_FILTER=legato` selects items by id. |
| `conf_bins.py PROFILE DATASET VARIANT N` | Precision by `confidence` and `timing_confidence` bin, per class. |
| `neighbour.py PROFILE VARIANT N` | Tier B drums: raw versus refined error by distance to the nearest other candidate. |
| `refine_eval.py PROFILE DATASET N` | Per-class metrics for a profile (name or YAML path) on the first N items. |
| `long_notes.py --dataset D --work W --profile P [--variants V] --out F` | Version 2: sustained events (long notes) of a bench work directory against truth with durations: onsets, recall and precision, end errors (module docstring). `--chart C` summarises one chart without truth. |
| `hold_overlay.py OUT/chart.json [--min-beats 1]` | Version 2: the canonical audio with a click and a held tone for every event that carries a length, to judge long-note candidates by ear. |
| `ring_paired.py RESULT_DIR DATASET TAG [--base v031] [--new v040]` | Version 5: two `ring_bench.py` runs on one set, paired over songs: each metric's 95 % bootstrap interval of the difference (rule 3). |
