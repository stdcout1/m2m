"""Tests that pin the format contract. Run: pytest spec/test_validate_chart.py

Keep these passing when the timebase is ported into the pipeline package.
"""

import copy
import json
from fractions import Fraction as F
from pathlib import Path

import pytest

from validate_chart import (
    TempoMap,
    beat_to_fraction,
    fraction_to_beat,
    is_canonical_beat,
    validate,
)

EXAMPLE = json.loads(Path(__file__).with_name("example.chart.json").read_text(encoding="utf-8"))
TOLERANCE_MS = 12  # the tolerance the example's on_grid flags were computed with


def errors_after(mutate):
    doc = copy.deepcopy(EXAMPLE)
    mutate(doc)
    return validate(doc, strict=True, snap_tolerance_ms=TOLERANCE_MS)


def test_example_is_valid():
    assert validate(EXAMPLE, strict=True, snap_tolerance_ms=TOLERANCE_MS) == []


def _drop_hold_end(doc):
    for note in doc["charts"][0]["notes"]:
        if note["type"] == "hold":
            del note["end_beat"]


def _wrong_grid_position(doc):
    doc["events"][2]["beat"] = [2, 0, 1]
    doc["events"][2]["residual_samples"] = 36060 - 53712


@pytest.mark.parametrize(
    "rule, mutate",
    [
        ("I1", lambda d: d["events"][3].__setitem__("beat", [1, 2, 4])),
        ("I2", lambda d: d["tempo_map"]["anchors"][1].__setitem__("sample", 10)),
        (
            "I3",
            lambda d: d["tempo_map"]["time_signatures"][0].__setitem__("beat", [1, 0, 1]),
        ),
        ("I4", lambda d: d["sections"][1].__setitem__("start_beat", [17, 0, 1])),
        ("I5", lambda d: d["events"].reverse()),
        ("I5", lambda d: d["audio"].__setitem__("num_samples", 1000)),
        ("I6", lambda d: d["events"][3].__setitem__("snap_divisor", 1)),
        ("I7", lambda d: d["events"][2].__setitem__("residual_samples", 0)),
        ("I8", _wrong_grid_position),
        ("I8", lambda d: d["events"][-1].__setitem__("on_grid", True)),
        ("I9", lambda d: d["charts"][0]["notes"][0].__setitem__("event", "nope")),
        ("I9", _drop_hold_end),
        ("schema", lambda d: d.__setitem__("bogus", 1)),
        ("schema", lambda d: d["events"][0].__setitem__("stem", "kazoo")),
    ],
)
def test_violations_are_caught(rule, mutate):
    errors = errors_after(mutate)
    assert any(e.startswith(rule) for e in errors), errors


def _ride_chart(doc, cls, name="ride"):
    """A drums `ride` piece chart of one drum event, made of class `cls`, named `name` (its
    `cymbal` field; None: not named)."""
    ev = next(e for e in doc["events"] if e["stem"] == "drums")
    ev["class"] = cls
    if name is not None:
        ev["cymbal"] = name
    chart = copy.deepcopy(doc["charts"][0])
    chart.update(id="drums.ride.easy", instrument="drums", piece="ride")
    chart.pop("lanes", None)
    chart["notes"] = [{"event": ev["id"], "type": "tap", "lane": None}]
    doc["charts"].append(chart)


def test_a_ride_piece_chart_plays_cymbal_hits_named_rides():
    assert errors_after(lambda d: _ride_chart(d, "cymbal")) == []
    errors = errors_after(lambda d: _ride_chart(d, "kick", None))
    assert any(e.startswith("I9") and "'cymbal'" in e for e in errors), errors
    for name in ("crash", None):
        errors = errors_after(lambda d, name=name: _ride_chart(d, "cymbal", name))
        assert any(e.startswith("I9") and "not named a ride" in e for e in errors), errors


def test_only_a_cymbal_event_is_named_crash_or_ride():
    def name_a_kick(d):
        next(e for e in d["events"] if e["class"] == "kick")["cymbal"] = "crash"

    errors = errors_after(name_a_kick)
    assert any(e.startswith("I5") and "field cymbal" in e for e in errors), errors


def test_beat_round_trip_and_canonical_form():
    assert fraction_to_beat(F(-1, 2)) == [-1, 1, 2]
    assert beat_to_fraction([-1, 1, 2]) == F(-1, 2)
    assert fraction_to_beat(F(49, 2)) == [24, 1, 2]
    assert is_canonical_beat([24, 1, 2])
    assert not is_canonical_beat([24, 2, 4])
    assert not is_canonical_beat([24, 0, 2])


def test_constant_tempo_map():
    tempo = TempoMap(EXAMPLE["tempo_map"]["anchors"])
    assert tempo.segment_bpm(0, 44100) == 150
    assert tempo.grid_sample(F(49, 2)) == 450612
    # 200344.5 exactly: half-even rounding gives the even neighbour
    assert tempo.sample_exact(F(165, 16)) == F(400689, 2)
    assert tempo.grid_sample(F(165, 16)) == 200344
    # extrapolation before the first and after the last anchor
    assert tempo.grid_sample(F(-1)) == 18432 - 17640
    assert tempo.grid_sample(F(70)) == 18432 + 70 * 17640


def test_snap_returns_nearest_position():
    tempo = TempoMap(EXAMPLE["tempo_map"]["anchors"])
    for sample in (0, 18432, 18433, 99999, 1147392, 1200000):
        for divisor in (1, 2, 3, 4, 6, 8, 12, 16):
            beat, residual = tempo.snap(sample, divisor)
            assert residual == sample - tempo.grid_sample(beat)
            assert abs(residual) <= 17640 / divisor / 2 + 1


def test_tempo_change():
    tempo = TempoMap(
        [
            {"beat": [0, 0, 1], "sample": 1000},
            {"beat": [8, 0, 1], "sample": 1000 + 8 * 22050},
            {"beat": [16, 0, 1], "sample": 1000 + 8 * 22050 + 8 * 20671},
        ]
    )
    assert tempo.segment_bpm(0, 44100) == 120
    assert tempo.grid_sample(F(8)) == 177400
    assert tempo.grid_sample(F(9)) == 177400 + 20671
    assert tempo.beat_exact(177400 + 20671) == 9
