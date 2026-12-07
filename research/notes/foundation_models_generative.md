# Music foundation models, audio tokenisers and generative sequence models for rhythm analysis and automated rhythm-game chart generation (state as of December 2026)

Reader notes (apply to the whole file):
- Research date: 2026-12-06. Every claim carries the year (and month where known) of its source.
- The shared web-search budget ran out part-way through this assignment. Everything below comes from pages actually fetched; topics I could not reach are listed under "Gaps" in each section, not filled from memory.
- Many pages were read through an extraction model from stored copies. Where the extraction flagged garbled tables or internal inconsistencies, I repeat that flag ("[flag]").
- Unit conversions (Hz to ms) are mine: 75 Hz = 13.3 ms, 50 Hz = 20 ms, 25 Hz = 40 ms, 21.5 Hz = 46.5 ms, 12.5 Hz = 80 ms, 6.25 Hz = 160 ms.
- Beat-tracking F1 in MIR uses a +/-70 ms window unless stated otherwise. That is 10-20x looser than rhythm-game hit windows, so beat F1 says "found the right pulse", not "millisecond-accurate".

---

## 1. Self-supervised / foundation music encoders: catalogue, frame rates, data, licences, rhythm-relevant benchmarks

### Takeaway
By late 2026 the usable open music encoders are MERT (75 Hz), MusicFM / MuQ / OMAR-RQ (25 Hz or lower), plus the older Jukebox features; on GTZAN beat tracking they all land at roughly 0.85-0.88 F1 with a frozen probe, i.e. about the same as or slightly below a 20M-parameter mel-spectrogram specialist (Beat This!, 0.891), and they only edge past it (0.895-0.897 beat, about 0.80 downbeat) once a task-specific fusion/adapter head is added. Their clear wins are on tasks needing long context and semantics (downbeat, structure, chords, tagging), and almost all released weights are non-commercial (CC-BY-NC family).

### Cited Findings

**Jukebox representations (Castellon, Donahue, Liang; ISMIR 2021)**
- Features come from layer 36 of the 72-layer, roughly 5B-parameter Jukebox language model; each layer gives 4800-dimensional activations; the underlying VQ-VAE codes run at about 345 Hz with a 2048-entry vocabulary; training clips were about 24 s (8192 codes); the paper mean-pools over time, so the published MIR results are clip-level, not frame-level — [Castellon et al. 2021](https://arxiv.org/pdf/2107.05677)
- Probing average across tagging, genre, key and emotion was 69.9 for Jukebox versus 53.7 for MusiCNN and 50.8 for CLMR (the "30% stronger" headline); GiantSteps key 66.7 versus 12.8 (MusiCNN) and 14.9 (CLMR) — [Castellon et al. 2021](https://arxiv.org/pdf/2107.05677)
- Jukebox's training corpus is given as 1.2M songs in one section and 1M in the introduction [flag: inconsistent within the paper]; the first 36 layers fit on a single 12 GB GPU while the full model does not — [Castellon et al. 2021](https://arxiv.org/pdf/2107.05677)
- No beat, downbeat, onset or structure results are reported in that paper; the four tasks are tagging, genre, emotion and key — [arXiv abstract 2107.05677](https://arxiv.org/abs/2107.05677)

**Older clip-level encoders (MusiCNN, CLMR, MULE, Jukebox as used in MARBLE)**
- MARBLE (NeurIPS 2023 Datasets and Benchmarks, v4) lists representation strides of 3 s for MusiCNN, 2.69 s for CLMR, 23.78 s for Jukebox and 2 s for MULE, against 20 ms for MAP-Music2Vec and 13.3 ms for MERT-v1; the four coarse models have no beat-tracking score at all — [MARBLE paper](https://arxiv.org/html/2306.10548v4)
- Jukebox-5B could not finish the MTG tagging tasks within a week on one RTX 3090 in MARBLE's runs ("computational wall") — [MARBLE paper](https://arxiv.org/html/2306.10548v4)
- MULE is contrastive, 0.5 Hz, 3 s input, 1728-dim, and scored 20.4 HR.5F on Harmonix boundary detection, the weakest of the music-trained encoders tested by Sony in 2025 — [Toyama et al., "Do Foundational Audio Encoders Understand Music Structure?"](https://arxiv.org/html/2512.17209v1)

**MERT (Li et al., arXiv June 2023, ICLR 2024)**
- Two sizes, 95M (12 layers, 768-dim) and 330M (24 layers, 1024-dim); 24 kHz input, 75 Hz features; trained on 5 s clips; 330M used about 160K hours, the 95M model card lists 20K hours while the paper text describes a 1K-hour subset [flag: card and paper differ], and MERT-95M-public used 910 h of Music4All — [MERT model card](https://huggingface.co/m-a-p/MERT-v1-330M/blob/main/README.md?code=true); [MERT paper](https://arxiv.org/html/2306.00107v5)
- Teachers: an EnCodec RVQ-VAE (8 codebooks x 1024 entries, 75 Hz at 24 kHz) for acoustic targets and a CQT reconstruction loss for pitch/harmony — [MERT paper](https://arxiv.org/html/2306.00107v5)
- GTZAN beat F1 with a frozen probe: MERT-95M 88.3, MERT-95M-public 88.1, MERT-330M 87.9; baselines retrained on music: HuBERT-base 88.6, data2vec-base 68.2; "previous SOTA" row 80.6 — [MERT paper](https://arxiv.org/html/2306.00107v5)
- Same beat numbers appear on the MARBLE leaderboard (MAP-MERT-v1-95M 88.3, v1-330M 87.9, MAP-Music2Vec 68.2); the 330M model has the top average score (64.2) — [MARBLE leaderboard](https://marble-bm.sheffield.ac.uk/leaderboard)
- MARBLE's beat protocol: frame-wise beat probability, labels smeared to the two adjacent frames, madmom DBN post-processing, mir_eval F-measure; the paper text states a 20 ms correctness window [flag: every other beat paper here uses 70 ms and gets similar numbers for MERT, so treat the 20 ms statement with caution] — [MARBLE paper](https://arxiv.org/html/2306.10548v4); [MERT paper appendix](https://arxiv.org/html/2306.00107v5)
- Stated limitation: training on 5 s segments may hurt tasks that need extended musical context — [MERT paper](https://arxiv.org/html/2306.00107v5)
- Licence of weights: cc-by-nc-4.0 — [MERT model card](https://huggingface.co/m-a-p/MERT-v1-330M/blob/main/README.md?code=true)
- MERT-v0 variants were 16 kHz / 50 Hz; v1 moved to 24 kHz / 75 Hz — [MERT model card](https://huggingface.co/m-a-p/MERT-v1-330M/blob/main/README.md?code=true)

**MusicFM (Won, Hung, Le; ICASSP 2024)**
- BEST-RQ-style masked token modelling with a fixed random-projection quantiser (8192 x 16-dim codebook); Conformer encoder, 330M parameters (a 660M variant was also tested); 24 kHz mono, 30 s context, 25 Hz output in the released form — [MusicFM paper](https://arxiv.org/pdf/2311.03318); [MusicFM repo](https://github.com/minzwon/musicfm)
- Paper's single results table (frozen probe unless noted; beat/downbeat trained on Harmonix, tested on GTZAN): MERT re-implementation (75 Hz, 5 s) beat 0.858 / downbeat 0.722 / chord 0.574 / structure acc 0.578 / HR.5F 0.626; FM7 (25 Hz, 30 s, 160k h in-house) 0.868 / 0.804 / 0.714 / 0.726 / 0.699; FM9 (same, FMA 8k h) 0.868 / 0.767 / 0.675 / 0.664 / 0.631; FM8-finetune (660M) 0.874 / 0.810 / 0.800 / 0.739 / 0.744; contemporaneous state of the art 0.887 / 0.756 / 0.762 / 0.723 / 0.660 — [MusicFM paper](https://arxiv.org/pdf/2311.03318)
- Ablation on token rate with everything else equal (30 s, Conformer): 75 Hz beat 0.865 / downbeat 0.780, 50 Hz 0.864 / 0.802, 25 Hz 0.868 / 0.804, so lowering the rate did not hurt beat F1 at the 70 ms tolerance and cut compute — [MusicFM paper via ar5iv](https://ar5iv.labs.arxiv.org/html/2311.03318)
- The authors rank the levers: input length and architecture matter most (especially for downbeat and structure), data volume next, temporal resolution and model size least — [MusicFM repo](https://github.com/minzwon/musicfm)
- Released checkpoints: FMA-large (about 8k h, Creative Commons audio) and Million Song Dataset; the MSD model is described as the stronger one and was not in the paper; fine-tuned downstream models and the evaluation pipeline are not released — [MusicFM repo](https://github.com/minzwon/musicfm)
- Licence: the repo shows MIT and Apache-2.0 badges; which one governs the weights is not stated on the page [flag] — [MusicFM repo](https://github.com/minzwon/musicfm)
- Usage notes from the authors: take layer 7 for frozen embeddings, layer 12 when fine-tuning; float32 recommended for beat tracking; suggested fine-tune learning rates 1e-5 (backbone) and 1e-4 (head) — [MusicFM repo](https://github.com/minzwon/musicfm)

**MuQ and MuQ-MuLan (Tencent AI Lab, arXiv January 2025)**
- 12 Conformer layers, about 310M parameters; 128-bin mel input pooled to 25 Hz; 30 s clips at 24 kHz; targets come from Mel-RVQ, a residual VQ over mel frames with 8 codebooks x 1024 codes whose encoder/decoder are single linear layers (under 0.3M parameters, trained in under an hour on one GPU) — [MuQ paper](https://arxiv.org/html/2501.01108v1)
- Pre-training: 0.9K h (Music4all) for the small-data model, 160K h in-house for the main one; about two weeks on 32 A100-40G GPUs — [MuQ paper](https://arxiv.org/html/2501.01108v1)
- MARBLE averages reported in the paper: MERT-330M 74.4, MusicFM 75.4, MuQ trained only on 0.9K h 75.8, MuQ-iter 77.0 [flag: table partly garbled in extraction; MuQ non-iter average appears to be 76.7] — [MuQ paper](https://arxiv.org/html/2501.01108v1)
- Target ablation (Music4all): Mel-RVQ with 8 codebooks averages 76.8 versus 75.3 for EnCodec tokens as targets and 71.3 with one codebook; a trained quantiser beats a random-projection one by 1.6 (MusicFM backbone) to 2.8 (MuQ backbone) points — [MuQ paper](https://arxiv.org/html/2501.01108v1)
- The MuQ paper's MARBLE subset does not include beat tracking in the content I could read [flag: no MuQ beat F1 from the primary paper] — [MuQ paper](https://arxiv.org/html/2501.01108v1)
- MuQ-MuLan: MuQ audio tower + xlm-roberta-base text tower, about 630M parameters (README says about 700M), trained contrastively on 130K h of music-text pairs with 10 s clips; zero-shot MagnaTagATune ROC-AUC 79.3 versus 78.2 for Google's MuLan (370K h), 75.9 for Microsoft CLAP 2023 and 73.9 for LAION-CLAP — [MuQ paper](https://arxiv.org/html/2501.01108v1); [MuQ repo](https://github.com/tencent-ailab/MuQ)
- Open release ("OpenMuQ" organisation on Hugging Face): MuQ-large-msd-iter (about 300M, trained on MSD, expected to trail the paper's in-house model) and MuQ-MuLan-large; code MIT, weights CC-BY-NC 4.0; 24 kHz input mandatory; fp32 advised to avoid NaNs — [MuQ repo](https://github.com/tencent-ailab/MuQ)

**OMAR-RQ (MTG-UPF, ACM Multimedia, October 2025)**
- Conformer encoders, base 90M and large 580M parameters, trained on about 330,000 h of music from 6.6M YouTube videos; variants at 15.6 Hz (mel input), 18.75 Hz and 25 Hz (waveform input, multi-feature targets) — [OMAR-RQ paper](https://arxiv.org/html/2507.03482v1)
- GTZAN beat F1 in the authors' own probe: MERT 0.868, MusicFM 0.847, OMAR-RQ 15.6 Hz base 0.783, 18.75 Hz multi-feature 0.833, 25 Hz 0.848, 25 Hz FSQ 0.855; structure frame accuracy MERT 0.393, MusicFM 0.635, OMAR-RQ base 0.647; chord accuracy MERT 0.609, MusicFM 0.644, OMAR-RQ 25 Hz FSQ 0.749 — [OMAR-RQ paper](https://arxiv.org/html/2507.03482v1)
- The authors' reading: beat tracking improves with temporal resolution (MERT's 75 Hz best, their 25 Hz models next), whereas tagging/structure prefer the low-rate mel models — [OMAR-RQ paper](https://arxiv.org/html/2507.03482v1)
- Licence: weights CC BY-NC-SA 4.0 (non-commercial), code AGPL-3.0 — [OMAR-RQ model card](https://huggingface.co/mtg-upf/omar-rq-multicodebook/blob/ab482276f369e9f9cfca3f9dba52ecc00e2b2cd2/README.md)

**Foundation encoders pushed on beat/downbeat with a trained head (2025-2026)**
- BeatFM (Fudan, arXiv August 2025): frozen-backbone baselines on GTZAN are MERT 87.3 beat / 74.8 downbeat and MusicFM 86.1 / 78.5; adding a multi-dimensional aggregation module plus DBN gives BeatFM(MERT) 89.5 / 76.7 and BeatFM(MusicFM) 89.1 / 79.6, against Beat This! quoted at 88.9 / 75.5 — [BeatFM](https://arxiv.org/html/2508.09790v2)
- HingeNet (same group, arXiv August 2025): a side network of 4.74M trainable parameters (1.4% of the backbone) reading every layer of a frozen model reaches 89.7 / 77.4 on MERT and 89.2 / 79.8 on MusicFM; plain LoRA only got 81.2 / 69.8 (MERT) and 80.6 / 68.7 (MusicFM), and plain adapters 73.4 / 64.9 and 77.3 / 65.5 — [HingeNet](https://arxiv.org/html/2508.09788v2)
- Reference specialist: Beat This! (JKU, ISMIR 2024) uses a 128-bin mel at 50 fps, about 20M parameters (2M small variant), 18 training datasets (4,556 tracks), no DBN; GTZAN 89.1 beat / 78.3 downbeat F1; trains in about 8 h on an RTX 2080 Ti — [Beat This!](https://arxiv.org/html/2407.21658v1)
- Masked-diffusion beat tracker (Moises, ISMIR 2026), still mel-only at 50 fps on the Beat This! backbone (about 25M per model): 89.7 beat / 79.5 downbeat F1, with downbeat continuity (CMLt) up from 67.3 to 76.4 without a DBN — [Foscarin et al. 2026](https://arxiv.org/pdf/2608.04624)

**Structure analysis with frozen encoders (Sony, arXiv December 2025)**
- Linear probe on Harmonix (2 Hz labels), boundary HR.5F / function accuracy without pooling: MusicFM-MSD 54.2 / 68.1, MusicFM-FMA 51.2 / 67.7, MERT-330M 45.4 / 63.8, MERT-95M 42.9 / 62.6, music-trained AudioMAE 43.9 / 61.0, AudioSet AudioMAE 36.6 / 59.7, OpenL3 38.3 / 58.1, PaSST 28.9 / 57.6, MULE 20.4 / 57.4; EnCodec and DAC sit around 23-24 HR.5F and 49-53 accuracy — [Toyama et al.](https://arxiv.org/html/2512.17209v1)
- The same paper's encoder table gives frame rate / input length: MusicFM 25 Hz / 30 s, MERT 75 Hz / 5 s, AudioMAE 6.25 Hz / 5-10 s, PaSST 20 Hz / 10 s, CLAP one vector per 10 s, PANNs-SED 3.125 Hz, OpenL3 1 Hz — [Toyama et al.](https://arxiv.org/html/2512.17209v1)
- Conclusions drawn there: masked-modelling SSL on music beats contrastive, supervised-tagging and codec representations for structure, and the 30 s context of MusicFM is the likely reason it leads — [Toyama et al.](https://arxiv.org/html/2512.17209v1)

**General-audio and speech-derived encoders**
- BEATs (ICML 2023) is a 90M ViT over 16x16 mel patches with an effective patch time resolution of 175 ms; OpenBEATs (CMU, 2025) re-implements it at 90M and 300M on about 20k h and reports only clip-level music tasks (GTZAN genre 88.1-89.1, NSynth pitch about 92.5) — [OpenBEATs](https://arxiv.org/pdf/2507.14129)
- Whisper-family encoders used inside audio LLMs emit 50 Hz features that are pooled to one token per 40 ms; a linear probe on NVIDIA's AF-Whisper gives GTZAN genre 91.37 but GiantSteps key only 40.56, versus 78.96 and 56.12 for MERT, i.e. speech-derived encoders keep semantics and lose low-level tonal detail — [Audio Flamingo 3](https://arxiv.org/pdf/2507.08128); [Music Flamingo appendix](https://arxiv.org/html/2511.10289v1)
- HuBERT retrained on music is a strong rhythm baseline (GTZAN beat 88.6) while data2vec retrained on music is not (68.2) — [MERT paper](https://arxiv.org/html/2306.00107v5)

**Efficiency / value-for-effort check**
- Ding and Lerch (arXiv November 2024) compared probing, full fine-tuning and six parameter-efficient methods on MERT-95M and MusicFM: for tempo estimation the foundation-model gain over a small from-scratch network was modest (GTZAN Acc1 0.845 best PETL versus 0.797 baseline), and for key a small from-scratch model was competitive; the authors question how useful current music foundation models are for such tasks — [Ding and Lerch](https://arxiv.org/html/2411.19371v1)

### Inferences
- For "where is the beat" at MIR tolerances, foundation features are no longer a differentiator: mel-only specialists trained on about 4.5k tracks match them. The measurable gain from MusicFM/MuQ-style models is in downbeat, section boundaries/labels and chords, which are exactly the "phrasing and structure" inputs a chart generator needs for pattern changes, break placement and difficulty pacing.
- BeatFM's "Beat This! 88.9 / 75.5" row matches the Beat This! variant trained only on the Hung et al. data (88.9 / 75.5 in the Beat This! paper), not its full system (89.1 / 78.3). The foundation-model margin on downbeats is therefore about 1.3-1.5 points over the full specialist, not 4.
- The 30 s context of MusicFM/MuQ versus MERT's 5 s is the most consistently cited reason for better downbeat/structure numbers; for charting, context length matters more than raw frame rate when the goal is phrase-level decisions.
- MuQ has no primary-source beat-tracking number; anyone citing "MuQ is SOTA on MARBLE" is citing a tagging/genre/key-heavy average.

### Gaps
- Could not fetch primary sources (search budget exhausted) for: MusiCNN, CLMR, MULE architecture details; Music2Vec / MAP-Music2Vec beyond the MARBLE beat score (68.2); M2D and M2D-CLAP; AudioMAE primary paper; MuLan primary paper; LAION-CLAP and MS-CLAP architecture/licence; CLaMP 3; SoniDo; Meta's 2025-2026 audio encoders; any "MERT v2" successor. I found no evidence either way on whether a larger MERT successor exists.
- Per-model beat/downbeat numbers for MuQ, OMAR-RQ, MusicGen and YuE under one protocol exist on the project page of Kanatas et al. (ISMIR 2026) but were not in the PDF text I could read.
- No source found reporting onset-detection or drum-transcription numbers for MusicFM, MuQ or OMAR-RQ.
- MusicFM weight licence is ambiguous on the repo page; Jukebox weight licence not checked.

---

## 2. The time-resolution problem: SSL frame rates versus millisecond chart timing, and where rhythm lives in the layers

### Takeaway
Encoder frames are 13-40 ms wide (160 ms+ for patch models) while chart events need a few ms, and no paper claims foundation features alone deliver that; the working recipes are (a) keep a 10 ms (or finer, or beat-synchronous) spectrogram path alongside the semantic features, (b) let the decoder emit times on a 10 ms or beat-fraction token grid and then snap to a tempo grid, and (c) fuse several encoder layers, because rhythm is read best from later-middle layers and is one of the few tasks where multi-layer fusion reliably beats the best single layer.

### Cited Findings

**Frame rates in practice**
- Native strides: MERT-v1 13.3 ms; MAP-Music2Vec 20 ms; MusicFM and MuQ 40 ms; OMAR-RQ 40-64 ms; AudioMAE 160 ms; BEATs patch 175 ms; Whisper-based LLM encoders 40 ms after pooling — [MARBLE paper](https://arxiv.org/html/2306.10548v4); [MuQ paper](https://arxiv.org/html/2501.01108v1); [OMAR-RQ paper](https://arxiv.org/html/2507.03482v1); [Toyama et al.](https://arxiv.org/html/2512.17209v1); [OpenBEATs](https://arxiv.org/pdf/2507.14129); [Audio Flamingo 3](https://arxiv.org/pdf/2507.08128)
- MusicFM's authors resample the 25 Hz sequence with adaptive average pooling to whatever the task needs; their README lists 50 Hz / 300 frames per 6 s for beat tracking, while the paper text describes beat probabilities every 50 ms [flag: README and paper disagree on 50 Hz versus 50 ms] — [MusicFM repo](https://github.com/minzwon/musicfm); [MusicFM paper](https://arxiv.org/pdf/2311.03318)
- At the 70 ms beat tolerance, cutting the token rate from 75 to 25 Hz did not reduce beat F1 (0.865 to 0.868) in MusicFM's controlled ablation, but OMAR-RQ's authors see beat F1 rise with rate across their own variants (0.783 at 15.6 Hz to 0.855 at 25 Hz) and credit MERT's 75 Hz for its 0.868 — [MusicFM paper via ar5iv](https://ar5iv.labs.arxiv.org/html/2311.03318); [OMAR-RQ paper](https://arxiv.org/html/2507.03482v1)

**What tolerances the chart literature actually uses**
- 25 ms onset matching in the October 2026 transfer-learning study (osu!, Clone Hero); under it, two human charts of the same song at adjacent difficulties agree at only 0.752 onset F1 (osu! standard) and 0.796 (taiko) — [An et al. 2026](https://arxiv.org/pdf/2610.14955)
- +/-100 ms with a per-song global offset search in STRUM (May 2026); only 89.0% of human-charted drum events lie within 100 ms of any detected audio onset, which caps recall near 0.89 — [STRUM](https://arxiv.org/html/2605.12135)
- ChartGenEval (2026) counts a note as "clean" if it is within 6 ms of the authored grid and shows that chart-only statistics cannot see a whole-chart shift of 15-60 ms, whereas an audio-anchored grid-phase estimate recovers injected shifts to within 3 ms on 169 of 170 charts — [ChartGenEval](https://arxiv.org/pdf/2607.12857)
- 1/8-beat tolerance (text also says 1/9 [flag]) in the maimai event-token paper (ICMR, June 2026) — [Zhang et al. 2026](https://arxiv.org/pdf/2607.09095)

**Approaches that recover fine timing**
- Dual-path fusion: Noise-to-Notes (Sony, arXiv September 2025) keeps a 10 ms mel path (44.1 kHz, hop 441) and adds MERT-330M layer-10 features through a separate transformer branch, with modality dropout (0.15 MERT, 0.30 spectrogram); in the 1-step ablation spectrogram-only scores E-GMD 86.77 / MDB 71.15 / IDMT 80.89, MERT-only 87.16 / 82.16 / 90.36, both 88.00 / 82.26 / 91.22 — [Noise-to-Notes](https://arxiv.org/html/2509.21739v2)
- Token grid plus snapping: Mapperatorinator quantises time events to 10 ms and then resnaps each to the nearest tick using snap divisors the model itself emits; training adds random offsets to time events to curb drift — [Mapperatorinator README (mirror)](https://worker-github.zxx930427.workers.dev/OliBomby/Mapperatorinator)
- Timing as a separate, ensembled problem: Mapperatorinator's "super timing" infers the whole-song timing 20 times and averages, aimed at variable-BPM songs — [Mapperatorinator README (mirror)](https://worker-github.zxx930427.workers.dev/OliBomby/Mapperatorinator)
- Beat-synchronous front-end: Yi et al. (ISMIR LBD 2023) set the mel hop to 1/48 beat and use beat-relative time tokens; removing the alignment collapsed micro-F1 on fine subdivisions (16th notes 64.0 to 47.6, 12ths 59.2 to 9.2, 32nds 21.5 to 3.27) and produced outputs whose time shift wandered — [Yi et al. 2023](https://arxiv.org/pdf/2311.13687)
- ITGPT (July 2026) samples 32 audio frames and predicts 48 positions per beat on top of a 10 ms multi-window STFT, again tying resolution to tempo rather than wall-clock — [ITGPT](https://arxiv.org/pdf/2607.14148)
- Tolerant training targets: Beat This! max-pools the loss over 7 frames and ignores negatives within +/-6 frames at 50 fps, then peak-picks; this is what lets a 20 ms-frame model learn from imprecise labels — [Beat This!](https://arxiv.org/html/2407.21658v1)
- External grid conditioning: "Silent Metronome" (Leiden, 2026) feeds beat phase, bar phase, tempo and metre as a separate conditioning channel to a codec-token accompaniment model; beat alignment rose from 0.133 to 0.432 and second-half drift fell from 14-16% to 3-5%, while auxiliary heads without the phase signal did nothing (0.133 to 0.141) — [Silent Metronome](https://arxiv.org/pdf/2609.07688)
- High-rate transcription encoders as an alternative feature source: MuScriptor's hidden states are 100 Hz (10 ms) and YourMT3+'s about 53 Hz, versus MERT's 75 Hz, in the chart-transfer study — [An et al. 2026](https://arxiv.org/pdf/2610.14955)
- In the maimai study Whisper-base beat MERT as a fine-tuned encoder (event F1 0.527 versus 0.502), which the authors partly attribute to temporal resolution; the paper's own frame-rate statements are inconsistent (about 50 Hz in one section, 40-50 ms for MERT in another) [flag] — [Zhang et al. 2026](https://arxiv.org/pdf/2607.09095)

**Which layers carry rhythm**
- Across 12 models and 15 tasks (UPF/Deezer, ISMIR 2026), masked encoders peak for tonal tasks at about 30% depth, semantic tasks at about 53% and beat/downbeat at about 64%; middle-layer default costs 2.1 points versus oracle and final-layer 4.3 — [Kanatas et al. 2026](https://arxiv.org/pdf/2608.14819)
- Beat tracking and chord recognition are the only tasks where a trained multi-layer fusion consistently beats the best single layer (+2.7 to +4.4 points for a convolutional fusion, up to about 10 for individual models); low temporal "curvature" of a layer's trajectory predicts good beat performance (rank correlation about -0.69 beat, -0.76 downbeat in masked models) — [Kanatas et al. 2026](https://arxiv.org/pdf/2608.14819)
- Tencent's layer study of MusicFM and MuQ (May 2025): best layers are usually in the first 6 (MusicFM) or first 9 (MuQ) of 12 and almost never the last; singer/instrument/pitch/key peak low, structure and genre high; a single chosen layer usually beats a learned weighted sum; no beat task was included — [Zhou et al. 2025](https://arxiv.org/html/2505.16306v1); [MuQ paper](https://arxiv.org/html/2501.01108v1)
- Layers people actually used: MERT-330M layer 6 of 24 for chart generation; layer 10 for drum transcription; layer 14 for structure; MusicFM layer 7 or 8; MuScriptor layer 19 of 24 — [An et al. 2026](https://arxiv.org/pdf/2610.14955); [Noise-to-Notes](https://arxiv.org/html/2509.21739v2); [Toyama et al.](https://arxiv.org/html/2512.17209v1); [MusicFM repo](https://github.com/minzwon/musicfm)
- Generative models also encode metre: probing work cited in a November 2026 paper found tempo and time signature in Jukebox and MusicGen hidden states (Wei et al. 2024; Zhao et al. 2026) and beats readable from MusicGen layers — [Fang, Wang, Fujinaga 2026](https://arxiv.org/pdf/2611.14971)

### Inferences
- A 10 ms decoder time token gives +/-5 ms quantisation error before snapping; with a correct tempo map, snapping removes it. So practical ms-accuracy in current systems comes from the tempo/offset estimate plus a grid, not from the encoder. The encoder's job is deciding which grid positions get events.
- The safest architecture for few-ms timing is therefore two-stream: a high-rate spectrogram or onset-strength stream (5-10 ms hop, or beat-synchronous) for localisation, and a 25-75 Hz foundation stream (later-middle layers, fused) for "what kind of moment is this". Noise-to-Notes is the one published ablation of exactly this, and the gain there is robustness on unseen recordings (+10 to +11 F1 out of domain), not in-domain precision.
- Whole-chart offset is a distinct failure mode (ChartGenEval, STRUM's +/-200 ms offset search). A generator can be internally perfect and still be 15-60 ms late everywhere; this needs an audio-anchored check.
- Human charts are not onset transcriptions (89% ceiling in STRUM; 0.75-0.80 human-human onset F1 at 25 ms across difficulties), so ms-level "accuracy" must be defined against the musical grid, not against a reference chart.

### Gaps
- No paper found that measures onset localisation error in ms (mean/percentile) for MERT, MusicFM or MuQ features, or that fine-tunes one of them at a higher frame rate.
- No published regression-offset head (frame + sub-frame offset) on top of a music foundation encoder was found.
- Frame rate after Mapperatorinator's convolutional front-end is not documented; a community "tiny" checkpoint config lists 16 kHz, n_fft 1024, hop 128 (8 ms hop by my arithmetic), 80 mels, 1024 encoder positions — [community config](https://huggingface.co/Tiger14n/tiny-nodist/blob/main/config.json) — but this is not the author's main model and the effective encoder stride is unverified.

---

## 3. Neural audio codecs and tokens as input representations

### Takeaway
Codec tokens are convenient (discrete, compact, LM-ready) but are the weakest input representation measured for music understanding: reconstruction codecs (EnCodec, DAC, WavTokenizer) probe far below SSL features on structure, key and genre, and the trend in codecs is toward lower frame rates (12.5-50 Hz, down to about 10.8 Hz latents) that work against timing. Only one chart paper uses them (frozen EnCodec in audio2chart), with no comparison against mel or SSL input.

### Cited Findings
- Frame rates: SoundStream 75 Hz; EnCodec 75 Hz at 24 kHz (150 Hz for the 48 kHz music model); DAC 75 Hz at 24 kHz and about 86 Hz at 44.1 kHz with 9 codebooks; WavTokenizer 75 or 40 Hz with a single 4096-entry codebook; X-Codec 50 Hz; YuE's tokenizer 50 Hz; SpeechTokenizer 50 Hz; BigCodec 80 Hz; Mimi 12.5 Hz with 8 codebooks; SemantiCodec listed as 50 Hz in one survey and token rate 100 in a benchmark [flag: differing conventions] — [Discrete Audio Tokens survey, 2025](https://arxiv.org/pdf/2506.10274); [AudioCodecBench, 2025](https://arxiv.org/html/2509.02349v2); [Yang, "A Unifying Perspective on Audio Generative Modeling", 2026](https://arxiv.org/pdf/2608.08667); [Toyama et al.](https://arxiv.org/html/2512.17209v1)
- Continuous latents are slower still: Stable Audio Open's VAE runs at 21.5 Hz with 64 channels (156M-parameter autoencoder), and Stable Audio 3 (May 2026) uses 256-dim latents at about 10.76 Hz (4096x downsampling) — [Stable Audio Open paper](https://arxiv.org/html/2407.14358v2); [Stable Audio 3](https://arxiv.org/html/2605.17991)
- Generation models inherit those clocks: MusicGen's EnCodec frames are 20 ms and Stable Audio's latent frames about 46 ms — [Fang, Wang, Fujinaga 2026](https://arxiv.org/pdf/2611.14971)
- Understanding quality, structure: EnCodec (all bitrates) and DAC score about 23-24 HR.5F on Harmonix boundaries versus 54.2 for MusicFM; the authors add that very high frame rates may themselves hurt boundary detection — [Toyama et al.](https://arxiv.org/html/2512.17209v1)
- Understanding quality, MARBLE-style probes (2025): key accuracy about 0.09-0.10 for DAC/EnCodec/WavTokenizer versus about 0.45 for semantically distilled X-Codec and YuE; GTZAN genre 0.42-0.58 versus 0.66-0.70; NSynth pitch 0.44-0.55 versus about 0.90; no rhythm task is included [flag: extraction mapped columns by position] — [AudioCodecBench](https://arxiv.org/html/2509.02349v2)
- Understanding quality, discrete versus continuous: on music genre classification a continuous SSL baseline scores 87.00% against 70.33% for the best EnCodec setting, and adding codebooks made it worse (54.67% at 8, 39.67% at 32) — [Discrete Audio Tokens survey](https://arxiv.org/pdf/2506.10274)
- Codec tokens were also inferior as SSL training targets: EnCodec targets averaged 75.3 on MARBLE versus 76.8 for the much simpler Mel-RVQ — [MuQ paper](https://arxiv.org/html/2501.01108v1)
- 2026 modelling view: residual codebooks order capacity, not meaning; frame rate fixes sequence length and serial cost; variable-rate tokenisers remove the regular clock and thereby complicate positional encoding — [Yang 2026](https://arxiv.org/pdf/2608.08667)
- Use in charting: audio2chart (arXiv November 2025) sums learned embeddings of frozen EnCodec codes, downsamples with a 1-D conv to a 20 or 40 ms chart grid and cross-attends from an autoregressive decoder (25M and 227M variants, about 10,000 chart-audio pairs); audio conditioning lifts non-pad accuracy from 0.715 to 0.741 at 20 ms and 0.723 to 0.753 at 40 ms; the 40 ms grid forced dropping about 1% of Expert samples whose notes are closer than the grid — [audio2chart](https://arxiv.org/html/2511.03337v1)
- ITGPT's step-selection model learns its own 4-codebook RVQ over a conv front-end rather than importing a pretrained codec — [ITGPT](https://arxiv.org/pdf/2607.14148)

### Inferences
- Pros for charting: fixed-rate discrete tokens interleave naturally with chart tokens in one decoder-only LM; MIT-licensed codecs exist; 75-86 Hz acoustic codecs have a finer clock than MusicFM/MuQ.
- Cons: acoustic tokens encode waveform detail, not musical function, so the chart model must learn beat/phrase abstractions from scratch from limited chart data; multi-codebook depth multiplies sequence length; low-rate "semantic" codecs (12.5-50 Hz) trade away the very resolution charting needs. Measured evidence (structure, key, genre) says an SSL encoder or a plain mel front-end is the better conditioning signal.
- If codec tokens are used at all, a semantically distilled 50 Hz codec (X-Codec/YuE family) plus a separate high-rate onset feature is the defensible combination; nobody has published that for charts.

### Gaps
- No primary-source fetch of SoundStream, EnCodec, DAC, WavTokenizer, X-Codec, Mimi or MuCodec papers; figures above are from 2025-2026 surveys/benchmarks. MuCodec was not covered by any source I reached.
- Licences of EnCodec and DAC weights were not verified in this session.
- No study found that evaluates codec tokens on beat tracking, onset detection or transcription.

---

## 4. Generative sequence-modelling paradigms that transfer to charting

### Takeaway
The dominant, best-evidenced recipe in 2025-2026 is MT3/Whisper-style "spectrogram in, timed event tokens out" with 10 ms time tokens, metadata prefix tokens for difficulty/style, classifier-free guidance, and heavily overlapped sliding windows that prefill the decoder with already-generated events; diffusion appears as a full generator for grid-like charts (Mug Diffusion), as a refiner (osu-diffusion inside Mapperatorinator) and as a few-step transcriber (Noise-to-Notes), and masked/iterative decoding has just been shown to fix sequence coherence in beat tracking.

### Cited Findings

**Seq2seq audio-to-event (MT3 lineage)**
- MT3 (Google, ICLR 2022): T5-small-style encoder-decoder (text says about 60M parameters, a table says 93.7M [flag]); 2.048 s non-overlapping mel segments; output vocabulary of instrument, note, on/off, drum, tie and 205 time tokens at 10 ms absolute within the segment; mixing six datasets raised low-resource onset+offset F1 by up to about 260%; larger models overfit — [MT3](https://arxiv.org/pdf/2111.03017)
- YourMT3+ (QMUL, MLSP 2024): about 30-46M parameters, PerceiverTF encoder with mixture-of-experts, multi-channel decoder that masks loss for unannotated instruments, cross-dataset stem mixing; ENST drum onset F1 up to 90.61; under 10% F1 on non-main pop instruments — [YourMT3+](https://web3.arxiv.org/pdf/2407.04822v2)
- MuScriptor (Kyutai / Mirelo / IRCAM, ISMIR 2026): decoder-only transformer in 60M / 100M / 300M / 1.3B sizes that takes a 5 s, 100 Hz, 512-bin mel as prefix and emits MT3-style tokens; trained on about 1.45M synthesised MIDI files plus 170,000 real recordings (over 11,000 h) and RL post-training; 1.3B model scores onset F1 60.4 / drums onset F1 50.2 / multi-instrument F1 48.2 on its own real-music test set versus 32.5 / 41.4 / 21.9 for YourMT3+; classifier-free guidance is part of inference — [MuScriptor](https://arxiv.org/pdf/2607.08168)

**Whisper-style encoder-decoder with time tokens for charts**
- Mapperatorinator (osu!, all four modes): a 219M-parameter wrapper around the Hugging Face Whisper model class with custom input embeddings and loss; mel frames in, event tokens out only where hit objects occur; times quantised to 10 ms and positions to a 32-pixel grid (v32 adds a refinement token for 2-pixel precision); tokens also cover hitsounds, slider velocity, new combos, timing points, kiai and scroll speed; the author preferred it to T5 for speed and accuracy — [Mapperatorinator README (mirror)](https://worker-github.zxx930427.workers.dev/OliBomby/Mapperatorinator); [Mapperatorinator2 fork](https://github.com/Tiger14n/Mapperatorinator2)
- Conditioning: gamemode, star-rating difficulty, mapper ID, year, descriptor tags are placed before the start token and randomly replaced by "unknown" in training so any subset can be omitted; `cfg_scale` above 1 strengthens mapper/descriptor adherence and enables negative descriptors — [Mapperatorinator README (mirror)](https://worker-github.zxx930427.workers.dev/OliBomby/Mapperatorinator)
- Long-context handling: 8.192 s window in the original README (16.4 s in the v32-era fork), windows overlap 90%, the decoder is prefilled up to 50% with previous output, the last 40% of each window is reserved for the next, so every token sees at least 4 s of earlier tokens and 3.3 s of future audio — [Mapperatorinator README (mirror)](https://worker-github.zxx930427.workers.dev/OliBomby/Mapperatorinator); [Mapperatorinator2 fork](https://github.com/Tiger14n/Mapperatorinator2)
- As of October 2026 an academic paper notes that no evaluation of Mapperatorinator has been published — [An et al. 2026](https://arxiv.org/pdf/2610.14955)
- The 2026 transfer-learning study uses 5 s segments, 500 timestamp tokens about 10 ms apart, vocabularies of 509-606 tokens, decoders of 4-25M+ parameters, with star rating and game mode as conditions — [An et al. 2026](https://arxiv.org/pdf/2610.14955)
- Tab Hero (Clone Hero guitar/bass, about 150M parameters, MIT): mel at 22.05 kHz / hop 256 through a 4x-downsampling conv stack (about 46 ms per encoder frame), decoder emits 4-token note quads with 10 ms time-delta bins and 50 ms duration bins; difficulty and instrument embeddings — [Tab Hero model card](https://huggingface.co/MattGroho/tab-hero/blob/main/README.md)
- Event-token maimai model (ICMR 2026): Whisper-base or MERT encoder fine-tuned jointly with a 12-layer decoder; tokens alternate beat-shift (1/8 beat units) and event type over 80-beat excerpts; BPM, skill rating and difficulty tier are broadcast onto encoder frames; event F1 0.527 versus 0.298 (GenéLive!) and 0.254 (DDC) retrained as frame classifiers; observed failures are phase drift over long beat-shift runs, low event diversity at high difficulty and physically conflicting actions — [Zhang et al. 2026](https://arxiv.org/pdf/2607.09095)

**Hierarchical / two-stage transformers**
- ITGPT (July 2026): placement model with a six-level hierarchy (beat, bar, 4-bar phrase, 8-bar phrase, then global self-attention) and a selection model that attends to up to 500 previous steps with FiLM conditioning on BPM and difficulty; placement F1 0.7801 versus 0.7033 (DDC-L) and 0.5006 (DDC) at threshold 0.5, max-F1 0.8022 versus 0.7754 for "GOCT", an osu!-pretrained transformer baseline (I take this to be Yi et al.'s 2023 model, whose project URL contains "goct" [flag: identification is mine]); removing the hierarchy drops F1 to 0.7490; Beginner-level F1 0.555 versus 0.238 for DDC; placement takes 0.06 s per chart — [ITGPT](https://arxiv.org/pdf/2607.14148)
- Beat Saber Automapper (project page, April 2026): shared audio encoder trained from scratch, then onset stage (TCN + transformer), an 8-layer autoregressive note decoder over a 183-token vocabulary with flow and ergonomics losses, and a lighting decoder; every stage sees difficulty, genre and per-frame song-structure embeddings (section id, section progress, energies); no quantitative results published — [Beat Saber Automapper](https://kwoolford.github.io/project/beatsaber-automapper/)

**Diffusion / flow-style and masked generation**
- Mug Diffusion: Stable-Diffusion-derived latent diffusion over 4-key vertical-scroll charts conditioned on audio; controls for star rating / Etterna MSD difficulty, style (ranked osu!, Malody), long-note ratio and pattern families (stream, jumpstream, chordjack, etc.); about 30 s on a 4 GB RTX 3050 Ti for four charts of a 3-minute song; no paper — [Mug Diffusion repo](https://github.com/Keytoyze/Mug-Diffusion)
- Diffusion as refiner: Mapperatorinator runs a modified osu-diffusion restricted to the last 10% of the noise schedule to polish object coordinates, recomputing slider ends at each step; timing stays with the autoregressive model — [Mapperatorinator README (mirror)](https://worker-github.zxx930427.workers.dev/OliBomby/Mapperatorinator)
- Noise-to-Notes: denoises Gaussian noise into onset+velocity rolls for 7 drum classes at 10 ms, about 50M parameters, decoder borrowed from the EDGE dance model; 1 step already gives E-GMD F1 88.00, 10 steps 89.68 (gains saturate near 10); an annealed pseudo-Huber loss was needed (MSE gave 85.55 with velocity 66.14); the same model does refinement of an existing transcript and inpainting of masked spans; 0.163 s per 5 s clip at 1 step — [Noise-to-Notes](https://arxiv.org/html/2509.21739v2)
- Masked discrete diffusion for beats (ISMIR 2026): iteratively unmasking beat/downbeat tokens with peak-picking between steps cuts consecutive-downbeat errors per track from 0.25 to 0.02 and tempo-octave jumps from 0.75 to 0.119 in 8 steps, at S-times inference cost — [Foscarin et al. 2026](https://arxiv.org/pdf/2608.04624)
- BeatLearning: BERT-like masked encoder over 100 ms chunk tokens (events quantised to 10 ms inside each chunk) decoded left-to-right while seeing future audio; osu! only, taps only — [BeatLearning repo](https://github.com/sedthh/BeatLearning)
- Classifier-free guidance carries over from adjacent fields unchanged: EDGE drops conditioning 25% of the time and finds guidance weight 2 raises fidelity and lowers diversity; DanceMosaic found music-guidance scale 1 best — [EDGE](https://ar5iv.labs.arxiv.org/html/2211.10658); [DanceMosaic](https://arxiv.org/pdf/2504.04634)

**Generative models as rhythm analysers**
- A frozen MusicGen-small with a trained audio-conditioning adapter, asked to generate a click/percussion track that is then read by a TCN+DBN, reaches about 0.85 beat F1 on GTZAN (below Beat This! on F1 and CMLt, above on AMLt) and degrades least when drums are removed; training without autoregressive context collapsed validation F1 to 0.31 — [Fang, Wang, Fujinaga 2026](https://arxiv.org/pdf/2611.14971)

**Evaluation caveats for generative charting**
- Likelihood and self-similarity can reward failure: rewriting charts into common patterns lowered LM perplexity by about 36-37% and loop collapse raised self-similarity by 62%; the 2026 evaluation paper profiles Mapperatorinator v32, TaikoNation, DDC, GenéLive! and AutoOsu descriptively rather than ranking them — [ChartGenEval](https://arxiv.org/pdf/2607.12857)
- Degeneracy rates in the maimai model: extreme density 2.1% and loop collapse 0.4% with full conditioning, 5.9% and 4.3% without audio — [Zhang et al. 2026](https://arxiv.org/pdf/2607.09095)

### Inferences
- What these paradigms add over DSP onset-picking pipelines is joint modelling of "when" and "what" with memory: prefilled decoder context and hierarchical encoders are what produce consistent patterning across phrases, and prefix/FiLM conditioning plus CFG is what makes one model emit Beginner-to-Expert charts or a particular mapper's style.
- Diffusion suits representations that are fixed-size grids (lane x time rolls, coordinates); autoregressive tokens suit sparse, variable-length event lists with exact time tokens. A hybrid (AR for timing/events, diffusion or masked refinement for spatial attributes and global consistency) is what the most mature open system already does.
- The masked-diffusion beat result is directly relevant to charts: iterative unmask-and-commit is a cheap way to enforce global regularity (no doubled downbeats, no tempo jumps) without a hand-built DBN, and could be applied to chart grids.
- Because the engine accepts any representation, the highest-leverage choice is beat-relative time tokens on a known tempo map (Yi et al., ITGPT, maimai paper) with absolute-ms fallback for unsnapped events.

### Gaps
- osu-diffusion and osuT5 primary repos, and any flow-matching chart generator, were not reachable; I found no published flow-matching-over-chart work in the pages fetched.
- The AAAI AIIDE paper "Time-based Chart Partitioning: Improving Local Coherency in Rhythm Game Chart Generation" exists ([link](https://ojs.aaai.org/index.php/AIIDE/article/view/36808)) but the page was bot-blocked; contents unverified.
- No decoder-only LM over interleaved audio tokens + chart tokens has been published as far as the fetched material shows (audio2chart uses cross-attention).
- Mug Diffusion's architecture internals, dataset size and time resolution are only in images / external pages.

---

## 5. Music-to-dance generation as an analogous problem

### Takeaway
Dance generation has already run the experiment charting needs: swapping hand-crafted audio descriptors for frozen foundation features (Jukebox) was the largest quality lever, CFG gives a fidelity/diversity dial, overlapping windows with enforced agreement handle long songs, and a "beat alignment" score saturates and stops discriminating once outputs are good, so physical-plausibility metrics and human preference had to take over.

### Cited Findings
- EDGE (Stanford, CVPR 2023; the Jukebox-MIR first author is a co-author): 49M-parameter transformer diffusion over 5 s, 30 FPS pose sequences with cross-attention to frozen Jukebox features downsampled to 30 FPS; trained on AIST++ (1,408 sequences) in 16 h on 4 A100s — [EDGE](https://ar5iv.labs.arxiv.org/html/2211.10658)
- On unseen "in-the-wild" music the full model beat the variant without Jukebox features in 83.3% of human comparisons (Elo 1747 versus 1603) — [EDGE](https://ar5iv.labs.arxiv.org/html/2211.10658)
- Metrics on AIST++: beat alignment 0.27 (guidance 1) and 0.26 (guidance 2) versus 0.23 Bailando, 0.22 FACT and 0.24 for real dances; because the model exceeds ground truth, the authors argue the score loses meaning near human quality; FID variants rated real data worse than generated — [EDGE](https://ar5iv.labs.arxiv.org/html/2211.10658)
- Physical plausibility: a contact-consistency loss halves the physical foot-contact score (1.5363 versus 3.0806) and wins 61.8% of plausibility comparisons; Bailando's outputs let bone lengths vary by up to +/-20% — [EDGE](https://ar5iv.labs.arxiv.org/html/2211.10658)
- Long-form: generate overlapping 5 s clips in a batch and force the 2.5 s overlaps to agree by interpolation at each denoising step; the authors concede no very-long-range choreographic structure — [EDGE](https://ar5iv.labs.arxiv.org/html/2211.10658)
- Editing for free: masked denoising gives in-betweening, continuation and joint-wise constraints without retraining — [EDGE](https://ar5iv.labs.arxiv.org/html/2211.10658)
- Cost of the feature choice: pre-computing Jukebox features for AIST++ takes about 24 h and about 50 GB; code is MIT — [EDGE repo](https://github.com/Stanford-TML/EDGE)
- DanceMosaic (UNC Charlotte, arXiv April 2025): masked generative motion model with a ControlNet-like music adapter still fed by frozen Jukebox (4800-dim) features; AIST++ foot-contact score 1.2675 versus 1.5363 for EDGE, beat alignment 0.2400 versus 0.2334; 0.8 s runtime versus 2.27 s; removing music gives the worst FID; no encoder comparison was run — [DanceMosaic](https://arxiv.org/pdf/2504.04634)
- Noise-to-Notes reuses EDGE's decoder for drum transcription, a direct instance of dance-model machinery moving to music event generation — [Noise-to-Notes](https://arxiv.org/html/2509.21739v2)

### Inferences
- Transferable lessons: (1) frozen foundation features mainly buy generalisation to music unlike the training set, which is the chart generator's real deployment condition; (2) add explicit playability constraints as losses or post-checks (hand/foot travel, simultaneous-press limits, minimum gaps) the way dance adds contact consistency — the maimai paper's "physically conflicting actions at high BPM" failure is the chart analogue; (3) do not optimise or report a beat-alignment-style score alone; (4) overlap-and-agree is a ready-made long-song strategy for diffusion chart models; (5) inpainting gives "regenerate bars 33-40 only" editing.
- Dance needs about 30 FPS; charts need 100-1000 Hz effective timing, so Jukebox-at-30-FPS conditioning is far too coarse to copy literally.

### Gaps
- Primary papers for AIST++/FACT and Bailando were not fetched; their numbers above are as reported in EDGE and DanceMosaic.
- No dance paper comparing Jukebox against MERT/MusicFM/MuQ features was found in the fetched set (the search that would have covered this was not executed).

---

## 6. Audio-language LLMs and music-understanding LLMs: can they do timing-precise work?

### Takeaway
No. Every benchmark through November 2026 shows audio LLMs failing at dense, precise temporal output: single-digit-to-low-twenties beat F1 against 88+ for specialists, timestamp tolerances measured in seconds, and collapse onto round numbers; they are usable for coarse, global descriptors (tempo roughly, key, genre, section narrative) and as planners or critics around a dedicated timing model. I found no published work in which a general LLM writes a rhythm-game chart.

### Cited Findings

**Direct beat-tracking evidence**
- CMI-Bench (arXiv June 2025) recast MIR tasks as instructions for 11 audio LLMs. Beat F-measure on GTZAN / Ballroom: Qwen-Audio 23.69 / 21.96 (best), SALMONN 11.49 / 14.97, Qwen2-Audio 7.50 / 7.12, Audio Flamingo 3.96 / 4.69, MU-LLaMA 0.71 / 0.22, MusiLingo, LTU, GAMA, Pengi about 0; supervised references 88.3 / 96.8. Downbeat: best 10.21 / 10.68 versus 54.1 / 94.1 — [CMI-Bench](https://arxiv.org/html/2506.12285v2)
- The best scorer sometimes simply echoed the in-prompt example; melody extraction (best 5.06 versus 72.3) and key (best 8.28 versus 74.3) fail similarly; the authors point to scant exposure to densely time-supervised audio tasks — [CMI-Bench](https://arxiv.org/html/2506.12285v2)

**Temporal grounding benchmarks (2026)**
- MusTBench (SNU / Sony, May 2026; 1,264 expert-validated QA items over 517 songs) scores instrument entry/exit times with a 3-second hit window: Gemini 2.5 Flash 60.0 onset / 71.5 offset, Qwen3-Omni 62.5 / 9.5, Music Flamingo 53.0 / 24.0, Gemini 3 Pro offset 44.5, GPT Audio 21.5 / 1.5; offsets collapse to anchors such as 120 s or 180 s and some answers exceed the track length; a fine-tuned Qwen2.5-Omni with a MERT-adapted encoder and RL ("MUST") lifts the total from 24.3 to 44.1 — [MusTBench](https://arxiv.org/html/2605.29300v2)
- TAG-Bench (Alibaba, September 2026; 1,750 queries, 149.5 h, 21 systems): best mIoU 31.2 (FireRedAudio), Gemini-3.1-Pro 26.4, Audio Flamingo 3 8.7; midpoint error 34.3 s, 61.2 s and 144.7 s respectively; nine systems under 5 mIoU; no system finds more than 13.2% of multi-occurrence counts — [TAG-Bench](https://arxiv.org/pdf/2609.01542)
- "Heard but Not Said" (SNU, 2026): seven open LALMs asked for start/end seconds of a musical moment all score at or below chance (R@1 at IoU 0.5 between 0.004 and 0.072 versus chance 0.098); scoring 2 s windows with yes/no logits recovers some signal (up to 0.279 versus chance 0.100) — [Shin 2026](https://arxiv.org/pdf/2610.29256)
- "When Sounds Turn Heads" (KAIST, 2026): a few attention heads localise a queried sound better than the model's stated answer; re-scoring candidate timestamps with those heads raises mIoU from 0.07-0.36 to 0.48-0.56, but candidates sit on a 0.5 s grid and encoder positions are 40 ms — [Woo et al. 2026](https://arxiv.org/pdf/2611.25960)

**Rhythm perception without timestamps**
- MUSE (NYU / QMUL, October 2025; 200 human participants): Gemini 2.5 Pro matches untrained listeners on rhythm matching (96.67% versus 92.90%) but trails musicians on syncopation (69.49% versus 92.30%) and metre identification (46.67% versus 73.30%, chance 33%); Qwen2.5-Omni and Audio Flamingo 3 are at chance on these; chain-of-thought lowered rhythm scores — [MUSE](https://arxiv.org/pdf/2510.19055)
- MusICA-MetaBench (Charles University, July 2026): on score-derived multiple-choice questions Gemini 3.1 Pro leads (59.0%), others 39-46% against 20% chance, and all models do worst from audio (31% for the leader on a second set versus 75% from symbolic ABC) — [MusICA-MetaBench](https://arxiv.org/pdf/2607.06015)
- MUB (October 2026) releases 500 identity-masked tracks with tempo, key, metre and section labels but has not yet evaluated any LLM; its DSP baseline hits tempo within 4% on 53.6% of tracks — [MUB](https://arxiv.org/pdf/2610.22989)

**Model facts relevant to timing**
- LLark (Spotify, ICML 2024): 12B total, frozen Jukebox layer-36 features mean-pooled to 10 Hz (100 ms), Llama-2-7B, 25 s limit; training text was synthesised from madmom-style tempo, key, chord and beat-grid annotations; zero-shot GiantSteps tempo Acc2 0.86 versus 0.925 specialist; swapping Jukebox for CLAP degraded every understanding task; weights not released for licensing reasons — [LLark](https://arxiv.org/pdf/2310.07160)
- Audio Flamingo 3 (NVIDIA, July 2025): Whisper-large-v3-derived encoder, 50 Hz pooled by 2, Qwen-2.5-7B, up to 10 minutes; MuChoMusic 47.4, MMAU-music 73.95-74.47; research-only release — [Audio Flamingo 3](https://arxiv.org/pdf/2507.08128)
- Music Flamingo (NVIDIA, November 2025; ICLR 2026): AF3 backbone with 40 ms audio tokens, rotary time embeddings keyed to absolute timestamps, context for about 20-minute songs, trained on about 5.2M music caption/QA items whose metadata came from madmom (beats), essentia (key), Chordino (chords); MuChoMusic 74.58 (next best listed 52.10), MMAU-music 76.83, MMAR-music 48.66; qualitative tempo answers often land on half/double tempo; no beat-tracking or timestamp accuracy is reported; research-only licence intended — [Music Flamingo](https://arxiv.org/html/2511.10289v1); an ICLR 2026 poster listing with the same title appeared in search results but was not opened: [ICLR 2026 listing](https://iclr.cc/virtual/2026/poster/10009489)
- The 2024 survey of music foundation models already flagged fine temporal granularity (onset, pitch) as an obstacle to one general-purpose model — [Ma et al. survey](https://arxiv.org/pdf/2408.14340v3)

**LLMs and chart generation**
- A targeted search for LLM- or agent-written rhythm-game charts returned no research paper; the only chart-related hit was ChartGenEval, where "LM" means a small pattern language model used inside the evaluator, not a general LLM generating charts — [ChartGenEval](https://arxiv.org/pdf/2607.12857)
- The nearest design is hand-engineered rather than LLM-driven: Beat Saber Automapper describes an overnight "auto-researcher" harness scoring training runs on playability and style closeness — [Beat Saber Automapper](https://kwoolford.github.io/project/beatsaber-automapper/)

### Inferences
- Token clocks of 40-100 ms, 0.5 s answer grids and 3 s tolerances put audio LLMs two to three orders of magnitude away from chart timing. The failure is architectural and data-related (no dense temporal supervision), and one paper shows the information is partly present internally but not verbalised.
- Sensible roles for an LLM in a charting system: produce song-level conditioning (genre, mood trajectory, rough section narrative, difficulty rationale) that a chart decoder consumes as prefix tokens; write or edit chart text when given an explicit beat/onset/section table extracted by specialist models (the LLark and Music Flamingo training pipelines themselves rely on madmom/essentia for that); critique or tag generated charts. All timing should come from the specialist path.
- Notably, the labs building music LLMs use classical beat trackers to create their training labels — an implicit admission of where precision lives.

### Gaps
- Not fetched: MuChoMusic, MMAU, MMAR primary papers; Qwen-Audio/Qwen2-Audio/Qwen2.5-Omni/Qwen3-Omni technical reports; SALMONN; ChatMusician; MU-LLaMA; Gemini and GPT-4o audio documentation (so no verified audio token rates for Gemini/GPT). Numbers for those models above are as reported by third-party benchmarks.
- CMI-Bench's venue and the exact beat-output prompt/parse format were not in the portion read.
- Absence of LLM-written-chart research is based on one search plus the related-work sections of 2026 chart papers; hobby projects may exist that I did not find.

---

## 7. Multi-task music-understanding models from one backbone

### Takeaway
One backbone can now supply beats, downbeats, sections, chords, key and (separately) multi-instrument notes, which removes most hand-tuned DSP stages; the evidence favours either a small specialised multi-task network (All-In-One, 300K parameters on demixed stems) or one frozen foundation encoder with per-task heads (MusicFM-style), while general transcription models remain too weak on real pop mixes to be the only source of events.

### Cited Findings
- All-In-One (KAIST, WASPAA 2023): Demucs splits audio into four stems, then an 11-block transformer with dilated neighbourhood attention (receptive field up to about 82 s) jointly predicts beats, downbeats, segment boundaries and section labels with about 300K parameters; Harmonix 8-fold: beat F1 0.958, downbeat 0.915, boundary HR.5F 0.660, label PWF 0.738 — [All-In-One](https://arxiv.org/pdf/2307.16425)
- Its ablations: dropping demixing costs 0.007 beat, 0.017 downbeat, 0.046 boundary and 0.024 label; dropping the segmentation task costs 0.003 beat and 0.005 downbeat; beats, downbeats and boundaries help each other, section labelling does not benefit — [All-In-One](https://arxiv.org/pdf/2307.16425)
- MusicFM as a universal frozen backbone: one 330M encoder with shallow heads gives beat 0.868, downbeat 0.804, chord 0.714, structure accuracy 0.726 / HR.5F 0.699, key 0.674, tagging mAP 0.488; fine-tuning lifts chord to 0.807, HR.5F to 0.740 and key to 0.715, exceeding then-current task-specific systems on downbeat, chord, structure and tagging but not beat (0.887) or key (0.746) — [MusicFM paper](https://arxiv.org/pdf/2311.03318)
- The MusicFM authors still decode downbeats with madmom's DBN, and the 2025 beat add-ons (BeatFM, MARBLE protocol) also keep a DBN, so a classical post-processor survives in most foundation-model pipelines — [MusicFM paper](https://arxiv.org/pdf/2311.03318); [BeatFM](https://arxiv.org/html/2508.09790v2); [MARBLE paper](https://arxiv.org/html/2306.10548v4)
- Post-processors are themselves being replaced or lightened in 2026: masked diffusion removes the DBN with better continuity; CASM (a semi-Markov selector over activation peaks at 50 fps) adds 0.3 F1 and 0.8-3.6 continuity points to Beat This! without retraining — [Foscarin et al. 2026](https://arxiv.org/pdf/2608.04624); [CASM](https://arxiv.org/pdf/2610.09318)
- OMAR-RQ's single model family is evaluated on tagging, pitch, chord, beat, structure and difficulty estimation, with different variants winning different families (mel/low-rate for semantic, waveform/25 Hz for pitch, chord, beat) — [OMAR-RQ paper](https://arxiv.org/html/2507.03482v1)
- Multi-task transcription: MT3 showed one token vocabulary can cover many instruments and drums, MuScriptor scaled that to 1.3B parameters and 11,000+ h of real audio yet still reaches only about 60 onset F1 and 50 drum-onset F1 on real multi-instrument music — [MT3](https://arxiv.org/pdf/2111.03017); [MuScriptor](https://arxiv.org/pdf/2607.08168)
- Counter-example favouring pipelines for a specific game: STRUM chains Demucs six-stem separation, librosa tempo with +/-5 BPM grid refinement, per-instrument CRNN onset detectors, pYIN pitch and Whisper word timestamps, and reports drums F1 0.838 at +/-100 ms but lane accuracy only about 0.20 for guitar/bass; several hand-built stages had no measurable effect in ablation — [STRUM](https://arxiv.org/html/2605.12135)

### Inferences
- A practical "analysis bundle" for charting can be two models instead of a DSP chain: a beat/downbeat tracker (Beat This!-class or a foundation model with a fusion head) and a structure/chord/key head on a 30 s-context encoder; transcription-model hidden states are then used as features rather than as trusted note output.
- Source separation is the one "classical" stage that keeps paying off (All-In-One ablation; STRUM's design), especially for drum-driven charting.
- Multi-task gains are real but small for beats (+0.003 to +0.005); the argument for a unified model is engineering simplicity and shared long-context features, not accuracy.

### Gaps
- No unified 2025-2026 model that outputs beats, downbeats, structure, chords and note transcription together from one set of weights was found in the fetched material.
- Fine-tuned MusicFM multi-task checkpoints are not released; All-In-One's frame rate and licence were not confirmed.
- SongFormer-style 2025 structure models and any MuQ-based structure/beat systems were not reached.

---

## 8. Evidence on pretrained features for chart generation specifically

### Takeaway
Direct evidence finally exists (October 2026): with identical decoders, frozen pretrained encoders beat a same-architecture encoder trained from scratch on about 93 h of osu! audio, a transcription-pretrained encoder (MuScriptor) is best, MERT is roughly tied with a tiny mel C-LSTM, and full encoder fine-tuning overfits; other papers show Whisper > MERT when fine-tuned (maimai), audio > no audio for frozen EnCodec tokens (Clone Hero), and that cross-game pretraining helps small datasets only when charting conventions match.

### Cited Findings

**Controlled encoder comparison (An, Pruyne, Donahue, Jeong; Sogang / CMU; arXiv 10 October 2026)**
- Data: osu! standard 2,111 songs / 8,687 charts, taiko 1,845 / 7,734, mania 1,955 / 6,268 (92.6 h of audio across the three), Clone Hero 2,782 songs / 2,782 charts (210.6 h) — [An et al. 2026](https://arxiv.org/pdf/2610.14955)
- Setup: encoder frozen; only a linear projection + LayerNorm (0.3-1.6M parameters) and a Transformer decoder are trained; event F1 requires onset within 25 ms and correct note type — [An et al. 2026](https://arxiv.org/pdf/2610.14955)
- osu! standard, onset F1 / event F1 / type accuracy: MuScriptor 0.657 / 0.433 / 0.653; MERT 0.651 / 0.420 / 0.639; C-LSTM on log-mel, from scratch (0.7M) 0.654 / 0.420 / 0.637; YourMT3+ 0.617 / 0.388 / 0.622; from-scratch Transformer with MuScriptor's architecture (240M trained) 0.541 / 0.323 / 0.591 — [An et al. 2026](https://arxiv.org/pdf/2610.14955)
- osu! taiko: MuScriptor 0.746 / 0.403 / 0.538; MERT 0.751 / 0.402 / 0.534; C-LSTM 0.743 / 0.391 / 0.524; YourMT3+ 0.716 / 0.370 / 0.514; scratch Transformer 0.707 / 0.367 / 0.516 — [An et al. 2026](https://arxiv.org/pdf/2610.14955)
- Human reference: charts of the same song at adjacent difficulties agree at 0.752 onset F1 / 0.549 event F1 (standard) and 0.796 / 0.580 (taiko) — [An et al. 2026](https://arxiv.org/pdf/2610.14955)
- Fine-tuning the whole encoder overfit in preliminary runs; a wider 11.4M C-LSTM did no better than the 0.7M one — [An et al. 2026](https://arxiv.org/pdf/2610.14955)
- Cross-game transfer to the smallest set (mania): mania-only event F1 0.492; jointly with osu! standard + taiko 0.506 (onset F1 0.728 to 0.738, tap F1 0.599 to 0.612, but hold start/end F1 fell from 0.122 / 0.072 to 0.099 / 0.056 and NLL worsened); jointly with Clone Hero 0.482. The authors read this as transfer depending on shared charting style and music coverage — [An et al. 2026](https://arxiv.org/pdf/2610.14955); [alphaXiv record](https://www.alphaxiv.org/abs/2610.14955)
- The paper's own summary of prior art: no earlier work compared a pretrained encoder with one trained from scratch; the Whisper-versus-MERT study changed architecture and pretraining together; audio2chart only compared against no audio — [An et al. 2026](https://arxiv.org/pdf/2610.14955)

**Other chart papers touching pretrained components**
- maimai (ICMR, June 2026; 4,187 levels over 1,018 songs): jointly fine-tuned Whisper-base 0.527 event F1 versus MERT 0.502; removing audio 0.266; removing metadata 0.498 — [Zhang et al. 2026](https://arxiv.org/pdf/2607.09095)
- audio2chart (November 2025; about 10,000 Clone Hero pairs, mostly rock/metal, 70.4% Expert): frozen EnCodec conditioning improves non-pad accuracy by 2.6-3.0 points over an unconditional model; scaling the decoder from 25M to 227M adds under 1 point; no difficulty conditioning — [audio2chart](https://arxiv.org/html/2511.03337v1)
- Game-to-game pretraining (Yi, Lee, Lee; ISMIR LBD 2023): a small encoder-decoder trained on 5,494 osu!mania 4-key charts (1,598 songs, 73 h) and fine-tuned for 4 epochs on the roughly 10x smaller StepMania sets goes from 70.5 to 78.9 micro-F1 on Fraxtil and 68.7 to 74.3 on ITG, overtaking DDC's C-LSTM (75.6 / 72.1), but still fails badly on very easy charts that osu!mania lacks — [Yi et al. 2023](https://arxiv.org/pdf/2311.13687)
- Style adaptation with tiny data: Mapperatorinator ships a LoRA training config and community LoRAs for a single mapper's style; the guidance is at least 10 fully mapped, stylistically consistent beatmaps across varied genres and difficulties — [Mapperatorinator2 fork](https://github.com/Tiger14n/Mapperatorinator2); [Voxell-style LoRA card](https://huggingface.co/OliBomby/Mapperatorinator-v32-LoRA-Voxell)
- CloneCharter is described second-hand as an 8M-parameter encoder-decoder on MERT embeddings trained on about 42,600 Clone Hero charts with no onset-level evaluation published — [STRUM](https://arxiv.org/html/2605.12135)
- Systems that deliberately use no pretrained music encoder and still report gains from architecture/data: ITGPT (mel + hierarchy; expanded Fraxtil of 253 songs / 952 charts / 38.85 h), Tab Hero (mel), Beat Saber Automapper (encoder trained end-to-end), STRUM (mel/CQT detectors; pretrained parts are Demucs and Whisper for lyrics) — [ITGPT](https://arxiv.org/pdf/2607.14148); [Tab Hero model card](https://huggingface.co/MattGroho/tab-hero/blob/main/README.md); [Beat Saber Automapper](https://kwoolford.github.io/project/beatsaber-automapper/); [STRUM](https://arxiv.org/html/2605.12135)
- Chart-side representation learning: CM3P (August 2025 - January 2026, MIT) trains ModernBERT towers contrastively on osu! beatmaps and metadata, with optional audio, for retrieval, classification (e.g. ranked versus unranked) and as a transfer base; a 244K-beatmap embedding set is published — [CM3P](https://awesome.ecosyste.ms/projects/github.com%2Folibomby%2Fcm3p)
- Production precedent without foundation models: GenéLive! (KLab, February 2022) was deployed for Love Live! charts and is reported to have cut chart-production cost by up to half — [GenéLive!](https://arxiv.org/abs/2202.12823v1)

### Inferences
- The size of the pretrained-feature effect is "prevents a big encoder from failing on about 100 h of data" (0.323 to 0.42-0.43 event F1), not "beats a well-matched small mel model" (0.420 for the C-LSTM). With a few thousand songs, a compact mel front-end remains a legitimate baseline; pretrained encoders become decisive as available chart data shrinks or music diversity grows.
- Transcription pretraining helps most for note-type decisions (type accuracy 0.653 versus 0.639 for MERT), which fits intuition: knowing which instrument/pitch sounded informs which kind of object to place. MERT's value is rhythmic placement parity at 0.5M trained parameters.
- For a brand-new game mode with few charts, the supported plan is: freeze the encoder, train a small projection + decoder, pretrain the decoder on stylistically similar games (same lane logic and genre mix), and use LoRA-scale adaptation for style; expect hold/long-note behaviour not to transfer.
- Model ranking is compressed by the ceiling: at 25 ms the best model's onset F1 (0.657) is close to "any two human charts" agreement (0.673), so reference-matching metrics are near saturation and playtest or grid-anchored metrics are needed.

### Gaps
- No learning-curve experiment (chart count versus quality with and without pretrained features) exists in the fetched literature; data efficiency is inferred, not measured.
- No chart paper tests MusicFM, MuQ, OMAR-RQ or Jukebox features, and none combines a foundation encoder with a high-rate spectrogram stream.
- CloneCharter's own page was not found; details are second-hand. Mapperatorinator has no published metrics and uses the Whisper architecture, with no statement that pretrained speech weights are reused.

---

## 9. Practical considerations: compute, fine-tuning strategy, data, licensing

### Takeaway
For an offline tool the compute is modest (hundreds of millions of parameters, seconds to minutes per song, single consumer GPU), frozen-encoder plus small trained head is the strategy with the best evidence, and licensing is the real constraint: MERT, MuQ, OMAR-RQ and MuScriptor weights are all non-commercial, as are Mug Diffusion's weights and outputs, so a public or commercial game needs permissively licensed components (mel-based models you train yourself, MIT-licensed chart models) or a research-only scope.

### Cited Findings

**Compute and speed**
- Model sizes: MERT 95M / 330M; MusicFM 330M; MuQ about 310M; OMAR-RQ 90M / 580M; Jukebox about 5B (first 36 layers fit in 12 GB); MuScriptor 100M-1.3B; Beat This! 20M (2M small); All-In-One 0.3M plus Demucs; Mapperatorinator 219M; Noise-to-Notes about 50M; EDGE 49M — [MERT model card](https://huggingface.co/m-a-p/MERT-v1-330M/blob/main/README.md?code=true); [MusicFM paper](https://arxiv.org/pdf/2311.03318); [MuQ paper](https://arxiv.org/html/2501.01108v1); [OMAR-RQ paper](https://arxiv.org/html/2507.03482v1); [Castellon et al. 2021](https://arxiv.org/pdf/2107.05677); [MuScriptor model card](https://huggingface.co/MuScriptor/muscriptor-large/blob/main/README.md); [Beat This!](https://arxiv.org/html/2407.21658v1); [All-In-One](https://arxiv.org/pdf/2307.16425); [Mapperatorinator README (mirror)](https://worker-github.zxx930427.workers.dev/OliBomby/Mapperatorinator); [Noise-to-Notes](https://arxiv.org/html/2509.21739v2); [EDGE](https://ar5iv.labs.arxiv.org/html/2211.10658)
- Jukebox features are the expensive outlier: about 24 h and 50 GB to precompute for the AIST++ set, and a benchmark run that could not finish in a week on a 3090 — [EDGE repo](https://github.com/Stanford-TML/EDGE); [MARBLE paper](https://arxiv.org/html/2306.10548v4)
- Chart-generation runtimes reported: Mug Diffusion about 30 s for four charts of a 3-minute song on a 4 GB laptop GPU; ITGPT 0.06 s placement plus about 4.4 s selection per chart; Noise-to-Notes 0.163 s per 5 s at one step — [Mug Diffusion repo](https://github.com/Keytoyze/Mug-Diffusion); [ITGPT](https://arxiv.org/pdf/2607.14148); [Noise-to-Notes](https://arxiv.org/html/2509.21739v2)
- Training budgets by hobbyist/independent authors: Mapperatorinator about 2,500 GPU-hours over 142 runs (later text: about 5,700 over 261 runs) on a 4060 Ti plus rented 4090s; Beat This! about 8 h on a 2080 Ti; EDGE 16 h on 4 A100s; MuQ pretraining about two weeks on 32 A100s — [Mapperatorinator README (mirror)](https://worker-github.zxx930427.workers.dev/OliBomby/Mapperatorinator); [Mapperatorinator2 fork](https://github.com/Tiger14n/Mapperatorinator2); [Beat This!](https://arxiv.org/html/2407.21658v1); [EDGE](https://ar5iv.labs.arxiv.org/html/2211.10658); [MuQ paper](https://arxiv.org/html/2501.01108v1)
- Numerical care: both MusicFM and MuQ authors recommend float32 (not half precision) for timing-sensitive use / to avoid NaNs — [MusicFM repo](https://github.com/minzwon/musicfm); [MuQ repo](https://github.com/tencent-ailab/MuQ)

**Fine-tuning strategy evidence**
- Frozen encoder + small head wins for charts on about 100-200 h; full fine-tuning overfit — [An et al. 2026](https://arxiv.org/pdf/2610.14955)
- For beat tracking, naive LoRA/adapters on MERT/MusicFM underperform badly (LoRA 80.6-81.2 beat F1) while a side network reading all layers reaches 89.2-89.7 with 4.74M trainable parameters — [HingeNet](https://arxiv.org/html/2508.09788v2)
- For tagging/key/tempo, adapters and LoRA (0.2-0.4% of parameters; about 0.17-0.66M) match or beat full fine-tuning and train 2.5-3x faster; full fine-tuning hurt GTZAN genre (0.741 versus 0.841 probing on MusicFM) — [Ding and Lerch](https://arxiv.org/html/2411.19371v1)
- Layer selection is cheap to get nearly right without labels: choosing layers by intrinsic properties is within 0.4-1.0 points of the oracle, versus 4.3 for "use the last layer" — [Kanatas et al. 2026](https://arxiv.org/pdf/2608.14819)
- LoRA is established practice for chart-style adaptation (rank and alpha exposed in config; at least 10 maps advised) — [Mapperatorinator2 fork](https://github.com/Tiger14n/Mapperatorinator2)
- Modality dropout when fusing spectrogram and foundation features keeps the model usable if one stream is missing and enables inpainting — [Noise-to-Notes](https://arxiv.org/html/2509.21739v2)

**Data requirements observed**
- Working chart models have been trained on: 253 songs / 952 charts (ITGPT); 1,018 songs / 4,187 levels (maimai); about 2,000 songs / 6-9k charts per osu! mode; about 10,000 Clone Hero pairs; "all ranked maps" for Mapperatorinator — [ITGPT](https://arxiv.org/pdf/2607.14148); [Zhang et al. 2026](https://arxiv.org/pdf/2607.09095); [An et al. 2026](https://arxiv.org/pdf/2610.14955); [audio2chart](https://arxiv.org/html/2511.03337v1); [Mapperatorinator2 fork](https://github.com/Tiger14n/Mapperatorinator2)
- Single-author datasets limit generality (ITGPT's data is eight packs by one charter), and easy difficulties are under-represented in community data (catastrophic failures on very sparse charts after osu!mania pretraining) — [ITGPT](https://arxiv.org/pdf/2607.14148); [Yi et al. 2023](https://arxiv.org/pdf/2311.13687)
- Chart datasets are generally not redistributable; authors release code and conversion tools instead — [Zhang et al. 2026](https://arxiv.org/pdf/2607.09095); [ChartGenEval](https://arxiv.org/pdf/2607.12857)

**Licences (as stated on the pages fetched)**
- MERT-v1 weights: cc-by-nc-4.0 — [MERT model card](https://huggingface.co/m-a-p/MERT-v1-330M/blob/main/README.md?code=true)
- MuQ / MuQ-MuLan: code MIT, weights CC-BY-NC 4.0 — [MuQ repo](https://github.com/tencent-ailab/MuQ)
- OMAR-RQ: weights CC BY-NC-SA 4.0, code AGPL-3.0 — [OMAR-RQ model card](https://huggingface.co/mtg-upf/omar-rq-multicodebook/blob/ab482276f369e9f9cfca3f9dba52ecc00e2b2cd2/README.md)
- MuScriptor: weights CC-BY-NC with gated, research-oriented access terms; code MIT — [MuScriptor model card](https://huggingface.co/MuScriptor/muscriptor-large/blob/main/README.md)
- MusicFM: MIT / Apache-2.0 badges on the repo, weight licence not spelled out; the FMA checkpoint was trained on Creative Commons audio specifically to sidestep licensing problems — [MusicFM repo](https://github.com/minzwon/musicfm)
- Stable Audio Open 1.0: Stability AI Community License, commercial use governed by Stability's licence page; trained on 7,300 h of CC0 / CC-BY / CC-Sampling+ audio — [Stable Audio Open model card](https://huggingface.co/stabilityai/stable-audio-open-1.0); [Stable Audio Open paper](https://arxiv.org/html/2407.14358v2)
- Audio Flamingo 3 and Music Flamingo: research-only releases; LLark weights not released — [Audio Flamingo 3](https://arxiv.org/pdf/2507.08128); [Music Flamingo](https://arxiv.org/html/2511.10289v1); [LLark](https://arxiv.org/pdf/2310.07160)
- Chart tools: Mug Diffusion repo MIT but model weights and generated charts declared non-commercial, with an AI tag requested in chart metadata; Tab Hero MIT; STRUM code and weights MIT; CM3P MIT; a Mapperatorinator v32 style LoRA card MIT; EDGE MIT; BeatLearning asks that outputs be labelled AI-generated and offers a `robots: disallow` opt-out for mappers — [Mug Diffusion repo](https://github.com/Keytoyze/Mug-Diffusion); [Tab Hero model card](https://huggingface.co/MattGroho/tab-hero/blob/main/README.md); [STRUM](https://arxiv.org/html/2605.12135); [CM3P](https://awesome.ecosyste.ms/projects/github.com%2Folibomby%2Fcm3p); [Voxell-style LoRA card](https://huggingface.co/OliBomby/Mapperatorinator-v32-LoRA-Voxell); [EDGE repo](https://github.com/Stanford-TML/EDGE); [BeatLearning repo](https://github.com/sedthh/BeatLearning)
- Benchmark data also carries restrictions: GTZAN has no commercially usable licence, per MARBLE — [MARBLE paper](https://arxiv.org/html/2306.10548v4)

### Inferences
- For a public or commercial game, the frame-level music encoders with the best rhythm evidence (MERT, MuQ, OMAR-RQ) and the best chart-feature encoder (MuScriptor) are all off the table for shipping; they remain usable for research, offline analysis whose outputs' status must be legally reviewed, or as teachers. Permissive routes: train a Beat This!-style mel model and a chart decoder on your own data; check MusicFM-FMA's actual weight licence; use MIT-licensed chart models.
- Compute is not the bottleneck for offline charting: a 330M encoder over a 4-minute song is seconds on a consumer GPU; the costly choices are Jukebox (avoid) and multi-step diffusion/ensembles (20x timing inference, S-step unmasking), which are affordable offline.
- Recommended order of experiments implied by the evidence: (1) mel + small encoder baseline; (2) add frozen foundation features from a later-middle layer with fusion; (3) keep a 10 ms or beat-synchronous path; (4) decoder pretraining on stylistically similar games; (5) LoRA for style; avoid full encoder fine-tuning until data exceeds a few hundred hours.

### Gaps
- Licences not verified in this session: Whisper, EnCodec, DAC, Jukebox, Beat This!, All-In-One, madmom, Demucs, the main Mapperatorinator repo (its README's licence section was empty in the mirror), MusicFM weights.
- No published real-time-factor or VRAM measurements for MERT/MusicFM/MuQ/OMAR-RQ inference were found.
- No legal analysis found on whether charts generated with non-commercial weights may be distributed in a public game; Mug Diffusion is the only project that addresses output licensing explicitly.
- Stability's community-licence revenue threshold was not on the model card.
