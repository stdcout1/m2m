"""Duplicates of the fresh held-out songs (H13, F) against every song we already hold.

Usage (python -I): fresh_dedupe.py sm|bms [RAW] [--out FILE]
                   fresh_dedupe.py osu OSU_DIR [--out FILE]
RAW is a folder under shared/datasets/ (default: H13's h_fresh_sm_raw or h_fresh_bms_raw; a BMS
raw holds one event folder, its key prefix from m2m.human.sets.BMS_EVENT_PREFIX).
Writes FILE (default shared/results/H/fresh/dedupe_<set>.json): the fresh songs' keys to leave
out (osu!: their audio hashes) with the reason, and counts. Prints counts only.

What we already hold: every song of the raw folders behind the sets (OutFox Serenity, Bemuse,
both Chorus Encore downloads, the osu! folders under shared/datasets/osu/), built or not, and
the human's earlier fresh downloads (`FRESH_RAWS`: each one listed before RAW; all of them for
osu!, which is checked last).
A fresh song is left out when
- one of its audio files has the same bytes as one of ours (SHA-256), or
- its normalised title equals one of ours (artist or not: a common title may cost a song;
  a duplicate across train and held out would cost the split), or
- it has the audio or title of a fresh song of the same download that comes before it in key
  order (two copies would land in held-out pools as two songs).
The normalisation: NFKC, case folded, bracketed parts and "feat." tails removed, punctuation
to spaces; BMS titles also lose a trailing difficulty word ("-ANOTHER-", "[HYPER]").
osu! files are read in code: their titles and artists are compared, never printed or written.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SHARED = ROOT / "shared"
DATA = SHARED / "datasets"
OUT = SHARED / "results" / "H" / "fresh"
AUDIO_EXT = (".ogg", ".mp3", ".opus", ".wav", ".flac", ".m4a")
BMS_EXTS = (".bms", ".bme", ".bml", ".pms")
# The human's fresh downloads, in the order they were checked: each is held when a later one is
# checked (H13's two, then track F's batch).
FRESH_RAWS = (
    ("sm", "h_fresh_sm_raw"),
    ("bms", "h_fresh_bms_raw"),
    ("sm", "h_fresh_sm2_raw"),
    ("bms", "h_fresh_bms2_raw"),
    ("bms", "h_fresh_bms3_raw"),
)
DIFF_WORDS = (
    r"beginner|normal|hyper|another|insane|leggendaria|extra|light|basic|easy|hard|"
    r"black another|another\+?|ex|sp|dp|[57]keys?|14keys?|9keys?|pms|lr2|wav|ogg"
)


def norm(s: str | None) -> str:
    s = unicodedata.normalize("NFKC", s or "").casefold()
    s = re.sub(r"[(\[【〔<（［{].*?[)\]】〕>）］}]", " ", s)
    s = re.sub(r"\b(feat|ft)\b.*$", " ", s)
    s = re.sub(r"[\W_]+", " ", s)
    return " ".join(s.split())


def norm_bms_title(s: str | None) -> str:
    s = unicodedata.normalize("NFKC", s or "")
    s = re.sub(rf"\s*[-~～]\s*({DIFF_WORDS})[^-~～]*[-~～]?\s*$", "", s, flags=re.I)
    return norm(s)


def sha_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def decode_text(b: bytes) -> str:
    for enc in ("utf-8-sig", "cp932"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            pass
    return b.decode("cp932", "replace")


def sm_tags(path: Path) -> dict[str, str]:
    text = decode_text(path.read_bytes()[:20000])
    return {
        m.group(1).upper(): m.group(2).strip()
        for m in re.finditer(r"#([A-Z]+):([^;]*);", text, re.I)
    }


def bms_headers(path: Path) -> dict[str, str]:
    text = decode_text(path.read_bytes()[:20000])
    out = {}
    for line in text.splitlines():
        m = re.match(r"\s*#(TITLE|ARTIST|SUBTITLE)\s+(.*)$", line, re.I)
        if m:
            out.setdefault(m.group(1).upper(), m.group(2).strip())
    return out


class Held:
    """Titles and audio hashes, with where each came from (a source name, never a title)."""

    def __init__(self) -> None:
        self.titles: dict[str, set[str]] = {}
        self.audio: dict[str, set[str]] = {}

    def add(self, where: str, titles, audio=()) -> None:
        for t in titles:
            if t:
                self.titles.setdefault(t, set()).add(where)
        for a in audio:
            self.audio.setdefault(a, set()).add(where)


def held_sm(h: Held) -> None:
    raw = DATA / "h_serenity_raw" / "unzipped"
    for f in sorted([*raw.rglob("*.ssc"), *raw.rglob("*.sm")]):
        tags = sm_tags(f)
        audio = []
        music = tags.get("MUSIC")
        if music and (f.parent / music).is_file():
            audio.append(sha_bytes((f.parent / music).read_bytes()))
        h.add("serenity", {norm(tags.get("TITLE")), norm(tags.get("TITLETRANSLIT"))}, audio)


def held_bemuse(h: Held) -> None:
    raw = DATA / "h_bemuse_raw"
    for d in sorted(p for p in raw.iterdir() if p.is_dir()):
        titles = {
            norm_bms_title(bms_headers(f).get("TITLE"))
            for f in d.iterdir()
            if f.suffix.lower() in BMS_EXTS
        }
        h.add("bemuse", titles)


def held_serenity_bms(h: Held) -> None:
    raw = DATA / "h_serenity_raw" / "unzipped"
    for d in sorted(raw.glob("*/*(BMS)")):
        titles = {
            norm_bms_title(bms_headers(f).get("TITLE"))
            for f in d.iterdir()
            if f.suffix.lower() in BMS_EXTS
        }
        h.add("serenity-bms", titles)


def held_chorus(h: Held) -> None:
    from m2m.human import clonehero

    for raw in (DATA / "h_chorus_raw", DATA / "h_chorus_raw_h12"):
        man = json.loads((raw / "manifest.json").read_text())
        for s in man["songs"]:
            _meta, files = clonehero.read_sng((raw / s["file"]).read_bytes())
            audio = [sha_bytes(b) for n, b in files.items() if n.lower().endswith(AUDIO_EXT)]
            h.add(f"chorus:{raw.name}", {norm(s.get("title"))}, audio)


def osu_sets(root: Path):
    """(folder, set key, set id, {titles}, [audio hashes]) per beatmapset under root, by the
    builder's own reader. Titles stay in memory."""
    from m2m import osu as osu_parser
    from m2m.human.sets import _osu_sets

    for folder, set_key, osus, opener in _osu_sets(root):
        if osus is None:
            continue
        titles, audio_names, set_ids = set(), set(), set()
        for raw in osus.values():
            try:
                bm = osu_parser.parse(raw.decode("utf-8-sig", errors="replace"))
            except Exception:  # noqa: BLE001 - counted by the builder; never printed
                continue
            md = bm.metadata
            titles |= {norm(md.get("Title")), norm(md.get("TitleUnicode"))}
            audio_names.add(bm.general.get("AudioFilename", ""))
            set_ids.add(str(md.get("BeatmapSetID", "")).strip())
        head = set_key.split(" ", 1)[0]
        if head.isdigit():
            set_ids.add(head)
        audio = []
        for name in audio_names:
            got = opener(name) if name else None
            if got is not None:
                audio.append(sha_bytes(got.read_bytes() if isinstance(got, Path) else got))
        yield folder, set_key, {i for i in set_ids if i and i not in ("-1", "0")}, titles, audio


def held_osu(h: Held) -> None:
    for _folder, _key, _ids, titles, audio in osu_sets(DATA / "osu"):
        h.add("osu", titles, audio)


def held_fresh(h: Held, before: str | None) -> list[str]:
    """The fresh downloads listed before `before` in FRESH_RAWS (all of them if None), under
    the source name `fresh:<raw>`. Returns the raws held."""
    held = []
    for kind, raw in FRESH_RAWS:
        if raw == before:
            break
        if not (DATA / raw).is_dir():
            continue
        songs = fresh_sm(DATA / raw) if kind == "sm" else fresh_bms(DATA / raw)
        for s in songs:
            h.add(f"fresh:{raw}", s["titles"], s["audio"])
        held.append(raw)
    return held


def check(name: str, fresh: list[dict], h: Held) -> dict:
    """fresh: [{"key", "titles", "audio"}], checked against `h`, then against the fresh songs
    before each in key order."""
    leave, why = {}, Counter()
    against = Counter()
    own = Held()
    for s in sorted(fresh, key=lambda s: s["key"]):
        hit_audio = [w for a in s["audio"] for w in h.audio.get(a, ())]
        hit_title = [w for t in s["titles"] if t for w in h.titles.get(t, ())]
        own_audio = any(a in own.audio for a in s["audio"])
        own_title = any(t and t in own.titles for t in s["titles"])
        if hit_audio:
            leave[s["key"]] = "same audio file"
            why["same audio file"] += 1
            against.update(set(hit_audio))
        elif hit_title:
            leave[s["key"]] = "same title"
            why["same title"] += 1
            against.update(set(hit_title))
        elif own_audio or own_title:
            reason = (
                "same audio file in this download" if own_audio else "same title in this download"
            )
            leave[s["key"]] = reason
            why[reason] += 1
        else:
            own.add("this download", s["titles"], s["audio"])
    return {
        "set": name,
        "fresh": len(fresh),
        "left_out": len(leave),
        "by_reason": dict(why),
        "matched_sources": dict(against),
        "keys": leave,
    }


def fresh_sm(raw: Path) -> list[dict]:
    from m2m.human.sets import pack_sm_songs

    out = []
    for s in pack_sm_songs(raw):
        tags = sm_tags(s["ssc"])
        out.append(
            {
                "key": s["key"],
                "titles": {norm(tags.get("TITLE")), norm(tags.get("TITLETRANSLIT"))},
                "audio": [sha_bytes(s["audio"].read_bytes())],
            }
        )
    return out


def fresh_bms(raw: Path) -> list[dict]:
    from m2m.human.sets import BMS_EVENT_PREFIX, event_bms_songs

    event = next(p for p in raw.iterdir() if p.is_dir())
    out = []
    for s in event_bms_songs(event, BMS_EVENT_PREFIX[raw.name]):
        titles = {
            norm_bms_title(bms_headers(f).get("TITLE"))
            for f in s["dir"].iterdir()
            if f.suffix.lower() in BMS_EXTS
        }
        audio = [
            sha_bytes(f.read_bytes())
            for f in s["dir"].rglob("*")
            if f.suffix.lower() in AUDIO_EXT and f.stat().st_size > 1_000_000  # whole-song files
        ]
        out.append({"key": s["key"], "titles": titles, "audio": audio})
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("set", choices=("sm", "bms", "osu"))
    ap.add_argument(
        "raw", nargs="?", help="sm/bms: a folder under shared/datasets; osu: the search"
    )
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    which = args.set
    if which == "osu" and args.raw is None:
        ap.error("osu needs the new search folder")
    raw = DATA / (args.raw or {"sm": "h_fresh_sm_raw", "bms": "h_fresh_bms_raw"}.get(which, ""))
    h = Held()
    held_sm(h)
    held_serenity_bms(h)
    held_bemuse(h)
    held_chorus(h)
    held = held_fresh(h, None if which == "osu" else raw.name)
    if which != "osu":
        held_osu(h)
    if which == "sm":
        report = check("sm", fresh_sm(raw), h)
    elif which == "bms":
        report = check("bms", fresh_bms(raw), h)
    elif which == "osu":
        # osu!: the coordinator's rule first (set id or audio, against shared/datasets/osu: those
        # stay where they are), then titles against every set, osu! included.
        new_dir = Path(args.raw)
        old_ids, old_audio = set(), set()
        for _f, _k, ids, titles, audio in osu_sets(DATA / "osu"):
            old_ids |= ids
            old_audio |= set(audio)
            h.add("osu", titles, audio)
        dup_osu, fresh = {}, []
        for f in sorted(new_dir.glob("*.osz")):
            sets = list(osu_sets_of_file(f))
            if not sets:
                dup_osu[f.name] = "unreadable"
                continue
            ids, titles, audio = sets[0]
            if ids & old_ids or set(audio) & old_audio:
                dup_osu[f.name] = "same set id" if ids & old_ids else "same audio file"
                continue
            fresh.append({"key": f.name, "titles": titles, "audio": audio})
        report = check("osu", fresh, h)
        report["osu_duplicates"] = {
            "count": len(dup_osu),
            "by_reason": dict(Counter(dup_osu.values())),
            "files": sorted(dup_osu),
        }
        report["osz_files"] = len(list(new_dir.glob("*.osz")))
        # Leave out by audio hash (the builder's key), not by file name. A copy of a song of this
        # download with the same audio is not listed: the builder counts one audio once, and
        # its hash would leave out the first copy too.
        left = {}
        for s in fresh:
            why = report["keys"].get(s["key"])
            if why is not None and why != "same audio file in this download":
                for a in s["audio"]:
                    left[a] = report["keys"][s["key"]]
        report["left_out_audio_sha256"] = left
        report["keys"] = sorted(report["keys"])  # file names (set id and title): kept on disk only
    else:
        raise SystemExit(f"unknown set {which}")
    if which != "osu":
        report["raw"] = raw.name
    report["fresh_raws_held"] = held
    out = args.out or OUT / f"dedupe_{which}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=1, ensure_ascii=False))
    print(
        json.dumps(
            {k: v for k, v in report.items() if k not in ("keys", "left_out_audio_sha256")}
            | {
                "osu_duplicates": {
                    k: v for k, v in report.get("osu_duplicates", {}).items() if k != "files"
                }
            }
        )
    )


def osu_sets_of_file(osz: Path):
    """One .osz: (set ids, titles, audio hashes), by a temporary root holding only it."""
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp) / "search-one"
        d.mkdir()
        (d / osz.name).symlink_to(osz)
        for _folder, _key, ids, titles, audio in osu_sets(Path(tmp)):
            yield ids, titles, audio


if __name__ == "__main__":
    main()
