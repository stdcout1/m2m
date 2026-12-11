"""Track V (detect): Basic Pitch's vocal notes timed by vowel onset point (VOP) evidence.

The speech literature's vowel onset point detector (Prasanna, Reddy and Krishnamoorthy 2009,
"Vowel onset point detection using source, spectral peaks, and modulation spectrum
energies", IEEE TASLP; docs/tracks/V/detect.md has the reference) combines evidence that
rises where a vowel starts, each smoothed and differentiated by a first-order Gaussian
differentiator (FOGD), whose output peaks where the evidence rises fastest:

- excitation source: the Hilbert envelope of the linear-prediction residual (the glottal
  pulses stand out of the residual once voicing starts);
- vocal tract: the sum of the 10 largest peaks of the short-time spectrum (formants of the
  vowel).

The modulation-spectrum evidence of the paper is left out. Here, on the vocal stem at 16 kHz
(scipy.signal.resample_poly, zero-phase): LP order 18 on 20 ms Hann frames every 10 ms
(autocorrelation method), residual by inverse filtering and overlap-add; spectra of 20 ms
frames every 1 ms; each evidence divided by its 99th percentile over the stem, convolved with
a FOGD of `fogd_ms` (its Gaussian's sigma `sigma_ms`; the window and sigma are this module's
choice, not the paper's), and summed. A Basic Pitch note's time is the highest peak of the sum
within +-`window_ms` of its reference; with none, the reference plus the stem's anchor shift
(as vocal_bp_periodic). This marks the steepest rise of vowel energy (a landmark beside the
chart's level crossing), so its bias differs from vocal_bp_periodic's.
"""

from __future__ import annotations

from math import gcd
from pathlib import Path

import numpy as np
from scipy.linalg import solve_toeplitz
from scipy.signal import fftconvolve, hilbert, resample_poly

from m2m.backends import events_split_notes as esn
from m2m.backends import events_vocal_bp as evb
from m2m.stages import register

VOP_SR = 16000


def lp_residual(y: np.ndarray, sr: int, order: int, frame_ms: float, hop_ms: float) -> np.ndarray:
    """Linear-prediction residual of y by frames (autocorrelation method, Hann window),
    overlap-added with the same windows normalised to sum to one."""
    n = int(round(frame_ms * sr / 1000.0))
    h = int(round(hop_ms * sr / 1000.0))
    win = np.hanning(n + 1)[:-1]
    pad = n
    yp = np.pad(y, (pad, pad + n))
    out = np.zeros(len(yp))
    norm = np.zeros(len(yp))
    for s in range(0, len(yp) - n, h):
        f = yp[s : s + n]
        fw = f * win
        r = np.correlate(fw, fw, "full")[n - 1 : n + order]
        if r[0] <= 1e-12:
            continue
        r = r.copy()
        r[0] *= 1.0 + 1e-6
        a = solve_toeplitz(r[:order], r[1 : order + 1])
        pred = np.zeros(n)
        for k in range(order):  # prediction from the frame's own past (zero before it)
            pred[k + 1 :] += a[k] * f[: n - k - 1]
        e = f - pred
        out[s : s + n] += e * win
        norm[s : s + n] += win
    res = np.where(norm > 1e-9, out / np.maximum(norm, 1e-9), 0.0)
    return res[pad : pad + len(y)]


def spectral_peaks(y: np.ndarray, sr: int, frame_ms: float, hop: int, k: int) -> np.ndarray:
    """Per frame centred every `hop` samples: the sum of the k largest local maxima of the
    magnitude spectrum of a Hann-windowed frame."""
    n = int(round(frame_ms * sr / 1000.0))
    nfft = 1 << int(np.ceil(np.log2(n)))
    win = np.hanning(n + 1)[:-1]
    yp = np.pad(y, (n // 2, n))
    starts = np.arange(0, len(y), hop)
    out = np.zeros(len(starts))
    for c0 in range(0, len(starts), 4096):
        st = starts[c0 : c0 + 4096]
        fr = yp[st[:, None] + np.arange(n)[None, :]] * win
        m = np.abs(np.fft.rfft(fr, nfft, axis=1))
        peak = np.zeros_like(m, dtype=bool)
        peak[:, 1:-1] = (m[:, 1:-1] >= m[:, :-2]) & (m[:, 1:-1] > m[:, 2:])
        v = np.where(peak, m, 0.0)
        kk = min(k, v.shape[1])
        out[c0 : c0 + len(st)] = np.partition(v, -kk, axis=1)[:, -kk:].sum(axis=1)
    return out


def fogd(length: int, sigma: float) -> np.ndarray:
    """First-order Gaussian differentiator (rising evidence gives a positive output)."""
    t = np.arange(length) - (length - 1) / 2.0
    g = np.exp(-0.5 * (t / sigma) ** 2)
    d = -t / sigma**2 * g
    return d / np.abs(d).sum()  # e convolved with g' is (e convolved with g)': a rise is positive


def vop_evidence(x: np.ndarray, sr: int, p: dict) -> tuple[np.ndarray, float]:
    """The summed FOGD output every millisecond of the canonical signal: (values, samples per
    value); value i belongs to canonical sample i * step."""
    g = gcd(VOP_SR, sr)
    y = resample_poly(x, VOP_SR // g, sr // g) if sr != VOP_SR else np.asarray(x, float)
    hop = VOP_SR // 1000
    res = lp_residual(y, VOP_SR, int(p["lp_order"]), 20.0, 10.0)
    he = np.abs(hilbert(res))
    cs = np.concatenate([[0.0], np.cumsum(he)])
    w = hop  # mean of the envelope over each 1 ms
    idx = np.arange(0, len(y), hop)
    lo = np.clip(idx - w // 2, 0, len(y))
    hi = np.clip(idx + w // 2 + 1, 0, len(y))
    e1 = (cs[hi] - cs[lo]) / np.maximum(hi - lo, 1)
    e2 = spectral_peaks(y, VOP_SR, 20.0, hop, int(p["n_peaks"]))
    k = fogd(int(round(p["fogd_ms"])) | 1, float(p["sigma_ms"]))
    total = np.zeros(len(idx))
    for e in (e1, e2):
        scale = np.percentile(e, 99) or 1.0
        total += fftconvolve(e / scale, k, mode="same")
    return total, sr / 1000.0


@register
class VocalBpVop(esn._RetimedBasicPitch):
    key = "vocal_bp_vop"
    info = evb.bp_info(
        "Basic Pitch 0.4.0 vocal notes, timed by vowel onset point evidence (after Prasanna "
        "et al. 2009)",
        "sung notes with pitch and length on the vocal stem; start at the steepest rise of "
        "vowel evidence",
        "Model nmp.onnx bundled with basic-pitch 0.4.0 (Apache-2.0); LP residual, spectral "
        "peaks, FOGD: own code (MIT) after Prasanna, Reddy and Krishnamoorthy 2009.",
    )
    defaults = {
        **esn.BP_DEFAULTS,
        "stems": ["vocals"],
        "reference": "subframe",
        "lp_order": 18,
        "n_peaks": 10,
        "fogd_ms": 100.0,
        "sigma_ms": 12.5,
        "window_ms": 40.0,
        "anchor_min": 8,
    }

    def code_files(self) -> list[Path]:
        return sorted({*super().code_files(), Path(evb.__file__)})

    def retime(self, stem, x, sr, notes, ref):
        p = self.params
        ev, step = vop_evidence(x, sr, p)
        radius = p["window_ms"] * sr / 1000.0
        out = []
        for r in ref:
            a = max(1, int(np.floor((r - radius) / step)))
            b = min(len(ev) - 1, int(np.ceil((r + radius) / step)))
            if b - a < 3:
                out.append((None, "edge"))
                continue
            seg = ev[a - 1 : b + 2]
            pk = np.flatnonzero((seg[1:-1] > seg[:-2]) & (seg[1:-1] >= seg[2:]) & (seg[1:-1] > 0))
            if not len(pk):
                out.append((None, "nopeak"))
                continue
            j = int(pk[np.argmax(seg[1:-1][pk])]) + 1
            y0, y1, y2 = seg[j - 1], seg[j], seg[j + 1]
            den = y0 - 2 * y1 + y2
            frac = 0.5 * (y0 - y2) / den if den < 0 else 0.0
            out.append(((a - 1 + j + frac) * step, "vop"))
        times = [t for t, _h in out]
        shift = esn.anchor_shift(times, ref, p)
        info = {"anchor_samples": None if shift is None else round(shift, 2)}
        if shift is None:
            return out, info
        return [
            (r + shift, h + "+shift") if t is None else (t, h)
            for (t, h), r in zip(out, ref, strict=True)
        ], info
