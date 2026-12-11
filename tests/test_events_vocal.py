"""Track V (detect): vocal onset features and the vocal_* events backends, on synthetic voices
with known landmarks (no Basic Pitch: notes are built by hand)."""

from __future__ import annotations

import numpy as np
import pytest

from m2m import vocal_ref
from m2m.backends import events_split_notes as esn
from m2m.backends import events_vocal_bp as evb
from m2m.backends import events_vocal_lib as vl
from m2m.jsonio import write_json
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


def test_first_held_maximum_is_the_truth_labellers_peak_rule():
    # within 6 dB of the maximum (12) from 3.0 on, and not exceeded in the next 2 points
    w = np.array([0.0, 1.0, 5.0, 10.0, 9.0, 8.0, 12.0, 11.0])
    assert vl.first_held_maximum(w, 0, 6, 10 ** (-6 / 10), 2) == 3
    assert vl.first_held_maximum(w, 0, 6, 10 ** (-6 / 10), 3) == 6  # 12 comes within 3 points
    assert vl.first_held_maximum(w, 0, 6, 10 ** (-0.5 / 10), 2) == 6  # 10 is 0.8 dB under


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
    # the chart landmark is the truth labeller's vowel onset (6 ms into this 5 ms attack)
    lab = vocal_ref.label_notes(x, SR, [{"onset": s, "pitch_hz": 196.0} for s in starts])
    assert all(abs(t - n["chart_time"]) <= 0.0015 * SR for t, n in zip(times, lab, strict=True))
    assert info["anchor_samples"] < 0
    # the broadband variant (0.2.0's timing) is at the start of the voice
    broad = make_backend(
        "events", "vocal_bp_periodic_broad", {"reference": "frame", "anchor_min": 2}
    )
    times, how, _info = broad.note_times("vocals", x, SR, notes)
    assert how == ["rise"] * 3
    assert all(abs(t - s) <= 0.003 * SR for t, s in zip(times, starts, strict=True))


def test_orphans_are_dropped_or_shifted(monkeypatch, tmp_path):
    rng = np.random.default_rng(6)
    starts = [20000, 50000, 80000]
    x = np.zeros(110000)
    for s in starts:
        x += voice(len(x), s, 196.0) * (np.arange(len(x)) < s + 20000)
    x += rng.normal(0, 1e-4, len(x))
    notes = [esn.Note("vocals", s + 500, s + 9000, 55, 0.5, 0.6) for s in starts]
    # Basic Pitch re-articulating the last held note: same pitch, no quiet point, no transition
    notes.append(esn.Note("vocals", 89500, 99000, 55, 0.5, 0.6))
    b = make_backend("events", "vocal_bp_periodic", {"reference": "frame", "anchor_min": 2})
    _times, how, _info = b.note_times("vocals", x, SR, notes)
    assert how == ["rise"] * 3 + [evb.DROPPED]
    kept = make_backend(
        "events", "vocal_bp_periodic", {"reference": "frame", "anchor_min": 2, "orphans": "shift"}
    )
    times, how, _info = kept.note_times("vocals", x, SR, notes)
    assert how[:3] == ["rise"] * 3 and how[3].endswith("+shift")
    assert times[3] < 89500  # Basic Pitch's time plus the (negative) anchor shift

    def fake_detect(self, inp, out_dir):  # the base writes timing.json and one row per note
        write_json(
            out_dir / "timing.json",
            {
                "stems": {
                    "vocals": {"notes": [[0, 0, 55, h] for h in ("rise", evb.DROPPED, "legato")]}
                }
            },
        )
        return [{"sample": i} for i in range(3)]

    monkeypatch.setattr(esn._RetimedBasicPitch, "detect", fake_detect)
    assert [r["sample"] for r in b.detect(None, tmp_path)] == [0, 2]


def test_no_vocal_stem_gives_no_notes(monkeypatch, tmp_path):
    # the parent returns before writing timing.json when the song has no vocal stem (Tier A)
    monkeypatch.setattr(esn._RetimedBasicPitch, "detect", lambda self, inp, out_dir: [])
    for key in ("vocal_bp_periodic", "vocal_bp_periodic_broad"):
        assert make_backend("events", key).detect(None, tmp_path) == []


def test_unknown_peak_rule_fails():
    x = voice(SR, 20000, 200.0)
    with pytest.raises(ValueError):
        vl.periodic_rise(x, SR, 20500, 55, {**evb.PERIODIC_DEFAULTS, "peak": "median"})


def test_fogd_peaks_at_a_rise():
    from scipy.signal import fftconvolve

    from m2m.backends import events_vocal_vop as vop

    e = np.zeros(1000)
    e[500:] = 1.0
    out = fftconvolve(e, vop.fogd(101, 12.5), mode="same")
    assert abs(int(np.argmax(out)) - 500) <= 1 and out.max() > 0


def test_vocal_bp_vop_times_near_the_vowel():
    starts = [20000, 50000, 80000]
    x = np.zeros(110000)
    for s in starts:
        x += voice(len(x), s, 196.0) * (np.arange(len(x)) < s + 20000)
    x += np.random.default_rng(4).normal(0, 1e-4, len(x))
    notes = [esn.Note("vocals", s + 500, s + 15000, 55, 0.5, 0.6) for s in starts]
    b = make_backend("events", "vocal_bp_vop", {"reference": "frame", "anchor_min": 2})
    assert b.info.measures_time
    times, how, _info = b.note_times("vocals", x, SR, notes)
    assert how == ["vop"] * 3
    assert all(abs(t - s) <= 0.010 * SR for t, s in zip(times, starts, strict=True))


def test_vocal_voicing_finds_notes_and_pitch_changes():

    n = 3 * SR
    m = np.full(n, np.nan)
    m[int(0.5 * SR) : int(1.2 * SR)] = 57.0  # a note after silence
    m[int(1.6 * SR) : int(2.0 * SR)] = 60.0  # another, then legato to 64 at 2.0 s
    m[int(2.0 * SR) : int(2.6 * SR)] = 64.0
    f0 = np.where(np.isnan(m), 0.0, 440.0 * 2 ** ((np.nan_to_num(m) - 69) / 12))
    x = 0.2 * pulses(f0) * ~np.isnan(m) + np.random.default_rng(5).normal(0, 1e-4, n)
    b = make_backend("events", "vocal_voicing")
    assert b.info.measures_time and b.info.license == "MIT"
    notes, _info = b.notes(x, SR)
    got = [(round(nt["sample"] / SR, 3), round(nt["pitch"]), nt["how"]) for nt in notes]
    assert [g[1] for g in got] == [57, 60, 64], got
    assert abs(got[0][0] - 0.5) <= 0.003 and abs(got[1][0] - 1.6) <= 0.003, got
    assert abs(got[2][0] - 2.0) <= 0.007, got  # an abrupt change: a split or a short gap
