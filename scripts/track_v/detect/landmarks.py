"""Which landmark does a vocal detector track, and how closely, by context (Track V, detect).

On a constructed vocal set (tier_b_vocal_construct: landmarks.json per song, groups in
index.json), each method (devrun.py's specs) runs on the song's true vocal stem. Its times are
matched one to one within 50 ms to the tight notes (source truth.vocal_ref, the chart truth),
and per landmark (chart_time and the labeller's alternatives: voicing_start, steepest, level6,
level10, level15, sound_start) the signed error is taken against that landmark of the same
note. The shift is the median error over the calibration group's songs; the evaluation group's
errors minus that shift give |e| quantiles and the share within 1, 2, 3, 5 and 10 ms, overall
and per context (silence, unvoiced, voiced_consonant, legato).

Usage: landmarks.py METHOD ... [--dataset shared/datasets/tier_b_vocal_construct]
                    [--score-group evaluation|calibration]
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import devlib as dl  # noqa: E402
from devrun import times  # noqa: E402

from m2m import metrics  # noqa: E402
from m2m.jsonio import read_json  # noqa: E402

LANDMARKS = (
    "chart_time",
    "voicing_start",
    "level6",
    "level10",
    "level15",
    "steepest",
    "sound_start",
)
WITHIN = (1, 2, 3, 5, 10)


def landmark(note: dict, name: str):
    if name in note and note[name] is not None:
        return note[name]
    return (note.get("criteria") or {}).get(name)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("methods", nargs="+")
    ap.add_argument("--dataset", default="shared/datasets/tier_b_vocal_construct")
    ap.add_argument(
        "--score-group",
        default="evaluation",
        help="the group whose errors are reported (calibration: to choose parameters there)",
    )
    ap.add_argument(
        "--signal",
        default="true",
        help="true (the true vocal stem) or sep:<work dir> (the separated one; scored songs only)",
    )
    ap.add_argument("--match", help="report only songs whose item id matches this regex")
    ap.add_argument(
        "--shift-match", help="take each shift from calibration songs whose item id matches"
    )
    a = ap.parse_args(argv)
    root = Path(a.dataset)
    index = read_json(root / "index.json")
    group_of = {c: g for g, v in index["groups"].items() for c in v["cases"]}
    # a separated stem exists only for the scored songs: take the shifts from the true stems
    cal = (
        None
        if a.signal == "true"
        else dl.load_proxy(
            "flac", "true", root=root, cases={c for c, g in group_of.items() if g == "calibration"}
        )
    )
    items = dl.load_proxy(
        "flac",
        a.signal,
        root=root,
        cases=None if cal is None else {c for c, g in group_of.items() if g == a.score_group},
    )
    items = (cal or []) + items
    notes = {}
    for it in items:
        case = it.id.split("/")[0]
        lm = read_json(root / case / "landmarks.json")["notes"]
        notes[it.id] = [n for n in lm if n["source"] == "truth.vocal_ref"]
    for spec in a.methods:
        # errors[landmark] -> list of (group, context, error ms)
        errors: dict[str, list] = {k: [] for k in LANDMARKS}
        n_est = 0
        for it in items:
            est = np.array(sorted(times(spec, it)), dtype=float)
            n_est += len(est)
            tight = notes[it.id]
            ref = np.array([n["chart_time"] for n in tight], dtype=float)
            g = group_of[it.id.split("/")[0]]
            if g == a.score_group and a.match and not re.search(a.match, it.id):
                g = "unscored"
            if g == "calibration" and a.shift_match and not re.search(a.shift_match, it.id):
                g = "unscored"
            for i, j in metrics._match(ref, est, it.sr, 50):
                for k in LANDMARKS:
                    t = landmark(tight[i], k)
                    if t is not None:
                        errors[k].append((g, tight[i]["context"], (est[j] - t) * 1000 / it.sr))
        n_tight = sum(len(v) for v in notes.values())
        print(
            f"\n## {spec}: {n_est} notes; {len(errors['chart_time'])} of {n_tight} tight "
            "notes matched at 50 ms"
        )
        print(
            f"{'landmark':14s} {'shift':>6s} {'n_eval':>6s} {'p50':>5s} {'p95':>5s} "
            + " ".join(f"{'<=' + str(w):>5s}" for w in WITHIN)
        )
        for k in LANDMARKS:
            e = errors[k]
            cal = [x for gg, _c, x in e if gg == "calibration"]
            if not cal:
                continue
            shift = float(np.median(cal))
            ev = np.abs(np.array([x for gg, _c, x in e if gg == a.score_group]) - shift)
            if not len(ev):
                continue
            print(
                f"{k:14s} {shift:+6.1f} {len(ev):6d} {np.percentile(ev, 50):5.1f} "
                f"{np.percentile(ev, 95):5.1f} "
                + " ".join(f"{np.mean(ev <= w):5.2f}" for w in WITHIN)
            )
        e = errors["chart_time"]
        shift = float(np.median([x for gg, _c, x in e if gg == "calibration"]))
        print(f"by context (chart_time, {a.score_group} group, same shift):")
        for ctx in sorted({c for _g, c, _x in e}):
            sv = np.array([x for gg, c, x in e if gg == a.score_group and c == ctx]) - shift
            ev = np.abs(sv)
            if len(ev):
                print(
                    f"  {ctx:16s} n={len(ev):4d} med {np.median(sv):+5.1f} "
                    f"p50 {np.percentile(ev, 50):5.1f} "
                    f"p95 {np.percentile(ev, 95):5.1f} "
                    + " ".join(f"<={w}:{np.mean(ev <= w):.2f}" for w in WITHIN)
                )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
