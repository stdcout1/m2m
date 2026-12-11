"""Builders of the Tier H sets, one per source (`m2m.human.build` does the writing).

Each builder reads only files a human or an agent downloaded under `shared/datasets/` (see
docs/tracks/H/sources.md for each source's terms) and parses them with track H's readers.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from m2m.human import build, simfile
from m2m.jsonio import sha256_file

SERENITY_TERMS = (
    "OutFox Serenity (github.com/TeamRizu/OutFox-Serenity, release v3.0s3): charts CC BY 3.0/4.0 "
    "by their authors; music under a free licence allowing redistribution (pack guidelines; a "
    "song's credits.txt overrides). docs/tracks/H/sources.md."
)


def serenity_sm_songs(raw: Path, modes: tuple[str, ...] = ("dance-single",)) -> list[dict]:
    songs = []
    for ssc in sorted(raw.rglob("*.ssc")):
        charts = [c for c in simfile.read(ssc) if c.mode in modes and c.notes]
        if not charts:
            continue
        audio = ssc.parent / charts[0].audio[0] if charts[0].audio else None
        if audio is None or not audio.exists():
            continue
        songs.append({"key": ssc.parent.name, "ssc": ssc, "audio": audio, "charts": charts})
    return songs


def build_serenity_sm(
    raw: Path, out: Path, cache: Path, log=print, modes: tuple[str, ...] = ("dance-single",)
) -> dict:
    dataset = "tier_h_sm@0.1.0"
    songs = serenity_sm_songs(raw, modes)
    decoded = {}
    lags = {}
    for s in songs:
        pcm, sr, meta = build.decode(s["audio"], cache)
        decoded[s["key"]] = (pcm, sr, meta)
        lags[s["key"]] = build.song_offset_ms(pcm, sr, s["charts"])
        log(f"{s['key'][:40]:40s} {build.split_of('sm', s['key']):7s} lag {lags[s['key']]}")
    conv = build.convention(
        [lags[s["key"]] for s in songs if build.split_of("sm", s["key"]) == "train"]
    )
    log(f"convention: {conv}")
    cases = {}
    for s in songs:
        pcm, sr, meta = decoded[s["key"]]
        iid = build.item_id("sm", s["key"])
        cases[iid] = build.write_item(
            out / iid,
            dataset=dataset,
            source="sm",
            song_key=s["key"],
            pcm=pcm,
            sample_rate=sr,
            charts=s["charts"],
            offset_ms=conv["offset_ms"],
            song_offset=lags[s["key"]],
            terms=SERENITY_TERMS,
            inputs={s["ssc"].name: sha256_file(s["ssc"]), s["audio"].name: sha256_file(s["audio"])},
            extra={"decode": meta["audio"]["source"], "modes": list(modes)},
        )
    build.write_index(
        out,
        dataset,
        cases,
        {
            "convention": conv,
            "source": "OutFox Serenity v3.0s3",
            "builder_version": build.BUILDER_VERSION,
        },
    )
    return conv


# ------------------------------------------------------------------------------------ #
# osu!mania 4K (the human's download; no agent reads its contents)
# ------------------------------------------------------------------------------------ #

OSU_TERMS = (
    "osu! beatmaps downloaded by the human with osu-collect (ranked mania 4K). Our code may score "
    "and tune on them with a held-out part; no agent reads their contents or fetches osu! data "
    "(docs/DECISIONS.md, 2026-12-11). Audio copyrighted: local research only."
)


def _osu_sets(root: Path):
    """(genre, set key, {name: bytes} of .osu files, audio opener) per beatmapset, from `.osz`
    archives or extracted folders under root/search-*/."""
    import zipfile

    for genre_dir in sorted(p for p in root.iterdir() if p.is_dir()):
        genre = genre_dir.name.removeprefix("search-")
        for osz in sorted(genre_dir.rglob("*.osz")):
            try:
                z = zipfile.ZipFile(osz)
            except zipfile.BadZipFile:
                yield genre, osz.stem, None, None
                continue
            names = [n for n in z.namelist() if not n.endswith("/")]
            osus = {n: z.read(n) for n in names if n.lower().endswith(".osu")}
            yield (
                genre,
                osz.stem,
                osus,
                (lambda name, z=z, names=names: _zip_member(z, names, name)),
            )
        for d in sorted({p.parent for p in genre_dir.rglob("*.osu")}):
            osus = {p.name: p.read_bytes() for p in d.glob("*.osu")}
            yield genre, d.name, osus, (lambda name, d=d: d / name if (d / name).exists() else None)


def _zip_member(z, names: list[str], name: str) -> bytes | None:
    for n in names:
        if n.lower() == name.lower():
            return z.read(n)
    return None


def osu_inventory(root: Path, keys: int = 4) -> list[dict]:
    """Every beatmapset's mania charts (counts only), per audio file. Content-blind: the
    returned rows hold ids, counts and hashes, never titles or notes."""
    from m2m import osu as osu_parser
    from m2m.human import osumania

    rows = []
    for genre, set_key, osus, opener in _osu_sets(root):
        if osus is None:
            rows.append({"genre": genre, "set": set_key, "error": "bad archive"})
            continue
        by_audio: dict[str, list] = {}
        errors = 0
        for name, raw in sorted(osus.items()):
            try:
                bm = osu_parser.parse(raw.decode("utf-8-sig", errors="replace"))
                c = osumania.from_beatmap(bm, file=name)
            except Exception:  # noqa: BLE001 - counted, never printed (the file's contents)
                errors += 1
                continue
            if c is None or c.lanes != keys or len(c.notes) < 16:
                continue
            by_audio.setdefault(c.audio[0], []).append(c)
        for audio_name, charts in sorted(by_audio.items()):
            rows.append(
                {
                    "genre": genre,
                    "set": set_key,
                    "audio": audio_name,
                    "charts": charts,
                    "opener": opener,
                    "parse_errors": errors,
                    "song_key": f"{set_key}:{hashlib.sha256(audio_name.encode()).hexdigest()[:8]}",
                }
            )
    return rows
