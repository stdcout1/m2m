"""Quick check: the labeller against vocal_syllables truth on a few cases (development)."""

import sys
from fractions import Fraction

import numpy as np

from m2m import synth_vocals as sv
from m2m import vocal_ref as vr

SR = sv.SR
MS = SR / 1000


def run(cases, variant="dry", overrides=None, verbose=False):
    rows = []
    for voice, bpm, seed in cases:
        x, xv, marks, breaths, pinfo = sv.render_syllable_case(
            voice, Fraction(bpm), seed, overrides=overrides
        )
        rng = np.random.default_rng(seed + 1000)
        y, _ = sv.syllable_variant(rng, x, variant)
        ms_ = sorted(marks, key=lambda m: m["t_v"])
        notes = [{"onset": m["t_v"], "pitch_hz": 440 * 2 ** ((m["pitch"] - 69) / 12)} for m in ms_]
        lab = vr.label_notes(y, SR, notes, overrides)
        for m, lb in zip(ms_, lab, strict=True):
            rows.append((voice, bpm, seed, m, lb))
    return rows


def d(a, b):
    return None if a is None or b is None else (a - b) / MS


if __name__ == "__main__":
    variant = sys.argv[1] if len(sys.argv) > 1 else "dry"
    cases = [("low", 100, 12), ("high", 120, 23), ("low", 132, 14), ("high", 96, 25)]
    rows = run(cases, variant)
    import collections

    by = collections.defaultdict(list)
    for _voice, _bpm, _seed, m, lb in rows:
        key = f"{m['position']}:{m['context']}"
        for lmk in (
            "vowel_onset",
            "voicing_start",
            "sound_start",
            "steepest",
            "pitch_mid",
            "chart_time",
        ):
            e = d(lb.get(lmk), m.get(lmk))
            if m.get(lmk) is not None:
                by[(key, lmk)].append(e)
    for (key, lmk), v in sorted(by.items()):
        miss = sum(e is None for e in v)
        a = np.abs([e for e in v if e is not None])
        if len(a):
            print(
                f"{key:26s} {lmk:14s} n={len(v):3d} miss={miss:2d} med={np.median(a):6.2f} p95={np.percentile(a, 95):7.2f} max={a.max():7.2f} <=3ms={np.mean(a <= 3):.2f}"
            )
        else:
            print(f"{key:26s} {lmk:14s} n={len(v):3d} miss={miss:2d}")


def outliers(rows, lmk="chart_time", thr=5.0):
    for voice, bpm, seed, m, lb in rows:
        e = d(lb.get(lmk), m.get(lmk))
        if m.get(lmk) is not None and (e is None or abs(e) > thr):
            print(
                f"{voice} {bpm} {seed} {m['position']}:{m['context']} cons={m['cons']!r} onset={m.get('onset')} "
                f"basis={m.get('chart_basis')} step={m.get('pitch_step_cents')} rise={m.get('rise_db')} | lab ctx={lb['context']} "
                f"err={e if e is None else round(e, 2)} lab_vo={d(lb.get('vowel_onset'), m['t_v'])} tru_vo={d(m.get('vowel_onset'), m['t_v'])} "
                f"lab_pm={d(lb.get('pitch_mid'), m['t_v'])} tru_pm={d(m.get('pitch_mid'), m['t_v'])} lab_vs={d(lb.get('voicing_start'), m['t_v'])} "
                f"tru_vs={d(m.get('voicing_start'), m['t_v'])} why={lb.get('why')} fit={lb.get('pitch_fit')} labrise={lb.get('rise_db')}"
            )
