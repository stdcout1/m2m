"""Do the Clone Hero drum charts follow Rock Band's cymbal colours? (track E, version 6)

Rock Band pro drums: yellow cymbal = hi-hat, blue = ride, green = crash. Content-blind, per song,
on the Expert `ch-drums` chart of each tier_h_ch item (track H's `human.json`), decided before
any ring score (docs/tracks/E.md, version 6):
- B: blue cymbals (lane 3, `cymbal`); G: green cymbals (lane 4, `cymbal`, not `five_lane`);
- a note is in a pad run if at least RUN_MIN other notes of its pad lie within RUN_S either side;
- blue on a steady pulse: |B| >= MIN_BLUE, at least BLUE_RUN of B in a blue run, and of the
  successive intervals between blue notes in a run at least STEADY within STEADY_TOL of the
  interval before;
- green on accents: |G| >= MIN_GREEN and at least GREEN_ACCENT of G not in a green run;
- follows: green on accents, and blue on a steady pulse or fewer than MIN_BLUE blue notes (no
  ride charted). |G| < MIN_GREEN: no crash to score. Every other song is dropped.

Prints counts only, never chart content. Per-song verdicts (item id, reason, pad counts) go to
--out, under shared/ (the charts are local research data: nothing of them leaves shared/).

    python scripts/track_e/ch_convention.py [--dataset tier_h_ch] --out FILE
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from m2m.jsonio import read_json, utc_now, write_json  # noqa: E402
from m2m.paths import datasets_dir  # noqa: E402

RUN_S, RUN_MIN = 1.0, 2
MIN_BLUE, BLUE_RUN, STEADY, STEADY_TOL = 8, 0.6, 0.5, 0.05
MIN_GREEN, GREEN_ACCENT = 2, 0.5
LANE_BLUE, LANE_GREEN = 3, 4


def expert_drums(human: dict) -> dict | None:
    for c in human["charts"]:
        if c["mode"] == "ch-drums" and c["difficulty"] == "Expert":
            return c
    return None


def pad(chart: dict, lane: int) -> np.ndarray:
    """Sample times of the chart's cymbal notes on `lane` (five-lane greens are toms)."""
    out = []
    for n in chart["notes"]:
        attrs = n[6] or {}
        if n[1] == lane and attrs.get("cymbal") and not attrs.get("five_lane"):
            out.append(n[0])
    return np.array(sorted(out), dtype=float)


def in_run(t: np.ndarray, sr: int) -> np.ndarray:
    if not len(t):
        return np.zeros(0, dtype=bool)
    near = np.abs(t[:, None] - t[None, :]) <= RUN_S * sr
    return (near.sum(axis=1) - 1) >= RUN_MIN


def steady(t: np.ndarray, run: np.ndarray) -> float | None:
    """Share of successive intervals between notes in a run within STEADY_TOL of the one before."""
    ok = n = 0
    for i in range(2, len(t)):
        if not (run[i] and run[i - 1] and run[i - 2]):
            continue
        a, b = t[i - 1] - t[i - 2], t[i] - t[i - 1]
        n += 1
        ok += bool(a > 0 and abs(b - a) <= STEADY_TOL * a)
    return ok / n if n else None


def verdict(chart: dict, sr: int) -> dict:
    b, g = pad(chart, LANE_BLUE), pad(chart, LANE_GREEN)
    rb, rg = in_run(b, sr), in_run(g, sr)
    blue_run = float(rb.mean()) if len(b) else None
    blue_steady = steady(b, rb)
    green_accent = float((~rg).mean()) if len(g) else None
    rec = {
        "n_blue": len(b),
        "n_green": len(g),
        "blue_in_run": None if blue_run is None else round(blue_run, 3),
        "blue_steady": None if blue_steady is None else round(blue_steady, 3),
        "green_accent": None if green_accent is None else round(green_accent, 3),
    }
    ride_ok = len(b) < MIN_BLUE or (
        blue_run >= BLUE_RUN and blue_steady is not None and blue_steady >= STEADY
    )
    if len(g) < MIN_GREEN:
        rec["verdict"], rec["reason"] = "no_crash", "fewer than 2 green cymbals"
    elif green_accent < GREEN_ACCENT:
        rec["verdict"], rec["reason"] = "dropped", "green not on accents"
    elif not ride_ok:
        rec["verdict"], rec["reason"] = "dropped", "blue not on a steady pulse"
    else:
        rec["verdict"] = "follows"
        rec["reason"] = "no ride charted" if len(b) < MIN_BLUE else "blue pulse, green accents"
    return rec


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--dataset", default="tier_h_ch")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    ds = datasets_dir() / a.dataset
    index = read_json(ds / "index.json")
    songs = {}
    for item in index["items"]:
        case = item["case"]
        human = read_json(ds / item["human"])
        cj = read_json(ds / case / "case.json")
        chart = expert_drums(human)
        rec = (
            verdict(chart, human["sample_rate"])
            if chart
            else {"verdict": "no_chart", "reason": "no Expert drums"}
        )
        rec["genre_group"] = cj["chorus"].get("genre_group")
        rec["split"] = cj.get("split")
        songs[case] = rec
    write_json(
        Path(a.out),
        {
            "what": "Rock Band cymbal colours per song (scripts/track_e/ch_convention.py)",
            "created_utc": utc_now(),
            "dataset": index["dataset"],
            "rule": {
                "run_s": RUN_S,
                "run_min": RUN_MIN,
                "min_blue": MIN_BLUE,
                "blue_run": BLUE_RUN,
                "steady": STEADY,
                "steady_tol": STEADY_TOL,
                "min_green": MIN_GREEN,
                "green_accent": GREEN_ACCENT,
            },
            "songs": songs,
        },
    )
    print(f"{len(songs)} songs:", dict(Counter(r["verdict"] for r in songs.values())))
    print("by reason:", dict(Counter((r["verdict"], r["reason"]) for r in songs.values())))
    for grp in sorted({r["genre_group"] for r in songs.values()}, key=str):
        print(
            f"  {grp}:",
            dict(Counter(r["verdict"] for r in songs.values() if r["genre_group"] == grp)),
        )


if __name__ == "__main__":
    main()
