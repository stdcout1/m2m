# Track V: vocal timing to 3 ms, or a proof that it cannot be done

Status: draft, results pending (2026-12-10). Lead's report. The detail is in three
companion files, and every number here is copied from them or from the result files they
name:

- `docs/tracks/V/truth.md`: sub-task truth (branch `track-v-truth`): the labeller, the
  synthetic set, real singing, the constructed benchmark, separation, RWC-P;
- `docs/tracks/V/detect.md`: sub-task detect (branch `track-v-detect`): the detectors, their
  calibration and the benches;
- `docs/tracks/V/reports/Vocal onset timing truth.md`: the literature and dataset survey (five
  notes files beside it in `docs/tracks/V/research_notes/`).

## 1. Answer

**Part 1, the truth: vocal truth known to 3 ms exists, but only by construction and only for a
named landmark.**

- **By construction it can be done.** `tier_b_vocal_construct` places real isolated singing
  (vocadito, CC BY 4.0) into Slakh backings by whole-sample shifts. Its truth is measured on the
  written vocal stem by a deterministic labeller, `m2m.vocal_ref`. That labeller recovers exact
  synthetic truth within 3 ms on 100 % of its tight notes dry (p99 1.46 ms), and within 3 ms on
  93 % in a room or with noise 20 dB down. On real singing, a tight note's time holds within
  3 ms on 97 % under inverted polarity, 93 % under noise 30 dB down and 99.6 % whichever
  annotation guides it.
- **What it cannot do, and why.** No truth of "the onset of a real sung note", taken apart from
  a written rule, can be known to 3 ms. This rests on three independent measurements, not on
  assertion:
  1. **The landmark moves by more than 3 ms.** On real singing, the candidate landmarks are
     several ms to hundreds of ms apart:
     - vowel onset after the first glottal cycle: +3 ms;
     - vowel onset after the first sound: +8 ms from silence, +40 ms after an unvoiced
       consonant;
     - choosing 6 or 15 dB instead of 10 dB: 5 to 8 ms after voiced consonants.

     Two implementations of the same 10 dB rule differ by more than 3 ms on a quarter of real
     notes.
  2. **People do not agree to 3 ms.**
     - vocadito's two annotators differ by 41 ms at p95. Their 74 % "agreement" within 1 ms is a
       shared starting point, not independent measurement.
     - The best published figure for sung boundaries is 8.7 ms mean deviation (NHSS, words).
     - Perceived beats of single sounds scatter with an SD of 14 to 36 ms per listener (Villing
       2010).
  3. **Recorded songs without stems cannot be re-measured.** RWC-P's AIST F0 is a 10 ms grid,
     so even perfect voicing decisions put only 60 % of onsets within 3 ms. Simulated on
     vocadito, an F0-derived truth reaches ±5 ms at best.
- **What to rank on.** The constructed set's tight notes, at a written landmark: the vowel
  onset, where the vowel band's voiced power first reaches 10 dB below its attack peak. That is
  the same status as Slakh's drum truth, which is MIDI plus a measured latency. RWC-P's
  F0-timed notes stay a realism check at 10 ms and above.

**Part 2, the charts:** [pending: the winner and its numbers on each truth].

## 2. What a vocal onset is (the definition, and why)

**The chart follows the vowel onset**, made operational as a relative-level criterion
(`m2m.vocal_ref` 0.2.0, `vowel_onset`):

- the vowel band, 400–3000 Hz, through causal filters;
- its voiced power, a centred mean over one local pitch period, measured on the voiced run's
  glottal cycles;
- the onset is where that power first reaches 10 dB below the attack peak (the first maximum
  of the rise);
- a note that changes pitch with no break in the voice is timed at the midpoint of its pitch
  move (`pitch_mid`).

**Why the vowel.** Rhythm in singing is carried by the vowel.

- Accompanists most often synchronise with the singer's vowel onset (Sundberg &
  Bauer-Huppmann 2007, J. Voice 21(3); abstract only).
- Choirs sing initial consonants ahead of the beat (Hauck 2020; abstract only).
- People tapping to looped speech anchor on vowel onsets, not syllable onsets or intensity
  peaks (Rathcke et al. 2019, 2021; full text).
- The perceptual centre of a syllable moves with the initial consonant. Against the syllable's
  first sound it lies at about 6 ms for /ba/, 47 ms for /pa/, 110 ms for /sa/ and 175–186 ms
  for /spa/ or /spla/ (Villing 2010 thesis; full text). That is near the vowel onset each time,
  and far from the first sound.

Citations and verification tags: the survey report, "Consonant, voice, vowel and beat".

**Why a relative level and not the first glottal cycle.** A vowel does not switch on.

- From the first glottal vibration to a steady vowel takes about 20 ms (high-speed video;
  PMC4930831).
- The perceived onset of a slow attack lies where the envelope crosses a level 7 to 15 dB
  below its maximum (Vos & Rasch 1981, via Villing 2010).
- So "the first cycle" is a different landmark, and the hardest one to measure:
  - REAPER, Praat and pYIN disagree with each other about the first cycle by about 3 ms (MAD);
  - pYIN is 11 ms early (truth.md 4.5).
- The 10 dB level rule gives nearly the same time on other cycle sets or with no cycles at all:
  median within 0.35 ms, MAD 0.25 to 1.2 ms.
- The vocal_proxy 0.1.0 truth (the first sample of a 25 to 80 ms ramp) showed the cost of the
  other choice: every level-based detector read 20 to 25 ms late against it (detect.md 5.2).

**How far apart the landmarks are on real singing** (vocadito, 2237 notes; truth.md 4.4;
median, with |·| p95 in brackets):

| from | to the 10 dB vowel onset, after silence | after an unvoiced consonant | after a voiced consonant |
|---|---|---|---|
| first glottal cycle (`voicing_start`) | +3.3 ms (17.0) | +3.0 ms (8.9) | +9.2 ms (53.2) |
| first sound (`sound_start`) | +7.9 ms (16.1) | +40.2 ms (127.9) | +33.5 ms (139.5) |
| steepest rise | −2.0 ms (20.1) | −2.6 ms (19.3) | +0.7 ms (44.0) |
| the 6 dB level | +0.5 ms (12.6) | 0.0 ms (9.0) | +6.2 ms (36.2) |

- **After a break in the voice** (silence, an unvoiced consonant) the vowel's power rises fast
  and every level from 6 to 15 dB agrees within 0.5 ms (median).
- **Through a voiced consonant, or legato,** the level decides the time.

So:

- the tight notes are those whose time a ±1 dB change of level moves by at most 3 ms (about
  35 to 40 % of real notes, under 10 % of legato ones);
- the other landmarks travel beside the truth (`landmarks.json`), so the benchmark can be
  rescored against them.

**Where a player taps** is a distribution, not a point. Taps to clicks come 22 to 27 ms early,
with an SD of 18 to 22 ms (Danielsen et al. 2019). Perceived beats of slow attacks lie 24 to
35 ms after the physical onset. No study measured either on sung syllables. A fixed per-part
offset between the vowel onset and the player's tap belongs to the game's judgement calibration,
not to the chart. An audition study could measure it for the human (section 9).

## 3. Truth sources, with measured precision and licence

| source | licence | how it is timed | measured precision | tight share | use |
|---|---|---|---|---|---|
| `vocal_syllables` (`m2m.synth_vocals` 0.2.0, synthetic) | own code | exact by construction: every glottal pulse, burst and noise gate starts at a chosen sample; causal filters; a room with h[0] = 1 | labeller against it, tight notes: dry 100 % within 3 ms (p99 1.46 ms); noise 30 dB down 98.1 %; noise 20 dB down 92.7 %; room 93.5 % | 232 of 383 dry | measuring the labeller (truth.md 3) |
| `tier_b_vocal_construct` 0.2.1 (vocadito phrases over Slakh test-split backings) | CC BY 4.0 (vocadito: Zenodo 5557945; Slakh2100-redux: Zenodo 4599666) | whole-sample shifts of real isolated singing; `m2m.vocal_ref` on the written stem | the placement is exact; the measurement is reproducible within 3 ms on 97 % (polarity), 93 % (noise 30 dB down), 99.6 % (either annotation as hint) of tight notes; the rule's own implementations differ by more than 3 ms on about 25 % of robust notes (truth.md 4.5) | 736 tight, 1661 loose (calibration 407, evaluation 329) | ranking vocals (sections 6 and 7) |
| vocadito's two note annotators | CC BY 4.0 | Tony estimates corrected by two trained musicians | against each other: identical on 74 %, p95 41 ms; against the labeller: 1.5 to 2.4 ms later, MAD 3 to 4 ms (robust notes) | no | which notes exist, not their time (truth.md 4.1, 4.2) |
| RWC-P `truth.rwc_f0` (AIST hand-adjusted F0) | CC BY-NC 4.0 | midpoint between the last unvoiced and the first voiced 10 ms frame | a 10 ms grid: uniform ±5 ms even if every voicing decision were right; the frame convention is undocumented. Simulated with pYIN on vocadito: debiased 30 % within 3 ms, MAD 5 ms (truth.md 7) | 36 % of vocal notes (after silence only) | a realism check at 10, 20 and 50 ms |
| `vocal_proxy` 0.1.0 (synthetic) | own code | the first sample of a 25 to 80 ms ramp | exact, but at a landmark no detector or listener uses | all | superseded for vocal timing |

Considered and not used (survey, "No dataset documents 3 ms"):

- **Applications or agreements needed** (the human's call):
  - Opencpop (Google Form);
  - M4Singer (an indemnity, signed for an employer);
  - MedleyDB (Zenodo request);
  - TONAS (request and email);
  - Kiritan (a contract with a destroy-after-use clause);
  - NHSS, OpenSinger.
- **Too large without approval:** GTSinger (58 GB), MUSDB18-HQ (22.7 GB).
- **Licence unclear:** MIR-1K, MUSDB18 (and its 7 s sample).
- **No truth of their own to 3 ms:** none of them documents onsets that well. Each would only
  carry over whatever an isolated vocal re-timed by `m2m.vocal_ref` gives.

## 4. Does a separated vocal stem keep onsets to 3 ms?

[pending: truth.md section 6, the labeller on separated against true vocal stems, per landmark]

## 5. Detectors and refiners

[pending: the variants (detect.md 3), calibration (detect.md 5), licences]

## 6. Results at 5, 10, 20 and 50 ms

[pending: the constructed set, evaluation group (true stems; separated, tempo detected),
RWC-P; bootstrap intervals over songs]

## 7. The winner by BENCHMARK.md's rules

[pending]

## 8. Proposed contract diffs

[pending]

## 9. Open questions and decisions for the human

[pending]

## 10. How to reproduce

[pending]
