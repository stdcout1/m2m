"""ADTOF drum transcription (5 classes), through the PyTorch port, in its own environment.

ADTOF (Zehren, Alunno, Bientinesi; ISMIR 2021, Signals 2023) is a CRNN trained on rhythm-game
drum charts, so it leans toward what charters keep. The port (github.com/xavriley/ADTOF-pytorch,
commit 85c192e, cloned to shared/models/adtof-pytorch) converts the official weights; its
README reports F 88.51 against 88.74 for the original on MDBDrums++.

Licences (read 2026-12-07): ADTOF's repository content is CC BY-NC-SA 4.0 (the research
notes; the weights are derived from it). The port's repository has no licence file, so its
code is unverified. The game and charts are private (docs/DECISIONS.md), so non-commercial
weights are allowed in the research profile; the unverified port code is flagged.

Environment: shared/envs/adtof (torch CPU, librosa, adtof-pytorch). The core resamples to
44.1 kHz itself when needed (scipy resample_poly: linear phase, delay compensated) and hands
the runner (m2m/envs/adtof_runner.py) an array, so nothing decodes or resamples behind the
pipeline's back. Peak picking runs here: a copy of the port's madmom-style picker (threshold
on the activation minus its local mean, 20 ms maximum filter, peaks within 20 ms combined),
with optional parabolic sub-frame interpolation. Times are reported as the model sees them;
the calibration harness measures the bias (the port reports output frame k at k / 100 s).

Two keys, so each gets its own calibration and provenance: `adtof_mix` reads the mixture,
`adtof_drumstem` the drum stem (falling back to the mixture, with a warning, when there is
no drum stem). Every event's stem is "drums"; strength and confidence are the activation.
"""

from __future__ import annotations

import os
import subprocess
from math import gcd
from pathlib import Path

import numpy as np
from scipy.signal import resample_poly

from m2m.audio import read_pcm16
from m2m.jsonio import read_json, write_json
from m2m.paths import shared_dir
from m2m.stages import BackendInfo, EventsBackend, StageInputs, register

RUNNER = Path(__file__).resolve().parents[1] / "envs" / "adtof_runner.py"
MODEL_SR = 44100
FPS = 100
CLASSES = ("kick", "snare", "tom", "hihat", "cymbal")  # the port's LABELS_5 = 35 38 47 42 49
THRESHOLDS = (0.22, 0.24, 0.32, 0.22, 0.30)  # the port's FRAME_RNN_THRESHOLDS
WEIGHTS_SHA256 = "1bc986e596ec47ba0b44916f87cd4a39f0b2bec23596df3fb5d0e87749217320"


def env_python() -> Path:
    return shared_dir() / "envs" / "adtof" / "bin" / "python"


def pick_peaks(
    act: np.ndarray,
    threshold: float,
    fps: int = FPS,
    pre_avg: float = 0.1,
    post_avg: float = 0.01,
    pre_max: float = 0.02,
    post_max: float = 0.01,
    combine: float = 0.02,
) -> list[int]:
    """The port's NotePeakPickingProcessor, vectorised; returns frame indices."""
    act = np.asarray(act, dtype=np.float64)
    if len(act) == 0:
        return []
    a, b = round(pre_avg * fps), round(post_avg * fps)
    padded = np.pad(act, (a, b), mode="edge")
    avg = np.convolve(padded, np.ones(a + b + 1) / (a + b + 1), mode="valid")
    proc = np.maximum(0.0, act - avg)
    a, b = round(pre_max * fps), round(post_max * fps)
    padded = np.pad(proc, (a, b), mode="edge")
    wmax = np.max(np.stack([padded[k : k + len(proc)] for k in range(a + b + 1)]), axis=0)
    idx = np.flatnonzero((proc >= wmax) & (proc >= threshold))
    if len(idx) == 0:
        return []
    comb = max(1, round(combine * fps))
    kept, group = [], [int(idx[0])]
    for i in idx[1:]:
        if i - group[-1] <= comb:
            group.append(int(i))
        else:
            kept.append(max(group, key=lambda j: proc[j]))
            group = [int(i)]
    kept.append(max(group, key=lambda j: proc[j]))
    return kept


def _subframe(act: np.ndarray, k: int) -> float:
    if 0 < k < len(act) - 1:
        y0, y1, y2 = act[k - 1], act[k], act[k + 1]
        denom = y0 - 2 * y1 + y2
        if denom < 0:
            return k + float(np.clip(0.5 * (y0 - y2) / denom, -0.5, 0.5))
    return float(k)


class _Adtof(EventsBackend):
    info = BackendInfo(
        name="ADTOF Frame_RNN (PyTorch port, xavriley/ADTOF-pytorch 85c192e)",
        version="0.1.0",
        role="drum transcription (kick, snare, tom, hihat, cymbal)",
        license="CC-BY-NC-SA-4.0 (ADTOF weights); port code unverified (no licence file)",
        license_class="unverified",
        environment="shared/envs/adtof",
        measures_time=True,
        weights_sha256=WEIGHTS_SHA256,
        notes="Trained on rhythm-game drum charts. 100 frames per second.",
    )
    input_signal = "mix"
    defaults = {
        "thresholds": list(THRESHOLDS),
        "interpolate": True,
        "threads": 6,
    }

    def code_files(self) -> list[Path]:
        return sorted({*super().code_files(), RUNNER})

    def _signal(self, inp: StageInputs) -> tuple[str, np.ndarray, list[str]]:
        warnings = []
        if self.input_signal == "drums":
            if "drums" in inp.stems:
                pcm, _ = read_pcm16(inp.stems["drums"])
                return "drums", pcm.astype(np.float64).mean(axis=1) / 32768.0, warnings
            warnings.append("no drum stem with energy: ran on the mixture")
        return "mix", inp.audio.mono(), warnings

    def detect(self, inp: StageInputs, out_dir: Path) -> list[dict]:
        p = self.params
        py = env_python()
        if not py.exists():
            raise FileNotFoundError(f"{py} missing: create shared/envs/adtof (docs/tracks/E.md)")
        sr = inp.audio.sample_rate
        signal_name, x, warnings = self._signal(inp)
        if sr != MODEL_SR:
            g = gcd(MODEL_SR, sr)
            x = resample_poly(x, MODEL_SR // g, sr // g)
            warnings.append(f"resampled {sr} -> {MODEL_SR} Hz with resample_poly")
        audio_npy, act_npy, meta_json = (
            out_dir / "input.npy",
            out_dir / "activations.npy",
            out_dir / "runner.json",
        )
        np.save(audio_npy, x.astype(np.float32))
        env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTHON", "VIRTUAL_ENV"))}
        env["OMP_NUM_THREADS"] = str(p["threads"])
        try:
            subprocess.run(
                [
                    str(py),
                    "-I",
                    str(RUNNER),
                    str(audio_npy),
                    str(act_npy),
                    str(meta_json),
                    "--threads",
                    str(p["threads"]),
                ],
                check=True,
                capture_output=True,
                text=True,
                env=env,
            )
        except subprocess.CalledProcessError as e:
            raise RuntimeError(f"ADTOF runner failed: {e.stderr[-2000:]}") from None
        finally:
            audio_npy.unlink(missing_ok=True)
        act = np.load(act_npy).astype(np.float64)
        meta = read_json(meta_json)
        if meta["weights_sha256"] != WEIGHTS_SHA256:
            raise RuntimeError("ADTOF weights differ from the calibrated ones")

        rows = []
        for c, cls in enumerate(CLASSES):
            a = act[:, c]
            for k in pick_peaks(a, float(p["thresholds"][c])):
                frame = _subframe(a, k) if p["interpolate"] else float(k)
                rows.append(
                    {
                        "sample": int(round(frame / FPS * sr)),
                        "stem": "drums",
                        "class": cls,
                        "strength": float(np.clip(a[k], 0.0, 1.0)),
                        "confidence": float(np.clip(a[k], 0.0, 1.0)),
                        "timing_confidence": 0.3,
                    }
                )
        write_json(
            out_dir / "adtof.json",
            {"signal": signal_name, "warnings": warnings, "runner": meta, "n": len(rows)},
        )
        return rows


@register
class AdtofMix(_Adtof):
    key = "adtof_mix"
    input_signal = "mix"


@register
class AdtofDrumStem(_Adtof):
    key = "adtof_drumstem"
    input_signal = "drums"
