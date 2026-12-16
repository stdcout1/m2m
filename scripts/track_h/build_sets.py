"""Build track H's Tier H sets (docs/tracks/H.md).

Usage: build_sets.py sm|bms|ch|osu [PER_GENRE] (run with python -I). `osu` grows
tier_h_osu to PER_GENRE songs per genre (default 15), keeping the items already built.

Split version 2 (H12; m2m.human.build.split_of, src/m2m/human/splits.json):
  build_sets.py resplit            # every set's items take the registry's split
  build_sets.py ch-add RAW         # a new Chorus Encore download (shared/datasets/RAW), held out
  build_sets.py sm-add RAW COMMIT  # Serenity song folders from branch v3.5 at COMMIT, held out
  build_sets.py sm-pack-add RAW [DEDUPE]    # StepMania packs the human downloaded (RAW/<pack>/<song>/)
  build_sets.py bms-add RAW N [DEDUPE]      # a BMS event the human downloaded: N songs, one per team
  build_sets.py osu-add FOLDER N [DEDUPE]   # a fresh osu! search (datasets/osu/search-FOLDER): N songs
All read DEDUPE (default shared/results/H/fresh/dedupe_<set>.json; fresh_dedupe.py) and leave its
keys out. RAW must be listed in SM_PACKS or BMS_EVENTS, with its terms.

Split version 3 (track F; m2m.human.build.pool_of):
  build_sets.py split-v3           # the registry: train kept, today's held-out songs seen_once
  build_sets.py pools SET          # the set's new held-out songs into pools A and B, once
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
# The human's StepMania downloads: raw folder -> terms (docs/tracks/H/sources.md).
SM_PACKS = {
    "h_fresh_sm_raw": SM_PACK_TERMS.format(raw="h_fresh_sm_raw"),
    "h_fresh_sm2_raw": (
        'StepMania pack "$recycle.bin" downloaded by the human (2026-12-16, track F) into '
        "shared/datasets/h_fresh_sm2_raw: the pack carries no readme or licence (pack.ini and a "
        "banner only). Music copyrighted by its artists: local research only "
        "(docs/tracks/H/sources.md)."
    ),
}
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
G2R_TERMS = (
    "GO BACK 2 YOUR ROOTS 2018 CLIMAX (G2R2018), the {division} division, downloaded by the "
    "human (2026-12-16, track F; the BOF venue refuses agents, the human may download). Every "
    "entry's text files were searched for terms of use and each hit read in context: none "
    "forbids local use but two songs' readmes, left out. Music copyrighted by its artists: "
    "local research only (docs/tracks/H/sources.md)."
)
# The human's BMS event downloads: raw folder -> terms, and the songs left out by terms: by
# team where a team's readme forbids our use, by song (`<team>/<song folder>`) where one
# song's readme does (docs/tracks/H/sources.md). Key prefixes: sets.BMS_EVENT_PREFIX.
BMS_EVENTS = {
    "h_fresh_bms_raw": {"terms": BOFXV_TERMS, "teams_out": BOFXV_TERMS_LEFT_OUT, "songs_out": {}},
    "h_fresh_bms2_raw": {
        "terms": G2R_TERMS.format(division="overground"),
        "teams_out": {},
        "songs_out": {
            "【急募】蝙蝠先生の連絡先/[Yosk!]windsambaland(ogg)": (
                "上記以外の内容で楽曲、およびBGAを使用したい場合は必ずYosk!へ連絡をください。"
            ),
        },
    },
    "h_fresh_bms3_raw": {
        "terms": G2R_TERMS.format(division="underground"),
        "teams_out": {},
        "songs_out": {
            "Abyssal Frontier/requiem_sakamiya_ogg": (
                "※このBMSのデータをBMSの範囲外で使用する事を禁じます。"
            ),
        },
    },
}


def dedupe_report(which: str, arg: int) -> dict:
    """sys.argv[arg] if given, else H13's report for the set."""
    path = Path(sys.argv[arg]) if len(sys.argv) > arg else FRESH / f"dedupe_{which}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def dedupe_keys(which: str, arg: int) -> set[str]:
    return set(dedupe_report(which, arg)["keys"])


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
        index = json.loads((out / "index.json").read_text(encoding="utf-8"))
        per_genre = index["per_genre"]
        left = dedupe_report("osu", 4)["left_out_audio_sha256"]
        # Earlier fresh folders keep their quotas, so the items built from them stay chosen.
        quota = {**index.get("quota", {}), folder: n}
        # The audio cache keeps what it held before (the earlier folders' songs); the entries
        # this build adds are removed afterwards (track F: about 25 MB a song, and a fresh
        # search may bring hundreds), as bms-add's keysound caches are.
        cache = SHARED / "cache" / "track_h" / "osu"
        before = {p for p in cache.rglob("*") if p.is_file()}
        try:
            sets.build_osu(
                SHARED / "datasets" / "osu",
                out,
                cache,
                per_genre,
                quota=quota,
                exclude_audio=frozenset(left),
            )
        finally:
            added = [p for p in cache.rglob("*") if p.is_file() and p not in before]
            mb = sum(p.stat().st_size for p in added) / 2**20
            for p in added:
                p.unlink()
            print(f"audio cache: {len(added)} new files ({mb:.0f} MiB) removed")
    elif which == "resplit":
        for name in ("sm", "bms", "ch", "osu"):
            sets.resplit(SHARED / "datasets" / f"tier_h_{name}")
    elif which == "split-v3":
        sets.start_split_v3(
            [SHARED / "datasets" / f"tier_h_{name}" for name in ("bms", "ch", "osu", "sm")],
            "2026-12-16, track F (tracks/F-fresh-sets.md): the fresh held-out songs of H12/H13 "
            "were looked at once (H14) and are listed as seen_once; the human's second batch "
            "of fresh songs goes into two held-out pools",
        )
    elif which == "pools":
        sets.assign_pools(SHARED / "datasets" / f"tier_h_{sys.argv[2]}")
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
            SM_PACKS[raw.name],
            f"StepMania packs in {raw.name} (the human's download)",
            songs=sets.pack_sm_songs(raw),
            exclude=dedupe_keys("sm", 3),
        )
    elif which == "bms-add":
        raw = SHARED / "datasets" / sys.argv[2]
        ev = BMS_EVENTS[raw.name]
        event = next(p for p in raw.iterdir() if p.is_dir())
        prefix = sets.BMS_EVENT_PREFIX[raw.name]
        songs = sets.event_bms_songs(event, prefix)
        terms_out = {
            s["key"]
            for s in songs
            if s["team"] in ev["teams_out"]
            or s["key"].removeprefix(f"{prefix}/") in ev["songs_out"]
        }
        named = len(ev["teams_out"]) + len(ev["songs_out"])
        if sum(s["key"].removeprefix(f"{prefix}/") in ev["songs_out"] for s in songs) != len(
            ev["songs_out"]
        ):
            raise SystemExit("a song left out by terms is not in the event")
        print(f"left out by terms: {len(terms_out)} songs ({named} teams or songs named)")
        sets.add_bms(
            songs,
            SHARED / "datasets" / "tier_h_bms",
            SHARED / "cache" / "track_h" / "tmp_keysounds",
            ev["terms"],
            f"{event.name if prefix != 'bofxv' else 'BOFXV'} in {raw.name} (the human's download)",
            limit=int(sys.argv[3]),
            exclude=dedupe_keys("bms", 4) | terms_out,
        )
    else:
        raise SystemExit(f"unknown set {which}")


if __name__ == "__main__":
    main()
