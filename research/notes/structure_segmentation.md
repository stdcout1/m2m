# Music structure analysis (MSA) / structure segmentation as a stage of an automated music-to-beat-map pipeline (state as of December 2026)

Verification note (read first): every number below was read from the linked page during this session (6 Dec 2026). Pages were read through a fetch tool that returns extracted text, so table values should be re-checked against the PDF before being quoted in a publication. Where a number is a re-quotation by a later paper (not the original source), this is stated. arXiv IDs encode the submission month (e.g. 2610.xxxxx = October 2026); where a paper did not print its own date, the date is taken from the arXiv ID. The web-search budget ran out before four planned look-ups (MuQ licence, Paulus 2010 survey, JSD/CCMUSIC, MIREX result pages); these are listed under Gaps and are NOT verified.

Metric abbreviations used throughout: HR.5F / HR3F = boundary hit-rate F-measure with a 0.5 s / 3 s tolerance; PWF = pairwise frame-clustering F-measure; Sf = normalised-conditional-entropy F-measure; ACC = per-frame accuracy of the functional label; CHR.5F / CF1 = chorus-boundary hit rate / chorus-vs-rest pairwise F.

---

## 1. Foundational lineage and current state of the art: what does each method contribute and what scores does each reach?

### Takeaway
The field moved from unsupervised self-similarity/novelty methods (HR.5F about 0.2 to 0.4), to supervised CNN boundary detectors (2014, 0.46 on SALAMI), to supervised functional-label Transformers (SpecTNT 2022, HR.5F 0.57 / ACC 0.70 on Harmonix), to joint beat+structure models on demixed audio (All-In-One 2023, HR.5F 0.66), to small heads on frozen self-supervised music encoders (SongFormer, Oct 2025: ACC 0.807, HR.5F about 0.70 on SongFormBench-HX). The best published numbers found as of Dec 2026 are from SCALE (arXiv Oct 2026): ACC 0.816, HR.5F 0.731, HR3F 0.822 on SongFormBench-HX; all top systems are trained almost entirely on Western/Chinese pop with a 7-label verse/chorus taxonomy.

### Cited Findings

#### 1a. Unsupervised era (2000 to 2016)
- The checkerboard-kernel novelty method (Foote) is one of the seven boundary algorithms packaged in MSAF, alongside constrained clustering, convex NMF, Laplacian segmentation (spectral clustering), ordinal LDA, shift-invariant PLCA and Structural Features (Serrà et al.); labelling algorithms are 2D-Fourier magnitude coefficients, constrained clustering, convex NMF, Laplacian segmentation and SI-PLCA (ISMIR 2016) — [Nieto & Bello 2016](https://archives.ismir.net/ismir2016/paper/000043.pdf)
- McFee & Ellis (ISMIR 2014) build a graph that combines long-range harmonic repetition (beat-synchronous CQT, mutual k-NN recurrence matrix, diagonal majority filter) with local timbre continuity (MFCC), then run k-means on the first m eigenvectors of the normalised Laplacian; varying m from 2 upward yields a multi-level sequence of segmentations rather than one answer — [McFee & Ellis 2014](https://archives.ismir.net/ismir2014/paper/000319.pdf)
- Scores in that 2014 paper (automatic m selection "L" / oracle m "L*" / Serrà et al. "SMGA" baseline): Beatles-TUT (174 tracks) F0.5 = 0.312 / 0.414 / 0.293, F3 = 0.579 / 0.684 / 0.699, pairwise F = 0.628 / 0.694 / 0.715; SALAMI functions level (735 tracks) F0.5 = 0.304 / 0.406 / 0.224, F3 = 0.455 / 0.579 / 0.550, pairwise F = 0.546 / 0.652 / 0.553 — [McFee & Ellis 2014](https://archives.ismir.net/ismir2014/paper/000319.pdf)
- The same paper states that no single m optimises every metric and calls automatic selection of the level "somewhat ill-posed" — [McFee & Ellis 2014](https://archives.ismir.net/ismir2014/paper/000319.pdf)
- MSAF experiments (2016) found timbre features (CQT, MFCC) slightly better for boundaries and pitch features (PCP, Tonnetz) better for grouping; Structural Features ranked best at the 3 s window while Laplacian segmentation was better at 0.5 s — [Nieto & Bello 2016](https://archives.ismir.net/ismir2016/paper/000043.pdf)
- Barwise (downbeat-synchronous) compression plus a dynamic-programming segmenter with a 4/8-bar regularity prior, RWC-Pop (2022 preprint): PCA variant F.5 = 63.1 %, F3 = 79.2 %; Foote baseline 34.5 % / 55.0 %; spectral clustering 45.0 % / 60.3 %; supervised CNN (Grill & Schlüter, MIREX 2015 figures) 69.7 % / 79.3 % — [Marmoret et al. 2022](https://arxiv.org/pdf/2202.04981)

#### 1b. Surveys
- Nieto et al. (TISMIR, published 11 Dec 2020, pp. 246-263) argue that MSA systems should be application-dependent, should offer multiple candidate structures for the user to choose from, and name subjectivity, ambiguity and hierarchy as the essential open problems — [Nieto et al. 2020](https://reference-global.com/article/10.5334/tismir.54)

#### 1c. Supervised boundary detection (2014 to 2015)
- Ullrich, Schlüter & Grill (ISMIR 2014) trained a CNN on mel-spectrogram excerpts (80 mel bands, context 8 to 32 s) as a boundary/no-boundary classifier with Gaussian target smearing and peak picking. On the 487-recording SALAMI/MIREX test set: F = 0.4646 at ±0.5 s (previous MIREX best 0.3280) and F = 0.6164 at ±3 s (previous best 0.5213). Training set 633 recordings — [Ullrich et al. 2014](https://archives.ismir.net/ismir2014/paper/000271.pdf)
- The same paper estimates the human upper bound on SALAMI at F about 0.67 to 0.68 (±0.5 s) and 0.76 (±3 s), and a regular-spacing baseline at about 0.13 / 0.33 — [Ullrich et al. 2014](https://archives.ismir.net/ismir2014/paper/000271.pdf)

#### 1d. Learned structure features (2019 to 2021)
- Wang, Smith, Lu & Song (ISMIR 2021) train embeddings by supervised metric learning (MultiSimilarity loss, 8 s log-mel window centred on each beat/downbeat, 100-d output, batches drawn from a single song) and feed them into unchanged MSAF algorithms. Harmonix 4-fold CV with spectral clustering: baseline features HR.5F .263 / HR3F .547 / PWF .586 / Sf .641; learned features, downbeat-synchronous: .497 / .738 / .684 / .743. Cross-dataset to SALAMI-pop: .447 / .623 / .615 / .653 — [Wang et al. 2021](https://www.arxiv.org/pdf/2110.09000)

#### 1e. Supervised functional structure (2022)
- Wang, Hung & Smith (ICASSP 2022, "To catch a chorus, verse, intro, or anything else") predict a boundary-activation curve plus seven function-activation curves directly from audio with SpecTNT, without any repetition analysis. Seven classes: intro, verse, chorus, bridge, inst, outro, silence; pre-chorus is merged into verse; substring rules map 99.3 % of raw labels. Output resolution is one target per 0.192 s — [Wang et al. 2022](https://ar5iv.labs.arxiv.org/html/2205.14700)
- Harmonix 4-fold CV: SpecTNT (24 s, CTL loss) HR.5F .570, ACC .701, PWF .700, Sf .714, CHR.5F .501, CF1 .815; 36 s variant HR.5F .558, ACC .723, PWF .712, Sf .724. Cross-dataset: SALAMI-pop .490 / ACC .544; RWC-Pop .623 / .675; Isophonics .590 / .550 — [Wang et al. 2022](https://ar5iv.labs.arxiv.org/html/2205.14700)
- MuSFA follow-up (arXiv Nov 2022) adds 18,843 partially labelled HookTheory sections: Harmonix HR.5F .570 to .595 and ACC .701 to .714 (24 s model); SALAMI-pop HR.5F .490 to .532; RWC-Pop .623 to .643 — [Wang et al. MuSFA](https://ar5iv.labs.arxiv.org/html/2211.15787)

#### 1f. All-In-One (Kim & Nam, WASPAA 2023)
- Input is four demixed stems (drums, vocals, bass, other; Hybrid Transformer Demucs); an 11-block transformer with dilated neighbourhood attention (receptive field about 82 s) jointly predicts beats, downbeats, segment boundaries and functional labels; 300 K parameters; Harmonix Set, 8-fold CV, no augmentation or extra data — [Kim & Nam 2023](https://arxiv.org/pdf/2307.16425v1.pdf)
- Reported Harmonix scores: beat F1 .958, downbeat F1 .915, HR.5F .660, PWF .738, Sf .769 (vs. SpecTNT .558 / .712 / .724 and DSF+Scluster .497 / .684 / .743) — [Kim & Nam 2023](https://arxiv.org/pdf/2307.16425v1.pdf)
- Ablations: no demixing costs .046 HR.5F and .017 downbeat F1; no dilation costs .135 HR.5F; dropping beat/downbeat tasks costs only .006 HR.5F; dropping the label task costs .036 HR.5F — [Kim & Nam 2023](https://arxiv.org/pdf/2307.16425v1.pdf)

#### 1g. LinkSeg (Buisson, McFee, Essid; ISMIR 2024)
- Frames MSA as pairwise link prediction: a CNN classifies every beat-synchronous frame pair as same segment / same section / different section, and a graph attention network turns link plus node features into boundaries and K = 7 section labels; described as lightweight — [LinkSeg ISMIR 2024 page](https://ismir2024program.ismir.net/poster_405.html)
- Scores as re-quoted by later papers: on SongFormBench-HX ACC 0.780, HR.5F 0.630, HR3F 0.762 (7-label variant) — [SongFormer paper](https://arxiv.org/html/2510.02797v2); a row labelled "Morgan et al." (believed to be LinkSeg, first author Morgan Buisson) shows ACC 0.742 / HR.5F 0.568 / HR3F 0.717 on Harmonix and 0.747 / 0.648 / 0.786 on RWC-Pop — [Zhang et al. 2025](https://arxiv.org/html/2507.13572v1)

#### 1h. Foundation-model era (2024 to 2026)
- MusicFM (Won et al., ICASSP 2024): masked-token (BEST-RQ-style) Conformer at 25 Hz frame rate, 30 s inputs; structure probing used 24 s inputs; fine-tuned downstream models were not released; the README shows results only as an image — [MusicFM repo](https://github.com/minzwon/musicfm)
- MusicFM (30 s) re-trained with a probing head by Zhang et al.: Harmonix 8-fold CV ACC 0.725, HR.5F 0.640, HR3F 0.729 — [Zhang et al. 2025](https://arxiv.org/html/2507.13572v1)
- "Temporal adaptation" (Zhang, Chen, Wang, Chen; ByteDance; arXiv Jul 2025) fine-tunes MusicFM with longer windows and a larger hop: 150 s window, 3x hop gives ACC 0.787, HR.5F 0.610, HR3F 0.801; 100 s, 2x hop gives 0.781 / 0.599 / 0.828. Authors note the coarser resolution can hurt HR.5F. No code repository mentioned — [Zhang et al. 2025](https://arxiv.org/html/2507.13572v1)
- Linear-probe study of 11 audio encoders (Toyama et al., Sony; arXiv Dec 2025, v2 Jan 2026), Harmonix 8-fold: MusicFM-MSD HR.5F 54.19 / HR3F 60.58 / PWF 66.89 / ACC 68.13; MERT-330M 45.39 / 54.46 / 64.16 / 63.77; EnCodec-24k 23.98 / 43.00 / 53.94 / 48.52; CLAP about 29 / 47 / 60 / 59. Conclusion: masked-language-model pretraining on music with long (30 s) context is what matters; codecs and contrastive models do poorly — [Toyama et al. 2025](https://arxiv.org/html/2512.17209v2)
- SongFormer (ASLP-lab; arXiv Oct 2025): fuses frozen MuQ and MusicFM features computed over both 30 s and 420 s windows, downsamples 25 Hz to about 8.33 Hz, 4-layer Transformer with boundary and function heads, learned data-source embedding to mix datasets of differing label quality — [SongFormer paper](https://arxiv.org/html/2510.02797v2)
- SongFormer ablation: MuQ alone ACC 0.749 / HR.5F 0.686; MusicFM alone 0.718 / 0.669; both plus multi-resolution plus Transformer plus source embedding 0.848 / 0.693 (300-song benchmark) — [SongFormer paper](https://arxiv.org/html/2510.02797v2)
- SCALE (Li & Ju; arXiv 2610.26253, Oct 2026): frozen MuQ features, a BiMamba boundary path, a RoPE-Transformer function path and a lyrics path; trained on HX plus the new SheetSage-MSA set. Removing BiMamba drops HR.5F from 0.731 to 0.671; removing lyrics changes ACC only from 0.816 to 0.808 — [SCALE paper](https://arxiv.org/pdf/2610.26253)
- EDMFormer (arXiv Mar 2026) re-trains the SongFormer architecture with an EDM taxonomy: see section 3 — [EDMFormer](https://arxiv.org/html/2603.08759v1)
- LLM-based analysis: Gemini 2.5 Pro evaluated zero-shot reaches ACC 0.748, HR3F 0.813 but only HR.5F 0.423 on SongFormBench-HX (CN: 0.806 / 0.833 / 0.412) — [SongFormer paper](https://arxiv.org/html/2510.02797v2)

#### 1i. Consolidated score table (protocols differ; do not compare across blocks)

| System (year) | Test protocol | ACC | HR.5F | HR3F | PWF | Sf | Source |
|---|---|---|---|---|---|---|---|
| Scluster, baseline features | Harmonix 4-fold | - | .263 | .547 | .586 | .641 | [Wang 2021](https://www.arxiv.org/pdf/2110.09000) |
| DSF + Scluster (2021) | Harmonix 4-fold | - | .497 | .738 | .684 | .743 | [Wang 2021](https://www.arxiv.org/pdf/2110.09000) |
| SpecTNT 24 s (2022) | Harmonix 4-fold | .701 | .570 | - | .700 | .714 | [Wang 2022](https://ar5iv.labs.arxiv.org/html/2205.14700) |
| MuSFA 24 s + HLSD (2022) | Harmonix 4-fold | .714 | .595 | - | - | - | [MuSFA](https://ar5iv.labs.arxiv.org/html/2211.15787) |
| All-In-One (2023) | Harmonix 8-fold | - | .660 | - | .738 | .769 | [Kim & Nam](https://arxiv.org/pdf/2307.16425v1.pdf) |
| MusicFM 30 s probe | Harmonix 8-fold | .725 | .640 | .729 | - | - | [Zhang 2025](https://arxiv.org/html/2507.13572v1) |
| Temporal adaptation 150 s (2025) | Harmonix 8-fold | .787 | .610 | .801 | - | - | [Zhang 2025](https://arxiv.org/html/2507.13572v1) |
| All-In-One (public weights) | SongFormBench-HX (200) | .740 | .596 | .730 | - | - | [SongFormer](https://arxiv.org/html/2510.02797v2) |
| All-In-One (retrained on HX split) | SongFormBench-HX | .704 | .530 | .704 | - | - | [SCALE](https://arxiv.org/pdf/2610.26253) |
| LinkSeg-7Labels | SongFormBench-HX | .780 | .630 | .762 | - | - | [SongFormer](https://arxiv.org/html/2510.02797v2) |
| MuQ_iter (quoted from MuQ paper) | Harmonix, split undisclosed | .772 | - | - | - | - | [SongFormer](https://arxiv.org/html/2510.02797v2) |
| Gemini 2.5 Pro (zero-shot) | SongFormBench-HX | .748 | .423 | .813 | - | - | [SongFormer](https://arxiv.org/html/2510.02797v2) |
| SongFormer, HX only (Oct 2025) | SongFormBench-HX | .795 | .703 | .784 | - | - | [SongFormer](https://arxiv.org/html/2510.02797v2) |
| SongFormer, all data | SongFormBench-HX | .807 | .696 | .780 | - | - | [SongFormer](https://arxiv.org/html/2510.02797v2) |
| SCALE, HX + SheetSage-MSA (Oct 2026) | SongFormBench-HX | .816 | .731 | .822 | - | - | [SCALE](https://arxiv.org/pdf/2610.26253) |
| All-In-One | SongFormBench-CN (100) | .834 | .563 | .771 | - | - | [SongFormer](https://arxiv.org/html/2510.02797v2) |
| SongFormer, all data | SongFormBench-CN | .891 | .688 | .851 | - | - | [SongFormer](https://arxiv.org/html/2510.02797v2) |

### Inferences
- The All-In-One HR.5F figure depends heavily on protocol: .660 in its own 8-fold CV, .596 for the public weights on the revised 200-song benchmark, .530 when retrained on the benchmark's training split. Treat ".66" as optimistic for unseen material.
- Since 2023 most of the gain has come from long-context self-supervised encoders and more (weakly) labelled data, not from boundary-specific architecture. Extra data raised labelling accuracy (SongFormer ACC .795 to .807) but not boundary precision (HR.5F .703 to .696), which suggests fine boundary timing is limited by label noise and frame rate, not data volume.
- Long windows with coarse frames trade boundary precision for label accuracy (temporal adaptation: HR3F up, HR.5F down). For charting, where boundaries get snapped to a downbeat grid anyway, label accuracy and coarse localisation plus a good downbeat tracker may matter more than raw HR.5F.
- General LLMs (Gemini 2.5 Pro, 2025) locate sections to within a few seconds but not to within half a second, so they are usable as weak labellers or sanity checkers, not as boundary detectors.

### Gaps
- Foote (2000), Paulus/Müller/Klapuri (2010) and Serrà et al. (2014) were not opened as primary sources in this session; only their use as baselines/components in later papers is verified above. Background knowledge (unverified here): Foote correlates a Gaussian-tapered checkerboard kernel along the diagonal of a self-similarity matrix to get a novelty curve; Paulus et al. organise methods into novelty-, homogeneity- and repetition-based families; Serrà et al. convolve a time-lag recurrence matrix into "structure features" whose differences give a novelty curve.
- The body of Nieto et al. 2020 could not be retrieved (only abstract and reference list), so its dataset table, metric critique and quoted state-of-the-art numbers are not recorded here.
- Grill & Schlüter 2015 (spectrogram plus self-similarity lag matrices; HR.5F about 0.52 on SALAMI by recollection) could not be fetched; the host was down. Only the MIREX 2015 RWC-Pop figure quoted by Marmoret et al. is verified.
- The original MusicFM and MuQ papers' structure numbers were not read directly; values above are re-quotations. Zhang et al. excluded MuQ from comparison because it was fine-tuned on an undisclosed Harmonix split — [Zhang et al. 2025](https://arxiv.org/html/2507.13572v1).
- LinkSeg's own results table and code URL could not be read (PDF returned binary).
- The SongFormer table places figures copied from other papers (marked with an asterisk there: MusicFM, MERT, SpecTNT, temporal adaptation) beside figures measured on SongFormBench-HX; those rows are not the same test set.
- MIREX structural-segmentation result pages were not consulted. Other 2025-2026 candidates surfaced but not read: OMAR-RQ ([arXiv 2507.03482](https://arxiv.org/html/2507.03482v1)), MART ([arXiv 2312.06197](https://arxiv.org/html/2312.06197v3)), JSIR jazz dataset ([arXiv 2610.15356](https://arxiv.org/pdf/2610.15356)).

---

## 2. Benchmark datasets, label taxonomies, ambiguity, metrics, and whether the standard tolerances suit rhythm-game use

### Takeaway
Benchmarks are small (100 to about 1,400 fully annotated tracks), pop-dominated, and usually single-annotator; where two annotators exist (SALAMI) they agree on boundaries at only F about 0.69 to 0.73 at 0.5 s, so the best 2026 models (HR.5F 0.70 to 0.73 on Harmonix-derived tests, a different dataset) score in the same range as human-human agreement. A 0.5 s tolerance equals a full beat at 120 BPM and a 3 s tolerance spans 1.5 bars, so neither metric tells you whether a boundary sits on the correct downbeat, which is what a chart needs.

### Cited Findings

#### Datasets
| Dataset | Size | Content / genres | Annotation | Licence / availability | Source |
|---|---|---|---|---|---|
| SALAMI (2011) | 1,383 pieces, over 2,400 annotations; 1,048 double-keyed | Classical 16 %, jazz 17 %, popular 23 %, world 16 %, live 28 % | Two similarity levels (upper/lower-case letters), optional function track from a restricted vocabulary (intro, verse, chorus, bridge, instrumental, solo, transition, pre-chorus, interlude, head, theme, outro, fadeout, silence, ...), lead instrument | Annotations CC0; about half public; audio partly via Internet Archive script | [Smith et al. 2011](https://archives.ismir.net/ismir2011/paper/000099.pdf), [SALAMI page](https://ddmal.music.mcgill.ca/research/salami/annotation) |
| SALAMI public subset | 1,359 tracks, 884 with two annotators | as above | as above | as above | [McFee et al. 2017](https://www.frontiersin.org/article/10.3389/fpsyg.2017.01337) |
| SALAMI-pop | 274 songs, 445 annotations | popular subset | function labels | - | [Wang et al. 2022](https://ar5iv.labs.arxiv.org/html/2205.14700) |
| Harmonix Set (2019) | 912 tracks, about 3,400 min | Western pop incl. rock, electronic, hip-hop | Beats, downbeats (bar position), functional segments; gathered by Harmonix (game studio) | Repo MIT; no audio, YouTube URLs plus mel-spectrograms (separate licence) | [Harmonix repo](https://github.com/urinieto/harmonixset), [Toyama et al.](https://arxiv.org/html/2512.17209v2), [Zhang et al.](https://arxiv.org/html/2507.13572v1) |
| RWC-Pop | 100 songs | Pop | AIST and INRIA/MIREX10 annotation sets | - | [Wang et al. 2021](https://www.arxiv.org/pdf/2110.09000) |
| Isophonics / Beatles-TUT | 277 songs / 174 Beatles | Pop/rock | functional | - | [Wang et al. 2022](https://ar5iv.labs.arxiv.org/html/2205.14700) |
| SPAM (2016) | 50 tracks (45 hardest plus 5 easiest of 2,173) | mixed | 5 annotators per track | features and annotations only | [Nieto & Bello 2016](https://archives.ismir.net/ismir2016/paper/000043.pdf) |
| HookTheory Lead Sheet (HLSD) | 18,843 sections | pop excerpts | partial (one labelled section per excerpt) | - | [MuSFA](https://ar5iv.labs.arxiv.org/html/2211.15787) |
| SongFormDB (Sep 2025) | "over 10k tracks": HX 512 train; Hook 5,933; Gem 4,387 (47 languages, Gemini-labelled); private 4,314 | pop, multilingual | mixed quality: expert, partial, LLM pseudo-labels | Hugging Face; licence not stated on pages read | [SongFormer paper](https://arxiv.org/html/2510.02797v2) |
| SongFormBench (Sep 2025) | 300: HX 200 (expert-revised Harmonix) plus CN 100 (Chinese pop) | pop | 7-class plus pre-chorus | CC BY 4.0 | [SongFormBench card](https://huggingface.co/datasets/ASLP-lab/SongFormBench/blob/main/README.md) |
| SheetSage-MSA (Oct 2026) | 13,880 excerpt annotations, 9,010 songs, about 82.5 h | Hooktheory pop | partial; intro, verse, pre-chorus, chorus, bridge, instrumental, outro | planned CC BY-NC-SA 4.0 | [SCALE paper](https://arxiv.org/pdf/2610.26253) |
| EDM-98 (Mar 2026) | 98 tracks | EDM, 100-175 BPM | intro, build-up, drop, breakdown, outro, silence, end | no URL in paper | [EDMFormer](https://arxiv.org/html/2603.08759v1) |
| EDM-CUE (2024) | 4,710 tracks, about 380 h, 21,461 cue points | EDM, 95-190 BPM | DJ cue points, beat grids, tempo from 4 professional DJs | public via cue-detr repo | [CUE-DETR](https://arxiv.org/html/2407.06823v1) |
| M-DJCUE (2020) | 134 tracks, 16 h 33 min | EDM 1987-2016, 99-147 BPM | switch-in cue points, 3 of 5 annotators per track | public | [Zehren et al. 2020](https://arxiv.org/pdf/2007.08411) |
| VGM309 / SAVGM (Jan 2026) | 309 tracks | video-game music | fine (motive/phrase), coarse, functional (Intro, Main Theme, Secondary Theme, Transition, Outro); boundary-cue categories | release not stated | [Luo & Reiss 2026](https://arxiv.org/pdf/2601.12961) |

#### Ambiguity and inter-annotator disagreement
- SALAMI inter-annotator agreement over 974 annotation pairs (2011): large-scale vs large-scale pairwise F 0.76, boundary F 0.69 at 0.5 s and 0.77 at 3 s; small vs small 0.69 / 0.73 / 0.82; when one annotator's large level is compared with the other's small level, boundary F collapses to 0.38 / 0.44 — [Smith et al. 2011](https://archives.ismir.net/ismir2011/paper/000099.pdf)
- Annotator identity has a significant effect on boundary scores (HR3: F(4,1705) = 4.05, p < 0.01) but not on grouping scores (p = 0.37); algorithm rankings change with annotator; the authors conclude more than one annotation per track is needed — [Nieto & Bello 2016](https://archives.ismir.net/ismir2016/paper/000043.pdf)
- McFee et al. (2017) introduce the L-measure for comparing multi-level annotations, find that 22 % of cases show substantial disagreement between flat and hierarchical comparison, and propose that algorithms be judged by whether they match the distribution of human agreement rather than a single ground truth — [McFee et al. 2017](https://www.frontiersin.org/article/10.3389/fpsyg.2017.01337)
- Harmonix-derived labels needed correction: SongFormBench-HX is a 200-song "expert-revised" subset with multi-source validation and manual corrections — [SongFormBench card](https://huggingface.co/datasets/ASLP-lab/SongFormBench/blob/main/README.md)
- EDM-98 is single-annotator and the paper contradicts itself on annotator count and tempo range — [EDMFormer](https://arxiv.org/html/2603.08759v1)

#### Metrics
- Recent papers report mainly ACC, HR.5F and HR3F; PWF and Sf have dropped out of the 2025-2026 tables (SongFormer, SCALE, temporal adaptation report none) — [SongFormer paper](https://arxiv.org/html/2510.02797v2), [SCALE](https://arxiv.org/pdf/2610.26253), [Zhang et al.](https://arxiv.org/html/2507.13572v1)
- Evaluation convention maps pre-chorus to verse (7 classes) even though SongFormer emits 8 classes — [SongFormer repo](https://github.com/aslp-lab/songformer)
- Downbeat alignment of ground truth: re-aligning RWC-Pop annotations to the nearest estimated downbeat keeps F.5 = 96.3 % and F3 = 99.9 % against the original annotations; the paper states boundaries mainly sit between bars and that segment lengths of 4 or 8 bars are most likely in RWC-Pop — [Marmoret et al. 2022](https://arxiv.org/pdf/2202.04981)
- Downbeat-synchronous features gave the best hit rates in learned-feature experiments (HR.5F .497 downbeat-sync vs .466 beat-sync) — [Wang et al. 2021](https://www.arxiv.org/pdf/2110.09000)
- DJ cue-point work evaluates with musically meaningful constraints: candidates restricted to a 4-bar period grid reach 86 % precision / 49 % recall at 0.5 s, whereas MSAF boundaries reach about 30 % precision on the same task — [Zehren et al. 2020](https://arxiv.org/pdf/2007.08411)
- Frame resolution of current models: SpecTNT one target per 0.192 s; SongFormer about 8.33 Hz (0.12 s) — [Wang et al. 2022](https://ar5iv.labs.arxiv.org/html/2205.14700), [SongFormer paper](https://arxiv.org/html/2510.02797v2)
- All-In-One's author warns that MP3 decoding can shift timing by about 20 to 40 ms and recommends WAV input — [All-In-One README](https://raw.githubusercontent.com/mir-aidj/all-in-one/main/README.md)

### Inferences
- Tolerance arithmetic (own calculation): at 120 BPM a beat is 0.5 s and a 4/4 bar is 2.0 s; at 180 BPM a beat is 0.33 s and a bar 1.33 s. So HR.5F accepts errors of one beat (120 BPM) to 1.5 beats (180 BPM), and HR3F accepts 1.5 to 2.25 bars. HR3F is therefore too loose to say anything about chart-usable boundaries; HR.5F is the minimum bar, and even it does not distinguish "on the downbeat" from "one beat late".
- Because nearly all pop ground-truth boundaries lie within 0.5 s of a downbeat (96.3 % retention on RWC-Pop), the right post-process for charting is to snap each predicted boundary to the nearest downbeat (or nearest 4/8-bar multiple) from an independent beat/downbeat tracker. A 0.12 to 0.19 s output frame is coarser than a 16th note at fast tempi (0.083 s at 180 BPM), so un-snapped boundaries are not grid-accurate.
- A project-specific metric is advisable: hit rate after quantisation with a tolerance of zero bars (exact downbeat) and one bar. No paper read reports this for the SOTA models.
- A model HR.5F of 0.70 to 0.73 against a single annotator, compared with human-human 0.69 to 0.73 on SALAMI, suggests the remaining error is substantially label ambiguity (which level counts as a "section"), not only model failure. For charting, a boundary that a second annotator would also have marked is a usable phrase boundary even if the benchmark counts it wrong.
- All large benchmarks are pop-centric. Rhythm-game libraries skew to EDM, J-pop/anime, game and "hardcore" genres, for which the only labelled sets found are tiny (EDM-98, VGM309). Expect label accuracy to drop sharply off-distribution (see section 3).

### Gaps
- JSD (Jazz Structure Dataset) and CCMUSIC were not verified in this session. Background recollection only: JSD has about 340 jazz recordings with solo/theme chorus annotations; a CCMUSIC song-structure set has about 300 Chinese pop songs. Treat as unverified.
- Harmonix label vocabulary, genre distribution and time-signature statistics are not on the repository front page and were not extracted from the ISMIR 2019 paper.
- The exact error types corrected in SongFormBench-HX are not documented on the dataset card.
- No source found that measures what fraction of Harmonix or SongFormBench boundaries fall exactly on annotated downbeats (Harmonix has both annotation types, so this is computable).

---

## 3. Hierarchical and phrase-level structure, EDM structure (build-up / drop / breakdown) and DJ cue points

### Takeaway
Multi-level output exists in the unsupervised line (Laplacian segmentation gives a level per eigenvector count) and in a few annotation schemes (SALAMI, VGM309), but the 2023-2026 supervised SOTA models output a single flat level. EDM-specific evidence is the most directly useful for charting: DJ cue points fall mostly on 8- and 16-bar multiples, a 4-bar period grid is a strong prior, and a pop-trained labeller is nearly useless on EDM (ACC 0.148) until retrained with an intro / build-up / drop / breakdown / outro taxonomy (ACC 0.883 on a very small test).

### Cited Findings
- Laplacian segmentation outputs a sequence of decompositions for m = 2..M; in the worked example successive levels separate outro, solo, refrain, verse and finally individual measures — [McFee & Ellis 2014](https://archives.ismir.net/ismir2014/paper/000319.pdf)
- The L-measure evaluates such hierarchies; the Laplacian method was closer to the human agreement distribution than OLDA+2D-FMC but still far from it, mainly through low precision — [McFee et al. 2017](https://www.frontiersin.org/article/10.3389/fpsyg.2017.01337)
- Barwise segmentation with a regularity penalty favouring 4- and 8-bar segments reaches F.5 63.1 % on RWC-Pop without supervision, and by construction emits boundaries only at bar starts — [Marmoret et al. 2022](https://arxiv.org/pdf/2202.04981)
- EDM-CUE (ISMIR 2024): most cue points lie on multiples of 8 and 16 bars; 16-bar phrases are the most common, then 8-bar; average 4.6 cue points per track — [CUE-DETR](https://arxiv.org/html/2407.06823v1)
- CUE-DETR (DETR object detector on about 11 s mel-spectrogram windows, confidence 0.9 or more, minimum spacing 8 or 16 bars): F1 0.39 (cues only), 0.46 (16-bar-aligned evaluation), 0.36 (8-bar) for the 8-bar-spacing variant in the paper's T1 setting (precision/recall 0.32/0.49, 0.53/0.41, 0.63/0.26), against F1 of 0.11 to 0.22 for Automix and Mixed In Key 10; test set 101 tracks / 607 annotations — [CUE-DETR](https://arxiv.org/html/2407.06823v1)
- Zehren et al. (2020) rule system: features are beat-synchronised kick, snare, hi-hat activations, loudness, CQT and PCP; checkerboard novelty with an 8-bar kernel; candidates must lie on the estimated 4-bar period (best of 8 phase offsets) and be followed by 4 bars of high harmonic energy. Precision 86 %, recall 49 % at 0.5 s; "every 4-bar period" heuristic gives about 30 % precision / 90 % recall; MSAF about 30 % precision; Mixed In Key 65 % — [Zehren et al. 2020](https://arxiv.org/pdf/2007.08411)
- Failure analysis in the same paper: 45 % of misses from wrong period estimate, 36 % from tracks without a strict 4-bar period, 18 % from annotation errors — [Zehren et al. 2020](https://arxiv.org/pdf/2007.08411)
- EDMFormer (Mar 2026): SongFormer zero-shot on EDM-98 scores HR@0.5 0.569, HR@3 0.608, ACC 0.148; after training on EDM-98 with the EDM taxonomy 0.616 / 0.635 / 0.883. Caveats stated or visible: 98 tracks total, about 10 test tracks, single annotator, no per-label scores, no download URL — [EDMFormer](https://arxiv.org/html/2603.08759v1)
- Drop detection (Yadati et al., ISMIR 2014): 100 SoundCloud tracks (dubstep 36, electro 36, house 28), 190 drops; segment candidates from Serrà-style segmentation (drops on average 2.5 s from a boundary, under 8 % missed) classified by a linear SVM on MFCC, spectrogram and rhythm features: F1 0.61 with a 3 s window rising to 0.71 at 15 s — [Yadati et al. 2014](https://archives.ismir.net/ismir2014/paper/000297.pdf)
- Game music (Jan 2026): a small CNN-BiLSTM boundary model pre-trained on SALAMI reaches F1 0.537 at 3 s on VGM309 (0.490 without pre-training); beat synchronisation, helpful on pop, did not help on game music; the dataset carries fine (motive/phrase), coarse and functional levels — [Luo & Reiss 2026](https://arxiv.org/pdf/2601.12961)
- A 2026 chart generator hard-codes a metrical hierarchy instead of detecting one: ITGPT groups beats into bars, 4-bar phrases and 8-bar phrases in its encoder — [ITGPT](https://arxiv.org/pdf/2607.14148)

### Inferences
- For charting, phrase structure can largely be derived rather than learned: take downbeats, hypothesise a 4-bar (pop) or 8/16-bar (EDM) grid, choose the grid phase that maximises novelty (Zehren's rule), and only allow section boundaries on that grid. The "all periods" result (90 % recall at 30 % precision) shows the grid covers nearly all true boundaries; the MSA model's job is then to select which grid lines are real section changes.
- Anacruses/pickups and tracks with irregular phrase lengths are the documented failure cases (36 % of misses), so the grid must be a soft prior with an escape hatch, not a hard constraint.
- Pop taxonomies are the wrong label set for EDM and game music. A practical design keeps boundaries and repetition clusters label-agnostic and derives the role (build / drop / breakdown / chorus-like peak) from energy and stem features, optionally with an EDM-specific classifier.
- Two levels are needed for charts: coarse sections (density/intensity regime) and 4/8-bar phrases (where patterns change). Current flat SOTA models give only the first; the second must come from the bar grid or from a multi-level method such as Laplacian segmentation.

### Gaps
- Buisson et al. 2022 ("Learning Multi-Level Representations for Hierarchical MSA", [HAL](https://hal.archives-ouvertes.fr/hal-03780032)) could not be read (binary PDF); no numbers recorded.
- The unit of CUE-DETR's "T1 / T½" tolerance was not confirmed (presumed one beat / half a beat).
- No peer-reviewed build-up/drop/breakdown benchmark of meaningful size was found; EDM-98 is the only labelled set and its availability is unconfirmed.
- No dataset or method specifically for 4/8/16-bar phrase boundary detection in pop audio was found beyond the barwise work above.

---

## 4. Repetition and pattern discovery: deciding that two sections are "the same"

### Takeaway
Three usable mechanisms exist: (a) classical recurrence/self-similarity matrices over beat- or bar-synchronous features, clustered spectrally; (b) embeddings trained so that frames from the same section are close (supervised metric learning roughly doubled HR.5F for the same clustering algorithm); (c) direct pairwise "same segment / same section / different" link prediction (LinkSeg). No source found evaluates these specifically for "is repeat N an exact repeat or a variation", which is the question a chart generator needs answered.

### Cited Findings
- Recurrence-graph construction in the reference implementation: beat-synchronous CQT, `librosa.segment.recurrence_matrix` in affinity mode with width 3, median filtering along time-lag diagonals (`timelag_filter`), combined with an MFCC adjacency path, then spectral clustering with user-chosen k (5 in the example) — [librosa 0.11.0 example](https://librosa.org/doc/0.11.0/auto_examples/plot_segmentation.html)
- Supervised metric learning (2021): same-section frames pulled together with a MultiSimilarity loss, batches from one song; with unchanged spectral clustering HR.5F rises .263 to .497 and PWF .586 to .684 on Harmonix; spectral clustering was the most robust consumer of the embeddings across datasets — [Wang et al. 2021](https://www.arxiv.org/pdf/2110.09000)
- LinkSeg (2024) predicts, for each pair of beat frames, one of three relations (same segment, same section type, different section), i.e. a learned labelled self-similarity matrix — [LinkSeg ISMIR 2024 page](https://ismir2024program.ismir.net/poster_405.html)
- Barwise autosimilarity: one compressed vector per bar (PCA/NMF/autoencoder), cosine similarity between bars; authors argue pop repetition is best compared at bar scale and that bar features are tempo-independent — [Marmoret et al. 2022](https://arxiv.org/pdf/2202.04981)
- SALAMI's annotation scheme distinguishes exact from varied repeats with a prime mark for sections that are similar but "substantially varied" — [Smith et al. 2011](https://archives.ismir.net/ismir2011/paper/000099.pdf)
- Lyrics as repetition evidence: SCALE adds lyrical recurrence features to refine chorus logits, for a small gain (ACC 0.808 to 0.816) — [SCALE](https://arxiv.org/pdf/2610.26253)
- Masked-LM music encoders with long context carry the most linearly decodable structure information (MusicFM best of 11 encoders) — [Toyama et al. 2025](https://arxiv.org/html/2512.17209v2)
- Pairwise F between two human annotators' large-scale labels on SALAMI is 0.76, which bounds how "correct" any grouping can be judged — [Smith et al. 2011](https://archives.ismir.net/ismir2011/paper/000099.pdf)

### Inferences
- A practical repeat detector for charting: compute one embedding per bar (MuQ/MusicFM frame features mean-pooled over each bar, or the classical CQT+MFCC pair), build a bar-by-bar cosine similarity matrix, and look for diagonal stripes. Stripe length gives the repeated span in bars; stripe strength gives exact-versus-varied. This uses only components documented above; the specific recipe is my synthesis and is untested.
- Functional labels alone are insufficient for pattern reuse: "chorus 3" often carries a key change, extra layers or a different drum pattern. Reuse decisions should come from bar-level similarity, with the label as a prior.
- Stem-wise similarity (drums-only vs vocals-only matrices from the Demucs stems All-In-One already computes) would let a chart keep the rhythm pattern when drums repeat but vary note placement when the melody changes. No source tests this.

### Gaps
- No evaluation found of exact-versus-varied repetition detection on audio, nor of bar-level self-similarity from SSL embeddings (MuQ, MusicFM) specifically.
- Contrastive/self-supervised section embeddings (McCallum 2019; Buisson 2022) were identified via reference lists but not read; no numbers recorded.
- Symbolic pattern-discovery work (e.g. MIREX repeated-themes task) was not researched.

---

## 5. Related signals useful for charting: energy/intensity, novelty, rhythmic density, chorus/highlight and drop detection

### Takeaway
Sourced evidence is thin here and mostly EDM-related: drops can be found from energy contrast between a build and what follows (F1 0.61 to 0.71 in the only peer-reviewed study; an unreviewed tool claims 0.95), chorus-versus-rest labelling is the most reliable functional distinction (CF1 0.81 to 0.85), and one hobby Beat Saber generator already modulates note rate by loudness. Dedicated arousal/energy-curve research was not covered in this session.

### Cited Findings
- Chorus detection as a by-product of functional labelling: CF1 .815 (Harmonix CV), .811 (SALAMI-pop), .847 (RWC-Pop), .733 (Isophonics); chorus-boundary hit rate at 0.5 s is much lower, .357 to .501 — [Wang et al. 2022](https://ar5iv.labs.arxiv.org/html/2205.14700)
- With extra HookTheory data: CF1 .820 / CHR.5F .512 on Harmonix — [MuSFA](https://ar5iv.labs.arxiv.org/html/2211.15787)
- Drop detection, peer-reviewed (2014): F1 0.61 (3 s window) to 0.71 (15 s); drops defined as the release after a tension build, followed by re-entry of the full bassline; best track 0.83, worst 0.20 at 3 s — [Yadati et al. 2014](https://archives.ismir.net/ismir2014/paper/000297.pdf)
- Open-source drop detector (unreviewed): bass-boosted envelope scan for sharp energy rises, candidates snapped to the nearest kick, 29 features contrasting post-candidate audio with the preceding build-up (RMS, future energy, grid alignment, pulse clarity, bass ratio/continuity), XGBoost; README claims F1 0.95 with no test-set description; GPL-3.0; documented failure modes are irregular metre, sparse percussion, heavy compression and "fake drops" — [drop-detector repo](https://github.com/felixmeyer6/drop-detector)
- Simple loudness rule used to locate drops in a 2025 EDM sub-genre benchmark: keep excerpts whose volume stays above (track maximum minus 1.5 dB) after smoothing; 4 bars (about 7.5 s) treated as one loop — [Shu et al. 2025](https://arxiv.org/pdf/2409.06690v3)
- Novelty features that worked for EDM section starts: kick/snare/hi-hat activations, loudness of harmonic and percussive parts, CQT and PCP, with a rule that the four bars after a candidate must exceed 0.4 times the maximum harmonic energy — [Zehren et al. 2020](https://arxiv.org/pdf/2007.08411)
- Boundary cue categories annotated in game music: Rhythm, Dynamic, Timbre, Pitch, Harmony, Regularity, Repetition — [Luo & Reiss 2026](https://arxiv.org/pdf/2601.12961)
- Demixed stems improve structure and downbeat estimation (HR.5F +.046, downbeat F1 +.017) — [Kim & Nam 2023](https://arxiv.org/pdf/2307.16425v1.pdf)
- Loudness-driven density in a chart generator: BeatMapSynthesizer's rate-modulated model raises the probability of extra blocks per beat with relative loudness at that beat — [BeatMapSynthesizer](https://github.com/wvsharber/BeatMapSynthesizer)
- Chart-side density measures validated against corruptions (2026): note-rate typicality and a density-spike limit are two of seven held-out-tested axes — [ChartGenEval](https://arxiv.org/pdf/2607.12857)
- In commercial Love Live!/Utapri charts quarter-note-spaced notes make up 70 to 90 % of a chart, and a beat/downbeat guide input matters most for easy difficulties — [GenéLive!](https://arxiv.org/pdf/2202.12823)

### Inferences
- A per-section intensity value can be assembled from parts already in the pipeline: per-stem RMS (drums, bass, vocals, other), onset density per bar, and the section label. Build-up / drop pairs can be detected label-free as a rising-then-step-up pattern in bass and drum energy across a phrase boundary (the feature design of the drop-detector tool and Yadati's definition).
- Chorus identity is fairly reliable (CF1 0.73 to 0.85) while chorus boundary timing is not (CHR.5F 0.36 to 0.51), which again argues for taking the label from the MSA model and the exact boundary from the downbeat/phrase grid.
- Density should be planned per section and then normalised per difficulty; ChartGenEval's density-spike limit suggests capping local spikes rather than tracking loudness literally.

### Gaps
- No sources were gathered on continuous arousal/valence or perceptual energy curves, music highlight/thumbnail detection, or audio-side rhythmic-density estimation; these remain unresearched.
- The 0.95 F1 claim for the drop-detector tool is self-reported without methodology and should not be relied on.
- No modern (post-2020) peer-reviewed drop or build-up detector with a public benchmark was found.

---

## 6. Has any published rhythm-game chart generation work explicitly conditioned on song structure, section labels or self-similarity?

### Takeaway
No peer-reviewed chart generator was found that takes MSA output (section labels, boundaries or a self-similarity matrix) as an input. The closest items are a hobby Beat Saber tool that reuses a note sequence whenever a Laplacian-segmentation cluster recurs, GenéLive!'s implicit multi-scale modelling motivated by artists repeating patterns on repeated phrases, and ITGPT's fixed bar / 4-bar / 8-bar hierarchy. Several 2025-2026 papers name reuse of global patterns as an open problem, and a 2026 evaluation paper shows that naively rewarding chart self-similarity rewards degenerate looping.

### Cited Findings
- BeatMapSynthesizer (Beat Saber, open source, MIT): its "segmented HMM" runs Laplacian segmentation to find similar segments and replays the same generated sequence the next time a segment type recurs; default k = 5 segments, described as fitting standard verse-chorus songs; a further variant modulates block rate by loudness. Evaluation was informal playability only; user testing was planned, not done. The "HMM" is built with a Markov-chain library — [BeatMapSynthesizer](https://github.com/wvsharber/BeatMapSynthesizer)
- GenéLive! (KLab, 2022): the authors state that chart artists tend to place identical note patterns on repetitions of a phrase, in almost all their songs; the model has no explicit section input but uses a beat/downbeat guide and four conv stacks pooled at 32 ms, 512 ms, 2048 ms (one bar) and 4096 ms (two bars) to capture 1- to 4-bar repetition; audio is processed in 20 s chunks. Evidence that repeats are reproduced comes from one example song. F1 0.8019 vs 0.7514 for DDC over all difficulties; in production the tool roughly halved chart creation time — [GenéLive!](https://arxiv.org/pdf/2202.12823)
- TaikoNation (2021): defines "patterning", notes patterns occur from single-measure to whole-chart scale and likens a recurring note set to a musical motif; model context is 368 ms of audio plus 15 previous note segments; whether patterns repeat when the music repeats was not tested. Local pattern variety (Over. P-Space) 21.3 % vs 15.9 % for DDC — [TaikoNation](https://ar5iv.labs.arxiv.org/html/2107.12506)
- Time-based Chart Partitioning (Hanzen, Halina, Guzdial; AIIDE 2025; osu!mania 4K): copies measure-fraction segments from human charts; uses no sections or phrases; the authors list the lack of global structure as a limitation and say mechanisms for identifying and reusing recurring motifs are needed — [Hanzen et al. 2025](https://ojs.aaai.org/index.php/AIIDE/article/download/36808/38946)
- ChartGenEval (arXiv Jul 2026; Taiko-style, 3,880 calibration charts from 813 song groups): has a "repetition and form" question measured by typicality of repeated vs unique 4-grams; shows that a loop-collapse corruption raises mean chart self-similarity by 62 % and Self-BLEU from 0.845 to 0.898, so self-similarity must not be maximised; uses no section labels; phrase-return ("reciprocity") is exploratory only; cites no structure-conditioned generator — [ChartGenEval](https://arxiv.org/pdf/2607.12857)
- ITGPT (17 Jul 2026; DDR / In the Groove; 253 songs, 952 charts): hierarchical encoder groups beats into bars, 4-bar and 8-bar phrases by fixed arithmetic, attends over up to 2,000 beats, and penalises repeated step n-grams of length 4 to 8 within the last 20 steps; placement F1 0.7801 vs 0.7033 (DDCL) and 0.5006 (DDC); it does not measure whether repeated musical sections get related patterns — [ITGPT](https://arxiv.org/pdf/2607.14148)
- Transfer-learning chart generation (An, Pruyne, Donahue, Jeong; arXiv Oct 2026; osu! standard/taiko/mania and Clone Hero): frozen transcription encoder, but each 5-second segment is generated independently and concatenated, with no structure, repetition or long-range context — [An et al. 2026](https://arxiv.org/pdf/2610.14955)
- The Harmonix Set annotations themselves were gathered by a rhythm-game studio (Harmonix) — [Harmonix repo](https://github.com/urinieto/harmonixset)

### Inferences
Concrete ways to use structure in an offline chart generator (design synthesis from the findings above; none is validated in the literature):
- Section-to-regime mapping: assign each section a target density and pattern vocabulary (intro/outro/breakdown sparse or rests; verse moderate; pre-chorus/build-up ramping; chorus/drop peak). Support: labelled sections exist with ACC about 0.8 on pop; BeatMapSynthesizer already modulates rate by loudness.
- Pattern reuse with variation: generate one pattern per repetition cluster and re-instantiate it on later occurrences, applying a controlled variation (mirror, added notes, substituted note types) when bar-level similarity is below a threshold or on the last chorus. Support: GenéLive!'s observation of artist practice; SALAMI's exact-vs-varied distinction; ChartGenEval's warning that pure looping is a failure mode; ITGPT's n-gram repetition penalty as the opposite safeguard.
- Phrase-aligned changes: permit pattern-family changes only on the 4/8/16-bar grid and section boundaries only on downbeats. Support: 96.3 % of RWC-Pop boundaries survive downbeat snapping; EDM cue points concentrate on 8/16-bar multiples.
- Break and drop handling: detect build-up to drop transitions from stem energy; place a rest or hold through the final bar of a build and a density step at the drop downbeat; treat breakdowns as recovery sections.
- Difficulty pacing: plan a per-section density curve first, cap spikes, then scale by target difficulty, so the hardest material lands in final chorus/drop sections and there is rest after peaks.
- Conditioning route for learned generators: section label, bars-since-section-start, repetition-cluster ID and occurrence index can be added as per-beat conditioning tokens next to the beat/downbeat guide that GenéLive! and ITGPT already use. Chunked generators (20 s in GenéLive!, 5 s in An et al.) cannot learn cross-section reuse on their own, so an external structure plan is the natural fix.
- Evaluation: measure n-gram reuse between musically repeated sections versus non-repeated sections, rather than global self-similarity.

### Gaps
- Mapperatorinator, osuT5, BeatLearning, Beat Sage, DeepSaber, Mug Diffusion and "Beat-Aligned Spectrogram-to-Sequence" ([arXiv 2311.13687](https://arxiv.org/html/2311.13687v1)) were not read for structure handling; absence of structure conditioning in those systems is not verified.
- Whether human-authored markers such as osu! "kiai time" sections have been used as weak structure supervision was not researched.
- No user study was found that tests whether players prefer charts with section-consistent pattern reuse.
- The publication venue/status of the 2026 arXiv items (ChartGenEval, ITGPT, An et al.) was not confirmed.

---

## 7. Best open-source tools to build on today: maintenance, licences, failure modes

### Takeaway
Two practical choices exist as of Dec 2026. All-In-One (`allin1`) is the only package that returns beats, downbeats, tempo and labelled sections in one call, but its last PyPI release is October 2023, installation is fragile, and it is now clearly behind on accuracy. SongFormer (Oct 2025) is the strongest model with public code, weights and training scripts (code CC BY 4.0), runs in 2 to 4 s per song on a GPU, but gives no beats and depends on MuQ and MSD-trained MusicFM weights whose licences were not confirmed. MSAF and librosa remain the label-free, permissively licensed fallback and the only ready-made multi-level option.

### Cited Findings

| Tool | What it gives | Status / dates | Licence (as found) | Notes and failure modes | Source |
|---|---|---|---|---|---|
| All-In-One (`allin1`) | bpm, beats, downbeats, beat positions, segments labelled start, end, intro, outro, break, bridge, inst, solo, verse, chorus | PyPI 1.0.1 on 4 Oct 2023; latest listed 1.1.0 on 10 Oct 2023; Python 3.8 to 3.11 classifiers | Not stated on README or PyPI page read | Needs PyTorch, NATTEN (build from source on Windows), madmom from git, Demucs; 10 songs (33 min) in 73 s on an RTX 4090; ensemble of 8 fold models trained only on Harmonix; MP3 offsets of 20 to 40 ms | [README](https://raw.githubusercontent.com/mir-aidj/all-in-one/main/README.md), [PyPI](https://pypi.org/project/allin1/1.0.1), [repo](https://github.com/mir-aidj/all-in-one) |
| SongFormer | timestamped labels: intro, verse, chorus, bridge, inst, outro, silence, pre-chorus | Data 26 Sep 2025, weights 30 Sep 2025, training/eval code 3 Oct 2025; 39 commits, 4 open issues when read | Code "CC-BY-4.0"; model-card badge CC BY 4.0; SongFormBench CC BY 4.0 | Python 3.10; MuQ and MusicFM as submodules; fetches MusicFM `pretrained_msd.pt`; 2 to 4 s per song on an L40 GPU; no CPU figure; no beats/downbeats; about 0.12 s frames | [repo](https://github.com/aslp-lab/songformer), [model card](https://huggingface.co/ASLP-lab/SongFormer/blob/main/README.md), [paper](https://arxiv.org/html/2510.02797v2) |
| MusicFM | 25 Hz SSL features (FMA- and MSD-trained checkpoints) | README notes a checkpoint fix on 13 Feb 2024; 25 commits, 6 open issues | README shows both MIT and Apache-2.0 badges; weights licence not stated | No fine-tuned structure checkpoint released; authors say the FMA model was released "to avoid potential licensing complications" | [repo](https://github.com/minzwon/musicfm) |
| MSAF | Foote, SF, Laplacian, C-NMF, OLDA, SI-PLCA, constrained clustering boundaries; 2D-FMC etc. labels; beat-sync PCP/MFCC/Tonnetz/CQT features | 1,375 commits, 18 issues; no GitHub releases listed | MIT | Letter-type cluster labels only (no verse/chorus); needs parameter tuning per feature set | [repo](https://github.com/urinieto/msaf), [paper](https://archives.ismir.net/ismir2016/paper/000043.pdf), [Wang 2021](https://www.arxiv.org/pdf/2110.09000) |
| librosa | `segment.recurrence_matrix`, `timelag_filter`, beat sync; documented Laplacian segmentation recipe | docs for 0.11.0, copyright to 2025 | Example code ISC | User must choose k; boundary quality at 0.5 s is modest (F0.5 about 0.3 on SALAMI/Beatles in the 2014 paper) | [librosa example](https://librosa.org/doc/0.11.0/auto_examples/plot_segmentation.html), [McFee & Ellis](https://archives.ismir.net/ismir2014/paper/000319.pdf) |
| CUE-DETR | EDM cue points (phrase starts) | ISMIR 2024; code, checkpoints, dataset public | Paper CC BY 4.0; code/data licence not stated on page read | EDM only; F1 below 0.5 | [CUE-DETR](https://arxiv.org/html/2407.06823v1) |
| SCALE | best published numbers; needs timestamped lyrics for one path | arXiv Oct 2026; project page with code and demo | Dataset planned CC BY-NC-SA 4.0 | Lyrics path adds little; non-commercial data | [SCALE](https://arxiv.org/pdf/2610.26253) |
| drop-detector | EDM drop timestamps | 5 commits | GPL-3.0 | Train-it-yourself; unverified accuracy claim | [repo](https://github.com/felixmeyer6/drop-detector) |

Additional sourced points:
- Third-party PyPI packages named "all-in-one-fix" and "all-in-one-infer 3.0.0" appeared in search results alongside the original, indicating community repackaging; their contents were not inspected — [search result listing: all-in-one-fix](https://pypi.org/project/all-in-one-fix), [all-in-one-infer](https://pypi.org/project/all-in-one-infer/3.0.0/)
- All-In-One's joint training gives beat F1 .958 and downbeat F1 .915 on Harmonix, i.e. it is also a competitive downbeat tracker — [Kim & Nam 2023](https://arxiv.org/pdf/2307.16425v1.pdf)
- SongFormer's README lists practical install issues: loosen pinned versions if install fails, a `weights_only=False` edit in the MusicFM loader, proxy settings for the Gradio app — [SongFormer repo](https://github.com/aslp-lab/songformer)
- Genre failure: SongFormer's labels are essentially wrong on EDM (ACC 0.148) although its boundaries partly transfer (HR@0.5 0.569) — [EDMFormer](https://arxiv.org/html/2603.08759v1)
- Game-music failure: pop assumptions such as beat-synchronisation did not help on video-game music — [Luo & Reiss 2026](https://arxiv.org/pdf/2601.12961)
- Temporal-adaptation models (ByteDance) and fine-tuned MusicFM structure heads have no released code or weights — [Zhang et al. 2025](https://arxiv.org/html/2507.13572v1), [MusicFM repo](https://github.com/minzwon/musicfm)

### Inferences
- Recommended stack for offline charting (synthesis): (1) beats/downbeats from a dedicated tracker or All-In-One; (2) section boundaries and labels from SongFormer; (3) snap boundaries to downbeats and a 4/8-bar grid; (4) bar-level self-similarity (librosa recurrence matrix on SSL or CQT features) for repetition clusters and multi-level phrases; (5) stem energy for build/drop/breakdown. Offline use removes any latency concern; both neural tools process a song in seconds on a GPU.
- Running All-In-One and SongFormer together gives two independent boundary estimates; agreement after downbeat snapping is a cheap confidence signal. Untested.
- Licence risk is concentrated in weights, not code: every strong model is trained on commercial recordings (Harmonix via YouTube audio, Million Song Dataset audio for the MusicFM checkpoint SongFormer downloads), SongForm-Gem labels come from Gemini, and SheetSage-MSA is planned as non-commercial. For a commercial game, charts produced offline are outputs rather than redistributed weights, but the weight licences still need legal review before use.
- Because MSAF/librosa methods are label-free and MIT/ISC licensed, they are the safe fallback for out-of-domain genres and for commercial constraints, at the cost of lower boundary accuracy.
- Expect the main failure modes to be: non-pop genres (labels), songs without clear verse/chorus form, tempo/metre changes and pickups (grid snapping), very long tracks beyond the 420 s global window of SongFormer, and over- or under-segmentation relative to the level a charter would choose.

### Gaps
- MuQ weight licence not verified (search budget exhausted). Recollection, unverified: MuQ weights are distributed under a non-commercial (CC BY-NC 4.0) licence; if so, SongFormer and SCALE inherit a non-commercial restriction regardless of their own CC BY 4.0 code licence. This must be checked on the MuQ repository/model card before any commercial use.
- All-In-One's code/weights licence was not found on the README or PyPI page; the repository LICENSE file was not opened. Recollection (unverified): MIT.
- Last-commit dates for MSAF, All-In-One and MusicFM could not be read from the fetched pages, so "maintenance status" rests on release dates and issue counts only; MSAF compatibility with current librosa/numpy is unverified.
- Essentia's segmentation utilities and licence were not researched.
- LinkSeg code/weights availability and licence not confirmed.
- SongFormer's maximum input length, CPU speed and behaviour on non-4/4 or tempo-changing songs are undocumented in the pages read.
- Whether SCALE's released code includes trained weights was not confirmed.
