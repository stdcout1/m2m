# Datasets of mixed multi-instrument music with per-instrument note truth (benchmark for per-instrument event detection and charts)

Research date: 2026-12-09. Licences and file sizes were read from each record's own metadata, mostly the
Zenodo REST API (`https://zenodo.org/api/records/<id>`, fields `metadata.license`, `access_right`,
`files[].size`). The Zenodo URLs below are the human-readable versions of those same records.
"Measured" means I ran the request myself on 2026-12-09.

## Slakh2100, its redux split, BabySlakh and Cerberus4: licence, size, format, layout, timing, partial fetch

### Takeaway
Slakh2100 is CC BY 4.0. Zenodo serves it as a single 104.32 GB `slakh2100_flac_redux.tar.gz`: 2100 tracks of
mono 44.1 kHz/16-bit FLAC, with the exact per-stem MIDI that drove each render. Zenodo honours HTTP byte ranges,
but the tarball's members are shuffled across tracks and splits, so you can only take a subset of tracks from
the official archive by streaming all 104 GB. An unofficial Hugging Face mirror (`WhiRik/slakh_flac`) has the
same per-track tree with per-file access. It is the practical way to fetch tens of songs, but its integrity is
unverified.

### Cited Findings
- **Licence and record:** Slakh2100 is Zenodo record **4599666** (concept 4599665, version label
  "slack2100-redux", published 2019-10-20), open access, licence **cc-by-4.0**. It holds one file,
  `slakh2100_flac_redux.tar.gz`, **104.32 GB** (server `content-length: 104322767708` bytes, measured). — [Zenodo 4599666](https://zenodo.org/records/4599666)
- **Content:** "2100 automatically mixed tracks and accompanying, aligned MIDI files, synthesized from 187
  instrument patches categorized into 34 classes, totaling 145 hours of mixture data". "All audio is mono and
  was rendered at 44.1kHz, 16-bit (CD quality) before being converted to .flac". "Slakh2100 is a 105 Gb
  download. Unzipped and converted to .wav, Slakh2100 is almost 500 Gb". — [Zenodo 4599666](https://zenodo.org/records/4599666)
- **Instrument floor:** every mix has at least 4 sources and "at least 1 instance of each of the following
  instrument types: Piano, Guitar, Drums, Bass". It has **no vocals**: the sources are rendered MIDI
  instrument tracks from the Lakh MIDI Dataset v0.1. — [Zenodo 4599666](https://zenodo.org/records/4599666)
- **Rendering:** the individual MIDI tracks were "synthesized ... using professional-grade sample-based
  virtual instruments". The metadata's `plugin_name` values look like Native Instruments patch files, e.g.
  `elektrik_guitar.nkm`. — [Zenodo 4599666](https://zenodo.org/records/4599666); [slakh-utils README](https://github.com/ethman/slakh-utils)
- **Per-track layout:** `TrackXXXXX/{all_src.mid, metadata.yaml, MIDI/SXX.mid, mix.flac, stems/SXX.flac}`.
  `mix.flac` "is the mixture, made my [sic] summing up all of the audio in the `stems` directory". The
  sources have no guaranteed ordering, so use `metadata.yaml`. — [slakh-utils README](https://github.com/ethman/slakh-utils)
- **Which MIDI is truth:** "`SXX.mid` is the exact file used to synthesize `SXX.flac`, whereas entry for
  source XX in `all_src.mid` is a direct copy from La[kh]". The MIDI in `all_src.mid` "is not guaranteed to
  match `SXX.mid`, as some instrument-specific heuristics were applied to the MIDI to ensure proper
  synthesis". — [slakh-utils README](https://github.com/ethman/slakh-utils)
- **`metadata.yaml` fields:**
  - Track-level: `UUID` (Lakh MIDI MD5 name), `lmd_midi_dir`, `audio_dir`, `midi_dir`,
    `normalization_factor` (-13.0 dB), `normalized` (ITU-R BS.1770-4), `overall_gain`, `target_peak` (-1.0 dB).
  - Per stem: `audio_rendered` ("some rare sources are skipped"), `inst_class`, `integrated_loudness`,
    `is_drum`, `midi_program_name`, `midi_saved`, `plugin_name`, `program_num`.

  — [slakh-utils README](https://github.com/ethman/slakh-utils)
- **Splits and duplicates:** the original split is 1500 train, 375 validation and 225 test. The original
  release "was found to have many duplicate MIDI files", some of them spanning splits.
  - **Slakh2100-split2** keeps all 2100 tracks but moves duplicates so that none crosses a split.
  - **Slakh2100-redux** omits tracks so that each MIDI file occurs once: **1710 tracks** (1289 train, 270
    validation, 151 test). Use `redux.json`.
  - `resplit_slakh.py` converts between orig, split2 and redux, and `duplicates.json` lists the duplicates.

  — [slakh-utils README](https://github.com/ethman/slakh-utils)
- **Zenodo ships the redux layout:** the tracks with duplicated MIDI are moved into `omitted/`, and Zenodo
  warns: "We recommend that you do not use track directories in the omitted directory if you plan on training
  an automatic transcription system". — [Zenodo 4599666](https://zenodo.org/records/4599666)
- **mirdata:** mirdata's Slakh loader indexes **1710** tracks (the redux), with annotations "Notes,
  Instruments" and licence CC BY 4.0. — [mirdata quick reference](https://mirdata.readthedocs.io/en/stable/source/quick_reference.html)
- **BabySlakh:** Zenodo record **4603870**, cc-by-4.0, a single `babyslakh_16k.tar.gz` of **0.88 GB**. It is
  "the first 20 tracks of Slakh2100 (i.e., Track00001 through Track00020, inclusive). All of the audio is in
  the wav format and has a sample rate of 16 kHz." — [Zenodo 4603870](https://zenodo.org/records/4603870)
- **Range requests work (measured):** a `Range: bytes=0-99` GET on the Slakh tarball returned **HTTP 206**
  with 100 bytes, and a 60 MB ranged GET returned 206 in about 20 s. The HEAD response did not advertise
  `Accept-Ranges`, but ranged GETs are honoured. — measured against [the Zenodo file URL](https://zenodo.org/records/4599666/files/slakh2100_flac_redux.tar.gz?download=1)
- **Archive order is shuffled (measured):** I listed the first 60 MB of the tar.gz with `tar -tvz`. The
  roughly 30 members are interleaved from unrelated tracks and splits, in this order:
  - `train/Track00774/MIDI/S13.mid`
  - `train/Track00545/stems/`
  - `train/Track00667/MIDI/S00.mid`
  - `train/Track01053/stems/S05.flac`
  - `omitted/Track01627/metadata.yaml`
  - `validation/Track01513/MIDI/S03.mid`
  - `test/Track01950/stems/S08.flac`
  - and so on.

  The top-level folder is `slakh2100_flac_redux/{train,validation,test,omitted}/`. A prefix download therefore
  does not yield complete tracks. — measured against [the Zenodo file URL](https://zenodo.org/records/4599666/files/slakh2100_flac_redux.tar.gz?download=1)
- **Hugging Face mirrors:** none is official. Listed via the HF API:
  - [`WhiRik/slakh_flac`](https://huggingface.co/datasets/WhiRik/slakh_flac): gated with auto-approval, no
    licence declared. Top level `omitted/` (390 entries), `test/` (151 entries), `train/`, `validation/`.
    Each track folder holds `MIDI/`, `stems/`, `all_src.mid`, `metadata.yaml` and `mix.flac`, i.e. the redux
    tree with per-file access. The 390 omitted plus 1710 split tracks equal 2100.
  - [`DreamyWanderer/Slakh2100-FLAC-Redux-Reduced`](https://huggingface.co/datasets/DreamyWanderer/Slakh2100-FLAC-Redux-Reduced):
    per-track folders under `data/{train,validation,test}`. Its card declares cc-by-nc-sa-4.0, which does
    not match the upstream CC BY 4.0, and "Reduced" is undefined.
  - [`tvergho/slakh`](https://huggingface.co/datasets/tvergho/slakh): parquet shards.
  - [`choihy/slakh2100_yourmt3_16k`](https://huggingface.co/datasets/choihy/slakh2100_yourmt3_16k): YourMT3
    preprocessing at 16 kHz.
  - [`Higobeatz/slakh2100`](https://huggingface.co/datasets/Higobeatz/slakh2100): split tarballs of about
    21 GB each, plus `mir_st500_yourmt3_16k.tar.gz` (10.26 GB) and `rwc_pop_yourmt3_16k.tar.gz`.
- **Cerberus4:** defined in the MT3 paper as a subset of Slakh2100. For each MIDI file the authors "extract
  all subsets of instruments containing (exactly) one of each of piano, guitar, bass, and drums". It has
  1327 tracks representing 542.6 hours and uses Slakh2100's train/validation/test split. This comes from the
  search-result excerpt of the paper; I did not open the PDF itself. — [MT3, Gardner et al.](https://arxiv.org/pdf/2111.03017)
- **Why Slakh has four instruments everywhere:** the Slakh paper's selection required tracks with at least
  piano, bass, guitar and drums, each playing at least 50 notes (search-result excerpt). — [Manilow et al. 2019](https://arxiv.org/pdf/1909.08494)

### Inferences
- **Timing truth is exact up to the patch.** `SXX.mid` drove the render of `SXX.flac`, and the mix is a gain
  sum of the stems. So note-on times are exact in the MIDI clock, and the only error is each sample patch's
  own delay between note-on and audible attack (sample pre-roll, slow attacks, scripted articulations in
  Kontakt-style `.nkm` patches). That delay is per patch (`plugin_name`), not per dataset. It can be measured
  per `plugin_name` with the project's existing calibration approach (render or isolate a stem, then compare
  detected onsets with `SXX.mid`), and should be, before scoring at 5 ms.
- **Use `SXX.mid`, never `all_src.mid`, as per-instrument truth.** Filter stems with `audio_rendered: false`,
  because their MIDI has no audio in the mix.
- **For tens of songs:**
  - The cheapest legal route is per-file pulls of a few test-split track folders from the CC BY 4.0
    `WhiRik/slakh_flac` mirror (`huggingface_hub` with `allow_patterns`), then spot-checking them against
    BabySlakh or a locally streamed copy.
  - The authoritative route is to stream the whole 104 GB once and extract only wanted paths on the fly
    (`curl ... | tar -xz --wildcards 'slakh2100_flac_redux/test/Track018*'`). This transfers 104 GB but
    stores only the subset.
  - Range requests do not help with a gzip stream, which has no random access unless someone builds an
    index after one full pass.
- **Redistribution:** CC BY 4.0 allows mirrors such as the HF copies with attribution. Mirrors that also
  bundle YouTube-sourced audio (`Higobeatz/slakh2100` with MIR-ST500) are a different matter and should be
  avoided for the non-Slakh parts.
- **BabySlakh is in the original numbering.** It is Track00001–00020 of the original Slakh2100, not the
  redux. Whether any of those 20 tracks sit in redux's `omitted/` was not checked. That matters only if
  BabySlakh and Slakh test tracks are mixed in one benchmark.

### Gaps
- No source documents renderer or plugin latency, or any measured MIDI-to-audio onset offset, for Slakh. A
  targeted search found nothing. This has to be measured.
- The original non-redux Slakh2100 archive size: only the redux tarball is on Zenodo, and I found no other
  official host. slakh.com currently fails TLS (its certificate is for github.com), so I could not read it.
- Integrity of the HF mirrors is unverified. Zenodo exposes only whole-archive checksums.
- No official Cerberus4 download was found. It appears to be derived on the fly from Slakh stems.

## Real recorded ensembles with per-instrument note annotations (URMP, Bach10, TRIOS, PHENICX-Anechoic, MusicNet, RWC 2.0, ChoraleBricks, Dagstuhl ChoirSet, drum sets)

### Takeaway
Real performances with note truth on every part are almost all classical or chamber music:
- **URMP** (CC0 on Dryad, 44 pieces, 48 kHz/24-bit, notes corrected by hand).
- **Bach10**, **TRIOS** and **PHENICX-Anechoic** (tiny).
- **MusicNet** (330 recordings; labels from DTW with an estimated 4% error).
- **ChoraleBricks** (2025-26, CC BY 4.0, wind parts).

The big 2026 change is **RWC 2.0**: RWC Popular/Royalty-free/Jazz/Classical/Genre audio is now CC BY-NC 4.0 on
Zenodo, with aligned MIDI. That alignment is DTW-based with no millisecond accuracy reported. For drums in real
mixes, **MDB Drums** (manual annotations of MedleyDB mixes), **ENST-Drums** (now on Zenodo, CC BY-NC-ND) and
**STAR Drums** (resynthesised drums over real non-drum stems) are the options.

### Cited Findings
**URMP**
- 44 pieces: 11 duets, 12 trios, 14 quartets and 7 quintets. Each part was recorded separately while
  following a conducting video, then the parts were synchronised, annotated and mixed. The project page offers
  the 12.5 GB package through a Google Form and states no licence. — [URMP project page](https://labsites.rochester.edu/air/projects/URMP.html)
- Audio is "individual and mixed high-quality audio recordings in WAV format, with a sampling rate of 48 KHz
  and a bit depth of 24". Annotations are "frame-level pitch trajectories and note-level transcriptions of
  individual tracks in ASCII delimited text format". Total 1.3 h (Table I). — [Li et al., URMP paper (arXiv 1612.08727)](https://arxiv.org/abs/1612.08727)
- **How the notes were made:**
  - Notes were extracted with Tony (pYIN plus HMM Viterbi).
  - "For the note-level pitch annotation, manual corrections were performed on more than half of the notes,
    mostly about adjusting the note onset/offset". Each track took about half an hour to correct.
  - F0 was "first calculated with a frame hop size of 5.8 ms, and then interpolated to 10 ms".
  - The individual recordings "were not aligned with each other. We had to manually time-shift the individual
    recordings to align them".

  — [URMP paper](https://arxiv.org/abs/1612.08727)
- **Licence: CC0.** The paper says "The full 12.5 GB dataset is deposited in the Dryad Digital Repository",
  DOI 10.5061/dryad.ng3r749. The Dryad API reports licence **CC0-1.0**, storageSize 12,097,841,495 bytes,
  published 2019-03-20. — [URMP paper](https://arxiv.org/abs/1612.08727); [Dryad record](https://datadryad.org/dataset/doi:10.5061/dryad.ng3r749)
- **Per-piece layout,** seen in an unofficial HF mirror: `AuMix_<n>_<piece>.wav` (mix),
  `AuSep_<k>_<inst>_<n>_<piece>.wav` (each part), `F0s_<k>_...txt`, `Notes_<k>_...txt` and
  `Sco_<n>_<piece>.mid`. Folders are named like `01_Jupiter_vn_vc` and `05_Entertainer_tpt_tpt`. — [HF Eredis02/URMP](https://huggingface.co/datasets/Eredis02/URMP)

**Bach10, TRIOS and synchronisation quality**
- **Bach10:** ten four-part J.S. Bach chorales played by violin, clarinet, saxophone and bassoon. It ships
  MIDI scores, a ground-truth audio-to-score alignment, ground-truth pitch per part and ground-truth notes.
  Download is through a Google Docs form, and no licence is stated on the page. — [Rochester AIR lab resources](https://labsites.rochester.edu/air/resource.html)
- **Bach10 synchronisation:** "each player listened to the mix of all previously recorded parts ... resulting
  in a less-than-ideal synchronization in Bach10 ... each piece contains several fermata signs". Table I lists
  10 pieces, 5.5 min. The paper ranks synchronisation quality as WWQ > URMP > Bach10. — [URMP paper](https://arxiv.org/abs/1612.08727)
- **Bach10 derivatives on Zenodo:**
  - Bach10 Sibelius: **321361**, cc-by-sa-4.0, 0.36 GB.
  - Bach10 Separation SMC2017: **344499**, cc-by-nc-4.0, 1.11 GB.
  - Bach10 Score-Informed Separation ISMIR2017: **1009136**, cc-by-4.0, 0.15 GB.

  — [Zenodo 321361](https://zenodo.org/records/321361); [Zenodo 344499](https://zenodo.org/records/344499); [Zenodo 1009136](https://zenodo.org/records/1009136)
- **TRIOS:** Zenodo **6797837**, `TRIOS Dataset.zip`, 92.8 MB. Zenodo's licence field is empty, but the
  description says "Attribution-NonCommercial-ShareAlike 2.0 UK: England & Wales". It contains "the separated
  tracks from five recordings of chamber music trio pieces, with their aligned MIDI scores". — [Zenodo 6797837](https://zenodo.org/records/6797837)
- **TRIOS recording method:** each player recorded alone over a synthesised mix of the other parts plus a
  metronome, and pieces have steady tempo. Table I gives 5 pieces, 3.2 min. — [URMP paper](https://arxiv.org/abs/1612.08727)

**PHENICX-Anechoic**
- Two Zenodo records exist with **conflicting licences**:
  - **840025** (2017-08-08): **cc-by-4.0**, `PHENICX-Anechoic.zip` 0.76 GB.
  - **1289821** (v1.0, 2016-11-04): **cc-by-nc-sa-4.0**, 0.74 GB.

  Both distribute denoised versions of Aalto University's anechoic orchestral recordings, with permission,
  plus note onset/offset annotations. "For the intellectual rights and the distribution policy of the audio
  recordings in this dataset contact Aalto University". — [Zenodo 840025](https://zenodo.org/records/840025); [Zenodo 1289821](https://zenodo.org/records/1289821)
- mirdata lists PHENICX-Anechoic as 4 tracks with "Aligned score Notes, Original score Notes" under CC BY-NC-SA
  4.0. The URMP paper's Table I gives 4 pieces, 10.6 min, recorded against "a pre-recorded conducting video
  with a pianist". — [mirdata](https://mirdata.readthedocs.io/en/stable/source/quick_reference.html); [URMP paper](https://arxiv.org/abs/1612.08727)

**MusicNet**
- Zenodo **5120004**, cc-by-4.0, holding `musicnet.tar.gz` (11.10 GB), `musicnet_metadata.csv` and
  `musicnet_midis.tar.gz` (2.6 MB). It has "330 freely-licensed classical music recordings, together with over
  1 million annotated labels".
  - "The labels are acquired from musical scores aligned to recordings by dynamic time warping ... we estimate
    a labeling error rate of 4%."
  - The audio is Creative Commons or public domain, from the Isabella Stewart Gardner Museum, the European
    Archive Foundation and Musopen.

  — [Zenodo 5120004](https://zenodo.org/records/5120004)
- **MusicNet-EM (Maman & Bermano, ICML 2022):** "improved labels" (`musicnet_em.zip`) generated automatically
  by an EM alignment process, run separately for piano solo, strings and wind. — [benadar293 GitHub](https://github.com/benadar293/benadar293.github.io)
- An unofficial per-file HF mirror stores `<id>.wav` with `<id>.csv` under `data/{train,test}`. — [HF DreamyWanderer/MusicNet](https://huggingface.co/datasets/DreamyWanderer/MusicNet)

**RWC 2.0 (re-released 2026)**
- Zenodo **18656623** (2026-02-16, concept **17177918**), by Goto, Balke and Müller: "In 2026, the dataset was
  released under the Creative Commons Attribution-NonCommercial 4.0 International license". It contains audio
  only:
  - RWC-P.zip, 4.07 GB
  - RWC-C.zip, 2.97 GB
  - RWC-G.zip, 3.93 GB
  - RWC-J.zip, 2.13 GB
  - RWC-R.zip, 0.32 GB

  — [Zenodo 18656623](https://zenodo.org/records/18656623)
- **Annotations** are in `rwc-music/rwc-annotations` (CC BY-NC 4.0). RWC-P has "MIDI (aligned), Chords, Beats,
  Tempo, Structure, Melody (F0), Lyrics, Vocal and instrumental activity segments". RWC-R, RWC-J and RWC-G have
  aligned MIDI and beats. RWC-C has aligned and unaligned MIDI. The README links audio record 17177919, a
  different id in the same concept. — [rwc-annotations](https://github.com/rwc-music/rwc-annotations)
- **Size:** RWC-P 100 tracks, RWC-R 15, RWC-C 61, RWC-J 50, RWC-G 102; 328 tracks, about 23 h in total.
- **How the MIDI was made and aligned:**
  - The MIDI was "transcribed afterwards by professionals from Japan's karaoke industry".
  - Alignment used manual first/last anchors, then SyncToolbox (MsDTW with onset-enhanced alignment), plus
    extra manual anchors for hard tracks.
  - Verification was listening-based and "remains informal and inherently subjective". No millisecond accuracy
    is reported.
- **Reliability:** RWC-P and RWC-R were judged most reliable, and all 61 RWC-C tracks needed non-linear
  warping.
- **Known issues:** note-level discrepancies are left uncorrected, the drum pick-up in RWC_P009 "contains
  transcription errors in the MIDI", and the G025/G026 MIDI files are swapped.

  — [Balke et al., "RWC Revisited", TISMIR 2026](https://transactions.ismir.net/articles/10.5334/tismir.326)

**ChoraleBricks and ChoraleWind**
- **ChoraleBricks:** Zenodo **20849469** (v1.1.0, 2026-06-25), **cc-by-4.0**, `01_AudioAndAnnotations.zip`
  1.16 GB plus conducting videos 0.13 GB.
  - Ten chorales in SATB parts, recorded in isolation on flute, oboe, clarinet, trumpet, saxophone, baritone,
    trombone and tuba. That is 2 h 10 min of isolated recordings, and "all ensemble permutations result in 52
    hours and 18 minutes".
  - Includes "Time-aligned symbolic music representations" and "Reference annotations (fundamental
    frequencies, note events)", with tools at github.com/stefan-balke/choralebricks.

  — [Zenodo 20849469](https://zenodo.org/records/20849469)
- **ChoraleWind** (synthetic sibling): Zenodo **21217248** (2026-07-06), cc-by-4.0, 25.85 GB, 97 h 17 min of
  isolated tracks. — [Zenodo 21217248](https://zenodo.org/records/21217248)

**Dagstuhl ChoirSet and other choirs**
- **Dagstuhl ChoirSet:** Zenodo **4618287** (v1.2.3), `DagstuhlChoirSet_V1.2.3.zip` 5.11 GB, an a cappella
  choir recorded with close-up microphones. **Its licence conflicts:**
  - Zenodo metadata says **cc-by-nc-sa-4.0**.
  - mirdata lists **CC BY 4.0**, with 108 tracks and F0, beat and note annotations.

  — [Zenodo 4618287](https://zenodo.org/records/4618287); [mirdata](https://mirdata.readthedocs.io/en/stable/source/quick_reference.html)
- **ESMUC Choir Dataset:** Zenodo 5848990, cc-by-nc-4.0, 2.34 GB. — [Zenodo 5848990](https://zenodo.org/records/5848990)
- **Choral Singing Dataset:** Zenodo 2649950, cc-by-nc-4.0, 1.07 GB. — [Zenodo 2649950](https://zenodo.org/records/2649950)

**Drums in real or semi-real mixes**
- **MDB Drums:** "drum annotations and audio files for 23 tracks from the MedleyDB dataset". For each track
  the drum-only audio, full mix and original multitrack WAV files are included. There are 7994 onsets in 6
  classes or 21 subclasses. Audio and annotations are **CC BY-NC-SA 4.0**, hosted on GitHub. — [MDBDrums README](https://github.com/CarlSouthall/MDBDrums)
- **ENST-Drums:**
  - Now on Zenodo as **21506051** (2026-07-23), **cc-by-nc-nd-4.0**, `enst_drums_v1_1.tar.zst` 9.61 GB.
  - Three drummers, about 75 min each, 8 audio channels, filmed from two angles, "fully annotated".
  - The acknowledgements credit "Play Music Publishing ... for the background accompaniment sequences".
  - Use is "limited to research purposes. No commercial use is possible."

  — [Zenodo 21506051](https://zenodo.org/records/21506051)
- **STAR Drums (Weber, Uhle, Müller, Lang; TISMIR 2025):**
  - Built by separating real recordings into drum and non-drum stems, automatically annotating the drums,
    re-synthesising the drum stem with sample-based virtual drums from those annotations, and mixing it with
    the original non-drum stem.
  - Claims "high temporal accuracy of annotations" and 18 drum classes.
  - Zenodo **15690078**, licence field **bsd-3-clause**. It is split into `STAR_Drums_full.zip.part-aa` to
    `part-af` (five parts of 32.21 GB plus one of 20.07 GB, about 181 GB in total) and a 96.7 MB
    `STAR_Drums_preview.zip`.
  - It includes "code to create mix files for the MUSDB-18 items whose licenses do not permit direct
    distribution".

  — [Zenodo 15690078](https://zenodo.org/records/15690078)

**Jazz datasets**
- **FiloBass** (Riley & Dixon, ISMIR 2023): Zenodo **10069709**, cc-by-4.0, `FiloBass_v1.0.0.zip` 0.43 GB. — [Zenodo 10069709](https://zenodo.org/records/10069709)
- **Filosax:** Zenodo **6335779** and Filosax Lite **5643734** are restricted access. mirdata lists 48 tracks
  with F0, beats, chords and notes, and no licence. — [Zenodo 6335779](https://zenodo.org/records/6335779); [mirdata](https://mirdata.readthedocs.io/en/stable/source/quick_reference.html)
- **Jazz Trio Database:** in mirdata as 1294 tracks with "Beats, Global Tempo, Piano Notes", audio on request,
  MIT licence. — [mirdata](https://mirdata.readthedocs.io/en/stable/source/quick_reference.html)

### Inferences
- **Real-audio datasets are rarely truth at 5 ms.**
  - URMP's notes come from Tony with hand-corrected onsets on separately recorded tracks. That is
    human-annotation precision on soft-onset bowed and wind instruments: probably fine at 20–50 ms, uncertain
    at 5 ms.
  - MusicNet, RWC aligned MIDI and MusicNet-EM come from DTW or EM alignment. They suit 50 ms (and perhaps
    20 ms) scoring, not 5 ms.
  - Treat them as a second benchmark tier, separate from the rendered tier.
- **RWC-P is the only real, legally downloadable pop/rock corpus** with per-instrument (including vocal) note
  data aligned to the mix. Its alignment precision is unmeasured, so before using it at 5–20 ms, measure the
  offset distribution against detected onsets on a few songs (for example drums or bass).
- **STAR Drums** gives drum truth that is exact relative to its resynthesised drum stem, over real non-drum
  audio with vocals. It is closer to "real mix" conditions than Slakh for the drum chart, but only for drums.
- **Partial fetch:** STAR Drums, RWC, ChoraleBricks, PHENICX, Dagstuhl and AAM are zips (STAR Drums is a split
  zip). Zenodo honours byte ranges (measured on Slakh), so a zip's central directory at the end can be read
  and single members fetched by range (`remotezip`, or `fsspec` HTTP plus `zipfile`). For STAR Drums that
  means treating the six parts as one concatenated byte space. Tarballs (Slakh, MusicNet `.tar.gz`, ENST-Drums
  `.tar.zst`) cannot be read this way.
- **ENST-Drums' CC BY-NC-ND** may forbid sharing derived mixes or charts. Fine for private benchmarking.

### Gaps
- Bach10's licence is not stated on its page, and the Bach10 PDF was not read. I did not verify Bach10's own
  sample rate or annotation method.
- The PHENICX licence conflict (CC BY 4.0 versus CC BY-NC-SA 4.0 across two Zenodo records) is unresolved, and
  Aalto keeps the rights to the audio.
- Dagstuhl ChoirSet's licence conflicts between Zenodo and mirdata.
- MusicNet's sample rate and hours were not checked.
- RWC audio format: the paper says only "lossless quality". Sample rate and bit depth were not verified.
- Whether RWC-P's aligned MIDI has a separate vocal-melody track was not verified.
- ENST-Drums: how many sequences have accompaniment, and whether the accompaniment is annotated (probably not),
  was not checked.
- STAR Drums: which source recordings it uses beyond MUSDB18, the sample rate, and whether an annotation offset
  was measured were not checked. The BSD-3-Clause data licence is as stated in Zenodo's metadata and is odd for
  data.
- FiloBass contents (track count, whether full mixes are included, how notes were made) were not verified.
- MDB Drums annotation precision was not checked.

## Stem-only and MIDI-only resources: MedleyDB 1.0/2.0, MedleyDB-Pitch, MoisesDB, MUSDB18, Lakh MIDI and LMD-aligned, POP909, MulTTiPop

### Takeaway
MedleyDB, MoisesDB and MUSDB18 provide real mixes and stems but no note truth. MedleyDB offers continuous melody
F0, and MDB Drums and MDB-*-synth add drum onsets and exact F0 for resynthesised stems. LMD-aligned, POP909 and
MulTTiPop provide MIDI aligned to audio that cannot be redistributed (7digital previews, unreleased audio,
YouTube), with DTW or beat-level precision.

### Cited Findings
**MedleyDB family**
- **MedleyDB 1.0 and 2.0:**
  - 122 multitracks in 1.0 (mix, processed stems, raw audio, metadata). 2.0 adds 74 new tracks, for 196 in
    total.
  - WAV at 44.1 kHz, 16-bit.
  - Melody F0 for 108 tracks and instrument activations for 122.
  - Full audio is on Zenodo "with a quick permission request". The site calls the recordings "royalty-free"
    but names no licence.

  — [MedleyDB site](https://medleydb.weebly.com/)
- **MedleyDB records on Zenodo:**
  - Audio: **1649325**, restricted, licence field empty.
  - 2.0 Audio: **1715175**, restricted. "THE MULTITRACKS IN THIS RELEASE ARE NEW".
  - Melody Subset: **2628782**, restricted.
  - Pitch Tracking Subset: **2620624**, restricted. "103 solo monophonic stem audio files and corresponding
    manually annotated pitch (f0) annotations".
  - MedleyDB Sample: **1438309**, open, **cc-by-sa-4.0**, 0.42 GB.

  — [Zenodo 1649325](https://zenodo.org/records/1649325); [Zenodo 1715175](https://zenodo.org/records/1715175); [Zenodo 2620624](https://zenodo.org/records/2620624); [Zenodo 1438309](https://zenodo.org/records/1438309)
- **MedleyDB licence:**
  - mirdata lists MedleyDB melody (108 tracks) and MedleyDB pitch (103 tracks) as CC BY-NC-SA 4.0, with audio
    "on request". — [mirdata](https://mirdata.readthedocs.io/en/stable/source/quick_reference.html)
  - MDB Drums republishes MedleyDB audio under CC BY-NC-SA 4.0. — [MDBDrums](https://github.com/CarlSouthall/MDBDrums)
  - The `marl/medleydb` code and annotation repo is MIT. — [marl/medleydb](https://github.com/marl/medleydb)
- **MDB-*-synth:** all open on Zenodo under **cc-by-nc-4.0**:
  - mf0-synth: **1481170**, 2.27 GB.
  - stem-synth: **1481172**, 1.85 GB (230 stems per mirdata).
  - bass-synth: **1481165**, 2.97 GB.
  - melody-synth: **1481168**, 2.23 GB.

  MDB-mf0-synth "contains 85 songs from the MedleyDB dataset in which polyphonic pitched instruments (such as
  piano and guitar) have been removed and all monophonic pitched instruments (such as bass and voice) have been
  resynthesized to obtain perfect f0 annotations". — [Zenodo 1481170](https://zenodo.org/records/1481170); [Zenodo 1481172](https://zenodo.org/records/1481172); [mirdata](https://mirdata.readthedocs.io/en/stable/source/quick_reference.html)
- **pYIN notes for MedleyDB-Pitch:** Zenodo **4728793** (cc-by-4.0) has pYIN-estimated notes for the pitch
  subset. These are automatic, not ground truth. — [Zenodo 4728793](https://zenodo.org/records/4728793)
- **Multitrack MUSDB18 (MedleyDB subset):** Zenodo **17247791** (2025-10-02, restricted, cc-by-nc-sa-4.0)
  re-estimates how MedleyDB stems contribute to the MUSDB18 stems. — [Zenodo 17247791](https://zenodo.org/records/17247791)

**MoisesDB and MUSDB18 (stems only)**
- **MoisesDB:** 240 tracks from 45 artists in 12 genres, with a two-level stem taxonomy. **CC BY-NC-SA 4.0.**
  It is downloaded from music.ai/research, and the HF repo `wearemusicai/moisesdb` holds only code and
  benchmark CSVs. Neither the README nor the abstract mentions note or MIDI annotations. — [moises-db README](https://github.com/moises-ai/moises-db); [arXiv 2307.15913](https://arxiv.org/abs/2307.15913); [HF wearemusicai/moisesdb](https://huggingface.co/datasets/wearemusicai/moisesdb)
- **MUSDB18:** Zenodo **1117372**, licence "other-nc", now shown as open access, `musdb18.zip` 4.68 GB.
  - 150 tracks (100 train, 50 test).
  - Stems in Native Instruments `.mp4` (AAC 256 kbps): mixture, drums, bass, other, vocals.

  — [Zenodo 1117372](https://zenodo.org/records/1117372)
- **MUSDB18-HQ:** Zenodo **3338373**, `musdb18hq.zip` 22.66 GB. WAV at 44.1 kHz stereo, with "educational
  purposes only" terms. — [Zenodo 3338373](https://zenodo.org/records/3338373)

**Lakh MIDI, POP909 and MulTTiPop (aligned MIDI without distributable audio)**
- **Lakh MIDI Dataset:** "distributed with a CC-BY 4.0 license".
  - LMD-full has 176,581 MIDI files. LMD-matched has 45,129 files matched to the Million Song Dataset.
  - LMD-aligned is aligned to 7digital preview MP3s using DTW. **Audio is not distributed**; previews are
    available only by contacting the author.
  - No numeric alignment accuracy is given.

  — [LMD page](https://colinraffel.com/projects/lmd/)
- **POP909:** the repo ships `index.mid` with MELODY (main, i.e. vocal, melody), BRIDGE and PIANO tracks, plus
  `beat_audio.txt`, `chord_audio.txt` and `key_audio.txt` "extracted ... from the raw audio". **No audio is
  included.** The repo licence is MIT. — [POP909 repo](https://github.com/music-x-lab/POP909-Dataset)
- **MulTTiPop (2026 preprint):**
  - 572 segments, 3.5 h, 374 songs, 263 artists.
  - Audio comes from YouTube (video ID plus timestamps) and is not distributed.
  - The MIDI comes from Lakh MIDI matched through TheoryTab. It is time-warped by linear interpolation between
    madmom beats, with the anchor chosen by human annotators. Only 49.1% of candidate segments aligned
    acceptably.
  - It is meant for evaluation only. No millisecond accuracy is reported and no data licence is stated. The
    web preview is at gclef-cmu.org/multtipop.

  — [MulTTiPop, arXiv 2607.08756](https://arxiv.org/html/2607.08756v1)

### Inferences
- **MedleyDB plus MDB Drums** is the only real pop/rock-style multitrack with manual drum onsets in full mixes:
  23 songs, non-commercial. For melodic instruments MedleyDB gives continuous F0, not notes, so onset truth
  would have to be derived and is not ground truth.
- **MDB-mf0-synth** gives exact F0 for bass and voice resynthesised inside real mixes, with piano and guitar
  removed. It is useful for bass and vocal pitch truth, but onset truth must again be derived from F0 activity.
- **POP909, LMD-aligned and MulTTiPop** cannot serve as an audio benchmark the team can fetch legally. The
  team would have to source the audio, and alignment is DTW or beat-level, not within a few milliseconds.

### Gaps
- MedleyDB's official licence text: the Zenodo restricted records have no licence field and the website names
  none. CC BY-NC-SA 4.0 is attested only by mirdata and MDB Drums.
- MoisesDB size, hours and sample rate were not verified.
- Whether POP909's MIDI is time-aligned to the original recordings was not verified. The repo only shows that
  beat, chord and key files were extracted from raw audio.

## Newer synthetic multitrack datasets with MIDI (2022–2026): AAM, CocoChorales, SynthSOD, ChoraleWind, STAR Drums, SynthTab, Lakh soundbody renders

### Takeaway
Besides Slakh, the rendered datasets with permissive licences and per-instrument truth are:
- **AAM** (3000 algorithmically composed songs, CC BY 4.0, per-1000 zip parts, onsets and pitches per
  instrument).
- **CocoChorales** (240k chorales, CC BY 4.0, 16 kHz, 2.9 TB).
- **SynthSOD** (orchestral, CC BY-SA 4.0). Its note truth is aligned after the fact, so not exact.

SynthTab is guitar-only and has a documented rendering bug that drops notes.

### Cited Findings
- **AAM (Artificial Audio Multitracks):** Zenodo **5794629** (v1.1.0), **cc-by-4.0**.
  - 3,000 tracks "based on real instrument samples and generated by algorithmic composition".
  - Annotations: "Onsets, Pitches, Instruments, Keys, Tempos, Segments, Melody instrument, Beats, and Chords".
  - Files come in parts of 1000 tracks: `*-audio-mixes.zip` (14.71–14.78 GB each),
    `*-audio-multitracks.zip` (53.89–56.08 GB each), `*-annotations-v1.1.0.zip` (about 8.6 MB each),
    `*-midis.zip` (2–4 MB) and `info.zip`.

  — [Zenodo 5794629](https://zenodo.org/records/5794629)
- **Tiny AAM:** Zenodo **6771120**, 20 samples, MP3 only, 0.17 GB. — [Zenodo 6771120](https://zenodo.org/records/6771120)
- **CocoChorales:**
  - "over 1400 hours", 240,000 four-part chorales generated by Coconet and synthesised by MIDI-DDSP (trained on
    URMP).
  - String, brass, woodwind and random ensembles, 13 instruments in total.
  - Audio is 16 kHz, 16-bit, with f0 and synthesis parameters at 250 Hz.
  - **CC BY 4.0.** 2.9 TB compressed, more than 4 TB uncompressed. A tiny version exists.

  — [Magenta CocoChorales page](https://magenta.tensorflow.org/datasets/cocochorales)

  The download scripts fetch each data type separately (for example note_expression is 1.3 GB), and you can
  comment out the types you don't need. — [chamber-ensemble-generator](https://github.com/lukewys/chamber-ensemble-generator)
- **SynthSOD:** Zenodo **13759492**, **cc-by-sa-4.0**, `SynthSOD.zip` 45.03 GB plus `SynthSOD-sample.zip`
  2.01 GB.
  - "more than 47 hours" of orchestral pieces from the Symbolic Orchestral Database, rendered with Spitfire BBC
    Symphony Orchestra Professional, with "random annotations about tempo, dynamic, and articulation".

  — [Zenodo 13759492](https://zenodo.org/records/13759492)
- **SynthSOD aligned scores:** Zenodo **15575778** (v2), cc-by-4.0, 16.4 MB. Covers "around 85% of the songs";
  the scores were taken "from the original MIDIs used to synthesize SynthSOD and aligned ... using the system
  described in [2]". Version 2 removed notes the synthesiser did not render (out-of-range pitches, mostly
  percussion). — [Zenodo 15575778](https://zenodo.org/records/15575778)
- **SynthTab:** guitar-only tablature renders.
  - **CC BY-NC 4.0**, about 2 TB on UR Box in zips under 50 GB each, so parts can be downloaded separately.
  - A rendering bug: when two same-pitched notes are consecutive on one string with no gap, "the commericial
    VST we used would sometimes ignore the second note". This affects 80.8% of acoustic and 82.9% of electric
    songs, about 3.6% of playing time.

  — [SynthTab README](https://github.com/yongyizang/SynthTab)
- **Lakh MIDI rendered with "different sound bodies" (anonymous authors, CC BY 4.0):**
  - Zenodo **7115387** (2022): 3 × 10 demo multitracks.
  - Zenodo **19744614** (2026-04-27): 600 multitracks in nine zips of 6–8 GB each, "The full version contains
    3998 tracks and will be published later".

  — [Zenodo 7115387](https://zenodo.org/records/7115387); [Zenodo 19744614](https://zenodo.org/records/19744614)
- **ChoraleWind** (synthetic wind quartets, CC BY 4.0, 25.85 GB) and **STAR Drums** are covered in the
  previous section. — [Zenodo 21217248](https://zenodo.org/records/21217248); [Zenodo 15690078](https://zenodo.org/records/15690078)

### Inferences
- **AAM is the best complement to Slakh** for a pop-like, multi-instrument, rendered benchmark: CC BY 4.0, a
  timing source that is MIDI by construction, beats and chords included, and zips that can be read by byte
  range. Its musical realism is lower, being algorithmic composition.
- **SynthSOD's truth is not exact.** Even though the audio is synthetic, it is score-aligned, because random
  tempo and articulation were applied at render time. Don't put it in a 5 ms tier without checking.
- **SynthTab shows the main failure mode of rendered truth:** the renderer drops notes. Slakh's
  `audio_rendered` flag is the coarse version of the same issue. A rendered benchmark should check that the
  stem has energy at each truth onset.

### Gaps
- AAM's sample rate, instrument list (whether drums, bass, guitar and piano are all present) and per-track
  layout were not verified. The EURASIP paper is behind a Springer login redirect.
- The size of CocoChorales' audio-only parts and its file layout were not checked.
- The contents of the HF mirror `ben2002chou/CocoChorales-E` were not checked.
- I found no other Slakh-style renders newer than 2023 with redistributable audio, besides the anonymous
  "sound body" Lakh renders and ChoraleWind.

## Which datasets give vocal note truth in a mix?

### Takeaway
No legally downloadable dataset gives exact vocal note onsets inside a full pop mix.
- **Closest real option:** RWC-P, 100 songs under CC BY-NC 4.0 since 2026. It has aligned karaoke-style MIDI
  (DTW-aligned) and AIST melody F0.
- **Annotation-only options:** MIR-ST500 (500 songs) and DALI (5358 songs) have vocal note labels but need
  YouTube audio. POP909 has a vocal-melody MIDI track but no audio.
- **Not notes:** MedleyDB gives melody F0, and MDB-melody/mf0-synth give exact F0 for resynthesised voices.
- Slakh, AAM and the other rendered datasets have no sung vocals. Choir datasets are a cappella.

### Cited Findings
- **RWC-P:** 100 tracks. Its annotations include aligned MIDI, Melody (F0), Lyrics, and Vocal and instrumental
  activity segments. CC BY-NC 4.0 audio is on Zenodo. — [rwc-annotations](https://github.com/rwc-music/rwc-annotations); [Zenodo 18656623](https://zenodo.org/records/18656623)
- **RWC alignment quality:** the alignment is DTW-based with informal verification. — [RWC Revisited](https://transactions.ismir.net/articles/10.5334/tismir.326)
- **MIR-ST500:**
  - "500 pop songs. For each song, we provide the label of notes (vocal part) and the correponding Youtube URL".
  - Audio is downloaded with `get_youtube.py`, updated to use yt-dlp on 2026-03-05.
  - Onset labels were refined automatically ("adjust_onset").
  - The author shares a cached copy by e-mail at his discretion.
  - The repo has no licence field.

  — [MIR-ST500 repo](https://github.com/york135/singing_transcription_ICASSP2021)
- **DALI:**
  - Time-aligned vocal notes and lyrics, "automatically created using teacher-student machine learning
    paradigm". The info file lists a YouTube link per song.
  - Changelog items include fixing "global notas errors (songs where all the notes are place off by the same
    certain interval)" and "errors in local note alignments".
  - The Zenodo record **3576083** is restricted.

  — [DALI repo](https://github.com/gabolsgabs/DALI); [Zenodo 3576083](https://zenodo.org/records/3576083)

  mirdata lists DALI at 5358 tracks with "Lyrics, Vocal Notes", audio as "do-it-yourself", and CC BY-SA 4.0. — [mirdata](https://mirdata.readthedocs.io/en/stable/source/quick_reference.html)
- **POP909:** the MELODY track is the main melody, and no audio is included. — [POP909 repo](https://github.com/music-x-lab/POP909-Dataset)
- **MedleyDB:** "Melody f0: 108 tracks", 70 of the 122 tracks have vocals, and audio is on request. — [MedleyDB site](https://medleydb.weebly.com/)
- **MDB-mf0-synth:** voice and bass resynthesised "to obtain perfect f0 annotations" (CC BY-NC 4.0). — [Zenodo 1481170](https://zenodo.org/records/1481170)
- **Other mirdata entries with vocals:**
  - cante100: "F0, Vocal Notes", audio on request, custom licence.
  - iKala: not available.
  - vocadito: solo voice with F0 and notes, CC BY-NC-SA 4.0.

  — [mirdata](https://mirdata.readthedocs.io/en/stable/source/quick_reference.html)
- **Higobeatz/slakh2100 on HF** redistributes `mir_st500_yourmt3_16k.tar.gz` (10.26 GB) and
  `rwc_pop_yourmt3_16k.tar.gz`. The MIR-ST500 audio is YouTube-sourced, so this is not a legal source for that
  audio. — [HF Higobeatz/slakh2100](https://huggingface.co/datasets/Higobeatz/slakh2100)

### Inferences
- **For a vocal chart benchmark,** RWC-P is the best legal option. Expect alignment error well above 5 ms: the
  MIDI was transcribed by hand and then DTW-aligned. Score vocals at 20 and 50 ms primarily, and report 5 and
  10 ms as informational, as the project's invariant 6 requires anyway.
- **MIR-ST500 and DALI** need YouTube downloads whose content may differ from the annotated version (re-uploads,
  edits), plus their own offset checks. They are risky as truth for a benchmark.
- **A fully legal, exactly timed vocal set** would mean building one: for example, resynthesising MedleyDB vocal
  stems (as MDB-*-synth did), or rendering a vocal MIDI line with a singing synthesiser over Slakh accompaniment.

### Gaps
- Whether RWC-P's aligned MIDI separates vocal melody from other parts was not verified.
- AIST melody annotations are F0, not notes. The note-level vocal truth would come from the MIDI.
- The MIR-ST500 annotation licence was not found.
- DALI's licence on its own pages was not verified (only mirdata's listing).
- I did not research MIR-1K or other karaoke-style mixes with vocal pitch.

## Which fit a tens-of-songs, few-millisecond benchmark, and how can a subset be fetched?

### Takeaway
For 5 and 10 ms truth, use rendered data: a few dozen Slakh redux **test** tracks (beyond BabySlakh), AAM, and
the STAR Drums drum part. For real-audio tiers scored mainly at 20 and 50 ms, use URMP (CC0), RWC-P (CC BY-NC)
and MDB Drums. Subset fetching works by per-file Hugging Face pulls (Slakh mirror, URMP mirror), by byte-range
reads of Zenodo zips (AAM, RWC, STAR Drums, ChoraleBricks) and by direct GitHub files (MDB Drums). It does not
work for the Slakh `.tar.gz`.

### Cited Findings
- Zenodo answers ranged GETs with HTTP 206 (measured on the Slakh file). — [Zenodo 4599666 file](https://zenodo.org/records/4599666/files/slakh2100_flac_redux.tar.gz?download=1)
- The Slakh tarball's members are shuffled (measured; see the first section). — [Zenodo 4599666](https://zenodo.org/records/4599666)
- Per-file HF mirrors exist for Slakh redux, URMP and MusicNet. — [HF WhiRik/slakh_flac](https://huggingface.co/datasets/WhiRik/slakh_flac); [HF Eredis02/URMP](https://huggingface.co/datasets/Eredis02/URMP); [HF DreamyWanderer/MusicNet](https://huggingface.co/datasets/DreamyWanderer/MusicNet)
- **Zip archives** (can be read by byte range): AAM's per-1000 zips, RWC per-subset zips (RWC-P 4.07 GB),
  ChoraleBricks (1.16 GB), Dagstuhl ChoirSet (5.11 GB), PHENICX (0.76 GB) and STAR Drums (split zip).
  — [Zenodo 5794629](https://zenodo.org/records/5794629); [Zenodo 18656623](https://zenodo.org/records/18656623); [Zenodo 20849469](https://zenodo.org/records/20849469); [Zenodo 4618287](https://zenodo.org/records/4618287); [Zenodo 840025](https://zenodo.org/records/840025); [Zenodo 15690078](https://zenodo.org/records/15690078)
- **Tarballs** (no random access): Slakh, MusicNet, BabySlakh and ENST-Drums (tar.zst). — [Zenodo 4599666](https://zenodo.org/records/4599666); [Zenodo 5120004](https://zenodo.org/records/5120004); [Zenodo 4603870](https://zenodo.org/records/4603870); [Zenodo 21506051](https://zenodo.org/records/21506051)
- **mirdata** has loaders for Slakh (1710 tracks), Dagstuhl ChoirSet, PHENICX-Anechoic, MedleyDB melody/pitch,
  MDB-stem-synth, DALI, RWC and others. URMP, Bach10, MusicNet, MUSDB18, MDB Drums and MIR-ST500 are absent from
  its quick-reference table. — [mirdata](https://mirdata.readthedocs.io/en/stable/source/quick_reference.html)

### Inferences
Summary table. Every cell is sourced in the sections above. "Exact" means rendered from the same MIDI, up to
patch and renderer latency.

| Dataset | Genre / instruments | Songs (size) | SR | Note-truth source and timing | Licence | Subset fetch |
|---|---|---|---|---|---|---|
| Slakh2100-redux | Pop/rock MIDI renders; piano, guitar, bass, drums + others; no vocals | 2100 (1710 + 390 omitted), 104.32 GB | 44.1 kHz mono FLAC | Exact (`SXX.mid`); patch latency unmeasured | CC BY 4.0 | Not from the tar.gz; per-file via HF mirror |
| BabySlakh | as above | 20, 0.88 GB | 16 kHz WAV | Exact | CC BY 4.0 | Whole archive (small) |
| AAM | Algorithmic pop-like, real samples | 3000 (about 70 GB per 1000) | unverified | From MIDI; onsets/pitch/beats/chords | CC BY 4.0 | Zip byte ranges |
| CocoChorales | Chorales; strings/brass/woodwind | 240k, 2.9 TB | 16 kHz | From MIDI (MIDI-DDSP) | CC BY 4.0 | Per data type; tiny set |
| SynthSOD | Orchestral | 47 h, 45 GB | — | Score-aligned (not exact) | CC BY-SA 4.0 / scores CC BY 4.0 | Zip byte ranges |
| STAR Drums | Real non-drum audio + rendered drums | about 181 GB | — | Drums exact vs resynthesised stem | BSD-3-Clause (as listed) | Split zip, byte ranges; preview 97 MB |
| URMP | Classical chamber, 2–5 parts | 44 (12.1 GB) | 48 kHz/24-bit | Tony + manual onset correction per part | CC0 (Dryad) | HF per-file mirror |
| Bach10 / TRIOS / PHENICX | Chamber / orchestral | 10 / 5 / 4 | — | Score-aligned + annotated | unstated / CC BY-NC-SA 2.0 UK / conflicting | Small whole downloads |
| MusicNet (EM) | Classical | 330 (11.1 GB) | — | DTW score alignment, about 4% error; EM relabel | CC BY 4.0 | HF per-file mirror |
| RWC-P (2.0) | Japanese pop, real band + vocals | 100 (4.07 GB zip) | — | Karaoke MIDI, DTW-aligned, informal checks | CC BY-NC 4.0 | Zip byte ranges |
| ChoraleBricks | Wind SATB, modular mixes | 10 chorales (1.16 GB) | — | Time-aligned symbolic + note events | CC BY 4.0 | Whole (small) |
| MDB Drums | MedleyDB real mixes, drums only | 23 | 44.1 kHz | Manual drum onsets | CC BY-NC-SA 4.0 | GitHub per-file |
| ENST-Drums | Drums (+ accompaniment) | 3 × about 75 min (9.61 GB) | — | Annotated drum onsets | CC BY-NC-ND 4.0 | Whole tar.zst |
| MedleyDB (+ MDB-*-synth) | Real multitracks with vocals | 196 | 44.1 kHz/16-bit | Melody F0; exact F0 in synth versions; no notes | CC BY-NC-SA 4.0 (secondary sources) / CC BY-NC 4.0 | Request access |
| MIR-ST500 / DALI | Pop vocals | 500 / 5358 | YouTube | Vocal notes, automatic/refined alignment | repo unstated / CC BY-SA (mirdata) | Labels only; audio from YouTube |

- **Recommended benchmark shape:**
  - **Tier R (rendered, 5–50 ms):** about 20–30 Slakh redux test tracks plus about 10–20 AAM tracks. The
    mirror's `test/` starts at Track01876, consistent with the original 1500/375/225 split, so BabySlakh's
    Track00001–00020 lie in the train range.
  - **Tier D (drums in real mixes):** STAR Drums test items and MDB Drums.
  - **Tier P (real performances, reported at all four tolerances, judged mainly at 20 and 50 ms):** URMP plus
    RWC-P, with vocals from RWC-P only.
- **Licence handling:** record each item's licence per song. RWC, MedleyDB, MDB Drums, ENST-Drums and MoisesDB
  are non-commercial, which is acceptable for the stated private use.

### Gaps
- Not checked: whether `WhiRik/slakh_flac` files are byte-identical to the Zenodo originals.
- Not checked: whether Zenodo rate limits (the response carried `x-ratelimit-limit: 133`) constrain
  many-range zip extraction.
- AAM's per-track layout inside the zips was not inspected, so per-song range extraction there is inferred,
  not tested.
