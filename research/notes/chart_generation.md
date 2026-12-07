# Automatic rhythm-game chart / beatmap generation from audio (state of the field, December 2026)

Scope note for the report writer: all facts below were collected on 2026-12-06 from primary sources where possible (papers, official READMEs, model cards, forum rule threads). Several pages were served as stored copies with retrieval dates between 2026-09 and 2026-12. Where a primary page could not be opened (bot protection, allow-list, rate limit) this is stated in the Gaps of the relevant section. The shared web-search budget ran out part-way through, so a handful of named systems could not be searched for a second time; they are listed explicitly as unverified rather than described from memory.

Reading aid (chronological index of every system/paper found, with date and one-line role):

| Year | System / paper | Game | Role | Source |
|---|---|---|---|---|
| pre-2017 | Dancing Monkeys (O'Keeffe) | DDR | rule-based step-file generator, cited as the pre-deep-learning baseline | [DDCL related work](https://arxiv.org/html/2507.01644v1) |
| 2017 | Dance Dance Convolution (DDC), ICML 2017 | StepMania/DDR | two-stage: C-LSTM placement + LSTM selection | [DDC](https://ar5iv.arxiv.org/html/1703.06891) |
| 2018 | Dance Dance Gradation (DDG), ICEC 2018 | DDR | difficulty blending on top of DDC | [researchr](https://researchr.org/publication/TsujinoY18) |
| 2019 | GenerationMania, AIIDE 2019 | Beatmania IIDX / BMS | keysound playable/non-playable selection | [GenerationMania](https://ar5iv.arxiv.org/html/1806.11170) |
| 2019 | Liang, Li, Ikeda, ICEC-JCSG 2019 | osu!mania 4K | C-BLSTM + fuzzy labels | [JAIST](https://dspace.jaist.ac.jp/dspace/handle/10119/18205) |
| 2019 | Auto-BeatSaber WiMIR workshop project | Beat Saber | workshop exploration, no model described | [repo](https://www.GitHub.com/utstikkar/auto-beatsaber_wimir2019) |
| c. 2019-20 (README references end-2019 game version) | DeepSaber (OxAI) | Beat Saber | two-stage, DDC or own stage 1 + beam-searched stage 2 | [repo](https://github.com/oxai/deepsaber) |
| undated in source | BeatMapSynth(esizer) | Beat Saber | HMM / segmented HMM, not deep learning | [fork README](https://github.com/theace0296/BeatMapSynthesizer) |
| 2020 | Beat Sage (Donahue, Agarwal) | Beat Saber | hosted service, two neural nets | [UploadVR](https://uploadvr.com/beat-sage-ai-beat-saber-custom/) |
| 2020 | osumapper v7 (kotritrona) | osu! std/mania/taiko/catch | rhythm model + GAN flow, needs timing | [wiki](https://github.com/kotritrona/osumapper/wiki/Complete-guide:-creating-beatmap-using-osumapper) |
| 2021 | TaikoNation | osu!taiko | patterning-focused LSTM | [TaikoNation](https://ar5iv.labs.arxiv.org/html/2107.12506) |
| 2022-23 | GenéLive! (KLab), AAAI 2023 | Love Live! SIFAS, Utapri | beat guide + multi-scale conv, in production | [GenéLive!](https://ar5iv.labs.arxiv.org/html/2202.12823) |
| 2023 | Mug Diffusion (Keytoyze) | 4K VSRG (osu!mania/Malody) | Stable-Diffusion-derived chart diffusion | [repo](https://github.com/Keytoyze/Mug-Diffusion) |
| 2023 | Udo doctoral thesis | DDR | Movement Cost difficulty control on DDC | [thesis](https://eprints.lib.hokudai.ac.jp/repo/huscap/all/89478/Atsuhito_Udo.pdf) |
| 2023 | Rizhko bachelor thesis | Ragnarock (VR) | PLP peak picking + GRU | [arXiv 2304.06809](https://arxiv.org/pdf/2304.06809) |
| 2023 | Ordinal regression for StepMania difficulty | StepMania | difficulty estimation | [arXiv 2301.09485](https://arxiv.org/pdf/2301.09485v1) |
| 2023 | GOCT (Yi, Lee, Lee), ISMIR 2023 LBD | osu!mania 4K, StepMania | beat-aligned spectrogram-to-sequence transformer | [arXiv 2311.13687](https://arxiv.org/html/2311.13687v1) |
| 2023 | AutoOsu (Lee, Jeong), ISMIR 2023 LBD | osu!mania 4K | joint audio-aware onset + action GRU | [abstract](https://issyun.github.io/autoosu/AutoOsu-extended-abstract.pdf) |
| undated in sources read | osu-diffusion, osuT5, osu-dreamer | osu! standard | diffusion over coordinates / T5-style / signal diffusion | [Mapperatorinator README copy](https://github.com/Tiger14n/Mapperatorinator2) |
| 2024 | BeatLearning / BEaRT (sedthh) | osu! (1/2/4 lanes) | masked-encoder token model | [repo](https://github.com/sedthh/BeatLearning) |
| 2024 | Mania Archetype, AHFE 2024 | osu!mania 4K | C-LSTM with human-factors evaluation | [paper](https://openaccess-api.cms-conferences.org/articles/download/978-1-964867-13-7_19) |
| 2025 | Mapperatorinator (OliBomby), public from early 2025, v32 current | osu! all four modes | Whisper-architecture encoder-decoder + diffusion refinement | [README copy](https://github.com/Tiger14n/Mapperatorinator2) |
| 2025 | Pender bachelor thesis (TalTech) | osu! standard | 240M-parameter Conformer + transformer | [thesis](https://digikogu.taltech.ee/en/Download/407038c2-72d4-40e0-890e-67ccf6d523c1) |
| 2025 | DDCL (O'Malley) | DDR/ITG | per-beat ConvLSTM successor of DDC | [arXiv 2507.01644](https://arxiv.org/html/2507.01644v1) |
| 2025 | TCP (Hanzen, Halina, Guzdial), AIIDE 2025 | osu!mania 4K | onset model + beat snapping + pattern copying | [AIIDE](https://ojs.aaai.org/index.php/AIIDE/article/download/36808/38946) |
| 2025 | Osu2MIR | osu! | beat-tracking dataset from timing points | [arXiv 2509.12667](https://arxiv.org/html/2509.12667v1) |
| 2025 | audio2chart (Tripodi) | Clone Hero / Guitar Hero | EnCodec-conditioned autoregressive transformer | [arXiv 2511.03337](https://arxiv.org/html/2511.03337v1) |
| undated; cited by STRUM in May 2026 | CloneCharter | Clone Hero | 8M-parameter per-beat MERT encoder-decoder | [model card](https://huggingface.co/thejorseman/CloneCharter) |
| 2026 | Robo-Saber | Beat Saber | player simulation for automated map testing (not a generator) | [arXiv 2602.18319](https://arxiv.org/html/2602.18319v2) |
| 2026 | Beat Saber Automapper (K. Woolford) | Beat Saber | three-stage transformer pipeline incl. lighting | [project page](https://kwoolford.github.io/project/beatsaber-automapper/) |
| 2026 | STRUM (Opria) | Clone Hero / YARG | multi-instrument transcription pipeline | [arXiv 2605.12135](https://arxiv.org/pdf/2605.12135) |
| 2026 | Zhang, Hsueh, Ikeda, ICMR '26 | maimai | beat-shift event tokens, fine-tuned Whisper/MERT | [arXiv 2607.09095](https://arxiv.org/html/2607.09095v1) |
| 2026 | ChartGenEval (Lin) | Taiko | corruption-tested evaluation framework | [arXiv 2607.12857](https://arxiv.org/html/2607.12857v1) |
| 2026 | ITGPT (O'Malley) | DDR/ITG | hierarchical transformer placement + AR selection | [arXiv 2607.14148](https://arxiv.org/html/2607.14148) |
| 2026 | An, Pruyne, Donahue, Jeong | osu! std/taiko/mania + Clone Hero | frozen AMT/SSL encoders, cross-game transfer | [arXiv 2610.14955](https://arxiv.org/pdf/2610.14955) |
| undated; card seen Oct 2026 | redline-v1 (Tiger14n) | osu! timing | 45M timing/"redline" model | [model card](https://huggingface.co/Tiger14n/redline-v1) |

## Key Question 1: Which papers and open-source systems exist, how is each architected, trained and evaluated, and what did each report?

### Takeaway
The field moved from DDC's 2017 two-stage recipe (frame-wise onset network plus a symbolic step-selection language model) through production-grade onset models with explicit beat inputs (GenéLive!, 2022-23) to sequence-to-sequence token models (GOCT 2023, Mapperatorinator 2025, Zhang et al. 2026, An et al. 2026) and diffusion models (Mug Diffusion, osu-diffusion, osu-dreamer). The 2025-2026 period is unexpectedly busy: at least eight new papers appeared (DDCL, TCP, audio2chart, STRUM, Zhang et al., ChartGenEval, ITGPT, An et al.), yet the most capable released system, Mapperatorinator, is a community project with no published evaluation.

### Cited Findings

#### Pre-deep-learning and rule-based
- Dancing Monkeys (O'Keeffe) is cited by the 2025 DDCL paper as the rule-based DDR step-file generator that predates learning-based work — [DDCL](https://arxiv.org/html/2507.01644v1). The primary source was not fetched.
- BeatMapSynth(esizer) for Beat Saber offers four generators: random placement per beat, a base HMM, a segmented HMM that reuses block sequences when Laplacian segmentation detects a recurring song section, and a rate-modulated segmented HMM that adds blocks per beat according to relative loudness; it used librosa for beats and spectral features, trained per-difficulty models with 5 hidden states on about 8,000 BeatSaver maps rated above 70% (out of 20,000+), and is LGPL-3.0 — [BeatMapSynthesizer fork README](https://github.com/theace0296/BeatMapSynthesizer).
- Non-ML community generators still circulate: a 2021 C++ "Mania Map Generator" re-patterns an existing .osu file into chordjack/jumpstream/handstream/bracket/stream patterns for 4K/6K/7K — [osu! forum](https://osu.ppy.sh/community/forums/posts/8249661); a 2024 osu!mania generator takes song, BPM, offset and end point and fills notes randomly or from Twitch chat commands — [osu! forum](https://osu.ppy.sh/community/forums/posts/9475612).

#### Dance Dance Convolution (Donahue, Lipton, McAuley; ICML 2017)
- Data: Fraxtil (1 author, 3 packs, 90 songs/3.1 h, 450 charts/15.3 h, 3.135 steps/s) and In The Groove (8 authors, 2 packs, 133 songs/3.9 h, 652 charts/19.0 h, 2.584 steps/s); together roughly 35 h of annotation and 350,000 steps; each chart is mirrored into four variants — [DDC](https://ar5iv.arxiv.org/html/1703.06891).
- Audio front-end: mono 44.1 kHz audio, three STFT window sizes (23/46/93 ms) at a 10 ms hop, 80 log-mel bands via Essentia, per-band normalisation, with 7 frames of context on each side (15x80x3 input, 150 ms) — [DDC](https://ar5iv.arxiv.org/html/1703.06891).
- Step placement: two conv layers (10 filters 7x3, 20 filters 3x3, frequency-only max-pooling) feeding two 200-unit LSTM layers and two dense layers (256, 128); unrolled over 100 frames (1 s); one-hot difficulty appended to the CNN output; trained on the natural ~97%-negative class balance; peaks picked after Hamming smoothing with a per-difficulty threshold — [DDC](https://ar5iv.arxiv.org/html/1703.06891).
- Step placement results at a ±20 ms match window: C-LSTM micro F-score 0.756 (Fraxtil) and 0.721 (ITG), chart-averaged 0.681 and 0.697; on Fraxtil the hardest tier scores 0.844 per chart and the easiest only 0.389 — [DDC](https://ar5iv.arxiv.org/html/1703.06891).
- Step selection: a 2-layer, 128-cell LSTM language model over a 256-symbol vocabulary (4 arrows x 4 states), with Δ-time, Δ-beat and 16th-note beat-phase features; best Fraxtil model reaches perplexity 3.011 / accuracy 0.613 with Δ-beat + beat phase, best ITG model 4.284 / 0.454 with Δ-time — [DDC](https://ar5iv.arxiv.org/html/1703.06891).
- Limitations the authors state: selection never hears audio; no end-to-end model because of label sparsity; beat phase is unavailable for new songs because the pipeline does no beat detection; conditioning the selection model on difficulty or author overfit — [DDC](https://ar5iv.arxiv.org/html/1703.06891).
- Compute and human evaluation: up to 12 h on one K40m for placement and under 6 h for selection; a two-respondent survey averaged 3.87/5 satisfaction — [DDC](https://ar5iv.arxiv.org/html/1703.06891).
- Code is MIT-licensed, built on TensorFlow 0.12.1 and Essentia, links the five source packs for dataset construction, and points to a live demo; the README does not mention pretrained weights — [chrisdonahue/ddc](https://www.github.com/chrisdonahue/ddc).

#### Dance Dance Gradation (Tsujino & Yamanishi, ICEC 2018)
- Bibliographic record: "Dance Dance Gradation: A Generation of Fine-Tuned Dance Charts", ICEC 2018, LNCS 11112, pp. 175-187 — [researchr](https://researchr.org/publication/TsujinoY18).
- Later papers summarise it as producing charts of intermediate difficulty by blending harder and easier levels on top of DDC — [Franks et al.](https://arxiv.org/pdf/2301.09485v1); [DDCL](https://arxiv.org/html/2507.01644v1).

#### GenerationMania (Lin, Xiao, Riedl; AIIDE 2019)
- Task: for keysounded Beatmania IIDX/BMS charts, decide which sound events are playable and then assign them to one of 8 controls — [GenerationMania](https://ar5iv.arxiv.org/html/1806.11170); venue per [AIIDE OJS](https://ojs.aaai.org/index.php/AIIDE/article/view/5224).
- Data: BOF2011 with 366 songs, 1,454 charts, 171,808 unique samples and 4,320,683 sound events of which 28.7% are playable — [GenerationMania](https://ar5iv.arxiv.org/html/1806.11170).
- Model: a small feed-forward network (64-32-16-2) over MFCC-derived instrument class (27 classes, 84% classifier accuracy), beat phase in 16 windows per quarter note, an osu!mania-derived "strain" challenge value, and a "relational summary" of playable probabilities per instrument class over 2/4/8/16/32-beat windows — [GenerationMania](https://ar5iv.arxiv.org/html/1806.11170).
- Result: full model F1 0.700 ± 0.158 versus 0.564 for the best LSTM, 0.472 for all-playable and 0.291 for random — [GenerationMania](https://ar5iv.arxiv.org/html/1806.11170); an earlier workshop version reports 0.698 for the same model — [KEG 2019](https://ceur-ws.org/Vol-2313/KEG_2019_paper_13.pdf).

#### Liang, Li, Ikeda (ICEC-JCSG 2019)
- Data: osu!mania 4K maps collected June 2017 with more than 100,000 plays; about 473 songs, 1,655 beatmaps, 1.69 M actions (7.85 actions/s) — [Liang et al. PDF](https://dspace.jaist.ac.jp/dspace/bitstream/10119/18205/1/I-IKEDA-K-134.pdf).
- Method: the DDC front-end (23/46/93 ms STFTs, 10 ms hop, 80 mel bands) with a bidirectional C-BLSTM and "fuzzy labels" that spread each onset over neighbouring frames with a Gaussian (best label length 3, bringing positives close to 50%); a separate 2x128 LSTM chooses among 256 key-state combinations — [Liang et al. PDF](https://dspace.jaist.ac.jp/dspace/bitstream/10119/18205/1/I-IKEDA-K-134.pdf).
- Results: timestamp F-score rose from 0.8159 to 0.8430 — [JAIST record](https://dspace.jaist.ac.jp/dspace/handle/10119/18205); the conclusion of the same paper prints 0.8460, and action accuracy is 0.4366 — [Liang et al. PDF](https://dspace.jaist.ac.jp/dspace/bitstream/10119/18205/1/I-IKEDA-K-134.pdf).
- User study: 10 subjects rated naturalness at 4.52 for hand-made charts, 3.72 for the proposed method and 3.30 for the previous method — [Liang et al. PDF](https://dspace.jaist.ac.jp/dspace/bitstream/10119/18205/1/I-IKEDA-K-134.pdf).

#### TaikoNation (Halina & Guzdial, 2021)
- Data: 100 highly rated, high-difficulty osu!taiko charts (the introduction says 110), about 1.3 M elements — [TaikoNation](https://ar5iv.labs.arxiv.org/html/2107.12506).
- Model: 23 ms frames with 80 log-mel bands; 16 audio frames plus 15 frames of previous notes go through a small CNN and two 64-unit LSTM layers; the output predicts 7 classes (none, small/big Don, small/big Kat, drumroll, denden) for the next four timesteps, and the four overlapping predictions for each timestep are summed and sampled — [TaikoNation](https://ar5iv.labs.arxiv.org/html/2107.12506).
- Results: pattern-space coverage 21.328% versus 15.938% for DDC and overlap with human patterns 94.117% versus 83.160% (Taiko), while frame agreement with human charts is slightly lower than DDC (DCHuman 74.987% versus 77.900%) — [TaikoNation](https://ar5iv.labs.arxiv.org/html/2107.12506).
- Training took about 2.5 h on a GTX 1080 Ti; no human study was run; code and data are at github.com/emily-halina/TaikoNationV1 — [TaikoNation](https://ar5iv.labs.arxiv.org/html/2107.12506).

#### GenéLive! (Takada et al., KLab; arXiv Feb 2022, AAAI 2023)
- Data: Love Live! All Stars (163 songs, 501 charts, 4 difficulty modes), Utapri (140 songs, 579 charts), plus the public Fraxtil and ITG sets — [GenéLive!](https://ar5iv.labs.arxiv.org/html/2202.12823).
- Front-end and output: 229-band mel spectrogram with 32 ms window and stride, 20 s chunks (625 frames), frame-wise onset probability; this is an onset model only, with action types left to a separate model — [GenéLive!](https://ar5iv.labs.arxiv.org/html/2202.12823).
- Beat guide: a per-frame array valued 2 on bar-initial beats, 1 on other beats and 0 elsewhere, computed from the BPM and time signature in song metadata and fed to the BiLSTM alongside a scalar difficulty flag (10, 20, ... 50) — [GenéLive!](https://ar5iv.labs.arxiv.org/html/2202.12823).
- Multi-scale conv-stack: four stacks with temporal pooling to 1/1, 1/16, 1/64 and 1/128 of the length, upsampled and concatenated; the best kernel set was 32/512/2048/4096 ms — [GenéLive!](https://ar5iv.labs.arxiv.org/html/2202.12823).
- Results at ±50 ms: micro-F1 0.8019 versus 0.7514 for DDC on Love Live! All Stars (Beginner 0.8664 versus 0.7839); 0.7649 on Utapri and 0.7456 on StepMania; dropping the beat guide lowers Beginner F1 to 0.8034; one model for all difficulties beat per-difficulty models; Transformer-XL underperformed BiLSTM in preliminary tests — [GenéLive!](https://ar5iv.labs.arxiv.org/html/2202.12823).
- Deployment: in use since July 2020 for all 110 songs released in the game, cutting chart creation from about 40 h to about 20 h per song; in one 8-bar example artists kept 21 of 22 generated notes, removed 1 and added 3 — [GenéLive!](https://ar5iv.labs.arxiv.org/html/2202.12823).
- Compute: more than 80,000 Tesla P100 GPU hours including grid search on 64 GPUs — [GenéLive!](https://ar5iv.labs.arxiv.org/html/2202.12823).
- Release: MIT code plus a pretrained model that writes a MIDI chart for user audio given a list of (bpm, ms, beat) tuples; only the StepMania experiments are reproducible because the game data is proprietary — [klab/aaai-23.6040](https://github.com/klab/aaai-23.6040).

#### GOCT: Beat-Aligned Spectrogram-to-Sequence (Yi, Lee, Lee; ISMIR 2023 LBD)
- Authors are Jayeon Yi, Sungho Lee and Kyogu Lee, presented as late-breaking demo LP-22 — [ISMIR 2023 programme](https://ismir2023program.ismir.net/lbd_337.html).
- Model: a 3-layer, 256-dimensional encoder-decoder transformer; the encoder sees four beats of 80-bin log-mel whose hop is 1/48 of a beat, the decoder sees recent chart tokens plus a 48-dimensional difficulty embedding and emits two beats of tokens per pass — [GOCT](https://arxiv.org/html/2311.13687v1).
- Tokens: each event is a (time token, action token) pair with time tokens 0-95 and 80 action tokens — [GOCT](https://arxiv.org/html/2311.13687v1).
- Data: 14,648 peer-reviewed osu!mania charts over 3,166 songs, filtered to 6,781 4K charts over 2,004 songs without off-beat tempo changes or >25 events per beat (train split 5,494 charts / 219 h) — [GOCT](https://arxiv.org/html/2311.13687v1).
- Results (micro-F1 %): osu! 84.6 versus 83.9 for DDC's C-LSTM; Fraxtil 70.5 and ITG 68.7 from scratch, rising to 78.9 and 74.3 after osu! pretraining plus fine-tuning (C-LSTM: 75.6 and 72.1) — [GOCT](https://arxiv.org/html/2311.13687v1).
- Beat-alignment ablation: without alignment F1 on 16th notes falls from 64.0 to 47.6 and on 12th notes from 59.2 to 9.2, and the unaligned model drifts in time over a song — [GOCT](https://arxiv.org/html/2311.13687v1).
- The project page lists a code repository (github.com/stet-stet/goct_ismir2023) and demos in which requested versus achieved star ratings were, for example, 3.61 → 4.29 and 2.19 → 2.29 — [GOCT site](https://stet-stet.github.io/goct).

#### AutoOsu (Lee & Jeong; ISMIR 2023 LBD)
- Single jointly trained model for osu!mania 4K: multi-scale STFT conv stack plus beat-number and beat-phase embeddings and a difficulty MLP, a bidirectional GRU for onsets and an autoregressive GRU over 256 action tokens that also hears the audio representation; focal losses; 10 ms frames — [AutoOsu](https://issyun.github.io/autoosu/AutoOsu-extended-abstract.pdf).
- Data: 400 hand-picked songs (16.4 h), 1,126 charts under 4.0 stars; inference needs manual tempo and first-downbeat offset and assumes constant tempo in 4/4 — [AutoOsu](https://issyun.github.io/autoosu/AutoOsu-extended-abstract.pdf).
- No quantitative gain over the audio-free action baseline was shown; the claimed benefit (holds and chords landing on salient musical events) is qualitative; code, data and weights are on GitHub — [AutoOsu](https://issyun.github.io/autoosu/AutoOsu-extended-abstract.pdf).

#### Mug Diffusion (Keytoyze, 2023)
- Described by its author as a charting AI derived from Stable Diffusion with heavy changes to take audio; supports only 4K vertical-scroll charts, with osu!standard, 5-8K and maimai listed as plans — [Mug-Diffusion README](https://github.com/Keytoyze/Mug-Diffusion).
- Controls: osu! star rating or Etterna MSD difficulty, ranked (osu!) versus "stable" (Malody) style, long-note ratio, and Etterna pattern classes (chordjack, stamina, stream, jumpstream, handstream, technical) — [Mug-Diffusion README](https://github.com/Keytoyze/Mug-Diffusion).
- Practicalities: a Windows bundle generates four charts for a three-minute song in about 30 s on a 4 GB RTX 3050 Ti; the repository is MIT, weights and charts are declared non-commercial, and generated charts carry an "AIMode: MuG Diffusion" tag — [Mug-Diffusion README](https://github.com/Keytoyze/Mug-Diffusion).
- Repository created 2023-03-22, last pushed 2023-11-23; its "Model Structure and Methodology" README section is empty — [ecosyste.ms record](https://awesome.ecosyste.ms/projects/github.com%2FKeytoyze%2FMug-Diffusion).

#### osu! community lineage: osumapper, osu-diffusion, osuT5, osu-dreamer, BeatLearning
- osumapper (guide last edited Oct 2020, notebooks v7.0) requires correct BPM/offset first (hand-timed or via statementreply's Timing Analyzer, said to work about 90% of the time), then runs a rhythm stage controlled by `note_density` and a GAN "flow" stage taking 5-10 minutes per song; separate notebooks cover mania, with taiko and catch variants — [osumapper wiki](https://github.com/kotritrona/osumapper/wiki/Complete-guide:-creating-beatmap-using-osumapper).
- osu-diffusion is a DiT-style transformer diffusion model (no patchify, no autoencoder) that takes each object's time, distance to the previous object and one of 16 type labels and denoises X/Y coordinates; a per-beatmap style embedding with classifier-free guidance enables style transfer — [osu-diffusion README (mirror)](https://gh.r-mj.com/OliBomby/osu-diffusion).
- osu-dreamer (jaswon) is an MIT-licensed diffusion model that maps raw audio to "signal representations" of a beatmap through latent, denoiser and style stages, with difficulty conditioning on star rating, AR, OD, CS and HP — [osu-dreamer README (mirror)](https://github.meowingcats01.workers.dev/jaswon/osu-dreamer).
- BeatLearning's BEaRT is a BERT-like masked encoder over 100 ms tokens that each hold up to two events at 10 ms precision, aligned with projected mel-spectrogram slices, trained on masked-token prediction plus tempo regression, and supporting 1, 2 or 4 lanes but no sliders — [BeatLearning](https://github.com/sedthh/BeatLearning).
- Its author announced it on 2024-03-20, trained on one RTX 4090, and in January 2025 pointed users to OliBomby's Mapperatorinator as the superior system — [osu! forum](https://osu.ppy.sh/community/forums/topics/1899264).
- The Mapperatorinator README names osuT5 (gyataro) and osu-diffusion as what it is built on, and lists Syps' osu! Beatmap Generator, osumapper, BeatLearning and osu!dreamer as related work — [Mapperatorinator README copy](https://github.com/Tiger14n/Mapperatorinator2).

#### Mapperatorinator (OliBomby; current default v32)
- Purpose: a multi-model framework turning spectrograms into osu! beatmaps for standard, taiko, catch and mania, plus a modding assistant (MaiMod); the stated aim is rankable-quality output with heavy customisation, and users are asked to disclose AI use — [README copy](https://github.com/Tiger14n/Mapperatorinator2).
- Architecture: a modified Hugging Face Whisper encoder-decoder (219 M parameters) with custom input embeddings, RoPE and variable-length flash attention; mel frames in, a softmax over sparse event tokens out; 16.4 s context — [README copy](https://github.com/Tiger14n/Mapperatorinator2).
- Tokens cover hit objects, hitsounds, slider velocities, new combos, timing points and taiko/mania scroll speeds; time is quantised to 10 ms and positions to a 32-pixel grid, with v32 adding a refinement token for 2-pixel precision — [README copy](https://github.com/Tiger14n/Mapperatorinator2).
- Long songs: windows overlap 90%, each decoder is pre-filled to 50% with earlier tokens, the final 40% of a window is deferred to the next one, and random offsets were applied during training to reduce offset drift — [README copy](https://github.com/Tiger14n/Mapperatorinator2).
- Timing: the model emits timing points itself; a "super timing" mode infers timing 20 times over the whole song and averages, which the author rates as nearly perfect on variable-BPM songs with occasional manual fixes — [README copy](https://github.com/Tiger14n/Mapperatorinator2).
- Conditioning: gamemode, star rating, mapper ID, year (2007-2024), circle size, slider velocity, descriptor tags and more as metadata tokens before SOS, randomly replaced with "unknown" in training so they are optional; classifier-free guidance and negative descriptors — [README copy](https://github.com/Tiger14n/Mapperatorinator2).
- Since v29 a modified osu-diffusion specialising in the final 10% of the noise schedule refines the quantised coordinates; v31 adds in-context guest-difficulty and hitsound generation; LoRA fine-tuning is supported with at least 10 stylistically consistent maps — [README copy](https://github.com/Tiger14n/Mapperatorinator2).
- Compute and data: about 5,700 GPU hours over 261 runs on a 4060 Ti and rented 4090s; default data is the `project-riz/osu-beatmaps` dataset — [README copy](https://github.com/Tiger14n/Mapperatorinator2).
- The v32 checkpoint is MIT-licensed, 0.2 B parameters, with 32,080 downloads in the month before the stored copy (2026-09) and nine adapter models built on it — [Mapperatorinator-v32 model card](https://huggingface.co/OliBomby/Mapperatorinator-v32).
- A CMU/Sogang paper states that Mapperatorinator trains one Whisper-architecture model on all four modes and that no evaluation of it has been published — [An et al.](https://arxiv.org/pdf/2610.14955).

#### Pender bachelor thesis (TalTech, 2025)
- A roughly 240 M-parameter transformer (12 layers, d=768) with a Conformer audio encoder whose tokens span 80 ms, trained 48 h on one RTX 4090 on 26,577 audio files / 108,043 difficulties (523 h audio, 2,129 h of beatmaps, >350 M tokens; ranked since 2012 plus maps with ≥100 favourites) — [Pender thesis](https://digikogu.taltech.ee/en/Download/407038c2-72d4-40e0-890e-67ccf6d523c1).
- Top-1 token accuracy: timing 86.9%, hit-object type 66.7%, slider velocity 50.45%, coordinates 20.45%; the author reports trouble with tempo changes, unnatural slider shapes and generic-feeling maps — [Pender thesis](https://digikogu.taltech.ee/en/Download/407038c2-72d4-40e0-890e-67ccf6d523c1).

#### DDCL and ITGPT (O'Malley, 2025 and 2026)
- DDCL (3 Jul 2025) detects BPM first with the ArrowVortex algorithm, samples audio at 32 points per beat with 16 beats of context each way, encodes with ConvLSTM branches and predicts a 48-bin onset vector per beat; selection uses the previous 64 steps plus 8 steps of past and future audio — [DDCL](https://arxiv.org/html/2507.01644v1).
- On Fraxtil, DDCL reports F1 0.7245 at a 0.5 threshold versus about 0.58 for its DDC re-implementation, and selection accuracy 0.5814 versus 0.4974 with hold accuracy 0.4338 versus 0.1827; Beginner charts regress (F1 0.145 versus 0.281) — [DDCL](https://arxiv.org/html/2507.01644v1).
- ITGPT (17 Jul 2026) replaces the placement model with a hierarchical transformer (beat, bar, 4-bar and 8-bar levels, then global attention) that scores up to 2,000 beats in one shot, adds a diagnostic head predicting BPM and difficulty, and uses an autoregressive selection model over the last 500 steps with RVQ-encoded audio (21 frames, ~200 ms per step) and FiLM conditioning — [ITGPT](https://arxiv.org/html/2607.14148).
- ITGPT data: an expanded single-author Fraxtil set of 8 packs, 253 songs, 952 charts, 38.85 h and 584,644 steps before mirroring — [ITGPT](https://arxiv.org/html/2607.14148).
- ITGPT placement: F1 0.7801 at threshold 0.5 and max-F1 0.8022, against DDCL 0.7598, GOCT 0.7754 and DDC 0.7317 (max-F1); selection accuracy 0.5908 versus 0.5533 (DDCL) and 0.4523 (DDC), though DDCL keeps the better hold accuracy (0.4115 versus 0.3782); placement takes 0.06 s per chart versus 2.99 s for GOCT; trained on one RTX 3080; no user study — [ITGPT](https://arxiv.org/html/2607.14148).

#### Time-based Chart Partitioning (Hanzen, Halina, Guzdial; AIIDE 2025)
- Pipeline: AutoOsu's onset head, then snapping onsets to subdivisions with denominators {2,3,4,6,8,12,16,24,32}, then recursively partitioning the onset sequence and copying note types from same-rhythm windows in human charts — [TCP](https://ojs.aaai.org/index.php/AIIDE/article/download/36808/38946).
- On 100 osu!mania 4K charts from 2024-2025: onset F1 0.765 ± 0.147 versus at most 0.742 for AutoOsu, local pattern recall 0.829/0.648/0.313/0.093 at 0.25/0.5/1/2 measures, but joint onset-and-type F1 only 0.134 (no significant difference); weaker on long-range patterning and not playtested — [TCP](https://ojs.aaai.org/index.php/AIIDE/article/download/36808/38946).

#### Mania Archetype (Wang, Huang, Li; AHFE 2024)
- A C-LSTM for osu!mania 4K with 90-band mel input at a 23 ms timescale and an 8-bit per-timestep output, trained on 110-120 charts at 150-170 BPM and 3-6 stars; eight players rated its charts above DDC's on fit (3.13 versus 2.38), predictability and memorability, and pattern similarity to human charts was 64.34% versus 51.01% — [Mania Archetype](https://openaccess-api.cms-conferences.org/articles/download/978-1-964867-13-7_19).

#### maimai: Zhang, Hsueh, Ikeda (ICMR '26)
- Representation: alternating beat-shift tokens (k/8 of a beat) and five event classes (tap, hold start/end, slide, double, break); lane/position is deliberately left out; sequences average 120-260 tokens for 80-beat excerpts — [Zhang et al.](https://arxiv.org/html/2607.09095v1).
- Model: Whisper-base or MERT encoder fine-tuned jointly with a 12-layer, 768-wide decoder; skill rating, difficulty tier and global BPM are broadcast onto every encoder frame — [Zhang et al.](https://arxiv.org/html/2607.09095v1).
- Data: 4,187 maimai levels from 1,018 songs (not redistributed) — [Zhang et al.](https://arxiv.org/html/2607.09095v1).
- Results at a 1/8-beat tolerance: event F1 0.527 versus 0.298 for GenéLive! and 0.254 for DDC retrained on the same data, with onset F1 roughly level with GenéLive! (0.733 versus 0.734); MERT gives 0.502, removing audio 0.266 — [Zhang et al.](https://arxiv.org/html/2607.09095v1).

#### Cross-game transfer and pretrained encoders: An, Pruyne, Donahue, Jeong (arXiv 2610.14955, 2026)
- Setup: freeze a pretrained encoder (MuScriptor AMT, YourMT3+ AMT or MERT), train only a projection and a transformer decoder; compare with DDC's C-LSTM and a randomly initialised MuScriptor-shaped transformer — [An et al.](https://arxiv.org/pdf/2610.14955).
- Data: ranked osu! sets from May 2019 to Dec 2025 via catboy.best (standard 2,111 songs / 8,687 charts; taiko 1,845 / 7,734; mania 4K 1,955 / 6,268) and 2,782 Clone Hero Expert guitar charts from Chorus Encore (210.6 h) — [An et al.](https://arxiv.org/pdf/2610.14955).
- osu!standard at 25 ms tolerance: frozen MuScriptor reaches onset F1 0.657 / event F1 0.433, MERT 0.651 / 0.420, the 0.7 M-parameter C-LSTM 0.654 / 0.420, and the 240 M scratch transformer only 0.541 / 0.323 — [An et al.](https://arxiv.org/pdf/2610.14955).
- Human reference points on the same metric: two human charts of one song at adjacent star ratings agree at onset F1 0.752 (standard) and 0.796 (taiko); any two charts of a song agree at 0.673 and 0.657 — [An et al.](https://arxiv.org/pdf/2610.14955).
- Transfer: jointly training on three osu! modes lifts mania event F1 from 0.492 to 0.506, whereas adding Clone Hero lowers it to 0.482 — [An et al.](https://arxiv.org/pdf/2610.14955).

#### Guitar Hero / Clone Hero / YARG
- audio2chart feeds frozen EnCodec codes through a conv adapter into an autoregressive decoder (25 M or 227 M parameters) that emits one of 63 fret-combination tokens or a pad on a fixed 20 ms or 40 ms grid; about 10,000 community charts, 70.4% Expert; best non-pad accuracy 0.761 and perplexity 2.169 (227 M, 40 ms); no difficulty conditioning, HOPOs, taps or star power; code and weights are public — [audio2chart](https://arxiv.org/html/2511.03337v1).
- CloneCharter is an 8.04 M-parameter encoder-decoder taking per-beat MERT-v1-330M embeddings and log-mel plus BPM, time signature, instrument and difficulty IDs, with a 187-token vocabulary including BEAT_BOUNDARY, MEASURE_START, WAIT(1-48) and SUS tokens; trained on about 42,600 charts for guitar, bass and drums; MIT; only validation loss (1.0534) is reported — [CloneCharter model card](https://huggingface.co/thejorseman/CloneCharter).
- STRUM (12 May 2026) is a transcription-style pipeline: htdemucs 6-stem separation, a two-stage CRNN drum onset detector plus six-model classifier ensemble, onset CRNN + pYIN + rule-based lane mapping for guitar and bass, Whisper word timestamps + pYIN for vocals, spectral peaks for keys; tempo from librosa beat tracking refined by a ±5 BPM grid search — [STRUM](https://arxiv.org/pdf/2605.12135).
- STRUM results on 29-30 songs at ±100 ms with a per-song global offset search: onset F1 drums 0.838, bass 0.694, guitar 0.651, vocals 0.539; guitar/bass lane accuracy about 0.20; only 89.0% of 39,136 human drum events lie within ±100 ms of an audio onset peak; MIT code and weights — [STRUM](https://arxiv.org/pdf/2605.12135).
- Auto-Charter (Biithh) is an early-stage Windows tool for YARG/Clone Hero covering guitar, bass, drums, keys, pro keys and vocals, needing about 17 minutes for a 3-minute song on an RTX 5070, with methods undocumented — [Auto-Charter](https://github.com/Biithh/Auto-Charter).

#### Beat Saber and other VR games
- DeepSaber (OxAI Labs, GPL-3.0) is two-stage: stage 1 picks times (its own model or DDC), stage 2 picks the block configuration per time from a reduced vocabulary of the most common states and relies on beam search (size 17) because sampling without it looks "quite random"; "DeepSaber 2" weights trained on a more curated set are downloadable; about 3 minutes per 3-minute song on a GTX 1070 — [oxai/deepsaber](https://github.com/oxai/deepsaber).
- Beat Sage, released April 2020 by Chris Donahue and Abhay Agarwal, uses one network to predict block times and a second to assign block types, was trained on human-made levels, and outputs Normal to Expert+ with bombs — [UploadVR](https://uploadvr.com/beat-sage-ai-beat-saber-custom/); [Road to VR](https://roadtovr.com/beat-saber-project-uses-ai-generate-custom-beat-maps-song/).
- Beat Saber Automapper (Kyle Woolford, page dated 2026-04-18): a shared CNN + 6-layer transformer audio encoder trained from scratch; stage 1 is a TCN + transformer onset model on fuzzy labels, stage 2 an 8-layer autoregressive decoder over 183 tokens with cross-entropy plus flow and ergonomics losses, stage 3 a lighting-event decoder; all stages take difficulty, genre and per-frame song-structure features; no metrics or weights are published — [project page](https://kwoolford.github.io/project/beatsaber-automapper/).
- A 2021 blog describes an unfinished Music-Transformer-style event model trained on about 5,000 top-rated Expert+ maps — [Jaidon Smith](https://jaidon-smith.github.io/posts/ai-beatsaber_custom_maps); a 2024 Ohio University student poster exists with no method detail — [OHIO Open Library](https://ohioopen.library.ohio.edu/studentexpo/2024/2024presentations/17).
- For Ragnarock, a 2023 bachelor thesis places notes with predominant-local-pulse peak picking and selects rune patterns with a one-layer GRU trained on 831 community songs — [Rizhko](https://arxiv.org/pdf/2304.06809).

### Inferences
- The modelling centre of gravity has shifted from "onset detector + symbolic pattern model" to "pretrained or Whisper-shaped audio encoder + autoregressive event decoder"; four independent 2025-2026 efforts (Mapperatorinator, Pender, Zhang et al., An et al.) converged on that shape.
- The two-stage decomposition is not dead: the best DDR results (ITGPT) and the most pattern-coherent mania results (TCP) still separate "when" from "what", and An et al.'s finding that a 0.7 M-parameter C-LSTM matches frozen foundation encoders on onset F1 suggests onset placement is close to saturated on reference-matching metrics while type/pattern selection is where models differ.
- Guitar-Hero-style charting is splitting into two philosophies: transcription (STRUM: find the instrument's real notes) versus generation (audio2chart, CloneCharter: learn the charting distribution). An et al.'s negative transfer between mania and Clone Hero is consistent with these being different tasks.

### Gaps
- InfernoSaber: two searches for it returned no repository or description, so nothing about it is verified here. The brief's attribution ("fred-dev or similar") could not be checked.
- osuT5 (gyataro): confirmed only as a named ancestor in the Mapperatorinator README; its own README was not retrieved.
- The official OliBomby/Mapperatorinator page was blocked by the fetch allow-list; details come from a fork that reproduces the upstream README, plus the official Hugging Face cards. A per-version table (v28-v32 sizes and training sets) was not present in that text.
- Mug Diffusion's internals (VAE, U-Net, audio encoder, note-grid resolution, dataset size) are not documented in the README and no paper was found.
- Dance Dance Gradation's abstract and numbers were unavailable (publisher pages blocked); only secondary descriptions are given.
- TaikoNation's publication venue was not confirmed from fetched pages (arXiv 2107.12506, July 2021).
- No chart-generation research was found for Project Sekai, Arcaea, Cytus-style games, Pump It Up or Fortnite Festival; none of the 2025-2026 related-work sections read here cites any. Targeted searches for these could not be run after the search budget was exhausted, so absence is not proven.
- ADTOF-based drum charting: the only mention found is Osu2MIR calling ADTOF the one well-known MIR dataset derived from rhythm-game charts ([Osu2MIR](https://arxiv.org/html/2509.12667v1)); STRUM does not compare against it.
- Beat Sage has no paper; its architecture is known only from press descriptions.

## Key Question 2: Audio front-ends, use of beat/tempo information, output representations and timing precision

### Takeaway
Systems fall into three timing families: absolute frame grids (10-46 ms), beat-relative grids that need a tempo map (1/48 beat in GOCT/DDCL/ITGPT, 1/8 beat for maimai), and hybrids that emit coarse absolute times and then snap them to a generated tempo grid (Mapperatorinator: 10 ms tokens + model-predicted snap divisors + self-generated timing points). Evidence from GenéLive!, GOCT and DDCL consistently shows that explicit beat information improves placement, and a dedicated 2026 timing model reaches about 5 ms offset error.

### Cited Findings

Representation and precision by system:

| System | Audio front-end | Beat/tempo handling | Output time representation | Stated tolerance / precision | Source |
|---|---|---|---|---|---|
| DDC (2017) | 3-scale STFT → 80 log-mel, 10 ms hop | none at inference (beat phase unavailable for new audio) | frame-wise onset probability at 100 Hz + peak picking | ±20 ms eval | [DDC](https://ar5iv.arxiv.org/html/1703.06891) |
| Liang et al. (2019) | same as DDC | none described | 10 ms frames, Gaussian fuzzy labels | tolerance not stated | [PDF](https://dspace.jaist.ac.jp/dspace/bitstream/10119/18205/1/I-IKEDA-K-134.pdf) |
| GenerationMania (2019) | MFCC fingerprints per keysound | beat phase (16 per quarter) from chart | per-event binary decision; times come from the BMS file | n/a | [paper](https://ar5iv.arxiv.org/html/1806.11170) |
| TaikoNation (2021) | 80 log-mel, 23 ms window = stride | none | 23 ms grid, 7-way class per step | ±23 ms (OCHuman) | [paper](https://ar5iv.labs.arxiv.org/html/2107.12506) |
| GenéLive! (2023) | 229 mel, 32 ms window = stride | beat guide from metadata BPM/time signature | 32 ms frame-wise onset probability | ±50 ms eval | [paper](https://ar5iv.labs.arxiv.org/html/2202.12823) |
| AutoOsu (2023) | 3-scale STFT, 10 ms hop | manual tempo + offset; beat number/phase embeddings | 10 ms frames, 256-way action | n/a | [abstract](https://issyun.github.io/autoosu/AutoOsu-extended-abstract.pdf) |
| GOCT (2023) | 80 log-mel, hop = 1/48 beat | tempo-informed, beat-aligned input | (time token 0-95, action token) pairs per two-beat window | grid-exact; 30 ms used to score the unaligned variant | [paper](https://arxiv.org/html/2311.13687v1) |
| Mania Archetype (2024) | 90 mel, 23 ms | none (data limited to 150-170 BPM) | 23 ms grid, 2 bits per lane | n/a | [paper](https://openaccess-api.cms-conferences.org/articles/download/978-1-964867-13-7_19) |
| BeatLearning (2024) | projected mel | tempo regression head | 100 ms tokens, ≤2 events each at 10 ms accuracy | 10 ms | [repo](https://github.com/sedthh/BeatLearning) |
| osu-diffusion | none (symbolic) | times given as input | continuous X/Y per object | n/a | [mirror](https://gh.r-mj.com/OliBomby/osu-diffusion) |
| Mapperatorinator v32 (2025-26) | mel frames into Whisper-style encoder | generates timing points; optional 20-pass "super timing" | 10 ms time tokens, resnapped to ticks via generated snap divisors; 32 px → 2 px positions | 10 ms tokens, then tick-exact | [README copy](https://github.com/Tiger14n/Mapperatorinator2) |
| Pender (2025) | Conformer, 80 ms per audio token | predicts tempo as tokens | timing tokens (86.9% top-1) | not stated | [thesis](https://digikogu.taltech.ee/en/Download/407038c2-72d4-40e0-890e-67ccf6d523c1) |
| TCP (2025) | AutoOsu front-end | beat number/phase embeddings; symbolic snapping | onsets snapped to 1/2 ... 1/32 subdivisions | grid-exact after snapping | [paper](https://ojs.aaai.org/index.php/AIIDE/article/download/36808/38946) |
| DDCL / ITGPT (2025/26) | DDC mel sampled at 32 points per beat | BPM via ArrowVortex algorithm; variable BPM segmented into ≥50-beat runs | 48-bin binary vector per beat | grid-exact; DDC baseline scored at 20 ms | [DDCL](https://arxiv.org/html/2507.01644v1); [ITGPT](https://arxiv.org/html/2607.14148) |
| audio2chart (2025) | frozen EnCodec codes + conv adapter | none | fixed 20 ms or 40 ms grid with pad tokens | 20/40 ms | [paper](https://arxiv.org/html/2511.03337v1) |
| CloneCharter | per-beat MERT + log-mel | BPM and time signature must be supplied | BEAT_BOUNDARY / MEASURE_START / WAIT(1-48) tokens | sub-beat ticks (inferred by the card reader, not stated) | [model card](https://huggingface.co/thejorseman/CloneCharter) |
| STRUM (2026) | htdemucs stems; mel/CQT CRNNs | librosa beat tracking + 0.1 BPM grid refinement; tempo-change detection | MIDI notes with estimated tempo map | ±100 ms eval; ±50 ms for the drum onset model | [paper](https://arxiv.org/pdf/2605.12135) |
| Zhang et al. (2026) | fine-tuned Whisper-base or MERT | single global BPM as input | beat-shift tokens in 1/8-beat units | 1/8 beat | [paper](https://arxiv.org/html/2607.09095v1) |
| An et al. (2026) | frozen MuScriptor / YourMT3+ / MERT | timing points used only to convert slider lengths | absolute time within 5 s segments, 500 values ≈ 10 ms apart | 25 ms eval | [paper](https://arxiv.org/pdf/2610.14955) |

Further findings:
- Pretrained encoders in use: Whisper architecture trained from scratch on beatmaps (Mapperatorinator) — [README copy](https://github.com/Tiger14n/Mapperatorinator2); fine-tuned Whisper-base and MERT (Zhang et al.) — [Zhang et al.](https://arxiv.org/html/2607.09095v1); frozen MuScriptor, YourMT3+ and MERT (An et al.) — [An et al.](https://arxiv.org/pdf/2610.14955); frozen EnCodec (audio2chart) — [audio2chart](https://arxiv.org/html/2511.03337v1); frozen MERT-v1-330M pooled per beat (CloneCharter) — [CloneCharter](https://huggingface.co/thejorseman/CloneCharter); htdemucs stems and Whisper word timestamps (STRUM) — [STRUM](https://arxiv.org/pdf/2605.12135).
- Zhang et al. attribute Whisper's edge over MERT (event F1 0.527 versus 0.502) partly to finer frame resolution — [Zhang et al.](https://arxiv.org/html/2607.09095v1).
- An et al. found that full encoder fine-tuning overfit on a few thousand songs, and that a transcription-pretrained encoder mainly improves note types while a self-supervised one matches it on onsets — [An et al.](https://arxiv.org/pdf/2610.14955).
- audio2chart's audio-shuffling probe showed the decoder leaning on note history alone for roughly the first 2,000 training steps before it began using audio, and pad tokens make up about 90% of targets at 20 ms and 80% at 40 ms — [audio2chart](https://arxiv.org/html/2511.03337v1).
- DDC's authors note that DDR's strictest judgement needs hits within 22.5 ms, which motivated their 20 ms scoring window — [DDC](https://ar5iv.arxiv.org/html/1703.06891).
- ChartGenEval's stress tests treat ±10/20/30 ms jitter, sparse ±60 ms errors and whole-chart shifts of 15/30/60 ms as failures an evaluator must detect — [ChartGenEval](https://arxiv.org/html/2607.12857v1).
- redline-v1, a 45 M-parameter encoder-only transformer over log-mel and onset flux at 50 fps with heads for beat, downbeat, sub-frame offset, tempo, tempo/meter change and notation, reports beat F1 0.959 and downbeat F1 0.873 at ±40 ms, offset MAE 5.0 ms, and 84.7% of beats within 10 ms end-to-end; about 7% of maps score below 50%, mostly live/rubato audio — [redline-v1](https://huggingface.co/Tiger14n/redline-v1).
- Osu2MIR extracts beat annotations from osu! uninherited timing points and finds 0.91 beat F1 against madmom on single-timing-point maps, with mapper annotations tending to sit slightly ahead of madmom's onsets — [Osu2MIR](https://arxiv.org/html/2509.12667v1).
- Event vocabularies vary widely in expressiveness: 256 arrow-state combinations (DDC family) — [DDC](https://ar5iv.arxiv.org/html/1703.06891); 80 actions (GOCT) — [GOCT](https://arxiv.org/html/2311.13687v1); 63 fret combinations without HOPO/tap/star power (audio2chart) — [audio2chart](https://arxiv.org/html/2511.03337v1); 183 tokens for Beat Saber notes — [Beat Saber Automapper](https://kwoolford.github.io/project/beatsaber-automapper/); 509-606 tokens across osu! modes with slider curve type, 2-4 anchors, length in beats and repeat count (An et al.) — [An et al.](https://arxiv.org/pdf/2610.14955); hit objects plus hitsounds, slider velocity, combos, timing points and scroll speed (Mapperatorinator) — [README copy](https://github.com/Tiger14n/Mapperatorinator2).

### Inferences
- For an engine that can accept any representation, the literature points to a hybrid: (a) an explicit tempo map with millisecond-level anchors (the osu! "redline" concept, now predictable to about 5 ms mean offset error), and (b) note events addressed as rational subdivisions of the beat (1/48 covers 16ths, triplets and 32nds; TCP's denominator set shows what charters actually use), with (c) an absolute-millisecond escape hatch for unsnapped events. Mapperatorinator's "10 ms token then resnap using a predicted snap divisor" is effectively this hybrid and is the only design here that jointly generates tempo map and events.
- Pure fixed grids cap precision at the frame hop (10-46 ms) and waste capacity on silence (80-97% empty frames per DDC and audio2chart); pure beat-relative tokens are exact on-grid but inherit every tempo-map error and need tempo supplied (GOCT, DDCL, CloneCharter, GenéLive!).
- Evaluation tolerances have not tightened over time (20 ms in 2017, 25-100 ms in 2026), so published F1 numbers say little about whether a system reaches the ≤10 ms accuracy a competitive rhythm game needs; that precision currently comes from snapping to a tempo grid, not from the onset model.
- Richest expressiveness (sliders with curve anchors, hitsounds, scroll-speed changes, timing points) exists only in the osu!-format token models; lane games' vocabularies omit position (maimai) or modifiers (Clone Hero), so a custom engine wanting expressive events should look to the osu! tokenisations as templates.

### Gaps
- No paper reports end-to-end timing error distributions in milliseconds for generated notes against audio onsets; only match-window F1 is published.
- Mapperatorinator's mel parameters and exact snap-token vocabulary were not in the text retrieved.
- Mug Diffusion's and osu-dreamer's time resolutions are undocumented in their READMEs.
- Whether any system uses Jukebox embeddings was not established; none of the sources read mentions Jukebox.

## Key Question 3: Difficulty conditioning, difficulty estimation, and style/mapper conditioning

### Takeaway
Difficulty is almost always a conditioning input (one-hot tier, scalar star rating, or density target), and one shared model across tiers beats per-tier models, but easy tiers remain the weakest point in nearly every paper. Style control beyond difficulty (mapper ID, year, descriptor tags, pattern classes, LoRA adapters, classifier-free guidance) exists mainly in community diffusion/transformer systems rather than in academic work.

### Cited Findings
- One-hot difficulty appended to audio features, with per-difficulty peak-picking thresholds: DDC — [DDC](https://ar5iv.arxiv.org/html/1703.06891). Liang et al. define 10 difficulty levels purely from action density — [Liang et al.](https://dspace.jaist.ac.jp/dspace/bitstream/10119/18205/1/I-IKEDA-K-134.pdf).
- GenéLive! feeds a scalar difficulty flag into the BiLSTM and found one model for all tiers superior to separate models — [GenéLive!](https://ar5iv.labs.arxiv.org/html/2202.12823).
- Scalar star rating through an MLP: AutoOsu — [AutoOsu](https://issyun.github.io/autoosu/AutoOsu-extended-abstract.pdf); An et al. add the MLP output to every token embedding, use inverse-frequency sampling over star bands, and substitute note density for Clone Hero, which has no rating — [An et al.](https://arxiv.org/pdf/2610.14955).
- GOCT embeds a difficulty value in 48 dimensions; demos show requested versus measured stars of 1.86/2.54/3.30 → 1.72/2.42/3.38 for one song — [GOCT](https://arxiv.org/html/2311.13687v1); [GOCT site](https://stet-stet.github.io/goct).
- DDCL derives a default numeric difficulty from tempo and length, d = ⌊BPM/10⌋ − (4 − log₂ L), and emits five charts at d ... d−4; ITGPT conditions on normalised integer difficulty and BPM and adds a diagnostic network that must recover BPM and difficulty from the predicted chart — [DDCL](https://arxiv.org/html/2507.01644v1); [ITGPT](https://arxiv.org/html/2607.14148).
- Zhang et al. combine a continuous skill rating, a five-level tier embedding and global BPM; removing metadata lowers event F1 from 0.527 to 0.498 and raises extreme-density failures from 2.1% to 3.8% — [Zhang et al.](https://arxiv.org/html/2607.09095v1).
- Mapperatorinator conditions on star rating, mapper ID, year, circle size, slider velocity and descriptor tags with classifier-free guidance and negative prompts; community LoRAs capture individual mappers' styles — [README copy](https://github.com/Tiger14n/Mapperatorinator2); [Voxell LoRA card](https://huggingface.co/OliBomby/Mapperatorinator-v32-LoRA-Voxell).
- Mug Diffusion exposes star rating or Etterna MSD, long-note ratio, ranked-versus-stable style and six MSD pattern classes — [Mug-Diffusion](https://github.com/Keytoyze/Mug-Diffusion); osu-dreamer conditions on star rating, AR, OD, CS and HP — [osu-dreamer (mirror)](https://github.meowingcats01.workers.dev/jaswon/osu-dreamer); osu-diffusion learns one style embedding per training beatmap — [osu-diffusion (mirror)](https://gh.r-mj.com/OliBomby/osu-diffusion).
- The Beat Saber Automapper conditions every stage on difficulty, genre and song-structure features and trains separate style cohorts (18 mappers in 9 buckets) — [project page](https://kwoolford.github.io/project/beatsaber-automapper/).
- Easy tiers are the recurring weak spot: DDC scores 0.389 on Fraxtil's easiest tier against 0.844 on the hardest — [DDC](https://ar5iv.arxiv.org/html/1703.06891); DDCL drops to 0.145 on Beginner — [DDCL](https://arxiv.org/html/2507.01644v1); GOCT's fine-tuned model fails on very sparse StepMania charts — [GOCT](https://arxiv.org/html/2311.13687v1); Mapperatorinator overshoots human note rates most on easier Taiko courses — [ChartGenEval](https://arxiv.org/html/2607.12857v1).
- Udo's doctoral thesis (Hokkaido, 2023) proposes Movement Cost, a difficulty value from simulated optimal foot movement over 1,178 human charts, and shows DDC's "Beginner" output sits near level 4 rather than level 1; a rhythm-based filter that deletes excess targets raises Beginner F1 from 0.363 to 0.463 but hurts harder tiers — [Udo thesis](https://eprints.lib.hokudai.ac.jp/repo/huscap/all/89478/Atsuhito_Udo.pdf).
- Difficulty estimation as ordinal regression (Franks et al., 2023): five StepMania datasets (ITG 1,469 levels, Fraxtil 450, Gpop 2,710, Gulls 260, Speirmix 1,185), chart-only 19-dimensional step features, a 3-layer transformer encoder; within-dataset weighted absolute error about 0.26-0.44 versus 0.46-0.74 for a pattern-feature MLP; pairwise ranking agreement near 0.99; in a 217-label user study the models agreed with players more often than the pack authors' labels on four of five datasets — [Franks et al.](https://arxiv.org/pdf/2301.09485v1).
- The same paper notes that difficulty scales differ between packs by up to a category, and traces earlier estimation work to Tsujino et al. (2019, clustering) and Caronongan & Marcos (2021, pattern features) — [Franks et al.](https://arxiv.org/pdf/2301.09485v1).
- Beat Saber difficulty from outcomes: BiRating jointly estimates player skill and map ease from more than 2.5 M BeatLeader scores on 3,500+ ranked maps without looking at note layout, whereas BeatLeader and ScoreSaber ratings are rule-based or learned from note placement — [BiRating](https://arxiv.org/html/2502.19742v1).
- Robo-Saber generates VR player motion for a given map and is proposed for automated map testing and personalised score prediction, a simulation route to playability and difficulty checks — [Robo-Saber](https://arxiv.org/html/2602.18319v2).
- GenerationMania reuses an osu!mania-style strain calculation as its "challenge model" and gains about 7.9% F1 from it — [GenerationMania](https://ar5iv.arxiv.org/html/1806.11170).

### Inferences
- A numeric, algorithmic difficulty (star rating, MSD, density) is a better conditioning signal than human tier labels, because human labels are inconsistent across authors (Franks et al.) while algorithmic ratings can be re-measured on the output to close the loop (GOCT demos, ITGPT diagnostic head).
- Nobody in the sources read generates easier charts as strict subsets of harder ones; hierarchical/subset generation appears only as post-hoc filtering (Udo) or blending (DDG). This is an open design space.
- Closed-loop difficulty control (generate, measure with the rating algorithm, regenerate or filter) is feasible with existing parts but not published as a system.

### Gaps
- The osu! star-rating and pp algorithms themselves were not retrieved; only their use as conditioning signals is documented here.
- No paper was found that learns ordinal difficulty for osu!, Taiko or Beat Saber charts from note data in the way Franks et al. do for StepMania.
- How well requested star ratings are hit across a test set (calibration error) is not reported by any system; GOCT shows only four demo examples.

## Key Question 4: Pattern quality, playability and reported failure modes

### Takeaway
Onset timing is the mature half of the problem; pattern choice, long-range structure and ergonomics are where generated charts still read as machine-made. Remedies in the literature are pattern-space metrics (TaikoNation), copying from human charts (TCP), structure-aware heuristics (segmented HMMs), explicit flow/ergonomics losses (2026 Beat Saber Automapper) and search (DeepSaber's beam search), but none has been validated in a large playtest.

### Cited Findings
- Step selection accuracy stays near 45-62% across a decade: DDC 0.613 (Fraxtil) — [DDC](https://ar5iv.arxiv.org/html/1703.06891); Liang et al. 0.4366, defended on the grounds that two humans also differ on about half the actions — [Liang et al.](https://dspace.jaist.ac.jp/dspace/bitstream/10119/18205/1/I-IKEDA-K-134.pdf); DDCL 0.5814 and ITGPT 0.5908 — [DDCL](https://arxiv.org/html/2507.01644v1); [ITGPT](https://arxiv.org/html/2607.14148).
- Holds are harder than taps: DDC-style hold accuracy about 0.18-0.19, DDCL 0.43, ITGPT 0.38 — [DDCL](https://arxiv.org/html/2507.01644v1); [ITGPT](https://arxiv.org/html/2607.14148); in An et al.'s mania model hold-start and hold-end scores are 0.099 and 0.056 against 0.612 for taps — [An et al.](https://arxiv.org/pdf/2610.14955).
- TaikoNation frames "patterning" (congruent note sequences) as the neglected quality and predicts several steps jointly for it; its charts reuse 94% of human pattern types — [TaikoNation](https://ar5iv.labs.arxiv.org/html/2107.12506).
- TCP improves local coherence by copying types from human windows with the same rhythm, winning on 2-4-note patterns while AutoOsu keeps a small edge on longer sequences and global patterning remains weak — [TCP](https://ojs.aaai.org/index.php/AIIDE/article/download/36808/38946).
- ITGPT's sampler adds a repetition penalty of 1.07^(l−3) on n-grams of length 4-8 over the last 20 steps with nucleus sampling at p = 0.9, i.e. repetition has to be suppressed by hand — [ITGPT](https://arxiv.org/html/2607.14148).
- Zhang et al. measure degeneracy directly: extreme-density outputs 2.1% and loop collapse 0.4% for the full model, rising to 5.9% and 4.3% without audio; they also report phase drift over long beat-shift gaps, limited event variety at high difficulty and ergonomically implausible events at high BPM — [Zhang et al.](https://arxiv.org/html/2607.09095v1).
- Timing drift appears wherever beat alignment is absent: GOCT's unaligned model shifts progressively through a song — [GOCT](https://arxiv.org/html/2311.13687v1); Mapperatorinator trains with random time offsets specifically to limit offset drift — [README copy](https://github.com/Tiger14n/Mapperatorinator2); ITGPT's author flags autoregressive placement drift as a risk for unified models — [ITGPT](https://arxiv.org/html/2607.14148).
- Structure-aware generation: BeatMapSynth's segmented HMM replays the same block sequence when a song section repeats — [BeatMapSynthesizer](https://github.com/theace0296/BeatMapSynthesizer); GenerationMania's relational summary tracks which instrument classes have been playable over 2-32-beat windows — [GenerationMania](https://ar5iv.arxiv.org/html/1806.11170); ITGPT's placement model has explicit bar and phrase levels and its no-hierarchy ablation scores lower — [ITGPT](https://arxiv.org/html/2607.14148); the Beat Saber Automapper feeds section ID and section progress to every stage — [project page](https://kwoolford.github.io/project/beatsaber-automapper/).
- Ergonomics: Udo's Movement Cost models optimal foot movement for DDR — [Udo thesis](https://eprints.lib.hokudai.ac.jp/repo/huscap/all/89478/Atsuhito_Udo.pdf); the 2026 Beat Saber Automapper adds flow and ergonomics terms to its note-sequence loss — [project page](https://kwoolford.github.io/project/beatsaber-automapper/); Beat Sage's makers acknowledged outputs that block visibility or break flow — [UploadVR](https://uploadvr.com/beat-sage-ai-beat-saber-custom/); DeepSaber needs beam search to avoid random-looking blocks — [oxai/deepsaber](https://github.com/oxai/deepsaber).
- Spatial placement in osu!standard is the weakest token class (20.45% top-1 for coordinates in Pender's model, with unnatural slider shapes), which is why Mapperatorinator adds diffusion refinement of coordinates and recomputes slider ends each diffusion step — [Pender thesis](https://digikogu.taltech.ee/en/Download/407038c2-72d4-40e0-890e-67ccf6d523c1); [README copy](https://github.com/Tiger14n/Mapperatorinator2).
- Over-charting at low difficulty: DDC's Beginner output corresponds to roughly level 4 by Movement Cost — [Udo thesis](https://eprints.lib.hokudai.ac.jp/repo/huscap/all/89478/Atsuhito_Udo.pdf).
- Genre sensitivity: Beat Sage worked best on pop and electronic tracks and poorly on ballads and rock — [UploadVR](https://uploadvr.com/beat-sage-ai-beat-saber-custom/); STRUM rejected 37% of candidate songs (live recordings, heavy ambience, bass-heavy masters) before evaluation — [STRUM](https://arxiv.org/pdf/2605.12135).
- Lane assignment for transcription-style guitar charting is poor: STRUM's rule-based mapper matches human lane choices only about 20% of the time — [STRUM](https://arxiv.org/pdf/2605.12135).
- Human charts are not pure onset transcriptions: 11% of human Clone Hero drum events have no audio onset within ±100 ms — [STRUM](https://arxiv.org/pdf/2605.12135); KLab's artists still add notes and own the "emotional and gameplay design" — [GenéLive!](https://ar5iv.labs.arxiv.org/html/2202.12823).
- Experienced osu! community members describe current AI maps as generic and below standard map quality, though useful for rhythm and design ideas — [osu! forum, July 2026](https://osu.ppy.sh/community/forums/topics/2228051).

### Inferences
- Because pattern choice is under-determined by audio (humans agree with each other only about half the time), token accuracy against one reference is a weak training and evaluation signal; approaches that inject pattern vocabulary explicitly (TCP's retrieval, Mug Diffusion's pattern-class conditioning, descriptor tags in Mapperatorinator) look more promising than hoping a likelihood model discovers phrasing.
- Musical-structure consistency (same section → related pattern) is handled explicitly only by an HMM tool from around 2019-20 and implicitly by long context windows; none of the transformer systems reports a metric for it, although ChartGenEval lists "repetition and form" as an exploratory axis.

### Gaps
- No source quantifies foot-alternation/crossover correctness for DDR output, parity errors for Beat Saber output or hand-flow metrics for osu! output; the Beat Saber parity checker surfaced in search (bs-parity) was not examined.
- No large-scale blind playtest comparing modern systems with human charts was found.

## Key Question 5: Datasets, scale, licences and quality filters

### Takeaway
Public academic benchmarks remain tiny (Fraxtil/ITG: 223 songs, about 35 h of charts), while community corpora are two to three orders of magnitude larger: the osu! ranked/loved corpus used by Mapperatorinator holds 213,068 beatmaps over 46,386 audio tracks. Almost every dataset pairs community charts with copyrighted audio, so most papers release code and manifests but not data.

### Cited Findings
- Fraxtil and ITG: 90 songs/450 charts and 133 songs/652 charts — [DDC](https://ar5iv.arxiv.org/html/1703.06891); the packs (Tsunamix III, Fraxtil's Arrow Arrangements, Fraxtil's Beast Beats, In The Groove 1 and 2) are linked for download from the DDC and GenéLive! repositories — [chrisdonahue/ddc](https://www.github.com/chrisdonahue/ddc); [klab/aaai-23.6040](https://github.com/klab/aaai-23.6040).
- Expanded Fraxtil (ITGPT): 8 packs, 253 songs, 952 charts, 38.85 h — [ITGPT](https://arxiv.org/html/2607.14148). Franks et al. add Gpop (542 songs / 2,710 levels), Gulls (70 / 260), Speirmix (267 / 1,185) and an expanded ITG (297 / 1,469) — [Franks et al.](https://arxiv.org/pdf/2301.09485v1).
- `project-riz/osu-beatmaps` (Hugging Face): 213,068 ranked and loved beatmaps grouped under 46,386 unique audio tracks, 2,526 h of audio and 8,419 h of playable length, 299 GB, spanning 2007-10-06 to 2025-12-31, with audio in original and 64 kbps Opus variants, tagged as subject to the osu! Terms of Service and for research use — [dataset card](https://huggingface.co/datasets/project-riz/osu-beatmaps).
- Osu2MIR puts osu! at more than 40,000 beatmap sets and filters to ranked standard sets with an Insane difficulty and at least 200 favourites, releasing 741 annotations over 708 tracks — [Osu2MIR](https://arxiv.org/html/2509.12667v1).
- Other osu! subsets: GOCT 6,781 4K charts / 2,004 songs after removing off-beat tempo changes and >25 events per beat — [GOCT](https://arxiv.org/html/2311.13687v1); An et al. 8,687 standard, 7,734 taiko, 6,268 mania charts from ranked sets since May 2019 with song-level dedup by title and audio checksum — [An et al.](https://arxiv.org/pdf/2610.14955); Pender 108,043 difficulties over 26,577 audio files (ranked since 2012 or ≥100 favourites) — [Pender thesis](https://digikogu.taltech.ee/en/Download/407038c2-72d4-40e0-890e-67ccf6d523c1); Liang et al. 1,655 mania maps with >100,000 plays — [Liang et al.](https://dspace.jaist.ac.jp/dspace/bitstream/10119/18205/1/I-IKEDA-K-134.pdf); AutoOsu 1,126 charts under 4 stars — [AutoOsu](https://issyun.github.io/autoosu/AutoOsu-extended-abstract.pdf); osu-diffusion ranked standard maps with ID ≥ 200000 — [osu-diffusion (mirror)](https://gh.r-mj.com/OliBomby/osu-diffusion).
- Taiko: TaikoNation 100 charts — [TaikoNation](https://ar5iv.labs.arxiv.org/html/2107.12506); ChartGenEval calibrates on 3,880 course charts from 813 song groups (median 170 BPM, range 65-376), not redistributed — [ChartGenEval](https://arxiv.org/html/2607.12857v1).
- BMS: BOF2011 with 366 songs / 1,454 charts / 4.3 M sound events — [GenerationMania](https://ar5iv.arxiv.org/html/1806.11170).
- Commercial mobile games: KLab's Love Live! All Stars (163 songs / 501 charts) and Utapri (140 / 579) are proprietary — [GenéLive!](https://ar5iv.labs.arxiv.org/html/2202.12823); maimai 4,187 levels / 1,018 songs, with only code and non-invertible token examples released — [Zhang et al.](https://arxiv.org/html/2607.09095v1).
- Clone Hero: about 10,000 charts (audio2chart) — [audio2chart](https://arxiv.org/html/2511.03337v1); about 42,600 charts (CloneCharter) — [CloneCharter](https://huggingface.co/thejorseman/CloneCharter); 2,782 Expert guitar charts / 210.6 h from the Chorus Encore corpus (An et al.) — [An et al.](https://arxiv.org/pdf/2610.14955).
- Beat Saber: BeatSaver had 20,000+ maps when BeatMapSynth filtered to about 8,000 rated above 70% — [BeatMapSynthesizer](https://github.com/theace0296/BeatMapSynthesizer); DeepSaber scrapes BeatSaver/BeastSaber and its second release used a more curated set — [oxai/deepsaber](https://github.com/oxai/deepsaber); BOXRR-23 gameplay recordings underpin Robo-Saber — [Robo-Saber](https://arxiv.org/html/2602.18319v2); BeatLeader supplied 2.5 M+ scores for BiRating — [BiRating](https://arxiv.org/html/2502.19742v1).
- Ragnarock: 831 community songs from ragnacustoms.com — [Rizhko](https://arxiv.org/pdf/2304.06809).
- Typical quality filters: ranked/peer-reviewed status (GOCT, An et al., Mapperatorinator), play-count or favourite thresholds (Liang, Pender, Osu2MIR), user-rating thresholds (BeatMapSynth, TaikoNation), star-rating caps (AutoOsu), tempo-stability filters (GOCT), minimum inter-onset interval versus grid resolution (audio2chart), and stem-quality screening (STRUM) — sources as cited above.
- Opt-out and labelling conventions exist: BeatLearning honours a `robots: disallow` metadata flag for future training and asks that outputs be labelled as AI-made — [BeatLearning](https://github.com/sedthh/BeatLearning).

### Inferences
- For a new game with its own format, the realistic path is to pretrain on the osu! corpus (largest, peer-reviewed, has precise timing points) and adapt; GOCT (osu!mania → StepMania gains of 3-8 F1 points) and An et al. (cross-mode gains, but negative Clone Hero transfer) indicate transfer helps when charting conventions match and hurts when they do not.
- Dataset licensing is the main legal exposure: charts are community works under platform terms and audio is copyrighted, so weights trained on them are typically released under permissive code licences without any clear data licence.

### Gaps
- StepMania archive sites named in the brief (Stepmania Online, ZIv) were not examined; no source read here uses them.
- The Mug Diffusion dataset list page could not be opened, so its size is unknown.
- Exact counts of osu! ranked beatmap sets per mode as of December 2026 were not retrieved from an official source.
- BeatSaver's current size was not retrieved.

## Key Question 6: Evaluation practice, human studies and community reception

### Takeaway
Evaluation is fragmented: match windows range from 20 ms to 100 ms or 1/8 beat, almost no two papers share a test set, and a 2026 metrics paper shows that popular automatic scores (perplexity, self-similarity) can reward degenerate charts. Human studies are tiny (2-10 participants), and the largest rhythm-game community with an AI generator, osu!, banned generative tooling for ranked content in 2025.

### Cited Findings
- Placement F1 against a single human chart is the dominant metric, with tolerances of ±20 ms (DDC), ±50 ms (GenéLive!), 25 ms one-to-one matching (An et al.), ±100 ms plus per-song global offset search (STRUM), 1/8 beat (Zhang et al.) and fractions of a measure (TCP) — [DDC](https://ar5iv.arxiv.org/html/1703.06891); [GenéLive!](https://ar5iv.labs.arxiv.org/html/2202.12823); [An et al.](https://arxiv.org/pdf/2610.14955); [STRUM](https://arxiv.org/pdf/2605.12135); [Zhang et al.](https://arxiv.org/html/2607.09095v1); [TCP](https://ojs.aaai.org/index.php/AIIDE/article/download/36808/38946).
- Re-benchmarks of DDC disagree with the original numbers: 0.756 micro-F on Fraxtil in the 2017 paper, about 0.58 at a fixed 0.5 threshold (0.71 max-F1) in DDCL's re-implementation, 0.7317 max-F1 in ITGPT, and 75.6 in GOCT's table — [DDC](https://ar5iv.arxiv.org/html/1703.06891); [DDCL](https://arxiv.org/html/2507.01644v1); [ITGPT](https://arxiv.org/html/2607.14148); [GOCT](https://arxiv.org/html/2311.13687v1).
- Human-versus-human agreement bounds the metric: about 0.75-0.80 onset F1 between adjacent-difficulty human charts and 0.66-0.67 between arbitrary pairs at 25 ms; current models reach 0.65-0.75 — [An et al.](https://arxiv.org/pdf/2610.14955).
- Sequence metrics in use: perplexity and token accuracy (DDC, audio2chart, Pender), event F1 requiring the type to match (Zhang, An), pattern-space coverage and human-pattern overlap (TaikoNation), local pattern recall (TCP), degeneracy rates and an audio-contribution score (Zhang) — sources as cited in Key Question 1.
- ChartGenEval (July 2026) organises evaluation into timing, note sequence, repetition/form, response to music, human-chart distance and difficulty, validates seven output axes with nine corruption tests on 80 held-out Taiko song groups (333 charts), and anchors timing to the song's authored bar/tempo map without using official note placements as targets — [ChartGenEval](https://arxiv.org/html/2607.12857v1).
- Its cautionary results: whole-chart shifts of 15-60 ms left chart-only metrics essentially unchanged (≤0.03 human SD) while a song-anchored phase estimator recovered the shift within 3 ms for at least 169 of 170 charts; rewriting charts into common patterns lowered language-model perplexity by 37% (9.44 → 5.98); collapsing a chart into a loop raised self-similarity by 62% — [ChartGenEval](https://arxiv.org/html/2607.12857v1).
- ChartGenEval profiles five public systems (Mapperatorinator v32, TaikoNation, DDC's onset pipeline, GenéLive!, AutoOsu) without ranking them; the two Taiko generators show similar median clean-note fractions but different interval errors and global phase offsets — [ChartGenEval](https://arxiv.org/html/2607.12857v1).
- Human studies: DDC 2 respondents (3.87/5) — [DDC](https://ar5iv.arxiv.org/html/1703.06891); Liang et al. 10 subjects (human 4.52, model 3.72) — [Liang et al.](https://dspace.jaist.ac.jp/dspace/bitstream/10119/18205/1/I-IKEDA-K-134.pdf); Mania Archetype 8 players — [Mania Archetype](https://openaccess-api.cms-conferences.org/articles/download/978-1-964867-13-7_19); none in TaikoNation, TCP, ITGPT, Zhang et al., An et al. or audio2chart — sources as cited in Key Question 1.
- Production evidence: KLab's artists adopted GenéLive! for every released song and halved chart-making time, typically making only minor edits to Beginner and Intermediate drafts — [GenéLive!](https://ar5iv.labs.arxiv.org/html/2202.12823).
- Press reception of Beat Sage in 2020 was favourable for well-suited genres, with a reviewer finding some outputs more consistent than certain community maps — [UploadVR](https://uploadvr.com/beat-sage-ai-beat-saber-custom/).
- osu! rules: an amendment proposed by the Nomination Assessment Team on 2025-06-22 after an unspecified "incident" was added to the Ranking Criteria; the current AI policy section requires that a beatmap's hit objects, hitsounds and timing come "exclusively by direct human input without the use of any generative tooling" — [RC thread](https://osu.ppy.sh/community/forums/topics/2095517?n=1); [Ranking Criteria wiki](https://osu.ppy.sh/wiki/en/Ranking_criteria).
- In that thread osu!'s lead developer called AI use in mapping a form of cheating while accepting deterministic, open-source, non-black-box helper tools — [RC thread](https://osu.ppy.sh/community/forums/posts/9939361).
- The 2026 AI ruling (drafted 2026-07-27, submitted to the wiki on 4 August) extends the ban to substantially AI-generated songs, images and videos; many commenters argued timing is technical rather than creative and AI timing should be allowed, but the timing ban stayed — [AI ruling thread](https://osu.ppy.sh/community/forums/topics/2229009?n=1); [Ranking Criteria wiki](https://osu.ppy.sh/wiki/en/Ranking_criteria).
- In July 2026 staff and Project Loved members indicated AI-assisted Mapperatorinator maps would not pass Loved either — [osu! forum](https://osu.ppy.sh/community/forums/topics/2228051).
- A prediction market on whether a fully AI-generated osu! map would reach ranked by the end of 2025 resolved NO — [Manifold](https://manifold.markets/TrainJumper/will-a-fully-ai-generated-osu-beatm-vml10e65p6).
- Community sentiment before the ban was sceptical (a 2023 thread dismissed an early OliBomby AI mapper as poor), and tool authors themselves ask for disclosure tags — [osu! forum 2023](https://osu.ppy.sh/community/forums/posts/9101760); [Mug-Diffusion](https://github.com/Keytoyze/Mug-Diffusion); [README copy](https://github.com/Tiger14n/Mapperatorinator2).

### Inferences
- Published F1 numbers are not comparable across papers (different tolerances, thresholds, datasets and even DDC baselines); the only cross-system comparisons on common data are ITGPT's table (DDC/DDCL/GOCT/ITGPT), GenéLive!'s and Zhang's DDC retrains, and ChartGenEval's qualitative profiles.
- Models already sit near the human-versus-human agreement band on onset F1, so further gains on that metric are not evidence of better charts; evaluation needs distributional, structural and playtest evidence.
- The osu! ban makes ranked-map acceptance unavailable as a success criterion; the practical niche for generators there is unranked play, drafting and practice content, which is how KLab uses its system internally.

### Gaps
- BeatSaver's or the Beat Saber ranking communities' rules on AI-generated maps were not retrieved (searches failed after the budget was exhausted).
- The nature of the 2025 osu! "incident" is not described in the thread.
- No head-to-head human preference study between Mapperatorinator and any academic system exists in the sources read.
- TaikoNation-style pattern metrics and ChartGenEval axes have not been reported for most systems, so no leaderboard can be assembled.

## Key Question 7: Strongest approaches as of late 2026, usable weights, licences and training compute

### Takeaway
By breadth of features, scale of training data and adoption, Mapperatorinator v32 is the strongest openly available generator (all four osu! modes, self-generated timing, rich conditioning, MIT weights), although it has no peer-reviewed evaluation. In the academic literature the best-supported directions are frozen pretrained music encoders with small decoders (An et al.), beat-relative event tokens (GOCT, Zhang et al.) and hierarchical per-beat transformers for DDR (ITGPT); GenéLive! remains the only system with documented production deployment.

### Cited Findings
- Scale comparison: Mapperatorinator trains a 219 M-parameter model with about 5,700 GPU hours on a corpus described as all ranked maps — [README copy](https://github.com/Tiger14n/Mapperatorinator2); the associated dataset holds 213,068 beatmaps and 2,526 h of audio — [dataset card](https://huggingface.co/datasets/project-riz/osu-beatmaps); academic osu! models use 6,000-9,000 charts per mode — [An et al.](https://arxiv.org/pdf/2610.14955); [GOCT](https://arxiv.org/html/2311.13687v1).
- Capacity without pretraining can hurt on small data: a 240 M transformer trained from scratch on about 2,100 songs scores onset F1 0.541 against 0.657 for a frozen pretrained encoder with 0.5 M trained encoder-side parameters — [An et al.](https://arxiv.org/pdf/2610.14955); GOCT saw no gain from models larger than 3 layers x 256 — [GOCT](https://arxiv.org/html/2311.13687v1); audio2chart did improve from 25 M to 227 M on about 10,000 charts — [audio2chart](https://arxiv.org/html/2511.03337v1).
- Pretraining on a large chart corpus then fine-tuning on a small one works: GOCT gains 8.4 (Fraxtil) and 5.6 (ITG) F1 points from osu!mania pretraining — [GOCT](https://arxiv.org/html/2311.13687v1).
- Event-token models beat frame-wise classifiers on typed events: 0.527 versus 0.298 event F1 on maimai — [Zhang et al.](https://arxiv.org/html/2607.09095v1).
- Inference cost: ITGPT places a chart in 0.06 s and selects steps in about 4.4 s — [ITGPT](https://arxiv.org/html/2607.14148); Mug Diffusion makes four charts in about 30 s on a 4 GB GPU — [Mug-Diffusion](https://github.com/Keytoyze/Mug-Diffusion); Pender's model decodes about 20 tokens/s on an RTX 4090 — [Pender thesis](https://digikogu.taltech.ee/en/Download/407038c2-72d4-40e0-890e-67ccf6d523c1); Auto-Charter needs about 17 minutes per song on an RTX 5070 — [Auto-Charter](https://github.com/Biithh/Auto-Charter).

Availability of code and weights (as documented in the pages read):

| System | Code licence | Pretrained weights | Notes | Source |
|---|---|---|---|---|
| DDC | MIT | not mentioned in README | TensorFlow 0.12.1 + Essentia; online demo | [repo](https://www.github.com/chrisdonahue/ddc) |
| GenéLive! | MIT | yes (`pretrained_model/model.pth`) | onset-only, outputs MIDI, needs BPM list | [repo](https://github.com/klab/aaai-23.6040) |
| TaikoNation | not stated | code + dataset on GitHub | Taiko only, expert difficulty | [paper](https://ar5iv.labs.arxiv.org/html/2107.12506) |
| AutoOsu | not stated | code, dataset and weights on GitHub | 4K mania < 4 stars | [abstract](https://issyun.github.io/autoosu/AutoOsu-extended-abstract.pdf) |
| GOCT | not stated | code repo listed; weights not mentioned on project page | paper says pretrained models are shared | [site](https://stet-stet.github.io/goct); [paper](https://arxiv.org/html/2311.13687v1) |
| Mug Diffusion | MIT (repo) | yes, bundled; declared non-commercial | 4K VSRG; last push Nov 2023 | [repo](https://github.com/Keytoyze/Mug-Diffusion) |
| osumapper | not verified | default/mania/catch models in notebooks | needs timing; 2020-era | [wiki](https://github.com/kotritrona/osumapper/wiki/Complete-guide:-creating-beatmap-using-osumapper) |
| osu-diffusion | not stated on page read | checkpoints + Colab mentioned | coordinates only | [mirror](https://gh.r-mj.com/OliBomby/osu-diffusion) |
| osu-dreamer | MIT | not mentioned; Colab quick start | active (739 commits) | [mirror](https://github.meowingcats01.workers.dev/jaswon/osu-dreamer) |
| BeatLearning | licence file present, type not read | yes, on Hugging Face | hits/holds only, no sliders | [repo](https://github.com/sedthh/BeatLearning) |
| Mapperatorinator v32 | LICENSE file in repo (type not read) | yes, MIT on Hugging Face; LoRA adapters MIT | all osu! modes; Colab/Kaggle notebooks; Docker image | [model card](https://huggingface.co/OliBomby/Mapperatorinator-v32); [README copy](https://github.com/Tiger14n/Mapperatorinator2) |
| DeepSaber | GPL-3.0 | yes (Mega links), Colab | targets 2019-era Beat Saber format | [repo](https://github.com/oxai/deepsaber) |
| BeatMapSynthesizer | LGPL-3.0 | HMM data bundled | not neural | [fork](https://github.com/theace0296/BeatMapSynthesizer) |
| Beat Saber Automapper (2026) | "open-source", licence not stated | none listed | no metrics published | [page](https://kwoolford.github.io/project/beatsaber-automapper/) |
| audio2chart | not stated | yes (Hugging Face `3podi`) | Clone Hero guitar notes only | [paper](https://arxiv.org/html/2511.03337v1) |
| CloneCharter | MIT | yes (8 M parameters) | needs BPM/time signature | [model card](https://huggingface.co/thejorseman/CloneCharter) |
| STRUM | MIT | yes (GitHub + Hugging Face `opria123/strum`) | multi-instrument, desktop app "Octave" | [paper](https://arxiv.org/pdf/2605.12135) |
| redline-v1 | not stated | yes (45 M parameters) | timing only | [model card](https://huggingface.co/Tiger14n/redline-v1) |
| ChartGenEval | not stated | n/a (evaluation code and records) | Taiko | [paper](https://arxiv.org/html/2607.12857v1) |
| DDCL / ITGPT | — | "project's github" referenced without URL | — | [DDCL](https://arxiv.org/html/2507.01644v1); [ITGPT](https://arxiv.org/html/2607.14148) |
| Zhang et al. | — | training/conversion code promised, no URL | maimai data not released | [paper](https://arxiv.org/html/2607.09095v1) |
| An et al. | — | no code link | — | [paper](https://arxiv.org/abs/2610.14955) |

Training compute reported:
- One K40m for ≤12 h (DDC placement) — [DDC](https://ar5iv.arxiv.org/html/1703.06891); GTX 1080 for about 2 h (GenerationMania) — [GenerationMania](https://ar5iv.arxiv.org/html/1806.11170); GTX 1080 Ti for about 2.5 h (TaikoNation) — [TaikoNation](https://ar5iv.labs.arxiv.org/html/2107.12506); 80,000+ P100 GPU hours including hyper-parameter search (GenéLive!) — [GenéLive!](https://ar5iv.labs.arxiv.org/html/2202.12823); one RTX 4090 for 48 h (Pender) — [Pender thesis](https://digikogu.taltech.ee/en/Download/407038c2-72d4-40e0-890e-67ccf6d523c1); about 5,700 GPU hours over 261 runs on a 4060 Ti and rented 4090s (Mapperatorinator, cumulative across development) — [README copy](https://github.com/Tiger14n/Mapperatorinator2); one RTX 3080 (ITGPT, redline-v1) — [ITGPT](https://arxiv.org/html/2607.14148); [redline-v1](https://huggingface.co/Tiger14n/redline-v1); one AMD MI300X (audio2chart) — [audio2chart](https://arxiv.org/html/2511.03337v1); 800,000 steps at batch 64 with frozen encoders (An et al.) — [An et al.](https://arxiv.org/pdf/2610.14955).

### Inferences
- Why Mapperatorinator leads in practice: it is the only system that (1) trains on essentially the whole peer-reviewed osu! corpus, (2) generates the tempo map as well as the notes, (3) outputs the full expressive object set (sliders, hitsounds, slider velocity, scroll speed) and (4) offers mapper/year/descriptor conditioning with guidance and LoRA. Its weaknesses are the lack of formal evaluation, a tendency to over-chart easy tiers (per ChartGenEval's profile) and community judgements of "generic" output.
- For a builder with limited data and compute, the cheapest strong recipe supported by evidence is: frozen pretrained music encoder (MuScriptor or MERT) or a compact C-LSTM for onsets, a small event decoder, numeric difficulty conditioning, and a separate timing model for the tempo grid; this trains on single consumer GPUs.
- Diffusion currently contributes most as a refinement or controllability layer (coordinate refinement in Mapperatorinator, pattern/difficulty control in Mug Diffusion) rather than as the primary audio-to-chart model; no diffusion system has published quantitative results.
- Three missing pieces define where systems still fall short of human charters: validated long-range musical structure, ergonomics-aware pattern choice, and reliable easy-tier output.

### Gaps
- No controlled benchmark compares Mapperatorinator with GOCT, Mug Diffusion, osu-dreamer or An et al.'s models, so "strongest" rests on scale, features and adoption rather than measured quality.
- Licence types of the Mapperatorinator code repository, osumapper, osu-diffusion and BeatLearning were not read directly.
- Whether Beat Sage is still operating in December 2026 was not checked.
- Training cost of a single Mapperatorinator v32 run (as opposed to the cumulative 5,700 GPU hours) is not stated.
