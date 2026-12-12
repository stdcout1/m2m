"""Ring bench on track H's Clone Hero set (track E, version 6): m2m.ring's crash and ride names and
crash holds on the default's detected cymbal hits, against the charters' cymbal pads.

The charts name the pads; they time nothing (a charter's note is a placement on the chart's
grid, not an attack):
- truth: the Expert `ch-drums` chart of each item that follows Rock Band's colours
  (ch_convention.py, verdict `follows`): green cymbal a crash, blue cymbal a ride, yellow cymbal
  the hi-hat (open or closed is not charted), at the chart's times. Those times serve only to
  pair a detected hit with a pad (ring_bench.pair: per class, within 50 ms) and to count runs
  (other cymbal pads within 1 s).
- scored: `detected` only, WORK's lattice cymbal and hi-hat hits and kicks on WORK's drum stem
  of --stems (oracle: the true stems). Every time is the detector's, on the stem.
- crash holds: there is no truth ring. A truth ring needs the hit's attack on the true stem, and
  `snapcheck` found the snap below too coarse for crashes (version 6). So, as on RWC-P (no true
  ends), every charted crash counts as a crash hold and no end is scored.
- `snapcheck`: the snap (`Snapper`: the frame of the steepest rise of m2m.ring's band level for
  the class, a kick's in KICK_BAND, within SNAP_MS of a time), measured on a set with exact
  truth (B's renders): each true hit jittered uniformly within JITTER_MS, then snapped.
Scores, rows and the result file as ring_bench.py, so ring_paired.py reads them. The charts and
audio stay in shared/: nothing here prints a note.

    python scripts/track_e/ring_bench_ch.py snapcheck --dataset tier_b_rock --out F
    python scripts/track_e/ring_bench_ch.py run --work W --stems oracle|bs_roformer_sw \\
        --convention shared/cache/track_e/v6/ch_convention.json --settings JSON --out F [--dump F]
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "src"))

import ring_bench as rb  # noqa: E402

from m2m import ring  # noqa: E402
from m2m.jsonio import read_json, utc_now, write_json  # noqa: E402
from m2m.paths import shared_dir  # noqa: E402

SNAP_MS = 50.0
JITTER_MS = 30.0
KICK_BAND = (30.0, 150.0)
# Rock Band pro drums: lane -> (class, piece) of a cymbal note
PADS = {2: ("hihat", "hihat_closed"), 3: ("cymbal", "ride"), 4: ("cymbal", "crash1")}
TRUTH_CFG = {"crash": None, "plateau": None, "max_ms": None}


class Snapper:
    """The steepest rise of a class's band level within SNAP_MS of a time, on one signal."""

    def __init__(self, x: np.ndarray, sr: int, cfg: dict):
        bands = {**cfg["bands_hz"], "kick": KICK_BAND}
        self.lv = {c: ring.BandLevel(x, sr, tuple(b), cfg) for c, b in bands.items()}

    def __call__(self, s: int, cls: str) -> int:
        lv = self.lv[cls]
        f, w = round(s / lv.hop), lv.frames(SNAP_MS)
        lo, hi = max(1, f - w), min(len(lv.level) - 1, f + w)
        if hi <= lo:
            return int(s)
        rise = lv.level[lo : hi + 1] - lv.level[lo - 1 : hi]
        return int((lo + int(np.argmax(rise))) * lv.hop)


def expert_drums(human: dict) -> dict | None:
    for c in human["charts"]:
        if c["mode"] == "ch-drums" and c["difficulty"] == "Expert":
            return c
    return None


def chart_truth(chart: dict) -> tuple[list[tuple[int, str]], dict]:
    """The chart's cymbal pads as ring_bench truth: hits (sample, class) and per hit (None, None,
    piece), a crash first where two pads share a time (ring_bench.truth_records)."""
    found: dict = defaultdict(list)
    for n in chart["notes"]:
        attrs = n[6] or {}
        if attrs.get("cymbal") and not attrs.get("five_lane") and n[1] in PADS:
            c, p = PADS[n[1]]
            found[(int(n[0]), c)].append((p, None, None))
    hits = sorted(found)
    return hits, rb.truth_records(hits, found)


def cmd_snapcheck(a) -> None:
    shared = Path(a.shared)
    ds = shared / "datasets" / a.dataset
    cfg = ring.settings(TRUTH_CFG)
    rng = np.random.default_rng(20261212)
    err: dict[str, list[float]] = defaultdict(list)
    named = read_json(shared / "cache" / "track_e" / "v3" / "pieces" / f"{a.dataset}.json")
    for case in sorted(named):
        if a.cases and case not in a.cases:
            continue
        t = read_json(ds / case / "truth.chart.json")
        sr = t["audio"]["sample_rate"]
        x, _ = rb.mono(ds / case / "stems" / "drums.flac")
        snap = Snapper(x, sr, cfg)
        tp = rb.truth_pieces_raw(t, named[case])
        hits = [(s, "crash" if p in rb.CRASH else p, c) for s, c, p in tp if c != "pedal"]
        hits += [
            (e["sample"], "kick", "kick")
            for e in t["events"]
            if e["stem"] == "drums" and e["class"] == "kick"
        ]
        for s, name, c in hits:
            j = int(round(rng.uniform(-JITTER_MS, JITTER_MS) * sr / 1000.0))
            err[name].append((snap(s + j, c) - s) * 1000.0 / sr)
    out = {}
    for name, v in sorted(err.items()):
        e = np.array(v)
        out[name] = {
            "n": len(e),
            "median_ms": round(float(np.median(e)), 2),
            "mad_ms": round(float(np.median(np.abs(e - np.median(e)))), 2),
            **{f"within_{t}ms": round(float(np.mean(np.abs(e) <= t)), 4) for t in (2.5, 5, 10, 20)},
            "abs_p95_ms": round(float(np.percentile(np.abs(e), 95)), 2),
        }
    res = {
        "what": "snap check (ring_bench_ch.py snapcheck)",
        "created_utc": utc_now(),
        "git": rb.git_sha(),
        "dataset": a.dataset,
        "jitter_ms": JITTER_MS,
        "snap_ms": SNAP_MS,
        "by_piece": out,
    }
    write_json(Path(a.out), res)
    for name, r in out.items():
        print(name, r)


def cmd_run(a) -> None:
    shared = Path(a.shared)
    ds_dir = shared / "datasets" / a.dataset
    conv = read_json(Path(a.convention))["songs"]
    cfg = ring.settings(json.loads(a.settings))
    items = rb.work_items(Path(a.work), a.dataset)
    rows: dict[str, list[dict]] = defaultdict(list)
    per_case = {}
    minutes = 0.0
    for case in sorted(items):
        if a.cases and case not in a.cases:
            continue
        if conv.get(case, {}).get("verdict") != "follows":
            continue
        cdir = ds_dir / case
        human = read_json(cdir / "human.json")
        sr = human["sample_rate"]
        w = items[case]
        stem_path = w / "10_stems" / a.stems / "drums.flac"
        if not stem_path.exists():
            print(f"{case}: no drum stem of {a.stems} in {w}", flush=True)
            continue
        x, _ = rb.mono(stem_path)
        hits, truth = chart_truth(expert_drums(human))
        lattice_ev = read_json(w / "35_lattice" / "events.json")
        det = sorted(
            {
                (e["sample"], e["class"])
                for e in lattice_ev
                if e["stem"] == "drums" and e["class"] in rb.CLASSES
            }
        )
        det_kicks = sorted(
            {e["sample"] for e in lattice_ev if e["stem"] == "drums" and e["class"] == "kick"}
        )
        ests, kinds = {}, {}
        ests["detected"], kinds["detected"] = rb.rings_of(det, x, sr, cfg, None, None, det_kicks)
        est_all = {"detected": det}
        case_min = len(x) / sr / 60.0
        minutes += case_min
        cj = read_json(cdir / "case.json")
        per_case[case] = {
            "work": str(w.relative_to(shared)) if w.is_relative_to(shared) else str(w),
            "genre_group": cj["chorus"].get("genre_group"),
            "split": cj.get("split"),
            "n_chart_crashes": sum(1 for v in truth.values() if v[2] in rb.CRASH),
            "n_chart_rides": sum(1 for v in truth.values() if v[2] == "ride"),
            "minutes": round(case_min, 3),
        }
        tcy = np.array(sorted(k[0] for k in truth if k[1] == "cymbal"), dtype=float)
        for var, e in ests.items():
            kd = kinds[var]
            full = {
                k: (e[k][0], e[k][1], kd.get(k)) if k in e else (None, None, kd.get(k))
                for k in est_all[var]
            }
            r = rb.pair(truth, full, sr)
            for x in r:
                if x["class"] == "cymbal" and x.get("t_start") is not None:
                    x["t_run"] = int(np.sum(np.abs(tcy - x["t_start"]) <= rb.RUN_S * sr)) - 1
            rows[var] += [{**x, "case": case} for x in r]
            per_case[case][var] = rb.score(r)
            per_case[case][var]["crash"] = rb.crash_score(r, case_min, False)
        print(case, {v: per_case[case][v]["crash"]["crash_recall"] for v in ests}, flush=True)
    res = {
        "created_utc": utc_now(),
        "git": rb.git_sha(),
        "dataset": a.dataset,
        "ring_version": ring.VERSION,
        "settings": cfg,
        "truth_bound": None,
        "truth": "Expert ch-drums cymbal pads at the chart's times, for pairing only; no ends",
        "stems": a.stems,
        "end_bias_removed": None,
        "variants": {v: rb.summarize(r) for v, r in rows.items()},
        "crash": {v: rb.crash_score(r, minutes, False) for v, r in rows.items()},
        "cases": per_case,
    }
    write_json(Path(a.out), res)
    if a.dump:
        write_json(Path(a.dump), rows)
    for v, s in res["crash"].items():
        print("crash", v, {k: s[k] for k in s if k != "names"}, s["names"])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--shared", default=str(shared_dir()))
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("snapcheck")
    s.add_argument("--dataset", default="tier_b_rock")
    s.add_argument("--cases", nargs="*")
    s.add_argument("--out", required=True)
    r = sub.add_parser("run")
    r.add_argument("--dataset", default="tier_h_ch")
    r.add_argument("--work", required=True)
    r.add_argument("--stems", default="bs_roformer_sw")
    r.add_argument("--convention", required=True)
    r.add_argument("--settings", default="{}")
    r.add_argument("--cases", nargs="*")
    r.add_argument("--out", required=True)
    r.add_argument("--dump")
    a = ap.parse_args()
    {"snapcheck": cmd_snapcheck, "run": cmd_run}[a.cmd](a)


if __name__ == "__main__":
    main()
