"""Tier A generator: sounds have no artefacts that a detector could take for an onset."""

from fractions import Fraction

import numpy as np
import pytest

from m2m import synth


@pytest.mark.parametrize(
    "stem,cls,pitch",
    [("bass", "note", 45), ("other", "note", 69), ("other", "bowed", 57), ("other", "pad", 57)],
)
def test_note_off_never_steps_up(stem, cls, pitch):
    # Generator 0.1.0 started the release from 1.0 after an 0.85 sustain: a 1.4 dB step at
    # every note-off, which spectral flux sees as an onset about one note before the next.
    dur = int(0.5 * synth.SR)
    x = synth.render_sound(
        synth.Note(Fraction(0), stem, cls, 1.0, pitch=pitch), dur, np.random.default_rng(0)
    )
    w = int(0.005 * synth.SR)

    def rms(seg):
        return float(np.sqrt(np.mean(seg**2)))

    before, after = rms(x[dur - w : dur]), rms(x[dur : dur + w])
    assert after <= before * 1.02, f"{cls} on {stem}: {after / before:.3f}x louder after note-off"
