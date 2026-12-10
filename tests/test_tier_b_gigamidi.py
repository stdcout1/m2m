"""Track B: the MIDI reader, the SoundFont renderer's exact note starts, and the GigaMIDI
builder's catalogue rules."""

import math
import struct

import numpy as np
import pytest

from m2m import midifile, sf2
from m2m import tier_b_gigamidi as tg

SR = 44100


def vlq(n: int) -> bytes:
    out = [n & 0x7F]
    n >>= 7
    while n:
        out.append(0x80 | (n & 0x7F))
        n >>= 7
    return bytes(reversed(out))


def track(events: list[tuple[int, bytes]]) -> bytes:
    body, last = b"", 0
    for tick, msg in sorted(events, key=lambda e: e[0]):
        body += vlq(tick - last) + msg
        last = tick
    body += vlq(0) + b"\xff\x2f\x00"
    return b"MTrk" + struct.pack(">I", len(body)) + body


def smf(tracks: list[bytes], division: int = 96) -> bytes:
    return b"MThd" + struct.pack(">IHHH", 6, 1, len(tracks), division) + b"".join(tracks)


def test_channel_state_is_shared_across_tracks_and_set_before_notes():
    # Track 0 sets channel 0's program, volume and pan at tick 0; track 1 plays at tick 0.
    t0 = track(
        [
            (0, b"\xff\x51\x03" + (500000).to_bytes(3, "big")),
            (0, b"\xff\x03\x05Setup"),
            (0, b"\xc0\x1d"),  # program 29
            (0, b"\xb0\x07\x7f"),  # volume 127
            (0, b"\xb0\x0b\x40"),  # expression 64
            (0, b"\xb0\x0a\x00"),  # pan hard left
        ]
    )
    t1 = track(
        [(0, b"\x90\x40\x64"), (48, b"\x80\x40\x00"), (96, b"\x99\x24\x70"), (97, b"\x89\x24\x00")]
    )
    song = midifile.parse(smf([t0, t1]))
    a, b = song.notes
    assert (a.on, a.off, a.pitch, a.program, a.channel, a.track, a.drum) == (
        0,
        48,
        64,
        29,
        0,
        1,
        False,
    )
    assert a.volume == pytest.approx(64 / 127) and a.pan == 0
    assert b.drum and b.channel == 9 and b.pitch == 36
    assert song.track_names == {0: "Setup"}


def test_sustain_pedal_holds_released_notes_and_a_restrike_ends_them():
    t = track(
        [
            (0, b"\xb0\x40\x7f"),  # pedal down
            (0, b"\x90\x3c\x64"),
            (10, b"\x80\x3c\x00"),  # key up under the pedal
            (20, b"\x90\x3e\x64"),
            (30, b"\x80\x3e\x00"),
            (40, b"\x90\x3c\x50"),  # C4 struck again while held: the held C4 ends here
            (50, b"\x80\x3c\x00"),
            (60, b"\xb0\x40\x00"),  # pedal up: D4 and the second C4 end
        ]
    )
    notes = midifile.parse(smf([t])).notes
    got = [(n.on, n.key_off, n.off, n.pitch) for n in notes]
    assert got == [(0, 10, 40, 60), (20, 30, 60, 62), (40, 50, 60, 60)]


# ------------------------------------------------------------------------------------ #
# A SoundFont small enough to write here: one preset, one instrument, one sample.
# ------------------------------------------------------------------------------------ #


def chunk(cid: bytes, body: bytes) -> bytes:
    return cid + struct.pack("<I", len(body)) + body + (b"\0" if len(body) & 1 else b"")


def tiny_sf2(path, samples: np.ndarray, *, loop=None, gens=(), drum=False, root=60, rate=SR):
    data = samples.astype("<i2").tobytes() + b"\0" * 92  # 46 zero samples after it
    info = chunk(b"ifil", struct.pack("<HH", 2, 1)) + chunk(b"INAM", b"tiny\0\0")
    sdta = chunk(b"smpl", data)
    bank = 128 if drum else 0
    phdr = struct.pack("<20sHHHIII", b"p", 0, bank, 0, 0, 0, 0)
    phdr += struct.pack("<20sHHHIII", b"EOP", 0, 0, 1, 0, 0, 0)
    pbag = struct.pack("<HH", 0, 0) + struct.pack("<HH", 1, 0)
    pmod = b"\0" * 10
    pgen = struct.pack("<Hh", sf2.INSTRUMENT, 0) + struct.pack("<Hh", 0, 0)
    inst = struct.pack("<20sH", b"i", 0) + struct.pack("<20sH", b"EOI", 0)
    igens = [*gens, (sf2.SAMPLE_ID, 0)]
    if loop is not None:
        igens = [(sf2.SAMPLE_MODES, 1), *igens]
    igen = b"".join(struct.pack("<Hh", g, v) for g, v in igens) + struct.pack("<Hh", 0, 0)
    ibag = struct.pack("<HH", 0, 0) + struct.pack("<HH", len(igens), 0)
    inst = struct.pack("<20sH", b"i", 0) + struct.pack("<20sH", b"EOI", 1)
    n = len(samples)
    ls, le = loop if loop is not None else (0, 0)
    shdr = struct.pack("<20sIIIIIBbHH", b"s", 0, n, ls, le, rate, root, 0, 0, 1)
    shdr += struct.pack("<20sIIIIIBbHH", b"EOS", 0, 0, 0, 0, 0, 0, 0, 0, 0)
    pdta = b"".join(
        chunk(k, v)
        for k, v in (
            (b"phdr", phdr),
            (b"pbag", pbag),
            (b"pmod", pmod),
            (b"pgen", pgen),
            (b"inst", inst),
            (b"ibag", ibag),
            (b"imod", b"\0" * 10),
            (b"igen", igen),
            (b"shdr", shdr),
        )
    )
    body = b"sfbk" + b"".join(
        chunk(b"LIST", kind + payload)
        for kind, payload in ((b"INFO", info), (b"sdta", sdta), (b"pdta", pdta))
    )
    path.write_bytes(chunk(b"RIFF", body))
    return sf2.SoundFont(path)


def test_a_voice_starts_at_its_fractional_note_on(tmp_path):
    step = np.full(2000, 16384, dtype=np.int16)  # sounds from its first sample
    sf = tiny_sf2(tmp_path / "a.sf2", step)
    for t_on in (1000.0, 1000.25, 1000.999, 1001.0):
        out = np.zeros((4000, 2))
        sf2.render_voice(sf, sf2.Voice(t_on, 3000.0, 60, 127, 0, 0, False, 1.0, 0.0), SR, out)
        first = int(np.nonzero(out[:, 0])[0][0])
        assert first == math.ceil(t_on)


def test_pitch_ratio_and_loop(tmp_path):
    # A 100-sample ramp, looped over its second half; played an octave up it reads 2 per sample.
    ramp = np.arange(100, dtype=np.int16) * 100
    sf = tiny_sf2(tmp_path / "b.sf2", ramp, loop=(50, 100))
    out = np.zeros((200, 2))
    sf2.render_voice(sf, sf2.Voice(0.0, 190.0, 72, 127, 0, 0, False, 1.0, -1.0), SR, out)
    left = out[:, 0] / out[1, 0] * 2  # sample position read at each output sample
    assert left[1:5] == pytest.approx([2, 4, 6, 8])
    assert np.all(out[60:180, 0] > 0)  # the loop keeps it sounding past the sample's end


def test_onset_meter_times_a_note_by_its_attack_start(tmp_path):
    x = np.zeros(4000, dtype=np.int16)
    x[441:] = 20000  # 10 ms of silence, then a step
    sf = tiny_sf2(tmp_path / "c.sf2", x)
    meter = tg.OnsetMeter(sf)
    sample, offset, rise = meter(sf2.Voice(5000.5, 9000.0, 60, 100, 0, 0, False, 1.0, 0.0))
    # The step sounds from 5000.5 + 441; the 1 ms RMS at 10 % names the next whole sample.
    assert sample == 5000 + offset and sample - (5000.5 + 441) == pytest.approx(0.5)
    assert rise == pytest.approx(0.0, abs=0.05)


def test_exclusive_class_cuts_the_earlier_note(tmp_path):
    x = np.full(20000, 10000, dtype=np.int16)
    sf = tiny_sf2(tmp_path / "d.sf2", x, gens=[(sf2.EXCLUSIVE, 1)], drum=True)
    voices = [
        sf2.Voice(0.0, 15000.0, 46, 100, 0, 0, True, 1.0, 0.0, 9),
        sf2.Voice(5000.0, 5100.0, 42, 100, 0, 0, True, 1.0, 0.0, 9),
    ]
    cut = sf2.exclusive_cuts(sf, voices)
    assert cut[0].t_cut == 5000.0 and cut[1].t_cut is None
    out = np.zeros((12000, 2))
    sf2.render_voice(sf, cut[0], SR, out)
    assert out[4999, 0] > 0 and out[5000 + int(sf2.CUT_FADE_S * SR) + 2 :, 0].max() == 0


# ------------------------------------------------------------------------------------ #
# Catalogue rules
# ------------------------------------------------------------------------------------ #


def test_artist_and_title_keys_join_spellings():
    assert len({tg.artist_key(a) for a in ("AC/DC", "ACDC", "AC DC", "ac dc")}) == 1
    assert tg.artist_key("The Beatles") == tg.artist_key("Beatles")
    assert tg.artist_key("Jackson Michael") == tg.artist_key("Michael Jackson")
    assert tg.artist_key("Guns N' Roses") == tg.artist_key("Guns N’ Roses")
    assert tg.title_key("How Many More Times.3") == tg.title_key("How Many More Times")
    assert tg.title_key("Dude Looks Like A Lady (Karaoke)") == "dude looks like a lady"
    assert tg.title_key("1979") == "1979"


def test_timing_kind():
    assert tg.timing_kind({"off_grid_share": {"drums": 0.0, "bass": 0.05}}) == "grid"
    assert tg.timing_kind({"off_grid_share": {"drums": 0.8, "bass": 0.0}}) == "live"
    assert tg.timing_kind({"off_grid_share": {"drums": 0.0, "guitar": 0.6}}) is None


def test_features_and_whole_song_rule():
    tempo = (0, b"\xff\x51\x03" + (500000).to_bytes(3, "big"))
    drums, bass, gtr = [tempo], [(0, b"\xc1\x21")], [(0, b"\xc2\x1d")]
    for beat in range(0, 2 * 200):  # 200 s at 120 BPM
        tick = beat * 96
        drums += [(tick, b"\x99\x24\x64"), (tick + 10, b"\x89\x24\x00")]
        bass += [(tick, b"\x91\x28\x64"), (tick + 90, b"\x81\x28\x00")]
        gtr += [(tick + 1, b"\x92\x40\x64"), (tick + 90, b"\x82\x40\x00")]  # off the grid
    song = midifile.parse(smf([track(drums), track(bass), track(gtr)]))
    f = tg.features(song)
    assert f["parts"] == {"bass": 400, "drums": 400, "guitar": 400}
    assert f["off_grid_share"] == {"bass": 0.0, "drums": 0.0, "guitar": 1.0}
    assert f["coverage"] == 1.0 and f["drum_coverage"] == 1.0
    assert tg.whole_song(f, tg.GENRES["rock"]) is None
    assert tg.whole_song({**f, "duration_s": 90.0}, tg.GENRES["rock"]) == "length"
