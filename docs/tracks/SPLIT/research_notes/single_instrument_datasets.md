# Single-instrument transcription datasets with precise note-onset truth (drums, bass, guitar, piano, vocals)

*Checked 2026-12-09. For Zenodo records, the licence, version, file list and sizes come from each record's own metadata, read through the Zenodo REST API (`https://zenodo.org/api/records/<id>`). The record page is cited. Sizes are decimal GB. A "range listing" means I read a zip's central directory over HTTP Range requests without downloading the archive.*

## Guitar: GuitarSet, IDMT-SMT-Guitar, EGDB, GAPS, Guitar-TECHS, SynthTab, DadaGP (plus EGSet12 and GOAT)

### Takeaway
GuitarSet is still the best-documented guitar dataset with real audio and onset truth: annotations come from a hexaphonic pickup, and human-validated onsets are snapped to an onset-strength peak computed on a 5.8 ms grid. It is CC BY 4.0, and its zips can be downloaded one at a time from Zenodo. No guitar dataset states a measured onset precision in milliseconds. For electric guitar there are EGDB (240 DI recordings, onsets found by an onset detector and checked by hand, licence not stated), Guitar-TECHS (truth from a MIDI pickup, CC BY 4.0, 12 musical excerpts) and EGSet12 (12 pieces, CC BY 4.0). GAPS uses YouTube audio and its licences conflict. SynthTab is synthetic and CC BY-NC 4.0. Both suit training more than precise timing reference. DadaGP has no audio.

### Cited Findings
**GuitarSet (acoustic guitar; hexaphonic pickup plus microphone; real recordings)**
- Zenodo record 3371780, v1.1.0, CC BY 4.0. It has 5 files, 8.20 GB in total: `annotation.zip` 39.1 MB, `audio_mono-pickup_mix.zip` 0.68 GB, `audio_mono-mic.zip` 0.66 GB, `audio_hex-pickup_original.zip` 3.21 GB and `audio_hex-pickup_debleeded.zip` 3.61 GB — [Zenodo 3371780](https://zenodo.org/records/3371780)
- `audio_mono-mic.zip` holds 360 WAV files named like `00_SS3-84-Bb_comp_mic.wav` and `05_BN3-119-G_solo_mic.wav`. Comp and solo takes are separate files — [range listing of audio_mono-mic.zip](https://zenodo.org/records/3371780/files/audio_mono-mic.zip)
- Six experienced guitarists each played 30 excerpts: 3 progressions (12-bar blues, Autumn Leaves, Pachelbel's Canon) × 5 genres × 2 tempi, comping first and then soloing. That is 30.47 minutes per player and "just over 3 hours" in total. The microphone is a Neumann U87 placed about 30 cm in front of the 18th fret, beside the six hexaphonic channels — [GuitarSet paper, ISMIR 2018](https://zenodo.org/records/1492449/files/188_Paper.pdf)
- How the onset truth was made, from the same paper:
  - The hex recordings were de-bled (KAMIR) and given a rough transcription with pYIN-note per string. Annotators then validated it manually.
  - A human-estimated onset ã is moved to the maximum of Ga(t) = E(t)·Na(t)·N(ã, σ²), where Na is spectral flux with lag l = 5.8 ms ("the hop length in time of the analysis window") and σ = 30 ms. The search window is [max(a_prev + 50 ms, ã − 3σ), ã + 3σ].
  - Offsets are estimated automatically.
  - The paper says inter-string onsets in fast strums are "only milliseconds apart ... very difficult for humans to manually annotate precisely".
  - No onset error in ms is stated.
  — [GuitarSet paper](https://zenodo.org/records/1492449/files/188_Paper.pdf)
- mirdata's quick-reference table lists GuitarSet's licence as MIT. This conflicts with CC BY 4.0 on the Zenodo record and likely refers to code — [mirdata quick reference](https://mirdata.readthedocs.io/en/stable/source/quick_reference.html); contradicted by [Zenodo 3371780](https://zenodo.org/records/3371780)
- A separate 2026 Zenodo record titled "GuitarSet" (18308760) holds only a 34.2 MB `GuitarSet_Split.rar` and has no description. It is not the official release — [Zenodo 18308760](https://zenodo.org/records/18308760)

**IDMT-SMT-Guitar V2 (electric and acoustic guitar; DI or one condenser mic; real recordings)**
- Zenodo 7544110, CC BY-NC-ND 4.0, one zip `IDMT-SMT-GUITAR_V2.zip` of 1.33 GB. There are four subsets:
  1. About 4,700 note events across licks and playing techniques, played on 3 guitars, 24-bit.
  2. 400 note events, each played on 2 guitars, one note event per file.
  3. Five short pieces with XML parameter annotations.
  4. 64 short pieces × 2 tempi × 3 guitars, with onset, chord and rhythm annotations.

  The record does not describe how the onsets were annotated or how precise they are — [Zenodo 7544110](https://zenodo.org/records/7544110)
- The zip has 4,292 entries: 1,173 WAV, 810 TXT, 745 CSV, 667 XML, and Sonic Visualiser files — [range listing](https://zenodo.org/records/7544110/files/IDMT-SMT-GUITAR_V2.zip)
- The EGDB authors note that IDMT-SMT-GUITAR "contains only 17 unique guitar licks with groundtruth labels for building transcription models" — [EGDB paper](https://arxiv.org/abs/2202.09907)

**EGDB (electric guitar; hexaphonic pickup summed to DI; amp re-renders)**
- A professional guitarist played 240 unique tabs to a click track, giving 118 minutes of DI audio. The DI signal came from a hexaphonic pickup through a 6-output DI box. Onset truth was made in three steps:
  1. Expected onsets were computed from the tab and its BPM.
  2. An onset detector was run on each string's DI signal.
  3. Each detected onset took the pitch of the nearest expected onset.

  The first author checked all 240 recordings by hand; "only very few onset labels have to be (and are) manually corrected". Offsets are set to onset plus expected duration and are "less reliable". Re-renders use Guitar Rig 5 amp models (Mesa Boogie Mark V, Fender Twin, Marshall JCM2000, Roland JC120, among others). Evaluation used ±50 ms — [EGDB paper (ICASSP 2022)](https://arxiv.org/abs/2202.09907)
- Download is a single Google Drive folder. The project page states no licence — [EGDB project page](https://ss12f32v.github.io/Guitar-Transcription/)
- A third party published a re-render of the EGDB DI tracks through BIAS FX2: Zenodo 12674910, CC BY 4.0, 1.04 GB — [Zenodo 12674910](https://zenodo.org/records/12674910)

**GAPS (classical guitar; real YouTube performances)**
- Zenodo 17152440 is CC BY-NC-SA 4.0 and contains only `gaps_v1_no_audio.zip` (7.0 MB): aligned MIDI, scores, downbeats and YouTube links. The record says a newer Hugging Face version "includes audio" and fixes a case-sensitivity bug in Soundslice IDs — [Zenodo 17152440](https://zenodo.org/records/17152440)
- The Hugging Face dataset card has the licence tag "mit". It describes 300 solo performances, 14 hours, over 200 performers and 16.4 GB, with audio included from v1.1 — [HF xavriley/GAPS](https://huggingface.co/datasets/xavriley/GAPS). **Licence conflict:** CC BY-NC-SA 4.0 on Zenodo against MIT on Hugging Face.
- The alignment was made as follows:
  1. Automatic score-to-audio alignment.
  2. Manual verification of downbeats in Soundslice's synchronised viewer, with corrections.
  3. Re-alignment.
  4. Selection of the 300 scores with the highest agreement.

  No precision in ms is stated — [GAPS paper (ISMIR 2024)](https://arxiv.org/abs/2408.08653)

**Guitar-TECHS (electric guitar; real recordings; MIDI pickup truth)**
- Zenodo 14963133, CC BY 4.0. It has nine per-category zips totalling 4.13 GB, which can be downloaded separately:
  - P1: `P1_chords` 0.98 GB, `P1_singlenotes` 0.11 GB, `P1_scales` 0.45 GB, `P1_techniques` 0.33 GB
  - P2: `P2_chords` 1.15 GB, `P2_singlenotes` 0.12 GB, `P2_scales` 0.47 GB, `P2_techniques` 0.40 GB
  - P3: `P3_music` 0.13 GB

  — [Zenodo 14963133](https://zenodo.org/records/14963133)
- Three players. Total duration is 5:12:02, but "musical excerpts" are only 12 pieces by player 3 (8:02). The guitars had a Fishman Triple Play Connect multi-track MIDI pickup that captured MIDI per string. Audio is 48 kHz, 32-bit float. MIDI has 6 tracks at 9,600 ticks per quarter note. Egocentric and exocentric mics, DI and amp signals were all captured. The paper calls the MIDI "precise labeling" but gives no latency or timing figure — [Guitar-TECHS paper (ICASSP 2025)](https://arxiv.org/abs/2501.03720)

**SynthTab (synthetic guitar rendered from DadaGP tabs)**
- About 6,700 hours, 15,211 tracks and 23 timbres (7 acoustic, 16 electric). Tabs are converted GuitarPro → JAMS → MIDI and rendered. Humanisation is added through MIDI CC perturbation — [synthtab.dev](https://synthtab.dev/)
- The README states: "SynthTab is released with CC BY-NC 4.0 license." The full set is under 2 TB on UR Box (zips under 50 GB each) and on Baidu Netdisk. A development set is also on UR Box. Parts can be downloaded separately by timbre directory, and JAMS/MIDI come as a separate zip of about 1 GB — [SynthTab README](https://raw.githubusercontent.com/yongyizang/SynthTab/main/README.md)
- Rendering used DawDreamer with VST instruments (Ample Sound guitars) — [SynthTab paper](https://arxiv.org/abs/2309.09085)

**DadaGP (tablature only; no audio)**
- 26,181 GuitarPro songs in 739 genres, plus a tokenised format — [DadaGP paper record, Zenodo 5624597](https://zenodo.org/records/5624597)
- Access is by request for research purposes ("contact Dadabots or Pedro Sarmento via email or twitter"). The repository shows an MIT licence, and no separate dataset licence is stated — [dadaGP GitHub](https://github.com/dada-bots/dadaGP)

**Newer guitar sets**
- EGSet12, Zenodo 11406378, CC BY 4.0. Twelve real solo electric guitar performances (379.8 s in total) on a Sire T7 Telecaster through a Yamaha B15 amp, recorded with an ECM8000 mic at 15 cm. It has 37 files (0.11 GB): WAV, GuitarPro and JAMS, each downloadable on its own — [Zenodo 11406378](https://zenodo.org/records/11406378)
- GOAT (ISMIR 2025) has 5.9 h of DI electric guitar plus 29.5 h of amp-augmented audio, annotated with GuitarPro tabs and tokens. Each song was checked by hand and fine-aligned to MIDI. Zenodo records 17811453 and 17706552 (CC BY 4.0) contain only the paper PDF — [Zenodo 17811453](https://zenodo.org/records/17811453); [GOAT paper](https://arxiv.org/abs/2509.22655)

### Inferences
- GuitarSet labels are refined against the hex-pickup signal on a 5.8 ms grid, so the quantisation alone is about ±2.9 ms. The mic is about 30 cm away, which adds roughly 0.9 ms of acoustic delay. GuitarSet is plausible at 10/20/50 ms and borderline at 5 ms until a per-file offset is measured.
- EGDB onsets come from an onset detector run on a clean per-string DI signal. They are probably consistent to within a few frames, but the detector's own latency is not documented, so the bias should be measured before using 5 ms.
- Guitar-TECHS truth comes from a pitch-to-MIDI pickup. Such converters need time to detect pitch, so a constant or pitch-dependent latency is likely. Measure it before treating the labels as onset-precise. This is unverified and the paper gives no figure.
- For "tens of real items", GuitarSet (360 files) and EGDB (240) are the main sources. Guitar-TECHS (12 excerpts) and EGSet12 (12) add a small electric test set. GAPS has a usable licence only if its non-commercial Zenodo terms are taken as binding; its audio is third-party YouTube content.

### Gaps
- No guitar dataset reports a measured onset error distribution in ms. I found no independent timing audit of GuitarSet, EGDB or Guitar-TECHS.
- EGDB's licence is not stated on its project page, and no LICENSE file was found.
- The GAPS audio format, the provenance of its redistribution rights, and the binding licence (CC BY-NC-SA 4.0 or MIT) are unresolved.
- Where GOAT's audio and tabs can be downloaded, and under what licence, could not be verified. Both Zenodo records hold only the paper.
- How IDMT-SMT-Guitar onsets were annotated, and how precise they are, is not described on its Zenodo page. The original DAFx/ICASSP papers were not checked.

## Bass: IDMT-SMT-Bass, IDMT-SMT-Bass-Single-Track, and bass transcription datasets with mixes

### Takeaway
Real-audio bass data with note onsets is scarce. IDMT-SMT-Bass-Single-Track has 17 bass lines with onset, offset, pitch, string and fret annotations (20.5 MB, CC BY-NC-ND 4.0), but no mixes. IDMT-SMT-Bass contains only isolated single notes. FiloBass (48 jazz tracks, CC BY 4.0) has hand-verified note annotations and bass stems separated with Demucs, but the original mixes are commercial. Slakh2100 is the only large set with bass plus a mix plus MIDI, and it is synthetic.

### Cited Findings
- **IDMT-SMT-Bass:** Zenodo 7188892, CC BY-NC-ND 4.0, one zip of 1.58 GB. About 4,300 WAV files (44.1 kHz, 24-bit) of single recorded notes, about 3.6 h, covering 10 playing techniques (5 plucking and 5 expression styles) — [Zenodo 7188892](https://zenodo.org/records/7188892)
- **IDMT-SMT-Bass-Single-Track:** Zenodo 7544099, CC BY-NC-ND 4.0, 20.5 MB. 17 bass lines in different styles. Each note is annotated with onset, offset, pitch, string, fret, plucking style and expression style. Pattern length and start are also annotated — [Zenodo 7544099](https://zenodo.org/records/7544099)
- The IDMT-SMT-Bass-Single-Track zip holds 17 WAV files (`audio/001.wav`–`017.wav`), 17 XML annotations, per-track note-parameter CSVs, beat CSVs, Sonic Visualiser projects, GPX tabs, MusicXML and score PDFs. It has no mix or backing audio — [range listing](https://zenodo.org/records/7544099/files/IDMT-SMT-BASS-SINGLE-TRACKS.zip)
- **FiloBass:** Zenodo 10069709, CC BY 4.0, `FiloBass_v1.0.0.zip` of 0.43 GB — [Zenodo 10069709](https://zenodo.org/records/10069709)
  - 48 tracks and more than 50,000 note events of professional jazz double bass from the Aebersold backing tracks used in FiloSax.
  - Bass is panned left. The bass stem was extracted from that single channel with Demucs, and notes were detected with Melodyne and corrected by hand.
  - Scores were re-aligned with the method of Nakamura et al., then MIDI was aligned to the activations of a pre-trained transcription model.
  - The paper says: "the backing tracks themselves are subject to copyright restrictions so we are unable to release these", but provides instructions for obtaining them. Separated stems, aligned MIDI with velocity, and MusicXML are released.
  - Its comparison table lists WJD Bass (41 tracks, beat-level), RWC-Jazz (37, manual, mix only) and MDB-bass-synth (71, frame-level, synthesised) as other bass resources.

  — [FiloBass paper (ISMIR 2023)](https://zenodo.org/records/10265335/files/000059.pdf)
- The FiloBass zip has 712 entries: 96 MP3, 288 MIDI, 192 XML and 96 JSON files (plus macOS metadata files) — [range listing](https://zenodo.org/records/10069709/files/FiloBass_v1.0.0.zip)
- **Slakh2100:** Zenodo 4599666, CC BY 4.0, one file of 104.32 GB. 2,100 mixes (145 h) from Lakh MIDI rendered with 187 sample-based patches. Every mix contains at least piano, guitar, drums and bass, and each comes with per-source audio and MIDI. Duplicated MIDI files were moved to an `omitted` directory, and the record advises against them for transcription. BabySlakh (Zenodo 4603870, 0.88 GB) is a small subset for prototyping — [Zenodo 4599666](https://zenodo.org/records/4599666); [Zenodo 4603870](https://zenodo.org/records/4603870)
- mirdata's quick-reference table has no bass-specific dataset — [mirdata quick reference](https://mirdata.readthedocs.io/en/stable/source/quick_reference.html)

### Inferences
- Only IDMT-SMT-Bass-Single-Track (17 items) and FiloBass (48) give real bass lines with note truth, which puts real bass at "tens of items" only if both are used.
  - FiloBass's onsets are tied to source-separated stems and to model-based re-alignment, so their precision is unproven at 5–10 ms.
  - FiloBass ships MP3 stems. MP3 encoder and decoder delay can shift the timeline unless it is compensated, so the label offset should be checked by cross-correlating an onset envelope with the label times before using tolerances under 20 ms.
- IDMT-SMT-Bass (isolated notes) can be assembled into synthetic bass lines with exact sample-level onsets, mixed by the team over backing. That gives exact truth but unrealistic phrasing.
- Slakh's bass labels are render-based and therefore consistent, but each patch's attack latency is unknown. A per-patch offset measurement would be needed before trusting the 5 ms tolerance.

### Gaps
- I found no dataset of real electric bass in pop or rock that has both note-onset truth and a distributable full mix.
- Annotation precision is not stated for IDMT-SMT-Bass-Single-Track or for FiloBass.
- WJD Bass and RWC-Jazz access terms were not checked.

## Piano: MAESTRO v3, MAPS, SMD, pop piano (POP909), and piano with accompaniment

### Takeaway
Disklavier datasets give the most precise real-audio onset truth of any instrument here:
- MAESTRO v3 states "∼3 ms" alignment. That figure is the resolution of its DTW alignment, not an independently measured error.
- SMD v2.1 says its accuracy is limited by Disklavier internal delays and the speed of sound.
- MAPS ENSTDk is generated from the ground truth.

All three are non-commercial share-alike (MAESTRO CC BY-NC-SA 4.0, SMD CC BY-NC-SA 3.0, MAPS CC BY-NC-SA 2.0 FR) and all can be fetched by part. POP909 is MIDI only. The new PCD-K (2026, CC BY-NC 4.0) adds Disklavier piano with orchestral accompaniment and mixtures.

### Cited Findings
- **MAESTRO v3.0.0:** 1,276 performances, 198.7 h. The full zip is 101 GB; the MIDI-only zip is 56 MB. Licence: "Creative Commons Attribution Non-Commercial Share-Alike 4.0 (CC BY-NC-SA 4.0)". The page says "Audio and MIDI files are aligned with ∼3 ms accuracy". Capture used Yamaha Disklaviers at the International Piano-e-Competition. v3 removed six recordings that included a string quartet. Download URLs:
  - `https://storage.googleapis.com/magentadata/datasets/maestro/v3.0.0/maestro-v3.0.0.zip`
  - `...-midi.zip`

  — [MAESTRO page](https://magenta.tensorflow.org/datasets/maestro)
- The ~3 ms figure comes from fine alignment by DTW on CQTs with hop length 64 at 22,050 Hz, which achieves "a resolution of ∼3ms". The DTW used a 2.5 s Sakoe-Chiba band to "account for small constant offsets ... and apply small sequence warps to recover from any occasional jitter". Some MIDI files where the clock had jumped were repaired by hand — [MAESTRO paper, ICLR 2019, appendix](https://arxiv.org/abs/1810.12247)
- The MAESTRO v3 zip has 2,567 entries (1,276 WAV + 1,276 MIDI + CSV, JSON, LICENSE and README). Its central directory was read with 4 range requests totalling 0.44 MB of a 108.45 GB file, so single performances can be fetched without the full archive — [range listing](https://storage.googleapis.com/magentadata/datasets/maestro/v3.0.0/maestro-v3.0.0.zip)
- A November 2026 preprint finds that widely used piano transcription datasets contain alignment errors, and that "fine-grained temporal misalignment" is the main type. The abstract gives no figures in ms — [arXiv 2611.14443](https://arxiv.org/abs/2611.14443)
- **MAPS** (Zenodo 18160555, v0.4, 2026-01-06; creators Emiya, Bertin, Badeau). Licence CC BY-NC-SA 2.0 FR. Twelve files totalling 18.56 GB:
  - Per-configuration zips, including `ENSTDkCl.zip` (2.61 GB) and `ENSTDkAm.zip` (2.66 GB).
  - `license.txt` and `readme.txt`.

  Audio comes from virtual pianos and a Yamaha Disklavier. "The audio was generated from the ground truth in order to ensure the accuracy of the annotation" — [Zenodo 18160555](https://zenodo.org/records/18160555)
- `ENSTDkCl.zip` holds 3,999 WAV/MID/TXT triplets. The record says MAPS overall has four categories: isolated notes, random chords, usual chords and pieces — [range listing](https://zenodo.org/records/18160555/files/ENSTDkCl.zip)
- **SMD MIDI-Audio Piano Music v2.1** (Zenodo 24585449, 2026-11-27). Licence CC BY-NC-SA 3.0, one zip of 3.23 GB. Students of the Hochschule für Musik Saar played a Yamaha Disklavier DCFIIISM4PRO, recorded with two cardioid condenser mics at 44.1 kHz stereo — [Zenodo 24585449](https://zenodo.org/records/24585449)
- The SMD page gives the release history:
  - v0 had global offsets between MIDI and audio, which the corrected files compensate.
  - v2 restored the pedal messages.
  - v2.1 removed duplicate notes in one Liszt file.

  It says "overall temporal accuracy is constrained by internal delays of the Disklavier and the speed of sound". The table has 50 entries. Licence: "Creative Commons Attribution-NonCommercial-ShareAlike 3.0 Unported License". Per-piece MIDI and CSV can be downloaded individually — [SMD page](https://www.audiolabs-erlangen.de/resources/MIR/SMD/midi)
- **SMD-synth**, a FluidSynth-style synthesised variant: Zenodo 4637908, CC BY 4.0, 1.26 GB — [Zenodo 4637908](https://zenodo.org/records/4637908)
- **PCD-K** (Zenodo 21528883, 2026-07-24). CC BY-NC 4.0, 0.75 GB. 70 excerpts of about 12 s from 15 piano concertos, re-performed on a Yamaha Disklavier. For each excerpt it provides isolated piano, piano MIDI, the orchestral accompaniment and the mixture, in dry and reverberant versions. Presented at ISMIR 2026 — [Zenodo 21528883](https://zenodo.org/records/21528883)
- **POP909:** the repository describes MIDI files (`index.mid`) plus beat, chord and key text annotations. No audio files are listed. The licence link reads "MIT license" — [POP909 GitHub](https://github.com/music-x-lab/POP909-Dataset). The paper record is [Zenodo 4245366](https://zenodo.org/records/4245366).
- mirdata lists MAESTRO (Piano Notes, CC BY-NC-SA 4.0) and the Jazz Trio Database (Piano Notes, MIT, audio on request) — [mirdata quick reference](https://mirdata.readthedocs.io/en/stable/source/quick_reference.html)

### Inferences
- Disklavier truth is captured by sensors, so it is the best candidate for 5 ms evaluation. Still:
  - MAESTRO's "~3 ms" is a DTW resolution claim.
  - SMD names Disklavier internal delay as the limit.
  - A 2026 preprint reports residual fine misalignment.

  Before scoring at 5 ms, the team should measure a per-file constant offset, for example by cross-correlating an onset envelope with the label times.
- A few tens of MAESTRO test-split files can be fetched by range from the GCS zip, or the 56 MB MIDI zip can be taken alone. MAPS ENSTDkCl or ENSTDkAm (about 2.6 GB each) and SMD (3.23 GB) are small enough to fetch whole.
- No pop piano dataset with captured onset truth was found. POP909 has no audio. PCD-K (classical concerto with orchestra) is the only piano set found that ships matched accompaniment.
- The "ENSTDk" zips are, by common usage, the Disklavier configurations of MAPS. The record itself does not say which zips are Disklavier and which are virtual pianos.

### Gaps
- I found no quantified audit (an ms distribution) of MAESTRO, SMD or MAPS onset alignment. The full text of arXiv 2611.14443 may hold one but was not read.
- The POP909 LICENSE text and how its MIDI was made (by hand, aligned to original audio) were not verified on its page.
- The SMD v2.1 Zenodo zip contents and how they relate to the concept DOI 10.5281/zenodo.10847280 were not listed.

## Drums: ENST-Drums, MDB Drums, IDMT-SMT-Drums, E-GMD, GMD, ADTOF, RBMA13, StemGMD, STAR Drums, Slakh drums

### Takeaway
E-GMD and GMD document alignment "within 2 ms". A November 2026 independent audit, which I found no sign of being peer reviewed, measured per-recording offsets: 13.8% of E-GMD test recordings are off by more than 25 ms and 7.8% by more than 50 ms. It publishes a CC BY 4.0 correction table. For 5/10/20 ms scoring the team needs this table or its own measurement. Real acoustic kits with manual or semi-automatic onsets are ENST-Drums (now on Zenodo, CC BY-NC-ND 4.0, includes minus-one accompaniment), MDB Drums (23 tracks, drum stem plus full mix, CC BY-NC-SA 4.0), IDMT-SMT-Drums (104 loops, kick/snare/hi-hat only) and RBMA13 (27 full mixes, annotations manual, licence unstated). None states a precision in ms. ADTOF-RGW/YT distribute no audio, only spectrograms on request, and its labels are about 20 ms accurate after correction, so it is unusable as an audio timing reference. STAR Drums (BSD-3-Clause on Zenodo) and Slakh have exact render-based labels in realistic mixes.

### Cited Findings
**E-GMD and GMD (electronic kit; MIDI captured from the kit and audio rendered on a Roland module)**
- **E-GMD:** 45,537 recordings of 1,059 unique sequences, each played back on 43 kits, 444.5 h in total. Zip 90 GB, MIDI-only 103 MB, with a Zenodo mirror. Licence "Creative Commons Attribution 4.0 International (CC BY 4.0)". Re-recorded on a Roland TD-17 and "aligned within 2ms of the original MIDI files". The page warns that "there were some errors in the recording process that resulted in unusable tracks" — [E-GMD page](https://magenta.tensorflow.org/datasets/e-gmd)
- The E-GMD paper says audio was recorded in real time into a DAW by a "semi-manual process", about 16 hours per kit, and repeats the "within 2ms" claim. Evaluation used a 50 ms tolerance — [E-GMD paper](https://arxiv.org/abs/2004.00188)
- The E-GMD zip has 91,108 entries (45,537 WAV + 45,537 MIDI). The central directory was read with 4 range requests (13 MB of 96.42 GB), so single performances or the test split can be fetched alone — [range listing](https://storage.googleapis.com/magentadata/datasets/e-gmd/v1.0.0/e-gmd-v1.0.0.zip)
- **Audit:** "Label timing corrections for the Expanded Groove MIDI Dataset (E-GMD)", Zenodo 24662153, 2026-11-29, by C. Della Libera. The offset table is CC BY 4.0 and the tool is MIT. No E-GMD audio or MIDI is included — [Zenodo 24662153](https://zenodo.org/records/24662153); [README](https://zenodo.org/records/24662153/files/README.md); [summary JSON](https://zenodo.org/records/24662153/files/egmd-label-offsets.summary.json)
  - Over all splits, 48.7% of recordings are within ±2 ms, and the signed median offset is −1.55 ms.

    | Split | Within ±2 ms | Within ±5 ms | Within ±25 ms | Beyond 10 ms | Beyond 25 ms | Beyond 50 ms | Max offset |
    |---|---|---|---|---|---|---|---|
    | Test | 38.0% | 58.9% | 86.2% | 29.8% | 13.8% | 7.8% (414 of 5,289 recordings) | 78 ms |
    | Train | | | | 15.2% | 8.1% | 2.5% | 117 ms |
    | Validation | | | | 23.2% | 10.2% | 1.3% | 88 ms |

  - The offset is constant within a recording (median drift 0.6 ms per minute). It is shared by all kits of one recording batch: kits 1–44 form one batch and kits 51–58 another. 99.3% of recordings are within 3 ms of their group's offset. The E-GMD MIDI note times are identical to GMD.
  - Example: in test performance `drummer5/eval_session/8`, the Acoustic Kit file has an offset of −61.97 ms ("every hit sounds 62 ms before its label"), while the Unplugged kit file has −3.18 ms.
  - Method: a spectral-flux onset envelope is cross-correlated with the label impulse train over ±150 ms. In validation, known injected shifts were recovered with a median absolute error of 0.2–1.0 ms and a 99th percentile of at most 3.1 ms. The offsets also agree with offsets implied by stock ADTOF detections (r = 0.986).
  - With corrected labels, the transcriber "Bassin" scores onset F1 of 94.0% at 20 ms and 94.7% at 50 ms on the test split. With the published labels its F1 is 90.2% at 50 ms and 72.9% at 20 ms.
  - To use it, add `offset_ms` from `egmd-label-offsets.csv` to the published note times. The audit is described in a 2026 paper ("Bassin: Drum Transcription with Velocity ... and an Audit of Label Timing in E-GMD").
- **GMD:** 1,150 MIDI files, 13.6 h, more than 22,000 measures, played on a Roland TD-11. Audio is "aligned ... to within 2ms". Full zip 4.76 GB, MIDI-only 3.11 MB. Licence "Creative Commons Attribution 4.0 International (CC BY 4.0)" — [GMD page](https://magenta.tensorflow.org/datasets/groove). mirdata lists Groove MIDI as CC BY-SA 4.0, which contradicts the dataset's own page — [mirdata quick reference](https://mirdata.readthedocs.io/en/stable/source/quick_reference.html)

**Acoustic kits with manual or semi-automatic onsets**
- **ENST-Drums:** Zenodo 21506051, 2026-07-23, creators Gillet and Richard (Telecom Paris). One file, `enst_drums_v1_1.tar.zst`, 9.61 GB. Conditions: "limited to research purposes. No commercial use", licence "CC BY-NC-ND 4.0". Three drummers, about 75 minutes each, 8 audio channels and 2 camera angles, "fully annotated" — [Zenodo 21506051](https://zenodo.org/records/21506051)
- From the ENST paper:
  - Per drummer, 17 sequences were played over "minus one" CD accompaniment and 24 over synthetic MIDI accompaniment. Totals are 143, 151 and 162 sequences and about 24k–29k strokes per drummer.
  - Dry and wet stereo mixes are provided.
  - Annotation was semi-automatic: onset detection on the individual channels, then manual correction by one annotator (the first author), verified a second time by the same annotator.
  - No precision is stated.

  — [ENST-Drums paper (ISMIR 2006)](https://zenodo.org/records/1415902/files/GilletR06.pdf)
- **MDB Drums:** 23 MedleyDB tracks, 7,994 onsets, 6 classes or 21 subclasses. "For each of the tracks drum only, full mix and the original multi-track wav files are included". Licence "Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International License". Hosted on GitHub — [MDB Drums GitHub](https://github.com/CarlSouthall/MDBDrums)
- MDB Drums annotation used madmom's OnsetDetector on the drum-only stems, then manual labelling. An automatic examination included a check for duplicate labels within a 50 ms window, followed by a manual cross-check. No precision is stated — [MDB Drums paper](https://www.open-access.bcu.ac.uk/6179/1/Southall2017a.pdf); [Georgia Tech project page](https://musicinformatics.gatech.edu/project/mdb-drums-dataset-for-automatic-drum-transcription)
- **IDMT-SMT-Drums V2:** Zenodo 7544164, CC BY-NC-ND 4.0, 0.29 GB. 608 WAV files, about 2:10 h. 104 drum loops (kick, snare and hi-hat only) from real kits, sample libraries and drum synthesisers. "The onsets of kick drum, snare drum and hi-hat have been manually annotated" (XML/SVL). 64 loops also come with perfectly isolated single tracks — [Zenodo 7544164](https://zenodo.org/records/7544164)
- **RBMA13:**
  - 30 tracks from the "freely available 2013 Red Bull Music Academy Various Assets sampler" (Bandcamp). Three tracks without drums are ignored. 1 h 43 min in total, full mixes with vocals.
  - Drum, beat and downbeat annotations were "manually created" and published at ifs.tuwien.ac.at/~vogl/datasets/.
  - Vogl et al. evaluated with a 20 ms tolerance and note that others use 30 or 50 ms.

  — [Vogl et al., ISMIR 2017](https://archives.ismir.net/ismir2017/paper/000123.pdf). The dataset page [ifs.tuwien.ac.at/~vogl/datasets](https://www.ifs.tuwien.ac.at/~vogl/datasets/index.html) returned HTTP 404 when fetched on 2026-12-09.

**Crowdsourced charts (ADTOF)**
- **ADTOF-RGW:** 114 h, 1,739 tracks. **ADTOF-YT:** 245 h, 2,924 tracks. Both use 5 classes. Charts come from rhythm games (Rock Band, Phase Shift, Clone Hero) via Rhythm Gaming World. Timing was corrected by snapping to beat-tracker beats (after Driedger et al.). As summarised from the article, original annotations were accurate to about 40 ms and alignment improved this to about 20 ms. Only spectrogram features are shared, not audio, with obfuscated track names, under a non-commercial licence that prohibits reconstructing audio. Data is available on request. Evaluation used a 50 ms tolerance via mir_eval — [Zehren et al., Signals 2023](https://www.mdpi.com/2624-6120/4/4/42)
- In the ISMIR 2021 paper, models "require the annotations to be roughly within 10 ms from the actual onset, whereas we usually witnessed discrepancies around 50 ms". An automatic sanity check, which involved an 80 ms limit, discarded 140 tracks — [ADTOF paper, ISMIR 2021](https://zenodo.org/records/5624527/files/000102.pdf)
- The Zenodo record 10084511 is restricted, "available upon request". It covers "359 hours" "as mel-scale spectrograms". Conditions: "free of charge for internal non-commercial use. No reverse engineering. Do not redistribute, modify, or disassemble the datasets" — [Zenodo 10084511](https://zenodo.org/records/10084511). The repository code is CC BY-NC-SA 4.0. Users can rebuild the dataset themselves from charts converted to PhaseShift format — [ADTOF GitHub](https://github.com/MZehren/ADTOF)

**Render-based drums in realistic mixes**
- **STAR Drums:** Zenodo 15690078, licence field "bsd-3-clause". 181.22 GB, split into six parts that must be concatenated (five of 32.21 GB and one of 20.07 GB), plus a 96.7 MB preview.
  - Construction: separate real recordings into drum and non-drum stems, run automatic drum transcription (ADT) on the drum stem, re-synthesise the drums from those labels with sample-based kits, and mix them back with the real non-drum stem. The authors claim "high temporal accuracy of annotations".
  - 18 classes; drum and non-drum stems are both provided.
  - MUSDB18 items need scripts to rebuild their mixes.
  - Published in TISMIR 8(1), 2025.

  — [Zenodo 15690078](https://zenodo.org/records/15690078)
- The STAR Drums preview zip has 96 entries, including 20 FLAC files and annotation CSVs — [range listing](https://zenodo.org/records/15690078/files/STAR_Drums_preview.zip)
- **StemGMD:** Zenodo 7860223 (part 1, 6 files, 186.83 GB) and 7882857 (part 2, 4 files, 29.95 GB), both CC BY 4.0. "Isolated Drum Stems for Deep Drums Demixing" — [Zenodo 7860223](https://zenodo.org/records/7860223); [Zenodo 7882857](https://zenodo.org/records/7882857)
- **Slakh2100:** every mix includes drums with per-source audio and MIDI. CC BY 4.0, 104.32 GB — [Zenodo 4599666](https://zenodo.org/records/4599666)

### Inferences
- E-GMD can support the team's 5/10/20 ms tolerances only after the per-recording offsets are applied or measured. Without correction, about 30% of test recordings are off by more than 10 ms, which mixes dataset bias into any backend's measured bias.
- The audit is one author's, recent and reproducible, since its tool is provided. Re-running its `estimate` mode on the team's own E-GMD subset is a cheap check.
- Its batch finding (kits 51–58 behave differently from 1–44) suggests stratifying any E-GMD subset by batch.
- ENST, MDB Drums, IDMT-SMT-Drums and RBMA13 come from onset detection plus human correction. Without a stated precision they are safest at 20 and 50 ms. Their 5/10 ms scores should be read as including annotation scatter.
- ADTOF cannot serve as audio-domain truth for this team. No audio is distributed, its terms forbid reconstructing audio, and its labels are about 20 ms accurate.
- STAR Drums and Slakh labels match the rendered drum audio by construction, except for each kit sample's attack latency. They are the only drum sets with exact labels inside realistic full mixes. Labels in the drum stems that STAR's ADT model missed or invented are re-synthesised, so the labels are consistent with the audio even where they differ from the original performance.

### Gaps
- No stated or measured onset precision (in ms) for ENST-Drums, MDB Drums, IDMT-SMT-Drums or RBMA13.
- No current download location or licence for the RBMA13 annotations (the dataset page returned 404), and no licence for the Bandcamp audio.
- StemGMD file names, kit count and hours were not verified. Its labels presumably inherit GMD/E-GMD-style timing but this is unverified.
- The "Bassin" audit paper's peer-review status is unknown. The six datasets used to validate the audit method are not named in the README.
- The exact sentence behind ADTOF's "~40 ms → ~20 ms" was not seen; it comes from a summary of the article.

## Vocals: note-onset truth (MIR-ST500, MIR-1K, Dagstuhl ChoirSet, Choral Singing Dataset, NUS-48E, VocalSet, TONAS, Cantoría, MedleyDB, N20EMv2, others) and the tolerance used

### Takeaway
Every vocal note-onset truth found is made by humans, often with Tony or a similar tool, or by score alignment, and it is inherently subjective. Two trained annotators of vocadito agree with only F ≈ 0.64 (0.74 ignoring offsets) on note metrics. The tolerance was not restated in the parts of the paper I read; mir_eval's defaults are presumed. The usable onset sets with permissive licences are:
- vocadito: 40 items, CC BY 4.0, two annotators.
- CSD: 200 recordings, CC BY-NC-SA 4.0, onsets "manually fine-tuned".
- Annotated-VocalSet: 3,560 exercise files, CC BY 4.0.
- N20EMv2: CC BY-SA 4.0.

MIR-ST500 (500 songs) has no stated annotation licence and its audio comes only from YouTube. TONAS, MIR-1K and MedleyDB are restricted. Dagstuhl ChoirSet, Choral Singing Dataset and Cantoría are choral and their notes are score-aligned or absent. mir_eval's default onset tolerance is 50 ms, the de facto standard.

### Cited Findings
- **mir_eval transcription defaults:** `onset_tolerance=0.05` s, `offset_ratio=0.2` and `offset_min_tolerance=0.05`. The matching criteria are "adopted from the MIREX Multiple fundamental frequency Estimation & Tracking ... Note Tracking" task — [mir_eval transcription.py](https://github.com/mir-evaluation/mir_eval/blob/main/mir_eval/transcription.py)
- **vocadito:** Zenodo 5578807, CC BY 4.0, 58.5 MB. 40 short solo excerpts in 7 languages, recorded on varied devices. It provides f0, "2 versions of note annotations (from 2 different annotators)" and lyrics — [Zenodo 5578807](https://zenodo.org/records/5578807). mirdata lists vocadito as CC BY-NC-SA 4.0, which contradicts Zenodo — [mirdata](https://mirdata.readthedocs.io/en/stable/source/quick_reference.html)
- Inter-annotator agreement on vocadito, with annotator 2 as reference:
  - F (onset and offset) mean 0.64 (range 0.34–0.88).
  - F without offsets mean 0.74.
  - Acc 0.83.

  The authors note it is "common to allow a tolerance window for where an onset is placed, and an even larger tolerance for where an offset is placed". Notes were made in Tony from pYIN estimates and corrected — [vocadito paper](https://arxiv.org/abs/2110.05580)
- The vocadito paper's Table 1 lists solo-vocal datasets with note annotations: DALI_multi (513), Molina/ISMIR2014 (38), TONAS (72), ChoirSet (20), cante100 (100) and vocadito (40). MIR-1K, iKala, MedleyDB and VocalSet have no notes — [vocadito paper](https://arxiv.org/abs/2110.05580)
- **MIR-ST500:**
  - 500 pop songs, 400 for training and 100 for testing, with vocal note labels and YouTube URLs. `get_youtube.py` downloads the audio with yt-dlp. The author will share cached audio "on request ... at their discretion". The README states no licence for the annotations, and a bug in the evaluation post-processing is noted — [MIR-ST500 GitHub](https://github.com/york135/singing_transcription_ICASSP2021)
  - The ICASSP 2021 paper says non-experts labelled the notes. Only labels agreed by both a transcriber and a verifier were kept. Onsets were then moved to the nearest unvoiced segment found by a classifier. The authors say the onset annotation "may be a little bit inconsistent". This is from a search summary of the paper; the full text was not read — [Wang & Jang, ICASSP 2021](https://scholars.lib.ntu.edu.tw/entities/publication/060bc457-9f07-4ca5-9e68-071571055f80/full)
  - A later repository describes it as about 30 hours of Chinese pop — [SVT_SpeechBrain README](https://github.com/guxm2021/SVT_SpeechBrain)
- **N20EMv2:** Zenodo 10814703, licence CC BY-SA 4.0. Eleven files totalling 11.47 GB: ten `data_sub*.zip` parts of 0.36–1.38 GB, each downloadable on its own, plus `annotations.json` of 1.4 MB. Audio and video of singing (TOMM 2024) — [Zenodo 10814703](https://zenodo.org/records/10814703)
- The SVT_SpeechBrain repository says N20EMv2 has "ground truth for lyrics and note events" but does not say how it was annotated. It also uses TONAS (72 songs, about 36 min) and ISMIR2014 (38 songs, about 19 min: 14 children, 13 adult male, 11 adult female) as evaluation sets — [SVT_SpeechBrain GitHub](https://github.com/guxm2021/SVT_SpeechBrain)
- **N20EM v1:** Zenodo 7545968, CC BY-NC-SA 4.0, 5.55 GB, including `accompaniment.zip` of 1.45 GB. Downloading implies agreement to Terms and Conditions, and "Commercial usage is strictly prohibited" — [Zenodo 7545968](https://zenodo.org/records/7545968)
- **CSD (Children's Song Dataset):** Zenodo 4916302 v1.1, CC BY-NC-SA 4.0, 1.85 GB — [Zenodo 4916302](https://zenodo.org/records/4916302)
  - 50 Korean and 50 English songs, sung by one professional female singer in two keys each, giving 200 recordings.
  - Note onsets and offsets were "manually fine-tuned along with the corresponding syllable". A piano reference tone was used "to ensure the alignment with vocal". Breaths are not onsets, and the end of a syllable is the note offset.
  - The singer sang along with background music tracks.
- **Annotated-VocalSet:** Zenodo 7061507, CC BY 4.0, 0.41 GB. Annotations for VocalSet (3,560 files, 20 singers, 17 techniques) with f0, note onset, offset, transitions, MIDI pitch and lyrics. The paper compares four methods of defining onset and offset — [Zenodo 7061507](https://zenodo.org/records/7061507); [Faghih & Timoney 2022](https://www.mdpi.com/2076-3417/12/18/9257)
- **VocalSet** itself: Zenodo 1442513, CC BY 4.0, 8.07 GB, about 10.1 h. The sung notes were not annotated — [Zenodo 1442513](https://zenodo.org/records/1442513); [Zenodo 7061507](https://zenodo.org/records/7061507)
- **TONAS:** Zenodo 1290722, restricted access. 72 flamenco a cappella excerpts (16 Deblas, 36 Martinete 1, 20 Martinete 2), averaging 30 s each, with "manual melodic transcriptions" by the COFLA team and Cristina López Gómez — [Zenodo 1290722](https://zenodo.org/records/1290722). mirdata marks it "on request" with a custom licence — [mirdata](https://mirdata.readthedocs.io/en/stable/source/quick_reference.html)
- **MIR-1K:** Zenodo 3532216, restricted. 1,000 clips of 4–13 s (133 min) from 110 karaoke songs, with voice and accompaniment on separate channels. Annotations are semitone pitch contours, unvoiced frames, lyrics and vocal/non-vocal segments; there are no note events — [Zenodo 3532216](https://zenodo.org/records/3532216)
- **Dagstuhl ChoirSet:** Zenodo 4618287 v1.2.3, licence field CC BY-NC-SA 4.0, one zip of 5.11 GB — [Zenodo 4618287](https://zenodo.org/records/4618287). mirdata lists it as CC BY 4.0 (conflict) — [mirdata](https://mirdata.readthedocs.io/en/stable/source/quick_reference.html)
  - 13 amateur singers, 81 takes, 55:30 in total.
  - Headset, larynx and dynamic close mics plus an ORTF pair.
  - Notes come from MIDI scores aligned by DTW anchored on manual beats, and are not described as manually corrected; no precision is stated. F0 was extracted with pYIN and CREPE.

  — [Rosenzweig et al., TISMIR 2020](https://transactions.ismir.net/articles/10.5334/tismir.48)
- **Choral Singing Dataset:** Zenodo 2649950, CC BY-NC 4.0, 1.07 GB. 16 singers (4 per section) singing 3 pieces a cappella, with f0, note annotations and "semi-synchronized MIDI files for each choir section" — [Zenodo 2649950](https://zenodo.org/records/2649950)
- **Cantoría:** Zenodo 5878677, CC BY-NC 4.0, 0.86 GB. 11 songs by an SATB quartet with organ. Individual tracks and SATB mixes are provided with and without the organ. Only automatically extracted F0 (pYIN and CREPE) is provided; there are no note annotations — [Zenodo 5878677](https://zenodo.org/records/5878677)
- **Erkomaishvili Dataset** (historic Georgian three-voice chant): Zenodo 6900514 v1.1, CC BY-NC 4.0 stated in the description, 1.06 GB — [Zenodo 6900514](https://zenodo.org/records/6900514). Its onsets were annotated manually in Sonic Visualiser — [Faghih & Timoney 2022, related work](https://www.mdpi.com/2076-3417/12/18/9257)
- **URSing:** Zenodo 6404999, CC BY 4.0, 16.78 GB. Isolated solo voice, mix with accompaniment, and video. No note annotations are described — [Zenodo 6404999](https://zenodo.org/records/6404999)
- **MedleyDB:** audio is restricted (Zenodo 1715175). mirdata lists only melody/F0 annotations (CC BY-NC-SA 4.0) — [Zenodo 1715175](https://zenodo.org/records/1715175); [mirdata](https://mirdata.readthedocs.io/en/stable/source/quick_reference.html)
- **DALI and cante100:** DALI has "Vocal Notes" but audio is do-it-yourself, with annotations under CC BY-SA 4.0. cante100 has notes with audio on request under a custom licence — [mirdata](https://mirdata.readthedocs.io/en/stable/source/quick_reference.html)

### Inferences
- Human vocal annotators disagree substantially, presumably at mir_eval's default 50 ms onset tolerance (vocadito F without offsets ≈ 0.74). Vocal results at 5 and 10 ms will mostly measure annotation convention: whether the onset is placed at the consonant or the pitched vowel. 50 ms should be treated as primary and 20 ms as a stress level. Reporting all four is still possible under the team's protocol.
- For tens of items with clean licences, the best combination is:
  - vocadito (40, CC BY 4.0, two annotators). Scoring against both annotators as an upper bound, as the vocadito authors' Amax does, is sensible.
  - CSD (200, CC BY-NC-SA 4.0), whose plain-style singing and syllable-based onsets suit a rhythm-game "note per syllable" convention.
  - Optionally N20EMv2 (CC BY-SA 4.0) once its annotation method is checked.
- MIR-ST500 is the only large set of full mixes with vocal note truth. Its audio depends on yt-dlp downloads from YouTube, which carries a terms-of-service and legal risk and makes the audio version unstable (re-encodes, missing videos), and its annotation licence is unstated.

### Gaps
- NUS-48E was not verified, though the vocadito table does not list it among note-annotated sets. Neither were the ISMIR2014 (Molina) download location and licence, or the current TONAS licence: the UPF page returned 403.
- The N20EMv2 annotation method and precision were not found. The Annotated-VocalSet onset precision and validation figures were not extracted: the MDPI page body failed to load and only the PDF abstract was read.
- No vocal dataset states an onset precision in ms.
- Whether CSD's background tracks are distributed is not stated. The search summary also said a newer version of the CSD record exists; that was not checked.

## Which datasets include the accompaniment (mix) alongside the isolated part?

### Takeaway
Matched accompaniment with isolated-part note truth exists for:
- Drums: MDB Drums, ENST-Drums, STAR Drums, Slakh.
- Bass and other instruments: Slakh (synthetic), and FiloBass (stems and MIDI; the mixes must be bought).
- Piano: PCD-K (orchestra).
- Vocals: MIR-ST500 (full mixes only, via YouTube) and N20EM (accompaniment zip).

GuitarSet, EGDB, IDMT-*, E-GMD, MAESTRO, MAPS, SMD, vocadito and CSD are isolated only, and the team would mix them over unrelated backing.

### Cited Findings
- **MDB Drums:** drum-only, full mix and original multitrack WAVs for each track — [MDB Drums GitHub](https://github.com/CarlSouthall/MDBDrums)
- **ENST-Drums:** 17 sequences per drummer over "minus one" accompaniment and 24 over MIDI accompaniment, plus dry and wet drum mixes. The Zenodo record thanks a publisher "for the background accompaniment sequences" — [ENST paper](https://zenodo.org/records/1415902/files/GilletR06.pdf); [Zenodo 21506051](https://zenodo.org/records/21506051)
- **STAR Drums:** drum stem, non-drum stem and mix. MUSDB18 items must be rebuilt with scripts — [Zenodo 15690078](https://zenodo.org/records/15690078)
- **Slakh2100:** each track has the mixture, per-source audio and MIDI, with piano, guitar, drums and bass in every mix — [Zenodo 4599666](https://zenodo.org/records/4599666)
- **RBMA13 and ADTOF:** full mixes only, no isolated drums. ADTOF has no audio at all — [Vogl et al. 2017](https://archives.ismir.net/ismir2017/paper/000123.pdf); [Zenodo 10084511](https://zenodo.org/records/10084511)
- **FiloBass:** isolated bass stems (from source separation) and aligned MIDI are released. The backing-track mixes are copyrighted and not released — [FiloBass paper](https://zenodo.org/records/10265335/files/000059.pdf)
- **PCD-K:** isolated piano, MIDI, orchestral accompaniment and mixture — [Zenodo 21528883](https://zenodo.org/records/21528883)
- **MIR-ST500:** vocal note labels plus YouTube URLs of the full songs — [MIR-ST500 GitHub](https://github.com/york135/singing_transcription_ICASSP2021)
- **N20EM v1** includes `accompaniment.zip` (1.45 GB) — [Zenodo 7545968](https://zenodo.org/records/7545968)
- **Isolated voice with a mix but no note annotations:** URSing (solo voice plus mix with accompaniment), MIR-1K (voice and accompaniment on separate channels), and Cantoría (individual tracks plus SATB mix with and without organ) — [Zenodo 6404999](https://zenodo.org/records/6404999); [Zenodo 3532216](https://zenodo.org/records/3532216); [Zenodo 5878677](https://zenodo.org/records/5878677)
- **MAESTRO v3** removed six recordings that had string quartet accompaniment, so it is solo piano only — [MAESTRO page](https://magenta.tensorflow.org/datasets/maestro)
- **IDMT-SMT-Bass-Single-Track** ships bass WAVs only, with no mix — [range listing](https://zenodo.org/records/7544099/files/IDMT-SMT-BASS-SINGLE-TRACKS.zip)

### Inferences
- For "isolated part mixed by the team over other backing", isolated sets with sample-aligned truth are best:
  - E-GMD after offset correction.
  - GuitarSet comp and solo takes, which can be layered because they are separate files over the same progressions.
  - EGDB DI.
  - MAESTRO, SMD and MAPS.
  - vocadito and CSD.

  The labels transfer unchanged if the isolated audio is mixed without resampling or time shifts.
- For realistic interference with exact labels, STAR Drums and Slakh are the only large options, and both are partly or fully synthetic. For real recordings with matched accompaniment, ENST (drums), MDB Drums (23 tracks) and PCD-K (piano, 70 short excerpts) are the options.

### Gaps
- Whether CSD's background tracks are included was not verified.
- Whether the GAPS and MIR-ST500 audio carry any other parts was not checked; both are presumably solo guitar and full songs respectively.

## Fetching subsets legally: per-file, Zenodo per-file, HTTP range into zip, mirdata

### Takeaway
Both Zenodo and Google Cloud Storage (MAESTRO, E-GMD, GMD) answer HTTP Range requests with 206. A zip's central directory can be read with 3–4 requests (0.44 MB for MAESTRO's 108 GB zip, 13 MB for E-GMD's 96 GB zip), so individual members can be fetched without downloading whole archives. Several Zenodo records are also split into per-category files. Single-file archives have no cheap random access: ENST's `.tar.zst`, Slakh's single 104 GB file (format not confirmed) and STAR Drums' chained split zip. Some datasets are behind Google Drive, UR Box or Baidu, YouTube, or request forms.

### Cited Findings
- Range requests returned HTTP 206 with `Accept-Ranges: bytes`. Remote central-directory listings succeeded for:
  - MAESTRO v3 zip: 2,567 entries, 4 requests, 0.44 MB read.
  - E-GMD zip: 91,108 entries, 4 requests, 13.17 MB.
  - GuitarSet `audio_mono-mic.zip`: 360 entries.
  - MAPS `ENSTDkCl.zip`: 12,239 entries.
  - IDMT-SMT-Drums: 942 entries.
  - IDMT-SMT-Guitar: 4,292 entries.
  - IDMT-SMT-Bass-Single-Track: 161 entries.
  - STAR Drums preview: 96 entries.
  - FiloBass: 712 entries.

  — own range listing of [MAESTRO zip](https://storage.googleapis.com/magentadata/datasets/maestro/v3.0.0/maestro-v3.0.0.zip), [E-GMD zip](https://storage.googleapis.com/magentadata/datasets/e-gmd/v1.0.0/e-gmd-v1.0.0.zip), [GuitarSet mic zip](https://zenodo.org/records/3371780/files/audio_mono-mic.zip), [MAPS ENSTDkCl](https://zenodo.org/records/18160555/files/ENSTDkCl.zip), [IDMT-SMT-Drums](https://zenodo.org/records/7544164/files/IDMT-SMT-DRUMS-V2.zip), [IDMT-SMT-Guitar](https://zenodo.org/records/7544110/files/IDMT-SMT-GUITAR_V2.zip), [IDMT-SMT-Bass-Single-Track](https://zenodo.org/records/7544099/files/IDMT-SMT-BASS-SINGLE-TRACKS.zip), [STAR preview](https://zenodo.org/records/15690078/files/STAR_Drums_preview.zip), [FiloBass](https://zenodo.org/records/10069709/files/FiloBass_v1.0.0.zip)
- **Split into per-part files on Zenodo:**
  - GuitarSet: 5 zips, so the 39 MB annotations and the 0.66 GB mic audio can be taken alone — [Zenodo 3371780](https://zenodo.org/records/3371780)
  - MAPS: 9 per-configuration zips — [Zenodo 18160555](https://zenodo.org/records/18160555)
  - Guitar-TECHS: 9 per-category zips; `P3_music.zip` is 0.13 GB — [Zenodo 14963133](https://zenodo.org/records/14963133)
  - N20EMv2: 10 parts plus annotations — [Zenodo 10814703](https://zenodo.org/records/10814703)
  - EGSet12: 37 individual files — [Zenodo 11406378](https://zenodo.org/records/11406378)
- **Single-archive datasets:**
  - ENST-Drums: one `tar.zst` of 9.61 GB — [Zenodo 21506051](https://zenodo.org/records/21506051)
  - Slakh2100: one 104.32 GB file — [Zenodo 4599666](https://zenodo.org/records/4599666)
  - STAR Drums: six concatenated parts plus a preview — [Zenodo 15690078](https://zenodo.org/records/15690078)
- **MIDI-only archives** let the team inspect labels before downloading audio: MAESTRO 56 MB, E-GMD 103 MB, GMD 3.11 MB — [MAESTRO page](https://magenta.tensorflow.org/datasets/maestro); [E-GMD page](https://magenta.tensorflow.org/datasets/e-gmd); [GMD page](https://magenta.tensorflow.org/datasets/groove)
- **Non-Zenodo hosts:**
  - EGDB: Google Drive folder — [EGDB page](https://ss12f32v.github.io/Guitar-Transcription/)
  - SynthTab: UR Box or Baidu, with zips under 50 GB, per-timbre directories, and a JAMS/MIDI zip of about 1 GB — [SynthTab README](https://raw.githubusercontent.com/yongyizang/SynthTab/main/README.md)
  - GAPS: Hugging Face — [HF GAPS](https://huggingface.co/datasets/xavriley/GAPS)
  - MDB Drums: GitHub — [MDB Drums GitHub](https://github.com/CarlSouthall/MDBDrums)
  - MIR-ST500: YouTube via yt-dlp — [MIR-ST500 GitHub](https://github.com/york135/singing_transcription_ICASSP2021)
- **By request or restricted:**
  - ADTOF — [Zenodo 10084511](https://zenodo.org/records/10084511)
  - TONAS — [Zenodo 1290722](https://zenodo.org/records/1290722)
  - MIR-1K — [Zenodo 3532216](https://zenodo.org/records/3532216)
  - MedleyDB audio — [Zenodo 1715175](https://zenodo.org/records/1715175)
  - DadaGP, by email — [dadaGP GitHub](https://github.com/dada-bots/dadaGP)
- **mirdata:**
  - Its quick reference lists loaders for: GuitarSet, MAESTRO, Groove MIDI, Slakh, vocadito, TONAS, Dagstuhl ChoirSet, MedleyDB melody and pitch, Jazz Trio Database, Filosax, cante100, DALI, IDMT-SMT-Audio Effects, EGFxSet and PHENICX-Anechoic.
  - The table as fetched did not list E-GMD, MAPS, Cantoría or the Choral Singing Dataset.
  - Its licence column disagrees with dataset pages for GuitarSet, Groove MIDI, vocadito and Dagstuhl ChoirSet (see the instrument sections).

  — [mirdata quick reference](https://mirdata.readthedocs.io/en/stable/source/quick_reference.html)

### Inferences
- Without downloading the full archives, the team can build a "tens of items per instrument" subset:
  - E-GMD: test split, stratified by kit batch, using the offset CSV.
  - MAESTRO: a few test-split performances.
  - GuitarSet: the mic zip plus annotations.
  - MAPS: ENSTDkCl.
  - IDMT zips, vocadito and CSD.

  This works by range-reading individual zip members. Pin the archive's size or ETag together with member CRCs from the central directory so the subset can be repeated.
- On licences for private non-commercial research:
  - Clear: CC BY (GuitarSet, Guitar-TECHS, EGSet12, E-GMD, GMD, Slakh, StemGMD, vocadito, Annotated-VocalSet, FiloBass annotations and stems), CC BY-SA (N20EMv2) and BSD-3 (STAR).
  - Acceptable: NC, NC-SA and NC-ND (MAESTRO, MAPS, SMD, IDMT-*, ENST, MDB Drums, CSD, PCD-K, SynthTab). ND forbids distributing modified versions, so mixes of IDMT or ENST audio should not be shared.
  - Unclear or blocked: EGDB and RBMA13 (no licence stated), GAPS (licences conflict), MIR-ST500 (YouTube audio, no annotation licence), and ADTOF (features only, no audio reconstruction).

### Gaps
- Slakh's archive format was not confirmed (single 104.32 GB file, extension not recorded here), so random access was not tested.
- Range access was not tested for Hugging Face (GAPS), Google Drive (EGDB) or UR Box (SynthTab).
- Whether mirdata has unlisted or index-only loaders for E-GMD, ENST or MDB Drums in its latest version was not checked beyond the stable quick-reference table.
