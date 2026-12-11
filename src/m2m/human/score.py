"""Score selection variants against a Tier H set's human charts (track H).

A *variant* is a selection setting. The pipeline runs once per song (separation, tempo,
events, lattice, structure: all cached in the work dir), and each variant replays only the
selection stage there (`Pipeline.run` with the variant's profile: every earlier stage is a
cache hit), so every variant chooses among the same events, at the same times (invariant 2),
and the variants are paired song by song.

C's whole-song rules are its committed v3 profiles, and `pulse_lead` on v3_layered's events
(VARIANTS); `default` is the default profile (its whole-song charts are heuristic_v1's,
`holds_kick808_absorb`). Once track C's m2m.replay is on main, it replaces the Pipeline replay
here: the same charts, without writing to the work dir.

Each whole-song tier is compared with every human chart of the song in the set's mode, paired
two ways: by name (`closeness.tier_by_name`) and by density (`closeness.tier_by_density`).
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np

from m2m import chartmetrics, closeness, metrics
from m2m.pipeline import BackendSpec, Pipeline, load_profile
from m2m.timebase import TempoMap, beat_to_fraction

# Each variant is a committed profile with optional select parameters over it: track C's
# whole-song rules (docs/tracks/C.md, versions 3 to 5) and the default. Every rule runs on
# v3_layered's events, piece charts and ladder, as track C's m2m.replay.whole_song does, so the
# rules differ in the rule alone (v4_pulse_lead's own profile also changes the vocal events).
VARIANTS = {
    "default": ("default", {}),
    "layered": ("v3_layered", {}),
    "prominent": ("v3_prominent", {}),
    "pulse_changes": ("v3_pulse_changes", {}),
    "melody": ("v3_melody", {}),
    "pulse_lead": ("v3_layered", {"mix_rule": "pulse_lead"}),
}
C_RULES = ("layered", "prominent", "pulse_changes", "melody", "pulse_lead")
# The same rules with the `other` stem (pads, synths) charted as a part. split leaves it out on
# purpose: it fails its Tier A timing gate (docs/tracks/SPLIT.md, "Not solved"; 58ee217). Its
# Basic Pitch events are in every cached lattice, so this is a replay too. A diagnostic of
# where the whole-song charts' gap is, never a candidate on closeness alone.
SPLIT_PARTS = ["drums", "bass", "guitar", "piano", "vocals"]
for _r in C_RULES:
    _prof, _params = VARIANTS[_r]
    VARIANTS[f"{_r}+other"] = (_prof, {**_params, "instruments": [*SPLIT_PARTS, "other"]})
OTHER_VARIANTS = tuple(f"{r}+other" for r in C_RULES)


def variant_profile(name: str):
    """The profile of a named variant (VARIANTS), or of any profile by its own name."""
    prof_name, params = VARIANTS.get(name, (name, {}))
    prof = load_profile(prof_name)
    if params:
        sel = prof.select
        prof = replace(
            prof,
            select=BackendSpec(sel.backend, {**sel.params, **params}, sel.name, sel.split_only),
        )
    return prof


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
    return {
        "chart": res.chart,
        "chart_path": res.chart_path,
        "reused": sorted(pipe.reused_s),
        "recomputed": recomputed,
    }


def song_means(rows: list[dict], pairing: str, keys: list[str]) -> dict:
    sel = [r for r in rows if r["pairing"] == pairing]
    out = {}
    for k in keys:
        v = [r[k] for r in sel if r.get(k) is not None]
        out[k] = float(np.mean(v)) if v else None
    out["n_charts"] = len(sel)
    return out


def event_ceiling(chart: dict, humans: list[dict], sample_rate: int) -> list[dict]:
    """Per human chart: the share of its onsets that some event of ours (any stem, any class)
    lies within each tolerance of, one to one. No selection can beat it: it bounds closeness
    recall by what the analysis stages found."""
    ev = np.array(sorted({int(e["sample"]) for e in chart["events"]}))
    ev_on = closeness.onsets(ev, None, sample_rate)[0]
    rows = []
    for h in humans:
        span = (int(h["start"].min()) - sample_rate, int(h["start"].max()) + sample_rate)
        r = closeness.song({"start": ev_on}, h, sample_rate, span=span)
        rows.append(
            {
                "human": h["id"],
                **{f"event_recall_{t}ms": r[f"recall_{t}ms"] for t in closeness.TOLERANCES_MS},
                "event_nps": r["nps_ours"],
            }
        )
    return rows


INTRINSIC_KEYS = (
    "anchored_offset_ms",
    "onset_support_10ms",
    "onset_support_20ms",
    "density_err",
    "supported_notes",
    "repeat_consistency",
    "subset_consistency",
    "downbeat_coverage",
    "layer_purity",
    "pacing_corr",
)


def intrinsic(chart: dict, env) -> dict[str, dict]:
    """tier -> track C's and stage 6's chart metrics (m2m.chartmetrics), whole-song tiers only."""
    rows = chartmetrics.chart_song(chart, env)
    return {
        cid: {k: r.get(k) for k in INTRINSIC_KEYS}
        for cid, r in rows.items()
        if chartmetrics.is_whole_song(cid)
    }


def human_intrinsic(humans: list[dict], env, sample_rate: int) -> list[dict]:
    """The intrinsic keys that need no beats, on the human charts: their band."""
    rows = []
    for h in humans:
        t = closeness.onsets(h["start"], None, sample_rate)[0].astype(np.float64)
        rows.append(
            {
                "human": h["id"],
                "difficulty": h["difficulty"],
                "anchored_offset_ms": metrics.anchored_offset_ms(t, env, sample_rate),
                **{
                    f"onset_support_{tol}ms": chartmetrics.onset_support(t, env, sample_rate, tol)
                    for tol in (10, 20)
                },
            }
        )
    return rows
