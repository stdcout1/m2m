"""Stage 1 helpers shared by every separator: energy flags, input loudness, resampling.

Energy flags (tracks/S-separation-timing.md, "Per-stem energy flags"). A separator never
returns true silence for an instrument the song lacks: it returns bleed. A drum stem from
a drumless song sits about 25 to 40 dB under the mixture and is active nowhere, but it can
be far above any absolute floor. So a stem is flagged by three tests, all against the
mixture it came from:

- `rms_dbfs` above STEM_ENERGY_FLOOR_DBFS (absolute: catches true zeros, e.g. oracle stems);
- `rel_db`, the stem's power relative to the mixture's, above REL_FLOOR_DB;
- `active_fraction`, the share of non-silent 100 ms frames in which the stem is within
  ACTIVE_WITHIN_DB of the mixture, above ACTIVE_FLOOR.

The thresholds were set from measured bleed (docs/tracks/S.md, "Energy flags").

Loudness: a separator's input copy is gain-normalised to a target integrated loudness
(stage 0 measures it), never the canonical file. The gain is undone on the stems, so stems
stay at the mixture's scale and sum to it approximately. Gain is a scalar: it cannot move time.

Resampling: separators run at 44.1 kHz. `resample` uses scipy's polyphase filter, which is
linear phase and compensates its own delay, so sample n of the output sits at time
n / rate_out exactly. Its residual timing effect is part of what calibration measures.
"""

from __future__ import annotations

from fractions import Fraction

import numpy as np
from scipy.signal import resample_poly

STEM_ENERGY_FLOOR_DBFS = -60.0
REL_FLOOR_DB = -24.0
ACTIVE_WITHIN_DB = 12.0
ACTIVE_FLOOR = 0.05
FRAME_S = 0.1
SILENT_MIX_DBFS = -50.0


def _db(power: float | np.ndarray) -> float | np.ndarray:
    return 10.0 * np.log10(np.maximum(power, 1e-20))


def frame_power(x: np.ndarray, frame: int) -> np.ndarray:
    n = len(x) // frame
    if n == 0:
        return np.array([float(np.mean(x**2))]) if len(x) else np.zeros(1)
    return (x[: n * frame].reshape(n, frame) ** 2).mean(axis=1)


def stem_energy(stem_mono: np.ndarray, mix_mono: np.ndarray, sample_rate: int) -> dict:
    """Energy record for one stem (float mono, same length as the mixture)."""
    frame = max(1, round(FRAME_S * sample_rate))
    p_stem = float(np.mean(stem_mono**2)) if len(stem_mono) else 0.0
    p_mix = float(np.mean(mix_mono**2)) if len(mix_mono) else 0.0
    rms_dbfs = float(_db(p_stem)) if p_stem > 0 else -200.0
    rel_db = float(_db(p_stem) - _db(p_mix)) if p_stem > 0 and p_mix > 0 else -200.0
    fs, fm = frame_power(stem_mono, frame), frame_power(mix_mono, frame)
    loud = _db(fm) > SILENT_MIX_DBFS
    active = loud & (_db(fs) > _db(fm) - ACTIVE_WITHIN_DB)
    active_fraction = float(active.sum() / loud.sum()) if loud.any() else 0.0
    reasons = []
    if rms_dbfs <= STEM_ENERGY_FLOOR_DBFS:
        reasons.append(f"rms {rms_dbfs:.0f} dBFS <= {STEM_ENERGY_FLOOR_DBFS:.0f}")
    if rel_db <= REL_FLOOR_DB:
        reasons.append(f"{rel_db:.1f} dB under the mixture (floor {REL_FLOOR_DB:.0f})")
    if active_fraction <= ACTIVE_FLOOR:
        reasons.append(
            f"active in {100 * active_fraction:.1f}% of frames (floor {100 * ACTIVE_FLOOR:.0f}%)"
        )
    return {
        "rms_dbfs": rms_dbfs,
        "peak_dbfs": float(20 * np.log10(max(np.abs(stem_mono).max(initial=0.0), 1e-10))),
        "rel_db": rel_db,
        "active_fraction": active_fraction,
        "energy": not reasons,
        "weak_reasons": reasons,
    }


def input_gain_db(
    loudness: dict | None, peak: float, target_lufs: float | None, peak_ceiling_dbfs: float = -1.0
) -> float:
    """Gain for the separator's input copy: towards target_lufs, never pushing the sample
    peak above peak_ceiling_dbfs. 0 when loudness is unknown or normalisation is off."""
    if target_lufs is None or not loudness or loudness.get("integrated_lufs") is None:
        return 0.0
    gain = target_lufs - float(loudness["integrated_lufs"])
    if peak > 0:
        gain = min(gain, peak_ceiling_dbfs - 20 * np.log10(peak))
    return float(gain)


def resample(x: np.ndarray, rate_in: int, rate_out: int, n_out: int | None = None) -> np.ndarray:
    """Polyphase resampling along axis 0; exact length n_out when given (trim or zero-pad)."""
    if rate_in != rate_out:
        r = Fraction(rate_out, rate_in)
        x = resample_poly(x, r.numerator, r.denominator, axis=0)
    if n_out is not None:
        if len(x) >= n_out:
            x = x[:n_out]
        else:
            pad = [(0, n_out - len(x))] + [(0, 0)] * (x.ndim - 1)
            x = np.pad(x, pad)
    return x
