# How existing games chart each instrument: per-instrument parts, formats and charting conventions

Research date: 2026-12-09. Source-access notes that apply to the whole file:

- The Harmonix Rock Band Network (RBN) authoring docs were first hosted on Harmonix's `creators.rockband.com` (the docs still link to a thread there). They now survive as community mirrors. The Customs Creators Collective (C3) mirror at `docs.c3universe.com/rbndocs/` was read on 2026-12-09 over **plain HTTP**: its HTTPS certificate has expired. The `pksage.com/rbndocs` mirror returned HTTP 521 (origin down). Internet Archive copies could not be fetched with the tools available. The C3 mirror marks community additions as "C3 note", and these are kept separate below. The docs date from the RB3/RBN2 era (about 2010–2013), so treat them as old but still the reference that customs creators use.
- TheNathannator's GuitarGame_ChartFormats ("GGCF") repository was read from a clone of branch `main` on 2026-12-09. It is the most complete current spec of `.mid`, `.chart` and `song.ini` as used by Clone Hero, YARG, Phase Shift, FoFiX and Moonscraper. It is also published at `thenathannator.github.io/GuitarGame_ChartFormats/`.
- MIDI octave names differ between sources: GGCF calls MIDI 60 "C4" for vocals, while the RBN docs call it "C3". Always use MIDI note numbers.

---

## Q1. Which per-instrument parts, file formats, lanes and note mechanics exist in Rock Band, Guitar Hero, Clone Hero, YARG, Phase Shift and Frets on Fire (plus Fortnite Festival)?

### Takeaway
The whole guitar-game family descends from one data model, Harmonix's `notes.mid`. Each instrument part is its own MIDI track (`PART GUITAR`, `PART BASS`, `PART DRUMS`, `PART VOCALS`, `PART KEYS`, `PART REAL_KEYS_X`/`_H`/`_M`/`_E`, `HARM1-3`, and so on). Inside a track, the four difficulties are stacked as separate 12-semitone note blocks: Expert 96+, Hard 84+, Medium 72+, Easy 60+. Shared phrase markers sit above them, at 103 (solo), 116 (Star Power/Overdrive), 120-124 (fills/Big Rock Ending) and 126/127 (roll, tremolo and trill lanes). The community `.chart` format stores one `[<Difficulty><Instrument>]` section per part and difficulty. `song.ini` carries one difficulty number per part.

Lanes by instrument:
- guitar, bass, rhythm, co-op and 5-lane keys: 5 frets plus an open note
- GH Live: 6 frets (3 black and 3 white) plus open
- drums: 4 pads plus a kick, with Pro cymbal/tom flags, or GH-style 5-lane (3 drums and 2 cymbals) plus a kick
- Pro Keys: 25 keys (MIDI 48-72), with a visible window of about 17 keys moved by range-shift markers
- vocals: pitch tubes over MIDI 36-84, each carrying a lyric syllable, grouped into scoring phrases

### Cited Findings

**5-fret guitar-type tracks (`.mid`)**
- Track names are `T1 GEMS` (GH1 lead), `PART GUITAR` (lead), `PART GUITAR COOP`, `PART BASS`, `PART RHYTHM` and `PART KEYS`. `PART KEYS` is 5-lane keys, which "the game it comes from allows for playing it as if it were [a guitar]". — [GGCF .mid 5-Fret Guitar](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Chart-File-Formats/mid-format/Tracks/5-Fret-Guitar.md)
- Note map ([GGCF .mid 5-Fret Guitar](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Chart-File-Formats/mid-format/Tracks/5-Fret-Guitar.md)):

  | Difficulty | Green to Orange | Open* | Force HOPO / force strum |
  | :-- | :-- | :-- | :-- |
  | Expert | 96-100 | 95 | 101 / 102 |
  | Hard | 84-88 | 83 | 89 / 90 |
  | Medium | 72-76 | 71 | 77 / 78 |
  | Easy | 60-64 | 59 | 65 / 66 |

  Markers: 103 solo (Star Power in GH1/2), 104 tap, 105/106 player-1/player-2 versus phrases, 116 Star Power, 120-124 Big Rock Ending, 126 tremolo lane, 127 trill lane.
- HOPOs ([GGCF .mid 5-Fret Guitar](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Chart-File-Formats/mid-format/Tracks/5-Fret-Guitar.md)):
  - "Notes are strum notes by default. They get turned into HOPOs ... automatically if they are close enough to the previous note, unless they are the same lane as the previous note, or are a chord."
  - The default `.mid` threshold is `(<resolution>/3)+1` ticks. Older sources say a 1/16th note (120 ticks at 480 ticks per beat) or 170 ticks.
  - The threshold can be changed with the `hopo_frequency` tag in song.ini.
- The RBN docs give the HOPO rule as: "Hopos are automatically generated if the start of two separate notes, of different color, occur within 1/16th note of each other". They add: "Hopos should not be forced on Medium or Easy." This 1/16 figure differs from GGCF's modern `resolution/3` (1/12-note) formula. — [RBN Guitar and Bass Authoring](http://docs.c3universe.com/rbndocs/index.php?title=Guitar_and_Bass_Authoring)
- Sustains and chords ([GGCF .mid 5-Fret Guitar](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Chart-File-Formats/mid-format/Tracks/5-Fret-Guitar.md)):
  - "Sustains shorter than a 1/12th step are cut off and turned into a normal (non-sustain) note". This is configurable with `sustain_cutoff_threshold`.
  - Chord notes may have different lengths ("extended sustains" and "disjoint chords").
  - GH1/2 and Rock Band snap notes within 10 ticks of each other into one chord.
- Open notes and taps ([GGCF .mid 5-Fret Guitar](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Chart-File-Formats/mid-format/Tracks/5-Fret-Guitar.md)):
  - Open notes use SysEx modifier `0x01`, or the note-based opens, which are enabled only by an `[ENHANCED_OPENS]` event. They are off by default because "note 59 is normally part of left hand animations in GH2/RB tracks".
  - Taps use SysEx `0x04` or note 104. "The SysEx-based markers ... should be used when writing charts" for compatibility.
- Rock Band does not support the tap marker (104), the GH1-2 Star Power marker (103, used only for solos), or open notes (95/83/71/59). — [GGCF Rock Band Guitar](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Implementation-Specific/Rock-Band/MIDI-Tracks/Guitar.md)
- How `PART KEYS` plays depends on the controller. "When playing with a Pro Keyboard, extended sustains/disjoint chords are allowed and HOPOs are not set. When playing using a guitar, extended sustains/disjoint chords are trimmed and HOPOs are set." — [GGCF Rock Band Guitar](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Implementation-Specific/Rock-Band/MIDI-Tracks/Guitar.md)
- Special phrases ([GGCF .mid 5-Fret Guitar](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Chart-File-Formats/mid-format/Tracks/5-Fret-Guitar.md)):
  - Star Power: when it is activated, "points gained from notes are doubled".
  - Solo sections show the percentage of notes hit and award a bonus.
  - Trill and tremolo lanes "only apply to Expert unless they are marked at a velocity between 50-41, in which case it applies to Hard as well".
  - Big Rock Endings start with a `[coda]` event and use all five BRE notes. At least one note must follow the freestyle section.
- In the RBN docs, trill and tremolo lanes let the player keep going "as long as the player is strumming or alternating at 160ms or faster ... The threshold of 160ms is a hard coded number". — [RBN Guitar and Bass Authoring](http://docs.c3universe.com/rbndocs/index.php?title=Guitar_and_Bass_Authoring)

**6-fret (Guitar Hero Live)**
- Track names are `PART GUITAR GHL`, `PART BASS GHL`, `PART RHYTHM GHL`, `PART GUITAR COOP GHL` and `PART KEYS GHL`. Expert uses 94 (open), 95-97 (White 1-3, lanes 4-6) and 98-100 (Black 1-3, lanes 1-3), plus 101/102 for force HOPO/strum, 103 solo, 104 tap and 116 Star Power. — [GGCF .mid 6-Fret Guitar](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Chart-File-Formats/mid-format/Tracks/6-Fret-Guitar.md)

**`.chart` format (Feedback, Moonscraper, Clone Hero)**
- After `[Song]`, `[SyncTrack]` and `[Events]`, "each difficulty of every instrument is its own section ... `[<Difficulty><Instrument>]`. For example, Hard on Drums is written as `[HardDrums]`". The `.chart` header block can also reference separate drum stems (`DrumStream` to `Drum4Stream`: kick, snare, toms, cymbals). — [GGCF .chart Format Overview](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Chart-File-Formats/chart-format/Format-Overview.md)
- Instrument codes:
  - `Single` (lead), `DoubleGuitar` (co-op), `DoubleBass`, `DoubleRhythm`, `Keyboard` (5-lane keys), and a legacy `SingleBass`
  - `GHLGuitar`, `GHLBass`, `GHLRhythm`, `GHLCoop`, `GHLKeys`
  - `Drums`, covering 4-lane, Pro and 5-lane

  Difficulties are `Expert`, `Hard`, `Medium` and `Easy`. — [GGCF .chart track docs](https://github.com/TheNathannator/GuitarGame_ChartFormats/tree/main/docs/Chart-File-Formats/chart-format/Tracks)
- History ([GGCF Brief History](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Chart-File-Formats/chart-format/Brief-History.md)):
  - `.chart` came from Feedback Editor, built when the community reverse-engineered GH1/2.
  - It was used for GH3 customs through GHTCP.
  - Moonscraper re-supported it.
  - Clone Hero (by srylain) "read .chart files directly", and later added lyrics, GH Live tracks and drum features to bring `.chart` to parity with `.mid`.
- GGCF describes `.mid` as "a MIDI-based format originally devised by Harmonix for Guitar Hero and Rock Band, adopted by the community and extended". It documents the customs formats of "Clone Hero, Phase Shift, and FoFiX". — [GGCF index](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/index.md)

**Drums**
- Three drum chart types share one track ([GGCF .mid Drums](https://thenathannator.github.io/GuitarGame_ChartFormats/Chart-File-Formats/mid-format/Tracks/Drums)):
  - standard 4-lane: drums and cymbals are the same note type
  - 4-lane Pro: "four drums, three cymbals" sharing the lanes
  - 5-lane (GH): "three drums, two cymbals" in separate lanes

  All three live in `PART DRUMS`. FoFiX also reads `PART DRUM`. `PART DRUMS_2X` is RBN's 2x-kick helper. Phase Shift uses `PART REAL_DRUMS_PS`. The type comes from the song.ini `pro_drums`/`five_lane_drums` flags, or from heuristics: tom markers mean Pro; a 5th-lane green note or sustains mean 5-lane.
- Drum note map ([GGCF .mid Drums](https://thenathannator.github.io/GuitarGame_ChartFormats/Chart-File-Formats/mid-format/Tracks/Drums)):

  | Expert note | Meaning |
  | :-- | :-- |
  | 95 | Expert+ / 2x kick |
  | 96 | kick |
  | 97 | red |
  | 98 | yellow |
  | 99 | blue |
  | 100 | 4-lane green, or 5-lane orange |
  | 101 | 5-lane green |

  Hard is 84-89, Medium 72-77 and Easy 60-65. Markers: 110/111/112 yellow/blue/green tom markers, 109 flam, 103 solo, 116 Star Power/Overdrive, 120-124 fill/BRE, 126 one-lane roll, 127 two-lane roll.
- Pro drum semantics ([GGCF .mid Drums](https://thenathannator.github.io/GuitarGame_ChartFormats/Chart-File-Formats/mid-format/Tracks/Drums)):
  - "4-lane notes are cymbals by default in .mid. Toms are marked using the tom marker notes. It is impossible to have a cymbal and tom of the same color on the same tick, and red notes ... are always toms" (red is the snare).
  - Accent and ghost notes use velocity 127 and 1, gated by the `[ENABLE_CHART_DYNAMICS]` event.
  - 2x-kick notes "should be opt-in".
- Fills, rolls and flams ([GGCF .mid Drums](https://thenathannator.github.io/GuitarGame_ChartFormats/Chart-File-Formats/mid-format/Tracks/Drums)):
  - Fill markers "mark phrases in which a player can activate Star Power". A fill is either a freestyle section ending in an activation note, or a "static" fill.
  - Roll lanes handle "imprecise/indiscernible rhythms such as drum rolls or cymbal swells".
  - A flam is either a note that needs two hits, or RB-style: two simultaneous gems.
- In 5-lane GH drums, "red, blue, and green notes are toms, and yellow and orange notes are cymbals". Drum sustains handle rolls and swells, at "around 4 hits per second in GH", and kicks can be sustained. GGCF gives conversion tables between 5-lane and 4-lane Pro; for example, 5-lane yellow becomes a yellow cymbal and orange becomes a green cymbal. — [GGCF .mid Drums](https://thenathannator.github.io/GuitarGame_ChartFormats/Chart-File-Formats/mid-format/Tracks/Drums)
- Mix events, `[mix <diff> drums<config><flag>]`, tell the game which pads unmute which drum stems ([GGCF .mid Drums](https://thenathannator.github.io/GuitarGame_ChartFormats/Chart-File-Formats/mid-format/Tracks/Drums); [RBN Drum Authoring](http://docs.c3universe.com/rbndocs/index.php?title=Drum_Authoring)):
  - Configs 0-4 run from one stereo kit stem to separate kick, snare and kit stems. Config 5 is a community extension.
  - The `d` flag is the "disco flip". It swaps red and yellow so fast two-handed 16th hi-hats can go on red, and it flips them back for Pro Drums.
- The RBN template for Expert gems ([RBN Drum Authoring](http://docs.c3universe.com/rbndocs/index.php?title=Drum_Authoring)):

  | Gem | Kit piece |
  | :-- | :-- |
  | Green | crash cymbal or floor tom |
  | Blue | ride cymbal or rack tom 2 |
  | Yellow | hi-hat or rack tom 1 |
  | Red | snare |
  | Orange (pedal) | kick |

  Notes 110/111/112 turn yellow/blue/green into tom gems "for the duration of the note".
- Phase Shift "Real Drums" (`PART REAL_DRUMS_PS`) adds SysEx flags for open hi-hat, hi-hat pedal, rimshot, hi-hat sizzle and cymbal+tom combinations, and has no accents or ghost notes. — [GGCF Phase Shift Real Drums](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Implementation-Specific/Phase%20Shift/MIDI-Tracks/Real-Drums.md)

**Vocals and harmonies**
- Tracks are `PART VOCALS` and `HARM1`/`HARM2`/`HARM3` (also `PART HARM1-3`) ([GGCF .mid Vocals](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Chart-File-Formats/mid-format/Tracks/Vocals.md)). Notes:

  | Note | Meaning |
  | :-- | :-- |
  | 36-84 | pitched notes (lowest to highest) |
  | 96 / 97 | percussion, displayed / not displayed |
  | 105 / 106 | lyric phrase markers |
  | 116 | Star Power |
  | 0 | range shift |
  | 1 | lyric shift |

  "Lyrics are stored as meta events ... usually paired up with notes in the 36 to 84 range"; some charts are lyrics-only. "Standard Vocals and Harmonies have independent Star Power. HARM2 and HARM3 get their Star Power from HARM1."
- Lyric markup ([GGCF .mid Vocals](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Chart-File-Formats/mid-format/Tracks/Vocals.md)):

  | Symbol | Meaning |
  | :-- | :-- |
  | `-` | join with the next syllable |
  | `+` | slide: connect the previous note to this one |
  | `=` | literal hyphen |
  | `#` | non-pitched ("talkie") |
  | `^` | more lenient non-pitched |
  | `%` | range recalculation |
  | `$` | hide a HARM2/3 syllable |
  | `/` | static-lyric split |
  | `§` | two syllables sung as one |
  | `_` | space |

**Pro Keys, Pro Guitar, Phase Shift Real Keys and Dance**
- Pro Keys ([GGCF .mid Pro Keys](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Chart-File-Formats/mid-format/Tracks/Pro-Keys.md)):
  - Each difficulty is its own track: `PART REAL_KEYS_X/H/M/E`.
  - Playable notes are 48-72, i.e. 25 keys.
  - Range-shift notes 0/2/4/5/7/9 select windows starting on C, D, E, F, G or A.
  - "Up to 4 notes are allowed at a time". Extended sustains are allowed.
  - Markers: 115 solo, 116 Star Power ("Only Star Power marked on the Expert track will work"), 120 BRE, 126 glissando, 127 trill.
  - "In RB3, 17 keys out of the 25 keys are shown at a time". The RBN docs describe the same window as "only shows a 10th at a time (e.g., C2-E3)" ([RBN Pro Keyboard Authoring](http://docs.c3universe.com/rbndocs/index.php?title=Pro_Keyboard_Authoring)). These agree: a C-to-E tenth spans 17 keys.
- Pro Guitar/Bass tracks are `PART REAL_GUITAR` (17-fret), `PART REAL_GUITAR_22`, `PART REAL_BASS` and `PART REAL_BASS_22`. They are separate "due to different Pro Guitar controller models having a different amount of available frets". — [GGCF .mid Pro Guitar](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Chart-File-Formats/mid-format/Tracks/Pro-Guitar.md). The RBN docs say "Pro Guitar is not currently supported in RBN" (that is, user-authored RBN songs). — [RBN Authoring index](http://docs.c3universe.com/rbndocs/index.php?title=Authoring)
- Phase Shift "Real Keys" is "a grander Pro Keys mode ... played using a full MIDI keyboard and takes up two full highways, one each for the left and right hands". Its tracks are `PART REAL_KEYS_PS_X/H/M/E`, with notes up to 108 (C8). The doc's own track list pairs `_M` with Hard and `_H` with Medium, which looks like a typo. — [GGCF Phase Shift Real Keys](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Implementation-Specific/Phase%20Shift/MIDI-Tracks/Real-Keys.md)
- Phase Shift `PART DANCE` is a 4-lane dance-pad track with Challenge, Hard and lower difficulties (Challenge notes are 96-99: left, down, up, right). "The only implementations of the format are in Phase Shift and Editor on Fire". — [GGCF Phase Shift Dance](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Implementation-Specific/Phase%20Shift/MIDI-Tracks/Dance.md)
- Frets on Fire X (FoFiX) has a `hopofreq` song.ini tag taking values 0-5. GGCF reads this as 0 = 1/24, 1 = 1/16, 2 = 1/12, 3 = 1/8, 4 = 1/6 and 5 = 1/4, and says it is "not recommended for new charts". — [GGCF FoFiX song.ini tags](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Implementation-Specific/Frets-on-Fire-X/song-ini-Tags.md)

**Per-part difficulty metadata (song.ini)**
- Track-difficulty tags ([GGCF song.ini Standard Tags](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Chart-File-Formats/song-ini/Standard-Tags.md)):

  | Family | Tags |
  | :-- | :-- |
  | Band | `diff_band` |
  | Guitar | `diff_guitar`, `diff_guitarghl`, `diff_guitar_coop`, `diff_guitar_coop_ghl`, `diff_guitar_real`, `diff_guitar_real_22` |
  | Rhythm | `diff_rhythm`, `diff_rhythm_ghl` |
  | Bass | `diff_bass`, `diff_bassghl`, `diff_bass_real`, `diff_bass_real_22` |
  | Drums | `diff_drums`, `diff_drums_real`, `diff_drums_real_ps` |
  | Keys | `diff_keys`, `diff_keys_real`, `diff_keys_real_ps` |
  | Vocals | `diff_vocals`, `diff_vocals_harm` |
  | Dance | `diff_dance` |

  All of them are typed "number".

**Fortnite Festival (Harmonix/Epic; a modern per-instrument game, outside the brief's list but directly comparable)**
- Released December 9, 2023 and developed by Harmonix. Every song can be played on drums, lead, bass and vocals, each with a "Pro" option. Pro Lead/Bass use guitar controllers and add hammer-ons and pull-offs. Mic Vocals/Karaoke "require the player to match the pitch of the vocal track". "Easy, Medium, and Hard use four button inputs for notes. Expert uses five." — [Wikipedia: Fortnite Festival](https://en.wikipedia.org/wiki/Fortnite_Festival)

**YARG (weakly sourced)**
- A YARG fork's README lists "guitar (five fret), drums (plastic or e-kit), vocals, pro-guitar, and more" ([YARG fork README](https://github.com/DosParkers/YARG)). A third-party release aggregator says Pro Keys "finally arrived to stable" in v0.13.0 ([newreleases.io: YARG v0.13.0](https://newreleases.io/project/github/YARC-Official/YARG/release/v0.13.0)). Neither is the official YARG documentation.

### Inferences
- In this whole family, a per-instrument "chart" is one part, and each part carries four nested difficulties. A game-agnostic split-beatmap schema maps naturally onto this:
  - parts: drums, bass, guitar (lead/rhythm), keys, vocals, plus optional harmonies
  - tiers: Expert, Hard, Medium, Easy, sharing per-part phrase markers (solo, Star Power, fill/BRE, roll/trill)
  - optional lane numbers (5 for guitar-likes; 4 plus a kick for drums)
  - per-note flags (cymbal/tom, HOPO/tap, open, accent/ghost, non-pitched vocal)
- Typical lane counts: 5-fret guitar-likes (3 or 4 on Easy/Medium in practice; see Q2); 4+kick drums; Fortnite Festival's 4 lanes on Easy/Medium/Hard and 5 on Expert; 17-of-25 for Pro Keys; continuous pitch for vocals.
- Pitch is stored explicitly only for vocals (MIDI 36-84) and the "Pro"/"Real" parts (Pro Keys 48-72; Pro Guitar uses strings and frets). Every 5-lane part throws away absolute pitch.
- Sustains exist in every guitar/keys/vocal format. In drums, sustained sound is modelled as roll/swell lanes (4-lane) or drum sustains (5-lane GH), not as held notes.
- Exporter caveat: RB and GH snap notes within 10 ticks into a chord, and RB-era docs mandate grid quantization. Any exporter to `.mid`/`.chart` therefore has to quantize, and should do so only inside the exporter.

### Gaps
- No official YARG documentation site was fetched. YARG's exact instrument list (for example whether Elite/5-lane drums, Pro Guitar gameplay or harmonies are supported as of Dec 2026) is not verified.
- Clone Hero's own documentation of which parts it plays (for example whether vocals are playable) was not found. GGCF documents formats, not per-game feature support.
- Neversoft-era Guitar Hero (GH3 to GH:WT/GH5) had no public authoring documentation. Only format reverse-engineering (GGCF) and community guides exist.
- Phase Shift's current development status was not checked.
- No primary Frets on Fire (original 2006) format documentation was found beyond FoFiX tags in GGCF.
- The `.chart` instrument-name list came from grep output over the GGCF `.chart` track docs without per-file attribution, so the folder is cited.

---

## Q2. Documented authoring rules: pitch-to-fret mapping, difficulty reductions (Expert to Easy), drum reductions and vocals, including quantitative rules

### Takeaway
The RBN docs, which C3 mirrors and annotates, are the one widely used, near-official rulebook:
- Expert is a rhythmically literal, grid-quantized transcription of **one** player's part.
- Pitch maps to frets by **relative contour**: keep notes and chords consistent, preserve motion, and "wrap" long runs. Absolute pitch is not used.
- Lower difficulties are made by copying down and **removing** notes (Expert, then Hard, Medium, Easy). The freed space is never filled by stretching sustains.
- Each difficulty has explicit chord-shape, lane-focus, spacing and sustain-gap limits. Drums reduce by limb independence and tempo thresholds.
- Vocals are authored once, unquantized; difficulty only changes how lenient the pitch and timing scoring is.

### Cited Findings

**Guitar and bass: philosophy and pitch-to-fret mapping** (all from [RBN Guitar and Bass Authoring](http://docs.c3universe.com/rbndocs/index.php?title=Guitar_and_Bass_Authoring))
- "Starting with Expert Guitar, authoring should be, rhythmically, a literal transcription of the actual guitar performance. From there, we adjust the notes to best fit the Rock Band guitar then simplify the parts for each difficulty."
- Note consistency: "keep the same gems representing the same notes (e.g. if you use a Red gem to represent an E note, continue to use red gems to represent the same E throughout the song)". Chords too: "if you use a Green/Yellow chord to represent an E chord, it should represent that chord throughout the song". This is "often impossible as many songs have more than 5 notes and 7 basic chords".
- Preserve motion: "Try to preserve melodic motion even if it means breaking consistency ... it's ok to map it to a different color in order to preserve the feeling of playing a higher note". Chord motion must also be correct: "a Red/Blue chord is going to be higher in pitch than a Green/Yellow chord, but lower than a Yellow/Orange chord".
- Wrapping: "a melodic line will contain too many notes to fit within our five button constraints ... we wrap the gems, using patterns such as Green/Red/Yellow, Red/Yellow/Blue Yellow/Blue/Orange".
- Bass: "Bassists will often change registers in different sections ... we often author each section separately, to the pattern that feels best for the part, while maintaining consistency within the section".
- Quantization: "All authoring should be quantized, usually to 16th notes (in some cases 32nd notes or triplets) ... If you can tell what the guitarist intended to play, but they just didn't quite make it, author the part as intended." C3 adds that chaotic solos should still be charted on the grid.
- Lane consistency: "For each lane (color) that you use in Expert, you must use at least one gem of the same color in all the other difficulties". "The focus for easy players is on the first three colors (Red, Green, Yellow), and the focus for medium players is on the first four". "Where and when you use Orange and Blue gems in Easy and Medium is up to you."
- Chord vocabulary:
  - 1-2 chords (for example G/R): "bar and power chords ... thirds, fourths"; used for chord motion
  - 1-3 chords: "the majority of 'normal' chords"
  - 1-4 chords: octaves or suspended chords
  - 1-5 chords: "great for octaves, but are only allowed on expert, and should be used as sparingly as possible"
  - three-note chords: "nonstandard or 'big' chords"
- Expert tips:
  - Author chord pickup notes as the root of the next chord.
  - Author muted strums as single notes.
  - Author ambient feedback "clouds of sound" as 16th-note streams rather than sustains.
  - Author a pitch bend as "a 16th note at the start of the note, one button lower than the target note".
  - Author trills and tremolo as 16ths on two adjacent buttons.
  - "It helps to listen to the full mix, turned down, when authoring."
- Mistakes to avoid ([RBN Common Authoring Mistakes](http://docs.c3universe.com/rbndocs/index.php?title=Common_Authoring_Mistakes)):
  - "Only author one guitar part at once ... It's fine to jump back and forth between guitarists to highlight the most fun/interesting parts, but you can only do one at a time."
  - "Muted chords with chord accents, individual notes with chord accents, and percussive strums should all be the lowest note of the nearest chord."
  - "If you can't reasonably be expected to whammy a note, it probably shouldn't be a sustain."

**Guitar and bass: sustain mechanics** (from [RBN Guitar and Bass Authoring](http://docs.c3universe.com/rbndocs/index.php?title=Guitar_and_Bass_Authoring))
- "Notes with no sustain, should be no longer than 1/16 note. Any note that is longer than 1/16 will have a sustain tail. On the other hand, no note should be shorter than 1/64."
- "There needs to be at least 1/32 note between the end of a sustain tail and the beginning of the next note. 1/16 note gap is standard."
- "Notes should not overlap."
- Expert sustains: "Durations should only be authored for notes longer than a dotted 8th note for songs over 100bpm, and a regular 8th note for songs under 100bpm."

**Guitar and bass: rules by difficulty** (from [RBN Guitar and Bass Authoring](http://docs.c3universe.com/rbndocs/index.php?title=Guitar_and_Bass_Authoring) unless stated)
- **Expert** (96-100):
  - "Expert should represent the actual guitar part as accurately as possible".
  - It "should never be authored to be intentionally harder than the actual guitar part".
  - All five buttons and all chord types are allowed, except "Three note chords may not include both Green and Orange gems".
- **Hard** (84-88):
  - "the 'reasonable' version of expert. It should be possible for an expert player to 100% hard with only a minimal amount of practice."
  - "Removing motion or strumming that is a 16th note or faster, is a good place to start".
  - "All chords in Expert should be retained in Hard" unless they stand for harmony guitars or harmonics.
  - "Chord to chord hopos are reduced to single note to chord hopos."
  - Avoid quick Green-to-Orange jumps: "At a moderate tempo of around 130 bpm consider wrapping 8th note Green/Orange jumps to Blue gems."
  - "Three note chords and Green/Orange chords are not permitted in Hard. Both Green/Blue and Red/Orange chords are acceptable".
  - Sustains are the same as Expert.
  - "If the song is fast (over 160 bpm) ... Thin the chart out by removing every fourth note per half measure."
  - For 16th-note triplets, remove the 2nd or 3rd note.
  - "When a note is removed during difficulty reduction, the preceding note or chord should never be dragged out to fill the empty space ... the space is just as important as the notes."
  - After thinning, re-wrap so runs keep their linear motion.
- **Medium** (the page lists 72-75):
  - "Try to only have playable notes on strong quarter note beats".
  - "Avoid quick 3 or 4 note jumps".
  - Chords are still allowed, but avoid fast chord changes.
  - "Do not use the Green/Blue, Green/Orange, or Red/Orange chords in Medium" and "Do not use any three finger chords".
  - Sustains: "try and leave a quarter note between the end of a note and the beginning of the next ... pull every note with a duration back an 8th note". A tail that becomes too short becomes a 16th note.
  - When adding Orange gems, use them in a unique section first, then in infrequent sections, then for sonic changes, and keep patterns within four lanes.
  - Re-wrap chords by moving each chord down one position (Y-B becomes R-B; R-B becomes R-Y). One shape may stand for two chords in different sections.
  - Triplets keep only the downbeat.
- **Easy** (the page lists 60-62):
  - "No player will complain that easy is too easy ... make sure you leave a significant amount of space".
  - "remove all remaining quarter notes when possible. It's good practice to leave half note spaces between strums".
  - Sustains are pulled back a further 1/16th, "leaving at least a 1/4 note gap"; tails that end up too short become plain strums.
  - "There are no chords in easy."
  - Orange/Blue gems are placed with the Medium priorities but kept to Y/B/O.
- Common mistakes ([RBN Common Authoring Mistakes](http://docs.c3universe.com/rbndocs/index.php?title=Common_Authoring_Mistakes)):
  - Hard: "Don't author nuanced pickup notes, and passing /muted notes in between chords".
  - Medium: "anything that is a chord in Hard should be a chord in Medium"; "Don't just author every quarter note, try to pick out the notes that best represent the feel of the song".
  - Easy: "Don't leave giant empty sections in your song, and you can author more gems if the section is very busy."
- The Medium (72-75) and Easy (60-62) note ranges on that page are the *focus* lanes. The same page requires every Expert color to appear at least once on every difficulty, so the GGCF full ranges (72-76, 60-64) are still used. This is an internal inconsistency in the RBN page. — [RBN Guitar and Bass Authoring](http://docs.c3universe.com/rbndocs/index.php?title=Guitar_and_Bass_Authoring)

**GH2-era community conventions (Guitar Hero II, not official; draft "from notes")** (from [mariteaux: Authoring Lower Difficulties](https://mariteaux.somnolescent.net/modding/guitar-hero/tutorials/authoring-lower-difficulties/))
- Hard:
  - Remove three-note chords.
  - "You should leave at least a quarter note gap between subsequent Orange and Green notes".
  - Halve 32nd-note strumming.
  - Simplify 16th-note runs but keep the pitch extremes.
- Medium:
  - Remove "anything on Orange".
  - No 16th-note strumming: "Keep everything at eighth notes or slower".
  - Pull sustains back so an 8th rest separates them from the next note.
- Easy:
  - Only Green/Red/Yellow, no chords.
  - Leave a quarter rest between notes; one adjacent 8th is allowed if it is essential.
  - Leave at least a 1/24-note gap after each sustain.
  - "GH2 will crash on lower difficulty chart load without at least some notes on those lower tracks."
- This differs from the RBN rules, where Orange may appear sparingly on Medium/Easy.

**5-lane keys** (from [RBN 5 Lane Keyboard Authoring](http://docs.c3universe.com/rbndocs/index.php?title=5_Lane_Keyboard_Authoring))
- Same philosophy as guitar, and "we recommend authoring Pro Keys first".
- Lane rule: "every color is permitted on every difficulty" because "the hand never shifts".
- Six chord types, including three-note chords bracketed by Green and Orange.
- Broken chords may be shown as overlapping gems: at most 3 overlapping in 5-lane Expert/Hard, generally none on Medium, never on Easy. Pro Keys Expert/Hard allow up to 4.
- Sustained chords need an 8th-note gap, because "Chords that sustain on keyboards are usually held by a sustain pedal". "Chords that play on quarter notes will need to be authored with no duration."
- If stems still mute between notes, use this gap table:

  | Tempo (BPM) | Gap before next note |
  | :-- | :-- |
  | 60 and below | 16th |
  | 61-120 | 8th |
  | 121-160 | dotted 8th |
  | 161-239 | quarter |
  | 240+ | dotted quarter |

- Hard allows three-note chords.
- Medium: no three-note chords; "Chords should have a 1/4 note of space in between them"; "Sustained notes that are less than a 1/4 note in length should be made into a single 16th note".
- Easy: no chords and half-note spacing.

**Pro Keys** (from [RBN Pro Keyboard Authoring](http://docs.c3universe.com/rbndocs/index.php?title=Pro_Keyboard_Authoring))
- Expert is "an exact melodic, harmonic, and rhythmic transcription of the Right Hand (RH) keyboard part". The left hand may be added only if the part stays one-hand playable.
- Limits by difficulty:

  | Difficulty | Chords | Largest jump | Spacing and sustains | Lane shifts |
  | :-- | :-- | :-- | :-- | :-- |
  | Expert | up to 4 notes within an octave (12 semitones) | — | 1/16 gap for simple moves, 1/8 between chords | allowed |
  | Hard | 2-3 notes within a 7th (11 semitones) | avoid jumps over a 7th, or leave double space | sustains same as Expert | allowed |
  | Medium | 2 notes within a 6th (9 semitones) | avoid jumps over a 6th | "a space of a 1/4th note between each playable gem"; sustains end 1/4 note before the next note; stubby sustains (under about 3/16) become 1/16 | not allowed |
  | Easy | none ("Reduce all chords to the most prominent and musically sensible single note") | avoid jumps over a 5th (7 semitones) | "roughly a half note worth of space" | not allowed; same range as Medium |

- Lane shifts:
  - Place them on white notes only.
  - Each difficulty must start with one.
  - Shift about one bar before the first out-of-range note.
  - Avoid shifting for single notes or chords.
  - Prefer the C, F and A ranges.
  - "It is often better to shift a higher set of notes or chords down an octave to fit within the current range".
- Glissando lanes (note 126) are Expert-only, for glissandi of at least a quarter note, written as evenly spaced white notes. Trill lanes (127) are for two notes only, with the 160 ms threshold.

**Drums** (from [RBN Drum Authoring](http://docs.c3universe.com/rbndocs/index.php?title=Drum_Authoring) unless stated)
- Expert is "rhythmically ... a literal transcription of the actual drum performance". Gems are then fitted to the kit using the template in Q1.
- Exceptions:
  - Open hi-hat on blue, only when open and closed are clearly distinct.
  - "Disco" 16-beat hi-hats flipped to red with the snare on yellow.
  - Hi-hat or ride on green when the left hand plays two or more toms.
  - Snare flams as red+yellow; tom flams on two pads.
  - Crashes on G, B or Y depending on context; double crashes as G+Y.
- Rock Band limitations:
  - Fudge tom pitches in long fills so the player never has to cross hands.
  - On upbeat open-hat grooves, put gems "ONLY on the upbeats".
  - Drop de-emphasized ghost taps that cannot be heard in the full mix: "listen to the groove as represented in the full mix".
  - Double-bass parts become right-foot-only, or a separate "(2x Bass Pedal)" release.
- Scoring weights: "Failing to hit a series of kick gems will fail the player out slightly sooner than missing a series of snare gems. Cymbal and tom gems are weighted the least".
- **Hard**:
  - "Thin out the kicks until they number halfway between Medium and Expert".
  - Remove kicks during fills.
  - Remove about half of the snare accents, consistently.
  - Even out rolls to the 8th or quarter grid.
  - Remove hand crossovers.
  - Un-flip disco beats.
  - "Avoid authoring 16th note rolls when the song is at 140bpm or above".
  - "The upper threshold for playing a constant stream of 8th notes at this difficulty is about 170bpm".
- **Medium**:
  - "No kicks or snares in between hihat/ride (ie, right hand time keeping) gems".
  - "No 3-limb hits".
  - Right hand drops to quarter notes at 140 BPM or faster.
  - "If the song is at 170bpm or above, one kick gem per measure is enough".
  - Fills and rolls reduce to 8ths.
  - "Crashes on downbeats should get a kick gem underneath them".
  - "For songs above the 100-110bpm range, consider only authoring kick gems on quarter notes".
  - Triplets reduce to quarters.
  - The Common Mistakes page adds: "No kick drums may be placed on the off-beats", "Remove kick drum gems from all fills", and "Three gems cannot be placed together ... two will do" ([RBN Common Authoring Mistakes](http://docs.c3universe.com/rbndocs/index.php?title=Common_Authoring_Mistakes)).
- **Easy**:
  - "No gems should be paired with a kick".
  - Each section is either a two-hand beat without kick, or a kick+snare beat: "less intense sections should be authored a kick/snare beat, and more rocking sections ... as a 2-hand beat".
  - Crashes carry no kick.
  - At 170 BPM or above, one kick per measure.
  - "It's okay to author an extra kick drum per measure if it's on a quarter or eighth note grid".
  - "The snare drum and crash cymbal are always more important than the kick drum" ([RBN Common Authoring Mistakes](http://docs.c3universe.com/rbndocs/index.php?title=Common_Authoring_Mistakes)).
- **Fills** (notes 120-124):
  - "1 measure fills every 4 bars"; 2 measures every 8 bars for very fast songs; half a measure every 2 bars for very slow songs.
  - Align fills with section transitions and syncopated anticipations.
  - End a fill "right at the moment where the final hit is expected".
  - No fills inside drum solos.
  - Overdrive phrases and fills must not overlap ([RBN Common Authoring Mistakes](http://docs.c3universe.com/rbndocs/index.php?title=Common_Authoring_Mistakes)).
- **Rolls**:
  - Note 126 is a standard single-pad roll; 127 is a "special" two-pad roll for cymbal swells. C3 advises a one-lane swell instead.
  - Use them only when "the drummer is playing way too fast on one pad for our kit to pick up".
  - C3: keep ultra-fast parts "as 32ths inside the roll lane".
- **2x kick**: make a `PART DRUMS_2X` copy; Magma then builds both 1x and 2x packages.

**Vocals and harmonies** (from [RBN Vocal Authoring](http://docs.c3universe.com/rbndocs/index.php?title=Vocal_Authoring), [RBN Harmony Authoring](http://docs.c3universe.com/rbndocs/index.php?title=Harmony_Authoring) and [RBN Common Authoring Mistakes](http://docs.c3universe.com/rbndocs/index.php?title=Common_Authoring_Mistakes))
- Difficulty and timing:
  - "Vocals only have to be authored once. The different difficulties change the leniency of the pitch detection system. Unlike the other instruments, vocal authoring is not quantized to the beat of the song".
  - C3 recommends a 1/64 grid, or 1/128 below about 90 BPM.
  - "30~40 ms of difference [between dry and wet vocal stems] is not so noticeable and doesn't affect scoring significantly".
- Pitch range: "Pitched vocal parts are authored from note C1(36) to C5(84)", with "avoid note 84" (it shows incorrectly in Rock Band Blitz). Author in the original octave.
- What to leave out: charts are "somewhat simplified representations"; "We generally avoid authoring the most minute details ... such as vibrato or really short lead-ins".
- Tube placement:
  - "We don't include consonants at the beginning and the end of a syllable in the length of a note tube". The exception is long sibilants, whose tail end is included.
  - "Make note-on timing very accurate ... note-off timing is less so".
  - Leave a gap between every pair of notes. Slides (`+`) are drawn in that gap, and "if there is no space at all" the slide breaks.
- Lyrics: one lyric event per note, one syllable per note. Non-pitched (`#`) is for spoken or shouted words. Use `^` for 1-3 short syllables or for soft attacks such as "w" and "y". "We do not mix pitched and non pitched syllables in the same word".
- Phrases:
  - Note 105 marks a phrase. Its minimum length is a quarter note.
  - A phrase should be about "one breath"; "2 measures is a good length" in mid-tempo songs.
  - An Overdrive deploy gap appears automatically when there are more than 600 ms between phrases.
- Display range: the HUD scales from the song's lowest to highest pitched note. This "would still be okay if the entire range is within 2~2.5 octaves"; otherwise use `%` or range-shift.
- Which line to chart:
  - "Choose the part that you would sing if you were singing along with the song on the radio". Be consistent across repeats.
  - Different singers may alternate.
  - When phrases overlap, usually drop the last word of the first phrase.
  - "Author the most prominent part, not just the hardest part".
- Percussion:
  - Tambourine, cowbell or clap only, one type per song.
  - Note 96 is playable; 97 is audio-only.
  - Phrases of about 2 measures, with at least one measure between singing and percussion.
  - Percussion is "an addition to the artists' original works".
- Harmonies:
  - HARM1 is the lead (blue line), HARM2 a high harmony (red), HARM3 a middle or low harmony (gold).
  - Quantize to 1/64.
  - "Block Harmonies ... we author the notes for all parts with exactly the same timing, even if the timing in the audio is not exactly the same".
  - HARM1 phrase markers must cover all harmony notes, and they control scoring.
  - Harmonies have no percussion.
  - In practice, Overdrive must be identical between VOCALS and HARM1 because of an RB3 bug.

**Auto-reduction tooling and its limits**
- C3 recommends using its CAT tool to reduce drums (Expert to Hard to Medium to Easy) — [RBN Drum Authoring](http://docs.c3universe.com/rbndocs/index.php?title=Drum_Authoring). A forum report says CAT reduces 5-fret parts to GRY/GRYB patterns with occasional O/B gems, and that automatic results need review. This comes from search snippets of [RhythmGamingWorld forum threads](https://rhythmgamingworld.com/?p=390088); the thread text was not read.

### Inferences
- Summary of the RBN numeric rules, compiled from the cited pages. Durations are in beats-relative note values, so they map directly onto an exact rational TempoMap.

  | | Expert | Hard | Medium | Easy |
  | :-- | :-- | :-- | :-- | :-- |
  | 5-fret lane focus | 5 | 5 | 4 (GRYB; Orange rare) | 3 (GRY; Blue/Orange rare) |
  | Guitar max chord | 3 notes (no G+O inside), any 2-note shape | 2 notes, no G+O (G+B, R+O OK) | 2 notes, only 1-2 and 1-3 shapes | none |
  | Guitar density | literal | drop sub-16th motion; over 160 BPM drop 1 in 4 eighths | strong quarter notes | about half notes |
  | Guitar sustain gap | ≥1/32 (1/16 standard) | same as Expert | about 1/4 | ≥1/4 (pulled back a further 1/16) |
  | Pro Keys chord / span / jump | 4 notes / 12 st / — | 2-3 notes / 11 st / 7th | 2 notes / 9 st / 6th | 1 note / — / 5th (7 st) |
  | Drums | literal | kicks thinned; no 16th rolls at ≥140 BPM; 8th hats up to about 170 BPM | no hits between hat gems; max 2 limbs; quarter hats at ≥140 BPM; kick on quarters above about 100-110 BPM | never kick+hand; 2-hand OR kick+snare grooves; ≥170 BPM 1 kick/bar |

- The RBN reduction model is "remove, never move". This fits an architecture where a selector chooses among measured events and never creates or moves a time. A few RBN practices do alter content, though:
  - quantizing to a 16th grid
  - pitch-bend grace gems one button lower
  - authoring block harmonies with identical timing "even if the timing in the audio is not exactly the same"
  - the optional extra kick on Easy drums ("on a quarter or eighth note grid")
  - chord pickups rewritten as the next chord's root

  An automatic system would have to either skip these or apply them only in exporters.
- Pitch to lane for 5-lane parts can be implemented as relative contour within a section:
  - Rank the section's pitch classes or chords.
  - Keep a stable note-to-lane assignment across repeats.
  - Wrap runs (G/R/Y, then R/Y/B, then Y/B/O).
  - Reset per section for bass, because bass changes register.
  - For lower tiers, compress to 4 or 3 lanes, but use each Expert lane at least once.
- Vocals are the one part where timing comes from the audio rather than a grid. RB tolerates about 30-40 ms of stem misalignment, and vowel onsets, not consonant onsets, define note starts. A pitch-tube chart should therefore time notes from voiced (vowel) onsets.

### Gaps
- The "Quick Guide to Reduction Rules" thread on RhythmGamingWorld returned 404 at both URLs tried.
- The C3 *Rock Band 3 Customs Book* PDF ([announcement](https://rhythmgamingworld.com/rock-band-3-customs-book/), May 9, 2024, by doa; PDF at keepitfishy.com) was not read.
- RBN Pro Guitar authoring rules were not fetched; that page exists in the C3 mirror ([RBN Pro Guitar Authoring](http://docs.c3universe.com/rbndocs/index.php?title=Pro_Guitar_Authoring)).
- No Harmonix-internal rule on maximum notes per second per difficulty was found. All density rules are stated in note values and BPM thresholds.

---

## Q3. Rocksmith, keysounded games (beatmania IIDX/BMS, O2Jam, DJMAX), osu!mania, Beat Saber, DDR/StepMania and Taiko: does each chart follow one instrument or the whole mix?

### Takeaway
Two groups chart one instrument per chart:
- The band games (RB, GH, CH, YARG, PS, Fortnite Festival) and Rocksmith (lead, rhythm and bass arrangements).
- Keysounded games. Here every playable note *is* a sample cut from the song (BMS `#WAVxx`), and anything the player does not play goes on an autoplay BGM channel (BMS channel 01). The playable lanes are therefore whatever instrument lines the charter chose to make playable.

The other group charts the whole mix: osu!mania, Beat Saber, DDR/StepMania and Taiko-style games. Their community rulebooks still require every note to correspond to an audible sound or "layer". osu!taiko also requires that the layer being followed be discernible, and Beat Saber explicitly lets mappers follow drums, lead, bass, synths or vocals.

### Cited Findings

**Rocksmith**
- Rocksmith 2014 offers "three different development paths for lead, rhythm, and bass guitar respectively" and lets players set song difficulty.
- It was removed from digital storefronts on Oct 20, 2023 when its music licenses expired, and returned to Steam on Dec 19, 2024 as "Rocksmith 2014 Edition REMASTERED LEARN & PLAY".
- Rocksmith+ is a subscription service released Sep 6, 2022.

  All three points: [Wikipedia: Rocksmith 2014](https://en.wikipedia.org/wiki/Rocksmith_2014)
- From search-result snippets of the CustomsForge "Dynamic Difficulty Creator" (DDC) threads, which are community sources and were not opened ([CustomsForge DDC thread](https://customsforge.com/topic/2863-dynamic-difficulty-creator/)):
  - Custom arrangements are authored as single max-difficulty charts with sections and phrases, and DDC generates the dynamic-difficulty levels per phrase.
  - The number of levels depends on the notes in each phrase. Snippets mention "levels from 0 to 19" and a limit of 30.
  - Unverified.

**BMS (the open format modelled on beatmania IIDX)** (from [hitkey's BMS command memo](https://hitkey.nekokan.dyndns.info/cmds.htm), last updated 2014-07-11, which the author calls "only my memo", not an official specification)
- Channels:

  | Channel | Meaning |
  | :-- | :-- |
  | 01 | BGM: the `#WAVxx` sound placed there plays automatically |
  | 11-15 | player-1 keys 1-5 |
  | 16 | scratch (turntable) |
  | 17 | free zone |
  | 18-19 | keys 6-7 |
  | 21-29 | player-2 side |
  | 31-39 / 41-49 | invisible objects: not displayed, judged or scored; used to change the sound assigned to a key |
  | 51-59 / 61-69 | long notes |
  | D1-D9 / E1-E9 | landmines |

- A `#WAVxx` object placed on a note channel is "an audio object that the player should perform".
- Long notes use `#LNTYPE 1` (RDM) or `#LNTYPE 2` (MGQ), or `#LNOBJ`.
- `#RANK` sets the judge window (0 VERY HARD to 3 EASY); `#DIFFICULTY` takes values 1-5.
- A BME-to-.chart conversion maps ANOTHER, HYPER, NORMAL and BEGINNER to Expert, Hard, Medium and Easy. It uses an `A` event type for "auto-play notes (equivalent to BME channel 01)", and adds a keysound number to every note. Keys 1-7 and the scratch map to BME channels 11-15/18-19 and 16. — [GGCF BMS Conversions](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Chart-File-Formats/chart-format/Miscellaneous/BMS-Conversions.md)
- beatmania IIDX is played on seven buttons and a turntable (single play), or fourteen buttons and two turntables (double play). Levels have been rated 1-12 since *12 HAPPY SKY*. Later mechanics include Charge Notes and Backspin Scratches. — [Wikipedia: Beatmania IIDX](https://en.wikipedia.org/wiki/Beatmania_IIDX). The article says nothing about keysounds.

**osu!mania** (from [osu! wiki: osu!mania](https://osu.ppy.sh/wiki/en/Game_mode/osu%21mania) and the [osu!mania ranking criteria](https://osu.ppy.sh/wiki/en/Ranking_criteria/osu%21mania))
- Key counts:
  - "Originally made as an imitation of the *Beatmania* style of playing".
  - Key counts are variable. Converted maps use about 4-7 keys; the xK mod allows 1-9; Co-op allows 2-18.
  - Ranked maps above 10K must use a defined playstyle (10K2S, DP, EZ2AC, 10K8K, 9K9K).
- Following the music:
  - "Every note should correlate to a sound present in the music. This should be a distinct sound, but can also coherently represent a continuous sound with an indistinguishable start or end."
  - Simplification is allowed where following the music exactly would be unplayable or cause a difficulty spike.
- Keysounding:
  - Defined as "Hitsounding using samples extremely similar or directly from the song in their respective places", which "usually provides low feedback to the player".
  - "Do not use keysounds without hitnormal support", except "when keysounds extracted directly from a song are used as a replacement for a song's audio".
- Hard floors, referenced to about 180 BPM in 4/4 and scaled for tempo:
  - long notes held at least 28 ms
  - at least 35 ms between objects, and at least 24 ms from a long-note end to the next object in the same column
  - "not more than 6 notes pressed at any given moment in Insane or lower"
- Tier guidelines:

  | Tier | Rhythm | Long notes | Chords |
  | :-- | :-- | :-- | :-- |
  | Easy | "mostly 1/1, occasional 1/2"; no consecutive 1/4; at most 5 consecutive 1/2 | held at least 1 beat; releases at least 1 beat apart | at most 2 notes |
  | Normal | no consecutive 1/6 or faster | held at least 1/2 beat | 4K: at most 2 notes; 7K: at most 3 |
  | Hard | no consecutive 1/8 or faster; trills at most 9 notes | held at least 1/4 beat | 4K: at most 3 notes; 7K: at most 4 |

  Insane: "Avoid unjustified spikes in difficulty. Difficulty should be representative of the song's intensity."

**osu!taiko (a Taiko no Tatsujin-style mode)** (from [osu!taiko ranking criteria](https://osu.ppy.sh/wiki/en/Ranking_criteria/osu%21taiko))
- "Every note must be clearly assignable to a musical layer or layer unit it tries to represent". Improvising must "enhance a current layer of the song or add a new one".
- "Avoid following multiple layers of the song if it is unclear which rhythm is being prioritised. Players should be able to discern what part of the song is being followed."
- Custom hitsounds should be drum-related: "Heavier/lower tones should be set as don and ... lighter/higher tones ... as kat".
- In the lowest difficulty (Kantan), a rule says "Notes must be at least 1/2 of a beat apart" (1/3 for swing). A guideline says "1/1 patterns should not be longer than seven notes". The difficulties are named Kantan, Futsuu, Muzukashii, Oni and Inner Oni.

**Beat Saber** (from [BSMG wiki: Basic Mapping](https://bsmg.wiki/mapping/basic-mapping.html) and [BSMG wiki: Downmapping](https://bsmg.wiki/mapping/downmapping.html))
- "You'll place blocks on one or more of the main instruments in the song: the drum beat, lead instrument, bass, synths, or even vocals."
- Most songs use 1/1, 1/2 or 1/4 precision; "You should not need to use less than 1/4 cursor precision for most songs including mapping to vocals."
- Emphasis: use a double hit "when the sound is 'bigger' or you have two different instruments hitting on the same beat".
- Downmapping:
  - "Reduce the overall note density of each difficulty by approximately 20%".
  - Expert simplifies sustained 1/8 and 1/6 from Expert+; Hard simplifies 1/4; Normal simplifies 1/2; Easy simplifies further 1/2 and/or 1/1.

**DDR / StepMania** (from [Donahue, Lipton & McAuley, "Dance Dance Convolution", ICML 2017](https://arxiv.org/abs/1703.06891))
- Players step "at specific, musically salient points in time". "Charts tend to mirror musical structure: particular sequences of steps correspond to different motifs ... entire passages may reappear as sections of the song are repeated."
- "While not every onset in our data corresponds to a DDR step, every DDR step corresponds to an onset."
- Packs typically "contain one chart for each of five difficulty levels". "The lower difficulty charts are not strict subsets of the higher difficulty charts."
- "An increase in difficulty corresponds to increasing propensity for steps to appear at finer rhythmic subdivisions. Beginner charts tend to contain only quarter notes and eighth notes".
- Statistics:
  - A step can fall on "up to 192 different locations (subdivisions) within each measure", but measures hold "roughly 6 steps on average".
  - About 84% of steps are single arrows.
  - Fraxtil: 90 songs, 450 charts, 3.135 steps/s. ITG: 133 songs, 652 charts, 2.584 steps/s.
  - StepMania Online distributes over 350 GB of packs covering more than 100k songs.

### Inferences
- For per-instrument charts, the closest existing models are:
  - **Rock Band**, for one instrument per chart with tiers.
  - **Keysounded BMS/IIDX**, for an "other" or melody chart. Notes carry the instrument's own audio, and everything else goes to a BGM track. A split-beatmap "other" part is closest to a keysounded lane set.
- Whole-mix games still pick a layer at any moment. The osu!taiko criteria and BSMG guidance suggest that even a single-chart design benefits from per-instrument onset streams: the chart can switch layers deliberately while keeping the followed layer audible and consistent.
- In DDR, lower charts are not strict subsets of higher ones. Unlike in RB, the tiers can follow different layers at different difficulties. A selector that only chooses among measured events can still produce this, as long as the lower-tier candidates are drawn from the same event pool.

### Gaps
- No primary source was found on how O2Jam or DJMAX charters assign instrument lines to lanes, or on their formats (the O2Jam OJN/OJM docs were not fetched). DJMAX keysound conventions are undocumented in what I read.
- No source was found for how IIDX charters choose which instrument the scratch lane or the keys follow, or for the claim that missed notes go silent. Neither Wikipedia nor the BMS memo states it.
- No official documentation of Taiko no Tatsujin charting conventions was found; osu!taiko criteria are only a proxy. Official Bandai Namco charting rules are not public as far as I found.
- No official Ubisoft documentation of Rocksmith arrangement XML or Dynamic Difficulty was found. Only Wikipedia and community DDC forum posts.
- Rocksmith+ instrument additions (piano, drums) and the service's 2026 status were not verified.

---

## Q4. Which instruments get charted in practice and why; how sustained/legato notes, chords and melodic lines are handled; how per-instrument difficulty ratings are set

### Takeaway
**Instruments in practice:**
- Guitar, bass, drums and vocals are universal across RB, GH, CH, YARG and Fortnite Festival.
- RB3 added keys (5-lane and Pro). The GH lineage and the customs formats add rhythm and co-op guitar, 6-fret GHL and Pro/Real modes.
- No "other" part exists. Synth, horn or string lines have no lane unless they are folded into a guitar or keys chart, and the RBN docs limit each chart to one performer's line at a time.

**Sustains, chords and melodic lines:**
- Sustains are kept only when long enough to "whammy". There are tempo-dependent minimum lengths, and the gap before the next note grows as difficulty falls.
- Chords shrink, and are limited in span and size, at each tier.
- Melodic lines use relative contour and wrapping.

**Difficulty ratings:** each part gets its own tier. RB uses 0-6 dots plus a "devil" tier; customs use `diff_*` numbers in song.ini. RBN guidance says the band rating should usually be the average of the parts.

### Cited Findings
- The RBN authoring index lists drums (with Pro markers), 5-button guitar/bass, 5-lane keys, vocals, harmonies, Pro Guitar/Bass and Pro Keys. — [RBN Authoring index](http://docs.c3universe.com/rbndocs/index.php?title=Authoring)
- One line per chart:
  - "Only author one guitar part at once ... jump back and forth between guitarists to highlight the most fun/interesting parts, but you can only do one at a time."
  - "Only author one drum track at a time. The player can't play a mix of studio and electronic drums at the same time."
  - "Author the most prominent part, not just the hardest part" (vocals).

  — [RBN Common Authoring Mistakes](http://docs.c3universe.com/rbndocs/index.php?title=Common_Authoring_Mistakes)
- Bass audibility: "Bring up the bass in the mix ... This game isn't fun to play if you can't hear what you're playing." — [RBN Common Authoring Mistakes](http://docs.c3universe.com/rbndocs/index.php?title=Common_Authoring_Mistakes)
- RB authors use the separated stems: "Solo and listen to each stream", and Pro/5-lane keys chart the right hand. — [RBN Drum Authoring](http://docs.c3universe.com/rbndocs/index.php?title=Drum_Authoring); [RBN Pro Keyboard Authoring](http://docs.c3universe.com/rbndocs/index.php?title=Pro_Keyboard_Authoring). The overview prescribes stems, or "If you do not have stems use a high quality mp3 file." — [RBN Authoring index](http://docs.c3universe.com/rbndocs/index.php?title=Authoring)
- A 2016 forum post walks through the RBN guitar/bass rules and argues against charting other instruments' parts on the guitar/bass tracks. This is one user's opinion, seen only as a search snippet ([RhythmGamingWorld forum](https://rhythmgamingworld.com/?p=394585)).
- Sustains and legato:
  - Guitar durations only above a dotted 8th (over 100 BPM) or an 8th (under 100 BPM); the sustain gap is at least 1/32, 1/16 standard; tails that are too short become plain notes. — [RBN Guitar and Bass Authoring](http://docs.c3universe.com/rbndocs/index.php?title=Guitar_and_Bass_Authoring)
  - Keys sustains are gapped by tempo because chords "are usually held by a sustain pedal". — [RBN 5 Lane Keyboard Authoring](http://docs.c3universe.com/rbndocs/index.php?title=5_Lane_Keyboard_Authoring)
  - Vocal legato is shown with `+` slides, with gaps between notes. — [RBN Vocal Authoring](http://docs.c3universe.com/rbndocs/index.php?title=Vocal_Authoring)
  - Untimed feedback or ambient sound becomes 16th-note streams, and very fast strumming or rolls become tremolo/roll lanes with a 160 ms threshold. — [RBN Guitar and Bass Authoring](http://docs.c3universe.com/rbndocs/index.php?title=Guitar_and_Bass_Authoring)
- Difficulty ratings:
  - "Rock Band uses a tiered system to identify a song's difficulty ... Warmup, Apprentice, Solid, Moderate, Challenging, and Nightmare. To assign the Impossible tier, click on the devil head icon ... The band difficulty rating should usually be an average of the other parts." — [RBN Magma](http://docs.c3universe.com/rbndocs/index.php?title=Magma)
  - Customs store one `diff_*` number per part (see Q1). — [GGCF song.ini Standard Tags](https://github.com/TheNathannator/GuitarGame_ChartFormats/blob/main/docs/Chart-File-Formats/song-ini/Standard-Tags.md)
  - Fortnite Festival has four difficulties per instrument. Per Epic help pages (search snippet, page not opened), difficulty levels "vary between songs and between instruments". — [Wikipedia: Fortnite Festival](https://en.wikipedia.org/wiki/Fortnite_Festival); [Epic help: Getting started in Fortnite Festival](https://www.epicgames.com/help/fortnite-festival-c-44153013/a16638164) (returned 403 to my fetch)
- Community reverse-engineering, from search snippets of forum posts (not official): RB stores a hidden numeric "rank" per instrument, reportedly spanning about 80-600, with per-instrument tier cutoffs that changed between games. — [RhythmGamingWorld: song database thread](https://rhythmgamingworld.com/?p=389059)
- Crowdsourced RB, Phase Shift and Clone Hero drum charts as ground truth ([Zehren, Alunno & Bientinesi, Signals 2023, "High-Quality and Reproducible Automatic Drum Transcription from Crowdsourced Data"](https://www.mdpi.com/2624-6120/4/4/42); code at [GitHub: MZehren/ADTOF](https://github.com/MZehren/ADTOF)):
  - Game annotations "supported up to ten instruments as well as two levels of dynamics". The authors reduce them to 5 classes: KD, SD, TT, HH, CY+RD.
  - The red pad is ambiguous ("a hit on either a snare drum or a hi-hat, depending on the game settings", i.e. the disco flip). Yellow cymbal maps mostly to HH (1,043,200 notes); blue and green cymbals map to CY+RD.
  - Timing: original annotations' hit rate plateaus near **40 ms** tolerance, and only reaches the **20 ms** plateau after beat-based alignment.
  - Dataset sizes: ADTOF-RGW 1,739 tracks (114 h); ADTOF-YT 2,924 tracks (245 h).
  - The ISMIR 2021 ADTOF paper is cited on the GitHub page (pp. 818-824) but was not read.

### Inferences
- A pipeline producing drums, bass, guitar, keys, vocals and "other" exceeds the RB-family parts list by one ("other"). Rock Band's answer to instruments without a part is to fold notable lines into an existing part or omit them. A keysounded-style "other" chart is the nearest precedent; see Q3.
- Per-part difficulty is conventionally a **separate 0-6 style tier per instrument**, plus a band value averaged from the parts. RB's rank cutoffs are undocumented, so an automatic system will need its own density- or pattern-based rating per part. Note-per-second and subdivision statistics, as used by BSMG and DDC, are the documented proxies.
- Chart-derived ground truth is not tight in timing. ADTOF measured about 40 ms precision for crowdsourced drum charts before re-alignment, and RB vocals tolerate 30-40 ms. Using RB/CH customs as benchmark references at 5/10/20 ms tolerances would need re-alignment first.

### Gaps
- No official Harmonix numeric tier thresholds per instrument; only forum-derived values.
- Clone Hero's displayed difficulty scale (for example whether `diff_*` is 0-6, or -1 for "no part") is not verified.
- No sources were found that state *why* specific instruments (for example horns or strings) were excluded from Rock Band or Guitar Hero, beyond the one-performer-per-chart rule and controller constraints. Any such claim would be inference.
- No source was found on how YARG or Clone Hero compute or display per-part difficulty (no chart-analysis-based ratings found in fetched docs).
