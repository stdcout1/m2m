"""Build track H's Tier H sets (docs/tracks/H.md).

Usage: build_sets.py sm|bms|ch|osu [PER_GENRE] (run with python -I). `osu` grows
tier_h_osu to PER_GENRE songs per genre (default 15), keeping the items already built.
"""

import sys
from pathlib import Path

from m2m.human import sets

SHARED = Path(__file__).resolve().parents[2] / "shared"


def main() -> None:
    which = sys.argv[1]
    cache = SHARED / "cache" / "track_h" / "decoded"
    serenity = SHARED / "datasets" / "h_serenity_raw" / "unzipped"
    if which == "sm":
        out = SHARED / "datasets" / "tier_h_sm"
        if out.exists():
            raise SystemExit(f"{out} exists; move it away first")
        sets.build_serenity_sm(serenity, out, cache)
    elif which == "bms":
        # BMS has no audio file: m2m.human.render plays each chart's keysounds (decoded once,
        # cached by hash) and the set's items are excerpts of those renders.
        out = SHARED / "datasets" / "tier_h_bms"
        if out.exists():
            raise SystemExit(f"{out} exists; move it away first")
        bemuse = SHARED / "datasets" / "h_bemuse_raw"
        sets.build_bms(serenity, bemuse, out, SHARED / "cache" / "track_h" / "keysounds")
    elif which == "ch":
        raw = SHARED / "datasets" / "h_chorus_raw"
        out = SHARED / "datasets" / "tier_h_ch"
        if out.exists():
            raise SystemExit(f"{out} exists; move it away first")
        sets.build_ch(raw, out, cache)
    elif which == "ch-human":
        # human.json only, with the current reader (the audio and stems stay as built)
        sets.ch_rewrite_human(
            SHARED / "datasets" / "h_chorus_raw", SHARED / "datasets" / "tier_h_ch"
        )
    elif which == "osu":
        per_genre = int(sys.argv[2]) if len(sys.argv) > 2 else 15
        out = SHARED / "datasets" / "tier_h_osu"
        sets.build_osu(
            SHARED / "datasets" / "osu", out, SHARED / "cache" / "track_h" / "osu", per_genre
        )
    else:
        raise SystemExit(f"unknown set {which}")


if __name__ == "__main__":
    main()
