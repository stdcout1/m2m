"""SongFormer inference, run inside shared/envs/songformer (not the core environment).

Called by m2m.backends.structure_songformer as
    <env>/bin/python -I songformer_worker.py --audio canonical.flac --model-dir DIR
        --out songformer.json [--threads 6]

Reads the canonical FLAC (lossless; not a second decode of the MP3), averages channels and
resamples to SongFormer's 24 kHz with soxr HQ, which is what the model's own
librosa.load(sr=24000) path uses. The model returns segments (start, end, label) after its
own post-processing; they are written as is. Boundaries are snapped to bar lines by the
core, so frame-centre and resampler delays (milliseconds) are irrelevant at that scale.
"""

from __future__ import annotations

import argparse
import json
import os
import resource
import sys
import time

import numpy as np


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio", required=True)
    ap.add_argument("--model-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--threads", type=int, default=6)
    a = ap.parse_args()

    import scipy

    scipy.inf = np.inf  # msaf (imported by SongFormer's model.py) still uses scipy.inf
    import soundfile as sf
    import soxr
    import torch

    torch.set_num_threads(a.threads)
    torch.manual_seed(0)
    np.random.seed(0)
    model_dir = os.path.abspath(a.model_dir)
    sys.path.insert(0, model_dir)
    os.environ["SONGFORMER_LOCAL_DIR"] = model_dir
    from importlib.metadata import version

    from transformers import AutoModel

    t0 = time.perf_counter()
    signal, sr = sf.read(a.audio, dtype="float64", always_2d=True)
    mono = signal.mean(axis=1)
    x = soxr.resample(mono, sr, 24000, quality="HQ").astype(np.float32)
    model = AutoModel.from_pretrained(model_dir, trust_remote_code=True, low_cpu_mem_usage=False)
    model.eval()
    t_load = time.perf_counter() - t0
    with torch.inference_mode():
        segments = model(x)
    out = {
        "segments": [
            {"start": float(s["start"]), "end": float(s["end"]), "label": str(s["label"])}
            for s in segments
        ],
        "input_sample_rate": sr,
        "model_sample_rate": 24000,
        "duration_s": len(mono) / sr,
        "load_s": t_load,
        "total_s": time.perf_counter() - t0,
        "threads": a.threads,
        "peak_rss_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0,
        "versions": {p: version(p) for p in ("torch", "transformers", "muq", "soxr")},
    }
    with open(a.out, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)


if __name__ == "__main__":
    main()
