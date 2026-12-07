"""Canonical audio I/O.

The canonical FLAC written by stage 0 is the only time origin. Read it here, exactly: 16-bit
integers in, no resampling, no channel tricks. A backend that needs another rate or mono
derives it from these samples and must have its bias measured (handoff, rule 2).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import soundfile as sf

from m2m.jsonio import sha256_bytes


@dataclass(frozen=True)
class CanonicalAudio:
    path: Path
    pcm: np.ndarray  # int16, shape (num_samples, channels)
    sample_rate: int

    @property
    def num_samples(self) -> int:
        return int(self.pcm.shape[0])

    @property
    def channels(self) -> int:
        return int(self.pcm.shape[1])

    @property
    def duration_s(self) -> float:
        return self.num_samples / self.sample_rate

    def mono(self) -> np.ndarray:
        """float64 mono mixdown in [-1, 1): the mean of the channels. Sample-aligned."""
        return self.pcm.astype(np.float64).mean(axis=1) / 32768.0

    def float(self) -> np.ndarray:
        """float64 (num_samples, channels) in [-1, 1)."""
        return self.pcm.astype(np.float64) / 32768.0


def read_pcm16(path: str | Path) -> tuple[np.ndarray, int]:
    pcm, sr = sf.read(str(path), dtype="int16", always_2d=True)
    return np.ascontiguousarray(pcm), int(sr)


def load(path: str | Path) -> CanonicalAudio:
    pcm, sr = read_pcm16(path)
    return CanonicalAudio(Path(path), pcm, sr)


def pcm_sha256(pcm: np.ndarray) -> str:
    """SHA-256 of interleaved signed 16-bit little-endian samples (FORMAT.md, `audio`)."""
    data = np.ascontiguousarray(pcm, dtype="<i2")
    return sha256_bytes(data.tobytes())


def write_flac16(path: str | Path, data: np.ndarray, sample_rate: int) -> None:
    """Write float data in [-1, 1] (or int16) as 16-bit FLAC. Round to nearest, no dither."""
    if data.dtype != np.int16:
        data = np.round(np.clip(data, -1.0, 32767 / 32768) * 32768.0).astype(np.int16)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(path), data, sample_rate, format="FLAC", subtype="PCM_16")
