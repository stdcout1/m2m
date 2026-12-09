"""Chart metrics beyond the five named in bench/BENCHMARK.md, and their corruption checks (track C).

bench/BENCHMARK.md's chart metrics (anchored_offset_ms, density_err, subset_consistency,
repeat_consistency, supported_notes) are computed by stage 6 (m2m.stage6, m2m.metrics). They
cannot tell whether a note sits on a sound: ChartGenEval found chart-only statistics blind to
whole-chart shifts and kind to looping. Track C adds:

- note_precision_{5,10,20,50}ms: share of notes matched one-to-one to a distinct true onset
  (any class, Tier A truth) within the tolerance, judged at the time a consumer would judge
  the note (the chart's time_basis). Needs ground truth. The modular pipeline and an
  end-to-end generator are compared on it at tight tolerances.
- note_timing_{bias,p95}_ms: signed mean and bias-removed 95th percentile of the pairs
  matched at 50 ms.
- onset_support_{10,20}ms: mean over notes of the highest bias-corrected onset-envelope value
  within +-tol of the note, relative to the song's 99th-percentile envelope value and clipped
  to 1. Needs no ground truth, so it also runs on Tier C.
- downbeat_coverage: share of bar lines between the chart's first and last note that carry a
  note.
- ref_f1_25ms: note-onset F-measure between two charts at 25 ms (bench/BENCHMARK.md), here
  also used to measure how far two charts of the same song agree.
- layer_purity (descriptive): share of each 4-bar phrase's notes on its most common stem,
  pooled over notes. Says whether a chart follows one layer at a time; not a quality score.
- pacing_corr (descriptive): Spearman correlation over sections between `intensity` and
  notes per second. Says whether density follows the song's intensity.

`corruption_table` applies the protocol's corruptions (shift every note by 15, 30, 60 ms;
loop one bar; delete a tier's downbeats) plus four of its own (thin one section of each repeat
cluster; mark half the notes' events unsupported; move every other note to a co-located event
of another stem; thin the louder half of the sections) and reports every metric on each, so a
metric that does not react to its corruption is caught before it is reported.
"""

from __future__ import annotations

import copy
from bisect import bisect_right
from collections import defaultdict
from fractions import Fraction

import numpy as np
from scipy.stats import spearmanr

from m2m import metrics, split
from m2m.dsp import Envelope
from m2m.timebase import BarGrid, TempoMap, beat_to_fraction, fraction_to_beat

TOLERANCES_MS = metrics.TOLERANCES_MS
SUPPORT_TOLERANCES_MS = (10, 20)


def note_times(chart: dict, by_id: dict[str, dict], tempo_map: dict) -> np.ndarray:
    if not chart["notes"]:
        return np.array([], dtype=np.float64)
    return metrics.note_samples(chart, by_id, tempo_map)


def onset_match(notes: np.ndarray, onsets: np.ndarray, sample_rate: int) -> dict:
    """Matched counts per tolerance and the signed errors (ms) of pairs matched at 50 ms."""
    onsets = np.unique(np.asarray(onsets, dtype=np.float64))
    out = {"n": len(notes), "matched": {}, "errors_ms": []}
    for tol in TOLERANCES_MS:
        m = metrics._match(onsets, notes, sample_rate, tol)
        out["matched"][tol] = len(m)
        if tol == 50:
            out["errors_ms"] = [(notes[j] - onsets[i]) * 1000.0 / sample_rate for i, j in m]
    return out


def aggregate_onset_match(rows: list[dict], suffix: str = "") -> dict:
    n = sum(r["n"] for r in rows)
    out: dict[str, float | None] = {}
    for tol in TOLERANCES_MS:
        k = sum(r["matched"][tol] for r in rows)
        out[f"note_precision_{tol}ms{suffix}"] = k / n if n else None
    errs = [e for r in rows for e in r["errors_ms"]]
    if errs:
        e = np.asarray(errs)
        bias = float(e.mean())
        out[f"note_timing_bias_ms{suffix}"] = bias
        out[f"note_timing_p95_ms{suffix}"] = float(np.percentile(np.abs(e - bias), 95))
    else:
        out[f"note_timing_bias_ms{suffix}"] = out[f"note_timing_p95_ms{suffix}"] = None
    return out


def onset_support(
    notes: np.ndarray, env: Envelope, sample_rate: int, tol_ms: float
) -> float | None:
    if len(notes) == 0:
        return None
    ref = float(np.percentile(env.values, 99)) or 1.0
    w = tol_ms * sample_rate / 1000.0
    offs = np.arange(-w, w + 1, max(1.0, env.hop / 2))
    vals = np.max(np.stack([env.at_samples(notes + o) for o in offs]), axis=0)
    return float(np.mean(np.minimum(1.0, vals / ref)))


def downbeat_coverage(chart: dict, by_id: dict[str, dict], tempo_map: dict) -> float | None:
    if not chart["notes"]:
        return None
    beats = sorted(beat_to_fraction(by_id[n["event"]]["beat"]) for n in chart["notes"])
    bars = BarGrid(tempo_map["time_signatures"])
    lines = bars.bar_lines(beats[0], beats[-1])
    if not lines:
        return None
    have = set(beats)
    return sum(1 for b in lines if b in have) / len(lines)


def ref_f1(a: np.ndarray, b: np.ndarray, sample_rate: int, tol_ms: float = 25.0) -> float | None:
    if len(a) == 0 or len(b) == 0:
        return None
    m = len(metrics._match(np.asarray(a), np.asarray(b), sample_rate, tol_ms))
    p, r = m / len(b), m / len(a)
    return 2 * p * r / (p + r) if p + r else 0.0


def layer_purity(chart: dict, by_id: dict[str, dict], tempo_map: dict, phrase_bars: int = 4):
    if not chart["notes"]:
        return None
    bars = BarGrid(tempo_map["time_signatures"])
    beats = [beat_to_fraction(by_id[n["event"]]["beat"]) for n in chart["notes"]]
    lines = bars.bar_lines(bars.bar_start(min(beats)), max(beats))
    groups: dict[int, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for b, n in zip(beats, chart["notes"], strict=True):
        k = (bisect_right(lines, b) - 1) // phrase_bars
        groups[k][by_id[n["event"]]["stem"]] += 1
    return sum(max(g.values()) for g in groups.values()) / len(chart["notes"])


def pacing_corr(
    chart: dict, by_id: dict[str, dict], sections: list[dict], tempo_map: dict, sr: int
):
    tm = TempoMap(tempo_map["anchors"])
    beats = sorted(beat_to_fraction(by_id[n["event"]]["beat"]) for n in chart["notes"])
    xs, ys = [], []
    for s in sections:
        if s.get("intensity") is None:
            continue
        a, z = beat_to_fraction(s["start_beat"]), beat_to_fraction(s["end_beat"])
        dur = (tm.grid_sample(z) - tm.grid_sample(a)) / sr
        if dur <= 0:
            continue
        xs.append(float(s["intensity"]))
        ys.append(sum(1 for b in beats if a <= b < z) / dur)
    if len(xs) < 3 or len(set(xs)) < 2 or len(set(ys)) < 2:
        return None
    return float(spearmanr(xs, ys).statistic)


def chart_song(
    doc: dict,
    env: Envelope | None,
    truth_events: list[dict] | None = None,
) -> dict[str, dict]:
    """Per tier: the track C metrics plus stage 6's, for one chart document."""
    sr = doc["audio"]["sample_rate"]
    by_id = {e["id"]: e for e in doc["events"]}
    tm = doc["tempo_map"]
    charts = sorted(doc["charts"], key=lambda c: c["level"])
    onsets = (
        np.array([e["sample"] for e in truth_events], dtype=np.float64) if truth_events else None
    )
    out: dict[str, dict] = {}
    for c in charts:
        t = note_times(c, by_id, tm)
        stats = c.get("stats", {})
        row: dict = {
            "notes": len(c["notes"]),
            "density_err": metrics.density_err(
                len(c["notes"]), stats.get("span_s", 0.0), stats.get("target_nps", 0.0)
            ),
            "supported_notes": metrics.supported_notes(
                c, by_id, stats.get("support_threshold", 0.5)
            ),
            "repeat_consistency": metrics.repeat_consistency(c, by_id, doc["sections"]),
            "downbeat_coverage": downbeat_coverage(c, by_id, tm),
            "layer_purity": layer_purity(c, by_id, tm),
            "pacing_corr": pacing_corr(c, by_id, doc["sections"], tm, sr),
        }
        if env is not None:
            row["anchored_offset_ms"] = metrics.anchored_offset_ms(t, env, sr) if len(t) else None
            for tol in SUPPORT_TOLERANCES_MS:
                row[f"onset_support_{tol}ms"] = onset_support(t, env, sr, tol)
        if onsets is not None:
            row["_onset_match"] = onset_match(t, onsets, sr)
            row.update({k: v for k, v in aggregate_onset_match([row["_onset_match"]]).items()})
        out[c["id"]] = row
    for easier, harder in split.consecutive_tiers(charts):  # within one instrument
        out[easier["id"]]["subset_consistency"] = metrics.subset_consistency(easier, harder)
    return out


# ------------------------------------------------------------------------------------ #
# Corruptions (bench/BENCHMARK.md, "Validate each chart metric before trusting it")
# ------------------------------------------------------------------------------------ #


def _with_new_events(doc: dict, tier_notes: dict[str, list[tuple[int, Fraction, dict]]]) -> dict:
    """A copy of doc whose listed tiers are replaced by notes on new events (sample, beat, src).

    The copy is for metrics only: its new events are judged at their sample (time_basis
    measured) and do not satisfy the format's invariants."""
    out = copy.deepcopy(doc)
    k = 0
    for c in out["charts"]:
        if c["id"] not in tier_notes:
            continue
        notes = []
        for sample, beat, src in sorted(tier_notes[c["id"]], key=lambda x: x[0]):
            eid = f"x{k:06d}"
            k += 1
            out["events"].append(
                {**src, "id": eid, "sample": int(round(sample)), "beat": fraction_to_beat(beat)}
            )
            notes.append({"event": eid, "type": "tap", "lane": None})
        c["notes"], c["time_basis"] = notes, "measured"
    return out


def corrupt_shift(doc: dict, shift_ms: float) -> dict:
    sr = doc["audio"]["sample_rate"]
    by_id = {e["id"]: e for e in doc["events"]}
    d = shift_ms * sr / 1000.0
    tiers = {}
    for c in doc["charts"]:
        t = note_times(c, by_id, doc["tempo_map"])
        tiers[c["id"]] = [
            (s + d, beat_to_fraction(by_id[n["event"]]["beat"]), by_id[n["event"]])
            for s, n in zip(t, c["notes"], strict=True)
        ]
    return _with_new_events(doc, tiers)


def corrupt_loop_bar(doc: dict) -> dict:
    """Every tier becomes its busiest bar repeated over the span of its notes."""
    by_id = {e["id"]: e for e in doc["events"]}
    tm = TempoMap(doc["tempo_map"]["anchors"])
    bars = BarGrid(doc["tempo_map"]["time_signatures"])
    tiers = {}
    for c in doc["charts"]:
        if not c["notes"]:
            continue
        per_bar: dict[Fraction, list[tuple[Fraction, dict]]] = defaultdict(list)
        for n in c["notes"]:
            e = by_id[n["event"]]
            b = beat_to_fraction(e["beat"])
            start = bars.bar_start(b)
            per_bar[start].append((b - start, e))
        src_bar = max(sorted(per_bar), key=lambda s: len(per_bar[s]))
        pattern = per_bar[src_bar]
        starts = bars.bar_lines(min(per_bar), max(per_bar))
        tiers[c["id"]] = [
            (tm.grid_sample(s + rel), s + rel, e)
            for s in starts
            for rel, e in pattern
            if bars.numerator_at(s) > rel
        ]
    return _with_new_events(doc, tiers)


def corrupt_drop_downbeats(doc: dict, tier: str) -> dict:
    out = copy.deepcopy(doc)
    by_id = {e["id"]: e for e in out["events"]}
    bars = BarGrid(out["tempo_map"]["time_signatures"])
    for c in out["charts"]:
        if c["id"] == tier:
            c["notes"] = [
                n
                for n in c["notes"]
                if not bars.is_bar_line(beat_to_fraction(by_id[n["event"]]["beat"]))
            ]
    return out


def corrupt_thin_repeats(doc: dict) -> dict:
    """In every repeat cluster, drop every other note of the second section."""
    out = copy.deepcopy(doc)
    by_id = {e["id"]: e for e in out["events"]}
    seen: dict[str, int] = defaultdict(int)
    spans = []
    for s in out["sections"]:
        cl = s.get("repeat_cluster")
        if cl:
            seen[cl] += 1
            if seen[cl] == 2:
                spans.append((beat_to_fraction(s["start_beat"]), beat_to_fraction(s["end_beat"])))
    for c in out["charts"]:
        keep, k = [], 0
        for n in c["notes"]:
            b = beat_to_fraction(by_id[n["event"]]["beat"])
            if any(a <= b < z for a, z in spans):
                k += 1
                if k % 2 == 0:
                    continue
            keep.append(n)
        c["notes"] = keep
    return out


def corrupt_unsupported(doc: dict) -> dict:
    """Half of every tier's notes point at events with confidence 0."""
    out = copy.deepcopy(doc)
    by_id = {e["id"]: e for e in out["events"]}
    for c in out["charts"]:
        for i, n in enumerate(c["notes"]):
            if i % 2 == 0:
                by_id[n["event"]]["confidence"] = 0.0
    return out


def corrupt_swap_layers(doc: dict) -> dict:
    """Every other note moves to an event of another stem at the same grid position."""
    out = copy.deepcopy(doc)
    by_id = {e["id"]: e for e in out["events"]}
    for c in out["charts"]:
        for i, n in enumerate(c["notes"]):
            if i % 2:
                continue
            stem = by_id[n["event"]]["stem"]
            other = [m for m in n.get("merged_events", []) if by_id[m]["stem"] != stem]
            if other:
                rest = [m for m in n.get("merged_events", []) if m != other[0]]
                n["event"], n["merged_events"] = other[0], [*rest, n["event"]]
                n["type"] = "tap"
                n.pop("end_beat", None)
    return out


def corrupt_thin_loud(doc: dict) -> dict:
    """Drop every other note in the sections above the median intensity."""
    out = copy.deepcopy(doc)
    by_id = {e["id"]: e for e in out["events"]}
    vals = [s["intensity"] for s in out["sections"] if s.get("intensity") is not None]
    if not vals:
        return out
    med = float(np.median(vals))
    spans = [
        (beat_to_fraction(s["start_beat"]), beat_to_fraction(s["end_beat"]))
        for s in out["sections"]
        if s.get("intensity") is not None and s["intensity"] > med
    ]
    for c in out["charts"]:
        keep, k = [], 0
        for n in c["notes"]:
            b = beat_to_fraction(by_id[n["event"]]["beat"])
            if any(a <= b < z for a, z in spans):
                k += 1
                if k % 2 == 0:
                    continue
            keep.append(n)
        c["notes"] = keep
    return out


def corruption_table(
    doc: dict, env: Envelope | None, truth_events: list[dict] | None = None
) -> dict[str, dict[str, dict]]:
    """{corruption: {tier: metrics}} for the original and each corruption."""
    hardest = max(doc["charts"], key=lambda c: c["level"])["id"]
    variants = {
        "original": doc,
        "shift_15ms": corrupt_shift(doc, 15.0),
        "shift_30ms": corrupt_shift(doc, 30.0),
        "shift_60ms": corrupt_shift(doc, 60.0),
        "loop_bar": corrupt_loop_bar(doc),
        f"drop_downbeats_{hardest}": corrupt_drop_downbeats(doc, hardest),
        "thin_repeats": corrupt_thin_repeats(doc),
        "unsupported": corrupt_unsupported(doc),
        "swap_layers": corrupt_swap_layers(doc),
        "thin_loud": corrupt_thin_loud(doc),
    }
    table = {}
    for name, d in variants.items():
        rows = chart_song(d, env, truth_events)
        for r in rows.values():
            r.pop("_onset_match", None)
        table[name] = rows
    return table


def envelope_for(chart_path) -> Envelope:
    """The bias-corrected onset envelope of the canonical audio a chart file points at."""
    from pathlib import Path

    from m2m import audio as audio_io
    from m2m import lattice, stage6
    from m2m.jsonio import read_json

    chart_path = Path(chart_path)
    doc = read_json(chart_path)
    audio = audio_io.load(chart_path.parent / doc["audio"]["canonical_file"])
    if audio_io.pcm_sha256(audio.pcm) != doc["audio"]["pcm_sha256"]:
        raise ValueError("canonical audio does not match the chart's pcm_sha256")
    return stage6.onset_envelope(audio, lattice.settings(None))


POOLED_KEYS = (
    "density_err",
    "subset_consistency",
    "repeat_consistency",
    "supported_notes",
    "downbeat_coverage",
    "layer_purity",
    "pacing_corr",
    "anchored_offset_ms",
    *(f"onset_support_{t}ms" for t in SUPPORT_TOLERANCES_MS),
)


def aggregate_bench(tier_rows: dict[str, list[dict]]) -> dict[str, float | None]:
    """Per-tier keys ('note_precision_10ms.easy') and keys pooled over tiers and songs.

    Note precision pools matched notes over every note; the other keys are means over
    (song, tier) rows that have a value."""
    out: dict[str, float | None] = {}
    all_match = []
    for tier, rows in sorted(tier_rows.items()):
        matches = [r["_onset_match"] for r in rows if "_onset_match" in r]
        all_match += matches
        if matches:
            out.update(aggregate_onset_match(matches, f".{tier}"))
        for k in POOLED_KEYS:
            vals = [r[k] for r in rows if r.get(k) is not None]
            out[f"{k}.{tier}"] = float(np.mean(vals)) if vals else None
        out[f"notes.{tier}"] = float(np.mean([r["notes"] for r in rows])) if rows else None
    if all_match:
        out.update(aggregate_onset_match(all_match))
    for k in (
        "downbeat_coverage",
        "layer_purity",
        "pacing_corr",
        *(f"onset_support_{t}ms" for t in SUPPORT_TOLERANCES_MS),
    ):
        vals = [r[k] for rows in tier_rows.values() for r in rows if r.get(k) is not None]
        out[k] = float(np.mean(vals)) if vals else None
    return out
