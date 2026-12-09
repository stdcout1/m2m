"""Track SPLIT: Basic Pitch notes on the pitched stems, each note timed finer than its frame.

Basic Pitch 0.4.0 (m2m.backends.events_basic_pitch) decides well that a note exists, its pitch
and its length, but its start is a frame of an 11.6 ms grid (about +-5.8 ms), so
`basic_pitch_stems` fails the Tier A timing gate (docs/tracks/E.md). Every backend here runs the
same runner with the same parameters and keeps exactly the notes of `basic_pitch_stems` (pitch,
strength, confidence, timing_confidence 0.3, the note's end); only `sample` moves, and
`duration_samples` with it so the end stays. Each timing method is its own backend with its own
calibration (`m2m calibrate events.<key> --dataset shared/datasets/calib_tones --cases
tones_bass_120,tones_lead_150`, as `basic_pitch_stems`):

| key | a note's time |
|---|---|
| `bp_subframe` | the peak of Basic Pitch's onset activation at the note's pitch, interpolated between frames (parabola through the start frame and its neighbours, at their exact sample positions) |
| `bp_noteband` | a flux envelope of the stem (n_fft 512, 1 ms hop, as m2m.timing_source) summed over the note's harmonic bins (f0 * k within a quarter tone), its rise point (`rule: rise`; `max`, the envelope's maximum, and `half`, its half-height crossing, are the alternatives) within +-`window_ms` (10) of the reference; the band guard keeps the reference where the band holds little of the stem's power |
| `bp_fluxpair` | the nearest SuperFlux onset of the same stem (`dsp_onsets`' detector) within +-`window_ms` (20) of the reference, else the reference |
| `bp_attack` | on the stems in `attack_stems` (bass), the attack start of the stem's power before bp_fluxpair's time (`attack_starts`: the truth builder's rule of m2m.tier_b_slakh_split, from a quiet point); a note with no quiet point before it gets bp_fluxpair's time plus the stem's median (start - paired time). Other stems: bp_fluxpair's times |

The reference is the time a method searches around and falls back to: `reference: frame`, Basic
Pitch's own frame time, or `subframe`, bp_subframe's time (`bp_noteband`'s default). The
defaults were chosen with scripts/split_timing/notetiming.py on Tier A's and BabySlakh's true
stems (tier_b_slakh_split).

Anchor (`bp_noteband`, `bp_fluxpair`). An envelope feature sits at a distance from the attack
that depends on the sound: SuperFlux notes are 5 to 15 ms late depending on the phrasing
(docs/tracks/E.md), a stem's flux peak +1.4 ms on Tier A's bass and +7.4 ms on its lead
(docs/tracks/S.md). Basic Pitch's own times are close to unbiased per stem (-1.4 to +0.2 ms on
E-GMD's backing) but coarse. With `anchor: median` the envelope times of one stem are moved by
the median, over that stem's refined notes, of (envelope time - Basic Pitch time): the stem
keeps Basic Pitch's average time and gains the envelope's note-to-note precision. This is part
of the detector, measured like the rest of it: the backend's own bias is still measured by the
calibration harness and removed by the pipeline. With fewer than `anchor_min` refined notes a
stem keeps Basic Pitch's times. `anchor: none` returns the envelope times as they are.

Why `bp_attack` times only the bass. The chart's convention is the attack start. On a low note
SuperFlux's onset and Basic Pitch's onset frame can come well after the sound starts, by an
amount that changes with the pitch (on BabySlakh's Track00003 bass, SuperFlux 8 to 11 ms after
the attack start at E3 and 23 to 26 ms at B2, Basic Pitch 1 to 34 ms), which no per-stem
constant removes. A bass line is mostly one note at a time with a quiet point before each
attack, where the stem's power shows the start directly.
In a polyphonic stem (piano, guitar) a new note rises over held ones, its power-based start is
late and scattered, and SuperFlux's log-band flux times it better (measured with
scripts/split_timing/notetiming.py on BabySlakh's true stems: piano F1 at 5 ms 0.85 paired,
0.72 by attack start). The calibration runs on the mixture (stem `mix`), so it measures the
bp_fluxpair path of this backend.

Chords. Basic Pitch starts the notes of one chord in the same frame; split charts and their
metrics treat notes at one time as one onset (m2m.splitmetrics). With `chord: median` the notes
that start in the same frame of one stem share one time, the median of their own times.

Every backend writes timing.json beside its candidates: per stem, each note's Basic Pitch time,
its new time and how it was timed, and the stem's anchor shift (handoff rule 5: raw detector
times stay next to refined ones). Candidates also carry `bp_sample`, Basic Pitch's own time.
"""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from math import gcd
from pathlib import Path

import numpy as np
from scipy.ndimage import maximum_filter1d
from scipy.signal import resample_poly

from m2m.audio import read_pcm16
from m2m.backends import events_basic_pitch as ebp
from m2m.backends import events_dsp
from m2m.jsonio import read_json, write_json
from m2m.stages import BackendInfo, EventsBackend, StageInputs, register

MODEL_SR = ebp.MODEL_SR
CONTEXT_FRAMES = 3
QUARTER_TONE = 2.0 ** (1.0 / 24.0)

BP_DEFAULTS = {
    "on": "auto",  # auto | stems | mix (as basic_pitch_stems)
    "stems": ["bass", "other", "vocals", "guitar", "piano"],
    "onset_threshold": 0.5,
    "frame_threshold": 0.3,
    "min_note_ms": 58.0,
    "melodia_trick": True,
    "chord": "median",  # none | median: notes starting in one frame of a stem share a time
}


# ------------------------------------------------------------------------------------ #
# Basic Pitch, with the onset activations around each note
# ------------------------------------------------------------------------------------ #


@dataclass
class Note:
    stem: str
    start: float  # Basic Pitch's start, canonical samples
    end: float
    pitch: int
    amp: float
    onset: float  # onset activation at the start frame (the confidence)
    ctx: dict | None = None  # runner context, `samples` in canonical samples


def stem_signals(inp: StageInputs, params: dict) -> dict[str, np.ndarray]:
    """The signals basic_pitch_stems reads: the pitched stems when separation ran, else the
    mixture (its `on` rule), as float64 mono at the canonical rate."""
    signals: dict[str, np.ndarray] = {}
    stems = {k: v for k, v in sorted(inp.stems.items()) if k in params["stems"]}
    if params["on"] == "stems" or (params["on"] == "auto" and inp.stems):
        for name, path in stems.items():
            pcm, _ = read_pcm16(path)
            signals[name] = pcm.astype(np.float64).mean(axis=1) / 32768.0
    elif params["on"] in ("auto", "mix"):
        signals["mix"] = inp.audio.mono()
    return signals


def run_basic_pitch(
    signals: dict[str, np.ndarray], sr: int, params: dict, out_dir: Path, context_frames: int
) -> dict:
    """The Basic Pitch runner on `signals` (canonical rate), as basic_pitch_stems runs it, with
    `context_frames` of onset activations per note (0: none). Returns the runner's output."""
    py = ebp.env_python()
    if not py.exists():
        raise FileNotFoundError(f"{py} missing: create shared/envs/basic_pitch")
    g = gcd(MODEL_SR, sr)
    job = {
        "inputs": {},
        **{k: params[k] for k in ("onset_threshold", "frame_threshold", "min_note_ms")},
        "melodia_trick": params["melodia_trick"],
    }
    if context_frames:
        job["context_frames"] = int(context_frames)
    tmp = []
    for name, x in signals.items():
        y = resample_poly(x, MODEL_SR // g, sr // g).astype(np.float32)
        f = out_dir / f"input_{name}.npy"
        np.save(f, y)
        tmp.append(f)
        job["inputs"][name] = str(f)
    write_json(out_dir / "job.json", job)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTHON", "VIRTUAL_ENV"))}
    env["OMP_NUM_THREADS"] = "6"
    try:
        subprocess.run(
            [
                str(py),
                "-I",
                str(ebp.RUNNER),
                str(out_dir / "job.json"),
                str(out_dir / "notes.json"),
            ],
            check=True,
            capture_output=True,
            text=True,
            env=env,
        )
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"Basic Pitch runner failed: {e.stderr[-2000:]}") from None
    finally:
        for f in tmp:
            f.unlink(missing_ok=True)
    return read_json(out_dir / "notes.json")


def parse_notes(result: dict, sr: int) -> dict[str, list[Note]]:
    scale = sr / MODEL_SR
    out: dict[str, list[Note]] = {}
    for name, rows in sorted(result["notes"].items()):
        ctxs = result.get("context", {}).get(name) or [None] * len(rows)
        notes = []
        for (s, e, pitch, amp, onset), ctx in zip(rows, ctxs, strict=True):
            if ctx is not None:
                ctx = {**ctx, "samples": [v * scale for v in ctx["samples"]]}
            notes.append(Note(name, s * scale, e * scale, int(pitch), amp, onset, ctx))
        out[name] = notes
    return out


# ------------------------------------------------------------------------------------ #
# Timing methods: each returns (time in canonical samples or None, how) per note
# ------------------------------------------------------------------------------------ #


def vertex(t: np.ndarray, y: np.ndarray) -> float | None:
    """The maximum of the parabola through three points (t need not be evenly spaced), or None
    when the middle point is not a strict maximum of a concave fit."""
    (a, b, c), (fa, fb, fc) = t, y
    if not (fb >= fa and fb >= fc and (fb > fa or fb > fc)):
        return None
    num = (b - a) ** 2 * (fb - fc) - (b - c) ** 2 * (fb - fa)
    den = (b - a) * (fb - fc) - (b - c) * (fb - fa)
    if den <= 0:  # with a < b < c, den > 0 exactly when the fit is concave
        return None
    x = b - 0.5 * num / den
    return float(min(max(x, 0.5 * (a + b)), 0.5 * (b + c)))


def subframe_time(note: Note, matrix: str = "inferred", rule: str = "parabolic") -> float | None:
    """Sub-frame start from the activation around the start frame at the note's pitch bin."""
    ctx = note.ctx
    if ctx is None:
        return None
    k = (len(ctx["samples"]) - 1) // 2
    t = np.asarray(ctx["samples"], dtype=np.float64)
    y = np.asarray(ctx[matrix], dtype=np.float64)[:, 1]
    if rule == "parabolic":
        return vertex(t[k - 1 : k + 2], y[k - 1 : k + 2])
    if rule == "centroid":
        w = y[k - 1 : k + 2]
        if w.sum() <= 0 or not (w[1] >= w[0] and w[1] >= w[2]):
            return None
        x = float((t[k - 1 : k + 2] * w).sum() / w.sum())
        return float(min(max(x, 0.5 * (t[k - 1] + t[k])), 0.5 * (t[k] + t[k + 1])))
    raise ValueError(f"unknown sub-frame rule {rule!r}")


def harmonic_bins(pitch: int, n_fft: int, sr: int, harmonics: int, fmax: float) -> np.ndarray:
    """FFT bins within a quarter tone of f0 * k, k = 1..harmonics, below fmax (the nearest bin
    always counts; bin 0 never)."""
    f0 = 440.0 * 2.0 ** ((pitch - 69) / 12.0)
    bins: set[int] = set()
    for k in range(1, harmonics + 1):
        f = f0 * k
        if f > fmax:
            break
        lo = int(np.floor(f / QUARTER_TONE * n_fft / sr + 0.5))
        hi = int(np.floor(f * QUARTER_TONE * n_fft / sr + 0.5))
        bins.update(range(lo, hi + 1))
    bins.discard(0)
    return np.array(sorted(b for b in bins if b <= n_fft // 2), dtype=np.int64)


class LocalSpectra:
    """Log-magnitude STFT frames of one signal, computed on demand: frame i is centred on
    sample i * hop with a periodic Hann window, exactly as m2m.dsp.stft_mag (and so the flux
    of m2m.timing_source: log1p(100 * |X|), a maximum filter of 3 bins over frequency on the
    previous frame)."""

    def __init__(self, x: np.ndarray, sr: int, n_fft: int = 512, hop_ms: float = 1.0):
        self.sr, self.n_fft = sr, int(n_fft)
        self.hop = max(1, round(sr * hop_ms / 1000.0))
        self.pad = self.n_fft // 2
        self.xp = np.pad(np.asarray(x, dtype=np.float64), (self.pad, self.pad + self.n_fft))
        self.n_frames = 1 + len(x) // self.hop
        self.window = np.hanning(self.n_fft + 1)[:-1]

    def mag(self, i0: int, i1: int) -> np.ndarray:
        """|STFT| of frames i0..i1 inclusive (clipped to the signal), shape (frames, bins)."""
        idx = np.arange(max(0, i0), min(self.n_frames - 1, i1) + 1)
        starts = idx * self.hop
        frames = self.xp[starts[:, None] + np.arange(self.n_fft)[None, :]] * self.window
        return np.abs(np.fft.rfft(frames, axis=1))


def band_flux(mag: np.ndarray, bins: np.ndarray) -> np.ndarray:
    """Flux of consecutive frames of `mag` over `bins`; entry j compares frame j+1 with j."""
    s = np.log1p(100.0 * mag)
    ref = maximum_filter1d(s, size=3, axis=1)
    diff = s[1:, bins] - ref[:-1, bins]
    return np.maximum(diff, 0.0).sum(axis=1)


def rise_point(v: np.ndarray, p: int, lo: int, rule: str) -> float:
    """Where the lobe that peaks at frame p rises, in fractional frames: `rise` the steepest
    rise (lattice `rise`), `half` the crossing of half the lobe's height above its trough."""
    start = p
    while start > lo and v[start - 1] < v[start]:
        start -= 1
    if p - start < 1:
        return float(p)
    if rule == "rise":
        slope = np.diff(v[start : p + 1])
        k = int(np.argmax(slope))
        frac = float(k)
        if 0 < k < len(slope) - 1:
            a, b, c = slope[k - 1], slope[k], slope[k + 1]
            den = a - 2 * b + c
            if den < 0:
                frac = k + 0.5 * (a - c) / den
        return start + frac + 0.5
    if rule == "half":
        thr = v[start] + 0.5 * (v[p] - v[start])
        j = start + int(np.argmax(v[start : p + 1] >= thr))
        if j == start:
            return float(j)
        return j - 1 + (thr - v[j - 1]) / (v[j] - v[j - 1])
    raise ValueError(f"unknown rise rule {rule!r}")


def noteband_times(
    x: np.ndarray, sr: int, notes: list[Note], centres: list[float], p: dict
) -> list[tuple]:
    """(time or None, how, band_rel_db) per note: the band-flux feature within +-window_ms of
    the note's centre (module docstring); None when guarded or when the window holds no peak."""
    spec = LocalSpectra(x, sr, p["n_fft"], p["hop_ms"])
    hop = spec.hop
    radius = p["window_ms"] * sr / 1000.0
    fmax = min(float(p["fmax_hz"]), 0.5 * sr)
    out = []
    for n, c in zip(notes, centres, strict=True):
        bins = harmonic_bins(n.pitch, spec.n_fft, sr, int(p["harmonics"]), fmax)
        lo = int(np.floor((c - radius) / hop))
        hi = int(np.ceil((c + radius) / hop))
        if len(bins) == 0 or lo < 1 or hi >= spec.n_frames - 1:
            out.append((None, "edge", None))
            continue
        mag = spec.mag(lo - 1, hi)  # frames lo-1..hi: flux for frames lo..hi
        power = mag[1:] ** 2
        band = float(power[:, bins].sum())
        total = float(power.sum())
        rel_db = 10.0 * np.log10(band / total) if band > 0 and total > 0 else -200.0
        floor = p["band_floor_db"]
        if floor is not None and rel_db < floor:
            out.append((None, "guard", rel_db))
            continue
        v = band_flux(mag, bins)  # v[j] is frame lo + j
        k = int(np.argmax(v))
        if v[k] <= 0 or k == 0 or k == len(v) - 1:
            out.append((None, "nopeak", rel_db))
            continue
        if p["rule"] == "max":
            a, b, c = v[k - 1], v[k], v[k + 1]
            den = a - 2 * b + c
            frame = k + (0.5 * (a - c) / den if den < 0 else 0.0)
        else:
            frame = rise_point(v, k, 0, p["rule"])
        out.append(((lo + frame) * hop, p["rule"], rel_db))
    return out


def superflux_onsets(x: np.ndarray, sr: int, stem: str) -> tuple[np.ndarray, np.ndarray]:
    """dsp_onsets' SuperFlux onsets of one pitched stem (its default parameters): detector
    times in canonical samples, and each onset's strength."""
    det = events_dsp.DspOnsets()
    rows = sorted(det._onsets(stem, "note", x, sr, durations=False), key=lambda r: r["sample"])
    return (
        np.array([r["sample"] for r in rows], dtype=np.float64),
        np.array([r["strength"] for r in rows], dtype=np.float64),
    )


def fluxpair_times(
    onsets: np.ndarray, strengths: np.ndarray, centres: list[float], sr: int, p: dict
) -> list[tuple]:
    """(onset time or None, how) per note: among the onsets within +-window_ms of the note's
    centre, the nearest (`pick: nearest`) or the strongest (`pick: strongest`)."""
    out = []
    radius = p["window_ms"] * sr / 1000.0
    for c in centres:
        near = np.flatnonzero(np.abs(onsets - c) <= radius)
        if len(near) == 0:
            out.append((None, "unpaired"))
            continue
        if p["pick"] == "nearest":
            j = near[int(np.argmin(np.abs(onsets[near] - c)))]
        elif p["pick"] == "strongest":
            j = near[int(np.argmax(strengths[near]))]
        else:
            raise ValueError("pick must be 'nearest' or 'strongest'")
        out.append((float(onsets[j]), "pair"))
    return out


def anchor_shift(times: list[float | None], centres: list[float], p: dict) -> float | None:
    """The stem's anchor shift (median of method time - reference time), None with fewer than
    anchor_min timed notes."""
    d = [t - c for t, c in zip(times, centres, strict=True) if t is not None]
    if len(d) < int(p["anchor_min"]):
        return None
    return float(np.median(d))


def attack_starts(x: np.ndarray, sr: int, centres: list[float], p: dict) -> list[float | None]:
    """Each note's attack start near its centre (canonical samples), or None.

    The stem's power is its trailing mean square over `rms_ms`. The note's peak is the largest
    power within [-peak_before_ms, +peak_after_ms] of the centre; its quiet point the quietest
    `quiet_ms` stretch between `back_ms` before the centre and the peak. If the peak is
    `min_rise_db` over that quiet level, the start is the first sample after the quiet stretch
    whose power reaches max(peak_fraction * peak, quiet level + quiet_gain_db): the rule of the
    truth builder (m2m.tier_b_slakh_split.attack_start_offsets: 1 ms power, 10 % of the peak
    amplitude, 10 dB over the pre-level), searched from a quiet point instead of a known
    note-on. A note that rises from another note's sound (legato, a chord over a held note) has
    no quiet point and gets None."""
    ms = sr / 1000.0
    w = max(1, round(p["rms_ms"] * ms))
    qw = max(1, round(p["quiet_ms"] * ms))
    gain = 10.0 ** (p["quiet_gain_db"] / 10.0)
    out: list[float | None] = []
    for c in centres:
        lo = int(round(c - p["back_ms"] * ms))
        a = int(round(c - p["peak_before_ms"] * ms))
        b = int(round(c + p["peak_after_ms"] * ms))
        if lo - w + 1 < 0 or b > len(x) or not lo <= a < b:
            out.append(None)
            continue
        cs = np.concatenate([[0.0], np.cumsum(np.square(x[lo - w + 1 : b], dtype=np.float64))])
        power = (cs[w:] - cs[:-w]) / w  # power[i]: trailing power at sample lo + i
        k = (a - lo) + int(np.argmax(power[a - lo :]))
        peak = float(power[k])
        if peak <= 0.0 or k + 1 < qw + 1:
            out.append(None)
            continue
        cq = np.concatenate([[0.0], np.cumsum(power[: k + 1])])
        avg = (cq[qw:] - cq[:-qw]) / qw  # avg[i]: mean power over [i, i + qw)
        i = int(np.argmin(avg))
        quiet = max(float(avg[i]), 1e-20)
        if 10.0 * np.log10(peak / quiet) < p["min_rise_db"]:
            out.append(None)
            continue
        thr = max(p["peak_fraction"] * peak, gain * quiet)
        hit = np.flatnonzero(power[i + qw : k + 1] >= thr)
        out.append(float(lo + i + qw + int(hit[0])) if len(hit) else None)
    return out


def chord_times(notes: list[Note], times: list[float]) -> list[float]:
    """Notes that Basic Pitch starts in the same frame share one time: the median of theirs."""
    groups: dict[float, list[int]] = {}
    for i, n in enumerate(notes):
        groups.setdefault(n.start, []).append(i)
    out = list(times)
    for idx in groups.values():
        if len(idx) > 1:
            m = float(np.median([times[i] for i in idx]))
            for i in idx:
                out[i] = m
    return out


# ------------------------------------------------------------------------------------ #
# Backends
# ------------------------------------------------------------------------------------ #


class _RetimedBasicPitch(EventsBackend):
    """Basic Pitch's notes with `retime` deciding each note's time (not registered).

    `reference` is each note's own Basic Pitch time, around which a method searches and to
    which it falls back: `frame` (the runner's frame time) or `subframe` (bp_subframe's time;
    the frame time where the activation has no peak to interpolate)."""

    def code_files(self) -> list[Path]:
        return sorted({*super().code_files(), ebp.RUNNER, Path(ebp.__file__)})

    def retime(
        self, stem: str, x: np.ndarray, sr: int, notes: list[Note], ref: list[float]
    ) -> tuple[list, dict]:
        """([(time or None, how)] per note, stem diagnostics); None keeps the reference time."""
        raise NotImplementedError

    def references(self, notes: list[Note]) -> list[float]:
        reference = self.params.get("reference", "frame")
        if reference == "frame":
            return [n.start for n in notes]
        if reference == "subframe":
            out = []
            for n in notes:
                t = subframe_time(n, "inferred", "parabolic")
                out.append(n.start if t is None else t)
            return out
        raise ValueError("reference must be 'frame' or 'subframe'")

    def note_times(
        self, stem: str, x: np.ndarray, sr: int, notes: list[Note]
    ) -> tuple[list[float], list[str], dict]:
        """Each note's time (canonical samples), how it was timed, and stem diagnostics."""
        if not notes:
            return [], [], {}
        ref = self.references(notes)
        timed, info = self.retime(stem, x, sr, notes, ref)
        times = [r if t is None else t for (t, _h), r in zip(timed, ref, strict=True)]
        chord = self.params["chord"]
        if chord == "median":
            times = chord_times(notes, times)
        elif chord != "none":
            raise ValueError("chord must be 'none' or 'median'")
        return times, [h for _t, h in timed], info

    def detect(self, inp: StageInputs, out_dir: Path) -> list[dict]:
        p = self.params
        sr = inp.audio.sample_rate
        signals = stem_signals(inp, p)
        if not signals:
            return []
        result = run_basic_pitch(signals, sr, p, out_dir, CONTEXT_FRAMES)
        rows, diag = [], {}
        for name, notes in parse_notes(result, sr).items():
            cls = "vocal_note" if name == "vocals" else ebp.PITCHED.get(name, "note")
            times, how, info = self.note_times(name, signals[name], sr, notes)
            diag[name] = {
                **info,
                "counts": {h: how.count(h) for h in sorted(set(how))},
                "notes": [
                    [int(round(n.start)), int(round(t)), n.pitch, h]
                    for n, t, h in zip(notes, times, how, strict=True)
                ],
            }
            for n, t in zip(notes, times, strict=True):
                start = int(round(t))
                row = {
                    "sample": start,
                    "bp_sample": int(round(n.start)),
                    "stem": name,
                    "class": cls,
                    "pitch_midi": int(n.pitch),
                    "strength": float(np.clip(n.amp, 0.0, 1.0)),
                    "confidence": float(np.clip(n.onset, 0.0, 1.0)),
                    "timing_confidence": 0.3,
                }
                dur = int(round(n.end)) - start
                if dur > 0:
                    row["duration_samples"] = dur
                rows.append(row)
        write_json(out_dir / "timing.json", {"backend": self.key, "stems": diag})
        (out_dir / "notes.json").unlink(missing_ok=True)  # large (context); timing.json keeps times
        return rows


def _info(name: str, role: str, notes: str) -> BackendInfo:
    return BackendInfo(
        name=name,
        version="0.1.0",
        role=role,
        license="Apache-2.0",
        license_class="permissive",
        environment="shared/envs/basic_pitch",
        measures_time=True,
        notes=notes,
    )


def _anchored(times, how, ref, p, info) -> tuple[list, dict]:
    """Method times moved by the stem's anchor shift (module docstring), or as they are."""
    if p["anchor"] == "none":
        return list(zip(times, how, strict=True)), info
    if p["anchor"] != "median":
        raise ValueError("anchor must be 'median' or 'none'")
    shift = anchor_shift(times, ref, p)
    if shift is None:
        return [(None, "noanchor")] * len(times), {**info, "anchor_samples": None}
    out = [(None if t is None else t - shift, h) for t, h in zip(times, how, strict=True)]
    return out, {**info, "anchor_samples": round(shift, 2)}


@register
class BpSubframe(_RetimedBasicPitch):
    key = "bp_subframe"
    info = _info(
        "Basic Pitch 0.4.0 notes, sub-frame onset from the onset activation",
        "pitched notes with durations, per stem; start interpolated between model frames",
        "Model nmp.onnx bundled with basic-pitch 0.4.0 (Apache-2.0); interpolation: own code (MIT).",
    )
    defaults = {**BP_DEFAULTS, "matrix": "inferred", "rule": "parabolic"}

    def retime(self, stem, x, sr, notes, ref):
        p = self.params
        out = []
        for n in notes:
            t = subframe_time(n, p["matrix"], p["rule"])
            out.append((t, "subframe") if t is not None else (None, "frame"))
        return out, {}


@register
class BpNoteband(_RetimedBasicPitch):
    key = "bp_noteband"
    info = _info(
        "Basic Pitch 0.4.0 notes, timed on the stem's flux in the note's harmonic bands",
        "pitched notes with durations, per stem; start from a band-limited onset envelope",
        "Model nmp.onnx bundled with basic-pitch 0.4.0 (Apache-2.0); band envelope: own code (MIT).",
    )
    defaults = {
        **BP_DEFAULTS,
        "reference": "subframe",  # frame | subframe
        "n_fft": 512,
        "hop_ms": 1.0,
        "harmonics": 8,
        "fmax_hz": 8000.0,
        "window_ms": 10.0,
        "rule": "rise",  # max | rise | half
        "band_floor_db": -20.0,  # None: no guard
        "anchor": "median",  # median | none
        "anchor_min": 8,
    }

    def retime(self, stem, x, sr, notes, ref):
        p = self.params
        res = noteband_times(x, sr, notes, ref, p)
        times = [t for t, _h, _db in res]
        info = {"band_rel_db": [None if db is None else round(db, 2) for _t, _h, db in res]}
        return _anchored(times, [h for _t, h, _db in res], ref, p, info)


@register
class BpFluxpair(_RetimedBasicPitch):
    key = "bp_fluxpair"
    info = _info(
        "Basic Pitch 0.4.0 notes, timed by the nearest SuperFlux onset of the stem",
        "pitched notes with durations, per stem; start from a paired SuperFlux onset",
        "Model nmp.onnx bundled with basic-pitch 0.4.0 (Apache-2.0); SuperFlux: dsp_onsets (MIT).",
    )
    defaults = {
        **BP_DEFAULTS,
        "reference": "frame",  # frame | subframe
        "window_ms": 20.0,
        "pick": "nearest",  # nearest | strongest
        "anchor": "median",  # median | none
        "anchor_min": 8,
    }

    def code_files(self) -> list[Path]:
        return sorted({*super().code_files(), Path(events_dsp.__file__)})

    def retime(self, stem, x, sr, notes, ref):
        p = self.params
        onsets, strengths = superflux_onsets(x, sr, stem)
        info = {"n_onsets": int(len(onsets))}
        if p["anchor"] == "none":
            return fluxpair_times(onsets, strengths, ref, sr, p), info
        if p["anchor"] != "median":
            raise ValueError("anchor must be 'median' or 'none'")
        # The stem's shift from pairs within twice the window around the reference times;
        # then pair again around reference + shift, and move the onsets back by the shift.
        wide = fluxpair_times(onsets, strengths, ref, sr, {**p, "window_ms": 2 * p["window_ms"]})
        shift = anchor_shift([t for t, _h in wide], ref, p)
        if shift is None:
            return [(None, "noanchor")] * len(notes), {**info, "anchor_samples": None}
        res = fluxpair_times(onsets, strengths, [r + shift for r in ref], sr, p)
        out = [(None if t is None else t - shift, h) for t, h in res]
        return out, {**info, "anchor_samples": round(shift, 2)}


@register
class BpAttack(BpFluxpair):
    key = "bp_attack"
    info = _info(
        "Basic Pitch 0.4.0 notes, timed at the attack start of the stem near the paired onset",
        "pitched notes with durations, per stem; start where the stem's power rises",
        "Model nmp.onnx bundled with basic-pitch 0.4.0 (Apache-2.0); SuperFlux: dsp_onsets (MIT); "
        "attack start: own code (MIT).",
    )
    defaults = {
        **BpFluxpair.defaults,
        "attack_stems": ["bass"],  # the other stems keep bp_fluxpair's times
        "rms_ms": 1.0,
        "peak_before_ms": 15.0,
        "peak_after_ms": 40.0,
        "back_ms": 60.0,
        "quiet_ms": 10.0,
        "min_rise_db": 12.0,
        "peak_fraction": 0.01,
        "quiet_gain_db": 10.0,
        "gate_ms": None,  # keep only attacks within gate_ms of (paired time + the stem's shift)
    }

    def retime(self, stem, x, sr, notes, ref):
        p = self.params
        paired, info = super().retime(stem, x, sr, notes, ref)
        if stem not in p["attack_stems"]:
            return paired, info
        base = [r if t is None else t for (t, _h), r in zip(paired, ref, strict=True)]
        starts = attack_starts(x, sr, base, p)
        shift = anchor_shift(starts, base, p)
        if shift is not None and p["gate_ms"] is not None:
            gate = float(p["gate_ms"]) * sr / 1000.0
            starts = [
                None if s is None or abs(s - b - shift) > gate else s
                for s, b in zip(starts, base, strict=True)
            ]
            shift = anchor_shift(starts, base, p)
        if shift is None:  # too few attacks: the paired times as bp_fluxpair gives them
            return paired, {**info, "attack_shift_samples": None}
        out = [
            (s, "attack") if s is not None else (b + shift, h + "+shift")
            for s, b, (_t, h) in zip(starts, base, paired, strict=True)
        ]
        return out, {**info, "attack_shift_samples": round(shift, 2)}
