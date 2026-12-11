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


def methods(c: Path) -> None:
    p = c / "methods" / "methods.summary.json"
    print(f"`methods/{p.name}`:\n\n```json\n{p.read_text().strip()}\n```\n")


LANDMARKS = ("chart_time", "vowel_onset", "voicing_start", "sound_start", "steepest")
TIGHT, LOOSE = "truth.vocal_ref", "truth.vocal_ref_loose"
SHEAD = (
    "| {k} | n | missing | median ms | MAD | \\|·\\| p95 | \\|·\\| p99 | >1 ms % | >3 ms % "
    "| >5 ms % |\n|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"
)


def _sep_stats(v: list) -> dict:
    import statistics

    e = [x for x in v if x is not None]
    out = {"n": len(v), "missing": len(v) - len(e)}
    if e:
        a = sorted(abs(x) for x in e)
        med = statistics.median(e)

        def pct(q):  # numpy's default (linear) percentile
            k = (len(a) - 1) * q
            lo = int(k)
            return a[lo] + (a[min(lo + 1, len(a) - 1)] - a[lo]) * (k - lo)

        out |= {
            "median": med,
            "mad": statistics.median(abs(x - med) for x in e),
            "p95": pct(0.95),
            "p99": pct(0.99),
            **{f"b{t}": sum(x > t for x in a) / len(a) for t in (1, 3, 5)},
        }
    return out


def _srow(name: str, s: dict) -> str:
    if "median" not in s:
        return f"| {name} | {s['n']} | {s['missing']} | | | | | | | |"
    return (
        f"| {name} | {s['n']} | {s['missing']} | {_f(s['median'])} | {_f(s['mad'])} | "
        f"{_f(s['p95'], 1)} | {_f(s['p99'], 1)} | {_pct(s['b1'])} | {_pct(s['b3'])} | "
        f"{_pct(s['b5'])} |"
    )


def separation(c: Path) -> None:
    """Separated minus true vocal stem (separation_eval.py), per group, from the rows."""
    p = c / "separation" / "separation.rows.json"
    doc = _j(p)
    rows = doc["rows"]
    done = {s for s, v in doc["songs"].items() if v != "not separated"}
    print(f"`separation/{p.name}`; songs separated: {len(done)} of {len(doc['songs'])}.\n")
    sel = {
        "tight": lambda r: r["source"] == TIGHT,
        "tight, robust on the separated stem": lambda r: r["source"] == TIGHT and r["robust_sep"],
        "tight, not robust on the separated stem": lambda r: (
            r["source"] == TIGHT and not r["robust_sep"]
        ),
        "loose": lambda r: r["source"] == LOOSE,
        "robust on both stems": lambda r: r["robust_true"] and r["robust_sep"],
        "robust on the separated stem (any source)": lambda r: r["robust_sep"],
        "  of which after silence or unvoiced (separated stem's context)": lambda r: (
            r["robust_sep"] and r["context_sep"] in ("silence", "unvoiced")
        ),
    }
    subsets = [
        (g, v) for g in ("evaluation", "calibration") for v in ("vocadito", "vocalset", None)
    ]
    for g, v in subsets:
        rg = [r for r in rows if r["group"] == g and v in (None, r.get("vocals", "vocadito"))]
        if not rg or (v is None and len({r.get("vocals", "vocadito") for r in rg}) < 2):
            continue
        songs = sorted({r["song"] for r in rg})
        print(f"**{g} group, {v or 'both batches'}** ({len(songs)} songs, {len(rg)} notes)\n")
        print(SHEAD.format(k="notes: chart time"))
        for name, f in sel.items():
            print(_srow(name, _sep_stats([r["d_chart_time"] for r in rg if f(r)])))
        tight = [r for r in rg if r["source"] == TIGHT]
        print(
            f"\nTight notes still robust on the separated stem: "
            f"{_pct(sum(r['robust_sep'] for r in tight) / max(len(tight), 1))} %; "
            f"onset context changed: "
            f"{_pct(sum(r['context'] != r['context_sep'] for r in tight) / max(len(tight), 1))} %."
            "\n"
        )
        print(SHEAD.format(k="tight notes: landmark"))
        for k in LANDMARKS[1:]:
            print(_srow(k, _sep_stats([r[f"d_{k}"] for r in tight if r[f"has_{k}"]])))
        print()
        print(SHEAD.format(k="tight notes: context"))
        for ctx in CTX:
            print(_srow(ctx, _sep_stats([r["d_chart_time"] for r in tight if r["context"] == ctx])))
        print()
        print(SHEAD.format(k="tight notes: song"))
        for s in songs:
            print(_srow(s, _sep_stats([r["d_chart_time"] for r in tight if r["song"] == s])))
        print()
    for name in sorted((c / "separation").glob("separation.factors*.json")):
        fs = _j(name)["summary"]
        print(
            f"`separation/{name.name}` (tight notes; group {fs['group'] or 'all'}, vocals {fs.get('vocals') or 'all'}):\n"
        )
        print("| quartile of | range dB | n | >3 ms % | >5 ms % | early >3 ms % | late >3 ms % |")
        print("|---|---|---:|---:|---:|---:|---:|")
        for key in ("var_db", "leak_db", "pre_db"):
            for q in fs[f"tight_by_{key}"]:
                lo, hi = q["range_db"]
                print(
                    f"| {key} | {lo} to {hi} | {q['n']} | {_pct(q['beyond_3ms'])} | "
                    f"{_pct(q['beyond_5ms'])} | {_pct(q['early_3ms'])} | {_pct(q['late_3ms'])} |"
                )
        print("\n| song | group | gain dB | n | >3 ms % |\n|---|---|---:|---:|---:|")
        for s, v in fs["songs"].items():
            print(
                f"| {s} | {v['group']} | {v['gain_db']} | {v['n']} | {_pct(v.get('beyond_3ms'))} |"
            )
        print()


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
