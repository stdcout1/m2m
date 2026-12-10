"""m2m.vocal_ref: the reference labeller of vocal note onsets (track V, truth)."""

from __future__ import annotations

import numpy as np
import pytest
from scipy.signal import lfilter

from m2m import vocal_ref as vr

SR = 44100
MS = SR / 1000.0


def _vowel(n: int, gcis: np.ndarray, f=(700.0, 1200.0, 2600.0)) -> np.ndarray:
    """Impulses at the glottal closures through three formant resonators."""
    e = np.zeros(n)
    e[gcis] = 1.0
    y = e
    for fc in f:
        r = np.exp(-np.pi * 80.0 / SR)
        th = 2 * np.pi * fc / SR
        y = lfilter([1.0], [1.0, -2 * r * np.cos(th), r * r], y)
    return y / np.max(np.abs(y))


def test_settings_reject_unknown_parameters():
    assert vr.settings({"level_db": 6.0})["level_db"] == 6.0
    with pytest.raises(KeyError):
        vr.settings({"no_such": 1})


def test_zff_epochs_sit_on_one_crossing_set_of_the_closures():
    """Zero-frequency epochs fall on the closures on the rising crossings for one polarity
    and on the falling ones for the other (the labeller tries both)."""
    t0 = int(round(SR / 180.0))
    gcis = np.arange(int(0.1 * SR), int(0.5 * SR), t0)
    x = _vowel(int(0.6 * SR), gcis) + np.random.default_rng(0).normal(0, 1e-4, int(0.6 * SR))
    p = vr.settings(None)
    inner = gcis[5:-5]
    best = []
    for sign in (1.0, -1.0):
        z = vr.zff(vr.prep(sign * x, SR, p), SR, float(t0), p)
        sets = [vr.epochs_of(z)[0], vr.epochs_of(-z)[0]]
        best.append(
            min(np.max(np.abs([e[np.argmin(np.abs(e - g))] - g for g in inner])) for e in sets)
        )
    assert max(best) <= 1 * MS  # within a millisecond of every closure, either polarity


def _p(**kw):
    return {**vr.settings(kw), "_ms": MS}


def test_level_crossing_is_interpolated_in_db():
    t = np.arange(20) * 5.0 * MS  # cycle centres every 5 ms
    db = np.concatenate([np.full(5, -40.0), np.linspace(-40, 0, 9)[1:], np.zeros(7)])
    pw = 10 ** (db / 10)
    lv = vr.level_landmarks(t, pw, False, 14, _p(), t_ref=float(t[5]))
    # -10 dB is reached 6 rises of 5 dB after the valley at -40 dB: between cycles 10 and 11
    k = int(np.nonzero(db >= -10)[0][0])
    assert lv["vowel_onset"] == pytest.approx(float(t[k]))
    assert lv["attack_peak"] == pytest.approx(float(t[12]))
    assert lv["rise_db"] == pytest.approx(40.0)
    assert lv["recross"] is False
    assert lv["sens_ms"] == pytest.approx(2.0)  # +-1 dB on a rise of 1 dB per ms


def test_level_crossing_after_a_break_starts_at_the_first_cycle_when_above():
    t = np.arange(10) * 4.0 * MS
    pw = 10 ** (np.array([-6.0, -3, -1, 0, 0, 0, 0, 0, 0, 0]) / 10)
    lv = vr.level_landmarks(t, pw, True, 3, _p(), t_ref=0.0)
    assert lv["vowel_onset"] == pytest.approx(0.0)
    assert lv["rise_db"] is None


def test_no_rise_through_the_level_gives_no_onset():
    t = np.arange(10) * 4.0 * MS
    pw = 10 ** (np.array([-5.0, -4, -3, -2, -1, 0, 0, 0, 0, 0]) / 10)
    lv = vr.level_landmarks(t, pw, False, 6, _p(), t_ref=float(t[2]))
    assert lv["vowel_onset"] is None


def test_robust_needs_every_condition():
    ok = {"vowel_onset": 1, "sens_ms": 0.5, "recross": False, "marginal": False, "pre_above": False}
    p = vr.settings(None)
    assert vr.robust(ok, p)
    for k, v in (
        ("sens_ms", 5.0),
        ("recross", True),
        ("marginal", True),
        ("pre_above", True),
        ("vowel_onset", None),
    ):
        assert not vr.robust({**ok, k: v}, p)


def _note(sign: float):
    n = int(1.0 * SR)
    t0 = int(round(SR / 200.0))
    start = int(0.4 * SR)
    gcis = np.arange(start, int(0.8 * SR), t0)
    x = _vowel(n, gcis) * 0.3
    x[start - 50 : start + 2000] *= np.linspace(0, 1, 2050) ** 2  # a 46 ms attack
    x += np.random.default_rng(1).normal(0, 1e-4, n)
    hint = [{"onset": start + int(10 * MS), "pitch_hz": 200.0}]
    return vr.label_notes(sign * x, SR, hint)[0], start, t0


def test_label_notes_on_a_vowel_from_silence():
    lb, start, t0 = _note(1.0)
    assert lb["context"] == "silence"
    assert lb["voicing_start"] is not None and start <= lb["voicing_start"] <= start + 2050
    assert lb["chart_time"] == lb["vowel_onset"]
    # The band power follows the amplitude ramp squared: (u / 2050) ** 4 reaches -10 dB
    # at u = 2050 * 10 ** (-1 / 4), within a period of the curve's grid and cycle sampling
    expected = start - 50 + 2050 * 10 ** (-0.25)
    assert abs(lb["vowel_onset"] - expected) <= t0
    assert _note(1.0)[0] == lb  # deterministic


def test_vowel_onset_does_not_depend_on_polarity():
    a, _s, _t0 = _note(1.0)
    b, _s, _t0 = _note(-1.0)
    assert abs(a["vowel_onset"] - b["vowel_onset"]) <= 0.25 * MS
    assert abs(a["voicing_start"] - b["voicing_start"]) <= 0.25 * MS
