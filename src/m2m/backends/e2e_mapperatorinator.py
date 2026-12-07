"""End-to-end reference: Mapperatorinator v32 osu! beatmaps, converted to the canonical format.

The brief's `e2e_reference`: an end-to-end generator run on the same songs as the modular
pipeline, its output brought into the same format so the two architectures are benchmarked
on identical items (bench/BENCHMARK.md, "Whole-pipeline profiles"). Here the generator fixes
the time of every note itself; nothing is refined against the audio.

Generator (read 2026-12-07): github.com/OliBomby/Mapperatorinator, commit d31a634 (code MIT,
LICENSE "Copyright (c) 2024 OliBomby"), cloned to shared/models/mapperatorinator; weights
huggingface.co/OliBomby/Mapperatorinator-v32 revision 74f2258 (model card "license: mit";
trained on the project-riz/osu-beatmaps dataset), root model and the gamemode=0 fine-tune in
shared/models/mapperatorinator-v32 (1.7 GB). A 219M-parameter Whisper-style encoder-decoder:
16 kHz mono mel frames in, timing points and hit objects out, 10 ms time tokens resnapped
to the generated timing. Environment shared/envs/mapperatorinator (Python 3.11, torch
2.10 CPU, the repository's requirements without its GUI extras). On CPU it runs in
fp32 with SDPA attention (its own fallbacks).

How it runs: the repository's own CLI (`inference.py`, Hydra config v32, through
m2m/mapperatorinator_launch.py, which fixes one local-path bug), once per tier
with that tier's star rating, on a 16-bit WAV of the canonical PCM, so osu! time 0 is
canonical sample 0 (pydub reads the WAV and resamples it to 16 kHz inside the generator; the
calibrated bias covers that). Each run generates its own timing points first, then the hit
objects. Outputs are cached in shared/cache/mapperatorinator/<key>/, keyed by the PCM hash,
the generation settings and the code and weight revisions, because one song takes minutes
and the tempo, events and selector backends below all read the same files. Generation
holds the shared heavy-inference lock (tracks/_COMMON.md, rule 10).

Backends (one family, the same `params` in all three):
- tempo.mapperatorinator: the red lines of the `timing_tier` beatmap as the tempo map
  (m2m.osu.tempo_map).
- events.mapperatorinator: every distinct (start, duration) hit object over all tiers as an
  event, class "onset" on the mixture, `refine: False` (the generator's time is kept), so
  the bias removed is the generator's own.
- select.mapperatorinator: each tier's hit objects as notes on those events; sliders,
  spinners and holds become holds. Tiers are not subsets of each other: each difficulty is
  generated independently, which is what the generator does.
"""

from __future__ import annotations

import fcntl
import os
import shutil
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path

from m2m import osu
from m2m.jsonio import read_json, sha256_json, write_json
from m2m.paths import shared_dir
from m2m.stages import (
    BackendInfo,
    EventsBackend,
    SelectorBackend,
    StageInputs,
    TempoBackend,
    register,
)
from m2m.timebase import beat_to_fraction

REPO_COMMIT = "d31a634710945d74eb8efb72d54c0ea85a6d60c2"
WEIGHTS_REVISION = "74f22583400d259bf424819e11027c17933efe54"
WEIGHTS_SHA256 = "a79fd39a72f2ae814b397f8b4c991fac0b5faa9fbaca3f8f0df91289b23b9707"  # root
WEIGHTS_SHA256_GAMEMODE0 = "dc60cf15609a1e93bf2280b360f00ba30b833c8e95d088db21babe44e1c4d6e9"
# The model's config builds its backbone from these Whisper configs on the Hub (config.json
# only, Apache-2.0); kept in shared/models/hf_cache so runs are offline.
WHISPER_CONFIGS = {
    "whisper-small": "973afd24965f72e36ca33b3055d56a652f456b4d",
    "whisper-base": "e37978b90ca9030d5170a5c07aadb050351a65bb",
}
RUNNER_VERSION = "2"  # 2: through m2m/mapperatorinator_launch.py

# Star ratings per tier: chosen so the generator's density lands near the placeholder
# targets (docs/tracks/C.md has the measurement). `nps` is the placeholder target, for
# density_err only.
DEFAULT_TIERS = [
    {"tier": "easy", "level": 2, "difficulty": 2.0, "nps": 1.5},
    {"tier": "normal", "level": 4, "difficulty": 3.0, "nps": 3.0},
    {"tier": "hard", "level": 7, "difficulty": 4.5, "nps": 5.0},
    {"tier": "expert", "level": 9, "difficulty": 6.0, "nps": 7.5},
]
DEFAULTS = {
    "tiers": DEFAULT_TIERS,
    "gamemode": 0,
    "year": 2023,
    "seed": 0,
    "threads": 6,
    "heavy_lock": True,
    "timing_tier": None,  # the tier whose timing points become the tempo map; default hardest
    "time_basis": "grid",
}
INFO = dict(
    name="Mapperatorinator v32",
    version="0.1.0",
    license="MIT",
    license_class="permissive",
    deterministic=True,
    environment="shared/envs/mapperatorinator",
    weights_sha256=WEIGHTS_SHA256,
    notes="code d31a634 MIT; weights OliBomby/Mapperatorinator-v32@74f2258 MIT (model card); "
    f"gamemode=0 weights sha256 {WEIGHTS_SHA256_GAMEMODE0}",
)


LAUNCHER = Path(__file__).resolve().parents[1] / "mapperatorinator_launch.py"


def hf_cache_dir() -> Path:
    return shared_dir() / "models" / "hf_cache"


def repo_dir() -> Path:
    return shared_dir() / "models" / "mapperatorinator"


def weights_dir() -> Path:
    return shared_dir() / "models" / "mapperatorinator-v32"


def env_python() -> Path:
    return shared_dir() / "envs" / "mapperatorinator" / "bin" / "python"


def cache_root() -> Path:
    return shared_dir() / "cache" / "mapperatorinator"


@contextmanager
def _heavy_lock(enabled: bool):
    if not enabled:
        yield
        return
    path = shared_dir() / "cache" / "heavy.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


def _pcm_sha256(inp: StageInputs) -> str:
    meta = inp.audio_meta.get("audio", {}) if inp.audio_meta else {}
    if "pcm_sha256" in meta:
        return meta["pcm_sha256"]
    from m2m.audio import pcm_sha256

    return pcm_sha256(inp.audio.pcm)


def generation_key(inp: StageInputs, params: dict) -> tuple[str, dict]:
    material = {
        "pcm_sha256": _pcm_sha256(inp),
        "sample_rate": inp.audio.sample_rate,
        "gamemode": params["gamemode"],
        "year": params["year"],
        "seed": params["seed"],
        "difficulties": {t["tier"]: t["difficulty"] for t in params["tiers"]},
        "repo_commit": REPO_COMMIT,
        "weights_revision": WEIGHTS_REVISION,
        "runner": RUNNER_VERSION,
    }
    return sha256_json(material)[:16], material


def generate(inp: StageInputs, params: dict, log=None) -> tuple[dict[str, Path], dict]:
    """{tier: .osu path} for the song, generating what the cache lacks."""
    key, material = generation_key(inp, params)
    d = cache_root() / key
    done = d / "done.json"
    if done.exists():
        rec = read_json(done)
        return {t: d / f for t, f in rec["files"].items()}, rec
    py = env_python()
    for need in (
        py,
        repo_dir() / "inference.py",
        weights_dir() / "model.safetensors",
        *(
            hf_cache_dir() / f"models--openai--{m}" / "snapshots" / r / "config.json"
            for m, r in WHISPER_CONFIGS.items()
        ),
    ):
        if not need.exists():
            raise FileNotFoundError(f"{need} missing (docs/tracks/C.md, 'Mapperatorinator setup')")
    d.mkdir(parents=True, exist_ok=True)
    wav = d / "audio.wav"
    _write_wav(inp, wav)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTHON", "VIRTUAL_ENV"))}
    threads = str(params["threads"])
    env.update(
        OMP_NUM_THREADS=threads,
        MKL_NUM_THREADS=threads,
        HF_HUB_CACHE=str(hf_cache_dir()),
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        WANDB_MODE="disabled",
    )
    files, runs = {}, {}
    with _heavy_lock(params["heavy_lock"]):
        for t in params["tiers"]:
            tdir = d / f"run_{t['tier']}"
            shutil.rmtree(tdir, ignore_errors=True)
            cmd = [
                str(py),
                str(LAUNCHER),
                f"audio_path={wav}",
                f"output_path={tdir}",
                f"gamemode={params['gamemode']}",
                f"difficulty={t['difficulty']}",
                f"year={params['year']}",
                f"seed={params['seed']}",
                "device=cpu",
                f"model_path={weights_dir()}",
                f"hydra.run.dir={tdir / 'hydra'}",
            ]
            t0 = time.perf_counter()
            proc = subprocess.run(
                cmd, cwd=repo_dir(), env=env, capture_output=True, text=True, check=False
            )
            wall = time.perf_counter() - t0
            (d / f"log_{t['tier']}.txt").write_text(proc.stdout + "\n" + proc.stderr)
            if proc.returncode != 0:
                raise RuntimeError(
                    f"Mapperatorinator failed for tier {t['tier']}: {proc.stderr[-2000:]}"
                )
            out = sorted(tdir.glob("beatmap*.osu"))
            if len(out) != 1:
                raise RuntimeError(f"expected one .osu in {tdir}, found {len(out)}")
            name = f"{t['tier']}.osu"
            shutil.move(out[0], d / name)
            shutil.rmtree(tdir, ignore_errors=True)
            files[t["tier"]] = name
            runs[t["tier"]] = {"wall_s": wall, "difficulty": t["difficulty"]}
            if log:
                log(f"    mapperatorinator {t['tier']}: {wall:.0f} s")
    wav.unlink(missing_ok=True)
    rec = {
        "key": key,
        "material": material,
        "files": files,
        "runs": runs,
        "audio_s": inp.audio.num_samples / inp.audio.sample_rate,
        "threads": params["threads"],
        "command": "python m2m/mapperatorinator_launch.py audio_path=... output_path=... gamemode= difficulty= "
        "year= seed= device=cpu model_path=shared/models/mapperatorinator-v32",
    }
    write_json(done, rec)
    return {t: d / f for t, f in files.items()}, rec


def _write_wav(inp: StageInputs, path: Path) -> None:
    import soundfile as sf

    sf.write(path, inp.audio.pcm, inp.audio.sample_rate, subtype="PCM_16", format="WAV")


def _timing_tier(params: dict) -> str:
    if params.get("timing_tier"):
        return params["timing_tier"]
    return max(params["tiers"], key=lambda t: t["level"])["tier"]


def _objects_by_tier(inp: StageInputs, params: dict) -> dict[str, list]:
    files, _ = generate(inp, params)
    sr = inp.audio.sample_rate
    return {t: osu.objects(osu.read(p), sr) for t, p in sorted(files.items())}


@register
class MapperatorinatorTempo(TempoBackend):
    key = "mapperatorinator"
    info = BackendInfo(
        role="tempo map from generated osu! timing points", measures_time=True, **INFO
    )
    defaults = DEFAULTS

    def estimate(self, inp: StageInputs, out_dir: Path) -> tuple[dict, dict]:
        files, rec = generate(inp, self.params)
        tier = _timing_tier(self.params)
        bm = osu.read(files[tier])
        tm = osu.tempo_map(bm, inp.audio.sample_rate, inp.audio.num_samples)
        raw = {
            "timing_tier": tier,
            "red_lines": [
                {
                    "time_ms": str(tp.time_ms),
                    "beat_length_ms": str(tp.beat_length),
                    "meter": tp.meter,
                }
                for tp in bm.red_lines
            ],
            "generation": {k: rec[k] for k in ("key", "runs", "audio_s")},
        }
        return raw, tm


@register
class MapperatorinatorEvents(EventsBackend):
    key = "mapperatorinator"
    info = BackendInfo(role="hit objects of generated osu! beatmaps", measures_time=True, **INFO)
    defaults = DEFAULTS

    def detect(self, inp: StageInputs, out_dir: Path) -> list[dict]:
        seen: dict[tuple[int, int | None], set[str]] = {}
        for tier, objs in _objects_by_tier(inp, self.params).items():
            for s, dur, _h in objs:
                seen.setdefault((s, dur), set()).add(tier)
        n_tiers = len(self.params["tiers"])
        rows = []
        for (s, dur), tiers in sorted(seen.items(), key=lambda kv: (kv[0][0], kv[0][1] or 0)):
            row = {
                "sample": s,
                "stem": "mix",
                "class": "onset",
                # How many difficulties place it: a crude salience, for display.
                "strength": len(tiers) / n_tiers,
                "confidence": 1.0,
                "timing_confidence": 0.5,
                "refine": False,
            }
            if dur:
                row["duration_samples"] = dur
            rows.append(row)
        write_json(out_dir / "objects.json", {"n_events": len(rows)})
        return rows


@register
class MapperatorinatorSelector(SelectorBackend):
    key = "mapperatorinator"
    info = BackendInfo(role="notes of generated osu! beatmaps, one per tier", **INFO)
    defaults = {**DEFAULTS, "support_threshold": 0.5, "events_source": "events.mapperatorinator"}

    def select(self, inp: StageInputs, out_dir: Path) -> list[dict]:
        p = self.params
        by_tier = _objects_by_tier(inp, p)
        mine = [e for e in inp.events or [] if e["source"] == p["events_source"]]
        if not mine:
            raise ValueError(f"no lattice events from {p['events_source']}")
        # The pipeline removed the events backend's bias: raw_sample = generator sample - bias.
        all_starts = sorted(s for objs in by_tier.values() for s, _d, _h in objs)
        shift = all_starts[0] - min(e["raw_sample"] for e in mine)
        index = {(e["raw_sample"], e.get("duration_samples")): e for e in mine}
        sr = inp.audio.sample_rate
        span_s = max((max(e["sample"] for e in mine) - min(e["sample"] for e in mine)) / sr, 1.0)
        charts, report = [], {"shift_samples": shift}
        for t in p["tiers"]:
            notes, missing, dupes, seen = [], 0, 0, set()
            for s, dur, h in by_tier.get(t["tier"], []):
                e = index.get((s - shift, dur))
                if e is None:
                    missing += 1
                    continue
                if e["id"] in seen:
                    dupes += 1
                    continue
                seen.add(e["id"])
                note = {"event": e["id"], "type": "tap", "lane": None}
                if h.kind != "circle" and "end_beat" in e:
                    if beat_to_fraction(e["end_beat"]) > beat_to_fraction(e["beat"]):
                        note["type"], note["end_beat"] = "hold", e["end_beat"]
                notes.append((e["sample"], e["id"], note))
            notes.sort(key=lambda x: (x[0], x[1]))
            report[t["tier"]] = {
                "objects": len(by_tier.get(t["tier"], [])),
                "missing": missing,
                "duplicates": dupes,
            }
            charts.append(
                {
                    "id": t["tier"],
                    "tier": t["tier"],
                    "level": t["level"],
                    "time_basis": p["time_basis"],
                    "selector": self.model_id,
                    "notes": [n for _s, _i, n in notes],
                    "stats": {
                        "notes": len(notes),
                        "holds": sum(1 for *_x, n in notes if n["type"] == "hold"),
                        "target_nps": t.get("nps", 0.0),
                        "nps": len(notes) / span_s,
                        "span_s": span_s,
                        "star_rating": t["difficulty"],
                        "support_threshold": p["support_threshold"],
                    },
                }
            )
        write_json(out_dir / "selection.json", report)
        return charts
