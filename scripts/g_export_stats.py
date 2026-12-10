"""Track G: export every chart and summarise the packages' playability (docs/tracks/G.md).

Exports each chart with `m2m export` defaults (audio left out, to save space) into
OUT/<name>/, then prints per dataset: the round trip (times written, largest rounding error,
share within 5/10/20/50 ms), and per kind of map (full, kit/part, drum piece) and tier the
median and largest notes per second, peak nps, holds, empty maps and the maps where each
playability check fired; then how many same-lane gaps after a tap fall under 40 to 100 ms per
tier (kit and part maps: piece and whole-song maps repeat their notes), which is what the
`short_gap` threshold (60 ms) is set against.

    python scripts/g_export_stats.py NAME=CHART ... --out DIR
"""

from __future__ import annotations

import argparse
import json
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

from m2m.beatmap.export import ExportOptions, export_package

TIERS = ("easy", "normal", "hard", "expert")


def kind(e: dict) -> str:
    if e["part"] == "full":
        return "full"
    if e["piece"]:
        return "drums.<piece>"
    return e["part"]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("charts", nargs="+")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    by_ds: dict[str, list[dict]] = defaultdict(list)
    gaps: dict[tuple[str, str], list[float]] = defaultdict(list)
    for spec in a.charts:
        name, _, path = spec.rpartition("=")
        name = name or Path(path).parent.name
        root = Path(a.out) / name
        res = export_package(Path(path), root, ExportOptions(audio="none"))
        by_ds[name.split("/")[0]].append(res.manifest)
        sr = res.manifest["audio"]["sample_rate"]
        for e in res.manifest["maps"]:
            if e["piece"] or e["part"] == "full":
                continue
            lanes: dict[int, list[dict]] = defaultdict(list)
            for n in json.loads((root / e["file"]).read_text())["notes"]:
                lanes[n["lane"]].append(n)
            for ns in lanes.values():
                ns.sort(key=lambda n: n["sample"])
                for x, y in zip(ns, ns[1:], strict=False):
                    if x["type"] == "tap" and y["sample"] > x["sample"]:
                        gaps[(name.split("/")[0], e["tier"])].append(
                            (y["sample"] - x["sample"]) * 1000 / sr
                        )
    lines = []
    for ds, manifests in by_ds.items():
        times = sum(m["timing"]["measured"]["times"] for m in manifests)
        worst = max(m["timing"]["measured"]["max_error_ms"] for m in manifests)
        within = {
            t: sum(
                m["timing"]["measured"]["within_ms"][t] * m["timing"]["measured"]["times"]
                for m in manifests
            )
            / max(1, times)
            for t in ("5", "10", "20", "50")
        }
        lines.append(f"\n#### {ds} ({len(manifests)} songs)\n")
        lines.append(
            f"Round trip: {times} times, largest error {worst:.3f} ms; within 5 / 10 / 20 / 50 "
            f"ms: {' / '.join(f'{within[t]:.0%}' for t in within)}.\n"
        )
        lines.append(
            "| Maps | Tier | maps | nps median (max) | peak nps max | holds | empty | "
            "short_gap | note_in_hold | hold_release | other checks |"
        )
        lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
        groups: dict[tuple, list[dict]] = defaultdict(list)
        for m in manifests:
            for e in m["maps"]:
                groups[(kind(e), e["tier"])].append(e)
        order = ["full", "drums", "drums.<piece>", "bass", "guitar", "piano", "vocals", "other"]
        for (k, t), es in sorted(
            groups.items(),
            key=lambda kv: (
                order.index(kv[0][0]) if kv[0][0] in order else 99,
                TIERS.index(kv[0][1]) if kv[0][1] in TIERS else 9,
            ),
        ):
            nps = [e["nps"] for e in es]
            checks: dict[str, int] = defaultdict(int)
            for e in es:
                for c in e["checks"]:
                    checks[c] += 1
            other = ", ".join(
                f"{c} {n}"
                for c, n in sorted(checks.items())
                if c not in ("empty", "short_gap", "note_in_hold", "hold_release")
            )
            lines.append(
                f"| {k} | {t} | {len(es)} | {st.median(nps):.2f} ({max(nps):.2f}) | "
                f"{max(e['peak_nps'] for e in es):.0f} | {sum(e['holds'] for e in es)} | "
                f"{checks.get('empty', 0)} | {checks.get('short_gap', 0)} | "
                f"{checks.get('note_in_hold', 0)} | {checks.get('hold_release', 0)} | {other} |"
            )
    lines.append("\n#### Same-lane gaps after a tap (kit and part maps)\n")
    lines.append("| Dataset | Tier | gaps | < 40 ms | < 50 | < 60 | < 80 | < 100 | smallest |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for ds in by_ds:
        for t in TIERS:
            g = gaps.get((ds, t))
            if g:
                under = " | ".join(str(sum(x < th for x in g)) for th in (40, 50, 60, 80, 100))
                lines.append(f"| {ds} | {t} | {len(g)} | {under} | {min(g):.1f} ms |")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
