"""Score vocal timing methods on the dev harness (devlib): any registered events backend's
`note_times` on Basic Pitch's cached vocal notes, or Basic Pitch's own times.

Usage: devrun.py METHOD[:k=v;k=v...] ... [--data rwc|rwc_dev|rwc_test|proxy_vox|proxy_mix|DIR]
METHOD is `bp_frame` or an events backend key (its params overridden by k=v, JSON values).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import devlib as dl  # noqa: E402

from m2m.stages import make_backend  # noqa: E402


def parse(spec: str) -> tuple[str, dict]:
    key, _, rest = spec.partition(":")
    params = {}
    for kv in filter(None, rest.split(";")):
        k, _, v = kv.partition("=")
        try:
            params[k] = json.loads(v)
        except json.JSONDecodeError:
            params[k] = v
    return key, params


def times(spec: str, item: dl.Item) -> list[float]:
    key, params = parse(spec)
    raw = bool(params.pop("raw", False))
    if key == "bp_frame":
        return [n.start for n in item.notes]
    if key == "vocal_voicing":
        b = make_backend("events", key, params)
        notes, _info = b.notes(item.x, item.sr)
        return [nt["raw" if raw else "sample"] for nt in notes]
    drop = set(params.pop("drop", []))  # harness only: leave out notes timed this way
    b = make_backend("events", key, {"chord": "none", **params})
    t, how, _info = b.note_times("vocals", item.x, item.sr, item.notes)
    drop.add("dropped")  # what the backend's detect leaves out (events_vocal_bp.DROPPED)
    return [ti for ti, h in zip(t, how, strict=True) if h.split("+")[-1] not in drop]


def load(data: str) -> list[dl.Item]:
    if data.startswith("rwc"):
        items = dl.load_rwc()
        return {"rwc": items, "rwc_dev": items[:15], "rwc_test": items[15:]}[data]
    if data == "proxy_vox":
        return dl.load_proxy("vox", "true")
    if data == "proxy_mix":
        return dl.load_proxy("mix", "true")
    if Path(data).is_dir():  # any vocal dataset in Tier A layout: every item, true stems
        return dl.load_proxy(None, "true", root=Path(data))
    raise ValueError(data)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("methods", nargs="+")
    ap.add_argument("--data", default="rwc")
    ap.add_argument("--keys", help="comma-separated pooled keys (default: devlib.HEAD)")
    a = ap.parse_args(argv)
    keys = tuple(a.keys.split(",")) if a.keys else dl.HEAD
    items = load(a.data)
    print(dl.header(keys), flush=True)
    for spec in a.methods:
        rows = [dl.score_item(it, times(spec, it)) for it in items]
        print(dl.line(spec[:28], rows, keys), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
