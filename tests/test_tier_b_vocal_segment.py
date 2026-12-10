"""m2m.tier_b_vocal_segment: note hints from an F0 track and band power."""

from __future__ import annotations

import numpy as np

from m2m import tier_b_vocal_segment as sg

SR, HOP = 44100, 441


def test_runs_steps_and_dips_start_notes():
    n = 300  # 3 s of 10 ms frames
    f0 = np.full(n, np.nan)
    f0[20:120] = 220.0  # a note
    f0[120:200] = 220.0 * 2 ** (3 / 12)  # a step of 300 cents, no break
    f0[230:290] = 196.0  # a new run
    pdb = np.full(n, -20.0)
    pdb[250:254] = -40.0  # a 20 dB dip inside the last run
    notes = sg.segment(f0, HOP, SR, pdb)
    kinds = [(round(nt["onset"] / HOP), nt["boundary"]) for nt in notes]
    assert kinds[0] == (20, "run")
    assert kinds[1][1] == "step" and abs(kinds[1][0] - 120) <= 1
    assert kinds[2] == (230, "run")
    assert kinds[3][1] == "dip" and 250 <= kinds[3][0] <= 253
    assert len(notes) == 4
    assert abs(notes[1]["pitch_hz"] - 220.0 * 2**0.25) < 1.0


def test_short_runs_and_gaps():
    f0 = np.full(100, np.nan)
    f0[10:14] = 300.0  # 40 ms: too short
    f0[30:50] = 300.0
    f0[52:70] = 300.0  # a 2-frame gap is filled
    notes = sg.segment(f0, HOP, SR, np.zeros(100))
    assert [round(nt["onset"] / HOP) for nt in notes] == [30]


def test_evaluate_is_one_to_one():
    ev = sg.evaluate([1.0, 1.01, 2.0], [1.0, 3.0], 0.05)
    assert ev["matched"] == 1 and ev["precision"] == round(1 / 3, 4) and ev["recall"] == 0.5
