# Track V, sub-task "detect": vocal note onsets on the separated vocal stem

Status: **in progress** (2026-12-10). Branch `track-v-detect`. Kept current while the work runs.
Numbers marked *dev harness* come from `scripts/track_v/detect/devrun.py`. It scores every
Basic Pitch vocal note as one expert chart, with no selector and no calibration. All other
numbers come from split_bench result files, named beside them.

## 1. Summary so far

- **New events backends.** All are `split_only`, run on the vocal stem only, and leave every
  other instrument's events alone.

  | key | approach (brief) | a note is | its time is |
  |---|---|---|---|
  | `vocal_bp_periodic` | 3, refiner | a Basic Pitch note | the rise of the stem's **periodic power at the note's own period** through −13 dB of its peak, from a quiet point; legato: the pitch-transition midpoint |
  | `vocal_voicing` | 1, detector | a voiced run, or a sustained pitch change inside one, of the stem's own periodicity track (no transcription model) | as `vocal_bp_periodic` for runs; the transition midpoint for pitch changes |
  | `vocal_bp_vop` | 2, from the speech literature | a Basic Pitch note | the vowel onset point evidence of Prasanna et al. (2009): steepest rise of LP-residual and spectral-peak energy |

- **Dev harness, RWC-P** (30 songs, separated stems, tight truth). `vocal_bp_periodic`
  against Basic Pitch's own times:

  | | F1t 5 / 10 / 20 / 50 ms | p95t | p50t |
  |---|---|---|---|
  | `vocal_bp_periodic` | 0.160 / 0.299 / 0.403 / 0.432 | 21.7 ms | 5.3 ms |
  | Basic Pitch's own times | 0.086 / 0.161 / 0.272 / 0.387 | 32.6 ms | 9.6 ms |

  Parameters were chosen on 15 songs (the dev half) and hold on the other 15 (held out).
- **Calibration on vocal_proxy** (`vox` cases): +20.7 ms, **unstable** (spread 4.9 ms).
  - This is a definition mismatch, not the detector's error on real voices.
  - vocal_proxy 0.1.0's truth is the first sample of a 25 to 80 ms ramp from silence
    (amplitude ∝ t^1.5).
  - The chart's landmark (the lead's decision, section 2) is a relative level on the vowel's
    voiced power.
  - The final calibration is on the truth sub-agent's calibration singers.

## 2. The onset definition used here

The lead's decision (2026-12-10), made exact by the truth sub-agent's labeller
(`src/m2m/vocal_ref.py`, 0.2.0). A sung note's chart time (`vowel_onset`) is a relative-level
criterion on the vowel's voiced power:
- the signal goes through a causal 2nd-order Butterworth high-pass at 60 Hz, then a causal
  2nd-order Butterworth band-pass on 400–3000 Hz (the vowel band);
- its power, as a centred mean over one local period, minus the noise floor's, from the centre
  of the first glottal cycle after a break in the voice;
- the onset is where that power first reaches 10 dB below the attack peak (the first point
  within 6 dB of the window's maximum not exceeded in the next 25 ms);
- a legato note (no break in the voice) is at the midpoint of its pitch move.

Side landmarks are `voicing_start` (the first glottal cycle), `steepest` (the steepest rise of
the same curve), the onset at 6 and 15 dB, and `sound_start` (the first sound of the
syllable).

- `vocal_bp_periodic` 0.3.0 measures this quantity: periodic power at the note's period, in the
  same band through the same causal filters, onset at −10 dB of the peak (section 3.1). 0.2.0's
  timing (broadband, −13 dB) is kept as `vocal_bp_periodic_broad`.
- `vocal_bp_vop` marks the steepest rise of other evidence (section 3.3).
- **Two truths, two landmarks.** RWC-P's F0 onsets are AIST's first voiced 10 ms frame after at
  least 30 ms of silence: nearer `voicing_start`, so a nasal or voiced consonant before the
  vowel counts. The constructed set's chart time is the vowel's. A detector built for one is
  biased, note by note, on the other (section 4.3).

## 3. Approaches, and why

### 3.1 `vocal_bp_periodic`: periodic power at the note's own period (the refiner)

**Why.** The existing vocal timings fire on the wrong thing for a vowel onset:
- SuperFlux (`bp_fluxpair`, shipped) fires on the consonant, the burst or the frication, so
  it is early (B: −8.4 ms on RWC-P);
- a broadband flux or power envelope (`bp_noteband`, `bp_attack`) is pulled by drum bleed in
  the separated stem;
- Basic Pitch's own frame is 11.6 ms coarse and late (+11.8 ms median against RWC-P's F0
  onsets).

What marks the vowel, and nothing else, is **periodicity at the note's own period**. Basic
Pitch knows the note's pitch, so the period is known.

**How** (`src/m2m/backends/events_vocal_lib.py`).
- For a lag L, one period, the product x[n]·x[n−L] averaged over one period is the
  autocorrelation at L:
  - for a periodic signal it equals the harmonics' power;
  - for noise (unvoiced consonants, hi-hats, breath) it averages to about zero.
- `periodic_power` evaluates it every 0.25 ms on a pair of one-period windows, at the best
  integer lag within ±1.5 semitones of the note's pitch (scoops, drift, vibrato). It also
  returns the normalised correlation r of the two periods.
- The power is weighted by clip((r − 0.7)/0.3, 0, 1). Noise has some lagged power at the
  best of ~20 lags but a low r. Without this weight, 5 % of RWC-P's notes were timed 25 to
  45 ms early, on "s"/"ch" frication (plot in section 6).
- The weight uses the **forward** pair: the period starting at t against the next one. After
  a loud consonant, the centred pair still holds noise for one period after the vowel
  starts, which delays the onset by up to one period (4.3 ms at 220 Hz in
  `test_periodic_rise_times_the_vowel_not_an_unvoiced_consonant`). The forward pair is
  periodic from the first cycle on.
- Onset: the attack-start rule of `events_split_notes.attack_starts`, on this weighted
  periodic power instead of plain power:
  - the note's peak is the maximum within −25/+60 ms of Basic Pitch's (sub-frame) time;
  - its quiet point is the quietest 10 ms in the 100 ms before;
  - the onset is the first crossing of max(`fraction` × the peak, quiet + 10 dB),
    interpolated.
- **The vowel band (0.3.0).** The stem goes first through the truth labeller's filters (a
  causal 2nd-order high-pass at 60 Hz, a causal 2nd-order band-pass on 400–3000 Hz) and
  `fraction` is 0.1 (−10 dB): the chart landmark's band, filters and level. A nasal's voiced
  power lies mostly below 400 Hz, so broadband periodic power (0.2.0, `fraction` 0.05)
  rises at the nasal, before the vowel. The choice was made on
  tier_b_vocal_construct@0.2.0's calibration group alone (section 4.3).
- Legato: a note with no quiet point whose previous note ends within 30 ms, with a pitch 1
  to 7 semitones away. Its time is where the pitch track crosses halfway between the two
  pitches (the definition's legato rule). RWC-P's tight truth holds no legato notes, so this
  shows only on vocal_proxy.
- Otherwise the note is an **orphan**: the stem shows no onset for it, neither a rise from a
  quiet point nor a pitch transition.
  - It is mostly Basic Pitch re-articulating a held note (vibrato, a swell).
  - 0.2.0 drops orphans (`orphans: drop`). On RWC-P's dev half, 8 of 517 orphans matched a
    tight onset and 114 any truth note within 50 ms.
  - Dropping them raised the held-out half's F1t at 10 ms from 0.367 to 0.428 and at 50 ms from
    0.491 to 0.571, with the same p95 (23.1 ms). On vocal_proxy's vox cases F1 at 50 ms rose
    from 0.779 to 0.913.
  - 0.1.0 (`orphans: shift`) kept an orphan at Basic Pitch's time plus the stem's median shift.

### 3.2 `vocal_voicing`: notes from the stem's own voicing (the detector)

**Why.** On RWC-P the tight F1 of every Basic Pitch variant is capped by precision, not timing:
`vocal_bp_periodic`'s tight recall at 50 ms is 0.95 and its tight precision 0.28 (dev harness).
Basic Pitch charts about 1.5 notes per truth note: backing vocals, re-onsets inside sustained
or vibrato notes, octave doubles. A monophonic voicing detector (pYIN-like: Mauch and Dixon
2014; note tracking as in Tony, Mauch et al. 2015) gives fewer, cleaner notes, and its onsets
are measured times of the stem by construction.

**How.**
- A normalised-autocorrelation periodicity track at 22.05 kHz, every 1 ms, with a 25 ms
  window and f0 from 70 to 1100 Hz:
  - the shortest lag within 0.05 of the best r, refined by a parabola;
  - voiced where r ≥ 0.75 and the power is within 40 dB of the stem's loud frames.
- Notes:
  - voiced runs after at least 20 ms unvoiced start notes; shorter gaps join a run of the
    same pitch;
  - a median-smoothed pitch that leaves the note's median by more than 0.8 semitone for at
    least 60 ms starts a note at the transition midpoint.
- Run onsets are refined by the same periodic rise; a run whose rise is not found within
  30 ms is dropped (`unrefined: drop`).
- **Defaults chosen on the dev half, checked on the held-out half** (dev harness, F1t 5 / 10 /
  20 / 50 ms, p95t):

  | `vocal_voicing` | dev (15 songs) | held out (15 songs) |
  |---|---|---|
  | first try: splits at 0.8 st / 60 ms, unrefined runs kept | 0.199 / 0.327 / 0.427 / 0.483, 30.4 ms | 0.249 / 0.420 / 0.506 / 0.579, 35.8 ms |
  | unrefined runs dropped | 0.227 / 0.378 / 0.491 / 0.539, 27.5 ms | |
  | splits at 1.5 st / 100 ms | 0.235 / 0.377 / 0.493 / 0.548, 31.1 ms | |
  | **both (the defaults)** | 0.275 / 0.443 / 0.580 / 0.621, 21.3 ms | **0.315 / 0.521 / 0.637 / 0.677, 20.3 ms** |
  | both, no pitch splits | | 0.283 / 0.477 / 0.589 / 0.628, 19.1 ms |

  - On the first try, the dev half's refined runs had a median error of +4.3 ms and an IQR of
    −0.1 to 8.9 ms (341 matched).
  - The p95 came from 437 pitch splits (32 matched a tight onset) and 320 unrefined runs (21
    matched, spread −40 to +46 ms).
  - The splits stay at 1.5 st: without them vocal_proxy's legato notes go (recall at 50 ms 0.7
    → 0.5) and the chart loses the melody's pitch changes.

### 3.3 `vocal_bp_vop`: vowel onset point evidence (from the speech literature)

**Why.** Vowel onset point (VOP) detection is the speech literature's name for this landmark.
Prasanna, Reddy and Krishnamoorthy (2009) combine:
- excitation evidence: the Hilbert envelope of the LP residual;
- vocal-tract evidence: the energy of the 10 largest spectral peaks;
- modulation-spectrum evidence (left out here).

Each evidence goes through a first-order Gaussian differentiator, whose peaks are the points
of steepest rise. It is a ready-made, documented detector of the "steepest rise" side landmark.

**How.** 16 kHz; LP order 18 on 20 ms frames every 10 ms; spectra every 1 ms; FOGD of 100 ms
(σ 12.5 ms, this module's choice); each evidence normalised by its 99th percentile and summed.
A Basic Pitch note's time is the highest peak within ±40 ms.

## 4. Results

### 4.1 Interim: RWC-P at 8f2d2c7 (`vocal_bp_periodic` 0.1.0 against `split`; superseded by 4.4)

30 songs, separated stems (BS-RoFormer, reused), tempo detected, vocals, expert tier, tight
truth. Brackets are 95 % percentile intervals over 1000 bootstrap draws of songs
(`split_bench.py ci`).
- Baseline: `shared/results/SPLIT/vocal_split+rwcp+sep/20261210T194612Z_8f2d2c7.split.json`.
- Variant:
  `shared/results/SPLIT/vocal_periodic+rwcp+sep/20261210T200240Z_8f2d2c7.split.json`.
- Bias removed: the `.debiased.split.json` files beside them.

| variant | F1t 5 ms | F1t 10 ms | F1t 20 ms | F1t 50 ms | p95 tight | bias tight |
|---|---|---|---|---|---|---|
| `split` (shipped: `bp_attack` on vocals) | 0.110 [0.090, 0.130] | 0.195 [0.163, 0.227] | 0.318 [0.270, 0.365] | 0.435 [0.377, 0.485] | 34.2 [32.3, 36.3] | +7.9 [6.2, 9.6] |
| `vocal_bp_periodic` 0.1.0, calibrated on vocal_proxy | 0.033 [0.022, 0.047] | 0.090 [0.066, 0.118] | 0.319 [0.272, 0.361] | 0.477 [0.417, 0.530] | 23.9 [20.2, 27.6] | −15.6 [−17.0, −14.0] |
| `split`, bias removed (−7.88 ms) | 0.103 [0.083, 0.121] | 0.204 [0.171, 0.237] | 0.335 [0.286, 0.383] | 0.448 [0.391, 0.498] | 36.7 [34.5, 38.7] | +1.4 [−0.2, 3.2] |
| `vocal_bp_periodic` 0.1.0, bias removed (+15.58 ms) | 0.225 [0.186, 0.260] | 0.357 [0.304, 0.406] | 0.450 [0.393, 0.502] | 0.485 [0.422, 0.538] | 24.0 [19.5, 28.1] | −1.0 [−2.7, 0.8] |

- **Rule 2** (`split_bench.py rank`, keys `timing_p95_ms_tight`, `f1_tight_10ms`):
  `vocal_bp_periodic` wins on the first key.
  - Calibrated: −10.3 ms [−14.2, −6.6].
  - Bias removed: −12.6 ms [−16.7, −8.6].
- **The proxy calibration costs the low tolerances.** It sets the charts 15.6 ms early on
  RWC-P (section 5), so the calibrated F1 at 5 and 10 ms falls below the baseline's.
- **0.2.0** drops orphan notes (section 3.1). It supersedes this row; section 4.2 has the full
  set at the next commit.

### 4.2 The other instruments: not byte for byte, through two couplings in SPLIT's design

`vocal_bench.py same` compares every non-vocal chart of the two 8f2d2c7 runs: 47 of 532 differ
(31 guitar, 14 piano, 1 bass, 1 drums); the whole-song charts are identical. The non-vocal
**events** keep every sample, length, pitch, strength, confidence and source: 584 of 46,719
differ only in lattice labels (`snap_divisor`, `beat`, `residual_samples`, `end_beat`). Two
places in shared code let the vocal events reach the other parts:

1. **Bar feel.** `src/m2m/lattice.py:535`:
   `snapper.snap_all(s_split, voters=s_primary + s_split)`.
   - Every split-only event votes on each bar's binary or triplet feel, vocals included. This
     is lattice step 4 as documented: "all the evidence, as when one layer held them all".
   - Retimed vocal notes flip some bars' feel, and a guitar note in such a bar takes a
     triplet label instead of a binary one at the same sample. Example: RWC_P098 `e00706`,
     `[16, 1, 4]` divisor 8 becomes `[16, 1, 3]` divisor 12.
   - The lanes and tier choices built on those labels then change.
2. **Song span.** `src/m2m/backends/select_split.py:229`.
   - `span` runs from the first to the last eligible event of every part, vocals included.
   - Each part's density target is its positions per second over that span.
   - A vocal note that now opens or closes the song, or stops being eligible, moves every
     part's targets. This is how the drums chart of RWC_P049 gains two hi-hats from
     identical drum events.

Effect on scores: none at three decimals except piano F1@50 (0.767 → 0.766). Any vocal timing
other than `bp_attack`'s couples the same way, so no `split_vocal_*` profile can meet "byte for
byte" under the current lattice and selector.

The same on the constructed set (true stems, tempo detected, bff2a1f):
- `vocal_bench.py same` on `split` against `vocal_periodic`: 13 of 396 non-vocal charts
  differ, by 2 to 7 notes each (guitar mostly, one piano chart).
- Scores over the 20 songs are unchanged at three decimals except guitar F1t@10 (0.636 →
  0.635, one note).

This is shared code; I have not changed it. Proposal for the lead, as exact changes:
- `lattice.py`: vote each split-only event's bar feel with the primary events plus the
  split-only events of its own instrument, `voters=s_primary + [its instrument's s_split]`.
- `select_split.py`: take `span` over `inp.events` (the primary layer) only.

Both change the shipped split charts slightly, by the size measured above, so they are the
lead's or SPLIT's call.

### 4.3 Choosing the timing on the constructed set's calibration group (vocal_ref 0.2.0)

- **Data.** `scripts/track_v/detect/landmarks.py --score-group calibration`, on my build of
  `tier_b_vocal_construct@0.2.0` (labeller 0.2.0, the truth before 0.2.1's polarity rule):
  the 10 calibration songs' true vocal stems, dev harness (every note of the detector, no
  pipeline). Outputs: `/tmp/claude-1000/s/812705251492/scratchpad/lm020_cal_{a,b,d,e,g}.txt`
  (scratch, not kept).
- **Scoring.** Each detector's notes are matched one to one to the tight notes (755) within
  50 ms. The shift is the median error; columns are |error − shift| on the same group, in ms,
  and the share of notes within 1, 3 and 5 ms.
- **The choices below were made on 0.2.0's calibration group.** No evaluation-group number
  under 0.2.0 or later, and no separated run, was looked at for them.
  - One exception came earlier, on vocal_ref 0.1.0 (since withdrawn by the lead): I checked the
    band (400–3000 Hz, zero-phase, −10 dB) on that version's evaluation group, where it took
    `vocal_bp_periodic`'s p95 from 12.4 to 7.4 ms.
  - The groups' songs are the same in every version, so that one look counts against the
    evaluation group's independence for the band itself. It does not count for the filters,
    which were chosen afterwards.

`vocal_bp_periodic`, against the chart time:

| variant | matched | shift | n | p50 | p95 | ≤ 1 | ≤ 3 | ≤ 5 |
|---|---|---|---|---|---|---|---|---|
| 0.2.0: broadband, −13 dB (now `vocal_bp_periodic_broad`) | 692 | −2.7 | 375 | 2.2 | 17.3 | 0.30 | 0.59 | 0.75 |
| band 400–3000 Hz, zero-phase filter, −13 dB | 714 | +0.3 | 394 | 2.0 | 10.7 | 0.26 | 0.69 | 0.86 |
| band, zero-phase, −10 dB | 716 | +2.0 | 396 | 2.0 | 9.1 | 0.26 | 0.67 | 0.86 |
| the same, the truth's peak rule (`first_max`) | 716 | +2.0 | 396 | 2.0 | 9.2 | 0.26 | 0.66 | 0.85 |
| **band, the truth's causal filters, −10 dB (0.3.0)** | 716 | +1.6 | 394 | **1.7** | **6.2** | 0.30 | **0.78** | **0.93** |
| the same, centred periodicity gate | 715 | +2.4 | 394 | 2.1 | 8.6 | 0.29 | 0.72 | 0.90 |
| the same, `r_floor` 0.5 | 717 | +1.3 | 396 | 1.7 | 6.0 | 0.32 | 0.79 | 0.93 |
| the same, `r_floor` 0.85 | 714 | +2.3 | 394 | 1.9 | 9.8 | 0.28 | 0.73 | 0.87 |
| the same, no onset before half a period after the rise starts | 716 | +1.9 | 394 | 1.7 | 7.3 | 0.30 | 0.73 | 0.90 |

- **The band** moves the onset from the nasal or voiced consonant to the vowel. Voiced
  consonants: p95 22.8 → 11.6 ms, 0.54 → 0.75 within 3 ms (zero-phase, −10 dB).
- **The truth's causal filters** were the largest single step: p95 9.1 → 6.2 ms. The causal
  band-pass delays the band envelope by a group delay that depends on the vowel's spectrum.
  Measuring through the same filters removes that note-to-note difference instead of leaving
  it to the calibration's one constant.
- **Kept as they were:**
  - the window's maximum as the peak (the truth's `first_max` rule changes nothing);
  - the forward gate;
  - `r_floor` 0.7: 0.5 is within noise overall and worse on legato notes (p95 16.7 ms).
- **Rejected: a half-period floor.**
  - The idea: the truth's curve starts at the first cycle's centre after a break, while my
    lagged power ramps from the first cycle, so after a break mine could be up to 0.4 periods
    early.
  - The signed medians agreed: after silence −0.8 ms, after unvoiced consonants −1.1 ms,
    voiced consonants +0.6 ms, against the shift.
  - Clamping the onset to half a period after the rise's start made it worse, so the
    mechanism is wrong: these vowel starts are ramps, not steps.
- **Remaining context offset** (0.3.0, signed median against the shift): silence −0.8,
  unvoiced −1.1, voiced consonant +0.6, legato +1.3 ms. Its source is still open.
- **On RWC-P (dev harness, 30 songs), the band is worse**, as expected from a different
  landmark (section 2):

  | `vocal_bp_periodic` | F1t 5 / 10 / 20 / 50 ms | p95t | bias |
  |---|---|---|---|
  | broadband, −13 dB (0.2.0) | 0.206 / 0.359 / 0.469 / 0.502 | 21.9 ms | +3.7 ms |
  | band, zero-phase, −10 dB | 0.099 / 0.239 / 0.412 / 0.497 | 27.0 ms | +9.7 ms |
  | band, zero-phase, −13 dB | 0.128 / 0.278 / 0.427 / 0.497 | 30.7 ms | +7.1 ms |

  Hence both are kept, as two backends: `vocal_bp_periodic` 0.3.0 for the chart landmark and
  `vocal_bp_periodic_broad` for the voicing start.

`vocal_voicing` (same scoring): 0.1.0 (broadband) has the lowest p95, so it stays 0.1.0.

| variant | matched | shift | n | p50 | p95 | ≤ 1 | ≤ 3 | ≤ 5 |
|---|---|---|---|---|---|---|---|---|
| **0.1.0: broadband, −13 dB, refine within 30 ms** | 522 | −3.4 | 277 | 1.9 | **10.7** | 0.26 | 0.64 | 0.78 |
| band, zero-phase, −10 dB | 515 | +1.4 | 281 | 2.1 | 14.7 | 0.26 | 0.61 | 0.80 |
| band, causal, −10 dB | 527 | +1.1 | 286 | 1.7 | 12.8 | 0.31 | 0.71 | 0.87 |
| band, causal, −10 dB, refine within 60 ms | 544 | +1.2 | 296 | 1.8 | 16.4 | 0.30 | 0.68 | 0.85 |

Its notes start at the broadband voicing track's first voiced frame, and a refined onset must
lie within the refine window of it. After a long nasal the vowel can lie beyond that window, so
the band gains less here than in `vocal_bp_periodic`.

### 4.4 RWC-P at bff2a1f (the realism check)

- **Set.** 30 songs, separated stems (BS-RoFormer, reused from SPLIT's work dir), tempo
  detected, vocals, expert tier, tight truth (AIST F0 onsets).
- **Profiles.** All at bff2a1f, from a detached checkout: `split`, `split_vocal_periodic`
  (0.3.0), `split_vocal_periodic_broad`, `split_vocal_voicing`, `split_vocal_vop`. Each
  carries the constructed-set calibration (section 5.1).
- **Files.** Listed in `shared/cache/track_v/detect/rwc_bff2a1f/files.txt`. Tables and ranks
  are in the same directory: `all.*`, and `all_debiased.*` with each variant's median signed
  error removed.
- **Intervals.** 95 % percentile intervals over 1000 bootstrap draws of songs; rule 2 compares
  paired draws.

| profile | F1t 5 / 10 / 20 / 50 ms | p95t | bias t |
|---|---|---|---|
| `split` | 0.110 / 0.195 / 0.318 / 0.435 | 34.2 [32.3, 36.3] ms | +7.9 ms |
| `vocal_periodic` | 0.173 / 0.346 / 0.493 / 0.552 | 24.7 [21.7, 27.9] ms | +7.2 ms |
| `vocal_periodic_broad` | 0.166 / 0.346 / 0.497 / 0.552 | 23.2 [19.1, 28.1] ms | +6.5 ms |
| `vocal_voicing` | **0.204 / 0.404 / 0.587 / 0.640** | **20.9 [17.5, 25.6] ms** | +6.6 ms |
| `vocal_vop` | 0.115 / 0.224 / 0.351 / 0.446 | 36.1 [33.7, 38.5] ms | +6.6 ms |

With each variant's median bias removed:

| profile | F1t 5 / 10 / 20 / 50 ms | p95t |
|---|---|---|
| `split` | 0.103 / 0.204 / 0.335 / 0.448 | 36.7 ms |
| `vocal_periodic` | 0.268 / 0.415 / 0.515 / 0.559 | 26.4 ms |
| `vocal_periodic_broad` | 0.256 / 0.413 / 0.515 / 0.554 | 24.0 ms |
| `vocal_voicing` | 0.312 / 0.509 / 0.608 / 0.643 | 20.8 ms |
| `vocal_vop` | 0.160 / 0.264 / 0.366 / 0.457 | 37.9 ms |

- **Rule 2** (`all.rank.txt`): **`vocal_voicing` wins.**
  - p95t: −13.3 ms against `split` [−17.4, −7.7], −3.8 against `vocal_periodic` [−6.7, −0.8],
    −15.2 against `vocal_vop` [−18.8, −10.3]; tied with `vocal_periodic_broad` (−2.3
    [−6.8, +1.9]).
  - Then F1t at 10 ms: +0.057 over `vocal_periodic_broad` [+0.018, +0.094].
  - With biases removed, the same order and the same decision.
- **Every profile is 6.5 to 7.9 ms late** against RWC-P's F0 onsets. Their calibration is the
  vowel landmark; RWC-P marks the first voiced 10 ms frame, nearer the voicing start.
  `vocal_periodic`, built for the vowel, loses to the broadband profiles here, as the dev
  harness predicted (section 4.3).
- **Why `vocal_voicing` leads on F1.** It charts far fewer notes than Basic Pitch: one per
  voiced run or sustained pitch change, so fewer re-onsets and backing-vocal notes (section
  3.2). Expert vocal notes over the 30 songs: `vocal_voicing` 1607, `vocal_periodic` 3827,
  `split` 4688, against 3141 truth onsets (tight and loose). RWC-P's tight F1 is capped by
  precision.

## 5. Calibration and licences

### 5.1 The committed calibration: tier_b_vocal_construct's calibration singers

- **Truth.** The truth sub-agent's build `shared/cache/track_v/truth/build_0.2.1` (the lead's
  "0.2.1"; its index says `tier_b_vocal_construct@0.3.0`, builder 0.3.0, labeller 0.2.0;
  track-v-truth 5c2327c).
  - The 10 songs of its calibration group, whose singers are kept apart from the evaluation
    group's, on the true vocal stem.
  - Landmark: the tight chart time (`truth.vocal_ref`): `vowel_onset` (section 2), or
    `pitch_mid` for legato notes. A tight note must also keep its chart time within 1 ms when
    the stem is labelled at inverted polarity. 407 tight notes.
- **How.** `m2m calibrate` reads `<case>/mix.flac` and every truth event, so
  `scripts/track_v/detect/calib_view.py` writes a view under
  `shared/cache/track_v/detect/calib_construct_030/`:
  - per case, `mix.flac` is a hard link to `stems/vocals.flac`;
  - the truth holds only the `truth.vocal_ref` vocal events.
- **Command:** `DATA=shared/cache/track_v/truth/build_0.2.1 scripts/track_v/detect/construct.sh
  5c2327c build calibrate commit`, which runs `m2m calibrate events.<key> --dataset
  <view> --cases <the 10 cases>` per key (commit 3c94b00).

| backend | bias | n | MAD | spread between songs | stable (≤ 1 ms) | per-song medians |
|---|---|---|---|---|---|---|
| `vocal_bp_periodic` 0.3.0 | +1.59 ms | 387 | 1.68 ms | 2.70 ms | no | +0.6 to +3.3 ms |
| `vocal_bp_periodic_broad` 0.1.0 | −2.73 ms | 368 | 2.24 ms | 6.18 ms | no | −1.7 to −4.8 ms; Track01995 −7.9 ms |
| `vocal_voicing` 0.1.0 | −3.40 ms | 274 | 1.81 ms | 5.59 ms | no | −2.3 to −4.6 ms; Track01995 −7.9 ms |
| `vocal_bp_vop` 0.1.0 | +1.75 ms | 373 | 3.24 ms | 3.68 ms | no | +0.5 to +4.2 ms |

- **What the biases mean.** The broadband detectors are about 3 ms early against the chart
  landmark: they mark the voicing start (a nasal, a voiced consonant), and their −13 dB level
  lies below the landmark's −10 dB. `vocal_bp_periodic` 0.3.0 measures the landmark's own
  quantity and sits 1.6 ms late.
- **Why the spread fails the rule.**
  - For the broadband pair it comes mostly from Track01995 (singer S1). That song's share of
    voiced-consonant notes is not unusual (43 %; the other calibration songs 28 to 46 %, in
    the build's index), so why its broadband onsets are earlier is open.
  - 0.3.0, in the vowel band, puts that song at +0.6 ms. Its own spread, 2.7 ms (song
    medians +0.6 to +3.3 ms), is still over the 1 ms rule; what sets it is not measured.
  - Reported, not tuned away.
- **Stability across singers: batch 2** (the lead's plan, 2026-12-11).
  - The committed calibration is kept.
  - Batch 2 of the shared `tier_b_vocal_construct@0.3.0` (track-v-truth d66f696; VocalSet
    singers, cases `*_vs`) has its own 10 calibration songs.
  - On their true vocal stems, `m2m calibrate ... --dry-run` (no file written; output in
    `shared/cache/track_v/detect/calib_batch2_dryrun.txt`) gives:

  | backend | committed (batch 1, vocadito singers) | batch 2 (VocalSet singers) | difference | batch 2 spread |
  |---|---|---|---|---|
  | `vocal_bp_periodic` | +1.59 ms | +0.99 ms (n 254, MAD 1.10 ms) | −0.60 ms | 1.88 ms |
  | `vocal_bp_periodic_broad` | −2.73 ms | −2.52 ms (n 251, MAD 1.63 ms) | +0.21 ms | 3.52 ms |
  | `vocal_voicing` | −3.40 ms | −3.15 ms (n 172, MAD 1.46 ms) | +0.25 ms | 2.18 ms |
  | `vocal_bp_vop` | +1.75 ms | +2.68 ms (n 239, MAD 2.43 ms) | +0.93 ms | 3.13 ms |

  Every bias moves by less than 1 ms between the two singer populations. The spread between
  songs, within each batch, stays over 1 ms: the per-song variation is larger than the
  difference between populations.
- **Earlier calibrations, for the record.**
  - On tier_b_vocal_construct@0.1.0 (labeller 0.1.0; withdrawn):
    - `vocal_bp_periodic` 0.2.0: −2.38 ms, spread 7.31 ms;
    - `vocal_voicing`: −3.08 ms, spread 6.12 ms;
    - `vocal_bp_vop`: +1.95 ms, spread 2.38 ms.
  - On vocal_proxy: section 5.2.
- **Results at 407b487 and before** carry the vocal_proxy calibration, those between 00d23bc
  and 47d6029 the 0.1.0 one; from 3c94b00 on, this one.

### 5.2 First calibration: vocal_proxy (superseded)

All three backends were calibrated (`vocal_bp_periodic` 0.1.0 too: +20.69 ms, n 166, the same
bias) with `m2m calibrate events.<key> --dataset
shared/datasets/vocal_proxy --cases <the six vox cases>`, the vocal stem's true audio. Files: `src/m2m/calibration/events.<key>.json`.

| backend | bias | n | MAD | spread between cases | stable (≤ 1 ms) | per case: detached 84 / 120 / 150, legato 96 / 120 / 132 |
|---|---|---|---|---|---|---|
| `vocal_bp_periodic` 0.2.0 | +20.69 ms | 162 | 4.30 ms | 4.85 ms | no | 21.0 / 23.7 / 21.4, 18.8 / 20.2 / 19.4 |
| `vocal_voicing` 0.1.0 | +22.29 ms | 125 | 2.99 ms | 1.87 ms | no | 21.9 / 23.3 / 21.4, 21.8 / 22.5 / 22.4 |
| `vocal_bp_vop` 0.1.0 | +24.99 ms | 149 | 13.11 ms | 16.07 ms | no | 16.3 / 17.0 / 18.0, 31.7 / 31.4 / 32.3 |

**What this bias measures.** These biases measure a definition mismatch, not the detectors'
error on real voices.
- vocal_proxy 0.1.0's truth for a note is the first sample of its attack: a 25 to 80 ms ramp
  from silence, or the start of a glide.
- The chart landmark (section 2) is a level 6 to 15 dB under the attack peak. A
  detector of that landmark is late on this truth by however long the ramp takes to get
  there: about 20 ms here.
- On RWC-P, whose truth is the first voiced F0 frame, the same detectors are only +4 to +7 ms
  late (section 4).
- Subtracting the proxy's bias therefore sets every chart about 15 ms early on RWC-P. Section
  4 reports both the calibrated charts and charts shifted by their own pooled tight bias
  ("bias removed", `vocal_bench.py debias`), as the lead asked.

`vocal_bp_vop`'s spread is a real weakness, not only the definition mismatch. On a glide the
steepest rise of vowel energy comes about 30 ms after the glide's start, but on a detached
note about 17 ms after it, so one constant cannot serve both.

The final calibration is on the truth sub-agent's calibration singers (`vocal_syllables`, when
the lead merges it), at the chart landmark. The proxy numbers stay in the report beside it.

**Licences.**

| backend | code | model | licence |
|---|---|---|---|
| `vocal_bp_periodic` | own (`events_vocal_lib.py`, `events_vocal_bp.py`) | Basic Pitch (Spotify), `shared/envs/basic_pitch` | Apache-2.0 (Basic Pitch's repository, LICENSE); own code MIT as the project |
| `vocal_bp_vop` | own (`events_vocal_vop.py`), method after Prasanna et al. (2009) | Basic Pitch | Apache-2.0 |
| `vocal_voicing` | own (`events_vocal_voicing.py`), no model | none | MIT as the project |

No generative model, separator or audio LLM is used anywhere near timing. The only learned
model is Basic Pitch, a discriminative transcription model that proposes notes. Every time
comes from DSP on the stem.

## 6. Robustness: drum bleed in the separated vocal stem

`scripts/track_v/detect/robust.py METHOD ... --data rwc` uses all 30 RWC-P songs, each Basic
Pitch vocal note as a chart onset, and as drum times the work directory's own `adtof_mix`
hits. 13.2 % of the audio lies within ±15 ms of a drum hit.

| method | false onsets | share near a drum hit | tight onsets near a hit: n, hit at 10 ms, p95 | without: n, hit at 10 ms, p95 |
|---|---|---|---|---|
| Basic Pitch frame | 3580 | 0.126 | 505, 0.374, 31.4 ms | 645, 0.371, 32.9 ms |
| `bp_fluxpair` (shipped) | 3589 | 0.113 | 505, 0.372, 32.3 ms | 645, 0.366, 34.8 ms |
| `bp_noteband` | 3575 | 0.123 | 505, 0.420, 34.2 ms | 645, 0.447, 34.8 ms |
| `vocal_bp_periodic` 0.1.0 | 3469 | 0.139 | 505, 0.729, 19.7 ms | 645, 0.674, 22.2 ms |
| `vocal_bp_periodic` 0.2.0 (orphans dropped) | 2679 | 0.149 | 505, 0.727, 19.7 ms | 645, 0.670, 23.0 ms |
| `vocal_voicing` | 486 | 0.105 | 505, 0.527, 21.2 ms | 645, 0.499, 20.9 ms |
| `vocal_bp_vop` | 3594 | 0.104 | 505, 0.408, 31.2 ms | 645, 0.384, 37.1 ms |

- With BS-RoFormer's vocal stem, drum bleed does not measurably move vocal onsets. False
  onsets lie near drum hits at about the chance rate (10 to 15 % against 13.2 %).
- `vocal_voicing` makes a seventh of `vocal_bp_periodic`'s false onsets (486 against 2679).
  It matches fewer tight onsets at 10 ms, because it charts fewer notes.
- Tight onsets near a drum hit are timed as well as the others. They are slightly better,
  probably because on-beat onsets are cleaner attacks.
- The periodicity weight was meant to guard against bleed. On RWC-P it turned out to guard
  against unvoiced consonants instead (section 3.1).

## 7. Can vocal timing reach 3 ms? What RWC-P can and cannot show

- **RWC-P cannot show it.** Its tight onsets lie on a 10 ms grid: each is the midpoint between
  AIST's last unvoiced and first voiced F0 frame (`src/m2m/tier_b_rwc_p_split.py`).
  - Measured: the 1150 tight onsets of the 30 songs take one or two phases modulo 441
    samples (10 ms) per song.
  - A detector that knew every true voicing onset exactly would still differ from this truth by
    a uniform ±5 ms. Its p95 |error − mean| would be 4.75 ms, and its share within 3 ms 60 %.
  - On top of that comes the annotation itself: an F0 tracker's voicing decision, corrected by
    hand, which "still includes some errors" (Goto 2006).
  - RWC-P therefore ranks detectors well at 10 ms and above. It cannot separate 3 ms from 5 ms.
- **Where the detectors stand on RWC-P.** Dev harness, all 30 songs, vowel-onset timings
  matched at 50 ms:
  - median |error − mean|: about 5 ms (`vocal_bp_periodic`, `vocal_voicing`), against 9.6 ms
    for Basic Pitch's own times;
  - p95: 20 to 24 ms, against 33 ms.
- **What limits the p95.**
  - Per-song offsets explain little. The song medians have an SD of 4.1 ms; removing them
    moves p95 from 21.6 to 21.0 ms.
  - The tail is per note. In the cases inspected, the stem's periodic power rises gradually
    (breathy or nasal onsets, soft re-entries) or the vocal stem is noisy, and the F0 track's
    first voiced frame and the 13 dB-below-peak level disagree by 15 to 40 ms. Those are
    definition differences as much as errors, and the truth set's landmark study (truth
    sub-agent) measures how far apart the landmarks are.
- **What would show 3 ms:** truth known to better than 1 ms at a named landmark: the truth
  sub-agent's constructed set, with exact syllables and real singers. The detectors here take
  the landmark's parameters (level, band, peak rule) so they can follow that definition (section
  2).

## 8. What failed

- **`vocal_bp_vop`, vowel onset point evidence** (Prasanna et al. 2009), dev harness on RWC-P,
  15 songs:
  - F1t 0.062 / 0.150 / 0.269 / 0.367, p95t 33.9 ms. That is no better than Basic Pitch's own
    frame times (31.7 ms) and far behind the periodic rise (21.3 ms).
  - Its calibration spread is 16 ms: the steepest rise of vowel energy is 17 ms after a
    detached note's start and 31 ms after a glide's.
  - On speech, independent re-measurements put this method at 51 to 60 % within 10 ms on TIMIT
    (Tripathi & Rao 2022; Sharma & Prasanna 2017).
  - The steepest rise is a poor landmark for sung attacks, which rise over 20 to 80 ms.
- **Flux-based timing for vocals.**
  - `bp_noteband` (E-band) and `bp_fluxpair` (SuperFlux, as in SPLIT's E-pair) on the vocal
    stem: p95t 34.5 and 33.3 ms on the dev half, no better than Basic Pitch's frame (31.7 ms).
  - Flux fires on consonants and on the vowel's spectral change, not on voicing.
- **Unweighted lagged power** (no periodicity weight): 5 % of notes timed 25 to 45 ms early, on
  unvoiced frication ("s", "ch"), whose lagged power at the best of ~20 lags is not zero.
- **Centred periodicity pair:** up to one period late after a loud unvoiced consonant (4.3 ms at
  220 Hz in the unit test); replaced by the forward pair.
- **Dropping Basic Pitch's legato notes.** It raises RWC-P's F1 (dev half, F1t@10 0.300 →
  0.361) but removes vocal_proxy's real glides (recall at 50 ms 0.8 → 0.6), so they stay.
  Most of RWC-P's legato notes from Basic Pitch match no truth note (85 of 498 within 50 ms).
  Scoops split into two notes are the likely cause: an open question.
- **Filtering Basic Pitch's notes by amplitude, onset activation or length:** all graded, no
  threshold separates matched from unmatched notes; left to the selector, whose job it is.
- **Removing per-song offsets:** not worth it (section 7).

## 9. Open questions

- The final landmark and its parameters (level, band, attack peak) come from the truth
  sub-agent and the lead. The detectors' `fraction`, `band_hz` and `peak` take them.
- Calibration on the constructed set's calibration singers replaces the proxy calibration,
  which is a definition mismatch (section 5).
- The two couplings of vocal events to the other parts (section 4.2) need a decision.
- Basic Pitch's legato and scoop notes on real singing: merge a short scoop into the note it
  leads into?
- `vocal_voicing` on stems with backing vocals: harmonies read as unvoiced (low correlation),
  which helps precision but can drop lead notes sung over a harmony.

## 10. Reproduction

All commands run from the repository root, inside the dev shell (`direnv exec . <cmd>`
otherwise).

- **Unit tests:** `pytest tests/test_events_vocal.py`.
- **Calibration** (the six vox cases of vocal_proxy):
  `m2m calibrate events.<key> --dataset shared/datasets/vocal_proxy --cases
  vox_detached_84/vox,vox_detached_120/vox,vox_detached_150/vox,vox_legato_96/vox,vox_legato_120/vox,vox_legato_132/vox`.
- **Benches, one command per dataset.**
  - Run from a detached checkout of the commit, so that results carry a clean stamp:
    `BENCH_TREE=<checkout> scripts/track_v/detect/bench.sh rwc|proxy|proxy_sep|tier_a|tier_a_struct
    split split_vocal_periodic split_vocal_voicing ...`.
  - A new dataset in Tier A layout:
    `WORK=<own dir> SUFFIX=<name> scripts/track_v/detect/bench.sh <dataset dir> <profiles>`.
  - Results go to `shared/results/SPLIT/vocal_<name>+<suffix>/`.
- **Scoring:**
  - `scripts/split_bench.py ci|compare|rank <files> --keys
    f1_tight_5ms,f1_tight_10ms,f1_tight_20ms,f1_tight_50ms,timing_p95_ms_tight,timing_bias_ms_tight`;
  - `scripts/track_v/detect/vocal_bench.py debias <files> --dataset <dataset>` (bias removed);
  - `vocal_bench.py same A B` (the other parts);
  - `split_bench.py gate <files> --dataset shared/datasets/tier_a`.
- **Dev harness** (no pipeline, Basic Pitch notes cached under
  `shared/cache/track_v/detect/bp/`):
  - `scripts/track_v/detect/devrun.py 'KEY:param=value;...' ... --data
    rwc|rwc_dev|rwc_test|proxy_vox|proxy_mix|<dir>`;
  - `robust.py` (drum bleed);
  - `cost.py <work dir>` (seconds per audio minute from the stage records).

## References

Checked by a research sub-agent against Crossref, Zenodo, the ISCA archive or the publisher,
2026-12-10. "Content read" means the stated content was read in the paper itself; "biblio"
means only the citation was checked. Unverified details are marked.

- Prasanna, S. R. M., Sandeep Reddy, B. V., Krishnamoorthy, P. (2009). Vowel onset point
  detection using source, spectral peaks, and modulation spectrum energies. IEEE TASLP 17(4),
  556–565. https://doi.org/10.1109/TASL.2008.2010884. Biblio; abstract read.
  - TIMIT error rates (missed plus spurious): 6.92 % source, 8.8 % spectral peaks, 6.13 %
    modulation spectrum, 4.0 % combined.
  - The tolerance behind them is not in the abstract (unverified).
  - Method details (FOGD of 100 ms, σ = 1/6 of the window) come via Sharma & Prasanna (2017).
- Sharma, B., Prasanna, S. R. M. (2017). Vowel onset point detection using sonority
  information. Interspeech 2017, 444–448. https://doi.org/10.21437/Interspeech.2017-790.
  - Their re-measurement of Prasanna et al. (2009) on TIMIT (6818 VOPs): 60.2 / 62.8 / 68.8 /
    85.7 % within ±10 / 20 / 30 / 40 ms.
  - Their own method (ZFF epochs, HNGD spectra): 73.0 / 77.5 / 82.4 / 92.4 %.
- Tripathi, K., Rao, K. S. (2022). J. Ambient Intell. Humaniz. Comput. 13(1), 105–116.
  https://doi.org/10.1007/s12652-020-02890-3. Prasanna et al.'s method on TIMIT: 51 / 59 /
  74 / 90 % within 10 / 20 / 30 / 40 ms, mean deviation 18 ms.
- Vuppala, A. K., Yadav, J., Chakrabarti, S., Rao, K. S. (2012). Vowel onset point detection
  for low bit rate coded speech. IEEE TASLP 20(6), 1894–1903.
  https://doi.org/10.1109/TASL.2012.2191284. Via Tripathi & Rao: 62 / 79 / 86 / 91 % at 10 /
  20 / 30 / 40 ms on TIMIT.
- Hermes, D. J. (1990). Vowel-onset detection. JASA 87(2), 866–873.
  https://doi.org/10.1121/1.398896. Abstract: "temporal accuracy … better than 20 ms" against a
  phonetician's perceptual vowel onsets.
- Murty, K. S. R., Yegnanarayana, B. (2008). Epoch extraction from speech signals. IEEE TASLP
  16(8), 1602–1613. https://doi.org/10.1109/TASL.2008.2004526. Biblio; own accuracy figures
  unverified.
- Drugman, T., Thomas, M., Gudnason, J., Naylor, P., Dutoit, T. (2012). Detection of glottal
  closure instants from speech signals: a quantitative review. IEEE TASLP 20(3), 994–1006.
  https://doi.org/10.1109/TASL.2011.2170835. Zero-frequency resonance on clean speech: timing
  SD 0.22 to 0.63 ms against EGG, depending on the database.
- Dhananjaya, N., Yegnanarayana, B. (2010). Voiced/nonvoiced detection based on robustness of
  voiced epochs. IEEE SPL 17(3), 273–276. https://doi.org/10.1109/LSP.2009.2038507.
- de Cheveigné, A., Kawahara, H. (2002). YIN, a fundamental frequency estimator for speech
  and music. JASA 111(4), 1917–1930. https://doi.org/10.1121/1.1458024.
- Boersma, P. (1993). Accurate short-term analysis of the fundamental frequency and the
  harmonics-to-noise ratio of a sampled sound. Proc. Inst. Phonetic Sciences Amsterdam 17,
  97–110. https://www.fon.hum.uva.nl/paul/papers/Proceedings_1993.pdf. Content read.
  - Lag-domain method: autocorrelation of the windowed signal divided by the window's.
  - `vocal_voicing`'s periodicity track uses the related normalised cross-correlation.
- Mauch, M., Dixon, S. (2014). pYIN: a fundamental frequency estimator using probabilistic
  threshold distributions. ICASSP 2014, 659–663. https://doi.org/10.1109/ICASSP.2014.6853678.
- Mauch, M., Cannam, C., Bittner, R., Fazekas, G., Salamon, J., Dai, J., Bello, J. P.,
  Dixon, S. (2015). Computer-aided melody note transcription using the Tony software: accuracy
  and efficiency. TENOR 2015, 23–30. https://doi.org/10.5281/zenodo.1289636. Content read.
  - Best COnPOff F 0.50 and COn F 0.73 on 38 solo-vocal pieces.
  - The onset tolerance is printed as "±5 ms". It cites Molina et al. (2014), which defines
    ±50 ms, so this is very likely a typo.
- Kim, J. W., Salamon, J., Li, P., Bello, J. P. (2018). CREPE: a convolutional representation
  for pitch estimation. ICASSP 2018, 161–165. https://doi.org/10.1109/ICASSP.2018.8461329.
  Code: MIT (marl/crepe; torchcrepe also MIT).
- Bittner, R. M., Bosch, J. J., Rubinstein, D., Meseguer-Brocal, G., Ewert, S. (2022). A
  lightweight instrument-agnostic model for polyphonic note transcription and multipitch
  estimation. ICASSP 2022, 781–785. https://doi.org/10.1109/ICASSP43922.2022.9746549.
  - CQT hop about 11 ms.
  - Molina vocals, note onset F at 50 ms: 0.52.
  - spotify/basic-pitch: Apache-2.0.
- Goto, M., Hashiguchi, H., Nishimura, T., Oka, R. (2002). RWC Music Database: popular,
  classical, and jazz music databases. ISMIR 2002, 287–288.
  https://doi.org/10.5281/zenodo.1416474.
- Goto, M. (2006). AIST annotation for the RWC Music Database. ISMIR 2006, 359–360.
  https://doi.org/10.5281/zenodo.1418125.
  - Melody F0 every 10 ms, initialised from F0 estimated on the melody track and corrected by
    hand.
  - The page warns it "still includes some errors".
- Molina, E., Barbancho, A. M., Tardón, L. J., Barbancho, I. (2014). Evaluation framework for
  automatic singing transcription. ISMIR 2014, 567–572. https://doi.org/10.5281/zenodo.1417729.
  - Onsets at ±50 ms, which "is very restrictive in the case of singing voice with lyrics".
  - Onset placed at the vowel for /l m n/ + vowel.
- Toh, C.-C., Zhang, B., Wang, Y. (2008). Multiple-feature fusion based onset detection for
  solo singing voice. ISMIR 2008, 515–520. https://doi.org/10.5281/zenodo.1414756.
  - Labels put "where the wave form was first observed to follow a periodic structure".
  - Best F 85.2 % at 50 ms.
- Leveau, P., Daudet, L., Richard, G. (2004). Methodology and tools for the evaluation of
  automatic onset detection algorithms in music. ISMIR 2004.
  https://doi.org/10.5281/zenodo.1417247. Mean inter-listener difference 10.5 ms overall,
  2.5 to 28.4 ms per file; no singing.
- Bittner, R. M., Pasalo, K., Bosch, J. J., Meseguer-Brocal, G., Rubinstein, D. (2021).
  vocadito: a dataset of solo vocals with f0, note, and lyric annotations. arXiv:2110.05580.
  - Two annotators: note F 0.64; tolerance not stated.
  - It names the ambiguity: onset at the "un-pitched transient, or at the start of the pitched
    vowel?"
- Sharma, B., Gao, X., Vijayan, K., Tian, X., Li, H. (2021). NHSS: a speech and singing
  parallel database. Speech Commun. 133, 9–22. https://doi.org/10.1016/j.specom.2021.07.002.
  Inter-annotator word-boundary deviation: 8.70 ms sung against 5.70 ms spoken (word
  boundaries, not note onsets).
- No published inter-annotator agreement in ms for sung note onsets was found (searched; not a
  proof that none exists).
