"""Builders of the Tier H sets, one per source (`m2m.human.build` does the writing).

Each builder reads only files a human or an agent downloaded under `shared/datasets/` (see
docs/tracks/H/sources.md for each source's terms) and parses them with track H's readers.
"""

from __future__ import annotations

import hashlib
from collections import Counter
from dataclasses import replace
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
    sounding = Counter(ev.sample for ev in r.events if ev.keysound is not None)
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
    names = sorted({ev.keysound for ev in evs if ev.keysound})
    kidx = {k: i for i, k in enumerate(names)}
    by_key: dict[tuple, list[int]] = {}
    first_at: dict[int, int] = {}  # sample -> the sounding event with the earliest attack
    for i, ev in enumerate(evs):
        by_key.setdefault((ev.sample, render.name_key(ev.written)), []).append(i)
        if ev.keysound is not None:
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


def build_bms(
    serenity_raw: Path | None,
    bemuse_raw: Path | None,
    out: Path,
    cache: Path,
    log=print,
    workers: int = 6,
) -> dict:
    from m2m import audio as audio_io
    from m2m.jsonio import sha256_json, write_json

    commit = git_head(bemuse_raw) if bemuse_raw is not None else None
    cases, lags = {}, {}
    for song in bms_songs(serenity_raw, bemuse_raw):
        key, d = song["key"], song["dir"]
        res = bms_song(d, song["origin"], cache, workers=workers)
        if not res["parsed"]:
            log(f"{key[:48]:48s} skipped: no chart with notes")
            continue
        r, rows = res["render"], res["rows"]
        charts = _unique_ids(
            [s.chart for (f, s), row in zip(res["parsed"], rows, strict=True) if row["included"]]
        )
        if not charts:
            log(f"{key[:48]:48s} skipped: no chart sounds in the render")
            continue
        lag = build.song_offset_ms(r.pcm, r.sample_rate, charts)
        lags[key] = lag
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
        else:
            terms = BMS_TERMS_SERENITY
            notes_text = {"credits": _short_text(d / "credits.txt")}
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
        cases[iid] = case
        excl = [x["file"] for x in rows if not x["included"]]
        log(
            f"{key[:48]:48s} {case['split']:7s} {len(charts):2d} charts"
            f" (-{len(excl)}) sr {r.sample_rate} lag {lag if lag is None else round(lag, 2)}"
            f" attack-lag {lag_attack if lag_attack is None else round(lag_attack, 2)}"
            f" missing {r.stats['names_missing']} resampled {r.stats['keysounds_resampled']}"
        )
    measured = build.convention([v for k, v in lags.items() if build.split_of("bms", k) == "train"])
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
