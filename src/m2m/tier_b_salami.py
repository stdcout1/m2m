"""Tier B from SALAMI: live recordings with two annotators' sections, no beats (track R).

Sources (read 2026-12-07):

- Annotations: https://github.com/DDMAL/salami-data-public at commit 8e4f95d (2019-12-03),
  SALAMI v2.0, CC0 1.0 (repository README and LICENSE). Each song has up to two
  annotators; the parsed files give, per annotator, the large-scale letters (uppercase:
  A, B, A', Z for non-music) and the functions (Intro, Verse, Chorus, ...). Smith, Burgoyne,
  Fujinaga, De Roure, Downie, "Design and creation of a large-scale database of structural
  annotations", ISMIR 2011.
- Audio: SALAMI's public subset is the 476 songs of the Internet Archive's Live Music
  Archive listed in metadata/id_index_internetarchive.csv, downloaded from the exact
  archive.org URL given there (the item's VBR MP3). Most of those `_vbr.mp3` files are no
  longer served (404, 2026-12-07); archive.org has re-derived its MP3s, so the builder then
  takes the item's current VBR MP3 derivative of the same original track (recorded per case
  as "rederived", with both URLs). Each item's licence is read from
  archive.org/metadata/<item> and recorded per case ("none stated" when the item has none).
  Live Music Archive items are trade-friendly recordings by permission of the artists;
  they are used here privately and never committed, copied out of shared/ or uploaded.

Alignment. There is no reference signal to align against: the annotations are times in
the file the annotators had, and the URL names that file. The check is the file's length:
the canonical decode must end within MAX_END_DIFF_S of the annotated "End" (the end of the
file in the annotators' tool) and of SONG_DURATION. A re-derived MP3 differs from the
annotated one by at most an encoder delay (tens of milliseconds), far below the tolerances
SALAMI supports (0.5 s and 3 s); a re-cut or replaced file would fail the check.

Truth, per item (an m2m-chart, validated strictly), from annotator 1:

- tempo map: SALAMI has no beats. A pseudo map with one anchor on every annotated
  boundary and 1/4 "bars" of about PSEUDO_BAR_S between them, so boundaries are exact
  in samples and the pseudo bars are the frames of the pairwise metrics. Only the
  seconds-based boundary metrics (0.5 s, 3 s), repeat_pair (frame pairwise) and the label
  metrics mean anything here; bar-resolution and aligned-repeat metrics do not.
- sections: the union of the letter and function boundaries; label = the function in
  force (mapped by LABELS, the raw function kept in case.json); repeat_cluster = the
  letter (primes kept: A' is not A, as in the MIREX evaluation), none for Z and silence.

Annotator 2 is built the same way (truth2.chart.json) and scored against annotator 1 with
the same metrics: the human ceiling, in case.json and the index.

Usage:
    python -m m2m.tier_b_salami build [--seed 0] [--n 16] [--out shared/datasets/tier_b_salami]
"""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from fractions import Fraction
from pathlib import Path

import numpy as np

from m2m import stage0
from m2m.jsonio import sha256_file, sha256_json, write_json
from m2m.paths import datasets_dir
from m2m.synth import items_sha256
from m2m.timebase import fraction_to_beat
from m2m.validate import validate

GENERATOR_VERSION = "0.1.0"
GENERATED_UTC = "2026-12-07T00:00:00Z"
REPO_URL = "https://github.com/DDMAL/salami-data-public"
REPO_COMMIT = "8e4f95d18a3ab628c53011fa5a43e9d3be27965d"
ANNOTATION_LICENSE = "CC0 1.0 (salami-data-public README and LICENSE)"
AUDIO_LICENSE = (
    "per Internet Archive item (cases.<id>.audio_license); Live Music Archive recordings, "
    "private use only; never committed, copied out of shared/ or uploaded"
)
CITATION = (
    "Smith, Burgoyne, Fujinaga, De Roure, Downie, 'Design and creation of a large-scale "
    "database of structural annotations', ISMIR 2011."
)
USER_AGENT = "m2m-dataset-builder/0.1"
MAX_DURATION_S = 330
MAX_END_DIFF_S = 1.0
PSEUDO_BAR_S = 0.5

LABELS = {
    "intro": "intro",
    "verse": "verse",
    "preverse": "verse",
    "prechorus": "pre-chorus",
    "chorus": "chorus",
    "postchorus": "post-chorus",
    "bridge": "bridge",
    "transition": "bridge",
    "instrumental": "inst",
    "solo": "inst",
    "interlude": "inst",
    "theme": "inst",
    "maintheme": "inst",
    "secondarytheme": "inst",
    "head": "inst",
    "break": "breakdown",
    "build": "build",
    "outro": "outro",
    "coda": "outro",
    "fadeout": "outro",
    "silence": "silence",
}
NO_CLUSTER = {"Z", "silence", "end"}


def _norm(raw: str) -> str:
    return "".join(c for c in raw.strip().lower() if c.isalnum())


def read_layer(path: Path) -> list[tuple[Fraction, str]]:
    rows = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        parts = line.split("\t", 1) if "\t" in line else line.split(None, 1)
        if len(parts) == 2 and parts[0].strip():
            rows.append((Fraction(parts[0].strip()), parts[1].strip()))
    return rows


def annotator_sections(ann: Path, k: int) -> tuple[list[dict], Fraction] | None:
    """Sections (seconds, raw letter, raw function) of annotator k, and the End time."""
    up, fn = ann / f"textfile{k}_uppercase.txt", ann / f"textfile{k}_functions.txt"
    if not (up.exists() and fn.exists()):
        return None
    letters, functions = read_layer(up), read_layer(fn)
    ends = [t for t, v in letters + functions if _norm(v) == "end"]
    if not ends:
        return None
    end = max(ends)
    times = sorted({t for t, v in letters + functions if _norm(v) != "end" and t < end})
    # merge boundaries closer than 50 ms (the two layers are separate files)
    bounds: list[Fraction] = []
    for t in times:
        if not bounds or t - bounds[-1] > Fraction(1, 20):
            bounds.append(t)

    def at(layer, t):
        cur = None
        for tt, v in layer:
            if tt <= t + Fraction(1, 20) and _norm(v) != "end":
                cur = v
        return cur

    secs = []
    for i, t in enumerate(bounds):
        t1 = bounds[i + 1] if i + 1 < len(bounds) else end
        letter = at([x for x in letters if _norm(x[1]) != "silence"], t) or "Z"
        func = at(functions, t) or "no_function"
        if _norm(func) == "silence":
            letter = "silence"
        secs.append({"start_s": t, "end_s": t1, "letter": letter, "function": func})
    return secs, end


def truth_from_sections(secs: list[dict], sr: int, num_samples: int) -> tuple[dict, list[dict]]:
    """Pseudo tempo map (an anchor on every boundary) and chart sections."""
    anchors, beat = [], 0
    starts = [min(num_samples - 1, round(s["start_s"] * sr)) for s in secs]
    end = min(num_samples, round(secs[-1]["end_s"] * sr))
    edges = [*starts, end]
    beats = [0]
    for a, b in zip(edges, edges[1:], strict=False):
        if b <= a:
            raise ValueError("empty section")
        beat += max(1, round((b - a) / sr / PSEUDO_BAR_S))
        beats.append(beat)
    anchors = [{"beat": [b, 0, 1], "sample": s} for b, s in zip(beats, edges, strict=True)]
    tempo_map = {
        "kind": "anchored_per_bar",
        "anchors": anchors,
        "time_signatures": [{"beat": [0, 0, 1], "numerator": 1, "denominator": 4}],
        "confidence": 0.0,
        "warnings": [
            "pseudo tempo map: SALAMI has no beats; one anchor per annotated boundary and "
            f"bars of about {PSEUDO_BAR_S} s between them"
        ],
    }
    counts: dict[str, int] = {}
    for s in secs:
        counts[s["letter"]] = counts.get(s["letter"], 0) + 1
    sections = []
    for i, s in enumerate(secs):
        letter = s["letter"]
        cluster = letter if counts[letter] >= 2 and letter not in NO_CLUSTER else None
        f = _norm(s["function"])
        sections.append(
            {
                "id": f"s{i}",
                "start_beat": fraction_to_beat(Fraction(beats[i])),
                "end_beat": fraction_to_beat(Fraction(beats[i + 1])),
                "label": LABELS.get(f, f),
                "label_source": "salami",
                "repeat_cluster": cluster,
            }
        )
    return tempo_map, sections


def truth_chart(tempo_map: dict, sections: list[dict], audio_meta: dict, comment: str) -> dict:
    return {
        "format": "m2m-chart/0.1",
        "comment": comment,
        "audio": audio_meta,
        "sync_convention": {
            "reference": "attack_start",
            "bias_ms": 0,
            "note": "SALAMI section times in the annotated file; no beats (pseudo tempo map).",
        },
        "tempo_map": tempo_map,
        "sections": sections,
        "events": [],
        "charts": [],
        "provenance": {
            "pipeline": {
                "name": "m2m.tier_b_salami",
                "version": GENERATOR_VERSION,
                "profile": "tier_b_salami",
            },
            "models": {
                "truth.salami": {
                    "name": "SALAMI v2.0 annotations",
                    "version": REPO_COMMIT[:7],
                    "role": "ground truth",
                    "license": "CC0-1.0",
                }
            },
            "created_utc": GENERATED_UTC,
        },
    }


def _get(url: str, timeout: float = 120.0) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def ia_item(url: str) -> str:
    return url.split("/download/", 1)[1].split("/", 1)[0]


def ia_license(item: str) -> dict:
    try:
        meta = json.loads(_get(f"https://archive.org/metadata/{item}/metadata", 60))
    except Exception as e:  # noqa: BLE001 - recorded, not fatal
        return {"licenseurl": None, "error": str(e)[:200]}
    m = meta.get("result", {})
    return {
        "licenseurl": m.get("licenseurl") or "none stated",
        "collection": m.get("collection"),
        "creator": m.get("creator"),
    }


def fetch_audio(url: str) -> tuple[bytes, dict]:
    """The annotated file, or, when archive.org no longer serves it (most `_vbr.mp3` names
    are gone), the item's current VBR MP3 derivative of the same original track."""
    try:
        return _get(url, 300), {"url": url, "annotated_url": url, "rederived": False}
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
    item = ia_item(url)
    stem = url.rsplit("/", 1)[1].removesuffix(".mp3").removesuffix("_vbr")
    files = json.loads(_get(f"https://archive.org/metadata/{item}/files", 60)).get("result", [])
    match = [
        f
        for f in files
        if f.get("format") == "VBR MP3" and f.get("name", "").rsplit(".", 1)[0] == stem
    ]
    if len(match) != 1:
        raise FileNotFoundError(f"{url}: gone, and {len(match)} VBR MP3 derivative(s) of {stem}")
    f = match[0]
    new = f"https://archive.org/download/{item}/{urllib.parse.quote(f['name'])}"
    time.sleep(1.0)
    info = {
        "url": new,
        "annotated_url": url,
        "rederived": True,
        "derived_from": f.get("original"),
        "note": "the annotated _vbr.mp3 is no longer served; this is archive.org's current "
        "VBR MP3 derivative of the same original track",
    }
    return _get(new, 300), info


def load_set(raw: Path) -> list[dict]:
    md = raw / "repo" / "metadata"
    rows = list(
        csv.DictReader(
            open(md / "id_index_internetarchive.csv", encoding="utf-8", errors="replace")
        )
    )
    out = []
    for r in rows:
        ann = raw / "repo" / "annotations" / r["SONG_ID"]
        if int(r["SONG_DURATION"]) > MAX_DURATION_S:
            continue
        if not all(
            (ann / "parsed" / f"textfile{k}_{x}.txt").exists()
            for k in (1, 2)
            for x in ("uppercase", "functions")
        ):
            continue
        out.append(r)
    return sorted(out, key=lambda r: int(r["SONG_ID"]))


def build_case(row: dict, raw: Path, out: Path, log) -> dict:
    from m2m.structeval import structure_song

    sid = row["SONG_ID"]
    case_dir = out / sid
    if case_dir.exists():
        shutil.rmtree(case_dir)
    case_dir.mkdir(parents=True)
    url = row["URL"].replace("http://", "https://", 1)
    data, src = fetch_audio(url)
    (case_dir / "source.mp3").write_bytes(data)
    time.sleep(2.0)
    tmp = Path(tempfile.mkdtemp(dir=case_dir))
    try:
        meta = stage0.run(case_dir / "source.mp3", tmp)["audio"]
    finally:
        shutil.rmtree(tmp)
    sr, n = meta["sample_rate"], meta["num_samples"]
    dur = n / sr
    ann = raw / "repo" / "annotations" / sid / "parsed"
    a1, a2 = annotator_sections(ann, 1), annotator_sections(ann, 2)
    if a1 is None:
        return {"accepted": False, "reason": "annotator 1 incomplete"}
    end1 = float(a1[1])
    diffs = {
        "decoded_s": dur,
        "end_annotated_s": end1,
        "song_duration_s": int(row["SONG_DURATION"]),
        "end_diff_s": dur - end1,
    }
    if (
        abs(dur - end1) > MAX_END_DIFF_S
        or abs(dur - int(row["SONG_DURATION"])) > MAX_END_DIFF_S + 1
    ):
        shutil.rmtree(case_dir)
        return {"accepted": False, "reason": f"length differs by {dur - end1:+.2f} s", **diffs}
    audio_meta = dict(meta)
    docs = {}
    raw_sections = {}
    for k, a in ((1, a1), (2, a2)):
        if a is None:
            continue
        tm, secs = truth_from_sections(a[0], sr, n)
        doc = truth_chart(
            tm,
            secs,
            audio_meta,
            f"Tier B ground truth: SALAMI {sid} annotator {k} ({row['ARTIST']} - {row['TITLE']}), "
            f"audio from {src['url']}.",
        )
        errors = validate(doc, strict=True)
        if errors:
            raise AssertionError(
                f"SALAMI {sid} annotator {k} truth does not validate: {errors[:3]}"
            )
        docs[k] = doc
        raw_sections[k] = [
            {"start_s": float(s["start_s"]), "letter": s["letter"], "function": s["function"]}
            for s in a[0]
        ]
    write_json(case_dir / "truth.chart.json", docs[1])
    human = None
    if 2 in docs:
        write_json(case_dir / "truth2.chart.json", docs[2])
        human = structure_song(docs[1], docs[2], sr)
    item = ia_item(url)
    case = {
        "salami": {k: row[k] for k in ("SONG_ID", "TITLE", "ARTIST", "ALBUM", "SONG_DURATION")},
        "source": {**src, "ia_item": item, "sha256": sha256_file(case_dir / "source.mp3")},
        "audio_license": ia_license(item),
        "alignment": diffs,
        "annotators": raw_sections,
        "annotator2_vs_1": human,
        "files": {p.name: sha256_file(p) for p in sorted(case_dir.iterdir()) if p.is_file()},
    }
    write_json(case_dir / "case.json", case)
    log(
        f"  {sid} {row['ARTIST']} - {row['TITLE']}: length {dur:.2f} s vs End {end1:.2f} s, "
        f"{len(docs[1]['sections'])} sections, licence {case['audio_license'].get('licenseurl')}"
    )
    return {"accepted": True, **case}


def build(out: Path, seed: int, n: int, log=print) -> dict:
    raw = datasets_dir() / "salami"
    out.mkdir(parents=True, exist_ok=True)
    rows = load_set(raw)
    order = [rows[i] for i in np.random.default_rng(seed).permutation(len(rows))]
    cases, items, rejected = {}, [], {}
    for row in order[: 2 * n]:
        if len(items) >= n:
            break
        sid = row["SONG_ID"]
        try:
            res = build_case(row, raw, out, log)
        except Exception as e:  # noqa: BLE001 - a failed download is a rejection, recorded
            shutil.rmtree(out / sid, ignore_errors=True)
            res = {"accepted": False, "reason": f"{type(e).__name__}: {str(e)[:200]}"}
        if not res["accepted"]:
            log(f"  {sid}: rejected, {res['reason']}")
            rejected[sid] = {k: v for k, v in res.items() if k != "accepted"}
            continue
        h = res["annotator2_vs_1"] or {}
        cases[sid] = {
            "artist": row["ARTIST"],
            "title": row["TITLE"],
            "source": res["source"]["url"],
            "rederived": res["source"]["rederived"],
            "audio_license": res["audio_license"].get("licenseurl"),
            "end_diff_s": round(res["alignment"]["end_diff_s"], 3),
            "annotator2_vs_1": {
                k: h.get(k)
                for k in ("boundary_f_0.5s", "boundary_f_3s", "repeat_pair_f", "label_acc")
            },
        }
        items.append(
            {
                "id": f"{sid}/mp3",
                "case": sid,
                "variant": "mp3",
                "file": f"{sid}/source.mp3",
                "truth": f"{sid}/truth.chart.json",
                "kind": "salami_song",
            }
        )
    index = _index(seed, n, cases, items, rejected)
    write_json(out / "index.json", index)
    return index


def _index(seed: int, n: int, cases: dict, items: list, rejected: dict) -> dict:
    config = {
        "seed": seed,
        "n": n,
        "max_duration_s": MAX_DURATION_S,
        "max_end_diff_s": MAX_END_DIFF_S,
        "pseudo_bar_s": PSEUDO_BAR_S,
    }
    keys = ("boundary_f_0.5s", "boundary_f_3s", "repeat_pair_f", "label_acc")
    human = {}
    for k in keys:
        v = [
            c["annotator2_vs_1"][k]
            for c in cases.values()
            if c["annotator2_vs_1"].get(k) is not None
        ]
        human[k] = round(float(np.mean(v)), 3) if v else None
    return {
        "dataset": f"tier_b_salami@{GENERATOR_VERSION}",
        "tier": "B",
        "generator_version": GENERATOR_VERSION,
        "source": {
            "annotations": {"url": REPO_URL, "commit": REPO_COMMIT, "license": ANNOTATION_LICENSE},
            "audio": {
                "from": "archive.org Live Music Archive (per case)",
                "license": AUDIO_LICENSE,
            },
            "citation": CITATION,
        },
        "selection": config,
        "config_sha256": sha256_json(config),
        "annotator2_vs_1_mean": human,
        "cases": cases,
        "rejected": rejected,
        "items": items,
        "items_sha256": items_sha256(i["id"] for i in items),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m m2m.tier_b_salami")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--seed", type=int, default=0)
    b.add_argument("--n", type=int, default=16)
    b.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    out = Path(a.out or datasets_dir() / "tier_b_salami")
    index = build(out, a.seed, a.n)
    print(
        f"{index['dataset']}: {len(index['items'])} songs, {len(index['rejected'])} rejected -> {out}"
    )
    print("annotator 2 vs 1:", index["annotator2_vs_1_mean"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
