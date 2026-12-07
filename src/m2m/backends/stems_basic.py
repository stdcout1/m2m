"""Trivial stem backends: no separation, oracle (the true stems of a Tier A case)."""

from __future__ import annotations

import shutil
from pathlib import Path

from m2m.audio import read_pcm16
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
        version="0.1.0",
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
            if sr != inp.audio.sample_rate or pcm.shape[0] != inp.audio.num_samples:
                raise ValueError(f"true stem {src} is not aligned with the canonical audio")
            shutil.copyfile(src, out_dir / f"{name}.flac")
            out[name] = f"{name}.flac"
        return out
