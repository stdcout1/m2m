"""Calibrate lattice.ring (m2m.ring's ring-out ends): the end bias of each class.

Track E's cymbal set (`tier_a_ring`, FLAC) has exact ends: each ringing hit's 20 dB point, a
choke's, or the next hit of its piece (m2m.synth_ring). For every ringing hit whose true end
is a fade or a choke, this runs m2m.ring.lengths with no bias at the true hits (classes only,
as the lattice sees them) on the separated drum stem the pipeline gives the lattice
(BS-RoFormer SW, from a work directory that already holds the separation), and takes the
median signed end error (measured minus true) per class over the hits that m2m.ring also ends
by a fade or a choke. Next-hit ends are hit times and take no bias. Case medians that differ
by more than calibrate.STABLE_SPREAD_MS mark the class unstable: reported, not tuned. The same
is measured on the true drum stem, for the record: the difference is the separator's.

Usage:
  python scripts/track_e/calibrate_ring.py --work shared/cache/track_e/work_ring [--dry-run]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from m2m import ring  # noqa: E402
from m2m.audio import read_pcm16  # noqa: E402
from m2m.calibrate import STABLE_SPREAD_MS  # noqa: E402
from m2m.jsonio import read_json, sha256_file, utc_now, write_json  # noqa: E402
from m2m.paths import datasets_dir  # noqa: E402
from m2m.stages import calibration_path  # noqa: E402

STEMS_MODEL = "bs_roformer_sw"
ENDS = ("fade", "choke")


def mono(path: Path) -> tuple[np.ndarray, int]:
    pcm, sr = read_pcm16(path)
    return pcm.astype(np.float64).mean(axis=1) / 32768.0, sr


def errors(x: np.ndarray, sr: int, truth: dict, rings: list[dict]) -> dict[str, list[float]]:
    """class -> signed end errors (ms) of the hits both truth and m2m.ring end by fade or choke.
    The crash cues are off (every cymbal hit rings): the bias is the end rule's, whichever hits
    the cues keep."""
    cfg = ring.settings({"crash": None})
    classes = tuple(cfg["bands_hz"])  # every class with a band, opt-in ones too (the hi-hat)
    hits = sorted(
        {
            (e["sample"], e["class"])
            for e in truth["events"]
            if e["stem"] == "drums" and e["class"] in classes
        }
    )
    true = {}
    for g in rings:
        k = (g["sample"], g["class"])
        if k not in true or g["end_sample"] > true[k]["end_sample"]:
            true[k] = g
    out: dict[str, list[float]] = {c: [] for c in classes}
    for (s, c), (length, rule) in zip(hits, ring.lengths(hits, x, sr, len(x), cfg), strict=True):
        g = true.get((s, c))
        if g is None or length is None or rule not in ENDS or g["end_rule"] not in ENDS:
            continue
        out[c].append((s + length - g["end_sample"]) * 1000.0 / sr)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--work", required=True, help="work directory holding tier_a_ring's separation")
    ap.add_argument("--dataset", default=str(datasets_dir() / "tier_a_ring"))
    ap.add_argument("--dry-run", action="store_true", help="print, do not write the calibration")
    a = ap.parse_args()
    ds = Path(a.dataset)
    index = read_json(ds / "index.json")
    sep: dict[str, dict[str, list[float]]] = {}
    clean: dict[str, dict[str, list[float]]] = {}
    for d in sorted(Path(a.work).iterdir()):
        if not (d / "run.json").exists():
            continue
        src = read_json(d / "run.json")["source"]
        if "tier_a_ring/" not in src or not src.endswith("mix.flac"):
            continue
        case = src.split("/")[-2]
        truth = read_json(ds / case / "truth.chart.json")
        rings = read_json(ds / case / "case.json")["rings"]
        x, sr = mono(d / "10_stems" / STEMS_MODEL / "drums.flac")
        sep[case] = errors(x, sr, truth, rings)
        y, _ = mono(ds / case / "stems" / "drums.flac")
        clean[case] = errors(y, sr, truth, rings)
    if not sep:
        sys.exit(f"no tier_a_ring flac item with a separation in {a.work}")
    classes = {}
    for c in ring.DEFAULTS["bands_hz"]:
        allv = [v for case in sep for v in sep[case][c]]
        per_case = {
            case: {"n": len(sep[case][c]), "median_ms": round(float(np.median(sep[case][c])), 3)}
            for case in sep
            if sep[case][c]
        }
        meds = [v["median_ms"] for v in per_case.values()]
        spread = round(float(max(meds) - min(meds)), 3) if meds else None
        cl = [v for case in clean for v in clean[case][c]]
        classes[c] = {
            "bias_ms": round(float(np.median(allv)), 3) if allv else 0.0,
            "n": len(allv),
            "mad_ms": round(float(np.median(np.abs(np.array(allv) - np.median(allv)))), 3)
            if allv
            else None,
            "p95_abs_dev_ms": round(
                float(np.percentile(np.abs(np.array(allv) - np.median(allv)), 95)), 3
            )
            if allv
            else None,
            "spread_between_cases_ms": spread,
            "stable": bool(allv) and spread is not None and spread <= STABLE_SPREAD_MS,
            "per_case": per_case,
            "true_stem": {"bias_ms": round(float(np.median(cl)), 3) if cl else None, "n": len(cl)},
            **({} if allv else {"note": "no fade or choke ends in the set: no bias removed"}),
        }
    top = classes["cymbal"]
    rec = {
        "model_id": ring.MODEL_ID,
        "version": ring.VERSION,
        "bias_ms": top["bias_ms"],
        "bias_samples_at_44100": round(top["bias_ms"] * 44.1),
        "n": top["n"],
        "mad_ms": top["mad_ms"],
        "spread_between_cases_ms": top["spread_between_cases_ms"],
        "stable": top["stable"],
        "classes": classes,
        "data": {
            "dataset": index["dataset"],
            "items_sha256": index["items_sha256"],
            "variant": "flac",
            "stems": f"stems.{STEMS_MODEL} (separated)",
            "settings": {
                **{k: v for k, v in ring.DEFAULTS.items() if k != "end_bias"},
                "crash": None,
            },
            "code_sha256": sha256_file(Path(ring.__file__)),
        },
        "method": "per ringing hit of the set whose true end is a fade or a choke and which "
        "m2m.ring ends the same way: m2m.ring.lengths with no bias at the true hits (classes "
        "only, crash cues off) on the separated drum stem; each class's median of (end - true "
        "end). bias_ms is the cymbal class's; true_stem: the same on the true drum stem.",
        "created_utc": utc_now(),
    }
    import json

    print(json.dumps(rec, indent=1))
    if not a.dry_run:
        out = calibration_path(ring.MODEL_ID)
        write_json(out, rec)
        print(f"wrote {out}")


if __name__ == "__main__":
    main()
