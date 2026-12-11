"""osu!mania beatmaps (`.osu`, mode 3) into `m2m.human.Chart`s, on top of `m2m.osu`'s parser.

Track H may score against osu! maps and tune on them, but no agent reads their contents
(DECISIONS, 2026-12-11): debug this reader with `m2m.human.summary` (counts only).

Times are the file's milliseconds from the start of the audio file as osu! plays it, exact,
plus osu!'s own 24 ms for files older than format v5 (lazer's `EARLY_VERSION_TIMING_OFFSET`).
`AudioLeadIn` pads silence before playback and moves nothing. How osu!'s decoder places the
audio against ffmpeg's is a convention offset the builder measures.

Lanes: a mania object's column is `floor(x * keys / 512)` with keys = `CircleSize`. A hold
(type 128) ends at its `endTime`. osu! stores no beats per note, so notes have none here; the
red lines' tempo is in `meta`. The level is not in the file (osu! computes star ratings), so
it is None; `OverallDifficulty` and `HPDrainRate` are kept in `meta`.
"""

from __future__ import annotations

from fractions import Fraction
from pathlib import Path

from m2m import osu
from m2m.human import Chart, Note

EARLY_VERSION_OFFSET_MS = Fraction(24)


def from_beatmap(bm: osu.Beatmap, file: str = "") -> Chart | None:
    if bm.mode != 3:
        return None
    warnings: list[str] = []
    try:
        keys = int(float(bm.difficulty.get("CircleSize", "4")))
    except ValueError:
        keys = 4
    keys = max(1, keys)
    shift = EARLY_VERSION_OFFSET_MS if (bm.format_version or 14) < 5 else Fraction(0)
    notes = []
    for h in bm.hit_objects:
        col = min(keys - 1, max(0, (h.x * keys) // 512))
        t = (h.time_ms + shift) / 1000
        if h.kind == "hold" and h.end_ms is not None and h.end_ms > h.time_ms:
            notes.append(Note(t, col, end_time=(h.end_ms + shift) / 1000, kind="hold"))
        elif h.kind in ("circle", "hold"):
            notes.append(Note(t, col))
        else:
            warnings.append(f"{h.kind} object in a mania map ignored")
    notes.sort(key=lambda n: (n.time, n.lane))
    reds = bm.red_lines
    return Chart(
        source="osu",
        mode=f"mania-{keys}k",
        difficulty=bm.metadata.get("Version", ""),
        level=None,
        lanes=keys,
        notes=notes,
        file=file,
        audio=[bm.general.get("AudioFilename", "")],
        meta={
            "title": bm.metadata.get("Title", ""),
            "artist": bm.metadata.get("Artist", ""),
            "creator": bm.metadata.get("Creator", ""),
            "beatmap_id": bm.metadata.get("BeatmapID", ""),
            "beatmapset_id": bm.metadata.get("BeatmapSetID", ""),
            "od": bm.difficulty.get("OverallDifficulty", ""),
            "hp": bm.difficulty.get("HPDrainRate", ""),
            "format_version": bm.format_version,
            "red_lines": len(reds),
            "first_bpm": float(60000 / reds[0].beat_length) if reds else None,
        },
        warnings=warnings,
    )


def read(path: str | Path) -> Chart | None:
    return from_beatmap(osu.read(path), file=Path(path).name)
