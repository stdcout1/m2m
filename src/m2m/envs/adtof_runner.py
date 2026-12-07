"""ADTOF Frame_RNN activations, run inside shared/envs/adtof (torch, librosa, adtof-pytorch).

    python -I adtof_runner.py AUDIO.npy OUT.npy META.json [--threads 6]

AUDIO.npy: mono float32 at 44100 Hz (the core resamples, never this script). OUT.npy: float32
activations [frames, 5] at 100 frames per second, classes in the port's LABELS_5 order
(35 kick, 38 snare, 47 tom, 42 hihat, 49 cymbal). The spectrogram is the port's own
(adtof_pytorch.audio.AudioProcessor), fed with the array instead of a file so nothing is
decoded or resampled here. Weights load strictly: a missing key is an error (the port's
loader would leave it at random initialisation).
"""

import argparse
import hashlib
import json
from importlib.resources import files

import numpy as np
import torch
from adtof_pytorch import calculate_n_bins, create_frame_rnn_model
from adtof_pytorch.audio import create_adtof_processor

SAMPLE_RATE = 44100
FPS = 100


def load_weights(model, path):
    weights = torch.load(path, map_location="cpu", weights_only=True)
    weights = weights.get("model_weights", weights)
    for i, layer in enumerate(model.gru_layers):  # the port's alias map (fw/bw names)
        if hasattr(layer, "fw") and hasattr(layer, "bw"):
            p = f"gru_layers.{i}"
            for d, sfx in (("fw", ""), ("bw", "_reverse")):
                for name in ("weight_ih", "weight_hh", "bias_ih", "bias_hh"):
                    src, dst = f"{p}.{name}_l0{sfx}", f"{p}.{d}.{name}"
                    if src in weights and dst not in weights:
                        weights[dst] = weights[src]
    missing, _unexpected = model.load_state_dict(weights, strict=False)
    if missing:
        raise RuntimeError(f"weights are missing keys: {missing}")
    return model


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("audio")
    ap.add_argument("out")
    ap.add_argument("meta")
    ap.add_argument("--threads", type=int, default=6)
    a = ap.parse_args()
    torch.set_num_threads(a.threads)
    torch.manual_seed(0)

    x = np.load(a.audio).astype(np.float32)
    proc = create_adtof_processor(sample_rate=SAMPLE_RATE, fps=FPS)
    spec = proc.apply_filterbank(proc.compute_stft(x)).T[:, :, None].astype(np.float32)

    model = create_frame_rnn_model(calculate_n_bins())
    model.eval()
    wpath = str(files("adtof_pytorch") / "data" / "adtof_frame_rnn_pytorch_weights.pth")
    load_weights(model, wpath)
    with torch.no_grad():
        pred = model(torch.from_numpy(spec)[None]).numpy()[0]
    np.save(a.out, pred.astype(np.float32))
    with open(wpath, "rb") as f:
        wsha = hashlib.sha256(f.read()).hexdigest()
    meta = {
        "fps": FPS,
        "sample_rate": SAMPLE_RATE,
        "hop": proc.hop_length,
        "n_input_frames": int(spec.shape[0]),
        "n_output_frames": int(pred.shape[0]),
        "weights_sha256": wsha,
        "torch": torch.__version__,
        "threads": a.threads,
    }
    with open(a.meta, "w") as f:
        json.dump(meta, f)


if __name__ == "__main__":
    main()
