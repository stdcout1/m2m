"""Track V truth: vocal_ref on vocadito, against its two annotators.

Run with the core venv, isolated, the dataset path as an argument:

    python -I scripts/track_v/truth/vocadito_eval.py label --root shared/datasets/vocadito_raw/x \
        --out shared/cache/track_v/truth/vocadito/clean.rows.json [--variant noise20|room] \
        [--overrides '{"level_db": 6}'] [--hints A1]
    python -I scripts/track_v/truth/vocadito_eval.py report \
        --rows shared/cache/track_v/truth/vocadito/clean.rows.json [--base OTHER.rows.json]

`label` labels every note twice, once from each annotator's note list (A1, A2) as hints;
the hints give the note and its pitch, the labeller gives every time. `report` prints and
writes (beside the rows, `.summary.json`):

- annotator agreement: A1 and A2 notes matched one to one (closest first, within 100 ms),
  |A1 - A2| on the matched pairs, F at 50 ms, by onset context. Neither annotator is the
  reference.
- labeller against each annotator: annotator minus landmark, signed median and MAD and
  |.| percentiles, per landmark, by context.
- hint independence: the labeller's chart time from A1's hint minus that from A2's on
  matched notes, where both are robust.
- landmark distances by context (vowel onset minus voicing start, minus steepest rise,
  minus sound start; 6 and 15 dB levels minus 10 dB).
- with --base (rows from the same hints under other settings or another recording
  condition): chart time minus the base's, per context, where the base is robust.

Contexts are the labeller's (silence, unvoiced, voiced_consonant, legato): real singing has
no phoneme truth here, so consonant classes are those the audio shows.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import numpy as np

CONTEXTS = ("silence", "unvoiced", "voiced_consonant", "legato")
MATCH_S = 0.100
F_TOL_S = 0.050


def load_notes(path: Path) -> list[tuple[float, float, float]]:
    rows = []
    with open(path, newline="") as fh:
        for r in csv.reader(fh):
            if len(r) >= 3 and r[0].strip():
                rows.append((float(r[0]), float(r[1]), float(r[2])))
    return sorted(rows)


def match(a: list[float], b: list[float], win: float) -> list[tuple[int, int]]:
    """One-to-one pairs, closest first, |a - b| <= win."""
    cand = sorted(
        (abs(x - y), i, j) for i, x in enumerate(a) for j, y in enumerate(b) if abs(x - y) <= win
    )
    used_a, used_b, out = set(), set(), []
    for _d, i, j in cand:
        if i not in used_a and j not in used_b:
            used_a.add(i)
            used_b.add(j)
            out.append((i, j))
    return sorted(out)


def stats(v) -> dict:
    v = np.asarray([e for e in v if e is not None], dtype=float)
    if len(v) == 0:
        return {"n": 0}
    a = np.abs(v)
    med = float(np.median(v))
    return {
        "n": int(len(v)),
        "median": round(med, 3),
        "mad": round(float(np.median(np.abs(v - med))), 3),
        "abs_median": round(float(np.median(a)), 3),
        "abs_p95": round(float(np.percentile(a, 95)), 3),
        "abs_p99": round(float(np.percentile(a, 99)), 3),
        **{f"within_{t}ms": round(float(np.mean(a <= t)), 4) for t in (1, 2, 3, 5, 10, 20, 50)},
    }


def variant_audio(x: np.ndarray, sr: int, variant: str, seed: int) -> np.ndarray:
    """A recording condition on top of the recording: white noise at SNR re the RMS of the
    track's loudest half of 30 ms blocks, the polarity inverted (invert), or a synthetic room (causal, direct path at lag
    0, RT60 0.6 s, DRR 8 dB)."""
    if variant == "clean":
        return x
    if variant == "invert":
        return -x
    rng = np.random.default_rng(seed)
    q = int(0.03 * sr)
    nb = len(x) // q
    blk = np.mean(x[: nb * q].reshape(nb, q) ** 2, axis=1)
    loud = float(np.mean(np.sort(blk)[nb // 2 :]))
    if variant.startswith("noise"):
        snr = float(variant[5:])
        return x + rng.normal(0, 1, len(x)) * np.sqrt(loud * 10 ** (-snr / 10))
    if variant == "room":
        from scipy.signal import fftconvolve

        from m2m import synth_vocals as sv

        if sr != sv.SR:
            raise SystemExit(f"room variant needs {sv.SR} Hz audio")
        h = sv.room_ir(rng, 0.6, 8.0)
        return fftconvolve(x, h)[: len(x)]
    raise SystemExit(f"unknown variant {variant}")


def cmd_label(args) -> None:
    import soundfile as sf

    from m2m import vocal_ref as vr

    root = Path(args.root)
    meta = {}
    with open(root / "vocadito_metadata.csv", newline="") as fh:
        for r in csv.DictReader(fh):
            meta[int(r["track_id"])] = r
    overrides = json.loads(args.overrides) if args.overrides else None
    tracks = sorted(meta) if not args.tracks else [int(t) for t in args.tracks.split(",")]
    rows = []
    for tid in tracks:
        x, sr = sf.read(root / "Audio" / f"vocadito_{tid}.wav", dtype="float64", always_2d=True)
        x = variant_audio(x.mean(axis=1), sr, args.variant, 1000 + tid)
        notes = {
            a: load_notes(root / "Annotations" / "Notes" / f"vocadito_{tid}_notes{a}.csv")
            for a in ("A1", "A2")
        }
        pairs = match([n[0] for n in notes["A1"]], [n[0] for n in notes["A2"]], MATCH_S)
        other = {"A1": {i: j for i, j in pairs}, "A2": {j: i for i, j in pairs}}
        for a in args.hints.split(","):
            hints = [
                {"onset": int(round(t * sr)), "pitch_hz": f, "idx": k}
                for k, (t, f, _d) in enumerate(notes[a])
            ]
            labs = vr.label_notes(x, sr, hints, overrides)
            for h, lb in zip(sorted(hints, key=lambda h: h["onset"]), labs, strict=True):
                k = h["idx"]
                b = "A2" if a == "A1" else "A1"
                j = other[a].get(k)
                crit = lb.get("criteria") or {}
                rows.append(
                    {
                        "track": tid,
                        "singer": meta[tid]["singer_id"],
                        "hint_from": a,
                        "idx": k,
                        "match_idx": j,
                        "t_annot": h["onset"],
                        "t_other": int(round(notes[b][j][0] * sr)) if j is not None else None,
                        "pitch_hz": h["pitch_hz"],
                        "sr": sr,
                        **{
                            f: lb.get(f)
                            for f in (
                                "chart_time",
                                "vowel_onset",
                                "voicing_start",
                                "sound_start",
                                "steepest",
                                "attack_peak",
                                "pitch_mid",
                                "context",
                                "robust",
                                "sens_ms",
                                "rise_db",
                                "marginal",
                                "recross",
                                "pre_above",
                                "bridges",
                                "why",
                            )
                        },
                        "level6": crit.get("level6"),
                        "level15": crit.get("level15"),
                    }
                )
        print(f"track {tid}: {len(notes['A1'])} A1, {len(notes['A2'])} A2, {len(pairs)} matched")
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(
            {
                "variant": args.variant,
                "overrides": overrides,
                "labeller_version": vr.LABELLER_VERSION,
                "rows": rows,
            },
            default=lambda o: o.item() if hasattr(o, "item") else str(o),
        )
    )
    print(f"wrote {out} ({len(rows)} rows)")


def _ms(a, b, sr) -> float | None:
    return None if a is None or b is None else (a - b) * 1000.0 / sr


def by_context(rows, fn) -> dict:
    out = {"all": stats([fn(r) for r in rows])}
    for c in CONTEXTS:
        out[c] = stats([fn(r) for r in rows if r.get("context") == c])
    return out


def cmd_report(args) -> None:
    doc = json.loads(Path(args.rows).read_text())
    rows = doc["rows"]
    rep: dict = {"variant": doc["variant"], "overrides": doc["overrides"]}
    a1 = [r for r in rows if r["hint_from"] == "A1"]
    a2 = [r for r in rows if r["hint_from"] == "A2"]

    # Annotator agreement (context of the matched note from A1's hint)
    n1, n2 = len(a1), len(a2)
    matched = [r for r in a1 if r["match_idx"] is not None]
    d12 = [_ms(r["t_annot"], r["t_other"], r["sr"]) for r in matched]
    within = sum(abs(d) <= F_TOL_S * 1000 for d in d12)
    rep["annotators"] = {
        "n_A1": n1,
        "n_A2": n2,
        "matched_100ms": len(matched),
        "F_50ms": round(2 * within / max(1, n1 + n2), 4),
        "A1_minus_A2": by_context(matched, lambda r: _ms(r["t_annot"], r["t_other"], r["sr"])),
    }

    # Labeller against each annotator, per landmark
    lm = ("chart_time", "vowel_onset", "voicing_start", "sound_start", "steepest", "level6")
    rep["annotator_minus_landmark"] = {
        a: {k: by_context(rs, lambda r, k=k: _ms(r["t_annot"], r.get(k), r["sr"])) for k in lm}
        for a, rs in (("A1", a1), ("A2", a2))
    }
    rep["annotator_minus_chart_time_robust"] = {
        a: by_context(
            [r for r in rs if r.get("robust")],
            lambda r: _ms(r["t_annot"], r.get("chart_time"), r["sr"]),
        )
        for a, rs in (("A1", a1), ("A2", a2))
    }

    # Robust share and the reasons a note is not robust
    def share(rs):
        out = {}
        for c in ("all", *CONTEXTS):
            sel = [r for r in rs if c == "all" or r.get("context") == c]
            out[c] = {
                "n": len(sel),
                "robust": round(float(np.mean([bool(r.get("robust")) for r in sel])), 4)
                if sel
                else None,
            }
        return out

    rep["robust_share"] = {"A1": share(a1), "A2": share(a2)}
    rep["unlabelled_why"] = {}
    for r in a1 + a2:
        if r.get("chart_time") is None:
            w = r.get("why") or ("no rise" if r.get("vowel_onset") is None else "?")
            rep["unlabelled_why"][w] = rep["unlabelled_why"].get(w, 0) + 1

    # Hint independence: the same note labelled from either annotator's hint
    key2 = {(r["track"], r["idx"]): r for r in a2}
    pairs = []
    for r in a1:
        if r["match_idx"] is None:
            continue
        s = key2.get((r["track"], r["match_idx"]))
        if s and r.get("robust") and s.get("robust"):
            pairs.append((r, s))
    rep["hint_A1_minus_hint_A2_robust"] = by_context(
        [dict(r, _d=_ms(r["chart_time"], s["chart_time"], r["sr"])) for r, s in pairs],
        lambda r: r["_d"],
    )

    # Distances between landmarks, by context (A1 hints)
    rep["landmark_distance"] = {
        name: by_context(a1, lambda r, a=a, b=b: _ms(r.get(a), r.get(b), r["sr"]))
        for name, a, b in (
            ("vowel_onset-voicing_start", "vowel_onset", "voicing_start"),
            ("vowel_onset-steepest", "vowel_onset", "steepest"),
            ("vowel_onset-sound_start", "vowel_onset", "sound_start"),
            ("level6-level10", "level6", "vowel_onset"),
            ("level15-level10", "level15", "vowel_onset"),
        )
    }

    if args.base:
        base = json.loads(Path(args.base).read_text())["rows"]
        bk = {(r["track"], r["hint_from"], r["idx"]): r for r in base}
        sel = []
        for r in rows:
            b = bk.get((r["track"], r["hint_from"], r["idx"]))
            if b and b.get("robust"):
                sel.append(
                    dict(
                        b,
                        _d=_ms(r.get("chart_time"), b["chart_time"], r["sr"]),
                        _still=bool(r.get("robust")),
                    )
                )
        rep["minus_base"] = {
            "base": args.base,
            "chart_time": by_context(sel, lambda r: r["_d"]),
            "missing": sum(r["_d"] is None for r in sel),
            "still_robust": round(float(np.mean([r["_still"] for r in sel])), 4) if sel else None,
        }

    out = Path(args.rows).with_suffix("").with_suffix(".summary.json")
    out.write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep, indent=1)[: args.print_chars])
    print(f"wrote {out}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("label")
    a.add_argument("--root", required=True)
    a.add_argument("--out", required=True)
    a.add_argument("--variant", default="clean")
    a.add_argument("--overrides", default=None)
    a.add_argument("--tracks", default=None)
    a.add_argument("--hints", default="A1,A2", help="label from these annotators' notes")
    b = sub.add_parser("report")
    b.add_argument("--rows", required=True)
    b.add_argument("--base", default=None)
    b.add_argument("--print-chars", type=int, default=4000)
    args = ap.parse_args()
    {"label": cmd_label, "report": cmd_report}[args.cmd](args)


if __name__ == "__main__":
    main()
