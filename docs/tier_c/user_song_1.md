# Tier C: `user song 1` (Phase 3)

The human's own song, charted by the default. The audio and every render stay in `shared/`
(private; never committed or uploaded). The default is `holds_kick808_replace_easy1p5` since
2026-12-09: the drums of `modular_drums_guard_gate` (version 2 tasks 1 and 2) with the 808s as
long notes (version 2, the human's choice). Phase 3 first ran `modular_drums`, whose kick
failure is below.

**Input.** 48 kHz stereo MP3, 2:40.5, cloud rap / electronic, heavily limited (-7.0 LUFS,
true peak +0.7 dBTP). No human chart, so judge by ear.

**Runs** (2026-12-08, outputs in `shared/cache/phase3/`):

| Directory | Profile | Commit | Tempo |
|---|---|---|---|
| `user_song_1_default_detected` | default (`holds_kick808_replace_easy1p5`, `m2m.sustain` 0.2.0) | 08bc155 | detected: the MP3 alone (acceptance 1) |
| `user_song_1_default_bpm150` | default (`holds_kick808_replace_easy1p5`, `m2m.sustain` 0.2.0) | 08bc155 | `--bpm 150`, the human's beat level |
| `user_song_1_default_bpm150_v3` | default at 084f00d (split charts; `m2m.sustain` 0.3.0, absorb: drum holds continue through kicks inside them; overlays `audition_drums.{normal,hard}.flac`, `audition_bass.easy.flac`) | 084f00d | `--bpm 150` |
| `user_song_1_beatmap_bpm150_v3` | its `m2m-beatmap` package (`--export`), with `preview.html` and `audition_drums.kick.{hard,expert}.flac` | 084f00d | `--bpm 150` |
| `user_song_1_split_noabsorb_bpm150` | the split render before absorb (was `user_song_1_split_bpm150`) | 3b626c7 | `--bpm 150` |
| `user_song_1_beatmap_bpm150` | `m2m export` of `user_song_1_split_noabsorb_bpm150` (m2m-beatmap 1.0.0: 28 maps, `preview.html`, `audition_drums.{kick.easy,snare.hard,hihat.expert}.flac`) | 6a3e7f7 | `--bpm 150` |
| `user_song_1_split_bp_only_bpm150` | `split_bp_only` (the bass from Basic Pitch alone) | 56f94de | `--bpm 150` |
| `user_song_1_holds_v010_detected` | default at cbbd498 (`m2m.sustain` 0.1.0: the holds the human first heard) | cbbd498 | detected |
| `user_song_1_holds_v010_bpm150` | the same | cbbd498 | `--bpm 150` |
| `user_song_1_modular_drums_guard_gate_detected` | `modular_drums_guard_gate` (the default until cbbd498: no holds) | fd3e4f9 | detected |
| `user_song_1_modular_drums_guard_gate_bpm150` | `modular_drums_guard_gate` | fd3e4f9 | `--bpm 150` |
| `user_song_1_modular_drums_guard_detected` | `modular_drums_guard` (the default until fd3e4f9) | 1019e34 | detected |
| `user_song_1_modular_drums_guard_bpm150` | `modular_drums_guard` | 1019e34 | `--bpm 150` |
| `user_song_1_modular_drums_detected` | `modular_drums` (the default until 1019e34) | ef41e64 | detected |
| `user_song_1_modular_drums_bpm150` | `modular_drums` | ef41e64 | `--bpm 150` |
| `user_song_1_no_separation_bpm150` | `no_separation` | ef41e64 | `--bpm 150` |
| `user_song_1_no_separation_detected` | `no_separation` | ef41e64 | detected |

Each holds `chart.json`, `validation.json`, `audio.flac` and click overlays for every tier:
`audition_<tier>_mix.flac` (clicks over the music) and `audition_<tier>_split.flac` (music
left, clicks right; a hold sounds as a soft tone from its start to its end, then a tick).
Every chart passes `spec/validate_chart.py --strict`.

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
- **Long notes** (150 BPM). All 239 kicks carry the measured length of the 808 they start in
  the bass stem (track E); 175 last exactly 1.5 beats (dotted quarters). Holds: easy 142 (85.5 s
  held, mostly back to back), normal 37, hard 45, expert 44, every one an 808; in easy a hold
  replaces the taps inside it, the other tiers hold only where no tap falls inside (single
  lane). `holds.txt`-style lists: `shared/cache/track_c/v2_user_song_1_holds_kick808_replace_easy1p5/holds.txt`
  (`m2m.sustain` 0.1.0). At the detected 75 BPM an 808 is 0.75 beat, under every tier's minimum, so
  that chart holds none: holds need the beat level (`--bpm 150` or `--double-tempo`).
  `m2m.sustain` 0.2.0 (08bc155, lengths stop where the bass sound stops) changed three holds
  against the 0.1.0 charts the human heard: the easy holds at 0:25.7 and 1:36.2 go (about 0.2 s
  after the kick the 808 moves from 29 to 41 Hz with no kick on it), and the outro's 5-beat hold
  at 2:37.2 becomes 1.5 beats (the 808 retriggers every dotted quarter; the lattice has a kick
  only under the first). The 1-beat hard and expert hold at 0:34.2 goes (a change cuts its kick
  to 0.75 beat). Taps are unchanged.
- **Tiers** (150 BPM), notes per second against the selector's targets: easy 237 (1.48 / 1.5;
  142 of them holds), normal 440 (2.74 / 3.0), hard 491 (3.06 / 5.0), expert 495 (3.08 / 7.5). Each tier is a
  subset of the next; every note sits on a detected event. Hard and expert run short of
  eligible events: the song has 955 drum hits in 160 s, about 6 per second in all.
- **Repeatability.** A second run from an empty work directory, separation included, gives
  identical `audio.flac` and `validation.json` and a `chart.json` that differs only in
  `provenance.created_utc` (acceptance 7), for `modular_drums` at ef41e64 and again for
  `modular_drums_guard` at 1019e34. For `modular_drums_guard_gate` at fd3e4f9 and the
  long-note default at cbbd498 and at 08bc155, every stage after separation was recomputed in a copy of the
  work directory (the separation itself is unchanged), with the same result.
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

To hear the difference, play `audition_expert_split.flac` in `user_song_1_modular_drums_bpm150`
(kicks off the beat) and in `user_song_1_default_bpm150`.

## Failures for version 2

1. **Kick refinement on electronic kicks: fixed** (version 2 task 1, the band guard, above).
   The layered kick (`layered_130`) is fixed too (task 2, the level gate). Still open: a real
   song with a kick layered on an 808, offset by a few ms.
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
6. **Long notes: the 808s** (version 2, the human's choice by ear: "the 808s are exactly what
   the longs are"). In the default since cbbd498. Open: holds are per beat, so they vanish at
   the wrong beat level; vocal holds would need more work (track C's report). Kicks over
   staccato bass got lengths that ran past it (E-GMD; not this song); `m2m.sustain` 0.2.0 fixed
   it (08bc155), which also removed two easy holds here where the 808 changes note. Open: the
   20 dB ring-out convention wants an ear check, and trap's 2-beat 808s measure 1 beat where a
   second kick falls inside (whether a hold may run through a heard kick).
