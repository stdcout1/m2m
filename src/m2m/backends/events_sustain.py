"""Track E, version 2: sustained events (long notes) with measured ends, per stem.

The default charts drums only, and a drum hit has no length, so no event can become a hold.
These backends report sustained sounds: an onset, a class and `duration_samples` measured
from the separated stems. The lattice snaps the end (`end_beat`) as it snaps the start; the
selector decides which become holds (track C). Idea 1, a kick taking the length of the 808
it starts, needs the drum hits and lives in the lattice (m2m.sustain). The other ideas, one
backend each (docs/tracks/E.md, "Long notes"):

- `sustain_bp` (idea 2): Basic Pitch notes on the stems propose pitch, onset and offset (its
  offset is the end). A struck note keeps Basic Pitch's onset (calibrated on calib_tones),
  but only where the stem's own flux peak confirms it. Notes of one stem that start
  together are one sound.
- `sustain_env` (idea 3): envelope segmentation of each stem: a stem onset that raises the
  level by `min_jump_db` starts a sound; it ends when the level stays `drop_db` under its
  peak for `hold_ms`, or at the next onset that raises the level by `cut_jump_db`.
- `sustain_voice` (idea 4): voiced, pitch-stable segments of the vocal stem (pYIN, run in
  shared/envs/basic_pitch); a segment ends where voicing stops or the pitch moves.

Attack and class (the human's answer 6, docs/DECISIONS.md: chart the audible attack). The
rise is the time from the last frame `valley_db` under the sound's peak to the first within
1 dB of it. A rise over `soft_rise_ms` is a slow attack: class `pad` (`bowed` on the vocal
stem), a soft class (ungated), timed at its audible attack, the first frame within
`soft_onset_db` of the peak. A faster one is struck: `note` (`vocal_note` on vocals), timed at
the stem's SuperFlux peak (hop 5 ms, 2048-point frames, the path `m2m calibrate` measures on
calib_tones; `sustain_bp`: Basic Pitch's onset), kept only on stems in `struck_stems` and only
where such a peak confirms the proposal. Pitched onsets on separated stems failed the Tier A gate in Phases 1 and 2;
unconfirmed or unreliable ones are dropped, not guessed.

Biases: the pipeline subtracts the one calibrated bias (the flux path's) from every event; on
a soft onset that is a shift of about 10 ms against attacks of 100 ms and more. Ends are not
calibrated (no harness measures ends); their errors against Tier A's note-offs are in
docs/tracks/E.md.

`min_beats` (on the stage's tempo map) and `min_ms` drop short sounds. Both default to
keeping sounds of 100 ms and more, so the calibration tones (half a beat) are reported;
profiles set `min_beats`.
"""

from __future__ import annotations

import os
import subprocess
from math import gcd
from pathlib import Path

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from scipy.ndimage import maximum_filter1d, median_filter
from scipy.signal import resample_poly

from m2m import dsp
from m2m.audio import read_pcm16
from m2m.backends.events_basic_pitch import BasicPitchStems, env_python
from m2m.jsonio import read_json, write_json
from m2m.stages import BackendInfo, EventsBackend, StageInputs, register
from m2m.timebase import TempoMap

PYIN_RUNNER = Path(__file__).resolve().parents[1] / "envs" / "pyin_runner.py"
PITCHED = ("bass", "other", "vocals", "guitar", "piano")

COMMON = {
    "on": "auto",  # auto: the stems with energy when separation ran, else the mixture
    "stems": list(PITCHED),
    "struck_stems": ["bass", "vocals"],
    "hop_ms": 5.0,
    "n_fft": 2048,
    "flux_rel_threshold": 0.05,
    "valley_db": 15.0,
    "soft_rise_ms": 100.0,
    "soft_onset_db": 6.0,
    "min_ms": 100.0,
    "min_beats": 0.0,
}


# ------------------------------------------------------------------------------------ #
# Shared analysis
# ------------------------------------------------------------------------------------ #


def _stft_blocks(x: np.ndarray, n_fft: int, hop: int, block: int = 1024):
    """dsp.stft_mag's frames (centred, periodic Hann), yielded in blocks to bound memory."""
    pad = n_fft // 2
    xp = np.pad(np.asarray(x, dtype=np.float64), (pad, pad + n_fft))
    n_frames = 1 + len(x) // hop
    view = sliding_window_view(xp, n_fft)[::hop][:n_frames]
    window = np.hanning(n_fft + 1)[:-1]
    for start in range(0, n_frames, block):
        yield start, np.abs(np.fft.rfft(view[start : start + block] * window, axis=1))


class StemAnalysis:
    """SuperFlux envelope and peaks, broadband level (dB), optional band levels of one signal."""

    def __init__(self, x: np.ndarray, sr: int, p: dict, bands: dict | None = None):
        self.sr = sr
        self.hop = max(1, round(sr * p["hop_ms"] / 1000.0))
        n_fft = p["n_fft"]
        flux, level = [], []
        prev = None
        for _start, mag in _stft_blocks(x, n_fft, self.hop):
            s = np.log1p(100.0 * mag)
            ref = maximum_filter1d(s, size=3, axis=1)
            d = np.empty(len(s))
            d[0] = 0.0 if prev is None else np.maximum(s[0] - prev, 0.0).sum()
            d[1:] = np.maximum(s[1:] - ref[:-1], 0.0).sum(axis=1)
            prev = ref[-1]
            flux.append(d)
            level.append(10 * np.log10((mag**2).sum(axis=1) + 1e-12))
        self.flux = dsp.Envelope(np.concatenate(flux), self.hop, 0)
        self.level = np.concatenate(level)
        peaks = dsp.pick_peaks(
            self.flux,
            min_distance=self.frames(30.0),
            mean_radius=self.frames(100.0),
            rel_threshold=p["flux_rel_threshold"],
        )
        self.peaks = np.array([float(self.flux.sample_of(pk.frame)) for pk in peaks])
        self.peak_frames = np.array([int(round(pk.frame)) for pk in peaks], dtype=int)

    def frames(self, ms: float) -> int:
        return max(1, round(ms * self.sr / 1000.0 / self.hop))

    def ms(self, frames: float) -> float:
        return frames * self.hop * 1000.0 / self.sr


def band_levels(x: np.ndarray, sr: int, hop: int, n_fft: int, masks: np.ndarray) -> np.ndarray:
    """Level (dB) in each bin mask (n_masks, n_bins), frames as StemAnalysis's."""
    out = []
    m = masks.astype(np.float64).T
    for _start, mag in _stft_blocks(x, n_fft, hop):
        out.append(10 * np.log10((mag**2) @ m + 1e-12))
    return np.concatenate(out)


def harmonic_mask(midi: int, sr: int, n_fft: int, n_harm: int = 6) -> np.ndarray:
    f0 = 440.0 * 2 ** ((midi - 69) / 12)
    fq = np.fft.rfftfreq(n_fft, 1.0 / sr)
    sel = np.zeros(len(fq), dtype=bool)
    for k in range(1, n_harm + 1):
        f = k * f0
        if f > sr / 2 - 100:
            break
        sel |= (fq >= f * 2 ** (-0.5 / 12)) & (fq <= f * 2 ** (0.5 / 12))
    if not sel.any():
        sel[int(np.argmin(np.abs(fq - f0)))] = True
    return sel


def attack(level: np.ndarray, peak_f: int, p: dict, frames) -> tuple[float, int, int]:
    """(rise in frames, valley frame, audible-attack frame) for a peak of `level`."""
    peak = level[peak_f]
    lo = max(0, peak_f - frames(600.0))
    back = level[lo : peak_f + 1]
    low = np.flatnonzero(back <= peak - p["valley_db"])
    valley = lo + (int(low[-1]) if len(low) else int(np.argmin(back)))
    seg = level[valley : peak_f + 1]
    top = valley + int(np.flatnonzero(seg >= peak - 1.0)[0])
    audible = valley + int(np.flatnonzero(seg >= peak - p["soft_onset_db"])[0])
    return float(top - valley), valley, audible


def end_by_drop(level, start_f, stop_f, peak, drop_db, hold) -> int:
    """First frame in [start_f, stop_f] from which the level stays drop_db under peak for
    `hold` frames; stop_f if none."""
    below = level[start_f : stop_f + 1] < peak - drop_db
    if len(below) >= hold:
        run = np.convolve(below.astype(int), np.ones(hold, dtype=int), "valid")
        idx = np.flatnonzero(run == hold)
        if len(idx):
            return start_f + int(idx[0])
    return stop_f


def classes_for(stem: str) -> tuple[str, str]:
    """(struck class, soft class) on a stem."""
    return ("vocal_note", "bowed") if stem == "vocals" else ("note", "pad")


class _Sustain(EventsBackend):
    """Signals, the stage's tempo map for `min_beats`, and the shared length filter."""

    def signals(self, inp: StageInputs) -> list[tuple[str, np.ndarray]]:
        p = self.params
        if p["on"] == "stems" or (p["on"] == "auto" and inp.stems):
            out = []
            for name, path in sorted(inp.stems.items()):
                if name in p["stems"]:
                    pcm, _ = read_pcm16(path)
                    out.append((name, pcm.astype(np.float64).mean(axis=1) / 32768.0))
            return out
        return [("mix", inp.audio.mono())]

    def keep(self, rows: list[dict], inp: StageInputs) -> list[dict]:
        p = self.params
        sr = inp.audio.sample_rate
        tm = TempoMap(inp.tempo_map["anchors"]) if inp.tempo_map and p["min_beats"] else None
        out = []
        for r in rows:
            d = r["duration_samples"]
            if d * 1000.0 / sr < p["min_ms"]:
                continue
            if tm is not None:
                beats = tm.beat_exact(r["sample"] + d) - tm.beat_exact(r["sample"])
                if float(beats) < p["min_beats"]:
                    continue
            out.append(r)
        return sorted(out, key=lambda r: (r["sample"], r["stem"], r["class"]))

    @staticmethod
    def row(sample, stem, cls, dur, strength, confidence, pitch=None, soft=False) -> dict:
        r = {
            "sample": int(sample),
            "stem": stem,
            "class": cls,
            "duration_samples": int(dur),
            "strength": float(np.clip(strength, 0.0, 1.0)),
            "confidence": float(np.clip(confidence, 0.0, 1.0)),
            # a soft onset is a convention (audible attack), not a sharp feature
            "timing_confidence": 0.1 if soft else 0.3,
        }
        if pitch is not None:
            r["pitch_midi"] = int(pitch)
        return r


INFO_NOTE = "Onsets: struck at the stem's SuperFlux peak (calibrated); slow attacks at the audible attack (convention)."


# ------------------------------------------------------------------------------------ #
# Idea 2: Basic Pitch notes, confirmed
# ------------------------------------------------------------------------------------ #


@register
class SustainBasicPitch(_Sustain):
    key = "sustain_bp"
    info = BackendInfo(
        name="Basic Pitch notes with measured attacks (sustained sounds)",
        version="0.1.0",
        role="sustained events: Basic Pitch notes, onsets confirmed by the stem's flux",
        license="Apache-2.0",
        license_class="permissive",
        environment="shared/envs/basic_pitch",
        measures_time=True,
        notes="Basic Pitch 0.4.0 (nmp.onnx). Struck: Basic Pitch's onset where the stem's flux "
        "peak confirms it; slow attacks at the audible attack (convention).",
    )
    defaults = {
        **COMMON,
        "pitch_n_fft": 4096,
        "n_harm": 6,
        # A struck note is kept when the stem's flux peak lies within confirm_offset_ms +-
        # confirm_ms of Basic Pitch's onset: on Tier A's separated bass stems such notes have
        # Basic Pitch onsets within 10 ms (p95); on calib_tones' mixtures the peak leads by 15.
        "confirm_offset_ms": -8.0,
        "confirm_ms": 8.0,
        "chord_ms": 40.0,  # struck notes of one stem starting together are one sound
        "soft_chord_ms": 500.0,  # soft ones: Basic Pitch starts a slow chord's notes apart
        # Basic Pitch's own settings
        "onset_threshold": 0.5,
        "frame_threshold": 0.3,
        "min_note_ms": 58.0,
    }

    def code_files(self) -> list[Path]:
        import m2m.backends.events_basic_pitch as bpm

        return sorted({*super().code_files(), *BasicPitchStems().code_files(), Path(bpm.__file__)})

    def detect(self, inp: StageInputs, out_dir: Path) -> list[dict]:
        p = self.params
        sr = inp.audio.sample_rate
        signals = self.signals(inp)
        if not signals:
            return []
        bp_dir = out_dir / "basic_pitch"
        bp_dir.mkdir(parents=True, exist_ok=True)
        bp = BasicPitchStems(
            {
                "on": p["on"],
                "stems": p["stems"],
                **{k: p[k] for k in ("onset_threshold", "frame_threshold", "min_note_ms")},
            }
        )
        proposals = bp.detect(inp, bp_dir)
        rows = []
        for stem, x in signals:
            notes = [r for r in proposals if r["stem"] == stem]
            if notes:
                rows += self._stem(stem, x, sr, notes)
        write_json(out_dir / "summary.json", {"n_proposals": len(proposals), "n_sounds": len(rows)})
        return self.keep(rows, inp)

    def _stem(self, stem: str, x: np.ndarray, sr: int, notes: list[dict]) -> list[dict]:
        p = self.params
        a = StemAnalysis(x, sr, p)
        pitches = sorted({r["pitch_midi"] for r in notes})
        masks = np.array([harmonic_mask(m, sr, p["pitch_n_fft"], p["n_harm"]) for m in pitches])
        levels = band_levels(x, sr, a.hop, p["pitch_n_fft"], masks)
        col = {m: i for i, m in enumerate(pitches)}
        struck_cls, soft_cls = classes_for(stem)
        lo_ms = p["confirm_offset_ms"] - p["confirm_ms"]
        hi_ms = p["confirm_offset_ms"] + p["confirm_ms"]
        n = len(a.level)
        sounds = []
        for r in notes:
            s0, dur = r["sample"], r.get("duration_samples", 0)
            if dur <= 0:
                continue
            L = levels[:, col[r["pitch_midi"]]]
            f0 = min(n - 1, int(round(s0 / a.hop)))
            fe = min(n - 1, max(f0 + 1, int(round((s0 + dur) / a.hop))))
            look = min(fe, f0 + a.frames(600.0))
            pk = f0 + int(np.argmax(L[f0 : look + 1]))
            rise, _valley, audible = attack(L, pk, p, a.frames)
            soft = a.ms(rise) >= p["soft_rise_ms"]
            if soft:
                onset = audible * a.hop
            else:
                if (stem not in p["struck_stems"] and stem != "mix") or len(a.peaks) == 0:
                    continue
                d = (a.peaks - s0) * 1000.0 / sr
                ok = np.flatnonzero((d >= lo_ms) & (d <= hi_ms))
                if not len(ok):
                    continue
                onset = s0  # Basic Pitch's onset: unbiased on Tier A's separated bass
            end = s0 + dur
            if end <= onset:
                continue
            sounds.append(
                {
                    "soft": soft,
                    "onset": onset,
                    "end": end,
                    "pitch": r["pitch_midi"],
                    "strength": r["strength"],
                    "confidence": r["confidence"],
                }
            )
        # One sound per chord: notes of a stem starting together (struck within chord_ms,
        # soft within soft_chord_ms of the first and still sounding) merge; the loudest note
        # gives the onset and pitch, the longest the end.
        out = []
        for soft in (False, True):
            window = (p["soft_chord_ms"] if soft else p["chord_ms"]) * sr / 1000.0
            group: list[dict] = []
            for snd in sorted((s for s in sounds if s["soft"] == soft), key=lambda s: s["onset"]):
                if (
                    group
                    and snd["onset"] - group[0]["onset"] <= window
                    and (not soft or snd["onset"] < max(g["end"] for g in group))
                ):
                    group.append(snd)
                    continue
                if group:
                    out.append(self._merge(group, stem, soft_cls if soft else struck_cls, soft))
                group = [snd]
            if group:
                out.append(self._merge(group, stem, soft_cls if soft else struck_cls, soft))
        return out

    def _merge(self, group, stem, cls, soft) -> dict:
        lead = max(group, key=lambda g: (g["strength"], -g["onset"]))
        end = max(g["end"] for g in group)
        return self.row(
            lead["onset"],
            stem,
            cls,
            end - lead["onset"],
            lead["strength"],
            max(g["confidence"] for g in group),
            lead["pitch"],
            soft,
        )


# ------------------------------------------------------------------------------------ #
# Idea 3: envelope segmentation per stem
# ------------------------------------------------------------------------------------ #


@register
class SustainEnvelope(_Sustain):
    key = "sustain_env"
    info = BackendInfo(
        name="stem envelope segmentation (sustained sounds)",
        version="0.1.0",
        role="sustained events: stem onsets that raise the level, ends where it falls",
        license="MIT",
        license_class="permissive",
        measures_time=True,
        notes=INFO_NOTE,
    )
    defaults = {
        **COMMON,
        "pre_ms": [80.0, 15.0],  # the level before an onset: median over this window
        "min_jump_db": 6.0,
        "attack_ms": 600.0,
        "drop_db": 10.0,
        "hold_ms": 50.0,
        "cut_jump_db": 3.0,
        "floor_db": 60.0,
    }

    def detect(self, inp: StageInputs, out_dir: Path) -> list[dict]:
        sr = inp.audio.sample_rate
        rows = []
        for stem, x in self.signals(inp):
            rows += self._stem(stem, x, sr)
        return self.keep(rows, inp)

    def _stem(self, stem: str, x: np.ndarray, sr: int) -> list[dict]:
        p = self.params
        a = StemAnalysis(x, sr, p)
        lv, n = a.level, len(a.level)
        floor = float(np.percentile(lv, 99)) - p["floor_db"]  # silence: this far under loud
        frames = list(a.peak_frames)
        info = []
        for k, f in enumerate(frames):
            pre_lo, pre_hi = f - a.frames(p["pre_ms"][0]), f - a.frames(p["pre_ms"][1])
            pre = float(np.median(lv[max(0, pre_lo) : max(1, pre_hi)])) if pre_hi > 0 else floor
            pre = max(pre, floor)
            nxt = frames[k + 1] if k + 1 < len(frames) else n - 1
            hi = min(n - 1, f + a.frames(p["attack_ms"]), max(f + a.frames(30.0), nxt))
            pk = f + int(np.argmax(lv[f : hi + 1]))
            info.append({"f": f, "pk": pk, "peak": float(lv[pk]), "jump": float(lv[pk]) - pre})
        struck_cls, soft_cls = classes_for(stem)
        out = []
        for k, it in enumerate(info):
            if it["jump"] < p["min_jump_db"] or it["peak"] < floor + 10.0:
                continue
            rise, _valley, audible = attack(lv, it["pk"], p, a.frames)
            soft = a.ms(rise) >= p["soft_rise_ms"]
            if soft:
                onset = audible * a.hop
            elif stem in p["struck_stems"] or stem == "mix":
                onset = int(round(a.peaks[k]))
            else:
                continue
            stop = n - 1
            for jt in info[k + 1 :]:
                if jt["jump"] >= p["cut_jump_db"]:
                    stop = jt["f"]
                    break
            end_f = end_by_drop(
                lv, it["pk"], stop, it["peak"], p["drop_db"], a.frames(p["hold_ms"])
            )
            end = end_f * a.hop
            if end <= onset:
                continue
            strength = min(1.0, max(0.0, (it["peak"] - floor) / 60.0))
            confidence = min(1.0, max(0.0, it["jump"] / 30.0))
            out.append(
                self.row(
                    onset,
                    stem,
                    soft_cls if soft else struck_cls,
                    end - onset,
                    strength,
                    confidence,
                    soft=soft,
                )
            )
        return out


# ------------------------------------------------------------------------------------ #
# Idea 4: voiced segments of the vocal stem
# ------------------------------------------------------------------------------------ #


@register
class SustainVoice(_Sustain):
    key = "sustain_voice"
    info = BackendInfo(
        name="pYIN voiced segments (held sung notes)",
        version="0.1.0",
        role="sustained events: voiced, pitch-stable segments of the vocal stem",
        license="ISC",
        license_class="permissive",
        environment="shared/envs/basic_pitch",
        measures_time=True,
        notes="librosa.pyin (librosa 0.11, ISC licence) in shared/envs/basic_pitch. " + INFO_NOTE,
    )
    defaults = {
        **COMMON,
        "stems": ["vocals"],
        "struck_stems": ["vocals"],
        "pyin_sr": 22050,
        "frame_length": 2048,
        "pyin_hop": 256,
        "fmin": 65.0,
        "fmax": 1047.0,
        "median_frames": 5,
        "split_semitones": 0.75,  # a held note ends where the pitch moves this much
        "split_frames": 3,
        "gap_ms": 50.0,  # voicing gaps this short inside one pitch are filled
        "confirm_ms": 30.0,  # a flux peak this close to the voicing start: a struck onset
        "attack_ms": 300.0,
    }

    def code_files(self) -> list[Path]:
        return sorted({*super().code_files(), PYIN_RUNNER})

    def detect(self, inp: StageInputs, out_dir: Path) -> list[dict]:
        sr = inp.audio.sample_rate
        signals = self.signals(inp)
        if not signals:
            return []
        tracks = self._pyin(signals, sr, out_dir)
        rows = []
        for stem, x in signals:
            rows += self._stem(stem, x, sr, tracks[stem])
        return self.keep(rows, inp)

    def _pyin(self, signals, sr: int, out_dir: Path) -> dict:
        p = self.params
        py = env_python()
        if not py.exists():
            raise FileNotFoundError(f"{py} missing: create shared/envs/basic_pitch")
        g = gcd(p["pyin_sr"], sr)
        job = {
            "inputs": {},
            "sr": p["pyin_sr"],
            **{k: p[k] for k in ("frame_length", "fmin", "fmax")},
            "hop_length": p["pyin_hop"],
        }
        tmp = []
        for name, x in signals:
            y = resample_poly(x, p["pyin_sr"] // g, sr // g).astype(np.float32)
            f = out_dir / f"input_{name}.npy"
            np.save(f, y)
            tmp.append(f)
            job["inputs"][name] = str(f)
        write_json(out_dir / "pyin_job.json", job)
        env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTHON", "VIRTUAL_ENV"))}
        env["OMP_NUM_THREADS"] = "6"
        env["NUMBA_NUM_THREADS"] = "6"
        try:
            subprocess.run(
                [
                    str(py),
                    "-I",
                    str(PYIN_RUNNER),
                    str(out_dir / "pyin_job.json"),
                    str(out_dir / "pyin.json"),
                ],
                check=True,
                capture_output=True,
                text=True,
                env=env,
            )
        except subprocess.CalledProcessError as e:
            raise RuntimeError(f"pYIN runner failed: {e.stderr[-2000:]}") from None
        finally:
            for f in tmp:
                f.unlink(missing_ok=True)
        return read_json(out_dir / "pyin.json")["tracks"]

    def segments(
        self, f0: np.ndarray, voiced: np.ndarray, hop_s: float
    ) -> list[tuple[int, int, float]]:
        """(first frame, end frame, median MIDI pitch) of held, pitch-stable voiced runs."""
        p = self.params
        midi = np.where(voiced & (f0 > 0), 69 + 12 * np.log2(np.maximum(f0, 1e-6) / 440.0), np.nan)
        # fill short voicing gaps between frames of about the same pitch
        gap = max(1, int(round(p["gap_ms"] / 1000.0 / hop_s)))
        v = ~np.isnan(midi)
        i = 0
        while i < len(v):
            if v[i]:
                i += 1
                continue
            j = i
            while j < len(v) and not v[j]:
                j += 1
            if (
                0 < i
                and j < len(v)
                and j - i <= gap
                and abs(midi[i - 1] - midi[j]) < p["split_semitones"]
            ):
                midi[i:j] = np.linspace(midi[i - 1], midi[j], j - i + 2)[1:-1]
                v[i:j] = True
            i = j
        smooth = midi.copy()
        if p["median_frames"] > 1:
            filled = np.where(v, midi, 0.0)
            smooth = np.where(
                v, median_filter(filled, size=p["median_frames"], mode="nearest"), np.nan
            )
        segs = []
        i = 0
        while i < len(v):
            if not v[i]:
                i += 1
                continue
            start, ref, k = i, smooth[i], i + 1
            away = 0
            while k < len(v) and v[k]:
                if abs(smooth[k] - ref) >= p["split_semitones"]:
                    away += 1
                    if away >= p["split_frames"]:
                        k -= away - 1
                        break
                else:
                    away = 0
                    ref = float(np.median(smooth[start : k + 1]))
                k += 1
            segs.append((start, k, float(np.nanmedian(smooth[start:k]))))
            i = k
        return segs

    def _stem(self, stem: str, x: np.ndarray, sr: int, track: dict) -> list[dict]:
        p = self.params
        a = StemAnalysis(x, sr, p)
        f0 = np.array(track["f0"], dtype=np.float64)
        voiced = np.array(track["voiced"], dtype=bool)
        prob = np.array(track["prob"], dtype=np.float64)
        hop_s = p["pyin_hop"] / p["pyin_sr"]
        to_sample = sr * hop_s
        struck_cls, soft_cls = classes_for(stem)
        n = len(a.level)
        out = []
        for s_f, e_f, pitch in self.segments(f0, voiced, hop_s):
            start = int(round(s_f * to_sample))
            end = int(round(e_f * to_sample))
            fs = min(n - 1, int(round(start / a.hop)))
            hi = min(n - 1, fs + a.frames(p["attack_ms"]), max(fs + 1, int(round(end / a.hop))))
            pk = fs + int(np.argmax(a.level[fs : hi + 1]))
            rise, _valley, audible = attack(a.level, pk, p, a.frames)
            soft = a.ms(rise) >= p["soft_rise_ms"]
            if soft:
                onset = audible * a.hop
            else:
                if stem not in p["struck_stems"] and stem != "mix":
                    continue
                if len(a.peaks) == 0:
                    continue
                d = np.abs(a.peaks - start) * 1000.0 / sr
                j = int(np.argmin(d))
                if d[j] > p["confirm_ms"]:
                    continue
                onset = int(round(a.peaks[j]))
            if end <= onset:
                continue
            conf = float(np.mean(prob[s_f:e_f])) if e_f > s_f else 0.0
            strength = min(1.0, max(0.0, (a.level[pk] - np.percentile(a.level, 50)) / 40.0))
            out.append(
                self.row(
                    onset,
                    stem,
                    soft_cls if soft else struck_cls,
                    end - onset,
                    strength,
                    conf,
                    round(pitch),
                    soft,
                )
            )
        return out
