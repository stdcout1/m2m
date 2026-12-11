"""Builders of the Tier H sets, one per source (`m2m.human.build` does the writing).

Each builder reads only files a human or an agent downloaded under `shared/datasets/` (see
docs/tracks/H/sources.md for each source's terms) and parses them with track H's readers.
"""

from __future__ import annotations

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
