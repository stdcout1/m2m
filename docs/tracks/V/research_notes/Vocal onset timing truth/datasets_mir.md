# MIR singing datasets as sources of vocal note-onset truth: licence, access, annotations, precision

Research date: 2026-12-10. Every Zenodo record below was read through the Zenodo JSON API
(`https://zenodo.org/api/records/<id>`). The sizes are the byte counts that API reports. Licence quotes are
verbatim from the page cited. Where the only source is a paper, a loader or a third-party page, the finding
is marked **unverified**. Nothing was downloaded except paper PDFs, and the MIR-1K, iKala and MoisesDB pages
were checked with HTTP HEAD requests only.

## Overall: can any existing singing dataset give note-onset truth known to 3 ms?

### Takeaway
No. None of these datasets documents its vocal onsets to 3 ms or better:
- The F0-based truths sit on 5.8 ms (MedleyDB), 10 ms (RWC/AIST), 10 or 20 ms (MIR-1K; sources conflict) or 32 ms (iKala) grids.
- The hand-made note onsets (vocadito, Molina 2014, TONAS, SSVD) report no timing precision, and the one
  inter-annotator study (vocadito) finds low agreement even at the usual 50 ms tolerance.
- Large sets (DALI, MIR-ST500, Cmedia) are aligned automatically and get their audio from YouTube.

The usable route to 3 ms is to re-time isolated vocals at the sample level. Candidates: VocalSet and vocadito
(open, CC BY 4.0), MedleyDB, MUSDB18-HQ and MoisesDB vocal stems (non-commercial; some need a request), and
the Molina 2014 a cappella set (CC BY-NC-ND 4.0). That truth would carry an onset definition the project
states itself.

### Cited Findings
Summary table (details and sources in the sections below):

| Dataset | Licence (official page) | Access | Size | Vocal audio | Onset-related timing |
|---|---|---|---|---|---|
| VocalSet | CC BY 4.0 (Zenodo metadata) | Zenodo open | 2.08 GB (v1.0/1.1 zip), 5.99 GB (v1.2 zip) | Isolated, studio, 44.1 kHz (paper) | None |
| vocadito | CC BY 4.0 (Zenodo + mirdata loader) | Zenodo open | 58.5 MB | Isolated solo, 44.1 kHz 16-bit mono, phone/computer mics | F0 (Tony/pYIN, hand-corrected), 2 independent note annotations (Tony), untimed lyrics |
| MIR-1K | No licence found | Direct HTTP zip (mirlab.org) | 1.02 GB | Voice on the right channel, karaoke accompaniment on the left | Pitch (semitones), unvoiced-class labels on 40 ms frames / 20 ms hop |
| iKala | "custom" (historic) | Host gone (DNS fails) | n/a | Voice on the right channel | Pitch every 32 ms (mirdata), lyrics with ms start/end |
| MedleyDB 1.0/2.0 | CC BY-NC-SA 4.0, "non-commercial research use only" | Zenodo **request access** | Not stated | Multitrack incl. vocal stems, 44.1 kHz | Per-stem F0 (Tony 0.5/0.6) at 256 samples = 5.8 ms |
| MUSDB18 / -HQ | "Other (Non-Commercial)", "educational purposes only" | Zenodo shows open; sigsep page says request | 4.68 GB / 22.66 GB | Vocal stem (AAC 256k / WAV), 44.1 kHz | None |
| MUSDB18 7 s | cc-by-4.0 metadata (see caveat) | Zenodo open | 0.15 / 0.93 / 6.46 GB | 7 s excerpts with stems | None |
| MoisesDB | CC BY-NC-SA 4.0 | Download via music.ai research site | Not stated | 240 multitracks with vocal stems | None found |
| DSD100 | Refers to Mixing Secrets library | Direct zip | 14 GB (120 MB subset) | Vocal stem, 44.1 kHz | None |
| RWC 2.0 (RWC-P) | CC BY-NC 4.0 | Zenodo open (since Feb 2026) | RWC-P.zip 4.07 GB | Mixtures only, from CD masters | AIST melody F0 every 10 ms, hand-set in an editor |
| DALI | CC BY-NC-SA 4.0 | Annotations: Zenodo request; audio: YouTube | n/a | None (YouTube links) | Karaoke-user notes, automatically aligned globally; precision unmeasured |
| TONAS | "internal non-commercial use only", no redistribution (via mirdata) | Zenodo request + email | Not stated | 72 a cappella flamenco excerpts | Manual note transcriptions |
| Molina 2014 | CC BY-NC-ND 4.0 (RIUMA) | Direct download (RIUMA) | 82.66 MB | 38 a cappella melodies, 44.1 kHz/16-bit mono | Cross-checked manual notes; onset at vowel after l/m/n |
| MIR-ST500 | None found | YouTube URLs + script | n/a | None distributed | Note labels; onsets refined automatically |
| Cmedia | None found | YouTube links (secondary source) | n/a | None distributed | Note labels |
| SSVD v2.0 (MusicYOLO) | None found | GitHub repo | Not stated | Sight-singing recordings | Manual onsets at second-harmonic appearance |
| NUS-48E | cc-by-4.0 on a 2026 third-party Zenodo upload (**unverified**) | Zenodo open (third-party) | 1.08 GB | Isolated sung + spoken, 12 singers | Manual phone-level boundaries |

- vocadito's two expert annotators, using Tony, agree on note events (onset tolerance not stated in the text, so
  presumably the mir_eval default) with mean F = 0.64 (min 0.34, max 0.88) and mean F without offsets
  (Fno) = 0.74 (min 0.57, max 0.94) over 40 tracks — [vocadito paper, Table 2](https://arxiv.org/abs/2110.05580)
- DALI's authors state they "cannot measure it precisely since DALI dataset does not have ground-truth label
  annotations to that end" — [DALI paper, arXiv 1906.10606](https://arxiv.org/abs/1906.10606)

### Inferences
- **Grid quantisation alone.** An onset read off an F0 grid of hop h has an error of up to h/2 even with a
  perfect annotator, and an RMS of h/√12 if the true onset is uniform within the frame:
  - 5.8 ms hop (MedleyDB): at most 2.9 ms, RMS 1.7 ms;
  - 10 ms hop (RWC AIST): at most 5 ms, RMS 2.9 ms;
  - 20 ms hop (MIR-1K, if 20 ms is right): at most 10 ms, RMS 5.8 ms;
  - 32 ms hop (iKala): at most 16 ms, RMS 9.2 ms.

  So only MedleyDB's grid even permits 3 ms, and only for voicing onsets, which exclude consonants.
- **Onset definitions differ between datasets.** "Known to 3 ms" needs the project's own operational
  definition (track V brief):
  - MedleyDB and AIST label pitch, so their onsets are pitched/voiced onsets;
  - Molina puts the onset at the vowel, not at an l/m/n consonant;
  - one vocadito annotator marks the lyric transient, the other the pitch start;
  - SSVD uses the appearance of the second harmonic.
- **Licences.** Every source allowed under the project's rules (non-commercial, no unlicensed audio) is either
  CC BY 4.0 (VocalSet, vocadito), CC BY-NC(-SA/-ND) (RWC, MedleyDB, MoisesDB, Molina) or non-commercial
  "educational" (MUSDB18). DALI audio, MIR-ST500 and Cmedia depend on YouTube downloads, which the project's
  rule against fetching copyrighted audio from unlicensed sources excludes.

### Gaps
- No dataset found publishes per-onset uncertainty or a sample-level re-timing study for sung onsets. Measuring
  one would be new work (see the dataset sections).
- MedleyDB, MoisesDB and TONAS sizes are not stated on their official pages.

## VocalSet (Wilkins et al. 2018; Zenodo 1193957 / 1442513)

### Takeaway
VocalSet is open (CC BY 4.0) and has 10.1 h of isolated studio singing by 20 professionals:
- scales, arpeggios and long tones on five vowels, and song excerpts with lyrics;
- some takes sung to a metronome (fast at 330 BPM, slow at 60 BPM);
- no onset, note or phoneme annotations.

Its value is clean isolated material for building truth by re-timing or by construction.

### Cited Findings
- **Zenodo 1193957**, "VocalSet: A Singing Voice Dataset", version 1.0, published 2018-03-08, licence id
  `cc-by-4.0`, access open, one file `VocalSet.zip` of 2,077,087,366 bytes (about 2.08 GB) —
  [Zenodo API 1193957](https://zenodo.org/api/records/1193957)
- **Zenodo 1442513** is version 1.2, latest in concept 1193956, licence id `cc-by-4.0`, access open. Files:
  `VocalSet1-2.zip` of 5,991,573,193 bytes (about 5.99 GB, above the 5 GB approval threshold) and
  `VocalSet11.zip` of 2,077,243,579 bytes (about 2.08 GB). Version 1.2 adds organisations by singer, by
  technique and by vowel — [Zenodo API 1442513](https://zenodo.org/api/records/1442513)
- Zenodo description: "10.1 hours of monophonic recorded audio" of professional singers, "sung in contexts
  of scales, arpeggios, long tones, and excerpts." The Zenodo description says nothing about sample rate,
  lyrics or onsets — [Zenodo 1193957](https://zenodo.org/records/1193957)
- Paper content. "The dataset consists of 3,560 WAV files, totalling 10.1 hours of recorded, edited audio",
  from "9 female and 11 male professional singers". Each singer sang "Row, Row, Row Your Boat, Caro Mio Ben,
  and Dona Nobis Pacem each in vibrato and straight tone, as well as an excerpt of their choice"; every
  arpeggio, scale and long tone was sung on vowels a, e, i, o, u — [Wilkins et al., ISMIR 2018](http://ismir2018.ircam.fr/doc/pdfs/114_Paper.pdf)
- Paper recording setup: "studio-quality recording booth with an Audio-Technica AT2020 condenser
  microphone". "A metronome was played for the singers immediately prior to recording for techniques that
  required a specific tempo. Techniques marked 'fast' ... were targeted at 330 BPM, while techniques marked
  'slow' were targeted at 60 BPM." — [Wilkins et al., ISMIR 2018](http://ismir2018.ircam.fr/doc/pdfs/114_Paper.pdf)
- 44.1 kHz appears in the paper only as the preprocessing rate ("partitioned them into 3 second,
  non-overlapping chunks at a sample rate of 44.1k"); the native file rate is not stated explicitly —
  [Wilkins et al., ISMIR 2018](http://ismir2018.ircam.fr/doc/pdfs/114_Paper.pdf)
- The paper itself is "Licensed under a Creative Commons Attribution 4.0 International License (CC BY 4.0)"
  (the paper text; the data licence is the Zenodo metadata above) — [Wilkins et al., ISMIR 2018](http://ismir2018.ircam.fr/doc/pdfs/114_Paper.pdf)

### Inferences
- VocalSet has no timing annotations. The metronome played "immediately prior to recording" does not appear
  to be in the files, so the metronome gives no onset truth either.
- VocalSet's use for 3 ms truth is as material:
  - cut isolated sung syllables or notes whose onset is then defined at the sample level on the clean signal;
  - place them by construction into Tier A or Tier B backings (the "by construction" route in the track V
    brief).
- Its excerpts (three songs with lyrics, two styles each) give consonant-vowel onsets on real songs.
- `VocalSet11.zip` (2.08 GB) is under the 5 GB threshold. `VocalSet1-2.zip` (5.99 GB) is not.

### Gaps
- Native sample rate and bit depth: not confirmed from an official page (44.1 kHz is likely but unverified).
- Whether 1.1 and 1.2 differ in audio or only in organisation: the Zenodo text implies organisation only, not
  verified.
- Singer counts: the paper says 9 female and 11 male, while a paraphrase of the Zenodo text read "9 male, 11
  female". Not resolved by verbatim quote.

## vocadito (Bittner et al. 2021; Zenodo 5557945)

### Takeaway
vocadito is open (CC BY 4.0) and tiny (58.5 MB): 40 solo monophonic excerpts at 44.1 kHz. It has a Tony/pYIN
hand-corrected F0 and two independent hand-corrected note annotations. Its inter-annotator note agreement is
low (F = 0.64, Fno = 0.74), the most direct evidence in the literature that sung "note onset" is ambiguous
before any question of milliseconds. Annotators disagree on whether the onset is the lyric transient or the
pitch start.

### Cited Findings
- **Versions.** Three Zenodo versions, all `cc-by-4.0`, all published 2021-10-11 (concept 5557944):

  | Record | Version | `vocadito.zip` size | Description adds |
  |---|---|---|---|
  | 5557945 | v0 | 58,491,239 B | (first version) |
  | 5578259 | v1 | 58,503,561 B | link to the technical report |
  | 5578807 | v2, latest | 58,492,257 B | "Python code for loading this dataset is included in mirdata" |

  — [Zenodo API 5557945 versions](https://zenodo.org/api/records/5557945/versions)
- Zenodo description: "vocadito is a dataset of 40 short excerpts of solo, monophonic singing." "Annotations
  are labeled by trained musicians." It provides frame-level f0, "2 versions of note annotations (from 2
  different annotators)", lyrics and language — [Zenodo API 5557945](https://zenodo.org/api/records/5557945)
- The mirdata loader's `LICENSE_INFO` is "Creative Commons Attribution 4.0 International", and its download URL
  is record 5578807 — [mirdata vocadito.py](https://raw.githubusercontent.com/mir-dataset-loaders/mirdata/master/mirdata/datasets/vocadito.py).
  This contradicts mirdata's quick-reference table, which shows a CC BY-NC-SA 4.0 badge for vocadito —
  [mirdata quick reference](https://mirdata.readthedocs.io/en/stable/source/quick_reference.html). The
  official Zenodo licence is CC BY 4.0.
- **Audio.** 28 volunteers; "many of the recordings are from cell phone or computer microphones"; "reformatted
  from their original format into 44.1 kHz, 16 bit mono .wav files"; 10 to 40 s recordings —
  [vocadito paper](https://arxiv.org/abs/2110.05580)
- **F0 method.** "f0 annotations are created using Tony [26], a software application which first automatically
  estimates the f0 using the pYIN [27] algorithm, and then allows an annotator to manually correct mistakes
  made by the algorithm. One annotator created f0 annotations in this manner for each of the 40 tracks."
  Most corrections removed f0 "in frames where no f0 was present (e.g. during consonants)" —
  [vocadito paper](https://arxiv.org/abs/2110.05580)
- **Note method.** "Note annotations were also created using Tony, which similarly for f0, uses an algorithm to
  estimate note events and allows an annotator to correct the estimates." "The annotators were instructed to
  annotate the notes they would play if they had to reproduce it on the piano." —
  [vocadito paper](https://arxiv.org/abs/2110.05580)
- **Lyrics.** "The lyrics are provided as text, without timing information." —
  [vocadito paper](https://arxiv.org/abs/2110.05580)
- **Inter-annotator agreement** (Table 2, Annotator 2 as reference, over 40 tracks). Acc is frame accuracy on
  10 ms frames, a match meaning within a semitone; F and Fno are "standard note event-level transcription
  metrics":

  | Metric | Mean | SD | Min | Max |
  |---|---|---|---|---|
  | Acc | 0.83 | 0.08 | 0.61 | 0.92 |
  | F | 0.64 | 0.13 | 0.34 | 0.88 |
  | Fno | 0.74 | 0.09 | 0.57 | 0.94 |

  The body text says Acc is "0.80 on average", which disagrees with the table's 0.83 —
  [vocadito paper](https://arxiv.org/abs/2110.05580)
- **Onset definition disagreement.** On the lyric "had", one annotator "notated the onset along with the lyric
  start (annotating the transient as part of the note)", while the other "annotates it as starting when the
  pitch begins". The paper misprints both as "Annotator 2". Annotator 1 also split grace notes and ornaments
  into separate notes; Annotator 2 merged them — [vocadito paper](https://arxiv.org/abs/2110.05580)

### Inferences
- The paper does not state the onset tolerance for F and Fno. Since it cites standard note metrics, it is
  probably mir_eval's default of ±50 ms (unverified). If so, even at 50 ms a quarter of onsets do not match
  between two expert annotators. That is mostly segmentation (ornaments) and definition (transient against
  pitch start), not timing noise.
- The F0 hop is not stated in the paper. Tony's default pYIN hop is commonly 256 samples at 44.1 kHz (5.8 ms),
  unverified here. Checking the timestamps in the 58 MB zip would settle it cheaply.
- vocadito is the cheapest legal set (CC BY 4.0, 58 MB, isolated vocals) for a sample-level re-timing study:
  - re-time onsets on the waveform;
  - compare against both annotators and the F0 voicing onsets;
  - measure how far "lyric start" and "pitch start" lie apart on real singing (a track V question).

### Gaps
- F0 hop and the onset tolerance used for F and Fno: not stated in the paper text retrieved.
- Tony version and note-detection settings: not stated.

## MIR-1K (Hsu & Jang 2010)

### Takeaway
MIR-1K is still downloadable as a direct 1.02 GB zip from mirlab.org, but no licence or terms of use were
found on any official page:
- 1,000 clips (133 min) from 110 karaoke songs, sung by 19 amateurs;
- voice on the right channel, karaoke accompaniment on the left;
- pitch labels and unvoiced-sound class labels on a 20 ms hop (40 ms frames);
- far too coarse for 3 ms truth, and the licence is unknown.

### Cited Findings
- **Availability.** HTTP HEAD on 2026-12-10: `http://mirlab.org/dataset/public/MIR-1K.zip` returned
  `200 OK`, `Content-Length: 1022400042`, `Last-Modified: Thu, 21 May 2020`. `MIR-1K.rar` returned 404 (HEAD
  request; the source is the server response itself, [mirlab.org](http://mirlab.org/dataset/public/MIR-1K.zip)).
- The official description page (Google Sites, `sites.google.com/site/unvoicedsoundseparation/mir-1k`) now
  redirects to a Google login and could not be read —
  [Google Sites URL](https://sites.google.com/site/unvoicedsoundseparation/mir-1k)
- **Third-party Zenodo record 3532216**: creator Xulong Zhang, not the authors; access restricted; no licence
  id; no files. The description credits Chao-Ling Hsu and Jyh-Shing Roger Jang and says:
  - "the music accompaniment and the singing voice are recorded at left and right channels, respectively";
  - 1,000 clips from 110 karaoke songs, 4 to 13 s each, 133 min in all, sung by 8 female and 11 male
    mostly amateur lab members;
  - manual annotations include pitch contours in semitones, lyrics, and five unvoiced-sound classes
    (unvoiced stop, unvoiced fricative and affricate, /h/, inhaling, others);
  - "The length and the shift of the frame are 40 ms and 20 ms, respectively."

  — [Zenodo API 3532216](https://zenodo.org/api/records/3532216) (**secondary/unverified**: not uploaded by
  the authors)
- **Pitch hop conflict.** Secondary sources disagree: some reviews give pitch labels every 10 ms, PESTO gives a
  20 ms hop. 16 kHz sample rate per a review (search result summary of
  [melody extraction review, arXiv 2202.01078](https://arxiv.org/pdf/2202.01078) and
  [PESTO, arXiv 2508.01488](https://arxiv.org/pdf/2508.01488); **unverified**)
- MIR-1K does not appear in mirdata's quick-reference table —
  [mirdata quick reference](https://mirdata.readthedocs.io/en/stable/source/quick_reference.html)

### Inferences
- The accompaniment comes from karaoke tracks of commercial songs. With no licence stated, the rights
  situation is unclear. Before the project uses MIR-1K, the human should write to the authors (MIR Lab,
  NTHU/NTU).
- The isolated right-channel vocals could in principle be re-timed at the sample level, but they are at
  16 kHz (if the secondary sources are right), sung by amateurs, and without note labels.

### Gaps
- Exact licence or terms of use: none found.
- Whether the pitch-label hop is 10 or 20 ms: unresolved. The dataset's own readme inside the zip would settle
  it (not downloaded).

## iKala (Chan et al. 2015)

### Takeaway
iKala is effectively withdrawn: its official host no longer resolves, and mirdata says most of it cannot be
downloaded. Its labels (pitch every 32 ms, lyrics with ms start/end times) would be too coarse anyway.

### Cited Findings
- `mac.citi.sinica.edu.tw` does not resolve (DNS failure on 2026-12-10, both WebFetch and curl) —
  [iKala official URL](http://mac.citi.sinica.edu.tw/ikala/)
- The mirdata loader says:
  - DOWNLOAD_INFO: "Unfortunately most of the iKala dataset is not available for download.";
  - LICENSE_INFO: "When it was distributed, Ikala used to have a custom license.";
  - "252 30-second excerpts sampled from 206 iKala songs (plus 100 hidden excerpts reserved for MIREX)";
  - "The music accompaniment and the singing voice are recorded at the left and right channels respectively";
  - human-labelled pitch contours with `TIME_STEP = 0.032` s;
  - lyrics timed by "start time (ms), end time (ms)".

  — [mirdata ikala.py](https://raw.githubusercontent.com/mir-dataset-loaders/mirdata/master/mirdata/datasets/ikala.py)
  (**secondary**, as the official page is gone)
- mirdata's quick reference marks iKala audio and annotations as not downloadable, with a "Custom" licence —
  [mirdata quick reference](https://mirdata.readthedocs.io/en/stable/source/quick_reference.html)

### Inferences
- iKala is not a usable source: it is unavailable, and its 32 ms pitch grid gives up to 16 ms quantisation
  error.

### Gaps
- When and why iKala was withdrawn: no primary statement found.

## MedleyDB 1.0 and 2.0 (Bittner et al. 2014, 2016)

### Takeaway
MedleyDB is CC BY-NC-SA 4.0, for "non-commercial research use only", and the full audio needs a Zenodo access
request, which the human must make. Its multitracks include isolated vocal stems at 44.1 kHz. The per-stem F0
is Tony-made and cross-checked, on a 256-sample (5.8 ms) grid, and annotated only where pitch is present
(consonants unpitched). It is the finest-grid real-music vocal F0 found, but it has no note onsets.

### Cited Findings
- Licence on the downloads page:
  - "offered free of charge for non-commercial research use only";
  - "licensed under a Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International License";
  - "made available on an "as is" basis";
  - the authors "ask that you do not republish the dataset" (in full or in part) without their consent.

  — [MedleyDB downloads](https://medleydb.weebly.com/downloads.html)
- Access: "To download MedleyDB and MedleyDB 2.0 in their entirety, please request access via Zenodo at the
  following links." A sample version (`MedleyDB_Sample.tar.gz`) is downloadable from Zenodo —
  [MedleyDB downloads](https://medleydb.weebly.com/downloads.html)
- Zenodo 1649325, "MedleyDB Audio", version 1.0, publication date 2014-10-28: access restricted, no licence
  id, file list hidden. Annotations are on GitHub —
  [Zenodo API 1649325](https://zenodo.org/api/records/1649325)
- Zenodo 1715175, "MedleyDB 2.0 Audio", published 2016-08-11: access restricted, file list hidden. "THE
  MULTITRACKS IN THIS RELEASE ARE NEW." — [Zenodo API 1715175](https://zenodo.org/api/records/1715175)
- Audio: 44.1 kHz, 16-bit WAV; mixes and stems stereo, raw tracks mono —
  [MedleyDB description](https://medleydb.weebly.com/description.html)
- F0 method:
  - "Pitch annotations were created using Tony versions 0.5 and 0.6."
  - One annotator per track; "these annotations were checked and possibly cleaned by a different annotator."
  - "The pitch was annotated only when melodic content was present."
  - Reverb tails and consonant vocal sounds were treated as unpitched.
  - "All melody annotations were generated using pitch annotations of individual stems."

  — [MedleyDB description](https://medleydb.weebly.com/description.html)
- Grid: "time stamp step size: ~5.8 milliseconds (256 samples at a sample rate of 44100)" —
  [MedleyDB description](https://medleydb.weebly.com/description.html)
- mirdata lists MedleyDB melody (108 tracks) and MedleyDB pitch (103 stems) with audio requiring a key (🔑) —
  [mirdata quick reference](https://mirdata.readthedocs.io/en/stable/source/quick_reference.html)
- 46 of MUSDB18's 150 tracks come from MedleyDB, "licensed under Creative Commons (BY-NC-SA 4.0)" —
  [Zenodo API 1117372](https://zenodo.org/api/records/1117372)

### Inferences
- **Voicing onsets.** Per-stem F0 on vocal stems gives voicing onsets on a 5.8 ms grid: quantisation of at
  most 2.9 ms before any annotator error. They mark the pitched onset, not the consonant.
- **Sample-level re-timing.** The isolated vocal stems (MedleyDB, or its 46 tracks inside MUSDB18) allow
  re-timing at the sample level, so mixture-domain truth can be checked against stem-domain truth.
- **Request needed.** Access is a Zenodo request: write it up for the human; do not request it yourself.

### Gaps
- Full-dataset size in GB: not stated on the official pages.
- No published precision or inter-annotator figure for the MedleyDB pitch annotations was found.

## MUSDB18, MUSDB18-HQ, the 7-second excerpts, DSD100 and MoisesDB

### Takeaway
None of these has timing annotations. Their value is isolated vocal stems for re-timing or for checking
separation:
- MUSDB18 (4.68 GB, AAC) and MUSDB18-HQ (22.66 GB, WAV) are non-commercial "educational purposes only". Zenodo
  now shows them as open, while sigsep's page still says access must be requested.
- The 7-second excerpt set is tagged CC BY 4.0 on Zenodo, which is doubtful given the source licences.
- DSD100 defers to the Mixing Secrets library.
- MoisesDB is CC BY-NC-SA 4.0, downloaded from music.ai.

### Cited Findings
- **MUSDB18** (Zenodo 1117372, v1.0.0, 2017-12-17):
  - licence id `other-nc`; `musdb18.zip` is 4,684,228,845 bytes;
  - terms: "provided for educational purposes only", "should not be used for any commercial purpose without
    the express permission of the copyright holders";
  - sources: 100 tracks from the "Mixing Secrets" library, 46 from MedleyDB (BY-NC-SA 4.0), 2 from Native
    Instruments, 2 from The Easton Ellises (BY-NC-SA 3.0);
  - format: Native Instruments STEMS .mp4 with five stereo AAC streams at 256 kbps; 44.1 kHz; the mixture is
    encoded separately.

  — [Zenodo API 1117372](https://zenodo.org/api/records/1117372)
- On 2026-12-10, the MUSDB18 Zenodo page shows "Open" with a Download button and no "Request access", and its
  sidebar licence reads "Other (Non-Commercial)" — [Zenodo 1117372](https://zenodo.org/records/1117372).
  This contradicts sigsep's page: it "requires that users request access", "We manually check this requests",
  and the dataset "can only be used for academic purposes" — [sigsep MUSDB18](https://sigsep.github.io/datasets/musdb.html)
- **MUSDB18-HQ** (Zenodo 3338373, v1.0.0, 2019-08-01): licence id `other-nc`; open on Zenodo;
  `musdb18hq.zip` is 22,656,664,047 bytes (above the 5 GB approval threshold); same terms; WAV stems
  `mixture/drums/bass/other/vocals.wav` at 44.1 kHz —
  [Zenodo API 3338373](https://zenodo.org/api/records/3338373), [Zenodo 3338373](https://zenodo.org/records/3338373)
- sigsep notes the AAC compression limits bandwidth to 16 kHz, and that the mixture differs slightly from the
  sum of the sources — [sigsep MUSDB18](https://sigsep.github.io/datasets/musdb.html)
- **SiSEC18-MUS 7 s excerpts** (Zenodo 3270814, v1.0.1, 2019-07-01): licence id `cc-by-4.0`, open. Files:
  `MUSDB18-7-STEMS.zip` (147 MB), `MUSDB18-7-WAV.zip` (933 MB), `SiSEC18-MUS-7-WAV.zip` (6.46 GB). The
  excerpts are 7 s "from each audio track by determining the most active parts of each source" —
  [Zenodo API 3270814](https://zenodo.org/api/records/3270814)
- **DSD100**:
  - "Please refer to this original resource for any question regarding your rights on your use of the DSD100
    data" (the Mixing Secrets Free Multitrack Download Library);
  - full set 14 GB at `http://liutkus.net/DSD100.zip`, subset 120 MB;
  - 44.1 kHz stereo; stems drums/bass/vocals/other; 100 tracks.

  — [sigsep DSD100](https://sigsep.github.io/datasets/dsd100.html)
- **MoisesDB** licence: "`MoisesDB` is distributed under the Creative Commons Attribution-NonCommercial-ShareAlike
  4.0 International License (CC BY-NC-SA 4.0)." Download: "Please download the dataset at our research
  website." — [MoisesDB GitHub](https://github.com/moises-ai/moises-db). The research site says "offered free
  of charge for non-commercial research use only", 240 multitrack songs, 47 artists, 12 genres, 14 h 24 min
  46 s — [music.ai research](https://music.ai/research/). The arXiv abstract gives 240 tracks, 45 artists,
  12 genres and a two-level stem taxonomy — [arXiv 2307.15913](https://arxiv.org/abs/2307.15913) (45 and 47
  artists conflict).

### Inferences
- The 7 s set's `cc-by-4.0` tag cannot be more permissive than the source tracks (BY-NC-SA and "educational
  only"). Treat it as non-commercial and educational; do not rely on CC BY.
- **For timing work, prefer WAV over AAC.** AAC adds encoder priming and delay, so stem timing in MUSDB18 .mp4
  depends on the decoder. MUSDB18-HQ avoids this but needs the human's approval at 22.66 GB. The 933 MB
  `MUSDB18-7-WAV.zip` is a small WAV alternative for pilots. (The claim about AAC priming is general codec
  knowledge, not from a cited source here.)
- **Access needs the human.** MUSDB18's access state is ambiguous: open on Zenodo, "request" on sigsep. The
  human should confirm before anyone downloads. MoisesDB's download page may involve a form or terms
  (not visible to WebFetch), so the human should get it as well.

### Gaps
- MoisesDB size in GB and whether the download needs a form: not stated on the pages read.
- Whether MoisesDB separates lead and background vocals: not confirmed from the pages read.

## RWC Music Database: Popular (RWC 2.0 on Zenodo) and the AIST annotations

### Takeaway
RWC audio is CC BY-NC 4.0 and open on Zenodo since February 2026 (RWC-P.zip, 4.07 GB), taken from the CD
masters. No multitrack or vocal-only audio is released. The AIST melody annotation, now on GitHub as
rwc-music/rwc-annotations (CC BY-NC 4.0), is an F0 trajectory:
- on a 10 ms grid;
- set by hand in an editor over a spectrogram by one annotator with absolute pitch;
- initialised from F0 of the pre-mixdown melody track where available.

The 10 ms grid alone caps onset precision at ±5 ms.

### Cited Findings
- **Zenodo 18656623**, "RWC Music Database", published 2026-02-16, latest version. Licence: "Creative Commons
  Attribution-NonCommercial 4.0 International (CC BY-NC 4.0)". Access open. Files:
  - RWC-J.zip 2.13 GB;
  - RWC-C.zip 2.97 GB;
  - RWC-G.zip 3.93 GB;
  - RWC-P.zip 4,071,840,278 bytes (4.07 GB);
  - RWC-R.zip 0.32 GB;
  - changelog.txt.

  The record "contains audio data only", and "Users are requested to credit the original authors and
  publications when using this data." — [Zenodo API 18656623](https://zenodo.org/api/records/18656623)
- The earlier version, Zenodo 17177919 (published 2026-02-01, not latest, concept 17177918), is a single
  `RWC-CGJPR.zip` of 13.4 GB, CC BY-NC 4.0. The rwc-annotations README still links this older record —
  [Zenodo API 17177919](https://zenodo.org/api/records/17177919), [rwc-annotations](https://github.com/rwc-music/rwc-annotations)
- rwc-annotations: "This project is licensed under the CC BY-NC 4.0".
  - Preprocessed for RWC-P in this repository: "MIDI (aligned), Beats, Chords".
  - The archive repository holds "MIDI (aligned), Chords, Beats, Tempo, Structure, Melody (F0), Lyrics, Vocal
    and instrumental activity segments".

  — [rwc-annotations](https://github.com/rwc-music/rwc-annotations), [rwc-music org](https://github.com/rwc-music)
  (rwc-annotations last updated 2026-06-26; rwc-annotations-archive 2025-10-21)
- AIST annotation page, melody:
  - "The melody line is represented as the temporal trajectory of the fundamental frequency (F0)."
  - "The F0 is measured in hertz and the discrete time step is 10 ms."
  - "For time steps where the melody line is absent, the F0 is set to 0 Hz."
  - The annotator was "a music college graduate with absolute pitch", using a "multipurpose music-scene
    labeling editor".
  - F0 was initialised from a pre-mixdown melody track "when available".
  - It covers RWC-MDB-P-2001 No. 1–100 and RWC-MDB-R-2001 No. 1–15.
  - "Please note that the AIST Annotation is not perfect and still includes some errors."

  — [AIST Annotation](https://staff.aist.go.jp/m.goto/RWC-MDB/AIST-Annotation/)
- The AIST page's legacy terms ("may not be used for any purpose other than research", the RWC Pledge's ban
  on redistribution) are now archival. It says the database is "available for online download since February
  2026" and the annotations live in rwc-music/rwc-annotations —
  [AIST Annotation](https://staff.aist.go.jp/m.goto/RWC-MDB/AIST-Annotation/)
- No vocal-only or multitrack audio is described. Pre-mixdown tracks were used internally for beat clicks and
  melody F0 but not released — [AIST Annotation](https://staff.aist.go.jp/m.goto/RWC-MDB/AIST-Annotation/)
- RWC Revisited (Balke, Zeitler, Arifi-Müller, McFee, Nakano, Goto, Müller; TISMIR 9(1) 21–35, 2026,
  doi:10.5334/tismir.326) "announce[s] the official release of the original RWC audio material under a
  Creative Commons license (CC BY-NC 4.0)". "the distributed files stem from the original master tracks used
  in the CD production— not from consumer-ripped copies", which the authors call "essential for ensuring high
  fidelity and timing accuracy". All 100 RWC-P tracks contain vocals. New community contributions such as
  time-aligned lyrics go first to rwc-annotations-archive —
  [RWC Revisited ePrint](https://www.audiolabs-erlangen.com/content/05_fau/assistant/00_balke/01_publications/2026_BalkeZAMTGM26_RWCRevisited_TISMIR_ePrint.pdf)

### Inferences
- **Precision floor.** An F0 voicing onset read from AIST's 10 ms grid has a quantisation error of up to
  ±5 ms (RMS about 2.9 ms if uniform), before annotator error. This matches the project's "about 5 ms"
  figure for `tier_b_rwc_p_split`. The limit is at least partly the hop size, which answers part of the
  brief's question.
- **The annotation's source.** Because the annotator started from the pre-mixdown melody track "when
  available", the hand F0 may have been placed against isolated vocals the project cannot get. The
  annotation may therefore be better than anything re-measurable from the mixture.
- **Refinement.** Refining these onsets below 10 ms needs the mixture (or a separated stem) plus a sub-frame
  detector, and that brings in the separation question.
- **Download size.** RWC-P.zip (4.07 GB) is under the 5 GB threshold. The single 13.4 GB archive is not.

### Gaps
- Which RWC-P songs had a pre-mixdown melody track: not listed on the page read.
- The AIST annotations' own measured precision: no figure found.

## DALI (Meseguer-Brocal et al. 2018, 2020)

### Takeaway
DALI's annotations are CC BY-NC-SA 4.0 and need a Zenodo request. Its audio is not distributed: it comes from
YouTube, which the project's rules exclude. Its notes are karaoke-user annotations fitted to audio only by a
global offset and frame-rate correction. The authors say alignment precision could not be measured and local
errors were left unsolved, so DALI is not a timing truth.

### Cited Findings
- Licence: "This work is licensed under a Creative Commons Attribution-NonCommercial-ShareAlike 4.0
  International License." Audio is fetched with `dali_code.get_audio()` and youtube_dl. Known issues include
  "errors in local note alignments" and songs where "all the notes are place off by the same certain
  interval" — [DALI GitHub](https://github.com/gabolsgabs/DALI)
- Zenodo 2577915, "The DALI dataset", published 2019-02-26: access restricted; no licence id; file list
  hidden; not the latest version (concept 2577914) — [Zenodo API 2577915](https://zenodo.org/api/records/2577915).
  mirdata's download info says "visit: https://zenodo.org/record/2577915 and request access" —
  [mirdata dali.py](https://raw.githubusercontent.com/mir-dataset-loaders/mirdata/master/mirdata/datasets/dali.py)
- 5358 songs in v1.0 and 7756 in v2.0, notes and lyrics at four granularities (notes, words, lines,
  paragraphs) — [TISMIR 2020 "Creating DALI" via DOAJ](https://doaj.org/article/17d42789cf474c1499b2e0f2799bd90a)
  (search snippet, **unverified** full text)
- Paper statements:
  - The annotations come from "Karaoke resources" where "nonexpert users manually describe the lyrics of a
    song as a sequence of annotations".
  - Global misfit is corrected "by modifying the provided offset time and frame rate".
  - "In this paper we only focus on global problems leaving the local ones for future works."
  - On alignment, "we cannot measure it precisely since DALI dataset does not have ground-truth label
    annotations to that end."

  — [DALI arXiv 1906.10606](https://arxiv.org/abs/1906.10606)

### Inferences
- DALI fails both tests: unlicensed YouTube audio, and timing that is unmeasured, karaoke-derived and only
  globally aligned. It may serve as a coarse lyric and note-sequence prior, not as onset truth.

### Gaps
- Quantitative note-onset error for DALI v2: not found. A later contrastive-learning data-cleansing paper by
  the same group reportedly estimates annotation error rates, but it was not read.

## TONAS (flamenco a cappella)

### Takeaway
TONAS is restricted: access by Zenodo request plus an email describing the research. Its licence (quoted via
mirdata) is "internal non-commercial use only" with no redistribution or modification:
- 72 a cappella flamenco excerpts of about 30 s;
- manual note transcriptions;
- no timing precision reported.

### Cited Findings
- Zenodo 1290722, "TONAS: a dataset of flamenco a cappella sung melodies with corresponding manual
  transcriptions", v1.0, published 2013-03-06: access restricted; no licence id; no files listed.
  - 72 excerpts (16 Deblas, 36 Martinete 1, 20 Martinete 2), about 30 s each.
  - Transcriptions "generated by the COFLA team and Cristina López Gómez", described as "manual melodic
    transcriptions".
  - Users are asked to email the MTG describing their research (the address is on the
    [Zenodo record](https://zenodo.org/records/1290722)).

  — [Zenodo API 1290722](https://zenodo.org/api/records/1290722)
- mirdata `LICENSE_INFO`: "The TONAS dataset is offered free of charge for internal non-commercial use only.
  You can not redistribute it nor modify it." "Dataset by COFLA team. Copyright © 2012 COFLA project,
  Universidad de Sevilla." "Distribution rights granted to Music Technology Group, Universitat Pompeu Fabra.
  All Rights Reserved." DOWNLOAD_INFO: "Unfortunately, the TONAS dataset is not available to be shared openly.
  However, you can request access ..." — [mirdata tonas.py](https://raw.githubusercontent.com/mir-dataset-loaders/mirdata/master/mirdata/datasets/tonas.py)
  (**secondary**; the official UPF page returned HTTP 403)

### Inferences
- **Request needed.** TONAS needs an application, so write it up for the human.
- **Fit.** Flamenco melisma and the 2012-era recordings (some with background noise and clapping, per Zenodo)
  make it a poor fit for pop-chart vocal onsets.

### Gaps
- F0 hop size, transcription tool and any precision figure: not found on the pages read. The official page
  (upf.edu/web/mtg/tonas) returned 403.

## Molina et al. 2014 singing transcription evaluation dataset (38 melodies)

### Takeaway
The dataset is downloadable directly from the University of Málaga repository (82.66 MB) under CC BY-NC-ND
4.0:
- 38 a cappella melodies at 44.1 kHz/16-bit mono, from children and untrained adults;
- transcribed by algorithm, then corrected and cross-checked by two expert musicians until they agreed;
- the onset rule puts the onset at the vowel for l/m/n + vowel syllables;
- no timing precision reported.

### Cited Findings
- RIUMA record "Framework for automatic singing transcription: Database and Software", dated 2023-12-19.
  Rights: "Except where otherwised noted, this item's license is described as
  Attribution-NonCommercial-NoDerivatives 4.0 Internacional". Files: `ATIC_DataBase_Singing.zip` (82.66 MB)
  and `Readme.txt` (4.66 KB) — [RIUMA 10630/28486](https://riuma.uma.es/handle/10630/28486)
- The bundled MATLAB software is said to be GPL v3 (search snippet), and the ISMIR paper itself is CC BY 4.0;
  the dataset README is authoritative for the data terms (**unverified**, search summary of
  [RIUMA](https://riuma.uma.es/entities/publication/5256d1cf-45a9-42c9-bfae-3527d46a3cdb/full))
- Paper:
  - "38 melodies sung by adult and child untrained singers, recorded in mono with a sample rate of 44100Hz
    and a resolution of 16 bits";
  - 15–86 s each, 1154 s total;
  - 14 children's melodies (own recordings), 13 adult male and 11 adult female pop melodies from MTG-QBH.

  — [Molina et al., ISMIR 2014](https://archives.ismir.net/ismir2014/paper/000298.pdf)
- Annotation process: "First, we have transcribed the audio recordings with a baseline algorithm ..., and then
  all the transcription errors have been corrected by an expert musician with more than 10 years of music
  training. Then, a second expert musician (with 7 years of music training) checked all the annotations until
  both musicians agreed in their correctness." — [Molina et al., ISMIR 2014](https://archives.ismir.net/ismir2014/paper/000298.pdf)
- Onset rule: "The onsets are placed at the beginning of voiced segments and in each clear change of pitch or
  phoneme. In the case of 'l', 'm', 'n' voiced consonants + vowel (e.g. 'la'), the onset is not placed at the
  beginning of the consonant but at the beginning of the vowel." The paper's evaluation uses ±50 ms onset
  tolerance — [Molina et al., ISMIR 2014](https://archives.ismir.net/ismir2014/paper/000298.pdf)

### Inferences
- This is the only dataset found with an explicit written onset rule. The project could adopt it or contrast
  with it, since it chooses the vowel over the voiced consonant.
- The isolated a cappella audio allows sample-level re-timing.
- **ND licence.** "NoDerivatives" may restrict distributing derived material such as re-timed annotations or
  mixes into Tier B. Private internal use is probably fine, but the human should decide.
- **MTG-QBH terms.** The adult recordings come from MTG-QBH, whose own licence was not checked.

### Gaps
- The README's exact conditions of use: not read.
- The MTG-QBH licence: not checked.

## MIR-ST500, Cmedia, VOCANO, MusicYOLO/SSVD, NUS-48E (brief)

### Takeaway
- **MIR-ST500 and Cmedia** distribute note labels plus YouTube links. No licence was found for either.
  Under the project's rules their audio cannot be fetched.
- **VOCANO** is a transcription framework, not a dataset.
- **SSVD v2.0** (MusicYOLO) has a clearly stated onset rule but no licence or download instructions.
- **NUS-48E** has a CC BY 4.0 tag only on a 2026 Zenodo upload by an unnamed owner. Treat the licence as
  unverified.

### Cited Findings
- **MIR-ST500**:
  - 500 pop songs, about 30 h, 162,438 notes; the authors release "only the note transcription and the URLs
    to the audios on YouTube" — [york135 dataset page](https://york135.github.io/dataset) (via search summary);
  - the README states no licence and offers audio by email: "I have cached all the songs of the dataset. If
    you need a copy, please send an e-mail to me.";
  - the repo includes "Source code used to refine onset labels automatically", and labels were regenerated
    from MIDI.

  — [singing_transcription_ICASSP2021](https://github.com/york135/singing_transcription_ICASSP2021)
- **Cmedia**: 100 Chinese pop songs with note-level labels and YouTube links, used in MIREX 2020 —
  [Kum et al., arXiv 2203.13422](https://arxiv.org/pdf/2203.13422) (**secondary**; the MIREX 2020 wiki page
  failed with an expired TLS certificate)
- **VOCANO**: a note transcription framework for singing voice in polyphonic music; its demo uses CMedia; the
  repo shows a License heading whose terms were not retrieved —
  [VOCANO GitHub](https://github.com/B05901022/VOCANO) (via search summary)
- **SSVD v2.0** (used for MusicYOLO, ICASSP 2022):
  - 67 train-valid and 127 test sight-singing songs;
  - four annotators with sight-singing training, each file checked by the other three;
  - they "took the occurrence time of the second harmonic signal as the accurate onset time" on a
    high-time-resolution spectrogram in "audition software";
  - no licence or download instructions stated.

  — [SSVD-v2.0 GitHub](https://github.com/xk-wang/SSVD-v2.0)
- **NUS-48E** (Zenodo 19595152, published 2026-04-15): creators "None"; owner not named; licence id
  `cc-by-4.0`; open; `nus-smc-corpus_48.zip` 1,080,034,316 bytes; no description —
  [Zenodo API 19595152](https://zenodo.org/api/records/19595152). The corpus is 169 min of sung and spoken
  lyrics of 48 (20 unique) English songs by 12 non-professional singers, with manual phone-level annotations —
  [Duan et al. 2013, NUS-48E paper](https://smcnus.github.io/archive/pdf/2012-2013/2013_05-Pub-NUS-48E.pdf)
  (via search summary)

### Inferences
- **MIR-ST500 and Cmedia are excluded.** Their audio comes only from YouTube, or from the author by private
  email, neither of them a licensed source. MIR-ST500 onsets are also partly automatic.
- **NUS-48E.** The licence must be confirmed with NUS (Sound and Music Computing lab) before use: the Zenodo
  uploader is anonymous and the tag may not reflect the authors' terms. The human should handle it.
- **NUS-48E as material.** Isolated vocals with phone boundaries would serve the consonant-versus-vowel
  question, though a later paper reportedly found manually marked phone boundaries in singing unreliable
  because of short phones and coarticulation. That paper was seen only in a search summary; which paper it
  is was not pinned down.
- **SSVD's onset rule.** "Second harmonic appears" is a third operational definition, after Molina's vowel
  onset and MedleyDB/AIST's pitched-frame onset.

### Gaps
- Licences for MIR-ST500, Cmedia, VOCANO and SSVD: none found on the pages read.
- NUS-48E's original distribution terms (by request from NUS?): not found.
- NUS-48E's phone-boundary precision: no figure found.
