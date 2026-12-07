# Track E: event extraction and the lattice

Read `tracks/_COMMON.md` first.

## Goal

Produce the `events` array of the chart format: every sound a charter might use, with
instrument, strength, confidence and a refined time. Detectors decide that an event
exists; a second pass decides exactly when. Published transcribers are scored at
50 ms, and even the best piece of evidence (piano, exact labels) loses about one onset
in nine at 10 ms (`research/notes/onsets_transcription.md`, section 1).

## Baseline to build first: `dsp_onsets+refine`

1. Onset-strength envelope per stem at 200 frames per second or finer (SuperFlux-style
   spectral flux with vibrato suppression).
2. Peak-pick candidates; compute `strength` from peak height relative to the stem.
3. Refine: move each candidate to the envelope peak within about 30 ms; set
   `timing_confidence` from peak prominence; keep the raw time in `raw_sample`.
4. Snap to the grid (handoff, stage 3) and fill `beat`, `snap_divisor`,
   `residual_samples`, `on_grid`.

## Challengers

| Variant | Idea |
|---|---|
| `adtof_mix` | ADTOF drum transcription on the mixture (five classes; trained on rhythm-game charts, so it leans toward what charters keep). CC BY-NC-SA. A PyTorch port exists. |
| `adtof_drumstem` | The same on the drum stem. Research: identity may improve for kick, cymbals get worse with separate-then-detect pipelines. |
| `basic_pitch_stems` | Basic Pitch on bass, other and vocal stems for pitched notes with durations. Apache-2.0. Weak on mixtures by design. |
| `yourmt3_mix` | Multi-instrument transcription on the mixture. Reliable mainly for piano, bass, drums, vocals. Optional. |
| `vocal_notes` | A singing-note transcriber on the vocal stem. Lyric alignment is too coarse to time notes. Optional. |
| refinement rule | Nearest peak, steepest rise, or energy-weighted centre within the window. Compare on Tier B. |
| `permissive_drums` | A drum transcriber with permissive weights, for example trained on E-GMD. Needed for the `permissive_only` profile. |

## Lattice rules

- Merge duplicates: the same instrument reported by two detectors within about 20 ms
  becomes one event, keeping the better `timing_confidence` and both sources in
  provenance.
- Never threshold away low-confidence events. Keep them with their scores; the
  selector decides.
- Sustained notes get `duration_samples` and `end_beat`.
- Snap divisor: prefer the coarsest divisor that fits within tolerance; decide binary
  versus triplet feel per bar by vote, not per event.

## Questions to answer with numbers

- F-measure and timing spread per class at 5, 10, 20 and 50 ms, raw versus refined.
- Does refinement meet the 5 ms spread target for drums? For bass? For vocals?
- Which classes are not worth timing-critical use (expect cymbals and soft vocals)?

## Deliverables

- Event backends and the lattice builder behind the stage interface.
- Result files and `docs/tracks/E.md`.
