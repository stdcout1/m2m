"""Benchmark metrics, as defined in bench/BENCHMARK.md ("Metrics").

Per-song functions return raw material (counts, error lists) so a benchmark can pool over
songs; `aggregate_*` turn pooled material into the named metrics. Times are integer samples
of the canonical audio; reported values are milliseconds.

Interpretations the protocol leaves open, fixed here so every track computes the same:
- offset_err_ms: predicted time of the truth's first anchor beat minus its true time
  (signed, ms). A wrong downbeat phase therefore shows up here too.
  `beat_offset_err_ms` is the same measured to the nearest predicted beat instead, a
  diagnostic that separates sync from phase; it is not a gate.
- grid_err_ms_*: every true integer beat inside the audio, |predicted - true| time of the
  same beat index, pooled over songs. grid_hit_{5,10,20,50}ms: the share of those beats
  within each tolerance (added 2026-12-07, asked for by track T: invariant 6 for tempo).
- grid_err_t_ms_*, grid_hit_t_{5,10,20,50}ms: the same beats, each measured to the nearest
  predicted grid beat whatever its index (added 2026-12-07 for real songs, whose beat
  numbering rarely matches the truth's: pickups, video intros; found by track T on Harmonix).
  Blind to octave and whole-beat phase errors by construction; octave_ok and
  downbeat_phase_ok report those. Human-annotated truth also carries a per-song convention
  offset, which these keys include.
- bpm_abs_err: per true segment, |predicted BPM at the segment's midpoint - true BPM|,
  mean over segments, then over songs.
- downbeat_phase_ok: the true beat nearest to predicted beat 0 is a true bar line.
- meter_ok: the predicted beats per bar equal the true ones at every true time signature.
- octave_ok: median ratio of predicted to true BPM within 4% of 1.
- Events: one-to-one matching per class: the largest number of pairs within the tolerance
  and, among those, the smallest total |error|, so the pairs (and timing statistics) do not
  depend on event order. (Until 2026-12-07 this used mir_eval.util.match_events, which
  maximises the count but takes arbitrary pairs among maximum matchings; found by track E.)
  A detector that only emits the generic class "onset" is matched class-agnostically:
  top-level keys are then agnostic (true events at an identical sample count once) and
  per-class keys report recall only. Otherwise top-level keys are the micro average over
  classes.
- Per-stem keys ('recall_10ms.note@bass', 'timing_p95_ms.note@bass'): for a class whose
  truth spans more than one stem in a song, the same class matching split by the true
  event's stem (recall and timing only; a prediction's stem is not needed).
- Timing spread: pairs matched at 50 ms; bias = mean signed error (predicted - true);
  mad, sd, p95, p99 after removing that bias. Per-class timing keys ('timing_p95_ms.kick')
  use the per-class matching at 50 ms (class-agnostic predictions matched to that class's
  truth only), each with its own class bias removed.
"""

from __future__ import annotations

from collections import defaultdict
from fractions import Fraction

import numpy as np
from scipy.optimize import linear_sum_assignment

from m2m.dsp import Envelope
from m2m.timebase import BarGrid, TempoMap, beat_to_fraction

TOLERANCES_MS = (5, 10, 20, 50)
GENERIC_CLASS = "onset"
SOFT_CLASSES = frozenset({"pad", "bowed"})


# ------------------------------------------------------------------------------------ #
# Tempo and sync
# ------------------------------------------------------------------------------------ #


def tempo_song(pred_tm: dict, truth_tm: dict, sample_rate: int, num_samples: int) -> dict:
    P, T = TempoMap(pred_tm["anchors"]), TempoMap(truth_tm["anchors"])
    pbars, tbars = BarGrid(pred_tm["time_signatures"]), BarGrid(truth_tm["time_signatures"])
    ms = 1000.0 / sample_rate

    bpm_errs, ratios = [], []
    for i in range(T.num_segments):
        mid = Fraction(T.samples[i] + T.samples[i + 1], 2)
        true_bpm = T.segment_bpm(i, sample_rate)
        pred_bpm = P.bpm_at_sample(mid, sample_rate)
        bpm_errs.append(float(abs(pred_bpm - true_bpm)))
        ratios.append(float(pred_bpm / true_bpm))

    b0 = T.beats[0]
    offset = (P.grid_sample(b0) - T.samples[0]) * ms
    nearest = round(P.beat_exact(T.samples[0]))
    beat_offset = (P.grid_sample(Fraction(nearest)) - T.samples[0]) * ms

    first = int(np.ceil(float(T.beat_exact(0))))
    last = int(np.floor(float(T.beat_exact(num_samples - 1))))
    grid_errs = [
        abs(P.grid_sample(Fraction(k)) - T.grid_sample(Fraction(k))) * ms
        for k in range(first, last + 1)
    ]
    grid_errs_t = []
    for k in range(first, last + 1):
        t = T.grid_sample(Fraction(k))
        j = round(P.beat_exact(t))
        grid_errs_t.append(abs(P.grid_sample(Fraction(j)) - t) * ms)

    pred0 = P.grid_sample(Fraction(0))
    true_beat = Fraction(round(T.beat_exact(pred0)))
    phase_ok = tbars.is_bar_line(true_beat)

    meter_ok = True
    for t_beat, t_num in tbars.entries:
        pb = P.beat_exact(T.grid_sample(t_beat))
        if pbars.numerator_at(pb) != t_num:
            meter_ok = False

    ratio = float(np.median(ratios)) if ratios else float("nan")
    return {
        "bpm_abs_err": float(np.mean(bpm_errs)) if bpm_errs else None,
        "offset_err_ms": float(offset),
        "beat_offset_err_ms": float(beat_offset),
        "grid_errs_ms": grid_errs,
        "grid_errs_t_ms": grid_errs_t,
        "downbeat_phase_ok": bool(phase_ok),
        "meter_ok": bool(meter_ok),
        "octave_ok": bool(abs(ratio - 1.0) < 0.04),
        "bpm_ratio": ratio,
    }


def aggregate_tempo(songs: list[dict]) -> dict:
    if not songs:
        return {}
    grid = (
        np.concatenate([np.asarray(s["grid_errs_ms"], dtype=float) for s in songs])
        if any(s["grid_errs_ms"] for s in songs)
        else np.array([])
    )
    pct = (lambda q: float(np.percentile(grid, q))) if grid.size else (lambda q: None)
    grid_t = np.concatenate(
        [np.asarray(s.get("grid_errs_t_ms", []), dtype=float) for s in songs] + [np.array([])]
    )
    pct_t = (lambda q: float(np.percentile(grid_t, q))) if grid_t.size else (lambda q: None)
    bpm = [s["bpm_abs_err"] for s in songs if s["bpm_abs_err"] is not None]
    return {
        "bpm_abs_err": float(np.mean(bpm)) if bpm else None,
        "offset_err_ms": float(np.mean([s["offset_err_ms"] for s in songs])),
        "offset_abs_err_ms_max": float(np.max([abs(s["offset_err_ms"]) for s in songs])),
        "beat_offset_err_ms": float(np.mean([s["beat_offset_err_ms"] for s in songs])),
        "grid_err_ms_median": pct(50),
        "grid_err_ms_p95": pct(95),
        "grid_err_ms_p99": pct(99),
        "downbeat_phase_ok": float(np.mean([s["downbeat_phase_ok"] for s in songs])),
        "meter_ok": float(np.mean([s["meter_ok"] for s in songs])),
        "octave_ok": float(np.mean([s["octave_ok"] for s in songs])),
        **{
            f"grid_hit_{tol}ms": (float(np.mean(grid <= tol)) if grid.size else None)
            for tol in TOLERANCES_MS
        },
        "grid_err_t_ms_median": pct_t(50),
        "grid_err_t_ms_p95": pct_t(95),
        **{
            f"grid_hit_t_{tol}ms": (float(np.mean(grid_t <= tol)) if grid_t.size else None)
            for tol in TOLERANCES_MS
        },
    }


# ------------------------------------------------------------------------------------ #
# Events
# ------------------------------------------------------------------------------------ #


def _match(
    ref: np.ndarray, est: np.ndarray, sample_rate: int, tol_ms: float
) -> list[tuple[int, int]]:
    """One-to-one pairs (ref index, est index) with |est - ref| <= tol.

    Maximum number of pairs; among maximum matchings, minimum total |error|. Solved exactly
    per connected cluster of events (two events are linked when within tol), so the result
    is independent of input order and cheap for sparse events.
    """
    ref, est = np.asarray(ref, dtype=np.float64), np.asarray(est, dtype=np.float64)
    if len(ref) == 0 or len(est) == 0:
        return []
    w = tol_ms * sample_rate / 1000.0
    ro, eo = np.argsort(ref, kind="stable"), np.argsort(est, kind="stable")
    r, e = ref[ro], est[eo]
    lo = np.searchsorted(e, r - w, side="left")
    hi = np.searchsorted(e, r + w, side="right")

    # Clusters: sweep refs in time order; a ref joins the current cluster when its window
    # reaches an est already in it (est windows of sorted refs are sorted too).
    pairs: list[tuple[int, int]] = []
    start, cluster_lo, reach = None, 0, -1
    for i in range(len(r) + 1):
        if i < len(r) and lo[i] < hi[i] and start is not None and lo[i] < reach:
            reach = max(reach, hi[i])
            continue
        if start is not None:
            pairs += _solve_cluster(r, e, start, i, cluster_lo, reach, w)
            start = None
        if i < len(r) and lo[i] < hi[i]:
            start, cluster_lo, reach = i, lo[i], hi[i]
    return sorted((int(ro[i]), int(eo[j])) for i, j in pairs)


def _solve_cluster(r, e, i0, i1, j0, j1, w) -> list[tuple[int, int]]:
    d = np.abs(r[i0:i1, None] - e[None, j0:j1])
    ok = d <= w
    if d.shape == (1, 1):
        return [(i0, j0)] if ok[0, 0] else []
    # Any pair outside the window costs more than every valid matching put together, so the
    # solver first maximises the number of valid pairs, then minimises their total error.
    big = (min(d.shape) + 1) * (w + 1.0)
    rows, cols = linear_sum_assignment(np.where(ok, d, big))
    return [(i0 + a, j0 + b) for a, b in zip(rows, cols, strict=True) if ok[a, b]]


def events_song(
    truth_events: list[dict],
    pred_events: list[dict],
    sample_rate: int,
    time_key: str = "sample",
    exclude_classes: frozenset[str] = frozenset(),
) -> dict:
    """Counts and matched errors for one song. time_key: 'sample' or 'raw_sample'."""
    truth = [e for e in truth_events if e["class"] not in exclude_classes]
    pred = list(pred_events)
    truth_classes = {e["class"] for e in truth}
    class_aware = any(e["class"] in truth_classes and e["class"] != GENERIC_CLASS for e in pred)

    out = {
        "class_aware": class_aware,
        "counts": {},
        "class_counts": defaultdict(dict),
        "errors_ms": [],
        "class_errors_ms": defaultdict(list),
        "stem_counts": defaultdict(dict),
        "stem_errors_ms": defaultdict(list),
    }
    pred_t = np.array([e[time_key] for e in pred], dtype=np.float64)
    if class_aware:
        groups = sorted(truth_classes | {e["class"] for e in pred})
        for tol in TOLERANCES_MS:
            tp = fp = fn = 0
            for c in groups:
                tc = [e for e in truth if e["class"] == c]
                ref = np.array([e["sample"] for e in tc], dtype=np.float64)
                est = np.array([e[time_key] for e in pred if e["class"] == c], dtype=np.float64)
                m = _match(ref, est, sample_rate, tol)
                out["class_counts"][c][tol] = (len(m), len(est) - len(m), len(ref) - len(m))
                tp, fp, fn = tp + len(m), fp + len(est) - len(m), fn + len(ref) - len(m)
                if tol == 50:
                    errs = [(est[j] - ref[i]) * 1000 / sample_rate for i, j in m]
                    out["errors_ms"] += errs
                    out["class_errors_ms"][c] += errs
                stems = sorted({str(e.get("stem")) for e in tc})
                if len(stems) > 1:
                    matched = {i for i, _ in m}
                    for st in stems:
                        idx = [i for i, e in enumerate(tc) if str(e.get("stem")) == st]
                        hit = [i for i in idx if i in matched]
                        out["stem_counts"][f"{c}@{st}"][tol] = (len(hit), len(idx))
                    if tol == 50:
                        for i, j in m:
                            out["stem_errors_ms"][f"{c}@{tc[i].get('stem')}"].append(
                                (est[j] - ref[i]) * 1000 / sample_rate
                            )
            out["counts"][tol] = (tp, fp, fn)
    else:
        ref = np.unique(np.array([e["sample"] for e in truth], dtype=np.float64))
        for tol in TOLERANCES_MS:
            m = _match(ref, pred_t, sample_rate, tol)
            out["counts"][tol] = (len(m), len(pred_t) - len(m), len(ref) - len(m))
            if tol == 50:
                out["errors_ms"] = [(pred_t[j] - ref[i]) * 1000 / sample_rate for i, j in m]
            for c in sorted(truth_classes):
                cref = np.array([e["sample"] for e in truth if e["class"] == c], dtype=np.float64)
                cm = _match(cref, pred_t, sample_rate, tol)
                out["class_counts"][c][tol] = (len(cm), None, len(cref) - len(cm))
                if tol == 50:
                    out["class_errors_ms"][c] += [
                        (pred_t[j] - cref[i]) * 1000 / sample_rate for i, j in cm
                    ]
    out["class_counts"] = dict(out["class_counts"])
    out["class_errors_ms"] = dict(out["class_errors_ms"])
    out["stem_counts"] = dict(out["stem_counts"])
    out["stem_errors_ms"] = dict(out["stem_errors_ms"])
    return out


def _prf(tp: int, fp: int | None, fn: int) -> tuple[float | None, float | None, float | None]:
    recall = tp / (tp + fn) if tp + fn else None
    if fp is None:
        return None, recall, None
    precision = tp / (tp + fp) if tp + fp else None
    if precision is None or recall is None:
        return precision, recall, None
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return precision, recall, f1


def timing_stats(errors_ms: list[float]) -> dict:
    if not errors_ms:
        return {
            k: None
            for k in (
                "timing_bias_ms",
                "timing_mad_ms",
                "timing_sd_ms",
                "timing_p95_ms",
                "timing_p99_ms",
            )
        }
    e = np.asarray(errors_ms, dtype=float)
    bias = float(e.mean())
    centred = np.abs(e - bias)
    return {
        "timing_bias_ms": bias,
        "timing_mad_ms": float(np.median(centred)),
        "timing_sd_ms": float(np.std(e - bias)),
        "timing_p95_ms": float(np.percentile(centred, 95)),
        "timing_p99_ms": float(np.percentile(centred, 99)),
    }


def aggregate_events(songs: list[dict], prefix: str = "") -> dict:
    if not songs:
        return {}
    out: dict[str, float | None] = {}
    for tol in TOLERANCES_MS:
        tp = sum(s["counts"][tol][0] for s in songs)
        fp = sum(s["counts"][tol][1] for s in songs)
        fn = sum(s["counts"][tol][2] for s in songs)
        p, r, f = _prf(tp, fp, fn)
        out[f"{prefix}precision_{tol}ms"] = p
        out[f"{prefix}recall_{tol}ms"] = r
        out[f"{prefix}f1_{tol}ms"] = f
    classes = sorted({c for s in songs for c in s["class_counts"]})
    for c in classes:
        for tol in TOLERANCES_MS:
            cells = [s["class_counts"][c][tol] for s in songs if c in s["class_counts"]]
            tp = sum(x[0] for x in cells)
            fn = sum(x[2] for x in cells)
            fp = None if any(x[1] is None for x in cells) else sum(x[1] for x in cells)
            p, r, f = _prf(tp, fp, fn)
            out[f"{prefix}precision_{tol}ms.{c}"] = p
            out[f"{prefix}recall_{tol}ms.{c}"] = r
            out[f"{prefix}f1_{tol}ms.{c}"] = f
    errors = [x for s in songs for x in s["errors_ms"]]
    out.update({f"{prefix}{k}": v for k, v in timing_stats(errors).items()})
    for c in classes:
        cerr = [x for s in songs for x in s.get("class_errors_ms", {}).get(c, [])]
        if cerr:
            out.update({f"{prefix}{k}.{c}": v for k, v in timing_stats(cerr).items()})
    for key in sorted({k for s in songs for k in s.get("stem_counts", {})}):
        for tol in TOLERANCES_MS:
            cells = [s["stem_counts"][key][tol] for s in songs if key in s.get("stem_counts", {})]
            total = sum(x[1] for x in cells)
            out[f"{prefix}recall_{tol}ms.{key}"] = (
                sum(x[0] for x in cells) / total if total else None
            )
        serr = [x for s in songs for x in s.get("stem_errors_ms", {}).get(key, [])]
        if serr:
            out.update({f"{prefix}{k}.{key}": v for k, v in timing_stats(serr).items()})
    out[f"{prefix}events_class_aware"] = float(all(s["class_aware"] for s in songs))
    return out


# ------------------------------------------------------------------------------------ #
# Charts
# ------------------------------------------------------------------------------------ #


def one_per_event(chart: dict) -> dict:
    """The chart as onsets: one note per event, the first. A chord of a `keys` chart (m2m.keys)
    is several notes on one event, the extra keys taps on other lanes: one onset, which a
    metric counts once. A chart with one note per event (every chart before the `keys`
    scheme: I9 makes (event, lane) unique, and no other scheme puts an event on two lanes) is
    returned as it is."""
    seen: set[str] = set()
    notes = []
    for n in chart["notes"]:
        if n["event"] not in seen:
            seen.add(n["event"])
            notes.append(n)
    return chart if len(notes) == len(chart["notes"]) else {**chart, "notes": notes}


def note_samples(chart: dict, events_by_id: dict[str, dict], tempo_map: dict) -> np.ndarray:
    """The time a consumer judges each note against (time_basis)."""
    if chart["time_basis"] == "grid":
        tm = TempoMap(tempo_map["anchors"])
        return np.array(
            [
                tm.grid_sample(beat_to_fraction(events_by_id[n["event"]]["beat"]))
                for n in chart["notes"]
            ],
            dtype=np.float64,
        )
    return np.array([events_by_id[n["event"]]["sample"] for n in chart["notes"]], dtype=np.float64)


def anchored_offset_ms(
    samples: np.ndarray,
    envelope: Envelope,
    sample_rate: int,
    max_lag_ms: float = 80.0,
    step_ms: float = 0.25,
) -> float | None:
    """Global offset of note times against the onset envelope (positive: notes are late).

    `envelope` must already have its own bias removed (Envelope.offset shifted). Cross-
    correlates the note times with the envelope over +-max_lag_ms (80 ms: wide enough for the
    60 ms corruption check in bench/BENCHMARK.md, narrow enough to stay inside one beat)."""
    if len(samples) == 0:
        return None
    step = step_ms * sample_rate / 1000.0
    n = int(round(max_lag_ms / step_ms))
    lags = np.arange(-n, n + 1) * step
    scores = np.array([envelope.at_samples(samples + lag).sum() for lag in lags])
    k = int(np.argmax(scores))
    lag = lags[k]
    if 0 < k < len(lags) - 1:
        a, b, c = scores[k - 1], scores[k], scores[k + 1]
        denom = a - 2 * b + c
        if denom < 0:
            lag += 0.5 * (a - c) / denom * step
    return float(-lag * 1000.0 / sample_rate)


def density_err(n_notes: int, span_s: float, target_nps: float) -> float | None:
    if not target_nps or span_s <= 0:
        return None
    return abs(n_notes / span_s - target_nps) / target_nps


def subset_consistency(easier: dict, harder: dict) -> float | None:
    a = {n["event"] for n in easier["notes"]}
    if not a:
        return None
    b = {n["event"] for n in harder["notes"]}
    return len(a & b) / len(a)


def repeat_consistency(
    chart: dict, events_by_id: dict[str, dict], sections: list[dict]
) -> float | None:
    """Mean Jaccard agreement of section-relative note positions between sections sharing a
    repeat cluster (pairs of equal length only)."""
    beats = sorted(beat_to_fraction(events_by_id[n["event"]]["beat"]) for n in chart["notes"])
    by_cluster: dict[str, list[tuple[Fraction, Fraction]]] = defaultdict(list)
    for s in sections:
        if s.get("repeat_cluster"):
            by_cluster[s["repeat_cluster"]].append(
                (beat_to_fraction(s["start_beat"]), beat_to_fraction(s["end_beat"]))
            )
    scores = []
    for spans in by_cluster.values():
        patterns = [(e - s, {b - s for b in beats if s <= b < e}) for s, e in spans]
        for i in range(len(patterns)):
            for j in range(i + 1, len(patterns)):
                (li, pi), (lj, pj) = patterns[i], patterns[j]
                if li != lj or not (pi | pj):
                    continue
                scores.append(len(pi & pj) / len(pi | pj))
    return float(np.mean(scores)) if scores else None


def supported_notes(chart: dict, events_by_id: dict[str, dict], threshold: float) -> float | None:
    if not chart["notes"]:
        return None
    return float(
        np.mean([events_by_id[n["event"]]["confidence"] > threshold for n in chart["notes"]])
    )


# ------------------------------------------------------------------------------------ #
# Intervals
# ------------------------------------------------------------------------------------ #


def bootstrap_pooled_f1(
    counts: list[tuple[int, int, int]], n_boot: int = 2000, seed: int = 0
) -> list[float] | None:
    """95% bootstrap interval of F1 pooled over songs: songs are resampled and the F1 of each
    draw's summed (tp, fp, fn) is taken, so the interval belongs to the pooled point that
    `aggregate_events` reports. (An interval of the per-song mean need not contain it.)"""
    c = np.asarray([x for x in counts if x is not None], dtype=float).reshape(-1, 3)
    if len(c) < 2:
        return None
    rng = np.random.default_rng(seed)
    draws = c[rng.integers(0, len(c), size=(n_boot, len(c)))].sum(axis=1)
    tp, fp, fn = draws[:, 0], draws[:, 1], draws[:, 2]
    denom = 2 * tp + fp + fn
    f1 = np.divide(2 * tp, denom, out=np.full(len(tp), np.nan), where=denom > 0)
    f1 = f1[~np.isnan(f1)]
    if not len(f1):
        return None
    return [float(np.percentile(f1, 2.5)), float(np.percentile(f1, 97.5))]


def bootstrap_ci(values: list[float], n_boot: int = 2000, seed: int = 0) -> list[float] | None:
    """95% bootstrap interval of the mean over songs."""
    v = np.asarray([x for x in values if x is not None], dtype=float)
    if len(v) < 2:
        return None
    rng = np.random.default_rng(seed)
    means = v[rng.integers(0, len(v), size=(n_boot, len(v)))].mean(axis=1)
    return [float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))]
