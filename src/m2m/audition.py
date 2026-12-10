"""`m2m audition`: the canonical audio with a click at every note of one tier.

There is no game yet, so sync and selection are judged by ear. Clicks sit at the time a
consumer would judge the note against (the chart's time_basis: grid position or measured
sample). Downbeat notes get a higher click. A hold also sounds a quiet tone from its start to
the grid time of its `end_beat`, ending with a soft low tick at the release, so long notes can
be judged by ear too. The canonical file is read, never modified.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from m2m import audio as audio_io
from m2m.jsonio import read_json
from m2m.metrics import note_samples
from m2m.timebase import BarGrid, TempoMap, beat_to_fraction

HOLD_HZ = 660.0
RELEASE_HZ = 900.0


def click(sample_rate: int, accent: bool) -> np.ndarray:
    n = int(0.025 * sample_rate)
    t = np.arange(n) / sample_rate
    f = 2400.0 if accent else 1600.0
    ramp = np.minimum(1.0, np.arange(n) / max(1, int(0.0003 * sample_rate)))
    return np.sin(2 * np.pi * f * t) * np.exp(-t / 0.005) * ramp


def hold_tone(sample_rate: int, n: int) -> np.ndarray:
    """A soft tone n samples long (fundamental plus a quieter octave), 10 ms fade in, 40 ms out."""
    t = np.arange(n) / sample_rate
    tone = np.sin(2 * np.pi * HOLD_HZ * t) + 0.3 * np.sin(4 * np.pi * HOLD_HZ * t)
    env = np.ones(n)
    a, r = min(n, int(0.010 * sample_rate)), min(n, int(0.040 * sample_rate))
    env[:a] = np.linspace(0.0, 1.0, a, endpoint=False)
    env[n - r :] = np.minimum(env[n - r :], np.linspace(1.0, 0.0, r))
    return tone * env / 1.3


def release_tick(sample_rate: int) -> np.ndarray:
    n = int(0.020 * sample_rate)
    t = np.arange(n) / sample_rate
    return 0.5 * np.sin(2 * np.pi * RELEASE_HZ * t) * np.exp(-t / 0.004)


def render(
    chart_path: Path,
    tier: str | None = None,
    out: Path | None = None,
    mode: str = "mix",
    click_db: float = -6.0,
    music_db: float = -3.0,
    hold_db: float = -20.0,
    holds: bool = True,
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
    times = note_samples(c, by_id, chart["tempo_map"]).astype(np.int64)
    accents = [bars.is_bar_line(beat_to_fraction(by_id[n["event"]]["beat"])) for n in c["notes"]]
    tm = TempoMap(chart["tempo_map"]["anchors"])
    hold_spans = [
        (int(s), tm.grid_sample(beat_to_fraction(n["end_beat"])))
        for s, n in zip(times, c["notes"], strict=True)
        if n["type"] == "hold"
    ]
    clicks = overlay(
        audio.sample_rate,
        audio.num_samples,
        times,
        accents,
        hold_spans if holds else [],
        click_db=click_db,
        hold_db=hold_db,
    )
    out = Path(out) if out else chart_path.parent / f"audition_{c['id']}.flac"
    return write_mix(out, audio, clicks, mode, music_db)


def overlay(
    sample_rate: int,
    num_samples: int,
    starts,
    accents,
    holds: list[tuple[int, int]],
    click_db: float = -6.0,
    hold_db: float = -20.0,
) -> np.ndarray:
    """The click track (float64, num_samples): a click at each start sample (accented where
    `accents` says), and for each (start, end) hold a tone from start to end with a release
    tick at end. Starts outside the audio are skipped; tones are cut at the end of the audio.
    Shared by the chart and the package audition, so both sound the same."""
    sr = sample_rate
    track = np.zeros(num_samples)
    for s, acc in zip(starts, accents, strict=True):
        k = click(sr, acc)
        if 0 <= s < len(track):
            end = min(len(track), s + len(k))
            track[s:end] += k[: end - s]
    clicks = track * 10 ** (click_db / 20)
    if holds:
        sustain = np.zeros(num_samples)
        for s, e in holds:
            e = min(len(sustain), e)
            if 0 <= s < e:
                sustain[s:e] += hold_tone(sr, e - s) * 10 ** (hold_db / 20)
                tick = release_tick(sr)[: len(sustain) - e]
                sustain[e : e + len(tick)] += tick * 10 ** (click_db / 20)
        clicks = clicks + sustain
    return clicks


def write_mix(
    out: Path, audio: audio_io.CanonicalAudio, clicks: np.ndarray, mode: str, music_db: float
) -> Path:
    """Mix the click track with the canonical audio (mix) or put music left, clicks right
    (split), and write 16-bit FLAC."""
    music = audio.float() * 10 ** (music_db / 20)
    if mode == "split":
        mixed = np.stack([music.mean(axis=1), clicks], axis=1)
    elif mode == "mix":
        mixed = music + clicks[:, None]
    else:
        raise ValueError("mode must be 'mix' or 'split'")
    out = Path(out)
    audio_io.write_flac16(out, np.clip(mixed, -1.0, 1.0), audio.sample_rate)
    return out
