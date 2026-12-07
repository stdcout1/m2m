"""Neural separators run through python-audio-separator in their own environment.

The model runs in shared/envs/audio-separator (torch, CPU) via m2m/runners/audio_separator_run.py;
this adapter and the runner exchange .npy files. Setup, once per machine:

    uv venv shared/envs/audio-separator --python 3.11
    uv pip install --python shared/envs/audio-separator/bin/python torch torchvision \
        --index-url https://download.pytorch.org/whl/cpu   # CPU builds; PyPI's torchvision
                                                          # does not match torch +cpu
    uv pip install --python shared/envs/audio-separator/bin/python "audio-separator[cpu]==0.49.1"

Weights download on first use into shared/models/audio-separator/ (audio-separator checks
SHA-256 against its own list); their hashes are recorded in each run's stems.json.

What the adapter does around the model (tracks/S-separation-timing.md):
1. Input copy: canonical audio as float, gain-normalised towards `input_lufs` (stage 0's
   loudness), resampled to 44.1 kHz when the canonical rate differs. The canonical file is
   never touched.
2. Inference under the shared heavy-job lock ($M2M_SHARED/cache/heavy.lock, tracks/_COMMON.md
   rule 10), torch capped at `threads`, every RNG seeded.
3. Stems: renamed to STEM_NAMES, resampled back to the canonical rate, trimmed or padded to
   the canonical length (the length change is recorded and must be 0 at 44.1 kHz), the input
   gain undone, written as 16-bit FLAC. Clipped samples are counted.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from typing import ClassVar

import numpy as np
import yaml

from m2m import separation
from m2m.audio import write_flac16
from m2m.jsonio import write_json
from m2m.paths import PACKAGE_DIR, shared_dir
from m2m.stages import STEM_NAMES, BackendInfo, StageInputs, StemsBackend, register

MODEL_RATE = 44100
RUNNER = PACKAGE_DIR / "runners" / "audio_separator_run.py"


def env_python() -> Path:
    return Path(
        os.environ.get(
            "M2M_AUDIO_SEPARATOR_PYTHON",
            shared_dir() / "envs" / "audio-separator" / "bin" / "python",
        )
    )


def model_dir() -> Path:
    d = shared_dir() / "models" / "audio-separator"
    d.mkdir(parents=True, exist_ok=True)
    return d


@contextmanager
def heavy_lock():
    """The shared lock that keeps two heavy jobs from overlapping (same lock as flock(1))."""
    path = shared_dir() / "cache" / "heavy.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


class AudioSeparatorStems(StemsBackend):
    """Base class; subclasses name the model file and map its stem names."""

    model_filename: ClassVar[str]
    stem_map: ClassVar[dict[str, str]]  # model stem name (lower case) -> STEM_NAMES entry
    defaults: ClassVar[dict] = {
        "input_lufs": -14.0,
        "threads": 6,
        "seed": 0,
        "demucs_shifts": 1,
        "demucs_overlap": 0.25,
        "mdxc_overlap": None,  # None: the model config's own num_overlap
        "mdxc_batch_size": None,
    }

    def weight_files(self) -> list[Path]:
        return [model_dir() / self.model_filename]

    def run_model(self, x44: np.ndarray, work: Path) -> tuple[dict[str, np.ndarray], dict]:
        p = self.params
        py = env_python()
        if not py.exists():
            raise RuntimeError(
                f"{self.model_id}: {py} missing; see m2m/backends/stems_audio_separator.py"
            )
        np.save(work / "input.npy", x44.astype(np.float32))
        out = work / "out"
        request = {
            "input_npy": str(work / "input.npy"),
            "sample_rate": MODEL_RATE,
            "model_filename": self.model_filename,
            "model_dir": str(model_dir()),
            "output_dir": str(out),
            "demucs_params": {
                "segment_size": "Default",
                "shifts": p["demucs_shifts"],
                "overlap": p["demucs_overlap"],
                "segments_enabled": True,
            },
            "mdxc_params": {
                "segment_size": 256,
                "override_model_segment_size": False,
                "batch_size": p["mdxc_batch_size"],
                "overlap": p["mdxc_overlap"],
                "pitch_shift": 0,
            },
            "threads": p["threads"],
            "seed": p["seed"],
        }
        (work / "request.json").write_text(json.dumps(request, indent=2))
        env = {
            **os.environ,
            "OMP_NUM_THREADS": str(p["threads"]),
            "MKL_NUM_THREADS": str(p["threads"]),
        }
        with heavy_lock():
            t0 = time.perf_counter()
            proc = subprocess.run(
                [str(py), "-I", str(RUNNER), str(work / "request.json")],
                capture_output=True,
                text=True,
                env=env,
            )
            wall = time.perf_counter() - t0
        if proc.returncode != 0:
            raise RuntimeError(f"{self.model_id}: separator failed:\n{proc.stderr[-3000:]}")
        result = json.loads((out / "result.json").read_text())
        result["wall_s"] = wall
        stems = {k: np.load(out / f"{k}.npy") for k in result["stems"]}
        return stems, result

    def separate(self, inp: StageInputs, out_dir: Path) -> dict[str, str]:
        p = self.params
        sr, n = inp.audio.sample_rate, inp.audio.num_samples
        x = inp.audio.float()
        if x.shape[1] == 1:
            x = np.repeat(x, 2, axis=1)
        elif x.shape[1] > 2:
            raise ValueError(f"{self.model_id}: {x.shape[1]} channels; separators take stereo")
        peak = float(np.abs(x).max())
        gain_db = separation.input_gain_db(inp.audio_meta.get("loudness"), peak, p["input_lufs"])
        g = 10 ** (gain_db / 20)
        x44 = separation.resample(x * g, sr, MODEL_RATE)

        work = Path(tempfile.mkdtemp(prefix="sep-", dir=shared_dir() / "cache"))
        try:
            raw, result = self.run_model(x44, work)
        finally:
            shutil.rmtree(work, ignore_errors=True)

        files, clipped, length_delta = {}, {}, {}
        unmapped = sorted(set(raw) - set(self.stem_map))
        if unmapped:
            raise ValueError(f"{self.model_id}: unmapped stems {unmapped}")
        for key, arr in sorted(raw.items()):
            name = self.stem_map[key]
            if name is None:
                continue
            assert name in STEM_NAMES, name
            length_delta[name] = int(arr.shape[0] - x44.shape[0])
            y = separation.resample(arr.astype(np.float64), MODEL_RATE, sr, n_out=n) / g
            clipped[name] = int(np.sum(np.abs(y) >= 1.0))
            write_flac16(out_dir / f"{name}.flac", y, sr)
            files[name] = f"{name}.flac"

        write_json(
            out_dir / "separation.json",
            {
                "separator": {
                    "model_filename": self.model_filename,
                    "weights_sha256": {
                        f.name: _sha256(f) for f in self.weight_files() if f.exists()
                    },
                    "input_lufs_target": p["input_lufs"],
                    "input_lufs_measured": (inp.audio_meta.get("loudness") or {}).get(
                        "integrated_lufs"
                    ),
                    "input_gain_db": gain_db,
                    "model_rate": MODEL_RATE,
                    "resampled": sr != MODEL_RATE,
                    "model_length_delta_samples": length_delta,
                    "clipped_samples": clipped,
                    "runner": result,
                }
            },
        )
        return files


@register
class HTDemucsFT(AudioSeparatorStems):
    key = "htdemucs_ft"
    model_filename = "htdemucs_ft.yaml"
    stem_map = {"vocals": "vocals", "drums": "drums", "bass": "bass", "other": "other"}
    info = BackendInfo(
        name="HT-Demucs fine-tuned (htdemucs_ft) via audio-separator 0.49.1",
        version="0.1.0",
        role="stems (vocals, drums, bass, other)",
        license="unverified",  # code MIT; weight licence disputed (research/notes/source_separation.md, 5)
        license_class="unverified",
        environment="shared/envs/audio-separator",
        measures_time=True,
        notes="Demucs is archived (2025-01-01). Weights from dl.fbaipublicfiles.com; an open "
        "Hugging Face thread asks whether their MIT tag is intended (MUSDB terms).",
    )

    def weight_files(self) -> list[Path]:
        d = model_dir()
        files = [d / self.model_filename]
        cfg = d / self.model_filename
        if cfg.exists():
            sigs = yaml.safe_load(cfg.read_text()).get("models", [])
            for sig in sigs:
                files += sorted(d.glob(f"{sig}-*.th"))
        return files


@register
class BSRoformerSW(AudioSeparatorStems):
    key = "bs_roformer_sw"
    model_filename = "BS-Roformer-SW.ckpt"
    stem_map = {
        "vocals": "vocals",
        "drums": "drums",
        "bass": "bass",
        "guitar": "guitar",
        "piano": "piano",
        "other": "other",
    }
    info = BackendInfo(
        name="BS-RoFormer SW (6 stems, by jarredou) via audio-separator 0.49.1",
        version="0.1.0",
        role="stems (vocals, drums, bass, guitar, piano, other)",
        license="unverified",  # community checkpoint; no licence stated where it is published
        license_class="unverified",
        environment="shared/envs/audio-separator",
        measures_time=True,
        weights_sha256="24e7d35ee9c64415673d3fd33e06a67cac2c103c5df6267ba1576459c775916e",
        notes="Mask-based band-split RoFormer, complex masks. Checkpoint listed by audio-separator "
        "as 'Roformer Model: BS Roformer SW by jarredou'; training data undisclosed.",
    )

    def weight_files(self) -> list[Path]:
        d = model_dir()
        return [d / self.model_filename, d / "BS-Roformer-SW.yaml"]
