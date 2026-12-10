"""Track SPLIT: the RWC-P excerpt builder's MIDI tracks, F0 check and beat-annotation tempo map."""

import struct

import numpy as np

from m2m import tier_b_rwc_p_split as rw


def vlq(n: int) -> bytes:
    out = [n & 0x7F]
    n >>= 7
    while n:
        out.append(0x80 | (n & 0x7F))
        n >>= 7
    return bytes(reversed(out))


def track(body: bytes) -> bytes:
    return b"MTrk" + struct.pack(">I", len(body)) + body


def test_tracks_keep_their_names_programs_and_notes(tmp_path):
    t0 = vlq(0) + b"\xff\x51\x03" + (500000).to_bytes(3, "big") + vlq(0) + b"\xff\x2f\x00"
    name = b"MELODY "
    t1 = vlq(0) + b"\xff\x03" + vlq(len(name)) + name + vlq(0) + b"\xc3\x49"
    t1 += vlq(0) + b"\x93\x3c\x64" + vlq(96) + b"\x83\x3c\x00" + vlq(0) + b"\xff\x2f\x00"
    t2 = vlq(0) + b"\xff\x03\x05DRUMS" + vlq(48) + b"\x99\x24\x70" + vlq(48) + b"\x24\x00"
    t2 += vlq(0) + b"\xff\x2f\x00"
    p = tmp_path / "x.mid"
    p.write_bytes(b"MThd" + struct.pack(">IHHH", 6, 1, 3, 96) + track(t0) + track(t1) + track(t2))
    m = rw.parse_midi_tracks(p)
    assert m["division"] == 96 and m["tempos"] == [(0, 500000)]
    mel, drums = m["tracks"][1], m["tracks"][2]
    assert (mel.name, mel.program, mel.channels) == ("MELODY", 0x49, {3})
    assert [(n.on, n.off, n.pitch) for n, _ in mel.notes] == [(0, 96, 60)]
    assert [(n.on, n.off, n.pitch) for n, _ in drums.notes] == [(48, 96, 36)]
    assert rw.part_of_track(mel, {1}) == "vocals"
    assert rw.part_of_track(drums, {1}) == "drums"
    mel.program = 33
    assert rw.part_of_track(mel, set()) == "bass"


def test_vocal_notes_pair_with_voicing_onsets_one_to_one():
    t = np.round(np.arange(0, 3, 0.01), 2)
    f0 = np.zeros_like(t)
    f0[(t >= 0.52) & (t < 1.0)] = 440.0  # A4 from 0.52 s: voicing onset at 0.515 s
    f0[(t >= 1.0) & (t < 1.5)] = 493.88  # B4 legato from 1.00 s: no voicing onset
    f0[(t >= 1.70) & (t < 1.72)] = 440.0  # two frames: too short to be an onset
    f0[(t >= 2.03) & (t < 2.4)] = 261.63  # C4 from 2.03 s: onset at 2.025 s
    p = rw._midi_pitch(f0)
    onsets = rw.voicing_onsets(t, p)
    assert [round(o, 3) for o, _ in onsets] == [0.515, 2.025]
    notes = [(0.50, 1.0, 69), (1.03, 1.5, 71), (2.0, 2.4, 60), (2.1, 2.4, 60)]
    assert rw.match_voicing(notes, onsets) == {0: 0, 2: 1}  # note 3 loses to the nearer note 2
    assert rw.match_voicing([(0.50, 1.0, 72)], onsets) == {}  # pitch too far from A4
    low = [(on, off, pitch - 12) for on, off, pitch in notes[:3]]  # written an octave low
    assert rw.octave_correction(low, t, p) == 12
    s = rw._stats([20.0, -30.0])
    assert s["n"] == 2 and s["within_20ms"] == 0.5 and s["within_50ms"] == 1.0


def test_tempo_map_has_an_anchor_per_beat_and_bars_from_downbeats():
    beats = [(0.5 * k, k % 4 + 1) for k in range(12)]  # 120 BPM, 4/4, downbeat at 0.0 s
    beats[8:] = [(0.5 * k, (k - 8) % 3 + 1) for k in range(8, 12)]  # then bars of 3
    tm = rw.tempo_map_doc(beats, b0_time=2.0, start=1.0, n=int(4.0 * rw.SR))
    assert tm["anchors"][0] == {"beat": [0, 0, 1], "sample": rw.SR, "display_bpm": "120.000"}
    assert [a["beat"][0] for a in tm["anchors"]] == list(range(len(tm["anchors"])))
    assert tm["time_signatures"] == [
        {"beat": [0, 0, 1], "numerator": 4, "denominator": 4},
        {"beat": [4, 0, 1], "numerator": 3, "denominator": 4},
    ]
