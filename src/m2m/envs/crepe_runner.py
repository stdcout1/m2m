"""CREPE f0 and periodicity, run inside shared/envs/crepe (torchcrepe 0.0.24, MIT, weights bundled).

    python -I crepe_runner.py JOB.json OUT.json

JOB.json: {"inputs": {name: path to mono float32 .npy at 16 kHz}, "hop_length" (16 kHz samples),
"fmin", "fmax", "model" ("full" or "tiny"), "batch_size", "threads"}. The core resamples; this
script never decodes or resamples (torchcrepe would resample with resampy otherwise).
OUT.json: {"sr": 16000, "hop_length", "tracks": {name: {"f0": [Hz], "periodicity": [0..1]}}}.
Frame i is centred on input sample i * hop_length (torchcrepe pads half a window each side).
Decoding is torchcrepe's default Viterbi; voicing is left to the core.
"""

import argparse
import json

import numpy as np
import torch
import torchcrepe


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("job")
    ap.add_argument("out")
    a = ap.parse_args()
    job = json.load(open(a.job))
    torch.set_num_threads(int(job.get("threads", 6)))
    out = {"sr": 16000, "hop_length": job["hop_length"], "tracks": {}}
    for name, npy in sorted(job["inputs"].items()):
        x = torch.from_numpy(np.load(npy).astype(np.float32))[None, :]
        with torch.inference_mode():
            f0, per = torchcrepe.predict(
                x,
                16000,
                hop_length=job["hop_length"],
                fmin=job["fmin"],
                fmax=job["fmax"],
                model=job["model"],
                return_periodicity=True,
                batch_size=job["batch_size"],
                device="cpu",
                pad=True,
            )
        out["tracks"][name] = {
            "f0": [round(float(v), 3) for v in f0[0]],
            "periodicity": [round(float(v), 4) for v in per[0]],
        }
    with open(a.out, "w") as f:
        json.dump(out, f)


if __name__ == "__main__":
    main()
