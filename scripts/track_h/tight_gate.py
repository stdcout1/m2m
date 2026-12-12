"""Tier B's tight-truth timing guard for the onset-gap search, on track C's existing results.

Usage: python -I scripts/track_h/tight_gate.py [--parts guitar] [--tiers easy,normal,hard,expert]
    [--sets slakhtest+oracle_stems,...] [--boot 1000] [--out F]

For each of C's onset-gap profiles (results under shared/results/C/<profile>+<set>+c7/, run by C;
nothing here reruns them) against `split` on the same set: per part and tier, the songs both
chart the part in, the pooled `part_timing_p95_ms_tight` and `part_f1_tight_10ms`, and the
paired bootstrap 95 % interval over songs of their differences (scripts/track_b/rules.py's
method, any tier). A proposal fails the guard where either key is worse with its interval
excluding zero. Vocals have no truth on these sets.
"""

from __future__ import annotations

import argparse
import contextlib
import importlib.util
import io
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
PROPOSALS = (
    "split_onset_gap20",
    "split_onset_gap35",
    "split_onset_gap35_confident",
    "split_onset_gap35_confident_chords",
    "split_onset_gap35_grid",
    "split_onset_gap35_grid_chords",
)
SETS = ("slakhtest+oracle_stems", "slakhtest+sep", "rock+oracle_stems", "rock+sep")
KEYS = ("timing_p95_ms_tight", "f1_tight_10ms")
TIERS = ("easy", "normal", "hard", "expert")


def find(variant: str) -> Path | None:
    files = sorted((results_dir() / "C" / f"{variant}+c7").glob("*.split.json"))
    return files[-1] if files else None


def worse(k: str, lo: float, hi: float) -> bool:
    return lo > 0 if k.startswith("timing") else hi < 0


def better(k: str, lo: float, hi: float) -> bool:
    return hi < 0 if k.startswith("timing") else lo > 0


def compare(s: str, prop: str, inst: str, tier: str, boot: int, seed: int) -> dict | None:
    fb, fp = find(f"{BASE}+{s}"), find(f"{prop}+{s}")
    if fb is None or fp is None:
        return None
    B, P = sb.load(str(fb)), sb.load(str(fp))
    if P["items_sha256"] != B["items_sha256"]:
        raise SystemExit(f"{s}: {prop} has other items than split")
    cases = sorted(set(P["songs"]) & set(B["songs"]))
    ic = sb._charted_by_all([P, B], inst, tier, cases)
    rp = {c: sb._rows(P, inst, tier, [c]) for c in ic}
    rb = {c: sb._rows(B, inst, tier, [c]) for c in ic}
    if not ic or not any(rp.values()) or not any(rb.values()):
        return None
    pp = sm.pooled([r for c in ic for r in rp[c]])
    pb = sm.pooled([r for c in ic for r in rb[c]])
    diffs: dict[str, list[float]] = {k: [] for k in KEYS}
    for pick in sb._draws(seed, boot, len(ic)):
        xp = sm.pooled([r for k in pick for r in rp[ic[k]]])
        xb = sm.pooled([r for k in pick for r in rb[ic[k]]])
        for k in KEYS:
            if xp.get(k) is not None and xb.get(k) is not None:
                diffs[k].append(xp[k] - xb[k])
    rec = {"set": s, "prop": prop, "inst": inst, "tier": tier, "songs": len(ic), "keys": {}}
    for k in KEYS:
        if pp.get(k) is None or pb.get(k) is None or len(diffs[k]) < boot // 2:
            continue
        lo, hi = float(np.percentile(diffs[k], 2.5)), float(np.percentile(diffs[k], 97.5))
        rec["keys"][k] = (pb[k], pp[k], pp[k] - pb[k], lo, hi)
    rec["fail"] = [k for k, (_b, _p, _d, lo, hi) in rec["keys"].items() if worse(k, lo, hi)]
    rec["win"] = [k for k, (_b, _p, _d, lo, hi) in rec["keys"].items() if better(k, lo, hi)]
    return rec


def cell(k: str, v: tuple) -> str:
    b, p, d, lo, hi = v
    f = "{:.2f}" if k.startswith("timing") else "{:.3f}"
    g = "{:+.2f}" if k.startswith("timing") else "{:+.3f}"
    s = f"{f.format(b)} → {f.format(p)} ({g.format(d)} [{g.format(lo)}, {g.format(hi)}])"
    return f"**{s}**" if worse(k, lo, hi) or better(k, lo, hi) else s


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--parts", default="guitar")
    ap.add_argument("--tiers", default=",".join(TIERS))
    ap.add_argument("--sets", default=",".join(SETS))
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    out = [
        "Tier B tight truth, track C's runs; paired bootstrap 95 % intervals over songs "
        f"({a.boot} draws); difference = proposal - split. Bold: the interval excludes zero.",
        "",
        "| part | tier | set | proposal | songs | p95 tight ms: split → proposal | "
        "F1 tight 10 ms: split → proposal | guard |",
        "|---|---|---|---|---|---|---|---|",
    ]
    fails: dict[str, list[str]] = {}
    for inst in a.parts.split(","):
        for tier in a.tiers.split(","):
            for s in a.sets.split(","):
                for prop in PROPOSALS:
                    with contextlib.redirect_stderr(io.StringIO()):
                        r = compare(s, prop, inst, tier, a.boot, a.seed)
                    if r is None:
                        continue
                    ks = r["keys"]
                    g = (
                        "loses " + ", ".join(r["fail"])
                        if r["fail"]
                        else ("wins " + ", ".join(r["win"]) if r["win"] else "tied")
                    )
                    if r["fail"]:
                        fails.setdefault(f"{inst} {prop}", []).append(f"{s} {tier}")
                    out.append(
                        f"| {inst} | {tier} | {s} | {prop.removeprefix('split_onset_')} | "
                        f"{r['songs']} | "
                        + " | ".join(cell(k, ks[k]) if k in ks else "–" for k in KEYS)
                        + f" | {g} |"
                    )
    out += [
        "",
        "Guard lost: " + ("; ".join(f"{p}: {', '.join(v)}" for p, v in fails.items()) or "none"),
    ]
    text = "\n".join(out)
    if a.out:
        a.out.write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
