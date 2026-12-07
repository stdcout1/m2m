# Track S: separation and its effect on timing

Read `tracks/_COMMON.md` first.

## Goal

Decide whether stems come before onset timing, and which separator to use. The
research found separation helps downbeats, structure and kick/snare identity, does not
help beat tracking, and has never been measured for timing below 50 ms
(`research/notes/source_separation.md`, section 4). That missing measurement is this
track's main output.

## Variants: a matrix, not a list

Separator:

| Variant | Notes |
|---|---|
| `none` | Mixture only. |
| `hpss` | Harmonic-percussive separation, no neural model. Cheap control. |
| `htdemucs_ft` | Baseline neural separator via `audio-separator`. Demucs is archived and its weight licence is disputed; record it as `unverified`. |
| `roformer` or `scnet` | A current mask-based model via `audio-separator`. One study found SCNet-XL the most faithful to drum attacks. |
| `drum_substems` | Optional: kick/snare/hat sub-separation. Research says kick and snare separate well, cymbals badly. |

Timing source for an event's `sample`:

| Variant | Notes |
|---|---|
| `stem` | Refine against the stem's onset envelope. |
| `mixture` | Refine against the mixture's envelope, band-limited to the instrument. |
| `hybrid` | Use the mixture peak when it agrees with the stem peak within a few ms, otherwise the stem peak. |

## Measurements

- Per separator: constant bias and spread of attack times against true stems (Tier A
  and E-GMD-based mixes), found by comparing onset envelopes of separated and true
  stems. Store the bias with the backend.
- Event timing error distribution for each cell of the matrix, with a fixed detector.
- Determinism: the same input twice must give identical stems. Fix seeds; reject
  backends that cannot be made repeatable.
- Chunking: check events near chunk boundaries. Do not use `audio-separator`'s
  long-file chunk mode, which concatenates without crossfade.
- Per-stem energy flags, so later stages skip stems with nothing in them. One paper
  dropped 24 of 65 songs for a weak drum stem.
- Loudness-normalise the separator input; it cut drum-stem loss on heavily limited
  masters in one study.
- Cost per minute of audio on CPU and on the GPU you have.

Do not use generative or latent-space separators. They trade sample alignment for
perceptual quality.

## Deliverables

- Separation backends behind the stage interface, with stored bias and energy flags.
- The matrix as result files, and a recommendation in `docs/tracks/S.md`: which
  separator, which timing source, and whether separation is worth its cost at all for
  timing, as opposed to identity.
