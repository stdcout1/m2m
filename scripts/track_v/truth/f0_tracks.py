"""Track V truth: pYIN F0 tracks for note segmentation (hints only; no time comes from them).

Runs in the vocal_ref environment (librosa 0.11.0, ISC), isolated, paths as arguments:

    shared/envs/vocal_ref/bin/python -I scripts/track_v/truth/f0_tracks.py OUT_DIR [HOP] WAV [WAV ...]

Writes OUT_DIR/<wav stem>.npz with `f0` (Hz, NaN unvoiced), `voiced_prob`, `hop` (samples)
and `sr`: pYIN (Mauch and Dixon, ICASSP 2014) at a HOP-sample hop (default 220: 5 ms at 44.1 kHz),
2048-sample centred frames, 60 to 1100 Hz.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np


def main() -> None:
    import librosa
    import soundfile as sf

    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    hop = int(sys.argv[2]) if sys.argv[2].isdigit() else 220
    files = sys.argv[3:] if sys.argv[2].isdigit() else sys.argv[2:]
    for w in files:
        dst = out / (Path(w).stem + ".npz")
        if dst.exists():
            continue
        x, sr = sf.read(w, dtype="float64", always_2d=True)
        x = x.mean(axis=1)
        f0, _vflag, vprob = librosa.pyin(
            x, fmin=60.0, fmax=1100.0, sr=sr, frame_length=2048, hop_length=hop, center=True
        )
        np.savez(dst, f0=f0, voiced_prob=vprob, hop=hop, sr=sr)
        print(f"{dst.name}: {len(f0)} frames", flush=True)


if __name__ == "__main__":
    main()
