"""Track E, version 2: hear the sustained events of a chart (long-note candidates).

    python scripts/track_e/hold_overlay.py OUT_DIR/chart.json [--min-beats 1] [--mode split]

Writes OUT_DIR/holds_<mode>.flac: the canonical audio with, for every event that carries
duration_samples (and at least --min-beats beats), m2m audition's click at its sample and a
quiet tone from there to its end. The tone's pitch names the stem (drums 330 Hz, bass 440,
other 660, vocals 880, others 550), so the ear can tell an 808 hold from a sung one. `split`
puts the music left and the tones right; `mix` overlays them. These are events, not chart
notes: which become holds is the selector's choice (track C).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from m2m import audio as audio_io  # noqa: E402
from m2m.audition import click  # noqa: E402
from m2m.jsonio import read_json  # noqa: E402
from m2m.timebase import TempoMap  # noqa: E402

TONE_HZ = {"drums": 330.0, "bass": 440.0, "other": 660.0, "vocals": 880.0}


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("chart")
    ap.add_argument("--min-beats", type=float, default=0.0)
    ap.add_argument("--mode", choices=("split", "mix"), default="split")
    ap.add_argument("--tone-db", type=float, default=-18.0)
    a = ap.parse_args()

    chart_path = Path(a.chart)
    chart = read_json(chart_path)
    audio = audio_io.load(chart_path.parent / chart["audio"]["canonical_file"])
    if audio_io.pcm_sha256(audio.pcm) != chart["audio"]["pcm_sha256"]:
        raise SystemExit("the audio does not match the chart's pcm_sha256")
    sr, n = audio.sample_rate, audio.num_samples
    tm = TempoMap(chart["tempo_map"]["anchors"])
    track = np.zeros(n)
    fade = int(0.01 * sr)
    count = 0
    for e in chart["events"]:
        d = e.get("duration_samples")
        if not d:
            continue
        s = e["sample"]
        if float(tm.beat_exact(s + d) - tm.beat_exact(s)) < a.min_beats:
            continue
        count += 1
        k = click(sr, accent=False)
        end = min(n, s + len(k))
        track[s:end] += k[: end - s]
        stop = min(n, s + d)
        t = np.arange(stop - s) / sr
        env = np.minimum(1.0, np.minimum(np.arange(stop - s), np.arange(stop - s)[::-1]) / fade)
        tone = np.sin(2 * np.pi * TONE_HZ.get(e["stem"], 550.0) * t) * env * 10 ** (a.tone_db / 20)
        track[s:stop] += tone
    music = audio.float() * 10 ** (-3.0 / 20)
    if a.mode == "split":
        mixed = np.stack([music.mean(axis=1), track], axis=1)
    else:
        mixed = music + track[:, None]
    out = chart_path.parent / f"holds_{a.mode}.flac"
    audio_io.write_flac16(out, np.clip(mixed, -1.0, 1.0), sr)
    print(f"{out}: {count} sustained events")


if __name__ == "__main__":
    main()
