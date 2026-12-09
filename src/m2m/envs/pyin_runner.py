"""pYIN f0 and voicing, run inside shared/envs/basic_pitch (librosa 0.11, already installed there
as a dependency of basic-pitch; no new environment).

    python -I pyin_runner.py JOB.json OUT.json

JOB.json: {"inputs": {name: path to mono float32 .npy}, "sr", "frame_length", "hop_length",
"fmin", "fmax"}. The core resamples; this script never decodes or resamples.
OUT.json: {"sr", "hop_length", "tracks": {name: {"f0": [Hz or 0], "voiced": [0/1],
"prob": [voicing probability]}}}. Frame i is centred on input sample i * hop_length
(librosa's center=True).
"""

import argparse
import json

import librosa
import numpy as np


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("job")
    ap.add_argument("out")
    a = ap.parse_args()
    job = json.load(open(a.job))
    out = {"sr": job["sr"], "hop_length": job["hop_length"], "tracks": {}}
    for name, npy in sorted(job["inputs"].items()):
        x = np.load(npy).astype(np.float32)
        f0, voiced, prob = librosa.pyin(
            x,
            fmin=job["fmin"],
            fmax=job["fmax"],
            sr=job["sr"],
            frame_length=job["frame_length"],
            hop_length=job["hop_length"],
            center=True,
        )
        out["tracks"][name] = {
            "f0": [round(float(v), 3) if np.isfinite(v) else 0.0 for v in f0],
            "voiced": [int(v) for v in voiced],
            "prob": [round(float(v), 4) for v in prob],
        }
    with open(a.out, "w") as f:
        json.dump(out, f)


if __name__ == "__main__":
    main()
