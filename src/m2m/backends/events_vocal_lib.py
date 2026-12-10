"""Track V (detect): signal features for vocal note onsets on a vocal stem (no backends here).

Shared by the `vocal_*` events backends (docs/tracks/V/detect.md). All own code (MIT), numpy
and scipy only. Times are canonical samples (floats until a backend rounds them).

The onset a vocal chart follows is the vowel onset (track V's provisional definition): the
first glottal cycle of the vowel after silence or an unvoiced consonant. Its acoustic marker is
the start of periodic energy at the note's own period. An unvoiced consonant (s, t, k, h, p)
is noise, and so is most drum bleed in a separated vocal stem: neither is periodic at the
note's period, so neither moves the features below much.

Lagged product. For a lag tau (one period of the note), the product x[n] * x[n - tau] averaged
over one period is the signal's autocorrelation at tau: for a periodic signal it equals the
power of its harmonics (every harmonic of 1/tau is in phase with itself one period later), for
noise it averages to about zero. `periodic_power` evaluates it, and the normalised correlation
of the two periods, on a symmetric pair of one-period windows around each analysis time, at
the best lag within a range (a sung note drifts, scoops into its pitch and has vibrato).
"""

from __future__ import annotations

import numpy as np

A4 = 440.0


def midi_hz(pitch: float) -> float:
    return A4 * 2.0 ** ((float(pitch) - 69.0) / 12.0)


def hz_midi(f: float) -> float:
    return 69.0 + 12.0 * np.log2(f / A4)


def _csum(v: np.ndarray) -> np.ndarray:
    return np.concatenate([[0.0], np.cumsum(v, dtype=np.float64)])


def periodic_power(
    x: np.ndarray,
    lo: int,
    hi: int,
    lags: np.ndarray,
    hop: int = 1,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Periodicity of x around analysis times t = lo, lo + hop, ... < hi (canonical samples).

    For each integer lag L in `lags`, the period after t, u = x[t : t + L], against the one
    before it, v = x[t - L : t] (the pair spans [t - L, t + L), centred on t). Per analysis
    time, at the lag with the largest normalised correlation r = S_uv / sqrt(S_uu S_vv):
    returns times, the lagged power max(S_uv, 0) / L, r, the lag, and the plain power
    (S_uu + S_vv) / 2L. Outside the signal x is taken as zero."""
    lags = np.asarray(sorted({int(v) for v in lags if v >= 2}), dtype=np.int64)
    t = np.arange(lo, hi, hop, dtype=np.int64)
    if len(t) == 0 or len(lags) == 0:
        z = np.zeros(0)
        return t.astype(np.float64), z, z, z, z
    lmax = int(lags.max())
    s0 = int(t[0]) - lmax - 1
    s1 = int(t[-1]) + lmax + 1
    seg = np.zeros(s1 - s0)
    a, b = max(0, s0), min(len(x), s1)
    if b > a:
        seg[a - s0 : b - s0] = x[a:b]
    sq = _csum(seg * seg)
    start = t - s0  # u = seg[start : start + L], v = seg[start - L : start]
    best_r = np.full(len(t), -np.inf)
    best_p = np.zeros(len(t))
    best_l = np.zeros(len(t))
    best_e = np.zeros(len(t))
    for L in lags:
        prod = _csum(seg[L:] * seg[:-L])  # prod[k] = sum over i < k of seg[i + L] * seg[i]
        suv = prod[start] - prod[start - L]  # sum over j in [start, start + L) of seg[j] seg[j - L]
        suu = sq[start + L] - sq[start]
        svv = sq[start] - sq[start - L]
        r = suv / np.sqrt(np.maximum(suu * svv, 1e-30))
        better = r > best_r
        best_r = np.where(better, r, best_r)
        best_p = np.where(better, np.maximum(suv, 0.0) / L, best_p)
        best_l = np.where(better, float(L), best_l)
        best_e = np.where(better, (suu + svv) / (2.0 * L), best_e)
    return t.astype(np.float64), best_p, best_r, best_l, best_e


def band(x: np.ndarray, sr: int, band_hz, how: str = "zerophase") -> np.ndarray:
    """x through a band-pass, or x itself when band_hz is None. `zerophase`: a 4th-order
    Butterworth forward and backward (no delay). `causal`: the truth labeller's filters
    (src/m2m/vocal_ref.py: a causal 2nd-order Butterworth high-pass at 60 Hz, then a causal
    2nd-order Butterworth band-pass), so the band envelope has the truth's delay."""
    if band_hz is None:
        return x
    from scipy.signal import butter, sosfilt, sosfiltfilt

    lo, hi = float(band_hz[0]), min(float(band_hz[1]), 0.45 * sr)
    if how == "zerophase":
        return sosfiltfilt(butter(4, [lo, hi], btype="bandpass", fs=sr, output="sos"), x)
    if how == "causal":
        y = sosfilt(butter(2, 60.0, btype="highpass", fs=sr, output="sos"), x)
        return sosfilt(butter(2, [lo, hi], btype="bandpass", fs=sr, output="sos"), y)
    raise ValueError("band_filter must be 'zerophase' or 'causal'")


def note_lags(pitch: float, sr: int, semitones: float) -> np.ndarray:
    """Integer lags (samples) of one period of `pitch` within +-semitones."""
    period = sr / midi_hz(pitch)
    lo = int(np.floor(period * 2.0 ** (-semitones / 12.0)))
    hi = int(np.ceil(period * 2.0 ** (semitones / 12.0)))
    return np.arange(max(2, lo), hi + 1)


def weighted_power(p: np.ndarray, r: np.ndarray, r_floor: float) -> np.ndarray:
    """Lagged power weighted by periodicity: zero where r <= r_floor, all of it at r = 1. Noise
    (consonants, cymbals, breath) has some lagged power at the best of many lags, but a low r."""
    return p * np.clip((r - r_floor) / (1.0 - r_floor), 0.0, 1.0)


def periodic_rise(x: np.ndarray, sr: int, ref: float, pitch: float, p: dict) -> tuple:
    """Where periodic power at the note's period starts to rise, near `ref` (canonical samples):
    (time, rise in dB) or (None, reason).

    The note's peak is the largest weighted power within [-peak_before_ms, +peak_after_ms] of
    ref; its quiet point the quietest `quiet_ms` stretch between `back_ms` before ref and the
    peak. With the peak at least `min_rise_db` above that quiet level, the onset is the first
    time after the quiet stretch where the power reaches max(fraction * peak, quiet level +
    quiet_gain_db), interpolated between analysis times (the rule of
    events_split_notes.attack_starts, on periodic power instead of plain power). A note that
    rises out of another voiced note (legato) has no quiet point: (None, "noquiet").

    `gate`: the lagged power is weighted by the periodicity r of the pair centred on the same
    time (`centre`), or of the period that starts there against the next one (`forward`, r one
    period later). After a loud unvoiced consonant the centred pair still holds noise for one
    period after the vowel starts, which delays the onset by up to a period; the forward pair
    is periodic from the first cycle on, after silence or noise alike."""
    if p["peak"] not in ("max", "first", "first_max") or p["gate"] not in ("forward", "centre"):
        raise ValueError("peak must be 'max', 'first' or 'first_max', gate 'forward' or 'centre'")
    ms = sr / 1000.0
    hop = max(1, int(round(p["hop_ms"] * ms)))
    lo = int(np.floor(ref - p["back_ms"] * ms))
    hi = int(np.ceil(ref + p["peak_after_ms"] * ms)) + hop
    lags = note_lags(pitch, sr, p["semitones"])
    ahead = int(round(sr / midi_hz(pitch) / hop)) if p["gate"] == "forward" else 0
    if lo < 0 or hi + ahead * hop > len(x):
        return None, "edge"
    t, pw, r, _l, _e = periodic_power(x, lo, hi + ahead * hop, lags, hop)
    if ahead:  # r of this period against the next: high from the first periodic cycle on
        t, pw, r = t[:-ahead], pw[:-ahead], r[ahead:]
    w = weighted_power(pw, r, p["r_floor"])
    a = int(np.searchsorted(t, ref - p["peak_before_ms"] * ms))
    k = a + int(np.argmax(w[a:]))
    peak = float(w[k])
    qw = max(1, int(round(p["quiet_ms"] * ms / hop)))
    if peak <= 0.0 or k + 1 < qw + 1:
        return None, "nopeak"
    cq = _csum(w[: k + 1])
    avg = (cq[qw:] - cq[:-qw]) / qw  # avg[i]: mean over analysis times i .. i + qw - 1
    i = int(np.argmin(avg))
    quiet = max(float(avg[i]), 1e-20)
    rise_db = 10.0 * np.log10(peak / quiet)
    if rise_db < p["min_rise_db"]:
        return None, "noquiet"
    if p["peak"] == "first":
        k = first_maximum(w, i + qw, k, p["first_peak_min"], max(1, int(round(2.0 * ms / hop))))
        peak = float(w[k])
    elif p["peak"] == "first_max":
        look = max(1, int(round(p.get("peak_look_ms", 25.0) * ms / hop)))
        k = first_held_maximum(w, i + qw, k, 10.0 ** (-p.get("peak_prom_db", 6.0) / 10.0), look)
        peak = float(w[k])
    thr = max(p["fraction"] * peak, quiet * 10.0 ** (p["quiet_gain_db"] / 10.0))
    hit = np.flatnonzero(w[i + qw : k + 1] >= thr)
    if not len(hit):
        return None, "nohit"
    j = i + qw + int(hit[0])
    on = float(t[j])
    if j > 0 and w[j] > w[j - 1]:
        on = float(t[j - 1] + (thr - w[j - 1]) / (w[j] - w[j - 1]) * hop)
    return on, float(rise_db)


def first_held_maximum(w: np.ndarray, i0: int, k: int, rel: float, look: int) -> int:
    """The attack peak by the truth labeller's `first_max` rule (src/m2m/vocal_ref.py): the
    first point from i0 on that reaches rel * w[k] and is not exceeded in the next `look`
    points; k if there is none before it."""
    for j in range(max(i0, 0), k):
        if w[j] >= rel * w[k] and w[j] >= float(np.max(w[j + 1 : j + 1 + look])):
            return j
    return k


def first_maximum(w: np.ndarray, i0: int, k: int, rel: float, smooth: int) -> int:
    """The attack peak: the first local maximum of w (moving average over `smooth` points)
    between i0 and the window's maximum k that reaches rel * w[k]; k if there is none."""
    if k - i0 < 3:
        return k
    v = np.convolve(w, np.ones(smooth) / smooth, mode="same")
    for j in range(max(i0, 1), k):
        if v[j] >= v[j - 1] and v[j] >= v[j + 1] and w[j] >= rel * w[k]:
            return j
    return k


def pitch_track(
    x: np.ndarray, sr: int, lo: int, hi: int, lags: np.ndarray, hop: int, r_floor: float
) -> tuple[np.ndarray, np.ndarray]:
    """(times, MIDI pitch per time or NaN where r < r_floor) from the best lag of
    periodic_power, the lag refined by a parabola through its neighbours' r."""
    t, _pw, r, lag, _e = periodic_power(x, lo, hi, lags, hop)
    with np.errstate(divide="ignore", invalid="ignore"):
        midi = 69.0 + 12.0 * np.log2(sr / np.maximum(lag, 1.0) / A4)
    midi = np.where(r >= r_floor, midi, np.nan)
    return t, midi


def transition_midpoint(
    x: np.ndarray, sr: int, ref: float, prev_pitch: float, pitch: float, p: dict
) -> tuple:
    """A legato note's time: where the sung pitch crosses halfway between the previous note's
    pitch and this one's, nearest `ref` (canonical samples): (time, None) or (None, reason).

    The pitch track (lags of both notes +-1 semitone, 1 ms steps, frames with r >= r_floor) is
    median-smoothed over 5 frames; a crossing counts when the track is within
    `legato_tol_semitones` of the previous pitch somewhere in the 40 ms before it and of this
    note's pitch somewhere in the 40 ms after it."""
    d = pitch - prev_pitch
    if not (p["legato_min_semitones"] <= abs(d) <= p["legato_max_semitones"]):
        return None, "interval"
    ms = sr / 1000.0
    hop = max(1, int(round(ms)))
    lo = int(np.floor(ref - p["legato_before_ms"] * ms))
    hi = int(np.ceil(ref + p["legato_after_ms"] * ms))
    if lo < 0 or hi > len(x):
        return None, "edge"
    lags = np.concatenate([note_lags(prev_pitch, sr, 1.0), note_lags(pitch, sr, 1.0)])
    lags = np.arange(int(lags.min()), int(lags.max()) + 1)
    t, m = pitch_track(x, sr, lo, hi, lags, hop, p["r_floor"])
    n = len(m)
    sm = np.full(n, np.nan)
    for i in range(n):
        v = m[max(0, i - 2) : i + 3]
        v = v[~np.isnan(v)]
        if len(v) >= 3:
            sm[i] = float(np.median(v))
    mid = 0.5 * (prev_pitch + pitch)
    s = np.sign(d)
    win = int(round(40.0 / (hop / ms)))
    tol = p["legato_tol_semitones"]
    best = None
    for i in range(1, n):
        a, b = sm[i - 1], sm[i]
        if np.isnan(a) or np.isnan(b) or not ((a - mid) * s < 0 <= (b - mid) * s):
            continue
        before = sm[max(0, i - win) : i]
        after = sm[i : i + win]
        if not (
            np.any(np.abs(before - prev_pitch) <= tol) and np.any(np.abs(after - pitch) <= tol)
        ):
            continue
        tc = t[i - 1] + (mid - a) / (b - a) * hop
        if best is None or abs(tc - ref) < abs(best - ref):
            best = float(tc)
    return (best, None) if best is not None else (None, "nocross")
