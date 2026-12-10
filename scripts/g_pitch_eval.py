"""Track G: choose and calibrate the vocal pitch tracker (m2m.vocal_pitch; docs/tracks/G.md,
"Vocals for a microphone").

    python scripts/g_pitch_eval.py synth [--trackers pyin,crepe]
    python scripts/g_pitch_eval.py rwc [--trackers pyin,crepe] [--limit N]
    python scripts/g_pitch_eval.py calibrate [--trackers pyin,crepe]
    python scripts/g_pitch_eval.py gates [--trackers pyin]   # voicing gate and phrase gap
    python scripts/g_pitch_eval.py judge [--trackers pyin]   # a microphone judge on the lines (after gates)
    python scripts/g_pitch_eval.py summary

synth: sung phrases whose F0 is exact by construction (below), clean and with backing bleed
at -15 dB. Per tracker: the lag that best aligns its contour with the true one (its timing
bias; per case, for stability), pitch error after the lag, voicing recall and false alarms,
and the error of voicing onsets and ends against the true note starts and ends.

rwc: RWC-P's 30 excerpts (tier_b_rwc_p_split@0.2.0) on track SPLIT's BS-RoFormer vocal stems
(shared/cache/split/work_rwc_p) against AIST's hand-corrected melody F0 (10 ms frames;
rwc-annotations @0a1a6c3, CC BY-NC 4.0: nothing derived is committed but these statistics).
mir_eval's melody measures (raw pitch and chroma accuracy within 50 cents, voicing recall and
false alarm, overall accuracy), the lag against AIST, voicing onsets against AIST's, and the
cost per audio minute. Contours carry the calibrated bias when one exists.

calibrate: the synth lags of the clean cases -> src/m2m/calibration/pitch.<key>.json (median
over cases; stable when the cases spread by at most 1 ms, as m2m.calibrate's rule).

Exact by construction. The voice is m2m.synth_vocals's source-filter voice (pulse train with
jitter and delayed vibrato, three formants, breath), with two changes so that its F0 is known
at every sample: the instantaneous frequency is recorded as it is synthesised, and the formant
resonators run forward and backward (zero phase), so the vocal tract filter cannot delay the
pitch the way a causal resonator does (about 1 / (pi * bandwidth), 2 to 4 ms here). Zero phase
squares the resonators' response, so a slow gain then brings each note to its intended level
(`_level`, a compressor's job in a produced vocal). Truth is voiced wherever the harmonic
source sounds.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import filtfilt

from m2m import audio as audio_io
from m2m import synth_vocals as sv
from m2m import tier_b_egmd as tb
from m2m import vocal_pitch as vp
from m2m.jsonio import write_json
from m2m.paths import calibration_dir, datasets_dir, shared_dir

SR = 44100
OUT = shared_dir() / "cache" / "track_g" / "pitch_eval"
LAGS_MS = np.arange(-30.0, 30.001, 0.25)
CASES = (  # name, lowest MIDI pitch, phrasing, seed
    ("low_detached", 43, "detached", 11),
    ("low_legato", 45, "legato", 12),
    ("mid_detached", 53, "detached", 13),
    ("mid_legato", 55, "legato", 14),
    ("high_detached", 62, "detached", 15),
    ("high_legato", 64, "legato", 16),
)
CASE_S = 24.0
EDGE_MS = 60.0  # frames this close to a voicing boundary are left out of the lag fit
RWC_WORK = shared_dir() / "cache" / "split" / "work_rwc_p"
RWC_F0 = (
    datasets_dir()
    / "rwc_annotations_raw"
    / "rwc-annotations-0a1a6c31dbe73a7f5d44f7caef8cd0999402a4c2"
    / "01_annotations_preprocessed"
    / "melody"
    / "RWC-P"
)
RWC_ITEMS = datasets_dir() / "tier_b_rwc_p_split"
RWC_EDGE_S = 0.15


# -- synthetic singing with an exact F0 ------------------------------------------------- #


def _formants0(src: np.ndarray, vowel: str) -> np.ndarray:
    out = np.zeros_like(src)
    for f, bw, g in zip(sv.VOWELS[vowel], (80, 100, 150), (1.0, 0.5, 0.25), strict=True):
        r = np.exp(-np.pi * bw / SR)
        a = [1.0, -2 * r * np.cos(2 * np.pi * f / SR), r * r]
        out += g * filtfilt([1 - r], a, src)
    return out


def _voice(f0, amp, vowel, rng, vib_hz, vib_cents):
    n = len(f0)
    t = np.arange(n) / SR
    depth = np.clip((t - 0.15) / 0.2, 0, 1) * (2 ** (vib_cents / 1200) - 1)
    jitter = np.cumsum(rng.normal(0, 1, n)) * 2e-5
    jitter -= np.linspace(jitter[0], jitter[-1], n)
    f = f0 * (1 + depth * np.sin(2 * np.pi * vib_hz * t + rng.uniform(0, 6.3)) + jitter)
    phase = 2 * np.pi * np.cumsum(f) / SR
    src = np.zeros(n)
    for k in range(1, 40):
        mask = k * f < 5000
        if not mask.any():
            break
        src += mask * np.sin(k * phase) / k**1.2
    breath = _formants0(rng.normal(0, 1, n), vowel) * 0.02
    return _level(_formants0(src, vowel) + breath, amp), f


def _level(y: np.ndarray, amp: np.ndarray, win_s: float = 0.05) -> np.ndarray:
    """y with its loudness following `amp` (a slow gain, as a vocal compressor): the zero-phase
    formant filter squares the resonators' response, so without this notes whose harmonics
    miss the formants came out up to 30 dB quieter than their neighbours. The gain changes over
    tens of ms, so the F0 stays exact."""
    w = max(1, int(win_s * SR))
    rms = np.sqrt(np.convolve(y**2, np.ones(w) / w, mode="same"))
    floor = 1e-3 * max(float(np.median(rms)), 1e-12)
    return y / np.maximum(rms, floor) * 0.1 * amp  # unit loudness, then the note's envelope


def synth_case(base: int, phrasing: str, seed: int):
    """(signal, true F0 Hz per sample (0 unvoiced), [(start, end) of each voiced run])."""
    rng = np.random.default_rng(seed)
    n = int(CASE_S * SR)
    x = np.zeros(n)
    f_true = np.zeros(n)
    runs = []
    s = int(0.5 * SR)
    vowels = sorted(sv.VOWELS)
    while s < n - int(2.5 * SR):
        k = int(rng.integers(3, 7)) if phrasing == "legato" else 1
        pitches = list(base + np.cumsum(rng.integers(-3, 4, k)) % 12 + int(rng.integers(0, 5)))
        lens = [int(rng.uniform(0.18, 0.7) * SR) for _ in range(k)]
        total = sum(lens)
        f0 = np.zeros(total)
        amp = np.ones(total)
        pos = 0
        for i, (p, ln) in enumerate(zip(pitches, lens, strict=True)):
            f0[pos : pos + ln] = tb._midi_hz(int(p))
            if i > 0:
                g = min(int(rng.uniform(0.03, 0.12) * SR), ln)
                prev = tb._midi_hz(int(pitches[i - 1]))
                f0[pos : pos + g] = prev * (tb._midi_hz(int(p)) / prev) ** (np.arange(g) / g)
                amp[pos : pos + g] *= 1 - 0.15 * np.sin(np.pi * np.arange(g) / g)
            pos += ln
        a = int(rng.uniform(0.01, 0.06) * SR)
        amp *= sv._attack(total, a, int(0.05 * SR)) * rng.uniform(0.6, 1.0)
        y, f = _voice(
            f0, amp, str(rng.choice(vowels)), rng, rng.uniform(4.5, 6.5), rng.uniform(20, 80)
        )
        if rng.random() < 1 / 3:  # a consonant burst before the vowel
            b = int(0.012 * SR)
            x[s - b : s] += rng.normal(0, 1, b) * np.linspace(0.3, 0.05, b) * np.abs(y).max()
        x[s : s + total] += y
        f_true[s : s + total] = np.where(amp > 0, f, 0.0)
        runs.append((s, s + total))
        s += total + int(rng.uniform(0.25, 0.9) * SR)
    x *= 0.5 / np.abs(x).max()
    return x, f_true, runs


def _bleed(x: np.ndarray, seed: int) -> np.ndarray:
    from fractions import Fraction

    back, _ = tb.backing(Fraction(120), int(CASE_S * 2), len(x), SR, seed=seed, origin=0)
    b = back["bass"] + back["other"]
    g = np.sqrt(np.mean(x**2)) / max(np.sqrt(np.mean(b**2)), 1e-12) * 10 ** (-15 / 20)
    return x + b[: len(x)] * g


# -- measures ------------------------------------------------------------------------- #


def _truth_at(f_true: np.ndarray, pos: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """True MIDI pitch (linear between samples) and voicing at fractional sample positions."""
    idx = np.clip(pos, 0, len(f_true) - 1.001)
    i0 = np.floor(idx).astype(int)
    w = idx - i0
    a, b = f_true[i0], f_true[i0 + 1]
    voiced = (a > 0) & (b > 0) & (pos >= 0) & (pos < len(f_true) - 1)
    m = np.full(len(pos), np.nan)
    m[voiced] = vp.hz_to_midi(a[voiced] * (1 - w[voiced]) + b[voiced] * w[voiced])
    return m, voiced


def _interior(voiced: np.ndarray, k: int) -> np.ndarray:
    """Voiced frames at least k frames from a voicing boundary."""
    out = voiced.copy()
    for s in range(1, k + 1):
        out[s:] &= voiced[:-s]
        out[:-s] &= voiced[s:]
    return out


def best_lag(est_m, est_v, frame_pos, truth_fn, edge_frames: int) -> tuple[float, float]:
    """(lag ms, rms cents at it): the shift d minimising the clipped squared pitch error of
    est(t) against truth(t - d) over interior frames voiced in both."""
    use = _interior(est_v, edge_frames)
    best = (0.0, np.inf)
    for d in LAGS_MS:
        tm, tv = truth_fn(frame_pos - d * SR / 1000)
        ok = use & tv
        if ok.sum() < 20:
            continue
        e = np.clip((est_m[ok] - tm[ok]) * 100, -100, 100)
        cost = float(np.mean(e**2))
        if cost < best[1]:
            best = (float(d), cost)
    return best[0], float(np.sqrt(best[1]))


def melody_scores(est_m, est_v, ref_m, ref_v) -> dict:
    cents = (est_m - ref_m) * 100
    both = est_v & ref_v
    within = np.zeros(len(ref_v), dtype=bool)
    within[both] = np.abs(cents[both]) <= 50
    chroma = np.zeros(len(ref_v), dtype=bool)
    fold = (cents + 600) % 1200 - 600
    chroma[both] = np.abs(fold[both]) <= 50
    nv, nu = int(ref_v.sum()), int((~ref_v).sum())
    return {
        "frames_voiced": nv,
        "frames_unvoiced": nu,
        "rpa": float(within.sum() / nv) if nv else None,
        "rca": float(chroma.sum() / nv) if nv else None,
        "voicing_recall": float(both.sum() / nv) if nv else None,
        "voicing_false_alarm": float((est_v & ~ref_v).sum() / nu) if nu else None,
        "overall_accuracy": float((within.sum() + (~est_v & ~ref_v).sum()) / len(ref_v)),
        "cents_median_abs": float(np.median(np.abs(cents[both]))) if both.any() else None,
        "cents_p95_abs_within_semitone": float(
            np.percentile(np.abs(cents[both][np.abs(cents[both]) < 100]), 95)
        )
        if (both & (np.abs(np.nan_to_num(cents)) < 100)).any()
        else None,
        "octave_errors": float(
            (np.abs(np.abs(cents[both]) - 1200) < 100).sum() / max(1, both.sum())
        ),
    }


def _runs(v: np.ndarray) -> list[tuple[int, int]]:
    out, i = [], 0
    while i < len(v):
        if v[i]:
            j = i
            while j < len(v) and v[j]:
                j += 1
            out.append((i, j))
            i = j
        else:
            i += 1
    return out


def boundary_errors(est_starts_ms, est_ends_ms, true_runs_ms, window_ms=150.0) -> dict:
    """Signed (est - true) ms of voicing onsets and ends, nearest est within the window."""
    on, off = [], []
    es, ee = np.array(est_starts_ms), np.array(est_ends_ms)
    for a, z in true_runs_ms:
        if len(es):
            k = int(np.argmin(np.abs(es - a)))
            if abs(es[k] - a) <= window_ms:
                on.append(float(es[k] - a))
            k = int(np.argmin(np.abs(ee - z)))
            if abs(ee[k] - z) <= window_ms:
                off.append(float(ee[k] - z))
    return {
        "n_true": len(true_runs_ms),
        "onsets_found": len(on),
        "onset_median_ms": float(np.median(on)) if on else None,
        "onset_p95_abs_ms": float(np.percentile(np.abs(on), 95)) if on else None,
        "onset_within_ms": {
            str(t): float(np.mean(np.abs(on) <= t)) if on else None for t in (5, 10, 20, 50)
        },
        "ends_found": len(off),
        "end_median_ms": float(np.median(off)) if off else None,
        "end_p95_abs_ms": float(np.percentile(np.abs(off), 95)) if off else None,
    }


# -- synth ---------------------------------------------------------------------------- #


def run_synth(trackers: list[str]) -> dict:
    out = {"cases": {}, "trackers": {}}
    for tracker in trackers:
        rows = {}
        for name, base, phrasing, seed in CASES:
            x, f_true, runs = synth_case(base, phrasing, seed)
            for variant, sig in (("clean", x), ("bleed", _bleed(x, seed + 500))):
                t0 = time.perf_counter()
                c = vp.track(sig, SR, tracker, bias_ms=0.0)
                secs = time.perf_counter() - t0
                pos = c.samples.astype(np.float64)
                est_m = np.where(c.voiced, c.midi, np.nan)

                def truth_fn(p, f_true=f_true):
                    return _truth_at(f_true, p)

                edge = max(1, round(EDGE_MS * SR / 1000 / c.hop))
                lag, rms = best_lag(est_m, c.voiced, pos, truth_fn, edge)
                ref_m, ref_v = truth_fn(pos - lag * SR / 1000)
                frame_ms = c.hop * 1000 / SR
                est_runs = _runs(c.voiced)
                bnd = boundary_errors(
                    [(c.first + c.hop * a) * 1000 / SR - frame_ms / 2 - lag for a, _ in est_runs],
                    [
                        (c.first + c.hop * (z - 1)) * 1000 / SR + frame_ms / 2 - lag
                        for _, z in est_runs
                    ],
                    [(a * 1000 / SR, z * 1000 / SR) for a, z in runs],
                )
                rows[f"{name}/{variant}"] = {
                    "lag_ms": lag,
                    "rms_cents_at_lag": rms,
                    **melody_scores(est_m, c.voiced, ref_m, ref_v),
                    "boundaries": bnd,
                    "hop_ms": frame_ms,
                    "seconds": secs,
                    "audio_seconds": len(sig) / SR,
                }
                r = rows[f"{name}/{variant}"]
                print(
                    f"{tracker:6} {name:14} {variant:6} lag {lag:+6.2f} ms  rms {rms:5.1f} c  "
                    f"rpa {r['rpa']:.3f}  vr {r['voicing_recall']:.3f}  vfa {r['voicing_false_alarm']:.3f}  "
                    f"onset {bnd['onset_median_ms']:+.1f} ms  end {bnd['end_median_ms']:+.1f} ms",
                    flush=True,
                )
        out["trackers"][tracker] = rows
    for name, base, phrasing, seed in CASES:
        out["cases"][name] = {
            "lowest_midi": base,
            "phrasing": phrasing,
            "seed": seed,
            "seconds": CASE_S,
        }
    OUT.mkdir(parents=True, exist_ok=True)
    write_json(OUT / "synth.json", out)
    return out


def calibrate(trackers: list[str]) -> None:
    res = json.loads((OUT / "synth.json").read_text())
    for tracker in trackers:
        rows = res["trackers"][tracker]
        per_case = {k.split("/")[0]: v["lag_ms"] for k, v in rows.items() if k.endswith("/clean")}
        lags = list(per_case.values())
        bias = float(np.median(lags))
        spread = max(lags) - min(lags)
        info = vp.TRACKERS[tracker]
        rec = {
            "model_id": vp.model_id(tracker),
            "version": info.version,
            "bias_ms": round(bias, 4),
            "bias_samples_at_44100": round(bias * 44.1),
            "n": len(lags),
            "spread_between_cases_ms": round(spread, 4),
            "stable": spread <= 1.0,
            "method": "lag minimising the clipped squared pitch error of the contour against "
            "synthetic singing with an exact F0 (scripts/g_pitch_eval.py, clean cases; frames "
            "within 60 ms of a voicing boundary left out); the median over cases",
            "per_case": {k: {"lag_ms": v} for k, v in per_case.items()},
            "params": vp.PARAMS[tracker],
            "gate": vp.GATE,
        }
        path = calibration_dir() / f"{vp.model_id(tracker)}.json"
        write_json(path, rec)
        print(f"{rec['model_id']}: bias {bias:+.3f} ms, spread {spread:.3f} ms -> {path}")


# -- RWC-P ---------------------------------------------------------------------------- #


def _rwc_items() -> list[tuple[str, Path, dict]]:
    items = []
    for d in sorted(RWC_WORK.iterdir()):
        run = json.loads((d / "run.json").read_text())
        song = Path(run["source"]).parent.name
        stem = d / "10_stems" / "bs_roformer_sw" / "vocals.flac"
        case = json.loads((RWC_ITEMS / song / "case.json").read_text())
        if stem.exists():
            items.append((song, stem, case))
    return sorted(items)


def _aist(song: str, start_sample: int, n: int):
    """AIST frame times (excerpt seconds), MIDI (NaN unvoiced), voiced, inside the excerpt."""
    rows = np.loadtxt(RWC_F0 / f"{song}.csv", delimiter=";", skiprows=1)
    t = rows[:, 0] - start_sample / SR
    keep = (t >= RWC_EDGE_S) & (t <= n / SR - RWC_EDGE_S)
    f = rows[keep, 1]
    return t[keep], vp.hz_to_midi(f), f > 0


def _contour_at(c: vp.Contour, t_s: np.ndarray, shift_ms: float = 0.0):
    """The contour at times t (nearest frame), optionally read shift_ms later."""
    pos = (t_s * SR + shift_ms * SR / 1000 - c.first) / c.hop
    i = np.clip(np.round(pos).astype(int), 0, len(c.f0_hz) - 1)
    v = c.voiced[i] & (pos > -0.5) & (pos < len(c.f0_hz) - 0.5)
    m = np.where(v, c.midi[i], np.nan)
    return m, v


def _onsets(t: np.ndarray, v: np.ndarray, step: float) -> list[float]:
    """Midpoints between an unvoiced and the next voiced frame (ms), after >= 100 ms unvoiced."""
    out = []
    quiet = int(round(0.1 / step))
    for i in range(quiet, len(v)):
        if v[i] and not v[i - quiet : i].any():
            out.append((t[i] - step / 2) * 1000)
    return out


def run_rwc(trackers: list[str], limit: int | None) -> dict:
    items = _rwc_items()[:limit] if limit else _rwc_items()
    out = {"items": [s for s, _p, _c in items], "trackers": {}}
    for tracker in trackers:
        rows = {}
        for song, stem, case in items:
            pcm, sr = audio_io.read_pcm16(stem)
            assert sr == SR
            start = int(round(case["excerpt"]["start_s_in_song"] * SR))
            t0 = time.perf_counter()
            c = vp.track(pcm, sr, tracker)  # calibrated bias, when there is one
            secs = time.perf_counter() - t0
            t, ref_m, ref_v = _aist(song, start, len(pcm))
            # lag against AIST (1 ms steps): est read later by d matches the reference best
            best = (0.0, np.inf)
            for d in np.arange(-40.0, 40.001, 1.0):
                m, v = _contour_at(c, t, d)
                ok = v & ref_v
                if ok.sum() < 50:
                    continue
                e = np.clip((m[ok] - ref_m[ok]) * 100, -100, 100)
                cost = float(np.mean(e**2))
                if cost < best[1]:
                    best = (float(d), cost)
            est_m, est_v = _contour_at(c, t)
            sc = melody_scores(est_m, est_v, ref_m, ref_v)
            # voicing onsets on both, on AIST's 10 ms grid
            ref_on = _onsets(t, ref_v, 0.01)
            est_on = _onsets(t, est_v, 0.01)
            on = []
            for a in ref_on:
                if est_on:
                    k = int(np.argmin(np.abs(np.array(est_on) - a)))
                    if abs(est_on[k] - a) <= 100:
                        on.append(est_on[k] - a)
            rows[song] = {
                **sc,
                "lag_vs_aist_ms": best[0],
                "onsets_aist": len(ref_on),
                "onsets_matched": len(on),
                "onset_median_ms": float(np.median(on)) if on else None,
                "onset_within_ms": {
                    str(x): float(np.mean(np.abs(on) <= x)) if on else None for x in (10, 20, 50)
                },
                "seconds": secs,
                "audio_seconds": len(pcm) / SR,
                "bias_ms": c.bias_ms,
                "bias_status": c.bias_status,
            }
            r = rows[song]
            print(
                f"{tracker:6} {song} rpa {r['rpa']:.3f} rca {r['rca']:.3f} vr {r['voicing_recall']:.3f} "
                f"vfa {r['voicing_false_alarm']:.3f} oa {r['overall_accuracy']:.3f} lag {best[0]:+.0f} ms "
                f"onset {r['onset_median_ms']} ({secs:.1f} s)",
                flush=True,
            )
        out["trackers"][tracker] = rows
        OUT.mkdir(parents=True, exist_ok=True)
        write_json(OUT / f"rwc_{tracker}.json", {"items": out["items"], "rows": rows})
    return out


# Gates swept: the loudness floor under the stem's loudest frame ("g<dB>"), and with a second
# floor under the loudest frame within +-local_s ("g45 l<s>s<dB>").
GATE_FLOORS_DB = (45.0, 35.0, 30.0, 25.0, 20.0, 15.0)
GATE_LOCAL = ((2.0, 25.0), (2.0, 20.0), (2.0, 15.0), (5.0, 25.0), (5.0, 20.0), (5.0, 15.0))


def _gates() -> dict[str, dict]:
    out = {f"g{f:g}": {**vp.GATE, "rms_floor_db": f, "local_s": None} for f in GATE_FLOORS_DB}
    for s, f in GATE_LOCAL:
        out[f"g45 l{s:g}s{f:g}"] = {
            **vp.GATE,
            "rms_floor_db": 45.0,
            "local_s": s,
            "local_floor_db": f,
        }
    return out


PHRASE_GAPS_MS = (150.0, 250.0, 350.0)


def _phrase_starts(
    t_s: np.ndarray, v: np.ndarray, gap_ms: float, min_voiced_ms: float = 150.0
) -> list[float]:
    """Phrase starts (s) by the rule of vocal_pitch.phrases, on any frame grid."""
    step = float(np.median(np.diff(t_s)))
    out, cur, last, vox = [], None, None, 0
    for ti, vi in zip(t_s, v, strict=True):
        if not vi:
            continue
        if cur is None or (ti - last) * 1000 > gap_ms:
            if cur is not None and vox * step * 1000 >= min_voiced_ms:
                out.append(cur)
            cur, vox = ti, 0
        last, vox = ti, vox + 1
    if cur is not None and vox * step * 1000 >= min_voiced_ms:
        out.append(cur)
    return out


def _match(a: list[float], b: list[float], tol_s: float = 0.15) -> float | None:
    """Share of `a` with an element of `b` within tol_s."""
    if not a:
        return None
    bb = np.array(b)
    return float(np.mean([len(bb) > 0 and np.min(np.abs(bb - x)) <= tol_s for x in a]))


def run_gates(trackers: list[str]) -> None:
    """Voicing gate and phrase gap against AIST on RWC-P: the raw tracker output once per song
    (cached under raw/), then every loudness floor and phrase gap offline."""
    raw_dir = OUT / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    gates = _gates()
    res = {"gates": gates, "gaps_ms": list(PHRASE_GAPS_MS), "trackers": {}}
    for tracker in trackers:
        params = vp.PARAMS[tracker]
        bias = vp.load_bias(vp.model_id(tracker), vp.TRACKERS[tracker].version).bias_ms
        rows: dict[str, dict] = {}
        for song, stem, case in _rwc_items():
            cache = raw_dir / f"{song}.{tracker}.npz"
            pcm, sr = audio_io.read_pcm16(stem)
            if not cache.exists():
                x = vp._mono(pcm)
                hop, f0, voiced, conf = vp._raw(tracker, x, sr, params)
                np.savez(
                    cache,
                    hop=hop,
                    f0=f0,
                    voiced=voiced,
                    conf=conf,
                    db=vp._frame_db(x, hop, len(voiced)),
                )
            z = np.load(cache)
            hop, f0, raw_v, db = int(z["hop"]), z["f0"], z["voiced"], z["db"]
            start = int(round(case["excerpt"]["start_s_in_song"] * SR))
            t, ref_m, ref_v = _aist(song, start, len(pcm))
            for name, gate in gates.items():
                v = vp._gate_db(db, hop, raw_v.copy(), sr, gate)
                c = vp.Contour(
                    tracker,
                    sr,
                    hop,
                    -round(bias * sr / 1000),
                    np.where(v, f0, 0.0),
                    v,
                    np.zeros(len(v)),
                    bias,
                    "measured",
                )
                est_m, est_v = _contour_at(c, t)
                sc = melody_scores(est_m, est_v, ref_m, ref_v)
                row = {
                    k: sc[k]
                    for k in ("rpa", "voicing_recall", "voicing_false_alarm", "overall_accuracy")
                }
                inside = (c.samples / sr >= t[0]) & (c.samples / sr <= t[-1])
                for gap in PHRASE_GAPS_MS:
                    ref_p = _phrase_starts(t, ref_v, gap)
                    est_p = _phrase_starts(c.samples[inside] / sr, v[inside], gap)
                    row[f"phrases_{gap:g}"] = {
                        "aist": len(ref_p),
                        "est": len(est_p),
                        "recall": _match(ref_p, est_p),
                        "precision": _match(est_p, ref_p),
                    }
                rows.setdefault(song, {})[name] = row
            print(f"{tracker:6} {song} gates done", flush=True)
        res["trackers"][tracker] = rows
        write_json(OUT / f"gates_{tracker}.json", {**res, "trackers": {tracker: rows}})
        print(f"{tracker}: mean over {len(rows)} songs")
        for name in gates:
            rs = [r[name] for r in rows.values()]
            line = ", ".join(
                f"{k} {np.mean([r[k] for r in rs]):.3f}"
                for k in ("rpa", "voicing_recall", "voicing_false_alarm", "overall_accuracy")
            )
            ph = "; ".join(
                f"gap {g:g}: {np.sum([r[f'phrases_{g:g}']['est'] for r in rs])} vs AIST "
                f"{np.sum([r[f'phrases_{g:g}']['aist'] for r in rs])}, starts R "
                f"{np.nanmean([r[f'phrases_{g:g}']['recall'] or np.nan for r in rs]):.2f} P "
                f"{np.nanmean([r[f'phrases_{g:g}']['precision'] or np.nan for r in rs]):.2f}"
                for g in PHRASE_GAPS_MS
            )
            print(f"  {name:<14} {line}\n      {ph}")


JUDGE_TOLS_CENTS = (50, 75, 100, 150, 200, 250, 300)
JUDGE_SLACKS_MS = (0, 25, 50, 100)


def _fold(cents: np.ndarray) -> np.ndarray:
    """Octave folding as UltraStar's (src/base/UNote.pas): the octave nearest the target."""
    return (cents + 600) % 1200 - 600


def run_judge(trackers: list[str]) -> None:
    """How a microphone judge scores singers against the pitch lines, on RWC-P: per tolerance
    (cents, octave folded) and timing slack (the best sung frame within +-slack of a line
    frame), the share of the lines' voiced frames a singer hits. Singers: `lead`, AIST's F0
    of the lead (a perfect lead singer); `semitone`, the lead a semitone sharp; `monotone`,
    the lead's median pitch held throughout. Lines with the shipped gate (raw/ from `gates`)."""
    res = {"tols_cents": list(JUDGE_TOLS_CENTS), "slacks_ms": list(JUDGE_SLACKS_MS), "trackers": {}}
    for tracker in trackers:
        bias = vp.load_bias(vp.model_id(tracker), vp.TRACKERS[tracker].version).bias_ms
        rows: dict[str, dict] = {}
        for song, stem, case in _rwc_items():
            z = np.load(OUT / "raw" / f"{song}.{tracker}.npz")
            hop, f0, raw_v, db = int(z["hop"]), z["f0"], z["voiced"], z["db"]
            n = sf.info(str(stem)).frames
            start = int(round(case["excerpt"]["start_s_in_song"] * SR))
            t, ref_m, ref_v = _aist(song, start, n)
            v = vp._gate_db(db, hop, raw_v.copy(), SR, vp.GATE)
            first = -round(bias * SR / 1000)
            ts = (first + np.arange(len(v)) * hop) / SR
            keep = v & (ts >= t[0]) & (ts <= t[-1])
            line = vp.hz_to_midi(f0[keep])
            lt = ts[keep]
            singers = {
                "lead": np.where(ref_v, ref_m, np.nan),
                "semitone": np.where(ref_v, ref_m + 1.0, np.nan),
                "monotone": np.where(ref_v, np.nanmedian(np.where(ref_v, ref_m, np.nan)), np.nan),
            }
            row: dict = {"line_frames": int(keep.sum())}
            # the phrase of each judged frame (the shipped phrase rule on the gated contour)
            cont = vp.Contour(
                tracker, SR, hop, first, np.where(v, f0, 0.0), v, np.zeros(len(v)), bias, "measured"
            )
            pid = np.full(len(v), -1)
            for k, ph in enumerate(vp.phrases(cont)):
                pid[ph.first : ph.last + 1] = k
            frame_pid = pid[keep]
            for name, sung in singers.items():
                for slack in JUDGE_SLACKS_MS:
                    best = np.full(len(lt), np.inf)
                    for d in np.arange(-slack, slack + 1, 10):  # AIST's 10 ms frames
                        i = np.clip(
                            np.round((lt + d / 1000 - t[0]) / 0.01).astype(int), 0, len(t) - 1
                        )
                        c = np.abs(_fold((sung[i] - line) * 100))
                        best = np.fmin(best, np.where(np.isnan(c), np.inf, c))
                    for tol in JUDGE_TOLS_CENTS:
                        hit = best <= tol
                        row[f"{name}/{slack}/{tol}"] = float(np.mean(hit)) if len(lt) else None
                        if name == "lead":
                            row[f"phrases/{slack}/{tol}"] = [
                                float(np.mean(hit[frame_pid == k]))
                                for k in sorted(set(frame_pid.tolist()) - {-1})
                            ]
            rows[song] = row
        res["trackers"][tracker] = rows
        write_json(OUT / f"judge_{tracker}.json", {**res, "trackers": {tracker: rows}})
        print(
            f"{tracker}: share of the lines' voiced frames hit, mean [10th percentile] over {len(rows)} songs"
        )
        for slack in JUDGE_SLACKS_MS:
            for name in ("lead", "semitone", "monotone"):
                cells = []
                for tol in JUDGE_TOLS_CENTS:
                    x = np.array([r[f"{name}/{slack}/{tol}"] for r in rows.values()])
                    cells.append(f"{tol}c {x.mean():.2f} [{np.percentile(x, 10):.2f}]")
                print(f"  slack {slack:>3} ms {name:9} " + "  ".join(cells))
            cells = []
            for tol in JUDGE_TOLS_CENTS:
                x = np.array([q for r in rows.values() for q in r[f"phrases/{slack}/{tol}"]])
                cells.append(
                    f"{tol}c p10 {np.percentile(x, 10):.2f} >=.85 {np.mean(x >= 0.85):.2f}"
                )
            print(f"  slack {slack:>3} ms lead per phrase (n={len(x)}): " + "  ".join(cells))


def _boot(diffs: np.ndarray, n: int = 2000, seed: int = 0) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    means = [float(np.mean(rng.choice(diffs, len(diffs)))) for _ in range(n)]
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def summary() -> None:
    syn = json.loads((OUT / "synth.json").read_text())
    print("synthetic (exact F0): per tracker, clean | bleed")
    for tr, rows in syn["trackers"].items():
        for variant in ("clean", "bleed"):
            rs = [v for k, v in rows.items() if k.endswith(variant)]
            lags = [r["lag_ms"] for r in rs]
            on = [r["boundaries"]["onset_median_ms"] for r in rs]
            en = [r["boundaries"]["end_median_ms"] for r in rs]
            print(
                f"  {tr:6} {variant:6} lag median {np.median(lags):+.2f} ms (spread {max(lags) - min(lags):.2f}), "
                f"rpa {np.mean([r['rpa'] for r in rs]):.3f}, rca {np.mean([r['rca'] for r in rs]):.3f}, "
                f"|cents| median {np.mean([r['cents_median_abs'] for r in rs]):.1f}, "
                f"vr {np.mean([r['voicing_recall'] for r in rs]):.3f}, vfa {np.mean([r['voicing_false_alarm'] for r in rs]):.3f}, "
                f"onset {np.median(on):+.1f} ms, end {np.median(en):+.1f} ms, "
                f"{60 * sum(r['seconds'] for r in rs) / sum(r['audio_seconds'] for r in rs):.1f} s per audio min"
            )
    rw = {}
    for p in sorted(OUT.glob("rwc_*.json")):
        rw[p.stem[4:]] = json.loads(p.read_text())["rows"]
    if not rw:
        return
    print("RWC-P (separated vocal stems vs AIST F0), mean over songs [95% bootstrap over songs]")
    keys = ("rpa", "rca", "voicing_recall", "voicing_false_alarm", "overall_accuracy")
    for tr, rows in rw.items():
        vals = {k: np.array([r[k] for r in rows.values()]) for k in keys}
        lags = [r["lag_vs_aist_ms"] for r in rows.values()]
        on = [r["onset_median_ms"] for r in rows.values() if r["onset_median_ms"] is not None]
        cost = (
            60
            * sum(r["seconds"] for r in rows.values())
            / sum(r["audio_seconds"] for r in rows.values())
        )
        print(
            f"  {tr:6} n={len(rows)} "
            + ", ".join(f"{k} {vals[k].mean():.3f}" for k in keys)
            + f", lag vs AIST median {np.median(lags):+.0f} ms (IQR {np.percentile(lags, 25):+.0f}..{np.percentile(lags, 75):+.0f}), "
            f"onset vs AIST median {np.median(on):+.1f} ms, {cost:.1f} s per audio min"
        )
    if len(rw) == 2:
        a, b = list(rw)
        common = sorted(set(rw[a]) & set(rw[b]))
        for k in keys:
            d = np.array([rw[b][s][k] - rw[a][s][k] for s in common])
            lo, hi = _boot(d)
            print(
                f"  {b} - {a} {k}: {d.mean():+.3f} [{lo:+.3f}, {hi:+.3f}] over {len(common)} songs"
            )


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="g_pitch_eval")
    ap.add_argument("what", choices=("synth", "rwc", "calibrate", "summary", "gates", "judge"))
    ap.add_argument("--trackers", default="pyin,crepe")
    ap.add_argument("--limit", type=int)
    a = ap.parse_args(argv)
    trackers = [t for t in a.trackers.split(",") if t]
    if a.what == "synth":
        run_synth(trackers)
    elif a.what == "calibrate":
        calibrate(trackers)
    elif a.what == "rwc":
        run_rwc(trackers, a.limit)
    elif a.what == "gates":
        run_gates(trackers)
    elif a.what == "judge":
        run_judge(trackers)
    else:
        summary()
    return 0


if __name__ == "__main__":
    sys.exit(main())
