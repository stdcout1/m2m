# Tier C: `bladee.mp3` (Phase 3)

The human's own song, charted by the version 1 default. The audio and every render stay in
`shared/` (private; never committed or uploaded).

**Input.** 48 kHz stereo MP3, 2:40.5, cloud rap / electronic, heavily limited (-7.0 LUFS,
true peak +0.7 dBTP). No human chart, so judge by ear.

**Runs** (commit ef41e64, 2026-12-08, outputs in `shared/cache/phase3/`):

| Directory | Profile | Tempo |
|---|---|---|
| `bladee_default_detected` | default (`modular_drums`) | detected: the MP3 alone (acceptance 1) |
| `bladee_default_bpm150` | default | `--bpm 150`, the human's beat level |
| `bladee_no_separation_bpm150` | `no_separation` | `--bpm 150` |
| `bladee_no_separation_detected` | `no_separation` | detected |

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
- **Events.** 955 drum hits: 667 hi-hat, 239 kick, 47 snare, 2 tom. No pitched notes and no
  vocals: the default charts drums only (no pitched-note backend passes the Tier A gate).
- **Tiers** (150 BPM), notes per second against the selector's targets: easy 238 (1.48 / 1.5),
  normal 433 (2.70 / 3.0), hard 478 (2.98 / 5.0), expert 488 (3.04 / 7.5). Each tier is a
  subset of the next; every note sits on a detected event. Hard and expert run short of
  eligible events: the song has 955 drum hits in 160 s, about 6 per second in all.
- **Repeatability.** A second run from an empty work directory, separation included, gives
  identical `audio.flac` and `validation.json` and a `chart.json` that differs only in
  `provenance.created_utc` (acceptance 7).
- **Cost.** BS-RoFormer 1005 s (16.8 min) for the 2:40 song; every other stage about 20 s.
  `no_separation` takes about 20 s in all.

## The failure: kick timing on the drum stem

The default times each drum class on the separated drum stem, in its band (track S's
`stem_band`). On this song that moves kicks off the beat. The music is produced in a DAW at
exactly 150 BPM, so the drums sit on the grid and the distance from it measures timing error
here. Snapped positions against the 150 BPM map:

| Distance from the grid | `no_separation` | default |
|---|---|---|
| kick, median / p95 | 0.69 / 3.86 ms | **5.29 / 22.24 ms** |
| kicks within 2 ms | 0.86 | **0.22** |
| snare, median / p95 | 0.73 / 2.22 ms | 0.38 / 0.98 ms |
| hi-hat, median / p95 | 0.58 / 14.10 ms | 0.96 / 10.84 ms |
| all events, p95 (stage 6 residual) | 10.92 ms | 17.37 ms |
| repeat consistency, easy | 0.917 | 0.769 |

ADTOF's own kick times (`raw_sample`) sit on the grid in both runs (median 0.69 ms), so the
detector is right and the refinement moves them: 71 of 239 kicks by more than 10 ms, in both
directions. The kicks here are 808s, long sub-bass tones, while the per-class biases were
measured on Tier A's short acoustic kicks; the kick band (20-250 Hz) of the drum stem peaks
somewhere inside the 808's body. Snares and hi-hats are tighter in the default.

**Until this is fixed, the `no_separation` charts are the better ones for this song.**
Listen to `audition_expert_split.flac` in both `bpm150` directories: the default's kicks
should sound flammed against the beat if the numbers are right.

## Failures for version 2

1. **Kick refinement on electronic kicks** (above). Candidates: keep the detector's kick time
   when the band envelope moves it more than a few ms, or a kick bias per kick type. Needs
   Tier B (real kits, where `stem_band` gained most on kicks) and 808-style kicks in Tier A.
2. **No pitched notes or vocals.** Hard and expert reach 3.0 notes per second against 5 and
   7.5. Pitched-note detection that passes the gate is the largest gap (tracks E and S).
3. **Beat level.** The tracker reads 75 BPM; the human charts at 150. Harmonix does not
   support a general "prefer the faster level" rule (track T), so it stays a per-song choice.
4. **Repeats.** One of the human's two pairings is found.
5. **Structure model.** SongFormer leads on annotated pop songs but found 4 of these 7
   boundaries (track R); `bars_selfsim` found all 7. More of the human's songs, annotated by
   ear, would settle which suits this music.
