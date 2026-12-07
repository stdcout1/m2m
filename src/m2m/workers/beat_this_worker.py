"""Beat This! inference, run inside shared/envs/beat_this (not the core environment).

Called by m2m.backends.tempo_beat_this as
    <env>/bin/python -I beat_this_worker.py --audio canonical.flac --checkpoint final0.ckpt
        --out activations.npz [--threads 6] [--dbn]

Reads the canonical FLAC (lossless, so this is not a second decode of the MP3), averages
channels, resamples to 22050 Hz with soxr exactly as beat_this.inference.Audio2Frames does
(soxr's one-shot resample is delay-compensated: an impulse stays at the same time), and
writes the framewise logits plus the package's own "minimal" peak picking (and the madmom
DBN when --dbn is given and madmom is installed). Frame i of the logits is centred on
time i / fps seconds. No timing correction is applied here; the core measures the bias.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import resource
import time

import numpy as np


def madmom_provenance() -> dict | None:
    """madmom's version and, for a git install, the commit it was built from."""
    from importlib.metadata import PackageNotFoundError, distribution

    try:
        dist = distribution("madmom")
    except PackageNotFoundError:
        return None
    out = {"version": dist.version}
    direct = dist.read_text("direct_url.json")
    if direct:
        info = json.loads(direct)
        out["url"] = info.get("url")
        out["commit"] = info.get("vcs_info", {}).get("commit_id")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio", required=True)
    ap.add_argument("--checkpoint", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--threads", type=int, default=6)
    ap.add_argument("--dbn", action="store_true")
    a = ap.parse_args()

    import soundfile as sf
    import torch

    torch.set_num_threads(a.threads)
    torch.manual_seed(0)
    from importlib.metadata import version

    from beat_this.inference import Audio2Frames
    from beat_this.model.postprocessor import Postprocessor

    t0 = time.perf_counter()
    signal, sr = sf.read(a.audio, dtype="float64", always_2d=False)
    a2f = Audio2Frames(checkpoint_path=a.checkpoint, device="cpu", float16=False)
    beat_logits, downbeat_logits = a2f(signal, sr)
    beats, downbeats = Postprocessor("minimal", fps=50)(beat_logits, downbeat_logits)
    out = {
        "beat_logits": beat_logits.numpy().astype(np.float32),
        "downbeat_logits": downbeat_logits.numpy().astype(np.float32),
        "fps": np.array(50.0),
        "minimal_beats_s": np.asarray(beats, dtype=np.float64),
        "minimal_downbeats_s": np.asarray(downbeats, dtype=np.float64),
    }
    dbn_error = None
    if a.dbn:
        try:
            dbeats, ddown = Postprocessor("dbn", fps=50)(beat_logits, downbeat_logits)
            out["dbn_beats_s"] = np.asarray(dbeats, dtype=np.float64)
            out["dbn_downbeats_s"] = np.asarray(ddown, dtype=np.float64)
        except Exception as e:  # madmom missing or broken: report, do not guess
            dbn_error = repr(e)
    np.savez(a.out, **out)
    with open(a.checkpoint, "rb") as f:
        ckpt_sha = hashlib.sha256(f.read()).hexdigest()
    meta = {
        "beat_this_version": version("beat-this"),
        "torch_version": torch.__version__,
        "checkpoint_sha256": ckpt_sha,
        "input_sample_rate": int(sr),
        "n_frames": int(len(out["beat_logits"])),
        "threads": a.threads,
        "seconds": time.perf_counter() - t0,
        "peak_rss_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0,
        "dbn_error": dbn_error,
    }
    if a.dbn:
        meta["madmom"] = madmom_provenance()
    with open(a.out + ".json", "w") as f:
        json.dump(meta, f, indent=1, sort_keys=True)


if __name__ == "__main__":
    main()
