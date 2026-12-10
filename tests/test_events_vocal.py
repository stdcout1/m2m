"""Track V (detect): vocal onset features and the vocal_* events backends, on synthetic voices
with known landmarks (no Basic Pitch: notes are built by hand)."""

from __future__ import annotations

import numpy as np
import pytest

from m2m.backends import events_split_notes as esn
from m2m.backends import events_vocal_bp as evb
from m2m.backends import events_vocal_lib as vl
from m2m.stages import make_backend

SR = 44100


def pulses(f0: np.ndarray, rng=None) -> np.ndarray:
    """A band-limited glottal-like source: harmonics 1/k of the running phase of f0."""
    phase = 2 * np.pi * np.cumsum(f0) / SR
    out = np.zeros(len(f0))
    for k in range(1, 30):
        out += np.where(k * f0 < 5000, np.sin(k * phase) / k, 0.0)
    return out


def voice(n: int, start: int, f0: float, attack_ms: float = 5.0, level: float = 0.3) -> np.ndarray:
    x = np.zeros(n)
    m = n - start
    env = np.minimum(1.0, np.arange(m) / (attack_ms * SR / 1000.0))
    x[start:] = level * env * pulses(np.full(m, f0)) / 3.0
    return x


def test_periodic_power_rises_at_a_voiced_start():
    x = voice(SR, 20000, 200.0, attack_ms=0.1)
    x += np.random.default_rng(0).normal(0, 1e-4, len(x))
    t, p, r, lag, _e = vl.periodic_power(
        x, 19000, 22000, vl.note_lags(vl.hz_midi(200.0), SR, 1.0), 10
    )
    assert np.all(r[t < 19500] < 0.6)  # noise before
    assert np.all(r[t > 20300] > 0.95)  # one period after the start: fully periodic
    assert np.all(np.abs(lag[t > 20300] - SR / 200.0) <= 1)
    on = t[np.argmax(p > 0.5 * p.max())]
    assert 20000 <= on <= 20000 + SR / 200.0  # the half-power point lies within one period


def test_periodic_rise_times_the_vowel_not_an_unvoiced_consonant():
    rng = np.random.default_rng(1)
    vowel = 30000
    x = voice(SR, vowel, 220.0)
    burst = slice(vowel - int(0.06 * SR), vowel)  # 60 ms of /s/: loud noise
    x[burst] += rng.normal(0, 0.05, burst.stop - burst.start)
    x += rng.normal(0, 1e-4, len(x))
    ref = vowel + 0.012 * SR  # Basic Pitch: about a frame late
    t, how = vl.periodic_rise(x, SR, ref, vl.hz_midi(220.0), evb.PERIODIC_DEFAULTS)
    assert t is not None and how > 12
    assert abs(t - vowel) <= 0.003 * SR, (t - vowel) / SR * 1000


def test_periodic_rise_needs_a_quiet_point():
    x = pulses(np.full(SR, 220.0)) * 0.1  # voiced throughout: no onset to find
    t, why = vl.periodic_rise(x, SR, SR // 2, vl.hz_midi(220.0), evb.PERIODIC_DEFAULTS)
    assert t is None and why == "noquiet"


def test_transition_midpoint_of_a_glide():
    n = SR
    g0, g1 = 22050, 22050 + int(0.04 * SR)  # 40 ms glide from 60 to 64, midpoint at 20 ms
    m = np.full(n, 60.0)
    m[g0:g1] = 60 + 4 * (np.arange(g1 - g0) / (g1 - g0))
    m[g1:] = 64.0
    x = 0.2 * pulses(440.0 * 2 ** ((m - 69) / 12)) + np.random.default_rng(2).normal(0, 1e-4, n)
    p = {**evb.PERIODIC_DEFAULTS, **evb.LEGATO_DEFAULTS}
    t, _ = vl.transition_midpoint(x, SR, g0 + 0.03 * SR, 60, 64, p)
    assert t is not None
    assert abs(t - (g0 + 0.02 * SR)) <= 0.003 * SR


def test_first_maximum_takes_the_attack_peak():
    w = np.concatenate(
        [np.zeros(10), np.linspace(0, 1, 10), np.linspace(1, 0.6, 5), np.linspace(0.6, 2, 20)]
    )
    k = int(np.argmax(w))
    assert vl.first_maximum(w, 0, k, 0.4, 1) == 19
    assert vl.first_maximum(w, 0, k, 0.6, 1) == k  # the bump is under 60 % of the maximum


def test_previous_notes():
    N = esn.Note
    notes = [
        N("vocals", 0, 1000, 60, 0.5, 0.5),
        N("vocals", 1000, 2000, 62, 0.5, 0.5),
        N("vocals", 5000, 6000, 64, 0.5, 0.5),
    ]
    assert evb.previous_notes(notes, 100) == [None, 0, None]


def test_vocal_bp_periodic_retimes_notes():
    rng = np.random.default_rng(3)
    starts = [20000, 50000, 80000]
    x = np.zeros(110000)
    for s in starts:
        x += voice(len(x), s, 196.0) * (np.arange(len(x)) < s + 20000)
    x += rng.normal(0, 1e-4, len(x))
    notes = [esn.Note("vocals", s + 500, s + 15000, 55, 0.5, 0.6) for s in starts]
    b = make_backend("events", "vocal_bp_periodic", {"reference": "frame", "anchor_min": 2})
    assert b.info.measures_time and b.info.license == "Apache-2.0"
    assert b.params["stems"] == ["vocals"]
    times, how, info = b.note_times("vocals", x, SR, notes)
    assert how == ["rise"] * 3
    assert all(abs(t - s) <= 0.003 * SR for t, s in zip(times, starts, strict=True))
    assert info["anchor_samples"] < 0


def test_unknown_peak_rule_fails():
    x = voice(SR, 20000, 200.0)
    with pytest.raises(ValueError):
        vl.periodic_rise(x, SR, 20500, 55, {**evb.PERIODIC_DEFAULTS, "peak": "median"})
