"""Track SPLIT: the BabySlakh excerpt builder's MIDI clock and stem alignment."""

import struct
from fractions import Fraction

import numpy as np

from m2m import tier_b_slakh_split as tb


def vlq(n: int) -> bytes:
    out = [n & 0x7F]
    n >>= 7
    while n:
        out.append(0x80 | (n & 0x7F))
        n >>= 7
    return bytes(reversed(out))


def midi_file(path, division=96):
    """Tempo 120 BPM, then 60 BPM from tick 192; notes at ticks 96 and 288."""
    ev = b""
    ev += vlq(0) + b"\xff\x51\x03" + (500000).to_bytes(3, "big")
    ev += vlq(0) + b"\xff\x58\x04\x03\x02\x18\x08"  # 3/4
    ev += vlq(96) + b"\x90\x3c\x64"  # tick 96: C4 on
    ev += vlq(96) + b"\x80\x3c\x00"  # tick 192: off
    ev += vlq(0) + b"\xff\x51\x03" + (1000000).to_bytes(3, "big")  # tick 192: 60 BPM
    ev += vlq(96) + b"\x90\x40\x50"  # tick 288: E4 on (running status next)
    ev += vlq(48) + b"\x40\x00"  # tick 336: velocity 0 = off
    ev += vlq(0) + b"\xff\x2f\x00"
    data = b"MThd" + struct.pack(">IHHH", 6, 0, 1, division) + b"MTrk"
    data += struct.pack(">I", len(ev)) + ev
    path.write_bytes(data)


def test_midi_clock(tmp_path):
    p = tmp_path / "a.mid"
    midi_file(p)
    m = tb.parse_midi(p)
    assert [(n.on, n.off, n.pitch) for n in m["notes"]] == [(96, 192, 60), (288, 336, 64)]
    clock = tb.TickClock(m["tempos"], m["division"])
    assert clock.seconds(96) == Fraction(1, 2)
    assert clock.seconds(192) == Fraction(1)
    assert clock.seconds(288) == Fraction(2)  # one beat at 60 BPM
    assert clock.tick_at(Fraction(2)) == 288
    assert tb.bar_entries(m["sigs"], 96) == [(0, 3)]


def test_clock_drift_of_a_rounded_tempo():
    a = tb.TickClock([(0, 521738)], 96)
    b = tb.TickClock([(0, 521739)], 96)
    # 1 us per quarter note over 1000 quarter notes: 1 ms.
    assert abs(tb.clock_drift_ms(a, b, 96000) - 1.0) < 1e-9


def test_attack_start_alignment_finds_a_constant_latency():
    sr = tb.SR
    x = np.zeros(sr * 12)
    rng = np.random.default_rng(0)
    latency = int(0.004 * sr)  # 4 ms
    onsets = [int(sr * (0.5 + 0.9 * k)) for k in range(12)]
    t = np.arange(int(0.3 * sr)) / sr
    for s in onsets:
        a = s + latency
        x[a : a + len(t)] += 0.5 * np.sin(2 * np.pi * 220 * t) * np.exp(-t / 0.08)
    x += 1e-5 * rng.standard_normal(len(x))
    al = tb.stem_alignment(x, onsets)
    assert al["method"] == "attack_start"
    assert abs(al["shift_ms"] - 4.0) < 0.3
    assert al["mad_ms"] < 0.3


def test_truth_lengths_end_at_the_excerpt():
    from m2m import lattice

    per_beat = 22050  # 120 BPM at 44.1 kHz
    tm = {
        "kind": "piecewise_constant",
        "anchors": [
            {"beat": [k, 0, 1], "sample": k * per_beat, "display_bpm": "120.000"}
            for k in range(8)
        ],
        "time_signatures": [{"beat": [0, 0, 1], "numerator": 4, "denominator": 4}],
        "confidence": 1.0,
        "warnings": [],
    }
    del tm["anchors"][-1]["display_bpm"]
    n = 4 * per_beat  # the excerpt: beats 0 to 4; its last sample is n - 1
    cut = lattice.Snapper(tm, 44100, lattice.settings(None), n)
    free = lattice.Snapper(tm, 44100, lattice.settings(None))
    # inside the excerpt: unchanged
    assert tb.truth_length(cut, Fraction(1), per_beat, per_beat, 4) == (per_beat, Fraction(2))
    # held from beat 3 to beat 5: ends at the last sample; end_beat the grid position below
    assert tb.truth_length(cut, Fraction(3), 3 * per_beat, 2 * per_beat, 4) == (
        n - 1 - 3 * per_beat,
        Fraction(15, 4),
    )
    # without the excerpt's length (as before 0.2.0) nothing is cut
    assert tb.truth_length(free, Fraction(3), 3 * per_beat, 2 * per_beat, 4) == (
        2 * per_beat,
        Fraction(5),
    )


def test_test_split_selection_is_a_seeded_shuffle(tmp_path):
    for k in (1876, 1877, 1878, 1879, 1880):
        (tmp_path / f"Track{k:05d}").mkdir()
        (tmp_path / f"Track{k:05d}" / "all_src.mid").write_bytes(b"")
    (tmp_path / "Track01881").mkdir()  # no all_src.mid: not a song
    order = tb.seeded_order(tmp_path, 2100)
    assert sorted(order) == [f"Track{k:05d}" for k in range(1876, 1881)]
    assert order == tb.seeded_order(tmp_path, 2100)
    assert any(tb.seeded_order(tmp_path, s) != order for s in range(5))


def test_test_split_excerpts_need_drums_bass_and_guitar_or_piano():
    full = {"drums": 40, "bass": 20, "guitar": 0, "piano": 16, "other": 0}
    assert tb.missing_groups(full, tb.REQUIRED_PARTS) == []
    assert tb.missing_groups({**full, "bass": 15}, tb.REQUIRED_PARTS) == ["bass"]
    assert tb.missing_groups({**full, "piano": 3}, tb.REQUIRED_PARTS) == ["guitar or piano"]
    assert tb.missing_groups({"drums": 0}, tb.BABYSLAKH.required) == []
