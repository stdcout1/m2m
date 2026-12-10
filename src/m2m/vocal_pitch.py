"""Vocal pitch lines for a microphone (m2m-beatmap 1.1, track G): the vocal stem's F0 contour
and the phrases it falls into.

A singer playing into a microphone is judged on pitch and timing, so a package carries what
the voice measurably did, besides the button maps (`vocals.<tier>`): one frame every few ms
with its pitch (fractional MIDI), whether it is voiced, and the tracker's confidence. This
module measures the contour; m2m.beatmap.export writes it (`pitch/vocals.json`).

Trackers, each in its own environment like every heavy backend (`TRACKERS`):
- `pitch.pyin`: pYIN (Mauch and Dixon, ICASSP 2014) from librosa 0.11 (ISC), run in
  shared/envs/basic_pitch (already the default profile's). The stem is decimated by an integer
  factor to about 22 kHz (scipy's zero-phase polyphase filter), so every frame centre is a
  whole canonical sample: hop 256 analysis samples is 512 canonical ones at 44.1 or 48 kHz.
  Frames of 1024 analysis samples (46 ms), half librosa's default, follow vibrato.
- `pitch.crepe`: CREPE "tiny" (Kim et al., ICASSP 2018) through torchcrepe 0.0.24 (MIT, the
  weights ship in the package), run in shared/envs/crepe: 16 kHz, a 10 ms hop, Viterbi
  decoding; voiced where the periodicity, median-filtered over 3 frames, is at least 0.21
  (torchcrepe's documented threshold).

Both then share one gate: a frame is unvoiced where the stem is more than `rms_floor_db` under
its loudest frame (a separated stem's bleed) or more than `local_floor_db` under the loudest
frame within `local_s` seconds (reverb tails, backing vocals under the lead), and voiced runs
shorter than `min_run_ms` are dropped. docs/tracks/G.md ("Vocals for a microphone") compares the two on synthetic singing
with an exact F0 and on RWC-P's hand-corrected F0 over separated stems: CREPE tiny is the
default (`DEFAULT_TRACKER`).

Time (invariants 1 and 5). A frame's sample is the centre of its analysis window on the
canonical timebase minus the tracker's calibrated bias (calibration/pitch.<key>.json, from
scripts/g_pitch_eval.py: the lag that best aligns the tracker's contour with an exact one).
Frames are never interpolated, smoothed or moved one by one.

Phrases. Voiced runs closer than `gap_ms` belong to one phrase; a phrase with less than
`min_voiced_ms` voiced is dropped (bleed). A phrase starts at its first voiced frame and ends
at its last; its contour is every frame between, voiced or not.
"""

from __future__ import annotations

import os
import subprocess
import tempfile
from dataclasses import dataclass
from math import gcd
from pathlib import Path

import numpy as np
from scipy.ndimage import maximum_filter1d, median_filter
from scipy.signal import resample_poly

from m2m.jsonio import read_json, sha256_file, sha256_json, write_json
from m2m.paths import shared_dir
from m2m.stages import BackendInfo, calibration_path, load_bias

ENVS_CODE = Path(__file__).resolve().parent / "envs"
VERSION = "0.2.0"  # 0.2.0: the local loudness floor, phrases joined across 250 ms

TRACKERS = {
    "pyin": BackendInfo(
        name="pYIN (librosa 0.11)",
        version=VERSION,
        role="F0 contour (pitch lines) of the vocal stem for microphone play; beatmap export only",
        license="ISC",
        license_class="permissive",
        environment="shared/envs/basic_pitch",
        measures_time=True,
        notes="librosa.pyin, licence from librosa's LICENSE.md (ISC)",
    ),
    "crepe": BackendInfo(
        name="CREPE tiny (torchcrepe 0.0.24)",
        version=VERSION,
        role="F0 contour (pitch lines) of the vocal stem for microphone play; beatmap export only",
        license="MIT",
        license_class="permissive",
        environment="shared/envs/crepe",
        measures_time=True,
        notes="torchcrepe's LICENSE (MIT) covers the bundled weights (assets/tiny.pth)",
    ),
}
# CREPE tiny: more accurate than pYIN on real separated singing (RWC-P against AIST, 30
# excerpts: raw pitch accuracy 0.881 vs 0.841, +0.040 [+0.023, +0.057]; voicing tied) at a
# similar cost; both permissive. Its bias varies with pitch on synthetic singing (unstable,
# reported); docs/tracks/G.md, "Vocals for a microphone".
DEFAULT_TRACKER = "crepe"
CALIBRATE = "python scripts/g_pitch_eval.py calibrate"
ENV_SETUP = {
    "pyin": "shared/envs/basic_pitch (handoff.md, Backend environments)",
    "crepe": "uv venv --python 3.11 shared/envs/crepe && uv pip install --python "
    "shared/envs/crepe/bin/python --index-url https://download.pytorch.org/whl/cpu "
    "--extra-index-url https://pypi.org/simple --index-strategy unsafe-best-match "
    "torch==2.15.0+cpu torchcrepe==0.0.24",
}

PARAMS = {
    "pyin": {"target_sr": 22050, "hop": 256, "frame_length": 1024, "fmin": 65.0, "fmax": 1100.0},
    "crepe": {
        "hop": 160,
        "fmin": 65.0,
        "fmax": 1100.0,
        "model": "tiny",
        "batch_size": 512,
        "threshold": 0.21,
        "median_frames": 3,
    },
}
# Chosen on RWC-P against AIST (scripts/g_pitch_eval.py gates; docs/tracks/G.md): the local
# floor cuts reverb tails and backing vocals far under the singing around them (voicing false
# alarm 0.51 -> 0.19, recall 0.955 -> 0.946), measuring a quiet verse against itself rather
# than against the loudest chorus; 15 dB costs recall and pitch accuracy.
GATE = {"rms_floor_db": 45.0, "local_s": 5.0, "local_floor_db": 20.0, "min_run_ms": 50.0}
# 250 ms: as many phrases as AIST's lead gives by the same rule (339 against 362 on RWC-P),
# starts within 150 ms of AIST's for 82 % of them (lyric-line sized, about 3.7 s).
PHRASE = {"gap_ms": 250.0, "min_voiced_ms": 150.0}


def model_id(tracker: str) -> str:
    return f"pitch.{tracker}"


def env_python(tracker: str) -> Path:
    name = {"pyin": "basic_pitch", "crepe": "crepe"}[tracker]
    return shared_dir() / "envs" / name / "bin" / "python"


@dataclass
class Contour:
    """Frames on a fixed hop of the canonical timebase."""

    tracker: str
    sample_rate: int
    hop: int  # canonical samples between frames
    first: int  # canonical sample of frame 0 (window centre minus the bias)
    f0_hz: np.ndarray  # 0 where unvoiced
    voiced: np.ndarray  # bool
    confidence: np.ndarray  # voicing probability (pYIN) or periodicity (CREPE), 0..1
    bias_ms: float
    bias_status: str

    @property
    def samples(self) -> np.ndarray:
        return self.first + self.hop * np.arange(len(self.f0_hz), dtype=np.int64)

    @property
    def midi(self) -> np.ndarray:
        """Fractional MIDI pitch, NaN where unvoiced."""
        f = np.where(self.voiced & (self.f0_hz > 0), self.f0_hz, np.nan)
        return 69.0 + 12.0 * np.log2(f / 440.0)


def hz_to_midi(f: np.ndarray) -> np.ndarray:
    f = np.asarray(f, dtype=np.float64)
    return np.where(f > 0, 69.0 + 12.0 * np.log2(np.maximum(f, 1e-9) / 440.0), np.nan)


def _mono(pcm: np.ndarray) -> np.ndarray:
    x = np.asarray(pcm)
    if x.ndim == 2:
        x = x.astype(np.float64).mean(axis=1)
    x = x.astype(np.float64)
    return x / 32768.0 if np.issubdtype(np.asarray(pcm).dtype, np.integer) else x


def _run(tracker: str, runner: str, job: dict, tmp: Path) -> dict:
    py = env_python(tracker)
    if not py.exists():
        raise FileNotFoundError(f"{py} missing: create it with {ENV_SETUP[tracker]}")
    write_json(tmp / "job.json", job)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTHON", "VIRTUAL_ENV"))}
    env["OMP_NUM_THREADS"] = env["NUMBA_NUM_THREADS"] = env["MKL_NUM_THREADS"] = "6"
    try:
        subprocess.run(
            [str(py), "-I", str(ENVS_CODE / runner), str(tmp / "job.json"), str(tmp / "out.json")],
            check=True,
            capture_output=True,
            text=True,
            env=env,
        )
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"{runner} failed: {e.stderr[-2000:]}") from None
    return read_json(tmp / "out.json")


def _raw(
    tracker: str, x: np.ndarray, sr: int, params: dict
) -> tuple[int, np.ndarray, np.ndarray, np.ndarray]:
    """(canonical hop, f0 Hz, voiced, confidence) with frame i centred on canonical i * hop."""
    with tempfile.TemporaryDirectory(prefix="m2m-pitch-") as d:
        tmp = Path(d)
        if tracker == "pyin":
            q = max(1, round(sr / params["target_sr"]))
            if sr % q:
                q = 1
            y = resample_poly(x, 1, q) if q > 1 else x
            np.save(tmp / "x.npy", y.astype(np.float32))
            job = {
                "inputs": {"x": str(tmp / "x.npy")},
                "sr": sr // q,
                "frame_length": params["frame_length"],
                "hop_length": params["hop"],
                "fmin": params["fmin"],
                "fmax": params["fmax"],
            }
            t = _run(tracker, "pyin_runner.py", job, tmp)["tracks"]["x"]
            f0 = np.array(t["f0"], dtype=np.float64)
            return (
                params["hop"] * q,
                f0,
                np.array(t["voiced"], dtype=bool) & (f0 > 0),
                np.array(t["prob"], dtype=np.float64),
            )
        if tracker == "crepe":
            hop = params["hop"] * sr / 16000
            if hop != int(hop):
                raise ValueError(
                    f"crepe: a {params['hop']}-sample hop at 16 kHz is no whole number of samples at {sr} Hz"
                )
            g = gcd(16000, sr)
            y = resample_poly(x, 16000 // g, sr // g)
            np.save(tmp / "x.npy", y.astype(np.float32))
            job = {
                "inputs": {"x": str(tmp / "x.npy")},
                "hop_length": params["hop"],
                "fmin": params["fmin"],
                "fmax": params["fmax"],
                "model": params["model"],
                "batch_size": params["batch_size"],
                "threads": 6,
            }
            t = _run(tracker, "crepe_runner.py", job, tmp)["tracks"]["x"]
            f0 = np.array(t["f0"], dtype=np.float64)
            per = np.array(t["periodicity"], dtype=np.float64)
            k = params["median_frames"]
            smooth = median_filter(per, size=k, mode="nearest") if k > 1 else per
            return int(hop), f0, (smooth >= params["threshold"]) & (f0 > 0), per
    raise ValueError(f"unknown pitch tracker {tracker!r}; known: {sorted(TRACKERS)}")


def _frame_db(x: np.ndarray, hop: int, n: int) -> np.ndarray:
    """Level (dB) of n frames: mean power over two hops centred on each frame."""
    win = 2 * hop
    pad = np.concatenate([np.zeros(win // 2), x, np.zeros(win)])
    idx = np.arange(n) * hop  # frame i's window starts at its centre - win/2 in padded coordinates
    sq = np.concatenate([[0.0], np.cumsum(pad**2)])
    energy = (sq[np.minimum(idx + win, len(pad))] - sq[np.minimum(idx, len(pad))]) / win
    return 10 * np.log10(np.maximum(energy, 1e-20))


def _gate(x: np.ndarray, hop: int, voiced: np.ndarray, sr: int, gate: dict) -> np.ndarray:
    """Unvoice frames far under the stem's loudest frame, then voiced runs that are too short."""
    return _gate_db(_frame_db(x, hop, len(voiced)), hop, voiced, sr, gate)


def _gate_db(db: np.ndarray, hop: int, voiced: np.ndarray, sr: int, gate: dict) -> np.ndarray:
    n = len(voiced)
    v = voiced & (db >= db.max() - gate["rms_floor_db"])
    if gate.get("local_s"):  # also under the loudest frame within +-local_s (song dynamics kept)
        size = 2 * round(gate["local_s"] * sr / hop) + 1
        v &= db >= maximum_filter1d(db, size=size, mode="nearest") - gate["local_floor_db"]
    min_run = max(1, round(gate["min_run_ms"] * sr / 1000 / hop))
    i = 0
    while i < n:
        if not v[i]:
            i += 1
            continue
        j = i
        while j < n and v[j]:
            j += 1
        if j - i < min_run:
            v[i:j] = False
        i = j
    return v


def track(
    pcm: np.ndarray,
    sr: int,
    tracker: str = DEFAULT_TRACKER,
    params: dict | None = None,
    gate: dict | None = None,
    bias_ms: float | None = None,
) -> Contour:
    """The contour of one stem (PCM int16 frames x channels, or float mono). `bias_ms` None:
    the tracker's calibrated bias (0 when missing, and `bias_status` says so)."""
    if tracker not in TRACKERS:
        raise ValueError(f"unknown pitch tracker {tracker!r}; known: {sorted(TRACKERS)}")
    params = {**PARAMS[tracker], **(params or {})}
    gate = {**GATE, **(gate or {})}
    x = _mono(pcm)
    hop, f0, voiced, conf = _raw(tracker, x, sr, params)
    voiced = _gate(x, hop, voiced, sr, gate)
    if bias_ms is None:
        b = load_bias(model_id(tracker), TRACKERS[tracker].version)
        bias_ms, status = b.bias_ms, b.status
    else:
        status = "given"
    first = -round(bias_ms * sr / 1000)
    return Contour(
        tracker=tracker,
        sample_rate=sr,
        hop=hop,
        first=first,
        f0_hz=np.where(voiced, f0, 0.0),
        voiced=voiced,
        confidence=np.clip(conf, 0.0, 1.0),
        bias_ms=float(bias_ms),
        bias_status=status,
    )


def cache_key(stem_sha256: str, tracker: str) -> str:
    return sha256_json(
        {
            "stem": stem_sha256,
            "tracker": tracker,
            "version": TRACKERS[tracker].version,
            "params": PARAMS[tracker],
            "gate": GATE,
            "code": sha256_file(Path(__file__)),
            "runner": sha256_file(
                ENVS_CODE / ("pyin_runner.py" if tracker == "pyin" else "crepe_runner.py")
            ),
            "bias": load_bias(model_id(tracker), TRACKERS[tracker].version).bias_ms,
        }
    )[:16]


def track_file(
    stem: Path, tracker: str = DEFAULT_TRACKER, cache_dir: Path | None = None
) -> Contour:
    """`track` on a stem file, cached by content in `cache_dir` (default shared/cache/pitch)."""
    from m2m import audio as audio_io

    cache_dir = Path(cache_dir) if cache_dir else shared_dir() / "cache" / "pitch"
    key = cache_key(sha256_file(stem), tracker)
    path = cache_dir / f"{key}.json"
    if path.exists():
        try:
            return _load(read_json(path))
        except (KeyError, ValueError, TypeError):
            pass  # unreadable cache entry (a power cut): recompute
    pcm, sr = audio_io.read_pcm16(stem)
    c = track(pcm, sr, tracker)
    cache_dir.mkdir(parents=True, exist_ok=True)
    write_json(path, _dump(c))
    return c


def _dump(c: Contour) -> dict:
    return {
        "tracker": c.tracker,
        "sample_rate": c.sample_rate,
        "hop": c.hop,
        "first": c.first,
        "f0_hz": [round(float(v), 3) for v in c.f0_hz],
        "voiced": [int(v) for v in c.voiced],
        "confidence": [round(float(v), 4) for v in c.confidence],
        "bias_ms": c.bias_ms,
        "bias_status": c.bias_status,
    }


def _load(d: dict) -> Contour:
    return Contour(
        tracker=d["tracker"],
        sample_rate=int(d["sample_rate"]),
        hop=int(d["hop"]),
        first=int(d["first"]),
        f0_hz=np.array(d["f0_hz"], dtype=np.float64),
        voiced=np.array(d["voiced"], dtype=bool),
        confidence=np.array(d["confidence"], dtype=np.float64),
        bias_ms=float(d["bias_ms"]),
        bias_status=d["bias_status"],
    )


@dataclass
class Phrase:
    first: int  # frame index of the first voiced frame
    last: int  # frame index of the last voiced frame (inclusive)


def phrases(
    c: Contour, gap_ms: float | None = None, min_voiced_ms: float | None = None
) -> list[Phrase]:
    gap_ms = PHRASE["gap_ms"] if gap_ms is None else gap_ms
    min_voiced_ms = PHRASE["min_voiced_ms"] if min_voiced_ms is None else min_voiced_ms
    frame_ms = c.hop * 1000 / c.sample_rate
    idx = np.flatnonzero(c.voiced)
    out: list[Phrase] = []
    if not len(idx):
        return out
    start = prev = int(idx[0])
    for i in map(int, idx[1:]):
        if (i - prev) * frame_ms >= gap_ms:
            out.append(Phrase(start, prev))
            start = i
        prev = i
    out.append(Phrase(start, prev))
    return [p for p in out if c.voiced[p.first : p.last + 1].sum() * frame_ms >= min_voiced_ms]


def bias_record(tracker: str) -> dict | None:
    p = calibration_path(model_id(tracker))
    return read_json(p) if p.exists() else None
