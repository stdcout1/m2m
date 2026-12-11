"""Robustness of vocal timing methods to drum bleed in the separated vocal stem (RWC-P).

The drums' times are the work directory's own ADTOF hits (events.adtof_mix candidates, the
drums of the shipped profile), sharper than RWC-P's MIDI. Per method (devrun.py's specs), on
every Basic Pitch vocal note's time (as devlib scores them):
- false onsets: chart onsets matched to no vocal truth at 50 ms; the share of them within
  +-`near_ms` of a drum hit, against the share of all audio time that lies that near a hit
  (what a method blind to drums would show);
- tight truth onsets with a drum hit within +-`near_ms` against those without: matched share
  at 10 ms and the p95 of |error - bias| (pairs at 50 ms).

Usage: robust.py METHOD ... [--data rwc] [--near-ms 15]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import devlib as dl  # noqa: E402
from devrun import load, times  # noqa: E402

from m2m import metrics  # noqa: E402
from m2m.jsonio import read_jsonl  # noqa: E402

DRUM_CLASSES = {"kick", "snare", "hihat", "cymbal", "tom"}


def drum_hits(item: dl.Item) -> np.ndarray:
    f = Path(item.meta["work"]) / "30_events" / "adtof_mix" / "candidates.jsonl"
    rows = read_jsonl(f)
    return np.array(sorted(r["sample"] for r in rows if r["class"] in DRUM_CLASSES), dtype=float)


def near(t: np.ndarray, hits: np.ndarray, w: float) -> np.ndarray:
    if len(hits) == 0 or len(t) == 0:
        return np.zeros(len(t), dtype=bool)
    j = np.clip(np.searchsorted(hits, t), 1, len(hits) - 1)
    d = np.minimum(np.abs(hits[j] - t), np.abs(hits[j - 1] - t))
    return d <= w


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("methods", nargs="+")
    ap.add_argument("--data", default="rwc")
    ap.add_argument("--near-ms", type=float, default=15.0)
    a = ap.parse_args(argv)
    items = load(a.data)
    hits = {it.id: drum_hits(it) for it in items}
    cover = []
    for it in items:
        grid = np.arange(0, len(it.x), it.sr // 1000, dtype=float)
        cover.append(near(grid, hits[it.id], a.near_ms * it.sr / 1000).mean())
    print(f"share of audio time within +-{a.near_ms:g} ms of a drum hit: {np.mean(cover):.3f}")
    print(
        f"{'method':28s} {'false':>6s} {'nearDr':>6s} | {'tight':>5s} {'hit10':>6s} {'p95':>5s}"
        f" | {'tight':>5s} {'hit10':>6s} {'p95':>5s}  (with drum hit | without)"
    )
    for spec in a.methods:
        false_n = false_near = 0
        err = {True: [], False: []}
        hit10 = {True: 0, False: 0}
        n_t = {True: 0, False: 0}
        for it in items:
            sr = it.sr
            w = a.near_ms * sr / 1000
            est = np.array(sorted(times(spec, it)), dtype=float)
            allv = np.array([o.sample for o in it.truth], dtype=float)
            m = metrics._match(allv, est, sr, 50)
            un = np.setdiff1d(np.arange(len(est)), [j for _i, j in m])
            false_n += len(un)
            false_near += int(near(est[un], hits[it.id], w).sum())
            ref = np.array([o.sample for o in it.truth if o.tight], dtype=float)
            dn = near(ref, hits[it.id], w)
            m10 = {i for i, _j in metrics._match(ref, est, sr, 10)}
            for i in range(len(ref)):
                n_t[bool(dn[i])] += 1
                hit10[bool(dn[i])] += i in m10
            for i, j in metrics._match(ref, est, sr, 50):
                err[bool(dn[i])].append((est[j] - ref[i]) * 1000 / sr)
        allerr = np.array(err[True] + err[False])
        bias = allerr.mean() if len(allerr) else 0.0
        cells = []
        for k in (True, False):
            e = np.abs(np.array(err[k]) - bias)
            p95 = np.percentile(e, 95) if len(e) else float("nan")
            cells.append(f"{n_t[k]:5d} {hit10[k] / max(1, n_t[k]):6.3f} {p95:5.1f}")
        print(
            f"{spec[:28]:28s} {false_n:6d} {false_near / max(1, false_n):6.3f} | "
            + " | ".join(cells)
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
