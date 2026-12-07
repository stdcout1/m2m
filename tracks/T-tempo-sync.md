# Track T: tempo map and sync

Read `tracks/_COMMON.md` first.

## Goal

Turn canonical audio into the `tempo_map` object of the chart format: anchors, time
signatures, beat 0 on the first downbeat. This is the highest-value track. The whole
accuracy budget depends on it, and no reviewed tool outputs a tempo map
(`research/notes/beat_downbeat_tempo.md`, sections 3 and 4).

Targets (`bench/BENCHMARK.md`): offset within 3 ms, BPM within 0.01 on constant-tempo
music, correct downbeat phase and metre.

## Baseline to build first: `beat_this+lsq+comb`

1. Beats and downbeats from Beat This! without the DBN (`beat-this` on PyPI).
2. Assign integer beat indices; tolerate missed and extra beats.
3. Robust piecewise-linear fit of time against beat index. Split into segments only
   where a constant tempo cannot explain the beats; require a minimum segment length.
4. Refine each segment's period and offset against a high-rate onset envelope
   (hop of about 1 to 1.5 ms): search a fine grid around the fit for the tempo and
   phase that concentrate envelope energy on the grid. This inverts the fingerprint
   idea of the `nine-or-null` tool.
5. Test simple-BPM hypotheses (integer, then .5) and prefer them when the refined
   score is not worse. Produced music rarely has a fractional BPM.
6. Vote downbeat phase and beats per bar per segment from the downbeat flags.
7. Emit anchors as integer samples. Use `anchored_per_bar` and a warning when no
   piecewise-constant fit holds.

Steps 3 to 5 are a design inference from how human charters sync. They are untested as
an automated method; measuring them is the point of this track.

## Challengers

| Variant | Idea |
|---|---|
| `beat_this_frames+subframe` | Take framewise logits (`Audio2Frames`), interpolate peaks to sub-frame time before fitting. Tests whether the 50 fps frame rate limits the fit. |
| `dsp_comb` | No neural model: autocorrelation or comb search over the onset envelope for tempo, comb phase for offset. The floor, and a cross-check for octave errors. |
| `beat_this+coherent_decoder` | Replace peak picking with a decoder that enforces regular beats (a DBN, or the semi-Markov and masked-diffusion ideas in the notes). Tests downbeat stability. |
| `drum_stem_input` | Run the tracker or the refinement envelope on the drum stem instead of the mixture. Research says beat F1 does not improve; refinement might. |
| `learned_timing` | A learned timing model such as `redline-v1` (self-reported 5.0 ms mean offset error, licence not stated). Optional. |

## Questions to answer with numbers

- Does envelope refinement reach the 3 ms offset target on Tier A, B and C?
- What is each detector's constant bias against human sync on Tier C, and is it stable
  across songs?
- When does the simple-BPM prior help, and when does it hurt (live drummers)?
- How are real tempo changes told apart from tracker jitter?
- Which failure cases need a human override, and what should the override look like?

## Deliverables

- Tempo backends behind the stage interface, each with calibrated bias.
- An override input: a user-supplied BPM, offset or full tempo map bypasses detection.
- Result files and `docs/tracks/T.md`.
