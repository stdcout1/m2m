"""Tier B from the Harmonix Set: real songs with human beats, downbeats and sections (track R).

Sources (read 2026-12-07):

- Annotations: https://github.com/urinieto/harmonixset at commit 64abeb5 (2024-12-06), MIT
  licence (repository LICENSE, Oriol Nieto 2019). 912 Western pop songs, with beats and
  downbeats, functional sections, metadata, a YouTube URL per song and a DTW alignment
  score of that upload against the original audio. Nieto et al., "The Harmonix Set: Beats,
  Downbeats, and Functional Segment Annotations of Western Popular Music", ISMIR 2019.
- Reference spectrograms: Harmonix_melspecs.tgz (Dropbox link in the repository README),
  mel power spectrograms of the original audio (22050 Hz, 80 mels, n_fft 2048, hop 1024).
  Their own licence (LICENSE in the archive) forbids modifying or reverse engineering them;
  they are only read, as the reference each download is aligned to.
- Selection: only the 200 songs outside SongFormDB-HX (CC-BY-4.0,
  huggingface.co/datasets/ASLP-lab/SongFormDB at 4fc4b47, data/HX/SongFormDB-HX.jsonl,
  kept in shared/datasets/songformdb_hx/), the 712 Harmonix songs SongFormer was trained
  and validated on. The 200 are SongFormBench's HarmonixSet part (checked against
  SongFormBench.jsonl: same ids, no overlap). A seeded draw per genre group (QUOTAS),
  songs up to MAX_DURATION_S.
- Audio: the recordings themselves are not distributed. Each one is fetched from YouTube
  with yt-dlp (shared/envs/ytdlp): first the set's own URL, then, when that upload does not
  align (music videos are often edited), up to four search results for the same artist and
  title. Copyrighted; for private use only (docs/DECISIONS.md, the human's answer to track
  R). Everything stays in shared/datasets/; nothing is committed, copied out or uploaded.

Alignment, per download. The download is decoded by stage 0 (the canonical FLAC), mixed to
mono, resampled to 22050 Hz, and turned into the same mel power spectrogram; both sides
become per-band z-scored log-mel features. The reference is cut into windows of 256 frames
(11.9 s). For each window, Pearson correlation against every lag of the download gives the
window's best lag; the song's lag is the most common one among confident windows. A window
contradicts the song's lag when it is confident (r >= MIN_R), prefers another lag, and the
song's lag is clearly worse there (by more than TIE): an edit, a different mix or version.
Fine offset: the download's spectrogram is recomputed at sample shifts (16 samples at
22050 Hz, 0.73 ms) within one hop either side, and each window's best shift is
interpolated. An item is accepted when no window contradicts, at most a fifth of the
windows are weak, the per-window fine offsets agree (MAD and maximum deviation), and they
show no drift (a speed change). Everything measured is kept in case.json ("alignment").
The resolution is the spectrogram's: the per-window spread is about 1 to 3 ms on clean
items. What is not measured is any delay between the annotators' audio and the audio the
spectrograms were made from (decoders of the time); case.json also reports, as a
diagnostic only, the lag that best lines the annotated beats up with the download's onset
envelope.

Truth, per item (an m2m-chart, validated strictly), in the canonical FLAC's samples:

- tempo map: one anchor on every annotated beat (time + the measured offset); beat 0 is the
  first annotated downbeat, earlier beats are negative; a time signature entry wherever
  the number of beats between downbeats changes;
- sections: each annotated boundary moved to the nearest annotated downbeat (bar lines;
  the move is recorded), labels mapped to the format's vocabulary (LABELS; the raw label is
  kept in case.json), repeat clusters from identical raw labels ("chorus" and "chorus2"
  differ), no intensity;
- no events.

Usage:
    python -m m2m.tier_b_harmonix build [--seed 0] [--out shared/datasets/tier_b_harmonix]
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import subprocess
import time
from fractions import Fraction
from pathlib import Path

import numpy as np
import scipy.fft
from scipy.signal import resample_poly

from m2m import audio as audio_io
from m2m import stage0
from m2m.jsonio import read_json, sha256_file, sha256_json, write_json
from m2m.paths import datasets_dir, shared_dir
from m2m.synth import items_sha256
from m2m.timebase import fraction_to_beat
from m2m.validate import validate

GENERATOR_VERSION = "0.2.0"  # 0.2.0: only songs SongFormer never trained on
GENERATED_UTC = "2026-12-07T00:00:00Z"
REPO_URL = "https://github.com/urinieto/harmonixset"
REPO_COMMIT = "64abeb509429e73d74559fb98e621dac866efea1"
MELSPEC_URL = "https://www.dropbox.com/s/zxnqlx0hxz0lsyc/Harmonix_melspecs.tgz?dl=1"
MELSPEC_SHA256 = "fee15a538c20efd417d9e8afcf42b580bacbd2e491b7c6d168e1a7c56d7682e3"
LICENSES = {
    "annotations": "MIT (harmonixset repository LICENSE, Oriol Nieto 2019)",
    "reference_spectrograms": "Harmonix_melspecs LICENSE (no modification or reverse "
    "engineering); read only, as the alignment reference",
    "audio": "copyrighted recordings fetched from YouTube; private use only "
    "(docs/DECISIONS.md); never committed, copied out of shared/ or uploaded",
}
CITATION = (
    "Nieto, McCallum, Davies, Robertson, Stark, Egozy, 'The Harmonix Set: Beats, Downbeats, "
    "and Functional Segment Annotations of Western Popular Music', ISMIR 2019."
)

# Songs per genre group, in the order they are filled. Weighted to the human's music
# (docs/DECISIONS.md: cloud rap / electronic) while keeping pop and band music.
QUOTAS = (
    ("Dance/Electronic", ("Dance/Electronic",), 8),
    ("Hip-Hop", ("Hip-Hop",), 8),
    ("Pop", ("Pop",), 8),
    ("R&B", ("R&B",), 2),
    ("Rock", ("Rock", "Alternative", "Metal", "Grunge", "Classic Rock", "Pop-Rock", "Prog"), 4),
    ("Country", ("Country",), 2),
)
# SongFormer (track R's challenger) was trained on 712 Harmonix songs: SongFormDB-HX,
# 512 train + 200 val. Only the other 200 (SongFormBench's HarmonixSet part) are eligible.
SONGFORMDB_HX_URL = (
    "https://huggingface.co/datasets/ASLP-lab/SongFormDB/resolve/"
    "4fc4b4709ceb020616431b3e9ebce84519a37326/data/HX/SongFormDB-HX.jsonl"
)
SONGFORMDB_HX_SHA256 = "7e67a866c440d36fe4f6bffe823dfeeb7ac14256dd8791d000413212ca392eb5"
MAX_DURATION_S = 300.0  # SongFormer runs at about 1.5x real time on this machine
MAX_TRIES_PER_SLOT = 3  # candidate songs tried per accepted song
SEARCH_RESULTS = 4  # extra uploads tried per song when the set's own URL does not align

SR, N_FFT, HOP, N_MELS = 22050, 2048, 1024, 80
ALIGN = {
    "window_frames": 256,
    "min_r": 0.6,
    "tie": 0.05,
    "max_weak_frac": 0.2,
    "fine_step": 16,
    "max_mad_ms": 5.0,
    "max_dev_ms": 25.0,
    "max_drift_ms": 10.0,
}

# Harmonix raw label (trailing digits removed) -> chart label
LABELS = {
    "intro": "intro",
    "verse": "verse",
    "prechorus": "pre-chorus",
    "chorus": "chorus",
    "altchorus": "chorus",
    "postchorus": "post-chorus",
    "bridge": "bridge",
    "transition": "bridge",
    "inst": "inst",
    "instrumental": "inst",
    "solo": "inst",
    "gtr": "inst",
    "break": "breakdown",
    "breakdown": "breakdown",
    "outro": "outro",
    "silence": "silence",
}
NO_CLUSTER = {"silence", "end"}


# ---------------------------------------------------------------------------------------- #
# Mel spectrogram (librosa 0.7 defaults: slaney mel, periodic Hann, centred, power 2)
# ---------------------------------------------------------------------------------------- #


def _hz_to_mel(f):
    f = np.asarray(f, dtype=float)
    f_sp, min_hz, logstep = 200.0 / 3, 1000.0, np.log(6.4) / 27.0
    lin = f / f_sp
    log = min_hz / f_sp + np.log(np.maximum(f, 1e-9) / min_hz) / logstep
    return np.where(f >= min_hz, log, lin)


def _mel_to_hz(m):
    m = np.asarray(m, dtype=float)
    f_sp, min_hz, logstep = 200.0 / 3, 1000.0, np.log(6.4) / 27.0
    min_mel = min_hz / f_sp
    return np.where(m >= min_mel, min_hz * np.exp(logstep * (m - min_mel)), f_sp * m)


def mel_filters(sr: int = SR, n_fft: int = N_FFT, n_mels: int = N_MELS) -> np.ndarray:
    fft_f = np.linspace(0, sr / 2, 1 + n_fft // 2)
    mel_f = _mel_to_hz(np.linspace(_hz_to_mel(0.0), _hz_to_mel(sr / 2), n_mels + 2))
    fdiff = np.diff(mel_f)
    ramps = mel_f[:, None] - fft_f[None, :]
    w = np.zeros((n_mels, len(fft_f)))
    for i in range(n_mels):
        w[i] = np.maximum(0, np.minimum(-ramps[i] / fdiff[i], ramps[i + 2] / fdiff[i + 1]))
    return w * (2.0 / (mel_f[2 : n_mels + 2] - mel_f[:n_mels]))[:, None]


_MEL = mel_filters()
_WIN = 0.5 - 0.5 * np.cos(2 * np.pi * np.arange(N_FFT) / N_FFT)


def melspec(y: np.ndarray) -> np.ndarray:
    y = np.pad(y, N_FFT // 2, mode="reflect")
    n = 1 + (len(y) - N_FFT) // HOP
    out = np.empty((N_MELS, n), dtype=np.float32)
    for a in range(0, n, 2048):  # chunks keep memory small
        idx = np.arange(N_FFT)[None, :] + HOP * np.arange(a, min(n, a + 2048))[:, None]
        spec = np.abs(scipy.fft.rfft(y[idx] * _WIN, axis=1, workers=4)) ** 2
        out[:, a : a + len(idx)] = (_MEL @ spec.T).astype(np.float32)
    return out


def features(mel: np.ndarray) -> np.ndarray:
    db = 10 * np.log10(np.maximum(mel, 1e-10))
    db = np.maximum(db, db.max() - 80.0)
    return (db - db.mean(axis=1, keepdims=True)) / (db.std(axis=1, keepdims=True) + 1e-6)


# ---------------------------------------------------------------------------------------- #
# Alignment
# ---------------------------------------------------------------------------------------- #


def _parabolic(v: np.ndarray, k: int) -> float:
    if 0 < k < len(v) - 1 and np.all(np.isfinite(v[k - 1 : k + 2])):
        a, b, c = v[k - 1], v[k], v[k + 1]
        den = a - 2 * b + c
        if den < 0:
            return k + 0.5 * (a - c) / den
    return float(k)


def window_lags(ref: np.ndarray, dl: np.ndarray, w: int) -> list[dict]:
    """Per reference window: Pearson r against every lag of the download (FFT)."""
    nb, no = ref.shape
    ny = dl.shape[1]
    if ny < w:
        return []
    n = 1 << int(np.ceil(np.log2(ny + w)))
    f_dl = np.fft.rfft(dl, n, axis=1)
    c1 = np.concatenate([[0.0], np.cumsum(dl.sum(axis=0, dtype=np.float64))])
    c2 = np.concatenate([[0.0], np.cumsum((dl.astype(np.float64) ** 2).sum(axis=0))])
    p = ny - w + 1
    big_n = nb * w
    s1, s2 = c1[w : w + p] - c1[:p], c2[w : w + p] - c2[:p]
    sd = np.sqrt(np.maximum(s2 / big_n - (s1 / big_n) ** 2, 1e-12))
    out = []
    for k in range(no // w):
        a = ref[:, k * w : (k + 1) * w].astype(np.float64)
        if a.std() < 0.2:  # silence or a flat stretch: nothing to align on
            out.append({"window": k, "informative": False})
            continue
        an = (a - a.mean()) / a.std()
        xc = np.fft.irfft(np.conj(np.fft.rfft(an, n, axis=1)) * f_dl, n, axis=1).sum(axis=0)[:p]
        r = xc / (big_n * sd)
        out.append({"window": k, "informative": True, "r": r, "start": k * w})
    return out


def align(ref_mel: np.ndarray, y22: np.ndarray) -> dict:
    """Constant offset (seconds, download minus original) and the evidence for it."""
    cfg = ALIGN
    w = cfg["window_frames"]
    ref = features(ref_mel)
    dl = features(melspec(y22))
    wins = window_lags(ref, dl, w)
    info = [x for x in wins if x["informative"]]
    if not info:
        return {"accepted": False, "reason": "no informative windows"}
    best = []
    for x in info:
        r = x["r"]
        p = int(np.argmax(r))
        best.append((p - x["start"], float(r[p])))
    confident = [lag for lag, rb in best if rb >= cfg["min_r"]]
    if not confident:
        return {"accepted": False, "reason": "no confident window", "n_windows": len(info)}
    lags, counts = np.unique(confident, return_counts=True)
    song_lag = int(lags[np.argmax(counts)])
    rows, contradicting, weak = [], 0, 0
    for x, (lag, rb) in zip(info, best, strict=True):
        p = x["start"] + song_lag
        rg = float(x["r"][p]) if 0 <= p < len(x["r"]) else float("-inf")
        state = "ok"
        if rb < cfg["min_r"]:
            state = "weak"
            weak += 1
        elif abs(lag - song_lag) > 1 and rg < rb - cfg["tie"]:
            state = "contradicts"
            contradicting += 1
        rows.append(
            {
                "window": x["window"],
                "best_lag_frames": lag - song_lag,
                "r_best": round(rb, 3),
                "r_song": round(rg, 3) if np.isfinite(rg) else None,
                "state": state,
            }
        )
    out = {
        "coarse_lag_frames": song_lag,
        "n_windows": len(info),
        "n_weak": weak,
        "n_contradicting": contradicting,
        "windows": rows,
    }
    if contradicting:
        return {**out, "accepted": False, "reason": f"{contradicting} window(s) contradict"}
    if weak > cfg["max_weak_frac"] * len(info):
        return {**out, "accepted": False, "reason": f"{weak} weak window(s)"}
    # Fine: shifts within one hop either side, per-window Pearson at zero lag.
    no = ref.shape[1]
    shifts = np.arange(-HOP, HOP + 1, cfg["fine_step"])
    good = [r["window"] for r in rows if r["state"] == "ok"]
    curves = np.full((len(shifts), len(good)), np.nan)
    for i, d in enumerate(shifts):
        start = song_lag * HOP + int(d)
        ys = y22[start:] if start >= 0 else np.concatenate([np.zeros(-start), y22])
        f = features(melspec(ys))
        m = min(no, f.shape[1])
        for j, k in enumerate(good):
            a0, a1 = k * w, (k + 1) * w
            if a1 > m:
                continue
            a, b = ref[:, a0:a1], f[:, a0:a1]
            an, bn = (a - a.mean()) / (a.std() + 1e-9), (b - b.mean()) / (b.std() + 1e-9)
            curves[i, j] = float((an * bn).mean())
    offs = []
    for j, k in enumerate(good):
        v = curves[:, j]
        if np.isnan(v).all():
            continue
        kk = int(np.nanargmax(v))
        if kk in (0, len(v) - 1):
            return {**out, "accepted": False, "reason": f"window {k} peaks at the search edge"}
        offs.append((k, (song_lag * HOP + shifts[0] + _parabolic(v, kk) * cfg["fine_step"]) / SR))
    if len(offs) < 3:
        return {**out, "accepted": False, "reason": "too few windows for the fine offset"}
    ks = np.array([k for k, _ in offs], dtype=float)
    o = np.array([v for _, v in offs])
    offset = float(np.median(o))
    dev = (o - offset) * 1000
    slope = np.polyfit(ks, o, 1)[0] * 1000  # ms per window
    drift = abs(slope) * (ks.max() - ks.min())
    out.update(
        {
            "offset_s": offset,
            "fine_offsets_ms_dev": np.round(dev, 2).tolist(),
            "mad_ms": float(np.median(np.abs(dev))),
            "max_dev_ms": float(np.abs(dev).max()),
            "drift_ms": float(drift),
            "resolution_ms": cfg["fine_step"] / SR * 1000,
        }
    )
    if out["mad_ms"] > cfg["max_mad_ms"] or out["max_dev_ms"] > cfg["max_dev_ms"]:
        return {**out, "accepted": False, "reason": "fine offsets disagree"}
    if drift > cfg["max_drift_ms"]:
        return {**out, "accepted": False, "reason": f"drift {drift:.1f} ms (speed change)"}
    return {**out, "accepted": True, "reason": "constant offset"}


PIECES = {
    "max_pieces": 6,
    "smooth_frames": 21,
    "switch_penalty": 8.0,
    "min_piece_s": 4.0,
    "min_piece_r": 0.5,
    "cut_snap_s": 1.0,
    "cut_preroll_s": 0.02,
    "fade_s": 0.005,
}


def piecewise(ref_mel: np.ndarray, y22: np.ndarray) -> dict:
    """The reference as a few constant-offset pieces of the download (a shortened edit).

    Candidate lags come from the confident windows of the wide search; per frame, each
    candidate scores the band-averaged product of the z-scored features (smoothed); a
    Viterbi pass picks one lag per frame with a penalty per switch. Pieces shorter than
    min_piece_s or matching worse than min_piece_r reject the download."""
    cfg = PIECES
    ref = features(ref_mel)
    dl = features(melspec(y22))
    no, ny = ref.shape[1], dl.shape[1]
    wins = [x for x in window_lags(ref, dl, ALIGN["window_frames"]) if x["informative"]]
    lags = []
    for x in wins:
        p = int(np.argmax(x["r"]))
        if x["r"][p] >= ALIGN["min_r"]:
            lag = p - x["start"]
            if all(abs(lag - other) > 2 for other in lags):
                lags.append(lag)
    if not lags:
        return {"accepted": False, "reason": "no confident window"}
    k = cfg["smooth_frames"]
    kern = np.ones(k) / k
    score = np.full((len(lags), no), -1.0)
    for i, lag in enumerate(lags):
        t = np.arange(no)
        ok = (t + lag >= 0) & (t + lag < ny)
        s = np.full(no, -1.0)
        s[ok] = (ref[:, t[ok]] * dl[:, t[ok] + lag]).mean(axis=0)
        score[i] = np.convolve(s, kern, mode="same")
    # Viterbi: maximise total score minus a penalty per switch.
    n_l = len(lags)
    acc = score[:, 0].copy()
    back = np.zeros((n_l, no), dtype=int)
    for t in range(1, no):
        stay = acc
        best_prev = int(np.argmax(acc))
        switch = acc[best_prev] - cfg["switch_penalty"]
        choose_switch = switch > stay
        back[:, t] = np.where(choose_switch, best_prev, np.arange(n_l))
        acc = np.where(choose_switch, switch, stay) + score[:, t]
    path = np.empty(no, dtype=int)
    path[-1] = int(np.argmax(acc))
    for t in range(no - 1, 0, -1):
        path[t - 1] = back[path[t], t]
    pieces = []
    start = 0
    for t in range(1, no + 1):
        if t == no or path[t] != path[start]:
            lag = lags[path[start]]
            pieces.append(
                {
                    "ref_frames": [start, t],
                    "lag_frames": lag,
                    "r": round(float(score[path[start], start:t].mean()), 3),
                }
            )
            start = t
    out = {"candidate_lags": lags, "pieces": pieces}
    if len(pieces) > cfg["max_pieces"]:
        return {**out, "accepted": False, "reason": f"{len(pieces)} pieces"}
    for p in pieces:
        dur = (p["ref_frames"][1] - p["ref_frames"][0]) * HOP / SR
        if dur < cfg["min_piece_s"]:
            return {**out, "accepted": False, "reason": f"a piece of {dur:.1f} s"}
        if p["r"] < cfg["min_piece_r"]:
            return {**out, "accepted": False, "reason": f"a piece matches at r {p['r']}"}
    return {**out, "accepted": True, "reason": f"{len(pieces)} piece(s)"}


def piece_offset(ref: np.ndarray, y22: np.ndarray, frames: tuple[int, int], lag: int) -> float:
    """Sub-frame offset (seconds) of one piece: shift search within one hop of the lag,
    over the piece's frames a second clear of its cuts."""
    a, b = frames
    margin = int(1.0 * SR / HOP)
    a, b = a + margin, max(a + margin + 16, b - margin)
    shifts = np.arange(-HOP, HOP + 1, ALIGN["fine_step"])
    vals = []
    for d in shifts:
        start = lag * HOP + int(d)
        ys = y22[start:] if start >= 0 else np.concatenate([np.zeros(-start), y22])
        f = features(melspec(ys[: b * HOP + N_FFT]))
        m = min(b, f.shape[1])
        if m - a < 16:
            vals.append(-1.0)
            continue
        x, y = ref[:, a:m], f[:, a:m]
        xn, yn = (x - x.mean()) / (x.std() + 1e-9), (y - y.mean()) / (y.std() + 1e-9)
        vals.append(float((xn * yn).mean()))
    v = np.array(vals)
    kk = int(np.argmax(v))
    return (lag * HOP + shifts[0] + _parabolic(v, kk) * ALIGN["fine_step"]) / SR


def recut(
    pcm: np.ndarray,
    sr: int,
    ref_mel: np.ndarray,
    y22: np.ndarray,
    pw: dict,
    downbeats_s: list[float],
) -> tuple[np.ndarray, list[dict]]:
    """Rebuild the reference's edit from the download: piece by piece, cut just before the
    annotated downbeat nearest each switch, with a short crossfade."""
    cfg = PIECES
    ref = features(ref_mel)
    n_out = round(ref_mel.shape[1] * HOP / SR * sr)
    pieces = pw["pieces"]
    offs = [piece_offset(ref, y22, tuple(p["ref_frames"]), p["lag_frames"]) for p in pieces]
    cuts = []
    for p in pieces[1:]:
        t = p["ref_frames"][0] * HOP / SR
        near = [d for d in downbeats_s if abs(d - t) <= cfg["cut_snap_s"]]
        c = (min(near, key=lambda d: abs(d - t)) if near else t) - cfg["cut_preroll_s"]
        cuts.append(round(c * sr))
    bounds = [0, *cuts, n_out]
    out = np.zeros((n_out, pcm.shape[1]), dtype=np.float64)
    src = pcm.astype(np.float64)

    def take(a: int, b: int, off: int) -> np.ndarray:
        seg = np.zeros((b - a, pcm.shape[1]))
        lo, hi = max(a + off, 0), min(b + off, len(src))
        if hi > lo:
            seg[lo - (a + off) : hi - (a + off)] = src[lo:hi]
        return seg

    h = max(1, round(cfg["fade_s"] * sr / 2))
    detail = []
    for i in range(len(pieces)):
        a, b = bounds[i], bounds[i + 1]
        off = round(offs[i] * sr)
        out[a:b] = take(a, b, off)
        detail.append({"ref_s": [a / sr, b / sr], "offset_s": offs[i], "r": pieces[i]["r"]})
    for i, c in enumerate(cuts):
        a, b = max(0, c - h), min(n_out, c + h)
        w = np.linspace(0.0, 1.0, b - a)[:, None]
        prev = take(a, b, round(offs[i] * sr))
        nxt = take(a, b, round(offs[i + 1] * sr))
        out[a:b] = (1 - w) * prev + w * nxt
    return np.clip(np.round(out), -32768, 32767).astype(np.int16), detail


def beat_onset_lag_ms(y: np.ndarray, sr: int, beat_samples: list[int]) -> float | None:
    """Diagnostic only: the lag (within +-60 ms) that best lines annotated beats up with a
    spectral-flux onset envelope of the audio (1 ms hop). Positive: onsets come later."""
    hop = max(1, sr // 1000)
    n_fft = 1024
    if len(y) < n_fft * 4 or len(beat_samples) < 16:
        return None
    n = 1 + (len(y) - n_fft) // hop
    env = np.zeros(n)
    prev = None
    win = np.hanning(n_fft)
    for a in range(0, n, 4096):
        idx = np.arange(n_fft)[None, :] + hop * np.arange(a, min(n, a + 4096))[:, None]
        mag = np.log1p(100 * np.abs(np.fft.rfft(y[idx] * win, axis=1)))
        if prev is not None:
            mag_all = np.vstack([prev[None, :], mag])
        else:
            mag_all = np.vstack([mag[:1], mag])
        env[a : a + len(idx)] = np.maximum(np.diff(mag_all, axis=0), 0).sum(axis=1)
        prev = mag[-1]
    frames = np.array([(s - n_fft // 2) // hop for s in beat_samples])
    lags = np.arange(-60, 61)
    score = []
    for lag in lags:
        f = frames + lag
        f = f[(f >= 0) & (f < n)]
        score.append(env[f].mean() if len(f) else 0.0)
    return float(lags[int(np.argmax(score))] * hop / sr * 1000)


# ---------------------------------------------------------------------------------------- #
# Annotations -> truth
# ---------------------------------------------------------------------------------------- #


def read_beats(path: Path) -> list[tuple[Fraction, int]]:
    rows = []
    for line in path.read_text().splitlines():
        parts = line.split()
        if len(parts) >= 2:
            rows.append((Fraction(parts[0]), int(float(parts[1]))))
    return rows


def read_segments(path: Path) -> list[tuple[Fraction, str]]:
    rows = []
    for line in path.read_text().splitlines():
        parts = line.split(None, 1)
        if len(parts) == 2:
            rows.append((Fraction(parts[0]), parts[1].strip()))
    return rows


def base_label(raw: str) -> str:
    return re.sub(r"\d+$", "", raw.strip().lower())


def truth_from_annotations(
    beats: list[tuple[Fraction, int]],
    segments: list[tuple[Fraction, str]],
    offset_samples: int,
    sr: int,
    num_samples: int,
) -> tuple[dict, list[dict], dict]:
    """Tempo map and sections in canonical samples, plus per-section raw detail and notes."""
    samples = [round(t * sr) + offset_samples for t, _ in beats]
    if any(b <= a for a, b in zip(samples, samples[1:], strict=False)):
        raise ValueError("annotated beats are not strictly increasing")
    downs = [i for i, (_, pos) in enumerate(beats) if pos == 1]
    if len(downs) < 4:
        raise ValueError("fewer than four downbeats")
    first = downs[0]
    beat_of = [i - first for i in range(len(beats))]
    anchors = [{"beat": [b, 0, 1], "sample": s} for b, s in zip(beat_of, samples, strict=True)]
    # Time signatures: beats per bar between consecutive downbeats.
    sigs = []
    for a, b in zip(downs, downs[1:], strict=False):
        num = b - a
        if not sigs or sigs[-1]["numerator"] != num:
            sigs.append({"beat": [a - first, 0, 1], "numerator": num, "denominator": 4})
    tempo_map = {
        "kind": "anchored_per_bar",
        "anchors": anchors,
        "time_signatures": sigs,
        "confidence": 1.0,
        "warnings": ["anchors on every annotated beat (Harmonix Set)"],
    }
    # Bar lines in samples: annotated downbeats, extended by whole bars at both ends.
    bar_beats = [beat_of[i] for i in downs]
    bar_samples = [samples[i] for i in downs]
    period0 = (bar_samples[1] - bar_samples[0]) / (bar_beats[1] - bar_beats[0])
    num0 = bar_beats[1] - bar_beats[0]
    while bar_samples[0] - num0 * period0 > 0:
        bar_beats.insert(0, bar_beats[0] - num0)
        bar_samples.insert(0, round(bar_samples[0] - num0 * period0))
    num1 = bar_beats[-1] - bar_beats[-2]
    period1 = (bar_samples[-1] - bar_samples[-2]) / num1
    while bar_samples[-1] + num1 * period1 <= num_samples:
        bar_beats.append(bar_beats[-1] + num1)
        bar_samples.append(round(bar_samples[-1] + num1 * period1))
    bs = np.array(bar_samples, dtype=float)

    def nearest_bar(t: Fraction) -> tuple[int, float]:
        s = float(round(t * sr) + offset_samples)
        k = int(np.argmin(np.abs(bs - s)))
        return k, (bs[k] - s) / sr * 1000

    bounds = []
    for t, raw in segments:
        k, moved = nearest_bar(t)
        bounds.append((k, moved, raw))
    secs, detail, merged = [], [], 0
    for i in range(len(bounds) - 1):
        k0, mv, raw = bounds[i]
        k1 = bounds[i + 1][0]
        if base_label(raw) == "end":
            break
        if k1 <= k0:
            merged += 1  # two boundaries on one bar line: the shorter segment goes
            continue
        if secs and secs[-1]["_k1"] > k0:
            k0 = secs[-1]["_k1"]
        if k1 <= k0:
            merged += 1
            continue
        b = base_label(raw)
        secs.append(
            {
                "_k0": k0,
                "_k1": k1,
                "label": LABELS.get(b, b),
                "_raw": raw.strip().lower(),
                "_moved_ms": round(mv, 1),
            }
        )
    # make contiguous: each section ends where the next starts
    for a, b in zip(secs, secs[1:], strict=False):
        a["_k1"] = b["_k0"]
    counts: dict[str, int] = {}
    for s in secs:
        counts[s["_raw"]] = counts.get(s["_raw"], 0) + 1
    sections = []
    for i, s in enumerate(secs):
        cluster = (
            s["_raw"]
            if counts[s["_raw"]] >= 2 and base_label(s["_raw"]) not in NO_CLUSTER
            else None
        )
        sections.append(
            {
                "id": f"s{i}",
                "start_beat": fraction_to_beat(Fraction(bar_beats[s["_k0"]])),
                "end_beat": fraction_to_beat(Fraction(bar_beats[s["_k1"]])),
                "label": s["label"],
                "label_source": "harmonix",
                "repeat_cluster": cluster,
            }
        )
        detail.append(
            {
                "raw_label": s["_raw"],
                "moved_to_bar_ms": s["_moved_ms"],
                "bars": [s["_k0"], s["_k1"]],
            }
        )
    moved = [abs(d["moved_to_bar_ms"]) for d in detail]
    notes = {
        "boundaries_merged": merged,
        "boundary_move_ms_median": float(np.median(moved)) if moved else None,
        "boundary_move_ms_max": float(np.max(moved)) if moved else None,
    }
    return tempo_map, sections, {"sections": detail, **notes}


def truth_chart(tempo_map: dict, sections: list[dict], audio_meta: dict, comment: str) -> dict:
    return {
        "format": "m2m-chart/0.1",
        "comment": comment,
        "audio": audio_meta,
        "sync_convention": {
            "reference": "attack_start",
            "bias_ms": 0,
            "note": "Harmonix Set beat and section times plus the measured offset of this "
            "download (case.json alignment). The annotators' own reference point is not "
            "documented; see case.json beat_onset_lag_ms.",
        },
        "tempo_map": tempo_map,
        "sections": sections,
        "events": [],
        "charts": [],
        "provenance": {
            "pipeline": {
                "name": "m2m.tier_b_harmonix",
                "version": GENERATOR_VERSION,
                "profile": "tier_b_harmonix",
            },
            "models": {
                "truth.harmonix": {
                    "name": "Harmonix Set annotations",
                    "version": REPO_COMMIT[:7],
                    "role": "ground truth",
                    "license": "MIT",
                }
            },
            "created_utc": GENERATED_UTC,
        },
    }


# ---------------------------------------------------------------------------------------- #
# Selection, download, build
# ---------------------------------------------------------------------------------------- #


def load_set(raw: Path) -> list[dict]:
    d = raw / "repo" / "dataset"
    meta = {r["File"]: r for r in csv.DictReader(open(d / "metadata.csv", encoding="utf-8"))}
    urls = {
        r["File"]: r["URL"] for r in csv.DictReader(open(d / "youtube_urls.csv", encoding="utf-8"))
    }
    scores = {
        r["File"]: float(r["score"])
        for r in csv.DictReader(open(d / "youtube_alignment_scores.csv", encoding="utf-8"))
    }
    rows = []
    for f, m in sorted(meta.items()):
        rows.append({**m, "url": urls.get(f), "yt_score": scores.get(f)})
    return rows


def songformer_trained(path: Path) -> set[str]:
    """Harmonix song ids in SongFormDB-HX (SongFormer's train and validation songs)."""
    if sha256_file(path) != SONGFORMDB_HX_SHA256:
        raise RuntimeError(f"{path} does not match its recorded hash")
    ids = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            ids.add(json.loads(line)["id"].removeprefix("HX_"))
    return ids


def candidates(rows: list[dict], seed: int, exclude: set[str]) -> dict[str, list[dict]]:
    rng = np.random.default_rng(seed)
    out = {}
    for name, genres, _n in QUOTAS:
        pool = [
            r
            for r in rows
            if r["Genre"] in genres
            and r["url"]
            and float(r["Duration"]) <= MAX_DURATION_S
            and r["File"] not in exclude
        ]
        out[name] = [pool[i] for i in rng.permutation(len(pool))]
    return out


def ytdlp() -> Path:
    return shared_dir() / "envs" / "ytdlp" / "bin" / "yt-dlp"


def _run_ytdlp(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        [str(ytdlp()), "--js-runtimes", "node", "--no-playlist", "--no-progress", *args],
        capture_output=True,
        text=True,
        timeout=600,
    )


def search(query: str, n: int) -> list[str]:
    r = _run_ytdlp(["--flat-playlist", "--print", "id", f"ytsearch{n}:{query}"])
    return [line.strip() for line in r.stdout.splitlines() if line.strip()]


def download(video: str, dest: Path) -> dict | None:
    """Best audio stream as served (no re-encode) into dest/; None if it fails."""
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    fields = "%(id)s\t%(ext)s\t%(acodec)s\t%(abr)s\t%(duration)s\t%(title)s\t%(uploader)s"
    url = video if video.startswith("http") else f"https://www.youtube.com/watch?v={video}"
    r = _run_ytdlp(
        [
            "-f",
            "bestaudio",
            "--no-part",
            "-o",
            str(dest / "source.%(ext)s"),
            "--print",
            f"after_move:{fields}",
            url,
        ]
    )
    files = sorted(dest.glob("source.*"))
    if r.returncode != 0 or not files:
        shutil.rmtree(dest, ignore_errors=True)
        return None
    line = (r.stdout.strip().splitlines() or [""])[-1].split("\t")
    keys = ("id", "ext", "acodec", "abr", "duration", "title", "uploader")
    info = dict(zip(keys, line, strict=False))
    info["file"] = files[0].name
    info["sha256"] = sha256_file(files[0])
    info["url"] = f"https://www.youtube.com/watch?v={info.get('id', video)}"
    return info


def to_22050_mono(pcm: np.ndarray, sr: int) -> np.ndarray:
    x = pcm.astype(np.float64).mean(axis=1) / 32768.0
    r = Fraction(SR, sr)
    return resample_poly(x, r.numerator, r.denominator)


def try_source(
    row: dict, video: str, case_dir: Path, ref_mel: np.ndarray, downbeats_s: list[float], log
) -> dict | None:
    work = case_dir / "_try"
    info = download(video, work)
    time.sleep(2.0)  # be polite to YouTube
    if info is None:
        log(f"    {video}: download failed")
        return None
    meta = stage0.run(work / info["file"], work)
    pcm, sr = audio_io.read_pcm16(work / stage0.CANONICAL_NAME)
    al = align(ref_mel, to_22050_mono(pcm, sr))
    log(
        f"    {info.get('id')} '{info.get('title', '')[:50]}': {al['reason']}"
        + (
            f", offset {al['offset_s']:.3f} s, MAD {al['mad_ms']:.2f} ms"
            if al.get("offset_s") is not None
            else ""
        )
    )
    if al["accepted"]:
        return {
            "source": info,
            "alignment": al,
            "accepted": True,
            "meta": meta,
            "pcm": pcm,
            "sr": sr,
            "canonical": work / stage0.CANONICAL_NAME,
            "recut": None,
        }
    if al.get("n_contradicting"):
        # The reference may be a shortened edit of this recording: rebuild the edit.
        y22 = to_22050_mono(pcm, sr)
        pw = piecewise(ref_mel, y22)
        log(f"      piecewise: {pw['reason']}")
        if pw["accepted"]:
            cut_pcm, detail = recut(pcm, sr, ref_mel, y22, pw, downbeats_s)
            rdir = work / "recut"
            audio_io.write_flac16(rdir / "recut.flac", cut_pcm, sr)
            rmeta = stage0.run(rdir / "recut.flac", rdir)
            rpcm, _ = audio_io.read_pcm16(rdir / stage0.CANONICAL_NAME)
            ver = align(ref_mel, to_22050_mono(rpcm, sr))
            ok = ver["accepted"] and abs(ver.get("offset_s", 1.0)) < 0.05
            log(
                f"      rebuilt edit: {ver['reason']}"
                + (
                    f", offset {ver['offset_s'] * 1000:.1f} ms, MAD {ver['mad_ms']:.2f} ms"
                    if ver.get("offset_s") is not None
                    else ""
                )
            )
            if ok:
                return {
                    "source": info,
                    "alignment": ver,
                    "accepted": True,
                    "meta": rmeta,
                    "pcm": rpcm,
                    "sr": sr,
                    "canonical": rdir / stage0.CANONICAL_NAME,
                    "recut": {
                        "pieces": detail,
                        "piecewise": {k: pw[k] for k in ("candidate_lags", "pieces")},
                        "first_alignment": al,
                    },
                }
            al = {**al, "reason": f"{al['reason']}; rebuilt edit: {ver['reason']}"}
        else:
            al = {**al, "reason": f"{al['reason']}; piecewise: {pw['reason']}"}
    shutil.rmtree(work, ignore_errors=True)
    return {"source": info, "alignment": al, "accepted": False}


def build_case(row: dict, raw: Path, out: Path, log) -> tuple[dict | None, list[dict]]:
    case = row["File"]
    case_dir = out / case
    ref_mel = np.load(raw / "melspecs" / f"{case}-mel.npy", allow_pickle=False)
    d = raw / "repo" / "dataset"
    beats = read_beats(d / "beats_and_downbeats" / f"{case}.txt")
    segs = read_segments(d / "segments" / f"{case}.txt")
    downbeats_s = [float(t) for t, pos in beats if pos == 1]
    attempts = []
    tried = set()
    order = [row["url"]]
    got = None
    for k in range(1 + SEARCH_RESULTS):
        if k == 1:
            q = f"{row['Artist']} {row['Title']} audio"
            order += [v for v in search(q, SEARCH_RESULTS) if v not in tried]
        if k >= len(order):
            break
        video = order[k]
        vid = video.rsplit("=", 1)[-1]
        if vid in tried:
            continue
        tried.add(vid)
        res = try_source(row, video, case_dir, ref_mel, downbeats_s, log)
        if res is None:
            attempts.append({"video": vid, "result": "download failed"})
            continue
        attempts.append(
            {
                "video": vid,
                "title": res["source"].get("title"),
                "result": res["alignment"]["reason"],
            }
        )
        if res["accepted"]:
            got = res
            break
    if got is None:
        shutil.rmtree(case_dir, ignore_errors=True)
        return None, attempts
    work = case_dir / "_try"
    src_file = work / got["source"]["file"]
    for p in case_dir.iterdir():
        if p != work:
            shutil.rmtree(p) if p.is_dir() else p.unlink()
    shutil.move(str(src_file), case_dir / got["source"]["file"])
    shutil.move(str(got["canonical"]), case_dir / "mix.flac")
    shutil.rmtree(work)
    sr, pcm = got["sr"], got["pcm"]
    off = round(got["alignment"]["offset_s"] * sr)
    tempo_map, sections, sec_notes = truth_from_annotations(beats, segs, off, sr, pcm.shape[0])
    audio_meta = {
        **got["meta"]["audio"],
        "canonical_file": "mix.flac",
    }
    truth = truth_chart(
        tempo_map,
        sections,
        audio_meta,
        f"Tier B ground truth: Harmonix Set {case} ({row['Artist']} - {row['Title']}), "
        f"audio from {got['source']['url']}.",
    )
    errors = validate(truth, strict=True)
    if errors:
        raise AssertionError(f"truth for {case} does not validate: {errors[:3]}")
    write_json(case_dir / "truth.chart.json", truth)
    beat_s = [a["sample"] for a in tempo_map["anchors"]]
    lag = beat_onset_lag_ms(pcm.astype(np.float64).mean(axis=1) / 32768.0, sr, beat_s)
    case_meta = {
        "harmonix": {
            k: row[k]
            for k in (
                "File",
                "Title",
                "Artist",
                "Release",
                "Duration",
                "BPM",
                "Time Signature",
                "Genre",
                "MusicBrainz Id",
            )
        },
        "harmonix_url": row["url"],
        "harmonix_yt_score": row["yt_score"],
        "source": got["source"],
        "alignment": got["alignment"],
        "recut": got["recut"],
        "offset_samples": off,
        "beat_onset_lag_ms": lag,
        "sections": sec_notes,
        "attempts": attempts,
        "licenses": LICENSES,
        "files": {
            p.name: sha256_file(p)
            for p in sorted(case_dir.iterdir())
            if p.is_file() and p.name != "case.json"
        },
    }
    write_json(case_dir / "case.json", case_meta)
    return case_meta, attempts


def build(out: Path, seed: int, log=print) -> dict:
    raw = datasets_dir() / "harmonixset"
    if sha256_file(raw / "melspecs_download" / "Harmonix_melspecs.tgz") != MELSPEC_SHA256:
        raise RuntimeError("reference spectrogram archive does not match its recorded hash")
    out.mkdir(parents=True, exist_ok=True)
    rows = load_set(raw)
    trained = songformer_trained(datasets_dir() / "songformdb_hx" / "SongFormDB-HX.jsonl")
    cands = candidates(rows, seed, trained)
    cases, items, rejected = {}, [], {}
    old = read_json(out / "index.json") if (out / "index.json").exists() else None
    for name, _genres, quota in QUOTAS:
        got = 0
        for row in cands[name][: quota * MAX_TRIES_PER_SLOT]:
            if got >= quota:
                break
            case = row["File"]
            if old and case in old.get("cases", {}) and (out / case / "case.json").exists():
                meta = read_json(out / case / "case.json")
                log(f"  {case}: kept from the previous build")
            elif old and case in old.get("rejected", {}):
                rejected[case] = old["rejected"][case]
                log(f"  {case}: rejected in the previous build")
                continue
            else:
                log(f"  [{name} {got + 1}/{quota}] {case}: {row['Artist']} - {row['Title']}")
                meta, attempts = build_case(row, raw, out, log)
                if meta is None:
                    rejected[case] = {"genre": row["Genre"], "attempts": attempts}
                    continue
            got += 1
            cases[case] = {
                "genre": row["Genre"],
                "artist": row["Artist"],
                "title": row["Title"],
                "source": meta["source"]["url"],
                "offset_s": round(meta["alignment"]["offset_s"], 4),
                "alignment_mad_ms": round(meta["alignment"]["mad_ms"], 2),
                "beat_onset_lag_ms": meta["beat_onset_lag_ms"],
            }
            items.append(
                {
                    "id": f"{case}/yt",
                    "case": case,
                    "variant": "yt",
                    "file": f"{case}/mix.flac",
                    "truth": f"{case}/truth.chart.json",
                    "kind": "harmonix_song",
                }
            )
            write_json(out / "index.json", _index(seed, cases, items, rejected))
    index = _index(seed, cases, items, rejected)
    write_json(out / "index.json", index)
    return index


def _index(seed: int, cases: dict, items: list, rejected: dict) -> dict:
    config = {
        "seed": seed,
        "quotas": QUOTAS,
        "max_duration_s": MAX_DURATION_S,
        "align": ALIGN,
        "pieces": PIECES,
        "exclude": {"songformdb_hx": SONGFORMDB_HX_URL, "sha256": SONGFORMDB_HX_SHA256},
    }
    return {
        "dataset": f"tier_b_harmonix@{GENERATOR_VERSION}",
        "tier": "B",
        "generator_version": GENERATOR_VERSION,
        "source": {
            "annotations": {
                "url": REPO_URL,
                "commit": REPO_COMMIT,
                "license": LICENSES["annotations"],
            },
            "reference_spectrograms": {
                "url": MELSPEC_URL,
                "sha256": MELSPEC_SHA256,
                "license": LICENSES["reference_spectrograms"],
            },
            "audio": {
                "from": "YouTube (per case: cases.<id>.source)",
                "license": LICENSES["audio"],
            },
            "citation": CITATION,
        },
        "selection": json.loads(json.dumps(config)),
        "config_sha256": sha256_json(json.loads(json.dumps(config))),
        "cases": cases,
        "rejected": rejected,
        "items": items,
        "items_sha256": items_sha256(i["id"] for i in items),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m m2m.tier_b_harmonix")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--seed", type=int, default=0)
    b.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    out = Path(a.out or datasets_dir() / "tier_b_harmonix")
    index = build(out, a.seed)
    print(
        f"{index['dataset']}: {len(index['items'])} songs, {len(index['rejected'])} rejected -> {out}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
