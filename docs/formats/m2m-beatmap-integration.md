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
5. For a microphone player, read the part's pitch lines (`manifest.pitch[]`, section 8).

The reference readers do all of this: `src/m2m/beatmap/loader.py` (Python, one file, standard
library) and `docs/formats/m2m-beatmap/reference/` (TypeScript). An implementation in another
language can test itself against `tests/fixtures/beatmap/conformance.json`.

## 2. Pick a map

- `full.<tier>`: the whole song on one lane, one note per moment, from every instrument.
- `<part>.<tier>`: one instrument (`drums`, `bass`, `vocals`, ...). Drums have five kit lanes
  (kick, snare, hihat, tom, cymbal); pitched parts have 3 to 5 lanes ordered by pitch.
- `drums.<piece>.<tier>`: one drum piece on one lane, exactly the notes that piece plays in
  `drums.<tier>`.
- **Single player or band.** A single player picks any map. A band takes `band.slots[]`: one
  player per slot (part), each choosing any map of the slot's `maps`, at any tier; `full` is
  not a band part (it already plays every instrument). Section 7 covers playing together.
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

**What a time marks (format 1.1).** Every time marks the sync point of its part:
`parts[].sync.reference` (or `sync_point(part)` / `syncPoint(part)` in the reference readers).
Today that is the attack start for every part but vocals, which mark the vowel onset
(`perceptual_attack`): where a listener hears the sung note begin, after the consonant. Judge
a vocals note at its `time_ms` as it stands: the vowel onset is the moment a player sings
along to. A whole-song map mixes parts; each of its notes marks the point of its own `part`.
Nothing needs shifting unless your game defines notes at another point of the sound.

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
  `end_time_ms`. Judge the release loosely: each hold carries `release_window_ms: [early,
  late]`, the larger of 100 ms and a quarter beat plus the measured end error of its kind
  (`end_kind`: about 5 ms for kick and 808 ends), cut so that it never reaches before the hold's
  start or past the next note on the lane. A release inside `[end_time_ms - early, end_time_ms
  + late]` completes the hold; still holding after `end_time_ms + late` completes it too (do
  not punish holding on). Release earlier than the window: score the hold up to the release, as
  a partial hold, rather than as a miss.
- **Ends the chart cannot place well.** Where `parts[].release.end_accuracy` gives a kind a
  null `margin_ms`, a tenth or more of its ends are over 100 ms off. Today that is Basic Pitch
  bass notes (`end_kind` `bass_note`): 73 to 76 % within 100 ms, ending a median 35 to 48 ms
  late. Cymbal ring-outs are the same, when `lattice.ring` is on. A hold without `end_kind`
  has an end nobody has measured (guitar, piano, vocals). For all of these, do not fail a hold
  on its release: count any release from `end_time_ms - early` on as complete, and score an
  earlier one as a partial hold. Holds with `end_kind` `kick`, `808` or `selector` can be judged
  as above.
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
song (`stems[]`), each exactly as long as the mix, sample-aligned. `charted` says which stems
have maps; `energy` false marks a stem the separator left nearly empty. `band.slots[].stem`
names the stem of each band part.

**Muting a part on a miss.** Two ways, about equally good where they work:

- **Play every stem instead of the mix** (recommended): start all of them on the same audio
  clock tick, and turn the missed part's stem down while the player misses. With nobody
  missing, the stems sum to nearly the mix (on Tier A's `song_34` the separation residue is
  31.5 dB under the mix).
- **Mix-minus**: play the mix, and beside it each band part's stem with its polarity inverted
  at gain 0; on a miss raise that gain towards 1, which subtracts the part. The mix stays
  bit-exact while nobody misses, but the stem must start on the same sample frame as the mix:
  on `song_34`, one sample of misalignment took the muted drums from 22.8 dB to 8.3 dB SDR
  against the true mix without drums. Use it only where the engine schedules both on one
  sample clock (Web Audio's `start(when)` with the same `when` does).

Measured on `song_34` (BS-RoFormer stems; SDR against the true mix without the part): drums
muted 21.9 dB by summing the other stems, 22.8 dB by mix-minus; bass 11.4 and 10.8 dB. The
muted part's leftovers are the separator's error either way (a bass separated at 10.5 dB SDR
leaves an audible trace), so mute to about -20 dB rather than silence if the trace bothers.
Ramp every gain change over 10 to 30 ms to avoid clicks, and bring the part back on the
player's next hit.

## 7. Play together

- **One clock.** Every map of a package is timed against the same audio samples, so slots
  stay in sync as long as every player is judged against the one song clock of section 3.
  Never run a clock per player.
- **Per-player latency.** Each input device has its own latency (a USB pad, a Bluetooth
  controller, a microphone whose path adds tens of ms of buffering): calibrate each player's
  device and subtract it from that player's input times only. The audio and visual offsets
  stay shared.
- **Per-player judging.** Each player has their own windows (`parts[].hit_windows_ms` of their
  part), tier, combo and misses; a miss mutes that player's part only (section 6).
- **Switching tiers** mid-song (adaptive difficulty) works per player, as in section 2.
- **Derived maps.** `full` notes name their instrument note (`from`), so a band screen can show
  which player a whole-song note belongs to. Do not offer `full` in a band beside the parts it
  is derived from: its notes would be played twice.

## 8. Sing (microphone)

The vocal player picks buttons (the `vocals.<tier>` maps) or a microphone. For a microphone,
`band.slots[].microphone` (or `manifest.pitch[]`) names the part's pitch lines: per phrase, a
frame every 10 ms (with the default tracker) with the voice's pitch as a fractional MIDI note
(`null` where unvoiced).
`loader.load_pitch("vocals")` / `pkg.loadPitch("vocals")` read them.

**Track the player.** Run a real-time F0 tracker on the microphone (YIN or MPM on windows of
about 40 ms, for instance) and convert to MIDI: `69 + 12 * log2(f / 440)`. Time each estimate at
its window's centre, minus that player's measured microphone latency (section 7), on the song
clock (section 3).

**Judge a frame.** For each voiced frame of the lines at time `t`:
1. Take the player's pitches within `t +- slack` (the singer and the recording breathe
   differently, and the lines' own onsets are uncertain).
2. **Fold octaves**: move each sung pitch by whole octaves to the octave nearest the line
   (UltraStar Deluxe does the same: `src/base/UNote.pas`), so a low voice can sing a high line.
3. The frame is hit when the smallest `|sung - line|` is within the tier's tolerance, in cents
   (100 cents = one MIDI unit).

Skip unvoiced frames (singing there costs nothing) and score only what the lines know.

**Score a phrase** as the share of its voiced frames hit, and give full marks below 100 %. The
lines follow the whole vocal stem: where the lead rests they can follow harmonies or backing
vocals (about one in five frames where the lead is silent is voiced in the lines), and about
12 % of the lead's frames are missing from the lines or off by more than 50 cents (RWC-P,
`docs/tracks/G.md`). A flawless lead singer therefore never hits every frame.

Suggested settings (`judging` in the pitch document), with what simulated singers score
against CREPE tiny's lines on RWC-P's 30 songs (share of the lines' voiced frames hit, mean over
songs; `scripts/g_pitch_eval.py judge`). The "lead" singer is AIST's hand-corrected F0 of the
lead vocal, a flawless singer; "semitone sharp" is that singer a semitone too high; "monotone"
holds the lead's median note throughout:

| Tier | Tolerance | Slack | Lead | Semitone sharp | Monotone | Lead phrases at full marks |
|---|---|---|---|---|---|---|
| easy | +-250 cents | +-100 ms | 0.97 | 0.97 | 0.55 | 96 % |
| normal | +-150 cents | +-100 ms | 0.97 | 0.96 | 0.35 | 96 % |
| hard | +-75 cents | +-50 ms | 0.95 | 0.58 | 0.22 | 94 % |
| expert | +-50 cents | +-50 ms | 0.94 | 0.38 | 0.16 | 94 % |

Full marks at **85 %** of a phrase's voiced frames. The tolerances follow UltraStar Deluxe's
ladder (within 2 semitones, within 1, the same semitone, after octave folding) on a continuous
scale. Without slack a flawless singer hits only 86 % of frames at +-50 cents (the lines'
voicing edges and timing differ from the singer's); 25 ms of slack gives 93 %, 50 ms 94 %. Easy
and normal forgive a wrong semitone, as UltraStar's easy and medium do; hard and expert do not.
Tested with simulated singers only, not with players: tune with real players, starting here.

These are the package's `judging` suggestions (in the pitch document). Each frame also has the
tracker's `confidence`; weighting frames by it was not evaluated. The `vocals.<tier>` notes
(their `pitch` agrees with the lines within 50 cents on about 90 % of notes) can be drawn as
note bars over the contour.

**Draw** the line on a vertical pitch axis scrolling with time like the note highway, the
player's folded pitch as a cursor, and each phrase's share as it fills.

## 9. Trust and provenance

- `audio.pcm_sha256` identifies the timebase: any audio that decodes to those samples fits.
- `provenance.canonical_chart.sha256` names the pipeline chart the package came from;
  `provenance.models` lists every model with its licence. Several are non-commercial: fine for
  the private game, to be revisited before anything is shared.
- Exporting the same chart again gives the same bytes; a diff of two exports shows exactly
  what changed between pipeline versions.
