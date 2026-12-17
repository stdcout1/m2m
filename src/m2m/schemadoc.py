"""Field reference tables generated from a format's JSON Schema (track N).

Every field of a document with its type, units, range or values, whether it is required,
whether it may be null, and its default, in one Markdown table per document. The format
specifications include these tables (spec/FIELDS.md, docs/formats/m2m-beatmap-fields.md), and
tests check that they equal what this module generates, so a document and its schema cannot
disagree. Regenerate with `python -m m2m.schemadoc --write`.

Units come from the field's name (UNITS, then the suffix rules in `unit_of`); a field the rules
do not cover has none. The default is the schema's `default` keyword where it has one. An
optional field without one has no default value: its absence means what the field's
description says, and the table says "absent".
"""

from __future__ import annotations

import argparse
import json
import sys

from m2m.paths import repo_root

MAX_INTEGER = 2**53 - 1

# Units by field name, where the name's suffix does not say (see unit_of).
UNITS = {
    "sample_rate": "Hz",
    "channels": "channels",
    "num_samples": "samples per channel",
    "hop_samples": "samples",
    "bytes": "bytes",
    "bpm": "beats per minute",
    "display_bpm": "beats per minute (text)",
    "beat_length_ms": "ms per beat",
    "nps": "notes per second",
    "peak_nps": "notes per second",
    "pitch_midi": "MIDI note number",
    "pitch": "MIDI note number",
    "pitch_min": "MIDI note number",
    "pitch_max": "MIDI note number",
    "level": "selector's scale",
    "numerator": "beats per bar",
    "meter": "beats per bar",
    "snap_divisor": "subdivisions per beat",
    "beat_fraction": "beats",
    "beat": "beats",
    "beats": "beats",
    "strength": "0 to 1",
    "confidence": "0 to 1",
    "timing_confidence": "0 to 1",
    "intensity": "0 to 1",
    "lane": "lane index",
    "lane_count": "lanes",
    "count": "count",
    "difficulty_index": "rank from 0",
    "bar": "bars from bar 0",
    "beat_in_bar": "beats from the bar line",
    "residual_samples": "samples",
    "duration_samples": "samples",
    "bias_samples": "samples",
    "bias_ms": "ms",
    **dict.fromkeys(
        (
            "notes",
            "taps",
            "holds",
            "chords",
            "lanes_used",
            "phrases",
            "frames",
            "voiced_frames",
            "times",
            "pairs",
            "holds_ended_by_selector",
            "holds_unmeasured",
        ),
        "count",
    ),
}


def unit_of(name: str) -> str:
    if name in UNITS:
        return UNITS[name]
    if name.endswith("_ms") or name == "ms":
        return "ms"
    if name.endswith("_db"):
        return "dB"
    if name.endswith("sample") or name.endswith("_samples"):
        return "samples (PCM frames from sample 0)"
    if name.endswith("beat") or name.endswith("_beat"):
        return "beats"
    return ""


class Doc:
    def __init__(self, schema: dict):
        self.schema = schema

    def resolve(self, s: dict) -> dict:
        """Follow $ref (local only), merging the referring schema's own keywords on top."""
        seen = 0
        while "$ref" in s and seen < 32:
            ref = s["$ref"]
            if not ref.startswith("#/"):
                raise ValueError(f"only local $ref are supported: {ref}")
            target: object = self.schema
            for part in ref[2:].split("/"):
                target = target[part]  # type: ignore[index]
            s = {**target, **{k: v for k, v in s.items() if k != "$ref"}}  # type: ignore[dict-item]
            seen += 1
        return s

    def ref_name(self, s: dict) -> str | None:
        ref = s.get("$ref", "")
        return ref.rsplit("/", 1)[-1] if ref.startswith("#/$defs/") else None


def _types(s: dict) -> list[str]:
    t = s.get("type")
    if t is None:
        if "const" in s:
            return [type(s["const"]).__name__.replace("str", "string").replace("int", "integer")]
        if "enum" in s:
            kinds = {
                "null" if v is None else "string" if isinstance(v, str) else "integer"
                for v in s["enum"]
            }
            return sorted(kinds)
        if "properties" in s:
            return ["object"]
        return []
    return [t] if isinstance(t, str) else list(t)


def _type_text(doc: Doc, s: dict) -> str:
    name = doc.ref_name(s)
    r = doc.resolve(s)
    if name == "beat" or (r.get("prefixItems") and len(r["prefixItems"]) == 3 and name is None):
        if name == "beat" or "whole" in r.get("description", ""):
            return "beat `[whole, numerator, denominator]`"
    if "oneOf" in r:
        return " or ".join(_type_text(doc, o) for o in r["oneOf"])
    types = [t for t in _types(r) if t != "null"]
    if types == ["array"]:
        items = r.get("items")
        if isinstance(items, dict):
            return f"array of {_type_text(doc, items)}"
        if r.get("prefixItems"):
            inner = ", ".join(_type_text(doc, p) for p in r["prefixItems"])
            return f"array `[{inner}]`"
        return "array"
    if (
        types == ["object"]
        and "properties" not in r
        and isinstance(r.get("additionalProperties"), dict)
    ):
        return f"object of {_type_text(doc, r['additionalProperties'])}"
    return " or ".join(types) if types else "any"


def _range_text(doc: Doc, s: dict) -> str:
    if doc.ref_name(s) == "beat":
        return "canonical: 0 <= numerator < denominator, in lowest terms"
    r = doc.resolve(s)
    if "oneOf" in r:
        return "; ".join(t for t in (_range_text(doc, o) for o in r["oneOf"]) if t)
    parts = []
    if "const" in r:
        parts.append(f"`{json.dumps(r['const'])}`")
    if "enum" in r:
        parts.append(", ".join(f"`{json.dumps(v)}`" for v in r["enum"]))
    lo = r.get("minimum")
    lo_x = r.get("exclusiveMinimum")
    hi = r.get("maximum")
    hi_x = r.get("exclusiveMaximum")
    if lo is not None and hi is not None:
        parts.append(f"{lo} to {hi}")
    else:
        if lo is not None:
            parts.append(f">= {lo}")
        if hi is not None:
            parts.append(f"<= {hi}")
    if lo_x is not None:
        parts.append(f"> {lo_x}")
    if hi_x is not None:
        parts.append(f"< {hi_x}")
    if "pattern" in r:
        parts.append(f"pattern `{r['pattern']}`")
    if "minLength" in r:
        parts.append(f"length >= {r['minLength']}")
    if "minItems" in r and "maxItems" in r and r["minItems"] == r["maxItems"]:
        parts.append(f"{r['minItems']} items")
    else:
        if "minItems" in r:
            parts.append(f">= {r['minItems']} items")
        if "maxItems" in r:
            parts.append(f"<= {r['maxItems']} items")
    if "propertyNames" in r:
        names = doc.resolve(r["propertyNames"])
        if "pattern" in names:
            parts.append(f"keys match `{names['pattern']}`")
    types = _types(r)
    if "integer" in types and lo is None and lo_x is None and hi is None and not parts:
        parts.append(f"+-{MAX_INTEGER} (2^53 - 1)")
    return "; ".join(parts)


def _nullable(doc: Doc, s: dict) -> bool:
    r = doc.resolve(s)
    if "oneOf" in r:
        return any(_nullable(doc, o) for o in r["oneOf"])
    return "null" in _types(r) or (r.get("enum") is not None and None in r["enum"])


def rows(doc: Doc, s: dict, prefix: str, required: bool, out: list[list[str]]) -> None:
    """One row per field under schema `s` at path `prefix`, depth first."""
    r = doc.resolve(s)
    if doc.ref_name(s) == "beat" or doc.ref_name(s) == "ext":
        return
    props = r.get("properties", {})
    req = set(r.get("required", []))
    for name, sub in props.items():
        path = f"{prefix}.{name}" if prefix else name
        sr = doc.resolve(sub)
        default = (
            f"`{json.dumps(sr['default'])}`"
            if "default" in sr
            else "absent"
            if name not in req
            else ""
        )
        type_text = _type_text(doc, sub)
        structured = type_text.startswith(("object", "array of object"))
        out.append(
            [
                f"`{path}`",
                type_text,
                "" if structured else unit_of(name),
                _range_text(doc, sub),
                "yes" if name in req else "no",
                "yes" if _nullable(doc, sub) else "no",
                default,
            ]
        )
        _children(doc, sub, path, out)
    extra = r.get("additionalProperties")
    if isinstance(extra, dict) and props:
        _children(doc, extra, f"{prefix}.<key>" if prefix else "<key>", out)


def _children(doc: Doc, s: dict, path: str, out: list[list[str]]) -> None:
    r = doc.resolve(s)
    if doc.ref_name(s) in ("beat", "ext"):
        return
    for option in r.get("oneOf", []):
        if "properties" in doc.resolve(option):
            rows(doc, option, path, True, out)
    if "properties" in r:
        rows(doc, s, path, True, out)
    elif isinstance(r.get("additionalProperties"), dict):
        _children(doc, r["additionalProperties"], f"{path}.<key>", out)
    items = r.get("items")
    if isinstance(items, dict):
        _children(doc, items, f"{path}[]", out)


HEADER = ["Field", "Type", "Units", "Range or values", "Required", "Nullable", "Default"]


def table(schema: dict) -> str:
    doc = Doc(schema)
    out: list[list[str]] = []
    rows(doc, schema, "", True, out)
    lines = ["| " + " | ".join(HEADER) + " |", "|" + "---|" * len(HEADER)]
    for row in out:
        cells = [c.replace("|", "\\|") if c else "" for c in row]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


# The generated files: (output, title, intro, [(heading, schema path)]).
FILES = [
    (
        "spec/FIELDS.md",
        "m2m-chart field reference",
        "Every field of an `m2m-chart` 1.0 document, generated from "
        "`canonical-chart.schema.json` by `python -m m2m.schemadoc --write` (a test keeps this "
        "file and the schema in step). The meaning of each field and the rules between fields "
        "are in [FORMAT.md](FORMAT.md). Units: samples are PCM frame indices into the canonical "
        "audio from frame 0; beats are exact `[whole, numerator, denominator]` values (FORMAT.md, "
        '"Beat values"). Every integer lies within +-(2^53 - 1) (J3), every string is at most '
        '65,536 bytes in UTF-8 (L2). Default "absent": the field has no default value, and its '
        "absence means what FORMAT.md says.",
        [("Chart document", "spec/canonical-chart.schema.json")],
    ),
    (
        "docs/formats/m2m-beatmap-fields.md",
        "m2m-beatmap field reference",
        "Every field of the four documents of an `m2m-beatmap` package, generated from the "
        "schemas in `docs/formats/m2m-beatmap/` by `python -m m2m.schemadoc --write` (a test "
        "keeps this file and the schemas in step). The meaning of each field is in "
        "[m2m-beatmap.md](m2m-beatmap.md). Units: `ms` are integer milliseconds from the first "
        "PCM frame of the audio; samples are PCM frame indices from frame 0. Beats are exact "
        "`[whole, numerator, denominator]` values in canonical form. Every integer lies within "
        "+-(2^53 - 1), and every string is at most 65,536 bytes in UTF-8 (m2m-beatmap.md, "
        '"Limits"). Default "absent": the field has no default value, and its absence means '
        "what m2m-beatmap.md says. `ext` objects (extensions) are allowed on every document and "
        "note and are not listed.",
        [
            (
                "manifest.json (`document: manifest`)",
                "docs/formats/m2m-beatmap/manifest.schema.json",
            ),
            ("Map documents (`document: map`)", "docs/formats/m2m-beatmap/map.schema.json"),
            ("song.json (`document: song`)", "docs/formats/m2m-beatmap/song.schema.json"),
            ("Pitch lines (`document: pitch`)", "docs/formats/m2m-beatmap/pitch.schema.json"),
        ],
    ),
]


def render(spec: tuple) -> str:
    _out, title, intro, sections = spec
    root = repo_root()
    parts = [f"# {title}\n", intro + "\n"]
    for heading, path in sections:
        schema = json.loads((root / path).read_text(encoding="utf-8"))
        parts.append(f"## {heading}\n")
        parts.append(table(schema))
    return "\n".join(parts)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--write", action="store_true", help="write the files (default: check)")
    a = ap.parse_args(argv)
    root = repo_root()
    stale = []
    for spec in FILES:
        path = root / spec[0]
        text = render(spec)
        if a.write:
            path.write_text(text, encoding="utf-8")
            print(path)
        elif not path.is_file() or path.read_text(encoding="utf-8") != text:
            stale.append(spec[0])
    for s in stale:
        print(
            f"{s}: not what the schemas generate (python -m m2m.schemadoc --write)", file=sys.stderr
        )
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main())
