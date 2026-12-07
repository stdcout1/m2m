"""Bias calibration harness (handoff, rule 2; tracks/_COMMON.md, rule 4).

Frame-centre conventions, resamplers and receptive fields all shift time. Do not reason
about them: run the backend on audio with known event times, take the median signed error
(backend minus truth) as its bias, store it in m2m/calibration/<model_id>.json, and let the
pipeline subtract it. A bias that differs by more than STABLE_SPREAD_MS between calibration
cases is flagged as unstable, not tuned by hand.

Default cases: Tier A click tracks at integer BPM, lossless variant (bench/BENCHMARK.md).
Calibrate with the backend's default parameters; a profile that changes timing-relevant
parameters needs its own instance name and its own calibration.
"""

from __future__ import annotations

import tempfile
from fractions import Fraction
from pathlib import Path

import numpy as np

from m2m import audio as audio_io
from m2m import lattice, stage0
from m2m.jsonio import read_json, utc_now, write_json
from m2m.metrics import SOFT_CLASSES, _match
from m2m.paths import tier_a_dir
from m2m.stages import StageInputs, calibration_path, make_backend
from m2m.timebase import TempoMap

DEFAULT_CASES = ("click_120", "click_150", "click_174")
STABLE_SPREAD_MS = 1.0
MATCH_MS = 50.0


def _case_errors(model_id: str, case_dir: Path, work: Path, params: dict | None) -> list[float]:
    """Signed errors in ms (backend minus truth) for one case, with no bias applied."""
    truth = read_json(case_dir / "truth.chart.json")
    meta = stage0.run(case_dir / "mix.flac", work / "00_audio")
    audio = audio_io.load(work / "00_audio" / stage0.CANONICAL_NAME)
    sr = audio.sample_rate
    ms = 1000.0 / sr
    true_samples = np.array(
        sorted({e["sample"] for e in truth["events"] if e["class"] not in SOFT_CLASSES}),
        dtype=np.float64,
    )
    stage, key = model_id.split(".", 1)

    if model_id in lattice.REFINE_MODEL_IDS:
        cfg = lattice.settings({"refine_rule": lattice.REFINE_MODEL_IDS[model_id]})
        env = lattice.refine_envelope(audio.mono(), sr, cfg)
        radius = cfg["refine_window_ms"] * sr / 1000.0
        errs = []
        for s in true_samples:
            hit = lattice.refine_time(env, s, radius, cfg["refine_rule"])
            if hit is not None:
                errs.append((hit[0] - s) * ms)
        return errs

    inp = StageInputs(audio=audio, audio_meta=meta, work_dir=work)
    backend = make_backend(stage, key, params)
    out = work / stage
    out.mkdir(parents=True, exist_ok=True)
    if stage == "events":
        est = np.array(sorted(c["sample"] for c in backend.detect(inp, out)), dtype=np.float64)
        return [(est[j] - true_samples[i]) * ms for i, j in _match(true_samples, est, sr, MATCH_MS)]
    if stage == "tempo":
        _beats, tm = backend.estimate(inp, out)
        P = TempoMap(tm["anchors"])
        T = TempoMap(truth["tempo_map"]["anchors"])
        errs = []
        first = int(np.ceil(float(T.beat_exact(0))))
        last = int(np.floor(float(T.beat_exact(audio.num_samples - 1))))
        for k in range(first, last + 1):
            s = T.grid_sample(Fraction(k))
            nearest = P.grid_sample(Fraction(round(P.beat_exact(s))))
            if abs(nearest - s) * ms <= MATCH_MS:
                errs.append((nearest - s) * ms)
        return errs
    raise ValueError(
        f"{model_id}: only events, tempo and lattice.refine backends have a timing bias"
    )


def calibrate(
    model_id: str,
    dataset: Path | None = None,
    cases: tuple[str, ...] = DEFAULT_CASES,
    params: dict | None = None,
    write: bool = True,
    log=print,
) -> dict:
    dataset = Path(dataset or tier_a_dir())
    if not (dataset / "index.json").exists():
        raise FileNotFoundError(f"{dataset} has no index.json: run m2m synth first")
    if model_id.startswith("stems."):
        # A separator's bias is measured against the true stems of the Tier A songs, not on
        # click tracks (m2m.sepeval, "separator").
        from m2m import sepeval

        stem_cases = sepeval.CALIBRATION_CASES if cases == DEFAULT_CASES else cases
        return sepeval.calibrate_separator(model_id, dataset, stem_cases, params, write, log)
    index = read_json(dataset / "index.json")
    if model_id in lattice.REFINE_MODEL_IDS:
        version = lattice.REFINE_RULES[lattice.REFINE_MODEL_IDS[model_id]][1].version
    else:
        stage, key = model_id.split(".", 1)
        version = make_backend(stage, key, params).info.version

    per_case, pooled = {}, []
    with tempfile.TemporaryDirectory() as tmp:
        for case in cases:
            errs = _case_errors(model_id, dataset / case, Path(tmp) / case, params)
            per_case[case] = {
                "n": len(errs),
                "median_ms": float(np.median(errs)) if errs else None,
                "mad_ms": float(np.median(np.abs(np.asarray(errs) - np.median(errs))))
                if errs
                else None,
            }
            pooled += errs
            log(f"  {case}: n={len(errs)} median={per_case[case]['median_ms']}")
    if not pooled:
        raise RuntimeError(f"{model_id}: no matched events; cannot calibrate")
    medians = [c["median_ms"] for c in per_case.values() if c["median_ms"] is not None]
    spread = max(medians) - min(medians)
    bias = float(np.median(pooled))
    record = {
        "model_id": model_id,
        "version": version,
        "bias_ms": bias,
        "bias_samples_at_44100": round(bias * 44.1),
        "n": len(pooled),
        "mad_ms": float(np.median(np.abs(np.asarray(pooled) - bias))),
        "spread_between_cases_ms": spread,
        "stable": spread <= STABLE_SPREAD_MS,
        "per_case": per_case,
        "params": params or "defaults",
        "dataset": {
            "name": index["dataset"],
            "generator_version": index["generator_version"],
            "cases": list(cases),
            "variant": "flac",
        },
        "method": "median signed error (backend minus truth), pairs matched within 50 ms, no bias applied",
        "created_utc": utc_now(),
    }
    if write:
        write_json(calibration_path(model_id), record)
    return record
