"""The playability family's table (docs/tracks/H/playability.md): every key on our charts of the
StepMania train songs and on the human charts of each Tier H source, aggregates only.

Usage: playability_table.py [--work shared/cache/track_h/work_sm] [--split train]
                            [--rows OUT.json]

- Ours: each song's chart.json (runs.jsonl maps item to work dir; read with a retry while the
  runner rewrites them). Groups: `whole` (the whole-song tiers, no lanes), `part:<instrument>`
  (per-part maps with lanes), `piece` (the drum-piece maps, one lane, no lanes field).
- Humans: every chart of the split's items of tier_h_sm, tier_h_bms and tier_h_ch, grouped by
  source and mode (and all modes of a source together).

Writes the per-chart rows (no titles, no notes) to --rows and prints the markdown tables.
"""

from __future__ import annotations

import argparse
import json
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

from m2m import paths
from m2m.metrics import bootstrap_ci
from m2m.scorecard import core
from m2m.scorecard import playability as P

TIERS = core.TIERS
SOURCES = {"sm": "tier_h_sm", "bms": "tier_h_bms", "ch": "tier_h_ch"}
FAMILY_METRICS = [m for m in core.REGISTRY.values() if m.family == "playability"]


def read_json_retry(path: Path, tries: int = 10):
    for k in range(tries):
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            if k == tries - 1:
                raise
            time.sleep(2)
    return None


def score(n: core.Notes, song: core.Song) -> dict:
    out: dict = {}
    for m in FAMILY_METRICS:
        if core.unmet(m.needs, n, song):
            continue
        out.update(m.fn(n, song))
    return out


def extra(n: core.Notes, song: core.Song) -> dict:
    """Diagnostics beside the keys: the parts of gaps and snaps, the flam gaps themselves."""
    j = P.flam_partners(n)
    g = P.flam_gaps(n)
    same = 0
    if n.beat is not None:
        same = sum(
            n.beat[i] is not None and n.beat[i] == n.beat[k] for i, k in enumerate(j) if k >= 0
        )
    row = {
        "notes": len(n),
        "flam_gaps_ms": (g[g >= 0] * 1000.0 / n.sample_rate).round(3).tolist(),
        "flam_same_beat": int(same),
        "gap_parts": P.gap_parts(n, song),
    }
    if not core.unmet(("beats",), n, song):
        row["snap_parts"] = P.snap_parts(n)
    return row


def ours_rows(work_root: Path, items: dict[str, dict], set_dir: Path) -> list[dict]:
    runs = [json.loads(x) for x in (work_root / "runs.jsonl").read_text().splitlines() if x.strip()]
    last: dict[str, dict] = {}
    for r in runs:
        if r.get("ok") and r["item"] in items:
            last[r["item"]] = r
    rows = []
    for item, r in sorted(last.items()):
        chart_path = work_root / Path(r["work"]).name / "chart.json"
        if not chart_path.exists():
            continue
        doc = read_json_retry(chart_path)
        song = core.song(set_dir, items[item], doc)
        sr = doc["audio"]["sample_rate"]
        for c in doc["charts"]:
            tier = c.get("tier") or c["id"].rsplit(".", 1)[-1]
            if tier not in TIERS:
                continue
            if c.get("piece"):
                group = "piece"
            elif c.get("instrument"):
                group = f"part:{c['instrument']}"
            else:
                group = "whole"
            n = core.from_ours(c, doc["events"], doc["tempo_map"], sr)
            if len(n) == 0:
                continue
            rows.append(
                {
                    "who": "ours",
                    "item": item,
                    "chart": c["id"],
                    "group": group,
                    "tier": tier,
                    "lanes": n.n_lanes,
                    **score(n, song),
                    **extra(n, song),
                }
            )
    return rows


def human_rows(source: str, set_dir: Path, split: str) -> list[dict]:
    index = read_json_retry(set_dir / "index.json")
    rows = []
    for it in index["items"]:
        if split and it["split"] != split:
            continue
        hdoc = read_json_retry(set_dir / it["human"])
        song = core.Song(
            item=it["id"],
            sample_rate=hdoc["sample_rate"],
            num_samples=hdoc["num_samples"],
            audio_path=set_dir / it["file"],
        )
        for n in core.humans(hdoc):
            rows.append(
                {
                    "who": source,
                    "item": it["id"],
                    "chart": n.id,
                    "group": f"{source}:{n.mode}",
                    "tier": n.tier,
                    "lanes": n.n_lanes,
                    **score(n, song),
                    **extra(n, song),
                }
            )
    return rows


# ------------------------------------------------------------------------------------ #
# Tables
# ------------------------------------------------------------------------------------ #


def fmt(x, nd=2) -> str:
    if x is None:
        return "–"
    if isinstance(x, float) and not np.isfinite(x):
        return "–"
    return f"{x:.{nd}f}"


def per_song_mean(rows: list[dict], key: str) -> list[float]:
    by: dict[str, list[float]] = defaultdict(list)
    for r in rows:
        if r.get(key) is not None:
            by[r["item"]].append(r[key])
    return [float(np.mean(v)) for v in by.values()]


def mean_ci(rows: list[dict], key: str) -> str:
    v = per_song_mean(rows, key)
    if not v:
        return "–"
    ci = bootstrap_ci(v)
    m = float(np.mean(v))
    return f"{fmt(m)} [{fmt(ci[0])}, {fmt(ci[1])}]" if ci else fmt(m)


def band_str(rows: list[dict], key: str) -> str:
    b = core.band([r.get(key) for r in rows])
    return f"{fmt(b[0])} to {fmt(b[1])}" if b else "–"


def inside_share(ours: list[dict], humans: list[dict], key: str) -> str:
    b = core.band([r.get(key) for r in humans])
    v = [r[key] for r in ours if r.get(key) is not None]
    if not b or not v:
        return "–"
    return fmt(float(np.mean([b[0] <= x <= b[1] for x in v])))


def human_groups(rows: list[dict]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        if r["who"] == "ours":
            continue
        out[r["who"]].append(r)
        out[r["group"]].append(r)
    return out


def flam_hist(rows: list[dict]) -> str:
    """One table row: flams, notes, flams per 100 notes, gap percentiles, the share of gaps
    per bin, and the share of flams whose two notes share a beat."""
    g = np.array([x for r in rows for x in r["flam_gaps_ms"]])
    n = sum(r["notes"] for r in rows)
    if not len(g):
        return f"0 | {n} | 0 | – | – | –"
    q = np.percentile(g, [10, 50, 90])
    same = sum(r.get("flam_same_beat", 0) for r in rows)
    edges = P.FLAM_BINS_MS
    shares = [
        np.mean((g >= a) & ((g <= b) if b == edges[-1] else (g < b)))
        for a, b in zip(edges, edges[1:], strict=False)
    ]
    bins = " / ".join(f"{s:.2f}" for s in shares)
    return (
        f"{len(g)} | {n} | {100 * len(g) / n:.2f} | {q[0]:.1f} / {q[1]:.1f} / {q[2]:.1f} | "
        f"{bins} | {same / len(g):.2f}"
    )


def print_tables(rows: list[dict]) -> None:
    ours = [r for r in rows if r["who"] == "ours"]
    hg = human_groups(rows)
    groups = sorted({r["group"] for r in ours}, key=lambda g: (g != "whole", g))
    srcs = [
        "sm",
        "sm:dance-single",
        "bms",
        "bms:bms-7k",
        "ch",
        *sorted(g for g in hg if g.startswith("ch:")),
    ]

    print("\n## Hard violations: share of maps with none (mean over songs, 95 % CI)\n")
    print("| group | " + " | ".join(TIERS) + " | all |")
    print("|---|" + "---|" * (len(TIERS) + 1))
    for g in groups:
        rs = [r for r in ours if r["group"] == g and r.get("hard_ok") is not None]
        if not rs:
            continue
        cells = [mean_ci([r for r in rs if r["tier"] == t], "hard_ok") for t in TIERS]
        print(f"| ours {g} | " + " | ".join(cells) + f" | {mean_ci(rs, 'hard_ok')} |")
    for s in srcs:
        rs = [r for r in hg.get(s, []) if r.get("hard_ok") is not None]
        if not rs:
            continue
        cells = [
            fmt(
                np.mean([r["hard_ok"] for r in rs if r["tier"] == t])
                if any(r["tier"] == t for r in rs)
                else None
            )
            for t in TIERS
        ]
        print(f"| {s} | " + " | ".join(cells) + f" | {fmt(np.mean([r['hard_ok'] for r in rs]))} |")

    print("\n## Hard violations by kind: share of maps with at least one\n")
    kinds = [
        k for k in P.ALL_KEYS if k.startswith("hard_") and k not in ("hard_ok", "hard_violations")
    ]
    print("| group | maps | " + " | ".join(k.removeprefix("hard_") for k in kinds) + " |")
    print("|---|---|" + "---|" * len(kinds))
    for label, rs in [(f"ours {g}", [r for r in ours if r["group"] == g]) for g in groups] + [
        (s, hg.get(s, [])) for s in srcs
    ]:
        rs = [r for r in rs if r.get("hard_ok") is not None]
        if not rs:
            continue
        cells = [fmt(np.mean([r[k] > 0 for r in rs])) for k in kinds]
        print(f"| {label} | {len(rs)} | " + " | ".join(cells) + " |")

    keys = [
        "flam_rate",
        *P.FLAM_BIN_KEYS,
        "gap_violations_per_min",
        "snap_violations",
        *P.CHECK_KEYS,
        *P.LANE_KEYS,
        "peak_nps",
        "density_spike",
    ]
    for key in keys:
        print(f"\n## {key}\n")
        print("Ours: mean over songs [95 % CI]; humans: 10th to 90th percentile over charts.\n")
        print("| who | " + " | ".join(TIERS) + " |")
        print("|---|" + "---|" * len(TIERS))
        for g in groups:
            rs = [r for r in ours if r["group"] == g and r.get(key) is not None]
            if not rs:
                continue
            cells = [mean_ci([r for r in rs if r["tier"] == t], key) for t in TIERS]
            print(f"| ours {g} | " + " | ".join(cells) + " |")
        for s in srcs:
            rs = [r for r in hg.get(s, []) if r.get(key) is not None]
            if not rs:
                continue
            cells = [band_str([r for r in rs if r["tier"] == t], key) for t in TIERS]
            print(f"| {s} | " + " | ".join(cells) + " |")

    print("\n## Flam gaps (1 to 35 ms), pooled\n")
    print(
        "| group | flams | notes | per 100 notes | gap p10 / p50 / p90 ms | share at 1-5 / 5-10 /"
        " 10-20 / 20-35 ms | on one beat |"
    )
    print("|---|---|---|---|---|---|---|")
    for label, rs in [(f"ours {g}", [r for r in ours if r["group"] == g]) for g in groups] + [
        (s, hg.get(s, [])) for s in srcs
    ]:
        if rs:
            print(f"| {label} | {flam_hist(rs)} |")

    print("\n## Share of our maps inside the human band, per source (all tiers)\n")
    band_keys = [k for k in keys if core.KEYS[k].direction in ("band",)] + ["flam_rate"]
    print("| our group | source | " + " | ".join(band_keys) + " |")
    print("|---|---|" + "---|" * len(band_keys))
    for g in groups:
        for s in ("sm", "bms:bms-7k", "ch"):
            cells = []
            for k in band_keys:
                vals = []
                for t in TIERS:
                    o = [r for r in ours if r["group"] == g and r["tier"] == t]
                    h = [r for r in hg.get(s, []) if r["tier"] == t]
                    b = core.band([r.get(k) for r in h])
                    vals += [b[0] <= r[k] <= b[1] for r in o if b and r.get(k) is not None]
                cells.append(fmt(float(np.mean(vals))) if vals else "–")
            print(f"| {g} | {s} | " + " | ".join(cells) + " |")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", type=Path, default=paths.shared_dir() / "cache/track_h/work_sm")
    ap.add_argument("--split", default="train")
    ap.add_argument("--rows", type=Path)
    args = ap.parse_args()
    ds = paths.datasets_dir()
    sm_items = {
        it["id"]: it
        for it in read_json_retry(ds / SOURCES["sm"] / "index.json")["items"]
        if not args.split or it["split"] == args.split
    }
    t0 = time.time()
    rows = ours_rows(args.work, sm_items, ds / SOURCES["sm"])
    for s, d in SOURCES.items():
        rows += human_rows(s, ds / d, args.split)
    if args.rows:
        args.rows.parent.mkdir(parents=True, exist_ok=True)
        args.rows.write_text(json.dumps(rows))
    songs = len({r["item"] for r in rows if r["who"] == "ours"})
    print(f"{len(rows)} charts ({songs} of our songs) in {time.time() - t0:.0f} s")
    print_tables(rows)


if __name__ == "__main__":
    main()
