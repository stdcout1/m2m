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


# --------------------------------------------------------------------------- #
# Version 1.0: versioning, JSON encoding, limits (FORMAT.md, "Conformance")
# --------------------------------------------------------------------------- #

EXAMPLE_BYTES = Path(__file__).with_name("example.chart.json").read_bytes()


def _with_format(value):
    doc = copy.deepcopy(EXAMPLE)
    doc["format"] = value
    return validate(doc, strict=True, snap_tolerance_ms=TOLERANCE_MS)


def test_version_identifiers():
    from validate_chart import parse_format

    assert parse_format("m2m-chart/1.0") == (1, 0)
    assert parse_format("m2m-chart/0.1") == (1, 0)  # 1.0 under its earlier name
    assert parse_format("m2m-chart/1.12") == (1, 12)
    for bad in ("m2m-chart/1", "m2m-chart/01.0", "m2m-chart/1.01", "m2m-chart/0.2", "x/1.0", 1.0):
        assert parse_format(bad) is None, bad
    assert _with_format("m2m-chart/1.0") == []
    assert _with_format("m2m-chart/0.1") == []
    assert _with_format("m2m-chart/1.3") == []
    for refused in ("m2m-chart/2.0", "m2m-chart/0.2", "some-other-format/1.0"):
        errors = _with_format(refused)
        assert len(errors) == 1 and errors[0].startswith("V1 format"), errors
    assert validate([], strict=True)[0].startswith("V1")


def test_a_later_minor_is_read_without_its_new_members():
    doc = copy.deepcopy(EXAMPLE)
    doc["format"] = "m2m-chart/1.4"
    doc["lyrics"] = {"lines": []}
    doc["events"][0]["new_field"] = 1
    doc["charts"][0]["notes"][0]["new_field"] = "x"
    assert validate(doc, strict=True, snap_tolerance_ms=TOLERANCE_MS) == []
    doc["events"][2]["residual_samples"] = 0  # the rules it knows still hold
    errors = validate(doc, strict=True, snap_tolerance_ms=TOLERANCE_MS)
    assert any(e.startswith("I7") for e in errors), errors
    doc = copy.deepcopy(EXAMPLE)
    doc["format"] = "m2m-chart/1.0"
    doc["lyrics"] = {"lines": []}  # in its own version, an unknown member is an error
    assert validate(doc, strict=True)[0].startswith("schema")


def test_encoding_rules():
    from validate_chart import load_document, validate_bytes

    assert validate_bytes(EXAMPLE_BYTES, strict=True, snap_tolerance_ms=TOLERANCE_MS) == []
    cases = {
        b"\xef\xbb\xbf" + EXAMPLE_BYTES: "byte order mark",
        EXAMPLE_BYTES.replace(b'"comment": "', b'"comment": "\xff', 1): "not UTF-8",
        EXAMPLE_BYTES.replace(b"{", b'{"format": "m2m-chart/1.0", ', 1): "duplicate member name",
        EXAMPLE_BYTES + b"{}": "not JSON",
    }
    for data, reason in cases.items():
        doc, errors = load_document(data)
        assert doc is None and len(errors) == 1, errors
        assert errors[0].startswith("J1") and reason in errors[0], errors
        assert validate_bytes(data) == errors


def test_numbers_are_finite():
    from validate_chart import load_document

    for token in (b"NaN", b"Infinity", b"-Infinity"):
        data = EXAMPLE_BYTES.replace(b'"bias_ms": 0', b'"bias_ms": ' + token, 1)
        assert data != EXAMPLE_BYTES
        doc, errors = load_document(data)
        assert doc is None and errors[0].startswith("J2"), errors
    data = EXAMPLE_BYTES.replace(b'"bias_ms": 0', b'"bias_ms": 1e400', 1)  # parses to inf
    doc, errors = load_document(data)
    assert errors == []
    assert validate(doc)[0].startswith("J2 /sync_convention/bias_ms"), validate(doc)
    nan = copy.deepcopy(EXAMPLE)
    nan["validation"] = {"global_offset_ms": float("nan")}  # a writer's in-memory document
    assert validate(nan)[0].startswith("J2 /validation/global_offset_ms")


def test_integers_are_exact_in_a_double():
    from validate_chart import MAX_INTEGER

    for value, ok in ((MAX_INTEGER, True), (MAX_INTEGER + 1, False), (-MAX_INTEGER - 1, False)):
        doc = copy.deepcopy(EXAMPLE)
        doc["tempo_map"]["anchors"][-1]["sample"] = value
        errors = validate(doc)
        assert (not any(e.startswith("J3") for e in errors)) == ok, (value, errors)
    doc = copy.deepcopy(EXAMPLE)
    doc["audio"]["num_samples"] = 1e20  # a float without a fraction counts as an integer
    assert validate(doc)[0].startswith("J3 /audio/num_samples")


def test_size_limit():
    from validate_chart import MAX_DOCUMENT_BYTES, load_document

    assert MAX_DOCUMENT_BYTES == 2**28
    doc, errors = load_document(EXAMPLE_BYTES, max_bytes=len(EXAMPLE_BYTES) - 1)
    assert doc is None and errors[0].startswith("L1"), errors
    assert load_document(EXAMPLE_BYTES, max_bytes=len(EXAMPLE_BYTES))[1] == []


def test_canonical_file_stays_inside():
    for name in ("audio.flac", "00_audio/audio.flac", ".hidden.flac", "..flac"):
        assert (
            errors_after(lambda d, name=name: d["audio"].__setitem__("canonical_file", name)) == []
        ), name
    for name in (
        "../audio.flac",
        "/tmp/audio.flac",
        "a/../audio.flac",
        "./audio.flac",
        "a//audio.flac",
        "audio/",
        "C:audio.flac",
        "a\\audio.flac",
        "",
        "..",
    ):
        errors = errors_after(lambda d, name=name: d["audio"].__setitem__("canonical_file", name))
        assert errors and errors[0].startswith("schema: /audio/canonical_file"), (name, errors)


def test_value_limits(monkeypatch):
    import validate_chart
    from validate_chart import MAX_DEPTH, MAX_STRING_BYTES, validate_bytes

    def first(doc):
        return validate(doc, strict=True)[0]

    doc = copy.deepcopy(EXAMPLE)
    doc["comment"] = "\ud800"  # JSON's "\ud800": parsers accept it, I-JSON does not
    assert first(doc).startswith("J1 /comment: string with an unpaired surrogate")
    data = EXAMPLE_BYTES.replace(b'"comment": "', b'"comment": "\\ud800', 1)
    assert validate_bytes(data)[0].startswith("J1 /comment")
    doc = copy.deepcopy(EXAMPLE)
    doc["comment"] = "a" * MAX_STRING_BYTES
    assert validate(doc, strict=True, snap_tolerance_ms=TOLERANCE_MS) == []
    doc["comment"] = "é" * (MAX_STRING_BYTES // 2 + 1)  # 2 bytes each in UTF-8
    assert first(doc).startswith(f"L2 /comment: string of {MAX_STRING_BYTES + 2} bytes")
    doc = copy.deepcopy(EXAMPLE)
    doc["validation"]["nested"] = nested = []
    for _ in range(MAX_DEPTH - 3):  # the document 1, validation 2, nested 3
        nested.append([])
        nested = nested[0]
    assert validate(doc, strict=True, snap_tolerance_ms=TOLERANCE_MS) == []
    nested.append([])
    assert first(doc).startswith(f"L3 /validation/nested/{'0/' * (MAX_DEPTH - 3)}0: nested")
    deep = b"[" * 100_000 + b"]" * 100_000  # deeper than Python's parser recurses
    assert validate_bytes(deep) == [f"L3 /: nested deeper than {MAX_DEPTH}"]
    events, notes = len(EXAMPLE["events"]), len(EXAMPLE["charts"][0]["notes"])
    monkeypatch.setattr(validate_chart, "MAX_EVENTS", events - 1)
    monkeypatch.setattr(validate_chart, "MAX_NOTES", notes - 1)
    assert validate(copy.deepcopy(EXAMPLE), strict=True)[:2] == [
        f"L4 /charts/0/notes: {notes} notes, over the limit of {notes - 1}",
        f"L4 /events: {events} events, over the limit of {events - 1}",
    ]
