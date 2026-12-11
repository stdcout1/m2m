"""Closeness of our chart to a human-made chart of the same audio (track H).

Both charts are lists of notes timed in integer samples of one canonical FLAC: ours from the
chart's events, the human's from `m2m.human.build` (chart time plus the source's measured
convention offset).

- **Onsets.** Lanes differ between games, so notes are compared as onsets: the notes of a chart
  within 20 ms of the first of them are one onset (a chord, a jump, a flam), as BENCHMARK.md
  defines onsets for split charts. An onset holds when any of its notes holds, until the
  latest end among them.
- **Matching.** Our onsets are matched one-to-one to the human's at 5, 10, 20 and 50 ms
  (`m2m.metrics._match`: the most pairs, then the least total error). Precision is over our
  onsets, recall over the human's, F1 their harmonic mean; each at every tolerance.
- **Timing of the pairs** at 50 ms: the signed error (ours minus human) per pair; per song,
  its median (`offset_ms`) and the spread around it.
- **Density.** Onsets per second over the span both charts cover; the ratio is ours over
  the human's. `density_corr`: Pearson correlation of onset counts in consecutive windows
  (`window_s`, 8 s: about four bars at 120 BPM) between the two charts.
- **Holds.** Over onset pairs matched at 50 ms: `hold_precision` (our holds whose pair is a
  human hold), `hold_recall` (human holds whose pair is our hold), and for pairs where both
  hold, the share whose ends agree within 5, 10, 20, 50 and 100 ms (100 ms: the human's
  release rule, BENCHMARK.md "Ends").
- **Lane contour** (optional, where both charts carry lanes and the game's lanes order by
  pitch or position), over successive human onsets both matched at 50 ms, by splitmetrics'
  rule: where the human's lane moves, `lane_contour_agreement` (ours moves the same way) and
  `lane_reversal_rate` (the other way); where it stays, `lane_repeat_agreement` (ours stays).

Per song the keys are computed for every pair (human chart, our tier) that the tier matching
pairs; `aggregate` averages over songs, never pooling notes across songs, so each song
weighs the same.
"""

from __future__ import annotations

import numpy as np

from m2m.metrics import _match, bootstrap_ci

TOLERANCES_MS = (5, 10, 20, 50)
END_TOLERANCES_MS = (5, 10, 20, 50, 100)
GROUP_MS = 20.0
WINDOW_S = 8.0
VERSION = "0.1.0"


def onsets(
    starts: np.ndarray,
    ends: np.ndarray | None,
    sample_rate: int,
    group_ms: float = GROUP_MS,
    lanes: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(onset samples, end samples or -1, lane of a single-note onset or -1)."""
    starts = np.asarray(starts, dtype=np.int64)
    if len(starts) == 0:
        e = np.zeros(0, dtype=np.int64)
        return e, e, e
    order = np.argsort(starts, kind="stable")
    s = starts[order]
    en = np.asarray(ends, dtype=np.int64)[order] if ends is not None else np.full(len(s), -1)
    ln = np.asarray(lanes, dtype=np.int64)[order] if lanes is not None else np.full(len(s), -1)
    w = group_ms * sample_rate / 1000.0
    out_s, out_e, out_l = [], [], []
    i = 0
    while i < len(s):
        j = i + 1
        while j < len(s) and s[j] - s[i] <= w:
            j += 1
        out_s.append(s[i])
        out_e.append(int(en[i:j].max()))
        out_l.append(int(ln[i]) if j - i == 1 else -1)
        i = j
    return np.array(out_s), np.array(out_e), np.array(out_l)


def _prf(tp: int, n_est: int, n_ref: int) -> tuple[float | None, float | None, float | None]:
    p = tp / n_est if n_est else None
    r = tp / n_ref if n_ref else None
    f = (2 * p * r / (p + r) if p and r else 0.0) if p is not None and r is not None else None
    return p, r, f


def song(
    ours: dict,
    human: dict,
    sample_rate: int,
    span: tuple[int, int] | None = None,
    window_s: float = WINDOW_S,
    lane_contour: bool = False,
) -> dict:
    """Closeness keys of one chart against one human chart.

    `ours` and `human`: {"start": samples, "end": samples or -1 (taps), "lane": optional}.
    `span`: the samples both charts are judged over (default: the human chart's first to
    last onset, padded by 1 s): onsets of either chart outside it are left out."""
    o_s, o_e, o_l = onsets(ours["start"], ours.get("end"), sample_rate, lanes=ours.get("lane"))
    h_s, h_e, h_l = onsets(human["start"], human.get("end"), sample_rate, lanes=human.get("lane"))
    if span is None:
        pad = sample_rate
        span = (int(h_s.min()) - pad, int(h_s.max()) + pad) if len(h_s) else (0, 0)
    ko = (o_s >= span[0]) & (o_s <= span[1])
    kh = (h_s >= span[0]) & (h_s <= span[1])
    o_s, o_e, o_l = o_s[ko], o_e[ko], o_l[ko]
    h_s, h_e, h_l = h_s[kh], h_e[kh], h_l[kh]
    dur = max(1e-9, (span[1] - span[0]) / sample_rate)
    out: dict = {"n_ours": int(len(o_s)), "n_human": int(len(h_s)), "span_s": round(dur, 3)}
    for tol in TOLERANCES_MS:
        tp = len(_match(h_s, o_s, sample_rate, tol))
        p, r, f = _prf(tp, len(o_s), len(h_s))
        out[f"precision_{tol}ms"], out[f"recall_{tol}ms"], out[f"f1_{tol}ms"] = p, r, f
    pairs = _match(h_s, o_s, sample_rate, 50)
    err = np.array([(o_s[j] - h_s[i]) * 1000.0 / sample_rate for i, j in pairs])
    if len(err):
        med = float(np.median(err))
        out["offset_ms"] = med
        out["pair_mad_ms"] = float(np.median(np.abs(err - med)))
        out["pair_p95_ms"] = float(np.percentile(np.abs(err - med), 95))
    else:
        out["offset_ms"] = out["pair_mad_ms"] = out["pair_p95_ms"] = None
    out["nps_ours"] = len(o_s) / dur
    out["nps_human"] = len(h_s) / dur
    out["density_ratio"] = (len(o_s) / len(h_s)) if len(h_s) else None
    # Density per window.
    edges = np.arange(span[0], span[1] + 1, window_s * sample_rate)
    if len(edges) >= 3:
        co, _ = np.histogram(o_s, edges)
        ch, _ = np.histogram(h_s, edges)
        out["density_corr"] = (
            float(np.corrcoef(co, ch)[0, 1]) if co.std() > 0 and ch.std() > 0 else None
        )
    else:
        out["density_corr"] = None
    # Holds over the 50 ms pairs.
    oh = o_e > o_s
    hh = h_e > h_s
    po = [j for _, j in pairs if oh[j]]
    ph = [i for i, _ in pairs if hh[i]]
    both = [(i, j) for i, j in pairs if oh[j] and hh[i]]
    out["holds_ours"], out["holds_human"] = int(oh.sum()), int(hh.sum())
    out["hold_precision"] = (len(both) / len(po)) if po else None
    out["hold_recall"] = (len(both) / len(ph)) if ph else None
    for tol in END_TOLERANCES_MS:
        if both:
            w = tol * sample_rate / 1000.0
            ok = sum(1 for i, j in both if abs(int(o_e[j]) - int(h_e[i])) <= w)
            out[f"hold_end_within_{tol}ms"] = ok / len(both)
        else:
            out[f"hold_end_within_{tol}ms"] = None
    if lane_contour:
        out.update(_contour(pairs, o_l, h_l))
    return out


def _contour(pairs: list[tuple[int, int]], o_l: np.ndarray, h_l: np.ndarray) -> dict:
    """Over successive human onsets both matched and on a lane, splitmetrics' rule: where the
    human's lane moves, our lane moves the same way (agreement) or the other way (reversal);
    where it stays, ours stays (repeat agreement)."""
    seq = [(i, j) for i, j in sorted(pairs) if o_l[j] >= 0 and h_l[i] >= 0]
    steps = agree = rev = rsteps = ragree = 0
    for (i0, j0), (i1, j1) in zip(seq, seq[1:], strict=False):
        if i1 != i0 + 1:
            continue  # only successive human onsets
        dh, do = np.sign(h_l[i1] - h_l[i0]), np.sign(o_l[j1] - o_l[j0])
        if dh == 0:
            rsteps += 1
            ragree += int(do == 0)
        else:
            steps += 1
            agree += int(do == dh)
            rev += int(do == -dh)
    return {
        "lane_contour_agreement": agree / steps if steps else None,
        "lane_reversal_rate": rev / steps if steps else None,
        "lane_repeat_agreement": ragree / rsteps if rsteps else None,
    }


# ------------------------------------------------------------------------------------ #
# Tier matching
# ------------------------------------------------------------------------------------ #

TIERS = ("easy", "normal", "hard", "expert")
NAME_TO_TIER = {
    # StepMania
    "beginner": "easy",
    "easy": "easy",
    "medium": "normal",
    "hard": "hard",
    "challenge": "expert",
    # BMS (#DIFFICULTY 1-5)
    "normal": "normal",
    "hyper": "hard",
    "another": "expert",
    "insane": "expert",
    # Clone Hero
    "expert": "expert",
}


def tier_by_name(name: str) -> str | None:
    """Our tier for a human difficulty name, or None (an edit, an unnamed chart)."""
    key = name.strip().lower()
    if key in NAME_TO_TIER:
        return NAME_TO_TIER[key]
    for word, tier in (
        ("insane", "expert"),
        ("expert", "expert"),
        ("extra", "expert"),
        ("another", "expert"),
        ("hard", "hard"),
        ("hyper", "hard"),
        ("normal", "normal"),
        ("medium", "normal"),
        ("easy", "easy"),
        ("beginner", "easy"),
    ):
        if word in key:
            return tier
    return None


def tier_by_density(human_nps: float, ours_nps: dict[str, float]) -> str | None:
    """Our tier whose onset rate is nearest the human chart's, on a log scale."""
    cand = {t: v for t, v in ours_nps.items() if v and v > 0}
    if not cand or human_nps <= 0:
        return None
    return min(cand, key=lambda t: abs(np.log(cand[t] / human_nps)))


# ------------------------------------------------------------------------------------ #
# Aggregation over songs
# ------------------------------------------------------------------------------------ #


def aggregate(rows: list[dict], keys: list[str] | None = None) -> dict:
    """Mean over songs of each key, with a 95 % bootstrap interval over songs."""
    keys = keys or sorted({k for r in rows for k, v in r.items() if isinstance(v, (int, float))})
    out = {"n_songs": len(rows)}
    for k in keys:
        vals = [r.get(k) for r in rows if r.get(k) is not None]
        out[k] = float(np.mean(vals)) if vals else None
        out[k + "_ci"] = bootstrap_ci(vals) if len(vals) > 1 else None
    return out


def paired(a: list[float | None], b: list[float | None], n_boot: int = 2000, seed: int = 0) -> dict:
    """Mean of a - b over songs where both exist, with a 95 % paired bootstrap interval."""
    d = [x - y for x, y in zip(a, b, strict=True) if x is not None and y is not None]
    if not d:
        return {"mean": None, "ci": None, "n": 0}
    return {"mean": float(np.mean(d)), "ci": bootstrap_ci(d, n_boot=n_boot, seed=seed), "n": len(d)}
