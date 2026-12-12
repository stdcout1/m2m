"""The human bands of the difficulty family (m2m.scorecard.difficulty), aggregates only.

Usage: python -I scripts/track_h/difficulty_bands.py [--out src/m2m/scorecard/bands/difficulty.json]
       [--rows ROWS.json]

For every human chart: `sr` (lanes), `sr_1lane`, `onset_rate` and its tier by name; per song and
mode (Clone Hero: part), the ladder: onset rate per tier (median over the tier's charts), the
log steps between adjacent tiers and the spread of expert over easy. The bands are the 10th,
50th and 90th percentiles (with n) per source and tier:
- `sm`: tier_h_sm, dance-single; `bms`: tier_h_bms, bms-7k; `ch.drums`, `ch.guitar`, `ch.bass`:
  tier_h_ch per part. Train songs only: held-out songs guide nothing. These are 60 s excerpts.
- `osu` (pooled) and one per folder `search-*`: every osu!mania 4K map of the human's 621 sets,
  whole maps. The maps are read with code only (`python -I`); nothing but aggregates leaves
  this script.
- `pooled`: the ladders of every source together (for `tier_order_ok` when a song's source has
  no band).

`--rows` also writes the per-chart rows of the tier_h sets (no osu! rows) for the report.
"""

from __future__ import annotations

import argparse
import json
import time
import zipfile
from collections import Counter
from pathlib import Path

import numpy as np

from m2m.closeness import tier_by_name
from m2m.metrics import bootstrap_ci
from m2m.scorecard import core, difficulty
from m2m.scorecard.core import TIERS

ROOT = Path(__file__).resolve().parents[2]
SETS = ROOT / "shared" / "datasets"
SOURCES = {
    "sm": ("tier_h_sm", ("dance-single",)),
    "bms": ("tier_h_bms", ("bms-7k",)),
    "ch": ("tier_h_ch", ("ch-drums", "ch-guitar", "ch-bass")),
}
OSU_SR = 48000


def pct(values: list[float]) -> dict:
    v = [x for x in values if x is not None and np.isfinite(x)]
    if not v:
        return {"n": 0, "p10": None, "p50": None, "p90": None}
    return {
        "n": len(v),
        "p10": float(np.percentile(v, 10)),
        "p50": float(np.percentile(v, 50)),
        "p90": float(np.percentile(v, 90)),
        "max": float(np.max(v)),
    }


def chart_row(n: core.Notes) -> dict:
    return {
        "mode": n.mode,
        "tier": n.tier,
        "level": n.level,
        "label": difficulty.human_label(n),
        "n": len(n),
        "sr": difficulty.sr_lanes(n),
        "sr_1lane": difficulty.sr_one_lane(n),
        "onset_rate": difficulty.onset_rate(n),
    }


def ladder_rows(charts: list[core.Notes]) -> list[dict]:
    """One ladder per mode: rates per tier, steps, spread."""
    by_mode: dict[str, list[core.Notes]] = {}
    for c in charts:
        by_mode.setdefault(c.mode or "", []).append(c)
    out = []
    for mode, cs in by_mode.items():
        rates = difficulty.tier_rates(cs)
        srs: dict[str, list[float]] = {}
        for c in cs:
            if c.tier in TIERS:
                v = difficulty.sr_one_lane(c)
                if v is not None:
                    srs.setdefault(c.tier, []).append(v)
        sr_t = {t: float(np.median(v)) for t, v in srs.items()}
        present = [t for t in TIERS if t in sr_t]
        out.append(
            {
                "mode": mode,
                "rates": rates,
                "steps": difficulty.ladder_steps(rates),
                "sr_steps": [sr_t[b] - sr_t[a] for a, b in zip(present, present[1:], strict=False)],
                "spread": (
                    float(np.log(rates["expert"] / rates["easy"]))
                    if rates.get("easy") and rates.get("expert")
                    else None
                ),
            }
        )
    return out


def summarise(rows: list[dict], ladders: list[dict]) -> dict:
    tiers = {}
    for t in TIERS:
        rs = [r for r in rows if r["tier"] == t]
        tiers[t] = {k: pct([r[k] for r in rs]) for k in ("sr", "sr_1lane", "onset_rate")}
    return {
        "n_charts": len(rows),
        "n_untiered": sum(1 for r in rows if r["tier"] not in TIERS),
        "tiers": tiers,
        "ladder": {
            "tier_spread": pct([lad["spread"] for lad in ladders]),
            "step_log_rate": pct([s for lad in ladders for s in lad["steps"]]),
            "step_sr_1lane": pct([s for lad in ladders for s in lad["sr_steps"]]),
            "n_ladders": len(ladders),
        },
    }


def tier_h(source: str, split: str = "train") -> tuple[dict[str, tuple], list[dict]]:
    """Per band name: (chart rows, ladders); and every chart row with its song."""
    from m2m.jsonio import read_json

    set_name, modes = SOURCES[source]
    set_dir = SETS / set_name
    index = read_json(set_dir / "index.json")
    groups: dict[str, tuple[list, list]] = {}
    all_rows = []
    for it in index["items"]:
        if split != "all" and it["split"] != split:
            continue
        doc = read_json(set_dir / it["human"])
        charts = core.humans(doc, modes)
        for c in charts:
            name = f"ch.{c.mode.split('-', 1)[1]}" if source == "ch" else source
            row = chart_row(c)
            groups.setdefault(name, ([], []))[0].append(row)
            all_rows.append({**row, "song": it["id"], "split": it["split"], "band": name})
        for lad in ladder_rows(charts):
            name = f"ch.{lad['mode'].split('-', 1)[1]}" if source == "ch" else source
            groups.setdefault(name, ([], []))[1].append(lad)
    return groups, all_rows


def osu_sets(folders: list[Path]) -> dict[str, tuple[list, list]]:
    """Per folder: (chart rows, ladders) of every 4K map, one ladder per set (.osz)."""
    from m2m import osu
    from m2m.human import osumania

    groups: dict[str, tuple[list, list]] = {}
    errors: Counter = Counter()
    keys: Counter = Counter()
    for folder in folders:
        rows, ladders = groups.setdefault(folder.name, ([], []))
        for osz in sorted(folder.glob("*.osz")):
            charts = []
            try:
                with zipfile.ZipFile(osz) as z:
                    names = [i for i in z.infolist() if i.filename.lower().endswith(".osu")]
                    texts = [z.read(i).decode("utf-8-sig") for i in names]
            except Exception as e:  # noqa: BLE001 - counted by type only
                errors[type(e).__name__] += 1
                continue
            for text in texts:
                try:
                    ch = osumania.from_beatmap(osu.parse(text))
                except Exception as e:  # noqa: BLE001
                    errors[type(e).__name__] += 1
                    continue
                if ch is None:
                    continue
                keys[ch.lanes] += 1
                if ch.lanes != 4 or len(ch.notes) < 16:
                    continue
                n = core.Notes(
                    id="osu",
                    source="human",
                    sample_rate=OSU_SR,
                    start=np.array([round(x.time * OSU_SR) for x in ch.notes], dtype=np.int64),
                    end=np.array(
                        [
                            round(x.end_time * OSU_SR) if x.end_time is not None else -1
                            for x in ch.notes
                        ],
                        dtype=np.int64,
                    ),
                    lane=np.array([x.lane for x in ch.notes], dtype=np.int64),
                    n_lanes=4,
                    tier=tier_by_name(ch.difficulty or ""),
                    difficulty=None,  # the name stays here: only its tier is kept
                    mode=ch.mode,
                )
                charts.append(n)
                rows.append(chart_row(n))
            lads = ladder_rows(charts)
            if lads:
                lads[0]["rank"] = _rank(rows[len(rows) - len(charts) :])
            ladders.extend(lads)
    print(f"osu!: maps by key count {dict(sorted(keys.items()))}; errors by type {dict(errors)}")
    return groups


def _rank(rows: list[dict]) -> dict:
    out = {}
    for k in ("sr", "sr_1lane"):
        xs = [r[k] for r in rows if r["label"] is not None and r[k] is not None]
        ys = [r["label"] for r in rows if r["label"] is not None and r[k] is not None]
        out[k] = difficulty.spearman(xs, ys)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=difficulty.BANDS_PATH)
    ap.add_argument("--rows", type=Path, default=None)
    ap.add_argument("--no-osu", action="store_true")
    a = ap.parse_args()
    t0 = time.time()
    out = {
        "format": "m2m-scorecard-bands/0.1",
        "family": "difficulty",
        "module_version": difficulty.VERSION,
        "osu_commit": difficulty.OSU_COMMIT,
        "percentiles": [10, 50, 90],
        "note": "aggregates only; tier_h sets: train songs, 60 s excerpts; osu: whole maps, 4K",
        "sources": {},
    }
    every_ladder = []
    rows_out = []
    for source in SOURCES:
        groups, rows = tier_h(source)
        rows_out += rows
        for name, (rs, lads) in sorted(groups.items()):
            out["sources"][name] = {"set": SOURCES[source][0], **summarise(rs, lads)}
            every_ladder += lads
    if not a.no_osu:
        folders = sorted((SETS / "osu").glob("search-*"))
        groups = osu_sets(folders)
        pooled_rows, pooled_lads = [], []
        for name, (rs, lads) in sorted(groups.items()):
            out["sources"][f"osu.{name}"] = {"set": "osu", **summarise(rs, lads)}
            pooled_rows += rs
            pooled_lads += lads
        out["sources"]["osu"] = {
            "set": "osu",
            "folders": len(groups),
            **summarise(pooled_rows, pooled_lads),
        }
        every_ladder += pooled_lads
        ranks = [lad.get("rank") for lad in pooled_lads if lad.get("rank")]
        out["osu_rank_corr"] = {}
        for k in ("sr", "sr_1lane"):
            v = [r[k] for r in ranks if r[k] is not None]
            out["osu_rank_corr"][k] = {
                "n_sets": len(v),
                "mean": float(np.mean(v)) if v else None,
                "ci95": bootstrap_ci(v),
                "share_ge_0.8": float(np.mean([x >= 0.8 for x in v])) if v else None,
            }
    out["sources"]["pooled"] = {
        "set": "all",
        "ladder": summarise([], every_ladder)["ladder"],
    }
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(out, indent=1) + "\n")
    if a.rows:
        a.rows.write_text(json.dumps(rows_out))
    print(f"bands written to {a.out} in {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
