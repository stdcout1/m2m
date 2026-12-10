"""Track E, version 2 task 1: end accuracy of m2m.ring's ring-out lengths (crash, ride, open hi-hat).

    python scripts/track_e/ring_bench.py --dataset tier_a_ring --work WORK --out RESULT.json
    python scripts/track_e/ring_bench.py --dataset tier_b_slakh_test_split --work WORK --out R.json

Truth, per ringing hit (a crash, ride or open hi-hat; the truth's `cymbal` and `hihat` events):
- tier_a_ring (m2m.synth_ring): exact by construction: the envelope's 20 dB point, a choke's,
  or the next hit of the same piece (case.json `rings`).
- tier_b_egmd_mix, tier_b_slakh_split, tier_b_slakh_test_split: the true drum stem (clean
  audio, case/stems/drums.flac) gives each ring-out by m2m.ring's own rules (raw, no bias
  removed), at the true hits, with the true pieces from the MIDI for the next-hit rule (crash 1,
  crash 2, splash, china, ride, hi-hat), so a ride tap does not end a crash's ring. A hit with
  no ring of at least min_ms (a closed hi-hat) has none. E-GMD's TD-17 numbers and Slakh's
  General MIDI numbers name the pieces (PIECES_*); the MIDI notes are attached to the truth
  events by the one offset that pairs most of them (1 ms bins), within 3 ms.
  BabySlakh (tier_b_slakh_split) is band-limited at 8 kHz: its cymbal band is mostly empty.

Both classes are scored: the cymbal (on by default in m2m.ring) and the hi-hat (opt-in, as
with `classes: [cymbal, hihat]`).

Estimates (variants):
- `clean_class`: the true hits on the clean stem with the classes only (what the lattice
  knows): the error of naming classes, not pieces. Truth on tier_a_ring only is exact: there
  this variant is also the rules' own error.
- `sep_class`: the true hits on the separated drum stem (BS-RoFormer, from WORK): adds the
  separation.
- `detected`: the lattice's cymbal and hihat events in WORK on the separated stem: adds the
  drum detector (its times, classes, misses and false hits). The full pipeline.
Ends are raw, or with the calibrated end bias removed (`--bias`, the lattice's).

Scores (per variant; also per class and per true end rule): estimates are paired with truth
hits one to one per class within 50 ms (metrics._match). recall: ringing truth hits whose
paired estimate has a length; precision: estimated lengths whose hit pairs with a ringing
truth hit; for pairs with both: end_within_{5,10,20,50,100}ms, |end error| median and p95,
signed median (estimate minus truth). A truth ring counts if it reaches m2m.ring's minimum
length for its class (150 ms; the hi-hat 300 ms), as the estimates do.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from m2m import egmd, ring  # noqa: E402
from m2m.audio import read_pcm16  # noqa: E402
from m2m.jsonio import read_json, utc_now, write_json  # noqa: E402
from m2m.metrics import _match  # noqa: E402
from m2m.paths import shared_dir  # noqa: E402

TOLS = (5, 10, 20, 50, 100)
PAIR_MS = 50.0
CLASSES = ("cymbal", "hihat")
# MIDI note -> piece (the next-hit rule's unit). E-GMD: Roland TD-17 (bow/edge of a pad).
PIECES_EGMD = {
    49: "crash1",
    55: "crash1",
    57: "crash2",
    52: "crash2",
    51: "ride",
    59: "ride",
    53: "ride",
    46: "hihat",
    26: "hihat",
    42: "hihat",
    22: "hihat",
    44: "hihat",
}
PIECES_GM = {
    49: "crash1",
    57: "crash2",
    55: "splash",
    52: "china",
    51: "ride",
    59: "ride",
    53: "ride",
    46: "hihat",
    42: "hihat",
    44: "hihat",
}
# open hi-hat notes: the only hi-hats that ring in the truth (the human: crash, ride and open
# hi-hat ring-outs hold; a closed hi-hat is a tap)
OPEN_HH = {46, 26}
CLASS_OF = {
    p: ("hihat" if p == "hihat" else "cymbal")
    for p in set(PIECES_GM.values()) | set(PIECES_EGMD.values())
}


def mono(path: Path) -> tuple[np.ndarray, int]:
    pcm, sr = read_pcm16(path)
    return pcm.astype(np.float64).mean(axis=1) / 32768.0, sr


def midi_hits(case_dir: Path, dataset: str, shared: Path) -> list[tuple[float, int]] | None:
    """(seconds in the source, MIDI note) of the drum part's notes, or None."""
    cj = read_json(case_dir / "case.json")
    if dataset == "tier_b_egmd_mix":
        f = shared / "datasets" / "egmd_subset" / "files" / cj["egmd"]["midi_filename"]
    else:
        stem = next(s["stem"] for s in cj["stems"] if s["part"] == "drums")
        if dataset == "tier_b_slakh_split":
            f = shared / "datasets" / "babyslakh_16k" / case_dir.name / "MIDI" / f"{stem}.mid"
        else:
            base = shared / "datasets" / "slakh2100_redux_test_raw" / "slakh2100_flac_redux"
            f = next(base.glob(f"*/{case_dir.name}/MIDI/{stem}.mid"))
    if not f.exists():
        return None
    m = egmd.read_midi(f)
    whole = f.parent.parent / "all_src.mid"
    if whole.exists():  # Slakh: the song's tempo map (a stem's file may lack it)
        w = egmd.read_midi(whole)
        if w["ticks_per_beat"] == m["ticks_per_beat"]:
            m["tempos"] = w["tempos"]
    to_s = egmd.tick_to_seconds(m)
    return [(to_s(t), n) for t, n, _v in m["notes"]]


def truth_pieces(
    truth: dict, notes: list[tuple[float, int]], pieces_of: dict, sr: int
) -> list[tuple[int, str, str]]:
    """(sample, class, piece) of the truth's cymbal and hihat events, each named by the MIDI
    note it pairs with (one offset for the file, within 3 ms); events with no pair dropped. A
    closed hi-hat's piece is "hihat_closed": the hi-hat for the next-hit rule, but no ring."""
    ev = sorted(
        (e["sample"], e["class"])
        for e in truth["events"]
        if e["stem"] == "drums" and e["class"] in CLASSES
    )
    mn = [(t * sr, pieces_of[n], n) for t, n in notes if n in pieces_of]
    if not ev or not mn:
        return []
    diffs: Counter = Counter()
    ms = sr / 1000.0
    for c in CLASSES:
        a = np.array([s for s, cc in ev if cc == c], dtype=float)
        b = np.array([m for m, p, _n in mn if CLASS_OF[p] == c], dtype=float)
        if len(a) and len(b):
            diffs.update(np.round((a[:, None] - b[None, :]).ravel() / ms).astype(int).tolist())
    off = diffs.most_common(1)[0][0] * ms
    out = []
    for s, c in ev:
        best = [
            (abs(s - (m + off)), p, n)
            for m, p, n in mn
            if CLASS_OF[p] == c and abs(s - (m + off)) <= 3 * ms
        ]
        for _d, p, n in sorted(best):
            out.append((s, c, p if p != "hihat" or n in OPEN_HH else "hihat_closed"))
    # a merged truth event may name two pieces (a crash and a ride together): keep both
    out = sorted(set(out))
    # hi-hat pedal notes are no truth event (a quiet chick) but close an open hi-hat: they
    # end its ring as hits of its piece (class "pedal": never scored)
    pedal = [round(m + off) for m, _p, n in mn if n == 44]
    return out + [(s, "pedal", "hihat") for s in pedal]


def rings_of(
    hits: list[tuple[int, str]], x: np.ndarray, sr: int, cfg: dict, pieces=None, biases=None
) -> dict:
    """{(sample, class): (end, rule)} of the hits with a ring (the longest per hit)."""
    got = ring.lengths(hits, x, sr, len(x), cfg, biases, pieces)
    out: dict = {}
    for (s, c), (length, rule) in zip(hits, got, strict=True):
        if length is None:
            continue
        if (s, c) not in out or s + length > out[(s, c)][0]:
            out[(s, c)] = (s + length, rule)
    return out


def score(pairs_all: list[dict]) -> dict:
    """pairs_all: per truth or estimate hit: {"t_end", "t_rule", "e_end", "e_rule", "class", "sr"}."""
    truth_rings = [p for p in pairs_all if p.get("t_end") is not None]
    est_lengths = [p for p in pairs_all if p.get("e_end") is not None]
    both = [p for p in truth_rings if p.get("e_end") is not None]
    out = {
        "n_truth_rings": len(truth_rings),
        "n_est_lengths": len(est_lengths),
        "recall": round(len(both) / len(truth_rings), 4) if truth_rings else None,
        "precision": round(len(both) / len(est_lengths), 4) if est_lengths else None,
        "n_pairs": len(both),
    }
    if both:
        err = np.array([(p["e_end"] - p["t_end"]) * 1000.0 / p["sr"] for p in both])
        out.update({f"end_within_{t}ms": round(float(np.mean(np.abs(err) <= t)), 4) for t in TOLS})
        out["end_err_ms_median"] = round(float(np.median(np.abs(err))), 1)
        out["end_err_ms_p95"] = round(float(np.percentile(np.abs(err), 95)), 1)
        out["end_err_ms_signed_median"] = round(float(np.median(err)), 1)
    return out


def summarize(rows: list[dict]) -> dict:
    res = score(rows)
    res["by_class"] = {c: score([r for r in rows if r["class"] == c]) for c in CLASSES}
    rules = sorted({r["t_rule"] for r in rows if r.get("t_rule")})
    res["by_truth_rule"] = {k: score([r for r in rows if r.get("t_rule") == k]) for k in rules}
    pieces = sorted({r["t_piece"] for r in rows if r.get("t_piece")})
    res["by_truth_piece"] = {k: score([r for r in rows if r.get("t_piece") == k]) for k in pieces}
    return res


def pair(truth: dict, est: dict, sr: int) -> list[dict]:
    """truth, est: {(sample, class): (end or None, rule, piece)}: one row per truth hit and per
    unpaired estimate, paired per class within PAIR_MS."""
    rows = []
    for c in CLASSES:
        tk = sorted(k for k in truth if k[1] == c)
        ek = sorted(k for k in est if k[1] == c)
        m = (
            _match(
                np.array([k[0] for k in tk], dtype=float),
                np.array([k[0] for k in ek], dtype=float),
                sr,
                PAIR_MS,
            )
            if tk and ek
            else []
        )
        used_t, used_e = set(), set()
        for i, j in m:
            used_t.add(i)
            used_e.add(j)
            te, tr, tp = truth[tk[i]]
            ee, er, _ = est[ek[j]]
            rows.append(
                {
                    "class": c,
                    "sr": sr,
                    "t_end": te,
                    "t_rule": tr,
                    "t_piece": tp,
                    "e_end": ee,
                    "e_rule": er,
                }
            )
        for i, k in enumerate(tk):
            if i not in used_t:
                te, tr, tp = truth[k]
                rows.append(
                    {"class": c, "sr": sr, "t_end": te, "t_rule": tr, "t_piece": tp, "e_end": None}
                )
        for j, k in enumerate(ek):
            if j not in used_e:
                ee, er, _ = est[k]
                rows.append({"class": c, "sr": sr, "t_end": None, "e_end": ee, "e_rule": er})
    return rows


def work_items(work: Path, dataset: str) -> dict[str, Path]:
    """case id -> the work song dir of its flac item (else any variant)."""
    out: dict[str, tuple[int, Path]] = {}
    for d in sorted(work.iterdir()):
        if not (d / "run.json").exists():
            continue
        src = read_json(d / "run.json")["source"]
        if f"/{dataset}/" not in "/" + src:
            continue
        case = src.split("/")[-2]
        rank = 0 if src.endswith("mix.flac") else 1
        if case not in out or rank < out[case][0]:
            out[case] = (rank, d)
    return {k: v[1] for k, v in out.items()}


def git_sha() -> str:
    r = subprocess.run(
        ["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True, text=True
    )
    d = subprocess.run(
        ["git", "-C", str(ROOT), "status", "--porcelain", "--untracked-files=no"],
        capture_output=True,
        text=True,
    )
    return r.stdout.strip() + ("-dirty" if d.stdout.strip() else "")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--dataset", required=True)
    ap.add_argument(
        "--work", required=True, help="work directory with the separations and lattices"
    )
    ap.add_argument("--shared", default=str(shared_dir()))
    ap.add_argument("--cases", nargs="*")
    ap.add_argument("--bias", action="store_true", help="remove the calibrated end bias")
    ap.add_argument("--settings", default="{}", help="m2m.ring settings (JSON) for the estimates")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    import json

    shared = Path(a.shared)
    git = git_sha()
    ds_dir = shared / "datasets" / a.dataset
    cfg = ring.settings(json.loads(a.settings))
    truth_cfg = ring.settings({})
    biases = ring.end_biases()["by_class"] if a.bias else None
    items = work_items(Path(a.work), a.dataset)
    rows: dict[str, list[dict]] = defaultdict(list)
    per_case = {}
    for case in sorted(items):
        if a.cases and case not in a.cases:
            continue
        cdir = ds_dir / case
        t = read_json(cdir / "truth.chart.json")
        sr = t["audio"]["sample_rate"]
        clean, _ = mono(cdir / "stems" / "drums.flac")
        w = items[case]
        sep_path = w / "10_stems" / "bs_roformer_sw" / "drums.flac"
        if not sep_path.exists():
            print(f"{case}: no separated drum stem in {w}", flush=True)
            continue
        sep, _ = mono(sep_path)
        if a.dataset == "tier_a_ring":
            cj = read_json(cdir / "case.json")
            hits = sorted(
                {
                    (e["sample"], e["class"])
                    for e in t["events"]
                    if e["stem"] == "drums" and e["class"] in CLASSES
                }
            )
            truth = {k: (None, None, None) for k in hits}
            for g in cj["rings"]:
                k = (g["sample"], g["class"])
                if g["end_sample"] - g["sample"] < ring.min_ms(truth_cfg, g["class"]) * sr / 1000.0:
                    continue
                if truth[k][0] is None or g["end_sample"] > truth[k][0]:
                    truth[k] = (g["end_sample"], g["end_rule"], g["piece"])
        else:
            notes = midi_hits(cdir, a.dataset, shared)
            pieces_of = PIECES_EGMD if a.dataset == "tier_b_egmd_mix" else PIECES_GM
            tp = truth_pieces(t, notes or [], pieces_of, sr)
            hits = sorted({(s, c) for s, c, _p in tp if c != "pedal"})
            # a pedal hit has no band of its own (no ring); it only ends the hi-hat's
            tcfg = {**truth_cfg, "bands_hz": {**truth_cfg["bands_hz"]}}
            unit = [("hihat" if p == "hihat_closed" else p) for _s, _c, p in tp]
            tr = ring.lengths([(s, c) for s, c, _p in tp], clean, sr, len(clean), tcfg, None, unit)
            truth = {k: (None, None, None) for k in hits}
            for (s, c, p), (length, rule) in zip(tp, tr, strict=True):
                if (
                    c != "pedal"
                    and p != "hihat_closed"
                    and length is not None
                    and (truth[(s, c)][0] is None or s + length > truth[(s, c)][0])
                ):
                    truth[(s, c)] = (s + length, rule, p)
            for s, c, p in tp:  # closed hi-hats: no ring, named for the false-length counts
                if p == "hihat_closed" and truth.get((s, c), (1,))[0] is None:
                    truth[(s, c)] = (None, None, p)
            # the piece of a hit without a ring: for the by-piece counts of false lengths
        ests = {
            "clean_class": rings_of(hits, clean, sr, cfg, None, biases),
            "sep_class": rings_of(hits, sep, sr, cfg, None, biases),
        }
        det = sorted(
            {
                (e["sample"], e["class"])
                for e in read_json(w / "35_lattice" / "events.json")
                if e["stem"] == "drums" and e["class"] in CLASSES
            }
        )
        ests["detected"] = rings_of(det, sep, sr, cfg, None, biases)
        est_all = {"clean_class": hits, "sep_class": hits, "detected": det}
        per_case[case] = {
            "work": str(w.relative_to(shared)),
            "n_truth_rings": sum(1 for v in truth.values() if v[0] is not None),
        }
        for var, e in ests.items():
            full = {
                k: (e[k][0], e[k][1], None) if k in e else (None, None, None) for k in est_all[var]
            }
            r = pair(truth, {k: v for k, v in full.items()}, sr)
            rows[var] += [{**x, "case": case} for x in r]
            per_case[case][var] = score(r)
        print(
            case,
            {
                v: (per_case[case][v]["recall"], per_case[case][v].get("end_within_100ms"))
                for v in ests
            },
            flush=True,
        )
    res = {
        "created_utc": utc_now(),
        "git": git,
        "dataset": a.dataset,
        "ring_version": ring.VERSION,
        "settings": cfg,
        "end_bias_removed": biases,
        "variants": {v: summarize(r) for v, r in rows.items()},
        "cases": per_case,
    }
    write_json(Path(a.out), res)
    for v, s in res["variants"].items():
        print(v, {k: s[k] for k in s if not k.startswith("by_")})


if __name__ == "__main__":
    main()
