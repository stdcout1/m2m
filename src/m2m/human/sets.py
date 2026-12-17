"""Builders of the Tier H sets, one per source (`m2m.human.build` does the writing).

Each builder reads only files a human or an agent downloaded under `shared/datasets/` (see
docs/tracks/H/sources.md for each source's terms) and parses them with track H's readers.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from dataclasses import replace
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


def _sm_lead(charts: list) -> dict:
    """case.json's record of StepMania's MP3 lead (`simfile.stepmania_mp3_lead`), if the song's
    charts were moved by one; nothing for other audio."""
    lead = charts[0].meta.get("stepmania_mp3_lead") if charts else None
    return {"stepmania_mp3_lead": lead} if lead else {}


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
    conv_keys = set(build.convention_keys("sm", [s["key"] for s in songs]))
    conv = build.convention([lags[s["key"]] for s in songs if s["key"] in conv_keys])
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
            extra={
                "decode": meta["audio"]["source"],
                "modes": list(modes),
                **_sm_lead(s["charts"]),
            },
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


OSU_DATASET = "tier_h_osu@0.1.0"
# The download folders' genres, measured content-blind by scripts/track_h/osu_genres.py
# (2026-12-11): the share of sets whose mapper tags or source name the genre was 98 to 100 %
# for the folder's genre, and at most 48 % for any other.
OSU_GENRES = {
    "5afa1ca5": "electronic",
    "496274c1": "pop",
    "ef2f1dac": "rock",
    "c85b0510": "hip hop",
    "0cccb0b8": "fresh (H13)",
}
OSU_MIN_AUDIO_S = 90.0
OSU_MIN_CHARTS = 2


def osu_candidates(root: Path, log=print) -> list[dict]:
    """The scoring set's candidates, content-blind: one per distinct audio file (by its bytes'
    hash, so a song mapped in two sets counts once), with at least two 4K charts. Ordered per
    genre by a hash of the song key: the build takes them in this order, batch by batch."""
    rows = osu_inventory(root)
    seen: set[str] = set()
    out = []
    for r in rows:
        if "error" in r or len(r["charts"]) < OSU_MIN_CHARTS:
            continue
        raw = r["opener"](r["audio"])
        if raw is None:
            continue
        if isinstance(raw, Path):
            raw = raw.read_bytes()
        audio_sha = hashlib.sha256(raw).hexdigest()
        if audio_sha in seen:
            continue
        seen.add(audio_sha)
        set_id = r["set"].split(" ", 1)[0]
        song_key = f"osu:{r['genre']}:{set_id if set_id.isdigit() else 'x'}:{audio_sha[:12]}"
        out.append(
            {
                "genre": OSU_GENRES.get(r["genre"], r["genre"]),
                "folder": r["genre"],
                "song_key": song_key,
                "audio_sha": audio_sha,
                "audio_ext": Path(r["audio"]).suffix.lower() or ".mp3",
                "row": r,
                "order": hashlib.sha256(song_key.encode()).hexdigest(),
            }
        )
    out.sort(key=lambda c: (c["genre"], c["order"]))
    log(f"osu candidates: {dict(Counter(c['genre'] for c in out))}")
    return out


def _osu_blind(charts: list, set_hash: str) -> list:
    """The charts with their file names replaced by a hash (names carry titles)."""
    return [
        replace(c, file=hashlib.sha256(f"{set_hash}:{c.file}".encode()).hexdigest()[:12], meta={})
        for c in charts
    ]


def build_osu(
    root: Path,
    out: Path,
    cache: Path,
    per_genre: int,
    log=print,
    quota: dict[str, int] | None = None,
    exclude_audio: frozenset[str] = frozenset(),
) -> dict:
    """tier_h_osu: the first `per_genre` usable songs of each genre in hash order (a song is
    usable with at least 90 s of audio), 60 s excerpts. Items already built are kept as they
    are, so a larger `per_genre` adds a batch. `quota` gives a search folder its own count (a
    fresh download, H13); `exclude_audio` leaves out songs by their audio's sha256 (the same
    song in another set). The convention (the human onsets' lag against our envelope) is
    measured on the train songs over the excerpts. Logs counts only."""
    cands = osu_candidates(root, log)
    tmp = cache / "osu_audio"
    tmp.mkdir(parents=True, exist_ok=True)
    chosen: dict[str, list] = {}
    for c in cands:
        got = chosen.setdefault(c["genre"], [])
        if len(got) >= (quota or {}).get(c["folder"], per_genre):
            continue
        if c["audio_sha"] in exclude_audio:
            c["skip"] = "same song in another set"
            continue
        src = tmp / f"{c['audio_sha'][:16]}{c['audio_ext']}"
        if not src.exists():
            raw = c["row"]["opener"](c["row"]["audio"])
            src.write_bytes(raw.read_bytes() if isinstance(raw, Path) else raw)
        try:
            pcm, sr, _meta = build.decode(src, cache / "decoded")
        except Exception:  # noqa: BLE001 - an undecodable file is skipped, counted
            c["skip"] = "decode"
            continue
        if pcm.shape[0] < OSU_MIN_AUDIO_S * sr:
            c["skip"] = "short"
            continue
        charts = _osu_blind(c["row"]["charts"], c["audio_sha"])
        start, n = build.excerpt_window(charts, sr, pcm.shape[0], Fraction(0))
        c.update(sr=sr, charts=charts, src=src)
        c["lag"] = build.song_offset_ms(pcm, sr, charts, span=(start, start + n))
        del pcm  # one song's audio in memory at a time: it is decoded again (cached) to write
        got.append(c)
    skips = Counter(c.get("skip") for c in cands if c.get("skip"))
    log(f"osu chosen: { {g: len(v) for g, v in chosen.items()} }, skipped: {dict(skips)}")
    every = [c for v in chosen.values() for c in v]
    conv_keys = set(build.convention_keys("osu", [c["song_key"] for c in every]))
    conv = build.convention([c["lag"] for c in every if c["song_key"] in conv_keys])
    log(f"convention measured: {conv}")
    # The convention is frozen at the first build: a later batch must not move the excerpts
    # (and so the audio our pipeline has already separated) of the items built before it.
    old = read_json(out / "index.json") if (out / "index.json").exists() else None
    if old and old.get("dataset") == OSU_DATASET:
        conv = {**old["convention"], "remeasured": conv}
        log(f"convention kept from the first build: {conv['offset_ms']}")
    per_genre_lag = {
        g: build.convention([c["lag"] for c in v if c["song_key"] in conv_keys])
        for g, v in chosen.items()
    }
    cases = {}
    known = _known_pcm(out, old) if old else {}
    new: list[str] = []
    for c in every:
        iid = build.item_id("osu", c["song_key"])
        if (out / iid / "case.json").exists() and (out / iid / "human.json").exists():
            cases[iid] = read_json(out / iid / "case.json")
            continue
        new.append(iid)
        pcm, _sr, _meta = build.decode(c["src"], cache / "decoded")
        cases[iid] = build.write_item(
            out / iid,
            dataset=OSU_DATASET,
            source="osu",
            song_key=c["song_key"],
            pcm=pcm,
            sample_rate=c["sr"],
            charts=c["charts"],
            offset_ms=conv["offset_ms"],
            song_offset=c["lag"],
            terms=OSU_TERMS,
            inputs={"audio": c["audio_sha"]},
            extra={"genre": c["genre"], "folder": c["folder"], "modes": ["mania-4k"]},
        )
        del pcm
        if _drop_duplicate(out, iid, cases[iid], known, log):
            del cases[iid]
            new.remove(iid)
    additions = old.get("additions", []) if old else []
    if old and new:
        additions = [
            *additions,
            {
                "source": f"osu! search folders {sorted(quota or {})}, the human's download",
                "items": len(new),
                "split": dict(Counter(cases[i]["split"] for i in new)),
                "rule": "the first usable songs of each folder in hash order of their keys, "
                "up to its quota",
                "builder_version": build.BUILDER_VERSION,
            },
        ]
    build.write_index(
        out,
        OSU_DATASET,
        cases,
        {
            **({"split": split_meta(), "additions": additions} if old else {}),
            "convention": conv,
            "convention_per_genre": per_genre_lag,
            "source": "osu! ranked mania 4K, the human's download (osu-collect 0.6.1)",
            "builder_version": build.BUILDER_VERSION,
            "per_genre": per_genre,
            **({"quota": quota} if quota else {}),
            "genres": {iid: v["genre"] for iid, v in cases.items()},
        },
    )
    return conv


# ------------------------------------------------------------------------------------ #
# BMS: keysounded charts rendered by our own code (m2m.human.render), so note times are exact
# ------------------------------------------------------------------------------------ #

BMS_DATASET = "tier_h_bms@0.1.0"
BMS_EXTS = (".bms", ".bme", ".bml", ".pms")
# A chart enters human.json only if this share of its notes sit on the sample where a keysound
# of the render starts (any keysound: easier charts often swap a note's keysound for another
# that starts at the same time). The render is one chart's sounds; charts retimed against it
# (gimmick charts' tempo tricks, a shifted intro) would not be exact there.
BMS_INCLUDE_MIN = 0.95
BMS_TERMS_SERENITY = (
    SERENITY_TERMS + " BMS/PMS charts rendered from their own keysounds by m2m.human.render."
)
BMS_TERMS_BEMUSE = (
    "Bemuse's music repository (github.com/bemusic/music, branch gh-pages, commit {commit}): "
    '"Each song is copyrighted by respective author." No licence and no access terms; local '
    "research only, the audio stays in shared/. Keysounds are Bemuse's Ogg Vorbis re-encodes "
    "(assets/ogg.*.bemuse), rendered by m2m.human.render. docs/tracks/H/sources.md."
)


def git_head(repo: Path) -> str | None:
    """The commit a clone has checked out, read from its .git files (git is not run there)."""
    g = repo / ".git"
    try:
        head = (g / "HEAD").read_text().strip()
    except OSError:
        return None
    if not head.startswith("ref:"):
        return head
    ref = head[4:].strip()
    if (g / ref).is_file():
        return (g / ref).read_text().strip()
    packed = g / "packed-refs"
    if packed.is_file():
        for line in packed.read_text().splitlines():
            parts = line.split()
            if len(parts) == 2 and parts[1] == ref:
                return parts[0]
    return None


def bms_songs(serenity_raw: Path | None, bemuse_raw: Path | None) -> list[dict]:
    """Song folders: OutFox Serenity's `*/... (BMS)` folders, then Bemuse's song folders."""
    songs = []
    if serenity_raw is not None:
        for d in sorted(serenity_raw.glob("*/*(BMS)")):
            songs.append({"key": f"serenity/{d.name}", "dir": d, "origin": "serenity"})
    if bemuse_raw is not None:
        for d in sorted(p for p in bemuse_raw.iterdir() if p.is_dir() and p.name != ".git"):
            if any(f.suffix.lower() in BMS_EXTS for f in d.iterdir()):
                songs.append({"key": f"bemuse/{d.name}", "dir": d, "origin": "bemuse"})
    return songs


def _sound_keys(s) -> Counter:
    from m2m.human import render

    return Counter((x.time, render.name_key(s.wavs.get(x.wav))) for x in s.bgm + s.played)


def _short_text(path: Path, n: int = 800) -> str | None:
    if not path.is_file():
        return None
    return path.read_bytes()[: 4 * n].decode("utf-8", errors="replace")[:n]


def bms_song(d: Path, origin: str, cache: Path, workers: int = 6) -> dict:
    """Read every chart of one song, render the reference chart, check every chart against it."""
    from m2m.human import bms, render
    from m2m.human.bemusepack import BemusePack

    files = sorted(f for f in d.iterdir() if f.is_file() and f.suffix.lower() in BMS_EXTS)
    parsed, skipped = [], []
    for f in files:
        s = bms.read(f)
        if s.chart.notes:
            parsed.append((f, s))
        else:
            skipped.append({"file": f.name, "reason": "no notes (BGM only or a template)"})
    if not parsed:
        return {"skipped": skipped, "parsed": []}
    keys = [_sound_keys(s) for _, s in parsed]

    def overlap(i: int) -> int:
        return sum(sum((keys[i] & keys[j]).values()) for j in range(len(keys)) if j != i)

    # The reference: the chart whose sounds agree most with the song's other charts (a medoid).
    ref = max(range(len(parsed)), key=lambda i: (overlap(i), sum(keys[i].values()), -i))
    src = (
        render.PackKeysounds(BemusePack(d / "assets"))
        if origin == "bemuse"
        else render.FolderKeysounds(d)
    )
    r = render.render(parsed[ref][1], src, cache, workers=workers)
    sr = r.sample_rate
    at = Counter((ev.sample, render.name_key(ev.written)) for ev in r.events)
    sounding = Counter(ev.sample for ev in r.events if ev.keysound in r.keysounds)
    names_at: dict[str, list[int]] = {}
    for ev in r.events:
        names_at.setdefault(render.name_key(ev.written), []).append(ev.sample)
    tol = round(sr / 1000)
    rows = []
    for i, (f, s) in enumerate(parsed):
        c = s.chart
        exact = near = onset = 0
        for n in c.notes:
            k = (round(n.time * sr), render.name_key(n.sound))
            onset += bool(sounding.get(k[0]))
            if at.get(k):
                exact += 1
                near += 1
            elif any(abs(x - k[0]) <= tol for x in names_at.get(k[1], [])):
                near += 1
        sk = Counter({(round(t * sr), nk): v for (t, nk), v in keys[i].items()})
        rows.append(
            {
                "file": f.name,
                "mode": c.mode,
                "difficulty": c.difficulty,
                "level": c.level,
                "notes": len(c.notes),
                "holds": sum(n.kind == "hold" for n in c.notes),
                "notes_on_render_onset": onset / len(c.notes),
                "played_in_render": exact / len(c.notes),
                "played_within_1ms": near / len(c.notes),
                "sounds_in_render": sum((sk & Counter(at)).values()) / max(1, sum(sk.values())),
                "reference": i == ref,
                "included": onset / len(c.notes) >= BMS_INCLUDE_MIN,
                "warnings": c.warnings[:10],
            }
        )
    return {"parsed": parsed, "rows": rows, "skipped": skipped, "render": r, "reference": ref}


def attack_lag_ms(r, charts: list) -> float | None:
    """`build.song_offset_ms` with each note's attack (its render event's) in place of its
    start: the lag of the audible onsets against the same envelope. A diagnostic."""
    import numpy as np

    from m2m import audio as audio_io
    from m2m import lattice, metrics, stage6

    sr = r.sample_rate
    first: dict[int, int] = {}
    for ev in r.events:
        if ev.attack is not None:
            first[ev.sample] = min(first.get(ev.sample, ev.attack), ev.attack)
    s = sorted({first[k] for c in charts for n in c.notes if (k := round(n.time * sr)) in first})
    v = np.array(s, dtype=np.float64)
    v = v[(v >= 0) & (v < r.pcm.shape[0])]
    if len(v) < 16:
        return None
    env = stage6.onset_envelope(
        audio_io.CanonicalAudio(Path("-"), r.pcm, sr), dict(lattice.DEFAULTS)
    )
    return metrics.anchored_offset_ms(v, env, sr, max_lag_ms=build.OFFSET_MAX_LAG_MS)


def _unique_ids(charts: list) -> list:
    """Charts whose ids collide (one mode and difficulty name) get ' #2', ' #3' ... after the
    name, in file order; the first keeps it. `closeness.tier_by_name` still reads the name."""
    seen: Counter = Counter()
    out = []
    for c in charts:
        seen[c.id] += 1
        out.append(c if seen[c.id] == 1 else replace(c, difficulty=f"{c.difficulty} #{seen[c.id]}"))
    return out


def truth_render(r, charts: list, start: int, n: int, ref_file: str) -> dict:
    """Every sounding event of the excerpt, and per chart the event each note starts: the event
    of the note's own keysound at its sample, else (the chart swapped the keysound) the
    sounding event at that sample with the earliest attack; `same_keysound` says which."""
    from m2m.human import render

    sr = r.sample_rate
    evs = [ev for ev in r.events if start <= ev.sample < start + n]
    # A keysound file that exists but cannot be decoded is silent, as a missing one: the render
    # keeps its name on the event but has no Keysound for it.
    names = sorted({ev.keysound for ev in evs if ev.keysound in r.keysounds})
    kidx = {k: i for i, k in enumerate(names)}
    by_key: dict[tuple, list[int]] = {}
    first_at: dict[int, int] = {}  # sample -> the sounding event with the earliest attack
    for i, ev in enumerate(evs):
        by_key.setdefault((ev.sample, render.name_key(ev.written)), []).append(i)
        if ev.keysound in r.keysounds:
            j = first_at.get(ev.sample)
            a = ev.attack if ev.attack is not None else ev.end
            if j is None or a < (evs[j].attack if evs[j].attack is not None else evs[j].end):
                first_at[ev.sample] = i
    out_charts = []
    for c in charts:
        used: Counter = Counter()
        notes = []
        for x in c.notes:
            s = round(x.time * sr)
            if not 0 <= s - start < n:
                continue
            k = (s, render.name_key(x.sound))
            cand = by_key.get(k, [])
            j = cand[used[k]] if used[k] < len(cand) else None
            used[k] += 1
            same = j is not None
            if j is None:
                j = first_at.get(s)
            notes.append([s - start, x.lane, j, same])
        out_charts.append(
            {
                "id": c.id,
                "file": c.file,
                "note_fields": ["sample", "lane", "event", "same_keysound"],
                "notes": notes,
            }
        )
    ks = []
    for k in names:
        m = r.keysounds[k]
        ks.append(
            {
                "name": k,
                "sha256": m.sha256,
                "rate": m.rate,
                "channels": m.channels,
                "length": m.length,
                "attack": m.attack,
                "peak_dbfs": round(m.peak_db, 2) if m.peak_db > -1e9 else None,
                "resampled_from": m.resampled_from,
            }
        )
    return {
        "format": "m2m-bms-render/0.1",
        "sample_rate": sr,
        "num_samples": int(n),
        "excerpt_start_sample": int(start),
        "reference_chart": ref_file,
        "rules": r.rules(),
        "event_fields": [
            "sample",
            "attack_sample",
            "keysound",
            "kind",
            "channel",
            "wav",
            "end_sample",
            "cut",
        ],
        "events": [
            [
                ev.sample - start,
                None if ev.attack is None else ev.attack - start,
                kidx.get(ev.keysound),
                ev.kind,
                ev.channel,
                ev.wav,
                ev.end - start,
                ev.cut,
            ]
            for ev in evs
        ],
        "keysounds": ks,
        "charts": out_charts,
    }


def _bms_item(
    song: dict, res: dict, out: Path, commit: str | None, log=print
) -> tuple[str, dict, float | None] | None:
    """One BMS item from a rendered song (`bms_song`): human.json, the excerpt, truth_render.json
    and case.json. None when no chart is usable. Returns (item id, case, measured lag)."""
    from m2m import audio as audio_io
    from m2m.jsonio import sha256_json, write_json

    key, d = song["key"], song["dir"]
    if not res["parsed"]:
        log(f"{key[:48]:48s} skipped: no chart with notes")
        return None
    r, rows = res["render"], res["rows"]
    charts = _unique_ids(
        [s.chart for (f, s), row in zip(res["parsed"], rows, strict=True) if row["included"]]
    )
    if not charts:
        log(f"{key[:48]:48s} skipped: no chart sounds in the render")
        return None
    lag = build.song_offset_ms(r.pcm, r.sample_rate, charts)
    lag_attack = attack_lag_ms(r, charts)
    ref_file = res["parsed"][res["reference"]][0].name
    inputs = {f.name: sha256_file(f) for f, _ in res["parsed"]}
    inputs.update({x["file"]: sha256_file(d / x["file"]) for x in res["skipped"]})
    inputs["keysounds (sha256 of name -> sha256)"] = sha256_json(
        {k: v.sha256 for k, v in sorted(r.keysounds.items())}
    )
    if song["origin"] == "bemuse":
        inputs["assets/metadata.json"] = sha256_file(d / "assets" / "metadata.json")
        terms = BMS_TERMS_BEMUSE.format(commit=commit)
        notes_text = {"readme": _short_text(d / "README.md")}
    elif song["origin"] == "serenity":
        terms = BMS_TERMS_SERENITY
        notes_text = {"credits": _short_text(d / "credits.txt")}
    else:
        terms = song["terms"]
        notes_text = {"event": song.get("event"), "team": song.get("team")}
    iid = build.item_id("bms", key)
    case = build.write_item(
        out / iid,
        dataset=BMS_DATASET,
        source="bms",
        song_key=key,
        pcm=r.pcm,
        sample_rate=r.sample_rate,
        charts=charts,
        offset_ms=0.0,
        song_offset=lag,
        terms=terms,
        inputs=inputs,
        extra={
            "origin": song["origin"],
            "folder": d.name,
            "bemuse_commit": commit if song["origin"] == "bemuse" else None,
            "song_measured_lag_attack_ms": lag_attack,
            "convention_note": "a render is exact: offset 0 by construction; "
            "song_measured_lag_ms is a check, never applied",
            "render": {
                **r.rules(),
                "reference_chart": ref_file,
                "gain": r.gain,
                "num_samples": int(r.pcm.shape[0]),
                "stats": r.stats,
            },
            "charts_checked": rows,
            "include_min": BMS_INCLUDE_MIN,
            "skipped_files": res["skipped"],
            **notes_text,
        },
    )
    ex = case["excerpt"]
    truth = truth_render(r, charts, ex["start_sample"], ex["num_samples"], ref_file)
    truth["pcm_sha256"] = audio_io.pcm_sha256(
        r.pcm[ex["start_sample"] : ex["start_sample"] + ex["num_samples"]]
    )
    write_json(out / iid / "truth_render.json", truth)
    excl = [x["file"] for x in rows if not x["included"]]
    log(
        f"{key[:48]:48s} {case['split']:7s} {len(charts):2d} charts"
        f" (-{len(excl)}) sr {r.sample_rate} lag {lag if lag is None else round(lag, 2)}"
        f" attack-lag {lag_attack if lag_attack is None else round(lag_attack, 2)}"
        f" missing {r.stats['names_missing']} resampled {r.stats['keysounds_resampled']}"
    )
    return iid, case, lag


def build_bms(
    serenity_raw: Path | None,
    bemuse_raw: Path | None,
    out: Path,
    cache: Path,
    log=print,
    workers: int = 6,
) -> dict:
    commit = git_head(bemuse_raw) if bemuse_raw is not None else None
    cases, lags = {}, {}
    for song in bms_songs(serenity_raw, bemuse_raw):
        res = bms_song(song["dir"], song["origin"], cache, workers=workers)
        got = _bms_item(song, res, out, commit, log)
        if got is None:
            continue
        iid, case, lag = got
        cases[iid] = case
        lags[song["key"]] = lag
    conv_keys = set(build.convention_keys("bms", list(lags)))
    measured = build.convention([v for k, v in lags.items() if k in conv_keys])
    build.write_index(
        out,
        BMS_DATASET,
        cases,
        {
            "convention": {"offset_ms": 0.0, "applied": "none: renders are exact"},
            "measured_lag_train": measured,
            "source": "OutFox Serenity v3.0s3 (BMS) and Bemuse's music repository",
            "bemuse_commit": commit,
            "builder_version": build.BUILDER_VERSION,
        },
    )
    return measured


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


def _ch_write(
    raw: Path, s: dict, out: Path, cache: Path, extract: Path, dataset: str, applied: float, m: dict
) -> dict:
    """One Clone Hero item: the stems' mix excerpt, its stems and human.json, with the
    convention `applied`; `m` is the song's measurement (`ch_measure`)."""
    loaded = _ch_load(raw, s, extract, cache)
    mix, stems, gain, sr = _ch_mix(loaded)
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
    return case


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
    train = build.convention_keys("ch", [s["md5"] for s in songs])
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
        m = measured[s["md5"]]
        case = _ch_write(raw, s, out, cache, extract, dataset, applied, m)
        cases[build.item_id("ch", s["md5"])] = case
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


def ch_rewrite_human(raw: Path, out: Path, log=print) -> dict:
    """Rewrite tier_h_ch's human.json with the current reader, at each item's excerpt and the
    convention it was built with; the audio and stems are not touched (2026-12-11: MIDI
    note-offs paired per track, docs/tracks/H/instrument.md). Every chart must keep its id and
    its onsets; counts of changed holds and releases are returned (no note is printed)."""
    from m2m.human import clonehero

    songs = {s["md5"]: s for s in ch_songs(raw)}
    stats = Counter()
    for item in read_json(out / "index.json")["items"]:
        case = read_json(out / item["case"] / "case.json")
        s = songs[case["song"]]
        meta, files = clonehero.read_sng((raw / s["file"]).read_bytes())
        charts, _audio = clonehero.read_folder(files, ini=meta)
        charts = [c for c in charts if c.mode in CH_MODES]
        ex = case["excerpt"]
        sr, start, n = ex["sample_rate"], ex["start_sample"], ex["num_samples"]
        offset_s = Fraction(case["convention_offset_ms"]).limit_denominator(10**6) / 1000
        path = out / item["human"]
        old = read_json(path)
        new_charts = [build.chart_json(c, sr, offset_s, start, n) for c in charts]
        before = {c["id"]: c for c in old["charts"]}
        for c in new_charts:
            o = before.get(c["id"])
            if o is None or [x[0] for x in o["notes"]] != [x[0] for x in c["notes"]]:
                raise ValueError(f"{item['id']}: chart {c['id']} lost or moved an onset")
            for a, b in zip(o["notes"], c["notes"], strict=True):
                stats["notes"] += 1
                if (a[3] is None) != (b[3] is None):
                    stats[f"hold_flip:{c['instrument']}"] += 1
                elif a[3] != b[3]:
                    stats[f"end_moved:{c['instrument']}"] += 1
                ra = (a[6] or {}).get("release_sample")
                rb = (b[6] or {}).get("release_sample")
                if ra != rb:
                    stats[f"release_changed:{c['instrument']}"] += 1
        if len(new_charts) != len(old["charts"]):
            raise ValueError(f"{item['id']}: chart count changed")
        doc = {**old, "charts": new_charts, "reader_fix": "MIDI note-offs paired per track"}
        tmp = path.with_suffix(".json.tmp")
        write_json(tmp, doc)
        tmp.replace(path)
        stats["items"] += 1
    log(dict(stats))
    return dict(stats)


def ch_excerpt_lags(out: Path, log=print, items: set[str] | None = None) -> dict:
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
        if items is not None and item.name not in items:
            continue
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


# ------------------------------------------------------------------------------------ #
# split version 2 and fresh held-out songs (H12; build.split_of)
# ------------------------------------------------------------------------------------ #


def split_meta() -> dict:
    """A set index's `split`: the registry's version."""
    return {"version": build.splits()["version"], "registry": "src/m2m/human/splits.json"}


def resplit(out: Path, log=print) -> Counter:
    """Rewrite every item's split (case.json and index.json) by `build.split_of`; nothing else
    changes. Returns the moves, as "old -> new" counts."""
    index = read_json(out / "index.json")
    moved: Counter = Counter()
    for it in index["items"]:
        path = out / it["case"] / "case.json"
        case = read_json(path)
        new = build.split_of(case["source"], case["song"])
        if case["split"] != new:
            moved[f"{case['split']} -> {new}"] += 1
            case["split"] = new
            write_json(path, case)
        it["split"] = new
    index["split"] = split_meta()
    write_json(out / "index.json", index)
    log(f"{out.name}: {len(index['items'])} items, moved {dict(moved)}")
    return moved


POOL_USE = {
    "A": (
        "track O's confirmatory run on the beat level (tempo only); then track C's confirmatory "
        "run on easy and normal's fill (split_pool_fill, C32), under the rule fixed in "
        "docs/DECISIONS.md before it"
    ),
    "B": "the next decision about the charts; nobody uses it before then",
}


def write_registry(reg: dict) -> None:
    """splits.json as it is kept (indent 1, keys in their order, a final newline)."""
    build.SPLITS.write_text(json.dumps(reg, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    build.splits.cache_clear()


def start_split_v3(roots: list[Path], decided: str) -> dict:
    """Split version 3 (track F): the registry keeps `train`, lists every song held out now as
    `seen_once` (the fresh songs of H12/H13, looked at once in H14) and gains empty pools."""
    reg = dict(build.splits())
    if reg["version"] >= 3:
        raise SystemExit("the registry is at version 3 already")
    seen: dict[str, list[str]] = {}
    for out in roots:
        for it in read_json(out / "index.json")["items"]:
            if it["split"] == "heldout":
                seen.setdefault(read_json(out / it["case"] / "case.json")["source"], []).append(
                    it["id"]
                )
    reg.update(
        version=3,
        decided=f"{reg['decided']}; {decided}",
        seen_once={k: sorted(v) for k, v in sorted(seen.items())},
        pools={name: {} for name in POOL_USE},
        pool_rule=(
            "the songs of each set built after version 3 began, in hash order of their item "
            "ids: the first half (rounded up) pool A, the rest pool B (m2m.human.sets."
            "assign_pools); pools are fixed once made"
        ),
        pool_use=POOL_USE,
    )
    write_registry(reg)
    return reg


def assign_pools(out: Path, log=print) -> dict[str, list[str]]:
    """Split version 3: the set's held-out songs that are neither `seen_once` nor pooled, in
    hash order of their item ids, the first half (rounded up) pool A and the rest pool B. The
    registry gets them first, then each item's case.json and index.json its pool. A set is
    pooled once: new songs in a set already pooled are refused."""
    index = read_json(out / "index.json")
    reg = build.splits()
    if reg.get("version", 0) < 3:
        raise SystemExit("split version 3 has not begun (build_sets.py split-v3)")
    cases = {it["id"]: read_json(out / it["case"] / "case.json") for it in index["items"]}
    sources = {c["source"] for c in cases.values()}
    if len(sources) != 1:
        raise SystemExit(f"{out.name}: one source expected, got {sorted(sources)}")
    source = sources.pop()
    seen = set(reg["seen_once"].get(source, ()))
    pooled = {i for by_source in reg["pools"].values() for i in by_source.get(source, ())}
    new = sorted(
        iid
        for iid, c in cases.items()
        if c["split"] == "heldout" and iid not in seen and iid not in pooled
    )
    if new and pooled:
        raise SystemExit(f"{out.name}: pools are fixed once made; {len(new)} new songs refused")
    if new:
        half = (len(new) + 1) // 2
        reg = {**reg, "pools": {k: dict(v) for k, v in reg["pools"].items()}}
        reg["pools"]["A"][source] = new[:half]
        reg["pools"]["B"][source] = new[half:]
        reg["pools"] = {k: dict(sorted(v.items())) for k, v in reg["pools"].items()}
        write_registry(reg)
    for iid, case in cases.items():
        pool = build.pool_of(source, case["song"])
        if case.get("pool") != pool:
            if pool is None:
                case.pop("pool")
            else:
                case["pool"] = pool
            write_json(out / iid / "case.json", case)
        for it in index["items"]:
            if it["id"] == iid:
                if pool is None:
                    it.pop("pool", None)
                else:
                    it["pool"] = pool
    index["split"] = split_meta()
    write_json(out / "index.json", index)
    got = {
        name: [i for i in index["items"] if i.get("pool") == name and i["split"] == "heldout"]
        for name in POOL_USE
    }
    log(f"{out.name}: pool A {len(got['A'])}, pool B {len(got['B'])}")
    return {name: [i["id"] for i in v] for name, v in got.items()}


def _known_pcm(out: Path, index: dict) -> dict[str, str]:
    """Every item's full-song PCM hash: a new song with the same audio is a duplicate."""
    return {
        read_json(out / it["case"] / "case.json")["source_pcm_sha256"]: it["id"]
        for it in index["items"]
    }


def _add_to_index(out: Path, index: dict, new: dict[str, dict], addition: dict) -> None:
    """index.json with the items already there and `new` (each item's case.json from disk), the
    set's metadata kept, and `addition` appended to its `additions`."""
    cases = {it["id"]: read_json(out / it["case"] / "case.json") for it in index["items"]}
    cases.update(new)
    meta = {k: v for k, v in index.items() if k not in ("dataset", "tier", "items")}
    meta["additions"] = [*meta.get("additions", []), addition]
    meta["split"] = split_meta()
    build.write_index(out, index["dataset"], cases, meta)


def _drop_duplicate(out: Path, iid: str, case: dict, known: dict[str, str], log) -> bool:
    dup = known.get(case["source_pcm_sha256"])
    if dup is None:
        return False
    import shutil

    shutil.rmtree(out / iid)
    log(f"{iid}: same audio as {dup}; dropped")
    return True


def add_ch(raw: Path, out: Path, cache: Path, log=print) -> dict:
    """Add the songs of a new Chorus Encore download (`raw`, with its manifest.json) to tier_h_ch
    with the set's frozen convention. Songs already in the set, or with the same audio as one,
    are left out. Their split is `build.split_of`'s: held out, as they are new."""
    index = read_json(out / "index.json")
    have = {it["id"] for it in index["items"]}
    known = _known_pcm(out, index)
    applied = index["convention"]["offset_ms"]
    extract = cache.parent / "ch_extract"
    mcache = cache.parent / "ch_measure"
    mcache.mkdir(parents=True, exist_ok=True)
    new: dict[str, dict] = {}
    for s in ch_songs(raw):
        iid = build.item_id("ch", s["md5"])
        if iid in have or iid in new:
            continue
        path = mcache / f"{s['md5']}.json"
        key = {"builder": build.BUILDER_VERSION, "reader": READER_VERSION, "sha256": s["sha256"]}
        m = read_json(path) if path.exists() else None
        if m is None or m.get("key") != key:
            m = {**ch_measure(raw, s, extract, cache), "key": key}
            write_json(path, m)
        case = _ch_write(raw, s, out, cache, extract, index["dataset"], applied, m)
        if _drop_duplicate(out, iid, case, known, log):
            continue
        known[case["source_pcm_sha256"]] = iid
        new[iid] = case
        log(f"{iid} {case['split']}")
    ch_excerpt_lags(out, log, items=set(new))
    new = {iid: read_json(out / iid / "case.json") for iid in new}
    _add_to_index(
        out,
        index,
        new,
        {
            "raw": raw.name,
            "items": len(new),
            "split": "heldout",
            "builder_version": build.BUILDER_VERSION,
        },
    )
    return new


def pack_sm_songs(raw: Path, modes: tuple[str, ...] = ("dance-single",)) -> list[dict]:
    """Song folders of StepMania packs under `raw` (`raw/<pack>/<song>/`): the `.ssc` if there is
    one, else the `.sm`. Key `<pack>/<song>`, so songs of different packs never share one."""
    songs = []
    for d in sorted({f.parent for f in raw.rglob("*") if f.suffix.lower() in (".ssc", ".sm")}):
        files = sorted(d.glob("*.ssc")) or sorted(d.glob("*.sm"))
        if not files:
            continue
        charts = [c for c in simfile.read(files[0]) if c.mode in modes and c.notes]
        if not charts:
            continue
        audio = d / charts[0].audio[0] if charts[0].audio else None
        if audio is None or not audio.exists():
            continue
        key = "/".join(d.relative_to(raw).parts)
        songs.append({"key": key, "ssc": files[0], "audio": audio, "charts": charts})
    return songs


def add_serenity_sm(
    raw: Path,
    out: Path,
    cache: Path,
    terms: str,
    source: str,
    log=print,
    modes=("dance-single",),
    songs: list[dict] | None = None,
    exclude: set[str] = frozenset(),
) -> dict:
    """Add StepMania songs to tier_h_sm with the set's frozen convention: `songs` (default: the
    Serenity song folders under `raw`), less the keys in `exclude` (duplicates found by
    scripts/track_h/fresh_dedupe.py); songs already there, or with the same audio as one, are
    left out. `terms` and `source` describe where `raw` came from."""
    index = read_json(out / "index.json")
    have = {it["id"] for it in index["items"]}
    known = _known_pcm(out, index)
    conv = index["convention"]
    new: dict[str, dict] = {}
    for s in songs if songs is not None else serenity_sm_songs(raw, modes):
        iid = build.item_id("sm", s["key"])
        if s["key"] in exclude:
            log(f"{iid}: a duplicate (fresh_dedupe); left out")
            continue
        if iid in have or iid in new:
            log(f"{s['key'][:40]}: already in the set")
            continue
        pcm, sr, meta = build.decode(s["audio"], cache)
        lag = build.song_offset_ms(pcm, sr, s["charts"])
        case = build.write_item(
            out / iid,
            dataset=index["dataset"],
            source="sm",
            song_key=s["key"],
            pcm=pcm,
            sample_rate=sr,
            charts=s["charts"],
            offset_ms=conv["offset_ms"],
            song_offset=lag,
            terms=terms,
            inputs={s["ssc"].name: sha256_file(s["ssc"]), s["audio"].name: sha256_file(s["audio"])},
            extra={
                "decode": meta["audio"]["source"],
                "modes": list(modes),
                "origin": source,
                **_sm_lead(s["charts"]),
            },
        )
        if _drop_duplicate(out, iid, case, known, log):
            continue
        known[case["source_pcm_sha256"]] = iid
        new[iid] = case
        log(f"{iid} {case['split']} ({len(s['charts'])} charts)")
    _add_to_index(
        out,
        index,
        new,
        {
            "raw": raw.name,
            "source": source,
            "items": len(new),
            "split": "heldout",
            "builder_version": build.BUILDER_VERSION,
        },
    )
    return new


BMS_SP_MODES = ("bms-5k", "bms-7k")  # the scorecard's (m2m.scorecard.run.SET_MODES)
# The human's BMS event downloads (docs/tracks/H/sources.md): each raw folder under
# shared/datasets holds one event folder; its songs' keys start with this prefix.
BMS_EVENT_PREFIX = {
    "h_fresh_bms_raw": "bofxv",  # H13: BOFXV
    "h_fresh_bms2_raw": "g2r2018-overground",  # F: G2R2018 CLIMAX, the overground division
    "h_fresh_bms3_raw": "g2r2018-underground",  # F: the same event, the underground division
}


def event_bms_songs(event: Path, prefix: str) -> list[dict]:
    """A BMS event's songs: each folder `event/<team>/<song>/` with charts in it (a nested
    folder of a song, such as a template or an unplaced difference, is part of that song, not
    one of its own). Key `<prefix>/<team>/<song>`."""
    songs = []
    for team in sorted(p for p in event.iterdir() if p.is_dir()):
        for d in sorted(p for p in team.iterdir() if p.is_dir()):
            if any(f.is_file() and f.suffix.lower() in BMS_EXTS for f in d.iterdir()):
                key = f"{prefix}/{team.name}/{d.name}"
                songs.append({"key": key, "dir": d, "origin": prefix, "team": team.name})
    return songs


def _hash_order(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def _resumed_bms_item(out: Path, iid: str, key: str) -> tuple[str, dict, float | None] | None:
    """An item an interrupted `add_bms` finished writing (`truth_render.json` is its last
    file), by this builder and for this song: (item id, case, measured lag); else None."""
    if not (out / iid / "truth_render.json").exists() or not (out / iid / "case.json").exists():
        return None
    case = read_json(out / iid / "case.json")
    if case.get("song") != key or case.get("builder_version") != build.BUILDER_VERSION:
        return None
    return iid, case, case.get("song_measured_lag_ms")


def add_bms(
    songs: list[dict],
    out: Path,
    tmp_root: Path,
    terms: str,
    source: str,
    limit: int,
    exclude: set[str] = frozenset(),
    log=print,
    workers: int = 6,
) -> dict:
    """Add up to `limit` songs of a BMS event to tier_h_bms, one per team. The order is fixed
    before anything is rendered and reads no content: teams by the hash of their first song's
    key, and within a team its songs by the hash of their keys; a team gives its first song with
    a single-play chart that passes the render check (`BMS_INCLUDE_MIN`). Songs in `exclude`
    (terms, duplicates) are skipped. Each song renders from a temporary keysound cache under
    `tmp_root`, deleted after the song, so the set grows by its items alone. Their split is
    `build.split_of`'s: held out, as they are new. A song none of whose keysounds decodes
    gives way to the team's next; an item an interrupted build finished is reused."""
    import shutil
    import tempfile

    from m2m.human import render

    index = read_json(out / "index.json")
    have = {it["id"] for it in index["items"]}
    known = _known_pcm(out, index)
    teams: dict[str, list[dict]] = {}
    for s in songs:
        if s["key"] not in exclude:
            teams.setdefault(s["team"], []).append({**s, "terms": terms, "event": source})
    for v in teams.values():
        v.sort(key=lambda s: _hash_order(s["key"]))
    order = sorted(teams, key=lambda team: _hash_order(teams[team][0]["key"]))
    new: dict[str, dict] = {}
    tried = 0
    for team in order:
        if len(new) >= limit:
            break
        for s in teams[team]:
            iid = build.item_id("bms", s["key"])
            if iid in have:
                break
            tried += 1
            got = _resumed_bms_item(out, iid, s["key"])
            if got is not None:
                log(f"{iid}: complete on disk from an interrupted build; reused")
            else:
                tmp_root.mkdir(parents=True, exist_ok=True)
                cache = Path(tempfile.mkdtemp(prefix="keysounds-", dir=tmp_root))
                try:
                    res = bms_song(s["dir"], s["origin"], cache, workers=workers)
                    got = _bms_item(s, res, out, None, log) if res["parsed"] else None
                except render.NoKeysounds:
                    log(f"{iid}: no keysound decodes; next song")
                    got = None
                finally:
                    shutil.rmtree(cache, ignore_errors=True)
            if got is None:
                continue
            iid, case, _lag = got
            human = read_json(out / iid / "human.json")
            if not any(c["mode"] in BMS_SP_MODES for c in human["charts"]):
                shutil.rmtree(out / iid)
                log(f"{iid}: no single-play chart passed the render check; next song")
                continue
            if _drop_duplicate(out, iid, case, known, log):
                continue
            known[case["source_pcm_sha256"]] = iid
            new[iid] = case
            break
    log(f"{len(new)} songs added from {len(order)} teams ({tried} songs rendered)")
    _add_to_index(
        out,
        index,
        new,
        {
            "source": source,
            "items": len(new),
            "split": "heldout",
            "rule": "one song per team, teams and songs in hash order of their keys",
            "builder_version": build.BUILDER_VERSION,
        },
    )
    return new
