# Track SPLIT: one chart per instrument ("split beatmaps")

Branch `worktree-agent-ab38ce39b01f02118`. Brief: the coordinator's message of 2026-12-09
(the human: "beatmaps for each main stem line (instrument) ... find online MP3s and their
associated beatmaps in research papers").

## Summary

- **Built.** Split charts (chart ids `<instrument>.<tier>`, and since the coordinator's
  contract change d9a6710 and `split_v1` 0.4.0 `instrument` and `lanes` on each chart); the
  selector `split_v1` (Rock Band Network conventions: lower tiers are reductions, lanes by
  pitch rank per 4-bar window, chord limits per tier, kit lanes for drums; off-grid events
  per instrument); the benchmark `tier_b_slakh_split` (20 BabySlakh excerpts, CC BY 4.0,
  truth shifted by each stem's measured renderer latency); per-instrument metrics with
  corruption checks (`scripts/split_bench.py`); a per-instrument Tier A gate; five
  approaches as 21 profiles: A transcribe each stem (Basic Pitch), B onsets per stem
  (SuperFlux), C follow the lead, D each instrument on its measured time, E Basic Pitch's
  notes timed finer (four new timing backends). Since 2026-12-10, two more benchmarks:
  `tier_b_slakh_test_split` (32 full-rate excerpts of Slakh2100-redux's test split, which Basic
  Pitch did not train on, section 2.3) and `tier_b_rwc_p_split` (30 excerpts of RWC-P, recorded
  pop, with vocals timed by hand-adjusted F0, section 2.4).
- **Found.** With the tempo detected, measured time beats the grid on every pitched part
  (D2 − A on bass, guitar, piano: p95 −4.8 to −8.6 ms, beyond the intervals). Moving each
  Basic Pitch note to the nearest SuperFlux onset of its stem (`bp_fluxpair`) is the only
  change that brings pitched notes through Tier A's event gate (10.50 and 10.63 ms), and it
  times piano best among variants with pitch (p95 6.3 against 10.3 ms on true stems). The
  attack start of the bass stem's power (`bp_attack`) gives the best bass F1 everywhere, and on
  the grid the only pitched bass that passes Tier A per instrument. Drums, the same in every
  variant, are best on the grid.
- **Shipped: `--profile split`** (split_v1 0.6.1, section 6.7). Since 3b626c7 `split` is
  `split_bass808`: this profile (now `split_bp_only`) plus track E's bass-stem 808 notes
  (docs/tracks/E.md, "Bass-stem 808 events"; DECISIONS). `split_bp_only` is `split_bp_attack_mixed`
  without "other", the winner under the per-instrument gate that the coordinator adopted.
  - It charts drums, bass, guitar, piano and vocals, and skips an instrument whose stems
    were flagged empty.
  - Its whole-song charts are the default's, byte for byte: user song 1, 39 Tier A items and the
    808 set. Its whole-song gate is the default's (2.17 and 2.54 ms).
  - Drums and bass pass the per-instrument gate. Guitar, piano and vocals ship ungated.
  - The drums' easy tier takes the default's easy target. On user song 1, the 808 set and Tier A
    it is the default's easy tier and holds every 808 the default holds (user song 1 142 of 142).
    On Slakh it holds 87 of 91. The 4 it misses are in one song, for a reason section 6.7
    gives.
- **Winner.** As BENCHMARK.md stood: `split_bp_fluxpair_mixed` (E-pair events; drums on the
  grid, pitched parts off it too). With a per-instrument gate, which I recommended and the
  coordinator adopted: `split_bp_attack_mixed` without "other" (section 7.5). End to end on
  13 separated songs, expert, F1 at 10 ms / timing p95: drums 0.766 / 7.9 ms, bass 0.406 /
  22.9 (E-att's on-grid bass 0.477 / 26.5), guitar 0.545 / 30.0, piano 0.781 / 11.0,
  "other" 0.167 / 39.2. On all 20 separated songs (section 6.6) E-att's bass F1 lead is
  beyond the interval (+0.080 [+0.022, +0.160]).
- **Out of training, the winners hold** (sections 6.9 and 7.6). On the Slakh test split, true
  and separated, `split` is in the leading group of every part it charts and first among the
  eligible basses. Separated, its bass beats every variant, `split_bp_only` by its 808 layer
  (+0.013 [+0.008, +0.018] on F1t at 10 ms). Every lead E had on BabySlakh over Basic Pitch on
  measured time and over the grid holds there, most of them larger, except the piano's over
  the grid, which ties.
- **Vocals have truth now** (section 6.10). Read with rule 2 on RWC-P's F0-timed notes
  (known to about 5 ms, not 3), E-band's timing wins, and the shipped vocals are out on p95t
  (3.3 ms [0.6, 5.4] behind D1). E-band leads them on F1t at 10 ms, +0.020 [+0.005, +0.037],
  p95 tied; with each variant's bias removed the lead doubles. Whether that ranks is
  decision 8. Against RWC-P's MIDI at 50 ms, measured drums and bass beat `split`'s grid ones
  (+0.027 and +0.109): a caution for recorded music that cannot rank.
- **Truth ends at the excerpt** (datasets 0.2.0, section 6.8), as chart lengths do. Only hold
  keys move, all up: piano easy hold precision at 50 ms, separated, 0.537 → 0.554. Onset
  keys, and so the ranks, do not move.
- **Absorb changes no rank** (split_v1 0.7.0, main 9009eb7; section 6.11).
  - Only the drums move. Expert recall falls by up to 0.011 as the kicks inside the 808s go.
    F1 and p95 tie on Slakh.
  - Every leading group keeps its members on all five sets. On Tier A, drums p99 stays 2.3 to
    5.2 ms.
  - Expert drums hold 3.7 to 7.5 times as many 808s. On Slakh, hold recall at 50 ms goes from
    0.06–0.12 to 0.64–0.80, with precision 0.94 to 0.98.
  - On RWC-P hold precision falls, 0.689 → 0.485.
- **Holds** (split_v1 0.3.0, section 6.6). Every split chart now holds the way the default
  does: the same planner, and the same lattice with 808 lengths on kicks.
  - Onsets do not move. Pitched parts stay within a note; drums take the default's level gate
    (p95 +0.85 ms [−0.08, +1.61] on true stems). The winners stand.
  - On user song 1 the drums chart held the same 808s as the default in hard and expert. Easy
    held 86 of the default's 144, because split easy tiers were sparser. Since 0.6.0 it
    holds all of them (section 6.7).
  - On track S's 808 set, with the true tempo, the drums chart held 32 of the default's 37
    easy 808s, and more than the default in normal and hard. Since 0.6.0 easy is the
    default's.
  - The bass chart misses most 808s. On user song 1 the bass stem's notes start late against the
    kick. On the 808 set Basic Pitch's confidence leaves no bass chart at all. Track E's
    bass-stem 808 events address this; `split` has taken them since 3b626c7 (the 808 layer,
    section 6.9).
  - Hold metrics per instrument and tier are in section 6.6.
- **Not solved.** "Other" (pads, strings, synths) fails the gate in every variant, out of
  training too; vocal truth is known to about 5 ms, not 3; 808 basses sit off the grid.
  Decisions for the human: section 9.

## 1. Research

The full report, with every source, is `SPLIT/research.md` (five research passes; their notes
are in `SPLIT/research_notes/`). What it changed here:

- **No benchmark of human split charts can be had legally.** The only clean per-instrument
  charts with audio are 8 Frets on Fire songs in Debian (guitar only, CC BY-SA 3.0 and Expat).
  YARG's 42-song setlist is licensed "for YARG specifically"; osu!'s terms refuse AI use and
  mass fetching; BMS packages carry no terms. Human charts would also measure agreement with
  one charter, not accuracy (offset conventions differ per format, and charters place notes
  early). So the benchmark is built from transcription data with exact note truth: rendered
  multitracks (Slakh, CC BY 4.0) are the only source exact enough for 5 and 10 ms.
- **Prior work scores loosely.** STRUM (arXiv 2605.12135, May 2026) is the only system that
  separates (htdemucs_6s) and then charts each instrument (drums, bass, guitar, vocals, keys),
  with rule-based lanes. It reports F1 0.84 (drums) to 0.54 (vocals) at ±100 ms, after a
  per-song offset search against its own truth that hides any bias. No chart generator reports
  5/10/20/50 ms. ChartGenEval (arXiv 2607.12857) shows that a whole-chart shift of 15 to 60 ms
  is invisible to chart statistics; its shift and jitter checks are among the corruption
  checks here (section 5).
- **Charting conventions come from the Rock Band Network authoring guides**
  (docs.c3universe.com/rbndocs): one chart per performer; tiers by deleting notes, never moving
  them; 5 lanes following the relative pitch contour, re-mapped per section; chord limits per
  tier; sustains only when long enough and followed by a gap; easy drums never pair the kick
  with a hand. `split_v1` follows these (section 4.2).
- **Truth needs calibrating like a backend.** Slakh's sampled instruments sound 1 to 20 ms
  after their MIDI note-on, differently per patch (measured here, section 2.2). The E-GMD
  audit (Zenodo 24662153, November 2026) found 13.8 % of E-GMD's test recordings more than
  25 ms from their labels. Basic Pitch was trained on Slakh, so BabySlakh is in-sample for it.

## 2. Data

### 2.1 What exists, and what we can use

| Source | Parts with note truth | Licence | Timing truth | Status here |
|---|---|---|---|---|
| BabySlakh (Zenodo 4603870), first 20 songs of Slakh2100 | drums, bass, guitar, piano, other (no vocals) | CC BY 4.0 | MIDI that drove each stem; 1 to 20 ms renderer latency per patch, measured and removed (2.2) | used: `tier_b_slakh_split` (local, fetched by track T, 1.7 GB) |
| Slakh2100-redux full rate (Zenodo 4599666; 1,710 songs after de-duplication) | as above, 44.1 kHz | CC BY 4.0 | as above, measured again at 44.1 kHz (2.3) | used: `tier_b_slakh_test_split`, 32 excerpts of the test split (2.3); the 104 GB tarball was streamed once and only its test split kept |
| AAM (3,000 generated songs) | band instruments | CC BY 4.0 | generated MIDI | not fetched; zip byte ranges would work |
| E-GMD | drums | CC BY 4.0 | audit offsets per recording | used by track S (`tier_b_egmd_mix`); the split drums chart is the same pipeline |
| RWC-P (RWC 2.0, Zenodo 18656623; annotations rwc-music/rwc-annotations) | every part from aligned MIDI; vocal notes, F0 and beats | CC BY-NC 4.0 (open download since 2026-02-16) | DTW-aligned MIDI, loose (MAD about 20 ms against the F0); vocal notes timed by AIST's hand-adjusted F0 where the voice starts | used: `tier_b_rwc_p_split`, 30 excerpts (2.4) |
| URMP, GuitarSet, MAESTRO, MDB Drums, vocadito | one instrument each | CC0; CC BY 4.0; CC BY-NC-SA 4.0; CC BY-NC-SA 4.0; CC BY 4.0 | hand-corrected or aligned: 20 and 50 ms | not fetched |
| Frets on Fire songs (8) | guitar chart + isolated stem | CC BY-SA 3.0, Expat | human chart: agreement only | not fetched |
| YARG setlist, osu!, BMS, DDC packs | charts | not licensed for this use | | excluded |

Until 2026-12-10 this track downloaded no new data. The human then approved the two larger
sets, full-rate Slakh and RWC-P, both fetched from their official sources (sections 2.3 and
2.4). Tier A's synthetic songs (drums, bass, pad, lead; a bowed "vocal" in `tier_a_struct`)
carry the gate (section 6.1).

### 2.2 `tier_b_slakh_split` (built here)

Twenty 60-second excerpts of BabySlakh (Zenodo 4603870, CC BY 4.0: the first 20 songs of
Slakh2100, rendered from Lakh MIDI with sampled instruments, one stem per instrument, 16 kHz).
Builder: `src/m2m/tier_b_slakh_split.py`; committed manifest (no audio):
`docs/tracks/SPLIT/tier_b_slakh_split.manifest.json`; data in
`shared/datasets/tier_b_slakh_split/` (`python -m m2m.tier_b_slakh_split build` rebuilds it
from `shared/datasets/babyslakh_16k` in about 3 minutes).

- **Parts.** Slakh's instrument classes become five parts: drums, bass, guitar, piano (Slakh
  "Piano": acoustic and electric pianos) and other (organs, strings, brass, reeds, synths,
  chromatic percussion...). `stems/<part>.flac` is the sum of that part's Slakh stems, so
  `--oracle stems` gives the true parts. Slakh has no vocals.
- **Excerpt.** The 60 s window (starting 1 s before a bar line) where the most parts have at
  least 16 onsets, then the most onsets. All 20 songs have drums, guitar, piano; 19 have bass
  and other.
- **Audio.** Upsampled 16 kHz to 44.1 kHz (polyphase, linear phase), so every sample-domain
  setting and calibration of the pipeline means what it was measured for. Nothing above 8 kHz:
  hi-hats and cymbals lose their top (hurts drum classes, not timing truth).
- **Truth.** One event per MIDI note-on of each stem's own MIDI file (the file that was
  rendered; all_src.mid is Lakh's original), timed by that file's clock. Drums by the General
  MIDI percussion map (kick, snare, hihat, tom, cymbal; pedal hi-hat and hand percussion left
  out and counted). Pitched parts: class `note`, `pitch_midi`, `duration_samples`.
- **Ends (0.2.0, 2026-12-10).** A note held past the excerpt ends at its last sample, and its
  `end_beat` follows lattice step 5 (the grid position below when the nearest lies past the
  audio). That is the rule main's lattice applies to every chart since 1148ec5. Before it, 183
  of the 20 excerpts' notes ran up to 7.2 s past the audio (other 81, piano 58, guitar 26,
  bass 18; track E's count, and `lengths_cut_at_end` in case.json). A hold could then match
  only because both it and its truth ran past the audio. Audio files are byte for byte the
  0.1.0 ones; only those lengths and end_beats changed. Five more end_beats changed without a
  length change (4 guitar, 1 other): their notes end inside the audio, but the nearest grid
  position lies past it.
- **Alignment, measured per Slakh stem.** A sampled instrument does not sound at its note-on.
  On each isolated stem, the distance from note-on to the audible start of isolated notes
  (1 ms RMS reaching 10% of the note's peak, 20 dB above what precedes it) gives one constant
  shift per stem; the flux-peak method of `m2m.egmd` is recorded beside it. The two agree
  where attacks are sharp (organs: 1.0 to 2.2 ms by both; piano 3.6 against 4.2; guitar 7.9 to
  8.2 against 9.1): the renderer's patches really do start 1 to 8 ms late, and differently per
  patch. How well one constant fits is the MAD of those distances:

  | stem status | rule | events' source | timing_confidence |
  |---|---|---|---|
  | aligned | MAD <= 3 ms | `truth.slakh` | 1.0 |
  | loose | MAD > 3 ms (slow or velocity-dependent attacks: bowed strings, some basses and guitars) | `truth.slakh_loose` | 0.5 |
  | unaligned | fewer than 6 isolated notes and 8 flux peaks | `truth.slakh_unaligned` | 0.0 |

  Timing statistics at 5 and 10 ms use aligned stems only (`*_tight` metrics); recall and
  precision at 50 ms use everything.
- **Checks.** Every stem of a song must share one MIDI clock (their tempo values differ from
  all_src.mid's by a microsecond per quarter note in six songs: at most 0.44 ms of drift,
  recorded). BabySlakh's `audio_rendered` flags are false for stems whose audio exists and
  sounds; the builder trusts the files and copies the flags.
- **Caveat.** BabySlakh is from Slakh2100's training split, and Basic Pitch was trained on
  Slakh. Basic Pitch's numbers here may be optimistic.

### 2.3 `tier_b_slakh_test_split` (built here): full rate, songs Basic Pitch did not train on

Thirty-two 60-second excerpts of Slakh2100-redux's test split, at its native 44.1 kHz.
Builder: `src/m2m/tier_b_slakh_split.py`, `build-test`. Committed manifest (no audio):
`docs/tracks/SPLIT/tier_b_slakh_test_split.manifest.json`. Data:
`shared/datasets/tier_b_slakh_test_split/`.

- **Source.** Slakh2100 (Manilow, Wichern, Seetharaman and Le Roux, WASPAA 2019) in its
  de-duplicated "redux" release: Zenodo record 4599666, CC BY 4.0, one 104 GB tarball of FLAC
  at 44.1 kHz. Redux has 1,289 training songs, 270 validation and 151 test; 390 duplicates sit
  in `omitted/`.
- **Basic Pitch did not train on the test split.**
  - The paper (Bittner et al., ICASSP 2022, arXiv:2203.09893, section 4): "We use the
    de-duplicated 'redux' version of Slakh, and test on an instrument-balanced subset of 120
    of the non-percussive test-set stems with the least silence"; "A random 5% of tracks from
    the training set are used for validation".
  - The released training code (spotify/basic-pitch) says the same. In
    `basic_pitch/data/datasets/slakh.py`, each track keeps mirdata's split (mirdata's default
    Slakh is 2100-redux, whose split is the track's directory), and omitted tracks and drum
    stems are skipped. `tf_example_deserialization.py` trains on the train split and
    validates on the validation split.
  - One doubt remains. Table 1 of the paper counts Slakh as 1,590 training and 120 test
    "tracks", and those sum to all 1,710 redux songs. MAESTRO's row does the same (1,154 + 128
    = 1,282, all of MAESTRO v2). Read literally, test-split songs outside the 120 evaluated
    stems could have been trained on. The code says they were not, and the table cannot rule
    it out. These songs are out of training by the code, not certainly by the paper.
- **The other models.**
  - BS-RoFormer SW, the separator, does not disclose its training data, so Slakh may be in it.
  - Beat This!'s training data (CPJKU's annotation collection) has no Slakh.
- **Fetch.**
  - The tarball's members are shuffled, so no byte range holds the test split. It was streamed
    once from Zenodo with parallel ranged requests, and only `slakh2100_flac_redux/test/` was
    written to disk.
  - The stream's MD5 was checked against Zenodo's over all 104 GB.
  - The first attempt died at 11 % on an `IncompleteRead` that the retry did not catch. It was
    fixed and restarted from the start, since a gzip stream cannot resume.
- **Selection.**
  - The 151 test songs are sorted, shuffled with seed 2100, and built in that order until 32
    pass.
  - An excerpt must hold drums, bass, and guitar or piano, with at least 16 onsets each
    (`REQUIRED_PARTS`). So every song tests the parts this track ranks. Songs that fail are
    skipped and listed in index.json's `skipped`.
- **Why 32 excerpts of 60 s.**
  - Separation is the cost. It was estimated at 11.5 minutes per audio minute and measured at
    7.0 (section 8), so the 32 audio minutes took 3.7 hours, one heavy job at a time on a
    machine shared with tracks E and C, plus about 1.5 hours of other runs.
  - The bootstrap resamples songs, so intervals narrow with the square root of the song count.
    32 songs instead of BabySlakh's 20 makes them about 20 % narrower; 40 would buy another
    10 % for about another hour of separation (1.5 by the estimate the choice was made on).
  - Thirty-two sits inside the coordinator's 30 to 40.
- **Excerpt, truth and alignment** are those of 2.2, at the native rate: no resampling, so
  hi-hats and cymbals keep their top. The per-stem latency is measured again, below.
- **What was built** (0.2.0, in 4 minutes):
  - 32 songs passed of the first 35 in the shuffled order. Track01882 and Track02045 lack a
    bass in their best excerpt. Track01957 is in 3/8, which the builder's tempo map cannot
    hold: its bar grid needs a whole number of beats per bar, and a 3/8 bar is 1.5.
  - Every song has drums, bass, guitar and piano; 31 have "other".
  - 45,141 truth events: guitar 14,247, drums 11,286, piano 9,148, other 6,231, bass 4,229.
    292 lengths are cut at the excerpt's end (other 104, guitar 89, piano 76, bass 23).
  - On disk: 7.5 GB for the extracted test split (all 151 songs), 362 MB for the set.
- **The renderer latency at 44.1 kHz** (320 stems, the method of 2.2; BabySlakh's 209 stems
  beside it):

| part | test split: aligned / loose / unaligned stems | test split: shift of aligned stems, median (p10 to p90) | BabySlakh: aligned / loose / unaligned | BabySlakh: median (p10 to p90) |
|---|---|---|---|---|
| drums | 31 / 1 / 0 | 1.7 ms (0.7 to 6.7) | 20 / 0 / 0 | 1.5 ms (0.7 to 7.5) |
| bass | 21 / 9 / 4 | 7.5 ms (3.2 to 20.3) | 13 / 7 / 2 | 9.8 ms (6.7 to 16.9) |
| guitar | 26 / 27 / 34 | 10.3 ms (8.3 to 18.1) | 14 / 12 / 17 | 8.2 ms (7.6 to 9.1) |
| piano | 45 / 2 / 5 | 8.1 ms (2.7 to 11.3) | 27 / 0 / 5 | 6.5 ms (1.5 to 9.9) |
| other | 38 / 42 / 35 | 8.1 ms (1.0 to 15.5) | 20 / 48 / 24 | 5.6 ms (1.1 to 10.3) |

  - The latencies are of the same size at the native rate, so BabySlakh's 16 kHz audio did
    not distort them. Drums sound within 2 ms of the note-on; pitched patches lag 6 to 10 ms.
  - The two methods agree as before: attack start minus flux peak, median −0.2 ms (p10 −4.5,
    p90 13.1; BabySlakh −0.2, −5.3 and 14.8).
  - 69 % of the truth events are tight (`truth.slakh`), against 65 % on BabySlakh.
  - "Unaligned" counts stems with no note in the excerpt too (42 here, 26 on BabySlakh), and
    stems with too few notes to measure (18 and 9).
  - Guitar is the loosest part. 13 of its stems here (12 on BabySlakh) measure 30 to 38 ms,
    past the 30 ms the builder accepts as a shift. Their notes keep the note-on and count as
    unaligned, so they are out of the tight metrics.
  - Full output: `shared/cache/split/scratch/latency_slakh_test.txt`.

### 2.4 `tier_b_rwc_p_split` (built here): recorded pop songs, for the vocals

Thirty 45-second excerpts of RWC-P, the first set here with vocal note truth. Builder:
`src/m2m/tier_b_rwc_p_split.py`. Committed manifest (no audio):
`docs/tracks/SPLIT/tier_b_rwc_p_split.manifest.json`. Data: `shared/datasets/tier_b_rwc_p_split/`
(`python -m m2m.tier_b_rwc_p_split build` rebuilds it byte for byte in about 80 s).

- **Source.** RWC Music Database: Popular Music (Goto, Hashiguchi, Nishimura and Oka, ISMIR
  2002). It holds 100 songs written and recorded for research by professional musicians
  (Japanese and English pop), mixed in a studio, with no stems.
- **Audio route.** Until 2026 the audio came on CDs, by application to AIST. Since 2026-02-16
  it is an open download on Zenodo as "RWC 2.0": record 18656623, by Goto, Balke and Müller,
  licensed CC BY-NC 4.0. Fetched: `RWC-P.zip` (4.07 GB, MD5 checked against Zenodo's).
- **Annotations.** From rwc-music/rwc-annotations, CC BY-NC 4.0 (Balke et al., "RWC
  Revisited", TISMIR 2026). Fetched at commit 0a1a6c3 as GitHub's tarball, with the commit
  and the tarball's SHA-256 recorded.
- **Nothing for the human to sign or buy.** The application route predates RWC 2.0. The one
  obligation is the licence's: no commercial use, and attribution (the manifest's
  `attribution`).
- **Annotations used.** Each one says where its timing comes from:
  - aligned MIDI: transcriptions by Japan's karaoke industry, warped onto the recording with
    DTW and checked by listening in 2026. No millisecond accuracy is claimed;
  - the vocal mapping: which MIDI tracks are the voice, and how many semitones above it they
    are written. The F0 confirms the offset's octave on all 100 songs;
  - AIST's melody F0 (Goto, ISMIR 2006), in 10 ms frames, with 0 Hz where no melody sounds.
    It was initialised from the vocal track before mixdown where one existed and adjusted by
    hand on the recording, so the audio times it, not the MIDI;
  - AIST's beats and downbeats, likewise adjusted by hand.
- **Truth.**
  - The tempo map has an anchor on every annotated beat, and bars from the downbeats.
  - Each MIDI note-on in the excerpt is one event. The mapped tracks are vocals. Channel 10 is
    drums, by Slakh's General MIDI map. Every other track goes by its General MIDI program:
    piano, guitar, bass, or other.
  - A vocal note paired with a voicing onset of the F0 is timed by that onset
    (`truth.rwc_f0`). A voicing onset is the first voiced frame of a run of at least 30 ms
    after silence; the pairing is one to one, nearest first, within 150 ms and 1.5 semitones.
  - Every other event keeps its MIDI note-on (`truth.rwc_midi`), which splitmetrics treats as
    loose. So the `*_tight` metrics score vocals on F0-timed notes only, and the other parts
    have no tight truth.
  - Pitched notes keep their MIDI length. A note held past the excerpt ends at its last
    sample, by the rule of 2.2 (0.2.0): 227 lengths are cut (other 73, piano 66, guitar 53,
    vocals 22, bass 13), the longest by 34.1 s.
- **The MIDI is loose, measured on the voice.**
  - Over all 100 songs, a median 35 % of a song's vocal notes pair with a voicing onset
    (13,071 notes in all).
  - On those pairs, the F0 onset comes a median 13.9 ms after the MIDI note-on, with a MAD of
    19.9 ms. Only 44 % are within 20 ms of it, and 85 % within 50 ms.
  - Per-song medians run from −11 to +38 ms (5th to 95th percentile).
  - The pairs themselves are sound: widening the pitch tolerance from 1 to 2.5 semitones
    pairs 31 to 42 % of the notes and leaves those numbers unchanged.
  - So MIDI-timed truth ranks at 50 ms, and the F0-timed vocals are the only RWC-P truth for
    5 and 10 ms.
  - How the MIDI fits the drums is measured from the benchmark's own ADTOF events (section 6.10).
- **F0-timed onsets are vowel onsets.** The voice has a pitch only from the vowel, after any
  unvoiced consonant (k, s, t, h, p), and rhythm in singing is heard near the vowel's start.
  A detector that fires on the consonant shows as negative bias against this truth.
- **Excerpts.**
  - Each excerpt starts 1 s before an annotated downbeat and stays inside the annotated music.
  - The window chosen is the one with the most vocal note-ons, then the most onsets of all.
  - The mix is cut with 20 ms fades and is otherwise unchanged (44.1 kHz, 16 bit, stereo).
- **Selection.**
  - The 100 songs are shuffled with seed 2002 and built in that order until 30 pass.
  - Two songs are left out:
    - RWC_P009, whose drum MIDI holds transcription errors (Balke et al. 2026);
    - RWC_P026, whose mapped vocal track is, in the chorus, "the back vocals or some
      instrument" (the mapping's own comment). Its excerpt would have been that chorus.
  - The mapping's other comments do not matter here. Octave slips (P003, P031) and an upper
    harmony at three places (P099) touch pitch, not timing. Sub-vocal tracks (P031, P073) are
    sung lines in the vocal stem, so they stay vocals, MIDI-timed.
  - The set has 16 male singers, 13 female and one group, and 26 Japanese songs to 4 English.
- **Truth counts** (30 excerpts):

  | part | events | timed by |
  |---|---|---|
  | vocals | 1,157 and 2,043 | F0 voicing onset (36 % of the excerpts' vocal notes); MIDI |
  | drums | 10,079 | MIDI |
  | bass | 4,697 | MIDI |
  | guitar | 16,586 | MIDI |
  | piano | 5,375 | MIDI |
  | other | 6,977 | MIDI |

- **Why 30 excerpts of 45 s.**
  - Separation is the cost. It was estimated at 11.5 minutes per audio minute and measured at
    7.9 (section 8), so the 22.5 audio minutes took about 3 hours, one heavy job at a time.
  - A 45 s window from the densest vocal section holds a median of about 100 vocal onsets.
  - The bootstrap resamples songs, so more songs narrow the intervals and longer excerpts do
    not.
- **Caveats.**
  - With no stems, every run is separated (`--oracle stems` cannot exist here).
  - Beat This!, the tempo backend, trained on RWC pop. Its README warns that results on its
    training data may be unfairly good, so the detected tempo is in-sample here and flatters
    the on-grid selections.
  - BS-RoFormer SW does not disclose its training data.
  - Basic Pitch did not train on RWC. Its training data is GuitarSet, MAESTRO, Slakh, iKala and
    MedleyDB (Bittner et al. 2022, Table 1).
  - The separated vocal stem carries backing vocals that the karaoke melody does not list.
    That lowers precision alike for every variant.

## 3. Brainstorm

Five ways to get a chart per instrument, and why each was or was not built.

| # | Approach | Idea | Expected strength | Expected weakness | Built as |
|---|---|---|---|---|---|
| A | Transcribe each stem | Separate (BS-RoFormer SW, 6 stems), transcribe every pitched stem (Basic Pitch), drums by ADTOF; one selector run per instrument | Pitch gives lanes, durations give holds, chords come for free | Basic Pitch's frame timing (11.6 ms frames); bleed between stems becomes notes in the wrong chart | `split_bp` |
| B | Onsets per stem | Same separation, SuperFlux onsets per stem, no pitch | Cheap; continuous time | No pitch (no lanes); late on legato; one onset per strum or per chord | `split_flux` |
| C | Follow the lead | One "lead" chart: per 4-bar window the pitched instrument (not bass) with the most salient events | What a player of a vocal/lead part expects; immune to which stem the separator put the lead in | Only one melodic chart; no truth for "lead", so precision only | `split_bp_lead` |
| D | Each instrument on its own time | Split charts judged at measured samples, off-grid events eligible | An instrument that sits behind the beat (renderer latency here, a laid-back bass in real songs) keeps its own time | Detector noise lands directly in the judged time | `split_bp_measured` |
| E | Better note timing | Basic Pitch decides that a note exists, its pitch and its length; its time comes from finer evidence: sub-frame onset activations, flux in the note's own harmonic bands on the stem, the nearest SuperFlux onset, or (bass) the attack start of the stem's power | Attacks the one known blocker (Tier A gate) | Harmonic bands overlap in chords; flux is late on soft attacks | `events.bp_subframe`, `bp_noteband`, `bp_fluxpair`, `bp_attack` (`src/m2m/backends/events_split_notes.py`), each with `_timed` and `_measured` profiles |
| F | Mix onsets, stem attribution | Detect on the mixture (best timing), give each onset to the stem whose energy rises there | Timing free of separation artefacts | Most onsets are shared by several instruments (kick + bass + chord on the beat): attribution is ambiguous exactly where it matters | not built (track S measured mixture timing for notes: no source works for bass on both tiers) |
| G | End-to-end per instrument | A learned model per instrument (STRUM's chains, audio2chart, MT3 multi-instrument transcription) | Learns charting conventions | No legally distributable training audio with charts; MT3-class models are slow on CPU | not built |

Common to all: which instruments get charts (presence), how dense each instrument's tiers
are, lanes, chords and holds. These are the selector's (`split_v1`, section 4), shared by A to
E, so the approaches differ only in their events.

## 4. The contract prototype and the selector

### 4.1 Split charts within m2m-chart/0.1

`src/m2m/split.py`. Since the coordinator's contract change (d9a6710, from decision 1) and
`split_v1` 0.4.0, a split chart also carries `instrument` and `lanes` (FORMAT.md, I9). The
rest of this section was written when the chart object took no extra properties, and still
holds. `id` is `<instrument>.<tier>` ("bass.hard"), `stats.instrument` names the instrument,
and its notes follow lattice events of that instrument's stem (a `lead` chart: any pitched
stem). Whole-song charts keep plain tier ids (instrument `mix`). Tiers are ordered by `level`
within one instrument only: `stage6` and `chartmetrics` pair consecutive tiers per instrument
(6 lines, then the only change to shared files; section 4.3 adds the split-only layer to the
lattice, the pipeline and the bench). Lanes: drums by kit piece (kick 0, snare 1, hi-hat 2,
tom 3, cymbal 4, Rock Band's pad order); pitched parts by pitch rank (below).

### 4.2 `split_v1`

`src/m2m/backends/select_split.py`. Every choice of positions is `heuristic_v1`'s (track C),
run once per instrument on that instrument's events. Rules follow the Rock Band Network
authoring guidelines where they exist (research report, section D):

- **Presence:** an instrument gets charts with at least 16 eligible grid positions and 0.2
  per second over the song.
- **Density relative to the instrument:** each tier's target is min(cap, fraction of the
  instrument's own eligible positions per second): easy 0.25 (cap 1.5/s), normal 0.45 (3/s),
  hard 0.7 (5/s), expert 1.0 (8/s); finest subdivision as heuristic_v1 (easy and normal 8th
  notes, hard 16ths). Lower tiers are reductions of expert (strict subsets), never stretched:
  "the space is just as important as the notes".
- **Drums' easy tier at the default's** (0.6.0). `tier_targets` (instrument → tier → notes per
  second) replaces a relative target with an absolute one. By default the drums' easy tier
  takes the default profile's easy target, 1.5 notes per second. Where that lifts easy, normal
  and hard keep their relative spacing between it and the part's activity, and no tier is
  below the one under it. A part no denser than 1.5 positions per second leaves no room to
  spread. There (0.6.1) the harder tiers take their caps and play the whole part, as the
  default's harder tiers do. In 0.6.0 every tier took 1.5 there, and the four came out
  nearly the same. A busy drum part (6
  positions per second or more) is unchanged, because a quarter of it is already 1.5. The reason is the 808s: relative to user song 1's sparse
  drum part (3.1 positions per second), easy was 0.77 notes per second, and its 123 notes
  could not hold the 142 808s the default holds in easy (section 6.7).
- **Lanes:** pitched parts get the pitch's rank among the distinct pitches the tier plays in
  its 4-bar window, spread over 3 lanes (easy), 4 (normal), 5 (hard, expert), centred when
  there are fewer pitches than lanes: the same pitch keeps its lane within a window and the
  contour never reverses (RBN: frets follow the relative contour, re-mapped per section).
- **Chords:** at most 1, 2, 2, 3 notes per position (easy to expert; RBN: no chords on easy,
  two-note chords on medium and hard, three on expert), the representative note first, then
  the highest and the lowest pitch. Drums: at most 1, 2, 3, 3 pads (RBN: medium has no
  three-limb hits); kick, snare, cymbal, hi-hat, tom in that order, except on easy, where the
  snare and the cymbal come before the kick (RBN: easy never pairs the kick with a hand, and
  the backbeat carries the part).
- **Holds** (0.3.0, the default's): each instrument's tiers get heuristic_v1's hold planner
  with the default profile's settings (`DEFAULT_HOLDS`: `replace` in easy, at least 1.5, 1.5,
  1 and 1 beats from easy to expert, kicks may hold), and every split profile extends the
  default's `holds_kick808_replace_easy1p5`, so it gets the default's lattice: the 15 dB level
  gate on drum timing, and on each kick the measured length of the 808 it starts in the bass
  stem (track E's `sustain`). A hold ends at its event's `end_beat`, a measured end. With
  lanes the hold goes to the held event's lane; in a drum tier the held kick's lane is kept
  first, before the tier's lane priority. Section 6.6 has the results. Until 0.2.x the rule was
  Rock Band Network's (a dotted 8th above 100 BPM, ending a quarter beat or a beat before the
  next note), on the `modular_drums_guard` lattice: sections 6.1 to 6.5 and 7 are from 0.2.x.
- **Options:** `mix_charts` (keep the whole-song charts, on by default), `lead_chart`,
  `time_basis` and `off_grid` (approach D: `true` for every instrument or, since 0.2.1, the
  list of instruments whose off-grid events are eligible; the composed profiles of section 7
  use the list), `instruments` and `tier_targets`.
- **Stems flagged empty** (0.5.0): an instrument whose every stem the separator flagged
  without usable energy gets no charts (user song 1: guitar and piano).

### 4.3 Split-only events: the whole-song charts stay the default's (0.5.0)

Until 0.4.0 a split profile's Basic Pitch events joined the default's in one lattice and one
pool. The whole-song charts were then chosen from all of them. On user song 1 at 150 BPM, E-att
mixed's easy tier had 238 notes and 70 holds against the default's 236 and 144, and its expert
tier had 1,196 notes against 495. Now:

- **Lattice.** An event backend marked `split_only: true` in a profile (every split profile's
  pitched backend) is built as a second layer (`m2m.lattice`, step 4). The other events come
  out exactly as without it: they are merged, lengthened and snapped among themselves, with
  ids from e00000. The split-only layer merges and takes lengths within itself. Its bars' feel
  is voted by every event, and its ids continue after the others'. The file's events array
  holds both layers, sorted by (sample, id) (FORMAT I5).
- **Structure and whole-song charts** see only the other events. `split_v1` chooses the
  whole-song charts with `heuristic_v1` under the default's settings, from those events
  alone. So a split file's sections and whole-song charts are the default's, byte for byte,
  and the per-instrument charts are chosen from both layers.
- **`m2m bench`** leaves split-only events out of a result's event metrics and its event
  gate. BENCHMARK.md's decision rule 1 gates split charts per instrument instead, and the
  `.split.json` files hold those numbers.
- **The marking is not stored** in the chart file, because the schema takes no extra event
  property. Inside a run it is `StageInputs.split_events` and `RunResult.split_event_ids`.

## 5. Metrics

`src/m2m/splitmetrics.py`; harness `scripts/split_bench.py` (runs `m2m bench`, then scores
each instrument's charts of every item and writes `<result>.split.json` beside the standard
result; `compare` gives paired bootstrap intervals over songs).

- A chart of instrument X is matched one-to-one only against truth events of part X (m2m.bench
  matches by class across stems, so a bass note found in the guitar stem would count as found).
- Onsets: chart notes, and truth events of one part, within 20 ms of the first are one onset
  (a chord, a strum, a flam; the lattice merges at 20 ms too). Chart notes are timed by their
  `time_basis`. On the grid a chord's notes share a time; on measured time they sit a few ms
  apart, and before this merge (e9085d5) every note of a measured chord but one counted as a
  false onset.
- Tier A gate per instrument (`split_bench.py gate`): BENCHMARK.md gates a profile on its
  events' p99 timing on clean cases, so every variant with the same events gets the same gate,
  whatever its charts. A split chart is judged at its notes' times, so each instrument's
  expert chart is also gated on its own: p99 of |error − bias| of its notes matched at 50 ms to
  tight truth, on the non-soft items, against the same 12 ms.
- Precision, recall, F1 at 5, 10, 20, 50 ms; tight versions on aligned truth only; timing bias
  and p50/p95/p99 of |error| after removing the bias (pairs matched at 50 ms).
- `precision_pitched_*`: pitched charts against any pitched part: the gap to `precision_*` is
  the share of real notes given to the wrong instrument.
- `bleed_rate`: unmatched chart onsets within 50 ms of another part's truth.
- Presence precision and recall over (song, part); a part "plays" with at least 16 onsets.
- Lanes: `lane_contour_agreement` (where the true pitch moves, the lane moves the same way),
  `lane_reversal_rate` (the lane moves the other way), `lane_repeat_agreement`;
  `drum_lane_accuracy` (the lane's kit piece sounds there). `hold_precision` (the truth note
  lasts at least half the hold).
- **Corruption checks** (bench/BENCHMARK.md: a metric that does not react to its corruption is
  not reported), in `tests/test_split.py`: shifting a chart by 15/30/60 ms lowers precision at
  10/20/50 ms and moves the bias by the shift; jittering each note by up to 10/20/30 ms lowers
  F1 at 5 ms (and at 10 ms once the jitter can exceed it) and raises the timing p95 step by
  step (ChartGenEval's check); dropping half the notes lowers recall and keeps
  precision; scoring the guitar chart as bass drops precision below 0.6 and raises bleed above
  0.3; random lanes lower contour agreement and raise reversals above 0.2, and drop drum-lane
  accuracy below 0.7; holds where the truth is short drop hold precision below 0.2; removing a
  part's charts lowers presence recall, charting an absent part lowers presence precision.

## 6. Results

How to read the tables: the hardest tier (expert), pooled over songs; `F1 5` to `F1 50` against
the chart's own part at 5, 10, 20 and 50 ms; `F1t` on tight truth only (aligned stems);
`P`/`R` precision and recall; `bias` and `p95` (of |error| after removing the bias, matched at
50 ms; `p95t` on tight truth); `bleed` (unmatched onsets near another part's truth: on true
stems this is chance coincidence, the floor for separated stems); `contour`/`reversal` (lane
moves with/against the true pitch); `kit` (drum lane right); `holds ok`. Paired intervals are
95 % bootstrap intervals over songs (1000 draws). Result files: `shared/results/SPLIT/<variant>/`
(standard result, `.items.json`, `.split.json`); every split file was rescored at e9085d5
(chart notes within 20 ms are one onset, section 5).

One incident: `split_bench.py run` scores the charts it reads back from the work directory
after the bench, and two profiles were once benched at the same time on one work directory.
Two split files (`split_flux_timed+oracle_stems`, the first `split_bp_fluxpair_mixed+oracle_stems`)
were scored partly on the other run's charts (3 and 15 of 20 songs). A scan of the provenance
of every kept chart of every split file found no other case; the two are quarantined under
`shared/cache/split/quarantine/` and were rerun, and `run` now refuses a chart whose profile
or git sha is not its own (7a6bc46).

**Rebase.** Before the hold work (section 6.6) the branch was rebased onto main at cbbd498.
Result files from before that, and the commit ids in sections 1 to 6.5, are the old ones.
Old to new:

| old | new | old | new | old | new | old | new |
|---|---|---|---|---|---|---|---|
| 85f56dd | 84a8543 | 4e429ad | 8afcbf8 | ebdc36d | 4a82ade | 845f6a3 | e4f0228 |
| 8e7f0e9 | 196c90d | 6409f14 | 39501b3 | e9085d5 | ec35df3 | eb2b2f4 | 4faf32b |
| 77a3924 | e99db48 | 610fdcb | 81c8b0c | 1d31b2d | d35dd61 | c66cc4c | a2abc73 |
| 3008e05 | de51bb9 | 0318a24 | e4174a9 | 358e93b | 7681394 | 515dd57 | 5704329 |
| a237583 | 70bdffd | 2c0dd51 | 9f5e58d | 7a6bc46 | 0de66e5 | 7b00af4 | 873b5c2 |

The two merges dropped out of the history. fd01e13's track files are d35dd61's, and its other
differences all come from main. a19dbe5 has no counterpart of its own.

### 6.1 Tier A: the gate

Tier A, all 33 items (11 cases, each as FLAC, MP3 128 and MP3 320), full pipeline (BS-RoFormer
stems and Beat This! tempo, reused from phase 2's cache in a copy), and `tier_a_struct` (FLAC).

**The gate as BENCHMARK.md has it** (clean-case p99 of every event of the profile, on both
sets) passes only for the `bp_fluxpair` events (E-pair, section 6.3). The others fail on their
pitched note events; the tempo gates pass for all.

| variant (events) | gates_passed | clean-case event p99 ms, tier_a / struct | f1_10ms (events, tier_a) | timing_p95_ms (events, tier_a) |
|---|---|---|---|---|
| A, C, D1, D2 (ADTOF, Basic Pitch) | no | 15.35 / 13.65 | 0.629 | 7.14 |
| B, B timed, B measured (ADTOF, SuperFlux on stems) | no | 15.69 / 24.01 | 0.426 | 11.83 |
| E-band (ADTOF, `bp_noteband`) | no | 17.40 / 12.48 | 0.630 | 6.12 |
| **E-pair (ADTOF, `bp_fluxpair`)** | **yes** | 10.50 / 10.63 | 0.635 | 6.80 |
| E-att (ADTOF, `bp_attack`) | no | 12.90 / 15.44 | 0.617 | 8.72 |
| for reference: modular_drums_guard (drums only) | yes | 2.28 | | |
| for reference: modular_full (SuperFlux notes, phase 2) | no | 15.27 | | |

It cannot tell variants with the same events apart (A, C, D1 and D2 differ only in the
selector, which never changes an event; so do the E-pair profiles among themselves, and the
E-att ones, the composed profiles of section 7 included), and it pools
the instruments: E-pair passes because its many precise drum events carry the pooled p99,
while its expert bass chart fails on `tier_a_struct` and its "other" chart everywhere (below
and section 6.3). Per instrument (section 5), p99 ms of the expert chart (easy in brackets),
all 33 items:

| variant | drums | bass | other | lead | passes |
|---|---|---|---|---|---|
| A split_bp (grid) | 3.71 (3.58) | 0.37 (0.37) | **37.87** (0.33) | | drums, bass |
| B split_flux (grid) | 3.71 (3.57) | 0.37 (0.37) | **35.09** (0.34) | | drums, bass |
| C split_bp_lead (grid) | 3.71 (3.58) | 0.37 (0.37) | **37.87** (0.33) | **37.59** (0.34) | drums, bass |
| D1 split_bp_timed (measured, on-grid) | 2.60 (6.07) | **12.56** (9.03) | **43.75** (**14.40**) | | drums |
| D2 split_bp_measured (measured, off-grid too) | 2.80 (6.21) | **19.97** (10.99) | **39.01** (**27.33**) | | drums |

Bold: fails (12 ms). Tier A has no guitar or piano part (the separator's piano stem gets
bleed: 136 false notes, presence precision 0.90), so those two instruments have no gate.

- **Drums pass everywhere**, and better on measured time (2.6 ms) than on the detected grid
  (3.7 ms): ADTOF timed per band on the drum stem is closer to the truth than Beat This!'s
  grid is.
- **On the grid, bass passes at 0.37 ms**: Tier A's notes sit exactly on its grid, so a note
  snapped to the right position is exact, whatever the detector's jitter.
- **On measured time, bass fails**: the judged time is Basic Pitch's own, quantised to its
  11.6 ms frames (F1 at 5 ms falls from 0.88 on the grid to 0.55; at 50 ms D2 finds more,
  0.915 against 0.880).
- **"Other" fails everywhere at expert.** On the grid, 7 of 110 matched tight notes, all on
  MP3 variants, sit one grid step late (37 to 42 ms: Basic Pitch late enough on a pad or lead
  to snap to the next 1/12 or 1/16 beat); easy, with coarser positions only, passes. On measured
  time it is Basic Pitch's timing on soft attacks.

Tier A, expert, all 33 items (drums and bass; "other" is Tier A's pad and lead):

| variant | instrument | F1 5 | F1 10 | F1 20 | F1 50 | P 50 | R 50 | p95 ms | contour |
|---|---|---|---|---|---|---|---|---|---|
| A split_bp | drums | 0.990 | 0.995 | 0.995 | 0.995 | 1.000 | 0.990 | 2.4 | |
| D2 split_bp_measured | drums | 0.989 | 0.991 | 0.992 | 0.992 | 0.994 | 0.990 | 1.1 | |
| A split_bp | bass | 0.880 | 0.880 | 0.880 | 0.880 | 0.999 | 0.786 | 0.4 | 0.93 |
| B split_flux | bass | 0.586 | 0.586 | 0.586 | 0.586 | 0.976 | 0.419 | 0.4 | - |
| D1 split_bp_timed | bass | 0.578 | 0.846 | 0.880 | 0.880 | 0.999 | 0.786 | 9.8 | 0.93 |
| D2 split_bp_measured | bass | 0.554 | 0.810 | 0.904 | 0.915 | 0.995 | 0.846 | 13.4 | 1.00 |
| A split_bp | other | 0.357 | 0.377 | 0.396 | 0.414 | 0.406 | 0.423 | 12.4 | 0.86 |
| B split_flux | other | 0.391 | 0.391 | 0.391 | 0.406 | 0.549 | 0.322 | 0.7 | - |
| D2 split_bp_measured | other | 0.178 | 0.321 | 0.391 | 0.423 | 0.380 | 0.477 | 22.3 | 0.87 |

`tier_a_struct` (6 songs with verse/chorus structure, FLAC; whole-song gate: 13.65 ms for the
Basic Pitch variants, 24.01 ms for B), per-instrument p99 ms, expert (easy):

| variant | drums | bass | other | passes |
|---|---|---|---|---|
| A split_bp | 3.89 (4.27) | **39.51** (0.35) | **37.78** (0.34) | drums |
| B split_flux | 3.88 (4.25) | 0.55 (0.36) | 4.25 (0.35) | all three |
| D1 split_bp_timed | 2.72 (4.49) | **31.16** (8.63) | **31.66** (**14.22**) | drums |
| D2 split_bp_measured | 2.72 (4.49) | **26.57** (**17.24**) | **28.55** (**21.80**) | drums |

Here Basic Pitch is late enough on the bass to snap a grid step late at expert (A fails bass),
while SuperFlux onsets, which are precise wherever they fire, pass every instrument (B finds
fewer notes: bass F1 at 10 ms 0.52 against A's 0.68).

### 6.2 Slakh, true stems (`--oracle tempo,stems`): detection and selection alone

20 songs, 60 s each. Drums are the same pipeline in every variant (ADTOF on the mix, timed on
the drum stem per band); the variants differ in pitched events and in the selector's time
basis.

**drums**

| variant | notes | F1 5 | F1 10 | F1 20 | F1 50 | F1t 5 | F1t 10 | P 10 | P 50 | R 50 | bias ms | p95 ms | p95t ms | bleed | kit |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A split_bp | 2303 | 0.441 | 0.571 | 0.676 | 0.680 | 0.441 | 0.571 | 0.791 | 0.942 | 0.532 | -2.6 | 8.1 | 8.1 | 0.028 | 0.62 |
| B split_flux | 2295 | 0.438 | 0.568 | 0.673 | 0.678 | 0.438 | 0.568 | 0.789 | 0.941 | 0.529 | -2.6 | 8.1 | 8.1 | 0.029 | 0.62 |
| D1 split_bp_timed | 2304 | 0.599 | 0.654 | 0.674 | 0.680 | 0.599 | 0.654 | 0.906 | 0.942 | 0.532 | +0.9 | 7.6 | 7.6 | 0.028 | 0.62 |
| D2 split_bp_measured | 2796 | 0.662 | 0.726 | 0.751 | 0.758 | 0.662 | 0.726 | 0.892 | 0.932 | 0.638 | +1.0 | 8.5 | 8.5 | 0.033 | 0.63 |

**bass**

| variant | notes | F1 5 | F1 10 | F1 20 | F1 50 | F1t 5 | F1t 10 | P 10 | P 50 | R 50 | bias ms | p95 ms | p95t ms | bleed | contour | reversal | holds ok |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A split_bp | 1793 | 0.042 | 0.357 | 0.568 | 0.747 | 0.049 | 0.420 | 0.422 | 0.883 | 0.647 | +5.3 | 30.8 | 26.6 | 0.060 | 0.63 | 0.21 | 0.99 |
| B split_flux | 1278 | 0.078 | 0.295 | 0.504 | 0.694 | 0.078 | 0.350 | 0.390 | 0.919 | 0.557 | +11.1 | 26.0 | 21.3 | 0.056 | - | - | 1.00 |
| D1 split_bp_timed | 1785 | 0.274 | 0.419 | 0.588 | 0.749 | 0.346 | 0.507 | 0.497 | 0.887 | 0.648 | +5.8 | 27.9 | 24.6 | 0.057 | 0.63 | 0.21 | 0.99 |
| D2 split_bp_measured | 2722 | 0.379 | 0.599 | 0.784 | 0.909 | 0.449 | 0.699 | 0.568 | 0.863 | 0.960 | +4.3 | 25.7 | 19.4 | 0.085 | 0.74 | 0.11 | 1.00 |

**guitar**

| variant | notes | F1 5 | F1 10 | F1 20 | F1 50 | F1t 5 | F1t 10 | P 10 | P 50 | R 50 | bias ms | p95 ms | p95t ms | bleed | contour | reversal | holds ok |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A split_bp | 2632 | 0.163 | 0.346 | 0.487 | 0.672 | 0.249 | 0.490 | 0.426 | 0.829 | 0.565 | +5.6 | 39.7 | 22.0 | 0.049 | 0.61 | 0.21 | 0.88 |
| B split_flux | 1475 | 0.092 | 0.225 | 0.317 | 0.438 | 0.210 | 0.455 | 0.440 | 0.856 | 0.294 | +12.3 | 31.2 | 13.1 | 0.090 | - | - | 1.00 |
| D1 split_bp_timed | 2634 | 0.213 | 0.394 | 0.501 | 0.662 | 0.355 | 0.547 | 0.486 | 0.817 | 0.557 | +6.5 | 32.6 | 17.1 | 0.055 | 0.66 | 0.15 | 0.88 |
| D2 split_bp_measured | 3844 | 0.277 | 0.454 | 0.556 | 0.778 | 0.343 | 0.530 | 0.480 | 0.824 | 0.738 | +8.7 | 30.0 | 18.2 | 0.066 | 0.83 | 0.06 | 0.93 |

**piano**

| variant | notes | F1 5 | F1 10 | F1 20 | F1 50 | F1t 5 | F1t 10 | P 10 | P 50 | R 50 | bias ms | p95 ms | p95t ms | bleed | contour | reversal | holds ok |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A split_bp | 2002 | 0.313 | 0.620 | 0.790 | 0.804 | 0.313 | 0.620 | 0.732 | 0.949 | 0.698 | -3.8 | 14.8 | 14.8 | 0.021 | 0.64 | 0.06 | 0.87 |
| B split_flux | 1040 | 0.312 | 0.582 | 0.639 | 0.642 | 0.312 | 0.582 | 0.902 | 0.995 | 0.474 | +0.2 | 12.4 | 12.4 | 0.002 | - | - | 0.97 |
| D1 split_bp_timed | 1996 | 0.474 | 0.736 | 0.803 | 0.806 | 0.474 | 0.736 | 0.870 | 0.952 | 0.698 | -2.4 | 10.2 | 10.2 | 0.019 | 0.63 | 0.06 | 0.87 |
| D2 split_bp_measured | 2632 | 0.557 | 0.848 | 0.925 | 0.928 | 0.557 | 0.848 | 0.865 | 0.947 | 0.910 | -2.6 | 10.2 | 10.2 | 0.027 | 0.66 | 0.03 | 0.91 |

**other**

| variant | notes | F1 5 | F1 10 | F1 20 | F1 50 | F1t 5 | F1t 10 | P 10 | P 50 | R 50 | bias ms | p95 ms | p95t ms | bleed | contour | reversal | holds ok |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A split_bp | 3505 | 0.120 | 0.157 | 0.224 | 0.364 | 0.103 | 0.135 | 0.150 | 0.348 | 0.381 | +7.3 | 43.1 | 34.0 | 0.201 | 0.61 | 0.17 | 0.65 |
| B split_flux | 366 | 0.137 | 0.173 | 0.222 | 0.260 | 0.321 | 0.397 | 0.596 | 0.896 | 0.152 | +7.1 | 25.7 | 13.6 | 0.046 | - | - | 0.85 |
| D1 split_bp_timed | 3518 | 0.091 | 0.167 | 0.229 | 0.375 | 0.076 | 0.143 | 0.159 | 0.358 | 0.394 | +7.3 | 45.4 | 33.7 | 0.195 | 0.61 | 0.17 | 0.67 |
| D2 split_bp_measured | 4805 | 0.104 | 0.192 | 0.270 | 0.403 | 0.073 | 0.134 | 0.160 | 0.336 | 0.504 | +6.0 | 43.1 | 29.9 | 0.214 | 0.58 | 0.14 | 0.61 |

**lead** (C, `split_bp_lead`; its instrument charts equal A's): 4234 onsets, against every
pitched part but bass: F1 0.232 / 0.373 / 0.479 / 0.559 at 5/10/20/50 ms, P50 0.750, R50
0.446, p95t 22.9 ms, contour 0.50, reversal 0.29 (a window that switches instrument breaks
the contour; RBN switches only at section boundaries).

Paired differences on the primary keys (expert; A − B; 95 % interval):

| comparison | instrument | p95t ms | F1t 10 | F1 5 | F1 50 | P 50 | R 50 |
|---|---|---|---|---|---|---|---|
| D1 − A (time basis alone, same notes) | drums | −0.6 [−8.9, +2.6] | +0.083 [−0.017, +0.226] | +0.158 [−0.012, +0.354] | | −0.000 [−0.001, +0.000] | |
| | bass | −2.0 [−9.4, +1.6] | +0.087 [−0.001, +0.207] | +0.232 [+0.101, +0.359] | | +0.005 [+0.001, +0.010] | |
| | guitar | **−4.9 [−9.1, −1.8]** | +0.057 [−0.037, +0.129] | +0.050 [−0.032, +0.148] | | −0.012 [−0.034, +0.007] | |
| | piano | **−4.6 [−6.9, −2.2]** | +0.116 [+0.025, +0.230] | +0.161 [+0.051, +0.282] | | +0.003 [−0.003, +0.014] | |
| D2 − D1 (off-grid events eligible) | drums | +0.9 [−1.7, +1.7] | +0.072 [+0.008, +0.175] | +0.064 [+0.003, +0.160] | +0.078 [+0.016, +0.176] | −0.010 [−0.027, +0.005] | +0.107 [+0.028, +0.214] |
| | bass | **−5.2 [−8.9, −0.6]** | +0.192 [+0.116, +0.269] | +0.104 [+0.033, +0.180] | +0.160 [+0.119, +0.202] | −0.025 [−0.045, −0.009] | +0.313 [+0.259, +0.367] |
| | guitar | +1.1 [−3.8, +3.8] | −0.017 [−0.053, +0.018] | +0.064 [−0.019, +0.146] | +0.116 [+0.069, +0.171] | +0.007 [−0.032, +0.053] | +0.180 [+0.124, +0.244] |
| | piano | +0.0 [−1.0, +0.6] | +0.111 [+0.034, +0.208] | +0.083 [+0.008, +0.186] | +0.122 [+0.052, +0.210] | −0.005 [−0.015, +0.004] | +0.211 [+0.102, +0.332] |
| | other | −3.8 [−9.6, +1.4] | −0.009 [−0.029, +0.014] | +0.014 [−0.006, +0.042] | +0.028 [+0.002, +0.057] | −0.023 [−0.041, −0.001] | +0.110 [+0.083, +0.150] |
| A − B (Basic Pitch against SuperFlux) | bass | +5.4 [−2.4, +12.1] | +0.070 [−0.063, +0.230] | −0.035 [−0.078, −0.002] | +0.053 [−0.011, +0.130] | −0.037 [−0.083, +0.014] | +0.091 [+0.000, +0.175] |
| | guitar | **+8.9 [+0.7, +17.3]** | +0.036 [−0.242, +0.261] | +0.071 [+0.011, +0.133] | +0.235 [+0.132, +0.335] | −0.027 [−0.183, +0.213] | +0.271 [+0.184, +0.349] |
| | piano | +2.4 [−0.2, +5.6] | +0.038 [−0.186, +0.210] | +0.001 [−0.111, +0.085] | +0.162 [+0.028, +0.283] | −0.046 [−0.065, −0.030] | +0.224 [+0.054, +0.357] |
| | other | **+20.4 [+5.0, +30.7]** | −0.263 [−0.425, −0.055] | −0.017 [−0.086, +0.060] | +0.103 [−0.010, +0.214] | −0.548 [−0.640, −0.434] | +0.229 [+0.142, +0.314] |

Bold: a lead on the primary key (timing p95) beyond its interval.

### 6.3 Approach E: timing Basic Pitch's notes finer (true stems, oracle tempo)

The four timing backends keep Basic Pitch's notes (pitch, length, confidence) and move only
their start; each is calibrated like any backend (all four "unstable" on the calibration
tones, as `adtof_mix` is). Each runs with D1's selection (`_timed`: on-grid events, measured
time) and D2's (`_measured`: off-grid events too). Drums are untouched (each E variant's drums
equal D1's or D2's). `bp_attack` times only the bass and gives the other stems `bp_fluxpair`'s
times, so on guitar, piano and other E-att equals E-pair (to a few notes).

**In-sample.** Every default of the four backends was chosen with
`scripts/split_timing/notetiming.py` on Tier A's FLAC true stems and on these 20 Slakh songs'
true stems: the chord rule (notes Basic Pitch starts in one frame share their median time),
the search windows, the anchor, the reference time, `bp_attack`'s restriction to the bass,
and `bp_attack`'s attack rule, whose constants are those of the truth builder's attack-start
rule (section 2.2) plus four windows picked on Slakh's true bass. E's numbers on Tier A and on
true stems are therefore optimistic. The separated stems (section 6.5) were not used to tune
them (three separated songs were looked at once, read-only). Pitched parts, expert, 20 songs:

**bass**

| variant | notes | F1 5 | F1 10 | F1 20 | F1 50 | F1t 10 | P 50 | R 50 | bias ms | p95 ms | p95t ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| D1 split_bp_timed | 1785 | 0.274 | 0.419 | 0.588 | 0.749 | 0.507 | 0.887 | 0.648 | +5.8 | 27.9 | 24.6 |
| D2 split_bp_measured | 2722 | 0.379 | 0.599 | 0.784 | 0.909 | 0.699 | 0.863 | 0.960 | +4.3 | 25.7 | 19.4 |
| E-sub timed (`bp_subframe`) | 1690 | 0.302 | 0.424 | 0.608 | 0.729 | 0.521 | 0.892 | 0.616 | +4.5 | 26.8 | 22.5 |
| E-sub measured | 2626 | 0.435 | 0.614 | 0.822 | 0.925 | 0.726 | 0.893 | 0.959 | +3.7 | 24.2 | 18.8 |
| E-band timed (`bp_noteband`) | 1659 | 0.341 | 0.439 | 0.593 | 0.729 | 0.532 | 0.887 | 0.618 | +4.8 | 25.7 | 25.8 |
| E-band measured | 2645 | 0.460 | 0.641 | 0.815 | 0.919 | 0.742 | 0.885 | 0.957 | +4.0 | 24.5 | 18.9 |
| E-pair timed (`bp_fluxpair`) | 1603 | 0.339 | 0.484 | 0.622 | 0.715 | 0.602 | 0.888 | 0.598 | +3.2 | 24.7 | 19.1 |
| E-pair measured | 2648 | 0.461 | 0.645 | 0.829 | 0.919 | 0.785 | 0.883 | 0.957 | +3.2 | 23.0 | 15.9 |
| E-att timed (`bp_attack`) | 1566 | 0.494 | 0.569 | 0.636 | 0.723 | 0.647 | 0.913 | 0.599 | +0.5 | 25.1 | 15.1 |
| E-att measured | 2533 | 0.653 | 0.775 | 0.860 | 0.943 | 0.854 | 0.926 | 0.960 | +1.1 | 23.3 | 15.3 |

**guitar**

| variant | notes | F1 5 | F1 10 | F1 20 | F1 50 | F1t 10 | P 50 | R 50 | bias ms | p95 ms | p95t ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| D1 split_bp_timed | 2634 | 0.213 | 0.394 | 0.501 | 0.662 | 0.547 | 0.817 | 0.557 | +6.5 | 32.6 | 17.1 |
| D2 split_bp_measured | 3844 | 0.277 | 0.454 | 0.556 | 0.778 | 0.530 | 0.824 | 0.738 | +8.7 | 30.0 | 18.2 |
| E-sub timed | 2530 | 0.243 | 0.404 | 0.494 | 0.644 | 0.568 | 0.813 | 0.533 | +5.8 | 29.3 | 15.6 |
| E-sub measured | 3741 | 0.302 | 0.456 | 0.549 | 0.774 | 0.550 | 0.831 | 0.724 | +8.2 | 27.9 | 17.8 |
| E-band timed | 2526 | 0.238 | 0.402 | 0.480 | 0.645 | 0.562 | 0.815 | 0.533 | +6.7 | 30.4 | 18.4 |
| E-band measured | 3745 | 0.291 | 0.464 | 0.551 | 0.776 | 0.553 | 0.833 | 0.726 | +8.7 | 25.8 | 19.2 |
| E-pair timed | 2454 | 0.247 | 0.366 | 0.450 | 0.633 | 0.592 | 0.814 | 0.518 | +5.0 | 38.4 | 14.8 |
| E-pair measured | 3825 | 0.333 | 0.465 | 0.547 | 0.785 | 0.593 | 0.833 | 0.742 | +6.8 | 26.5 | 17.1 |

**piano**

| variant | notes | F1 5 | F1 10 | F1 20 | F1 50 | F1t 10 | P 50 | R 50 | bias ms | p95 ms | p95t ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| D1 split_bp_timed | 1996 | 0.474 | 0.736 | 0.803 | 0.806 | 0.736 | 0.952 | 0.698 | -2.4 | 10.2 | 10.2 |
| D2 split_bp_measured | 2632 | 0.557 | 0.848 | 0.925 | 0.928 | 0.848 | 0.947 | 0.910 | -2.6 | 10.2 | 10.2 |
| E-sub timed | 1816 | 0.581 | 0.726 | 0.763 | 0.765 | 0.726 | 0.956 | 0.638 | -2.1 | 8.7 | 8.7 |
| E-sub measured | 2581 | 0.672 | 0.882 | 0.926 | 0.928 | 0.882 | 0.957 | 0.901 | -2.4 | 8.6 | 8.6 |
| E-band timed | 1766 | 0.699 | 0.783 | 0.810 | 0.815 | 0.783 | 0.951 | 0.713 | -1.1 | 8.6 | 8.6 |
| E-band measured | 2593 | 0.789 | 0.897 | 0.923 | 0.928 | 0.897 | 0.954 | 0.903 | -1.5 | 8.7 | 8.7 |
| E-pair timed | 2029 | 0.569 | 0.800 | 0.811 | 0.813 | 0.800 | 0.956 | 0.707 | -3.0 | 5.6 | 5.6 |
| E-pair measured | 2588 | 0.624 | 0.915 | 0.928 | 0.929 | 0.915 | 0.957 | 0.903 | -3.0 | 6.3 | 6.3 |

**other**

| variant | notes | F1 5 | F1 10 | F1 20 | F1 50 | F1t 10 | P 50 | R 50 | bias ms | p95 ms | p95t ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| D1 split_bp_timed | 3518 | 0.091 | 0.167 | 0.229 | 0.375 | 0.143 | 0.358 | 0.394 | +7.3 | 45.4 | 33.7 |
| D2 split_bp_measured | 4805 | 0.104 | 0.192 | 0.270 | 0.403 | 0.134 | 0.336 | 0.504 | +6.0 | 43.1 | 29.9 |
| E-sub timed | 3450 | 0.098 | 0.171 | 0.229 | 0.371 | 0.148 | 0.358 | 0.386 | +7.6 | 42.4 | 32.3 |
| E-sub measured | 4714 | 0.111 | 0.196 | 0.274 | 0.407 | 0.145 | 0.342 | 0.503 | +6.2 | 42.2 | 27.8 |
| E-band timed | 3433 | 0.121 | 0.175 | 0.227 | 0.364 | 0.155 | 0.352 | 0.377 | +7.8 | 42.6 | 31.2 |
| E-band measured | 4736 | 0.135 | 0.199 | 0.270 | 0.405 | 0.151 | 0.339 | 0.502 | +6.4 | 41.6 | 27.3 |
| E-pair timed | 3444 | 0.101 | 0.189 | 0.245 | 0.370 | 0.154 | 0.357 | 0.384 | +5.6 | 43.1 | 34.4 |
| E-pair measured | 4766 | 0.107 | 0.208 | 0.276 | 0.407 | 0.144 | 0.341 | 0.507 | +5.0 | 42.7 | 31.4 |

- **Bass: E-att measured is the best bass chart on true stems**: F1 at 10 ms 0.775 against
  0.645 (E-pair measured; +0.129 [+0.061, +0.204]) and 0.599 (D2; +0.176 [+0.114, +0.244]),
  with the timing p95 tied (23.3 ms; the best, E-pair measured at 23.0 ms, does not clear D2,
  B, E-band measured, E-att or SuperFlux on measured time). Caveat: `bp_attack` times a note
  by the rule that measured each Slakh stem's constant latency for the truth (section 2.2).
  The truth stays note-on plus one constant per stem, so the bias-free keys (p95, gate) are
  not flattered; F1 at 5 and 10 ms partly is, through the bias (+1.1 ms against +3.2 to
  +4.3 ms for the others).
- **Piano: E-pair timed and measured** time piano best (p95 5.6 and 6.3 ms against 10.2 ms
  for D1 and D2). The subframe and noteband methods gain less (8.6 to 8.7 ms).
- **Guitar**: no E method separates from D2 on timing p95; E-band measured and E-pair
  measured are 4.2 and 3.5 ms better on point estimates, with intervals across zero.
  **"Other"**: no change (p95 41.6 to 45.4 ms for every Basic Pitch variant).
- **Timed against measured**: as for D1 and D2, `_timed` charts drop the off-grid notes (R 50
  0.60 against 0.96 on bass) and gain no timing.

E-pair measured (`split_bp_fluxpair_measured`: each Basic Pitch note moved to the nearest
SuperFlux onset of its stem within 20 ms, D2's selection) against D2, paired over the 20
songs:

| instrument | timing_p95_ms | f1_10ms | timing_p95_ms_tight | f1_tight_10ms | lane contour |
|---|---|---|---|---|---|
| drums | +0.0 (identical events) | −0.000 | | | |
| bass | −2.7 [−6.3, +0.2] | **+0.046 [+0.004, +0.088]** | −3.6 [−8.9, +1.1] | +0.086 [+0.049, +0.139] | −0.02 [−0.12, +0.03] |
| guitar | −3.6 [−7.7, +16.4] | +0.011 [−0.028, +0.059] | −1.1 [−6.0, +3.5] | +0.063 [+0.018, +0.100] | **−0.16 [−0.24, −0.01]** |
| piano | **−3.9 [−4.9, −2.6]** | +0.067 [+0.035, +0.102] | −3.9 [−4.9, −2.6] | +0.067 [+0.035, +0.102] | −0.00 [−0.02, +0.01] |
| other | −0.4 [−4.2, +2.0] | +0.016 [−0.006, +0.038] | +1.5 [−8.4, +4.4] | +0.010 [−0.009, +0.030] | +0.02 [−0.02, +0.07] |

So on true stems E-pair measured wins piano on timing (p95 6.3 against 10.2 ms) and bass on
F1 at 10 ms (0.645 against 0.599, timing p95 tied), and ties guitar and "other". Its guitar
lanes follow the pitch less often (contour 0.67 against 0.83, beyond the interval). The lanes
come from the same pitches, so the matched single-note onsets that the contour counts must
differ; why was not examined.

Tier A, per instrument (p99 ms of the expert chart; both sets; bold fails):

| variant | tier_a drums | tier_a bass | tier_a other | struct drums | struct bass | struct other |
|---|---|---|---|---|---|---|
| E-band timed (`split_bp_noteband_timed`) | 2.60 | 11.54 | **33.72** | 2.72 | **29.89** | **34.73** |
| E-band measured | 2.80 | **18.80** | **34.14** | 2.72 | **24.54** | **30.47** |
| E-pair timed (`split_bp_fluxpair_timed`) | 2.60 | 8.93 | **47.10** | 2.72 | **12.39** | **39.02** |
| E-pair measured (`split_bp_fluxpair_measured`) | 2.80 | 9.64 | **45.28** | 2.72 | **21.66** | **34.53** |
| E-att timed (`split_bp_attack_timed`) | 2.60 | 11.44 | **47.10** | 2.72 | 8.01 | **39.02** |
| E-att measured (`split_bp_attack_measured`) | 2.80 | **14.29** | **45.28** | 2.72 | **19.63** | **34.53** |
| E-pair mixed (`split_bp_fluxpair_mixed`, section 7.2) | 2.60 | 9.64 | **45.28** | 2.72 | **21.66** | **34.53** |
| E-att mixed (`split_bp_attack_mixed`, section 7.3) | 2.60 | 11.44 | **45.28** | 2.72 | 8.01 | **34.53** |
| B timed (`split_flux_timed`, no pitch) | 2.60 | 6.55 | **49.32** | 2.76 | 7.48 | 6.67 |
| B measured (`split_flux_measured`, no pitch) | 2.80 | 8.33 | **48.87** | 2.76 | **19.73** | **26.30** |

- **E-att timed is the only variant with pitch whose bass passes on both sets** (11.44 and
  8.01 ms). E-pair halves D2's bass error on `tier_a` (9.64 against 19.97 ms) but not on
  `tier_a_struct` (E-pair timed misses by 0.39 ms: 409 matched notes, two of them 30 to 39 ms
  off). The SuperFlux variants pass bass too, without pitch.
- **On separated stems the attack start comes early.** E-att measured's bass on `tier_a` has a
  bias of −4.3 ms (E-pair measured −2.1), and 85 of its 1,080 matched notes are more than
  12 ms early (E-pair measured: 5), on FLAC items as often as on MP3 ones. On true stems the
  same rule is the best bass timing there is (the tables above; the development set: p95
  4.9 ms on Tier A's true bass stem). The likely cause is the separator, whose masks work on
  long STFT frames and spread each attack backwards, where a rule that looks for the first
  rise of the stem's power finds it (not verified further). On Tier A E-att
  measured is behind E-pair measured on bass (F1 at 10 ms 0.770 against 0.896, p95 10.6
  against 8.1 ms). `_timed` keeps only the notes that also lie near a grid position, which
  drops most of the early ones.
- **The calibration does not see this.** `bp_attack` is calibrated on the mixture of the
  calibration tones, which takes its `bp_fluxpair` path; the attack path's own bias on a bass
  stem is not measured (invariant 5; a dry run of the attack path on the tones gave +1.13 ms,
  stable). It needs a calibration on a separated bass stem.
- **Calibration of the four backends** (bias, MAD, spread between cases, ms): subframe +0.27,
  1.10, 2.63; noteband +0.29, 0.84, 2.11; fluxpair and attack +2.26, 1.17, 3.10. All four are
  "unstable" (spread above 1 ms), reported and not tuned away. Fluxpair's +2.26 ms comes from
  spurious Basic Pitch notes on the lead tones, which move the per-stem anchor; removing it
  puts fluxpair's times 2 to 3 ms before Basic Pitch's on every stem, which costs F1 at 5 ms
  (Tier A "other" F1t 5 −0.13), not the bias-free p95. An anchor over confident notes only
  cut the spread to 1.55 ms but hurt Tier A's "other", so it was not adopted.
- The subframe backend failed bass already on the development set (FLAC only, oracle tempo:
  19.05 ms measured) and was not run on the full sets.

### 6.4 Slakh, true stems, tempo detected (`--oracle stems`): the time basis in use

With `--oracle tempo` the grid is the MIDI grid, which sits 1 to 20 ms before the audio of a
sampled part (section 2.2), so it charges the grid with the renderer's latency. In use the grid
comes from Beat This!, which hears the audio. Beat This! is poor on these excerpts (BPM error
6.9 on average, beat error p95 161 ms: tempo octaves on some songs), yet the grid charts get
better with it: A's F1 at 10 ms rises from 0.571 to 0.707 (drums), 0.357 to 0.481 (bass),
0.620 to 0.740 (piano). Measured charts hardly move (D2 within 0.005 everywhere).

D2 − A, both with the detected tempo, expert, paired over the 20 songs:

| instrument | timing_p95_ms | f1_10ms | f1_50ms |
|---|---|---|---|
| drums | +0.5 [−3.5, +3.9] | +0.015 [−0.028, +0.058] | +0.030 [+0.012, +0.053] |
| bass | **−8.2 [−13.6, −2.9]** | +0.118 [+0.002, +0.252] | +0.139 [+0.080, +0.209] |
| guitar | **−8.6 [−13.6, −1.7]** | +0.134 [+0.030, +0.239] | +0.200 [+0.109, +0.311] |
| piano | **−4.8 [−7.2, −1.4]** | +0.108 [+0.016, +0.226] | +0.067 [+0.032, +0.121] |
| other | −1.1 [−8.1, +2.3] | +0.008 [−0.018, +0.029] | +0.030 [+0.001, +0.063] |

So in use, measured time beats the grid on every pitched part but "other", beyond the
intervals; drums tie at 10 ms.

Every variant with the tempo detected, expert, F1 at 10 ms / timing p95 ms (5, 20 and 50 ms
in `SPLIT/tables.md`):

| variant | drums | bass | guitar | piano | other |
|---|---|---|---|---|---|
| A split_bp (grid) | 0.707 / 8.0 | 0.481 / 33.6 | 0.319 / 39.2 | 0.740 / 15.1 | 0.185 / 44.0 |
| B split_flux (grid, no pitch) | 0.709 / 8.0 | 0.431 / 29.5 | 0.222 / 33.7 | 0.642 / 11.4 | 0.200 / 24.0 |
| D1 split_bp_timed | 0.700 / 7.2 | 0.547 / 29.4 | 0.354 / 41.1 | 0.811 / 10.2 | 0.182 / 43.5 |
| D2 split_bp_measured | 0.721 / 8.5 | 0.600 / 25.4 | 0.454 / 30.6 | 0.849 / 10.3 | 0.193 / 42.9 |
| E-band measured | 0.722 / 8.5 | 0.641 / 24.5 | 0.464 / 26.6 | 0.898 / 8.7 | 0.199 / 41.6 |
| E-pair timed | 0.701 / 7.2 | 0.604 / 27.1 | 0.380 / 44.3 | 0.766 / 5.8 | 0.203 / 43.0 |
| E-pair measured | 0.723 / 8.5 | 0.646 / 23.0 | 0.466 / 26.1 | 0.917 / 6.3 | 0.208 / 42.8 |
| E-att timed | 0.702 / 7.2 | 0.722 / 24.9 | (= E-pair timed) | (= E-pair timed) | (= E-pair timed) |
| E-att measured | 0.723 / 8.5 | 0.776 / 23.1 | (= E-pair measured) | (= E-pair measured) | (= E-pair measured) |
| B timed (no pitch) | 0.702 / 7.2 | 0.451 / 24.6 | 0.209 / 32.3 | 0.694 / 4.4 | 0.197 / 19.0 |
| B measured (no pitch) | 0.723 / 8.7 | 0.592 / 24.4 | 0.271 / 29.5 | 0.763 / 5.2 | 0.237 / 19.0 |

- The detected grid follows the audio, latency included, so the on-grid (`_timed`) selections
  keep more notes than on the MIDI grid: E-att timed's bass rises from F1 0.569 to 0.722 at
  10 ms (R 50 0.60 to 0.74). Measured selections are unchanged within 0.005.
- The pattern of section 6.3 holds: among variants with pitch, E-pair and E-att time piano
  best (p95 5.8 to 6.4 ms against 10.2 for Basic Pitch's own times), E-att measured has the
  best bass F1 at every tolerance, and on "other" only SuperFlux onsets are precise (p95 19
  to 24 ms against 42 to 44 for every Basic Pitch variant) while finding a quarter of the
  notes or fewer.

### 6.5 Slakh, separated stems, tempo detected (no oracle): end to end

The 13 songs whose BS-RoFormer SW separation was cached when the runs started (Track00001 to
00013; the other seven were still separating, one song at a time under the heavy lock), with
everything detected: stems, tempo, events. All twelve variants ran on those 13 songs from one
cache, one profile at a time, and every kept chart was checked to be its own run's. Expert,
F1 at 10 ms / timing p95 ms (every tolerance in `SPLIT/tables.md`):

| variant | drums | bass | guitar | piano | other |
|---|---|---|---|---|---|
| A split_bp (grid) | 0.783 / 7.1 | 0.341 / 33.5 | 0.359 / 35.4 | 0.720 / 14.5 | 0.177 / 39.4 |
| B split_flux (grid, no pitch) | 0.787 / 7.0 | 0.181 / 30.7 | 0.208 / 27.7 | 0.617 / 11.0 | 0.131 / 28.0 |
| D1 split_bp_timed | 0.766 / 7.9 | 0.369 / 33.8 | 0.415 / 33.8 | 0.755 / 10.9 | 0.166 / 37.8 |
| D2 split_bp_measured | 0.771 / 9.0 | 0.416 / 28.1 | 0.531 / 30.9 | 0.725 / 11.8 | 0.187 / 37.8 |
| E-pair timed | 0.766 / 7.9 | 0.362 / 31.5 | 0.399 / 31.5 | 0.649 / 10.2 | 0.160 / 40.1 |
| E-pair measured | 0.771 / 9.0 | 0.406 / 22.9 | 0.545 / 30.0 | 0.781 / 11.0 | 0.167 / 39.2 |
| E-pair mixed (`split_bp_fluxpair_mixed`) | 0.766 / 7.9 | 0.406 / 22.9 | 0.545 / 30.0 | 0.781 / 11.0 | 0.167 / 39.2 |
| E-att timed | 0.765 / 7.9 | 0.476 / 26.5 | 0.399 / 31.5 | 0.649 / 10.2 | 0.160 / 40.1 |
| E-att measured | 0.770 / 9.0 | 0.544 / 22.7 | 0.543 / 30.0 | 0.781 / 11.0 | 0.167 / 39.2 |
| E-att mixed (`split_bp_attack_mixed`) | 0.765 / 7.9 | 0.477 / 26.5 | 0.543 / 30.0 | 0.781 / 11.0 | 0.167 / 39.2 |
| B timed (no pitch) | 0.768 / 7.9 | 0.217 / 21.4 | 0.195 / 24.0 | 0.646 / 5.3 | 0.118 / 29.0 |
| B measured (no pitch) | 0.773 / 9.0 | 0.363 / 21.2 | 0.291 / 26.3 | 0.641 / 7.9 | 0.121 / 30.2 |

- **Drums do not depend on the separation** (ADTOF runs on the mix; only the timing reads
  the drum stem): E-pair mixed's drums score the same on true and separated stems (F1 at 10 ms
  0.768 and 0.766 on these 13 songs). On-grid drums lead off-grid ones on p95 by about 1 ms
  (E-pair mixed − D2: −1.18 [−7.89, −0.19]).
- **Separation costs the pitched parts, unequally.** E-pair mixed on the same 13 songs, true
  stems to separated: piano F1 at 10 ms 0.921 to 0.781 and p95 6.4 to 11.0 ms, bass 0.489 to
  0.406, "other" 0.240 to 0.167; guitar holds (0.507 to 0.545). Bleed rises from 0.02 to
  0.11 on piano and from 0.07 to 0.09 on bass.
- **Bass.** E-att measured has the best F1 at 10 ms (0.544; it wins the bass rank among all
  twelve). E-att's bias stays near zero here (−0.4 ms timed, +3.6 measured): the early attack
  seen on Tier A's separated bass (section 6.3) does not show on Slakh's.
- **Piano.** Among variants with pitch, E-pair and E-att measured lead (F1 at 10 ms 0.781,
  p95 tied with A and D1); SuperFlux on the grid (B timed) is the most precise (5.3 ms) with
  half the recall and no pitch.
- **Vocals.** Slakh has none; the separator's vocal stem gives 4 or 5 expert notes in all,
  every one unmatched.

### 6.6 Holds (split_v1 0.3.0): the default's planner and lattice in every instrument

Main took the 808 long notes as its default (cbbd498). The coordinator then asked that split
charts hold the way the default does, that the drums and bass charts carry the 808s, and that
hold metrics be reported per instrument and tier. Section 4.2 has the rule. Both composed
profiles ran again at 9e06e03 on Tier A (`tier_a`, `tier_a_struct`), on Slakh with true and
with separated stems (now all 20 songs), and on track S's 808 set (`tier_a_808`). User song 1 was
rendered at 150 BPM beside the default. Every table is in `SPLIT/tables.md`.

**Onsets do not move, except the drums, which take the default's level gate.**

- Pitched parts score as in 0.2.1 at expert on every set: within one note, F1 at 10 ms within
  0.001.
- Drums, E-pair mixed on true stems: p95 goes from 7.1 to 8.0 ms, +0.85 [−0.08, +1.61], and F1
  at 5 ms from 0.640 to 0.634, −0.006 [−0.018, +0.000]. Both intervals contain zero, and E-att
  mixed moves the same.
- Drums elsewhere: 7.9 to 7.8 ms on separated stems (13 songs). Tier A's per-instrument drum
  p99 goes from 2.60 to 2.34 ms (`tier_a`) and from 2.72 to 2.65 ms (`tier_a_struct`).
- Gates. BENCHMARK.md's whole-song event gate: E-pair mixed 10.33 and 10.63 ms, passes (0.2.1:
  10.50 and 10.63); E-att mixed 12.82 and 15.44 ms, fails (0.2.1: 12.90 and 15.44). The
  per-instrument gate gives the same answer as before: drums and bass pass, "other" fails at
  45.28 and 34.49 ms.
- Section 7's winner and recommendation stand.

**End to end on all 20 separated songs.** The seven songs that section 6.5 lacked are now
separated. Expert, F1 at 10 ms / timing p95 ms:

| profile (0.3.0) | drums | bass | guitar | piano | other |
|---|---|---|---|---|---|
| E-pair mixed (`split_bp_fluxpair_mixed`) | 0.696 / 7.7 | 0.486 / 24.6 | 0.500 / 29.4 | 0.786 / 11.1 | 0.161 / 43.0 |
| E-att mixed (`split_bp_attack_mixed`) | 0.696 / 7.7 | 0.566 / 25.7 | 0.498 / 29.5 | 0.785 / 11.1 | 0.161 / 43.0 |

- **Bass.** On 20 songs, E-att mixed's lead on F1 at 10 ms is beyond the interval: +0.080
  [+0.022, +0.160]. On 13 songs it was +0.071 [−0.009, +0.157], a tie.
  - Timing p95 stays tied, +1.1 [−11.5, +4.8], so the rule's second key now picks E-att mixed
    for bass.
  - F1 at 5 ms: +0.151 [+0.045, +0.266]. Tight p95: −11.5 ms [−13.0, −5.0].
  - E-att mixed plays fewer bass notes: R 50 −0.320 [−0.395, −0.245].
- **Guitar** keeps section 7.4's exception: E-att − E-pair −0.002 F1 at 10 ms [−0.003,
  −0.000].

**Hold metrics per instrument.** These are track C's definitions (`m2m.chartmetrics`): a hold
matches a sustained truth sound when its start is within the tolerance and its end within
max(100 ms, 20 %) of the sound's end. Coverage is the share of sustained time that holds cover.
Here each split chart's holds are matched only to its own part's sustained notes. A drum
chart's kick holds are matched to the bass part's: the 808 or bass note the kick starts.

E-att mixed. Each set gives holds, then hold precision at 10 and 50 ms, hold recall at 50 ms
and coverage:

| part, tier | true stems: holds | HP 10 | HP 50 | HR 50 | cover | separated: holds | HP 10 | HP 50 | HR 50 | cover |
|---|---|---|---|---|---|---|---|---|---|---|
| drums, easy | 29 | 0.379 | 0.724 | 0.145 | 0.167 | 29 | 0.448 | 0.793 | 0.145 | 0.153 |
| drums, expert | 134 | 0.313 | 0.694 | 0.118 | 0.153 | 129 | 0.279 | 0.612 | 0.102 | 0.151 |
| bass, easy | 76 | 0.724 | 0.829 | 0.354 | 0.330 | 87 | 0.690 | 0.828 | 0.391 | 0.397 |
| bass, expert | 364 | 0.687 | 0.799 | 0.518 | 0.598 | 315 | 0.629 | 0.813 | 0.443 | 0.510 |
| guitar, expert | 192 | 0.396 | 0.542 | 0.121 | 0.309 | 121 | 0.463 | 0.661 | 0.103 | 0.252 |
| piano, expert | 417 | 0.412 | 0.417 | 0.256 | 0.542 | 372 | 0.285 | 0.304 | 0.161 | 0.433 |
| "other", expert | 139 | 0.094 | 0.137 | 0.012 | 0.091 | 148 | 0.041 | 0.061 | 0.003 | 0.078 |

- **No hold overlaps a note** (`hold_overlap` 0 everywhere), as the planner requires.
- **Bass holds are mostly real.** 80 to 83 % match a sustained bass note at 50 ms.
  - E-pair mixed's off-grid bass holds more of them, at a slightly higher precision. Expert, true stems:
    507 holds, HP 50 0.819, HR 50 0.626, coverage 0.715. Separated: 503 holds, 0.841, 0.669,
    0.742.
- **Kick holds.** 61 to 79 % match a sustained bass note that the kick starts. Recall is low
  (0.10 to 0.15) because most of Slakh's long bass notes do not start on a kick.
- **"Other"'s holds rarely match** (HP 50 0.06 to 0.14), like its onsets.
- **Vocals.** The separator's vocal stem gets 14 to 16 expert holds on Slakh, which has no
  vocals to match.

**User song 1 (150 BPM, separated stems, no truth).**

- **Holds per chart**, E-att mixed, easy to expert:
  - drums: 99, 141, 86, 45 (all kicks);
  - bass: 13, 13, 32, 46;
  - vocals: 0, 0, 5, 7;
  - "other": 15, 2, 15, 14.
- **Against the default's own charts.** Both take kicks from ADTOF through the same lattice, so
  a kick is the same event, with the same 808 length, in both:

| tier | default: holds / notes | split drums: holds / notes | default's holds kept (same kick, same end) | not in the split chart | split-only holds |
|---|---|---|---|---|---|
| easy | 144 / 236 | 99 / 123 | 86 | 57 (and 1 as a tap) | 13 |
| normal | 37 / 440 | 141 / 398 | 36 | 1 | 105 |
| hard | 46 / 491 | 86 / 547 | 46 | 0 | 40 |
| expert | 45 / 495 | 45 / 686 | 45 | 0 | 0 |

- **Hard and expert:** the drums chart holds every 808 the default holds, with the same end.
- **Normal holds more than the default:** its notes are at most 8ths (`max_divisor` 2), so
  fewer notes start inside an 808.
- **Easy misses 57 of the default's 144 held 808s.** Split tiers are relative to the
  instrument (section 4.2). Drums' easy tier is a quarter of the drum part's rate: 0.77 notes
  a second here, against the default's 1.5. It plays 123 notes, 99 of them holds.
- **The bass chart misses most 808s, because the bass stem's notes start late against the
  kick.**
  - bp_attack's onsets come a median 28 ms after the kick (10 to 90 %: −3 to +98 ms; 23 of
    139 within 12 ms). Most fall off the grid, so E-att mixed's on-grid bass charts only 51
    expert notes and holds 23 of the 144 808s the default holds in easy.
  - bp_fluxpair's onsets come a median 62 ms late (32 to 75 ms), and 122 of 136 snap to a
    grid point a sixth of a beat late (66.7 ms at 150 BPM).
  - The bass notes' measured lengths do match the 808s (median ratio 1.00, 10 to 90 %: 0.92
    to 1.17), so the holds would be right if their starts were.
- **Overlays:**
  `shared/cache/split/user_song_1/<profile>/audition_{drums.easy,drums.hard,bass.hard,bass.expert,vocals.hard,other.hard}.flac`,
  and the default's easy tier in `shared/cache/split/user_song_1/default/`.

**Track S's 808 set** (`tier_a_808`). Five trap-style songs, FLAC, full pipeline; their 808s
come from each case's spec, and there are no bass-part events. The default ran beside the
split profiles on the same work directory. Its holds were scored like a split drum chart's,
against the 808s only (the standard bench's recall also counts the pads).

- **Drum holds, tempo detected** (split; the default's in brackets), from easy to expert:
  - holds: 20, 5, 7, 0 (25, 2, 1, 0);
  - hold precision at 50 ms: 0.85, 0.60, 0.71, none (0.84, 0.00, 1.00, none).
- **Matched kick by kick,** the split's 20 easy holds are 20 of the default's 25: the same
  kicks with the same ends. The other 5 are not in the split's sparser easy tier.
- **Expert holds nothing in either**, because the set's hi-hats start inside every 808.
- **Tempo.** beat_this reads two cases (sine_150, limited_150) at 75 BPM, which halves their
  holds in beats. With the true tempo (`--oracle tempo`):
  - The split drums chart holds 34, 12, 10 and 0, at hold precision 0.77, 0.75 and 0.70.
  - The default holds 37, 3, 1 and 0, at 0.78, 0.00 and 1.00.
  - Kick by kick, the split keeps 32 of the default's 37 easy holds (5 are not in its easy
    tier), all 3 in normal and the 1 in hard, with the same ends.
- **No bass chart.** Basic Pitch is unsure of these clean 808s: median confidence 0.18 to
  0.40 per case. Only 1 to 11 bass notes per song reach `split_v1`'s support threshold (0.5),
  so no case gets a bass chart. On user song 1, 185 of 262 bass notes pass.
- **Drum onsets:** F1 0.933 at 5 to 50 ms, p95 2.2 ms, in both profiles. The per-instrument
  gate passes (expert p99 3.53 ms).

**What remained for holds after 0.3.0, and where each item went.**

1. **Easy drums.** The drum part's easy tier needed the default's density to hold every 808
   the default holds in easy. Done in 0.6.0 and 0.6.1 with an absolute easy target for drums
   (section 4.2). Counting a hold's length in density could not get there (section 6.7).
2. **Bass on 808s.** The bass chart needs the kick's time for an 808: the 808 sounds with the
   kick, and Basic Pitch places its start late (user song 1). On clean 808s Basic Pitch is not
   confident enough to chart them at all (the 808 set). The coordinator gave this to track E,
   which will emit bass-stem 808 events. `split_v1` takes them as bass-stem events, with no
   change here. The kick stand-in sketched in 0.3.0 was not built.
3. **Kick lengths that ran past short staccato bass notes.** Fixed by track E's `m2m.sustain`
   0.2.0, where a kick's length stops where the bass sound stops. The split profiles extend
   the default, so they took the fix with no change here, and section 6.7 is measured with
   it.

### 6.7 The shipped profile `split` (split_v1 0.6.1)

After the merge, the coordinator asked for four things:

1. whole-song charts in a split file equal to the default's, byte for byte;
2. a shipped profile `split`;
3. an easy drums tier that holds every 808 the default holds;
4. the bass 808s, which went to track E.

Everything here runs at 0c00ab9, with split_v1 0.6.1, track E's `m2m.sustain` 0.2.0 and
track C's derived 808 ends. It ran from a detached worktree, reusing each set's work
directory. The tables are the "shipped profile" blocks of `SPLIT/tables.md`. "0.3.0" below
means E-att mixed as section 6.6 ran it. 0.6.1 differs from 0.6.0 only on drum parts that
play at most 1.5 positions per second (section 4.2). User song 1, Tier A and the 808 set have
none (their sparsest drum parts play 3.1 and 5.3), so their charts are the same in both.

**1. The whole-song charts are the default's.** Section 4.3 has the mechanism.

- **User song 1 at 150 BPM.** The split file's whole-song charts, its sections and the default's
  955 events (of 3,715 in the file) are identical to `--profile default`'s, byte for byte.
  - Notes and holds per tier, easy to expert: 237 / 142, 440 / 37, 491 / 45 and 495 / 44.
  - Before (0.4.0), easy had 238 notes and 70 holds, and expert had 1,196 notes.
- **The same check on the Tier A sets and the 808 set** (`m2m run` with both profiles,
  at 0c00ab9): identical on all 39 Tier A items (the 11 `tier_a` cases as FLAC and both
  MP3s, and the 6 `tier_a_struct` songs) and on the 5 cases of the 808 set.
- **The whole-song gate in `m2m bench`.** `split` failed it at 12.82 and 15.44 ms until
  `m2m bench` stopped scoring the split-only events with the whole-song ones (section 4.3).
  Now its result files on `tier_a` and `tier_a_struct` read like the default's:
  - p99 2.17 and 2.54 ms, gates passed;
  - F1 at 10 ms 0.676 and 0.705;
  - p95 1.40 and 1.18 ms.

  On the 808 set its verdict is the default's too: false with the tempo detected, because
  sine_150 and limited_150 come out at half tempo (75 BPM) in both, and true with the true
  tempo (p99 3.78 ms).
- **The per-instrument gate** (BENCHMARK.md, decision rule 1), p99 ms on tight truth, easy
  and expert:

| set | drums easy | drums expert | bass easy | bass expert |
|---|---|---|---|---|
| `tier_a` | 5.22 | 2.34 | 11.00 | 11.42 |
| `tier_a_struct` | 4.47 | 2.65 | 8.22 | 8.05 |
| `tier_a_808` (tempo detected) | 3.67 | 3.53 | no chart | no chart |

  All pass. Guitar, piano and vocals have no Tier A truth, so they are not gated, and they
  ship ungated.

**2. The profile.** `profiles/split.yaml` is `split_bp_attack_mixed` with `instruments:
[drums, bass, guitar, piano, vocals]`. Run it as `m2m run SONG --out DIR --profile split`.

- An instrument whose stems the separator flagged empty gets no charts. On user song 1 that is
  guitar (25.0 dB under the mix in its best band, active in 0.9 % of frames) and piano
  (−114 dBFS).
- So user song 1 gets drums, bass and vocals, beside the default's four whole-song tiers.

**3. Easy drums hold the default's 808s.** On user song 1, a kick is the same event with the same
808 length in both files:

| tier | default: notes / holds | split drums: starts / notes / holds | default's holds kept (same kick, same end) | drums target (notes/s) |
|---|---|---|---|---|
| easy | 237 / 142 | 237 / 237 / 142 | 142 of 142 | 1.5 |
| normal | 440 / 37 | 299 / 495 / 99 | 37 of 37 | 1.93 |
| hard | 491 / 45 | 384 / 589 / 63 | 45 of 45 | 2.46 |
| expert | 495 / 44 | 484 / 689 / 44 | 44 of 44 | 3.10 |

- **0.5.0, for comparison.** With relative targets the drums had 125, 219, 337 and 484
  starts, and easy held 86 of the default's 142 808s.
- **Why counting length in density could not get there.** The relative easy target allows
  about 123 notes, fewer than 142 holds. A hold counted as 1 + length/2 notes (track C's
  `density_err_holds`) costs more of that target, not less.
- **drums.easy is the default's easy tier:** the same starts and the same holds.
- **Overlays:** `shared/cache/split/user_song_1/v06_split/audition_{drums.easy,drums.normal,drums.hard,bass.hard,vocals.hard}.flac`
  (rendered at 0.6.0, whose charts are 0.6.1's), with the default's easy beside them in
  `user_song_1/v05_default/audition_easy.flac`.

Across the sets, drums only. The rates are medians per second of the chart's span. C-density
counts a hold as 1 + length/2 notes, as track C's `density_err_holds` does:

| set | songs with drums | default's easy holds kept | drums.easy = default's easy | easy starts/s | easy taps/s | easy C-density/s | normal / expert starts/s | tiers rise: starts, C-density |
|---|---|---|---|---|---|---|---|---|
| user song 1 | 1 | 142 of 142 | 1 | 1.51 | 0.61 | 2.19 | 1.91 / 3.09 | 1, 1 |
| 808 set, tempo detected | 5 | 24 of 24 | 5 | 1.51 | 1.30 | 1.71 | 2.49 / 5.32 | 5, 5 |
| 808 set, true tempo | 5 | 31 of 31 | 5 | 1.51 | 1.30 | 1.73 | 2.56 / 5.55 | 5, 5 |
| `tier_a` (33 items) | 16 | 7 of 7 | 16 | 1.50 | 1.50 | 1.50 | 2.53 / 5.42 | 16, 16 |
| `tier_a_struct` | 6 | 48 of 48 | 6 | 1.49 | 1.48 | 1.49 | 2.72 / 5.97 | 6, 6 |
| Slakh, true stems | 19 | 43 of 43 | 18 | 1.48 | 1.47 | 1.49 | 1.61 / 2.19 | 19, 18 |
| Slakh, separated | 19 | 44 of 48 | 17 | 1.47 | 1.47 | 1.48 | 1.66 / 2.16 | 19, 18 |

**Easy still reads as easy.**

- Its finest step is an 8th note (1/2 beat), with one note per position.
- On every song, easy's starts per second are at or below normal's, which are at or below
  hard's and expert's.
- Track C's density rises from easy to expert everywhere but one Slakh song (Track00020, true
  and separated stems). There the default's own easy tier holds 23 kicks under long bass
  notes, half the time. Counting length, easy (1.93) comes out above normal (1.79). Counting
  starts, it is 1.18 per second against 1.61.

**Where easy drums miss.** One song misses, on separated stems only: Track00013 keeps 2 of
the default's 6 easy holds. No 808 set and no Tier A item misses.

- **The cause.** In easy, the default's `replace` planner may start a hold on a slot of the
  tier above and drop the taps under it. The default's normal (3 notes per second) has almost
  every drum position. The split's normal is sparser, relative to the part. On Track00013,
  separated, it targets 1.92 per second and has 113 of the part's 185 positions. It lacks
  the four slots where the default's easy starts a hold (beats 26, 42, 74 and 106), so
  drums.easy plays the next beat as a tap instead.
- **Sparse drum parts (0.6.1).** 6 of the 19 Slakh drum parts play at most 1.5 positions per
  second.
  - In 0.6.0 every tier took 1.5 there, and the four tiers came out nearly the same. So
    easy had no denser tier above it to start holds on: on Track00014, separated, it missed
    2 of the default's 6 easy holds. Slakh kept 41 of 43 on true stems and 42 of 48
    separated.
  - In 0.6.1 the harder tiers take their caps. On all six songs, on both stem sources, the
    four drum tiers then hold the default's tiers' positions exactly (Track00014: 39 / 52 /
    55 / 55 starts on true stems). Slakh keeps 43 of 43 and 44 of 48.
  - Where the default's own ladder has easy = normal (4 of the 6) or one chart for all four
    tiers (Track00015, whose easy already plays all 48 positions), the split's does too.
- **Just above 1.5.** A drum part slightly denser than easy's target leaves the spread little
  room, so its harder tiers sit close to easy. On Slakh no part plays between 1.40 and 1.95
  positions per second. Track00017 (2.09) shows it: its normal (target 1.66) has the same 88
  positions as easy, against the default's 89 easy starts. It is the one song where
  drums.easy is not the default's on both stem sources; it has no easy holds to miss.
- **The alternative: pin normal too.** With normal pinned to the default's 3 notes per
  second as well (`tier_targets: {drums: {easy: 1.5, normal: 3.0}}`, a profile setting),
  rerun on the same events:
  - Every hold is kept: 190 of 190 on user song 1 and the 19 separated songs (0.6.1: 186). On true
    stems and the 808 set with the true tempo both keep 74 of 74 (0.6.0: 72).
  - The top tiers flatten. Normal comes within 5 % of expert's starts on 9 of those 20 songs
    (0.6.1: 2). User song 1's drums would be 237 / 440 / 479 / 484 starts, against 237 / 299 /
    384 / 484.
  - I kept the easy pin alone (decision 7, section 9). It costs 4 holds in one song.

**Onsets: E-att mixed 0.3.0 against `split` 0.6.1** (paired bootstrap over 20 songs, expert;
`split` − 0.3.0):

| instrument | true stems: timing p95 ms | true stems: F1 at 10 ms | separated: timing p95 ms | separated: F1 at 10 ms |
|---|---|---|---|---|
| drums | +0.41 [−0.15, +2.66] | +0.007 [−0.002, +0.018] | +0.26 [−0.09, +2.21] | +0.008 [−0.001, +0.018] |
| bass | −0.01 [−0.29, +0.63] | −0.003 [−0.007, +0.000] | +0.09 [−0.68, +0.75] | −0.006 [−0.010, −0.001] |
| guitar | +0.00 [−0.15, +2.84] | −0.003 [−0.007, +0.002] | −0.07 [−1.10, +0.18] | +0.003 [−0.001, +0.007] |
| piano | +0.00 [−0.08, +0.25] | −0.006 [−0.012, −0.001] | +0.03 [−0.22, +0.26] | −0.005 [−0.011, +0.001] |

- **The pitched parts move by 0.006 F1 or less.** Two moves go beyond the interval: piano
  on true stems and bass on separated stems. They are an order of magnitude below the leads
  that decided section 7 (bass +0.080 F1 at 10 ms end to end).
- **The cause is the sections, not the events.** The pitched events are identical on all 20
  songs: the same samples, beats, pitches and ends. The sections differ on every song,
  because structure now sees only the default's events, as the default does. That changes
  heuristic_v1's phrases, budgets and repeat groups. Split-only ids also now follow the
  default's, which moves heuristic_v1's ties.
- **The drums are the default's events.** They are now snapped by the default's events
  alone (62 of 5,305 re-snapped on true stems), with track E's 0.2.0 lengths (230 kick ends
  moved). Expert drums find more: recall at 50 ms +0.016 [+0.001, +0.039] on true stems and
  +0.017 [+0.002, +0.037] separated, because the six sparse parts' expert tiers now play the
  whole part (0.3.0 targeted their activity, which heuristic_v1's phrase budgets do not fill).
- **Easy drums get busier.** F1 at 10 ms goes from 0.272 to 0.491 on true stems, +0.22
  [+0.17, +0.27], and from 0.267 to 0.487 separated. Recall at 50 ms goes from 0.16 to 0.34,
  and precision at 10 ms from 0.97 to 0.96.
- **"Other" is no longer charted.**

**Hold metrics per instrument and tier** (track C's definitions as in 6.6: holds, hold
precision at 10 and 50 ms, hold recall at 50 ms, sustain coverage; `split`, 20 Slakh songs):

| part, tier | true stems: holds | HP 10 | HP 50 | HR 50 | cover | separated: holds | HP 10 | HP 50 | HR 50 | cover |
|---|---|---|---|---|---|---|---|---|---|---|
| drums, easy | 43 | 0.581 | 0.767 | 0.246 | 0.275 | 44 | 0.614 | 0.818 | 0.246 | 0.259 |
| drums, normal | 21 | 0.333 | 0.619 | 0.058 | 0.088 | 20 | 0.300 | 0.600 | 0.052 | 0.079 |
| drums, hard | 160 | 0.344 | 0.762 | 0.140 | 0.170 | 159 | 0.308 | 0.717 | 0.135 | 0.173 |
| drums, expert | 134 | 0.299 | 0.746 | 0.114 | 0.144 | 132 | 0.295 | 0.697 | 0.107 | 0.147 |
| bass, easy | 77 | 0.740 | 0.831 | 0.369 | 0.346 | 84 | 0.690 | 0.810 | 0.348 | 0.362 |
| bass, expert | 362 | 0.688 | 0.798 | 0.518 | 0.594 | 314 | 0.627 | 0.809 | 0.443 | 0.509 |
| guitar, expert | 189 | 0.397 | 0.545 | 0.119 | 0.302 | 123 | 0.463 | 0.659 | 0.106 | 0.255 |
| piano, expert | 415 | 0.412 | 0.417 | 0.254 | 0.539 | 367 | 0.286 | 0.305 | 0.161 | 0.432 |
| vocals, expert | - | - | - | - | - | 12 | 0.000 | 0.000 | - | - |

- **Drums, easy.** Its holds are the default's easy holds: 43 on true stems (0.3.0: 29),
  with hold precision at 50 ms 0.767 (0.724) and recall 0.246 (0.145). The 0.3.0 kicks had
  their lengths before track E's sustain 0.2.0.
- **Bass, guitar and piano** hold as in 0.3.0: bass expert holds 362, 0.798 and 0.518 on true
  stems.
- **Vocals.** The separated vocal stem holds 2 to 12 notes per tier, on songs without vocals.

**The 808 set** (drum holds against the 808s only, each tier; the default's whole-song tiers
scored the same way with today's metrics):

| tempo | split drums: holds per tier, easy to expert | hold precision at 50 ms | easy: recall at 50 ms, coverage | default: holds per tier | default: precision | default easy: recall, coverage |
|---|---|---|---|---|---|---|
| detected | 24, 7, 5, 0 | 1.00 in every tier | 0.600, 0.648 | 24, 3, 1, 0 | 1.00 | 0.600, 0.648 |
| true (`--oracle tempo`) | 31, 10, 8, 0 | 1.00 | 0.400, 0.449 | 31, 3, 1, 0 | 1.00 | 0.400, 0.449 |

- **Easy is the default's**, hold for hold.
- **Normal and hard hold more 808s** than the default's, all of them right.
- **Expert holds none in either**, because the set's hi-hats start inside every 808.
- **0.3.0, rescored with today's metrics** (copies in
  `shared/cache/split/scratch/rescored_030/`; kick lengths before sustain 0.2.0): easy held
  20 with precision 0.85 (tempo detected), and 34 with 0.765 (true tempo).
- **Drum onsets and gates.** Drum onsets score as before: F1 at 5 to 50 ms 0.933 at expert,
  p95 2.2 ms. The per-instrument gate passes.
- **No bass chart yet.** There is still no bass chart on the 808 set, because Basic Pitch is
  not confident enough on clean 808s (section 6.6). On user song 1, bass holds sit at the
  default's 808s 11, 2, 6 and 9 times, easy to expert. Track E's bass-stem 808 events will
  feed both.

**4. The bass 808s, with track E.**

- **How they reach the bass chart.** `split_v1` takes any bass-stem event into the bass
  chart's pool, so E's 808 events need no change here. They are eligible when on the grid
  (`split` charts the bass on the grid only) and when they pass heuristic_v1's thresholds
  (confidence at least 0.5, timing confidence at least 0.1).
- **One thing to check when they land.** From a backend that is not split-only, they also
  join the default's whole-song pool. They do not merge with `bp_attack`'s split-only bass
  notes, because each layer merges only within itself. Where both land on one grid position,
  the bass chart plays one note if the pitches match (one lane). Otherwise it plays a
  two-note chord from normal up.

**Cost.** 34.8 s per audio minute on true stems (0.3.0: 35.7) and 691.6 separated (691.1),
with a peak RSS of 826 MB. The split-only layer, the per-instrument targets and the bench
change add nothing measurable.

### 6.8 Truth ends at the excerpt (datasets 0.2.0): which hold numbers move

Since 1148ec5, main's lattice cuts every chart length, and its `end_beat`, at the audio's last
sample (track G found ends past the audio). The truth was not cut: 183 BabySlakh notes ran up
to 7.2 s past their excerpts (section 2.2). A hold that matched such a note only because both
ran past the audio missed once the chart was cut. Track E measured piano easy hold precision
at 50 ms (the bench key) falling from 0.549 to 0.537 on separated stems. At the coordinator's
request both builders now cut a truth note at the excerpt's last sample, the lattice's rule
(0.2.0; sections 2.2 and 2.4).

**How it was measured: the same charts on both truths.**
- `split` at 1447f2b (main fa7a6e2's code) ran on 0.1.0 and on 0.2.0, on true and on
  separated stems, from the same work directories.
- The separated run on 0.1.0 equals track E's 1148ec5 run, key for key.
- The charts of section 6.7 (0c00ab9) were also rescored on 0.2.0.
- Full tables: the block "Truth ends at the excerpt" of `SPLIT/tables.md`.

**Only hold keys move.**
- **Unchanged:** every onset key, on every part and tier: F1, precision and recall at 5 to
  50 ms, timing, bleed, lanes and presence. So no ranking changes, since rule 2 ranks on onset
  timing and F1.
- **Moved:** hold precision and recall at every tolerance, the count of sustained notes, and
  sustain coverage, on every part. They move in the split files and in the bench files'
  per-chart keys. The whole-song tiers' hold keys move too, because their 808 holds are scored
  against the bass part's sustained notes.
- **Up, wherever they move.** A chart hold that ends at the audio's end now meets a truth note
  that ends there too; before, the note ran on and the end missed. And up to 10 sustained
  notes per part and tier that started near the end are now shorter than the tier's minimum
  hold, so they no longer count. That shrinks recall's denominator.

Hold precision at 50 ms, `split` at 1447f2b, 0.1.0 → 0.2.0. "Own part" is the split metrics
(holds against the part's own sustained notes; drums against the bass part's). "Bench key" is
`hold_precision_50ms.<part>.<tier>` (against every sustained note of the family, melodic for
guitar and piano). For drums and bass the two are equal.

| part | tier | true stems: own part | true stems: bench key | separated: own part | separated: bench key |
|---|---|---|---|---|---|
| drums | easy | 0.959 → 1.000 | equal | 0.962 → 0.981 | equal |
| drums | normal | 0.889 → 1.000 | equal | 0.933 → 1.000 | equal |
| drums | expert | 0.971 → 0.990 | equal | 0.938 → 0.948 | equal |
| bass | easy | 0.841 → 0.870 | equal | 0.829 → 0.855 | equal |
| bass | expert | 0.856 → 0.870 | equal | 0.841 → 0.854 | equal |
| guitar | easy | 0.688 → 0.703 | 0.750 → 0.766 | 0.636 | 0.727 |
| guitar | expert | 0.540 → 0.545 | 0.619 → 0.624 | 0.650 → 0.659 | 0.707 → 0.715 |
| piano | easy | 0.608 → 0.614 | 0.739 → 0.745 | 0.430 → 0.446 | 0.537 → 0.554 |
| piano | expert | 0.417 → 0.429 | 0.533 → 0.545 | 0.302 → 0.319 | 0.450 → 0.466 |
| whole song | easy | | 0.935 → 0.968 | | 0.971 → 0.985 |
| whole song | normal | | 0.818 → 1.000 | | 0.900 → 1.000 |

- **Track E's piano easy bench key:** 0.549 at 877f0fc (chart and truth both past the audio),
  0.537 at 1148ec5 (the chart cut, the truth not), 0.554 with both cut.
- **The largest moves are in small counts.** Drums normal holds 15 to 18 notes, and the
  whole-song normal tier 10 or 11. Their one or two misses were holds at the audio's end.
- **Recall at 50 ms** rises by 0.003 to 0.04, for example bass easy on true stems 0.385 →
  0.426.
- **Guitar on separated stems** moves only in expert: no easy-to-hard guitar hold sat on a
  note that ran past the audio.
- **The charts of section 6.7** (0c00ab9, from before the lattice cut lengths at the audio)
  move the same way:
  - bass expert own part on true stems 0.798 → 0.815;
  - piano easy separated 0.434 → 0.451;
  - drums normal on true stems 0.619 → 0.714;
  - guitar: hold precision at 50 ms does not move, and recall rises by at most 0.001.
  The tables of sections 6.6 and 6.7 stay as measured on 0.1.0.
- **RWC-P** (section 2.4) was built at 0.2.0 before its runs, so it has no 0.1.0 numbers to
  compare.

### 6.9 Slakh test split: songs Basic Pitch did not train on (32 songs, 44.1 kHz)

Six profiles at 1447f2b on `tier_b_slakh_test_split@0.2.0` (section 2.3), tempo detected,
expert tier, on true stems (`--oracle stems`) and on separated stems (no oracle). Rule 2 ranks
on tight truth (aligned stems, 69 % of the events here), so the tables are on it too. Every
table, with all truth as well: the Slakh test split block of `SPLIT/tables.md`; raw output:
`shared/cache/split/scratch/slakhtest_*.txt`.

**Which profiles, and why.**
- `split`, `split_bp_only` and `split_bp_fluxpair_mixed` (E-pair mixed), as asked.
- E-att measured (`split_bp_attack_measured`): the best bass F1 on BabySlakh, but not
  eligible, because its bass fails Tier A (section 7.3). Does its lead hold?
- D2 (`split_bp_measured`) and A (`split_bp`): Basic Pitch on measured time and on the grid.
  E's backends were tuned on BabySlakh's true stems (section 6.3), so their leads over these
  two are what tuning could have inflated.

**Identical items.** A file pools, per instrument, the songs it charts; a song it does not
chart is a presence miss, not a recall miss. Two songs are charted by some files only:
- Track01993's bass (75 truth onsets): `split` and `split_bp_only` chart none. Only 6 of
  their 149 attack-start bass events fall on the grid, short of the selector's 16 positions.
  The other four profiles chart it.
- Track02079's drums (293 truth onsets): no profile charts them. ADTOF's 140 events on the drum
  stem fall on 15 grid positions, one short of 16.

So the tables and ranks below pool, per instrument, only the songs that every profile charts
(`split_bench.py --charted-by-all`, added for this): 31 songs for drums, bass and "other", 32
for guitar and piano. Pooled the default way, the ranks on the tight keys are the same.

**True stems.** Rows that chart the same notes are merged (within 4 notes; values within
0.001).

| part | variant | songs | notes | F1t 5 ms | F1t 10 ms | F1t 20 ms | F1t 50 ms | p95t (ms) | bias (ms) |
|---|---|---|---|---|---|---|---|---|---|
| drums | `split`, `split_bp_only`, E-pair mixed | 31 | 5,084 | 0.765 [0.701, 0.823] | 0.795 [0.744, 0.842] | 0.807 [0.758, 0.851] | 0.807 [0.758, 0.852] | 5.1 [2.4, 6.5] | +0.6 |
|  | E-att measured, D2 | 31 | 5,217 | 0.771 [0.713, 0.825] | 0.801 [0.755, 0.845] | 0.813 [0.767, 0.857] | 0.815 [0.768, 0.858] | 5.2 [2.5, 6.5] | +0.6 |
|  | A | 31 | 5,084 | 0.713 [0.626, 0.788] | 0.789 [0.736, 0.837] | 0.806 [0.758, 0.851] | 0.807 [0.758, 0.852] | 6.9 [4.3, 9.6] | +1.6 |
| bass | `split` | 31 | 3,395 | 0.750 [0.643, 0.834] | 0.801 [0.715, 0.872] | 0.828 [0.758, 0.884] | 0.836 [0.768, 0.891] | 8.1 [4.5, 14.4] | −2.2 |
|  | `split_bp_only` | 31 | 3,396 | 0.746 [0.642, 0.831] | 0.797 [0.710, 0.870] | 0.825 [0.752, 0.882] | 0.834 [0.766, 0.890] | 8.6 [4.7, 14.5] | −2.3 |
|  | E-pair mixed | 31 | 4,677 | 0.519 [0.412, 0.600] | 0.754 [0.675, 0.810] | 0.836 [0.778, 0.878] | 0.861 [0.805, 0.900] | 14.9 [11.1, 21.7] | +0.7 |
|  | E-att measured | 31 | 4,419 | 0.773 [0.692, 0.841] | 0.824 [0.747, 0.880] | 0.888 [0.845, 0.915] | 0.903 [0.867, 0.927] | 14.5 [6.3, 17.5] | −1.6 |
|  | D2 | 31 | 4,772 | 0.389 [0.336, 0.441] | 0.609 [0.535, 0.677] | 0.784 [0.713, 0.837] | 0.845 [0.780, 0.888] | 21.4 [18.7, 24.4] | +1.9 |
|  | A | 31 | 3,304 | 0.301 [0.149, 0.458] | 0.522 [0.396, 0.643] | 0.683 [0.621, 0.745] | 0.741 [0.683, 0.787] | 26.6 [14.2, 36.7] | −2.3 |
| guitar | `split`, `split_bp_only`, E-pair mixed, E-att measured | 32 | 6,697 | 0.430 [0.292, 0.552] | 0.633 [0.495, 0.737] | 0.687 [0.567, 0.776] | 0.712 [0.598, 0.797] | 19.4 [7.5, 23.6] | −1.8 |
|  | D2 | 32 | 6,848 | 0.352 [0.259, 0.428] | 0.556 [0.428, 0.660] | 0.675 [0.547, 0.770] | 0.703 [0.584, 0.789] | 19.1 [12.9, 22.7] | −1.2 |
|  | A | 32 | 4,363 | 0.140 [0.034, 0.286] | 0.388 [0.197, 0.575] | 0.545 [0.403, 0.671] | 0.603 [0.488, 0.703] | 34.1 [14.4, 41.6] | −3.1 |
| piano | `split`, `split_bp_only`, E-pair mixed, E-att measured | 32 | 4,067 | 0.501 [0.395, 0.605] | 0.820 [0.756, 0.880] | 0.875 [0.826, 0.918] | 0.878 [0.829, 0.922] | 8.4 [6.8, 11.4] | −3.8 |
|  | D2 | 32 | 4,131 | 0.443 [0.382, 0.496] | 0.735 [0.672, 0.794] | 0.866 [0.813, 0.911] | 0.873 [0.822, 0.919] | 13.1 [10.9, 14.7] | −3.3 |
|  | A | 32 | 3,543 | 0.468 [0.345, 0.590] | 0.737 [0.621, 0.837] | 0.823 [0.750, 0.881] | 0.830 [0.759, 0.886] | 14.7 [9.1, 16.7] | −2.8 |
| other | E-pair mixed, E-att measured | 31 | 6,904 | 0.074 [0.036, 0.118] | 0.195 [0.119, 0.274] | 0.327 [0.213, 0.452] | 0.384 [0.272, 0.500] | 37.0 [26.0, 40.6] | −0.6 |
|  | D2 | 31 | 6,875 | 0.106 [0.065, 0.151] | 0.225 [0.142, 0.307] | 0.324 [0.210, 0.447] | 0.382 [0.271, 0.497] | 34.6 [24.9, 37.6] | +1.4 |
|  | A | 31 | 5,311 | 0.221 [0.118, 0.334] | 0.256 [0.147, 0.374] | 0.291 [0.180, 0.411] | 0.365 [0.255, 0.479] | 35.7 [25.9, 42.0] | +5.1 |

**Ranks under the per-instrument rules, true stems.** Rule 1 as in section 7.3 (eligible for
bass: `split` and `split_bp_only` of these six); rule 2 on p95t, then F1t at 10 ms; rule 3's
paired intervals (`slakhtest_true_cba_rank_tight.txt`).

| part | eligible | leading group | out of it (leader − it) | `split` |
|---|---|---|---|---|
| drums | all | all six | none | in it |
| bass | `split`, `split_bp_only` | `split`, `split_bp_only`, E-pair mixed | E-att measured on p95t, −6.3 ms [−10.9, −0.2]; D2 −13.2 [−17.5, −7.8]; A −18.4 [−30.7, −5.9] | first of the eligible, tied with `split_bp_only` |
| guitar | all (no Tier A truth) | `split`, `split_bp_only`, E-pair mixed, E-att measured | A on p95t, −15.0 ms [−21.6, −0.4] (D2 led); D2 on F1t at 10 ms, +0.077 [+0.052, +0.102] | in it |
| piano | all (no Tier A truth) | `split`, `split_bp_only`, E-pair mixed, E-att measured, A | D2 on p95t, −4.7 ms [−5.7, −2.4] | in it |
| other | none | A, D2, E-pair mixed, E-att measured (p95t 34.6 to 37.0 ms) | none | not charted |

- **On true stems the winners hold.** `split` is in the leading group of every part it
  charts, and first among the eligible basses.
- **The 808 layer.** E's bass-stem 808 events supply 452 of `split`'s 3,481 expert bass notes
  (13 %). The note counts stay the same, so they mostly retime notes that `split_bp_only` has.
  `split` − `split_bp_only`: p95t −0.5 ms [−1.8, +0.5], F1t at 10 ms +0.004 [−0.001, +0.012],
  p99 −10.0 ms [−16.5, +0.2]. A tie, with a slightly shorter tail.
- **E-att measured's bass** has the best F1 at every tolerance (F1t at 10 ms 0.824), but its
  p95t is 14.5 ms against `split`'s 8.1, beyond the interval. On BabySlakh it ties at the top
  (section 7.3, and below). It is not eligible either way.
- **Drums.** The selections with off-grid drums (E-att measured, D2) tie with the on-grid ones
  here: p95t +0.08 ms [−0.28, +0.47]. On BabySlakh they are behind by 0.7 ms [0.1, 2.7].
  With a tie, the shipped on-grid drums stay (rule 3).
- **Piano against the grid.** A ties with `split` on piano: p95t +6.3 ms [−0.35, +9.0] behind
  it, F1t at 10 ms −0.083 [−0.204, +0.030]. On BabySlakh the same gap is beyond the interval
  (8.7 ms [5.0, 11.4]). A does not lead, so nothing argues for a switch; a grid piano inside
  `split` would also need a time basis per instrument, which `split_v1` does not have.
- **BabySlakh at the same commit.** For these comparisons the five other profiles were rerun
  on BabySlakh at 1447f2b, on true and separated stems. Its leading groups, true stems: drums
  `split`, `split_bp_only`, E-pair mixed and A; bass E-att measured, `split` and
  `split_bp_only` (E-pair mixed out on F1t at 10 ms); guitar as here; piano the same four
  without A. So the test split moves only ineligible or tied variants: the off-grid drums and A's
  piano join the group, and on bass E-att measured and E-pair mixed swap places.
- **The gate's p99 on this set**, for the record (BENCHMARK.md gates on Tier A): drums 10.6 to
  11.3 ms in every profile, under the 12 ms limit; bass 15.2 (`split`), 25.2
  (`split_bp_only`) and 29.3 to 38.3 for the rest; guitar 29.2 to 41.0; piano 12.3 to 18.1;
  "other" 42.7 to 46.2.

**Do E's leads survive out of training?** `split` minus D2 and minus A on tight truth, true
stems, identical items per instrument: BabySlakh (20 songs) against the test split (32 songs),
both at 1447f2b.

| part | key | − D2, BabySlakh | − D2, test split | − A, BabySlakh | − A, test split |
|---|---|---|---|---|---|
| bass | p95t (ms) | −10.9 [−15.2, −4.1] | −13.2 [−17.5, −7.8] | −18.8 [−24.4, −7.2] | −18.4 [−30.7, −5.9] |
| bass | F1t 10 ms | +0.106 [+0.041, +0.202] | +0.191 [+0.106, +0.268] | +0.229 [+0.080, +0.433] | +0.278 [+0.165, +0.412] |
| piano | p95t (ms) | −3.9 [−4.9, −2.5] | −4.7 [−5.7, −2.4] | −8.7 [−11.4, −5.0] | −6.3 [−9.0, +0.4] |
| piano | F1t 10 ms | +0.069 [+0.037, +0.102] | +0.085 [+0.048, +0.118] | +0.174 [+0.093, +0.279] | +0.083 [−0.030, +0.204] |
| guitar | p95t (ms) | −1.1 [−6.6, +3.4] | +0.3 [−5.6, +2.3] | −7.9 [−16.2, −2.8] | −14.7 [−22.4, −3.0] |
| guitar | F1t 10 ms | +0.067 [+0.027, +0.095] | +0.077 [+0.052, +0.102] | +0.120 [+0.004, +0.232] | +0.245 [+0.066, +0.441] |
| drums | p95t (ms) | −0.7 [−2.7, −0.1] | −0.1 [−0.5, +0.3] | −0.3 [−4.1, +2.8] | −1.9 [−4.8, +0.3] |
| drums | F1t 10 ms | −0.017 [−0.036, −0.003] | −0.006 [−0.015, +0.001] | −0.007 [−0.042, +0.018] | +0.006 [−0.002, +0.018] |

- **The leads E was tuned for hold on songs that neither Basic Pitch's training nor E's
  tuning saw.** Bass and piano against D2, and bass and guitar against A, are as large or
  larger on the test split. Only the piano's lead over the grid shrinks, into a tie.
- **Absolute timing moves with the songs.** From BabySlakh to the test split `split`'s p95t
  goes 8.5 → 8.1 ms on bass, 6.4 → 8.4 on piano, 16.3 → 19.4 on guitar, and 8.4 → 5.1 on
  drums; D2's piano goes 10.3 → 13.1. The drums gain most. The full band is a likely reason
  (BabySlakh's 16 kHz audio has nothing above 8 kHz, where most of a hi-hat's energy lies),
  but the songs differ too.

**Separated stems** (BS-RoFormer SW, tempo detected; identical items per instrument; rows
merged as above, here within 2 notes):

| part | variant | songs | notes | F1t 5 ms | F1t 10 ms | F1t 20 ms | F1t 50 ms | p95t (ms) | bias (ms) |
|---|---|---|---|---|---|---|---|---|---|
| drums | `split`, `split_bp_only`, E-pair mixed | 31 | 5,073 | 0.752 [0.688, 0.811] | 0.790 [0.739, 0.837] | 0.805 [0.757, 0.849] | 0.806 [0.757, 0.850] | 5.4 [3.2, 7.3] | +1.0 |
|  | E-att measured, D2 | 31 | 5,222 | 0.755 [0.694, 0.812] | 0.794 [0.744, 0.838] | 0.809 [0.760, 0.853] | 0.811 [0.763, 0.855] | 5.6 [3.4, 7.5] | +1.1 |
|  | A | 31 | 5,079 | 0.711 [0.625, 0.787] | 0.787 [0.734, 0.835] | 0.806 [0.757, 0.850] | 0.806 [0.758, 0.850] | 7.0 [4.3, 9.8] | +1.6 |
| bass | `split` | 31 | 3,527 | 0.545 [0.463, 0.616] | 0.728 [0.652, 0.787] | 0.803 [0.747, 0.847] | 0.813 [0.757, 0.858] | 10.7 [8.3, 13.1] | −3.9 |
|  | `split_bp_only` | 31 | 3,508 | 0.531 [0.453, 0.600] | 0.715 [0.639, 0.774] | 0.796 [0.741, 0.840] | 0.807 [0.752, 0.853] | 10.9 [8.5, 13.0] | −4.1 |
|  | E-pair mixed | 31 | 4,731 | 0.262 [0.199, 0.332] | 0.620 [0.547, 0.683] | 0.772 [0.713, 0.814] | 0.823 [0.770, 0.859] | 21.9 [19.0, 24.8] | −3.3 |
|  | E-att measured | 31 | 4,465 | 0.560 [0.488, 0.629] | 0.750 [0.689, 0.796] | 0.839 [0.792, 0.872] | 0.858 [0.814, 0.887] | 13.2 [10.6, 14.3] | −3.9 |
|  | D2 | 31 | 4,800 | 0.270 [0.235, 0.302] | 0.504 [0.448, 0.555] | 0.732 [0.673, 0.777] | 0.814 [0.757, 0.852] | 25.2 [22.4, 27.0] | −1.4 |
|  | A | 31 | 3,361 | 0.278 [0.144, 0.411] | 0.487 [0.362, 0.597] | 0.651 [0.597, 0.696] | 0.717 [0.667, 0.756] | 34.5 [26.5, 37.3] | −3.0 |
| guitar | `split`, `split_bp_only`, E-pair mixed, E-att measured | 29 | 5,906 | 0.329 [0.217, 0.442] | 0.539 [0.412, 0.655] | 0.637 [0.506, 0.739] | 0.671 [0.547, 0.769] | 21.5 [13.1, 25.6] | −2.3 |
|  | D2 | 29 | 6,003 | 0.314 [0.224, 0.390] | 0.495 [0.370, 0.603] | 0.627 [0.490, 0.735] | 0.665 [0.539, 0.764] | 21.8 [16.0, 25.1] | −1.2 |
|  | A | 29 | 3,912 | 0.119 [0.027, 0.245] | 0.348 [0.165, 0.542] | 0.493 [0.357, 0.631] | 0.567 [0.445, 0.675] | 37.0 [19.8, 41.9] | −3.3 |
| piano | `split`, `split_bp_only`, E-pair mixed, E-att measured | 28 | 3,444 | 0.371 [0.270, 0.480] | 0.709 [0.616, 0.795] | 0.807 [0.731, 0.868] | 0.816 [0.738, 0.876] | 11.1 [9.2, 12.6] | −4.4 |
|  | D2 | 28 | 3,503 | 0.392 [0.333, 0.456] | 0.664 [0.596, 0.732] | 0.801 [0.725, 0.861] | 0.811 [0.734, 0.871] | 13.0 [11.9, 13.7] | −3.7 |
|  | A | 28 | 2,827 | 0.464 [0.328, 0.595] | 0.701 [0.580, 0.816] | 0.757 [0.670, 0.842] | 0.773 [0.693, 0.847] | 14.3 [8.1, 17.8] | −3.3 |
| other | E-pair mixed, E-att measured | 30 | 6,432 | 0.083 [0.046, 0.124] | 0.207 [0.132, 0.278] | 0.312 [0.215, 0.413] | 0.372 [0.275, 0.469] | 38.8 [29.5, 42.0] | −1.3 |
|  | D2 | 30 | 6,402 | 0.107 [0.065, 0.152] | 0.220 [0.144, 0.301] | 0.315 [0.216, 0.415] | 0.371 [0.274, 0.470] | 37.6 [28.3, 41.1] | +0.4 |
|  | A | 30 | 4,888 | 0.215 [0.125, 0.313] | 0.244 [0.150, 0.347] | 0.293 [0.195, 0.387] | 0.352 [0.256, 0.446] | 38.2 [26.7, 42.7] | +3.6 |

**Ranks under the per-instrument rules, separated stems** (`slakhtest_sep_cba_rank_tight.txt`;
pooled the default way, the ranks on the tight keys are the same):

| part | eligible | leading group | out of it (leader − it) | `split` |
|---|---|---|---|---|
| drums | all | all six | none | in it |
| bass | `split`, `split_bp_only` | `split` alone: p95t tied with `split_bp_only` (−0.2 ms [−0.4, +0.3]), then F1t at 10 ms +0.013 [+0.008, +0.018] | E-pair mixed on p95t, −11.2 ms [−15.2, −7.2]; E-att measured −2.5 [−3.7, −0.4]; D2 −14.5 [−17.2, −10.9]; A −23.8 [−27.8, −14.9] | wins |
| guitar | all (no Tier A truth) | `split`, `split_bp_only`, E-pair mixed, E-att measured | A on p95t, −15.5 ms [−21.8, −2.2]; D2 on F1t at 10 ms, +0.044 [+0.015, +0.075] | in it |
| piano | all (no Tier A truth) | `split`, `split_bp_only`, E-pair mixed, E-att measured, A | D2 on p95t, −1.9 ms [−3.5, −0.6] | in it |
| other | none | A, D2, E-pair mixed, E-att measured (p95t 37.6 to 38.8 ms) | none | not charted |

- **End to end the winners hold too.** `split` is in the leading group of every part it
  charts, and on bass it wins outright, ahead of every other variant.
- **The 808 layer earns its place here.** On separated stems E's 808 events supply 524 of
  `split`'s 3,575 expert bass notes (15 %), and `split` − `split_bp_only` is +0.013
  [+0.006, +0.021] on F1t at 5 ms and +0.013 [+0.008, +0.018] at 10 ms, with recall and
  precision both up. On BabySlakh's separated stems the same comparison ties (+0.004
  [−0.000, +0.010]).
- **E-att measured's bass** is out on p95t here too (13.2 against 10.7 ms), though it has the
  best F1 at every tolerance. On BabySlakh's separated stems it sits at the edge of the
  interval: out by the default pooling (−10.3 ms [−17.5, −0.0]), in on identical items
  (−10.5 [−17.4, +0.2]).
- **Piano against the grid** ties again (A − `split`: p95t +3.2 ms [−3.0, +6.8], F1t at
  10 ms −0.008 [−0.097, +0.083]). On BabySlakh's separated stems A was out on F1t at 10 ms
  (−0.107 [−0.225, −0.005]).
- **Presence, the same in every profile.** On 6 of the 32 songs the separator leaves one
  part's stem empty, its notes going to other stems: the piano on 4 songs (Track01901, 01929,
  01955, 01977) and the guitar on 2 (Track01913, 01932). No profile charts that part, and
  the piano and guitar rows pool 28 and 29 songs (A misses one more guitar). The separated
  vocal stem has energy on 4 songs, so every profile charts vocals there (325 expert notes in
  `split`), though Slakh has no voice.
- **The gate's p99**, for the record: drums 10.7 to 11.3 ms, under 12; bass 24.4 (`split`),
  25.7 (`split_bp_only`), 29.8 to 47.7 for the rest; guitar 34.0 to 41.9; piano 19.7 to
  22.7; "other" 44.4 to 47.8.

**E's leads end to end**, `split` minus D2 and minus A, separated stems, identical items:
BabySlakh (20 songs) against the test split (32), both at 1447f2b.

| part | key | − D2, BabySlakh | − D2, test split | − A, BabySlakh | − A, test split |
|---|---|---|---|---|---|
| bass | p95t (ms) | −12.2 [−13.4, −7.2] | −14.5 [−17.2, −10.9] | −15.8 [−22.7, −5.2] | −23.8 [−27.8, −14.9] |
| bass | F1t 10 ms | +0.102 [+0.037, +0.174] | +0.224 [+0.152, +0.291] | +0.163 [−0.017, +0.390] | +0.241 [+0.150, +0.342] |
| piano | p95t (ms) | −0.9 [−2.8, +0.9] | −1.9 [−3.5, −0.6] | −4.1 [−7.7, +0.7] | −3.2 [−6.8, +3.0] |
| piano | F1t 10 ms | +0.057 [+0.026, +0.100] | +0.045 [+0.005, +0.085] | +0.107 [+0.005, +0.225] | +0.008 [−0.083, +0.097] |
| guitar | p95t (ms) | +2.0 [−1.8, +5.8] | −0.4 [−3.2, +2.4] | −1.0 [−8.1, +4.3] | −15.5 [−21.8, −2.2] |
| guitar | F1t 10 ms | +0.038 [+0.017, +0.066] | +0.044 [+0.014, +0.075] | +0.067 [−0.017, +0.172] | +0.191 [+0.032, +0.358] |
| drums | p95t (ms) | −0.9 [−7.3, −0.1] | −0.2 [−0.7, +0.1] | −0.7 [−4.1, +1.3] | −1.5 [−4.3, +0.6] |
| drums | F1t 10 ms | −0.014 [−0.035, +0.002] | −0.003 [−0.012, +0.004] | −0.009 [−0.039, +0.015] | +0.004 [−0.006, +0.018] |

- The bass and guitar leads are larger on the test split, and four are new beyond their
  intervals: the bass over A on F1t at 10 ms, the piano over D2 on p95t, and the guitar over A
  on both keys. The piano's lead over D2 on F1t at 10 ms holds (+0.057 → +0.045).
- The exception is again the piano against the grid: on the test split A ties on both keys,
  where on BabySlakh it was out on F1t at 10 ms.

### 6.10 RWC-P: recorded songs, separated stems, tempo detected (30 songs)

Ten profiles at 1447f2b on `tier_b_rwc_p_split@0.2.0` (section 2.4): separated stems, tempo
detected, expert tier. Vocals are scored on the F0-timed notes (`*_tight`: 1,150 of the 3,141
vocal onsets). Every other part is scored on DTW-aligned MIDI, which is loose (below), so only
20 and 50 ms mean much there. Every table: the RWC-P block of `SPLIT/tables.md`; raw output:
`shared/cache/split/scratch/rwcp_*.txt`.

**Vocals, on the F0-timed truth.** `split`, `split_bp_only` and `split_bp_fluxpair_mixed`
chart the same vocals (Basic Pitch notes timed by `bp_fluxpair`), so they share a row.

| variant (vocal events) | notes | F1t 5 ms | F1t 10 ms | F1t 20 ms | F1t 50 ms | p95 tight (ms) | bias (ms) |
|---|---|---|---|---|---|---|---|
| `split` (E-pair measured) | 4,688 | 0.110 [0.090, 0.130] | 0.195 [0.163, 0.227] | 0.318 [0.270, 0.365] | 0.435 [0.377, 0.485] | 34.2 [32.3, 36.3] | +7.9 |
| E-band measured | 4,657 | 0.125 [0.105, 0.148] | 0.215 [0.181, 0.251] | 0.327 [0.277, 0.373] | 0.437 [0.377, 0.490] | 33.2 [30.9, 35.9] | +10.2 |
| E-sub measured | 4,656 | 0.102 [0.083, 0.121] | 0.193 [0.161, 0.229] | 0.320 [0.273, 0.368] | 0.438 [0.381, 0.489] | 32.7 [29.0, 34.6] | +11.5 |
| D2 (Basic Pitch, measured) | 4,689 | 0.089 [0.071, 0.110] | 0.171 [0.142, 0.201] | 0.302 [0.258, 0.347] | 0.428 [0.372, 0.479] | 30.9 [28.8, 32.6] | +12.6 |
| D1 (Basic Pitch, timed) | 3,182 | 0.064 [0.048, 0.081] | 0.132 [0.109, 0.154] | 0.244 [0.210, 0.279] | 0.363 [0.314, 0.406] | 30.9 [28.6, 33.8] | +13.7 |
| A (grid) | 3,177 | 0.067 [0.054, 0.082] | 0.127 [0.104, 0.152] | 0.229 [0.196, 0.259] | 0.359 [0.310, 0.399] | 33.0 [30.3, 34.8] | +13.7 |
| E-pair timed | 3,097 | 0.080 [0.061, 0.100] | 0.147 [0.117, 0.177] | 0.239 [0.198, 0.278] | 0.349 [0.298, 0.395] | 36.6 [33.6, 39.4] | +8.6 |
| B measured (SuperFlux, no pitch) | 1,265 | 0.138 [0.109, 0.167] | 0.261 [0.229, 0.291] | 0.408 [0.372, 0.440] | 0.562 [0.531, 0.594] | 35.8 [32.8, 37.8] | −8.4 |

- **Rule 2 read on this truth picks E-band measured.**
  - On tight p95, D1 leads (30.9 ms), tied with D2, A, E-band and E-sub.
  - The shipped E-pair vocals are out by 3.3 ms [0.6, 5.4], and E-pair timed and B are out
    too.
  - In the tied group E-band leads on F1t at 10 ms, beyond every interval: +0.044 [+0.028,
    +0.059] over D2, +0.022 [+0.008, +0.035] over E-sub, and +0.083 and +0.088 over D1
    and A.
  - Against `split`'s vocals alone, E-band ties on p95 (−1.0 ms [−3.0, +1.2]) and leads on
    F1t at 10 ms (+0.020 [+0.005, +0.037]). On F1 at 20 and 50 ms against all vocal truth
    the two tie (+0.006 [−0.004, +0.018] and −0.001 [−0.006, +0.005]).
  - The lead is not E-band's later bias. Each variant's kept expert vocal charts were shifted
    by minus its own pooled tight bias (`splitmetrics.corrupt_shift`) and rescored (output:
    `shared/cache/split/scratch/rwcp_vocal_bias_check.txt`). E-band − `split` on F1t at
    10 ms then grows to +0.042 [+0.024, +0.059], and E-sub (+0.043 [+0.030, +0.057]) and D2
    (+0.025 [+0.013, +0.037]) lead too. So the shipped E-pair vocals scatter the most, and
    their smaller bias (+7.9 ms) is what keeps them level as recorded. A likely cause: the
    pairing pulls notes toward SuperFlux's onsets, which on a voice fire on the consonant (B's
    bias is −8.4 ms).
- **Why this is a departure from the rule.** Rule 2 ranks on truth known to 3 ms. The F0 is
  sampled every 10 ms, so a voicing onset is known to about ±5 ms, and the leads above are of
  that size. The F0 also marks where voicing starts. A detector that fires on the consonant
  before it, as SuperFlux does, shows a negative bias (B −8.4 ms). Only notes that follow
  silence are paired (37 %), so legato notes are not in this truth. The coordinator should
  decide whether this ranking counts.
- **No gate, but the p99 for the record** (BENCHMARK.md gates on Tier A only, which has no
  vocals): 36.6 to 41.0 ms on every variant at expert, three times the 12 ms gate.
- **Vocals are the hardest part measured here.** At expert the best F1 at 50 ms against all
  vocal truth is 0.589, and Basic Pitch charts about 1.5 notes for every truth note.
  SuperFlux's onsets (B) have the best tight F1 at every tolerance with a quarter of the
  notes, but no pitch, so no lanes.

**Other parts, against the MIDI.**

- **The MIDI's offset is per song, and two independent references see it** (`rwc_offsets.py`,
  28 songs with drums):
  - the median of ADTOF's drum errors against the MIDI runs from −39 to +35 ms per song;
  - the median of AIST's F0 voicing onsets against the MIDI vocal note-ons moves with it
    (Pearson r 0.67, Spearman ρ 0.54);
  - around its own song's median, ADTOF agrees with the MIDI to p50 2.2 ms and p95 15.3 ms.
  So the MIDI is late or early by a constant per song, plus scatter. Timing at 5 and 10 ms
  against it measures the alignment, not the chart.
- **At 50 ms, measured time beats the grid on drums and bass** (F1, separated, tempo
  detected; `split` against the best variant, paired 95 % intervals):

| part | `split` (time basis) | best at 50 ms | F1 at 50 ms: best − `split` | F1 at 20 ms |
|---|---|---|---|---|
| drums | 0.841 (grid) | measured drums (D2, E-band, E-sub, B) 0.868 | +0.027 [+0.009, +0.049] | 0.582 against 0.568 |
| bass | 0.589 (grid, with the 808 layer) | E-pair mixed (measured) 0.697 | +0.109 [+0.071, +0.148] | 0.338 against 0.278 |
| guitar | 0.570 (measured) | tied: E-pair mixed, `split`, E-sub | +0.000 | tied |
| piano | 0.767 (measured) | tied: E-sub, `split`, E-pair, E-band | +0.008 [−0.001, +0.020] | tied |

  - The grid bass charts 2,936 notes and the measured ones about 4,600, against 4,161 truth
    notes: `split` keeps the bass's on-grid events only. It trades recall for precision, as
    on Slakh, where its recall at 50 ms was 0.365 below E-pair's (section 7.4). On Slakh the
    trade won F1 at 10 ms; here, against the MIDI, it loses F1 at 20 and 50 ms.
  - On guitar, piano and vocals `split` is already measured, and it ties the leaders.
  - The 808 layer supplies 353 of `split`'s 2,996 expert bass notes on RWC-P (12 %), but adds
    only 7 onsets (2,936 against `split_bp_only`'s 2,929): it mostly retimes notes, as on the
    Slakh test split (section 6.9). F1 at 50 ms 0.589 against 0.580.
- **These numbers cannot rank** drums, bass, guitar or piano under rule 2, whose truth must be
  known to 3 ms. They are a caution for recorded music: the grid-only drums and bass of
  `split` lose notes that measured time keeps. The measured bass that leads here (E-pair)
  fails the Tier A gate (section 7.3).
- **Tempo.** Beat This! trained on RWC pop, so the grid variants' tempo is in-sample here,
  which flatters the grid if anything.

### 6.11 `split` at split_v1 0.7.0: long notes continue through the kicks inside them (absorb)

Since 9009eb7 (track C, docs/tracks/C.md "Taps inside a long note"), `split` is split_v1 0.7.0.
In every drums tier an 808 holds through the kicks inside it, and those kicks go. From normal up
the other pieces stay inside the hold on their own lanes. In easy every part's holds absorb, but
since heuristic_v1 1.3.1 that touches drum holds only. At the coordinator's request `split`
alone was rerun at de07f9c on the five sets of 6.9 and 6.10, in the work directories of its
1447f2b runs: every stage before the lattice was cached, and each run took 4 to 6.5 minutes.
It is set against its 1447f2b rows (split_v1 0.6.1), and the other profiles keep theirs.

- **Hold numbers are on one metrics code.** At de07f9c, chartmetrics takes the minimum hold
  per tier (easy 1.5 beats; 2 at 1447f2b) and reports `hold_lane_overlap`. So the 1447f2b
  charts were rescored at de07f9c (copies; the result files are untouched).
- Every table: the block "`split` at split_v1 0.7.0" of `SPLIT/tables.md`; raw output:
  `shared/cache/split/scratch/absorb/`.

**Only the drums change.** Bass, guitar, piano and vocals score the same in every tier and on
every set, to the last digit. Drums, the 0.6.1 value and the paired difference 0.7.0 − 0.6.1
with its 95 % interval over songs, expert (RWC-P on its MIDI at 50 ms):

| set | notes | F1t 10 ms | recall t 10 ms | p95t (ms) |
|---|---|---|---|---|
| test split, true | 5,084 → 5,065 | 0.795, −0.000 [−0.002, +0.001] | 0.710, −0.001 [−0.003, +0.000] | 5.1, +0.0 [−0.0, +0.0] |
| test split, separated | 5,073 → 5,053 | 0.790, −0.000 [−0.002, +0.002] | 0.705, −0.001 [−0.003, +0.000] | 5.4, −0.0 [−0.2, +0.0] |
| BabySlakh, true | 2,673 → 2,585 | 0.708, −0.004 [−0.015, +0.008] | 0.586, −0.011 [−0.021, −0.003] | 8.4, −0.0 [−0.0, +0.4] |
| BabySlakh, separated | 2,652 → 2,564 | 0.703, −0.004 [−0.014, +0.007] | 0.580, −0.011 [−0.020, −0.004] | 7.9, +0.0 [−0.0, +0.2] |
| RWC-P (F1 and recall at 50 ms) | 4,572 → 4,526 | 0.841, −0.003 [−0.006, −0.000] | 0.767, −0.006 [−0.011, −0.002] | |

- **Expert: a tie on the ranking keys** on all four Slakh sets. The kicks inside the 808s go,
  so recall falls where there are many.
  - On BabySlakh they are 3.3 % of the expert drum notes, and recall falls by 0.011, beyond the
    interval, as track C measured (its 0.703 → 0.699 is the separated row here).
  - On the test split they are 0.4 % of the notes, and recall falls by 0.001.
  - F1t at 10 ms and p95t tie everywhere.
- **Easy loses beyond the interval on every set.** F1t at 10 ms falls −0.003 and −0.005 on
  the test split, and −0.013 and −0.011 on BabySlakh (true and separated); F1 at 50 ms falls
  −0.005 on RWC-P.
- **Normal and hard lose less.** Normal falls −0.006 and −0.005 on BabySlakh. On RWC-P every
  tier falls 0.002 to 0.005 at 50 ms. The rules do not rank these tiers.

**The ranks hold** (rule 2, tight keys, expert, 0.7.0 in place of 0.6.1, identical items). On
all four Slakh sets every leading group has the same members as at 1447f2b, and so does every
RWC-P rank.
- `split`'s drums stay in the leading group everywhere. The closest margin is BabySlakh's
  separated stems, where A leads `split` on F1t at 10 ms by +0.013 [−0.013, +0.044]; it was
  +0.009 [−0.015, +0.039] at 0.6.1.
- Bass is untouched: `split` still wins it outright on the test split's separated stems
  (+0.013 [+0.008, +0.018] over `split_bp_only` on F1t at 10 ms).
- On RWC-P, the measured drums now lead `split`'s at 50 ms by +0.031 [+0.012, +0.052], up
  from +0.027.
- **Rule 1 holds too.** I reran `split` on Tier A (`tier_a` with every variant,
  `tier_a_struct` and `tier_a_808`, from cached work), against its last Tier A run (0c00ab9,
  0.6.1 without the 808 layer). Drums p99 on tight truth:
  - expert 2.34, 2.65 and 3.53 ms, unchanged;
  - easy 5.22, 4.47 → 4.49 and 3.67 ms.
- Bass passes as well: expert 10.07, 8.34 and 1.72 ms. Absorb does not touch it (above). Its
  change since 0c00ab9 came before 1447f2b, with the 808 layer, which also gives the 808 set a
  bass chart. The whole-song gates are unchanged.

**Drums holds** (holds against the bass part's sustained notes, where the kicks' 808s are; as
in 6.8, hold precision here equals the bench key), 0.6.1 rescored → 0.7.0, expert:

| set | holds | hold precision 50 ms | hold recall 50 ms | overlap | lane overlap |
|---|---|---|---|---|---|
| test split, true | 85 → 637 | 0.976 → 0.976 | 0.057 → 0.799 | 0 → 0.863 | 0 |
| test split, separated | 91 → 618 | 0.945 → 0.943 | 0.058 → 0.747 | 0 → 0.850 | 0 |
| BabySlakh, true | 102 → 374 | 0.990 → 0.971 | 0.115 → 0.642 | 0 → 0.647 | 0 |
| BabySlakh, separated | 96 → 393 | 0.948 → 0.949 | 0.106 → 0.683 | 0 → 0.690 | 0 |
| RWC-P, separated | 74 → 293 | 0.689 → 0.485 | 0.088 → 0.412 | 0 → 0.720 | 0 |

- **Absorb does what it was made for.**
  - From normal up the drums chart holds 2.4 to 9.6 times as many 808s (expert: 3.7 to 7.5
    times).
  - The 0.6.1 holds stay in expert (all of them on Slakh, 73 of 74 on RWC-P). The new ones are
    the longer holds that a note inside used to block: median 1.25 to 1.5 beats, against 1.
  - In expert, hold recall at 50 ms goes from 0.06 to 0.12 up to 0.64 to 0.80 on Slakh. This
    matches track C's 0.106 → 0.683 on BabySlakh's separated stems.
  - `hold_lane_overlap` is 0 in every tier and set: no tap ever sits on a hold's own lane.
  - Most holds from normal up now have another piece starting inside them on its own lane
    ("overlap" 0.54 to 0.86).
- **Easy changes less**: 127 → 150 holds on the test split's true stems, recall at 50 ms
  0.223 → 0.280. Easy already replaced its inner taps before.
- **Hold precision holds on Slakh**: 0.94 to 0.99 in every tier at 0.7.0. It moves by −0.035
  to +0.098; the extremes are in normal, where 0.6.1 had 15 to 49 holds.
- **On RWC-P it falls**: 0.689 → 0.485 in expert, 0.616 → 0.493 in hard and 0.560 → 0.486 in
  easy. Normal rises, 0.222 → 0.493, but from 9 holds.
  - So on recorded songs only about half of the expert holds match a sustained bass note of
    the MIDI at 50 ms. A match needs the start within 50 ms and the end within 100 ms or 20 %.
  - RWC-P's truth is DTW-aligned MIDI with note-off ends, and it cannot rank. But it is the
    only recorded set, so the longer holds are the thing to check by ear on recorded songs.
- Full tables, every tier: the tables.md block.

## 7. Winner

### 7.1 The rule, and how it is read here

bench/BENCHMARK.md: a variant must pass every Tier A gate; rank on Tier B and C by
`timing_p95_ms`, then `f1_10ms`, then cost, then licence class; a lead counts only beyond the
bootstrap 95 % interval over songs, otherwise keep the simpler or more permissive variant.
`split_bench.py rank` applies this per instrument: the best variant on a key wins if it clears
every other; those it does not clear go on to the next key with it. Every rank below was run
twice: on these keys against all truth, and on their tight versions (`timing_p95_ms_tight`,
`f1_tight_10ms`: aligned stems only, truth known to 3 ms), which the proposed rule uses. The
winning profiles are the same under both; where a leading group differs, it is said (outputs:
`shared/cache/split/scratch/rank_*.txt`).

1. **Two readings of the gate.** As written, the gate pools every event of a profile: only
   the `bp_fluxpair` events pass (10.50 and 10.63 ms, section 6.1), so the eligible profiles
   are the E-pair ones, whatever their selection (section 7.2). Per instrument, as proposed in
   section 5, a variant is eligible for an instrument when that instrument's expert chart
   passes on both Tier A sets (section 7.3). Which one applies is decision 2 of section 9.
2. **Guitar and piano have no Tier A truth**, so no per-instrument gate: every variant is
   eligible for them.
   Vocals had no truth when this was written. Since then RWC-P gives them F0-timed truth,
   known to about 5 ms rather than 3 (section 6.10).
3. **Ranking set**: `tier_b_slakh_split` (BENCHMARK.md lists Slakh under Tier B) with the tempo
   detected, as in use: true stems (20 songs, the events and selection alone) and separated
   stems (end to end, section 6.5). Oracle tempo flatters the grid (section 6.4) and does not
   rank. Section 7.6 checks the result on `tier_b_slakh_test_split`, songs Basic Pitch did not
   train on (section 6.9).
4. **Cost and licence do not separate the variants.** Every Basic Pitch variant costs 26.6 to
   35.1 s per audio minute on true stems (the same variant measured 31.0 and 35.1 in two runs),
   SuperFlux ones 24.3 to 31.3, all about 820 to 870 MB; after separation (376 to 745 s per
   minute) the differences vanish. Every variant is `unverified` through the shared backends.
   So a tie on both keys goes to the simpler variant.
5. **A pitched chart needs pitch for its lanes.** SuperFlux variants (B) put every note in one
   lane. They are ranked like the others, and named where they would win, but not chosen for a
   pitched instrument (section 4.2; decision for the human).

### 7.2 As written: `split_bp_fluxpair_mixed`

Only the E-pair events pass the pooled gate, so the choice is among their selections. Per
instrument, true stems, tempo detected, 20 songs, E-pair timed − E-pair measured:

| instrument | timing_p95_ms | f1_10ms | decided |
|---|---|---|---|
| drums | **−1.31 [−2.80, −0.03]** (7.18 against 8.49) | −0.022 | timed, on timing |
| bass | +4.05 [−6.32, +11.85] | −0.043 [−0.121, +0.021] | tie |
| guitar | +18.19 [−1.45, +22.74] | −0.086 [−0.211, +0.041] | tie |
| piano | −0.55 [−1.07, +0.16] | **−0.151 [−0.227, −0.079]** (0.766 against 0.917) | measured, on F1 |
| other | +0.22 [−0.72, +2.08] | −0.005 [−0.025, +0.016] | tie |

Neither selection wins every instrument: off-grid drum events (flams, ghost notes, fills
between the detected grid's positions) are timed worse than on-grid ones, while the piano
loses a quarter of its notes on the grid (R 50 0.66 against 0.91). `split_v1` 0.2.1 lets `off_grid`
name instruments, and `split_bp_fluxpair_mixed` takes off-grid events for every part but the
drums. Its charts are E-pair measured's on every pitched part (identical numbers) and E-pair
timed's on the drums (2,590 notes against 2,592: the selector's notes-per-second targets use
the span of all eligible events, which the pitched parts' off-grid events stretch slightly).
`rank` over the three puts it in the leading group on every instrument, the only one of them
that is (on the tight keys too, where E-pair timed also drops out on bass: F1t at 10 ms 0.725
against 0.785, +0.060 [+0.000, +0.137]): **under BENCHMARK.md as written, the winner is `split_bp_fluxpair_mixed`**. The ties
on bass, guitar and "other" go to the measured selection, which keeps one setting for every
pitched part and recalls more of each part (R 50 0.96 against 0.62 on bass, 0.74 against
0.45 on guitar); the rule itself does not decide them.

Against the ineligible variants, `split_bp_fluxpair_mixed` − D2 and − A (true stems, tempo
detected, 20 songs; bold: beyond the interval on the primary key):

| instrument | − D2: timing_p95_ms | − D2: f1_10ms | − A: timing_p95_ms | − A: f1_10ms |
|---|---|---|---|---|
| drums | **−1.37 [−2.74, −0.04]** | −0.020 [−0.046, −0.002] | −0.90 [−3.98, +2.97] | −0.006 [−0.036, +0.019] |
| bass | −2.39 [−6.02, +0.63] | +0.047 [+0.005, +0.090] | **−10.61 [−17.50, −5.89]** | +0.165 [+0.032, +0.315] |
| guitar | −4.48 [−7.90, +11.21] | +0.012 [−0.023, +0.057] | −13.09 [−18.69, +5.96] | +0.147 [+0.053, +0.232] |
| piano | **−3.93 [−4.92, −2.64]** | +0.068 [+0.036, +0.102] | **−8.75 [−11.51, −5.05]** | +0.177 [+0.097, +0.282] |
| other | −0.10 [−4.03, +2.02] | +0.015 [−0.010, +0.038] | −1.16 [−8.16, +2.07] | +0.023 [−0.016, +0.061] |

It is ahead of or tied with both on every instrument and key but one: drums F1 at 10 ms,
0.020 below D2's (the off-grid drum notes it leaves out).

### 7.3 Per instrument: `split_bp_attack_mixed`, without "other"

Eligibility by the per-instrument gate (expert chart, both Tier A sets, sections 6.1 and 6.3),
and the leaders on Slakh (true stems, tempo detected, 20 songs; `rank` over the 11 variants
of section 6.4 plus the two mixed profiles; full output in
`shared/cache/split/scratch/rank_detected13.txt` and `rank_detected_pitched.txt`):

| instrument | eligible | leader on timing_p95_ms, then f1_10ms | among eligible variants with pitch |
|---|---|---|---|
| drums | all | tie: every on-grid drum selection (A, B, D1, E timed, both mixed; p95 7.1 to 8.0 ms); the off-grid ones are behind on p95 by 1.4 ms, beyond the interval | tie; both mixed profiles in it |
| bass | B, B timed (no pitch), E-att timed, E-att mixed | E-att measured (not eligible: 14.29 and 19.63 ms) | **E-att timed = E-att mixed**: p95 tied with B timed (24.9 against 24.6 ms), F1 at 10 ms 0.722 against 0.451 (+0.271 [+0.187, +0.370]) |
| guitar | all (no Tier A truth) | tie among eight Basic Pitch variants, both mixed included | tie |
| piano | all (no Tier A truth) | B timed on p95 (4.4 ms), then B measured on F1 (0.763): no pitch, no lanes | tie: E-pair and E-att measured and mixed (p95 6.3 to 6.4 ms, F1 0.917) |
| other | none | B timed and B measured (no pitch; fail Tier A) | none |
| vocals | no truth | | |

`split_bp_attack_mixed` takes, from one events backend (`bp_attack`: the bass at its attack
starts, every other stem by `bp_fluxpair`), on-grid events for drums and bass and off-grid
events too for the other parts: its bass is E-att timed's and its guitar, piano and other are
E-att measured's (equal to E-pair measured's to a few notes), as the numbers confirm. It leads
the bass among eligible variants and is in the leading group on drums, guitar and piano; no
other profile is (E-att timed drops out on piano, F1 0.767 against 0.917; the E-pair and
E-att measured basses are not eligible). Under the per-instrument gate it is the winning
profile, for drums, bass, guitar and piano. On the tight keys the picture is the same, and
sharper on bass: E-att timed and mixed tie with E-att measured at the top of all 13 variants
(p95t 8.5 ms against 15.4 to 27.5 for every other variant with pitch, beyond the intervals
against A, D1, D2 and E-band), and D2 drops out of the guitar's leading group.

"Other" has no eligible variant at expert. At easy only the grid charts pass (A, B, C: 0.33
to 0.35 ms); the composed profiles chart "other" on measured time, where easy fails too (26.4
and 26.9 ms; the `_timed` selections 17.6 and 18.4). Under the per-instrument gate "other"
is left out (`instruments` without `other`); an easy "other" chart from the grid would need a
time basis per instrument, which `split_v1` does not have. Whether to chart it anyway is the
human's call (section 9).

Run on Tier A, the two composed profiles get their components' numbers on every instrument
(E-pair mixed: drums 2.60, bass 9.64 and 21.66 ms; E-att mixed: drums 2.60, bass 11.44 and
8.01 ms; table of section 6.3), and their events' whole-song verdicts: `gates_passed` true
for `split_bp_fluxpair_mixed` on both sets, false for `split_bp_attack_mixed`. Since 0.5.0
a split profile's whole-song charts and verdict are the default's (section 4.3).

The two winners differ only in the bass: E-pair measured's (eligible as written; fails
`tier_a_struct` at 21.66 ms; F1 at 10 ms 0.646, R 50 0.96) or E-att timed's (passes both
sets; F1 at 10 ms 0.722, F1 at 5 ms 0.619 against 0.461, R 50 0.74; p95 tied, +1.9
[−14.4, +8.5] ms). On user song 1 the on-grid bass keeps 51 expert notes of the 184 that the
measured selections chart: the 808 sits about 26 ms behind the kick at its attack start,
off the 150 BPM grid (section 9).

### 7.4 End to end: the same answer, with two small exceptions

The ranks of 7.2 and 7.3 on the 13 separated songs (outputs `rank_sep_*.txt`):

- **As written**: `split_bp_fluxpair_mixed` is in the leading group of every instrument among
  the E-pair selections on BENCHMARK's keys. On the tight keys "other" goes to E-pair timed
  (the on-grid "other", F1t at 10 ms): the one place where the composed profile drops out.
- **Per instrument**: E-att timed and mixed lead the eligible bass variants (F1 at 10 ms
  0.477 against B timed's 0.217, +0.259 [+0.147, +0.336]; p95 tied; B timed joins them on the
  tight keys). Drums and piano as on true stems. On guitar `split_bp_attack_mixed` misses the
  leading group (E-pair measured, D2, E-pair mixed) by 0.002 F1 at 10 ms [+0.000, +0.004]: its
  guitar events are E-pair's, and its charts differ by 7 notes of 2,360 because `split_v1`
  sets every instrument's density over the span of all eligible events, which the bass's
  events move slightly. The rule counts the lead; no player would hear it. On the tight keys it
  is back in the group.

`split_bp_fluxpair_mixed` against D2 and A, separated, 13 songs (bold: beyond the interval on
the primary key):

| instrument | − D2: timing_p95_ms | − D2: f1_10ms | − A: timing_p95_ms | − A: f1_10ms |
|---|---|---|---|---|
| drums | **−1.18 [−7.89, −0.19]** | −0.005 [−0.029, +0.013] | +0.71 [−3.05, +2.48] | −0.018 [−0.053, +0.010] |
| bass | **−5.17 [−6.65, −1.65]** | −0.010 [−0.067, +0.039] | **−10.52 [−16.56, −4.66]** | +0.065 [−0.061, +0.195] |
| guitar | −0.86 [−2.66, +0.66] | +0.015 [−0.013, +0.052] | −5.44 [−13.43, +3.43] | +0.187 [+0.097, +0.274] |
| piano | −0.80 [−3.31, +1.21] | +0.057 [+0.020, +0.115] | −3.51 [−8.19, +2.20] | +0.062 [−0.047, +0.215] |
| other | +1.41 [−2.11, +4.23] | −0.021 [−0.052, +0.013] | −0.18 [−7.48, +4.05] | −0.011 [−0.058, +0.036] |

The two composed profiles' basses, separated (E-att mixed − E-pair mixed): timing p95 +3.5
[−4.9, +7.0] ms and F1 at 10 ms +0.071 [−0.009, +0.157], so tied on both keys; F1 at 5 ms
+0.122 [+0.031, +0.202], tight p95 −6.4 [−10.2, −2.7] ms, recall at 50 ms −0.365 [−0.459,
−0.271]. E-att's bass is the more precise, E-pair's the more complete.

On all 20 separated songs (0.3.0, section 6.6), E-att mixed's bass lead on F1 at 10 ms is
beyond the interval: +0.080 [+0.022, +0.160], with p95 still tied. So BENCHMARK.md's keys pick
E-att mixed for bass end to end as well. The guitar exception stays (−0.002 [−0.003, −0.000]).

### 7.5 What to ship, and what shipped

**Shipped as `profiles/split.yaml`.** The coordinator gated split charts per instrument
(d9a6710, BENCHMARK.md decision rule 1) and ruled that guitar, piano and vocals ship ungated,
with results that say so. So the second option below shipped: `split_bp_attack_mixed` without
"other", as `--profile split`. Since 0.5.0 its whole-song charts are the default's (section
4.3), and since 0.6.0 its drums' easy tier is the default's easy target (section 4.2).
Section 6.7 has its numbers. What follows is the recommendation as written before the
ruling.

- **By BENCHMARK.md as it then stood: `split_bp_fluxpair_mixed`.** It is the only eligible
  profile family's best selection, on true and separated stems, and ahead of D2 and A on the
  bass and piano timing that the E backends were built for.
- **If split charts are gated per instrument (decision 2): `split_bp_attack_mixed`, without
  "other"** (`instruments: [drums, bass, guitar, piano, vocals]`). Its bass is the only
  pitched bass that passes Tier A on both sets, and it leads the eligible bass variants on
  true and separated stems.
- **My recommendation is the second**, because a split chart is judged at its own notes'
  times, and under the pooled gate one instrument's precise events carry another's imprecise
  chart through (E-pair's bass fails `tier_a_struct` at 21.66 ms). Two cautions before it
  becomes a default: its bass is sparse where the bass sits off the grid (user song 1's 808s: 51
  expert notes against 184, so it holds 23 of the 144 808s the default holds in easy, section
  6.6; section 9, decision 4, has the two overlays to compare by ear),
  and E's defaults were tuned on these same songs' true stems (section 6.3), so its leads on
  true stems are optimistic; the separated stems were not used for tuning.
- **Vocals** are charted by both profiles from the vocal stem (Basic Pitch notes timed by
  `bp_fluxpair`), with no truth anywhere: ship them as untested or hold them back (decision
  6). Since then RWC-P measures them (section 6.10): E-band's timing leads these vocals on F1t
  at 10 ms, +0.020 [+0.005, +0.037], with p95 tied, on F0 truth known to about 5 ms
  (decision 8).

### 7.6 Do the winners hold? Out of training, and on recorded songs

The winners of 7.3 to 7.5 were picked on BabySlakh, which Basic Pitch trained on, with E's
defaults tuned on its true stems. Section 6.9 reran the deciding profiles on the Slakh test
split, outside both, and on BabySlakh at the same commit; section 6.10 ran ten profiles on
RWC-P's recorded songs. Per part, under the per-instrument rules (tight keys, expert):

| part | `split` charts it with | BabySlakh, true / separated | Slakh test split, true / separated | RWC-P, separated |
|---|---|---|---|---|
| drums | ADTOF's on-grid events, at their measured times | in the leading group / in it | in it (all six tie) / in it (all six tie) | cannot rank (MIDI truth); at 50 ms measured drums lead, +0.027 [+0.009, +0.049] |
| bass | Basic Pitch notes at the bass stem's attack starts, on the grid, plus E's 808 notes | first of the eligible, tied with `split_bp_only` / the same | the same / wins outright | cannot rank; at 50 ms E-pair mixed (not eligible) leads, +0.109 [+0.071, +0.148] |
| guitar | Basic Pitch notes at the stem's SuperFlux onsets (E-pair), off the grid too | in it / in it | in it / in it | cannot rank; tied at 50 ms |
| piano | the same | in it / in it | in it, A tied / in it, A tied | cannot rank; tied at 50 ms |
| vocals | the same | Slakh has no voice | Slakh has no voice | on F0 truth known to about 5 ms, rule 2 picks E-band; `split` is out on p95t, 3.3 ms [0.6, 5.4] behind D1, and E-band leads it on F1t at 10 ms, +0.020 [+0.005, +0.037] (decision 8) |
| other | not charted | no eligible variant | no eligible variant (p99 42.7 to 47.8 ms) | no eligible variant |

**The winners do not change.** On both Slakh sets, true and separated, `split` is in the
leading group of every part it charts and first among the eligible basses. On the test split's
separated stems its bass beats every other variant, `split_bp_only` included (the 808 layer,
+0.013 [+0.008, +0.018] on F1t at 10 ms). E's leads over Basic Pitch on measured time (D2)
and over the grid (A) were what tuning on BabySlakh could have inflated. Every one that was
beyond its interval there holds on songs that neither Basic Pitch's training nor the tuning
saw, most of them larger; the exception is the piano's over the grid, below.

What moved, and what to watch:
- **Piano against the grid.** On the test split A ties with `split` on piano, true and
  separated; on BabySlakh it was out. A does not lead, so nothing changes. `split`'s piano
  still beats D2 on both sets.
- **Off-grid drums** tie on the test split, where on BabySlakh they trail by 0.7 to 0.9 ms.
  The shipped on-grid drums stay.
- **E-att measured's bass** (not eligible) drops out of the leading group on the test split,
  on p95t.
- **Vocals** now have truth, and it prefers E-band's timing to the shipped one: decision 8.
- **Absorb** (split_v1 0.7.0, section 6.11) changes only the drums, and no rank. Every
  leading group keeps its members on every set, and the Tier A gate still passes.
- **Recorded music.** On RWC-P at 50 ms, `split`'s grid drums and bass lose notes that
  measured time keeps (section 6.10). The MIDI cannot rank, but it is the only signal from
  recorded songs here, and it points away from the grid, for the bass above all.

## 8. Cost

CPU only (16 threads, torch at 6), from the result files and stage records.

| what | seconds per audio minute | peak RSS | note |
|---|---|---|---|
| separation, BS-RoFormer SW (track S's `bs_roformer_sw`) | 376 (user song 1) to 745 (Slakh excerpts, other heavy jobs running) | about 2.4 GB | under the heavy lock, one song at a time; every separating profile pays it already |
| ADTOF on the mix | 2.8 | | modular_drums_guard's |
| Basic Pitch on the pitched stems | 10.3 (4 stems with energy) | 461 MB (child process) | about 2.2 s per stem-minute |
| SuperFlux onsets on the pitched stems (B) | under 1 | | |
| E timing backends, detection alone (2 Slakh songs, 5 true pitched stems, one backend per process) | subframe 6.7, noteband 4.9, fluxpair 9.9, attack 10.0 (Basic Pitch alone 5.9, SuperFlux alone 3.6) | 266 MB; 267 MB; 710 MB; 710 MB (SuperFlux's) | measured by the timing subagent |
| E variants, whole bench on true stems | 25.5 to 32.0 (all 15 profiles) | 818 to 867 MB | the same as A to D within noise |
| composed profiles (section 7), whole bench on true stems, tempo detected | 41.3 (`split_bp_fluxpair_mixed`), 38.2 (`split_bp_attack_mixed`) | 833, 831 MB | run beside two other jobs; E-pair measured in the same conditions: 40.9 |
| any variant end to end on separated Slakh (13 songs, tempo detected) | 781 to 790 | 813 to 845 MB (bench); separation about 2.4 GB | separation's recorded compute added; it ran beside other jobs |
| composed profiles at 0.3.0 (holds, the default's lattice), true stems / separated (20 songs) | 37.9 and 35.7 / 691.6 and 691.1 | 827 to 830 MB | holds and the 808 lengths add nothing measurable (0.2.1 on true stems: 41.3, 38.2) |
| `split` at 0.6.1 (the shipped profile), true stems / separated (20 songs) | 34.8 / 691.6 | 826, 823 MB | the split-only layer and the drums' targets add nothing measurable (E-att mixed 0.3.0: 35.7 / 691.1) |
| `split` at 1447f2b (= `split_bass808`), true stems / separated (20 songs) | 38.4 / 696.0 | 1,093 MB | track E's 808 layer adds about 270 MB of peak memory |
| six profiles on the Slakh test split (32 songs at 44.1 kHz), true stems | 30.0 to 36.7 | 823 to 865 MB; `split` 1,102 MB | D2 and A cheapest (30.6, 30.0) |
| the same, separated | 417.6 to 421.6 | 818 to 837 MB; `split`, whose run separated, 2,661 MB | separation's recorded compute added; the separation itself took 3.7 hours for 32 audio minutes |
| ten profiles on RWC-P (30 songs of 45 s), separated | 473.6 to 479.4 | 664 to 691 MB; `split`, whose run separated, 2,468 MB | separation's recorded compute added |
| `split` at de07f9c (split_v1 0.7.0) on those five sets, from their cached work (section 6.11) | 30.2 to 692.8, as before | 943 to 1,101 MB | 4 to 6.5 minutes of wall time per run; every stage before the lattice cached |
| lattice (snapping, merging, per-band drum timing) | 7.1 | | |
| `heuristic_v1` + `split_v1` | 1.7 | | |
| A, C, D1, D2 on true stems (Slakh, `--oracle tempo,stems`) | 32 to 35 | 823 to 829 MB | the variants share their detectors; the spread is noise |
| B on true stems | 24.3 | 818 MB | |
| any variant, Tier A, full pipeline | about 455 | 710 to 760 MB | separation reused, its recorded compute time added |

So the events, lattice and selectors of a split chart set cost about 22 s per audio minute
after separation for A, C, D1, D2 (B: about 12 s), and separation is about 95 % of the
total. Licence class:
`unverified` for every variant, from the shared backends (BS-RoFormer SW weights, Beat This!,
ADTOF); Basic Pitch (Apache 2.0), SuperFlux onsets and `split_v1` are permissive.

## 9. Open questions and decisions for the human

Decisions (the research report's "Five decisions belong to the human" has the detail):

1. **The contract change.** Landed on main (d9a6710); `split_v1` writes both since 0.4.0.
   `instrument` and `lanes` on a chart, the I9 checks that go with
   them, the split-chart keys and decision rules in BENCHMARK.md, and track `SPLIT` in
   result.schema.json. Until then split charts live in `stats` and ids (section 4.1) and
   results say track `P`. The exact diff is in the track's report to the coordinator.
2. **Whether split charts are gated per instrument** (section 5). Decided: per instrument
   (the coordinator; BENCHMARK.md decision rule 1). The current rule pools every
   event of the profile: it passes the `bp_fluxpair` variants, whose expert bass chart fails
   on `tier_a_struct` and whose "other" chart fails everywhere, and it fails `bp_attack`
   timed, whose bass passes on both sets. Per instrument, the gate decides which instruments
   a profile may chart (section 7.3). The choice picks the profile: `split_bp_fluxpair_mixed`
   as written, `split_bp_attack_mixed` without "other" per instrument (section 7.5).
3. **Data above the 5 GB limit or under a non-commercial licence.** Decided: yes (the human,
   2026-12-10). Both sets come from their official sources (sections 2.3 and 2.4).
   - Full-rate Slakh: the official 104 GB tarball, streamed once, keeping only its test split.
     This removes BabySlakh's 8 kHz bandwidth and its training-split overlap with Basic Pitch
     (results: section 6.9).
   - RWC-P: an open download since February 2026 (CC BY-NC 4.0). It is the only legal pop
     vocals with note truth, so vocals are now measured (section 6.10).
4. **Feel**, by ear on `shared/cache/split/user_song_1/` (click overlays per instrument): how
   sparse Easy and Normal should be, holds, Easy drums, and whether vocals are judged by
   pitch or charted as lanes. Both composed profiles are rendered there at 0.3.0, with holds
   (overlays `<profile>/audition_<instrument>.<tier>.flac`, a tone through each hold, for
   drums easy and hard, bass hard and expert, vocals hard, "other" hard), and the default's
   easy tier beside them (`default/audition_easy.flac`). Their bass is the one difference:
   `split_bp_fluxpair_mixed/audition_bass.hard.flac` (measured, 49 hard notes) against
   `split_bp_attack_mixed/audition_bass.hard.flac` (attack start, on the grid, 33).
5. **Licence records** for the shared backends (BS-RoFormer SW, Beat This!, ADTOF:
   `unverified`) and for non-commercial data.
6. **"Other" and vocals.** No variant charts "other" within the gate at expert, and vocals
   have no truth anywhere. Ship them ungated and say so, or leave them out until there is
   truth (section 7.3). Decided: "other" is left out, and guitar, piano and vocals ship
   ungated. Vocals have had truth on RWC-P since (decision 8). "Other" is no better out of
   training: p99 42.7 to 46.2 ms on the Slakh test split's true stems (section 6.9).
7. **Holds in split charts** (sections 6.6 and 6.7).
   - **Easy drums.** Decided: they hold every 808 the default holds. 0.6.0 gives the drums'
     easy tier the default's easy target; 0.6.1 gives a part no denser than that target the
     default's harder tiers as well. On user song 1, Tier A and the 808 set drums.easy is the
     default's easy tier. On Slakh it keeps 87 of 91 of the default's easy holds, and the 4
     it misses are in one song (Track00013, separated). Pinning normal to the default's 3
     notes per second as well keeps all of them, but it flattens the top tiers: normal comes
     within 5 % of expert on 9 of 20 songs (0.6.1: 2), user song 1 among them (section 6.7).
     Open: is that worth 4 holds?
   - **Bass on 808s.** Given to track E, which will emit bass-stem 808 events. The kick
     stand-in was not built.
8. **Vocals: rank them on F0 truth known to about 5 ms?** (coordinator; section 6.10). Rule 2
   asks for truth known to 3 ms, and no legal pop vocals with note truth meet it. Read on
   RWC-P's F0-timed notes anyway, rule 2 picks E-band's timing (`bp_noteband`). The shipped
   E-pair vocals are out of its leading group on p95t (3.3 ms [0.6, 5.4] behind D1), and
   E-band leads them on F1t at 10 ms, +0.020 [+0.005, +0.037], with p95 tied. The lead is not
   a bias effect: with each variant's bias removed it doubles (+0.042 [+0.024, +0.059]). If
   that counts, `split` would need an events backend that times the vocal stem by
   `bp_noteband` and the rest as now. If it does not, vocals stay unranked and ship as they
   are.

Open questions:

- **808 bass.** On user song 1, 213 of 262 bass notes lie within 120 ms of a kick, a median 62 ms
  after it (quartiles 43 and 69 ms) with Basic Pitch's times, 58 ms with `bp_fluxpair`'s.
  `bp_attack` (the attack start of the bass stem's power) puts them a median 26 ms after the
  kick (quartiles 9 and 34 ms), and the share of bass notes on beats, 8ths and 16ths rises
  from 4 % to 29 %, so Easy and Normal bass get 42 and 74 notes instead of 4 and 4 (D2). In trap the 808
  usually starts with the kick, so Basic Pitch and SuperFlux most likely fire once the 808's
  pitch settles, about 35 ms after its power starts. No truth here has pitched 808s
  (`tier_a_808` has 808 kicks and no bass notes), and `bp_attack` fails the bass gate on Tier A.
  A Tier A case with a pitched 808 under the kick would settle this. Until then, the click
  overlays in `shared/cache/split/user_song_1/` let the human judge it by ear.
- **"Other".** On true stems Basic Pitch charts "other" (organs, strings, synths, brass) at
  precision 0.34 at 50 ms: soft attacks and sustained notes become many onsets. SuperFlux
  onsets (B) are precise (0.90) but find 15 % of the notes and give no pitch, so no lanes.
  Whether "other" gets a chart at all, and from what, is open (research: GenerationMania's
  playable-keysound question).
- **Lanes** follow pitch rank in fixed 4-bar windows; RBN re-maps per section. The structure
  stage's sections would give the windows.
