# Whole-song chart accuracy

## The check on `seen_once`, fixed before its results are read (2026-12-23)

The candidate is `split_wide_pool` as committed here. The songs are the `seen_once` ones of
osu! (12), StepMania (33) and BMS (60). They were looked at once in H14 and tuned on by track C,
so this is a check on songs this work has not used, not a confirmatory run on fresh ones.

It passes when, against the default, paired by song:
- closeness F1 at 20 ms (density pairing) rises on BMS and on StepMania with a 95 % interval above
  zero, and does not fall on osu! (12 songs are too few to ask for more);
- no scorecard gate is lost, BMS keysound precision at 10 ms among them.

### Result: passed

F1 at 20 ms, density pairing, default to `split_wide_pool` (commit `057db3e`):

| set | train | `seen_once` |
|---|---|---|
| BMS | 0.619 → 0.644 (+0.025 [+0.016, +0.033]), 51 songs | 0.655 → 0.678 (+0.023 [+0.016, +0.030]), 60 songs |
| StepMania | 0.574 → 0.608 (+0.034 [+0.025, +0.044]), 33 songs | 0.606 → 0.634 (+0.028 [+0.021, +0.037]), 33 songs |
| osu!mania 4K | 0.701 → 0.722 (+0.021 [+0.015, +0.028]), 60 songs | 0.760 → 0.773 (+0.014 [+0.007, +0.021]), 12 songs |

- No gate is lost. Flams and gap violations go to 0 in every set.
- BMS keysound precision at 10 ms: +0.001 [-0.001, +0.003] on train, -0.002 [-0.005, +0.001] on
  `seen_once`.
- osu!'s `tier_order_ok` on `seen_once` reads 0.417 → 0.250 (12 songs, interval [-0.417, 0.000]):
  two songs. On train's 60 songs it does not move.
- Clone Hero: all 660 part charts of the 40 train songs are the default's, note for note. Whole-song
  charts were not scored there.
- Easy is still too dense against human easy charts: 1.50 times on BMS train, 2.21 on StepMania
  train.

## Where the rest is lost

Shares of the human onsets on train at 20 ms (`scripts/accuracy/loss_budget.py`). The candidate
measured here allowed 9 ms of residual, not the final 6.

| | BMS | StepMania | osu! |
|---|---|---|---|
| matched, default → candidate | .607 → .642 | .632 → .695 | .629 → .665 |
| heard and eligible, not chosen | .258 | .181 | .142 |
| heard, not eligible | .035 | .049 | .059 |
| not heard | .053 | .068 | .116 |
| F1 of a perfect choice at the human's note count | .885 | .838 | .792 |
| F1 between adjacent human charts of a song | .755 | .645 | .853 |

Choice is the largest loss, timing the smallest: matches gained between 20 and 50 ms are 1 to 2 %
of the onsets.

## What did not help

All attempts are in `docs/accuracy/decision.tsv` (sweeps on the partial train cache have fewer
songs).
- **A fitted linear ranking** (logistic, fitted on BMS and StepMania, never osu!): over the same pool it
  adds at most +0.006, scored on songs left out of the fit, and ties on osu!. Its code was dropped.
- **More notes alone:** the default with targets 1.1 to 1.35 times higher gains nothing. The
  candidate with targets 0.85 times keeps +0.021 / +0.038 / +0.017 at 1.01 times the notes, so the
  gain is not density.
- **16th positions from the parts** (`mix_pool_divisors` 4): a little more closeness, but BMS
  keysound precision at 20 and 50 ms falls.
- **Phrase length, novelty, layer bonus, repeats, higher hard and expert targets:** little or
  nothing.

## Suggested metadata for ORBEAT

ORBEAT's rule (`docs/map-research.md` there): a new field must carry what the engine cannot
rebuild from the package, and must show a benefit before it leaves `ext`. Nothing below is
implemented or measured.

**Already exported, but ORBEAT's scripts do not read it:**
- `sections[].repeat_cluster`: give repeated choruses the same hazard motif.
- `timing_confidence` per note: put forced contacts only on notes whose time is sure.

**Better done in the engine:** `flight_phrases.gd` compares `strength` with fixed values (0.60,
0.70). Strength is relative to its stem, so a rank within the part and song would adapt to each
song. This needs no field.

**Worth a prototype under `ext`, in this order:**
1. `salience` per note (0 to 1): the selector's score as a rank within the song. It says which
   notes matter, where `strength` only says how loud. The score uses metric position, novelty and
   the phrase's lead, and is not in the package today.
2. `phrases[]` in `song.json`: `start_ms`, `end_ms`, `lead` (the part the selector follows). Uses:
   camera and sky focus, and encounters placed on phrase edges. Fallback: `sections[]`.
3. Per-part energy curves, like `energy` but per stem. They need the stems at export. Uses: sky
   layers that follow an instrument between its notes. Fallback: note strengths.

**Not suggested:** course geometry, hazard choices or judging windows (they belong to the game),
and a note's lowest tier (event ids across the maps already give it).
