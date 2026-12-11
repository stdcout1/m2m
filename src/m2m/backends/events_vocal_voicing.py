"""Track V (detect): sung notes from the vocal stem's own voicing, no transcription model.

A monophonic singing transcriber in the spirit of pYIN plus note segmentation (Mauch and
Dixon 2014; Mauch et al. 2015, Tony), written here in numpy (MIT) so that every onset is a
measured time of the stem itself (docs/tracks/V/detect.md):

1. Periodicity track: the stem at 22.05 kHz (scipy.signal.resample_poly, zero-phase), every
   `hop_ms`, the normalised correlation of a `window_ms` window with itself one lag later, for
   every integer lag of `fmin_hz`..`fmax_hz`. A frame's lag is the shortest one within
   `octave_tol` of the best correlation (a period's multiples correlate as well), refined by a
   parabola; voiced where that correlation reaches `voiced_r` and the frame's power is within
   `floor_db` of the stem's loud frames (95th percentile).
2. Notes: a voiced run that follows at least `min_gap_ms` of unvoiced frames starts a note (an
   onset after silence or an unvoiced consonant). Inside a run, the pitch (median over
   `smooth_ms`) moving more than `split_semitones` from the current note's median for at
   least `split_ms` starts a new note at the midpoint of the transition (the frame where the
   track crosses halfway between the two medians). Notes shorter than `min_note_ms` are
   dropped; a note's pitch is the median of its track, its length runs to the next note or
   the run's end.
3. Time: a run's onset is refined by events_vocal_lib.periodic_rise at the note's pitch (the
   rise of periodic power at its period, as `vocal_bp_periodic`); a split keeps its midpoint.
   A run whose rise is not found within `refine_window_ms` (no quiet point: breath, a voiced
   consonant gliding in, noise) is dropped (`unrefined: drop`; `keep` charts it at its frame
   time). Candidates keep the frame time as `voicing_sample` (raw detector time, handoff rule
   5).

Defaults were chosen on RWC-P's dev half (15 songs) and checked on the other 15
(docs/tracks/V/detect.md, section 3.2): dropping unrefined runs and splitting only at 1.5
semitones held for 100 ms took the held-out tight F1 at 10 ms from 0.420 to 0.521 and the p95
from 35.8 to 20.3 ms.

On stems with backing vocals the correlation drops where two voices sing different pitches,
so harmonies read as unvoiced rather than as extra notes.
"""

from __future__ import annotations

from math import gcd
from pathlib import Path

import numpy as np
from scipy.signal import resample_poly

from m2m.audio import read_pcm16
from m2m.backends import events_vocal_bp as evb
from m2m.backends import events_vocal_lib as vl
from m2m.jsonio import write_json
from m2m.stages import BackendInfo, EventsBackend, StageInputs, register

TRACK_SR = 22050


def _csum(v: np.ndarray) -> np.ndarray:
    return np.concatenate([[0.0], np.cumsum(v, dtype=np.float64)])


def periodicity_track(x: np.ndarray, sr: int, p: dict) -> dict:
    """Frames every hop_ms of the canonical signal: times (canonical samples), best
    correlation, f0 (Hz, NaN where unvoiced), power (dB), voiced flags."""
    g = gcd(TRACK_SR, sr)
    y = resample_poly(x, TRACK_SR // g, sr // g) if sr != TRACK_SR else np.asarray(x, float)
    ys = TRACK_SR
    hop = ys * p["hop_ms"] / 1000.0
    n_fr = int(len(y) / hop)
    centres = np.round(np.arange(n_fr) * hop).astype(np.int64)
    W = int(round(p["window_ms"] * ys / 1000.0))
    lmin = int(np.floor(ys / p["fmax_hz"]))
    lmax = int(np.ceil(ys / p["fmin_hz"]))
    pad = W + lmax + 2
    yp = np.pad(y, (pad, pad))
    c = centres + pad
    sq = _csum(yp * yp)
    lags = np.arange(lmin, lmax + 1)
    R = np.empty((len(lags), n_fr))
    for k, L in enumerate(lags):
        # u = yp[a : a + W], v = yp[a - L : a - L + W], centred on the frame: a = c - W//2 + L//2
        a = c - W // 2 + L // 2
        prod = _csum(yp[L:] * yp[:-L])  # prod[m] = sum over i < m of yp[i + L] * yp[i]
        suv = prod[a - L + W] - prod[a - L]
        suu = sq[a + W] - sq[a]
        svv = sq[a - L + W] - sq[a - L]
        R[k] = suv / np.sqrt(np.maximum(suu * svv, 1e-30))
    best = R.max(axis=0)
    ok = R >= (best - p["octave_tol"])[None, :]
    k0 = np.argmax(ok, axis=0)  # the shortest lag close to the best
    # walk up to the local maximum of r from that lag
    idx = np.arange(n_fr)
    for _ in range(8):
        nxt = np.minimum(k0 + 1, len(lags) - 1)
        up = R[nxt, idx] > R[k0, idx]
        if not up.any():
            break
        k0 = np.where(up, nxt, k0)
    rk = R[k0, idx]
    ra = R[np.maximum(k0 - 1, 0), idx]
    rb = R[np.minimum(k0 + 1, len(lags) - 1), idx]
    den = ra - 2 * rk + rb
    frac = np.where(den < 0, 0.5 * (ra - rb) / np.where(den < 0, den, -1.0), 0.0)
    lag = lags[k0] + np.clip(frac, -0.5, 0.5)
    power = (sq[c + W // 2] - sq[c - W // 2]) / W
    pdb = 10.0 * np.log10(np.maximum(power, 1e-20))
    loud = np.percentile(pdb, 95) if n_fr else 0.0
    voiced = (rk >= p["voiced_r"]) & (pdb >= loud - p["floor_db"])
    f0 = np.where(voiced, ys / lag, np.nan)
    return {
        "times": centres * (sr / ys),
        "r": rk,
        "f0": f0,
        "power_db": pdb,
        "voiced": voiced,
        "frame_samples": hop * sr / ys,
    }


def _median_smooth(m: np.ndarray, k: int) -> np.ndarray:
    out = np.full(len(m), np.nan)
    h = k // 2
    for i in range(len(m)):
        v = m[max(0, i - h) : i + h + 1]
        v = v[~np.isnan(v)]
        if len(v):
            out[i] = float(np.median(v))
    return out


def segment(track: dict, p: dict) -> list[dict]:
    """Notes from the track: {start_frame, end_frame, onset: run|split, time (frames, float)}."""
    v = track["voiced"]
    fr_ms = p["hop_ms"]
    midi = np.where(v, 69.0 + 12.0 * np.log2(np.where(v, track["f0"], 440.0) / 440.0), np.nan)
    sm = _median_smooth(midi, max(1, int(round(p["smooth_ms"] / fr_ms))))
    gap = int(round(p["min_gap_ms"] / fr_ms))
    min_len = int(round(p["min_note_ms"] / fr_ms))
    split_len = int(round(p["split_ms"] / fr_ms))
    notes: list[dict] = []
    n = len(v)
    i = 0
    unvoiced = gap  # the start of the signal counts as silence
    while i < n:
        if not v[i]:
            unvoiced += 1
            i += 1
            continue
        j = i
        while j < n and v[j]:
            j += 1
        # a voiced run [i, j)
        starts = [(i, float(i), "run" if unvoiced >= gap else "join")]
        ref = None
        k = i
        cur: list[float] = []
        while k < j:
            if not np.isnan(sm[k]):
                if ref is None:
                    cur.append(sm[k])
                    if len(cur) >= split_len:
                        ref = float(np.median(cur))
                elif abs(sm[k] - ref) > p["split_semitones"]:
                    e = k
                    while e < j and not np.isnan(sm[e]) and abs(sm[e] - ref) > p["split_semitones"]:
                        e += 1
                    if e - k >= split_len:
                        new = float(np.median(sm[k:e]))
                        mid = 0.5 * (ref + new)
                        s = np.sign(new - ref)
                        c = k
                        while c > starts[-1][0] + 1 and (sm[c - 1] - mid) * s >= 0:
                            c -= 1
                        a, b = sm[c - 1], sm[c]
                        t = c - 1 + ((mid - a) / (b - a) if b != a else 1.0)
                        starts.append((c, float(t), "split"))
                        ref, cur = new, list(sm[k:e])
                    k = e
                    continue
                else:
                    cur.append(sm[k])
                    ref = float(np.median(cur[-200:]))
            k += 1
        for q, (s0, t, how) in enumerate(starts):
            end = starts[q + 1][0] if q + 1 < len(starts) else j
            seg = midi[s0:end]
            seg = seg[~np.isnan(seg)]
            if how == "join" and notes and len(seg):
                # after a short gap: the same pitch continues the previous note, another one
                # starts a note at the run's start
                if abs(float(np.median(seg)) - notes[-1]["pitch"]) <= p["split_semitones"]:
                    notes[-1]["end"] = end
                    continue
                how = "run"
            if end - s0 >= min_len and len(seg):
                notes.append(
                    {
                        "start": s0,
                        "end": end,
                        "time": t,
                        "onset": how,
                        "pitch": float(np.median(seg)),
                    }
                )
        unvoiced = 0
        i = j
    for nt in notes:
        nt["r"] = float(np.mean(track["r"][nt["start"] : nt["end"]]))
        nt["power_db"] = float(np.max(track["power_db"][nt["start"] : nt["end"]]))
    return notes


@register
class VocalVoicing(EventsBackend):
    key = "vocal_voicing"
    info = BackendInfo(
        name="Voiced notes of the vocal stem (periodicity track, onsets at periodic-power rise)",
        version="0.1.0",
        role="sung notes with pitch and length on the vocal stem, from its voicing",
        license="MIT",
        license_class="permissive",
        measures_time=True,
        notes="Own code (MIT): normalised autocorrelation pitch track, note segmentation, "
        "onset refinement by m2m.backends.events_vocal_lib.periodic_rise.",
    )
    defaults = {
        "on": "auto",  # auto: the vocal stem when separation ran, else the mixture
        "hop_ms": 1.0,
        "window_ms": 25.0,
        "fmin_hz": 70.0,
        "fmax_hz": 1100.0,
        "octave_tol": 0.05,
        "voiced_r": 0.75,
        "floor_db": 40.0,
        "min_gap_ms": 20.0,
        "min_note_ms": 60.0,
        "smooth_ms": 15.0,
        "split_semitones": 1.5,  # RWC-P dev half: 0.8 / 60 ms split vibrato and scoops
        "split_ms": 100.0,
        "refine": True,
        "refine_window_ms": 30.0,  # the rise is searched around the run's first voiced frame
        "unrefined": "drop",  # a run whose rise is not found: drop, or keep at its frame time
        **evb.PERIODIC_DEFAULTS,
    }

    def code_files(self) -> list[Path]:
        return sorted({*super().code_files(), Path(vl.__file__), Path(evb.__file__)})

    def signal(self, inp: StageInputs) -> tuple[str, np.ndarray] | None:
        if self.params["on"] in ("auto", "stems") and "vocals" in inp.stems:
            pcm, _ = read_pcm16(inp.stems["vocals"])
            return "vocals", pcm.astype(np.float64).mean(axis=1) / 32768.0
        if self.params["on"] == "stems" or (self.params["on"] == "auto" and inp.stems):
            return None
        return "mix", inp.audio.mono()

    def notes(self, x: np.ndarray, sr: int) -> tuple[list[dict], dict]:
        p = self.params
        tr = periodicity_track(x, sr, p)
        notes = segment(tr, p)
        fs = tr["frame_samples"]
        xb = vl.band(x, sr, p["band_hz"], p["band_filter"])
        rp = {**p, "peak_before_ms": p["refine_window_ms"], "back_ms": p["back_ms"]}
        for nt in notes:
            raw = float(tr["times"][0] + nt["time"] * fs)
            nt["raw"] = raw
            nt["sample"] = raw
            nt["how"] = nt["onset"]
            if nt["onset"] == "run" and p["refine"]:
                t, _db = vl.periodic_rise(xb, sr, raw, nt["pitch"], rp)
                if t is not None and abs(t - raw) <= p["refine_window_ms"] * sr / 1000.0:
                    nt["sample"], nt["how"] = t, "rise"
            nt["end_sample"] = float(tr["times"][0] + nt["end"] * fs)
        if p["unrefined"] == "drop":
            notes = [nt for nt in notes if nt["how"] != "run"]
        elif p["unrefined"] != "keep":
            raise ValueError(f"unrefined must be keep or drop, not {p['unrefined']!r}")
        return notes, {"frames": len(tr["times"]), "voiced_share": float(np.mean(tr["voiced"]))}

    def detect(self, inp: StageInputs, out_dir: Path) -> list[dict]:
        sig = self.signal(inp)
        if sig is None:
            return []
        stem, x = sig
        sr = inp.audio.sample_rate
        notes, info = self.notes(x, sr)
        loud = max((nt["power_db"] for nt in notes), default=0.0)
        rows = []
        for nt in notes:
            start = int(round(nt["sample"]))
            row = {
                "sample": start,
                "voicing_sample": int(round(nt["raw"])),
                "stem": stem,
                "class": "vocal_note" if stem == "vocals" else "note",
                "pitch_midi": int(round(nt["pitch"])),
                "strength": float(np.clip(10 ** ((nt["power_db"] - loud) / 40.0), 0.0, 1.0)),
                "confidence": float(np.clip(nt["r"], 0.0, 1.0)),
                "timing_confidence": 0.3,
            }
            dur = int(round(nt["end_sample"])) - start
            if dur > 0:
                row["duration_samples"] = dur
            rows.append(row)
        write_json(
            out_dir / "timing.json",
            {
                "backend": self.key,
                "stem": stem,
                **info,
                "notes": [
                    [
                        int(round(nt["raw"])),
                        int(round(nt["sample"])),
                        round(nt["pitch"], 2),
                        nt["how"],
                    ]
                    for nt in notes
                ],
            },
        )
        return rows
