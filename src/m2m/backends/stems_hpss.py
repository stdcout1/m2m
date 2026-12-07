"""Harmonic-percussive separation (Fitzgerald 2010): the cheap, model-free control for track S.

Median filtering of the magnitude STFT: along time gives the harmonic estimate, along
frequency the percussive one; soft (Wiener-style) masks split each channel's complex STFT,
and the inverse STFT is sample-exact with the forward one (scipy, Hann, 75 % overlap,
zero-padded boundaries), so the stems are aligned with the canonical audio by construction.

Stems: percussive -> "drums", harmonic -> "other". HPSS has no notion of bass or vocals.
`emit` chooses which are written. Time nothing on the harmonic stem: its mask needs
continuity along time (a median over kernel_h frames, about 360 ms), so the first frames of
every note go to the percussive stem and the harmonic onset builds up late (track S measured
flux onsets on it a median 33 ms late; docs/tracks/S.md).
HPSS is scale-invariant (the masks are ratios of median-filtered magnitudes), so loudness
normalisation of the input would change nothing and is not done.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from scipy.ndimage import median_filter
from scipy.signal import istft, stft

from m2m.audio import write_flac16
from m2m.jsonio import write_json
from m2m.stages import BackendInfo, StageInputs, StemsBackend, register


def hpss_channel(
    x: np.ndarray, n_fft: int, hop: int, kernel_h: int, kernel_p: int, power: float, margin: float
) -> tuple[np.ndarray, np.ndarray]:
    """(harmonic, percussive) time signals for one channel, each exactly len(x) samples."""
    kw = {"fs": 1.0, "window": "hann", "nperseg": n_fft, "noverlap": n_fft - hop}
    _, _, Z = stft(x, boundary="zeros", padded=True, **kw)
    mag = np.abs(Z).astype(np.float32)
    H = median_filter(mag, size=(1, kernel_h), mode="reflect")  # along time
    P = median_filter(mag, size=(kernel_p, 1), mode="reflect")  # along frequency
    Hp, Pp = (H * margin) ** power, (P * margin) ** power
    total = Hp + Pp
    eps = np.finfo(np.float32).tiny
    mask_p = np.where(total > eps, Pp / np.maximum(total, eps), 0.5)
    out = []
    for m in (1.0 - mask_p, mask_p):
        _, y = istft(Z * m, boundary=True, **kw)
        y = y[: len(x)]
        if len(y) < len(x):
            y = np.pad(y, (0, len(x) - len(y)))
        out.append(y)
    return out[0], out[1]


@register
class HPSSStems(StemsBackend):
    key = "hpss"
    info = BackendInfo(
        name="median-filter HPSS",
        version="0.1.0",
        role="stems (percussive -> drums, harmonic -> other)",
        license="MIT",
        license_class="permissive",
        measures_time=True,
        notes="Fitzgerald, 'Harmonic/percussive separation using median filtering', DAFx 2010. "
        "Implemented here with scipy; no weights.",
    )
    defaults = {
        "n_fft": 2048,
        "hop": 512,
        "kernel_h": 31,
        "kernel_p": 31,
        "power": 2.0,
        "margin": 1.0,
        "emit": ["drums", "other"],
    }

    def separate(self, inp: StageInputs, out_dir: Path) -> dict[str, str]:
        p = self.params
        x = inp.audio.float()
        harm = np.zeros_like(x)
        perc = np.zeros_like(x)
        for ch in range(x.shape[1]):
            harm[:, ch], perc[:, ch] = hpss_channel(
                x[:, ch],
                p["n_fft"],
                p["hop"],
                p["kernel_h"],
                p["kernel_p"],
                p["power"],
                p["margin"],
            )
        signals = {"drums": perc, "other": harm}
        emit = list(p["emit"])
        if not emit or set(emit) - set(signals):
            raise ValueError(f"stems.hpss: emit must be a non-empty subset of {sorted(signals)}")
        for name in emit:
            write_flac16(out_dir / f"{name}.flac", signals[name], inp.audio.sample_rate)
        write_json(
            out_dir / "separation.json",
            {
                "separator": {
                    "input_gain_db": 0.0,
                    "clipped_samples": {n: int(np.sum(np.abs(signals[n]) >= 1.0)) for n in emit},
                }
            },
        )
        return {name: f"{name}.flac" for name in emit}
