# Whole-song chart accuracy

## The check on `seen_once`, fixed before its results are read (2026-12-23)

The candidate is `split_wide_pool` as committed here. The songs are the `seen_once` ones of
osu! (12), StepMania (33) and BMS (60). They were looked at once in H14 and tuned on by track C,
so this is a check on songs this work has not used, not a confirmatory run on fresh ones.

It passes when, against the default, paired by song:
- closeness F1 at 20 ms (density pairing) rises on BMS and on StepMania with a 95 % interval above
  zero, and does not fall on osu! (12 songs are too few to ask for more);
- no scorecard gate is lost, BMS keysound precision at 10 ms among them.
