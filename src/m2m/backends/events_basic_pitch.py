"""Basic Pitch (Spotify, ICASSP 2022) pitched notes on the bass, other and vocal stems.

Instrument-agnostic, polyphonic, about 11.6 ms frames, trained on single-instrument audio
("weak on mixtures by design", tracks/E-events.md). basic-pitch 0.4.0, Apache-2.0 (licence
read from github.com/spotify/basic-pitch on 2026-12-07), run with its bundled ONNX model in
shared/envs/basic_pitch (onnxruntime; no TensorFlow).

The core resamples each stem to 22050 Hz itself (resample_poly, linear phase, delay
compensated) and the runner (m2m/envs/basic_pitch_runner.py) works on arrays, with times from
the exact window geometry rather than basic-pitch's approximate per-window correction.
Defaults follow basic-pitch's predict() except `min_note_ms` (58 ms instead of 127.7 ms,
which would drop sixteenth notes above 117 BPM).

Events: class "note" (bass, other, guitar, piano) or "vocal_note" (vocals), with pitch_midi
and duration_samples; strength is the note's mean frame activation, confidence its onset
activation. Without stems it runs on the mixture (`on: auto`), class "note", stem "mix".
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

RUNNER = Path(__file__).resolve().parents[1] / "envs" / "basic_pitch_runner.py"
MODEL_SR = 22050
PITCHED = {"bass": "note", "other": "note", "guitar": "note", "piano": "note"}


def env_python() -> Path:
    return shared_dir() / "envs" / "basic_pitch" / "bin" / "python"


@register
class BasicPitchStems(EventsBackend):
    key = "basic_pitch_stems"
    info = BackendInfo(
        name="Basic Pitch 0.4.0 (ICASSP 2022 model, ONNX)",
        version="0.1.0",
        role="pitched notes with durations, per stem",
        license="Apache-2.0",
        license_class="permissive",
        environment="shared/envs/basic_pitch",
        measures_time=True,
        notes="Model nmp.onnx bundled with basic-pitch 0.4.0.",
    )
    defaults = {
        "on": "auto",  # auto | stems | mix
        "stems": ["bass", "other", "vocals", "guitar", "piano"],
        "onset_threshold": 0.5,
        "frame_threshold": 0.3,
        "min_note_ms": 58.0,
        "melodia_trick": True,
    }

    def code_files(self) -> list[Path]:
        return sorted({*super().code_files(), RUNNER})

    def detect(self, inp: StageInputs, out_dir: Path) -> list[dict]:
        p = self.params
        py = env_python()
        if not py.exists():
            raise FileNotFoundError(f"{py} missing: create shared/envs/basic_pitch")
        sr = inp.audio.sample_rate
        signals: dict[str, np.ndarray] = {}
        stems = {k: v for k, v in sorted(inp.stems.items()) if k in p["stems"]}
        # auto: when separation ran, only its pitched stems (none with energy: no notes);
        # without separation, the mixture.
        if p["on"] == "stems" or (p["on"] == "auto" and inp.stems):
            for name, path in stems.items():
                pcm, _ = read_pcm16(path)
                signals[name] = pcm.astype(np.float64).mean(axis=1) / 32768.0
        elif p["on"] in ("auto", "mix"):
            signals["mix"] = inp.audio.mono()
        if not signals:
            return []
        g = gcd(MODEL_SR, sr)
        job = {
            "inputs": {},
            **{k: p[k] for k in ("onset_threshold", "frame_threshold", "min_note_ms")},
            "melodia_trick": p["melodia_trick"],
        }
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
                    str(RUNNER),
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
        result = read_json(out_dir / "notes.json")
        scale = sr / MODEL_SR
        rows = []
        for name, notes in sorted(result["notes"].items()):
            cls = "vocal_note" if name == "vocals" else PITCHED.get(name, "note")
            for s, e, pitch, amp, onset in notes:
                start = int(round(s * scale))
                row = {
                    "sample": start,
                    "stem": name,
                    "class": cls,
                    "pitch_midi": int(pitch),
                    "strength": float(np.clip(amp, 0.0, 1.0)),
                    "confidence": float(np.clip(onset, 0.0, 1.0)),
                    "timing_confidence": 0.3,
                }
                dur = int(round((e - s) * scale))
                if dur > 0:
                    row["duration_samples"] = dur
                rows.append(row)
        return rows
