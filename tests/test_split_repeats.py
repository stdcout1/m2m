"""events.bp_attack_split: a Basic Pitch note over repeated plucks is cut at each re-attack."""

from __future__ import annotations

import numpy as np

from m2m.backends import events_split_notes as esn
from m2m.backends.events_split_repeats import BpAttackSplit

SR = 44100


def plucks(times: list[float], length_s: float, f0: float = 55.0) -> np.ndarray:
    t = np.arange(int(length_s * SR)) / SR
    y = np.zeros_like(t)
    for t0 in times:
        u = t - t0
        on = u >= 0
        y[on] += sum(np.sin(2 * np.pi * h * f0 * u[on]) / h for h in range(1, 6)) * np.exp(
            -u[on] / 0.15
        )
    return 0.3 * y


def test_repeated_plucks_are_cut_and_a_single_note_is_not():
    x = plucks([0.5, 0.75, 1.0, 1.25], 2.5)
    b = BpAttackSplit()
    merged = esn.Note("bass", 0.5 * SR, 1.5 * SR, 33, 0.5, 0.9, None)
    out, info = b.split_repeats("bass", x, SR, [merged])
    starts = sorted(n.start / SR for n in out)
    assert len(out) == 4, starts
    assert all(abs(s - t) < 0.03 for s, t in zip(starts, [0.5, 0.75, 1.0, 1.25], strict=True))
    assert out[-1].end == merged.end and info["notes_cut"] == 1
    single = plucks([0.5], 2.5)
    out, _ = b.split_repeats("bass", single, SR, [merged])
    assert len(out) == 1
    out, info = b.split_repeats("guitar", x, SR, [merged])
    assert len(out) == 1 and info == {}
