# m2m-beatmap, format 1.2.0

The beatmap package `m2m export` writes for the human's own rhythm game: one map per
instrument and tier, one map per drum piece and tier, and the whole song's tiers, with the
song's audio, tempo and beat grid; for a microphone, the vocal part's pitch lines. It is our own neutral JSON, not osu!, Clone Hero or
StepMania. The pipeline's contract stays the canonical chart (`spec/FORMAT.md`); a package is
exported from it and can always be exported again.

- Schemas (JSON Schema 2020-12): [`m2m-beatmap/manifest.schema.json`](m2m-beatmap/manifest.schema.json),
  [`map.schema.json`](m2m-beatmap/map.schema.json), [`song.schema.json`](m2m-beatmap/song.schema.json),
  [`pitch.schema.json`](m2m-beatmap/pitch.schema.json).
  The package copies are in `src/m2m/schemas/beatmap/`; a test keeps them identical.
- Field reference (every field's type, units, range, whether it is required or nullable, and
  its default; generated from the schemas): [`m2m-beatmap-fields.md`](m2m-beatmap-fields.md).
- Integration guide (scheduling, judging, holds, choosing a map): [`m2m-beatmap-integration.md`](m2m-beatmap-integration.md).
- Reference reader: `src/m2m/beatmap/loader.py` (Python, standard library only, one file).
  TypeScript: `docs/formats/m2m-beatmap/reference/` (see its README).
- Conformance: `tests/fixtures/beatmap/conformance.json`, golden packages exported from
  synthetic Tier A songs (`keys`: whole-song maps on 4 keys, a chord as several notes at one
  time on different lanes), and reader cases (Conformance, below).

## Conventions

The key words MUST, MUST NOT, REQUIRED, SHALL, SHALL NOT, SHOULD, SHOULD NOT, RECOMMENDED,
MAY and OPTIONAL are to be read as described in RFC 2119 and RFC 8174 when, and only when,
they appear in all capitals. A **writer** produces a package (`m2m export`); a **reader**
consumes one (a game, the reference readers). To **refuse** a document is to raise an error
for it and use none of it (Error handling, below).

## Versioning

**Identifier and location.** Every JSON document of a package (`manifest.json`, `song.json`,
each map, each pitch-line document) begins with three members:
- `format`: the string `"m2m-beatmap"`;
- `format_version`: `MAJOR.MINOR.PATCH`, decimal integers without leading zeros (semantic
  versioning). This file specifies `1.2.0`;
- `document`: `manifest`, `map`, `song` or, from 1.1, `pitch`.

A writer MUST give every document of a package the same `format_version`.

**What a version change may do.**
- **Patch** (1.2.0 to 1.2.1): corrections to this text, the schemas' descriptions or the
  reference readers that change no document's validity and no reader's result. Readers MUST
  ignore the patch number.
- **Minor** (1.1 to 1.2): new OPTIONAL fields; new values of open enumerations (check names,
  lane schemes, parts, `end_kind`, section labels); new reader checks that refuse only
  documents no conforming writer produced (each says so in the changelog). Every package a
  1.y writer produced stays readable by a 1.z reader, whichever of y and z is larger.
- **Major** (1.x to 2.0): anything else: a field removed, renamed, made REQUIRED or given
  another meaning; a value added to a closed enumeration (note `type`, `time_basis`); a change
  in how a time is computed.

**What a reader does.**

| It finds | It MUST |
|---|---|
| `format` other than `"m2m-beatmap"`, or the wrong `document` | refuse the document |
| a `format_version` that is not `MAJOR.MINOR.PATCH` | refuse the document |
| another major version (`2.0.0`) | refuse the document |
| a later minor or patch of its own major (`1.7.0` for a 1.2 reader) | read it with every rule it knows |
| a field it does not know, at any level | ignore it (a reader MAY keep it, as the reference readers keep a note's unknown fields in `detail`) |
| an unknown value of an open enumeration (`lanes.scheme`, `checks[].check`, `part`, `end_kind`, section `label`) | accept it |
| a note `type` other than `tap` or `hold` (closed in 1.x: a new type changes what the player must do) | refuse the map |
| `ext` | ignore what it does not know |

**Extensions.** Data of anyone but this format goes under `ext`, an object allowed on every
document and note, keyed by a namespaced name (`"com.example.lighting": {...}`). The format
never defines keys inside `ext`, so an extension never collides with a later version. `ext`
obeys the encoding rules and limits below like every other member.

**Readers never round or move a note.** A time, lane or end that is not an integer is refused,
not rounded (`1000.0` is an integer; `1000.5` is not).

The changelog is at the end of this file.

## JSON encoding

Every document of a package is an I-JSON text (RFC 7493). Writers MUST produce, and readers
MUST refuse anything but:

- **UTF-8 without a byte order mark**, holding one JSON value (RFC 8259). Strings hold no
  unpaired surrogate (`"\ud800"`).
- **Unique member names** within each object. Parsers disagree on which of two values wins,
  so a reader that keeps the last and one that keeps the first would play different maps.
- **Finite numbers.** `NaN` and `Infinity` are not JSON; a number that overflows a double
  (`1e400`) is refused too.
- **Integers within -(2^53 - 1) to 2^53 - 1**, where a double holds them exactly. As in JSON
  Schema, an integer is any number without a fractional part: `1000.0` is the integer 1000,
  and `9007199254740993` is refused even in a float field.
- **Exact beats in canonical form.** A beat is `[whole, numerator, denominator]` =
  whole + numerator/denominator, three integers with `0 <= numerator < denominator`, the
  fraction in lowest terms, and `denominator` 1 when `numerator` is 0 (beat -0.5 is
  `[-1, 1, 2]`): as in the canonical chart, so equal beats are equal arrays. A reader that uses
  a beat MUST refuse one in any other form; the reference readers check every note's `beat` and
  `end_beat`.

Writers are deterministic: the same chart and options give the same bytes. Map files keep one
note per line for readable diffs; readers MUST NOT depend on layout, member order or
whitespace. `m2m export` checks every document against these rules and the limits below before
it writes it (`export.check_document`).

## Limits

| Limit | Value | A reader |
|---|---|---|
| One JSON document (manifest, map, song, pitch lines) | 64 MiB (67,108,864 bytes) | MUST refuse a larger one, and SHOULD do so without reading it |
| Notes in one map | 1,000,000 | MUST refuse a map with more |
| One string or member name | 65,536 bytes in UTF-8 | MUST refuse a document with a longer one |
| Arrays and objects nested in one another | 64 deep (the document itself is depth 1) | MUST refuse a deeper document |
| Integers | +-(2^53 - 1) | JSON encoding, above |

Audio and stem files are not parsed and have no limit here; a reader checks their checksums
by streaming and MAY refuse a file larger than it can play. The limits are far above what the
pipeline writes (the largest document of the 104 packages exported so far is 640 KB: a map of
1,710 notes from a 187 s song) and bound the memory and time a reader spends on a package from
elsewhere.

## Ordering and uniqueness

| What | Order | Unique | A reader |
|---|---|---|---|
| `maps[]` (manifest) | package order (parts as in `parts[]`, tiers by `difficulty_index`) | `id`, `file` | MUST refuse a repeated `id` or `file` |
| `files[]` | any | `file` | MUST refuse a repeated `file` |
| `notes` (map) | by exact time (`sample`), then `lane`, then `event`: `time_ms` never decreases. Notes at one `time_ms` may be in any lane order (two sounds a fraction of a ms apart). | none: a chord is several notes at one time on different lanes; two notes on one lane at one time are reported by the check `lane_overlap`, not refused | MUST refuse a map whose `time_ms` decreases |
| `beats[]`, `timing_points[]`, `sections[]` (song) | by time | | MAY rely on the order |
| `phrases[]` and their frames (pitch lines) | by time; frames `hop_samples` apart | | MUST refuse frames not `hop_samples` apart |
| `parts[]`, `band.slots[]`, `pitch[]`, `stems[]` | package order | `id` / `part` | |

## The core, in ten lines

A game that only plays notes needs four fields per note and two files:

```python
import json, pathlib

pkg = pathlib.Path("out/pkg")
manifest = json.loads((pkg / "manifest.json").read_text())
entry = next(m for m in manifest["maps"] if m["id"] == "drums.kick.easy")
beatmap = json.loads((pkg / entry["file"]).read_text())
audio = pkg / manifest["audio"]["file"]  # play this; time 0 is its first sample
for n in beatmap["notes"]:  # sorted by time
    n["time_ms"], n["lane"], n["type"]  # int ms, int lane, "tap" or "hold"
    n.get("end_time_ms")  # holds only
```

Everything else is optional: a reader may ignore any field it does not use.

## Package layout

```
<package>/
  manifest.json           entry point: song, audio, timing convention, parts, every map, files
  song.json               tempo, timing points, beat and bar lines, sections, preview, energy
  maps/<map id>.json      one document per map
  pitch/vocals.json       optional (1.1): the vocal part's pitch lines, for a microphone
  audio.flac              the canonical audio (or audio.wav, or absent: see audio)
  stems/<part>.flac       optional: separated stems of the charted parts
```

A directory, not one file: the song-select screen reads only the manifest (it summarises every
map), a game opens only the map the player chose, each map has its own checksum, and a map can
be read, diffed or edited alone. Zipping the directory is an optional extension (below).

## Paths and ids

**Paths.** Every path a manifest names (`audio.file`, `song_file`, `maps[].file`,
`files[].file`, `stems[].file`, `pitch[].file`, `band.slots[].microphone`) is relative to the manifest, uses `/`, and has no `..`
segment, no leading `/` and no drive letter. A reader MUST refuse any other path, since a
package may come from elsewhere (Security, below).

Files the manifest does not list (`preview.html`, `audition_*.flac`, a game's own) are not
part of the package; readers ignore them. Re-exporting into a package's directory replaces
the package and removes `preview.html` and `audition_*.flac`, which would show or sound the old
maps (`m2m export` writes the page again when there was one); other files stay.

**Ids.** Map ids are `<part>.<tier>` (`bass.hard`), `full.<tier>` for the whole song, and
`drums.<piece>.<tier>` for a drum piece. File names are `maps/<id>.json`. A note's `event`
is the canonical chart's event id: the same sound has the same id in every map and tier, so
`event` links a kick in `drums.kick.easy` to the same kick in `drums.expert` and `full.hard`.

## Time

**Integer milliseconds.** Every `*_ms` field is an integer number of milliseconds from the
first PCM frame (sample 0) of the audio file. Integers because:
- the rounding is stated once and bounded: **round half to even of `sample * 1000 /
  sample_rate`, so every time is within 0.5 ms of its exact sample**. That is a tenth of the
  pipeline's best measured timing error (drums p95 7.7 ms) and below what a player can feel;
- equal times are equal: notes of one chord, a kick in two maps, a hold's end and the next
  note compare exactly, in any language, without float formatting or parsing drift;
- it is the convention of osu! hit objects and of most engines' audio clocks.

**Exact time beside it.** With the full detail (the default) each note also carries `sample`
(the exact sample index it was rounded from) and its exact musical position `beat`. The
manifest gives `audio.sample_rate`. An engine that schedules by sample uses `sample`; one that
works in beats uses `beat` with the tempo map in `song.json`.

**Which sample a note's time is.** The canonical chart says, per chart, what a player is judged
against (`time_basis`):
- `grid`: the grid time of the note's beat (`grid_sample(beat)` through the exact tempo map);
- `measured`: the time measured for that sound.

The map records it as `time_basis`. Split charts of pitched parts are `measured` (a sound may
sit off the grid; its `beat` is then the nearest grid position and `on_grid` is false).

**Holds end on the grid.** A hold ends at the grid time of its `end_beat`, in every map: the
project's convention (`m2m.chartmetrics`, `m2m.audition`). With `time_basis: measured` the
start is the measured sound and the end the grid line where the sound was measured to stop.

**The origin and offsets.** Time 0 is the first frame of `audio.file` (the canonical audio the
pipeline timed everything against). There is no lead-in and no offset field: a game that wants
silence before the music starts the audio late and adds the delay to its clock, not to the
notes. Output latency (the sound card, Bluetooth) belongs to the player's device: calibrate it
in the game and add it at runtime, never into the package (integration guide).

**What a time marks.** `timing.sync_reference` says what point of a sound a time is:
`attack_start` (the first sample of the sound) for the pipeline today. Rhythm-game charting
communities differ by a few ms here, which is why it is stated, not assumed.

From 1.1 the point is per part (the canonical chart's `sync_convention.per_instrument`): a part
listed in `timing.sync_per_part` marks its own point, every other part `sync_reference`, and
each `parts[].sync` states its part's (`{reference, bias_ms, note}`). Since 2026-12-11 the
pipeline times vocals at the vowel onset, `perceptual_attack`, where a listener hears a sung
note start; the other parts stay `attack_start`. A whole-song or `lead` map mixes parts: each
of its notes marks the point of its own `part` (the note field). The two statements MUST agree:
a reader MUST refuse a manifest whose `parts[].sync` differs from what `timing` says for that part.
A game that judges vocals against the vowel onset needs nothing more; one that shifts times
per part reads `sync_point(part)` / `syncPoint(part)`.

**Measured.** `timing.measured` records the export's own error: the number of times written,
the largest |`time_ms` - exact| (at most 0.5), and the share within 5, 10, 20 and 50 ms
(always 1.0; reported at every tolerance anyway, as every timing figure in this project is).

## manifest.json

| Field | Meaning |
|---|---|
| `song.title`, `song.artist` | From `--title`/`--artist`; the title defaults to the source file's name. |
| `song.duration_ms` | Length of the audio. |
| `song.source_file`, `song.source_sha256` | The file the pipeline decoded (an MP3), for provenance only: never play it, its decoder may shift time by tens of ms. |
| `audio.file` | The audio to play, relative to the manifest: `audio.flac` (the canonical file, copied) or `audio.wav` (the same samples). `null` when exported with `--audio none`: then supply audio whose decoded samples match `pcm_sha256`. |
| `audio.encoding`, `sample_rate`, `channels`, `num_samples`, `duration_ms` | Of that audio. `num_samples` is frames per channel. |
| `audio.pcm_sha256` | SHA-256 of the decoded PCM as interleaved signed 16-bit little-endian samples: the identity of the timebase. Any audio that decodes to it fits the maps. |
| `audio.sha256` | SHA-256 of the file's bytes. |
| `timing` | The time convention, above. |
| `song_file` | `song.json`. |
| `parts[]` | One per part, in package order (`full` first, then drums, bass, guitar, piano, vocals, other, lead): `id`, `tiers`, `pieces` (drum pieces with maps), `stem` (its stem file, if included), the advisory timing figures below, and (1.1) `release`, the release-window rule of its holds and the measured accuracy of their ends (Releases, below), and `sync`, the point of a sound its times mark (Time). |
| `maps[]` | One summary per map, enough for a song-select screen: `id`, `file`, `sha256`, `part`, `piece` (null unless a drum-piece map), `tier`, `level`, `difficulty_index`, `lane_count`, `time_basis`, `notes`, `holds`, `nps`, `peak_nps`, `subset_of`, `same_as`, (1.1) `derived_from` (the maps its notes' `from` links name), `checks` (count per check that fired). |
| `band` | 1.1: which maps can be played together (Band, below): `slots[]` (`part`, `maps`, `inputs`, `microphone`, `stem`) and `not_in_band`. |
| `pitch[]` | 1.1: one entry per pitch-line document (Pitch lines, below): `part`, `file`, `sha256`, `tracker`, `phrases`, `voiced_ms`. Empty when the export had no vocal stem. |
| `stems[]` | With `--stems` / `--export-stems`: every separated stem of the canonical length, charted or not (all of them together stand in for the mix, so a game can drop one part on a miss): `part`, `charted` (the package has maps for it), `file`, `sha256`, `pcm_sha256`, `separator`, `energy` (whether the separator's stem carries usable sound). |
| `files[]` | Every file but the manifest, with `sha256` and `bytes`. |
| `provenance` | `canonical_chart` (file name, format, sha256), the chart's `pipeline` record (code version, git sha, profile), `models` (every backend that contributed, with its licence), `exporter` (name and version). |
| `warnings[]` | What the exporter noticed but did not change (a piece too sparse for maps, a stem of the wrong length, notes without a lane). |

**Parts.** `full` is the whole song (the canonical charts without an instrument: every stem,
one note per position). The others are the canonical split charts' instruments: `drums`,
`bass`, `guitar`, `piano`, `vocals`, `other`, `lead`. A part exists when the pipeline charted
it (a stem flagged empty, or too sparse, gets no charts).

**Tiers.** `tier` is the name (`easy`, `normal`, `hard`, `expert`), `level` the selector's
numeric difficulty (2, 4, 7, 9 today), `difficulty_index` the order within the part (and
piece), from 0. `subset_of` names the next harder map of the same part and piece when every
note of this map is a sound that map plays or merges: true of every tier the pipeline writes
today, and what lets a game switch tiers mid-song without notes jumping (adaptive difficulty).
`same_as` names the next harder map when the two play exactly the same notes (time, lane, type,
end); drum-piece maps often do (a piece the kit plays in full from `normal` up), and a game can
show one of them.

**Hit windows (advisory).** `parts[].timing_p95_ms` is the 95th-percentile timing error of the
part's notes measured by the benchmark (not on this song): drums 7.7 ms, bass 25.7, guitar
29.5, piano 11.1, full 14.3; parts without truth (vocals, other) take the largest value and
say `timing_measured: false`. `hit_windows_ms` adds it to base windows of +-20 / 50 / 90 /
135 ms (perfect, great, good, miss), so a looser part is not judged as if its chart were exact.
They are suggestions; the game owns judgement.

## Map documents

| Field | Meaning |
|---|---|
| `id`, `part`, `piece`, `tier`, `level`, `difficulty_index` | As in the manifest. |
| `time_basis` | `grid` or `measured` (Time, above). |
| `lanes.count` | Lanes; every note's `lane` is in `0 .. count-1`. |
| `lanes.scheme` | `drum_kit`: kick 0, snare 1, hihat 2, tom 3, cymbal 4 (a drum kit's pad order; with track C's ride lane the ride plays on the hihat's lane 2, a crash on 4). `pitch_rank`: lanes ascend with pitch; a pitch keeps its lane within a window of 4 bars and the contour never reverses there (Rock Band authoring practice); easy uses 3 lanes, normal 4, hard and expert 5. `single`: one lane (drum-piece maps; whole-song maps, whose canonical charts define no lanes). `keys`: keyboard keys, left to right, with no fixed meaning per lane, as osu!mania or StepMania plays them (track C's whole-song maps on 4 keys, split_v1's `keys` option); a chord is several notes at one time on different lanes. Readers accept other schemes. |
| `lanes.names` | A name per lane where lanes have names (`["kick", "snare", "hihat", "tom", "cymbal"]`, `["kick"]`, `["full"]`). |
| `source` | `chart`: the canonical chart exported; `selector`: the backend that chose its notes; `filter`: for a drum-piece map, `{"piece": ...}`. |
| `stats` | `notes`, `taps`, `holds`, `chords` (times with more than one note), `lanes_used`, `first_ms`, `last_ms`, `nps` (notes per second from the first to the last note, at least 1 s), `peak_nps` (most notes starting in any 1 s), `min_lane_gap_ms` (shortest start-to-start interval on one lane), `hold_ms` (total held), `density` (note starts per 1 s window: a density curve). |
| `checks` | Playability checks that fired (below). |
| `notes` | Sorted by exact time (`sample`), then lane, then event: `time_ms` never decreases (Ordering and uniqueness). |

### Notes

| Field | Core | Meaning |
|---|---|---|
| `time_ms` | yes | When to hit it. |
| `lane` | yes | Integer lane. |
| `type` | yes | `tap` or `hold`. |
| `end_time_ms` | holds | When the hold ends. |
| `sample`, `end_sample` | | Exact sample indices those times were rounded from. |
| `beat`, `end_beat` | | Exact musical positions `[whole, numerator, denominator]` = whole + numerator/denominator beats (beat 0 is the first downbeat; negative before it). |
| `event` | | Canonical event id: stable across maps and tiers. |
| `part` | | Whole-song and (1.1) `lead` maps: the part the sound came from (`drums`, `bass`, ...); the note marks that part's sync point. |
| `piece` | | Drum sounds: `kick`, `snare`, `hihat`, `ride`, `tom`, `cymbal` (`ride` since track C's ride lane, with track E's crash/ride names; `cymbal` is then the crash). |
| `pitch` | | Pitched sounds: MIDI note number. |
| `strength` | | 0 to 1: loudness or accent relative to its stem (velocity, for visuals or hit sounds). |
| `confidence`, `timing_confidence` | | 0 to 1: that the sound exists; that its time is right. |
| `on_grid` | | Whether the sound is on its grid position within the pipeline's snap tolerance (12 ms). |
| `merged` | | Other event ids this note stands for: sounds at the same position the map does not play separately (a hi-hat under a kick in an easy tier). |
| `from` | | 1.1: the note this one was derived from, `{"map": id, "event": id}` (Derived-from links, below). |
| `release_window_ms` | | 1.1, holds: the suggested `[early, late]` window in ms around `end_time_ms` in which a release counts (Releases, below). |
| `end_kind` | | 1.1, holds: what the end is: a measured length (`kick`, `808`, `bass_note`, `cymbal`; an open enumeration) or `selector` (the selector stopped the hold before its sound ended). Absent: a length with no measurement. |

`m2m export --detail core` writes only the four core fields.

Example (`bass.hard` of Tier A's `song_34`, 3/4 at 138 BPM, `time_basis: measured`):

```json
{"time_ms": 3208, "lane": 2, "type": "hold", "end_time_ms": 3644, "sample": 141468, "end_sample": 160705, "beat": [6, 0, 1], "end_beat": [7, 0, 1], "event": "e00177", "pitch": 45, "strength": 0.788, "confidence": 0.94, "timing_confidence": 0.3, "on_grid": true}
```

### Drum-piece maps

When the canonical chart has drum-piece charts (charts with `piece`, track C's per-piece
selection; `docs/tracks/G/derivation-contract.diff` proposes the field), each is exported as
`drums.<piece>.<tier>` on one lane (`source.chart` names it, no `filter`), and the kit maps'
notes name their piece notes through `from`. The rest of this section describes the fallback
for charts without them.

For every drum kit map `drums.<tier>` (`lanes.scheme: drum_kit`), `drums.<piece>.<tier>` holds
the notes of that map whose piece is `<piece>`, on one lane: a note's lane names its piece,
except a ride on the hihat's lane (track C's ride lane), which is the `ride`. It is a filter: the exporter picks
no note the kit map does not play, and moves none. So:
- the piece maps of one tier partition the kit map: every kit note is in exactly one of them
  (tested);
- they inherit the kit tiers' subset relation, holds (the kick's 808 holds) and times;
- a piece's tiers can be identical, or its easy tier empty, where the kit's tiers differ only
  in other pieces (the kit's easy tier plays the snare and cymbal before the kick, and rarely
  the hi-hat). `docs/tracks/G.md` measured this against a per-piece selection and explains the
  choice.

A piece gets maps when its hardest tier has at least 16 notes (`--min-piece-notes`, the split
selector's own presence rule); otherwise the manifest's `warnings` say so.

Drum-piece charts. When the canonical chart has drum-piece charts (charts with `piece`,
spec/FORMAT.md; track C's split_v1 with `piece_charts` selects a chart per piece and makes the
kit chart from them), `drums.<piece>.<tier>` is that piece chart (`source.chart` names it, no
`source.filter`), and nothing is filtered. The relation turns around: every kit note is in its
piece's map at the same tier, with the same time, type and end (its `from` names it), and a
piece map may hold notes the kit map leaves out (`drum_max_hits`, the kit's own density). Every
piece chart is exported, however few its notes (the 16-note rule above is the filter's): the
kit notes link to it, and a band that splits the kit by piece needs every piece. An easier tier
of a sparse piece may be empty (the check `empty`). `source.piece_chart` (1.1.0 exporters
before the canonical piece charts, when split_v1 carried them in `stats.pieces`) is no longer
written.

### Playability checks

Reported, never fixed: the exporter does not move, drop or add a note (the pipeline's
invariant 2). Measured on exact times. In each map, `checks` lists the checks that fired with
`severity`, `count`, `detail` and up to 5 `examples`.

| Check | Severity | Fires when |
|---|---|---|
| `empty` | warning | the map has no notes |
| `lane_overlap` | warning | two notes on one lane start at the same time |
| `note_in_hold` | warning | a note starts on a lane while a hold on that lane is held: its `beat` is before the hold's `end_beat` (maps without beats, `--detail core`: it starts more than 10 ms before the hold ends) |
| `short_gap` | warning | a note starts less than 60 ms (`--gap-ms`) after the previous tap on its lane |
| `hold_release` | info | a note on a hold's lane, not inside the hold, starts less than 60 ms after the hold ends (or on its end beat but measured a few ms early): release and next press (nearly) coincide. Usual where an 808 rings until the next kick: judge such releases leniently (integration guide). |
| `degenerate_hold` | warning | a hold does not end after it starts |
| `outside_audio` | warning | a note starts or ends outside the audio (in practice: a last hold whose `end_beat` lies up to 0.2 s past the audio's end; a game clamps it) |
| `link_end` | warning | 1.1: a derived hold ends after the note it comes from, or comes from a tap (a derivation should never outlast its source) |

Holds end on the grid (`end_beat`), while with `time_basis: measured` the next note's time is
its measured sound, which may come up to about 30 ms before its beat; deciding "inside" on beats
keeps such a note a release, not a note inside the hold.

## Derived-from links (1.1)

The whole-song chart is derived from the instrument charts, and a drum kit chart from its
piece charts. A derived note says where it came from: `from: {"map": id, "event": id}` names the
note of that event in another map of the package. Links are **one way**: the source names
nothing back, and no map reaches itself through links. The manifest's `maps[].derived_from`
lists the maps a map's links name, so a game can tell derived maps from sources without opening
them.

- A link resolves to exactly one note: the map named holds one note of `from.event`.
- A derived note never moves: where both maps share a `time_basis`, the source note has the same
  `sample` (and `time_ms`). A whole-song map (`grid`) can come from a pitched part's map
  (`measured`): the same sound, judged on its grid time in one and its measured time in the
  other.
- A derived hold does not outlast its source (the check `link_end` reports one that does).
- The exporter refuses a package whose links do not resolve or form a cycle. A reader that
  follows links MUST refuse a link that does not resolve, as the reference readers'
  `check_links()` / `checkLinks()` do.

Use: a band game can show which instrument a whole-song note belongs to; a kit note's piece
note says which piece map a player of `drums.kick.*` would also see.

Where the links come from: a canonical note's `from` (`{"chart", "event"}`, spec/FORMAT.md since
2e37ac3), translated from chart id to map id. Track C's derived charts (split_v1 with
`piece_charts` and `mix_rule`, the `v3_*` profiles) write it on every derived note: a
whole-song note names the note of its event in the instrument chart of the same tier, a kit
note the note of its event in the piece chart of the same tier (`m2m.backends.derive`). The
exporter makes no link of its own. (Before that, 1.1.0 inferred these links from the
derivation's rule, for charts that carried none.) The default profile derives nothing, so its
packages have no links.

On track C's charts of user song 1 (150 BPM) and user song 2 (track B's render), every derived
note is linked under each of the four rules: 1,871 whole-song and 1,610 kit notes on user song 1,
2,270 and 1,199 on the render (`docs/tracks/G.md`).

## Releases (1.1)

Releases are judged loosely: a hold counts as complete when released within a window around
`end_time_ms`. Every hold carries the suggested window, `release_window_ms: [early, late]`:

- the window is the larger of `parts[].release.base_ms` (100 ms) and
  `parts[].release.beat_fraction` (1/4) of the beat at the hold's end, plus the margin of the
  hold's kind of end (`end_kind`, below), rounded up to whole ms;
- `early` is at most the hold's length (a release before the hold starts is not a release);
- `late` stops at the next note on the hold's lane (0 when that note starts at the hold's end:
  its press is the release, the check `hold_release`).

**How accurate the ends are.** A hold's end is its sound's measured end, unless the selector
stopped it earlier. `end_kind` says which. `parts[].release.end_accuracy` gives, per kind
present in the part, track E's measurement (`docs/tracks/E.md`, "Ends at a loose tolerance"):
the test set, the pairs scored, the share of ends within 5, 10, 20, 50 and 100 ms of the true
end, the signed median error, and `margin_ms`, what the window adds for the chart's own error.

| `end_kind` | Length | Within 100 ms | Signed median | `margin_ms` |
|---|---|---|---|---|
| `kick` | a kick's length from the 808 it is one sound with (m2m.sustain 0.4.0) | 0.987 (808 set, 225 pairs) | −1.3 ms | 4.7 (the measured p95) |
| `808` | an 808 note on the bass stem (`lattice.bass808`) | 0.986 (808 set, 207) | −1.4 ms | 5 (96.6 % within 5 ms) |
| `bass_note` | a Basic Pitch bass note | 0.726 (Slakh test, 3,099); 0.763 (BabySlakh, 1,703) | +47.6; +35.2 ms | null |
| `cymbal` | a cymbal's ring-out (`lattice.ring`, off by default) | 0.930 (E-GMD, 845); 0.578 (Slakh test, 327) | −0.7; −9.1 ms | null |
| `selector` | stopped at the next note (a whole-song long note) | | | none: the next press is the release |
| (absent) | other lengths (Basic Pitch notes of guitar, piano, vocals, other; hi-hat ring-outs) | not measured | | none |

`margin_ms` is the measured 95th percentile, or the smallest tolerance holding at least 95 % of
the ends. It is null where no tolerance up to 100 ms does. No margin is added then, and the
window does not cover the chart's own error: a quarter of Basic Pitch bass ends are more than
100 ms off, mostly late. Judge those releases leniently (integration guide). The part's
`holds`, `holds_ended_by_selector` and `holds_unmeasured` count its maps' holds (every tier and
piece). A game may apply its own release rule from `parts[].release` instead of the per-hold
values.

## Band (1.1)

Several players can play one song together, each a different part; a single player plays any
one map. `band.slots[]` has one slot per part that can be played in a band:

| Field | Meaning |
|---|---|
| `part` | The part (`drums`, `bass`, `vocals`, ...). |
| `maps` | Every map of that part: a player in the slot plays any one of them, at any tier (the drum-piece maps included: one player per part). |
| `inputs` | How the part can be played: `buttons` always; `microphone` when the package has the part's pitch lines. An open list. |
| `microphone` | The pitch-line document a microphone player of the part is judged against, or `null`. |
| `stem` | The part's stem file in the package (`--stems`), to mute on a miss, or `null`. |

`not_in_band` lists parts that are not instruments of the band: `full` (the whole song: every
instrument at once) and `lead` (a pitched line from any stem, which doubles another part).
Every map of the package plays against the same audio clock, so any combination of slots stays
in sync by construction; the integration guide covers muting a missed part.

## Pitch lines (1.1)

For a microphone, the package carries the vocal part's pitch lines: a contour measured on the
separated vocal stem by an F0 tracker (CREPE tiny by default, or pYIN: `--pitch`), in
`pitch/vocals.json` (document `pitch`), listed in
`manifest.pitch[]` and named by the vocals band slot's `microphone`. It is a measurement,
not a selection: `time_basis` is always `measured`.

| Field | Meaning |
|---|---|
| `part` | `vocals`. |
| `unit` | `midi`: pitch as a fractional MIDI note number (69 = A4 = 440 Hz; one unit = 100 cents). |
| `sample_rate`, `hop_samples` | Frames are `hop_samples` apart: 441 at 44.1 kHz (10 ms) with the default tracker, CREPE tiny; 512 (11.6 ms) with pYIN. |
| `tracker` | `model` (`pitch.pyin`, `pitch.crepe`), `name`, `version`, `license`, `bias_ms` (the timing bias measured on synthetic singing and removed), `bias_status`. |
| `accuracy` | The tracker's measured accuracy (synthetic singing with an exact F0; RWC-P vocal stems against the AIST F0 annotations), for a game to size its tolerances. |
| `judging` | Suggested judging (integration guide, section 8): octave folding, a cents tolerance and a timing slack per tier, and the share of a phrase's voiced frames that earns full marks. Advisory. |
| `stats` | `phrases`, `frames`, `voiced_frames`, `voiced_ms`, `pitch_min`, `pitch_max`. |
| `phrases[]` | `start_ms`, `end_ms` (first and last voiced frame), `start_sample`, `end_sample`, `voiced_ms`, `pitch_min`, `pitch_max`, `frames`. |
| `phrases[].frames` | Columns of equal length, one entry per frame from the phrase's first to its last voiced frame: `sample` (exact, `hop_samples` apart), `time_ms` (rounded as every time), `pitch` (`null` where unvoiced), `voiced` (1 or 0), `confidence` (0 to 1, the tracker's). |

**Times.** A frame's `sample` is the centre of the tracker's analysis window, less the tracker's
calibrated bias. So a pitch heard at sample `s` is at `s` in the frames, within the tracker's
measured timing error. Columns rather than an object per frame keep the document small (a
three-minute song has about 18,000 frames).

**Voicing.** A frame is voiced when the tracker hears a pitch there and the stem is no quieter
than 45 dB under its loudest frame and 20 dB under the loudest frame within 5 s (which drops
reverb tails and backing vocals far under the singing around them); voiced runs shorter than
50 ms are dropped (consonants, bleed). Phrases join voiced runs closer than 250 ms and keep
those with at least 150 ms voiced: about one per sung line.

**What the lines follow.** The whole vocal stem: lead, harmonies and backing vocals, and
whatever the separator left in it. Where a backing vocal sings while the lead rests, the lines
follow the backing vocal; where two voices sing at once, the louder one, usually the lead.
The integration guide says how to judge so that this does not punish a singer.

A reader MUST refuse a pitch document whose columns differ in length, whose samples are not
`hop_samples` apart, whose times are not integers, or that has a pitch on an unvoiced frame (or
none on a voiced one), as the reference readers' `load_pitch()` / `loadPitch()` do.

## song.json

| Field | Meaning |
|---|---|
| `tempo.anchors` | The exact tempo map: `beat` (exact) and `sample` pairs, linear between consecutive anchors and extrapolated beyond the first and last (spec/FORMAT.md, "Beat to sample conversion"); `time_ms` for convenience. `kind`: `piecewise_constant` or `anchored_per_bar`. |
| `tempo.time_signatures` | `beat`, `numerator` (beats per bar), `denominator` (display), `time_ms`. The first is at beat 0 and also applies before it. |
| `timing_points[]` | Where tempo or metre change: `time_ms`, `sample`, `beat`, `bpm`, `beat_length_ms`, `meter`, `meter_denominator`. For scroll speed and beat lines; the first also applies before its time. `bpm` is derived from the anchors (a float, for display and scrolling); the anchors are authoritative. |
| `beats[]` | Every whole beat inside the audio: `time_ms`, `sample`, `beat`, `bar` (bar 0 starts at beat 0), `beat_in_bar` (0 on a downbeat). Draw beat lines from it, bar lines where `beat_in_bar` is 0. |
| `sections[]` | `id`, `label` (`intro`, `verse`, `chorus`, `build`, `drop`, `outro`, `silence`, ...), `start_ms`, `end_ms` (and samples, beats), `intensity` (0 to 1 within the song), `repeat_cluster` (sections with the same value repeat the same material). For lighting, backgrounds, events. Boundaries are on bar lines; the last may end after the audio. |
| `preview` | `start_ms`, `end_ms`, `source`: a window for the song-select screen, from the start of the most intense section (not the intro or outro), 20 s or to the end. |
| `energy` | Optional (needs the audio at export): loudness of the mix per `hop_ms` (100) window, 0 at `floor_db` (-60 dB) under the loudest window or quieter, 1 at the loudest. For visuals that pulse with the music. |

Example (`song_34`):

```json
"timing_points": [
  {"time_ms": 601, "sample": 26488, "beat": [0, 0, 1], "bpm": 138.0, "beat_length_ms": 434.782609, "meter": 3, "meter_denominator": 4}
],
"beats": [
  {"time_ms": 166, "sample": 7314, "beat": -1, "bar": -1, "beat_in_bar": 2},
  {"time_ms": 601, "sample": 26488, "beat": 0, "bar": 0, "beat_in_bar": 0},
  ...
```

## Integrity and provenance

- `manifest.files[]` lists every other file with its SHA-256; `maps[].sha256` repeats the
  map's, and `audio.sha256` the audio's. A writer MUST list every file of the package there
  (`m2m export` always has).
- `audio.pcm_sha256` identifies the timebase independently of the audio encoding.
- `provenance` leads back to the canonical chart (its SHA-256), the pipeline version and
  profile that wrote it, and every model with its licence. m2m's code is MIT; the models'
  weights and diffq keep their own licences (some non-commercial) and are fetched by
  `m2m setup`, not shipped with m2m ([README, Licences](../../README.md#licences)).
- Output is deterministic: the golden packages in `tests/fixtures/beatmap/` are reproduced
  byte for byte by the tests. There is no timestamp.

## Error handling

Every refusal is one error type (`BeatmapError` in both reference readers) whose message names
the file and, inside a map, the note (`maps/full.hard.json notes[3]: ...`). What a refusal
stops:

| Where the error is | The reader | The game may still |
|---|---|---|
| `manifest.json`: encoding, limits, version, header, a path, a duplicate id, a band slot or sync point | refuses the package | nothing: no part of the package is used |
| a map: checksum, encoding, limits, header, a note, a lane, the order | refuses that map when it loads it | list and play the other maps (song select reads only the manifest) |
| `song.json` | refuses the song document | play maps without beat lines or sections |
| pitch lines | refuses that part's pitch lines | play the part on buttons |
| a derived-from link | `check_links()` refuses the package's links | play each map alone |
| the audio's checksum | refuses the audio | play nothing: the times are only true of that audio |

A reader MUST NOT play a refused map or audio, or use part of a refused document as if the rest
were valid. Playability checks (`checks`, `warnings`) are observations of the exporter, not
errors: they never make a document invalid. A field a reader does not use (an optional field,
`ext`) is not checked beyond the encoding rules and limits.

## Security

A package may come from elsewhere: a reader treats every file of it as untrusted input.

- **Paths.** A reader MUST refuse a path that is empty, absolute, has a drive letter or a
  backslash, or has a `..` segment (Paths and ids), before it opens anything.
- **Symbolic links.** A reader of a package on a file system MUST NOT read a file whose real
  path, symbolic links resolved, is outside the package's directory (also resolved). A link
  inside the package that stays inside is allowed. `m2m export` writes no links (it copies the
  audio and stems).
- **Sizes.** The limits above; a reader SHOULD check a document's size before reading it.
- **Checksums before use.** A reader MUST check a file's bytes against the SHA-256 the
  manifest gives for it (`maps[].sha256`, `audio.sha256`, `pitch[].sha256`, or its `files[]`
  entry) before it uses the file, and refuse it on a mismatch. That covers the audio: the
  reference readers check it in `audio_path` / `verifyAudio()`. A checksum guards against a
  damaged or mismatched package, not against its author: a package's author can rewrite the
  checksums too. Audio supplied separately (`--audio none`) MUST decode to
  `audio.pcm_sha256` (`m2m audition` checks it).
- **Text is data.** Titles, ids, labels, warnings and `ext` are shown, never executed or
  interpreted as markup or paths without escaping. `preview.html` escapes every string it
  shows (since preview 1.0.1, which also escapes a map's note count).
- **A future container.** If packages are ever zipped (Optional extensions), the same path and
  link rules apply to every entry name.

## Conformance

A reader conforms when it reads every `ok` case and refuses every `reject` case of
`tests/fixtures/beatmap/conformance.json` at its `stage`. Both reference readers do: the Python
`src/m2m/beatmap/loader.py` (`tests/test_beatmap.py`) and the TypeScript
`docs/formats/m2m-beatmap/reference/typescript/` (`conformance.test.ts`, run by
`tests/test_beatmap_ts.py`).

- An `ok` case: load the manifest and every map, reproduce each map's `core_sha256` (SHA-256 of
  one line per note, `"<time_ms> <lane> <type> <end_time_ms or ->\n"`), and from 1.1 the
  `links` a reader finds, the `pitch` phrases and frames per part, and each part's `sync` point.
- A `reject` case: fail at its `stage` (`manifest`; `map`, loading the map it names; `pitch`;
  `links`; from 1.2 `audio`, checking the audio's checksum) for its `reason`.

Every MUST of this file is pinned by a case or a test:

| Requirement | Reject cases (`reason`) or test |
|---|---|
| Format name, `document`; another major version; a malformed `format_version` | `wrong_format` (`format`), `future_major`, `version_malformed` (`version`) |
| A later minor read, unknown fields and `ext` ignored | `future_minor` (`ok`) |
| Note `type` closed; times, lanes and ends integers; holds with an end; lanes in range | `unknown_note_type` (`note_type`), `fractional_time` (`integer`), `hold_without_end` (`hold_end`), `lane_out_of_range` (`lane`) |
| UTF-8 without a byte order mark, no unpaired surrogate, unique member names | `byte_order_mark`, `not_utf8`, `unpaired_surrogate`, `duplicate_member` (`encoding`) |
| Finite numbers; integers within 2^53 - 1 | `nan`, `overflow`, `big_integer` (`number`) |
| String and nesting limits | `long_string`, `deep_nesting` (`limit`) |
| Document size and notes per map (too large for fixtures) | `tests/test_beatmap.py::test_limits_too_large_for_fixtures`; the TypeScript test "limits too large for fixtures" |
| Notes in time order | `out_of_order` (`order`) |
| Canonical beats | `beat_not_canonical` (`beat`) |
| Unique map ids | `duplicate_map_id` (`duplicate`) |
| Paths stay in the package; no symbolic link out of it | `path_escape` (`path`), `symlink_escape` (`symlink`) |
| Checksums before use: maps, the audio | `bad_checksum`, `audio_checksum` (`checksum`); `tests/test_beatmap.py::test_audio_checksum_verified_before_use` |
| Band slots name maps; pitch-line frames; links resolve; sync points agree | `band_unknown_map` (`band`), `pitch_unvoiced_with_pitch` (`pitch`), `dangling_link` (`link`), `sync_mismatch` (`sync`) |
| The exporter writes nothing a reader refuses | `tests/test_beatmap.py::test_exporter_refuses_to_break_the_limits`; every golden package is an `ok` case |
| Schemas and their copies agree; the field reference matches the schemas | `tests/test_beatmap.py`, `tests/test_schemadoc.py` |

## Optional extensions (not in 1.2.0)

Weighed and left out for now, cheapest first; each can come as a minor version.

| Extension | Why not yet |
|---|---|
| A single-file container (`.m2mpkg`, a zip of the directory) | Trivial to add when the game wants one download per song; a directory is easier to inspect while the game is being written. |
| Per-part energy curves from the stems | Needs the stems at export; the mix curve covers lighting first. |
| Per-note hit sounds or keysounds (BMS style) | Would need audio slices per event; stems already allow muting a part on a miss. |
| Lane layouts for whole-song maps (by piece or pitch) | Assigning lanes is a selection decision for the selector (it would change the canonical charts), not for an exporter. |
| Scroll-speed changes and visual effects | No source in the pipeline; the canonical format reserves them for a later version. |
| Notes with no sound (human charts) | Reserved in the canonical format; nothing produces them. |
| Lossy audio (OGG) | Re-encoding may shift time (encoder delay) or change the sample rate; ship lossless and convert inside the game if needed, checking the delay. |

## Precedents

What the format took from existing games (their formats, not their content):

| Game | Convention | Taken or not |
|---|---|---|
| osu! (`.osu` v14) | Hit-object times in integer ms from the start of the audio; `AudioLeadIn` (silence before the audio) and `PreviewTime` in ms; timing points with `beatLength` in ms and a meter; mania holds `x,y,time,type,hitSound,endTime:hitSample` with the column `floor(x * columns / 512)`; OverallDifficulty sets hit windows. | Integer ms note times, preview, timing points with beat length and meter. Lanes as integers, not positions. Hit windows as advisory data, not a difficulty knob. |
| StepMania (`.sm`) | Notes as rows of a measure (up to 192 per measure), times derived from `#BPMS` and `#OFFSET` (seconds; the time of beat 0); hold heads and tails as note types; `#SAMPLESTART`, difficulty names with a numeric meter. | Difficulty name plus number; exact beats kept beside times. Not taken: times derived from an offset and BPMs (rounded BPMs drift; our anchors are exact). |
| Clone Hero (`.chart`) | Ticks at a resolution (192 per beat), tempos in thousandths of BPM in `[SyncTrack]`, drums as kick 0 and pads 1 to 4/5 with cymbal markers (66, 67, 68); one section per instrument and difficulty (`[ExpertDrums]`). | One map per instrument and difficulty; a kit's lane order with kick 0. Not taken: tick grids (quantise everything). |
| Beat Saber (v4) | `Info.dat` plus one file per difficulty and an audio data file whose `bpmData` maps start/end sample indices (`si`, `ei`) to start/end beats (`sb`, `eb`), with `songSampleCount`, `songFrequency` and `lufsData` loudness regions; semantic `version` per file. | A manifest plus a file per map; a tempo map anchored to sample indices (as our canonical anchors); a loudness curve; a semantic version per document. |
| BMS | Keysounds per note, `#PLAYLEVEL`, `#DIFFICULTY` 1 to 5, `#TOTAL` gauge, `#RANK` judge. | Not taken: keysounds (an extension above). |
| Rock Band / Rock Band Network authoring | Per-instrument parts with four difficulties as reductions of expert; drums on kit pads; fret lanes follow the melodic contour, re-mapped per section. | The split selector already follows these; the package keeps them (`subset_of`, `drum_kit`, `pitch_rank`). |

Sources: [osu! file format](https://osu.ppy.sh/wiki/osu!_File_Formats/Osu_(file_format)),
[Beat Saber audio data (BSMG wiki)](https://bsmg.wiki/mapping/map-format/audio.html),
[.chart drums (GuitarGame_ChartFormats)](https://thenathannator.github.io/GuitarGame_ChartFormats/Chart-File-Formats/chart-format/Tracks/Drums),
[the StepMania format](https://eve-ning.github.io/website-jekyll/vsrg/2020/05/18/the-stepmania-format.html),
Rock Band Network: `docs/tracks/SPLIT/research.md`.

## Changelog

- **1.2.0** (2026-12-16): no new field; the format stated so that a reader can be written from
  this text alone. Versioning first, with patch rules and the reader's behaviour per case; RFC
  2119 keywords; the JSON encoding, limits, ordering and uniqueness, error handling, security
  and conformance sections; the field reference (`m2m-beatmap-fields.md`); `format_version`
  without leading zeros in the schemas. The notes' order is stated as the exporter has always
  written it (by exact time, then lane: 1.1 said "by time, then lane", which notes a fraction
  of a millisecond apart do not follow). New checks a reader makes, each **minor**: it refuses
  only documents no m2m writer produced, so every package exported since 1.0.0 still loads (all
  104 packages on the development machine, 64 of 1.0.0 and 40 of 1.1.0, load with the 1.2
  readers), and a 1.1 reader reads 1.2 packages:

  | New reader check | 1.1 readers | Why minor |
  |---|---|---|
  | byte order mark refused | Python refused it ("not JSON"); TypeScript accepted it (TextDecoder drops it) | no writer wrote one; the readers now agree |
  | repeated member names refused | both accepted (last value wins) | the exporter's JSON cannot repeat a name |
  | unpaired surrogates refused | both accepted | the exporter encodes its text as UTF-8, which cannot carry one |
  | `NaN`, `Infinity`, overflow refused | Python accepted `NaN`; TypeScript refused it | the exporter refuses non-finite numbers (`jsonio.rounded`) |
  | integers beyond 2^53 - 1 refused | both accepted (TypeScript rounded them) | times and samples of real audio are below 2^43 |
  | limits (document, notes, strings, nesting) | none | largest document written: 640 KB |
  | `time_ms` never decreases | not checked | the exporter sorts by exact sample |
  | canonical beats | not checked | beats come from exact fractions |
  | unique map ids, map files and `files[]` entries | not checked (the last entry won) | ids are built from part, piece and tier |
  | malformed `format_version` (`1.2`, `1.02.0`) | Python and TypeScript read the major only | every writer wrote `1.y.0` |
  | symbolic links out of the package | followed | the exporter copies files |
  | the audio's checksum before use | not checked | the exporter writes it from the copied bytes |

- **1.1.0** (2026-12-11): derived-from links (`notes[].from`, `maps[].derived_from`, the check
  `link_end`), from canonical links or track C's derived charts; exported drum-piece charts,
  canonical or the selector's own (`source.piece_chart`); suggested release windows with the
  measured accuracy of hold ends (`notes[].release_window_ms`, `notes[].end_kind`,
  `parts[].release`); the sync point per part (`parts[].sync`, `timing.sync_per_part`; a
  `lead` note's `part`); band slots (`band`); pitch lines for a microphone (`pitch[]`, the
  `pitch` document). All optional: a 1.0 reader reads 1.1 packages.
- **1.0.0** (2026-12-10): first version.
