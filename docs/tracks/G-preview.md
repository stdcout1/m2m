# Track G sub-task: preview tooling for beatmap packages (`track-g-preview`)

Two tools let the human check an exported package map by map, the per-drum-piece maps
included: by ear (`m2m audition` on a package) and by eye and ear (`preview.html`). Both only
display and sound the package's times. They never move or invent a note.

## What was built

**`m2m audition PKG --map ID [--out FILE] [--mode mix|split] [--audio FILE]`**
(`src/m2m/beatmap/audition.py`)
- Renders one map as a click overlay, by default to `PKG/audition_<id>.flac`. Given a
  `chart.json`, `m2m audition` behaves exactly as before.
- It uses the same sound as the chart audition. `m2m.audition.render` was split into
  `overlay()` and `write_mix()`, and both paths call them. Seven chart renders were
  byte-identical before and after the split.
- A note sounds at its `sample` and a hold ends at its `end_sample`. A map exported with
  `--detail core` has only milliseconds, so the note sounds at round-half-even of
  `time_ms * sr / 1000`, within 0.5 ms of the exact sample.
- A note is accented when it is a downbeat. With a `beat`, that means the beat lies on a bar
  line of song.json's time signatures (the chart audition's rule). Without one, the note must be
  within 12 ms of a song.json beat with `beat_in_bar` 0. 12 ms is the pipeline's on-grid
  tolerance.
- It refuses a package without audio unless `--audio FILE` is given. It also refuses any audio
  whose decoded PCM differs from `audio.pcm_sha256`, or whose rate or length differs from the
  manifest's.

**`m2m preview PKG [--out FILE]`** and **`m2m export ... --preview`**
(`src/m2m/beatmap/preview.py`, `preview.js`, `preview_template.html`)
- Writes one HTML file, `PKG/preview.html` by default.
  - It needs no network, CDN or build step, and opens from disk.
  - It embeds the manifest, song.json and every map's notes as compact rows, plus one shared
    event table.
  - Output is deterministic.
  - The page is about 150 KB for a 28 s song and 450 KB for a 132 s one (about 36 bytes per
    note), so roughly 1 MB for a 4-minute song.
- The page has:
  - a map picker: a grid of part or piece by tier, with notes, nps and check badges;
  - map info: tier, time basis, lanes, stats, `subset_of`, `same_as`, source and hit windows;
  - the checks, each with clickable example times;
  - a note highway with one column per named lane. Taps are bars and holds run to their
    release. Beat and bar lines (with bar numbers) and section labels come from song.json.
    Off-grid notes have a dashed outline and weaker notes are fainter. Hovering a note shows its
    detail, and clicking it seeks there.
  - an overview strip to click or drag-seek. It shows sections, loudness, the map's density and
    the song-select preview window.
  - play, pause and seek controls, the time, bar and beat, section and BPM;
  - optional note clicks and hold tones, with the same sounds and levels as `m2m audition`;
  - keys: space, arrows, `[` `]` (step tier), C, H, P;
  - `#map.id` in the URL to pick a map.
- `m2m export` (and `m2m run --export`) also regenerates a `preview.html` that an earlier export
  left in the directory, so the page never shows old maps.

## Sync accuracy

Browsers refuse `fetch`/XHR of a `file://` page's neighbours. They also mute a `file://` audio
element routed into Web Audio (cross-origin). Only audio the user hands over can be decoded.
The page therefore has two clocks and says which one it is using (a header badge and the Sync
panel):

| Mode | When | Clicks vs music |
|---|---|---|
| audio element ("approximate") | default when opened from disk | Clicks run on Web Audio, scheduled from the element's reported position. These are two clocks with different output latencies, and the element updates its position coarsely. Expect an unknown offset of up to tens of ms, with jitter. The page says to use this mode to check which notes a map plays, not their timing. |
| decoded Web Audio ("sample-accurate") | the user clicks **Load audio file…** or drops the file; served over http (`python -m http.server`), the page fetches it itself | Music and clicks are started at sample frames of one `AudioContext` (created at the package's rate when the browser allows it). So by construction each click is within one frame of its note (0.023 ms at 44.1 kHz), and output latency delays both alike. The decode is accepted only if its frame count matches. Its PCM is then hashed against `pcm_sha256` under both int16 conversions decoders use (k/32768; Chromium's k/32767 for k > 0). A mismatch is shown as "not verified", and a resampled decode is flagged. |

The highway is drawn from the output clock at screen refresh, so it is accurate only to about
one display frame (17 ms at 60 Hz). The page says to judge timing by ear.

## Tests (`tests/test_beatmap_preview.py`, 21 tests, about 17 s)

The tests use the golden fixture charts with synthesized audio, so nothing depends on `shared/`.
- **Audition matches the chart audition.** `full.expert`, `drums.hard` and `bass.expert` (holds,
  measured basis) render sample-identical to `m2m audition chart.json --tier <chart id>`, in mix
  and split mode. Before the tests, all 12 kit and whole-song maps of Tier A song_34 were also
  checked by hand.
- **Piece maps.** `drums.kick.hard` renders identically to `drums.hard` cut down to its kick
  notes, including its two 808 holds. The piece maps of each tier sound their kit map note for
  note.
- **Core detail.** Every start and end is within 0.5 ms of the exact sample, and the accents are
  the same as with full detail.
- **Refusals.** No audio, a single changed sample, and an unknown map are each refused. The
  right samples supplied with `--audio` are accepted. The CLI paths are covered.
- **Preview data.** The page is deterministic and embeds every map. Each row equals its note:
  time, lane, type, end, `sample`, accent, event fields and merged count. The manifest and
  song.json come back unchanged. The page has no network URLs, escapes `</script>` and markers
  in titles, and gives the audio path relative to the page. The golden packages without audio
  also produce pages.
- **Script syntax.** `node --check` passes on the script extracted from the page.
- **Page logic under node** (`tests/beatmap_preview_harness.js`: stub DOM, fake `AudioContext`):
  - Every map selects, draws at five times, and hover finds the expected note.
  - Element mode schedules clicks, and the keys work.
  - A short decode is refused, the real decode verifies, a 32767-scaled decode verifies, and one
    changed sample fails.
  - For four maps, every scheduled click, hold tone and release tick lands on the exact frame of
    its note's `sample` or `end_sample`, with the right accent and hold length. A resume from
    inside a hold continues the tone at the exact offset.
  - Packages without audio run on the silent clock with the same exact frames.

These Node tests skip when `node` is absent; it is on the human's PATH. By hand, the harness
also ran clean on Tier A `pop_long`, `trap` and `edm`.

## Not tested

**No browser was available here: the page has never been rendered or heard.** Unverified:
- the layout and visuals;
- real `decodeAudioData` of FLAC (expected in Chrome and Firefox; unknown in Safari);
- whether `AudioContext({sampleRate})` is honoured; the page falls back and says "resampled";
- `getOutputTimestamp`;
- how large the element-mode offset actually is;
- the file picker and drag-and-drop;
- frame rate on a 4-minute song.

A first check by the human: export a Tier A song with `--preview` and open the page. Load
`audio.flac`, turn on clicks and pick `drums.kick.expert`. The kick clicks should sit on the
kicks, and should sound the same as `m2m audition PKG --map drums.kick.expert`.

## Open questions and proposals

1. **Files beside a package.** `preview.html` and `audition_*.flac` are not in
   `manifest.files[]`, and the reader ignores them. The format doc could state that files not
   listed are not part of the package. `export.py`'s `_prepare_out` leaves them on re-export.
   The CLI refreshes an existing `preview.html`, but a library caller of `export_package` would
   keep a stale one. Proposal: `_prepare_out` removes `preview.html` (left alone here: no
   changes to `export.py`).
2. **Half speed** for dense passages. Web Audio would lower the pitch. The audio element keeps
   the pitch but is only approximate. Not built.
3. **Stems.** Muting or soloing a part with the package's stems (`manifest.stems[]`) would let a
   part's notes be heard against its own stem. Not built.
4. The integration guide could point at `preview.js` as a worked example of the timing approach:
   one clock, notes scheduled on sample frames, and the PCM verified against `pcm_sha256`.
