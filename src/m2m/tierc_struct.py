"""Tier C structure references: the human's answers by ear, as structure truth (track R).

The human listened to one song with `bars_selfsim` 0.3.0's sections in hand and answered
three questions (docs/DECISIONS.md, "The human's answers to track R", 2026-12-07): which of
the proposed boundaries are section changes, which passages are the same part, and where
the high point is. `m2m structref` turns those answers into a truth document in the
structure benchmark's format, so `m2m structbench --dataset shared/datasets/tier_c_struct
--variants mp3 --oracle tempo` scores any backend against them.

What the reference says, and what it does not:

- Boundaries: the confirmed section changes, on the bar lines of the tempo map the
  questions were asked on (track T's beat_this map, 75 BPM). A boundary the human rejected
  is absent. Boundaries nobody asked about (for example SongFormer's own) are absent too:
  the reference was built by checking one method's output, so it is biased towards that
  method. Boundary recall is fair to every method; boundary precision favours
  `bars_selfsim`.
- Repeats: passages the human called the same part share a `repeat_cluster`; a section
  takes the cluster of the passage covering most of its bars.
- High points: sections covering a passage the human called the high point, and sections
  in the same cluster as one, are labelled `chorus` (the benchmark's peak label). Every
  other section is labelled `section`: the human named no functions, so `label_acc` means
  nothing on this set.
- No intensity values: the human ranked nothing beyond the high points.

The audio stays in shared/datasets/user_songs/ (never copied, committed or uploaded); the
index points at it. Songs are keyed `user_song_<n>`: m2m.user_songs maps a key to its file and
to the name its cache files carry (a local file git ignores; tracked files never name a song).
"""

from __future__ import annotations

import os
from pathlib import Path

from m2m import user_songs
from m2m.jsonio import read_json, write_json
from m2m.timebase import BarGrid, TempoMap, beat_to_fraction, fraction_to_beat

VERSION = "0.1.0"
TOLERANCE_S = 0.25  # the questions quoted times to 0.1 s; a bar here is 3.2 s

REFS = {
    "user_song_1": {
        # the audio from m2m.user_songs; {token} is the name the song's cache files carry
        "tempo_map": "shared/cache/track_r/tierc/{token}.tempo_map.beat_this.json",
        "tempo_map_source": "track T, beat_this on user song 1 (75 BPM), as used for the questions",
        "answered": "2026-12-07, docs/DECISIONS.md on main at 3a19981",
        "boundaries_s": [26.0, 38.8, 51.6, 58.0, 90.0, 128.4, 134.8],
        "rejected_s": [150.8],
        "same_part": [
            [[0.4, 26.0], [58.0, 90.0]],
            [[38.8, 51.6], [134.8, 150.8]],
        ],
        "high_points": [[0.4, 26.0], [90.0, 128.4]],
    }
}


def _bar_line(tm: TempoMap, lines: list, seconds: float, sr: int) -> int:
    samples = [tm.grid_sample(b) for b in lines]
    k = min(range(len(lines)), key=lambda i: abs(samples[i] - seconds * sr))
    if abs(samples[k] / sr - seconds) > TOLERANCE_S:
        raise ValueError(f"{seconds} s is not on a bar line (nearest {samples[k] / sr:.3f} s)")
    return k


def build_truth(ref: dict, tempo_map: dict, num_samples: int, sr: int) -> dict:
    tm = TempoMap(tempo_map["anchors"])
    grid = BarGrid(tempo_map["time_signatures"])
    end_beat = tm.beat_exact(num_samples)
    lines = grid.bar_lines(beat_to_fraction(tempo_map["time_signatures"][0]["beat"]), end_beat)
    # The last bar may run past the audio (a tail); keep the bar line after the end.
    nxt = grid.bar_lines(lines[-1], lines[-1] + 16)
    if tm.grid_sample(lines[-1]) < num_samples and len(nxt) > 1:
        lines.append(nxt[1])
    cuts = sorted({0, *(_bar_line(tm, lines, t, sr) for t in ref["boundaries_s"]), len(lines) - 1})
    for t in ref.get("rejected_s", []):
        if _bar_line(tm, lines, t, sr) in cuts:
            raise ValueError(f"rejected boundary {t} s is also a confirmed one")

    def bars_of(span) -> set[int]:
        a, b = (_bar_line(tm, lines, t, sr) for t in span)
        return set(range(a, b))

    sections = []
    for i in range(len(cuts) - 1):
        bars = set(range(cuts[i], cuts[i + 1]))
        cluster = None
        for ci, parts in enumerate(ref["same_part"]):
            for span in parts:
                if len(bars & bars_of(span)) * 2 > len(bars):
                    cluster = chr(ord("A") + ci)
        high = any(len(bars & bars_of(span)) * 2 > len(bars) for span in ref["high_points"])
        sections.append(
            {
                "start_beat": fraction_to_beat(lines[cuts[i]]),
                "end_beat": fraction_to_beat(lines[cuts[i + 1]]),
                "label": "section",
                "repeat_cluster": cluster,
                "high": high,
            }
        )
    high_clusters = {s["repeat_cluster"] for s in sections if s["high"] and s["repeat_cluster"]}
    for s in sections:
        if s.pop("high") or s["repeat_cluster"] in high_clusters:
            s["label"] = "chorus"
    return {
        "kind": "structure_reference",
        "tempo_map": tempo_map,
        "sections": sections,
        "provenance": {
            "source": "the human, by ear",
            "answered": ref["answered"],
            "tempo_map": ref["tempo_map_source"],
            "questions": {
                k: ref[k] for k in ("boundaries_s", "rejected_s", "same_part", "high_points")
            },
            "notes": "Boundary precision favours bars_selfsim (only its boundaries were asked "
            "about). Labels other than the high point are not references.",
        },
    }


def generate(out: Path, repo_root: Path) -> dict:
    import shutil
    import tempfile

    from m2m import stage0

    out.mkdir(parents=True, exist_ok=True)
    items = []
    for case, ref in REFS.items():
        audio_path = user_songs.audio(case).resolve()
        tempo_map = read_json(repo_root / ref["tempo_map"].format(token=user_songs.token(case)))
        tempo_map = tempo_map.get("tempo_map", tempo_map)
        # The canonical length, from stage 0 itself (the decode is deleted afterwards).
        tmp = Path(tempfile.mkdtemp(dir=out))
        try:
            meta = stage0.run(audio_path, tmp)["audio"]
        finally:
            shutil.rmtree(tmp)
        truth = build_truth(ref, tempo_map, meta["num_samples"], meta["sample_rate"])
        write_json(out / case / "truth.structure.json", truth)
        items.append(
            {
                "id": f"{case}/mp3",
                "case": case,
                "variant": "mp3",
                "file": os.path.relpath(audio_path, out.resolve()),
                "truth": f"{case}/truth.structure.json",
                "kind": "song_structure_reference",
            }
        )
    index = {
        "dataset": f"tier_c_struct@{VERSION}",
        "tier": "C",
        "generator_version": VERSION,
        "source": {
            "annotations": "the human's answers by ear (docs/DECISIONS.md)",
            "audio": "shared/datasets/user_songs/ (the human's own files; never committed, "
            "copied or uploaded)",
            "license": "private",
        },
        "items": items,
    }
    write_json(out / "index.json", index)
    return index
