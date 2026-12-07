"""Basic Pitch notes, run inside shared/envs/basic_pitch (basic-pitch 0.4.0, onnxruntime).

    python -I basic_pitch_runner.py JOB.json OUT.json

JOB.json: {"inputs": {name: path to mono float32 .npy at 22050 Hz}, "onset_threshold",
"frame_threshold", "min_note_ms", "melodia_trick"}. The core resamples; this script never
decodes or resamples.

Times are computed here from the exact window geometry, not with
basic_pitch.note_creation.model_frames_to_time, whose per-window correction is approximate
(a fixed 0.0018 s and a 172-frame window count where the unwrapped output keeps 142 frames per
window), which produces a sawtooth timing error across each 1.64 s window. Unwrapped frame u
lies in window w = u // KEEP at local frame j = u % KEEP + OLAP, i.e. at input sample
w * HOP - PAD + j * FFT_HOP of the unpadded audio (before the model's own frame-centre
convention, which the calibration harness measures).
"""

import argparse
import json
from importlib.resources import files

import numpy as np
from basic_pitch.constants import AUDIO_N_SAMPLES, AUDIO_SAMPLE_RATE, FFT_HOP
from basic_pitch.inference import Model
from basic_pitch.note_creation import output_to_notes_polyphonic

N_OVERLAP_FRAMES = 30  # as basic_pitch.inference.run_inference
OVERLAP = N_OVERLAP_FRAMES * FFT_HOP
HOP = AUDIO_N_SAMPLES - OVERLAP
PAD = OVERLAP // 2
OLAP = N_OVERLAP_FRAMES // 2


def infer(model, x):
    padded = np.concatenate([np.zeros(PAD, dtype=np.float32), x.astype(np.float32)])
    out = {"note": [], "onset": []}
    for i in range(0, len(padded), HOP):
        w = padded[i : i + AUDIO_N_SAMPLES]
        if len(w) < AUDIO_N_SAMPLES:
            w = np.pad(w, (0, AUDIO_N_SAMPLES - len(w)))
        pred = model.predict(w[None, :, None])
        for k in out:
            out[k].append(pred[k][0, OLAP:-OLAP, :])
    keep = out["note"][0].shape[0]
    frames = np.concatenate(out["note"])
    onsets = np.concatenate(out["onset"])
    return frames, onsets, keep


def frame_sample(u, keep):
    w, j = np.divmod(np.asarray(u), keep)
    return w * HOP - PAD + (j + OLAP) * FFT_HOP


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("job")
    ap.add_argument("out")
    a = ap.parse_args()
    job = json.load(open(a.job))
    path = str(files("basic_pitch") / "saved_models" / "icassp_2022" / "nmp.onnx")
    model = Model(path)
    min_len = max(1, int(round(job["min_note_ms"] / 1000 * AUDIO_SAMPLE_RATE / FFT_HOP)))
    result = {"model": "icassp_2022/nmp.onnx", "sample_rate": AUDIO_SAMPLE_RATE, "notes": {}}
    for name, npy in sorted(job["inputs"].items()):
        x = np.load(npy)
        frames, onsets, keep = infer(model, x)
        n = len(x)
        notes = output_to_notes_polyphonic(
            frames,
            onsets,
            onset_thresh=job["onset_threshold"],
            frame_thresh=job["frame_threshold"],
            min_note_len=min_len,
            infer_onsets=True,
            max_freq=None,
            min_freq=None,
            melodia_trick=job["melodia_trick"],
        )
        rows = []
        for start, end, pitch, amp in notes:
            s, e = frame_sample(start, keep), frame_sample(end, keep)
            if 0 <= s < n:
                peak = float(onsets[start, int(pitch) - 21]) if 0 <= int(pitch) - 21 < 88 else amp
                rows.append([int(s), int(max(e, s)), int(pitch), float(amp), peak])
        rows.sort()
        result["notes"][name] = rows
    with open(a.out, "w") as f:
        json.dump(result, f)


if __name__ == "__main__":
    main()
