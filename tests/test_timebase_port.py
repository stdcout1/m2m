"""The ported timebase and validator must behave exactly like the spec's reference."""

import copy
import importlib.util
import json
import random
from fractions import Fraction as F
from pathlib import Path

import pytest

from m2m import timebase
from m2m import validate as port

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "spec_validate_chart", ROOT / "spec/validate_chart.py"
)
ref = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ref)

EXAMPLE = json.loads((ROOT / "spec/example.chart.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    "name, spec_path",
    [
        ("canonical-chart.schema.json", "spec/canonical-chart.schema.json"),
        ("result.schema.json", "bench/result.schema.json"),
    ],
)
def test_package_schemas_are_copies_of_the_contract(name, spec_path):
    packaged = (ROOT / "src/m2m/schemas" / name).read_bytes()
    assert packaged == (ROOT / spec_path).read_bytes(), (
        f"run: cp {spec_path} src/m2m/schemas/{name}"
    )


def _random_anchors(rng: random.Random) -> list[dict]:
    beat, sample = F(rng.randint(-4, 4)), rng.randint(0, 50000)
    anchors = []
    for _ in range(rng.randint(2, 6)):
        anchors.append({"beat": timebase.fraction_to_beat(beat), "sample": sample})
        beat += F(rng.randint(1, 64), rng.choice([1, 2, 3, 4]))
        sample += rng.randint(5000, 2_000_000)
    return anchors


def test_tempo_map_matches_reference_on_random_maps():
    rng = random.Random(1234)
    for _ in range(300):
        anchors = _random_anchors(rng)
        a, b = timebase.TempoMap(anchors), ref.TempoMap(anchors)
        lo, hi = a.samples[0] - 100000, a.samples[-1] + 100000
        for _ in range(20):
            beat = F(rng.randint(-2000, 20000), rng.choice([1, 2, 3, 4, 6, 8, 12, 16, 7]))
            assert a.sample_exact(beat) == b.sample_exact(beat)
            assert a.grid_sample(beat) == b.grid_sample(beat)
            s = rng.randint(lo, hi)
            assert a.beat_exact(s) == b.beat_exact(s)
            d = rng.choice([1, 2, 3, 4, 6, 8, 12, 16])
            assert a.snap(s, d) == b.snap(s, d)
        for i in range(len(anchors) - 1):
            assert a.segment_bpm(i, 44100) == b.segment_bpm(i, 44100)
        # boundaries exactly on anchors
        for anc in anchors:
            x = timebase.beat_to_fraction(anc["beat"])
            assert a.sample_exact(x) == b.sample_exact(x)
            assert a.beat_exact(anc["sample"]) == b.beat_exact(anc["sample"])


def test_bar_grid_matches_reference():
    sigs = [
        {"beat": [0, 0, 1], "numerator": 4, "denominator": 4},
        {"beat": [16, 0, 1], "numerator": 3, "denominator": 4},
        {"beat": [25, 0, 1], "numerator": 7, "denominator": 8},
    ]
    a, b = timebase.BarGrid(sigs), ref.BarGrid(sigs)
    for k in range(-20, 80):
        for frac in (F(0), F(1, 2)):
            assert a.is_bar_line(F(k) + frac) == b.is_bar_line(F(k) + frac)
    lines = a.bar_lines(F(-8), F(40))
    assert lines[:4] == [F(-8), F(-4), F(0), F(4)]
    assert F(16) in lines and F(19) in lines and F(25) in lines and F(32) in lines
    assert all(a.is_bar_line(x) for x in lines)


MUTATIONS = [
    lambda d: d["events"][3].__setitem__("beat", [1, 2, 4]),
    lambda d: d["tempo_map"]["anchors"][1].__setitem__("sample", 10),
    lambda d: d["tempo_map"]["time_signatures"][0].__setitem__("beat", [1, 0, 1]),
    lambda d: d["sections"][1].__setitem__("start_beat", [17, 0, 1]),
    lambda d: d["events"].reverse(),
    lambda d: d["audio"].__setitem__("num_samples", 1000),
    lambda d: d["events"][3].__setitem__("snap_divisor", 1),
    lambda d: d["events"][2].__setitem__("residual_samples", 0),
    lambda d: d["events"][-1].__setitem__("on_grid", True),
    lambda d: d["charts"][0]["notes"][0].__setitem__("event", "nope"),
    lambda d: d.__setitem__("bogus", 1),
    # split charts (FORMAT.md, charts: instrument, lanes)
    lambda d: d["charts"][0].__setitem__("instrument", d["events"][0]["stem"]),
    lambda d: d["charts"][0].__setitem__("instrument", "vocals"),
    lambda d: d["charts"].append({**copy.deepcopy(d["charts"][0]), "id": "dup_tier"}),
    lambda d: (
        d["charts"][0].__setitem__("lanes", {"count": 1, "scheme": "x"}),
        d["charts"][0]["notes"][0].__setitem__("lane", 3),
    ),
    # derived charts (FORMAT.md, charts: piece, notes[].from)
    lambda d: d["charts"][0].__setitem__("piece", "kick"),
    lambda d: (
        d["charts"][0].__setitem__("instrument", "drums"),
        d["charts"][0].__setitem__("piece", "ride"),
    ),
    lambda d: d["charts"][0]["notes"][0].__setitem__(
        "from", {"chart": d["charts"][0]["id"], "event": d["charts"][0]["notes"][0]["event"]}
    ),
    lambda d: d["charts"][0]["notes"][0].__setitem__("from", {"chart": "nope", "event": "x"}),
    # version 1.0: versions, numbers, the audio's path (FORMAT.md, "Versioning", "JSON encoding")
    lambda d: d.__setitem__("format", "m2m-chart/2.0"),
    lambda d: d.__setitem__("format", "m2m-chart/1.0"),
    lambda d: (d.__setitem__("format", "m2m-chart/1.9"), d.__setitem__("future", 1)),
    lambda d: d["sync_convention"].__setitem__("bias_ms", float("inf")),
    lambda d: d["tempo_map"]["anchors"][-1].__setitem__("sample", 2**53),
    lambda d: d["audio"].__setitem__("canonical_file", "../audio.flac"),
    lambda d: d.__setitem__("comment", "\ud800"),
    lambda d: d.__setitem__("comment", "x" * 65_537),
    lambda d: d["validation"].__setitem__(
        "deep",
        [
            [
                [
                    [
                        [
                            [
                                [
                                    [
                                        [
                                            [
                                                [
                                                    [
                                                        [
                                                            [
                                                                [
                                                                    [
                                                                        [
                                                                            [
                                                                                [
                                                                                    [
                                                                                        [
                                                                                            [
                                                                                                [
                                                                                                    [
                                                                                                        [
                                                                                                            [
                                                                                                                [
                                                                                                                    [
                                                                                                                        [
                                                                                                                            [
                                                                                                                                [
                                                                                                                                    [
                                                                                                                                        [
                                                                                                                                            [
                                                                                                                                                [
                                                                                                                                                    [
                                                                                                                                                        [
                                                                                                                                                            [
                                                                                                                                                                [
                                                                                                                                                                    [
                                                                                                                                                                        [
                                                                                                                                                                            [
                                                                                                                                                                                [
                                                                                                                                                                                    [
                                                                                                                                                                                        [
                                                                                                                                                                                            [
                                                                                                                                                                                                [
                                                                                                                                                                                                    [
                                                                                                                                                                                                        [
                                                                                                                                                                                                            [
                                                                                                                                                                                                                [
                                                                                                                                                                                                                    [
                                                                                                                                                                                                                        [
                                                                                                                                                                                                                            [
                                                                                                                                                                                                                                [
                                                                                                                                                                                                                                    [
                                                                                                                                                                                                                                        [
                                                                                                                                                                                                                                            [
                                                                                                                                                                                                                                                [
                                                                                                                                                                                                                                                    [
                                                                                                                                                                                                                                                        [
                                                                                                                                                                                                                                                            [
                                                                                                                                                                                                                                                                [
                                                                                                                                                                                                                                                                    []
                                                                                                                                                                                                                                                                ]
                                                                                                                                                                                                                                                            ]
                                                                                                                                                                                                                                                        ]
                                                                                                                                                                                                                                                    ]
                                                                                                                                                                                                                                                ]
                                                                                                                                                                                                                                            ]
                                                                                                                                                                                                                                        ]
                                                                                                                                                                                                                                    ]
                                                                                                                                                                                                                                ]
                                                                                                                                                                                                                            ]
                                                                                                                                                                                                                        ]
                                                                                                                                                                                                                    ]
                                                                                                                                                                                                                ]
                                                                                                                                                                                                            ]
                                                                                                                                                                                                        ]
                                                                                                                                                                                                    ]
                                                                                                                                                                                                ]
                                                                                                                                                                                            ]
                                                                                                                                                                                        ]
                                                                                                                                                                                    ]
                                                                                                                                                                                ]
                                                                                                                                                                            ]
                                                                                                                                                                        ]
                                                                                                                                                                    ]
                                                                                                                                                                ]
                                                                                                                                                            ]
                                                                                                                                                        ]
                                                                                                                                                    ]
                                                                                                                                                ]
                                                                                                                                            ]
                                                                                                                                        ]
                                                                                                                                    ]
                                                                                                                                ]
                                                                                                                            ]
                                                                                                                        ]
                                                                                                                    ]
                                                                                                                ]
                                                                                                            ]
                                                                                                        ]
                                                                                                    ]
                                                                                                ]
                                                                                            ]
                                                                                        ]
                                                                                    ]
                                                                                ]
                                                                            ]
                                                                        ]
                                                                    ]
                                                                ]
                                                            ]
                                                        ]
                                                    ]
                                                ]
                                            ]
                                        ]
                                    ]
                                ]
                            ]
                        ]
                    ]
                ]
            ]
        ],
    ),
    lambda d: None,
]


@pytest.mark.parametrize("mutate", MUTATIONS)
def test_validator_port_reports_the_same_errors(mutate):
    doc = copy.deepcopy(EXAMPLE)
    mutate(doc)
    assert port.validate(doc, strict=True, snap_tolerance_ms=12) == ref.validate(
        doc, strict=True, snap_tolerance_ms=12
    )


@pytest.mark.parametrize(
    "data",
    [
        (ROOT / "spec/example.chart.json").read_bytes(),
        b"\xef\xbb\xbf{}",
        b'{"a": 1, "a": 2}',
        b'{"a": NaN}',
        b"\xff",
        b"[1, 2",
        b"[" * 100_000 + b"]" * 100_000,
    ],
)
def test_port_reads_bytes_like_the_reference(data):
    assert port.load_document(data) == ref.load_document(data)
    assert port.validate_bytes(data, strict=True) == ref.validate_bytes(data, strict=True)
