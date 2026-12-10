"""Track G: export every chart and summarise the packages' playability (docs/tracks/G.md).

Exports each chart with `m2m export` defaults (audio left out, to save space) into
OUT/<name>/, then prints per dataset: the round trip (times written, largest rounding error,
share within 5/10/20/50 ms), and per kind of map (full, kit/part, drum piece) and tier the
median and largest notes per second, peak nps, holds, empty maps and the maps where each
playability check fired.

    python scripts/g_export_stats.py NAME=CHART ... --out DIR
"""

from __future__ import annotations

import argparse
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
    for spec in a.charts:
        name, _, path = spec.rpartition("=")
        name = name or Path(path).parent.name
        res = export_package(Path(path), Path(a.out) / name, ExportOptions(audio="none"))
        by_ds[name.split("/")[0]].append(res.manifest)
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
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
