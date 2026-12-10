# How precisely can a sung note's onset (or a phoneme boundary) be known, by each kind of ground truth?

Scope: precision of each truth type for vocal-note onsets and phoneme boundaries, measured against the
project's 3 ms target (the drums/bass standard). Sources were read in full text unless marked
**(snippet only)** (seen only as a search-result excerpt) or **(unverified)**. "Within X ms" means
|difference| <= X ms unless stated. Local measurements are labelled **(local)**.

## 1. Human annotation of singing note onsets: inter-annotator agreement

### Takeaway
No published study reports a distribution (SD, MAD, share within 5/10/20 ms) of human disagreement on
sung-note onsets. The only two-annotator singing dataset, vocadito, shows disagreement at the 50 ms
tolerance level: onset-only note F = 0.74 on average, and as low as 0.57 on one track. The disagreement
comes from *definition* (lyric/transient start vs pitch start; ornaments as separate notes), not from
clicking accuracy. Every singing-transcription benchmark uses a 50 ms onset tolerance inherited from
MIREX. None derives it from a measured human-agreement distribution for singing.

### Cited Findings
- **vocadito (Bittner et al. 2021):** 40 solo-vocal tracks, 29 singers, 7 languages. "Two different
  annotators created separate note event annotations for each of the 40 tracks". Both used Tony
  (pYIN-based, with manual correction), told to "annotate the notes they would play if they had to
  reproduce it on the piano". One annotator made the f0 annotations, also in Tony. — [Bittner et al. 2021, vocadito, arXiv 2110.05580](https://arxiv.org/abs/2110.05580)
- vocadito inter-annotator agreement (Annotator 2 as reference; 40 tracks), as mean / SD / min / max:
  frame Accuracy 0.83 / 0.08 / 0.61 / 0.92; note F (onset+offset) 0.64 / 0.13 / 0.34 / 0.88; note F
  without offsets (Fno) 0.74 / 0.09 / 0.57 / 0.94. The note metrics are "standard note event-level
  transcription metrics" (their ref [30], McLeod & Steedman). The text read here does not state the
  onset tolerance. — [vocadito, Table 2](https://arxiv.org/abs/2110.05580)
- vocadito, on why the annotators disagree: "Annotator 1 labeled grace notes and vocal ornaments as
  separate notes, while Annotator 2 grouped them". For the lyric "had", one annotator "notated the onset
  along with the lyric start (annotating the transient as part of the note)" while the other "annotates
  it as starting when the pitch begins". The paper says both are valid and that "annotating vocal notes
  can be highly subjective". — [vocadito §3.1](https://arxiv.org/abs/2110.05580)
- **Molina et al. 2014 (ISMIR):** 38 melodies (1154 s) by untrained adults and children. The procedure
  was consensus, not independent annotation. A baseline transcription was corrected by "an expert
  musician with more than 10 years of music training". Then "a second expert musician (with 7 years of
  music training) checked all the annotations until both musicians agreed". No agreement figure is
  reported. — [Molina et al. 2014, Evaluation framework for automatic singing transcription](https://archives.ismir.net/ismir2014/paper/000298.pdf)
- Molina's onset rule: "The onsets are placed at the beginning of voiced segments and in each clear
  change of pitch or phoneme. In the case of 'l', 'm', 'n' voiced consonants + vowel (e.g. 'la'), the
  onset is not placed at the beginning of the consonant but at the beginning of the vowel." Ornaments
  and portamento follow "Vocaloid's approach" (no extra notes). — [Molina et al. 2014 §2.2](https://archives.ismir.net/ismir2014/paper/000298.pdf)
- Molina's tolerances: an onset is correct within "±50ms", and an offset within "±20% of the duration
  … or ±50 ms, whichever is larger". The only justification given is that the conditions are "defined …
  according to MIREX (Multiple F0 estimation and tracking and Audio Onset Detection tasks)". No human
  agreement measurement backs the 50 ms. — [Molina et al. 2014 §3.2.2](https://archives.ismir.net/ismir2014/paper/000298.pdf)
- The MIREX-lineage 50 ms comes from onset-detection work. Leveau, Daudet & Richard (2004) had 3 expert
  annotators label 17 excerpts (about 750 onsets) with the SOL tool, whose labels "can be moved by steps
  of 5ms". Labels were matched within 0.1 s. Mean timing difference between listeners ranged from 2.5 ms
  (solo synthetic bass) and 3.9 ms (solo trumpet) to 13.6 ms (clarinet), 15.8 ms (classic 1) and 28.4 ms
  (classic 2, where only 4 of 12 onsets were consistent). The total was 10.5 ms. The set contains no
  solo singing; the only vocal material is a pop mix. — [Leveau et al. 2004, ISMIR](https://archives.ismir.net/ismir2004/paper/000188.pdf)
- Leveau et al. 2004: a reference with "infinite precision … does not exist, except in a very limited
  set of cases (e.g. synthesized music)". "The mean error of annotated times across test subjects is
  very much signal-dependent." — [Leveau et al. 2004](https://archives.ismir.net/ismir2004/paper/000188.pdf)
- Gordon (1987) is cited for "a standard deviation of 12ms for the accuracy of onset times specified by
  test listeners" (perceptual attack time). **(snippet only; secondary citation; unverified in the primary source)** — [Lerch & Klich 2005](https://musicinformatics.gatech.edu/wp-content_nondefault/uploads/2016/10/Lerch-and-Klich-2005-On-the-Evaluation-of-Automatic-Onset-Tracking-Syst.pdf)
- Later singing work reuses 50 ms without re-measuring it. STARS (2025) evaluates note onsets with
  "tolerance … set to 50 ms, with the offset tolerance being the larger of 50 ms or 20% of the note
  duration" (COnPOff, citing Molina). — [STARS, arXiv 2507.06670](https://arxiv.org/abs/2507.06670)
- **Tony (Mauch et al. 2015, TENOR):** the paper evaluates Tony's note transcription and the efficiency
  of correcting with it. The full text could not be retrieved (code.soundsoftware.ac.uk refused
  connections), so its onset tolerance and timing figures are **unverified**. — [Mauch et al. 2015, publication page](https://code.soundsoftware.ac.uk/publications/147)
- Tony-based annotation time grid: MedleyDB's melody annotations, made with Tony on pYIN output, have "a
  hop size of 5.8 ms (256 samples at fs = 44.1 kHz)". "Each time stamp in the annotation corresponds to
  the center of the analysis frame (i.e. the first frame is centered on time 0)". — [Bittner et al. 2014, MedleyDB](https://archives.ismir.net/ismir2014/paper/000322.pdf)
- **DALI (Meseguer-Brocal et al. 2020, TISMIR):** note/lyric alignment is *global* only: one offset and
  one frame-rate scale per song, found by normalised cross-correlation. DTW was rejected because it "can
  locally warp the annotations". On 105 manually annotated songs, the best model's mean offset deviation
  is 0.036 ± 0.06 s. The authors acknowledge local errors ("placed in the wrong position in time or have
  the wrong duration"). The voice detector uses 14 ms frames. — [Meseguer-Brocal et al. 2020, Creating DALI](https://transactions.ismir.net/articles/10.5334/tismir.30)
- vocadito on DALI_multi: "the annotations are crowdsourced and automatically aligned – while this is
  useful for training, it is not an appropriate dataset for evaluation." — [vocadito §1](https://arxiv.org/abs/2110.05580)

### Inferences
- Defensible human precision for sung-note onsets is unknown below 50 ms. The one paired-annotator
  measurement (vocadito) shows about 26% of notes unmatched even when offsets are ignored, at what is
  very likely mir_eval's default 50 ms onset window. A 3 ms agreement level is about 17x tighter than any
  tolerance the singing literature has validated.
- The dominant error is definitional, and it differs by convention: consonant start vs vowel start
  (Molina), lyric transient vs pitch start (vocadito), syllable boundary (Opencpop, §2). These conventions
  differ by the duration of the initial consonant. This is a systematic per-note offset that a tighter
  clicking procedure cannot remove.
- Leveau's 2.5–3.9 ms mean listener differences for sharp-attack solo instruments bracket the best case
  for human onset labelling. Singing has gradual onsets, so it would fall in the 10–28 ms regime Leveau
  saw for slow-attack material. That last step is an inference; no singing excerpt was measured.

### Gaps
- No study found reports the *distribution* of human onset disagreement for sung notes (SD, MAD,
  share within 5/10/20 ms). vocadito reports F-measures only.
- Tony paper figures not retrieved (server down). MIR-ST500's validation paper (Wang & Jang, ICASSP
  2021, "On the preparation and validation of a large-scale dataset of singing transcription") sits on
  the same unreachable server and may contain re-annotation agreement. Not read.
- The vocadito onset tolerance is not stated in the text read; 50 ms (mir_eval default) is assumed.

## 2. Human annotation of phoneme boundaries: inter-labeller agreement (speech and singing)

### Takeaway
In read speech, independent human labellers agree within 20 ms on about 93–96% of phone boundaries and
within 10 ms on about 71–87%. One German study puts 73% within 5 ms, but 63% of its boundaries are
*identical*, which suggests a shared pre-segmentation. Agreement depends strongly on boundary type.
Nasal–nasal, vowel–vowel and vowel–lateral boundaries are the worst; plosive/fricative-to-vowel
boundaries are the best. Spontaneous speech is worse (Buckeye: about 90% agreement only at 26 ms). Singing
phoneme corpora (Opencpop, GTSinger, NUS-48E, jingju) are MFA- or auto-pre-aligned, then corrected by one
annotator and checked by another. None publishes an agreement figure.

### Cited Findings
- **TIMIT:** inter-labeller agreement 93.49% within 20 ms. It was "determined from an in-house
  independent annotation of a subset of TIMIT". — [Hosom 2002, ICSLP](https://www.isca-archive.org/icslp_2002/hosom02_icslp.pdf)
- **Telephone/spontaneous corpora, 10 ms threshold** (from Cole et al. 1994, "Labeler agreement in
  phonetic labeling of continuous speech", as tabulated by Hosom): OGI Stories 79%, ML Spanish 71%, ML
  Mandarin 83%, ML German 79–81% within 10 ms. — [Hosom 2002, Table 3](https://www.isca-archive.org/icslp_2002/hosom02_icslp.pdf)
- "Human labelers have an average agreement of 93% within 20 ms on various corpora, and an agreement of
  93.49% within 20ms on TIMIT [Hosom 2000 thesis; Hosom 2009]." — [Yuan et al. 2013, Interspeech](https://www.isca-archive.org/interspeech_2013/yuan13b_interspeech.pdf)
- **Wesenick & Kipp 1996 (German PhonDat-II, read speech):** 64 read sentences from one speaker, each
  segmented by on average 3 human transcribers. Share of manual–manual boundary pairs within a time
  range: = 0 ms 63%; < 5 ms 73%; < 10 ms 87%; < 15 ms 93%; < 20 ms 96%; < 32 ms 99%; < 64 ms 100%.
  MAUS automatic vs manual: 1% identical (15% < 0.5 ms), 36% < 5 ms, 61% < 10 ms, 84% < 20 ms, 95% < 64
  ms. — [Wesenick & Kipp 1996, ICSLP, Table 5](https://www.isca-archive.org/icslp_1996/wesenick96b_icslp.pdf)
- Wesenick & Kipp 1996, Table 4, "average deviation of segment boundaries of identically labelled
  segments in ms", manual (automatic) by class transition (P = plosive, F = fricative, vl/vd =
  voiceless/voiced, N = nasal, L = lateral, V = vowel):
  - N-N 16 (43), V-V 15 (20), V-L 14 (36);
  - Fvl-Fvd 12 (28), V-Pvd 12 (19), Fvd-V 12 (12), V-Pvl 12 (11), Pvl-N 12 (7), Fvl-N 13 (14);
  - N-Fvd 11 (34), N-Pvd 11 (15), Fvl-Fvl 11 (13), Pvl-Fvl 11 (10), N-Pvl 10 (10);
  - V-Fvd 9 (31), V-N 9 (19), Pvd-N 9 (9), N-V 8 (18), L-V 8 (17), Fvl-Pvd 7 (19), V-Fvl 7 (8),
    Fvl-V 7 (6);
  - Pvd-V 6 (12), N-Fvl 6 (7), Fvl-Pvl 5 (21).

  "A boundary that is difficult to find for humans is also less correctly determined by the automatic
  system, e.g. the nasal-nasal and vowel-lateral transitions." — [Wesenick & Kipp 1996](https://www.isca-archive.org/icslp_1996/wesenick96b_icslp.pdf)
- Wesenick & Kipp 1996, label agreement: identical manual consonant labels 94.8%; stops 89.9%,
  fricatives 98.0%, nasals 97.5%. — [Wesenick & Kipp 1996](https://www.isca-archive.org/icslp_1996/wesenick96b_icslp.pdf)
- **Buckeye (spontaneous):** pairwise exact phone-label agreement 76%. Segmentation agreement within 20%
  of phone-pair length was 75%. The boundary-placement difference "across all transcriber pairs was 26
  msec, at which tolerance agreement was nearly 90%". Longer phones are segmented more consistently.
  **(snippet only)** — [Raymond et al. 2002, ICSLP](https://www.isca-archive.org/icslp_2002/raymond02_icslp.html)
- With explicit segmentation guidelines for intervocalic plosives, fricatives and nasals, Volín et al.
  (2008, Czech) report mean deviations across three labellers of about 1.8 ms (vowel–plosive) and about
  3.0 ms (vowel–fricative). The same source gives 12.0 / 8.0 ms for Wesenick & Kipp. Kvale & Foldvik
  (1991) found "96.5 % of boundaries had a deviation of less than 20 ms" over 748 speech sounds.
  **(snippet only; the source draft returned 404 when fetched; unverified)** — [Machač & Skarnitzl, Principles of Phonetic Segmentation (draft)](https://www.coli.uni-saarland.de/%7Eandreeva/Courses/WS2025/InstrPhon/PRINCIPLES_OF_PHONETIC_SEGMENTATION_draft.pdf)
- The TIMIT segmentation convention for vowel–semivowel boundaries is a rule, not an acoustic event: "It
  is not possible to define a single point in time that separates the vowel from the semivowel. In such
  case we decided to adopt a simple heuristic rule, in which one-third of the vocalic region is assigned
  to the semivowel" (Zue & Seneff 1996, quoted). — [Yuan et al. 2013](https://www.isca-archive.org/interspeech_2013/yuan13b_interspeech.pdf)
- **Singing: Opencpop** (100 Mandarin songs, 1 professional female singer, 5.2 h). MFA gave "a
  preliminary alignment" and annotators then labelled "the final accurate phoneme boundaries in Praat".
  Note boundaries were then "adjusted to align with the syllable boundary". "The human double-check
  exists in every process." No agreement figure. — [Wang et al. 2022, Opencpop, arXiv 2201.07429](https://arxiv.org/abs/2201.07429)
- **Singing: GTSinger** (NeurIPS 2024; 80.59 h, 20 professional singers, 9 languages). "We initially
  use the Montreal Forced Aligner (MFA) for a coarse alignment". Then "annotators with a musical
  background use Praat to correct the rough annotation results … by listening to the audio and observing
  the mel-spectrogram". "Each step is double-checked by other music experts". No agreement figure. — [Zhang et al. 2024, GTSinger, arXiv 2409.13832](https://arxiv.org/abs/2409.13832)
- **Singing: NUS-48E** (12 singers, 4 songs each, phone level; 25,474 phone instances per the search
  summary). "Three annotators used Audacity to create a label track", and "Labels of one annotator were
  checked by another to ensure inter-rater consistency". No agreement figure. — [Duan et al. 2013, NUS-48E](https://smcnus.github.io/archive/pdf/2012-2013/2013_05-Pub-NUS-48E.pdf)
- **Singing: jingju (Gong et al. 2018):** phrase/syllable/phoneme boundaries "manually annotated in
  Praat by two Mandarin native speakers and a jingju musicologist". Evaluation tolerance 25 ms. Training
  labels mark the two neighbouring 10 ms frames as onsets as well, "to account for human annotation
  inaccuracy". — [Gong et al. 2018, arXiv 1806.01665](https://arxiv.org/abs/1806.01665)
- On sung phone boundaries in NUS-48E: "due to the very short length of phones and co-articulation in
  singing, the manually identified phone boundaries may not be reliable" (another paper's caution).
  **(snippet only; citing paper not identified)**
- GTSinger names Tohoku Kiritan as providing "manual alignments but is limited by its small scale".
  The Kiritan annotation procedure was not retrieved (J-STAGE returned HTTP 500). — [GTSinger](https://arxiv.org/abs/2409.13832)

### Inferences
- Speech inter-labeller agreement implies an inter-labeller error SD of roughly 5–10 ms for typical
  boundaries. If differences were Gaussian, 87% within 10 ms (Wesenick & Kipp) implies SD ≈ 6.6 ms, and
  93.5% within 20 ms (TIMIT) implies SD ≈ 10.9 ms. This assumes Gaussian errors, and real distributions
  are heavy-tailed.
- Only the guideline-driven Volín et al. figures (about 2–3 ms mean deviation, unverified) reach the
  3 ms scale. They apply to intervocalic obstruent boundaries, where an abrupt acoustic landmark exists
  (closure, burst, frication edge), not to vowel–vowel or legato sung transitions.
- Wesenick & Kipp's 63% *exactly identical* manual boundaries most plausibly means the transcribers
  corrected a common initial segmentation, or snapped to the same signal feature. Their 73% within 5 ms
  is then an upper bound for truly independent labelling, not a measure of it. Their Table 4 class means
  (5–16 ms) are also hard to reconcile with Table 5's overall distribution (an overall mean of roughly
  4 ms). The paper does not say how Table 4 was computed.
- Singing corpora inherit MFA boundaries as the starting point, and their checks are single-pass. Their
  boundaries are therefore biased towards the aligner and have no independent precision estimate (see §3).

### Gaps
- Primary texts not retrieved: Cosi, Falavigna & Omologo 1991; Leung & Zue 1984; Cole et al. 1994;
  Hosom 2009 (Speech Communication 51:352–368); Raymond et al. 2002 full table; Volín et al. 2008; Kiel
  corpus and Switchboard (STP) segmentation-agreement studies. No 5 ms agreement figure for TIMIT or
  Buckeye was found.
- No singing corpus (Opencpop, M4Singer, NUS-48E, Kiritan, GTSinger) publishes inter-annotator
  boundary agreement. M4Singer's procedure was not retrieved.

## 3. Automatic forced alignment accuracy (speech and singing)

### Takeaway
On read speech, the best HMM aligners reach about 92–94% of boundaries within 20 ms (TIMIT) but only about
39–73% within 10 ms. The Montreal Forced Aligner, the standard bootstrap for singing corpora, places only
38.6% of TIMIT phone boundaries within 10 ms. MFA's 10 ms frame shift and 30 ms minimum phone length set
a hard floor. On singing, phoneme aligners report median errors of about 19–23 ms, and 20–40% of
boundaries miss a 20 ms window. Word-level lyrics alignment is evaluated at 0.2–0.3 s tolerances. Automatic
alignment is therefore one to two orders of magnitude away from 3 ms truth.

### Cited Findings
- **MFA vs end-to-end (Rousso et al. 2024, Interspeech):** word-level, share of boundaries within t ms.
  - TIMIT: MFA 41.6% (≤10), 72.8% (≤25), 89.4% (≤50), 97.4% (≤100); MMS 18.6 / 43.5 / 75.7 / 94.7;
    WhisperX 22.4 / 52.7 / 82.4 / 94.2.
  - Buckeye: MFA 39.8 / 69.9 / 84.9 / 91.8. With the 500 ms-threshold filter, MFA is 41.1 / 72.2 / 87.6
    / 94.8.
  - Phone-level MFA: TIMIT 38.6 (≤10), 72.3 (≤25), 81.1 (≤50), 84.6 (≤100); Buckeye 35.3 / 60.6 / 68.9 /
    72.7.
  - Median shift: MFA phones 12.5 ms (TIMIT), 15.9 ms (Buckeye); MMS words 29.3 ms; WhisperX words
    23.5 ms (TIMIT). F1 at 20 ms: MFA phones 66.0 (TIMIT).
  - "Given the frame shift of 10 msec … the resolution of alignment also corresponds to 10 msec, with a
    minimal phone duration of 30 msec".

  — [Rousso et al. 2024, Tradition or Innovation](https://arxiv.org/abs/2406.19363)
- **HMM boundary refinement on TIMIT:** Hosom's system reaches 92.57% within 20 ms (baseline 89.95%).
  Across 14 corpora the baseline ranges 60.38–89.95% within 20 ms. — [Hosom 2002](https://www.isca-archive.org/icslp_2002/hosom02_icslp.pdf)
- Yuan et al. 2013 reach 93.92% within 20 ms on TIMIT with boundary models. Monophone HMMs trained on
  hand-segmented phones give 73.23% (10 ms), 91.85% (20 ms) and 99.05% (50 ms). "Reported performances of
  standard HMM-based forced alignment systems range from 80%-89% agreement … within 20 ms". — [Yuan et al. 2013](https://www.isca-archive.org/interspeech_2013/yuan13b_interspeech.pdf)
- MAUS (German) vs manual: 61% within 10 ms, 84% within 20 ms (human reference 87% / 96%). — [Wesenick & Kipp 1996](https://www.isca-archive.org/icslp_1996/wesenick96b_icslp.pdf)
- **Singing phoneme alignment (Teytaut & Roebel 2021, Interspeech):** best model, mean absolute error
  (MAE) / median boundary error: speech (TIMIT) 16.3 / 11.8 ms; singing (1.5 h French "Chanter" RT
  dataset) 29.8 / 19.5 ms. Baseline: 22.5 / 12.2 (speech), 47.4 / 30.8 (singing). "Aligning singing
  voice is more challenging than speech … a reason is the much larger variance of phonetic length." — [Teytaut & Roebel 2021](https://www.isca-archive.org/interspeech_2021/teytaut21_interspeech.pdf)
- **Singing lyric/phoneme alignment on GTSinger Chinese (STARS 2025):** Boundary Error Rate (share of
  boundaries misplaced beyond 20 ms) is MFA 40.3%, SOFA 20.9%, STARS 18.6%. — [STARS, arXiv 2507.06670](https://arxiv.org/abs/2507.06670)
- **NUS-48E singing (Kim & Lee 2026):** a CTC-ensemble aligner gives median onset error 23 ms with 74.6%
  within 50 ms. Per-phone error is centred at −18 ms with "sd = 148 ms" (heavy tail). "The Montreal Forced
  Aligner … aligned only 8 of 47 sung recordings usably". On spoken recordings by the same singers, MFA
  reaches 20.0 ms. — [Kim & Lee 2026, arXiv 2608.30823](https://arxiv.org/abs/2608.30823)
- **Word-level lyrics-to-audio alignment (JamendoLyrics English):** average absolute error (AAE, s) and
  share of correct onsets within 0.3 s (PCO):
  - Stoller, Durand & Ewert 2019: 0.82 s, 85%.
  - Vaglio et al. 2020: 0.37 s, 92%.
  - Demirel et al. 2021: 0.31 s, 93%.
  - Huang, Benetos & Ewert: 0.23 s, 94%.
  - Gupta, Yılmaz & Li 2020: 0.22 s, 94%.
  - Durand, Stoller & Ewert 2023: 0.16 s / 93% (phoneme model) and 0.15 s / 92% (character model).

  — [Durand, Stoller & Ewert 2023, arXiv 2306.07744, Table 2](https://arxiv.org/abs/2306.07744)
- A 2025 system on Jamendo: MAE 0.216 s, median absolute error 0.041 s, PCO(0.3 s) 95.2%, PCO(0.2 s)
  94.3%. — [Cheng et al., DAFx 2025](https://staff.aist.go.jp/m.goto/PAPER/DAFX2025cheng.pdf)

### Inferences
- MFA-bootstrapped singing truth (Opencpop, GTSinger) starts from boundaries of which about 60% miss
  10 ms even on read speech. Human correction then decides how far each boundary moves, with unknown
  precision.
- Even the best singing aligners (median about 19–23 ms) cannot serve as 3 ms truth. They can at most
  be candidates whose bias is measured against a better truth.

### Gaps
- MIREX lyrics-alignment results pages and McAuliffe et al. 2017 (MFA original Buckeye/TIMIT phone
  results) were not opened. Gupta et al. and Vaglio et al. figures are taken from the Durand et al.
  comparison table, not from their own papers.
- No singing-alignment study reports share within 5 or 10 ms.

## 4. F0-based voicing-onset truth: how melody F0 annotations are made and their temporal precision

### Takeaway
Melody-F0 truths are frame-sampled pitch tracks: AIST/RWC 10 ms, MedleyDB 5.8 ms, iKala 32 ms, and
MIR-1K 40 ms frames at a 20 ms shift (for its unvoiced labels). Each was made by correcting an automatic
tracker in an editor. None publishes a measured precision of the voicing-onset frame. Frame
quantisation alone gives a uniform error with SD = hop/√12: 2.9 ms for a 10 ms hop, 1.7 ms for 5.8 ms.
The undocumented frame-time convention (start or centre) can add a systematic half-hop (5 ms for AIST).
An F0 voicing onset is also a *voicing* event, not a note or syllable onset.

### Cited Findings
- **AIST Annotation, RWC (Goto 2006):**
  - The annotator was "a music college graduate with absolute pitch", working in AIST's "multipurpose
    music-scene labeling editor".
  - "The F0 is measured in hertz and the discrete time step is 10 ms. For time steps where the melody
    line is absent, the F0 is set to 0 Hz."
  - "The melody line was also initialized with the F0 estimated on a melody track before mixdown when
    available. The F0 values were graphically set and adjusted on the editor while watching the
    spectrogram with the melody line and listening to the melody playback … as well as the
    melody-cancelled background playback."
  - Each line holds "its absolute time (with temporal resolution of 10 ms)".
  - No agreement or accuracy figure is given: "our annotation is not perfect and may include errors".

  — [Goto 2006, AIST Annotation for the RWC Music Database](https://staff.aist.go.jp/m.goto/PAPER/ISMIR2006goto.pdf)
- Goto 2006 on audio alignment: "different CD drives and ripping software have different temporal
  offsets or gaps at the beginning of sound files ripped from the same CD". The fix is to store the
  leading-gap length and "a very short excerpt of the waveform right after the gap as a signature". — [Goto 2006 §3](https://staff.aist.go.jp/m.goto/PAPER/ISMIR2006goto.pdf)
- **(local)** The AIST melody format, per the archive's spec file: "Frame-rate: 100 Hz"; "Column 1: Start
  Time position in frames, e.g., 1018 -> 10.18 s"; column 2 end frame; column 4 F0 in Hz; column 5 frame
  power. The example shows frames with F0 = 0 but non-zero power before the first voiced frame. Whether
  frame n is the start or the centre of an analysis window is not specified. — `shared/datasets/rwc_annotations_archive_raw/rwc-annotations-archive-994499597853664890b517711f97df9f47c0358a/AIST_RWC-MDB_MELODY_specification.md`
- mirdata's RWC-Popular loader takes the time column as given (no half-frame shift). — [mirdata rwc_popular.py](https://github.com/mir-dataset-loaders/mirdata/blob/master/mirdata/datasets/rwc_popular.py)
- **MedleyDB (Bittner et al. 2014):**
  - Semi-automatic: "pYIN … on selected stems", then manual correction in Tony by five annotators (all
    with at least a bachelor's degree in music). "Each annotation was evaluated by one annotator and
    validated by another."
  - "When annotating the f0 curves, unvoiced vocal sounds, percussive attacks, and reverb tail were
    removed."
  - Hop 5.8 ms (256 samples at 44.1 kHz), time stamps at frame centres, first frame centred on 0.
  - Instrument activations are automatic: "No manual correction was performed on these activations."

  — [Bittner et al. 2014, MedleyDB](https://archives.ismir.net/ismir2014/paper/000322.pdf)
- vocadito f0 (Tony/pYIN, one annotator): most corrections "involved either removing f0 estimates in
  frames where no f0 was present (e.g. during consonants), or in adding missing f0 estimates for frames
  with low pitch". — [vocadito §2.2.1](https://arxiv.org/abs/2110.05580)
- **MIR-1K:** "manual annotations … include pitch contours in semitone, indices and types for unvoiced
  frames". For unvoiced labels, "the length and the shift of the frame are 40 ms and 20 ms,
  respectively". The singers were amateur. — [MIR-1K, Zenodo record](https://zenodo.org/records/3532216).
  This conflicts with SPICE, which says MIR-1K is annotated with pitch "at a granularity of 10 ms"
  **(snippet only)**. — [Gfeller et al., SPICE, arXiv 1910.11664](https://arxiv.org/abs/1910.11664)
- **iKala:** mirdata uses `TIME_STEP = 0.032` s for the human-labelled pitch. It places label i at
  `i*0.032 + 0.016` s, a frame-centre convention chosen by the loader. — [mirdata ikala.py](https://github.com/mir-dataset-loaders/mirdata/blob/master/mirdata/datasets/ikala.py)
- MDB-stem-synth's (resynthesised) annotation pipeline fills gaps "< 50 ms" and removes voiced segments
  "< 50 ms" from the tracker output before resynthesis. That is the granularity at which automatic
  voicing decisions were trusted. — [Salamon et al. 2017](https://archives.ismir.net/ismir2017/paper/000164.pdf)

### Inferences
- **Frame quantisation (derived):** if the true voicing onset is uniform within a hop h and the frame time
  is the correct reference point, the error is uniform on ±h/2, with SD h/√12.
  - AIST, h = 10 ms: max ±5 ms, SD 2.89 ms, P(|e| ≤ 3 ms) = 60%.
  - With a wrong start/centre convention, the error is uniform on [0, 10] ms (mean bias 5 ms) and
    P(|e| ≤ 3 ms) = 30%.
  - MedleyDB, 5.8 ms: max ±2.9 ms, SD 1.68 ms.
  - iKala, 32 ms: SD 9.2 ms.
  - MIR-1K, 20 ms shift: SD 5.8 ms.
- On "RWC-P AIST is known to about 5 ms": 5 ms is the *quantisation half-width*, not a measured precision.
  The actual error also includes:
  1. the annotator's judgment of where voicing starts, in an editor with 10 ms steps (no published
     figure);
  2. the start/centre convention (up to 5 ms systematic);
  3. CD-rip offset, solvable only via Goto's gap/signature, or by checking against the audio actually
     used;
  4. the voicing-vs-note-onset definition gap: for unvoiced-consonant syllables, F0 begins at the vowel,
     after the syllable onset; for voiced consonants, F0 may begin before the vowel, unlike Molina's rule.

  Items 2–4 are systematic and could exceed 3 ms on their own.
- F0 truths are therefore at best "voicing-onset truth to ±5 ms after convention calibration", which is
  insufficient to claim 3 ms. MedleyDB's 5.8 ms grid is the finest human-corrected vocal F0 grid found,
  and its convention is documented.

### Gaps
- No study found measures pYIN, CREPE or SWIPE voicing-onset error in ms at voicing boundaries
  (voicing is evaluated per frame as recall and false alarm, not as boundary timing).
- The AIST frame convention (analysis-window start vs centre) and the analysis window length are
  undocumented in the sources read.
- Orchset's annotation hop was not verified (mirdata reads times from file). Not vocal, so low
  priority.

## 5. Constructed or synthetic truth (resynthesis, singing synthesis, mixing isolated vocals)

### Takeaway
Analysis/resynthesis (MDB-stem-synth) is the only established method that makes vocal F0 and voicing
truth exact by construction: the audio is regenerated from the annotation, so voicing boundaries are
known to the sample. The cost is realism. The synthesis is harmonic-only, mutes unvoiced segments and
fades voiced boundaries "within one signal period", which the authors say could affect the perception of
note onsets such as fricative-initial vocals. No study was found that uses SVS-generated singing
(DiffSinger, Vocaloid) as onset truth for evaluation. The related literature flows the other way
(transcription to label SVS data).

### Cited Findings
- **Salamon et al. 2017 (ISMIR):**
  - A pitch tracker's f0 drives "a wideband harmonic modelling algorithm that estimates … frequency,
    amplitude and phase of every harmonic". The stem is resynthesised, "resulting in an audio signal
    that perfectly matches the f0 curve", then mixed back into the multitrack.
  - Synthesis: "Frequencies are set to exact multiples of the f0 … Phases are incremented at each sample
    … At voiced segment boundaries harmonic amplitudes are faded out to zero within one signal period.
    Unvoiced segments are muted."

  — [Salamon et al. 2017, An analysis/synthesis framework for automatic f0 annotation of multitrack datasets](https://archives.ismir.net/ismir2017/paper/000164.pdf)
- Salamon et al. 2017, realism: "the resulting audio data do not reflect real-world data as reliably as
  the original mixes", though experiments show scores "to a great extent representative". Also: "The
  synthesis used in this study is purely harmonic, which affects the quality of the synthesis and could
  potentially affect the perception of note onsets (e.g., vocals with fricatives)." — [Salamon et al. 2017 §6](https://archives.ismir.net/ismir2017/paper/000164.pdf)
- MDB-stem-synth: 230 resynthesised solo stems from MedleyDB, released as "perfect f0 annotation";
  CC BY-NC 4.0. — [Zenodo 1481172](https://zenodo.org/records/1481172)
- ADC2004, an older MIREX melody set (20 excerpts, 369 s), mixes "Real recordings, synthesized voice and
  MIDI". — [MedleyDB 2014, Table 1](https://archives.ismir.net/ismir2014/paper/000322.pdf)
- Leveau et al. 2004: infinitely precise onset references exist only "in a very limited set of cases
  (e.g. synthesized music)". — [Leveau et al. 2004](https://archives.ismir.net/ismir2004/paper/000188.pdf)
- ROSVOT (ACL 2024) uses transcription to annotate real singing for SVS. An SVS model trained on purely
  transcribed annotations reaches 91% of the pitch accuracy of one trained on manual labels.
  **(snippet only)** — [Li et al. 2024, ROSVOT, arXiv 2405.09940](https://arxiv.org/abs/2405.09940)
- Molina et al. 2014 base their note-segmentation rules (ornaments and portamento not split) on
  "Vocaloid's approach". This uses a synthesiser's note model as the definition, not Vocaloid audio as
  truth. — [Molina et al. 2014](https://archives.ismir.net/ismir2014/paper/000298.pdf)

### Inferences
- Constructed truth can be exact to the sample for the event it constructs: the voicing on/off of
  resynthesised harmonic audio, or the rendered note/phoneme start of an SVS render. It is the only route
  to sub-3 ms truth. The open question is whether the constructed event matches what a listener (or a
  rhythm-game player) hears as the onset of a *real* sung note.
- Harmonic-only resynthesis removes consonant noise. Its "note onset" equals voicing onset by
  construction, which biases detectors toward the voicing definition and favours pitch-based detectors.
- Mixing isolated real a cappella over accompaniment does not create onset truth. It only preserves
  whatever truth the isolated vocal has (still human or F0 annotation).

### Gaps
- No paper found that evaluates vocal onset detection or note transcription on SVS-rendered vocals
  (DiffSinger/Vocaloid) with render-time truth, or that measures the realism gap at the onset level.
- The SVS rendering time grid (vocoder hop) and how exactly duration control places onsets were not
  researched.

## 6. Electroglottography (EGG) as a voicing-onset reference

### Takeaway
EGG gives a physical, per-cycle reference for glottal closure instants (GCIs). Against EGG, the best GCI
detectors have timing-error SD (IDA) of about 0.3–0.5 ms on speech, with 80–95% of detections within
±0.25 ms, and about 0.2–0.5 ms on singing, with 1–85% within ±0.25 ms depending on singer and algorithm.
The microphone–EGG delay has to be aligned per recording and drifts within recordings. *Voicing onset* is
not a GCI, though: vocal attack time (the lag between the sound-pressure and EGG onsets) changes sign
with onset type (hard vs breathy or aspirated). No open singing-song corpus with EGG was found.

### Cited Findings
- **Drugman et al. 2012 (IEEE TASLP; arXiv 2001.00473):** six speech+EGG databases (CMU ARCTIC BDL,
  JMK, SLT; RAB; KED TIMIT; APLAWD), 232 min, at 16 kHz.
  - Reference GCIs: "the greatest positive peaks in the differenced EGG signal". EGG must be
    "time-aligned with speech signals by compensating the delay", "done … by a manual verification for
    each database (inside which the delay is assumed to remain constant)".
  - Metrics: IDR (exactly one GCI per cycle); IDA (SD of timing error); "Accuracy to ± 0.25 ms".

  — [Drugman et al. 2012, Detection of glottal closure instants from speech signals: a quantitative review](https://arxiv.org/abs/2001.00473)
- Drugman et al. 2012, results:
  - Averaged over all databases (Fig. 9): IDA / accuracy within ±0.25 ms are HE 0.676 ms / 39.7%,
    DYPSA 0.448 / 71.9%, ZFR 0.422 / 57.9%, SEDREAMS 0.340 / 80.8%, YAGA 0.340 / 83.4%.
  - Per database (Table II): SEDREAMS IDR 98.08–99.29%, IDA 0.30–0.45 ms, ±0.25 ms 80.78–94.65%. YAGA
    ±0.25 ms 81.05–95.14%.
  - "Some discrepancy is expected even if the GCI methods identify the acoustic events with high
    accuracy, since the delay between the speech signal, recorded by the microphone, and the EGG does
    not remain constant during recordings."

  — [Drugman et al. 2012](https://arxiv.org/abs/2001.00473)
- **Singing: Babacan et al. 2013 (Interspeech):**
  - Data: LYRICS database, 13 trained singers (baritones, counter-tenors, sopranos), with synchronous EGG
    and a B&K 4165 microphone at 50 cm. Tasks were sustained vowels, crescendos-decrescendos, arpeggios
    and glissandos.
  - Ground truth: dEGG peak picking, with no manual correction; "mean total error across the 437 accepted
    singing samples is 0.14%".
  - Alignment: per recording, by the mode of the GCI-to-reference distances. Cross-correlation of dEGG
    with the LP residual "yielded highly inaccurate results".
  - Results (Table 1), as IDR / IDA / share within ±0.25 ms:
    - SEDREAMS: 97.19% / 0.33 ms / 51.38% (baritone), 96.86 / 0.32 / 61.93 (counter-tenor), 95.09 /
      0.34 / 62.46 (soprano).
    - YAGA: counter-tenor 94.84 / 0.20 / 84.99.
    - DYPSA: soprano 64.30 / 0.31 / 65.29.
    - ZFR: 1.10–15.75% within ±0.25 ms.
  - "In terms of accuracy, none of the algorithms reach the level of performance that would be expected
    in speech."

  — [Babacan et al. 2013, A quantitative comparison of GCI estimation algorithms on a large variety of singing sounds](https://www.isca-archive.org/interspeech_2013/babacan13_interspeech.pdf)
- **Vocal attack time (VAT):** "the time lag between the growth of sound pressure (SP) and
  electroglottographic (EGG) signals at vocal initiation". Watson et al. (2016) recorded 55 female and
  57 male speakers. The mean VAT for aspirated "hallways" was greater than for unaspirated /ɑ/ and
  "always". — [Watson, Baken & Roark 2016, J Voice, PMID 25795369](https://pubmed.ncbi.nlm.nih.gov/25795369/)
- Normative VAT, 57 F and 55 M, computed from SP/EGG cross-correlation: "Adjusted mean VAT values were
  significantly shorter for females than for males". The abstract gives no ms values. — [Roark et al. 2012, J Voice, PMID 21524562](https://pubmed.ncbi.nlm.nih.gov/21524562/)
- VAT was validated against high-speed videoendoscopy; the "intersignal time delay … varies with vocal
  attack characteristics". — [Orlikoff et al. 2009, J Voice, PMID 18083343](https://pubmed.ncbi.nlm.nih.gov/18083343/)
- Negative VAT denotes a glottal (hard) attack, where folds contact before sound pressure rises. Mean VAT
  was longest for breathy and negative for hard attack. **(snippet only: Baken & Watson 2019; Lee 2010
  thesis; unverified)**
- Singing datasets with EGG:
  - A 2026 JSLHR study used 240 sung samples from 11 singers with synchronised audio+EGG; availability
    unknown. **(snippet only)** — [JSLHR 2026](https://pubs.asha.org/doi/10.1044/2026_JSLHR-25-01016)
  - An OSF speech (not singing) EGG + audio + intraoral pressure set, 14 subjects, CC BY 4.0.
    **(snippet only)** — [YorVoice catalogue](https://catalogue.yorvoice.york.ac.uk/catalogue/CUQIW2IP)
  - VocalSet's record does not mention EGG. **(snippet only)** — [VocalSet Zenodo](https://zenodo.org/records/1193957)

### Inferences
- EGG can time *a given glottal cycle* to about 0.3 ms. But "the onset of a sung note" maps onto a
  sequence of cycles whose contact amplitude grows gradually. Which cycle counts as first is a threshold
  choice, worth up to one glottal period (about 2–10 ms for f0 of 100–500 Hz). VAT shows that the
  acoustic onset and the EGG onset differ in sign and size with onset type. EGG therefore sharpens
  *voicing* onset only after a definitional choice is made, and it says nothing about unvoiced consonant
  onsets.
- EGG needs a contact sensor on the singer. It cannot be retrofitted to commercial songs, so it can only
  validate other truth methods on purpose-made recordings.

### Gaps
- VAT magnitudes in ms (means/SDs by onset type) were not obtained from the primary papers.
- No public song-singing (lyrics, accompaniment) corpus with synchronised EGG was found. Dagstuhl
  ChoirSet's larynx microphones and Ternström/Herbst lab datasets were not checked.

## 7. Cross-cutting: can any truth of a sung note's onset be known to 3 ms?

### Takeaway
Not for real sung notes, on current evidence. Every truth source that uses real singing either has a
documented resolution coarser than 3 ms or no measured precision at all:
- human note annotation: validated only at 50 ms;
- human phoneme labelling: about 6–11 ms implied SD in speech;
- forced alignment: about 12–23 ms medians;
- F0 grids: 10 ms for AIST, with SD 2.9 ms from quantisation alone, plus convention and definition bias.

Sub-ms references exist only for the physical glottal events EGG measures, and for audio constructed
from its annotation (resynthesis or SVS). Neither is the perceived onset of a real sung note.

### Cited Findings
- Human onset disagreement is signal-dependent: 2.5–3.9 ms mean for sharp solo attacks, 10–28 ms for
  complex or slow material. — [Leveau et al. 2004](https://archives.ismir.net/ismir2004/paper/000188.pdf)
- Singing-note onsets carry definitional disagreement: lyric start vs pitch start, and vowel start for
  l/m/n + vowel. — [vocadito](https://arxiv.org/abs/2110.05580); [Molina et al. 2014](https://archives.ismir.net/ismir2014/paper/000298.pdf)
- Singing-corpus note boundaries are tied to *syllable* boundaries (Opencpop), which differs from
  Molina's vowel-start rule. — [Opencpop](https://arxiv.org/abs/2201.07429)
- Best speech phone boundaries: 73% within 5 ms between labellers in one German study, likely inflated
  by shared pre-segmentation. — [Wesenick & Kipp 1996](https://www.isca-archive.org/icslp_1996/wesenick96b_icslp.pdf)
- EGG/GCI precision is about 0.3 ms SD, but the acoustic–EGG delay drifts within recordings. — [Drugman et al. 2012](https://arxiv.org/abs/2001.00473); [Babacan et al. 2013](https://www.isca-archive.org/interspeech_2013/babacan13_interspeech.pdf)

### Inferences
- A rigorous "cannot be done" argument has three legs:
  1. **Definition:** the onset event itself differs across conventions by the length of a consonant or
     transient, which is a systematic per-note difference, before any measurement noise.
  2. **Measurement:** no human or automatic method has demonstrated sub-5 ms agreement on sung onsets.
     Speech phone boundaries reach about 87% within 10 ms only in read speech.
  3. **Grid:** the only real-song vocal truth (AIST) is on a 10 ms grid with undocumented frame
     convention, giving 60% within 3 ms at best from quantisation alone.

  A 3 ms claim would need a single explicit onset definition (for example, first voiced frame or vowel
  onset), *and* a truth constructed to that definition (resynthesis or SVS render), *and* a measured
  realism gap.
- A feasible project path: report vocal-onset results at 5/10/20/50 ms tolerances per invariant 6, label
  vocal truth with its definition (voicing onset vs syllable onset), and treat 3 ms only on constructed
  (resynthesised) vocals. Whether the constructed onsets transfer to real songs remains unproven.

### Gaps
- No paired-annotator onset-difference distribution for sung notes exists in the sources found. This
  is the single measurement that would settle the human-truth floor (two annotators, one written
  definition, independent clicks, report SD and share within 3/5/10 ms).
