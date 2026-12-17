# Singing-voice-synthesis (SVS) and singing corpora with phoneme or note alignment: licence, access, timing annotations

Research date: 2026-12-10. Scope: corpora of isolated (a cappella or dry studio) singing whose
phoneme or note boundaries could serve as vocal onset truth for track V (target: 3 ms).

Method notes for the report writer:
- Paper text marked "(pdftotext)" was pulled from the PDF and quoted exactly. Web pages were
  read through a fetch tool that summarises. Its quotes are usually verbatim, but long licence
  texts were sometimes cut into excerpts. Where a licence is quoted, the URL is the official page
  unless marked otherwise.
- The official Opencpop host `wenet.org.cn` served an expired TLS certificate in this session.
  I did not bypass it; the same project pages on `wenet-e2e.github.io` were used instead.
- Nothing was downloaded except paper PDFs and web pages. No audio was fetched.

## 1. Mandarin SVS corpora (Opencpop, M4Singer, PopCS, OpenSinger, KiSing / ACE-Opencpop / ACE-KiSing)

### Takeaway
Opencpop and M4Singer have the best timing annotation of the Mandarin sets. Both were aligned
with Montreal Forced Aligner (MFA), then corrected by hand in Praat. Their note boundaries are tied
to syllable boundaries, so a Mandarin vowel onset is the initial-to-final phoneme boundary in the
TextGrid. Neither paper reports a boundary precision in ms. Opencpop needs a Google Form
application, and M4Singer needs acceptance of an indemnity agreement, so both are for the human.
PopCS is MFA-only (no manual correction). OpenSinger has no alignment. ACE-Opencpop and ACE-KiSing
are synthetic re-renderings, large (ACE-Opencpop is 43.6 GB).

### Cited Findings

#### Opencpop (Wang et al. 2022)
- Licence, verbatim from the official licence page: "The Opencpop dataset is available to download for non-commercial purposes under a CC BY-NC-ND 4.0 License." "The corpus copyright remains with the original owners of Opencpop Team." "If want to use it commercially, you are welcome to contact us by email" — [Opencpop licence page](https://wenet-e2e.github.io/opencpop/liscense/)
- Access is by application: "Please fill out the Google Form here" (https://forms.gle/LnsbLqE6GcExhT5U6). The applicant then follows the instructions in an email. If none arrives, the page gives an address to write to. The page says more than 1,500 people have applied — [Opencpop download page](https://wenet-e2e.github.io/opencpop/download/)
- 100 Mandarin pop songs by one female professional singer. 3,756 utterances, about 5.2 hours — [Opencpop GitHub](https://github.com/wenet-e2e/opencpop); [Opencpop home](https://wenet-e2e.github.io/opencpop/)
- Audio: "All the data were recorded in 44,100 Hz sampling rate with 24 bits per sample in wav format." The singer wore headphones with the accompaniment playing. The released audio is the vocal track alone (pdftotext) — [Opencpop paper, arXiv 2201.07429](https://arxiv.org/abs/2201.07429)
- Labels: "manually labeled information includes note pitch, note boundary, phoneme boundary, syllable boundary, word boundary, utterance boundary, and the indicator to indicate whether a note is a slur or not" (pdftotext) — [Opencpop paper](https://arxiv.org/abs/2201.07429)
- Annotation method (pdftotext), from the same paper:
  - MIDI: "Logic Pro ... was utilized to automatically create the preliminary musical score. Then this preliminary musical score was manually adjusted by professional annotators".
  - TextGrid: "a preliminary alignment between phonemes and the corresponding audio was obtained with Montreal Forced Aligner", and annotators then annotate "the final accurate phoneme boundaries in Praat".
  - Note boundaries: "the syllable boundaries can be easily obtained based on the phoneme boundary ... the pitch boundary achieved in the MIDI annotation process would be adjusted to align with the syllable boundary".
  - Checking: "In practice, the human doublecheck exists in every process."
  - Source: [Opencpop paper](https://arxiv.org/abs/2201.07429)
- No annotator count, inter-annotator agreement or boundary precision in ms is reported. The only quality figure is a synthesis MOS of 3.70 — [Opencpop paper](https://arxiv.org/abs/2201.07429)
- Utterances are segmented to at most 8 s (shortest 1.8 s). Test set: 5 songs, 206 utterances (pdftotext) — [Opencpop paper](https://arxiv.org/abs/2201.07429)

#### M4Singer (Zhang et al. 2022, NeurIPS Datasets and Benchmarks)
- Licence agreement, verbatim from `dataset_license.md`:
  - "We agree to the dataset license: CC BY-NC-SA 4.0 (NonCommercial!)."
  - "We accept full responsibility for our use of the dataset and shall defend and indemnify the authors of M4Singer, against any and all claims arising from our use of the dataset, including but not limited to our use of any copies of copyrighted audio files that we may create from the dataset."
  - "We hereby represent that we are fully authorized to enter into this agreement on behalf of my employer." "We will cite your paper if these codes or data have been used."
  - Source: [M4Singer dataset_license.md](https://raw.githubusercontent.com/M4Singer/M4Singer/master/dataset_license.md)
- Access: the README says "We provide link of Google Drive here for free use" and "if you are using M4Singer, it means that you have accepted the terms of license". The repo also lists an application form and `agreement.md` — [M4Singer GitHub](https://github.com/M4Singer/M4Singer)
- The paper describes a stricter route than the README. It says the data "is only stored on our private servers, and all applications as well as usage will be rigorously reviewed", and asks users to "get in touch with us beforehand" about the tasks they use it for (pdftotext) — [M4Singer paper](https://papers.neurips.cc/paper_files/paper/2022/file/2de60892dd329683ec21877a4e7c3091-Paper-Datasets_and_Benchmarks.pdf)
- Contents (pdftotext): 29.77 hours, 20 professional singers (10 male, 10 female, SATB), 700 Chinese pop songs, unaccompanied, recorded in a studio at "44,100 Hz sampling rate with 24 bits per sample". There are 20,942 utterances after segmentation — [M4Singer paper](https://papers.neurips.cc/paper_files/paper/2022/file/2de60892dd329683ec21877a4e7c3091-Paper-Datasets_and_Benchmarks.pdf)
- Alignment method (pdftotext), from the same paper:
  - Coarse: pypinyin, then "Montreal forced alignment (MFA) ... The results of coarse annotation are kept in the form of TextGrid".
  - Fine: "Annotators leverage Praat to make corrections ... the annotators correct the boundaries of words and phonemes by listening to the audio and observing the spectrogram, which constitutes the main effort of this step". Breath and silence are labelled.
  - Notes: F0 is averaged within the word boundaries to give rough notes. Then "Twenty annotators with professional musical literacy" refine them in "self-developed software".
  - Checking: "5 additional professionals ... check 25% of the labeled data".
  - No precision or agreement in ms.
  - Source: [M4Singer paper](https://papers.neurips.cc/paper_files/paper/2022/file/2de60892dd329683ec21877a4e7c3091-Paper-Datasets_and_Benchmarks.pdf)
- The paper's comparison table (pdftotext) gives these hours, singers and manual alignment / score flags for other corpora:

  | Corpus | Hours | Singers | Manual alignment | Score |
  |---|---|---|---|---|
  | NUS-48E | 1.91 | 12 | yes | no |
  | NHSS | 7 | 10 | yes | no |
  | JVS-MuSiC | 2.28 | 100 | no | no |
  | Tohoku Kiritan | 1 | 1 | yes | yes |
  | PopCS | 5.89 | 1 | no | no |
  | OpenSinger | 50 | 66 | no | no |
  | Opencpop | 5.25 | 1 | yes | yes |

  Source: [M4Singer paper](https://papers.neurips.cc/paper_files/paper/2022/file/2de60892dd329683ec21877a4e7c3091-Paper-Datasets_and_Benchmarks.pdf)

#### PopCS (DiffSinger; Liu et al. 2022)
- "PopCS contains 117 Chinese pop songs (total ∼5.89 hours with lyrics) collected from a qualified female vocalist". It is "recorded in a recording studio" and "sampled at 24kHz with 16-bit quantization". The re-released version has 1,651 pieces — [DiffSinger paper (ar5iv)](https://ar5iv.labs.arxiv.org/html/2105.02446)
- Alignment is automatic only. The authors "train a Montreal Forced Aligner tool (MFA)" on sentence pieces "to obtain the phoneme-level alignments". No manual correction is described — [DiffSinger paper (ar5iv)](https://ar5iv.labs.arxiv.org/html/2105.02446)
- Access: a Google Drive "Download link" in the DiffSinger docs. No licence, agreement or application is stated there or in the paper — [DiffSinger PopCS README](https://github.com/MoonInTheRiver/DiffSinger/blob/master/docs/README-SVS-popcs.md)

#### OpenSinger (Huang et al. 2021, Multi-Singer)
- "All users of the dataset must follow the CC BY-NC-SA LICENSE". The link points to the CC BY-NC-SA 2.0 legal code. "We provide a Google Drive share link for all the applicants. Please note that anyone who downloads this dataset will be deemed to agree to the dataset sharing license." — [Multi-Singer GitHub](https://github.com/Multi-Singer/Multi-Singer.github.io)
- About 50 hours from 66 singers, with no manual alignment and no score — [M4Singer paper, Table 1](https://papers.neurips.cc/paper_files/paper/2022/file/2de60892dd329683ec21877a4e7c3091-Paper-Datasets_and_Benchmarks.pdf)

#### KiSing, ACE-Opencpop, ACE-KiSing (Shi et al., Interspeech 2024)
- "Both ACE-Opencpop and ACE-KiSing are synthesized using ACE Studio with additional manual tuning" from the source corpora's scores. The tuning includes fine-tuning syllable durations — [ACE paper, arXiv 2401.17619v3](https://arxiv.org/html/2401.17619v3)
- ACE-Opencpop: about 130 h (128.9 h in the table), 30 singers. ACE-KiSing: 32.5 h, 34 singers (Section 2.1 says 33). Both are 48 kHz, mono, 16-bit, licensed "CC-BY-NC-4.0", and distributed through ESPnet-Muskits / Hugging Face — [ACE paper](https://arxiv.org/html/2401.17619v3)
- Original KiSing: 0.7 h, with a score. The table lists its licence as "CC-NC" — [ACE paper](https://arxiv.org/html/2401.17619v3)
- The Muskits paper describes KiSing as "a one-hour female Mandarin corpus with multiple styles" (from a search-result snippet) — [Muskits, arXiv 2205.04029](https://arxiv.org/pdf/2205.04029)
- ACE-Opencpop Hugging Face card:
  - Licence: "license: cc-by-nc-4.0".
  - Download size: 43,584,609,048 bytes (about 43.6 GB).
  - Fields: `phn_start_time`, `phn_end_time`, `note_start_times`, `note_end_times`, `note_midi`.
  - Source: [espnet/ace-opencpop-segments README](https://huggingface.co/datasets/espnet/ace-opencpop-segments/raw/main/README.md)

### Inferences
- For a vowel-onset truth, Opencpop and M4Singer are the most directly usable Mandarin sets. Their
  TextGrids hold separate initial (consonant) and final (vowel) phonemes, and their note
  boundaries sit on syllable boundaries. A note onset in these sets is therefore the consonant
  onset. The vowel onset is the next phoneme boundary.
- Both boundary sets are MFA output corrected by eye and ear in Praat. Speech forced alignment is
  usually tens of ms off before correction (NHSS measured 104 ms mean word deviation for automatic
  vs manual in singing, section 2). How close the corrected boundaries are to 3 ms is not
  documented. Expect a spread of several ms at best (section 4 gives the one measured figure, 8.7 ms).
- ACE-Opencpop and ACE-KiSing are synthetic, so their labels are the synthesiser's input timings.
  The acoustic vowel onset relative to those labels depends on ACE Studio, which is proprietary,
  and on the manual tuning. They are not an exact-timing reference unless the synthesiser's
  rendering offset is measured.
- PopCS (MFA only) and OpenSinger (no alignment) are not candidates for onset truth.

### Gaps
- Download sizes of Opencpop, M4Singer, PopCS and OpenSinger: not stated on the official pages read.
- Opencpop TextGrid tier layout and time resolution: not checked because the corpus is behind the form.
- The M4Singer application form and `agreement.md` text: not read; only `dataset_license.md` was.
  Whether the Drive link is still live is not tested.
- Original KiSing licence and download page: the official page
  (http://shijt.site/index.php/2021/05/16/kising-the-first-open-source-mandarin-singing-voice-synthesis-corpus/)
  failed with a TLS error. The licence is known only from the ACE paper's table ("CC-NC").

## 2. Multilingual, English and Korean corpora (CSD, GTSinger, NUS-48E, NHSS, SingStyle111, VocalSet, vocadito)

### Takeaway
CSD and vocadito are openly downloadable from Zenodo; GTSinger is open on Hugging Face but about
58 GB. The others are unclear or need the human:
- NUS-48E has no official route found, only an unofficial Zenodo mirror.
- NHSS is public, but its licence file was not seen.
- SingStyle111's download page is gone.

For English, the corpora with manual phone or phoneme boundaries are NUS-48E (three annotators,
Audacity), GTSinger English (13.1 h, MFA then Praat) and SingStyle111 (MFA then Praat or
Audacity). NHSS has manual word boundaries and is the only corpus with a measured inter-annotator
deviation: 8.70 ms for singing word boundaries. CSD has note onsets "fine-tuned along with the
corresponding syllable" but no phoneme timing at all.

### Cited Findings

#### Children's Song Dataset (CSD; Choi et al. 2020)
- Licence, verbatim: "CSD is released under Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International (CC BY-NC-SA 4.0)." It is "provided primarily for research purposes". Access is open — [Zenodo CSD v1.1](https://zenodo.org/records/4916302)
- Versions: v1.1 (DOI 10.5281/zenodo.4916302) changes only "Fix audio and midi alignment for kr039a and kr039b". CSD.zip is 1.9 GB (md5 74d121dd8706fded26a15526a379f7a2) — [Zenodo CSD v1.1](https://zenodo.org/records/4916302); [Zenodo CSD v1.0](https://zenodo.org/records/4785016)
- Contents: 50 Korean and 50 English children's songs by one Korean female professional pop singer. Each song is in two keys, giving 200 recordings, at "44.1kHz 16bit wav" — [Zenodo CSD v1.0](https://zenodo.org/records/4785016)
- Total duration 4.86 h (secondary source: the SingStyle111 paper's comparison table) — [SingStyle111 paper](https://archives.ismir.net/ismir2023/paper/000091.pdf)
- Recording (pdftotext): "she sang along with the background music tracks", in a "plain" style, in a soundproof room. "We recorded three to four takes for each song and combined the best parts into a single audio track." — [CSD ISMIR 2020 LBD](https://program.ismir2020.net/static/lbd/ISMIR2020-LBD-435-abstract.pdf)
- Note timing (pdftotext), from the same paper:
  - "Each note contains onset and offset times which were manually fine-tuned along with the corresponding syllable."
  - "We assumed one syllable matches with one MIDI note".
  - "A piano sound is used as a reference tone for the annotated MIDI to ensure the alignment with vocal".
  - "The end of syllable is treated as the offset of a note".
  - "The breathing sound during short pauses is not treated as note onset or offset".
  - "The rising pitch at the beginning of a note is included within a single note".
  - Source: [CSD LBD](https://program.ismir2020.net/static/lbd/ISMIR2020-LBD-435-abstract.pdf)
- No phoneme timing (pdftotext): "We did not include other information such as phonetic alignment because the onset and offset of MIDI notes can be used for syllable timings." Phonemes are given as untimed IPA-based text — [CSD LBD](https://program.ismir2020.net/static/lbd/ISMIR2020-LBD-435-abstract.pdf); [Zenodo CSD](https://zenodo.org/records/4785016)
- Neither the LBD paper nor Zenodo says whether an onset is at the consonant or the vowel. No tool, annotator count or precision is given — [CSD LBD](https://program.ismir2020.net/static/lbd/ISMIR2020-LBD-435-abstract.pdf)
- A third party re-annotated 50 CSD songs for note transcription (pdftotext): "Since the original note annotations of CSD was targeted for singing voice synthesis, we found it needs some refinement for the note transcription task. Thus, we re-annotated 50 songs of CSD ... following the rule suggested by [3] [ISMIR2014 dataset]". The labels are at https://github.com/seyong92/CSD_reannotation — [Yong et al., arXiv 2304.05917](https://arxiv.org/pdf/2304.05917)

#### GTSinger (Zhang et al. 2024, NeurIPS Datasets and Benchmarks)
- Licence: the repo's `dataset_license.md` is CC BY-NC-SA 4.0, quoting the CC deed ("NonCommercial — You may not use the material for commercial purposes."). The README says "if you are using GTSinger, it means that you have accepted the terms of license" — [GTSinger dataset_license.md](https://huggingface.co/datasets/GTSinger/GTSinger/raw/main/dataset_license.md); [GTSinger README](https://huggingface.co/datasets/GTSinger/GTSinger/raw/main/README.md)
- Access: Hugging Face, not gated (`"gated": false`). `usedStorage` is 58,400,414,166 bytes (about 58.4 GB) — [HF API](https://huggingface.co/api/datasets/GTSinger/GTSinger?expand[]=usedStorage&expand[]=cardData&expand[]=gated)
- The paper gives the dataset URL as huggingface.co/datasets/AaronZ345/GTSinger, a different repo name from the `GTSinger/GTSinger` organisation repo read here — [GTSinger paper](https://arxiv.org/html/2409.13832)
- Contents: 80.59 h of singing plus 16.16 h of paired speech, from 20 professional singers in nine languages (Chinese, English, Japanese, Korean, Russian, Spanish, French, German, Italian). Recorded in a studio with accompaniment on headphones, "at a 48kHz sampling rate with 24 bits in WAV format" — [GTSinger paper](https://arxiv.org/html/2409.13832)
- English share: 13.13 h from 3 singers. This is the fetch tool's sum of Table 2 columns; check it against the table before relying on it — [GTSinger paper v8](https://arxiv.org/html/2409.13832v8)
- Alignment, from the same paper:
  - "We initially use the Montreal Forced Aligner (MFA) for a coarse alignment". Annotators with music backgrounds then corrected word and phoneme boundaries in Praat, listening to the audio and looking at mel-spectrograms.
  - A language-proficient music expert "randomly inspect[s] 25% of the annotations".
  - Notes: RMVPE F0, then ROSVOT, then expert adjustment to "regular realistic music score rules".
  - Formats: TextGrid alignments, MusicXML scores.
  - No annotator count, agreement or ms precision is reported.
  - Source: [GTSinger paper](https://arxiv.org/html/2409.13832); [v8](https://arxiv.org/html/2409.13832v8)
- The README update says processed data was released for Chinese, English, Spanish, German and Russian — [GTSinger README](https://huggingface.co/datasets/GTSinger/GTSinger/raw/main/README.md)

#### NUS-48E (NUS Sung and Spoken Lyrics Corpus; Duan et al. 2013)
- Contents (pdftotext): "a 169-min collection of audio recordings of the sung and spoken lyrics of 48 (20 unique) English songs by 12 subjects". It has phone-level duration annotations for all sung recordings, "comprising 25,474 phone instances". The 12 subjects are 6 male and 6 female — [NUS-48E paper](https://smcnus.comp.nus.edu.sg/archive/pdf/2012-2013/2013_05-Pub-NUS-48E.pdf)
- Recording (pdftotext): Audio-Technica 4050 with pop filter, "16-bit and 44.1kHz using Pro Tools 9, which also generated a metronome with downbeat accent to set the tempi". Subjects were "recorded a cappella" with only the metronome in their headphones — [NUS-48E paper](https://smcnus.comp.nus.edu.sg/archive/pdf/2012-2013/2013_05-Pub-NUS-48E.pdf)
- Annotation (pdftotext): 39-phoneme CMU set. "Three annotators used Audacity to create a label track for each audio file". "Phones were labeled not according to their dictionary pronunciation ... but as they had been uttered." `sil` and `sp` labels are used. "Labels of one annotator were checked by another to ensure inter-rater consistency." Spoken-lyric labels are GMM-HMM forced alignment, not manual — [NUS-48E paper](https://smcnus.comp.nus.edu.sg/archive/pdf/2012-2013/2013_05-Pub-NUS-48E.pdf)
- No licence or download route appears in the paper — [NUS-48E paper](https://smcnus.comp.nus.edu.sg/archive/pdf/2012-2013/2013_05-Pub-NUS-48E.pdf)
- An unofficial Zenodo record "NUS-48E" (published 2026-04-15) has creator "None", licence "Creative Commons Attribution 4.0 International", and one file `nus-smc-corpus_48.zip` of 1.1 GB. It makes no statement of source or permission, so its licence is UNVERIFIED as the rights holder's — [Zenodo 19595152](https://zenodo.org/records/19595152)
- A later paper cautions that NUS-48E phone boundaries may be unreliable because phones are short and coarticulation in singing is strong (from a search-result snippet; not read in full) — [arXiv 2106.10977](https://arxiv.org/pdf/2106.10977)

#### NHSS (NUS-HLT Speak-Sing; Sharma et al. 2021)
- Official page: "We release this database to the public for research activities." It describes 10 singers (5 male, 5 female) singing and reading 10 songs each, 100 songs in all, about 7 hours, with "manually prepared utterance-level and word-level annotations". No licence text is shown on the page — [NHSS page](https://hltnus.github.io/NHSSDatabase)
- Recording: Neumann U87 and RME Fireface UC, "48kHz sampling rate and 16 bits per sample", backing track on headphones. About 4.75 h sung and 2.25 h spoken — [NHSS paper (ar5iv)](https://ar5iv.labs.arxiv.org/html/2012.00337)
- Annotation, from the same paper:
  - MFA with LibriSpeech models, adapted to singing on DAMP.
  - Team 1 (2 annotators) corrected words in Praat.
  - Team 2 (2 annotators) each corrected all 100 songs. The more reliable annotator's boundaries were kept.
  - Source: [NHSS paper](https://ar5iv.labs.arxiv.org/html/2012.00337)
- Measured agreement, mean deviation:

  | Comparison | Word boundaries (singing / speech) | Utterance boundaries (singing / speech) |
  |---|---|---|
  | Inter-annotator | 8.70 / 5.70 ms | 46.08 / 29.00 ms |
  | Automatic vs manual | 103.90 / 25.30 ms | 185.30 / 87.80 ms |

  Source: [NHSS paper](https://ar5iv.labs.arxiv.org/html/2012.00337)
- The package includes a Licence file, whose terms were not visible — [NHSS paper](https://ar5iv.labs.arxiv.org/html/2012.00337)

#### SingStyle111 (Dai et al., ISMIR 2023)
- Contents (pdftotext): 111 songs, 8 professional singers, 12.8 h, in English, Chinese and Italian. Recorded in professional studios as dry mono vocals at "44,100 Hz sampling rate with 24 bits per sample". Singers usually wore headphones — [SingStyle111 paper](https://archives.ismir.net/ismir2023/paper/000091.pdf)
- Alignment (pdftotext):
  - "we obtain an approximate phoneme alignment with audio using the Montreal Forced Aligner ... Finally, we (1) use Praat software, or (2) convert the TextGrid into txt files and input them to Audacity for further manual adjustment of phoneme text and boundaries".
  - Performance MIDI: "We manually input performance MIDI files that strictly align to singing audio using MIDI piano, including multiple rounds of correction", then "automatically align MIDI notes with phonemes".
  - No precision figures.
  - Source: [SingStyle111 paper](https://archives.ismir.net/ismir2023/paper/000091.pdf)
- Access (pdftotext): "We make the dataset freely available for research purposes. Examples and download information can be found at https://shuqid.net/singstyle111". The CC BY 4.0 notice in the paper covers the paper, not explicitly the dataset — [SingStyle111 paper](https://archives.ismir.net/ismir2023/paper/000091.pdf)
- On 2026-12-10, https://shuqid.net/singstyle111 showed only site navigation and "@ Shuqi Dai 2024 | All Rights Reserved", with no dataset licence or download. https://dsqvival.github.io/singstyle111 returned 404 — [shuqid.net](https://shuqid.net/singstyle111)

#### VocalSet (Wilkins et al. 2018)
- Licence: "Creative Commons Attribution 4.0 International". v1.2, 8.1 GB. 20 singers (9 male, 11 female), "10.1 hours of monophonic recorded audio" of techniques on five vowels. Annotations are file-level only (voice type, technique, vocalise sheet music), with no timing alignment — [Zenodo VocalSet](https://zenodo.org/records/1442513)

#### vocadito (Bittner et al. 2021)
- Licence: "Creative Commons Attribution 4.0 International". 58.5 MB. "40 short excerpts of solo, monophonic singing" in 7 languages — [Zenodo vocadito](https://zenodo.org/records/5578807)
- Annotation, from the paper:
  - Notes were made in Tony (automatic estimate, then manual correction) by two experienced musicians, each annotating all 40 tracks independently.
  - Inter-annotator note F = 0.64, and Fno (offsets ignored) = 0.74. The paper does not state the onset tolerance in ms.
  - Audio is volunteer recordings, often on phones or computers, converted to 44.1 kHz, 16-bit, mono.
  - Source: [vocadito paper (ar5iv)](https://ar5iv.labs.arxiv.org/html/2110.05580)

### Inferences
- English corpora with manual phone or phoneme boundaries are NUS-48E, GTSinger (English portion)
  and SingStyle111 (English portion). Only NUS-48E has an official, if dated, description of a
  multi-annotator check, and only NHSS has a measured agreement number.
- NHSS's 8.70 ms mean inter-annotator deviation for sung word boundaries is the one direct
  measurement of how precise manual singing boundaries are. It is roughly three times the 3 ms
  target. Manual SVS phoneme boundaries are therefore unlikely to be 3 ms truth on their own. They
  are better treated as a reference with a known spread, or as a second rater.
- Several corpora were sung to a timing reference that was not released: CSD (backing track),
  NUS-48E (Pro Tools metronome), NHSS (backing track), GTSinger (accompaniment), PJS (MIDI guide
  melody, section 3). If a backing track or session tempo could be obtained, it would give an
  independent timing reference. It would only measure the singer's deviation from the beat, not
  the onset.
- vocadito's note F (with offsets) of 0.64 shows how much two expert note annotations disagree even
  on short clips. Its default mir_eval tolerances are presumably 50 ms onsets, which is not stated
  in the paper.
- GTSinger, at 58.4 GB in all, exceeds the 5 GB approval threshold. A per-language subset (English
  only) might not. That subset's size is not known.

### Gaps
- NUS-48E official licence and download route: none found. The paper gives no URL, and the only
  download is an anonymous Zenodo mirror whose CC BY 4.0 claim cannot be tied to NUS.
- NHSS licence terms: in a Licence file inside the package, not seen. The download procedure is not
  shown on the page as fetched.
- CSD onset placement (consonant or vowel) is not stated. The re-annotation's rule is "the rule
  suggested by" the ISMIR2014 dataset paper, not read here. The re-annotation repo's licence was
  not checked.
- GTSinger English subset size in GB; whether the official repo is `GTSinger/GTSinger` or
  `AaronZ345/GTSinger`.
- SingStyle111: current availability and licence unknown.
- Korean: apart from CSD (Korean half) and GTSinger (Korean, 8.28 h, 3 singers per the fetch
  tool's sum), I found no openly licensed Korean singing corpus with phoneme alignment. AI-Hub
  Korean corpora were not checked.

## 3. Japanese corpora (Tohoku Kiritan, JVS-MuSiC, PJS, Namine Ritsu, Ofuton P, Oniku Kurumi, other ESPnet recipes)

### Takeaway
The Japanese databases are small (under 1 h each, apart from JVS-MuSiC's many singers). They ship
phoneme labels made by hobbyist or lab annotators, with little or no stated method. Their terms
fall into two groups:
- Bespoke Japanese contracts: Kiritan requires a Twitter login and has a destroy-after-use clause;
  Ofuton P and Oniku Kurumi are accepted on download and forbid redistribution of the audio.
- Open licences: PJS (all data) and JVS-MuSiC's tags are CC BY-SA 4.0.

Ofuton P and Oniku Kurumi audio is pitch-corrected. JVS-MuSiC has no alignment.

### Cited Findings

#### Tohoku Kiritan singing database (Ogawa & Morise 2021)
- Terms (利用の取り決め), verbatim:
  - Non-commercial licence: "乙および丙は甲に対し、本取り決めの定めに従い、本サイトでダウンロード可能である東北きりたん歌唱データベース（以下、本件音声データという）の利用を非商用で許諾します。"
  - Permitted use: "「著作物に表現された思想又は感情の享受を目的としない利用」であれば可能です。"
  - "観賞用としてダウンロードするのはＮＧとなります。"
  - "本件音声データ再頒布は行わないこと。"
  - Credit: "『©SSS』を表示するものとします。"
  - "本契約終了後、甲は本件音声データを破棄することを約束する。"
  - Download needs "twitterアカウントでのログイン".
  - Source: [Kiritan DB page](https://zunko.jp/kiridev/login.php)
- Contents: 50 songs, about 57 minutes, recorded a cappella in a studio. "After recording, we labeled the phoneme boundaries and converted the songs into the MusicXML format" — [Ogawa & Morise, AST 42(3) 2021](https://www.jstage.jst.go.jp/article/ast/42/3/42_E2074/_article/-char/en); [Kiritan DB page](https://zunko.jp/kiridev/login.php)
- Labels repo: `mono_label` (phoneme boundaries), `midi_label` and MusicXML. MIDI "Melodyneで自動採譜した後に手動で調整" (auto-transcribed with Melodyne, then adjusted by hand). The repo has a dated correction log and warns that some songs' MIDI may be offset. Use is limited to "改正著作権法30条の4に定められた範囲" (Article 30-4 of the Japanese Copyright Act). The method behind the phoneme labels is not stated — [mmorise/kiritan_singing](https://github.com/mmorise/kiritan_singing)

#### JVS-MuSiC (Tamaru et al. 2020)
- Terms:
  - "The tags are licensed with CC BY-SA 4.0."
  - The audio and Melodyne projects may be used for academic research, non-commercial research (including within companies) and personal use.
  - Redistribution is not allowed, apart from posting about 3 files.
  - Commercial use needs contact.
  - Source: [JVS-MuSiC page](https://sites.google.com/site/shinnosuketakamichi/research-topics/jvs_music)
- 100 singers, two children's songs each. Google Drive zip of 0.6 GB. The public release is 24 kHz, with 48 kHz/24-bit offered for commercial use. No phoneme or note alignment is listed, only tags and Melodyne project files — [JVS-MuSiC page](https://sites.google.com/site/shinnosuketakamichi/research-topics/jvs_music)

#### PJS (Koguchi & Takamichi 2020)
- "All the data in the corpus is licensed with CC BY-SA 4.0." v1.1 is a Google Drive zip of about 0.26 GB at 48 kHz. It contains 100 songs, 100 speech utterances, MIDI, MusicXML and phoneme labels. The page mentions a third-party manual relabel on GitHub, but not how the original labels were made — [PJS page](https://sites.google.com/site/shinnosuketakamichi/research-topics/pjs_corpus)
- Recording (pdftotext): one male singer, who also composed the melodies. "While listening to the guide melody generated from the MIDI file, he recorded his singing voice so that his pitch and tempo would be as in sync with the guide as possible". Lewitt LCT 441 FLEX in a treated room (not anechoic), "48 kHz-sampled, 24 bit-encoded RIFF WAV". 27.20 min of singing — [PJS paper, arXiv 2006.02959](https://arxiv.org/pdf/2006.02959)

#### Namine Ritsu (Canon)
- The VOICEBANKS page lists a "歌声データベース" with "研究用途等にどうぞ。" ("for research use and the like") and a Google Drive folder (https://drive.google.com/drive/folders/1XA2cm3UyRpAk_BJb1LTytOWrhjsZKbSN). The contents are not described on the page — [canon-voice.com voicebanks](https://www.canon-voice.com/voicebanks/)
- The site terms say "その他の配布物の中に規約が同梱されている場合、そちらが優先されます（歌声データベース等）" (terms bundled with the singing database take precedence). The general terms allow commercial use and redistribution of voicebanks — [canon-voice.com terms](https://www.canon-voice.com/terms/)

#### Ofuton P utagoe DB
- Terms, verbatim:
  - "以上の規約に同意頂ける方のみダウンロードしてください。"
  - "乙は本データベースをダウンロードした時点で本規約のすべての条項に同意したとみなされ、法的に拘束されます。"
  - Redistribution of the database is prohibited, except label, MIDI and MusicXML files.
  - Download is a Dropbox zip.
  - Source: [Ofuton P DB](https://sites.google.com/view/oftn-utagoedb/)
- Contents: one male voice, 46 songs (57 audio files), mainly children's songs near 100 BPM. "音源は96kHz、24bitになっていますが" (some tracks converted from 44.1 kHz). "音素ラベルの時間表記は 100ns×(表記時刻) です。" (label times are in 100 ns units). About 46 min 30 s of phonemes excluding pau/br/cl. "音声は、全てピッチ補正済かつノイズ除去済です。" (all audio is pitch-corrected and noise-removed) — [Ofuton P DB](https://sites.google.com/view/oftn-utagoedb/)

#### Oniku Kurumi utagoe DB
- Terms:
  - "ダウンロードした時点で利用規約に同意したものとします。"
  - Redistribution is prohibited, apart from labels, MIDI and MusicXML.
  - Credit is required.
  - Commercial use of outputs needs prior enquiry.
  - Download is Google Drive (latest 2023-10-02).
  - Source: [Oniku Kurumi DB](https://onikuru.info/db-download/)
- Contents: wav, MIDI, MusicXML and label files. Labels were by ATSUYA, 塩分 and 心汰 with CrazY's `oto2lab` tool. Pitch correction and noise removal were by ちていこ — [Oniku Kurumi DB](https://onikuru.info/db-download/)

#### Other Japanese SVS recipes in ESPnet
- ESPnet's recipe table lists these SVS corpora: ameboshi, itako, jsut_song, nit_song070, ofuton_p_utagoe_db, oniku_kurumi_utagoe_db and pjs (Japanese); acesinger, kising, m4singer and opencpop (Mandarin); gtsinger (9 languages). There is no licence column — [ESPnet egs2 README](https://github.com/espnet/espnet/blob/master/egs2/README.md)

### Inferences
- The Japanese DBs' phoneme labels come from hobbyist UTAU/ENUNU tooling (oto2lab) or
  undocumented lab procedures. They are made for synthesis, not measurement.
- Pitch correction (Ofuton P, Oniku Kurumi) can shift or smear onsets if the editor also moved
  timing. That is unknown here, so these two are weaker truth candidates than unprocessed
  recordings.
- PJS is the cleanest licence in this group (CC BY-SA 4.0, direct download, 0.26 GB, 48 kHz). It
  is small, one amateur male singer, sung to a MIDI guide. Its labels' provenance is undocumented.
- Kiritan's agreement is a contract with a data-destruction clause and a social-media login. It
  is for the human.

### Gaps
- Sample rates of Kiritan and Namine Ritsu: not stated on the pages read.
- How the Kiritan and PJS phoneme labels were made (manual or HMM): not stated.
- Namine Ritsu DB contents and bundled terms: not seen.
- Terms of JSUT-song, nit_song070, itako and ameboshi: not checked.

## 4. Singing sets with explicit onset conventions or measured annotation agreement

### Takeaway
Only a handful of singing datasets state an onset rule or measure agreement:
- N20EMv2 puts note onsets at the vowel start.
- The Jingju a cappella set has manual syllable and phoneme onsets in Praat, open on Zenodo
  (CC BY-NC 4.0 for the TextGrids).
- NHSS measured 8.70 ms word-boundary inter-annotator deviation.
- vocadito has two independent note annotations per clip.

No SVS or singing corpus I found reports an annotation precision at or below 3 ms.

### Cited Findings
- Jingju a cappella singing dataset part 1 (Gong, Caro Repetto, Yang):
  - Licence: "Textgrid annotations are licensed under Creative Commons Attribution-NonCommercial 4.0 International License". The WAV files from C4DM (Queen Mary) follow a separate licence at isophonics.org.
  - 1.6 GB, open. Onset and offset boundaries at line, syllable and phoneme level, in pinyin and X-SAMPA, as Praat TextGrid and .txt.
  - Source: [Zenodo 1244720](https://zenodo.org/records/1244720)
- In the phoneme segmentation paper on this data, labels were "manually annotated in Praat" by "two Mandarin native speakers and a jingju musicologist". The onset detection evaluation uses "a tolerance of τ=25ms". No agreement figure is given. The dataset DOI cited there is 10.5281/zenodo.1185123 — [Gong et al., arXiv 1806.01665 (ar5iv)](https://ar5iv.labs.arxiv.org/html/1806.01665)
- The GitHub repo for the annotations lists CC BY-NC-SA 4.0, which conflicts with Zenodo's CC BY-NC 4.0 (from a search-result summary) — [MTG/jingjuPhonemeAnnotation](https://www.github.com/MTG/jingjuPhonemeAnnotation)
- N20EMv2 (audio-visual singing transcription) annotation rule (pdftotext):
  - "The onset time of each note is marked as the start of the vowel in each syllable. If a syllable begins with a non-vowel sonorant, the annotators deliberately determine when the vowel is pronounced as onset. For instance, if the lyrics of a note is 'last' [la:st], the onset is placed at the beginning of 'a' [a:] instead of 'l' [l]."
  - Two experts annotated, then "scrutinize each other's labeling results to reach final agreements".
  - Source: [Gu et al., arXiv 2304.12082](https://arxiv.org/pdf/2304.12082)
- NHSS inter-annotator word-boundary deviation, singing 8.70 ms and speech 5.70 ms (mean) — [NHSS paper](https://ar5iv.labs.arxiv.org/html/2012.00337)
- vocadito: two independent note annotations per excerpt, F 0.64 and Fno 0.74 between annotators — [vocadito paper](https://ar5iv.labs.arxiv.org/html/2110.05580)

### Inferences
- Onset conventions differ between corpora:
  - Opencpop and M4Singer: note onset = syllable (consonant) onset, with a vowel boundary available.
  - N20EMv2: note onset = vowel onset.
  - CSD: syllable onset, unspecified further.
  - GTSinger: F0/ROSVOT notes adjusted by experts.

  Any truth set built from these must declare which event it times. Mixing them would add a
  systematic consonant-duration bias, typically tens of ms for stops and fricatives.
- A 3 ms truth is beyond what the documented manual annotation processes demonstrate. The
  realistic use of these corpora is one of:
  - a large set with an independent, roughly ±5 to 10 ms reference;
  - inter-annotator spread measured locally, by relabelling a subset twice;
  - a physical reference, as in section 5.

### Gaps
- N20EMv2 availability and licence: not found in the text extracted.
- Jingju 2017 set (Zenodo 844909, 120 arias, syllable onsets) and part 3: licences not checked.
- No phoneme-level inter-annotator agreement in ms was found for any singing corpus. The NHSS
  figure is word-level.

## 5. Singing datasets with electroglottograph (EGG) or larynx-microphone channels

### Takeaway
I found no open singing corpus with a true EGG channel and phoneme or note alignment. The nearest
openly licensed sets use larynx (contact) microphones, not EGG:
- Dagstuhl ChoirSet: CC BY-NC-SA 4.0, 5.1 GB, larynx + headset + dynamic microphones per singer,
  manual beats.
- LM-SSD: CC BY 4.0, over 3.5 h, larynx mic + close mic, no onset labels.

The SPECOM 2019 "Singing Voice Database" pairs air-mic and neck contact-mic recordings with partial
phoneme labels, but its availability was not verified. Speech EGG corpora exist but are not singing.

### Cited Findings
- Dagstuhl ChoirSet:
  - Licence: "Creative Commons Attribution Non Commercial Share Alike 4.0 International". `DagstuhlChoirSet.zip` is 5.1 GB, open, DOI 10.5281/zenodo.3897182; a newer version exists — [Zenodo DCS](https://zenodo.org/records/3897182)
  - Microphones: each singer recorded with larynx (LRX), headset (HSM) and dynamic (DYN) close-up mics plus a room stereo mic. The models named are Albrecht AE 38 S2a, DPA 4066F and Sennheiser MD421 II.
  - Audio is "monophonic WAV files with a sampling rate of 22050 Hz".
  - Beats were tapped in Sonic Visualiser by one annotator and refined by a second.
  - Manual F0 (in Tony, on the LRX signals) exists only for two quartet recordings.
  - CPDL MIDI scores were aligned by DTW anchored on the beats. No note-onset precision is reported.
  - Source: [Rosenzweig et al., TISMIR 2020](https://transactions.ismir.net/articles/10.5334/tismir.48)
- LM-SSD:
  - Licence: "Creative Commons Attribution 4.0 International (CC BY 4.0)". Some songs are covers, which may need a separate composition licence.
  - Over 3.5 h (the song table sums to about 4.2 h). Four amateur singers with guitar. Larynx microphone and clean close-up microphone signals. 348 files on Zenodo.
  - No onset or alignment annotation is mentioned.
  - Source: [AudioLabs LM-SSD page](https://audiolabs-erlangen.de/resources/MIR/LM-SVR); [Schwär et al., TISMIR 2024 PDF](https://www.audiolabs-erlangen.com/content/05_fau/assistant/00_schwaer/01_publications/2024_SchwaerKFRSM_LarynxMicSVR_TISMIR.pdf)
- Tsirulnik & Dubnov, "Singing Voice Database", SPECOM 2019 (LNCS 11658). All of the following is from search-result snippets and is UNVERIFIED:
  - Professional singers in plain singing and nine expressions.
  - Two simultaneous channels, an air microphone and "a contact microphone ... on the neck near the glottis".
  - "Part of the database is annotated on the phoneme and pitch level".
  - Hosting was at liliyatsirulnik.wixsite.com/svdb (not checked).
  - Source: [researchr entry](https://researchr.org/publication/TsirulnikD19); [DOI 10.1007/978-3-030-26061-3_51](https://unpaywall.org/10.1007%2F978-3-030-26061-3_51)
- Speech EGG corpora, all from search-result snippets and not checked:
  - Aku-EGG (Finnish speech + EGG) is restricted to academic users (ACA licence) — [Kielipankki aku-egg](https://www.kielipankki.fi/corpora/aku-egg/)
  - A York-catalogued OSF set has simultaneous EGG (Glottal Enterprises EG2-PCX2), unfiltered audio and intraoral pressure from 14 subjects, under CC BY 4.0. It targets voicing, not singing — [Yorvoice catalogue](https://catalogue.yorvoice.york.ac.uk/catalogue/CUQIW2IP)
- A 2026 JSLHR study used paired audio + EGG recordings of sung syllables. Its test set came from a "Multiple Modality Singing Voice Database" (Y. Liu et al., 2025; 240 samples, 11 singers). Public availability is not established (search-result snippet) — [JSLHR 2026](https://pubs.asha.org/doi/10.1044/2026_JSLHR-25-01016)

### Inferences
- A larynx or contact microphone signal is nearly free of acoustic propagation delay and of
  crosstalk. Voicing onset can be found on it by thresholding with sub-ms resolution, so it could
  serve as a physical voicing-onset reference against the air microphone. This would need an
  offline check that the two channels were sample-synchronous, which the papers imply for
  multitrack recordings but which was not verified.
- Voicing onset is not the same event as the perceived vowel onset. Voiced consonants (m, n, l, w)
  start voicing before the vowel, and breathy onsets precede contact. A larynx channel therefore
  gives voicing truth, not vowel truth.
- Dagstuhl ChoirSet is choral (SATB parts recorded together), and at 5.1 GB it is just over the
  approval threshold. LM-SSD has guitar bleed on the close mic but not on the larynx mic.

### Gaps
- No open singing corpus with true EGG plus phoneme or note annotation was found.
- Availability and licence of the Tsirulnik & Dubnov database and of the Multiple Modality Singing
  Voice Database: not verified.
- Whether Dagstuhl ChoirSet's newer Zenodo version changed the licence or contents: not checked.

## 6. Summary: candidates for vowel-onset truth, and what the human must do

### Takeaway
Small, openly licensed sets that can be downloaded directly: CSD (1.9 GB, note onsets only), PJS
(0.26 GB), vocadito (58.5 MB), Jingju part 1 (1.6 GB) and LM-SSD (larynx mic). The best phoneme
alignment is in Opencpop (Google Form application) and M4Singer (indemnity agreement); those
routes are for the human. GTSinger (58.4 GB), ACE-Opencpop (43.6 GB), VocalSet (8.1 GB) and
Dagstuhl ChoirSet (5.1 GB) exceed the 5 GB threshold. No documented annotation reaches 3 ms.
The one measured figure, NHSS, is 8.70 ms mean word-boundary inter-annotator deviation.

### Cited Findings

| Dataset | Licence (official wording) | Access | Size | Lang. | Singers | Hours | SR | Timing labels | Method | Reported precision | Source |
|---|---|---|---|---|---|---|---|---|---|---|---|
| CSD | CC BY-NC-SA 4.0 | Zenodo, open | 1.9 GB | ko, en | 1 F | 4.86 (secondary) | 44.1 kHz/16 | MIDI note on/off; untimed phonemes | manual fine-tuning with piano reference | none | [Zenodo](https://zenodo.org/records/4916302), [LBD](https://program.ismir2020.net/static/lbd/ISMIR2020-LBD-435-abstract.pdf) |
| Opencpop | CC BY-NC-ND 4.0 | Google Form, then email | ? | zh | 1 F | 5.2 | 44.1 kHz/24 | phoneme, syllable, note, slur | Logic Pro MIDI + MFA, Praat manual, double-check | none | [licence](https://wenet-e2e.github.io/opencpop/liscense/), [paper](https://arxiv.org/abs/2201.07429) |
| M4Singer | CC BY-NC-SA 4.0 + indemnity | Drive link after licence acceptance (paper: reviewed application) | ? | zh | 20 | 29.77 | 44.1 kHz/24 | phoneme, word, note | MFA + Praat; 20 score annotators; 25% checked by 5 | none | [licence](https://raw.githubusercontent.com/M4Singer/M4Singer/master/dataset_license.md), [paper](https://papers.neurips.cc/paper_files/paper/2022/file/2de60892dd329683ec21877a4e7c3091-Paper-Datasets_and_Benchmarks.pdf) |
| GTSinger | CC BY-NC-SA 4.0 | HF, not gated | 58.4 GB repo | 9 langs (en 13.13 h) | 20 | 80.59 | 48 kHz/24 | phoneme, word (TextGrid), MusicXML | MFA + Praat; 25% inspected | none | [HF](https://huggingface.co/api/datasets/GTSinger/GTSinger?expand[]=usedStorage&expand[]=cardData&expand[]=gated), [paper](https://arxiv.org/html/2409.13832) |
| PopCS | not stated | Drive link | ? | zh | 1 F | 5.89 | 24 kHz/16 | phoneme | MFA only | none | [paper](https://ar5iv.labs.arxiv.org/html/2105.02446) |
| OpenSinger | CC BY-NC-SA | Drive link for applicants | ? | zh | 66 | ~50 | ? | none | n/a | n/a | [GitHub](https://github.com/Multi-Singer/Multi-Singer.github.io) |
| ACE-Opencpop | cc-by-nc-4.0 | HF | 43.6 GB | zh | 30 | ~130 | 48 kHz/16 | phoneme, note (synth input) | ACE Studio synthesis + manual tuning | n/a | [HF](https://huggingface.co/datasets/espnet/ace-opencpop-segments/raw/main/README.md), [paper](https://arxiv.org/html/2401.17619v3) |
| NUS-48E | none official found | none official; anonymous Zenodo mirror (CC BY 4.0 claim) | 1.1 GB (mirror) | en | 12 | 169 min incl. speech | 44.1 kHz/16 | phone boundaries (sung) | 3 annotators, Audacity, cross-checked | none | [paper](https://smcnus.comp.nus.edu.sg/archive/pdf/2012-2013/2013_05-Pub-NUS-48E.pdf), [mirror](https://zenodo.org/records/19595152) |
| NHSS | "released ... for research activities"; Licence file unseen | project page | ? | en | 10 | ~7 (4.75 sung) | 48 kHz/16 | word, utterance | MFA + 2 teams of 2 annotators in Praat | word 8.70 ms inter-annotator (sung) | [page](https://hltnus.github.io/NHSSDatabase), [paper](https://ar5iv.labs.arxiv.org/html/2012.00337) |
| SingStyle111 | not stated (paper: "freely available for research purposes") | page no longer offers it | ? | en, zh, it | 8 | 12.8 | 44.1 kHz/24 | phoneme, performance MIDI | MFA + Praat/Audacity; MIDI keyboard input | none | [paper](https://archives.ismir.net/ismir2023/paper/000091.pdf) |
| Kiritan | bespoke non-commercial contract | Twitter login | ? | ja | 1 | ~0.95 | ? | phoneme (mono_label), MIDI, MusicXML | MIDI: Melodyne + manual; phonemes unstated | none | [terms](https://zunko.jp/kiridev/login.php), [labels](https://github.com/mmorise/kiritan_singing) |
| JVS-MuSiC | tags CC BY-SA 4.0; audio research / personal use | Drive | 0.6 GB | ja | 100 | 2.28 | 24 kHz | none | n/a | n/a | [page](https://sites.google.com/site/shinnosuketakamichi/research-topics/jvs_music) |
| PJS | CC BY-SA 4.0 | Drive | 0.26 GB | ja | 1 M | 0.45 (27.2 min) | 48 kHz/24 | phoneme labels, MIDI, MusicXML | unstated | none | [page](https://sites.google.com/site/shinnosuketakamichi/research-topics/pjs_corpus), [paper](https://arxiv.org/pdf/2006.02959) |
| Ofuton P | accept-on-download; no audio redistribution | Dropbox | ? | ja | 1 M | ~0.78 phoneme time | 96 kHz/24 (some from 44.1) | phoneme (100 ns units), MIDI, MusicXML | unstated; audio pitch-corrected | none | [page](https://sites.google.com/view/oftn-utagoedb/) |
| Oniku Kurumi | accept-on-download; no audio redistribution | Drive | ? | ja | 1 | ? | ? | labels, MIDI, MusicXML | oto2lab; audio pitch-corrected | none | [page](https://onikuru.info/db-download/) |
| vocadito | CC BY 4.0 | Zenodo, open | 58.5 MB | 7 langs | 29 | ~0.23 | 44.1 kHz (converted) | notes ×2 annotators, f0, lyrics | Tony, 2 musicians | note F 0.64 / Fno 0.74 | [Zenodo](https://zenodo.org/records/5578807), [paper](https://ar5iv.labs.arxiv.org/html/2110.05580) |
| Jingju a cappella p1 | TextGrids CC BY-NC 4.0; C4DM wav separate | Zenodo, open | 1.6 GB | zh (jingju) | ? | ? | ? | line, syllable, phoneme on/off | Praat; 2 native speakers + musicologist | none | [Zenodo](https://zenodo.org/records/1244720), [paper](https://ar5iv.labs.arxiv.org/html/1806.01665) |
| VocalSet | CC BY 4.0 | Zenodo, open | 8.1 GB | vowels | 20 | 10.1 | ? | none (file-level) | n/a | n/a | [Zenodo](https://zenodo.org/records/1442513) |
| Dagstuhl ChoirSet | CC BY-NC-SA 4.0 | Zenodo, open | 5.1 GB | choral (Locus Iste, Tebe Poem) | SATB | ? | 22.05 kHz | beats (manual), F0, DTW score; larynx mic | Sonic Visualiser, 2 annotators | none | [Zenodo](https://zenodo.org/records/3897182), [paper](https://transactions.ismir.net/articles/10.5334/tismir.48) |
| LM-SSD | CC BY 4.0 (covers may need composition licence) | Zenodo, open | ? | pop songs | 4 | >3.5 | ? | none; larynx mic | n/a | n/a | [page](https://audiolabs-erlangen.de/resources/MIR/LM-SVR) |

Hours for Kiritan (0.95) and CSD (4.86) are from the SingStyle111 comparison table
([paper](https://archives.ismir.net/ismir2023/paper/000091.pdf)). PJS hours are converted from the
paper's 27.20 min. The Ofuton P figure converts the page's "約46分30秒" of phonemes.

### Inferences
- Items the human must act on, not the agent:
  - Opencpop: submit the Google Form and receive the email. The licence is CC BY-NC-ND, so
    derived annotations cannot be redistributed.
  - M4Singer: accept an agreement with indemnity and an "on behalf of my employer" representation.
    The paper also describes reviewed applications.
  - OpenSinger: applicant route.
  - Kiritan: Twitter/X login and a contract with a destruction clause.
  - NHSS: read the Licence file first.
  - NUS-48E: decide whether the anonymous Zenodo mirror is acceptable. Its CC BY 4.0 is not
    traceable to NUS, so the safe reading is that it is unlicensed for us until NUS confirms.
  - Approvals for downloads over 5 GB: GTSinger (58.4 GB, or a subset), ACE-Opencpop (43.6 GB),
    VocalSet (8.1 GB) and Dagstuhl ChoirSet (5.1 GB).
- Usable now without applications, and under 5 GB, are CSD, PJS, vocadito, Jingju part 1, JVS-MuSiC
  (no labels), Ofuton P, Oniku Kurumi and Namine Ritsu (terms bundled):
  - CC BY-NC-SA: CSD.
  - CC BY-SA: PJS.
  - CC BY: vocadito.
  - CC BY-NC for annotations: Jingju part 1 (its WAVs have their own licence).
  - Bespoke non-commercial or accept-on-download terms: Ofuton P, Oniku Kurumi.

  All of these suit a private, non-commercial project.
- For vowel onsets specifically:
  - Opencpop and M4Singer give consonant/vowel phoneme boundaries.
  - Jingju gives phoneme onsets.
  - GTSinger and SingStyle111 give phoneme boundaries in English and other languages.
  - CSD gives only syllable-level note onsets.

  None documents better than about 9 ms precision. A 3 ms claim would need either a local
  double-annotation study or a physical reference such as a larynx mic or EGG.

### Gaps
- Download sizes are unknown for Opencpop, M4Singer, PopCS, OpenSinger, NHSS, the Japanese DBs and
  LM-SSD.
- I found no corpus anywhere with phoneme-level inter-annotator agreement in ms for singing. A
  speech-domain comparison (for example TIMIT boundary agreement) was out of scope and not
  researched here.
