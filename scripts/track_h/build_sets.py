"""Build track H's Tier H sets (docs/tracks/H.md).

Usage: build_sets.py sm|bms|ch|osu [PER_GENRE] (run with python -I). `osu` grows
tier_h_osu to PER_GENRE songs per genre (default 15), keeping the items already built.

Split version 2 (H12; m2m.human.build.split_of, src/m2m/human/splits.json):
  build_sets.py resplit            # every set's items take the registry's split
  build_sets.py ch-add RAW         # a new Chorus Encore download (shared/datasets/RAW), held out
  build_sets.py sm-add RAW COMMIT  # Serenity song folders from branch v3.5 at COMMIT, held out
  build_sets.py sm-pack-add RAW    # StepMania packs the human downloaded (RAW/<pack>/<song>/)
  build_sets.py bms-add RAW N      # a BMS event the human downloaded: N songs, one per team
  build_sets.py osu-add FOLDER N   # a fresh osu! search (datasets/osu/search-FOLDER): N songs
All read shared/results/H/fresh/dedupe_<set>.json (fresh_dedupe.py) and leave its keys out.
"""

import json
import sys
from pathlib import Path

from m2m.human import sets

SHARED = Path(__file__).resolve().parents[2] / "shared"
FRESH = SHARED / "results" / "H" / "fresh"
SM_PACK_TERMS = (
    "StepMania pack downloaded by the human (2026-12-13, H13) into shared/datasets/{raw}: the "
    "pack carries no readme or licence. Music copyrighted by its artists: local research only "
    "(docs/tracks/H/sources.md)."
)
BOFXV_TERMS = (
    "THE BMS OF FIGHTERS eXtreme Violence (BOFXV), entries No.1 to No.149, downloaded by the "
    "human (2026-12-13, H13; the BOF venue refuses agents, the human may download). Every "
    "team's readme was read: none forbids local use but one team's, left out. Music copyrighted "
    "by its artists: local research only (docs/tracks/H/sources.md)."
)
# Teams whose readme forbids our use (docs/tracks/H/sources.md, 2026-12-13): left out.
BOFXV_TERMS_LEFT_OUT = {
    "おさかなりょーり！": "※このBMSのデータをBMSの範囲外で使用する事を禁じます。",
}


def dedupe_keys(which: str) -> set[str]:
    return set(json.loads((FRESH / f"dedupe_{which}.json").read_text())["keys"])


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
    elif which == "osu-add":
        # A fresh search folder (H13): its own quota, the other genres as built; songs held
        # elsewhere (fresh_dedupe.py osu) left out by their audio hash.
        folder, n = sys.argv[2], int(sys.argv[3])
        out = SHARED / "datasets" / "tier_h_osu"
        per_genre = json.loads((out / "index.json").read_text(encoding="utf-8"))["per_genre"]
        left = json.loads((FRESH / "dedupe_osu.json").read_text(encoding="utf-8"))[
            "left_out_audio_sha256"
        ]
        sets.build_osu(
            SHARED / "datasets" / "osu",
            out,
            SHARED / "cache" / "track_h" / "osu",
            per_genre,
            quota={folder: n},
            exclude_audio=frozenset(left),
        )
    elif which == "resplit":
        for name in ("sm", "bms", "ch", "osu"):
            sets.resplit(SHARED / "datasets" / f"tier_h_{name}")
    elif which == "ch-add":
        sets.add_ch(SHARED / "datasets" / sys.argv[2], SHARED / "datasets" / "tier_h_ch", cache)
    elif which == "sm-add":
        commit = sys.argv[3]
        terms = sets.SERENITY_TERMS.replace(
            "release v3.0s3", f"branch v3.5 at commit {commit}, song folders fetched one by one"
        )
        sets.add_serenity_sm(
            SHARED / "datasets" / sys.argv[2],
            SHARED / "datasets" / "tier_h_sm",
            cache,
            terms,
            f"OutFox Serenity branch v3.5 at {commit}",
        )
    elif which == "sm-pack-add":
        raw = SHARED / "datasets" / sys.argv[2]
        sets.add_serenity_sm(
            raw,
            SHARED / "datasets" / "tier_h_sm",
            cache,
            SM_PACK_TERMS.format(raw=raw.name),
            f"StepMania packs in {raw.name} (the human's download)",
            songs=sets.pack_sm_songs(raw),
            exclude=dedupe_keys("sm"),
        )
    elif which == "bms-add":
        raw = SHARED / "datasets" / sys.argv[2]
        event = next(p for p in raw.iterdir() if p.is_dir())
        songs = sets.event_bms_songs(event, "bofxv")
        terms_out = {s["key"] for s in songs if s["team"] in BOFXV_TERMS_LEFT_OUT}
        print(f"left out by terms: {len(terms_out)} songs of {len(BOFXV_TERMS_LEFT_OUT)} team")
        sets.add_bms(
            songs,
            SHARED / "datasets" / "tier_h_bms",
            SHARED / "cache" / "track_h" / "tmp_keysounds",
            BOFXV_TERMS,
            f"BOFXV in {raw.name} (the human's download)",
            limit=int(sys.argv[3]),
            exclude=dedupe_keys("bms") | terms_out,
        )
    else:
        raise SystemExit(f"unknown set {which}")


if __name__ == "__main__":
    main()
