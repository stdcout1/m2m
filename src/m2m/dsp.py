"""Small DSP toolkit shared by the trivial Phase 0 backends.

Conventions, stated once so nobody has to guess (handoff, rule 2):
- An `Envelope` is a frame-rate signal whose frame i sits at sample `offset + i * hop` of the
  canonical audio. `stft` frames are centred: frame i covers samples
  [i*hop - n_fft//2, i*hop + n_fft//2), zero-padded at the edges, so offset = 0.
- These conventions are bookkeeping only. A detector's real timing bias (where on an attack
  its peaks land) is measured by the calibration harness (m2m.bench.calibrate) and stored,
  never derived from the numbers above.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from scipy.ndimage import maximum_filter1d, uniform_filter1d


@dataclass(frozen=True)
class Envelope:
    values: np.ndarray  # float64, one value per frame
    hop: int  # samples per frame
    offset: int = 0  # sample position of frame 0

    def sample_of(self, frame: float | np.ndarray) -> np.ndarray:
        return self.offset + np.asarray(frame, dtype=np.float64) * self.hop

    def frame_of(self, sample: float | np.ndarray) -> np.ndarray:
        return (np.asarray(sample, dtype=np.float64) - self.offset) / self.hop

    def at_samples(self, samples: np.ndarray) -> np.ndarray:
        """Linear interpolation of the envelope at (fractional) sample positions; 0 outside."""
        f = self.frame_of(samples)
        return np.interp(f, np.arange(len(self.values)), self.values, left=0.0, right=0.0)


def stft_mag(x: np.ndarray, n_fft: int, hop: int, chunk_frames: int = 2048) -> np.ndarray:
    """Magnitude STFT, Hann window, centred frames (frame i centred on sample i*hop)."""
    pad = n_fft // 2
    xp = np.pad(np.asarray(x, dtype=np.float64), (pad, pad + n_fft))
    n_frames = 1 + len(x) // hop
    view = sliding_window_view(xp, n_fft)[::hop][:n_frames]
    window = np.hanning(n_fft + 1)[:-1]  # periodic Hann
    out = np.empty((n_frames, n_fft // 2 + 1), dtype=np.float64)
    for start in range(0, n_frames, chunk_frames):
        block = view[start : start + chunk_frames] * window
        out[start : start + chunk_frames] = np.abs(np.fft.rfft(block, axis=1))
    return out


def spectral_flux(
    x: np.ndarray,
    n_fft: int,
    hop: int,
    *,
    log_gain: float = 100.0,
    max_bins: int = 3,
    band: tuple[int, int] | None = None,
) -> Envelope:
    """SuperFlux-style onset strength: log magnitude, half-wave rectified frame difference,
    with a maximum filter over frequency on the previous frame to suppress vibrato.

    flux[i] compares frame i with frame i-1, and is stored at frame i.
    `band` limits the sum to an FFT bin range [lo, hi).
    """
    mag = stft_mag(x, n_fft, hop)
    if band is not None:
        mag = mag[:, band[0] : band[1]]
    s = np.log1p(log_gain * mag)
    ref = maximum_filter1d(s, size=max_bins, axis=1) if max_bins > 1 else s
    diff = np.zeros_like(s)
    diff[1:] = s[1:] - ref[:-1]
    flux = np.maximum(diff, 0.0).sum(axis=1)
    return Envelope(flux, hop, 0)


def bin_of(freq_hz: float, n_fft: int, sample_rate: int) -> int:
    return int(round(freq_hz * n_fft / sample_rate))


@dataclass(frozen=True)
class Peak:
    frame: float  # fractional frame (parabolic interpolation)
    height: float
    prominence: float  # height above the local mean used for thresholding


def pick_peaks(
    env: Envelope,
    *,
    min_distance: int,
    mean_radius: int,
    max_radius: int = 3,
    delta: float = 0.0,
    rel_threshold: float = 0.0,
    interpolate: bool = True,
) -> list[Peak]:
    """Local maxima above an adaptive threshold.

    A frame is a peak when it is the maximum within +-max_radius frames, exceeds the moving
    mean over +-mean_radius frames by `delta` plus `rel_threshold` times the envelope's
    99th percentile, and lies at least `min_distance` frames after the previous peak (the
    higher of two close peaks wins).
    """
    v = env.values
    if len(v) < 3:
        return []
    local_max = maximum_filter1d(v, size=2 * max_radius + 1, mode="constant", cval=-np.inf)
    local_mean = uniform_filter1d(v, size=2 * mean_radius + 1, mode="nearest")
    scale = float(np.percentile(v, 99)) if np.any(v > 0) else 1.0
    threshold = local_mean + delta + rel_threshold * scale
    cand = np.flatnonzero((v == local_max) & (v > threshold) & (v > 0))
    # Plateaus: keep the first frame of equal neighbours.
    cand = cand[(cand == 0) | (v[np.maximum(cand - 1, 0)] < v[cand])]

    # Enforce min_distance greedily by height (deterministic: ties by position).
    order = sorted(cand.tolist(), key=lambda i: (-v[i], i))
    taken: list[int] = []
    blocked = np.zeros(len(v), dtype=bool)
    for i in order:
        if blocked[i]:
            continue
        taken.append(i)
        blocked[max(0, i - min_distance + 1) : i + min_distance] = True
    taken.sort()

    peaks = []
    for i in taken:
        frame = float(i)
        if interpolate and 0 < i < len(v) - 1:
            a, b, c = v[i - 1], v[i], v[i + 1]
            denom = a - 2 * b + c
            if denom < 0:
                frame = i + 0.5 * (a - c) / denom
        peaks.append(Peak(frame, float(v[i]), float(v[i] - local_mean[i])))
    return peaks


def refine_peak(env: Envelope, sample: float, radius_samples: float) -> tuple[float, float] | None:
    """Envelope maximum within +-radius of `sample`, with parabolic interpolation.

    Returns (refined_sample, prominence in [0, 1]) or None when the window holds no peak
    (monotonic envelope, or outside the signal). Prominence is the peak height relative to
    the window's minimum, divided by the peak height.
    """
    v = env.values
    lo = int(np.floor(env.frame_of(sample - radius_samples)))
    hi = int(np.ceil(env.frame_of(sample + radius_samples)))
    lo, hi = max(lo, 0), min(hi, len(v) - 1)
    if hi - lo < 2:
        return None
    window = v[lo : hi + 1]
    k = int(np.argmax(window))
    i = lo + k
    if window[k] <= 0 or k == 0 or k == len(window) - 1:
        return None  # rising or falling through the whole window: no peak to trust
    a, b, c = v[i - 1], v[i], v[i + 1]
    denom = a - 2 * b + c
    frame = i + (0.5 * (a - c) / denom if denom < 0 else 0.0)
    prominence = float((b - window.min()) / b) if b > 0 else 0.0
    return float(env.sample_of(frame)), prominence


def band_energy_frames(
    x: np.ndarray, n_fft: int, hop: int, sample_rate: int, n_bands: int = 12
) -> np.ndarray:
    """Log energy in log-spaced bands from 40 Hz to Nyquist; shape (frames, n_bands)."""
    mag = stft_mag(x, n_fft, hop)
    freqs = np.fft.rfftfreq(n_fft, 1.0 / sample_rate)
    edges = np.geomspace(40.0, sample_rate / 2, n_bands + 1)
    out = np.empty((mag.shape[0], n_bands))
    power = mag**2
    for b in range(n_bands):
        sel = (freqs >= edges[b]) & (freqs < edges[b + 1])
        out[:, b] = np.log10(power[:, sel].sum(axis=1) + 1e-10) if sel.any() else -10.0
    return out
