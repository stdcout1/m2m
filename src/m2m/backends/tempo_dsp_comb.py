"""Track T `dsp_comb`: a tempo map with no neural model (tracks/T-tempo-sync.md).

The floor, and a cross-check for the neural tracker's octave choice:

1. Onset envelope: spectral flux at a 10 ms hop, slow trend removed.
2. Global period: autocorrelation, enhanced by its own multiples
   (H(L) = sum_m A(mL) / m for m = 1..4), times a log-normal tempo prior; parabolic
   interpolation. (Equal weights, which favour the faster level, broke song_44 on Tier A.)
3. Beats: dynamic-programming beat tracking (Ellis 2007) at that period; the transition cost
   (log interval ratio squared) lets the beats follow moderate tempo changes.
4. From there on the same m2m.tempofit steps as the Beat This! backends: indices, piecewise
   fit, refinement on the 1 ms envelope, simple-BPM test, then metre and downbeat phase from
   the loudness accent and low-band (kick) onset strength, beat 0 after the music starts.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from scipy.ndimage import uniform_filter1d

from m2m import tempofit
from m2m.stages import BackendInfo, StageInputs, TempoBackend, register

DSP_DEFAULTS = {
    **tempofit.FIT_DEFAULTS,
    "accent_weight": 1.5,
    "accent_margin_db": 3.0,
    "lowband_weight": 1.0,
    "lowband_hz": [30.0, 200.0],
    "sigma_floor_ms": 3.0,  # 10 ms frames: 10 / sqrt(12) ms
    "dp_hop_ms": 10.0,
    "dp_win_ms": 46.0,
    "min_bpm": 60.0,
    "max_bpm": 200.0,
    "prior_bpm": 120.0,
    "prior_octaves": 1.0,
    "tightness": 100.0,
    "harmonics": "inverse",  # inverse | equal: weights of A(mL) in the enhanced autocorrelation
    "envelope_hop_ms": 1.0,
    "envelope_win_ms": 11.6,
}


def acf_period(v: np.ndarray, hop: int, sr: int, p: dict) -> tuple[float, dict]:
    """Beat period in samples from the enhanced, prior-weighted autocorrelation."""
    n = len(v)
    spec = np.fft.rfft(v - v.mean(), 2 * n)
    acf = np.fft.irfft(np.abs(spec) ** 2)[:n]
    acf = acf / max(acf[0], 1e-12)
    lag_min = max(2, int(np.floor(60 * sr / (p["max_bpm"] * hop))))
    lag_max = min(n // 4 - 1, int(np.ceil(60 * sr / (p["min_bpm"] * hop))))
    lags = np.arange(lag_min, lag_max + 1)

    def a_at(lag_f):
        return np.interp(lag_f, np.arange(n), acf, right=0.0)

    weight = (lambda m: 1.0) if p["harmonics"] == "equal" else (lambda m: 1.0 / m)
    enhanced = sum(a_at(m * lags.astype(float)) * weight(m) for m in range(1, 5))
    bpms = 60 * sr / (lags * hop)
    prior = np.exp(-0.5 * (np.log2(bpms / p["prior_bpm"]) / p["prior_octaves"]) ** 2)
    score = enhanced * prior
    k = int(np.argmax(score))
    lag = float(lags[k])
    if 0 < k < len(lags) - 1:
        a, b, c = score[k - 1], score[k], score[k + 1]
        den = a - 2 * b + c
        if den < 0:
            lag += 0.5 * (a - c) / den
    top = np.argsort(score)[::-1][:5]
    return lag * hop, {
        "acf_bpm": 60 * sr / (lag * hop),
        "candidates_bpm": [float(bpms[i]) for i in top],
        "candidates_score": [float(score[i]) for i in top],
    }


def dp_beats(o: np.ndarray, period: float, tightness: float) -> np.ndarray:
    """Ellis (2007) dynamic-programming beat tracker on a frame-rate onset strength.
    Returns beat frames (integers)."""
    n = len(o)
    score = o.astype(np.float64).copy()
    back = np.full(n, -1, dtype=np.int64)
    lo_off, hi_off = int(round(2 * period)), max(1, int(round(period / 2)))
    for t in range(hi_off, n):
        a = max(0, t - lo_off)
        b = t - hi_off
        if b < a:
            continue
        cand = np.arange(a, b + 1)
        tx = -tightness * np.log((t - cand) / period) ** 2
        v = score[a : b + 1] + tx
        j = int(np.argmax(v))
        if v[j] > 0:
            score[t] += v[j]
            back[t] = cand[j]
    # end on the best local maximum within the last period
    tail = max(0, n - int(round(period)))
    t = tail + int(np.argmax(score[tail:]))
    beats = []
    while t >= 0:
        beats.append(t)
        t = int(back[t])
    return np.asarray(beats[::-1])


@register
class DspCombTempo(TempoBackend):
    key = "dsp_comb"
    info = BackendInfo(
        name="DSP tempo: enhanced autocorrelation + DP beats + piecewise LSQ + envelope refinement",
        version="0.1.0",
        role="tempo map",
        license="MIT",
        license_class="permissive",
        measures_time=True,
    )
    defaults = DSP_DEFAULTS

    def code_files(self) -> list[Path]:
        return sorted({*super().code_files(), Path(tempofit.__file__)})

    def estimate(self, inp: StageInputs, out_dir: Path) -> tuple[dict, dict]:
        p = self.params
        sr, n = inp.audio.sample_rate, inp.audio.num_samples
        x = inp.audio.mono()
        coarse = tempofit.flux_envelope(x, sr, p["dp_hop_ms"], p["dp_win_ms"])
        hop = coarse.hop
        v = coarse.values
        v = np.maximum(v - uniform_filter1d(v, size=max(3, round(sr / hop)), mode="nearest"), 0.0)
        if not np.any(v > 0):
            raise ValueError("no onsets: cannot estimate a tempo")
        period, acf_info = acf_period(v, hop, sr, p)
        o = v / (np.std(v) + 1e-12)
        frames = dp_beats(o, period / hop, p["tightness"])
        beats = frames * hop + coarse.offset
        env = tempofit.flux_envelope(x, sr, p["envelope_hop_ms"], p["envelope_win_ms"])
        loud = tempofit.loudness_db(x, sr)
        low = tempofit.flux_envelope(x, sr, 1.0, p["dp_win_ms"], band_hz=tuple(p["lowband_hz"]))

        def lowband(times: np.ndarray) -> np.ndarray:
            s = tempofit.beat_strengths(low, times, sr, p["onset_window_ms"])
            ref = float(np.percentile(s, 95)) if len(s) else 1.0
            return np.clip(s / max(ref, 1e-12), 0.0, 1.0)

        fit_p = {k: p[k] for k in tempofit.FIT_DEFAULTS}
        diag, tm = tempofit.fit_tempo_map(
            beats.astype(np.float64),
            sr,
            n,
            env,
            fit_p,
            downbeat_prob=None,
            loud=loud,
            extra_evidence=[(p["lowband_weight"], lowband)],
        )
        raw = {
            "tracker": {"kind": "dp_beats", "hop": int(hop), "tightness": p["tightness"]},
            "tempo": acf_info,
            "beats_s": [float(b) / sr for b in beats],
            "fit": diag,
        }
        from m2m.backends.tempo_beat_this import plain

        return plain(raw), tm
