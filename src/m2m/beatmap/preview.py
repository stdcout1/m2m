"""`m2m preview PKG` / `m2m export ... --preview`: preview.html, a page to check a package.

One self-contained HTML file written into the package (or `out`): no network access, no CDN,
no build step; it opens straight from disk. It embeds the manifest, song.json and every map's
notes, and plays the package's audio file by relative path. The page shows a note highway per
map (lanes, taps, holds, beat and bar lines, sections), an overview strip to seek (sections,
loudness, the map's density) and the manifest's checks, and can click on every note.

Sync (the page states which applies). Played through an `<audio>` element, which works from
disk, clicks are scheduled from the element's reported position on a second clock: approximate
(tens of ms). Decoded into Web Audio (the user picks or drops the file; served over http the
page fetches it), music and clicks share one clock and each click starts at its note's sample
frame; the page then checks the decoded PCM against `audio.pcm_sha256`.

Data. Notes travel as compact rows (NOTE_COLUMNS): `flags` holds HOLD and ACCENT (a downbeat:
`m2m.beatmap.audition.note_accents`, the audition's rule), `event` an index into one shared
event table (EVENT_COLUMNS) or -1, `merged` the number of merged events. Times are copied, never
recomputed: the page sounds `sample` where the map has it, else `time_ms`.

Deterministic: the same package (and output location) gives the same bytes. The page is a
view, not part of the format: it is not listed in the manifest's `files`.
"""

from __future__ import annotations

import html
import json
import os
import re
from pathlib import Path
from urllib.parse import quote

from m2m.beatmap.audition import note_accents, note_spans
from m2m.beatmap.loader import Package, load_package

GENERATOR = "m2m.beatmap.preview"
PREVIEW_VERSION = "1.0.1"  # 1.0.1: escapes a map's note count in the picker (a hostile manifest)
HERE = Path(__file__).resolve().parent
TEMPLATE = HERE / "preview_template.html"
SCRIPT = HERE / "preview.js"
NOTE_COLUMNS = (
    "time_ms",
    "lane",
    "flags",
    "end_time_ms",
    "sample",
    "end_sample",
    "event",
    "merged",
)
FLAG_HOLD = 1
FLAG_ACCENT = 2
EVENT_COLUMNS = (
    "id",
    "beat",
    "part",
    "piece",
    "pitch",
    "strength",
    "confidence",
    "timing_confidence",
    "on_grid",
)
MAP_FIELDS = ("id", "lanes", "source", "stats", "checks")
_MARKER = re.compile(r"@@(GENERATOR|TITLE|DATA|SCRIPT)@@")


class PreviewError(ValueError):
    pass


def _audio_href(pkg: Package, out: Path) -> str | None:
    f = pkg.manifest["audio"].get("file")
    if not f:
        return None
    rel = os.path.relpath((pkg.root / f).resolve(), out.resolve().parent)
    return quote(Path(rel).as_posix())


def page_data(pkg: Package, audio_href: str | None) -> dict:
    """The data block the page embeds."""
    manifest = pkg.manifest
    song = pkg.song()
    sr = int(manifest["audio"]["sample_rate"])
    event_index: dict[str, int] = {}
    event_rows: list[list] = []
    maps = []
    for entry in pkg.maps:
        bm = pkg.load_map(entry["id"])  # checks the map's sha256
        starts, _ = note_spans(bm, sr)
        accents = note_accents(bm, song, sr, starts)
        rows = []
        for n, acc in zip(bm.notes, accents, strict=True):
            d = n.detail
            ev = d.get("event")
            idx = -1
            if ev is not None:
                if ev not in event_index:
                    event_index[ev] = len(event_rows)
                    event_rows.append([ev] + [None] * (len(EVENT_COLUMNS) - 1))
                idx = event_index[ev]
                row = event_rows[idx]
                for k, col in enumerate(EVENT_COLUMNS[1:], start=1):
                    if row[k] is None and d.get(col) is not None:
                        row[k] = d[col]
                if row[2] is None and bm.part != "full":  # a split map's notes are its part
                    row[2] = bm.part
            flags = (FLAG_HOLD if n.is_hold else 0) | (FLAG_ACCENT if acc else 0)
            rows.append(
                [
                    n.time_ms,
                    n.lane,
                    flags,
                    n.end_time_ms,
                    d.get("sample"),
                    d.get("end_sample"),
                    idx,
                    len(d.get("merged") or ()),
                ]
            )
        doc = {k: bm.doc.get(k) for k in MAP_FIELDS}
        doc["notes"] = rows
        maps.append(doc)
    return {
        "page": {
            "generator": GENERATOR,
            "version": PREVIEW_VERSION,
            "audio_href": audio_href,
            "note_columns": list(NOTE_COLUMNS),
        },
        "manifest": manifest,
        "song": song,
        "events": {"columns": list(EVENT_COLUMNS), "rows": event_rows},
        "maps": maps,
    }


def _json_for_script(obj) -> str:
    """Compact JSON safe inside <script>: '<', '>' and '&' only occur in strings, where the
    \\u escapes mean the same characters."""
    text = json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def render_page(pkg_dir: Path, out: Path | None = None) -> str:
    pkg = load_package(pkg_dir)
    out = Path(out) if out else pkg.root / "preview.html"
    script = SCRIPT.read_text(encoding="utf-8")
    if "</script" in script.lower():
        raise PreviewError("preview.js must not contain '</script'")
    data = page_data(pkg, _audio_href(pkg, out))
    title = (pkg.manifest.get("song") or {}).get("title") or pkg.root.name
    page = TEMPLATE.read_text(encoding="utf-8")
    values = {
        "GENERATOR": html.escape(f"{GENERATOR} {PREVIEW_VERSION}"),
        "TITLE": html.escape(f"{title} · m2m preview"),
        "DATA": _json_for_script(data),
        "SCRIPT": script.rstrip("\n"),
    }
    for key in values:
        if page.count(f"@@{key}@@") != 1:
            raise PreviewError(f"template: @@{key}@@ must occur once")
    # One pass, so a marker inside the inserted data is never replaced.
    return _MARKER.sub(lambda m: values[m.group(1)], page)


def write_preview(pkg_dir: Path, out: Path | None = None) -> Path:
    """Write the preview page (default: <package>/preview.html); returns its path."""
    pkg_dir = Path(pkg_dir)
    out = Path(out) if out else pkg_dir / "preview.html"
    text = render_page(pkg_dir, out)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + ".tmp")
    tmp.write_bytes(text.encode("utf-8"))
    tmp.replace(out)
    return out
