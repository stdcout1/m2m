"""Check a chart's tempo map against its own audio, without ground truth (track T, Tier C).

    python -m m2m.tempo_check CHART [--click OUT.flac] [--json OUT.json]

The sync fingerprint (after nine-or-null): for every beat of the map, find the peak of the
1 ms onset envelope within +-window of the beat and record its lag. A map in sync has lags
that are tight and flat over the song; a BPM error tilts them (0.01 BPM at 150 BPM drifts
about 4 ms per minute); a wrong offset shifts them; a missed tempo change bends them.

Lags are measured to the envelope peak, which sits a few ms before a sound's first sample
(the spectral-flux bias, measured by `m2m calibrate`: about -4 ms on clicks). The report
gives the raw median, the drift per minute, the median per third of the song and the share
of beats with an onset near them. `--click` writes the canonical audio with a metronome on
the map (high click on bar lines) for judging the sync by ear.
"""

from __future__ import annotations

import argparse
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np

from m2m import audio as audio_io
from m2m import tempofit
from m2m.jsonio import read_json, write_json
from m2m.timebase import BarGrid, TempoMap


def beat_lags(tm: dict, x: np.ndarray, sr: int, window_ms: float = 40.0) -> dict:
    T = TempoMap(tm["anchors"])
    env = tempofit.flux_envelope(x, sr)
    first = int(np.ceil(float(T.beat_exact(0))))
    last = int(np.floor(float(T.beat_exact(len(x) - 1))))
    w = window_ms * sr / 1000.0
    ms = 1000.0 / sr
    rows = []
    for k in range(first, last + 1):
        s = T.grid_sample(Fraction(k))
        hit = tempofit_peak(env, s, w)
        if hit is not None:
            rows.append((k, s, (hit[0] - s) * ms, hit[1]))
    if not rows:
        return {"n_beats": last - first + 1, "n_with_onset": 0}
    k, s, lag, prom = (np.array(c, dtype=float) for c in zip(*rows, strict=True))
    strong = prom >= np.percentile(prom, 50)
    t_min = s / sr / 60.0
    sel = strong if strong.sum() >= 8 else np.ones(len(k), dtype=bool)
    slope, icpt = np.polyfit(t_min[sel], lag[sel], 1)
    thirds = np.array_split(np.arange(len(k)), 3)
    return {
        "n_beats": last - first + 1,
        "n_with_onset": len(k),
        "lag_ms_median": float(np.median(lag[sel])),
        "lag_ms_mad": float(np.median(np.abs(lag[sel] - np.median(lag[sel])))),
        "drift_ms_per_min": float(slope),
        "lag_ms_median_by_third": [
            float(np.median(lag[i][strong[i]])) if strong[i].any() else None for i in thirds
        ],
        "window_ms": window_ms,
        "_lags": lag,
        "_times_s": s / sr,
    }


def tempofit_peak(env, s: float, w: float):
    """Envelope maximum within +-w of s and its prominence (peak minus window minimum)."""
    v = env.values
    a = int(max(0, np.floor(env.frame_of(s - w))))
    b = int(min(len(v) - 1, np.ceil(env.frame_of(s + w))))
    if b - a < 3:
        return None
    seg = v[a : b + 1]
    i = int(np.argmax(seg))
    if seg[i] <= 0:
        return None
    return float(env.sample_of(a + i)), float(seg[i] - seg.min())


def click_track(tm: dict, n: int, sr: int) -> np.ndarray:
    T = TempoMap(tm["anchors"])
    bars = BarGrid(tm["time_signatures"])
    out = np.zeros(n)
    m = int(0.025 * sr)
    t = np.arange(m) / sr
    ramp = np.minimum(1.0, np.arange(m) / max(1, int(0.0003 * sr)))
    first = int(np.ceil(float(T.beat_exact(0))))
    last = int(np.floor(float(T.beat_exact(n - 1))))
    for k in range(first, last + 1):
        s = T.grid_sample(Fraction(k))
        acc = bars.is_bar_line(Fraction(k))
        c = np.sin(2 * np.pi * (2400.0 if acc else 1600.0) * t) * np.exp(-t / 0.005) * ramp
        if 0 <= s < n:
            e = min(n, s + m)
            out[s:e] += c[: e - s] * (1.0 if acc else 0.7)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("chart")
    ap.add_argument("--click", help="write the audio with a metronome on the map here (FLAC)")
    ap.add_argument("--json", help="write the report here")
    ap.add_argument("--window-ms", type=float, default=40.0)
    a = ap.parse_args(argv)
    path = Path(a.chart)
    chart = read_json(path)
    au = audio_io.load(path.parent / chart["audio"]["canonical_file"])
    tm = chart["tempo_map"]
    rep = beat_lags(tm, au.mono(), au.sample_rate, a.window_ms)
    T = TempoMap(tm["anchors"])
    rep["tempo_map"] = {
        "kind": tm["kind"],
        "n_anchors": len(tm["anchors"]),
        "bpm": [float(T.segment_bpm(i, au.sample_rate)) for i in range(min(T.num_segments, 8))],
        "beat0_s": T.grid_sample(Fraction(0)) / au.sample_rate,
        "beats_per_bar": tm["time_signatures"][0]["numerator"],
    }
    public = {k: v for k, v in rep.items() if not k.startswith("_")}
    for k, v in public.items():
        print(f"{k}: {v}")
    if a.json:
        write_json(Path(a.json), public)
    if a.click:
        mix = au.float() * 10 ** (-3 / 20) + click_track(tm, au.num_samples, au.sample_rate)[
            :, None
        ] * 10 ** (-6 / 20)
        audio_io.write_flac16(Path(a.click), np.clip(mix, -1.0, 1.0), au.sample_rate)
        print(f"metronome render: {a.click}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
