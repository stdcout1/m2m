"""Track T tempo backends built on Beat This! (tracks/T-tempo-sync.md).

Beat This! (Foscarin, Schlüter, Widmer, ISMIR 2024; `beat-this` on PyPI) runs in its own
environment, shared/envs/beat_this, through m2m/workers/beat_this_worker.py; this module
is the thin core-side adapter. The worker returns framewise beat and downbeat logits at
50 fps plus the package's own peak picking; everything after that (beat indices, the
piecewise fit, envelope refinement, simple-BPM test, metre and beat 0) is m2m.tempofit.

Variants (each its own key, so each has its own calibration file):

| key | beats from | envelope refinement | simple BPM | downbeat evidence |
|---|---|---|---|---|
| beat_this | minimal peaks (50 fps) | yes (mixture) | yes | model + accent |
| beat_this_lsq | minimal peaks | no | no | model + accent |
| beat_this_subframe | logit peaks, parabolic sub-frame | yes | yes | model + accent |
| beat_this_subframe_lsq | logit peaks, parabolic sub-frame | no | no | model + accent |
| beat_this_nosnap | minimal peaks | yes | no | model + accent |
| beat_this_noaccent | minimal peaks | yes | yes | model only |
| beat_this_drums | minimal peaks | yes, on the drum stem | yes | model + accent |
| beat_this_dbn | madmom DBN (beats and bars decoded jointly) | yes | yes | DBN bar lines + accent |

Licences: beat-this code is MIT (its PyPI metadata and repository). Its README states no
separate licence for the checkpoints, which are served from cloud.cp.jku.at, so the
weights are recorded as unverified. The DBN variant also runs madmom (installed from git,
MADMOM_PIN): its source code is BSD; its data and model files are CC BY-NC-SA 4.0, and the
DBN uses none of them (madmom's LICENSE file).
"""

from __future__ import annotations

import contextlib
import fcntl
import hashlib
import json
import os
import subprocess
import urllib.request
from fractions import Fraction
from pathlib import Path

import numpy as np

from m2m import tempofit
from m2m.audio import load as load_audio
from m2m.paths import PACKAGE_DIR, shared_dir
from m2m.stages import BackendInfo, StageInputs, TempoBackend, register

WORKER = PACKAGE_DIR / "workers" / "beat_this_worker.py"
CHECKPOINT_URL = "https://cloud.cp.jku.at/public.php/dav/files/7ik4RrBKTS273gp/{name}.ckpt"
CHECKPOINT_SHA256 = {
    "final0": "8c328b45f59d8dd3dff219253ff6a8d6482be57d0133a29140e2febbf8eb8331",
}
LICENSE_NOTE = (
    "beat-this 1.1.0 code: MIT (PyPI metadata, github.com/CPJKU/beat_this). Checkpoint "
    "licence not stated in the README (weights from cloud.cp.jku.at): unverified."
)
FPS = 50.0
# Beat This!'s README: the PyPI madmom (0.16.1) supports only Python < 3.10; install from git.
MADMOM_PIN = "27f032e8947204902c675e5e341a3faf5dc86dae"
MADMOM_NOTE = (
    f"madmom 0.17.dev0 (git {MADMOM_PIN[:7]}): source code BSD; its data/model files are "
    "CC BY-NC-SA 4.0 and are not used by the DBN (madmom LICENSE)."
)


def env_python() -> Path:
    return Path(os.environ.get("M2M_BEAT_THIS_PYTHON", shared_dir() / "envs/beat_this/bin/python"))


def checkpoint_path(name: str) -> Path:
    """shared/models/beat_this/<name>.ckpt, downloaded once (about 78 MB) and hash-checked."""
    path = shared_dir() / "models" / "beat_this" / f"{name}.ckpt"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".part")
        urllib.request.urlretrieve(CHECKPOINT_URL.format(name=name), tmp)
        tmp.rename(path)
    want = CHECKPOINT_SHA256.get(name)
    if want is not None:
        h = hashlib.sha256(path.read_bytes()).hexdigest()
        if h != want:
            raise RuntimeError(f"{path}: sha256 {h} does not match the recorded {want}")
    return path


def run_worker(audio_path: Path, out_dir: Path, p: dict) -> dict:
    """Run Beat This! in its environment; returns the activations and the worker's metadata."""
    py = env_python()
    if not py.exists():
        raise RuntimeError(
            f"{py} not found. Create it: uv venv shared/envs/beat_this --python 3.11; "
            "uv pip install --python shared/envs/beat_this/bin/python --index-url "
            "https://download.pytorch.org/whl/cpu --extra-index-url https://pypi.org/simple "
            "--index-strategy unsafe-best-match torch==2.11.0+cpu torchaudio==2.11.0+cpu "
            "beat-this==1.1.0 soundfile; for the DBN variant also (numpy pinned to the env's): "
            f"'madmom @ git+https://github.com/CPJKU/madmom.git@{MADMOM_PIN}'"
        )
    out = out_dir / "beat_this_activations.npz"
    cmd = [
        str(py),
        "-I",
        str(WORKER),
        "--audio",
        str(audio_path),
        "--checkpoint",
        str(checkpoint_path(p["checkpoint"])),
        "--out",
        str(out),
        "--threads",
        str(int(p["threads"])),
    ]
    if p["peaks"] == "dbn" or p["downbeats"] == "dbn":
        cmd.append("--dbn")
    env = {**os.environ, "OMP_NUM_THREADS": str(int(p["threads"]))}
    with contextlib.ExitStack() as stack:
        if p["heavy_lock"]:  # the shared heavy-inference lock, held in this process (the
            # flock binary cannot run under the worker's library path)
            lock = shared_dir() / "cache" / "heavy.lock"
            lock.parent.mkdir(parents=True, exist_ok=True)
            fh = stack.enter_context(open(lock, "a"))  # noqa: SIM115
            fcntl.flock(fh, fcntl.LOCK_EX)
        r = subprocess.run(cmd, capture_output=True, text=True, env=env)
    if r.returncode != 0:
        raise RuntimeError(f"beat_this worker failed:\n{r.stderr[-3000:]}")
    meta = json.loads(Path(str(out) + ".json").read_text())
    Path(str(out) + ".json").unlink()  # its timing and RSS fields are not repeatable
    data = dict(np.load(out))
    return {"arrays": data, "meta": meta}


def sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.asarray(x, dtype=np.float64)))


def subframe_peaks(logits: np.ndarray, fps: float) -> np.ndarray:
    """Beat times (s) from framewise logits: maxima within +-3 frames with logit > 0 (the
    package's minimal rule), each moved to the vertex of a parabola through the logits of
    its frame and its neighbours."""
    v = np.asarray(logits, dtype=np.float64)
    n = len(v)
    out = []
    i = 0
    while i < n:
        lo, hi = max(0, i - 3), min(n, i + 4)
        if v[i] > 0 and v[i] == v[lo:hi].max():
            j = i
            while j + 1 < n and v[j + 1] == v[i]:  # plateau: take its centre
                j += 1
            c = 0.5 * (i + j)
            if i == j and 0 < i < n - 1:
                a, b, d = v[i - 1], v[i], v[i + 1]
                den = a - 2 * b + d
                if den < 0:
                    c = i + 0.5 * (a - d) / den
            out.append(c / fps)
            i = j + 4
        else:
            i += 1
    return np.asarray(out)


def downbeat_lookup(downbeat_logits: np.ndarray, sr: int, fps: float):
    prob = sigmoid(downbeat_logits)

    def f(times: np.ndarray) -> np.ndarray:
        fr = np.round(np.asarray(times, dtype=np.float64) / sr * fps).astype(int)
        out = np.zeros(len(fr))
        for i, c in enumerate(fr):
            a, b = max(0, c - 2), min(len(prob), c + 3)
            out[i] = prob[a:b].max() if b > a else 0.0
        return out

    return f


def bar_line_lookup(downbeats_s: np.ndarray, sr: int, tol_s: float = 0.03):
    """Downbeat evidence from a decoder's bar lines: 1 for a beat within tol_s of one."""
    d = np.sort(np.asarray(downbeats_s, dtype=np.float64)) * sr
    tol = tol_s * sr

    def f(times: np.ndarray) -> np.ndarray:
        t = np.asarray(times, dtype=np.float64)
        if len(d) == 0:
            return np.zeros(len(t))
        i = np.clip(np.searchsorted(d, t), 1, len(d) - 1)
        near = np.minimum(np.abs(t - d[i - 1]), np.abs(t - d[i]))
        if len(d) == 1:
            near = np.abs(t - d[0])
        return (near <= tol).astype(np.float64)

    return f


def plain(obj):
    """JSON-safe copy: numpy to Python, Fractions to strings."""
    if isinstance(obj, dict):
        return {str(k): plain(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [plain(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return [plain(v) for v in obj.tolist()]
    if isinstance(obj, Fraction):
        return str(obj)
    if isinstance(obj, (np.floating, np.integer, np.bool_)):
        return obj.item()
    return obj


def envelope_signal(inp: StageInputs, source: str) -> tuple[np.ndarray, str]:
    if source == "mix":
        return inp.audio.mono(), "mix"
    if source in inp.stems:
        stem = load_audio(inp.stems[source])
        if stem.sample_rate != inp.audio.sample_rate or stem.num_samples != inp.audio.num_samples:
            raise ValueError(f"stem {source} is not sample-aligned with the canonical audio")
        return stem.mono(), source
    return inp.audio.mono(), f"mix (no {source} stem)"


BT_DEFAULTS = {
    **tempofit.FIT_DEFAULTS,
    **tempofit.LEVEL_DEFAULTS,  # the beat level (track O, since 0.5.0)
    "accent_weight": 1.5,
    "accent_margin_db": 3.0,
    "checkpoint": "final0",
    "threads": 6,
    "heavy_lock": False,  # peak RSS is about 0.6 GB for a 3-minute song (under the 1 GB rule)
    "peaks": "minimal",  # minimal | subframe | dbn
    "downbeats": "model",  # model (framewise probability) | dbn (the DBN's bar lines)
    "tracker_source": "mix",  # mix | drums: what Beat This! listens to
    "envelope_source": "mix",  # mix | drums: what the refinement aligns to
    "envelope_hop_ms": 1.0,
    "envelope_win_ms": 11.6,
}


class _BeatThisBase(TempoBackend):
    defaults = BT_DEFAULTS

    def code_files(self) -> list[Path]:
        return sorted({*super().code_files(), Path(tempofit.__file__), WORKER})

    def estimate(self, inp: StageInputs, out_dir: Path) -> tuple[dict, dict]:
        p = self.params
        src = p["tracker_source"]
        audio_path = inp.stems[src] if src != "mix" and src in inp.stems else inp.audio.path
        tracker_on = "mix" if audio_path == inp.audio.path else src
        res = run_worker(Path(audio_path), out_dir, p)
        meta = {k: v for k, v in res["meta"].items() if k not in ("seconds", "peak_rss_mb")}
        return fit_arrays(res["arrays"], inp, p, tracker_on, meta)


def level_fn(arr: dict, inp: StageInputs, p: dict, env_mix):
    """The beat-level step for tempofit.fit_tempo_map (step 4b): reads the tracker's beat
    logits at the half-beats and the mixture's hi-hat band (computed only for a slow tempo)."""
    sr, n = inp.audio.sample_rate, inp.audio.num_samples

    def choose(segs):
        bpm = tempofit.segments_bpm(segs, sr)
        info = {"rule": p["level_rule"], "tracker_bpm": bpm}
        if p["level_rule"] == "off" or bpm >= p["level_max_bpm"]:
            factor = tempofit.level_decision({"tracker_bpm": bpm, "beats": 0}, p)
            return factor, {**info, "factor": factor}
        x = inp.audio.mono()
        env = env_mix if env_mix is not None else tempofit.flux_envelope(x, sr)
        hat = tempofit.flux_envelope(x, sr, band_hz=tuple(p["level_hat_band_hz"]))
        ev = tempofit.level_evidence(
            segs, sr, n, np.asarray(arr["beat_logits"]), float(arr["fps"]), env, hat, p
        )
        factor = tempofit.level_decision(ev, p)
        return factor, {**info, **ev, "factor": factor}

    return choose


def fit_arrays(arr: dict, inp: StageInputs, p: dict, tracker_on: str, meta: dict):
    """The tempo map from the worker's arrays (beat and downbeat logits, peaks): everything after
    inference, so a cached stage can be replayed with other fit settings."""
    sr, n = inp.audio.sample_rate, inp.audio.num_samples
    fps = float(arr["fps"])
    if p["peaks"] == "minimal":
        beats_s = arr["minimal_beats_s"]
    elif p["peaks"] == "subframe":
        beats_s = subframe_peaks(arr["beat_logits"], fps)
    elif p["peaks"] == "dbn":
        if "dbn_beats_s" not in arr:
            raise RuntimeError(f"DBN unavailable in the beat_this env: {meta.get('dbn_error')}")
        beats_s = arr["dbn_beats_s"]
    else:
        raise ValueError(f"unknown peaks mode {p['peaks']!r}")
    if p["downbeats"] == "model":
        downbeat_prob = downbeat_lookup(arr["downbeat_logits"], sr, fps)
        downbeats_s = arr["minimal_downbeats_s"]
    elif p["downbeats"] == "dbn":
        if "dbn_downbeats_s" not in arr:
            raise RuntimeError(f"DBN unavailable in the beat_this env: {meta.get('dbn_error')}")
        downbeat_prob = bar_line_lookup(arr["dbn_downbeats_s"], sr)
        downbeats_s = arr["dbn_downbeats_s"]
    else:
        raise ValueError(f"unknown downbeats mode {p['downbeats']!r}")
    x, env_on = envelope_signal(inp, p["envelope_source"])
    env = tempofit.flux_envelope(x, sr, p["envelope_hop_ms"], p["envelope_win_ms"])
    loud = tempofit.loudness_db(inp.audio.mono(), sr)
    fit_p = {k: p[k] for k in tempofit.FIT_DEFAULTS}
    level_p = {k: p[k] for k in tempofit.LEVEL_DEFAULTS}
    same = (p["envelope_hop_ms"], p["envelope_win_ms"]) == (1.0, 11.6)
    mix_env = env if env_on == "mix" and same else None  # else level_fn computes its own
    diag, tm = tempofit.fit_tempo_map(
        np.asarray(beats_s) * sr,
        sr,
        n,
        env,
        fit_p,
        downbeat_prob=downbeat_prob,
        loud=loud,
        level=level_fn(arr, inp, level_p, mix_env),
    )
    raw = {
        "tracker": {
            "model": f"beat_this {p['checkpoint']}",
            "input": tracker_on,
            "peaks": p["peaks"],
            "downbeats": p["downbeats"],
            **meta,
        },
        "envelope": {
            "kind": "spectral_flux",
            "input": env_on,
            "hop_ms": p["envelope_hop_ms"],
            "win_ms": p["envelope_win_ms"],
        },
        "beats_s": [float(b) for b in beats_s],
        "downbeats_s": [float(b) for b in downbeats_s],
        "fit": diag,
    }
    return plain(raw), tm


def _info(name: str, version: str = "0.5.0", notes: str = "") -> BackendInfo:
    return BackendInfo(
        name=name,
        version=version,
        role="tempo map",
        license="unverified",
        license_class="unverified",
        environment="shared/envs/beat_this",
        measures_time=True,
        weights_sha256=CHECKPOINT_SHA256["final0"],
        notes=(notes + " " if notes else "") + LICENSE_NOTE,
    )


@register
class BeatThisTempo(_BeatThisBase):
    """The track T baseline, beat_this+lsq+comb."""

    key = "beat_this"
    info = _info("Beat This! + piecewise LSQ + onset-envelope comb refinement")


@register
class BeatThisLsq(_BeatThisBase):
    key = "beat_this_lsq"
    info = _info("Beat This! + piecewise LSQ (no envelope refinement, no simple-BPM prior)")
    defaults = {**BT_DEFAULTS, "refine": False, "snap_bpm": False}


@register
class BeatThisSubframe(_BeatThisBase):
    key = "beat_this_subframe"
    info = _info("Beat This! sub-frame logit peaks + piecewise LSQ + envelope refinement")
    defaults = {**BT_DEFAULTS, "peaks": "subframe"}


@register
class BeatThisSubframeLsq(_BeatThisBase):
    key = "beat_this_subframe_lsq"
    info = _info("Beat This! sub-frame logit peaks + piecewise LSQ (no refinement, no snap)")
    defaults = {**BT_DEFAULTS, "peaks": "subframe", "refine": False, "snap_bpm": False}


@register
class BeatThisNoSnap(_BeatThisBase):
    key = "beat_this_nosnap"
    info = _info("Beat This! + piecewise LSQ + envelope refinement, no simple-BPM prior")
    defaults = {**BT_DEFAULTS, "snap_bpm": False}


@register
class BeatThisNoAccent(_BeatThisBase):
    key = "beat_this_noaccent"
    info = _info("Beat This! + LSQ + refinement; downbeat from the model's flags only")
    defaults = {**BT_DEFAULTS, "accent_weight": 0.0}


@register
class BeatThisDrums(_BeatThisBase):
    key = "beat_this_drums"
    info = _info("Beat This! + LSQ + refinement against the drum stem's onset envelope")
    defaults = {**BT_DEFAULTS, "envelope_source": "drums"}


@register
class BeatThisDbn(_BeatThisBase):
    """beat_this+coherent_decoder: madmom's DBN (via beat_this's Postprocessor("dbn"))
    decodes beats and bar lines jointly from the same activations; its bar lines replace
    the framewise downbeat probability in the metre vote (the accent term stays)."""

    key = "beat_this_dbn"
    info = _info(
        "Beat This! + madmom DBN beats and bar lines + piecewise LSQ + envelope refinement",
        notes=MADMOM_NOTE,
    )
    defaults = {**BT_DEFAULTS, "peaks": "dbn", "downbeats": "dbn"}
