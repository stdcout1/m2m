"""Track T: beat observations -> the chart's tempo_map (tracks/T-tempo-sync.md).

The baseline's steps 2 to 7, shared by every track-T tempo backend:

1. `index_beats`: integer beat indices for detector beats, tolerant to missed and extra
   beats and to double detections (a walk with a local period that also counts intervals
   of 2 to 4 periods, so half-time stretches keep the count).
2. `fit_segments`: robust, continuous piecewise-linear fit of time against beat index.
   A new segment costs a BIC-style penalty and must span `min_segment_beats`, so the map
   splits only where one constant tempo cannot explain the beats. `repair_slips` then
   undoes a beat the indexing inserted or dropped: such a slip looks like a segment one
   beat off its neighbours' common tempo, and is kept as a slip when re-indexing explains
   the beats with fewer segments (penalised misfit).
3. `refine_segment`: per segment, a coarse-to-fine grid search over (centre time, period)
   that maximises a high-rate onset envelope summed on the grid (an inversion of the
   nine-or-null sync fingerprint: instead of measuring a chart's bias, find the grid that
   makes the fingerprint sharpest).
4. `snap_bpm`: integer, then half-integer BPM hypotheses, kept when they are not worse.
4b. `level_evidence`, `level_decision` (track O): a slow tracker tempo is doubled when the
   music and the tracker both count the half-beats (`double_segments`: every measured beat
   keeps its time, a new beat falls halfway between). Metre, downbeat and beat 0 are then
   voted at the chosen level.
5. `vote_meter`: beats per bar and downbeat phase from per-beat downbeat evidence (model
   downbeat probabilities and, optionally, a loudness accent).
6. `first_downbeat`: beat 0 is the first downbeat at or after the music's first onset.
7. `emit_tempo_map`: anchors as integer samples (`piecewise_constant`), or one anchor per
   bar with a warning (`anchored_per_bar`) when no piecewise-constant fit holds.

Everything here works in samples of the canonical audio and returns times as the
envelope or detector sees them. The pipeline subtracts the backend's calibrated bias.
Musical positions in the output are exact (integers and Fractions), never floats.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from scipy.ndimage import gaussian_filter1d, maximum_filter1d

from m2m.dsp import Envelope
from m2m.timebase import fraction_to_beat

FIT_DEFAULTS: dict = {
    # beat indexing and segmentation
    "min_segment_beats": 16,
    "segment_penalty": 3.0,  # times ln(n) per extra segment (2 parameters plus a change point)
    "sigma_floor_ms": 6.0,  # floor of the per-beat jitter (20 ms frames: 20 / sqrt(12) ms)
    "outlier_ms": 25.0,  # beats further than max(this, 4 sigma) from the fit are dropped
    "max_segments_per_minute": 2.0,  # more than this: no piecewise-constant fit holds
    "max_drift_ms": 8.0,  # music drifting more than this from the map: same (envelope_drift_ms)
    "drift_window_beats": 8,
    "max_fit_rms_ms": 20.0,  # detector residual RMS at which the confidence reaches 0
    # index slips: a beat inserted or dropped by the indexing is not a tempo change
    "slip_repair": True,
    "slip_tempo_tol": 0.015,  # the tempos on both sides agree within this (relative)
    "slip_beats_tol": 0.3,  # the segment holds one beat more or less than they predict, +- this
    "slip_penalty": 1.0,  # times ln(n): a slip's cost (its position) against a segment's 3
    # envelope refinement: (smoothing sigma ms, half range ms, step ms) per level
    "refine": True,
    "refine_levels": [[6.0, 35.0, 1.0], [2.0, 4.0, 0.2], [0.75, 0.8, 0.05]],
    "refine_drift_ms": 15.0,  # half range of the end-to-end drift searched at level 1
    "merge_dev_ms": 3.0,  # neighbours whose lines stay this close over both are one segment
    "merge_score_tol": 0.2,  # or whose merged line loses at most this envelope score on each
    "knot_margin_beats": 2,  # beats next to a tempo change left out of refinement
    "knot_move_beats": 3,  # how far the line crossing may move a tempo change
    # simple-BPM prior
    "snap_bpm": True,
    "snap_steps": ["1", "1/2"],  # integer, then half-integer
    "snap_max_bpm": 0.25,  # hypotheses further than this from the refined BPM are skipped
    "snap_dev_ms": 2.0,  # accept when the grids differ by at most this anywhere in the segment
    "snap_score_tol": 0.0,  # or when the score loss is at most this (0: scores as well; None: off)
    # metre and downbeat
    "meters": [3, 4],
    "meter_prior": {"4": 0.05},  # added to a metre's score (common metre wins near-ties)
    "accent_weight": 0.0,  # weight of the loudness-accent evidence against the model's
    "accent_margin_db": 2.0,  # a beat louder than both neighbours by this counts fully
    "accent_cancel_backbeat": True,  # drop accents that repeat every 2 beats (cancel_backbeat)
    # beat 0: first downbeat at or after the first beat where music is present
    "beat0_rule": "presence",  # presence (audible level) | onset (onset strength)
    "start_lead_ms": 40.0,  # beats this far before sample 0 (detector time) still count:
    # the envelope bias (~4 ms) plus a drummer ahead of the beat where a clip starts on it
    "presence_db": 30.0,  # audible: within this of the song's 95th-percentile level
    "onset_rel_threshold": 0.25,  # onset rule: strength >= this * p75
    "onset_window_ms": 20.0,
}


@dataclass
class Segment:
    """Constant tempo between beat indices k0 and k1 (inclusive), time t(k) = tc + (k-kc)*period."""

    k0: int
    k1: int
    kc: float
    tc: float
    period: float
    score: float | None = None
    bpm_exact: Fraction | None = None  # set when a simple-BPM hypothesis was accepted
    info: dict = field(default_factory=dict)

    def time(self, k) -> np.ndarray:
        return self.tc + (np.asarray(k, dtype=np.float64) - self.kc) * self.period

    def bpm(self, sr: int) -> float:
        return 60.0 * sr / self.period


# ------------------------------------------------------------------------------------ #
# Envelopes
# ------------------------------------------------------------------------------------ #


def flux_envelope(
    x: np.ndarray,
    sr: int,
    hop_ms: float = 1.0,
    win_ms: float = 11.6,
    band_hz: tuple[float, float] | None = None,
) -> Envelope:
    """SuperFlux-style onset strength at a high frame rate, computed in blocks so a long
    song never holds the whole spectrogram (same formula as m2m.dsp.spectral_flux: log
    magnitude, max filter over 3 bins on the previous frame, half-wave rectified sum).
    Frame i is centred on sample i * hop. `band_hz` limits the sum to a frequency band."""
    hop = max(1, round(sr * hop_ms / 1000.0))
    n_fft = max(64, int(round(sr * win_ms / 1000.0)))
    n_fft += n_fft % 2
    pad = n_fft // 2
    xp = np.pad(np.asarray(x, dtype=np.float64), (pad, pad + n_fft))
    n_frames = 1 + len(x) // hop
    view = sliding_window_view(xp, n_fft)[::hop][:n_frames]
    window = np.hanning(n_fft + 1)[:-1]
    lo_bin, hi_bin = 0, n_fft // 2 + 1
    if band_hz is not None:
        lo_bin = max(0, int(round(band_hz[0] * n_fft / sr)))
        hi_bin = min(hi_bin, max(lo_bin + 2, int(round(band_hz[1] * n_fft / sr))))
    out = np.zeros(n_frames, dtype=np.float64)
    prev_ref = None
    block = 4096
    for start in range(0, n_frames, block):
        mag = np.abs(np.fft.rfft(view[start : start + block] * window, axis=1))[:, lo_bin:hi_bin]
        s = np.log1p(100.0 * mag)
        ref = maximum_filter1d(s, size=3, axis=1)
        diff = np.empty_like(s)
        diff[1:] = s[1:] - ref[:-1]
        diff[0] = s[0] - prev_ref if prev_ref is not None else 0.0
        out[start : start + len(s)] = np.maximum(diff, 0.0).sum(axis=1)
        prev_ref = ref[-1]
    return Envelope(out, hop, 0)


def loudness_db(x: np.ndarray, sr: int, win_ms: float = 5.0) -> Envelope:
    """Short-window RMS level in dB at a 1 ms hop (for the accent evidence)."""
    hop = max(1, round(sr / 1000.0))
    w = max(hop, int(round(sr * win_ms / 1000.0)))
    c = np.concatenate([[0.0], np.cumsum(np.asarray(x, dtype=np.float64) ** 2)])
    starts = np.arange(0, len(x), hop)
    ends = np.minimum(starts + w, len(x))
    rms = np.sqrt((c[ends] - c[starts]) / np.maximum(ends - starts, 1))
    return Envelope(20 * np.log10(rms + 1e-6), hop, 0)


# ------------------------------------------------------------------------------------ #
# 1. Beat indexing
# ------------------------------------------------------------------------------------ #


def _global_period(t: np.ndarray) -> float:
    ioi = np.diff(t)
    p = float(np.median(ioi))
    sel = ioi[(ioi > 0.7 * p) & (ioi < 1.4 * p)]
    return float(np.median(sel)) if len(sel) else p


def local_periods(t: np.ndarray, p_glob: float, half_window: int = 9) -> np.ndarray:
    """Local beat period at every detector beat: the median of the period estimates from
    nearby intervals. An interval of about one period (0.6 to 1.6 global periods) gives
    itself; one of about m = 2 to 4 periods (within 15 %) gives interval / m, so a stretch
    where the detector follows every other beat still has estimates. A close pair (a double
    detection, under half a period apart) gives none, and neither do the intervals on
    either side of it: one ends early and the other starts late. With fewer than 3
    estimates nearby, the global period."""
    ioi = np.diff(t)
    r = ioi / p_glob
    m = np.where(r < 1.6, 1.0, np.rint(r))
    ok = ((r >= 0.6) & (r < 1.6)) | ((m >= 2) & (m <= 4) & (np.abs(r / m - 1.0) <= 0.15))
    double = r < 0.5
    near_double = double.copy()
    near_double[1:] |= double[:-1]
    near_double[:-1] |= double[1:]
    est = np.where(ok & ~near_double, ioi / np.maximum(m, 1.0), np.nan)
    out = np.full(len(t), p_glob)
    for i in range(1, len(t)):
        lo, hi = max(0, i - half_window), min(len(est), i + half_window - 1)
        near = est[lo:hi][np.isfinite(est[lo:hi])]
        if len(near) >= 3:
            out[i] = float(np.median(near))
    return out


def index_beats(t: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Integer beat indices for sorted detector beat times (samples).

    Walks the beats with a local period (`local_periods`). An interval of n periods advances
    the index by n; a beat far off any whole number of periods from the last kept beat is
    dropped. Of a close pair (a double detection, the two within half a period), the beat
    nearer the expected position is kept. Returns (indices, kept mask); indices of dropped
    beats are -1.
    """
    t = np.asarray(t, dtype=np.float64)
    n = len(t)
    idx = np.full(n, -1, dtype=np.int64)
    keep = np.zeros(n, dtype=bool)
    if n < 4:
        raise ValueError("fewer than 4 beats: cannot fit a tempo")
    p_loc = local_periods(t, _global_period(t))
    idx[0], keep[0] = 0, True
    last_t, last_k = t[0], 0
    for i in range(1, n):
        steps = (t[i] - last_t) / p_loc[i]
        r = int(round(steps))
        if r < 1 or abs(steps - r) > 0.3:
            continue
        if i + 1 < n and t[i + 1] - t[i] < 0.5 * p_loc[i]:
            s2 = (t[i + 1] - last_t) / p_loc[i]
            if int(round(s2)) == r and abs(s2 - r) < abs(steps - r):
                continue  # the next beat of the pair fits the grid better
        last_k += r
        last_t = t[i]
        idx[i], keep[i] = last_k, True
    return idx, keep


# ------------------------------------------------------------------------------------ #
# 2. Robust piecewise-linear fit
# ------------------------------------------------------------------------------------ #


def jitter_sigma(k: np.ndarray, t: np.ndarray, floor: float) -> float:
    """Per-beat jitter from second differences of consecutive beats (robust to tempo
    changes): var(t[i+1] - 2 t[i] + t[i-1]) = 6 sigma^2 for independent jitter."""
    dk = np.diff(k)
    ok = (dk[1:] == 1) & (dk[:-1] == 1)
    d2 = (t[2:] - 2 * t[1:-1] + t[:-2])[ok]
    if len(d2) < 5:
        return floor
    mad = float(np.median(np.abs(d2 - np.median(d2))))
    return max(floor, 1.4826 * mad / np.sqrt(6.0))


def _segment_costs(k: np.ndarray, t: np.ndarray):
    """SSE of the OLS line through points [i, j) from prefix sums."""
    z = np.zeros(1)
    S1 = np.concatenate([z, np.cumsum(np.ones_like(k))])
    Sk = np.concatenate([z, np.cumsum(k)])
    St = np.concatenate([z, np.cumsum(t)])
    Skk = np.concatenate([z, np.cumsum(k * k)])
    Skt = np.concatenate([z, np.cumsum(k * t)])
    Stt = np.concatenate([z, np.cumsum(t * t)])

    def sse(i: np.ndarray, j: int) -> np.ndarray:
        n = S1[j] - S1[i]
        sk, st = Sk[j] - Sk[i], St[j] - St[i]
        skk, skt, stt = Skk[j] - Skk[i], Skt[j] - Skt[i], Stt[j] - Stt[i]
        vk = skk - sk * sk / n
        ckt = skt - sk * st / n
        vt = stt - st * st / n
        with np.errstate(divide="ignore", invalid="ignore"):
            out = vt - np.where(vk > 0, ckt * ckt / vk, 0.0)
        return np.maximum(out, 0.0)

    return sse


def segment_dp(k: np.ndarray, t: np.ndarray, sigma: float, penalty: float, min_beats: int):
    """Optimal partition of the points into constant-tempo runs: minimise
    sum(SSE / sigma^2) + penalty * (segments - 1), each run spanning >= min_beats beats.
    Returns the start positions (point indices) of the runs."""
    n = len(k)
    sse = _segment_costs(k.astype(np.float64), t)
    F = np.full(n + 1, np.inf)
    F[0] = -penalty
    back = np.zeros(n + 1, dtype=np.int64)
    for j in range(2, n + 1):
        # runs [i, j) must span at least min_beats beats (except a run covering everything)
        i = np.arange(0, j - 1)
        span = k[j - 1] - k[i] + 1
        ok = (span >= min_beats) | ((i == 0) & (j == n))
        ok &= np.isfinite(F[i])
        if not ok.any():
            continue
        i = i[ok]
        c = F[i] + sse(i, j) / sigma**2 + penalty
        m = int(np.argmin(c))
        F[j], back[j] = c[m], i[m]
    starts = []
    j = n
    while j > 0:
        i = int(back[j])
        starts.append(i)
        j = i
    return sorted(starts)


def spline_fit(k: np.ndarray, t: np.ndarray, knots: list[int]) -> np.ndarray:
    """Continuous piecewise-linear least squares: t = c0 + c1 k + sum d_j max(0, k - knot_j)."""
    k = k.astype(np.float64)
    cols = [np.ones_like(k), k] + [np.maximum(0.0, k - kn) for kn in knots]
    A = np.stack(cols, axis=1)
    coef, *_ = np.linalg.lstsq(A, t, rcond=None)
    return coef


def spline_eval(coef: np.ndarray, knots: list[int], k) -> np.ndarray:
    k = np.asarray(k, dtype=np.float64)
    out = coef[0] + coef[1] * k
    for kn, d in zip(knots, coef[2:], strict=True):
        out = out + d * np.maximum(0.0, k - kn)
    return out


@dataclass
class FitResult:
    segments: list[Segment]
    knots: list[int]
    coef: np.ndarray
    sigma: float
    rms: float
    n_used: int
    n_dropped: int
    holds: bool  # a piecewise-constant map explains the beats
    reason: str = ""


def fit_segments(k: np.ndarray, t: np.ndarray, sr: int, p: dict) -> FitResult:
    ms = sr / 1000.0
    k = np.asarray(k, dtype=np.int64)
    t = np.asarray(t, dtype=np.float64)
    use = np.ones(len(k), dtype=bool)
    knots: list[int] = []
    coef = np.zeros(2)
    sigma = p["sigma_floor_ms"] * ms
    for _ in range(4):
        kk, tt = k[use], t[use]
        sigma = jitter_sigma(kk, tt, p["sigma_floor_ms"] * ms)
        pen = p["segment_penalty"] * np.log(max(len(kk), 2))
        starts = segment_dp(kk, tt, sigma, pen, p["min_segment_beats"])
        knots = [int(kk[s]) for s in starts[1:]]
        coef = spline_fit(kk, tt, knots)
        res = t - spline_eval(coef, knots, k)
        r_used = res[use]
        s_r = 1.4826 * float(np.median(np.abs(r_used - np.median(r_used))))
        thr = max(p["outlier_ms"] * ms, 4.0 * s_r)
        new_use = np.abs(res) <= thr
        if new_use.sum() < 4 or np.array_equal(new_use, use):
            break
        use = new_use
    kk, tt = k[use], t[use]
    res = tt - spline_eval(coef, knots, kk)
    rms = float(np.sqrt(np.mean(res**2)))
    bounds = [int(kk[0])] + knots + [int(kk[-1])]
    segments = []
    for a, b in zip(bounds[:-1], bounds[1:], strict=True):
        ta, tb = spline_eval(coef, knots, [a, b])
        kc = 0.5 * (a + b)
        segments.append(Segment(a, b, kc, 0.5 * (ta + tb), (tb - ta) / max(b - a, 1)))
    minutes = (tt[-1] - tt[0]) / sr / 60.0
    holds, reason = True, ""
    if len(segments) - 1 > p["max_segments_per_minute"] * max(minutes, 0.5):
        holds, reason = False, f"{len(segments)} tempo segments in {minutes:.1f} min"
    return FitResult(
        segments, knots, coef, sigma, rms, int(use.sum()), int((~use).sum()), holds, reason
    )


def robust_cost(
    k: np.ndarray, t: np.ndarray, knots: list[int], coef: np.ndarray, sigma: float, thr: float
) -> float:
    """sum(min(residual, thr)^2) / sigma^2: the fit's misfit with each beat's share capped
    (an outlier costs the same whichever fit leaves it out)."""
    res = t - spline_eval(coef, knots, k)
    return float(np.sum(np.minimum(res**2, thr**2)) / sigma**2)


def _robust_line(k: np.ndarray, t: np.ndarray, thr: float) -> tuple[float, float]:
    """(intercept, slope) of a line through the points, refitted once without the points
    further than thr from the first fit."""
    c1, c0 = np.polyfit(k.astype(np.float64), t, 1)
    ok = np.abs(t - c0 - c1 * k) <= thr
    if ok.sum() >= 2 and not ok.all():
        c1, c0 = np.polyfit(k[ok].astype(np.float64), t[ok], 1)
    return float(c0), float(c1)


def _apply_slip(k: np.ndarray, t: np.ndarray, q: int, shift: int):
    """Indices from position q on moved by -shift; of two beats left on one index, the one
    further from the line through their neighbours is dropped."""
    k2 = k.copy()
    k2[q:] -= shift
    keep = np.ones(len(k2), dtype=bool)
    dup = np.nonzero(np.diff(k2) <= 0)[0]
    for i in dup:  # i and i + 1 share an index (shift +1 only)
        lo, hi = max(0, i - 4), min(len(k2), i + 6)
        sel = np.arange(lo, hi)
        sel = sel[(sel != i) & (sel != i + 1)]
        if len(sel) >= 2:
            c1, c0 = np.polyfit(k2[sel].astype(np.float64), t[sel], 1)
            r = np.abs(t[[i, i + 1]] - (c0 + c1 * k2[[i, i + 1]]))
            keep[i + int(r[1] > r[0])] = False
        else:
            keep[i + 1] = False
    return k2[keep], t[keep]


def find_slip(k: np.ndarray, t: np.ndarray, fit: FitResult, sr: int, p: dict):
    """An index slip the segmentation took for a tempo change, or None.

    The indexing can insert or drop one beat (a double detection read as a beat, a gap read
    as one beat too many or too few). A continuous piecewise-linear fit cannot jump a whole
    period, so it absorbs the slip in a segment whose tempo differs from both neighbours'
    by one beat over its span, and the tempo after it returns to the tempo before. For each
    such segment (both neighbours within slip_tempo_tol of each other; at the first or last
    segment, its one neighbour), the slip is placed where one line through the segment and
    its neighbours fits best, and the whole fit is redone on the corrected indices. Kept
    when the misfit plus penalties (3 ln n a segment, slip_penalty ln n a slip) is lower.
    Returns (k, t, record) or None."""
    segs = fit.segments
    if len(segs) < 2:
        return None
    ms = sr / 1000.0
    thr = max(p["outlier_ms"] * ms, 4.0 * fit.sigma)
    ln_n = np.log(max(len(k), 2))
    pen = p["segment_penalty"] * ln_n
    base = robust_cost(k, t, fit.knots, fit.coef, fit.sigma, thr) + pen * len(fit.knots)
    best = None
    for j, b in enumerate(segs):
        nb = [segs[i] for i in (j - 1, j + 1) if 0 <= i < len(segs)]
        per = np.array([s.period for s in nb])
        if per.max() - per.min() > p["slip_tempo_tol"] * per.mean():
            continue
        w = np.array([s.k1 - s.k0 for s in nb], dtype=np.float64)
        p_ref = float(np.sum(w * per) / max(w.sum(), 1.0))
        extra = (b.k1 - b.k0) * (1.0 - b.period / p_ref)  # index steps beyond the beats
        shift = int(round(extra))
        if abs(shift) != 1 or abs(extra - shift) > p["slip_beats_tol"]:
            continue
        # Where in the segment: the line through the neighbours' beats (the shift applied
        # after the segment), then the position that puts each beat on its nearer side
        # (Cauchy loss with scale thr, so beats far off both sides decide nothing)
        lo_k, hi_k = min(s.k0 for s in [b, *nb]), max(s.k1 for s in [b, *nb])
        m = int(p["knot_move_beats"])
        pos = np.arange(len(k))
        qr = pos[(k > b.k0 - m) & (k < b.k1 + m)]
        if len(qr) == 0:
            continue
        span = (k >= lo_k) & (k <= hi_k)
        before, after = span & (pos < qr[0]), span & (pos > qr[-1])
        if before.sum() + after.sum() < 4:
            continue
        c0, c1 = _robust_line(
            np.concatenate([k[before], k[after] - shift]),
            np.concatenate([t[before], t[after]]),
            thr,
        )
        rho0 = np.log1p(((t[qr] - c0 - c1 * k[qr]) / thr) ** 2)
        rho1 = np.log1p(((t[qr] - c0 - c1 * (k[qr] - shift)) / thr) ** 2)
        cost_q = np.concatenate([[0.0], np.cumsum(rho0)]) + np.concatenate(
            [np.cumsum(rho1[::-1])[::-1], [0.0]]
        )
        jq = int(np.argmin(cost_q))
        q = int(qr[jq]) if jq < len(qr) else int(qr[-1]) + 1
        if q >= len(k):
            continue
        k2, t2 = _apply_slip(k, t, q, shift)
        fit2 = fit_segments(k2, t2, sr, p)
        cost = (
            robust_cost(k2, t2, fit2.knots, fit2.coef, fit.sigma, thr)
            + pen * len(fit2.knots)
            + p["slip_penalty"] * ln_n
            + (len(t) - len(t2)) * thr**2 / fit.sigma**2  # a dropped beat counts as an outlier
        )
        if cost < base and (best is None or cost < best[0]):
            rec = {
                "beat": int(k[q]),  # first beat index moved (before the move)
                "shift": -shift,
                "segment": [b.k0, b.k1],
                "segment_bpm": b.bpm(sr),
                "neighbour_bpm": 60.0 * sr / p_ref,
                "cost_before": base,
                "cost_after": cost,
            }
            best = (cost, k2, t2, rec)
    return None if best is None else best[1:]


def repair_slips(k: np.ndarray, t: np.ndarray, fit: FitResult, sr: int, p: dict, max_slips=4):
    """Apply find_slip until none is left: returns (k, t, fit, records)."""
    log = []
    for _ in range(max_slips):
        found = find_slip(k, t, fit, sr, p)
        if found is None:
            break
        k, t, rec = found
        fit = fit_segments(k, t, sr, p)
        log.append(rec)
    return k, t, fit, log


# ------------------------------------------------------------------------------------ #
# 3. Envelope refinement
# ------------------------------------------------------------------------------------ #


def _smoothed(env: Envelope, sigma_ms: float, sr: int) -> Envelope:
    s = sigma_ms * sr / 1000.0 / env.hop
    return Envelope(
        gaussian_filter1d(env.values, s) if s > 0.3 else env.values, env.hop, env.offset
    )


def _score_grid(env: Envelope, ks, kc, tcs, periods) -> np.ndarray:
    """Mean envelope value on the grid for every (tc, period) pair: shape (len(tcs), len(periods))."""
    rel = (np.asarray(ks, dtype=np.float64) - kc)[None, None, :]
    out = np.empty((len(tcs), len(periods)))
    x = np.arange(len(env.values))
    step = max(1, 2_000_000 // max(1, len(periods) * len(ks)))
    for a in range(0, len(tcs), step):
        times = tcs[a : a + step, None, None] + rel * periods[None, :, None]
        f = (times - env.offset) / env.hop
        out[a : a + step] = np.interp(f, x, env.values, left=0.0, right=0.0).mean(axis=-1)
    return out


def refine_segment(seg: Segment, env: Envelope, sr: int, p: dict, ks=None) -> Segment:
    """Coarse-to-fine search over (centre time, period) maximising the envelope on the grid."""
    ms = sr / 1000.0
    ks = np.arange(seg.k0, seg.k1 + 1) if ks is None else np.asarray(ks)
    half = max(1.0, float(np.max(np.abs(ks - seg.kc))))
    tc, period = seg.tc, seg.period
    drift = p["refine_drift_ms"] * ms
    history = []
    for sigma_ms, rng_ms, step_ms in p["refine_levels"]:
        e = _smoothed(env, sigma_ms, sr)
        n_t = int(round(rng_ms / step_ms))
        tcs = tc + np.arange(-n_t, n_t + 1) * step_ms * ms
        n_p = max(1, int(round(min(drift, rng_ms * ms) / (step_ms * ms))))
        periods = period + np.arange(-n_p, n_p + 1) * (step_ms * ms) / half
        sc = _score_grid(e, ks, seg.kc, tcs, periods)
        a, b = np.unravel_index(int(np.argmax(sc)), sc.shape)
        tc, period = float(tcs[a]), float(periods[b])
        history.append({"sigma_ms": sigma_ms, "score": float(sc[a, b])})
        drift = rng_ms * ms  # later levels search the same span in drift as in phase
    out = Segment(seg.k0, seg.k1, seg.kc, tc, period, history[-1]["score"])
    out.info = {
        "lsq_tc": seg.tc,
        "lsq_period": seg.period,
        "shift_ms": (tc - seg.tc) / ms,
        "levels": history,
    }
    return out


def phase_only(seg: Segment, env_fine: Envelope, period: float, sr: int, p: dict, ks):
    """Best centre time at a fixed period, searched at the finest level."""
    ms = sr / 1000.0
    half = max(1.0, float(np.max(np.abs(ks - seg.kc))))
    dev = abs(period - seg.period) * half
    sigma_ms, rng_ms, step_ms = p["refine_levels"][-1]
    n_t = int(round((rng_ms * ms + dev) / (step_ms * ms)))
    tcs = seg.tc + np.arange(-n_t, n_t + 1) * step_ms * ms
    sc = _score_grid(env_fine, ks, seg.kc, tcs, np.array([period]))[:, 0]
    a = int(np.argmax(sc))
    return float(tcs[a]), float(sc[a])


# ------------------------------------------------------------------------------------ #
# 4. Simple-BPM prior
# ------------------------------------------------------------------------------------ #


def snap_bpm(seg: Segment, env: Envelope, sr: int, p: dict, ks=None) -> Segment:
    """Try integer, then half-integer BPM. Keep the first hypothesis whose grid differs from
    the refined one by at most snap_dev_ms over the segment, or whose envelope score is
    within snap_score_tol of the refined score (by default: at least as good; on loosely
    played music the refined line can sit in a local optimum of the envelope score)."""
    ms = sr / 1000.0
    ks = np.arange(seg.k0, seg.k1 + 1) if ks is None else np.asarray(ks)
    half = max(1.0, float(np.max(np.abs(ks - seg.kc))))
    env_fine = _smoothed(env, p["refine_levels"][-1][0], sr)
    ref_score = seg.score
    if ref_score is None:
        _, ref_score = phase_only(seg, env_fine, seg.period, sr, p, ks)
    bpm = seg.bpm(sr)
    tried = []
    for step in p["snap_steps"]:
        q = Fraction(step)
        hyp = Fraction(round(Fraction(bpm) / q)) * q
        if abs(float(hyp) - bpm) > p["snap_max_bpm"]:
            tried.append({"bpm": str(hyp), "skipped": "too far"})
            continue
        period = float(60 * sr / hyp)
        dev_ms = abs(period - seg.period) * half / ms
        tc, score = phase_only(seg, env_fine, period, sr, p, ks)
        loss = 1.0 - score / ref_score if ref_score > 0 else 1.0
        tol = p["snap_score_tol"]
        ok = dev_ms <= p["snap_dev_ms"] or (tol is not None and loss <= tol)
        tried.append({"bpm": str(hyp), "dev_ms": dev_ms, "score_loss": loss, "accepted": ok})
        if ok:
            out = Segment(seg.k0, seg.k1, seg.kc, tc, period, score, hyp, dict(seg.info))
            out.info["snap"] = tried
            return out
    seg.info["snap"] = tried
    return seg


# ------------------------------------------------------------------------------------ #
# 4b. Beat level (track O, docs/tracks/O.md)
# ------------------------------------------------------------------------------------ #

LEVEL_DEFAULTS: dict = {
    "level_rule": "double_slow",  # double_slow | off (the tracker's level, as before 0.5.0)
    "level_max_bpm": 95.0,  # a tracker tempo under this may be doubled; none above
    # the tracker counts the half-beats: its beat logit there, this quantile over the song...
    "level_half_quantile": 90.0,
    "level_half_logit": -8.0,  # ...is above this (sigmoid 3.4e-4; a sure "no beat" is -11)
    # the music plays the half-beat's own half: hi-hat band onset strength at the quarter-beats
    # over that at the beats (medians over the song) above this
    "level_hat_ratio": 0.6,
    "level_hat_band_hz": [6000.0, 16000.0],
    "level_min_onsets_per_beat": 1.0,  # and onsets at all (a soft pad's quarter-beats are noise)
}


def segments_bpm(segs: list[Segment], sr: int) -> float:
    """The tempo covering most of the fit: the duration-weighted median segment BPM."""
    rows = sorted((s.bpm(sr), max(s.k1 - s.k0, 1) * s.period) for s in segs)
    total, acc = sum(w for _, w in rows), 0.0
    for bpm, w in rows:
        acc += w
        if 2 * acc >= total:
            return bpm
    return rows[-1][0]


def _bpm_text(x: float) -> str:
    return f"{x:.3f}".rstrip("0").rstrip(".")


def double_segments(segs: list[Segment]) -> list[Segment]:
    """The same grid at twice the beat rate: beat index k becomes 2k and the period halves, so
    every measured beat keeps its time and a new beat falls halfway between two of them (as
    `m2m run --double-tempo` does to a finished map)."""
    return [
        Segment(
            2 * s.k0,
            2 * s.k1,
            2 * s.kc,
            s.tc,
            s.period / 2,
            s.score,
            None if s.bpm_exact is None else 2 * s.bpm_exact,
            {**s.info, "level": "doubled"},
        )
        for s in segs
    ]


def _frame_max(values: np.ndarray, frames: np.ndarray, half_width: int) -> np.ndarray:
    """Max of `values` within +-half_width frames of each (rounded) frame; -inf outside."""
    v = np.asarray(values, dtype=np.float64)
    out = np.full(len(frames), -np.inf)
    for i, c in enumerate(np.round(np.asarray(frames, dtype=np.float64)).astype(int)):
        a, b = max(0, c - half_width), min(len(v), c + half_width + 1)
        if b > a:
            out[i] = v[a:b].max()
    return out


def onset_rate(env: Envelope, sr: int, n_samples: int) -> float:
    """Onsets per second: local maxima (+-30 ms) of the envelope smoothed by 3 ms, above
    twice its median."""
    ms = sr / 1000.0
    v = gaussian_filter1d(env.values, max(3.0 * ms / env.hop, 1e-3))
    size = 2 * int(round(30.0 * ms / env.hop)) + 1
    peaks = (v == maximum_filter1d(v, size)) & (v > 2.0 * np.median(v) + 1e-9)
    return float(peaks.sum() / (n_samples / sr))


def level_evidence(
    segs: list[Segment],
    sr: int,
    n_samples: int,
    beat_logits: np.ndarray,
    fps: float,
    env: Envelope,
    hat_env: Envelope,
    p: dict,
) -> dict:
    """What the beat-level rule reads, on the slow grid's beats (k), half-beats (k + 1/2) and
    quarter-beats (k + 1/4), every one inside the audio:
    - half_logit: the tracker's beat logit (max within one frame) at the half-beats, the
      `level_half_quantile` over the song;
    - hat_ratio: median peak (+-15 ms) of the hi-hat band envelope at the quarter-beats over
      its median at the beats;
    - onsets_per_beat: `onset_rate` of the full-band envelope per slow beat."""
    bpm = segments_bpm(segs, sr)
    k_lo, k_hi = beat_range(segs, n_samples)
    ks = np.arange(k_lo, k_hi).astype(np.float64)  # each one's half-beat is inside the audio
    t0, t2, t4 = grid_time(segs, ks), grid_time(segs, ks + 0.5), grid_time(segs, ks + 0.25)
    half = _frame_max(beat_logits, t2 / sr * fps, 1)
    w = int(round(15.0 * sr / 1000.0 / hat_env.hop))
    hat0 = _frame_max(hat_env.values, hat_env.frame_of(t0), w)
    hat4 = _frame_max(hat_env.values, hat_env.frame_of(t4), w)
    inside = np.isfinite(half) & np.isfinite(hat0) & np.isfinite(hat4)
    if inside.sum() < 8:
        return {"tracker_bpm": bpm, "beats": int(inside.sum())}
    half, hat0, hat4 = half[inside], hat0[inside], hat4[inside]
    return {
        "tracker_bpm": bpm,
        "beats": int(inside.sum()),
        "half_logit": float(np.percentile(half, p["level_half_quantile"])),
        "hat_ratio": float(np.median(hat4) / max(float(np.median(hat0)), 1e-9)),
        "onsets_per_beat": onset_rate(env, sr, n_samples) * 60.0 / bpm,
    }


def level_decision(ev: dict, p: dict) -> int:
    """2 (double the tracker's level) or 1, from `level_evidence` and the rule's thresholds."""
    if p["level_rule"] not in ("off", "double_slow"):
        raise ValueError(f"unknown level_rule {p['level_rule']!r} (double_slow or off)")
    if p["level_rule"] == "off" or ev["tracker_bpm"] >= p["level_max_bpm"] or ev["beats"] < 8:
        return 1
    ok = (
        ev["half_logit"] > p["level_half_logit"]
        and ev["hat_ratio"] > p["level_hat_ratio"]
        and ev["onsets_per_beat"] >= p["level_min_onsets_per_beat"]
    )
    return 2 if ok else 1


# ------------------------------------------------------------------------------------ #
# 5. Metre and downbeat phase
# ------------------------------------------------------------------------------------ #


def accent_evidence(loud: Envelope, times: np.ndarray, sr: int, margin_db: float) -> np.ndarray:
    """Per beat: how much louder (peak short-time level just after the beat) it is than both
    neighbouring beats, as a fraction of margin_db, clipped to [0, 1]."""
    lo = int(round(0.010 * sr))
    hi = int(round(0.040 * sr))
    level = np.empty(len(times))
    v = loud.values
    for i, t in enumerate(times):
        a = int(max(0, (t - lo - loud.offset) // loud.hop))
        b = int(min(len(v), (t + hi - loud.offset) // loud.hop + 1))
        level[i] = v[a:b].max() if b > a else -120.0
    nb = np.full(len(times), np.inf)
    nb[1:-1] = np.maximum(level[:-2], level[2:])
    return np.clip((level - nb) / margin_db, 0.0, 1.0)


def accent_for_vote(loud: Envelope, times: np.ndarray, sr: int, p: dict) -> np.ndarray:
    acc = accent_evidence(loud, times, sr, p["accent_margin_db"])
    return cancel_backbeat(acc) if p["accent_cancel_backbeat"] else acc


def cancel_backbeat(acc: np.ndarray) -> np.ndarray:
    """Remove the part of the accent that repeats every 2 beats. A backbeat (snare on 2 and
    4, louder than the kick on 1 and 3) accents every other beat and says nothing about the
    bar line; a bar accent (beat 1 only) has no accent 2 beats away and passes unchanged."""
    acc = np.asarray(acc, dtype=np.float64)
    nb = np.zeros(len(acc))
    cnt = np.zeros(len(acc))
    nb[2:] += acc[:-2]
    cnt[2:] += 1
    nb[:-2] += acc[2:]
    cnt[:-2] += 1
    return np.clip(acc - nb / np.maximum(cnt, 1), 0.0, 1.0)


def vote_meter(ks: np.ndarray, evidence: list[tuple[float, np.ndarray]], p: dict) -> dict:
    """Score every (beats per bar, phase) by the contrast of downbeat evidence on the bar
    lines against the other beats: sum over sources of weight * (mean on - mean off)."""
    rows = []
    best = None
    for bpb in p["meters"]:
        prior = float(p["meter_prior"].get(str(bpb), 0.0))
        for ph in range(bpb):
            on = (ks - ph) % bpb == 0
            if on.sum() == 0 or (~on).sum() == 0:
                continue
            parts = [w * float(x[on].mean() - x[~on].mean()) for w, x in evidence if w != 0]
            s = sum(parts) + prior
            rows.append({"beats_per_bar": bpb, "phase": ph, "score": s, "parts": parts})
            if best is None or s > best["score"]:
                best = rows[-1]
    if best is None:
        raise ValueError("no metre candidate")
    others = [r["score"] for r in rows if r is not best]
    best = dict(best)
    best["margin"] = best["score"] - (max(others) if others else 0.0)
    best["candidates"] = rows
    return best


# ------------------------------------------------------------------------------------ #
# 6. Beat 0
# ------------------------------------------------------------------------------------ #


def beat_strengths(env: Envelope, times: np.ndarray, sr: int, window_ms: float) -> np.ndarray:
    w = window_ms * sr / 1000.0
    v = env.values
    out = np.zeros(len(times))
    for i, t in enumerate(times):
        a = int(max(0, np.floor(env.frame_of(t - w))))
        b = int(min(len(v), np.ceil(env.frame_of(t + w)) + 1))
        out[i] = v[a:b].max() if b > a else 0.0
    return out


def first_onset_beat(ks: np.ndarray, strength: np.ndarray, rel: float) -> int:
    """First beat with an onset that is followed by onsets on at least 2 of the next 4 beats
    (so one stray noise before the music does not move beat 0)."""
    ref = float(np.percentile(strength, 75)) if len(strength) else 0.0
    on = strength >= rel * ref
    for i in range(len(ks)):
        if on[i] and on[i + 1 : i + 5].sum() >= min(2, len(ks) - i - 1):
            return int(ks[i])
    return int(ks[0])


def presence(
    loud: Envelope, times: np.ndarray, period: float, sr: int, rel_db: float
) -> np.ndarray:
    """Per beat: is the audio audible in the half beat after it (peak short-time level within
    rel_db of the song's 95th-percentile level)? Catches music whose attacks are too soft
    for the onset envelope (pads, bowed sounds)."""
    v = loud.values
    ref = float(np.percentile(v, 95))
    lo = int(round(0.010 * sr))
    hi = int(round(min(0.5 * period, 0.150 * sr)))
    out = np.zeros(len(times), dtype=bool)
    for i, t in enumerate(times):
        a = int(max(0, (t - lo - loud.offset) // loud.hop))
        b = int(min(len(v), (t + hi - loud.offset) // loud.hop + 1))
        out[i] = b > a and v[a:b].max() >= ref - rel_db
    return out


def first_present_beat(ks: np.ndarray, present: np.ndarray) -> int:
    for i in range(len(ks)):
        if present[i] and present[i + 1 : i + 5].sum() >= min(2, len(ks) - i - 1):
            return int(ks[i])
    return int(ks[0])


def first_downbeat(k_first: int, bpb: int, phase: int) -> int:
    return k_first + ((phase - k_first) % bpb)


# ------------------------------------------------------------------------------------ #
# 7. Emission
# ------------------------------------------------------------------------------------ #


def grid_time(segments: list[Segment], k) -> np.ndarray:
    """Time of beat index k on the piecewise grid (first/last segment extrapolate)."""
    k = np.atleast_1d(np.asarray(k, dtype=np.float64))
    out = np.empty_like(k)
    for i, kv in enumerate(k):
        j = 0
        while j + 1 < len(segments) and kv >= segments[j + 1].k0:
            j += 1
        out[i] = segments[j].time(kv)
    return out


def knot_times(segments: list[Segment]) -> list[tuple[int, float]]:
    """(beat index, time) at every interior knot: the two segments' lines at the knot,
    averaged with weights by length (a segment with an exact BPM counts double), so a short,
    poorly constrained segment cannot tilt a long one."""
    out = []
    for a, b in zip(segments[:-1], segments[1:], strict=True):
        k = b.k0
        wa = (a.k1 - a.k0) * (2.0 if a.bpm_exact is not None else 1.0)
        wb = (b.k1 - b.k0) * (2.0 if b.bpm_exact is not None else 1.0)
        out.append((k, (wa * float(a.time(k)) + wb * float(b.time(k))) / max(wa + wb, 1e-9)))
    return out


def _display(seg_bpm: float, exact: Fraction | None) -> str:
    if exact is not None:
        return f"{float(exact):.3f}"
    return f"{seg_bpm:.3f}"


def emit_piecewise(
    segments: list[Segment],
    k_beat0: int,
    k_last: int,
    bpb: int,
    sr: int,
    confidence: float,
    warnings: list[str],
) -> dict:
    """Anchors at beat 0, at every tempo change after beat 0, and at the last beat. A segment
    with an exact BPM ends on a beat count that makes its derived BPM exact where possible."""
    pts: list[tuple[int, float, Segment]] = []
    seg0 = segments[0]
    for j, s in enumerate(segments):
        if s.k0 <= k_beat0 and (j + 1 == len(segments) or segments[j + 1].k0 > k_beat0):
            seg0 = s
    pts.append((k_beat0, float(seg0.time(k_beat0)), seg0))
    for (k, tk), s in zip(knot_times(segments), segments[1:], strict=True):
        if k > k_beat0:
            pts.append((k, tk, s))
    last_seg = pts[-1][2]
    k_end = max(k_last, pts[-1][0] + 1)
    if last_seg.bpm_exact is not None:
        per = Fraction(60 * sr) / last_seg.bpm_exact
        den = per.denominator
        span = k_end - pts[-1][0]
        if span >= 2 * den:
            k_end = pts[-1][0] + (span // den) * den
    anchors = []
    samples = []
    for k, tk, _s in pts:
        sm = int(round(tk))
        samples.append(sm)
        anchors.append({"beat": fraction_to_beat(Fraction(k - k_beat0)), "sample": sm})
    # Last anchor: exact multiple of an exact period from the previous anchor when possible.
    if last_seg.bpm_exact is not None:
        per = Fraction(60 * sr) / last_seg.bpm_exact
        s_end = samples[-1] + round((k_end - pts[-1][0]) * per)
    else:
        s_end = int(round(float(last_seg.time(k_end))))
    anchors.append({"beat": fraction_to_beat(Fraction(k_end - k_beat0)), "sample": int(s_end)})
    for i in range(len(anchors) - 1):
        b0 = Fraction(anchors[i + 1]["beat"][0]) - Fraction(anchors[i]["beat"][0])
        bpm = 60 * sr * float(b0) / (anchors[i + 1]["sample"] - anchors[i]["sample"])
        anchors[i]["display_bpm"] = _display(bpm, pts[i][2].bpm_exact)
    return {
        "kind": "piecewise_constant",
        "anchors": anchors,
        "time_signatures": [{"beat": [0, 0, 1], "numerator": int(bpb), "denominator": 4}],
        "confidence": float(min(1.0, max(0.0, confidence))),
        "warnings": list(warnings),
    }


def emit_per_bar(
    bar_k: list[int], bar_t: list[float], k_beat0: int, bpb: int, confidence: float, warnings
) -> dict:
    anchors = []
    last = None
    for k, t in zip(bar_k, bar_t, strict=True):
        s = int(round(t))
        if last is not None and s <= last:
            continue
        anchors.append({"beat": fraction_to_beat(Fraction(k - k_beat0)), "sample": s})
        last = s
    return {
        "kind": "anchored_per_bar",
        "anchors": anchors,
        "time_signatures": [{"beat": [0, 0, 1], "numerator": int(bpb), "denominator": 4}],
        "confidence": float(min(1.0, max(0.0, confidence))),
        "warnings": list(warnings),
    }


# ------------------------------------------------------------------------------------ #
# Orchestration
# ------------------------------------------------------------------------------------ #


def beat_range(segments: list[Segment], n_samples: int, lead: float = 0.0) -> tuple[int, int]:
    """First and last beat index whose grid time lies inside the audio. `lead` (samples)
    admits beats just before sample 0: the detector sees a sound a few ms early (its bias),
    so a song whose first beat is at sample 0 has its first detected beat before it."""
    s0, s1 = segments[0], segments[-1]
    k_lo = s0.k0 - int(np.floor((float(s0.time(s0.k0)) + lead) / s0.period))
    while float(grid_time(segments, k_lo)[0]) < -lead:
        k_lo += 1
    while k_lo - 1 >= s0.k0 - 10_000 and float(grid_time(segments, k_lo - 1)[0]) >= -lead:
        k_lo -= 1
    k_hi = s1.k1 + int(np.floor((n_samples - 1 - float(s1.time(s1.k1))) / s1.period))
    while float(grid_time(segments, k_hi)[0]) > n_samples - 1:
        k_hi -= 1
    while float(grid_time(segments, k_hi + 1)[0]) <= n_samples - 1:
        k_hi += 1
    return k_lo, k_hi


def _refine_ks(segs: list[Segment], j: int, p: dict) -> np.ndarray:
    """Beats a segment is refined on: its own, minus a margin next to an interior knot,
    where a misplaced knot would put beats of the other tempo inside the segment."""
    m = int(p["knot_margin_beats"])
    s = segs[j]
    a = s.k0 + (m if j > 0 else 0)
    b = s.k1 - (m if j + 1 < len(segs) else 0)
    if b - a < 4:
        a, b = s.k0, s.k1
    return np.arange(a, b + 1)


def refine_all(segs: list[Segment], env: Envelope, sr: int, p: dict) -> list[Segment]:
    return [refine_segment(s, env, sr, p, _refine_ks(segs, j, p)) for j, s in enumerate(segs)]


def _union(a: Segment, b: Segment) -> Segment:
    """One line through two adjacent segments (least squares through both lines' beats)."""
    ks = np.arange(a.k0, b.k1 + 1)
    ts = grid_time([a, b], ks)
    c1, c0 = np.polyfit(ks.astype(float), ts, 1)
    kc = 0.5 * (a.k0 + b.k1)
    return Segment(a.k0, b.k1, kc, c0 + c1 * kc, c1)


def merge_segments(
    segs: list[Segment], env: Envelope | None, sr: int, p: dict
) -> tuple[list[Segment], list[dict]]:
    """Merge neighbours that one line explains: the merged (and refined) line stays within
    merge_dev_ms of each segment's own line over that segment's own beats, or loses at most
    merge_score_tol of the envelope score on either segment's beats (a short segment with
    weak onsets refines poorly, so its own line cannot be trusted to the millisecond).
    Frame-quantised detector beats otherwise split a constant tempo where the quantisation
    pattern changes. One merge at a time, smallest deviation first."""
    ms = sr / 1000.0
    log = []
    e2 = _smoothed(env, p["refine_levels"][1][0], sr) if env is not None else None
    while len(segs) > 1:
        best = None
        for i in range(len(segs) - 1):
            a, b = segs[i], segs[i + 1]
            u = _union(a, b)
            merged = segs[:i] + [u] + segs[i + 2 :]
            if env is not None:
                u = refine_segment(u, env, sr, p, _refine_ks(merged, i, p))
            ka, kb = np.arange(a.k0, a.k1 + 1), np.arange(b.k0, b.k1 + 1)
            dev = max(
                float(np.max(np.abs(u.time(ka) - a.time(ka)))),
                float(np.max(np.abs(u.time(kb) - b.time(kb)))),
            )
            dev /= ms
            loss = 1.0
            if e2 is not None and p["merge_score_tol"] > 0:
                losses = []
                for part, kp in ((a, ka), (b, kb)):
                    own = _score_grid(e2, kp, part.kc, np.array([part.tc]), np.array([part.period]))
                    one = _score_grid(e2, kp, u.kc, np.array([u.tc]), np.array([u.period]))
                    o = float(own[0, 0])
                    losses.append(1.0 - float(one[0, 0]) / o if o > 0 else 0.0)
                loss = max(losses)
            ok = dev <= p["merge_dev_ms"] or loss <= p["merge_score_tol"]
            if best is None or (not ok, dev) < best[0]:
                best = ((not ok, dev), i, u, dev, loss, ok)
        _, i, u, dev, loss, ok = best
        if not ok:
            break
        a, b = segs[i], segs[i + 1]
        log.append({"k0": a.k0, "knot": b.k0, "k1": b.k1, "dev_ms": dev, "score_loss": loss})
        segs = segs[:i] + [u] + segs[i + 2 :]
    return segs, log


def merge_snapped(
    segs: list[Segment], env: Envelope, sr: int, p: dict
) -> tuple[list[Segment], list[dict]]:
    """Neighbours that snapped to the same exact BPM become one segment at that BPM when one
    phase serves both: on each part's beats, the union grid loses at most merge_score_tol of
    the part's own envelope score. A pause or a dropped beat at the same tempo shifts the
    phase and fails the test, so it stays a knot."""
    ms = sr / 1000.0
    e2 = _smoothed(env, p["refine_levels"][1][0], sr)
    e_fine = _smoothed(env, p["refine_levels"][-1][0], sr)
    log = []
    i = 0
    while i < len(segs) - 1:
        a, b = segs[i], segs[i + 1]
        if a.bpm_exact is None or a.bpm_exact != b.bpm_exact:
            i += 1
            continue
        kc = 0.5 * (a.k0 + b.k1)
        wa, wb = a.k1 - a.k0, b.k1 - b.k0
        ta, tb = float(a.time(kc)), float(b.time(kc))
        tc0 = (wa * ta + wb * tb) / max(wa + wb, 1)
        u = Segment(a.k0, b.k1, kc, tc0, a.period, None, a.bpm_exact, dict(a.info))
        merged = segs[:i] + [u] + segs[i + 2 :]
        ks = _refine_ks(merged, i, p)
        n_t = int(np.ceil((abs(ta - tb) / ms + 4.0) / 0.2))
        tcs = tc0 + np.arange(-n_t, n_t + 1) * 0.2 * ms
        sc = _score_grid(e2, ks, kc, tcs, np.array([u.period]))[:, 0]
        u.tc = float(tcs[int(np.argmax(sc))])
        u.tc, u.score = phase_only(u, e_fine, u.period, sr, p, ks)
        losses = []
        for part, j in ((a, i), (b, i + 1)):
            kp = _refine_ks(segs, j, p)
            own = float(
                _score_grid(e2, kp, part.kc, np.array([part.tc]), np.array([part.period]))[0, 0]
            )
            one = float(_score_grid(e2, kp, u.kc, np.array([u.tc]), np.array([u.period]))[0, 0])
            losses.append(1.0 - one / own if own > 0 else 0.0)
        loss = max(losses)
        if loss <= p["merge_score_tol"]:
            log.append(
                {
                    "k0": a.k0,
                    "knot": b.k0,
                    "k1": b.k1,
                    "same_bpm": str(a.bpm_exact),
                    "score_loss": loss,
                }
            )
            segs = merged
        else:
            i += 1
    return segs, log


def relocate_knots(segs: list[Segment], env: Envelope, sr: int, p: dict) -> list[Segment]:
    """Move each tempo change to the beat where the two refined lines cross, then refine
    again on the corrected spans (a few rounds; stops when no knot moves)."""
    orig = [s.k0 for s in segs[1:]]
    for _ in range(3):
        moved = False
        for i in range(len(segs) - 1):
            a, b = segs[i], segs[i + 1]
            if abs(a.period - b.period) < 1e-9:
                continue
            kx = (b.tc - a.tc - b.kc * b.period + a.kc * a.period) / (a.period - b.period)
            # stay within knot_move_beats of the segmentation's knot, and keep both sides
            # at least half the minimum segment length
            lo = max(a.k0 + p["min_segment_beats"] // 2, orig[i] - p["knot_move_beats"])
            hi = min(b.k1 - p["min_segment_beats"] // 2, orig[i] + p["knot_move_beats"])
            if not np.isfinite(kx) or lo >= hi:
                continue
            kn = int(np.clip(round(kx), lo, hi))
            if kn != b.k0:
                segs[i] = Segment(a.k0, kn, 0.5 * (a.k0 + kn), 0.0, a.period, info=a.info)
                segs[i].tc = float(a.time(segs[i].kc))
                segs[i + 1] = Segment(kn, b.k1, 0.5 * (kn + b.k1), 0.0, b.period, info=b.info)
                segs[i + 1].tc = float(b.time(segs[i + 1].kc))
                moved = True
        if not moved:
            break
        segs = refine_all(segs, env, sr, p)
    return segs


def drift_ms(segs: list[Segment], k: np.ndarray, t: np.ndarray, sr: int, p: dict) -> float:
    """The smooth part of the detector beats' residual from the final map: the RMS of its
    moving average over w beats, minus what white jitter of the same RMS leaves after that
    average (RMS / sqrt(w)). Tracker jitter is white and gives about 0; a tempo the map does
    not follow (rubato, a missed change) bends the residual over many beats and does not
    average out. Outliers (beyond max(outlier_ms, 4 robust sigma)) are left out."""
    ms = sr / 1000.0
    w = int(p["drift_window_beats"])
    r = (np.asarray(t, dtype=np.float64) - grid_time(segs, k)) / ms
    r = r - np.median(r)
    mad = 1.4826 * float(np.median(np.abs(r)))
    r = r[np.abs(r) <= max(p["outlier_ms"], 4.0 * mad)]
    if len(r) < 2 * w:
        return 0.0
    sm = np.convolve(r, np.ones(w) / w, mode="valid")
    return float(np.sqrt(max(0.0, float(np.mean(sm**2)) - float(np.mean(r**2)) / w)))


def envelope_drift_ms(
    segs: list[Segment], env: Envelope, sr: int, k_lo: int, k_hi: int, p: dict
) -> tuple[float, list[float]]:
    """Does the music follow the map? Over windows of w beats (hop w/2), the shift of the map
    (within +-40 ms, 1 ms steps) that best aligns it to the onset envelope (6 ms smoothing).
    Windows whose best score is not clearly above their mean over shifts (quiet or
    beatless passages) are skipped. Returns the robust spread (1.4826 MAD) of the shifts and
    the shifts. A map the music follows gives a spread of a few ms; rubato or a missed tempo
    change bends the shifts. Unlike the detector's residual, this does not count the
    detector's own wandering (soft attacks) as drift."""
    ms = sr / 1000.0
    w = int(p["drift_window_beats"])
    e = _smoothed(env, p["refine_levels"][0][0], sr)
    shifts = np.arange(-40, 41) * ms
    out = []
    for a in range(k_lo, k_hi - w + 2, max(1, w // 2)):
        ks = np.arange(a, a + w)
        base = grid_time(segs, ks)
        idx = np.clip(
            np.rint(env.frame_of(base[None, :] + shifts[:, None])).astype(int), 0, len(e.values) - 1
        )
        sc = e.values[idx].mean(axis=1)
        if sc.max() <= 1.2 * sc.mean() or sc.max() <= 0:
            continue
        out.append(float(shifts[int(np.argmax(sc))] / ms))
    if len(out) < 3:
        return 0.0, out
    v = np.asarray(out)
    return float(1.4826 * np.median(np.abs(v - np.median(v)))), out


def piecewise_holds(
    segs: list[Segment], fit: FitResult, sr: int, p: dict, drift: float = 0.0
) -> tuple[bool, str]:
    minutes = max((segs[-1].time(segs[-1].k1) - segs[0].time(segs[0].k0)) / sr / 60.0, 0.0)
    changes = len(segs) - 1
    if changes > max(2.0, p["max_segments_per_minute"] * minutes):
        return False, f"{changes} tempo changes in {minutes:.1f} min"
    if drift > p["max_drift_ms"]:
        return False, f"onsets drift {drift:.1f} ms from the map (8-beat windows)"
    return True, ""


def _lsq_for(segs: list[Segment], fit: FitResult) -> list[Segment]:
    """The detector-only (least-squares) line over each final segment's span, for diagnostics."""
    out = []
    for s in segs:
        ta, tb = spline_eval(fit.coef, fit.knots, [s.k0, s.k1])
        out.append(Segment(s.k0, s.k1, s.kc, 0.5 * (ta + tb), (tb - ta) / max(s.k1 - s.k0, 1)))
    return out


def per_bar_times(
    k: np.ndarray, t: np.ndarray, bar_k: list[int], env: Envelope, sr: int, p: dict, bpb: int
) -> list[float]:
    """Time of each bar line from a local line through the detector beats within one bar on
    either side, refined against the envelope over those beats (phase and period)."""
    out = []
    for kb in bar_k:
        sel = np.abs(k - kb) <= bpb
        if sel.sum() < 3:
            sel = np.argsort(np.abs(k - kb))[: max(3, bpb)]
        c1, c0 = np.polyfit(k[sel].astype(float), t[sel], 1)
        seg = Segment(kb - bpb, kb + bpb, float(kb), c0 + c1 * kb, c1)
        if p["refine"]:
            lp = dict(p)
            lp["refine_levels"] = [lv[:] for lv in p["refine_levels"]]
            lp["refine_levels"][0][1] = min(lp["refine_levels"][0][1], 25.0)
            lp["refine_drift_ms"] = 10.0
            seg = refine_segment(seg, env, sr, lp)
        out.append(float(seg.time(kb)))
    return out


def fit_tempo_map(
    beat_t: np.ndarray,
    sr: int,
    n_samples: int,
    env: Envelope,
    p: dict,
    downbeat_prob=None,
    loud: Envelope | None = None,
    extra_evidence: list | None = None,
    level=None,
) -> tuple[dict, dict]:
    """Detector beats (samples) -> (diagnostics, tempo_map). `downbeat_prob(times)` gives the
    model's downbeat probability at grid times; `loud` enables the accent evidence;
    `extra_evidence` is a list of (weight, f(times) -> per-beat values in [0, 1]).
    `level(segments) -> (factor, info)` chooses the beat level of a piecewise-constant fit
    (step 4b): at factor 2 the segments are doubled before the metre vote."""
    ms = sr / 1000.0
    beat_t = np.sort(np.asarray(beat_t, dtype=np.float64))
    idx, keep = index_beats(beat_t)
    k, t = idx[keep], beat_t[keep]
    fit = fit_segments(k, t, sr, p)
    slips: list[dict] = []
    if p["slip_repair"]:
        k, t, fit, slips = repair_slips(k, t, fit, sr, p)
    segs = fit.segments
    lsq = [Segment(s.k0, s.k1, s.kc, s.tc, s.period) for s in segs]
    merges: list[dict] = []
    if p["refine"]:
        segs = refine_all(segs, env, sr, p)
        segs, merges = merge_segments(segs, env, sr, p)
        segs = relocate_knots(segs, env, sr, p)
        segs, more = merge_segments(segs, env, sr, p)
        merges += more
    else:
        segs, merges = merge_segments(segs, None, sr, p)
    if p["snap_bpm"]:
        segs = [snap_bpm(s, env, sr, p, _refine_ks(segs, j, p)) for j, s in enumerate(segs)]
        if p["refine"]:
            segs, more = merge_snapped(segs, env, sr, p)
            merges += more
    det_drift = drift_ms(segs, k, t, sr, p)
    k_lo0, k_hi0 = beat_range(segs, n_samples)
    drift, drift_shifts = envelope_drift_ms(segs, env, sr, k_lo0, k_hi0, p)
    fit.holds, fit.reason = piecewise_holds(segs, fit, sr, p, drift)
    lsq = _lsq_for(segs, fit)
    level_info, level_warnings, doubled = None, [], False
    if level is not None:
        if fit.holds:
            factor, level_info = level(segs)
        else:  # a per-bar map follows the detector's own beats: its level stays
            factor, level_info = 1, {"factor": 1, "reason": "no piecewise-constant fit"}
        if factor == 2:
            tracker_bpm = segments_bpm(segs, sr)
            segs, lsq, doubled = double_segments(segs), double_segments(lsq), True
            level_warnings.append(
                f"beat level: twice the tracker's {_bpm_text(tracker_bpm)} BPM (the music and the "
                "tracker count the half-beats); --half-tempo gives the tracker's level"
            )
        elif factor != 1:
            raise ValueError(f"beat level factor {factor} (1 or 2)")

    k_lo, k_hi = beat_range(segs, n_samples, p["start_lead_ms"] * sr / 1000.0)
    ks = np.arange(k_lo, k_hi + 1)
    times = grid_time(segs, ks)
    evidence = []
    if downbeat_prob is not None:
        evidence.append((1.0, np.asarray(downbeat_prob(times), dtype=np.float64)))
    if loud is not None and p["accent_weight"] > 0:
        if doubled:  # accents among the tracker's beats (the even ones), as
            # at its level; against the new half-beats every one of them would stand out
            acc = np.zeros(len(ks))
            even = ks % 2 == 0
            acc[even] = accent_for_vote(loud, times[even], sr, p)
        else:
            acc = accent_for_vote(loud, times, sr, p)
        evidence.append((p["accent_weight"], acc))
    for w, f in extra_evidence or []:
        evidence.append((w, np.asarray(f(times), dtype=np.float64)))
    if not evidence:
        evidence.append((1.0, beat_strengths(env, times, sr, p["onset_window_ms"])))
    meter = vote_meter(ks, evidence, p)
    bpb, phase = int(meter["beats_per_bar"]), int(meter["phase"])
    strength = beat_strengths(env, times, sr, p["onset_window_ms"])
    if p["beat0_rule"] == "presence" and loud is not None:
        present = presence(loud, times, segs[0].period, sr, p["presence_db"])
        k_first = first_present_beat(ks, present)
    else:
        k_first = first_onset_beat(ks, strength, p["onset_rel_threshold"])
    k_beat0 = first_downbeat(k_first, bpb, phase)

    warnings = list(level_warnings)
    if len(segs) > 1:
        warnings.append(f"{len(segs) - 1} tempo change(s)")
    if meter["margin"] < 0.1:
        warnings.append(f"uncertain downbeat/metre (margin {meter['margin']:.2f})")
    confidence = float(np.clip(1.0 - fit.rms / (p["max_fit_rms_ms"] * ms), 0.0, 1.0))
    confidence *= fit.n_used / max(len(beat_t), 1)

    if fit.holds:
        tm = emit_piecewise(segs, k_beat0, k_hi, bpb, sr, confidence, warnings)
    else:
        warnings.append(f"no piecewise-constant tempo fits ({fit.reason}): anchored per bar")
        first_bar = k_beat0 - ((k_beat0 - k_lo) // bpb) * bpb
        bar_k = list(range(first_bar, k_hi + 1, bpb))
        if bar_k[-1] != k_hi:
            bar_k.append(k_hi)
        bar_t = per_bar_times(k, t, bar_k, env, sr, p, bpb)
        tm = emit_per_bar(bar_k, bar_t, k_beat0, bpb, confidence, warnings)

    diag = {
        "n_beats_in": int(len(beat_t)),
        "n_indexed": int(keep.sum()),
        "n_used": fit.n_used,
        "n_outliers": fit.n_dropped,
        "index_slips": slips,
        "jitter_sigma_ms": fit.sigma / ms,
        "fit_rms_ms": fit.rms / ms,
        "drift_ms": drift,
        "detector_drift_ms": det_drift,
        "drift_shifts_ms": drift_shifts,
        "piecewise_holds": fit.holds,
        "piecewise_reason": fit.reason,
        "segments": [
            {
                "k0": s.k0,
                "k1": s.k1,
                "lsq_bpm": lq.bpm(sr),
                "refined_bpm": s.bpm(sr),
                "exact_bpm": None if s.bpm_exact is None else str(s.bpm_exact),
                "lsq_minus_final_ms_at_centre": (float(lq.time(s.kc)) - float(s.time(s.kc))) / ms,
                "score": s.score,
                "info": s.info,
            }
            for s, lq in zip(segs, lsq, strict=True)
        ],
        "level": level_info,
        "meter": {kk: v for kk, v in meter.items() if kk != "candidates"},
        "meter_candidates": meter["candidates"],
        "beat_range": [int(k_lo), int(k_hi)],
        "first_onset_index": int(k_first),
        "beat0_index": int(k_beat0),
        "beat0_sample_detector": float(grid_time(segs, k_beat0)[0]),
    }
    return diag, tm


# ------------------------------------------------------------------------------------ #
# Partial user input (the tempo override): fixed period or fixed beat 0
# ------------------------------------------------------------------------------------ #


def phase_for_period(env: Envelope, sr: int, n_samples: int, period: float, p: dict) -> Segment:
    """Best grid at a fixed period over the whole audio: the phase searched over one full
    period on the coarsest envelope, then the finer levels (phase only)."""
    ms = sr / 1000.0
    k_hi = int((n_samples - 1) // period)
    ks = np.arange(0, k_hi + 1)
    kc = 0.5 * k_hi
    sigma, _rng, step = p["refine_levels"][0]
    e = _smoothed(env, sigma, sr)
    tcs = kc * period + np.arange(0.0, period, step * ms)
    sc = _score_grid(e, ks, kc, tcs, np.array([period]))[:, 0]
    tc = float(tcs[int(np.argmax(sc))])
    score = float(sc.max())
    for sigma, rng, step in p["refine_levels"][1:]:
        e = _smoothed(env, sigma, sr)
        n_t = int(round(rng / step))
        tcs = tc + np.arange(-n_t, n_t + 1) * step * ms
        sc = _score_grid(e, ks, kc, tcs, np.array([period]))[:, 0]
        tc, score = float(tcs[int(np.argmax(sc))]), float(sc.max())
    return Segment(0, k_hi, kc, tc, period, score)


def period_for_beat0(
    env: Envelope, sr: int, n_samples: int, beat0: float, period0: float, p: dict
) -> float:
    """Best period with beat 0 pinned (grid t_k = beat0 + k * period), searched within 2 %
    of period0, coarse to fine."""
    ms = sr / 1000.0
    period = float(period0)
    k_lo = -int(beat0 // period)
    k_hi = int((n_samples - 1 - beat0) // period)
    ks = np.arange(k_lo, k_hi + 1)
    span = max(abs(k_lo), abs(k_hi), 1)
    rel = 0.02 * period
    for sigma, _rng, step in p["refine_levels"]:
        e = _smoothed(env, sigma, sr)
        d = step * ms / span  # one step of drift at the far end of the song
        n_p = int(min(2000, np.ceil(rel / d)))
        periods = period + np.arange(-n_p, n_p + 1) * d
        sc = _score_grid(e, ks, 0.0, np.array([beat0]), periods)[0]
        period = float(periods[int(np.argmax(sc))])
        rel = 3 * d
    return period
