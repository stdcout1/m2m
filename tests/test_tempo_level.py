"""m2m.tempo_level: the user's beat level (--double-tempo, --half-tempo) and when to suggest it."""

from fractions import Fraction

import pytest

from m2m import tempo_level as tl
from m2m.pipeline import load_profile, with_overrides
from m2m.timebase import TempoMap


def tmap(bpm, confidence=None, n_beats=64, sr=44100, sigs=None, s0=1000):
    period = Fraction(60 * sr) / Fraction(str(bpm))
    tm = {
        "kind": "piecewise_constant",
        "anchors": [
            {"beat": [0, 0, 1], "sample": s0, "display_bpm": f"{bpm:.3f}"},
            {"beat": [n_beats, 0, 1], "sample": s0 + round(n_beats * period)},
        ],
        "time_signatures": sigs or [{"beat": [0, 0, 1], "numerator": 4, "denominator": 4}],
        "warnings": [],
    }
    if confidence is not None:
        tm["confidence"] = confidence
    return tm


def test_double_then_half_is_the_identity_and_keeps_every_sample():
    tm = tmap(75, 0.44)
    d = tl.scale_tempo_map(tm, 2)
    assert [a["sample"] for a in d["anchors"]] == [a["sample"] for a in tm["anchors"]]
    assert d["anchors"][0]["display_bpm"] == "150.000"
    assert tl.scale_tempo_map(d, Fraction(1, 2)) == tm
    T, D = TempoMap(tm["anchors"]), TempoMap(d["anchors"])
    for b in range(10):
        assert D.grid_sample(Fraction(2 * b)) == T.grid_sample(Fraction(b))


def test_halving_refuses_a_signature_change_off_the_new_bar_lines():
    sigs = [
        {"beat": [0, 0, 1], "numerator": 4, "denominator": 4},
        {"beat": [4, 0, 1], "numerator": 3, "denominator": 4},  # one bar of 4, then 3/4
    ]
    tm = tmap(120, sigs=sigs)
    assert tl.scale_tempo_map(tm, 2)["time_signatures"][1]["beat"] == [8, 0, 1]
    with pytest.raises(ValueError, match="off a bar line"):
        tl.scale_tempo_map(tm, Fraction(1, 2))


@pytest.mark.parametrize(
    ("bpm", "conf", "fires", "first"),
    [
        (128, 0.9, False, None),
        (75, 0.9, True, 2),  # tier_a_808's 150 BPM songs read as 75 with confidence 0.54-0.61
        (128, 0.4, True, 2),  # low confidence alone: try double first
        (200, 0.9, True, Fraction(1, 2)),
    ],
)
def test_level_check(bpm, conf, fires, first):
    chk = tl.level_check(tmap(bpm, conf), 44100)
    assert (chk is not None) == fires
    if fires:
        assert chk["first"] == first


def test_tempo_scale_in_profiles():
    base = load_profile("dsp_only")
    assert "tempo_scale" not in base.resolved()  # existing config hashes unchanged
    p = with_overrides(base, tempo_scale="2")
    assert p.tempo_scale == "2" and p.resolved()["tempo_scale"] == "2"
    assert p.config_sha256() != base.config_sha256()
    with pytest.raises(ValueError, match="detected tempo"):
        with_overrides(base, bpm="150", tempo_scale="2")


def test_chosen_double_reads_the_tempo_stage_warning():
    tm = tmap(150)
    assert not tl.chosen_double(tm)
    tm["warnings"] = ["beat level: twice the tracker's 75 BPM (the music and the tracker count"]
    assert tl.chosen_double(tm)
