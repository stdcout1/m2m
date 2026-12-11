# Track V: vocal timing to 3 ms, or a proof that it cannot be done

Status: final (2026-12-11). Lead's report. Branch `track-v-vocal-timing`, with both sub-tasks
merged. The detail is in three companion files. Every number here is copied from them, or from
the result files they name:

- `docs/tracks/V/truth.md`: sub-task truth (branch `track-v-truth`). The labeller, the
  synthetic set, real singing, the constructed benchmark, separation, RWC-P.
- `docs/tracks/V/detect.md`: sub-task detect (branch `track-v-detect`). The detectors, their
  calibration and every bench.
- `docs/tracks/V/reports/Vocal onset timing truth.md`: the literature and dataset survey, with
  five notes files beside it in `docs/tracks/V/research_notes/`.

## 1. Answer

### Part 1: vocal truth known to 3 ms

**It exists by construction, for a named landmark, on true stems.**

`tier_b_vocal_construct` 0.3.0 places real isolated singing into Slakh test-split backings by
whole-sample shifts:

- the singing is vocadito and VocalSet, both CC BY 4.0;
- there are 40 songs;
- 1244 notes are tight: 676 in the calibration group, 568 in the evaluation group.

Its truth is measured on the written vocal stem by a deterministic labeller, `m2m.vocal_ref`.
How good is that labeller?

- **Against exact synthetic truth,** on tight notes:
  - dry voices: 100 % within 3 ms (p99 1.46 ms);
  - in a room: 93.5 %;
  - with noise 20 dB down: 92.7 %.
- **On real singing it is consistent,** on robust notes:
  - 99.6 % within 3 ms whichever annotation guides it;
  - 96.8 % under inverted polarity;
  - 93.0 % with noise 30 dB down.

**On real recordings as such, no truth of "the onset of a sung note" is known to 3 ms.** That
holds for any song without stems, or for any definition not tied to a written rule. Three
independent measurements show it:

1. **The landmark itself moves by more than 3 ms.** On 2237 real notes (vocadito):
   - the vowel onset lies 3 ms after the first glottal cycle;
   - it lies 8 ms after the first sound when the note follows silence, and 40 ms after it when
     it follows an unvoiced consonant;
   - a 6 dB or 15 dB criterion instead of 10 dB moves it by 5 to 8 ms after voiced consonants;
   - two implementations of the same 10 dB rule differ by more than 3 ms on a quarter of real
     notes.
2. **People do not agree to 3 ms.**
   - vocadito's two annotators differ by 41 ms at p95. Their 74 % identical values are a shared
     starting point, not independent measurements.
   - The best published figure for sung boundaries is 8.7 ms mean deviation (NHSS).
   - Listeners' perceived beat of a single sound scatters with an SD of 14 to 36 ms (Villing
     2010).
3. **Recordings without stems cannot be re-measured.**
   - RWC-P's AIST F0 is a 10 ms grid. Even perfect voicing decisions put only 60 % of onsets
     within 3 ms.
   - Simulated on vocadito, the F0 rule reaches 30 % within 3 ms after its bias is removed.
   - Refined on a separated stem it would reach about 78 %, and nothing on RWC-P says which
     notes those are.

**What to rank on:** the constructed set's tight notes, at a written landmark. That is the same
status as the drum truth from Slakh, which is MIDI plus a measured latency. RWC-P stays a
realism check at 10 ms and above.

### Part 2: the charts

**Ship `vocal_bp_periodic` 0.3.0 as the vocal timing** (profile `split_vocal_periodic`). It
wins BENCHMARK.md rule 2 on the ranking set:

- the set: the 20 evaluation songs, separated, tempo detected, vocals, expert tier, tight truth;
- what it wins on: it ties `vocal_voicing` on both keys and wins on cost.

| | F1 tight at 5 / 10 / 20 / 50 ms | p95 tight |
|---|---|---|
| `split_vocal_periodic` | 0.483 / 0.521 / 0.548 / 0.571 | 15.6 ms [12.4, 19.8] |
| `split` (shipped, `bp_fluxpair`) | 0.154 / 0.260 / 0.357 / 0.441 | 36.9 ms [33.7, 40.3] |

**How close the timing gets to 3 ms.**

- Against true stems, the median vocal note is within 1.2 to 1.4 ms of the truth, and 85 to
  87 % of notes are within 3 ms.
- On separated stems it falls to 80 % (vocadito singers) and 64 % (VocalSet singers).
- The separator itself sets the floor. The labeller, run on the separated stem, keeps only
  86.6 % and 66.7 % of tight onsets within 3 ms (section 4).
- The p95 is not 3 ms anywhere. The tail is separation, legato transitions and Basic Pitch's
  scoop notes (section 6.5).

## 2. What a vocal onset is: the definition, and why

**The chart follows the vowel onset**, made operational as a relative-level criterion. This is
`m2m.vocal_ref` 0.2.0, landmark `vowel_onset`:

- the vowel band is 400–3000 Hz, through causal 2nd-order Butterworth filters after a 60 Hz
  high-pass;
- its voiced power is a centred mean over one local pitch period, measured on the voiced run's
  glottal cycles;
- the onset is where that power first reaches 10 dB below the attack peak (the first maximum of
  the rise);
- a note that changes pitch with no break in the voice is timed at the midpoint of its pitch
  move (`pitch_mid`).

**Why the vowel.** Rhythm in singing is carried by the vowel:

- accompanists most often synchronise with the singer's vowel onset (Sundberg &
  Bauer-Huppmann 2007, J. Voice 21(3); abstract only);
- choirs sing initial consonants ahead of the beat (Hauck 2020; abstract only);
- people tapping to looped speech anchor on vowel onsets, not on syllable onsets or intensity
  peaks (Rathcke et al. 2019, 2021; full text);
- the perceptual centre of a syllable moves with its initial consonant, and stays near the
  vowel onset each time, far from the first sound. Measured from the first sound it lies at
  about:
  - 6 ms for /ba/;
  - 47 ms for /pa/;
  - 110 ms for /sa/;
  - 175 to 186 ms for /spa/ and /spla/

  (Villing 2010 thesis; full text).

Citations and verification tags are in the survey report, "Consonant, voice, vowel and beat".

**Why a relative level, not the first glottal cycle.** A vowel does not switch on.

- From the first glottal vibration to a steady vowel takes about 20 ms (high-speed video,
  PMC4930831).
- Listeners place the onset of a slow attack where the envelope crosses a level 7 to 15 dB
  below its maximum (Vos & Rasch 1981, via Villing 2010).
- The first cycle is the landmark that depends most on the method. REAPER, Praat and pYIN
  disagree about it by about 3 ms (MAD), and pYIN marks it 11 ms early.
- The 10 dB level rule gives nearly the same time on other cycle sets or with no cycles at
  all: median within 0.35 ms, MAD 0.25 to 1.2 ms (truth.md 4.5).
- The vowel onset is also the landmark separation moves least (section 4). Beyond 3 ms after
  separation:

  | landmark | tight notes beyond 3 ms |
  |---|---|
  | vowel onset | 21.6 % |
  | steepest rise | 44.9 % |
  | first glottal cycle | 59.1 % |
  | first sound | 76.3 % |

**How far apart the landmarks are on real singing.** vocadito, 2237 notes (truth.md 4.4).
Each cell is the median from that landmark to the 10 dB vowel onset, with |·| p95 in brackets.

| from | after silence | after an unvoiced consonant | after a voiced consonant |
|---|---|---|---|
| first glottal cycle (`voicing_start`) | +3.3 ms (17.0) | +3.0 ms (8.9) | +9.2 ms (53.2) |
| first sound (`sound_start`) | +7.9 ms (16.1) | +40.2 ms (127.9) | +33.5 ms (139.5) |
| steepest rise | −2.0 ms (20.1) | −2.6 ms (19.3) | +0.7 ms (44.0) |
| the 6 dB level | +0.5 ms (12.6) | 0.0 ms (9.0) | +6.2 ms (36.2) |

The level matters only in some contexts:

- **after a break in the voice** (silence, an unvoiced consonant), every level from 6 to 15 dB
  gives the same time within 0.5 ms (median);
- **through a voiced consonant, or legato,** the choice of level sets the time.

The truth uses this as follows:

- a note is tight when a ±1 dB change of level moves its time by at most 3 ms. That is about
  35 to 40 % of real notes, and under 10 % of legato ones.
- the other landmarks travel beside the truth in `landmarks.json`, so the set can be rescored
  against them.

**Where a player taps is a distribution, not a point.**

- Taps to clicks come 22 to 27 ms early, with an SD of 18 to 22 ms (Danielsen et al. 2019).
- Perceived beats of slow attacks lie 24 to 35 ms after the physical onset.
- No study has measured either on sung syllables.

A fixed per-part offset between the vowel onset and a player's tap belongs to the game's
judgement calibration, not to the chart. Section 9 proposes how to measure it.

## 3. Truth sources, with measured precision and licence

| source | licence | how it is timed | measured precision | tight notes | use |
|---|---|---|---|---|---|
| `vocal_syllables` (`m2m.synth_vocals` 0.2.0) | own code | exact by construction: every glottal pulse (Rosenberg pulses with closures at integer samples), noise burst and aspiration starts at a sample chosen before synthesis; envelopes are zero before their start; causal filters only; a room with h[0] = 1 | labeller on tight notes: 100 % within 3 ms dry (p99 1.46 ms); 98.1 % with noise 30 dB down; 92.7 % with noise 20 dB down; 93.5 % in a room | 232 of 383 (dry) | measures the labeller (truth.md 3) |
| `tier_b_vocal_construct` 0.3.0 (vocadito and VocalSet phrases over Slakh2100-redux test-split backings) | CC BY 4.0 (vocadito: Zenodo 5557945; VocalSet: Zenodo 1442513; Slakh2100-redux: Zenodo 4599666) | whole-sample shifts of real isolated singing; `m2m.vocal_ref` on the written stem; singers split into calibration and evaluation groups; rebuilt byte for byte from a committed manifest | placement exact. Measurement repeats within 3 ms on 99.6 % (hint), 96.8 % (polarity) and 93.0 % (noise 30 dB down) of robust real notes. Other implementations of the rule differ by more than 3 ms on about 25 % (truth.md 4.5) | 1244: calibration 676, evaluation 568; loose 2696 | ranking vocals (section 6) |
| vocadito's two note annotators | CC BY 4.0 | Tony estimates corrected by two trained musicians | against each other: identical on 74 %, p95 41 ms. Against the labeller: 1.5 to 2.4 ms later, MAD 3 to 4 ms | none | which notes exist, not when (truth.md 4.1, 4.2) |
| RWC-P `truth.rwc_f0` (AIST's hand-adjusted F0) | CC BY-NC 4.0 | midpoint between the last unvoiced and first voiced 10 ms frame, paired with the MIDI note | a 10 ms grid: uniform ±5 ms even with perfect voicing decisions. Simulated with pYIN on vocadito: 30 % within 3 ms after the bias is removed, MAD 5 ms (truth.md 7) | notes after a voice break only (39 % in simulation) | realism check at 10 ms and above |
| `vocal_proxy` 0.1.0 (synthetic) | own code | the first sample of a 25 to 80 ms ramp | exact, at a landmark no listener or level-based detector uses: every such detector reads 18 to 26 ms late against it | all | smoke test only (detect.md 4.7) |

**Considered and not used.** None of these documents onsets to 3 ms either; each would only
carry over what `m2m.vocal_ref` measures on its isolated vocal (survey, "No dataset documents
3 ms").

- **They need an application, a signature or an agreement, which is the human's call:**
  - Opencpop: a Google Form;
  - M4Singer: an indemnity, signed for an employer;
  - MedleyDB: a Zenodo request;
  - TONAS: a request by email;
  - Kiritan: a contract with a destroy-after-use clause;
  - NHSS and OpenSinger: an application.
- **Too large without approval:** GTSinger (58 GB), MUSDB18-HQ (22.7 GB).
- **Licence unclear:** MIR-1K, MUSDB18 (and its 7 s sample).

## 4. Does a separated vocal stem keep onsets to 3 ms?

**No, not all of them** (truth.md 6).

How this was measured:

- the separator is BS-RoFormer SW, the `split` profile's own, mask-based, unchanged;
- the labeller times the separated and the true vocal stems of the 20 evaluation songs from the
  same hints;
- separation repeats byte for byte: a song separated twice gave identical stems (detect.md
  4.6).

Tight notes, separated minus true, at the chart time:

| notes | n | median | \|·\| p95 | within 3 ms | within 5 ms |
|---|---:|---:|---:|---:|---:|
| tight, both batches | 568 | +0.09 ms | 33.8 ms | 78.3 % | 84.5 % |
| batch 1 (vocadito singers) | 329 | +0.09 ms | 9.8 ms | 86.6 % | 91.8 % |
| batch 2 (VocalSet singers) | 239 | +0.05 ms | 73.2 ms | 66.7 % | 74.3 % |
| tight and robust on the separated stem (80 % of tight notes) | 455 | +0.05 ms | 6.2 ms | 89.0 % | 94.1 % |

- **No bias, but outliers.** Separation adds no measurable bias (median under 0.1 ms). It adds
  outliers, mostly where the vocal is quiet against the backing at that note:
  - Spearman's ρ between |error| and the local vocal-to-backing level is −0.42;
  - with the vocal 10 dB or more above the backing, 1.8 % of tight notes move beyond 3 ms, and
    none beyond 5 ms.

  The vocal-to-backing analysis is descriptive. Its threshold must be chosen on calibration
  songs (section 9).
- **A truth-free check catches most of the bad notes.** The labeller's robust flag, computed on
  the separated stem alone, rejects 20 % of tight notes. Two thirds of those (65.8 %) are
  beyond 3 ms. It is a natural confidence input.
- **The truth is unaffected.** It is measured on the true stem. Separation is part of the
  error of any system that reads a separated stem. The figures above are this separator's
  floor for vocal timing at 3 ms.

## 5. Detectors and refiners

Each is an events backend that runs only on the vocal stem (`split_only`), in a profile that
differs from `split` only in the vocal timing (detect.md 3).

| backend (profile) | approach | bias (calibration singers) | licence |
|---|---|---|---|
| `bp_fluxpair` in `bp_attack` (`split`, shipped) | Basic Pitch notes timed by the stem's SuperFlux onsets | as calibrated for `split` | Apache-2.0 (Basic Pitch) |
| `vocal_bp_periodic` 0.3.0 (`split_vocal_periodic`) | refiner: each Basic Pitch note at the rise of the stem's periodic power at the note's own period. This is lagged autocorrelation, gated by forward periodicity r ≥ 0.7, in the truth's vowel band through the same causal filters, through −10 dB of the peak. Legato notes are timed at the pitch-move midpoint. | +1.59 ms (MAD 1.68) | Apache-2.0 (Basic Pitch) |
| `vocal_bp_periodic_broad` 0.1.0 | the same in the full band at −13 dB, nearer the voicing start | −2.73 ms (MAD 2.24) | Apache-2.0 |
| `vocal_voicing` 0.1.0 | detector, no transcription model: voiced runs and sustained pitch changes of the stem's own normalised-autocorrelation track (1 ms hop), runs refined as in `_broad` | −3.40 ms (MAD 1.81) | own code |
| `vocal_bp_vop` 0.1.0 | vowel onset point evidence (Prasanna et al. 2009) | +1.75 ms (MAD 3.24) | Apache-2.0 |

**Calibration** (detect.md 5.1). The biases are measured on batch 1's calibration singers,
true stems, 407 tight notes. The files are committed in `src/m2m/calibration/`.

- **Stable across singer populations.** On batch 2's calibration singers (VocalSet) every bias
  is within 1 ms of the committed one. For `vocal_bp_periodic` the batch 2 bias is +0.99 ms,
  0.60 ms from the committed +1.59 ms.
- **Not stable between songs.** The spread between songs is 1.9 to 6.2 ms per backend, over the
  1 ms stability rule. It is reported, not tuned away, and its source is not measured.
- **Repeatable.** `m2m backends --check` and check.sh pass. Separation and benches repeat to
  the digit.

**What failed** (detect.md 8):

- vowel onset point evidence: on sung attacks, which rise over 20 to 80 ms, the steepest rise
  is a poor landmark;
- flux-based timing (`bp_noteband`, `bp_fluxpair`): it fires on consonants;
- lagged power without the periodicity weight: it times "s" and "ch" frication 25 to 45 ms
  early;
- filtering Basic Pitch notes by amplitude or length: no threshold separates the good notes
  from the bad.

**Drum bleed** does not measurably move vocal onsets on BS-RoFormer's stems. False onsets lie
near drum hits at about the chance rate (detect.md 6).

## 6. Results at 5, 10, 20 and 50 ms

Unless stated otherwise:

- vocals, expert tier, tight truth;
- 95 % percentile intervals over 1000 bootstrap draws of songs;
- rule-2 comparisons on paired draws.

Result files are listed in `shared/cache/track_v/detect/<run>/files.txt`.

### 6.1 The ranking set: constructed 0.3.0, 20 evaluation songs, separated, tempo detected

Run at 6740d98 (`construct_030_6740d98/construct030all+sep.evaluation.ci.txt`). The set has
1852 truth onsets, 568 of them tight.

| profile | notes | F1t 5 ms | F1t 10 ms | F1t 20 ms | F1t 50 ms | p95t ms | bias t ms | F1 10 ms, all truth |
|---|---|---|---|---|---|---|---|---|
| `split` | 2120 | 0.154 [0.115, 0.195] | 0.260 [0.207, 0.315] | 0.357 [0.309, 0.412] | 0.441 [0.389, 0.500] | 36.9 [33.7, 40.3] | +2.1 [+0.9, +3.4] | 0.251 [0.224, 0.277] |
| **`vocal_periodic`** | 1613 | 0.483 [0.423, 0.542] | 0.521 [0.461, 0.579] | 0.548 [0.495, 0.602] | 0.571 [0.519, 0.627] | **15.6 [12.4, 19.8]** | +0.8 [−0.1, +1.8] | **0.432 [0.402, 0.461]** |
| `vocal_periodic_broad` | 1534 | 0.442 [0.379, 0.505] | 0.494 [0.429, 0.558] | 0.530 [0.466, 0.595] | 0.566 [0.506, 0.628] | 25.7 [17.9, 30.5] | +0.5 [−0.3, +1.5] | 0.393 [0.363, 0.420] |
| `vocal_voicing` | 621 | **0.520 [0.442, 0.589]** | **0.585 [0.521, 0.651]** | **0.636 [0.569, 0.700]** | **0.659 [0.594, 0.724]** | 17.0 [11.5, 23.0] | +0.1 [−0.7, +0.9] | 0.338 [0.299, 0.376] |
| `vocal_vop` | 2076 | 0.303 [0.250, 0.360] | 0.371 [0.311, 0.433] | 0.403 [0.344, 0.463] | 0.453 [0.400, 0.515] | 36.1 [26.9, 41.5] | +2.9 [+1.6, +4.5] | 0.312 [0.282, 0.343] |

Per batch, F1t at 5 / 10 / 20 / 50 ms and p95t:

| profile | batch 1 (vocadito singers) | p95t | batch 2 (VocalSet singers) | p95t |
|---|---|---|---|---|
| `split` | 0.210 / 0.348 / 0.440 / 0.529 | 34.9 [32.4, 40.5] | 0.100 / 0.175 / 0.277 / 0.356 | 37.6 [32.1, 42.2] |
| `vocal_periodic` | 0.592 / 0.629 / 0.642 / 0.662 | **8.5 [6.7, 13.3]** | 0.364 / 0.402 / 0.446 / 0.473 | **19.3 [16.1, 28.7]** |
| `vocal_periodic_broad` | 0.539 / 0.593 / 0.614 / 0.644 | 17.3 [12.8, 26.3] | 0.337 / 0.387 / 0.440 / 0.481 | 28.9 [20.6, 36.9] |
| `vocal_voicing` | 0.561 / 0.634 / 0.667 / 0.678 | 11.3 [7.2, 16.8] | 0.462 / 0.518 / 0.593 / 0.633 | 22.2 [16.6, 26.0] |
| `vocal_vop` | 0.391 / 0.473 / 0.502 / 0.546 | 32.2 [18.2, 38.6] | 0.218 / 0.274 / 0.308 / 0.364 | 39.4 [26.0, 44.4] |

The intervals for every F1 are in `construct030all+sep.evaluation_{vocadito,vocalset}.ci.txt`.

### 6.2 The same songs on true stems (tempo detected)

Run at 2e347e2 (`construct_030_2e347e2`).

| profile | F1t 5 / 10 / 20 / 50 ms | p95t ms |
|---|---|---|
| `split` | 0.172 / 0.279 / 0.340 / 0.432 | 35.6 [32.1, 39.9] |
| `vocal_periodic` | 0.525 / 0.543 / 0.558 / 0.572 | **9.3 [5.2, 12.8]** |
| `vocal_periodic_broad` | 0.486 / 0.534 / 0.552 / 0.578 | 17.1 [9.7, 29.6] |
| `vocal_voicing` | **0.617 / 0.677 / 0.719 / 0.728** | 12.6 [10.0, 15.8] |
| `vocal_vop` | 0.305 / 0.378 / 0.398 / 0.427 | 31.1 [19.2, 36.7] |

On batch 1 alone, `vocal_periodic` wins p95t outright: 5.7 ms [4.5, 12.4], −6.6 ms against
`vocal_voicing` [−10.0, −0.3].

### 6.3 RWC-P: the realism check

30 songs, separated, tempo detected, at bff2a1f (detect.md 4.4).

| profile | F1t 5 / 10 / 20 / 50 ms | p95t ms | bias t |
|---|---|---|---|
| `split` | 0.110 / 0.195 / 0.318 / 0.435 | 34.2 [32.3, 36.3] | +7.9 ms |
| `vocal_periodic` | 0.173 / 0.346 / 0.493 / 0.552 | 24.7 [21.7, 27.9] | +7.2 ms |
| `vocal_periodic_broad` | 0.166 / 0.346 / 0.497 / 0.552 | 23.2 [19.1, 28.1] | +6.5 ms |
| `vocal_voicing` | **0.204 / 0.404 / 0.587 / 0.640** | **20.9 [17.5, 25.6]** | +6.6 ms |
| `vocal_vop` | 0.115 / 0.224 / 0.351 / 0.446 | 36.1 [33.7, 38.5] | +6.6 ms |

Read these at 10 ms and above only: the F0 truth is a 10 ms grid. Every profile is 6.5 to
7.9 ms late, because RWC-P marks the first voiced frame (nearer the voicing start) and the
profiles are calibrated to the vowel. The broadband `vocal_voicing` leads here, as expected.
`vocal_periodic` still beats `split` by 9.5 ms at p95t, with intervals that do not overlap.

### 6.4 Gates

- **Tier A** (detect.md 4.8): every profile passes the drums and bass gates (2.34 and
  10.07 ms). The other parts' charts are byte for byte `split`'s (0 of 272 differ), since
  Tier A has no vocals.
- **A vocal gate at the drums and bass limit would exclude every variant.** That limit is p99
  under 12 ms. The clean case for vocals is the constructed set's voice-only variant (batch 1
  evaluation, true tempo, true stems), and the measured p99t there is:

  | profile | p99t |
  |---|---|
  | `vocal_periodic` | 32.4 ms [13.0, 35.6] |
  | `vocal_voicing` | 17.5 ms [15.7, 18.4] |
  | `split` | 44.8 ms [39.2, 47.6] |

  The p99 comes from note choice (legato, scoop notes; 6.5), not from onset timing. Section 8
  proposes no vocal gate yet.

### 6.5 The 3 ms question, note by note

These are each detector's own notes against tight truth, before the lattice and selector, with
the calibration shift removed (detect.md 4.5 and 7).

| detector | stems | median | p95 | within 3 ms |
|---|---|---|---|---|
| `vocal_bp_periodic` | true | 1.2 to 1.4 ms | 5.7 to 7.8 ms | 85 to 87 % (per batch) |
| `vocal_bp_periodic` | separated | 1.5 to 1.9 ms | 7.4 to 19.6 ms | 80 % (batch 1), 64 % (batch 2) |
| Basic Pitch attack (`split`) | true and separated | 6.6 to 10.5 ms | 38 to 41 ms | 18 to 26 % |
| *the labeller itself on the separated stem (the separator's floor, section 4)* | separated | 0.09 ms | 9.8 / 73.2 ms | 86.6 % / 66.7 % |

On separated stems the detector is within a few points of what the separator leaves (80 against
86.6 %, 64 against 66.7 %).

**Where the tail comes from:**

- **Legato on VocalSet singers.** On true stems, 23 notes have p95 35 ms, against 2.2 ms for
  batch 1's 20 legato notes.
- **The selector's choice among Basic Pitch's scoop notes.** At expert, 5 of batch 2's 16 tail
  errors keep a short scoop note 25 to 48 ms before a correctly timed one.

Both are fixable in the backend (section 8). The selector stays untouched.

## 7. The winner by BENCHMARK.md's rules

**Rule 1** (Tier A gates). Every profile passes for drums and bass. Vocals have no Tier A truth,
so they are ungated, and results say so (6.4).

**Rule 2 on the ranking set** (6.1; `construct030all+sep.evaluation.rank.txt`). The winner is
**`vocal_periodic`**.

1. **p95t.** `vocal_periodic` beats:

   | against | p95t difference |
   |---|---|
   | `split` | −21.3 ms [−25.7, −17.1] |
   | `vocal_periodic_broad` | −10.1 ms [−15.2, −2.2] |
   | `vocal_vop` | −20.5 ms [−26.2, −12.2] |

   It ties with `vocal_voicing`: −1.4 ms [−6.2, +3.7].
2. **F1t at 10 ms.** Also tied: `vocal_voicing` is +0.064 ahead [−0.008, +0.136].
3. **Cost.** `vocal_voicing`'s events stage takes 2.5 to 6.5 times as long on every song
   (median 3.9 times). On true stems that is 19.7 against 4.0 s per audio minute.
4. **Licence.** Both are permissive.

**Rule 3.** `vocal_periodic`'s lead over the shipped `split` exceeds the interval on both keys,
on each batch, and on true stems. On RWC-P the p95t intervals of the two do not overlap.

**Where another set picks differently.** Each time it is through the F1 tie-break:

- on true stems (both batches), on batch 2 alone, and on RWC-P, `vocal_voicing` ties or leads
  on p95t, then wins F1t at 10 ms;
- it wins that key by charting a third as many notes: 621 against 1852 truth onsets on the
  ranking set;
- against all truth it is behind: F1 at 10 ms 0.338 against `vocal_periodic`'s 0.432 (6.1).

An expert vocal chart that leaves out two notes in three is a design question, not a timing
result. Diff 3 in section 8 makes rule 2 see it. Under that diff `vocal_periodic` wins on the
second key itself: +0.094 [+0.053, +0.133]
(`construct030all+sep.evaluation.rank_f1all.txt`).

**Rule 4.** Keep all four selectable. `vocal_voicing` is the better choice where precision
matters more than coverage, and nearer a voicing-start landmark.

**Proposed `docs/DECISIONS.md` entry** (the coordinator's to record):

> **Vocal timing (track V, 2026-12-11).**
> - Split charts time vocal notes at the vowel onset, as defined by `m2m.vocal_ref` 0.2.0.
> - Vocal timing: `events.vocal_bp_periodic` 0.3.0 (profile `split_vocal_periodic`).
> - Ranking set: `tier_b_vocal_construct` 0.3.0, 20 evaluation songs, separated, tempo detected.
>   - p95t 15.6 ms [12.4, 19.8] against `split`'s 36.9 [33.7, 40.3];
>   - F1t 5 / 10 / 20 / 50 ms 0.483 / 0.521 / 0.548 / 0.571 against
>     0.154 / 0.260 / 0.357 / 0.441.
> - Tied with `vocal_voicing` on both keys; wins on cost (3.9 times cheaper, median).
> - Vocals stay ungated.

## 8. Proposals

### 8.1 Contract diffs (for the coordinator; nothing in `spec/` or `bench/` was edited)

**Diff 1: a new Tier B dataset** (truth.md 9). In `bench/BENCHMARK.md`, Tier B table, after
`tier_b_rwc_p_split`:

```diff
 | `tier_b_rwc_p_split` | Split charts on recorded pop songs, vocals above all | ... |
+| `tier_b_vocal_construct` | Vocal onsets in a mix, to 5 ms and below | 40 songs of 60 s on Slakh test-split backings (as `tier_b_slakh_test_split`), each with a lead vocal of real sung phrases (20 from vocadito, 20 from VocalSet's straight excerpts; both CC BY 4.0) moved by whole samples onto beats, gain −6 to +2 dB; true stems and a voice-only variant. Vocal truth is measured on the written vocal stem by `m2m.vocal_ref` (relative-level vowel onset, 10 dB below the attack peak): `truth.vocal_ref` where robust (vocadito: both annotators have the note, VocalSet: a segmented note; ±1 dB of level moves it ≤ 3 ms; same within 1 ms at either polarity), else `truth.vocal_ref_loose` (20 and 50 ms only). Singers split into calibration and evaluation groups: calibrate on the first, report on the second. Rebuilt from a committed manifest (docs/tracks/V/truth.md). |
```

**Diff 2: RWC-P's F0-timed notes are not 5 ms truth** (truth.md 7). In the
`tier_b_rwc_p_split` row:

```diff
-Vocal notes paired with a voicing onset of AIST's hand-adjusted F0 are timed by it (5 and 10 ms on these only);
+Vocal notes paired with a voicing onset of AIST's hand-adjusted F0 are timed by it (10 ms and above on these only: 10 ms frames bound the onset to about ±5 ms, docs/tracks/V/truth.md section 7);
```

**Diff 3: rule 2's second key when tight truth is a minority** (detect.md 9). In
`bench/BENCHMARK.md`, decision rule 2:

```diff
    Split charts rank per instrument on the hardest tier, on truth known to 3 ms:
    `part_timing_p95_ms_tight`, then `part_f1_tight_10ms`, then cost, then licence class.
+   Where tight truth is under half of a part's truth onsets, the second key is
+   `part_f1_10ms` (all truth) instead, and `part_f1_tight_10ms` is reported beside it.
```

- **Why.** Tight scoring drops loose truth onsets, so a chart that skips most notes loses
  little recall but gains precision.
- **Where it applies.** Vocals here (568 tight of 1852 onsets), and RWC-P's vocals.
- **What it changes today.** The basis of this track's decision, not its winner.

**Diff 4: a per-instrument sync convention.**

- **The problem.** `sync_convention` is one value per chart. The pipeline writes `attack_start`,
  with the note "Each sample marks the first sample of a sound" (`src/m2m/pipeline.py`,
  `SYNC_CONVENTION`).
- **Why it matters.** With `vocal_bp_periodic`, vocal samples mark the vowel onset instead,
  calibrated so. That lies 8 ms after the first sound after silence, and 40 ms after it after
  an unvoiced consonant (section 2). A consumer reading the chart would be misinformed by
  exactly that much.
- **The existing enum fits.** `perceptual_attack` already describes a relative-level criterion
  (Vos & Rasch).
- **The change.** In `spec/canonical-chart.schema.json`, `sync_convention.properties`:

```diff
         "reference": { "enum": ["onset_strength_peak", "attack_start", "perceptual_attack"] },
         "bias_ms": { "description": "Deliberate constant shift applied to all times relative to 'reference'. 0 means none.", "type": "number" },
-        "note": { "type": "string" }
+        "note": { "type": "string" },
+        "per_instrument": {
+          "description": "Instruments whose samples mark another point than 'reference'. Keys are chart instruments (e.g. 'vocals').",
+          "type": "object",
+          "additionalProperties": {
+            "type": "object",
+            "additionalProperties": false,
+            "required": ["reference", "bias_ms"],
+            "properties": {
+              "reference": { "enum": ["onset_strength_peak", "attack_start", "perceptual_attack"] },
+              "bias_ms": { "type": "number" },
+              "note": { "type": "string" }
+            }
+          }
+        }
```

and in `spec/FORMAT.md`, `sync_convention`:

```diff
 States what point of a sound a `sample` marks. `reference` is one of
 `onset_strength_peak`, `attack_start`, `perceptual_attack`. `bias_ms` is any constant
 shift deliberately applied on top. Human charting communities disagree by several
 milliseconds on this convention, so it is recorded, not assumed.
+`per_instrument` (optional) overrides `reference` and `bias_ms` for the named chart
+instruments, e.g. vocals timed at the vowel onset (`perceptual_attack`) in a chart whose
+other instruments mark the attack start.
```

The pipeline would then write `per_instrument.vocals = {"reference": "perceptual_attack",
"bias_ms": 0, "note": "vowel onset: the vowel band's voiced power 10 dB below its attack peak
(m2m.vocal_ref 0.2.0); legato notes at the pitch-move midpoint"}` whenever the vocal timing
backend is calibrated to the vowel. That is one line in `pipeline.py`, after this diff lands.

**No vocal gate is proposed yet** (6.4). Gating vocals at p99 under 12 ms on the voice-only
cases would exclude every variant, the shipped one included.

- **The gate set.** The constructed set's voice-only calibration group is the natural one.
- **The limit.** It is for the coordinator to set once the legato and scoop fixes below are
  measured.

### 8.2 Code and profile changes (outside the contract; the coordinator's or SPLIT's call)

- **Ship.** Make `split`'s vocal timing `vocal_bp_periodic`: give `profiles/split.yaml` the
  `events` list of `profiles/split_vocal_periodic.yaml`, and add a history line.
  - The other parts' events are unchanged.
  - Two couplings in shared code change a few of their chart notes. On the constructed set
    13 of 396 non-vocal charts differ, by 2 to 7 notes each. Scores move by at most one note
    (detect.md 4.2):
    - lattice bar-feel voting uses every split-only event (`src/m2m/lattice.py:535`);
    - the selector's song span includes vocals (`src/m2m/backends/select_split.py:230`).
  - Proposed fixes, exact: in `lattice.py`, vote each split-only event's bar feel with
    `s_primary +` its own instrument's split-only events; in `select_split.py`, take `span`
    over the primary layer only. Both change the shipped split charts slightly, so they need
    SPLIT's agreement.
- **Scoop merge in `vocal_bp_periodic`.** Merge a Basic Pitch note shorter than about 60 ms
  into the note it leads into, keeping the later time. A backend may choose its notes; the
  selector stays untouched.
- **Legato on VocalSet singers.** Inspect the 23 transitions one by one. Is the midpoint rule
  wrong for slow glides, or is it Basic Pitch's note boundary?
- **A confidence input.** The labeller's robust flag on the separated stem (section 4) as
  `timing_confidence`, so the selector can prefer notes whose time is known.

## 9. Open questions, and what needs the human

- **Datasets that need an application or signature.** These are Opencpop, M4Singer, MedleyDB,
  TONAS, Kiritan, NHSS and OpenSinger (section 3). None is needed for this result. MedleyDB's
  isolated vocals would add real produced songs to the constructed set.
- **Where a player taps on a sung note.** A short audition with the human would measure the
  offset between the vowel onset and their taps, per context (after silence, after a
  consonant, legato):
  - looped clips with a click at the vowel onset, shifted by −30 to +30 ms;
  - "which sounds on time".

  It would set a game-side vocal offset. It does not change the chart.
- **The vocal-to-backing threshold** (section 4). It is to be chosen on the calibration group:
  5 of batch 1's 10 calibration songs and none of batch 2's are separated (about 7 hours of
  separation remain).
- **Calibration spread between songs** (1.9 to 6.2 ms; section 5). Its source is not measured.
- **The separator's licence** is `unverified` in its backend. That belongs to the SPLIT track.
- **Singer overlap** between vocadito and VocalSet cannot be checked from either dataset.
- **AIST's F0 voicing bias** cannot be measured without RWC-P's isolated vocals.

## 10. How to reproduce

Run every command from the repository root inside the dev shell (`direnv exec . <cmd>`
otherwise). Read downloaded data with `python -I` and paths as arguments. Never wrap a
separating run in `flock`. The full command lists are in truth.md 11 and detect.md 10. The
main steps:

1. **Sources**, each in its own directory under `shared/datasets/`, with checksums in
   `shared/cache/track_v/truth/{vocadito,vocalset}.md5.txt`:
   - vocadito (`vocadito_raw/x`);
   - VocalSet 1.1 (`vocalset_raw/x/FULL`);
   - the Slakh backings (`tier_b_slakh_test_split`).
2. **Labeller precision:** `python scripts/track_v/truth/synth_eval.py precision --out <dir>`
   on synthetic singing. Then `vocadito_eval.py label` and `methods_eval.py`, the latter in
   `shared/envs/vocal_ref`.
3. **The constructed set:**
   - `python -m m2m.tier_b_vocal_construct build <dir>`, from the committed manifest
     `src/m2m/tier_b_vocal_construct.manifest.json`;
   - VocalSet's hints come from `segment-vocalset` on pYIN F0 (`f0_tracks.py`).
4. **Separation:**
   - `python scripts/split_bench.py run --profile split --dataset
     shared/datasets/tier_b_vocal_construct --work <work dir> --variants flac --cases <songs>`;
   - then `python -I scripts/track_v/truth/separation_eval.py --dataset <build> --work
     <work dir> --out <dir> ...` (truth.md 11).
5. **Calibration:** `DATA=shared/cache/track_v/truth/build_0.2.1
   scripts/track_v/detect/construct.sh 5c2327c build calibrate commit`.
6. **The ranking:**
   - `TAG=construct030all RUNS= SEP=1 DATA=shared/datasets/tier_b_vocal_construct
     BENCH_ROOT=<scratch> scripts/track_v/detect/construct.sh d66f696 bench score`;
   - for true stems, `RUNS=construct`, without `SEP`.

   This writes `ci` and `rank` tables per set into
   `shared/cache/track_v/detect/construct_030_<sha>/`.
7. **RWC-P, vocal_proxy, Tier A:** `BENCH_TREE=<checkout> scripts/track_v/detect/bench.sh
   rwc|proxy|tier_a <profiles>`. Then `split_bench.py gate <files> --dataset
   shared/datasets/tier_a`.
8. **Tables:**
   - `python scripts/track_v/truth/report.py --cache shared/cache/track_v/truth <sections>`;
   - `scripts/split_bench.py ci|rank <files> --keys
     f1_tight_5ms,f1_tight_10ms,f1_tight_20ms,f1_tight_50ms,timing_p95_ms_tight`.
