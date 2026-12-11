"""The difficulty family's report tables (docs/tracks/H/difficulty.md), aggregates only.

Usage: python -I scripts/track_h/difficulty_report.py [--out SUMMARY.json]

1. Does the star rating rank the human charts as people did? `sr_rank_corr` and
   `sr_1lane_rank_corr` per source (mean over songs, 95 % bootstrap over songs), every song of
   tier_h_sm, tier_h_bms and tier_h_ch (per part); osu! from the bands file (per set). And how
   far apart the two forms rank: Spearman between `sr` and `sr_1lane` over a source's charts.
2. Where do our tiers fall in the bands? Our v3_layered charts of the StepMania train songs
   (shared/cache/track_h/work_sm): per tier, the median over songs and the share of songs
   inside each source's band; the ladder keys and `sr_gap` by name; the groove radar beside the
   human StepMania charts'.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from m2m.metrics import bootstrap_ci
from m2m.scorecard import core, difficulty
from m2m.scorecard.core import REGISTRY, TIERS

ROOT = Path(__file__).resolve().parents[2]
SETS = ROOT / "shared" / "datasets"
WORK = ROOT / "shared" / "cache" / "track_h" / "work_sm"


def read(path: Path) -> dict:
    for _ in range(10):  # track H's runner may be rewriting the file
        try:
            return json.loads(path.read_text())
        except json.JSONDecodeError:
            time.sleep(2)
    raise RuntimeError(f"{path} stayed unreadable")


def mean_ci(v: list) -> str:
    v = [x for x in v if x is not None]
    if not v:
        return "–"
    ci = bootstrap_ci(v)
    tail = f" [{ci[0]:.2f}, {ci[1]:.2f}]" if ci else ""
    return f"{np.mean(v):.2f}{tail} (n={len(v)})"


def spearman_pooled(rows: list[dict]) -> float | None:
    xs = [r["sr"] for r in rows if r["sr"] is not None and r["sr_1lane"] is not None]
    ys = [r["sr_1lane"] for r in rows if r["sr"] is not None and r["sr_1lane"] is not None]
    return difficulty.spearman(xs, ys)


def rank_section() -> dict:
    out = {}
    print("## 1. sr_rank_corr per source (mean over songs, 95 % bootstrap over songs)\n")
    print("| source | modes | sr_rank_corr | sr_1lane_rank_corr | sr vs sr_1lane (charts) |")
    print("|---|---|---|---|---|")
    plan = [
        ("sm", "tier_h_sm", ("dance-single",)),
        ("bms", "tier_h_bms", ()),
        ("bms-7k", "tier_h_bms", ("bms-7k",)),
        ("ch.drums", "tier_h_ch", ("ch-drums",)),
        ("ch.guitar", "tier_h_ch", ("ch-guitar",)),
        ("ch.bass", "tier_h_ch", ("ch-bass",)),
        ("ch.keys", "tier_h_ch", ("ch-keys",)),
    ]
    validity = REGISTRY["rating_validity"].fn
    for name, set_name, modes in plan:
        index = read(SETS / set_name / "index.json")
        a, b, within, rows = [], [], [], []
        for it in index["items"]:
            hs = core.humans(read(SETS / set_name / it["human"]), modes)
            v = validity({}, hs, None)
            a.append(v["sr_rank_corr"])
            b.append(v["sr_1lane_rank_corr"])
            srow = [
                {"sr": difficulty.sr_lanes(h), "sr_1lane": difficulty.sr_one_lane(h)} for h in hs
            ]
            rows += srow
            within.append(spearman_pooled(srow))
        pooled = spearman_pooled(rows)
        out[name] = {"sr": a, "sr_1lane": b, "within": within, "pooled": pooled}
        w = [x for x in within if x is not None]
        print(
            f"| {name} | {','.join(modes) or 'all'} | {mean_ci(a)} | {mean_ci(b)} | "
            f"pooled {pooled:.2f}, within song {np.mean(w):.2f} (n={len(w)}) |"
        )
    bands = difficulty.bands()
    o = bands.get("osu_rank_corr")
    if o:
        for k in ("sr", "sr_1lane"):
            ci = o[k]["ci95"]
            print(
                f"| osu ({k}) | mania-4k, by name | {o[k]['mean']:.2f} [{ci[0]:.2f}, "
                f"{ci[1]:.2f}] (n={o[k]['n_sets']} sets); ≥0.8 in {o[k]['share_ge_0.8']:.0%} | | |"
            )
    print()
    return out


def our_songs() -> list[tuple[dict, dict, list[core.Notes], core.Song]]:
    index = {i["id"]: i for i in read(SETS / "tier_h_sm" / "index.json")["items"]}
    runs = {}
    for line in (WORK / "runs.jsonl").read_text().splitlines():
        r = json.loads(line)
        if r.get("ok") and r["item"] in index and index[r["item"]]["split"] == "train":
            runs[r["item"]] = r
    out = []
    for item_id, r in sorted(runs.items()):
        chart = WORK / Path(r["work"]).name / "chart.json"
        if not chart.exists():
            continue
        doc = read(chart)
        item = index[item_id]
        hs = core.humans(read(SETS / "tier_h_sm" / item["human"]), ("dance-single",))
        song = core.Song(
            item=item_id,
            sample_rate=doc["audio"]["sample_rate"],
            num_samples=doc["audio"]["num_samples"],
            audio_path=SETS / "tier_h_sm" / item["file"],
        )
        out.append((doc, item, hs, song))
    return out


def inside(x, b) -> bool | None:
    if x is None or b is None:
        return None
    return b[0] <= x <= b[1]


def share(v: list) -> str:
    v = [x for x in v if x is not None]
    return f"{np.mean(v):.0%}" if v else "–"


def med(v: list) -> str:
    v = [x for x in v if x is not None]
    if not v:
        return "–"
    return f"{np.median(v):.2f} ({np.percentile(v, 10):.2f}–{np.percentile(v, 90):.2f})"


def band_str(src: str, tier: str | None, key: str) -> str:
    b = difficulty.band_for(src, tier, key)
    return f"{b[0]:.2f}–{b[1]:.2f}" if b else "–"


def ours_section() -> dict:
    songs = our_songs()
    print(f"## 2. Our v3_layered tiers on {len(songs)} StepMania train songs\n")
    sr1 = REGISTRY["star_rating_one_lane"].fn
    rate = REGISTRY["onset_rate_metric"].fn
    srl = REGISTRY["star_rating_lanes"].fn
    vals: dict = {}
    for doc, _item, hs, song in songs:
        tiers = core.whole_song(doc)
        for t, n in tiers.items():
            vals.setdefault(("whole", t), []).append(
                {
                    **sr1(n, song),
                    **rate(n, song),
                    **difficulty.radar_time(n, song),
                    **difficulty.radar_beats(n, song),
                }
            )
            named = [h for h in hs if h.tier == t]
            gaps = [REGISTRY["star_rating_gap"].fn(n, h, song)["sr_gap"] for h in named]
            vals.setdefault(("gap", t), []).append(float(np.mean(gaps)) if gaps else None)
        for part in ("drums", "bass", "guitar", "piano", "vocals", "other"):
            for t in TIERS:
                cid = f"{part}.{t}"
                if any(c["id"] == cid for c in doc["charts"]):
                    n = core.ours(doc, cid)
                    if len(n) and not core.unmet(("lanes",), n, song):
                        vals.setdefault((part, t), []).append({**srl(n, song), **rate(n, song)})
        vals.setdefault("ladder", []).append(REGISTRY["tier_ladder"].fn(tiers, hs, song))
        for h in hs:
            vals.setdefault(("human", h.tier), []).append(
                {**difficulty.radar_time(h, song), **difficulty.radar_beats(h, song)}
            )
    sources = ["sm", "bms", "osu"]
    for key in ("sr_1lane", "onset_rate"):
        print(f"### `{key}`: our whole-song tiers against the human bands (p10–p90)\n")
        head = " | ".join(f"{s} band | inside" for s in sources)
        print(f"| tier | ours: median (p10–p90 over songs) | {head} |")
        print("|---|---|" + "---|---|" * len(sources))
        for t in TIERS:
            v = [r[key] for r in vals.get(("whole", t), [])]
            cells = []
            for s in sources:
                b = difficulty.band_for(s, t, key)
                cells += [band_str(s, t, key), share([inside(x, b) for x in v])]
            print(f"| {t} | {med(v)} | " + " | ".join(cells) + " |")
        print()
    print("### `sr` with lanes: our per-part maps against Clone Hero's parts (p10–p90)\n")
    print("| map | songs | ours: median (p10–p90) | CH band | inside | onset_rate ours | CH band |")
    print("|---|---|---|---|---|---|---|")
    for part, ch in (("drums", "ch.drums"), ("bass", "ch.bass"), ("guitar", "ch.guitar")):
        for t in TIERS:
            rs = vals.get((part, t), [])
            if not rs:
                continue
            v = [r["sr"] for r in rs]
            b = difficulty.band_for(ch, t, "sr")
            print(
                f"| {part}.{t} | {len(rs)} | {med(v)} | {band_str(ch, t, 'sr')} | "
                f"{share([inside(x, b) for x in v])} | {med([r['onset_rate'] for r in rs])} | "
                f"{band_str(ch, t, 'onset_rate')} |"
            )
    print()
    lad = vals.get("ladder", [])
    print("### Ladder keys (mean over songs, 95 % bootstrap)\n")
    print("| key | ours | human band (sm) |")
    print("|---|---|---|")
    print(f"| tier_order_ok | {mean_ci([r['tier_order_ok'] for r in lad])} | |")
    sp = [r["tier_spread"] for r in lad]
    b = difficulty.band_for("sm", None, "tier_spread")
    print(
        f"| tier_spread | {mean_ci(sp)}; inside the band {share([inside(x, b) for x in sp])} | "
        f"{band_str('sm', None, 'tier_spread')} |"
    )
    for t in TIERS:
        print(f"| ladder_ratio_{t} | {mean_ci([r[f'ladder_ratio_{t}'] for r in lad])} | |")
    print(f"| ladder_log_err | {mean_ci([r['ladder_log_err'] for r in lad])} | |")
    for t in TIERS:
        print(f"| sr_gap ({t}, by name) | {mean_ci(vals.get(('gap', t), []))} | |")
    print()
    print("### Groove radar: medians over songs, ours | the human StepMania charts of the tier\n")
    radar = ("radar_stream", "radar_voltage", "radar_air", "radar_freeze", "radar_chaos")
    print("| tier | " + " | ".join(r.removeprefix("radar_") for r in radar) + " |")
    print("|---|" + "---|" * len(radar))
    for t in TIERS:
        ours = vals.get(("whole", t), [])
        hum = vals.get(("human", t), [])
        cells = []
        for r in radar:
            o = [x[r] for x in ours if x[r] is not None]
            h = [x[r] for x in hum if x[r] is not None]
            cells.append(f"{np.median(o):.2f} \\| {np.median(h):.2f}" if o and h else "–")
        print(f"| {t} | " + " | ".join(cells) + " |")
    print()
    return {"n_songs": len(songs)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args()
    summary = {"rank": rank_section(), "ours": ours_section()}
    if a.out:
        a.out.write_text(json.dumps(summary, default=str))


if __name__ == "__main__":
    main()
