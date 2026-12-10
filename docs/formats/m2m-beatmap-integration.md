# Integrating m2m-beatmap in a game

For whoever writes the game's loader, clock and judge. The format itself is
[`m2m-beatmap.md`](m2m-beatmap.md); this page is how to use it well. Nothing here is
normative except where it repeats the spec.

## 1. Load

1. Read `manifest.json`. Check `format == "m2m-beatmap"` and that the major version of
   `format_version` is one you support (1). Accept any minor version: **ignore fields you do
   not know**, and accept values you do not know in open lists (a new check name, a new lane
   scheme, a new part). Never write your own fields next to ours; put them under `ext` with a
   namespaced key (`"com.yourgame.colors"`).
2. Song select needs only the manifest: `song`, `parts[]`, and `maps[]` (each with `notes`,
   `nps`, `peak_nps`, `level`, `lane_count`, `checks`). Do not open map files yet.
3. When the player picks a map, read `maps/<id>.json`. Verify its SHA-256 against the
   manifest's `sha256` if the package may have been edited or corrupted.
4. Read `song.json` if you draw beat lines, sections or a loudness curve.

The reference readers do all of this: `src/m2m/beatmap/loader.py` (Python, one file, standard
library) and `docs/formats/m2m-beatmap/reference/` (TypeScript). An implementation in another
language can test itself against `tests/fixtures/beatmap/conformance.json`.

## 2. Pick a map

- `full.<tier>`: the whole song on one lane, one note per moment, from every instrument.
- `<part>.<tier>`: one instrument (`drums`, `bass`, `vocals`, ...). Drums have five kit lanes
  (kick, snare, hihat, tom, cymbal); pitched parts have 3 to 5 lanes ordered by pitch.
- `drums.<piece>.<tier>`: one drum piece on one lane, exactly the notes that piece plays in
  `drums.<tier>`.
- Order tiers by `difficulty_index` (or `level`). Show `nps` and `peak_nps` as a difficulty
  hint. Hide or grey out maps whose `checks` contain `empty`.
- **Adaptive difficulty.** When `subset_of` names the next tier, every note of the easier map
  is also played (or merged into a note) in the harder one, and `event` identifies the same
  sound in both. So you can switch tiers mid-song at any time: notes already on screen keep
  their identity. The pipeline writes every tier this way today.
- A piece's tiers may be identical, or its easy tier tiny: the kit's easy tier plays snare and
  cymbal before the kick and seldom the hi-hat. When `same_as` names the next tier, the two
  maps have the same notes: show one.

## 3. The clock

Everything is timed against **the audio file's own sample clock**: `time_ms` 0 is its first
sample. Play `manifest.audio.file` (lossless FLAC or WAV, the exact samples the pipeline
timed). If your engine cannot play FLAC, convert it losslessly (WAV); do not re-encode to MP3
or OGG without measuring the encoder's delay, which can be tens of ms.

**Derive the song position from the audio, not from a frame timer.** Frame timers drift
against the sound card. Per engine:

- **Web Audio**: decode the file into an `AudioBuffer`, start it with
  `source.start(ctx.currentTime + lead)`. Song time is
  `(ctx.currentTime - startAt) * 1000 - outputLatencyMs`, with `ctx.outputLatency` (where the
  browser reports it) plus the player's calibration.
- **Godot**: `player.get_playback_position() + AudioServer.get_time_since_last_mix() -
  AudioServer.get_output_latency()` (Godot's own "Sync the gameplay with audio" recipe).
- **Unity**: schedule with `AudioSource.PlayScheduled(AudioSettings.dspTime + lead)`, and take
  the position from `AudioSettings.dspTime` relative to that start (or
  `AudioSource.timeSamples / sampleRate`), smoothed between audio updates.

**Lead-in.** To give the player time before the first note, start the audio later and count
song time from the audio's start. Do not shift notes.

**Latency calibration.** Total offset = audio output latency + input latency + display
latency, and it differs per device. Offer a calibration screen (tap along to a click; take the
median of the differences) and store the result per device. Apply it at runtime:
`judged_input_time = input_time - audio_offset`, and draw notes `visual_offset` earlier. Never
write it into the package.

**Exact timing.** `time_ms` is within 0.5 ms of the exact time. If you schedule hit sounds by
sample, use `sample` (and `audio.sample_rate`) instead.

**A worked example.** `src/m2m/beatmap/preview.js` (the page `m2m preview` writes) runs the
music and every note click from one Web Audio clock, starting each on the sample frame of its
note, and checks that the decoded audio matches `audio.pcm_sha256` before calling itself
sample-accurate.

## 4. Judge

- For a press on lane `L` at song time `t`, take the earliest unjudged note on `L` with
  `|t - time_ms|` inside your widest window; grade by the smallest window that contains it.
- **Windows.** `parts[].hit_windows_ms` suggests +-windows per part: a base of 20 / 50 / 90 /
  135 ms (perfect / great / good / miss) widened by that part's measured timing error (drums
  +8 ms, bass and pitched parts +11 to +30 ms). A looser part is not the player's fault. Use
  them as a starting point.
- **Chords**: several notes share `time_ms` on different lanes; judge each lane separately.
- **Holds**: judge the press at `time_ms` like a tap; then the player must keep holding until
  `end_time_ms`. Judge the release with a wider window than the press (players release less
  precisely), and count a release after `end_time_ms` as complete.
- **A hold that runs into the next note** (the check `hold_release`, common: an 808 rings
  until the next kick): the hold ends where the next note on its lane starts. Treat a release
  within the release window before `end_time_ms` as complete, and let the next press both end
  the hold and hit the next note. Do not demand a release before the next press.
- `note_in_hold` (a note inside a hold on the same lane) does not occur in the pipeline's
  current charts. If it appears, the player cannot press a lane they are holding: either end
  the hold at that note or treat the note as satisfied by the hold.
- Holds whose `end_time_ms` is past the end of the audio (`outside_audio`, a last note that
  rings out): clamp the end to `audio.duration_ms`.

## 5. Draw

- **Scroll.** Position on screen = `(time_ms - song_time) * speed`. Constant speed in ms is
  simplest and makes reading easiest. A scroll that follows the tempo uses `timing_points`
  (`beat_length_ms`).
- **Beat and bar lines.** `song.json` `beats[]`: a line at each `time_ms`, stronger where
  `beat_in_bar == 0`.
- **Holds** from `time_ms` to `end_time_ms`; shorten the drawn tail as it is consumed.
- **Lanes.** `lanes.names` labels drum lanes; for `pitch_rank` lanes, left is low. A drum-piece
  map has one lane named after the piece.
- **Colour and accents.** `strength` (0 to 1) is the sound's loudness or accent; `piece` and
  `pitch` say what it is. `on_grid` false marks a sound off the beat grid (a laid-back bass,
  a vocal): fine to play, but worth a different look if your game is grid-strict.
- **Lighting.** `sections[]` (labels, `intensity`, `repeat_cluster`) and `energy` (loudness
  per 100 ms) drive backgrounds and lights; `preview` gives the song-select excerpt.

## 6. Use the stems (optional)

With `--stems` (or `m2m run --export-stems`) the package carries every separated stem of the
song (`stems[]`), each exactly as long as the mix, sample-aligned. To drop a part on a miss,
play all stems together instead of the mix, starting them on the same audio clock tick, and
duck the part's stem while the player misses. The stems add up to roughly the mix, not exactly
(separation leaves small residues). `charted` says which stems have maps; `energy` false marks
a stem the separator left nearly empty.

## 7. Trust and provenance

- `audio.pcm_sha256` identifies the timebase: any audio that decodes to those samples fits.
- `provenance.canonical_chart.sha256` names the pipeline chart the package came from;
  `provenance.models` lists every model with its licence. Several are non-commercial: fine for
  the private game, to be revisited before anything is shared.
- Exporting the same chart again gives the same bytes; a diff of two exports shows exactly
  what changed between pipeline versions.
