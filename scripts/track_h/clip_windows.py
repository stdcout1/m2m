"""Where two variants' whole-song charts differ most: clip windows for the human's ear.

Usage: python scripts/track_h/clip_windows.py SPEC.json VARIANT WORK_DIR [WORK_DIR ...]
    [--against default] [--tiers hard,expert] [--window-s 15] [--top 1]

For each song (a cached run's work dir) and tier, replays both variants (m2m.replay) and counts
the notes that differ: a note in one chart and not the other, or on another lane. Prints each
song's best windows by that count, with the notes, chords and lane changes inside. Our charts
only: no human chart is read. The coordinator or track C cuts the clips (`m2m audition`).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from m2m import replay
from m2m.scorecard import run


def notes(chart: dict, events: dict, sr: int) -> dict[tuple[str, int], int]:
    """(event, lane) -> sample of every note of a whole-song chart."""
    return {
        (n["event"], n.get("lane", -1)): int(events[n["event"]]["sample"]) for n in chart["notes"]
    }


def whole(charts: list[dict]) -> dict[str, dict]:
    return {c["tier"]: c for c in charts if not c.get("instrument") and not c.get("piece")}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("spec", type=Path)
    ap.add_argument("variant")
    ap.add_argument("work_dirs", nargs="+", type=Path)
    ap.add_argument("--against", default="default")
    ap.add_argument("--tiers", default="hard,expert")
    ap.add_argument("--window-s", type=float, default=15.0)
    ap.add_argument("--top", type=int, default=1)
    a = ap.parse_args()
    spec = json.loads(a.spec.read_text())
    run.SEARCH.update({k: (v[0], v[1]) for k, v in spec["variants"].items()})
    for wd in a.work_dirs:
        inp = replay.inputs(wd, profile="default")
        sr = inp.audio.sample_rate
        events = {e["id"]: e for e in [*inp.events, *(inp.split_events or [])]}
        got = {}
        for v in (a.against, a.variant):
            prof, params = run.variant_spec(v)
            got[v] = whole(replay.select(inp, prof, params))
        for tier in a.tiers.split(","):
            A, B = notes(got[a.against][tier], events, sr), notes(got[a.variant][tier], events, sr)
            ev_a = {e for e, _ in A}
            ev_b = {e for e, _ in B}
            diff = [s for k, s in {**A, **B}.items() if (k in A) != (k in B)]
            win = int(a.window_s * sr)
            starts = sorted(diff)
            best = []
            for s0 in starts:
                n = sum(1 for s in starts if s0 <= s < s0 + win)
                best.append((n, s0))
            best.sort(key=lambda x: (-x[0], x[1]))
            shown = []
            for n, s0 in best:
                if any(abs(s0 - t) < win for _, t in shown):
                    continue
                shown.append((n, s0))
                if len(shown) == a.top:
                    break
            for n, s0 in shown:
                ia = [k for k, s in A.items() if s0 <= s < s0 + win]
                ib = [k for k, s in B.items() if s0 <= s < s0 + win]

                def pos(ks: list) -> int:
                    return len({e for e, _ in ks})

                print(
                    json.dumps(
                        {
                            "work_dir": str(wd),
                            "tier": tier,
                            "start_s": round(s0 / sr, 2),
                            "end_s": round((s0 + win) / sr, 2),
                            "notes_differing": n,
                            a.against: {"notes": len(ia), "positions": pos(ia)},
                            a.variant: {"notes": len(ib), "positions": pos(ib)},
                            "positions_only_in": {
                                a.against: len({e for e, _ in ia} - ev_b),
                                a.variant: len({e for e, _ in ib} - ev_a),
                            },
                        }
                    )
                )


if __name__ == "__main__":
    main()
