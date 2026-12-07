"""Tempo maps against human-annotated beats (Tier B: tier_b_harmonix), track T.

    python scripts/tempo_vs_annotated_beats.py --dataset shared/datasets/tier_b_harmonix \
        --work shared/cache/track_t/harmonix_work --out shared/results/T/harmonix/<file>.json \
        VARIANT [VARIANT ...]

Reads each song's predicted chart from the work directories that `m2m bench --keep-work
WORK/VARIANT` keeps (one per song, named by the first 16 hex digits of the FLAC's sha256).

`m2m bench`'s tempo metrics compare beat k of one map with beat k of the other. On real
songs that numbering rarely agrees: uploads carry video intros, and annotations start at a
pickup or at the first downbeat of the annotated audio. So this script matches by time:

- **Level.** The median ratio of the annotated beat period to the predicted one over the
  annotated intervals: same, double, half, 3:2, 2:3 or other.
- **Timing at the annotated level.** Every annotated beat against the nearest predicted beat:
  the predicted beats as they are (same), every other one with the better-fitting parity
  (double), or with midpoints added (half). Signed error = predicted - annotated, in ms.
  Hit rates are given raw, after removing one constant for all songs, and after removing
  each song's own median (the agreement of the grids, whatever the convention).
- **Drift.** The median error over the last third of the annotated beats minus the first.
- **Bar lines.** Annotated downbeats against predicted bar lines within 70 ms (recall and
  precision), and a class: right (both at least 0.9), shifted by n beats, bars of another
  length, or partly right.
"""

from __future__ import annotations

import argparse
import json
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "spec"))
from validate_chart import BarGrid, TempoMap, beat_to_fraction  # noqa: E402

TOLS = (5, 10, 20, 50)
LEVELS = (("same", 1.0), ("double", 2.0), ("half", 0.5), ("3:2", 1.5), ("2:3", 2 / 3))


def level_of(ratio: float) -> str:
    for name, x in LEVELS:
        if abs(ratio / x - 1) < 0.04:
            return name
    return "other"


def nearest(grid: np.ndarray, x: np.ndarray) -> np.ndarray:
    i = np.clip(np.searchsorted(grid, x), 1, len(grid) - 1)
    left, right = grid[i - 1], grid[i]
    return np.where(np.abs(x - left) <= np.abs(x - right), left, right)


def predicted_beats(tm: dict, n: int):
    P = TempoMap(tm["anchors"])
    k0 = int(np.ceil(float(P.beat_exact(0)))) - 1
    k1 = int(np.floor(float(P.beat_exact(n - 1)))) + 1
    ks = np.arange(k0, k1 + 1)
    return ks, np.array([float(P.sample_exact(Fraction(int(k)))) for k in ks])


def bar_class(rec, prec, bar_len, shift, numerator) -> str:
    if rec >= 0.9 and prec >= 0.9:
        return "right"
    if abs(bar_len - numerator) >= 0.25:
        return f"bars of {bar_len:.3g} beats (annotated {numerator})"
    if shift:
        return f"shifted {shift} beat(s)"
    return "partly right"


def song(dataset: Path, work: Path, item: dict) -> dict | None:
    case = json.loads((dataset / item["case"] / "case.json").read_text())
    chart_file = work / case["files"]["mix.flac"][:16] / "chart.json"
    if not chart_file.exists():
        return None
    truth = json.loads((dataset / item["truth"]).read_text())
    sr, n = truth["audio"]["sample_rate"], truth["audio"]["num_samples"]
    ttm, ptm = truth["tempo_map"], json.loads(chart_file.read_text())["tempo_map"]
    T = TempoMap(ttm["anchors"])
    tb = np.array([a["sample"] for a in ttm["anchors"]], dtype=float)
    tbars, pbars = BarGrid(ttm["time_signatures"]), BarGrid(ptm["time_signatures"])
    tdown = np.array(
        [a["sample"] for a in ttm["anchors"] if tbars.is_bar_line(beat_to_fraction(a["beat"]))],
        dtype=float,
    )
    ks, ps = predicted_beats(ptm, n)
    pdown = np.array(
        [s for k, s in zip(ks, ps, strict=True) if pbars.is_bar_line(Fraction(int(k)))]
    )

    tper = np.diff(tb)
    mids = (tb[1:] + tb[:-1]) / 2
    j = np.clip(np.searchsorted(ps, mids), 1, len(ps) - 1)
    ratio = float(np.median(tper / (ps[j] - ps[j - 1])))
    level = level_of(ratio)

    t_in = tb[(tb >= ps[0]) & (tb <= ps[-1])]
    grid = None
    if level == "same":
        grid = ps
    elif level == "double":
        grid = min((ps[0::2], ps[1::2]), key=lambda g: np.median(np.abs(nearest(g, t_in) - t_in)))
    elif level == "half":
        grid = np.sort(np.concatenate([ps, (ps[1:] + ps[:-1]) / 2]))
    err = None if grid is None else (nearest(grid, t_in) - t_in) * 1000.0 / sr

    tol = 0.070 * sr
    rec = float(np.mean(np.abs(nearest(pdown, tdown) - tdown) <= tol)) if len(pdown) > 1 else 0.0
    pin = pdown[(pdown >= tb[0] - tol) & (pdown <= tb[-1] + tol)]
    prec = float(np.mean(np.abs(nearest(tdown, pin) - pin) <= tol)) if len(pin) else 0.0
    lens = [
        float(T.beat_exact(round(b)) - T.beat_exact(round(a)))
        for a, b in zip(pin[:-1], pin[1:], strict=True)
    ]
    bar_len = float(np.median(lens)) if lens else float("nan")
    shifts = []
    for x in pin:
        kb, d = Fraction(round(T.beat_exact(round(x)))), 0
        while not tbars.is_bar_line(kb - d) and d < 16:
            d += 1
        shifts.append(d)
    shift = int(np.bincount(shifts).argmax()) if shifts else 0
    numerators = [e["numerator"] for e in ttm["time_signatures"]]
    third = len(err) // 3 if err is not None else 0
    return {
        "case": item["case"],
        "genre": case["harmonix"].get("Genre"),
        "annotated_bpm": float(60.0 * sr / np.median(tper)),
        "ratio": ratio,
        "level": level,
        "median_err_ms": None if err is None else float(np.median(err)),
        "mad_err_ms": None if err is None else float(np.median(np.abs(err - np.median(err)))),
        "drift_ms": None if not third else float(np.median(err[-third:]) - np.median(err[:third])),
        "beat_onset_lag_ms": case.get("beat_onset_lag_ms"),
        "downbeat_recall": rec,
        "downbeat_precision": prec,
        "bars": bar_class(rec, prec, bar_len, shift, numerators[0]),
        "annotated_numerators": numerators,
        "predicted_numerators": [e["numerator"] for e in ptm["time_signatures"]],
        "n_anchors": len(ptm["anchors"]),
        "err_ms": None if err is None else [round(float(x), 3) for x in err],
    }


def summary(rows: list[dict]) -> dict:
    levels = {name: sum(r["level"] == name for r in rows) for name, _ in LEVELS}
    levels["other"] = sum(r["level"] == "other" for r in rows)
    timed = [r for r in rows if r["err_ms"]]
    errs = [np.asarray(r["err_ms"]) for r in timed]
    pooled = np.concatenate(errs)
    c = float(np.median(pooled))
    meds = np.array([np.median(e) for e in errs])
    lag = np.array([r["beat_onset_lag_ms"] for r in timed], dtype=float)

    def hits(e):
        return {f"{t}ms": float(np.mean(np.abs(e) <= t)) for t in TOLS}

    bars: dict[str, int] = {}
    for r in rows:
        bars[r["bars"]] = bars.get(r["bars"], 0) + 1
    drift = np.array([abs(r["drift_ms"]) for r in timed if r["drift_ms"] is not None])
    return {
        "n_songs": len(rows),
        "levels": levels,
        "timing": {
            "n_songs": len(timed),
            "n_beats": int(len(pooled)),
            "pooled_median_ms": c,
            "per_song_median_ms_p10_p25_p50_p75_p90": [
                float(x) for x in np.percentile(meds, [10, 25, 50, 75, 90])
            ],
            "within_song_mad_ms_median": float(np.median([r["mad_err_ms"] for r in timed])),
            "hit_raw": hits(pooled),
            "hit_minus_pooled_constant": hits(pooled - c),
            "hit_minus_per_song_median": hits(np.concatenate([e - np.median(e) for e in errs])),
            "abs_drift_ms_le_1": int(np.sum(drift <= 1)),
            "abs_drift_ms_le_2": int(np.sum(drift <= 2)),
            "corr_per_song_median_vs_beat_onset_lag": (
                float(np.corrcoef(meds, lag)[0, 1]) if np.isfinite(lag).all() else None
            ),
            "per_song_median_minus_lag_ms_p25_p50_p75": (
                [float(x) for x in np.percentile(meds - lag, [25, 50, 75])]
                if np.isfinite(lag).all()
                else None
            ),
        },
        "bars": bars,
        "downbeat_recall_median": float(np.median([r["downbeat_recall"] for r in rows])),
        "downbeat_precision_median": float(np.median([r["downbeat_precision"] for r in rows])),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("variants", nargs="+")
    ap.add_argument("--dataset", type=Path, required=True)
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    index = json.loads((a.dataset / "index.json").read_text())
    out = {"dataset": index["dataset"], "items_sha256": index.get("items_sha256"), "variants": {}}
    for v in a.variants:
        rows = [r for r in (song(a.dataset, a.work / v, it) for it in index["items"]) if r]
        s = summary(rows)
        out["variants"][v] = {"summary": s, "songs": rows}
        print(f"\n### {v}")
        print(json.dumps(s, indent=1))
        for r in rows:
            med = "-" if r["median_err_ms"] is None else f"{r['median_err_ms']:+6.1f}"
            print(
                f"  {r['case']:26s} {r['annotated_bpm']:6.1f} {r['level']:6s} med {med} "
                f"drift {r['drift_ms'] if r['drift_ms'] is None else round(r['drift_ms'], 1)!s:>6s} "
                f"lag {r['beat_onset_lag_ms']!s:>5s} bars {r['bars']}"
            )
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
