# Automatic rhythm-game chart generation: instrument-aware generation and how it is evaluated (state as of December 2026)

*Method: primary sources (arXiv full text via arxiv.org/html or ar5iv, GitHub READMEs, Hugging Face cards, publisher pages) were opened wherever possible. Claims that rest only on a search-engine snippet are marked "(snippet only)". Every number below was read from the cited page; nothing is from memory.*

## 1. Dance Dance Convolution (Donahue, Lipton, McAuley, ICML 2017): step placement, step selection, data, metrics

### Takeaway
DDC set the template most later work copies. It splits charting into **step placement** (when: a C-LSTM over multi-timescale log-mel frames, conditioned on difficulty, then smoothing and peak-picking with a per-difficulty threshold) and **step selection** (which arrows: an LSTM language model conditioned on rhythm features). Placement is scored with F-score at **±20 ms**, both chart-averaged and micro-averaged, plus PR-AUC; selection is scored with perplexity and per-token accuracy. The data are two StepMania pack collections, Fraxtil (1 author) and ITG (8 authors). They are not redistributed: the repo has build scripts that point at the original pack downloads.

### Cited Findings
- **Paper and code:** arXiv 1703.06891 ([arXiv](https://arxiv.org/abs/1703.06891)); code at github.com/chrisdonahue/ddc (MIT licence on the repo), with a live demo at ddc.chrisdonahue.com ([GitHub](https://github.com/chrisdonahue/ddc)).
- **Datasets** ([ar5iv full text](https://ar5iv.labs.arxiv.org/html/1703.06891)):
  - **Fraxtil:** 1 author, 3 packs, 90 songs (3.1 h), 450 charts (15.3 h), 3.135 steps/s, selection vocabulary of 81, 5 difficulties per song.
  - **ITG:** 8 authors, 2 packs, 133 songs (3.9 h), 652 charts (19.0 h), 2.584 steps/s, vocabulary of 88.
  - **Combined:** about 35 h of annotations and about 350,000 steps.
- **Data provenance:** The repo builds the Fraxtil set from three packs on fra.xtil.net (Tsunamix III, Fraxtil's Arrow Arrangements, Fraxtil's Beast Beats) and the ITG set from In The Groove 1 and 2 on stepmaniaonline.net. The README makes no copyright or licence statement for the packs ([GitHub](https://github.com/chrisdonahue/ddc)).
  - The paper notes that StepMania Online hosts over 350 GB of packs covering more than 100k songs, and that songs "often carry copyright limits", so researchers usually gather the audio themselves and align it to the metadata ([ar5iv](https://ar5iv.labs.arxiv.org/html/1703.06891)).
- **Audio features:**
  - Mono audio at 44.1 kHz; STFTs with 23, 46 and 93 ms windows at a 10 ms stride.
  - 80 log-mel bands (computed with Essentia); ±7 frames of context, giving a 15×80×3 input tensor; each band normalised ([ar5iv](https://ar5iv.labs.arxiv.org/html/1703.06891)).
- **Placement post-processing:** Per-frame probabilities (one per 10 ms) are convolved with a Hamming window to suppress double peaks, then thresholded. The threshold is set separately for each difficulty level ([ar5iv](https://ar5iv.labs.arxiv.org/html/1703.06891)).
- **Placement metric:** A predicted step is a true positive if it lies within **±20 ms** of a ground-truth step. The paper reports F-score_c (per-chart, averaged), F-score_m (micro, pooled over charts) and PR-AUC ([ar5iv](https://ar5iv.labs.arxiv.org/html/1703.06891)).
- **Placement results** ([ar5iv](https://ar5iv.labs.arxiv.org/html/1703.06891)):

  | Model | Dataset | PR-AUC | F-score_c | F-score_m |
  |---|---|---|---|---|
  | LogReg | Fraxtil | 0.601 | 0.609 | 0.667 |
  | MLP | Fraxtil | 0.659 | 0.665 | 0.726 |
  | CNN | Fraxtil | 0.671 | 0.678 | 0.750 |
  | C-LSTM | Fraxtil | 0.682 | 0.681 | 0.756 |
  | LogReg | ITG | 0.599 | 0.634 | 0.652 |
  | MLP | ITG | 0.637 | 0.671 | 0.704 |
  | CNN | ITG | 0.677 | 0.689 | 0.719 |
  | C-LSTM | ITG | 0.680 | 0.697 | 0.721 |

- **Difficulty effects** ([ar5iv](https://ar5iv.labs.arxiv.org/html/1703.06891)):
  - Scores depend strongly on difficulty: the C-LSTM reaches F-score 0.844 on Fraxtil's hardest charts but only 0.389 on its easiest.
  - The easiest charts average under one step per second; the hardest exceed seven.
  - The authors attribute the low scores on easy charts to class imbalance.
  - Difficulty enters as a one-hot input, which the authors found informative.
- **Selection model:** An LSTM language model over arrow-combination tokens, with Δ-time, Δ-beat and beat-phase features ([ar5iv](https://ar5iv.labs.arxiv.org/html/1703.06891)).
  - Fraxtil: a 5-gram Kneser-Ney baseline scores perplexity 3.681 and accuracy 0.528; the best model (LSTM64 + Δ-beat + beat phase) scores 3.011 and 0.613.
  - ITG: the 5-gram baseline scores 5.847 and 0.356; the best model (LSTM64 + Δ-time) scores 4.284 and 0.454.
  - Conditioning selection on difficulty and author overfit quickly.
- **Human evaluation:** The public demo had 220 players who produced 1,370 charts. 22 respondents rated satisfaction at a mean of 3.87 on a 1-5 scale ([ar5iv](https://ar5iv.labs.arxiv.org/html/1703.06891)).
- **Later re-implementations score DDC far lower than DDC reported for itself:**
  - Dance Dance ConvLSTM (2025) re-implemented DDC at a 20 ms tolerance on Fraxtil and got F1 0.5797 (Max-F1 0.7127) ([arXiv HTML](https://arxiv.org/html/2507.01644v1)).
  - ITGPT (2026) got DDC F1 0.5006 (Max-F1 0.7317) on an expanded Fraxtil set ([arXiv HTML](https://arxiv.org/html/2607.14148v1)).
  - GenéLive! re-ran DDC at ±50 ms on Love Live! data and got F1^m 0.7514 ([ar5iv](https://ar5iv.labs.arxiv.org/html/2202.12823)).
- **Derived tools:** Beat Sage (by Chris Donahue and Abhay Agarwal) uses the same two-network split, timing first and block type second ([UploadVR](https://uploadvr.com/beat-sage-ai-beat-saber-custom/); [Road to VR](https://roadtovr.com/beat-saber-project-uses-ai-generate-custom-beat-maps-song/)). DeepSaber's stage 1 can be DDC itself ([GitHub](https://github.com/oxai/deepsaber)).

### Inferences
- DDC's placement/selection split maps directly onto a pipeline of per-stem onset detection followed by a selector. The difference is that DDC learns placement from human charts, whereas this team measures events with detectors and lets a rule-based selector choose among them.
- DDC's ±20 ms tolerance is tighter than most later papers (GenéLive! ±50 ms, STRUM ±100 ms) but still looser than a 5 or 10 ms analysis, and the scored times sit on a 10 ms frame grid. DDC numbers therefore say nothing about sample-accurate sync.
- DDC itself and later re-runs of it score between 0.50 and 0.76 F1 depending on dataset, threshold protocol and tolerance. Baselines must be re-run under one protocol; numbers copied across papers are not comparable.
- Learned placement is weakest on easy charts (0.389 F-score on Fraxtil's easiest). That supports deriving easy tiers by rule-based selection rather than predicting them.

### Gaps
- The Hamming window length and the per-difficulty threshold values were not in the fetched text.
- The ITG packs are commercial game content. I found no licence statement for redistributing their audio; the paper only says songs often carry copyright limits.
- The Fraxtil packs are downloadable from the author's site (fra.xtil.net), but I found no explicit audio licence.
- The DDC paper calls its dataset publicly available, whereas the repo only provides build scripts pointing at the original packs. I could not reconcile what "publicly available" covers.

## 2. Other learned chart generators: TaikoNation, GenéLive!, Dance Dance Gradation, BeatLearning, osumapper, Mapperatorinator / osu-diffusion, Beat Sage, DeepSaber, InfernoSaber, Beat Saber work, and 2023-2026 successors

### Takeaway
Almost every system learns a whole-song chart for one game (DDR/ITG, Taiko, Love Live!, osu!, Beat Saber). None of them is instrument-aware except GenerationMania's keysound handling (Section 4). Research systems report onset/event F1 at tolerances from 20 to 50 ms, or grid-based scores; most community tools (osu!, Beat Saber) report no quantitative evaluation at all. The 2023-2026 trend is toward Transformers and toward beat-grid formulations. Those formulations depend on a known or estimated BPM and score on a beat grid rather than in milliseconds.

### Cited Findings

#### TaikoNation (Halina and Guzdial, FDG 2021) and follow-ups
- **Paper and code:** arXiv 2107.12506 ([arXiv](https://arxiv.org/abs/2107.12506v1)); code at github.com/emily-halina/TaikoNationV1 ([ar5iv](https://ar5iv.labs.arxiv.org/html/2107.12506)).
- **Model** ([ar5iv](https://ar5iv.labs.arxiv.org/html/2107.12506)):
  - CNN front end, two 64-unit LSTM layers and a softmax output that jointly predicts the next 4 timesteps over 7 classes: none, small Don, big Don, small Kat, big Kat, drumroll, denden.
  - Input is 16 segments of 80-band mel spectrogram (368 ms) plus the previous 15 note segments.
  - Time resolution is 23 ms per timestep.
  - Placement and selection are joint; it is not per-instrument.
- **Data:** 100 approved osu!taiko community charts (90/10 train/validation split), with audio as 192 kbps MP3. The paper is inconsistent on the count: Section 3.2 says 100 charts, while the contribution list says 110 (100 Taiko plus 10 DDR for comparison) ([ar5iv](https://ar5iv.labs.arxiv.org/html/2107.12506)).
- **Metrics** ([ar5iv](https://ar5iv.labs.arxiv.org/html/2107.12506)):
  - DCRand: per-timestep agreement with random noise.
  - DCHuman: per-timestep agreement with the human chart.
  - OCHuman: like DCHuman, but a note matches if the generated chart has a note within ±1 timestep (±23 ms).
  - Over. P-Space: the share of possible 8-timestep patterns that a chart uses.
  - HI P-Space: the share of human patterns that the model also produces.
- **Results** ([ar5iv](https://ar5iv.labs.arxiv.org/html/2107.12506)):

  | Metric | DDC | TaikoNation |
  |---|---|---|
  | Over. P-Space | 15.938% | 21.328% |
  | HI P-Space (Taiko) | 83.160% | 94.117% |
  | HI P-Space (DDR) | 78.700% | 92.470% |
  | OCHuman (Taiko) | 83.45% | 79.323% |
  | DCHuman (Taiko) | 77.900% | 74.987% |

  TaikoNation wins on patterning and loses slightly on onset agreement.
- **Human evaluation:** None. The authors leave a human-subject study to future work ([ar5iv](https://ar5iv.labs.arxiv.org/html/2107.12506)).
- **KiaiTime (AIIDE 2021 demo):** a mixed-initiative Taiko chart editor that uses TaikoNation as its generator ([AAAI OJS](https://ojs.aaai.org/index.php/AIIDE/article/download/18916/18681)) (snippet only).
- **Time-based Chart Partitioning (Hanzen, Halina, Guzdial, AIIDE 2025):** combines neural onset detection, symbolic beat snapping and a time-partitioning pattern-matching step to improve local coherence ([AAAI OJS](https://ojs.aaai.org/index.php/AIIDE/article/view/36808)). It reportedly achieves higher onset precision and better local pattern coherence than AutoOsu on osu!mania (snippet only; the page blocked automated access).

#### GenéLive! (Takada et al., KLab and Kyushu University, AAAI 2023)
- **Paper and code:** arXiv 2202.12823 ([arXiv](https://arxiv.org/abs/2202.12823)); AAAI 2023 ([AAAI](https://ojs.aaai.org/index.php/AAAI/article/view/25657)).
  - The repository is listed as github.com/KLab/AAAI-23.6040 ([GitHub](https://github.com/klab/aaai-23.6040)); the ar5iv text gives github.com/KLab/AAAI-23. Some production code and proprietary data are excluded ([ar5iv](https://ar5iv.labs.arxiv.org/html/2202.12823)).
- **Model** ([ar5iv](https://ar5iv.labs.arxiv.org/html/2202.12823)):
  - Built on DDC: mel spectrogram (32 ms window and stride, 229 bands over 0-16 kHz, 20 s chunks), four conv-stacks at different temporal resolutions, a 2-layer BiLSTM and a sigmoid output per frame.
  - The temporal pooling scales are 32, 512, 2048 and 4096 ms.
  - A **beat guide** input marks each frame 2 at the first beat of a bar, 1 at other beats and 0 elsewhere. It is computed from the song's BPM and time signature.
  - Difficulty enters as a constant flag from 10 (Beginner) to 50 (Challenge).
- **Scope:** The paper covers only the **onset (placement) model**. A separate "sym" model picks the action type (tap or flick) but is not described. Lane selection is not addressed ([ar5iv](https://ar5iv.labs.arxiv.org/html/2202.12823)).
- **Data** ([ar5iv](https://ar5iv.labs.arxiv.org/html/2202.12823)):
  - Proprietary KLab charts: "Love Live! All Stars" (163 songs, 501 charts, 4 difficulties) and "Utapri" (140 songs, 579 charts, 5 difficulties).
  - Open data: DDC's Fraxtil and ITG sets.
  - 8:1:1 splits.
- **Metric:** F1^m (micro) and F1^c (per chart), with a true positive within **±50 ms**; results are the median over 10 runs ([ar5iv](https://ar5iv.labs.arxiv.org/html/2202.12823)).
- **Results on Love Live! All Stars (F1^m)** ([ar5iv](https://ar5iv.labs.arxiv.org/html/2202.12823)):

  | Difficulty | GenéLive! | DDC |
  |---|---|---|
  | All | 0.8019 | 0.7514 |
  | Beginner | 0.8664 | 0.7839 |
  | Expert | 0.7955 | 0.7603 |

  - A one-sided Wilcoxon test gives p = 7.85×10⁻⁵.
  - Removing the beat guide lowers "All" from 0.8019 to 0.7627.
  - One model trained on all difficulties beat per-difficulty models on Utapri, but not on StepMania.
- **Deployment evaluation** ([ar5iv](https://ar5iv.labs.arxiv.org/html/2202.12823)):
  - In production at KLab since July 2020; the paper cites 110 "Love Live! All Stars" songs in this context.
  - Chart creation time per song fell from about 40 h to about 20 h.
  - In an 8-bar Advanced example, artists kept 21 of 22 generated notes and added 3.
  - Against the artist-modified final chart (quantised to 8th notes): precision 0.72, recall 0.91, accuracy 0.85.

#### Dance Dance Gradation (Tsujino and Yamanishi, ICEC 2018) and Liang et al. (ICEC-JCSG 2019)
- **Dance Dance Gradation: A Generation of Fine-Tuned Dance Charts**, ICEC 2018, IFIP LNCS 11112 ([IFIP/HAL](https://dl.ifip.org/IFIP-LNCS-11112/hal-02128628)). It trains a network on charts of several difficulties to learn how harder and easier charts relate, so that it can produce charts at tuned difficulty levels (snippet only; full text not retrieved).
- **Liang, Li and Ikeda (ICEC-JCSG 2019):** "Procedural content generation of rhythm games using deep learning methods" uses a 2-step approach, timestep generation then action-type generation ([AutoOsu extended abstract, reference list](https://issyun.github.io/autoosu/AutoOsu-extended-abstract.pdf)).

#### DDR/ITG successors: Dance Dance ConvLSTM (2025) and ITGPT (2026), both by Miguel O'Malley
- **DDCL** ([arXiv](https://arxiv.org/abs/2507.01644); [HTML](https://arxiv.org/html/2507.01644v1)):
  - A branched bidirectional ConvLSTM on Fraxtil that outputs **48 binary placement predictions per beat**.
  - BPM is estimated beforehand with van de Wetering's algorithm (the one ArrowVortex uses) and fed in as an input. No Hamming or tolerance window is used.
  - F1 0.7245 versus DDC's 0.5797 (DDC scored at 20 ms); selection accuracy 0.5814 versus 0.4974.
  - Code at github.com/miguelomalley/DDCL.
- **ITGPT** ([arXiv](https://arxiv.org/abs/2607.14148); [HTML](https://arxiv.org/html/2607.14148v1)):
  - Data: an expanded Fraxtil set of 8 packs, 253 songs, 952 charts and 38.85 h (584,644 steps).
  - Model: a hierarchical Transformer over beat, bar and phrase levels with 48 positions per beat; BPM from the ArrowVortex algorithm.
  - Placement F1: ITGPT 0.7801, DDCL 0.7033, DDC 0.5006. Max-F1: ITGPT 0.8022 versus GOCT 0.7754.
  - Selection accuracy: 0.5908.
  - Placement takes 0.06 s per chart on an RTX 3080.
  - The paper states DDC's tolerance as "2020ms", which is probably a typo for 20 ms.
  - Code at github.com/miguelomalley/ITGPT.

#### osu! research systems
- **AutoOsu (Sihun Lee and Dasaem Jeong, Sogang University; ISMIR 2023 LBD)** ([extended abstract](https://issyun.github.io/autoosu/AutoOsu-extended-abstract.pdf)):
  - Target: osu!mania 4K.
  - Model: a CRNN in which a bidirectional GRU detects onsets and an autoregressive GRU generates actions over 256 action tokens (4 keys × {none, note, hold start, hold end}). **Both GRUs receive audio**, whereas DDC-style pipelines give audio only to the placement model.
  - Inputs: multi-timescale STFT (23/46/93 ms windows, 10 ms stride), beat number and beat phase. It assumes a constant tempo and 4/4.
  - Data: 400 songs (16.4 h), 1,126 charts, star rating below 4.0.
  - Inference needs manual tempo and first-downbeat offset, taken from osu!'s tap-tempo feature.
  - Results: no significant difference in validation perplexity against a control model, but qualitatively better alignment of holds and compound notes with salient musical events.
  - Dataset, code and weights at github.com/issyun/AutoOsu.
  - The abstract's footer says "22nd Int. Society for Music Information Retrieval Conf., Online, 2023", which is internally inconsistent.
- **Beat-Aligned Spectrogram-to-Sequence ("GOCT"; Jayeon Yi, Sungho Lee, Kyogu Lee; ISMIR 2023 LBD; arXiv 2311.13687)** ([arXiv](https://arxiv.org/abs/2311.13687); [HTML](https://arxiv.org/html/2311.13687v1)):
  - Target: osu!mania 4K. 14,648 charts on 3,166 songs were collected; 6,781 charts on 2,004 songs remained after filtering.
  - The spectrogram hop is **1/48 of a beat**, so input length is measured in beats. The model is a 3-layer encoder-decoder Transformer generating two beats at a time.
  - F1 (%): Fraxtil 78.9 when pretrained on osu!mania (C-LSTM 75.6); ITG 74.3 (72.1); osu!mania 84.6 (83.9).
  - Ablation at a 30 ms tolerance: beat alignment raises F1 from 70.0 to 87.9 on 8th notes and from 9.2 to 59.2 on 12ths. The unaligned outputs drifted in time.
  - The model fails on very low-difficulty Fraxtil and ITG charts.
  - Code and demos at stet-stet.github.io/goct.
- **Transfer Learning for Rhythm Game Chart Generation from Music Transcription and Across Games (Sojeong An, Nathan Pruyne, Chris Donahue, Dasaem Jeong; arXiv 2610.14955, Oct 2026)** ([arXiv](https://arxiv.org/abs/2610.14955); [HTML](https://arxiv.org/html/2610.14955)):
  - A frozen encoder from a transcription model (MuScriptor, layer 19) feeds a Transformer decoder.
  - Data:
    - osu! ranked sets from catboy.best: standard 2,111 songs, 8,687 charts, 117.9 h; taiko 1,845 songs, 7,734 charts, 92.6 h; mania 1,955 songs, 6,268 charts, 99.5 h.
    - Clone Hero from Chorus Encore: 2,782 songs and charts, 210.6 h, Expert lead guitar only.
  - Matching tolerance is **25 ms**. Event F1 additionally requires the note type to match.
  - Results (Table 2), standard mode: MuScriptor event F1 0.433 and onset F1 0.657, against C-LSTM (scratch) 0.420/0.654 and MERT 0.420/0.651. Taiko: MuScriptor 0.403/0.746.
  - Detailed results are in Section 4 below.

#### osu! community tools
- **osumapper** ([GitHub](https://github.com/kotritrona/osumapper)):
  - Generates osu!standard maps; a separate Colab notebook covers mania.
  - The rhythm model is a CNN/LSTM plus dense layers over FFT windows, with BPM, tick length and slider length as timing inputs. It classifies note types.
  - Positions come from a GAN "flow" model.
  - Trains on the user's own maps. No evaluation is reported. Apache-2.0.
- **BeatLearning** ([GitHub](https://github.com/sedthh/BeatLearning)):
  - Model: "BEaRT", a BERT-like masked encoder trained for tempo regression and masked-token prediction.
  - Tokens are 100 ms chunks, each encoding up to 2 events at 10 ms precision.
  - Supports osu! simple hit objects only, on 1, 2 or 4 tracks.
  - No metrics are reported. Runs on CPU but "takes forever". Apache-2.0.
  - The README recommends Mapperatorinator instead.
- **Mapperatorinator (OliBomby)** ([GitHub](https://github.com/OliBomby/Mapperatorinator)):
  - A modified Whisper encoder-decoder (about 219M parameters, RoPE, Flash Attention) from mel frames to an event vocabulary. It is built on osuT5 and osu-diffusion.
  - Generates all 4 osu! modes, including timing points. A "super timing generator" runs timing inference 20 times and averages the results.
  - Positions are decoded on a 32 px grid, refined to 2 px, then refined by an osu-diffusion model specialised to the last 10% of the noise schedule.
  - Conditioning: gamemode, difficulty, mapper ID, year (2007-2024) and descriptors, with classifier-free guidance.
  - Long songs are processed in 16.4 s windows with 90% overlap.
  - Trained for about 5,700 GPU-hours over 261 runs.
  - No evaluation metrics are described, apart from a `calc_fid.py` file. GPU-oriented (CUDA or ROCm). MIT licence.
  - Default training data is the Hugging Face dataset project-riz/osu-beatmaps.
- **project-riz/osu-beatmaps (the data behind Mapperatorinator)** ([Hugging Face](https://huggingface.co/datasets/project-riz/osu-beatmaps)):
  - 213,068 beatmaps over 46,386 tracks: 2,526 h of audio and 8,419 h of playable charts, dated 2007-2025.
  - **Audio is included** (original files and a 64 kbps Opus copy).
  - Terms: "subject to the osu! Terms of Service" and "for research purposes only". The audio is copyrighted by its owners.
- **Mug Diffusion** ([GitHub](https://github.com/Keytoyze/Mug-Diffusion)) (snippet only):
  - A Stable-Diffusion-derived model for 4K vertical-scroll charts.
  - The README declares generated charts CC0 but the weights non-commercial; an aggregator lists the repo as MIT, which conflicts.
- **Ensomi R2** ([Hugging Face](https://huggingface.co/sed-i/ensomi-r2)) (snippet only): produces an osu!mania 4K chart from audio for a target star rating from 2 up to 6.

#### Beat Saber and other VR games
- **Beat Sage (Chris Donahue and Abhay Agarwal)** ([UploadVR](https://uploadvr.com/beat-sage-ai-beat-saber-custom/); [Road to VR](https://roadtovr.com/beat-saber-project-uses-ai-generate-custom-beat-maps-song/)):
  - Two networks: one predicts when blocks appear, the second maps each timestamp to a block type (colour and direction, including combinations).
  - Trained on human-made levels.
  - No paper and no published metrics were found.
- **DeepSaber (OxAI Labs, Guillermo Valle)** ([GitHub](https://github.com/oxai/deepsaber)):
  - Stage 1 decides when notes go, using a WaveNet-style model or DDC. Stage 2 decides which notes, using a DeepSaber model with beam search over a reduced state space of common note states.
  - Trained on Expert and ExpertPlus maps scraped from BeastSaver/BeatSaver.
  - No metrics; a `--peak` threshold sets density. GPL-3.0.
- **InfernoSaber** ([GitHub](https://github.com/fred-brenner/InfernoSaber---BeatSaber-Automapper)):
  - A multi-stage automapper. Its v2 bundle produces intensity, timing, positions, arrows, multipliers, hazards and arcs.
  - Trained on "hundreds of user-created maps".
  - Difficulty is loosely based on star rating; difficulty 5 targets about 5 coloured notes per second.
  - No metrics; benchmarking the timing model against human maps is listed as planned. MIT.
- **Beat Saber Automapper (kwoolford, 2026)** ([project page](https://kwoolford.github.io/project/beatsaber-automapper/)):
  - A shared audio encoder feeds three stages: onset detection (a TCN plus Transformer trained on fuzzy labels), a note-sequence decoder (183 tokens, with flow and ergonomics losses) and a lighting decoder.
  - Trained on a high-rating slice of BeatSaver.
  - Evaluated with a "playability plus style-closeness" composite, but no numbers are published.
  - Repo at github.com/Kwoolford/beatsaber_automapper.
- **Level generation for rhythm VR games (Rizhko, bachelor's thesis, arXiv 2304.06809)** ([arXiv](https://arxiv.org/abs/2304.06809)): targets Ragnarock, not Beat Saber. Placement uses predominant local pulse (PLP); selection uses a GRU.
- **Robo-Saber (Kim et al., Eurographics 2026, CGF 45(2) e70353)** ([arXiv](https://arxiv.org/abs/2602.18319)): a physics-based player model that generates VR movements from in-game object arrangements, presented as a **playtesting agent** for Beat Saber. It is trained on BOXRR-23.
- **Other generators found but not inspected:** Lolighter (algorithmic map and lightshow generation) ([GitHub](https://github.com/Loloppe/Lolighter)) (snippet only).

### Inferences
- Only GenerationMania (Section 4) is instrument-aware among these systems. Every other system models the whole mix with one chart per difficulty, so none offers a ready model for per-instrument selection.
- The beat-grid formulations (GOCT, DDCL, ITGPT, AutoOsu, and GenéLive's beat guide) depend on correct BPM and phase. Their gains are partly from quantising to a grid, which is the opposite of the team's invariant that nothing is quantised except in exporters. They also make sub-grid timing errors invisible to the metric.
- Community generators (osu!, Beat Saber) publish essentially no metrics. Their claim of quality rests on community use, so they serve as references for format and feature design rather than as evaluated baselines.
- On CPU: Mapperatorinator is GPU-oriented and BeatLearning is slow on CPU. ITGPT reports sub-second placement on a GPU. No research paper here reports CPU inference times.

### Gaps
- The Dance Dance Gradation full text (architecture, metrics, numbers) was not retrieved.
- The TCP (AIIDE 2025) evaluation details were not retrieved; the publisher's page blocked automated access.
- Beat Sage has no paper; its architecture, data size and evaluation are unpublished as far as I found.
- I did not open the osu-diffusion repository itself (github.com/OliBomby/osu-diffusion). It is described here only through Mapperatorinator's README.
- I found no peer-reviewed Beat Saber generation paper with quantitative onset metrics. auto-beatsaber_wimir2019 (github.com/utstikkar/auto-beatsaber_wimir2019) appeared in search results but was not inspected.

## 3. Guitar Hero / Clone Hero / Rock Band / YARG chart generation

### Takeaway
Before 2025 this area had student and community projects only. Two arXiv papers now exist:
- **audio2chart** (Nov 2025): learned 5-fret plus open-note chord tokens on a 20 or 40 ms grid, scored with token accuracy and perplexity.
- **STRUM** (May 2026): the closest existing analogue to "split beatmaps". It separates the mix with htdemucs_6s and runs per-instrument chains for drums, guitar, bass, vocals and keys, with rule-based pitch-to-lane mapping. It is scored at ±100 ms with a per-song offset search.

Neither paper generates difficulty tiers. Community tools derive lower difficulties from Expert by rules (EasyChartGenerator, midi-ch, CAT in REAPER), following the Rock Band Network reduction guidelines. I could not find a project called "Chart-Hero" that generates AI drum charts.

### Cited Findings

#### Research papers
- **audio2chart (Riccardo Tripodi, arXiv 2511.03337, Nov 2025)** ([arXiv](https://arxiv.org/abs/2511.03337); [HTML](https://arxiv.org/html/2511.03337v1)):
  - Model: a frozen EnCodec audio encoder and a 1D conv adapter feed a Transformer decoder (25M or 227M parameters) with cross-attention.
  - Tokens are 63 non-empty combinations of 5 frets plus open note; chords are single tokens. Time is handled with pad tokens on a **20 ms or 40 ms grid**, with 40 ms preferred.
  - Sustains, HOPOs, taps and star power are in the data but not modelled.
  - Data: about 10,000 audio/chart pairs from "the online community", covering Lead Guitar, Bass, Drums and Keys at Expert, Hard, Medium and Easy (Expert is 70.4%). Genres are mostly metal and rock.
  - The paper does not state the data source or whether the audio may be redistributed.
  - Metrics are accuracy and perplexity over full sequences and over non-pad tokens; there is **no ms-tolerance F1 and no human study**.
  - Best non-pad accuracy is 0.761, with perplexity 2.169 (40 ms grid, 227M parameters).
  - The unconditional model scores higher on full-sequence accuracy (0.952) only because pads are easy to predict; the paper argues the non-pad metrics are the meaningful ones.
  - Trained on one AMD MI300X GPU.
  - Code at github.com/3podi/audio2chart; models at huggingface.co/3podi.
  - It claims "no working solution" for automatically charting Guitar Hero songs existed before it.
- **STRUM (Joshua Opria, arXiv 2605.12135, May 2026, CC BY 4.0)** ([arXiv](https://arxiv.org/abs/2605.12135); [HTML](https://arxiv.org/html/2605.12135)):
  - Separation: the mix is separated "once with htdemucs_6s into six stems" **at inference**, and all five instrument chains use those stems.
  - Drums: a two-stage CRNN onset detector on 128-bin mel, a 6-model ensemble assigning 7 Clone Hero classes, a drum-stem energy arbiter, a tom-refinement CNN and 5 rule-based heuristics.
  - Guitar and bass: an OnsetCRNN on the stem, a pYIN monophonic pitch contour, and a **rule-based 5-fret mapper "conditioned on the running tonic estimate"**.
  - Vocals: Whisper word timestamps, with pYIN aligned to word boundaries by DTW and quantised to MIDI semitones.
  - Keys: librosa `onset_detect` and `piptrack` on the piano stem, with lanes assigned by **relative pitch in a sliding window**; a separate Pro Keys pass keeps full chromatic resolution.
  - Difficulty tiers are not mentioned.
  - Training data is described only as "charts that volunteers authored". There are no sizes and no audio licence.
  - Licence MIT; code, weights, benchmark manifest and evaluator at github.com/opria123/strum and huggingface.co/opria123/strum. A desktop app, "Octave", is also released.
- **STRUM evaluation** ([HTML](https://arxiv.org/html/2605.12135)):
  - Onset precision, recall and F1 at **±100 ms** with greedy matching; lane accuracy is reported separately.
  - A **per-song global offset search** (±200 ms at 10 ms steps) picks the offset that maximises drums F1 and applies it to all instruments.
  - The benchmark is described as 30 songs but n = 29: songs had to pass a drum-stem RMS threshold of 0.018 after htdemucs_6s separation.
  - Results: drums F1 0.838 (P 0.823, R 0.854); bass 0.694; guitar 0.651; vocals 0.539. Keys are not reported because too few benchmark songs had keys charted.
  - The drum onset model (V14) alone reaches F1 0.939 at ±50 ms on 250 held-out community charts.
  - No human study and no runtime figures are reported.
- **Transfer-learning paper, Clone Hero subset** ([HTML](https://arxiv.org/html/2610.14955)): uses Expert lead guitar from Chorus Encore (2,782 songs, 210.6 h). The authors note that Clone Hero charts "follow a single instrument part, usually guitar", while osu! modes follow the whole song's beat.
- **TensorHero ML (UC Berkeley MIMS capstone, 2022; Waissbluth, Popescu, Hu, Carr)** ([project page](https://www.ischool.berkeley.edu/projects/2022/tensorhero-ml)): a PyTorch Transformer from raw audio to playable Guitar Hero charts. The page gives no data source and no metrics.

#### Community tools
- **tab-hero** ([Hugging Face](https://huggingface.co/MattGroho/tab-hero/blob/main/README.md)):
  - An encoder-decoder Transformer (about 150M parameters) from 128-mel input to 4-token note groups: time delta, fret combination, modifier and duration.
  - Supports 4 difficulties and 4 instrument types (lead, bass, rhythm, keys). HTDemucs is "recommended for mixed audio but not required".
  - The only reported metric is validation loss (0.1085). MIT.
- **Audio2Hero** ([Hugging Face](https://huggingface.co/Tim-gubski/Audio2Hero)) (snippet only): an encoder-decoder Transformer fine-tuned to produce Guitar Hero chart files from audio.
- **CH Chart AI Generator** ([itch.io](https://gonzalopro25xd.itch.io/clone-hero-chart-ai-generator)) (snippet only): a Windows tool that generates .chart files from any MP3. The method is undocumented.
- **EasyChartGenerator** ([GitHub](https://github.com/eerovil/EasyChartGenerator)): generates Easy, Medium and Hard from an Expert `.chart`, for guitar and drums. The rules are undocumented and there is no evaluation. MIT.
- **midi-ch** ([GitHub](https://github.com/EFHIII/midi-ch)):
  - Converts MIDI to Clone Hero in a web app. GPL-3.0.
  - Fret count is set per difficulty: 5 for Expert and Hard, 4 for Medium, 3 for Easy. Open notes are optional.
  - Reduction controls: "Max BPS" drops notes above a notes-per-second threshold; others cap chord size and set gaps for repeated notes.
  - When several instrument tracks are toggled, the chart "prefers higher notes".
  - Exported charts include `Bad_Different_Fret`, `Bad_Too_Low` and `Bad_Too_High` events that flag likely mistakes.
- **auto-chart-engine** ([PyPI](https://pypi.org/project/auto-chart-engine/)) (snippet only): converts drum MIDI to Clone Hero `.chart` using a fixed GM-drum-to-lane mapping. It does not use audio.
- **Reductions in Rock Band authoring practice** ([Rhythm Gaming World forum](https://rhythmgamingworld.com/?p=397602)) (snippet only):
  - Forum replies recommend the CAT tools in REAPER, or Onyx, for auto-generating lower difficulties from an Expert-only chart, noting the result "would not be polished".
  - CAT cannot do Pro Keys reductions.
  - The Rock Band Network documentation has reduction guidelines for each instrument.
- **Onyx (mtolly)** ([GitHub](https://github.com/mtolly/onyx)):
  - A toolkit for "converting and building songs" for Rock Band, Guitar Hero, Clone Hero and similar games. GPL-3.0; the author's transcriptions are CC BY-SA 4.0.
  - The README does not document any reduction or auto-charting feature.

#### Guitar tablature transcription (TabCNN)
- **TabCNN (Wiggins and Kim, ISMIR 2019)** ([arXiv 2405.14679](https://arxiv.org/html/2405.14679v3); [arXiv 2204.08094](https://arxiv.org/pdf/2204.08094v1.pdf)) (snippet only; neither page was opened):
  - Follow-up papers describe it as predicting a fret class for each string over constant-Q transform windows. It is a small 3-layer CNN, trained and cross-validated (6-fold) on GuitarSet.
  - Later work notes that GuitarSet is small, has label noise, and overstates real-world performance.
  - I found no chart generator that uses TabCNN.

### Inferences
- STRUM is the only published per-instrument, separation-first pipeline for Clone Hero/YARG, and its architecture closely matches this project: htdemucs_6s, per-stem detectors and rule-based lane mapping. Its ±100 ms tolerance and per-song offset search are, however, far looser than a 5/10/20/50 ms report. The offset search also hides any global bias by construction. It is a useful design reference, not a timing benchmark.
- Learned token models (audio2chart, tab-hero) quantise time to 20-40 ms grids and score token accuracy. Their numbers cannot be compared with millisecond onset F1 and say nothing about sub-grid sync.
- Lane assignment for pitched instruments is rule-based in STRUM: tonic-relative for guitar and bass, sliding-window relative pitch for keys. midi-ch uses fret counts per difficulty, a notes-per-second cap and a preference for higher notes. These rules are the closest precedent for this project's rule-based selector. Lower difficulties are produced by reduction from Expert in every practical tool found.

### Gaps
- I found no project named "Chart-Hero" that generates AI drum charts for Clone Hero, despite several searches. The closest are STRUM (drums included) and drum-hero (github.com/peancored/drum-hero, not inspected). github.com/nb48/chart-hero is a manual chart editor.
- I found no peer-reviewed paper on generating Guitar Hero charts from MIDI. midi-ch's exact pitch-to-fret algorithm is undocumented in its README.
- The TensorHero capstone PDF (metrics, data source) was not reviewed.
- audio2chart's and STRUM's training-data sources and audio licences are not stated in the papers.
- CloneCharter, a Clone Hero generator on Hugging Face, appeared in search results but was not inspected.

## 4. Instrument-specific work: drums via automatic drum transcription (ADTOF), keysound-aware generation, separation before charting, and lane assignment for melodic parts

### Takeaway
- **Drums:** The strongest instrument-specific line is ADTOF (Zehren, Alunno, Bientinesi). It converts crowdsourced Rock Band, Phase Shift and Clone Hero drum charts into training data for drum transcription. The data total 114 h (RGW) plus 245 h (YT), in 5 classes, scored at a 50 ms tolerance. The audio is not distributed: only mel features, on request, under a non-commercial licence. ADTOF also showed that raw community charts are timed to only about 40 ms; realignment brings them to about 20 ms.
- **Keysounds:** GenerationMania (Beatmania IIDX/BMS) is the only instrument-aware learned charting work found. It classifies keysounded samples into 27 instrument classes to decide which notes are playable.
- **Separation before charting:** Only STRUM uses it as a core step. tab-hero recommends HTDemucs.
- **Melodic lanes:** Lane assignment is rule-based (STRUM) or learned as fret-combination tokens (audio2chart, tab-hero).

### Cited Findings

#### ADTOF: drum transcription trained on rhythm-game charts
- **ISMIR 2021 paper** ([arXiv](https://arxiv.org/abs/2111.11737); PDF text read from [arXiv PDF](https://arxiv.org/pdf/2111.11737)):
  - Built from Rock Band and Phase Shift "custom charts" shared by players. Each chart bundles the audio with the drum annotations.
  - Size: 114 h in 5 classes, compared with ENST 1.02 h, MDB 0.35 h and RBMA 1.72 h.
  - Many annotations were misaligned with the real onsets. They were corrected with Driedger et al.'s beat-annotation alignment.
  - Label inconsistencies were resolved by reducing the class set.
  - A CRNN trained on ADTOF alone matches the state of the art that was trained on multiple datasets.
- **Signals 2023 paper, "High-Quality and Reproducible Automatic Drum Transcription from Crowdsourced Data"** (DOI 10.3390/signals4040042) ([MDPI](https://www.mdpi.com/2624-6120/4/4/42)):
  - Datasets: **ADTOF-RGW** has 1,739 tracks and 114 h from Rhythm Gaming World; **ADTOF-YT** has 2,924 tracks and 245 h, drawn from high-quality community charts.
  - Classes: KD (orange pad); SD (mostly red); TT (yellow, blue and green toms); HH (mostly yellow cymbal); CY+RD (blue and green cymbals).
  - Game pads are mapped to instruments by an expert system based on the annotator community's guidelines.
  - Alignment improved timing precision **"from about 40 ms to about 20 ms"**, judged by where F-measure plateaus as the tolerance widens.
  - Evaluation uses a **50 ms hit tolerance**, with F-measure summed over tracks and instruments.
  - F-measure for the frame-synchronous RNN: ADTOF-RGW 0.83, ADTOF-YT 0.85, RBMA 0.65, ENST 0.78, MDB 0.81. The self-attention variant is similar.
  - Limitations: inconsistent annotator expertise, a metal and rock genre bias, and remaining timing errors. Pre-training on synthetic data hurt (the authors call this "ossification").
  - Data availability: "available on request... not publicly available due to restrictions". Only extracted features are shared, in obfuscated windows, under a non-commercial licence.
- **Repository** ([GitHub](https://github.com/MZehren/ADTOF)):
  - 359 h in total, distributed as **mel-scale spectrograms** on request via Zenodo (doi 10.5281/zenodo.10084510). Repo content is CC BY-NC-SA 4.0.
  - Charts are converted to Phase Shift format with C3 CON Tools.
  - A PyTorch port loses about 0.2% F-measure.
- **ISMIR 2024 follow-up, "In-depth performance analysis of the ADTOF-based algorithm"** ([ISMIR 2024 program](https://ismir2024program.ismir.net/poster_68.html)):
  - Tom transcription is now "mostly solved".
  - Cymbals perform relatively poorly, and they are the main source of disagreement between annotators.

#### STRUM's drum chain (Clone Hero)
- Detected onsets are classified into 7 Clone Hero drum classes by a 6-model ensemble, then checked against htdemucs_6s drum-stem channel energy and refined with a tom CNN and heuristics. Drums score F1 0.838 at ±100 ms ([HTML](https://arxiv.org/html/2605.12135)).
- **Ground-truth ceiling:** "Only 89.0% of ground-truth events lie within ±100 ms of any audio onset peak. This sets a hard upper bound" on recall against community charts ([HTML](https://arxiv.org/html/2605.12135)).

#### Keysound-aware generation: GenerationMania (Beatmania IIDX / BMS)
- **Paper and code:** arXiv 1806.11170 ([arXiv](https://arxiv.org/abs/1806.11170v3); [ar5iv](https://ar5iv.labs.arxiv.org/html/1806.11170)). An AIIDE proceedings PDF appears in search results ([AAAI OJS](https://ojs.aaai.org/index.php/AIIDE/article/download/5224/5080)) (snippet only; not opened, so I have not confirmed it is this paper).
- **What it does:**
  - In a keysounded game every sound event is a sample. The system decides which events are **playable** and which play automatically, then assigns playable events to one of 8 controls.
  - A CNN sorts samples into **27 instrument categories**.
  - A "relational summary" holds the per-class probability of being playable over windows of 2, 4, 8, 16 and 32 beats.
- **Data:** BOF2011 ("BMS Of Fighters 2011" community event): 366 songs, 1,454 charts, 4,320,683 sound events (28.7% playable) and 171,808 unique samples. The sample classifier was trained on a separate set, BOFU (60,714 labelled samples), and reaches 84% accuracy.
- **Results:** The feed-forward selector reaches **F1 0.700** (P 0.762, R 0.662) on 145 test charts, against 0.564 for the best LSTM, 0.472 for an all-playable baseline and 0.291 for random.
- **Not evaluated:** Control (lane) placement is not evaluated quantitatively, and there is no human study.
- **Availability:** The paper says the implementation and dataset are at github.com/xxbidiao/GenerationMania.

#### Source separation before charting
- STRUM separates at inference with htdemucs_6s and also uses the separated drum stem to screen benchmark songs ([HTML](https://arxiv.org/html/2605.12135)).
- tab-hero recommends HTDemucs for mixed audio ([Hugging Face](https://huggingface.co/MattGroho/tab-hero/blob/main/README.md)).
- The STRUM model card lists Demucs v4, librosa, Whisper and Spotify Basic Pitch as dependencies ([Hugging Face](https://huggingface.co/opria123/strum)) (snippet only).

#### Lane assignment for melodic parts
- **STRUM** ([HTML](https://arxiv.org/html/2605.12135)): guitar and bass use pYIN monophonic pitch and a 5-fret mapping relative to a running tonic estimate; keys use lanes by relative pitch in a sliding window; vocals use pitches quantised to MIDI semitones.
- **audio2chart** learns joint fret-combination tokens (63 classes) instead of mapping pitch ([HTML](https://arxiv.org/html/2511.03337v1)).
- **midi-ch** takes pitch from MIDI, sets fret counts by difficulty, caps chord size and prefers higher notes when several tracks are merged ([GitHub](https://github.com/EFHIII/midi-ch)).
- **GenerationMania** uses a softmax over 8 controls plus heuristics, not evaluated quantitatively ([ar5iv](https://ar5iv.labs.arxiv.org/html/1806.11170)).

#### Evidence that per-instrument charts are a different target from whole-song charts
- In the transfer-learning paper, training osu!mania together with Clone Hero lead-guitar charts **lowered** mania onset F1 from 0.728 (mania only) to 0.707 and event F1 from 0.492 to 0.482. Joint training with the other two osu! modes instead raised them to 0.738 and 0.506 ([HTML](https://arxiv.org/html/2610.14955)).
- The drop with Clone Hero falls on onsets, not note types: the event-to-onset F1 ratio stays between 0.68 and 0.69 for all three models ([HTML](https://arxiv.org/html/2610.14955)).
- The authors conclude that shared data help only when games agree on charting style and music ([HTML](https://arxiv.org/html/2610.14955)).
- The data also differ in genre: 69% of the Clone Hero songs are metal or rock, while 70% of the mania songs are electronic, anime or game music ([HTML](https://arxiv.org/html/2610.14955)).

### Inferences
- ADTOF is the practical precedent for treating rhythm-game drum charts as drum-transcription ground truth. Its finding that the charts are timed to about 40 ms raw and about 20 ms after alignment, together with STRUM's 89% within ±100 ms, means that scoring against community charts at 5-10 ms mostly measures label noise.
- To get trustworthy tight-tolerance scores, it would help to use synthetic or click-anchored ground truth, as in the team's Tier A, or to realign the charts first, as ADTOF did.
- GenerationMania's "which events are playable" is structurally the same problem as this team's selector, which chooses among measured events. Its features suggest useful selector inputs: per-instrument class, and multi-scale playable-probability context over 2-32 beats. Its F1 of about 0.70 against human charts is a rough upper reference for learned selection.
- Mixing whole-song chart data (osu!) with per-instrument data (Clone Hero) hurt in the transfer study. Models or statistics learned from DDR or osu! corpora should therefore not be assumed to transfer to per-instrument charts.

### Gaps
- Pages 3-6 of the ADTOF ISMIR 2021 PDF had no extractable text, so its original 2021 tolerance and F-measure tables were not read; the 50 ms tolerance and the F-measures above come from the 2023 Signals paper.
- I did not find any other keysound-aware generator from 2024-2026 (BMS, IIDX or similar).
- I found no paper that evaluates per-instrument lane assignment (pitch to lanes) against human charts with a lane-accuracy metric. STRUM says lane accuracy is reported separately, but the fetched text gave no lane numbers.
- I found no work that separates sources before charting other than STRUM (and tab-hero's recommendation). None reports the effect of separation quality on chart quality.

## 5. Evaluation: ChartGenEval, metric pitfalls (shift-blindness, rewarding repetition), and human evaluation designs

### Takeaway
ChartGenEval (July 2026) is the only evaluation framework found that was built specifically for chart generation. It anchors timing to the official chart's authored tempo grid, never to its notes. It reports separate signals (timing clean rate at 6 ms, timing-error p99, grid-phase offset, and others) and tests every metric against dose-controlled corruptions. Its key findings:
- Chart-only statistics are **blind to whole-chart shifts**.
- Language-model **perplexity falls by 37%** when patterns are rewritten toward common ones.
- **Self-similarity rises by 62%** under loop collapse.

Elsewhere, the reported tolerances run from 6 ms to ±100 ms, and some protocols (STRUM's per-song offset search) remove global shifts by design. Human evaluation is rare: a demo survey (DDC), a production deployment with editing-time and edit-retention measures (GenéLive!), and interviews (Mania Archetype).

### Cited Findings

#### ChartGenEval (Jhen-Ke Lin, arXiv 2607.12857, 14 July 2026; code github.com/JacobLinCool/ChartGenEval)
- **Data** ([arXiv](https://arxiv.org/abs/2607.12857); [HTML](https://arxiv.org/html/2607.12857)):
  - Corpus: Taiko-style charts with audio from online community resources.
  - Held-out test set: 80 song groups, 333 charts. Development panel: 40 groups, 170 charts. Calibration set: 3,880 charts from 813 song groups.
  - Songs, not charts, are the units of inference.
- **Six questions:** timing; note sequence; repetition and form; response to music; human-chart distance; difficulty and limits ([HTML](https://arxiv.org/html/2607.12857)).
- **Seven core axes** ([HTML](https://arxiv.org/html/2607.12857)):
  - Timing clean rate: the share of notes within **6 ms** of the authored grid, with unmatched notes kept in the denominator.
  - Timing-error p99.
  - Grid-phase offset: a whole-chart shift in ms.
  - Transition familiarity.
  - 4-gram typicality.
  - Note-rate typicality (difficulty fit).
  - Density-spike limit.
  - Response to music and human-chart distance are exploratory only.
- **Timing anchor** ([HTML](https://arxiv.org/html/2607.12857)):
  - Timing uses the matched official chart's authored bar timestamps, meter and tempo. Its notes are never targets, and the generated chart's own declared grid is never accepted.
  - Diagnostic tolerances are 6, 12 and 18 ms; adjacent intervals are compared with a tolerance of max(6 ms, 2.5% of the inter-onset interval).
  - Phase search runs over ±250 ms in 0.5 ms steps with τ = 12 ms and grid weights of bar 0.2, beat 0.3 and eighth 0.5.
- **Corruptions** ([HTML](https://arxiv.org/html/2607.12857)):
  - C1: ±10/20/30 ms jitter. C1s: sparse ±60 ms errors.
  - C2: whole-chart shift of +15/30/60 ms.
  - C3: note-type shuffle. C4: loop collapse. C5: common-pattern rewrite.
  - C6: note rate ×0.5/1.5/2. C7: burst insertion. C8: bar-order shuffle.
  - All nine corruption-output pairs showed the expected dose trend on held-out data.
- **Pitfall evidence** ([HTML](https://arxiv.org/html/2607.12857)):
  - **Chart-only timing statistics cannot see a global shift.** Adding a constant leaves the intervals and types unchanged. Under 15, 30 and 60 ms shifts, no chart-only output moved by more than 0.03 human standard deviations.
  - The phase estimator recovered each injected shift: at least 169 of 170 charts came within 3 ms.
  - **Perplexity rewards common-pattern rewriting:** mean perplexity fell 37% (9.44 → 5.98); a separately fitted scoring LM still fell 36%.
  - **Self-similarity rewards loop collapse:** it rose 62% while the note stream collapsed into a four-event cycle.
  - **Reference-note F-scores treat valid alternatives as errors**, so they measure reconstruction rather than design quality.
- **Recommendations** ([HTML](https://arxiv.org/html/2607.12857)):
  - Report separate, role-specific signals: directional, feasibility constraint, or descriptive monitor. "No single number should become the reward."
  - Stress-test each candidate reward against the failure it is meant to prevent.
  - Read timing clean rate together with note rate, because deleting off-grid notes inflates the clean rate.
- **Human evaluation:** None in the experiments ([HTML](https://arxiv.org/html/2607.12857)).

#### Tolerances and metrics used across the literature

| System | Timing criterion | Main metric(s) | Source |
|---|---|---|---|
| ChartGenEval | 6 ms clean rate (6/12/18 ms diagnostics); phase search ±250 ms | Separate axes + corruption tests | [HTML](https://arxiv.org/html/2607.12857) |
| DDC | ±20 ms (10 ms frames) | F-score_c, F-score_m, PR-AUC; selection perplexity and accuracy | [ar5iv](https://ar5iv.labs.arxiv.org/html/1703.06891) |
| TaikoNation | 23 ms timesteps; OCHuman ±1 step | DCHuman/OCHuman agreement; pattern-space metrics | [ar5iv](https://ar5iv.labs.arxiv.org/html/2107.12506) |
| Transfer learning (2026) | 25 ms | Onset F1; event F1 (type must match); type accuracy; NLL | [HTML](https://arxiv.org/html/2610.14955) |
| GOCT (beat-aligned) | 30 ms in ablation; main-table tolerance not stated | Micro-F1 | [HTML](https://arxiv.org/html/2311.13687v1) |
| GenéLive! | ±50 ms | F1^m, F1^c; median of 10 runs; Wilcoxon test | [ar5iv](https://ar5iv.labs.arxiv.org/html/2202.12823) |
| ADTOF (drum transcription) | 50 ms | F-measure summed over tracks and classes | [MDPI](https://www.mdpi.com/2624-6120/4/4/42) |
| STRUM | ±100 ms, after a per-song offset search of ±200 ms; ±50 ms for its drum onset model alone | Onset P/R/F1 per instrument | [HTML](https://arxiv.org/html/2605.12135) |
| DDCL / ITGPT | Beat grid of 48 per beat (estimated BPM); no ms window | F1, Max-F1, PR-AUC; selection and hold accuracy | [DDCL](https://arxiv.org/html/2507.01644v1); [ITGPT](https://arxiv.org/html/2607.14148v1) |
| audio2chart | 20 or 40 ms token grid | Token accuracy and perplexity (full and non-pad) | [HTML](https://arxiv.org/html/2511.03337v1) |
| GenerationMania | Not applicable: events come from the keysounds | Playable-sample F1, P, R | [ar5iv](https://ar5iv.labs.arxiv.org/html/1806.11170) |

#### Other documented pitfalls
- **Offset search tuned on the scored ground truth:** STRUM picks the per-song offset that *maximises drums F1 against the same ground truth* and applies it to all instruments ([HTML](https://arxiv.org/html/2605.12135)). The consequences are drawn in the Inferences below.
- **Ground-truth timing noise caps recall:** only 89.0% of community Clone Hero events lie within ±100 ms of any audio onset ([HTML](https://arxiv.org/html/2605.12135)), and raw community drum charts are timed to about 40 ms ([MDPI](https://www.mdpi.com/2624-6120/4/4/42)).
- **Class imbalance:**
  - Full-sequence token accuracy favours models that predict empty frames: the unconditional audio2chart model scores 0.952 against 0.905 for the audio-conditioned one, despite being worse on notes ([HTML](https://arxiv.org/html/2511.03337v1)).
  - DDC's scores are systematically lower on easy charts ([ar5iv](https://ar5iv.labs.arxiv.org/html/1703.06891)).
- **Insensitive aggregate metrics:** AutoOsu saw no significant perplexity difference between models, yet found qualitative differences in how holds aligned with musical events ([extended abstract](https://issyun.github.io/autoosu/AutoOsu-extended-abstract.pdf)).
- **Protocol drift in baselines:** DDC's own F-score_m was 0.756 on Fraxtil ([ar5iv](https://ar5iv.labs.arxiv.org/html/1703.06891)), but re-implementations report 0.5797 ([DDCL](https://arxiv.org/html/2507.01644v1)) and 0.5006 ([ITGPT](https://arxiv.org/html/2607.14148v1)).

#### Human and deployment evaluation designs
- **DDC:** a public-demo satisfaction survey (n = 22, 1-5 scale, mean 3.87; 220 players, 1,370 charts). It is self-selected and has no control condition ([ar5iv](https://ar5iv.labs.arxiv.org/html/1703.06891)).
- **GenéLive!:** a production deployment measuring authoring time per song (about 40 h → 20 h), edit retention (21 of 22 notes kept, 3 added, in an 8-bar example), and precision/recall of the generated chart against the artist-finalised chart (P 0.72, R 0.91, accuracy 0.85) ([ar5iv](https://ar5iv.labs.arxiv.org/html/2202.12823)).
- **Mania Archetype (Wang, Huang, Li; AHFE; DOI 10.54941/ahfe1005000):** osu!mania 4K generation with a quality standard informed by interviews with experienced players and chart creators. Participant numbers and measures were not available on the abstract page ([AHFE](https://openaccess.cms-conferences.org/publications/book/978-1-964867-13-7/article/978-1-964867-13-7_19)).
- **No human study:** TaikoNation ([ar5iv](https://ar5iv.labs.arxiv.org/html/2107.12506)), GenerationMania ([ar5iv](https://ar5iv.labs.arxiv.org/html/1806.11170)), STRUM ([HTML](https://arxiv.org/html/2605.12135)), audio2chart ([HTML](https://arxiv.org/html/2511.03337v1)) and ChartGenEval ([HTML](https://arxiv.org/html/2607.12857)).
- **Proxy playtesting:**
  - Robo-Saber offers a simulated VR player as a playtesting agent ([arXiv](https://arxiv.org/abs/2602.18319)).
  - The kwoolford Beat Saber Automapper scores a "playability plus style-closeness" composite ([project page](https://kwoolford.github.io/project/beatsaber-automapper/)).
  - KiaiTime puts the generator in a mixed-initiative editor ([AAAI OJS](https://ojs.aaai.org/index.php/AIIDE/article/download/18916/18681)) (snippet only).

### Inferences
- STRUM's offset search makes its reported F1 invariant to any global shift within ±200 ms. Because the offset is fitted to the same ground truth it is scored against, it can also inflate the scores. The paper does not discuss either effect.
- Reporting at several tolerances (5, 10, 20 and 50 ms) is not standard practice. Each paper picks one value between ±20 and ±100 ms, and only ChartGenEval works at 6 ms.
  - A multi-tolerance report, plus an explicit global-offset or phase estimate (ChartGenEval's grid-phase offset), would separate constant bias from jitter. Per-song offset search (STRUM) and chart-only statistics cannot make that separation.
  - ADTOF's trick of finding where F-measure plateaus as tolerance widens is a cheap way to estimate the timing precision of a ground truth.
- For a rule-based selector, ChartGenEval's corruption tests suggest regression checks. Examples: loop or self-similarity must not be rewarded; a perplexity drop alone is not an improvement; note rate must be read together with timing clean rate; and a whole-chart shift must show up in the phase estimate.
- The most informative human design found is GenéLive!'s post-edit approach: editing time, notes kept, added and deleted, and precision/recall against the human-finalised chart. It measures usefulness to charters and avoids small self-selected surveys.
- Because many valid charts exist per song (ChartGenEval; also TaikoNation's emphasis on patterning), per-instrument split charts should not be judged only by F1 against one human chart. Timing against audio events and reference-free structural checks should be reported separately.

### Gaps
- ChartGenEval validates on Taiko-style charts only. Whether its axes transfer to per-instrument lane charts (Clone Hero-like) is untested.
- I found no standard human-evaluation protocol for chart generation; the participant counts and questionnaires of the Mania Archetype interviews were not available.
- I found no study that measures how well onset F1 against reference charts correlates with player judgments for any game.
- I found no paper that reports results at several tolerances (for example 5/10/20/50 ms) for chart generation. ADTOF's tolerance sweep was used only to estimate annotation precision.
