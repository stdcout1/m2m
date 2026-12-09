"""Track SPLIT note timing (m2m.backends.events_split_notes), without the Basic Pitch env."""

from __future__ import annotations

import numpy as np
import pytest

from m2m import dsp
from m2m.audio import CanonicalAudio
from m2m.backends import events_split_notes as esn
from m2m.stages import StageInputs, make_backend

SR = 44100


def test_vertex_recovers_a_parabola_on_uneven_spacing():
    t = np.array([0.0, 256.0, 324.0])  # a window seam: the next frame only 68 samples on
    peak = 200.0
    y = 1.0 - ((t - peak) / 300.0) ** 2
    assert esn.vertex(t, y) == pytest.approx(peak)
    # Even spacing: the usual 0.5 (a - c) / (a - 2b + c).
    t = np.array([-1.0, 0.0, 1.0])
    a, b, c = 0.2, 0.9, 0.5
    assert esn.vertex(t, np.array([a, b, c])) == pytest.approx(0.5 * (a - c) / (a - 2 * b + c))
    # The middle point must be a maximum.
    assert esn.vertex(t, np.array([0.9, 0.5, 0.2])) is None


def test_subframe_time_interpolates_the_pitch_bin():
    hop = 256 * SR / esn.MODEL_SR
    samples = [1000 + hop * j for j in range(-3, 4)]
    onset = [[0.0, v, 0.0] for v in (0.1, 0.2, 0.4, 0.9, 0.7, 0.3, 0.1)]
    note = esn.Note("bass", samples[3], samples[3] + 5000, 40, 0.5, 0.9)
    note.ctx = {"samples": samples, "onset": onset, "inferred": onset, "frame": onset}
    t = esn.subframe_time(note, "onset", "parabolic")
    a, b, c = 0.4, 0.9, 0.7
    assert t == pytest.approx(samples[3] + hop * 0.5 * (a - c) / (a - 2 * b + c))
    tc = esn.subframe_time(note, "onset", "centroid")
    assert samples[3] < tc < samples[3] + hop / 2  # pulled towards the larger neighbour


def test_harmonic_bins_follow_the_pitch():
    bins = esn.harmonic_bins(69, 512, SR, 4, 8000.0)  # A4: 440, 880, 1320, 1760 Hz
    centres = bins * SR / 512
    for k in range(1, 5):
        assert np.min(np.abs(centres - 440.0 * k)) < SR / 512
    assert 0 not in esn.harmonic_bins(28, 512, SR, 8, 8000.0)  # 41 Hz rounds to bin 0: dropped


def test_local_spectra_match_the_dsp_stft():
    x = np.random.default_rng(0).standard_normal(SR // 4)
    spec = esn.LocalSpectra(x, SR, 512, 1.0)
    full = dsp.stft_mag(x, 512, spec.hop)
    np.testing.assert_allclose(spec.mag(40, 60), full[40:61], atol=1e-9)
    np.testing.assert_allclose(spec.mag(0, 3), full[0:4], atol=1e-9)


def _tone(onset_s: float, pitch: int, seconds: float = 1.0, attack_ms: float = 4.0) -> np.ndarray:
    n = int(seconds * SR)
    t = np.arange(n) / SR
    f0 = 440.0 * 2 ** ((pitch - 69) / 12)
    env = np.clip((t - onset_s) / (attack_ms / 1000.0), 0.0, 1.0) * np.exp(
        -np.maximum(t - onset_s, 0)
    )
    return sum(np.sin(2 * np.pi * f0 * k * t) / k for k in range(1, 6)) * env * 0.3


def test_noteband_finds_a_tone_onset_and_guards_an_empty_band():
    onset = 0.5
    x = _tone(onset, 69)
    p = make_backend("events", "bp_noteband").params
    true = onset * SR
    notes = [
        esn.Note(
            "other", true + 0.005 * SR, true + 0.3 * SR, 69, 0.5, 0.9
        ),  # Basic Pitch 5 ms late
        esn.Note("other", true, true + 0.3 * SR, 105, 0.5, 0.9),  # A7: nothing in its band
    ]
    centres = [n.start for n in notes]
    res = esn.noteband_times(x, SR, notes, centres, {**p, "rule": "rise"})
    (t1, how1, db1), (t2, how2, db2) = res
    assert how1 == "rise" and abs(t1 - true) < 0.003 * SR
    assert db1 > -3.0
    assert t2 is None and how2 == "guard" and db2 < p["band_floor_db"]


def test_fluxpair_anchor_keeps_the_stems_average_and_the_onsets_spacing(monkeypatch):
    rng = np.random.default_rng(1)
    true = np.arange(20) * 0.25 * SR + SR
    bp = true + rng.uniform(-0.0058, 0.0058, len(true)) * SR  # frame quantisation
    onsets = true + 0.007 * SR  # an onset detector 7 ms late, with no spread
    notes = [esn.Note("bass", float(s), float(s) + 5000, 40, 0.5, 0.9) for s in bp]
    monkeypatch.setattr(esn, "superflux_onsets", lambda x, sr, stem: (onsets, np.ones(len(onsets))))
    b = make_backend("events", "bp_fluxpair", {"chord": "none"})
    times, how, _info = b.note_times("bass", np.zeros(10), SR, notes)
    timed, info = b.retime("bass", np.zeros(10), SR, notes, [n.start for n in notes])
    assert all(h == "pair" for h in how)
    # Spacing from the onsets (exact), level from Basic Pitch's median.
    np.testing.assert_allclose(np.diff(times), np.diff(true), atol=1e-6)
    assert info["anchor_samples"] == pytest.approx(np.median(onsets - bp), abs=0.01)
    assert abs(np.median(np.array(times) - true)) < 0.003 * SR
    # Without the anchor the onsets' own times come back, 7 ms late.
    raw = make_backend("events", "bp_fluxpair", {"anchor": "none", "chord": "none"})
    times, _how, _info = raw.note_times("bass", np.zeros(10), SR, notes)
    np.testing.assert_allclose(times, onsets)
    # A note with no onset near it keeps Basic Pitch's time.
    lone = esn.Note("bass", float(true[-1] + SR), float(true[-1] + SR) + 5000, 40, 0.5, 0.9)
    times, how, _info = b.note_times("bass", np.zeros(10), SR, [*notes, lone])
    assert how[-1] == "unpaired" and times[-1] == lone.start


def _pluck(onset_s: float, pitch: int, seconds: float, decay_s: float = 0.1) -> np.ndarray:
    """A low plucked note: 6 ms linear attack, phase 0 at its start, exponential decay."""
    t = np.arange(int(seconds * SR)) / SR - onset_s
    f0 = 440.0 * 2 ** ((pitch - 69) / 12)
    env = np.clip(t / 0.006, 0.0, 1.0) * np.exp(-np.maximum(t, 0.0) / decay_s)
    return sum(np.sin(2 * np.pi * f0 * k * t) / k for k in range(1, 6)) * env * 0.3


def test_attack_start_follows_the_truth_rule_and_skips_a_legato_note():
    from m2m.tier_b_slakh_split import attack_start_offsets

    p = make_backend("events", "bp_attack").params
    x = _pluck(0.5, 33, 1.5)  # A1, 55 Hz: an 18 ms period
    true = int(0.5 * SR)
    late = true + 0.02 * SR  # an envelope feature 20 ms after the start
    (start,) = esn.attack_starts(x, SR, [late], p)
    (offset_ms,) = attack_start_offsets(x, [true])  # the truth builder on the same note
    assert start is not None and abs(start - (true + offset_ms * SR / 1000)) <= 1
    # A note rising out of a louder held one has no quiet point.
    held = _pluck(0.3, 45, 1.5, decay_s=2.0) * 3.0
    (legato,) = esn.attack_starts(held + x, SR, [late], p)
    assert legato is None


def test_attack_backend_times_only_its_stems(monkeypatch):
    true = np.arange(12) * int(0.4 * SR) + int(0.5 * SR)
    x = sum(_pluck(t / SR, 33, 6.0) for t in true)
    (offset,) = esn.attack_starts(
        _pluck(0.5, 33, 1.5), SR, [0.52 * SR], make_backend("events", "bp_attack").params
    )
    offset -= 0.5 * SR  # where the rule puts one such note's start
    onsets = true + 0.02 * SR  # paired onsets 20 ms after each start
    notes = [esn.Note("bass", float(s) + 300, float(s) + 9000, 33, 0.5, 0.9) for s in true]
    monkeypatch.setattr(esn, "superflux_onsets", lambda x, sr, stem: (onsets, np.ones(len(onsets))))
    att = make_backend("events", "bp_attack", {"chord": "none"})
    flux = make_backend("events", "bp_fluxpair", {"chord": "none"})
    times, how, info = att.note_times("bass", x, SR, notes)
    assert all(h == "attack" for h in how)
    np.testing.assert_allclose(times, true + offset, atol=0.00025 * SR)  # tails of earlier notes
    assert info["attack_shift_samples"] < 0  # the starts are before the paired onsets
    other = [esn.Note("piano", n.start, n.end, n.pitch, n.amp, n.onset) for n in notes]
    assert att.note_times("piano", x, SR, other)[0] == flux.note_times("piano", x, SR, other)[0]


def test_chord_times_share_one_time():
    notes = [esn.Note("piano", 1000.0, 9000.0, p, 0.5, 0.9) for p in (60, 64, 67)]
    notes.append(esn.Note("piano", 5000.0, 9000.0, 72, 0.5, 0.9))
    out = esn.chord_times(notes, [1010.0, 990.0, 1030.0, 5005.0])
    assert out == [1010.0, 1010.0, 1010.0, 5005.0]


def test_detect_keeps_basic_pitch_notes_and_moves_only_their_start(tmp_path, monkeypatch):
    sr = SR
    x = _tone(0.5, 57, seconds=2.0)
    audio = CanonicalAudio(tmp_path / "a.flac", (x[:, None] * 32767).astype(np.int16), sr)
    scale = esn.MODEL_SR / sr
    start = int(round(0.5 * sr * scale)) + 60  # 22050-Hz samples, a few ms late
    hop = 256
    ctx = {
        "samples": [start + hop * j for j in range(-3, 4)],
        "onset": [[0, v, 0] for v in (0.1, 0.2, 0.5, 0.9, 0.6, 0.2, 0.1)],
        "inferred": [[0, v, 0] for v in (0.1, 0.2, 0.5, 0.9, 0.6, 0.2, 0.1)],
        "frame": [[0, 0.5, 0]] * 7,
    }
    result = {
        "notes": {"mix": [[start, start + 9000, 57, 0.6, 0.9]]},
        "context": {"mix": [ctx]},
    }
    monkeypatch.setattr(esn, "run_basic_pitch", lambda *a, **k: result)
    inp = StageInputs(audio=audio, audio_meta={}, work_dir=tmp_path)
    for key in ("bp_subframe", "bp_noteband", "bp_fluxpair"):
        b = make_backend("events", key, {"anchor_min": 1} if key != "bp_subframe" else None)
        out = tmp_path / key
        out.mkdir()
        rows = b.detect(inp, out)
        assert len(rows) == 1
        r = rows[0]
        assert (r["stem"], r["class"], r["pitch_midi"]) == ("mix", "note", 57)
        assert r["confidence"] == 0.9 and r["strength"] == 0.6 and r["timing_confidence"] == 0.3
        assert r["bp_sample"] == int(round(start / scale))
        assert r["sample"] + r["duration_samples"] == int(round((start + 9000) / scale))
        assert (out / "timing.json").exists()
    sub = make_backend("events", "bp_subframe")
    out = tmp_path / "again"
    out.mkdir()
    r = sub.detect(inp, out)[0]
    assert r["sample"] != r["bp_sample"]  # interpolated towards the larger neighbour
