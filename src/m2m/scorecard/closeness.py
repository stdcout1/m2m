"""The closeness family (docs/tracks/H/scorecard.md, family 2): our tiers against the human
charts of the same audio, by m2m.closeness, and the two ceilings.

- `close_*` (pair): m2m.closeness.song over the human chart's span (its first to last onset,
  padded by 1 s), lane contour where both charts have lanes. The runner pairs each human chart
  with one of our tiers by name and by density; the headline is `close_f1_50ms` by density
  (the human, 2026-12-11).
- `close_ceiling_f1_*ms` (humans): F1 between the song's human charts adjacent in level (the
  easier one standing in for ours), mean over the adjacent pairs: what one person's chart
  scores against another's.
- `event_ceiling_recall_*ms` (humans, needs our events): the share of each human chart's
  onsets that some event of ours (any stem, any class) lies within the tolerance of, one to
  one; mean over the song's charts. No selection can score a higher recall.
"""

from __future__ import annotations

import numpy as np

from m2m import closeness as cl
from m2m.scorecard.core import Notes, Song, metric

TOLS = cl.TOLERANCES_MS
CORRUPTIONS = "shift, drop, double, loop_bar, reverse_density, drop_holds, halve_holds, lanes"


def _d(n: Notes, lanes: bool) -> dict:
    out = {"start": n.start, "end": n.end}
    if lanes:
        out["lane"] = n.lane
    return out


def _span(h: Notes, sr: int) -> tuple[int, int]:
    return int(h.start.min()) - sr, int(h.start.max()) + sr


PAIR_KEYS = {
    **{
        f"close_{m}_{t}ms": ("up", "H", m == "f1" and t == 50)
        for m in ("precision", "recall", "f1")
        for t in TOLS
    },
    "close_density_ratio": ("one", "H"),
    "close_density_corr": ("up", "H"),
    "close_hold_precision": ("up", "H"),
    "close_hold_recall": ("up", "H"),
    **{f"close_hold_end_within_{t}ms": ("up", "H") for t in cl.END_TOLERANCES_MS},
    "close_lane_contour_agreement": ("up", "H"),
    "close_lane_reversal_rate": ("down", "H"),
    "close_lane_repeat_agreement": ("up", "H"),
    "close_offset_ms": ("info", "H"),
    "close_pair_mad_ms": ("info", "H"),
    "close_pair_p95_ms": ("info", "H"),
    "close_nps_ours": ("info", "H"),
    "close_nps_human": ("info", "H"),
}


@metric("closeness", "pair", PAIR_KEYS, corruption=CORRUPTIONS)
def close(ours: Notes, human: Notes, song: Song) -> dict:
    sr = song.sample_rate
    lanes = bool(
        ours.n_lanes and human.n_lanes and (ours.lane >= 0).all() and (human.lane >= 0).all()
    )
    r = cl.song(_d(ours, lanes), _d(human, lanes), sr, span=_span(human, sr), lane_contour=lanes)
    out = {k: r.get(k.removeprefix("close_")) for k in PAIR_KEYS}
    if human.instrument == "drums":  # Clone Hero drums never hold: hold keys are undefined
        out.update({k: None for k in out if k.startswith("close_hold_")})
    return out


@metric(
    "closeness",
    "humans",
    {
        **{f"close_ceiling_f1_{t}ms": ("info", "H") for t in TOLS},
        **{f"close_part_ceiling_f1_{t}ms": ("info", "H") for t in TOLS},
    },
    corruption="none: human charts only",
)
def human_ceiling(humans: list[Notes], song: Song) -> dict:
    """Adjacent levels within each instrument (None: the whole-song charts); the part
    ceiling is the mean over the song's instruments."""
    sr = song.sample_rate
    by_inst: dict = {}
    for h in humans:
        by_inst.setdefault(h.instrument, []).append(h)
    whole, part = [], []
    for inst, group in by_inst.items():
        hs = sorted(group, key=lambda h: (h.level or 0, len(h)))
        pairs = [
            cl.song(_d(a, False), _d(b, False), sr, span=_span(b, sr))
            for a, b in zip(hs, hs[1:], strict=False)
        ]
        if pairs:
            (whole if inst is None else part).append(pairs)
    out = {}
    for prefix, groups in (("close_ceiling", whole), ("close_part_ceiling", part)):
        for t in TOLS:
            v = [np.mean([p[f"f1_{t}ms"] for p in g]) for g in groups]
            out[f"{prefix}_f1_{t}ms"] = float(np.mean(v)) if v else None
    return out


@metric(
    "closeness",
    "humans",
    {f"event_ceiling_recall_{t}ms": ("info", "H") for t in TOLS},
    needs=("events",),
    corruption="none: an upper bound",
)
def event_ceiling(humans: list[Notes], song: Song) -> dict:
    sr = song.sample_rate
    ev = cl.onsets(song.events, None, sr)[0]
    rows = [cl.song({"start": ev}, _d(h, False), sr, span=_span(h, sr)) for h in humans]
    return {
        f"event_ceiling_recall_{t}ms": float(np.mean([r[f"recall_{t}ms"] for r in rows]))
        if rows
        else None
        for t in TOLS
    }
