#!/usr/bin/env python3
"""Validator and reference timebase for the m2m canonical chart format, version 1.0.

Usage:
    python spec/validate_chart.py path/to/chart.json [more.json ...]
    python spec/validate_chart.py --strict chart.json      # fail if jsonschema is missing
    python spec/validate_chart.py --snap-tolerance-ms 12 chart.json

Exit code 0 when every file is valid, 1 otherwise. Errors go to stderr.

Three layers, each reported with its rule id (FORMAT.md, "Conformance"):
  1. Reading: the version (V1), the JSON encoding (J1 to J3) and the limits (L1 to L4).
  2. Structure: spec/canonical-chart.schema.json (needs the `jsonschema` package;
     skipped with a notice if it is not installed, unless --strict).
  3. Arithmetic invariants that JSON Schema cannot express (FORMAT.md, "Invariants").

The functions in the "Reference timebase" block are the normative beat <-> sample
conversion. Port them into the pipeline unchanged (exact rational arithmetic,
round-half-even) and keep the tests that pin their behaviour. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from fractions import Fraction
from math import gcd
from pathlib import Path

SCHEMA_PATH = Path(__file__).with_name("canonical-chart.schema.json")

# A drum-piece chart's events are of the piece's class; the ride's are cymbal hits (track E's
# crash/ride name for a cymbal hit; FORMAT.md, charts: piece).
PIECE_CLASS = {"ride": "cymbal"}

# --------------------------------------------------------------------------- #
# Reference timebase (normative)
# --------------------------------------------------------------------------- #


def beat_to_fraction(beat: list[int]) -> Fraction:
    """[whole, numerator, denominator] -> exact Fraction."""
    whole, num, den = beat
    return Fraction(whole) + Fraction(num, den)


def fraction_to_beat(value: Fraction) -> list[int]:
    """Exact Fraction -> canonical [whole, numerator, denominator] (floor semantics)."""
    whole = value.numerator // value.denominator  # floor, also for negatives
    rest = value - whole
    return [whole, rest.numerator, rest.denominator]


def is_canonical_beat(beat: list[int]) -> bool:
    _whole, num, den = beat
    if den < 1 or not (0 <= num < den):
        return False
    if num == 0:
        return den == 1
    return gcd(num, den) == 1


class TempoMap:
    """Piecewise-linear map between exact beats and PCM sample indices.

    Outside the anchored range the first / last segment is extrapolated.
    """

    def __init__(self, anchors: list[dict]):
        self.beats = [beat_to_fraction(a["beat"]) for a in anchors]
        self.samples = [int(a["sample"]) for a in anchors]

    def _segment_for_beat(self, beat: Fraction) -> int:
        last = len(self.beats) - 2
        for i in range(last + 1):
            if beat < self.beats[i + 1]:
                return i
        return last

    def _segment_for_sample(self, sample: Fraction) -> int:
        last = len(self.samples) - 2
        for i in range(last + 1):
            if sample < self.samples[i + 1]:
                return i
        return last

    def sample_exact(self, beat: Fraction) -> Fraction:
        i = self._segment_for_beat(beat)
        b0, b1 = self.beats[i], self.beats[i + 1]
        s0, s1 = self.samples[i], self.samples[i + 1]
        return s0 + (beat - b0) * Fraction(s1 - s0) / (b1 - b0)

    def grid_sample(self, beat: Fraction) -> int:
        """Integer sample of a grid position: round-half-even of the exact value."""
        return round(self.sample_exact(beat))  # Fraction.__round__ is half-even

    def beat_exact(self, sample: int | Fraction) -> Fraction:
        sample = Fraction(sample)
        i = self._segment_for_sample(sample)
        b0, b1 = self.beats[i], self.beats[i + 1]
        s0, s1 = self.samples[i], self.samples[i + 1]
        return b0 + (sample - s0) * (b1 - b0) / Fraction(s1 - s0)

    def snap(self, sample: int, divisor: int) -> tuple[Fraction, int]:
        """Nearest grid position at `divisor` subdivisions per beat.

        Returns (beat, residual_samples) with residual = sample - grid_sample(beat).
        Ties go to the earlier grid position.
        """
        exact = self.beat_exact(sample) * divisor
        lower = Fraction(exact.numerator // exact.denominator, divisor)
        upper = lower + Fraction(1, divisor)
        r_lower = sample - self.grid_sample(lower)
        r_upper = sample - self.grid_sample(upper)
        if abs(r_upper) < abs(r_lower):
            return upper, r_upper
        return lower, r_lower

    def segment_bpm(self, i: int, sample_rate: int) -> Fraction:
        """Derived tempo of segment i in beats per minute (display only)."""
        return (
            Fraction(60 * sample_rate)
            * (self.beats[i + 1] - self.beats[i])
            / Fraction(self.samples[i + 1] - self.samples[i])
        )


class BarGrid:
    """Bar lines implied by the time signatures. Beat 0 is a downbeat by definition."""

    def __init__(self, time_signatures: list[dict]):
        self.entries = [(beat_to_fraction(t["beat"]), int(t["numerator"])) for t in time_signatures]

    def is_bar_line(self, beat: Fraction) -> bool:
        start, numerator = self.entries[0]
        for entry_start, entry_numerator in self.entries:
            if beat >= entry_start:
                start, numerator = entry_start, entry_numerator
        # Before the first entry the first time signature extends backwards.
        offset = (beat - start) / numerator
        return offset.denominator == 1


# --------------------------------------------------------------------------- #
# Reading a document: version, JSON encoding, limits (FORMAT.md, "Versioning",
# "JSON encoding", "Limits")
# --------------------------------------------------------------------------- #

VERSION = (1, 0)  # the format version this validator implements
ALIASES = {"m2m-chart/0.1": (1, 0)}  # 1.0's identifier before 1.0 was declared (2026-12-16)
MAX_INTEGER = 2**53 - 1  # I-JSON: integers exact in an IEEE 754 double
MAX_DOCUMENT_BYTES = 256 * 2**20  # L1
MAX_STRING_BYTES = 65_536  # L2: one string or member name, in UTF-8
MAX_DEPTH = 64  # L3: arrays and objects nested in one another (the document is depth 1)
MAX_EVENTS = 1_000_000  # L4
MAX_NOTES = 1_000_000  # L4: notes in one chart


class _DocumentError(ValueError):
    pass


def parse_format(value: object) -> tuple[int, int] | None:
    """`format` -> (major, minor), or None when it names no version of this format."""
    if not isinstance(value, str):
        return None
    if value in ALIASES:
        return ALIASES[value]
    match = re.fullmatch(r"m2m-chart/([1-9][0-9]*)\.(0|[1-9][0-9]*)", value)
    return None if match is None else (int(match[1]), int(match[2]))


def version_errors(doc: object) -> tuple[list[str], bool]:
    """V1: the document names a version whose major this validator reads. Also returns whether
    the version is a later minor, whose unknown members are ignored."""
    if not isinstance(doc, dict):
        return ["V1 /: a chart is a JSON object"], False
    version = parse_format(doc.get("format"))
    if version is None:
        return [f"V1 format: {doc.get('format')!r} names no version of m2m-chart"], False
    if version[0] != VERSION[0]:
        return [
            f"V1 format: major version {version[0]} is not supported ({VERSION[0]}.x is)"
        ], False
    return [], version[1] > VERSION[1]


def value_errors(doc: object) -> list[str]:
    """J1: no string or member name holds an unpaired surrogate. J2: every number is finite.
    J3: every integer (a number without a fractional part, as JSON Schema counts it) lies within
    +-(2**53 - 1). L2: strings and member names at most MAX_STRING_BYTES in UTF-8. L3: arrays
    and objects nested at most MAX_DEPTH deep. L4: at most MAX_EVENTS events and MAX_NOTES
    notes per chart. Sorted, so the order does not depend on the walk."""
    errors: list[str] = []

    def string(text: str, path: str) -> None:
        try:
            size = len(text.encode("utf-8"))
        except UnicodeEncodeError:
            errors.append(f"J1 {path or '/'}: string with an unpaired surrogate")
            return
        if size > MAX_STRING_BYTES:
            errors.append(
                f"L2 {path or '/'}: string of {size} bytes, over the limit of {MAX_STRING_BYTES}"
            )

    stack: list[tuple[object, str, int]] = [(doc, "", 1)]
    while stack:
        value, path, depth = stack.pop()
        if isinstance(value, (dict, list)):
            if depth > MAX_DEPTH:
                errors.append(f"L3 {path or '/'}: nested deeper than {MAX_DEPTH}")
                continue
            items = value.items() if isinstance(value, dict) else enumerate(value)
            for key, item in items:
                if isinstance(key, str):
                    string(key, path)
                stack.append((item, f"{path}/{key}", depth + 1))
        elif isinstance(value, bool) or value is None:
            continue
        elif isinstance(value, float) and not math.isfinite(value):
            errors.append(f"J2 {path or '/'}: {value} is not a finite number")
        elif isinstance(value, (int, float)) and value == int(value) and abs(value) > MAX_INTEGER:
            errors.append(f"J3 {path or '/'}: integer {value} outside +-(2**53 - 1)")
        elif isinstance(value, str):
            string(value, path)
    if isinstance(doc, dict):
        events = doc.get("events")
        if isinstance(events, list) and len(events) > MAX_EVENTS:
            errors.append(f"L4 /events: {len(events)} events, over the limit of {MAX_EVENTS}")
        charts = doc.get("charts")
        for i, chart in enumerate(charts if isinstance(charts, list) else []):
            notes = chart.get("notes") if isinstance(chart, dict) else None
            if isinstance(notes, list) and len(notes) > MAX_NOTES:
                errors.append(
                    f"L4 /charts/{i}/notes: {len(notes)} notes, over the limit of {MAX_NOTES}"
                )
    return sorted(errors)


def load_document(data: bytes, max_bytes: int = MAX_DOCUMENT_BYTES) -> tuple[object, list[str]]:
    """A chart file's bytes -> (document, []), or (None, errors). L1: at most `max_bytes`.
    J1: UTF-8 without a byte order mark, one JSON value, no duplicate member names.
    J2: no NaN or Infinity (not JSON; Python's parser would accept them)."""
    if len(data) > max_bytes:
        return None, [f"L1 /: {len(data)} bytes, over the limit of {max_bytes}"]
    if data.startswith(b"\xef\xbb\xbf"):
        return None, ["J1 /: starts with a byte order mark"]
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        return None, [f"J1 /: not UTF-8 ({exc.reason} at byte {exc.start})"]

    def members(pairs: list[tuple[str, object]]) -> dict:
        obj: dict = {}
        for key, value in pairs:
            if key in obj:
                raise _DocumentError(f"J1 /: duplicate member name {key!r}")
            obj[key] = value
        return obj

    def constant(name: str) -> object:
        raise _DocumentError(f"J2 /: {name} is not JSON")

    try:
        return json.loads(text, object_pairs_hook=members, parse_constant=constant), []
    except _DocumentError as exc:
        return None, [str(exc)]
    except json.JSONDecodeError as exc:
        return None, [f"J1 /: not JSON ({exc.msg} at line {exc.lineno} column {exc.colno})"]
    except RecursionError:
        return None, [f"L3 /: nested deeper than {MAX_DEPTH}"]


def _open_objects(schema: object) -> object:
    """The schema with every object open to unknown members (a later minor version's)."""
    if isinstance(schema, dict):
        return {
            k: _open_objects(v)
            for k, v in schema.items()
            if not (k == "additionalProperties" and v is False)
        }
    if isinstance(schema, list):
        return [_open_objects(v) for v in schema]
    return schema


# --------------------------------------------------------------------------- #
# Validation
# --------------------------------------------------------------------------- #


def _schema_errors(doc: dict, strict: bool, later_minor: bool = False) -> list[str]:
    try:
        import jsonschema  # type: ignore
    except ImportError:
        if strict:
            return ["jsonschema is not installed (required by --strict)"]
        print(
            "notice: jsonschema not installed; structural check skipped",
            file=sys.stderr,
        )
        return []
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    validator = jsonschema.Draft202012Validator(_open_objects(schema) if later_minor else schema)
    errors = sorted(validator.iter_errors(doc), key=lambda e: list(e.absolute_path))
    return [f"schema: /{'/'.join(str(p) for p in e.absolute_path)}: {e.message}" for e in errors]


def _all_beats(doc: dict):
    """Yield (json_path, beat) for every beat value in the document."""
    tm = doc["tempo_map"]
    for i, a in enumerate(tm["anchors"]):
        yield f"tempo_map/anchors/{i}/beat", a["beat"]
    for i, t in enumerate(tm["time_signatures"]):
        yield f"tempo_map/time_signatures/{i}/beat", t["beat"]
    for i, s in enumerate(doc["sections"]):
        yield f"sections/{i}/start_beat", s["start_beat"]
        yield f"sections/{i}/end_beat", s["end_beat"]
    for i, e in enumerate(doc["events"]):
        yield f"events/{i}/beat", e["beat"]
        if "end_beat" in e:
            yield f"events/{i}/end_beat", e["end_beat"]
    for ci, c in enumerate(doc["charts"]):
        for ni, n in enumerate(c["notes"]):
            if "end_beat" in n:
                yield f"charts/{ci}/notes/{ni}/end_beat", n["end_beat"]


def invariant_errors(doc: dict, snap_tolerance_ms: float | None = None) -> list[str]:
    errors: list[str] = []
    err = errors.append

    # I1: every beat is in canonical form.
    for path, beat in _all_beats(doc):
        if not is_canonical_beat(beat):
            err(f"I1 {path}: beat {beat} is not canonical")
    if errors:
        return errors  # later checks assume well-formed beats

    audio = doc["audio"]
    sample_rate = audio["sample_rate"]
    num_samples = audio["num_samples"]
    tm_doc = doc["tempo_map"]

    # I2: anchors strictly increase in beat and in sample.
    anchors = tm_doc["anchors"]
    for i in range(1, len(anchors)):
        if beat_to_fraction(anchors[i]["beat"]) <= beat_to_fraction(anchors[i - 1]["beat"]):
            err(f"I2 tempo_map/anchors/{i}: beat does not increase")
        if anchors[i]["sample"] <= anchors[i - 1]["sample"]:
            err(f"I2 tempo_map/anchors/{i}: sample does not increase")
    if errors:
        return errors
    tempo = TempoMap(anchors)

    # I3: time signatures start at beat 0, increase, and each starts on a bar line
    #     of the previous one.
    sigs = tm_doc["time_signatures"]
    if beat_to_fraction(sigs[0]["beat"]) != 0:
        err("I3 tempo_map/time_signatures/0: first time signature must be at beat [0,0,1]")
    for i in range(1, len(sigs)):
        prev_start = beat_to_fraction(sigs[i - 1]["beat"])
        this_start = beat_to_fraction(sigs[i]["beat"])
        if this_start <= prev_start:
            err(f"I3 tempo_map/time_signatures/{i}: beat does not increase")
        elif ((this_start - prev_start) / sigs[i - 1]["numerator"]).denominator != 1:
            err(f"I3 tempo_map/time_signatures/{i}: does not start on a bar line")
    if errors:
        return errors
    bars = BarGrid(sigs)

    # I4: sections are ordered, non-empty, non-overlapping, on bar lines, unique ids.
    seen_sections: set[str] = set()
    prev_end: Fraction | None = None
    for i, s in enumerate(doc["sections"]):
        start, end = beat_to_fraction(s["start_beat"]), beat_to_fraction(s["end_beat"])
        if s["id"] in seen_sections:
            err(f"I4 sections/{i}: duplicate id {s['id']!r}")
        seen_sections.add(s["id"])
        if end <= start:
            err(f"I4 sections/{i}: end_beat must be after start_beat")
        if prev_end is not None and start < prev_end:
            err(f"I4 sections/{i}: overlaps the previous section")
        prev_end = end
        for name, value in (("start_beat", start), ("end_beat", end)):
            if not bars.is_bar_line(value):
                err(f"I4 sections/{i}/{name}: not on a bar line")

    # I5-I8: events.
    events_by_id: dict[str, dict] = {}
    prev_key: tuple[int, str] | None = None
    models = doc["provenance"]["models"]
    tolerance_samples = (
        None if snap_tolerance_ms is None else snap_tolerance_ms * sample_rate / 1000
    )
    for i, e in enumerate(doc["events"]):
        path = f"events/{i}"
        if e["id"] in events_by_id:
            err(f"I5 {path}: duplicate id {e['id']!r}")
        events_by_id[e["id"]] = e
        key = (e["sample"], e["id"])
        if prev_key is not None and key < prev_key:
            err(f"I5 {path}: events must be sorted by (sample, id)")
        prev_key = key
        if not (0 <= e["sample"] < num_samples):
            err(f"I5 {path}: sample {e['sample']} outside the audio")
        if e["source"] not in models:
            err(f"I5 {path}: source {e['source']!r} missing from provenance.models")
        if "cymbal" in e and e["class"] != "cymbal":
            err(f"I5 {path}: field cymbal on a {e['class']!r} event")

        beat = beat_to_fraction(e["beat"])
        divisor = e["snap_divisor"]
        # I6: beat is a multiple of 1/snap_divisor.
        if (beat * divisor).denominator != 1:
            err(f"I6 {path}: beat {e['beat']} is not a multiple of 1/{divisor}")
            continue
        # I7: residual matches the tempo map exactly.
        expected = e["sample"] - tempo.grid_sample(beat)
        if e["residual_samples"] != expected:
            err(
                f"I7 {path}: residual_samples is {e['residual_samples']}, tempo map gives {expected}"
            )
        # I8: beat is the nearest grid position at this divisor.
        step = Fraction(1, divisor)
        for neighbour in (beat - step, beat + step):
            if abs(e["sample"] - tempo.grid_sample(neighbour)) < abs(expected):
                err(
                    f"I8 {path}: {fraction_to_beat(neighbour)} is nearer than {e['beat']} at divisor {divisor}"
                )
                break
        if tolerance_samples is not None:
            within = abs(expected) <= tolerance_samples
            if e["on_grid"] != within:
                err(
                    f"I8 {path}: on_grid is {e['on_grid']} but |residual| {abs(expected)} samples vs tolerance {tolerance_samples:.1f}"
                )
        if "end_beat" in e and beat_to_fraction(e["end_beat"]) <= beat:
            err(f"I8 {path}: end_beat must be after beat")

    # I9: charts reference real events; holds have an end; (event, lane) is unique;
    #     notes are in time order.
    seen_charts: set[str] = set()
    seen_tiers: set[tuple[str | None, str | None, str]] = set()
    for ci, c in enumerate(doc["charts"]):
        path = f"charts/{ci}"
        if c["id"] in seen_charts:
            err(f"I9 {path}: duplicate id {c['id']!r}")
        seen_charts.add(c["id"])
        inst = c.get("instrument")
        piece = c.get("piece")
        if (inst, piece, c["tier"]) in seen_tiers:
            err(f"I9 {path}: duplicate (instrument, piece, tier) {(inst, piece, c['tier'])}")
        seen_tiers.add((inst, piece, c["tier"]))
        if piece is not None and inst != "drums":
            err(f"I9 {path}: piece {piece!r} on a chart whose instrument is not drums")
        n_lanes = c.get("lanes", {}).get("count")
        if c["selector"] not in models:
            err(f"I9 {path}: selector {c['selector']!r} missing from provenance.models")
        seen_pairs: set[tuple[str, int | None]] = set()
        prev_sample = -1
        for ni, n in enumerate(c["notes"]):
            npath = f"{path}/notes/{ni}"
            event = events_by_id.get(n["event"])
            if event is None:
                err(f"I9 {npath}: unknown event {n['event']!r}")
                continue
            for other in n.get("merged_events", []):
                if other not in events_by_id:
                    err(f"I9 {npath}: unknown merged event {other!r}")
            if inst not in (None, "lead"):
                for eid in [n["event"], *n.get("merged_events", [])]:
                    stem = events_by_id[eid]["stem"] if eid in events_by_id else inst
                    if stem != inst:
                        err(f"I9 {npath}: event {eid!r} is on stem {stem!r}, not {inst!r}")
            if piece is not None:
                want = PIECE_CLASS.get(piece, piece)
                for eid in [n["event"], *n.get("merged_events", [])]:
                    cls = events_by_id[eid]["class"] if eid in events_by_id else want
                    if cls != want:
                        err(f"I9 {npath}: event {eid!r} is a {cls!r}, not {want!r}")
                    named = events_by_id[eid].get("cymbal") if eid in events_by_id else piece
                    if piece == "ride" and named != "ride":
                        err(f"I9 {npath}: event {eid!r} is not named a ride (cymbal: {named!r})")
            if n_lanes is not None and n["lane"] is not None and n["lane"] >= n_lanes:
                err(f"I9 {npath}: lane {n['lane']} not below lanes.count {n_lanes}")
            pair = (n["event"], n["lane"])
            if pair in seen_pairs:
                err(f"I9 {npath}: duplicate (event, lane) {pair}")
            seen_pairs.add(pair)
            if event["sample"] < prev_sample:
                err(f"I9 {npath}: notes must be in time order")
            prev_sample = event["sample"]
            if n["type"] == "hold":
                if "end_beat" not in n:
                    err(f"I9 {npath}: hold without end_beat")
                elif beat_to_fraction(n["end_beat"]) <= beat_to_fraction(event["beat"]):
                    err(f"I9 {npath}: hold end_beat must be after the event's beat")

    # I9: derived-from links resolve to one note of the same event in another chart; a derived
    #     hold ends no later than its source; links between charts form no cycle.
    notes_of: dict[str, dict[str, list[dict]]] = {}
    for c in doc["charts"]:
        by_event = notes_of.setdefault(c["id"], {})
        for n in c["notes"]:
            by_event.setdefault(n["event"], []).append(n)
    links: dict[str, set[str]] = {}
    for ci, c in enumerate(doc["charts"]):
        for ni, n in enumerate(c["notes"]):
            link = n.get("from")
            if link is None:
                continue
            npath = f"charts/{ci}/notes/{ni}"
            if link["chart"] == c["id"] or link["chart"] not in notes_of:
                err(
                    f"I9 {npath}: from names chart {link['chart']!r}, not another chart of the file"
                )
                continue
            if link["event"] not in [n["event"], *n.get("merged_events", [])]:
                err(f"I9 {npath}: from event {link['event']!r} is not this note's event")
            found = notes_of[link["chart"]].get(link["event"], [])
            if len(found) != 1:
                err(
                    f"I9 {npath}: chart {link['chart']!r} has {len(found)} notes of {link['event']!r}"
                )
                continue
            links.setdefault(c["id"], set()).add(link["chart"])
            src = found[0]
            if n["type"] == "hold" and "end_beat" in n:
                if src["type"] != "hold" or "end_beat" not in src:
                    err(f"I9 {npath}: a hold derived from a tap")
                elif beat_to_fraction(n["end_beat"]) > beat_to_fraction(src["end_beat"]):
                    err(f"I9 {npath}: end_beat after the end_beat of the note it comes from")
    state: dict[str, int] = {}

    def visit(chart_id: str) -> bool:
        if state.get(chart_id) == 1:
            return True
        if state.get(chart_id) == 2:
            return False
        state[chart_id] = 1
        cyclic = any(visit(nxt) for nxt in sorted(links.get(chart_id, ())))
        state[chart_id] = 2
        return cyclic

    for chart_id in sorted(links):
        if visit(chart_id):
            err(f"I9 charts: derived-from links form a cycle through {chart_id!r}")
            break
    return errors


def validate(doc: dict, strict: bool = False, snap_tolerance_ms: float | None = None) -> list[str]:
    errors, later_minor = version_errors(doc)
    if errors:
        return errors  # another format, or a major version this validator cannot read
    errors = value_errors(doc)
    if errors:
        return errors  # the schema and invariants assume finite, bounded values
    errors = _schema_errors(doc, strict, later_minor)
    if errors:
        return errors  # invariants assume the structure is right
    return invariant_errors(doc, snap_tolerance_ms)


def validate_bytes(
    data: bytes, strict: bool = False, snap_tolerance_ms: float | None = None
) -> list[str]:
    """A chart file's bytes: reading (L1, J1, J2), then validate()."""
    doc, errors = load_document(data)
    return errors or validate(doc, strict, snap_tolerance_ms)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--strict", action="store_true", help="fail if jsonschema is not installed")
    parser.add_argument(
        "--snap-tolerance-ms",
        type=float,
        default=None,
        help="also check that on_grid agrees with this tolerance",
    )
    args = parser.parse_args(argv)

    failed = False
    for path in args.files:
        try:
            data = path.read_bytes()
        except OSError as exc:
            print(f"{path}: cannot read: {exc}", file=sys.stderr)
            failed = True
            continue
        errors = validate_bytes(data, strict=args.strict, snap_tolerance_ms=args.snap_tolerance_ms)
        if errors:
            failed = True
            for message in errors:
                print(f"{path}: {message}", file=sys.stderr)
        else:
            print(f"{path}: OK")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
