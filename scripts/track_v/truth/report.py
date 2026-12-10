"""Track V truth: markdown tables for docs/tracks/V/truth.md, from the result files.

    python scripts/track_v/truth/report.py [--cache shared/cache/track_v/truth] SECTION ...

SECTION: synth, synth_params, vocadito, vocadito_conditions, vocadito_params, methods,
segment, separation. Every number printed comes from a file under the cache directory, named
above each table.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

CTX = ("silence", "unvoiced", "voiced_consonant", "legato")


def _j(p: Path):
    return json.loads(p.read_text())


def _pct(v) -> str:
    return "" if v is None else f"{100 * v:.1f}"


def _f(v, nd=2) -> str:
    return "" if v is None else f"{v:.{nd}f}"


def _stat_row(name: str, s: dict, extra: str = "") -> str:
    return (
        f"| {name} |{extra} {s.get('n', '')} | {_f(s.get('median_signed', s.get('median')))} | "
        f"{_f(s.get('abs_median'))} | {_f(s.get('abs_p95'))} | {_f(s.get('abs_p99'))} | "
        f"{_pct(s.get('within_1ms'))} | {_pct(s.get('within_2ms'))} | {_pct(s.get('within_3ms'))} | "
        f"{_pct(s.get('within_5ms'))} |"
    )


HEAD = (
    "| {k} |{x} n | median | \\|median\\| | p95 | p99 | ≤1 ms % | ≤2 ms % | ≤3 ms % | ≤5 ms % |\n"
    "|---|{y}---:|---:|---:|---:|---:|---:|---:|---:|---:|"
)


def head(k: str, extra: list[str] | None = None) -> str:
    extra = extra or []
    return HEAD.format(k=k, x="".join(f" {e} |" for e in extra), y="".join("---:|" for _ in extra))


def synth(c: Path) -> None:
    p = c / "synth" / "precision.summary.json"
    d = _j(p)
    print(f"Tight notes' chart time against the truth (`{p.name}`), all 12 cases:\n")
    print(head("condition", ["tight of 383"]))
    for v, s in d.items():
        t = s["tight"]["all"]
        print(_stat_row(v, t["err_chart_time"], f" {t['tight']} |"))
    print()
    dry = d["dry"]
    print("Dry, by context (initial = after silence or a breath, internal = inside a phrase):\n")
    print(
        "| context | notes | tight % | tight ≤3 ms % | vowel_onset ≤3 ms % | voicing_start ≤3 ms % | "
        "sound_start ≤3 ms % | steepest ≤3 ms % |"
    )
    print("|---|---:|---:|---:|---:|---:|---:|---:|")
    for ctx, t in dry["tight"].items():
        if ctx == "all":
            continue
        lm = dry["landmarks"]
        cells = []
        for k in ("vowel_onset", "voicing_start", "sound_start", "steepest"):
            s = lm.get(k, {}).get(ctx)
            cells.append("" if not s or not s.get("n") else f"{_pct(s['within_3ms'])} ({s['n']})")
        print(
            f"| {ctx} | {t['notes']} | {_pct(t['share'])} | {_pct(t['err_chart_time'].get('within_3ms'))} | "
            + " | ".join(cells)
            + " |"
        )
    print()


def synth_params(c: Path) -> None:
    p = c / "synth" / "params.summary.json"
    d = _j(p)
    print(
        f"Synth parameter sensitivity (`{p.name}`): how far the truth moves when one parameter "
        "changes, and the labeller's error under that parameter.\n"
    )
    print(
        "| setting | truth move median ms | \\|move\\| median | \\|move\\| p95 | labeller tight ≤3 ms % |"
    )
    print("|---|---:|---:|---:|---:|")
    for k, by in d["truth_move"].items():
        mv = by["all"]
        er = d.get("label_error_tight", {}).get(k, {}).get("all", {})
        print(
            f"| {k} | {_f(mv.get('median_signed'))} | {_f(mv.get('abs_median'))} | "
            f"{_f(mv.get('abs_p95'))} | {_pct(er.get('within_3ms'))} |"
        )
    print()


def _vrow(name, s):
    return (
        f"| {name} | {s['n']} | {_f(s['median'])} | {_f(s['mad'])} | {_f(s['abs_p95'])} | "
        f"{_pct(s['within_1ms'])} | {_pct(s['within_3ms'])} | {_pct(s['within_5ms'])} | "
        f"{_pct(s['within_10ms'])} | {_pct(s['within_20ms'])} | {_pct(s['within_50ms'])} |"
    )


VHEAD = (
    "| {k} | n | median ms | MAD | \\|·\\| p95 | ≤1 % | ≤3 % | ≤5 % | ≤10 % | ≤20 % | ≤50 % |\n"
    "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"
)


def vocadito(c: Path) -> None:
    p = c / "vocadito" / "clean.summary.json"
    d = _j(p)
    a = d["annotators"]
    print(f"From `vocadito/{p.name}`.\n")
    print(
        f"Annotators: A1 {a['n_A1']} notes, A2 {a['n_A2']}; onset F at 50 ms {a['F_50ms']}; "
        f"{a['matched_100ms']} pairs matched within 100 ms. A1 minus A2 on those pairs:\n"
    )
    print(VHEAD.format(k="context"))
    for k, s in a["A1_minus_A2"].items():
        print(_vrow(k, s))
    print("\nRobust share (notes whose chart time passes robust()), by annotator hints:\n")
    print("| context | A1 notes | A1 robust % | A2 notes | A2 robust % |")
    print("|---|---:|---:|---:|---:|")
    r = d["robust_share"]
    for k in ("all", *CTX):
        print(
            f"| {k} | {r['A1'][k]['n']} | {_pct(r['A1'][k]['robust'])} | {r['A2'][k]['n']} | "
            f"{_pct(r['A2'][k]['robust'])} |"
        )
    print("\nAnnotator minus the robust chart time (each annotator against the audio landmark):\n")
    for ann in ("A1", "A2"):
        print(VHEAD.format(k=f"{ann}, context"))
        for k, s in d["annotator_minus_chart_time_robust"][ann].items():
            print(_vrow(k, s))
        print()
    print("Same note, labelled from A1's hint and from A2's (robust under both):\n")
    print(VHEAD.format(k="context"))
    for k, s in d["hint_A1_minus_hint_A2_robust"].items():
        print(_vrow(k, s))
    print("\nHow far apart the landmarks are on real singing (later minus earlier, A1 hints):\n")
    print(VHEAD.format(k="pair, context"))
    for pair, by in d["landmark_distance"].items():
        for k, s in by.items():
            if s.get("n"):
                print(_vrow(f"{pair}, {k}", s))
    print()


def _minus_base(names: list[tuple[str, Path]], ctx: bool) -> None:
    print(VHEAD.format(k="condition, context" if ctx else "condition"))
    for name, p in names:
        if not p.exists():
            continue
        mb = _j(p).get("minus_base")
        if not mb:
            continue
        for k, s in mb["chart_time"].items():
            if (k == "all" or ctx) and s.get("n"):
                print(
                    _vrow(name if k == "all" else f"{name}, {k}", s)
                    + (f" still robust {_pct(mb['still_robust'])} %" if k == "all" else "")
                )
    print()


def vocadito_conditions(c: Path) -> None:
    print(
        "Chart time under each condition minus the clean recording's, on notes robust in the "
        "clean recording (files `vocadito/<condition>.summary.json`, `minus_base`):\n"
    )
    _minus_base(
        [
            (v, c / "vocadito" / f"{v}.summary.json")
            for v in ("invert", "noise30", "noise20", "room")
        ],
        ctx=True,
    )


def vocadito_params(c: Path) -> None:
    print(
        "Chart time with one parameter changed minus the default's, on notes robust under the "
        "default (files `vocadito/p_<setting>.summary.json`, `minus_base`):\n"
    )
    _minus_base(
        [(p.name[2:-13], p) for p in sorted((c / "vocadito").glob("p_*.summary.json"))], ctx=False
    )


def segment(c: Path) -> None:
    for name in ("vocadito", "vocalset"):
        p = c / "segment" / f"{name}.summary.json"
        if p.exists():
            print(f"`segment/{p.name}`:\n\n```json\n{p.read_text().strip()}\n```\n")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--cache",
        type=Path,
        default=Path(__file__).resolve().parents[3] / "shared/cache/track_v/truth",
    )
    ap.add_argument("sections", nargs="+")
    a = ap.parse_args()
    for s in a.sections:
        print(f"<!-- report.py {s} -->\n")
        globals()[s](a.cache)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
