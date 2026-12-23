"""Stage interfaces, backend metadata, the backend registry and the bias store.

A stage is a pure function of its input files and configuration (handoff, "Architecture").
Each stage has one abstract backend class below. A backend implements one method, returns
plain data, and may write extra files into the directory it is given; the pipeline
(m2m.pipeline) does caching, bias removal, provenance and the canonical file names.

Adding a backend: create a module in m2m/backends/, subclass the stage's class, set
`key`, `info` and `defaults`, and decorate it with `@register`. Modules in m2m/backends/
are imported automatically. A backend that needs its own Python environment keeps a thin
adapter here that runs it under shared/envs/<name>/ and exchanges files with it.

Timing: a backend with `info.measures_time` reports times as its detector sees them. Its
bias is measured by `m2m calibrate`, stored in m2m/calibration/<model_id>.json, and
subtracted by the pipeline, never by the backend itself.
"""

from __future__ import annotations

import importlib
import inspect
import pkgutil
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, ClassVar

from m2m.audio import CanonicalAudio
from m2m.jsonio import read_json, sha256_bytes
from m2m.paths import calibration_dir

STAGE_DIRS = {
    "audio": "00_audio",
    "stems": "10_stems",
    "tempo": "20_tempo",
    "events": "30_events",
    "lattice": "35_lattice",
    "structure": "40_structure",
    "select": "50_charts",
}
BACKEND_STAGES = ("stems", "tempo", "events", "structure", "select")
LICENSE_CLASSES = ("permissive", "non_commercial", "unverified")
STEM_NAMES = ("drums", "bass", "vocals", "other", "guitar", "piano")


@dataclass(frozen=True)
class BackendInfo:
    """The metadata record every backend ships (handoff, "Stages and artifacts")."""

    name: str
    version: str
    role: str
    license: str  # SPDX id where possible, or "unverified"
    license_class: str  # permissive | non_commercial | unverified
    deterministic: bool = True
    environment: str = "core"  # "core", or the shared/envs/<name> it runs in
    measures_time: bool = False  # has a timing bias that the calibration harness measures
    weights_sha256: str | None = None
    notes: str = ""

    def __post_init__(self):
        if self.license_class not in LICENSE_CLASSES:
            raise ValueError(f"license_class must be one of {LICENSE_CLASSES}")


@dataclass
class StageInputs:
    """What a backend may read. Everything is in the canonical timebase."""

    audio: CanonicalAudio
    audio_meta: dict
    work_dir: Path
    stems: dict[str, Path] = field(default_factory=dict)  # stems with energy only
    stems_meta: dict | None = None
    tempo_map: dict | None = None  # the chart's tempo_map object
    events: list[dict] | None = None  # the chart's events array (the lattice)
    # Events of the profile's split_only event backends (m2m.lattice, step 4): in the file's
    # events array too, but for per-instrument charts only; `events` excludes them.
    split_events: list[dict] | None = None
    sections: list[dict] | None = None
    truth: dict | None = None  # ground-truth chart, for oracle backends (Tier A)
    truth_dir: Path | None = None
    settings: dict = field(default_factory=dict)  # profile-level settings (lattice, tiers)
    # Only the current run's tempo and event backends, never stale sibling directories.
    analysis_dirs: dict[str, Path] = field(default_factory=dict)  # model id -> output directory


class Backend(ABC):
    stage: ClassVar[str]
    key: ClassVar[str]
    info: ClassVar[BackendInfo]
    defaults: ClassVar[dict[str, Any]] = {}
    uses_truth: ClassVar[bool] = False  # oracle backends read StageInputs.truth

    def __init__(self, params: dict | None = None, instance_name: str | None = None):
        self.instance_name = instance_name  # set when a profile runs one backend twice
        params = dict(params or {})
        unknown = sorted(set(params) - set(self.defaults))
        if unknown:
            raise ValueError(f"{self.model_id}: unknown parameters {unknown}")
        self.params = {**self.defaults, **params}

    @property
    def model_id(self) -> str:
        """Key into provenance.models and the bias store: <stage>.<instance or key>."""
        return f"{self.stage}.{self.instance_name or self.key}"

    @property
    def dir_name(self) -> str:
        return self.instance_name or self.key

    def code_files(self) -> list[Path]:
        """Source files whose content is part of this backend's cache key."""
        from m2m import audio, dsp, timebase

        files = {Path(inspect.getfile(type(self)))}
        files.update(Path(inspect.getfile(m)) for m in (audio, dsp, timebase))
        return sorted(files)

    def code_sha256(self) -> str:
        return sha256_bytes(b"".join(p.read_bytes() for p in package_order(self.code_files())))

    def provenance(self, bias_samples: int | None) -> dict:
        record = {
            "name": self.info.name,
            "version": self.info.version,
            "role": self.info.role,
            "license": self.info.license,
        }
        if self.info.weights_sha256:
            record["weights_sha256"] = self.info.weights_sha256
        if self.info.measures_time:
            record["bias_samples"] = bias_samples if bias_samples is not None else 0
        return record

    def inner_backends(self) -> list[Backend]:
        """Backends this one runs whose model ids its output names (a whole-song chart's
        `selector`): the pipeline records them in provenance.models too."""
        return []


def package_order(files) -> list[Path]:
    """Source files in a fixed order for a code hash: by their path inside the m2m package, with
    symbolic links resolved. In a checkout every file is under src/m2m, so this is the order of
    their absolute paths and no cache key moves. An installed package's environment links each
    module into the store, and some paths reach the hash resolved (a runner) and some not (a
    module's __file__): ordered by absolute path they would sort by store hashes, and the key
    would differ between a checkout and an install, and between two builds."""
    import m2m

    root = Path(m2m.__file__).resolve().parent

    def key(path: Path) -> tuple:
        real = Path(path).resolve()
        try:
            return (0, real.relative_to(root))
        except ValueError:  # not in the package: after it, by absolute path
            return (1, real)

    return sorted(files, key=key)


class StemsBackend(Backend):
    stage = "stems"

    @abstractmethod
    def separate(self, inp: StageInputs, out_dir: Path) -> dict[str, str]:
        """Write stems as 16-bit FLAC at the canonical rate and length into out_dir.

        Returns {stem name: file name}. Names come from STEM_NAMES. An empty dict means
        "no separation". Stems must be sample-aligned with the canonical audio.
        """


class TempoBackend(Backend):
    stage = "tempo"

    @abstractmethod
    def estimate(self, inp: StageInputs, out_dir: Path) -> tuple[dict, dict]:
        """Returns (beats, tempo_map).

        beats: the raw tracker output, free-form but JSON-serialisable (beats.json).
        tempo_map: the chart's tempo_map object, beat 0 on the first downbeat, anchors as
        integer samples in the detector's own timing (the pipeline removes the bias).
        """


class EventsBackend(Backend):
    stage = "events"

    @abstractmethod
    def detect(self, inp: StageInputs, out_dir: Path) -> list[dict]:
        """Returns candidate events, one dict each:

        sample (int, detector time before bias removal), stem, class, strength,
        confidence; optional pitch_midi, duration_samples, timing_confidence.
        Keep low-confidence events; the selector decides (handoff, rule 5).
        """


class StructureBackend(Backend):
    stage = "structure"

    @abstractmethod
    def segment(self, inp: StageInputs, out_dir: Path) -> list[dict]:
        """Returns the chart's sections array; boundaries on bar lines."""


class SelectorBackend(Backend):
    stage = "select"

    def cache_inputs(self, inp: StageInputs) -> dict:
        """Additional selection dependencies to verify even on a cache hit."""
        return {}

    @abstractmethod
    def select(self, inp: StageInputs, out_dir: Path) -> list[dict]:
        """Returns the chart's charts array. Notes reference lattice events by id; a selector
        never creates or moves a time (AGENT.md, invariant 2)."""


# ------------------------------------------------------------------------------------ #
# Registry
# ------------------------------------------------------------------------------------ #

REGISTRY: dict[str, dict[str, type[Backend]]] = {s: {} for s in BACKEND_STAGES}
_loaded = False


def register(cls: type[Backend]) -> type[Backend]:
    if cls.stage not in REGISTRY:
        raise ValueError(f"unknown stage {cls.stage!r}")
    existing = REGISTRY[cls.stage].get(cls.key)
    if existing is not None and existing is not cls:
        raise ValueError(f"backend {cls.stage}.{cls.key} registered twice")
    REGISTRY[cls.stage][cls.key] = cls
    return cls


def load_backends() -> None:
    global _loaded
    if _loaded:
        return
    import m2m.backends as pkg

    for mod in sorted(pkgutil.iter_modules(pkg.__path__), key=lambda m: m.name):
        importlib.import_module(f"{pkg.__name__}.{mod.name}")
    _loaded = True


def make_backend(
    stage: str, key: str, params: dict | None = None, instance_name: str | None = None
) -> Backend:
    load_backends()
    try:
        cls = REGISTRY[stage][key]
    except KeyError:
        known = ", ".join(sorted(REGISTRY.get(stage, {}))) or "none"
        raise KeyError(f"no {stage} backend {key!r} (known: {known})") from None
    return cls(params, instance_name)


# ------------------------------------------------------------------------------------ #
# Bias store
# ------------------------------------------------------------------------------------ #


@dataclass(frozen=True)
class Bias:
    model_id: str
    bias_ms: float  # median signed error (detector minus truth), subtracted at run time
    status: str  # "measured", "missing" or "stale" (measured for another version)
    stable: bool = True

    def samples(self, sample_rate: int) -> int:
        return round(self.bias_ms * sample_rate / 1000.0)


def calibration_path(model_id: str) -> Path:
    return calibration_dir() / f"{model_id}.json"


def load_bias(model_id: str, version: str) -> Bias:
    path = calibration_path(model_id)
    if not path.exists():
        return Bias(model_id, 0.0, "missing")
    record = read_json(path)
    status = "measured" if record.get("version") == version else "stale"
    return Bias(model_id, float(record["bias_ms"]), status, bool(record.get("stable", True)))
