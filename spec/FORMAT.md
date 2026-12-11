# m2m canonical chart format, version 0.1

The pipeline's only output contract. One JSON document per song, written next to the
canonical audio file it refers to.

- Structure: `canonical-chart.schema.json` (JSON Schema 2020-12).
- Arithmetic rules: this file, enforced by `validate_chart.py`.
- Worked example: `example.chart.json` (hand-built, validates).
- Tests that pin the contract: `test_validate_chart.py`.

Status: this format is a design proposal from the research report, not an existing
standard. Its precedents are listed in `research/report.md`, section "Emit a superset
format".

## Design rules

1. **Two times per event, never one.** Every event stores a measured audio time
   (`sample`) and an exact musical position (`beat`). Neither is derived from the other
   at read time. The difference is stored as `residual_samples`.
2. **Audio time is an integer sample index** into one canonical PCM file identified by
   hash. Sample 0 of that file is the origin. Seconds are `sample / sample_rate`.
3. **Musical time is an exact rational**, never a float.
4. **The tempo map is a list of anchors**, pairs of (beat, sample). Tempo is derived
   from anchors. No BPM number in the file is authoritative.
5. **Events are a lattice; charts are selections.** Stages 1 to 4 fill `events`. Stage 5
   writes `charts`, whose notes reference events by id. A selector never invents or
   moves a time.
6. **Quantisation happens only on export** to another game's format. This file is never
   quantised.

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

### `audio`

| Field | Meaning |
|---|---|
| `canonical_file` | Lossless file written by stage 0 (FLAC). The game must play this file, or audio that decodes to the same samples. |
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

## Invariants checked by `validate_chart.py`

| Id | Rule |
|---|---|
| I1 | Every beat is in canonical form. |
| I2 | Anchors strictly increase in beat and in sample. |
| I3 | First time signature is at beat 0; later ones increase and start on a bar line. |
| I4 | Sections have unique ids, are ordered, non-empty, non-overlapping, and bounded by bar lines. |
| I5 | Event ids are unique; events are sorted by `(sample, id)`; samples lie inside the audio; `source` exists in provenance; `cymbal` is only on events of class `cymbal`. |
| I6 | `beat` is a multiple of `1/snap_divisor`. |
| I7 | `residual_samples` equals `sample - grid_sample(beat)` exactly. |
| I8 | `beat` is the nearest grid position at that divisor; `on_grid` agrees with the tolerance when one is given; `end_beat` is after `beat`. |
| I9 | Chart ids are unique; `(instrument, piece, tier)` is unique; notes reference existing events and are in time order; holds have a later `end_beat`; `(event, lane)` is unique; `selector` exists in provenance; the events of a stem's chart (`instrument` other than `lead`), merged ones included, are on that stem; a `piece` chart is a drums chart and its events, merged ones included, are of that class (a `ride` chart's: `cymbal`, each named `ride` by its `cymbal` field); lanes are below `lanes.count`; `from` names another chart of the file with exactly one note of `from.event`, which is the note's `event` or one of its `merged_events`; a derived hold comes from a hold and its `end_beat` is not after the source's; links between charts form no cycle. |

## Changing the format

The format is the contract between parallel work streams. Change it only on `main`,
bump the version string, update schema, validator, example and tests together, and
tell every open branch to rebase.
