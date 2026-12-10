"""Calibrate lattice.bass808 (m2m.sustain's bass-stem 808 notes): the bias of each attack path.

Track S's 808 set (`tier_a_808`, FLAC) has exact 808 onsets: each 808's truth sample is its
tone's first sample (a kick for four cases, a bass note for layered_130). For every 808 this
runs m2m.sustain.bass_attacks with no bias on the separated bass stem the pipeline gives the
lattice (BS-RoFormer SW, read from a work directory that already holds the separation),
searching around the true onset, and takes the median signed error (path minus truth) per
path: `attack` (attack start from a quiet point) and `flux` (flux peak). A path whose case
medians differ by more than calibrate.STABLE_SPREAD_MS is reported unstable, not tuned.
The same is measured on the true stem that carries the 808 (drums, or bass for
layered_130), for the record: the difference is the separator's shift.

The 808 set is also where the events are evaluated (docs/tracks/E.md says so); the bias is
one number per path.

Usage:
  python scripts/track_e/calibrate_bass808.py --work shared/cache/track_e/work_split808 [--dry-run]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

from m2m import audio as audio_io
from m2m import sustain
from m2m.calibrate import STABLE_SPREAD_MS
from m2m.jsonio import read_json, sha256_file, utc_now, write_json
from m2m.paths import datasets_dir
from m2m.stages import calibration_path

STEMS_MODEL = "bs_roformer_sw"
ZERO = {"attack": 0.0, "flux": 0.0}


def mono(path: Path) -> np.ndarray:
    return audio_io.load(path).mono().astype(np.float64)


def truth_808s(truth: dict, layered: bool) -> list[int]:
    return sorted(
        {
            int(e["sample"])
            for e in truth["events"]
            if (e["stem"] == "bass" if layered else e["class"] == "kick")
        }
    )


def summary(errs: dict[str, list[float]]) -> dict:
    pooled = [v for vs in errs.values() for v in vs]
    if not pooled:
        return {"n": 0, "bias_ms": None}
    bias = float(np.median(pooled))
    dev = np.abs(np.asarray(pooled) - bias)
    per_case = {
        c: {"n": len(v), "median_ms": round(float(np.median(v)), 4)} for c, v in errs.items() if v
    }
    medians = [c["median_ms"] for c in per_case.values()]
    spread = max(medians) - min(medians)
    return {
        "bias_ms": round(bias, 4),
        "n": len(pooled),
        "mad_ms": round(float(np.median(dev)), 4),
        "p95_abs_dev_ms": round(float(np.percentile(dev, 95)), 4),
        "spread_between_cases_ms": round(spread, 4),
        "stable": spread <= STABLE_SPREAD_MS,
        "per_case": per_case,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--work", required=True, help="work directory holding the 808 set's separation")
    ap.add_argument("--dataset", default=str(datasets_dir() / "tier_a_808"))
    ap.add_argument("--dry-run", action="store_true", help="print, do not write the calibration")
    a = ap.parse_args(argv)
    dataset, work = Path(a.dataset), Path(a.work)
    index = read_json(dataset / "index.json")
    items = [i for i in index["items"] if i["variant"] == "flac"]
    errs: dict[str, dict[str, dict[str, list[float]]]] = {
        s: {"attack": {}, "flux": {}} for s in ("separated", "true")
    }
    for item in items:
        case = item["case"]
        truth = read_json(dataset / item["truth"])
        sr = truth["audio"]["sample_rate"]
        layered = bool(read_json(dataset / case / "case.json")["spec"].get("layered"))
        onsets = truth_808s(truth, layered)
        sid = sha256_file(dataset / item["file"])[:16]
        sep = work / sid / "10_stems" / STEMS_MODEL / "bass.flac"
        if not sep.exists():
            print(f"{case}: no separated bass stem at {sep}", file=sys.stderr)
            return 1
        true = dataset / case / "stems" / ("bass.flac" if layered else "drums.flac")
        for name, path in (("separated", sep), ("true", true)):
            found = sustain.bass_attacks(mono(path), sr, [float(s) for s in onsets], ZERO)
            for s, (t, _raw, p, _c) in zip(onsets, found, strict=True):
                if t is not None:
                    errs[name][p].setdefault(case, []).append((t - s) * 1000.0 / sr)
    paths = {p: summary(errs["separated"][p]) for p in ("attack", "flux")}
    true_paths = {p: summary(errs["true"][p]) for p in ("attack", "flux")}
    flux = paths["flux"]
    record = {
        "model_id": sustain.BASS_MODEL_ID,
        "version": sustain.BASS_VERSION,
        "bias_ms": flux["bias_ms"],
        "bias_samples_at_44100": round(flux["bias_ms"] * 44.1),
        "n": paths["attack"]["n"] + flux["n"],
        "mad_ms": flux["mad_ms"],
        "spread_between_cases_ms": flux["spread_between_cases_ms"],
        "stable": all(v["stable"] for v in paths.values() if v["n"]),
        "paths": paths,
        "true_stems": true_paths,
        "params": {"attack": sustain.BASS_ATTACK, "flux": sustain.BASS_FLUX},
        "dataset": {
            "name": index["dataset"],
            "generator_version": index["generator_version"],
            "cases": [i["case"] for i in items],
            "variant": "flac",
            "stems": f"stems.{STEMS_MODEL} (separated)",
        },
        "method": "per 808 of the set: m2m.sustain.bass_attacks with no bias, searching around "
        "the true onset, on the separated bass stem; each path's median of (time - truth). "
        "bias_ms is the flux path's (the one most 808s take); true_stems: the same on the true "
        "stem carrying the 808, for the separator's shift.",
        "created_utc": utc_now(),
    }
    print(
        json.dumps({k: record[k] for k in ("bias_ms", "stable", "paths", "true_stems")}, indent=1)
    )
    if not a.dry_run:
        out = calibration_path(sustain.BASS_MODEL_ID)
        write_json(out, record)
        print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
