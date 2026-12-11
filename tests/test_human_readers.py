"""Track H's readers (m2m.human) and closeness metric (m2m.closeness), on hand-made inputs."""

from __future__ import annotations

import struct
from fractions import Fraction as F

import numpy as np

from m2m import closeness, osu
from m2m.human import bms, clonehero, osumania, simfile
from m2m.human.clock import BeatClock

# ------------------------------------------------------------------------------------ #
# Clock
# ------------------------------------------------------------------------------------ #


def test_clock_tempo_change_stop_delay_warp():
    c = BeatClock([(F(0), F(120)), (F(4), F(60))], origin=F(1, 10))
    assert c.time(F(0)) == F(1, 10)
    assert c.time(F(4)) == F(1, 10) + 2
    assert c.time(F(5)) == F(1, 10) + 3
    assert c.time(F(-1)) == F(1, 10) - F(1, 2)  # first tempo extended backwards
    s = BeatClock([(F(0), F(120))], stops=[(F(2), F(1, 4))])
    assert s.time(F(2)) == 1  # notes at the stop's beat come before it
    assert s.time(F(3)) == F(3, 2) + F(1, 4)
    d = BeatClock([(F(0), F(120))], delays=[(F(2), F(1, 4))])
    assert d.time(F(2)) == 1 + F(1, 4)  # the delay comes before the notes at its beat
    w = BeatClock([(F(0), F(120))], warps=[(F(2), F(2))])
    assert w.time(F(4)) == 1 and w.in_warp(F(3)) and not w.in_warp(F(4))


# ------------------------------------------------------------------------------------ #
# StepMania
# ------------------------------------------------------------------------------------ #

SM = """#TITLE:t;
#MUSIC:song.ogg;
#OFFSET:-0.250;
#BPMS:0.000=120.000,4.000=240.000;
#STOPS:2.000=0.500;
#NOTES:
     dance-single:
     someone:
     Hard:
     9:
     0,0,0,0,0:
1000
0100
0000
0020
,
0000
0030
M000
000F
;
"""


def test_sm_offset_stops_holds():
    (c,) = simfile.parse(SM)
    assert (c.mode, c.difficulty, c.level, c.lanes) == ("dance-single", "Hard", 9.0, 4)
    assert [(n.beat, n.lane, n.kind) for n in c.notes] == [
        (F(0), 0, "tap"),
        (F(1), 1, "tap"),
        (F(3), 2, "hold"),
    ]
    t = [n.time for n in c.notes]
    assert t[0] == F(1, 4)  # beat 0 at -OFFSET
    assert t[1] == F(1, 4) + F(1, 2)
    assert t[2] == F(1, 4) + F(3, 2) + F(1, 2)  # after the stop at beat 2
    hold = c.notes[2]
    assert hold.end_beat == F(5) and hold.end_time == F(1, 4) + 2 + F(1, 2) + F(1, 4)
    assert c.audio == ["song.ogg"]


SSC = """#VERSION:0.83;
#OFFSET:0;
#BPMS:0=60;
#NOTEDATA:;
#STEPSTYPE:dance-single;
#DIFFICULTY:Challenge;
#METER:12;
#BPMS:0=120;
#WARPS:1=1;
#NOTES:
2000
0100
0000
DL00
;
"""


def test_ssc_split_timing_warps_and_outfox_tails():
    (c,) = simfile.parse(SSC)
    assert c.meta["split_timing"] == ["BPMS", "WARPS"]
    assert [(n.beat, n.lane, n.kind, n.end_beat) for n in c.notes] == [(F(0), 0, "hold", F(3))]
    assert c.notes[0].end_time == F(1)  # beats 1-2 warped away at 120 BPM
    assert c.lanes == 4


# ------------------------------------------------------------------------------------ #
# BMS
# ------------------------------------------------------------------------------------ #

BMS = """#PLAYER 1
#TITLE x
#BPM 120
#PLAYLEVEL 5
#DIFFICULTY 3
#WAV01 kick.wav
#WAV02 snare.ogg
#WAV0A bgm.ogg
#BPM01 240
#STOP01 48
#LNOBJ ZZ
#00102:0.5
#00101:0A00
#00111:0100
#00212:0200
#00303:00F0
#00308:0001
#00309:00000001
#00351:0102
#00413:01000000ZZ000000
#RANDOM 2
#IF 1
#00515:01
#ENDIF
#IF 2
#00516:01
#ENDIF
"""


def test_bms_measures_tempo_stops_long_notes_random():
    s = bms.parse(BMS, file="x.bme")
    c = s.chart
    assert (c.mode, c.difficulty, c.level) == ("bms-5k", "HYPER", 5.0)
    by = [(n.beat, n.lane, n.kind, n.end_beat, n.sound) for n in c.notes]
    # Measure 1 is half a measure (2 beats): measure 2 starts at beat 6, measure 3 at 10.
    assert (F(4), 1, "tap", None, "kick.wav") in by
    assert (F(6), 2, "tap", None, "snare.ogg") in by
    assert (F(10), 1, "hold", F(12), "kick.wav") in by  # channel 51 pair
    assert (F(14), 3, "hold", F(16), "kick.wav") in by  # LNOBJ ZZ ends it
    assert (F(18), 5, "tap", None, "kick.wav") in by  # random value 1
    assert not any(n.lane == 0 for n in c.notes)  # the #IF 2 branch is skipped
    clock = s.clock
    # 120 BPM to beat 12, where channel 03 (F0) and 08 (#BPM01) both set 240.
    assert clock.time(F(10)) == 5
    assert clock.time(F(12)) == 6
    # STOP01 = 48/192 of a measure = 1 beat at 240 BPM = 1/4 s, after the notes at beat 13.
    assert clock.time(F(13)) == F(25, 4)
    assert clock.time(F(16)) == 6 + 1 + F(1, 4)
    assert [x.wav for x in s.bgm] == ["0A"] and s.bgm[0].beat == F(4)
    assert "random" in " ".join(s.warnings)


# ------------------------------------------------------------------------------------ #
# Clone Hero
# ------------------------------------------------------------------------------------ #

CHART = """[Song]
{
  Offset = 0.5
  Resolution = 192
}
[SyncTrack]
{
  0 = TS 4
  0 = B 120000
  768 = B 60000
}
[ExpertSingle]
{
  0 = N 0 0
  192 = N 1 96
  192 = N 5 0
  960 = N 7 0
}
[ExpertDrums]
{
  0 = N 0 0
  0 = N 2 0
  0 = N 66 0
  192 = N 3 0
}
"""


def test_chart_offset_delay_sustain_drums():
    ini = {"delay": "100", "pro_drums": "True"}
    charts = {c.id: c for c in clonehero.parse_chart(CHART, ini)}
    g = charts["ch.guitar.ch-guitar.Expert"]
    assert [(n.beat, n.lane, n.kind) for n in g.notes] == [
        (F(0), 0, "tap"),
        (F(1), 1, "hold"),
        (F(5), 5, "tap"),
    ]
    assert g.notes[0].time == F(1, 2) + F(1, 10)  # Offset plus delay
    assert g.notes[1].end_time == F(6, 10) + F(3, 4)
    assert g.notes[2].time == F(6, 10) + 2 + 1  # 4 beats at 120, then 1 at 60
    assert ("forced", "1") in g.notes[1].attrs
    d = charts["ch.drums.ch-drums.Expert"]
    assert [(n.lane, dict(n.attrs).get("cymbal")) for n in d.notes] == [
        (0, None),
        (2, "1"),
        (3, None),
    ]


def _vlq(n: int) -> bytes:
    out = [n & 0x7F]
    n >>= 7
    while n:
        out.append(0x80 | (n & 0x7F))
        n >>= 7
    return bytes(reversed(out))


def _track(events: list[tuple[int, bytes]]) -> bytes:
    data, last = b"", 0
    for tick, ev in sorted(events, key=lambda e: e[0]):
        data += _vlq(tick - last) + ev
        last = tick
    data += b"\x00\xff\x2f\x00"
    return b"MTrk" + struct.pack(">I", len(data)) + data


def test_mid_drums_toms_and_guitar_sustains():
    div = 480
    tempo = _track([(0, b"\xff\x51\x03" + (500000).to_bytes(3, "big"))])
    name = b"PART DRUMS"
    drums = _track(
        [
            (0, b"\xff\x03" + bytes([len(name)]) + name),
            (0, b"\x90\x60\x64"),
            (10, b"\x80\x60\x00"),  # expert kick
            (480, b"\x90\x6f\x64"),
            (490, b"\x80\x6f\x00"),  # tom marker 111 (blue)
            (480, b"\x90\x63\x64"),
            (490, b"\x80\x63\x00"),  # expert blue: a tom
            (960, b"\x90\x62\x64"),
            (970, b"\x80\x62\x00"),  # expert yellow: a cymbal
        ]
    )
    gname = b"PART GUITAR"
    guitar = _track(
        [
            (0, b"\xff\x03" + bytes([len(gname)]) + gname),
            (0, b"\x90\x60\x64"),
            (100, b"\x80\x60\x00"),  # short: a tap
            (480, b"\x90\x61\x64"),
            (960, b"\x80\x61\x00"),  # one beat: a sustain
        ]
    )
    mid = b"MThd" + struct.pack(">IHHH", 6, 1, 3, div) + tempo + drums + guitar
    charts = {c.id: c for c in clonehero.parse_mid(mid, {"pro_drums": "1", "delay": "-20"})}
    d = charts["ch.drums.ch-drums.Expert"]
    assert [(n.time, n.lane, dict(n.attrs).get("cymbal")) for n in d.notes] == [
        (F(-1, 50), 0, None),
        (F(1, 2) - F(1, 50), 3, None),
        (F(1) - F(1, 50), 2, "1"),
    ]
    g = charts["ch.guitar.ch-guitar.Expert"]
    assert [(n.lane, n.kind) for n in g.notes] == [(0, "tap"), (1, "hold")]
    assert g.notes[1].end_time == F(1) - F(1, 50)


def test_sng_round_trip():
    mask = bytes(range(16, 32))
    files = {"notes.chart": CHART.encode(), "song.opus": bytes(range(256)) * 3}
    meta = {"delay": "5", "name": "x"}
    mblob = b"".join(
        struct.pack("<i", len(k)) + k.encode() + struct.pack("<i", len(v)) + v.encode()
        for k, v in meta.items()
    )
    header_len = 6 + 4 + 16 + 16 + len(mblob) + 16
    index_len = sum(1 + len(n) + 16 for n in files)
    pos = header_len + index_len + 8
    index, payload = b"", b""
    for n, data in files.items():
        index += bytes([len(n)]) + n.encode() + struct.pack("<QQ", len(data), pos + len(payload))
        payload += bytes(b ^ mask[i % 16] ^ (i & 0xFF) for i, b in enumerate(data))
    blob = (
        b"SNGPKG"
        + struct.pack("<I", 1)
        + mask
        + struct.pack("<QQ", len(mblob), len(meta))
        + mblob
        + struct.pack("<QQ", index_len, len(files))
        + index
        + struct.pack("<Q", len(payload))
        + payload
    )
    m, out = clonehero.read_sng(blob)
    assert m["delay"] == "5" and out == files
    charts, audio = clonehero.read_folder(out, ini=m)
    assert audio == ["song.opus"]
    assert charts[0].notes[0].time == F(1, 2) + F(5, 1000)


# ------------------------------------------------------------------------------------ #
# osu!mania
# ------------------------------------------------------------------------------------ #


def _osu(version: int) -> str:
    return f"""osu file format v{version}

[General]
AudioFilename: a.mp3
Mode: 3

[Metadata]
Version:Hard

[Difficulty]
CircleSize:7

[TimingPoints]
0,500,4,2,0,50,1,0

[HitObjects]
36,192,1000,1,0,0:0:0:0:
475,192,1250,128,0,1750:0:0:0:0:
"""


def test_osu_mania_lanes_holds_early_versions():
    c = osumania.from_beatmap(osu.parse(_osu(14)))
    assert c.mode == "mania-7k" and c.lanes == 7
    assert [(n.time, n.lane, n.kind, n.end_time) for n in c.notes] == [
        (F(1), 0, "tap", None),
        (F(5, 4), 6, "hold", F(7, 4)),
    ]
    old = osumania.from_beatmap(osu.parse(_osu(4)))
    assert old.notes[0].time == F(1) + F(24, 1000)


# ------------------------------------------------------------------------------------ #
# Closeness
# ------------------------------------------------------------------------------------ #


def test_closeness_onsets_tolerances_holds():
    sr = 1000
    human = {
        "start": np.array([1000, 1005, 2000, 3000, 4000]),
        "end": np.array([-1, -1, 2600, -1, -1]),
    }
    ours = {"start": np.array([1004, 2012, 3040, 5000]), "end": np.array([-1, 2650, -1, -1])}
    on = closeness.onsets(human["start"], human["end"], sr)
    assert list(on[0]) == [1000, 2000, 3000, 4000]  # the chord at 1000/1005 is one onset
    r = closeness.song(ours, human, sr, span=(0, 6000))
    assert r["n_ours"] == 4 and r["n_human"] == 4
    assert r["recall_5ms"] == 0.25 and r["recall_20ms"] == 0.5 and r["recall_50ms"] == 0.75
    assert r["precision_50ms"] == 0.75
    assert r["hold_precision"] == 1.0 and r["hold_recall"] == 1.0
    assert r["hold_end_within_50ms"] == 1.0 and r["hold_end_within_20ms"] == 0.0
    assert closeness.tier_by_name("Challenge") == "expert"
    assert closeness.tier_by_name("ANOTHER") == "expert"
    assert closeness.tier_by_name("Edit:Expert+") == "expert"
    assert closeness.tier_by_density(2.0, {"easy": 1.0, "normal": 1.9, "hard": 3.0}) == "normal"


def test_closeness_shift_corruption_moves_tight_keys_only():
    rng = np.random.default_rng(0)
    sr = 1000
    t = np.sort(rng.choice(np.arange(0, 120_000, 125), 400, replace=False))
    base = closeness.song({"start": t}, {"start": t}, sr)
    shifted = closeness.song({"start": t + 15}, {"start": t}, sr)
    assert base["f1_5ms"] == 1.0 and shifted["f1_5ms"] == 0.0 and shifted["f1_10ms"] == 0.0
    assert shifted["f1_20ms"] == 1.0 and abs(shifted["offset_ms"] - 15) < 1e-9
