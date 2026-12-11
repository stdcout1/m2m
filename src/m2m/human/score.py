"""Score selection variants against a Tier H set's human charts (track H).

A *variant* is a selection setting. The pipeline runs once per song (separation, tempo,
events, lattice, structure: all cached in the work dir), and each variant replays only the
selection stage there (`Pipeline.run` with the variant's profile: every earlier stage is a
cache hit), so every variant chooses among the same events, at the same times (invariant 2),
and the variants are paired song by song.

C's whole-song rules are `split`'s current selection with track C's piece charts, tier ladder
and the rule (`mix_rule`), as track C proposed to adopt one (docs/tracks/C.md, version 4);
`default` is `split` unchanged (its whole-song charts are heuristic_v1's, `holds_kick808_absorb`).

Each whole-song tier is compared with every human chart of the song in the set's mode, paired
two ways: by name (`closeness.tier_by_name`) and by density (`closeness.tier_by_density`).
"""

from __future__ import annotations

import copy
from dataclasses import replace
from pathlib import Path

import numpy as np

from m2m import closeness
from m2m.pipeline import BackendSpec, Pipeline, load_profile
from m2m.timebase import TempoMap, beat_to_fraction

C_RULES = ("layered", "prominent", "pulse_changes", "melody", "pulse_lead")
V3_HEURISTIC = {
    "hold_mode": "replace",
    "hold_min_beats": {"easy": 1.5, "normal": 1.5, "hard": 1, "expert": 1},
    "hold_replace_tiers": ["easy"],
    "hold_drum_classes": ["kick", "cymbal", "hihat"],
    "hold_absorb": {"easy": True},
    "alloc_rounding": "total",
}
C_LADDER = {"easy_nps": 1.0, "min_ratio": 3.0, "expert_cap": None}


def variant_profile(name: str, base: str = "split"):
    """The profile of a named variant: `default`, or one of C's rules over `base`."""
    prof = load_profile(base)
    if name == "default":
        return replace(prof, name=f"h_{name}")
    rule = name
    if rule not in C_RULES:
        raise ValueError(f"unknown variant {name}")
    params = copy.deepcopy(prof.select.params)
    params.update(
        ladder=dict(C_LADDER),
        tier_targets={},
        piece_charts=True,
        mix_rule=rule,
        heuristic=copy.deepcopy(V3_HEURISTIC),
    )
    return replace(prof, name=f"h_{name}", select=BackendSpec(prof.select.backend, params))


def whole_song_tiers(chart: dict) -> dict[str, dict]:
    """tier -> {"start", "end"} sample arrays of the whole-song charts (no instrument)."""
    by_id = {e["id"]: e for e in chart["events"]}
    tm = TempoMap(chart["tempo_map"]["anchors"])
    out = {}
    for c in chart["charts"]:
        if c.get("instrument") or c.get("piece"):
            continue
        starts, ends = [], []
        for n in c["notes"]:
            ev = by_id[n["event"]]
            if c["time_basis"] == "grid":
                s = tm.grid_sample(beat_to_fraction(ev["beat"]))
            else:
                s = ev["sample"]
            e = tm.grid_sample(beat_to_fraction(n["end_beat"])) if n.get("end_beat") else -1
            starts.append(int(s))
            ends.append(int(e))
        out[c["tier"]] = {"start": np.array(starts), "end": np.array(ends)}
    return out


def human_charts(human: dict, modes: tuple[str, ...]) -> list[dict]:
    out = []
    for c in human["charts"]:
        if modes and c["mode"] not in modes:
            continue
        notes = c["notes"]
        if len(notes) < 16:
            continue
        out.append(
            {
                "id": c["id"],
                "difficulty": c["difficulty"],
                "level": c["level"],
                "mode": c["mode"],
                "start": np.array([n[0] for n in notes]),
                "end": np.array([n[3] if n[3] is not None else -1 for n in notes]),
                "lane": np.array([n[1] for n in notes]),
            }
        )
    return out


def score_song(ours: dict[str, dict], humans: list[dict], sample_rate: int) -> list[dict]:
    """One row per (human chart, pairing): the closeness keys and which tier it was paired to."""
    rows = []
    nps_ours = {}
    for h in humans:
        span = (int(h["start"].min()) - sample_rate, int(h["start"].max()) + sample_rate)
        for t, o in ours.items():
            k = (o["start"] >= span[0]) & (o["start"] <= span[1])
            nps_ours.setdefault(t, []).append(
                len(closeness.onsets(o["start"][k], None, sample_rate)[0])
                / ((span[1] - span[0]) / sample_rate)
            )
    nps_mean = {t: float(np.mean(v)) for t, v in nps_ours.items()}
    for h in humans:
        span = (int(h["start"].min()) - sample_rate, int(h["start"].max()) + sample_rate)
        h_on = closeness.onsets(h["start"], None, sample_rate)[0]
        h_nps = len(h_on) / ((span[1] - span[0]) / sample_rate)
        pairing = {
            "name": closeness.tier_by_name(h["difficulty"]),
            "density": closeness.tier_by_density(h_nps, nps_mean),
        }
        for how, tier in pairing.items():
            if tier is None or tier not in ours:
                continue
            r = closeness.song(ours[tier], h, sample_rate, span=span)
            r.update(
                human=h["id"], difficulty=h["difficulty"], level=h["level"], pairing=how, tier=tier
            )
            rows.append(r)
    return rows


def replay(set_dir: Path, item: dict, work_root: Path, variant: str, log=None) -> dict:
    """The chart of one item under one variant (selection replayed on the cached stages)."""
    pipe = Pipeline(variant_profile(variant), work_root, log=log)
    res = pipe.run(set_dir / item["file"])
    recomputed = sorted(set(pipe.timings) - set(pipe.reused_s) - {"audio", "validate"})
    return {"chart": res.chart, "reused": sorted(pipe.reused_s), "recomputed": recomputed}


def song_means(rows: list[dict], pairing: str, keys: list[str]) -> dict:
    sel = [r for r in rows if r["pairing"] == pairing]
    out = {}
    for k in keys:
        v = [r[k] for r in sel if r.get(k) is not None]
        out[k] = float(np.mean(v)) if v else None
    out["n_charts"] = len(sel)
    return out
