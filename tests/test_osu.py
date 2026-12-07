"""Track C: the .osu importer (m2m.osu)."""

from fractions import Fraction

import pytest

from m2m import osu
from m2m.timebase import TempoMap

SR = 48000

# 120 BPM (500 ms per beat) from 1000 ms; at 9250 ms a new red line at 150 BPM (400 ms),
# 16.5 beats after the first: 16 full beats, then a half-beat transition.
OSU = """osu file format v14

[General]
AudioFilename: audio.wav
Mode: 0

[Metadata]
Version:5.5 stars

[Difficulty]
SliderMultiplier:1.4
SliderTickRate:1

[TimingPoints]
1000,500,4,2,0,60,1,0
5000,-50,4,2,0,60,0,0
9250,400,4,2,0,60,1,0

[HitObjects]
256,192,1000,5,0,0:0:0:0:
256,192,1500,2,0,B|300:200,1,140,0|0,0:0|0:0,0:0:0:0:
256,192,5000,2,0,B|300:200,2,140,0|0|0,0:0|0:0|0:0,0:0:0:0:
256,192,9250,12,0,9850,0:0:0:0:
"""


@pytest.fixture
def bm():
    return osu.parse(OSU)


def test_parse_sections(bm):
    assert bm.format_version == 14 and bm.mode == 0
    assert [tp.uninherited for tp in bm.timing_points] == [True, False, True]
    assert [h.kind for h in bm.hit_objects] == ["circle", "slider", "slider", "spinner"]
    assert osu.star_rating(bm) == 5.5


def test_slider_and_spinner_ends(bm):
    circle, s1, s2, spin = bm.hit_objects
    assert circle.end_ms is None and circle.new_combo
    # 140 px at SV 1 and multiplier 1.4: one beat (500 ms).
    assert s1.end_ms == Fraction(2000)
    # SV 2 from the green line at 5000 ms: half a beat per slide, two slides.
    assert s2.end_ms == Fraction(5500)
    assert spin.end_ms == Fraction(9850)


def test_tempo_map(bm):
    tm = osu.tempo_map(bm, SR, num_samples=20 * SR)
    beats = [Fraction(a["beat"][0]) + Fraction(a["beat"][1], a["beat"][2]) for a in tm["anchors"]]
    samples = [a["sample"] for a in tm["anchors"]]
    # Red line 1 at beat 0; its 16 full beats end at 9000 ms; one transition beat to 9250 ms
    # (beat 17); then extended past the end of the audio.
    assert beats[:3] == [0, 16, 17] and samples[:3] == [48000, 432000, 444000]
    T = TempoMap(tm["anchors"])
    assert T.grid_sample(Fraction(1)) == 72000  # 1500 ms
    assert T.grid_sample(Fraction(18)) == round(Fraction(9650 * SR, 1000))
    assert samples[-1] >= 20 * SR
    # 17 beats is not a bar line in 4/4: metre kept, with a warning.
    assert tm["time_signatures"] == [{"beat": [0, 0, 1], "numerator": 4, "denominator": 4}]
    assert any("mid-bar" in w for w in tm["warnings"])


def test_objects_in_samples(bm):
    rows = osu.objects(bm, SR)
    assert [(s, d) for s, d, _h in rows] == [
        (48000, None),
        (72000, 24000),
        (240000, 24000),
        (444000, 28800),
    ]


def test_offset_moves_everything(bm):
    rows = osu.objects(bm, SR, offset_ms=Fraction(10))
    assert rows[0][0] == 48000 + 480
    tm = osu.tempo_map(bm, SR, 20 * SR, offset_ms=Fraction(10))
    assert tm["anchors"][0]["sample"] == 48000 + 480


def test_red_line_on_bar_line_changes_metre():
    text = OSU.replace("9250,400,4", "9000,400,3").replace("9250,12,0,9850", "9000,12,0,9850")
    tm = osu.tempo_map(osu.parse(text), SR, 20 * SR)
    assert tm["time_signatures"][-1] == {"beat": [16, 0, 1], "numerator": 3, "denominator": 4}
    assert not tm["warnings"]


def test_needs_a_red_line():
    with pytest.raises(ValueError):
        osu.tempo_map(osu.parse("[TimingPoints]\n0,-100,4,2,0,60,0,0\n"), SR, SR)
