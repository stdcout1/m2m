"""Runs one audio-separator model on one array. Executed by the shared/envs/audio-separator
interpreter, never imported by the core package (it needs torch and audio_separator).

    python -I audio_separator_run.py request.json

request.json: {"input_npy", "sample_rate", "model_filename", "model_dir", "output_dir",
"demucs_params", "mdxc_params", "threads", "seed"}. The input is float32 (frames, 2) at
`sample_rate` (44100: the adapter resamples). Writes <output_dir>/<stem>.npy (float32,
frames x 2) and <output_dir>/result.json.

Choices that matter for timing and repeatability (tracks/S-separation-timing.md):
- `separate_numpy`: no file decode, no librosa resampling, and no long-file chunk mode
  (which concatenates chunks without a crossfade). The models still split the track into
  segments internally, but blend them with overlap-add windows (Demucs: triangular,
  MDXC/RoFormer: Hamming).
- normalization_threshold=1.0, amplification_threshold=0: audio-separator otherwise
  peak-normalises every stem on its own, which breaks stem levels. The adapter checks peaks.
- Seeds: Demucs's test-time shifts draw offsets from Python's `random`; every RNG is seeded
  immediately before inference, and torch runs with a fixed thread count.
"""

from __future__ import annotations

import json
import logging
import random
import resource
import sys
import time
from importlib import metadata
from pathlib import Path

import numpy as np
import torch


def main(request_path: str) -> int:
    req = json.loads(Path(request_path).read_text())
    torch.set_num_threads(int(req.get("threads", 6)))
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True, warn_only=True)

    from audio_separator.separator import Separator

    out_dir = Path(req["output_dir"])
    out_dir.mkdir(parents=True, exist_ok=True)
    sep = Separator(
        log_level=logging.WARNING,
        model_file_dir=req["model_dir"],
        output_dir=str(out_dir),
        normalization_threshold=1.0,
        amplification_threshold=0.0,
        sample_rate=int(req["sample_rate"]),
        demucs_params=req["demucs_params"],
        mdxc_params=req["mdxc_params"],
    )
    t0 = time.perf_counter()
    sep.load_model(model_filename=req["model_filename"])
    t_load = time.perf_counter() - t0

    audio = np.load(req["input_npy"]).astype(np.float32)
    seed = int(req.get("seed", 0))
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    t0 = time.perf_counter()
    stems = sep.separate_numpy(audio, int(req["sample_rate"]))
    t_sep = time.perf_counter() - t0

    written = {}
    for name, arr in stems.items():
        key = str(name).strip().lower()
        np.save(out_dir / f"{key}.npy", np.ascontiguousarray(arr, dtype=np.float32))
        written[key] = {"source_name": str(name), "shape": list(arr.shape)}
    result = {
        "stems": written,
        "input_shape": list(audio.shape),
        "load_s": t_load,
        "separate_s": t_sep,
        "peak_rss_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0,
        "torch_threads": torch.get_num_threads(),
        "versions": {
            "audio-separator": metadata.version("audio-separator"),
            "torch": torch.__version__,
            "python": sys.version.split()[0],
        },
        "seed": seed,
    }
    (out_dir / "result.json").write_text(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
