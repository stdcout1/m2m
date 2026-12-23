"""Profiles and the stage runner.

work/<song_id>/                      song_id = first 16 hex chars of the source's SHA-256
  00_audio/                audio.flac, audio.json
  10_stems/<backend>/      <stem>.flac, stems.json
  20_tempo/<backend>/      beats.json (raw tracker output), tempo_map.json (bias removed)
  30_events/<backend>/     candidates.jsonl (one detector's events, bias removed)
  35_lattice/              events.json (merged, refined, snapped), lattice.json;
                           split_events.json (the profile's split_only event backends,
                           m2m.sustain's bass events)
  40_structure/<backend>/  sections.json
  50_charts/<backend>/     charts.json
  chart.json, validation.json

Every stage directory holds a stage.json manifest: the cache key (hash of backend, version,
parameters, code, measured bias and upstream keys) and the hash of each output. A stage is
re-run only when its key changes or an output no longer matches its hash.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import time
from dataclasses import dataclass, field, replace
from fractions import Fraction
from functools import cache
from pathlib import Path

import numpy as np
import yaml

import m2m
from m2m import audio as audio_io
from m2m import (
    lattice,
    ring,
    separation,
    stage0,
    stage6,
    stem_flags,
    sustain,
    tempo_level,
    timing_source,
)
from m2m.jsonio import (
    read_json,
    read_jsonl,
    sha256_file,
    sha256_json,
    utc_now,
    write_json,
    write_jsonl,
)
from m2m.paths import calibration_dir, in_checkout, profiles_dir, repo_root
from m2m.stages import STAGE_DIRS, Backend, StageInputs, load_bias, make_backend

DEFAULT_PROFILE = "default"
SYNC_CONVENTION = {
    "reference": "attack_start",
    "bias_ms": 0,
    "note": "Each sample marks the first sample of a sound: detector biases are measured "
    "against synthetic events whose ground truth is the sound's first sample (m2m calibrate).",
}
STEM_ENERGY_FLOOR_DBFS = separation.STEM_ENERGY_FLOOR_DBFS
SPLIT_EVENTS = "split_events.json"


# ------------------------------------------------------------------------------------ #
# Profiles
# ------------------------------------------------------------------------------------ #


@dataclass(frozen=True)
class BackendSpec:
    backend: str
    params: dict = field(default_factory=dict)
    name: str | None = None  # instance name, when one backend runs twice with other params
    # Event backends only (track SPLIT): the backend's events serve per-instrument charts
    # only. The lattice builds the other events as without them (m2m.lattice, step 4);
    # structure and every selector see the others as `events`, and a split selector also
    # gets these as `split_events`. The file's events array holds both.
    split_only: bool = False

    @classmethod
    def parse(cls, raw) -> BackendSpec:
        if isinstance(raw, str):
            return cls(raw)
        extra = set(raw) - {"backend", "params", "name", "split_only"}
        if extra:
            raise ValueError(f"unknown backend spec keys {sorted(extra)}")
        split_only = raw.get("split_only", False)
        if not isinstance(split_only, bool):
            raise ValueError("split_only must be true or false")
        return cls(raw["backend"], dict(raw.get("params") or {}), raw.get("name"), split_only)

    def as_dict(self) -> dict:
        d = {"backend": self.backend, "params": self.params}
        if self.name:
            d["name"] = self.name
        if self.split_only:  # left out when false, so existing hashes keep
            d["split_only"] = True
        return d


@dataclass(frozen=True)
class Profile:
    name: str
    description: str
    stems: BackendSpec
    tempo: BackendSpec
    events: tuple[BackendSpec, ...]
    structure: BackendSpec
    select: BackendSpec
    lattice: dict
    sync_convention: dict
    # The detected tempo map's beats times this (m2m.tempo_level): "2" for `--double-tempo`,
    # "1/2" for `--half-tempo`. Left out of resolved() at 1, so existing hashes keep.
    tempo_scale: str = "1"

    def resolved(self) -> dict:
        r = {
            "name": self.name,
            "stems": self.stems.as_dict(),
            "tempo": self.tempo.as_dict(),
            "events": [e.as_dict() for e in self.events],
            "lattice": self.lattice,
            "structure": self.structure.as_dict(),
            "select": self.select.as_dict(),
            "sync_convention": self.sync_convention,
        }
        if self.tempo_scale != "1":
            r["tempo_scale"] = self.tempo_scale
        return r

    def config_sha256(self) -> str:
        return sha256_json(self.resolved())


def profile_path(name_or_path: str) -> Path:
    p = Path(name_or_path)
    if p.suffix in (".yaml", ".yml") and p.exists():
        return p
    candidate = profiles_dir() / f"{name_or_path}.yaml"
    if candidate.exists():
        return candidate
    known = ", ".join(sorted(x.stem for x in profiles_dir().glob("*.yaml")))
    raise FileNotFoundError(f"no profile {name_or_path!r} (known: {known})")


def load_profile(name_or_path: str = DEFAULT_PROFILE) -> Profile:
    path = profile_path(name_or_path)
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    if "extends" in raw:  # e.g. default.yaml: {extends: dsp_only}
        base = load_profile(raw["extends"])
        merged = {**base.resolved(), **{k: v for k, v in raw.items() if k != "extends"}}
        merged["name"] = raw.get("name", path.stem)
        merged.setdefault("description", base.description)
        raw = merged
    known = {
        "name",
        "description",
        "stems",
        "tempo",
        "events",
        "lattice",
        "structure",
        "select",
        "sync_convention",
        "tempo_scale",
    }
    unknown = sorted(set(raw) - known)
    if unknown:
        raise ValueError(f"{path}: unknown profile keys {unknown}")
    events = raw.get("events") or []
    if isinstance(events, (str, dict)):
        events = [events]
    specs = {k: BackendSpec.parse(raw[k]) for k in ("tempo", "structure", "select")}
    specs["stems"] = BackendSpec.parse(raw.get("stems", "none"))
    for k, spec in specs.items():
        if spec.split_only:
            raise ValueError(f"{path}: split_only applies to event backends, not {k}")
    event_specs = tuple(BackendSpec.parse(e) for e in events)
    if event_specs and all(e.split_only for e in event_specs):
        raise ValueError(f"{path}: every event backend is split_only")
    return Profile(
        name=raw.get("name", path.stem),
        description=raw.get("description", ""),
        stems=specs["stems"],
        tempo=specs["tempo"],
        events=event_specs,
        structure=specs["structure"],
        select=specs["select"],
        lattice=lattice.settings(raw.get("lattice")),
        sync_convention={**SYNC_CONVENTION, **(raw.get("sync_convention") or {})},
        tempo_scale=_tempo_scale(raw.get("tempo_scale", 1)),
    )


def _tempo_scale(value) -> str:
    f = Fraction(str(value))
    if f <= 0:
        raise ValueError(f"tempo_scale must be positive, not {value!r}")
    return str(f)


def with_overrides(
    profile: Profile,
    bpm: str | None = None,
    offset_ms: str | None = None,
    tempo_map: str | None = None,
    oracle: tuple[str, ...] = (),
    tempo_scale: str | None = None,
) -> Profile:
    """A user tempo (bypasses detection) and oracle stages replace the profile's backends;
    `tempo_scale` ("2", "1/2") multiplies the detected tempo (m2m.tempo_level). Without the
    default's own tempo or drum backend, `split_wide_pool` selects in learned_select's place."""
    if tempo_scale is not None:
        if bpm is not None or tempo_map is not None:
            raise ValueError(
                "a tempo scale applies to a detected tempo; with --bpm or --tempo-map give "
                "the tempo you want"
            )
        profile = replace(profile, tempo_scale=_tempo_scale(tempo_scale))
    if bpm is not None or offset_ms is not None or tempo_map is not None:
        params = {
            "bpm": bpm,
            "offset_ms": offset_ms,
            "tempo_map": str(Path(tempo_map).resolve()) if tempo_map else None,
        }
        profile = replace(
            profile,
            tempo=BackendSpec("override", {k: v for k, v in params.items() if v is not None}),
        )
    for stage in oracle:
        if stage == "events":
            profile = replace(profile, events=(BackendSpec("oracle"),))
        elif stage in ("stems", "tempo", "structure"):
            profile = replace(profile, **{stage: BackendSpec("oracle")})
        else:
            raise ValueError(f"no oracle for stage {stage!r}")
    if profile.select.backend == "learned_select" and not (
        profile.tempo.backend == "beat_this"
        and any(e.backend == "adtof_mix" for e in profile.events)
    ):  # the model reads both backends' activations, which this run will not have
        profile = replace(profile, select=load_profile("split_wide_pool").select)
    return profile


# ------------------------------------------------------------------------------------ #
# Runner
# ------------------------------------------------------------------------------------ #


@cache
def git_sha() -> str:
    """The code's revision for provenance: $M2M_GIT_SHA (the Nix package sets the flake's
    revision), else the checkout's short HEAD, `-dirty` with tracked changes. An installed
    package outside a checkout says "unknown" rather than ask whatever git repository it
    happens to be installed in."""
    if env := os.environ.get("M2M_GIT_SHA"):
        return env
    if not in_checkout():
        return "unknown"
    root = repo_root()
    try:
        sha = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        dirty = subprocess.run(
            ["git", "-C", str(root), "status", "--porcelain", "--untracked-files=no"],
            capture_output=True,
            text=True,
        ).stdout
        return sha + ("-dirty" if dirty.strip() else "")
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


@dataclass
class RunResult:
    song_id: str
    work_dir: Path
    chart_path: Path
    validation_path: Path
    chart: dict
    valid: bool
    errors: list[str]
    stage_seconds: dict[str, float]
    out_dir: Path | None = None
    # Ids of the events that only split charts use (the profile's split_only event backends
    # and m2m.sustain's bass events, in the file's events array beside the others; empty for
    # any other profile).
    split_event_ids: frozenset[str] = frozenset()


def _instance(spec: BackendSpec, stage: str) -> Backend:
    return make_backend(stage, spec.backend, spec.params, spec.name)


def model_id(b: Backend) -> str:
    return b.model_id


def dir_name(b: Backend) -> str:
    return b.dir_name


class Pipeline:
    def __init__(
        self,
        profile: Profile,
        work_root: Path,
        force: bool = False,
        truth: Path | None = None,
        log=None,
        until: str | None = None,
    ):
        if until not in (None, "tempo"):
            raise ValueError(f"until: only 'tempo' is supported, not {until!r}")
        self.profile = profile
        # "tempo": stop after the tempo stage (stage 0, stems, tempo; nothing written beyond
        # their caches). The returned RunResult has no chart: chart_path and validation_path
        # are None and chart is empty.
        self.until = until
        self.work_root = Path(work_root)
        self.force = force
        self.truth_path = Path(truth) if truth else None
        self.truth = read_json(self.truth_path) if self.truth_path else None
        self.truth_sha = sha256_file(self.truth_path) if self.truth_path else None
        self.log = log or (lambda msg: None)
        self.notices: list[str] = []
        self.models: dict[str, dict] = {}
        self.timings: dict[str, float] = {}
        # Stages served from the cache: label -> the compute seconds recorded when the stage
        # was computed (None if its manifest predates the record). m2m.bench adds these to a
        # run's wall time when it reuses a shared work directory, so cost stays the profile's.
        self.reused_s: dict[str, float | None] = {}

    # -- caching ------------------------------------------------------------------------

    def _cached(self, label: str, out_dir: Path, material: dict, compute) -> tuple[str, dict]:
        key = sha256_json(material)
        manifest_path = out_dir / "stage.json"
        if not self.force and manifest_path.exists():
            try:
                manifest = read_json(manifest_path)
            except (OSError, ValueError):  # e.g. emptied by a power cut: recompute
                manifest = {}
            if not isinstance(manifest, dict):
                manifest = {}
            if manifest.get("key") == key and all(
                (out_dir / f).exists() and sha256_file(out_dir / f) == h
                for f, h in manifest.get("outputs", {}).items()
            ):
                self.log(f"  {label}: cached")
                self.reused_s[label] = manifest.get("seconds")
                return key, manifest.get("info", {})
        if out_dir.exists():
            shutil.rmtree(out_dir)
        out_dir.mkdir(parents=True)
        t0 = time.perf_counter()
        info = compute(out_dir) or {}
        self.timings[label] = time.perf_counter() - t0
        outputs = {p.name: sha256_file(p) for p in sorted(out_dir.iterdir()) if p.is_file()}
        write_json(
            manifest_path,
            {
                "key": key,
                "material": material,
                "outputs": outputs,
                "info": info,
                "seconds": round(self.timings[label], 3),
            },
        )
        self.log(f"  {label}: {self.timings[label]:.2f} s")
        return key, info

    def _material(self, b: Backend, upstream: list[str], bias_ms: float | None) -> dict:
        return {
            "stage": b.stage,
            "model_id": model_id(b),
            "version": b.info.version,
            "params": b.params,
            "code": b.code_sha256(),
            "bias_ms": bias_ms,
            "truth": self.truth_sha if b.uses_truth else None,
            "upstream": upstream,
        }

    def _bias(self, b: Backend, sample_rate: int) -> tuple[float | None, int]:
        if not b.info.measures_time:
            return None, 0
        bias = load_bias(model_id(b), b.info.version)
        if bias.status != "measured":
            self.notices.append(f"{model_id(b)}: timing bias {bias.status}; run m2m calibrate")
        elif not bias.stable:
            self.notices.append(f"{model_id(b)}: timing bias is unstable across calibration cases")
        return bias.bias_ms, bias.samples(sample_rate)

    def _record(self, b: Backend, bias_samples: int | None) -> None:
        self.models[model_id(b)] = b.provenance(bias_samples)

    # -- stages -------------------------------------------------------------------------

    def run_stems(self, inp: StageInputs, k_audio: str, spec: BackendSpec | None = None) -> str:
        """Stage 1 into inp.work_dir/10_stems/<backend>/: stems, energy flags (m2m.stem_flags),
        the backend's separation.json merged into stems.json. Sets inp.stems (stems with
        energy only) and inp.stems_meta; returns the stage's cache key."""
        b = _instance(spec or self.profile.stems, "stems")
        self._record(b, None)
        audio, sr = inp.audio, inp.audio.sample_rate

        def do_stems(d: Path):
            t0 = time.perf_counter()
            files = b.separate(inp, d)
            wall = time.perf_counter() - t0
            stems = {}
            mix = audio.mono()
            for name, fname in sorted(files.items()):
                pcm, _ = audio_io.read_pcm16(d / fname)
                x = pcm.astype(np.float64).mean(axis=1) / 32768.0
                stems[name] = {"file": fname, **separation.stem_energy(x, mix, sr)}
            extra = read_json(d / "separation.json") if (d / "separation.json").exists() else {}
            write_json(d / "stems.json", {"backend": model_id(b), "stems": stems, **extra})
            return {"separate_wall_s": wall, "audio_s": audio.duration_s}

        d_stems = inp.work_dir / STAGE_DIRS["stems"] / dir_name(b)
        k_stems, stems_info = self._cached(
            "stems",
            d_stems,
            self._material(b, [k_audio, sha256_file(Path(separation.__file__))], None),
            do_stems,
        )
        if "stems" in self.reused_s and self.reused_s["stems"] is None:
            self.reused_s["stems"] = stems_info.get("separate_wall_s")  # older manifests
        # Energy flags (m2m.stem_flags) are computed from the cached stems, outside the
        # separator's cache key, and folded into the key later stages see.
        meta = read_json(d_stems / "stems.json")
        mix = audio.mono()
        for s in meta["stems"].values():
            pcm, _ = audio_io.read_pcm16(d_stems / s["file"])
            x = pcm.astype(np.float64).mean(axis=1) / 32768.0
            s.update(stem_flags.stem_energy(x, mix, sr))
        inp.stems_meta = meta
        inp.stems = {n: d_stems / s["file"] for n, s in meta["stems"].items() if s["energy"]}
        for n, s in meta["stems"].items():
            if not s["energy"]:
                why = "; ".join(s.get("weak_reasons", [])) or f"{s['rms_dbfs']:.0f} dBFS"
                self.notices.append(f"stem {n} has no usable energy ({why}); skipped")
        flags = {n: s["energy"] for n, s in sorted(meta["stems"].items())}
        return sha256_json([k_stems, sha256_file(Path(stem_flags.__file__)), flags])

    def run(self, source: Path, out_dir: Path | None = None) -> RunResult:
        source = Path(source)
        source_sha = sha256_file(source)
        song_id = source_sha[:16]
        work = self.work_root / song_id
        self.log(f"{source.name} -> {work}")

        t0 = time.perf_counter()
        audio_meta = stage0.run(source, work / STAGE_DIRS["audio"], source_sha, self.force)
        self.timings["audio"] = time.perf_counter() - t0
        audio = audio_io.load(work / STAGE_DIRS["audio"] / stage0.CANONICAL_NAME)
        sr = audio.sample_rate
        self.models["audio.ffmpeg"] = {
            "name": "FFmpeg",
            "version": audio_meta["decoder"]["version"].removeprefix("ffmpeg "),
            "role": "decoder (stage 0)",
            "license": audio_meta["decoder"]["license"],
        }
        inp = StageInputs(
            audio=audio,
            audio_meta=audio_meta,
            work_dir=work,
            truth=self.truth,
            truth_dir=self.truth_path.parent if self.truth_path else None,
            settings={"lattice": self.profile.lattice},
        )
        k_audio = audio_meta["cache_key"]

        # Stage 1: stems
        k_stems = self.run_stems(inp, k_audio)

        # Stage 2: tempo map
        b = _instance(self.profile.tempo, "tempo")
        bias_ms, bias_n = self._bias(b, sr)
        self._record(b, bias_n if b.info.measures_time else None)

        def do_tempo(d: Path):
            beats, tm = b.estimate(inp, d)
            tm = {
                **tm,
                "anchors": [{**a, "sample": int(a["sample"]) - bias_n} for a in tm["anchors"]],
            }
            write_json(
                d / "beats.json",
                {"backend": model_id(b), "bias_samples_removed_from_map": bias_n, "raw": beats},
            )
            write_json(d / "tempo_map.json", tm)

        d_tempo = work / STAGE_DIRS["tempo"] / dir_name(b)
        k_tempo, _ = self._cached(
            "tempo", d_tempo, self._material(b, [k_audio, k_stems], bias_ms), do_tempo
        )
        inp.analysis_dirs[b.model_id] = d_tempo
        inp.tempo_map = read_json(d_tempo / "tempo_map.json")
        if self.profile.tempo_scale != "1":  # the user's beat level; anchor samples unchanged
            inp.tempo_map = tempo_level.scale_tempo_map(inp.tempo_map, self.profile.tempo_scale)
            k_tempo = sha256_json({"tempo": k_tempo, "tempo_scale": self.profile.tempo_scale})
        if self.until == "tempo":
            return RunResult(song_id, work, None, None, {}, True, [], dict(self.timings))

        # Stage 3: event detectors
        candidates: list[dict] = []
        k_events = []
        split_only: list[str] = []  # model ids of split-only event backends
        if not self.profile.events:
            raise ValueError(f"profile {self.profile.name} has no event backend")
        for spec in self.profile.events:
            b = _instance(spec, "events")
            bias_ms, bias_n = self._bias(b, sr)
            self._record(b, bias_n if b.info.measures_time else None)

            def do_events(d: Path, b=b, bias_n=bias_n):
                rows = []
                for c in b.detect(inp, d):
                    rows.append(
                        {
                            **c,
                            "detector_sample": int(c["sample"]),
                            "sample": int(c["sample"]) - bias_n,
                            "source": model_id(b),
                        }
                    )
                rows.sort(key=lambda r: (r["sample"], r["stem"], r["class"]))
                write_jsonl(d / "candidates.jsonl", rows)
                return {"n": len(rows), "bias_samples": bias_n}

            d_ev = work / STAGE_DIRS["events"] / dir_name(b)
            k, _ = self._cached(
                f"events:{dir_name(b)}",
                d_ev,
                self._material(b, [k_audio, k_stems, k_tempo], bias_ms),
                do_events,
            )
            inp.analysis_dirs[b.model_id] = d_ev
            k_events.append(k)
            found = read_jsonl(d_ev / "candidates.jsonl")
            if spec.split_only:
                split_only.append(model_id(b))
                found = [{**c, "split_only": True} for c in found]
            candidates += found

        # Stage 35: lattice
        cfg = self.profile.lattice
        refine = lattice.refine_bias(cfg)
        refine_id, refine_info = lattice.refine_model_id(cfg), lattice.refine_info(cfg)
        if refine.status != "measured":
            self.notices.append(f"{refine_id}: timing bias {refine.status}; run m2m calibrate")
        self.models[refine_id] = {
            "name": refine_info.name,
            "version": refine_info.version,
            "role": refine_info.role,
            "license": refine_info.license,
            "bias_samples": refine.samples(sr),
        }
        lattice_code = sha256_json(
            [sha256_file(Path(m.__file__)) for m in (lattice, m2m.dsp, m2m.timebase)]
        )
        sustain_cfg = cfg.get("sustain") or {}
        # split-only events: the split_only backends', and track E's bass-stem 808 notes
        has_split = bool(split_only) or bool(sustain_cfg.get("bass_events"))
        if sustain_cfg.get("bass_events"):  # track E: bass-stem 808 notes (m2m.sustain)
            bb = sustain.bass_biases()
            if bb["status"] != "measured":
                self.notices.append(
                    f"{sustain.BASS_MODEL_ID}: timing bias {bb['status']}; run "
                    "scripts/track_e/calibrate_bass808.py"
                )
            self.models[sustain.BASS_MODEL_ID] = {
                "name": sustain.BASS_INFO.name,
                "version": sustain.BASS_INFO.version,
                "role": sustain.BASS_INFO.role,
                "license": sustain.BASS_INFO.license,
                "bias_samples": round(bb["flux"] * sr / 1000.0),
            }
        if cfg.get("ring"):  # track E: ring-outs of drums that ring (m2m.ring)
            rb = ring.end_biases()
            if rb["status"] != "measured":
                self.notices.append(
                    f"{ring.MODEL_ID}: end bias {rb['status']}; run {ring.CALIBRATE}"
                )
            self.models[ring.MODEL_ID] = {
                "name": ring.INFO.name,
                "version": ring.INFO.version,
                "role": ring.INFO.role,
                "license": ring.INFO.license,
                # the end bias removed (none unless lattice.ring.end_bias: it is unstable)
                "bias_samples": round(rb["by_class"].get("cymbal", 0.0) * sr / 1000.0)
                if cfg["ring"].get("end_bias")
                else 0,
            }
        stem_offset_ms = None
        timing_material = None
        if cfg.get("timing_source") is not None:  # track S: m2m.timing_source refines times
            stem_offset_ms = timing_source.stem_offsets((inp.stems_meta or {}).get("backend"))
            cal = calibration_dir() / timing_source.CALIBRATION_FILE
            timing_material = {
                "code": sha256_file(Path(timing_source.__file__)),
                "biases": sha256_file(cal) if cal.exists() else None,
                "stem_offset_ms": stem_offset_ms,
            }
            if not cal.exists():
                self.notices.append(
                    "timing_source: per-class biases missing; run m2m sepeval sources"
                )

        def do_lattice(d: Path):
            events, split_events, stats = lattice.build_layers(
                audio, inp.tempo_map, candidates, inp.stems, cfg, stem_offset_ms
            )
            write_json(d / "events.json", events)
            if has_split:
                write_json(d / SPLIT_EVENTS, split_events)
            write_json(d / "lattice.json", stats)
            return {"n_events": len(events) + len(split_events)}

        d_lat = work / STAGE_DIRS["lattice"]
        k_lat, _ = self._cached(
            "lattice",
            d_lat,
            {
                "stage": "lattice",
                "settings": cfg,
                "code": lattice_code,
                "refine_bias_ms": refine.bias_ms,
                **({"timing_source": timing_material} if timing_material else {}),
                **(
                    {
                        "sustain_code": sha256_file(Path(sustain.__file__)),
                        "sustain_version": sustain.VERSION,
                        **(
                            {
                                "bass808_code": sha256_json(
                                    [sha256_file(p) for p in sustain.code_files(sustain_cfg)]
                                ),
                                "bass808_version": sustain.BASS_VERSION,
                                "bass808_biases": sustain.bass_biases(),
                            }
                            if sustain_cfg.get("bass_events")
                            else {}
                        ),
                    }
                    if cfg.get("sustain")
                    else {}
                ),
                **(
                    {
                        "ring_code": sha256_file(Path(ring.__file__)),
                        "ring_version": ring.VERSION,
                        "ring_biases": ring.end_biases(),
                    }
                    if cfg.get("ring")
                    else {}
                ),
                "upstream": [k_audio, k_stems, k_tempo, *k_events],
                **({"split_only": split_only} if split_only else {}),
            },
            do_lattice,
        )
        inp.events = read_json(d_lat / "events.json")
        inp.split_events = read_json(d_lat / SPLIT_EVENTS) if has_split else None
        for key, parts in read_json(d_lat / "lattice.json").get("merged_models", {}).items():
            licences = sorted({self.models[m]["license"] for m in parts})
            rule = "time from the one with the better timing_confidence"
            if sustain.BASS_MODEL_ID in parts:  # m2m.sustain's bass events
                rule = (
                    f"time and length from {sustain.BASS_MODEL_ID}, pitch and strength "
                    "from the other"
                )
            self.models[key] = {
                "name": "merged duplicate events",
                "version": refine_info.version,
                "role": f"event reported by {' and '.join(parts)}; {rule}",
                "license": " AND ".join(licences),
            }

        # Stage 4: structure
        b = _instance(self.profile.structure, "structure")
        self._record(b, None)

        def do_structure(d: Path):
            write_json(d / "sections.json", b.segment(inp, d))

        d_str = work / STAGE_DIRS["structure"] / dir_name(b)
        k_str, _ = self._cached(
            "structure",
            d_str,
            self._material(b, [k_audio, k_stems, k_tempo, k_lat], None),
            do_structure,
        )
        inp.sections = read_json(d_str / "sections.json")

        # Stage 5: selection
        b = _instance(self.profile.select, "select")
        self._record(b, None)
        for inner in b.inner_backends():  # e.g. split_v1's whole-song charts: heuristic_v1's
            self._record(inner, None)

        def do_select(d: Path):
            write_json(d / "charts.json", b.select(inp, d))

        d_sel = work / STAGE_DIRS["select"] / dir_name(b)
        material = self._material(b, [k_tempo, k_lat, k_str], None)
        if extra := b.cache_inputs(inp):
            material["inputs"] = extra
        self._cached("select", d_sel, material, do_select)
        charts = read_json(d_sel / "charts.json")

        # Stage 6: assemble and validate
        t0 = time.perf_counter()
        chart = self.assemble(
            audio_meta, inp, charts, canonical_file=f"{STAGE_DIRS['audio']}/{stage0.CANONICAL_NAME}"
        )
        summary, detail = stage6.run(chart, audio, cfg, sorted(set(self.notices)))
        chart["validation"] = summary
        detail["stage_seconds"] = {k: round(v, 3) for k, v in self.timings.items()}
        chart_path, val_path = work / "chart.json", work / "validation.json"
        write_json(chart_path, chart)
        write_json(val_path, {k: v for k, v in detail.items() if k != "stage_seconds"})
        write_json(
            work / "run.json",
            {
                "source": str(source),
                "profile": self.profile.name,
                "stage_seconds": detail["stage_seconds"],
            },
        )
        self.timings["validate"] = time.perf_counter() - t0

        result = RunResult(
            song_id,
            work,
            chart_path,
            val_path,
            chart,
            detail["valid"],
            detail["errors"],
            dict(self.timings),
            split_event_ids=frozenset(e["id"] for e in inp.split_events or []),
        )
        if out_dir is not None:
            out_dir = Path(out_dir)
            out_dir.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(
                work / STAGE_DIRS["audio"] / stage0.CANONICAL_NAME, out_dir / stage0.CANONICAL_NAME
            )
            out_chart = {
                **chart,
                "audio": {**chart["audio"], "canonical_file": stage0.CANONICAL_NAME},
            }
            write_json(out_dir / "chart.json", out_chart)
            shutil.copyfile(val_path, out_dir / "validation.json")
            result.out_dir = out_dir
        return result

    def assemble(
        self, audio_meta: dict, inp: StageInputs, charts: list[dict], canonical_file: str
    ) -> dict:
        return {
            "format": "m2m-chart/1.0",
            "audio": {**audio_meta["audio"], "canonical_file": canonical_file},
            "sync_convention": self.profile.sync_convention,
            "tempo_map": inp.tempo_map,
            "sections": inp.sections,
            "events": lattice.sorted_events([*inp.events, *(inp.split_events or [])]),
            "charts": charts,
            "provenance": {
                "pipeline": {
                    "name": "m2m",
                    "version": m2m.__version__,
                    "git_sha": git_sha(),
                    "profile": self.profile.name,
                    "config_sha256": self.profile.config_sha256(),
                },
                "models": dict(sorted(self.models.items())),
                "created_utc": utc_now(),
            },
        }
