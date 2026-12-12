"""Score a Tier H set's songs for a list of selection variants (docs/tracks/H/scorecard.md).

For each song with a cached run (`scripts/track_h/run_items.py`), each variant's charts are
replayed on the run's events (`m2m.replay`: no analysis stage runs, nothing is written to the
work dir), and every registered metric (m2m.scorecard.core.REGISTRY) is applied:
- `chart` metrics to each of our whole-song tiers (group `whole`), each per-part map (group
  `part`) and, once per song, each human chart (group `human`);
- `pair` metrics to each human chart and the tier it pairs with, by name and by density;
- `ladder` metrics to the four tiers with the human charts;
- `humans` metrics once per song.

The results file keeps one row per (song, variant, chart or pair) with its values, so any
aggregate and interval can be recomputed (m2m.scorecard.table). A metric that fails on a chart
is recorded in the row's `errors` and the run goes on.
"""

from __future__ import annotations

import copy
import importlib
import json
import time
from pathlib import Path

import numpy as np

from m2m import closeness as cl
from m2m import replay
from m2m.jsonio import read_json
from m2m.pipeline import load_profile
from m2m.scorecard import core

FAMILY_MODULES = ("closeness", "timing", "difficulty", "playability", "musicality", "instrument")
FORMAT = "m2m-scorecard/0.1"
# The human charts scored per set: the game mode each source's charts are played in.
SET_MODES = {
    "tier_h_sm": ("dance-single",),
    "tier_h_osu": ("mania-4k",),
    # single play (5 and 7 keys) for density and tier matching; 14-key and the 9-button (pop'n)
    # charts are reported apart, never pooled (coordinator, 2026-12-12): --modes
    "tier_h_bms": ("bms-5k", "bms-7k"),
    "tier_h_ch": (),
}


def load_families() -> list[str]:
    """Import every family module present; return their names."""
    got = []
    for m in FAMILY_MODULES:
        name = f"m2m.scorecard.{m}"
        try:
            importlib.import_module(name)
        except ModuleNotFoundError as e:
            if e.name == name:
                continue
            raise
        got.append(m)
    return got


# A search's variants: name -> (profile, select params over it), registered by the caller
# (scripts/track_h/scorecard.py --spec). Looked up before m2m.human.score's named variants.
SEARCH: dict[str, tuple[str, dict]] = {}
# The families scored (None: all). A search scores the families its objective and gates read.
ONLY: set[str] | None = None


def variant_spec(variant: str) -> tuple[str, dict]:
    from m2m.human.score import VARIANTS

    prof, params = SEARCH.get(variant) or VARIANTS.get(variant, (variant, {}))
    base = load_profile(prof).select.params
    over = copy.deepcopy(params)
    for key in replay.MERGED:  # these settings merge key by key, as m2m.replay.whole_song does
        if key in over:
            over[key] = {**copy.deepcopy(base.get(key) or {}), **over[key]}
    return prof, over


def _notes(charts: list[dict], events: list[dict], tempo_map: dict, sr: int):
    whole, parts = {}, {}
    for c in charts:
        n = core.from_ours(c, events, tempo_map, sr)
        if not c.get("instrument") and not c.get("piece") and c.get("tier") in core.TIERS:
            whole[c["tier"]] = n
        elif c.get("instrument"):
            parts[c["id"]] = n
    return whole, parts


def _onset_nps(n: core.Notes, span: tuple[int, int], sr: int) -> float:
    k = (n.start >= span[0]) & (n.start <= span[1])
    return len(cl.onsets(n.start[k], None, sr)[0]) / max(1e-9, (span[1] - span[0]) / sr)


def part_tiers(part_maps: dict[str, core.Notes], instrument: str) -> dict[str, core.Notes]:
    """Our maps of one instrument (no drum piece), tier -> Notes."""
    return {
        n.tier: n
        for n in part_maps.values()
        if n.instrument == instrument and not n.piece and n.tier in core.TIERS
    }


def pairings(tiers: dict[str, core.Notes], humans: list[core.Notes], sr: int) -> list[tuple]:
    """(human, pairing, tier) for every human chart: by name and by density. Density pairs on
    our tiers' onsets per second over the human charts' spans, averaged over the song's charts
    (as m2m.human.score.score_song)."""
    if not humans or not tiers:
        return []
    spans = [(int(h.start.min()) - sr, int(h.start.max()) + sr) for h in humans]
    nps = {t: float(np.mean([_onset_nps(n, s, sr) for s in spans])) for t, n in tiers.items()}
    out = []
    for h, span in zip(humans, spans, strict=True):
        h_nps = len(cl.onsets(h.start, None, sr)[0]) / ((span[1] - span[0]) / sr)
        for how, tier in (
            ("name", h.tier),
            ("density", cl.tier_by_density(h_nps, nps)),
        ):
            if tier in tiers:
                out.append((h, how, tier))
    return out


def _call(m: core.Metric, args: tuple, notes, song, row: dict) -> None:
    miss = core.unmet(m.needs, notes, song)
    if miss:
        row.setdefault("skipped", {})[m.name] = miss
        return
    try:
        vals = m.fn(*args)
    except Exception as e:  # noqa: BLE001 - one metric's failure must not stop the set
        row.setdefault("errors", {})[m.name] = repr(e)[:300]
        return
    for k, v in (vals or {}).items():
        if isinstance(v, (np.floating, np.integer)):
            v = v.item()
        row["values"][k] = v


def _metrics(kind: str) -> list[core.Metric]:
    return [
        m for m in core.REGISTRY.values() if m.kind == kind and (ONLY is None or m.family in ONLY)
    ]


def score_item(
    set_dir: Path,
    item: dict,
    work_dir: Path,
    variants: list[str],
    modes: tuple[str, ...],
    parts: bool = True,
    log=print,
) -> list[dict]:
    """Every row of one song: the human charts' rows once, then each variant's."""
    hdoc = read_json(set_dir / item["human"])
    humans = core.humans(hdoc, modes)
    rows: list[dict] = []
    base = {"item": item["id"], "split": item["split"], "song": item["song"]}
    if not humans:
        return [{**base, "kind": "none", "values": {}, "note": "no human chart in the modes"}]
    inputs_by_lattice: dict[str, object] = {}
    song = None
    for variant in variants:
        prof, params = variant_spec(variant)
        lat_key = json.dumps(load_profile(prof).lattice, sort_keys=True, default=str)
        if lat_key not in inputs_by_lattice:
            inputs_by_lattice[lat_key] = replay.inputs(work_dir, profile=prof)
        inp = inputs_by_lattice[lat_key]
        sr = inp.audio.sample_rate
        if sr != hdoc["sample_rate"] or inp.audio.pcm.shape[0] != hdoc["num_samples"]:
            raise ValueError(f"{item['id']}: our audio does not match the item's")
        events = list(inp.events) + list(inp.split_events or [])
        if song is None:
            song = core.song(set_dir, item, {"tempo_map": inp.tempo_map, "sections": inp.sections})
            song._audio = inp.audio
            song.events = np.array(sorted({int(e["sample"]) for e in events}), dtype=np.int64)
            song.extra["events"] = events  # full event records (musicality: supported_notes)
            song.extra["work_dir"] = Path(work_dir)  # instrument: the run's vocal stem
            song.extra["human_doc"] = hdoc  # instrument: vocal slides, Clone Hero's own fields
            for m in _metrics("humans"):
                row = {**base, "variant": None, "kind": "humans", "values": {}}
                _call(m, (humans, song), None, song, row)
                rows.append(row)
            for h in humans:
                row = {**base, "variant": None, "kind": "chart", "group": "human", "chart": h.id}
                row.update(tier=h.tier, level=h.level, difficulty_name=None, values={})
                for m in _metrics("chart"):
                    _call(m, (h, song), h, song, row)
                rows.append(row)
        t0 = time.perf_counter()
        charts = replay.select(inp, prof, params)
        replay_s = time.perf_counter() - t0
        whole, part_maps = _notes(charts, events, inp.tempo_map, sr)
        song.extra["chart_doc"] = {
            "events": events,
            "charts": charts,
            "tempo_map": inp.tempo_map,
            "sections": inp.sections,
        }
        vb = {**base, "variant": variant}
        rows.append({**vb, "kind": "cost", "values": {"replay_s": round(replay_s, 3)}})
        groups = [("whole", whole)] + ([("part", part_maps)] if parts else [])
        for group, charts_by in groups:
            for cid, n in charts_by.items():
                row = {**vb, "kind": "chart", "group": group, "chart": cid, "tier": n.tier}
                row["values"] = {}
                for m in _metrics("chart"):
                    _call(m, (n, song), n, song, row)
                rows.append(row)
        whole_humans = [h for h in humans if not h.instrument]
        paired = [("whole", None, whole, x) for x in pairings(whole, whole_humans, sr)]
        for inst in sorted({h.instrument for h in humans if h.instrument}):
            ours_inst = part_tiers(part_maps, inst)
            hs = [h for h in humans if h.instrument == inst]
            paired += [("part", inst, ours_inst, x) for x in pairings(ours_inst, hs, sr)]
        for group, inst, by_tier, (h, how, tier) in paired:
            row = {**vb, "kind": "pair", "group": group, "instrument": inst, "pairing": how}
            row.update(tier=tier, human=h.id, human_tier=h.tier, values={})
            for m in _metrics("pair"):
                _call(m, (by_tier[tier], h, song), by_tier[tier], song, row)
            rows.append(row)
        if whole_humans:
            row = {**vb, "kind": "ladder", "values": {}}
            for m in _metrics("ladder"):
                _call(m, (whole, whole_humans, song), None, song, row)
            rows.append(row)
        log(f"  {variant}: replay {replay_s:.1f} s, {len(whole)} tiers, {len(part_maps)} parts")
    return rows


def cost_rows(work_root: Path, profile: str) -> dict[str, dict]:
    """Per item, the pipeline's cost from the runner's log (the last ok run of the profile)."""
    out = {}
    log = work_root / "runs.jsonl"
    if not log.exists():
        return out
    for line in log.read_text().splitlines():
        r = json.loads(line)
        if r.get("ok") and r.get("profile") == profile:
            out[r["item"]] = r
    return out


def key_table() -> dict:
    return {
        k.name: {
            "family": k.family,
            "direction": k.direction,
            "ref": k.ref,
            "headline": k.headline,
            "metric": next(m.name for m in core.REGISTRY.values() if k in m.keys),
        }
        for k in core.KEYS.values()
    }
