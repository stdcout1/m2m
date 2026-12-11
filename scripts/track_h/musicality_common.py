"""Shared loading for the musicality family's scratch scripts (track H, docs/tracks/H/musicality.md).

Reads our charts from a work root (runs.jsonl: item -> work dir, the last ok run per item) with a
retry on a JSON error, since the runner rewrites them in place; never writes there.
"""

import json
import time
from pathlib import Path

from m2m.jsonio import read_json
from m2m.scorecard import core

ROOT = Path("shared/datasets")
WORK = Path("shared/cache/track_h")
SETS = {
    "sm": ("tier_h_sm", "work_sm"),
    "bms": ("tier_h_bms", "work_bms"),
    "ch": ("tier_h_ch", None),
}


def read_retry(path: Path, tries: int = 6):
    for k in range(tries):
        try:
            return read_json(path)
        except (json.JSONDecodeError, ValueError):
            if k == tries - 1:
                raise
            time.sleep(2.0)


def runs(work: str | None) -> dict[str, Path]:
    if work is None:
        return {}
    p = WORK / work / "runs.jsonl"
    if not p.exists():
        return {}
    out = {}
    for line in p.read_text().splitlines():
        r = json.loads(line)
        if r.get("ok"):
            out[r["item"]] = Path(r["work"])
    return out


def items(name: str, with_ours: bool = False):
    """(item, set_dir, our chart document or None) per item of a set."""
    set_name, work = SETS[name]
    set_dir = ROOT / set_name
    ours = runs(work)
    for it in read_json(set_dir / "index.json")["items"]:
        doc = None
        if it["id"] in ours and (ours[it["id"]] / "chart.json").exists():
            try:
                doc = read_retry(ours[it["id"]] / "chart.json")
            except (json.JSONDecodeError, ValueError):
                doc = None
        if with_ours and doc is None:
            continue
        yield it, set_dir, doc


def song_of(set_dir: Path, it: dict, doc: dict | None) -> core.Song:
    s = core.song(set_dir, it, doc)
    if doc is not None:
        s.extra["chart_doc"] = doc
    return s


def part_maps(doc: dict) -> dict[str, core.Notes]:
    """Our per-part maps (instrument charts, no drum pieces), chart id -> Notes."""
    return {
        c["id"]: core.ours(doc, c["id"])
        for c in doc["charts"]
        if c.get("instrument") and not c.get("piece") and c["notes"]
    }
