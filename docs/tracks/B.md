# Track B: every genre with equal benchmarks, rock and band first-class

Brief: `tracks/B-band-genres.md`. Status 2026-12-10: **report**. Every number below comes from a
result file under `shared/results/B/` (or SPLIT's, named) and the commands in
"Reproduce".

## Summary

- **Five genre sets, one method.** Rock, rock played live, pop, electronic and rap each have 25
  excerpts of 60 s from GigaMIDI. They are rendered by our own sample-exact SoundFont
  renderer, and every note has its own attack-start truth. The parts are drums, bass,
  guitar, piano and other; there are no vocals. The band sets with real instrument samples
  (Slakh test split) and real recordings (RWC-P) stay in the table beside them.
- **Parity table** (section 2): F1 at 5, 10, 20 and 50 ms per genre and part, with bootstrap
  intervals over each set's songs. Rock is not behind on drums or on the whole-song chart.
  It is behind on **bass recall**, **guitar precision** and, when played live, on the
  **whole-song chart at 5 ms** and **soft drum hits**.
- **Rock's losses** (section 3):
  - **Fixed here: bass notes behind the beat.** `split` charts the bass on the grid only, and
    46 % of rock's bass notes sit more than the lattice's 12 ms behind it. The
    `split_bass_offgrid` profile lets them in at their measured time. Expert bass F1 at 50 ms
    rises on every set: rock 0.694 → 0.935, pop 0.713 → 0.863, Slakh test 0.836 → 0.907.
    Precision is unchanged. It is proposed as `split`'s setting (SPLIT and the coordinator
    decide).
  - **Handed over with numbers:**
    - the whole-song chart's grid time basis on live playing (track C);
    - soft drum hits in the expert tier (track C);
    - distorted-guitar false onsets (SPLIT);
    - picked-bass attack timing (SPLIT).
- **Cannot be had:**
  - tight vocal truth in any genre set (rendering voices would need a generative model);
  - rap vocals with licensed, timed audio;
  - tight truth on real recordings through MIDI alignment.

  The numbers and alternatives are in section 4.
- **The aligner** for the human's recordings is built, measured and calibrated (section 5).
  Its truth is loose, scored at 20 and 50 ms only. Its arrangement check refuses another song
  and a missing section.
- **Contract:** two additions to `bench/BENCHMARK.md` (section 6). No change to `spec/`.

## 1. The sets

| set | genre (GigaMIDI styles) | items | artists | timing of the MIDI | tempo truth | parts present (of 25) | truth events (tight share) | disk |
|---|---|---|---|---|---|---|---|---|
| `tier_b_rock` | rock | 25 × 60 s | 12 | grid 16, live 3, unclassified 6 | 19 | drums 25, bass 25, guitar 25, piano 7, other 22 | drums 9,344 (1.00), bass 4,741 (1.00), guitar 25,698 (0.92), other 3,974 (0.62), piano 2,204 (1.00) | 529 MB |
| `tier_b_rock_live` | rock, drums played in by hand | 25 × 60 s | 10 | live 25 | 0 | drums 25, bass 25, guitar 25, piano 11, other 22 | drums 8,575 (1.00), bass 3,868 (1.00), guitar 14,483 (0.88), other 5,869 (0.64), piano 3,447 (1.00) | 508 MB |
| `tier_b_pop` | pop | 25 × 60 s | 11 | grid 14, live 4, unclassified 7 | 15 | drums 25, bass 25, guitar 17, piano 13, other 22 | drums 8,564 (1.00), bass 3,481 (1.00), guitar 9,019 (0.84), other 9,286 (0.77), piano 3,361 (1.00) | 445 MB |
| `tier_b_electronic` | house 6, techno 10, downtempo 4, dance 2, breakbeat 2, EDM 1 | 25 × 60 s | 11 | grid 15, live 5, unclassified 5 | 18 | drums 25, bass 25, guitar 21, piano 16, other 25 | drums 12,312 (1.00), bass 6,214 (1.00), guitar 8,080 (0.94), other 11,294 (0.67), piano 6,090 (1.00) | 517 MB |
| `tier_b_rap` | rap | 25 × 60 s | 10 | grid 16, live 3, unclassified 6 | 18 | drums 25, bass 25, guitar 15, piano 18, other 24 | drums 8,325 (1.00), bass 3,098 (1.00), guitar 5,220 (1.00), other 7,023 (0.55), piano 4,277 (1.00) | 471 MB |
| `tier_b_slakh_test_split` (SPLIT) | band and pop, real-instrument samples (Slakh test split) | 32 × 60 s | – | – | yes | as Slakh | MIDI shifted by each stem's measured latency | 362 MB |
| `tier_b_rwc_p_split` (SPLIT) | Japanese pop, recorded | 30 × 45 s | – | – | yes | no stems | aligned MIDI (loose); vocals by F0 | 182 MB |

How the GigaMIDI sets are built (`m2m.tier_b_gigamidi build`):

- **Selection:**
  - The songs are whole songs from GigaMIDI's curated styles, with the parts the genre needs:
    drums, bass and guitar for rock; drums, bass and a harmony part for the others.
  - At most 4 songs per artist.
  - One 60 s excerpt per song, seeded.
  - Every file in Lakh's matched set is left out: Slakh rendered those, and Basic Pitch
    trained on Slakh. The count is 0 in every set.
  - `rock_live` excludes `tier_b_rock`'s songs.
  - Pop and rap are the limits: their whole songs with drums and bass come from 11 and 10
    artists.
- **Rendering:**
  - Our own SoundFont 2 renderer (`src/m2m/sf2.py`) starts each note at its exact MIDI time,
    to a fraction of a sample.
  - Each song is rendered with FluidR3 GM (MIT) or GeneralUser GS 2.0.3 (seeded per song, and
    recorded in case.json).
  - Drum kits: the files' own for rock and pop; Electronic or TR-808 for electronic; TR-808
    for rap.
- **Truth:**
  - Each note is rendered again alone. Its time is its attack start: the first sample whose
    trailing 1 ms RMS reaches 10 % of its peak. That is SPLIT's definition, applied note by
    note.
  - A note that rises from 10 % to 50 % of its peak within 25 ms is `truth.render` (tight).
  - Slower swells are `truth.render_soft`, loose: they count at 20 and 50 ms only. They are
    strings, pads, some distorted guitars and low bass notes.
  - The renderer is exact, so a tight note's truth error is the definition's own. A test
    checks four fractional starts.
- **Tempo truth:**
  - `tempo_truth` is set only where the MIDI's tempo map describes its notes: the
    `grid`-timed files, whose notes sit on the 32nd or 32nd-triplet grid.
  - Performance-timed MIDI (`rock_live`) has no tempo truth, so its tempo and beat metrics are
    not reported.
- **Vocals:** a track named as the vocal melody is rendered with its own General MIDI program
  and counted as `other`. Rock has 8 such tracks, rock_live 10, pop 4, electronic 4 and rap 3.
  This is not singing (section 4).
- **Licence:** non-commercial research only.
  - GigaMIDI is CC BY-NC 4.0 and gated. The audio stays in `shared/` and is never committed.
  - FluidR3 GM is MIT.
  - The GeneralUser GS licence allows use in music without restriction; its author cannot
    vouch for every sample's origin.
- **Size parity:**
  - The genre sets are all 25 × 60 s (25 min of audio).
  - The intervals in section 2 show what that buys:
    - about ±0.03 to ±0.06 on drums;
    - about ±0.1 on bass and guitar at 5 ms, wider for parts present in few songs (rock's
      piano: 7 songs).

## 2. Parity table

<!-- PARITY -->

## 3. Rock's losses and fixes

Rock is measured against the other genres and against the Slakh test split, all with true
stems, to separate our losses from the separator's.

### 3.1 Not a loss: drums and the whole-song chart on rock written to the grid

- **Drums:** expert F1 within 10 ms is 0.936 on rock, 0.883 on pop and 0.793 on the Slakh
  test split.
- **Whole-song expert chart:** note precision within 5 ms is 0.962 on rock, 0.954 on pop and
  0.951 on Slakh test.

### 3.2 Fixed here: bass notes behind the beat (recall)

- **The loss.** Rock's bass recall at 50 ms is 0.565, against 0.747 on Slakh test (true stems,
  expert).
- **Not detection.** Basic Pitch's candidates are there, but the expert chart drops many of
  them (`scripts/track_b/bass_cand.py`, within 50 ms):

  | set | candidates cover: pitch changes / repeats | the chart keeps: pitch changes / repeats |
  |---|---|---|
  | rock | 0.994 / 0.960 | 0.599 / 0.493 |
  | pop | 0.951 / 0.805 | 0.620 / 0.449 |
  | Slakh test | 0.988 / 0.991 | 0.737 / 0.729 |

- **Selection.** `split` charts the bass on the grid only: its `off_grid` lists guitar, piano
  and vocals, not bass.
  - Rock's bass candidates are on the lattice 54 % of the time; pop's 69 %, Slakh test's 74 %.
  - The same songs' drums are on it 93 to 100 %, so the grid is right and the bass sits behind
    it. The residual from the grid is median +8.6 ms and p90 +22 ms, and 46 % of bass
    candidates are beyond the lattice's 12 ms (Slakh test: +3.6 ms, +17.4 ms, 26 %)
    (`scripts/track_b/bass_grid.py`).
  - Why the bass is late: a rendered bass's attack starts after its note-on by its patch's
    attack time, and a played bass sits behind the beat as well.
- **The fix.** The `split_bass_offgrid` profile is `split` with `off_grid: [bass, guitar,
  piano, vocals]`. The bass becomes eligible off the grid at its measured time, as the other
  pitched parts already are. Only selection changes: the events and the whole-song charts are
  `split`'s.
- **Result** (true stems, expert, bass; F1 against tight truth; P and R at 50 ms):

<!-- OFFGRID -->

- **Also tried: cutting repeated notes.**
  - The idea: Basic Pitch merges some runs of one pitch. `events.bp_attack_split`
    (`src/m2m/backends/events_split_repeats.py`, profile `split_bass_repeats`) cuts a bass
    note at each SuperFlux onset inside it where the stem attacks again.
  - It cut 184 of rock's 7,924 bass candidates. Expert bass F1@50 moved from 0.694 to 0.697 on
    rock and from 0.713 to 0.718 on pop.
  - It is kept, calibrated (+2.26 ms, unstable as bp_attack's) and tested, but not proposed.
    The loss was eligibility, not merging.

### 3.3 Handed over: the whole-song chart's grid time basis on live playing (track C)

- **The loss.** On `rock_live` the whole-song expert chart's note precision within 5 ms is
  0.890. On rock written to the grid it is 0.962; at 20 ms the two are 0.982 and 0.992.
- **Why.** That chart's `time_basis` is `grid`.
  - Each note sits at its lattice time, not its measured time.
  - On live playing those times differ: per song p50 0.7 to 7.1 ms, p95 up to 11.5 ms (the
    lattice's tau bounds it).
  - The split charts use `measured` and do not lose this way.
- **Replay** on the kept charts, the same notes timed by their events' samples:

  | set | grid P5 / P10 | measured P5 / P10 |
  |---|---|---|
  | rock_live | 0.890 / 0.959 | **0.969 / 0.975** |
  | pop | 0.954 / 0.986 | 0.980 / 0.992 |
  | rock | 0.962 / 0.986 | 0.967 / 0.990 |

- **Proposal.** The whole-song chart takes `time_basis: measured`, or states the grid's cost.
  This is track C's decision (whole-song rules) and the coordinator's (it changes every
  default chart).

### 3.4 Handed over: soft drum hits in the expert tier (track C)

- **The loss.** `rock_live`'s drum recall at 50 ms is 0.753, against 0.928 on rock written to
  the grid. Precision is 0.956 and 0.945.
- **Soft hits.**
  - Live-played MIDI carries ghost notes. In rock_live, 714 truth onsets of 5,661 (12.6 %)
    have strength under 0.4; in grid rock, 98 of 5,514 (1.8 %).
  - The drum detector finds 94 % of all live onsets within 50 ms; on grid rock, 98 %.
  - The expert chart keeps 46 % of the soft ones and 60 % of those between 0.4 and 0.7.
  - Snare recall is 0.742 (ghost notes), against 0.972 on grid rock.
- **Proposal.** Whether expert drums should carry ghost notes is a charting choice (track
  C). If they should not, the metric should not count them; if they should, the selector
  drops them.

### 3.5 Handed over: distorted-guitar false onsets (SPLIT)

- **The loss.** Rock's guitar precision at 50 ms is 0.694, against 0.808 on Slakh test and
  0.873 on pop. Recall is 0.895.
  - The worst songs play overdriven and distortion guitar patches (GM 30 and 31). One song
    has 488 chart onsets against 135 truth onsets.
  - Of rock's 7,892 expert guitar onsets:
    - 16.9 % are 50 to 150 ms from any truth onset (retriggers inside sustained notes);
    - 9.7 % are second onsets at a truth onset already matched;
    - 4.1 % are more than 150 ms from any guitar truth.
- **What separates them.**
  - The stem's power rise at the onset does not: false onsets median 5.9 dB, true 9.7 dB,
    heavy overlap.
  - Basic Pitch's own onset confidence partly does. This is an offline replay on the kept
    charts, dropping onsets below a floor; the selector was not rerun:

    | guitar onset floor | rock F1@50 | pop F1@50 | Slakh test F1@50 |
    |---|---|---|---|
    | none (0.5, Basic Pitch's own) | 0.782 | 0.806 | 0.770 |
    | 0.55 | 0.807 | 0.801 | 0.777 |
    | 0.60 | 0.828 | 0.792 | 0.770 |
    | 0.65 | 0.838 | 0.778 | 0.755 |

- **Proposal.**
  - A floor of 0.55 is about genre-neutral and gains on rock. Higher floors trade pop's
    recall for rock's precision.
  - A distortion-aware rule (higher floor where the stem is saturated) is the better fix.
  - The decision belongs to SPLIT, which owns the selector's guitar rules.

### 3.6 Handed over: picked-bass attack timing (SPLIT)

- **The loss.** Rock's bass F1 within 5 ms on tight truth is 0.453, against 0.750 on Slakh
  test.
- **By bass patch** (matched pairs at 50 ms, error = chart minus truth):

  | SoundFont | patch (GM) | pairs | median | within 5 ms | within 10 ms |
  |---|---|---|---|---|---|
  | FluidR3 | fingered (34) | 396 | −2.2 ms | 0.55 | 0.71 |
  | FluidR3 | picked (35) | 217 | −7.3 ms | 0.33 | 0.45 |
  | FluidR3 | fretless (36) | 574 | −0.8 ms | 0.93 | 0.98 |
  | GeneralUser | fingered (34) | 588 | −1.8 ms | 0.85 | 0.93 |
  | GeneralUser | picked (35) | 491 | +7.8 ms | 0.23 | 0.63 |
  | GeneralUser | fretless (36) | 143 | −0.1 ms | 0.97 | 0.98 |

- **Why.** The picked patch's click comes before its tone. Two rules disagree on where its
  attack starts, by opposite amounts in the two SoundFonts:
  - bp_attack's rule: 10 dB over the quiet point before it, in context;
  - the truth's rule: 10 % of the peak of the note alone.

  Picked bass is rock's common sound.
- **Proposal.** SPLIT (bp_attack) and the coordinator decide which onset a picked note has:
  the click or the tone. Then one rule serves both the truth and the detector.

### 3.7 Separated stems

<!-- SEPARATED -->

## 4. What cannot be had, and what can instead

| wanted | why it cannot be had | measured or sourced | what can be had instead |
|---|---|---|---|
| Vocal parts in the genre sets with tight truth | No renderer sings. A synthetic singer is a generative model, which is not allowed near timing. A vocal-melody MIDI track rendered with a GM patch is not a voice. | GigaMIDI holds no audio. 29 of the 125 genre excerpts have a vocal-line track, rendered as `other`. | Vocal timing is track V's (vocal onset truth to 3 ms or its measured limit). RWC-P's vocals: 1,267 notes paired with AIST's hand-adjusted F0 voicing onsets. |
| Rap vocals with licensed, timed audio | No licensed, freely downloadable set with rapped vocals and per-syllable times was found locally or in the research for this track. RWC has no rap. | – | **Candidate, unchecked:** JamendoLyrics MultiLang (80 songs in 4 languages, word-level start and end times; annotations MIT on a Hugging Face mirror). Check its genre list for hip hop and each song's Jamendo licence first. Word starts from lyric alignment are loose (20 and 50 ms). |
| Tight truth (5 and 10 ms) on real recordings by aligning a MIDI | Section 5 measures the aligner on RWC-P against AIST's beats: within 10 ms 0.37, within 20 ms 0.74, within 50 ms 0.95. | On renders with a known warp, within 10 ms: drums 0.74, guitar 0.52, bass 0.39. Bass is bounded by the difference between two instruments' attacks. | `truth.aligned_midi`, counted at 20 and 50 ms only (splitmetrics' `LOOSE_SOURCES`). Tight truth on real band audio stays E-GMD's drums and Slakh's stems. |
| Tempo truth on live playing | Performance-timed MIDI has no tempo map that describes its notes. | rock_live: 25 of 25 are `live`, so tempo_truth is 0. | Note and chart metrics, which need no tempo. |
| Equal artist counts | GigaMIDI's whole pop and rap songs with drums and bass come from 11 and 10 artists. | `stats` above | Equal song counts (25) and at most 4 songs per artist. The intervals carry the rest. |

## 5. The aligner: the human's recordings

`m2m.align` aligns a song's MIDI to its recording. `m2m.tier_b_user_rock build` turns the
human's shortlist recordings into a Tier B set when they arrive in
`shared/datasets/user_songs/rock/`. The recordings stay there: the builder writes only under
`shared/datasets/tier_b_user_rock/`.

**Method:**

1. Render the whole MIDI with FluidR3 (R).
2. Coarse map, R to the recording (X):
   - DTW at a 46 ms hop on chroma, DLNCO pitch-onset chroma and five drum-band onset curves;
   - steps (1,1), (2,1) and (1,2), with a penalty on the slanted ones;
   - a 2 s quadratic smoothing of the path.
3. Local passes: in 1 s windows, the onset envelopes of R (carried by the map) and X are
   cross-correlated, within ±100 ms and then ±40 ms. The median of three windows' lags
   corrects the map.
4. Each MIDI note is placed at its R attack time carried by the map. Per-onset refinement on
   X exists (`--refine-drums`) but is off, for the reasons below.

**Precision on renders.**

- The test material: 8 whole songs from the shortlist, rendered (X) and warped:
  - 3 % slower;
  - ±0.4 s sinusoidal drift with a 25 s period;
  - per-gesture jitter of 8 ms.
- R and X are rendered with the two different SoundFonts (seeded per song), so the attacks
  differ as a real instrument's would.
- Share of notes within 5/10/20/50 ms of X's exact truth (`align_eval render`):

| part | notes | map, jitter 8 ms | map, no jitter | refined drums, jitter 8 | refined drums, no jitter |
|---|---|---|---|---|---|
| drums | 9,761 | 0.50 / 0.74 / **0.93** / 0.97 | 0.93 / 0.96 / **0.97** / 0.97 | 0.64 / 0.79 / 0.91 / 0.97 | 0.77 / 0.87 / 0.94 / 0.97 |
| bass | 3,996 | 0.21 / 0.39 / 0.67 / 0.96 | 0.22 / 0.39 / 0.75 / 0.97 | | |
| guitar | 18,047 | 0.28 / 0.52 / 0.82 / 0.93 | 0.44 / 0.69 / 0.91 / 0.93 | | |
| other | 2,796 | 0.35 / 0.64 / 0.90 / 0.98 | 0.61 / 0.90 / 0.98 / 0.98 | | |
| piano | 675 | 0.45 / 0.71 / 0.97 / 1.00 | 0.97 / 1.00 / 1.00 / 1.00 | | |
| all | 35,275 | 0.34 / 0.58 / 0.84 / 0.95 | 0.58 / 0.75 / 0.92 / 0.95 | | |

- **Refinement.** Refining drum onsets gains at 5 and 10 ms only under jitter. It loses at
  20 ms either way, and with no jitter it also loses at 5 and 10 ms (it moves right notes onto
  neighbouring hits). The truth is scored at 20 and 50 ms, so the builder takes the map's
  times.
- **Bass.** Bass is the weakest part at 10 ms because R's and X's bass attacks differ. On one
  song the SoundFonts' attacks are 31 ms apart. Carrying R's attack start beats carrying the
  note-on for every part except bass.

**Precision on real recordings (RWC-P, 10 songs).** RWC's MIDI files are not the performance.

- AIST's beat annotations against the MIDI's beats carried by the map:
  - 4,773 beats;
  - within 5/10/20/50 ms: 0.20 / 0.37 / 0.74 / 0.95;
  - p50 12.9 ms, bias −12.3 ms.
- Vocal notes against AIST's F0 voicing onsets (1,267 paired):
  - the aligner: 0.14 / 0.28 / 0.52 / 0.90;
  - Balke et al.'s published alignment of the same MIDI: 0.11 / 0.24 / 0.44 / 0.82.

**Per song** (beats within 20 ms; the check's value; its verdict):

| song | P016 | P030 | P037 | P041 | P043 | P062 | P074 | P075 | P084 | P096 |
|---|---|---|---|---|---|---|---|---|---|---|
| beats ≤20 ms | 0.95 | 0.95 | 0.81 | 0.45 | 0.99 | 0.95 | 0.32 | 0.43 | 0.64 | 0.76 |
| local_corr_share | 0.97 | 0.95 | 0.89 | 0.99 | 0.99 | 0.96 | 0.78 | 0.54 | 0.86 | 0.95 |
| verdict | ok | ok | ok | ok | ok | ok | **rejected** | **rejected** | ok | ok |

**The arrangement check** (`align.accept`).

- **Rule.** After the map, in what share of 1 s windows do R's and X's onset envelopes
  correlate (peak ≥ 0.3)?
- **Limit.** Accept from 0.85, with the length ratio within 0.8 to 1.25.
- **Calibration** (`align_eval mismatch` and `mismatch --rwc`):

| pair | n | local_corr_share | contrast (path / typical cost) | slope spread |
|---|---|---|---|---|
| render vs its warped render | 8 | 0.953 – 0.998 | 0.54 – 0.73 | 0.046 – 0.057 |
| RWC MIDI vs its recording | 10 | 0.543 – 0.988 (8 of 10 ≥ 0.86) | 0.64 – 0.90 | 0.000 – 0.003 |
| render vs another song's render | 8 | 0.227 – 0.776 | 0.79 – 1.01 | 0.006 – 0.076 |
| RWC MIDI vs another song's recording | 10 | 0.173 – 0.646 | 0.85 – 1.03 | 0.005 – 0.087 |
| render vs its render with 20 s cut out | 3 | 0.651 – 0.828 | 0.71 – 0.76 | 0.037 – 0.083 |

- The two RWC songs it rejects (P074, P075) are the two whose beats it aligned worst.
- Neither the path's cost nor the steadiness of the tempo ratio separates the cases on real
  recordings:
  - RWC P037 against itself costs 0.90 of a typical pairing.
  - Renders with drift wander as much as another song.

  Both are recorded in case.json, not used.
- A recording with a section the MIDI lacks (or the reverse) is refused whole. Accepting the
  matching sections alone is the next step if the human's recordings need it.

<!-- CUT -->

**When the recordings arrive.**

- Run `python -I -m m2m.tier_b_user_rock build`. It matches files by `pairs.json` or by title,
  and decodes each with stage 0.
- Each accepted song gets `truth.aligned_midi` events (loose) and a tempo map anchored on
  every MIDI beat. A refused song gets case.json with the reasons.
- The builder ran end to end on a stand-in (a warped render of Highway to Hell):
  `local_corr_share` 0.995, 2,781 events, and its truth validates.

## 6. Proposed contract diffs (`bench/BENCHMARK.md`; for the coordinator on main)

1. In the Tier B table, after `tier_b_rwc_p_split`:

```diff
+| `tier_b_rock`, `tier_b_rock_live`, `tier_b_pop`, `tier_b_electronic`, `tier_b_rap` | Genre parity: split and whole-song charts per genre | 25 excerpts of 60 s each from GigaMIDI's curated styles (CC BY-NC 4.0, gated; non-commercial), whole songs only, at most 4 per artist, none from Lakh's matched set (Slakh rendered those). Rendered by m2m.sf2 (sample-exact) with FluidR3 GM or GeneralUser GS; true parts as stems. Truth: each note's attack start rendered alone (`truth.render`); notes rising slower than 10 to 50 % of peak in 25 ms are `truth.render_soft`, scored at 20 and 50 ms only. Tempo truth only for grid-timed MIDI; `rock_live` (drums played in) has none. No vocals (docs/tracks/B.md). |
+| `tier_b_user_rock` | Rock on real recordings | The human's recordings of the rock shortlist (private: never committed or copied out of `shared/`), timed by their GigaMIDI files through m2m.align. Truth `truth.aligned_midi`: 20 and 50 ms only (aligner within 20 ms: 0.74 of RWC-P's beats). An alignment that fails the arrangement check gets no truth. |
```

2. In "Split charts", after the table:

```diff
+Genre parity. Report each genre set (`tier_b_rock`, `tier_b_rock_live`, `tier_b_pop`,
+`tier_b_electronic`, `tier_b_rap`) beside `tier_b_slakh_test_split` and `tier_b_rwc_p_split`,
+with the same profile, tier and oracle, at 5, 10, 20 and 50 ms, per part and for the
+whole-song chart, each with a 95 % percentile bootstrap interval over that set's own songs
+(`scripts/split_bench.py parity`). Sets are compared side by side, never pooled.
```

`spec/` needs no change. The new truth source names live in `m2m.splitmetrics.LOOSE_SOURCES`
(`truth.render_soft` and `truth.aligned_midi`, beside Slakh's and RWC's).

## 7. Reproduce

```bash
# Sets (CPU only, about 1 GB; GigaMIDI and the two SoundFonts in shared/)
python -I -m m2m.tier_b_gigamidi build rock
python -I -m m2m.tier_b_gigamidi build pop
python -I -m m2m.tier_b_gigamidi build rock --timing live --exclude-index shared/datasets/tier_b_rock/index.json
python -I -m m2m.tier_b_gigamidi build electronic
python -I -m m2m.tier_b_gigamidi build rap
python -I -m m2m.tier_b_gigamidi stats shared/datasets/tier_b_{rock,rock_live,pop,electronic,rap}

# Benches (one at a time, from a clean detached worktree; --oracle stems for true stems)
python -I scripts/split_bench.py run --profile split --dataset shared/datasets/tier_b_rock \
  --work <own work dir> --oracle stems --variant split+rock+oracle_stems --results-track B
#   ... the same for rock_live, pop, electronic, rap; without --oracle for separated stems
#   (variant split+<set>+sep); split_bass_repeats on rock, pop and tier_b_slakh_test_split.

# Parity tables (section 2)
python -I scripts/split_bench.py parity --boot 1000 \
  rock=shared/results/B/split+rock+oracle_stems/<file>.split.json@shared/datasets/tier_b_rock \
  ... slakh_test=shared/results/SPLIT/split+slakhtest+oracle_stems/20261210T151827Z_de07f9c.split.json@shared/datasets/tier_b_slakh_test_split

# Aligner (renders cached in shared/cache/track_b_align)
python -I -m m2m.align_eval render --cache shared/cache/track_b_align --out ...            # jitter 8 ms
python -I -m m2m.align_eval render --cache shared/cache/track_b_align --jitter-ms 0 --out ...
python -I -m m2m.align_eval render --cache shared/cache/track_b_align --cut 20 --out ...
python -I -m m2m.align_eval rwc --n 10 --cache shared/cache/track_b_align --out ...
python -I -m m2m.align_eval mismatch --cache shared/cache/track_b_align --out ...
python -I -m m2m.align_eval mismatch --rwc --cache shared/cache/track_b_align --out ...

# The human's recordings, when they arrive
python -I -m m2m.tier_b_user_rock build
```

The analyses in section 3 are offline replays on the kept charts
(`shared/cache/split/charts/<variant>/`) with `m2m.splitmetrics`. Their scripts are in
`scripts/track_b/`.

## Appendix: five whole songs for track C (early deliverable, 2026-12-10)

Five whole songs from the human's rock shortlist, each with every part's exact note truth.
They are in `shared/datasets/tier_b_rock_whole/` (301 MB), laid out like Tier A.

| id | artist | title | length | SoundFont | truth events per part | tight / all | LMD-matched |
|---|---|---|---|---|---|---|---|
| `5638e191461f` | AC/DC | Highway to Hell | 187 s | GeneralUser GS | bass 219, drums 451, guitar 1,782, other 329 | 2,329 / 2,781 | yes |
| `4f26469a547f` | Aerosmith | Walk This Way | 199 s | FluidR3 GM | bass 1,648, drums 1,248, guitar 2,078 | 4,649 / 4,974 | no |
| `eaa5802b0cf6` | Creedence Clearwater Revival | Proud Mary | 200 s | GeneralUser GS | bass 795, drums 1,537, guitar 6,403, piano 1,080, other 821 | 10,516 / 10,636 | no |
| `d245dc86a385` | Creedence Clearwater Revival | Fortunate Son | 133 s | GeneralUser GS | bass 426, drums 1,164, guitar 1,086, other 1,038 | 3,714 / 3,714 | no |
| `d14a7883c655` | Pink Floyd | Another Brick in the Wall (Part 2) | 223 s | FluidR3 GM | bass 237, drums 1,459, guitar 1,863, other 185 | 3,671 / 3,744 | yes |

Each song holds:
- `mix.flac`;
- `stems/<part>.flac`, which sum to the mix within 16-bit rounding;
- `truth.chart.json`;
- `truth_detail.json`;
- `case.json`.

Reproduce:

```bash
python -m m2m.tier_b_gigamidi whole 5638e191461ff185edb629497ee9f875 \
  4f26469a547f8792b0659463312699f6 eaa5802b0cf689926f9fb2d4872bf13a \
  d245dc86a385b042ec2921ade9ef7321 d14a7883c6551a6f0db8c27beb73b9b1 \
  --genre rock --out shared/datasets/tier_b_rock_whole
```

Pitch bends are not rendered: guitar bends play at the written note.
