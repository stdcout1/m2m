"""Trivial stem backends: no separation, oracle (the true stems of a Tier A case)."""

from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np

from m2m.audio import read_pcm16, write_flac16
from m2m.stages import STEM_NAMES, BackendInfo, StageInputs, StemsBackend, register


@register
class NoStems(StemsBackend):
    key = "none"
    info = BackendInfo(
        name="no separation",
        version="0.1.0",
        role="stems (mixture only)",
        license="MIT",
        license_class="permissive",
    )

    def separate(self, inp: StageInputs, out_dir: Path) -> dict[str, str]:
        return {}


@register
class OracleStems(StemsBackend):
    key = "oracle"
    uses_truth = True
    info = BackendInfo(
        name="ground truth stems",
        version="0.1.1",
        role="stems (oracle)",
        license="MIT",
        license_class="permissive",
    )

    def separate(self, inp: StageInputs, out_dir: Path) -> dict[str, str]:
        if inp.truth_dir is None:
            raise ValueError("stems.oracle needs ground truth (--truth)")
        out = {}
        for name in STEM_NAMES:
            src = inp.truth_dir / "stems" / f"{name}.flac"
            if not src.exists():
                continue
            pcm, sr = read_pcm16(src)
            n = inp.audio.num_samples
            if sr != inp.audio.sample_rate or abs(pcm.shape[0] - n) > MP3_END_SLACK:
                raise ValueError(f"true stem {src} is not aligned with the canonical audio")
            if pcm.shape[0] == n:
                shutil.copyfile(src, out_dir / f"{name}.flac")
            else:
                write_flac16(out_dir / f"{name}.flac", fit_length(pcm, n), sr)
            out[name] = f"{name}.flac"
        return out


# An MP3 decode can end a few samples away from the original's length: Tier A song_34's MP3s
# decode 10 samples longer than its FLAC, with the start aligned (0 samples of lag). Stage 0's
# gapless decode aligns the start, so a true stem is fitted to the canonical length at its end.
# More than one MP3 frame of difference is a misalignment, not padding.
MP3_END_SLACK = 1152


def fit_length(pcm: np.ndarray, n: int) -> np.ndarray:
    """Trim the end, or pad it with silence, to n samples; the start never moves."""
    if pcm.shape[0] >= n:
        return pcm[:n]
    return np.pad(pcm, ((0, n - pcm.shape[0]),) + ((0, 0),) * (pcm.ndim - 1))
