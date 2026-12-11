"""Build track H's Tier H sets (docs/tracks/H.md). Usage: build_sets.py sm|bms|ch (run with python -I)."""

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
    else:
        raise SystemExit(f"unknown set {which}")


if __name__ == "__main__":
    main()
