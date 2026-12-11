"""Benchmark split charts (track SPLIT, docs/tracks/SPLIT.md).

`run`: `m2m bench` for one profile (its standard result file, Tier A gates included, under
shared/results/SPLIT/<variant>/; the file says track "P", a whole-pipeline profile, because
bench/result.schema.json has no track SPLIT), then each instrument's charts of every item against that
instrument's truth (m2m.splitmetrics), written beside the result as `<stem>.split.json`.
Needs --work (the bench's --keep-work directory, reused): the charts are read from it right
after the bench, so never run two profiles on one work directory at once. A case's
`truth.rings.json` (track E's crash rings, scripts/track_e/ring_truth.py) gives its truth's
cymbal events their lengths for the hold metrics (splitmetrics.with_ring_truth); the file lists
the items that had one under `ring_truth` (item: rings given).

`compare`: paired bootstrap over songs (resampled with replacement, the same draws for every
metric) of the difference between two split files on identical items, per instrument, on the
hardest tier (or --tier).

`table`: markdown tables of split files, per instrument and tier.

`pivot`: one markdown table per instrument, one row per split file, on one tier and on the
songs every file has (identical items for every row).

`rescore`: recompute a split file from the charts `run` kept under
shared/cache/split/charts/<variant>/ (after a metrics change).

`rank`: bench/BENCHMARK.md's decision rule per instrument, on split files with identical
items: the best variant on the first key (lower is better for timing keys, higher for the
rest) wins if its lead over every other exceeds the paired bootstrap 95% interval over songs;
the variants it does not clear go on to the next key with it; what is still tied after the
last key goes to cost, then licence, then the simpler variant (printed, not decided here).

`ci`: per instrument, one row per split file: pooled values (default F1 at 5, 10, 20 and 50
ms and timing p95) with percentile bootstrap 95% intervals over songs, on the songs every
file has.

A file pools, per instrument, the songs it charts that instrument in: a song where a part plays
but the file has no chart of it is a presence miss, not a recall miss. So two files can pool
different songs. `--charted-by-all` (compare, rank, ci) keeps, per instrument, only the songs
that every file charting the instrument charts.

`parity`: sets side by side (track B's genre parity): per instrument, one row per split file
on its own dataset, pooled values with percentile bootstrap 95% intervals over that file's own
songs; with `@DATASET`, also the whole-song chart's note precision at every tolerance (against
all truth onsets, and against the tight ones), from the charts `run` kept.

`gate`: the Tier A timing gate per instrument. bench/BENCHMARK.md gates a profile on the
p99 of its events' timing on clean cases; a split chart is judged at its notes' times, so
here each instrument's chart is gated on its own: p99 of |error - bias| of its notes matched
at 50 ms to tight truth (soft attacks dropped), on the non-soft items, against the same
12 ms.

Usage:
  split_bench.py run --profile P --dataset D --work W [--oracle tempo,stems] [--variant V]
  split_bench.py compare A.split.json B.split.json [--tier expert] [--boot 1000]
  split_bench.py table A.split.json [B.split.json ...] [--tier expert]
  split_bench.py pivot A.split.json B.split.json ... [--tier expert] [--names a,b,...]
  split_bench.py gate A.split.json ... --dataset D [--tier expert] [--names a,b,...]
  split_bench.py rank A.split.json B.split.json ... [--keys timing_p95_ms,f1_10ms] [--names ...]
  split_bench.py ci A.split.json B.split.json ... [--keys f1_5ms,...] [--tier expert]
  split_bench.py parity NAME=A.split.json[@DATASET] ... [--keys ...] [--tier expert]
  (compare, rank and ci take --charted-by-all)
"""

from __future__ import annotations

import argparse
import gzip
import json
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np

from m2m import bench, split
from m2m import splitmetrics as sm
from m2m.jsonio import read_json, sha256_file, utc_now, write_json
from m2m.paths import results_dir, shared_dir
from m2m.pipeline import git_sha

CHARTS = shared_dir() / "cache" / "split" / "charts"
KEYS = (
    "precision_5ms",
    "precision_10ms",
    "precision_20ms",
    "precision_50ms",
    "recall_5ms",
    "recall_10ms",
    "recall_20ms",
    "recall_50ms",
    "f1_5ms",
    "f1_10ms",
    "f1_20ms",
    "f1_50ms",
    "f1_tight_5ms",
    "f1_tight_10ms",
    "f1_tight_20ms",
    "f1_tight_50ms",
    "timing_bias_ms",
    "timing_p50_ms",
    "timing_p95_ms",
    "timing_p99_ms",
    "timing_bias_ms_tight",
    "timing_p95_ms_tight",
    "timing_p99_ms_tight",
    "precision_pitched_10ms",
    "precision_pitched_50ms",
    "bleed_rate",
    "lane_contour_agreement",
    "lane_reversal_rate",
    "lane_repeat_agreement",
    "drum_lane_accuracy",
    "hold_precision",
)


def cmd_run(a) -> int:
    dataset = Path(a.dataset)
    oracle = tuple(s for s in (a.oracle or "").split(",") if s)
    cases = tuple(a.cases.split(",")) if a.cases else None
    staging = Path(tempfile.mkdtemp(prefix="split-results-", dir=CHARTS.parent))
    staged, result = bench.run_bench(
        a.profile,
        dataset=dataset,
        variants=tuple(a.variants.split(",")) if a.variants else None,
        cases=cases,
        track="P",  # the result schema's tracks are T S E R C P; the file goes under SPLIT/
        variant=a.variant,
        oracle=oracle,
        out_root=staging,
        keep_work=Path(a.work),
        reuse_work=True,
        notes="; ".join(x for x in (f"track {a.results_track}", a.notes) if x),
    )
    result_path = results_dir() / a.results_track / result["variant"] / staged.name
    result_path.parent.mkdir(parents=True, exist_ok=True)
    for f in (staged, staged.with_name(staged.stem + ".items.json")):
        shutil.move(f, result_path.parent / f.name)
    shutil.rmtree(staging)
    index = read_json(dataset / "index.json")
    items = [i for i in index["items"] if not cases or i["case"] in cases]
    if a.variants:
        items = [i for i in items if i["variant"] in a.variants.split(",")]
    songs, parts_all = {}, set()
    for item in items:
        truth = read_json(dataset / item["truth"])
        parts_all |= {e["stem"] for e in truth["events"]}
    parts = tuple(p for p in split.INSTRUMENTS if p in parts_all)
    rings: dict[str, int] = {}
    for item in items:
        truth = ring_truth(dataset, item, rings)
        song_id = sha256_file(dataset / item["file"])[:16]
        doc = read_json(Path(a.work) / song_id / "chart.json")
        # The work directory holds the last chart written for the song: refuse a chart that
        # another run (another profile, or another checkout) wrote there in the meantime.
        made = doc["provenance"]["pipeline"]
        if made["profile"] != a.profile or made["git_sha"] != result["git_sha"]:
            raise RuntimeError(
                f"{item['id']}: {Path(a.work) / song_id / 'chart.json'} was written by "
                f"{made['profile']} at {made['git_sha']}, not by this run ({a.profile} at "
                f"{result['git_sha']}): another run shares the work directory"
            )
        # An MP3 variant decodes to other samples than the truth's lossless original, at the
        # same rate and, after stage 0's delay compensation, the same length.
        ca, ta = doc["audio"], truth["audio"]
        if ca["pcm_sha256"] != ta["pcm_sha256"] and (
            ca["sample_rate"] != ta["sample_rate"]
            or abs(ca["num_samples"] - ta["num_samples"]) > ta["sample_rate"] // 20
        ):
            raise RuntimeError(f"{item['id']}: chart and truth audio differ")
        songs[item["id"]] = sm.score_song(doc, truth, parts, case_spec(dataset, item))
        keep = (
            CHARTS
            / (result.get("variant") or a.profile)
            / f"{item['id'].replace('/', '__')}.json.gz"
        )
        keep.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(keep, "wt") as fh:  # for rescoring with later metrics
            json.dump(doc, fh)
    out = {
        "result": str(result_path),
        "profile": a.profile,
        "variant": result.get("variant"),
        "dataset": index.get("dataset"),
        "items_sha256": result["dataset"]["items_sha256"],
        "git_sha": result["git_sha"],
        "cost": result["cost"],
        "gates_passed": result.get("gates_passed"),
        "oracle": list(oracle),
        "parts": list(parts),
        "ring_truth": rings,
        "presence": sm.presence(list(songs.values())),
        "summary": summary(songs),
        "songs": songs,
    }
    path = result_path.with_name(result_path.name.replace(".json", ".split.json"))
    write_json(path, out)
    print(f"split metrics: {path}")
    print(render([out], None))
    return 0


def summary(songs: dict) -> dict:
    by: dict[str, dict[str, list]] = {}
    for song in songs.values():
        for inst, row in song.items():
            for tier, r in row["tiers"].items():
                by.setdefault(inst, {}).setdefault(tier, []).append(r)
    return {inst: {t: sm.pooled(rows) for t, rows in tiers.items()} for inst, tiers in by.items()}


def _rows(doc: dict, inst: str, tier: str, cases: list[str]) -> list[dict]:
    out = []
    for c in cases:
        row = doc["songs"].get(c, {}).get(inst)
        if row and tier in row["tiers"]:
            out.append(row["tiers"][tier])
    return out


def _charted_by_all(docs: list[dict], inst: str, tier: str, cases: list[str]) -> list[str]:
    """`--charted-by-all`: the cases where every file that charts `inst` anywhere charts it
    at `tier`. By default a song that a file does not chart is skipped for that file alone
    (presence counts it), so two files can pool different songs for one instrument."""
    have = [d for d in docs if any(_rows(d, inst, tier, [c]) for c in cases)]
    return [c for c in cases if all(_rows(d, inst, tier, [c]) for d in have)]


def _draws(seed: int, boot: int, n: int) -> list[np.ndarray]:
    rng = np.random.default_rng(seed)
    return [rng.integers(0, n, size=n) for _ in range(boot)]


def _fix_counts(r: dict) -> dict:
    """JSON turns tolerance keys into strings; splitmetrics wants ints."""
    for key in ("counts", "counts_tight", "counts_pitched"):
        if key in r:
            r[key] = {int(k): v for k, v in r[key].items()}
    return r


def load(path: str) -> dict:
    doc = read_json(path)
    for song in doc["songs"].values():
        for row in song.values():
            for r in row["tiers"].values():
                _fix_counts(r)
    return doc


def cmd_compare(a) -> int:
    A, B = load(a.a), load(a.b)
    if A["items_sha256"] != B["items_sha256"]:
        print("items differ: not comparable", file=sys.stderr)
        return 2
    cases = sorted(set(A["songs"]) & set(B["songs"]))
    rng = np.random.default_rng(a.seed)
    draws = [rng.integers(0, len(cases), size=len(cases)) for _ in range(a.boot)]
    insts = [i for i in (*A["parts"], split.LEAD) if i in A["summary"] or i in B["summary"]]
    keys = a.keys.split(",") if a.keys else KEYS
    print(f"A = {A['variant']}  B = {B['variant']}  ({len(cases)} songs, tier {a.tier})")
    for inst in insts:
        tier = a.tier
        ic, dr = cases, draws
        if a.charted_by_all:
            ic = _charted_by_all([A, B], inst, tier, cases)
            dr = _draws(a.seed, a.boot, len(ic))
        ra = {c: _rows(A, inst, tier, [c]) for c in ic}
        rb = {c: _rows(B, inst, tier, [c]) for c in ic}
        if not any(ra.values()) or not any(rb.values()):
            continue
        pa = sm.pooled([r for c in ic for r in ra[c]])
        pb = sm.pooled([r for c in ic for r in rb[c]])
        print(f"== {inst}" + (f" ({len(ic)} songs charted by both)" if a.charted_by_all else ""))
        boot: dict[str, list[float]] = {k: [] for k in keys}
        for pick in dr:
            xa = sm.pooled([r for k in pick for r in ra[ic[k]]])
            xb = sm.pooled([r for k in pick for r in rb[ic[k]]])
            for k in keys:
                if xa.get(k) is not None and xb.get(k) is not None:
                    boot[k].append(xa[k] - xb[k])
        for k in keys:
            if pa.get(k) is None or pb.get(k) is None:
                continue
            d = boot[k]
            ci = (
                f"[{np.percentile(d, 2.5):+.4f}, {np.percentile(d, 97.5):+.4f}]"
                if len(d) >= a.boot // 2
                else "n/a"
            )
            print(f"   {k:<26} A {pa[k]:9.4f}  B {pb[k]:9.4f}  A-B {pa[k] - pb[k]:+.4f}  95% {ci}")
    return 0


def render(docs: list[dict], tier: str | None) -> str:
    lines = []
    for doc in docs:
        lines.append(f"### {doc['variant']} ({doc['dataset']})")
        p = doc["presence"]
        lines.append(
            f"presence: precision {p['presence_precision']}, recall {p['presence_recall']}"
        )
        lines.append(
            "| instrument | tier | notes | P5 | P10 | P20 | P50 | R50 | F1t5 | F1t10 | F1t20 | "
            "F1t50 | bias | p95 | p95 tight | bleed | contour | reversal | kit lanes | holds ok |"
        )
        lines.append("|" + "---|" * 20)
        for inst, tiers in doc["summary"].items():
            for t, r in tiers.items():
                if tier and t != tier:
                    continue

                def f(k, fmt="{:.3f}", r=r):
                    v = r.get(k)
                    return "-" if v is None else fmt.format(v)

                lines.append(
                    f"| {inst} | {t} | {r['n_chart']} | {f('precision_5ms')} | "
                    f"{f('precision_10ms')} | {f('precision_20ms')} | {f('precision_50ms')} | "
                    f"{f('recall_50ms')} | {f('f1_tight_5ms')} | {f('f1_tight_10ms')} | "
                    f"{f('f1_tight_20ms')} | {f('f1_tight_50ms')} | {f('timing_bias_ms', '{:+.2f}')} | "
                    f"{f('timing_p95_ms', '{:.2f}')} | {f('timing_p95_ms_tight', '{:.2f}')} | "
                    f"{f('bleed_rate')} | {f('lane_contour_agreement')} | "
                    f"{f('lane_reversal_rate')} | {f('drum_lane_accuracy')} | {f('hold_precision')} |"
                )
        lines.append("")
    return "\n".join(lines)


def cmd_table(a) -> int:
    print(render([load(p) for p in a.files], a.tier))
    return 0


PIVOT = (
    ("F1 5", "f1_5ms", "{:.3f}"),
    ("F1 10", "f1_10ms", "{:.3f}"),
    ("F1 20", "f1_20ms", "{:.3f}"),
    ("F1 50", "f1_50ms", "{:.3f}"),
    ("F1t 5", "f1_tight_5ms", "{:.3f}"),
    ("F1t 10", "f1_tight_10ms", "{:.3f}"),
    ("P 10", "precision_10ms", "{:.3f}"),
    ("P 50", "precision_50ms", "{:.3f}"),
    ("R 50", "recall_50ms", "{:.3f}"),
    ("bias ms", "timing_bias_ms", "{:+.1f}"),
    ("p95 ms", "timing_p95_ms", "{:.1f}"),
    ("p95t ms", "timing_p95_ms_tight", "{:.1f}"),
    ("bleed", "bleed_rate", "{:.3f}"),
    ("contour", "lane_contour_agreement", "{:.2f}"),
    ("reversal", "lane_reversal_rate", "{:.2f}"),
    ("kit", "drum_lane_accuracy", "{:.2f}"),
    ("holds ok", "hold_precision", "{:.2f}"),
)
# --holds: track C's hold metrics per instrument (splitmetrics.hold_scores).
PIVOT_HOLDS = (
    ("holds", "n_holds", "{:d}"),
    ("sustains", "n_sustains", "{:d}"),
    ("HP 10", "hold_precision_10ms", "{:.3f}"),
    ("HP 50", "hold_precision_50ms", "{:.3f}"),
    ("HR 10", "hold_recall_10ms", "{:.3f}"),
    ("HR 50", "hold_recall_50ms", "{:.3f}"),
    ("coverage", "sustain_coverage", "{:.3f}"),
    ("spill", "hold_spill", "{:.3f}"),
    ("overlap", "hold_overlap", "{:.3f}"),
    ("held time", "hold_time_share", "{:.3f}"),
)


def ring_truth(dataset: Path, item: dict, rings: dict[str, int]) -> dict:
    """The item's truth with track E's crash rings beside it (splitmetrics.with_ring_truth),
    counting the rings given per item in `rings`."""
    truth, n = sm.with_ring_truth(
        read_json(dataset / item["truth"]), (dataset / item["truth"]).parent
    )
    if n:
        rings[item["id"]] = n
    return truth


def case_spec(dataset: Path, item: dict) -> dict | None:
    """The synthetic case's spec (track S's 808 set derives its 808s' lengths from it)."""
    case_json = (dataset / item["truth"]).parent / "case.json"
    return read_json(case_json).get("spec") if case_json.exists() else None


def cmd_pivot(a) -> int:
    docs = [load(p) for p in a.files]
    columns = PIVOT_HOLDS if a.holds else PIVOT
    names = a.names.split(",") if a.names else [d["variant"] for d in docs]
    cases = sorted(set.intersection(*(set(d["songs"]) for d in docs)))
    insts = [i for i in (*split.INSTRUMENTS, split.LEAD) if any(i in d["summary"] for d in docs)]
    print(f"{len(cases)} songs common to all files; tier {a.tier}\n")
    for inst in insts:
        rows = []
        for name, d in zip(names, docs, strict=True):
            rs = _rows(d, inst, a.tier, cases)
            if not rs:
                continue
            r = sm.pooled(rs)
            cells = ["-" if r.get(k) is None else f.format(r[k]) for _h, k, f in columns]
            rows.append(f"| {name} | {r['n_chart']} | " + " | ".join(cells) + " |")
        if not rows:
            continue
        print(f"**{inst}**\n")
        print("| variant | notes | " + " | ".join(h for h, _k, _f in columns) + " |")
        print("|---|---|" + "---|" * len(columns))
        print("\n".join(rows) + "\n")
    return 0


def cmd_rescore(a) -> int:
    """Recompute a split file's metrics from the charts `run` kept (current metrics code)."""
    doc = read_json(a.split_file)
    dataset = Path(a.dataset)
    index = {i["id"]: i for i in read_json(dataset / "index.json")["items"]}
    songs, rings = {}, {}
    for item_id in doc["songs"]:
        item = index[item_id]
        truth = ring_truth(dataset, item, rings)
        keep = CHARTS / doc["variant"] / f"{item_id.replace('/', '__')}.json.gz"
        with gzip.open(keep, "rt") as fh:
            chart = json.load(fh)
        songs[item_id] = sm.score_song(chart, truth, tuple(doc["parts"]), case_spec(dataset, item))
    doc.update(
        songs=songs,
        ring_truth=rings,
        presence=sm.presence(list(songs.values())),
        summary=summary(songs),
        rescored={"git_sha": git_sha(), "utc": utc_now()},
    )
    write_json(a.split_file, doc)
    print(f"rescored {a.split_file}")
    return 0


LOWER_IS_BETTER = ("timing_", "bleed_rate", "lane_reversal_rate")
CHARTED_HELP = (
    "per instrument, only the songs that every file charting it charts (identical items per "
    "instrument); default: each file pools the songs it charts"
)


def cmd_rank(a) -> int:
    """BENCHMARK.md's decision rule per instrument (module docstring, `rank`)."""
    docs = [load(p) for p in a.files]
    names = a.names.split(",") if a.names else [d["variant"] for d in docs]
    if len({d["items_sha256"] for d in docs}) > 1:
        print("items differ: not comparable", file=sys.stderr)
        return 2
    cases = sorted(set.intersection(*(set(d["songs"]) for d in docs)))
    rng = np.random.default_rng(a.seed)
    draws = [rng.integers(0, len(cases), size=len(cases)) for _ in range(a.boot)]
    keys = a.keys.split(",")
    insts = [i for i in (*split.INSTRUMENTS, split.LEAD) if any(i in d["summary"] for d in docs)]
    print(f"{len(cases)} songs, tier {a.tier}, keys {', '.join(keys)}, {a.boot} draws\n")
    for inst in insts:
        ic, dr = cases, draws
        if a.charted_by_all:
            ic = _charted_by_all(docs, inst, a.tier, cases)
            dr = _draws(a.seed, a.boot, len(ic))
        rows = {
            n: {c: _rows(d, inst, a.tier, [c]) for c in ic}
            for n, d in zip(names, docs, strict=True)
        }
        cand = [n for n in names if any(rows[n].values())]
        if not cand:
            continue
        point = {n: sm.pooled([r for c in ic for r in rows[n][c]]) for n in cand}
        boot = {
            n: [sm.pooled([r for k in pick for r in rows[n][ic[k]]]) for pick in dr] for n in cand
        }
        print(f"== {inst}" + (f" ({len(ic)} songs charted by all)" if a.charted_by_all else ""))
        for key in keys:
            have = [n for n in cand if point[n].get(key) is not None]
            if not have:
                continue
            low = key.startswith(LOWER_IS_BETTER)
            best = (min if low else max)(have, key=lambda n: point[n][key])
            tied = []
            for n in have:
                if n == best:
                    continue
                d = [
                    x[key] - y[key]
                    for x, y in zip(boot[best], boot[n], strict=True)
                    if x.get(key) is not None and y.get(key) is not None
                ]
                lo, hi = np.percentile(d, 2.5), np.percentile(d, 97.5)
                clear = hi < 0 if low else lo > 0
                print(
                    f"   {key:<24} {best} {point[best][key]:.4f} vs {n} {point[n][key]:.4f}: "
                    f"{point[best][key] - point[n][key]:+.4f} [{lo:+.4f}, {hi:+.4f}]"
                    + ("" if clear else "  tied")
                )
                if not clear:
                    tied.append(n)
            if not tied:
                print(f"   -> {best} wins on {key}")
                break
            cand = [best, *tied]
        else:
            print(
                f"   -> tied after {', '.join(keys)}: {', '.join(cand)} (then cost, licence, simpler)"
            )
    return 0


def cmd_ci(a) -> int:
    """Per instrument, each split file's pooled values with 95% bootstrap intervals (`ci`)."""
    docs = [load(p) for p in a.files]
    names = a.names.split(",") if a.names else [d["variant"] for d in docs]
    cases = sorted(set.intersection(*(set(d["songs"]) for d in docs)))
    rng = np.random.default_rng(a.seed)
    draws = [rng.integers(0, len(cases), size=len(cases)) for _ in range(a.boot)]
    keys = a.keys.split(",")
    insts = [i for i in (*split.INSTRUMENTS, split.LEAD) if any(i in d["summary"] for d in docs)]
    print(
        f"{len(cases)} songs common to all files; tier {a.tier}; pooled over songs, 95% "
        f"percentile intervals from {a.boot} bootstrap draws of songs\n"
    )
    for inst in insts:
        lines = []
        ic, dr = cases, draws
        if a.charted_by_all:
            ic = _charted_by_all(docs, inst, a.tier, cases)
            dr = _draws(a.seed, a.boot, len(ic))
        for name, d in zip(names, docs, strict=True):
            per = {c: _rows(d, inst, a.tier, [c]) for c in ic}
            if not any(per.values()):
                continue
            point = sm.pooled([r for c in ic for r in per[c]])
            boots = [sm.pooled([r for k in pick for r in per[ic[k]]]) for pick in dr]
            cells = []
            for key in keys:
                v = point.get(key)
                fmt = "{:.1f}" if key.startswith("timing_") else "{:.3f}"
                if v is None:
                    cells.append("-")
                    continue
                b = [x[key] for x in boots if x.get(key) is not None]
                cell = fmt.format(v)
                if len(b) >= a.boot // 2:
                    lo, hi = np.percentile(b, 2.5), np.percentile(b, 97.5)
                    cell += f" [{fmt.format(lo)}, {fmt.format(hi)}]"
                cells.append(cell)
            songs = sum(1 for c in ic if per[c])
            lines.append(
                f"| {name} | {songs} | {point['n_truth']} | {point['n_chart']} | "
                + " | ".join(cells)
                + " |"
            )
        if not lines:
            continue
        print(f"**{inst}**\n")
        print("| variant | songs | truth | notes | " + " | ".join(keys) + " |")
        print("|---|---|---|---|" + "---|" * len(keys))
        print("\n".join(lines) + "\n")
    return 0


def _whole_song_rows(doc: dict, dataset: Path, tier: str) -> dict[str, dict]:
    """Per song: the whole-song chart's notes matched to every truth onset (chartmetrics'
    note precision), from the charts `run` kept."""
    from m2m import chartmetrics

    index = {i["id"]: i for i in read_json(dataset / "index.json")["items"]}
    out = {}
    for item_id in doc["songs"]:
        keep = CHARTS / doc["variant"] / f"{item_id.replace('/', '__')}.json.gz"
        if not keep.exists() or item_id not in index:
            continue
        with gzip.open(keep, "rt") as fh:
            chart = json.load(fh)
        truth = read_json(dataset / index[item_id]["truth"])
        c = next((c for c in chart["charts"] if c["id"] == tier), None)
        if c is None:
            continue
        by_id = {e["id"]: e for e in chart["events"]}
        notes = chartmetrics.note_times(c, by_id, chart["tempo_map"])
        onsets = np.array([e["sample"] for e in truth["events"]], dtype=np.float64)
        tight = np.array(
            [e["sample"] for e in truth["events"] if e.get("source") not in sm.LOOSE_SOURCES],
            dtype=np.float64,
        )
        r = chartmetrics.onset_match(notes, onsets, chart["audio"]["sample_rate"])
        out[item_id] = {"all": r, "n_truth": len(onsets), "n_tight": len(tight)}
        if len(tight):
            out[item_id]["tight"] = chartmetrics.onset_match(
                notes, tight, chart["audio"]["sample_rate"]
            )
    return out


def _whole_pooled(rows: list[dict]) -> dict:
    n = sum(r["n"] for r in rows)
    return {
        f"P{t}": (sum(r["matched"][t] for r in rows) / n if n else None) for t in sm.TOLERANCES_MS
    }


def cmd_parity(a) -> int:
    """Per instrument, one row per (name, split file, dataset): pooled values with 95%
    percentile bootstrap intervals over that file's own songs (`parity`). Files on different
    datasets are compared side by side, not paired: the interval is each row's own."""
    entries = []
    for spec in a.files:
        name, rest = spec.split("=", 1)
        path, dataset = rest.split("@", 1) if "@" in rest else (rest, None)
        entries.append((name, load(path), Path(dataset) if dataset else None))
    keys = a.keys.split(",")
    rng = np.random.default_rng(a.seed)

    def cell(point, boots, key):
        v = point.get(key)
        rkey = key.replace("f1_", "recall_").replace("precision_", "recall_")
        if v is None or ("tight" in key and point.get(rkey, 0) is None):
            return "-"  # no truth of that kind (a tight key on a loose set: 0 would mislead)
        fmt = "{:.1f}" if key.startswith("timing_") else "{:.3f}"
        b = [x[key] for x in boots if x.get(key) is not None]
        out = fmt.format(v)
        if len(b) >= a.boot // 2:
            out += f" [{fmt.format(np.percentile(b, 2.5))}, {fmt.format(np.percentile(b, 97.5))}]"
        return out

    print(
        f"Tier {a.tier}; pooled over each set's songs; 95% percentile intervals from {a.boot} "
        "bootstrap draws of that set's songs.\n"
    )
    insts = [
        i for i in (*split.INSTRUMENTS, split.LEAD) if any(i in d["summary"] for _, d, _ in entries)
    ]
    for inst in insts:
        lines = []
        for name, d, _ in entries:
            cases = sorted(d["songs"])
            per = {c: _rows(d, inst, a.tier, [c]) for c in cases}
            have = [c for c in cases if per[c]]
            if not have:
                continue
            point = sm.pooled([r for c in have for r in per[c]])
            boots = [
                sm.pooled([r for k in rng.integers(0, len(have), len(have)) for r in per[have[k]]])
                for _ in range(a.boot)
            ]
            lines.append(
                f"| {name} | {len(have)} | {point['n_truth']} | {point['n_chart']} | "
                + " | ".join(cell(point, boots, k) for k in keys)
                + " |"
            )
        if lines:
            print(f"**{inst}**\n")
            print("| set | songs | truth | notes | " + " | ".join(keys) + " |")
            print("|---|---|---|---|" + "---|" * len(keys))
            print("\n".join(lines) + "\n")
    whole = [(n, d, ds) for n, d, ds in entries if ds is not None]
    if whole:
        print(
            f"**whole-song chart ({a.tier})**: note precision against every truth onset "
            "(and against the tight ones, where at least half the truth is tight)\n"
        )
        wk = [f"P{t}" for t in sm.TOLERANCES_MS]
        print(
            "| set | songs | notes | "
            + " | ".join(wk)
            + " | "
            + " | ".join(f"tight {k}" for k in wk)
            + " |"
        )
        print("|---|---|---|" + "---|" * (2 * len(wk)))
        for name, d, ds in whole:
            rows = _whole_song_rows(d, ds, a.tier)
            if not rows:
                continue
            ids = sorted(rows)
            cells = []
            tight_share = sum(rows[i]["n_tight"] for i in ids) / max(
                1, sum(rows[i]["n_truth"] for i in ids)
            )
            for which in ("all", "tight"):
                have = [i for i in ids if which in rows[i]]
                if not have or (which == "tight" and tight_share < 0.5):  # mostly loose truth
                    cells += ["-"] * len(wk)
                    continue
                pt = _whole_pooled([rows[i][which] for i in have])
                bs = [
                    _whole_pooled(
                        [rows[have[k]][which] for k in rng.integers(0, len(have), len(have))]
                    )
                    for _ in range(a.boot)
                ]
                cells += [cell(pt, bs, k) for k in wk]
            n = sum(rows[i]["all"]["n"] for i in ids)
            print(f"| {name} | {len(ids)} | {n} | " + " | ".join(cells) + " |")
        print()
    return 0


def cmd_gate(a) -> int:
    """Per-instrument Tier A timing gate (module docstring, `gate`)."""
    docs = [load(p) for p in a.files]
    names = a.names.split(",") if a.names else [d["variant"] for d in docs]
    index = {i["id"]: i for i in read_json(Path(a.dataset) / "index.json")["items"]}
    limit = bench.GATES["timing_p99_ms"]
    insts = [i for i in (*split.INSTRUMENTS, split.LEAD) if any(i in d["summary"] for d in docs)]
    tiers = a.tier.split(",")
    print(f"gate: p99 < {limit} ms on tight truth, non-soft items; tiers {', '.join(tiers)}\n")
    head = " | ".join(f"{i} p99 ms" for i in insts)
    print(f"| variant | tier | {head} | passed |")
    print("|---|---|" + "---|" * (len(insts) + 1))
    for name, d in zip(names, docs, strict=True):
        cases = sorted(c for c in d["songs"] if not index[c].get("soft", False))
        for tier in tiers:
            cells, ok = [], True
            for inst in insts:
                rs = _rows(d, inst, tier, cases)
                p99 = sm.pooled(rs)["timing_p99_ms_tight"] if rs else None
                if p99 is None:
                    cells.append("-")
                    continue
                ok &= p99 < limit
                cells.append(f"{p99:.2f}" + ("" if p99 < limit else " (fail)"))
            print(f"| {name} | {tier} | " + " | ".join(cells) + f" | {'yes' if ok else 'no'} |")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--profile", required=True)
    r.add_argument("--dataset", required=True)
    r.add_argument("--work", required=True)
    r.add_argument("--oracle", default="")
    r.add_argument("--variant")
    r.add_argument("--cases")
    r.add_argument("--variants", help="dataset variants (e.g. flac); default all")
    r.add_argument("--notes")
    r.add_argument(
        "--results-track", default="SPLIT", help="folder under shared/results (track B: B)"
    )
    pa = sub.add_parser("parity", help="sets side by side, each bootstrapped over its songs")
    pa.add_argument(
        "files", nargs="+", help="NAME=FILE.split.json[@DATASET] (DATASET: whole-song rows)"
    )
    pa.add_argument("--tier", default="expert")
    pa.add_argument("--boot", type=int, default=1000)
    pa.add_argument("--seed", type=int, default=0)
    pa.add_argument("--keys", default="f1_5ms,f1_10ms,f1_20ms,f1_50ms,f1_tight_5ms,f1_tight_10ms")
    c = sub.add_parser("compare")
    c.add_argument("a")
    c.add_argument("b")
    c.add_argument("--tier", default="expert")
    c.add_argument("--boot", type=int, default=1000)
    c.add_argument("--seed", type=int, default=0)
    c.add_argument("--keys", help="comma-separated metric keys (default: all)")
    c.add_argument("--charted-by-all", action="store_true", help=CHARTED_HELP)
    t = sub.add_parser("table")
    t.add_argument("files", nargs="+")
    t.add_argument("--tier")
    pv = sub.add_parser("pivot")
    pv.add_argument("files", nargs="+")
    pv.add_argument("--tier", default="expert")
    pv.add_argument("--holds", action="store_true", help="hold metrics instead of onsets")
    pv.add_argument("--names", help="comma-separated row names (default: variants)")
    rk = sub.add_parser("rank")
    rk.add_argument("files", nargs="+")
    rk.add_argument("--names", help="comma-separated row names (default: variants)")
    rk.add_argument("--keys", default="timing_p95_ms,f1_10ms")
    rk.add_argument("--tier", default="expert")
    rk.add_argument("--boot", type=int, default=1000)
    rk.add_argument("--seed", type=int, default=0)
    rk.add_argument("--charted-by-all", action="store_true", help=CHARTED_HELP)
    ci = sub.add_parser("ci")
    ci.add_argument("files", nargs="+")
    ci.add_argument("--names", help="comma-separated row names (default: variants)")
    ci.add_argument("--keys", default="f1_5ms,f1_10ms,f1_20ms,f1_50ms,timing_p95_ms")
    ci.add_argument("--tier", default="expert")
    ci.add_argument("--boot", type=int, default=1000)
    ci.add_argument("--seed", type=int, default=0)
    ci.add_argument("--charted-by-all", action="store_true", help=CHARTED_HELP)
    g = sub.add_parser("gate")
    g.add_argument("files", nargs="+")
    g.add_argument("--dataset", required=True)
    g.add_argument("--tier", default="expert", help="comma-separated tiers")
    g.add_argument("--names", help="comma-separated row names (default: variants)")
    rs = sub.add_parser("rescore")
    rs.add_argument("split_file")
    rs.add_argument("--dataset", required=True)
    a = ap.parse_args(argv)
    cmds = {
        "run": cmd_run,
        "compare": cmd_compare,
        "table": cmd_table,
        "pivot": cmd_pivot,
        "rescore": cmd_rescore,
        "gate": cmd_gate,
        "rank": cmd_rank,
        "ci": cmd_ci,
        "parity": cmd_parity,
    }
    return cmds[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
