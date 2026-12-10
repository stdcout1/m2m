"""The m2m-beatmap JSON Schemas (src/m2m/schemas/beatmap/, copied to docs/formats/).

The published schemas accept unknown fields, as the compatibility policy requires of readers.
`strict` closes every object the schema describes (extensions stay open under `ext`), so the
exporter's own tests catch a field the format does not document.
"""

from __future__ import annotations

import copy
import json
from functools import cache
from importlib import resources

DOCUMENTS = ("manifest", "map", "song", "pitch")


@cache
def schema(document: str) -> dict:
    if document not in DOCUMENTS:
        raise ValueError(f"no schema for {document!r}")
    path = resources.files("m2m.schemas").joinpath("beatmap", f"{document}.schema.json")
    return json.loads(path.read_text("utf-8"))


def strict(s: dict) -> dict:
    """A copy with additionalProperties false on every object that lists its properties,
    except `ext` and the conditions of if/then rules."""
    s = copy.deepcopy(s)

    def walk(node, key=None):
        if isinstance(node, dict):
            if "properties" in node and "additionalProperties" not in node and key not in ("ext",):
                node["additionalProperties"] = False
            for k, v in node.items():
                if k == "if":  # a condition: closing it would switch its rule off
                    continue
                if k == "properties":
                    for pk, pv in v.items():
                        walk(pv, pk)
                else:
                    walk(v, k)
        elif isinstance(node, list):
            for v in node:
                walk(v, key)

    walk(s)
    return s


def errors(doc: dict, document: str | None = None, strict_mode: bool = False) -> list[str]:
    """Schema errors of one package document (its `document` field picks the schema)."""
    import jsonschema

    document = document or doc.get("document")
    s = schema(document)
    if strict_mode:
        s = strict(s)
    v = jsonschema.Draft202012Validator(s)
    out = sorted(v.iter_errors(doc), key=lambda e: list(e.absolute_path))
    return [f"{document}: /{'/'.join(str(p) for p in e.absolute_path)}: {e.message}" for e in out]
