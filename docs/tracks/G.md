# Track G report: game export (m2m-beatmap 1.0.0)

The human asked (2026-12-10) for "an output that is split by instrument and for drums split by
kicks, snares, etc. in the beat map form", in our own neutral JSON, with drums both as one kit
map and as a map per piece, and a format that makes the future integration easy.

## Recommendation

- **Ship `m2m export CHART --out PKG [--preview]`** and **`m2m run ... --export PKG
  [--export-stems]`**, with `m2m audition PKG --map ID` and `m2m preview PKG` to check a map by
  ear and eye.
  They write a package that holds a manifest, one map per (part, tier), the kit map plus one
  map per drum piece and tier, the whole song's tiers, `song.json` (tempo, beats, sections,
  preview, energy) and the audio. The spec is `docs/formats/m2m-beatmap.md` and the game-side
  guide is `docs/formats/m2m-beatmap-integration.md`. Schemas are in `src/m2m/schemas/beatmap/`
  and are published beside the spec.
- **Times are integer ms**, rounded half to even from the exact sample (≤ 0.5 ms). Every note
  also carries its exact `sample` and rational `beat`. On 123,299 exported times over 43 songs,
  the largest error is 0.500 ms and 100 % are within 5, 10, 20 and 50 ms.
- **Drum-piece maps filter the kit map (variant A)**, which beat a per-piece selection (B).
  - A partitions the kit map, keeps every hold the kit chose, and never loses a piece.
  - B gives a cleaner difficulty ladder. But it loses whole pieces (bladee's snare), keeps only
    49 of the 142 easy 808 holds on bladee, and 9 to 13 % of its notes are not in the same
    tier's kit map.
  - B is a selection, so it belongs in a selector writing canonical piece charts. It cannot be
    an exporter option without breaking invariant 2. It is kept as a replay script plus an
    exact contract diff for the coordinator: `docs/tracks/G/piece-charts-contract.diff`.
- **The playability checks find no defect the game cannot handle.** On every exported map:
  - `note_in_hold` and `lane_overlap` never fire.
  - `short_gap` (< 60 ms after a tap on the same lane) fires only in expert maps: 0.3 % of
    gaps, which are rolls, flams and grace notes.
  - `hold_release` (an 808 ringing into the next kick) is info and is common. The guide says how
    to judge it.
  - `outside_audio` marks 103 canonical events whose `end_beat` lies past the end of the audio,
    up to 163 ms. This is a pipeline issue, listed under open questions below.

## What was built

| File | What |
|---|---|
| `src/m2m/beatmap/export.py` | Chart to package. This is the only place time is quantised (integer ms). It refuses invalid charts, audio whose PCM hash does not match the chart, and non-empty foreign directories. It measures the rounding error, computes stats, checks, `subset_of` and `same_as`, and copies the audio (or writes WAV, verified against the PCM hash) and the stems. |
| `src/m2m/beatmap/checks.py` | Playability checks and per-map statistics, computed on exact samples. |
| `src/m2m/beatmap/schema.py` | Loads the schemas. `strict` closes every object except `ext`, for tests. |
| `src/m2m/beatmap/loader.py` | Reference reader in one file, standard library only: version gate, SHA-256 verification, `find(part, tier, piece)`. |
| `src/m2m/beatmap/conformance.py` | Golden packages (the spec example, Tier A song_34 and song_tempo_change) and reader cases in `tests/fixtures/beatmap/`, with `conformance.json`: future minor and a tap with an end (ok); future major, wrong format, bad checksum, hold without end, lane out of range, fractional time, unknown note type and a path leaving the package (reject, each with a `reason`). Rebuild with `--write` after a deliberate format change. |
| `docs/formats/m2m-beatmap/reference/typescript/` | The TypeScript reference reader (sub-track `track-g-ts`). |
| `src/m2m/schemas/beatmap/*.schema.json` | manifest, map and song schemas (JSON Schema 2020-12). They are open to unknown fields, and identical copies are kept in `docs/formats/m2m-beatmap/`. |
| `docs/formats/m2m-beatmap.md` | The format: core, layout, conventions, time, documents, checks, integrity, optional extensions, precedents, changelog. |
| `docs/formats/m2m-beatmap-integration.md` | For the game: load, pick a map, the audio clock per engine, latency calibration, judging (windows, chords, holds, releases), drawing, stems, provenance. |
| `tests/test_beatmap.py`, `tests/test_beatmap_ts.py` | 27 tests, and the TypeScript suite (list below). |
| `scripts/g_piece_variants.py` | The per-piece comparison: A, B and B+pin, with `--summary` tables. |
| `scripts/g_export_stats.py` | Exports every chart and summarises the round trip, densities, checks and same-lane gaps per dataset. |

Files changed outside the exporter:
- `src/m2m/cli.py`:
  - the `export` subcommand, plus `run --export DIR` and `--export-stems` (the stems come from
    the run's own `10_stems` directory whose backend is in the chart's provenance);
  - `preview`, `export --preview`, and `audition PKG --map` (a package beside a chart).
- `src/m2m/audition.py`: `render` is split into `overlay()` and `write_mix()`, so a package
  map sounds like a chart tier. Seven chart renders are byte-identical before and after.
- `CLAUDE.md`: four command rows and the code-layout entry.

`spec/` and `bench/BENCHMARK.md` are unchanged; the proposed contract change is a diff file only.

## The format, with a Tier A example

The core, which is all a minimal game needs:
1. Read `manifest.json` and check `format` and the major version.
2. Pick a map from `maps[]`.
3. Play `audio.file` and read `maps/<id>.json`.
4. Each note has `time_ms` (integer, ms since the first sample of the audio file), a `lane`
   (0-based, below `lanes.count`), a `type` (`tap` or `hold`) and, for holds, `end_time_ms`.

Everything else is optional: exact `sample` and `beat`, strength, confidence, piece, pitch,
event id, timing points, beats, sections, energy, checks, hit windows and provenance.

Package of Tier A `song_34` (`tests/fixtures/beatmap/song_34/package/`, exported with
`--audio none`):

```
manifest.json  song.json  maps/
  full.{easy,normal,hard,expert}.json      whole song, 1 lane
  drums.{easy,...}.json                    kit, 5 lanes (kick snare hihat tom cymbal)
  drums.{kick,snare,hihat}.{easy,...}.json pieces, 1 lane each (no tom or cymbal in this song)
  bass.{easy,...}.json                     pitch_rank, 3 to 5 lanes
```

Manifest excerpt:

```json
"timing": {
  "unit": "ms",
  "origin": "time 0 is the first PCM frame of the audio file; no lead-in, no offset",
  "rounding": "round half to even of sample * 1000 / sample_rate",
  "max_rounding_error_ms": 0.5,
  "measured": {"times": 1407, "max_error_ms": 0.496599,
               "within_ms": {"5": 1.0, "10": 1.0, "20": 1.0, "50": 1.0}},
  "sync_reference": "attack_start", "sync_bias_ms": 0
},
"parts": [ ..., {"id": "drums", "tiers": ["easy", "normal", "hard", "expert"],
  "pieces": ["kick", "snare", "hihat"], "timing_p95_ms": 7.7, "timing_measured": true,
  "hit_windows_ms": {"perfect": 28, "great": 58, "good": 98, "miss": 143}, "stem": null}, ...],
"maps": [ ..., {"id": "drums.kick.hard", "file": "maps/drums.kick.hard.json", "sha256": "fa88...",
  "part": "drums", "piece": "kick", "tier": "hard", "level": 7, "difficulty_index": 2,
  "lane_count": 1, "time_basis": "measured", "notes": 36, "holds": 2, "nps": 1.4526,
  "peak_nps": 3.0, "subset_of": "drums.kick.expert", "same_as": null, "checks": {}}, ...]
```

A map's notes, one per line (from `maps/drums.kick.hard.json`):

```json
{"time_ms": 600, "lane": 0, "type": "tap", "sample": 26458, "beat": [0, 0, 1], "event": "e00001", "piece": "kick", "strength": 0.752, "confidence": 0.752, "timing_confidence": 1.0, "on_grid": true},
{"time_ms": 3210, "lane": 0, "type": "hold", "end_time_ms": 3644, "sample": 141561, "end_sample": 160705, "beat": [6, 0, 1], "end_beat": [7, 0, 1], "event": "e00012", "piece": "kick", ...}
```

`song.json` excerpt (138 BPM in 3/4, first beat at 601 ms):

```json
"timing_points": [{"time_ms": 601, "sample": 26488, "beat": [0, 0, 1], "bpm": 138.0,
                   "beat_length_ms": 434.782609, "meter": 3, "meter_denominator": 4}],
"sections": [{"id": "s0", "label": "intro", "start_ms": 601, "end_ms": 3209, ...}, ...]
```

### Design decisions, and why

| Question | Decision | Reason (precedents in the spec's table) |
|---|---|---|
| Container | A directory with one JSON file per map | Song select reads only the manifest, a map loads on demand, and files diff well. osu! and StepMania also keep one file per difficulty. A zip container is an optional extension. |
| Time unit | Integer ms, rounded half to even, with the exact `sample` and `beat` beside it | Every rhythm game and engine API works in ms. The error of ≤ 0.5 ms is 1/40 of the tightest window (perfect ± 20 ms). Floats would suggest a precision that ms cannot carry and would round differently across languages. Integers compare exactly. The exact sample keeps the pipeline's own timebase for anyone who wants it. |
| Offset | None: 0 ms is the first sample of the shipped audio | osu! and StepMania offsets are a frequent source of sync bugs. Lead-in and latency belong to the game and the player (integration guide). |
| Audio | The canonical FLAC, copied (or verified WAV) | Lossy encoders add delay. The PCM hash ties the package to the chart's timebase. |
| Lanes | `lanes.count`, `scheme` and `names`: drum_kit (5), pitch_rank (3 to 5), single (1) | These are the canonical chart's lanes, and Rock Band and Clone Hero use the same split. A whole-song chart without lanes gets one lane. |
| Note types | `tap` and `hold` (with `end_time_ms`) | These are the only types the pipeline makes. A hold ends at `grid_sample(end_beat)`, the project's convention. |
| Difficulty | `tier`, `level`, `difficulty_index`, `nps`, `peak_nps`, a density curve, `subset_of`, `same_as` | Song select and adaptive difficulty need no map file. |
| Beat grid | `song.json`: tempo anchors, osu!-style `timing_points`, every beat with bar and position, sections, preview, energy | Grid-drawing games need the beats, lighting needs sections and energy, and song select needs the preview. |
| Hit windows | Advisory per part: 20/50/90/135 ms plus the part's measured p95 timing error | A part the pipeline times less precisely (bass, guitar) should not punish the player. |
| Versioning | Semver `format_version`, a `document` type, unknown fields ignored, extensions under `ext` with namespaced keys, a changelog | A reader of 1.x accepts any 1.y. A major bump is the only breaking change. |
| Integrity | SHA-256 of every file in the manifest, the PCM hash of the audio, the canonical chart's hash, byte-identical re-export | The golden packages in the tests are reproduced byte for byte. |

Shipped from the brief's list of future-integration ideas: versioning and compatibility,
namespaced extensions, changelog, published schemas, exact sample and rate, offset convention,
latency guidance, tempo map, timing points, beat and bar lines, sections, preview, energy,
per-note strength, confidence, piece, pitch, event id, exact beat, difficulty data (nps, density
curve, subset relation, identical tiers, holds, suggested windows), optional stems with
checksums, checksums of every file, deterministic output, the Python reference loader, a
conformance suite, golden packages from Tier A, and the integration guide. The TypeScript
reader and the visual preview are described under "Sub-tracks". Left as optional extensions,
with the reasons, in the spec: a zip container, per-part energy, keysounds, lane layouts for
whole-song maps, scroll and visual effects, notes without sound, and lossy audio.

## Ideas tried for the drum-piece maps, with numbers

- **A, filter.** `drums.<piece>.<tier>` holds the notes of `drums.<tier>` whose piece is
  `<piece>`.
- **B, per-piece selection.** The `split_v1` selector (the split profile's parameters, no tier
  pins) is replayed with one drum piece as the instrument. Drum events of the other pieces stay
  in the song, so span and density are measured on the same song. The replay was checked
  first: with all drum pieces it reproduces the chart's `drums.*` notes exactly on all 36 songs
  that have drums.
- **B+pin.** B with the kick's easy tier pinned at 1.5 nps, as the kit's easy tier is.

A piece counts when its hardest tier has at least 16 notes (the presence rule) under that
variant. The columns are:
- *equal*: consecutive tiers with the same events;
- *ratio*: easy notes over expert notes, median over pieces;
- *kick holds, easy (all)*: holds in the kick maps against the holds the kit map gives the
  kick;
- *in kit*: share of a piece map's notes that the kit map of the same tier also plays.

| Dataset | Variant | piece sets | empty maps | equal | ratio | nps easy / normal / hard / expert (median) | kick holds, easy (all) | short gaps | subset of next | in kit |
|---|---|---|---|---|---|---|---|---|---|---|
| bladee (150 BPM) | **A** | 3 | 0 of 12 | 4 of 9 | 0.45 | 0.18 / 1.37 / 1.37 / 1.37 | 142 of 142 (348 of 348) | 0 | 9 of 9 | 1.000 |
| | B | 2 | 0 of 8 | 0 of 6 | 0.25 | 0.54 / 0.96 / 1.50 / 2.12 | 49 of 142 (437 of 348) | 0 | 6 of 6 | 0.872 |
| | B+pin | 2 | 0 of 8 | 3 of 6 | 0.63 | 1.05 / 1.34 / 1.71 / 2.13 | 160 of 142 (676 of 348) | 0 | 6 of 6 | 0.870 |
| tier_a (11) | **A** | 15 | 1 of 60 | 17 of 45 | 0.46 | 0.89 / 1.41 / 1.45 / 1.45 | 0 of 0 (10 of 10) | 0 | 45 of 45 | 1.000 |
| | B | 15 | 0 of 60 | 0 of 45 | 0.26 | 0.38 / 0.65 / 0.98 / 1.42 | 0 of 0 (173 of 10) | 0 | 45 of 45 | 0.890 |
| | B+pin | 15 | 0 of 60 | 15 of 45 | 0.26 | 1.09 / 1.41 / 1.45 / 1.45 | 0 of 0 (190 of 10) | 0 | 45 of 45 | 0.858 |
| tier_a_struct (6) | **A** | 18 | 1 of 72 | 16 of 54 | 0.46 | 0.67 / 1.37 / 1.41 / 1.41 | 48 of 48 (58 of 58) | 51 | 54 of 54 | 1.000 |
| | B | 18 | 0 of 72 | 0 of 54 | 0.25 | 0.37 / 0.63 / 0.95 / 1.34 | 26 of 48 (318 of 58) | 2 | 54 of 54 | 0.892 |
| | B+pin | 18 | 0 of 72 | 12 of 54 | 0.29 | 1.11 / 1.23 / 1.37 / 1.37 | 54 of 48 (366 of 58) | 10 | 54 of 54 | 0.865 |
| tier_b_slakh_split (20) | **A** | 48 | 2 of 192 | 29 of 144 | 0.55 | 0.61 / 0.84 / 1.02 / 1.09 | 44 of 44 (355 of 355) | 0 | 144 of 144 | 1.000 |
| | B | 42 | 0 of 168 | 0 of 126 | 0.26 | 0.30 / 0.52 / 0.80 / 1.10 | 22 of 38 (538 of 335) | 0 | 126 of 126 | 0.909 |
| | B+pin | 44 | 0 of 176 | 27 of 132 | 0.31 | 0.57 / 0.73 / 0.95 / 1.11 | 96 of 44 (784 of 355) | 0 | 132 of 132 | 0.895 |
| tier_a_808 (5) | **A** | 10 | 0 of 40 | 7 of 30 | 0.26 | 0.94 / 2.11 / 3.02 / 3.72 | 24 of 24 (36 of 36) | 29 | 30 of 30 | 1.000 |
| | B | 10 | 0 of 40 | 0 of 30 | 0.25 | 0.94 / 1.62 / 2.52 / 3.58 | 10 of 24 (143 of 36) | 29 | 30 of 30 | 0.876 |
| | B+pin | 10 | 0 of 40 | 7 of 30 | 0.38 | 1.40 / 2.02 / 2.73 / 3.58 | 29 of 24 (200 of 36) | 29 | 30 of 30 | 0.858 |

What the numbers say:

- **B's ladder is better.** No two tiers are equal, and easy is a steady quarter of expert,
  where A repeats tiers in 20 to 44 % of pairs. This is A's real weakness: the kit's tiers
  differ by adding other pieces, so one piece can be complete from `normal` up (bladee kick:
  215 notes in normal, hard and expert). Its easy tier can also be tiny or empty: the kit's easy
  tier plays snare and cymbal first and rarely the hi-hat.
- **B loses pieces and the human's holds.** Its presence rule runs per piece, so bladee's snare
  (22 notes in expert) gets no maps, and Slakh loses 6 piece sets. Its kick easy tier keeps only
  49 of the 142 808 holds the kit's easy tier plays on bladee. Its holds are its own: more in
  total, but other notes. Over all tiers, 9 to 13 % of B's notes are not in the kit map of the
  same tier, so a player who switches between the kit view and a piece view sees different
  songs.
- **Pinning (B+pin) brings back A's flaw.** The pinned kick easy tier reaches the kick's whole
  density, so tiers repeat again (bladee kick: 215 in every tier).
- Short gaps are the same in A and B except on tier_a_struct `edm`. There A's snare expert
  plays the kit's 32nd-note snare roll (42 gaps under 60 ms), which B's lower density target
  drops. The roll is in the kit map too, and it is the expert tier's choice.

**Winner: A.** It is the only variant that keeps the kit map's and the human's choices: a
partition, every hold, every piece, the same times. It also needs no contract change.

Two cheap mitigations of A's ladder ship with it:
- `same_as` in the manifest names the next tier when the notes are identical (time, lane, type
  and end), so a game can show one of the two. It counts fewer equal pairs than the table above
  (bladee pieces 2 of 9, Tier A 13 of 45, struct 15 of 54, Slakh 22 of 144, 808 5 of 30),
  because the kit makes the same kick a hold in easy and a tap in expert.
- `--min-piece-notes` (16) leaves out pieces too sparse to play alone, with a notice in the
  manifest.

**The loser is not selectable in the exporter.** A selection made in the exporter would put a
second selector outside the selector stage. Per-piece charts must be canonical, so B needs a
chart field `piece`. The exact diff is in `docs/tracks/G/piece-charts-contract.diff`:
- `spec/FORMAT.md`: the field, `(instrument, piece, tier)` unique, and I9.
- The schema: `piece` with the five classes.
- `validate_chart.py`: a piece chart is a drums chart, its events (merged ones included) are of
  that class, and `(instrument, piece, tier)` is unique.

I applied the diff to a scratch copy of `spec/`. There, the contract tests pass (19), all 21
existing charts tried still validate, a kick-only chart built from song_34 validates, and the
three new errors fire on bad input. If the coordinator adopts it, a selector option can write
`drums.<piece>.<tier>` charts. The exporter would then export them as they are, and the filter
would remain the default.

## Round trip (invariant 4)

Exported with defaults from the current `split` charts (flac items) plus bladee at 150 BPM. A
"time" is every start and end of a note plus every time in `song.json`, compared with the
exact `sample * 1000 / sample_rate`.

| Dataset | Songs | Maps | Times | Largest error | Within 5 / 10 / 20 / 50 ms |
|---|---|---|---|---|---|
| bladee | 1 | 28 | 9,201 | 0.500 ms | 100 % / 100 % / 100 % / 100 % |
| tier_a | 11 | 148 | 10,424 | 0.499 ms | 100 % / 100 % / 100 % / 100 % |
| tier_a_struct | 6 | 144 | 35,504 | 0.499 ms | 100 % / 100 % / 100 % / 100 % |
| tier_b_slakh_split | 20 | 576 | 60,938 | 0.499 ms | 100 % / 100 % / 100 % / 100 % |
| tier_a_808 | 5 | 100 | 7,232 | 0.499 ms | 100 % / 100 % / 100 % / 100 % |

Every map of all 620 canonical charts has the chart's note count. The exporter drops and adds
nothing. Each manifest records its own measurement under `timing.measured`.

## Playability

Thresholds:
- `short_gap` fires under 60 ms after a tap on the same lane. That is a 32nd note at 125 BPM,
  about the fastest repeat a finger plays cleanly on one key.
- A hold counts as released when the next note is less than 60 ms after its end.
- "Inside a hold" is decided on beats: the note's `beat` is before the hold's `end_beat`.

Maps where each check fired (occurrences in brackets):

| Dataset | Maps | empty | short_gap | note_in_hold | hold_release (info) | outside_audio |
|---|---|---|---|---|---|---|
| bladee | 28 | 0 | 1 (8) | 0 | 17 (954) | 0 |
| tier_a | 148 | 25 | 1 (1) | 0 | 14 (220) | 0 |
| tier_a_struct | 144 | 1 | 8 (178) | 0 | 18 (287) | 0 |
| tier_b_slakh_split | 576 | 5 | 22 (98) | 0 | 169 (1,042) | 25 |
| tier_a_808 | 100 | 0 | 9 (87) | 0 | 24 (105) | 19 |

`lane_overlap` and `degenerate_hold` never fire. Same-lane gaps after a tap, kit and part maps
(piece and whole-song maps repeat their notes):

| Dataset | Tier | gaps | < 40 ms | < 60 ms | < 100 ms | smallest |
|---|---|---|---|---|---|---|
| bladee | hard / expert | 949 / 1,388 | 0 / 1 | 0 / 8 | 27 / 128 | 65.8 / 33.2 ms |
| tier_a | hard / expert | 1,154 / 1,540 | 0 / 0 | 0 / 1 | 0 / 1 | 112.7 / 43.9 ms |
| tier_a_struct | hard / expert | 3,973 / 5,421 | 0 / 1 | 0 / 53 | 20 / 221 | 87.6 / 34.4 ms |
| tier_b_slakh_split | hard / expert | 9,725 / 16,412 | 0 / 40 | 0 / 94 | 26 / 380 | 73.0 / 11.6 ms |
| tier_a_808 | hard / expert | 798 / 1,036 | 0 / 0 | 0 / 29 | 6 / 107 | 93.5 / 49.5 ms |

Easy and normal have no gap under 150 ms anywhere.

- **Empty maps.** 24 of the 25 on Tier A are the whole-song maps of the five click tracks (no
  events in the split profile) and soft_attack (the selector picks none). The other is a piece
  easy tier. Slakh's five are vocals tiers and piece easy tiers.
- **short_gap.** Only expert, 0.3 % of gaps:
  - a 32nd-note snare roll at 126 BPM (tier_a_struct `edm`, gaps of 58 to 60 ms);
  - hi-hat 32nds at 130 BPM (tier_a_808 `layered_130`);
  - guitar and piano notes 11.6 ms apart on Slakh Track00003.
- **note_in_hold.** It fired in 46 maps when "inside" was decided on times with a 10 ms margin
  (piano, guitar, bass, drums, vocals; all `time_basis: measured`). In every case the next note
  was on or after the hold's end beat but sounded 10 to 30 ms before it: a release, not an
  overlap. Deciding on beats removed every one, and no note lies inside a hold by beats.
- **hold_release.** About an 808 or a sustained bass ending on the next note. The guide asks
  the game to accept the next press as the release.
- **outside_audio.** All 44 maps are a last hold whose `end_beat` lies past the end of the
  audio (no note starts outside it). This comes from 103 canonical events (4 on tier_a_808, 99
  on Slakh, 14 of them used as holds), with a median overrun of 36 ms and a maximum of 163 ms.
  The exporter reports it and does not clamp (invariant 2). The guide says to clamp at playback.

## Sub-tracks

Two workmux sub-agents, briefed with the invariants and the privacy rule, at most two at once:

- `track-g-preview` (report `docs/tracks/G-preview.md`, merged): something to check by ear
  and eye.
  - **`m2m audition PKG --map ID`** renders any map of a package, drum pieces included, as a
    click overlay with the chart audition's sound. Clicks sit at the exact `sample` (or within
    0.5 ms for `--detail core`). It refuses audio whose PCM does not match the manifest.
    - Tested: `full.expert`, `drums.hard` and `bass.expert` render sample-identical to
      `m2m audition chart.json --tier <id>`.
    - `drums.kick.hard` renders identical to the kit map cut down to its kicks, 808 holds
      included.
  - **`m2m preview PKG`** (or `m2m export ... --preview`) writes `preview.html`, one
    self-contained page with no network access (about 36 bytes per note). It has a map picker
    with nps and check badges, a note highway with beat and bar lines and sections, an overview
    strip, the checks with clickable examples, and optional note clicks.
    - Opened from disk it uses the audio element's clock and says its sync is approximate.
    - With the audio file loaded into the page it schedules music and clicks on one Web Audio
      clock at exact frames, after checking the decoded PCM against `pcm_sha256`.
    - Its logic is tested under Node with a stubbed DOM: every click lands on its note's frame.
  - **No browser was available, so the page has never been rendered or heard.** The human's
    first check is to export a Tier A song with `--preview`, load `audio.flac`, pick
    `drums.kick.expert` and turn on clicks. They should sound like
    `m2m audition PKG --map drums.kick.expert`.
  - Its proposal 1 was adopted: a re-export removes `preview.html` and `audition_*.flac` of the
    old package, the CLI writes the page again, and the spec says unlisted files are not part of
    the package. Proposal 4 too: the integration guide points at `preview.js` as a worked
    example of one-clock scheduling. Half speed and stem solo were not built.
- `track-g-ts` (report `docs/tracks/G-ts.md`, merged): the TypeScript reader in
  `docs/formats/m2m-beatmap/reference/typescript/`.
  - It has no dependencies and no build step, and Node 22.18+ runs it as is. The core
    (`m2m-beatmap.ts`, `tempo.ts`) uses no engine API: file access and SHA-256 are injected,
    and the exact tempo map uses BigInt rationals.
  - All 13 conformance cases pass, including every `core_sha256`. The tempo arithmetic
    reproduces every beat line, timing point and note sample of the golden packages.
  - `tsc --strict` passes against the ES2022 libraries only.
  - A mutation check (five planted bugs) shows the suite catches each one.
  - `tests/test_beatmap_ts.py` runs the suite under pytest when Node is on the PATH (it is,
    inside `direnv exec`) and skips otherwise.

  Its proposals were adopted, in both readers, the spec and the suite:
  - non-integer times are refused, not truncated;
  - every refusal of the Python reader is a `BeatmapError`;
  - manifest paths must be relative, use `/` and contain no `..`;
  - note `type` is closed in 1.x;
  - `lanes.count` must be at least 1;
  - each reject case carries a machine-readable `reason`;
  - four new cases: `tap_with_end` (ok), `fractional_time`, `unknown_note_type` and
    `path_escape` (reject).

## Tests (`tests/test_beatmap.py` 27, `tests/test_beatmap_preview.py` 21, `tests/test_beatmap_ts.py` 1)

- Golden packages are reproduced byte for byte.
- Round trip within 0.5 ms, and 100 % within 5/10/20/50 ms.
- Every exported document passes the strict schemas, and the published schemas equal the
  package copies.
- Piece maps partition the kit map.
- `subset_of` counts merged events, and `same_as` holds exactly when the notes are identical.
- Conformance cases are accepted, or rejected at the right stage for the stated reason, and a
  future minor version passes the open schema. The loader refuses malformed input only with
  `BeatmapError`. The TypeScript suite runs from pytest.
- Unit tests of each check, including the beat rule.
- Statistics, and half-even rounding.
- Audio copy and WAV, energy, and stems (wrong length left out, uncharted stems flagged).
- Preview and package audition: see the preview sub-track above (21 tests, Node harness
  included).
- Refusal of a foreign directory (and removal of the stale preview and auditions on
  re-export), core detail, the CLI, and a single lane for charts without lanes.

## How to reproduce

```bash
# A per-track work cache (hard links: the lattice stage overwrites shared caches).
cp -al shared/cache/split/work shared/cache/track_g/work

# Current split charts, flac items only (stems come from the cache; no separation runs).
for ds in tier_a tier_a_struct tier_b_slakh_split tier_a_808; do
  python - "$ds" <<'PY' | while read -r case file; do
import json, sys
idx = json.load(open(f"shared/datasets/{sys.argv[1]}/index.json"))
for it in idx["items"]:
    if it["variant"] == "flac":
        print(it["case"], f"shared/datasets/{sys.argv[1]}/{it['file']}")
PY
    m2m run "$file" --out "shared/cache/track_g/charts/$ds/$case" --profile split \
      --work shared/cache/track_g/work -q
  done
done

# Arguments: NAME=CHART for bladee (private: results stay under shared/) and every chart.
args="bladee=shared/cache/phase3/bladee_split_bpm150/chart.json"
for d in shared/cache/track_g/charts/*/*/; do
  args="$args $(basename "$(dirname "$d")")/$(basename "$d")=$d/chart.json"
done

# Round trip, densities, checks and gaps (packages without audio).
python scripts/g_export_stats.py $args --out shared/cache/track_g/pkgs

# Piece-map variants A, B, B+pin, then the tables above.
python scripts/g_piece_variants.py $args --out shared/cache/track_g/pieces/all.json
python scripts/g_piece_variants.py x --out shared/cache/track_g/pieces/all.json --summary

# Tests and golden packages.
pytest tests/test_beatmap.py
python -m m2m.beatmap.conformance --write   # only after a deliberate format change

# By ear and eye, on a Tier A song.
m2m export shared/cache/track_g/charts/tier_a/song_34/chart.json --out shared/cache/track_g/song_34_pkg --preview
m2m audition shared/cache/track_g/song_34_pkg --map drums.kick.expert   # writes audition_drums.kick.expert.flac
```

## Open questions and notes for the coordinator

1. **Contract diff for per-piece charts** (`docs/tracks/G/piece-charts-contract.diff`). It is
   only needed if a selector should choose drum pieces by their own density targets. The
   filter is enough for 1.0.0.
2. **`end_beat` past the end of the audio** on 103 events (Slakh and tier_a_808), up to
   163 ms. The stage that sets note ends (track E's lengths, the lattice) could stop at the
   last sample. The validator does not check it today.
3. **soft_attack and the click tracks have empty whole-song charts under `split`.** The
   exporter reports `empty`. It is worth knowing if the game gets such songs.
4. **Licences.** Several models in `provenance.models` are non-commercial. This is fine for the
   human's private game, and is to be revisited before anything is shared. The package carries
   every licence.
5. Bladee: only aggregate statistics appear here. Its package and per-song outputs stay in
   `shared/cache/track_g/`.
