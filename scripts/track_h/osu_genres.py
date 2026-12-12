"""Which genre each osu! download folder holds, content-blind (the coordinator, 2026-12-11).

Usage: python -I scripts/track_h/osu_genres.py shared/datasets/osu [--json OUT]

For each `search-*` folder, the share of beatmapsets whose mapper-written `Tags` or `Source`
name each genre (word match on a fixed keyword list). Prints per-folder totals only: no title,
tag, file name or note leaves this script.
"""

import argparse
import json
import re
import sys
from pathlib import Path

from m2m import osu as osu_parser
from m2m.human.sets import _osu_sets

GENRES = {
    "electronic": (
        "electronic",
        "edm",
        "dubstep",
        "drum and bass",
        "drum n bass",
        "dnb",
        "trance",
        "house",
        "techno",
        "electro",
        "hardcore",
        "hardstyle",
        "breakcore",
        "future bass",
        "chiptune",
        "eurobeat",
        "drumstep",
        "glitch hop",
        "speedcore",
    ),
    "pop": ("pop", "jpop", "kpop", "cpop", "idol", "vocaloid"),
    "rock": (
        "rock",
        "metal",
        "punk",
        "jrock",
        "metalcore",
        "post hardcore",
        "alternative",
        "grunge",
        "emo",
    ),
    "hip hop": ("hip hop", "hiphop", "rap", "trap"),
}


def words(text: str) -> str:
    t = text.lower().replace("&", " and ")
    t = re.sub(r"[^a-z0-9]+", " ", t)
    return f" {t} "


def hits(text: str) -> set[str]:
    t = words(text)
    out = set()
    for genre, kws in GENRES.items():
        if any(f" {k} " in t or f" {k.replace(' ', '')} " in t for k in kws):
            out.add(genre)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("root", type=Path)
    ap.add_argument("--json", type=Path)
    a = ap.parse_args()
    per: dict[str, dict] = {}
    for folder, _set_key, osus, _opener in _osu_sets(a.root):
        row = per.setdefault(folder, {"sets": 0, "unreadable": 0, "no_tags": 0, "any": 0})
        row["sets"] += 1
        if not osus:
            row["unreadable"] += 1
            continue
        text = ""
        for raw in osus.values():
            try:
                bm = osu_parser.parse(raw.decode("utf-8-sig", errors="replace"))
            except Exception:  # noqa: BLE001 - counted, never printed
                continue
            text += " " + bm.metadata.get("Tags", "") + " " + bm.metadata.get("Source", "")
        if not text.strip():
            row["no_tags"] += 1
        found = hits(text)
        row["any"] += bool(found)
        for g in found:
            row[g] = row.get(g, 0) + 1
    cols = list(GENRES)
    print("| folder | sets | " + " | ".join(cols) + " | none | no tags |")
    print("|---|---|" + "---|" * (len(cols) + 2))
    for folder, row in sorted(per.items()):
        n = row["sets"]
        shares = " | ".join(f"{row.get(g, 0) / n:.0%}" for g in cols)
        print(f"| {folder} | {n} | {shares} | {1 - row['any'] / n:.0%} | {row['no_tags']} |")
    if a.json:
        a.json.write_text(json.dumps(per, indent=1))
    sys.stdout.flush()


if __name__ == "__main__":
    main()
