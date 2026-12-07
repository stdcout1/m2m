"""Stage 1 energy flags: which stems later stages see (tracks/S-separation-timing.md).

A separator never returns true silence for an instrument the song lacks: it returns bleed,
25 to 50 dB under the mixture and active nowhere. A real stem can also be far under the
mixture in full-band power: in an 808-heavy song the drum stem (hi-hats, snares; the 808
goes to the bass stem) is 24 dB under the mixture full band but within 6 dB of it above
2 kHz. So the level and activity tests are taken per band, and a stem passes where it
carries its share of the mixture in any band that matters:

- `rms_dbfs` above STEM_ENERGY_FLOOR_DBFS (absolute: catches true zeros, e.g. oracle stems);
- `best_band_rel_db`: the stem's power relative to the mixture's in each of BANDS_HZ (only
  bands holding at least BAND_SHARE_MIN of the mixture's power), the best one above
  REL_FLOOR_DB;
- `active_fraction`: the share of non-silent 100 ms frames (mixture above SILENT_MIX_DBFS)
  in which, in some band within BAND_MATTERS_DB of the mixture's full-band power in that
  frame, the stem is within ACTIVE_WITHIN_DB of the mixture; above ACTIVE_FLOOR.

`rel_db` (full band) is kept in the record for reference. Thresholds and their margins are
measured in docs/tracks/S.md, "Energy flags".

This supersedes `separation.stem_energy` (full band only), which stays in `separation.py`
because that file is part of the stems cache key: changing it would re-run every cached
separation. The pipeline computes these flags after the cached separation, from the stem
files, and folds them into the key it passes downstream.
"""

from __future__ import annotations

import numpy as np

VERSION = "0.2.0"  # 0.1.0: separation.stem_energy, full band
STEM_ENERGY_FLOOR_DBFS = -60.0
REL_FLOOR_DB = -24.0
ACTIVE_WITHIN_DB = 12.0
ACTIVE_FLOOR = 0.05
FRAME_S = 0.1
SILENT_MIX_DBFS = -50.0
BANDS_HZ = ((0.0, 150.0), (150.0, 2000.0), (2000.0, None))
BAND_SHARE_MIN = 0.003  # -25 dB of the mixture's power
BAND_MATTERS_DB = 25.0


def _db(p: float | np.ndarray) -> np.ndarray:
    return 10.0 * np.log10(np.maximum(p, 1e-20))


def _frames(x: np.ndarray, n: int, k: int) -> np.ndarray:
    return x[: k * n].reshape(k, n)


def band_power(x: np.ndarray, sample_rate: int, k: int) -> np.ndarray:
    """Power per band and 100 ms frame (Hann-windowed, non-overlapping): bands x frames."""
    n = max(1, round(FRAME_S * sample_rate))
    spec = np.abs(np.fft.rfft(_frames(x, n, k) * np.hanning(n), axis=1)) ** 2
    f = np.fft.rfftfreq(n, 1.0 / sample_rate)
    out = []
    for lo, hi in BANDS_HZ:
        m = (f >= lo) & (f < (hi if hi is not None else np.inf))
        out.append(spec[:, m].sum(axis=1))
    return np.array(out)


def stem_energy(stem_mono: np.ndarray, mix_mono: np.ndarray, sample_rate: int) -> dict:
    """Energy record for one stem (float mono, same length as the mixture)."""
    n = max(1, round(FRAME_S * sample_rate))
    p_stem = float(np.mean(stem_mono**2)) if len(stem_mono) else 0.0
    p_mix = float(np.mean(mix_mono**2)) if len(mix_mono) else 0.0
    rms_dbfs = float(_db(p_stem)) if p_stem > 0 else -200.0
    rel_db = float(_db(p_stem) - _db(p_mix)) if p_stem > 0 and p_mix > 0 else -200.0
    k = min(len(stem_mono), len(mix_mono)) // n
    rel_bands: list[float | None] = [None] * len(BANDS_HZ)
    best, active_fraction = -200.0, 0.0
    if k > 0 and p_stem > 0 and p_mix > 0:
        s_b, m_b = band_power(stem_mono, sample_rate, k), band_power(mix_mono, sample_rate, k)
        share = m_b.sum(axis=1) / max(float(m_b.sum()), 1e-30)
        for b in range(len(BANDS_HZ)):
            rel_bands[b] = float(_db(s_b[b].sum()) - _db(m_b[b].sum()))
        usable = [rel_bands[b] for b in range(len(BANDS_HZ)) if share[b] >= BAND_SHARE_MIN]
        best = float(max(usable)) if usable else -200.0
        loud = _db((_frames(mix_mono, n, k) ** 2).mean(axis=1)) > SILENT_MIX_DBFS
        matters = _db(m_b) > _db(m_b.sum(axis=0))[None, :] - BAND_MATTERS_DB
        within = _db(s_b) > _db(m_b) - ACTIVE_WITHIN_DB
        active = loud & np.any(matters & within, axis=0)
        active_fraction = float(active.sum() / loud.sum()) if loud.any() else 0.0
    reasons = []
    if rms_dbfs <= STEM_ENERGY_FLOOR_DBFS:
        reasons.append(f"rms {rms_dbfs:.0f} dBFS <= {STEM_ENERGY_FLOOR_DBFS:.0f}")
    if best <= REL_FLOOR_DB:
        reasons.append(
            f"{best:.1f} dB under the mixture in its best band (floor {REL_FLOOR_DB:.0f})"
        )
    if active_fraction <= ACTIVE_FLOOR:
        reasons.append(
            f"active in {100 * active_fraction:.1f}% of frames (floor {100 * ACTIVE_FLOOR:.0f}%)"
        )
    return {
        "rms_dbfs": rms_dbfs,
        "peak_dbfs": float(20 * np.log10(max(np.abs(stem_mono).max(initial=0.0), 1e-10))),
        "rel_db": rel_db,
        "rel_db_bands": rel_bands,
        "best_band_rel_db": best,
        "active_fraction": active_fraction,
        "energy": not reasons,
        "weak_reasons": reasons,
        "flags_version": VERSION,
    }
