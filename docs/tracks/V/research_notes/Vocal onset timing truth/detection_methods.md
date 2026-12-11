# Detection methods for sung-note / vowel onsets, and their measured accuracy at tight tolerances

Scope: detectors and refiners for the onset of sung notes and vowels, used alone or on a separated vocal stem.
Project baseline for comparison: Basic Pitch notes timed by SuperFlux on the BS-RoFormer vocal stem give F1 of about 0.2 at 10 ms, with a 95th-percentile error of about 34 ms, against RWC-P hand-adjusted F0 voicing onsets.

Verification tags used below:
- **[full text]**: I read the number in the paper or repository itself.
- **[secondary]**: the number comes from a later paper that quotes the original.
- **[abstract/snippet]**: only the abstract or a search snippet was seen.

Licences were read from the GitHub API (`license.spdx_id`) or from the repository's own LICENSE or README on 2026-12-10.

---

## 1. Pitch trackers and their voicing decisions as onset detectors (frame rate, voicing accuracy, boundary precision, licences)

### Takeaway
None of the trackers I checked publishes how far its voiced/unvoiced boundary falls from a reference onset, in milliseconds. The available numbers are:
- frame-level voicing error (VDE);
- voicing recall at a fixed false-alarm rate;
- raw pitch accuracy.

Frame-based neural trackers run at a 10 to 32 ms hop, so a voicing boundary is quantised to the hop unless it is refined. On singing measured against an EGG reference (10 ms frames), Praat had the lowest voicing error (VDE 0.81 %) and RAPT was next (1.05 %). Licences are mostly permissive. The exceptions are:
- Praat and Parselmouth: GPL-3.0.
- The pYIN Vamp plugin: GPL-2.0.
- PESTO: LGPL-3.0.
- madmom: its models are CC BY-NC-SA 4.0, which matters for SuperFlux and CNN onset models taken from madmom.

### Cited Findings

**Frame rate, voicing mechanism and licence, per tracker**

- **pYIN, librosa implementation.** `librosa.pyin` defaults to `frame_length=2048` with `hop_length=None`; the docstring sets the hop to `frame_length // 4` = 512 samples, which is 23.2 ms at the default 22.05 kHz. Voicing comes from an HMM, with `switch_prob=0.01`, `no_trough_prob=0.01` and `max_transition_rate=35.92`. librosa is licensed ISC. [full text] — [librosa pitch.py](https://github.com/librosa/librosa/blob/main/librosa/core/pitch.py); [librosa repo, ISC](https://github.com/librosa/librosa)
- **pYIN, original Vamp plugin (used by Tony).** Preferred block size 2048, preferred step size 256 (5.8 ms at 44.1 kHz). Licence GPL-2.0. [full text] — [c4dm/pyin PYinVamp.cpp](https://github.com/c4dm/pyin/blob/master/PYinVamp.cpp); [c4dm/pyin, GPL-2.0](https://github.com/c4dm/pyin)
- **pYIN paper.** Mauch & Dixon, "pYIN: A fundamental frequency estimator using probabilistic threshold distributions", ICASSP 2014, pp. 659–663. The candidate set of pYIN always has higher pitch recall than any single YIN threshold. I did not retrieve the voicing recall or false-alarm figures. [abstract/snippet] — [QMRO record](https://qmro.qmul.ac.uk/xmlui/handle/123456789/6040?show=full); [PDF (not read)](https://core.ac.uk/download/30696897.pdf)
- **CREPE.** Uses a 10 ms hop by default (`--step-size`, in ms). Its third output column is "voicing confidence". Optional Viterbi smoothing. Code licence MIT. [full text] — [marl/crepe README](https://github.com/marl/crepe)
- **torchcrepe.** The README example uses a 5 ms hop (`hop_length = sr/200`). Voicing comes from a "periodicity" output. Recommended masking: median-filter periodicity over a 15 ms window, then threshold at 0.21. A Hysteresis threshold and a Silence threshold (−60 dB) are also provided. Licence MIT. [full text] — [torchcrepe README](https://github.com/maxrmorrison/torchcrepe)
- **CREPE voicing, as measured by the SPICE authors.** Voicing recall rate (VRR) at a 10 % voicing false-alarm rate on MIR-1k: CREPE tiny 88.9 %, CREPE full 84.6 %. RPA on MIR-1k: 90.7 % (tiny) and 90.1 % (full). [full text] — [Gfeller et al. 2020, SPICE, IEEE TASLP (arXiv 1910.11664)](https://arxiv.org/abs/1910.11664)
- **SPICE.**
  - Input at 16 kHz with a CQT hop of 512 samples, which is "one CQT frame every 32 ms".
  - A confidence head decides voicing.
  - VRR at 10 % false alarm on MIR-1k: 86.8 % (2.38M-parameter model) and 90.5 % (180k).
  - RPA: MIR-1k 90.6 % / 90.4 %, MDB-stem-synth 89.1 % / 87.9 %.
  - In the same table SWIPE scores RPA 86.6 % on MIR-1k and 90.7 % on MDB-stem-synth.
  - Licence of the published model: not verified (the TF Hub / Kaggle page could not be read).

  [full text for numbers] — [SPICE, arXiv 1910.11664](https://arxiv.org/abs/1910.11664)
- **SWIPE implementations.**
  - Kyle Gorman's C implementation of Camacho's SWIPE′: MIT. [full text] — [kylebgorman/swipe](https://github.com/kylebgorman/swipe)
  - SPTK (contains SWIPE and RAPT): Apache-2.0. [full text] — [sp-nitech/SPTK](https://github.com/sp-nitech/SPTK)
  - pysptk wrapper: MIT "Expat". [full text] — [r9y9/pysptk LICENSE.md](https://github.com/r9y9/pysptk)
- **REAPER (Google).**
  - Estimates epochs (GCIs), voicing state and F0 together.
  - Voicing uses a "pseudo-probability of voicing onset" (forward delta of lowpassed energy) and of offset (backward delta). The cost of a voicing state change is "modulated by the probability of voicing onset and offset" inside the dynamic programming.
  - It is designed for studio-quality speech. Phase distortion should be avoided; the built-in rumble filter is a symmetric (zero-phase) FIR.
  - Sample rates below 16 kHz give "increasingly coarse quantization of the results".
  - Licence Apache-2.0.

  [full text] — [google/REAPER README](https://github.com/google/REAPER)
- **Praat.** The source is GPL-2.0-or-later or GPL-3.0-or-later per file, but "the whole of Praat is distributed under the General Public License, version 3 or later". Parselmouth (the Python bindings) is GPL-3.0. [full text] — [praat/praat.github.io README](https://github.com/praat/praat.github.io); [Parselmouth](https://github.com/YannickJadoul/Parselmouth)
- **RMVPE.**
  - The paper uses 16 kHz audio, 256 mel bins and a hop of 320 samples (20 ms).
  - Robustness at 0 dB SNR noise on MIR-1K, average RPA: PYIN 52.98 %, CREPE 81.16 %, HARMOF0 77.07 %, JDC 74.92 %, RMVPE (trained on the mixture) 93.60 %.
  - Polyphonic RPA (Table 1): PYIN 77.29 / 63.85 / 59.69 % on MIR-1K / MIR-ST500 / Cmedia.
  - Repo Dream-High/RMVPE: Apache-2.0.
  - The widely used `rmvpe.pt` / `rmvpe.onnx` weights live in the RVC Hugging Face repo, tagged `license:mit`.
  - The yxlllc/RMVPE fork trains on data "统一精度到 10ms 一帧" (unified to 10 ms per frame) and has no licence file.

  [full text] — [Wei et al. 2023, RMVPE, arXiv 2306.15412](https://arxiv.org/abs/2306.15412); [Dream-High/RMVPE](https://github.com/Dream-High/RMVPE); [HF lj1995/VoiceConversionWebUI](https://huggingface.co/lj1995/VoiceConversionWebUI); [yxlllc/RMVPE](https://github.com/yxlllc/RMVPE)
- **FCPE (torchfcpe).** 16 kHz with `hop_size: 160` (10 ms). Its V/UV decision uses `threshold` with a default of 0.006. Weights are shipped in the repo at `torchfcpe/assets/fcpe_c_v001.pt`. Licence MIT. I found no published voicing or boundary accuracy. [full text] — [CNChTu/FCPE](https://github.com/CNChTu/FCPE)
- **PESTO.**
  - Step size is user-set in ms (`-s`; the README examples use 5, 10 and 20 ms), and a streaming mode is available.
  - It outputs a confidence per frame.
  - RPA: MIR-1K 96.1 % and MDB-stem-synth 94.6 % when trained on MIR-1K, with 28.9k parameters. The supervised CREPE scores 97.8 % and 96.7 % in the same table.
  - Repo licence LGPL-3.0. Weights `pesto/weights/mir-1k.ckpt` and `mir-1k_g7.ckpt` are in the repo; no separate weight licence was found.

  [full text] — [Riou et al. 2023, PESTO, arXiv 2309.02265](https://arxiv.org/abs/2309.02265); [SonyCSLParis/pesto](https://github.com/SonyCSLParis/pesto)
- **HarmoF0.** Defaults `sample_rate=16000`, `hop_length=160` (10 ms) and `frame_len=1024`. Checkpoints (`mdb-stem-synth.pth`, `mir-1k.pth`) are in the repo. Licence MIT. [full text] — [WX-Wei/HarmoF0 pitch_tracker.py](https://github.com/WX-Wei/HarmoF0)
- **Basic Pitch.**
  - `AUDIO_SAMPLE_RATE = 22050`, `FFT_HOP = 256` (11.6 ms, 86 frames per second).
  - Note post-processing removes notes shorter than about 120 ms.
  - On the Molina vocal set (38 tracks) the note F-measure without offsets (onset within 50 ms, pitch within a quarter tone) is Fno 0.52. With offsets, F is 0.35. Frame accuracy is 0.63.
  - Licence Apache-2.0, with saved models in the repo.

  [full text] — [Bittner et al. 2022, arXiv 2203.09893](https://arxiv.org/abs/2203.09893); [spotify/basic-pitch constants.py](https://github.com/spotify/basic-pitch/blob/main/basic_pitch/constants.py)
- **Other tools seen while checking licences.** [full text, repository metadata] — [omnizart](https://github.com/Music-and-Culture-Technology-Lab/omnizart); [SOME](https://github.com/openvpi/SOME); [swift-f0](https://github.com/lars76/swift-f0); [penn](https://github.com/interactiveaudiolab/penn); [crepe_notes](https://github.com/xavriley/crepe_notes)
  - omnizart (includes vocal transcription): MIT.
  - openvpi/SOME (singing-oriented MIDI extractor): MIT.
  - SwiftF0: MIT.
  - PENN: MIT.
  - crepe_notes (CREPE to notes post-processing): GPL-3.0.
- **madmom.** Source code is BSD-style. "All model and data files are distributed under ... Creative Commons Attribution-NonCommercial-ShareAlike 4.0". This covers its CNN and RNN onset models, but not the SuperFlux algorithm itself, which needs no model file. [full text] — [CPJKU/madmom LICENSE](https://github.com/CPJKU/madmom)
- **COVAREP** (SEDREAMS and other GCI code): "does not have a single license" (see its documentation PDF). [full text] — [covarep LICENSE.txt](https://github.com/covarep/covarep)

**Measured voicing-decision accuracy on singing**

- **Babacan et al. (2013), measured against EGG.**
  - Data: a singing database with synchronous EGG (sustained vowels, crescendos, arpeggios; baritone, countertenor and soprano; laryngeal mechanisms M1 and M2).
  - Frame shift 10 ms for all methods. The reference pitch and voicing come from RAPT run on the EGG, checked by hand.
  - VDE (the share of frames with a wrong V/UV decision): PRAAT 0.81 %, RAPT 1.05 %, SRH 1.28 %. YIN and STRAIGHT were scored with RAPT's V/UV decisions; STRAIGHT's own decisions gave VDE "higher than 30 %".
  - The authors conclude that "PRAAT, followed by RAPT, gives the best determination of voicing boundaries".

  [full text] — [Babacan et al., "A comparative study of pitch extraction algorithms on a large variety of singing sounds", ICASSP 2013 (arXiv 1912.12609)](https://arxiv.org/abs/1912.12609)
- **Kum et al. (2022) on Demucs + CREPE.** Note pseudo-labels from this chain were 3–4 % worse (COn, COnP, COnPOff on Cmedia) than from JDC-pitch. The authors attribute this to the separated stem holding "multiple vocal sources (e.g., chorus ensembles)", with CREPE "switching between different voices". [full text] — [Kum et al., ICASSP 2022, arXiv 2203.13422](https://arxiv.org/abs/2203.13422)

### Inferences
- VDE in Babacan et al. is counted over all frames of long sustained exercises, so it says little about error at the boundaries. A tracker can have VDE below 1 % and still be one or two frames (10–20 ms) off at every onset.
- **Quantisation by hop alone.** If a boundary is taken as the first voiced frame with no sub-frame interpolation, error is uniform within one hop: a standard deviation of hop/√12. That is about 2.9 ms at 10 ms (CREPE, FCPE, HarmoF0, RVC RMVPE), 5.8 ms at 20 ms (RMVPE paper, Yong 2023), 9.2 ms at 32 ms (SPICE) and 6.7 ms at 23.2 ms (librosa pyin default). This counts only the hop. Window centring and the analysis window length (CREPE 1024 samples at 16 kHz = 64 ms, librosa pyin 2048 at 22.05 kHz = 93 ms) add a systematic lead or lag. That lag is a timing bias to calibrate (project invariant 5).
- **Smoothing moves boundaries.** torchcrepe's 15 ms median filter, pYIN's HMM switch probability and REAPER's onset-modulated DP cost all shift voicing boundaries by design. Each needs its own bias measurement on the project's Tier A material.
- **Fit with the truth definition.** The RWC-P truth is an F0 voicing onset. Periodicity- or voicing-based detectors (pitch-tracker voicing, the first GCI or epoch) measure the same physical event. Spectral-flux ODFs (SuperFlux) respond to energy or spectral change, which for consonant-vowel syllables can come before the voicing onset.

### Gaps
- No paper found that reports the ms error of voicing onsets (start of voiced segments) for any pitch tracker against hand-marked or EGG onsets, on singing or speech. This is the key missing number.
- pYIN voicing recall and false-alarm numbers (Mauch & Dixon 2014) were not retrieved.
- No published accuracy found for FCPE's voicing decisions.
- SPICE model licence (TF Hub / Kaggle) is not verified.
- REAPER's default F0 frame interval and any REAPER-vs-EGG evaluation were not found.
- No measurement found of Praat PointProcess pulse timing against EGG.
- torchcrepe and CREPE weight licences were assumed to follow the MIT repo licence; I did not check a separate weights notice.
- Licences missing in the repos: JDC-note ([keums/icassp2022-vocal-transcription](https://github.com/keums/icassp2022-vocal-transcription)) and the Wang & Jang MIR-ST500 code ([york135/singing_transcription_ICASSP2021](https://github.com/york135/singing_transcription_ICASSP2021)) report no licence through the GitHub API, which means all rights reserved by default. The same holds for [jingjuSyllabicSegmentaion](https://github.com/ronggong/jingjuSyllabicSegmentaion) and [CPJKU/SuperFlux](https://github.com/CPJKU/SuperFlux) (the reference implementation repo).

---

## 2. Vowel onset point (VOP) detection in speech, and glottal closure instant (GCI) detectors

### Takeaway
Signal-processing VOP detectors place 51–62 % of VOPs within 10 ms and 59–79 % within 20 ms on clean read speech (TIMIT). The best published two-stage method (CWT followed by spectral-transition refinement) reaches 82 % within 10 ms, 88 % within 20 ms and an average deviation of about 7 ms. Conversational speech is about 3–15 points worse.

GCI detectors are measured against EGG at sub-millisecond scale:
- On speech, SEDREAMS and YAGA identify about 98 % of glottal cycles with a timing-error SD of about 0.36–0.38 ms.
- On singing, reliability falls sharply for high voices. ZFR fails badly in reliability (high false alarms; only 30 % IDR for baritones), and DYPSA misses 35 % of cycles for sopranos. SEDREAMS stays at 95–97 % IDR.

### Cited Findings
- **Average results on TIMIT (Tripathi & Rao, Table 3).** Share of VOPs within 10 / 20 / 30 / 40 ms, average deviation, missed and spurious rates:

  | Method | ≤10 ms | ≤20 ms | ≤30 ms | ≤40 ms | Avg. deviation | Missed | Spurious |
  |---|---|---|---|---|---|---|---|
  | COMB-ESM | 51 % | 59 % | 74 % | 90 % | ≈18 ms | 10 % | 6 % |
  | SE-GCI | 62 % | 79 % | 86 % | 91 % | ≈13 ms | 9 % | 5 % |
  | Proposed CWT+STM | 82 % | 88 % | 91 % | 92 % | ≈7 ms | 8 % | 3 % |

  [full text] — [Tripathi & Rao, "VOP detection for read and conversation speech using CWT coefficients and phone boundaries", arXiv 1908.08668](https://arxiv.org/abs/1908.08668)
  - COMB-ESM is Prasanna, Reddy & Krishnamoorthy, "Vowel onset point detection using source, spectral peaks, and modulation spectrum energies", IEEE TASLP 17(4), 2009, pp. 556–565. It combines the Hilbert envelope of the LP residual (excitation source), spectral peaks and modulation-spectrum energy.
  - SE-GCI is Vuppala, Yadav, Chakrabarti & Rao, "Vowel onset point detection for low bit rate coded speech", IEEE TASLP 20(6), 2012. It uses spectral energy (500–2500 Hz) in the 30 % of the glottal cycle around GCIs found by the zero-frequency filter.
  - Both sets of numbers are the 2019 re-implementation's results, not the original papers' own tables. [secondary for the 2009/2012 methods]
- **Bengali speech (same paper, Table 4).**
  - Read: COMB-ESM 44 / 63 / 78 / 87 % at 10 / 20 / 30 / 40 ms (average deviation 20 ms); SE-GCI 59 / 70 / 82 / 89 % (14 ms); proposed 75 / 81 / 88 / 89 % (13 ms).
  - Conversational: COMB-ESM 40 / 46 / 61 / 73 % (21 ms); SE-GCI 45 / 58 / 72 / 78 % (19 ms); proposed 72 / 79 / 83 / 85 % (15 ms).

  [full text] — [arXiv 1908.08668](https://arxiv.org/abs/1908.08668)
- **Stages of the proposed method.** CWT alone gives 52 / 65 / 78 / 91 % within 10–40 ms with 20 % spurious. The spectral transition measure gives 90 / 91 / 96 / 98 % but 70 % spurious. Combining them (snapping each CWT VOP to the nearest STM phone boundary on its left) gives the Table 3 result. [full text] — [arXiv 1908.08668](https://arxiv.org/abs/1908.08668)
- **Why 10 ms is harder than 20 ms.** "High energy voiced consonants are preceded by the vowels", which pulls detected VOPs away from the true ones. The authors also say existing methods "detect the majority of VOPs within 40 ms deviation". [full text] — [arXiv 1908.08668](https://arxiv.org/abs/1908.08668)
- **Origin of the excitation-source VOP method.** Prasanna & Yegnanarayana, "Detection of vowel onset point events using excitation information", Interspeech 2005, pp. 1133–1136: the Hilbert envelope of the LP residual, convolved with a Gaussian-windowed first-order difference. [abstract/snippet] — [ISCA archive](https://www.isca-archive.org/interspeech_2005/prasanna05_interspeech.html)
- **GCI review on speech (Drugman, Thomas, Gudnason, Naylor & Dutoit, IEEE TASLP 2012).**
  - Five methods (HE, DYPSA, ZFR, SEDREAMS, YAGA) evaluated on six EGG databases, 232 minutes in total, at 16 kHz.
  - Reference GCIs are the "greatest positive peaks in the differenced EGG signal", with the speech/EGG delay compensated by hand per database.
  - Metrics: IDR (one GCI per cycle), miss rate, false-alarm rate, IDA (SD of timing error, in ms) and the share of detections within ±0.25 ms.
  - Per-database ranges: SEDREAMS IDR 98.08–99.29 %; ZFR IDA 0.22–0.63 ms; DYPSA's false-alarm rate reaches 15.80 % on speaker RAB.
  - Approximate means across the six databases, computed from Table II by the fetch tool rather than by the paper (treat as approximate): SEDREAMS IDR ≈98.8 % and IDA ≈0.36 ms; YAGA ≈98.2 % / 0.38 ms; ZFR ≈95.4 % / 0.48 ms; DYPSA ≈94.5 % / 0.45 ms; HE ≈94.1 % / 0.69 ms.
  - Under additive noise, SEDREAMS and ZFR stay "almost unchanged up to 0dB of SNR". Under reverberation (T60 100–500 ms), all methods degrade, most between T60 100 and 200 ms; "ZFR appears to be the least sensitive".
  - The speech-to-EGG delay "does not remain constant during recordings".

  [full text via ar5iv] — [Drugman et al., "Detection of glottal closure instants from speech signals: a quantitative review", arXiv 2001.00473](https://arxiv.org/abs/2001.00473)
- **GCI detection on singing against EGG (Babacan et al., Interspeech 2013, Table 1).** Same metrics. Baritone, countertenor and soprano blocks:

  | Voice | Method | IDR | MR | FAR | IDA | within ±0.25 ms |
  |---|---|---|---|---|---|---|
  | Baritone | DYPSA | 98.67 % | 0.85 % | 0.47 % | 0.19 ms | 67.31 % |
  | Baritone | SEDREAMS | 97.19 % | 0.81 % | 2.00 % | 0.33 ms | 51.38 % |
  | Baritone | YAGA | 91.46 % | — | 7.95 % | 0.22 ms | — |
  | Baritone | ZFR | 29.63 % | — | 70.23 % | 0.48 ms | — |
  | Countertenor | DYPSA | 87.83 % | 11.17 % | — | — | — |
  | Countertenor | SEDREAMS | 96.86 % | — | — | 0.32 ms | — |
  | Countertenor | YAGA | 94.84 % | — | — | 0.20 ms | 84.99 % |
  | Soprano | DYPSA | 64.30 % | 35.50 % | — | — | — |
  | Soprano | HE | 77.47 % | — | — | — | — |
  | Soprano | SEDREAMS | 95.09 % | — | — | 0.34 ms | — |
  | Soprano | YAGA | 89.52 % | — | — | — | — |
  | Soprano | ZFR | 75.30 % | — | 22.34 % | — | — |

  - By laryngeal mechanism, ZFR scores 30.84 % IDR in M1 and 79.18 % in M2. DYPSA falls from 98.33 % in M1 to 74.03 % in M2.
  - The authors: "even the most accurate methods do not perform nearly as well as they do on speech signals", partly because "discontinuities are less significant in the LP residual … of singing signals, especially for higher-pitch voices".
  - The EGG reference marks had an accepted error of 0.14 % across 437 samples.

  [full text] — [Babacan, Drugman, d'Alessandro, Henrich & Dutoit, "A quantitative comparison of GCI estimation algorithms on a large variety of singing sounds", Interspeech 2013](https://www.isca-archive.org/interspeech_2013/babacan13_interspeech.html)
- **AutoVOT: a trained detector of a voicing-onset boundary at tight tolerance (speech).**
  - It predicts burst and voicing onset with a structured-prediction SVM and features at 1–5 ms resolution.
  - RMS VOT error: 8.66 ms (TIMIT complete), 5.18–5.28 ms (TIMIT core) and 7.74 ms (Big Brother corpus).
  - Agreement between automatic and manual measurement is "higher than inter-transcriber agreement".
  - The authors state that VOT work "would need precision on the order of 2–5 ms".
  - The cumulative-agreement curves are only in plots, so I did not copy within-5/10/15/20 ms percentages.
  - Software repo licence LGPL-3.0.

  [full text] — [Sonderegger & Keshet, "Automatic discriminative measurement of voice onset time", Interspeech 2010](https://www.isca-archive.org/interspeech_2010/sonderegger10_interspeech.html) ([PDF](https://keshet.net.technion.ac.il/files/2022/05/SondereggerKe10.pdf)); [mlml/autovot](https://github.com/mlml/autovot)

### Inferences
- **Speech VOP accuracy as an upper bound.** Clean speech VOP results (51–82 % within 10 ms) are far above the project's current 0.2 F1 at 10 ms. Treat them as an optimistic bound: they are on clean, close-miked read speech, the truth there is a phonetic VOP label, and no study has run them on singing or separated stems.
- **A possible refiner.** GCI detectors give sub-ms timing once a cycle is detected. The first reliably detected GCI after a coarse onset estimate is a candidate refiner for an F0-voicing-onset truth. Its weak points:
  - high voices (soprano IDR drops for DYPSA and HE);
  - reverberation;
  - the first cycles of a phonation, which are low-amplitude and irregular. No study was found that measures the first GCI of a phonation specifically.
- **ZFR caution.** ZFR's reliability on low male singing (30 % IDR) argues against it as the only source; SEDREAMS was the most consistent across singers.
- **Reverb in stems.** Separated stems keep the original mix's reverb (and separators add artefacts). Drugman's finding that all GCI methods degrade from T60 = 100 ms is directly relevant, but it was measured with simulated room reverb, not separation residue.

### Gaps
- The original tables of Prasanna et al. (2009), including the noise-robustness experiments, and of Vuppala et al. (2012) were not retrieved. The numbers above are from the 2019 re-implementation.
- No study found of a zero-frequency-filtering VOP accuracy at 10 / 20 / 40 ms that I could verify.
- No study found of GCI or VOP detection on separated singing stems.
- No study found that measures how far the first GCI after silence (phonation onset) lies from a hand-marked voicing onset.

---

## 3. Singing-specific onset and note detection: onset F1 at 50 ms and any finer tolerance

### Takeaway
Nearly every singing-transcription paper reports onset F1 only at ±50 ms (COn, the mir_eval default). Some report a looser 100 ms, because "singing onsets are soft". Results at 50 ms:
- ISMIR2014 / Molina monophonic set: COn F1 rises from about 0.66 (Tony) to about 0.93 (Yong et al. 2023).
- Polyphonic pop after separation (MIR-ST500, Cmedia): about 0.56–0.78.

The only singing onset results at a tolerance tighter than 50 ms are Rong Gong's jingju a cappella work at ±25 ms: about 75–78 % F1 blind, and about 83 % when the score's syllable durations are used. No singing study reports F1 at 5, 10 or 20 ms.

### Cited Findings

**Datasets, metrics and how annotators mark onsets**

- **Molina et al. (2014), ISMIR.** Introduced the cross-annotated ISMIR2014 dataset and the COnPOff / COnP / COn measures. Correct onset means ±50 ms; offset means ±20 % of the note's duration or ±50 ms, whichever is larger; pitch means ±50 cents.
  - Annotation rule: onsets are placed "at the beginning of voiced segments and in each clear change of pitch or phoneme". For voiced consonant plus vowel (/l/, /m/, /n/ + vowel), "the onset is not placed at the beginning of the consonant but at the beginning of the vowel".
  - All three systems compared (Gómez & Bonada, Ryynänen 2008, Melotranscript) had about 20 % of notes with a wrong onset (OBOn). The authors conclude that "onset detection within a range of ±50ms is very restrictive in the case of singing voice with lyrics, since many onsets are not clear even for an expert musician".

  [full text] — [Molina, Barbancho-Pérez, Gómez-Gutiérrez & Tardón, "Evaluation framework for automatic singing transcription", ISMIR 2014](https://archives.ismir.net/ismir2014/paper/000298.pdf)
- **Toh, Zhang & Wang (2008), ISMIR.** Onsets were marked by ear and then "at positions where the wave form was first observed to follow a periodic structure"; consonant noise and portamento do not count. That is a voicing-onset definition.
  - Data: 18 pop songs from 4 singers, with 1,127 onsets (560 for training, 567 for testing).
  - Supervised GMM detection functions (MFCC, LPCC, ERB bands) with feature-level and decision-level fusion, tested at a 50 ms tolerance.
  - Fused result: P 86.5 % / R 83.9 % / F 85.2 %. MFCC alone: F 79.0 %. The best baseline (equal-loudness change) scored F 71.0 %. The phase-based and pitch-based ODFs "perform badly because the singing voice's pitch track is very unstable".
  - They cite the MIREX 2007 best solo-singing onset F of 51.0 %.

  [full text] — [Toh, Zhang & Wang, "Multiple-feature fusion based onset detection for solo singing voice", ISMIR 2008](https://smcnus.comp.nus.edu.sg/archive/pdf/2007-2008/2008_Multiple-Feature_Fusion_based_Onset_Detection_for_Solo_Singing_Voice.pdf)
- **Chang & Lee, ICASSP 2014 (arXiv 2016).** A correntropy detection function with paired onset and offset kernel fitting, at a 5 ms hop.
  - Data from Heo et al.: about 13 minutes, 15 singers, 1,567 onsets.
  - At ±50 ms: male P 80.9 / R 80.1 / F 80.3; female F 91.4; total P 81.1 / R 80.2 / F 80.6.
  - They cite the best MIREX 2012 singing-class F as 55.9 %.
  - Heo et al. and the other baselines appear only in a bar chart.

  [full text] — [Chang & Lee, "A pairwise approach to simultaneous onset/offset detection for singing voice using correntropy", arXiv 1603.06065](https://arxiv.org/abs/1603.06065)
- **Fu & Su (2019), ISMIR.** Hierarchical classification networks, trained on TONAS (flamenco) and tested on ISMIR2014, at a 20 ms hop.
  - Onset F1 with mir_eval defaults (50 ms): 0.786 for the best HCN2 ResNet-18 with features [S+, S−, Z]. Spectrogram X alone: 0.757. OON: 0.790.
  - Note F1 (COnPOff) on ISMIR2014: Ryynänen 0.308, Gómez & Bonada 0.398, SiPTH 0.415, Yang 0.421, Tony 0.520, proposed 0.594.
  - They cite the MIREX 2018 best singing-voice onset F1 as 61.94 %, "lower than the best results of other instrument classes by at least 10%".

  [full text] — [Fu & Su, "Hierarchical classification networks for singing voice segmentation and transcription", ISMIR 2019](https://archives.ismir.net/ismir2019/paper/000111.pdf)
- **SiPTH** is Molina, Tardón, Barbancho & Barbancho, "SiPTH: Singing transcription based on hysteresis defined on the pitch-time curve", IEEE/ACM TASLP 2015. Its COnPOff of 0.415 on ISMIR2014 is as quoted by Fu & Su. [secondary] — [Fu & Su 2019](https://archives.ismir.net/ismir2019/paper/000111.pdf)
- **Tony / pYIN-notes (Mauch et al., TENOR 2015).**
  - Tony COnPOff on ISMIR2014 is 0.520. [secondary, Fu & Su]
  - Tony COn F on ISMIR2014 is 0.6645 at 50 ms and 0.7877 at 100 ms. [secondary] — [Yong et al. 2023, arXiv 2304.05917](https://arxiv.org/abs/2304.05917)
  - The Tony paper itself was not reachable (code.soundsoftware.ac.uk refused the connection). [abstract/snippet] — [Tony project page](https://sonicvisualiser.org/tony)
- **VOCANO (Hsu & Su, ISMIR 2021).** Demucs separation, then Patch-CNN pitch and a note-segmentation CNN with virtual adversarial training. Onset-only F1 at 50 ms (Table 1):

  | Test set | Model | Onset F1 |
  |---|---|---|
  | ISMIR2014 (monophonic) | PyramidNet, MIR-1K unlabeled | 84.04 |
  | ISMIR2014 (monophonic) | ResNet, no VAT | 82.01 |
  | Cmedia (polyphonic, separated) | — | 55.68–64.56 |
  | DALI-test (automatic labels) | — | 26.68–32.87 |

  - Code licence MIT.

  [full text] — [Hsu & Su, "VOCANO", ISMIR 2021 (Zenodo 5624383)](https://zenodo.org/records/5624383); [B05901022/VOCANO](https://github.com/B05901022/VOCANO)
- **Wang & Jang (2021), MIR-ST500.**
  - 500 Chinese pop songs, more than 160,000 notes, annotated by non-experts. Official split: songs 1–400 for training, 401–500 for testing. Spleeter is used for separation. [abstract/snippet] — [york135 repo](https://github.com/york135/singing_transcription_ICASSP2021)
  - Their EfficientNet baseline ("EFN") on the MIR-ST500 test set: COn 75.44, COnP 66.63, COnPOff 45.78. On Cmedia: COn 76.40, COnP 60.77, COnPOff 35.13. [secondary, Kum et al. 2022 Table 4] — [arXiv 2203.13422](https://arxiv.org/abs/2203.13422)
  - The original paper PDF host refused the connection.
- **JDC-note (Kum, Lee, Kim, Kim & Nam, ICASSP 2022).**
  - Trained on pseudo-labels from frame-level vocal pitch (JDC-pitch), with a noisy-student scheme.
  - At 50 ms (mir_eval): on MIR-ST500, COn 76.18, COnP 69.74, COnPOff 42.23 (L+U). On Cmedia, COn 75.97, COnP 66.11, COnPOff 40.20.
  - In the same Cmedia table, VOCANO scores COn 64.56 and a rule-based baseline "HZ" scores 63.63.
  - The repo reports no licence.

  [full text] — [arXiv 2203.13422](https://arxiv.org/abs/2203.13422); [keums/icassp2022-vocal-transcription](https://github.com/keums/icassp2022-vocal-transcription)
- **MusicYOLO (Wang et al., IEEE/ACM TASLP 2022).**
  - Treats note onset and offset localisation as YOLOX object detection on the spectrogram. Repo licence Apache-2.0. [abstract/snippet for method; full text for licence] — [xk-wang/MusicYOLO](https://github.com/xk-wang/MusicYOLO)
  - Retrained by Yong et al. on ISMIR2014: COn 0.9176 at 50 ms and 0.9456 at 100 ms. [secondary] — [arXiv 2304.05917](https://arxiv.org/abs/2304.05917)
  - On ROSVOT's in-domain test: COn 82.2 clean and 79.7 noisy. [secondary] — [arXiv 2405.09940](https://arxiv.org/abs/2405.09940)
- **Yong, Su & Nam (2023), phoneme-informed note-level singing transcription, ICASSP 2023.**
  - Input: 80-bin log-mel at 16 kHz with a 320-sample hop (20 ms). A TIMIT-trained phoneme classifier is fused with the note model. Onset labels are smoothed to 100 ms.
  - On ISMIR2014:

    | System | COn F @ 50 ms | COn F @ 100 ms |
    |---|---|---|
    | Tony | 0.6645 | 0.7877 |
    | Omnizart | 0.7951 | 0.8843 |
    | MusicYOLO (retrained) | 0.9176 | 0.9456 |
    | Proposed | 0.9305 (P 0.9448 / R 0.9188) | 0.9506 |

  - Proposed COnPOff: 0.7728 on ISMIR2014 and 0.8303 on SSVD v2.0.
  - "Re-onsets" are defined as onsets within 20 ms of the previous note's offset.
  - The paper does not analyse onset timing error. Repo licence MIT.

  [full text via ar5iv] — [arXiv 2304.05917](https://arxiv.org/abs/2304.05917); [seyong92 repo](https://github.com/seyong92/phoneme-informed-note-level-singing-transcription)
- **ROSVOT (Li et al., ACL 2024).**
  - Mel hop of 128 samples at 24 kHz (≈5.3 ms). Boundary labels are smoothed with an 80 ms Gaussian; inference threshold 0.8. Note boundaries closer than 40 ms to a word boundary are removed.
  - Tolerance 50 ms (offsets: max(50 ms, 20 % of duration)). The paper reports no tolerance tighter than 50 ms.
  - In-domain COn F, clean / noisy (MUSAN noise):

    | System | Clean | Noisy |
    |---|---|---|
    | TONY | 67.5 | 49.2 |
    | VOCANO | 75.8 | 64.7 |
    | MusicYOLO | 82.2 | 79.7 |
    | Yong et al. (2023) | 92.0 | 88.5 |
    | ROSVOT | 94.0 | 93.8 |

  - Out of domain: on MIR-ST500, ROSVOT COn 72.1 against Gu et al. (2023) 78.1; on TONAS, 55.7 against 64.4.
  - Some ablation values are inconsistent between Table 1 and the appendix tables.
  - Code MIT. Checkpoints (ROSVOT, word-boundary model, RMVPE) are on Google Drive and "trained with M4Singer only". No separate weight licence is stated.

  [full text] — [Li et al., "Robust singing voice transcription serves synthesis", arXiv 2405.09940](https://arxiv.org/abs/2405.09940); [RickyL-2000/ROSVOT](https://github.com/RickyL-2000/ROSVOT)
- **Phoneme-aware onset detection on jingju (Gong & Serra, Interspeech 2018).**
  - A CNN jointly computes syllable and phoneme ODFs; a duration-informed HMM then decodes them, using coarse durations from the score.
  - Spectrogram hop 10 ms (window 46.4 ms); CNN context ±70 ms.
  - Tolerance τ = 25 ms. Onset F1: phoneme 75.2 ± 0.6 %, syllable 75.8 ± 0.4 %. A language-dependent HSMM forced-alignment baseline scored 44.5 % and 41.0 %.

  [full text] — [Gong & Serra, "Singing voice phoneme segmentation by hierarchically inferring syllable and phoneme onset positions", arXiv 1806.01665](https://arxiv.org/abs/1806.01665)
- **Score-informed syllable onsets (Pons, Gong & Serra, ISMIR 2017).**
  - Jingju a cappella: 39 recordings, 11 singers, 2,641 syllables. Hop 10 ms.
  - Syllable F at ±50 ms: late-fusion CNN 86.37 %, the Schlüter et al. CNN baseline 81.93 %, and the Obin et al. baseline 40.61 %.
  - In the error analysis, 71.42 % of errors come from score-performance mismatch.

  [full text via ar5iv] — [arXiv 1707.03544](https://arxiv.org/abs/1707.03544)
- **Efficient onset CNNs (Gong & Serra 2018), tolerance ±25 ms, hop 10 ms.**
  - Jingju solo singing: peak-picking F1 from 73.83 % to 78.24 % (BiLSTM-100); the baseline CNN scored 76.17 ± 0.77 %. With score-informed HMM decoding: 80.90–83.29 %.
  - On the Böck dataset (only 3 of its excerpts are solo singing): 83.04–87.07 %.
  - Code licence AGPL-3.0.

  [full text via ar5iv] — [Gong & Serra, "Towards an efficient deep learning model for musical onset detection", arXiv 1806.06773](https://arxiv.org/abs/1806.06773); [ronggong/musical-onset-efficient](https://github.com/ronggong/musical-onset-efficient)
- **Lyrics/phoneme alignment as an onset source.**
  - Teytaut & Roebel (Interspeech 2021): an RNN-CTC phoneme-to-audio aligner (PhAtt) has an average boundary imprecision of 16.3 ms on speech and 29.8 ms on singing. [abstract-page numbers] — [ISCA archive](https://www.isca-archive.org/interspeech_2021/teytaut21_interspeech.html)
  - A 2023 follow-up for very long recordings reports a median error "below 50 ms" for both voice types. [abstract/snippet] — [Doras, Teytaut & Roebel, Applied Sciences 2023](https://yteytaut.github.io/files/pdf/doras23_mdpi.pdf)
  - Gupta, Yılmaz & Li (ICASSP 2020): word-level lyrics alignment has a mean absolute error of 0.16–0.34 s on polyphonic audio. [full text via ar5iv] — [arXiv 1909.10200](https://arxiv.org/abs/1909.10200)

### Inferences
- **What COn tells us.** COn at 50 ms is near saturation on clean monophonic singing (0.93 at 50 ms against 0.95 at 100 ms for Yong et al.), so most matched onsets already fall within 50 ms. These papers give no evidence on the 5–20 ms band. The project has to measure that itself, for example by re-scoring the public checkpoints (VOCANO MIT, ROSVOT MIT, Yong et al. MIT, MusicYOLO Apache-2.0) on RWC-P at 5 / 10 / 20 / 50 ms.
- **Frame rates of the strong systems.** Most of the best note transcribers run at a 20 ms hop (Fu & Su, Yong et al.) and smooth onset labels over 80–100 ms (ROSVOT, Yong et al.). Their onset times are best treated as coarse selections to refine, not as measurements. That matches invariant 2: choose events with them, time events with a measuring stage.
- **Truth conventions.** Molina (vowel start after /l m n/) and Toh (first periodic waveform) define onsets in a way close to RWC-P's F0-voicing onset. Datasets that mark syllable onsets (jingju, lyrics alignment) instead mark consonant starts, which come earlier. Phoneme-aware models can separate the consonant onset from the vowel onset. Gong's phoneme ODF is the only work found that scores this at 25 ms.

### Gaps
- No singing onset paper found that reports F1 at 5, 10 or 20 ms, or a mean, median or SD of onset errors in ms for matched onsets. The exceptions are Teytaut's average imprecision for alignment (29.8 ms) and Gong's 25 ms F1.
- Heo et al. (the source of Chang & Lee's dataset) were not retrieved.
- The original MusicYOLO TASLP numbers were not retrieved (only re-trained figures from Yong et al. and ROSVOT).
- Gu et al. (2023) MIR-ST500 figures are known only through ROSVOT Table 6.
- The Mauch et al. 2015 Tony paper and the Wang & Jang 2021 paper could not be fetched (servers refused the connection).

---

## 4. Effect of source separation on vocal onset and transcription accuracy

### Takeaway
No study found compares vocal onset F1 directly on clean vocals, separated vocals and the mix, and none does so at tight tolerances. The indirect evidence points one way: separation helps compared with the raw mix but costs accuracy compared with clean vocals.
- Transcription on separated pop vocals scores well below the same systems on clean solo singing (onset F1 roughly 56–65 against 78–84 for VOCANO).
- Separated stems carry backing and chorus voices that make pitch trackers switch voices.
- An acoustic model run on separated vocals aligned lyrics much worse than one trained on the mix.
- The numbers that exist are confounded by dataset differences.

### Cited Findings
- **VOCANO pilot study.** A note model whose unlabeled data was polyphonic scored onset-offset-pitch F1 30.04 % on ISMIR2014. The same model trained with separation-processed data, and run with separation at inference, scored 68.38 %. The authors attribute the gap to domain mismatch.
  - Onset-only F1 for the same models: 78–84 on ISMIR2014 (clean monophonic) against 56–65 on Cmedia (polyphonic, Demucs-separated). The test sets differ.

  [full text] — [VOCANO, ISMIR 2021](https://zenodo.org/records/5624383)
- **Kum et al. 2022.** With Demucs + CREPE, note pseudo-labels were 3–4 % worse than with JDC-pitch run on the mix, because separated stems include "chorus ensembles" and CREPE "predicts discontinuous pitch contours switching between different voices". [full text] — [arXiv 2203.13422](https://arxiv.org/abs/2203.13422)
- **RMVPE.**
  - Trained on the mixture, it beats the same model trained on clean vocals under 0 dB noise: average RPA 93.60 % against 92.51 %. Under pub noise the gap is 86.26 % against 82.13 %.
  - On polyphonic test sets, PYIN's RPA falls from 77.29 % (MIR-1K) to 63.85 % (MIR-ST500) and 59.69 % (Cmedia).

  [full text] — [arXiv 2306.15412](https://arxiv.org/abs/2306.15412)
- **Jansson, Bittner, Ewert & Weyde (EUSIPCO 2019).** "Many current source separation systems tend to isolate all singing voices, and the resulting polyphonic signal can severely reduce the accuracy of pitch trackers." A stacked separate-then-F0 architecture was best on iKala. A search snippet says OA and RPA "considerably decrease for all three algorithms when applied to source separated instead of clean vocals". The numbers were not retrieved (the repository is behind a bot wall). [abstract/snippet] — [City repository record](https://openaccess.city.ac.uk/id/eprint/23669)
- **Lyrics alignment (Gupta, Yılmaz & Li, ICASSP 2020).** Mean absolute word alignment error:

  | Dataset | Wave-U-Net "vocal extracted" input | Best model trained on polyphonic audio |
  |---|---|---|
  | Mauch | 3.62 s | 0.21 s |
  | Hansen | 0.67 s | 0.16 s |
  | Jamendo | 0.39 s | 0.22 s |

  [full text via ar5iv] — [arXiv 1909.10200](https://arxiv.org/abs/1909.10200)
- **Noise as a proxy for separation residue (ROSVOT).** Adding MUSAN noise lowered COn at 50 ms:

  | System | Clean | Noisy |
  |---|---|---|
  | Tony (pYIN) | 67.5 | 49.2 |
  | VOCANO | 75.8 | 64.7 |
  | MusicYOLO | 82.2 | 79.7 |
  | ROSVOT (noise-augmented training) | 94.0 | 93.8 |

  [full text] — [arXiv 2405.09940](https://arxiv.org/abs/2405.09940)
- **Lyrics transcription.** A 2025 study notes that prior work found "separated vocals with Whisper for long-form transcription can cause significant degradation". This concerns lyrics, not timing. [abstract/snippet] — [arXiv 2506.15514](https://arxiv.org/abs/2506.15514)
- **Reverberation hurts GCI detectors.** Reverberation degrades all GCI methods, most between T60 = 100 and 200 ms. ZFR is the least sensitive. [full text] — [Drugman et al., arXiv 2001.00473](https://arxiv.org/abs/2001.00473)
- **Reverberation hurts singing pitch tracking.** The singing pitch study (Babacan et al. 2013) also tested reverberation: "all techniques exhibit a similar behavior, with an increase of GPE between 3 and 6%" as T60 went from 100 to 500 ms. It also reports "a substantial increase of GPE even when T60 is 100 ms". [full text] — [arXiv 1912.12609](https://arxiv.org/abs/1912.12609)

### Inferences
- **Training on the stem's domain.** The project times vocals on a BS-RoFormer stem. Two results point to training or adapting detectors on separated or noise-augmented vocals rather than clean a cappella: VOCANO's domain-mismatch result, and ROSVOT's robustness from noise augmentation.
- **Measure the stem effect directly.** This can be done in-project. Several datasets provide both the clean vocal and the mix: MIR-1K (left/right channels), iKala, MedleyDB stems, and the project's own Tier A. Running the same detector on clean, BS-RoFormer and mix inputs against one truth, at 5 / 10 / 20 / 50 ms, would give the clean-versus-separated-versus-mix comparison that the literature lacks.
- **Expected failure modes on stems.** Backing and chorus voices left in the stem are a likely source of voicing false alarms and voice switching (Kum et al.). Reverb tails mostly affect offsets and GCI reliability, less so voicing onsets. This last point is inferred, not measured.

### Gaps
- No paper found that reports onset F1, or onset timing error, for the same singing material as clean vocals, separated vocals and the mix.
- The Jansson et al. 2019 per-condition numbers were not retrieved.
- No data found on how much BS-RoFormer or other band-split separators specifically smear vocal attacks in time.

---

## 5. Musical onset detection literature on soft or slow onsets, MIREX singing-voice results, and why vocal onsets are hard

### Takeaway
In MIREX's onset task, solo singing voice has been the worst class for every algorithm since at least 2012. The best singing-class F-measure at the MIREX ±50 ms tolerance has stayed around 55–62 %, against about 87 % overall for the same CNN detector. The classic evaluation sets that define "pitched non-percussive" contain no singing at all (Bello and Dixon's PN set is solo violin). The singing subsets of the large onset datasets are tiny: 3 files in Böck's 2012 set, three excerpts in MIREX05. SuperFlux's maximum filter was designed for vibrato and cuts false positives "by up to 60%" on operatic voice. It still scores only about 61 % F in MIREX's singing class.

### Cited Findings
- **MIREX AOD, MIREX05 dataset, "Solo_Singing_Voice" class F-measure.** Values in %, taken from each year's "Results per Class" table:

  | Year | Results |
  |---|---|
  | 2012 | BK1 LogFiltSpecFluxOnline 55.86; BK2 offline 54.29; SB2 OnsetDetectorLL 55.76; SB1 OnsetDetector 53.70; others 19–27 |
  | 2013 | SB1 CNN 60.85; SB2 OnsetDetector 57.11; SB4 SuperFlux 51.92; SB3 LogFiltSpecFlux 42.22; QM Vamp onset detector 17.43 |
  | 2016 | SB3 CNNOnsetDetector 61.68; SB7 ComplexFlux 61.55; SB6 SuperFlux 60.62; LSY2 54.77; CC3 50.07; YF1 "SingingTracker" 26.91; QM 17.43 |
  | 2017 | SB8 CNNOnsetDetector 61.94; SB3 ComplexFlux 61.55; SB6 SuperFlux 60.62; BK2 LogFiltSpecFlux 56.14 |
  | 2018 | SB4 CNNOnsetDetector 61.94; SB7 ComplexFlux 61.55; SB6 SuperFlux 60.62; AR3 52.17 |

  - The same 2016 CNN detector (SB3) has an average F of 0.8732 over all classes; SuperFlux (SB6) has 0.8335.
  - Other 2016 classes for SB3: Solo_Drum 93.40, Poly_Pitched 94.29, Solo_Winds 77.93, Solo_Sustained_Strings 76.78.

  [full text] — [MIREX 2016 per class](https://nema.lis.illinois.edu/nema_out/mirex2016/results/aod/resultsperclass.html); [2016 summary](https://nema.lis.illinois.edu/nema_out/mirex2016/results/aod/summary.html); [2012](https://nema.lis.illinois.edu/nema_out/mirex2012/results/aod/resultsperclass.html); [2013](https://nema.lis.illinois.edu/nema_out/mirex2013/results/aod/resultsperclass.html); [2017](https://nema.lis.illinois.edu/nema_out/mirex2017/results/aod/resultsperclass.html); [2018](https://nema.lis.illinois.edu/nema_out/mirex2018/results/aod/resultsperclass.html). The pages' TLS certificate has expired; I fetched them with `curl -k`.
- **Earlier MIREX years, as quoted by other papers.** MIREX 2007's best solo-singing onset F was 51.0 % (cited by Toh et al. 2008), and MIREX 2012's best was 55.9 % (cited by Chang & Lee). Toh describes MIREX AOD's conditions as a 50 ms tolerance. [secondary] — [Toh et al. 2008](https://smcnus.comp.nus.edu.sg/archive/pdf/2007-2008/2008_Multiple-Feature_Fusion_based_Onset_Detection_for_Solo_Singing_Voice.pdf); [Chang & Lee](https://arxiv.org/abs/1603.06065)
- **The singing subset of MIREX05 is tiny.** It holds "only three excerpts" of solo singing voice. [full text via ar5iv] — [Gong & Serra 2018, arXiv 1806.06773](https://arxiv.org/abs/1806.06773)
- **Böck, Krebs & Schedl (ISMIR 2012).**
  - Dataset: 321 files and 27,774 raw onsets (25,966 after combining onsets within 30 ms). Only 3 files and 310 onsets are "Vocal".
  - Frames of 23 ms at a 10 ms hop (100 fps).
  - Evaluation window ±25 ms, chosen because it "gives more meaningful results" than ±50 ms.
  - Annotation: "marking the earliest time point at which a sound is audible by humans", refined with multi-resolution spectrograms.
  - Strict counting: two detections in one window count as one TP and one FP.

  [full text] — [Böck, Krebs & Schedl, "Evaluating the online capabilities of onset detection methods", ISMIR 2012](https://archives.ismir.net/ismir2012/paper/000049.pdf)
- **Dixon (DAFx 2006).**
  - The Bello et al. (2005) data has four classes: NP (119 onsets), PP (577), "PN — pitched non-percussion, in this case solo violin (93 onsets)" and CM (271). None of it is singing.
  - PN F-measures: SF 0.952, RCD 0.963, PD (Bello et al.'s result) 0.957, WPD 0.947. Tolerance 50 ms; hop 10 ms (window 2048 samples at 44.1 kHz).
  - On 106,054 piano onsets with precise times, the average absolute error of correctly detected onsets was 8.8 ms (SF), 9.3 ms (RCD), 9.6 ms (WPD), 10.3 ms (NWPD), 12.8 ms (CD) and 19.5 ms (PD).
  - Dixon notes that "the timing errors in hand-labelling are much greater than the errors we observe" (so they could not be compared on the hand-labelled data).

  [full text] — [Dixon, "Onset detection revisited", DAFx 2006](https://dafx.de/paper-archive/2006/papers/p_133.pdf)
- **SuperFlux (Böck & Widmer, DAFx 2013).**
  - Spectral flux on a log-filtered spectrogram, after a maximum filter along frequency; the difference is taken against a frame further back.
  - "for music with heavy use of vibrato (e.g., sung operas or string performances), the number of false positive detections can be reduced by up to 60% without missing any additional events".
  - Test sets: mixed audio (25,927 onsets), violin (7,677) and operatic solo voice (1,448).
  - The algorithm is causal, so it can run online.

  [abstract/snippet] — [DAFx archive](https://dafx.de/paper-archive/details/0oee-99Z88WL7pSo749gcA); [CPJKU/SuperFlux](https://github.com/CPJKU/SuperFlux)
- **Why singing onsets are hard, in the authors' own words.**
  - Toh 2008: singing is "a pitched non-percussive (PNP) instrument", "inherently inconsistent and prone to pitching and timing dynamics". Phase- and pitch-based ODFs fail because "the singing voice's pitch track is very unstable".
  - Molina 2014: many onsets "are not clear even for an expert musician"; pitch bends at note starts cause splits.
  - Yong 2023: onsets are "temporally soft", which motivates a 100 ms tolerance and 100 ms label smoothing.
  - Fu & Su 2019: singing is "arguably" the most challenging case.

  [full text] — [Toh 2008](https://smcnus.comp.nus.edu.sg/archive/pdf/2007-2008/2008_Multiple-Feature_Fusion_based_Onset_Detection_for_Solo_Singing_Voice.pdf); [Molina 2014](https://archives.ismir.net/ismir2014/paper/000298.pdf); [Yong 2023](https://arxiv.org/abs/2304.05917); [Fu & Su 2019](https://archives.ismir.net/ismir2019/paper/000111.pdf)

### Inferences
- **What the MIREX singing class actually measures.** It tests a handful of excerpts at ±50 ms with "earliest audible" annotation. Its 60 % ceiling mixes detection failures (legato pitch changes, vibrato false positives) with timing disagreement. It says nothing about 10 ms accuracy.
- **Fit of SuperFlux and CNN ODFs.** These detectors mark energy or spectral-change onsets, and their lag depends on frame rate (100 fps) and peak picking. A voicing-onset truth (RWC-P) is a different event. A per-detector systematic offset is expected, and some spread comes from the consonant-to-vowel interval varying from syllable to syllable. This is inferred, not measured for singing.
- **Ceiling from Dixon's piano result.** An onset detector at 100 fps, given exact truth and percussive onsets, still has 9–13 ms mean absolute error. Soft vocal onsets will do no better without sub-frame refinement.

### Gaps
- MIREX singing-class results at tolerances other than ±50 ms were not found.
- The number of singing onsets in MIREX05 was not confirmed from MIREX itself.
- The Bello et al. 2005 tutorial (IEEE TSAP 13(5)) was not read directly; only Dixon's re-use of its dataset was.
- The SuperFlux paper's per-dataset numbers (including the operatic voice set) were not retrieved.

---

## 6. Work that reports onset timing errors for singing (or voicing onsets) at 5–20 ms, or MAD / SD in ms

### Takeaway
Ms-level error statistics for singing onsets are almost absent from the literature. What exists:
- Phoneme alignment on singing: average imprecision 29.8 ms, against 16.3 ms on speech.
- Jingju syllable and phoneme onsets: F1 about 75–83 % at ±25 ms.
- Speech VOP detection: average deviation 7–21 ms; 40–82 % within 10 ms.
- Speech voicing-onset measurement (AutoVOT): RMS VOT error 5–9 ms.
- GCIs on singing against EGG: timing-error SD 0.17–0.48 ms for detected cycles.

The project's current figures (F1@10 ms ≈ 0.2, P95 ≈ 34 ms) can be placed against these. No directly comparable published singing baseline exists at 10 ms.

### Cited Findings
- **Singing phoneme alignment.** PhAtt CTC aligner: average imprecision 29.8 ms on singing and 16.3 ms on speech. [abstract-page numbers] — [Teytaut & Roebel, Interspeech 2021](https://www.isca-archive.org/interspeech_2021/teytaut21_interspeech.html)
- **Jingju onsets at ±25 ms.** Phoneme onset F1 75.2 % and syllable onset F1 75.8 %, using score durations. [full text] — [arXiv 1806.01665](https://arxiv.org/abs/1806.01665). A CNN with peak picking reaches 73.8–78.2 % F1; with score-informed HMM decoding, 80.9–83.3 %. [full text via ar5iv] — [arXiv 1806.06773](https://arxiv.org/abs/1806.06773)
- **Speech VOP (TIMIT, read).**
  - Average deviation: 18 ms (COMB-ESM), 13 ms (SE-GCI), 7 ms (CWT+STM).
  - Within 10 ms: 51 % / 62 % / 82 %. Within 20 ms: 59 % / 79 % / 88 %.
  - Bengali conversational: average deviation 15–21 ms; within 10 ms, 40–72 %.

  [full text] — [arXiv 1908.08668](https://arxiv.org/abs/1908.08668)
- **Speech VOT (burst to voicing onset).** RMS error 5.18–8.66 ms on TIMIT and 7.74 ms on Big Brother. Automatic-to-manual agreement is at or above inter-transcriber agreement. [full text] — [Sonderegger & Keshet, Interspeech 2010](https://keshet.net.technion.ac.il/files/2022/05/SondereggerKe10.pdf)
- **GCIs on singing against EGG.** IDA (SD of timing error of correctly identified GCIs) of 0.17–0.48 ms across methods and voice groups. Share of GCIs within ±0.25 ms ranges from 1.1 % (ZFR, baritone) to 85 % (YAGA, countertenor). [full text] — [Babacan et al., Interspeech 2013](https://www.isca-archive.org/interspeech_2013/babacan13_interspeech.html)
- **Piano onsets.** Mean absolute error of correctly detected onsets: 8.8–19.5 ms, by ODF, at a 10 ms hop. Dixon's comment: hand-labelling errors are "much greater". [full text] — [Dixon 2006](https://dafx.de/paper-archive/2006/papers/p_133.pdf)
- **Singing re-onsets.** Yong et al. define "re-onsets" as onsets within 20 ms of the previous offset. They report recall per type only in a figure, with no ms error statistics. [full text via ar5iv] — [arXiv 2304.05917](https://arxiv.org/abs/2304.05917)
- **Tight tolerances used in singing evaluation.** The only ones found are 25 ms (Gong; Böck 2012 for general onsets) and 20 ms (Yong's re-onset definition). The singing-transcription standard remains 50 ms (Molina 2014, mir_eval), relaxed to 100 ms in Yong 2023. [full text] — [Molina 2014](https://archives.ismir.net/ismir2014/paper/000298.pdf); [Böck 2012](https://archives.ismir.net/ismir2012/paper/000049.pdf)

### Inferences
- **What 10 ms on separated singing requires.** Since no singing detector reports error statistics below 25 ms, a 10 ms target on separated singing needs a measuring refiner whose physical event matches the truth. Candidates:
  - a periodicity or voicing onset from a high-frame-rate tracker (torchcrepe at a 5 ms hop, PESTO at 5 ms, pYIN-Vamp at a 5.8 ms step), interpolated below the frame;
  - a GCI or epoch detector (REAPER Apache-2.0, SEDREAMS via COVAREP), with its first-cycle bias calibrated.

  Speech VOP accuracy (82 % within 10 ms at best) and singing GCI precision (below 0.5 ms SD once detected) suggest such refiners could beat the current F1@10 ms ≈ 0.2. That is a hypothesis to test on RWC-P and Tier A, not a published result for singing stems.
- **Quoting the alignment numbers.** Average or median errors of 30–50 ms for singing alignment (Teytaut; Doras et al.) mean lyric aligners are selectors, not timers, at the 10 ms scale.

### Gaps
- No published distribution (median, MAD, SD, P95) of onset errors for singing-note or vowel onset detectors on singing audio was found, on clean or separated vocals.
- No study found that measures the agreement between hand-marked singing onsets and F0-voicing onsets, or between human annotators of singing onsets in ms. This would bound the achievable accuracy. Molina's cross-annotation and Toh's two-annotator checking exist, but neither reports ms statistics.
- No study found that evaluates any of these detectors at 5 / 10 / 20 ms on RWC-P or on any separated-vocal benchmark.
