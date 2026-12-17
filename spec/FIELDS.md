# m2m-chart field reference

Every field of an `m2m-chart` 1.0 document, generated from `canonical-chart.schema.json` by `python -m m2m.schemadoc --write` (a test keeps this file and the schema in step). The meaning of each field and the rules between fields are in [FORMAT.md](FORMAT.md). Units: samples are PCM frame indices into the canonical audio from frame 0; beats are exact `[whole, numerator, denominator]` values (FORMAT.md, "Beat values"). Every integer lies within +-(2^53 - 1) (J3), every string is at most 65,536 bytes in UTF-8 (L2). Default "absent": the field has no default value, and its absence means what FORMAT.md says.

## Chart document

| Field | Type | Units | Range or values | Required | Nullable | Default |
|---|---|---|---|---|---|---|
| `format` | string |  | pattern `^m2m-chart/(0\.1\|1\.(0\|[1-9][0-9]*))$` | yes | no |  |
| `comment` | string |  |  | no | no | absent |
| `audio` | object |  |  | yes | no |  |
| `audio.canonical_file` | string |  | pattern `^(?![A-Za-z]:)(?!\.{1,2}(/\|$))(?!.*/\.{1,2}(/\|$))(?!.*//)(?!.*/$)[^/\\\x00][^\\\x00]*$` | yes | no |  |
| `audio.pcm_sha256` | string |  | pattern `^[0-9a-f]{64}$` | yes | no |  |
| `audio.sample_rate` | integer | Hz | >= 8000 | yes | no |  |
| `audio.channels` | integer | channels | >= 1 | yes | no |  |
| `audio.num_samples` | integer | samples per channel | >= 1 | yes | no |  |
| `audio.source` | object |  |  | yes | no |  |
| `audio.source.filename` | string |  |  | yes | no |  |
| `audio.source.sha256` | string |  | pattern `^[0-9a-f]{64}$` | yes | no |  |
| `audio.source.codec` | string |  |  | no | no | absent |
| `audio.source.decoder` | string |  |  | yes | no |  |
| `audio.source.decode_command` | string |  |  | no | no | absent |
| `sync_convention` | object |  |  | yes | no |  |
| `sync_convention.reference` | string |  | `"onset_strength_peak"`, `"attack_start"`, `"perceptual_attack"` | yes | no |  |
| `sync_convention.bias_ms` | number | ms |  | yes | no |  |
| `sync_convention.note` | string |  |  | no | no | absent |
| `sync_convention.per_instrument` | object of object |  |  | no | no | absent |
| `sync_convention.per_instrument.<key>.reference` | string |  | `"onset_strength_peak"`, `"attack_start"`, `"perceptual_attack"` | yes | no |  |
| `sync_convention.per_instrument.<key>.bias_ms` | number | ms |  | yes | no |  |
| `sync_convention.per_instrument.<key>.note` | string |  |  | no | no | absent |
| `tempo_map` | object |  |  | yes | no |  |
| `tempo_map.kind` | string |  | `"piecewise_constant"`, `"anchored_per_bar"` | yes | no |  |
| `tempo_map.anchors` | array of object |  | >= 2 items | yes | no |  |
| `tempo_map.anchors[].beat` | beat `[whole, numerator, denominator]` | beats | canonical: 0 <= numerator < denominator, in lowest terms | yes | no |  |
| `tempo_map.anchors[].sample` | integer | samples (PCM frames from sample 0) | +-9007199254740991 (2^53 - 1) | yes | no |  |
| `tempo_map.anchors[].display_bpm` | string | beats per minute (text) |  | no | no | absent |
| `tempo_map.time_signatures` | array of object |  | >= 1 items | yes | no |  |
| `tempo_map.time_signatures[].beat` | beat `[whole, numerator, denominator]` | beats | canonical: 0 <= numerator < denominator, in lowest terms | yes | no |  |
| `tempo_map.time_signatures[].numerator` | integer | beats per bar | >= 1 | yes | no |  |
| `tempo_map.time_signatures[].denominator` | integer |  | `1`, `2`, `4`, `8`, `16` | yes | no |  |
| `tempo_map.confidence` | number | 0 to 1 | 0 to 1 | no | no | absent |
| `tempo_map.warnings` | array of string |  |  | no | no | absent |
| `sections` | array of object |  |  | yes | no |  |
| `sections[].id` | string |  | length >= 1 | yes | no |  |
| `sections[].start_beat` | beat `[whole, numerator, denominator]` | beats | canonical: 0 <= numerator < denominator, in lowest terms | yes | no |  |
| `sections[].end_beat` | beat `[whole, numerator, denominator]` | beats | canonical: 0 <= numerator < denominator, in lowest terms | yes | no |  |
| `sections[].label` | string |  |  | yes | no |  |
| `sections[].label_source` | string |  |  | no | no | absent |
| `sections[].repeat_cluster` | string |  |  | no | yes | absent |
| `sections[].intensity` | number | 0 to 1 | 0 to 1 | no | no | absent |
| `sections[].confidence` | number | 0 to 1 | 0 to 1 | no | no | absent |
| `sections[].raw_start_sample` | integer | samples (PCM frames from sample 0) | +-9007199254740991 (2^53 - 1) | no | no | absent |
| `events` | array of object |  |  | yes | no |  |
| `events[].id` | string |  | length >= 1 | yes | no |  |
| `events[].sample` | integer | samples (PCM frames from sample 0) | >= 0 | yes | no |  |
| `events[].raw_sample` | integer | samples (PCM frames from sample 0) | +-9007199254740991 (2^53 - 1) | yes | no |  |
| `events[].beat` | beat `[whole, numerator, denominator]` | beats | canonical: 0 <= numerator < denominator, in lowest terms | yes | no |  |
| `events[].snap_divisor` | integer | subdivisions per beat | >= 1 | yes | no |  |
| `events[].residual_samples` | integer | samples | +-9007199254740991 (2^53 - 1) | yes | no |  |
| `events[].on_grid` | boolean |  |  | yes | no |  |
| `events[].duration_samples` | integer | samples | >= 0 | no | no | absent |
| `events[].end_beat` | beat `[whole, numerator, denominator]` | beats | canonical: 0 <= numerator < denominator, in lowest terms | no | no | absent |
| `events[].stem` | string |  | `"mix"`, `"drums"`, `"bass"`, `"vocals"`, `"other"`, `"guitar"`, `"piano"` | yes | no |  |
| `events[].class` | string |  | length >= 1 | yes | no |  |
| `events[].pitch_midi` | integer | MIDI note number | 0 to 127 | no | no | absent |
| `events[].cymbal` | string |  | `"crash"`, `"ride"` | no | no | absent |
| `events[].strength` | number | 0 to 1 | 0 to 1 | yes | no |  |
| `events[].confidence` | number | 0 to 1 | 0 to 1 | yes | no |  |
| `events[].timing_confidence` | number | 0 to 1 | 0 to 1 | yes | no |  |
| `events[].timing_source` | string |  | `"mixture"`, `"stem"`, `"detector"` | yes | no |  |
| `events[].source` | string |  |  | yes | no |  |
| `charts` | array of object |  |  | yes | no |  |
| `charts[].id` | string |  | length >= 1 | yes | no |  |
| `charts[].instrument` | string |  | `"drums"`, `"bass"`, `"vocals"`, `"other"`, `"guitar"`, `"piano"`, `"lead"` | no | no | absent |
| `charts[].piece` | string |  | `"kick"`, `"snare"`, `"hihat"`, `"ride"`, `"tom"`, `"cymbal"` | no | no | absent |
| `charts[].lanes` | object |  |  | no | no | absent |
| `charts[].lanes.count` | integer | count | >= 1 | yes | no |  |
| `charts[].lanes.scheme` | string |  | length >= 1 | yes | no |  |
| `charts[].tier` | string |  |  | yes | no |  |
| `charts[].level` | number | selector's scale |  | yes | no |  |
| `charts[].time_basis` | string |  | `"grid"`, `"measured"` | yes | no |  |
| `charts[].selector` | string |  |  | yes | no |  |
| `charts[].notes` | array of object |  |  | yes | no |  |
| `charts[].notes[].event` | string |  |  | yes | no |  |
| `charts[].notes[].type` | string |  | `"tap"`, `"hold"` | yes | no |  |
| `charts[].notes[].end_beat` | beat `[whole, numerator, denominator]` | beats | canonical: 0 <= numerator < denominator, in lowest terms | no | no | absent |
| `charts[].notes[].lane` | integer | lane index | >= 0 | yes | yes |  |
| `charts[].notes[].merged_events` | array of string |  |  | no | no | absent |
| `charts[].notes[].from` | object |  |  | no | no | absent |
| `charts[].notes[].from.chart` | string |  |  | yes | no |  |
| `charts[].notes[].from.event` | string |  |  | yes | no |  |
| `charts[].stats` | object |  |  | no | no | absent |
| `provenance` | object |  |  | yes | no |  |
| `provenance.pipeline` | object |  |  | yes | no |  |
| `provenance.pipeline.name` | string |  |  | yes | no |  |
| `provenance.pipeline.version` | string |  |  | yes | no |  |
| `provenance.pipeline.git_sha` | string |  |  | no | no | absent |
| `provenance.pipeline.profile` | string |  |  | yes | no |  |
| `provenance.pipeline.config_sha256` | string |  | pattern `^[0-9a-f]{64}$` | no | no | absent |
| `provenance.models` | object of object |  |  | yes | no |  |
| `provenance.models.<key>.name` | string |  |  | yes | no |  |
| `provenance.models.<key>.version` | string |  |  | yes | no |  |
| `provenance.models.<key>.role` | string |  |  | yes | no |  |
| `provenance.models.<key>.license` | string |  |  | yes | no |  |
| `provenance.models.<key>.weights_sha256` | string |  | pattern `^[0-9a-f]{64}$` | no | no | absent |
| `provenance.models.<key>.bias_samples` | number | samples |  | no | no | absent |
| `provenance.created_utc` | string |  |  | no | no | absent |
| `validation` | object |  |  | no | no | absent |
| `validation.global_offset_ms` | number | ms |  | no | no | absent |
| `validation.residual_ms` | object |  |  | no | no | absent |
| `validation.residual_ms.median_abs` | number |  |  | no | no | absent |
| `validation.residual_ms.p95_abs` | number |  |  | no | no | absent |
| `validation.residual_ms.p99_abs` | number |  |  | no | no | absent |
| `validation.warnings` | array of string |  |  | no | no | absent |
