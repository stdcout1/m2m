"""Track V truth: m2m.vocal_ref against vocal_syllables truth (exact by construction).

    python scripts/track_v/truth/synth_eval.py precision --out DIR [--variants dry,room,...]
    python scripts/track_v/truth/synth_eval.py params --out DIR [--label]

`precision`: every SYL_CASES case under each recording condition (dry and room as in
synth_vocals.SYL_VARIANTS; noiseNN adds white noise NN dB below the dry voice's RMS over its
sounding samples, no room). Labeller minus truth per landmark, per onset context (position
and consonant class), on all notes and on the notes the labeller calls robust (the tight
set). Writes DIR/NAME.rows.json and DIR/NAME.summary.json (NAME: --name, default precision);
variants ending in _invert are the same condition at the other polarity.

`params`: how far the truth (the level criterion on the clean voiced component and the true
glottal cycles) moves when one parameter changes (PARAMS), per context; with --label, also
the labeller's error against the truth under the same parameters (dry). Writes
DIR/params.summary.json.

Hints are the synthesizer's nominal times (each syllable's beat time) and pitches, as a
note list would give them; every time comes from the labeller.
"""

from __future__ import annotations

import argparse
import collections
import json
from fractions import Fraction
from pathlib import Path

import numpy as np

from m2m import synth_vocals as sv
from m2m import vocal_ref as vr

SR = sv.SR
MS = SR / 1000.0
LANDMARKS = (
    "chart_time",
    "vowel_onset",
    "voicing_start",
    "sound_start",
    "steepest",
    "attack_peak",
    "pitch_mid",
)
PARAMS = {
    "level6": {"level_db": 6.0},
    "level8": {"level_db": 8.0},
    "level12": {"level_db": 12.0},
    "level15": {"level_db": 15.0},
    "band300_3000": {"level_band": (300.0, 3000.0)},
    "band500_2500": {"level_band": (500.0, 2500.0)},
    "band200_4000": {"level_band": (200.0, 4000.0)},
    "band400_5000": {"level_band": (400.0, 5000.0)},
    "peak_window_max": {"peak_rule": "window_max"},
    "peak_prom3": {"peak_prom_db": 3.0},
    "peak_prom10": {"peak_prom_db": 10.0},
    "peak_look15": {"peak_look_ms": 15.0},
    "peak_look40": {"peak_look_ms": 40.0},
    "peak_after30": {"peak_after_ms": 30.0},
    "peak_after60": {"peak_after_ms": 60.0},
}


def stats(v) -> dict:
    v = list(v)
    miss = sum(e is None for e in v)
    a = np.abs(np.asarray([e for e in v if e is not None], dtype=float))
    out = {"n": len(v), "missing": miss}
    if len(a):
        e = np.asarray([x for x in v if x is not None], dtype=float)
        out.update(
            median_signed=round(float(np.median(e)), 3),
            abs_median=round(float(np.median(a)), 3),
            abs_p95=round(float(np.percentile(a, 95)), 3),
            abs_p99=round(float(np.percentile(a, 99)), 3),
            abs_max=round(float(a.max()), 3),
            **{f"within_{t}ms": round(float(np.mean(a <= t)), 4) for t in (1, 2, 3, 5)},
        )
    return out


def render(case):
    _cid, voice, bpm, seed = case
    return sv.render_syllable_case(voice, Fraction(bpm), seed)


def condition(x, seed, variant):
    if variant.endswith("_invert"):  # the same recording at the other polarity
        return -condition(x, seed, variant[: -len("_invert")])
    rng = np.random.default_rng(seed + 1000)
    if variant in sv.SYL_VARIANTS:
        return sv.syllable_variant(rng, x, variant)[0]
    if variant.startswith("noise"):
        v = x[np.abs(x) > 1e-6]
        rms = float(np.sqrt(np.mean(v * v)))
        return x + rng.normal(0, 1, len(x)) * rms * 10 ** (-float(variant[5:]) / 20)
    raise SystemExit(f"unknown variant {variant}")


def hints(marks):
    ms_ = sorted(marks, key=lambda m: m["t_v"])
    return ms_, [{"onset": m["t_v"], "pitch_hz": 440 * 2 ** ((m["pitch"] - 69) / 12)} for m in ms_]


def ctx(m) -> str:
    return f"{m['position']}:{m['context']}"


def d(a, b):
    return None if a is None or b is None else (a - b) / MS


def cmd_precision(args) -> None:
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    variants = args.variants.split(",")
    rows = []
    for case in sv.SYL_CASES:
        x, _xv, marks, _b, _pi = render(case)
        ms_, hs = hints(marks)
        for var in variants:
            y = condition(x, case[3], var)
            labs = vr.label_notes(y, SR, hs)
            for m, lb in zip(ms_, labs, strict=True):
                rows.append(
                    {
                        "case": case[0],
                        "variant": var,
                        "context": ctx(m),
                        "cons": m["cons"],
                        "truth_robust": bool(m.get("robust")),
                        "chart_basis": m.get("chart_basis"),
                        "robust": bool(lb.get("robust")),
                        **{f"err_{k}": d(lb.get(k), m.get(k)) for k in LANDMARKS},
                        **{f"has_{k}": m.get(k) is not None for k in LANDMARKS},
                    }
                )
        print(f"{case[0]}: {len(ms_)} notes", flush=True)
    (out / f"{args.name}.rows.json").write_text(json.dumps(rows))
    summ: dict = {}
    for var in variants:
        rv = [r for r in rows if r["variant"] == var]
        s: dict = {"landmarks": {}, "tight": {}}
        keys = sorted({r["context"] for r in rv})
        for k in LANDMARKS:
            s["landmarks"][k] = {
                c: stats(r[f"err_{k}"] for r in rv if r["context"] == c and r[f"has_{k}"])
                for c in keys
            }
            s["landmarks"][k]["all"] = stats(r[f"err_{k}"] for r in rv if r[f"has_{k}"])

        # The tight set: labeller robust, chart time on the vowel onset
        def tight(r):
            return r["robust"] and r["has_chart_time"] and r["chart_basis"] == "vowel_onset"

        for c in [*keys, "all"]:
            sel = [r for r in rv if (c == "all" or r["context"] == c)]
            t = [r for r in sel if tight(r)]
            s["tight"][c] = {
                "notes": len(sel),
                "tight": len(t),
                "share": round(len(t) / max(1, len(sel)), 4),
                "err_chart_time": stats(r["err_chart_time"] for r in t),
            }
        summ[var] = s
    (out / f"{args.name}.summary.json").write_text(json.dumps(summ, indent=1))
    for var in variants:
        a = summ[var]["tight"]["all"]
        print(var, "tight", a["tight"], "of", a["notes"], a["err_chart_time"])


def cmd_params(args) -> None:
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    moves = collections.defaultdict(lambda: collections.defaultdict(list))
    label_err = collections.defaultdict(lambda: collections.defaultdict(list))
    for case in sv.SYL_CASES:
        x, xv, marks, _b, pinfo = render(case)
        gcis = np.array(sorted(g for pi in pinfo for g in pi["gci"]), dtype=np.int64)
        base = {id(m): m.get("chart_time") for m in marks}
        y = condition(x, case[3], "dry") if args.label else None
        for name, ov in PARAMS.items():
            mk = [dict(m) for m in marks]
            sv.level_truth(xv, gcis, mk, ov)
            for m0, m in zip(marks, mk, strict=True):
                if base[id(m0)] is not None and m0.get("chart_basis") == "vowel_onset":
                    moves[name][ctx(m0)].append(d(m.get("chart_time"), base[id(m0)]))
            if args.label:
                ms_, hs = hints(mk)
                labs = vr.label_notes(y, SR, hs, ov)
                for m, lb in zip(ms_, labs, strict=True):
                    if lb.get("robust") and m.get("chart_basis") == "vowel_onset":
                        label_err[name][ctx(m)].append(d(lb.get("chart_time"), m.get("chart_time")))
        print(f"{case[0]} done", flush=True)
    summ = {
        "truth_move": {
            n: {
                **{c: stats(v) for c, v in sorted(by.items())},
                "all": stats(e for v in by.values() for e in v),
            }
            for n, by in moves.items()
        },
        "overrides": {
            n: {k: list(v) if isinstance(v, tuple) else v for k, v in ov.items()}
            for n, ov in PARAMS.items()
        },
    }
    if args.label:
        summ["label_error_tight"] = {
            n: {
                **{c: stats(v) for c, v in sorted(by.items())},
                "all": stats(e for v in by.values() for e in v),
            }
            for n, by in label_err.items()
        }
    (out / "params.summary.json").write_text(json.dumps(summ, indent=1))
    for n in PARAMS:
        a = summ["truth_move"][n]["all"]
        print(n, {k: a.get(k) for k in ("n", "missing", "abs_median", "abs_p95", "within_1ms")})


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("precision")
    a.add_argument("--out", required=True)
    a.add_argument("--variants", default="dry,room,noise40,noise30,noise20")
    a.add_argument("--name", default="precision", help="output file stem")
    b = sub.add_parser("params")
    b.add_argument("--out", required=True)
    b.add_argument("--label", action="store_true")
    args = ap.parse_args()
    {"precision": cmd_precision, "params": cmd_params}[args.cmd](args)


if __name__ == "__main__":
    main()
