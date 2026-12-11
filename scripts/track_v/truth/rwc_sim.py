"""Track V truth: how well RWC-P's `truth.rwc_f0` rule can time a vocal onset (a simulation).

    python -I scripts/track_v/truth/rwc_sim.py --root VOCADITO --f0 F0_DIR \
        --rows shared/cache/track_v/truth/vocadito/clean.rows.json --out OUT.json

tier_b_rwc_p_split times a sung note by AIST's melody F0 (10 ms frames): the midpoint between
the last unvoiced and the first voiced frame of a voiced run of at least F0_MIN_RUN frames,
paired one to one with the MIDI note-on (within F0_MATCH_MS and F0_PITCH_TOL). RWC-P has no
isolated vocals, so how close that lands to the vowel onset cannot be measured there. Here
the same rule runs on isolated singing: vocadito, its annotators' notes (A1) in place of the
MIDI, pYIN at a 441-sample hop (10 ms; f0_tracks.py) in place of AIST's F0, and the
labeller's landmarks (A1 hints, notes robust()) as the reference.

pYIN is not AIST's F0, which was initialised from the vocal track and corrected by hand; its
voicing decision may sit earlier or later, so the bias measured here is pYIN's, while the
spread from the 10 ms grid (uniform over a frame: |error| up to 5 ms, 3 ms covers 60 %) is
the rule's own.

The functions are tier_b_rwc_p_split's own (voicing_onsets, match_voicing), unchanged.
"""

from __future__ import annotations

import argparse
import collections
import json
from pathlib import Path

import numpy as np

from m2m import tier_b_rwc_p_split as rw
from m2m import tier_b_vocal_construct as vc

CONTEXTS = ("silence", "unvoiced", "voiced_consonant", "legato")


def stats(v: list[float]) -> dict:
    if not v:
        return {"n": 0}
    a = np.array(v, dtype=float)
    med = float(np.median(a))
    out = {
        "n": len(a),
        "median": round(med, 3),
        "mad": round(float(np.median(np.abs(a - med))), 3),
        "abs_median": round(float(np.median(np.abs(a))), 3),
        "abs_p95": round(float(np.percentile(np.abs(a), 95)), 3),
        "abs_p99": round(float(np.percentile(np.abs(a), 99)), 3),
    }
    for t in (1, 2, 3, 5, 10, 20, 50):
        out[f"within_{t}ms"] = round(float(np.mean(np.abs(a) <= t)), 4)
    # after removing the median (a calibrated bias): the spread the rule leaves
    for t in (1, 3, 5):
        out[f"debiased_within_{t}ms"] = round(float(np.mean(np.abs(a - med) <= t)), 4)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--f0", type=Path, required=True)
    ap.add_argument("--rows", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    rows = json.loads(a.rows.read_text())["rows"]
    by = {(r["track"], r["idx"]): r for r in rows if r["hint_from"] == "A1"}
    d = collections.defaultdict(lambda: collections.defaultdict(list))
    counts = collections.Counter()
    for tid in sorted({r["track"] for r in rows}):
        fp = a.f0 / f"vocadito_{tid}.npz"
        if not fp.exists():
            continue
        z = np.load(fp)
        f0 = np.where(np.isfinite(z["f0"]), z["f0"], 0.0)
        hop, sr = int(z["hop"]), int(z["sr"])
        t = np.arange(len(f0)) * hop / sr
        p = rw._midi_pitch(f0)
        notes_a1 = vc.load_notes(a.root / "Annotations" / "Notes" / f"vocadito_{tid}_notesA1.csv")
        notes = [(on, on + dur, vc._midi(hz)) for on, hz, dur in notes_a1]
        ons = rw.voicing_onsets(t, p)
        pair = rw.match_voicing(notes, ons)
        counts["notes"] += len(notes)
        counts["paired"] += len(pair)
        for i in range(len(notes)):
            r = by.get((tid, i))
            if r is None:
                continue
            ctx = r.get("context") or "unlabelled"
            counts[f"notes:{ctx}"] += 1
            if i not in pair:
                continue
            counts[f"paired:{ctx}"] += 1
            if not r.get("robust"):
                continue
            t_f0 = ons[pair[i]][0] * 1000.0
            for k in ("vowel_onset", "voicing_start", "chart_time", "sound_start"):
                if r.get(k) is not None:
                    e = t_f0 - r[k] / r["sr"] * 1000.0
                    d[k][ctx].append(e)
                    d[k]["all"].append(e)
            d["annotator_A1"][ctx].append(t_f0 - r["t_annot"] / r["sr"] * 1000.0)
            d["annotator_A1"]["all"].append(t_f0 - r["t_annot"] / r["sr"] * 1000.0)
    out = {
        "what": "F0 voicing onset (tier_b_rwc_p_split rule on pYIN, 10 ms) minus the landmark, "
        "notes robust under vocal_ref (A1 hints), ms",
        "counts": dict(sorted(counts.items())),
        "minus": {k: {c: stats(v) for c, v in sorted(by_c.items())} for k, by_c in d.items()},
    }
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(out, indent=1))
    for k in ("vowel_onset", "voicing_start"):
        print(k, json.dumps(out["minus"].get(k, {}).get("all")))
    print(out["counts"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
