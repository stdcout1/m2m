# Music source separation (stem splitting) as stage 1 of an automated music-to-beat-map pipeline

Research date: 2026-12-06. Every claim below carries the publication date of its source; "as of" dates on web pages are the retrieval dates reported by the fetch tool (Sept-Dec 2026).
Reading lens: offline chart generation where onset timing in milliseconds matters more than perceptual audio quality.

Verification notes that apply to the whole file:
- The web search budget for this session ran out before the last round of look-ups. Items affected are listed under "Gaps" in each section (mainly: licences of UVR, MSST, LarsNet, community DrumSep weights; RoFormer real-time factors; numbers from the 2025 drum-demixing benchmark paper).
- SDR numbers from different papers are NOT directly comparable unless the row says so (cSDR vs uSDR, median vs mean, MUSDB18 vs MUSDB18-HQ, own validation splits, extra training data). The metric used is given where the source states it.
- Several 2026 sources are un-reviewed arXiv preprints; these are marked "(preprint)".

---

## 1. Foundational papers and lineage: what each contributes and what SDR each reaches on MUSDB18 / MUSDB18-HQ

### Takeaway
The line of progress runs from waveform/spectrogram U-Nets (about 3-6 dB average SDR, 2018-2019) through hybrid Demucs (7.6-9.2 dB, 2021-2022) to band-split transformers (BS-RoFormer 9.8 dB without extra data, 11.99 dB with 450 extra songs, 2023), and 2026 work (SubRoFormer 10.63 / 11.59 dB, SFC-Locoformer 9.95 dB cSDR with 16 M parameters) adds only fractions of a dB on top. For drums specifically, the best published MUSDB18-HQ figures sit at roughly 11 dB without extra data and 12-13 dB with it, and SDR gains at this frontier no longer predict how well drum attacks are preserved (see section 4).

### Cited Findings

Lineage table (average SDR in dB over vocals/bass/drums/other; "extra" = additional training songs beyond MUSDB18's 100-track train split):

| Model (year) | Domain / core idea as described by the source | Avg SDR, MUSDB only | Avg SDR with extra data | Drums SDR | Source |
|---|---|---|---|---|---|
| Wave-U-Net (2018) | waveform model | 3.23 | - | 4.22 | [Défossez et al., arXiv 1911.13254](https://arxiv.org/pdf/1911.13254) |
| Open-Unmix (2019) | spectrogram model | 5.33 | - | 5.73 | [arXiv 1911.13254](https://arxiv.org/pdf/1911.13254) |
| Conv-TasNet adapted to music (2019) | waveform model | 5.73 | 6.32 (150 extra) | 6.02 / 7.11 | [arXiv 1911.13254](https://arxiv.org/pdf/1911.13254) |
| Demucs v1/v2 (2019-2021) | waveform model | 6.28 | 6.79 (150 extra) | 6.86 / 7.58 | [arXiv 1911.13254](https://arxiv.org/pdf/1911.13254) |
| Spleeter (2019) | spectrogram model | - | 5.91 (~25k 30-s clips; non-HQ test) | 6.71 | [arXiv 1911.13254](https://arxiv.org/pdf/1911.13254) |
| MMDenseLSTM | spectrogram model | - | 6.04 (804 extra) | 6.81 | [arXiv 1911.13254](https://arxiv.org/pdf/1911.13254) |
| D3Net | - | - | 6.68 (1.5k extra; non-HQ) | 7.36 | [SCNet paper, arXiv 2401.13276](https://arxiv.org/pdf/2401.13276) |
| KUIELab-MDX-Net (2021) | - | 7.47 (also quoted as 7.54) | - | 7.20 | [Magron et al., arXiv 2603.09187](https://arxiv.org/html/2603.09187v1); 7.54 in [HT Demucs paper](https://arxiv.org/pdf/2211.08553) |
| Hybrid Demucs v3 (2021) | hybrid temporal/spectral U-Net | 7.64 | 8.34 (800 extra) | 8.12 / 9.31 | [arXiv 2211.08553](https://arxiv.org/pdf/2211.08553); per-stem in [arXiv 2401.13276](https://arxiv.org/pdf/2401.13276) |
| HT Demucs v4 (2022) | hybrid bi-U-Net with cross-domain transformer in the innermost layers | 7.52 | 8.80; fine-tuned 9.00; sparse-attention fine-tuned 9.20 (800 extra) | 7.94 / 10.08 / 10.83 | [Rouard, Massa, Défossez, arXiv 2211.08553](https://arxiv.org/pdf/2211.08553) |
| Band-Split RNN (2022) | band-split front end + RNN | 8.24 | 8.97 (1750 extra, mixes only) | 9.01 / 10.15 | [arXiv 2211.08553](https://arxiv.org/pdf/2211.08553); [arXiv 2401.13276](https://arxiv.org/pdf/2401.13276) |
| TFC-TDF-UNet v3 (2023) | basis of "MDX23C" | 8.34 | - | 8.44 | [arXiv 2603.09187](https://arxiv.org/html/2603.09187v1); MDX23C lineage per [MSST README](https://github.com/ZFTurbo/Music-Source-Separation-Training/blob/016f103397b8ca83fd718aba530ca306485d93dd/README.md?plain=1) |
| BS-RoFormer (2023) | 62 non-overlapping sub-bands, 12 (or 6) blocks alternating time- and band-transformers with rotary position embedding, complex-mask output | 9.80 (L=6) | 11.99 (L=12, 450 extra songs) | 9.49 / 12.91 | [Lu et al., arXiv 2309.02612](https://ar5iv.labs.arxiv.org/html/2309.02612) |
| Mel-Band RoFormer (2023 LBD; 2024 follow-up) | overlapping mel-scale bands replace the hand-set band split | 9.64 (L=6; bass 1.79 dB worse than BS-RoFormer) | vocals-only: 13.29 | 9.91 (L=6), 9.34 (L=9) | [Wang, Lu, Won, arXiv 2310.01809](https://arxiv.org/pdf/2310.01809); [arXiv 2409.04702](https://arxiv.org/html/2409.04702v1) |
| SCNet / SCNet-large (arXiv Jan 2024) | 3 sub-bands with sparsity-based compression, dual-path RNN separator, one parameter set for all stems | 9.00 / 9.69 | 9.25 / 9.92 (235 extra) | 10.51 / 10.98; 10.78 / 11.23 | [Tong et al., arXiv 2401.13276](https://arxiv.org/pdf/2401.13276) |
| TS-BSMamba2 | - | 9.56 cSDR / 8.71 uSDR | - | 10.34 / 10.07 | as quoted in [Saijo & Bando, arXiv 2602.08671](https://arxiv.org/pdf/2602.08671) |
| Optimised BSRNN replication, "oBSRNN-SIMO" (2026 preprint) | BSRNN + attention / stereo module variants | 9.79 cSDR / 9.15 uSDR | - | 10.98 / 10.74 | [Magron, Serizel, Douwes, arXiv 2603.09187](https://arxiv.org/html/2603.09187v1) |
| BS-RoFormer + diffusion/consistency refinement, "DiCoSe" (Dec 2024, v2 Apr 2026) | generative refiner after deterministic separator | 10.41 (1 step) vs 9.84 for their deterministic backbone | - | not extracted | [Karchkhadze et al., arXiv 2412.06965](https://arxiv.org/pdf/2412.06965) |
| SFC-CA on TF-Locoformer, Medium (Feb 2026 preprint) | replaces fixed band-split encoder/decoder with cross-attention feature compression | 9.95 cSDR / 9.38 uSDR, 16.0 M params | - | 11.25 / 11.08 | [Saijo & Bando, arXiv 2602.08671](https://arxiv.org/pdf/2602.08671) |
| Dynamic Band Splitting (Oct 2026 preprint) | band boundaries learned per mixture | DBS-MelRoFormer 8.07 (single 4-stem model, authors' own shorter training; their re-trained MelRoFormer baseline is 7.25) | - | 9.30 | [Zhang, Li, Hu, arXiv 2610.14993](https://arxiv.org/pdf/2610.14993) |
| SubRoFormer (Nov 2026 preprint) | sub-band time-domain decomposition + residual RoFormer | 10.63 (four target-specific "B" models); 10.29 (one multi-stem "S" model, 22.59 M) | 11.59 (one multi-stem model, 500 extra songs) | 10.40; 11.05; 12.23 | [Wu, Ding, Smaragdis, Kong, arXiv 2611.08130](https://arxiv.org/abs/2611.08130); tables in [HTML v1](https://arxiv.org/html/2611.08130v1) |

Additional facts on individual systems:
- Défossez et al. reported that spectrogram-masking systems tended to degrade instrument attacks, that waveform models did better on drums and bass while spectrogram models did better on vocals/other, and that Conv-TasNet's high SDR coexisted with audible artifacts (hollow attacks, static noise) in human tests. — [arXiv 1911.13254](https://arxiv.org/pdf/1911.13254)
- Averaging predictions over 10 random time shifts ("shift trick") bought Demucs about 0.3 dB at roughly 10x the compute; one minute of audio still took 8 s on a V100. — [arXiv 1911.13254](https://arxiv.org/pdf/1911.13254)
- HT Demucs trained on MUSDB alone (7.52 dB) scored below Hybrid Demucs (7.64 dB); its advantage only appeared with the 800-song internal set, which the authors tie to transformers being data-hungry. — [arXiv 2211.08553](https://arxiv.org/pdf/2211.08553)
- BS-RoFormer uses a 2048-sample Hann window with a 10 ms hop, processes 8 s segments with a 4 s hop, and overlap-averaging beat truncate-and-concatenate on most stems. Parameter counts: 72.2 M (L=6), 93.4 M (L=12). Each of the three SDX models (vocals, bass, drums) trained about 4 weeks on 16 A100-80GB GPUs; "other" was obtained by subtraction. The paper page mentions no code or weight release. — [arXiv 2309.02612](https://ar5iv.labs.arxiv.org/html/2309.02612)
- BS-RoFormer's own 11.99 dB result is therefore an ensemble of three 93.4 M models (280.2 M total), whereas SubRoFormer's 11.59 dB comes from one 97.23 M model; a commercial system (ACE Studio) is listed at 10.92 dB in the same table. — [arXiv 2611.08130 HTML](https://arxiv.org/html/2611.08130v1)
- SCNet has 10.08 M parameters (large: 41.2 M) and a single-thread CPU real-time factor of 0.669 versus 1.38 for HT Demucs (about 48 %). — [arXiv 2401.13276](https://arxiv.org/pdf/2401.13276)
- A 2026 replication study could not reproduce the published BSRNN numbers (about 0.5 dB short), found that moving to a 4096-window / 1024-hop STFT hurt drums the most (validation uSDR 8.7 dB vs 9.7 dB), and estimated the whole replication effort at about 23 MWh. — [arXiv 2603.09187](https://arxiv.org/html/2603.09187v1)
- SFC-CA Medium reports an inference real-time factor of 0.0035 on one NVIDIA H200 (110 GFLOPs per second of audio); code and weights are stated to be at github.com/b-sigpro/spectral-feature-compression. — [arXiv 2602.08671](https://arxiv.org/pdf/2602.08671)
- SubRoFormer infers on 2 s segments with 75 % overlap; the abstract states code and checkpoints are at github.com/ArchiMickey/SubRoformer; no latency or RTF is reported. — [arXiv 2611.08130](https://arxiv.org/abs/2611.08130); [HTML](https://arxiv.org/html/2611.08130v1)
- Banquet (2024) is a query-conditioned, single-decoder band-split model (24.9 M trainable parameters) evaluated on MoisesDB; it reports drums about 9.3-10.1 dB and bass 10.2-11.0 dB SNR, versus 11.0 / 12.2 dB for 6-stem HT-Demucs, while edging HT-Demucs on guitar (up to 3.3 vs 2.4 dB) and piano (up to 2.5 vs 1.7 dB). — [Watcharasupat & Lerch, arXiv 2406.18747](https://arxiv.org/html/2406.18747v2)
- Apollo (Li & Luo, arXiv Sept 2024, ICASSP 2025) is an audio RESTORATION model (repairing codec-damaged mid/high frequencies with a band-split GAN), not a separator; it is sometimes chained after separators. — [arXiv 2409.08514](https://arxiv.org/abs/2409.08514v2)
- Community leaderboard numbers (MVSEP "Multisong" set, page retrieved 2026-12-06): htdemucs_ft drums 11.24 / bass 12.05 / vocals 8.33 / other 5.74; SCNet XL drums model 13.42; MelBand Roformer drums model 12.76; 6-stem "BS Roformer SW" drums 14.11 / bass 14.62 / vocals 11.30; 4-stem ensemble v2026.11.20 drums 14.33 / bass 14.85 / other 9.16 / vocals 12.48. — [MVSEP algorithms page](https://www.mvsep.com/algorithms)

### Inferences
- For a charting pipeline the relevant column is drums (and bass): the jump from HT Demucs (about 10-11 dB drums) to RoFormer/SCNet-class models (about 11.5-14 dB on community test sets) is real, but 2024-2026 research papers move the MUSDB18-HQ average by only about 0.2-0.8 dB per paper, so model choice within the top tier should be driven by transient fidelity, speed and licence, not by leaderboard SDR.
- Published "no extra data" numbers for BS-RoFormer vary by source (9.80 for L=6 in the original paper, 10.02 for L=9 in the Mel-RoFormer abstract, 4.50 when re-trained briefly by the DBS authors), which shows how strongly results depend on training budget; a small team should plan to use released checkpoints rather than retrain.
- BS-RoFormer's 10 ms hop and SubRoFormer's 100 frames/s grid give these models finer time resolution than older 4096/1024 spectrogram U-Nets (about 23 ms hop at 44.1 kHz, my calculation), which is consistent with the replication study's finding that coarse STFTs hurt drums.

### Gaps
- Original-paper sources for Wave-U-Net, Open-Unmix, Spleeter, Conv-TasNet and KUIELab-MDX-Net were not fetched; their numbers above are as re-reported in later papers' comparison tables.
- The KUIELab-MDX-Net figure differs between sources (7.47 vs 7.54) and I could not determine which evaluation protocol each uses.
- SCNet's venue (I believe ICASSP 2024) and Banquet's venue (ISMIR 2024 per the search-result title) were not confirmed in the fetched text.
- "SCNet-XL", "BS Roformer SW", "BS PolarFormer" and other community variants are documented only on MVSEP; I found no paper describing them.
- TS-BSMamba2, Moises-Light and other 2024-2025 Mamba/efficient variants were not researched beyond the one quoted row.
- The FLOMSS (Oct 2026) full-text tables could not be retrieved, so its SDR versus BS-RoFormer is unknown.
- Papers with Code leaderboards were not consulted.

---

## 2. Key datasets, benchmarks and challenges; metrics and their limitations

### Takeaway
MUSDB18-HQ (150 tracks, about 10 h, academic-use only) remains the universal yardstick but is small, Western pop/rock-heavy and 4-stem; MoisesDB (240 tracks, 14.4 h, non-commercial) and StemGMD (1224 h synthetic drum stems) are the main resources beyond four stems. SDR-family metrics rank systems consistently but are weak proxies for what a charting pipeline cares about: challenge listening tests found no clear SDR-preference relation, and a 2026 study measured only a moderate correlation between SI-SDR and drum-onset F-measure (rho 0.62) and almost none with attack-shape distortion.

### Cited Findings

Datasets:
- MUSDB18 contains 150 full-length stereo 44.1 kHz tracks (about 10 h) with drums/bass/vocals/other stems, split 100 train / 50 test; 100 tracks come from DSD100, 46 from MedleyDB (CC BY-NC-SA 4.0), 2 from Native Instruments and 2 from a heise remix competition (CC BY-NC-SA 3.0). Access is by request on Zenodo and the maintainers restrict the tracks to academic purposes. — [sigsep MUSDB page](https://sigsep.github.io/datasets/musdb.html)
- The compressed MUSDB18 release is AAC at 256 kbps with the mixture band-limited to 16 kHz; MUSDB18-HQ is the same material as uncompressed WAV (about 22.7 GB) for full-bandwidth models. — [sigsep MUSDB page](https://sigsep.github.io/datasets/musdb.html)
- MedleyDB has 122 songs / 7.2 h with 1-26 tracks per song across 82 instrument categories and was not designed specifically for separation. — [Manilow et al., arXiv 1909.08494](https://arxiv.org/pdf/1909.08494)
- Slakh2100 offers 2,100 synthesized tracks totalling 145 h, rendered from Lakh MIDI with 187 sample-based patches in 34 classes, split 1500/375/225; models trained only on Slakh transferred poorly to MUSDB18 and vice versa. — [arXiv 1909.08494](https://arxiv.org/pdf/1909.08494)
- MoisesDB (ISMIR 2023) provides 240 tracks (45 or 47 artists depending on the section, 12 genres, 14 h 24 min 46 s) in a two-level taxonomy with 11 top-level stems; its drum branch has kick, snare, toms, hi-hat, cymbals, overheads, full acoustic kit and drum-machine tracks. It is offered for non-commercial research only. — [Pereira et al., ISMIR 2023](https://archives.ismir.net/ismir2023/paper/000073.pdf)
- The MoisesDB repository states the licence as CC BY-NC-SA 4.0. — [moises-ai/moises-db](https://github.com/moises-ai/moises-db)
- MoisesDB baselines: HT-Demucs 9.91 +/- 3.27 dB (4 stems), 6.24 +/- 5.17 dB (6 stems); Spleeter 6.29 dB (4 stems), 5.12 dB (5 stems). — [ISMIR 2023 paper](https://archives.ismir.net/ismir2023/paper/000073.pdf)
- StemGMD holds 1224 h of audio (over 136 h of drum mixtures, 103,500 clips) synthesized from GMD MIDI performances with 10 acoustic kits and 9 isolated drum pieces. — [Mezza et al., arXiv 2312.09663](https://arxiv.org/html/2312.09663v1)
- STAR Drums (TISMIR 2025) is a 124.5 h, 18-class drum-transcription dataset built by demixing real songs with htdemucs_ft, auto-transcribing the drum stem, re-synthesizing it with 20 virtual kits and remixing with the real non-drum stem. — [Weber et al., TISMIR 2025](https://transactions.ismir.net/articles/10.5334/tismir.244)
- musdb-L / musdb-XL are limiter-processed versions of the MUSDB-HQ test set (about 5 and 7 LUFS louder) for testing robustness to commercial mastering. — [Jeon & Lee, ISMIR 2022, arXiv 2208.14355](https://arxiv.org/pdf/2208.14355)

Challenges:
- MDX 2021 (Sony / AIcrowd): hidden MDXDB21 set of 30 newly produced songs (27 scored), 61 teams and 1,541 submissions; leaderboard A (MUSDB-only) was won by Hybrid Demucs at 7.33 dB ahead of KUIELab-MDX-Net at 7.24 dB; leaderboard B (any data) by Audioshake at 8.33 dB ahead of Hybrid Demucs at 8.11 dB. — [Mitsufuji et al., arXiv 2108.13559](https://arxiv.org/pdf/2108.13559)
- MDX 2021 organisers observed that scores bunched closer on MDXDB21 than on MUSDB18 (suggesting benchmark over-fitting), that two electronic-heavy songs scored clearly lower, and that reference-stem bleed and silent stems distort SDR enough that songs had to be dropped. — [arXiv 2108.13559](https://arxiv.org/pdf/2108.13559)
- SDX 2023 music track: leaderboard C (any data) top three were SAMI-ByteDance 9.97 dB (BS-RoFormer), ZFTurbo 9.26 dB and kimberley_jensen 9.18 dB; leaderboards A (label noise) and B (bleeding stems) were won at 7.46 dB (CCOM) and 6.58 dB (kuielab). Training sets for A/B were corrupted versions of 203 MoisesDB songs. — [Fabbro et al., arXiv 2308.06979](https://arxiv.org/html/2308.06979v4)
- In the SDX 2023 listening test (7 professional assessors, 583 comparisons) the third-ranked system by SDR came first, and the organisers reported no clear SDR-preference correlation among the top systems. — [arXiv 2308.06979](https://arxiv.org/html/2308.06979v4)
- The inaugural Music Source Restoration (MSR) Challenge (summary paper Jan 2026) asked for un-processed stems from mixed/mastered/degraded audio across 8 stems; 5 teams took part; the winner chained BS-RoFormers for separation, dereverberation and denoising (4.46 dB Multi-Mel-SNR). Percussion was the hardest stem (0.29 dB average) while drums averaged 3.42 dB. — [Zang et al., arXiv 2601.04343](https://arxiv.org/html/2601.04343v1)

Metrics and limitations:
- Challenge "global SDR" is one SDR per song per stem, averaged over stems then songs; the classic SiSEC/museval figure instead takes medians over 1-second chunks and then over songs. MDX 2021 measured a correlation above 0.9 between the two. — [arXiv 2308.06979](https://arxiv.org/html/2308.06979v4); [arXiv 2108.13559](https://arxiv.org/pdf/2108.13559)
- Recent papers label these cSDR (chunk-median) and uSDR (utterance-level) and often report both; the same model can differ by up to about 0.9 dB between them (e.g. TS-BSMamba2 9.56 vs 8.71). — [arXiv 2602.08671](https://arxiv.org/pdf/2602.08671)
- On the MUSDB18-HQ drum stem, SI-SDR correlated with onset F-measure at Spearman rho = 0.62 but only weakly with attack-slope, dynamic-variation and crest distortion (|rho| <= 0.29) across Spleeter, HT-Demucs, BS-RoFormer and SCNet-XL. — [Ding, "Beyond SDR", arXiv 2609.04224 (preprint)](https://arxiv.org/html/2609.04224)
- BS-RoFormer and SCNet-XL differed by 0.05 dB median drum SDR (11.68 vs 11.63) yet BS-RoFormer distorted attack slope about twice as much (1.33 vs 0.64). — [arXiv 2609.04224](https://arxiv.org/html/2609.04224)
- Generative separators break sample-level metrics: the authors of a 2026 token-language-model separator declined to report SDR because outputs are not guaranteed to be sample-aligned, and the Separate-and-Detect authors omitted SDR/SI-SDR because vocoder and phase effects contaminate waveform metrics. — [arXiv 2604.09371](https://arxiv.org/html/2604.09371v2); [arXiv 2608.01093](https://arxiv.org/pdf/2608.01093)
- Loud commercial masters are a domain shift: Demucs v3 (extra-data model) lost about 2.5 dB of drum SDR on musdb-XL (11.73 to 9.22 dB), and simple input loudness normalisation cut that loss to about 0.4 dB. — [arXiv 2208.14355](https://arxiv.org/pdf/2208.14355)

### Inferences
- MUSDB18-HQ numbers overstate expected quality on the music rhythm-game charters actually use (electronic, heavily limited, dense mixes): both MDX challenge reports and the loudness study point to electronic and loud material as the weak spots, and drums are the stem most damaged by limiting.
- Because every public benchmark scores waveform similarity, none of them answers "are onsets within N ms?"; the user will need a small in-house evaluation (stems with known onset times, e.g. from MoisesDB drum sub-stems or StemGMD MIDI) scored at tight tolerances.
- Normalising input loudness (the paper used -14 LUFS) before separation is a cheap, evidence-backed robustness step for commercial masters.
- Licence terms of MUSDB18 (academic only) and MoisesDB (non-commercial) constrain anyone who wants to fine-tune a separator for a commercial charting product.

### Gaps
- The MVSEP Multisong leaderboard page is blocked to automated fetching (robots), so its dataset description (size, composition) was not verified; numbers were taken from MVSEP's algorithm descriptions instead.
- MedleyDB 2.0 size and licence were not verified from a primary source.
- Slakh2100 licence was not stated in the fetched text.
- No 2026 music-demixing challenge (successor to SDX 2023) was found; the MSR Challenge was the only 2025-2026 challenge located. Challenge dates for MSR were not in the fetched text.
- I did not find a standard benchmark that scores separated stems by onset-timing error in milliseconds.

---

## 3. Beyond four stems: 6-stem models and drum sub-separation (kick / snare / hi-hat / toms / cymbals); usability for per-instrument onset detection

### Takeaway
Guitar/piano separation is still much weaker than the core four stems (Demucs's 6-stem piano is acknowledged as poor; the best community model reaches about 9 dB guitar and 8 dB piano). Drum-kit sub-separation is now strong for kick, snare and toms (about 13-22 dB SDR on community test sets) but weak for hi-hat, ride and crash (about 3-9 dB), and the peer-reviewed evidence (ISMIR 2026) shows separate-then-detect pipelines beating a direct transcriber on kick and snare while losing clearly on toms, hi-hats and cymbals.

### Cited Findings

Six-stem / extra melodic stems:
- Demucs's htdemucs_6s adds guitar and piano; the maintainers describe guitar as acceptable and piano as suffering heavy bleed and artifacts. — [facebookresearch/demucs README](https://github.com/facebookresearch/demucs)
- On MVSEP's tests htdemucs_6s scores drums 10.59 / bass 11.42 / other 2.63, and 2.23 dB on a piano validation set, against 7.83 dB piano and 9.05 dB guitar for the 6-stem "BS Roformer SW". — [MVSEP algorithms page](https://www.mvsep.com/algorithms)
- MoisesDB's 6-stem HT-Demucs baseline averages 6.24 dB versus 9.91 dB for 4 stems. — [ISMIR 2023 paper](https://archives.ismir.net/ismir2023/paper/000073.pdf)
- Banquet's long-tail stems (organs, synths, strings, brass, reeds) mostly stay under 5 dB SNR and its performance tracks the target stem's level (Spearman about 0.8). — [arXiv 2406.18747](https://arxiv.org/html/2406.18747v2)

Drum sub-separation models:
- LarsNet (Pattern Recognition Letters vol. 183, 2024) runs five parallel spectrogram U-Nets (kick, snare, toms, hi-hat, cymbals) with soft masks and re-uses the mixture phase; STFT window 4096, hop 1024. — [Mezza et al., arXiv 2312.09663](https://arxiv.org/html/2312.09663v1)
- LarsNet's nSDR on StemGMD is 27.19 dB kick, 21.77 snare, 9.10 toms, 6.43 hi-hat, 4.09 cymbals (17.70 overall), and it runs at a real-time ratio of 0.016 on a Titan V GPU and 0.15 on a Xeon CPU. All training and evaluation audio is synthesized; real recordings were not tested. — [published version, PRL 2024](https://re.public.polimi.it/retrieve/b3d5bdae-7864-4379-9af5-1215cc21ab1a/1-s2.0-S0167865524001351-main.pdf)
- Riley & Dixon judged that LarsNet's synthetic-only training may limit real-world quality and instead used the community "MDX23C DrumSep v0.1" model (jarredou/aufr33; 6 stems incl. separate ride and crash), which was trained on a private set of about 21.8 h and has no accompanying paper. — [Riley & Dixon, ISMIR 2024 LBD, arXiv 2509.24853](https://arxiv.org/pdf/2509.24853)
- MVSEP's drum-kit table (first test set, SDR dB; page retrieved Dec 2026):

| Model (stems) | Kick | Snare | Toms | Hi-hat | Ride | Crash | Cymbals (merged) |
|---|---|---|---|---|---|---|---|
| HDemucs "DrumSep" by inagoy (4) | 14.13 | 8.42 | 5.67 | - | - | - | 5.63 |
| MDX23C, aufr33/jarredou (6) | 18.32 | 13.60 | 13.25 | 6.71 | 5.38 | 7.56 | - |
| SCNet XL (5) | 20.21 | 15.05 | 16.28 | 7.05 | - | - | 8.56 |
| SCNet XL (6) | 20.24 | 14.80 | 15.93 | 6.74 | 5.02 | 7.63 | - |
| MelBand Roformer (4) | 22.22 | 17.09 | 15.86 | - | - | - | 11.87 |
| MelBand Roformer (6) | 20.21 | 15.33 | 15.48 | 8.79 | 6.96 | 8.79 | - |
| Ensemble 3x SCNet + MDX23C (6) | 20.59 | 15.11 | 16.41 | 7.19 | 5.59 | 7.85 | - |

  — [MVSEP DrumSep page](https://mvsep.com/algorithms/29)
- On a second, 150-track validation set from jarredou (17 acoustic kits x 5 tracks plus 65 electronic kits), scores drop: e.g. MelBand Roformer (4) 18.67 / 13.55 / 13.60 / 8.76 for kick / snare / toms / cymbals, and hi-hat values fall to about 3-5 dB; a 10-stem BS-RoFormer tops kick (19.87) and snare (13.86). The SCNet XL and MelBand Roformer drum models were announced on 2025-05-19. — [MVSEP DrumSep page](https://mvsep.com/algorithms/29); [MVSEP news, May 2025](https://mvsep.com/news/62)
- The Inverse Drum Machine (2025) learns separation from transcription labels only (no isolated stems, about 0.54 M parameters) and reports masked nSDR of 17.47 kick / 17.29 snare but only 1.66 closed hi-hat, 2.12 ride and 4.78 crash on StemGMD, slightly below LarsNet. — [Torres, Peeters, Richard, arXiv 2505.03337](https://arxiv.org/pdf/2505.03337)
- A 2025 benchmark from the LarsNet authors compares LarsNet with MDX23C, HT-Demucs, band-split HT-Demucs variants and BS-RoFormer re-trained for drum-kit separation. — [benchmark-ddss demo page](https://polimi-ispl.github.io/benchmark-ddss)

Usability for per-instrument onset detection:
- Separate-and-Detect (ISMIR 2026) chains HT-Demucs, a 5-stem latent-diffusion drum separator and a fixed madmom CNN onset detector. F1 at 50 ms versus the direct transcriber ADTOF: MDB Drums kick 0.931 vs 0.851, snare 0.760 vs 0.752, toms 0.268 vs 0.520, hi-hat 0.650 vs 0.773, cymbals 0.481 vs 0.849, overall 0.707 vs 0.795; ENST overall 0.640 vs 0.709 (kick 0.821 vs 0.795, snare 0.642 vs 0.599). — [Hsu et al., arXiv 2608.01093](https://arxiv.org/pdf/2608.01093)
- The same paper's LarsNet-plus-onset-detector pipeline reached only 0.613 (MDB) and 0.493 (ENST) overall, with hi-hat 0.410 / 0.340 and cymbals 0.217 / 0.349; the authors attribute the gap to spurious onsets and cross-stem leakage. — [arXiv 2608.01093](https://arxiv.org/pdf/2608.01093)
- Riley & Dixon used drum sub-stems not to find onsets but to add information to ADTOF's onsets: per-hit velocity (peak loudness in a 50 ms post-onset window of the relevant stem), crash-vs-ride and open-vs-closed hi-hat labels. Their 5-class F-measure stayed at baseline level (MDB 0.89 vs 0.87, ENST 0.85 vs 0.84, RBMA 0.63 vs 0.65) and 8-class results rose to 0.84 (MDB) and 0.76 (ENST) versus 0.72 and 0.65 for an earlier 8-class system. — [arXiv 2509.24853](https://arxiv.org/pdf/2509.24853)
- STRUM (May 2026 preprint), an end-to-end Clone Hero chart generator, runs htdemucs_6s once and then separate per-instrument chains; it reports drum F1 0.838, bass 0.694, guitar 0.651, vocals 0.539 at +/-100 ms with a per-song offset search, and its drum onset CRNN alone reaches F1 0.939 at +/-50 ms. It contains no ablation of the separation step, and it rejected 24 of 65 candidate songs because the separated drum stem was too weak. — [Opria, arXiv 2605.12135](https://arxiv.org/html/2605.12135)
- Diagnostic work on drum transcription (ISMIR 2025) found that for drum-only input the main limiter is simultaneous onsets (F 0.98 without them vs 0.91 with), and that toms and cymbals remain the hardest classes. — [Weyers et al., ISMIR 2025](https://www.audiolabs-erlangen.de/content/05_fau/professor/00_mueller/03_publications/2025_WeyersUML_LimitationsADT_ISMIR_ePrint.pdf)

### Inferences
- Kick and snare sub-stems are good enough today to drive per-instrument onset detection (both community SDR and the ISMIR 2026 F1 results agree); hi-hat/ride/crash sub-stems are not, and a direct multi-class drum transcriber on the 4-stem drum stem (ADTOF-style) is the safer choice for cymbal-family lanes.
- The most defensible use of kit sub-stems is the Riley & Dixon pattern: detect onsets with a transcriber on the full drum stem, then consult sub-stems for secondary attributes (velocity/accent strength, crash vs ride, open vs closed hi-hat) that are useful for chart difficulty and note-type decisions.
- LarsNet's 4096/1024 STFT with mixture phase (about 93 ms window, 23 ms hop at 44.1 kHz, my calculation) is structurally the least suited of the listed drum separators for millisecond onset work; newer RoFormer/SCNet drum models are likelier to preserve attacks, but nobody has published timing-error measurements for them.
- Community DrumSep scores drop several dB between MVSEP's two test sets, and the second set includes electronic kits, so expect weaker kit separation on electronic music, which is common in rhythm games.
- Guitar/piano stems (about 8-9 dB at best, 2-6 dB for older models) are too leaky to trust for melodic onset lanes without a downstream model that tolerates bleed.

### Gaps
- Quantitative results of the 2025 "Benchmarking Music Demixing Models for Deep Drum Source Separation" paper were not retrieved (only its audio-demo page was reachable).
- Training data, licence and download location for the MVSEP SCNet XL / MelBand Roformer / BS-RoFormer DrumSep models are not stated on MVSEP's pages; whether weights are public is unverified.
- Licence of the jarredou/aufr33 MDX23C DrumSep weights, the LarsNet weights and the StemGMD dataset could not be verified (search budget exhausted).
- MVSEP's validation-set table has misaligned columns for hi-hat/ride/crash; I reported only values whose stem assignment is clear.
- No source measured onset-timing error (in ms) of kick/snare events detected on separated sub-stems versus ground truth.

---

## 4. Does separation help or hurt downstream MIR tasks (beat/downbeat, onsets, drum transcription, vocal transcription, structure)? Artifacts and their effect on onset timing

### Takeaway
The quantitative evidence says demixing gives small, inconsistent gains for beat tracking, consistent but modest gains for downbeats, and larger gains for structure analysis; for drum transcription, removing melodic interference is worth roughly 14.5 % F-measure in an oracle setting, and real separators preserve drum-onset locations well at a +/-50 ms tolerance (onset F about 0.89-0.93 for modern models). What is missing from the literature is any measurement at the 5-20 ms scale: every study found uses 50-100 ms windows, while documented artifacts (pre-echo from mask-based STFT resynthesis, attack reshaping that is model-specific and not predicted by SDR, decay degradation, chunk seams, generative misalignment) act precisely at that finer scale.

### Cited Findings

Beat / downbeat tracking:
- Beat Transformer (ISMIR 2022) feeds five Spleeter stems (vocal, piano, drum, bass, other) to its tracker. Its like-for-like ablation shows beat F-measure essentially unchanged or slightly mixed (GTZAN 0.881 demixed vs 0.876 not; Hainsworth 0.892 vs 0.902; Harmonix 0.952 vs 0.954) while downbeat F-measure rises on three of four sets (GTZAN 0.703 vs 0.686; Hainsworth 0.742 vs 0.721; Harmonix 0.897 vs 0.887; Ballroom 0.928 vs 0.930). With augmentation the full model's GTZAN downbeat F reaches 0.714. — [Zhao, Xia, Wang, arXiv 2209.07140](https://arxiv.org/pdf/2209.07140)
- All-In-One (WASPAA 2023) uses 4-stem Hybrid Transformer Demucs input; removing demixing lowers Harmonix beat F1 from 0.958 to 0.951, downbeat F1 from 0.915 to 0.898, segment-boundary HR.5F from 0.660 to 0.599 and segment-label PWF from 0.738 to 0.702. With a plain TCN backbone, beat tracking was slightly better WITHOUT demixing (0.954 vs 0.946). — [Kim & Nam, arXiv 2307.16425](https://arxiv.org/pdf/2307.16425)
- A drum-aware ensemble (separate trackers for mix, drum and non-drum features, learned fusion) raised mean beat F1 from 0.762 to 0.774 and mean downbeat F1 from 0.599 to 0.628 (tolerance +/-70 ms); with a fixed pretrained Spleeter as the separator the drum branch collapsed on drum-less classical music (beat F1 0.130), because Spleeter emits near-silent drum stems there. — [Chiu, Su, Yang, arXiv 2106.08685](https://arxiv.org/html/2106.08685)
- Training-time augmentation with Spleeter drum / non-drum stems improved downbeat F1 most on drum-heavy data (HJDB 0.679 to 0.771; beat 0.882 to 0.902) and did nothing for classical piano (ASAP). — [Chiu et al., arXiv 2106.08703](https://arxiv.org/html/2106.08703)
- "Beat This!" (ISMIR 2024) deliberately uses no demixing, arguing that a separator front end ties the system to music containing those instruments; it reports GTZAN beat F1 89.1 and downbeat F1 78.3 (+/-70 ms) without DBN post-processing, versus 88.7 / 75.6 for the prior Hung et al. system. — [Foscarin et al., arXiv 2407.21658](https://arxiv.org/html/2407.21658v1)

Drum transcription / onset detection:
- In an oracle comparison on STAR Drums variants, taking away melodic instruments and singing raised drum-transcription F-measure by 14.5 % on average (50 ms tolerance). — [Weyers et al., ISMIR 2025](https://www.audiolabs-erlangen.de/content/05_fau/professor/00_mueller/03_publications/2025_WeyersUML_LimitationsADT_ISMIR_ePrint.pdf)
- Transcribing htdemucs_ft drum stems versus the true drum stems agreed at F-measure 0.92 (+/-50 ms); the dataset authors noted that separation degrades mainly the decay phase of drum sounds, causing some misses, misclassifications and false detections, and they kept separated audio out of their validation/test splits to avoid artifacts. — [Weber et al., TISMIR 2025](https://transactions.ismir.net/articles/10.5334/tismir.244)
- Onset F-measure (librosa spectral-flux detector applied identically to estimate and true stem, +/-50 ms) on MUSDB18-HQ drums: BS-RoFormer 0.93, HT-Demucs 0.91, SCNet-XL 0.89, Spleeter 0.72. — [Ding, arXiv 2609.04224 (preprint)](https://arxiv.org/html/2609.04224)
- The same study found every separator reshapes drum attacks and envelopes in a model-specific way: attack-slope distortion 1.33 (BS-RoFormer), 1.27 (HT-Demucs), 0.64 (SCNet-XL), 1.54 (Spleeter); dynamic-variation distortion 4.09 dB for HT-Demucs versus 1.78 dB for BS-RoFormer; BSS-Eval artifact ratio (SAR) best for SCNet-XL (11.0 dB) while BS-RoFormer had the best interference rejection (SIR 18.9 dB). — [arXiv 2609.04224](https://arxiv.org/html/2609.04224)
- Varying the amount of context given to the separator moved onset F by only 0.02-0.03, but BS-RoFormer's rendering of attacks drifted more than SCNet-XL's (13 of 20 tracks, p = 0.044, described by the author as fragile); BS-RoFormer's onset F improved from 0.83 to 0.88 when given the whole track rather than a 5 s excerpt. — [arXiv 2609.04224](https://arxiv.org/html/2609.04224); [companion repo](https://github.com/dingchuxin/MSS_drum_fidelity_eval)
- That author's guidance: onset-location analyses on stems from any strong modern separator are comparatively safe, dynamics/attack-shape analyses are not, and SCNet-XL was the transient-faithful choice. The paper reports no tolerance tighter than +/-50 ms, no timing error in ms, and no comparison against detecting onsets on the mixture. — [arXiv 2609.04224v1](https://arxiv.org/html/2609.04224v1)
- Separation-then-onset-detection versus direct transcription (ISMIR 2026): better on kick and snare, worse on toms/hi-hats/cymbals and overall (details in section 3). — [arXiv 2608.01093](https://arxiv.org/pdf/2608.01093)
- STRUM observed that only 89.0 % of human-charted drum events lie within +/-100 ms of any detected audio onset, capping recall for audio-driven charting regardless of separation. — [arXiv 2605.12135](https://arxiv.org/html/2605.12135)

Vocal / melody transcription:
- A Mel-RoFormer pretrained for vocal separation and then fine-tuned as a transcriber reached onset F (COn) 0.819 on MIR-ST500 at 50 ms tolerance (SpecTNT 0.801, MERT 0.775), converged in under 15k steps versus about 50k for training from scratch, and the from-scratch model was reported as markedly worse (no number given). — [Wang et al., arXiv 2409.04702](https://arxiv.org/html/2409.04702v1)

Artifact mechanisms:
- Mask-based separation that edits STFT magnitudes and reuses mixture phase yields an inconsistent spectrogram whose inverse shows pre-echo before transients and smeared attacks, worse with longer windows; in a kick/snare/hi-hat study with N = 2048, hop 512 at 44.1 kHz (4421 onsets), a transient-restoration variant of Griffin-Lim cut pre-echo energy by about 15 dB with oracle magnitudes but only about 3 dB in a realistic decomposition. — [Dittmar & Müller, DAFx 2015](https://www.ntnu.edu/documents/1001201110/1266017954/DAFx-15_submission_31.pdf)
- Spectrogram-domain separators were reported to damage instrument attacks, with SDR hiding the damage. — [arXiv 1911.13254](https://arxiv.org/pdf/1911.13254)
- A coarser STFT (4096 window / 1024 hop) reduced drum separation quality by about 1 dB in a controlled BSRNN study, attributed to lost time resolution. — [arXiv 2603.09187](https://arxiv.org/html/2603.09187v1)
- Chunked inference can leave seams: python-audio-separator's long-file chunk mode concatenates chunks without crossfading and warns of occasional boundary artifacts; overlap settings trade speed for seam quality. — [audio-separator docs](https://nomadkaraoke.github.io/python-audio-separator/)
- Generative separators can shift events in time: the 2026 token-LM separator notes occasional temporal misalignment in fast passages and weak drum transients (drums ViSQOL 3.44 vs 3.77-3.88 for discriminative baselines). — [arXiv 2604.09371](https://arxiv.org/html/2604.09371v2)
- Timing offsets also enter before separation: the All-In-One maintainers warn that different MP3 decoders shift audio by about 20-40 ms and advise converting to WAV first. — [mir-aidj/all-in-one README](https://github.com/mir-aidj/all-in-one)
- Limiting in commercial masters distorts drums more than bass/other and costs separators the most on the drum stem. — [arXiv 2208.14355](https://arxiv.org/pdf/2208.14355)

### Inferences
- "Stem split first" is supported for (a) downbeat/meter and structure analysis, (b) suppressing melodic interference before drum transcription, and (c) assigning onsets to instruments. It is NOT shown to improve plain beat tracking, and state-of-the-art beat trackers now do without it.
- The stage that should fix final note timestamps is an open design choice the literature does not settle. A conservative design uses stems to decide WHAT happened and WHICH instrument (classification/gating) and then refines WHEN against the original mixture (e.g. snap each stem-derived onset to the nearest mixture onset-envelope peak within a few tens of ms). This sidesteps pre-echo and attack reshaping, at the cost of an extra step. This is my recommendation, not a published result.
- Upper bounds on timing disturbance from the mechanism: a mask applied on a 2048-sample STFT can spread energy up to one window (about 46 ms at 44.1 kHz, my calculation) ahead of a transient, and a 4096-sample window about 93 ms; actual onset-detector shifts will be far smaller because pre-echo is low-level, but an energy-threshold or backtracking detector can be pulled early. Modern complex-mask models with 10 ms hops (BS-RoFormer) should behave better than magnitude-mask/mixture-phase models (Spleeter, LarsNet), consistent with Spleeter's much lower onset F (0.72).
- The published tolerances (+/-50 ms for onsets and drum transcription, +/-70 ms for beats, +/-100 ms in STRUM) are an order of magnitude looser than millisecond-level charting needs; "onset F 0.93 at 50 ms" says nothing about whether the median error is 2 ms or 20 ms. The user should measure this directly: run candidate separators on multitracks with ground-truth stems (MUSDB18-HQ, MoisesDB) or MIDI-aligned drums (StemGMD), detect onsets on true versus separated stems with the same detector, and report signed error distributions and F at +/-5/10/20 ms.
- Prefer deterministic, mask-based, sample-aligned separators (SCNet / RoFormer / HT-Demucs families) over latent-diffusion, vocoder or token-LM separators for this use case; the generative ones offer perceptual gains but explicitly give up sample alignment.
- Use the highest-quality inference settings rather than fast ones (overlap-add with windowing, whole-track context, no hard chunk concatenation), since offline charting has no latency constraint and context length measurably affects attack rendering.
- Hygiene steps with direct evidence: decode compressed audio to WAV once and use that same decode for separation, analysis and gameplay; loudness-normalise the input before separating.
- Robustness: a fixed "drum-stem only" rhythm analysis fails on drum-less or sparsely percussive music (Spleeter drum branch collapse; STRUM discarding 37 % of candidates on drum-stem level). The pipeline needs a per-song check of stem energy and a fallback to mixture-based analysis or other stems.

### Gaps
- No paper found reports onset-timing bias or jitter in milliseconds introduced by neural source separation, nor onset F at tolerances below 50 ms. The "premature apparent onsets in frequency-domain models" observation is cited by Ding (2026) from a thesis-style companion study and is qualitative only.
- No controlled study found compares (i) onset detection on the mixture, (ii) on a separated stem, and (iii) on the true stem with the same detector at tight tolerances.
- The Ding (2026) study is a single-author, un-reviewed preprint, uses one checkpoint per architecture and a simple spectral-flux detector; its arXiv ID suggests September 2026 while the listed date is 12 July 2026.
- The effect of time-shift test-time augmentation ("shifts") or ensemble averaging on transient sharpness was not found in any source.
- Zehren et al. (ISMIR 2024) analysis of the ADTOF transcriber could not be read in full (PDF not parseable); its abstract does not mention separation.
- Evidence for separation helping guitar/bass/keys note transcription was not researched.
- Two hobby projects that split stems and chart each part (GitHub "soundwave", "STEMSTAGE") appeared in search results but were not examined.

---

## 5. Best open-source tools and checkpoints to build on (maintenance, licences, compute, speed)

### Takeaway
The practical stack as of December 2026 is python-audio-separator (MIT, v0.49.1 released 2026-12-01, wraps Demucs / MDX / MDXC-RoFormer checkpoints) or ZFTurbo's Music-Source-Separation-Training for running and fine-tuning RoFormer / SCNet / MDX23C models, with Demucs itself archived since 1 Jan 2025. Code licences are mostly MIT, but weight licences are the real risk: Demucs weights carry an unresolved MIT-vs-research-only ambiguity, and community checkpoints are trained on undisclosed or non-commercial data.

### Cited Findings
- facebookresearch/demucs was archived (read-only) on 2025-01-01; the author states it is no longer maintained and only important fixes go to the fork at adefossez/demucs. Code licence: MIT. — [facebookresearch/demucs](https://github.com/facebookresearch/demucs)
- Demucs models: htdemucs (default; MUSDB + 800 songs), htdemucs_ft (per-stem fine-tunes, about 4x slower), htdemucs_6s (adds guitar/piano), hdemucs_mmi (v3 retrained on MUSDB + 800), mdx (MUSDB-HQ only), mdx_extra (extra data including the MUSDB test set). — [demucs README](https://github.com/facebookresearch/demucs)
- Demucs resource notes: at least 3 GB GPU RAM (about 7 GB with defaults), transformer models limited to 7.8 s segments, CPU processing about 1.5x track duration, `--shifts N` multiplies run time by N, default overlap 0.25. — [demucs README](https://github.com/facebookresearch/demucs)
- A Hugging Face thread opened in August (year not shown; replies through autumn) asks whether the `license: mit` tag on the HTDemucs weights is intended, pointing to earlier Demucs issues that called the weights research-only because of MUSDB terms; several commercial developers repeated the question and no author reply appears. — [HF discussion on adefossez/HTDemucs](https://huggingface.co/adefossez/HTDemucs/discussions/1)
- python-audio-separator ("audio-separator" on PyPI): version 0.49.1 on 2026-12-01, MIT, Python 3.10+, supports MDX-Net, VR, Demucs and MDXC (incl. RoFormer .ckpt/.yaml), CUDA 11.8/12.2, Apple MPS/CoreML, experimental DirectML (RoFormer falls back to CPU), 11 ensemble algorithms and presets; weights are pulled on first use from the project's release mirror or the UVR model repo / Meta CDN with SHA-256 checks. Weight licences are not stated; the project asks users to credit UVR. — [PyPI audio-separator](https://pypi.org/project/audio-separator/)
- audio-separator's listed scores: htdemucs_ft vocals 10.8 / drums 10.1 / bass 11.9; htdemucs 10.0 / 9.4 / 11.3; htdemucs_6s 9.7 / 8.5 / 10.0; BS-RoFormer vocal checkpoint (ep_317) vocals 12.9 / instrumental 17.0. Its documented models are dominated by vocal/instrumental checkpoints; drum-kit (DrumSep) models are not mentioned in the docs I could read. — [audio-separator docs](https://nomadkaraoke.github.io/python-audio-separator/)
- Since audio-separator 0.47.0 RoFormer overlap defaults to the model's own config (4 or 8), costing about 4-6x more forward passes than earlier versions; `--mdxc_overlap=2` trades seam quality for speed; long-file chunking concatenates without crossfade. — [audio-separator docs](https://nomadkaraoke.github.io/python-audio-separator/)
- ZFTurbo's Music-Source-Separation-Training (MSST) supports MDX23C, HTDemucs, BS-RoFormer, Mel-Band RoFormer, SCNet (unofficial), BandIt Plus, Swin-UperNet and segmentation-model backbones, later adding BSMamba2 and Conformer plus multi-GPU and LoRA fine-tuning; it cites the benchmark paper arXiv 2305.07489; configs assume a 48 GB A6000 for training. — [MSST README snapshot](https://github.com/ZFTurbo/Music-Source-Separation-Training/blob/016f103397b8ca83fd718aba530ca306485d93dd/README.md?plain=1); [DocSearch index, Aug 2026](https://docsearch.algolia.com/mcp/docs/repo/zfturbo/music-source-separation-training)
- MSST's own pretrained list includes single-stem HTDemucs4 fine-tunes (drums 11.13, bass 11.96 on its test) and an MDX23C trained only on MUSDB18-HQ (7.15 average on MUSDB test). MSST checkpoints of BS-RoFormer and SCNet-XL with published drum SDRs of about 11.6 and 11.5 dB were the ones used in the 2026 rhythm-fidelity study. — [MSST README snapshot](https://github.com/ZFTurbo/Music-Source-Separation-Training/blob/016f103397b8ca83fd718aba530ca306485d93dd/README.md?plain=1); [arXiv 2609.04224v1](https://arxiv.org/html/2609.04224v1)
- All-In-One (allin1; MIT) bundles Demucs demixing with beat, downbeat, tempo and section analysis; its README reports 10 songs (33 min of audio) processed in 73 s on an RTX 4090, and requires madmom from git plus NATTEN. — [mir-aidj/all-in-one](https://github.com/mir-aidj/all-in-one)
- Speed reference points: SCNet CPU RTF 0.669 single-thread versus HT Demucs 1.38; SFC-Locoformer Medium RTF 0.0035 on an H200; LarsNet RTR 0.016 (Titan V) / 0.15 (Xeon CPU); Separate-and-Detect's diffusion separator needs about 25 s per 10 s clip on an RTX 6000 Ada. — [arXiv 2401.13276](https://arxiv.org/pdf/2401.13276); [arXiv 2602.08671](https://arxiv.org/pdf/2602.08671); [PRL 2024](https://re.public.polimi.it/retrieve/b3d5bdae-7864-4379-9af5-1215cc21ab1a/1-s2.0-S0167865524001351-main.pdf); [arXiv 2608.01093](https://arxiv.org/pdf/2608.01093)
- Research code stated as released: SubRoFormer (code + checkpoints), SFC (code + pretrained), DiCoSe (code + checkpoints), Banquet "query-bandit", Inverse Drum Machine, LarsNet (code + pretrained), Separate-and-Detect, MSS_drum_fidelity_eval (MIT). — [arXiv 2611.08130](https://arxiv.org/abs/2611.08130); [arXiv 2602.08671](https://arxiv.org/pdf/2602.08671); [arXiv 2412.06965](https://arxiv.org/pdf/2412.06965); [arXiv 2406.18747](https://arxiv.org/html/2406.18747v2); [arXiv 2505.03337](https://arxiv.org/pdf/2505.03337); [LarsNet page](https://polimi-ispl.github.io/larsnet); [arXiv 2608.01093](https://arxiv.org/pdf/2608.01093); [GitHub repo](https://github.com/dingchuxin/MSS_drum_fidelity_eval)
- Training-data licences that propagate to anyone training or fine-tuning: MUSDB18 academic-only, MoisesDB non-commercial (CC BY-NC-SA 4.0). — [sigsep](https://sigsep.github.io/datasets/musdb.html); [moises-db](https://github.com/moises-ai/moises-db)

### Inferences
- Suggested starting configuration for the user's offline pipeline: audio-separator or MSST as the runner; a 4-stem model from the SCNet-XL / BS-RoFormer class for drums+bass (SCNet-XL if attack fidelity is the priority per section 4), htdemucs_ft as a well-understood baseline, and optionally a MelBand-Roformer or SCNet DrumSep model for kick/snare sub-stems. Benchmark each on the in-house onset-timing test before committing.
- Compute is not a constraint for offline charting: even transformer separators run far faster than real time on a single modern GPU, and CPU-only operation is feasible with SCNet/Demucs (about 0.7-1.5x real time).
- If the charting tool will be distributed or monetised, weights are the legal exposure, not code: no source confirms a commercial-use grant for Demucs weights or the community RoFormer/DrumSep checkpoints. For a personal or research project this is low-risk; for a product it needs explicit clearance or self-training on licensed data.
- Because Demucs is archived and BS-RoFormer's authors released no code, the ecosystem depends on community re-implementations and checkpoints (MSST, UVR, MVSEP); pin exact checkpoint hashes and versions so charts are reproducible.

### Gaps
- Not verified (search budget exhausted): licences and current maintenance status of Ultimate Vocal Remover GUI, lucidrains/BS-RoFormer, the MSST repository itself (licence not shown in the README snapshot), the official SCNet repo, SubRoFormer, LarsNet and the viperx / Kim / unwa / jarredou community checkpoints.
- No sourced GPU real-time factor or VRAM figure was found for BS-RoFormer or Mel-RoFormer checkpoints at typical inference settings.
- Whether python-audio-separator's bundled model list now includes DrumSep, SCNet or 6-stem "BS Roformer SW" checkpoints is unverified (only part of the PyPI page and the docs landing page were readable).
- Whether All-In-One's quoted 73 s for 10 songs includes Demucs demixing time is not stated; the Demucs variant it uses is not named in the README.
- The dates of the Hugging Face licence thread lack a year in the fetched text.

---

## 6. 2025-2026 developments: generative / flow-matching separators, foundation-model and prompt-based separation, and whether they matter here

### Takeaway
2025-2026 brought prompt-driven and generative separation (Meta's SAM Audio, Sony's FLOMSS flow-matching separator, diffusion/consistency refiners, token-language-model separators, latent-diffusion drum-kit separation) and a new "music source restoration" task, but for a timing-critical offline pipeline these are mostly not the right tool: they optimise perceptual quality, several explicitly sacrifice sample alignment or sharp drum transients, and none reports onset-timing fidelity. The 2026 advances that do matter are discriminative ones (SubRoFormer, SFC-Locoformer, learned band splitting) plus the first rhythm-oriented evaluations of separators.

### Cited Findings
- SAM Audio (Meta, arXiv 19 Dec 2025) is a flow-matching diffusion transformer operating in a DAC-VAE latent space at 25 Hz, in 500 M / 1 B / 3 B sizes, prompted by text, video masks or time spans; it generates target and residual jointly. — [Shi et al., arXiv 2512.18099](https://arxiv.org/html/2512.18099v1)
- SAM Audio's repository is under a "SAM License", checkpoints are gated on Hugging Face, a CUDA GPU is recommended, and the README gives subjective scores only (large model: music 4.22, instruments "wild" 3.66, instruments "pro" 4.49) with no MUSDB SDR; span prediction and candidate re-ranking improve quality at a latency and memory cost. — [facebookresearch/sam-audio](https://github.com/facebookresearch/sam-audio)
- FLOMSS (Sony, arXiv Oct 2026) studies flow matching for 4-stem full-band stereo separation on MUSDB18-HQ, including mixture-consistency constraints, and claims competitive objective and subjective results. — [Cui et al., arXiv 2610.17821](https://arxiv.org/abs/2610.17821)
- Diffusion + consistency refinement stacked on a deterministic BS-RoFormer lifted MUSDB18-HQ average SDR from 9.84 to 10.41 dB in one sampling step, whereas stacking a second deterministic model gave no gain; the authors also note deterministic models generally lead generative ones on objective metrics. — [arXiv 2412.06965](https://arxiv.org/pdf/2412.06965)
- A token-language-model separator (Alibaba, Apr 2026) autoregressively generates codec tokens for four stems at 48 kHz, was trained on BS-RoFormer pseudo-labels, trails discriminative baselines on drums (ViSQOL 3.44 vs 3.77-3.88) and is not sample-aligned. — [arXiv 2604.09371](https://arxiv.org/html/2604.09371v2)
- Separate-and-Detect (ISMIR 2026) performs 5-stem drum-kit separation with latent diffusion at 16 kHz mono through a VAE and HiFi-GAN vocoder (305 M-parameter denoiser), beating LarsNet on mel-spectrogram error (1.88 vs 5.17) and FAD (0.33-0.41 vs 1.42); sampling takes about 25 s per 10 s clip. — [arXiv 2608.01093](https://arxiv.org/pdf/2608.01093)
- Banquet-style query-based separation removes the fixed-stem constraint with one decoder but still trails HT-Demucs on drums and bass and collapses on long-tail instruments. — [arXiv 2406.18747](https://arxiv.org/html/2406.18747v2)
- Music Source Restoration emerged as a task and challenge in 2025-2026 (MSRBench: 2,000 ten-second 48 kHz clips with parallel processed/unprocessed stems under 13 degradation conditions; winner used cascaded BS-RoFormers), and Apollo (ICASSP 2025) addresses codec-damage restoration. — [arXiv 2601.04343](https://arxiv.org/html/2601.04343v1); [arXiv 2409.08514](https://arxiv.org/abs/2409.08514v2)
- Discriminative 2026 progress: SubRoFormer (Nov 2026; 10.63 dB no extra data, 11.59 dB with 500 songs from a single model), SFC on TF-Locoformer (Feb 2026; 9.95 dB cSDR at 16 M parameters), Dynamic Band Splitting (Oct 2026; consistent gains across four band-split backbones with far fewer parameters). — [arXiv 2611.08130](https://arxiv.org/abs/2611.08130); [arXiv 2602.08671](https://arxiv.org/pdf/2602.08671); [arXiv 2610.14993](https://arxiv.org/pdf/2610.14993)
- 2026 also produced the first evaluations aimed at rhythm research rather than listening quality: the "Beyond SDR" drum-fidelity study and its open evaluation code. — [arXiv 2609.04224](https://arxiv.org/html/2609.04224); [GitHub](https://github.com/dingchuxin/MSS_drum_fidelity_eval)
- A May 2026 preprint (STRUM) shows the user's proposed architecture already being built end-to-end for Clone Hero charts: Demucs 6-stem split, then independent per-instrument onset/pitch chains, merged to MIDI. — [arXiv 2605.12135](https://arxiv.org/html/2605.12135)

### Inferences
- For millisecond-accurate charting, generative separators are a poor fit in 2026: latent codecs at 25 Hz (SAM Audio) or 12.5 Hz token rates, vocoder resynthesis, and non-sample-aligned outputs all weaken the link between the output waveform's attack position and the original recording. They may be useful later as optional "audition" stems or for prompt-driven extraction of unusual instruments, not for timing.
- A generative refiner on top of a deterministic separator (DiCoSe pattern) raises SDR, but whether it preserves or relocates transients is unmeasured; treat it as unproven for this use.
- Query/prompt-based separation matters to the user only if chart lanes need instruments outside the fixed stems (e.g. "synth lead", "claps"); current quality on such long-tail targets is low.
- The most relevant near-term research direction for the user is not a new separator but timing-aware evaluation; reusing the open MSS_drum_fidelity_eval code with tighter tolerances would be a cheap way to pick a separator on evidence.

### Gaps
- SAM Audio's music-separation numbers against Demucs/BS-RoFormer, its latency table, sampling rate, and whether the SAM License allows commercial use were not in the retrievable text.
- FLOMSS's actual SDR, sampling-step count, speed and code status were not retrievable (abstract only).
- AudioSep and other text-queried universal separators were not researched; no claim about them is made here.
- I found no foundation-model-based (e.g. MERT / music-LM encoder) separator with MUSDB18-HQ results in 2025-2026 beyond the items listed.
- No 2025-2026 source evaluates any generative or prompt-based separator for onset or beat accuracy.
