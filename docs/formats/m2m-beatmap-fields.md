# m2m-beatmap field reference

Every field of the four documents of an `m2m-beatmap` package, generated from the schemas in `docs/formats/m2m-beatmap/` by `python -m m2m.schemadoc --write` (a test keeps this file and the schemas in step). The meaning of each field is in [m2m-beatmap.md](m2m-beatmap.md). Units: `ms` are integer milliseconds from the first PCM frame of the audio; samples are PCM frame indices from frame 0. Beats are exact `[whole, numerator, denominator]` values in canonical form. Every integer lies within +-(2^53 - 1), and every string is at most 65,536 bytes in UTF-8 (m2m-beatmap.md, "Limits"). Default "absent": the field has no default value, and its absence means what m2m-beatmap.md says. `ext` objects (extensions) are allowed on every document and note and are not listed.

## manifest.json (`document: manifest`)

| Field | Type | Units | Range or values | Required | Nullable | Default |
|---|---|---|---|---|---|---|
| `format` | string |  | `"m2m-beatmap"` | yes | no |  |
| `format_version` | string |  | pattern `^1\.(0\|[1-9][0-9]*)\.(0\|[1-9][0-9]*)$` | yes | no |  |
| `document` | string |  | `"manifest"` | yes | no |  |
| `ext` | object |  | keys match `^[a-z0-9-]+(\.[a-z0-9-]+)+$` | no | no | absent |
| `song` | object |  |  | yes | no |  |
| `song.title` | string |  |  | yes | no |  |
| `song.artist` | string |  |  | no | yes | absent |
| `song.duration_ms` | integer | ms | +-9007199254740991 (2^53 - 1) | yes | no |  |
| `song.source_file` | string |  |  | no | yes | absent |
| `song.source_sha256` | string or any |  | pattern `^[0-9a-f]{64}$` | no | yes | absent |
| `audio` | object |  |  | yes | no |  |
| `audio.file` | string |  |  | yes | yes |  |
| `audio.encoding` | string |  |  | no | yes | absent |
| `audio.sample_rate` | integer | Hz | >= 1 | yes | no |  |
| `audio.channels` | integer | channels | >= 1 | no | no | absent |
| `audio.num_samples` | integer | samples per channel | >= 0 | yes | no |  |
| `audio.duration_ms` | integer | ms | +-9007199254740991 (2^53 - 1) | no | no | absent |
| `audio.pcm_sha256` | string |  | pattern `^[0-9a-f]{64}$` | yes | no |  |
| `audio.sha256` | string or any |  | pattern `^[0-9a-f]{64}$` | no | yes | absent |
| `timing` | object |  |  | yes | no |  |
| `timing.unit` | string |  | `"ms"` | yes | no |  |
| `timing.origin` | string |  |  | yes | no |  |
| `timing.rounding` | string |  |  | yes | no |  |
| `timing.max_rounding_error_ms` | number | ms |  | yes | no |  |
| `timing.measured` | object |  |  | no | no | absent |
| `timing.measured.times` | integer | count | >= 0 | no | no | absent |
| `timing.measured.max_error_ms` | number | ms | >= 0 | no | no | absent |
| `timing.measured.within_ms` | object of number |  |  | no | no | absent |
| `timing.sync_reference` | string |  |  | no | yes | absent |
| `timing.sync_bias_ms` | number | ms |  | no | no | absent |
| `timing.sync_per_part` | object of object |  |  | no | no | absent |
| `timing.sync_per_part.<key>.reference` | string |  |  | yes | yes |  |
| `timing.sync_per_part.<key>.bias_ms` | number | ms |  | yes | no |  |
| `timing.sync_per_part.<key>.note` | string |  |  | no | no | absent |
| `song_file` | string |  |  | no | no | absent |
| `parts` | array of object |  |  | no | no | absent |
| `parts[].id` | string |  |  | yes | no |  |
| `parts[].tiers` | array of string |  |  | no | no | absent |
| `parts[].pieces` | array of string |  |  | no | no | absent |
| `parts[].timing_p95_ms` | number | ms |  | no | no | absent |
| `parts[].timing_measured` | boolean |  |  | no | no | absent |
| `parts[].hit_windows_ms` | object of integer |  |  | no | no | absent |
| `parts[].stem` | string |  |  | no | yes | absent |
| `parts[].release` | object |  |  | no | no | absent |
| `parts[].release.base_ms` | integer | ms | >= 0 | yes | no |  |
| `parts[].release.beat_fraction` | array of integer | beats | 2 items | yes | no |  |
| `parts[].release.holds` | integer | count | >= 0 | no | no | absent |
| `parts[].release.end_accuracy` | array of object |  |  | no | no | absent |
| `parts[].release.end_accuracy[].kind` | string |  |  | yes | no |  |
| `parts[].release.end_accuracy[].holds` | integer | count | >= 0 | yes | no |  |
| `parts[].release.end_accuracy[].lengths` | string |  |  | no | no | absent |
| `parts[].release.end_accuracy[].margin_ms` | number | ms | >= 0 | yes | yes |  |
| `parts[].release.end_accuracy[].measured` | array of object |  |  | yes | no |  |
| `parts[].release.end_accuracy[].measured[].set` | string |  |  | yes | no |  |
| `parts[].release.end_accuracy[].measured[].pairs` | integer | count | >= 0 | yes | no |  |
| `parts[].release.end_accuracy[].measured[].end_within_ms` | object of number |  |  | yes | no |  |
| `parts[].release.end_accuracy[].measured[].end_err_signed_median_ms` | number | ms |  | yes | no |  |
| `parts[].release.end_accuracy[].measured[].end_err_p95_ms` | number | ms | >= 0 | no | no | absent |
| `parts[].release.holds_ended_by_selector` | integer | count | >= 0 | no | no | absent |
| `parts[].release.holds_unmeasured` | integer | count | >= 0 | no | no | absent |
| `parts[].release.end_accuracy_source` | string |  |  | no | yes | absent |
| `parts[].sync` | object |  |  | no | no | absent |
| `parts[].sync.reference` | string |  |  | yes | yes |  |
| `parts[].sync.bias_ms` | number | ms |  | yes | no |  |
| `parts[].sync.note` | string |  |  | no | no | absent |
| `maps` | array of object |  |  | yes | no |  |
| `maps[].id` | string |  |  | yes | no |  |
| `maps[].file` | string |  |  | yes | no |  |
| `maps[].sha256` | string |  | pattern `^[0-9a-f]{64}$` | no | no | absent |
| `maps[].part` | string |  |  | yes | no |  |
| `maps[].piece` | string |  |  | no | yes | absent |
| `maps[].tier` | string |  |  | yes | no |  |
| `maps[].level` | number | selector's scale |  | yes | no |  |
| `maps[].difficulty_index` | integer | rank from 0 | >= 0 | no | no | absent |
| `maps[].lane_count` | integer | lanes | >= 1 | yes | no |  |
| `maps[].time_basis` | string |  | `"grid"`, `"measured"` | no | no | absent |
| `maps[].notes` | integer | count | >= 0 | yes | no |  |
| `maps[].holds` | integer | count | >= 0 | no | no | absent |
| `maps[].nps` | number | notes per second |  | no | no | absent |
| `maps[].peak_nps` | number | notes per second |  | no | no | absent |
| `maps[].subset_of` | string |  |  | no | yes | absent |
| `maps[].same_as` | string |  |  | no | yes | absent |
| `maps[].checks` | object of integer |  |  | no | no | absent |
| `maps[].derived_from` | array of string |  |  | no | no | absent |
| `band` | object |  |  | no | no | absent |
| `band.slots` | array of object |  |  | no | no | absent |
| `band.slots[].part` | string |  |  | yes | no |  |
| `band.slots[].maps` | array of string |  |  | yes | no |  |
| `band.slots[].inputs` | array of string |  |  | no | no | absent |
| `band.slots[].microphone` | string |  |  | no | yes | absent |
| `band.slots[].stem` | string |  |  | no | yes | absent |
| `band.not_in_band` | array of string |  |  | no | no | absent |
| `pitch` | array of object |  |  | no | no | absent |
| `pitch[].part` | string |  |  | yes | no |  |
| `pitch[].file` | string |  |  | yes | no |  |
| `pitch[].sha256` | string |  | pattern `^[0-9a-f]{64}$` | no | no | absent |
| `pitch[].tracker` | string |  |  | no | no | absent |
| `pitch[].phrases` | integer | count | >= 0 | no | no | absent |
| `pitch[].voiced_ms` | number | ms | >= 0 | no | no | absent |
| `stems` | array of object |  |  | no | no | absent |
| `stems[].part` | string |  |  | yes | no |  |
| `stems[].charted` | boolean |  |  | no | no | absent |
| `stems[].file` | string |  |  | yes | no |  |
| `stems[].sha256` | string |  | pattern `^[0-9a-f]{64}$` | no | no | absent |
| `stems[].pcm_sha256` | string |  | pattern `^[0-9a-f]{64}$` | no | no | absent |
| `stems[].separator` | string |  |  | no | yes | absent |
| `stems[].energy` | boolean |  |  | no | yes | absent |
| `files` | array of object |  |  | no | no | absent |
| `files[].file` | string |  |  | yes | no |  |
| `files[].sha256` | string |  | pattern `^[0-9a-f]{64}$` | yes | no |  |
| `files[].bytes` | integer | bytes | >= 0 | no | no | absent |
| `provenance` | object |  |  | no | no | absent |
| `provenance.canonical_chart` | object |  |  | no | no | absent |
| `provenance.pipeline` | object |  |  | no | no | absent |
| `provenance.models` | object |  |  | no | no | absent |
| `provenance.exporter` | object |  |  | no | no | absent |
| `warnings` | array of string |  |  | no | no | absent |

## Map documents (`document: map`)

| Field | Type | Units | Range or values | Required | Nullable | Default |
|---|---|---|---|---|---|---|
| `format` | string |  | `"m2m-beatmap"` | yes | no |  |
| `format_version` | string |  | pattern `^1\.(0\|[1-9][0-9]*)\.(0\|[1-9][0-9]*)$` | yes | no |  |
| `document` | string |  | `"map"` | yes | no |  |
| `ext` | object |  | keys match `^[a-z0-9-]+(\.[a-z0-9-]+)+$` | no | no | absent |
| `id` | string |  |  | yes | no |  |
| `part` | string |  |  | yes | no |  |
| `piece` | string |  |  | no | yes | absent |
| `tier` | string |  |  | yes | no |  |
| `level` | number | selector's scale |  | yes | no |  |
| `difficulty_index` | integer | rank from 0 | >= 0 | no | no | absent |
| `time_basis` | string |  | `"grid"`, `"measured"` | no | no | absent |
| `lanes` | object |  |  | yes | no |  |
| `lanes.count` | integer | count | >= 1 | yes | no |  |
| `lanes.scheme` | string |  |  | yes | no |  |
| `lanes.names` | array of string |  |  | no | no | absent |
| `source` | object |  |  | no | no | absent |
| `source.chart` | string |  |  | no | no | absent |
| `source.selector` | string |  |  | no | no | absent |
| `source.filter` | object |  |  | no | no | absent |
| `source.piece_chart` | string |  |  | no | no | absent |
| `stats` | object |  |  | no | no | absent |
| `stats.notes` | integer | count | >= 0 | no | no | absent |
| `stats.taps` | integer | count | >= 0 | no | no | absent |
| `stats.holds` | integer | count | >= 0 | no | no | absent |
| `stats.chords` | integer | count | >= 0 | no | no | absent |
| `stats.lanes_used` | integer | count | >= 0 | no | no | absent |
| `stats.first_ms` | integer | ms | +-9007199254740991 (2^53 - 1) | no | yes | absent |
| `stats.last_ms` | integer | ms | +-9007199254740991 (2^53 - 1) | no | yes | absent |
| `stats.nps` | number | notes per second |  | no | no | absent |
| `stats.peak_nps` | number | notes per second |  | no | no | absent |
| `stats.min_lane_gap_ms` | number | ms |  | no | yes | absent |
| `stats.hold_ms` | number | ms |  | no | no | absent |
| `stats.density` | object |  |  | no | no | absent |
| `stats.density.window_ms` | integer | ms | >= 1 | yes | no |  |
| `stats.density.counts` | array of integer |  |  | yes | no |  |
| `checks` | array of object |  |  | no | no | absent |
| `checks[].check` | string |  |  | yes | no |  |
| `checks[].severity` | string |  | `"warning"`, `"info"` | yes | no |  |
| `checks[].count` | integer | count | >= 1 | yes | no |  |
| `checks[].detail` | string |  |  | no | no | absent |
| `checks[].examples` | array of object |  |  | no | no | absent |
| `notes` | array of object |  |  | yes | no |  |
| `notes[].time_ms` | integer | ms | +-9007199254740991 (2^53 - 1) | yes | no |  |
| `notes[].lane` | integer | lane index | >= 0 | yes | no |  |
| `notes[].type` | string |  | `"tap"`, `"hold"` | yes | no |  |
| `notes[].end_time_ms` | integer | ms | +-9007199254740991 (2^53 - 1) | no | no | absent |
| `notes[].sample` | integer | samples (PCM frames from sample 0) | +-9007199254740991 (2^53 - 1) | no | no | absent |
| `notes[].end_sample` | integer | samples (PCM frames from sample 0) | +-9007199254740991 (2^53 - 1) | no | no | absent |
| `notes[].beat` | beat `[whole, numerator, denominator]` | beats | canonical: 0 <= numerator < denominator, in lowest terms | no | no | absent |
| `notes[].end_beat` | beat `[whole, numerator, denominator]` | beats | canonical: 0 <= numerator < denominator, in lowest terms | no | no | absent |
| `notes[].event` | string |  |  | no | no | absent |
| `notes[].part` | string |  |  | no | no | absent |
| `notes[].piece` | string |  | `"kick"`, `"snare"`, `"hihat"`, `"ride"`, `"tom"`, `"cymbal"` | no | no | absent |
| `notes[].pitch` | number | MIDI note number |  | no | no | absent |
| `notes[].strength` | number | 0 to 1 | 0 to 1 | no | no | absent |
| `notes[].confidence` | number | 0 to 1 | 0 to 1 | no | no | absent |
| `notes[].timing_confidence` | number | 0 to 1 | 0 to 1 | no | no | absent |
| `notes[].on_grid` | boolean |  |  | no | no | absent |
| `notes[].merged` | array of string |  |  | no | no | absent |
| `notes[].from` | object |  |  | no | no | absent |
| `notes[].from.map` | string |  |  | yes | no |  |
| `notes[].from.event` | string |  |  | yes | no |  |
| `notes[].release_window_ms` | array of integer | ms | 2 items | no | no | absent |
| `notes[].end_kind` | string |  |  | no | no | absent |
| `notes[].ext` | object |  | keys match `^[a-z0-9-]+(\.[a-z0-9-]+)+$` | no | no | absent |

## song.json (`document: song`)

| Field | Type | Units | Range or values | Required | Nullable | Default |
|---|---|---|---|---|---|---|
| `format` | string |  | `"m2m-beatmap"` | yes | no |  |
| `format_version` | string |  | pattern `^1\.(0\|[1-9][0-9]*)\.(0\|[1-9][0-9]*)$` | yes | no |  |
| `document` | string |  | `"song"` | yes | no |  |
| `ext` | object |  | keys match `^[a-z0-9-]+(\.[a-z0-9-]+)+$` | no | no | absent |
| `tempo` | object |  |  | yes | no |  |
| `tempo.kind` | string |  |  | yes | no |  |
| `tempo.anchors` | array of object |  | >= 2 items | yes | no |  |
| `tempo.anchors[].beat` | beat `[whole, numerator, denominator]` | beats | canonical: 0 <= numerator < denominator, in lowest terms | yes | no |  |
| `tempo.anchors[].sample` | integer | samples (PCM frames from sample 0) | +-9007199254740991 (2^53 - 1) | yes | no |  |
| `tempo.anchors[].time_ms` | integer | ms | +-9007199254740991 (2^53 - 1) | yes | no |  |
| `tempo.time_signatures` | array of object |  | >= 1 items | yes | no |  |
| `tempo.time_signatures[].beat` | beat `[whole, numerator, denominator]` | beats | canonical: 0 <= numerator < denominator, in lowest terms | yes | no |  |
| `tempo.time_signatures[].numerator` | integer | beats per bar | >= 1 | yes | no |  |
| `tempo.time_signatures[].denominator` | integer |  | >= 1 | yes | no |  |
| `tempo.time_signatures[].time_ms` | integer | ms | +-9007199254740991 (2^53 - 1) | no | no | absent |
| `tempo.confidence` | number | 0 to 1 |  | no | yes | absent |
| `timing_points` | array of object |  | >= 1 items | yes | no |  |
| `timing_points[].time_ms` | integer | ms | +-9007199254740991 (2^53 - 1) | yes | no |  |
| `timing_points[].sample` | integer | samples (PCM frames from sample 0) | +-9007199254740991 (2^53 - 1) | no | no | absent |
| `timing_points[].beat` | beat `[whole, numerator, denominator]` | beats | canonical: 0 <= numerator < denominator, in lowest terms | no | no | absent |
| `timing_points[].bpm` | number | beats per minute | > 0 | yes | no |  |
| `timing_points[].beat_length_ms` | number | ms per beat | > 0 | yes | no |  |
| `timing_points[].meter` | integer | beats per bar | >= 1 | yes | no |  |
| `timing_points[].meter_denominator` | integer |  | >= 1 | no | no | absent |
| `sections` | array of object |  |  | no | no | absent |
| `sections[].id` | string |  |  | yes | no |  |
| `sections[].label` | string |  |  | no | yes | absent |
| `sections[].start_ms` | integer | ms | +-9007199254740991 (2^53 - 1) | yes | no |  |
| `sections[].end_ms` | integer | ms | +-9007199254740991 (2^53 - 1) | yes | no |  |
| `sections[].start_sample` | integer | samples (PCM frames from sample 0) | +-9007199254740991 (2^53 - 1) | no | no | absent |
| `sections[].end_sample` | integer | samples (PCM frames from sample 0) | +-9007199254740991 (2^53 - 1) | no | no | absent |
| `sections[].start_beat` | beat `[whole, numerator, denominator]` | beats | canonical: 0 <= numerator < denominator, in lowest terms | no | no | absent |
| `sections[].end_beat` | beat `[whole, numerator, denominator]` | beats | canonical: 0 <= numerator < denominator, in lowest terms | no | no | absent |
| `sections[].intensity` | number | 0 to 1 | 0 to 1 | no | yes | absent |
| `sections[].repeat_cluster` | string |  |  | no | yes | absent |
| `preview` | object |  |  | no | no | absent |
| `preview.start_ms` | integer | ms | +-9007199254740991 (2^53 - 1) | yes | no |  |
| `preview.end_ms` | integer | ms | +-9007199254740991 (2^53 - 1) | yes | no |  |
| `preview.source` | string |  |  | no | no | absent |
| `beats` | array of object |  |  | yes | no |  |
| `beats[].time_ms` | integer | ms | +-9007199254740991 (2^53 - 1) | yes | no |  |
| `beats[].sample` | integer | samples (PCM frames from sample 0) | +-9007199254740991 (2^53 - 1) | no | no | absent |
| `beats[].beat` | integer | beats | +-9007199254740991 (2^53 - 1) | yes | no |  |
| `beats[].bar` | integer | bars from bar 0 | +-9007199254740991 (2^53 - 1) | yes | no |  |
| `beats[].beat_in_bar` | integer | beats from the bar line | >= 0 | yes | no |  |
| `energy` | object |  |  | no | no | absent |
| `energy.hop_ms` | integer | ms | >= 1 | yes | no |  |
| `energy.floor_db` | number | dB |  | no | no | absent |
| `energy.reference` | string |  |  | no | no | absent |
| `energy.values` | array of number |  |  | yes | no |  |

## Pitch lines (`document: pitch`)

| Field | Type | Units | Range or values | Required | Nullable | Default |
|---|---|---|---|---|---|---|
| `format` | string |  | `"m2m-beatmap"` | yes | no |  |
| `format_version` | string |  | pattern `^1\.(0\|[1-9][0-9]*)\.(0\|[1-9][0-9]*)$` | yes | no |  |
| `document` | string |  | `"pitch"` | yes | no |  |
| `ext` | object |  | keys match `^[a-z0-9-]+(\.[a-z0-9-]+)+$` | no | no | absent |
| `part` | string |  |  | yes | no |  |
| `unit` | string |  | `"midi"` | yes | no |  |
| `time_basis` | string |  | `"measured"` | no | no | absent |
| `sample_rate` | integer | Hz | >= 1 | yes | no |  |
| `hop_samples` | integer | samples | >= 1 | yes | no |  |
| `tracker` | object |  |  | no | no | absent |
| `tracker.model` | string |  |  | no | no | absent |
| `tracker.name` | string |  |  | no | no | absent |
| `tracker.version` | string |  |  | no | yes | absent |
| `tracker.license` | string |  |  | no | yes | absent |
| `tracker.bias_ms` | number | ms |  | no | no | absent |
| `tracker.bias_status` | string |  |  | no | no | absent |
| `accuracy` | object |  |  | no | yes | absent |
| `judging` | object |  |  | no | yes | absent |
| `stats` | object |  |  | no | no | absent |
| `phrases` | array of object |  |  | yes | no |  |
| `phrases[].start_ms` | integer | ms | +-9007199254740991 (2^53 - 1) | yes | no |  |
| `phrases[].end_ms` | integer | ms | +-9007199254740991 (2^53 - 1) | yes | no |  |
| `phrases[].start_sample` | integer | samples (PCM frames from sample 0) | +-9007199254740991 (2^53 - 1) | yes | no |  |
| `phrases[].end_sample` | integer | samples (PCM frames from sample 0) | +-9007199254740991 (2^53 - 1) | yes | no |  |
| `phrases[].voiced_ms` | number | ms | >= 0 | no | no | absent |
| `phrases[].pitch_min` | number | MIDI note number |  | no | no | absent |
| `phrases[].pitch_max` | number | MIDI note number |  | no | no | absent |
| `phrases[].frames` | object |  |  | yes | no |  |
| `phrases[].frames.sample` | array of integer | samples (PCM frames from sample 0) |  | yes | no |  |
| `phrases[].frames.time_ms` | array of integer | ms |  | yes | no |  |
| `phrases[].frames.pitch` | array of number | MIDI note number |  | yes | no |  |
| `phrases[].frames.voiced` | array of integer |  |  | yes | no |  |
| `phrases[].frames.confidence` | array of number | 0 to 1 |  | no | no | absent |
| `phrases[].ext` | object |  | keys match `^[a-z0-9-]+(\.[a-z0-9-]+)+$` | no | no | absent |
