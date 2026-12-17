# Track O: the beat level (tempo octave)

Status 2026-12-16, branch `track-o-tempo-octave` (rebased on `692cdbc`).
Brief: `tracks/O-tempo-octave.md`.

## Verdict

**The tempo stage now chooses the beat level** (`tempo.beat_this` 0.5.0, `m2m.tempofit` step 4b,
on by default in every Beat This! variant; profile `level_off` keeps the tracker's level).
**The confirmatory run on track F's pool A passes** (2 fixed, 1 broken, of 188 songs; below).

- **What it does:** it doubles a tracker tempo under 95 BPM when the music and the tracker both
  count the half-beats. All four conditions must hold:

  | evidence (on the tracker's grid) | threshold | user song 1 | tier_a_808 sine / limited |
  |---|---|---|---|
  | tracker's main tempo | < 95 BPM | 75 | 75 / 75 |
  | Beat This! beat logit at the half-beats, 90th percentile over the song | > −8 | −4.8 | −6.8 / −2.7 |
  | hi-hat band (6–16 kHz) onset strength at the quarter-beats / at the beats, medians | > 0.6 | 1.07 | 0.70 / 0.87 |
  | onsets per beat (full-band envelope) | ≥ 1 | 6.5 | 5.8 / 6.8 |

  A trap or 808 song at 150 read as 75 has hats on the slow 16ths, and the tracker gives its
  half-beats some weight. A slow song has neither, and a pad has no onsets.
- **How it doubles** (invariants 1 to 3):
  - The fit's period halves and its beat indices double, so every measured beat keeps its
    sample and a new beat falls exactly halfway (as `--double-tempo` does).
  - Anchors stay integer samples from the fit, and beats stay exact rationals.
  - No time is measured anew, so the calibration is unchanged. All 8 variants were recalibrated
    at 0.5.0 with identical numbers (beat_this −3.946 ms, MAD 0).
- **Metre and downbeat:** they are voted again at the doubled level. The model's downbeat
  probability is read on the new grid. The loudness accent is measured among the tracker's own
  beats (the even ones), because against the new, quieter half-beats every old beat is an
  accent, and the backbeat filter would cancel the lot.
- **What the user sees:** the map carries a warning, and `m2m run` prints
  `150 BPM detected, …, twice the tracker's 75 (beat level rule). If the beat you hear is 75 BPM, rerun with --half-tempo`.
  The old warning (`level_check`) stays for undoubled maps.

## Evidence

All numbers come from replaying the tempo stage's fit (`tempo_beat_this.fit_arrays`) on every
cached Beat This! run: activations plus canonical audio, no new inference except the tempo stage
on items without a run. A level counts as "same" when the BPM is within 4 %. Tier H: train songs
only (track H's `splits.json`); no held-out song was read.

### Tier A (truth)

The tempo gates (|offset| ≤ 3 ms, BPM error ≤ 0.01, downbeat phase, metre) on every gated
item, replayed (flac and mp3):

| set | gated items | pass before → after | items the rule doubles |
|---|---|---|---|
| tier_a | 30 | 30 → 30 | 0 |
| tier_a_808 | 10 | **6 → 10** | 4 (sine_150, limited_150; flac and mp3_320) |
| tier_a_struct | 12 | 12 → 12 | 0 |
| tier_a_ring (0.1.0 and 0.2.0) | 6 + 6 | 6 → 6, 6 → 6 | 0 |

- **The doubled 808 songs:** BPM error 0, offset ≤ 0.5 ms, downbeat phase and 4/4 right at 150.
- **The nearest Tier A item to the thresholds:** sine_150's hi-hat ratio is 0.70 against a
  threshold of 0.6. A threshold of 0.7 loses it.
- **soft_attack** (84 BPM, ungated) has no onsets above the floor, so the rule leaves it alone.

**Bench** (`m2m bench --profile default`, the same items as track A's 12be35a results, flac;
results in `shared/results/P/O.default+a*/…_07c98fb.json`):

| set | items | gates before → after | metrics that differ from 12be35a |
|---|---|---|---|
| tier_a | 33 | pass → pass | none |
| tier_a_808 | 5 | **fail → pass** | octave_ok 0.6 → 1.0, BPM error 30 → 0, grid hits at 5 ms 0.61 → 1.0, and the charts (below) |
| tier_a_struct | 6 | pass → pass | none |
| tier_a_ring | 3 | pass → pass | none |

- **808 charts at 150:** event F1 (0.848) and timing p99 (3.78 ms) are unchanged.
  - Whole-song density error 0.150 → 0.107.
  - More holds: drums.expert 16.8 → 24.4 per song, hold recall 0.30 → 0.45.
  - Worse: drums.normal density error 0.57 → 0.70, and drums.easy downbeat coverage
    0.99 → 0.94.

### Tier H train songs (charters' BPM; osu! aggregated)

Charter's main BPM against ours: **same / charter double / charter half / other**, before (the
tracker's level, `level_off`) → after (the default). 184 train songs; osu! is counted only in
aggregate.

| set | n | same | charter double | charter half | other |
|---|---|---|---|---|---|
| StepMania | 33 | 26 → 27 (79 → 82 %) | 5 → 4 | 2 → 2 | 0 → 0 |
| BMS | 51 | 43 → 45 (84 → 88 %) | 7 → 5 | 0 → 0 | 1 → 1 |
| Clone Hero | 40 | 34 → 35 (85 → 88 %) | 2 → 1 | 3 → 3 | 1 → 1 |
| osu!mania 4K | 60 | 51 → 52 (85 → 87 %) | 6 → 5 | 1 → 1 | 2 → 2 |
| **all** | 184 | 154 → 159 | 20 → 15 | 6 → 6 | 4 → 4 |

"Same" by the charter's tempo band, before → after:

| set | < 100 | 100–130 | 130–160 | 160–190 | ≥ 190 |
|---|---|---|---|---|---|
| StepMania | 1 → 1 of 1 | 5 → 5 of 6 | 5 → 5 of 5 | 9 → 10 of 12 | 6 → 6 of 9 |
| BMS | 3 → 3 of 3 | 11 → 11 of 11 | 10 → 10 of 10 | 14 → 16 of 19 | 5 → 5 of 8 |
| Clone Hero | 3 → 3 of 6 | 13 → 13 of 14 | 16 → 17 of 18 | 1 → 1 of 1 | 1 → 1 of 1 |
| osu!mania 4K | 5 → 5 of 5 | 10 → 10 of 10 | 8 → 9 of 12 | 18 → 18 of 21 | 10 → 10 of 12 |

- **Precision and recall:** 22 train songs read under 95 BPM. The charters double 13 of them and
  keep 9. The rule doubles 5, and all 5 are charter doubles: **5 fixed, 0 broken**.
- **What stays wrong:**
  - 8 slow readings the charters double. Each fails at least one test: 6 lack the half-beat
    logit, 6 lack the hats, and 4 lack both.
  - 7 charter doubles read at 95 BPM or more, above the rule's range (see below).
  - 6 charter halves: we are already faster than the charter, and the rule never halves.

### Tier B tempo keys, before and after (tempo stage replayed)

Truth tempo map against the default's, before → after, all 542 Tier B items with a tempo map
(15 sets). Same / truth double / truth half / other, as for the charters.

| set | n | same | truth double | truth half | other |
|---|---|---|---|---|---|
| babyslakh | 20 | 17 → **18** | 1 → 0 | 0 → 0 | 2 → 2 |
| egmd | 86 | 85 → 85 | 0 → 0 | 1 → 1 | 0 → 0 |
| egmd_mix | 96 | 96 → 96 | 0 → 0 | 0 → 0 | 0 → 0 |
| electronic | 25 | 22 → 22 | 1 → 1 | 1 → 1 | 1 → 1 |
| harmonix | 32 | 32 → 32 | 0 → 0 | 0 → 0 | 0 → 0 |
| pop | 25 | 18 → **17** | 3 → 3 | 3 → 4 | 1 → 1 |
| rap | 25 | 20 → **21** | 3 → 2 | 1 → 1 | 1 → 1 |
| rock | 25 | 18 → 18 | 1 → 1 | 6 → 6 | 0 → 0 |
| rock_live | 25 | 24 → 24 | 0 → 0 | 1 → 1 | 0 → 0 |
| rock_whole | 5 | 5 → 5 | 0 → 0 | 0 → 0 | 0 → 0 |
| rwc_p_split | 30 | 30 → 30 | 0 → 0 | 0 → 0 | 0 → 0 |
| salami | 16 | 2 → 2 | 0 → 0 | 0 → 0 | 14 → 14 |
| slakh_split | 20 | 17 → 17 | 0 → 0 | 0 → 0 | 3 → 3 |
| slakh_test_split | 32 | 28 → 28 | 0 → 0 | 3 → 3 | 1 → 1 |
| vocal_construct, mixes | 40 | 34 → 34 | 0 → 0 | 4 → 4 | 2 → 2 |
| vocal_construct, solo voice | 40 | 7 → **5** | 0 → 0 | 0 → 2 | 33 → 33 |

- **The rule doubles 21 Tier B items: 2 fixed, 3 broken.**
  - Of the 5 that are full mixes, 2 are fixed (babyslakh, rap) and 1 is broken (a pop song at
    89 BPM). Two salami songs are wrong either way. Downbeat phase and metre are unchanged on
    all 5.
  - The other 16 are **solo voice** (`vocal_construct`, `voice` items: an a cappella stem, no
    drums). The tracker was already wrong on 33 of these 40, and doubling breaks 2 more.
    - With no hats, sibilance fills the 6–16 kHz band about evenly, so the hi-hat ratio sits
      near 1 (0.82–1.13).
    - Downbeat phase right 3 → 0; metre right 11 → 15.
  - No mix in Harmonix, RWC-P, Slakh or E-GMD is doubled.

### What does not separate (tried on train, rejected)

- **Tempo alone:**
  - Read under 80 BPM, the charters double all 5 train songs, but Tier B's truth keeps the slow
    level in 48 of 56 mixes (4 doubles).
  - Read under 95 BPM, the charters double 13 of 22, and Tier B's truth doubles 8 of 159.
- **Logistic scores fitted on the charters** (tempo and the level evidence): they break 17 to 32
  Tier B songs that sit at the right slow level, and Tier A's tempo-change song. They learn the
  rhythm-game convention, not the beat.
- **Raising the tempo limit:** a limit of 100 BPM breaks more Tier B songs. Tier B mixes read at
  95–140 BPM are at the truth's level 280 of 297 times, and all 37 Harmonix and RWC-P songs
  there. The 6 train charter doubles in that range are the charters' convention, and they stay
  at the tracker's level.

## Confirmatory run (track F's pool A): PASS

**The rule** was fixed in `docs/DECISIONS.md` (`692cdbc`) before pool A was opened:
- **Data:** pool A (StepMania 40, BMS 70 from G2R2018, osu! 78), from F's tempo-only runs.
- **Replay:** each fit is replayed from the cached Beat This! arrays with `level_rule: off`
  (before) and with the default (after). The code is a `git archive` of `bffb739`, and nothing
  was tuned after pool A was opened.
- **Category:** the level against the charter's main BPM (within 4 %).
- **Pass:** pooled, the songs broken are no more than the songs fixed, **and** at most 3 songs
  are broken. Fewer than 3 doubled would make the result low-information.

**Result:** all 188 songs have a tempo run and a charter BPM. The script is
`confirm.py items|replay|score`, kept in the session scratchpad; it was dry-run on train first
and reproduced the train table.

| set | n | same | charter double | charter half | other | doubled | fixed | broken |
|---|---|---|---|---|---|---|---|---|
| StepMania | 40 | 38 → 38 | 2 → 2 | 0 → 0 | 0 → 0 | 0 | 0 | 0 |
| BMS (G2R2018) | 70 | 56 → 56 | 10 → 9 | 2 → 3 | 2 → 2 | 2 | 1 | 1 |
| osu!mania 4K | 78 | 58 → 59 | 15 → 14 | 2 → 2 | 3 → 3 | 1 | 1 | 0 |
| **pooled** | 188 | 152 → 153 | 27 → 25 | 4 → 5 | 5 → 5 | 3 | 2 | 1 |

"Same" by the charter's tempo band, before → after:

| set | < 100 | 100–130 | 130–160 | 160–190 | ≥ 190 |
|---|---|---|---|---|---|
| StepMania | – | 11 → 11 of 11 | 13 → 13 of 14 | 13 → 13 of 14 | 1 → 1 of 1 |
| BMS (G2R2018) | 3 → 2 of 4 | 2 → 2 of 2 | 17 → 18 of 19 | 22 → 22 of 25 | 12 → 12 of 20 |
| osu!mania 4K | 1 → 1 of 3 | 9 → 10 of 11 | 14 → 14 of 15 | 27 → 27 of 29 | 7 → 7 of 20 |
| **pooled** | 4 → 3 of 7 | 22 → 23 of 24 | 44 → 45 of 48 | 62 → 62 of 68 | 20 → 20 of 41 |

- **Verdict: PASS.** 2 fixed and 1 broken: broken ≤ fixed, and broken ≤ 3. 3 songs were doubled,
  so the result is not low-information by the rule, but it rests on 3 songs.
- **The broken song** is a BMS chart under 100 BPM, read at the charter's level and doubled. The
  2 fixed are charted at 100–160 BPM.
- **The rule is cautious.** 13 songs are read under 95 BPM: the charters double 10 of them and
  keep 3. The rule doubles 3 of the 13. Nothing else changes: no song above 95 BPM moves.
- **Unchanged:** 17 charter doubles read at 95 BPM or more, and every charter half. These are
  the open questions below.
- **Not gated, reported later** (DECISIONS): the doubled songs' charts, default against
  `level_off`, when F's full pool A runs are cached.

## Cost

- **The rule's own cost:** one extra band-limited flux envelope, computed only when the tracker
  reads under 95 BPM.
  - On user song 1 (160 s of audio, on a machine shared with other tracks), the fit took 8.7–11.4 s
    without the rule and 15.5–16.8 s with it.
  - Above 95 BPM the rule costs nothing.
- **user song 1's tempo stage, Beat This! included:** 25.2 s before and 29.8 s after.
- **Tier A bench wall time:** dominated by the cached separation's recorded time and the
  machine's load (about 16–18). Seconds per audio minute, before (track A, 12be35a) → after:
  tier_a 455 → 504, 808 464 → 410, struct 380 → 436. That is noise in both directions, not a
  measurement of the rule.
- **What is recomputed:** the version bump recomputes every cached tempo stage once (Beat This!
  inference and fit) and every stage after it. The separation is reused.

## What changes in a chart: user song 1

`m2m run user song 1` with `level_off` (75 BPM, before) and with the default (150 BPM, after),
both from the same separation (work dirs under `shared/cache/track_o/`; charts not copied out of
`shared/`).

- **Tempo map:** two anchors either way, beat 0 on the same sample. The end anchor's beat is 200
  before and 400 after, at the same sample, so every measured beat keeps its time. 4/4 at both
  levels.
- **The lattice is unchanged:** the same 3667 events, 2864 of them on the grid, at the same
  samples. Only their beat labels change. Minimal divisors at each map's own level:

  | divisor | 1 | 2 | 3 | 4 | 6 | 8 | 12 | 16 |
  |---|---|---|---|---|---|---|---|---|
  | before (75) | 522 | 424 | 62 | 750 | 92 | 448 | 140 | 426 |
  | after (150) | 946 | 750 | 154 | 448 | 140 | 426 | – | – |

- **The charts equal the old `--double-tempo`:** all 16 charts, note for note, with an identical
  tempo map.
- **Notes per chart,** before → after. Grid positions are in 150-BPM beats for both; "finer" is
  1/8 of a beat or finer, "off-grid" is measured time.

| chart | notes | notes/s | holds | beat / 8th / 16th / triplet / finer / off-grid |
|---|---|---|---|---|
| easy | 287 → 342 | 1.79 → 2.13 | 0 → 104 | 287/0/0/0/0/0 → 239/103/0/0/0/0 |
| normal | 333 → 591 | 2.08 → 3.68 | 0 → 31 | 333/0/0/0/0/0 → 382/209/0/0/0/0 |
| hard | 734 → 893 | 4.57 → 5.57 | 0 → 28 | 480/254/0/0/0/0 → 560/282/51/0/0/0 |
| expert | 823 → 909 | 5.13 → 5.66 | 0 → 28 | 489/279/51/2/2/0 → 559/295/51/2/2/0 |
| drums.easy | 236 → 237 | 1.47 → 1.48 | 0 → 142 | 236/0/0/0/0/0 → 144/93/0/0/0/0 |
| drums.normal | 353 → 494 | 2.20 → 3.08 | 0 → 160 | 353/0/0/0/0/0 → 306/188/0/0/0/0 |
| drums.hard | 590 → 588 | 3.68 → 3.66 | 0 → 178 | 362/228/0/0/0/0 → 362/222/4/0/0/0 |
| drums.expert | 690 → 688 | 4.30 → 4.29 | 0 → 178 | 365/279/43/1/2/0 → 365/279/41/1/2/0 |
| bass.easy | 57 → 63 | 0.36 → 0.39 | 0 → 38 | 57/0/0/0/0/0 → 53/10/0/0/0/0 |
| bass.normal | 102 → 107 | 0.64 → 0.67 | 0 → 71 | 102/0/0/0/0/0 → 91/16/0/0/0/0 |
| bass.hard | 162 → 160 | 1.01 → 1.00 | 0 → 133 | 122/40/0/0/0/0 → 123/37/0/0/0/0 |
| bass.expert | 229 → 230 | 1.43 → 1.43 | 1 → 187 | 132/92/0/0/3/2 → 132/93/0/0/3/2 |
| vocals.easy | 132 → 133 | 0.82 → 0.83 | 0 → 0 | 75/0/0/0/0/57 → 61/10/0/0/0/62 |
| vocals.normal | 159 → 233 | 0.99 → 1.45 | 0 → 0 | 88/0/0/0/0/71 → 90/37/0/0/0/106 |
| vocals.hard | 241 → 330 | 1.50 → 2.06 | 0 → 6 | 88/39/0/10/0/104 → 90/39/42/26/0/133 |
| vocals.expert | 559 → 558 | 3.48 → 3.48 | 0 → 6 | 90/39/42/60/102/226 → 90/39/42/59/103/225 |

- **What moves:**
  - easy, normal and drums.normal gain notes: at 150, a tier's density targets fill 8th notes,
    which at 75 were 16ths.
  - Holds appear (1 → 1290 over the 16 charts), because the selector's `hold_min_beats` is
    counted in beats (1.5 in easy and normal, 1 in hard and expert). At 150, a hold needs half
    the time it did at 75.
  - hard, expert, and the parts' hard and expert tiers barely change in count.

## Contract

- No diff to `spec/` or `bench/BENCHMARK.md`.
- `bench/result.schema.json` lists no track O, so the benches are filed as track P, with
  variants `O.default+a*`. No schema change is proposed.

## Open questions

1. **Solo voice (no drums).** The hat test reads sibilance as hats. The rule doubles 16 of 40
   a cappella `vocal_construct` items: 2 broken, none fixed, and 3 downbeat phases lost. A song
   always reaches the tempo stage as a mix, so this does not touch the human's use. Two cures,
   neither tried:
   - measure the hi-hat band on the drum stem (the separation runs before the tempo stage in
     the default);
   - require the quarter-beats to beat the 1/8-beat midpoints, i.e. periodic hats rather than
     noise.
   Either needs the whole replay again, and the confirmatory rule fixed again.
2. **Charter doubles read at 95 BPM or more** (7 Tier H train songs, 17 in pool A). The charters'
   convention and Tier B's truth conflict there, so nothing is changed.
3. **Charter halves:** 6 Tier H train songs, and 19 Tier B items (6 of them rock). The rule never
   halves.
