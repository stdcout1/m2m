"""Track V (detect): vocal-timing views of split_bench results (docs/tracks/V/detect.md).

`debias`: rescore the vocal charts a split file's run kept (shared/cache/split/charts/<variant>/)
with every vocal chart shifted by minus the file's own pooled tight bias on the chosen tier (the
check of docs/tracks/SPLIT.md 6.10, splitmetrics.corrupt_shift), so a variant's calibration
offset and its scatter can be judged apart. Writes `<file>.debiased.json` beside the input, in
the split file's shape (vocals only), which split_bench's ci, compare and rank read.

`same`: the charts of every instrument but vocals, and the whole-song charts, of two variants
on the same items: equal note for note (time basis sample, lane, type, hold end)? Event ids
are not compared (split-only ids continue one numbering in time order, so vocal events renumber
the others).

Usage:
  vocal_bench.py debias A.split.json ... --dataset D [--tier expert]
  vocal_bench.py same A.split.json B.split.json
"""

from __future__ import annotations

import argparse
import gzip
import json
import sys
from pathlib import Path

from m2m import metrics, split
from m2m import splitmetrics as sm
from m2m.jsonio import read_json, write_json
from m2m.paths import shared_dir

CHARTS = shared_dir() / "cache" / "split" / "charts"
VOCALS = "vocals"


def kept(variant: str, item_id: str) -> dict:
    with gzip.open(CHARTS / variant / f"{item_id.replace('/', '__')}.json.gz", "rt") as fh:
        return json.load(fh)


def cmd_debias(a) -> int:
    dataset = Path(a.dataset)
    index = {i["id"]: i for i in read_json(dataset / "index.json")["items"]}
    for path in a.files:
        doc = read_json(path)
        bias = doc["summary"][VOCALS][a.tier]["timing_bias_ms_tight"]
        songs = {}
        for item_id in doc["songs"]:
            truth = read_json(dataset / index[item_id]["truth"])
            sr = truth["audio"]["sample_rate"]
            tev = truth["events"]
            own = sm.truth_onsets(tev, VOCALS, sr)
            parts = tuple(doc["parts"])
            others = sm.truth_onsets(tev, set(parts) - {VOCALS}, sr)
            pitched = sm.truth_onsets(tev, {p for p in parts if p != "drums"}, sr)
            charts = sm.song_charts(kept(doc["variant"], item_id)).get(VOCALS, [])
            row = {
                "present": len(own) >= sm.PRESENT_MIN_ONSETS,
                "charted": bool(charts),
                "n_truth": len(own),
                "tiers": {},
            }
            for c in charts:
                row["tiers"][c.tier] = sm.score_chart(
                    sm.corrupt_shift(c, -bias, sr), own, others, sr, pitched
                )
            songs[item_id] = {VOCALS: row}
        by: dict[str, list] = {}
        for s in songs.values():
            for tier, r in s[VOCALS]["tiers"].items():
                by.setdefault(tier, []).append(r)
        out = {
            **{
                k: doc[k]
                for k in ("profile", "dataset", "items_sha256", "git_sha", "cost", "oracle")
            },
            "variant": f"{doc['variant']}+debiased",
            "parts": [VOCALS],
            "debiased": {"from": str(path), "tier": a.tier, "shift_ms": -bias},
            "presence": sm.presence(list(songs.values())),
            "summary": {VOCALS: {t: sm.pooled(rows) for t, rows in by.items()}},
            "songs": songs,
        }
        dst = Path(path).with_name(Path(path).name.replace(".split.json", ".debiased.split.json"))
        write_json(dst, out)
        p = out["summary"][VOCALS][a.tier]
        print(
            f"{dst}: shift {-bias:+.2f} ms; F1t 5/10/20/50 "
            + " ".join(f"{p[f'f1_tight_{t}ms']:.3f}" for t in metrics.TOLERANCES_MS)
            + f"; p95t {p['timing_p95_ms_tight']:.1f}"
        )
    return 0


def _notes(doc: dict, chart: dict) -> list[tuple]:
    by_id = {e["id"]: e for e in doc["events"]}
    times = metrics.note_samples(chart, by_id, doc["tempo_map"]) if chart["notes"] else []
    rows = []
    for t, n in zip(times, chart["notes"], strict=True):
        rows.append(
            (
                round(float(t), 3),
                n.get("lane"),
                n["type"],
                json.dumps(n.get("end_beat")),
                by_id[n["event"]].get("pitch_midi"),
                by_id[n["event"]]["stem"],
            )
        )
    return sorted(rows, key=lambda r: (r[0], str(r)))


def cmd_same(a) -> int:
    A, B = read_json(a.a), read_json(a.b)
    if A["items_sha256"] != B["items_sha256"]:
        print("items differ", file=sys.stderr)
        return 2
    bad = 0
    n_cmp = 0
    for item_id in sorted(set(A["songs"]) & set(B["songs"])):
        da, db = kept(A["variant"], item_id), kept(B["variant"], item_id)
        ca = {(split.chart_instrument(c), c["tier"]): c for c in da["charts"]}
        cb = {(split.chart_instrument(c), c["tier"]): c for c in db["charts"]}
        for key in sorted(set(ca) | set(cb), key=str):
            if key[0] == VOCALS:
                continue
            n_cmp += 1
            if key not in ca or key not in cb:
                print(f"{item_id} {key}: only in {'A' if key in ca else 'B'}")
                bad += 1
                continue
            na, nb = _notes(da, ca[key]), _notes(db, cb[key])
            if na != nb:
                diff = len(set(na) ^ set(nb))
                print(f"{item_id} {key}: {len(na)} vs {len(nb)} notes, {diff} differ")
                bad += 1
    print(f"{n_cmp} charts compared (vocals aside), {bad} differ")
    return 1 if bad else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="vocal_bench.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("debias")
    d.add_argument("files", nargs="+")
    d.add_argument("--dataset", required=True)
    d.add_argument("--tier", default="expert")
    d.set_defaults(func=cmd_debias)
    s = sub.add_parser("same")
    s.add_argument("a")
    s.add_argument("b")
    s.set_defaults(func=cmd_same)
    a = ap.parse_args(argv)
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main())
