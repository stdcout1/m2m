# What is the onset of a sung note? Candidate landmarks, their measured separations, and where listeners and singers put the beat

Verification labels used below:
- **[full text]**: I read the number in the primary source's own text (PDF converted to text).
- **[secondary: X]**: I read it in source X (a thesis or review), which cites the original. I did not see the original.
- **[abstract only]** or **[unverified]**: I saw it only in an abstract, catalogue record or search-engine summary. Check it before you rely on it.

Some equations in the Villing (2010) thesis came out garbled in text extraction. Where I rebuilt an equation from its variable order, I say so.

## How far apart are the candidate landmarks of a sung syllable's onset? (synthesis question)

### Takeaway
The landmarks are, in time order: consonant start (first audible energy), voicing onset, vowel onset, the perceptual centre or perceptual attack time (P-centre/PAT), and F0/amplitude stabilisation. They are spread over tens of ms for a simple CV syllable and over 100–200 ms for a syllable that begins with a fricative or a consonant cluster. The perceptual landmarks (P-centre, PAT, tap location) are not points: their measured spread is SD ≈ 14–36 ms, and the best P-centre models miss by ≈ 19–49 ms RMSE. Timing truth to 3 ms can therefore only be defined on an acoustic landmark with an explicit criterion, of which vowel onset is the best supported. It cannot be defined on a perceptual one.

### Cited Findings
- **Consonant start to P-centre, measured relative to a common noise reference (rhythm-adjustment task).** Relative P-centres (RPC) of syllables against a reference noise burst N were: /ba/ 5.9 ms, /la/ 39.0 ms, /pa/ 47.3 ms, /pla/ 55.7 ms, /sa/ 110.0 ms, /spla/ 175.1 ms, /spa/ 185.9 ms (between-participant SE 3.7–8.5 ms). Syllable–syllable pairs gave consistent differences, e.g. /pa/→/sa/ 52.4 ms, /sa/→/spa/ 67.8 ms, /la/→/spla/ 136.2 ms [full text, Table 3.1] — [Villing 2010, "Hearing the Moment: Measures and Models of the Perceptual Centre", PhD thesis, NUI Maynooth](https://mural.maynoothuniversity.ie/2284/1/Villing_2010_-_PhD_Thesis.pdf)
- **Within-participant scatter of a single P-centre estimate.** The average within-participant SD of an RPC estimate was 13.4–36.3 ms, depending on the pair and the presentation order. It was higher for noise–syllable pairs (M = 27.9 ms) than for syllable–syllable pairs [full text]. The analysis implies 7 participants (t(6)) — [Villing 2010](https://mural.maynoothuniversity.ie/2284/1/Villing_2010_-_PhD_Thesis.pdf)
- **Vowel onset as the tapping anchor in natural speech.** Of five landmarks tested (syllable onset, local energy maximum, local amplitude maximum, maximal energy increase, vowel onset), vowel onsets gave the smallest absolute tap asynchronies (29 participants, 6 looped English sentences). Syllable onsets were significantly worse (t = 6.80, p < .001) [full text] — [Rathcke, Lin, Falk & Dalla Bella 2021, "Tapping into linguistic rhythm", Laboratory Phonology 12(1):11](https://kops.uni-konstanz.de/server/api/core/bitstreams/c5f424b8-d988-49bb-aec2-e26096c40352/content)
- **Accompanists synchronise with the singer's vowel onset.** In Lieder recordings, pianists most often synchronised their tones with the singers' vowel onsets. Vowel-onset-to-piano lags ranged about −100 to +300 ms. Lead and lag were smallest at fast tempo and largest at slow tempo [abstract only] — [Sundberg & Bauer-Huppmann 2007, "When does a sung tone start?", J. Voice 21(3):285–293](https://www.sciencedirect.com/science/article/abs/pii/S0892199706000051)
- **Vibratory onset time.** From the first visible vocal-fold vibration to steady-state amplitude periodicity: 21.0–21.3 ms in adult females, 23.6 ms in adult males, 18.5 ms in children. Method: high-speed video at 4000 frames/s, /hi/ syllables at conversational pitch; 86 participants (43 adults) [full text, HTML] — [Vibratory onset and offset times in children: a laryngeal imaging study (PMC4930831)](https://pmc.ncbi.nlm.nih.gov/articles/PMC4930831/)

### Inferences
- The landmark you choose moves chart times by more than the game's 16–22 ms judgement windows:
  - /pa/ vs /ba/: about 40 ms.
  - Fricative onsets: about 100 ms.
  - /spa/, /spla/: about 175–185 ms between the first sound and the perceived beat.
  
  So which landmark you choose matters more than how precisely you detect it.
- A perceptual landmark's own spread (SD 14–36 ms per listener) is 5–12× the 3 ms target. A 3 ms "truth" only makes sense for an acoustically defined event, e.g. vowel onset under a written annotation rule, or voicing onset from periodicity. Perceptual knowledge can then set a fixed offset or a tolerance, not the truth itself. 3 ms is about 132 samples at 44.1 kHz.
- For a sung CV syllable, the convergent evidence points to vowel onset as the chart time:
  - accompanists align to it (Sundberg & Bauer-Huppmann);
  - tappers align to it (Rathcke);
  - choirs place consonants before the beat (Hauck; see the singers section).
  
  Consonant start is a poor proxy: it leads vowel onset by the full consonant duration.

### Gaps
- I found no study that measured P-centres of **sung** syllables directly. All P-centre numbers are for spoken syllables or instrument tones.
- I found no measured inter-annotator agreement (ms) for manual vowel-onset labels in singing. Rathcke 2021 used an independent second annotator, but I did not find the agreement figure in the text I extracted.

## Sundberg & Bauer-Huppmann (2007), "When does a sung tone start?": method, findings, numbers

### Takeaway
They measured the asynchrony between the singer's vowel onset and the piano tone in commercial Lieder recordings: 3 songs, each by 4 artists. The accompanists most commonly synchronised with the vowel onset, not the consonant onset. Lags spanned about −100 to +300 ms and depended strongly on tempo. I could not get the full text, so per-song numbers are missing.

### Cited Findings
- Citation: Sundberg J. & Bauer-Huppmann J. (2007), "When Does a Sung Tone Start?", *Journal of Voice* 21(3), 285–293 [abstract only] — [ScienceDirect record](https://www.sciencedirect.com/science/article/abs/pii/S0892199706000051); [Gale record](https://go.gale.com/ps/i.do?asid=18f149ed&id=GALE%7CA164807164&it=r&p=AONE&sid=googleScholar&u=googlescholar&v=2.1). A search summary gave the DOI as 10.1016/j.jvoice.2006.01.003 [unverified].
- **Method.** Three songs from the Lieder repertoire, each performed by four artists, from commercial CD recordings. The measure was the time from the singer's vowel onset to the piano onset, negative when the singer led [abstract only] — [ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S0892199706000051)
- **Repertoire.** The songs came from Schumann's *Frauenliebe und -leben* op. 42 and *Dichterliebe* op. 48. The piano tone onset was "often synchronized with the singers' vowel onsets", with exceptions "due to expressive reasons" [secondary: D'Amario 2018 PhD thesis] — [D'Amario 2018, "Interpersonal Synchronization in Ensemble Singing", PhD thesis, Univ. of York](https://etheses.whiterose.ac.uk/id/eprint/22547/1/Synchronization%20in%20Ensemble%20Singing_Sara%20D%27Amario_PhD_%202018_V1.pdf)
- **Findings.**
  - Lags tended to vary between about −100 and +300 ms.
  - Lead and lag were smallest in the fast-tempo song and longest in the slow-tempo song ("not much time for lead and lag when the tone durations are short").
  - The interpretation: a lag near zero means the sung tone starts at the vowel onset, while a clearly late vowel onset would mean it starts at the consonant.
  - "The synchronous appearance of a complete set of spectrum partials seems to make the vowel onset particularly clear."
  
  [abstract only, via search summaries of the ScienceDirect/Gale abstract] — [ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S0892199706000051)
- **Consonant timing.** The authors note that the consonant is usually treated as the start of a syllable, while singers tend to want the vowel onset on the beat [abstract only] — [J. Voice index record](https://manuscript.isc.ac/Inventory/10/1280311.htm)

### Inferences
- Even skilled accompanists show a wide asynchrony distribution (about −100 to +300 ms) around vowel onset in expressive Lieder. These recordings show what musicians treat as "together"; they are not a tight synchrony truth.
- The −100..+300 ms range is asymmetric: the piano more often comes after the vowel onset than before it. If anything, this argues against placing the beat at consonant onset, which would put the piano well before the vowel.

### Gaps
- I could not access the full text: per-song means and SDs, the definition and measurement precision of "vowel onset", the treatment of consonant types, and the number of tones analysed are all unknown. The article is paywalled (ScienceDirect). The Gale and PubMed pages refused automated access.

## Other studies of singers' timing of consonants and vowels relative to the beat (choral pedagogy, ensemble synchronisation)

### Takeaway
Choral pedagogy says "consonants before the beat, vowel on the beat". A recording study of German choral works confirms that initial consonants are almost always anticipated. Measured singer-to-singer asynchronies in duos and quintets are large: mean absolute asynchrony about 50–95 ms at phonation onsets, measured from vocal-fold contact (electrolaryngograph) and audio, not from consonants. Instrumental ensembles typically show 30–50 ms.

### Cited Findings
- **Hauck (2020), *Music Performance Research*.** Analyses of choral recordings of works sung in German show that "initial consonants are nearly always anticipated (i.e., articulated ahead of the beat to which they are assigned)". The exceptions are the plosive [kʰ] and sometimes the second consonant of a cluster [abstract only, via search summary] — [Hauck 2020, "When are initial consonants articulated in choral performance? Case studies of choral works sung in German"](https://boris.unibe.ch/149910)
- **Pedagogical rules quoted by Hauck.**
  - Ehmann & Haasemann: in legato, German voiced initial consonants (l, m, n, ŋ, v, z) "should be anticipated and should occupy a fourth of the duration of the preceding note".
  - Garretson: the m of "amen" should be anticipated and occupy a fourth of the duration of the vowel.
  
  [full text] — [Hauck 2020, "Text articulation and musical articulation in choral performance: a case study", Music & Practice 6](https://www.musicandpractice.org/wp-content/uploads/2020/07/Hauck-PDF.pdf)
- **Measured consonant lengths in five recordings of Brahms' "Darthulas Grabesgesang" (bar 48, "wach auf wach").** The initial [v] occupied 18% (Gardiner, portato) to 55% (Ericson, legato) of the mean beat duration; the cluster [fv] occupied 33–49%. Hauck notes that the percentages are approximate because "initial consonants probably occupy a fraction of the preceding beat" [full text] — [Hauck 2020, Music & Practice](https://www.musicandpractice.org/wp-content/uploads/2020/07/Hauck-PDF.pdf)
- **Pedagogical statements are informal and not consistent.**
  - Robert Shaw (as relayed by a choral blog): sing vowels alone until aligned, then add consonants ahead of them.
  - One guide: "unvoiced consonants should slightly precede the beat", while for voiced consonants "the vocal cords should be vibrating at the beginning of the beat".
  - Henschel reportedly insisted consonants be sung on the note.
  
  [unverified; informal sources via search summary] — [ChoralNet archive](https://choralnet.org/archives/626347); [Brooklyn College diction page](https://www.sci.brooklyn.cuny.edu/~jones/Shirlee/diction.html)
- **D'Amario, Daffern & Bailes (2018), Frontiers in Psychology 9:1208.**
  - Design: 12 vocal duos, 48 repeated performances of a two-part exercise. Onset, note-beginning, note-ending and offset times were detected automatically from electrolaryngograph and head-mounted microphone signals (TIMEX).
  - Overall precision (mean absolute asynchrony): 58.99 ms (SD 11.13).
  - Consistency (SD of asynchronies): 67.06 ms (SD 11.85).
  - Median signed asynchrony: −4.06 ms (IQR 4.38).
  - With visual contact, precision was M = 56.0 ms (SD 48.2); without, M = 60.1 ms (SD 53.6).
  
  [full text] — [D'Amario et al. 2018](https://eprints.whiterose.ac.uk/134187/1/fpsyg-09-01208.pdf)
- **TIMEX detection accuracy.** TIMEX detected phonation onsets and note boundaries in legato singing within a 50 ms tolerance of three experts' manual annotations in 78% of cases [full text] — [D'Amario et al. 2018](https://eprints.whiterose.ac.uk/134187/1/fpsyg-09-01208.pdf)
- **D'Amario et al. (2019), PLoS ONE: perception of these asynchronies.**
  - Duo asynchronies at phonation onsets averaged 57 ms with visual contact and 95 ms without. Listeners perceived this 38 ms difference.
  - Quintet asynchronies across rehearsals were on average greater than 49 ms and differed by only about 10 ms. Listeners did not perceive that difference.
  - Their conclusion: the detection threshold for asynchrony differences in singing-ensemble recordings lies between 10 and 38 ms.
  - Literature cited in the same paper: the order-detection threshold for asynchronous tones is 15–20 ms for trained listeners; 20 ms for pure tones and about 30 ms for piano tones (Goebl & Parncutt); listeners preferred jazz-trio asynchronies below 19 ms.
  
  [full text, HTML] — [D'Amario, Daffern & Bailes 2019, "Perception of synchronization in singing ensembles" (PMC6561579)](https://pmc.ncbi.nlm.nih.gov/articles/PMC6561579)
- **Instrumental ensembles.**
  - In professional Western classical ensembles, mean absolute asynchrony and the SD of signed asynchronies are "typically between 30–50 ms"; mean signed asynchrony is typically −5 to +5 ms (Rasch 1979, 1988; Keller 2014; Goebl & Palmer 2009).
  - String quartets at 157 bpm: SDs of 24 and 28 ms (Wing et al. 2014).
  - Singing duos in unison (Palmer et al. 2013): mean signed asynchrony less than −5 ms.
  
  [secondary: D'Amario 2018 thesis and D'Amario et al. 2018] — [D'Amario 2018 thesis](https://etheses.whiterose.ac.uk/id/eprint/22547/1/Synchronization%20in%20Ensemble%20Singing_Sara%20D%27Amario_PhD_%202018_V1.pdf); [D'Amario et al. 2018](https://eprints.whiterose.ac.uk/134187/1/fpsyg-09-01208.pdf)
- **Palmer, Spidle, Koopmans & Schubert (2019), QJEP 72(9):2272–2287.** 16 pairs of experienced vocalists sang a familiar melody in Solo, Unison and Round. Pairs whose solo tempos differed more were less synchronous. Facing each other made them "slightly but consistently" more synchronous. Followers' head-movement strength tracked tone-onset asynchrony [abstract only; no ms values seen] — [Palmer et al. 2019 record](https://www.sciencegate.app/document/10.1177/1747021819833968)
- **Synchronous speech.** An average inter-speaker asynchrony of about 40 ms is "typical" in Cummins' synchronous-speech task, unchanged by group size (1–8 speakers). It is larger after pauses and back to about 40 ms within a syllable or two [unverified; search summary of a Cummins abstract] — [Cummins, "Practice and performance in speech produced synchronously"](https://ucd.academia.edu/FredCummins)
- **Singers' onset detection in MIR.** At MIREX 2016 the best solo-singing onset detector reached F = 61.7%, against 93% for drums. Toh, Zhang & Wang (2008) found 85% of sung onsets within 50 ms [secondary: D'Amario 2018 thesis] — [D'Amario 2018 thesis](https://etheses.whiterose.ac.uk/id/eprint/22547/1/Synchronization%20in%20Ensemble%20Singing_Sara%20D%27Amario_PhD_%202018_V1.pdf)

### Inferences
- In practice singers time the **vowel** (phonation onset) to the beat and push initial consonants ahead of it, with exceptions for some plosives. For a chart this supports "vowel onset = note time" and "consonant = pickup".
- Singer-to-singer synchrony (about 50–95 ms mean absolute asynchrony in duos) is much looser than a 16–22 ms judgement window. Real sung notes are not "on the grid" to within the window either. A chart time that follows the measured vowel onset is therefore not the same as a chart time on the score grid.
- None of the ensemble studies time consonants. They time phonation (electrolaryngograph) onsets.

### Gaps
- I found no measured numbers in ms on how far ahead of the beat (or of the vowel onset) choirs place initial consonants. Hauck 2020 (MPR) has the data, but I saw only the abstract; the repository blocks automated access.
- Kalin and Ternström: I found nothing that measures consonant or vowel timing relative to a beat. Ternström's choir work (2003 review) concerns intonation, self-to-other ratio and blend [secondary: D'Amario thesis].

## P-centre literature: models, coefficients, distance from vowel onset by initial consonant, measurement precision

### Takeaway
The P-centre of a spoken syllable lies "in the vicinity of the vowel onset". It moves later as the initial consonant gets longer, with slopes from 0.45 to about 1.0 per ms of consonant: near-1:1 for added silence or frication, 0.75 across natural digits, 0.45 for truncated frication. It moves only weakly with rhyme or vowel duration (slope ≈ 0.14–0.33). Tapping studies place it roughly 40 ms before to 30 ms after vowel onset. Individual adjustments scatter by SD ≈ 14–36 ms, and the best acoustic model errs by RMSE ≈ 19 ms (others 30–49 ms).

### Cited Findings
- **Morton, Marcus & Frankish (1976).** Objectively isochronous word onsets did not sound regular, so the P-centre is not the onset. Numerous later studies place it "in the vicinity of the vowel onset, substantially after the perceptually detectable onset of acoustic energy in the case of syllables with long initial consonants or consonant clusters" [secondary: Villing 2010] — [Villing 2010 thesis](https://mural.maynoothuniversity.ie/2284/1/Villing_2010_-_PhD_Thesis.pdf)
- **Marcus (1981), digits "one"–"nine".** The interval between P-centre and vowel onset was linearly related to initial-consonant duration (slope = 0.75), for all tokens except "six" and "seven". Further manipulations:
  - Truncating 0–150 ms of the frication of "seven" (30 ms steps): no effect at the first step, then a slope of 0.45, with no break at the seven→devon category change.
  - Lengthening vowels by about 60 ms in /bæ, dæ, gæ/: P-centre about 20 ms later.
  - Changing the "eight" closure by −30/+30 ms: P-centre shifted −9/+13 ms.
  - Changing the t-burst level by 4.5 or 9 dB: almost no effect.
  
  [secondary: Villing 2010] — [Villing 2010 thesis](https://mural.maynoothuniversity.ie/2284/1/Villing_2010_-_PhD_Thesis.pdf)
- **Marcus's model.** It uses two durations: syllable onset t1 to vowel onset tV, and vowel onset to offset t2. Marcus's coefficients are α = 0.65 and β = 0.25. The Rapp-Holmgren variant uses α = 0.50, β = 0 (onset-to-vowel term only). In Villing's implementation:
  - t1 and t2 are the first and last frames within 30 dB of the maximum, on 10 ms frames at 20 kHz.
  - tV is the frame with the largest relative (dB) increase of 500–1500 Hz "mid-band" power.
  
  The equation as reconstructed from the garbled extraction is PC = α(tV − t1) + β(t2 − tV) + k. The constant k is unknown and cancels in relative P-centres [full text; equation operators rebuilt] — [Villing 2010 thesis §5.1.2](https://mural.maynoothuniversity.ie/2284/1/Villing_2010_-_PhD_Thesis.pdf)
- **Cooper, Whalen & Fowler (1986, 1988).**
  - Deleting 0–135 ms of the /ʃa/ frication shifted the P-centre with slope 0.95.
  - Inserting 0–100 ms of silence between /s/ and /a/ gave a 1:1 shift.
  - Compensatory edits that left vowel onset fixed (566 ms syllable) did not move the P-centre.
  - Shifting the vowel onset while shortening the vowel gave slope 0.83, against 1.00 with the vowel intact.
  - No effect of phonetic category (/ʃa/-/tʃa/-/ta/, /sa/-/sta/).
  - Vowel-duration effects were "present but weaker and less reliable than [the] effect of vowel onset time".
  
  Pompino-Marschall (1987) replicated these; in the compensatory case he found slope 0.53 [secondary: Villing 2010] — [Villing 2010 thesis](https://mural.maynoothuniversity.ie/2284/1/Villing_2010_-_PhD_Thesis.pdf)
- **Pompino-Marschall (1989).**
  - Synthetic /ma/, consonant 40–200 ms × vowel 100–260 ms: roughly 1:1 effect of consonant duration (weaker for long consonants) and vowel slope ≈ 0.25, with a significant interaction.
  - /ʃi/: vowel slope ≈ 0.16.
  - /am/: vowel slope ≈ 0.2, final-consonant slope ≈ 0.14.
  - Square-wave analogues with the /ma/ envelope had earlier P-centres than the syllables.
  
  [secondary: Villing 2010] — [Villing 2010 thesis](https://mural.maynoothuniversity.ie/2284/1/Villing_2010_-_PhD_Thesis.pdf)
- **Harsin (1997).**
  - [ʃa, na, ra] with initial consonants of 120/160/200 ms and a 280 ms vowel: later P-centres for longer onsets, about 1:1 for [na] and somewhat less for the others.
  - [ta, da, ka, ga] with an 80 ms consonant and a 320 ms vowel: voiced stops had P-centres 27 ms earlier than voiceless stops.
  - No reliable effect of final-consonant duration or class.
  
  [secondary: Villing 2010] — [Villing 2010 thesis](https://mural.maynoothuniversity.ie/2284/1/Villing_2010_-_PhD_Thesis.pdf)
- **Scott (1993/1998), amplitude rise.**
  - Linear onset ramps on /wa/ (0/120/240 ms) and /æ/ (10/50/90 ms) moved the P-centre later with slope ≈ 0.3. There was almost no effect for /tʃa/.
  - A 6 dB change in the "eight" burst gave a 5 ms earlier P-centre.
  - Scott's model ("Frequency dependent Amplitude Increase Model"): a gammatone sub-band at 578 Hz (4 ERB wide); the P-centre is tied to when that sub-band envelope crosses half its maximum (about −6 dB). The fitted equation, rebuilt from garbled text, is PC = tOnset + 11.2 + 0.407·(tSubAmp − tOnset) ms.
  
  [secondary: Villing 2010; equation rebuilt] — [Villing 2010 thesis §2.1.5, §5.1.7](https://mural.maynoothuniversity.ie/2284/1/Villing_2010_-_PhD_Thesis.pdf)
- **Howell (1984, 1988).** Ramping the first 40 or 120 ms of a 148.8 ms /ʃ/ frication moved the P-centre later as onset time increased. Howell proposed an energy-integration ("centre of gravity") account [secondary: Villing 2010] — [Villing 2010 thesis](https://mural.maynoothuniversity.ie/2284/1/Villing_2010_-_PhD_Thesis.pdf)
- **Tapping and production data relative to vowel onset.**
  - Janker 1996a: mean tap position from about 10 ms **before** to 30 ms **after** vowel onset for German [ʔastʰ, pastʰ, fastʰ, kastʰ, …, ʁastʰ, tʰastʰ]. The consonant-only interjections [sːtʰ] and [pstʰ] gave 27 and 60 ms after onset.
  - Janker 1996b: taps about 20–40 ms **before** the nuclear vowel in /ʃt.../ monosyllables, with no effect of rhyme complexity.
  - Rapp-Holmgren 1971 (Swedish, production to clicks at a 500 ms IOI): as stressed-onset consonant duration rose from about 100 to 220 ms, the pacing click moved about 0–85 ms ahead of the vowel.
  - Allen 1972: taps were less variable on stressed than on unstressed syllables, and click adjustments were less variable than taps.
  
  [secondary: Villing 2010] — [Villing 2010 thesis](https://mural.maynoothuniversity.ie/2284/1/Villing_2010_-_PhD_Thesis.pdf)
- **Fowler and colleagues.** Mean tap asynchrony correlated with vowel-identity reaction time, interpreted as "the perceived timing of syllables is in fact the perceived timing of vowels". Vowel identity is signalled by coarticulation before the conventional acoustic vowel onset [secondary: Villing 2010] — [Villing 2010 thesis](https://mural.maynoothuniversity.ie/2284/1/Villing_2010_-_PhD_Thesis.pdf)
- **No feature predicts the P-centre on its own.** Local or global intensity peaks, measured vowel onset, number of initial consonants and vowel quality have each been tested and "shown to fail in at least some cases" [secondary: Villing 2010] — [Villing 2010 thesis](https://mural.maynoothuniversity.ie/2284/1/Villing_2010_-_PhD_Thesis.pdf)
- **Model accuracy (Villing's evaluation of 8 models on 25 sounds, mostly speech).** Acceptable error was set at ±35 ms (5% JND at a 700 ms IOI).

  | Model | RMSE (ms) | Max error (ms) | Errors beyond ±35 ms |
  |---|---|---|---|
  | Rapp-Holmgren | 34.1 | −81.0 | 20% |
  | Marcus | 36.0 | +101.5 | 28% |
  | Vos & Rasch | 43.4 | −124.8 | 28% |
  | Gordon | 48.7 | −152.8 | 20% |
  | Scott | 29.7 | −92.0 | 16% |
  | Howell | 46.5 | +70.0 | 68% |
  | Pompino-Marschall (best) | 19.0 | +39.4 | 8% |
  | Harsin | 33.7 | +103.5 | 20% |
  
  [full text, Table 5.2] — [Villing 2010 thesis](https://mural.maynoothuniversity.ie/2284/1/Villing_2010_-_PhD_Thesis.pdf)
- **Comparing measurement methods.** Villing et al. (2011): "no comprehensive and reliable model of P-centers" exists, so P-centres must be measured experimentally. They propose the phase correction response method as consistent and time-efficient [abstract only] — [Villing, Repp, Ward & Timoney 2011, Atten. Percept. Psychophys.](https://link.springer.com/article/10.3758/s13414-011-0110-1). In the thesis:
  - Rhythm adjustment and phase correction response gave statistically indistinguishable RPCs.
  - Tap asynchrony differed (method effect F(1,6) = 7.42, p < .05). It gave the smallest RPCs and some of the widest confidence intervals.
  
  [full text] — [Villing 2010 thesis §3.7](https://mural.maynoothuniversity.ie/2284/1/Villing_2010_-_PhD_Thesis.pdf)
- **Timing JNDs that bound P-centre experiments.**
  - Friberg & Sundberg (1995): 6 ms absolute JND for IOIs below about 250 ms and about 2.5% relative above, or 5% of the IOI at 50% correct in a two-alternative forced-choice task.
  - Madison & Merker (2002): anisochrony detection 3.5% of the IOI (20–22 ms at 570–630 ms IOIs); pulse attribution tolerated 8.6% (49–54 ms).
  - Repp (2002): tappers corrected for 10 ms (2%) deviations below the conscious threshold.
  - Madison & Merker (2004): responses to deviations as small as 1.5 ms (musicians) and 3 ms (non-musicians) at a 600 ms IOI.
  
  [secondary: Villing 2010] — [Villing 2010 thesis §2.1](https://mural.maynoothuniversity.ie/2284/1/Villing_2010_-_PhD_Thesis.pdf)
- **IOI effects on P-centre estimates.**
  - Eling et al. (1980): P-centre estimates independent of IOI from 600 to 2500 ms.
  - Scott (1993): a 600 ms IOI gave smaller standard errors than a 400 ms IOI.
  - Vos, Mates & van Kruysbergen (1995): no IOI effect from 500 to 900 ms in tapping.
  
  [secondary: Villing 2010] — [Villing 2010 thesis](https://mural.maynoothuniversity.ie/2284/1/Villing_2010_-_PhD_Thesis.pdf)
- **Šturm & Volín (2016), J. Phonetics 55:38–52.** 24 speakers synchronised 37 natural Czech disyllables to a metronome at two rates. P-centres were estimated relative to the first vowel and to the point of fastest energy increase. Onset complexity had a significant effect [abstract only; no ms values seen] — [BL record](https://eld.bl.uk/catalog/100031251835_0x000001)

### Inferences
- **How the P-centre moves relative to vowel onset.** With added onset material it moves later by slope s ≈ 0.45–1.0, so relative to vowel onset it moves earlier by (1 − s) per ms of consonant:
  - slope ≈ 1 (Cooper et al.): the P-centre is effectively locked to vowel onset;
  - slope 0.65–0.75 (Marcus): a 100 ms longer onset puts it about 25–35 ms earlier relative to the vowel;
  - Janker's −10..+30 ms and −20..−40 ms tap data bracket this.
  
  For a chart this means "vowel onset" can sit 0 to about 40 ms after the perceived beat for long fricatives or clusters.
- Marcus's β = 0.25 was fitted on short spoken syllables. Applied to sung vowels of 0.5–1 s it would predict P-centres 100+ ms after vowel onset, which conflicts with the musical data (Danielsen: about 5–12 ms extra for 100→400 ms durations). Do not extrapolate β to long sung notes.
- Even the best model (RMSE 19 ms) is about 6× the 3 ms target. No P-centre model is usable as a 3 ms ground truth.

### Gaps
- I did not read the primary texts of Morton et al. 1976, Marcus 1981, Pompino-Marschall 1989, Scott 1993/1998, Harsin 1997, Cooper/Whalen/Fowler or Howell. All their numbers here come through Villing's 2010 review.
- I could not access the Villing et al. 2011 paper's own numbers (Springer redirect).
- I found no P-centre JND specific to syllables, i.e. how far a syllable must be displaced before listeners notice. The JNDs above are for clicks and tones.

## Perceptual attack time (PAT) and perceived timing of musical sounds with slow attacks

### Takeaway
For instrument tones, PAT and P-centre fall later and spread wider as attack time and duration grow:
- fast-short sounds: 0–7 ms after onset;
- slow-attack, long sounds: about 24–35 ms after onset;
- slow-attack clarinet: about 33–42 ms after onset.

The spread across listeners and trials (SD) is about 6–28 ms. Danielsen and colleagues therefore describe P-centres as "beat bins": distributions whose width grows with slower attack and longer duration. None of these studies used sung or vocal stimuli.

### Cited Findings
- **Danielsen et al. (2019), JEP:HPP 45(3):402–418. Method.**
  - Exp. 1: 20 musicians (3 vocalists) and 9 real sounds (click plus 8 instruments), with rise times (onset to energy peak) of 2–43 ms: kick 5, snare 2, dark piano 18, light piano 19, arco bass 31, cabasa 22, synth bass 33, fiddle 43 ms.
  - Tasks: click alignment and tapping, loops at a 600 ms IOI (100 bpm).
  - Exp. 2: 24 analysed participants (30 recruited; mostly non-musicians), synthetic sounds with 3 or 50 ms attacks and 100 or 400 ms durations.
  
  [full text, accepted manuscript] — [Danielsen, Nymoen, Anderson, Câmara, Langerød, Thompson & London 2019, "Where is the beat in that note?"](https://jyx.jyu.fi/bitstream/handle/123456789/63979/where%20is%20the%20beataccepted.pdf?sequence=1)
- **Danielsen et al. (2019), results.**
  - Slow attack, long duration and low frequency all gave later P-centres.
  - Grand-mean click-alignment P-centres (both experiments): fast-short 3.85 ms, fast-long 9.05 ms, slow-short 12.52 ms, slow-long 24.51 ms.
  - Grand-mean P-centre variability (SD): 14.04 ms for musical sounds, 20.37 ms for artificial ones.
  - Tapping placed P-centres earlier than click alignment. Click: 21.07 ms (SD 15.52). Slow-short sounds: 12.5–15 ms. Kick: 6.27 ms.
  
  [full text] — [Danielsen et al. 2019](https://jyx.jyu.fi/bitstream/handle/123456789/63979/where%20is%20the%20beataccepted.pdf?sequence=1)
- **Danielsen et al. (2019), per-stimulus means (Appendix Table A1).**
  - Slow-attack (50 ms), long (400 ms) sounds: click alignment 34.46 ms (SD 28.05) and 29.96 (SD 26.69); tapping 24.43 (SD 17.11) and 26.48 (SD 17.88).
  - Fast-short sounds: about 5–7 ms with click alignment and about −0.5 ms with tapping.
  - Caveat: in the accepted manuscript the table is labelled "musical sounds (N = 20)", but its click values (0.42/−26.71 ms) match Experiment 2 (N = 24, quasi-musical) in Table 5. The table probably describes Exp. 2.
  - Non-parametric Table A3 (click-alignment medians): slow-long quasi-musical median 30.5 ms (IQR 14.25–46.0); slow-long musical median 15.5 ms (IQR 10.25–20.5).
  
  [full text] — [Danielsen et al. 2019](https://jyx.jyu.fi/bitstream/handle/123456789/63979/where%20is%20the%20beataccepted.pdf?sequence=1)
- **Gordon (1987), JASA.** PAT is "close to a single value for more impulsive sounds but tends to be a range of values for tones with gradual rises". Gordon's flute showed a "plateau", which he attributed to the fundamental appearing "several milliseconds after" the other harmonics [secondary: Danielsen 2019; Wright 2008] — [Wright 2008 dissertation](https://ccrma.stanford.edu/~matt/diss/Matthew-Wright-Dissertation.pdf)
- **Gordon (1987), measurement SDs.**
  - Isochrony against clarinet: about 8–15 ms.
  - Synchrony against clarinet or bassoon: about 6–12 ms.
  - Synchrony against cello: about 6–17 ms.
  - Synchrony against a conga slap: about 10–16 ms. This was worse even though the conga's rise time was under 10 ms, against 45–50 ms for the quickest of Gordon's other 16 tones.
  
  [secondary: Wright 2008, Table 3] — [Wright 2008](https://ccrma.stanford.edu/~matt/diss/Matthew-Wright-Dissertation.pdf)
- **Wright (2008), PAT of Grey's synthetic tones against an ideal impulse (Table 15).**
  - Clarinet: mean 33.36 ms, median 35.94, SD 18.27 (N = 33).
  - Violin: 14.24 ms (SD 23.16).
  - Trumpet: 10.39 ms (SD 20.62).
  - Snare: 13.89 ms (SD 12.82).
  - All 8 of his estimation algorithms put the clarinet's PAT mean at about 41–42 ms after physical onset.
  - Aligning the ideal impulse against itself gave a variance of 0.503 ms² (intrinsic SD about 0.5 ms).
  
  [full text] — [Wright 2008, "The Shape of an Instant", Stanford PhD](https://ccrma.stanford.edu/~matt/diss/Matthew-Wright-Dissertation.pdf)
- **Wright (2008), on singing and on tapping.**
  - Singing and speaking of vowels and voiced consonants are "continuous physical actions". Clayton distinguishes syllabic singing, which marks time points, from melismatic singing, which is "much less about marking time points".
  - Tappers tap early by about 20–80 ms. QWERTY-keyboard tap capture can add "tens of milliseconds" of latency and jitter.
  
  [full text] — [Wright 2008](https://ccrma.stanford.edu/~matt/diss/Matthew-Wright-Dissertation.pdf)
- **Vos & Rasch (1981).** Perceptual onset is when the envelope crosses a relative threshold. Fitted to sawtooth tones, the threshold lies about 7–15 dB below the maximum for sensation levels of 20–70 dB. Regression rebuilt from garbled text: L_PC = L_peak − (3.18 + 0.17·L_SL) dB [secondary: Villing 2010 §5.1.3] — [Villing 2010 thesis](https://mural.maynoothuniversity.ie/2284/1/Villing_2010_-_PhD_Thesis.pdf)
- **Gordon's best model ("normalised with rise").**
  - Rise time is delimited where the slope of the normalised power envelope exceeds 0.36×10⁻³, estimated with a 19 ms line fit at 1 ms steps.
  - Rebuilt equation: PC = t1 + 0.08·(t2 − t1).
  - It was fitted at about 90 dB(A).
  
  [secondary: Villing 2010 §5.1.4; equation rebuilt] — [Villing 2010 thesis](https://mural.maynoothuniversity.ie/2284/1/Villing_2010_-_PhD_Thesis.pdf)
- **Other musical-sound effects.** Seton (1989): 4000 Hz tones were perceived 9 ms later than 1000 Hz tones. Hove, Keller & Krumhansl (2007): taps preceded click positions by 42.8 ms on average [secondary: Danielsen 2019] — [Danielsen et al. 2019](https://jyx.jyu.fi/bitstream/handle/123456789/63979/where%20is%20the%20beataccepted.pdf?sequence=1)
- **London et al. (2019), Atten. Percept. Psychophys. 81(6):2088–2101.**
  - In-phase and anti-phase click adjustment gave "nearly identical" P-centre results.
  - Tapping and click alignment differ but give complementary information.
  - A filtered-noise probe gave earlier probe-onset locations than a click probe.
  
  [abstract only] — [London, Nymoen, Langerød, Thompson, Code & Danielsen 2019](https://link.springer.com/10.3758/s13414-019-01747-y)

### Inferences
- A sung vowel onset typically has a slower amplitude rise than the "slow" instruments here (vibratory onset alone is 18–24 ms). By analogy, its PAT likely sits about 10–35 ms after the vowel's first energy, with a beat bin of SD about 15–28 ms. This is an inference: no vocal stimuli were tested.
- The PAT/P-centre's offset from the acoustic onset depends on the sound (attack, duration, frequency). A chart time placed on an acoustic landmark therefore carries a sound-dependent perceptual offset of up to about 30–40 ms. A game could absorb this as a global offset only if vocal attacks were uniform, and they are not.

### Gaps
- I found no PAT or beat-bin measurement for sung tones or vocal samples in Gordon 1987, Wright 2008, Danielsen 2019 or London 2019.
- The primary texts of Gordon 1987 and Vos & Rasch 1981 were not read. Their numbers come via Wright 2008 and Villing 2010.

## Tapping to speech or song: sensorimotor synchronisation numbers

### Takeaway
When people tap to looped speech, the taps anchor to vowel onsets rather than syllable onsets or intensity maxima. The negative mean asynchrony (NMA) is much smaller than with clicks, often near zero after the first syllable, and shorter vowel rise times give tighter taps. Tapping to clicks shows an NMA of about −20 to −27 ms (SD about 18–22 ms). Tapping to musical sounds shows an NMA under 5 ms relative to onset.

### Cited Findings
- **Rathcke et al. (2021), Laboratory Phonology. Design.**
  - 29 participants; 6 English sentences (4, 7 or 10 syllables) read by one female Southern British English speaker.
  - Each sentence was looped 20 times with 400 ms pauses.
  - Taps were matched to landmarks within ±120 ms windows. A 5 ms MIDI delay was subtracted.
  - Vowel onsets were labelled manually: "voicing, formant structure, and relatively high intensity"; pre-aspiration was excluded.
  
  [full text] — [Rathcke et al. 2021](https://kops.uni-konstanz.de/server/api/core/bitstreams/c5f424b8-d988-49bb-aec2-e26096c40352/content)
- **Rathcke et al. (2021), results.**
  - Vowel onset was the best anchor.
  - The sentence-initial vowel showed large negative asynchronies, as with a metronome. Later vowels showed "smaller or no negative mean asynchronies".
  - Shorter amplitude rise times around the vowel onset gave smaller asynchronies (t = 2.50, p < .05), and so did musical training (t = −2.27).
  - Metrically weak vowels attracted fewer taps.
  - Example participants started 10–20 ms ahead of, or 20–40 ms behind, vowel targets before settling.
  
  [full text] — [Rathcke et al. 2021](https://kops.uni-konstanz.de/server/api/core/bitstreams/c5f424b8-d988-49bb-aec2-e26096c40352/content)
- **Rathcke et al. (2019), ICPhS. Design.** 29 participants tapped to [bi]/[bu] sequences and to pure tones at 300, 600 and 1200 ms IOIs. The [b] was about 35 ms long, so syllable onset (voicing onset of [b]) and vowel onset differed only minimally [full text] — [Rathcke, Lin, Falk & Dalla Bella 2019, ICPhS paper 741](https://assta.org/proceedings/ICPhS2019Microsite/pdf/full-paper_741.pdf)
- **Rathcke et al. (2019), results.**
  - Signed asynchrony at vowel onset: −4.3% of the IOI at 300 ms, +5.6% at 600 ms, −1.7% at 1200 ms. My conversion: about −13, +34 and −20 ms.
  - Absolute asynchrony with speech: 8.8%, 6.1% and 2.0% of the IOI. My conversion: about 26, 37 and 24 ms.
  - Taps aligned to intensity maxima showed large negative asynchronies (−15.3% for tones; −16.1% for [bu]), so intensity maxima are poor anchors.
  - Tonal and verbal tapping did not differ when verbal taps were measured at vowel onset.
  - The authors cite coefficients of variation of about 30% for speech-SMS against 4% for music-SMS in earlier studies.
  
  [full text] — [Rathcke et al. 2019](https://assta.org/proceedings/ICPhS2019Microsite/pdf/full-paper_741.pdf)
- **Danielsen et al. (2019), tapping NMA.**
  - To a click: −21.57 ms (SD 18.20) in Exp. 1 (N = 20 musicians) and −26.71 ms (SD 21.96) in Exp. 2 (N = 24). Individual NMAs ranged from −85 to 0 ms; 3 participants had positive means of 5–48 ms.
  - To musical sounds the NMA relative to onset is "less than 5 milliseconds", and for quasi-musical sounds it is absent.
  - Literature cited in the paper: NMA is 20–80 ms for untrained tappers and 10–30 ms for musicians (Repp & Doggett 2007), and it diminishes or vanishes with real music (Repp 2005; Repp & Su 2013).
  - Vos et al. (1995) hypothesised that tappers target the P-centre, not the acoustic onset.
  
  [full text] — [Danielsen et al. 2019](https://jyx.jyu.fi/bitstream/handle/123456789/63979/where%20is%20the%20beataccepted.pdf?sequence=1)
- **Other tapping-to-speech studies.**
  - Lidji, Palmer, Peretz & Morningstar (2011): native language and language-specific acoustics affected tapping frequency and inter-tap-interval variability in French and English sentences.
  - Allen (1972): the tapped "beat location" was close to vowel onset and varied with prominence and syllable structure.
  
  [secondary: Rathcke et al. 2021] — [Rathcke et al. 2021](https://kops.uni-konstanz.de/server/api/core/bitstreams/c5f424b8-d988-49bb-aec2-e26096c40352/content)

### Inferences
- What a player hears and taps to in a vocal line is closest to the **vowel onset**, with a small, sound-dependent offset. Tap scatter of SD about 17–22 ms, even among musicians, is comparable to the 16–22 ms judgement windows. A chart's 3 ms truth therefore matters for systematic bias, not for single-tap judging.
- Slow vowel rises (soft or breathy onsets, legato) gave larger tap asynchronies. Charts may need wider tolerance for such notes, not a shifted time.

### Gaps
- I found no sensorimotor-synchronisation study that used **sung** stimuli (song lyrics, vocal melodies) and reported asynchronies to vowel onsets. Patel's work and the Dalla Bella et al. 2013 speech-vs-music tapping comparison were not reached.
- I did not extract the absolute asynchrony values in ms from Rathcke et al. 2021 (Fig. 7 is graphical only).

## Typical durations in singing: VOT, consonant durations, lengthening, pitch transients at note onsets, legato transitions

### Takeaway
Consonants are much shorter than sung vowels but are not negligible:
- Voiceless-stop VOT is about 30–57 ms in Japanese. In English it is longer, and longer still when sung by trained singers.
- Sung voiceless-plosive closures average about 75 ms (SD 48), with outliers up to 300 ms.
- In a pop-song corpus, sung stops, fricatives and affricates last about 165–220 ms against about 80–120 ms spoken. Nasals and liquids stretch to about 480–590 ms (automatic alignment).

Pitch onsets carry "preparation" and "overshoot" F0 deflections, so F0-based onsets differ from the vowel's acoustic onset. I found no robust ms values for legato pitch-transition durations.

### Cited Findings
- **Japanese voiceless stops (Riney, Takagi, Ota & Uchida 2007, J. Phonetics).** Mean VOT /p/ 30.0 ms, /t/ 28.5 ms, /k/ 56.7 ms (13 monolingual speakers). This is "intermediate" aspiration between short-lag and long-lag languages. Japanese word-initial voiced stops are often short-lag, so they overlap with voiceless stops [unverified; search summary of the abstract] — [Riney et al. 2007 record](https://opact.sdu.edu.tr/vufind/SummonRecord/FETCH-LOGICAL-c362t-f0581bc949cc2cad1845a1a78bc70278919566c844b75975aea3e8d109fecf403)
- **English VOT in singing (McCrea & Morris 2005, J. Voice).** 5 trained male singers and 5 non-singers. Trained singers had significantly longer VOT for voiceless stops than non-singers, and **sung** voiceless stops had longer VOT than spoken ones. Voiced stops showed no difference [abstract only; no ms values seen] — [McCrea & Morris 2005](https://read.qxmd.com/read/16102668/comparisons-of-voice-onset-time-for-trained-male-singers-and-male-nonsingers-during-speaking-and-singing). A 2007 follow-up with 30 males (15 trained, 15 untrained) found a task × training interaction for /p/ [abstract only] — [McCrea & Morris 2007](https://dc.etsu.edu/etsu-works/17915)
- **Plosive closures (Vurma et al. 2024, ISAPh).** 11 professional opera singers. Voiceless-plosive closure in VCV, measured in Praat:
  - sung performances: mean 74.7 ms (SD 48.2);
  - conversational reading: 84.7 ms (SD 38.6);
  - oratorical reading: 93.8 ms (SD 48.3);
  - outliers in all styles, "particularly singing", reached 300 ms.
  
  [full text] — [Vurma, Meister, Meister, Ross, Raju, Kala & Dede 2024, "Coping with reverberant acoustics in singing by extending the plosive closures"](https://www.isca-archive.org/isaph_2024/vurma24_isaph.pdf)
- **Sung voiced consonants (Vurma et al. 2025, JASA).** 20–35 ms of /m n l v/ sufficed for near-perfect recognition near speaking pitch, without reverberation. In simulated orchestral noise, lengthening to about 200 ms or more helped (42 listeners) [abstract only] — [Vurma et al. 2025 record](https://dspace.ut.ee/items/6960bfc9-c129-436f-99ad-f6275543d7e2)
- **Pop songs, sung vs spoken (NHSS database).** Mean phoneme durations in parallel English pop-song recordings, singing vs speech:

  | Class | Sung (ms) | Spoken (ms) |
  |---|---|---|
  | Vowels | 830.5 | 148.0 |
  | Glides | 486.8 | 102.8 |
  | Liquids | 479.5 | 101.4 |
  | Nasals | 586.2 | 103.5 |
  | Aspirates | 168.0 | 117.7 |
  | Fricatives | 217.5 | 116.7 |
  | Affricates | 164.8 | 120.5 |
  | Stops | 172.4 | 81.5 |
  
  Caveat: these come from forced alignment (MFA plus singing-adapted models) anchored on manual word boundaries, not from manual phone labels [full text] — [Sharma, Gao, Vijayan, Tian & Li, "NHSS: A Speech and Singing Parallel Database", arXiv:2012.00337](https://arxiv.org/pdf/2012.00337)
- **F0 deflections at note changes (Saitou, Unoki & Akagi 2005, Speech Communication 46:405–417).**
  - Four F0 fluctuations in singing: overshoot (deflection past the target after a note change); preparation (deflection opposite to the note change just before it); vibrato (about 5.5 Hz, extent about 5.2%); fine fluctuation (>10 Hz, about 1.2% of F0).
  - Overshoot and preparation are modelled as second-order damped responses. Overshoot has larger extent and shorter duration than preparation.
  - Overshoot had the largest perceptual effect.
  - Sundberg (1979) found F0 rises take longer than F0 falls.
  
  The table of parameters (Ω, ζ) was not recoverable from the PDF text, so I have no ms durations [full text] — [Saitou et al. 2005, author version](https://dspace02.jaist.ac.jp/dspace/bitstream/10119/18075/1/specom-final_Saitou2005.pdf)
- **Note boundaries are hard to time within legato phrases.** "Onsets and offsets vary according to vibrato, vocal fluctuations, timbral characteristics, and onset envelopes, especially where consonants are absent" [secondary: D'Amario 2018 thesis] — [D'Amario 2018 thesis](https://etheses.whiterose.ac.uk/id/eprint/22547/1/Synchronization%20in%20Ensemble%20Singing_Sara%20D%27Amario_PhD_%202018_V1.pdf)

### Inferences
- The landmark gap between consonant start and vowel onset in sung syllables is roughly:
  - 30–60 ms for Japanese voiceless stops (VOT only; add the closure if it follows silence);
  - longer for English aspirated stops, and longer still when sung by trained singers;
  - about 165–220 ms for sung stops, fricatives and affricates in pop singing;
  - up to about 500 ms for sung nasals and liquids;
  - about 75 ms (SD 48, up to 300 ms) for plosive closures sung in VCV.
- In legato singing without consonants, the note onset is a pitch change. Its timing depends on whether you take the start of the preparation, the midpoint of the transition or the arrival at the target. These can differ by tens of ms, but I found no verified numbers.

### Gaps
- I found no verified English VOT means; the commonly cited Lisker & Abramson (1964) long-lag values were not checked. Also missing: Sundberg 1979, "Maximum speed of pitch changes in singers and untrained subjects" (J. Phonetics 7:71–79), for which I found the citation but no numbers; and Kawahara's work on legato transitions.
- I found no measured duration of vowel onset to F0 stabilisation at sung note onsets, and no manual-label study of sung consonant durations in Japanese.

## Vocal-fold onset types (breathy, simultaneous, hard) and the build-up time of the first cycles

### Takeaway
Measured vibratory onset (first visible vibration to steady state) in normal speech is about 18–24 ms. Vocal attack time (VAT) is the lag between the rise of the sound-pressure and electroglottograph signals, and its norms exist (Roark et al. 2012). I could not retrieve VAT ms values, nor per-type values for breathy, balanced and hard onsets. This section is mostly gaps.

### Cited Findings
- **Vibratory onset time.** First visible vocal-fold vibration to steady-state amplitude periodicity (within 2 SD of steady state): adult females 21.03–21.30 ms (both values appear in the paper), adult males 23.56 ms, children 18.51 ms. Method: high-speed videoendoscopy at 4000 frames/s, audio at 50 kHz. Tokens were /hi.hi.hi/ at conversational pitch and loudness; /h/ was chosen to prevent hard glottal attacks. The paper also notes that "hard glottal attack, breathy voice, and balanced voice" can influence onset times [full text, HTML] — [PMC4930831](https://pmc.ncbi.nlm.nih.gov/articles/PMC4930831/)
- **VAT method and norms.** VAT is the cross-correlation lag between the sound-pressure and electroglottograph rise at phonation onset (Orlikoff et al. 2009). Norms come from 57 female and 55 male young adults (sustained /a/, "always", "hallways"). Females had shorter adjusted mean VAT than males. Watson et al. (2013) found shorter VAT at high F0 [abstract only; no ms values seen] — [Roark et al. 2012 abstract record](https://touroscholar.touro.edu/nymc_fac_pubs/1803)
- **Vocal onset time "as short as 36 ms"** (Orlikoff et al. 2009). Laryngostroboscopy is too slow for it; high-speed video is the standard [secondary: Richter, Echternach & Traser 2024] — [Richter et al. 2024, "Investigation Methods for Vocal Onset—A Historical Perspective", Bioengineering 11:989](https://www.mdpi.com/2306-5354/11/10/989)
- **Soft onset, film evidence.** In Fink's 16 frames/s films, vibration began within one 62.5 ms frame after a still, spindle-shaped glottis. Arytenoid glide from respiratory position to midline took about 250 ms. A pressure-signal phase lead rose from 0 to about 0.9 ms (about 10% of a cycle) over the onset [full text, HTML review] — [Biophysics of Voice Onset: A Comprehensive Overview (PMC11851932)](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC11851932/)
- **Unverified values (search summaries only).**
  - Ren et al.: mean VAT −0.25 ms with a glottal stop vs 3.19 ms without, in Mandarin cleft-palate speakers.
  - Shiba & Chhetri: phonation onset latency for /i/ about 106 ms (modal), 104 ms (breathy), 213 ms (pressed). These are adduction-to-acoustic latencies, not comparable to VAT.
  
  [unverified] — [search result listing](https://escholarship.org/content/qt940646xt/qt940646xt.pdf?t=rtyzlr)

### Inferences
- From the first glottal vibration to a steady-state vowel takes about 20 ms in speech. A sung vowel onset therefore has an inherent amplitude rise of at least this order, putting it in the "slow attack" class of the PAT literature. Defined at 3 ms precision, "vowel onset" has to name a criterion: first periodic cycle, an energy-threshold crossing, or the maximum energy slope. Those choices can differ by up to about 20 ms.
- A hard (glottal-stop) onset gives an abrupt start with a near-zero or negative VAT. A breathy onset is preceded by audible aspiration noise. Consonant start and vowel onset can therefore differ even for vowel-initial sung syllables.

### Gaps
- I did not retrieve per-type VAT values in ms (breathy, simultaneous, hard), Koike (1967), Hirose, Werner or Moore build-up times, or Roark 2012's mean VAT. These need the J. Voice full texts.
