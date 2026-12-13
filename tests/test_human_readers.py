"""Track H's readers (m2m.human) and closeness metric (m2m.closeness), on hand-made inputs."""

from __future__ import annotations

import struct
from fractions import Fraction as F

import numpy as np
import pytest

from m2m import closeness, osu
from m2m.human import bms, build, clonehero, osumania, sets, simfile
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


def _sng(files: dict[str, bytes], meta: dict[str, str], mask: bytes = bytes(range(16, 32))):
    """An `.sng` package laid out as Chorus Encore's are (a section's length counts its own
    count field; the data length is the files' total)."""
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
    return (
        b"SNGPKG"
        + struct.pack("<I", 1)
        + mask
        + struct.pack("<QQ", len(mblob) + 8, len(meta))
        + mblob
        + struct.pack("<QQ", index_len + 8, len(files))
        + index
        + struct.pack("<Q", len(payload))
        + payload
    )


def test_sng_round_trip():
    files = {"notes.chart": CHART.encode(), "song.opus": bytes(range(256)) * 3}
    m, out = clonehero.read_sng(_sng(files, {"delay": "5", "name": "x"}))
    assert m["delay"] == "5" and out == files
    charts, audio = clonehero.read_folder(out, ini=m)
    assert audio == ["song.opus"]
    assert charts[0].notes[0].time == F(1, 2) + F(5, 1000)


def test_sng_index_from_the_header_alone():
    files = {"drums_1.opus": b"x" * 300, "vocals.opus": b"y" * 50, "notes.mid": b"MThd"}
    blob = _sng(files, {"pro_drums": "True"})
    head = clonehero.read_sng_index(blob)
    end = head["header_end"]
    assert [(n, s) for n, s, _ in head["files"]] == [(n, len(b)) for n, b in files.items()]
    assert head["total_size"] == len(blob) and head["meta"] == {"pro_drums": "True"}
    assert clonehero.read_sng_index(blob[:end])["files"] == head["files"]  # no file data needed
    with pytest.raises(clonehero.SngTruncated) as e:
        clonehero.read_sng_index(blob[: end - 5])
    assert e.value.need <= end
    bad = bytearray(blob)
    bad[26] += 1  # the metadata length no longer matches its pairs
    with pytest.raises(ValueError, match="metadata length"):
        clonehero.read_sng_index(bytes(bad))
    with pytest.raises(ValueError, match="unsafe"):
        clonehero.read_sng_index(_sng({"../x.opus": b"z"}, {}))


def test_rich_text_tags_leave_names():
    assert clonehero.strip_tags("<color=#FF69B4>Ra</color><b>sp</b>") == "Rasp"
    assert clonehero.strip_tags("AC/DC <3 <notatag>") == "AC/DC <3 <notatag>"
    tagged = CHART.replace("Resolution = 192", 'Resolution = 192\n  Charter = "<b>me</b>"')
    assert {c.meta["charter"] for c in clonehero.parse_chart(tagged)} == {"me"}


def _meta_ev(tick: int, mtype: int, text: bytes) -> tuple[int, bytes]:
    return tick, b"\xff" + bytes([mtype, len(text)]) + text


def _note(tick: int, length: int, pitch: int, vel: int = 100) -> list[tuple[int, bytes]]:
    return [(tick, bytes([0x90, pitch, vel])), (tick + length, bytes([0x80, pitch, 0]))]


def _sysex(tick: int, diff: int, kind: int, on: int) -> tuple[int, bytes]:
    body = b"PS\x00\x00" + bytes([diff, kind, on]) + b"\xf7"
    return tick, b"\xf0" + bytes([len(body)]) + body


def _mid(*tracks: list[tuple[int, bytes]], div: int = 480) -> bytes:
    tempo = _track([(0, b"\xff\x51\x03" + (500000).to_bytes(3, "big"))])
    return (
        b"MThd"
        + struct.pack(">IHHH", 6, 1, len(tracks) + 1, div)
        + tempo
        + b"".join(_track(t) for t in tracks)
    )


def _named(name: bytes, events: list) -> list:
    return [_meta_ev(0, 0x03, name), *events]


def test_mid_open_notes_sysex_and_enhanced_and_taps():
    bass = _named(
        b"PART BASS",
        [
            _sysex(0, 3, 1, 1),  # Expert open phrase over the first note
            *_note(0, 10, 96),
            _sysex(20, 3, 1, 0),
            *_note(480, 10, 96),  # a green note after the phrase: green
            _sysex(960, 0xFF, 4, 1),  # tap phrase, every difficulty
            *_note(960, 10, 97),
            _sysex(980, 0xFF, 4, 0),
            *_note(0, 10, 59),  # hand animation (no ENHANCED_OPENS): skipped
        ],
    )
    guitar = _named(
        b"PART GUITAR",
        [_meta_ev(0, 0x01, b"[ENHANCED_OPENS]"), *_note(0, 10, 95), *_note(480, 10, 59)],
    )
    charts = {c.id: c for c in clonehero.parse_mid(_mid(bass, guitar))}
    b = charts["ch.bass.ch-bass.Expert"]
    assert [(n.lane, dict(n.attrs)) for n in b.notes] == [
        (5, {"open": "1"}),
        (0, {}),
        (1, {"tap": "1"}),
    ]
    assert b.lanes == 6 and "ch.bass.ch-bass.Easy" not in charts
    g = charts["ch.guitar.ch-guitar.Expert"]
    assert [n.lane for n in g.notes] == [5]
    assert [n.lane for n in charts["ch.guitar.ch-guitar.Easy"].notes] == [5]


def test_mid_drums_pro_from_markers_five_lane_disco_dynamics():
    drums = _named(
        b"PART DRUMS",
        [
            _meta_ev(0, 0x01, b"[ENABLE_CHART_DYNAMICS]"),
            *_note(0, 10, 110),  # a yellow tom marker: the chart is pro (no song.ini says so)
            *_note(0, 10, 98),  # yellow under the marker: a tom
            *_note(480, 10, 98, vel=127),  # yellow cymbal, accented
            *_note(960, 10, 101, vel=1),  # five-lane green: lane 4, a tom, ghosted
            _meta_ev(1440, 0x01, b"[mix 3 drums0d]"),
            *_note(1440, 10, 97),  # disco flip: red is the hi-hat
            *_note(1920, 10, 98),  # and a yellow cymbal the snare
            _meta_ev(2400, 0x01, b"[mix 3 drums0easy]"),  # any mix event ends the flip
            *_note(2400, 10, 97),
        ],
    )
    (d,) = [c for c in clonehero.parse_mid(_mid(drums)) if c.difficulty == "Expert"]
    assert [(n.lane, dict(n.attrs)) for n in d.notes] == [
        (2, {}),
        (2, {"cymbal": "1", "accent": "1"}),
        (4, {"five_lane": "1", "ghost": "1"}),
        (2, {"disco_flip": "1", "cymbal": "1"}),
        (1, {"disco_flip": "1"}),
        (1, {}),
    ]
    plain = _named(b"PART DRUMS", [*_note(0, 10, 98)])  # no markers, no song.ini: not pro
    (p,) = [c for c in clonehero.parse_mid(_mid(plain)) if c.difficulty == "Expert"]
    assert p.notes[0].attrs == ()


def test_mid_vocals_slides_unpitched_and_text_lyrics():
    vocals = _named(
        b"PART VOCALS",
        [
            _meta_ev(0, 0x05, b"Hel-"),
            *_note(0, 100, 60),
            _meta_ev(120, 0x05, b"+"),  # a slide: no new onset; "Hel-" holds to its end
            *_note(120, 400, 62),
            _meta_ev(960, 0x01, b"lo#"),  # a lyric as a text event, spoken
            *_note(960, 60, 50),
            _meta_ev(1200, 0x01, b"[idle]"),  # a command, not a syllable
            *_note(1440, 60, 64),
            *_note(1440, 60, 96),  # vocal percussion: not a vocal note
        ],
    )
    (v,) = clonehero.parse_mid(_mid(vocals))
    assert [(n.beat, n.sound, dict(n.attrs), n.kind) for n in v.notes] == [
        (F(0), "60", {}, "hold"),
        (F(1, 4), "62", {"slide": "1"}, "hold"),
        (F(2), "50", {"unpitched": "1"}, "tap"),
        (F(3), "64", {}, "tap"),
    ]
    assert v.notes[0].end_beat == F(520, 480)  # held through the slide


def test_human_json_keeps_flags_pitch_and_slides_apart():
    vocals = _named(
        b"PART VOCALS",
        [
            _meta_ev(0, 0x05, b"a"),
            *_note(0, 60, 60),  # short: a tap with its release
            _meta_ev(60, 0x05, b"+"),
            *_note(60, 60, 62),
        ],
    )
    (v,) = clonehero.parse_mid(_mid(vocals))
    j = build.chart_json(v, 1000, F(0), 0, 10_000)
    assert len(j["notes"]) == 1 and len(j["slides"]) == 1
    s, lane, kind, end, beat, sound, attrs = j["notes"][0]
    assert (s, kind, end, sound) == (0, "tap", None, "60")
    assert attrs == {"release_sample": 125}  # held to the slide's end: tick 120, 1/4 beat
    assert j["slides"][0][5:] == ["62", {"slide": "1", "release_sample": 125}]
    drums = _named(b"PART DRUMS", [*_note(0, 10, 110), *_note(0, 10, 98), *_note(480, 10, 98)])
    (d,) = [c for c in clonehero.parse_mid(_mid(drums)) if c.difficulty == "Expert"]
    j = build.chart_json(d, 1000, F(0), 0, 10_000)
    assert [n[6] for n in j["notes"]] == [None, {"cymbal": "1"}] and "slides" not in j


def test_mix_parts_one_gain_and_stem_groups():
    a = np.full((4, 2), 20000, dtype=np.int16)
    b = np.full((3, 1), 20000, dtype=np.int16)  # shorter and mono: padded and spread
    mix, parts, gain = build.mix_parts({"drums": [a], "bass": [b]})
    assert gain == 32767 / 40000 and mix.shape == (4, 2)
    assert int(mix[0, 0]) == round(40000 * gain) and int(mix[3, 0]) == round(20000 * gain)
    assert np.abs(parts["drums"].astype(int) + parts["bass"] - mix).max() <= 1
    quiet = {"x": [np.full((2, 2), 10, dtype=np.int16)]}
    assert build.mix_parts(quiet)[2] == 1.0
    names = ["drums_1.opus", "drums_2.opus", "rhythm.opus", "song.opus", "keys.ogg", "crowd.opus"]
    assert sets.ch_stem_groups(names, {"bass", "drums"}) == {
        "drums": ["drums_1.opus", "drums_2.opus"],
        "bass": ["rhythm.opus"],  # no bass file and no rhythm part: rhythm is the bass
        "other": ["song.opus"],
        "piano": ["keys.ogg"],
    }
    assert sets.ch_stem_groups(["rhythm.ogg", "bass.ogg"], {"bass"})["other"] == ["rhythm.ogg"]
    assert sets.ch_stem_groups(["rhythm.ogg"], {"bass", "rhythm"}) == {"other": ["rhythm.ogg"]}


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


def test_midifile_pairs_note_offs_per_track_when_asked():
    """Two tracks on channel 0 play the same pitch at one tick with different releases (Clone
    Hero's PART VOCALS and HARM1). Channel-wide pairing ends both at the first note-off;
    per-track pairing gives each its own release (track H, docs/tracks/H/instrument.md)."""
    from m2m import midifile

    a = [(0, b"\x90\x40\x64"), (480, b"\x80\x40\x00")]  # track 1: a beat long
    b = [(0, b"\x90\x40\x64"), (960, b"\x80\x40\x00")]  # track 2: two beats
    data = _mid(a, b)
    wide = sorted(n.off - n.on for n in midifile.parse(data).notes)
    own = sorted((n.track, n.off - n.on) for n in midifile.parse(data, per_track=True).notes)
    assert wide != [480, 960]  # the re-strike ends track 1's note at once
    assert [d for _t, d in own] == [480, 960]
    assert own[0][0] != own[1][0]


def _mp3(path, *args):
    """A synthetic MP3 from ffmpeg's sine source (no pack file in the test)."""
    import subprocess

    from m2m import stage0

    src = "sine=frequency=440:duration=2:sample_rate=44100"
    cmd = [stage0.ffmpeg_bin(), "-v", "error", "-y", "-f", "lavfi", "-i", src, *args, str(path)]
    subprocess.run(cmd, check=True)


def _have_lame() -> bool:
    import subprocess

    from m2m import stage0

    try:
        out = subprocess.run(
            [stage0.ffmpeg_bin(), "-hide_banner", "-encoders"], capture_output=True
        )
    except stage0.DecodeError:
        return False
    return b"libmp3lame" in out.stdout


@pytest.mark.skipif(not _have_lame(), reason="ffmpeg without libmp3lame")
def test_sm_over_mp3_is_timed_as_stepmania_decodes_it(tmp_path):
    lame = ["-c:a", "libmp3lame"]
    _mp3(tmp_path / "cbr.mp3", *lame, "-b:a", "128k", "-ac", "2")  # an Info header frame
    _mp3(tmp_path / "vbr.mp3", *lame, "-q:a", "4")  # a Xing header frame
    _mp3(tmp_path / "bare.mp3", *lame, "-b:a", "128k", "-write_xing", "0")  # no header frame
    cbr = simfile.stepmania_mp3_lead(tmp_path / "cbr.mp3")
    # LAME's delay 576 + the decoder's 529, which ffmpeg trims, and the Info frame it drops.
    assert (cbr["ffmpeg_start_trim"], cbr["header_frame"], cbr["samples"]) == (1105, "Info", 2257)
    assert cbr["header_dropped_by_ffmpeg"] and cbr["rate"] == 44100
    vbr = simfile.stepmania_mp3_lead(tmp_path / "vbr.mp3")
    assert (vbr["header_frame"], vbr["samples"]) == ("Xing", 1105)  # StepMania skips Xing too
    bare = simfile.stepmania_mp3_lead(tmp_path / "bare.mp3")
    assert (bare["header_frame"], bare["samples"]) == (None, 0)

    for name, lead in (("cbr.mp3", F(2257, 44100)), ("vbr.mp3", F(1105, 44100)), ("song.ogg", 0)):
        (tmp_path / "a.sm").write_text(SM.replace("#MUSIC:song.ogg;", f"#MUSIC:{name};"))
        (c,) = simfile.read(tmp_path / "a.sm")
        assert [n.time for n in c.notes] == [F(1, 4) - lead, F(3, 4) - lead, F(9, 4) - lead]
        assert c.notes[2].end_time == F(1, 4) + 2 + F(1, 2) + F(1, 4) - lead
        assert ("stepmania_mp3_lead" in c.meta) == (lead != 0)
    (tmp_path / "a.sm").write_text(SM.replace("#MUSIC:song.ogg;", "#MUSIC:bare.mp3;"))
    bare_sm = SM.replace("song.ogg", "bare.mp3")
    assert simfile.read(tmp_path / "a.sm") == simfile.parse(bare_sm, file="a.sm")
