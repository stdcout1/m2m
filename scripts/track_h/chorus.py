"""Chorus Encore client for track H's Clone Hero set (docs/tracks/H/ch.md, sources.md).

The API is the one the site's own bundle calls (www.enchor.us, main.df55303ab58c68c6.js):
`POST https://api.enchor.us/v1/search/advanced` with the advanced-search form's fields, and
`https://files.enchor.us/[charts/v<encoderVersion>/]<md5>[_novideo].sng` for a package (the
bundle's `getChartUrl`: the prefix when encoderVersion is not 0, `_novideo` when the chart has
a video background; a chart without one has no other variant). Chorus Encore states no terms; its
downloads cost the operator money. So this client is polite by construction:
- one request at a time, at least `GAP_S` apart, each logged to RAW/requests.jsonl;
- `source: "api"` in every search (the API's own enum: website, bridge, api);
- packages without video only; a package's header is read first with a small range request
  (stems and size known before the download);
- downloads stop before the total passes `--budget-gb` (1.5 GB: the lead's limit).

Run it with `python -I` (it reads downloaded files). RAW = shared/datasets/h_chorus_raw, or
`--raw NAME` (shared/datasets/NAME) for a later download in its own directory:
  chorus.py --raw NEW seed --from h_chorus_raw   # NEW starts from the earlier searches and
                # probes, without the songs downloaded there, their titles or their artists
  chorus.py search NAME [--genre G] [--drum-type fourLanePro] [--drums-reviewed]
                        [--instrument bass] [--pages N] [--per-page 100]
  chorus.py candidates   # merge the searches; full-band filter; RAW/candidates.json
  chorus.py probe [--limit N]   # range-request headers of the best candidates; stems, sizes
  chorus.py choose [--n 40]     # RAW/chosen.json
  chorus.py download            # RAW/<md5>.sng and RAW/manifest.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

from m2m.human import clonehero

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "shared" / "datasets" / "h_chorus_raw"
API = "https://api.enchor.us/v1/search/advanced"
FILES = "https://files.enchor.us/"
VIDEO_EXT = (".mp4", ".webm", ".avi", ".mkv", ".mov", ".ogv")


def package_url(md5: str, encoder_version: int = 0, has_video: bool = False) -> str:
    """The bundle's `getChartUrl` rule (www.enchor.us, main.df55303ab58c68c6.js)."""
    if not re.fullmatch(r"[a-f0-9]{32}", md5) or encoder_version < 0:
        raise ValueError(f"bad chart md5 or encoder version: {md5!r} {encoder_version!r}")
    prefix = f"charts/v{encoder_version}/" if encoder_version else ""
    return f"{FILES}{prefix}{md5}{'_novideo' if has_video else ''}.sng"


USER_AGENT = "m2m-research/0.1 (serial requests, few per hour)"
GAP_S = 2.5
PROBE_BYTES = 65536

PARTS = ("drums", "guitar", "bass")
DIFFS = ("easy", "medium", "hard", "expert")
MIN_LEN_MS, MAX_LEN_MS = 120_000, 360_000
MAX_PER_ARTIST = 3
# Full stems: each charted part has its own audio (song, the backing, is optional: without it
# these four are the whole mix).
STEMS_FULL = ("drums", "bass", "guitar", "vocals")
# Probes per genre group at most, so a group with few multitrack packages costs few requests.
PROBE_CAP = {"rock": 400, "pop": 60, "electronic": 35, "rap": 35, "other": 0}
DRUM_TYPES = {0: "fourLane", 1: "fourLanePro", 2: "fiveLane"}  # QM's order in the bundle

# Genre groups, first match wins on the lower-cased genre field (the human's order of
# preference is rock/band, pop, electronic, rap/hip hop).
GENRE_GROUPS = (
    (
        "rock",
        (
            "rock",
            "metal",
            "punk",
            "grunge",
            "core",
            "emo",
            "alternative",
            "indie",
            "prog",
            "ska",
            "shoegaze",
            "band",
        ),
    ),
    ("rap", ("rap", "hip hop", "hip-hop", "hiphop", "trap", "grime")),
    (
        "electronic",
        (
            "electr",
            "edm",
            "techno",
            "house",
            "trance",
            "dubstep",
            "drum and bass",
            "drum & bass",
            "dnb",
            "synth",
            "dance",
            "breakbeat",
        ),
    ),
    ("pop", ("pop",)),
)
GENRE_RANK = {"rock": 0, "pop": 1, "electronic": 2, "rap": 3, "other": 4}
# Of the set, at most this many per group (rock fills what the others cannot).
QUOTA = {"rock": 40, "pop": 6, "electronic": 5, "rap": 5, "other": 0}

_last = [0.0]


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _log(entry: dict) -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    with open(RAW / "requests.jsonl", "a") as f:
        f.write(json.dumps({"time": _now(), **entry}) + "\n")


def _request(
    url: str, *, body: dict | None = None, headers: dict | None = None
) -> urllib.request.Request:
    wait = _last[0] + GAP_S - time.monotonic()
    if wait > 0:
        time.sleep(wait)
    _last[0] = time.monotonic()
    h = {"User-Agent": USER_AGENT, **(headers or {})}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        h["Content-Type"] = "application/json"
    return urllib.request.Request(url, data=data, headers=h, method="POST" if body else "GET")


def genre_group(genre: str | None) -> str:
    g = (genre or "").lower()
    for group, words in GENRE_GROUPS:
        if any(w in g for w in words):
            return group
    return "other"


# ------------------------------------------------------------------------------------ #
# search
# ------------------------------------------------------------------------------------ #


def _field(v: str = "") -> dict:
    return {"value": v, "exact": False, "exclude": False}


def search_body(a, page: int) -> dict:
    """The advanced-search form's fields, as the bundle's `searchAdvanced` sends them."""
    return {
        "instrument": a.instrument,
        "difficulty": a.difficulty,
        "drumType": a.drum_type,
        "drumsReviewed": bool(a.drums_reviewed),
        "sort": None,
        "source": "api",
        "per_page": a.per_page,
        "page": page,
        "name": _field(),
        "artist": _field(),
        "album": _field(),
        "genre": _field(a.genre or ""),
        "year": _field(),
        "charter": _field(),
        "minLength": None,
        "maxLength": None,
        "minIntensity": None,
        "maxIntensity": None,
        "minAverageNPS": None,
        "maxAverageNPS": None,
        "minMaxNPS": None,
        "maxMaxNPS": None,
        "minYear": None,
        "maxYear": None,
        "modifiedAfter": "",
        "hash": "",
        "trackHash": "",
        "hasSoloSections": None,
        "hasForcedNotes": None,
        "hasOpenNotes": None,
        "hasTapNotes": None,
        "hasLyrics": None,
        "hasVocals": True,
        "hasRollLanes": None,
        "has2xKick": None,
        "hasIssues": None,
        "hasVideoBackground": None,
        "modchart": False,
    }


def cmd_search(a) -> None:
    out = RAW / "search"
    out.mkdir(parents=True, exist_ok=True)
    for page in range(1, a.pages + 1):
        body = search_body(a, page)
        req = _request(API, body=body)
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                raw = r.read()
                status = r.status
        except urllib.error.HTTPError as e:
            _log({"method": "POST", "url": API, "status": e.code, "search": a.name, "page": page})
            print(f"HTTP {e.code}: {e.read()[:300]!r}")
            return
        _log({"method": "POST", "url": API, "status": status, "bytes": len(raw), "page": page})
        resp = json.loads(raw)
        path = out / f"{a.name}_p{page}.json"
        path.write_text(json.dumps({"request": body, "time": _now(), "response": resp}))
        n = len(resp.get("data", []))
        print(f"{path.name}: {n} results, found {resp.get('found')} out of {resp.get('out_of')}")
        if n < a.per_page:
            break


# ------------------------------------------------------------------------------------ #
# candidates
# ------------------------------------------------------------------------------------ #


def _norm(s: str | None) -> str:
    s = (s or "").lower()
    s = re.sub(r"\(.*?\)|\[.*?\]", "", s)
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def full_band(d: dict) -> tuple[bool, dict]:
    nd = d.get("notesData") or {}
    counts: dict[str, dict[str, int]] = {}
    for c in nd.get("noteCounts") or []:
        counts.setdefault(c["instrument"], {})[c["difficulty"]] = int(c["count"])
    ok = all(counts.get(p, {}).get(x, 0) > 0 for p in PARTS for x in DIFFS)
    ok = ok and bool(nd.get("hasVocals")) and not d.get("modchart")
    return ok, counts


def cmd_candidates(a) -> None:
    rows: dict[str, dict] = {}
    seen = 0
    for path in sorted((RAW / "search").glob("*.json")):
        doc = json.loads(path.read_text())
        for d in doc["response"].get("data", []):
            seen += 1
            ok, counts = full_band(d)
            length = d.get("song_length") or (d.get("notesData") or {}).get("effectiveLength")
            if not ok or not length or not MIN_LEN_MS <= length <= MAX_LEN_MS:
                continue
            nd = d["notesData"]
            row = {
                "md5": d["md5"],
                "chart_id": d["chartId"],
                "artist": d.get("artist"),
                "title": d.get("name"),
                "album": d.get("album"),
                "genre": d.get("genre"),
                "genre_group": genre_group(d.get("genre")),
                "year": d.get("year"),
                "charter": d.get("charter"),
                "song_length_ms": length,
                "drum_type": DRUM_TYPES.get(nd.get("drumType"), nd.get("drumType")),
                "drums_reviewed": bool(d.get("drumsReviewed")),
                "pro_drums_ini": d.get("pro_drums"),
                "has_vocals": bool(nd.get("hasVocals")),
                "has_lyrics": bool(nd.get("hasLyrics")),
                "instruments": nd.get("instruments"),
                "note_counts": counts,
                "diff": {k[5:]: v for k, v in d.items() if k.startswith("diff_")},
                "delay": d.get("delay"),
                "chart_offset": d.get("chart_offset"),
                "n_chart_issues": len(nd.get("chartIssues") or []),
                "modified": d.get("modifiedTime"),
                "uploader": d.get("applicationUsername"),
                "pack": d.get("packName"),
                "diff_drums_real": d.get("diff_drums_real"),
                "encoder_version": d.get("encoderVersion") or 0,
                "has_video": bool(d.get("hasVideoBackground")),
                "search": path.stem,
            }
            rows.setdefault(d["md5"], row)
    # One chart per song: the reviewed, pro, least-flagged, newest. (Stems, known only after a
    # probe, outrank all of these in `plan`.)
    by_song: dict[tuple, dict] = {}
    for r in rows.values():
        k = (_norm(r["artist"]), _norm(r["title"]))
        best = by_song.get(k)
        rank = (
            not r["drums_reviewed"],
            r["drum_type"] != "fourLanePro",
            r["n_chart_issues"],
            -(datetime.fromisoformat(r["modified"].replace("Z", "+00:00")).timestamp()),
        )
        if best is None or rank < best["_rank"]:
            by_song[k] = {**r, "_rank": rank}
    cands = sorted(
        by_song.values(), key=lambda r: (GENRE_RANK[r["genre_group"]], r["_rank"], r["chart_id"])
    )
    for r in cands:
        r.pop("_rank")
    (RAW / "candidates.json").write_text(json.dumps(cands, indent=1))
    groups: dict[str, int] = {}
    for r in cands:
        groups[r["genre_group"]] = groups.get(r["genre_group"], 0) + 1
    print(f"{seen} results, {len(rows)} full band in 2-6 min, {len(cands)} songs; {groups}")


# ------------------------------------------------------------------------------------ #
# probe: the package's header by a range request
# ------------------------------------------------------------------------------------ #


def stems_of(names: list[str], instruments: list[str]) -> dict:
    """Stem names of a package, and whether every charted part has its own. `rhythm` audio
    is the bass stem when the package has no `bass` audio and no rhythm part is charted (the
    Frets on Fire / Phase Shift naming that Rock Band conversions keep)."""
    stems = sorted(
        Path(n).stem.lower()
        for n in names
        if Path(n).stem.lower() in clonehero.STEM_NAMES and n.lower().endswith(clonehero.AUDIO_EXT)
    )
    base = {re.sub(r"_\d+$", "", s) for s in stems}
    bass = "bass" if "bass" in base else None
    if bass is None and "rhythm" in base and "rhythm" not in (instruments or []):
        bass = "rhythm"
    full = bass is not None and all(s in base for s in STEMS_FULL if s != "bass")
    return {"stems": stems, "bass_stem": bass, "full_stems": full}


def probe_one(r: dict) -> dict:
    url = package_url(r["md5"], r["encoder_version"], r["has_video"])
    got = b""
    want = PROBE_BYTES
    total = None
    for _ in range(3):
        req = _request(url, headers={"Range": f"bytes=0-{want - 1}"})
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                status = resp.status
                got = resp.read(want)  # never more than asked, even if the range were ignored
                cr = resp.headers.get("Content-Range") or ""
        except urllib.error.HTTPError as e:
            _log({"method": "GET", "url": url, "range": want, "status": e.code})
            raise
        _log({"method": "GET", "url": url, "range": want, "status": status, "bytes": len(got)})
        if status != 206:
            raise SystemExit(f"{url}: status {status}, range not honoured; stopping probes")
        m = re.search(r"/(\d+)$", cr)
        total = int(m.group(1)) if m else None
        try:
            head = clonehero.read_sng_index(got)
            break
        except clonehero.SngTruncated as e:
            want = e.need + 4096
    else:
        raise ValueError("header larger than three tries")
    names = [n for n, _, _ in head["files"]]
    video = [n for n in names if n.lower().endswith(VIDEO_EXT)]
    sizes = {n: s for n, s, _ in head["files"]}
    return {
        "url": url,
        "size": total if total is not None else head["total_size"],
        "header_total_size": head["total_size"],
        "sng_version": head["version"],
        "files": sizes,
        **stems_of(names, r.get("instruments") or []),
        "video_files": video,
        "ini_keys": sorted(head["meta"]),
        "probed": _now(),
    }


def probe_hints(cands: list[dict], probes: dict):
    """How likely a candidate's package has full stems, from the probes so far: the rate of
    its uploader (no uploader account is its own group), smoothed, plus Rock Band-style
    metadata (a pro drums difficulty). Orders probes only; never chooses."""
    by_md5 = {r["md5"]: r for r in cands}
    seen: dict[str, list[int]] = {}
    for md5, p in probes.items():
        r = by_md5.get(md5)
        if r is None or "error" in p:
            continue
        c = seen.setdefault(str(r.get("uploader")), [0, 0])
        c[0] += int(bool(p.get("full_stems")))
        c[1] += 1

    def hint(r: dict) -> float:
        yes, n = seen.get(str(r.get("uploader")), [0, 0])
        rb = 0.2 if (r.get("diff_drums_real") or -1) >= 0 else 0.0
        return (yes + 0.5) / (n + 2) + rb + (0.1 if r.get("pack") else 0.0)

    return hint


def cmd_probe(a) -> None:
    cands = json.loads((RAW / "candidates.json").read_text())
    path = RAW / "probes.json"
    probes = json.loads(path.read_text()) if path.exists() else {}
    done = 0
    while done < a.limit:
        probed: dict[str, int] = {}
        for r in cands:
            if r["md5"] in probes:
                probed[r["genre_group"]] = probed.get(r["genre_group"], 0) + 1
        capped = [
            r
            for r in cands
            if r["md5"] in probes or probed.get(r["genre_group"], 0) < PROBE_CAP[r["genre_group"]]
        ]
        hint = probe_hints(cands, probes)
        capped.sort(key=lambda r: (GENRE_RANK[r["genre_group"]], -hint(r)))  # stable
        todo = [r for r in plan(capped, probes, a.n, probing=True) if r["md5"] not in probes]
        if not todo:
            break
        r = todo[0]
        try:
            probes[r["md5"]] = probe_one(r)
        except (urllib.error.HTTPError, ValueError) as e:
            probes[r["md5"]] = {"error": str(e)[:200], "probed": _now()}
        done += 1
        path.write_text(json.dumps(probes, indent=1))
        p = probes[r["md5"]]
        print(
            f"{r['genre_group']:10s} {r['artist'][:24]:24s} {r['title'][:30]:30s} "
            f"{p.get('size', 0) / 1e6:6.1f} MB {','.join(p.get('stems', [])) or p.get('error')}"
        )
    print(f"probed {done}; {len(probes)} in all")


# ------------------------------------------------------------------------------------ #
# seed (a later download, H12)
# ------------------------------------------------------------------------------------ #


def cmd_seed(a) -> None:
    """Start RAW (new or empty) from another download's searches, candidates and probes, less
    every song downloaded there, every (artist, title) pair and every artist: a later set
    shares no song or artist with the earlier one. No request is made."""
    src = RAW.parent / a.from_
    if RAW.exists() and any(RAW.iterdir()):
        raise SystemExit(f"{RAW} is not empty")
    got = json.loads((src / "manifest.json").read_text())["songs"]
    md5s = {s["md5"] for s in got}
    artists = {_norm(s["artist"]) for s in got}
    pairs = {(_norm(s["artist"]), _norm(s["title"])) for s in got}
    cands = json.loads((src / "candidates.json").read_text())
    why: dict[str, int] = {}
    keep = []
    for r in cands:
        a_, t_ = _norm(r["artist"]), _norm(r["title"])
        reason = (
            "downloaded"
            if r["md5"] in md5s
            else "same song"
            if (a_, t_) in pairs
            else "same artist"
            if a_ in artists
            else None
        )
        if reason:
            why[reason] = why.get(reason, 0) + 1
        else:
            keep.append(r)
    (RAW / "search").mkdir(parents=True)
    for f in sorted((src / "search").glob("*.json")):
        shutil.copyfile(f, RAW / "search" / f.name)
    shutil.copyfile(src / "probes.json", RAW / "probes.json")
    (RAW / "candidates.json").write_text(json.dumps(keep, indent=1))
    seed = {
        "from": a.from_,
        "seeded": _now(),
        "candidates": len(cands),
        "kept": len(keep),
        "left_out": why,
    }
    (RAW / "seed.json").write_text(json.dumps(seed, indent=1))
    print(seed)


# ------------------------------------------------------------------------------------ #
# choose
# ------------------------------------------------------------------------------------ #


def plan(cands: list[dict], probes: dict, n: int, probing: bool = False) -> list[dict]:
    """The set, in order: full band (already filtered), full stems (then partial stems), genre
    by quota (rock fills what the others cannot), at most `MAX_PER_ARTIST` per artist. With
    `probing`, an unprobed candidate counts as having full stems, so the plan's unprobed
    members are the next ones worth a probe."""

    def stems(r) -> int:  # 0 full, 1 partial, 2 unusable
        p = probes.get(r["md5"])
        if p is None:
            return 0 if probing else 2
        if "error" in p or p.get("video_files"):
            return 2
        return 0 if p.get("full_stems") else 1

    pool = sorted((r for r in cands if stems(r) < 2), key=stems)  # stable: genre order kept
    out: list[dict] = []
    per_artist: dict[str, int] = {}
    per_group: dict[str, int] = {}
    for capped in (True, False):  # quotas first, then fill
        for r in pool:
            if len(out) >= n and not capped:
                break
            g, a = r["genre_group"], _norm(r["artist"])
            if r in out or per_artist.get(a, 0) >= MAX_PER_ARTIST:
                continue
            if capped and (per_group.get(g, 0) >= QUOTA[g] or stems(r) > 0):
                continue
            out.append(r)
            per_artist[a] = per_artist.get(a, 0) + 1
            per_group[g] = per_group.get(g, 0) + 1
    others = [r for r in out if r["genre_group"] != "rock"]
    rock = [r for r in out if r["genre_group"] == "rock"]
    return (others + rock)[:n]


def cmd_choose(a) -> None:
    cands = json.loads((RAW / "candidates.json").read_text())
    probes = json.loads((RAW / "probes.json").read_text())
    chosen = plan(cands, probes, a.n)
    total = 0
    for r in chosen:
        r["probe"] = probes[r["md5"]]
        total += r["probe"]["size"]
    (RAW / "chosen.json").write_text(json.dumps(chosen, indent=1))
    groups: dict[str, int] = {}
    for r in chosen:
        groups[r["genre_group"]] = groups.get(r["genre_group"], 0) + 1
    print(f"{len(chosen)} songs, {total / 1e9:.2f} GB, {groups}")


# ------------------------------------------------------------------------------------ #
# download
# ------------------------------------------------------------------------------------ #


def cmd_download(a) -> None:
    chosen = json.loads((RAW / "chosen.json").read_text())
    mpath = RAW / "manifest.json"
    manifest = json.loads(mpath.read_text()) if mpath.exists() else {"songs": []}
    have = {s["md5"] for s in manifest["songs"]}
    total = sum(s["size"] for s in manifest["songs"])
    budget = int(a.budget_gb * 1e9)
    fetched = 0
    for r in chosen:
        if r["md5"] in have:
            continue
        if fetched >= a.limit:
            break
        size = r["probe"]["size"]
        if total + size > budget:
            print(f"stop: {total / 1e9:.2f} GB + {size / 1e6:.0f} MB passes the budget")
            break
        url = r["probe"]["url"]
        dest = RAW / f"{r['md5']}.sng"
        part = dest.with_suffix(".sng.part")
        req = _request(url)
        h = hashlib.sha256()
        n = 0
        with urllib.request.urlopen(req, timeout=300) as resp, open(part, "wb") as f:
            status = resp.status
            while chunk := resp.read(1 << 20):
                f.write(chunk)
                h.update(chunk)
                n += len(chunk)
        _log({"method": "GET", "url": url, "status": status, "bytes": n})
        if n != size:
            part.unlink()
            print(f"{r['md5']}: got {n} bytes, header said {size}; skipped")
            continue
        part.rename(dest)
        total += n
        fetched += 1
        manifest["songs"].append(
            {
                "md5": r["md5"],
                "chart_id": r["chart_id"],
                "file": dest.name,
                "url": url,
                "artist": r["artist"],
                "title": r["title"],
                "album": r["album"],
                "genre": r["genre"],
                "genre_group": r["genre_group"],
                "year": r["year"],
                "charter": r["charter"],
                "song_length_ms": r["song_length_ms"],
                "drum_type": r["drum_type"],
                "drums_reviewed": r["drums_reviewed"],
                "instruments": r["instruments"],
                "has_vocals": r["has_vocals"],
                "note_counts": r["note_counts"],
                "stems": r["probe"]["stems"],
                "full_stems": r["probe"]["full_stems"],
                "size": n,
                "sha256": h.hexdigest(),
                "downloaded": _now(),
                "search": {
                    "name": r["search"],
                    "request": json.loads((RAW / "search" / f"{r['search']}.json").read_text())[
                        "request"
                    ],
                },
            }
        )
        manifest["total_bytes"] = total
        mpath.write_text(json.dumps(manifest, indent=1))
        print(
            f"{len(manifest['songs']):3d} {r['artist'][:24]:24s} {r['title'][:30]:30s} {n / 1e6:6.1f} MB"
        )
    print(f"{len(manifest['songs'])} songs, {total / 1e9:.2f} GB")


def main() -> None:
    global RAW
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default=RAW.name, help="download directory under shared/datasets")
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("seed")
    e.add_argument("--from", dest="from_", required=True)
    s = sub.add_parser("search")
    s.add_argument("name")
    s.add_argument("--genre", default="")
    s.add_argument("--instrument", default="bass")
    s.add_argument("--difficulty", default="easy")
    s.add_argument("--drum-type", default="fourLanePro")
    s.add_argument("--drums-reviewed", action="store_true")
    s.add_argument("--pages", type=int, default=1)
    s.add_argument("--per-page", type=int, default=100)
    sub.add_parser("candidates")
    p = sub.add_parser("probe")
    p.add_argument("--limit", type=int, default=20)
    p.add_argument("--n", type=int, default=40)
    c = sub.add_parser("choose")
    c.add_argument("--n", type=int, default=40)
    d = sub.add_parser("download")
    d.add_argument("--budget-gb", type=float, default=1.5)
    d.add_argument("--limit", type=int, default=1000)
    a = ap.parse_args()
    if "/" in a.raw or a.raw in ("", ".", ".."):
        raise SystemExit("--raw is a directory name under shared/datasets")
    RAW = RAW.parent / a.raw
    if a.cmd == "search" and a.drum_type in ("", "any"):
        a.drum_type = None
    {
        "seed": cmd_seed,
        "search": cmd_search,
        "candidates": cmd_candidates,
        "probe": cmd_probe,
        "choose": cmd_choose,
        "download": cmd_download,
    }[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
