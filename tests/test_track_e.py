"""Track E helpers: Tier B alignment and MIDI parsing, ADTOF peak picking."""

import struct

import numpy as np

from m2m import tier_b_egmd as tb
from m2m.backends import events_adtof

SR = 44100


def _clicks(times, n, rng):
    x = rng.normal(0, 1e-4, (n, 2))
    for t in times:
        k = np.arange(400)
        x[t : t + 400, :] += (np.exp(-k / 80) * np.sin(2 * np.pi * 180 * k / SR))[:, None]
    return x


def test_estimate_offset_recovers_a_constant_shift():
    rng = np.random.default_rng(0)
    midi = np.cumsum(rng.integers(int(0.09 * SR), int(0.4 * SR), 80)) + SR
    n = int(midi[-1] + SR)
    for shift_ms in (-61.0, -3.0, 0.0, 17.5):
        shift = round(shift_ms * SR / 1000)
        r = tb.estimate_offset(_clicks(midi + shift, n, rng), SR, midi)
        assert r["reliable"]
        assert abs(r["offset_ms"] - shift_ms) < 0.1, (shift_ms, r)


def _smf(division, events):
    """Type-0 SMF from (delta, bytes) events."""
    body = b""
    for delta, data in events:
        v, out = delta, [delta & 0x7F]
        while v > 0x7F:
            v >>= 7
            out.insert(0, (v & 0x7F) | 0x80)
        body += bytes(out) + data
    body += b"\x00\xff\x2f\x00"
    return (
        b"MThd"
        + struct.pack(">IHHH", 6, 0, 1, division)
        + b"MTrk"
        + struct.pack(">I", len(body))
        + body
    )


def test_parse_midi_note_ons_and_tempo():
    data = _smf(
        480,
        [
            (0, b"\xff\x51\x03" + (500000).to_bytes(3, "big")),  # 120 BPM
            (0, b"\x99\x24\x64"),  # kick, channel 10
            (480, b"\x99\x26\x50"),  # snare one beat later
            (0, b"\x89\x24\x00"),  # note-off: ignored
            (240, b"\x99\x2a\x00"),  # velocity 0 = note-off: ignored
        ],
    )
    m = tb.parse_midi(data)
    assert m["division"] == 480
    assert [(t, p, v) for t, _c, p, v in m["notes"]] == [(0, 36, 100), (480, 38, 80)]
    assert tb.tick_to_seconds(480, m["tempos"], 480) == 0.5


def test_adtof_peak_picker_finds_separate_hits():
    act = np.zeros(300)
    for k, h in ((50, 0.9), (52, 0.5), (120, 0.6), (200, 0.1)):
        act[k] = max(act[k], h)
        act[k - 1] = max(act[k - 1], h / 2)
        act[k + 1] = max(act[k + 1], h / 3)
    peaks = events_adtof.pick_peaks(act, 0.22)
    assert peaks == [50, 120]  # 52 is 20 ms after a larger peak; 200 is under threshold
    assert 49.5 <= events_adtof._subframe(act, 50) < 50.0
