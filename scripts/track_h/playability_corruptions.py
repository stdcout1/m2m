"""Corruption results of the playability family on real charts (docs/tracks/H/playability.md).

Usage: playability_corruptions.py [--work shared/cache/track_h/work_sm] [--split train]

For each key and the corruption that guards it: over our charts of the StepMania train songs
(whole-song tiers, per-part maps) and the StepMania human charts, the mean value before and
after, the share of charts where the key moved the expected way (strictly, or stayed for an
invariance) and the share where it moved the other way. Aggregates only.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from m2m import paths
from m2m.scorecard import core, corrupt
from m2m.scorecard import playability as P


def _read(path: Path):
    for _ in range(10):
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            import time

            time.sleep(2)
    return json.loads(path.read_text(encoding="utf-8"))


def charts(work: Path, split: str) -> list[tuple[str, core.Notes, core.Song]]:
    out = []
    for p in sorted(work.glob("*/chart.json")):
        doc = _read(p)
        song = core.Song("ours", doc["audio"]["sample_rate"], doc["audio"]["num_samples"], None)
        for c in doc["charts"]:
            if c.get("piece") or c.get("tier") not in core.TIERS or not c["notes"]:
                continue
            group = "ours:" + ("part" if c.get("instrument") else "whole")
            n = core.from_ours(c, doc["events"], doc["tempo_map"], doc["audio"]["sample_rate"])
            out.append((group, n, song))
    d = paths.datasets_dir() / "tier_h_sm"
    for it in _read(d / "index.json")["items"]:
        if split and it["split"] != split:
            continue
        hdoc = _read(d / it["human"])
        song = core.Song(it["id"], hdoc["sample_rate"], hdoc["num_samples"], None)
        out += [("sm", n, song) for n in core.humans(hdoc)]
    return out


def _dense(n):
    for _ in range(3):
        n = P.double_beats(n)
    return n


def _mid(n):
    return float(n.start[len(n) // 2]) / n.sample_rate - 4.0


# (key, corruption label, function, expected: "up", "down" or "same")
CASES = [
    ("hard_lane_overlap", "double(0 ms)", lambda n: corrupt.double(n, gap_ms=0), "up"),
    ("hard_note_in_hold", "double() [charts with holds]", corrupt.double, "up"),
    ("hard_short_hold", "cut_holds(10 ms) [holds]", P.cut_holds, "up"),
    ("hard_empty_lanes", "fold_lanes(2)", lambda n: P.fold_lanes(n, 2), "up"),
    ("hard_violations", "double(0 ms)", lambda n: corrupt.double(n, gap_ms=0), "up"),
    ("hard_ok", "double(0 ms)", lambda n: corrupt.double(n, gap_ms=0), "down"),
    ("hard_violations", "mirror_lanes", corrupt.mirror_lanes, "same"),
    (
        "flam_rate",
        "split_chords(10 ms), own grid positions",
        lambda n: P.split_chords(n, 10, keep_beats=False),
        "up",
    ),
    ("flam_rate", "split_chords(10 ms), beats kept", lambda n: P.split_chords(n, 10), "same"),
    (
        "flam_rate",
        "jitter(20 ms), beats dropped",
        lambda n: P.jitter(n, 20, keep_beats=False),
        "up",
    ),
    ("flam_rate", "shift(30 ms)", lambda n: corrupt.shift(n, 30), "same"),
    ("flam_rate_1_5ms", "lane-less, double(3 ms)", lambda n: corrupt.double(n, gap_ms=3), "up"),
    ("flam_rate_5_10ms", "lane-less, double(7 ms)", lambda n: corrupt.double(n, gap_ms=7), "up"),
    ("flam_rate_10_20ms", "lane-less, double(15 ms)", lambda n: corrupt.double(n, gap_ms=15), "up"),
    ("flam_rate_20_35ms", "lane-less, double(30 ms)", lambda n: corrupt.double(n, gap_ms=30), "up"),
    ("gap_violations_per_min", "double(20 ms)", lambda n: corrupt.double(n, gap_ms=20), "up"),
    ("gap_violations_per_min", "cut_holds(10 ms) [holds]", P.cut_holds, "up"),
    ("snap_violations", "double_beats x3", _dense, "up"),
    (
        "snap_violations",
        "halve_holds x2 [holds]",
        lambda n: corrupt.halve_holds(corrupt.halve_holds(n)),
        "up",
    ),
    ("check_rate_short_gap", "double(30 ms)", lambda n: corrupt.double(n, gap_ms=30), "up"),
    ("check_rate_note_in_hold", "double() [holds]", corrupt.double, "up"),
    ("check_rate_lane_overlap", "double(0 ms)", lambda n: corrupt.double(n, gap_ms=0), "up"),
    ("jack_rate", "fold_lanes(1)", lambda n: P.fold_lanes(n, 1), "up"),
    ("jack_rate", "mirror_lanes", corrupt.mirror_lanes, "same"),
    ("anchor_rate", "anchor_rows", P.anchor_rows, "up"),
    ("chord_share", "merge_rows(2)", lambda n: P.merge_rows(n, 2), "up"),
    ("chord_share", "fold_lanes(1)", lambda n: P.fold_lanes(n, 1), "down"),
    ("hand_balance", "fold_lanes(half)", lambda n: P.fold_lanes(n, max(1, n.n_lanes // 2)), "down"),
    ("hand_balance", "mirror_lanes", corrupt.mirror_lanes, "same"),
    ("peak_nps", "double()", corrupt.double, "up"),
    ("peak_nps", "drop(0.5)", lambda n: corrupt.drop(n, 0.5), "down"),
    ("density_spike", "burst (8 s, x4)", lambda n: P.burst(n, _mid(n)), "up"),
]

METRIC_OF = {k.name: m for m in core.REGISTRY.values() for k in m.keys}


def value(key: str, n: core.Notes, song: core.Song):
    m = METRIC_OF[key]
    if core.unmet(m.needs, n, song):
        return None
    return m.fn(n, song).get(key)


def laneless(n):
    import copy

    out = copy.copy(n)
    out.lane = np.full(len(n), -1, dtype=np.int64)
    out.n_lanes = None
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", type=Path, default=paths.shared_dir() / "cache/track_h/work_sm")
    ap.add_argument("--split", default="train")
    args = ap.parse_args()
    data = charts(args.work, args.split)
    print("| key | corruption | charts | expected | before | after | as expected | wrong way |")
    print("|---|---|---|---|---|---|---|---|")
    for key, label, fn, want in CASES:
        for group in ("ours:whole", "ours:part", "sm"):
            before, after, ok, wrong = [], [], [], []
            for g, n, song in data:
                if g != group or len(n) < 8:
                    continue
                if "[holds]" in label and not (n.end >= 0).any():
                    continue
                if label.startswith("lane-less"):
                    n = laneless(n)
                a = value(key, n, song)
                if a is None:
                    continue
                b = value(key, fn(n), song)
                if b is None:
                    continue
                before.append(a)
                after.append(b)
                ok.append(b > a if want == "up" else b < a if want == "down" else abs(b - a) < 1e-9)
                wrong.append(
                    b < a if want == "up" else b > a if want == "down" else abs(b - a) >= 1e-9
                )
            if not ok:
                continue
            print(
                f"| `{key}` | {label} | {group} ({len(ok)}) | {want} | "
                f"{np.mean(before):.3g} | {np.mean(after):.3g} | {np.mean(ok):.2f} | "
                f"{np.mean(wrong):.2f} |"
            )


if __name__ == "__main__":
    main()
