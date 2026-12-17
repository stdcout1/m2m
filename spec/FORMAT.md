# m2m canonical chart format, version 1.0

The pipeline's only output contract. One JSON document per song, written next to the
canonical audio file it refers to.

- Structure: `canonical-chart.schema.json` (JSON Schema 2020-12).
- Every field's type, units, range, and whether it is required or nullable: `FIELDS.md`,
  generated from the schema.
- Arithmetic rules: this file, enforced by `validate_chart.py`.
- Worked example: `example.chart.json` (hand-built, validates).
- Tests that pin the contract: `test_validate_chart.py` ("Conformance", below).

Status: this format is a design proposal from the research report, not an existing
standard. Its precedents are listed in `research/report.md`, section "Emit a superset
format".

## Conventions

The key words MUST, MUST NOT, REQUIRED, SHALL, SHALL NOT, SHOULD, SHOULD NOT, RECOMMENDED,
MAY and OPTIONAL are to be read as described in RFC 2119 and RFC 8174 when, and only when,
they appear in all capitals.

- A **writer** is a program that produces a chart document (the pipeline's stage 5, the
  synthetic dataset generators).
- A **reader** is a program that consumes one (the exporter, the benchmark, a game).
- The **validator** is `validate_chart.py`, the reference reader. `m2m validate` runs its
  port, `src/m2m/validate.py`, which reports the same errors.
- To **refuse** a document is to treat it as invalid: use no part of it and report why.

## Versioning

**Identifier.** A document names its format and version in the root member `format`:
`m2m-chart/<major>.<minor>`, both decimal integers without leading zeros. This file
specifies `m2m-chart/1.0`.

**`m2m-chart/0.1` is 1.0.** Version 1.0 declared the content of 0.1 stable without changing
it. A document whose `format` is `m2m-chart/0.1` is a 1.0 document, and readers MUST accept
it as one. Writers SHOULD write `m2m-chart/1.0`. m2m writes it in everything a user receives
(`m2m run`'s chart, this file's example, the beatmap golden fixtures). Its dataset writers
(`m2m synth`'s Tier A truth, the Tier B truth builders) keep `m2m-chart/0.1`, so that the
datasets' bytes, and with them the benchmark's item lists, do not change.

**What a version change means.**
- A **minor** version (1.0 to 1.1) only adds: an OPTIONAL member, or a value of an open
  vocabulary (`class`, section `label`, `lanes.scheme`). Every 1.0 document is a valid 1.1
  document, and a 1.0 reader can use a 1.1 document by ignoring what it does not know.
- A **major** version (1.x to 2.0) is anything else: a member removed, renamed, made
  REQUIRED or given a new meaning; a value added to a closed enumeration (`stem`, `type`,
  `time_basis`, `timing_source`, `sync_convention.reference`); a new invariant that an
  existing document could fail.
- There is no patch level in the identifier. A correction of this text that changes no
  document's validity is recorded in the changelog only.

**What a reader does with `format`.**

| `format` | Reader behaviour |
|---|---|
| `m2m-chart/1.0` or `m2m-chart/0.1` | Read it with every rule of this file. A member this file does not define is an error (the schema's objects are closed). |
| `m2m-chart/1.<minor>`, minor above the reader's own | MUST read it. MUST ignore members it does not know, anywhere in the document, and MUST still apply every rule it knows to the members it knows. |
| any other major (`m2m-chart/2.0`), `m2m-chart/0.<n>` other than 0.1, or anything else | MUST refuse it (rule V1). |

There is no extension member in 1.0: data of another program belongs in another file. The
free-form objects `validation` (keys other than those listed) and `charts[].stats` take
any members.

## JSON encoding

A chart document is an I-JSON text (RFC 7493):

- J1. It MUST be UTF-8 without a byte order mark, and one JSON value (RFC 8259). Member names
  within an object MUST be unique, and no string or member name may hold an unpaired surrogate
  (`"\ud800"`). Readers MUST refuse a document with a byte order mark, invalid UTF-8, a
  repeated member name (parsers otherwise disagree on which value wins) or an unpaired
  surrogate.
- J2. Every number MUST be finite. `NaN`, `Infinity` and `-Infinity` are not JSON, and a
  number too large for an IEEE 754 double (`1e400`) is not finite: readers MUST refuse them.
- J3. Every integer MUST lie within -(2^53 - 1) to 2^53 - 1, where it is exact in an IEEE
  754 double. As in JSON Schema, an integer is any number without a fractional part: `1.0` is
  the integer 1. Writers SHOULD write integers without a fraction or exponent.
- Exact values are never floats. A musical position is a rational in canonical form (Beat
  values); a time is an integer sample index. The only floats are measurements and scores
  (`strength`, `confidence`, `bias_ms`, `level`, `validation`), which no rule computes with.
- The order of members within an object carries no meaning. The order of array elements
  does where this file says so (Ordering and uniqueness).

## Limits

| Rule | Limit | A reader |
|---|---|---|
| L1 | A document is at most 256 MiB (2^28 bytes). | MUST refuse a larger one, and MAY do so without parsing it (the validator does). |
| L2 | A string or member name is at most 65,536 bytes in UTF-8. | MUST refuse a document with a longer one. |
| L3 | Arrays and objects nest at most 64 deep (the document itself is depth 1). | MUST refuse a deeper document. |
| L4 | At most 1,000,000 events, and 1,000,000 notes in one chart. | MUST refuse a document with more. |

- Every integer is within the range of J3. This bounds sample indices, beat numerators and
  denominators, divisors and lanes.
- `audio.sample_rate` is at least 8000 Hz, `audio.num_samples` at least 1, and every event's
  `sample` lies inside the audio (I5).
- The limits bound the memory and time a reader spends on a document from elsewhere, far
  above what the pipeline writes: over the 5,736 charts on the development machine the longest
  string is 573 bytes, the most events 10,636 and the most notes in a chart 2,472.

## Beat values

`[whole, numerator, denominator]`, value `whole + numerator/denominator`.

Canonical form is mandatory so equal beats are equal arrays:
`0 <= numerator < denominator`, `gcd(numerator, denominator) = 1`, and
`numerator = 0` implies `denominator = 1`. `whole` may be negative: beat -0.5 is
`[-1, 1, 2]`.

Beat 0 is the first downbeat of the music. Anything before it (pickup notes, a count-in)
has a negative beat.

## Beat to sample conversion (normative)

Anchors `(b_0, s_0) ... (b_n, s_n)` are strictly increasing in both fields, `n >= 1`.

For a beat `x`, pick segment `i` with `b_i <= x < b_(i+1)`; use segment 0 when
`x < b_0` and segment `n-1` when `x >= b_n` (extrapolation).

```
sample_exact(x) = s_i + (x - b_i) * (s_(i+1) - s_i) / (b_(i+1) - b_i)    exact rational
grid_sample(x)  = round_half_even(sample_exact(x))                       integer
```

The inverse `beat_exact(s)` uses the same segments, chosen by sample.

Derived tempo of a segment, for display only:
`bpm_i = 60 * sample_rate * (b_(i+1) - b_i) / (s_(i+1) - s_i)`.

`validate_chart.py` contains the reference implementation (`TempoMap`). Use exact
rational arithmetic (`fractions.Fraction`); do not reimplement with floats.

Anchor samples are integers, so a fitted tempo is represented to within half a sample
(about 11 microseconds at 44.1 kHz) at each anchor. That is far below the accuracy
budget and removes rounded-BPM drift.

## Snapping an event to the grid

For an event at `sample` with `snap_divisor = d` (subdivisions per beat):

- `beat` is the multiple of `1/d` whose `grid_sample` is nearest to `sample`
  (ties go to the earlier position);
- `residual_samples = sample - grid_sample(beat)`; positive means the sound is late;
- `on_grid` is true when `|residual_samples|` is within the pipeline's snap tolerance.

Every event gets a `beat`, even when `on_grid` is false. A consumer that wants only
grid-aligned notes filters on `on_grid`.

Choosing `d` is the pipeline's job (handoff, stage 3). The format accepts any `d >= 1`.

## Bars

`time_signatures[k].numerator` is the number of map beats per bar. `denominator` is for
display. The first entry is at beat 0. A later entry must start on a bar line of the
previous one. Before beat 0 the first time signature extends backwards.

Section boundaries must lie on bar lines.

## Fields

`FIELDS.md` lists every field with its type, units, range or values, whether it is
REQUIRED, whether it may be null, and its default. A field without a default that is absent
means what its row below says.

### `audio`

| Field | Meaning |
|---|---|
| `canonical_file` | Lossless file written by stage 0 (FLAC), relative to the chart file's directory and inside it: `/` between segments, no empty, `.` or `..` segment, no leading `/`, no backslash, NUL or drive letter (Security). `audio.flac` beside a run's chart, `00_audio/audio.flac` in a work directory. The game must play this file, or audio that decodes to the same samples. |
| `pcm_sha256` | SHA-256 of the PCM as interleaved signed 16-bit little-endian samples. |
| `sample_rate`, `channels`, `num_samples` | Of the canonical file. `num_samples` is frames per channel. |
| `source` | Original input: file name, hash of its bytes, codec, decoder with exact version, decode command. |

### `sync_convention`

States what point of a sound a `sample` marks. `reference` is one of
`onset_strength_peak`, `attack_start`, `perceptual_attack`. `bias_ms` is any constant
shift deliberately applied on top. Human charting communities disagree by several
milliseconds on this convention, so it is recorded, not assumed.
`per_instrument` (optional) overrides `reference` and `bias_ms` for the named chart
instruments, e.g. vocals timed at the vowel onset (`perceptual_attack`) in a chart whose
other instruments mark the attack start.

### `tempo_map`

| Field | Meaning |
|---|---|
| `kind` | `piecewise_constant` (one anchor pair per constant-tempo span) or `anchored_per_bar` (an anchor on every bar line, for music without steady tempo). |
| `anchors` | See conversion above. Optional `display_bpm` string per anchor. |
| `time_signatures` | See Bars. |
| `confidence`, `warnings` | Optional. |

### `sections`

Ordered, non-overlapping. `start_beat` inclusive, `end_beat` exclusive.

| Field | Meaning |
|---|---|
| `label` | Free text. Recommended: `intro`, `verse`, `pre-chorus`, `chorus`, `bridge`, `inst`, `build`, `drop`, `breakdown`, `outro`, `silence`. |
| `repeat_cluster` | Same non-null value means same musical material. |
| `intensity` | 0 to 1, relative within the song. |
| `raw_start_sample` | The model's boundary before snapping to a bar line. |

### `events`

Sorted by `(sample, id)`. Ids are unique and stable within a file.

| Field | Meaning |
|---|---|
| `sample` | Refined attack time. |
| `raw_sample` | The detector's time before refinement, after its calibrated bias was removed. |
| `beat`, `snap_divisor`, `residual_samples`, `on_grid` | See Snapping. |
| `duration_samples`, `end_beat` | Optional, for sustained sounds. |
| `stem` | `mix`, `drums`, `bass`, `vocals`, `other`, `guitar`, `piano`. |
| `class` | Recommended: `kick`, `snare`, `hihat`, `tom`, `cymbal` (drums); `note` (pitched); `vocal_note`; `onset` (generic). |
| `pitch_midi` | Optional. |
| `cymbal` | Optional, on `cymbal` events only: the hit's piece, `crash` or `ride` (the drum detector names one `cymbal` class; the lattice names each hit). Absent: not named, played as a crash. |
| `strength` | 0 to 1, loudness or accent of the event relative to its stem. |
| `confidence` | 0 to 1, that the event exists. |
| `timing_confidence` | 0 to 1, that `sample` is right. |
| `timing_source` | Which signal fixed `sample`: `mixture`, `stem`, or `detector` (no refinement possible). |
| `source` | Key into `provenance.models`. |

### `charts`

One entry per difficulty tier, and per instrument when the file holds split charts.

| Field | Meaning |
|---|---|
| `instrument` | Optional. The part the chart plays: a stem name (`drums`, `bass`, `vocals`, `other`, `guitar`, `piano`) or `lead` (the most salient pitched line, from any pitched stem). Absent: the whole song. Notes of a stem's chart follow events of that stem. |
| `tier`, `level` | Name and numeric difficulty. The scale belongs to the selector. Tiers are ordered by `level` within one instrument. |
| `piece` | Optional, with `instrument` `drums` only: the chart plays one kit piece (`kick`, `snare`, `hihat`, `ride`, `tom`, `cymbal`), chosen for that piece by its own selection. Its notes follow drum events of that class; a `ride` chart's follow `cymbal` events named rides (`cymbal: ride`), and a `cymbal` chart's the other cymbal hits (crashes, and hits not named). Absent: the whole kit. |
| `lanes` | Optional. How `notes[].lane` is assigned: `{"count": n, "scheme": name}`. Schemes: `drum_kit` (kick 0, snare 1, hihat 2, tom 3, cymbal 4), `pitch_rank` (lane order follows pitch within a window of bars; the same pitch keeps its lane in the window), `keys` (a keyboard's keys left to right, with no fixed meaning per lane, as osu!mania or StepMania plays them; a whole-song chart). In a `keys` chart a chord is several notes on one event: the first plays the event (and the position's other sounds it keeps in `merged_events`); each further note is on another lane and plays the sounds in its own `merged_events`, at the event's time. |
| `time_basis` | `grid`: judge against the event's `beat`. `measured`: judge against its `sample`. |
| `selector` | Key into `provenance.models`. |
| `notes[].event` | Id of the event the note follows. |
| `notes[].type` | `tap` or `hold`. Holds need `end_beat`. |
| `notes[].lane` | `null` until a game defines lanes. |
| `notes[].merged_events` | Optional: other events at the same grid position this note stands for. |
| `notes[].from` | Optional: the note this one was derived from, `{"chart": id, "event": id}`: the note of that event in another chart of the file. A whole-song note names its instrument note; a whole-kit note names its piece note. Links are one way: a source names nothing back, and no chart reaches itself through them. |

Notes are in time order. `(event, lane)` is unique within a chart. `(instrument, piece,
tier)` is unique within a file. Tiers are ordered by `level` within one instrument and piece.

A derived note never moves and never outlasts its source: `from.event` is the note's own
`event` or one of its `merged_events`, and a derived hold comes from a hold and ends no later
than it. Derivation chooses among the source's notes; it creates no time (invariant 2).

Reserved for a later version: notes with no supporting event (human charts contain
some), scroll and visual effects, lane geometry, curved paths.

### `provenance`

`pipeline` names the code version and the profile (one backend per stage) that produced
the file. `models` lists every backend that contributed, with its licence and the
timing bias that was measured and removed.

### `validation`

Stage 6 results. Known keys: `global_offset_ms`, `residual_ms.{median_abs,p95_abs,p99_abs}`,
`warnings`. Other keys are allowed.

## Ordering and uniqueness

Where order matters it is total, so two writers given the same content write the same
arrays:

| Array | Order | Unique |
|---|---|---|
| `tempo_map.anchors` | strictly increasing in beat and in sample (I2) | beats and samples |
| `tempo_map.time_signatures` | strictly increasing in beat, the first at beat 0 (I3) | beats |
| `sections` | by `start_beat`, non-overlapping (I4) | `id` |
| `events` | by `(sample, id)` (I5) | `id` |
| `charts` | any | `id`; `(instrument, piece, tier)` (I9) |
| `charts[].notes` | by their event's `sample` (I9) | `(event, lane)` (I9) |

Ids are compared as exact strings (no case folding or Unicode normalisation).

## Invariants checked by `validate_chart.py`

| Id | Rule |
|---|---|
| V1 | `format` names a version this validator reads: `m2m-chart/0.1` or `m2m-chart/1.<minor>`. |
| J1 | UTF-8 without a byte order mark, one JSON value, unique member names (on the file's bytes); no unpaired surrogate in a string or member name. |
| J2 | Every number is finite (no `NaN`, `Infinity`). |
| J3 | Every integer lies within -(2^53 - 1) to 2^53 - 1. |
| L1 | The file is at most 256 MiB. |
| L2 | Every string and member name is at most 65,536 bytes in UTF-8. |
| L3 | Arrays and objects nest at most 64 deep. |
| L4 | At most 1,000,000 events, and 1,000,000 notes per chart. |
| schema | The document matches `canonical-chart.schema.json` (with every object open to unknown members for a later 1.x). |
| I1 | Every beat is in canonical form. |
| I2 | Anchors strictly increase in beat and in sample. |
| I3 | First time signature is at beat 0; later ones increase and start on a bar line. |
| I4 | Sections have unique ids, are ordered, non-empty, non-overlapping, and bounded by bar lines. |
| I5 | Event ids are unique; events are sorted by `(sample, id)`; samples lie inside the audio; `source` exists in provenance; `cymbal` is only on events of class `cymbal`. |
| I6 | `beat` is a multiple of `1/snap_divisor`. |
| I7 | `residual_samples` equals `sample - grid_sample(beat)` exactly. |
| I8 | `beat` is the nearest grid position at that divisor; `on_grid` agrees with the tolerance when one is given; `end_beat` is after `beat`. |
| I9 | Chart ids are unique; `(instrument, piece, tier)` is unique; notes reference existing events and are in time order; holds have a later `end_beat`; `(event, lane)` is unique; `selector` exists in provenance; the events of a stem's chart (`instrument` other than `lead`), merged ones included, are on that stem; a `piece` chart is a drums chart and its events, merged ones included, are of that class (a `ride` chart's: `cymbal`, each named `ride` by its `cymbal` field); lanes are below `lanes.count`; `from` names another chart of the file with exactly one note of `from.event`, which is the note's `event` or one of its `merged_events`; a derived hold comes from a hold and its `end_beat` is not after the source's; links between charts form no cycle. |

## Error handling

- A reader MUST refuse a document that breaks any MUST of this file. It MUST NOT use part
  of a refused document (a chart, a tempo map) as if the rest were valid.
- The validator checks in order: L1 and J1 on the bytes, then V1, then the values (J1's
  surrogates, J2, J3, L2 to L4), then the schema, then I1 to I9. A failed layer stops the later ones, which assume it holds. Each
  error is one line, `<rule> <JSON path>: <message>`, on stderr; the exit status is 1 when any
  file fails and 0 when every file is valid.
- `validation.warnings` and `tempo_map.warnings` are the writer's observations about the
  music (low tempo confidence, off-grid events). They are not errors and never make a
  document invalid.

## Security

A chart may come from elsewhere: a reader treats it as untrusted data.

- `audio.canonical_file` MUST be a relative path that stays inside the chart file's
  directory (the schema's pattern). A reader MUST resolve it against that directory only, and
  MUST NOT open a file that resolves outside it, through a symbolic link included.
- Before it uses the audio with the chart's times, a reader MUST verify that the decoded PCM
  hashes to `audio.pcm_sha256`, and refuse the pair if it does not: the times are only true of
  that PCM. `m2m export` and `m2m audition` do.
- Text fields are data. `audio.source.decode_command` records how stage 0 decoded the input;
  a reader MUST NOT execute it. Labels, ids and notes MUST NOT be interpreted as markup or
  paths without escaping.
- L1 to L4 and J3 bound the memory and time a reader needs to parse and check a document.

## Conformance

A reader conforms when it refuses every document the validator refuses, for the same rule.
The validator, the schema, the example and the tests below are the conformance suite; each
MUST of this file is pinned by a test:

| Requirement | Test |
|---|---|
| V1, the 0.1 alias, later minors read, unknown majors refused | `test_validate_chart.py::test_version_identifiers` |
| A later minor's unknown members ignored; its known rules still applied | `test_validate_chart.py::test_a_later_minor_is_read_without_its_new_members` |
| A member 1.0 does not define is refused in a 1.0 document | `test_validate_chart.py::test_violations_are_caught` (`schema`) |
| J1: byte order mark, invalid UTF-8, repeated member names, not JSON | `test_validate_chart.py::test_encoding_rules` |
| J2: NaN, Infinity, overflow | `test_validate_chart.py::test_numbers_are_finite` |
| J3: integer range | `test_validate_chart.py::test_integers_are_exact_in_a_double` |
| L1: size limit | `test_validate_chart.py::test_size_limit` |
| J1's surrogates; L2 to L4: strings, nesting, events and notes | `test_validate_chart.py::test_value_limits` |
| `canonical_file` stays inside the chart's directory | `test_validate_chart.py::test_canonical_file_stays_inside` |
| I1 to I9 | `test_validate_chart.py::test_violations_are_caught` and the tests after it |
| The audio's PCM verified before use | `tests/test_chart_contract.py::test_export_refuses_audio_of_another_pcm` |
| The port reports what the validator reports | `tests/test_timebase_port.py` |
| `FIELDS.md` matches the schema | `tests/test_chart_contract.py::test_fields_reference_matches_the_schema` |

## Changing the format

The format is the contract between parallel work streams. Change it only on `main`, decide
minor or major by the rules of Versioning, bump the version string, update schema,
validator, port, `FIELDS.md` (`python -m m2m.schemadoc --write`), example, tests and the
changelog together, and tell every open branch to rebase.

## Changelog

- **1.0** (2026-12-16): the content of 0.1, declared stable; the versioning rules apply from
  1.0 on (0.x promised nothing). New: versioning and the reader's behaviour per version; the
  JSON encoding (J1 to J3) and the limits (L1 to L4) as validator rules; `audio.canonical_file`
  restricted to a relative path inside the chart's directory; ordering and uniqueness in one table; error handling,
  security and conformance sections; the field reference (`FIELDS.md`). The new rules refuse
  only documents no m2m writer produced: every chart in the repository's fixtures, the shared
  datasets and the work directories that 0.1 accepted passes them (docs/tracks/N.md).
  `m2m-chart/0.1` remains a name of 1.0. `m2m run` writes 1.0; dataset truth stays 0.1.
- **0.1** (2026-12-06): first version.
