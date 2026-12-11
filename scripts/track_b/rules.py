"""bench/BENCHMARK.md's decision rules 1 to 3 for track B's proposals against `split`
(docs/tracks/B.md, section 8).

Variants, each run at one commit by scripts/split_bench.py on hard-linked copies of one work
directory per set (so every file holds the same items):
  split                      the baseline
  split_bass_offgrid         bass off the grid (B.md 3.2)
  split_guitar_floor65_only  the guitar floor alone (B.md 3.5)
  split_guitar_floor65       both
  split_bass_late            the bass eligible late by its own lag plus tau (B.md 8.4)
  split_bass_late_floor65    that and the guitar floor

`gate`: rule 1, split_bench.py's per-instrument Tier A gate (p99 of |error - bias| of the
chart's notes on tight truth, non-soft items, against 12 ms), easy and expert, per Tier A set.

`rank`: rules 2 and 3 per set and instrument on the expert tier, each proposal against `split`
on the songs both chart the instrument in (`--charted-by-all`): the paired bootstrap 95 %
interval over songs (the same draws for both keys) of the difference in
`part_timing_p95_ms_tight`, then in `part_f1_tight_10ms`. A proposal wins (or loses) on the
first key whose interval excludes zero; otherwise it is tied. `pivot`: the same, one table per
instrument, a row per set and a column per proposal.

Usage (from the checkout, results under shared/results/B/<variant>+<set>+main/):
  python -I scripts/track_b/rules.py gate --sha 3eb118c,d43fc74
  python -I scripts/track_b/rules.py rank --sha 3eb118c,d43fc74 [--boot 1000] [--sets rock+sep,...]
  python -I scripts/track_b/rules.py pivot --sha 3eb118c,d43fc74 --instrument bass \
      --proposals split_bass_offgrid,split_bass_late
(--sha: the commits the runs were made at; a variant takes its latest file at any of them.)
"""

from __future__ import annotations

import argparse
import contextlib
import importlib.util
import io
import sys
from pathlib import Path

import numpy as np

from m2m import splitmetrics as sm
from m2m.paths import results_dir

_spec = importlib.util.spec_from_file_location(
    "split_bench", Path(__file__).resolve().parents[1] / "split_bench.py"
)
sb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sb)

BASE = "split"
PROPOSALS = {
    "split_bass_offgrid": "bass off the grid",
    "split_guitar_floor65_only": "guitar floor",
    "split_guitar_floor65": "both",
    "split_bass_late": "bass late window",
    "split_bass_late_floor65": "late window and floor",
}
KEYS = ("timing_p95_ms_tight", "f1_tight_10ms")
TIER_A = {
    "tiera": "shared/datasets/tier_a",
    "tiera_struct": "shared/datasets/tier_a_struct",
    "tiera808": "shared/datasets/tier_a_808",
}
SETS = (
    "slakhtest+oracle_stems",
    "slakhtest+sep",
    "rock+oracle_stems",
    "rock+sep",
    "rock_live+oracle_stems",
    "pop+oracle_stems",
    "pop+sep",
    "electronic+oracle_stems",
    "rap+oracle_stems",
)


def find(variant: str, sha: str) -> Path | None:
    d = results_dir() / "B" / f"{variant}+main"
    files = sorted(f for x in sha.split(",") for f in d.glob(f"*_{x}.split.json"))
    return files[-1] if files else None


def cmd_gate(a) -> int:
    for s, ds in TIER_A.items():
        files = {v: find(f"{v}+{s}", a.sha) for v in (BASE, *PROPOSALS)}
        have = [(v, f) for v, f in files.items() if f]
        if not have:
            continue
        print(f"#### {s} ({ds})\n")
        sb.main(
            [
                "gate",
                *[str(f) for _v, f in have],
                "--dataset",
                ds,
                "--tier",
                "easy,expert",
                "--names",
                ",".join(v for v, _f in have),
            ]
        )
        print()
    return 0


def _fmt(k: str, v: float | None) -> str:
    if v is None:
        return "-"
    return f"{v:.2f}" if k.startswith("timing") else f"{v:.3f}"


def _verdict(key: str, lo: float, hi: float) -> str | None:
    """'wins' or 'loses' (proposal minus split) when the interval excludes zero."""
    low = key.startswith(sb.LOWER_IS_BETTER)
    if (hi < 0) if low else (lo > 0):
        return "wins"
    if (lo > 0) if low else (hi < 0):
        return "loses"
    return None


def compare_set(s: str, sha: str, insts: list[str], boot: int, seed: int) -> list[dict]:
    """Per proposal and instrument: songs, pooled values of split and the proposal, and per
    key the difference with its paired bootstrap interval; the rules' verdict."""
    base = find(f"{BASE}+{s}", sha)
    if base is None:
        return []
    B = sb.load(str(base))
    out = []
    for prop, label in PROPOSALS.items():
        f = find(f"{prop}+{s}", sha)
        if f is None:
            continue
        P = sb.load(str(f))
        if P["items_sha256"] != B["items_sha256"]:
            raise SystemExit(f"{s}: {prop} has other items than split")
        cases = sorted(set(P["songs"]) & set(B["songs"]))
        for inst in insts:
            ic = sb._charted_by_all([P, B], inst, "expert", cases)
            rp = {c: sb._rows(P, inst, "expert", [c]) for c in ic}
            rb = {c: sb._rows(B, inst, "expert", [c]) for c in ic}
            if not ic or not any(rp.values()) or not any(rb.values()):
                continue
            pp = sm.pooled([r for c in ic for r in rp[c]])
            pb = sm.pooled([r for c in ic for r in rb[c]])
            diffs: dict[str, list[float]] = {k: [] for k in KEYS}
            for pick in sb._draws(seed, boot, len(ic)):
                xp = sm.pooled([r for k in pick for r in rp[ic[k]]])
                xb = sm.pooled([r for k in pick for r in rb[ic[k]]])
                for k in KEYS:
                    if xp.get(k) is not None and xb.get(k) is not None:
                        diffs[k].append(xp[k] - xb[k])
            rec = {"set": s, "prop": prop, "label": label, "inst": inst, "songs": len(ic)}
            rec.update(base_v=pb, prop_v=pp, diff={}, verdict=None)
            for k in KEYS:
                if pp.get(k) is None or pb.get(k) is None or len(diffs[k]) < boot // 2:
                    continue
                lo, hi = np.percentile(diffs[k], 2.5), np.percentile(diffs[k], 97.5)
                rec["diff"][k] = (pp[k] - pb[k], float(lo), float(hi))
                if rec["verdict"] is None:
                    v = _verdict(k, lo, hi)
                    if v:
                        rec["verdict"] = f"{v} on {'p95t' if k.startswith('timing') else 'F1t@10'}"
            same = all(
                pp.get(k) == pb.get(k) for k in (*KEYS, "n_chart", "f1_50ms", "timing_p95_ms")
            )
            rec["verdict"] = "identical charts" if same else (rec["verdict"] or "tied")
            out.append(rec)
    return out


def _diff(k: str, d: tuple[float, float, float]) -> str:
    f = "{:+.2f}" if k.startswith("timing") else "{:+.3f}"
    return f"{f.format(d[0])} [{f.format(d[1])}, {f.format(d[2])}]"


def _records(a, insts: list[str]) -> list[dict]:
    sets = a.sets.split(",") if a.sets else list(SETS)
    recs = []
    for s in sets:
        with contextlib.redirect_stderr(io.StringIO()):
            recs += compare_set(s, a.sha, insts, a.boot, a.seed)
    return recs


HEAD = (
    "Expert tier; songs charted by both; paired bootstrap 95 % intervals over songs "
    "({boot} draws); difference = proposal - split.\n"
)


def cmd_rank(a) -> int:
    print(HEAD.format(boot=a.boot))
    print(
        "| set | proposal | part | songs | p95 tight ms: split → proposal | difference [95 %] "
        "| F1 tight @10: split → proposal | difference [95 %] | rules 2-3 |"
    )
    print("|---|---|---|---|---|---|---|---|---|")
    for r in _records(a, a.instruments.split(",")):
        cells = []
        for k in KEYS:
            v = f"{_fmt(k, r['base_v'].get(k))} → {_fmt(k, r['prop_v'].get(k))}"
            cells.append(f"{v} | {_diff(k, r['diff'][k]) if k in r['diff'] else '-'}")
        print(
            f"| {r['set']} | {r['label']} | {r['inst']} | {r['songs']} | {cells[0]} | "
            f"{cells[1]} | {r['verdict']} |"
        )
    return 0


def cmd_pivot(a) -> int:
    """One table per instrument: a row per set, a column per proposal (rules 2 and 3)."""
    props = a.proposals.split(",")
    labels = [PROPOSALS[p] for p in props]
    recs = _records(a, [a.instrument])
    print(HEAD.format(boot=a.boot))
    print(
        f"**{a.instrument}**: split's p95 tight (ms) and F1 tight @10; per proposal the "
        "difference in each, with its interval, and the verdict.\n"
    )
    print("| set | songs | split | " + " | ".join(labels) + " |")
    print("|---|---|---|" + "---|" * len(props))
    for s in a.sets.split(",") if a.sets else SETS:
        rs = {r["prop"]: r for r in recs if r["set"] == s}
        if not rs:
            continue
        r0 = next(iter(rs.values()))
        b = r0["base_v"]
        cells = []
        for p in props:
            r = rs.get(p)
            if r is None:
                cells.append("not run")
                continue
            parts = [_diff(k, r["diff"][k]) if k in r["diff"] else "-" for k in KEYS]
            v = r["verdict"]
            v = f"**{v}**" if v.startswith(("wins", "loses")) else v
            cells.append(f"{parts[0]} ms; {parts[1]}: {v}")
        print(
            f"| {s} | {r0['songs']} | {_fmt(KEYS[0], b.get(KEYS[0]))} ms; "
            f"{_fmt(KEYS[1], b.get(KEYS[1]))} | " + " | ".join(cells) + " |"
        )
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gate")
    g.add_argument(
        "--sha", required=True, help="the commits the runs were made at (short, comma-separated)"
    )
    r = sub.add_parser("rank")
    r.add_argument("--sha", required=True)
    r.add_argument("--sets", help="comma-separated SET+STEMS (default: all)")
    r.add_argument("--instruments", default="bass,guitar,drums,piano,vocals,lead")
    r.add_argument("--boot", type=int, default=1000)
    r.add_argument("--seed", type=int, default=0)
    pv = sub.add_parser("pivot")
    pv.add_argument("--sha", required=True)
    pv.add_argument("--sets", help="comma-separated SET+STEMS (default: all)")
    pv.add_argument("--instrument", default="bass")
    pv.add_argument("--proposals", default=",".join(PROPOSALS))
    pv.add_argument("--boot", type=int, default=1000)
    pv.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    return {"gate": cmd_gate, "rank": cmd_rank, "pivot": cmd_pivot}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
