"""Deterministic JSON and hashing.

Every artifact is written through `write_json` so the same data always gives the same
bytes: fixed key order (insertion order from the code), floats rounded to a fixed number
of digits, and short scalar lists (beats, pairs) kept on one line for readable diffs.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

FLOAT_DIGITS = 6


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: str | Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while block := f.read(chunk):
            h.update(block)
    return h.hexdigest()


def canonical_json(obj: Any) -> str:
    """Compact, key-sorted JSON: the form that is hashed (config, cache keys)."""
    return json.dumps(rounded(obj), sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_json(obj: Any) -> str:
    return sha256_bytes(canonical_json(obj).encode("utf-8"))


def rounded(obj: Any, digits: int = FLOAT_DIGITS) -> Any:
    """Copy of obj with every float rounded; ints, strings and bools untouched."""
    if isinstance(obj, bool) or obj is None or isinstance(obj, (int, str)):
        return obj
    if isinstance(obj, float):
        if not math.isfinite(obj):
            raise ValueError(f"non-finite float in artifact: {obj}")
        value = round(obj, digits)
        return 0.0 if value == 0 else value  # no "-0.0"
    if isinstance(obj, dict):
        return {str(k): rounded(v, digits) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [rounded(v, digits) for v in obj]
    # numpy scalars
    if hasattr(obj, "item"):
        return rounded(obj.item(), digits)
    raise TypeError(f"cannot serialise {type(obj).__name__}")


def _is_scalar(v: Any) -> bool:
    return v is None or isinstance(v, (bool, int, float, str))


def dumps(obj: Any) -> str:
    """Pretty JSON with short scalar lists inline. Deterministic."""
    obj = rounded(obj)
    out: list[str] = []

    def emit(v: Any, indent: int) -> None:
        pad = "  " * indent
        if isinstance(v, dict):
            if not v:
                out.append("{}")
                return
            out.append("{\n")
            items = list(v.items())
            for i, (k, val) in enumerate(items):
                out.append(f"{pad}  {json.dumps(k, ensure_ascii=False)}: ")
                emit(val, indent + 1)
                out.append(",\n" if i < len(items) - 1 else "\n")
            out.append(pad + "}")
        elif isinstance(v, list):
            if not v:
                out.append("[]")
            elif all(_is_scalar(x) for x in v) and len(v) <= 16:
                out.append("[" + ", ".join(json.dumps(x, ensure_ascii=False) for x in v) + "]")
            else:
                out.append("[\n")
                for i, val in enumerate(v):
                    out.append(pad + "  ")
                    emit(val, indent + 1)
                    out.append(",\n" if i < len(v) - 1 else "\n")
                out.append(pad + "]")
        else:
            out.append(json.dumps(v, ensure_ascii=False))

    emit(obj, 0)
    out.append("\n")
    return "".join(out)


def write_json(path: str | Path, obj: Any) -> str:
    """Write obj as deterministic JSON; returns the file's sha256."""
    text = dumps(obj).encode("utf-8")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(text)
    os.replace(tmp, path)
    return sha256_bytes(text)


def read_json(path: str | Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_jsonl(path: str | Path, rows: list[dict]) -> str:
    text = "".join(canonical_json(r) + "\n" for r in rows).encode("utf-8")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text)
    return sha256_bytes(text)


def read_jsonl(path: str | Path) -> list[dict]:
    return [
        json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line
    ]


def utc_now() -> str:
    """Creation timestamp from the real clock; M2M_CREATED_UTC pins it for byte-identical runs.

    SOURCE_DATE_EPOCH is deliberately ignored: the Nix dev shell always sets it to 1980-01-01
    for reproducible builds, which stamped every result and chart with that date.
    """
    pinned = os.environ.get("M2M_CREATED_UTC")
    if pinned:
        return pinned
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
