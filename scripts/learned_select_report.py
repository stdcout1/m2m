"""Compare stage 5 on a finished default work dir; never re-run analysis or write to its cache.

Usage: python scripts/learned_select_report.py WORK_DIR [WORK_DIR ...]
"""

import argparse
from pathlib import Path
from time import perf_counter

import numpy as np

from m2m import replay
from m2m.scorecard.core import from_ours
from m2m.stages import StageInputs


def report(inp: StageInputs, profile: str) -> dict[str, np.ndarray]:
    start = perf_counter()
    charts = replay.select(inp, profile)
    print(f"{profile}: selection {perf_counter() - start:.2f} s")
    sr, length = inp.audio.sample_rate, inp.audio.num_samples
    events = [*(inp.events or []), *(inp.split_events or [])]
    edges = np.append(np.arange(0, length, 60 * sr), length)
    print("tier    longest_rest_s  hold_pct  onsets/s by minute")
    onsets = {}
    for chart in charts:
        if chart.get("instrument"):
            continue
        notes = from_ours(chart, events, inp.tempo_map, sr)
        starts, index = np.unique(notes.start, return_index=True)
        ends = np.maximum.reduceat(np.maximum(notes.start, notes.end), index)
        # Include leading and trailing silence. A sustained note occupies its interval.
        gaps = np.r_[starts, length] - np.r_[0, np.maximum.accumulate(ends)]
        holds = 100 * np.count_nonzero(ends > starts) / max(1, len(starts))
        rates = np.histogram(starts, bins=edges)[0] * sr / np.diff(edges)
        values = " ".join(f"{v:.2f}" for v in rates)
        print(f"{notes.tier:7} {gaps.max() / sr:14.2f} {holds:9.2f}  {values}")
        onsets[notes.tier] = starts
    return onsets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path, nargs="+")
    args = parser.parse_args()
    for i, work in enumerate(args.work, 1):
        inp = replay.inputs(work, profile="default")
        print(f"user song {i} ({inp.audio.duration_s:.2f} s)")
        for profile in ("split_wide_pool", "learned_select", "learned_select_noosu"):
            report(inp, profile)


if __name__ == "__main__":
    main()
