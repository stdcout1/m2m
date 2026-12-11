"""Builders of the Tier H sets, one per source (`m2m.human.build` does the writing).

Each builder reads only files a human or an agent downloaded under `shared/datasets/` (see
docs/tracks/H/sources.md for each source's terms) and parses them with track H's readers.
"""

from __future__ import annotations

import hashlib
from fractions import Fraction
from pathlib import Path

import numpy as np

from m2m import audio as audio_io
from m2m.human import READER_VERSION, build, simfile
from m2m.jsonio import read_json, sha256_file, write_json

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


# ------------------------------------------------------------------------------------ #
# Clone Hero / Rock Band customs from Chorus Encore (docs/tracks/H/ch.md)
# ------------------------------------------------------------------------------------ #

CH_TERMS = (
    "Chorus Encore (enchor.us): user-made Clone Hero / Rock Band customs, fetched with "
    "scripts/track_h/chorus.py (serial requests, packages without video). The site states no "
    "terms; its file host's robots.txt no directive. Music copyrighted: local research only "
    "(docs/tracks/H/sources.md, docs/tracks/H/ch.md)."
)
CH_MODES = ("ch-drums", "ch-guitar", "ch-bass", "ch-keys", "ch-vocals")
# The pipeline's stem for each part (m2m.stages.STEM_NAMES): keys are the piano stem.
CH_PART_STEM = {
    "drums": "drums",
    "guitar": "guitar",
    "bass": "bass",
    "keys": "piano",
    "vocals": "vocals",
}
CH_LEFT_OUT = ("crowd",)  # crowd noise: the game's ambience, not the music
CH_MEASURE_S = 120  # lags are measured over this much of the song, centred as the excerpt


def ch_stem_groups(names: list[str], charted: set[str]) -> dict[str, list[str]]:
    """Package audio files by the pipeline's stem they belong to. `drums_*` are drums,
    `vocals_*` vocals, `keys` piano. `rhythm` is the bass audio when the package has no `bass`
    file and no rhythm part is charted (Frets on Fire's naming, which Rock Band conversions
    keep); otherwise it is other, with `song` (the backing). Crowd is left out."""
    stems = {n: Path(n).stem.lower() for n in names}
    has_bass = any(s == "bass" for s in stems.values())
    out: dict[str, list[str]] = {}
    for name, s in sorted(stems.items()):
        base = s.split("_")[0]
        if base in CH_LEFT_OUT:
            continue
        if base == "rhythm":
            group = "bass" if not has_bass and "rhythm" not in charted else "other"
        elif base == "song":
            group = "other"
        elif base == "keys":
            group = "piano"
        else:
            group = base  # drums, bass, guitar, vocals
        out.setdefault(group, []).append(name)
    return out


def ch_songs(raw: Path) -> list[dict]:
    return read_json(raw / "manifest.json")["songs"]


def _ch_load(raw: Path, song: dict, extract: Path, cache: Path) -> dict:
    """One package: its charts (CH_MODES), stem groups and decoded files (stage 0)."""
    from m2m.human import clonehero

    meta, files = clonehero.read_sng((raw / song["file"]).read_bytes())
    charts, audio = clonehero.read_folder(files, ini=meta)
    charted = {c.instrument for c in charts}
    charts = [c for c in charts if c.mode in CH_MODES]
    groups = ch_stem_groups(audio, charted)
    out_dir = extract / song["md5"]
    out_dir.mkdir(parents=True, exist_ok=True)
    decoded = {}
    for name in sorted(audio):
        path = out_dir / name  # names are plain (read_sng refuses paths)
        if not path.exists() or path.stat().st_size != len(files[name]):
            path.write_bytes(files[name])
        pcm, sr, m = build.decode(path, cache)
        decoded[name] = {"pcm": pcm, "sr": sr, "meta": m}
    return {"meta": meta, "charts": charts, "groups": groups, "decoded": decoded, "audio": audio}


def _onset_charts(charts: list) -> list:
    """The charts without slides (no onsets)."""
    from dataclasses import replace

    return [replace(c, notes=[n for n in c.notes if ("slide", "1") not in n.attrs]) for c in charts]


def _ch_mix(loaded: dict) -> tuple:
    rates = {n: d["sr"] for n, d in loaded["decoded"].items()}
    if len(set(rates.values())) != 1:
        raise ValueError(f"stems at different rates: {rates}")
    sr = next(iter(rates.values()))
    parts = {
        g: [loaded["decoded"][n]["pcm"] for n in names] for g, names in loaded["groups"].items()
    }
    mix, stems, gain = build.mix_parts(parts)
    return mix, stems, gain, sr


def ch_measure(raw: Path, song: dict, extract: Path, cache: Path) -> dict:
    """A song's lags (ms; positive: the human notes are late): every chart's onsets against
    the mix, and each part's against its own stem. Diagnostics and the convention's inputs."""
    loaded = _ch_load(raw, song, extract, cache)
    mix, stems, gain, sr = _ch_mix(loaded)
    charts = _onset_charts(loaded["charts"])
    lengths = {n: int(d["pcm"].shape[0]) for n, d in loaded["decoded"].items()}
    channels = {n: int(d["pcm"].shape[1]) for n, d in loaded["decoded"].items()}
    groups = loaded["groups"]
    rows = [summary_row(c) for c in loaded["charts"]]
    del loaded  # the decoded files: the mix and the part stems are all that is needed now
    a, n = build.excerpt_window(charts, sr, mix.shape[0], Fraction(0), CH_MEASURE_S)
    span = (a, a + n)
    out = {
        "md5": song["md5"],
        "sample_rate": sr,
        "channels": channels,
        "stem_files": groups,
        "stem_num_samples": lengths,
        "stem_length_spread_ms": (max(lengths.values()) - min(lengths.values())) * 1000 / sr,
        "mix_gain": gain,
        "measure_span": list(span),
        "lag_ms": {"song": build.song_offset_ms(mix, sr, charts, span)},
        "charts": rows,
    }
    for part, stem in CH_PART_STEM.items():
        cs = [c for c in charts if c.instrument == part]
        if cs and stem in stems:
            out["lag_ms"][part] = build.song_offset_ms(stems[stem], sr, cs, span)
    return out


def summary_row(c) -> dict:
    from m2m.human import summary

    row = summary(c)
    attrs: dict[str, int] = {}
    for n in c.notes:
        for k, _ in n.attrs:
            attrs[k] = attrs.get(k, 0) + 1
    row["attrs"] = attrs
    return row


def build_ch(raw: Path, out: Path, cache: Path, log=print) -> dict:
    """The Clone Hero set (tier_h_ch): per song a 60 s excerpt of the stems' mix, the true
    stems beside it, every part and difficulty in `human.json`. Two passes, one song in
    memory at a time: measure every song's lags (cached under cache/ch_measure), then write
    the items with the convention measured on the train songs."""
    dataset = "tier_h_ch@0.1.0"
    songs = ch_songs(raw)
    extract = cache.parent / "ch_extract"
    mcache = cache.parent / "ch_measure"
    mcache.mkdir(parents=True, exist_ok=True)
    measured = {}
    for s in songs:
        path = mcache / f"{s['md5']}.json"
        key = {"builder": build.BUILDER_VERSION, "reader": READER_VERSION, "sha256": s["sha256"]}
        m = read_json(path) if path.exists() else None
        if m is None or m.get("key") != key:
            m = {**ch_measure(raw, s, extract, cache), "key": key}
            write_json(path, m)
        measured[s["md5"]] = m
        lag = {k: (round(v, 1) if v is not None else None) for k, v in m["lag_ms"].items()}
        log(
            f"{s['artist'][:20]:20s} {s['title'][:24]:24s} {build.split_of('ch', s['md5']):7s} {lag}"
        )
    train = [s["md5"] for s in songs if build.split_of("ch", s["md5"]) == "train"]
    conv = {
        "song": build.convention([measured[k]["lag_ms"].get("song") for k in train]),
        **{
            part: build.convention([measured[k]["lag_ms"].get(part) for k in train])
            for part in CH_PART_STEM
        },
    }
    log(f"convention (applied: song): {conv['song']}")
    for part in CH_PART_STEM:
        log(f"  {part}: {conv[part]}")
    applied = conv["song"]["offset_ms"]
    cases = {}
    for s in songs:
        loaded = _ch_load(raw, s, extract, cache)
        mix, stems, gain, sr = _ch_mix(loaded)
        m = measured[s["md5"]]
        iid = build.item_id("ch", s["md5"])
        case = build.write_item(
            out / iid,
            dataset=dataset,
            source="ch",
            song_key=s["md5"],
            pcm=mix,
            sample_rate=sr,
            charts=loaded["charts"],
            offset_ms=applied,
            song_offset=m["lag_ms"].get("song"),
            terms=CH_TERMS,
            inputs={s["file"]: s["sha256"]},
            extra={
                "chorus": {
                    k: s.get(k)
                    for k in (
                        "md5",
                        "chart_id",
                        "url",
                        "artist",
                        "title",
                        "album",
                        "genre",
                        "genre_group",
                        "year",
                        "charter",
                        "drum_type",
                        "drums_reviewed",
                    )
                },
                "song_ini": {
                    k: v
                    for k, v in loaded["meta"].items()
                    if k in ("delay", "pro_drums", "five_lane_drums", "sustain_cutoff_threshold")
                },
                "modes": list(CH_MODES),
                "stems": {g: sorted(names) for g, names in loaded["groups"].items()},
                "stems_left_out": sorted(
                    n for n in loaded["audio"] if Path(n).stem.lower().split("_")[0] in CH_LEFT_OUT
                ),
                "stem_num_samples": m["stem_num_samples"],
                "stem_length_spread_ms": m["stem_length_spread_ms"],
                "mix_gain": gain,
                "part_measured_lag_ms": {k: v for k, v in m["lag_ms"].items() if k != "song"},
                "decode": {n: d["meta"]["audio"]["source"] for n, d in loaded["decoded"].items()},
            },
        )
        start, n = case["excerpt"]["start_sample"], case["excerpt"]["num_samples"]
        (out / iid / "stems").mkdir(exist_ok=True)
        for name, pcm in sorted(stems.items()):
            audio_io.write_flac16(out / iid / "stems" / f"{name}.flac", pcm[start : start + n], sr)
        cases[iid] = case
    ch_excerpt_lags(out, log)
    build.write_index(
        out,
        dataset,
        cases,
        {
            "convention": conv["song"],
            "convention_per_part": {k: v for k, v in conv.items() if k != "song"},
            "source": "Chorus Encore",
            "builder_version": build.BUILDER_VERSION,
        },
    )
    return conv


def ch_excerpt_lags(out: Path, log=print) -> dict:
    """Per item, with the convention applied: the lag (ms; positive: the human notes are late)
    of the drum chart's onsets against `stems/drums.flac`, and of every chart's against
    `audio.flac`, over the excerpt itself. The chart's own sync where the item is scored, a
    diagnostic (never applied), written into case.json as `excerpt_measured_lag_ms`."""
    from m2m import lattice, metrics, stage6

    def lag(path: Path, samples: set) -> float | None:
        pcm, sr = audio_io.read_pcm16(path)
        a = audio_io.CanonicalAudio(Path("-"), pcm, sr)
        env = stage6.onset_envelope(a, dict(lattice.DEFAULTS))
        s = np.array(sorted(samples), dtype=np.float64)
        return metrics.anchored_offset_ms(s, env, sr) if len(s) >= 16 else None

    lags = {}
    for item in sorted(p for p in out.iterdir() if (p / "case.json").exists()):
        human = read_json(item / "human.json")
        drums = {n[0] for c in human["charts"] if c["instrument"] == "drums" for n in c["notes"]}
        every = {n[0] for c in human["charts"] for n in c["notes"]}
        r = {"mix": lag(item / "audio.flac", every)}
        if (item / "stems" / "drums.flac").exists():
            r["drums"] = lag(item / "stems" / "drums.flac", drums)
        case = read_json(item / "case.json")
        case["excerpt_measured_lag_ms"] = r
        write_json(item / "case.json", case)
        lags[item.name] = r
        log(f"{item.name} excerpt lag {r}")
    return lags
