# Track C: note selection, difficulty tiers and the end-to-end reference

Branch `track-c-selection-and-e2e`. Brief: `tracks/C-selection-and-e2e.md`.

## Summary

- **Recommendation: `heuristic_v1` 1.1.0** (rule-based, MIT, no weights) as the selector, with its
  defaults (`grid` time basis, confidence floor 0.5). On true events (struct) it meets easy,
  normal and hard's densities within 1.2%, every tier is a strict subset of the next, and
  repeat consistency is 0.998, layer purity 1.0 and pacing correlation 0.97, against Phase 0's
  `density` selector's 0.903, 0.83 and 0.80. On detected events 97.6% of its notes (struct) are
  within 10 ms of a true onset and all of them are on supported events.
- **Its detected-event results use ineligible notes.** They ran on `adtof_bp_selrefine`, whose
  Basic Pitch notes track E has since found to fail the timing gate. The selector's rules
  hold on true events without them; the size of the confidence floor's gain, every precision
  number on detected events, holds and the whole-pipeline comparison depend on them ("What
  depends on the Basic Pitch notes"). Phase 2 reruns them on eligible events.
- **End-to-end reference: Mapperatorinator v32**, converted to the canonical format, bias
  -25.0 ms calibrated. On the true tempo map its notes are about as close to true onsets as
  `heuristic_v1`'s (struct, 0.979 against 0.976 at 10 ms). But its tiers are independent
  (27% to 37% of a tier's notes are in the next harder one), repeats are charted differently
  (0.46 struct), it reaches 2.8 notes per second at 6 stars against expert's 7.5, and it costs
  50 to 100 times the modular pipeline (10 to 20 times real time on CPU). Kept as the
  benchmark's `e2e_reference`, not a candidate.
- **Stretch variants:** `hybrid_teacher` (Mapperatorinator's notes as a prior over lattice
  slots) changes no metric by more than 0.007 except one, by 0.02; not recommended as it is.
  `learned_selector` not attempted.
- **Failures:** no holds when drums lead the phrase; expert short of material; the loop
  corruption is weakly detected on loop-built songs.
- **Version 2, long notes:** `heuristic_v1` 1.2.0 plans holds; `replace` won on true events
  (next section). On track E's measured 808 lengths (step 2) no variant passes the predeclared
  rule: the 2-beat easy minimum lets almost no 808 hold in easy. The human's choice of easy
  minimum decides (1.5 beats holds every dotted-quarter 808); the renders are listed there.
- **Taps inside a long note (2026-12-10):** the human's "it should continue" is the default
  now (split_v1 0.7.0). An 808 holds through the kicks inside it in easy (whole-song
  `holds_kick808_absorb`). The drums chart holds it in every tier, on the kick lane from normal
  up. Both tie the charts of before on the ranking keys; trap gets back its 18 chorus holds, and
  Slakh drums hold recall at 50 ms rises from 0.11 to 0.68. Section "Version 2: taps inside a
  long note".
- **Version 3, the human's game design (2026-12-10):** the drum-piece charts make the drums
  chart and the instrument charts make the whole-song chart (split_v1 0.8.2, off by default).
  There are four rules for "significant": `layered`, `prominent`, `pulse_changes` and `melody`.
  A tier ladder gives every part easy at 1 note per second, expert every note and hard
  halfway between in ratio; whole-song long notes stop at the next note. All four pass the
  Tier A gates and every invariant. Where pitched notes are detected late (Slakh, B's rock
  renders) the derived chart is less tight than today's: `prominent` and `pulse_changes` cost
  least, `melody` most. The auditions wait for the human's ear. Section "Version 3".
- **Version 4, one whole-song rule (2026-12-11):** the human picked `pulse_changes` on user song 1,
  `layered` on RWC_P037 and "a mix of both" on user song 2. One rule, `pulse_lead`, matches
  all three. It plays kick, snare and crash under the leading part that is not drums, taking
  turns per phrase. In the three easy windows it is closest to the pick: 0.62 with
  `pulse_changes` on user song 1, 0.65 with `layered` on RWC_P037, and 0.38 and 0.65 with the two on
  user song 2, against 0.21 between them. Its timing cost lies between the two rules' on
  Slakh and rock, and at 5 ms it is highest on Tier A, where it plays the most pitched notes.
  The clips (`combined.flac`) wait for the human; the default is unchanged (profile
  `v4_pulse_lead`). Drum-piece charts are now charts of the file and every derived note carries
  `from` (split_v1 0.9.0, track G's items). Section "Version 4".
- **Version 5, crash and ride on separate lanes (2026-12-11):** option `ride_lane` (split_v1
  0.10.1, off by default; profile `split_ride_lane`) puts the ride on the hi-hat's lane, keeps
  the crash on the cymbal's, never holds a ride, and keeps the ride taps under a crash's hold.
  It reads track E's crash/ride names (E20, stubbed). On 25 rock renders with names from the
  truth, the option moves 527 expert rides to lane 2 and brings back 163 that crash holds had
  swallowed; on the "Long notes" lattice it brings back 293. Every crash hold stays, and
  same-lane overlap is 0 in every tier. Easy changes only lanes. The ride gets its own piece
  chart, `drums.ride.*` (spec diff `docs/tracks/C/ride-piece-contract.diff`), and `m2m.replay`
  replays a selection on a cached song. Section "Version 5". Since main `78c221c`, `split` sets
  `ride_lane` (the human, on track E's clip 3: "Yes, make it the default").
- **Version 6, the whole-song chart on 4 keys (2026-12-11):** option `keys` (split_v1 0.11.1,
  `m2m.keys`, off by default; profiles `split_keys_<rule>`) puts each whole-song tier on 4 keys,
  lanes only, by one of three rules. `contour` follows height across parts, `piece_melody` puts
  drums on their piece's lanes and the melody by contour, and `pattern` evens the hands and avoids
  jacks and anchors. A chord gives keys to other parts' sounds at one position: up to 2 keys in
  easy and normal, 3 in hard and expert. On 25 songs every chart is valid and lanes only, and
  track H's hard violations are 0. Lane-gap violations are 0 except 4 forced by one derived expert
  chart's own flams. The scheme `keys` needs a FORMAT.md row (diff
  `docs/tracks/C/keys-scheme-contract.diff`), and the game export carries it. One 4K clip per rule
  waits for the human. Section "Version 6".
- **Version 7, 4 keys by default (2026-12-11):** `split`, and so the default, puts the
  whole-song tiers on 4 keys with `pattern`, the human's choice; `split_one_lane` keeps the
  one-lane charts. A keys chord is one onset in every metric now. Before, its extra keys
  counted as false notes, and Tier A's note precision would have read 0.80 to 0.85 instead of
  1.0. Rule 1 holds: on `tier_a`, `tier_a_struct` and `tier_a_808` every key of the bench is
  identical to the one-lane charts'. The export, the preview and `m2m run`'s default output
  carry the 4 keys. Section "Version 7".
- **Version 7, flams in the part charts (2026-12-11):** split_v1 0.12 has an option
  `onset_gap_ms` (per part; off by default). A part's onsets within the gap become one: the
  others are left out or merged, and no time moves. `onset_gap_keep` picks which onset stays:
  the first, the most confident, or the nearest the grid. At 35 ms every part's flams go to 0
  in every tier, against up to 5.4 per 100 for guitar in `split`'s expert. Rule 1 holds.
  Under rule 2, `split_onset_gap35_confident`'s piano wins the Slakh test split with both stem
  kinds and never loses. No 35 ms variant passes guitar: 18% of Slakh's guitar truth onsets are
  strum notes 20 to 35 ms apart, and the gap makes each strum one onset. The default is
  unchanged. The drums' flams (14 to 28 per 100, mostly kit chords 1 to 5 ms apart) need a
  contract change, not this option. Section "Version 7", part 2.
- **Version 7, after the chord rule (2026-12-12):** under the coordinator's rule (a part's
  notes at one grid position are one chord) the drums have no flams, and the pitched parts
  keep some in expert only. Most of those pair a beat with a 1/48 or 1/64 note; read as a 16th
  or triplet cell, `split` is inside osu!'s band except for vocals. That reading is the
  coordinator's to decide. A gap that keeps one-position chords (split_v1 0.12.2) still loses
  Slakh's guitar, and passes piano as `confident` does. Every gap stays off. For 4 keys,
  `chord_share` and `max_keys` have no bound, but the named voices capped expert's chord share
  at a median of 0.29. `keys.voices: position` (0.12.3, off) lifts the ceiling to 0.53 or more
  on 24 of 25 songs. The conformance set has a `keys` golden package. Section "Version 7",
  part 3.
- **Version 8 (2026-12-12):** track H's four osu! clips (the default against H's winner) are in
  `shared/cache/ear_check/2026-12-12/osu_winner/`. Piano's onset gap is in `split`, and so the
  default (`split_no_onset_gap` keeps the parts of before). A denser whole-song pool is an
  option (split_v1 0.13.0, off): `mix_pool: parts` lets the parts' on-grid onsets join as taps
  on the grid time basis, on beats and 8ths by default (`mix_pool_divisors`); `mix_heuristic`
  sets the whole-song charts' own floor. Rule 1 holds on Tier A. On B's rock and the Slakh
  test split beats and 8ths add 9 and 21 % to expert, nearly all true onsets; 16ths add 22 and
  35 % at 77 and 88 %; finer levels add mostly false notes. On H's songs the pool grows 1.12
  to 1.35 times, short of the human density. Track H scores `split_mix_parts`,
  `split_mix_parts16` and `split_mix_floor03`. Section "Version 8".
- **Version 9 (2026-12-12):** track H's clips 5 to 7 (the winner against the winner with the
  denser pool) are in `shared/cache/ear_check/2026-12-12/osu_pool/`; the pool goes in only if
  the human approves them. H's osu! winner is in `split`, and so the default: whole-song tier
  targets 1.875 / 3.75 / 6.25 / 7.5, `pattern`'s chord shares 0.17 / 0.32 / 0.43 / 0.45,
  balance 2.4 and one_hand 1.2. `split_keys_v7` keeps the 4-key charts of before and
  `holds_kick808_absorb_osu` is the whole-song-only profile. Guitar and vocals take piano's
  35 ms onset gap, merging a position's second onset (split_v1 0.13.1:
  `onset_gap_same_position` per part); `split_onset_gap_piano` keeps the piano's gap alone.
  Rule 1 holds on Tier A: precision and timing unchanged, the easier tiers' density keys moved
  with their targets. `split_mix_parts16` sets `mix_pool_divisors` once. Section "Version 9".
- **Version 10 (2026-12-12; not merged, reverted):** the human approved clips 5 to 7 ("make it the default"):
  `split` sets `mix_pool: parts` (beats and 8ths) at every tier and equals H's `win_mix` chart
  for chart. `split_lattice_pool` keeps the pool of before and `split_mix_parts` is gone. The
  whole-song-only profile cannot pool the parts, so its charts are now sparser than the
  default's. Rule 1 holds on Tier A: no precision, timing, gate or part key moves beyond
  0.01 ms. Section "Version 10".
- **Version 11 (C28, 2026-12-12):** version 10 reverted; the pool's stray notes on BMS train
  songs are bass and vocal 8ths in a few songs (beats 7 of 1535 far), not low confidence or a
  tier. split_v1 0.13.2 takes `mix_pool_divisors` and `onset_gap_keep` per part; `split`'s
  vocals keep the first onset of a close group. The candidate for H's held-out second look is
  `split_mix_bass_beats` (win_mix with the bass on beats only): on every train song, BMS
  keysound precision +0.002 / +0.000 / +0.000 at 10 / 20 / 50 ms, closeness F1 at 50 ms
  +0.037 to +0.041, no gate lost; split's pool stays off. Section "Version 11".
- **Version 12 (C29, 2026-12-12):** clips 5 to 7 under the candidates. Neither adds an onset.
  `mix_b_beats` equals the heard `win_mix` in clip 6, drops 1 onset in clip 7 and 8 in clip 5
  (5 of them bass). `mix_bv_beats` drops 1 to 11 and moves about half of each window's onsets to
  other keys. Five candidate files are rendered beside the old ones. Section "Version 12".
- **Version 13 (C30, 2026-12-12):** part 1 put `mix_b_beats` into the default (`a1d22c4`).
  Part 2 restores clip 5's seconds 4 to 8 in a profile, `split_pool_sparse` (split_v1 0.14.0,
  heuristic_v1 1.5.0), not the default. It takes a bass's 8ths only where the bass plays few
  of them (0.1 per beat; hard and expert), lets an onset group the gap kept off the grid join
  through its on-grid onset, and floors easy and normal (0.9 / 0.8) where only parts play.
  Clip 5 has every heard onset again; clips 6 and 7 are as heard. On train it passes the BMS
  keysound gate in every tier, where `split` fails easy and normal. Closeness F1 at 50 ms
  rises by +0.0005 on the mean of the three sets (StepMania −0.0015), and no gate is lost.
  The musicality headline drops. Section "Version 13".
- **Version 14 (C31, 2026-12-13):** track H's confirmatory run lost no gate by its margin, so
  `split`, and so the default, takes `split_pool_sparse`'s pool (retired into `split`).
  `split_pool_bass_beats` keeps the pool of 2026-12-12. Rule 1 on Tier A is version 13's,
  unchanged after the rebase. Clips 5 to 7 replay as approved, sample for sample. Section
  "Version 14".
- **Version 15 (C32, 2026-12-16):** easy and normal's loud gaps. The candidate is
  `split_pool_fill` (split_v1 0.15.1, heuristic_v1 1.6.1, `00220e8`), not the default:
  - after the holds, easy and normal take the tier above's positions in stretches longer than
    1.0 s and 0.75 s;
  - a position only the parts offer joins only on a beat, at confidence 0.65, within 6 ms.

  On train and seen_once:
  - no gate is lost;
  - easy and normal's BMS keysound precision stays within 0.001 at 10 ms;
  - hard and expert are note for note the default's, and clips 5 to 7 are identical;
  - easy's longest loud gap falls 0.15 to 0.50 s, and osu!'s musicality gains +0.045 on train.

  On H14's songs it wins back a third of osu!'s loss and none of BMS's (normal's gaps; only
  stray notes fill them). Easy is denser. The human approved the clips by ear.

  **Pool A (2026-12-17): fail.** The confirmatory rule (`52cc3b8`) fails on one condition: BMS
  easy's keysound precision at 10 ms, −0.0032 [−0.0060, −0.0009], against a lower-bound limit
  of −0.005.
  - Identity holds on all 188 songs, no H13 gate is lost, and normal passes.
  - osu!'s musicality gains +0.045 [+0.035, +0.055].

  The decision goes back to the human. Section "Version 15", "Pool A: the confirmatory run".
- **Version 16 (C33, 2026-12-17):** a stricter fill, `split_pool_fill_lattice` (split_v1
  0.15.2, heuristic_v1 1.7.0, `1e17fdd`), in the default since 2026-12-18. It fills easy and
  normal's long stretches only at lattice (drum) positions, each with an event within 6 ms of
  its grid time. Pool A's losses came from positions only the parts offered.

  On train, seen_once and pool A:
  - BMS keysound precision at 10 ms is within 0.0003 of the default in easy and normal;
  - no gate is lost;
  - hard, expert and every part chart are the default's on all 437 songs;
  - osu!'s musicality gains +0.033, +0.007 and +0.034, against the old fill's +0.045;
  - easy's longest loud gap falls by 0.08 to 0.40 s.

  Its added notes are a subset of the approved clips', so no new clips are needed. The
  proposed pool B rule gates the per-tier point estimate at −0.001 and the lower bound at
  −0.003.

  **Pool B (2026-12-18): pass.** DECISIONS' rule (`6dc5ba2`) holds on every condition:
  - identity on all 186 songs;
  - no H13 gate lost;
  - BMS precision at 10 ms: easy +0.0002 [−0.0003, +0.0006], normal +0.0000 [+0.0000,
    +0.0000];
  - osu!'s musicality headline: +0.024 [+0.017, +0.032].

  So `split`, and so the default, takes its settings (2026-12-18). The default's charts change
  only in easy and normal, as screened, on all 623 songs, and `split_no_fill` keeps the charts
  of before. Section "Version 16", "Pool B: the confirmatory run" and "Into the default".
- **The human's song** is charted at 150 BPM (the human's answer) with `bars_selfsim` 0.4.1.
  Easy and normal hit their densities, hard and expert are short of eligible material, and
  only 59% of the 150 BPM bar lines carry an eligible event: the kick marks every other one.

## Version 16: a stricter fill, at lattice positions only (C33, 2026-12-17)

Brief: the coordinator's C33, after the human chose "opt-in, push, retry stricter". The goal:
- easy and normal's BMS keysound precision per tier within 0.001 of the default;
- hard and expert unchanged note for note;
- the musicality kept as far as that allows.

Tuned on train, seen_once and pool A. Pool A was read once, by C32's confirmatory run, and is
treated like seen_once here. Pool B was not read.

**Candidate: `split_pool_fill_lattice`** (split_v1 0.15.2, heuristic_v1 1.7.0, `1e17fdd`).
**Pool B's confirmatory run passes** on every condition (section "Pool B: the confirmatory
run"), so since 2026-12-18 its settings are in `split`, the default (section "Into the
default"). It is `split_pool_fill` with two more settings:
- `parts: false`: the fill takes only positions that hold a lattice event, the drums in
  practice. A position that only the parts offer never joins.
- `slot_residual_ms: 6`: one of the position's events must be measured within 6 ms of its grid
  time.

Without the two settings the code gives the charts of before: `split` (the default) and
`split_pool_fill` replay note for note as at `00220e8`.

On train, seen_once and pool A:
- **Stray notes:** BMS keysound precision at 10 ms, candidate minus default, is −0.0000 to
  +0.0003 in easy and −0.0001 to +0.0000 in normal. Every lower bound is at or above −0.0009.
- **Gates:** no gate is lost.
- **Hard and expert:** note for note the default's on all 437 songs, and so is every part chart.
- **Musicality:**
  - osu!'s headline gains +0.033, +0.007 and +0.034, against the old fill's +0.045, +0.007 and
    +0.045;
  - easy's longest loud gap falls by 0.08 to 0.40 s;
  - normal's falls by 0.00 to 0.03 s.
- **The proposed pool B rule** (below) passes on all three groups.
- **Clips:** its added notes are a subset of the approved fill's in clips 1 to 3, so no new
  clips are needed.

### Pool B: the confirmatory run (2026-12-18)

**Verdict: pass.** All four gated conditions of DECISIONS' rule (`6dc5ba2`) hold, so, as the rule
says, `split_pool_fill_lattice`'s settings go into `split`.

**The run, as fixed:**
- **Code:** `split_pool_fill_lattice` against `default` at `9d43364`, which differs from
  `1e17fdd` only in this file. The scorecards are stamped `9d43364`, none dirty.
- **Data:** pool B (BMS 69, osu! 77, StepMania 40), track F's full runs
  (`shared/cache/track_f/work_b_*`, `b214313`, `v3_layered`). Replays only; nothing was written
  there.
- **Identity:** read first, before any scorecard (scratch `c33b/ident_b.py`, 3 minutes).
- **Scorecard:** track H's `scorecard.py` on each set with `--split heldout --pool B --spec
  shared/results/C/search_specs/c33_candidate.json --no-parts --families
  timing,closeness,difficulty,playability,musicality --out shared/results/C/scorecard_pool_b`
  (17 minutes for the three sets).
- **Then:** `search_table.py confirm --margins scripts/track_h/margins_h13.json`, written to
  `shared/results/C/scorecard_pool_b/search/c33_candidate/confirm.md`. The per-tier rows were
  read to four places by scratch `c33/verdict33.py`.

| condition | candidate minus default (paired, 95 %) | verdict |
|---|---|---|
| 1. Identity: hard, expert and every part chart | 186 of 186 songs identical: 372 whole-song hard and expert charts, 2,592 part charts | pass |
| 2. H13's six gates, every set | none lost (table below) | pass |
| 3. BMS precision at 10 ms, easy: point ≥ −0.001, lower bound ≥ −0.003 | +0.0002 [−0.0003, +0.0006] | pass |
| 3. BMS precision at 10 ms, normal: point ≥ −0.001, lower bound ≥ −0.003 | +0.0000 [+0.0000, +0.0000] | pass |
| 4. osu! musicality headline: lower bound > 0 | +0.024 [+0.017, +0.032] | pass |
| 4. BMS musicality headline: lower bound ≥ −0.005 | +0.000 [+0.000, +0.000] | pass |
| 4. StepMania musicality headline: lower bound ≥ −0.005 | +0.000 [+0.000, +0.000] | pass |

**Identity:** the fill adds notes to easy on 147 of the 186 songs: BMS 375, osu! 663,
StepMania 241. Normal gains 31, 115 and 31 notes.

**Stray notes, per song** (BMS, 10 ms): in easy, 2 songs lose (−0.012 and −0.005), 17 gain
and 50 stay. In normal, none loses and 5 gain.

**Pool B, every measure** (default → candidate minus default):

| measure | BMS (69) | osu! (77) | StepMania (40) |
|---|---|---|---|
| closeness F1 5 ms | 0.521 → +0.000 [−0.000, +0.001] | 0.552 → +0.001 [+0.000, +0.001] | 0.673 → +0.000 [+0.000, +0.000] |
| closeness F1 10 ms | 0.604 → +0.000 [−0.000, +0.001] | 0.712 → +0.001 [+0.000, +0.001] | 0.689 → +0.000 [+0.000, +0.000] |
| closeness F1 20 ms | 0.656 → +0.000 [−0.000, +0.001] | 0.775 → +0.001 [+0.000, +0.001] | 0.691 → +0.000 [+0.000, +0.000] |
| closeness F1 50 ms | 0.673 → +0.000 [−0.000, +0.001] | 0.785 → +0.001 [+0.000, +0.001] | 0.701 → +0.000 [+0.000, +0.000] |
| musicality headline | 0.920 → +0.000 [+0.000, +0.000] | 0.687 → **+0.024 [+0.017, +0.032]** | 0.779 → +0.000 [+0.000, +0.000] |
| coverage_gap_s easy (s) | 2.05 → −0.19 [−0.26, −0.12] | 1.66 → −0.27 [−0.35, −0.20] | 1.72 → −0.17 [−0.26, −0.09] |
| coverage_gap_s normal (s) | 1.47 → −0.00 [−0.01, +0.00] | 0.99 → −0.02 [−0.05, −0.00] | 1.10 → −0.01 [−0.02, +0.00] |
| onset_rate easy (/s) | 1.72 → +0.08 [+0.06, +0.10] | 1.79 → +0.12 [+0.10, +0.14] | 1.76 → +0.09 [+0.06, +0.11] |
| onset_rate normal (/s) | 2.91 → +0.01 [+0.00, +0.01] | 3.19 → +0.02 [+0.01, +0.03] | 2.88 → +0.01 [+0.00, +0.02] |
| ladder_log_err | 0.379 → +0.000 [−0.002, +0.002] | 0.338 → −0.016 [−0.020, −0.012] | 0.425 → +0.000 [+0.000, +0.000] |
| difficulty headline | 0.957 → +0.000 [+0.000, +0.000] | 0.881 → +0.001 [+0.000, +0.001] | 0.875 → +0.000 [+0.000, +0.000] |
| tier_order_ok (gate, −0.1) | 0.928 → +0.000 [+0.000, +0.000] | 0.234 → +0.091 [+0.026, +0.156] | 0.850 → +0.000 [+0.000, +0.000] |
| flam_rate (gate, +0.1) | 0.251 → +0.000 [+0.000, +0.000] | 0.086 → +0.000 [+0.000, +0.000] | 0.097 → +0.000 [+0.000, +0.000] |
| gap_violations_per_min (gate, +0.25) | 1.181 → +0.000 [+0.000, +0.000] | 0.386 → +0.000 [+0.000, +0.000] | 0.463 → +0.000 [+0.000, +0.000] |
| hard_ok (gate, 0) | 1.000 → +0.000 [+0.000, +0.000] | 1.000 → +0.000 [+0.000, +0.000] | 1.000 → +0.000 [+0.000, +0.000] |
| keysound_timing_p95_ms (gate, +1) | 7.728 → −0.006 [−0.019, +0.002] | – | – |
| keysound_precision_5ms | 0.7918 → +0.0003 [−0.0001, +0.0009] | – | – |
| keysound_precision_10ms (gate, −0.005) | 0.9090 → +0.0000 [−0.0001, +0.0001] | – | – |
| keysound_precision_20ms | 0.9608 → +0.0000 [−0.0000, +0.0001] | – | – |
| keysound_precision_50ms | 0.9766 → +0.0000 [−0.0000, +0.0001] | – | – |

**BMS keysound precision per tier** (condition 3; hard and expert are identical):

| tier | 5 ms | 10 ms | 20 ms | 50 ms |
|---|---|---|---|---|
| easy | 0.8145 → +0.0013 [−0.0004, +0.0036] | 0.9319 → **+0.0002 [−0.0003, +0.0006]** | 0.9817 → +0.0002 [−0.0000, +0.0004] | 0.9871 → +0.0001 [−0.0002, +0.0003] |
| normal | 0.8125 → +0.0000 [+0.0000, +0.0000] | 0.9315 → **+0.0000 [+0.0000, +0.0000]** | 0.9802 → +0.0000 [+0.0000, +0.0000] | 0.9851 → +0.0000 [+0.0000, +0.0000] |

**`coverage_gap_s` per tier** (condition 5): hard and expert change by 0.000 on every set.

| set | tier | human band | default (s) | change (s) |
|---|---|---|---|---|
| BMS | easy | 0.56 to 2.51 | 2.05 | −0.19 [−0.26, −0.12] |
| BMS | normal | 0.37 to 1.59 | 1.47 | −0.00 [−0.01, +0.00] |
| osu! | easy | 0.33 to 0.66 | 1.66 | −0.27 [−0.35, −0.20] |
| osu! | normal | 0.23 to 0.50 | 0.99 | −0.02 [−0.05, −0.00] |
| StepMania | easy | none (no human easy) | 1.72 | −0.17 [−0.26, −0.09] |
| StepMania | normal | none (no human normal) | 1.10 | −0.01 [−0.02, +0.00] |

**Reported, not gated** (condition 5):
- **Ladder:** `ladder_log_err` moves toward the human charts on osu! (−0.016) and stays put on
  BMS and StepMania.
- **Easy's onset ratio to the human easy:** BMS 1.218 → +0.067 [+0.033, +0.115]; osu! 0.628 →
  +0.048 [+0.039, +0.058]. Normal's: BMS 0.973 → +0.002, osu! 0.738 → +0.005. StepMania has no
  human easy or normal.
- **Difficulty headline:** +0.000, +0.001 and +0.000.

**Against the tuning groups:** osu!'s musicality gain is smaller on pool B than on train and
pool A (+0.024 against +0.033 and +0.034), and larger than on seen_once (+0.007). Easy's
longest loud gap falls by 0.17 to 0.27 s, as on the tuning groups (0.08 to 0.40 s). Nothing was
tuned after pool B was opened.

### Into the default (2026-12-18)

As DECISIONS' rule says for a pass, `split`, and so the default, takes the candidate's settings.
There is no code change: split_v1 0.15.2 and heuristic_v1 1.7.0 are already in main's code,
and the change is in the profiles alone.
- **`split`** takes `mix_pool_fill` with the candidate's block. The block reads `easy:
  {gap_s: 1.0, ..., parts: false, slot_residual_ms: 6}` and `normal: {gap_s: 0.75, ...}`.
- **`split_no_fill`** (BENCHMARK.md rule 4) is `split` without it: the charts of 2026-12-13 to
  2026-12-18.
- **The profiles that repeat `split`'s block and track its pool** take the fill too. There are 16
  of them: `split_late_floor_off`, `split_ridden_taps`, `split_one_lane`,
  `split_keys_contour`, `split_keys_piece_melody`, `split_mix_parts16`, `split_mix_floor03`,
  `split_no_onset_gap` and the eight `split_onset_gap*` profiles. Each stays `split` with its
  own one change.
- **The profiles that keep an older pool** take neither the trim nor the fill:
  `split_mix_parts`, `split_pool_bass_beats`, `split_lattice_pool` and `split_keys_v7`.
- **`split_pool_fill`** keeps C32's first fill, positions only the parts offer included.
- **`split_pool_fill_lattice`** is gone: it is `split` now.

The tests pin all this, in `tests/test_mix_pool.py`, `test_split.py`, `test_keys.py`,
`test_derive.py` and `test_onset_gap.py`. The comments in `split.yaml`, `default.yaml`,
`split_pool_fill.yaml` and `handoff.md` say it.

**Rebased onto main** (`caa7273`) with no conflict. Main had gained docs only (F.md, DECISIONS).
The commits got new names, and their code is the same (`git diff 1e17fdd 02db5fd -- src
profiles tests scripts spec` is empty):

| before the rebase | after |
|---|---|
| `1e17fdd` (the candidate, frozen; DECISIONS `6dc5ba2` names it) | `02db5fd` |
| `9d43364` (pool B's scorecards are stamped with it) | `3488a39` |
| `06fb340` (the verdict) | `03cb423` |

**The default's charts change only in easy and normal, as screened.** I took chart hashes before
the change, at the frozen code, and after it, on main's code (scratch `c33b/snap.py`,
`c33b/cmp.py`). They cover all 623 songs (train, seen_once, pool A, pool B) and 10,928 charts per
profile: whole-song tiers and every part and piece chart.

| group | songs | charts | new default = the screened candidate | `split_no_fill` = the old default | default changed outside whole-song easy and normal | easy changed | normal changed |
|---|---|---|---|---|---|---|---|
| train | 144 | 2,532 | 144 | 144 | 0 | 107 | 27 |
| seen_once | 105 | 1,848 | 105 | 105 | 0 | 83 | 28 |
| pool A | 188 | 3,212 | 188 | 188 | 0 | 133 | 44 |
| pool B | 186 | 3,336 | 186 | 186 | 0 | 147 | 47 |
| all | 623 | 10,928 | 623 | 623 | 0 | 470 | 146 |

The new default gives every chart the candidate gave when screened and scored, on every song. A
song's easy or normal chart counts as changed if any note differs, lanes included, so these
counts can exceed those of songs that gain notes.

**Clips 5 to 7** (C30's) replay sample for sample as approved under the new default (scratch
`c33b/clips57_b.py`): positions, keys and chords, and the clicks-only files.

### Where pool A lost (the old fill)

I replayed the old fill, `split_pool_fill`, on every BMS song of the three groups (scratch
`c33/diag33.py`, `c33/miss33.py`). For each position it added to easy or normal, I measured the
distance to the nearest keysound attack.

| group | tier | added | within 10 ms | 10 to 50 ms: drums / parts only | over 50 ms: drums / parts only (with a vocal onset) |
|---|---|---|---|---|---|
| train + seen_once | easy | 831 | 771 (0.93) | 37 / 10 | 8 / 5 (0) |
| train + seen_once | normal | 143 | 132 (0.92) | 2 / 4 | 0 / 5 (0) |
| pool A | easy | 487 | 450 (0.92) | 6 / 12 | 1 / 18 (12) |
| pool A | normal | 121 | 98 (0.81) | 2 / 10 | 0 / 11 (8) |

On pool A, the positions only the parts offer hit a keysound within 10 ms in 208 of 238 (0.87)
in easy and 74 of 95 (0.78) in normal. The drum positions hit in 242 of 249 (0.97) and 24 of
26 (0.92).

- **The far misses are parts-only positions.** On pool A, 29 of 30 are, and 20 of those have a
  vocal onset among their events. They fall where the BMS chart starts no keysound within
  50 ms, inside long background samples.
- **Normal's misses on pool A are almost all parts-only:** 21 of its 23.
- **The near misses on train and seen_once are mostly drum positions:** 37 of 47 in easy, 10
  to 20 ms from the keysound. Of all 47 near misses, 32 have an event measured within 6 ms of
  its grid time. The detected onset is on the grid and the keysound is not, so a residual check
  removes few of them.
- **The three songs that carried half of easy's losses** (−0.052, −0.049 and −0.035 at 10 ms;
  48 % of the summed losses):
  - The first lost through parts-only positions (piano, piano with vocals) 0.3 to 2.6 s from
    any keysound.
  - The second lost through two bass-only positions, 21 and 55 ms off. Its easy chart has 23
    onsets, so two misses cost 0.049.
  - The third lost through drum positions on the grid whose keysounds are 13 to 18 ms away.

  With the candidate, these songs move by +0.0015, +0.0000 and −0.0272. The third song's drum
  positions stay: they are measured within 6 ms of their grid time, and only their keysounds
  are off. It is the candidate's one large loss on pool A. Its other losses are 2 songs in
  easy (−0.007 and −0.006) and 1 in normal (−0.006).

### The screens (replays)

For each variant, I replayed every song of the three groups (437; scratch `c33/screen33.py`,
`c33/sum33.py`). Every variant keeps hard and expert identical to the default on every song.
The screen's numbers equal the scorecard's for the candidate.

Each cell is the candidate minus the default, paired by song. The precision columns are BMS
keysound precision at 10 ms, given as train / seen_once / pool A. The last column is osu!'s
musicality headline on pool A.

| variant | what changes from the old fill | easy, precision | normal, precision | osu! musicality |
|---|---|---|---|---|
| `fill` | (the old fill, `split_pool_fill`) | +0.0003 / +0.0004 / **−0.0032** | −0.0001 / −0.0003 / **−0.0016** | +0.045 |
| `novox` | no part position held by vocals alone | +0.0003 / +0.0009 / **−0.0023** | −0.0001 / +0.0001 / **−0.0012** | +0.044 |
| `res6` | some event within 6 ms of the grid | +0.0005 / +0.0013 / **−0.0033** | −0.0001 / −0.0003 / **−0.0016** | +0.042 |
| `easy_only` | easy fills, normal does not | +0.0002 / +0.0007 / **−0.0013** | 0 / 0 / 0 | +0.039 |
| `easy_novox_res6` | the three above together | +0.0005 / +0.0014 / −0.0009 | 0 / 0 / 0 | +0.036 |
| `parts2` | a parts-only position needs two parts | +0.0000 / −0.0008 / −0.0006 | +0.0001 / −0.0000 / −0.0002 | +0.038 |
| `P2_res6` | `parts2` and `res6` | +0.0003 / +0.0002 / −0.0007 | +0.0001 / +0.0000 / −0.0002 | +0.034 |
| `L` | lattice positions only | +0.0000 / −0.0010 / +0.0002 | +0.0000 / −0.0001 / −0.0001 | +0.037 |
| **`L_res6`** | **`L` and `res6`: the candidate** | **+0.0003 / −0.0000 / +0.0001** | **+0.0000 / +0.0000 / −0.0001** | **+0.034** |
| `L_res4` | `L`, within 4 ms | +0.0002 / +0.0000 / +0.0001 | −0.0000 / +0.0000 / −0.0001 | +0.032 |
| `L_res2` | `L`, within 2 ms | +0.0004 / +0.0002 / +0.0002 | −0.0000 / +0.0000 / −0.0001 | +0.030 |
| `L_div1` | `L`, beats only | −0.0001 / +0.0005 / −0.0002 | +0.0000 / +0.0000 / −0.0000 | +0.031 |
| `L_easy` | `L`, easy only | −0.0001 / −0.0009 / +0.0000 | 0 / 0 / 0 | +0.035 |

Bold precision cells are outside the brief's 0.001.

**Why `L_res6`:**
- **Every fill that lets parts-only positions in loses on pool A.** Each is worse than −0.001
  in easy, or within it only at its point estimate: `easy_novox_res6` at −0.0009
  [−0.0027, +0.0005], `parts2` at −0.0006 [−0.0024, +0.0009], `P2_res6` at −0.0007
  [−0.0022, +0.0008]. `P2_res6` keeps the same musicality as the candidate, but its worst
  point estimate is −0.0007 against the candidate's −0.0001. With pool B the last fresh set,
  the margin decides.
- **Lattice positions alone (`L`)** leave seen_once's easy at −0.0010 [−0.0023, +0.0001], on
  the line. The 6 ms check drops 12 of its 261 added positions there and brings easy to −0.0000
  [−0.0006, +0.0006]. It costs 0.003 of osu!'s musicality on pool A.
- **Stricter versions** (4 ms, 2 ms, beats only) cost more musicality: +0.032, +0.030 and
  +0.031 on pool A. They gain no precision that the rule needs.
- **Easy alone** (`L_easy`) gives up normal's few additions and leaves seen_once at −0.0009.

### The candidate (`1e17fdd`)

The candidate adds two keys to `mix_pool_fill`, split_v1 rule 7, which passes them to
heuristic_v1's `part_fill`:
- `parts`, true by default. With `parts: false`, a position joins only if it holds a lattice
  event (one not from a part), as the tier's own rules take it.
- `slot_residual_ms`, none by default. A position joins only if one of its events, after the
  removals, is measured within that many ms of the position's grid time (`Slot.sample`). The
  check applies to lattice and parts-only positions alike.

Without the two keys the code is 0.15.1's. The profile `profiles/split_pool_fill_lattice.yaml`
is `split_pool_fill.yaml` with:

```yaml
mix_pool_fill:
  easy: {gap_s: 1.0, min_confidence: 0.65, max_residual_ms: 6, parts: false, slot_residual_ms: 6}
  normal: {gap_s: 0.75, min_confidence: 0.65, max_residual_ms: 6, parts: false, slot_residual_ms: 6}
```

`min_confidence` and `max_residual_ms` apply only to parts-only positions, so they do nothing
here. They are kept so that the block reads as the old fill's with the two keys added.

**Tests** (`tests/test_mix_pool.py`): with lattice positions only, hard and expert are
unchanged, and the added positions are exactly the old fill's added positions that are lattice
positions. A stretch with no drums stays empty. With every event measured 8 ms late, a 6 ms
residual adds nothing and a 10 ms one adds positions. The profile is `split` with its option,
and keeps step with `split` (`tests/test_onset_gap.py`).

### Checks

- **The code is the screened variant:** on all 437 songs, the committed profile's charts equal
  the screened variant's, 7,592 charts (scratch `c33/verify33.py`).
- **The charts of before:** `default` and `split_pool_fill`, replayed on 12 train songs (four
  per set), give all 368 charts note for note as at `00220e8`.
- **Identity, as the pool B rule reads it** (scratch `c33/ident33.py`, 11 minutes): on all 437
  songs, the candidate's hard and expert whole-song charts (874) and every part chart (5,844)
  equal the default's note for note. Easy gains 2,671 notes on 320 songs, and normal 263.
  - Two StepMania songs end with one note fewer in normal. Neither loses an onset: each gains
    one or two positions, and after them the lane pass splits a few later chords differently.
    Some 2-note chords become one note at the same time (scratch `c33/neg33.py`).
- **Tier A** (81 items, scratch `c33/tiera33.py`): hard and expert are identical on all 81.
  Easy or normal change on 53: easy gains 187 notes and normal 47.
- **Clips 5 to 7** (C30's) replay sample for sample as approved. The candidate does not change
  the default.

### Train, seen_once and pool A: the scorecards

I ran track H's scorecard at `1e17fdd`, none dirty. Train went to
`shared/results/C/scorecard`, seen_once to `scorecard_seen_once` (`--ids`) and pool A to
`scorecard_pool_a` (`--split heldout --pool A`, track F's `work_*`). Each used `--spec
shared/results/C/search_specs/c33_candidate.json --no-parts --families
timing,closeness,difficulty,playability,musicality`. The three groups took 60 minutes in all.

**Pool A, every measure** (default → candidate minus default; paired, 95 %):

| measure | BMS (70) | osu! (78) | StepMania (40) |
|---|---|---|---|
| closeness F1 5 ms | 0.556 → +0.000 [−0.001, +0.001] | 0.558 → +0.001 [−0.000, +0.001] | 0.622 → +0.000 [+0.000, +0.000] |
| closeness F1 10 ms | 0.614 → +0.000 [−0.001, +0.001] | 0.691 → +0.001 [−0.000, +0.001] | 0.663 → +0.000 [+0.000, +0.000] |
| closeness F1 20 ms | 0.651 → −0.000 [−0.001, +0.001] | 0.732 → +0.001 [−0.000, +0.001] | 0.677 → +0.000 [+0.000, +0.000] |
| closeness F1 50 ms | 0.666 → −0.000 [−0.001, +0.001] | 0.749 → +0.001 [−0.000, +0.001] | 0.688 → +0.000 [+0.000, +0.000] |
| musicality headline | 0.873 → +0.000 [+0.000, +0.001] | 0.656 → **+0.034 [+0.025, +0.043]** | 0.765 → +0.000 [+0.000, +0.000] |
| coverage_gap_s easy (s) | 2.18 → −0.18 [−0.26, −0.11] | 2.46 → −0.22 [−0.28, −0.16] | 2.00 → −0.12 [−0.20, −0.06] |
| coverage_gap_s normal (s) | 1.84 → −0.01 [−0.02, +0.00] | 1.77 → −0.01 [−0.02, −0.00] | 1.71 → −0.01 [−0.04, +0.00] |
| onset_rate easy (/s) | 1.72 → +0.06 [+0.04, +0.07] | 1.73 → +0.10 [+0.08, +0.13] | 1.75 → +0.09 [+0.06, +0.12] |
| onset_rate normal (/s) | 2.94 → +0.01 [+0.00, +0.01] | 2.97 → +0.01 [+0.01, +0.02] | 2.70 → +0.01 [+0.00, +0.01] |
| ladder_log_err | 0.339 → −0.000 [−0.002, +0.002] | 0.378 → −0.010 [−0.013, −0.006] | 0.424 → +0.000 [+0.000, +0.000] |
| difficulty headline | 0.949 → +0.000 [+0.000, +0.000] | 0.808 → +0.001 [+0.000, +0.001] | 0.940 → +0.000 [+0.000, +0.000] |
| tier_order_ok (gate, −0.1) | 0.843 → +0.000 [+0.000, +0.000] | 0.244 → +0.064 [+0.013, +0.128] | 0.875 → +0.000 [+0.000, +0.000] |
| flam_rate (gate, +0.1) | 0.273 → +0.000 [+0.000, +0.000] | 0.094 → +0.000 [+0.000, +0.000] | 0.102 → +0.000 [+0.000, +0.000] |
| gap_violations_per_min (gate, +0.25) | 1.143 → +0.000 [+0.000, +0.000] | 0.417 → +0.000 [+0.000, +0.000] | 0.369 → +0.000 [+0.000, +0.000] |
| hard_ok (gate, 0) | 1.000 → +0.000 [+0.000, +0.000] | 0.994 → +0.000 [+0.000, +0.000] | 1.000 → +0.000 [+0.000, +0.000] |
| keysound_timing_p95_ms (gate, +1) | 6.563 → −0.001 [−0.032, +0.038] | – | – |
| keysound_precision_5ms | 0.8238 → −0.0001 [−0.0007, +0.0002] | – | – |
| keysound_precision_10ms (gate, −0.005) | 0.8945 → +0.0000 [−0.0003, +0.0003] | – | – |
| keysound_precision_20ms | 0.9475 → +0.0001 [−0.0000, +0.0002] | – | – |
| keysound_precision_50ms | 0.9616 → +0.0000 [−0.0000, +0.0002] | – | – |

**BMS keysound precision per tier**, every group (hard and expert are identical):

| group | tier | 5 ms | 10 ms | 20 ms | 50 ms |
|---|---|---|---|---|---|
| train (51) | easy | 0.7827 → +0.0018 [+0.0005, +0.0031] | 0.9155 → +0.0003 [−0.0007, +0.0013] | 0.9841 → −0.0002 [−0.0006, +0.0001] | 0.9874 → −0.0002 [−0.0006, +0.0000] |
| train (51) | normal | 0.7899 → +0.0001 [−0.0001, +0.0004] | 0.9214 → +0.0000 [−0.0001, +0.0002] | 0.9824 → +0.0001 [+0.0000, +0.0002] | 0.9850 → +0.0001 [+0.0000, +0.0002] |
| seen_once (60) | easy | 0.8012 → +0.0003 [−0.0011, +0.0016] | 0.9354 → −0.0000 [−0.0006, +0.0006] | 0.9826 → +0.0001 [−0.0003, +0.0004] | 0.9948 → −0.0001 [−0.0004, +0.0001] |
| seen_once (60) | normal | 0.7981 → −0.0000 [−0.0002, +0.0000] | 0.9342 → +0.0000 [+0.0000, +0.0000] | 0.9790 → +0.0000 [+0.0000, +0.0000] | 0.9932 → +0.0000 [+0.0000, +0.0000] |
| pool A (70) | easy | 0.8399 → −0.0003 [−0.0021, +0.0010] | 0.9188 → +0.0001 [−0.0009, +0.0010] | 0.9703 → +0.0003 [−0.0001, +0.0008] | 0.9772 → +0.0002 [−0.0002, +0.0007] |
| pool A (70) | normal | 0.8446 → −0.0002 [−0.0007, +0.0000] | 0.9167 → −0.0001 [−0.0003, +0.0000] | 0.9671 → +0.0000 [+0.0000, +0.0000] | 0.9745 → +0.0000 [+0.0000, +0.0000] |

The old fill on pool A, for comparison: easy −0.0032 [−0.0060, −0.0009] and normal −0.0016
[−0.0027, −0.0006] at 10 ms.

**The added positions** (BMS, the candidate; `c33/diag33.py`). Each row gives how many hit a
keysound within 10 ms:

| group | easy | normal |
|---|---|---|
| train | 245 of 273 (0.90) | 9 of 10 |
| seen_once | 242 of 249 (0.97) | 20 of 20 |
| pool A | 244 of 250 (0.98) | 23 of 25 |

The old fill on pool A: 450 of 487 (0.92) and 98 of 121 (0.81). On train, easy's added
positions hit less often than easy's own onsets (0.90 against 0.91 pooled). The per-song mean
still gains (+0.0003), because the misses fall in songs with many onsets.

**Train and seen_once:** the same conditions as pool A.

| measure (candidate minus default) | train: BMS / osu! / StepMania | seen_once: BMS / osu! / StepMania |
|---|---|---|
| H13's six gates | none lost | none lost |
| musicality headline | −0.001 [−0.001, −0.000] / **+0.033 [+0.023, +0.045]** / −0.000 | +0.000 / **+0.007 [+0.001, +0.013]** / +0.000 |
| coverage_gap_s easy (s) | −0.16 / −0.21 / −0.08 | −0.14 / −0.23 / −0.40 |
| coverage_gap_s normal (s) | −0.00 / −0.01 / −0.01 | +0.00 / +0.00 / −0.03 |
| onset_rate easy (/s) | +0.09 / +0.09 / +0.07 | +0.07 / +0.10 / +0.17 |
| ladder_log_err | +0.005 / −0.007 / +0.012 | −0.000 / −0.010 / +0.000 |
| easy's onset ratio to the human easy | 1.359 → +0.088 / 0.673 → +0.035 / 2.048 → +0.093 | 0.998 → +0.035 / 0.548 → +0.034 / – |
| difficulty headline | +0.000 / +0.000 / −0.002 | +0.000 / +0.003 / +0.000 |
| closeness F1 at 10 ms | +0.000 / +0.000 / −0.001 | +0.000 / +0.001 / +0.000 |

Hard and expert's `coverage_gap_s` change by 0.000 everywhere. BMS's musicality loss on train,
−0.001 [−0.001, −0.000], is inside the rule's −0.005.

**What the stricter fill gives up** (pool A, the old fill → the candidate):
- osu!'s musicality headline: +0.045 → +0.034;
- easy's longest loud gap: −0.23 → −0.18 s (BMS), −0.67 → −0.22 s (osu!), −0.20 → −0.12 s
  (StepMania);
- normal's longest loud gap: −0.04 → −0.01 s, −0.24 → −0.01 s, −0.05 → −0.01 s;
- easy's onset rate: +0.11 → +0.06, +0.14 → +0.10, +0.11 → +0.09 a second.

Normal now barely fills. Its long stretches seldom hold a drum position the tier above has.

### Clips

The added notes are a subset of the approved fill's in each of clips 1 to 3, by replay at
`1e17fdd` (scratch `c33/clipcheck33_real.py`):

| clip | tier | approved fill adds: window / song | candidate adds: window / song | of them, the approved fill's |
|---|---|---|---|---|
| 1 (BMS) | easy | 5 / 11 | 0 / 0 | all (none added) |
| 2 (osu!) | easy | 7 / 21 | 7 / 21 | all: the same positions |
| 3 (osu!) | normal | 3 / 4 | 0 / 0 | all (none added) |

The default's notes are kept in all three. No new clips are needed. In clips 1 and 3 the
candidate is the default: their added notes were parts-only positions. Clip 2 is as approved.

### Proposed confirmatory rule (for the coordinator to fix in DECISIONS before pool B is cached)

**Candidate:** `split_pool_fill_lattice` as of `1e17fdd` (split_v1 0.15.2, heuristic_v1 1.7.0,
the profile), against `default` at the same commit. Nothing is tuned after pool B is opened. A
later commit on the branch changes only docs.

**Data:** pool B (BMS 69, osu! 77, StepMania 40), from track F's full runs in `work_b_*` once
they are cached. Replays only; nothing is written there.
1. **Identity first:** a replay of every pool B song, as `c33/ident33.py` does for the tuning
   groups, on `work_b_*`.
2. **Scorecard:** track H's scorecard on each set with `--split heldout --pool B --spec
   shared/results/C/search_specs/c33_candidate.json --no-parts --families
   timing,closeness,difficulty,playability,musicality`.
3. **Then:** `search_table.py confirm --margins scripts/track_h/margins_h13.json`, with the
   per-tier rows read as in `c33/verdict33.py`.

**Pass if all of the following hold:**
1. **Identity, read first.** On every pool B song, the candidate's hard and expert whole-song
   charts and every part chart equal the default's note for note. One difference fails.
2. **H13's six gates,** with their margins unchanged, on every set.
3. **Stray notes.** BMS `keysound_precision_10ms`, easy and normal each (the per-tier rows),
   paired by song:
   - the point estimate at or above −0.001, the brief's 0.001;
   - the paired 95 % interval's lower bound at or above −0.003.

   On the three tuning groups the candidate's point estimates are −0.0001 to +0.0003, and its
   lower bounds −0.0009 to +0.0000. The old fill on pool A (−0.0032 [−0.0060, −0.0009] in easy,
   −0.0016 [−0.0027, −0.0006] in normal) fails both parts.
4. **The musicality gain,** by the musicality headline, paired by song:
   - osu!: the lower bound above 0. On the tuning groups it was +0.023, +0.001 and +0.025.
   - BMS and StepMania: no loss, the lower bound at or above −0.005.
5. **Reported, not gated:**
   - the ladder (`ladder_log_err`, easy's and normal's onset ratios);
   - the difficulty headline;
   - `coverage_gap_s` per tier, with the human bands;
   - BMS precision per tier at 5, 20 and 50 ms.

A fail goes back to the human. There is no fresh set after pool B.

**What could fail it.** One song like pool A's third (drum positions on the grid, keysounds 13
to 18 ms away) moves easy's mean by about −0.0004 over 69 songs. Two such songs would bring the
point estimate near −0.001.

### Cost

**At run time:** by the scorecard's own replay time per song (`replay_s`, one run each), the
candidate took 456 s and the default 452 s over the 437 songs (+1 %). The new check is one
comparison per event of a position that would otherwise qualify. Memory is unchanged.

**This work:**
- replays only: the diagnosis, two screens of all 437 songs (about 35 and 30 minutes), the
  checks, and one round of scorecards (60 minutes).

### Open

- **Pool B is read now.** It was the last fresh set; another change to the charts needs a new
  one to confirm it.
- **Drum positions whose keysounds are off** pass the residual check. One pool A song loses
  0.027 in easy through them. No measured quantity in the lattice tells them apart; telling
  them apart would need the keysound's own attack, which only the BMS charts have.
- **Normal barely fills** (10 to 25 positions per group on BMS). Its floor-lengthened gaps stay
  open. Closing them needs the parts-only positions that missed on pool A.
- **Easy is denser:** on BMS and StepMania easy was already above the human easy, and the
  candidate takes it further (1.36 → 1.45 and 2.05 → 2.14 on train), less than the old fill.
- **Contract:** no diff to `spec/` or `bench/BENCHMARK.md`.

## Version 15: easy and normal fill their long stretches (C32, 2026-12-16)

Brief: `tracks/C-easy-normal.md`. Easy and normal's loud gaps, without bringing back stray
notes.

**Candidate: `split_pool_fill`** (split_v1 0.15.1, heuristic_v1 1.6.1). Commits:
- `5cd2b7f`: the option, `mix_pool_fill`;
- `00220e8`: the rule as frozen, and the profile.

It is not the default. **Pool A's confirmatory run fails** on one condition: BMS easy's
keysound precision at 10 ms (section "Pool A: the confirmatory run"). Under DECISIONS'
rule (`52cc3b8`), the decision goes back to the human.

What it does: after the holds, easy and normal take the tier above's positions in their long
stretches without a note. On train and seen_once:
- **Gates:** no gate is lost on any set.
- **Stray notes:** BMS keysound precision in easy and normal stays within 0.001 of the
  default at 10 ms, in both groups.
- **Hard and expert:** note for note the default's on every song.
- **Musicality:**
  - easy's longest loud gap falls by 0.15 to 0.50 s on every set;
  - the osu! musicality headline gains +0.045 on train and +0.007 on seen_once;
  - BMS and StepMania gain at most +0.002.

  Against the pool without the floors (`nofloor`, H14's comparison), on H14's own songs, it
  wins back a third of osu!'s musicality loss and none of BMS's. BMS's loss follows normal's
  gaps, and only the stray notes the floors keep out could fill them.
- **Cost:** easy is denser (+0.11 to +0.20 onsets a second). The ladder moves toward the human
  charts on osu!, away from them on BMS and StepMania.

Normal barely changes. Its floor-lengthened stretches seldom hold a confident, on-time part
onset.

### Pool A: the confirmatory run (2026-12-17)

**Verdict: fail.** Condition 3 fails. On BMS, easy's keysound precision at 10 ms falls by
0.0032. Its interval's lower bound is −0.0060, below the −0.005 limit. Conditions 1, 2 and 4
pass. As DECISIONS says (`52cc3b8`), the decision goes back to the human, and
`split_pool_fill` stays a profile, not the default.

**The run, as fixed:**
- **Code:** `split_pool_fill` against `default` at `434e448`. It differs from `00220e8` only in
  this file. The scorecards are stamped `434e448`, none dirty.
- **Data:** pool A (BMS 70, osu! 78, StepMania 40). Track F's full runs
  (`shared/cache/track_f/work_*`, `2b266c4`, `v3_layered`), replays only; nothing was written
  there.
- **Identity:** read first, before any scorecard (`c32/ident_a.py`).
- **Scorecard:** track H's `scorecard.py` on each set with `--split heldout --pool A --spec
  shared/results/C/search_specs/c32_candidate.json --no-parts --families
  timing,closeness,difficulty,playability,musicality --out shared/results/C/scorecard_pool_a`.
- **Then:** `search_table.py confirm --margins scripts/track_h/margins_h13.json`, written to
  `shared/results/C/scorecard_pool_a/search/c32_candidate/confirm.md`.
- **Cost:** 18 minutes for the three sets' scorecards; identity took under 3 minutes.

| condition | candidate minus default (paired, 95 %) | verdict |
|---|---|---|
| 1. Identity: hard, expert and every part chart | 188 of 188 songs identical: 376 whole-song hard and expert charts, 2,460 part charts | pass |
| 2. H13's six gates, every set | none lost (table below) | pass |
| 3. BMS precision at 10 ms, easy: lower bound ≥ −0.005 | −0.0032 [−0.0060, −0.0009] | **fail** |
| 3. BMS precision at 10 ms, normal: lower bound ≥ −0.005 | −0.0016 [−0.0027, −0.0006] | pass |
| 4. osu! musicality headline: lower bound > 0 | +0.045 [+0.035, +0.055] | pass |
| 4. BMS musicality headline: lower bound ≥ −0.005 | +0.002 [+0.000, +0.004] | pass |
| 4. StepMania musicality headline: lower bound ≥ −0.005 | +0.000 [+0.000, +0.000] | pass |

**Against the brief's 0.001:** both point estimates fall outside it: easy −0.0032 and normal
−0.0016. On train and seen_once both were inside it:
- easy +0.0003 and +0.0004;
- normal −0.0001 and −0.0003.

**Identity:** the fill adds notes to easy on 177 of the 188 songs: BMS 552, osu! 814,
StepMania 313. Normal gains 130, 191 and 70 notes.

**Pool A, every measure** (default → candidate minus default):

| measure | BMS (70) | osu! (78) | StepMania (40) |
|---|---|---|---|
| closeness F1 5 ms | 0.556 → +0.001 [−0.000, +0.003] | 0.558 → +0.000 [−0.001, +0.001] | 0.622 → +0.000 [+0.000, +0.000] |
| closeness F1 10 ms | 0.614 → +0.001 [−0.000, +0.003] | 0.691 → +0.001 [−0.001, +0.002] | 0.663 → +0.000 [+0.000, +0.000] |
| closeness F1 20 ms | 0.651 → +0.001 [−0.000, +0.002] | 0.732 → +0.000 [−0.001, +0.002] | 0.677 → +0.000 [+0.000, +0.000] |
| closeness F1 50 ms | 0.666 → +0.001 [−0.001, +0.002] | 0.749 → +0.001 [−0.001, +0.002] | 0.688 → +0.000 [+0.000, +0.000] |
| musicality headline | 0.873 → +0.002 [+0.000, +0.004] | 0.656 → **+0.045 [+0.035, +0.055]** | 0.765 → +0.000 [+0.000, +0.000] |
| coverage_gap_s easy (s) | 2.18 → −0.23 [−0.31, −0.15] | 2.46 → −0.67 [−1.15, −0.32] | 2.00 → −0.20 [−0.29, −0.12] |
| coverage_gap_s normal (s) | 1.84 → −0.04 [−0.07, −0.01] | 1.77 → −0.24 [−0.62, −0.03] | 1.71 → −0.05 [−0.10, −0.01] |
| onset_rate easy (/s) | 1.72 → +0.11 [+0.09, +0.13] | 1.73 → +0.14 [+0.12, +0.17] | 1.75 → +0.11 [+0.08, +0.14] |
| onset_rate normal (/s) | 2.94 → +0.03 [+0.02, +0.04] | 2.97 → +0.03 [+0.02, +0.04] | 2.70 → +0.02 [+0.01, +0.03] |
| ladder_log_err | 0.339 → +0.000 [−0.003, +0.004] | 0.378 → −0.018 [−0.023, −0.012] | 0.424 → +0.000 [+0.000, +0.000] |
| difficulty headline | 0.949 → +0.000 [+0.000, +0.001] | 0.808 → +0.001 [+0.000, +0.002] | 0.940 → +0.000 [+0.000, +0.000] |
| tier_order_ok (gate, −0.1) | 0.843 → +0.014 [+0.000, +0.043] | 0.244 → +0.090 [+0.038, +0.167] | 0.875 → +0.000 [+0.000, +0.000] |
| flam_rate (gate, +0.1) | 0.273 → +0.000 [+0.000, +0.000] | 0.094 → +0.000 [+0.000, +0.000] | 0.102 → +0.000 [+0.000, +0.000] |
| gap_violations_per_min (gate, +0.25) | 1.143 → +0.000 [+0.000, +0.000] | 0.417 → +0.000 [+0.000, +0.000] | 0.369 → +0.000 [+0.000, +0.000] |
| hard_ok (gate, 0) | 1.000 → +0.000 [+0.000, +0.000] | 0.994 → +0.000 [+0.000, +0.000] | 1.000 → +0.000 [+0.000, +0.000] |
| keysound_timing_p95_ms (gate, +1) | 6.563 → +0.058 [−0.014, +0.147] | – | – |
| keysound_precision_5ms | 0.8238 → −0.0012 [−0.0025, −0.0000] | – | – |
| keysound_precision_10ms (gate, −0.005) | 0.8945 → −0.0012 [−0.0021, −0.0004] | – | – |
| keysound_precision_20ms | 0.9475 → −0.0010 [−0.0021, −0.0002] | – | – |
| keysound_precision_50ms | 0.9616 → −0.0008 [−0.0017, −0.0001] | – | – |

**BMS keysound precision per tier** (condition 3; hard and expert are identical):

| tier | 5 ms | 10 ms | 20 ms | 50 ms |
|---|---|---|---|---|
| easy | 0.8399 → −0.0027 [−0.0065, +0.0010] | 0.9188 → **−0.0032 [−0.0060, −0.0009]** | 0.9703 → −0.0030 [−0.0061, −0.0006] | 0.9772 → −0.0021 [−0.0043, −0.0002] |
| normal | 0.8446 → −0.0021 [−0.0037, −0.0008] | 0.9167 → −0.0016 [−0.0027, −0.0006] | 0.9671 → −0.0011 [−0.0023, −0.0001] | 0.9745 → −0.0011 [−0.0024, −0.0002] |

**`coverage_gap_s` per tier** (condition 5): hard and expert change by 0.000 on every set.

| set | tier | human band | default (s) | change (s) |
|---|---|---|---|---|
| BMS | easy | 0.52 to 2.23 | 2.18 | −0.23 [−0.31, −0.15] |
| BMS | normal | 0.39 to 1.33 | 1.84 | −0.04 [−0.07, −0.01] |
| osu! | easy | 0.32 to 0.75 | 2.46 | −0.67 [−1.15, −0.32] |
| osu! | normal | 0.26 to 0.54 | 1.77 | −0.24 [−0.62, −0.03] |
| StepMania | easy | none (no human easy) | 2.00 | −0.20 [−0.29, −0.12] |
| StepMania | normal | none (no human normal) | 1.71 | −0.05 [−0.10, −0.01] |

**Reported, not gated** (condition 5):
- **Ladder:** `ladder_log_err` moves toward the human charts on osu! (−0.018) and stays put on
  BMS and StepMania.
- **Easy's onset ratio to the human easy:** BMS 1.081 → +0.105 [+0.064, +0.158]; osu! 0.613 →
  +0.062 [+0.050, +0.075]. StepMania has no human easy.
- **Difficulty headline:** +0.000, +0.001 and +0.000.

**Where the stray notes are** (BMS; `c32/added_prec.py`). Onset counts come from each song's
onset rate and length; this describes the result and changes no verdict.

| group (songs) | tier | songs that lose / gain / stay | onsets added | their precision at 10 ms | the default's |
|---|---|---|---|---|---|
| train (51) | easy | 5 / 15 / 31 | 374 (7.0 %) | 0.914 | 0.913 |
| seen_once (60) | easy | 12 / 15 / 33 | 424 (7.0 %) | 0.938 | 0.952 |
| pool A (70) | easy | 14 / 13 / 43 | 463 (6.4 %) | 0.920 | 0.930 |
| train (51) | normal | 3 / 11 / 37 | 43 (0.5 %) | 0.909 | 0.913 |
| seen_once (60) | normal | 7 / 19 / 34 | 93 (0.9 %) | 0.926 | 0.952 |
| pool A (70) | normal | 12 / 13 / 45 | 114 (0.9 %) | 0.799 | 0.937 |

- **Easy:** the added onsets are about as precise as easy's own on train, and 1 to 1.4 points
  less precise on seen_once and pool A. On pool A, three songs carry half of the summed loss
  (−0.035 to −0.052 each). The other songs lose little each.
- **Normal:** on pool A, one added onset in five misses a keysound by more than 10 ms. These
  are the stray notes the gate watches for. Normal passes only because they are 0.9 % of its
  onsets.
- On train and seen_once the per-tier intervals at 10 ms spanned zero, so the loss did not
  show before pool A.

**For the human.** Nothing was tuned after pool A was opened.
- **The gain holds on fresh songs:**
  - osu!'s musicality headline gains +0.045, as on train;
  - easy's longest loud gap falls 0.20 to 0.67 s on every set;
  - no gate is lost.
- **The price is a few stray notes on BMS:**
  - precision at 10 ms falls 0.3 points per song in easy and 0.2 in normal;
  - the whole chart falls 0.1 point (−0.0012), inside H13's −0.005 margin.
- **The choices:**
  - keep `split_pool_fill` as an opt-in profile (the default is unchanged with it in the
    code);
  - or take it into the default knowingly, at this cost;
  - or try a stricter fill. That would need a fresh set to confirm it, and pool B is the only
    one left.

**Rebased onto main** (`babfff5`) after the run, with no conflict. The commits got new names:

| before the rebase | after |
|---|---|
| `5cd2b7f` (the option) | `a212a12` |
| `00220e8` (frozen; DECISIONS `52cc3b8` names it) | `eb72f1b` |
| `d73d5e8` | `2ffee78` |
| `434e448` (the scorecards' stamp) | `155f7d0` |

The rebase changes no chart. On main's code, `default` and `split_pool_fill`, replayed on 12
train songs (four per set; track H's cached runs), give all 368 charts note for note as at
`00220e8` (`c32/rebase_dump.py`). The branch adds no name of the human's songs.

### Where the gaps come from (train and `seen_once`, replays)

For each song (249) and each tier, I replayed the default and the default without the floors
(`nofloor`, `mix_pool_tier_confidence: {}`). I then traced the stretch holding the most loud
time (`coverage_gap_s`) to its cause (scratch `c32/diag.py`).

The longest gap, in seconds of loud time, is shown as the default against `nofloor`. The
count is the number of songs whose gap the floors lengthen.

| set | group | easy | songs | normal | songs |
|---|---|---|---|---|---|
| BMS | train (51) | 1.99 vs 1.84 | 10 | 1.63 vs 1.53 | 11 |
| BMS | seen_once (60) | 2.64 vs 2.19 | 15 | 1.98 vs 1.86 | 11 |
| osu! | train (60) | 1.64 vs 1.51 | 12 | 1.19 vs 1.01 | 22 |
| osu! | seen_once (12) | 2.23 vs 1.79 | 4 | 1.72 vs 1.35 | 7 |
| StepMania | train (33) | 2.23 vs 2.05 | 5 | 1.88 vs 1.81 | 6 |
| StepMania | seen_once (33) | 1.71 vs 1.59 | 7 | 1.08 vs 0.95 | 9 |

Causes of the default's longest gap, as songs out of 249:

| tier | budget: the tier above has notes there | floor | empty pool | budget: only higher tiers have notes there |
|---|---|---|---|---|
| easy | 144 | 56 | 24 | 25 |
| normal | 105 | 73 | 66 | 5 |

- **Hard and expert's longest gaps are almost all an empty pool.** No selection closes them.
- **The floor's stretches** (53 in easy, 66 in normal):
  - they lie mid-song;
  - median length is 5.2 s in easy, 2.2 s in normal;
  - they have no lattice position on a beat or 8th in 48 of 53 (easy) and 65 of 66 (normal);
  - the parts offer a median of 2 beats there (easy) and 1 (normal);
  - those beats' confidence quartiles are 0.55 / 0.60 / 0.73 / 0.84 / 0.87 (easy) and
    0.52 / 0.57 / 0.66 / 0.75 / 0.78 (normal).

  These are the weak part onsets the floors keep out.

**What the candidate closes** (the replays; a 0.01 s tolerance):

| tier | longest gap shortened | of them, where the floors lengthened it | closed back to `nofloor` |
|---|---|---|---|
| easy | 141 of 249 | 24 of 52 | 12 |
| normal | 27 of 249 | 12 of 63 | 9 |

**Why the floors' gaps mostly stay open.** Of those not closed back (40 in easy, 54 in
normal), 7 and 19 hold no part beat at 0.65. In the others, the beats fail the 6 ms residual
or the tier above does not hold them: easy fills only from normal's positions. These two
causes were not counted apart.

### The rule (`00220e8`)

`mix_pool_fill: {tier: {gap_s, divisors, min_confidence, max_residual_ms}}` (split_v1 rule 7)
passes to heuristic_v1's `part_fill`.

**How it works:**
- It runs after the holds are planned, tier by tier, hardest first.
- A tier with a stretch longer than `gap_s` seconds takes a position the tier above holds
  there. A stretch runs from one note's start (or its hold's end) to the next note's start.
- The position is the best-ranked in the stretch's middle half, or, with none there, the one
  nearest its middle.
- It repeats, longest stretch first, until no stretch is longer than `gap_s` or none has a
  position left.

**Which positions qualify:**
- A lattice position qualifies as the tier's own rules take it.
- A position only the parts offer qualifies only if all three hold:
  - it is on a beat (`divisors` [1]);
  - it is at least `min_confidence` confident;
  - it is measured within `max_residual_ms` of its grid time.
- The tier's spacing holds.

**What it cannot change:**
- **Subsets:** every position is the tier above's, so the tiers stay subsets.
- **Other tiers:** the holds are planned before it, so no other tier changes. Easy's holds
  pin every tier's notes at their beats, so a change to easy before the holds can move hard
  and expert: dropping the floors did, in one BMS song.
- **Times:** no time is created or moved.

**The candidate's settings:**

| tier | `gap_s` | `min_confidence` | `max_residual_ms` |
|---|---|---|---|
| easy | 1.0 | 0.65 | 6 |
| normal | 0.75 | 0.65 | 6 |

**Why the filter.** The first fills took the parts' beats at any confidence, and lost BMS
precision on seen_once: easy and normal −0.004 to −0.006 at 10 ms. Those added notes matched
a keysound within 10 ms (seen_once / train):

| part-only beat | within 10 ms |
|---|---|
| confidence 0.5–0.6 | 0.35 / 0.71 |
| residual 9–13 ms | 0.48 / 0.79 |
| confidence ≥ 0.65 and residual < 6 ms | 0.88 / 0.97 |

**Why the middle half.** At `5cd2b7f` the fill took the stretch's best-ranked position
anywhere, and it could walk along one end. In one osu! easy chart it added four onsets in
0.85 s of a 2.4 s hole. Against that rule, the middle half closes the same gaps with:
- 7 to 10 % fewer added easy onsets;
- the fewest 8ths: 20 to 22 % of the added onsets, against 22 to 25 % for best-ranked
  anywhere and 27 to 31 % for nearest the middle.

### What I screened (replays, 249 songs; scratch `c32/screen.py`)

- **Unfiltered fills** (`gap_s` 1 to 2 s, beats or 8ths) lose BMS precision on seen_once.
- **The filtered fill** keeps it in both groups. Easy's `gap_s` of 1.0 is the choice:
  - 0.75 adds 1.8 times the notes for +0.008 more osu! musicality;
  - 2.0 gains only +0.008 on osu! train (scorecard).
- **Normal variants:**

  | normal variant | seen_once BMS normal, 10 ms | gain |
  |---|---|---|
  | 8ths | −0.0013 | |
  | confidence 0.55 | −0.0010 | |
  | residual 9 ms | −0.0003 | +0.002 osu! musicality |

  The 9 ms residual is left out for caution: precision falls as the residual grows (9 to
  13 ms: 0.48 / 0.79).

### The candidate on train (track H's scorecard, `--no-parts`)

`search_table.py confirm --margins scripts/track_h/margins_h13.json` on the result files in
`shared/results/C/scorecard/search/c32_candidate/` (spec `c32_candidate.json`, `00220e8`).
Each cell: the default's mean → the candidate minus the default, paired by song, 95 %
interval.

| measure | BMS (51) | osu! (60) | StepMania (33) |
|---|---|---|---|
| closeness F1 5 ms | 0.462 → +0.001 [-0.000, +0.003] | 0.452 → +0.000 [+0.000, +0.001] | 0.507 → +0.000 [-0.002, +0.003] |
| closeness F1 10 ms | 0.545 → +0.002 [-0.000, +0.003] | 0.620 → +0.000 [+0.000, +0.001] | 0.535 → +0.001 [-0.002, +0.003] |
| closeness F1 20 ms | 0.618 → +0.002 [-0.000, +0.003] | 0.699 → +0.000 [+0.000, +0.001] | 0.575 → +0.001 [-0.002, +0.003] |
| closeness F1 50 ms | 0.630 → +0.002 [-0.000, +0.003] | 0.719 → +0.000 [+0.000, +0.001] | 0.582 → +0.001 [-0.002, +0.003] |
| musicality headline | 0.871 → +0.002 [-0.001, +0.007] | 0.712 → +0.045 [+0.033, +0.057] | 0.852 → +0.001 [-0.000, +0.003] |
| coverage_gap_s easy (s) | 1.99 → -0.22 [-0.31, -0.14] | 1.64 → -0.31 [-0.43, -0.21] | 2.23 → -0.15 [-0.25, -0.07] |
| coverage_gap_s normal (s) | 1.63 → -0.02 [-0.05, -0.00] | 1.19 → -0.05 [-0.09, -0.02] | 1.88 → -0.01 [-0.03, +0.00] |
| onset_rate easy (/s) | 1.75 → +0.12 [+0.10, +0.15] | 1.74 → +0.12 [+0.10, +0.15] | 1.77 → +0.11 [+0.08, +0.14] |
| onset_rate normal (/s) | 2.88 → +0.01 [+0.01, +0.02] | 2.96 → +0.02 [+0.02, +0.03] | 2.94 → +0.02 [+0.01, +0.03] |
| ladder_log_err | 0.366 → +0.005 [+0.000, +0.010] | 0.466 → -0.011 [-0.016, -0.007] | 0.496 → +0.014 [+0.008, +0.021] |
| difficulty headline | 0.976 → -0.000 [-0.000, +0.000] | 0.895 → +0.000 [+0.000, +0.001] | 0.936 → -0.002 [-0.003, -0.001] |
| tier_order_ok (gate) | 0.843 → +0.000 [+0.000, +0.000] | 0.267 → +0.033 [+0.000, +0.083] | 0.879 → +0.000 [+0.000, +0.000] |
| flam_rate (gate) | 0.064 → +0.000 [+0.000, +0.000] | 0.050 → +0.000 [+0.000, +0.000] | 0.078 → +0.000 [+0.000, +0.000] |
| gap_violations_per_min (gate) | 0.279 → +0.000 [+0.000, +0.000] | 0.242 → +0.000 [+0.000, +0.000] | 0.250 → +0.000 [+0.000, +0.000] |
| hard_ok (gate) | 1.000 → +0.000 [+0.000, +0.000] | 1.000 → +0.000 [+0.000, +0.000] | 1.000 → +0.000 [+0.000, +0.000] |
| keysound_timing_p95_ms (gate) | 5.168 → +0.001 [-0.002, +0.006] | – | – |
| keysound_precision_5ms | 0.7854 → +0.0005 [+0.0000, +0.0009] | – | – |
| keysound_precision_10ms (gate) | 0.9116 → +0.0001 [-0.0003, +0.0005] | – | – |
| keysound_precision_20ms | 0.9708 → -0.0002 [-0.0005, +0.0001] | – | – |
| keysound_precision_50ms | 0.9774 → -0.0001 [-0.0003, +0.0001] | – | – |

**Gates lost:** none on any set, by H13's margins or by the plain interval.

### The candidate on `seen_once` (`--split heldout --ids`)

Result files are in `shared/results/C/scorecard_seen_once/search/c32_candidate/`. The id
files, `shared/results/C/search_specs/c32_seen_once_{bms,osu,sm}.txt`, hold exactly the
seen_once ids. Each result was checked to hold those ids and no pooled song.

| measure | BMS (60) | osu! (12) | StepMania (33) |
|---|---|---|---|
| closeness F1 5 ms | 0.531 → -0.001 [-0.003, +0.001] | 0.597 → +0.001 [+0.000, +0.003] | 0.522 → +0.000 [+0.000, +0.000] |
| closeness F1 10 ms | 0.614 → -0.001 [-0.003, +0.001] | 0.707 → +0.001 [+0.000, +0.003] | 0.569 → +0.000 [+0.000, +0.000] |
| closeness F1 20 ms | 0.655 → -0.001 [-0.003, +0.001] | 0.759 → +0.001 [+0.000, +0.003] | 0.605 → +0.000 [+0.000, +0.000] |
| closeness F1 50 ms | 0.676 → -0.001 [-0.003, +0.001] | 0.779 → +0.001 [+0.000, +0.003] | 0.630 → +0.000 [+0.000, +0.000] |
| musicality headline | 0.859 → +0.000 [+0.000, +0.001] | 0.595 → +0.007 [+0.002, +0.014] | 0.575 → +0.000 [+0.000, +0.000] |
| coverage_gap_s easy (s) | 2.64 → -0.29 [-0.47, -0.16] | 2.23 → -0.25 [-0.39, -0.11] | 1.71 → -0.50 [-0.65, -0.36] |
| coverage_gap_s normal (s) | 1.98 → -0.00 [-0.01, +0.00] | 1.72 → -0.02 [-0.06, +0.00] | 1.08 → -0.08 [-0.16, -0.02] |
| onset_rate easy (/s) | 1.70 → +0.12 [+0.10, +0.14] | 1.79 → +0.14 [+0.09, +0.18] | 1.78 → +0.20 [+0.17, +0.23] |
| onset_rate normal (/s) | 2.77 → +0.03 [+0.02, +0.03] | 3.03 → +0.02 [+0.01, +0.03] | 3.25 → +0.04 [+0.03, +0.05] |
| ladder_log_err | 0.456 → -0.002 [-0.007, +0.003] | 0.352 → -0.015 [-0.026, -0.005] | 0.766 → +0.000 [+0.000, +0.000] |
| difficulty headline | 0.967 → +0.000 [+0.000, +0.001] | 0.747 → +0.003 [+0.001, +0.005] | 0.899 → +0.000 [+0.000, +0.000] |
| tier_order_ok (gate) | 0.817 → +0.000 [+0.000, +0.000] | 0.333 → +0.167 [+0.000, +0.417] | 0.939 → +0.000 [+0.000, +0.000] |
| flam_rate (gate) | 0.189 → +0.000 [+0.000, +0.000] | 0.112 → +0.000 [+0.000, +0.000] | 0.167 → +0.000 [+0.000, +0.000] |
| gap_violations_per_min (gate) | 0.725 → +0.000 [+0.000, +0.000] | 0.604 → +0.000 [+0.000, +0.000] | 0.591 → +0.000 [+0.000, +0.000] |
| hard_ok (gate) | 1.000 → +0.000 [+0.000, +0.000] | 1.000 → +0.000 [+0.000, +0.000] | 1.000 → +0.000 [+0.000, +0.000] |
| keysound_timing_p95_ms (gate) | 8.854 → +0.023 [-0.025, +0.087] | – | – |
| keysound_precision_5ms | 0.7890 → +0.0002 [-0.0011, +0.0020] | – | – |
| keysound_precision_10ms (gate) | 0.9141 → +0.0000 [-0.0012, +0.0017] | – | – |
| keysound_precision_20ms | 0.9611 → -0.0005 [-0.0015, +0.0006] | – | – |
| keysound_precision_50ms | 0.9817 → -0.0003 [-0.0012, +0.0003] | – | – |

**Gates lost:** none on any set.

**Why the musicality headline moves little here.** It scores each tier against the human
charts of the same songs:
- StepMania's seen_once songs have no human easy or normal charts, so the headline cannot
  see those tiers.
- osu!'s human easy band is 0.34–0.53 s (12 songs), and our easy sits far above it (2.23 s).
- BMS's human easy band is 0.55–1.88 s.

With train's human bands (the screen's proxy), seen_once gains BMS +0.001, osu! +0.029 and
StepMania +0.004.

### How much of the floors' loss is back

The scorecard also ran on the default without the floors, `nofloor` (spec `c32_nofloor.json`,
same commit, same songs): the pool H14 compared the floors against. On seen_once, H14's own
songs, `nofloor` reproduces H14's losses exactly (BMS 0.010, osu! 0.022).

Each cell: the change from the default, paired by song, 95 % interval.

| set | group | measure | default | `nofloor` | candidate |
|---|---|---|---|---|---|
| BMS | train (51) | musicality headline | 0.871 | +0.008 [+0.002, +0.018] | +0.002 [-0.001, +0.007] |
| BMS | train (51) | coverage_gap_s easy | 1.99 | -0.15 [-0.30, -0.04] | -0.22 [-0.31, -0.14] |
| BMS | train (51) | coverage_gap_s normal | 1.63 | -0.09 [-0.21, -0.02] | -0.02 [-0.05, -0.00] |
| BMS | train (51) | keysound_precision_10ms easy | 0.9155 | -0.0015 [-0.0036, +0.0003] | +0.0003 [-0.0010, +0.0017] |
| BMS | train (51) | keysound_precision_10ms normal | 0.9214 | -0.0018 [-0.0037, -0.0004] | -0.0001 [-0.0007, +0.0005] |
| BMS | seen_once (60) | musicality headline | 0.859 | +0.010 [+0.002, +0.021] | +0.000 [+0.000, +0.001] |
| BMS | seen_once (60) | coverage_gap_s easy | 2.64 | -0.45 [-0.90, -0.13] | -0.29 [-0.47, -0.16] |
| BMS | seen_once (60) | coverage_gap_s normal | 1.98 | -0.11 [-0.25, -0.02] | -0.00 [-0.01, +0.00] |
| BMS | seen_once (60) | keysound_precision_10ms easy | 0.9354 | -0.0099 [-0.0189, -0.0027] | +0.0004 [-0.0031, +0.0059] |
| BMS | seen_once (60) | keysound_precision_10ms normal | 0.9342 | -0.0064 [-0.0120, -0.0018] | -0.0003 [-0.0018, +0.0010] |
| osu! | train (60) | musicality headline | 0.712 | +0.016 [+0.008, +0.026] | +0.045 [+0.033, +0.057] |
| osu! | train (60) | coverage_gap_s easy | 1.64 | -0.13 [-0.25, -0.03] | -0.31 [-0.43, -0.21] |
| osu! | train (60) | coverage_gap_s normal | 1.19 | -0.18 [-0.28, -0.10] | -0.05 [-0.09, -0.02] |
| osu! | seen_once (12) | musicality headline | 0.595 | +0.022 [+0.005, +0.041] | +0.007 [+0.002, +0.014] |
| osu! | seen_once (12) | coverage_gap_s easy | 2.23 | -0.43 [-1.08, +0.08] | -0.25 [-0.39, -0.11] |
| osu! | seen_once (12) | coverage_gap_s normal | 1.72 | -0.37 [-0.86, -0.07] | -0.02 [-0.06, +0.00] |
| StepMania | train (33) | musicality headline | 0.852 | +0.007 [+0.001, +0.017] | +0.001 [-0.000, +0.003] |
| StepMania | train (33) | coverage_gap_s easy | 2.23 | -0.18 [-0.40, -0.01] | -0.15 [-0.25, -0.07] |
| StepMania | train (33) | coverage_gap_s normal | 1.88 | -0.07 [-0.15, -0.02] | -0.01 [-0.03, +0.00] |
| StepMania | seen_once (33) | musicality headline | 0.575 | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] |
| StepMania | seen_once (33) | coverage_gap_s easy | 1.71 | -0.12 [-0.24, -0.01] | -0.50 [-0.65, -0.36] |
| StepMania | seen_once (33) | coverage_gap_s normal | 1.08 | -0.14 [-0.25, -0.04] | -0.08 [-0.16, -0.02] |

**Reading the table.**
- **BMS:** a quarter of the floors' musicality loss is back on train (+0.002 of 0.008,
  within noise), and none on seen_once.
  - BMS's loss follows normal's gaps, which the candidate barely touches (−0.02 and −0.00 s,
    against `nofloor`'s −0.09 and −0.11).
  - The floors' normal stretches hold only weak or late part onsets. `nofloor` pays for them
    with stray notes: 10 ms precision −0.010 in easy and −0.006 in normal on seen_once.
  - The candidate pays nothing.
- **osu!:** about a third of the loss is back on seen_once (+0.007 of 0.022), and
  on train the candidate gains more than `nofloor` (+0.045 against +0.016).
  `nofloor` also loses osu!'s `tier_order_ok` gate on train; the candidate loses none.
- **StepMania:** on train, +0.001 of `nofloor`'s +0.007. On seen_once the candidate shortens
  easy's gap more than `nofloor` (−0.50 s against −0.12 s), because it fills the budget's gaps
  as well as the floors'. The headline cannot see StepMania's seen_once easy and normal (no
  human charts there).

The rest of the musicality loss can only be had with the stray notes the floors keep out.
That trade is the human's to make.

### Easy and normal's BMS keysound precision per tier

Candidate minus default, paired by song, 95 % interval. The default's value is in brackets.

| tier | group | 5 ms | 10 ms | 20 ms | 50 ms |
|---|---|---|---|---|---|
| easy | train (51) | +0.0020 [+0.0005, +0.0035] (0.7827) | +0.0003 [-0.0010, +0.0017] (0.9155) | -0.0004 [-0.0011, +0.0000] (0.9841) | -0.0003 [-0.0008, +0.0000] (0.9874) |
| easy | seen_once (60) | +0.0006 [-0.0030, +0.0051] (0.8012) | +0.0004 [-0.0031, +0.0059] (0.9354) | -0.0007 [-0.0033, +0.0023] (0.9826) | -0.0006 [-0.0025, +0.0012] (0.9948) |
| normal | train (51) | -0.0000 [-0.0007, +0.0005] (0.7899) | -0.0001 [-0.0007, +0.0005] (0.9214) | -0.0002 [-0.0009, +0.0004] (0.9824) | -0.0001 [-0.0007, +0.0005] (0.9850) |
| normal | seen_once (60) | +0.0004 [-0.0017, +0.0028] (0.7981) | -0.0003 [-0.0018, +0.0010] (0.9342) | -0.0012 [-0.0029, +0.0001] (0.9790) | -0.0007 [-0.0022, +0.0001] (0.9932) |

The limit was 0.001. At 10 ms every point estimate is within it in both groups. So is every
other tolerance, except normal at 20 ms on seen_once (−0.0012, interval [−0.0029, +0.0001]).
Easy gains at 5 ms on train because the added part beats are within 6 ms of their grid time.

### Hard and expert unchanged

- **Every train and seen_once song (249):** replays show hard and expert note for note the
  default's (`c32/screen.py`, `hx_same`). In the scorecards, hard and expert's
  `coverage_gap_s`, `onset_rate` and keysound precision at 5/10/20/50 ms differ by exactly 0.
- **Tier A:** replays of C31's split bench work dirs show hard and expert identical on all
  81 items (76 `tier_a`, 5 `tier_a_808`). Easy and normal gain notes on 56
  (`c32/tiera.py`).
- **Approved clips 5 to 7:** each window under `split_pool_fill` was rendered with C31's
  code and settings (`c32/clips57.py`). The clicks match the approved files sample for
  sample:

  | clip | positions / keys / chords | approved file | clicks |
  |---|---|---|---|
  | 5 expert | 93 / 132 / 32 | `candidate_pool_sparse` | identical |
  | 6 expert | 77 / 113 / 28 | `winner_pool` | identical |
  | 7 hard | 70 / 91 / 18 | `winner_pool` | identical |

### The clips (train songs only)

**Location:** `shared/cache/ear_check/2026-12-16/easy_normal_fill/`; `clips.json` holds each
clip's numbers.

**What is in each clip's folder:**
- `default.flac` and `candidate.flac`: the music with clicks;
- `clicks_only_default.flac` and `clicks_only_candidate.flac`: the clicks alone.

**How they are rendered:**
- Each file is 24 s: an 8 s loud window played three times.
- Clicks are 35 ms bursts at −3 dBFS, panned by lane.
- The music sits 15 to 20 dB down, and each file peaks at −1 dBFS.
- Clicks clear the music by 11 to 17 dB (median per 35 ms frame).

The windows hold the most added onsets in loud blocks, at least 60 % loud (`c32/loudwin.py`;
`clip_windows.py --tiers easy,normal --against default` named the same songs). Times below are
seconds into each loop.

| clip | tier | onsets, default → candidate | added at | from |
|---|---|---|---|---|
| `1_bms_easy` | easy | 3 → 8 | 0.5, 1.79, 2.43, 5.01, 5.66 | guitar ×4, vocals |
| `2_osu_easy` | easy | 10 → 17 | 0.5, 1.87, 5.13, 6.5, 6.84, 7.18, 7.7 | drums (two with bass) |
| `3_osu_normal` | normal | 7 → 10 | 0.5, 2.5, 5.5 | bass (with guitar, vocals) |

What to listen for:
- **Clip 1:** the default leaves this guitar passage almost empty. Does each new click sit
  on a guitar or vocal attack you hear?
- **Clip 2:** the run of beats from 6.5 s, three beats at 175 BPM filled in a 1.03 s hole.
  Does it follow the drums, or is it too busy for easy?
- **Clip 3:** are there bass notes where the three new clicks fall?

Keys are assigned per chart, so some unchanged positions changed lane (3, 8 and 5 in the
window). Judge timing and density, not the pan.

### The human on the clips; clip 3 over the bass stem (2026-12-16)

The human approved by ear (DECISIONS, `dcb60ff`):
- clip 1: "Yes, on the music";
- clip 2: "Good for easy";
- overall: "Yes, go ahead".

On clip 3: "Some feel stray because you cant really tell the bass in this. Maybe when merged
this will be better."

**The bass-stem render** (scratch `c32/bass3.py`): `3_osu_normal/bass_default.flac` and
`3_osu_normal/bass_candidate.flac`.
- The same clicks as clip 3, over the song's cached bass stem alone (`bs_roformer_sw`,
  sample-aligned to the canonical audio).
- The bass sits at −18 dBFS window RMS (−2.9 dB of gain), and the file peaks at −1 dBFS.
- Clicks over bass are 1.6 dB at the median (broadband); the clicks are at 700 to 2000 Hz,
  above the bass.
- The clicks-only files are unchanged: re-rendered, they are identical sample for sample.
- `3_osu_normal/bass.json` holds the numbers.

**The three added positions against the bass stem.** Columns:
- *Joined through*: the event at the position that passes the fill's filter (confidence 0.65,
  within 6 ms of the grid).
- *Flux*: the nearest onset of the bass stem by `events.flux`'s detector at its defaults,
  with its calibrated bias (−16.0 ms) removed. It is independent of the bass part's events.
  The strength is relative to the stem's strongest onset in the song.
- *Bass event*: the bass part's own Basic Pitch onset.

| at (s in loop) | joined through | nearest bass onset, flux | strength | bass event (Basic Pitch) | bass level, 100 ms after vs before |
|---|---|---|---|---|---|
| 0.5 | guitar (0.75, −0.7 ms) | +10.5 ms | 0.21 | +6.5 ms, confidence 0.57 | +2.1 dB |
| 2.5 | bass (0.71, +5.0 ms) | +6.2 ms | 0.30 | +5.0 ms, confidence 0.71 | −0.4 dB |
| 5.5 | vocals (0.68, −3.2 ms) | +12.5 ms | 0.11 | +8.3 ms, confidence 0.76 | +27.5 dB |

- **Every added position has a bass onset 5 to 13 ms after the click,** by both detectors.
  Without the flux bias removed, the flux onsets would sit 3.5 to 9.8 ms before the click.
- **Two of the three are not bass-only:**
  - 0.5 s joined through a guitar onset within 0.7 ms of the click;
  - 5.5 s through a vocal onset within 3.2 ms, where the bass enters from silence (+27.5 dB).
- **2.5 s is the bass alone.** It is a note change with no rise in level (flux strength 0.30),
  the one most likely to sound stray in the full mix.
- **For reference,** the default's own bass onset in the window (3.75 s, with the drums) has a
  weaker flux onset (strength 0.05, 22 ms away).

### Proposed confirmatory rule (for the coordinator to fix in DECISIONS before pool A is read)

**Candidate:** `split_pool_fill` as of `00220e8` (split_v1 0.15.1, heuristic_v1 1.6.1, the
profile), against `default` at the same commit. Nothing is tuned after pool A is opened.

**Data:** pool A (BMS 70, osu! 78, StepMania 40), from track F's full runs once they are
cached.
- Track H's scorecard on each set with `--pool A --spec
  shared/results/C/search_specs/c32_candidate.json --no-parts --families
  timing,closeness,difficulty,playability,musicality`.
- Then `search_table.py confirm --margins scripts/track_h/margins_h13.json`.

**Pass if all of the following hold:**
1. **Identity, read first.** On every pool A song, the candidate's hard and expert
   whole-song charts and every part chart equal the default's note for note (a replay
   check). One difference fails.
2. **H13's six gates,** with their margins unchanged, on every set.
3. **Stray notes.** BMS `keysound_precision_10ms easy` and `keysound_precision_10ms normal`
   (the `confirm` table's per-tier rows) are gated: each paired interval's lower bound at or
   above −0.005, the whole-chart gate's margin.
   - The point estimates are reported against the brief's 0.001 but not gated. On 60
     seen_once songs, easy's interval at 10 ms spans [−0.0031, +0.0059], so a −0.001 bound
     would fail from noise alone.
4. **The musicality gain,** judged on osu! by the musicality headline, paired by song: the
   95 % interval's lower bound above 0. osu! is where H14 lost most, and its human charts
   have easy and normal: train +0.045 [+0.033, +0.057], seen_once +0.007 [+0.002, +0.014].
   - BMS and StepMania: no loss, the lower bound at or above −0.005. Their gains are within
     noise, and a set without human easy or normal charts cannot show one.
   - Reported: `coverage_gap_s` per tier with the human bands.
5. **Reported, not gated:** the ladder (`ladder_log_err`, easy's onset ratio) and the
   difficulty headline: the density this adds.

As DECISIONS says, the human judges the clips first.

### Cost

**At run time:**
- The selector is replays only, with no inference and no new stage.
- Selector time is 1.043 s against 1.037 s per audio minute (+0.6 %; 12 train songs, three
  runs each).
- Memory is unchanged.

**This work** (replays, about 4 h of wall time):
- seven screens of 249 songs, 10 to 20 minutes each, on 3 to 6 workers;
- three rounds of scorecards, 10 to 35 minutes per group.

**Pool A's run:** replays only, about 45 min for one variant on three sets.

### Open

- **The decision is the human's.** Pool A failed condition 3: BMS easy's stray notes. Pool A
  is now read for this rule; a revised fill would need pool B.
- **Easy is denser.** On BMS and StepMania, easy was already above the human easy (onset
  ratio 1.36 and 2.05), and the fill takes it further (1.47, 2.18). On osu! it comes closer
  (0.67 to 0.72). A fill that drops the
  tier's weakest note for each one it adds would keep the density; it was not tried.
- **Normal's floor gaps stay.** Closing them needs the weak or late part onsets the floors
  keep out.
- **Contract:** no diff to `spec/` or `bench/BENCHMARK.md`.

## Version 14: the trimmed pool is the default (C31, 2026-12-13)

Track H's confirmatory run on the fresh held-out songs (H14, `537968a`) lost no gate by its
margin on any set, so `split_pool_sparse` goes into the default by the fixed rule
(docs/DECISIONS.md, 2026-12-13). `f19e736`, rebased on `dcb561f`:
- **`split`, and so the default**, sets `mix_pool_divisors: [1, 2]`, `mix_pool_offbeat_max:
  {bass: 0.1}`, `mix_pool_offbeat_tiers: [hard, expert]`, `mix_pool_gap_grid: true` and
  `mix_pool_tier_confidence: {easy: 0.9, normal: 0.8}` (version 13).
- **`split_pool_bass_beats`** (rule 4) keeps the pool of 2026-12-12: the bass on beats, no
  floors (`mix_pool_divisors: {bass: [1], default: [1, 2]}`).
- **`split_pool_sparse` is retired** into `split`.
- **The profiles repeating split's block take the same settings.** `split_mix_parts16` keeps
  its other parts' 16ths over them, with the bass as `split`'s. `split_mix_parts` stays
  `win_mix`, and `split_lattice_pool` the lattice's pool.

**Rule 1 on Tier A, unchanged after the rebase** (scratch `v9/bench.sh`, `TASK=c31`):
- **New `split` against version 13's `split_pool_sparse` runs** (`49ac9b9`): every key
  identical on `tier_a`, `tier_a_struct` and `tier_a_808`.
- **`split_pool_bass_beats` against version 13's `split` runs** (`af4933c`): every key
  identical.
- **The new `split` against `split_pool_bass_beats`** is version 13's difference:
  - `tier_a` and `tier_a_808` are identical;
  - on `tier_a_struct` easy and normal lose 0.17 notes per item;
  - precision at 5, 10, 20 and 50 ms, the timing keys and every gate are unchanged, and no
    part chart moves.

  The 808 set fails its tempo gate under both (two items at half tempo), as before; its timing p99 (3.78 ms) passes (coordinator's correction).

**The clips replay as the human approved them** (scratch `c31/clips.py`). Each window under
the new `split` (and `default`), rendered with the same code and settings:

| clip | positions / keys / chords | approved file | clicks |
|---|---|---|---|
| 5 expert | 93 / 132 / 32 | `candidate_pool_sparse` | identical, sample for sample |
| 6 expert | 77 / 113 / 28 | `winner_pool` | identical, sample for sample |
| 7 hard | 70 / 91 / 18 | `winner_pool` | identical, sample for sample |

## Version 13: clip 5's seconds 4 to 8 back, the others kept (C30, 2026-12-12)

The human, on clip 5 under `mix_b_beats`: "yea seconds 4 - 8 have noticabbly less notes. Fix it
but dont comprimise the others."
- Part 1 (merged, `a1d22c4`) put `mix_b_beats` into the default.
- Part 2 is a candidate profile, `split_pool_sparse`. It goes into the default only after the
  human's ear and a look at fresh held-out songs.
- All tuning is on train songs (H's `splits.json` version 2: every song built so far).

### Part 1: the pool in the default (`5217969`, merged `a1d22c4`)

`split`, and so the default, sets `mix_pool: parts` with `mix_pool_divisors: {bass: [1],
default: [1, 2]}`. The charted parts' on-grid onsets join the whole-song pool at every tier,
the bass's on beats only (track H's `mix_b_beats`; the human: "All tiers now, trim later").
- `split_lattice_pool` keeps the lattice's pool.
- `split_mix_parts` is `win_mix`.
- `split_mix_bass_beats` is retired.

Rule 1 held on Tier A.

### What clip 5 lost (seconds 4 to 8 of the file)

The file's seconds 4 to 8 are song seconds 11.9 to 15.9, in the window's first pass (expert).
Against `win_mix` as heard there, the default has 26 of the 30 positions and adds none:
- **3 bass 8ths: the trim.** One is a position only the bass offers. The other two are drum
  8ths. Without the bass event their positions rank lower (the phrase's layer bonus was the
  bass's), and the tier's budget goes elsewhere.
- **1 guitar 8th: the guitar's onset gap** (`onset_gap_keep: confidence`). The group kept the
  guitar's off-grid onset 23 ms later on the same 8th (confidence 0.83 against 0.74). The
  whole-song pool takes on-grid events only, so the group never reached it.
- **The vocals keeping the first onset** change nothing in this stretch.
- **Re-keying:** 12 of the 26 shared positions are on other keys. The keys rule lays lanes over
  the whole chart, so a note removed anywhere can move its neighbours' keys.

### What separates the stray bass 8ths

On the 51 BMS train songs, with the bass's 8ths in the pool (`split_mix_parts`):
- **They are real onsets on the grid, not mis-gridded ones.** None of the 81 far ones has its
  raw or refined time within 50 ms of a keysound.
- **No per-event feature separates them.** Confidence, strength, the mix's spectral flux and a
  drum on the same beat do not.
- **Per song, the bass's density between beats does.** Chosen bass 8ths within 50 ms of a
  keysound, by the song's bass candidates between beats per beat:

  | bass 8ths per beat | songs | chosen 8ths | within 50 ms |
  |---|---|---|---|
  | 0.1 or less | 10 | 31 | 1.000 |
  | 0.1 to 0.2 | 4 | 21 | 0.857 |
  | 0.2 to 0.4 | 12 | 148 | 0.912 |
  | 0.4 to 0.6 | 6 | 66 | 0.894 |
  | over 0.6 | 6 | 146 | 0.801 |

  A bass playing most 8ths is a pulse the drums already carry. One playing few is
  syncopating, and its 8ths were the keysounds'. The clips' basses play 0.081 (clip 5),
  0.091 (clip 6) and 0.018 (clip 7) per beat. The song with most strays plays 0.93.
- **Caveat for the gate.** In that song most bass 8ths sit on drum positions (86 %), at a
  median spectral-flux rank of 0.95 in the mix. The far ones are likely audible onsets inside
  long BGM keysounds, which the truth gives one attack. The gate counts them false.
- **Easy and normal lose on positions only the parts offer** (no lattice event there). For
  those, the part's note confidence does predict precision: 0.966 / 0.988 / 0.990 at 10 / 20 /
  50 ms with confidence 0.9 or more, 0.82 / 0.86 / 0.88 under 0.6.

### The rule (split_v1 0.14.0, heuristic_v1 1.5.0: `af4933c`, `49ac9b9`)

Four rule 7 settings, off by default (without them the charts are 0.13.2's):
- **`mix_pool_offbeat_max`** (per part): a part with more candidates between beats than that
  share of the song's beats joins on beats alone. The report gives each test
  (`mix_pool.offbeat`).
- **`mix_pool_offbeat_tiers`**: the tiers that take a kept part's 8ths. The others set those
  events aside (heuristic_v1's `part_offbeat: false`). They skip a position that only those
  events offer, and rank a shared one by its other events.
- **`mix_pool_gap_grid`**: a rule-13 group kept off the grid joins the pool through its most
  confident on-grid member. That is an existing event at its own grid position: no time is
  created or moved.
- **`mix_pool_tier_confidence`** (per tier): a position only the parts offer is taken only when
  a part's event there has at least that confidence (heuristic_v1's `part_min_confidence`, on
  events marked `from_part`).

`split_pool_sparse` is `split` plus:
- `mix_pool_divisors: [1, 2]`;
- `mix_pool_offbeat_max: {bass: 0.1}`;
- `mix_pool_offbeat_tiers: [hard, expert]`;
- `mix_pool_gap_grid: true`;
- `mix_pool_tier_confidence: {easy: 0.9, normal: 0.8}`.

The default is unchanged.

### BMS keysound precision per tier (51 train songs)

Minus `split` without the pool (`nopool`), paired by song, with 95 % bootstrap intervals (H's
scorecard; the replays in scratch `c30/ks_eval.py` agree to the fourth decimal). The gate is
−0.001 at 10, 20 and 50 ms, point estimate. "candidate" is `split_pool_sparse`.

| tier | variant | 5 ms | 10 ms | 20 ms | 50 ms |
|---|---|---|---|---|---|
| all | `split` | −0.0028 [−0.007, +0.001] | −0.0001 [−0.003, +0.003] | −0.0008 [−0.003, +0.001] | −0.0006 [−0.003, +0.001] |
| all | candidate | −0.0022 [−0.006, +0.002] | +0.0004 [−0.002, +0.003] | −0.0001 [−0.002, +0.001] | −0.0001 [−0.001, +0.001] |
| easy | `split` | −0.0045 [−0.009, −0.001] | −0.0023 [−0.005, +0.001] | −0.0026 [−0.005, −0.000] | −0.0013 [−0.003, +0.000] |
| easy | candidate | −0.0029 [−0.006, +0.000] | −0.0010 [−0.003, +0.001] | −0.0009 [−0.002, −0.000] | −0.0005 [−0.001, +0.000] |
| normal | `split` | −0.0064 [−0.011, −0.002] | −0.0024 [−0.005, +0.000] | −0.0028 [−0.005, −0.001] | −0.0019 [−0.004, −0.000] |
| normal | candidate | −0.0047 [−0.010, −0.001] | −0.0007 [−0.003, +0.002] | −0.0009 [−0.002, +0.000] | −0.0008 [−0.002, −0.000] |
| hard | `split` | −0.0008 [−0.005, +0.004] | +0.0016 [−0.002, +0.006] | +0.0005 [−0.002, +0.004] | +0.0006 [−0.002, +0.004] |
| hard | candidate | −0.0013 [−0.006, +0.004] | +0.0010 [−0.002, +0.005] | +0.0002 [−0.002, +0.004] | +0.0006 [−0.002, +0.004] |
| expert | `split` | +0.0007 [−0.003, +0.005] | +0.0028 [−0.000, +0.006] | +0.0015 [−0.001, +0.004] | +0.0003 [−0.002, +0.002] |
| expert | candidate | +0.0003 [−0.004, +0.005] | +0.0022 [−0.001, +0.006] | +0.0013 [−0.001, +0.004] | +0.0003 [−0.002, +0.003] |

`split_pool_sparse`'s worst gated cell is easy at 10 ms, −0.00095. `split` fails easy and
normal at all three tolerances. The 5 ms column is not gated; easy and normal lose 0.003 to
0.005 there.

What each setting does (replays, the tiers that move):
- **Without the floors:** easy −0.0024 / −0.0029 / −0.0015 and normal −0.0026 / −0.0030 /
  −0.0020 at 10 / 20 / 50 ms (fails, as `split`).
- **Normal's floor:** 0.9 gives +0.0006 / −0.0003 / −0.0003; 0.8 gives −0.0007 / −0.0009 /
  −0.0008; 0.75 fails at 20 ms (−0.0011), and 0.7 and 0.6 fail.
- **Easy's floor:** at 0.95 easy is within 0.0001, but closeness drops (below).
- **The sparse bass's 8ths in every tier:** easy fails at 10 ms (−0.0018). One song's easy tier
  takes 3 of them and loses 0.044 at 10 ms (none is beyond 50 ms).
- **`mix_pool_gap_grid`:** hard and expert move by 0.0001 or less.

### Closeness on every train song (H's scorecard)

BMS 51, osu! 60, StepMania 33 songs, `--no-parts`. Closeness F1 at 50 ms (density pairing),
candidate minus `split`, by floors:

| floors (easy / normal) | BMS | osu! | StepMania | mean |
|---|---|---|---|---|
| no floor | +0.0012 [+0.000, +0.002] | +0.0018 [+0.001, +0.003] | +0.0006 [+0.000, +0.001] | +0.0012 |
| 0.9 / 0.9 | +0.0003 [−0.003, +0.004] | +0.0014 [+0.000, +0.003] | −0.0034 [−0.009, +0.001] | −0.0006 |
| **0.9 / 0.8** | +0.0013 [−0.001, +0.004] | +0.0018 [+0.001, +0.003] | −0.0015 [−0.004, +0.001] | +0.0005 |
| 0.95 / 0.8 | −0.0006 [−0.005, +0.004] | +0.0017 [+0.001, +0.003] | −0.0042 [−0.009, −0.000] | −0.0010 |

Only 0.9 / 0.8 meets the keysound gate and gains closeness on the mean of the three sets. Its
gain is small, and StepMania loses 0.0015 (the interval includes zero). Against `nopool` it
gains +0.039 (BMS), +0.042 (osu!) and +0.026 (StepMania); `split` gains +0.038, +0.041 and
+0.028.

The chosen candidate against `split`, other keys:

| key | BMS | osu! | StepMania |
|---|---|---|---|
| closeness F1 5 ms (density) | +0.0020 [+0.000, +0.005] | +0.0009 [+0.000, +0.002] | −0.0009 [−0.003, +0.001] |
| closeness F1 10 ms (density) | +0.0013 [−0.001, +0.004] | +0.0009 [+0.000, +0.002] | −0.0009 [−0.003, +0.001] |
| closeness F1 20 ms (density) | +0.0014 [−0.001, +0.004] | +0.0014 [+0.001, +0.002] | −0.0014 [−0.004, +0.001] |
| closeness F1 50 ms (density) | +0.0013 [−0.001, +0.004] | +0.0018 [+0.001, +0.003] | −0.0015 [−0.004, +0.001] |
| closeness F1 50 ms (name) | −0.0004 [−0.002, +0.001] | −0.0003 [−0.004, +0.002] | −0.0028 [−0.006, +0.000] |
| ladder_ratio_easy | −0.0024 [−0.005, −0.000] | −0.0063 [−0.022, +0.002] | −0.0304 [−0.065, −0.004] |
| ladder_ratio_normal | −0.0229 [−0.033, −0.015] | −0.0151 [−0.022, −0.009] | −0.0255 [−0.042, −0.011] |
| ladder_ratio_hard | +0.0035 [+0.001, +0.006] | +0.0045 [+0.003, +0.007] | +0.0035 [+0.001, +0.008] |
| ladder_ratio_expert | +0.0026 [+0.001, +0.004] | +0.0039 [+0.002, +0.006] | +0.0032 [+0.001, +0.007] |
| difficulty headline (sr_1lane band) | +0.0001 [+0.000, +0.000] | −0.0028 [−0.005, −0.001] | −0.0040 [−0.011, +0.002] |
| musicality headline | −0.0057 [−0.012, −0.001] | −0.0156 [−0.025, −0.008] | −0.0015 [−0.013, +0.012] |
| overall (equal weights) | −0.0011 [−0.002, −0.000] | −0.0033 [−0.005, −0.002] | −0.0013 [−0.005, +0.003] |

- **No gate is lost**, against `split` or `nopool`, on any set.
- **Hard and expert are denser** (+0.003 to +0.005 of the human's density): the bass's 8ths
  and the guitar groups.
- **Easy and normal are sparser** (normal −0.015 to −0.026): the floors.
- **The musicality headline loses** 0.006 (BMS) and 0.016 (osu!), and the overall equal-weight
  headline 0.001 and 0.003. Without the floors both are flat or up, so the floors cost them.

### The clips

Positions / keys / chords in the window:

| clip | `win_mix` (heard) | default (`split`) | `split_pool_sparse` |
|---|---|---|---|
| 5 expert | 93 / 132 / 32 | 85 / 124 / 32 | 93 / 132 / 32 |
| 6 expert | 77 / 113 / 28 | 77 / 113 / 28 | 77 / 113 / 28 |
| 7 hard | 70 / 91 / 18 | 69 / 90 / 19 | 70 / 91 / 18 |

- **Clip 5:** every heard onset is back and none is added; 6 of the 93 are on other keys
  than heard. Against the default, 8 onsets are added: bass 5, guitar 2, vocals 1.
- **Clip 6:** identical to the heard one and to the default.
- **Clip 7:** identical to the heard one: its clicks match `winner_pool`'s sample for sample.
  Against the default, 1 bass onset is added and 9 positions re-keyed.

The renders, beside the old files in `shared/cache/ear_check/2026-12-12/osu_pool/`:
- `5_expert/candidate_pool_sparse.flac`;
- `7_hard/candidate_pool_sparse.flac`.

Each comes with its `clicks_only_candidate_pool_sparse.flac`. They use the same loud settings
as before (music −15 dB, 35 ms bursts at −3 dBFS, −1 dBFS peak, the window played twice). The
click peaks are −2.86 and −2.95 dBFS, and the music peaks −14.86 and −14.95 dBFS.

What the human should hear (file seconds; the second pass repeats 15 s later):
- **Clip 5 against `candidate_mix_b_beats` (the default):**
  - seconds 5 to 8 get 4 more onsets: bass and guitar 8ths at 5, bass at 6 and 7;
  - more at 8, 9, 10 and 13 (bass, guitar, vocal, bass).
- **Clip 5 against `winner_pool` (as heard):** the same onsets. Six are on other keys: two
  near second 2, one near 3, two near 9 and one near 11.
- **Clip 7 against `candidate_mix_b_beats`:** one more bass onset near second 3. It is
  `winner_pool` again.

### Rule 1 on Tier A

`split_pool_sparse` against `split` at `49ac9b9` (scratch `v9/bench.sh`, `TASK=c30c`):
- **`tier_a`:** every key identical.
- **`tier_a_808`:** every key identical. Both fail the set's tempo gate (two items at half tempo; timing p99 3.78 ms passes; coordinator's correction), as
  part 1's `split` did.
- **`tier_a_struct`:** only easy and normal move. They lose 0.17 notes per item (the floors).
  Precision at 5, 10, 20 and 50 ms, the timing keys and every gate are unchanged; no part
  chart moves.
  - pacing_corr: easy 0.9691 to 0.9675;
  - repeat_consistency: 0.9474 to 0.9485;
  - density_err: easy 0.0109 to 0.0116.

### Easy on `0f4818be`

The pool does not take easy above its target: easy is at 1.85 nps without the pool and 1.89
with it (target 1.875). The pool widens the song's span instead.
- The lattice's events cover 35.8 s of the 60 s, and the parts' cover 59.3 s.
- Each tier's target count grows with the span: easy goes from 66 to 112 onsets.

The density against the human's (0.69 to 1.18 times) is a question for the tier targets,
not the pool. With the easy floor, the added easy notes are true ones: precision is 1.000 at
every tolerance, against 0.965 for `split`.

## Version 12: would the human hear the candidates? (C29, 2026-12-12)

Clips 5 to 7's windows (the same songs, tiers and windows), replayed under the two candidates,
the default and `win_mix`.
- `win_mix` as the human heard it is rebuilt on version 8's parts (`split_onset_gap_piano` with
  final3's `win_mix`). Its window stats equal those saved when the clips were cut.
- Replays only (scratch `c29/compare.py`); nothing was written to H's work dirs.
- A note differs when its onset is added or removed, or when a shared onset moves to other keys.
  The renders sound each key at its own pitch, so both can be heard.

Positions / keys / chords in the window:

| clip | win_mix (heard) | default | `mix_b_beats` | `mix_bv_beats` |
|---|---|---|---|---|
| 5 expert | 93 / 132 / 32 | 56 / 76 / 20 | 85 / 124 / 32 | 82 / 120 / 31 |
| 6 expert | 77 / 113 / 28 | 53 / 68 / 14 | 77 / 113 / 28 | 76 / 111 / 26 |
| 7 hard | 70 / 91 / 18 | 56 / 76 / 20 | 69 / 90 / 19 | 67 / 88 / 19 |

Against `win_mix` as heard (first half + second half of the window):

| clip | `mix_b_beats`: onsets removed | re-keyed | `mix_bv_beats`: onsets removed | re-keyed |
|---|---|---|---|---|
| 5 | 8: bass 3 + 2, guitar 1 + 1, vocals 0 + 1 | 30 (23 + 7) | 11: bass 3 + 2, vocals 2 + 2, guitar 1 + 1 | 44 (20 + 24) |
| 6 | 0 (identical) | 0 | 1: vocals 0 + 1 | 48 (23 + 25) |
| 7 | 1: bass 1 + 0 | 9 (5 + 4) | 3: vocals 2 + 0, bass 1 + 0 | 38 (9 + 29) |

- **Neither candidate adds an onset.**
- **Some of clip 5's removed onsets come from today's gaps, not the trim.** The guitar's 2 and
  one vocal onset are gone from today's `win_mix` too (`split_mix_parts`: the gaps, and the
  vocals keeping the first onset). Against it, the trim alone removes 5 bass onsets
  (`mix_b_beats`), or 5 bass and 3 vocal onsets (`mix_bv_beats`).
- **Re-keying is the keys rule's.** It lays lanes over the whole chart, so a note removed
  anywhere, in the window or not, can move the keys around it. Today's `win_mix` already
  re-keys 43, 9 and 4 positions in clips 5 to 7 from the gaps alone.
- **Clip 7's "new notes at the start":** the default lacks 14 of them (piano 9, vocals 4,
  bass 1, all in the first half). `mix_b_beats` keeps 13 and `mix_bv_beats` 11.
- **Would the human hear it?**
  - `mix_b_beats`: clip 6 is identical and clip 7 nearly so (one onset, 9 keys). Clip 5 has 8 of 93 onsets
    fewer (5 of them bass) and 30 re-keyed, most in the first half.
  - `mix_bv_beats`: 1 to 11 onsets fewer, and about half of each window's onsets on other keys.

**Renders**, where more than 5 notes differ, beside the old files in
`shared/cache/ear_check/2026-12-12/osu_pool/`:
- `5_expert/`: `candidate_mix_b_beats.flac` and `candidate_mix_bv_beats.flac`;
- `6_expert/`: `candidate_mix_bv_beats.flac`;
- `7_hard/`: `candidate_mix_b_beats.flac` and `candidate_mix_bv_beats.flac`.

Each comes with its `clicks_only_candidate_<name>.flac`. They use the last render's settings:
- music at −15 dB;
- a 35 ms burst at −3 dBFS per onset;
- each file peak-normalised to −1 dBFS, with no limiter;
- the window played twice.

Every file peaks at −1.00 dBFS. Click peaks are −2.0 to −3.0 dBFS and music peaks −14.0 to
−15.0 dBFS, as in the old files.

## Version 11: where the pool's stray notes are; per-part knobs; a candidate (C28, 2026-12-12)

Track H's held-out ranking found `win_mix` losing the BMS keysound gate: precision at 10 ms
−0.005 [−0.010, −0.000], −0.004 at 20 and 50 ms. The added notes were false notes, mostly in
easy and normal. The human chose "Fix first, then merge".

- **Version 10 is reverted** (`c3591f8`). `split` keeps version 9's selection with the pool off,
  and `split_mix_parts` is `win_mix` again.
- **The default changes in one place only:** the vocal gap keeps the first onset of a close
  group (below).
- **The candidate is a profile**, `split_mix_bass_beats`, for track H's held-out second look.

### Where the stray notes are (train songs only)

Track H's BMS train songs with a cached run: 31 at the time, H's 10 among them, with version 9's
`split`. The rerun on all 32 at 0.13.2 is below ("The candidate's pool").
- Each song was replayed with `m2m.replay` from H's work dirs, which nothing wrote to.
- Each whole-song note is judged where the scorecard judges it: `core.from_ours`, the grid time
  of its event's beat.
- A note is **far** when it is more than 50 ms from every keysound attack (`timing._attacks`,
  the render's exact attacks grouped into onsets).
- A **pool note** is one whose event is a part's split-only event (rule 7, `mix_pool: parts`).

Counts only; no note was listed.

- **The pool's notes are on time; the far ones are extra onsets.**
  - Of 3598 pool notes in the four tiers, 146 are far (4.1 %).
  - 91.5 % are within 10 ms of a keysound, against 82 to 88 % of the lattice's notes.
- **Between beats, not on them.**
  - 8ths: 139 of 2063 far (6.7 %).
  - Beats: 7 of 1535 (0.5 %).
- **Bass and vocals:**

  | part | far / pool notes | 8ths far | beats far |
  |---|---|---|---|
  | bass | 103 / 1075 (9.6 %) | 103 / 867 (11.9 %) | 0 / 208 |
  | vocals | 26 / 408 (6.4 %) | 26 / 240 (10.8 %) | 0 / 168 |
  | piano | 13 / 1872 (0.7 %) | 6 / 840 | 7 / 1032 |
  | guitar | 4 / 243 (1.6 %) | 4 / 116 | 0 / 127 |

- **Not confidence.** The bass's far share rises with confidence: 0.04 at 0.5 to 0.6, 0.09,
  0.14, then 0.17 at 0.8 to 0.9 (0 of 23 above 0.9). A floor would cut the good notes first.
- **Not a tier.** Easy 4.5 %, normal 3.9 %, hard 3.8 %, expert 4.3 %.
  - The lattice's own kept notes are far at 2.1 to 6.1 % per tier.
  - The lattice notes the pool displaced are far at 2.7 % (easy), 8.6 % (normal), 24.1 %
    (hard) and 0 % (expert).
- **A few songs.**
  - 10 of the 31 songs have any far pool note.
  - In one song 81 of 84 bass 8ths are far; without it the bass's 8ths are 2.8 % far.
  - A second song's bass 8ths are 20 of 71 far; a third's vocal 8ths 15 of 22.
  - The cause is spurious onsets between beats in one part of a song. It is not a re-hit
    inside a sustained bass note: the bass 8ths that start on their own are far at the same
    rate (73 of 503).
- **By source:** Basic Pitch attacks (detector timing) 3.6 % far; the vocal onsets
  (`vocal_bp_periodic`) 6.4 %.

So the knob is the grid level per part, not a confidence floor or a tier.

### The knobs (split_v1 0.13.2, `492efed`)

- **`mix_pool_divisors` per part.**
  - A dict, instrument → levels; `default` for the parts it does not name ([1, 2] without one).
  - An empty list leaves a part out of the pool.
  - A list is every part's, as before.
- **`onset_gap_keep` per part** (track H's question 2), as `onset_gap_same_position` in 0.13.1.
  - A part the dict does not name keeps `first`; a string is every part's, as before.
- **`split` sets `{piano: confidence, guitar: confidence, vocals: first}`**, the coordinator's
  decision (DECISIONS, 2026-12-12).
  - Train: +0.006 at 50 ms and +0.005 by name, flams 0, 5 and 10 ms unchanged.
  - Held out, `confidence` lost 0.010 at 5 ms on the in-sync songs.
  - Every profile that carries split's gaps follows. `split_onset_gap_v9` keeps version 9's
    gaps (rule 4).
- Tests: `test_mix_pool_divisors_per_part`, `test_keep_per_part`.
- The selector chooses among events: neither knob creates or moves a time.

### The candidates on train (track H's scorecard)

Spec: `shared/results/C/search_specs/c28_pool.json`. Six variants over `default` (`split` at
0.13.2: the winner, the gaps, the vocals keeping first), each with `mix_pool: parts`.

Scored with `scripts/track_h/scorecard.py --split train` (replays only), families timing,
closeness, difficulty, playability and musicality, under `shared/results/C/scorecard/search/c28_pool/`:

| set | songs | result |
|---|---|---|
| BMS (H's 10) | 10 | `tier_h_bms/20261212T225324Z_5e2f158.json` |
| BMS (every train song, `--no-parts`) | 32 | `tier_h_bms/20261212T231215Z_492efed.json` |
| osu!mania (H's 23) | 23 | `tier_h_osu/20261212T230042Z_5e2f158.json` |
| osu!mania (every train song, `--no-parts`) | 42 | `tier_h_osu/20261212T232142Z_492efed.json` |
| StepMania | 22 | `tier_h_sm/20261212T230542Z_5e2f158.json` |

`5e2f158` and `492efed` hold the same code: the rebase between them brought only main's docs.

**The rule**, the coordinator's: the most closeness such that BMS keysound precision at 10, 20
and 50 ms loses at most 0.001 (point estimate) on train, and no other gate is lost.
- The rule is read on both BMS lists: H's 10 (named in C28) and every train song (32).
- No variant loses a gate on any set.
- Each variant minus the default, paired by song:

| variant | `mix_pool_divisors` | BMS keysound precision 10 / 20 / 50 ms, H's 10 | the same, all 32 | closeness F1 50 ms: osu! 42 / StepMania 22 / BMS 32 | rule |
|---|---|---|---|---|---|
| `mix_parts` | [1, 2] (win_mix) | −0.0013 / −0.0003 / −0.0003 | +0.0007 / −0.0002 / −0.0006 | +0.042 / +0.041 / +0.038 | fails on H's 10 |
| `mix_beats` | [1] | +0.0023 / +0.0015 / +0.0010 | +0.0017 / +0.0000 / +0.0005 | +0.019 / +0.032 / +0.025 | pass |
| `mix_bv_beats` | bass [1], vocals [1], rest [1, 2] | +0.0025 / +0.0016 / +0.0011 | +0.0028 / +0.0010 / +0.0011 | +0.031 / +0.041 / +0.038 | pass |
| `mix_b_beats` | bass [1], rest [1, 2] | +0.0018 / +0.0009 / +0.0002 | +0.0020 / +0.0003 / +0.0003 | +0.039 / +0.041 / +0.037 | pass |
| `mix_no_bass` | bass [], rest [1, 2] | +0.0008 / −0.0001 / −0.0008 | +0.0020 / +0.0004 / −0.0001 | +0.037 / +0.033 / +0.036 | pass |
| `mix_no_bass_v_beats` | bass [], vocals [1], rest [1, 2] | +0.0015 / +0.0006 / +0.0001 | +0.0028 / +0.0012 / +0.0007 | +0.029 / +0.033 / +0.035 | pass |

- **`mix_parts` (win_mix itself) fails on H's 10** and passes on the 32. In easy and normal it
  loses 0.002 at 50 ms on the 32, [−0.004, −0.000] in easy: the held-out pattern.
- **`mix_b_beats` keeps the most closeness of those that pass**, on every set. It is
  `split_mix_bass_beats`.

**The choice against the default** (95 % paired intervals; bold where the interval excludes
zero; every train song):

The default's value, then `mix_b_beats` minus it.

| measure | BMS (32 songs) | osu!mania (42) | StepMania (22) |
|---|---|---|---|
| closeness F1 5 ms (density) | 0.437: **+0.031 [+0.017, +0.048]** | 0.454: **+0.030 [+0.020, +0.041]** | 0.443: **+0.038 [+0.018, +0.065]** |
| closeness F1 10 ms (density) | 0.493: **+0.033 [+0.019, +0.050]** | 0.608: **+0.035 [+0.025, +0.047]** | 0.466: **+0.039 [+0.017, +0.068]** |
| closeness F1 20 ms (density) | 0.579: **+0.037 [+0.023, +0.053]** | 0.674: **+0.038 [+0.028, +0.049]** | 0.523: **+0.043 [+0.021, +0.071]** |
| closeness F1 50 ms (density) | 0.592: **+0.037 [+0.022, +0.053]** | 0.686: **+0.039 [+0.029, +0.050]** | 0.532: **+0.041 [+0.020, +0.068]** |
| closeness F1 50 ms (name) | 0.598: **+0.041 [+0.026, +0.059]** | 0.693: **+0.039 [+0.028, +0.051]** | 0.526: **+0.040 [+0.018, +0.067]** |
| overall (equal weights) | 0.902: **+0.015 [+0.010, +0.022]** | 0.865: **+0.024 [+0.017, +0.031]** | 0.862: **+0.020 [+0.008, +0.035]** |
| difficulty headline (sr_1lane band) | 0.979: **+0.003 [+0.000, +0.006]** | 0.901: **+0.011 [+0.005, +0.018]** | 0.903: +0.003 [-0.011, +0.017] |
| keysound precision 5ms | 0.789: -0.003 [-0.009, +0.002] | – | – |
| keysound precision 10ms (gate) | 0.891: +0.002 [-0.001, +0.006] | – | – |
| keysound precision 20ms | 0.958: +0.000 [-0.002, +0.002] | – | – |
| keysound precision 50ms | 0.967: +0.000 [-0.002, +0.002] | – | – |
| keysound timing p95 ms (gate) | 5.635: -0.295 [-1.104, +0.345] | – | – |
| flam_rate (whole) (gate) | 0.118: **-0.016 [-0.030, -0.006]** | 0.045: **-0.005 [-0.010, -0.001]** | 0.100: **-0.014 [-0.034, -0.000]** |
| gap_violations_per_min (whole) (gate) | 0.445: +0.000 [+0.000, +0.000] | 0.208: -0.006 [-0.018, +0.000] | 0.239: +0.000 [+0.000, +0.000] |
| hard_ok (whole) (gate) | 1.000: +0.000 [+0.000, +0.000] | 1.000: +0.000 [+0.000, +0.000] | 1.000: +0.000 [+0.000, +0.000] |
| tier_order_ok (gate) | 0.812: +0.031 [+0.000, +0.094] | 0.190: +0.000 [-0.095, +0.095] | 0.773: +0.091 [+0.000, +0.227] |

**Its caveat: easy and normal.** On the 32 BMS songs, per tier:
- `mix_b_beats` loses 0.002 at 20 ms in easy and normal, and 0.001 at 50 ms. The intervals:
  [−0.006, +0.001] in easy at 20 ms and [−0.003, +0.000] in normal at 50 ms.
- Hard and expert gain 0.001 to 0.005.
- The held-out loss sat in easy and normal. If H's second look fails there, the next
  candidate is `mix_bv_beats` (the vocals' 8ths out too).
  - Every tier within 0.001 at every tolerance on both lists.
  - Keysound +0.003 / +0.001 / +0.001.
  - It costs 0.008 of osu! closeness at 50 ms (+0.031 against +0.039), and nothing on
    StepMania or BMS.
- (Song, tier) pairs losing more than 0.01 at 50 ms: `mix_parts` 10, `mix_b_beats` 7,
  `mix_bv_beats` 1, `mix_no_bass_v_beats` 0.

**The candidate's pool** (the same count on all 32 BMS train songs, `split` at 0.13.2, so the
vocals keep their first onset):

| pool | pool notes | far (> 50 ms) | within 10 ms | songs with a far pool note |
|---|---|---|---|---|
| `split_mix_parts` (win_mix) | 3772 | 142 (3.8 %) | 92.0 % | 10 of 32 |
| `split_mix_bass_beats` | 2915 | 39 (1.3 %) | 95.0 % | 7 of 32 |

- The 103 far bass 8ths are gone: the bass's beats (203, none far) stay.
- The far notes left are vocal 8ths (22 of 245), piano (13 of 2055) and guitar 8ths (4 of 117).
- Per tier, far pool notes fall from 16 / 34 / 43 / 49 to 6 / 9 / 11 / 13 (easy to expert).

### Rule 1 on Tier A

`split` at `6879bdf` against version 9's `split` at `6d9ea91`, and `split_mix_bass_beats`
against `split`. Selection only, on hard-linked copies of version 7's work dirs (`v9/bench.sh`,
task `c28`). Results under `shared/results/C/{split,split_mix_bass_beats}/20261212T23*_6879bdf.json`.

| set | `split` v9 → 0.13.2 | `split` → `split_mix_bass_beats` |
|---|---|---|
| tier_a | 0 keys differ; gates pass | gates pass; precision 0.9977 / 1 / 1 / 1 at 5 / 10 / 20 / 50 ms, unchanged; 11 keys move, none a part's or a gate's (anchored offset −0.2478 → −0.2476 ms) |
| tier_a_struct | 0 keys differ; gates pass | gates pass; precision 0.9986 / 0.9998 / 1 / 1, unchanged; 52 whole-song keys move: notes +0.17 per tier, timing p95 0.9996 → 0.9997 ms, repeat_consistency 0.9489 → 0.9474 |
| tier_a_808 | 0 keys differ; fails on tempo, as before | 0 keys differ |

- **The vocal gap's order changes no key on Tier A**, on any of the three sets.
- **Against version 10's `win_mix` on struct**, `split_mix_bass_beats` has 0.17 fewer notes in
  normal, hard and expert, and repeat_consistency 0.9478 → 0.9474. No gate or precision key
  moves.

Commits: `c3591f8` (the revert), `492efed` (split_v1 0.13.2, the vocal gap's order,
`split_onset_gap_v9`), `6879bdf` (`split_mix_bass_beats`), then this section.

## Version 10: the parts' onsets in the whole-song pool by default (2026-12-12)

**Not merged; reverted (C28).** Track H's held-out ranking (H.md, "Deliverable 5, part 2")
found `win_mix` losing the BMS keysound gate: precision at 10 ms −0.005 [−0.010, −0.000], −0.004
at 20 and 50 ms. Added notes far from any keysound are false notes, not late ones. The human
chose "Fix first, then merge", so `split` keeps version 9's selection with the pool off, and
`split_mix_parts` is `win_mix` again. This section is kept as history; section "Version 11" is
the fix.

The human, on the re-rendered clips 5 to 7 (`ear_check/2026-12-12/osu_pool/`, the music 15 dB
down, with clicks-only files): "the two experts are amazing, make them as defaults. the hard is
still hard, just with some much needed needed new notes at the start. good job this is good
make it the default" (DECISIONS, 2026-12-12).

- **`split`, and so the default, sets `mix_pool: parts`** (`a8cf058`), at every tier.
  `mix_pool_divisors` stays at its default `[1, 2]` (beats and 8ths), as in H's `win_mix`.
- **Replays:** on the seven osu! songs of clips 1 to 7, `split` equals `win_mix` chart for
  chart. That holds built on `default` as H's spec names it, and built on `split_lattice_pool`
  with `win_mix`'s overrides. Only the four whole-song charts differ from `split_lattice_pool`;
  expert keys rise from 343 to 489, 292 to 415 and 268 to 370 on clips 5 to 7's songs, from
  360 to 508 on clip 3's, and by 4 to 7 % on clips 1, 2 and 4's.
- **Profiles:**
  - `split_lattice_pool` (new) keeps the pool of before (rule 4).
  - `split_mix_parts` is gone: it is `split` now, as `split_keys_pattern` went in version 7.
  - `split_mix_parts16` and `split_mix_floor03` are `split` with their own option.
  - The profiles that follow split's block take the pool. `split_keys_v7` keeps version 8's
    whole-song charts, lattice pool included.
- **The whole-song-only profile** (`holds_kick808_absorb_osu`, `cli.WHOLE_SONG_PROFILE`) is
  heuristic_v1 alone, with no parts to pool. `m2m run --profile holds_kick808_absorb_osu` no
  longer matches the default's whole-song charts. Its notes are `split_lattice_pool`'s
  whole-song notes in every tier (two osu! songs), sparser where the parts add onsets: expert
  242 against 322 onsets on one song. Its comment, `cli.py`, CLAUDE.md and handoff.md say so.

**Rule 1 on Tier A** (winner, gaps and pool together; `split` at `a8cf058` against version 9's
`split` at `6d9ea91`, selection only, on hard-linked copies of version 7's work dirs):

| set | gates | precision 5 / 10 / 20 / 50 ms | timing p95 | notes per tier | keys that move |
|---|---|---|---|---|---|
| tier_a | pass → pass | 0.9977 / 1 / 1 / 1, unchanged | 1.289 → 1.292 ms | unchanged | 7: offset, bias and p95 by under 0.01 ms |
| tier_a_struct | pass → pass | 0.9986 / 0.9998 / 1 / 1 (5 ms +0.000001) | 0.9996 → 0.9997 ms | +0.17 to +0.33 per tier | 55, all whole-song: notes, density, support, purity, repeat_consistency 0.9489 → 0.9478 |
| tier_a_808 | fail → fail (tempo, as before) | 1 / 1 / 1 / 1 | 0.113 ms | unchanged | 2: anchored offset |

- No part-chart key and no gate key moves on any set.
- `split_lattice_pool` equals version 9's `split` key for key on all three sets.
- Tier A barely shows the pool: its synthetic parts' onsets mostly sit where the lattice already
  has an event. The evidence on real songs is track H's (every gate on osu!, StepMania and BMS,
  closeness +0.025 to +0.041) and version 8's rock and Slakh replays.

Commits: `a8cf058` (the pool in `split`, `split_lattice_pool`, `split_mix_parts` retired, the
whole-song-only profile's docs), then this section. The benches ran at `a8cf058` on a clean tree;
the replays are scratch (`m2m.replay`, nothing written to the work dirs).

## Version 9: the osu! winner in the default; guitar and vocal onset gaps (2026-12-12)

Brief (coordinator, after version 8's merge `74ab84d` and DECISIONS `275f483`):

1. Cut track H's clips 5 to 7 (H's deliverable 5, "Clips for `mix_parts`"): `win_mix` against
   `win` (`final3.json`), with the sound and rules of clips 1 to 4.
2. The winner into the default (the human: "Yes, make it the default"): `split` takes
   `win_keys_e7.5`'s settings, a profile keeps the 4-key charts of before, the profiles that
   follow split's block stay in step; rule 1 on Tier A.
3. `onset_gap_same_position` per part; `split` gaps piano, guitar and vocals at 35 ms, piano
   keeping a position's chord tones and guitar and vocals merging them; rule 1 on Tier A.
4. `split_mix_parts16` set `mix_pool_divisors` twice (H's note).

The pool (`mix_pool: parts`) goes in only if the human approves clips 5 to 7.

### 1. Track H's clips 5 to 7

H's `win` (the winner, now the default) against `win_mix` (the winner with `mix_pool: parts`
on beats and 8ths), both replayed with `m2m.replay` from H's work dirs
(`shared/cache/track_h/work_osu/`; nothing written there) through
`m2m.scorecard.run.variant_spec`. The same sound as clips 1 to 4: lane 0 low and left to lane
3 high and right, a chord's keys together, holds humming, music at −3 dB, each window played
twice. Our charts and the run's canonical audio only: no human chart was read.

Files: `shared/cache/ear_check/2026-12-12/osu_pool/<n>_<tier>/{winner,winner_pool}.flac`.

| # | song (work dir) | tier | window | winner → winner with the pool, in the window | what to listen for |
|---|---|---|---|---|---|
| 5 | `f0e857eb9f87060b` | expert | 7.9–22.9 s | 56 → 93 positions, 76 → 132 keys, 20 → 32 chords; none lost; the 37 new ones are guitar 24, vocals 7, bass 6 | do the guitar and vocal notes between the drums feel like the song |
| 6 | `291cdd82c8ca2f23` | expert | 2.6–17.6 s | 53 → 77 positions, 68 → 113 keys, 14 → 28 chords; none lost; 23 of the 24 new ones are guitar | a guitar line on top of the drums |
| 7 | `a0d52e5059cbc134` | hard | 29.7–44.7 s | 56 → 70 positions, 76 → 91 keys, 20 → 18 chords; none lost; new: piano 9, vocals 4, bass 1 | hard, a little fuller: piano and vocals |

Most shared positions change lanes too (48, 39 and 48 of them): the lane search runs over the
fuller chart.

The clips were cut at `8ac958b`, before guitar and vocals took their onset gaps: the `win_mix`
H scored. With the gaps in (`6d9ea91`) the pool changes little in these windows (clip 5: 93 →
90 positions; clips 6 and 7: the same positions, one more chord each), and `win` equals the new
default in all three.

### 2. The winner in the default (`e69531a`)

- `split`, and so the default, takes `win_keys_e7.5`'s settings (`final2.json`):
  - whole-song tier targets 1.875 / 3.75 / 6.25 / 7.5 notes per second (`heuristic.tiers`;
    heuristic_v1's are 1.5 / 3 / 5 / 7.5);
  - `keys.chord_share` 0.17 / 0.32 / 0.43 / 0.45 (`pattern`'s own: 0.15 / 0.2 / 0.25 / 0.3);
  - `keys.weights` balance 2.4 and one_hand 1.2 (`pattern`'s own: 0.6 and 0.6).

  `heuristic` replaces split_v1's hold settings whole, so the profile repeats them, as H's
  variant does.
- Replayed on six of H's osu! songs, `split`'s charts equal `split_keys_v7` with
  `win_keys_e7.5`'s overrides, chart for chart, and its part charts are unchanged.
- `split_keys_v7` (new) keeps the 4-key charts of before (rule 4). On all three Tier A sets
  its bench equals version 8's `split` key for key.
- The profiles that repeat split's selector block take the settings: `split_late_floor_off`,
  `split_ridden_taps`, `split_no_onset_gap`, the onset-gap and mix-pool variants; the tier
  targets alone for `split_one_lane`, `split_keys_contour` and `split_keys_piece_melody`, which
  keep their own lanes.
- The whole-song charts without Basic Pitch: `holds_kick808_absorb` played the default's
  whole-song notes (on one lane; heuristic_v1 has no `keys`). With the winner's targets it no
  longer does, and it is a benched profile, so it stays as it is.
  `holds_kick808_absorb_osu` (new) is it at the winner's targets. Replayed on two osu! songs, it
  has the default's whole-song notes in every tier. It is now `cli.WHOLE_SONG_PROFILE`, and
  CLAUDE.md and handoff.md name it, as split_v1 0.7.0 did for `holds_kick808_absorb`.

**Rule 1 on Tier A** (`split` at `e69531a` against version 8's at `aba127d`; selection only,
on hard-linked copies of version 7's bench work dirs):

| set | gates | precision 5 / 10 / 20 / 50 ms | timing p95 | notes easy / normal / hard / expert | density_err easy / normal / hard / expert |
|---|---|---|---|---|---|
| tier_a | pass → pass | 0.9979 → 0.9977 / 1 / 1 / 1 | 1.16 → 1.29 ms | 24.9 → 29.5 / 43.5 → 52.5 / 72.7 → 78.0 / 78.0 | 0.011 → 0.049 / 0.102 → 0.120 / 0.110 → 0.237 / 0.364 |
| tier_a_struct | pass → pass | 0.9989 → 0.9986 / 0.9998 / 1 / 1 | 0.88 → 1.00 ms | 152 → 190 / 305 → 350 / 506 → 576 / 594 | 0.012 → 0.012 / 0.004 → 0.074 / 0.007 → 0.081 / 0.209 |
| tier_a_808 | fail → fail (tempo, as before) | 1 / 1 / 1 / 1 | 0.112 → 0.113 ms | 39.8 → 49.0 / 72.4 → 85.2 / 125.6 → 131.6 / 146.6 | 0.013 → 0.012 / 0.083 → 0.142 / 0.042 → 0.194 / 0.253 |

- No gate key moves, and no part chart's key moves on any set. The 808 set fails its tempo
  gate for every profile, as in version 8 (two items at half tempo).
- Precision is unchanged at 10, 20 and 50 ms. At 5 ms it moves by at most 0.0014 (tier_a
  normal 0.9979 → 0.9965); timing p95 rises by 0.1 ms. The notes the higher targets add are
  the lattice's own events, as before, so their timing is the lattice's.
- **Density keys:**
  - `density_err` is measured against each chart's own target. Easy, normal and hard now aim
    25 % higher. Tier A's synthetic songs have too few eligible positions to fill them. For example, tier_a's hard tier has 7 % more notes against a 25 % higher
    target, so its error grows from 0.11 to 0.24.
  - Expert's target is unchanged, and so are its notes.
  - Easy on the struct and 808 sets reaches its new target (0.012).
- **Descriptive keys:** `pacing_corr` falls a little (0.866 → 0.846 on tier_a, 0.956 → 0.947
  on struct): a tier filled close to its pool follows the pool more than the song's intensity.
  `repeat_consistency` rises (0.989 → 0.994).

### 3. The onset gap per part (split_v1 0.13.1, `6d9ea91`)

- `onset_gap_same_position` takes a dict, instrument → `merge` or `keep`. A part it does not
  name merges, as by default. A string is every part's, as before: the same charts. The part's
  rule is reported in its `onset_gap` row (`same_position_rule`).
- `split`, and so the default, sets:
  - `onset_gap_ms: {piano: 35, guitar: 35, vocals: 35}`;
  - `onset_gap_keep: confidence`;
  - `onset_gap_same_position: {piano: keep, guitar: merge, vocals: merge}`.

  Guitar and vocals take H's `gap35_confident`, and piano keeps its chord tones, as it went
  in. The profiles that repeat split's block carry it, `split_keys_v7` and the mix-pool
  profiles among them.
- `split_onset_gap_piano` (new) keeps the parts with the piano's gap alone (version 8's,
  rule 4). `split_no_onset_gap` keeps the parts without any gap.
- **Replays:** three Slakh test songs, two rock songs and two osu! songs (the Slakh and rock
  songs have no vocals). The guitar and vocal charts equal `split_onset_gap35_confident`'s, and
  every other chart equals `split_onset_gap_piano`'s, piano and the whole-song charts included.
  Expert examples:
  - guitar 195 → 186, 318 → 295 and 82 → 76 notes on Slakh and rock;
  - guitar 324 → 298 and vocals 389 → 339 on one osu! song;
  - vocals 161 → 149 on another.

**Rule 1 on Tier A** (`split` at `6d9ea91` against `split` at `e69531a`):

- On all three sets `split`'s bench equals part 2's key for key (815, 839 and 619 keys), and so
  does `split_onset_gap_piano`'s: gates, precision at 5, 10, 20 and 50 ms, timing and density
  alike.
- Tier A's synthetic guitar and vocal parts never have two eligible onsets 1 to 35 ms apart, so
  the gap leaves out none of theirs (44 select reports). Piano's gap leaves out the same 16
  onsets as at `e69531a`.
- So Tier A cannot show the gap working. Track H's Clone Hero search on Tier B's tight truth is
  the evidence (DECISIONS, 2026-12-12), and the replays above show the charts are the ones H
  scored.

### 4. `split_mix_parts16` (`8ac958b`)

It set `mix_pool_divisors` twice, `[1, 2]` and then `[1, 2, 4]`. PyYAML kept the last; a strict
reader refuses the file. The first is gone. `tests/test_profile_yaml.py` reads every profile
with a loader that refuses a key twice in one mapping; no other profile did.

## Version 8: a denser pool for the whole-song charts (2026-12-12)

Brief (coordinator, after track H's deliverable 4; main `4e99fea`):

1. Cut track H's four clips for the human: the default against H's winner (`final2.json`,
   `win_keys_e7.5`), version 6's 4-key sound.
2. Piano's onset gap into the default (`onset_gap_ms: {piano: 35}`, `confidence`, `keep`), with
   `split_no_onset_gap` for the parts of before.
3. A denser pool for the whole-song charts. Track H found the whole-song expert tier at 0.63× osu!'s
   onsets, 0.71× StepMania's and 0.49× BMS's while taking nearly every eligible position. Build an
   option that widens the pool; rule 1 on Tier A, replayable through `m2m.replay`, default
   unchanged. H scores it under the timing gate on BMS keysounds.

### 1. Track H's clips

The four windows of H.md ("Clips for the human"), the default against `win_keys_e7.5`, both
replayed with `m2m.replay` from H's work dirs (`shared/cache/track_h/work_osu/`; nothing
written there) as H's `clip_windows.py` does (`m2m.scorecard.run.variant_spec`). Version 6's
4-key sound: lane 0 low and left to lane 3 high and right (700, 1000, 1400, 2000 Hz; panned 10%
to 90%), a chord's keys together, a hold humming in its lane's pitch to its end; music at
−3 dB; each window played twice. Our charts and the run's canonical audio only: no human chart
was read.

Files: `shared/cache/ear_check/2026-12-12/osu_winner/<n>_<tier>/{default,winner}.flac`.

| # | song (work dir) | tier | window | default → winner, in the window | what to listen for |
|---|---|---|---|---|---|
| 1 | `9d5781cddb5fe084` | normal | 14.6–29.6 s | 46 → 60 positions, 59 → 77 keys, 13 → 17 chords; no position lost; 43 of the 46 shared positions change lanes | is normal still normal with more notes |
| 2 | `357d2df746e44d49` | hard | 19.1–34.1 s | 86 → 109 positions, 111 → 170 keys, 13 → 40 chords; no position lost; 72 of 86 change lanes | the chords on accents |
| 3 | `f9c2b2ab5d947cee` | expert | 27.4–42.4 s | the same 90 positions; 126 → 145 keys, 31 → 50 chords; 68 of 90 change lanes | chords and lanes alone |
| 4 | `41f60d42a8516530` | expert | 33.3–48.3 s | the same 161 positions, 174 keys and 13 chords; 69 of 161 change lanes (lane use 45/43/43/43 → 43/44/44/43) | lanes alone; hands even |

The counts are the replay's, on this branch. They are within 1 or 2 of H.md's table (clip 1:
45 → 60 positions and 57 → 76 notes there). Counted from the first note at the window's start,
as H's script does, clips 3 and 4 give H's numbers exactly and clips 1 and 2 still differ by 1
or 2. The clips start at the times H printed.

### 2. Piano's onset gap in the default (`dc1c800`)

The coordinator's decision (DECISIONS, 2026-12-12): rule 1 passed and rule 2 won piano on the
Slakh test split with both stem kinds, tied rock, lost nowhere.

- `split`, and so the default, sets `onset_gap_ms: {piano: 35}`, `onset_gap_keep: confidence`,
  `onset_gap_same_position: keep`: `split_onset_gap35_confident_chords`'s piano.
- The profiles kept in step with split's selector block carry it too: `split_one_lane`,
  `split_keys_contour`, `split_keys_piece_melody`, `split_late_floor_off`,
  `split_ridden_taps`. The older candidates (`split_drums_absorb`, `v3_*`, ...) are not kept in
  step and do not.
- `split_no_onset_gap` (new) is `split` without the three keys: the part charts of before
  (BENCHMARK.md rule 4).
- Replayed on three Slakh songs: the piano charts are `split_onset_gap35_confident_chords`'s
  exactly, every other chart is `split_no_onset_gap`'s exactly.
- Tests: `test_the_default_gaps_the_piano_only`; the older profile tests leave the gap keys out
  as they do `keys` and `ride_lane`.

### 3. The whole-song pool (split_v1 0.13.0)

**Why the pool is thin.** On track H's songs the lattice's own events are the drum
transcriber's alone (`adtof_mix`; e.g. `{'drums': 480}` on an osu! song). Every pitched
part is in the split-only layer, which rule 7 never reads. Eligible whole-song positions per
second (medians; heuristic_v1's floors; our events only, no human chart read):

| set | songs | lattice (now) | + the parts, any grid level | beats, 8ths, 16ths | beats, 8ths | floor 0.3 |
|---|---|---|---|---|---|---|
| osu! | 35 | 3.98 | 7.45 | 4.98 | 4.52 | 4.30 |
| StepMania | 22 | 3.88 | 6.13 | 5.24 | 4.75 | 4.56 |
| BMS | 10 | 2.83 | 5.16 | 3.45 | 3.17 | 3.97 |

The parts are those the split charts play (drums, bass, guitar, piano, vocals), over their
own floors (guitar 0.65). Counting every split-only stem, `other` included and with no guitar
floor, the "any level" column would read 10.85, 8.62 and 8.36. No part chart plays the `other`
stem (synths, pads), so `mix_pool` never takes it.

**What was built** (split_v1 0.13.0, `aba127d`; rule 7; all off by default, the default's
charts unchanged):

- `mix_pool: parts`. Each charted part's split-only events join the whole-song candidates as
  that part would take them: over its own floors (`instrument_holds`, so the guitar's 0.65),
  outside its onset gap, and only where the lattice put them on the grid (their own
  `on_grid`; `off_grid` and `late_window` admit a part's events, never the whole song's).
  - They join as taps: their `end_beat` is set aside, so the whole-song charts still hold
    kicks only.
  - The whole-song charts stay on the grid time basis. A note sounds at its grid position,
    within tau of the event, never at Basic Pitch's late time.
  - split.json reports the events each part gave and the positions without a lattice event.
- `mix_pool_divisors`: the grid levels a part's event may join at (its beat's denominator),
  beats and 8ths (`[1, 2]`) by default, `null` for any. On the grid is a loose test for a
  pitched onset: with tau 12 ms and steps down to 36 ms, a stray or late Basic Pitch onset is
  often within tau of a 1/8 or 1/12 position (below).
- `mix_heuristic`: heuristic_v1 settings over `heuristic` for the whole-song charts only (a
  lower `min_confidence`); the parts keep theirs. `heuristic` itself also sets the parts'
  floors, so a lower floor there would move the parts too.
- Profiles, each `split`'s selector block plus the option: `split_mix_parts` (beats and 8ths),
  `split_mix_parts16` (and 16ths), `split_mix_floor03` (floor 0.3).
- For track H: `replay.select(replay.inputs(work_dir), "split", {"mix_pool": "parts"})`, or
  with `"mix_pool_divisors": [1, 2, 4]`, `"mix_heuristic": {"min_confidence": 0.3}`, over any
  other override (H's `win_keys_e7.5` included). Nothing is written to the work dir.
- Tests: `tests/test_mix_pool.py` (the default is the lattice; the parts' on-grid events
  join as taps, with the parts' floors and onset gap; the parts' charts never change; the grid
  levels; `mix_heuristic` reaches the whole-song charts only; the profiles).

**Rule 1 on Tier A.** The bench's gates read the lattice's events, which no selection option
changes. The whole-song notes, replayed on version 7's Tier A work dirs and judged at their
grid times against every truth onset (non-soft items; one onset per keys chord):

| set | pool | expert onsets/s | P 5 / 10 / 20 / 50 ms | p95 / p99 ms |
|---|---|---|---|---|
| tier_a | lattice (`split`) | 2.32 | 0.998 / 1.000 / 1.000 / 1.000 | 1.6 / 3.1 |
| tier_a | parts, beats and 8ths | 2.32 | 0.998 / 1.000 / 1.000 / 1.000 | 1.6 / 3.1 |
| tier_a | parts, to 16ths | 2.32 | 0.997 / 0.999 / 0.999 / 0.999 | 1.6 / 3.1 |
| tier_a | parts, any level | 2.35 | 0.981 / 0.984 / 0.984 / 0.986 | 1.6 / 3.4 |
| tier_a | floor 0.3 | 2.32 | 0.998 / 1.000 / 1.000 / 1.000 | 1.6 / 3.1 |
| tier_a_struct | lattice (`split`) | 5.52 | 0.998 / 0.999 / 1.000 / 1.000 | 1.3 / 2.9 |
| tier_a_struct | parts, beats and 8ths | 5.52 | 0.998 / 0.999 / 1.000 / 1.000 | 1.3 / 2.9 |
| tier_a_struct | parts, to 16ths | 5.54 | 0.996 / 0.997 / 0.998 / 0.998 | 1.3 / 2.9 |
| tier_a_struct | parts, any level | 5.73 | 0.961 / 0.964 / 0.964 / 0.968 | 1.4 / 3.7 |
| tier_a_struct | floor 0.3 | 5.56 | 0.998 / 0.999 / 1.000 / 1.000 | 1.2 / 2.9 |
| tier_a_808 | lattice (`split`) | 5.05 | 1.000 / 1.000 / 1.000 / 1.000 | 0.1 / 0.1 |
| tier_a_808 | parts, beats and 8ths | 5.05 | 1.000 / 1.000 / 1.000 / 1.000 | 0.1 / 0.1 |
| tier_a_808 | parts, to 16ths | 5.05 | 1.000 / 1.000 / 1.000 / 1.000 | 0.1 / 0.1 |
| tier_a_808 | parts, any level | 5.05 | 1.000 / 1.000 / 1.000 / 1.000 | 0.1 / 0.1 |
| tier_a_808 | floor 0.3 | 5.29 | 0.997 / 0.997 / 0.997 / 0.997 | 0.1 / 0.1 |

- Every variant keeps the expert tier's p99 under 4 ms (the gate is 12 ms).
- Tier A shows the problem plainly. The parts add few positions there, and the ones they add
  between 16ths are false. Of the expert notes
  `parts` added at any level (flac items), those on beats and 8ths were all within 10 ms of a
  truth onset (18 of 18). Those on 16ths: 3 of 13. Those on 1/3, 1/6, 1/8 and 1/12 positions:
  2 of 142, a median 55 ms from the nearest onset.
- The bench (`m2m bench`, `--reuse-work` on hard-linked copies of version 7's work dirs). The
  gates are as before, and `split`'s whole-song keys are version 7's.
  - `tier_a` (`aba127d`): every profile passes every gate (event p99 2.17 ms in all four).
    `split` against version 7's `split` (`1ff1bf6`): only piano keys differ (the onset gap,
    part 2; Tier A has no piano truth to gate), every whole-song key is the same.
    `split_mix_parts` keeps note precision at 1.000 at 10 to 50 ms in every tier (only easy's
    and normal's anchored offset moves: other positions, as many); `split_mix_parts16` gives
    expert 0.9988 at 10 ms; `split_mix_floor03` changes precision by under 0.0001 and
    `supported_notes` falls to 0.99 (by definition).
  - `tier_a_struct`: every profile passes; `split` differs from version 7's in piano keys only.
    Expert notes per song 594.3 (`split`), 594.7 (`parts`), 596.5 (`parts16`), 599.2
    (`floor03`); expert precision at 10 ms 0.9994, 0.9994, 0.9972, 0.9994.
  - `tier_a_808`: every profile fails the tempo gate, as every profile did in version 7
    (`sine_150` and `limited_150` read at half tempo); `split` is version 7's key for key.
    `parts` changes only easy's and normal's anchored offset; `floor03` gives 0.9903 to 0.9974
    at 10 ms.
  - Result files: `shared/results/C/<profile>/20261212T07*_aba127d.json`.

**On real music with exact truth** (B's rock renders, 25 songs; the Slakh test split, 32 songs;
separated stems; the whole-song expert tier against every truth onset, at its grid times):

| set | pool | onsets/s | P 5 / 10 / 20 / 50 ms | recall at 10 ms | p95 / p99 ms |
|---|---|---|---|---|---|
| rock | lattice (`split`) | 3.70 | 0.962 / 0.986 / 0.992 / 0.993 | 0.128 | 3.9 / 7.3 |
| rock | parts, beats and 8ths | 4.02 | 0.955 / 0.984 / 0.990 / 0.991 | 0.138 | 4.6 / 8.5 |
| rock | parts, to 16ths | 4.50 | 0.907 / 0.949 / 0.966 / 0.976 | 0.149 | 6.5 / 19.4 |
| rock | parts, to 1/6 | 4.82 | 0.874 / 0.915 / 0.938 / 0.961 | 0.154 | 10.6 / 39.3 |
| rock | parts, any level | 5.64 | 0.775 / 0.820 / 0.864 / 0.948 | 0.162 | 33.5 / 46.0 |
| rock | floor 0.3 | 3.83 | 0.956 / 0.981 / 0.988 / 0.989 | 0.132 | 4.4 / 8.4 |
| Slakh | lattice (`split`) | 2.75 | 0.949 / 0.968 / 0.978 / 0.986 | 0.154 | 3.7 / 18.4 |
| Slakh | parts, beats and 8ths | 3.32 | 0.943 / 0.969 / 0.980 / 0.987 | 0.187 | 4.5 / 15.0 |
| Slakh | parts, to 16ths | 3.70 | 0.906 / 0.946 / 0.966 / 0.974 | 0.203 | 6.8 / 18.2 |
| Slakh | parts, to 1/6 | 3.90 | 0.862 / 0.902 / 0.925 / 0.942 | 0.204 | 9.1 / 25.7 |
| Slakh | parts, any level | 4.66 | 0.743 / 0.794 / 0.831 / 0.915 | 0.214 | 31.7 / 44.4 |
| Slakh | floor 0.3 | 3.06 | 0.934 / 0.960 / 0.972 / 0.984 | 0.170 | 5.1 / 25.3 |

Recall is low in every row because the truth holds every part's onsets and a whole-song chart
plays one of a position's sounds; it is there to show that the added notes are onsets.

- **Beats and 8ths** add 9 % (rock) and 21 % (Slakh) to expert with the precision kept at
  every tolerance: by the matched counts, 95 % and 98 % of the added notes are within 10 ms of
  a truth onset. Easy and normal move by 0.003 or less at 10 ms.
- **16ths** add 22 % and 35 %; 77 % and 88 % of the added notes are true at 10 ms, and rock's
  p99 rises from 7 to 19 ms.
- **Between 16ths** only 32 % and 20 % of the further notes are true. With every level, half
  the added notes are (50 % and 54 %), and Basic Pitch's late times show in p95 (31 to 34 ms):
  the timing cost track H measured for the derived rules.
- **Floor 0.3** adds 4 % and 11 %; 84 % and 89 % of its added notes are true, and Slakh's p99
  rises to 25 ms.
- On track H's songs, the pool grows 1.12 to 1.22 times with beats and 8ths and 1.22 to 1.35
  times with 16ths (medians, table above). Neither closes H's 0.49 to 0.71: of what the parts
  hold on the grid, the rest is mostly not onsets. The lead left: the `other` stem, which no
  part chart plays, and pitched onsets timed well enough to sit at their own position (track
  B's and V's timing work), not between grid levels.

Track H scores `split_mix_parts`, `split_mix_parts16` and `split_mix_floor03` under the timing
gate on BMS keysounds. The default is unchanged.

## Version 7: the whole-song charts on 4 keys by default (2026-12-11)

Brief (coordinator, after the human chose `pattern`: "i want them to feel the notes so the
playing should match what the human expect. thats why i think 3 + 4 is good";
`docs/DECISIONS.md`, main `936caca`):

1. Make `pattern` the default: `split` sets `keys: {rule: pattern}`.
   - Keep the one-lane whole-song charts selectable as a profile (BENCHMARK.md rule 4).
   - Show rule 1 on Tier A: the whole-song ranking keys unchanged, or every move explained.
   - Check that a chord's extra notes never count as notes in chartmetrics or the bench.
   - Check the game export's golden packages, the preview and `m2m run`'s default output.
2. Build a per-part minimum onset gap as an option against the part charts' flams, judged by
   rule 2 on the Slakh test split and B's rock with track H's `flam_rate`. The default stays
   as it is.

### 1. `pattern` is the default (split_v1 0.11.2 `386dc18`, `1ff1bf6`)

**What changed.**

- `split`, and so `default`, which extends it, sets `keys: {rule: pattern}`.
  - The whole-song tiers are on 4 keys, scheme `keys`.
  - Chords have up to 2 keys in easy and normal, and 3 in hard and expert.
  - Lanes only: the notes, their times, holds and ends are the one-lane chart's.
- **Profiles.**
  - `split_one_lane` (new) is `split` without `keys`: the one-lane whole-song charts of before.
  - `split_keys_pattern` is gone: it is `split` now.
  - `split_keys_contour` and `split_keys_piece_melody` repeat split's selector block with their
    own rule.
  - `split_late_floor_off` and `split_ridden_taps` repeat split's block, so they carry `keys`,
    as they carry `ride_lane`.
- **Still one lane:** the whole-song-only profile `holds_kick808_absorb` (`heuristic_v1` alone,
  no Basic Pitch environment). `keys` is a split_v1 option (open item).
- **split_v1 0.11.2 (`386dc18`) changes `contour` and `piece_melody` only.**
  - `contour` used to aim each sound at its height's place between the window's lowest and
    highest sound. It now aims at its height's share of the window's keys (quantile spans over
    the ranked sounds). One low sound that dominates a window, such as a kick under everything,
    no longer pulls every key to the left hand.
  - `piece_melody` had a bug: the piece branch overwrote the rule's aim, so after the first
    drum sound the melody followed the piece lanes too.
  - `pattern` has no aim and is unchanged: 48 cached charts are identical before and after.

**One onset is one onset (`1ff1bf6`).** A `keys` chord is several notes on one event
(FORMAT.md, scheme `keys`).

- Two places read every note as an onset:
  - `chartmetrics.chart_song`: the bench's per-tier keys (note precision, note timing, onset
    support, pacing, density and the hold keys);
  - stage 6's per-chart rows (`offset_ms`, `density_err`, `supported_notes`,
    `repeat_consistency`), which the bench averages.
- Both now read a chart through `metrics.one_per_event`: one note per event, the first.
  That note is the chord's base note, which plays the event.
- **Unchanged:**
  - stage 6's `notes` and the export's note counts still count keys, the notes a player
    presses;
  - `splitmetrics` already merged notes within 20 ms into one onset;
  - subset consistency compares event sets;
  - track H's playability keys read rows, and a chord is one row.

What the double count would have done: the bench's keys on this round's kept `split` charts,
computed again with `one_per_event` replaced by the identity. Each extra key of a chord had
no truth onset left to match, so it counted as a false note.

| set (items) | note_precision 5 / 10 / 20 / 50 ms | note_timing_p95_ms | density_err | pacing_corr |
|---|---|---|---|---|
| tier_a (33), double-counted | 0.834 / 0.836 / 0.836 / 0.836 | 1.40 | 0.186 | 0.920 |
| tier_a (33), one per event | 0.998 / 1.0 / 1.0 / 1.0 | 1.16 | 0.147 | 0.866 |
| tier_a_struct (6), double-counted | 0.850 / 0.850 / 0.850 / 0.851 | 1.05 | 0.165 | 0.890 |
| tier_a_struct (6), one per event | 0.999 / 1.000 / 1.0 / 1.0 | 0.88 | 0.058 | 0.956 |
| tier_a_808 (5), double-counted | 0.803 / 0.803 / 0.803 / 0.804 | 0.19 | 0.134 | 0.90 |
| tier_a_808 (5), one per event | 1.0 / 1.0 / 1.0 / 1.0 | 0.11 | 0.098 | 0.95 |

**Rule 1 on Tier A.**

- **How it was run.** `split_one_lane`, then `split`, at `1ff1bf6` on one hard-linked copy of
  the Tier A work dirs, so only selection differs. The results are in
  `shared/results/C/split_one_lane/` and `shared/results/C/split/`, timestamps
  `20261211T2309`–`2320`.
- **The result.** Every aggregate key of the two result files is identical, float for float.
  Per item, only `reused_s` (the reused compute time) differs.
- **Values** (the same for both profiles; whole-song charts):

| set | items | note_precision 5 / 10 / 20 / 50 ms | note timing p95 / bias (ms) | density_err | subset / repeat / supported | gate p99 (ms) | gates |
|---|---|---|---|---|---|---|---|
| tier_a | 33 | 0.998 / 1.0 / 1.0 / 1.0 | 1.16 / +0.61 | 0.147 | 1.0 / 0.989 / 1.0 | 2.17 | pass |
| tier_a_struct | 6 | 0.999 / 1.000 / 1.0 / 1.0 | 0.88 / +0.81 | 0.058 | 1.0 / 0.945 / 1.0 | 2.54 | pass |
| tier_a_808 | 5 | 1.0 / 1.0 / 1.0 / 1.0 | 0.11 / +0.27 | 0.098 | 1.0 / – / 1.0 | 3.78 | fail (tempo) |

The 808 set fails the tempo gate under both profiles: sine_150 and limited_150 are detected at
half tempo (BPM error 75). B's `split` runs at `3eb118c` and `a2d76c2` fail it the same way, and
selection does not touch tempo.

**The game export, the preview and `m2m run`.**

- **Golden packages.**
  - `tests/test_beatmap.py` rebuilds every golden package byte for byte, and passes.
  - They are built from synthetic charts, not from the default profile, so none changes.
  - None has a `keys` map yet. `tests/test_keys.py::test_export_carries_keys_and_links` exports
    a keys chart and loads it with the reference loader. A golden `keys` package for readers in
    other languages is track G's to add (open item).
- **`m2m run`** with the default profile and `--export`, on Tier A song_34. It ran in a
  hard-linked copy of the song's work dir, so only selection reran.
  - Exit 0, and validation has no errors.
  - The package has 24 maps; the rounding error is at most 0.497 ms.
  - `full.easy` to `full.expert` are on 4 lanes (scheme `keys`), and every lane is used.
  - They have 43 / 90 / 138 / 143 keys on 38 / 75 / 104 / 104 onsets, with 5 / 15 / 26 / 31
    chords.
  - G's checks raise nothing on them.
  - Against `split_one_lane` on the same song, the four tiers have the same events, note types
    and ends.
- **The preview** (`m2m preview`) of that package, under the node harness with the run's
  audio: all 24 maps load, draw and hover, the script raises no error, and the PCM is verified
  ("sync: sample-accurate").

**Open items (1).**

- **The whole-song-only profile** `holds_kick808_absorb` is still one lane. Keys there need
  `keys` in `heuristic_v1`, or a whole-song-only mode of split_v1.
- **A golden package with a `keys` map** (chords on one event) belongs in track G's
  conformance set.
- **`pattern`'s settings** (`max_keys`, chord shares, weights) are still guesses. Track H tunes
  them by grid search toward the human 4K charts, once the coordinator says which game to
  match.

### 2. Flams in the part charts (split_v1 0.12.0 `7a733e4`, 0.12.1 `69bf810`)

**The problem.** On a81b5118d2d1c49a the guitar's own expert chart, which is in the default,
keeps Basic Pitch onsets 14 to 33 ms apart. Track H's `flam_rate` counts a note 1 to 35 ms after
a note on another lane, per 100 notes. `guitar.expert` has 19.0 and `piano.expert` 3.0; easy
has none. H's human band is 0 in StepMania and at most 1.6 in osu!mania's expert.

**The option** (rule 13 of split_v1; off by default, so `split` is unchanged).

- `onset_gap_ms` sets a gap per part (instrument -> ms). Two onsets of the part no further
  apart than the gap are one onset.
- The part's eligible events are taken in `onset_gap_keep` order (0.12.1):
  - `first`: by time (0.12.0's only order);
  - `confidence`: the most confident first (Basic Pitch's note confidence, then strength);
  - `grid`: the nearest its grid position first (smallest residual, then confidence).
- An event 1 ms to the gap from an event that stays leaves the part's candidates before the
  tiers are chosen. One within 1 ms of those it meets is a chord tone and stays. So no two
  onsets that stay are 1 ms to the gap apart, chord tones included (0.12.1).
- A left-out event on the grid position of the nearest onset that stays is named in that
  onset's note's `merged_events`; one on another position is dropped.
- No time moves. The tier targets come from the part's activity before the gap, and every tier
  chooses from the same candidates, so the tiers nest as before.
- It changes only the charts of the parts it names. On all four Tier B sets, every 35 ms
  profile's whole-song and drums charts are `split`'s, chart for chart.
- With `first`, 0.12.1 gives 0.12.0's notes: 57 Tier B songs were replayed, and only which note
  names a merged event differs. `split` gives the same charts at both versions (1080 charts).
- Not meant for drums: a kit chord's later piece would leave the piece charts too.
- **Profiles**, each `split` with the gap on bass, guitar, piano and vocals:
  - `split_onset_gap20` and `split_onset_gap35` (`first`);
  - `split_onset_gap35_confident` and `split_onset_gap35_grid`.
  - 20 ms is the split metrics' own merge window; 35 ms is the upper end of H's flam window.

**Which onset of a pair is the true one.**

- **Why it matters.** `split_onset_gap35`, with `first`, lost piano on the Slakh test split
  (timing p95 +0.32 ms). Some of the onsets it keeps are early ghosts of the true one.
- **How it was checked.** For each pair it split, a replay asked which onset is within 10 ms of
  a tight true onset of the part.
- **The table** counts the decisive pairs, where exactly one onset is true, and how often each
  pick rule keeps that one:

| part | set | decisive pairs | first | more confident | nearer the grid |
|---|---|---|---|---|---|
| guitar | Slakh, true stems | 118 | 60 | 78 | 57 |
| guitar | Slakh, separated | 144 | 39 | 107 | 42 |
| guitar | rock, true stems | 688 | 429 | 433 | 594 |
| guitar | rock, separated | 510 | 338 | 307 | 415 |
| piano | Slakh, true stems | 130 | 50 | 93 | 102 |
| piano | Slakh, separated | 126 | 63 | 82 | 92 |
| piano | rock, both stem kinds | 55 | 33 | 36 | 47 |
| bass | all four sets | 68 | 23 | 48 | 19 |

- On rock's guitar, 132 (true stems) and 120 (separated) further pairs have a true onset near
  both: two strokes of a strum, each in the truth.

- **No pick rule is right everywhere.**
  - "First" is right in 59% of guitar, 47% of piano and 34% of bass pairs.
  - "More confident" is right in 63%, 68% and 71%.
  - "Nearer the grid" is right in 76%, 77% and 28%. On Slakh's guitar it is no better than
    "first". Both sets are MIDI renders whose truth sits near the grid; real playing may not.
- Hence the two profiles beside `first`: `split_onset_gap35_confident` and
  `split_onset_gap35_grid`.

**Rule 1 (Tier A).** All four 35 ms and 20 ms profiles pass every part's gate on `tier_a`,
`tier_a_struct` and `tier_a_808`, with `split`'s p99 values (bass expert 11.42, 8.05 and 1.72 ms;
grid's struct bass 8.06 ms). Tier A's parts sit on the grid, so the gap leaves out little. With gap35 (`first`):
1 piano event on `tier_a`, 55 piano (41 on the kept onset's grid position) and 1 bass on
`tier_a_struct`, none on the 808 set.

**Rule 2 (expert tier, each part against `split`).**

- **How it was run.** `split` and each proposal ran on hard-linked copies of B's work dirs
  (`r7_<set>/`; the proposals reran selection only). Results are in
  `shared/results/C/<profile>+<set>+c7/`, and the charts in
  `shared/cache/split/charts/<profile>+<set>+c7/`.
- **The keys.** Paired bootstrap over the songs both files chart:
  - first `part_timing_p95_ms_tight`;
  - then `part_f1_tight_10ms`, except for the Slakh guitar. There tight truth is only 32 to 33%
    of the onsets, so BENCHMARK.md takes `part_f1_10ms` (all truth) as the second key.
- **The table** gives the deciding key's difference (proposal minus `split`) and its 95%
  interval. Gap20 ties `split` on every part and set.

| part | set | gap35 (`first`) | gap35_confident | gap35_grid |
|---|---|---|---|---|
| guitar | Slakh, true | loses: F1 10 −0.009 [−0.017, −0.001] | loses: −0.009 [−0.014, −0.005] | loses: −0.012 [−0.019, −0.004] |
| guitar | Slakh, separated | tied (p95t +3.8 ms [−0.6, +10.5]) | loses: −0.008 [−0.014, −0.002] | loses: −0.016 [−0.033, −0.003] |
| guitar | rock, true | wins: F1t 10 +0.013 [+0.001, +0.027] | tied | wins: +0.017 [+0.003, +0.030] |
| guitar | rock, separated | wins: +0.009 [+0.000, +0.017] | tied | wins: +0.013 [+0.004, +0.022] |
| piano | Slakh, true | loses: p95t +0.32 ms [+0.01, +1.37] | wins: F1t 10 +0.005 [+0.003, +0.008] | wins: +0.006 [+0.002, +0.011] |
| piano | Slakh, separated | tied | wins: +0.004 [+0.001, +0.007] | tied |
| piano | rock, true (7 songs) | tied | tied | tied |
| piano | rock, separated (13) | tied | tied | wins: +0.009 [+0.005, +0.012] |
| bass | Slakh, true | tied | tied | tied |
| bass | Slakh, separated | wins: +0.0010 [+0.0000, +0.0025] | tied | wins: +0.0014 [+0.0005, +0.0028] |
| bass | rock, true | tied | wins: +0.0022 [+0.0009, +0.0038] | tied |
| bass | rock, separated | tied | wins: +0.0019 [+0.0000, +0.0049] | tied |

**Why every 35 ms variant loses the Slakh guitar.**

- 17.7% of the Slakh test split's guitar truth onsets (1298 of 7351) come 20 to 35 ms after
  the previous one. These are strummed chords, rendered as separate notes.
- Only 20 of those pairs are tight truth. On rock, 5.9% are this close.
- The gap makes such a strum one onset, as a human chart writes it, so recall falls.
- On tight truth, which leaves these out, `confident` wins the Slakh guitar: +0.013
  [+0.005, +0.026] with true stems and +0.010 [+0.003, +0.020] separated. `first` wins it only
  with true stems (+0.015 [+0.005, +0.029]); `grid` ties both.
- Rule 2 takes all truth there, because the part's tight truth is under half.

**Part F1 per tier.** `docs/tracks/C/v7-onset-gap-tables.md` has every set and tier: F1 at 5,
10, 20 and 50 ms on all and on tight truth, precision, recall, timing and bleed. On the expert
tier the 35 ms gap:

- raises guitar precision at 50 ms from 0.87–0.92 to 0.91–0.94;
- halves its bleed: 0.080 to 0.032 on rock, 0.056 to 0.032 on separated Slakh;
- lowers recall at 50 ms by 0.007 to 0.037.

Easy barely moves: F1 at 50 ms is within 0.008 of `split` for every part. Normal's guitar loses
up to 0.015 at 50 ms on Slakh (`grid`; 0.011 for `confident`) and up to 0.007 on rock. Piano and
bass in normal stay within 0.005.

| guitar, expert, F1 at 5 / 10 / 20 / 50 ms | Slakh, true | Slakh, separated | rock, true | rock, separated |
|---|---|---|---|---|
| split | 0.321 / 0.534 / 0.655 / 0.770 | 0.263 / 0.449 / 0.569 / 0.678 | 0.371 / 0.609 / 0.734 / 0.860 | 0.280 / 0.518 / 0.627 / 0.762 |
| gap20 | 0.322 / 0.534 / 0.655 / 0.770 | 0.263 / 0.448 / 0.569 / 0.678 | 0.370 / 0.607 / 0.732 / 0.859 | 0.279 / 0.517 / 0.626 / 0.762 |
| gap35 | 0.317 / 0.525 / 0.644 / 0.760 | 0.256 / 0.437 / 0.554 / 0.671 | 0.378 / 0.618 / 0.744 / 0.867 | 0.285 / 0.524 / 0.634 / 0.765 |
| gap35_confident | 0.319 / 0.525 / 0.643 / 0.765 | 0.258 / 0.440 / 0.560 / 0.676 | 0.371 / 0.607 / 0.732 / 0.876 | 0.279 / 0.516 / 0.626 / 0.772 |
| gap35_grid | 0.315 / 0.522 / 0.638 / 0.754 | 0.253 / 0.432 / 0.546 / 0.666 | 0.386 / 0.623 / 0.735 / 0.863 | 0.290 / 0.529 / 0.630 / 0.758 |

| piano, expert, F1 at 5 / 10 / 20 / 50 ms | Slakh, true | Slakh, separated | rock, true | rock, separated |
|---|---|---|---|---|
| split | 0.502 / 0.819 / 0.873 / 0.877 | 0.373 / 0.709 / 0.805 / 0.814 | 0.505 / 0.865 / 0.931 / 0.932 | 0.341 / 0.585 / 0.643 / 0.669 |
| gap35 | 0.502 / 0.820 / 0.875 / 0.883 | 0.374 / 0.710 / 0.809 / 0.822 | 0.506 / 0.865 / 0.931 / 0.932 | 0.344 / 0.590 / 0.650 / 0.681 |
| gap35_confident | 0.506 / 0.824 / 0.879 / 0.883 | 0.374 / 0.712 / 0.812 / 0.822 | 0.506 / 0.865 / 0.931 / 0.932 | 0.344 / 0.589 / 0.651 / 0.681 |
| gap35_grid | 0.507 / 0.825 / 0.878 / 0.883 | 0.377 / 0.713 / 0.813 / 0.822 | 0.506 / 0.865 / 0.931 / 0.932 | 0.346 / 0.594 / 0.652 / 0.681 |

**Flams (track H's `flam_rate`; flammed notes per 100 notes, pooled over the set).**

| part | profile | Slakh, true: normal / hard / expert | Slakh, separated | rock, true | rock, separated |
|---|---|---|---|---|---|
| guitar | split | 1.90 / 1.47 / 3.88 | 1.70 / 1.47 / 4.10 | 2.98 / 2.34 / 5.41 | 2.79 / 2.19 / 4.68 |
| guitar | gap20 | 1.63 / 1.25 / 3.41 | 1.37 / 1.20 / 3.52 | 2.74 / 2.14 / 4.57 | 1.99 / 1.54 / 3.69 |
| piano | split | 0.48 / 0.57 / 1.22 | 0.32 / 0.40 / 1.55 | 0 / 0 / 0.05 | 1.86 / 1.91 / 2.65 |
| bass | split | 0.31 / 0.40 / 0.51 | 0.39 / 0.41 / 0.65 | 0.27 / 0.32 / 0.44 | 0.69 / 0.51 / 0.88 |
| vocals | split | – | 6.67 / 7.06 / 11.70 | – | 2.86 / 3.17 / 7.08 |

- **Every 35 ms profile is at 0.00** in every tier, part and set. Easy has no flams in any
  profile.
- Most of the guitar's flams are 20 to 35 ms apart, so 20 ms leaves most of them. Gap20 takes
  the vocals' rock flams to 0, but the Slakh vocals keep 4.42 in expert.
- **The whole-song 4-key charts** have 0 to 0.03 in every tier.

**The drums: the largest flam source, and not this option's.**

- `split`'s drums charts have 16 to 28 flams per 100 notes in normal, 15 to 27 in hard and
  13.7 to 23.7 in expert (Slakh lowest, rock highest); easy has none. A gap profile changes no
  drums chart.
- 12 to 20 of them per 100 notes are 1 to 5 ms apart: pieces of one kit chord, each timed on
  its own.
- Dropping a piece would break the kit chord and its piece chart.
- What would fix them is judging a kit chord at one time: `keys`-style chords in `drum_kit`
  charts, where the other pieces are the first piece's event's merged sounds on their own lanes.
  That is a contract change, not a selection option (open item).

**Result for the coordinator** (the default is unchanged):

- **Piano: `split_onset_gap35_confident`'s piano passes rules 1 and 2.** It wins the Slakh
  test split with true and with separated stems (F1 tight at 10 ms +0.005 and +0.004, timing
  tied), ties rock (7 and 13 songs) and never loses. Its flams go from 1.2–2.7 per 100 to 0 in
  expert. `grid` passes too, winning Slakh with true stems and rock separated.
  - The setting is `onset_gap_ms: {piano: 35}` with `onset_gap_keep: confidence`. Every other
    chart stays `split`'s.
- **Guitar: no 35 ms variant passes rule 2 on the Slakh test split**, because of the strums
  above. `first` and `grid` win rock; `confident` wins Slakh's tight truth. The guitar's flams
  (a81b5118d2d1c49a's 19 per 100) stay in the default, unless strum notes 20 to 35 ms apart
  become one onset in the part metric's truth too. That is BENCHMARK.md's call: its merge
  window is 20 ms.
- **Bass:** never loses. `confident` wins rock with true and separated stems (+0.002) and ties
  the Slakh test split, so on the ranking set alone it is a tie (rule 3 keeps `split`). Its
  flams are small, 0.4 to 0.9 per 100 in expert.
- **Vocals:** no truth on these sets. 7 to 12 flams per 100 in expert go to 0.
- `onset_gap_keep` is one setting for all parts. A default mixing `confidence` for piano with
  `grid` for guitar would need it per part (a small change).

**Open items (2).**

- The drum flams (above): a contract question for the coordinator.
- The strummed guitar (above): BENCHMARK.md's question.
- `grid` is strong on the renders, but needs real recordings with tight truth to be trusted.
  It is the one pick rule that leans on the grid.

### 3. After the coordinator's chord rule (2026-12-12)

Brief (coordinator, after merging version 7 into main `6099cfe`):

- **The 4-key target is osu!mania 4K.** Its expert chord share is 0.24 to 0.65, above `pattern`'s
  30% cap. Make sure `max_keys` and `chord_share` can reach that range, and say if anything in
  `m2m.keys` caps it lower.
- **Drum flams.** No time moves. A part's notes at one grid position are one chord, and H's
  `flam_rate` will count them so. Nothing for track C, unless the selector hides the grid
  position.
- **The onset gap.** Continue rule 2 for `onset_gap_ms` (the Slakh test split and B's rock;
  part F1 at 5, 10, 20 and 50 ms per tier, with `flam_rate`), report it here, and stop.
- **Then a golden package with a `keys` map** in the beatmap conformance set.

**Flams under the chord rule.**

- **How they were scored.** Every kept chart of part 2 was scored with main's
  `playability.flams` (today's rule, identical to the numbers above), and again with the
  coordinator's rule:
  - a note counts only where an earlier note 1 to 35 ms before it, on another lane, is at
    another grid position (the event's `beat`);
  - same-lane pairs are left to the lane gap, as today.
- **Every table** is in the appendix, `docs/tracks/C/v7-onset-gap-tables.md`.

| expert, per 100 notes | Slakh, true | Slakh, separated | rock, true | rock, separated |
|---|---|---|---|---|
| drums, `split` (normal and hard: 0.00) | 13.66 -> 0.00 | 15.88 -> 0.01 | 23.37 -> 0.02 | 23.69 -> 0.02 |
| guitar, `split` | 3.88 -> 2.35 | 4.10 -> 2.64 | 5.41 -> 2.59 | 4.68 -> 2.25 |
| guitar, gap20 | 3.41 -> 2.17 | 3.52 -> 2.37 | 4.57 -> 2.27 | 3.69 -> 1.98 |
| piano, `split` | 1.22 -> 0.46 | 1.55 -> 0.72 | 0.05 -> 0.00 | 2.65 -> 0.74 |
| bass, `split` | 0.51 -> 0.14 | 0.65 -> 0.25 | 0.44 -> 0.16 | 0.88 -> 0.34 |
| vocals, `split` | - | 11.70 -> 3.80 | - | 7.08 -> 4.42 |
| gap35, `confident`, `grid`: every part but drums | 0 -> 0 | 0 -> 0 | 0 -> 0 | 0 -> 0 |

- **The drums.**
  - A kit chord's pieces carry one beat, so the selector does not hide the grid position. The
    drums' flams go from 14 to 28 per 100 to at most 0.02.
  - Nothing more is needed from track C for the drums.
- **The pitched parts, normal and hard:** every flam was at one grid position, so all go to 0.
- **The pitched parts, expert** keeps flams at different positions (table above).

**What the remaining flams are.**

- **The pairs.** In `split`'s guitar and piano expert charts, most remaining pairs are a note on
  a beat or an 8th, then one 14 to 35 ms later at a beat with denominator 12 or 16 (a 1/48 or
  1/64 note).
- **Why.** The lattice snaps a late strum note, or Basic Pitch's second onset, to its finest
  division. On the exact beat they are two positions. A human chart has no such positions.
- **Scored as cells.** If a note's position is its beat's nearest 16th or triplet 8th
  (whichever is nearer), `split`'s own expert flams per 100 are:

  | part | Slakh, true | Slakh, separated | rock, true | rock, separated |
  |---|---|---|---|---|
  | guitar | 0.16 | 0.19 | 0.52 | 0.55 |
  | piano | 0.04 | 0.09 | 0.00 | 0.36 |
  | bass | 0.04 | 0.05 | 0.10 | 0.06 |
  | vocals | - | 1.46 | - | 1.77 |

  All but the vocals are inside osu!mania's expert band (0 to 1.6).
- **This choice is the coordinator's, with track H:** the exact beat, or a cell.
  - With the exact beat, the guitar keeps 2.3 to 2.6 per 100 in expert, and only a 35 ms gap
    takes them to 0.
  - With a cell, `split` needs no gap for its guitar, piano or bass. The vocals would still
    need it.

**The gap that keeps chords (split_v1 0.12.2, `e948493`).**

- **The option.** `onset_gap_same_position: keep`: an onset on the grid position of an onset
  that stays near it is a chord tone and stays too.
  - Only onsets at another position within the gap leave.
  - The default, `merge`, gives 0.12.1's charts.
- **Why.** 42 to 53% of what the 35 ms gap left out on the Tier B sets sat on its kept onset's
  own grid position, which is a chord under the new rule.
- **Profiles:**
  - `split_onset_gap35_confident_chords` (the most confident onset stays);
  - `split_onset_gap35_grid_chords` (the onset nearest the grid stays).
- **Rule 1 (Tier A):** both pass every part's gate on `tier_a`, `tier_a_struct` and
  `tier_a_808`, with `split`'s p99 values.
- **Rule 2 (expert, against `split`; Slakh guitar on `part_f1_10ms`):**

| part | set | gap35_confident_chords | gap35_grid_chords |
|---|---|---|---|
| guitar | Slakh, true | loses: F1 10 −0.0055 [−0.0092, −0.0019] | loses: −0.0089 [−0.0142, −0.0036] |
| guitar | Slakh, separated | loses: −0.0047 [−0.0087, −0.0007] | loses: −0.0134 [−0.0256, −0.0035] |
| guitar | rock, true | tied (F1t 10 +0.0037 [−0.0021, +0.0092]) | tied (+0.0074 [−0.0021, +0.0156]) |
| guitar | rock, separated | tied (+0.0027 [−0.0011, +0.0061]) | tied (+0.0055 [−0.0003, +0.0109]) |
| piano | Slakh, true | wins: F1t 10 +0.0025 [+0.0010, +0.0043] | tied (+0.0015 [−0.0004, +0.0036]) |
| piano | Slakh, separated | wins: +0.0034 [+0.0014, +0.0058] | loses: p95t +0.35 ms [+0.02, +0.82] |
| piano | rock, true (7 songs) | tied | tied |
| piano | rock, separated (13) | tied | tied |
| bass | Slakh, true | tied | tied |
| bass | Slakh, separated | tied | wins: +0.0011 [+0.0003, +0.0025] |
| bass | rock, true | wins: +0.0007 [+0.0002, +0.0014] | tied |
| bass | rock, separated | tied | tied |

- **What they leave out.** 659 to 1083 events per Tier B set, against 1129 to 1483 for
  `confident`, and none on the kept onset's position. On `tier_a_struct` they leave out 15 and
  14 events, where `confident` leaves out 58.
- **Guitar on Slakh.** Keeping one-position notes nearly halves `confident`'s loss (−0.0055
  and −0.0047, against −0.0091 and −0.0083), but the loss stays. The strum notes the gap still
  merges are the different-position pairs above: a beat and a 1/48 or 1/64 note.
- **Guitar on rock.** The wins of gap35 (`first`) and `grid` turn into ties. Those wins came
  from merging one-position notes. Guitar bleed on rock with true stems: 0.080 in `split`,
  0.032 in `confident`, 0.057 in the `_chords` profiles.
- **Piano.** `confident_chords` passes as `confident` does: it wins the Slakh test split with
  both stem kinds, ties rock and never loses. Its gain is smaller (+0.0025 and +0.0034,
  against +0.0051 and +0.0036), since it keeps the rolled chord tones.
- **Bass.** `confident_chords` wins only rock with true stems (+0.0007).
- **Flams.** Under the chord rule, both profiles are at 0 in every part, tier and set, as
  every 35 ms profile is. Under today's rule they keep their one-position chords, for example
  guitar expert at 1.3 to 2.8 per 100.
- **Part F1 per tier.** The appendix has it for all seven profiles. For example, guitar expert
  F1 at 5 / 10 / 20 / 50 ms on Slakh with true stems: `split` 0.321 / 0.534 / 0.655 / 0.770,
  `confident_chords` 0.320 / 0.528 / 0.649 / 0.766. On rock with true stems: 0.371 / 0.609 /
  0.734 / 0.860 against 0.372 / 0.609 / 0.732 / 0.868.

**Chord share on 4 keys (osu!mania 4K).**

- **The settings.** `m2m.keys` puts no bound on `chord_share` below 1.0 and none on `max_keys`
  below the key count (4).
- **The cap.** A chord can only take a position's voices. A voice is a part, or a drum piece,
  among the sounds the whole-song note names (its `event` and `merged_events`).
- **What the whole-song note names.** The whole-song chart (heuristic_v1, judged on the grid)
  puts a drum hit on most positions and names only the drum sounds merged with it. The notes
  the guitar, piano and bass charts play on that same position stay unnamed: 2800 sounds on
  a81b5118d2d1c49a's 798 expert positions, from 19 ms before the hit to 23 ms after (p5 to
  p95).
- **The measurement.** On the 25 songs of version 6, the positions with two or more named
  voices are 0.64, 0.53, 0.44 and 0.44 of easy to expert (pooled).
  - With `chord_share` 1.0 and `max_keys` 4, expert's median chord share stays at 0.29, and
    the lowest tenth of songs at 0.03.
  - Even a 1 ms lane gap changes nothing.
  - So 11 of the 25 songs cannot reach osu!'s expert band at any setting: their ceiling is
    under 0.24, and for 7 of them 0.11 or less.

**`keys.voices: position` (split_v1 0.12.3, `6052d5b`; off by default).**

- **What it does.** A position's voices also take the sounds the same tier's part charts play
  on its grid position, where no note of the chart names them. FORMAT.md defines
  `merged_events` as "other events at the same grid position this note stands for".
- **What does not change.** No event is added, dropped or moved. A chord key still sounds at
  the position's own event, and every metric still counts one onset per event.
- **The new ceiling.** The positions with two or more voices are 0.83, 0.80, 0.79 and 0.82 of
  easy to expert.

| 25 songs, expert | chord share: median [p10, p90] | songs in 0.24–0.65 | hand balance | anchor rate |
|---|---|---|---|---|
| `pattern` (`named`, default settings) | 0.29 [0.03, 0.30] | 14 | 0.95 | 0.000 |
| `named`, `chord_share` 1.0 | 0.29 [0.03, 0.58] | 11 | 0.94 | 0.000 |
| `position`, default settings | 0.30 [0.28, 0.30] | 24 | 0.96 | 0.000 |
| `position`, `chord_share` 1.0 | 0.82 [0.56, 0.90] | 4 | 0.96 | 0.177 |

- **Reaching the band.** With `position`, `chord_share` sets the expert chord share anywhere up
  to each song's ceiling. The ceiling is 0.53 to 0.97 on 24 of the 25 songs, and 0.14 on one
  song, the one with 7 expert positions. So H's search can reach 0.24 to 0.65.
- **Playability.** No lane-gap or hard violation in any setting. Only near full chord share do
  anchors rise (0.18 at expert).
- **Before it goes into the default:**
  - rule 1 on Tier A (one onset per event, so the whole-song keys should not move);
  - G's checks;
  - H's scores.

**The `keys` golden package (`555dc32`).**

- **What it is.** `tests/fixtures/beatmap/keys/`: the `split_v1` fixture (song_34's derived
  charts) with its whole-song tiers passed through `m2m.keys.assign` under `pattern`, as
  split_v1's default writes them.
- **Its maps:**
  - `full.easy` to `full.expert` are on 4 lanes (scheme `keys`);
  - 9, 12, 21 and 29 notes on 8, 10, 15 and 19 onsets;
  - 1, 2, 3 and 5 chords, up to 3 keys on one event.
- **What a reader must handle.** A chord is several core lines at one `time_ms`, on different
  lanes.
- **Links.** Each chord's first key links its part's note. The extra keys link none here,
  because their part notes are at other times.
- **How it was built.** `python -m m2m.beatmap.conformance --write` rebuilt the set. Every
  other golden package and case is byte-identical, and the Python and TypeScript readers pass
  all of them. `docs/formats/m2m-beatmap.md` now names the case; the format itself is
  unchanged.

**Result for the coordinator** (every default unchanged):

- **Drums: nothing to do.** Under the chord rule they have no flams, because the selector
  keeps each kit chord's one beat.
- **The part charts' flams** under the chord rule are only in expert. Every 35 ms profile takes
  them to 0.
- **Piano passes rule 2 twice:**
  - `split_onset_gap35_confident` (0.12.1), with the larger gain;
  - `split_onset_gap35_confident_chords` (0.12.2), which keeps the one-position chord tones the
    new rule allows.

  Both win the Slakh test split with both stem kinds, tie rock and never lose.
- **Guitar passes with no variant** on the Slakh test split, whose truth times strummed chords
  as separate notes. With the cell reading, `split`'s guitar needs no gap at all (0.16 to 0.55
  per 100).
- **Bass** gains nothing clear on the Slakh test split.
- **Before any default:** decide which reading of "one grid position" `flam_rate` takes. The
  piano setting is `onset_gap_ms: {piano: 35}` with `onset_gap_keep: confidence`, plus
  `onset_gap_same_position: keep` for the `_chords` variant.
- **4 keys:** `chord_share` and `max_keys` had no bound, but the named voices capped expert's
  chord share at a median of 0.29. With `keys.voices: position`, H can tune `pattern` across
  0.24 to 0.65 on every song but one.

**Open items (3).**

- **What "one grid position" means for `flam_rate`:** the exact beat or a cell. The
  coordinator decides with H. It also decides whether the part charts need a gap at all.
- **`keys.voices: position`** waits for H's search before it goes into the default.
- **The strummed guitar truth** (part 2) is still BENCHMARK.md's question.

## Version 6: the whole-song chart on 4 keys (2026-12-11)

Brief (coordinator; the human's decision in `docs/DECISIONS.md`, main `166bbfa`): the whole-song
chart is one lane today (`lanes.scheme: single`). It should play like an osu!mania 4K or
StepMania chart. The task:

- build a 4-lane assignment as an option, with a few lane rules as variants;
- lanes only: no time moves and no note is created (invariant 2);
- decide how simultaneous notes of several parts become chords;
- give it a lanes scheme, carried by the game export;
- make it playable by itself: no two notes on one lane closer than a tier's minimum, no tap on
  a held lane, chord limits per tier (track H's playability keys, its scorecard's family 4);
- make each variant replayable through `m2m.replay` for track H's closeness;
- leave the default as it is;
- report per tier and per variant, and cut one 4K clip per rule on the whole_song_rule windows.

**The default is unchanged.** The new option is `keys` (split_v1 0.11.1, module `m2m.keys`), off
by default. The profiles `split_keys_contour`, `split_keys_piece_melody` and
`split_keys_pattern` are `split` with it on, one rule each. Without the option the charts are
identical to main's (`78c221c`, with `ride_lane` in `split`): 40 cached songs (Tier A, Tier A
808, rock) were replayed with main's code and with this branch, stats included.

### For the human: what to listen to

One clip per rule and song, in `shared/cache/ear_check/2026-12-11/whole_song_keys/<song>/`:
`contour.flac`, `piece_melody.flac`, `pattern.flac`. Each uses the same 12 s window as the
`whole_song_rule` clips (user song 1 from 37 s, RWC_P037 from 22 s, user song 2 from 129 s),
played twice.

- **The chart:** the hard tier of `pulse_lead`, the rule of version 4's `combined.flac`. The
  notes are the ones `v4_pulse_lead` chose; only the keys are new. Hard rather than easy,
  because easy has too few notes in 12 s for the lanes to show a pattern.
- **The clicks:** each key's click is pitched and panned by its lane: lane 0 low and left
  (700 Hz) through lane 3 high and right (2000 Hz). A chord's keys click together, and a hold
  hums at its lane's pitch until it ends. The music plays at the auditions' level (-3 dB).

Listen for whether the keys make sense with the music:

- **`contour`:** the clicks climb and fall with the melody. Drums rank by a nominal height:
  kick low, snare in the middle, cymbals high.
- **`piece_melody`:** the kick stays low and left, the crash high and right, the snare on lane
  2. Hi-hat and ride alternate between lanes 1 and 3, and the melody moves among the lanes
  the drums leave.
- **`pattern`:** the keys spread evenly and alternate hands; pitch barely matters.

Each rule's folder `shared/cache/track_c/v6_<song>_keys_<rule>/` holds:

- `chart.json` (all tiers; stage 6 rerun);
- `audition_keys.hard.flac` (the whole song, with the same clicks);
- `package/preview.html` (track G's preview, which draws the 4 lanes; load `audio.flac` into
  the page to play it).

### What was built (split_v1 0.11.0 `dc4fa18`, 0.11.1 `0db0abb`)

`m2m.keys.assign` takes a whole-song chart and returns a copy on keys. Rule 12 of split_v1
calls it on each whole-song tier after selection, when `keys` is set. It handles both kinds of
whole-song chart: the default's (`heuristic_v1` on the mix, `grid`) and the derived ones of
version 3's rules (`pulse_lead` and the others, `measured`, with `from` links).

- **Positions.** A whole-song note is one position, at its judged time (its beat's sample on
  `grid`, its event's on `measured`). Its sounds (`event`, `merged_events`) belong to voices:
  in a derived chart the part's note each came from, otherwise the stem, and for drums the
  piece.
- **Chords** (next section) give some positions' other voices keys of their own.
- **The search.** A beam search (24 states) walks the positions in time order. Each option is
  a lane for every key, a chord's keys left to right by height. Each rule weights the same
  costs: target lane, direction, jack, hand, anchor, balance, one-handed chord, dropped chord
  key. Two states merge only where every later cost and limit sees them alike.
- **Hard limits**, which no chord key breaks:
  - the tier's lane gap: 400, 250, 150 and 120 ms from easy to expert;
  - nothing on a held lane until 50 ms after the hold ends;
  - `max_keys`.

  A single note always takes its best lane, and a violation it cannot avoid is counted in
  `stats.keys.violations`.
- **Empty lanes.** If a tier leaves a lane empty and has at least 4 keys, the search runs
  again with the balance weight raised and an unused lane preferred, up to 3 times. One Slakh
  song with 5 to 7 whole-song notes needed this.
- **What it reports.** `stats.keys` per chart: the rule, positions, chords, chord keys, chord
  keys dropped and linked, violations, rebalances, lane use and the settings. The selector's
  report gets a `keys` entry per tier.
- **`m2m.keys.measure`** scores a keys chart without a reference:
  - the hard limits above;
  - track H's family 4 with H's thresholds: hard violations, flam rate, gap violations per
    minute, jacks, anchors, chord share, hand balance;
  - the lane contour against the notes' heights.
- **Cost:** on the largest song (200 s), about 3 s for the four tiers of the default's charts
  and 7 s for the derived ones (1585 notes in expert).

### Chords

A chord needs sounds of two or more voices at one position. The selector never adds a note
for one; it only gives keys to sounds the whole-song chart already plays there.

- **Its keys:** the first key follows the position's own event, as the one-lane note did. Each
  extra key is a `tap` that follows the same event, on another lane, and names its voice's
  sounds in `merged_events`. The first note keeps the rest.
  - So a chord's keys are judged at one time. A derived chart's parts sit up to 24 ms apart;
    following their own events would make flams.
  - In a derived chart an extra key also names its part's note (`from`), but only where that
    note is at the key's own time. Track G's exporter refused the first export: a link to a
    note 11 ms away reads as a moved time.
- **How many:** at most 2 keys in easy and normal, 3 in hard and expert (`max_keys`). At most
  15%, 20%, 25% and 30% of a tier's positions (`chord_share`) become chords, those with the
  strongest accents first: downbeats, then beats, then more voices and louder ones.
- **Never a forced violation** (0.11.1): a chord takes no more keys than leave every window of
  the tier's lane gap with 4 keys at most. A fifth key in 120 ms could not keep expert's gap on
  4 lanes. The 25-song run's derived expert charts had 1 to 9 lane-gap violations before this.
- **Why 2 in easy and normal:** a 2-key chord can always be split between the hands, and the
  search prefers that (cost `one_hand`). Track H's family 4 marks only more than 6 keys as a
  hard fault, and H measures the human charts' chord share. The caps are settings (`max_keys`, `chord_share`, per tier) for H's
  search.

### The contract and the export

- **Contract:** `lanes: {count: 4, scheme: "keys"}`. The schema already takes any scheme name,
  and I9 (event and lane unique) holds, since a chord's keys share an event on different
  lanes. FORMAT.md's `lanes` row lists the schemes, so the diff adds `keys` and how a chord is
  written: `docs/tracks/C/keys-scheme-contract.diff` (checked with `git apply --check`; not
  applied).
- **The export (track G's format 1.1)** carries any chart's lanes and scheme. `lanes.scheme`
  is an open enumeration there. The format doc (`docs/formats/m2m-beatmap.md`) and the
  `map.schema.json` description, in both copies, now name `keys`; the format version is
  unchanged. A test exports a derived 4-key chart and checks:
  - four `full.<tier>` maps on 4 lanes, scheme `keys`;
  - chords on distinct lanes;
  - every `from` link resolving (G's `check_links`).
- **The preview** draws `lanes.count` columns. All 9 packages exported with it. Track G's node
  harness ran one package's page (Highway, `pattern`, hard and expert) without errors and
  scheduled one click per note.

### Replaying a variant (for track H)

```python
from m2m import replay

# split's charts, the whole-song tiers on 4 keys by one rule
charts = replay.replay(work_dir, "split_keys_pattern")
# the same, with other settings (m2m.keys.DEFAULTS; a rule's weights can be overridden)
charts = replay.select(
    replay.inputs(work_dir),
    "split",
    {"keys": {"rule": "contour", "max_keys": {"hard": 2}, "weights": {"jack": 1.0}}},
)
# a version 3 rule's derived tiers on keys, with the ladder's curve
tiers = replay.whole_song(
    work_dir, "pulse_lead", {"keys": {"rule": "piece_melody"}, "ladder": {"curve": 0.5}}
)
```

`m2m.keys.measure(chart, events, tempo_map, sample_rate, keys)` gives the intrinsic numbers of
any keys chart. `events` must include the split-only events (`inputs.split_events`).

### Results: 25 songs, two bases, three rules, four tiers

The run covered 25 cached songs: 5 separated rock renders (`tier_b_rock`) and 20 Slakh songs. Each
song ran on two bases: the default's whole-song charts (`split`) and the derived charts of
`v4_pulse_lead`. Every song ran under every rule, at `a5949ec` on a clean tree (a scratch
script around `m2m.replay` and `m2m.keys.measure`). Results:

- **Lanes only.** Every keys chart has the same positions, sounds and holds as its one-lane
  chart; every other chart of the file is unchanged. All 600 charts pass strict validation.
- **Hard limits.** No tap lands on a held lane, no chord exceeds `max_keys`, and track H's hard
  violations are 0 in every tier: one lane at once, holds under 24 ms, more than 6 keys, an
  empty lane.
  - Lane-gap violations are 0 except in 4 places on one song (a81b5118d2d1c49a), the same
    under the three rules. There the `pulse_lead` expert chart has 5 single notes within
    120 ms (Open items).
  - The one-lane `v4` packages raise 183 to 400 `short_gap` warnings in expert. Track G's
    export checks on the 36 whole-song keys maps (3 songs, 3 rules, 4 tiers) raise none.
- **Empty lanes.** One Slakh song (9f4dc8ca5df11d16, 5 to 7 whole-song notes) left a lane empty
  under `contour` and `piece_melody`. The rebalance fills it.
- **Cost.** The selection with keys takes a median 1.1 s per song and rule, all tiers, and at
  most 6.8 s.

Means over the 25 songs. Flams and gaps per minute are the one-lane chart's, so they are the
same under every rule.

- **jacks, fast:** per 100 notes, a note on the lane the previous onset used; fast means under
  twice the tier's gap.
- **anchors:** per 100 keys, a key whose lane took 2 of the previous 3.
- **left:** the left hand's share of the keys (lanes 0 and 1).
- **agree, rev:** where the height moves between successive single keys, the share where the
  lane moves the same way (agree) or the other way (rev).
- **repeat:** where the height repeats, the share where the lane stays.

**Base `split`** (heuristic_v1's whole-song charts; flams 0.03 and gaps 0.07 per minute in
expert, 0 below):

| rule | tier | jacks | fast | anchors | chords | left | agree | rev | repeat |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| contour | easy | 13.6 | 2.5 | 5.4 | 0.12 | 0.64 | 0.99 | 0.00 | 0.50 |
| contour | normal | 11.8 | 2.5 | 4.1 | 0.15 | 0.59 | 0.98 | 0.00 | 0.47 |
| contour | hard | 18.9 | 4.7 | 5.1 | 0.18 | 0.58 | 0.99 | 0.00 | 0.54 |
| contour | expert | 25.1 | 3.4 | 6.7 | 0.20 | 0.58 | 1.00 | 0.00 | 0.68 |
| piece_melody | easy | 11.7 | 1.8 | 4.6 | 0.12 | 0.64 | 0.99 | 0.00 | 0.47 |
| piece_melody | normal | 10.4 | 2.3 | 3.7 | 0.15 | 0.60 | 0.98 | 0.00 | 0.47 |
| piece_melody | hard | 17.1 | 4.1 | 4.3 | 0.18 | 0.58 | 0.99 | 0.00 | 0.51 |
| piece_melody | expert | 24.0 | 3.1 | 6.1 | 0.20 | 0.58 | 1.00 | 0.00 | 0.64 |
| pattern | easy | 11.6 | 0.0 | 0.0 | 0.12 | 0.50 | 0.97 | 0.03 | 0.41 |
| pattern | normal | 9.3 | 0.0 | 0.0 | 0.15 | 0.50 | 0.95 | 0.03 | 0.35 |
| pattern | hard | 12.8 | 0.1 | 0.0 | 0.18 | 0.50 | 0.96 | 0.02 | 0.38 |
| pattern | expert | 18.0 | 0.0 | 0.0 | 0.20 | 0.50 | 0.98 | 0.01 | 0.51 |

**Base `v4_pulse_lead`** (derived; in expert, flams 6.3 to 6.6 per 100 notes and 38.9 gaps
under 35 ms per minute, 0 below):

| rule | tier | jacks | fast | anchors | chords | left | agree | rev | repeat |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| contour | easy | 12.9 | 2.3 | 3.2 | 0.15 | 0.56 | 0.82 | 0.12 | 0.52 |
| contour | normal | 13.6 | 3.3 | 2.9 | 0.19 | 0.61 | 0.86 | 0.05 | 0.48 |
| contour | hard | 22.8 | 7.6 | 1.9 | 0.25 | 0.56 | 0.84 | 0.04 | 0.43 |
| contour | expert | 22.0 | 9.3 | 0.8 | 0.30 | 0.53 | 0.85 | 0.03 | 0.40 |
| piece_melody | easy | 13.4 | 1.9 | 2.9 | 0.15 | 0.56 | 0.82 | 0.11 | 0.49 |
| piece_melody | normal | 13.9 | 2.9 | 2.8 | 0.19 | 0.61 | 0.84 | 0.06 | 0.45 |
| piece_melody | hard | 23.0 | 7.5 | 1.9 | 0.25 | 0.56 | 0.83 | 0.05 | 0.42 |
| piece_melody | expert | 22.3 | 9.2 | 0.8 | 0.30 | 0.53 | 0.83 | 0.04 | 0.37 |
| pattern | easy | 8.2 | 0.0 | 0.0 | 0.15 | 0.51 | 0.80 | 0.15 | 0.35 |
| pattern | normal | 6.7 | 0.0 | 0.0 | 0.19 | 0.50 | 0.84 | 0.09 | 0.33 |
| pattern | hard | 12.8 | 1.2 | 0.0 | 0.25 | 0.50 | 0.76 | 0.09 | 0.31 |
| pattern | expert | 12.6 | 2.7 | 0.0 | 0.29 | 0.50 | 0.72 | 0.14 | 0.33 |

What the tables say:

- **`pattern` plays most evenly.** It halves the fast jacks or better and has no anchors. It
  splits the hands 50/50 and still follows the height 72% to 98% of the time.
- **`contour` and `piece_melody` follow the height more closely.** Their agreement is 0.82 to
  1.00. Reversals are 0 on the default's charts and 0.03 to 0.12 on the derived ones. The cost
  is a lean to the left hand (0.53 to 0.64; kick and bass sit low) and more fast jacks in the
  derived hard and expert tiers (7.5 to 9.3 per 100).
- **They are nearly one rule on these charts.** On the three clip songs, `piece_melody` gives a
  position a different first key than `contour` on only 2% to 9% of positions, in every tier;
  `pattern` does on 47% to 61%. Contour's nominal drum heights already put the kick low and the
  cymbals high. So H's closeness will probably not tell the two apart. `piece_melody` is kept
  because it fixes a drum piece to its lanes, which a song with more drums than melody may
  show.
- **Chord shares** meet the caps on the derived charts. The default's whole-song charts have
  fewer positions with sounds of two voices (at most 2 merged events per note), so every tier
  falls short: 0.12, 0.15, 0.18 and 0.20 against caps of 0.15, 0.20, 0.25 and 0.30.
- **Track H's numbers.** The human band (chord share, jacks, reversals of the human 4K charts)
  is track H's measurement. These are the intrinsic numbers only.

In the clip windows (hard, `pulse_lead`), 74 to 99 keys fall in 12 s. Lane use there is
[15, 16, 23, 21] (user song 1, `contour`) to [22, 21, 21, 23] (Highway, `pattern`). The chord share
is 0.24 to 0.25, and there are no lane-gap violations.

### Open items

- **Flams in the derived expert charts.** `pulse_lead`'s expert tier has 6.3 to 6.6 flams per
  100 notes (successive onsets 1 to 35 ms apart, H's `flam_rate`; a chord's keys count as
  notes), the same under every lane rule. On a81b5118d2d1c49a, the one song with violations
  left, the one-lane expert chart has 323 flams in 1585 notes.
  - 144 of them are two guitar notes 14 to 33 ms apart: the guitar part's own expert chart
    keeps Basic Pitch onsets that close (perhaps one strum detected as several onsets).
  - The rest are between parts: drums and guitar 71, guitar and piano 40, bass and guitar 36.
  - In 4 places on that song, 5 single notes fall within 120 ms. No 4-lane assignment keeps
    expert's gap there, and they are the only lane-gap violations left.
  - Lanes cannot fix them. A minimum gap in the guitar part's chart, or a merge window in
    `derive`, could. Either changes which notes the chart has: a selection change for track H
    to score, not part of this option.
- **Which rule:** track H's closeness to the human 4K charts (lane contour, reversals, jacks,
  chord share against the human band) and the human's ear on the clips. The default stays one
  lane until then.
- **The contract diff** (`docs/tracks/C/keys-scheme-contract.diff`) is the coordinator's.
- **Chord caps:** `max_keys` and `chord_share` per tier are guesses until H's human band.

## Version 5: crash and ride on separate lanes (2026-12-11)

Brief (coordinator, main past `9b0390d`). The human answered two clips:

- **`combined.flac` (`pulse_lead`):** "I like it, but try other option as well". A new track
  will build an external target for the whole-song chart (human-made charts and a closeness
  number) and run these rules against it. So `pulse_lead` stays out of the default, and the
  rules and the replay should be easy to drive from outside.
- **Track E's ridden crash clip (Dream On):** "Long notes, ride stays". Each crash of a ridden
  pattern holds to the next crash, and the ride taps under it stay taps.

On a keyboard a tap cannot sit on the lane being held. So the task:

- the ride goes on the hi-hat's lane, and the crash stays on the cymbal's;
- build against a stub of track E's crash/ride name per cymbal hit (E20);
- a hi-hat and a ride at one position become one note;
- propose where the ride's piece chart goes, as a spec diff;
- report per tier; leave the default as it is.

**The default is unchanged.** The new option is `ride_lane` (split_v1 0.10.1, heuristic_v1
1.4.2), off by default; profile `split_ride_lane` is `split` with it on. With it off, the charts
are identical to main's: 40 cached songs (Tier A, Tier A 808, rock) were replayed with main's
code and with this branch, stats included.

### What was built (split_v1 0.10.0 `76fa5ea`, 0.10.1 `3d1ab24`)

**Where the names come from.** Track E's E20 adds an event field `cymbal`, with value `crash`
or `ride`, on a `cymbal` event; the class stays `cymbal`. Until the spec has the field, E
writes the names in the lattice stats, `35_lattice/lattice.json` → `ring` → `cymbal` =
{event id: `crash` | `ride`}. E confirmed the path and key. The selector reads both
(`m2m.split.cymbal_labels`, `with_cymbal_kinds`), and the field wins. A missing name means
unknown, which goes on the crash's lane. The select stage's cache key includes the lattice's,
so new names invalidate it.

With `ride_lane`:

1. **The ride is its own kit piece** (`m2m.split.drum_piece`) on lane 2, the hi-hat's. A crash,
   or a cymbal without a name, stays on lane 4.
2. **A ride never holds.** The drums chart holds `[kick, cymbal]`; the crash keeps the
   cymbal's place there, and the ride does not.
3. **A drum hold absorbs the hits on its own lane** (heuristic_v1 1.4.1). Before, it absorbed
   its own class, so a crash's hold swallowed the ride taps under it (both class `cymbal`). Now
   they stay, as taps on lane 2.
4. **Easy changes only lanes** (1.4.2). In easy no note starts inside a hold
   (`hold_overlap: none`), so a ride cannot stay under a crash's hold there. Easy keeps the
   class rule and ranks the ride where the cymbal was (`drum_priority`).
5. **A hi-hat and a ride at one position are one note** on lane 2: the ride's, with the
   hi-hat in `merged_events` (the ride ranks before the hi-hat). More generally, two hits on
   one kit lane now merge into that lane's note.
6. **Piece charts.** With `piece_charts` (the version 3 profiles) the ride gets
   `drums.ride.*`, and the kit chart built from the pieces puts it on lane 2.

Other changes:

- **The game export** (track G's format) writes ride maps, `drums.ride.<tier>`. A note's
  `piece` is `ride` when its piece chart says so, or when it is a cymbal note on the ride's lane
  in `stats.lanes.map`. The beatmap note `piece` enum gains `ride`, without a format version
  bump (track G's call). The preview has a ride colour.
- **`m2m.splitmetrics`:** a lane scores against every truth class it carries; the ride's lane
  carries hi-hat and cymbal.
- **Tests:** `tests/test_ride_lane.py` (12 tests) on a ridden pattern, 16 bars of a crash on 1
  and 3 over ride eighths. Crash holds keep the ride taps under them, on two lanes, with 0
  same-lane overlap. The field and the lattice stats give the same charts. Without the option a
  named ride changes nothing. Easy differs only in lanes. Ride piece charts and ride maps are
  written, and a ride map filtered from the kit map partitions it.

### Proposal: the ride gets its own piece chart (`drums.ride.*`)

A piece chart names one physical piece. The ride is a different sound from the hi-hat, and
the human heard it as one. Reasons:

- **I9 stays one simple rule per piece:** a piece chart's events are of the piece's class, and
  a ride chart's are cymbal hits named rides.
- **Lanes are the kit chart's business:** a 6-lane layout later needs no data change, only
  another lane map.
- **The game gets a ride map** to practise the ride alone.

Joining the hi-hat's chart would put two pieces in `drums.hihat.*`. The `hihat` piece would
then have to accept cymbal events named rides, and the piece would no longer name a sound.

The spec diff is `docs/tracks/C/ride-piece-contract.diff` (`git apply` on main). It changes:

- the chart `piece` enum: `ride` added, in the spec and in its `src/m2m/schemas` copy;
- `FORMAT.md`'s `piece` row and I9;
- both validators: I9 with `PIECE_CLASS = {"ride": "cymbal"}`;
- one contract test (a ride chart of cymbal hits is valid, of a kick is not) and one port
  mutation.

Applied to a scratch copy of this branch, the contract, port, ride, derive and beatmap tests
pass (117). Today a ride piece chart fails only the schema's enum (tested). Track E will add,
with its field's diff, the check that a ride chart's events are named `ride`.

### Results: 25 separated rock renders (`tier_b_rock`)

**Setup.** Track B's separated work dirs (`shared/cache/track_b/m_rock_sep_split`, BS-RoFormer
SW stems) were copied with `cp -al` to `shared/cache/track_c/work_v5_rock_mv3` and `_mv2`. Their
lattice was recomputed at `76fa5ea` under main's `split` lattice, with the drum events alone
(`adtof_mix`):

- **`mv3`:** the default ring, a crash needs three of four cues;
- **`mv2`:** `ring.crash.min_votes: 2`, track E's "Long notes" clip.

The charts are split_v1's drums chart (`instruments: [drums]`), replayed with the option off
and on (`m2m.replay`). Both runs used the same names.

**The names are a stub from the truth**, until E20 lands. Each detected cymbal hit takes the
piece of the nearest truth cymbal event within 50 ms, by its General MIDI note (track E's
per-event notes, `shared/cache/track_e/v3/pieces/tier_b_rock.json`): crash, china or splash
make a crash; ride or bell make a ride. Of 1391 detected cymbal hits:

- 719 are rides, all in 6 songs;
- 393 are crashes;
- 182 have no truth cymbal within 50 ms;
- 97 are in songs whose truth names no cymbal.

The last two groups have no name and stay on the crash's lane.

Per tier, over all 25 songs, with the option off → on:

- **Rides to lane 2:** ride notes that were on lane 4 and change lane. No other note changes
  lane.
- **Rides back:** rides that a crash's hold absorbed before and that are now taps; in brackets,
  those under a crash hold in that tier.
- **Crash holds:** holds on lane 4, with their total seconds.
- **Overlap:** a note starting inside a hold on its own lane.

| lattice | tier | notes | rides to lane 2 | rides back | crash holds (s) | overlap |
|---|---|---|---|---|---|---|
| mv3 | easy | 1915 → 1915 | 130 | 2 (0)¹ | 93 → 93 (185) | 0 → 0 |
| mv3 | normal | 5242 → 5327 | 296 | 85 (73) | 122 → 122 (341) | 0 → 0 |
| mv3 | hard | 6785 → 6907 | 393 | 122 (122) | 167 → 167 (376) | 0 → 0 |
| mv3 | expert | 8094 → 8257 | 527 | 163 (163) | 175 → 175 (399) | 0 → 0 |
| mv2 | easy | 1914 → 1914 | 119 | 2 (0)¹ | 103 → 103 (197) | 0 → 0 |
| mv2 | normal | 5177 → 5329 | 227 | 154 (140)² | 133 → 133 (354) | 0 → 0 |
| mv2 | hard | 6759 → 6978 | 296 | 219 (219) | 210 → 209³ (408) | 0 → 0 |
| mv2 | expert | 8022 → 8315 | 397 | 293 (293) | 220 → 219³ (428) | 0 → 0 |

Dream On (`356dd782d0a4`, track E's clip; 84 rides, 35 crashes):

| lattice | tier | notes | rides to lane 2 | rides back | crash holds (s) |
|---|---|---|---|---|---|
| mv3 | easy / normal / hard / expert | 86 / 175 / 215 / 240 → 86 / 178 / 219 / 245 | 19 / 62 / 72 / 73 | 0 / 3 / 4 / 5 | 2 / 2 / 9 / 9 (3 / 3 / 9 / 9) |
| mv2 | easy / normal / hard / expert | 74 / 155 / 188 / 212 → 74 / 178 / 219 / 245 | 15 / 40 / 45 / 45 | 0 / 25 / 31 / 33 | 10 / 10 / 20 / 20 (14 / 14 / 24 / 24) |

Notes:

1. **Easy's 2 rides** replace 2 kicks, on one song (`a85f2ca35ccb`). Before, a harder tier's
   crash hold absorbed those rides, and the tiers nest, so easy took the kick at that
   position. Now the ride is in every tier, and easy ranks it before the kick.
2. **Two toms in normal** (Dream On) go into a note's merged events. At a position with a
   kick, a ride and a tom, normal plays two hits, and the ride that came back takes the tom's
   place.
3. **One hold fewer** was a ride's (1.25 beats, `a85f2ca35ccb`): a ride never holds now, so
   it is a tap.

What the numbers show:

- **The option holds the crash and keeps the ride** exactly where the human's clip asks for
  it. With the "Long notes" lattice the crash holds swallowed 293 ride taps in expert, 33 of
  them in Dream On; with the option they come back on lane 2, and every crash hold stays.
- **Same-lane overlap is 0** in every tier, on both lattices, with the option off and on.
- **No hi-hat and ride sounded together** in these charts (the drummers ride one or the
  other), so nothing merged; the unit test covers the merge.
- **No time moves:** the option changes lanes, and which events notes follow.

**Caveats.** The names come from the truth. E20 will name some hits wrongly. A ride left
without a name stays on the crash's lane, where a crash's hold can absorb it as before.

### The replay, for the external target (`f231315`)

`m2m.replay` replays a selection on a cached work dir, without running an analysis stage:

```python
from m2m import replay

# the charts the select stage would write
charts = replay.replay(work_dir, "split_ride_lane")
# one whole-song rule's tiers: tier -> chart
tiers = replay.whole_song(work_dir, "pulse_lead", {"derive": {"lead_share": 0.6}})
# the inputs (StageInputs), to change before selecting
inp = replay.inputs(work_dir)
charts = replay.select(inp, "split", {"ride_lane": True})
```

- **Parameters:** `params` go over the profile's selector parameters; a key replaces the
  profile's value, as `extends` does. `whole_song` uses `v3_layered`'s piece charts and ladder,
  and merges its `derive` and `ladder` keys key by key: `{"ladder": {"easy_nps": 1.2}}` keeps
  the ratio and the cap.
- **Nothing is written to the work dir:** the selector's reports go to a temporary folder
  unless `out_dir` says otherwise.
- **Checked:** on the 50 runs above (25 songs, two lattices), its charts equal the select
  stage's stored `50_charts`, up to the 6-decimal rounding of stats floats.
- **Caveat:** a later run with other lattice or event settings rewrites the work dir's lattice
  in place, so replay on a `cp -al` copy.
- **The stub:** `replace(inp, events=split.with_cymbal_kinds(inp.events, names))` gives the
  events their names before `select`.
- **The ladder's `curve`** (split_v1 0.10.2, for track H). Track H's first table found the
  ladder's normal and hard at 0.67 and 0.70 of the human charts' density. Tier k of n now sits
  at easy × (expert / easy)^((k / (n − 1))^curve). The default 1 keeps equal ratios; below 1
  the middle tiers get denser while easy and expert stay. On a version 3 rock song with
  `pulse_lead`, curve 0.5 takes normal from 368 to 531 notes and hard from 624 to 759.
  Use `whole_song(w, rule, {"ladder": {"curve": 0.5}})`.

### Open items

- **E20:** track E's classifier writes names at the path read here, after its ring end fix
  (`m2m.ring` 0.3.1). Then the measurement can be rerun on E's names instead of the truth's.
- **The default:** the coordinator's decision, after the human hears E's clip 3
  (`3_crash_holds_ride_taps`).
- **The spec diff** is the coordinator's. The beatmap note `piece` enum gained `ride` without a
  format version bump: track G's call.

## Version 4: one whole-song rule from the human's ear; piece charts and links (2026-12-11)

Brief (coordinator, main `72f682f`; `docs/DECISIONS.md`, "Version 2: the human's ear on
whole-song rules and crash long notes"). The human heard the four version 3 rules in 12 s easy
windows (`shared/cache/ear_check/2026-12-11/whole_song_rule/`) and chose a different one per
song:

- user song 1 37 to 49 s: `pulse_changes`;
- RWC_P037 22 to 34 s: `layered`;
- User song 2 129 to 141 s: "mix of 1 and 3", that is `layered` and `pulse_changes`.

Nobody picked `prominent` or `melody`. The tasks were:

1. one rule that reproduces all three picks, or a measured choice between `layered` and
   `pulse_changes`, with clips at the same windows;
2. track G's two items: piece charts as charts of the file, and `from` on every derived note.

**The default is unchanged.** Everything here ran at `e889d86` on a clean tree unless it names
another commit.

### For the human: the new clip

`pulse_lead` is one rule for all three songs:

- **The pulse:** every kick, snare and crash note.
- **The leader:** per phrase, `layered`'s leading part, chosen only among the parts that are
  not drums (vocals, bass, guitar, piano).
- **Turns:** in each phrase, half of the notes that come first are the pulse's and half the
  leader's, each its best notes first.

The clip of each song is `combined.flac` beside the other four, at the same window and looped
twice like them:

| song | clip |
|---|---|
| user song 1 (37 to 49 s) | `shared/cache/ear_check/2026-12-11/whole_song_rule/user_song_1/combined.flac` |
| RWC_P037 (22 to 34 s) | `shared/cache/ear_check/2026-12-11/whole_song_rule/rwc_p037/combined.flac` |
| User song 2 (129 to 141 s) | `shared/cache/ear_check/2026-12-11/whole_song_rule/user_song_2/combined.flac` |

Whole-song auditions and previews, as for version 3 (`audition_full.<tier>.flac`,
`package/preview.html`), in `shared/cache/track_c/`:

| song | folder |
|---|---|
| user song 1 (150 BPM) | `v4_user_song_1_pulse_lead_bpm150/` |
| RWC_P037 | `v4_rwc_p037_pulse_lead/` |
| User song 2 | `v4_rock_5638e191461f_pulse_lead/` |
| Fortunate Son | `v4_rock_d245dc86a385_pulse_lead/` |

What to listen for:

- **user song 1:** the 808 kicks and the vocal, as in `pulse_changes`, without `layered`'s hi-hat run
  at 44 to 46 s.
- **RWC_P037:** the guitar riff with snare and crashes, as in `layered`. Two kicks come in at
  29 to 32 s, and the vocal notes of `pulse_changes` are gone.
- **User song 2:** the guitar riff and the kick and snare in about equal parts.

### One rule: `pulse_lead` (split_v1 0.9.0, `e889d86`)

**Why the picks differ.** In the three windows the human's choices split on what fills the easy
budget (about 17 notes in 12 s):

- user song 1: `layered` spends five notes on a hi-hat run (43.9 to 46 s). `pulse_changes` plays
  808 kicks, the vocal and the bass there.
- RWC_P037: `layered` plays the guitar riff with snare and crashes. `pulse_changes` plays
  kicks and vocal notes instead.
- User song 2: `layered` is the guitar riff (14 of 17 notes), `pulse_changes` mostly kick
  and snare.

So the human kept the drums' pulse (kick, snare, crash), not the hi-hat, and the leading
melodic part, not the drums as leader. That is "the layered leader over the pulse_changes
backbone", with the leader taken among the parts that are not drums.

**The rule** (`m2m.backends.derive`, rule `pulse_lead`):

1. The pulse: every note of the drums chart whose class is kick, snare or cymbal
   (`pulse_classes`). There is no crash/ride split yet: track E names only `cymbal`.
2. The leader: per phrase, `layered`'s own choice (the part whose best notes score highest,
   kept unless another beats it by 10 %), among the parts other than the drums
   (`lead_exclude`). Its layer bonus is not added: the scores stay as they are.
3. Both come first (they get `rule_lift`). Per phrase they take turns
   (`_interleave`):
   - the pulse's notes in its own score order, and the leader's in its own;
   - each class's rank i is placed at (i + 1/2) / share, with share `lead_share` 0.5 for the pulse;
   - so half of every phrase's first notes are the pulse's and half the leader's.
4. A position both play takes the note of the one that placed it. Everything else is
   version 3's: the ladder, repeats sharing scores and the lift, holds stopping at the next note.

**Overlap with the picks** (easy, the clip windows, Jaccard on events; the rules replayed on
the events of the v3 runs, the ones the human heard):

| window (pick) | n | `layered` | `prominent` | `pulse_changes` | `melody` | `layered` vs `pulse_changes` |
|---|---|---|---|---|---|---|
| user song 1 37 to 49 s (`pulse_changes`) | 17 | 0.36 | 0.31 | **0.62** | 0.48 | 0.48 |
| RWC_P037 22 to 34 s (`layered`) | 14 | **0.65** | 0.07 | 0.33 | 0.03 | 0.33 |
| User song 2 129 to 141 s (both) | 16 | **0.38** | 0.68 | **0.65** | 0.22 | 0.21 |

Notes per part in the windows:

| window | `pulse_lead` | the pick |
|---|---|---|
| user song 1 | kick 7, vocals 10 | `pulse_changes`: kick 7, vocals 6, bass 3, hi-hat 1 |
| RWC_P037 | guitar 6, snare 3, crash 3, kick 2 | `layered`: guitar 6, snare 3, crash 3, bass 1, vocals 1 |
| User song 2 | guitar 6, kick 6, snare 3, crash 1 | `layered`: guitar 14, kick, snare, crash; `pulse_changes`: kick 6, snare 4, guitar 4, bass 2, crash 1 |

- **Each window lands nearest its pick.** In user song 2, the "mix", `pulse_lead` shares
  0.38 with `layered` and 0.65 with `pulse_changes`, against 0.21 between those two.
- **In user song 2 `prominent` is as close (0.68).** That window's `prominent` was already
  a mix of the two (0.38 and 0.65), and the human did not pick it. The window alone does not
  tell `pulse_lead` from `prominent` there; the other two do (0.07 and 0.31).
- **In normal (the same windows) the picture holds:**
  - user song 1: 0.47 with `layered`, 0.71 with `pulse_changes`;
  - RWC_P037: 0.56 and 0.27;
  - User song 2: 0.50 and 0.76.

Over whole songs (easy, all notes), `pulse_lead` sits between the two everywhere:

| song | with `layered` | with `pulse_changes` | `layered` vs `pulse_changes` |
|---|---|---|---|
| user song 1 | 0.47 | 0.52 | 0.38 |
| RWC_P037 | 0.45 | 0.36 | 0.29 |
| User song 2 | 0.50 | 0.65 | 0.36 |
| Fortunate Son (not judged) | 0.40 | 0.58 | 0.27 |

On user song 1's whole song the easy chart is vocals 56 %, kick 38 %. `pulse_changes` is kick 43 %,
vocals 30 %, bass 21 %; `layered` is vocals 57 %, kick 24 %, hi-hat 13 %. The window the human
heard is nearer `pulse_changes` than the whole song is.

**What was tried** (easy windows, Jaccard with `layered` / `pulse_changes`; the pick in bold
must be the larger):

| variant | user song 1 (**P**) | RWC_P037 (**L**) | User song 2 (both) |
|---|---|---|---|
| pulse (kick, snare) and leader first alike, by score, with layer bonus | 0.26 / 0.31 | 0.42 / 0.17 | 0.89 / 0.17 |
| the same without the bonus | 0.31 / 0.36 | 0.35 / 0.35 | 0.74 / 0.27 |
| turns at 0.5, pulse kick and snare | 0.36 / 0.55 | 0.29 / 0.35 | 0.38 / 0.57 |
| turns at 0.5, pulse kick, snare and crash, with bonus | 0.36 / 0.55 | 0.50 / 0.42 | 0.43 / 0.57 |
| the same with `pulse_changes`' changes in the pulse | 0.31 / 0.42 | 0.35 / 0.35 | 0.43 / 0.57 |
| turns at 0.45, without bonus | 0.31 / 0.36 | 0.47 / 0.33 | 0.57 / 0.43 |
| turns at 0.55, without bonus | 0.36 / 0.55 | 0.65 / 0.33 | 0.32 / 0.74 |
| **`pulse_lead`: turns at 0.5, kick, snare and crash, without bonus** | 0.36 / **0.62** | **0.65** / 0.33 | 0.38 / 0.65 |

- **Alike, the leader wins.** The leader has 3 to 5 times as many notes as the pulse (user song 1
  759 against 237), so first-alike becomes `melody` on user song 1 and `layered` on rock.
- **Turns are needed, and so is the crash.** The crash is what RWC_P037's pick plays where
  the kick-and-snare pulse played kicks.
- **The share is a balance, not a fit.** At 0.45 user song 1 loses its lean, at 0.55 Highway to
  Hell leans to `pulse_changes`; 0.5 is the even split the human's "mix" names.
- **Soft or exact turns.** The first version added the turns to the scores, so a strong score
  could still jump a turn. The rule now orders by turn alone. Every window is the same except
  user song 1, which moved from 0.55 to 0.62 with `pulse_changes`.

### Results: the timing cost

**Gates and invariants** (`m2m bench --profile v4_pulse_lead` at `19d9cf4`, clean tree; result
files in `shared/results/C/v4_pulse_lead/` and `v4_pulse_lead+oracle_stems/`):

- **`tier_a` and `tier_a_struct` pass every gate** (timing p99 2.2 and 2.5 ms).
- **`tier_a_808` fails, as today's default and every version 3 rule did.** The tempo stage finds
  75 BPM on `sine_150` and `limited_150` (octave_ok 0.6), which is not selection.
- **No invariant breaks.** My checker gives 0 errors on 33 + 6 + 5 Tier A, 20 Slakh and 5 rock
  charts. It checks that derived notes are source notes with their `from`, that holds are cut,
  that tiers nest (per piece too) and that the drums chart is its pieces'.

**Paired comparison.** Each rule's selection was replayed on the same cached events (the bench
work dirs, main's lattice), so the rules are paired song by song. "Today" is `split` as on main.
Whole-song charts, precision within 5 / 10 / 20 / 50 ms and timing p95:

| set | rule | notes e / x | P easy 5/10/20/50 | p95 e ms | P expert 5/10/20/50 | p95 x ms |
|---|---|---|---|---|---|---|
| Tier A (11) | today | 25 / 78 | 1.000/1.000/1.000/1.000 | 0.2 | 0.998/1.000/1.000/1.000 | 1.5 |
|  | `layered` | 17 / 80 | 0.995/1.000/1.000/1.000 | 1.5 | 0.956/0.969/0.977/0.981 | 1.9 |
|  | `pulse_changes` | 17 / 80 | 0.956/0.989/1.000/1.000 | 3.4 | 0.916/0.958/0.977/0.981 | 7.5 |
|  | `pulse_lead` | 17 / 80 | 0.918/0.984/1.000/1.000 | 7.1 | 0.902/0.954/0.976/0.981 | 7.7 |
| struct (6) | today | 152 / 594 | 1.000/1.000/1.000/1.000 | 0.5 | 0.998/0.999/1.000/1.000 | 1.3 |
|  | `layered` | 102 / 621 | 0.975/0.990/0.995/1.000 | 2.0 | 0.944/0.956/0.958/0.964 | 2.1 |
|  | `pulse_changes` | 102 / 621 | 0.956/0.989/0.998/1.000 | 4.5 | 0.926/0.952/0.957/0.964 | 3.6 |
|  | `pulse_lead` | 102 / 621 | 0.947/0.987/0.995/1.000 | 5.0 | 0.924/0.951/0.956/0.964 | 3.9 |
| Slakh (20) | today | 71 / 135 | 0.934/0.989/0.995/0.996 | 5.0 | 0.873/0.946/0.957/0.962 | 5.5 |
|  | `layered` | 59 / 336 | 0.829/0.926/0.977/0.992 | 11.7 | 0.587/0.701/0.779/0.872 | 29.6 |
|  | `pulse_changes` | 59 / 336 | 0.885/0.955/0.985/0.992 | 7.8 | 0.607/0.711/0.782/0.872 | 29.8 |
|  | `pulse_lead` | 59 / 336 | 0.876/0.940/0.979/0.991 | 10.3 | 0.597/0.704/0.780/0.872 | 29.6 |
| rock (5) | today | 271 / 668 | 0.994/1.000/1.000/1.000 | 2.1 | 0.968/0.989/0.990/0.990 | 3.5 |
|  | `layered` | 184 / 1293 | 0.838/0.946/0.974/0.996 | 9.8 | 0.574/0.694/0.739/0.872 | 36.2 |
|  | `pulse_changes` | 184 / 1293 | 0.928/0.964/0.984/0.997 | 6.4 | 0.595/0.700/0.742/0.874 | 35.9 |
|  | `pulse_lead` | 184 / 1293 | 0.893/0.968/0.990/0.997 | 7.4 | 0.582/0.696/0.740/0.872 | 36.0 |

`pulse_lead` minus each rule, precision within 10 ms (* if the 95 % interval excludes 0):

| set | against | easy | normal | hard | expert |
|---|---|---|---|---|---|
| Tier A (11) | `layered` | -0.016 [-0.033, +0.000] | -0.016 [-0.036, +0.000] | -0.014 [-0.032, +0.000] | -0.015 [-0.025, -0.006]* |
|  | `pulse_changes` | -0.005 [-0.030, +0.016] | +0.000 [+0.000, +0.000] | +0.002 [+0.000, +0.006] | -0.003 [-0.006, +0.000] |
| struct (6) | `layered` | -0.003 [-0.007, +0.000] | -0.005 [-0.011, +0.000] | -0.004 [-0.007, -0.001]* | -0.005 [-0.011, +0.000]* |
|  | `pulse_changes` | -0.002 [-0.011, +0.004] | -0.004 [-0.008, +0.000] | -0.001 [-0.003, +0.000] | -0.001 [-0.002, +0.000] |
| Slakh (20) | `layered` | +0.014 [+0.000, +0.037] | +0.010 [+0.000, +0.026] | +0.003 [-0.002, +0.011] | +0.003 [-0.001, +0.010] |
|  | `pulse_changes` | -0.015 [-0.036, +0.002] | -0.017 [-0.036, -0.001]* | -0.016 [-0.034, -0.001]* | -0.007 [-0.014, -0.001]* |
| rock (5) | `layered` | +0.023 [+0.003, +0.048]* | +0.009 [-0.001, +0.025] | +0.007 [+0.002, +0.015]* | +0.002 [+0.000, +0.005] |
|  | `pulse_changes` | +0.004 [-0.002, +0.011] | -0.011 [-0.021, -0.004]* | -0.012 [-0.023, -0.004]* | -0.004 [-0.007, -0.001]* |

`pulse_lead` minus each rule, timing p95 (ms) (* if the 95 % interval excludes 0):

| set | against | easy | normal | hard | expert |
|---|---|---|---|---|---|
| Tier A (11) | `layered` | +5.6 [+1.0, +6.9]* | +4.5 [+0.2, +5.5]* | +5.0 [+0.4, +6.2]* | +5.8 [+1.7, +6.6]* |
|  | `pulse_changes` | +3.7 [-0.4, +4.7] | -0.0 [-0.5, +1.3] | -0.2 [-0.6, +0.7] | +0.2 [-0.1, +2.3] |
| struct (6) | `layered` | +3.0 [+0.6, +4.0]* | +2.5 [+0.4, +3.6]* | +2.9 [+0.7, +3.7]* | +1.8 [+0.5, +4.2]* |
|  | `pulse_changes` | +0.5 [-0.7, +1.0] | +0.3 [-0.2, +0.9] | +0.3 [-0.1, +0.4] | +0.3 [-0.1, +0.7] |
| Slakh (20) | `layered` | -1.4 [-3.7, -0.4]* | -1.4 [-3.0, -0.0]* | -0.5 [-1.2, +0.4] | +0.0 [-0.2, +0.2] |
|  | `pulse_changes` | +2.5 [-0.6, +3.3] | +2.4 [-0.2, +3.3] | +2.8 [+0.0, +3.6]* | -0.2 [-0.7, +0.3] |
| rock (5) | `layered` | -2.5 [-9.4, +0.1] | -1.5 [-3.7, +0.1] | -2.0 [-2.0, -0.0]* | -0.2 [-0.8, +0.1] |
|  | `pulse_changes` | +1.0 [-5.6, +2.4] | +2.1 [+0.1, +3.3]* | +1.3 [+0.1, +3.6]* | +0.0 [-1.1, +0.3] |

On `tier_a_808` all three rules tie at 10 ms in every tier: 1.000 from easy to hard and 0.988
in expert. `pulse_lead` is lower only at 5 ms: easy 0.992, expert 0.984, against 1.000 and
0.988.

- **Expert plays every position in all three rules.** They differ only in whose note plays a
  position that several parts share: by at most 0.015 at 10 ms (0.05 at 5 ms on Tier A).
- **On Slakh and rock, `pulse_lead` lies between the two rules it combines.** It does so in
  timing p95 in every tier. In precision it does too, except in rock's easy tier at 10 and
  20 ms, where it is the tightest of the three.
  - At 10 ms in easy: Slakh 0.940, between `layered` 0.926 and `pulse_changes` 0.955; rock
    0.968, against 0.946 and 0.964.
  - `pulse_changes` costs least elsewhere: more of its notes are drums, and drum onsets are the
    tight ones.
- **On Tier A, `pulse_lead` costs most at 5 ms**: 0.918 in easy against 0.956 and 0.995. At
  10 ms the gap closes (0.984 against 0.989 and 1.000), and from 20 ms all three tie. The cause
  is the share of pitched notes. Its easy chart takes about 20 % of its notes from bass and
  piano, against 15 % in `pulse_changes` and 4 % in `layered` (which leads with drums there).
  On Tier A the drums are near exact and the pitched onsets a few ms late, as in version 3.
- **Paired, song by song:**
  - On Tier A and struct, `pulse_lead` is looser than `layered` (p95 +2 to +6 ms, every interval
    excludes 0) and ties `pulse_changes` (no interval excludes 0).
  - On Slakh and rock it is tighter than `layered` where the intervals separate them: Slakh p95
    -1.4 ms in easy and normal, rock +0.023 at 10 ms in easy and +0.007 in hard.
  - On Slakh and rock it is looser than `pulse_changes` from normal up: -0.011 to -0.017 at
    10 ms in normal and hard, every interval excluding 0.
  - In easy, the tier the human heard, no interval against `pulse_changes` excludes 0 on any
    set.
- **This is the version 3 finding again.** The derived chart takes each note's time from its
  instrument chart, so a rule costs what its pitched share costs.

### Piece charts and links (track G's two items; split_v1 0.9.0, `7b0a1d5`)

The derivation contract is on main (`2e37ac3`): charts may carry `piece`, notes `from: {chart,
event}`, and I9 checks both. split_v1 with `piece_charts` now writes them:

- **Piece charts are charts of the file.** `drums.<piece>.<tier>`, `instrument` drums, `piece`,
  tier, level, time basis, selector and stats, after the drums charts. A piece with no note in
  any tier is left out. A piece with notes keeps its empty easier tiers (the tom on Highway to
  Hell has notes in expert only), so its maps keep their difficulty index. `stats.pieces` is gone.
- **Every derived note names its source.** A kit note names its piece note, and a whole-song
  note names the instrument note of its tier. `Source.chart` already held the id, so it is one
  line each in `_kit_notes` and `_derived_notes`.
- **The rest of the code sees what it saw before.** `split.group_by_instrument` leaves piece
  charts out unless asked (`pieces=True`). So split metrics, stage 6's main chart and the hold
  rows are unchanged. `split.consecutive_tiers` also pairs each piece's tiers, so stage 6 now
  reports `subset_of_next` per piece.
- **The exporter reads piece charts from the charts list only.** Its `stats.pieces` branch and
  the links it inferred from the derivation's rule are removed: the chart carries both now.
  `source.piece_chart` is no longer written. It stays in the map schema, marked as written only
  by 1.1.0 exporters before this change, so packages already written still validate.
- **Golden packages** (`python -m m2m.beatmap.conformance --write`). Only `split_v1` changed,
  and `cases/sync_mismatch`, which is built from it:
  - Its chart is now in the new shape: piece charts with every tier, and `from` on derived notes.
  - Every note is the same: `conformance.json`, which holds each map's `core_sha256`, did not
    change.
  - The piece maps' `source` is now the piece chart (`drums.kick.easy`, no `piece_chart`; the
    empty `drums.hihat.easy` lost its `filter`).
  - The manifest's title changed. Its two warnings "fewer than 16 notes; exported as the drums
    maps' source" are gone, since canonical piece charts are exported without them. The map
    files' sha256 changed accordingly.
  - `derived`, `example`, `song_34` and `song_tempo_change` are byte for byte the same.
- **End to end.** Tier A song_34 with oracle inputs (`v3_pulse_changes`) gives 24 charts, of
  them 12 piece charts. It validates strictly with 589 links. The package's reader checks the
  same 589 links. Stage 6 finds every piece's tiers nested.

### How the clips and folders were made

- **Every clip and v4 folder is a replay on v3's events.** The selection (split_v1 0.9.0 at
  `e889d86`) ran on the cached lattice events of the v3 runs, the events the human heard. So
  `combined.flac` differs from the other four clips only by its rule.
- **The replay is the run's selection.** On all four songs, `layered` and `pulse_changes`
  replayed this way give v3's audition charts note for note, in every tier. The chart's
  provenance names `v4_pulse_lead` and this commit, and a warning says it is a replay.
- **The cutter reproduces the old clips.** It first cut each existing clip again from its v3
  audition, and every one matched bit for bit.
- **A fresh `m2m run --profile v4_pulse_lead` today does not give these charts.** Its lattice
  is main's, with track E's sustain 0.4.0: the rock renders lose v3's spurious 808 kick holds,
  and RWC_P037's 808 bass notes change. Those runs are kept beside the replays as
  `v4_rwc_p037_pulse_lead_main`, `v4_rock_5638e191461f_pulse_lead_main` and
  `v4_rock_d245dc86a385_pulse_lead_main`.
- **user song 1 could not be run.** My first run after the rebase, under `v3_layered` (which now
  inherits `split`'s new vocal settings), replaced its Basic Pitch cache in my work dir and then
  failed on the stub. Its folder is the replay alone.

### Open items

- **The human's ear on `combined.flac`.** If they choose it, make it the default by setting
  `mix_rule: pulse_lead` with `piece_charts` and `ladder` in `split`, as `v4_pulse_lead` does.
  Its base would then be `split` with track V's vocals, not `split_vocal_fluxpair`.
- **Crash and ride.** The pulse includes every `cymbal`. A ride pattern would be in it too until
  track E names crash and ride apart (also the DECISIONS item on crash long notes).
- **`prominent`** matched the "mix" window as well as `pulse_lead` did. If the human hears no
  difference there, the other two windows still separate them.
- **The version 3 profiles moved with `split`.** They extend `split`, which now carries track
  V's vocals and new Basic Pitch stem settings. So `v3_*` no longer reproduces the version 3 runs;
  `split_vocal_fluxpair` holds their events, and `v4_pulse_lead` extends it.
- **The share 0.5 rests on three windows.** 0.45 and 0.55 each lose one pick (table above). More
  windows judged by ear would say whether a song-level share (for example from the vocal's
  share of the mix) is worth having.
- **The timing cost is upstream, as in version 3.** Pitched onsets are late on Slakh and the
  rock renders, and a rule costs what its pitched share costs.

## Version 3: the human's game design (2026-12-10)

Brief (coordinator, from `docs/DECISIONS.md`, "Version 2: the human's game design"; main
`6f2cf9f`). In the human's words:

- "a one way relation, where the 4 lanes's maps get mapped into a full one which holds the most
  significant/changing notes". This works at two levels ("both levels"): the drum-piece maps
  make the drums chart, and the instrument charts make the whole-song chart.
- "on the full it should get cut but on the split ... same logic to 808s on the full, it should
  stop, but on the lane splitting, there is value of it".

Play is band and single player, both first-class, on a keyboard. Track C's part was the selection
side: the derivation at both levels, 3 or 4 rules for "significant", long notes, four tiers with
a wider spread, and drum holds. **The default is unchanged: the human picks a rule by ear
first.** Every result here ran at `d3d6b35` on a clean tree unless it names another commit.

### For the human: what to listen to

Four candidate rules for the whole-song chart. They play the same number of notes in each tier;
they differ in which notes come first.

| rule | what comes first |
|---|---|
| `layered` | today's notion: per phrase, the part whose best notes score highest |
| `prominent` | per beat, the part you hear loudest at that moment |
| `pulse_changes` | every kick and snare, plus every note where something new starts in its part |
| `melody` | the vocals, else the strongest pitched part (not bass), per bar |

The auditions are click overlays of the whole-song chart, `audition_full.<tier>.flac` for easy,
normal, hard and expert. Each folder also has `package/preview.html`, the beatmap preview (load
the folder's `audio.flac` into the page for sound). The
`layered` folders add the drums chart (`audition_drums.easy.flac`, `audition_drums.expert.flac`),
which is the same under every rule. All under `shared/cache/track_c/`:

| song | folders |
|---|---|
| user song 1 (150 BPM) | `v3_user_song_1_<rule>_bpm150/` |
| RWC_P037 | `v3_rwc_p037_<rule>/` |
| user song 2 (B's render) | `v3_rock_5638e191461f_<rule>/` |
| Fortunate Son (CCR, B's render) | `v3_rock_d245dc86a385_<rule>/` |

Which part plays the easy whole-song chart (notes; easy is about 1 note per second):

| song | `layered` | `prominent` | `pulse_changes` | `melody` |
|---|---|---|---|---|
| user song 1 (159) | drums 61, bass 7, vocals 91 | drums 29, bass 29, vocals 101 | drums 78, bass 33, vocals 48 | drums 11, bass 4, vocals 144 |
| RWC_P037 (45) | drums 15, guitar 22, vocals 5, bass 3 | vocals 24, drums 20, guitar 1 | drums 27, vocals 9, guitar 5, bass 4 | vocals 37, guitar 3, drums 5 |
| User song 2 (181) | guitar 138, drums 41, bass 2 | guitar 87, drums 92, bass 2 | drums 115, guitar 58, bass 8 | guitar 167, drums 14 |
| Fortunate Son (129) | guitar 90, drums 33, bass 6 | guitar 64, drums 65 | drums 94, guitar 23, bass 12 | guitar 122, drums 6, bass 1 |

B's rock renders have no singing: the vocal melody is rendered as an instrument and counted as
`other`, which no part charts, so `melody` falls to the guitar there.

What the numbers say, before you listen:

- **The derived chart is less tight wherever the pitched parts are detected late.** Every note
  of the derived chart is a note of an instrument chart, at that note's time. On Slakh and the
  rock renders the pitched parts' onsets are late: on user song 2 and Fortunate Son the
  median guitar onset is 26 to 29 ms after the true one, the bass 4 to 24 ms, the drums 0.1 to
  0.4 ms. So a rule that puts pitched notes first plays them late. Today's whole-song chart
  picks from the main events and leans on the drums.
- **On Tier A (synthetic songs, detected events) the cost is small**, and
  `prominent` is the closest to today's chart (below).
- **Among the four, `prominent` and `pulse_changes` cost least timing, `melody` the most.**
  On struct `prominent` changes no timing key significantly; on Slakh `pulse_changes` costs
  least (drums come first, and the drums are well timed); on rock the two tie. `prominent`
  keeps repeats best on Tier A and rock.
- **In expert the four play the same positions**: expert takes every one. They differ only in
  which part's note plays a shared position.

### What was built

- **The derivation (`m2m.backends.derive`, split_v1 0.8.x).**
  - A derived chart chooses among the notes of its source charts of the same tier. Every note
    it writes is a source note with the same event, so the same time; it never creates or moves
    a time.
  - Slots are the hardest tier's source notes grouped by grid position. A tier chooses among the
    slots of the tier above that have a source note of its own tier. A slot plays one source
    note in every tier, chosen in the easiest tier that has it, so the tiers nest by event.
  - Pacing is heuristic_v1's: phrases, intensity weights, repeats sharing scores (and, since
    `d3d6b35`, the rule's lift), each tier's target and finest subdivision.
- **Level 1: the drums chart from piece charts (`piece_charts`).**
  - Each kit piece (kick, snare, hi-hat, tom, cymbal) gets its own chart: heuristic_v1 on that
    piece's hits, with the drums' hold settings, and targets from the piece's own activity.
  - The drums chart takes, per tier, positions paced at the drums' targets. At each position it
    plays that tier's piece notes on their lanes, up to `drum_max_hits` (1, 2, 3, 3): first
    those an easier tier played there (so tiers nest), then a held lane, then `drum_priority`.
    Holds keep the piece chart's end, so an 808 goes on through the other lanes.
  - The contract has no piece field, so the piece charts ride in `drums.<tier>`'s
    `stats.pieces`. The beatmap export now takes them as the drum-piece maps
    (`source.piece_chart`; `docs/formats/m2m-beatmap.md` says so). Before, it filtered the kit
    map.
- **Level 2: the whole-song chart from the instrument charts (`mix_rule`).**
  - Single lane, one note per chosen position: the rule's note, then a hold, then the best
    score. The position's other source events go to `merged_events`.
  - A long note keeps its source's end but stops at the next note. It is a tap when that leaves
    less than the tier's minimum (1.5, 1.5, 1, 1 beats). This replaces `hold_absorb` in the
    whole-song chart; lane charts keep absorb with lanes.
- **The rules** (`derive.RULES`). A rule's notes lift their slot's score by 10, more than any
  score, so a phrase's budget takes them first, best score first.
  - `prominent` was first written per bar by mean power. On user song 1 and RWC_P037 the vocals led
    96 % and 94 % of the bars, so it gave the same chart as `melody`. Per beat, by the A-weighted
    level of the loudest 23 ms frame (`74a8fa7`), the vocals lead 60 % of user song 1's beats, the
    bass 25 % and the drums 15 %. On RWC_P037 the vocals lead 61 % and the drums 34 %.
- **The tier ladder (`m2m.ladder`; split_v1 and heuristic_v1 `ladder`).** The same steps for
  every part, drum piece and whole-song chart, from its activity A (eligible positions per
  second):
  - easy: 1 note per second, at most A / 3;
  - expert: A, every eligible position (`all`: no pacing);
  - normal and hard: in equal ratios between, easy × r and easy × r², with
    r = (A / easy)^(1/3).

  Phrase budgets round over the whole tier (`alloc_rounding: total`), so a sparse piece keeps
  its share in easy. Rounding per phrase gave user song 1's snare piece no easy note.
- **Drum holds sit on the drum that rings.**
  - Hold classes are kick, cymbal and hi-hat. A cymbal or hi-hat holds once track E gives it a
    length; none has one yet, so every drum hold today is a kick.
  - `hold_require` (heuristic_v1 1.4.0) lets a kick hold only when its event carries track E's
    808 field. It is ready and unset until E names the field.
  - Until then RWC_P037, with a bass guitar, keeps 5, 6, 20 and 26 kick holds in its drums
    tiers; user song 1, with an 808, has 65 to 178.
- **Fixes on the way.**
  - Pitch-rank lanes could put two chord tones on one lane in expert, so hard played an event
    that expert only merged. Easier tiers now merge such a tone too (`_nest_chords`).
  - The kit lanes did not nest on 2 of 20 Slakh songs: easy played a cymbal alone, and normal
    preferred kick and snare. Each tier now keeps what an easier tier played (`51d3a3c`).
  - Repeated sections now share the rule's lift as they share scores (`d3d6b35`). This changed
    one struct song's easy chart (repeat 0.50 to 0.67); most of the repeat loss below is the
    sources'.
- **Profiles.** Candidates `v3_layered`, `v3_prominent`, `v3_pulse_changes` and `v3_melody`:
  `split` with piece charts, the ladder and a rule. Whole-song alone (no Basic Pitch):
  `holds_kick808_cut` (long notes cut, the old tiers) and `v3_whole_cut` (with the ladder).
- **Tests** (`tests/test_derive.py`, 32). For every rule:
  - derived notes are source notes of the tier;
  - whole-song holds end at their source's end or the next note;
  - tiers nest by event in every part;
  - the drums chart's notes are its piece charts'.

  Also: the export takes the piece charts; the ladder, `all`, total rounding and
  `hold_require` work; kit lanes keep what an easier tier played; repeats share the lift; and
  without the new settings the charts are as before.

### The ladder, measured

Whole-song notes per second, mean over songs (positions / span; `v3_boot.py` replays):

| set | today easy / normal / hard / expert | ladder easy / normal / hard / expert | expert / hard, today → ladder |
|---|---|---|---|
| Tier A (11) | 0.68 / 1.24 / 2.02 / 2.17 | 0.46 / 0.76 / 1.30 / 2.22 | 1.07 → 1.70 |
| struct (6) | 1.44 / 3.00 / 4.99 / 5.94 | 1.00 / 1.82 / 3.29 / 6.19 | 1.19 → 1.88 |
| 808 (5) | 1.52 / 2.75 / 4.79 / 5.60 | 0.99 / 1.79 / 3.16 / 5.73 | 1.17 → 1.81 |
| Slakh (20) | 1.19 / 1.82 / 2.24 / 2.36 | 0.98 / 1.64 / 2.90 / 5.60 | 1.05 → 1.93 |
| rock (5) | 1.42 / 2.82 / 3.71 / 3.74 | 1.00 / 1.91 / 3.62 / 7.09 | 1.01 → 1.96 |
| user song 1 | 1.49 / 2.76 / 3.08 / 3.11 (notes 237 / 440 / 491 / 495) | 1.00 / 1.86 / 3.47 / 6.50 (159 / 297 / 553 / 1035) | 1.01 → 1.87 |
| RWC_P037 | | 1.00 / 2.25 / 5.10 / 11.49 (45 / 101 / 229 / 516) | |

Tier A's easy is under 1 because its click tracks are sparse (A < 3, so easy is A / 3).

Per part, the ladder gives the same steps. User song 1, notes per second:

| part | easy | normal | hard | expert |
|---|---|---|---|---|
| drums | 0.99 | 1.44 | 2.01 | 3.16 |
| bass | 0.47 | 0.69 | 0.99 | 1.44 |
| vocals | 1.00 | 1.58 | 2.46 | 4.53 |

Where a part's notes sit off the grid at fine positions, the lower tiers' finest subdivision
(2, 2, 4) caps them below the target. RWC_P037's vocals reach 1.11 notes per second in normal
against 1.51. Slakh's vocals stem (false notes; Slakh has no singing) reaches 0.11 / 0.12 / 0.35
/ 2.42.

### Results

Gates (rule 1): every candidate passes every Tier A gate on `tier_a` and `tier_a_struct`. On
`tier_a_808` every variant fails, today's default included (`9009eb7`): the tempo stage finds
75 BPM on `sine_150` and `limited_150`, which is not selection. The derived charts break no
invariant on any set (my checker over every chart: derived notes are source notes, holds cut,
tiers nest, the drums chart is its pieces'): 0 errors on 33 + 6 + 5 Tier A, 20 Slakh and 5
rock charts per rule.

Whole-song charts, bench at `d3d6b35` against today's default (`split070_s030` at `9009eb7`;
rock: `split` at `d3d6b35`). Notes per song and precision within 5 / 10 / 20 / 50 ms in expert:

| set | variant | notes e / n / h / x | P@10 e / n / h / x | P x 5 / 10 / 20 / 50 | timing p95 x ms | repeat |
|---|---|---|---|---|---|---|
| Tier A (33) | today | 25/44/73/78 | 1.000/1.000/1.000/1.000 | 0.998/1.000/1.000/1.000 | 1.6 | 0.989 |
|  | `layered` | 17/28/47/79 | 1.000/0.998/0.990/0.978 | 0.964/0.978/0.982/0.985 | 1.9 | 0.935 |
|  | `prominent` | 17/28/47/79 | 1.000/1.000/0.994/0.979 | 0.977/0.979/0.982/0.985 | 1.4 | 0.951 |
|  | `pulse_changes` | 17/28/47/79 | 0.995/0.992/0.984/0.971 | 0.934/0.971/0.982/0.985 | 5.3 | 0.928 |
|  | `melody` | 17/28/47/79 | 0.989/0.991/0.984/0.970 | 0.929/0.970/0.982/0.985 | 5.9 | 0.910 |
| struct (6) | today | 146/305/506/594 | 1.000/1.000/1.000/0.999 | 0.998/0.999/1.000/1.000 | 1.3 | 0.945 |
|  | `layered` | 102/184/330/621 | 0.990/0.995/0.989/0.957 | 0.944/0.957/0.958/0.964 | 2.1 | 0.895 |
|  | `prominent` | 102/184/330/621 | 0.997/0.998/0.991/0.958 | 0.947/0.958/0.959/0.964 | 1.9 | 0.905 |
|  | `pulse_changes` | 102/184/330/621 | 0.989/0.994/0.987/0.952 | 0.928/0.952/0.957/0.964 | 3.5 | 0.898 |
|  | `melody` | 102/184/330/621 | 0.974/0.984/0.982/0.949 | 0.917/0.949/0.956/0.964 | 4.9 | 0.884 |
| Slakh (20) | today | 67/103/128/135 | 0.991/0.984/0.949/0.946 | 0.873/0.946/0.957/0.962 | 5.5 | 0.515 |
|  | `layered` | 58/98/173/334 | 0.925/0.921/0.871/0.704 | 0.588/0.704/0.783/0.876 | 29.6 | 0.499 |
|  | `prominent` | 58/98/173/334 | 0.946/0.943/0.883/0.711 | 0.601/0.711/0.785/0.876 | 29.8 | 0.512 |
|  | `pulse_changes` | 58/98/173/334 | 0.954/0.948/0.891/0.714 | 0.609/0.714/0.785/0.876 | 29.8 | 0.499 |
|  | `melody` | 58/98/173/334 | 0.900/0.906/0.865/0.699 | 0.579/0.699/0.779/0.876 | 29.8 | 0.522 |
| rock (5) | today | 254/510/664/668 | 1.000/1.000/0.990/0.989 | 0.968/0.989/0.990/0.990 | 3.5 | 0.954 |
|  | `layered` | 184/350/662/1292 | 0.945/0.933/0.864/0.694 | 0.575/0.694/0.739/0.872 | 36.2 | 0.765 |
|  | `prominent` | 184/350/662/1292 | 0.951/0.943/0.877/0.698 | 0.602/0.698/0.741/0.872 | 36.0 | 0.804 |
|  | `pulse_changes` | 184/350/662/1292 | 0.965/0.954/0.885/0.700 | 0.596/0.700/0.742/0.874 | 36.0 | 0.766 |
|  | `melody` | 184/350/662/1292 | 0.916/0.908/0.849/0.690 | 0.568/0.690/0.738/0.872 | 36.2 | 0.731 |

Paired bootstrap (1000 draws over songs, candidate minus today's default), the keys that
separate the rules (* if the 95 % interval excludes 0):

| set | key | `layered` | `prominent` | `pulse_changes` | `melody` |
|---|---|---|---|---|---|
| struct | precision_10ms.easy | -0.010 [-0.029, +0.000] | -0.003 [-0.007, +0.000] | -0.011 [-0.027, +0.000] | -0.026 [-0.062, +0.000] |
|  | timing_p95 ms.easy | +1.455 [+0.612, +5.078]* | +1.008 [-0.067, +4.498] | +3.474 [+1.215, +6.520]* | +6.266 [+2.257, +9.463]* |
|  | timing_p95 ms.hard | +1.239 [+0.057, +4.906]* | +0.727 [-0.694, +4.616] | +3.932 [+1.272, +6.326]* | +4.734 [+1.450, +6.480]* |
|  | repeat.easy | -0.085 [-0.144, -0.027]* | -0.073 [-0.119, -0.023]* | -0.063 [-0.115, -0.010]* | -0.105 [-0.194, -0.027]* |
|  | timing_p95 ms.expert | +0.846 [-0.483, +2.320] | +0.619 [-0.873, +2.277] | +2.196 [+0.215, +5.648]* | +3.591 [+0.588, +6.251]* |
| Slakh | precision_10ms.easy | -0.066 [-0.133, -0.023]* | -0.045 [-0.081, -0.014]* | -0.037 [-0.065, -0.012]* | -0.091 [-0.190, -0.031]* |
|  | timing_p95 ms.easy | +7.013 [+2.040, +12.430]* | +4.718 [+1.340, +8.510]* | +2.807 [+0.370, +6.442]* | +9.268 [+2.640, +13.949]* |
|  | timing_p95 ms.hard | +11.882 [+3.545, +15.214]* | +9.159 [+2.692, +14.574]* | +8.592 [+2.464, +14.088]* | +13.048 [+3.388, +15.813]* |
|  | repeat.easy | -0.057 [-0.223, +0.108] | -0.017 [-0.149, +0.075] | -0.036 [-0.149, +0.123] | +0.015 [-0.033, +0.075] |
|  | timing_p95 ms.expert | +24.122 [+19.932, +27.572]* | +24.309 [+20.045, +27.826]* | +24.331 [+20.142, +27.566]* | +24.291 [+20.143, +27.692]* |
| rock | precision_10ms.easy | -0.055 [-0.136, -0.008]* | -0.049 [-0.135, +0.000] | -0.035 [-0.092, -0.002]* | -0.084 [-0.184, -0.013]* |
|  | timing_p95 ms.easy | +7.996 [+3.020, +14.703]* | +4.132 [+1.082, +15.057]* | +4.252 [+1.732, +14.252]* | +14.852 [+4.079, +15.871]* |
|  | timing_p95 ms.hard | +10.320 [+2.675, +17.619]* | +7.929 [+2.270, +17.104]* | +7.959 [+2.514, +16.663]* | +12.430 [+2.854, +18.068]* |
|  | repeat.easy | -0.228 [-0.412, -0.077]* | -0.081 [-0.217, -0.002]* | -0.207 [-0.316, -0.103]* | -0.277 [-0.522, -0.067]* |
|  | timing_p95 ms.expert | +32.629 [+25.154, +36.594]* | +32.422 [+25.147, +36.204]* | +32.430 [+25.898, +36.693]* | +32.660 [+25.098, +36.475]* |

Per instrument (`split_score.py`: precision and recall per tier, F1 in expert), the laddered
parts and the derived drums chart against today's:

**tier_b_slakh_split**: per instrument, easy / normal / hard / expert

| part | variant | sha | P@10 | R@10 | F1 expert 5/10/20/50 ms | notes/song |
|---|---|---|---|---|---|---|
| bass | split070_s030 | 9009eb7 | 0.86/0.87/0.84/0.69 | 0.15/0.25/0.38/0.48 | 0.37/0.57/0.64/0.70 | 23/38/59/91 |
| bass | v3_layered | d3d6b35 | 0.88/0.87/0.84/0.68 | 0.19/0.27/0.37/0.50 | 0.38/0.58/0.65/0.72 | 29/40/59/97 |
| drums | split070_s030 | 9009eb7 | 0.96/0.95/0.93/0.91 | 0.31/0.39/0.47/0.57 | 0.63/0.70/0.73/0.73 | 70/88/109/135 |
| drums | v3_layered | d3d6b35 | 0.96/0.97/0.94/0.91 | 0.17/0.26/0.38/0.58 | 0.63/0.70/0.73/0.74 | 39/57/86/137 |
| guitar | split070_s030 | 9009eb7 | 0.61/0.64/0.62/0.55 | 0.11/0.21/0.32/0.46 | 0.30/0.50/0.60/0.74 | 45/82/129/207 |
| guitar | v3_layered | d3d6b35 | 0.61/0.64/0.63/0.54 | 0.10/0.18/0.31/0.48 | 0.31/0.51/0.61/0.75 | 42/71/122/221 |
| piano | split070_s030 | 9009eb7 | 0.87/0.86/0.85/0.80 | 0.21/0.37/0.57/0.76 | 0.45/0.78/0.86/0.87 | 33/60/95/134 |
| piano | v3_layered | d3d6b35 | 0.88/0.87/0.85/0.80 | 0.24/0.37/0.55/0.82 | 0.47/0.81/0.88/0.90 | 39/59/89/144 |
| vocals | split070_s030 | 9009eb7 | 0.00/0.00/0.00/0.00 | -/-/-/- | 0.00/0.00/0.00/0.00 | 4/6/15/52 |
| vocals | v3_layered | d3d6b35 | 0.00/0.00/0.00/0.00 | -/-/-/- | 0.00/0.00/0.00/0.00 | 5/6/15/82 |

**tier_b_rock_whole**: per instrument, easy / normal / hard / expert

| part | variant | sha | P@10 | R@10 | F1 expert 5/10/20/50 ms | notes/song |
|---|---|---|---|---|---|---|
| bass | split+oracle_stems | d3d6b35 | 0.87/0.88/0.84/0.71 | 0.06/0.12/0.19/0.25 | 0.33/0.37/0.41/0.48 | 39/72/122/195 |
| bass | v3_layered+oracle_stems | d3d6b35 | 0.88/0.88/0.84/0.68 | 0.09/0.12/0.19/0.26 | 0.32/0.38/0.42/0.49 | 54/77/121/207 |
| drums | split+oracle_stems | d3d6b35 | 1.00/1.00/1.00/0.99 | 0.37/0.55/0.74/0.95 | 0.93/0.97/0.97/0.97 | 255/374/501/653 |
| drums | v3_layered+oracle_stems | d3d6b35 | 1.00/1.00/1.00/0.99 | 0.25/0.39/0.62/0.97 | 0.94/0.98/0.98/0.98 | 170/267/419/664 |
| guitar | split+oracle_stems | d3d6b35 | 0.70/0.67/0.58/0.45 | 0.17/0.30/0.39/0.47 | 0.27/0.46/0.61/0.73 | 221/399/601/962 |
| guitar | v3_layered+oracle_stems | d3d6b35 | 0.78/0.68/0.59/0.44 | 0.15/0.24/0.36/0.48 | 0.27/0.46/0.61/0.73 | 171/315/542/977 |
| piano | split+oracle_stems | d3d6b35 | 0.98/0.98/0.98/0.97 | 0.19/0.34/0.52/0.73 | 0.64/0.83/0.85/0.85 | 116/210/324/464 |
| piano | v3_layered+oracle_stems | d3d6b35 | 0.98/0.98/0.98/0.97 | 0.24/0.36/0.52/0.77 | 0.67/0.86/0.88/0.88 | 150/225/322/489 |

Read: the drums chart made from piece charts loses nothing at expert (F1 at 10 ms 0.70 to 0.70
on Slakh, 0.97 to 0.98 on rock) and plays fewer easy notes (39 against 70 per song on Slakh),
since easy is now 1 per second.

Long notes in the whole-song chart: in the derived charts the cut is built in (tested: a hold
ends at its source's end or the next note). For runs without Basic Pitch,
`holds_kick808_cut` changes no timing key: precision and timing p95 are identical to today's on
every set. `v3_whole_cut` moves them only through the ladder's note counts (rock hard precision
at 10 ms 0.990 to 1.000; E-GMD easy 0.859 to 0.889). Holds per song, easy / normal / hard /
expert:

| set | `holds_kick808_absorb` (today) | `holds_kick808_cut` | `v3_whole_cut` |
|---|---|---|---|
| struct | 8.5 / 0.0 / 1.3 / 1.3 | 8.5 / 0.0 / 1.3 / 1.3 | 9.5 / 6.8 / 7.7 / 1.3 |
| 808 | 4.8 / 0.6 / 0.2 / 0.0 | 4.4 / 0.6 / 0.4 / 0.0 | 2.4 / 4.8 / 7.6 / 0.0 |
| rock | 12.6 / 0.2 / 9.6 / 9.6 | 1.8 / 0.6 / 15.4 / 15.4 | 7.0 / 3.0 / 62.2 / 15.4 |

On rock, easy's long notes mostly stop at a note inside them and become taps once cut (easy
notes 254 to 271 per song). Tier A and E-GMD have none. Today's struct and 808 rows ran at
`9009eb7`, the cut rows at `74a8fa7` (these profiles do not use the derivation); rock all at
`d3d6b35`.

### Why the rules cost timing on Slakh and rock

On Slakh `melody`, easy: 146 of 1167 notes are drum hits, 351 pitched notes at a position the
drums also hit, and 670 pitched notes alone. The rule chooses the pitched note, and its time is
the pitched detector's. On the rock renders the pitched onsets are late at the source (median
24 to 29 ms, the bass on Fortunate Son 4 ms). Many fall outside the grid tolerance and out of
every chart: user song 2's bass chart keeps 65 positions in expert against 219 true notes,
41 of them within 10 ms of one. The same lateness makes the instrument charts repeat poorly on rock
(user song 2 guitar 0.22 to 0.44, bass 0.21 to 0.45), and the derived chart inherits it.
Today's whole-song chart is mostly drums and keeps 0.95.

Two ways out, neither built:

- upstream, the pitched onsets' timing (the `bp_attack` bias warns that it is unstable);
- in the derivation, play the best-timed source note at a shared position, keeping the rule's
  choice of positions (about 30 % of Slakh `melody` easy notes).

### Open items

- **The human's pick** (`mix_rule`). Making one the default means `split` gains
  `piece_charts: true`, `ladder` and `mix_rule`, and `cli.WHOLE_SONG_PROFILE` becomes
  `v3_whole_cut`.
- **Contract:** a `piece` field (or `drums.<piece>.<tier>` chart ids), so piece charts stop
  riding in `stats.pieces`. The coordinator's call.
- **Track G's code:** the exporter now takes the selected piece charts
  (`src/m2m/beatmap/export.py`, `build_maps`). G should review it.
- **Track E:** the 808 field's name, to set `hold_require: {kick: {<field>: <value>}}`, and the
  cymbal lengths.
- **Upstream timing:** the rock renders' pitched onsets are 24 to 29 ms late (above).
- **Expert density:** RWC_P037's whole-song expert is 11.5 notes per second, every eligible
  position. `ladder.expert_cap` caps it if the human finds it too much; it is unset.
- **Rock `other`:** the vocal melody of B's renders is `other`, which no part charts.
- **E-GMD** has no Basic Pitch cache for the split charts, so only the whole-song profiles ran
  there (`74a8fa7`): `v3_whole_cut` plays 32 / 46 / 69 / 109 notes per song against
  49 / 70 / 90 / 109, precision at 10 ms in easy 0.889 against 0.859.

## Version 2: the default writes split charts (2026-12-10)

The human said "yes" to `m2m run` writing split charts by default.

- **`profiles/default.yaml` extends `split`.** `split` is `split_bass808`: split_v1 0.6.1 with
  track E's bass-stem 808 notes. Its whole-song charts are `holds_kick808_replace_easy1p5`'s,
  the whole-song-only default of before, which stays selectable under that name.
- **Without Basic Pitch.** Only the split charts need `shared/envs/basic_pitch`. `m2m run`
  now checks the profile's backend environments before it decodes anything. If one is
  missing, it:
  - names the environment and the backend that needs it;
  - prints Basic Pitch's install commands and points to handoff.md, "Backend environments",
    which gives the commands for all four environments the default uses;
  - names `--profile holds_kick808_replace_easy1p5` when only the split charts need the
    missing environment;
  - stops with exit 2, before any work.

  The check lives in the CLI because a backend module's own source is part of its cache key:
  editing those modules would have thrown away every cached Basic Pitch run. Checked on a copy
  of `shared/` without the env, where it stopped at once and wrote nothing. Then I rebuilt
  the env from the printed commands, in a scratch directory. It matched the real env except
  three minor transitive versions (narwhals, platformdirs, protobuf), and a Basic Pitch run on
  `click_160` gave byte-identical output in both envs. A test pins the check and keeps its
  commands identical to the handoff's.
- **Bench fix.** `m2m bench` averaged its pooled chart keys and stage 6's per-chart means over
  every chart, split charts included. Examples are note precision, pacing, `density_err`,
  `subset_consistency`, `repeat_consistency` and `anchored_offset_ms`. A split profile's
  pooled keys were therefore not its whole-song charts', and 14 of the new default's differed
  from the whole-song profile's while every per-tier key was equal. They are now the
  whole-song charts' (`chartmetrics.is_whole_song`), as a split profile's event metrics
  already were (51f8b4a). Split charts keep their per-chart keys.

Benched at `fd155a9`, no oracles. My own hard-linked copy of track E's `work_split_a` was used
with `--reuse-work`, so only the lattice and the selection ran. `M2M_SHARED` pointed at a copy
without the Basic Pitch env, so a cache miss would have failed rather than run Basic Pitch
outside the heavy lock. None missed.

| | tier_a (33) | tier_a_struct (6) |
|---|---|---|
| metric keys shared with `holds_kick808_replace_easy1p5` | 416, all identical | 440, all identical |
| whole-song charts, item by item (`chart.json` against the old profile's `charts.json`) | 33 identical | 6 identical |
| Tier A gates (timing p99) | pass (2.17 ms) | pass (2.54 ms) |
| split charts written | 140 | 48 |
| cost, s per audio minute (default / old) | 454.6 / 449.3 (+1.2 %) | 372.1 / 363.9 (+2.3 %) |
| of which Basic Pitch (`bp_attack`, recorded) | 5.6 | 5.1 |
| peak RSS of the bench process, MB (default / old) | 929 / 708 | 1925 / 1599 |

Cost is the bench's: wall time plus the recorded compute of reused stages. Separation is most
of it, about 312 s per audio minute on tier_a. Peak RSS covers the stages that ran here, the
lattice and the selection, not the reused separation or Basic Pitch. Results:
`shared/results/C/{default,holds_kick808_replace_easy1p5}/*_fd155a9.json`.

## Version 2: taps inside a long note (2026-12-10)

Brief (coordinator, with track E). The human answered two questions:

- "fading 808s are fine": the 20 dB ring-out stands;
- "it should continue": a long note continues through a kick the player hears inside it,
  where the 808 or bass sound goes on.

Track E's `m2m.sustain` 0.3.0 (main `fa7a6e2`) gives such a kick no length, so it becomes a tap
inside the 808 before it. Track C's part was the truth, how each tier treats taps inside a
hold, the split charts' holds, a winner by `bench/BENCHMARK.md`'s rules, and user song 1's changes.
Everything here ran on main's lengths (0.3.0), not on truth lengths.

### Decision

- **Whole-song charts: `holds_kick808_absorb`.** In easy, an 808 holds through the kicks
  inside it. It ties `holds_kick808_replace_easy1p5` on every ranking key: Tier A gates and
  E-GMD (Tier B) are identical. It gives back trap's 18 chorus holds that 0.3.0 had turned into
  taps (struct easy: 5.5 to 8.5 holds per song, hold precision 0.79 to 0.86, recall 0.03 to
  0.07). Rule 3 would keep the simpler variant on a tie. The human's "it should continue"
  decides instead, as the coordinator stated.
- **Split drums: absorb in every tier, with lanes from normal up** (`split_absorb`'s drums).
  This ties `split` on the split ranking keys on Slakh (`part_timing_p95_ms_tight`, then
  `part_f1_tight_10ms`, expert). Hold recall at 50 ms rises from 0.106 to 0.683 on Slakh
  expert, with hold precision 0.40 to 0.54 at 10 ms. Without lanes, any note inside an 808
  (a hi-hat, say) keeps it from holding in normal and up; with lanes, the other pieces stay on
  theirs. Expert drums F1 at 10 ms goes 0.703 to 0.699, not significant: recall falls 0.011,
  significant, as the kicks inside go. The cost is in easy, a tier the rules do not rank: Slakh
  drums easy F1 at 10 ms falls 0.484 to 0.473, significant.
- **Made the default (split_v1 0.7.0, commit 9009eb7).** This covers the whole-song charts
  (`DEFAULT_HOLDS` gains `hold_absorb` in easy, which since 1.3.1 changes nothing on pitched
  parts) and the drums chart (`DEFAULT_INSTRUMENT_HOLDS`).
  `cli.WHOLE_SONG_PROFILE` is now `holds_kick808_absorb`. `split_no_absorb` and
  `holds_kick808_replace_easy1p5` keep the charts of before (rule 4). The coordinator can take
  6e972a3 without 9009eb7.
- **Density floors and refill lose.** Density error rises significantly, hold precision falls
  significantly in hard and expert, and pacing falls. Literally, `split_floor90_drums_absorb`
  wins piano on Slakh expert by timing p95, but only by dropping 7 % of the notes; not adopted
  (below).
- **A fix found on the way (heuristic_v1 1.3.1):** `hold_absorb` now applies to drum holds
  only. On a pitched part, 1.3.0 let a hold absorb every note inside it, because every pitched
  note shares the held note's class.
- **User song 1 at 150 BPM:** the whole-song charts and every chart but drums are unchanged. The
  drums chart gains 61, 115 and 134 holds in normal, hard and expert and loses no tap.

### The truth

- **Ties (`chartmetrics.merge_ties`, agreed with track E).** On the bass stem of synth and
  E-GMD truth (`truth.synth`, `truth.egmd`), a same-pitch note starting within 2 ms of the
  previous one's end continues it. Slakh's renderer re-attacks, so its notes stay apart.
  `truth_sustains` merges ties before anything else. Track E's `long_notes.merge_ties` agrees
  on all 74 truth files. Ties: struct 24 of 1360 bass notes (all in trap), E-GMD none, Slakh 285
  (kept apart).
- **Trap's "2-beat 808s"** are the second half of such a tie: a 1.5-beat note at beat 0 and a
  2-beat note at 1.5, with kicks at 0, 1.5 and 2.5. They count as 24 sounds of 3.5 beats that
  start on the bar's first kick. The kicks at 1.5 and 2.5 are inside the hold, not new 808s.
- **The 808 set's derived ends** (`truth_sustains`, docstring) follow the rule. An 808 starts
  where the bass starts a sound. It ends at the next such start, at 20 dB under its peak, or at
  the audio's end. A kick that starts no bass sound never ends it.
- **Tests:** `test_tied_bass_notes_are_one_sound` (within 2 ms, 3 ms apart, another pitch,
  Slakh, pads) and `test_hold_lane_overlap_counts_the_holds_own_lane`.

### What was tried (heuristic_v1 1.3.0, per tier, all off by default)

| option | what it does |
|---|---|
| `hold_absorb` | a drum hold continues through inner hits of its class (1.3.1: drum holds only). With `lanes` those events go and the rest stay; easier tiers drop them too (subset rule). In a single-lane replace tier, such a note costs nothing in the score test (it still goes) |
| `hold_density_floor` | the tier replaces the taps inside its holds without the score test, while it keeps that share of its notes |
| `hold_refill` | after its holds, the tier takes back as many taps per phrase as they displaced, outside every hold |
| per-tier `hold_budget` | the budget rule per tier |
| split_v1 `instrument_holds` | instrument -> heuristic_v1 settings over `heuristic`, e.g. drums with lanes |

Whole-song profiles each repeat `holds_kick808_replace_easy1p5`'s settings and add their own:

- `holds_kick808_absorb`: absorb in easy;
- `holds_kick808_floor90` and `holds_kick808_floor80`: a floor in normal, hard and expert;
- `holds_kick808_absorb_floor90`;
- `holds_kick808_floor90_refill`.

Split profiles:

- `split_drums_absorb`: drums lanes plus absorb from normal up; whole-song as before;
- `split_absorb`: the above, plus absorb in easy for the whole-song charts and every part;
- `split_floor90_drums_absorb`: a floor of 0.9 for every part but the drums.

### Whole-song results

**tier_a** (33 items)

| variant | tier | holds/song | hold P 5/10/20/50 | hold R 5/10/20/50 | coverage | spill | density_err | density_err_holds |
|---|---|---|---|---|---|---|---|---|
| easy1p5 (before) | easy | 0.0 | -/-/-/- | 0.00/0.00/0.00/0.00 | 0.00 | - | 0.011 | 0.011 |
| easy1p5 (before) | normal | 0.0 | -/-/-/- | 0.00/0.00/0.00/0.00 | 0.00 | - | 0.102 | 0.102 |
| easy1p5 (before) | hard | 0.0 | -/-/-/- | 0.00/0.00/0.00/0.00 | 0.00 | - | 0.110 | 0.110 |
| easy1p5 (before) | expert | 0.0 | -/-/-/- | 0.00/0.00/0.00/0.00 | 0.00 | - | 0.364 | 0.364 |
| **absorb** | easy | 0.0 | -/-/-/- | 0.00/0.00/0.00/0.00 | 0.00 | - | 0.011 | 0.011 |
| **absorb** | normal | 0.0 | -/-/-/- | 0.00/0.00/0.00/0.00 | 0.00 | - | 0.102 | 0.102 |
| **absorb** | hard | 0.0 | -/-/-/- | 0.00/0.00/0.00/0.00 | 0.00 | - | 0.110 | 0.110 |
| **absorb** | expert | 0.0 | -/-/-/- | 0.00/0.00/0.00/0.00 | 0.00 | - | 0.364 | 0.364 |
| floor90 | easy | 0.0 | -/-/-/- | 0.00/0.00/0.00/0.00 | 0.00 | - | 0.011 | 0.011 |
| floor90 | normal | 0.0 | -/-/-/- | 0.00/0.00/0.00/0.00 | 0.00 | - | 0.190 | 0.190 |
| floor90 | hard | 7.3 | 1.00/1.00/1.00/1.00 | 0.00/0.00/0.00/0.00 | 0.00 | 0.10 | 0.196 | 0.153 |
| floor90 | expert | 6.2 | 1.00/1.00/1.00/1.00 | 0.00/0.00/0.00/0.00 | 0.00 | 0.10 | 0.415 | 0.390 |

| variant | pacing_corr | note P 5/10/20/50 | onset support 10 ms | F1 10 ms | gate p99 ms | s per audio min |
|---|---|---|---|---|---|---|
| easy1p5 (before) | 0.866 | 0.998/1.000/1.000/1.000 | 0.986 | 0.676 | 2.17 | 447.6 |
| **absorb** | 0.866 | 0.998/1.000/1.000/1.000 | 0.986 | 0.676 | 2.17 | 447.6 |
| floor90 | 0.804 | 0.999/1.000/1.000/1.000 | 0.985 | 0.676 | 2.17 | 447.6 |
| absorb_floor90 | 0.804 | 0.999/1.000/1.000/1.000 | 0.985 | 0.676 | 2.17 | 448.8 |
| floor80 | 0.801 | 0.999/1.000/1.000/1.000 | 0.985 | 0.676 | 2.17 | 449.1 |
| floor90_refill | 0.804 | 0.999/1.000/1.000/1.000 | 0.985 | 0.676 | 2.17 | 449.2 |

**tier_a_808** (5 items)

| variant | tier | holds/song | hold P 5/10/20/50 | hold R 5/10/20/50 | coverage | spill | density_err | density_err_holds |
|---|---|---|---|---|---|---|---|---|
| easy1p5 (before) | easy | 4.8 | 1.00/1.00/1.00/1.00 | 0.12/0.12/0.12/0.12 | 0.08 | 0.01 | 0.013 | 0.117 |
| easy1p5 (before) | normal | 0.6 | 1.00/1.00/1.00/1.00 | 0.02/0.02/0.02/0.02 | 0.04 | 0.02 | 0.083 | 0.079 |
| easy1p5 (before) | hard | 0.2 | 1.00/1.00/1.00/1.00 | 0.00/0.00/0.00/0.00 | 0.00 | 0.00 | 0.041 | 0.042 |
| easy1p5 (before) | expert | 0.0 | -/-/-/- | 0.00/0.00/0.00/0.00 | 0.00 | - | 0.253 | 0.253 |
| **absorb** | easy | 4.8 | 1.00/1.00/1.00/1.00 | 0.12/0.12/0.12/0.12 | 0.08 | 0.01 | 0.013 | 0.117 |
| **absorb** | normal | 0.6 | 1.00/1.00/1.00/1.00 | 0.02/0.02/0.02/0.02 | 0.04 | 0.02 | 0.083 | 0.079 |
| **absorb** | hard | 0.2 | 1.00/1.00/1.00/1.00 | 0.00/0.00/0.00/0.00 | 0.00 | 0.00 | 0.041 | 0.042 |
| **absorb** | expert | 0.0 | -/-/-/- | 0.00/0.00/0.00/0.00 | 0.00 | - | 0.253 | 0.253 |
| floor90 | easy | 5.0 | 1.00/1.00/1.00/1.00 | 0.13/0.13/0.13/0.13 | 0.09 | 0.01 | 0.051 | 0.061 |
| floor90 | normal | 6.0 | 1.00/1.00/1.00/1.00 | 0.14/0.14/0.14/0.14 | 0.10 | 0.01 | 0.190 | 0.124 |
| floor90 | hard | 8.0 | 1.00/1.00/1.00/1.00 | 0.15/0.15/0.15/0.15 | 0.12 | 0.01 | 0.154 | 0.104 |
| floor90 | expert | 4.4 | 1.00/1.00/1.00/1.00 | 0.08/0.08/0.08/0.08 | 0.08 | 0.01 | 0.299 | 0.278 |

| variant | pacing_corr | note P 5/10/20/50 | onset support 10 ms | F1 10 ms | gate p99 ms | s per audio min |
|---|---|---|---|---|---|---|
| easy1p5 (before) | 0.950 | 1.000/1.000/1.000/1.000 | 0.976 | 0.848 | 3.78 | 444.1 |
| **absorb** | 0.950 | 1.000/1.000/1.000/1.000 | 0.976 | 0.848 | 3.78 | 443.7 |
| floor90 | 0.900 | 1.000/1.000/1.000/1.000 | 0.975 | 0.848 | 3.78 | 444.2 |
| absorb_floor90 | 0.900 | 1.000/1.000/1.000/1.000 | 0.975 | 0.848 | 3.78 | 445.0 |
| floor80 | 0.750 | 1.000/1.000/1.000/1.000 | 0.973 | 0.848 | 3.78 | 444.6 |
| floor90_refill | 0.900 | 1.000/1.000/1.000/1.000 | 0.974 | 0.848 | 3.78 | 445.3 |

**tier_a_struct** (6 items)

| variant | tier | holds/song | hold P 5/10/20/50 | hold R 5/10/20/50 | coverage | spill | density_err | density_err_holds |
|---|---|---|---|---|---|---|---|---|
| easy1p5 (before) | easy | 5.5 | 0.79/0.79/0.79/0.79 | 0.03/0.03/0.03/0.03 | 0.01 | 0.01 | 0.012 | 0.039 |
| easy1p5 (before) | normal | 0.0 | -/-/-/- | 0.00/0.00/0.00/0.00 | 0.00 | - | 0.004 | 0.004 |
| easy1p5 (before) | hard | 1.3 | 1.00/1.00/1.00/1.00 | 0.00/0.00/0.00/0.00 | 0.00 | 0.10 | 0.007 | 0.009 |
| easy1p5 (before) | expert | 1.3 | 1.00/1.00/1.00/1.00 | 0.00/0.00/0.00/0.00 | 0.00 | 0.10 | 0.209 | 0.207 |
| **absorb** | easy | 8.5 | 0.86/0.86/0.86/0.86 | 0.07/0.07/0.07/0.07 | 0.05 | 0.00 | 0.044 | 0.035 |
| **absorb** | normal | 0.0 | -/-/-/- | 0.00/0.00/0.00/0.00 | 0.00 | - | 0.004 | 0.004 |
| **absorb** | hard | 1.3 | 1.00/1.00/1.00/1.00 | 0.00/0.00/0.00/0.00 | 0.00 | 0.10 | 0.007 | 0.009 |
| **absorb** | expert | 1.3 | 1.00/1.00/1.00/1.00 | 0.00/0.00/0.00/0.00 | 0.00 | 0.10 | 0.209 | 0.207 |
| floor90 | easy | 7.5 | 0.84/0.84/0.84/0.84 | 0.06/0.06/0.06/0.06 | 0.04 | 0.00 | 0.031 | 0.036 |
| floor90 | normal | 4.8 | 0.76/0.76/0.76/0.76 | 0.04/0.04/0.04/0.04 | 0.03 | 0.00 | 0.066 | 0.047 |
| floor90 | hard | 13.5 | 0.95/0.95/0.95/0.95 | 0.02/0.02/0.02/0.02 | 0.03 | 0.06 | 0.070 | 0.048 |
| floor90 | expert | 8.3 | 0.92/0.92/0.92/0.92 | 0.01/0.01/0.01/0.01 | 0.01 | 0.06 | 0.241 | 0.232 |
| floor80 | easy | 9.5 | 0.88/0.88/0.88/0.88 | 0.08/0.08/0.08/0.08 | 0.06 | 0.00 | 0.051 | 0.033 |
| floor80 | normal | 9.5 | 0.88/0.88/0.88/0.88 | 0.08/0.08/0.08/0.08 | 0.06 | 0.00 | 0.098 | 0.065 |
| floor80 | hard | 16.2 | 0.93/0.93/0.93/0.93 | 0.04/0.04/0.04/0.04 | 0.05 | 0.05 | 0.100 | 0.070 |
| floor80 | expert | 12.0 | 0.94/0.94/0.94/0.94 | 0.02/0.02/0.02/0.02 | 0.02 | 0.06 | 0.270 | 0.256 |
| floor90_refill | easy | 7.5 | 0.84/0.84/0.84/0.84 | 0.06/0.06/0.06/0.06 | 0.04 | 0.00 | 0.031 | 0.036 |
| floor90_refill | normal | 4.8 | 0.76/0.76/0.76/0.76 | 0.04/0.04/0.04/0.04 | 0.03 | 0.00 | 0.058 | 0.040 |
| floor90_refill | hard | 13.5 | 0.95/0.95/0.95/0.95 | 0.02/0.02/0.02/0.02 | 0.03 | 0.06 | 0.053 | 0.031 |
| floor90_refill | expert | 8.3 | 0.92/0.92/0.92/0.92 | 0.01/0.01/0.01/0.01 | 0.01 | 0.06 | 0.241 | 0.232 |

| variant | pacing_corr | note P 5/10/20/50 | onset support 10 ms | F1 10 ms | gate p99 ms | s per audio min |
|---|---|---|---|---|---|---|
| easy1p5 (before) | 0.956 | 0.999/1.000/1.000/1.000 | 0.970 | 0.705 | 2.54 | 363.6 |
| **absorb** | 0.933 | 0.999/1.000/1.000/1.000 | 0.970 | 0.705 | 2.54 | 363.3 |
| floor90 | 0.859 | 0.999/1.000/1.000/1.000 | 0.969 | 0.705 | 2.54 | 363.4 |
| absorb_floor90 | 0.859 | 0.999/1.000/1.000/1.000 | 0.969 | 0.705 | 2.54 | 365.3 |
| floor80 | 0.821 | 0.999/1.000/1.000/1.000 | 0.969 | 0.705 | 2.54 | 364.2 |
| floor90_refill | 0.865 | 0.999/1.000/1.000/1.000 | 0.969 | 0.705 | 2.54 | 365.8 |

**tier_b_egmd_mix** (Tier B): every variant identical. No sustained truth, no holds; F1 at
10 ms 0.451, note precision 0.558/0.826/0.926/0.976 at 5/10/20/50 ms, pacing 0.519.

Per song on struct, only trap changes under absorb: easy holds 32 to 50 and notes 160 to 124
(the kicks at 1.5 and 2.5 of 18 chorus bars go into the holds). Easy's `density_err` counts
taps only (0.012 to 0.044); counting a hold as 1 + length / 2 notes (`density_err_holds`) it
improves, 0.039 to 0.035.

Hold precision and recall are equal at 5, 10, 20 and 50 ms on Tier A: holds start on true
onsets. E-GMD has no sustained truth, and no variant holds anything there.

Paired bootstrap over songs (1000 draws, candidate minus `holds_kick808_replace_easy1p5`):

- **`absorb`:** no difference clears the 95 % interval on struct (6 songs; easy holds +3.0 per
  song [0, +9], all in trap) or anywhere else.
- **The floors** add hard and expert holds that clear the interval: struct +12.2 and +7.0 per
  song; tier_a +7.3 and +6.2, of 1-beat holds with no sustained truth over 1 beat. They pay
  with:
  - hold precision at 10 ms: hard −0.049 [−0.085, −0.013], expert −0.080 [−0.152, −0.019];
  - density error in normal, hard and expert: +0.03 to +0.09, all significant;
  - pacing correlation: 0.956 to 0.859 on struct.
- **Refill** takes back little. Hard and expert are already at their caps, and an easier tier
  refills only from what the tier above kept.

### Split results

On the 808 set and tier_a no drum tap changes; the drums chart gains holds in hard and expert.
On struct, `split_absorb`'s drums easy holds 33 to 51 (recall 0.27 to 0.76); only easy's taps
change.

`split (0.6.1)` is the `split` profile at `bcd9f10`, the charts `split_no_absorb` gives now;
`drums_absorb` is `split_drums_absorb` (`97211b6`), and `split 0.7.0` is the new default
(`9009eb7`, variant `split070_s030`). `split_floor90_drums_absorb`'s drums equal
`drums_absorb`'s (no floor on drums). `overlap` is the share of holds with a note of another
lane inside. The drums chart's hold truth is the bass part's sustained sounds (the 808 a kick
starts). tier_a has none of a tier's minimum length, so recall is undefined there.

**tier_b_slakh_split (drums)**

| variant | tier | notes | F1 5/10/20/50 | holds | hold P 5/10/20/50 | hold R 5/10/20/50 | coverage | overlap |
|---|---|---|---|---|---|---|---|---|
| split (0.6.1) | easy | 1381 | 0.444/0.484/0.499/0.499 | 52 | 0.42/0.63/0.96/0.98 | 0.11/0.16/0.22/0.22 | 0.24 | 0.00 |
| drums_absorb | easy | 1366 | 0.440/0.480/0.495/0.495 | 60 | 0.40/0.67/0.95/0.97 | 0.12/0.19/0.25/0.26 | 0.27 | 0.00 |
| split 0.7.0 (default) | easy | 1338 | 0.433/0.473/0.488/0.488 | 83 | 0.33/0.63/0.94/0.95 | 0.13/0.25/0.33/0.33 | 0.33 | 0.00 |
| split (0.6.1) | normal | 1688 | 0.514/0.559/0.575/0.575 | 15 | 0.40/0.53/0.93/1.00 | 0.03/0.04/0.07/0.07 | 0.08 | 0.00 |
| drums_absorb | normal | 1668 | 0.509/0.553/0.570/0.571 | 144 | 0.30/0.53/0.94/0.97 | 0.21/0.36/0.55/0.57 | 0.55 | 0.80 |
| split 0.7.0 (default) | normal | 1668 | 0.509/0.553/0.570/0.571 | 144 | 0.30/0.53/0.94/0.97 | 0.21/0.36/0.55/0.57 | 0.55 | 0.80 |
| split (0.6.1) | hard | 2149 | 0.575/0.630/0.653/0.653 | 120 | 0.24/0.42/0.86/0.96 | 0.02/0.05/0.11/0.14 | 0.13 | 0.00 |
| drums_absorb | hard | 2078 | 0.569/0.624/0.647/0.648 | 370 | 0.32/0.53/0.91/0.95 | 0.21/0.36/0.61/0.64 | 0.63 | 0.59 |
| split 0.7.0 (default) | hard | 2078 | 0.569/0.624/0.647/0.648 | 370 | 0.32/0.53/0.91/0.95 | 0.21/0.36/0.61/0.64 | 0.63 | 0.59 |
| split (0.6.1) | expert | 2652 | 0.632/0.703/0.733/0.734 | 96 | 0.23/0.40/0.82/0.95 | 0.01/0.04/0.08/0.11 | 0.10 | 0.00 |
| drums_absorb | expert | 2564 | 0.627/0.699/0.729/0.730 | 393 | 0.33/0.54/0.91/0.95 | 0.23/0.40/0.65/0.68 | 0.67 | 0.67 |
| split 0.7.0 (default) | expert | 2564 | 0.627/0.699/0.729/0.730 | 393 | 0.33/0.54/0.91/0.95 | 0.23/0.40/0.65/0.68 | 0.67 | 0.67 |

**tier_a_struct (drums)**

| variant | tier | notes | F1 5/10/20/50 | holds | hold P 5/10/20/50 | hold R 5/10/20/50 | coverage | overlap |
|---|---|---|---|---|---|---|---|---|
| split (0.6.1) | easy | 911 | 0.366/0.370/0.370/0.370 | 33 | 0.79/0.79/0.79/0.79 | 0.27/0.27/0.27/0.27 | 0.23 | 0.00 |
| drums_absorb | easy | 911 | 0.366/0.370/0.370/0.370 | 33 | 0.79/0.79/0.79/0.79 | 0.27/0.27/0.27/0.27 | 0.23 | 0.00 |
| split 0.7.0 (default) | easy | 875 | 0.354/0.358/0.358/0.358 | 51 | 0.86/0.86/0.86/0.86 | 0.76/0.76/0.76/0.76 | 0.84 | 0.00 |
| split (0.6.1) | normal | 1621 | 0.574/0.576/0.576/0.576 | 0 | -/-/-/- | 0.00/0.00/0.00/0.00 | 0.00 | - |
| drums_absorb | normal | 1621 | 0.574/0.576/0.576/0.576 | 57 | 0.88/0.88/0.88/0.88 | 0.84/0.84/0.84/0.84 | 0.88 | 1.00 |
| split 0.7.0 (default) | normal | 1621 | 0.574/0.576/0.576/0.576 | 57 | 0.88/0.88/0.88/0.88 | 0.84/0.84/0.84/0.84 | 0.88 | 1.00 |
| split (0.6.1) | hard | 2477 | 0.762/0.763/0.763/0.763 | 8 | 1.00/1.00/1.00/1.00 | 0.00/0.00/0.00/0.00 | 0.00 | 0.00 |
| drums_absorb | hard | 2477 | 0.762/0.763/0.763/0.763 | 123 | 0.94/0.94/0.94/0.94 | 0.89/0.89/0.89/0.89 | 0.91 | 0.95 |
| split 0.7.0 (default) | hard | 2477 | 0.762/0.763/0.763/0.763 | 123 | 0.94/0.94/0.94/0.94 | 0.89/0.89/0.89/0.89 | 0.91 | 0.95 |
| split (0.6.1) | expert | 3508 | 0.931/0.933/0.933/0.933 | 8 | 1.00/1.00/1.00/1.00 | 0.00/0.00/0.00/0.00 | 0.00 | 0.00 |
| drums_absorb | expert | 3508 | 0.931/0.933/0.933/0.933 | 123 | 0.94/0.94/0.94/0.94 | 0.89/0.89/0.89/0.89 | 0.91 | 0.95 |
| split 0.7.0 (default) | expert | 3508 | 0.931/0.933/0.933/0.933 | 123 | 0.94/0.94/0.94/0.94 | 0.89/0.89/0.89/0.89 | 0.91 | 0.95 |

**tier_a_808 (drums)**

| variant | tier | notes | F1 5/10/20/50 | holds | hold P 5/10/20/50 | hold R 5/10/20/50 | coverage | overlap |
|---|---|---|---|---|---|---|---|---|
| split (0.6.1) | easy | 199 | 0.389/0.389/0.389/0.389 | 24 | 1.00/1.00/1.00/1.00 | 0.27/0.27/0.27/0.27 | 0.33 | 0.00 |
| split 0.7.0 (default) | easy | 199 | 0.389/0.389/0.389/0.389 | 24 | 1.00/1.00/1.00/1.00 | 0.27/0.27/0.27/0.27 | 0.33 | 0.00 |
| split (0.6.1) | normal | 331 | 0.573/0.573/0.573/0.573 | 7 | 1.00/1.00/1.00/1.00 | 0.08/0.08/0.08/0.08 | 0.17 | 0.00 |
| split 0.7.0 (default) | normal | 331 | 0.573/0.573/0.573/0.573 | 29 | 1.00/1.00/1.00/1.00 | 0.31/0.31/0.31/0.31 | 0.36 | 0.49 |
| split (0.6.1) | hard | 522 | 0.775/0.775/0.775/0.775 | 5 | 1.00/1.00/1.00/1.00 | 0.03/0.03/0.03/0.03 | 0.04 | 0.00 |
| split 0.7.0 (default) | hard | 522 | 0.775/0.775/0.775/0.775 | 84 | 1.00/1.00/1.00/1.00 | 0.44/0.44/0.44/0.44 | 0.46 | 0.97 |
| split (0.6.1) | expert | 722 | 0.933/0.933/0.933/0.933 | 0 | -/-/-/- | 0.00/0.00/0.00/0.00 | 0.00 | - |
| split 0.7.0 (default) | expert | 722 | 0.933/0.933/0.933/0.933 | 84 | 1.00/1.00/1.00/1.00 | 0.44/0.44/0.44/0.44 | 0.46 | 1.00 |

**tier_a (drums)**

| variant | tier | notes | F1 5/10/20/50 | holds | hold P 5/10/20/50 | hold R 5/10/20/50 | coverage | overlap |
|---|---|---|---|---|---|---|---|---|
| split (0.6.1) | easy | 274 | 0.471/0.483/0.483/0.483 | 0 | -/-/-/- | -/-/-/- | - | - |
| split 0.7.0 (default) | easy | 274 | 0.471/0.483/0.483/0.483 | 0 | -/-/-/- | -/-/-/- | - | - |
| split (0.6.1) | normal | 407 | 0.641/0.642/0.642/0.642 | 0 | -/-/-/- | -/-/-/- | - | - |
| split 0.7.0 (default) | normal | 407 | 0.641/0.642/0.642/0.642 | 0 | -/-/-/- | -/-/-/- | - | - |
| split (0.6.1) | hard | 623 | 0.839/0.840/0.840/0.840 | 10 | 1.00/1.00/1.00/1.00 | -/-/-/- | - | 0.00 |
| split 0.7.0 (default) | hard | 623 | 0.839/0.840/0.840/0.840 | 102 | 0.99/0.99/0.99/0.99 | -/-/-/- | - | 0.92 |
| split (0.6.1) | expert | 851 | 0.994/0.995/0.995/0.995 | 0 | -/-/-/- | -/-/-/- | - | - |
| split 0.7.0 (default) | expert | 851 | 0.994/0.995/0.995/0.995 | 102 | 0.99/0.99/0.99/0.99 | -/-/-/- | - | 1.00 |

**tier_b_slakh_split, pitched parts, expert (the default's are `split`'s, identical)**

| part | variant | notes | F1 5/10/20/50 | recall 10 ms | timing p95 ms (tight) | holds | hold P 10/50 | hold R 10/50 |
|---|---|---|---|---|---|---|---|---|
| bass | split (0.6.1) | 1645 | 0.374/0.566/0.635/0.700 | 0.479 | 12.18 | 309 | 0.69/0.85 | 0.37/0.47 |
| bass | split 0.7.0 (default) | 1645 | 0.374/0.566/0.635/0.700 | 0.479 | 12.18 | 309 | 0.69/0.85 | 0.37/0.47 |
| bass | floor90_drums_absorb | 1604 | 0.372/0.564/0.633/0.697 | 0.472 | 12.09 | 342 | 0.65/0.84 | 0.39/0.51 |
| guitar | split (0.6.1) | 3308 | 0.304/0.501/0.596/0.737 | 0.459 | 21.09 | 123 | 0.46/0.66 | 0.06/0.11 |
| guitar | split 0.7.0 (default) | 3308 | 0.304/0.501/0.596/0.737 | 0.459 | 21.09 | 123 | 0.46/0.66 | 0.06/0.11 |
| guitar | floor90_drums_absorb | 3099 | 0.302/0.492/0.581/0.713 | 0.438 | 21.07 | 210 | 0.38/0.54 | 0.10/0.15 |
| piano | split (0.6.1) | 2543 | 0.448/0.781/0.855/0.865 | 0.763 | 11.09 | 367 | 0.30/0.32 | 0.16/0.17 |
| piano | split 0.7.0 (default) | 2543 | 0.448/0.781/0.855/0.865 | 0.763 | 11.09 | 367 | 0.30/0.32 | 0.16/0.17 |
| piano | floor90_drums_absorb | 2358 | 0.430/0.754/0.824/0.832 | 0.711 | 10.30 | 462 | 0.31/0.33 | 0.20/0.21 |

Rank (`scripts/split_bench.py rank`, Slakh, expert, `timing_p95_ms_tight` then
`f1_tight_10ms`, 1000 draws):

- **Drums, bass, guitar, vocals:** all four variants tied. Drums F1 at 10 ms: `split` 0.703,
  absorb 0.699, difference +0.004 [−0.007, +0.014].
- **Piano:** `split_floor90_drums_absorb` wins on timing p95, 11.09 to 10.30 ms
  [−1.56, −0.05]. The floor removes 185 of 2543 piano notes, recall at 10 ms 0.763 to 0.711
  [significant], F1 0.781 to 0.754. The p95 is over the notes kept, and the selector moves no
  time, so the lead is the timing of the notes it dropped, not better timing. Not adopted: a
  piano-only floor is the coordinator's call, and `split_floor90_drums_absorb` stays selectable.
- **Easy** (not a ranking tier): `split` beats absorb on drums F1 at 10 ms.
  - `split_absorb`: −0.011 [+0.003, +0.023];
  - `split_drums_absorb`: −0.004 [+0.001, +0.010], the cascade alone: the kicks the harder
    tiers absorb leave easy too.
- **Gate (tier_a, per instrument, the hardest chart):** every variant passes (drums 2.44 ms,
  bass 11.17 ms; floor90's bass hard chart is at 12.88 ms, but the rule gates the hardest
  chart only).

**The default as committed (`9009eb7`) was benched again**, as `split070_s030`. Its
drums and bass charts equal `split_absorb`'s on every set, and its guitar, piano and vocals
charts equal `split`'s. Under 1.3.0, `split_absorb` had absorbed notes inside guitar and piano
easy holds (Slakh guitar easy 715 to 708 notes, piano 632 to 623), the bug 1.3.1 fixes. Its
whole-song metric keys equal `holds_kick808_absorb`'s: 431, 455 and 367 keys on tier_a,
struct and the 808 set, none different. `holds_kick808_absorb` at 1.3.1 equals 1.3.0 on all
four sets (only the version differs): the whole-song holds there are all kick holds.

### User song 1 (Tier C, 150 BPM)

At 150 BPM, against `shared/cache/phase3/user_song_1_default_bpm150` (whole-song) and
`user_song_1_split_bpm150` (split), in `shared/cache/track_c/v2_user_song_1_*_bpm150_s030/`:

| chart | notes | holds before | holds now |
|---|---|---|---|
| easy / normal / hard / expert (whole-song) | unchanged | 142 / 37 / 45 / 44 | the same holds |
| drums.easy | 237, unchanged | 142 | the same |
| drums.normal | 495, unchanged | 99 | 160 (61 new) |
| drums.hard | 589, unchanged | 63 | 178 (115 new) |
| drums.expert | 689, unchanged | 44 | 178 (134 new) |
| bass, vocals (every tier) | unchanged | 38 / 71 / 133 / 186; 0 / 0 / 5 / 7 | the same |

- **`holds_kick808_absorb`, the new whole-song default, is identical to the old one.** Track E
  found no hold change on user song 1 under 0.3.0, so no kick there lost its length inside an 808.
- **The drums chart's new holds were taps already.** Each is a kick tap that now holds its 808
  for 1 to 1.5 beats, on the same lane. The snare and hi-hats inside stay on their lanes.
  Every drums chart has the same notes on the same lanes as before.
- **The default's render equals `split_absorb`'s chart for chart.** Its whole-song charts equal
  `holds_kick808_absorb`'s.
- **For comparison, the whole-song floors:**
  - easy: 237 to 226 notes, holds 142 to 150 (10 new, 2 gone);
  - normal: 440 to 330 notes, holds 37 to 114;
  - hard: 491 to 398 notes, holds 45 to 101.

  The floors take a quarter of normal's taps, and the subset rule passes the harder tiers'
  removals down.
- **To hear it:** `shared/cache/track_c/v2_user_song_1_default_bpm150_s030/audition_drums.expert.flac`
  (the default now) and `audition_drums.expert_before_split.flac` (before), both
  `m2m audition --tier drums.expert --mode split`. A hold sounds a quiet tone to its end, with a soft tick at the release.

### Notes

- **A profile's `select` replaces its parent's whole.** My first split candidates set only
  `heuristic` and `instrument_holds`, so they ran without split's `time_basis: measured`,
  `off_grid` and `instruments`. They now repeat them, a test checks every candidate
  (`test_split_hold_candidates_keep_splits_settings`), and the invalid results were removed
  from `shared/results/C/`. `split_drums_absorb` now also pins its whole-song settings, which it
  had inherited from split_v1's defaults.
- **The 808 set's gate fails for every profile.** Beat This reads `sine_150` and
  `limited_150` at 75 BPM (track E's report). This is unrelated to selection.
- **Slakh truth past the excerpts.** Slakh's split truth has 183 notes past the 60 s
  excerpts. The split agent owns that builder; recall there is slightly low for every variant
  alike.
- **Track E's open item:** 6 of trap's 24 tied sounds are still cut at beat 1.5 by E's shape
  change rule (0.16 to 0.17 over the 0.15 cut). Absorb cannot hold those: the kick's length
  ends at 1.5.
- **Cost:** selection only. Bench cost per audio minute is unchanged within noise: tier_a
  447.6 s for both `holds_kick808_replace_easy1p5` and `absorb`.
- **Safety:** every bench ran with `M2M_SHARED` pointed at a copy of `shared/` whose Basic
  Pitch python is a failing stub, so a cache miss would fail instead of running outside the
  heavy lock. None missed. Benches ran in my own hard-linked work dirs
  (`shared/cache/track_c/work_t2_*`) with `--reuse-work`, one at a time, on a clean tree.

### Results and commits

- Rebased onto main `fa7a6e2`: `31721e8`, `8d5d8cf`, `bcd9f10`, `97211b6`, then `6e972a3`
  (absorb on drum holds only) and `9009eb7` (the default).
- Whole-song: `shared/results/C/holds_kick808_*_s030/*_bcd9f10.json`, and
  `holds_kick808_absorb131_s030/*_9009eb7.json` (1.3.1).
- Split: `shared/results/C/split_s030/*_bcd9f10.json`, `split_{drums_absorb,absorb,
  floor90_drums_absorb}_s030/*_97211b6.json` and `split070_s030/*_9009eb7.json` (the new
  default), each with its `.split.json`.
- User song 1: `shared/cache/track_c/v2_user_song_1_*_bpm150_s030/`.

## Version 2: long notes (holds)

Brief (coordinator, version 2, part B, on main `202fb7f`): the human hears things in user song 1's
easy tier that should be long notes. Try several ways to add holds, benchmark them and select
a winner; track E does part A (events with measured ends) in parallel. All results below ran
at `5eebf5a` (clean tree) and are in `shared/results/C/holds_*`.

### Summary

- **Winner: `replace`** (`profiles/c_holds_replace.yaml`; `hold_mode: replace`, minimum 2 /
  1.5 / 1 / 1 beats from easy to expert, replacement in easy only). On true events it gives
  easy the most held sustained time of the single-lane variants (sustain coverage 0.41, 0.46,
  0.47, 0.26 on the four sets, 1.4 to 6.7 times `fit`'s), every hold starts and ends with a
  true sustained sound (precision 1.00 at 5, 10, 20 and 50 ms), no note starts inside an easy
  hold, repeats hold alike (1.00 on the synthetic songs that repeat), and every existing tap
  metric stays within 0.013 of the default or improves, except density: easy has 3 to 10 %
  fewer taps, replaced by held time.
  `replace_lanes` is the same easy tier for a game with two or more lanes; its harder tiers
  hold almost every sustain with taps inside.
- **Not the default yet.** The default's events (ADTOF drums) carry no ends, so every mode
  gives it no holds; the selector's default stays `legacy` (1.1.0's rule) and the default
  profile's charts are unchanged (`c_holds_legacy` at `5eebf5a` reproduces S's
  `modular_drums_guard` results at `2baf825` on every metric of `tier_a_struct` and
  `tier_a_808`; S benched `tier_a` on another item list). On detected sustains (Basic Pitch, the only events with ends
  today) holds start right but end wrong (precision 0.00 to 0.33). Rerun `replace` on track E's
  events with measured ends before switching. (Done: "Step 2" below.)
- **The human's song gets one easy hold today** (15.76 to 16.56 s) with the winner: its
  sustained sounds are not yet measured (Basic Pitch splits them and starts the 808s 64 ms
  late). Renders to listen to are listed below, with true-event renders of a synthetic song
  that show each hold style.
- **Mapperatorinator is not a guide for holds**: its sliders are 0.5 to 1.5 beats long and
  cover almost none of the sustained sounds a tier should hold (idea 6).

### Why there were none

`heuristic_v1` 1.1.0's rule 7 turned a note into a hold only when the event representing its
slot was a pitched or vocal sound and no later note of the tier started before the sound
ended. Both fail on real arrangements: a drum hit usually shares the slot with the sustained
sound and represents it, and drum taps fall inside every sustain. On true events (`pop_long`,
oracle tempo, events and structure) it gave 0 holds in every tier.

### What was built

| Piece | Where | What it does |
|---|---|---|
| Hold planner, `heuristic_v1` 1.2.0 | `src/m2m/backends/select_heuristic.py` | `hold_mode`: `legacy` (1.1.0's rule, the default), `fit`, `replace`, `anchor`; per-tier minimum length, overlap rule and replace tiers; `hold_budget`, `hold_truncate`; hold scoring; `sustain_only` event classes. |
| Hold metrics and 5 hold corruptions | `src/m2m/chartmetrics.py` | Below; in `m2m bench` per tier and in `m2m chartcheck` on every corruption. |
| Holds in `m2m audition` | `src/m2m/audition.py` | A quiet tone (660 Hz, -20 dB) from each hold's start to the grid time of its end, then a soft tick at the release, beside the clicks; `--hold-db`, `--no-holds`. |
| Profiles | `profiles/c_holds_*.yaml` | One per idea, each extending `modular_drums_guard` (true events: `--oracle tempo,events,structure`); `_bp` forms add Basic Pitch sustains. |
| Tests | `tests/test_selection.py` | Every mode keeps the format's invariants and strict subsets, ends holds on a measured end or an event's beat, keeps notes out of holds where the tier forbids it and holds repeats alike; the hold metrics react to their corruptions; `hold_budget`; chords count once. |

### How the planner works

Taps are chosen exactly as before. Holds are planned after them, hardest tier first.

1. **Candidates.** Each slot's best *sustained* event: any event in the slot with an
   `end_beat` that is pitched, vocal, a pad or bowed (a drum class only if listed in
   `hold_drum_classes`, for 808s once their sustain is measured), not only the event that
   represents the slot. Scored like a tap with a hold weight table (vocals 1.0, pad and bowed
   0.9, notes 0.7, bass 0.6: a pad is a weak tap and a good hold), a length term (0.2 at 4
   beats) and the layer bonus; repeated sections pool the score per section-relative position.
2. **Per tier**, candidates at least the tier's minimum length (idea 4: 2, 1.5, 1, 1 beats) in
   order of value (score times 1 + length / 2 beats), each repeat group as one decision:
   - `fit`: a tap becomes a hold when no other note of the tier starts inside it.
   - `replace` (idea 1): in easy a hold may also start on a slot of the tier above and remove
     the taps inside it, when its value is at least the scores of the notes it displaces (those
     inside and its own slot's tap). Elsewhere as `fit`. A hold never adds a note without
     displacing one. `hold_budget` (idea 4's density clause) also requires it to displace at
     least as many notes as it counts for.
   - `anchor` (idea 2): one hold per 4-bar phrase on its longest strong sustained sound, the
     phrase's layer first, in every tier; easy removes the taps inside it.
   - `hold_overlap` per tier (idea 3): `none`, or `lanes` (notes may start inside a hold).
     Holds never overlap each other.
   - `hold_truncate`: a hold that would overlap the next note ends at that note's beat.
3. **Consistency.** A slot that is a hold in any tier is represented by its sustained event in
   every tier, and an easier tier chooses from the harder tier's final notes, so tiers stay
   strict subsets. A hold ends at its event's `end_beat` or at another event's beat: the
   selector still never creates or moves a time.
4. **`sustain_only`** classes are hold candidates only, never taps.

**Lanes** stay null. `none` is the single-lane assumption (a note inside a hold could not be
played); `lanes` assumes a second lane for the taps. A game chooses. **Density:** taps are
budgeted as before; `density_err_holds` counts a hold as 1 + length / 2 beats notes (a 4-beat
hold counts 3), an assumption stated so a game can change it.

### Hold metrics and their corruption checks

A truth sustained sound is a truth event with `duration_samples`, one per (stem, class,
onset): a chord is one sound, a pad and a bowed note starting together are two. A hold starts
at its note's judged time and ends at the grid time of its `end_beat`.

| Metric | Definition |
|---|---|
| `hold_precision_{5,10,20,50}ms` | Holds matched one-to-one to a sustained sound whose onset is within the tolerance of the hold's start and whose end is within max(100 ms, 20 % of its duration) of the hold's end. |
| `hold_recall_{5,10,20,50}ms` | Sustained sounds at least the tier's minimum length (2, 1.5, 1, 1 beats) matched that way. |
| `sustain_coverage` | Share of the time inside those sounds that the tier's holds cover. |
| `hold_spill` | Share of hold time outside every sustained sound. |
| `hold_overlap` | Share of holds inside which another note of the tier starts. |
| `hold_repeat_consistency` | `repeat_consistency` on holds' section-relative (start, end). |
| `hold_time_share`, `density_err_holds` | Held time over the span; density error counting holds by length. |

On `pop_long`'s easy tier (`replace`, true events), each metric moves under its corruption:

| Metric | original | shift 15 ms | shift 30 ms | shift 60 ms | holds to taps | ends halved | ends doubled | drum taps held 2 beats | one repeat's holds removed |
|---|---|---|---|---|---|---|---|---|---|
| holds | 24 | 24 | 24 | 24 | 0 | 24 | 24 | 176 | 19 |
| precision 5 / 10 ms | 1.00 | 0.00 | 0.00 | 0.00 | – | 0.00 | 0.00 | 0.14 | 1.00 |
| precision 20 / 50 ms | 1.00 | 1.00 | 0.00 / 1.00 | 0.00 | – | 0.00 | 0.00 | 0.14 | 1.00 |
| recall 50 ms | 0.375 | 0.375 | 0.375 | 0.000 | 0.000 | 0.000 | 0.000 | 0.375 | 0.297 |
| sustain coverage | 0.375 | 0.372 | 0.369 | 0.364 | 0.000 | 0.188 | 0.516 | 0.984 | 0.297 |
| spill | 0.000 | 0.000 | 0.000 | 0.000 | – | 0.000 | 0.313 | 0.370 | 0.000 |
| overlap | 0.000 | 0.000 | 0.000 | 0.000 | – | 0.000 | 0.958 | 0.818 | 0.000 |
| hold repeat consistency | 1.00 | 1.00 | 1.00 | 1.00 | – | 1.00 | 1.00 | 1.00 | 0.00 |

Coverage alone rewards holding everything (0.98 with every drum tap held): read it with
precision and spill. Coverage is time-based and barely moves with a start shift; precision
catches that.

### Results on true events

Oracle tempo, events and structure (E-GMD: oracle tempo and events, `bars_selfsim` sections,
as its truth has none). Flac items: `tier_a_struct` 6 songs, `tier_a` 11 (songs and click
tracks), `tier_a_808` 5, `tier_b_egmd_mix` 32.

**Easy tier: sustain coverage (recall at 50 ms), holds per song.**

| Profile | Lanes | tier_a_struct | tier_a | tier_a_808 | tier_b_egmd_mix | Precision 5/10/20/50 ms |
|---|---|---|---|---|---|---|
| `legacy` (1.1.0) | 1 | 0.006 (0.00), 1.7 | 0.166 (0.17), 1.8 | 0 (0), 0 | 0 (0), 0 | 1.00 where it holds |
| `fit` | 1 | 0.188 (0.19), 11.2 | 0.334 (0.31), 3.4 | 0.223 (0.23), 3.6 | 0.039 (0.04), 0.6 | 1.00 |
| `fit_truncate` | 1 | 0.335 (0.19), 27.0 | 0.390 (0.38), 4.1 | 0.468 (0.23), 11.4 | 0.089 (0.05), 1.8 | 0.43 / 1.00 / 0.32 / 0.42 by set |
| **`replace`** | 1 | **0.409 (0.42), 25.2** | **0.459 (0.39), 4.2** | **0.473 (0.47), 7.6** | **0.260 (0.27), 4.2** | 1.00 |
| `replace_budget` | 1 | 0.191 (0.19), 11.3 | 0.347 (0.32), 3.5 | 0.223 (0.23), 3.6 | 0.116 (0.12), 1.8 | 1.00 |
| `replace_lanes` | 2 | as `replace` | as `replace` | as `replace` | as `replace` | 1.00 |
| `anchor` | 2 | 0.254 (0.24), 14.5 | 0.287 (0.25), 2.6 | 0.312 (0.31), 5.0 | 0.191 (0.19), 3.0 | 1.00 |

True events sit at exact times, so precision is the same at every tolerance; `fit_truncate`
loses it at the ends (a cut hold no longer ends with the sound). No easy hold overlaps a note
and spill is 0.000 in every variant. Hold repeat consistency is 1.00 on `tier_a_struct` and `tier_a` for
every planned mode; on E-GMD, whose sections are detected, it is 0.22 (`replace`), 0.14
(`replace_budget`), 1.00 (`anchor`), against 0.66 for the taps.

**What the holds cost the existing chart metrics** (`tier_a_struct` / `tier_b_egmd_mix`):

| Profile | Easy notes / song | Easy density err | Easy density err, holds counted | Repeat consistency | Pacing | Easy downbeat coverage |
|---|---|---|---|---|---|---|
| `legacy` | 156.7 / 53.4 | 0.012 / 0.011 | 0.007 / 0.011 | 0.998 / 0.663 | 0.971 / 0.790 | 0.998 / 0.864 |
| `fit` | 156.7 / 53.4 | 0.012 / 0.011 | 0.137 / 0.029 | 0.998 / 0.663 | 0.971 / 0.790 | 0.998 / 0.864 |
| `replace` | 142.5 / 48.9 | 0.101 / 0.092 | 0.218 / 0.081 | 0.998 / 0.658 | 0.960 / 0.787 | 1.000 / 0.924 |
| `replace_budget` | 156.3 / 50.9 | 0.011 / 0.054 | 0.137 / 0.028 | 0.998 / 0.664 | 0.971 / 0.786 | 0.998 / 0.881 |
| `anchor` | 127.7 / 45.5 | 0.181 / 0.150 | 0.026 / 0.050 | 0.998 / 0.666 | 0.970 / 0.704 | 0.998 / 0.897 |

Note precision at 10 ms is within 0.001 and subset consistency 1.000 in every variant on
every set, onset support within 0.003. On `tier_a` and `tier_a_808`, `replace` keeps 97 % and
90 % of easy's taps, pacing -0.009 and -0.013. Where `replace` holds, the sustained sound wins
over weak taps. On `pop_long`'s easy tier (taps / holds per section, against `legacy`'s taps):
intro 0 / 4 (6), verses 16 / 4 (22), pre-choruses 11 / 1 (13), choruses 32 / 0 (32), bridge
6 / 6 (18), outro 0 / 4 (4).

**Harder tiers** (`tier_a_struct`, normal / hard / expert): `fit` and `replace` hold 4.3 /
15.0 / 10.3 per song with no overlap (coverage 0.07 to 0.09: the drums fill the sustains);
`replace_lanes` 56.7 / 60.7 / 60.7, coverage 0.98 to 1.00, with a note inside 90 to 92 % of
holds; `anchor` 14.5 in every tier, a note inside 95 %.

### Results on detected sustains (Basic Pitch, until track E's ends)

The `_bp` profiles add Basic Pitch notes on the separated pitched stems as `sustain_only`
candidates to the default's events (no oracles). They also feed `bars_selfsim` (it uses the
events as bar features), so sections and taps shift slightly on Tier A and B (struct easy
151.5 notes against the default's 151.8, pacing 0.934 against 0.956); on user song 1 the taps are
identical. Run under one hold of the heavy lock (a run with Basic Pitch peaked at about 1.9 GB).

| Easy tier | tier_a_struct | tier_a | tier_a_808 | tier_b_egmd_mix |
|---|---|---|---|---|
| `fit_bp`: holds / song, precision (every tolerance), coverage | 4.5, 0.04, 0.039 | 0, –, 0 | 0, –, 0 | 0.0, 0.00, 0.001 |
| `replace_bp` | 7.0, 0.10, 0.073 | 0.3, 0.33, 0.032 | 0.8, 0.00, 0.109 | 0.5, 0.00, 0.018 |
| `replace_budget_bp` | 4.5, 0.04, 0.039 | 0, –, 0 | 0, –, 0 | 0.0, 0.00, 0.001 |
| `anchor_bp` | 8.2, 0.16, 0.117 | 1.3, 0.21, 0.164 | 1.8, 0.00, 0.262 | 1.6, 0.00, 0.053 |

Spill is 0.00 to 0.02: the holds lie on sustained sounds and mostly start on them (on
`tier_a_struct`, 42 of `anchor_bp`'s 49 easy holds start within 50 ms of a true sustained
onset), but they end where Basic Pitch's note ends: hold length over the matching sound's
length has median 1.25, 10th percentile 0.50, 90th 8.7. The selection rules are not what
fails here; the ends are. This needs track E's part A.

### Mapperatorinator's long notes (idea 6)

Its sliders and spinners, scored with the same metrics from its cached generations (no new
generation; bias -25.0 ms removed), 6 tier_a songs and the 6 structured songs:

| Set, tier | Objects / song | Long objects / song | Precision 10 / 50 ms | Recall 50 ms | Sustain coverage | Spill |
|---|---|---|---|---|---|---|
| struct easy | 163 | 89.0 | 0.43 / 0.53 | 0.00 | 0.36 | 0.03 |
| struct expert | 307 | 130.7 | 0.29 / 0.39 | 0.02 | 0.33 | 0.02 |
| tier_a easy | 58 | 27.8 | 0.34 / 0.34 | 0.00 | 0.31 | 0.20 |
| tier_a expert | 102 | 57.2 | 0.25 / 0.25 | 0.02 | 0.42 | 0.15 |

About half its objects are sliders, with a median length of 0.5 to 1.5 beats in easy: a
rhythm and flow device of osu! standard, not a mark of sustained sounds. Fewer than half
start and end with a true sustained sound and almost none covers one the tier should hold, so
it is not used as a teacher.

### The human's song

`--bpm 150`, the winner with Basic Pitch sustains (`c_holds_replace_bp`): easy 238, normal 440,
hard 491, expert 495 notes, the default's taps exactly, and holds easy 1 (15.76 to 16.56 s),
normal 0, hard and expert 3 (27.16, 32.96, 38.76 s, 1 beat each). The other modes give 0 or 1
easy holds. Why so few:

- Basic Pitch splits sustained sounds: of 1600 eligible notes the median lasts 0.33 beats at
  150 BPM; 17 last 2 beats or more, 244 at least 1 beat (159 on the bass stem).
- Its 808 notes start late: its 186 bass notes of at least 1 beat (eligible or not) start a
  median 64 ms after the nearest kick (10th to 90th percentile 33 to 76 ms; 3 within 25 ms), so they snap 1/8
  or 1/6 beat after it. Holds on 808s (idea 5) need the kick's own measured sustain from
  track E (`hold_drum_classes: [kick]` is ready for it).
- With Basic Pitch notes as ordinary events (they also become taps, ineligible ones) and a
  1-beat minimum in every tier, easy reaches 10 holds.

**To listen** (all in `shared/cache/track_c/`; `_mix` is clicks over the music, `_split` music
left and clicks right; a hold is a soft tone with a tick at its release):

| File | What it is |
|---|---|
| `v2_pop_long_{legacy,fit,replace,anchor}/audition_easy_{mix,split}.flac` | A synthetic structured song on true events in each style: 0, 11, 24 and 16 easy holds (194, 194, 180, 154 notes). The clearest way to judge the styles by ear. |
| `v2_user_song_1_replace_bp/audition_easy_{mix,split}.flac` | The winner on user song 1 with today's events: one hold. |
| `user_song_1_e2e_reference_bpm150_s041/audition_easy_holds_{mix,split}.flac` | Mapperatorinator's user song 1 easy tier with its 192 sliders sounding as holds. |
| `../phase3/user_song_1_default_bpm150/audition_easy_*.flac` | The default, no holds. |

`v2_user_song_1_{fit,replace_budget,anchor,replace_lanes}_bp/` hold the other modes' user song 1 charts.

### Recommendation

- Adopt **`replace`** (`hold_mode: replace`, `hold_min_beats` 2 / 1.5 / 1 / 1,
  `hold_replace_tiers: [easy]`) as the hold setting of the default selector once the default's
  events carry measured ends; `replace_lanes` if the game has two or more lanes.
  `replace_budget` is the conservative choice if easy must keep its tap count (its easy
  coverage is 45 to 76 % of `replace`'s, close to `fit`).
- Not chosen: `fit_truncate` (cut holds end off the sound, precision 0.32 to 0.43 on three
  sets), `anchor` (removes 12 to 19 % of easy's taps unconditionally, pacing -0.086 on E-GMD,
  harder tiers need two lanes), Mapperatorinator as a teacher.
- Next: when track E's events have measured ends, run `c_holds_replace` with them on the same
  four sets and on user song 1 (only the selection reruns), then switch the default.

### Step 2: holds on track E's measured ends

Request (coordinator, after E's branch merged at `a41b28e`):
- On the current default's drums (`modular_drums_guard_gate`), with track E's winner
  `long_kick808`, rerun `replace`, `replace_budget` and `replace_lanes`. E's winner gives each
  kick the measured length of the 808 it starts in the bass stem.
- Rerun `replace` on `long_kick808_voice`, which adds pYIN voiced segments of the vocal stem.
- Use no oracles. Run on the four sets and on user song 1 at 150 BPM, and pick a winner by the
  predeclared rule.

Results are in `shared/results/C/{default,holds_kick808_*}/`, at `0da5117` (five profiles,
the default included) and `78cfa1e` (the diagnostic), on a clean tree. The work directory is a
hard-linked copy of E's (`shared/cache/track_c/work_e`), so E's separations and voice events
were reused and pYIN never ran.

**Summary**

- **No variant passes the predeclared rule.** That rule is: single lane, easy hold precision
  at least 0.9, tap metrics unchanged, then the most easy coverage.
  - With the minimum lengths fixed before (2 / 1.5 / 1 / 1 beats), E's kick lengths rarely
    reach easy's 2 beats. The four sets give 9 easy holds in all, and none matches a true sound
    (precision 0.00 at every tolerance).
  - E's measure errs at 2 beats or more in two ways. An 808 that rings out has a derived true
    end of 4 decay times, while the measure stops 10 dB down, about 0.8 s early. And a measured
    length can run past the sound it starts: a short bass note (`waltz`, E-GMD), or the next
    808 (0.75 s past it on `dist_140`).
- **Taps and gates stay the default's.**
  - `tier_a` (33) and `tier_a_struct` are identical to the digit in every single-lane variant,
    and their gates pass (p99 2.17 and 2.54 ms).
  - On the 808 set, `replace` removes one easy tap in the five songs (`pacing_corr` 0.933 against
    0.950); `replace_budget` removes none.
  - On E-GMD easy has 48.8 notes per song against 48.9. The 808 set fails its gates exactly as
    the default does (Beat This reads the 150 BPM cases at 75).
- **Where kick holds are many, they are mostly right.** `replace_lanes`' harder tiers hold 6
  to 21 kicks per song, with precision at 50 ms of:
  - 0.75 on `tier_a`;
  - 0.85 to 0.96 on struct;
  - 0.87 to 0.92 on the 808 set;
  - 0.00 on E-GMD (staccato bass, below).
- **The voice events never reach the selector.**
  - Their confidence is pYIN's mean voiced probability, median 0.05 on user song 1, so 90 of 91 fall
    under the selector's floor of 0.5. 38 are also off the grid.
  - With no floor at all, easy gains one vocal hold, and the taps change.
  - `holds_kick808_voice_replace` equals `holds_kick808_replace` on every set and on user song 1.
- **The easy minimum is what blocks easy.**
  - 174 of user song 1's 239 measured 808s last exactly 1.5 beats (dotted quarters at 150 BPM).
  - A diagnostic with easy's minimum at 1.5 beats (`holds_kick808_replace_easy1p5`, chosen
    after seeing these results) gives right easy holds on 808-style bass: `trap` 48 of 48 and
    the 808 set 21 of 25. It is wrong on E-GMD (0 of 7) and on `waltz` (0 of 1).
  - Pooled precision is 0.85, the taps are as `replace`'s, and user song 1's easy tier gets 144
    holds.

**Profiles.** Each repeats `modular_drums_guard_gate`'s lattice block and adds E's
`sustain: {classes: [kick], stem: bass}`. The selector runs `heuristic_v1` with
`hold_drum_classes: [kick]`, minimum 2 / 1.5 / 1 / 1 beats from easy to expert.

| Profile | Selection |
|---|---|
| `holds_kick808_replace` | `replace` in easy (a hold may replace the taps inside it); other tiers hold where no note starts inside |
| `holds_kick808_replace_budget` | as above, and a replacing hold must free the notes it counts for |
| `holds_kick808_replace_lanes` | as `replace`; normal, hard and expert may have taps inside a hold (two lanes) |
| `holds_kick808_voice_replace` | `replace`, plus E's `sustain_voice` events (min 1 beat) as hold-only candidates (`sustain_only: [vocal_note, bowed]`), so the taps stay the default's |
| `holds_kick808_replace_easy1p5` | diagnostic: `replace` with easy's minimum at 1.5 beats |

**Scorer changes** (`chartmetrics`, as the coordinator asked). The hold metrics now follow
track E's long-note scorer in three ways:

- **Stem families.** Holds and truth sounds are matched, covered and spilled only within a
  stem family: bass, drums or melodic. A kick's measured length is a bass sound
  (`sound_family`), so a kick hold can never match the pad that starts on its downbeat.
- **808 truth.** On track S's 808 set each 808 lasts until the next one starts, and the last
  rings for 4 decay times (from `case.json`; `truth_sustains`).
- **Tier minimum in true beats.** A sound is measured against the tier's minimum on the truth
  tempo map, so a wrong beat level does not move sounds across the line.

The bench and `m2m chartcheck` read `case.json` beside the truth. A new corruption,
`holds_cross_family`, moves every hold's event to another family with its times unchanged.
Tests cover the families, the 808 derivation and that corruption.

Rescored this way, `pop_long`'s true-event `replace` chart keeps its numbers (precision 1.00,
recall 0.375, coverage 0.375, spill 0). On a chart with many kick holds (`dist_140`, 808 set,
`replace_lanes`, hard tier, 30 holds) every hold metric moves under its corruption:

| Metric | original | shift 15 / 30 / 60 ms | holds to taps | ends halved | ends doubled | drum taps held 2 beats | holds moved to another family |
|---|---|---|---|---|---|---|---|
| precision 5 ms | 0.90 | 0.00 / 0.00 / 0.00 | – | 0.03 | 0.00 | 0.20 | 0.00 |
| precision 50 ms | 0.90 | 0.90 / 0.90 / 0.00 | – | 0.03 | 0.00 | 0.20 | 0.00 |
| recall 50 ms | 0.51 | 0.51 / 0.51 / 0.00 | 0.00 | 0.02 | 0.00 | 0.51 | 0.00 |
| sustain coverage | 0.37 | 0.36 / 0.35 / 0.33 | 0.00 | 0.18 | 0.45 | 0.43 | 0.35 |
| spill | 0.00 | 0.00 / 0.00 / 0.00 | – | 0.00 | 0.31 | 0.77 | 0.06 |

Coverage barely moves when the holds change family, because that song's pads overlap its
808s; precision and recall catch it.

After step 2, track E and C agreed on a new end for a derived 808 (`decay_end_s`,
`RING_OUT_DB`).
- **The rule.** An 808 ends where the next 808 cuts it, or where its rendered envelope has
  faded 20 dB under its peak (amplitude a tenth), whichever comes first; the audio's end caps
  it. The old rule gave a ring-out 4 decay times (35 dB down), and on 4 of the 5 cases the
  audio's end cut that short, so the truth depended on where the file ended.
- **Saturation.** The envelope includes the saturation: `dist_140`'s 20 dB point is 3.7
  decay times (2.58 s, past its audio end), not ln(10) decay times (1.61 s, where it is only
  8 dB down).
- **What changes.** On today's set only the ring-outs move; no other 808 fades 20 dB before
  the next one starts. Rescoring step 2's `easy1p5` charts on the 808 set leaves every tier's
  scores as they were (easy 21 of 25 right), because their measured ends stop 10 dB down.

**Easy tier on the four sets** (no oracles). Each cell gives the easy holds in the whole set
and their precision. Precision is the same at 5, 10, 20 and 50 ms throughout.

| Profile | tier_a (33) | tier_a_struct (6) | tier_a_808 (5) | tier_b_egmd_mix (32) |
|---|---|---|---|---|
| `default` | 0 | 0 | 0 | 0 |
| `holds_kick808_replace` | 0 | 1, 0.00 | 3, 0.00 | 5, 0.00 |
| `holds_kick808_replace_budget` | 0 | 1, 0.00 | 2, 0.00 | 5, 0.00 |
| `holds_kick808_replace_lanes` | 0 | 1, 0.00 | 3, 0.00 | 5, 0.00 |
| `holds_kick808_voice_replace` | 0 | 1, 0.00 | 3, 0.00 | 5, 0.00 |
| diagnostic `easy1p5` | 0 | 49, 0.98 | 25, 0.84 | 7, 0.00 |

No easy hold overlaps a note. Easy spill is 0.00 to 0.10, the 0.10 coming from holds that run
past a short bass note. Easy coverage (true sounds of 2 beats or more) is at most 0.02. The
struct row comes from two songs: `trap`'s 1.5-beat 808-style bass gives 48 holds, all right,
and `waltz` 1, wrong. Struct's 2-beat bass notes come out shorter in E's measure: only 2 of
its kick lengths reach 2 beats.

**Harder tiers** (holds per song normal / hard / expert, precision at 50 ms):

| Set | `replace` (single lane) | `replace_lanes` (taps inside holds in normal to expert) |
|---|---|---|
| tier_a | 0 / 0 / 0 | 0 / 11.4 / 11.4, P 0.75 (a note inside every hold) |
| tier_a_struct | 0 / 0.8 / 0.8, P 1.00 | 9.3 / 21.2 / 21.2, P 0.96 / 0.85 / 0.85, overlap 0.96 to 1.00 |
| tier_a_808 | 0.4 / 0.2 / 0, P 0.00 / 1.00 / – | 6.0 / 16.8 / 16.8, P 0.87 / 0.92 / 0.92, recall at 50 ms 0.11 / 0.28 / 0.28 |
| tier_b_egmd_mix | 0.2 / 1.0 / 1.0, P 0.00 | 0.5 / 3.1 / 3.4, P 0.00 |

In a single lane the harder tiers rarely hold, since their drum taps fall inside an 808's
span. On E-GMD every kick hold is wrong. E-GMD's bass is staccato (0.2 s), and E's measure
gives its kicks lengths of 1 to 2 beats that run past it (E's report: "has a length does not
mean is an 808"). That is the events stage's to fix; the selector cannot tell.

**Existing tap metrics against the default** (same commit):
- Note precision is unchanged at every tolerance.
- Subset consistency is 1.000 and events F1 is unchanged.
- The gates are unchanged in every variant.
- Repeat consistency and onset support are unchanged.
- Easy notes per song, easy density error and pacing (`pacing_corr`, over all tiers; easy's
  own `pacing_corr.easy` on the 808 set is 1.000 for the default and `replace_budget`, 0.933
  for the other four, and 0.799 for all on E-GMD) differ only as follows:

| Set | `default` | `replace`, `lanes`, `voice_replace`, `easy1p5` | `replace_budget` |
|---|---|---|---|
| tier_a_808 | 39.8, 0.013, 0.950 | 39.6, 0.008, 0.933 | as the default |
| tier_b_egmd_mix | 48.9, 0.070, 0.519 | 48.8, 0.071, 0.519 | 48.8, 0.071, 0.519 |

**The human's song** (`--bpm 150`; holds per tier, every hold a kick):

| Profile | easy (of 238 notes) | normal (440) | hard (491) | expert (495) |
|---|---|---|---|---|
| `default` | 0 | 0 | 0 | 0 |
| `replace`, `replace_budget`, `voice_replace` | 3 (237 notes) | 37 | 46 | 45 |
| `replace_lanes` | 3 | 163 | 182 | 182 |
| diagnostic `easy1p5` | 144 (236 notes; 88 s held) | 37 | 46 | 45 |

The taps are the default's apart from easy's 1 or 2 replaced taps. Most holds are 1.5 beats
(0.6 s), with nine of 1 beat in hard and expert and one 5-beat 808 in every tier. The easy
holds of `replace` are:
- 0:25.8 to 0:26.6 (2 beats, end of the intro);
- 1:36.2 to 1:37.0 (2 beats, bridge);
- 2:37.2 to 2:39.2 (5 beats, outro).

With `easy1p5`, the easy holds by section are:

| Section | intro 0:00.4 | build 0:26.0 | drop 0:38.8 | build 0:51.6 | drop 0:58.0 | bridge 1:30.0 | build 2:08.4 | drop 2:14.8 | outro 2:27.6 |
|---|---|---|---|---|---|---|---|---|---|
| holds | 33 | 11 | 14 | 0 | 34 | 36 | 0 | 15 | 1 |

They run mostly back to back: every dotted-quarter 808. Normal then has fewer holds (37) than
easy, because only easy may replace the taps inside a hold.

**To listen** (in `shared/cache/track_c/`; a hold is a soft tone with a tick at its end; each
folder's `holds.txt` lists every hold by time):
- `v2_user_song_1_holds_kick808_replace/audition_{easy,normal,hard,expert}_{mix,split}.flac`: the
  candidate.
- `v2_user_song_1_holds_kick808_voice_replace/audition_*`: the voice variant. Its charts are
  identical to the candidate's, so these renders are too.
- `v2_user_song_1_holds_kick808_replace_easy1p5/audition_easy_{mix,split}.flac`: easy with every
  dotted-quarter 808 held.

**Recommendation.**
- Do not change the default's holds on this evidence. Under the predeclared rule none passes:
  with the 2-beat easy minimum the four sets give 9 easy holds in all, none right. Among the
  candidates, `holds_kick808_replace_budget` is the one whose taps equal the default's on every
  set.
- The decision is the easy minimum, and it is the human's, by ear: compare
  `v2_user_song_1_holds_kick808_replace` (3 easy holds) with `_easy1p5` (144).
  - If the dotted-quarter 808s are the long notes the human hears, make
    `holds_kick808_replace_easy1p5` the default. It is single lane, its taps and gates are the
    default's, and its easy holds are right on 808-style bass (69 of 73).
  - Until E's sustain stops at the end of a short bass note, it will add wrong holds where a
    kick sits over staccato bass: E-GMD gets 7 easy holds in 32 songs and 1 hard hold per song.
- If the human meant the vocals, the voice route needs work first:
  - E's voice events need a confidence that measures the sound, not pYIN's voiced
    probability.
  - The selector needs a floor of its own for hold-only candidates.
  - Only 7 to 14 on-grid voice segments share a note's beat. Most vocal holds would have to
    start where no tap is, which today's rule (a hold never adds a note without displacing one)
    does not allow.

### Failures and open questions (version 2)

- **No holds on the human's song yet.** The events lack ends (above); renders of the styles on
  a synthetic song stand in.
- **Detected ends are wrong**: precision 0.00 to 0.33 with Basic Pitch.
- **Hold repeat consistency on detected structure** is low (E-GMD 0.22 for `replace`): holds
  are decided together only within the selector's repeat groups (equal length, slots 50 %
  alike), and a held section against an unheld one scores 0.
- **Budget rule.** Requiring a hold to free its cost accepts a long hold only where it
  displaces enough taps; in sparse passages, where holds are wanted, `replace_budget` falls
  back to about `fit`.
- **No lock for one run.** The first Basic Pitch run on user song 1 (45 s, about 1.9 GB peak, at
  `4c79730`) ran without the heavy lock; the benches with Basic Pitch held it.
- Open: how should a hold count for difficulty (here 1 + length / 2 beats)? One lane or more?
  Minimum hold length in beats or in seconds (2 beats are 0.8 s at user song 1's 150 BPM)?

## What was built

| Piece | Where | What it does |
|---|---|---|
| `heuristic_v1` | `src/m2m/backends/select_heuristic.py` | The baseline selector the brief asks for (rule-based, MIT, no weights). |
| `hybrid_teacher` | `src/m2m/backends/select_hybrid.py` | Stretch variant: `heuristic_v1` plus Mapperatorinator's note choices as a prior over lattice slots. Times stay the lattice's. |
| Chart metrics, corruption checks, `m2m chartcheck` | `src/m2m/chartmetrics.py` | Note precision against true onsets, onset support, downbeat coverage, `ref_f1`; every chart metric run on injected corruptions. `m2m bench` reports all chart metrics per tier. |
| `.osu` importer | `src/m2m/osu.py` | osu! beatmaps (generated or human) into the canonical timebase: red lines to anchors, hit objects to samples, slider and spinner ends to durations. |
| `e2e_reference` | `src/m2m/backends/e2e_mapperatorinator.py`, `profiles/e2e_reference.yaml` | Mapperatorinator v32 run on the canonical audio, one star rating per tier; its timing points, hit objects and notes in the canonical format. |
| `m2m chartplot` | `src/m2m/chartplot.py` | HTML page per chart: the lattice (one row per stem and class) and every tier's notes over the onset envelope, one panel per section, with the phrase layer the selector followed. |
| `m2m audition` | `src/m2m/audition.py` (Phase 0) | Click overlay of one tier. Unchanged; renders the human's song's overlays (section 4). |
| Profiles | `profiles/c_*.yaml`, `profiles/e2e_reference.yaml` | One per variant below. |
| Calibration | `src/m2m/calibration/{events,tempo}.mapperatorinator.json` | Mapperatorinator's timing bias, measured on five Tier A songs (section 3). |
| Tests | `tests/test_selection.py`, `tests/test_osu.py` | Selector rules on a hand-built lattice, metric corruption checks, importer, the Mapperatorinator conversion with fixed `.osu` files. |
| Comparison script | `scripts/c_compare.py` | Per-tier chart metrics of several result files side by side. |

Nothing in `spec/`, `bench/BENCHMARK.md` or another stage changed. Shared files touched:
`src/m2m/bench.py` (seven added lines, one changed: track C's chart metrics per tier) and `src/m2m/cli.py`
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

## Results

All result files are in `shared/results/C/<variant>/`; the tables below are printed from them
(per-tier keys are `<metric>.<tier>`; a key without a tier is pooled over the four tiers).
Sections 1 and 2 ran at commit `a6cf062` (clean), which is `2203ad3` after the rebase onto main
(T merged); the rebase changed no file these runs use, and `heuristic_adtof_bp` was rerun after
it as a check (section 2). Sections 3 and 4 and the reruns in section 2 ran after it, at `39408cb` (clean), which is
`3339682` after the second rebase (S, R and E merged); the human's song was charted again
after that one (section 4). Structure is track R's `bars_selfsim` 0.3.0 in every bench result
and 0.4.1 in the human's song's final charts. Tier A is `tier_a@0.1.1`, six songs
(`song_44`, `song_34`, `song_pickup`, `song_swing`, `song_tempo_change`, `soft_attack`), FLAC;
"struct" is track R's `tier_a_struct@0.2.0`, six longer songs with sections and repeats (70 to
140 s), FLAC. Note precision is reported at 5, 10, 20 and 50 ms (rule 6).

### 1. Selection alone: every upstream stage from the truth

`--oracle tempo,stems,events,structure`. The events are the true onsets, so this isolates
what the selector does with perfect material. `density` is Phase 0's selector.

**struct**

| Metric | `density` | `heuristic_v1` | `measured` | `no_layer` | `no_repeat` | `flat` |
|---|---|---|---|---|---|---|
| notes.easy | 156.3 | 156.7 | 156.7 | 156.7 | 156.7 | 157.8 |
| notes.normal | 312.7 | 311.5 | 311.5 | 311.5 | 311.5 | 314.8 |
| notes.hard | 519.2 | 519.5 | 519.5 | 519.5 | 519.5 | 515.7 |
| notes.expert | 658.2 | 633.5 | 633.5 | 633.5 | 633.5 | 635.8 |
| density_err.easy | 0.001 | 0.012 | 0.012 | 0.012 | 0.012 | 0.025 |
| density_err.normal | 0.001 | 0.007 | 0.007 | 0.007 | 0.007 | 0.007 |
| density_err.hard | 0.004 | 0.006 | 0.006 | 0.006 | 0.006 | 0.014 |
| density_err.expert | 0.158 | 0.182 | 0.182 | 0.182 | 0.182 | 0.180 |
| note_precision_5ms | 0.983 | 0.994 | 1.000 | 0.994 | 0.994 | 0.993 |
| note_precision_10ms | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| note_precision_20ms | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| note_precision_50ms | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| note_timing_p95_ms | 0.591 | 0.156 | 0.000 | 0.156 | 0.157 | 0.341 |
| onset_support_10ms | 0.928 | 0.942 | 0.942 | 0.942 | 0.942 | 0.935 |
| supported_notes | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| repeat_consistency | 0.903 | 0.998 | 0.998 | 0.998 | 0.991 | 0.996 |
| downbeat_coverage | 0.990 | 0.999 | 0.999 | 0.999 | 0.999 | 1.000 |
| layer_purity | 0.832 | 1.000 | 1.000 | 0.849 | 1.000 | 1.000 |
| pacing_corr | 0.797 | 0.971 | 0.971 | 0.971 | 0.971 | 0.702 |
| subset_consistency | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| anchored_offset_ms | -1.045 | -1.049 | -1.008 | -1.049 | -1.050 | -1.050 |

Files: `density` `tier_a_struct@0.2.0` 20261207T105606Z_a6cf062.json; `heuristic_v1` `tier_a_struct@0.2.0` 20261207T105759Z_a6cf062.json; `measured` `tier_a_struct@0.2.0` 20261207T105952Z_a6cf062.json; `no_layer` `tier_a_struct@0.2.0` 20261207T110121Z_a6cf062.json; `no_repeat` `tier_a_struct@0.2.0` 20261207T110246Z_a6cf062.json; `flat` `tier_a_struct@0.2.0` 20261207T110400Z_a6cf062.json

**Tier A**

| Metric | `density` | `heuristic_v1` | `measured` | `no_layer` | `no_repeat` | `flat` |
|---|---|---|---|---|---|---|
| notes.easy | 48.8 | 49.2 | 49.2 | 49.2 | 49.2 | 48.5 |
| notes.normal | 84.2 | 84.3 | 84.3 | 84.3 | 84.3 | 84.7 |
| notes.hard | 138.2 | 136.8 | 136.8 | 136.8 | 136.8 | 136.5 |
| notes.expert | 148.0 | 148.0 | 148.0 | 148.0 | 148.0 | 148.0 |
| density_err.easy | 0.099 | 0.106 | 0.106 | 0.106 | 0.106 | 0.114 |
| density_err.normal | 0.204 | 0.205 | 0.205 | 0.205 | 0.205 | 0.208 |
| density_err.hard | 0.230 | 0.236 | 0.236 | 0.236 | 0.236 | 0.238 |
| density_err.expert | 0.451 | 0.451 | 0.451 | 0.451 | 0.451 | 0.451 |
| note_precision_5ms | 0.998 | 0.998 | 1.000 | 0.998 | 0.998 | 0.998 |
| note_precision_10ms | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| note_precision_20ms | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| note_precision_50ms | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| note_timing_p95_ms | 0.950 | 0.942 | 0.000 | 0.942 | 0.942 | 1.011 |
| onset_support_10ms | 0.947 | 0.944 | 0.944 | 0.944 | 0.944 | 0.949 |
| supported_notes | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| repeat_consistency | 0.910 | 0.992 | 0.992 | 0.992 | 0.992 | 0.994 |
| downbeat_coverage | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| layer_purity | 0.860 | 0.987 | 0.987 | 0.888 | 0.987 | 0.992 |
| pacing_corr | 0.897 | 0.904 | 0.904 | 0.904 | 0.904 | 0.793 |
| subset_consistency | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| anchored_offset_ms | 3.890 | 3.880 | 3.948 | 3.880 | 3.880 | 3.884 |

Files: `density` `tier_a@0.1.1` 20261207T105446Z_a6cf062.json; `heuristic_v1` `tier_a@0.1.1` 20261207T105632Z_a6cf062.json; `measured` `tier_a@0.1.1` 20261207T105827Z_a6cf062.json; `no_layer` `tier_a@0.1.1` 20261207T110019Z_a6cf062.json; `no_repeat` `tier_a@0.1.1` 20261207T110149Z_a6cf062.json; `flat` `tier_a@0.1.1` 20261207T110305Z_a6cf062.json

- `heuristic_v1` against `density`: repeat consistency 0.998 against 0.903, layer purity 1.0
  against 0.83, pacing correlation 0.97 against 0.80 (struct). Densities are on target for
  easy, normal and hard in both (error at most 0.012 on struct); expert is short of material
  in both (the true onsets do not reach 7.5 per second on the grid).
- The ablations each move only the metric that their rule targets: no layer, layer purity 1.0
  to 0.85; no intensity pacing, pacing correlation 0.97 to 0.70; no repeat sharing,
  repeat consistency 0.998 to 0.991. The last is small because the synthetic repeats are
  identical, so the greedy choice repeats itself anyway; section 2 has it on real events.
- Time basis: with true events, `measured` times are exact (p95 0.0 ms) and `grid` times are
  off by up to 0.16 ms p95 (the true onsets sit up to a fraction of a millisecond off the grid).

### 2. Selection on detected events: track E's events (`adtof_bp_selrefine`)

`adtof_bp_selrefine`'s events (ADTOF drums on the mix, Basic Pitch notes on the stems, track R's
`bars_selfsim`), with `--oracle tempo,stems`: track E's recommended events when these runs
started, so this is the selector on detected events, apart from the tempo map. Track E has since
found the Basic Pitch notes ineligible; see "What depends on the Basic Pitch notes".

**struct**

| Metric | `density` | `no_conf_floor` | `heuristic_v1` | `measured` |
|---|---|---|---|---|
| notes.easy | 157.2 | 157.7 | 154.8 | 154.8 |
| notes.normal | 311.5 | 313.0 | 308.8 | 308.8 |
| notes.hard | 524.2 | 524.0 | 516.2 | 516.2 |
| notes.expert | 734.5 | 733.0 | 630.8 | 630.8 |
| density_err.easy | 0.002 | 0.014 | 0.010 | 0.010 |
| density_err.normal | 0.008 | 0.005 | 0.006 | 0.006 |
| density_err.hard | 0.001 | 0.002 | 0.004 | 0.004 |
| density_err.expert | 0.056 | 0.058 | 0.176 | 0.176 |
| note_precision_5ms | 0.921 | 0.915 | 0.976 | 0.971 |
| note_precision_10ms | 0.922 | 0.915 | 0.976 | 0.976 |
| note_precision_20ms | 0.922 | 0.915 | 0.976 | 0.976 |
| note_precision_50ms | 0.924 | 0.917 | 0.977 | 0.977 |
| note_precision_10ms.expert | 0.822 | 0.822 | 0.947 | 0.947 |
| note_timing_p95_ms | 0.050 | 0.103 | 0.043 | 2.304 |
| onset_support_10ms | 0.927 | 0.914 | 0.951 | 0.951 |
| supported_notes | 0.964 | 0.945 | 1.000 | 1.000 |
| supported_notes.expert | 0.861 | 0.855 | 1.000 | 1.000 |
| repeat_consistency | 0.850 | 0.944 | 0.964 | 0.964 |
| downbeat_coverage | 0.960 | 0.959 | 0.958 | 0.958 |
| layer_purity | 0.687 | 0.951 | 0.985 | 0.985 |
| pacing_corr | 0.809 | 0.934 | 0.931 | 0.931 |
| anchored_offset_ms | -1.051 | -1.042 | -1.041 | 0.033 |

Files: `density` `tier_a_struct@0.2.0` 20261207T103833Z_a6cf062.json; `no_conf_floor` `tier_a_struct@0.2.0` 20261207T105355Z_a6cf062.json; `heuristic_v1` `tier_a_struct@0.2.0` 20261207T104416Z_a6cf062.json; `measured` `tier_a_struct@0.2.0` 20261207T104902Z_a6cf062.json

**Tier A**

| Metric | `density` | `no_conf_floor` | `heuristic_v1` | `measured` |
|---|---|---|---|---|
| notes.easy | 48.8 | 49.2 | 48.2 | 48.2 |
| notes.normal | 84.8 | 83.2 | 82.0 | 82.0 |
| notes.hard | 144.5 | 141.3 | 136.0 | 136.0 |
| notes.expert | 200.0 | 200.0 | 152.7 | 152.7 |
| density_err.easy | 0.105 | 0.111 | 0.126 | 0.126 |
| density_err.normal | 0.203 | 0.216 | 0.225 | 0.225 |
| density_err.hard | 0.191 | 0.211 | 0.242 | 0.242 |
| density_err.expert | 0.255 | 0.255 | 0.434 | 0.434 |
| note_precision_5ms | 0.866 | 0.864 | 0.981 | 0.973 |
| note_precision_10ms | 0.867 | 0.866 | 0.983 | 0.983 |
| note_precision_20ms | 0.867 | 0.866 | 0.983 | 0.983 |
| note_precision_50ms | 0.876 | 0.874 | 0.983 | 0.983 |
| note_precision_10ms.expert | 0.734 | 0.734 | 0.960 | 0.960 |
| note_timing_p95_ms | 1.281 | 1.310 | 1.010 | 2.991 |
| onset_support_10ms | 0.863 | 0.869 | 0.945 | 0.943 |
| supported_notes | 0.867 | 0.862 | 1.000 | 1.000 |
| supported_notes.expert | 0.701 | 0.695 | 1.000 | 1.000 |
| repeat_consistency | 0.855 | 0.930 | 0.980 | 0.980 |
| downbeat_coverage | 0.940 | 0.938 | 0.944 | 0.944 |
| layer_purity | 0.774 | 0.936 | 0.990 | 0.990 |
| pacing_corr | 0.496 | 0.597 | 0.801 | 0.801 |
| anchored_offset_ms | -4.408 | -4.411 | -2.877 | -2.378 |

Files: `density` `tier_a@0.1.1` 20261207T103421Z_a6cf062.json; `no_conf_floor` `tier_a@0.1.1` 20261207T105032Z_a6cf062.json; `heuristic_v1` `tier_a@0.1.1` 20261207T103954Z_a6cf062.json; `measured` `tier_a@0.1.1` 20261207T104537Z_a6cf062.json

The ablations and the hybrid on the same events, after the rebase (`39408cb`, which is
`3339682` after the second rebase). `heuristic_v1` here is the rerun: every metric in it is
identical to the `a6cf062` file above (only track T's new `grid_hit_*` keys were added), so
the first rebase changed nothing the selector sees.

**struct**

| Metric | `heuristic_v1` | `no_repeat` | `no_layer` | `hybrid` |
|---|---|---|---|---|
| density_err.easy | 0.010 | 0.010 | 0.010 | 0.010 |
| density_err.expert | 0.176 | 0.176 | 0.176 | 0.176 |
| note_precision_10ms | 0.976 | 0.976 | 0.975 | 0.976 |
| note_precision_10ms.expert | 0.947 | 0.947 | 0.947 | 0.947 |
| onset_support_10ms | 0.951 | 0.951 | 0.950 | 0.949 |
| repeat_consistency | 0.964 | 0.906 | 0.963 | 0.963 |
| repeat_consistency.easy | 0.963 | 0.889 | 0.963 | 0.958 |
| repeat_consistency.expert | 0.942 | 0.942 | 0.942 | 0.942 |
| layer_purity | 0.985 | 0.986 | 0.691 | 0.985 |
| pacing_corr | 0.931 | 0.932 | 0.931 | 0.931 |
| downbeat_coverage | 0.958 | 0.956 | 0.959 | 0.964 |

Files: `heuristic_v1` `tier_a_struct@0.2.0` 20261207T232819Z_39408cb.json; `no_repeat` `tier_a_struct@0.2.0` 20261207T233116Z_39408cb.json; `no_layer` `tier_a_struct@0.2.0` 20261207T233244Z_39408cb.json; `hybrid` `tier_a_struct@0.2.0` 20261207T232947Z_39408cb.json

**Tier A**

| Metric | `heuristic_v1` | `no_repeat` | `no_layer` | `hybrid` |
|---|---|---|---|---|
| density_err.easy | 0.126 | 0.126 | 0.126 | 0.126 |
| density_err.expert | 0.434 | 0.434 | 0.434 | 0.434 |
| note_precision_10ms | 0.983 | 0.983 | 0.983 | 0.983 |
| note_precision_10ms.expert | 0.960 | 0.960 | 0.960 | 0.960 |
| onset_support_10ms | 0.945 | 0.945 | 0.938 | 0.938 |
| repeat_consistency | 0.980 | 0.927 | 0.976 | 0.980 |
| repeat_consistency.easy | 0.993 | 0.875 | 0.993 | 0.993 |
| repeat_consistency.expert | 0.955 | 0.955 | 0.955 | 0.955 |
| layer_purity | 0.990 | 0.990 | 0.900 | 0.983 |
| pacing_corr | 0.801 | 0.801 | 0.822 | 0.823 |
| downbeat_coverage | 0.944 | 0.944 | 0.944 | 0.944 |

Files: `heuristic_v1` `tier_a@0.1.1` 20261207T232400Z_39408cb.json; `no_repeat` `tier_a@0.1.1` 20261207T232518Z_39408cb.json; `no_layer` `tier_a@0.1.1` 20261207T232556Z_39408cb.json; `hybrid` `tier_a@0.1.1` 20261207T232439Z_39408cb.json

- **The rules hold on detected events.** No repeat sharing: repeat consistency 0.964 to 0.906
  (struct; easy 0.963 to 0.889) and 0.980 to 0.927 (Tier A). No layer: layer purity 0.985 to
  0.691 (struct) and 0.990 to 0.900 (Tier A). Nothing else moves by more than 0.01, except Tier A's
  pacing correlation without the layer rule (0.80 to 0.82).
- **The hybrid changes almost nothing.** With `teacher_bonus` 0.3 (a slot gets 0.3 times the
  share of tiers whose generated notes fall within 30 ms of it), every metric is within 0.007
  of `heuristic_v1` except Tier A's pacing correlation (0.80 to 0.82). The prior is too weak against the slot scores to change a greedy choice
  that the budget, the layer and the subdivision limit mostly decide; it was not tuned, and it
  costs a full Mapperatorinator generation (section 3).
- **The confidence floor is the main result.** Without it (`no_conf_floor`, which is what
  1.0.0 did), expert's notes are 82% true onsets (struct) and 73% (Tier A), because the
  selector reaches for weak events (confidence below 0.5) to meet 7.5 per second: on `pop_long`, expert
  notes on events with confidence below 0.5 were 2% true onsets, against 97% above it. With
  events below 0.5 ineligible, note precision at 10 ms is 0.976 (struct) and 0.983 (Tier A),
  every note is supported, repeat consistency and layer purity rise. The price is density:
  expert's error goes from 0.06 to 0.18 (struct) and 0.26 to 0.43 (Tier A). An expert tier
  that is short of notes is better than one with notes on nothing.
- **`heuristic_v1` against `density` on the same events**: repeat consistency 0.964 against
  0.850, layer purity 0.985 against 0.687, pacing correlation 0.93 against 0.81 (struct).
- **Grid against measured times.** On these songs the grid wins (p95 0.04 ms against 2.3 ms)
  because the synthetic onsets are on the grid and the detectors are not exact. `measured`
  moves `anchored_offset_ms` from -1.0 to 0.0, so the 1 ms is the onset envelope's own lag,
  not a chart error. Which is right for humanised real music needs Tier B or C (open
  question).

### 3. The end-to-end reference: Mapperatorinator v32

`e2e_reference` is Mapperatorinator's whole output: its tempo map (red lines), its note
times and its notes, one generation per tier at star ratings 2.0, 3.0, 4.5 and 6.0, converted
by `m2m.osu`, its calibrated bias removed (-25.0 ms, below). `e2e_reference+oracle_tempo` keeps
its notes but snaps them to the true tempo map. `heuristic_full` is the modular pipeline with
nothing from the truth (T's `beat_this`, E's events, R's structure, `heuristic_v1`): the fair
whole-pipeline comparison. `heuristic_v1` (`+oracle_tempo+oracle_stems`) is section 2's row.

**Calibration.** The bias is measured on five of the six Tier A songs (click tracks are
outside Mapperatorinator's training distribution: it places almost no objects on them, so
the brief's click-track cases gave n = 1). Events: -25.0 ms (n = 690, MAD 0.6 ms),
tempo: -25.0 ms (n = 404); per song -23.9 to -25.5 ms, a spread of 1.6 ms, so
the calibration marks it unstable (the rule is 1 ms) and every run warns. Its objects
are 25 ms early on every song; `song_pickup` is the 1.2 ms outlier. Reported, not tuned.
Because five of the six Tier A songs are the calibration songs, its Tier A timing is
in-sample for the bias; `soft_attack` and the struct songs are not.

**Tier A**

| Metric | `e2e` | `e2e+oracle_tempo` | `heuristic_full` | `heuristic_v1+oracle_tempo` | `hybrid+oracle_tempo` |
|---|---|---|---|---|---|
| notes.easy | 58.3 | 58.3 | 45.7 | 48.2 | 48.2 |
| notes.normal | 67.0 | 67.0 | 79.7 | 82.0 | 83.0 |
| notes.hard | 87.5 | 87.5 | 133.3 | 136.0 | 136.0 |
| notes.expert | 102.5 | 102.5 | 158.5 | 152.7 | 152.7 |
| density_err.easy | 0.347 | 0.347 | 0.183 | 0.126 | 0.126 |
| density_err.normal | 0.394 | 0.394 | 0.252 | 0.225 | 0.218 |
| density_err.hard | 0.529 | 0.529 | 0.258 | 0.242 | 0.242 |
| density_err.expert | 0.628 | 0.628 | 0.413 | 0.434 | 0.434 |
| note_precision_5ms | 0.862 | 0.924 | 0.967 | 0.981 | 0.981 |
| note_precision_10ms | 0.921 | 0.925 | 0.969 | 0.983 | 0.983 |
| note_precision_20ms | 0.924 | 0.925 | 0.972 | 0.983 | 0.983 |
| note_precision_50ms | 0.930 | 0.930 | 0.973 | 0.983 | 0.983 |
| note_precision_10ms.easy | 0.974 | 0.974 | 1.000 | 1.000 | 1.000 |
| note_precision_10ms.expert | 0.849 | 0.857 | 0.920 | 0.960 | 0.960 |
| note_timing_bias_ms | 0.869 | 0.012 | 0.545 | -0.011 | -0.006 |
| note_timing_p95_ms | 9.108 | 0.101 | 1.230 | 1.010 | 1.007 |
| onset_support_10ms | 0.878 | 0.881 | 0.965 | 0.945 | 0.938 |
| supported_notes | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| repeat_consistency | 0.715 | 0.715 | 0.971 | 0.980 | 0.980 |
| downbeat_coverage | 0.780 | 0.816 | 0.952 | 0.944 | 0.944 |
| layer_purity | 1.000 | 1.000 | 0.982 | 0.990 | 0.983 |
| pacing_corr | 0.555 | 0.740 | 0.872 | 0.801 | 0.823 |
| subset_consistency | 0.370 | 0.370 | 1.000 | 1.000 | 1.000 |
| anchored_offset_ms | 3.913 | -3.741 | -0.945 | -2.877 | -2.901 |
| bpm_abs_err | 2.976 | 0.000 | 0.000 | 0.000 | 0.000 |
| offset_err_ms | -309.0 | 0.000 | 22.4 | 0.000 | 0.000 |
| downbeat_phase_ok | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| meter_ok | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| grid_hit_10ms | 0.699 | 1.000 | 0.888 | 1.000 | 1.000 |

Files: `e2e` `tier_a@0.1.1` 20261207T143256Z_39408cb.json; `e2e+oracle_tempo` `tier_a@0.1.1` 20261207T143326Z_39408cb.json; `heuristic_full` `tier_a@0.1.1` 20261207T232650Z_39408cb.json; `heuristic_v1+oracle_tempo` `tier_a@0.1.1` 20261207T232400Z_39408cb.json; `hybrid+oracle_tempo` `tier_a@0.1.1` 20261207T232439Z_39408cb.json

**struct**

| Metric | `e2e` | `e2e+oracle_tempo` | `heuristic_full` | `heuristic_v1+oracle_tempo` | `hybrid+oracle_tempo` |
|---|---|---|---|---|---|
| notes.easy | 162.8 | 162.8 | 155.5 | 154.8 | 154.8 |
| notes.normal | 209.8 | 209.8 | 313.0 | 308.8 | 308.8 |
| notes.hard | 273.3 | 273.3 | 520.3 | 516.2 | 516.2 |
| notes.expert | 306.7 | 306.7 | 683.8 | 630.8 | 630.8 |
| density_err.easy | 0.225 | 0.225 | 0.012 | 0.010 | 0.010 |
| density_err.normal | 0.246 | 0.246 | 0.003 | 0.006 | 0.006 |
| density_err.hard | 0.405 | 0.405 | 0.002 | 0.004 | 0.004 |
| density_err.expert | 0.560 | 0.560 | 0.119 | 0.176 | 0.176 |
| note_precision_5ms | 0.766 | 0.979 | 0.845 | 0.976 | 0.976 |
| note_precision_10ms | 0.962 | 0.979 | 0.943 | 0.976 | 0.976 |
| note_precision_20ms | 0.979 | 0.979 | 0.945 | 0.976 | 0.976 |
| note_precision_50ms | 0.979 | 0.979 | 0.948 | 0.977 | 0.977 |
| note_precision_10ms.easy | 0.981 | 0.994 | 0.997 | 0.999 | 0.999 |
| note_precision_10ms.expert | 0.956 | 0.975 | 0.870 | 0.947 | 0.947 |
| note_timing_bias_ms | -0.586 | 0.007 | 0.574 | 0.005 | 0.004 |
| note_timing_p95_ms | 8.666 | 0.007 | 6.833 | 0.043 | 0.045 |
| onset_support_10ms | 0.929 | 0.937 | 0.930 | 0.951 | 0.949 |
| supported_notes | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| repeat_consistency | 0.464 | 0.465 | 0.842 | 0.964 | 0.963 |
| downbeat_coverage | 0.937 | 0.942 | 0.946 | 0.958 | 0.964 |
| layer_purity | 1.000 | 1.000 | 0.967 | 0.985 | 0.985 |
| pacing_corr | 0.784 | 0.815 | 0.895 | 0.931 | 0.931 |
| subset_consistency | 0.274 | 0.274 | 1.000 | 1.000 | 1.000 |
| anchored_offset_ms | -1.042 | -1.045 | -1.361 | -1.041 | -1.049 |
| bpm_abs_err | 0.003 | 0.000 | 0.891 | 0.000 | 0.000 |
| offset_err_ms | 796.7 | 0.000 | 0.877 | 0.000 | 0.000 |
| downbeat_phase_ok | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| meter_ok | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| grid_hit_10ms | 0.840 | 1.000 | 0.902 | 1.000 | 1.000 |

Files: `e2e` `tier_a_struct@0.2.0` 20261207T223957Z_39408cb.json; `e2e+oracle_tempo` `tier_a_struct@0.2.0` 20261207T224023Z_39408cb.json; `heuristic_full` `tier_a_struct@0.2.0` 20261207T233429Z_39408cb.json; `heuristic_v1+oracle_tempo` `tier_a_struct@0.2.0` 20261207T232819Z_39408cb.json; `hybrid+oracle_tempo` `tier_a_struct@0.2.0` 20261207T232947Z_39408cb.json

- **Note timing is comparable; everything structural is not.** On the true tempo map,
  Mapperatorinator's notes are as close to true onsets as `heuristic_v1`'s on struct (0.979
  against 0.976 at 10 ms) and less close on Tier A (0.925 against 0.983). But its tiers are
  four independent generations: 27% (struct) and 37% (Tier A) of a tier's notes are in the
  next harder one, against 100% (BENCHMARK.md asks for strict subsets). Repeated sections are
  charted differently (repeat consistency 0.46 struct, 0.72 Tier A, against 0.96 and 0.98),
  and density follows section intensity less (pacing correlation 0.78 against 0.93 on struct).
- **Its star ratings do not reach the tier densities.** On struct its tiers average 1.5, 1.9,
  2.5 and 2.8 notes per second at 2.0 to 6.0 stars against the placeholders 1.5, 3, 5 and 7.5;
  expert's density error is 0.56. From 2 to 6 stars the rate less than doubles; osu!'s star
  rating also counts cursor movement between objects, which this format does not have.
- **Its own tempo map is good on steady songs and fails on `soft_attack`.** BPM within 0.003 on
  struct and on five Tier A songs, phase and metre right everywhere, the grid within 10 ms of
  the true beats for 84% (struct) and 70% (Tier A) of them, because its red lines are whole
  milliseconds (note precision at 5 ms 0.77 on struct, 0.98 with the true map). `offset_err_ms`
  is large (797 ms struct, -1874 ms on `song_pickup`) only because its first red line starts a
  bar away from the truth's beat 0; the bar lines are right. On `soft_attack` (bowed notes,
  slow attacks) it writes 16 tempo segments at 1.21 times the tempo and its onset F at 10 ms
  is 0.06: the one Tier A song outside its calibration set.
- **Holds.** Mapperatorinator makes many sliders, so its charts have holds (on the human's
  song, 173 to 227 per tier); `heuristic_v1` has almost none (failures, below).
- `layer_purity` and `supported_notes` are 1.0 for it by construction (its notes are its own
  events, all of one class and one stem); compare `onset_support_10ms` instead: 0.93 against
  0.95 (struct), 0.88 against 0.95 (Tier A).
- **Whole pipeline against whole pipeline, nothing from the truth** (`heuristic_full` against
  `e2e`): on struct, note precision 0.943 against 0.962 at 10 ms and 0.845 against 0.766 at
  5 ms; expert 0.870 against 0.956. `heuristic_full` is 0.03 below section 2's oracle-tempo
  row: `beat_this` is right on five of the six struct songs (BPM exact, beat 0 within 1.2 ms)
  but reads `trap` at 1.037 times the tempo, and the `grid` time basis carries a map's error
  into every note (note timing p95 6.8 ms against 0.04). Densities, subsets, repeats and
  pacing are all `heuristic_full`'s. Its events include Basic Pitch notes, which track E has
  since ruled ineligible (below); Phase 2 reruns this comparison with eligible events.

**Cost.** Mapperatorinator on CPU (6 threads, shared machine) takes 10 to 20 times the
audio's length for four tiers (median 14): 5.7 minutes for `song_34` (28 s), 33 minutes for `edm` (139 s),
43 minutes for the human's song (160 s); 4.3 hours for the 14 songs generated here (18
minutes of audio), measured inside the generation (`done.json`, `runs[tier].wall_s`; waiting for
the heavy lock is not counted, but other jobs shared the CPU). Peak RSS 2.9 GB. Result files
understate it: generations are cached by audio and settings, so a bench reads the cache. The
whole modular pipeline (`heuristic_full`: ADTOF, Basic Pitch, `beat_this`, structure, selection)
took 7 to 19 s per song on the same songs, 0.1 to 0.25 times the audio's length: 50 to 100
times cheaper.

### 4. Tier C: the human's song

`user song 1` (160 s, `shared/datasets/user_songs/`). Charts, chartplot pages and audition
files are in `shared/cache/track_c/user_song_1_*/`; nothing from it is committed or copied out of
`shared/`.

**The human's answers that apply (docs/DECISIONS.md, 2026-12-07):**

- **Beat level: 150 BPM.** Track T's `tempo.beat_this` reads 75 BPM and `dsp_comb` 150, both
  with beat 0 at 0.356 s; the human chose 150. The modular chart therefore uses `--bpm 150`
  (T's override keeps the detected beat 0 and votes metre and phase), not T's 75 BPM map. The
  beat level matters to the selector beyond the bar length: every tier's finest subdivision
  is in beats, so at 150 BPM easy's half-beat limit is 200 ms between notes and hard's
  quarter-beat limit 100 ms; on the 75 BPM map they would be 400 ms and 200 ms, and hard
  could not exceed 5 notes per second anywhere. Phrases (4 bars) are 6.4 s at 150 BPM.
- **Notes follow the audible attack, not the note start.** Where they differ (slow attacks),
  the attack is right. The selector never moves a time, so this is decided upstream (track
  E's refinement toward the attack); for track C it means (a) Tier A's `soft_attack` truth is
  the note start, so note precision there under-rates a chart that follows the attack; it
  stays in the Tier A tables but is not evidence against a variant; (b) with the
  `grid` time basis an attack only stays where it is if it lands within the lattice's tau
  (12 ms) of an allowed grid line. One that lands nowhere near a line is off-grid and, under
  the brief's eligibility rule, never charted; one that lands near a finer line is charted
  on that line, a subdivision the music does not play. The rule and the basis were set before
  this answer; how slow-attack notes should be timed (`measured`, or eligible off the grid)
  is an open question.

**Runs** (final charts at `3339682`, structure `bars_selfsim` 0.4.1; `m2m run`):

- `heuristic_v1, 150 BPM`: `c_heuristic_adtof_bp --bpm 150` (ADTOF drums, Basic Pitch notes on
  the mixture, `heuristic_v1`), under the heavy lock.
- `e2e, 150 BPM`: `e2e_reference --bpm 150`, Mapperatorinator's notes snapped to the human's
  150 BPM map.
- `e2e, its own tempo`: `e2e_reference`. Mapperatorinator chose 150 BPM by itself, with beat 0
  at 0.350 s, 6.3 ms before T's 0.356 s; `anchored_offset_ms` shows the same 6.3 ms.
- The last column is the first modular chart, before the rebase (`39408cb`, `bars_selfsim`
  0.3.0: 23 sections in four repeat clusters, against 0.4.1's nine: intro, three build and
  drop pairs, a bridge and an outro, the three drops in one cluster). Its notes are almost the
  same; repeat consistency and pacing are measured against each chart's own sections, so
  those two rows do not compare across structure versions.

There is no truth for this song, so the metrics are the truth-free ones.

Each cell: easy / normal / hard / expert.

| Metric | `heuristic_v1, 150 BPM` | `e2e, 150 BPM` | `e2e, its own tempo` | `heuristic_v1, 150 BPM, bars_selfsim 0.3.0` |
|---|---|---|---|---|
| notes | 239 / 449 / 511 / 634 | 306 / 441 / 683 / 739 | 306 / 441 / 683 / 739 | 237 / 448 / 511 / 634 |
| holds | 1 / 1 / 1 / 7 | 192 / 225 / 227 / 173 | 192 / 225 / 227 / 173 | 0 / 0 / 0 / 6 |
| density_err | 0.00 / 0.06 / 0.36 / 0.47 | 0.28 / 0.08 / 0.15 / 0.38 | 0.28 / 0.08 / 0.15 / 0.38 | 0.01 / 0.06 / 0.36 / 0.47 |
| onset_support_10ms | 0.88 / 0.87 / 0.84 / 0.76 | 0.82 / 0.79 / 0.79 / 0.77 | 0.80 / 0.76 / 0.77 / 0.74 | 0.87 / 0.87 / 0.84 / 0.76 |
| onset_support_20ms | 0.89 / 0.88 / 0.85 / 0.80 | 0.85 / 0.82 / 0.82 / 0.80 | 0.84 / 0.81 / 0.81 / 0.79 | 0.89 / 0.88 / 0.85 / 0.80 |
| downbeat_coverage | 0.42 / 0.60 / 0.59 / 0.59 | 0.83 / 0.84 / 0.93 / 0.98 | 0.83 / 0.84 / 0.93 / 0.98 | 0.46 / 0.60 / 0.59 / 0.59 |
| repeat_consistency | 0.91 / 0.83 / 0.81 / 0.69 | 0.53 / 0.64 / 0.83 / 0.80 | 0.53 / 0.64 / 0.83 / 0.80 | 0.76 / 0.61 / 0.54 / 0.46 |
| pacing_corr | 0.91 / 0.82 / 0.82 / 0.78 | 0.74 / 0.60 / 0.83 / 0.74 | 0.81 / 0.67 / 0.88 / 0.74 | 0.88 / 0.70 / 0.69 / 0.69 |
| layer_purity | 0.98 / 0.97 / 0.96 / 0.82 | 1.00 / 1.00 / 1.00 / 1.00 | 1.00 / 1.00 / 1.00 / 1.00 | 0.98 / 0.97 / 0.96 / 0.81 |
| subset_consistency | 1.00 / 1.00 / 1.00 | 0.39 / 0.30 / 0.40 | 0.39 / 0.30 / 0.40 | 1.00 / 1.00 / 1.00 |
| anchored_offset_ms | -0.0 / -0.0 / -0.1 / -0.1 | -0.1 / -0.1 / -0.1 / -0.1 | -6.3 / -6.3 / -6.3 / -6.3 | -0.0 / -0.0 / -0.1 / -0.1 |

Files: `shared/cache/track_c/<column>/chart.json` and `chartcheck.txt`: `heuristic_v1, 150 BPM` user_song_1_heuristic_bpm150_s041; `e2e, 150 BPM` user_song_1_e2e_reference_bpm150_s041; `e2e, its own tempo` user_song_1_e2e_reference_s041; `heuristic_v1, 150 BPM, bars_selfsim 0.3.0` user_song_1_heuristic_bpm150.

- **Selection.** `heuristic_v1` meets easy's and normal's densities (error 0.00 and 0.06),
  keeps strict subsets, and its notes sit on stronger onsets than Mapperatorinator's at easy
  to hard (`onset_support_10ms` 0.88 / 0.87 / 0.84 against 0.82 / 0.79 / 0.79; equal at
  expert). With 0.4.1's sections it repeats the drops more consistently at easy and normal
  (0.91 and 0.83 against 0.53 and 0.64) and less at hard and expert (0.81 and 0.69 against
  0.83 and 0.80).
- **Hard and expert are short of material** (3.2 and 4.0 notes per second against 5 and 7.5).
  Of 1,399 events, 860 are eligible (on the grid, confidence at least 0.5). 213 are off the
  grid: 171 of Basic Pitch's 444 notes (39%), 42 hi-hats, no kick or snare.
- **Downbeats: the 150 BPM bar is half the kick's.** The kick lands on the downbeat of 66% of
  even-numbered bars and of no odd-numbered bar: the drums repeat every two of the human's
  bars. Only 59% of bar lines carry an eligible event, which is exactly hard's and expert's
  `downbeat_coverage`. Mapperatorinator places notes on 83% to 98% of bar lines, because it
  puts its own notes on any sound there. A downbeat rule for the selector cannot fix this:
  the selector never creates a time, so a bar line without a detected event stays empty.
- **Holds:** 1 per tier (7 in expert) against 173 to 227 in Mapperatorinator's; the drums
  lead every phrase (failures).
- **Listening:** not done (it needs a listener). The click overlays for every tier and chart
  are `shared/cache/track_c/<run>/audition_<tier>.flac`, and the plots of the lattice and
  tiers over the onset envelope, per section, are `chartplot.html` beside them.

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

## What depends on the Basic Pitch notes

Every detected-event result here (sections 2 to 4) uses `adtof_bp_selrefine`, track E's
recommended events when these runs started: ADTOF drums on the mixture plus Basic Pitch notes.
Track E has since found that Basic Pitch notes fail the Tier A timing gate in every
configuration (docs/tracks/E.md, merged at `38e970b`), so those events are **not eligible**;
the events default is now `adtof_mix_selrefine` (ADTOF drums only), and `adtof_dsp_selrefine`
(ADTOF drums plus SuperFlux notes on the stems) is eligible. Nothing was rerun for this.

Does not depend on them (shown with the true events, section 1):

- one layer per phrase raises layer purity, intensity pacing raises pacing correlation, repeat
  sharing raises repeat consistency, each tier is a strict subset of the next, and densities
  meet their targets wherever the material allows;
- Tier A's expert tier is short of material even on the true onsets;
- the `grid` time basis inherits the tempo map's error (`trap`, section 3);
- Mapperatorinator's properties (independent tiers, inconsistent repeats, densities, cost).

Depends on them:

- **the size of the confidence floor's gain.** It was measured on events that include Basic
  Pitch notes. It does not act on them alone: on the human's song it removes 150 of 444 Basic
  Pitch notes but also 198 of 667 ADTOF hi-hats and 49 of 286 kicks and snares. Its effect on
  eligible events, and whether 0.5 is the right floor there, is unmeasured. It stays the
  default (a floor at the support threshold removes only unsupported material), to be measured
  again on eligible events.
- **every note-precision and onset-support number on detected events**, and the whole-pipeline
  comparison with Mapperatorinator (`heuristic_full` against `e2e`). Phase 2 reruns it.
- **the layer rule on detected events.** With `adtof_mix_selrefine` every event is on one
  stem, so the layer rule has nothing to choose between and `layer_purity` is 1.0 by
  construction; with `adtof_dsp_selrefine` it has drums against the pitched stems again.
- **holds**, which come only from long pitched or vocal events; with drums-only events there
  are none (failures).
- **density on the human's song**, where the hard and expert tiers are already short of
  eligible material with the Basic Pitch notes included.

## Recommendation

`heuristic_v1` 1.1.0 as the selector, with its defaults: `time_basis: grid`, confidence floor
0.5, phrases of 4 bars, repeat sharing on, the placeholder tiers. It is the only variant
that gives strict subsets, consistent repeats and paced density together, it is rule-based
(MIT, no weights) and it costs nothing next to the analysis stages. Keep `e2e_reference` as
the benchmark's end-to-end profile, not as a candidate. Do not adopt `hybrid_teacher` as it
is. Rerun section 2 and the whole-pipeline comparison on eligible events
(`adtof_mix_selrefine`, `adtof_dsp_selrefine`) before fixing the confidence floor.

## Failures

- **No holds when drums lead.** Holds come from the phrase's notes only, and the layer is
  drums in most phrases: on `pop_long` drums lead 16 of 17 phrases and every tier has 0 holds
  although the lattice has 1,106 long pitched events; with the layer rule off, easy has 10.
  On the human's song only expert has holds (6), against 173 to 227 per tier in
  Mapperatorinator's charts. The selector was not changed for this (open questions).
  Version 2 addresses it ("Version 2: long notes").
- **Expert is short of material.** With the confidence floor, expert's density error is 0.18
  (struct) and 0.43 (Tier A); on the human's song hard and expert reach 3.2 and 4.0 notes per
  second against 5 and 7.5. An expert tier with fewer notes was preferred to notes on nothing.
- **The loop corruption is weakly detected on loop-built songs**, and `repeat_consistency`
  rises under it (a looped chart is perfectly repetitive); see the corruption table.
- **Mapperatorinator cannot be calibrated on click tracks** (it places almost no objects on
  them). It was calibrated on five Tier A songs instead, a deviation from the brief; its bias
  is flagged unstable (1.6 ms between songs against the 1 ms rule), and its Tier A timing is
  in-sample for that bias.
- **`hybrid_teacher` has no measurable effect** at its default weight.
- **`learned_selector` was not attempted**: there is no training data whose terms are known
  to allow it (open questions), and the heuristic's results left little for it to show on
  Tier A.

## Open questions

1. **Holds and the layer.** Options: choose the layer per tier with that tier's own budget
   as K (easy can follow a sparse pitched layer that cannot carry expert); allow holds from a
   sustained event co-located with a layer note; or a hold budget per tier. Which does the
   human want a chart to feel like? (Version 2 takes the second option and a budget variant:
   "Version 2: long notes".)
2. **Time basis and slow attacks.** `grid` wins on synthetic songs and on drums; with a real
   tempo map it carries the map's error into every note (`trap`), and under the human's
   audible-attack answer a slow attack is either off-grid (never charted) or moved to a grid
   line. Should slow-attack or off-grid events be eligible with their measured time?
3. **Tier densities.** The placeholders (1.5, 3, 5, 7.5 notes per second, half-beat to any
   subdivision) are unreached at expert on most songs. Lower expert, or let it exceed the
   finest subdivision?
4. **`ref_f1_25ms`** needs human charts for Tier C and their sync convention (osu! charts carry
   an audio-lead offset of their own); none exist yet.
5. **Training data for `learned_selector`.** Mapperatorinator's weights are MIT, but its
   training data (`project-riz/osu-beatmaps`, community beatmaps) has no stated licence for
   training another model. May a selector of ours be trained on human osu! charts, and which?
6. **Mapperatorinator's bias** is stable within a song (MAD at most 0.75 ms) but spreads 1.6
   ms between songs. Accept it as measured, or does the 1 ms rule exclude the profile?
7. **Beat level in the pipeline.** The human chose 150 BPM for their song, and Mapperatorinator
   chose 150 BPM by itself (beat 0 6.3 ms from T's). Track T's `beat_this` reads 75. Until the
   pipeline has a beat-level preference, the selector's subdivision limits (in beats) change
   with it.

## Commits

Results name the commit they ran at. The branch was rebased twice: onto main after track T
merged (`463a188` became `5eebc8c`; `a6cf062` became `2203ad3`), and onto main after S, R and E
merged (`39408cb` became `3339682`). Neither rebase changed a file the selector benches use;
the `heuristic_adtof_bp` rerun after the first is identical to the run before it. The human's
song's final charts ran at `3339682`.

Version 2 (long notes) was rebased onto main `202fb7f` and committed as `4c79730` (planner,
hold metrics, audition), `1ab3695` (`hold_budget`, the `_bp` profiles) and `5eebf5a` (a truth
sustained sound per stem, class and onset); every version 2 result ran at `5eebf5a`. It was
then rebased onto main `fd3e4f9` (S's level gate, `--double-tempo`/`--half-tempo`): `4c79730`
became `0a6d6ec`, `1ab3695` became `8c8b6cf`, `5eebf5a` became `d2b510f` and the report
`49ef864` became `7b91874`. Main's changes are off unless a profile sets
`timing_level_gate_db` or a run passes a tempo scale, and the `c_holds_*` profiles do neither,
so the results stand.

Version 2, step 2 (holds on track E's events): rebased onto main `a41b28e`; `0da5117` (the
`holds_kick808_*` profiles, the per-family hold scorer, the 808 truth and the
`holds_cross_family` corruption) and `78cfa1e` (the `easy1p5` diagnostic profile). The step's
results ran at those two commits on a clean tree. After rebasing onto main
`e1bfa4c`, the 808 truth's 20 dB end (agreed with track E) was committed on top.

Taps inside a long note: rebased onto main `fa7a6e2` (the task 1 commits, cherry-picked to main
as `9f1d958..5ab6968`, dropped out). `31721e8` (the inner-tap options, ties, `hold_lane_overlap`),
`8d5d8cf` (profiles), `bcd9f10` (absorb in a single-lane replace tier), `97211b6` (the split
candidates keep split's settings), `6e972a3` (absorb on drum holds only, heuristic_v1 1.3.1) and
`9009eb7` (the default, split_v1 0.7.0). Results ran on clean trees at `bcd9f10`, `97211b6` and
`9009eb7`, as named in that section.

Version 3: rebased onto main `1aba759`. `72c5d07` (the derivation, the ladder, the profiles, the
exporter's piece charts), `74a8fa7` (`prominent` per beat by peak level), `51d3a3c` (kit lanes
keep an easier tier's notes, split_v1 0.8.1) and `d3d6b35` (repeats share the rule's lift,
split_v1 0.8.2). The rule candidates' results and every audition ran on a clean tree at
`d3d6b35`; the whole-song-only profiles on Tier A, struct, 808 and E-GMD at `74a8fa7`, which they
share with `d3d6b35` (neither later commit touches them). One rock `split` run started 25 s before
`d3d6b35` was committed and is stamped `51d3a3c-dirty`; it was rerun clean, and the clean run is
the one reported.

Version 4: rebased onto main `72f682f`. `7b0a1d5` (piece charts as charts of the file and `from`
on every derived note, split_v1 0.9.0, the exporter reading them, the goldens), `e889d86` (the
rule `pulse_lead` and the profile `v4_pulse_lead`) and `19d9cf4` (the profile's comment only).
The clips, the `v4_*` folders and the window overlaps are selections at `e889d86`, replayed on
the version 3 runs' events. The benches and the paired bootstraps ran on a clean tree at
`19d9cf4`.

Version 5: rebased onto main past `9b0390d` (`3a7a3ff`). `76fa5ea` (`ride_lane`, split_v1
0.10.0, heuristic_v1 1.4.1, the exporter's ride maps, the profile `split_ride_lane`), `3d1ab24`
(easy changes only lanes, split_v1 0.10.1, heuristic_v1 1.4.2), `f231315` (`m2m.replay`) and
`e8faec4` (`whole_song` merges the ladder key by key); after the report, the ladder's `curve`
(split_v1 0.10.2), for track H's search.
The two rock lattices ran at `76fa5ea` with this section's scratch profiles (the `src/m2m/replay.py`
and its test untracked then; no source file changed during the runs). The per-tier numbers are
selections at `3d1ab24` replayed on them.

Version 6: rebased onto main `78c221c`. `e98fd62` (the ladder's curve, split_v1 0.10.2, from
version 5), `dc4fa18` (`keys`, split_v1 0.11.0: `m2m.keys`, rule 12, the profiles, the beatmap
docs), `0db0abb` (0.11.1: the chord cap and the search's merge key), `b9fdf55` and `a5949ec`
(the contract diff; the profiles repeat main's `split`, `ride_lane` included). The 25-song run,
the clips and the `v6_*` folders are selections at `a5949ec` on a clean tree.

Version 7: on main `936caca`. `386dc18` (split_v1 0.11.2: even hands in `contour` and
`piece_melody`), `1ff1bf6` (`pattern` in `split`, `split_one_lane`, a keys chord as one onset
in every metric), `0a21d8d` (this section's part 1), `7a733e4` (split_v1 0.12.0:
`onset_gap_ms`, the profiles `split_onset_gap20` and `split_onset_gap35`), `69bf810` (0.12.1:
`onset_gap_keep`, the profiles `split_onset_gap35_confident` and `split_onset_gap35_grid`, chord
tones keep the gap). Tier A's whole-song bench ran at `1ff1bf6`. The part benches of `split`,
gap20 and gap35 ran at `7a733e4`; `confident` and `grid` ran at `69bf810`. Every run was on a
clean tree.
After the rebase onto main `6099cfe`: `8dc136a` and `bf2379b` (0.12.1 and part 2, rebased),
`e948493` (split_v1 0.12.2: `onset_gap_same_position`, the two `_chords` profiles), `6052d5b`
(0.12.3: `keys.voices`), `555dc32` (the `keys` golden package). The `_chords` benches ran at
`e948493` on a clean tree. The flam readings and the `keys` replays are scratch scripts on
the kept charts and the cached songs; no tracked file changed during the benches.

Version 8: on main `4e99fea`. `dc1c800` (piano's onset gap in `split`, `split_no_onset_gap`),
`aba127d` (split_v1 0.13.0: `mix_pool`, `mix_pool_divisors`, `mix_heuristic`, the profiles
`split_mix_parts`, `split_mix_parts16` and `split_mix_floor03`), then this section with the
docstring's corrected shares. Tier A's benches ran at `aba127d` on a clean tree. The clips, the
pool census, the Tier A diagnosis and the rock and Slakh evaluations are scratch replays
(`m2m.replay`, nothing written to the work dirs). The Tier A and Tier B replays ran on the
option's code before `aba127d`, when `mix_pool_divisors` still defaulted to any level: each
variant named its levels, and "parts, any level" named none.

Version 9: on main `275f483`. `8ac958b` (`split_mix_parts16`, the strict YAML test), `e69531a`
(the winner in `split`, `split_keys_v7`, `holds_kick808_absorb_osu`), `6d9ea91` (split_v1
0.13.1, guitar's and vocals' gaps, `split_onset_gap_piano`), then this section. Tier A's
benches ran at `e69531a` and `6d9ea91` on a clean tree, selection only, on hard-linked copies
of version 7's work dirs. The clips and the replays are scratch replays (`m2m.replay`, nothing
written to the work dirs).
