"""Track V truth: notes from a segmentation instead of annotations (VocalSet has none).

    python -I scripts/track_v/truth/segment_eval.py vocadito --root VOCADITO --f0 F0_DIR --out OUT
    python -I scripts/track_v/truth/segment_eval.py vocalset --root VOCALSET_FULL --f0 F0_DIR --out OUT

F0 tracks come from f0_tracks.py (pYIN). `vocadito` checks the segmentation against the two
annotators (onset F at 50 ms, and A1 against A2 for scale) and checks that a note labelled
from a segmentation hint gets the same landmarks as from an annotator's hint; `vocalset`
labels every segmented note of the song excerpts and reports how many are robust, by
context, boundary kind, singer and song, which decides whether VocalSet can extend
tier_b_vocal_construct. Rows go to OUT/<set>.rows.json and a summary to
OUT/<set>.summary.json.
"""

from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

import numpy as np

from m2m import tier_b_vocal_construct as vc
from m2m import tier_b_vocal_segment as sg
from m2m import vocal_ref as vr

SR = 44100
MS = SR / 1000.0


def _seg(x: np.ndarray, f0_path: Path) -> list[dict]:
    z = np.load(f0_path)
    hop = int(z["hop"])
    return sg.segment(z["f0"], hop, SR, sg.band_db(x, SR, hop))


def _hints(notes: list[dict]) -> list[dict]:
    return [{"onset": n["onset"], "pitch_hz": n["pitch_hz"], "key": k} for k, n in enumerate(notes)]


def _row(lab: dict, extra: dict) -> dict:
    keep = (
        "chart_time",
        "vowel_onset",
        "voicing_start",
        "sound_start",
        "steepest",
        "pitch_mid",
        "context",
        "robust",
        "sens_ms",
        "why",
    )
    return {**extra, **{k: lab.get(k) for k in keep}}


def _share(rows, key=None):
    by = collections.defaultdict(lambda: [0, 0])
    for r in rows:
        k = r[key] if key else "all"
        by[k][0] += 1
        by[k][1] += bool(r["robust"])
    return {
        str(k): {"notes": n, "robust": m, "share": round(m / n, 3)}
        for k, (n, m) in sorted(by.items(), key=str)
    }


def run_vocadito(root: Path, f0: Path, out: Path) -> dict:
    tracks = vc.read_vocadito(root)
    rows, fs, ann_ff = [], collections.defaultdict(list), []
    n_dup = 0
    pair_d = []
    for tid, tr in sorted(tracks.items()):
        fp = f0 / f"vocadito_{tid}.npz"
        if not fp.exists():
            continue
        x = vc.read_voice(tr["audio"])
        notes = _seg(x, fp)
        on_s = [n["onset"] / SR for n in notes]
        a1 = vc.load_notes(root / "Annotations" / "Notes" / f"vocadito_{tid}_notesA1.csv")
        a2 = vc.load_notes(root / "Annotations" / "Notes" / f"vocadito_{tid}_notesA2.csv")
        for name, ann in (("A1", a1), ("A2", a2)):
            fs[name].append(sg.evaluate(on_s, [a[0] for a in ann], 0.05))
        ann_ff.append(sg.evaluate([a[0] for a in a1], [a[0] for a in a2], 0.05))
        labs = vr.label_notes(x, SR, _hints(notes))
        dup = sg.duplicates(labs, SR)
        n_dup += sum(dup)
        ann_t = np.array([r["onset"] for r in tr["notes"]]) * SR
        # the same notes from the annotators' merged onsets
        ref = tr["notes"]
        ref_labs = vr.label_notes(x, SR, vc.hints_of(ref))
        pairs = dict(vc.match(on_s, [r["onset"] for r in ref], 0.05))
        for k, (n, lab) in enumerate(zip(notes, labs, strict=True)):
            if dup[k]:
                continue
            j = pairs.get(k)
            ct = lab.get("chart_time")
            near = None if ct is None else float(ann_t[np.argmin(np.abs(ann_t - ct))] - ct) / MS
            row = _row(
                lab,
                {
                    "track": tid,
                    "singer": tr["singer"],
                    "boundary": n["boundary"],
                    "matched": j is not None,
                    "hint_minus_ann_ms": None
                    if j is None
                    else round((n["onset"] / SR - ref[j]["onset"]) * 1000, 1),
                    "nearest_annotation_ms": None if near is None else round(near, 2),
                },
            )
            rows.append(row)
            if j is not None:
                rl = ref_labs[j]
                if lab.get("chart_time") is not None and rl.get("chart_time") is not None:
                    pair_d.append(
                        {
                            "d_ms": (lab["chart_time"] - rl["chart_time"]) / MS,
                            "both_robust": bool(lab["robust"] and rl["robust"]),
                            "boundary": n["boundary"],
                        }
                    )
        (out / "vocadito.rows.partial.json").write_text(json.dumps(rows, default=float))
        print(
            f"vocadito {tid}: {len(notes)} notes, {sum(r['robust'] for r in rows if r['track'] == tid)} robust",
            flush=True,
        )

    def tot(ev):
        m = sum(e["matched"] for e in ev)
        ns = sum(e["n_seg"] for e in ev)
        na = sum(e["n_ann"] for e in ev)
        return {
            "tracks": len(ev),
            "precision": round(m / max(1, ns), 3),
            "recall": round(m / max(1, na), 3),
            "f": round(2 * m / max(1, ns + na), 3),
        }

    rb = [abs(p["d_ms"]) for p in pair_d if p["both_robust"]]
    exist = {}
    for b in ("run", "step", "dip", "all"):
        sel = [r for r in rows if r["robust"] and (b == "all" or r["boundary"] == b)]
        near = [r["nearest_annotation_ms"] for r in sel if r["nearest_annotation_ms"] is not None]
        exist[b] = {
            "robust": len(sel),
            "annotation_within_50ms": round(float(np.mean([abs(v) <= 50 for v in near])), 4)
            if near
            else None,
        }
    summary = {
        "segmentation_vs_A1_at_50ms": tot(fs["A1"]),
        "segmentation_vs_A2_at_50ms": tot(fs["A2"]),
        "A1_vs_A2_at_50ms": tot(ann_ff),
        "duplicates_dropped": n_dup,
        "robust": _share(rows),
        "robust_by_boundary": _share(rows, "boundary"),
        "robust_notes_with_an_annotation_within_50ms_of_the_chart_time": exist,
        "robust_by_context": _share(rows, "context"),
        "segmented_vs_annotated_hint_both_robust": {
            "n": len(rb),
            "within_1ms": round(float(np.mean(np.array(rb) <= 1)), 4) if rb else None,
            "within_3ms": round(float(np.mean(np.array(rb) <= 3)), 4) if rb else None,
            "p95_ms": round(float(np.percentile(rb, 95)), 3) if rb else None,
        },
    }
    return {"rows": rows, "summary": summary}


def run_vocalset(root: Path, f0: Path, out: Path) -> dict:
    rows = []
    for wav in sorted(root.glob("*/excerpts/*/*.wav")):
        fp = f0 / (wav.stem + ".npz")
        if not fp.exists():
            continue
        x = vc.read_voice(wav)
        notes = _seg(x, fp)
        labs = vr.label_notes(x, SR, _hints(notes))
        dup = sg.duplicates(labs, SR)
        notes = [n for n, d in zip(notes, dup, strict=True) if not d]
        labs = [lb for lb, d in zip(labs, dup, strict=True) if not d]
        singer, song, style = wav.parent.parent.parent.name, wav.stem.split("_")[1], wav.parent.name
        for n, lab in zip(notes, labs, strict=True):
            rows.append(
                _row(
                    lab,
                    {
                        "file": wav.name,
                        "singer": singer,
                        "song": song,
                        "style": style,
                        "boundary": n["boundary"],
                        "onset_hint": n["onset"],
                    },
                )
            )
        k = sum(r["robust"] for r in rows if r["file"] == wav.name)
        print(f"{wav.name}: {len(notes)} notes, {k} robust", flush=True)
    summary = {
        "robust": _share(rows),
        "by_context": _share(rows, "context"),
        "by_boundary": _share(rows, "boundary"),
        "by_song": _share(rows, "song"),
        "by_style": _share(rows, "style"),
        "by_singer": _share(rows, "singer"),
    }
    return {"rows": rows, "summary": summary}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("set", choices=("vocadito", "vocalset"))
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--f0", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    res = (run_vocadito if a.set == "vocadito" else run_vocalset)(a.root, a.f0, a.out)
    meta = {"labeller_version": vr.LABELLER_VERSION, "segment_defaults": sg.DEFAULTS}
    (a.out / f"{a.set}.rows.json").write_text(json.dumps(res["rows"], default=float))
    (a.out / f"{a.set}.summary.json").write_text(json.dumps({**meta, **res["summary"]}, indent=1))
    json.dump(res["summary"], sys.stdout, indent=1)
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
