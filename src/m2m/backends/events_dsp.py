"""Track E baseline `dsp_onsets`: per-stem SuperFlux onsets with drum classes from bands.

Detectors decide that an event exists; the lattice decides exactly when (handoff, rule 5).
This backend is the detector half of the `dsp_onsets+refine` baseline (tracks/E-events.md):

1. One SuperFlux envelope per signal at 200 frames per second (hop 5 ms, 2048-point frames),
   the same path `m2m calibrate` measures on click tracks.
2. Drum stem: band-limited flux envelopes from the same STFT (kick, snare, hihat bands) are
   peak-picked separately, so a quiet hihat next to a loud kick is not masked by the
   kick's adaptive threshold. Each band peak takes its time from the nearest full-band peak
   within `snap_to_full_ms` (the calibrated path), else keeps the band peak's own time.
   A hihat-band peak that coincides with a stronger snare-band peak is probably snare
   leakage above 7 kHz: it is kept, with its confidence scaled by `leak_confidence`.
3. Pitched stems (bass, other, guitar, piano): class "note"; vocals: "vocal_note". A duration
   is estimated from the frame energy: the note ends when its level falls `end_drop_db`
   below its peak, or at the next onset of the same stem.
4. The mixture (when no stem is used): class "onset" (generic), or the drum-band classes
   when `mix_mode` is "drums" (expect bass notes to be taken for kicks).

strength: band (or envelope) peak height relative to the 95th percentile of that signal's
peak heights, clipped to 1. confidence: peak prominence above the local mean relative to the
envelope's 99th percentile, clipped to 1. Nothing is thresholded away after peak picking.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from m2m import dsp
from m2m.audio import read_pcm16
from m2m.stages import BackendInfo, EventsBackend, StageInputs, register

PITCHED_STEMS = {"bass": "note", "other": "note", "guitar": "note", "piano": "note"}


def _band_flux(mag: np.ndarray, lo_bin: int, hi_bin: int, log_gain: float = 100.0) -> np.ndarray:
    s = np.log1p(log_gain * mag[:, lo_bin:hi_bin])
    from scipy.ndimage import maximum_filter1d

    ref = maximum_filter1d(s, size=3, axis=1) if s.shape[1] >= 3 else s
    diff = np.zeros_like(s)
    diff[1:] = s[1:] - ref[:-1]
    return np.maximum(diff, 0.0).sum(axis=1)


def _band_env(mag: np.ndarray, band_hz, n_fft: int, sr: int) -> np.ndarray:
    lo = max(1, dsp.bin_of(band_hz[0], n_fft, sr))
    hi = min(mag.shape[1], dsp.bin_of(band_hz[1], n_fft, sr) + 1)
    return _band_flux(mag, lo, hi)


def _full_flux(mag: np.ndarray) -> np.ndarray:
    return _band_flux(mag, 0, mag.shape[1])


@register
class DspOnsets(EventsBackend):
    key = "dsp_onsets"
    info = BackendInfo(
        name="per-stem SuperFlux onsets with band drum classes",
        version="0.1.0",
        role="events (DSP onsets per stem; kick/snare/hihat by band on the drum stem)",
        license="MIT",
        license_class="permissive",
        measures_time=True,
        notes="Detection path calibrated on click tracks: full-band flux, hop 5 ms, n_fft 2048.",
    )
    defaults = {
        "on": "auto",  # auto: the stems with energy when any exist, else the mixture
        "stems": None,  # None: every stem; or a list, e.g. [bass, other, vocals]
        "mix_mode": "onset",  # onset | drums
        "hop_ms": 5.0,
        "n_fft": 2048,
        "min_distance_ms": 30.0,
        "mean_radius_ms": 100.0,
        "rel_threshold": 0.05,
        # Band envelopes, and the peak-picking floor of each relative to its 99th percentile.
        "drum_bands_hz": {"kick": [30, 150], "snare": [1000, 5000], "hihat": [7000, 20000]},
        "drum_rel_threshold": {"kick": 0.3, "snare": 0.8, "hihat": 0.2},
        "body_hz": [150, 400],
        "kick_body_ratio": 0.9,
        "snap_to_full_ms": 15.0,
        "leak_confidence": 0.3,
        "end_drop_db": 15.0,
        "min_duration_ms": 80.0,
    }

    def detect(self, inp: StageInputs, out_dir: Path) -> list[dict]:
        p = self.params
        sr = inp.audio.sample_rate
        on = p["on"]
        signals: list[tuple[str, np.ndarray]] = []
        use_stems = on == "auto" and bool(inp.stems) or (isinstance(on, list) and "stems" in on)
        use_mix = on == "auto" and not inp.stems or (isinstance(on, list) and "mix" in on)
        if use_mix:
            signals.append(("mix", inp.audio.mono()))
        if use_stems:
            for name, path in sorted(inp.stems.items()):
                if p["stems"] is not None and name not in p["stems"]:
                    continue
                pcm, _ = read_pcm16(path)
                signals.append((name, pcm.astype(np.float64).mean(axis=1) / 32768.0))

        out: list[dict] = []
        for stem, x in signals:
            if stem == "drums" or (stem == "mix" and p["mix_mode"] == "drums"):
                out += self._drums(stem, x, sr)
            else:
                cls = "vocal_note" if stem == "vocals" else PITCHED_STEMS.get(stem, "onset")
                out += self._onsets(stem, cls, x, sr, durations=stem != "mix")
        return out

    # -- helpers --------------------------------------------------------------------------

    def _frames(self, ms: float, hop: int, sr: int) -> int:
        return max(1, round(ms * sr / 1000 / hop))

    def _peaks(self, env: dsp.Envelope, sr: int, rel_threshold: float) -> list[dsp.Peak]:
        p = self.params
        return dsp.pick_peaks(
            env,
            min_distance=self._frames(p["min_distance_ms"], env.hop, sr),
            mean_radius=self._frames(p["mean_radius_ms"], env.hop, sr),
            rel_threshold=rel_threshold,
        )

    @staticmethod
    def _scores(env: dsp.Envelope, peaks: list[dsp.Peak]) -> tuple[float, float]:
        heights = np.array([pk.height for pk in peaks])
        ref = float(np.percentile(heights, 95)) if len(heights) else 1.0
        scale = float(np.percentile(env.values, 99)) or ref
        return ref or 1.0, scale or 1.0

    def _onsets(self, stem: str, cls: str, x: np.ndarray, sr: int, durations: bool) -> list[dict]:
        p = self.params
        hop = max(1, round(sr * p["hop_ms"] / 1000.0))
        mag = dsp.stft_mag(x, p["n_fft"], hop)
        env = dsp.Envelope(_full_flux(mag), hop, 0)
        peaks = self._peaks(env, sr, p["rel_threshold"])
        if not peaks:
            return []
        ref, scale = self._scores(env, peaks)
        level_db = 10 * np.log10((mag**2).sum(axis=1) + 1e-12)
        rows = []
        for k, pk in enumerate(peaks):
            row = {
                "sample": int(round(float(env.sample_of(pk.frame)))),
                "stem": stem,
                "class": cls,
                "strength": min(1.0, pk.height / ref),
                "confidence": min(1.0, max(0.0, pk.prominence / scale)),
                "timing_confidence": 0.3,
            }
            if durations:
                nxt = int(round(peaks[k + 1].frame)) if k + 1 < len(peaks) else len(level_db) - 1
                dur = self._duration(level_db, int(round(pk.frame)), nxt, hop, sr)
                if dur is not None:
                    row["duration_samples"] = dur
            rows.append(row)
        return rows

    def _duration(self, level_db: np.ndarray, i: int, nxt: int, hop: int, sr: int) -> int | None:
        p = self.params
        if nxt <= i:
            return None
        look = min(nxt, i + self._frames(50.0, hop, sr))
        peak_k = i + int(np.argmax(level_db[i : look + 1]))
        floor = level_db[peak_k] - p["end_drop_db"]
        seg = level_db[peak_k : nxt + 1]
        below = np.flatnonzero(seg < floor)
        end = peak_k + int(below[0]) if len(below) else nxt
        dur = (end - i) * hop
        return int(dur) if dur * 1000.0 / sr >= p["min_duration_ms"] else None

    def _kick_dominance(self, kicks: list, mag, n_fft: int, sr: int) -> list:
        """A snare also excites the kick band; keep kick-band peaks whose (normalised) kick
        band exceeds `kick_body_ratio` times the (normalised) body band."""
        if not kicks:
            return []
        p = self.params
        kick = _band_env(mag, p["drum_bands_hz"]["kick"], n_fft, sr)
        body = _band_env(mag, p["body_hz"], n_fft, sr)
        ks = float(np.percentile(kick, 99)) or 1.0
        bs = float(np.percentile(body, 99)) or 1.0
        return [
            it
            for it in kicks
            if _at(kick, it[1]) / ks >= p["kick_body_ratio"] * _at(body, it[1]) / bs
        ]

    def _drums(self, stem: str, x: np.ndarray, sr: int) -> list[dict]:
        p = self.params
        hop = max(1, round(sr * p["hop_ms"] / 1000.0))
        n_fft = p["n_fft"]
        mag = dsp.stft_mag(x, n_fft, hop)
        full = dsp.Envelope(_full_flux(mag), hop, 0)
        # Every local maximum of the full-band envelope: the calibrated time path.
        v = full.values
        lm = np.flatnonzero((v[1:-1] > v[:-2]) & (v[1:-1] >= v[2:]) & (v[1:-1] > 0)) + 1
        full_frames = np.array([dsp_parabolic(v, i) for i in lm]) if len(lm) else np.array([])
        snap_frames = p["snap_to_full_ms"] * sr / 1000 / hop

        per_class: dict[str, list[tuple[float, float, float, float]]] = {}
        for cls, band in sorted(p["drum_bands_hz"].items()):
            env = dsp.Envelope(_band_env(mag, band, n_fft, sr), hop, 0)
            peaks = self._peaks(env, sr, p["drum_rel_threshold"][cls])
            if not peaks:
                continue
            ref, scale = self._scores(env, peaks)
            items = []
            for pk in peaks:
                frame = pk.frame
                if len(full_frames):
                    j = int(np.argmin(np.abs(full_frames - pk.frame)))
                    if abs(full_frames[j] - pk.frame) <= snap_frames:
                        frame = float(full_frames[j])
                items.append(
                    (
                        frame,
                        pk.frame,
                        min(1.0, pk.height / ref),
                        min(1.0, max(0.0, pk.prominence / scale)),
                    )
                )
            per_class[cls] = items

        per_class["kick"] = self._kick_dominance(per_class.get("kick", []), mag, n_fft, sr)
        snare_frames = np.array([it[1] for it in per_class.get("snare", [])])
        snare_strength = np.array([it[2] for it in per_class.get("snare", [])])
        leak_window = 20.0 * sr / 1000 / hop
        rows = []
        for cls, items in sorted(per_class.items()):
            for frame, band_frame, strength, confidence in items:
                if cls == "hihat" and len(snare_frames):
                    j = int(np.argmin(np.abs(snare_frames - band_frame)))
                    if (
                        abs(snare_frames[j] - band_frame) <= leak_window
                        and snare_strength[j] >= strength
                    ):
                        confidence *= p["leak_confidence"]
                rows.append(
                    {
                        "sample": int(round(float(full.sample_of(frame)))),
                        "stem": stem,
                        "class": cls,
                        "strength": strength,
                        "confidence": confidence,
                        "timing_confidence": 0.3,
                    }
                )
        return rows


def _at(v: np.ndarray, frame: float, radius: int = 2) -> float:
    i = int(round(frame))
    return float(v[max(0, i - radius) : i + radius + 1].max()) if len(v) else 0.0


def dsp_parabolic(v: np.ndarray, i: int) -> float:
    a, b, c = v[i - 1], v[i], v[i + 1]
    denom = a - 2 * b + c
    return i + 0.5 * (a - c) / denom if denom < 0 else float(i)
