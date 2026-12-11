# Track V, sub-task truth: vocal onset truth to 3 ms, or its measured limit

Branch `track-v-truth`. Labeller `m2m.vocal_ref` 0.2.0, synthesizer `m2m.synth_vocals` 0.2.0,
constructed benchmark `m2m.tier_b_vocal_construct` 0.3.0 (songs 0.2.1). Every number below is copied from a
result file named beside it, under `shared/cache/track_v/truth/` unless the path says
otherwise; `scripts/track_v/truth/report.py SECTION` prints the tables from those files.
Results of labeller 0.1.0 are kept in `shared/cache/track_v/truth/v0.1.0/` and are quoted only
where the change to 0.2.0 is the point.

## 1. Answer

**On synthetic singing, yes.** The truth is exact by construction (section 3), and the
labeller puts 100 % of the notes it calls robust within 3 ms of it on dry voices (p99
1.46 ms). Inside a room the figure is 93.5 %, and with white noise 20 dB down it is 92.7 %.

**On real singing, there is no outside reference at 3 ms.** vocadito's two annotators agree
within 3 ms on 75 % of matched notes, but 95th-percentile disagreement is 41 ms. The 75 % is
mostly shared values, not independent agreement (section 4.1). So the labeller's precision
on real voices is measured by consistency, not against a truth:

- **Hints:** the same note labelled from either annotator's hint gives the same time within
  3 ms on 99.6 % of robust notes.
- **Noise and room:** robust notes stay put under added noise and a simulated room.
- **Polarity:** robust notes stay put when the recording's polarity is inverted.
- **Independent methods:** REAPER, Praat and pYIN agree with the labeller (section 4.5).

**The definition is a bigger uncertainty than the measurement.** On real singing, the
landmarks one could call "the onset" sit several milliseconds apart (section 4.4). The
choice of level in the relative-level criterion moves the vowel onset by about as much as
3 ms. The chart landmark is therefore a named criterion (section 2), and the benchmark
carries the other landmarks beside it.

**Only robust notes are tight.** About 35 to 40 % of real notes qualify: their onset does not
depend on a 1 dB change of the level. Legato notes almost never qualify (4 to 9 %), because
nothing in the audio marks them to the millisecond.

**A constructed benchmark carries this truth into real mixes** (section 5). In
`tier_b_vocal_construct` 0.3.0, real sung phrases are moved by whole samples onto Slakh
backings, and the truth is measured on the written vocal stem. It has 40 songs and two vocal
sources: vocadito and VocalSet.

- Calibration group: 676 tight and 1393 loose notes.
- Evaluation group: 568 tight and 1303 loose notes.

**Separation keeps 78.3 % of tight onsets within 3 ms** (section 6; BS-RoFormer SW, the 20
evaluation songs). The two vocal sources differ:

- batch 1 (vocadito): 86.6 %;
- batch 2 (VocalSet): 66.7 %.

Separation adds no bias (median 0.09 ms), but it adds outliers, mostly where the vocal is
quiet against the backing at the note. The labeller's robust flag on the separated stem needs
no truth. It keeps 80 % of tight notes, and 89.0 % of those are within 3 ms (94.1 % within
5 ms). Calibrating a level threshold for this remains open (section 12).

**RWC-P's F0-timed truth is good to about ±5 ms, not 3 ms** (section 7). Refining it on a
separated stem would reach about 78 % within 3 ms on the notes it can pair. That is not tight
truth either.

## 2. Definitions (the chart landmark is a criterion)

`m2m.vocal_ref`'s module docstring documents every method and parameter. In brief, for each
note, with sample indices of the recording:

| landmark | definition |
|---|---|
| `vowel_onset` (chart) | the vowel band's (400–3000 Hz) voiced power first reaches 10 dB below the attack peak; the power is a centred moving mean over one local pitch period, on the voiced run's glottal cycles |
| `voicing_start` | first glottal cycle of the note's voiced run after a break in the voice; none when the voice runs on from the previous note |
| `sound_start` | first sample 10 dB over the floor after the last 10 ms of quiet (consonants included) |
| `steepest` | steepest rise of the same power curve, over one period |
| `attack_peak` | first local maximum within 6 dB of the window maximum, not exceeded in the next 25 ms |
| `pitch_start/mid/end` | 10, 50 and 90 % of a logistic pitch move fitted to per-period pitch |
| `criteria` | first cycle, steepest, and the 6, 10 and 15 dB levels |
| `chart_time` | `vowel_onset`; else `pitch_mid` when the pitch moves by 50 cents or more; else none |

**Why a relative level.** Vos and Rasch (1981, Perception & Psychophysics 29) put the
perceived onset of tones with slow attacks at 7 to 15 dB below the maximum (literature, not
re-measured here). 10 dB is the middle of that range. Section 3.3 gives how far the truth
moves at 6, 8, 12 and 15 dB.

**`robust`.** All four conditions must hold:

- a ±1 dB change of the level moves the onset by at most 3 ms;
- the power does not fall back under the level before the peak;
- the rise passes the level by 3 dB or starts at a voicing break;
- after a break, the period before the first cycle holds no band power near the level (no
  missed cycle).

**Contexts** come from the audio:

- `silence`: voicing from quiet;
- `unvoiced`: sound precedes the voicing by more than 8 ms;
- `voiced_consonant`: the cycles' spectral balance rises 6 dB into the vowel;
- `legato`: none of these.

On synth the contexts are the synthesizer's own consonant classes.

## 3. Synthetic singing (`vocal_syllables`, truth exact by construction)

### 3.1 Construction

`m2m.synth_vocals` 0.2.0 adds the set `vocal_syllables`. The six `vocal_proxy` cases still
rebuild byte for byte. The synthesizer's docstring explains why the truth is exact:

- every part of the voice starts at a sample index chosen before synthesis: Rosenberg
  glottal pulses with abrupt closures at integer samples, noise bursts and aspiration
  gated by envelopes that are zero before their start, and causal filters only;
- the room is a causal impulse response with h[0] = 1.

The level-criterion truth is the labeller's own level rule applied to the clean voiced
component (no consonant noise, no room) on the true glottal closures. The truth is the
criterion itself; only the measurement is under test.

There are 12 cases (`SYL_CASES`: a low and a high voice at six tempi) and 383 notes, with
consonant classes as onset contexts:

- after silence or a breath (`initial`) or inside a phrase (`internal`);
- vowel, unvoiced stop, voiced stop, fricative, nasal, approximant, or legato.

Breaths fall between phrases.

### 3.2 Precision

Tight notes' chart time against the truth (`precision.summary.json`), all 12 cases:

| condition | tight of 383 | n | median | \|median\| | p95 | p99 | ≤1 ms % | ≤2 ms % | ≤3 ms % | ≤5 ms % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| dry | 232 | 232 | 0.00 | 0.11 | 1.00 | 1.46 | 96.1 | 99.6 | 100.0 | 100.0 |
| room | 200 | 200 | -0.02 | 0.47 | 4.36 | 17.52 | 76.0 | 90.5 | 93.5 | 96.5 |
| noise40 | 224 | 224 | 0.00 | 0.12 | 0.99 | 3.43 | 95.1 | 98.2 | 98.7 | 99.6 |
| noise30 | 209 | 209 | 0.02 | 0.14 | 1.24 | 4.28 | 92.8 | 98.1 | 98.1 | 99.0 |
| noise20 | 205 | 205 | 0.07 | 0.27 | 4.51 | 10.90 | 77.6 | 88.8 | 92.7 | 95.6 |

Dry, by context (initial = after silence or a breath, internal = inside a phrase):

| context | notes | tight % | tight ≤3 ms % | vowel_onset ≤3 ms % | voicing_start ≤3 ms % | sound_start ≤3 ms % | steepest ≤3 ms % |
|---|---:|---:|---:|---:|---:|---:|---:|
| initial:approximant | 11 | 72.7 | 100.0 | 100.0 (11) | 100.0 (11) | 100.0 (11) | 90.9 (11) |
| initial:fricative | 9 | 88.9 | 100.0 | 100.0 (9) | 100.0 (9) | 44.4 (9) | 100.0 (9) |
| initial:nasal | 8 | 87.5 | 100.0 | 87.5 (8) | 87.5 (8) | 100.0 (8) | 75.0 (8) |
| initial:unvoiced_stop | 17 | 88.2 | 100.0 | 100.0 (17) | 82.3 (17) | 94.1 (17) | 94.1 (17) |
| initial:voiced_stop | 15 | 66.7 | 100.0 | 86.7 (15) | 73.3 (15) | 86.7 (15) | 80.0 (15) |
| initial:vowel | 27 | 74.1 | 100.0 | 100.0 (27) | 88.9 (27) | 59.3 (27) | 88.9 (27) |
| internal:approximant | 46 | 30.4 | 100.0 | 96.8 (31) |  |  | 87.0 (46) |
| internal:fricative | 59 | 94.9 | 100.0 | 98.3 (59) | 98.3 (59) |  | 96.6 (59) |
| internal:legato | 84 | 7.1 | 100.0 | 96.0 (25) |  |  | 78.6 (84) |
| internal:nasal | 45 | 71.1 | 100.0 | 100.0 (41) |  |  | 93.3 (45) |
| internal:unvoiced_stop | 38 | 97.4 | 100.0 | 100.0 (38) | 86.8 (38) | 97.4 (38) | 89.5 (38) |
| internal:voiced_stop | 24 | 79.2 | 100.0 | 95.8 (24) | 77.8 (9) |  | 70.8 (24) |

**At the other polarity** (`synth/precision_invert.summary.json`), the same recordings
multiplied by −1:

| condition | tight of 383 | n | median | \|median\| | p95 | p99 | ≤1 ms % | ≤2 ms % | ≤3 ms % | ≤5 ms % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| dry_invert | 233 | 233 | 0.00 | 0.14 | 1.00 | 1.46 | 96.1 | 99.6 | 100.0 | 100.0 |
| room_invert | 192 | 192 | -0.01 | 0.45 | 4.56 | 19.28 | 74.0 | 88.5 | 92.2 | 96.4 |

Paired note by note against the original polarity, on notes robust at both:

- dry: 231 notes, every one within 1 ms, p95 0.11 ms;
- room: 191 notes, 97.4 % within 1 ms.

The two rows files are `precision.rows.json` and `precision_invert.rows.json`.

**Reading the tables.**

- Dry and up to noise at −30 dB, the tight set is within 3 ms on 98 to 100 % of notes.
- At −20 dB noise, or in a room, 7 % of tight notes are off by more than 3 ms. The room
  has RT60 0.3 to 0.9 s and a direct-to-reverberant ratio of 4 to 12 dB
  (`synth_vocals.SYL_VARIANTS`).
- In the room, 11 of the 13 failures are inside phrases (11 of 133 tight internal notes,
  2 of 67 initial ones). There, an earlier note's reverberant tail fills the valley the
  level is measured from.
- Contexts with a low tight share are the ones whose onset has no sharp rise in the vowel
  band: internal approximants (30 %) and legato notes (7 %).
- `sound_start` misses after fricatives and vowels from silence (44 to 59 % within 3 ms).
  The fricative's or breath's onset is gradual, and the synth's truth is the first
  non-zero sample, which no detector can see.

### 3.3 How far the truth moves with each parameter

Source: `synth/params.summary.json`, all 12 cases. The truth is recomputed with one
parameter changed, on notes whose default truth is a vowel onset (305 notes); the "truth
move" is the new truth minus the default's. The last column is the labeller (dry, same
parameter) against that truth.

| setting | truth move median ms | \|move\| median | \|move\| p95 | labeller tight ≤3 ms % |
|---|---:|---:|---:|---:|
| level6 | 2.68 | 2.68 | 16.03 | 100.0 |
| level8 | 1.09 | 1.09 | 8.47 | 100.0 |
| level12 | -0.79 | 0.82 | 7.14 | 99.6 |
| level15 | -1.61 | 1.95 | 36.47 | 99.0 |
| band300_3000 | -0.04 | 0.14 | 6.44 | 100.0 |
| band500_2500 | 0.04 | 0.14 | 6.80 | 100.0 |
| band200_4000 | -0.14 | 0.29 | 15.77 | 100.0 |
| band400_5000 | -0.04 | 0.04 | 0.74 | 99.6 |
| peak_window_max | 0.00 | 0.00 | 0.24 | 100.0 |
| peak_prom3 | 0.00 | 0.00 | 0.00 | 100.0 |
| peak_prom10 | 0.00 | 0.00 | 0.00 | 100.0 |
| peak_look15 | 0.00 | 0.00 | 0.02 | 100.0 |
| peak_look40 | 0.00 | 0.00 | 0.00 | 100.0 |
| peak_after30 | 0.00 | 0.00 | 0.00 | 100.0 |
| peak_after60 | 0.00 | 0.00 | 0.00 | 100.0 |

**Level.** Over the 7 to 15 dB range the literature allows, the truth moves by 1 to 2 ms
(median), and by up to 36 ms on the notes whose attack has a shoulder (p95). 10 dB is the
middle of the range. The level is a definition, not a measurement error: the labeller
follows whichever level is chosen, within 3 ms on 99 % or more of tight notes.

**Band.** Bands from 300–2500 to 400–5000 Hz move the median by 0.3 ms or less. A band
reaching down to 200 Hz takes in the voice bar of voiced stops and nasal murmur, so its p95
is 16 ms. 400–3000 Hz is kept.

**Peak rule.** It hardly matters: the first maximum and the window maximum differ by at
most 0.25 ms (p95).

## 4. Real singing

Sources, each licence read on its own page before use:

- **vocadito** (Bittner et al. 2021): 40 tracks, 29 singers, CC BY 4.0, Zenodo 5557945.
  Notes from two annotators. Raw data in `shared/datasets/vocadito_raw/`; checksums in
  `vocadito.md5.txt`.
- **VocalSet** (Wilkins et al. 2018): CC BY 4.0, Zenodo 1442513, `VocalSet11.zip`. Raw data
  in `shared/datasets/vocalset_raw/`; checksums in `vocalset.md5.txt`.

The lead ruled out MUSDB18 and MIR-1K.

### 4.1 The two vocadito annotators

Source: `vocadito/clean.summary.json` (`annotators`). Notes are matched one to one, closest
first, within 100 ms; neither annotator is treated as the reference.

- A1 has 2237 notes and A2 has 1876; 1716 pairs match.
- Onset F at 50 ms is 0.80 (one-to-one matching, closest first; `vocadito_eval.py`).
  The lead quoted about 0.64. I have not traced the difference; it may be another matching
  rule or tolerance.

A1 minus A2 on the matched pairs, by context (the labeller's context of A1's note):

| context | n | median ms | MAD | \|·\| p95 | ≤1 % | ≤3 % | ≤5 % | ≤10 % | ≤20 % | ≤50 % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| all | 1716 | 0.00 | 0.00 | 40.63 | 73.9 | 74.9 | 76.2 | 81.3 | 89.2 | 96.5 |
| silence | 271 | 0.00 | 0.00 | 20.32 | 81.5 | 81.9 | 81.9 | 87.5 | 94.8 | 98.2 |
| unvoiced | 478 | 0.00 | 0.00 | 32.20 | 77.0 | 78.5 | 79.5 | 84.7 | 92.0 | 96.9 |
| voiced_consonant | 606 | 0.00 | 0.00 | 41.35 | 73.4 | 73.9 | 75.1 | 79.9 | 87.5 | 96.4 |
| legato | 357 | 0.00 | 0.00 | 49.45 | 65.5 | 67.5 | 70.0 | 75.6 | 84.6 | 95.2 |

The annotators gave the identical time for 74 % of the pairs (within 1 ms), and only 1 %
more fall between 1 and 3 ms. That is a shared starting point, not two independent
measurements that agree. Where they differ, they differ by tens of milliseconds: p95 is
41 ms, and 49 ms for legato.

**Conclusion:** human note annotations are no reference at 3 ms. They decide which notes
exist and roughly where; the audio decides the time.

### 4.2 The labeller against each annotator

Source: `vocadito/clean.summary.json`. Every note is labelled twice, once from A1's notes
as hints and once from A2's.

Robust share:

| context | A1 notes | A1 robust % | A2 notes | A2 robust % |
|---|---:|---:|---:|---:|
| all | 2237 | 32.6 | 1876 | 38.7 |
| silence | 327 | 53.8 | 285 | 59.0 |
| unvoiced | 521 | 41.6 | 509 | 41.3 |
| voiced_consonant | 676 | 44.7 | 731 | 42.4 |
| legato | 695 | 5.0 | 351 | 10.8 |

Annotator minus the robust chart time (positive: the annotator marks later):

| annotator, context | n | median ms | MAD | \|·\| p95 | ≤1 % | ≤3 % | ≤5 % | ≤10 % | ≤20 % | ≤50 % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A1, all | 730 | 2.38 | 3.05 | 24.09 | 13.4 | 38.2 | 62.3 | 89.3 | 94.2 | 98.0 |
| A1, silence | 176 | 2.68 | 2.82 | 10.10 | 15.3 | 39.2 | 65.9 | 94.3 | 98.9 | 100.0 |
| A1, unvoiced | 217 | 2.45 | 2.77 | 11.28 | 14.3 | 37.8 | 64.5 | 91.2 | 97.7 | 100.0 |
| A1, voiced_consonant | 302 | 1.85 | 3.19 | 49.21 | 12.6 | 39.4 | 60.9 | 85.4 | 89.7 | 95.0 |
| A1, legato | 35 | 3.99 | 2.45 | 29.46 | 5.7 | 25.7 | 42.9 | 85.7 | 88.6 | 100.0 |
| A2, all | 726 | 1.50 | 3.91 | 37.49 | 11.8 | 34.6 | 55.8 | 81.8 | 90.6 | 96.7 |
| A2, silence | 168 | 1.81 | 3.65 | 23.93 | 13.1 | 34.5 | 57.7 | 85.1 | 94.6 | 97.6 |
| A2, unvoiced | 210 | 0.93 | 3.81 | 20.82 | 13.3 | 34.3 | 59.1 | 84.8 | 93.8 | 98.1 |
| A2, voiced_consonant | 310 | 1.28 | 3.91 | 49.02 | 11.3 | 36.4 | 54.5 | 79.0 | 87.4 | 95.2 |
| A2, legato | 38 | 3.32 | 4.26 | 35.67 | 2.6 | 21.1 | 39.5 | 73.7 | 81.6 | 97.4 |

On robust notes, both annotators mark 1.5 to 2.4 ms after the 10 dB vowel onset (median),
with a MAD of 3 to 4 ms. Most of that spread is the annotators':

- the labeller's time does not depend on which annotation hints it (4.3);
- it is stable under noise and polarity (4.6);
- on synthetic voices it is within 1 ms of the truth for 96 % of tight notes (3.2).

### 4.3 Does the hint matter?

Source: `vocadito/clean.summary.json` (`hint_A1_minus_hint_A2_robust`). The same note
labelled from A1's hint and from A2's, robust under both: 673 notes, 99.6 % within 3 ms,
p95 0.04 ms. The worst context, unvoiced, is still 99.5 %. The annotation picks the note;
the time does not depend on it.

### 4.4 How far apart the landmarks are on real singing

Source: `vocadito/clean.summary.json` (`landmark_distance`), A1 hints, all labelled notes,
in ms:

| pair | context | n | median | MAD | \|·\| p95 | ≤3 % | ≤5 % |
|---|---|---:|---:|---:|---:|---:|---:|
| vowel onset − voicing start | silence | 327 | 3.33 | 1.20 | 17.01 | 41.9 | 74.0 |
| | unvoiced | 521 | 3.02 | 1.00 | 8.89 | 49.7 | 83.3 |
| | voiced consonant | 256 | 9.21 | 6.13 | 53.18 | 18.4 | 32.0 |
| vowel onset − steepest rise | silence | 327 | −2.00 | 2.22 | 20.08 | 54.4 | 70.3 |
| | unvoiced | 521 | −2.61 | 2.61 | 19.25 | 50.5 | 65.6 |
| | voiced consonant | 595 | 0.68 | 3.76 | 44.04 | 43.0 | 57.6 |
| | legato | 124 | −1.68 | 2.71 | 43.44 | 47.6 | 62.1 |
| vowel onset − sound start | silence | 149 | 7.94 | 2.13 | 16.14 | 5.4 | 18.8 |
| | unvoiced | 475 | 40.16 | 20.18 | 127.86 | 0.0 | 0.0 |
| | voiced consonant | 162 | 33.49 | 17.40 | 139.46 | 0.6 | 2.5 |
| 6 dB level − 10 dB level | silence | 327 | 0.52 | 0.52 | 12.58 | 73.4 | 82.6 |
| | unvoiced | 521 | 0.00 | 0.00 | 9.03 | 82.3 | 88.7 |
| | voiced consonant | 595 | 6.24 | 3.99 | 36.19 | 26.7 | 43.0 |
| | legato | 124 | 6.51 | 3.50 | 42.05 | 14.5 | 37.1 |
| 15 dB level − 10 dB level | silence | 327 | 0.00 | 0.00 | 7.13 | 87.8 | 93.9 |
| | unvoiced | 521 | 0.00 | 0.00 | 3.38 | 92.9 | 97.7 |
| | voiced consonant | 490 | −4.71 | 3.64 | 40.52 | 35.1 | 51.0 |
| | legato | 49 | −8.41 | 5.69 | 59.26 | 16.3 | 34.7 |

**After a break in the voice** (silence, unvoiced consonant):

- The vowel reaches −10 dB about 3 ms after its first glottal cycle.
- The level hardly matters: the 6, 10 and 15 dB levels agree within 0.5 ms (median), since
  the first cycle is already within 6 dB of the peak on most notes.
- The steepest rise comes 2 to 2.6 ms after the 10 dB point.
- The sound starts 8 ms earlier after silence (breath, glottal noise) and 40 ms earlier
  after an unvoiced consonant.

**Through a voiced consonant or legato:**

- The vowel's level rises slowly, so the criterion decides the time. 6 dB is 6 ms later
  than 10 dB, and 15 dB is 5 to 8 ms earlier.
- That is why a voiced consonant's robust share stays at 45 % and legato's at 5 to 10 %:
  `robust` requires that ±1 dB moves the time by 3 ms or less.

For a chart, "the onset" of such a note is not defined to 3 ms by the audio alone.

### 4.5 Independent methods

Source: `methods/methods.summary.json` (`scripts/track_v/truth/methods_eval.py`, run in the
vocal_ref env; its docstring defines each method). Method minus labeller, on notes the
labeller calls robust (A1 hints):

| landmark | method | n | median ms | MAD | ≤3 % | ≤10 % |
|---|---|---:|---:|---:|---:|---:|
| voicing start | REAPER glottal closures | 384 | +1.66 | 3.15 | 41.2 | 85.7 |
| voicing start | Praat periodic cross-correlation | 522 | −2.48 | 3.52 | 43.1 | 87.6 |
| voicing start | pYIN first voiced frame (5 ms hop, 46 ms frames) | 512 | −11.34 | 4.17 | 10.9 | 39.3 |
| vowel onset | same level rule on REAPER's cycles | 700 | +0.34 | 1.16 | 72.6 | 87.9 |
| vowel onset | same level rule on a frame envelope, no cycles | 725 | −0.06 | 0.25 | 76.4 | 91.9 |

**Voicing start.** The three detectors of the first glottal cycle disagree with the
labeller, and with each other, by about 3 ms (MAD), in both directions. pYIN calls voicing
11 ms early, an effect of its long frames. On real voices "the first glottal cycle" is not
a sharper landmark than the level criterion; it is the landmark that depends most on the
method.

**Vowel onset.** The 10 dB level rule gives nearly the same time on other cycle sets or
with no cycles at all: median within 0.35 ms, MAD 0.25 to 1.2 ms. A quarter of notes
still differ by more than 3 ms. The `robust` flags are computed on the labeller's own
curve, so some of those notes would not be robust on the other curves.

### 4.6 Recording conditions

Chart time under each condition minus the clean recording's, on notes robust when clean
(`vocadito/<condition>.summary.json`, A1 hints). Noise is white, at the SNR named, re the
track's loudest half; the room is synthetic, RT60 0.6 s, DRR 8 dB, on top of the
recording's own room.

| condition | n | ≤1 % | ≤3 % | ≤5 % | \|·\| p95 ms | still robust % |
|---|---:|---:|---:|---:|---:|---:|
| inverted polarity | 729 | 94.4 | 96.8 | 98.2 | 1.22 | 97.3 |
| noise 30 dB | 730 | 87.7 | 93.0 | 96.3 | 3.79 | 94.0 |
| noise 20 dB | 730 | 80.0 | 88.5 | 94.2 | 6.08 | 91.0 |
| room | 725 | 63.2 | 78.2 | 85.7 | 33.02 | 72.7 |

At labeller 0.1.0, inverting the polarity kept only 80 % within 3 ms
(`v0.1.0/vocadito/invert.*`). That is why 0.2.0 has the period envelope and the "later"
rule. The constructed set also requires a tight note to agree within 1 ms at both
polarities. Reverberation is the labeller's weak point: a recording with a strong room
gives few tight notes.

### 4.7 Parameter sensitivity on real singing

Chart time with one parameter changed minus the default's, robust notes
(`vocadito/p_<setting>.summary.json`):

| setting | ≤1 % | ≤3 % | \|·\| p95 ms | still robust % |
|---|---:|---:|---:|---:|
| band 300–3000 Hz | 85.1 | 95.3 | 2.82 | 86.6 |
| band 500–2500 Hz | 87.0 | 96.6 | 2.45 | 88.9 |
| band 200–4000 Hz | 66.0 | 84.5 | 12.46 | 76.0 |
| per-cycle curve (0.1.0) | 86.7 | 99.0 | 1.82 | 90.3 |
| rising crossings only (no polarity rule) | 86.9 | 94.7 | 3.08 | 98.1 |
| peak: window maximum | 98.2 | 99.6 | 0.23 | 99.0 |

The level's effect (6 and 15 dB against 10) is in 4.4 (`criteria`).

### 4.8 Notes without annotations (VocalSet)

Source: `segment/vocadito.summary.json`. Notes are segmented from pYIN F0 and band power
(`m2m.tier_b_vocal_segment`) and checked on vocadito against its annotators:

- onset F at 50 ms: 0.75 against A1 and 0.71 against A2 (A1 against A2: 0.81);
- robust share: 34 %, as with annotation hints;
- 97.3 % of robust segmented notes have an annotation within 50 ms of their chart time;
- the same note from a segmented and from an annotated hint, both robust (606 notes):
  98.8 % within 3 ms;
- 80 notes whose chart time repeated the previous note's were dropped.

**VocalSet.** The same segmentation was run on all 60 straight song excerpts (20 singers ×
"Caro mio ben", "Dona nobis pacem", "Row, row, row your boat"). The hints are committed as
`src/m2m/tier_b_vocal_construct.vocalset_notes.json`: 19 to 97 notes per excerpt, from pYIN F0
in `shared/cache/track_v/truth/f0/`. In the built batch (section 5.2), 33 % of notes are
tight (508 of 1543), against 31 % for vocadito (736 of 2397), so VocalSet is usable. A note's boundary is one of:

- run: a voiced run starts;
- step: the pitch steps by 70 cents or more inside a run;
- dip: the level dips by 8 dB or more inside a run.

Tight notes start mostly at runs (309 of 508) and at steps (175). Few start at dips (24).

## 5. The constructed benchmark `tier_b_vocal_construct`

Module `m2m.tier_b_vocal_construct`. Its docstring has the full method. The manifest is
`src/m2m/tier_b_vocal_construct.manifest.json`, committed, with no audio. Statistics below
are from the 0.3.0 build, `shared/cache/track_v/truth/build_0.3.0`, which is also the shared
copy `shared/datasets/tier_b_vocal_construct`.

### 5.1 Construction

- **Songs.** 20 songs of 60 s. Each is a Slakh2100-redux test-split excerpt from
  `tier_b_slakh_test_split`, with its stems and truth unchanged, plus a lead vocal made of
  vocadito phrases.
- **Phrases.** A phrase is moved by a whole number of samples and nothing else: no
  stretching, no resampling. Its first note's chart time lands on a beat of the backing.
- **Gain.** One gain per song, uniform in −6 to +2 dB vocal-to-backing (RMS over the vocal's
  active 30 ms blocks). The range spans what is reported for commercial mixes: Knoll &
  Siedenburg 2022; JASA Express Letters 3(4) 043201, 2023. Both were read in abstracts
  only, so they are unverified in detail.
- **Batch 2 (VocalSet).** 20 more songs (`*_vs`), built the same way from VocalSet's
  straight song excerpts. Batch 2 is used because vocadito has only 29 singers.
  - VocalSet has 20 singers and is licensed CC BY 4.0 (Zenodo 1442513).
  - Note hints come from the segmentation of section 4.8, since VocalSet has no note
    annotations.
  - Backings: the 12 test-split backings batch 1 left unused, alternating groups, then 8 of
    batch 1's backings. A reused backing stays in its own group, so neither group hears the
    other's backings.
  - Phrases were planned with labeller 0.2.0. A phrase's first chart time lies 0 ms from its
    beat (median); 96 % are within 5 ms.
- **Groups.** Singers are split by a seeded shuffle; a song uses one group's phrases only.
  - Calibration: 14 vocadito singers and 9 VocalSet singers (4 female, 5 male), 20 songs.
  - Evaluation: 15 vocadito singers and 11 VocalSet singers (5 female, 6 male), 20 songs.
  - The two datasets' singer ids are disjoint by construction (`S<n>` and `VS-F<n>`/`VS-M<n>`).
    Whether one person sang in both datasets cannot be checked from either (unverified).
- **Layout.** As `tier_b_slakh_test_split`, plus a `voice` variant (the vocal alone),
  `landmarks.json` per song (every landmark of every vocal note, its context, robustness,
  annotator times and `polarity_ms`), and `case.json`.
- **Rebuilds.** The set rebuilds byte for byte from the manifest and the sources.
  - The 0.2.x audio is identical to 0.1.0's: 0 of 160 FLAC files differ.
  - Adding batch 2 left every batch-1 file unchanged: 0 of 240 files differ between the 0.2.1
    and 0.3.0 builds; only `index.json` changes.
- **Truth sources.**
  - `truth.vocal_ref` (tight, `timing_confidence` 0.9): both annotators have the note
    (VocalSet: a segmented note), its chart time is robust, and labelling the stem at the
    inverted polarity moves it by at most 1 ms.
  - `truth.vocal_ref_loose` (0.5, in `splitmetrics.LOOSE_SOURCES`): every other note.

### 5.2 Notes, by group, source and context

Tight notes are split by onset context; loose notes are counted in total:

| batch | group | songs | singing s | tight | after silence | unvoiced | voiced cons. | legato | loose |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 (vocadito) | calibration | 10 | 414 | 407 | 70 | 113 | 201 | 23 | 836 |
| 1 (vocadito) | evaluation | 10 | 338 | 329 | 98 | 95 | 112 | 24 | 825 |
| 2 (VocalSet) | calibration | 10 | 500 | 269 | 66 | 26 | 154 | 23 | 557 |
| 2 (VocalSet) | evaluation | 10 | 487 | 239 | 53 | 49 | 109 | 28 | 478 |
| all | calibration | 20 | 914 | 676 | | | | | 1393 |
| all | evaluation | 20 | 825 | 568 | | | | | 1303 |

- **Tight notes per batch-2 song:** 15 to 44, at or above the floor of 15 that the lead set
  for keeping a song. So all 20 songs are built.
- **Why VocalSet gives fewer tight notes per second of singing.** Its excerpts are slow and
  sung straight, so more of their notes are legato and pitch steps.
- **Gains drawn.**
  - Batch 1: calibration −5.94 to +1.35 dB, evaluation −5.46 to +0.81 dB.
  - Batch 2: calibration −5.44 to −0.46 dB, evaluation −5.94 to +1.99 dB.
- **The polarity rule** removed 19 of 755 robust notes in batch 1 and 10 of 518 in batch 2.
- Phrase placement was planned with labeller 0.1.0. Re-measured at 0.2.0, a phrase's first
  chart time lies 0.7 ms from its beat (median); 90 % are within 5 ms (`case.json`
  `placement_check_samples`). This affects only how musical the song is, not the truth,
  which is measured on the written stem.

### 5.3 Versions

| version | change |
|---|---|
| 0.1.0 | first build, labeller 0.1.0 |
| 0.2.0 | labeller 0.2.0; per-song files carry `SONG_VERSION`, so adding songs leaves them unchanged |
| 0.2.1 | the polarity rule for tight notes |
| 0.3.0 | batch 2 (VocalSet): 20 songs added; batch-1 files unchanged |

`shared/datasets/tier_b_vocal_construct` is the 0.3.0 build. The 0.1.0 copy it replaced is
kept in `shared/cache/track_v/truth/build_0.1.0_shared_copy`.

## 6. Does separation keep vocal onsets to 3 ms?

**No, not for all tight notes.** Over the 20 evaluation songs, separation moves 21.7 % of
tight onsets by more than 3 ms:

- batch 1 (vocadito): 13.4 %;
- batch 2 (VocalSet): 33.3 %.

The labeller flags most of those itself, from the separated stem alone. The notes it keeps
are within 3 ms on 89.0 %.

### 6.1 Setup

- **Separation.** The pipeline's `split` profile, unchanged. Its separator is BS-RoFormer SW
  (`bs_roformer_sw`, a mask-based, discriminative model; licence `unverified` in its backend).
  It was run as `scripts/split_bench.py run --profile split --dataset
  shared/datasets/tier_b_vocal_construct --cases <songs> --variant <variant>`, with work dir
  `shared/cache/track_v/truth/split_work`. The split metrics are in `shared/results/SPLIT/`:
  - batch 1, evaluation: `split_vocal_construct_eval/20261211T010402Z_5c2327c.split.json`;
  - batch 2, evaluation: `split_vocal_construct_vs_eval/20261211T042235Z_4235ab5.split.json`.
- **Songs.**
  - Batch 1: all 10 evaluation songs are separated, and 5 of the 10 calibration songs. Two
    calibration songs were done before the evaluation songs were prioritised; three came
    from `split_vocal_construct_cal`, which was stopped between songs to give the separator
    to batch 2.
  - Batch 2 (VocalSet): all 10 evaluation songs are separated, on the 0.3.0 shared copy.
  - The remaining calibration songs were skipped on the lead's instruction, so that the
    detect sub-agent's final benches run sooner. Choosing the `var_db` threshold is therefore
    an open item (section 12).
- **Cost.** The lead measured about 34 min per song while the load average was about 33.
- **Measurement** (`scripts/track_v/truth/separation_eval.py`, output
  `separation/separation.rows.json` and `.summary.json`).
  - `m2m.vocal_ref` 0.2.0 labels the separated vocal stem and the true one
    (`stems/vocals.flac` of the 0.3.0 build) from the same hints.
  - The audio of the 0.3.0 build is identical to the copies that were separated (section 5.3).
  - The true-stem labels equal `landmarks.json` exactly; the script asserts this.
  - The tables give separated minus true, in ms.
  - "Missing" counts notes the true stem times and the separated one does not.
- **Tables:** `scripts/track_v/truth/report.py separation`.

### 6.2 Evaluation group, batch 1 (vocadito, 10 songs)

Chart time (the vowel onset for tight notes):

| notes | n | missing | median ms | MAD | \|·\| p95 | \|·\| p99 | >1 ms % | >3 ms % | >5 ms % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| tight | 329 | 0 | 0.09 | 0.41 | 9.8 | 28.4 | 29.8 | 13.4 | 8.2 |
| tight, robust on the separated stem | 284 | 0 | 0.07 | 0.32 | 3.3 | 12.1 | 21.5 | 5.6 | 2.8 |
| tight, not robust on the separated stem | 45 | 0 | 1.93 | 2.83 | 30.0 | 34.6 | 82.2 | 62.2 | 42.2 |
| loose | 825 | 122 | 0.00 | 3.97 | 92.2 | 159.8 | 70.7 | 55.9 | 45.4 |
| robust on both stems (any source) | 313 | 0 | 0.07 | 0.32 | 3.5 | 15.8 | 22.7 | 7.0 | 3.5 |
| robust on the separated stem (any source) | 406 | 1 | 0.05 | 0.54 | 25.5 | 76.0 | 35.1 | 20.5 | 14.8 |
| of which after silence or unvoiced sound | 196 | 0 | 0.01 | 0.53 | 18.0 | 46.4 | 34.7 | 19.4 | 12.2 |

- **No bias.** The median is under 0.1 ms. Separation adds no measurable bias to the vowel
  onset; it adds outliers.
- **Robustness survives separation.** 86.3 % of tight notes are still robust on the separated
  stem. The labeller's robust flag on the separated stem needs no truth, and it is a good
  self-check:
  - the 13.7 % of tight notes it rejects carry most of the error (62 % beyond 3 ms);
  - the notes it keeps are within 3 ms on 94.4 %.
- **Missing.** No tight note is lost. 15 % of loose notes are (122 of 825), mostly legato
  notes whose level never clears the criterion on the separated stem.

Tight notes, by landmark (separated minus true for each landmark):

| landmark | n | missing | median ms | MAD | \|·\| p95 | \|·\| p99 | >1 ms % | >3 ms % | >5 ms % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| vowel onset | 329 | 0 | 0.09 | 0.41 | 9.8 | 28.4 | 29.8 | 13.4 | 8.2 |
| voicing start (ZFF) | 242 | 24 | −0.22 | 3.12 | 34.4 | 69.7 | 66.1 | 50.5 | 35.8 |
| sound start | 144 | 19 | −5.06 | 8.34 | 122.1 | 171.8 | 80.0 | 72.0 | 64.0 |
| steepest rise | 329 | 0 | −0.11 | 1.66 | 22.5 | 37.0 | 59.0 | 38.6 | 24.0 |

The vowel onset is by far the landmark separation moves least. This is a second reason, after
section 4, to chart it rather than voicing or sound start:

- the separator's residue of the backing triggers the voicing detector;
- it masks soft consonants, or invents them.

Tight notes, by the onset context on the true stem:

| context | n | median ms | MAD | \|·\| p95 | >1 ms % | >3 ms % | >5 ms % |
|---|---:|---:|---:|---:|---:|---:|---:|
| after silence | 98 | 0.06 | 0.45 | 10.2 | 35.7 | 14.3 | 8.2 |
| after an unvoiced consonant | 95 | 0.09 | 0.54 | 14.3 | 32.6 | 17.9 | 11.6 |
| after a voiced consonant | 112 | 0.17 | 0.31 | 5.3 | 19.6 | 9.8 | 5.4 |
| legato | 24 | −0.57 | 1.00 | 8.3 | 41.7 | 8.3 | 8.3 |

Per song, the share of tight notes beyond 3 ms ranges from 3.6 % (Track01913) to 37.5 %
(Track02079). The per-song table is in `report.py separation`.

### 6.3 Evaluation group, batch 2 (VocalSet, 10 songs)

| notes | n | missing | median ms | MAD | \|·\| p95 | \|·\| p99 | >1 ms % | >3 ms % | >5 ms % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| tight | 239 | 2 | 0.05 | 1.41 | 73.2 | 140.0 | 57.4 | 33.3 | 25.7 |
| tight, robust on the separated stem | 171 | 0 | 0.05 | 0.70 | 13.9 | 54.6 | 46.2 | 19.9 | 11.1 |
| tight, not robust on the separated stem | 68 | 2 | 1.43 | 13.79 | 114.5 | 159.7 | 86.4 | 68.2 | 63.6 |
| loose | 478 | 82 | 0.05 | 3.03 | 95.4 | 155.5 | 66.4 | 49.7 | 43.4 |
| robust on the separated stem (any source) | 210 | 1 | 0.07 | 1.04 | 31.3 | 73.5 | 52.6 | 25.8 | 17.7 |

- **Robustness.** 71.5 % of tight notes are still robust on the separated stem (batch 1:
  86.3 %).
- **Large errors.** 14.8 % of tight notes move by more than 20 ms. They are notes buried in
  the backing: median `var_db` −15.4 dB (section 6.5).
- **Boundary type does not matter.** Notes starting a voiced run and notes at a pitch step
  fare the same: 32 % beyond 3 ms each.
- **The rise is not slower.** From chart time to attack peak takes a median 32 ms, against
  28 ms in batch 1.
- **Per song:** 20.0 % (Track01904_vs) to 60.0 % (Track02064_vs) beyond 3 ms.

By landmark, the vowel onset is again the most stable (beyond 3 ms: vowel onset 33 %,
steepest rise 54 %, voicing start 71 %, sound start 85 %). By context, tight notes after a
voiced consonant fare best (24 % beyond 3 ms); legato ones fare worst (50 %, n = 28).

### 6.4 Pooled: the 20 evaluation songs

| notes | n | missing | median ms | MAD | \|·\| p95 | \|·\| p99 | >1 ms % | >3 ms % | >5 ms % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| tight | 568 | 2 | 0.09 | 0.65 | 33.8 | 99.8 | 41.3 | 21.7 | 15.5 |
| tight, robust on the separated stem | 455 | 0 | 0.05 | 0.41 | 6.2 | 36.0 | 30.8 | 11.0 | 5.9 |
| tight, not robust on the separated stem | 113 | 2 | 1.86 | 6.78 | 100.4 | 155.6 | 84.7 | 65.8 | 55.0 |
| loose | 1303 | 204 | 0.02 | 3.67 | 93.5 | 160.1 | 69.2 | 53.7 | 44.7 |
| robust on both stems (any source) | 486 | 0 | 0.05 | 0.42 | 6.3 | 35.3 | 31.1 | 11.5 | 6.2 |
| robust on the separated stem (any source) | 616 | 2 | 0.05 | 0.66 | 27.8 | 74.7 | 41.0 | 22.3 | 15.8 |
| of which after silence or unvoiced sound | 276 | 0 | 0.02 | 0.62 | 19.8 | 62.3 | 39.9 | 22.1 | 14.5 |

Tight notes, by landmark:

| landmark | n | missing | median ms | MAD | \|·\| p95 | \|·\| p99 | >1 ms % | >3 ms % | >5 ms % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| vowel onset | 568 | 3 | 0.09 | 0.63 | 32.6 | 89.6 | 41.2 | 21.6 | 15.4 |
| voicing start (ZFF) | 426 | 54 | −1.62 | 4.22 | 52.4 | 107.4 | 75.0 | 59.1 | 47.0 |
| sound start | 237 | 47 | −7.63 | 10.44 | 142.3 | 218.0 | 85.3 | 76.3 | 70.0 |
| steepest rise | 568 | 0 | −0.11 | 2.36 | 38.0 | 98.1 | 66.9 | 44.9 | 32.2 |

- **Robustness.** 80.1 % of tight notes stay robust on the separated stem.
- **By context**, beyond 3 ms:
  - after a voiced consonant: 16.9 %;
  - after silence: 21.9 %;
  - after an unvoiced consonant: 25.7 %;
  - legato: 30.8 %.

### 6.5 What moves an onset: the vocal against the backing at that note (descriptive)

`scripts/track_v/truth/separation_factors.py`; the files are
`separation/separation.factors.evaluation{.vocadito,.vocalset,}.json`, for batch 1, batch 2 and
both.
Three quantities, all in the labeller's level band (400 to 3000 Hz), with t the true chart
time:

- `var_db`: true vocal stem over the backing, over [t, t + 50 ms]. The backing is the sum of
  the other true stems; mix minus all stems is below −73 dB on every song.
- `leak_db`: the separator's error over [t − 30 ms, t], relative to the true vocal over
  [t, t + 50 ms].
- `pre_db`: the true vocal over [t − 30 ms, t], relative to [t, t + 50 ms].

Batch 1 (vocadito) tight notes, by quartile:

| quartile of | range dB | n | >3 ms % | >5 ms % | early >3 ms % | late >3 ms % |
|---|---|---:|---:|---:|---:|---:|
| var_db | −20.4 to −3.8 | 82 | 31.7 | 20.7 | 9.8 | 21.9 |
| var_db | −3.8 to 2.2 | 82 | 14.6 | 7.3 | 6.1 | 8.5 |
| var_db | 2.2 to 7.8 | 82 | 6.1 | 4.9 | 0.0 | 6.1 |
| var_db | 7.8 to 22.2 | 83 | 1.2 | 0.0 | 0.0 | 1.2 |
| leak_db | −37.8 to −26.6 | 82 | 3.7 | 3.7 | 0.0 | 3.7 |
| leak_db | −26.6 to −22.8 | 82 | 6.1 | 3.7 | 0.0 | 6.1 |
| leak_db | −22.8 to −19.1 | 82 | 13.4 | 7.3 | 1.2 | 12.2 |
| leak_db | −19.1 to −4.3 | 83 | 30.1 | 18.1 | 14.5 | 15.7 |
| pre_db | −32.6 to −19.3 | 82 | 13.4 | 8.5 | 0.0 | 13.4 |
| pre_db | −19.3 to −16.7 | 82 | 7.3 | 4.9 | 1.2 | 6.1 |
| pre_db | −16.7 to −13.2 | 82 | 9.8 | 8.5 | 1.2 | 8.5 |
| pre_db | −13.2 to 1.9 | 83 | 22.9 | 10.8 | 13.2 | 9.6 |

- **Local level, not song gain.** How loud the vocal is against the backing at the note
  decides the error, not the song's overall gain.
  - Spearman's ρ between |error| and `var_db` is −0.42; `leak_db` follows `var_db`
    (ρ = −0.74).
  - The song gain (−6 to +2 dB) does not sort the songs. The worst song is at −4.25 dB, while
    the quietest (−5.46 dB) is at 12.5 %.
- **Quiet notes come out late.** The separator turns a quiet note's start down with the
  backing. When leakage before the onset is within about 19 dB of the vowel, onsets are
  pulled early as well.
Batch 2 (VocalSet) and both batches, tight notes, by `var_db` quartile:

| set | quartile range dB | n | >3 ms % | >5 ms % | early >3 ms % | late >3 ms % |
|---|---|---:|---:|---:|---:|---:|
| batch 2 | −34.7 to −12.8 | 59 | 67.8 | 55.9 | 32.2 | 35.6 |
| batch 2 | −12.8 to −5.5 | 59 | 39.0 | 23.7 | 11.9 | 27.1 |
| batch 2 | −5.5 to 0.0 | 59 | 13.6 | 10.2 | 8.5 | 5.1 |
| batch 2 | 0.0 to 36.2 | 60 | 13.3 | 13.3 | 1.7 | 11.7 |
| both | −34.7 to −7.3 | 142 | 54.9 | 39.4 | 21.1 | 33.8 |
| both | −7.3 to −1.1 | 141 | 17.0 | 12.1 | 7.8 | 9.2 |
| both | −1.1 to 5.3 | 141 | 9.2 | 5.7 | 2.8 | 6.4 |
| both | 5.3 to 36.2 | 142 | 5.6 | 4.9 | 0.0 | 5.6 |

- **Batch 2's notes are quieter against the backing.** The median `var_db` of tight notes is
  −5.5 dB in batch 2 and +2.2 dB in batch 1, at similar song gains (−6 to +2 dB, RMS over the
  vocal's active blocks). This is most of why batch 2 separates worse.
  - Why its onsets sit lower in the 400 to 3000 Hz band is not established.
  - One possibility, unverified, is the trained classical voice's different spectral balance.
- **Batch 2 has a tail at high levels.** Even at `var_db` ≥ 0 dB, 15 % of its tight notes
  are beyond 3 ms, against 5 % in batch 1.
- **Cumulative, by `var_db`**, beyond 3 ms:

  | `var_db` | batch 1: share of tight notes kept | beyond 3 ms | batch 2: share kept | beyond 3 ms | both: share kept | beyond 3 ms |
  |---|---:|---:|---:|---:|---:|---:|
  | ≥ 0 dB | 61 % | 5.4 % | 26 % | 14.8 % | 46 % | 7.6 % |
  | ≥ 3 dB | 46 % | 3.9 % | 17 % | 15.0 % | 34 % | 6.2 % |
  | ≥ 10 dB | 17 % | 1.8 % | 5 % | 9.1 % | 12 % | 3.0 % |

- **These numbers are descriptive.** They come from the evaluation songs. A `var_db`
  threshold has to be chosen on the calibration group and only then reported on the
  evaluation group. That is open (section 12), because the calibration songs were not
  separated.

### 6.6 Calibration songs of batch 1 (5 of 10 separated)

Tight notes: 217, median 0.05 ms, MAD 1.04 ms, 30.4 % beyond 3 ms, 22.1 % beyond 5 ms.

- 72.8 % are still robust on the separated stem.
- The ones that are (158) are within 3 ms on 86.1 %.
- Per song, beyond 3 ms: 10.0 % (Track01995) to 48.5 % (Track01932).

These five songs separate worse than batch 1's evaluation songs (13.4 %). With 5 songs a side
and per-song shares from 4 % to 49 %, that difference is within the song-to-song spread.

### 6.5 What it means

- **The truth stays exact.** Truth is measured on the true stem, so separation does not
  degrade the benchmark's truth. It is part of the error of any system that times vocals on a
  separated stem.
- **The separator's own floor.** For BS-RoFormer SW, with this labeller on its output, over
  the 20 evaluation songs:
  - 78.3 % of tight notes are within 3 ms, 84.5 % within 5 ms, p95 33.8 ms;
  - batch 1 alone: 86.6 % within 3 ms; batch 2 alone: 66.7 %;
  - with the separated-stem robust flag as a filter (80 % of notes kept), 89.0 % within 3 ms
    and 94.1 % within 5 ms, p95 6.2 ms.

  A detector reading the separated stem cannot be expected to do better on these notes.
- **Batch 2 is the harder half.**
  - its vocals sit lower against the backing at the onsets;
  - more of its notes are legato;
  - fewer of its tight notes survive separation.

  Report the two batches separately as well as pooled.
- **For detection.** Two checks are cheap and need no truth: `vocal_ref`'s robust flag on the
  separated stem, and the stem's own level against its leakage. They are natural confidence
  inputs.

## 7. RWC-P: how tight can `truth.rwc_f0` be?

RWC-P has no isolated vocals, so its F0-timed truth (`truth.rwc_f0`) cannot be checked on
RWC-P itself. tier_b_rwc_p_split times a note at the midpoint between the last unvoiced and
the first voiced 10 ms frame of AIST's melody F0, paired with the MIDI note-on within
150 ms and 1.5 semitones.

**Simulation** (`scripts/track_v/truth/rwc_sim.py`, `rwc_sim/vocadito.json`). The same
rule and pairing, using tier_b_rwc_p_split's own `voicing_onsets` and `match_voicing`,
unchanged:

- audio: vocadito's isolated singing;
- F0: pYIN with a 10 ms hop and 2048-sample centred frames (`f0_tracks.py`), standing in for
  AIST's F0;
- notes: A1's annotations, standing in for the MIDI;
- reference: the labeller's landmarks on robust notes (A1 hints).

879 of 2237 notes pair with a voicing onset, 39 %. Legato notes pair with none (14 of 695),
as tier_b_rwc_p_split's docstring says. Of the pairs, 514 are robust.

F0 onset minus landmark, in ms (debiased: minus the median first):

| landmark | context | n | median | MAD | \|·\| p95 | debiased ≤1 % | debiased ≤3 % | debiased ≤5 % |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| vowel onset | all | 514 | −20.25 | 5.18 | 37.90 | 9.0 | 30.4 | 48.1 |
| | silence | 144 | −20.84 | 4.81 | 33.76 | 7.6 | 27.8 | 52.8 |
| | unvoiced | 201 | −19.17 | 4.97 | 33.07 | 10.4 | 31.3 | 50.3 |
| | voiced consonant | 168 | −20.68 | 5.65 | 49.97 | 11.3 | 29.2 | 47.0 |
| voicing start | all | 491 | −15.64 | 4.67 | 28.49 | 12.0 | 34.2 | 53.6 |

**What limits it.**

- **The 10 ms frame grid.** Even with a perfect voicing decision, the midpoint rule's error
  is uniform over ±5 ms: MAD 2.5 ms and 60 % within 3 ms. No F0 track at a 10 ms hop can
  time onsets to 3 ms, whoever made it.
- **The voicing decision.**
  - pYIN's adds about 5 ms MAD on top of the grid.
  - With its 46 ms window it calls a frame voiced about 20 ms before the vowel onset.
  - AIST's F0 was corrected by hand on the recording, so its bias is probably smaller and
    its spread possibly smaller. Neither can be measured without RWC-P's vocal tracks.
  - The 20 ms bias is pYIN's and must not be applied to RWC-P.
- **Coverage.** The rule only times notes after a break in the voice. On vocadito that is
  39 % of notes, and none of the legato ones.

**Conclusion:** `truth.rwc_f0` is good to about ±5 ms at best. It is useful at 10 ms and
above, not as 3 ms truth.

**Refinement without isolated vocals.** RWC-P's onsets could be refined on a separated
vocal stem: the labeller takes the F0 onset as its hint and measures the time on the stem.

- The hint only has to put the vowel within the anchor window, 20 to 120 ms after it. On
  vocadito the chart time does not depend on which hint is used (4.3: 99.6 % within
  3 ms).
- So a refined onset is as good as the labeller on a separated stem, which section 6
  measures.
- **On the constructed set** (section 6.4, the 20 evaluation songs), take the notes the
  labeller calls robust on the separated stem, which is all RWC-P could select. After
  silence or an unvoiced sound, the notes the F0 rule can pair, 77.9 % of them are within
  3 ms of the true-stem time, 85.5 % within 5 ms, p95 20 ms (batch 1 alone: 80.6 % within
  3 ms).
- That beats ±5 ms frames, but it is still not tight truth: 1 note in 5 is off by more than
  3 ms, and nothing on RWC-P says which one.

I did not build such a set (the brief says not to overwrite `tier_b_rwc_p_split`).

## 8. Licences of the tools

| tool | version | licence | used for |
|---|---|---|---|
| numpy, scipy | (core venv) | BSD-3-Clause | the labeller, the synthesizer |
| librosa | 0.11.0 | ISC | pYIN F0 (`shared/envs/vocal_ref`) |
| pyreaper | 0.0.11 | MIT (wraps REAPER, Apache-2.0) | independent epochs (section 4.5) |
| praat-parselmouth | 0.4.6 (Praat 6.1.38) | GPL-3.0 | independent voicing (section 4.5); a measurement script only, not linked into m2m |

No generative or latent-space model is used anywhere. The separator in section 6 is the
pipeline's own (`split` profile), unchanged.

## 9. Proposed contract changes (for the coordinator)

Two changes to `bench/BENCHMARK.md`. I have not edited `spec/` or `bench/`.

**1. A new Tier B row**, after `tier_b_rwc_p_split`:

```diff
 | `tier_b_rwc_p_split` | Split charts on recorded pop songs, vocals above all | ... |
+| `tier_b_vocal_construct` | Vocal onsets in a mix, to 5 ms and below | 40 songs of 60 s on Slakh test-split backings (as `tier_b_slakh_test_split`), each with a lead vocal of real sung phrases (20 from vocadito, 20 from VocalSet's straight excerpts; both CC BY 4.0) moved by whole samples onto beats, gain −6 to +2 dB; true stems and a voice-only variant. Vocal truth is measured on the written vocal stem by `m2m.vocal_ref` (relative-level vowel onset, 10 dB below the attack peak): `truth.vocal_ref` where robust (vocadito: both annotators have the note, VocalSet: a segmented note; ±1 dB of level moves it ≤ 3 ms; same within 1 ms at either polarity), else `truth.vocal_ref_loose` (20 and 50 ms only). Singers split into calibration and evaluation groups: calibrate on the first, report on the second. Rebuilt from a committed manifest (docs/tracks/V/truth.md). |
```

**2. RWC-P's F0-timed notes are not 5 ms truth** (section 7). In the
`tier_b_rwc_p_split` row:

```diff
-Vocal notes paired with a voicing onset of AIST's hand-adjusted F0 are timed by it (5 and 10 ms on these only);
+Vocal notes paired with a voicing onset of AIST's hand-adjusted F0 are timed by it (10 ms and above on these only: 10 ms frames bound the onset to about ±5 ms, docs/tracks/V/truth.md section 7);
```

No other gate or rule changes are proposed. Track V's own gates are the lead's.

## 10. Files

| path | what |
|---|---|
| `src/m2m/vocal_ref.py` | the labeller (0.2.0) |
| `src/m2m/synth_vocals.py` | `vocal_syllables`, synthetic singing with exact truth (0.2.0) |
| `src/m2m/tier_b_vocal_construct.py`, `.manifest.json`, `.vocalset_notes.json` | the constructed benchmark (0.3.0, songs 0.2.1); batch 2's note hints |
| `src/m2m/tier_b_vocal_segment.py` | note hints from F0 and band power (VocalSet) |
| `src/m2m/splitmetrics.py` | `truth.vocal_ref_loose` in `LOOSE_SOURCES` |
| `scripts/track_v/truth/synth_eval.py` | section 3: precision and parameters on synth |
| `scripts/track_v/truth/vocadito_eval.py` | sections 4.1 to 4.4, 4.6 and 4.7 |
| `scripts/track_v/truth/methods_eval.py` | section 4.5 (REAPER, Praat, pYIN; vocal_ref env) |
| `scripts/track_v/truth/f0_tracks.py`, `segment_eval.py` | section 4.8 (pYIN; segmentation) |
| `scripts/track_v/truth/separation_eval.py` | section 6 (separated minus true, per note) |
| `scripts/track_v/truth/separation_factors.py` | section 6.5 (vocal against backing, leakage) |
| `scripts/track_v/truth/rwc_sim.py` | section 7 |
| `scripts/track_v/truth/report.py` | prints the tables from the result files |
| `scripts/track_v/truth/quick_synth.py` | development helper |
| `tests/test_vocal_ref.py`, `tests/test_tier_b_vocal_construct.py`, `tests/test_tier_b_vocal_segment.py` | tests |
| `shared/cache/track_v/truth/` | every result file named above; `v0.1.0/` holds labeller 0.1.0's |
| `shared/cache/track_v/truth/split_work` | the separated work dir (`split` profile) |
| `shared/cache/track_v/truth/build_0.3.0` | the 0.3.0 build (= the shared copy); `build_0.2.1` is batch 1 alone |
| `shared/envs/vocal_ref` | librosa, pyreaper, praat-parselmouth (measurement only) |

## 11. Reproduction

Every command runs from the worktree root. `S=shared` (the shared directory) and
`C=$S/cache/track_v/truth`. The core venv runs everything except the steps marked
"vocal_ref env", which run under `$S/envs/vocal_ref/bin/python` (librosa, pyreaper,
praat-parselmouth). Downloaded data is read with `python -I`, with paths as arguments.

**Sources.** Each is in its own directory, with its licence in section 8 and checksums in
`$C/vocadito.md5.txt` and `$C/vocalset.md5.txt`:

- vocadito: `$S/datasets/vocadito_raw/x`;
- VocalSet 1.1: `$S/datasets/vocalset_raw/x/FULL`;
- the Slakh backings: `$S/datasets/tier_b_slakh_test_split`.

```sh
# Section 3: synthetic singing (exact truth)
python scripts/track_v/truth/synth_eval.py precision --out $C/synth
python scripts/track_v/truth/synth_eval.py params --out $C/synth --label

# Sections 4.1 to 4.4: the labeller on vocadito; 4.5: methods (vocal_ref env)
python -I scripts/track_v/truth/vocadito_eval.py label --root $S/datasets/vocadito_raw/x \
    --out $C/vocadito/clean.rows.json
$S/envs/vocal_ref/bin/python -I scripts/track_v/truth/methods_eval.py --src src \
    --root $S/datasets/vocadito_raw/x --rows $C/vocadito/clean.rows.json --out $C/methods

# Sections 4.6 and 4.7: conditions and parameters (A1 hints)
L="python -I scripts/track_v/truth/vocadito_eval.py label --root $S/datasets/vocadito_raw/x --hints A1"
for v in invert room noise20 noise30; do $L --variant $v --out $C/vocadito/$v.rows.json; done
$L --overrides '{"first_rule": "rising"}' --out $C/vocadito/p_first_rule_rising.rows.json
#   likewise p_curve_cycle, p_band300_3000, p_band500_2500, p_band200_4000,
#   p_peak_window_max (overrides in section 4.7)

# Section 4.8: pYIN F0 (vocal_ref env, 441-sample hop), then segmentation
$S/envs/vocal_ref/bin/python -I scripts/track_v/truth/f0_tracks.py $C/f0 441 \
    $S/datasets/vocadito_raw/x/Audio/*.wav $S/datasets/vocalset_raw/x/FULL/*/excerpts/straight/*.wav
python -I scripts/track_v/truth/segment_eval.py vocadito --root $S/datasets/vocadito_raw/x \
    --f0 $C/f0 --out $C/segment

# Section 5: the constructed set (manifest and VocalSet hints are committed;
# plan and plan-vocalset only rewrite them)
python -m m2m.tier_b_vocal_construct segment-vocalset $C/f0   # -> .vocalset_notes.json
python -m m2m.tier_b_vocal_construct plan-vocalset            # -> appends batch 2
python -m m2m.tier_b_vocal_construct build $C/build_0.3.0     # about 50 min at load 10

# Section 6: separation (never inside flock: the separator takes heavy.lock itself)
python scripts/split_bench.py run --profile split --dataset $S/datasets/tier_b_vocal_construct \
    --work $C/split_work --variants flac --cases <songs> --variant split_vocal_construct_eval
python -I scripts/track_v/truth/separation_eval.py --dataset $C/build_0.3.0 \
    --work $C/split_work --out $C/separation --vocadito $S/datasets/vocadito_raw/x \
    --vocalset $S/datasets/vocalset_raw/x/FULL
python -I scripts/track_v/truth/separation_factors.py --dataset $C/build_0.3.0 \
    --rows $C/separation/separation.rows.json --out $C/separation --group evaluation \
    [--vocals vocadito|vocalset]

# Section 7: RWC-P simulation
python -I scripts/track_v/truth/rwc_sim.py --root $S/datasets/vocadito_raw/x --f0 $C/f0 \
    --rows $C/vocadito/clean.rows.json --out $C/rwc_sim/vocadito.json

# Tables
python scripts/track_v/truth/report.py --cache $C synth synth_params vocadito \
    vocadito_conditions vocadito_params methods segment separation
```

The separation song lists are in the split metrics files named in section 6.1.
`$C/rerun_A.sh`, `rerun_B.sh` and `rerun_C.sh` are the exact command files the section 3 and
4 results came from.

## 12. Open items

- **The `var_db` threshold** (section 6.5) is to be chosen on the calibration group, then
  reported on the evaluation group. Separated so far: 5 of batch 1's 10 calibration songs
  and none of batch 2's. The rest was skipped on the lead's instruction, so that the detect
  sub-agent's final benches run sooner. Until then, the `var_db` and `leak_db` results are
  descriptive only.
- **The separator's licence** is `unverified` in its backend (section 6.1). That belongs to
  the split track, not this sub-task.
- **RWC-P refinement** on a separated stem (section 7) is estimated, not built.
  `tier_b_rwc_p_split` is unchanged.
- **AIST's F0 voicing bias** cannot be measured without RWC-P's isolated vocals (section 7).
- **Singer overlap.** It is unverified whether any person sang in both vocadito and VocalSet
  (section 5.1).
