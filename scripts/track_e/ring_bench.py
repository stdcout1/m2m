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

- tier_b_rock, tier_b_rock_live (track B's GigaMIDI renders) and tier_b_rwc_p_split: the
  truth names classes only; scripts/track_e/cymbal_pieces.py gives each truth event its General
  MIDI note again (shared/cache/track_e/v3/pieces/<dataset>.json), by its note-on. The renders'
  true drum stems give ring-outs as for Slakh. RWC-P has no stems: its crashes and rides are
  known (the aligned MIDI, DTW-timed), their ends are not, so it is scored on which hits hold.

Both classes are scored: the cymbal (on by default in m2m.ring) and the hi-hat (opt-in, as
with `classes: [cymbal, hihat]`).

Crashes only (version 3, the human's "Crashes only"): `crash` in the result scores the cymbal
lengths against the crash rings alone. A crash hold is a truth crash (crash 1 and 2, splash,
china) whose ring reaches 150 ms (on RWC-P, every crash hit); crash_recall and
crash_precision pair estimated cymbal lengths with them; ends as above on those pairs;
ride_holds_per_min counts estimated lengths paired with a ride hit, hihat_holds_per_min those
at a truth hi-hat hit (an estimate of the class cymbal within 50 ms of one, unpaired among the
cymbals), other_holds_per_min every estimated length that is no crash hold, over the minutes
of audio scored. crash_recall_accent and crash_recall_run split the recall: a crash with at
most two other truth cymbal hits within 1 s either side is an accent; one with more is in a
run (a crash ridden like a ride, or struck among ride taps). long_holds_per_min counts
estimated lengths of 4 s or more and est_length_ms_max gives the longest; end_late_1s is the
share of paired crash holds whose estimated end is over 1 s after the true one. The true ends
come from the same fade rule on the whole kit's stem, so a ring that a hi-hat or ride pattern
keeps from fading is long in the truth too: long_holds_per_min sees it, the end scores do not.
So on B's renders (rock, rock played live) a true crash ring also ends where the crash note
alone is 20 dB under its peak (`--truth-bound iso`, the default; scripts/track_e/crash_iso.py
renders each crash note alone with the builder's SoundFont), or where it stops sounding at all
(`sample`: the sample's own length, or note-off plus release); `none` keeps the fade alone.
E-GMD, the Slakh test split and RWC-P keep fade-based ends (RWC-P has none): there is no
rendering to bound them. true_length_ms_median and _max and true_over_{2,3,4}s describe the
true crash rings (what a cap would cut). `--dump FILE` writes every scored row.

Names (m2m.ring 0.4.0, the human's "Long notes, ride stays"): `crash.names` scores the name
m2m.ring gives each cymbal hit (crash or ride) against the truth's piece, on every true crash
or ride hit paired with a named estimate, whether it rings or not: crash and ride recall and
precision, and a true crash's recall as an accent or in a run apart (as above).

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
CRASH = {"crash", "crash1", "crash2", "splash", "china"}
PIECE_SETS = (
    "tier_b_rock",
    "tier_b_rock_live",
    "tier_b_rwc_p_split",
    # held out (version 5): no cue of m2m.ring was read off them
    "tier_b_pop",
    "tier_b_electronic",
    "tier_b_rap",
)
# a truth crash with more than RUN_MAX other truth cymbal hits within RUN_S either side is in a
# run (a crash ridden like a ride, or struck among ride taps); otherwise it is an accent
RUN_S, RUN_MAX = 1.0, 2
LONG_MS = 4000.0  # an estimated length this long is counted (long_holds_per_min)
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


def truth_pieces_raw(truth: dict, named: dict) -> list[tuple[int, str, str]]:
    """As truth_pieces, for a set whose truth events carry their note-on (raw_sample) and whose
    notes cymbal_pieces.py found again (named: its record for the case)."""
    out = set()
    for e in truth["events"]:
        for n in named["events"].get(e["id"], ()):
            p = PIECES_GM.get(n)
            if p is None or CLASS_OF[p] != e["class"]:
                continue
            out.add(
                (e["sample"], e["class"], p if p != "hihat" or n in OPEN_HH else "hihat_closed")
            )
    return sorted(out) + [(s, "pedal", "hihat") for s in named["pedal"]]


def rings_of(
    hits: list[tuple[int, str]],
    x: np.ndarray,
    sr: int,
    cfg: dict,
    pieces=None,
    biases=None,
    kicks=None,
) -> dict:
    """({(sample, class): (end, rule)} of the hits with a ring (the longest per hit),
    {(sample, class): crash or ride} of the cymbal hits m2m.ring names)."""
    info: dict = {}
    got = ring.lengths(hits, x, sr, len(x), cfg, biases, pieces, kicks, info)
    out: dict = {}
    for (s, c), (length, rule) in zip(hits, got, strict=True):
        if length is None:
            continue
        if (s, c) not in out or s + length > out[(s, c)][0]:
            out[(s, c)] = (s + length, rule)
    kinds = {hits[i]: cue["kind"] for i, cue in info.get("crash", {}).items() if cue is not None}
    return out, kinds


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
        out["end_late_1s"] = round(float(np.mean(err > 1000.0)), 4)
    return out


def crash_score(rows: list[dict], minutes: float, has_ends: bool) -> dict:
    """Cymbal lengths against the crash holds (module docstring)."""
    cy = [r for r in rows if r["class"] == "cymbal"]

    def is_hold(r):
        return r.get("t_piece") in CRASH and (r.get("t_end") is not None or not has_ends)

    holds = [r for r in cy if is_hold(r)]
    est = [r for r in cy if r.get("e_end") is not None]
    both = [r for r in holds if r.get("e_end") is not None]
    accent = [r for r in holds if r.get("t_run", 0) <= RUN_MAX]
    run = [r for r in holds if r.get("t_run", 0) > RUN_MAX]
    out = {
        "n_crash_holds": len(holds),
        "n_est_lengths": len(est),
        "crash_recall": round(len(both) / len(holds), 4) if holds else None,
        "n_accent_crashes": len(accent),
        "crash_recall_accent": (
            round(sum(r.get("e_end") is not None for r in accent) / len(accent), 4)
            if accent
            else None
        ),
        "n_run_crashes": len(run),
        "crash_recall_run": (
            round(sum(r.get("e_end") is not None for r in run) / len(run), 4) if run else None
        ),
        "crash_precision": round(len(both) / len(est), 4) if est else None,
        "minutes": round(minutes, 2),
        "ride_holds_per_min": round(sum(r.get("t_piece") == "ride" for r in est) / minutes, 3),
        "hihat_holds_per_min": round(sum(r.get("x_hihat", False) for r in est) / minutes, 3),
        "other_holds_per_min": round((len(est) - len(both)) / minutes, 3),
        "crash_holds_per_min": round(len(holds) / minutes, 3),
    }
    if has_ends and both:
        err = np.array([(r["e_end"] - r["t_end"]) * 1000.0 / r["sr"] for r in both])
        out.update({f"end_within_{t}ms": round(float(np.mean(np.abs(err) <= t)), 4) for t in TOLS})
        out["end_err_ms_median"] = round(float(np.median(np.abs(err))), 1)
        out["end_err_ms_p95"] = round(float(np.percentile(np.abs(err), 95)), 1)
        out["end_err_ms_signed_median"] = round(float(np.median(err)), 1)
        out["end_late_1s"] = round(float(np.mean(err > 1000.0)), 4)
    ends = [r for r in holds if r.get("t_end") is not None and "t_start" in r]
    if has_ends and ends:
        tl = np.array([(r["t_end"] - r["t_start"]) * 1000.0 / r["sr"] for r in ends])
        out["true_length_ms_median"] = round(float(np.median(tl)), 1)
        out["true_length_ms_max"] = round(float(tl.max()), 1)
        out.update(
            {f"true_over_{k}s": round(float(np.mean(tl > k * 1000.0)), 4) for k in (2, 3, 4)}
        )
    if est:
        ln = np.array(
            [(r["e_end"] - r["e_start"]) * 1000.0 / r["sr"] for r in est if "e_start" in r]
        )
        false = [r for r in est if not is_hold(r) and "e_start" in r]
        fl = np.array([(r["e_end"] - r["e_start"]) * 1000.0 / r["sr"] for r in false])
        out["est_length_ms_median"] = round(float(np.median(ln)), 1) if len(ln) else None
        out["est_length_ms_max"] = round(float(ln.max()), 1) if len(ln) else None
        out["long_holds_per_min"] = round(float(np.sum(ln >= LONG_MS)) / minutes, 3)
        out["false_length_ms_median"] = round(float(np.median(fl)), 1) if len(fl) else None
    out["names"] = name_score(cy)
    return out


def name_score(cy: list[dict]) -> dict | None:
    """m2m.ring's name of each cymbal hit (crash or ride, 0.4.0) against the truth's piece, on
    the true cymbal hits paired with a named estimate: crash and ride recall and precision, a
    true crash as an accent or in a run apart (t_run, RUN_MAX). None: no names (crash: null)."""
    named = [
        r
        for r in cy
        if r.get("e_kind") is not None
        and r.get("t_start") is not None
        and (r.get("t_piece") in CRASH or r.get("t_piece") == "ride")
    ]
    if not named:
        return None

    def truth_kind(r):
        return "crash" if r["t_piece"] in CRASH else "ride"

    out: dict = {"n_named": len(named)}
    for k in ("crash", "ride"):
        t = [r for r in named if truth_kind(r) == k]
        e = [r for r in named if r["e_kind"] == k]
        both = sum(1 for r in t if r["e_kind"] == k)
        out[f"n_true_{k}"] = len(t)
        out[f"{k}_recall"] = round(both / len(t), 4) if t else None
        out[f"{k}_precision"] = round(both / len(e), 4) if e else None
    for part, sel in (("accent", lambda r: r.get("t_run", 0) <= RUN_MAX), ("run", None)):
        t = [
            r
            for r in named
            if truth_kind(r) == "crash" and (sel(r) if sel else r.get("t_run", 0) > RUN_MAX)
        ]
        out[f"n_true_crash_{part}"] = len(t)
        out[f"crash_recall_{part}"] = (
            round(sum(r["e_kind"] == "crash" for r in t) / len(t), 4) if t else None
        )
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
            ee, er, ekind = est[ek[j]]
            rows.append(
                {
                    "class": c,
                    "sr": sr,
                    "t_end": te,
                    "t_rule": tr,
                    "t_piece": tp,
                    "e_end": ee,
                    "e_rule": er,
                    "e_kind": ekind,
                    "e_start": ek[j][0],
                    "t_start": tk[i][0],
                }
            )
        for i, k in enumerate(tk):
            if i not in used_t:
                te, tr, tp = truth[k]
                rows.append(
                    {
                        "class": c,
                        "sr": sr,
                        "t_end": te,
                        "t_rule": tr,
                        "t_piece": tp,
                        "e_end": None,
                        "t_start": k[0],
                    }
                )
        other = np.array(sorted(k[0] for k in truth if k[1] != c), dtype=float)
        for j, k in enumerate(ek):
            if j not in used_e:
                ee, er, ekind = est[k]
                x_other = (
                    bool(len(other)) and float(np.min(np.abs(other - k[0]))) <= PAIR_MS * sr / 1000
                )
                rows.append(
                    {
                        "class": c,
                        "sr": sr,
                        "t_end": None,
                        "e_end": ee,
                        "e_rule": er,
                        "e_kind": ekind,
                        "e_start": k[0],
                        "x_hihat": x_other and c == "cymbal",
                    }
                )
    return rows


def crash_bounds(truth: dict, iso_case: dict, how: str, sr: int) -> dict[int, int]:
    """{truth sample: the latest true end} of the crash events crash_iso.py rendered alone:
    the note-on plus the crash's own ring (iso) or its sounding length (sample)."""
    key = "iso_ms" if how == "iso" else "sample_ms"
    out: dict[int, int] = {}
    for e in truth["events"]:
        r = iso_case.get(e["id"])
        if r is None or r.get(key) is None:
            continue
        end = int(e["raw_sample"]) + int(round(r[key] * sr / 1000.0))
        out[e["sample"]] = max(out.get(e["sample"], 0), end)
    return out


def true_rings(
    dataset: str,
    cdir: Path,
    t: dict,
    clean: np.ndarray | None,
    shared: Path,
    named_case: dict | None,
    iso_case: dict,
    truth_bound: str,
    truth_cfg: dict,
) -> tuple[list[tuple[int, str]], dict[tuple[int, str], tuple]]:
    """The truth's cymbal and hi-hat hits (sample, class), sorted, and per hit (end sample or
    None, end rule, piece): one record per hit, a ringing crash first (module docstring). The
    rings are m2m.ring's fade and choke rules on the true drum stem `clean` (`truth_cfg`), the
    truth's pieces ending them; a crash's bounded by the note alone on B's renders (`iso_case`,
    crash_iso.py); None on a set without a true stem. scripts/track_e/ring_truth.py writes the
    crash rings beside the truth for m2m bench's split hold metrics."""
    sr = t["audio"]["sample_rate"]
    found: dict = defaultdict(list)  # (sample, class) -> [(piece, end, rule)]
    if dataset == "tier_a_ring":
        cj = read_json(cdir / "case.json")
        hits = sorted(
            {
                (e["sample"], e["class"])
                for e in t["events"]
                if e["stem"] == "drums" and e["class"] in CLASSES
            }
        )
        for g in cj["rings"]:
            k = (g["sample"], g["class"])
            long = g["end_sample"] - g["sample"] >= ring.min_ms(truth_cfg, g["class"]) * sr / 1000.0
            found[k].append((g["piece"], g["end_sample"] if long else None, g["end_rule"]))
    else:
        if named_case is not None:
            tp = truth_pieces_raw(t, named_case)
        else:
            notes = midi_hits(cdir, dataset, shared)
            pieces_of = PIECES_EGMD if dataset == "tier_b_egmd_mix" else PIECES_GM
            tp = truth_pieces(t, notes or [], pieces_of, sr)
        hits = sorted({(s, c) for s, c, _p in tp if c != "pedal"})
        # a pedal hit has no band of its own (no ring); it only ends the hi-hat's
        unit = [("hihat" if p == "hihat_closed" else p) for _s, _c, p in tp]
        if clean is not None:
            tr = ring.lengths(
                [(s, c) for s, c, _p in tp], clean, sr, len(clean), truth_cfg, None, unit
            )
        else:  # no true stem (RWC-P): the pieces are known, the ends are not
            tr = [(None, None)] * len(tp)
        bound = crash_bounds(t, iso_case, truth_bound, sr)
        for (s, c, p), (length, rule) in zip(tp, tr, strict=True):
            if c == "pedal":
                continue
            if length is not None and p in CRASH and s in bound and s + length > bound[s]:
                length, rule = bound[s] - s, "alone"
                if length * 1000.0 / sr < ring.min_ms(truth_cfg, c):
                    length = None
            ok = p != "hihat_closed" and length is not None
            found[(s, c)].append((p, s + length if ok else None, rule if ok else None))
    return hits, truth_records(hits, found)


def truth_records(hits: list[tuple[int, str]], found: dict) -> dict[tuple[int, str], tuple]:
    """One truth record per hit, from found: {(sample, class): [(piece, end, rule)]}: a ringing
    crash first (a crash struck with a ride is a crash), then the longest ring; a hit without a
    ring keeps its piece (crash first)."""
    truth = {}
    for k in hits:
        got = found.get(k, [])
        ringing = [g for g in got if g[1] is not None]
        crash_r = [g for g in ringing if g[0] in CRASH]
        if crash_r or ringing:
            pc, e_, r_ = max(crash_r or ringing, key=lambda g: g[1])
            truth[k] = (e_, r_, pc)
        else:
            pcs = [g[0] for g in got]
            pc = next((q for q in pcs if q in CRASH), pcs[0] if pcs else None)
            truth[k] = (None, None, pc)
    return truth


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
    ap.add_argument(
        "--truth-bound",
        choices=("iso", "sample", "none"),
        default="iso",
        help="bound a true crash ring by the crash note alone (crash_iso.py; B's renders only)",
    )
    ap.add_argument(
        "--stems",
        default="bs_roformer_sw",
        help="the stems backend whose drum stem is measured (oracle: the true stems)",
    )
    ap.add_argument("--out", required=True)
    ap.add_argument("--dump", help="also write every scored row (JSON) here")
    a = ap.parse_args()
    import json

    shared = Path(a.shared)
    git = git_sha()
    ds_dir = shared / "datasets" / a.dataset
    cfg = ring.settings(json.loads(a.settings))
    # the truth's own pieces end its rings (no crash cues: the MIDI names the crash)
    truth_cfg = ring.settings({"crash": None, "plateau": None, "max_ms": None})
    biases = ring.end_biases()["by_class"] if a.bias else None
    items = work_items(Path(a.work), a.dataset)
    named = (
        read_json(shared / "cache" / "track_e" / "v3" / "pieces" / f"{a.dataset}.json")
        if a.dataset in PIECE_SETS
        else None
    )
    iso_path = shared / "cache" / "track_e" / "v31" / "iso" / f"{a.dataset}.json"
    iso = read_json(iso_path) if a.truth_bound != "none" and iso_path.exists() else None
    rows: dict[str, list[dict]] = defaultdict(list)
    per_case = {}
    minutes = 0.0
    has_ends = True
    for case in sorted(items):
        if a.cases and case not in a.cases:
            continue
        cdir = ds_dir / case
        t = read_json(cdir / "truth.chart.json")
        sr = t["audio"]["sample_rate"]
        clean_path = cdir / "stems" / "drums.flac"
        clean = mono(clean_path)[0] if clean_path.exists() else None
        has_ends = has_ends and clean is not None
        w = items[case]
        sep_path = w / "10_stems" / a.stems / "drums.flac"
        if not sep_path.exists():
            print(f"{case}: no separated drum stem in {w}", flush=True)
            continue
        sep, _ = mono(sep_path)
        hits, truth = true_rings(
            a.dataset,
            cdir,
            t,
            clean,
            shared,
            named[case] if named is not None else None,
            (iso or {}).get(case, {}),
            a.truth_bound,
            truth_cfg,
        )
        lattice_ev = read_json(w / "35_lattice" / "events.json")
        det = sorted(
            {
                (e["sample"], e["class"])
                for e in lattice_ev
                if e["stem"] == "drums" and e["class"] in CLASSES
            }
        )
        det_kicks = sorted(
            {e["sample"] for e in lattice_ev if e["stem"] == "drums" and e["class"] == "kick"}
        )
        true_kicks = sorted(
            {e["sample"] for e in t["events"] if e["stem"] == "drums" and e["class"] == "kick"}
        )
        ests, kinds = {}, {}
        if clean is not None:
            ests["clean_class"], kinds["clean_class"] = rings_of(
                hits, clean, sr, cfg, None, biases, true_kicks
            )
        ests["sep_class"], kinds["sep_class"] = rings_of(
            hits, sep, sr, cfg, None, biases, true_kicks
        )
        ests["detected"], kinds["detected"] = rings_of(det, sep, sr, cfg, None, biases, det_kicks)
        est_all = {"clean_class": hits, "sep_class": hits, "detected": det}
        case_min = len(sep) / sr / 60.0
        minutes += case_min
        per_case[case] = {
            "work": str(w.relative_to(shared)),
            "n_truth_rings": sum(1 for v in truth.values() if v[0] is not None),
            "minutes": round(case_min, 3),
        }
        tcy = np.array(sorted(k[0] for k in truth if k[1] == "cymbal"), dtype=float)
        for var, e in ests.items():
            kd = kinds[var]
            full = {
                k: (e[k][0], e[k][1], kd.get(k)) if k in e else (None, None, kd.get(k))
                for k in est_all[var]
            }
            r = pair(truth, {k: v for k, v in full.items()}, sr)
            for x in r:
                if x["class"] == "cymbal" and x.get("t_start") is not None:
                    x["t_run"] = int(np.sum(np.abs(tcy - x["t_start"]) <= RUN_S * sr)) - 1
            rows[var] += [{**x, "case": case} for x in r]
            per_case[case][var] = score(r)
            per_case[case][var]["crash"] = crash_score(r, case_min, clean is not None)
        print(
            case,
            {
                v: (
                    per_case[case][v]["crash"]["crash_recall"],
                    per_case[case][v]["crash"]["crash_precision"],
                    per_case[case][v]["crash"]["ride_holds_per_min"],
                )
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
        "truth_bound": a.truth_bound if iso is not None else None,
        "stems": a.stems,
        "end_bias_removed": biases,
        "variants": {v: summarize(r) for v, r in rows.items()},
        "crash": {v: crash_score(r, minutes, has_ends) for v, r in rows.items()},
        "cases": per_case,
    }
    write_json(Path(a.out), res)
    if a.dump:
        write_json(Path(a.dump), rows)
    for v, s in res["variants"].items():
        print(v, {k: s[k] for k in s if not k.startswith("by_")})
    for v, s in res["crash"].items():
        print("crash", v, s)


if __name__ == "__main__":
    main()
