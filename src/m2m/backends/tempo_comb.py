"""Trivial tempo backends: comb-filter tempo, user override, oracle.

`comb` is the Phase 0 floor (and track T's `dsp_comb` starting point): onset envelope ->
autocorrelation for the period -> Fourier coherence over onset peaks for a fine period and
the phase -> downbeat phase from low-band onset strength. Constant tempo, one time
signature, beat 0 on the first downbeat at or after the first strong onset.
"""

from __future__ import annotations

from fractions import Fraction
from pathlib import Path

import numpy as np
from scipy.ndimage import uniform_filter1d

from m2m import dsp
from m2m.jsonio import read_json
from m2m.stages import BackendInfo, StageInputs, TempoBackend, load_bias, register
from m2m.timebase import fraction_to_beat


def tempo_map_from_grid(
    beat0_sample: float,
    period_samples: float | Fraction,
    n_beats: int,
    beats_per_bar: int,
    confidence: float | None = None,
    warnings: list[str] | None = None,
    sample_rate: int = 44100,
) -> dict:
    """A two-anchor constant-tempo map: beat 0 at beat0_sample, beat n_beats one span later.
    Anchor samples are integers; the derived period is exact to half a sample over n_beats."""
    n_beats = max(int(n_beats), 1)
    s0 = int(round(beat0_sample))
    s1 = int(round(Fraction(beat0_sample) + n_beats * Fraction(period_samples)))
    bpm = 60 * sample_rate * n_beats / (s1 - s0)
    tm = {
        "kind": "piecewise_constant",
        "anchors": [
            {"beat": [0, 0, 1], "sample": s0, "display_bpm": f"{bpm:.3f}"},
            {"beat": fraction_to_beat(Fraction(n_beats)), "sample": s1},
        ],
        "time_signatures": [{"beat": [0, 0, 1], "numerator": int(beats_per_bar), "denominator": 4}],
    }
    if confidence is not None:
        tm["confidence"] = float(min(1.0, max(0.0, confidence)))
    tm["warnings"] = list(warnings or [])
    return tm


def comb_estimate(
    x: np.ndarray,
    sr: int,
    params: dict,
    fixed_period: float | None = None,
    fixed_beat0: float | None = None,
) -> dict:
    hop = max(1, round(sr * params["hop_ms"] / 1000.0))
    env = dsp.spectral_flux(x, params["n_fft"], hop)
    v = env.values
    # Remove the slow trend so loud sections do not dominate the periodicity.
    v = np.maximum(v - uniform_filter1d(v, size=max(3, round(sr / hop)), mode="nearest"), 0.0)
    if not np.any(v > 0):
        raise ValueError("no onsets: cannot estimate a tempo")

    if fixed_period is None:
        n = len(v)
        spec = np.fft.rfft(v - v.mean(), 2 * n)
        acf = np.fft.irfft(np.abs(spec) ** 2)[:n]
        lag_min = max(2, int(np.floor(60 * sr / (params["max_bpm"] * hop))))
        lag_max = min(n - 2, int(np.ceil(60 * sr / (params["min_bpm"] * hop))))
        lags = np.arange(lag_min, lag_max + 1)
        bpms = 60 * sr / (lags * hop)
        prior = np.exp(-0.5 * (np.log2(bpms / params["prior_bpm"]) / params["prior_octaves"]) ** 2)
        score = acf[lags] * prior
        k = int(np.argmax(score))
        lag = float(lags[k])
        if 0 < k < len(lags) - 1:
            a, b, c = score[k - 1], score[k], score[k + 1]
            denom = a - 2 * b + c
            if denom < 0:
                lag += 0.5 * (a - c) / denom
        period0 = lag * hop
    else:
        period0 = float(fixed_period)

    # Fine period and phase: maximise the coherence of onset peaks at period P.
    peaks = dsp.pick_peaks(
        env, min_distance=max(1, round(0.03 * sr / hop)), mean_radius=max(1, round(0.1 * sr / hop))
    )
    t = np.array([env.sample_of(p.frame) for p in peaks], dtype=np.float64)
    w = np.array([p.prominence for p in peaks], dtype=np.float64)
    w = np.maximum(w, 0.0)
    if fixed_period is None:
        grid = period0 * (1.0 + np.linspace(-0.02, 0.02, 4001))
    else:
        grid = np.array([period0])
    best = (-1.0, period0, 0.0)
    for start in range(0, len(grid), 500):
        P = grid[start : start + 500, None]
        c = (w[None, :] * np.exp(2j * np.pi * t[None, :] / P)).sum(axis=1)
        mag = np.abs(c)
        i = int(np.argmax(mag))
        if mag[i] > best[0]:
            best = (float(mag[i]), float(P[i, 0]), float(np.angle(c[i])))
    coherence, period, angle = best
    coherence /= max(w.sum(), 1e-12)
    phase = (angle / (2 * np.pi)) * period % period  # a beat falls at phase + k * period

    # Downbeat phase from low-band onset strength at beat positions.
    bpb = int(params["beats_per_bar"])
    low = dsp.spectral_flux(
        x, params["n_fft"], hop, band=(1, max(2, dsp.bin_of(200.0, params["n_fft"], sr)))
    )
    first_onset = float(t[np.argmax(w > 0.1 * w.max())]) if len(t) else 0.0
    if fixed_beat0 is None:
        k0 = int(np.ceil((first_onset - phase - 0.25 * period) / period))
        beats = phase + period * np.arange(k0, k0 + int((len(x) - phase) / period) + 1)
        beats = beats[(beats >= 0) & (beats < len(x))]
        strength = low.at_samples(beats)
        scores = [float(strength[p::bpb].sum()) for p in range(bpb)]
        down = int(np.argmax(scores))
        beat0 = float(beats[down]) if len(beats) > down else phase
    else:
        beat0, scores, down = float(fixed_beat0), [], 0
    n_beats = int((len(x) - 1 - beat0) // period)
    return {
        "period_samples": period,
        "bpm": 60.0 * sr / period,
        "beat0_sample": beat0,
        "n_beats": max(n_beats, 1),
        "coherence": float(coherence),
        "downbeat_scores": scores,
        "beats_per_bar": bpb,
        "envelope": {"kind": "spectral_flux", "n_fft": params["n_fft"], "hop": hop},
        "n_onset_peaks": len(peaks),
    }


COMB_DEFAULTS = {
    "hop_ms": 5.0,
    "n_fft": 2048,
    "min_bpm": 60.0,
    "max_bpm": 200.0,
    "prior_bpm": 120.0,
    "prior_octaves": 1.0,
    "beats_per_bar": 4,
}


@register
class CombTempo(TempoBackend):
    key = "comb"
    info = BackendInfo(
        name="comb-filter tempo (autocorrelation + Fourier coherence)",
        version="0.1.0",
        role="tempo map",
        license="MIT",
        license_class="permissive",
        measures_time=True,
    )
    defaults = COMB_DEFAULTS

    def estimate(self, inp: StageInputs, out_dir: Path) -> tuple[dict, dict]:
        sr = inp.audio.sample_rate
        est = comb_estimate(inp.audio.mono(), sr, self.params)
        warnings = []
        if est["coherence"] < 0.3:
            warnings.append(f"low beat coherence {est['coherence']:.2f}")
        tm = tempo_map_from_grid(
            est["beat0_sample"],
            est["period_samples"],
            est["n_beats"],
            est["beats_per_bar"],
            est["coherence"],
            warnings,
            sr,
        )
        beats = est["beat0_sample"] + est["period_samples"] * np.arange(-8, est["n_beats"] + 1)
        est["beats_samples"] = [float(b) for b in beats if 0 <= b < inp.audio.num_samples]
        return est, tm


@register
class OverrideTempo(TempoBackend):
    """User-supplied tempo: a full tempo map, or a BPM and/or an offset (handoff, stage 2).

    - tempo_map: path to a tempo_map object or to a chart document; used as is.
    - bpm and offset: an exact constant grid (bpm is parsed as an exact decimal).
    - bpm only: the comb backend finds the phase at that period; comb's calibrated bias is
      subtracted here, because the pipeline treats user values as exact.
    - offset only: the comb backend finds the period; beat 0 is at the offset.
    """

    key = "override"
    info = BackendInfo(
        name="user-supplied tempo",
        version="0.1.0",
        role="tempo map (manual override)",
        license="MIT",
        license_class="permissive",
        measures_time=False,
    )
    defaults = {
        "tempo_map": None,
        "bpm": None,
        "offset_ms": None,
        "offset_sample": None,
        "beats_per_bar": 4,
        "comb": {},
    }

    def estimate(self, inp: StageInputs, out_dir: Path) -> tuple[dict, dict]:
        p = self.params
        sr, n = inp.audio.sample_rate, inp.audio.num_samples
        if p["tempo_map"]:
            doc = read_json(p["tempo_map"])
            tm = doc.get("tempo_map", doc)
            return {"source": str(p["tempo_map"])}, tm
        offset = None
        if p["offset_sample"] is not None:
            offset = Fraction(int(p["offset_sample"]))
        elif p["offset_ms"] is not None:
            offset = Fraction(str(p["offset_ms"])) * sr / 1000
        period = 60 * sr / Fraction(str(p["bpm"])) if p["bpm"] is not None else None
        bpb = int(p["beats_per_bar"])
        info: dict = {"bpm": p["bpm"], "offset_sample": None if offset is None else float(offset)}
        if period is None or offset is None:
            comb_params = {**COMB_DEFAULTS, **p["comb"], "beats_per_bar": bpb}
            est = comb_estimate(
                inp.audio.mono(),
                sr,
                comb_params,
                fixed_period=None if period is None else float(period),
                fixed_beat0=None if offset is None else float(offset),
            )
            info["comb"] = est
            if period is None:
                period = Fraction(est["period_samples"])
            if offset is None:
                bias = load_bias("tempo.comb", CombTempo.info.version)
                offset = Fraction(est["beat0_sample"]) - bias.samples(sr)
                info["comb_bias_ms"] = bias.bias_ms
        n_beats = int((n - 1 - offset) // period)
        tm = tempo_map_from_grid(offset, period, n_beats, bpb, 1.0, [], sr)
        return info, tm


@register
class OracleTempo(TempoBackend):
    """The ground-truth tempo map of a Tier A case."""

    key = "oracle"
    uses_truth = True
    info = BackendInfo(
        name="ground truth tempo map",
        version="0.1.0",
        role="tempo map (oracle)",
        license="MIT",
        license_class="permissive",
    )

    def estimate(self, inp: StageInputs, out_dir: Path) -> tuple[dict, dict]:
        if inp.truth is None:
            raise ValueError("tempo.oracle needs ground truth (--truth)")
        return {"source": "truth"}, inp.truth["tempo_map"]
