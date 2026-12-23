"""Replay a selection on a cached song: the charts a profile's selector (or one whole-song rule)
gives on the events a run already measured, without running any analysis stage.

A run (`m2m run`, `m2m bench --keep-work`) leaves a work dir per song: the canonical audio,
the stems, the lattice's events and the chart file with its tempo map and sections. Selection
is light (seconds per song), so a selector's settings can be tried on many songs at once, and
a rule can be scored from outside against another target (human-made charts):

    from m2m import replay
    charts = replay.replay(work_dir, "v4_pulse_lead", {"derive": {"lead_share": 0.6}})
    whole = replay.whole_song(work_dir, "layered")  # tier -> chart

`params` go over the profile's own selector parameters (a key replaces the profile's value,
as `extends` does). The events are the work dir's cached lattice, which a later run with other
lattice or event settings replaces in place: replay before that, or on a copy (`cp -al`).
Nothing here moves a time or makes an event: the charts reference the cached events by id.
"""

from __future__ import annotations

import copy
import json
import tempfile
from pathlib import Path

import numpy as np

from m2m import audio as audio_io
from m2m import stem_flags
from m2m.pipeline import SPLIT_EVENTS, STAGE_DIRS, load_profile
from m2m.stages import StageInputs, make_backend

TIERS = ("easy", "normal", "hard", "expert")


def _stems_dir(work_dir: Path, chart: dict) -> Path | None:
    """The run's stems folder: the one its chart's provenance names, else the fullest."""
    root = work_dir / STAGE_DIRS["stems"]
    if not root.is_dir():
        return None
    for key in (chart.get("provenance") or {}).get("models") or {}:
        if key.startswith("stems."):
            d = root / key.split(".", 1)[1]
            if (d / "stems.json").exists():
                return d
    dirs = [d for d in root.iterdir() if (d / "stems.json").exists()]
    return max(dirs, key=lambda d: (len(list(d.glob("*.flac"))), d.name)) if dirs else None


def inputs(work_dir: str | Path, chart: dict | None = None, profile: str = "split") -> StageInputs:
    """The selector's inputs for a cached song: its audio, its stems with energy (flags as
    the pipeline computes them), the lattice's events and split events, and the tempo map and
    sections of the run's chart (`chart`, else the work dir's chart.json)."""
    work_dir = Path(work_dir)
    if chart is None:
        chart = json.loads((work_dir / "chart.json").read_text())
    audio = audio_io.load(work_dir / STAGE_DIRS["audio"] / "audio.flac")
    lat = work_dir / STAGE_DIRS["lattice"]
    events = json.loads((lat / "events.json").read_text())
    split_events = (
        json.loads((lat / SPLIT_EVENTS).read_text()) if (lat / SPLIT_EVENTS).exists() else None
    )
    stems, meta = {}, None
    d = _stems_dir(work_dir, chart)
    if d is not None:
        meta = json.loads((d / "stems.json").read_text())
        mix = audio.mono()
        for name, s in meta["stems"].items():
            pcm, _sr = audio_io.read_pcm16(d / s["file"])
            x = pcm.astype(np.float64).mean(axis=1) / 32768.0
            s.update(stem_flags.stem_energy(x, mix, audio.sample_rate))
            if s["energy"]:
                stems[name] = d / s["file"]
    return StageInputs(
        audio=audio,
        audio_meta={},
        work_dir=work_dir,
        stems=stems,
        stems_meta=meta,
        tempo_map=chart["tempo_map"],
        events=events,
        split_events=split_events,
        sections=chart["sections"],
        settings={"lattice": load_profile(profile).lattice},
        analysis_dirs={
            model: work_dir / STAGE_DIRS[stage] / name
            for model in (chart.get("provenance") or {}).get("models", {})
            for stage, _, name in [model.partition(".")]
            if stage in ("tempo", "events")
        },
    )


def select(inp: StageInputs, profile: str = "split", params: dict | None = None, out_dir=None):
    """The charts of `profile`'s selector, `params` over its own, on these inputs. Its
    reports (split.json, ...) go to `out_dir`, or nowhere (a temporary folder) if None: the
    work dir is a cache, often shared, and is never written."""
    spec = load_profile(profile).select
    b = make_backend("select", spec.backend, {**copy.deepcopy(spec.params), **(params or {})})
    if out_dir is None:
        with tempfile.TemporaryDirectory(prefix="m2m-replay-") as tmp:
            return b.select(inp, Path(tmp))
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    return b.select(inp, out)


def replay(work_dir, profile: str = "split", params: dict | None = None, out_dir=None):
    """select() on a cached song's inputs: the charts, as the select stage would write them."""
    return select(inputs(work_dir, profile=profile), profile, params, out_dir)


MERGED = ("derive", "ladder")  # whole_song: these settings merge key by key


def whole_song(work_dir, rule: str, params: dict | None = None, profile: str = "v3_layered"):
    """The whole-song charts (tier -> chart) of one rule (m2m.backends.derive.RULES) on a
    cached song: `profile`'s selector (a version 3 profile: piece charts, the ladder, a
    derived whole-song chart) with `mix_rule: rule`. `params` go over it; its `derive` and
    `ladder` keys go over the profile's own, key by key (`{"ladder": {"easy_nps": 1.2}}`
    keeps the ratio and the cap; `{"derive": {"lead_share": 0.6}}`, pulse_lead's share)."""
    base = load_profile(profile).select.params
    over = dict(params or {})
    for key in MERGED:
        if key in over or base.get(key):
            over[key] = {**copy.deepcopy(base.get(key) or {}), **(over.get(key) or {})}
    charts = replay(work_dir, profile, {**over, "mix_rule": rule})
    return {c["id"]: c for c in charts if c["id"] in TIERS}
