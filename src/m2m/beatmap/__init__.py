"""m2m-beatmap: the game export (track G; docs/formats/m2m-beatmap.md).

A beatmap package is what the human's own game loads: a manifest, one JSON file per map
(per instrument and tier, per drum piece and tier, and the whole song's tiers), a song file
with the tempo, beat grid and sections, and the canonical audio. It is exported from the
canonical chart (spec/FORMAT.md), which stays the pipeline's only output contract.

Invariant 4 puts the only quantisation here: each note's time is the canonical sample a
consumer judges it against (the chart's time basis), converted once to integer milliseconds
by round half to even. The exact sample index and the exact beat travel beside it.
Invariant 2: the exporter never moves a time or invents a note; a drum-piece map is a filter
of its kit map, unless the
canonical chart has drum-piece charts of its own.

Modules: `export` (chart -> package), `checks` (playability warnings and map statistics),
`loader` (the standalone reference reader, stdlib only), `schema` (the JSON Schemas);
tools to check a package: `audition` (a map as a click overlay), `preview` (preview.html).
"""

FORMAT = "m2m-beatmap"
FORMAT_VERSION = "1.2.0"
EXPORTER = "m2m.beatmap"
# 1.0.0: first version (format 1.0.0).
# 1.1.0: format 1.1.0: pitch lines and phrases for a microphone, band slots, derived-from
#        links, release windows; drum-piece charts exported as maps.
# 1.2.0: format 1.2.0: no new field; every document checked against the reader's encoding
#        rules and limits before it is written.
EXPORTER_VERSION = "1.2.0"
