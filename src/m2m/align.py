"""A MIDI file's notes timed on a recording of the same arrangement (track B).

The human will supply recordings of the rock shortlist, whose GigaMIDI files transcribe the
same songs. This module puts each MIDI note on the recording's canonical samples, and says
how far to trust it. Four steps:

1. **Coarse map, DTW.** The MIDI is rendered (m2m.sf2, one SoundFont, the whole mix): the
   rendering R has every note at a known time. R and the recording X are described every
   HOP samples (46 ms) by chroma, by chroma onsets (the half-wave rectified rise of each
   pitch band's log energy, folded to pitch classes) and by the onsets of five bands for the
   drums, the onsets normalised locally and held as they fade (after Ewert, Mueller and
   Grosche's DLNCO, ICASSP 2009). The cost is the chroma's cosine distance plus the onsets'
   Euclidean distances. Dynamic time warping with steps (1, 1), (2, 1) and (1, 2) aligns
   them: the tempo of one may be half to twice the other's, and no section is skipped. The
   two slanted steps pay STEP_PENALTY more: on RWC-P, without it, the path slipped a beat
   and back in repetitive passages, where one beat's frames look like the next one's. The
   path, smoothed by a local quadratic fit over SMOOTH_S on each side and made monotone,
   maps any time of R to X.
2. **The map to a few milliseconds.** In 1 s windows every 0.5 s, the spectral flux of X
   (5 ms hop) is cross-correlated with R's carried into X's time by the map; the lags, median
   over three windows, correct the map; twice (+-100 ms, then +-40 ms; LOCAL_PASSES).
3. **Fine timing, per drum onset.** Notes of one part that start within GROUP_MS of each other
   in R are one onset; only REFINE_PARTS (drums) are refined, the other parts keep the map's
   time. Its band (the notes' first harmonics, or a drum class's band) gives an
   onset envelope on X around the mapped time: the rise of the band's log energy, every
   millisecond (local STFT, n_fft FINE_FFT). The same envelope on R, around the onset's known
   attack start, gives the envelope peak's lag behind the attack for this sound; on X the
   envelope's highest peak within the search window, minus that lag, is the onset's time.
   The window is SEARCH_MS wide on each side, narrowed to under half the gap to the part's
   neighbouring onsets. An onset whose peak is weak (prominence under MIN_PROMINENCE) keeps
   the coarse time and says so (`refined: false`).
4. **Is it the same arrangement?** A MIDI of another arrangement (a missing verse, an extra
   solo, another key) forces DTW through frames that do not match. `diagnostics` reports the
   share of 1 s windows whose onset envelopes correlate once mapped (`local_corr_share`),
   and the length ratio; the path's cost against a typical cell's (`contrast`, per window
   `windows_bad_share`) and the steadiness of the tempo ratio (`slope_spread`) are recorded. `accept` applies the limits measured in
   docs/tracks/B.md (renders aligned to renders, to other songs and with a section cut, and
   RWC-P).

Steps 1 to 3 run in `coarse_align` (1, 2, and the check) and `place_onsets` (3). How
precise this is was measured, not assumed (docs/tracks/B.md, "The aligner"): on renders
of GigaMIDI songs whose "recording" is the same MIDI rendered with the other SoundFont under a
known tempo drift and jitter, and on RWC-P against AIST's hand-adjusted beats and the voicing onsets of AIST's F0, beside
Balke et al.'s DTW-aligned MIDI.

Times are integer samples of the recording's canonical audio (invariant 1): the caller
decodes the recording with stage 0 first.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from scipy.ndimage import maximum_filter1d
from scipy.signal import savgol_filter

HOP = 2048  # coarse frames: 46.4 ms at 44.1 kHz
COARSE_FFT = 4096
SMOOTH_S = 2.0
STEP_PENALTY = 1.0  # added to the (2, 1) and (1, 2) steps: no slipping a beat and back
GROUP_MS = 20.0
SEARCH_MS = 20.0  # the map is within about 10 ms (docs/tracks/B.md); wider adds outliers
FINE_FFT = 1024
FINE_HOP = 44  # 1 ms at 44.1 kHz
RISE_FRAMES = 4  # the envelope compares a frame with the one 4 ms before
MIN_PROMINENCE = 0.5
# Parts refined per onset. Pitched parts were tried (their notes' harmonics as the band) and
# made things worse on renders: in rock nearly every pitched onset meets a drum hit, whose rise
# the band catches (docs/tracks/B.md, "The aligner"). They keep the map's time.
REFINE_PARTS = frozenset({"drums"})
CHECK_WINDOW_S = 10.0  # the arrangement check's windows, in R's time
WINDOW_BAD = 0.9  # a window whose path costs this much of a typical pairing does not match
PITCH_LO, PITCH_HI = 24, 108

DRUM_BANDS_HZ = {
    "kick": (30.0, 150.0),
    "snare": (150.0, 4000.0),
    "tom": (70.0, 500.0),
    "hihat": (6000.0, 16000.0),
    "cymbal": (4000.0, 16000.0),
}


# ------------------------------------------------------------------------------------ #
# Coarse features and DTW
# ------------------------------------------------------------------------------------ #


def _mono(x: np.ndarray) -> np.ndarray:
    return x.mean(axis=1) if x.ndim == 2 else x


def pitch_filterbank(sr: int, n_fft: int) -> np.ndarray:
    """(pitches, bins): each pitch band sums the FFT bins within half a semitone of it."""
    freqs = np.fft.rfftfreq(n_fft, 1.0 / sr)
    fb = np.zeros((PITCH_HI - PITCH_LO + 1, len(freqs)))
    for k, p in enumerate(range(PITCH_LO, PITCH_HI + 1)):
        lo = 440.0 * 2 ** ((p - 69.5) / 12)
        hi = 440.0 * 2 ** ((p - 68.5) / 12)
        m = (freqs >= lo) & (freqs < hi)
        if not m.any():  # low pitches narrower than a bin: the nearest bin
            m[int(np.argmin(np.abs(freqs - 440.0 * 2 ** ((p - 69) / 12))))] = True
        fb[k, m] = 1.0
    return fb


ONSET_BANDS_HZ = ((30, 150), (150, 500), (500, 2000), (2000, 6000), (6000, 16000))
DLNCO_WIN = 21  # frames (about 1 s): onsets are normalised by their local maximum
DLNCO_DECAY = (1.0, 0.8, 0.6, 0.4, 0.2)  # an onset lasts five frames, fading


def dlnco(onsets: np.ndarray) -> np.ndarray:
    """Onsets normalised by their local maximum over DLNCO_WIN frames, each held for a few
    frames as it fades (after Ewert, Mueller and Grosche's decaying locally adaptive normalised
    chroma onsets): a quiet passage's onsets weigh as much as a loud one's, and two onsets a
    frame apart still overlap."""
    m = maximum_filter1d(onsets.sum(axis=1), size=DLNCO_WIN, mode="nearest")
    o = onsets / np.maximum(m, 1e-6)[:, None]
    out = np.zeros_like(o)
    for k, w in enumerate(DLNCO_DECAY):
        out[k:] = np.maximum(out[k:], w * o[: len(o) - k])
    return out


def coarse_features(x: np.ndarray, sr: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Per HOP samples (frame k centred at k * HOP): chroma, the pitch bands' onsets folded to
    chroma, and the onsets of ONSET_BANDS_HZ (drums), the onsets as `dlnco`."""
    y = _mono(np.asarray(x, dtype=np.float64))
    pad = COARSE_FFT // 2
    y = np.pad(y, (pad, pad))
    n = 1 + (len(y) - COARSE_FFT) // HOP
    win = np.hanning(COARSE_FFT)
    fb = pitch_filterbank(sr, COARSE_FFT)
    freqs = np.fft.rfftfreq(COARSE_FFT, 1.0 / sr)
    bands = [(freqs >= a) & (freqs < b) for a, b in ONSET_BANDS_HZ]
    prow, brow = [], []
    for k0 in range(0, n, 512):  # blocks, to keep memory small on whole songs
        idx = np.arange(k0, min(n, k0 + 512))[:, None] * HOP + np.arange(COARSE_FFT)
        spec = np.abs(np.fft.rfft(y[idx] * win, axis=1)) ** 2
        prow.append(spec @ fb.T)
        brow.append(np.stack([spec[:, m].sum(axis=1) for m in bands], axis=1))
    pitch = np.log1p(1000.0 * np.concatenate(prow))  # frames x pitches
    band = np.log1p(1000.0 * np.concatenate(brow))
    onset = np.maximum(0.0, np.diff(pitch, axis=0, prepend=pitch[:1]))
    chroma = np.zeros((len(pitch), 12))
    ochroma = np.zeros((len(pitch), 12))
    for k, p in enumerate(range(PITCH_LO, PITCH_HI + 1)):
        chroma[:, p % 12] += pitch[:, k]
        ochroma[:, p % 12] += onset[:, k]
    bonset = np.maximum(0.0, np.diff(band, axis=0, prepend=band[:1]))
    return _unit(chroma), dlnco(ochroma), dlnco(bonset)


def _unit(a: np.ndarray) -> np.ndarray:
    norm = np.linalg.norm(a, axis=1, keepdims=True)
    out = a / np.maximum(norm, 1e-9)
    out[norm[:, 0] < 1e-6] = 1.0 / math.sqrt(a.shape[1])  # silence: every class alike
    return out


def _euclid(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    aa = (a * a).sum(axis=1)[:, None]
    bb = (b * b).sum(axis=1)[None, :]
    return np.sqrt(np.maximum(aa + bb - 2.0 * (a @ b.T), 0.0))


def cost_matrix(fr: tuple, fx: tuple) -> np.ndarray:
    """Cosine distance of chroma plus Euclidean distances of the two onset features."""
    c = 1.0 - fr[0] @ fx[0].T
    c += _euclid(fr[1], fx[1])
    c += _euclid(fr[2], fx[2])
    return c.astype(np.float32)


def dtw(cost: np.ndarray, step_penalty: float = STEP_PENALTY) -> np.ndarray:
    """The cheapest path from (0, 0) to the last cell with steps (1, 1), (2, 1), (1, 2), each
    paying for the cells it crosses. Rows are vectorised: no step stays in a row. Returns the
    path as (k, 2) frame pairs (rows of R, columns of X), every crossed cell included."""
    n, m = cost.shape
    inf = np.float32(np.inf)
    d_prev2 = np.full(m, inf, dtype=np.float32)
    d_prev = np.full(m, inf, dtype=np.float32)
    d_prev[0] = cost[0, 0]
    steps = np.zeros((n, m), dtype=np.int8)  # 1: (1,1), 2: (2,1), 3: (1,2)
    c_prev = cost[0]
    for i in range(1, n):
        c = cost[i]
        cand = np.full((3, m), inf, dtype=np.float32)
        cand[0, 1:] = d_prev[:-1] + c[1:]  # from (i-1, j-1)
        if i >= 2:
            cand[1, 1:] = d_prev2[:-1] + c_prev[1:] + c[1:] + step_penalty  # via (i-1, j)
        cand[2, 2:] = d_prev[:-2] + c[1:-1] + c[2:] + step_penalty  # via (i, j-1)
        k = np.argmin(cand, axis=0)
        d = cand[k, np.arange(m)]
        steps[i] = np.where(np.isfinite(d), k + 1, 0)
        d_prev2, d_prev, c_prev = d_prev, d, c
    if not np.isfinite(d_prev[m - 1]):
        raise ValueError("no path: the lengths differ by more than a factor of two")
    i, j = n - 1, m - 1
    path = [(i, j)]
    while i > 0 or j > 0:
        s = steps[i, j]
        if s == 1:
            i, j = i - 1, j - 1
        elif s == 2:
            path.append((i - 1, j))
            i, j = i - 2, j - 1
        elif s == 3:
            path.append((i, j - 1))
            i, j = i - 1, j - 2
        else:
            raise AssertionError("broken back-pointer")
        path.append((i, j))
    return np.array(path[::-1])


def active_range(x: np.ndarray, sr: int, floor_db: float = -50.0) -> tuple[int, int]:
    """First and last sample of the audible signal (20 ms RMS within floor_db of the max)."""
    y = _mono(np.asarray(x, dtype=np.float64))
    w = max(1, int(0.02 * sr))
    n = len(y) // w
    rms = np.sqrt(np.mean(y[: n * w].reshape(n, w) ** 2, axis=1) + 1e-20)
    db = 20 * np.log10(rms / rms.max())
    on = np.nonzero(db > floor_db)[0]
    if not len(on):
        return 0, len(y)
    return int(on[0] * w), int(min(len(y), (on[-1] + 1) * w))


@dataclass
class TimeMap:
    """Monotone map from R's samples to X's, from the smoothed DTW path."""

    r: np.ndarray  # R samples (increasing)
    x: np.ndarray  # X samples (non-decreasing)

    def __call__(self, t_r: np.ndarray | float) -> np.ndarray | float:
        return np.interp(t_r, self.r, self.x)

    def slope(self, t_r: float, span: float) -> float:
        a, b = self(t_r - span), self(t_r + span)
        return float((b - a) / (2 * span))


def path_map(path: np.ndarray, r0: int, x0: int, sr: int) -> TimeMap:
    i, j = path[:, 0], path[:, 1]
    n = int(i.max()) + 1
    xs = np.zeros(n)
    cnt = np.zeros(n)
    np.add.at(xs, i, j.astype(np.float64))
    np.add.at(cnt, i, 1.0)
    xs /= np.maximum(cnt, 1.0)
    k = max(1, int(round(SMOOTH_S * sr / HOP)))
    if n > 2 * k + 1:  # a local quadratic fit: no pull towards the ends, as a mean would have
        xs = savgol_filter(xs, 2 * k + 1, 2, mode="interp")
    xs = np.maximum.accumulate(xs)
    return TimeMap(r0 + np.arange(n) * HOP, x0 + xs * HOP)


# ------------------------------------------------------------------------------------ #
# Local offsets: the map to a few milliseconds
# ------------------------------------------------------------------------------------ #

LOCAL_FFT = 1024
LOCAL_HOP = 220  # 5 ms
LOCAL_STEP_S = 0.5
LOCAL_MIN_CORR = 0.3
# (window seconds, largest lag ms, median of how many windows), one pass each
LOCAL_PASSES = ((1.0, 100.0, 3), (1.0, 40.0, 3))


def flux_envelope(y: np.ndarray) -> np.ndarray:
    """Spectral flux every LOCAL_HOP samples (frame k centred at k * LOCAL_HOP): the summed
    rise of log magnitude from the frame before, half-wave rectified."""
    y = np.pad(np.asarray(y, dtype=np.float64), (LOCAL_FFT // 2, LOCAL_FFT // 2))
    n = 1 + (len(y) - LOCAL_FFT) // LOCAL_HOP
    win = np.hanning(LOCAL_FFT)
    out = np.zeros(n)
    prev = None
    for k0 in range(0, n, 2048):
        idx = np.arange(k0, min(n, k0 + 2048))[:, None] * LOCAL_HOP + np.arange(LOCAL_FFT)
        m = np.log1p(100.0 * np.abs(np.fft.rfft(y[idx] * win, axis=1)))
        first = m[:1] if prev is None else prev
        d = np.diff(np.concatenate([first, m]), axis=0)
        out[k0 : k0 + len(m)] = np.maximum(d, 0.0).sum(axis=1)
        prev = m[-1:]
    return out


def local_offsets(
    tmap: TimeMap,
    er: np.ndarray,
    ex: np.ndarray,
    sr: int,
    win_s: float,
    max_lag_ms: float,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """For windows every LOCAL_STEP_S on X: the lag of X's flux `ex` against R's flux `er`
    carried into X's time by `tmap`, by normalised cross-correlation within +-max_lag_ms.
    Returns (window centres in X samples, lags in samples, correlation peaks)."""
    xs = np.asarray(tmap.x, dtype=np.float64)
    keep = np.r_[True, np.diff(xs) > 0]
    half = int(round(win_s * sr / LOCAL_HOP / 2))
    step = int(round(LOCAL_STEP_S * sr / LOCAL_HOP))
    lag_max = int(round(max_lag_ms * sr / 1000 / LOCAL_HOP))
    pad = half + lag_max  # zeros at both ends: windows reach the first and last frames
    grid = (np.arange(len(ex) + 2 * pad) - pad) * LOCAL_HOP
    r_of_x = np.interp(grid, xs[keep], np.asarray(tmap.r, dtype=np.float64)[keep])
    g = np.interp(r_of_x / LOCAL_HOP, np.arange(len(er)), er, left=0.0, right=0.0)
    lo_x = max(0, int(xs[0] / LOCAL_HOP)) + pad
    hi_x = min(len(ex) - 1, int(xs[-1] / LOCAL_HOP)) + pad
    ex = np.pad(ex, (pad, pad))
    centres, lags, peaks = [], [], []
    for c in range(lo_x, hi_x + 1, step):
        seg = ex[c - half : c + half]
        if seg.std() == 0:
            continue
        rows = np.lib.stride_tricks.sliding_window_view(
            g[c - half - lag_max : c + half + lag_max], 2 * half
        )
        a = seg - seg.mean()
        b = rows - rows.mean(axis=1, keepdims=True)
        den = np.linalg.norm(a) * np.linalg.norm(b, axis=1)
        corr = np.where(den > 0, b @ a / np.maximum(den, 1e-12), 0.0)
        k = int(
            np.argmax(corr)
        )  # row k starts lag_max - k frames before the window: lag = lag_max - k
        if k == 0 or k == len(corr) - 1:
            continue
        y0, y1, y2 = corr[k - 1], corr[k], corr[k + 1]
        den2 = y0 - 2 * y1 + y2
        frac = 0.5 * (y0 - y2) / den2 if den2 < 0 else 0.0
        centres.append((c - pad) * LOCAL_HOP)
        lags.append((lag_max - (k + frac)) * LOCAL_HOP)
        peaks.append(float(y1))
    return np.array(centres), np.array(lags), np.array(peaks)


def refine_map(tmap: TimeMap, yr: np.ndarray, yx: np.ndarray, sr: int) -> tuple[TimeMap, list]:
    """The map plus the local offsets, once per LOCAL_PASSES entry: the median over a few
    windows of the lags whose correlation peak reaches LOCAL_MIN_CORR, then monotone again."""
    er = flux_envelope(yr)
    ex = flux_envelope(yx)
    infos = []
    for win_s, max_lag_ms, med in LOCAL_PASSES:
        c, lag, peak = local_offsets(tmap, er, ex, sr, win_s, max_lag_ms)
        ok = peak >= LOCAL_MIN_CORR
        info = {
            "window_s": win_s,
            "max_lag_ms": max_lag_ms,
            "windows": int(len(c)),
            "windows_used": int(ok.sum()),
            "median_peak": round(float(np.median(peak)), 3) if len(peak) else None,
        }
        infos.append(info)
        if ok.sum() < 3:
            continue
        c, lag = c[ok], lag[ok]
        h = med // 2
        sm = np.array([np.median(lag[max(0, i - h) : i + h + 1]) for i in range(len(lag))])
        x = np.asarray(tmap.x, dtype=np.float64)
        tmap = TimeMap(tmap.r, np.maximum.accumulate(x + np.interp(x, c, sm)))
        info["offset_ms_p50"] = round(float(np.median(np.abs(sm))) * 1000 / sr, 2)
        info["offset_ms_p95"] = round(float(np.percentile(np.abs(sm), 95)) * 1000 / sr, 2)
    return tmap, infos


# ------------------------------------------------------------------------------------ #
# Fine timing
# ------------------------------------------------------------------------------------ #


@dataclass
class Onset:
    """One onset of one part in R: the notes that start together."""

    part: str
    t_r: float  # attack start in R, samples
    pitches: tuple[int, ...] = ()
    drum_classes: tuple[str, ...] = ()
    members: list[int] = field(default_factory=list)  # caller's note ids
    offsets: list[float] = field(default_factory=list)  # each member's attack minus t_r


def onset_band_mask(o: Onset, freqs: np.ndarray) -> np.ndarray:
    m = np.zeros(len(freqs), dtype=bool)
    if o.part == "drums":
        for c in o.drum_classes or ("snare",):
            lo, hi = DRUM_BANDS_HZ.get(c, (150.0, 8000.0))
            m |= (freqs >= lo) & (freqs < hi)
        return m
    for p in o.pitches:
        f0 = 440.0 * 2 ** ((p - 69) / 12)
        for h in range(1, 7):
            f = h * f0
            if f > 8000:
                break
            m |= np.abs(freqs - f) <= max(0.03 * f, 25.0)
    return m


def band_envelope(
    y: np.ndarray, center: float, half: float, mask: np.ndarray
) -> tuple[np.ndarray, float]:
    """Band onset envelope around `center` (samples) +-`half`: frame t is the rise of the
    band's log energy from frame t - RISE_FRAMES, its window starting at sample t0 + t * hop.
    Returns (envelope, sample of frame 0's attack edge). A window that starts at the attack
    holds it, so a frame's time is its window's start plus a quarter window (the Hann window's
    weight reaches a quarter of its total there); the lag measured on R absorbs the rest."""
    a = int(center - half - FINE_FFT)
    b = int(center + half + FINE_FFT)
    seg = np.zeros(b - a)
    lo, hi = max(0, a), min(len(y), b)
    if hi > lo:
        seg[lo - a : hi - a] = y[lo:hi]
    n = 1 + (len(seg) - FINE_FFT) // FINE_HOP
    idx = np.arange(n)[:, None] * FINE_HOP + np.arange(FINE_FFT)
    spec = np.abs(np.fft.rfft(seg[idx] * np.hanning(FINE_FFT), axis=1)) ** 2
    e = np.log10(spec[:, mask].sum(axis=1) + 1e-12)
    env = np.zeros(n)
    env[RISE_FRAMES:] = np.maximum(0.0, e[RISE_FRAMES:] - e[:-RISE_FRAMES])
    return env, a + FINE_FFT / 4.0


def peak_near(
    env: np.ndarray, t0: float, center: float, radius: float
) -> tuple[float, float] | None:
    """Highest envelope peak within center +- radius (samples): (sample, prominence)."""
    lo = max(1, int(math.floor((center - radius - t0) / FINE_HOP)))
    hi = min(len(env) - 2, int(math.ceil((center + radius - t0) / FINE_HOP)))
    if hi - lo < 2:
        return None
    w = env[lo : hi + 1]
    k = int(np.argmax(w))
    if w[k] <= 0:
        return None
    i = lo + k
    a, b, c = env[i - 1], env[i], env[i + 1]
    den = a - 2 * b + c
    frac = 0.5 * (a - c) / den if den < 0 else 0.0
    prom = float((b - w.min()) / b) if b > 0 else 0.0
    return t0 + (i + frac) * FINE_HOP, prom


@dataclass
class Placed:
    t_x: float  # samples of X
    coarse_x: float
    refined: bool
    prominence: float | None
    lag: float | None  # R's envelope peak minus attack start, samples


def place_onsets(
    onsets: list[Onset],
    yr: np.ndarray,
    yx: np.ndarray,
    tmap: TimeMap,
    sr: int,
    search_ms: float = SEARCH_MS,
    min_prominence: float = MIN_PROMINENCE,
    parts: frozenset[str] = REFINE_PARTS,
) -> list[Placed]:
    """Step 2 of the module docstring, for every onset."""
    freqs = np.fft.rfftfreq(FINE_FFT, 1.0 / sr)
    by_part: dict[tuple, list[int]] = {}  # neighbours: the same part (and drum class)
    for k, o in enumerate(onsets):
        by_part.setdefault((o.part, o.drum_classes), []).append(k)
    gap = np.full(len(onsets), np.inf)
    for ks in by_part.values():
        ks = sorted(ks, key=lambda k: onsets[k].t_r)
        t = np.array([onsets[k].t_r for k in ks])
        if len(t) > 1:
            d = np.diff(t)
            g = np.minimum(np.r_[np.inf, d], np.r_[d, np.inf])
            for k, v in zip(ks, g, strict=True):
                gap[k] = v
    out = []
    search = search_ms * sr / 1000.0
    for k, o in enumerate(onsets):
        coarse = float(tmap(o.t_r))
        if o.part not in parts:
            out.append(Placed(coarse, coarse, False, None, None))
            continue
        slope = tmap.slope(o.t_r, sr)
        radius = min(search, 0.45 * gap[k] * slope)
        mask = onset_band_mask(o, freqs)
        if radius < 2 * FINE_HOP or not mask.any():
            out.append(Placed(coarse, coarse, False, None, None))
            continue
        env_r, t0_r = band_envelope(yr, o.t_r, 0.03 * sr, mask)
        pr = peak_near(env_r, t0_r, o.t_r + 0.005 * sr, 0.03 * sr)
        lag = (pr[0] - o.t_r) if pr is not None else 0.0
        env_x, t0_x = band_envelope(yx, coarse + lag, radius, mask)
        px = peak_near(env_x, t0_x, coarse + lag, radius)
        if px is None or px[1] < min_prominence:
            out.append(Placed(coarse, coarse, False, None if px is None else px[1], lag))
            continue
        out.append(Placed(px[0] - lag, coarse, True, px[1], lag))
    return out


# ------------------------------------------------------------------------------------ #
# Whole alignment
# ------------------------------------------------------------------------------------ #


@dataclass
class Alignment:
    tmap: TimeMap
    path: np.ndarray
    diagnostics: dict


def contrast(cost: np.ndarray, path: np.ndarray, pc: np.ndarray, sr: int) -> dict:
    """The path's cost against a typical cell's (the median of the matrix): over the whole
    path, and per CHECK_WINDOW_S window of R (its 90th percentile and the share of windows
    above WINDOW_BAD). Same arrangement: the path is far cheaper than most pairings; another
    song, or a section the other lacks: nearly as dear. Single windows are noisy (an intro's
    silence, a fade), so a few dear ones are allowed."""
    base = float(np.median(cost[::5, ::5]))
    w = max(1, int(round(CHECK_WINDOW_S * sr / HOP)))
    k = path[:, 0] // w
    sums = np.bincount(k, weights=pc)
    cnts = np.bincount(k)
    keep = cnts >= w // 2  # a short last window is too noisy to judge
    win = (sums[keep] / cnts[keep]) / base if keep.any() else np.array([pc.mean() / base])
    return {
        "median_cell_cost": round(base, 4),
        "contrast": round(float(pc.mean()) / base, 4),
        "window_contrast_p90": round(float(np.percentile(win, 90)), 4),
        "windows_bad_share": round(float(np.mean(win > WINDOW_BAD)), 4),
    }


SLOPE_SPAN_S = 8.0  # the arrangement check's tempo-ratio stretches, in R's time


def slope_spread(tmap: TimeMap, sr: int, span_s: float = SLOPE_SPAN_S) -> float | None:
    """How steady the map's tempo ratio is: over half-overlapping `span_s` stretches of R, the
    median absolute deviation of log(slope) around its median. Two performances of one song
    keep a steady ratio (a band drifts by a few %); against another song DTW's path wanders,
    and the ratio with it."""
    r = np.asarray(tmap.r, dtype=np.float64)
    step = span_s * sr
    grid = np.arange(r[0], r[-1] - step, step / 2)
    if len(grid) < 3:
        return None
    s = (tmap(grid + step) - tmap(grid)) / step
    ls = np.log(np.maximum(s, 1e-3))
    return round(float(np.median(np.abs(ls - np.median(ls)))), 4)


def coarse_align(yr: np.ndarray, yx: np.ndarray, sr: int) -> Alignment:
    """Steps 1 and 3: the time map from R to X and the path's cost."""
    r0, r1 = active_range(yr, sr)
    x0, x1 = active_range(yx, sr)
    fr = coarse_features(yr[r0:r1], sr)
    fx = coarse_features(yx[x0:x1], sr)
    cost = cost_matrix(fr, fx)
    path = dtw(cost)
    pc = cost[path[:, 0], path[:, 1]]
    diag = {
        "frames_r": int(cost.shape[0]),
        "frames_x": int(cost.shape[1]),
        "length_ratio": round((x1 - x0) / max(1, r1 - r0), 4),
        "mean_cost": round(float(pc.mean()), 4),
        "p95_cost": round(float(np.percentile(pc, 95)), 4),
        **contrast(cost, path, pc, sr),
        "active_r": [r0, r1],
        "active_x": [x0, x1],
    }
    coarse = path_map(path, r0, x0, sr)
    diag["slope_spread"] = slope_spread(coarse, sr)
    tmap, local = refine_map(coarse, yr, yx, sr)
    diag["local_passes"] = local
    p1 = local[0]
    diag["local_corr_share"] = (
        round(p1["windows_used"] / p1["windows"], 4) if p1["windows"] else 0.0
    )
    return Alignment(tmap, path, diag)


# Calibrated in docs/tracks/B.md ("The arrangement check") on renders against warped renders,
# other songs and 20 s cuts, and on RWC-P's MIDI against its own and other songs' recordings.
ACCEPT = {"local_corr_share": 0.85, "length_ratio": (0.8, 1.25)}


def accept(diag: dict, limits: dict = ACCEPT) -> list[str]:
    """Why an alignment is rejected (empty: accepted). The test is the first local pass's
    share of 1 s windows whose onset envelopes correlate (LOCAL_MIN_CORR) once mapped: one
    arrangement, nearly all; another song or a section one of them lacks, far fewer. The
    path's cost (`contrast`, `windows_bad_share`) and `slope_spread` are recorded, not used:
    on real recordings their ranges overlap another song's."""
    why = []
    if diag["local_corr_share"] < limits["local_corr_share"]:
        why.append(
            f"only {diag['local_corr_share']:.0%} of 1 s windows correlate once mapped "
            "(another arrangement, or a section one of them lacks?)"
        )
    lo, hi = limits["length_ratio"]
    if not lo <= diag["length_ratio"] <= hi:
        why.append(f"length ratio {diag['length_ratio']:.3f}")
    return why
