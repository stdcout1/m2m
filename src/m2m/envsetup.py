"""`m2m setup`: the heavy backends' environments and weights, outside the core package.

Model backends run in their own Python environments under <shared>/envs/<name>/ and talk to
the core through files (handoff.md, "Backend environments"). This module knows, for each
environment a profile uses: its pinned packages, the weights it needs, their sizes and
licences, and how to check them. `m2m setup` creates what is missing and fetches the weights;
`m2m backends --check` reports what is missing; `m2m run` stops before decoding when an
environment is missing.

- **Pinned.** Each environment installs `m2m/envs/locks/<name>.txt` with uv: every package
  at the version the calibration and the benchmarks ran with (frozen 2026-12-16), each wheel
  checked against its SHA-256 (`--require-hashes`, `--no-deps`): torch from the PyTorch CPU
  index, the rest from PyPI. The locks are for CPython 3.11 on x86_64 Linux, the measured
  configuration; setup refuses other platforms.
- **Idempotent.** An environment that exists is brought to its lock (uv audits it and
  installs only what differs; it never removes a package). Weights already present with the
  right SHA-256 are kept.
- **Weights** are checked against their SHA-256 before use. `--weights-from DIR` takes them
  from another shared directory (a checkout's `shared/`) by hard link, or by copy across file
  systems, instead of downloading them.
- **The interpreter** is $M2M_BACKEND_PYTHON (the Nix package sets it: Python 3.11 wrapped
  with the manylinux libraries torch's wheels load), else uv's `3.11`.

Nothing here is part of a stage's cache key: the backends keep their own modules.
"""

from __future__ import annotations

import hashlib
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from m2m.paths import PACKAGE_DIR, shared_dir

LOCKS = PACKAGE_DIR / "envs" / "locks"
INDEX_ARGS = (
    "--index-url",
    "https://download.pytorch.org/whl/cpu",
    "--extra-index-url",
    "https://pypi.org/simple",
    "--index-strategy",
    "unsafe-best-match",
)
ADTOF_COMMIT = "85c192e78f716ea0b111cc8a5ee4a8f6a3a4f8a9"
ADTOF_ARCHIVE = f"https://github.com/xavriley/ADTOF-pytorch/archive/{ADTOF_COMMIT}.tar.gz"
MB = 1_000_000


class SetupError(RuntimeError):
    pass


@dataclass(frozen=True)
class Weight:
    """A file a backend loads, with its size, SHA-256 and licence."""

    label: str
    path: str  # under the shared directory; "envs/<name>/..." for weights inside a package
    size: int
    sha256: str
    license: str
    source: str  # where it comes from, for the user
    url: str | None = None  # downloaded directly when set; otherwise by its environment
    in_package: bool = False  # installed with its environment's packages, not fetched


@dataclass(frozen=True)
class SourcePackage:
    """A package PyPI has no wheel of for CPython 3.11 on Linux: installed from a wheel in
    $M2M_WHEELS (the Nix package builds it), else built from its pinned sdist by uv (which
    needs a C compiler)."""

    name: str
    version: str
    sdist_sha256: str
    license: str


@dataclass(frozen=True)
class Env:
    name: str  # <shared>/envs/<name>
    purpose: str
    download_bytes: int  # the lock's wheels for CPython 3.11 on x86_64 Linux
    packages: str  # the main packages and their code licences
    check: str  # Python run in the environment to prove it works
    weights: tuple[Weight, ...] = ()
    notes: tuple[str, ...] = ()
    from_source: tuple[SourcePackage, ...] = ()

    @property
    def dir(self) -> Path:
        return shared_dir() / "envs" / self.name

    @property
    def python(self) -> Path:
        return self.dir / "bin" / "python"

    @property
    def lock(self) -> Path:
        return LOCKS / f"{self.name}.txt"

    def lock_count(self) -> int:
        return sum(1 for line in self.lock.read_text().splitlines() if "==" in line)


SITE = "lib/python3.11/site-packages"

ENVS: dict[str, Env] = {
    "audio-separator": Env(
        name="audio-separator",
        purpose="stem separation (stems.bs_roformer_sw, the default's BS-RoFormer SW)",
        download_bytes=404_787_888,
        packages="audio-separator 0.49.1 (MIT), torch 2.15.0+cpu (BSD-3-Clause), onnxruntime "
        "(MIT), diffq 0.2.4 (CC-BY-NC-4.0: non-commercial)",
        # what Separator.separate_numpy imports on every separation, Demucs's diffq included
        check="from audio_separator.separator import Separator\n"
        "from audio_separator.separator.architectures.demucs_separator import DemucsSeparator",
        from_source=(
            SourcePackage(
                name="diffq",
                version="0.2.4",
                sdist_sha256="049064861e974ebf00d0badab8b324c775037371419eda3150985b9d477b5bd2",
                license="CC-BY-NC-4.0",
            ),
        ),
        notes=(
            "diffq has no wheel for Python 3.11 on PyPI: the Nix package builds one; elsewhere "
            "uv builds it from its pinned source (a C compiler is needed).",
        ),
    ),
    "beat_this": Env(
        name="beat_this",
        purpose="beat and downbeat tracking (tempo.beat_this)",
        download_bytes=259_153_300,
        packages="beat-this 1.1.0 (MIT), torch 2.11.0+cpu (BSD-3-Clause)",
        check="import beat_this.inference",
        notes=(
            "madmom (the DBN variants, tempo.beat_this_dbn) is left out: install it by hand "
            "(tempo_beat_this.MADMOM_PIN).",
        ),
    ),
    "adtof": Env(
        name="adtof",
        purpose="drum transcription (events.adtof_mix, events.adtof_drumstem)",
        download_bytes=355_549_555,
        packages="ADTOF-pytorch 85c192e (code: no licence file, unverified), torch 2.15.0+cpu "
        "(BSD-3-Clause), librosa (ISC)",
        check="import adtof_pytorch",
        weights=(
            Weight(
                label="ADTOF Frame_RNN weights (PyTorch port)",
                path=f"envs/adtof/{SITE}/adtof_pytorch/data/adtof_frame_rnn_pytorch_weights.pth",
                size=3_617_805,
                sha256="1bc986e596ec47ba0b44916f87cd4a39f0b2bec23596df3fb5d0e87749217320",
                license="CC-BY-NC-SA-4.0 (non-commercial)",
                source=f"the port's source archive at {ADTOF_COMMIT[:7]} ({ADTOF_ARCHIVE})",
                in_package=True,
            ),
        ),
    ),
    "basic_pitch": Env(
        name="basic_pitch",
        purpose="pitched notes of the split charts (events.bp_attack, events.vocal_bp_periodic) "
        "and pYIN pitch lines (pitch.pyin)",
        download_bytes=168_681_594,
        packages="basic-pitch 0.4.0 (Apache-2.0, model included), onnxruntime (MIT), librosa (ISC)",
        check="import basic_pitch.inference",
    ),
    "crepe": Env(
        name="crepe",
        purpose="pitch lines of the vocal stem for a microphone (pitch.crepe, the export's "
        "default tracker)",
        download_bytes=425_387_298,
        packages="torchcrepe 0.0.24 (MIT, weights included), torch 2.15.0+cpu (BSD-3-Clause)",
        check="import torchcrepe",
    ),
}

# Weights fetched for a backend, beside its environment's packages.
BACKEND_WEIGHTS: dict[str, tuple[Weight, ...]] = {
    "stems.bs_roformer_sw": (
        Weight(
            label="BS-RoFormer SW checkpoint (6 stems, by jarredou)",
            path="models/audio-separator/BS-Roformer-SW.ckpt",
            size=699_412_152,
            sha256="24e7d35ee9c64415673d3fd33e06a67cac2c103c5df6267ba1576459c775916e",
            license="unverified (community checkpoint; no licence stated where it is published)",
            source="audio-separator's model list (GitHub releases of "
            "nomadkaraoke/python-audio-separator, then TRvlvr/model_repo)",
        ),
        Weight(
            label="BS-RoFormer SW configuration",
            path="models/audio-separator/BS-Roformer-SW.yaml",
            size=4_653,
            sha256="b558996f1e25eb48798bd6502505a5de94c4f966d6edfb1a0420f06cc40b501a",
            license="unverified (as the checkpoint)",
            source="audio-separator's model list",
        ),
    ),
    "tempo.beat_this": (
        Weight(
            label="Beat This! checkpoint final0",
            path="models/beat_this/final0.ckpt",
            size=81_058_141,
            sha256="8c328b45f59d8dd3dff219253ff6a8d6482be57d0133a29140e2febbf8eb8331",
            license="unverified (code MIT; the checkpoint's licence is not stated)",
            source="cloud.cp.jku.at (Beat This!'s published checkpoints)",
            url="https://cloud.cp.jku.at/public.php/dav/files/7ik4RrBKTS273gp/final0.ckpt",
        ),
    ),
}
SEPARATOR_MODELS = {"stems.bs_roformer_sw": "BS-Roformer-SW.ckpt"}
# Model files of backends whose weights ship inside a package (licence, for the plan).
PACKAGED_MODELS = {
    "basic_pitch": "Basic Pitch model (inside basic-pitch 0.4.0): Apache-2.0",
    "crepe": "CREPE tiny weights (inside torchcrepe 0.0.24): MIT",
}


# ------------------------------------------------------------------------------------ #
# What a profile needs
# ------------------------------------------------------------------------------------ #


@dataclass
class Need:
    envs: dict[str, list[str]] = field(default_factory=dict)  # env -> model ids it serves
    weights: dict[str, list[Weight]] = field(default_factory=dict)  # model id -> weights
    unsupported: list[tuple[str, str]] = field(default_factory=list)  # (environment, model)


def _backend_specs(profile):
    yield "stems", profile.stems
    yield "tempo", profile.tempo
    for e in profile.events:
        yield "events", e
    yield "structure", profile.structure
    yield "select", profile.select


# Stems backends that never give a vocal stem, the input of the export's pitch lines: no
# separation, and HPSS (a drum and an "other" signal). A profile using one needs no pitch tracker.
NO_VOCAL_STEM = ("none", "hpss")


def _weights_for(model_id: str, backend) -> tuple[Weight, ...]:
    if model_id in BACKEND_WEIGHTS:
        return BACKEND_WEIGHTS[model_id]
    if model_id.startswith("tempo.beat_this"):  # every variant loads the same checkpoint
        if getattr(backend, "params", {}).get("checkpoint", "final0") == "final0":
            return BACKEND_WEIGHTS["tempo.beat_this"]
    return ()


def needs(profile_names: list[str], pitch: str = "auto", env_names: list[str] = ()) -> Need:
    """The environments and weights of the profiles' backends, plus the export's pitch
    tracker (`auto`: the default, CREPE, when a profile separates a vocal stem to track;
    `off`: none; a tracker's name: that one)."""
    from m2m import vocal_pitch
    from m2m.pipeline import load_profile
    from m2m.stages import make_backend

    need = Need()

    def add_env(env: str, model_id: str) -> None:
        if env not in ENVS:
            need.unsupported.append((f"shared/envs/{env}", model_id))
            return
        need.envs.setdefault(env, [])
        if model_id not in need.envs[env]:
            need.envs[env].append(model_id)
        for w in ENVS[env].weights:
            need.weights.setdefault(model_id, [])
            if w not in need.weights[model_id]:
                need.weights[model_id].append(w)

    vocal_stem = False
    for name in profile_names:
        profile = load_profile(name)
        vocal_stem = vocal_stem or profile.stems.backend not in NO_VOCAL_STEM
        for stage, spec in _backend_specs(profile):
            b = make_backend(stage, spec.backend, spec.params, spec.name)
            env = b.info.environment
            if not env.startswith("shared/envs/"):
                continue
            add_env(env.removeprefix("shared/envs/"), b.model_id)
            ws = _weights_for(b.model_id, b)
            if ws:
                need.weights[b.model_id] = list(ws)
    if pitch == "auto":
        tracker = vocal_pitch.DEFAULT_TRACKER if vocal_stem else "off"
    else:
        tracker = pitch
    if tracker != "off":
        env = vocal_pitch.TRACKERS[tracker].environment.removeprefix("shared/envs/")
        add_env(env, vocal_pitch.model_id(tracker))
    for env in env_names:
        add_env(env, f"(--envs {env})")
    return need


# ------------------------------------------------------------------------------------ #
# Status
# ------------------------------------------------------------------------------------ #


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def weight_state(w: Weight, verify: bool) -> str:
    """'present', 'missing' or 'mismatch' (wrong size, or wrong SHA-256 when verifying)."""
    p = shared_dir() / w.path
    if not p.is_file():
        return "missing"
    if p.stat().st_size != w.size or (verify and _sha256(p) != w.sha256):
        return "mismatch"
    return "present"


def problems(need: Need, verify: bool = False) -> list[str]:
    """What is missing for `need`, one line each, relative to the shared directory
    (m2m backends --check). A weight inside a missing environment is not listed apart."""
    out = []
    for env, mids in sorted(need.envs.items()):
        if not ENVS[env].python.exists():
            out.append(f"envs/{env}: missing (for {', '.join(mids)})")
    for mid, ws in sorted(need.weights.items()):
        for w in ws:
            if w.in_package and not ENVS[w.path.split("/")[1]].python.exists():
                continue
            state = weight_state(w, verify)
            if state != "present":
                out.append(f"{w.path}: {state} ({w.label}, for {mid})")
    for env, mid in need.unsupported:
        out.append(f"{env.removeprefix('shared/')}: missing, not set up by m2m setup (for {mid})")
    return out


# ------------------------------------------------------------------------------------ #
# Setup
# ------------------------------------------------------------------------------------ #


def _mb(n: int) -> str:
    if n == 0:
        return "nothing"
    return f"{n / MB:,.0f} MB" if n >= MB else f"{n / 1000:,.1f} kB"


def _uv() -> str:
    uv = shutil.which("uv")
    if uv is None:
        raise SetupError(
            "uv not found: the Nix package puts it on PATH; otherwise install uv "
            "(https://docs.astral.sh/uv/)"
        )
    return uv


def backend_python() -> str:
    return os.environ.get("M2M_BACKEND_PYTHON") or "3.11"


def check_platform() -> None:
    if (platform.system(), platform.machine()) != ("Linux", "x86_64"):
        raise SetupError(
            f"the environments' locks pin wheels for x86_64 Linux, not {platform.system()} "
            f"{platform.machine()}; create the environments by hand (handoff.md, 'Backend "
            "environments') or use a core-only profile (dsp_only)"
        )


def _would_download(env: Env, py: str) -> int | None:
    """How many of the lock's wheels uv would download (the rest are in its cache): a dry
    run into a throwaway environment. None when uv cannot say."""
    uv = _uv()
    with tempfile.TemporaryDirectory(prefix="m2m-setup-") as tmp:
        venv = Path(tmp) / "venv"
        r = subprocess.run([uv, "venv", "-q", str(venv), "--python", py], capture_output=True)
        if r.returncode != 0:
            return None
        r = subprocess.run(
            [
                uv,
                "pip",
                "install",
                "--dry-run",
                "--python",
                str(venv / "bin" / "python"),
                "--no-deps",
                "--require-hashes",
                "-r",
                str(env.lock),
                *INDEX_ARGS,
            ],
            capture_output=True,
            text=True,
        )
        if r.returncode != 0:
            return None
        m = re.search(r"Would download (\d+) package", r.stdout + r.stderr)
        return int(m.group(1)) if m else 0


def plan(need: Need, weights_from: Path | None, dry_run: bool, out=print) -> int:
    """Print what setup will create and fetch, with sizes and licences. Returns the bytes
    of weights to download (wheels are counted apart: uv's cache may hold them)."""
    py = backend_python()
    out(f"m2m setup into {shared_dir()} (backend Python: {py})")
    wheels = 0
    for name, mids in sorted(need.envs.items()):
        env = ENVS[name]
        state = "present: audited against its lock" if env.python.exists() else "to create"
        out(f"  envs/{name}: {state}")
        out(f"    for {', '.join(mids)}: {env.purpose}")
        out(f"    {env.lock_count()} pinned wheels, {_mb(env.download_bytes)} to download")
        if dry_run and not env.python.exists():
            n = _would_download(env, py)
            if n is not None:
                out(f"    uv's cache holds {env.lock_count() - n} of them; {n} to download")
        if not env.python.exists():
            wheels += env.download_bytes
        out(f"    packages: {env.packages}")
        if name in PACKAGED_MODELS:
            out(f"    model: {PACKAGED_MODELS[name]}")
        for note in env.notes:
            out(f"    note: {note}")
    to_fetch = 0
    seen: set[str] = set()
    for _mid, ws in sorted(need.weights.items()):
        for w in ws:
            if w.path in seen:
                continue
            seen.add(w.path)
            state = weight_state(w, verify=False)
            local = weights_from is not None and (weights_from / w.path).is_file()
            if state == "present":
                how = "present"
            elif w.in_package:  # ADTOF-pytorch's data, installed with the package
                clone = adtof_source(weights_from)
                how = f"installed with ADTOF-pytorch from {clone}"
                if clone == ADTOF_ARCHIVE:
                    to_fetch += w.size
            elif local:
                how = f"link from {weights_from / w.path}"
            else:
                how = "download"
                to_fetch += w.size
            out(f"  {w.path}: {_mb(w.size)}, {how}")
            out(f"    {w.label}; licence {w.license}; from {w.source}")
    for env, mid in need.unsupported:
        out(f"  {env}: not set up by m2m setup (for {mid}); see its backend module")
    if wheels or to_fetch:
        wheel_text = (
            f"up to {_mb(wheels)} of wheels (less what uv's cache holds)" if wheels else "no wheels"
        )
        out(f"  to download: {wheel_text}, and {_mb(to_fetch)} of weights")
    else:
        out("  to download: nothing (every environment and weight is in place)")
    return to_fetch


def _link_or_copy(src: Path, dst: Path) -> str:
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + ".part")
    tmp.unlink(missing_ok=True)
    try:
        os.link(src, tmp)
        how = "linked"
    except OSError:
        shutil.copyfile(src, tmp)
        how = "copied"
    os.replace(tmp, dst)
    return how


def _download(url: str, dst: Path, size: int, out=print) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "m2m-setup"})
    done, step = 0, max(size // 20, 1)
    with urllib.request.urlopen(req, timeout=300) as r, open(tmp, "wb") as f:
        while block := r.read(1 << 20):
            f.write(block)
            if (done + len(block)) // step > done // step:
                print(f"    {dst.name}: {_mb(done + len(block))} of {_mb(size)}", file=sys.stderr)
            done += len(block)
    os.replace(tmp, dst)


def _verify(w: Weight) -> None:
    p = shared_dir() / w.path
    if not p.is_file():
        raise SetupError(f"{p}: missing after setup")
    got = _sha256(p)
    if got != w.sha256:
        raise SetupError(f"{p}: SHA-256 {got} is not the recorded {w.sha256}")


def _run(cmd: list[str], what: str) -> None:
    r = subprocess.run(cmd)
    if r.returncode != 0:
        raise SetupError(f"{what} failed (exit {r.returncode}): {' '.join(cmd)}")


def _installed(env: Env, name: str, version: str) -> bool:
    site = env.dir / "lib" / "python3.11" / "site-packages"
    return (site / f"{name}-{version}.dist-info").is_dir()


def install_from_source(env: Env, pkg: SourcePackage, out=print) -> None:
    """A packaged wheel from $M2M_WHEELS, else uv's build of the pinned sdist."""
    if _installed(env, pkg.name, pkg.version):
        return
    uv = _uv()
    wheels = os.environ.get("M2M_WHEELS")
    found = sorted(Path(wheels).glob(f"{pkg.name}-{pkg.version}-cp311-*.whl")) if wheels else []
    if found:
        out(f"envs/{env.name}: installing {pkg.name} {pkg.version} from {found[0]}")
        _run(
            [uv, "pip", "install", "--python", str(env.python), "--no-deps", str(found[0])],
            f"installing {pkg.name}",
        )
        return
    out(f"envs/{env.name}: building {pkg.name} {pkg.version} from its source (needs a C compiler)")
    with tempfile.TemporaryDirectory(prefix="m2m-setup-") as tmp:
        req = Path(tmp) / "requirements.txt"
        req.write_text(f"{pkg.name}=={pkg.version} --hash=sha256:{pkg.sdist_sha256}\n")
        _run(
            [
                uv,
                "pip",
                "install",
                "--python",
                str(env.python),
                "--no-deps",
                "--require-hashes",
                "--no-binary",
                pkg.name,
                "-r",
                str(req),
                *INDEX_ARGS,
            ],
            f"building {pkg.name} (a C compiler is needed; the Nix package ships the wheel)",
        )


def adtof_source(weights_from: Path | None) -> str:
    """ADTOF-pytorch's source: a clone at <weights-from>/models/adtof-pytorch (the checkout
    keeps one), else the pinned commit's archive."""
    local = (weights_from / "models" / "adtof-pytorch") if weights_from else None
    if local is not None and (local / "pyproject.toml").is_file():
        return str(local)
    return ADTOF_ARCHIVE


def setup_env(env: Env, weights_from: Path | None, out=print) -> None:
    uv, py = _uv(), backend_python()
    if not env.python.exists():
        out(f"envs/{env.name}: creating with Python {py}")
        _run([uv, "venv", str(env.dir), "--python", py], f"uv venv {env.name}")
    out(f"envs/{env.name}: installing its lock ({env.lock_count()} wheels)")
    _run(
        [
            uv,
            "pip",
            "install",
            "--python",
            str(env.python),
            "--no-deps",
            "--require-hashes",
            "-r",
            str(env.lock),
            *INDEX_ARGS,
        ],
        f"installing envs/{env.name}",
    )
    for pkg in env.from_source:
        install_from_source(env, pkg, out)
    if env.name == "adtof":
        w = env.weights[0]
        if weight_state(w, verify=True) != "present":
            src = adtof_source(weights_from)
            out(f"envs/adtof: installing ADTOF-pytorch from {src}")
            with tempfile.TemporaryDirectory(prefix="m2m-adtof-") as tmp:
                if src != ADTOF_ARCHIVE:  # build from a copy: setuptools writes into its tree
                    copy = Path(tmp) / "adtof-pytorch"
                    junk = shutil.ignore_patterns(".git", "build", "*.egg-info", "__pycache__")
                    shutil.copytree(src, copy, ignore=junk)
                    src = str(copy)
                _run(
                    [uv, "pip", "install", "--python", str(env.python), "--no-deps", src],
                    "installing ADTOF-pytorch",
                )
        _verify(w)
    r = subprocess.run([str(env.python), "-I", "-c", env.check], capture_output=True, text=True)
    if r.returncode != 0:
        raise SetupError(f"envs/{env.name}: `{env.check}` fails:\n{r.stderr[-2000:]}")
    out(f"envs/{env.name}: ready")


def fetch_weights(need: Need, weights_from: Path | None, out=print) -> None:
    for mid, ws in sorted(need.weights.items()):
        for w in ws:
            if w.in_package:
                continue
            dst = shared_dir() / w.path
            if weight_state(w, verify=True) == "present":
                continue
            local = weights_from / w.path if weights_from else None
            if local is not None and local.is_file() and _sha256(local) == w.sha256:
                out(f"{w.path}: {_link_or_copy(local, dst)} from {local}")
            elif w.url:
                out(f"{w.path}: downloading {_mb(w.size)} from {w.url}")
                _download(w.url, dst, w.size, out)
        if mid in SEPARATOR_MODELS:  # the rest (its configuration, model list) by itself
            _separator_fetch(SEPARATOR_MODELS[mid], weights_from, out)
        for w in ws:
            if not w.in_package:
                _verify(w)


def _separator_fetch(model: str, weights_from: Path | None, out=print) -> None:
    """audio-separator's own download of a model and the files it looks for at load time
    (its model list, the model's configuration), so that runs need no network."""
    d = shared_dir() / "models" / "audio-separator"
    d.mkdir(parents=True, exist_ok=True)
    if weights_from is not None:
        src = weights_from / "models" / "audio-separator" / "download_checks.json"
        if src.is_file() and not (d / src.name).exists():
            out(f"models/audio-separator/{src.name}: {_link_or_copy(src, d / src.name)}")
    script = (
        "import logging, sys\n"
        "from audio_separator.separator import Separator\n"
        "s = Separator(log_level=logging.WARNING, model_file_dir=sys.argv[1], "
        "output_dir=sys.argv[1])\n"
        "s.download_model_and_data(sys.argv[2])\n"
    )
    py = ENVS["audio-separator"].python
    out(f"models/audio-separator: audio-separator fetches what {model} needs")
    _run([str(py), "-I", "-c", script, str(d), model], f"fetching {model}")


def run_setup(
    profile_names: list[str],
    pitch: str = "auto",
    env_names: list[str] = (),
    weights_from: Path | None = None,
    dry_run: bool = False,
    out=print,
) -> int:
    """`m2m setup`. Returns the exit status: 0 ready (or a dry run), 1 a step failed, 2 the
    request cannot be set up here."""
    try:
        check_platform()
        need = needs(profile_names, pitch, env_names)
        bad_envs = [e for e in env_names if e not in ENVS]
        if bad_envs:
            raise SetupError(f"unknown environments {bad_envs} (known: {', '.join(ENVS)})")
        plan(need, weights_from, dry_run, out)
        if dry_run:
            return 0
        if need.unsupported:
            raise SetupError(
                "the profile needs environments m2m setup does not create: "
                + ", ".join(e for e, _ in need.unsupported)
            )
    except SetupError as e:
        print(f"setup: {e}", file=sys.stderr)
        return 2
    try:
        for name in sorted(need.envs):
            setup_env(ENVS[name], weights_from, out)
        fetch_weights(need, weights_from, out)
    except (SetupError, OSError) as e:
        print(f"setup: {e}", file=sys.stderr)
        return 1
    left = problems(need, verify=True)
    for line in left:
        print(f"setup: still missing: {line}", file=sys.stderr)
    if left:
        return 1
    out("setup: every environment and weight is in place")
    return 0
