"""Bar-level structure analysis shared by the structure backends (track R).

Everything here works on the bar grid of the tempo map: one feature vector per bar, a bar by
bar self-similarity matrix, boundaries only on bar lines. Time is never measured here: the
tempo map fixes every bar line, and a section boundary is a bar line (CLAUDE.md, invariant 2).

Pipeline of `bars_selfsim` (m2m.backends.structure_selfsim), each step a function below:

1. `bar_grid`: bar lines over the audio from the tempo map.
2. `bar_features`: per bar, a 16th-step rhythm profile (spectral flux in three bands), a
   per-beat chroma, mean log band energies (timbre), loudness, low-band energy, spectral
   fullness, per-stem energy when stems exist, and onset density from the lattice.
3. `similarity`: bar by bar self-similarity, the mean of rhythm, harmony and timbre (and
   stem-energy) similarities. Bars with the same number of beats are compared position
   by position, so "same material" means the same pattern at the same place in the bar.
4. `novelty`: boundary evidence at every bar line from three sources: a multi-scale
   checkerboard kernel (homogeneity), the change of each bar's lag profile (repetition:
   Serra et al.'s structure features), and the change of intensity.
5. `segment`: dynamic programming over bar lines: sum of novelty minus a per-boundary cost,
   plus a phrase-length prior that prefers sections of 4, 8 and 16 bars (8 and 16 most).
   On short bars (under 1.75 s) whose bar-level segmentation cuts sections into
   back-to-back copies of themselves (loops), steps 4 and 5 count in bar pairs: wider
   kernels, the prior's lengths in pairs (`structure_selfsim.phrase_scale`, `loop_runs`).
6. `cluster`: segments are compared bar against aligned bar (start-aligned diagonals of
   the matrix) and grouped by average linkage on a song-relative similarity scale.
7. `intensity`: robust z-scores of loudness, low-band (or drum and bass) energy, onset
   density and fullness, averaged per bar, then per section, then min-max within the song.
8. `label`: intro, outro, chorus or drop (the most intense repeated cluster), build,
   pre-chorus, verse, bridge, breakdown, silence, from position, repetition and intensity.
   Always label_source "heuristic".

Steps 5 to 8 also serve backends that bring their own boundaries (e.g. SongFormer): they
snap those to bar lines (`snap_to_bars`) and reuse `cluster`, `intensity` and `label`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from m2m.timebase import BarGrid, TempoMap, fraction_to_beat

STEPS_PER_BEAT = 4
SILENT_DBFS = -55.0


# ------------------------------------------------------------------------------------ #
# 1. Bar grid
# ------------------------------------------------------------------------------------ #


@dataclass
class Bars:
    lines: list[Fraction]  # n + 1 bar lines, in beats
    bounds: np.ndarray  # n + 1 sample positions, clipped to the audio
    beats: list[int]  # beats per bar
    tm: TempoMap = field(repr=False)

    @property
    def n(self) -> int:
        return len(self.lines) - 1


def bar_grid(tempo_map: dict, num_samples: int) -> Bars:
    """Bar lines from beat 0 up to the first bar line at or after the end of the audio."""
    tm = TempoMap(tempo_map["anchors"])
    grid = BarGrid(tempo_map["time_signatures"])
    end_beat = tm.beat_exact(num_samples)
    last = grid.bar_start(end_beat)
    if last < end_beat:
        last += grid.numerator_at(last)
    lines = grid.bar_lines(Fraction(0), max(last, Fraction(grid.numerator_at(0))))
    bounds = np.array([min(max(tm.grid_sample(b), 0), num_samples) for b in lines], dtype=np.int64)
    beats = [int(lines[i + 1] - lines[i]) for i in range(len(lines) - 1)]
    return Bars(lines, bounds, beats, tm)


def tail_line(bars: Bars, num_samples: int) -> set[int]:
    """{n - 1} when the audio ends inside the last bar (a tail of decay after the final bar
    line), else empty: a boundary there would make a section of reverb."""
    if bars.n >= 2 and bars.tm.grid_sample(bars.lines[-1]) > num_samples:
        return {bars.n - 1}
    return set()


def step_bounds(bars: Bars, i: int, steps_per_beat: int = STEPS_PER_BEAT) -> np.ndarray:
    """Sample positions of the 1/steps_per_beat grid inside bar i (len beats*spb + 1)."""
    a, b = bars.lines[i], bars.lines[i + 1]
    k = int((b - a) * steps_per_beat)
    return np.array(
        [bars.tm.grid_sample(a + Fraction(j, steps_per_beat)) for j in range(k + 1)],
        dtype=np.int64,
    )


# ------------------------------------------------------------------------------------ #
# 2. Features
# ------------------------------------------------------------------------------------ #


@dataclass
class FrameFeatures:
    hop: int
    bands: np.ndarray  # (frames, 24) log10 band power
    flux: np.ndarray  # (frames, 3) onset strength, low / mid / high
    chroma_hop: int
    chroma: np.ndarray  # (frames_c, 12)


def _stft_chunks(x: np.ndarray, n_fft: int, hop: int, chunk: int = 1024):
    """Yield (first_frame, magnitude block) of a centred, Hann-windowed STFT."""
    pad = n_fft // 2
    xp = np.pad(np.asarray(x, dtype=np.float64), (pad, pad + n_fft))
    n_frames = 1 + len(x) // hop
    view = sliding_window_view(xp, n_fft)[::hop][:n_frames]
    window = np.hanning(n_fft + 1)[:-1]
    for start in range(0, n_frames, chunk):
        yield start, np.abs(np.fft.rfft(view[start : start + chunk] * window, axis=1))


def frame_features(x: np.ndarray, sr: int) -> FrameFeatures:
    # Pass A: 2048-point frames, ~11.6 ms hop at 44.1 kHz: band energies and band flux.
    n_fft = 2048 if sr <= 48000 else 4096
    hop = n_fft // 4
    freqs = np.fft.rfftfreq(n_fft, 1.0 / sr)
    edges = np.geomspace(40.0, min(16000.0, sr / 2), 25)
    band_idx = np.digitize(freqs, edges) - 1  # -1 below 40 Hz, 24 above the top
    flux_regions = [(freqs < 200), (freqs >= 200) & (freqs < 3000), (freqs >= 3000)]
    bands, flux, prev = [], [], None
    for _, mag in _stft_chunks(x, n_fft, hop):
        power = mag**2
        b = np.stack([power[:, band_idx == k].sum(axis=1) for k in range(24)], axis=1)
        bands.append(np.log10(b + 1e-10))
        s = np.log1p(100.0 * mag)
        ref = np.vstack([s[:1] if prev is None else prev, s[:-1]])
        d = np.maximum(s - ref, 0.0)
        flux.append(np.stack([d[:, r].sum(axis=1) for r in flux_regions], axis=1))
        prev = s[-1:]
    # Pass B: 8192-point frames for pitch resolution down to ~55 Hz: chroma.
    n_fft_c = 8192 if sr <= 48000 else 16384
    hop_c = n_fft_c // 4
    fc = np.fft.rfftfreq(n_fft_c, 1.0 / sr)
    ok = (fc >= 55.0) & (fc <= 2000.0)  # harmonic range; cymbals and hats live above
    pc = np.zeros(len(fc), dtype=int)
    pc[ok] = (np.round(12 * np.log2(fc[ok] / 440.0)).astype(int) + 69) % 12
    chroma = []
    for _, mag in _stft_chunks(x, n_fft_c, hop_c, chunk=256):
        m = mag[:, ok] ** 2
        chroma.append(np.stack([m[:, pc[ok] == k].sum(axis=1) for k in range(12)], axis=1))
    return FrameFeatures(hop, np.vstack(bands), np.vstack(flux), hop_c, np.vstack(chroma))


def _frame_range(lo: int, hi: int, hop: int, n_frames: int) -> slice:
    """Frames whose centre lies in [lo, hi); at least the nearest one."""
    a = int(np.ceil(lo / hop))
    b = int(np.ceil(hi / hop))
    a, b = min(max(a, 0), n_frames - 1), min(max(b, 0), n_frames)
    return slice(a, max(b, a + 1))


def _db(power: float) -> float:
    return float(10 * np.log10(power + 1e-12))


@dataclass
class BarFeatures:
    rhythm: list[np.ndarray]  # per bar (steps, 3), song-normalised flux
    chroma: list[np.ndarray]  # per bar (beats, 12), unit rows
    timbre: np.ndarray  # (n, 24) mean log band power
    loud_db: np.ndarray  # (n,) mix power, dBFS
    low_db: np.ndarray  # (n,) band power below ~150 Hz, dB
    fullness: np.ndarray  # (n,) bands within 30 dB of the bar's loudest band
    density: np.ndarray  # (n,) lattice events per second (flux peaks if no lattice)
    stem_db: dict[str, np.ndarray]  # (n,) per stem, dBFS
    silent: np.ndarray  # (n,) bool


def bar_features(
    bars: Bars,
    mono: np.ndarray,
    sr: int,
    events: list[dict] | None = None,
    stems: dict[str, np.ndarray] | None = None,
) -> BarFeatures:
    ff = frame_features(mono, sr)
    n = bars.n
    cum = np.concatenate([[0.0], np.cumsum(mono.astype(np.float64) ** 2)])
    nf, nfc = len(ff.bands), len(ff.chroma)
    rhythm, chroma = [], []
    timbre = np.zeros((n, 24))
    loud = np.zeros(n)
    for i in range(n):
        s0, s1 = int(bars.bounds[i]), int(bars.bounds[i + 1])
        loud[i] = _db((cum[s1] - cum[s0]) / max(s1 - s0, 1))
        timbre[i] = ff.bands[_frame_range(s0, s1, ff.hop, nf)].mean(axis=0)
        st = step_bounds(bars, i)
        rhythm.append(
            np.array(
                [
                    ff.flux[_frame_range(st[k], st[k + 1], ff.hop, nf)].mean(axis=0)
                    for k in range(len(st) - 1)
                ]
            )
        )
        bt = st[::STEPS_PER_BEAT]
        c = np.array(
            [
                ff.chroma[_frame_range(bt[k], bt[k + 1], ff.chroma_hop, nfc)].mean(axis=0)
                for k in range(len(bt) - 1)
            ]
        )
        # Remove the flat floor (broadband noise, drums) so the pitch classes that stand out
        # decide: per beat, subtract the median pitch-class power, then compress.
        c = np.sqrt(np.maximum(c - np.median(c, axis=1, keepdims=True), 0.0))
        norms = np.linalg.norm(c, axis=1, keepdims=True)
        chroma.append(np.where(norms > 1e-6, c / np.maximum(norms, 1e-12), 0.0))
    scale = np.percentile(np.vstack(rhythm), 95, axis=0) + 1e-9
    rhythm = [r / scale for r in rhythm]
    edges = np.geomspace(40.0, min(16000.0, sr / 2), 25)
    low_bands = edges[1:] <= 160.0
    low = 10 * np.log10(np.sum(10 ** timbre[:, low_bands], axis=1) + 1e-10)
    full = (timbre >= timbre.max(axis=1, keepdims=True) - 3.0).sum(axis=1).astype(float)

    dur = np.maximum(np.diff(bars.bounds), 1) / sr
    if events:
        ev = np.sort(np.array([e["sample"] for e in events], dtype=np.int64))
        counts = np.diff(np.searchsorted(ev, bars.bounds))
    else:
        counts = np.array([float(np.sum(r.sum(axis=1) > 1.0)) for r in rhythm])
    density = counts / dur

    stem_db: dict[str, np.ndarray] = {}
    for name, sig in sorted((stems or {}).items()):
        c2 = np.concatenate([[0.0], np.cumsum(sig.astype(np.float64) ** 2)])
        stem_db[name] = np.array(
            [
                _db(
                    (c2[bars.bounds[i + 1]] - c2[bars.bounds[i]])
                    / max(bars.bounds[i + 1] - bars.bounds[i], 1)
                )
                for i in range(n)
            ]
        )
    silent = loud < SILENT_DBFS
    return BarFeatures(rhythm, chroma, timbre, loud, low, full, density, stem_db, silent)


# ------------------------------------------------------------------------------------ #
# 3. Similarity
# ------------------------------------------------------------------------------------ #


def _cos_rows(a: np.ndarray, b: np.ndarray) -> float:
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    if na < 1e-9 or nb < 1e-9:
        return 0.0
    return float(np.dot(a.ravel(), b.ravel()) / (na * nb))


def _gauss_sim(X: np.ndarray) -> np.ndarray:
    d2 = ((X[:, None, :] - X[None, :, :]) ** 2).sum(axis=2)
    off = d2[~np.eye(len(X), dtype=bool)]
    sigma2 = float(np.median(off)) if len(off) and np.median(off) > 0 else 1.0
    return np.exp(-d2 / (2 * sigma2))


def similarity(f: BarFeatures, weights: dict[str, float] | None = None) -> dict[str, np.ndarray]:
    """Bar by bar similarities in [0, 1]: rhythm, harmony, timbre, energy and the mean."""
    # Harmony at half weight: sections often share one chord progression (most 4-chord pop,
    # loop-based hip-hop), and position-aligned chroma then pulls different sections
    # together. On the synthetic sets weight 1.0 lost 0.12 aligned-repeat F, 0.5 lost none.
    w = {"rhythm": 1.0, "harmony": 0.5, "timbre": 1.0, "energy": 1.0, **(weights or {})}
    n = len(f.rhythm)
    R = np.eye(n)
    H = np.eye(n)
    for i in range(n):
        for j in range(i + 1, n):
            if f.rhythm[i].shape == f.rhythm[j].shape:
                r = _cos_rows(f.rhythm[i], f.rhythm[j])
                h = float(np.mean(np.sum(f.chroma[i] * f.chroma[j], axis=1)))
            else:  # different metre: compare bar means
                r = _cos_rows(f.rhythm[i].mean(axis=0), f.rhythm[j].mean(axis=0))
                h = _cos_rows(f.chroma[i].mean(axis=0), f.chroma[j].mean(axis=0))
            R[i, j] = R[j, i] = r
            H[i, j] = H[j, i] = h
    # Timbre: DCT coefficients 1..8 of the 24 log band energies (an MFCC-like envelope;
    # c0, the loudness, belongs to intensity), z-scored per coefficient.
    k = np.arange(24)
    dct = np.cos(np.pi / 24 * (k[None, :] + 0.5) * np.arange(1, 9)[:, None])
    mf = f.timbre @ dct.T
    zt = (mf - mf.mean(axis=0)) / (mf.std(axis=0) + 1e-9)
    T = _gauss_sim(zt)
    out = {"rhythm": R, "harmony": H, "timbre": T}
    if f.stem_db:
        E = np.stack([np.maximum(v, -60.0) for v in f.stem_db.values()], axis=1)
        out["energy"] = _gauss_sim((E - E.mean(axis=0)) / (E.std(axis=0) + 1e-9))
    total = sum(w[k] for k in out)
    S = sum(w[k] * out[k] for k in out) / total
    # Silent bars are like each other and like nothing else.
    sil = f.silent
    S[np.ix_(sil, ~sil)] = 0.0
    S[np.ix_(~sil, sil)] = 0.0
    S[np.ix_(sil, sil)] = 1.0
    out["all"] = np.clip(S, 0.0, 1.0)
    return out


# ------------------------------------------------------------------------------------ #
# 4. Novelty
# ------------------------------------------------------------------------------------ #


def _peak_scale(v: np.ndarray, valid: np.ndarray) -> np.ndarray:
    """Divide by the mean height of the curve's k highest local maxima on valid bar lines,
    k = one per 10 valid bars (at least 2), and clip at 3.

    A song-relative unit: a strong boundary of this source scores about 1, phrase-level
    peaks inside sections score well below, and the loudest contrasts (silence) cannot
    flatten the rest because silent lines are not valid.
    """
    v = np.maximum(np.asarray(v, dtype=float), 0.0)
    peaks = sorted(
        (
            float(v[b])
            for b in range(1, len(v) - 1)
            if valid[b] and v[b] >= v[b - 1] and v[b] >= v[b + 1] and v[b] > 0
        ),
        reverse=True,
    )
    k = max(2, int(round(valid.sum() / 10)))
    scale = float(np.mean(peaks[:k])) if peaks else 0.0
    return np.clip(v / scale, 0.0, 3.0) if scale > 1e-9 else np.zeros_like(v)


def checkerboard(S: np.ndarray, half: int) -> np.ndarray:
    """Foote novelty at bar lines 0..n (0 and n are 0) with a Gaussian-tapered kernel:
    weighted similarity within each side minus weighted similarity across the line.
    Bar d positions away from the line weighs exp(-0.5 (d / (half / 2))^2)."""
    n = len(S)
    nov = np.zeros(n + 1)
    sigma = max(half / 2.0, 0.5)
    for b in range(1, n):
        past = np.arange(max(0, b - half), b)
        fut = np.arange(b, min(n, b + half))
        gp = np.exp(-0.5 * ((b - 1 - past) / sigma) ** 2)
        gf = np.exp(-0.5 * ((fut - b) / sigma) ** 2)

        def within(idx, g):
            if len(idx) < 2:
                return 1.0
            W = np.outer(g, g)
            np.fill_diagonal(W, 0.0)
            return float((W * S[np.ix_(idx, idx)]).sum() / W.sum())

        W = np.outer(gp, gf)
        cross = float((W * S[np.ix_(past, fut)]).sum() / W.sum())
        nov[b] = 0.5 * (within(past, gp) + within(fut, gf)) - cross
    return nov


def lag_novelty(S: np.ndarray, width: int = 2) -> np.ndarray:
    """Change of the bars' lag profiles (structure features, Serra et al. 2014), at bar lines.

    Row i of the lag matrix holds S[i, i + l] for l = -(n-1)..(n-1), minus the song's median
    similarity and floored at 0. A bar line where the set of lags at which the music repeats
    changes (a repeated passage starts or ends) scores high; inside a passage that repeats at
    a constant lag it scores low. Profiles are averaged over `width` bars on each side.
    """
    n = len(S)
    L = np.zeros((n, 2 * n - 1))
    for i in range(n):
        L[i, n - 1 - i : 2 * n - 1 - i] = S[i]
    L[:, n - 1] = 0.0  # lag 0 says nothing
    L = np.maximum(L - np.median(S), 0.0)
    nov = np.zeros(n + 1)
    for b in range(1, n):
        a = L[max(0, b - width) : b].mean(axis=0)
        c = L[b : min(n, b + width)].mean(axis=0)
        nov[b] = float(np.sqrt(np.sum((a - c) ** 2)))
    return nov


def step_novelty(x: np.ndarray, half: int = 2) -> np.ndarray:
    n = len(x)
    nov = np.zeros(n + 1)
    for b in range(1, n):
        nov[b] = abs(x[b : min(n, b + half)].mean() - x[max(0, b - half) : b].mean())
    return nov


def break_bars(
    S: np.ndarray, silent: np.ndarray | None = None, min_score: float = 0.15
) -> np.ndarray:
    """Score in [0, 1] for bars that look like a fill or a stop: unlike both neighbours while
    the neighbours are like each other (a drum fill, a one-bar beat stop before a drop).

    score_i = S[i-1, i+1] - max(S[i-1, i], S[i, i+1]), floored at 0, rescaled so min_score
    maps to 0 and min_score + 0.2 to 1. The last bar of a section is the usual place for
    such a bar, so the bar line before it is not a boundary and the one after it may be.
    """
    n = len(S)
    out = np.zeros(n)
    for i in range(1, n - 1):
        if silent is not None and (silent[i - 1] or silent[i + 1]):
            continue
        out[i] = S[i - 1, i + 1] - max(S[i - 1, i], S[i, i + 1])
    return np.clip((out - min_score) / 0.2, 0.0, 1.0)


def despike(S: np.ndarray, brk: np.ndarray) -> np.ndarray:
    """S with each break bar's row and column blended towards its previous bar's."""
    T = S.copy()
    for i in np.flatnonzero(brk > 0):
        w = brk[i]
        T[i, :] = (1 - w) * S[i, :] + w * S[i - 1, :]
        T[:, i] = T[i, :]
        T[i, i] = 1.0
    return T


def novelty(
    S: np.ndarray,
    intensity_bar: np.ndarray,
    silent: np.ndarray | None = None,
    weights: tuple[float, float, float] = (1.0, 1.0, 0.5),
    break_bonus: float | None = 0.5,
    scale: int = 1,
) -> dict[str, np.ndarray]:
    """Boundary evidence per bar line, each source on its own song-relative scale, summed.

    A line counts towards a source's scale only if neither neighbouring bar is silent.
    Fill or stop bars (`break_bars`) are blended into their previous bar before the novelty
    is computed, so they do not cut a section in two; the line after one gets break_bonus
    (None turns the handling off).
    """
    n = len(S)
    sil = np.zeros(n, dtype=bool) if silent is None else np.asarray(silent, dtype=bool)
    valid = np.zeros(n + 1, dtype=bool)
    valid[1:n] = ~sil[:-1] & ~sil[1:]
    brk = break_bars(S, sil) if break_bonus is not None else np.zeros(n)
    T = despike(S, brk)
    ib = np.asarray(intensity_bar, dtype=float).copy()
    for i in np.flatnonzero(brk > 0):
        ib[i] = (1 - brk[i]) * ib[i] + brk[i] * ib[i - 1]
    homog = _peak_scale(np.mean([checkerboard(T, h * scale) for h in (2, 4, 8)], axis=0), valid)
    rep = _peak_scale(lag_novelty(T, 2 * scale), valid)
    inten = np.clip(step_novelty(ib, 2 * scale), 0.0, 3.0)  # robust-z units, not rescaled
    wh, wr, wi = weights
    total = wh * homog + wr * rep + wi * inten
    if break_bonus:
        total[1 : n + 1] += break_bonus * brk  # the line after a break bar
    return {
        "homogeneity": homog,
        "repetition": rep,
        "intensity": inten,
        "break": np.concatenate([[0.0], brk]),
        "all": total,
    }


# ------------------------------------------------------------------------------------ #
# 5. Segmentation
# ------------------------------------------------------------------------------------ #

DEFAULT_PRIOR = {
    "pref": [8, 16],  # no penalty
    "good": [4, 12, 32],  # small penalty
    "two": 0.45,  # two-bar sections (intros, tags)
    "even": 0.30,  # other even lengths
    "odd": 0.60,
    "good_penalty": 0.05,
    "max_bars": 32,
}


def length_prior(length: int, prior: dict) -> float:
    if length < 1:
        return -np.inf
    if length > prior["max_bars"]:
        return -1.0 - 0.1 * (length - prior["max_bars"])
    if length in prior["pref"]:
        return 0.0
    if length in prior["good"]:
        return -prior["good_penalty"]
    if length == 2:
        return -prior["two"]
    return -(prior["even"] if length % 2 == 0 else prior["odd"])


def segment(
    nov: np.ndarray,
    boundary_cost: float,
    prior: dict | None = None,
    forbidden: set[int] | None = None,
    min_bars: int = 1,
    scale: int = 1,
) -> list[int]:
    """Bar lines (0 and n included) maximising sum(nov[b] - cost) + sum(length prior).

    With scale k > 1 the prior counts lengths in k-bar units (a length that is not a
    multiple of k scores as odd) and min_bars is in units too."""
    prior = {**DEFAULT_PRIOR, **(prior or {})}
    n = len(nov) - 1
    best = np.full(n + 1, -np.inf)
    back = np.zeros(n + 1, dtype=int)
    best[0] = 0.0
    hard_max = max(prior["max_bars"] * 2, 8) * scale
    min_bars *= scale

    def lp(length: int) -> float:
        if scale == 1:
            return length_prior(length, prior)
        if length % scale:
            return -prior["odd"] + min(0.0, length_prior(max(length // scale, 1), prior))
        return length_prior(length // scale, prior)

    for j in range(1, n + 1):
        if forbidden and j in forbidden and j != n:
            continue
        gain = 0.0 if j == n else nov[j] - boundary_cost
        for i in range(max(0, j - hard_max), j):
            if best[i] == -np.inf or j - i < min_bars and not (i == 0 or j == n):
                continue
            v = best[i] + lp(j - i) + gain
            if v > best[j] + 1e-12:
                best[j], back[j] = v, i
    cuts = [n]
    while cuts[-1] > 0:
        cuts.append(int(back[cuts[-1]]))
    return cuts[::-1]


def snap_to_bars(bars: Bars, samples: list[int], forbidden: set[int] | None = None) -> list[int]:
    """Bar-line indices nearest to boundary samples (duplicates, the ends and `forbidden`
    lines removed)."""
    out = set()
    for s in samples:
        k = int(np.argmin(np.abs(bars.bounds - s)))
        if 0 < k < bars.n and k not in (forbidden or set()):
            out.add(k)
    return [0, *sorted(out), bars.n]


# ------------------------------------------------------------------------------------ #
# 6. Repeat clusters
# ------------------------------------------------------------------------------------ #


def aligned_similarity(S: np.ndarray, a: tuple[int, int], b: tuple[int, int]) -> float:
    """Mean similarity of bar t of a with bar t of b, over the shorter length."""
    m = min(a[1] - a[0], b[1] - b[0])
    if m <= 0:
        return 0.0
    return float(np.mean([S[a[0] + t, b[0] + t] for t in range(m)]))


def song_scale(S: np.ndarray, silent: np.ndarray | None = None) -> tuple[float, float]:
    """Median and 90th percentile of similarities between non-silent bars two or more apart."""
    n = len(S)
    keep = np.ones(n, dtype=bool) if silent is None else ~np.asarray(silent, dtype=bool)
    i, j = np.triu_indices(n, 2)
    m = keep[i] & keep[j]
    vals = S[i[m], j[m]] if m.any() else np.array([0.5])
    return float(np.median(vals)), float(np.percentile(vals, 90))


def cluster(
    S: np.ndarray,
    segs: list[tuple[int, int]],
    frac: float,
    min_abs: float,
    silent: np.ndarray | None = None,
) -> tuple[list[int], np.ndarray]:
    """Average-linkage grouping of segments. Returns (cluster index per segment, pair sims).

    Two groups merge while their mean aligned similarity is at least
    median + frac * (1 - median), where the median is the song's background similarity
    (non-silent bars two or more apart), and at least min_abs. frac = 0.5: halfway from
    "typical pair of bars in this song" to "identical".
    """
    k = len(segs)
    P = np.eye(k)
    for i in range(k):
        for j in range(i + 1, k):
            P[i, j] = P[j, i] = aligned_similarity(S, segs[i], segs[j])
    threshold = cluster_threshold(S, frac, min_abs, silent)
    groups = [[i] for i in range(k)]
    while True:
        best, pair = -np.inf, None
        for x in range(len(groups)):
            for y in range(x + 1, len(groups)):
                v = float(np.mean([P[i, j] for i in groups[x] for j in groups[y]]))
                if v > best + 1e-12:
                    best, pair = v, (x, y)
        if pair is None or best < threshold:
            break
        x, y = pair
        groups[x] = sorted(groups[x] + groups[y])
        del groups[y]
    groups.sort(key=lambda g: g[0])
    labels = [0] * k
    for c, g in enumerate(groups):
        for i in g:
            labels[i] = c
    return labels, P


def cluster_threshold(S: np.ndarray, frac: float, min_abs: float, silent=None) -> float:
    med, _ = song_scale(S, silent)
    return max(min_abs, med + frac * (1.0 - med))


def split_repeats(
    S: np.ndarray, cuts: list[int], clusters: list[int], threshold: float
) -> list[int]:
    """Split a section that is k back-to-back copies of a shorter member of its cluster.

    Two identical choruses in a row look like one homogeneous 16-bar block; if an 8-bar
    member of the same cluster exists and each 8-bar part of the block matches it (aligned
    similarity at least `threshold`), the block becomes two sections. That keeps bar
    offsets aligned for pattern reuse.
    """
    segs = [(cuts[i], cuts[i + 1]) for i in range(len(cuts) - 1)]
    new = set(cuts)
    for i, (a, b) in enumerate(segs):
        lx = b - a
        shorter = sorted(
            {
                segs[j][1] - segs[j][0]
                for j in range(len(segs))
                if j != i and clusters[j] == clusters[i] and segs[j][1] - segs[j][0] < lx
            }
        )
        for ly in shorter:
            if lx % ly or lx // ly < 2:
                continue
            refs = [
                segs[j]
                for j in range(len(segs))
                if j != i and clusters[j] == clusters[i] and segs[j][1] - segs[j][0] == ly
            ]
            parts = [(a + t * ly, a + (t + 1) * ly) for t in range(lx // ly)]
            if all(
                max(aligned_similarity(S, part, r) for r in refs) >= threshold for part in parts
            ):
                new.update(p0 for p0, _ in parts[1:])
                break
    return sorted(new)


# ------------------------------------------------------------------------------------ #
# 7. Intensity
# ------------------------------------------------------------------------------------ #


def _robust_z(x: np.ndarray, mask: np.ndarray) -> np.ndarray:
    v = x[mask] if mask.any() else x
    med = np.median(v)
    iqr = np.percentile(v, 75) - np.percentile(v, 25)
    scale = iqr if iqr > 1e-9 else (np.std(v) if np.std(v) > 1e-9 else 1.0)
    return (x - med) / scale


def bar_intensity(f: BarFeatures) -> np.ndarray:
    """Per-bar intensity on an unbounded robust-z scale (silent bars pinned low)."""
    live = ~f.silent
    parts = [_robust_z(f.loud_db, live), _robust_z(np.log1p(f.density), live)]
    parts.append(_robust_z(f.fullness, live))
    if "drums" in f.stem_db or "bass" in f.stem_db:
        for s in ("drums", "bass"):
            if s in f.stem_db:
                parts.append(_robust_z(np.maximum(f.stem_db[s], -70.0), live))
    else:
        parts.append(_robust_z(f.low_db, live))
    x = np.mean(np.clip(parts, -3, 3), axis=0)
    if live.any():
        x[~live] = min(x[live].min(), 0.0) - 1.0
    return x


def section_intensity(bar_int: np.ndarray, segs: list[tuple[int, int]]) -> np.ndarray:
    v = np.array([bar_int[a:b].mean() for a, b in segs])
    if len(v) < 2 or np.ptp(v) < 1e-9:
        return np.full(len(v), 0.5)
    return (v - v.min()) / np.ptp(v)


# ------------------------------------------------------------------------------------ #
# 8. Labels
# ------------------------------------------------------------------------------------ #


def label_sections(
    segs: list[tuple[int, int]],
    clusters: list[int],
    inten: np.ndarray,
    f: BarFeatures,
    bar_int: np.ndarray,
) -> list[str]:
    """Heuristic labels. Repeated = cluster used by two or more segments."""
    k = len(segs)
    if k == 0:
        return []
    counts = np.bincount(clusters)
    repeated = [c for c in range(len(counts)) if counts[c] >= 2]
    c_int = {
        c: float(np.mean([inten[i] for i in range(k) if clusters[i] == c])) for c in set(clusters)
    }
    med = float(np.median(inten))
    peak = None
    if repeated:
        peak = max(repeated, key=lambda c: (c_int[c], -c))
        if c_int[peak] < med and len(set(clusters)) > 1:
            peak = None
    labels = [""] * k
    silent = [bool(f.silent[a:b].mean() > 0.5) for a, b in segs]

    # Drop or chorus. A drop is the release after a build: the section before it has had
    # its low end taken out (kick or bass at least 10 dB below the drop itself) and the low
    # end comes back with a jump at the drop's first bar. It must hold for at least half of
    # the peak cluster's occurrences, and the section before may not be the first one (an
    # intro going into a loud hook is how a lot of pop and hip-hop starts, not a drop).
    low = np.maximum(f.stem_db.get("bass", f.low_db), -90.0)
    drums = np.maximum(f.stem_db.get("drums", f.low_db), -90.0)
    is_drop = []
    for i in range(k):
        if peak is None or clusters[i] != peak:
            continue
        if i < 2:
            is_drop.append(False)
            continue
        a, b = segs[i]
        pa, pb = segs[i - 1]
        ok = False
        for curve in (low, drums):
            thin = float(np.mean(curve[pa:pb])) < float(np.mean(curve[a:b])) - 10.0
            jump = float(np.mean(curve[a : min(b, a + 2)]) - np.mean(curve[max(pa, pb - 2) : pb]))
            ok = ok or (thin and jump > 6.0)
        is_drop.append(ok)
    peak_label = "drop" if is_drop and np.mean(is_drop) >= 0.5 else "chorus"

    for i in range(k):
        if silent[i]:
            labels[i] = "silence"
        elif peak is not None and clusters[i] == peak:
            labels[i] = peak_label
    # Quiet, unrepeated segments at either end are intro / outro (a reverb tail after the
    # last bar line often forms its own short segment; the one before it is still outro).
    # A cluster found only at the two ends (an outro built from the intro's material, common
    # in DJ-friendly electronic music) still counts as intro / outro.
    live_idx = [i for i in range(k) if not silent[i]]
    ends = {live_idx[0], live_idx[-1]} if live_idx else set()

    def end_only(c: int) -> bool:
        return all(j in ends for j in range(k) if clusters[j] == c)

    for order, name in ((range(k), "intro"), (range(k - 1, -1, -1), "outro")):
        for i in order:
            if labels[i] == "silence":
                continue
            repeated_inside = counts[clusters[i]] >= 2 and not end_only(clusters[i])
            if labels[i] or repeated_inside or inten[i] >= med:
                break
            labels[i] = name
    for i in range(k):
        if labels[i]:
            continue
        nxt_peak = i + 1 < k and labels[i + 1] in ("chorus", "drop")
        rising = (
            bar_int[segs[i][1] - 1] - bar_int[segs[i][0]] > 0.5
            if segs[i][1] - segs[i][0] > 1
            else False
        )
        if i == 0 and (inten[i] < med or counts[clusters[i]] == 1):
            labels[i] = "intro"
        elif (i == k - 1 or all(silent[i + 1 :])) and (inten[i] < med or counts[clusters[i]] == 1):
            labels[i] = "outro"
        elif nxt_peak and peak_label == "drop" and (rising or inten[i] < c_int.get(peak, 1.0)):
            labels[i] = "build"
        elif counts[clusters[i]] >= 2:
            follows = [
                j + 1 < k and labels[j + 1] in ("chorus", "drop")
                for j in range(k)
                if clusters[j] == clusters[i]
            ]
            short = all(
                segs[j][1] - segs[j][0] <= 8 for j in range(k) if clusters[j] == clusters[i]
            )
            other_rep = any(c != clusters[i] and c != peak for c in repeated)
            if all(follows) and short and other_rep:
                labels[i] = "pre-chorus"
            else:
                labels[i] = "verse"
        elif inten[i] <= 0.35 and i > 0 and labels[i - 1] in ("chorus", "drop"):
            labels[i] = "breakdown"
        else:
            labels[i] = "bridge"
    return labels


def build_sections(
    bars: Bars,
    cuts: list[int],
    clusters: list[int],
    inten: np.ndarray,
    labels: list[str],
    confidence: list[float],
    raw_samples: dict[int, int] | None = None,
) -> list[dict]:
    """The chart's sections array. Cluster letters by first appearance; unrepeated: null.

    raw_samples maps a bar-line index to the boundary a model proposed before snapping; a
    bar line without one records its own sample."""
    counts = np.bincount(clusters) if clusters else np.array([])
    names: dict[int, str] = {}
    sections = []
    for i in range(len(cuts) - 1):
        a, b = cuts[i], cuts[i + 1]
        c = clusters[i]
        rc = None
        if counts[c] >= 2:
            if c not in names:
                k = len(names)
                names[c] = chr(ord("A") + k) if k < 26 else f"C{k}"
            rc = names[c]
        sections.append(
            {
                "id": f"s{i}",
                "start_beat": fraction_to_beat(bars.lines[a]),
                "end_beat": fraction_to_beat(bars.lines[b]),
                "label": labels[i],
                "label_source": "heuristic",
                "repeat_cluster": rc,
                "intensity": round(float(inten[i]), 4),
                "confidence": round(float(min(max(confidence[i], 0.0), 1.0)), 4),
                "raw_start_sample": int((raw_samples or {}).get(a, bars.bounds[a])),
            }
        )
    return sections
