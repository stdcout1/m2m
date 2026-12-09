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

Optional `"context_frames": K` (track SPLIT, m2m.backends.events_split_notes): the output then
also holds, per input, `context[name]`: one entry per note, in the order of `notes[name]`, with
the activations of frames u-K..u+K around the note's start frame u (indices clipped to the
output) at the pitch bins p-1, p, p+1 (0 outside the 88 keys): `samples` (each frame's input
sample, the same geometry as the note times), `onset` (the model's onset posteriorgram),
`inferred` (the onset matrix the note picker used: basic-pitch's get_infered_onsets) and
`frame` (the note posteriorgram), each a list of 2K+1 rows of 3 values. Without the key the
output is unchanged.
"""

import argparse
import json
from importlib.resources import files

import numpy as np
from basic_pitch.constants import AUDIO_N_SAMPLES, AUDIO_SAMPLE_RATE, FFT_HOP
from basic_pitch.inference import Model
from basic_pitch.note_creation import get_infered_onsets, output_to_notes_polyphonic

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


def context(mats, keep, u, pitch, k):
    """Activations of frames u-k..u+k (clipped) at pitch bins p-1, p, p+1 (module docstring)."""
    n = mats["onset"].shape[0]
    idx = np.clip(np.arange(u - k, u + k + 1), 0, n - 1)
    f = int(pitch) - 21
    out = {"samples": [int(s) for s in frame_sample(idx, keep)]}
    for name, m in mats.items():
        rows = np.zeros((len(idx), 3))
        for c, b in enumerate((f - 1, f, f + 1)):
            if 0 <= b < m.shape[1]:
                rows[:, c] = m[idx, b]
        out[name] = [[round(float(v), 6) for v in r] for r in rows]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("job")
    ap.add_argument("out")
    a = ap.parse_args()
    job = json.load(open(a.job))
    path = str(files("basic_pitch") / "saved_models" / "icassp_2022" / "nmp.onnx")
    model = Model(path)
    min_len = max(1, int(round(job["min_note_ms"] / 1000 * AUDIO_SAMPLE_RATE / FFT_HOP)))
    ctx_k = int(job.get("context_frames", 0))
    result = {"model": "icassp_2022/nmp.onnx", "sample_rate": AUDIO_SAMPLE_RATE, "notes": {}}
    if ctx_k:
        result["context"] = {}
    for name, npy in sorted(job["inputs"].items()):
        x = np.load(npy)
        frames, onsets, keep = infer(model, x)
        n = len(x)
        mats = None
        if ctx_k:
            mats = {
                "onset": onsets,
                "inferred": get_infered_onsets(onsets, frames),
                "frame": frames,
            }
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
        ctx = []
        for start, end, pitch, amp in notes:
            s, e = frame_sample(start, keep), frame_sample(end, keep)
            if 0 <= s < n:
                peak = float(onsets[start, int(pitch) - 21]) if 0 <= int(pitch) - 21 < 88 else amp
                rows.append([int(s), int(max(e, s)), int(pitch), float(amp), peak])
                if mats is not None:
                    ctx.append(context(mats, keep, int(start), pitch, ctx_k))
        order = sorted(range(len(rows)), key=lambda i: rows[i])
        result["notes"][name] = [rows[i] for i in order]
        if mats is not None:
            result["context"][name] = [ctx[i] for i in order]
    with open(a.out, "w") as f:
        json.dump(result, f)


if __name__ == "__main__":
    main()
