# Benchmark on rendered stems, chart by deletion

**No public corpus pairs legally obtainable audio with human-made per-instrument charts at a useful scale, so a split-beatmap benchmark has to be built from music-transcription datasets, and only rendered multitracks carry note truth exact enough to score at 5 and 10 ms.** Neither research papers nor community setlists fill the gap: DDC's StepMania packs carry no audio-rights statement, ADTOF withholds its audio, osu!'s terms refuse AI use, YARG's 42-song full-band setlist is licensed "exclusively for YARG" ([Official-Setlist-Public](https://github.com/YARC-Official/Official-Setlist-Public)), and the only clean set found is eight Frets on Fire songs in Debian, with guitar charts and isolated guitar stems. The timing core should be Slakh2100 (CC BY 4.0; 2,100 songs, each with piano, guitar, bass and drums rendered from exact per-stem MIDI, but no vocals) and AAM (CC BY 4.0; 3,000 songs), once each instrument patch's attack delay is measured, with drums from STAR Drums and from E-GMD after the November 2026 audit's corrections, because **13.8% of E-GMD's test recordings sit more than 25 ms from their labels** despite a documented "within 2 ms" ([E-GMD audit](https://zenodo.org/records/24662153)). Real recordings with hand-corrected or DTW-aligned truth (RWC-P, CC BY-NC 4.0 since 2026; URMP, CC0; MDB Drums; GuitarSet; MAESTRO) hold at 20 and 50 ms, and no legal dataset gives exact vocal onsets inside a pop mix. The charting conventions to copy come from the Rock Band family, which gives each performer a part (five lanes by relative pitch contour, four pads plus a kick with cymbal and tom flags, or vocal pitch tubes) and whose Rock Band Network (RBN) rules derive Hard, Medium and Easy from Expert by deleting notes, shrinking chords and widening the gap after holds, never by moving a note, which is this team's own selector rule. The only research precedent for per-instrument charts from a mix, STRUM (May 2026), separates with htdemucs_6s and charts drums, bass, guitar, vocals and keys with per-stem detectors and rule-based lanes, but it scores at ±100 ms after fitting a per-song offset to its own ground truth ([STRUM](https://arxiv.org/html/2605.12135)), and no chart generator reports results at 5, 10, 20 and 50 ms. The team can start now with sources under its 5 GB download limit (BabySlakh, already local; AAM by HTTP byte range; the E-GMD audit table; the STAR Drums preview; GuitarSet, MAESTRO and URMP subsets; RWC-P; vocadito; the Frets on Fire packs) and should ask the human before pulling full-rate Slakh, STAR Drums' 181 GB archive or any third-party song audio.

## A. One MIDI data model gives every band instrument its own part

Rock Band, Guitar Hero, Clone Hero, YARG, Phase Shift and Frets on Fire all descend from Harmonix's `notes.mid` data model. **Each instrument part is its own MIDI track, and its four difficulties are stacked inside it as 12-semitone note blocks: Expert from MIDI 96, Hard from 84, Medium from 72 and Easy from 60.** Shared markers above these blocks flag solos (103), Star Power or Overdrive (116), fills and Big Rock Endings (120–124), and roll, tremolo and trill lanes (126–127) ([GGCF .mid 5-Fret Guitar](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Chart-File-Formats/mid-format/Tracks/5-Fret-Guitar.md)).

The community `.chart` format began in the Feedback editor and was later taken up by Moonscraper and Clone Hero. It stores the same structure as one `[<Difficulty><Instrument>]` section per part and tier, for example `[HardDrums]` ([GGCF .chart overview](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Chart-File-Formats/chart-format/Format-Overview.md); [GGCF history](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Chart-File-Formats/chart-format/Brief-History.md)). The `song.ini` file gives each part its own difficulty number: `diff_guitar`, `diff_bass`, `diff_drums`, `diff_keys` and `diff_vocals`, plus Pro, GH Live and harmony variants ([GGCF song.ini tags](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Chart-File-Formats/song-ini/Standard-Tags.md)). The most complete current specification is TheNathannator's GuitarGame_ChartFormats (GGCF), which covers the Clone Hero, Phase Shift and FoFiX variants ([GGCF index](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/index.md)).

| Part and track | Lanes or representation | Per-note flags | Source |
|---|---|---|---|
| Lead, bass, rhythm, co-op (`PART GUITAR`, `PART BASS`, `PART RHYTHM`, `PART GUITAR COOP`) | 5 frets (Expert 96–100) plus an open note (95, enabled only by `[ENHANCED_OPENS]`) | automatic HOPO, forced HOPO or strum (101/102), tap, sustain | [GGCF 5-fret](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Chart-File-Formats/mid-format/Tracks/5-Fret-Guitar.md) |
| GH Live parts (`PART GUITAR GHL` and siblings) | 6 frets (3 black, 3 white) plus open | as above | [GGCF 6-fret](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Chart-File-Formats/mid-format/Tracks/6-Fret-Guitar.md) |
| 5-lane keys (`PART KEYS`) | 5 lanes; HOPOs and trimmed sustains apply only when played on a guitar controller | sustain, extended sustains on a keyboard | [GGCF Rock Band guitar](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Implementation-Specific/Rock-Band/MIDI-Tracks/Guitar.md) |
| Drums (`PART DRUMS`) | 4 pads plus kick (Pro: cymbals by default, toms via markers 110–112), or GH 5-lane (3 drums, 2 cymbals) plus kick | accent and ghost (velocity 127/1), flam (109), 2x kick (95), roll lanes (126/127), fills (120–124) | [GGCF drums](https://thenathannator.github.io/GuitarGame_ChartFormats/Chart-File-Formats/mid-format/Tracks/Drums) |
| Vocals and harmonies (`PART VOCALS`, `HARM1`–`HARM3`) | pitch tubes on MIDI 36–84, one lyric syllable per note, grouped into phrases (105/106) | non-pitched (`#`, `^`), slide (`+`), percussion (96 playable, 97 audio only) | [GGCF vocals](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Chart-File-Formats/mid-format/Tracks/Vocals.md) |
| Pro Keys (`PART REAL_KEYS_X/H/M/E`, one track per tier) | 25 keys (MIDI 48–72), about 17 visible at a time, moved by range-shift notes | up to 4 notes at once, glissando (126), trill (127) | [GGCF Pro Keys](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Chart-File-Formats/mid-format/Tracks/Pro-Keys.md) |
| Pro Guitar and Bass (`PART REAL_GUITAR`, `_22`, `PART REAL_BASS`, `_22`) | strings and frets, 17- or 22-fret variants; not supported in user-authored RBN songs | not covered here | [GGCF Pro Guitar](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Chart-File-Formats/mid-format/Tracks/Pro-Guitar.md) |
| Phase Shift extensions | Real Keys: a full two-hand keyboard up to MIDI 108. Real Drums: open hi-hat, pedal and rimshot flags. `PART DANCE`: a 4-lane pad | not covered here | [GGCF Real Keys](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Implementation-Specific/Phase%20Shift/MIDI-Tracks/Real-Keys.md); [GGCF Real Drums](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Implementation-Specific/Phase%20Shift/MIDI-Tracks/Real-Drums.md); [GGCF Dance](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Implementation-Specific/Phase%20Shift/MIDI-Tracks/Dance.md) |

Two consequences follow for a split-chart system. First, **absolute pitch survives only in vocals and in the Pro and Real parts.** Every five-lane part discards pitch and keeps only relative motion, so pitch-to-lane mapping (section D) is the central design problem for pitched charts.

Second, the formats build in quantisation. Notes "are strum notes by default" and become HOPOs (hammer-ons and pull-offs) automatically when they are "close enough to the previous note". Modern `.mid` readers set that threshold at `(resolution/3)+1` ticks. The RBN docs use a 1/16 note instead, and say HOPOs "should not be forced on Medium or Easy". Sustains shorter than a 1/12 step are cut off, and Guitar Hero 1/2 and Rock Band snap notes within 10 ticks of each other into one chord ([GGCF 5-fret](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Chart-File-Formats/mid-format/Tracks/5-Fret-Guitar.md); [RBN Guitar and Bass](http://docs.c3universe.com/rbndocs/index.php?title=Guitar_and_Bass_Authoring)). An exporter to `.mid` or `.chart` therefore has to merge near-simultaneous events and quantise. The team's invariants allow both only inside an exporter.

Drums carry the richest per-note semantics. In Pro mode, "4-lane notes are cymbals by default ... Toms are marked using the tom marker notes". In GH 5-lane, red, blue and green are toms and yellow and orange are cymbals, and drum sustains stand in for rolls at "around 4 hits per second" ([GGCF drums](https://thenathannator.github.io/GuitarGame_ChartFormats/Chart-File-Formats/mid-format/Tracks/Drums)). The RBN kit template assigns the pads below. A "disco flip" mix event swaps red and yellow, so that fast two-handed hi-hats can sit on red ([RBN Drum Authoring](http://docs.c3universe.com/rbndocs/index.php?title=Drum_Authoring)).

| Pad | Kit pieces |
|---|---|
| Green | crash cymbal or floor tom |
| Blue | ride cymbal or second rack tom |
| Yellow | hi-hat or first rack tom |
| Red | snare |
| Orange pedal | kick |

Fortnite Festival (Harmonix, December 9, 2023) shows the model is still current. Every song has drums, lead, bass and vocals, each with a Pro option. "Easy, Medium, and Hard use four button inputs for notes. Expert uses five", and mic vocals "require the player to match the pitch" ([Wikipedia: Fortnite Festival](https://en.wikipedia.org/wiki/Fortnite_Festival)). YARG's organisation describes a game supporting guitar, drums, vocals, Pro Keys and more ([YARC-Official](https://github.com/YARC-Official)). Its exact instrument list as of December 2026 was not checked against official documentation.

### Rocksmith and keysounded games also chart one line at a time

Rocksmith 2014 charts real guitar with "three different development paths for lead, rhythm, and bass guitar". It left digital stores on October 20, 2023, when its music licences expired, and returned on December 19, 2024 as a remastered edition. The Rocksmith+ subscription launched in September 2022 ([Wikipedia: Rocksmith 2014](https://en.wikipedia.org/wiki/Rocksmith_2014)). Community authors reportedly write one maximum-difficulty chart per arrangement, then generate per-phrase difficulty levels with CustomsForge's Dynamic Difficulty Creator (snippet only; [CustomsForge](https://customsforge.com/topic/2863-dynamic-difficulty-creator/)).

Keysounded games take per-instrument charting furthest, because **every playable note is a slice of the song**. BMS is the open format modelled on beatmania IIDX. A `#WAVxx` sample placed on a key channel is "an audio object that the player should perform", while the same sample on channel 01 plays automatically as background. A `#RANK` header sets the judgement window ([BMS command memo](https://hitkey.nekokan.dyndns.info/cmds.htm), an author's memo rather than an official specification). The other channels are laid out as follows:

| Channels | Purpose |
|---|---|
| 11–15 and 18–19 | the seven keys |
| 16 | the turntable |
| 51–59 | long notes |
| 31–39 and 41–49 | invisible objects, not displayed or judged, that change the sound a key will play |

A BMS-to-`.chart` conversion maps ANOTHER, HYPER, NORMAL and BEGINNER to Expert, Hard, Medium and Easy, and keeps autoplay notes as a separate event type ([GGCF BMS conversions](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Chart-File-Formats/chart-format/Miscellaneous/BMS-Conversions.md)). IIDX itself uses seven keys and a turntable per side, with levels 1–12 ([Wikipedia: Beatmania IIDX](https://en.wikipedia.org/wiki/Beatmania_IIDX)). In a keysounded chart the charter decides which instrument lines are playable. That makes these games the nearest precedent for this team's "other" part. No primary source was found for O2Jam or DJMAX conventions.

### Whole-mix games still follow one audible layer

osu!mania, "originally made as an imitation of the Beatmania style", requires that "every note should correlate to a sound present in the music". It sets minimums of 28 ms for held notes and 35 ms between objects, and caps simultaneous notes at six up to the Insane tier ([osu! wiki](https://osu.ppy.sh/wiki/en/Game_mode/osu%21mania); [osu!mania ranking criteria](https://osu.ppy.sh/wiki/en/Ranking_criteria/osu%21mania)). osu!taiko requires that "every note must be clearly assignable to a musical layer" and that "players should be able to discern what part of the song is being followed". Heavier, lower tones become don and lighter, higher ones kat ([osu!taiko ranking criteria](https://osu.ppy.sh/wiki/en/Ranking_criteria/osu%21taiko)).

Beat Saber mappers "place blocks on one or more of the main instruments in the song: the drum beat, lead instrument, bass, synths, or even vocals". They rarely need precision finer than a quarter beat, "including mapping to vocals", and use double hits for "two different instruments hitting on the same beat" ([BSMG: Basic Mapping](https://bsmg.wiki/mapping/basic-mapping.html)). In DDR, "every DDR step corresponds to an onset", though not every onset gets a step. 84% of DDR steps are single arrows, and lower difficulties "are not strict subsets of the higher difficulty charts" ([Donahue et al., DDC](https://arxiv.org/abs/1703.06891)).

So even single-chart games follow one layer at a time. Per-instrument onset streams therefore help whole-mix charts too, provided switches between layers stay deliberate and audible. The team's optional "lead" chart should follow the same rule.

## D. Rock Band Network rules turn one performer's part into four tiers by deletion

The one widely used, near-official rulebook is Harmonix's Rock Band Network authoring documentation from the RB3 era (about 2010–2013). It now survives only in community mirrors. The copy used here, from the Customs Creators Collective (C3), was readable only over plain HTTP because its certificate has expired, and it marks community additions as "C3 note" ([RBN Authoring index](http://docs.c3universe.com/rbndocs/index.php?title=Authoring)).

### Guitar, bass, drums and vocals are universal; "other" has no part

Every band game reviewed, from Rock Band to Fortnite Festival, charts guitar, bass, drums and vocals. The RB3-era docs add 5-lane and Pro keys. The Guitar Hero lineage and the custom formats add rhythm and co-op guitar, six-fret parts and Pro modes ([RBN Authoring index](http://docs.c3universe.com/rbndocs/index.php?title=Authoring); [GGCF index](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/index.md)). **No game has an "other" part.** Synth, horn and string lines get a lane only when folded into guitar or keys.

The RBN rules make each chart follow one performer. For guitar, "Only author one guitar part at once", although a chart may "jump back and forth between guitarists to highlight the most fun/interesting parts, but you can only do one at a time", which is exactly the idea behind the team's optional lead chart. For drums, "Only author one drum track at a time". For vocals, "Author the most prominent part, not just the hardest part", and "Choose the part that you would sing if you were singing along with the song on the radio" ([RBN Common Authoring Mistakes](http://docs.c3universe.com/rbndocs/index.php?title=Common_Authoring_Mistakes); [RBN Vocal Authoring](http://docs.c3universe.com/rbndocs/index.php?title=Vocal_Authoring)).

Audibility decides the rest. "Bring up the bass in the mix ... This game isn't fun to play if you can't hear what you're playing," and ghost taps that cannot be heard in the full mix are dropped ([RBN Common Authoring Mistakes](http://docs.c3universe.com/rbndocs/index.php?title=Common_Authoring_Mistakes); [RBN Drum Authoring](http://docs.c3universe.com/rbndocs/index.php?title=Drum_Authoring)). Charters work from stems ("Solo and listen to each stream"), and fall back to "a high quality mp3 file" when they have none ([RBN Drum Authoring](http://docs.c3universe.com/rbndocs/index.php?title=Drum_Authoring); [RBN Authoring index](http://docs.c3universe.com/rbndocs/index.php?title=Authoring)). In this pipeline, the separation stage does that job.

Community data show the same priorities. STRUM could not report keys because too few benchmark songs had keys charted ([STRUM](https://arxiv.org/html/2605.12135)), and Clone Hero charts "follow a single instrument part, usually guitar" ([An et al. 2026](https://arxiv.org/html/2610.14955)). No source explains why particular instruments were left out, beyond the one-performer rule and controller limits.

### Pitch reaches lanes through relative contour, not absolute pitch

Expert "should be, rhythmically, a literal transcription of the actual guitar performance". It is quantised "usually to 16th notes" and should never be "intentionally harder than the actual guitar part". Pitch then reaches the five frets by contour. Charters should keep "the same gems representing the same notes" and the same shapes for the same chords, an ideal the page admits is "often impossible as many songs have more than 5 notes and 7 basic chords". When the two conflict, motion wins: "preserve melodic motion even if it means breaking consistency", and keep chord motion ordered, since "a Red/Blue chord is going to be higher in pitch than a Green/Yellow chord". Long runs wrap through patterns such as green/red/yellow, then red/yellow/blue, then yellow/blue/orange. Bass is mapped "each section separately", because "bassists will often change registers" ([RBN Guitar and Bass](http://docs.c3universe.com/rbndocs/index.php?title=Guitar_and_Bass_Authoring)). Muted chords, chord accents and percussive strums become "the lowest note of the nearest chord" ([RBN Common Authoring Mistakes](http://docs.c3universe.com/rbndocs/index.php?title=Common_Authoring_Mistakes)).

Automatic systems follow the same idea. STRUM maps guitar and bass with "a rule-based 5-fret mapper conditioned on the running tonic estimate", and gives keys lanes by relative pitch in a sliding window ([STRUM](https://arxiv.org/html/2605.12135)). midi-ch "prefers higher notes" when it merges tracks ([midi-ch](https://github.com/EFHIII/midi-ch)). audio2chart skips pitch mapping altogether and learns 63 fret-combination tokens ([audio2chart](https://arxiv.org/html/2511.03337v1)).

### Chords shrink and holds need more room at each lower tier

Chords are graded by shape. Two-lane shapes serve "bar and power chords". Shapes spanning all five lanes are "only allowed on expert, and ... as sparingly as possible", and each lower tier removes shapes until "there are no chords in easy" ([RBN Guitar and Bass](http://docs.c3universe.com/rbndocs/index.php?title=Guitar_and_Bass_Authoring)). Keys are graded by chord size and span in semitones ([RBN Pro Keyboard](http://docs.c3universe.com/rbndocs/index.php?title=Pro_Keyboard_Authoring)), and drums by the number of limbs ([RBN Drum Authoring](http://docs.c3universe.com/rbndocs/index.php?title=Drum_Authoring)). 5-lane keys are the exception to lane narrowing: "every color is permitted on every difficulty" because "the hand never shifts" ([RBN 5-Lane Keyboard](http://docs.c3universe.com/rbndocs/index.php?title=5_Lane_Keyboard_Authoring)).

Holds must pass a playability test: "If you can't reasonably be expected to whammy a note, it probably shouldn't be a sustain" ([RBN Common Authoring Mistakes](http://docs.c3universe.com/rbndocs/index.php?title=Common_Authoring_Mistakes)). Guitar holds start only above a tempo-dependent length, the gap required before the next note widens at each lower tier, and tails that become too short turn into plain notes ([RBN Guitar and Bass](http://docs.c3universe.com/rbndocs/index.php?title=Guitar_and_Bass_Authoring)). Sustained keyboard chords need an 8th-note gap before the next note, because they "are usually held by a sustain pedal". Where the stem still mutes between notes, the gap grows with tempo, from a 16th at 60 BPM or below to a dotted quarter at 240 BPM and above ([RBN 5-Lane Keyboard](http://docs.c3universe.com/rbndocs/index.php?title=5_Lane_Keyboard_Authoring)).

Drums have no holds. Rolls and cymbal swells go into one- or two-pad roll lanes, used only when "the drummer is playing way too fast on one pad". Trill and tremolo lanes keep scoring "as long as the player is strumming or alternating at 160ms or faster" ([RBN Drum Authoring](http://docs.c3universe.com/rbndocs/index.php?title=Drum_Authoring); [RBN Guitar and Bass](http://docs.c3universe.com/rbndocs/index.php?title=Guitar_and_Bass_Authoring)).

Vocal tubes exclude leading and trailing consonants. The rule is "Make note-on timing very accurate ... note-off timing is less so", so **a vocal note starts at the vowel**. A gap separates notes, and a `+` slide carries a legato pitch change ([RBN Vocal Authoring](http://docs.c3universe.com/rbndocs/index.php?title=Vocal_Authoring)). osu!mania instead sets tiered minimum hold lengths: one beat on Easy, half a beat on Normal and a quarter beat on Hard ([osu!mania ranking criteria](https://osu.ppy.sh/wiki/en/Ranking_criteria/osu%21mania)).

The RBN numbers are summarised below. They are written as note values, so they convert exactly onto a rational tempo map.

| RBN rule | Expert | Hard | Medium | Easy |
|---|---|---|---|---|
| Five-lane focus | 5 lanes | 5 lanes | 4 (green to blue; orange rare) | 3 (green, red, yellow; blue and orange rare) |
| Guitar and bass chords | up to 3 notes; no green+orange inside a 3-note chord | 2 notes; no green+orange (green+blue and red+orange allowed) | 2 notes; no green+blue, green+orange or red+orange | none |
| Guitar and bass density | literal, quantised to 16ths | drop motion of a 16th or faster; above 160 BPM remove every fourth note per half bar | strong quarter notes | about half notes |
| Guitar and bass holds | only notes longer than a dotted 8th (over 100 BPM) or an 8th (under); gap after a tail at least 1/32, 1/16 standard | as Expert | tails pulled back an 8th, leaving about a quarter note | pulled back a further 16th, leaving at least a quarter note |
| 5-lane keys chords and spacing | up to 3 notes | 3-note chords allowed | no 3-note chords; a quarter note between chords | no chords; half-note spacing |
| Pro Keys chords, spans and jumps | up to 4 notes within 12 semitones | 2–3 notes within 11; avoid jumps over a 7th | 2 notes within 9; avoid jumps over a 6th; a quarter note between gems | single notes; avoid jumps over a 5th; about a half note between gems |
| Drums | literal | kicks thinned to halfway between Medium and Expert; no 16th rolls at 140 BPM or more; 8th-note streams up to about 170 BPM | no kick or snare between hi-hat gems; at most 2 limbs; right hand on quarter notes at 140 BPM or more; kicks on quarter notes above 100–110 BPM; no off-beat kicks; a kick under each downbeat crash | never a kick with another gem; two-hand or kick-and-snare grooves; one kick per bar at 170 BPM or more |
| Vocals | authored once, unquantised; tiers change only pitch and timing leniency | same chart | same chart | same chart |

Sources: [RBN Guitar and Bass](http://docs.c3universe.com/rbndocs/index.php?title=Guitar_and_Bass_Authoring), [RBN Common Authoring Mistakes](http://docs.c3universe.com/rbndocs/index.php?title=Common_Authoring_Mistakes), [RBN 5-Lane Keyboard](http://docs.c3universe.com/rbndocs/index.php?title=5_Lane_Keyboard_Authoring), [RBN Pro Keyboard](http://docs.c3universe.com/rbndocs/index.php?title=Pro_Keyboard_Authoring), [RBN Drum Authoring](http://docs.c3universe.com/rbndocs/index.php?title=Drum_Authoring), [RBN Vocal Authoring](http://docs.c3universe.com/rbndocs/index.php?title=Vocal_Authoring).

### Difficulty is reduced by deletion and rated per instrument

The core reduction rule is **remove, never move**: "When a note is removed during difficulty reduction, the preceding note or chord should never be dragged out to fill the empty space ... the space is just as important as the notes." Hard is "the 'reasonable' version of expert", which an expert player should be able to 100% "with only a minimal amount of practice". Every Expert chord carries into Hard unless it stands for harmony guitars or harmonics ([RBN Guitar and Bass](http://docs.c3universe.com/rbndocs/index.php?title=Guitar_and_Bass_Authoring)).

Traditions differ on lanes. RBN requires that "for each lane (color) that you use in Expert, you must use at least one gem of the same color in all the other difficulties". Guitar Hero II-era community practice instead drops orange on Medium and keeps Easy on green, red and yellow only ([RBN Guitar and Bass](http://docs.c3universe.com/rbndocs/index.php?title=Guitar_and_Bass_Authoring); [mariteaux](https://mariteaux.somnolescent.net/modding/guitar-hero/tutorials/authoring-lower-difficulties/)). On Easy drums, "the snare drum and crash cymbal are always more important than the kick drum" ([RBN Common Authoring Mistakes](http://docs.c3universe.com/rbndocs/index.php?title=Common_Authoring_Mistakes)). Vocals are not reduced at all: "The different difficulties change the leniency of the pitch detection system" ([RBN Vocal Authoring](http://docs.c3universe.com/rbndocs/index.php?title=Vocal_Authoring)).

Other games reduce more gently. Beat Saber mappers cut note density "by approximately 20%" per difficulty ([BSMG: Downmapping](https://bsmg.wiki/mapping/downmapping.html)). osu!mania Easy is "mostly 1/1, occasional 1/2" ([osu!mania ranking criteria](https://osu.ppy.sh/wiki/en/Ranking_criteria/osu%21mania)), and the easiest osu!taiko tier keeps notes at least half a beat apart ([osu!taiko ranking criteria](https://osu.ppy.sh/wiki/en/Ranking_criteria/osu%21taiko)). DDR beginner charts "contain only quarter notes and eighth notes" ([DDC](https://ar5iv.labs.arxiv.org/html/1703.06891)).

**In practice, lower tiers come from rules, not learning.** Every community tool found derives them from Expert: C3's CAT tools for drums ([RBN Drum Authoring](http://docs.c3universe.com/rbndocs/index.php?title=Drum_Authoring)), EasyChartGenerator ([GitHub](https://github.com/eerovil/EasyChartGenerator)) and midi-ch. midi-ch uses five frets on Expert and Hard, four on Medium and three on Easy, and drops notes above a notes-per-second cap ([midi-ch](https://github.com/EFHIII/midi-ch)). Learned placement is weakest exactly here. DDC's model scores an F-score of 0.844 on Fraxtil's hardest charts but 0.389 on its easiest ([DDC](https://ar5iv.labs.arxiv.org/html/1703.06891)), and GOCT "fails on very low-difficulty" Fraxtil and ITG charts ([GOCT](https://arxiv.org/html/2311.13687v1)).

Ratings are per instrument. Rock Band's Magma tool gives each part one of six named tiers (Warmup to Nightmare) or an Impossible "devil" tier, and "the band difficulty rating should usually be an average of the other parts" ([RBN Magma](http://docs.c3universe.com/rbndocs/index.php?title=Magma)). Custom songs store one `diff_*` number per part ([GGCF song.ini tags](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Chart-File-Formats/song-ini/Standard-Tags.md)). Rock Band's numeric thresholds are undocumented; a forum reverse-engineering puts a hidden per-instrument rank at about 80–600 (snippet only; [RGW](https://rhythmgamingworld.com/?p=389059)). Density gives usable anchors instead: DDC's easiest charts average under one step per second and its hardest more than seven ([DDC](https://ar5iv.labs.arxiv.org/html/1703.06891)).

A few RBN practices change timing, so they cannot run in a selector that only chooses among measured events. These are quantising to a 16th grid, writing a pitch bend as a grace gem one button lower, giving block harmonies identical timing "even if the timing in the audio is not exactly the same", adding an optional extra Easy kick "on a quarter or eighth note grid", and rewriting chord pickups as the next chord's root ([RBN Guitar and Bass](http://docs.c3universe.com/rbndocs/index.php?title=Guitar_and_Bass_Authoring); [RBN Harmony Authoring](http://docs.c3universe.com/rbndocs/index.php?title=Harmony_Authoring); [RBN Common Authoring Mistakes](http://docs.c3universe.com/rbndocs/index.php?title=Common_Authoring_Mistakes)). They belong in exporters or nowhere.

## B. Only STRUM charts each instrument from a mix, and it scores at ±100 ms

Nearly every learned generator produces one whole-mix chart per difficulty for one game. **Dance Dance Convolution (DDC, ICML 2017) set the template.** A step-placement network decides when steps occur: a C-LSTM over multi-timescale log-mel frames, conditioned on difficulty and peak-picked with a per-difficulty threshold. A step-selection language model then decides which arrows to use ([DDC full text](https://ar5iv.labs.arxiv.org/html/1703.06891)).

DDC trained on two StepMania pack collections: Fraxtil (90 songs, 450 charts) and In The Groove (133 songs, 652 charts). Its repository rebuilds them from the original pack downloads and says nothing about audio rights ([DDC repo](https://github.com/chrisdonahue/ddc)). Placement scored a micro F-score of 0.756 on Fraxtil at ±20 ms, on a 10 ms frame grid.

DDC's split maps directly onto this team's lattice and selector, except that the team measures placement with detectors instead of learning it from human charts. Its numbers also show how fragile cross-paper comparison is: re-implementations under other protocols scored DDC at 0.5797 ([DDCL](https://arxiv.org/html/2507.01644v1)) and 0.5006 ([ITGPT](https://arxiv.org/html/2607.14148v1)).

The successors refine the same whole-mix target. GenéLive!, trained on proprietary KLab charts, adds a beat-guide input. It reaches F1 0.8019 at ±50 ms against DDC's 0.7514, and in production it cut chart creation from about 40 to about 20 hours per song ([GenéLive!](https://ar5iv.labs.arxiv.org/html/2202.12823)). DDCL, ITGPT and the osu!mania model GOCT work on a beat grid of 48 positions per beat ([DDCL](https://arxiv.org/html/2507.01644v1); [ITGPT](https://arxiv.org/html/2607.14148v1); [GOCT](https://arxiv.org/html/2311.13687v1)). AutoOsu takes beat number and phase from a tempo and first downbeat entered by hand ([AutoOsu](https://issyun.github.io/autoosu/AutoOsu-extended-abstract.pdf)). GOCT's ablation shows how much of the gain comes from the grid: beat alignment raised its 8th-note F1 at 30 ms from 70.0 to 87.9 ([GOCT](https://arxiv.org/html/2311.13687v1)). **Grid formulations quantise by construction, so their own metric cannot see timing error smaller than a grid step.** That is the opposite of this team's rule that nothing is quantised outside exporters.

Community tools publish no metrics. Mapperatorinator is a 219M-parameter Whisper-style model trained for about 5,700 GPU-hours on CUDA or ROCm hardware, and it ships only a `calc_fid.py` file ([Mapperatorinator](https://github.com/OliBomby/Mapperatorinator)). Its default training data redistribute copyrighted audio "for research purposes only" ([project-riz/osu-beatmaps](https://huggingface.co/datasets/project-riz/osu-beatmaps)). osumapper, BeatLearning, Beat Sage, DeepSaber and InfernoSaber report no quantitative evaluation either ([osumapper](https://github.com/kotritrona/osumapper); [BeatLearning](https://github.com/sedthh/BeatLearning); [Beat Sage](https://uploadvr.com/beat-sage-ai-beat-saber-custom/); [DeepSaber](https://github.com/oxai/deepsaber); [InfernoSaber](https://github.com/fred-brenner/InfernoSaber---BeatSaber-Automapper)). None of these works reports CPU inference times.

Guitar-game generation has two arXiv papers. **audio2chart** (November 2025) decodes 63 five-fret-plus-open chord tokens on a 20 or 40 ms grid. It trains on about 10,000 audio/chart pairs "from the online community" without stating their source or licence, and reports token accuracy (0.761 on non-pad tokens) rather than millisecond F1 ([audio2chart](https://arxiv.org/html/2511.03337v1)).

**STRUM** (May 2026) is the closest analogue to split beatmaps. At inference it separates the mix "once with htdemucs_6s into six stems" and runs one chain per instrument ([STRUM](https://arxiv.org/html/2605.12135)):

| Instrument | STRUM chain |
|---|---|
| Drums | two-stage onset CRNN; a six-model ensemble over seven Clone Hero drum classes; a drum-stem energy arbiter; a tom-refinement CNN; five rule-based heuristics |
| Guitar and bass | onset CRNN, pYIN pitch, and "a rule-based 5-fret mapper conditioned on the running tonic estimate" |
| Vocals | Whisper word timestamps, with pYIN aligned to word boundaries by DTW and quantised to semitones |
| Keys | librosa onsets and `piptrack`, lanes by relative pitch in a sliding window, plus a separate Pro Keys pass at full chromatic resolution |

Code, weights, benchmark manifest and evaluator are MIT-licensed. STRUM generates no difficulty tiers. Its training data are described only as "charts that volunteers authored", with no sizes and no audio licence.

On 29 songs (30 announced, one dropped by a drum-stem energy check), STRUM reports F1 of 0.838 for drums, 0.694 for bass, 0.651 for guitar and 0.539 for vocals. These scores use **±100 ms matching after a per-song offset search (±200 ms in 10 ms steps)**. The search picks the offset that maximises drums F1 against the same ground truth, then applies it to every instrument. That hides any global bias and can inflate scores. The paper also shows how loose its reference is: "Only 89.0% of ground-truth events lie within ±100 ms of any audio onset peak." STRUM is a design reference whose architecture mirrors this project's, not a timing benchmark.

A third model, tab-hero, covers lead, bass, rhythm and keys at four difficulties. It recommends HTDemucs for mixed audio and reports only validation loss ([tab-hero](https://huggingface.co/MattGroho/tab-hero/blob/main/README.md)).

Two instrument-specific lines matter more than their size suggests. **ADTOF** turned 359 hours of crowdsourced Rock Band, Phase Shift and Clone Hero drum charts into training data for drum transcription. It maps the pads to five classes (kick, snare, toms, hi-hat, and cymbal plus ride), and notes that the red pad is ambiguous because of the disco flip ([Zehren et al. 2023](https://www.mdpi.com/2624-6120/4/4/42)). Its authors found that models "require the annotations to be roughly within 10 ms from the actual onset, whereas we usually witnessed discrepancies around 50 ms" ([ADTOF 2021](https://zenodo.org/records/5624527/files/000102.pdf)). Beat-based realignment improved chart timing "from about 40 ms to about 20 ms" ([Zehren et al. 2023](https://www.mdpi.com/2624-6120/4/4/42)).

**GenerationMania** is the only instrument-aware learned charting work found. For BMS charts, it sorts keysounded samples into 27 instrument categories and decides which events are playable. Its features include per-class "playable" probabilities over windows of 2, 4, 8, 16 and 32 beats. On BOF2011 (366 songs, 1,454 charts) it reaches F1 0.700, against 0.472 for a baseline that marks every event playable. Lane placement was not evaluated ([GenerationMania](https://ar5iv.labs.arxiv.org/html/1806.11170)).

An October 2026 transfer study shows that per-instrument charts are a different target. Adding Clone Hero lead-guitar charts to osu!mania training lowered mania onset F1 from 0.728 to 0.707, while adding the other osu! modes raised it to 0.738 ([An et al. 2026](https://arxiv.org/html/2610.14955)). Statistics learned from DDR or osu! corpora should not be assumed to transfer to split charts. Apart from STRUM, and tab-hero's recommendation to separate first, no work separates sources before charting, and none measures how separation quality affects chart quality.

| System | Target and instrument awareness | Data; audio distributable? | Timing criterion; headline result | Human evaluation |
|---|---|---|---|---|
| [DDC](https://ar5iv.labs.arxiv.org/html/1703.06891) (2017) | DDR, whole mix; placement then selection | Fraxtil and ITG packs, 223 songs; no audio-rights statement | ±20 ms on 10 ms frames; F 0.756, but 0.389 on the easiest charts | demo survey, n = 22, mean 3.87 of 5 |
| [TaikoNation](https://ar5iv.labs.arxiv.org/html/2107.12506) (2021) | osu!taiko, whole mix | about 100 osu! charts with osu! audio | 23 ms steps, agreement within ±1 step; pattern-space metrics | none |
| [GenéLive!](https://ar5iv.labs.arxiv.org/html/2202.12823) (2023) | Love Live!, placement only | proprietary KLab charts plus Fraxtil and ITG | ±50 ms; F1 0.8019 vs DDC 0.7514 | production: about 40 h to 20 h per song; 21 of 22 notes kept in an example |
| [DDCL](https://arxiv.org/html/2507.01644v1), [ITGPT](https://arxiv.org/html/2607.14148v1) | ITG, on a beat grid | expanded Fraxtil, up to 253 songs | 48 positions per beat; F1 0.7801 (ITGPT) | none reported |
| [AutoOsu](https://issyun.github.io/autoosu/AutoOsu-extended-abstract.pdf), [GOCT](https://arxiv.org/html/2311.13687v1) | osu!mania 4K | 400 songs, 1,126 charts (AutoOsu, released with its code); 6,781 charts on 2,004 songs (GOCT) | perplexity; micro-F1 with a 30 ms ablation | none |
| [Transfer study](https://arxiv.org/html/2610.14955) (2026) | osu! modes and Clone Hero lead guitar | osu! sets via a community mirror; 2,782 Chorus Encore songs | 25 ms onset and event F1 | none |
| Mapperatorinator, osumapper, BeatLearning | osu!, whole mix | copyrighted audio, "research purposes only" (Mapperatorinator) | none published | none |
| Beat Sage, DeepSaber, InfernoSaber | Beat Saber, whole mix | community maps | none published | none |
| [audio2chart](https://arxiv.org/html/2511.03337v1) (2025) | GH/CH 5-fret chords; lead, bass, drums, keys | about 10,000 pairs; source and licence unstated | 20/40 ms token grid; non-pad accuracy 0.761 | none |
| [STRUM](https://arxiv.org/html/2605.12135) (2026) | Clone Hero drums, bass, guitar, vocals, keys from htdemucs_6s stems | volunteer charts; no sizes or licence; manifest and evaluator released | ±100 ms after a per-song offset search; F1 0.838 (drums) to 0.539 (vocals) | none |
| [GenerationMania](https://ar5iv.labs.arxiv.org/html/1806.11170) (2018) | BMS keysounds, 27 instrument classes | BOF2011, 366 songs; no licence | playable-event F1 0.700; no timing metric | none |
| [ADTOF](https://www.mdpi.com/2624-6120/4/4/42) (2021, 2023) | drum transcription from game charts | 359 h; audio withheld | 50 ms F-measure; labels about 40 ms raw, 20 ms realigned | not applicable |
| [ChartGenEval](https://arxiv.org/html/2607.12857) (2026) | evaluation framework, Taiko charts | 333 test charts, community audio | 6 ms clean rate; 6/12/18 ms diagnostics; phase offset | none |

### Evaluation uses one tolerance per paper, and ChartGenEval shows why that misleads

Each paper picks one tolerance, and the choices span more than an order of magnitude:

| Tolerance | Used by |
|---|---|
| 6 ms | ChartGenEval's timing clean rate |
| ±20 ms | DDC |
| 23 ms steps | TaikoNation |
| 25 ms | the 2026 transfer study |
| 30 ms | GOCT's ablation |
| ±50 ms | GenéLive! and ADTOF |
| ±100 ms | STRUM |
| no millisecond window | DDCL, ITGPT and audio2chart, which use beat or token grids |

([ChartGenEval](https://arxiv.org/html/2607.12857))

The de facto standard, mir_eval's transcription default, is 50 ms ([mir_eval](https://github.com/mir-evaluation/mir_eval/blob/main/mir_eval/transcription.py)). **No chart-generation paper reports results at several tolerances such as 5/10/20/50 ms.** The one sweep across tolerances found, ADTOF's, was used to estimate label precision.

ChartGenEval (July 2026) is the only framework built for chart generation, and it argues for separate signals, each with its own job. Timing is anchored to the official chart's authored tempo grid, never to its notes, and reported as a 6 ms clean rate, a 99th-percentile error and a grid-phase offset. These sit alongside measures of transition familiarity, n-gram typicality, note-rate fit and density spikes.

Its corruption tests expose three pitfalls. **Chart-only statistics cannot see a global shift**: under 15–60 ms shifts, no chart-only output moved more than 0.03 human standard deviations, while the phase estimator recovered at least 169 of 170 shifts to within 3 ms. **Perplexity rewards blandness**, falling 37% when patterns were rewritten toward common ones. **Self-similarity rewards looping**, rising 62% when a chart collapsed into a loop. Reference-note F-scores also "treat valid alternatives as errors", so they measure reconstruction rather than design ([ChartGenEval](https://arxiv.org/html/2607.12857)). Class imbalance adds another trap: audio2chart's unconditional model wins full-sequence accuracy (0.952 against 0.905) only because empty frames are easy to predict ([audio2chart](https://arxiv.org/html/2511.03337v1)).

Human evaluation is rare. DDC ran a self-selected survey. GenéLive! measured authoring time and the notes artists kept, added and deleted, and scored precision 0.72 and recall 0.91 against the artist-finalised chart; it is the most informative design found ([GenéLive!](https://ar5iv.labs.arxiv.org/html/2202.12823)). The Mania Archetype work drew on interviews whose details were unavailable ([Mania Archetype](https://openaccess.cms-conferences.org/publications/book/978-1-964867-13-7/article/978-1-964867-13-7_19)). TaikoNation, GenerationMania, STRUM, audio2chart and ChartGenEval ran no human study. No study links onset F1 to how players judge a chart.

## C. Exact per-instrument truth exists only for rendered audio; real recordings hold at 20–50 ms

### Eight songs make up the legally clean rhythm-game chart supply

Human per-instrument charts with legal audio barely exist. **The only verified clean source is two Frets on Fire song packs in Debian main: four Muldjord songs under CC BY-SA 3.0 and four Sectoid songs under the Expat (MIT) licence.** Each song ships a human-made `notes.mid` guitar chart, an isolated `guitar.ogg` stem and a `song.ogg` backing track ([Muldjord copyright](https://metadata.ftp-master.debian.org/changelogs/main/f/fretsonfire-songs-muldjord/fretsonfire-songs-muldjord_2.dfsg-5_copyright); [Muldjord files](https://packages.debian.org/sid/all/fretsonfire-songs-muldjord/filelist); [Sectoid copyright](https://metadata.ftp-master.debian.org/changelogs/main/f/fretsonfire-songs-sectoid/fretsonfire-songs-sectoid_1.dfsg-6_copyright); [Sectoid files](https://packages.debian.org/sid/all/fretsonfire-songs-sectoid/filelist)).

Every richer source fails on rights or terms. YARG's Official Setlist is "full-band full-difficulty", but "Musicians gave permission to use these songs in YARG specifically" ([official.json](https://raw.githubusercontent.com/YARC-Official/Official-Setlist-Public/master/setlists/official.json); [Official-Setlist-Public](https://github.com/YARC-Official/Official-Setlist-Public)). osu! Featured Artist music is licensed for "usage within the game, related website and video content", and downloads need a logged-in account with an hourly quota. Both the osu! API terms and the data.ppy.sh dumps tell AI agents to "cease and desist", and rule out model training and mass fetching ([osu! music licensing](https://osu.ppy.sh/legal/en/Music_licensing); [BeatmapsetsController](https://github.com/ppy/osu-web/blob/master/app/Http/Controllers/BeatmapsetsController.php); [osu! API](https://osu.ppy.sh/docs/index.html); [data.ppy.sh licence](https://data.ppy.sh/LICENCE.txt)). Those notices also ask AI agents not to suggest asking osu! for permission, so this report does not.

The research papers' chart sets ship no audio with a usable licence either. DDC rebuilds its packs from the original downloads, and ADTOF releases spectrograms only. STRUM releases a 29-song benchmark manifest whose audio sources were not inspected. audio2chart does not name its source, and the transfer study draws on Chorus Encore, a community index whose terms were not read ([DDC repo](https://github.com/chrisdonahue/ddc); [ADTOF](https://github.com/MZehren/ADTOF); [STRUM](https://arxiv.org/html/2605.12135); [An et al. 2026](https://arxiv.org/html/2610.14955)). BMS event packages are keysounded, so their onset truth would be nearly sample-exact, but no licence or redistribution terms were found for any package ([GenerationMania repo](https://github.com/xxbidiao/GenerationMania)).

That leaves custom charts of Creative Commons songs, assembled one song at a time. RhythmVerse "does not host content", and its copyright policy "covers game content ... not music" ([RhythmVerse](https://rhythmverse.co/copyright_policy)).

| Source | Charts | Songs | Audio basis | Verdict for a private benchmark |
|---|---|---|---|---|
| [Frets on Fire packs in Debian](https://tracker.debian.org/pkg/fretsonfire-songs-muldjord) | 5-fret guitar `notes.mid`, isolated `guitar.ogg`, backing `song.ogg` | 8 | CC BY-SA 3.0; Expat | usable now; guitar only |
| [YARG Official Setlist](https://github.com/YARC-Official/Official-Setlist-Public) | full band, full difficulty (instruments per song not checked) | 42 in the July 2024 manifest | artists' permission for YARG only | excluded without written permission |
| CC-song customs via [RhythmVerse](https://rhythmverse.co/copyright_policy), Chorus Encore and similar indexes | per instrument | unknown | each song's CC licence (avoid ND); chart files rarely licensed | case by case |
| [STRUM benchmark](https://arxiv.org/html/2605.12135) | Clone Hero, five instruments | 29 | manifest released (MIT); audio source not inspected | inspect the manifest before deciding |
| [osu! Featured Artists](https://osu.ppy.sh/legal/en/Music_licensing) | key lanes, whole mix | not counted | licensed to osu! | excluded |
| BMS events ([BOF2011](https://github.com/xxbidiao/GenerationMania)) | keysounded, every instrument as samples | 366 | per-event and per-artist terms not found | possible from official venues after reading each package's terms |
| [DDC packs](https://github.com/chrisdonahue/ddc) | single dance chart | 223 | no rights statement | excluded |
| [ADTOF](https://github.com/MZehren/ADTOF) | drums taken from game charts | 359 h | audio withheld | not usable as audio input |
| [project-riz/osu-beatmaps](https://huggingface.co/datasets/project-riz/osu-beatmaps); [Taiko-1000](https://huggingface.co/datasets/JacobLinCool/taiko-1000-parsed-clean) (snippet) | key lanes; Taiko | 213,068 beatmaps; about 1,000 songs | copyrighted, research only | excluded |

Human charts also need care before they serve as references at 5 or 10 ms, because each format has its own offset convention:

| Format | Offset convention |
|---|---|
| `.chart` | `[Song] Offset` is in seconds, and "a higher value makes the audio start sooner" |
| `song.ini` | `delay` is in milliseconds, "higher = later notes"; listed as not recommended |
| osu! | note times count milliseconds from the start of the audio; `AudioLeadIn` only pads silence; lazer adds 24 ms to maps of format v4 and older |
| StepMania | ITG-synced packs reportedly carry a +9 ms bias (snippet only) |

([GGCF .chart](https://thenathannator.github.io/GuitarGame_ChartFormats/Chart-File-Formats/chart-format/Format-Overview); [GGCF song.ini tags](https://thenathannator.github.io/GuitarGame_ChartFormats/Chart-File-Formats/song-ini/Standard-Tags); [osu! file format](https://osu.ppy.sh/wiki/en/Client/File_formats/osu_%28file_format%29); [lazer decoder](https://github.com/ppy/osu/blob/master/osu.Game/Beatmaps/Formats/LegacyBeatmapDecoder.cs); [simfile-mods](https://awesome.ecosyste.ms/projects/github.com%2Fedward-ly%2Fsimfile-mods))

Humans also place notes early: osu! user beat annotations "tend to occur slightly ahead of the beat onset times predicted by madmom" ([Osu2MIR](https://arxiv.org/html/2509.12667v1)). A human chart is best treated as a backend whose bias has not been measured, and scored as agreement rather than accuracy.

### Truth precision falls along a ladder from rendered to crowdsourced

How a dataset's note times were made puts it on one of five rungs. Only the top two support scoring at 5 and 10 ms.

**Rendered audio is exact by construction, up to each instrument patch's attack delay.** Slakh's `SXX.mid` is "the exact file used to synthesize `SXX.flac`", and the mix is the sum of the stems ([slakh-utils](https://github.com/ethman/slakh-utils)). No source documents the renderer or its patch latency. The team's own measurement on BabySlakh found patches sounding 1 to 20 ms after note-on, differently per patch. Where attacks are sharp, its two methods agree within about 1 ms: organs 1.0–2.2 ms, piano 3.6 against 4.2 ms, guitar 7.9–8.2 against 9.1 ms (`docs/tracks/SPLIT.md`, sections 2.1 and 2.2). Rendering can also fail silently: SynthTab's instrument plugin "would sometimes ignore the second note" of repeated same-pitch notes, in 80.8% of acoustic and 82.9% of electric songs ([SynthTab](https://github.com/yongyizang/SynthTab)).

**Sensor-captured truth promises a few milliseconds but needs auditing.** This rung covers Disklavier pianos, electronic drum kits, and hexaphonic or MIDI pickups. E-GMD documents alignment "within 2ms" ([E-GMD](https://magenta.tensorflow.org/datasets/e-gmd)). The November 2026 audit found only 48.7% of all recordings within ±2 ms. In the test split, 29.8% are more than 10 ms off, 13.8% more than 25 ms and 7.8% more than 50 ms, with a maximum of 78 ms. Offsets are constant within a recording and shared within a recording batch. Corrected labels raised one transcriber's test F1 at 20 ms from 72.9% to 94.0% ([audit README](https://zenodo.org/records/24662153/files/README.md)). The team's own E-GMD builder independently found many files "a constant -16 to +24 ms off" (`src/m2m/egmd.py`).

The other sensor-based sets carry similar caveats. MAESTRO's "∼3 ms" is the resolution of its DTW fine alignment, not a measured error ([MAESTRO paper](https://arxiv.org/abs/1810.12247)). SMD says its accuracy "is constrained by internal delays of the Disklavier and the speed of sound" ([SMD](https://www.audiolabs-erlangen.de/resources/MIR/SMD/midi)). GuitarSet snaps human-validated onsets to an onset-strength peak computed on a 5.8 ms grid, which implies roughly ±2.9 ms of quantisation ([GuitarSet paper](https://zenodo.org/records/1492449/files/188_Paper.pdf)).

**Human-corrected detections state no precision in milliseconds anywhere.** This rung covers URMP, MDB Drums, ENST-Drums, IDMT, CSD and EGDB.

**DTW-aligned scores suit 50 ms, and perhaps 20 ms.** This rung covers RWC 2.0, MusicNet (with an estimated 4% label error), Dagstuhl ChoirSet and LMD-aligned.

**Crowdsourced charts sit at about 40 ms before realignment.**

Vocals are hard on every rung. Two trained annotators of vocadito agree on notes with an F-measure of 0.64, or 0.74 when offsets are ignored ([vocadito paper](https://arxiv.org/abs/2110.05580)). Vocal scores at 5 and 10 ms therefore mostly measure an onset convention (consonant or vowel), not a detector.

### Slakh, AAM and STAR Drums carry exact truth inside band mixes

| Dataset | Parts with note truth | Size | Licence | How truth was made, and its precision | Subset fetch |
|---|---|---|---|---|---|
| [Slakh2100-redux](https://zenodo.org/records/4599666) | piano, guitar, bass and drums in every song, plus others from 34 classes; no vocals | 2,100 songs (1,710 redux plus 390 omitted), 145 h; 104.32 GB tar.gz; 44.1 kHz mono FLAC | CC BY 4.0 | rendered from `SXX.mid`: exact up to patch latency | not from the shuffled tarball; per file via an unofficial HF mirror |
| [BabySlakh](https://zenodo.org/records/4603870) | as Slakh | 20 songs; 0.88 GB; 16 kHz | CC BY 4.0 | as Slakh | whole archive |
| [AAM](https://zenodo.org/records/5794629) | onsets, pitches and instruments; beats, chords, segments | 3,000 songs in parts of 1,000 (per part: mixes 14.7 GB, multitracks 54–56 GB, annotations 8.6 MB) | CC BY 4.0 | from MIDI by construction | zip byte ranges (not yet tested) |
| [STAR Drums](https://zenodo.org/records/15690078) | 18 drum classes over real non-drum stems | 181.22 GB in six chained parts; 96.7 MB preview | BSD-3-Clause (as listed) | drums resynthesised from transcribed labels: exact against its own drums | preview whole; byte ranges across the joined parts |
| [CocoChorales](https://magenta.tensorflow.org/datasets/cocochorales) | 4-part chorales, 13 orchestral instruments | 240,000 pieces; 2.9 TB; 16 kHz | CC BY 4.0 | MIDI-DDSP renders | per data type |
| [SynthSOD](https://zenodo.org/records/13759492) | orchestral parts | 47 h; 45 GB | CC BY-SA 4.0 | random tempo at render, scores aligned afterwards: not exact | zip byte ranges |
| [RWC-P 2.0](https://zenodo.org/records/18656623) | karaoke-industry MIDI for the band (separate vocal track unverified), melody F0, lyrics, beats, chords | 100 songs; 4.07 GB zip (all of RWC: 328 songs, about 23 h) | CC BY-NC 4.0 | multiscale DTW plus manual anchors, informally verified: unmeasured | zip byte ranges |
| [URMP](https://datadryad.org/dataset/doi:10.5061/dryad.ng3r749) | every part of 44 chamber pieces, recorded separately | 12.1 GB; 48 kHz/24-bit | CC0 | Tony (pYIN) plus manual onset correction | [per-file HF mirror](https://huggingface.co/datasets/Eredis02/URMP) |
| [MusicNet](https://zenodo.org/records/5120004) | classical parts | 330 recordings; 11.10 GB tar.gz | CC BY 4.0 | DTW score alignment, about 4% label error | [per-file HF mirror](https://huggingface.co/datasets/DreamyWanderer/MusicNet) |
| [MDB Drums](https://github.com/CarlSouthall/MDBDrums) | drums in real MedleyDB mixes (6 classes, 21 subclasses) | 23 songs; 7,994 onsets | CC BY-NC-SA 4.0 | madmom detection plus manual labelling | per file on GitHub |
| [ENST-Drums](https://zenodo.org/records/21506051) | drums, partly over accompaniment | 3 drummers, about 75 min each; 9.61 GB tar.zst | CC BY-NC-ND 4.0 | onset detection plus one annotator's correction | whole archive |
| [ChoraleBricks](https://zenodo.org/records/20849469) | wind SATB parts | 10 chorales; 1.16 GB | CC BY 4.0 | time-aligned note events (method not detailed) | whole |
| Bach10, [TRIOS](https://zenodo.org/records/6797837), [PHENICX-Anechoic](https://zenodo.org/records/840025) | chamber and orchestral parts | 10, 5 and 4 pieces | unstated; CC BY-NC-SA 2.0 UK; CC BY or CC BY-NC-SA (conflicting) | score alignment; Bach10's sync "less-than-ideal" ([URMP paper](https://arxiv.org/abs/1612.08727)) | small archives |

**Slakh2100 is the backbone.** Each track folder holds `mix.flac`, `stems/SXX.flac`, `MIDI/SXX.mid`, `all_src.mid` and `metadata.yaml`. **`SXX.mid` is the truth.** `all_src.mid` is a direct copy from Lakh that "is not guaranteed to match" after instrument-specific fixes. The slakh-utils documentation says stems flagged `audio_rendered: false` must be skipped ([slakh-utils](https://github.com/ethman/slakh-utils)), but the team found BabySlakh's flags false for stems whose audio exists and sounds (`docs/tracks/SPLIT.md`, section 2.2), so the flag cannot be trusted on its own. The redux split keeps 1,710 tracks with no duplicated MIDI (1,289 train, 270 validation, 151 test). The other 390 go to `omitted/`, which the record advises against for transcription ([Zenodo 4599666](https://zenodo.org/records/4599666)).

Zenodo honours HTTP byte ranges, but the tarball's members are shuffled across tracks and splits. A subset can therefore come from the official archive only by streaming all 104 GB and extracting the wanted paths on the fly. The unofficial Hugging Face mirror `WhiRik/slakh_flac` exposes the same tree file by file. It is gated with automatic approval, declares no licence, and its integrity is unverified ([WhiRik/slakh_flac](https://huggingface.co/datasets/WhiRik/slakh_flac)).

BabySlakh, which the team's split tier already uses, is Slakh's first 20 tracks at 16 kHz. Those tracks fall in the original train range; the mirror's test split starts at Track01876. The 16 kHz rate also removes everything above 8 kHz, which the team's own builder notes hurts hi-hat and cymbal classification.

The other three datasets each fill one gap. **AAM** adds 3,000 more songs built from real instrument samples. Its sample rate, instrument list and per-track zip layout were not verified, and the 0.17 GB Tiny AAM preview is MP3-only ([Zenodo 5794629](https://zenodo.org/records/5794629); [Tiny AAM](https://zenodo.org/records/6771120)).

**STAR Drums** puts exact drum truth inside real music. It separates real recordings, transcribes the drum stem, resynthesises drums from those labels and mixes them back over the real non-drum stem. Its labels therefore match its drums by construction, even where they differ from the original performance ([Zenodo 15690078](https://zenodo.org/records/15690078)).

**RWC 2.0** is the biggest change of 2026. RWC's pop, royalty-free, jazz, classical and genre audio is now CC BY-NC 4.0 on Zenodo, with annotations on GitHub ([rwc-annotations](https://github.com/rwc-music/rwc-annotations)). **RWC-P is the only real, legally downloadable pop corpus with per-instrument note data aligned to the mix.** Its MIDI was "transcribed afterwards by professionals from Japan's karaoke industry" and aligned by DTW. Verification "remains informal and inherently subjective", and known errors were left in place, such as drum errors in RWC_P009 and swapped G025/G026 files ([RWC Revisited](https://transactions.ismir.net/articles/10.5334/tismir.326)).

### Single-instrument sets cover drums, guitar and piano; bass and vocals stay thin

| Dataset | Part | Size | Licence | How truth was made, and its precision | Fetch |
|---|---|---|---|---|---|
| [E-GMD](https://magenta.tensorflow.org/datasets/e-gmd) with [audit](https://zenodo.org/records/24662153) | drums (Roland TD-17, 43 kits) | 45,537 recordings, 444.5 h; 90 GB zip on the page (96.42 GB as served); MIDI only 103 MB | CC BY 4.0; audit table CC BY 4.0 | kit MIDI re-recorded, "within 2ms" claimed; audit: 13.8% of test recordings more than 25 ms off | zip byte ranges (13 MB central directory) |
| [GMD](https://magenta.tensorflow.org/datasets/groove) | drums (TD-11) | 1,150 performances, 13.6 h; 4.76 GB | CC BY 4.0 (mirdata says CC BY-SA 4.0) | "within 2ms", not audited | zip |
| [IDMT-SMT-Drums V2](https://zenodo.org/records/7544164) | kick, snare and hi-hat loops | 104 loops; 0.29 GB | CC BY-NC-ND 4.0 | manual onsets | zip byte ranges |
| [StemGMD](https://zenodo.org/records/7860223) | isolated drum stems | 186.83 GB plus 29.95 GB | CC BY 4.0 | presumably GMD timing (unverified) | large files |
| [RBMA13](https://archives.ismir.net/ismir2017/paper/000123.pdf) | drums in 27 full mixes | 1 h 43 min | not stated; dataset page returns 404 | manual | unavailable |
| [GuitarSet](https://zenodo.org/records/3371780) | acoustic guitar, per string | 360 files, about 3 h; 8.20 GB in 5 zips (mic audio 0.66 GB, annotations 39 MB) | CC BY 4.0 (mirdata says MIT) | validated onsets snapped to onset-strength peaks on a 5.8 ms grid | per zip; byte ranges |
| [EGDB](https://arxiv.org/abs/2202.09907) | electric guitar, DI and amp renders | 240 tabs, 118 min | not stated | detector onsets on per-string DI, few manual fixes | Google Drive |
| [Guitar-TECHS](https://zenodo.org/records/14963133) | electric guitar | 5 h 12 min, of which 12 musical excerpts (8 min); 4.13 GB in 9 zips | CC BY 4.0 | per-string MIDI pickup; latency unstated | per-category zip |
| [EGSet12](https://zenodo.org/records/11406378) | electric guitar | 12 pieces; 0.11 GB | CC BY 4.0 | GuitarPro and JAMS annotations | per file |
| [IDMT-SMT-Guitar V2](https://zenodo.org/records/7544110) | guitar licks and pieces | 1.33 GB | CC BY-NC-ND 4.0 | not described | zip byte ranges |
| [SynthTab](https://github.com/yongyizang/SynthTab) | rendered guitar, 23 timbres | about 6,700 h, under 2 TB | CC BY-NC 4.0 | rendered from tabs; drops repeated notes (3.6% of playing time) | per-timbre zips |
| [GAPS](https://huggingface.co/datasets/xavriley/GAPS) | classical guitar | 300 performances, 14 h; 16.4 GB | CC BY-NC-SA 4.0 (Zenodo) vs MIT (HF) | score alignment plus manual downbeats; YouTube audio | HF |
| [IDMT-SMT-Bass-Single-Track](https://zenodo.org/records/7544099) | electric bass lines | 17 lines; 20.5 MB | CC BY-NC-ND 4.0 | onset, offset, pitch, string and fret annotated (method unstated) | whole |
| [FiloBass](https://zenodo.org/records/10069709) | jazz double bass | 48 tracks; 0.43 GB | CC BY 4.0 | Demucs stem, Melodyne, manual correction, model realignment; MP3; backing not released | zip byte ranges |
| [MAESTRO v3](https://magenta.tensorflow.org/datasets/maestro) | piano (Disklavier) | 1,276 performances, 198.7 h; 101 GB zip on the page (108 GB as served); MIDI only 56 MB | CC BY-NC-SA 4.0 | sensor MIDI plus DTW at "∼3 ms" resolution | zip byte ranges (0.44 MB central directory) |
| [MAPS](https://zenodo.org/records/18160555) | piano (virtual and Disklavier) | 18.56 GB in per-configuration zips | CC BY-NC-SA 2.0 FR | audio "generated from the ground truth" | per configuration |
| [SMD v2.1](https://zenodo.org/records/24585449) | piano (Disklavier) | 50 pieces; 3.23 GB | CC BY-NC-SA 3.0 | limited by Disklavier delay and the speed of sound | whole; per-piece MIDI |
| [PCD-K](https://zenodo.org/records/21528883) | piano with orchestral accompaniment and mixture | 70 excerpts of about 12 s; 0.75 GB | CC BY-NC 4.0 | Disklavier re-performance | whole |
| [vocadito](https://zenodo.org/records/5578807) | solo voice, 7 languages | 40 excerpts; 58.5 MB | CC BY 4.0 (mirdata says CC BY-NC-SA 4.0) | two annotators in Tony; agreement F 0.64 | whole |
| [CSD](https://zenodo.org/records/4916302) | one singer, children's songs | 200 recordings; 1.85 GB | CC BY-NC-SA 4.0 | onsets "manually fine-tuned" per syllable | whole |
| [Annotated-VocalSet](https://zenodo.org/records/7061507) | vocal exercises | 3,560 files; 0.41 GB (VocalSet audio 8.07 GB) | CC BY 4.0 | four onset definitions compared | whole |
| [N20EMv2](https://zenodo.org/records/10814703) | singing with video | 11.47 GB in 10 parts | CC BY-SA 4.0 | method not found | per part |
| [Dagstuhl ChoirSet](https://zenodo.org/records/4618287) | a cappella choir | 81 takes, 55 min; 5.11 GB | CC BY-NC-SA 4.0 (mirdata says CC BY 4.0) | DTW-aligned scores anchored on manual beats | whole |
| [MIR-ST500](https://github.com/york135/singing_transcription_ICASSP2021) | pop vocal notes over full songs | 500 songs | none stated; YouTube audio | non-expert labels, refined onsets | labels only |
| [DALI](https://github.com/gabolsgabs/DALI) | vocal notes and lyrics | 5,358 songs | CC BY-SA 4.0 per mirdata; Zenodo record restricted | automatic teacher-student alignment | labels only |

Coverage is uneven, and only Slakh and AAM put every pitched part inside a band mix:

| Part | Exact or sensor truth | Real recordings with corrected truth | Weakest point |
|---|---|---|---|
| Drums | Slakh, AAM, STAR Drums, E-GMD after the audit | MDB Drums, ENST, IDMT | none severe |
| Guitar | Slakh, AAM | GuitarSet (acoustic), EGDB, Guitar-TECHS, EGSet12 | electric guitar inside real band mixes |
| Piano | Slakh, AAM; MAESTRO, MAPS, SMD solo | PCD-K (with orchestra) | piano inside pop mixes is rendered only |
| Bass | Slakh, AAM | 17 isolated IDMT lines; 48 FiloBass jazz stems separated by Demucs ([FiloBass paper](https://zenodo.org/records/10265335/files/000059.pdf)) | no real electric bass in pop or rock mixes |
| Vocals | none public | vocadito, CSD, RWC-P melody, Dagstuhl | pop vocal notes exist only with YouTube audio (MIR-ST500, DALI) |
| Other | Slakh's organ, string, brass, reed and synth classes | URMP, MusicNet (classical) | no real pop "other" truth |

### Stems without notes and MIDI without audio cannot anchor timing

| Resource | What it offers | Licence and access | Why it cannot anchor note timing |
|---|---|---|---|
| [MedleyDB 1.0/2.0](https://medleydb.weebly.com/) | 196 real multitracks; melody F0 for 108 | restricted, on request; CC BY-NC-SA 4.0 per secondary sources | F0, not notes; [MDB-mf0-synth](https://zenodo.org/records/1481170) resynthesises bass and voice "to obtain perfect f0 annotations" (CC BY-NC 4.0) |
| [MoisesDB](https://github.com/moises-ai/moises-db) | 240 tracks from 45 artists with a two-level stem taxonomy | CC BY-NC-SA 4.0 | no note annotations |
| [MUSDB18](https://zenodo.org/records/1117372) and [HQ](https://zenodo.org/records/3338373) | 150 tracks: drums, bass, other, vocals | non-commercial, educational | no note annotations |
| [Lakh MIDI](https://colinraffel.com/projects/lmd/) | 176,581 MIDI files; 45,129 matched; LMD-aligned to 7digital previews by DTW | MIDI CC BY 4.0 | audio not distributed; precision unreported |
| [POP909](https://github.com/music-x-lab/POP909-Dataset) | vocal-melody, bridge and piano MIDI; beats, chords | MIT repository | no audio |
| [MulTTiPop](https://arxiv.org/html/2607.08756v1) | 572 segments from 374 songs | no licence; YouTube audio | beat-interpolated warping; 49.1% of candidate segments aligned acceptably |

### Byte-range reads make small subsets cheap, except from tarballs

A benchmark of tens of songs does not need whole archives. **Zenodo and Google Cloud Storage both answer HTTP range requests with status 206.** A zip's central directory can therefore be read in three or four requests, and single members pulled with `remotezip`, or with `fsspec` plus `zipfile`. That took 0.44 MB of MAESTRO's 108 GB zip and 13 MB of E-GMD's 96 GB zip ([MAESTRO zip](https://storage.googleapis.com/magentadata/datasets/maestro/v3.0.0/maestro-v3.0.0.zip); [E-GMD zip](https://storage.googleapis.com/magentadata/datasets/e-gmd/v1.0.0/e-gmd-v1.0.0.zip)). GuitarSet, MAPS, IDMT, FiloBass and the STAR Drums preview were listed the same way. AAM, RWC and STAR Drums' chained parts should work too, but were not tested.

Tarballs are different: Slakh's `.tar.gz`, MusicNet, BabySlakh and ENST's `.tar.zst` must be streamed whole. Several records already come in parts: GuitarSet's five zips, MAPS per configuration, Guitar-TECHS per category, and N20EMv2 in ten parts. MIDI-only archives (MAESTRO 56 MB, E-GMD 103 MB, GMD 3.11 MB) let labels be inspected before any audio is fetched ([Zenodo 3371780](https://zenodo.org/records/3371780); [Zenodo 18160555](https://zenodo.org/records/18160555); [GMD](https://magenta.tensorflow.org/datasets/groove)).

To make a subset repeatable, pin each archive's size or ETag and each member's CRC from its central directory. Zenodo sends an `x-ratelimit-limit: 133` header; whether that limit slows extraction by many ranged requests was not tested.

## Recommendations: build rendered tiers now, ask before big or third-party audio, finish the RBN port

### Five tiers fit under the 5 GB limit today

Build the benchmark as separately scored tiers, and score each tier only at the tolerances its truth supports. Everything in the table stays under the team's 5 GB per-download limit (`tracks/_COMMON.md`, rule 7). Transfer sizes marked "about" are derived from archive totals.

| Tier | Sources | Fetch | Transfer | Licence | Trust at | Status |
|---|---|---|---|---|---|---|
| Rendered band mixes | BabySlakh (20 songs); 20–30 Slakh redux test tracks from Track01876; 10–20 AAM songs | BabySlakh local; Slakh per file from the gated mirror, or by streaming the tarball; AAM by zip byte ranges | Slakh about 50 MB per track; AAM about 70 MB per song with stems | CC BY 4.0 | 5/10/20/50 ms on stems whose calibrated latency is stable (MAD ≤ 3 ms); 50 ms on the rest | BabySlakh and AAM now; full-rate Slakh once the human picks a route |
| Drums | E-GMD test subset with the audit's offset CSV; STAR Drums preview; MDB Drums | zip byte ranges; Zenodo; GitHub | under 1 GB each for tens of items | CC BY 4.0; BSD-3-Clause as listed; CC BY-NC-SA 4.0 | E-GMD and STAR: all four after offsets; MDB: 20/50 ms | now |
| Real performances | RWC-P; URMP; GuitarSet mic audio and annotations; MAESTRO test subset; IDMT-SMT-Bass-Single-Track | RWC-P zip (4.07 GB) or byte ranges; URMP per-file mirror; two GuitarSet zips (about 0.7 GB); MAESTRO byte ranges | under 5 GB each | CC BY-NC 4.0; CC0; CC BY 4.0; CC BY-NC-SA 4.0; CC BY-NC-ND 4.0 | 20/50 ms primary; 5/10 ms informational until per-file offsets are measured | now |
| Vocals | the team's synthetic vocal proxy over Slakh accompaniment; vocadito; CSD; RWC-P melody | local; Zenodo | under 2 GB | own; CC BY 4.0; CC BY-NC-SA 4.0; CC BY-NC 4.0 | proxy: all four; real voices: 50 ms primary, 20 ms as a stress level | now |
| Human charts | the 8 Frets on Fire songs | Debian mirrors | small | CC BY-SA 3.0; Expat | agreement only, after measuring each chart's bias | now |

**Slakh.** Keep `SXX.mid` as truth, and decide from the audio, not from the `audio_rendered` flag, whether a stem was rendered. Keep the per-stem constant shift and MAD gate that `src/m2m/tier_b_slakh_split.py` already applies, and add a check that the stem has energy at every truth onset. That check catches unrendered stems as well as silently dropped notes of the kind SynthTab's renderer produced. Test-split tracks also answer the team's caveat that Basic Pitch was trained on Slakh, provided Basic Pitch used only the train split, which was not checked.

**E-GMD.** The team's tier already measures one constant offset per file (`src/m2m/egmd.py`). Join those offsets with the audit's `egmd-label-offsets.csv`, and treat any disagreement over about 3 ms as a defect in one of the two; the audit's own 99th-percentile recovery error is 3.1 ms. Stratify the subset by recording batch (kits 1–44 versus kits 51–58).

**RWC-P.** Measure the offset distribution of its aligned MIDI against detected drum and bass onsets on a few songs before scoring it below 50 ms.

**Vocals.** Mixing the existing synthetic vocal proxy (`src/m2m/synth_vocals.py`) over Slakh accompaniment gives an exact-truth vocal-in-band tier that no public dataset provides. Keep it labelled as a proxy.

### Five decisions belong to the human

**Full-rate Slakh route.** BabySlakh's 8 kHz bandwidth handicaps cymbal and hi-hat classification. There are two ways to get full-rate audio. A Hugging Face account token for the gated `WhiRik/slakh_flac` mirror would fetch thirty test tracks, about 1.5 GB; because the mirror's integrity is unverified, Track00001–00003 should be spot-checked against BabySlakh after resampling. Alternatively, one 104 GB stream of the official tarball with on-the-fly extraction is authoritative but twenty times the 5 GB limit.

**Archives above the limit.** Only STAR Drums adds something the smaller tiers lack: exact drums inside real music, at scale.

| Archive | Size and format | Note |
|---|---|---|
| STAR Drums, beyond the preview | 181.22 GB in six parts | byte ranges only across the joined parts |
| ENST-Drums | 9.61 GB, one `.tar.zst` | whole download; CC BY-NC-ND |
| MusicNet | 11.10 GB `.tar.gz`, or per file from a mirror | classical only |
| Dagstuhl ChoirSet | 5.11 GB zip | conflicting licences |

**Third-party song audio.** YARG's setlist would be the best per-instrument human reference, but it needs written permission from YARC and the artists. BMS packages from official event venues need each package's terms read. Creative Commons customs need each song's licence and each chart's provenance checked; Jonathan Coulton's songs, for example, are reportedly CC BY-NC 3.0 except the Portal songs and covers (snippet only; [CC wiki](https://wiki.creativecommons.org/Jonathan_Coulton)). MIR-ST500 and DALI depend on YouTube downloads and should stay out. osu! is excluded by its own terms.

**Licence records.** `docs/DECISIONS.md` decision 1 and `tracks/_COMMON.md` rule 11 allow non-commercial weights because the game is private. The same reasoning covers non-commercial and no-derivatives data (RWC, MAESTRO, MDB Drums, CSD, IDMT, ENST), but the human should confirm it, since those rules name weights. No-derivatives licences forbid sharing mixes built from those files. EGDB, RBMA13, GAPS and Bach10 give no usable licence and should be recorded as `unverified` or skipped. Where mirdata contradicts a dataset's own page (GuitarSet, GMD, vocadito, Dagstuhl, PHENICX), record the page's licence.

**Feel.** Four questions belong to the person who will play the charts. How sparse should Easy and Normal be: RBN's half notes and strong quarters, or the occasional 8ths that osu!mania, DDR and GH2 practice allow? Must lower tiers use every Expert lane at least once, as RBN requires? May Easy drums pair two hand gems, as RBN's two-hand grooves do? And should vocals be judged by pitch, or charted as lanes?

### `split_v1` 0.2.0 already follows RBN on holds and Easy drums; seven gaps remain

`split_v1` 0.2.0 (`src/m2m/backends/select_split.py`, commit 77a3924) already follows RBN's core. It takes lanes from relative pitch rank within a window, with 3/4/5/5 lanes and chord caps of 1/2/2/3 notes, and its tiers are strict subsets. It makes a hold only for notes longer than a dotted 8th above 100 BPM (an 8th at or below), requires a quarter-beat gap after a hold on Hard and Expert and a full beat on Easy and Normal, and drops a hold that fails the gap rather than shortening it. Its Easy drums put snare and cymbal before the kick, with one hit per position. The table lists what remains. The lane-span limits are derived here from RBN's allowed chord shapes.

| Setting | `split_v1` 0.2.0 now | Adopt | Basis |
|---|---|---|---|
| Lane window | fixed 4-bar windows counted from beat 0 | windows aligned to sections from the structure stage; one pitch-to-lane map reused when a section repeats; long runs wrapped through three-lane patterns; bass remapped per section | [RBN Guitar and Bass](http://docs.c3universe.com/rbndocs/index.php?title=Guitar_and_Bass_Authoring) |
| Guitar and bass chord shapes | up to 1/2/2/3 notes (representative note, then highest and lowest pitch); no span limit | outer chord lanes at most 2 apart on Normal and 3 apart on Hard; 3-note Expert chords at most 3 apart; green+orange pairs on Expert only, sparingly | [RBN Guitar and Bass](http://docs.c3universe.com/rbndocs/index.php?title=Guitar_and_Bass_Authoring) |
| Piano | guitar's 3/4/5/5 lanes and 1/2/2/3 chords | 5-lane keys rules: all five lanes on every tier, chords up to 1/2/3/3, a quarter note between chords on Normal and half-note spacing on Easy; Pro Keys semitone spans only if a pitch-faithful keys chart is ever added | [RBN 5-Lane Keyboard](http://docs.c3universe.com/rbndocs/index.php?title=5_Lane_Keyboard_Authoring); [RBN Pro Keyboard](http://docs.c3universe.com/rbndocs/index.php?title=Pro_Keyboard_Authoring) |
| Normal drums | up to 2 hits per position, kick and snare first | no kick or snare between hi-hat or ride gems; no off-beat kicks; kicks only on quarter notes above about 100–110 BPM; one kick per bar at 170 BPM or more; a kick under each downbeat crash; no kicks in fills | [RBN Drum Authoring](http://docs.c3universe.com/rbndocs/index.php?title=Drum_Authoring); [RBN Common Authoring Mistakes](http://docs.c3universe.com/rbndocs/index.php?title=Common_Authoring_Mistakes) |
| Finest subdivision | Easy and Normal 8ths, Hard 16ths | RBN: Easy about half notes, Medium strong quarters, Hard without 16th-or-faster motion. osu!mania, DDR beginner charts and GH2 Medium sit nearer the current setting; the human decides | RBN; [osu!mania criteria](https://osu.ppy.sh/wiki/en/Ranking_criteria/osu%21mania); [DDC](https://ar5iv.labs.arxiv.org/html/1703.06891); [mariteaux](https://mariteaux.somnolescent.net/modding/guitar-hero/tutorials/authoring-lower-difficulties/) |
| Tempo gates | notes-per-second caps 1.5/3/5/8 | add RBN's BPM thresholds, read from the exact tempo map: Hard guitar drops one note in four per half bar above 160 BPM; Hard drums lose 16th rolls at 140 BPM or more; Normal's right hand moves to quarter notes at 140 BPM; kick rules apply at 100–110 and 170 BPM. Keep the caps as a guard against tempo-octave errors | RBN; DDC's density range |
| Vocals | pitched lanes like the other parts | one note per syllable at the vowel onset, with MIDI pitch kept and a non-pitched flag; follow the part "you would sing if you were singing along"; if judged by pitch, tier by leniency, not deletion | [RBN Vocal Authoring](http://docs.c3universe.com/rbndocs/index.php?title=Vocal_Authoring) |

**Drums.** Keep the five internal classes (kick, snare, hi-hat, tom, cymbal), which match ADTOF's five. Add two optional attributes that exporters need: tom height (high, mid or floor) and cymbal type (ride or crash). Rock Band places toms and cymbals on pads by those properties ([RBN Drum Authoring](http://docs.c3universe.com/rbndocs/index.php?title=Drum_Authoring)). Slakh's General MIDI drums and STAR Drums' 18 classes supply both as truth; ADTOF's merged classes do not. The disco flip, tom-marker notes, velocity accents and the 10-tick chord snap belong in exporters. Exporters should also leave HOPOs to the game's automatic rule and never force them on Medium or Easy.

**Vocal onsets.** Time each vocal note at the vowel onset, as RBN does. This matters at 5 and 10 ms. The team's vocal proxy starts a third of its notes with a 10 ms consonant burst and times those notes from the burst, so its truth differs from the RBN convention by about the length of the burst.

**"Other" and "lead".** The "other" part has no band-game precedent. Model it the way GenerationMania models keysounds: decide which events of the other stem are playable from their instrument class and their context over several beats, and leave the rest as background. Let the optional lead chart switch instrument only at section boundaries, and only to a layer the player can hear, following RBN's one-guitarist-at-a-time rule and osu!taiko's discernible-layer rule. Before selection, weight every stem event by how audible it is in the full mix, as RBN drops ghost notes that the mix hides.

### The split metrics need calibrated truth, not more tolerances

The split metrics already cover most of what the literature lacks: precision, recall and F1 at 5, 10, 20 and 50 ms with tight versions on aligned truth, timing bias and spread, lane-contour and drum-lane accuracy, and corruption checks for shift, drop, wrong part, random lanes, false holds, presence and, since 0.2.0, ±10/20/30 ms jitter (`src/m2m/splitmetrics.py`; `docs/tracks/SPLIT.md`, section 5). What they need next is calibrated truth. **Treat every truth source like a backend:** measure its offset and spread before scoring it, by cross-correlation as the E-GMD audit did or by finding where F1 stops rising as the tolerance widens as ADTOF did, and score a tolerance only on sources whose spread is below it. The `truth.slakh`, `truth.slakh_loose` and `truth.slakh_unaligned` labels already do this for Slakh. Keep reporting bias per instrument and per source, which is ChartGenEval's phase offset, and never adopt STRUM's per-song offset search, which hides exactly that number. If n-gram typicality or self-similarity statistics are ever added, add ChartGenEval's blandness and loop-collapse corruptions with them, because those statistics reward both.

For the Frets on Fire songs, apply `delay` and the `.chart` Offset, measure each chart's bias against its isolated `guitar.ogg`, and report the result as agreement with a human chart. When the human corrects charts, log the notes kept, added and deleted, following GenéLive!'s design; it is the only evidence of usefulness any of these works offers. STRUM's MIT code and released weights make it a possible external baseline under this protocol, run without its offset search, though its CPU cost is unknown.

## Claims that rest on snippets or remain unverified

"Snippet only" means a search-engine summary whose page was not opened.

| Topic | Claim | Status | Source |
|---|---|---|---|
| Rocksmith | custom arrangements get per-phrase difficulty levels (0–19, limit 30) from the Dynamic Difficulty Creator | snippet only | [CustomsForge](https://customsforge.com/topic/2863-dynamic-difficulty-creator/) |
| Rock Band ratings | a hidden per-instrument rank of about 80–600, with tier cutoffs that changed between games | forum snippet | [RGW](https://rhythmgamingworld.com/?p=389059) |
| Fortnite Festival | difficulty "varies between songs and between instruments" | snippet; page returned 403 | [Epic help](https://www.epicgames.com/help/fortnite-festival-c-44153013/a16638164) |
| Reduction tools | CAT reduces 5-fret parts to green-red-yellow(-blue) patterns with occasional orange or blue, cannot reduce Pro Keys, and its output "would not be polished" | forum snippets | [RGW](https://rhythmgamingworld.com/?p=390088); [RGW](https://rhythmgamingworld.com/?p=397602) |
| Charting opinion | a 2016 argument against charting other instruments on guitar or bass tracks | one user, snippet | [RGW](https://rhythmgamingworld.com/?p=394585) |
| YARG | instrument support as of December 2026; Pro Keys stable in v0.13.0 | fork README and a release aggregator, not official docs | [fork](https://github.com/DosParkers/YARG); [newreleases.io](https://newreleases.io/project/github/YARC-Official/YARG/release/v0.13.0) |
| Clone Hero | multiple audio stems supported | wiki snippet | [Clone Hero wiki](https://wiki.clonehero.net/books/general-info/page/frequently-asked-questions/revisions/1033) |
| Missing primary sources | O2Jam and DJMAX formats; how IIDX charters choose lanes; official Taiko no Tatsujin rules; Rocksmith arrangement XML; Rocksmith+ instruments; how Clone Hero and YARG compute difficulty; why horns and strings got no part | not found | none |
| RBN docs | read over plain HTTP from the C3 mirror (expired certificate); RB3-era text; the guitar page's Medium and Easy note ranges contradict its own lane rule; GGCF's Real Keys page pairs `_M` with Hard | provenance and inconsistencies | [RBN Guitar and Bass](http://docs.c3universe.com/rbndocs/index.php?title=Guitar_and_Bass_Authoring); [GGCF Real Keys](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Implementation-Specific/Phase%20Shift/MIDI-Tracks/Real-Keys.md) |
| Generators | KiaiTime; Time-based Chart Partitioning's gain over AutoOsu; Dance Dance Gradation; Mug Diffusion's licence conflict; Ensomi R2; Lolighter; Audio2Hero; CH Chart AI Generator; auto-chart-engine | snippet only | [TCP](https://ojs.aaai.org/index.php/AIIDE/article/view/36808); [Dance Dance Gradation](https://dl.ifip.org/IFIP-LNCS-11112/hal-02128628); [Mug Diffusion](https://github.com/Keytoyze/Mug-Diffusion) |
| Other papers | TabCNN's description; STRUM's model-card dependency list (Demucs v4, Whisper, Basic Pitch); whether the AIIDE PDF is the GenerationMania paper | snippet only | [TabCNN follow-up](https://arxiv.org/html/2405.14679v3); [STRUM card](https://huggingface.co/opria123/strum) |
| STRUM | lane-accuracy figures said to be reported but absent from the text read; contents and audio sources of the benchmark manifest | not inspected | [STRUM](https://arxiv.org/html/2605.12135) |
| Inconsistent papers | TaikoNation's 100 versus 110 charts; ITGPT's "2020ms" for DDC's tolerance; AutoOsu's conference footer | internal inconsistencies | [TaikoNation](https://ar5iv.labs.arxiv.org/html/2107.12506); [ITGPT](https://arxiv.org/html/2607.14148v1); [AutoOsu](https://issyun.github.io/autoosu/AutoOsu-extended-abstract.pdf) |
| Song licences | Jonathan Coulton's songs are CC BY-NC 3.0 except the Portal songs and covers | snippets | [CC wiki](https://wiki.creativecommons.org/Jonathan_Coulton) |
| osu! and community terms | Featured Artist approval rules; CC tracks safe to map; a charting FAQ on artist permission; ShatterScript's artist-made chart | snippets | [Usage permissions](https://osu.ppy.sh/wiki/en/Usage_permissions); [Licensing](https://osu.ppy.sh/help/wiki/Licensing); [Bandcamp](https://shatterscript.bandcamp.com/track/non-action) |
| BMS | BOF is the largest event; entries are released after a simultaneous release; a community catalogue with no licence text | snippets; keysounds.net failed DNS | [Wikipedia](https://en.wikipedia.org/wiki/Be-Music_Source); [bms-community](https://bms-community.github.io/resources) |
| Sync offsets | ITG's +9 ms bias; `.sm` offset semantics; Frets on Fire `delay` documentation | tool-description snippets, one through a proxy mirror | [simfile-mods](https://awesome.ecosyste.ms/projects/github.com%2Fedward-ly%2Fsimfile-mods); [FoF docs](https://fretsonfire.sourceforge.net/documentation/modding/collection) |
| Other datasets | Taiko-1000 gated for research only; osumania_data under AGPL; BeatSaver API at 10 requests per second; BeatSaver Reloaded's advice on audio rights | snippets | [Taiko-1000](https://huggingface.co/datasets/JacobLinCool/taiko-1000-parsed-clean); [beatsaver-reloaded](https://github.com/luludotdev/beatsaver-reloaded) |
| Slakh papers | Cerberus4 (1,327 tracks, 542.6 h); Slakh's rule that each core instrument plays at least 50 notes | search excerpts of the papers | [MT3](https://arxiv.org/pdf/2111.03017); [Slakh paper](https://arxiv.org/pdf/1909.08494) |
| Slakh mirrors and latency | HF mirror integrity; a CC BY-NC-SA label on one mirror against upstream CC BY 4.0; renderer latency undocumented upstream (the team measured 1–20 ms per patch, on BabySlakh only) | unverified upstream | [WhiRik/slakh_flac](https://huggingface.co/datasets/WhiRik/slakh_flac); [DreamyWanderer](https://huggingface.co/datasets/DreamyWanderer/Slakh2100-FLAC-Redux-Reduced) |
| AAM | sample rate, instrument list, per-track zip layout | not inspected | [Zenodo 5794629](https://zenodo.org/records/5794629) |
| E-GMD audit | single author, November 2026, peer-review status unknown, validation datasets unnamed | not peer-reviewed as far as found | [Zenodo 24662153](https://zenodo.org/records/24662153) |
| Piano alignment | fine-grained misalignment is the main error type in piano transcription datasets | abstract only | [arXiv 2611.14443](https://arxiv.org/abs/2611.14443) |
| ADTOF | timing improved "from about 40 ms to about 20 ms" | quoted from the article, but one reading could not locate the exact sentence | [Zehren et al. 2023](https://www.mdpi.com/2624-6120/4/4/42) |
| STAR Drums | "high temporal accuracy" is not quantified; BSD-3-Clause listed for data | as listed | [Zenodo 15690078](https://zenodo.org/records/15690078) |
| MIR-ST500 | non-expert labels, with onsets moved to unvoiced segments | search summary | [Wang and Jang](https://scholars.lib.ntu.edu.tw/entities/publication/060bc457-9f07-4ca5-9e68-071571055f80/full) |
| Guitar-TECHS | MIDI-pickup latency | likely, unmeasured | [Guitar-TECHS](https://arxiv.org/abs/2501.03720) |
| Licence conflicts | GuitarSet, GMD, vocadito, Dagstuhl ChoirSet, PHENICX and GAPS conflict across sources; MedleyDB's licence comes only from secondary sources; Bach10, EGDB and RBMA13 state none | conflicting or missing | [mirdata](https://mirdata.readthedocs.io/en/stable/source/quick_reference.html) |
| Chart sets | YARG's setlist may exceed 42 songs, and its instruments per song are unchecked; Frets on Fire difficulties and `delay` values are unchecked; the OGG/MP3 decoder delay assumed by Clone Hero, YARG and osu! versus ffmpeg is unknown; Chorus Encore's terms were not read | not checked | [official.json](https://raw.githubusercontent.com/YARC-Official/Official-Setlist-Public/master/setlists/official.json) |
| RWC | whether RWC-P's MIDI separates the vocal melody; the audio format | not verified | [rwc-annotations](https://github.com/rwc-music/rwc-annotations) |

## Conclusion

For per-instrument charts, the scarce resource is timing truth, not models. Every source that claims a few milliseconds turned out to need its own measurement. E-GMD's "within 2 ms" hides 7.8% of test recordings off by more than 50 ms. MAESTRO's "∼3 ms" is a DTW resolution. Slakh's patches sound up to 20 ms late, community charts sit near 40 ms, and human charters lean early. The team's invariant that every backend has a measured bias should therefore extend to every truth source, with each tier scored only at the tolerances its measured spread supports. Built that way, a per-instrument benchmark at 5, 10, 20 and 50 ms would have no published comparator. The only fair baselines are the ones the team re-runs under its own protocol, STRUM without its offset search among them.

Split charting also looks less like learned generation and more like Rock Band authoring plus keysound selection. RBN's "remove, never move" already describes a selector that chooses among measured events. Learned placement is weakest on the easy tiers, which rules handle well. The one part with no band-game precedent, "other", is GenerationMania's question of which keysounded events deserve to be playable. What the research cannot settle is feel: how sparse Easy should be, and whether vocals are judged by pitch or by lanes. In a private game, those decisions belong to the person who plays the charts.
