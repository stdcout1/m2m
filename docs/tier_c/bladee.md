# Tier C: `bladee.mp3` (Phase 3)

The human's own song, charted by the default. The audio and every render stay in `shared/`
(private; never committed or uploaded). The default is `modular_drums_guard_gate` since
version 2 task 2 (2026-12-09; `modular_drums_guard`, task 1, before it); Phase 3 first ran
`modular_drums`, whose kick failure is below.

**Input.** 48 kHz stereo MP3, 2:40.5, cloud rap / electronic, heavily limited (-7.0 LUFS,
true peak +0.7 dBTP). No human chart, so judge by ear.

**Runs** (2026-12-08, outputs in `shared/cache/phase3/`):

| Directory | Profile | Commit | Tempo |
|---|---|---|---|
| `bladee_default_detected` | default (`modular_drums_guard_gate`) | fd3e4f9 | detected: the MP3 alone (acceptance 1) |
| `bladee_default_bpm150` | default (`modular_drums_guard_gate`) | fd3e4f9 | `--bpm 150`, the human's beat level |
| `bladee_modular_drums_guard_detected` | `modular_drums_guard` (the default until fd3e4f9) | 1019e34 | detected |
| `bladee_modular_drums_guard_bpm150` | `modular_drums_guard` | 1019e34 | `--bpm 150` |
| `bladee_modular_drums_detected` | `modular_drums` (the default until 1019e34) | ef41e64 | detected |
| `bladee_modular_drums_bpm150` | `modular_drums` | ef41e64 | `--bpm 150` |
| `bladee_no_separation_bpm150` | `no_separation` | ef41e64 | `--bpm 150` |
| `bladee_no_separation_detected` | `no_separation` | ef41e64 | detected |

Each holds `chart.json`, `validation.json`, `audio.flac` and click overlays for every tier:
`audition_<tier>_mix.flac` (clicks over the music) and `audition_<tier>_split.flac` (music
left, clicks right). Every chart passes `spec/validate_chart.py --strict`.

## What the default produced

- **Tempo.** Detected: one segment at 75.000 BPM, beat 0 at 0.356 s, 4/4, tempo confidence
  0.44 (warned). The human hears 150, so `--bpm 150` stays this song's override; with it the
  map is one segment at 150.000 BPM from the same beat 0.
- **Sections** (150 BPM): 9, starting 0:00.4 intro, 0:26.0 build, 0:38.8 drop (A), 0:51.6
  build, 0:58.0 drop (A), 1:30.0 bridge, 2:08.4 build, 2:14.8 drop (A), 2:27.6 outro. All 7
  boundaries the human confirmed are there, each within 0.1 s; the one at 2:27.6 is close to
  the 2:30.8 the human called "not really". Repeats: the human pairs 0:38.8 with 2:14.8 (both
  in cluster A here) and 0:00 with 0:58 (not paired here). Intensity peaks on the intro (1.00)
  and on 1:30 (0.87); the human's high points are 0:00-0:26 and 1:30-2:08.
- **Events.** 955 drum hits: 667 hi-hat, 239 kick, 47 snare, 2 tom. 654 are timed on the drum
  stem; 301 keep ADTOF's time (the band guard: all 239 kicks, 56 hi-hats, both toms); the
  level gate moves 7 hi-hats about 5 ms later. 16 are off the grid. No pitched notes and no
  vocals: the default charts drums only (no pitched-note backend passes the Tier A gate).
- **Tiers** (150 BPM), notes per second against the selector's targets: easy 238 (1.48 / 1.5),
  normal 440 (2.74 / 3.0), hard 491 (3.06 / 5.0), expert 495 (3.08 / 7.5). Each tier is a
  subset of the next; every note sits on a detected event. Hard and expert run short of
  eligible events: the song has 955 drum hits in 160 s, about 6 per second in all.
- **Repeatability.** A second run from an empty work directory, separation included, gives
  identical `audio.flac` and `validation.json` and a `chart.json` that differs only in
  `provenance.created_utc` (acceptance 7), for `modular_drums` at ef41e64 and again for
  `modular_drums_guard` at 1019e34. For `modular_drums_guard_gate` at fd3e4f9 every stage
  after separation was recomputed in a copy of the work directory (the separation itself is
  unchanged), with the same result.
- **Cost.** BS-RoFormer 1005 s (16.8 min) for the 2:40 song; every other stage about 20 s.
  `no_separation` takes about 20 s in all.

## The kick failure, and its fix

`modular_drums` times each drum class on the separated drum stem, in its band (track S's
`stem_band`). On this song that moved kicks off the beat. The music is produced in a DAW at
exactly 150 BPM, so the drums sit on the grid and the distance from it measures timing error
here. Snapped positions against the 150 BPM map:

| Distance from the grid | `no_separation` | `modular_drums` | `modular_drums_guard` | default (`..._gate`) |
|---|---|---|---|---|
| kick, median / p95 | 0.69 / 3.86 ms | 5.29 / 22.24 ms | 0.69 / 3.86 ms | **0.69 / 3.86 ms** |
| kicks within 2 ms | 0.86 | 0.22 | 0.86 | **0.86** |
| snare, median / p95 | 0.73 / 2.22 ms | 0.38 / 0.98 ms | 0.38 / 0.98 ms | **0.38 / 0.98 ms** |
| hi-hat, median / p95 | 0.58 / 14.10 ms | 0.96 / 10.84 ms | 0.94 / 8.91 ms | 0.94 / **8.62 ms** |
| hi-hats within 2 ms | 0.70 | 0.83 | 0.86 | **0.86** |
| all events, p95 / p99 (stage 6 residual) | 10.92 / 21.45 ms | 17.37 ms / – | 7.12 / 17.57 ms | **6.76 / 16.57 ms** |
| off-grid events | 42 | 85 | 17 | **16** |
| repeat consistency, easy | 0.917 | 0.769 | 0.917 | **0.917** |

**Cause** (track S, docs/tracks/S.md "Version 2: kick timing on 808s"): BS-RoFormer puts this
song's 808s in the bass stem. The drum stem's kick band holds only bleed, a median 72 dB under
the mixture, so `stem_band` timed each kick on noise: 71 of 239 moved by more than 10 ms, both
ways, while ADTOF's own times sat on the grid. **Fix:** the band guard keeps the detector's
time for a hit whose band the drum stem lacks (under -20 dB of the mixture). The default now
has `no_separation`'s kicks and `modular_drums`'s snares, and the tightest hi-hats of the
three.

To hear the difference, play `audition_expert_split.flac` in `bladee_modular_drums_bpm150`
(kicks off the beat) and in `bladee_default_bpm150`.

## Failures for version 2

1. **Kick refinement on electronic kicks: fixed** (version 2 task 1, the band guard, above).
   Still open: a real kick layered under an 808, where the drum stem keeps the kick and
   `stem_band` is worse than the detector (track S's 808 set, `layered_130`).
2. **No pitched notes or vocals.** Hard and expert reach 3.0 notes per second against 5 and
   7.5. Pitched-note detection that passes the gate is the largest gap (tracks E and S).
3. **Beat level: handled by the user** (version 2, the human's decision). `m2m run` now
   warns on this song ("the beat level may be wrong: low tempo confidence 0.44; under 90 BPM")
   and offers `--double-tempo` (150 BPM) and `--half-tempo`. `--double-tempo` renumbers the
   detected 75 BPM map's beats and gives the same chart as `--bpm 150`: every event's beat,
   every section and every note of every tier (beat 0 differs by 13 samples, 0.3 ms), in
   34 s with the separation cached.
4. **Repeats.** One of the human's two pairings is found.
5. **Structure model.** SongFormer leads on annotated pop songs but found 4 of these 7
   boundaries (track R); `bars_selfsim` found all 7. More of the human's songs, annotated by
   ear, would settle which suits this music.
