"""Reference labeller for isolated singing (track V, sub-task truth; docs/tracks/V/truth.md).

For each note of an isolated vocal recording (no accompaniment) it measures, from the audio,
the note's landmarks as sample indices of the recording:

- `vowel_onset` (the chart landmark): the first time the note's voiced power in a vowel band
  rises through `level_db` below its attack peak (a relative-level criterion: Vos and Rasch
  1981 put perceived onsets of tones 7 to 15 dB below the maximum);
- `voicing_start`: the note's first glottal cycle after a break in the voice (undefined when
  the voice runs on from the previous note);
- `sound_start`: the first sample of the syllable's sound after silence, consonant included;
- `steepest`: the steepest rise of the same power curve; `attack_peak`: the peak used;
- `pitch_start`, `pitch_mid`, `pitch_end`: for a note reached without a break in the voice,
  10 %, 50 % and 90 % of its pitch move;
- `criteria`: the onset by other definitions on the same note (first cycle, steepest rise,
  6, 10 and 15 dB levels), so the benchmark can be rescored against them;
- `chart_time`: `vowel_onset`, else `pitch_mid` when the pitch moves by `min_step_cents` or
  more, else None; `context`: silence, unvoiced, voiced_consonant or legato;
- `robust` (see robust()), with its parts `sens_ms`, `recross`, `marginal`, `pre_above`.

Which notes exist, and roughly where (the vowel within about 20 to 120 ms after the hint,
`anchor_ms`), comes from the caller (`hints`: a dataset's annotations or a segmentation);
every time comes from the audio.

Methods (every parameter is in DEFAULTS, so a measurement can vary it):

- Everything runs on the signal after a causal second-order high-pass at `hp_hz` (a causal
  filter cannot move energy earlier than its source).
- Epochs: zero-frequency filtering (Murty and Yegnanarayana, "Epoch extraction from speech
  signals", IEEE TASLP 16(8), 2008): the differenced signal through two resonators at 0 Hz
  (poles at `zff_r`), then `zff_passes` subtractions of a centred moving mean over
  `zff_win_t0` pitch periods (the hint's pitch, else an autocorrelation estimate). Epochs
  are zero crossings, their strength the slope there; of two epochs closer than
  `min_gap_t0` periods the weaker goes.
- Noise reference: the quietest 30 ms within `floor_ms` before the note if within
  `noise_rel_db` of the recording's quietest 30 ms, else the latter; it counts as silence
  (its epochs' strength is the noise strength) only if 20 dB under the median 30 ms block.
- The voiced run: from the anchor (the strongest epoch in the anchor window with a period
  within 0.7 to 1.4 of the pitch period) the walk goes back one epoch at a time while the
  periods are within `period_ratio`, the strength is at least `noise_k` times the noise
  strength, and the cycle correlates at `cycle_corr` or more (best over shifts of up to
  `corr_lag` of a period) with the next cycle or the one before; it may bridge up to
  max(`bridge_t0` periods, `bridge_ms`) of irregular epochs (a consonant release) when the
  sound never drops below `bridge_db` over the silence. A run that reaches the previous
  note (`prev_guard_ms` after it, or `search_back_ms` before the hint) is continuous voicing.
  The first epoch is refined by aligning the first cycle with the second (`refine_first`).
- Polarity: zero-frequency epochs sit at the glottal closures on the rising crossings for
  one polarity of the recording and the falling ones for the other, and the wrong set
  starts with a crossing before the first closure. After a break, the run is found on both
  sets and the one that starts later is used (`first_rule` `later`); on real singing the
  polarity is not reliably known (docs/tracks/V/truth.md).
- The level curve (`level_curve` `period`): power of the signal through a causal
  second-order Butterworth band-pass on `level_band`, as a centred moving mean over one
  local period (the epoch spacing), every `curve_step_ms`, minus the noise floor's
  (`power` `floor`), over the voiced run from its first cycle's centre (after a break) or
  from the walk's start, to `peak_after_ms` past the anchor. It does not depend on where in
  the period the epochs fall. (`cycle`: one point per epoch-to-epoch cycle, version 0.1.)
- On the curve (level_landmarks): the valley (the first point after a break, else the
  weakest point within `valley_ms` before the hint and the anchor); the attack peak
  (`peak_rule` `first_max`: the first point within `peak_prom_db` of the window's maximum
  not exceeded in the next `peak_look_ms`); the onset where the curve first reaches the
  peak minus `level_db`, interpolated linearly in dB (the first point after a break when it
  is already above); the steepest rise in dB per second over one period.
- `robust`: a 1 dB (`sens_db`) change of level moves the onset by at most `sens_max_ms`, the
  curve does not fall back under the level by more than `sens_db` before the peak, the rise
  exceeds `level_db` by `margin_db` (or begins at a break) and, after a break, the period
  before the first cycle holds no band power within `level_db` + `sens_db` of the peak.
- `sound_start`: power in a trailing window of `env_ms`; the floor is the 10th percentile of
  that power over `floor_ms` before the note; the sound starts at the first sample `sound_db`
  over the floor after the latest quiet run of `quiet_ms` before the voiced run.
- Context: `voiced_consonant` when the cycles' spectral balance (energy in
  [`ratio_split_hz`, `ratio_hi_hz`] over [`hp_hz`, `ratio_split_hz`]) rises by
  `ratio_rise_db` from its minimum before the anchor; else, after a break, `unvoiced` when
  sound precedes the voicing by more than `unvoiced_ms` (or noise fills the gap), else
  `silence`; a continuous run without that rise is `legato`.
- Pitch move (pitch_move): a logistic in cents plus a sinusoidal vibrato, least squares on
  per-period pitch within `pitch_window_ms` of the hint.

Deterministic: numpy and scipy, no randomness. LABELLER_VERSION changes whenever an output
can change. 0.2.0: the period envelope instead of per-cycle power, and the polarity rule.
"""

from __future__ import annotations

import numpy as np
from scipy.optimize import least_squares
from scipy.signal import butter, lfilter, sosfilt

LABELLER_VERSION = "0.2.0"

DEFAULTS: dict = {
    "hp_hz": 60.0,
    "zff_r": 0.9995,
    "zff_win_t0": 1.5,
    "zff_passes": 3,
    "f0_min_hz": 70.0,
    "f0_max_hz": 1100.0,
    "anchor_ms": (20.0, 120.0),
    "period_ratio": 1.35,
    "cycle_corr": 0.7,
    "corr_lag": 0.15,
    "min_gap_t0": 0.6,
    "bridge_t0": 4.0,
    "bridge_db": 20.0,
    "bridge_ms": 10.0,
    "margin_db": 3.0,
    "sens_db": 1.0,
    "sens_max_ms": 3.0,
    "valley_ms": 150.0,
    "refine_first": True,
    "first_rule": "later",
    "noise_k": 3.0,
    "search_back_ms": 300.0,
    "prev_guard_ms": 40.0,
    "env_ms": 1.0,
    "sound_db": 10.0,
    "quiet_ms": 10.0,
    "floor_ms": 250.0,
    "noise_rel_db": 10.0,
    "ratio_split_hz": 500.0,
    "ratio_hi_hz": 4000.0,
    "ratio_rise_db": 6.0,
    "unvoiced_ms": 8.0,
    "pitch_window_ms": 250.0,
    "landmark": "vowel_onset",
    # vowel onset: relative level of the voiced power in a vowel band
    "level_band": (400.0, 3000.0),
    "level_db": 10.0,
    "peak_rule": "first_max",
    "peak_prom_db": 6.0,
    "peak_look_ms": 25.0,
    "peak_after_ms": 40.0,
    "power": "floor",
    "level_curve": "period",
    "curve_step_ms": 0.25,
    "min_step_cents": 50.0,
}


def settings(overrides: dict | None = None) -> dict:
    p = dict(DEFAULTS)
    for k, v in (overrides or {}).items():
        if k not in DEFAULTS:
            raise KeyError(f"unknown labeller parameter {k!r}")
        p[k] = v
    return p


# ------------------------------------------------------------------------------------ #
# Signals
# ------------------------------------------------------------------------------------ #


def prep(x: np.ndarray, sr: int, p: dict) -> np.ndarray:
    """Mono float64 after the causal high-pass."""
    x = np.asarray(x, dtype=np.float64)
    if x.ndim > 1:
        x = x.mean(axis=1)
    sos = butter(2, p["hp_hz"], btype="highpass", fs=sr, output="sos")
    return sosfilt(sos, x)


def _moving_mean(y: np.ndarray, w: int) -> np.ndarray:
    """Centred moving mean over 2*(w//2)+1 samples, shrinking at the edges."""
    h = max(1, w // 2)
    c = np.concatenate([[0.0], np.cumsum(y)])
    n = len(y)
    i = np.arange(n)
    lo = np.maximum(0, i - h)
    hi = np.minimum(n, i + h + 1)
    return (c[hi] - c[lo]) / (hi - lo)


def zff(x: np.ndarray, sr: int, t0: float, p: dict) -> np.ndarray:
    """Zero-frequency filtered signal of x (already high-passed) for pitch period t0
    (samples)."""
    d = np.diff(x, prepend=x[:1])
    r = p["zff_r"]
    a = [1.0, -2 * r, r * r]
    y = lfilter([1.0], a, lfilter([1.0], a, d))
    w = max(3, int(round(p["zff_win_t0"] * t0)))
    for _ in range(int(p["zff_passes"])):
        y = y - _moving_mean(y, w)
    return y


def epochs_of(z: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Negative-to-positive zero crossings of z (the first sample at or above zero) and the
    slope there."""
    k = np.nonzero((z[:-1] < 0) & (z[1:] >= 0))[0] + 1
    return k, z[k] - z[k - 1]


def clean_epochs(ep: np.ndarray, st: np.ndarray, t0: float, min_frac: float):
    """Drop the weaker of two epochs closer than min_frac * t0 (a zero-frequency signal can
    cross zero twice within one cycle), until none are."""
    ep, st = list(ep), list(st)
    i = 0
    while i + 1 < len(ep):
        if ep[i + 1] - ep[i] < min_frac * t0:
            j = i if st[i] < st[i + 1] else i + 1
            del ep[j], st[j]
            i = max(0, i - 1)
        else:
            i += 1
    return np.asarray(ep, dtype=np.int64), np.asarray(st, dtype=float)


def trailing_power(x: np.ndarray, w: int) -> np.ndarray:
    """Mean of x^2 over [n - w + 1, n] (fewer samples at the start)."""
    c = np.concatenate([[0.0], np.cumsum(x * x)])
    i = np.arange(len(x))
    lo = np.maximum(0, i - w + 1)
    return (c[i + 1] - c[lo]) / (i + 1 - lo)


def estimate_t0(x: np.ndarray, sr: int, at: int, p: dict, win_ms: float = 40.0) -> float | None:
    """Pitch period (samples) by normalised autocorrelation over win_ms from `at`."""
    n = int(win_ms * sr / 1000)
    seg = x[max(0, at) : max(0, at) + n]
    lo, hi = int(sr / p["f0_max_hz"]), int(sr / p["f0_min_hz"])
    if len(seg) < 2 * hi:
        seg = x[max(0, at) : max(0, at) + 2 * hi + n // 2]
    if len(seg) < hi + 8 or not np.any(seg):
        return None
    seg = seg - seg.mean()
    best, arg = -1.0, None
    m = len(seg) - hi
    a = seg[:m]
    ea = float(np.dot(a, a))
    for lag in range(lo, hi + 1):
        b = seg[lag : lag + m]
        den = np.sqrt(ea * float(np.dot(b, b)))
        if den <= 0:
            continue
        r = float(np.dot(a, b)) / den
        if r > best + 1e-9:
            best, arg = r, lag
    if arg is None or best < 0.3:
        return None
    # prefer the shortest lag nearly as good (octave errors)
    for div in (4, 3, 2):
        lag = arg / div
        if lag < lo:
            continue
        li = int(round(lag))
        b = seg[li : li + m]
        den = np.sqrt(ea * float(np.dot(b, b)))
        if den > 0 and float(np.dot(a, b)) / den > 0.85 * best:
            return float(li)
    return float(arg)


def _corr(x: np.ndarray, a: int, b: int, c: int, lag_frac: float = 0.0) -> float:
    """Normalised correlation of the cycles [a, b) and [b, c), over the shorter one; with
    lag_frac > 0, the best over shifts of the first cycle by up to lag_frac of its length
    (an epoch placed a little off its closure still correlates)."""
    m = min(b - a, c - b)
    if m < 4 or a < 0 or c > len(x):
        return 0.0
    v = x[b : b + m]
    ev = float(np.dot(v, v))
    best = 0.0
    h = int(lag_frac * (b - a))
    for d in range(-h, h + 1):
        if a + d < 0 or a + d + m > len(x):
            continue
        u = x[a + d : a + d + m]
        den = np.sqrt(float(np.dot(u, u)) * ev)
        if den > 0:
            best = max(best, float(np.dot(u, v)) / den)
    return best


def _band(x: np.ndarray, sr: int, lo: float, hi: float) -> np.ndarray:
    sos = butter(2, [lo, min(hi, 0.45 * sr)], btype="bandpass", fs=sr, output="sos")
    return sosfilt(sos, x)


# ------------------------------------------------------------------------------------ #
# The vowel onset: a relative level of the voiced power in a vowel band
# ------------------------------------------------------------------------------------ #


def band_signal(x: np.ndarray, sr: int, band: tuple[float, float]) -> np.ndarray:
    """x through a causal second-order Butterworth band-pass (the level band)."""
    return _band(x, sr, float(band[0]), float(band[1]))


def cycle_power(yb: np.ndarray, cyc: np.ndarray, est: str = "plain", floor: float = 0.0):
    """Centre time and power of each cycle [cyc[k], cyc[k+1]) of the band signal yb.
    `plain`: mean square; `floor`: mean square minus the noise floor's (at least 1e-6 of
    it); `cross`: the periodic part, the mean product of the cycle with the next one over
    the shorter length (noise uncorrelated from cycle to cycle drops out)."""
    a, b = cyc[:-1].astype(np.int64), cyc[1:].astype(np.int64)
    t = (a + b) / 2.0
    pw = np.empty(len(a))
    for k in range(len(a)):
        seg = yb[a[k] : b[k]]
        if est == "cross" and k + 1 < len(a):
            m = min(b[k] - a[k], b[k + 1] - a[k + 1])
            pw[k] = float(np.dot(yb[a[k] : a[k] + m], yb[a[k + 1] : a[k + 1] + m])) / m
        else:
            pw[k] = float(np.mean(seg * seg)) if len(seg) else 0.0
            if est == "floor":
                pw[k] -= floor
    if est != "plain":
        pw = np.maximum(pw, 1e-6 * max(floor, 1e-20))
    return t, pw


def period_envelope(
    yb: np.ndarray, cyc: np.ndarray, step: float, est: str = "plain", floor: float = 0.0
):
    """Band power as a centred moving mean over one local period, on a grid of `step`
    samples from the first cycle's centre to the last one's. The local period is the
    spacing of the cycle boundaries, interpolated between cycle centres. Unlike the power
    of each boundary-to-boundary cycle, the curve does not depend on where in the period
    the boundaries fall (zero-frequency epochs sit at the glottal closures for one polarity
    of the recording and part of a period away for the other). `est` as cycle_power's
    (`plain` or `floor`)."""
    cyc = cyc.astype(np.int64)
    centres = (cyc[:-1] + cyc[1:]) / 2.0
    periods = np.diff(cyc).astype(float)
    t = np.arange(centres[0], centres[-1] + 1e-9, step)
    per = np.interp(t, centres, periods)
    cs = np.concatenate([[0.0], np.cumsum(yb.astype(np.float64) ** 2)])
    a = np.clip(np.round(t - per / 2).astype(np.int64), 0, len(yb))
    b = np.clip(np.round(t + per / 2).astype(np.int64), 0, len(yb))
    pw = (cs[b] - cs[a]) / np.maximum(b - a, 1)
    if est == "floor":
        pw = np.maximum(pw - floor, 1e-6 * max(floor, 1e-20))
    return t, pw


def level_curve(
    yb: np.ndarray,
    cyc: np.ndarray,
    k_anchor: int,
    p: dict,
    floor: float = 0.0,
    est: str | None = None,
):
    """The voiced band-power curve the vowel onset is read from: (times, powers, index of
    the anchor cycle, slope span in points). `level_curve` `period` (default):
    period_envelope every `curve_step_ms`; `cycle`: one point per cycle (cycle_power)."""
    est = p["power"] if est is None else est
    if p["level_curve"] == "cycle":
        t, pw = cycle_power(yb, cyc, est, floor)
        return t, pw, int(k_anchor), 1
    step = p["curve_step_ms"] * p["_ms"]
    t, pw = period_envelope(yb, cyc, step, est, floor)
    k_anchor = int(min(max(k_anchor, 0), len(cyc) - 2))
    t_anchor = (cyc[k_anchor] + cyc[k_anchor + 1]) / 2.0
    span = max(1, int(round(float(np.median(np.diff(cyc))) / step)))
    return t, pw, int(np.argmin(np.abs(t - t_anchor))), span


def robust(lab: dict, p: dict) -> bool:
    """A vowel onset that a level error of sens_db moves by at most sens_max_ms in all,
    that does not fall back below its level before the peak, and whose rise passes the
    level by margin_db or more (or begins from a break in the voice), and, after a break,
    with no vowel-band power near the level in the period before the first cycle."""
    return bool(
        lab.get("vowel_onset") is not None
        and lab.get("sens_ms") is not None
        and lab["sens_ms"] <= p["sens_max_ms"]
        and not lab.get("recross")
        and not lab.get("marginal")
        and not lab.get("pre_above")
    )


def level_landmarks(
    t: np.ndarray,
    pw: np.ndarray,
    after_break: bool,
    k_anchor: int,
    p: dict,
    t_end: float | None = None,
    t_ref: float | None = None,
    span: int = 1,
) -> dict:
    """The vowel onset on a sequence of cycles (centre times t, band power pw).

    - The valley: the first cycle when the voicing begins here (after a break the curve
      starts at the first cycle, from nothing); otherwise the weakest cycle up to the
      anchor and no earlier than `valley_ms` before t_ref (the note's nominal time).
    - The attack peak (`peak_rule`): `first_max`, the first cycle from the valley on that is
      within `peak_prom_db` of the window's strongest and not exceeded in the next
      `peak_look_ms`; `window_max`, the window's strongest. The window runs from the valley
      to `peak_after_ms` past the anchor (and not past t_end).
    - The onset: where the power, in dB, first reaches the peak minus `level_db`, linearly
      interpolated between cycle centres; the first cycle's centre when that cycle is
      already above it after a break. Without a break, a valley above that level means the
      note has no rise through it (None).
    - The steepest rise: the midpoint of the two cycle centres with the largest rise in dB
      per second between the valley and the peak.
    Times are in samples (floats)."""
    out = {
        "vowel_onset": None,
        "attack_peak": None,
        "valley": None,
        "steepest": None,
        "rise_db": None,
        "sens_ms": None,
        "recross": None,
    }
    n = len(t)
    if n == 0:
        return out
    db = 10 * np.log10(np.maximum(pw, 1e-30))
    k_anchor = int(min(max(k_anchor, 0), n - 1))
    ms = p["_ms"]  # samples per millisecond
    if after_break:
        v = 0
    else:
        k_lo = 0
        if t_ref is not None:
            k_lo = int(np.searchsorted(t, t_ref - p["valley_ms"] * ms))
            k_lo = min(k_lo, k_anchor)
        v = k_lo + int(np.argmin(db[k_lo : k_anchor + 1]))
    w_end = t[k_anchor] + p["peak_after_ms"] * ms
    if t_end is not None:
        w_end = min(w_end, t_end)
    win = np.nonzero((np.arange(n) >= v) & (t <= w_end))[0]
    if len(win) == 0:
        win = np.array([v])
    top = float(db[win].max())
    if p["peak_rule"] == "window_max":
        kp = int(win[np.argmax(db[win])])
    else:
        kp = int(win[np.argmax(db[win])])
        for k in win:
            if db[k] < top - p["peak_prom_db"]:
                continue
            ahead = np.nonzero((t > t[k]) & (t <= t[k] + p["peak_look_ms"] * ms))[0]
            if len(ahead) == 0 or db[ahead].max() <= db[k]:
                kp = int(k)
                break
    out.update(
        attack_peak=float(t[kp]),
        valley=float(t[v]),
        peak_db=float(db[kp]),
        rise_db=round(float(db[kp] - db[v]), 3) if not after_break else None,
    )

    def crossing(level: float) -> float | None:
        thr = float(db[kp]) - level
        if not after_break and db[v] >= thr:
            return None
        hit = np.nonzero(db[v : kp + 1] >= thr)[0]
        k = v + int(hit[0]) if len(hit) else kp
        if k == v:
            return float(t[v])
        d0, d1 = float(db[k - 1]), float(db[k])
        f = (thr - d0) / (d1 - d0) if d1 > d0 else 1.0
        return float(t[k - 1] + f * (t[k] - t[k - 1]))

    on = crossing(p["level_db"])
    out["vowel_onset"] = on
    if on is not None:
        # How far the onset moves for a level error of sens_db, and whether the power falls
        # back below the level (by more than sens_db) before the peak.
        a, b = crossing(p["level_db"] + p["sens_db"]), crossing(p["level_db"] - p["sens_db"])
        out["sens_ms"] = round((b - a) / ms, 3) if a is not None and b is not None else None
        thr = float(db[kp]) - p["level_db"]
        after = (t > on) & (np.arange(n) <= kp)
        out["recross"] = bool(np.any(db[after] < thr - p["sens_db"]))
    m = max(1, min(int(span), kp - v))
    if kp > v:
        seg_db, seg_t = db[v : kp + 1], t[v : kp + 1]
        slope = (seg_db[m:] - seg_db[:-m]) / np.maximum(seg_t[m:] - seg_t[:-m], 1.0)
        j = int(np.argmax(slope))
        out["steepest"] = float((seg_t[j] + seg_t[j + m]) / 2)
    else:
        out["steepest"] = float(t[v])
    return out


# ------------------------------------------------------------------------------------ #
# One note
# ------------------------------------------------------------------------------------ #


def _step_ok(xs, ep, st, i, lo, noise_str, p) -> bool:
    """May epoch i-1 join a voiced run that starts at epoch i?"""
    lag = p["corr_lag"]
    e0, e1 = int(ep[i - 1]), int(ep[i])
    t_cur = (int(ep[i + 1]) - e1) if i + 1 < len(ep) else (e1 - e0)
    t_prev = e1 - e0
    if t_cur <= 0 or t_prev <= 0:
        return False
    if max(t_cur, t_prev) / min(t_cur, t_prev) > p["period_ratio"]:
        return False
    if st[i - 1] < p["noise_k"] * noise_str:
        return False
    if _corr(xs, e0, e1, e1 + t_cur, lag) >= p["cycle_corr"]:
        return True
    if i - 2 >= 0 and int(ep[i - 2]) >= lo:  # periodic with the cycle before it instead
        e_2 = int(ep[i - 2])
        t_2 = e0 - e_2
        return (
            max(t_2, t_prev) / max(1, min(t_2, t_prev)) <= p["period_ratio"]
            and _corr(xs, e_2, e0, e1, lag) >= p["cycle_corr"]
            and st[i - 2] >= p["noise_k"] * noise_str
        )
    return False


def _voiced_run(xs, ep, st, anchor_i, lo, noise_str, p, t0, pw_min=None):
    """Index into ep of the first epoch of the voiced run ending at anchor_i, walking back,
    whether the walk reached `lo` (continuous voicing) and how many bridges it took.

    Epoch i-1 joins the run when its period is within period_ratio of the next, its
    strength is at least noise_k times the noise's, and its cycle correlates at cycle_corr
    or more (best over shifts of up to corr_lag of a period) with the next cycle or, across
    a change of spectrum, with the cycle before it. Where that fails, the walk may bridge
    up to bridge_t0 periods of irregular epochs (a consonant release moves zero-frequency
    epochs by up to a millisecond for a few cycles) to an earlier epoch j when epochs j-2,
    j-1, j pass those tests themselves, every epoch between is above the noise, and the
    signal's power over the bridge never falls below pw_min (no break in the sound)."""
    i = anchor_i
    bridges = 0
    while i - 1 >= 0:
        if int(ep[i - 1]) < lo:
            return i, True, bridges
        if _step_ok(xs, ep, st, i, lo, noise_str, p):
            i -= 1
            continue
        if pw_min is None:
            return i, False, bridges
        jumped = False
        for j in range(i - 2, 1, -1):
            if int(ep[i]) - int(ep[j]) > max(p["bridge_t0"] * t0, p["bridge_ms"] * p["_ms"]):
                break
            if int(ep[j - 2]) < lo:
                break
            if not (
                _step_ok(xs, ep, st, j, lo, noise_str, p)
                and _step_ok(xs, ep, st, j - 1, lo, noise_str, p)
            ):
                continue
            if np.any(st[j:i] < p["noise_k"] * noise_str):
                continue
            if pw_min(int(ep[j]), int(ep[i])) is False:
                continue
            i = j
            bridges += 1
            jumped = True
            break
        if not jumped:
            return i, False, bridges
    return i, False, bridges


def refine_first(xs: np.ndarray, e0: int, e1: int, e2: int, frac: float = 0.25) -> int:
    """The run's first epoch placed one period before the second: e1 - T, with T the lag
    (within frac of e1 - e0) at which the cycle before e1 best matches the cycle after it.
    ZFF's first crossing after silence is pulled by its trend removal; the second is not."""
    m = min(e2 - e1, e1 - e0)
    if m < 8:
        return e0
    v = xs[e1 : e1 + m]
    ev = float(np.dot(v, v))
    best, arg = -2.0, e1 - e0
    t0 = e1 - e0
    for T in range(max(4, int(t0 * (1 - frac))), int(t0 * (1 + frac)) + 1):
        a = e1 - T
        if a < 0:
            continue
        u = xs[a : a + m]
        den = np.sqrt(float(np.dot(u, u)) * ev)
        if den > 0:
            r = float(np.dot(u, v)) / den
            if r > best + 1e-12:
                best, arg = r, T
    return e1 - arg


def label_note(xs: np.ndarray, sr: int, hint: dict, p: dict, cache: dict) -> dict:
    """Landmarks of one note. `hint`: onset (sample), optional pitch_hz, prev_onset,
    prev_pitch_hz, next_onset."""
    ms = sr / 1000.0
    on = int(hint["onset"])
    n = len(xs)
    prev_on = hint.get("prev_onset")
    lo = on - int(p["search_back_ms"] * ms)
    if prev_on is not None:
        lo = max(lo, int(prev_on) + int(p["prev_guard_ms"] * ms))
    lo = max(0, lo)
    a_lo = on + int(p["anchor_ms"][0] * ms)
    a_hi = on + int(p["anchor_ms"][1] * ms)
    nxt = hint.get("next_onset")
    if nxt is not None:
        a_hi = min(a_hi, max(a_lo + int(10 * ms), int(nxt) - int(10 * ms)))
    a_hi = min(a_hi, n - 1)
    out: dict = {
        "hint": on,
        "sound_start": None,
        "voicing_start": None,
        "vowel_onset": None,
        "steepest": None,
        "attack_peak": None,
        "pitch_start": None,
        "pitch_mid": None,
        "pitch_end": None,
        "context": "unlabelled",
        "criteria": {},
    }
    if a_lo >= n:
        out["why"] = "past the end"
        return out

    # Pitch period
    t0 = sr / float(hint["pitch_hz"]) if hint.get("pitch_hz") else None
    if t0 is None:
        t0 = estimate_t0(xs, sr, on + int(20 * ms), p)
    if t0 is None:
        out["why"] = "no pitch period"
        return out
    out["t0_samples"] = round(float(t0), 3)

    # Epochs on the note's region
    s_a = max(0, lo - int(60 * ms))
    s_b = min(n, a_hi + int(max(80.0, p["peak_after_ms"] + 40.0) * ms))
    z = zff(xs[s_a:s_b], sr, t0, p)
    ep, st = epochs_of(z)
    ep, st = clean_epochs(ep + s_a, st, t0, p["min_gap_t0"])
    if len(ep) < 3:
        out["why"] = "no epochs"
        return out

    # Floor and noise reference: the quietest 30 ms within floor_ms before the hint when it
    # is within noise_rel_db of the recording's quietest 30 ms (silence), else that one.
    w_env = max(1, int(p["env_ms"] * ms))
    f_a = max(0, on - int(p["floor_ms"] * ms))
    f_b = max(f_a + 1, on + int(20 * ms))
    pw_f = trailing_power(xs[f_a:f_b], w_env)
    floor = float(np.percentile(pw_f, 10))
    q_len = int(30 * ms)
    g_qa, g_pow = cache["quiet"]
    qa, q_pow = g_qa, g_pow
    if len(pw_f) > q_len:
        cs = np.concatenate([[0.0], np.cumsum(xs[f_a:f_b] ** 2)])
        blk = (cs[q_len:] - cs[:-q_len]) / q_len
        i_q = int(np.argmin(blk))
        if blk[i_q] <= g_pow * 10 ** (p["noise_rel_db"] / 10):
            qa, q_pow = f_a + i_q, float(blk[i_q])
    noise_str = 0.0
    if q_pow <= cache["quiet_ok"]:
        zq = zff(xs[max(0, qa - int(20 * ms)) : qa + q_len + int(20 * ms)], sr, t0, p)
        eq, sq = epochs_of(zq)
        keep = (eq >= int(20 * ms)) & (eq < int(20 * ms) + q_len)
        if keep.any():
            noise_str = float(np.percentile(np.abs(sq[keep]), 90))

    pw1 = cache.setdefault(("pw1", w_env), None)
    if pw1 is None:
        pw1 = cache[("pw1", w_env)] = trailing_power(xs, w_env)
    g_floor = max(cache["quiet"][1], 1e-20)

    def sound_held(a: int, b: int) -> bool:
        """No break in the sound over [a, b]: 1 ms power stays bridge_db over the silence."""
        return bool(np.min(pw1[a : b + 1]) >= g_floor * 10 ** (p["bridge_db"] / 10))

    def run_of(ep: np.ndarray, st: np.ndarray):
        """Anchor (the strongest epoch in the anchor window with a period near t0), the
        voiced run's first epoch (refined) and whether the run is continuous voicing."""
        cand = [
            i
            for i in range(len(ep) - 1)
            if a_lo <= ep[i] <= a_hi and 0.7 * t0 <= ep[i + 1] - ep[i] <= 1.4 * t0
        ]
        if not cand:
            return None
        anchor_i = max(cand, key=lambda i: st[i])
        first_i, continuous, bridges = _voiced_run(
            xs, ep, st, anchor_i, lo, noise_str, {**p, "_ms": ms}, t0, sound_held
        )
        if continuous and prev_on is None:
            continuous = False  # the search began inside the run: no previous note to join
        ep = ep.copy()
        if not continuous and p["refine_first"] and first_i + 2 < len(ep):
            ep[first_i] = refine_first(
                xs, int(ep[first_i]), int(ep[first_i + 1]), int(ep[first_i + 2])
            )
        return ep, anchor_i, first_i, continuous, bridges

    run = run_of(ep, st)
    if run is None:
        out["why"] = "no anchor"
        return out
    ep, anchor_i, first_i, continuous, bridges = run
    out["epochs"] = "rising"
    if not continuous and p["first_rule"] == "later":
        # The other polarity's epochs (the falling zero crossings): a recording's polarity
        # decides which set sits at the glottal closures, and the wrong set starts with a
        # crossing before the first closure (the centred trend removal). The run that starts
        # later is taken, so the voicing start does not depend on the polarity.
        ep2, st2 = epochs_of(-z)
        ep2, st2 = clean_epochs(ep2 + s_a, st2, t0, p["min_gap_t0"])
        run2 = run_of(ep2, st2) if len(ep2) >= 3 else None
        if run2 is not None and not run2[3]:
            out["first_other_ms"] = round((int(run2[0][run2[2]]) - int(ep[first_i])) / ms, 3)
            if run2[0][run2[2]] > ep[first_i]:
                ep, anchor_i, first_i, continuous, bridges = run2
                out["epochs"] = "falling"
    out["bridges"] = bridges
    out["anchor"] = int(ep[anchor_i])
    if not continuous:
        out["voicing_start"] = int(ep[first_i])

    # Cycles of the run, to peak_after_ms past the anchor (each period checked)
    stop = anchor_i
    t_lim = ep[anchor_i] + (p["peak_after_ms"] + 5.0) * ms
    if nxt is not None:
        t_lim = min(t_lim, int(nxt) - 5 * ms)
    while stop + 1 < len(ep) and ep[stop + 1] <= t_lim:
        d0 = ep[stop + 1] - ep[stop]
        d1 = ep[stop] - ep[stop - 1] if stop > first_i else d0
        if max(d0, d1) / max(1, min(d0, d1)) > p["period_ratio"]:
            break
        stop += 1
    cyc = ep[first_i : stop + 1]
    out["cycles"] = int(len(cyc) - 1)
    if len(cyc) < 2:
        out["why"] = "run too short"
        return out
    k_anchor = anchor_i - first_i

    # Band signals (cached per recording)
    key = ("level", tuple(p["level_band"]))
    if key not in cache:
        cache[key] = band_signal(xs, sr, p["level_band"])
    yb = cache[key]
    bfloor = float(np.mean(yb[qa : qa + q_len] ** 2)) if q_len > 0 else 0.0
    pq = {**p, "_ms": ms}
    t_c, pw, k_lev, span = level_curve(yb, cyc, k_anchor, pq, bfloor)
    lev = level_landmarks(t_c, pw, not continuous, k_lev, pq, t_ref=on, span=span)
    if lev["vowel_onset"] is not None:
        out["vowel_onset"] = int(round(lev["vowel_onset"]))
    if lev["steepest"] is not None:
        out["steepest"] = int(round(lev["steepest"]))
    if lev["attack_peak"] is not None:
        out["attack_peak"] = int(round(lev["attack_peak"]))
    out["rise_db"] = lev["rise_db"]
    # A rise that only just passes the level: the onset exists or not by a dB or two.
    out["marginal"] = bool(
        lev["rise_db"] is not None and lev["rise_db"] < p["level_db"] + p["margin_db"]
    )
    out["sens_ms"], out["recross"] = lev["sens_ms"], lev["recross"]
    out["pre_above"] = False
    if not continuous and lev["vowel_onset"] is not None:
        # Missed cycles: the vowel-band power over the period before the first cycle found
        # already within level_db + sens_db of the peak means the onset may lie earlier.
        T = int(cyc[1] - cyc[0])
        pre = yb[max(0, int(cyc[0]) - T) : int(cyc[0])]
        if len(pre):
            pre_db = 10 * np.log10(max(float(np.mean(pre**2)) - bfloor, 1e-30))
            out["pre_above"] = bool(pre_db >= lev["peak_db"] - p["level_db"] - p["sens_db"])
    out["robust"] = robust(out, p)

    # Context: spectral balance per cycle (a voiced consonant's is low) and sound before
    rkey = ("ratio", p["hp_hz"], p["ratio_split_hz"], p["ratio_hi_hz"])
    if rkey not in cache:
        cache[rkey] = (
            _band(xs, sr, p["hp_hz"], p["ratio_split_hz"]),
            _band(xs, sr, p["ratio_split_hz"], p["ratio_hi_hz"]),
        )
    b_lo, b_hi = cache[rkey]
    _t, e_lo = cycle_power(b_lo, cyc)
    _t, e_hi = cycle_power(b_hi, cyc)
    ratio = 10 * np.log10((e_hi + 1e-20) / (e_lo + 1e-20))
    r_vowel = float(np.median(ratio[min(k_anchor, len(ratio) - 1) :]))
    consonant = bool(
        k_anchor >= 2 and r_vowel - float(ratio[: k_anchor + 1].min()) >= p["ratio_rise_db"]
    )
    if not continuous:
        run0 = int(ep[first_i])
        th = floor * 10 ** (p["sound_db"] / 10) if floor > 0 else 1e-18
        b_a = max(0, lo - int(p["quiet_ms"] * ms))
        seg = trailing_power(xs[b_a : run0 + 1], w_env)
        above = seg >= th
        q = max(1, int(p["quiet_ms"] * ms))
        cs = np.concatenate([[0], np.cumsum((~above).astype(np.int64))])
        full = np.nonzero(cs[q:] - cs[:-q] == q)[0]  # [j, j+q) quiet
        if len(full):
            j = int(full[-1]) + q
            nz = np.nonzero(above[j:])[0]
            if len(nz):
                out["sound_start"] = b_a + j + int(nz[0])
        pre_ms = (run0 - out["sound_start"]) / ms if out["sound_start"] is not None else None
        out["pre_voicing_ms"] = round(pre_ms, 3) if pre_ms is not None else None
        noisy_gap = False
        if out["sound_start"] is None:
            g = trailing_power(xs[max(0, run0 - int(30 * ms)) : run0], w_env)
            noisy_gap = bool(len(g) and np.median(g) >= th)
        if consonant:
            out["context"] = "voiced_consonant"
        elif (pre_ms is not None and pre_ms > p["unvoiced_ms"]) or noisy_gap:
            out["context"] = "unvoiced"
        else:
            out["context"] = "silence"
    else:
        out["context"] = "voiced_consonant" if consonant else "legato"

    # Alternative criteria on the same cycles
    crit = {"first_cycle": out["voicing_start"], "steepest": out["steepest"]}
    for L in (6.0, 10.0, 15.0):
        lv = level_landmarks(
            t_c, pw, not continuous, k_lev, {**pq, "level_db": L}, t_ref=on, span=span
        )["vowel_onset"]
        crit[f"level{int(L)}"] = int(round(lv)) if lv is not None else None
    out["criteria"] = crit

    # Pitch move into a note reached without a break
    if continuous and hint.get("prev_pitch_hz") and hint.get("pitch_hz"):
        pm = pitch_move(
            xs,
            sr,
            ep,
            on,
            float(hint["prev_pitch_hz"]),
            float(hint["pitch_hz"]),
            p,
            int(prev_on),
            nxt,
        )
        if pm is not None:
            out.update(pm)
    ct = out.get(p["landmark"])
    if ct is None and p["landmark"] == "vowel_onset":
        ct = out.get("pitch_mid")
    out["chart_time"] = ct
    return out


def pitch_move(xs, sr, ep, on, f_prev, f_new, p, prev_on, nxt) -> dict | None:
    """10/50/90 % points of the pitch move from f_prev to f_new around `on`: a logistic in
    cents plus a sinusoidal vibrato, least squares on per-cycle pitch (one value per epoch
    period, at the period's centre)."""
    ms = sr / 1000.0
    w = int(p["pitch_window_ms"] * ms)
    a = max(int(prev_on) + int(20 * ms), on - w)
    b = on + w if nxt is None else min(on + w, int(nxt) - int(20 * ms))
    sel = ep[(ep >= a) & (ep <= b)]
    if len(sel) < 8:
        return None
    per = np.diff(sel).astype(float)
    tc = (sel[:-1] + sel[1:]) / 2.0
    cents = 1200 * np.log2(sr / per / 440.0)
    c_prev = 1200 * np.log2(f_prev / 440.0)
    c_new = 1200 * np.log2(f_new / 440.0)
    # drop octave slips and outliers: keep points within 300 cents of either note
    ok = (np.abs(cents - c_prev) < 300) | (np.abs(cents - c_new) < 300)
    lo_c, hi_c = min(c_prev, c_new) - 300, max(c_prev, c_new) + 300
    ok &= (cents > lo_c) & (cents < hi_c)
    tc, cents = tc[ok], cents[ok]
    if len(tc) < 8 or abs(c_new - c_prev) < p["min_step_cents"]:
        return None
    t = (tc - on) / sr

    def model(q):
        c0, c1, m, s, v, f, ph = q
        return c0 + (c1 - c0) / (1 + np.exp(-(t - m) / s)) + v * np.sin(2 * np.pi * f * t + ph)

    best = None
    for ph0 in (0.0, np.pi / 2, np.pi, 3 * np.pi / 2):
        q0 = [c_prev, c_new, 0.0, 0.015, 20.0, 5.5, ph0]
        try:
            r = least_squares(
                lambda q: model(q) - cents,
                q0,
                bounds=(
                    [c_prev - 200, c_new - 200, -0.15, 0.002, 0.0, 4.0, -10.0],
                    [c_prev + 200, c_new + 200, 0.15, 0.08, 150.0, 8.0, 10.0],
                ),
                method="trf",
                max_nfev=400,
            )
        except ValueError:
            continue
        if best is None or r.cost < best.cost:
            best = r
    if best is None:
        return None
    c0, c1, m, s, v, f, ph = best.x
    rms = float(np.sqrt(2 * best.cost / len(t)))
    k10 = np.log(9.0)  # logistic: 10 % and 90 % at m -+ s ln 9
    return {
        "pitch_start": int(round(on + (m - s * k10) * sr)),
        "pitch_mid": int(round(on + m * sr)),
        "pitch_end": int(round(on + (m + s * k10) * sr)),
        "pitch_fit": {
            "rms_cents": round(rms, 2),
            "vibrato_cents": round(float(v), 2),
            "vibrato_hz": round(float(f), 3),
            "step_cents": round(float(c1 - c0), 2),
        },
    }


def quietest(xs: np.ndarray, sr: int, win_s: float = 0.03) -> tuple[int, float]:
    """Start and mean power of the recording's quietest win_s block (hop win_s / 3)."""
    q = int(win_s * sr)
    if len(xs) <= q:
        return 0, float(np.mean(xs * xs)) if len(xs) else 0.0
    cs = np.concatenate([[0.0], np.cumsum(xs * xs)])
    starts = np.arange(0, len(xs) - q, max(1, q // 3))
    blk = (cs[starts + q] - cs[starts]) / q
    i = int(np.argmin(blk))
    return int(starts[i]), float(blk[i])


def label_notes(
    x: np.ndarray, sr: int, notes: list[dict], overrides: dict | None = None
) -> list[dict]:
    """Landmarks of every note. `notes`: dicts with `onset` (sample) and optional
    `pitch_hz`, sorted by onset; previous and next notes are filled in here."""
    p = settings(overrides)
    xs = prep(x, sr, p)
    notes = sorted(notes, key=lambda h: h["onset"])
    out = []
    cache: dict = {"quiet": quietest(xs, sr)}
    # a quiet block is silence (a noise reference) only if 20 dB under the median block
    q_len = int(0.03 * sr)
    cs = np.concatenate([[0.0], np.cumsum(xs * xs)])
    blk = (cs[q_len::q_len] - cs[:-q_len:q_len][: len(cs[q_len::q_len])]) / q_len
    cache["quiet_ok"] = float(np.median(blk)) * 1e-2 if len(blk) else 0.0
    for i, h in enumerate(notes):
        hint = dict(h)
        if i > 0:
            hint.setdefault("prev_onset", notes[i - 1]["onset"])
            hint.setdefault("prev_pitch_hz", notes[i - 1].get("pitch_hz"))
        if i + 1 < len(notes):
            hint.setdefault("next_onset", notes[i + 1]["onset"])
        out.append(label_note(xs, sr, hint, p, cache))
    return out
