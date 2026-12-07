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
