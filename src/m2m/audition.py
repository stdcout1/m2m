"""`m2m audition`: the canonical audio with a click at every note of one tier.

There is no game yet, so sync and selection are judged by ear. Clicks sit at the time a
consumer would judge the note against (the chart's time_basis: grid position or measured
sample). Downbeat notes get a higher click. The canonical file is read, never modified.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from m2m import audio as audio_io
from m2m.jsonio import read_json
from m2m.metrics import note_samples
from m2m.timebase import BarGrid, beat_to_fraction


def click(sample_rate: int, accent: bool) -> np.ndarray:
    n = int(0.025 * sample_rate)
    t = np.arange(n) / sample_rate
    f = 2400.0 if accent else 1600.0
    ramp = np.minimum(1.0, np.arange(n) / max(1, int(0.0003 * sample_rate)))
    return np.sin(2 * np.pi * f * t) * np.exp(-t / 0.005) * ramp


def render(
    chart_path: Path,
    tier: str | None = None,
    out: Path | None = None,
    mode: str = "mix",
    click_db: float = -6.0,
    music_db: float = -3.0,
) -> Path:
    chart_path = Path(chart_path)
    chart = read_json(chart_path)
    audio_path = chart_path.parent / chart["audio"]["canonical_file"]
    audio = audio_io.load(audio_path)
    if audio_io.pcm_sha256(audio.pcm) != chart["audio"]["pcm_sha256"]:
        raise ValueError(f"{audio_path} does not match the chart's pcm_sha256")
    charts = chart["charts"]
    if not charts:
        raise ValueError("the chart has no tiers")
    if tier is None:
        c = max(charts, key=lambda c: c["level"])
    else:
        matches = [c for c in charts if tier in (c["id"], c["tier"])]
        if not matches:
            raise ValueError(f"no tier {tier!r} (have {', '.join(c['id'] for c in charts)})")
        c = matches[0]

    by_id = {e["id"]: e for e in chart["events"]}
    bars = BarGrid(chart["tempo_map"]["time_signatures"])
    sr = audio.sample_rate
    times = note_samples(c, by_id, chart["tempo_map"]).astype(np.int64)
    accents = [bars.is_bar_line(beat_to_fraction(by_id[n["event"]]["beat"])) for n in c["notes"]]
    track = np.zeros(audio.num_samples)
    for s, acc in zip(times, accents, strict=True):
        k = click(sr, acc)
        if 0 <= s < len(track):
            end = min(len(track), s + len(k))
            track[s:end] += k[: end - s]
    music = audio.float() * 10 ** (music_db / 20)
    clicks = track * 10 ** (click_db / 20)
    if mode == "split":
        mixed = np.stack([music.mean(axis=1), clicks], axis=1)
    elif mode == "mix":
        mixed = music + clicks[:, None]
    else:
        raise ValueError("mode must be 'mix' or 'split'")
    out = Path(out) if out else chart_path.parent / f"audition_{c['id']}.flac"
    audio_io.write_flac16(out, np.clip(mixed, -1.0, 1.0), sr)
    return out
