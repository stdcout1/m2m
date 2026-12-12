"""Chart metrics beyond the five named in bench/BENCHMARK.md, and their corruption checks (track C).

bench/BENCHMARK.md's chart metrics (anchored_offset_ms, density_err, subset_consistency,
repeat_consistency, supported_notes) are computed by stage 6 (m2m.stage6, m2m.metrics). They
cannot tell whether a note sits on a sound: ChartGenEval found chart-only statistics blind to
whole-chart shifts and kind to looping. Track C adds:

A chart is read one note per event (metrics.one_per_event): the keys of a `keys` chord are
one onset, counted once by every metric here (`notes` too).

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

Holds (long notes; docs/tracks/C.md, "Long notes"). A hold starts at its note's judged time
and ends at the grid time of its `end_beat`. A truth sustained sound is a truth event with
`duration_samples`, one per (stem, class, onset) (a chord is one sound), ending at its longest
voice; tied bass notes are one sound (TIE_MS); on track S's 808 set the 808s are derived from
the case's spec (truth_sustains). Holds
and sounds are matched, covered and spilled only within a stem family (bass, drums, melodic;
a kick's measured length is a bass sound, a cymbal's or hi-hat's ring a drum sound:
sound_family), as track E's long-note scorer. A truth that measures no drum ring (no cymbal or
hi-hat with a duration: every Tier B truth) cannot judge a cymbal or hi-hat hold: those holds
are unscored (scored_families), counted apart, never spill.

- hold_precision_{5,10,20,50}ms: share of holds matched one-to-one to a truth sustained sound
  whose onset is within the tolerance of the hold's start and whose end is within
  max(100 ms, 20 % of its duration) of the hold's end.
- hold_recall_{5,10,20,50}ms: share of truth sustained sounds at least the tier's minimum
  length (HOLD_MIN_BEATS, beats on the truth's tempo map when the bench gives it, so a wrong
  beat level does not move a sound across the line) matched that way.
- sustain_coverage: share of the time inside those sustained sounds (their union per family)
  that the tier's holds of the same family cover. hold_spill: share of hold time outside every
  truth sustained sound of its family.
- holds_unscored: holds of a family the truth cannot judge (scored_families), left out of
  precision and spill.
- hold_overlap: share of holds inside whose span another note of the tier starts (a hold
  overlapping a note: needs a second lane, since lanes are null). hold_lane_overlap: the same
  for notes on the hold's own lane (lanes null: one lane), the tap a player cannot play while
  holding.
- hold_repeat_consistency: as repeat_consistency, on holds' section-relative (start, end).
- hold_time_share: held time over the tier's span. density_err_holds: density_err counting a
  hold as 1 + length / HOLD_BEATS_PER_NOTE notes.

`corruption_table` applies the protocol's corruptions (shift every note by 15, 30, 60 ms;
loop one bar; delete a tier's downbeats) plus four of its own (thin one section of each repeat
cluster; mark half the notes' events unsupported; move every other note to a co-located event
of another stem; thin the louder half of the sections) and six for holds (holds become taps;
hold lengths halved; doubled; every drum tap a 2-beat hold; every hold's event moved to
another stem family; the second section of each repeat cluster loses its holds) and reports every metric on each, so a metric that does not react to
its corruption is caught before it is reported.
"""

from __future__ import annotations

import copy
import math
from bisect import bisect_left, bisect_right
from collections import defaultdict
from fractions import Fraction

import numpy as np
from scipy.stats import spearmanr

from m2m import metrics, split
from m2m.dsp import Envelope
from m2m.timebase import BarGrid, TempoMap, beat_to_fraction, fraction_to_beat

TOLERANCES_MS = metrics.TOLERANCES_MS
SUPPORT_TOLERANCES_MS = (10, 20)
# Minimum hold length per tier, in beats: the default's setting (holds_kick808_absorb, as
# holds_kick808_replace_easy1p5: easy 1.5 since 2026-12-10; 2 before), the recall's threshold.
HOLD_MIN_BEATS = {"easy": 1.5, "normal": 1.5, "hard": 1, "expert": 1}
HOLD_BEATS_PER_NOTE = 2
HOLD_END_TOL_MS = 100.0
HOLD_END_TOL_FRAC = 0.2
# A drum hit's measured length (lattice `sustain`, track E's long_kick808) is the sound it
# starts on this stem,
DRUM_SUSTAIN_STEM = "bass"
# but a cymbal's or a hi-hat's is its own ring on the drum stem (track E's m2m.ring: a crash's
# ring, an open hi-hat's), a drum sound (bench/BENCHMARK.md, `part_hold_*`).
DRUM_RING_CLASSES = frozenset({"cymbal", "hihat"})
DRUM_RING_FAMILY = "drums"
# An 808 that nothing cuts ends where it has faded this far under its peak (amplitude a tenth;
# agreed with track E's long-note scorer). The synthesizer renders it to 35 dB down, near
# silence under any accompaniment.
RING_OUT_DB = 20.0
DRUM_CLASSES = frozenset({"kick", "snare", "hihat", "cymbal", "tom", "click"})
SOUND_FAMILIES = {"bass": "bass", "drums": "drums"}  # any other stem: melodic
# Ties (agreed with track E, 2026-12-10): a truth note that starts within TIE_MS of the end of a
# note with the same stem, class and pitch continues it: one sound, from the first onset to the
# last end. Only where the truth's renderer does not re-attack a tie (each event's `source`):
# m2m.synth and E-GMD's renderer ramp the next note in under the last one's release; Slakh's
# sampler re-attacks. Bass stem only for now: the human's rule is about the bass sound ("a long
# note continues through a kick ... where the 808 or bass sound goes on"), and the start test
# was measured there (trap's 24 ties rise 0.6 to 2.6 dB on the true stem; its new bass notes
# 28 dB and more).
TIE_MS = 2.0
TIE_SOURCES = frozenset({"truth.synth", "truth.egmd"})
TIE_STEMS = frozenset({"bass"})


def is_whole_song(chart_id: str) -> bool:
    """A whole-song chart's id is a plain tier ("hard"); a split chart's is
    "<instrument>.<tier>" (split.chart_id)."""
    return "." not in chart_id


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


# ------------------------------------------------------------------------------------ #
# Holds
# ------------------------------------------------------------------------------------ #


def hold_spans(chart: dict, by_id: dict[str, dict], tempo_map: dict) -> list[tuple]:
    """(start sample, end sample, start beat, end beat) per hold, in note order."""
    if not chart["notes"]:
        return []
    tm = TempoMap(tempo_map["anchors"])
    t = note_times(chart, by_id, tempo_map)
    out = []
    for s, n in zip(t, chart["notes"], strict=True):
        if n["type"] != "hold":
            continue
        b, e = beat_to_fraction(by_id[n["event"]]["beat"]), beat_to_fraction(n["end_beat"])
        out.append((float(s), float(tm.grid_sample(e)), b, e))
    return out


def sound_family(stem: str, cls: str) -> str:
    """The stem family a sustained sound is matched in: bass, drums or melodic (other, guitar,
    piano, vocals, the mixture), as track E's long-note scorer. A drum hit with a length belongs
    to the stem its length was measured on: a kick's 808 is a bass sound (DRUM_SUSTAIN_STEM),
    never the pad that starts on the same downbeat; a crash's or open hi-hat's ring is a drum
    sound (DRUM_RING_CLASSES)."""
    if cls in DRUM_RING_CLASSES:
        return DRUM_RING_FAMILY
    if cls in DRUM_CLASSES:
        stem = DRUM_SUSTAIN_STEM
    return SOUND_FAMILIES.get(stem, "melodic")


def scored_families(sustains: list[tuple]) -> set[str] | None:
    """The families whose holds a truth can score: all (None), but the drum rings only where
    the truth measures them (a sustained sound of DRUM_RING_FAMILY). Tier B's truths give no
    cymbal or hi-hat a length; track E's tier_a_ring gives every ringing hit one."""
    if any(x[3] == DRUM_RING_FAMILY for x in sustains):
        return None
    return {"bass", "melodic"}


def hold_families(chart: dict, by_id: dict[str, dict]) -> list[str]:
    """sound_family of each hold's event, in note order (parallel to hold_spans)."""
    return [
        sound_family(by_id[n["event"]]["stem"], by_id[n["event"]]["class"])
        for n in chart["notes"]
        if n["type"] == "hold"
    ]


def merge_ties(truth_events: list[dict], sr: int | None = None) -> list[tuple[int, int, str, str]]:
    """(onset, end, stem, class) of each truth event with a duration, ties merged: on TIE_STEMS,
    for events whose `source` is in TIE_SOURCES, a note starting within TIE_MS (either side) of
    the end of a note with the same stem, class and pitch continues it; a chain of ties is one
    sound. Without `sr` only exact ties merge."""
    tol = TIE_MS * sr / 1000.0 if sr else 0.0
    out: list[tuple[int, int, str, str]] = []
    chains: dict[tuple, list[tuple[int, int]]] = defaultdict(list)
    for e in truth_events:
        d = e.get("duration_samples")
        # a cymbal hit the truth names a ride rings, but it is a tap: no sustained sound (the
        # human, "Long notes, ride stays": docs/DECISIONS.md, "Ridden crashes")
        if not d or e.get("cymbal") == "ride":
            continue
        s, end = int(e["sample"]), int(e["sample"]) + int(d)
        if (
            e["stem"] in TIE_STEMS
            and e.get("source") in TIE_SOURCES
            and e.get("pitch_midi") is not None
        ):
            chains[(e["stem"], e["class"], e["pitch_midi"])].append((s, end))
        else:
            out.append((s, end, e["stem"], e["class"]))
    for (stem, cls, _pitch), notes in chains.items():
        notes.sort()
        cur_s, cur_e = notes[0]
        for s, end in notes[1:]:
            if abs(s - cur_e) <= tol:
                cur_e = max(cur_e, end)
            else:
                out.append((cur_s, cur_e, stem, cls))
                cur_s, cur_e = s, end
        out.append((cur_s, cur_e, stem, cls))
    return out


def truth_sustains(
    truth_events: list[dict],
    case_spec: dict | None = None,
    sr: int | None = None,
    num_samples: int | None = None,
) -> list[tuple[int, int, str, str]]:
    """Distinct truth sustained sounds: (onset, end, stem, family), one per (stem, class,
    onset), so a chord is one sound and a pad and a bowed note starting together are two.
    Tied bass notes are one sound first (merge_ties).

    On track S's 808 set (`case_spec` with `decay_s`; needs `sr` and `num_samples`) the 808s
    carry no duration. An 808 starts where the bass starts a sound: a bass-stem truth event, or
    a kick in a case whose kicks are 808s (not `layered`). It ends at the next such start (the
    next 808 cuts it: synth_808.render), or where it has faded RING_OUT_DB under its peak
    (decay_end_s), whichever is first, and at the audio's end. A kick that starts no bass sound
    (a drum-stem kick of a layered case) never ends it: a long note continues through a kick
    inside it where the 808 goes on (the human, 2026-12-10). The fade decides only the last
    808 (a ring-out) on today's set. The derived 808s replace the bass stem's truth there, as
    in track E's scorer."""
    s808 = bool(case_spec) and "decay_s" in case_spec
    best: dict[tuple[str, str, int], int] = {}
    for s, end, stem, cls in merge_ties(truth_events, sr):
        if not (s808 and stem == "bass"):
            k = (stem, cls, s)
            best[k] = max(best.get(k, 0), end)
    out = [(s, end, stem, sound_family(stem, c)) for (stem, c, s), end in best.items()]
    if s808:
        layered = bool(case_spec.get("layered"))
        starts = sorted(
            {
                int(e["sample"])
                for e in truth_events
                if (e["class"] == "kick" and not layered) or e["stem"] == "bass"
            }
        )
        ring = int(decay_end_s(case_spec) * sr)
        for k, s in enumerate(starts):
            cut = starts[k + 1] if k + 1 < len(starts) else num_samples
            out.append((s, min(cut, s + ring, num_samples), "bass", "bass"))
    return sorted(out)


def decay_end_s(case_spec: dict, db: float = RING_OUT_DB) -> float:
    """Seconds from an 808's start until synth_808's rendered envelope (exp(-t / decay_s),
    then tanh saturation by `drive`) is `db` under its peak; at most the 4 decay times the
    synthesizer renders. Saturation holds a driven 808 up: dist_140's 20 dB point is 3.7
    decay times, not ln(10)."""
    a = 10.0 ** (-db / 20.0)
    drive = float(case_spec.get("drive") or 0.0)
    x = math.atanh(a * math.tanh(drive)) / drive if drive > 0 else a
    tau = float(case_spec["decay_s"])
    return min(tau * math.log(1.0 / x), 4.0 * tau)


def hold_match(
    holds: list[tuple],
    sustains: list[tuple],
    sr: int,
    tol_ms: float,
    families: list[str] | None = None,
) -> int:
    """Holds matched one-to-one to sustained sounds (onset within tol_ms of the start, end
    within max(HOLD_END_TOL_MS, HOLD_END_TOL_FRAC of the duration)); closest starts first.
    With `families` (one per hold), a hold matches only a sound of its own family."""
    starts = [s[0] for s in sustains]
    tol = tol_ms * sr / 1000.0
    pairs = []
    for i, (hs, he, *_r) in enumerate(holds):
        for j in range(bisect_left(starts, hs - tol), bisect_right(starts, hs + tol)):
            if families is not None and sustains[j][3] != families[i]:
                continue
            ts, te = sustains[j][0], sustains[j][1]
            if abs(he - te) <= max(HOLD_END_TOL_MS * sr / 1000.0, HOLD_END_TOL_FRAC * (te - ts)):
                pairs.append((abs(hs - ts), i, j))
    pairs.sort()
    used_i, used_j, m = set(), set(), 0
    for _d, i, j in pairs:
        if i not in used_i and j not in used_j:
            used_i.add(i)
            used_j.add(j)
            m += 1
    return m


def _union(iv) -> list[tuple[float, float]]:
    out: list[list[float]] = []
    for a, b in sorted((float(a), float(b)) for a, b in iv if b > a):
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [(a, b) for a, b in out]


def _overlap(u: list[tuple[float, float]], v: list[tuple[float, float]]) -> float:
    i = j = 0
    total = 0.0
    while i < len(u) and j < len(v):
        lo, hi = max(u[i][0], v[j][0]), min(u[i][1], v[j][1])
        if hi > lo:
            total += hi - lo
        if u[i][1] < v[j][1]:
            i += 1
        else:
            j += 1
    return total


def hold_overlap(chart: dict, by_id: dict[str, dict]) -> float | None:
    holds = [n for n in chart["notes"] if n["type"] == "hold"]
    if not holds:
        return None
    beats = sorted(beat_to_fraction(by_id[n["event"]]["beat"]) for n in chart["notes"])
    hit = 0
    for n in holds:
        b, e = beat_to_fraction(by_id[n["event"]]["beat"]), beat_to_fraction(n["end_beat"])
        i = bisect_right(beats, b)
        if i < len(beats) and beats[i] < e:
            hit += 1
    return hit / len(holds)


def hold_lane_overlap(chart: dict, by_id: dict[str, dict]) -> float | None:
    """Share of holds inside whose span another note on the hold's own lane starts: a tap a
    player cannot play while holding (track G's playability check). Lanes null (whole-song
    charts) are one lane, so there it equals hold_overlap."""
    holds = [n for n in chart["notes"] if n["type"] == "hold"]
    if not holds:
        return None
    by_lane: dict = defaultdict(list)
    for n in chart["notes"]:
        by_lane[n.get("lane")].append(beat_to_fraction(by_id[n["event"]]["beat"]))
    for v in by_lane.values():
        v.sort()
    hit = 0
    for n in holds:
        beats = by_lane[n.get("lane")]
        b, e = beat_to_fraction(by_id[n["event"]]["beat"]), beat_to_fraction(n["end_beat"])
        i = bisect_right(beats, b)
        if i < len(beats) and beats[i] < e:
            hit += 1
    return hit / len(holds)


def hold_repeat_consistency(
    chart: dict, by_id: dict[str, dict], sections: list[dict]
) -> float | None:
    """Mean Jaccard of holds' section-relative (start, end) between sections of one repeat
    cluster with equal length; pairs where neither section has a hold are skipped."""
    holds = [
        (beat_to_fraction(by_id[n["event"]]["beat"]), beat_to_fraction(n["end_beat"]))
        for n in chart["notes"]
        if n["type"] == "hold"
    ]
    by_cluster: dict[str, list[tuple[Fraction, Fraction]]] = defaultdict(list)
    for s in sections:
        if s.get("repeat_cluster"):
            by_cluster[s["repeat_cluster"]].append(
                (beat_to_fraction(s["start_beat"]), beat_to_fraction(s["end_beat"]))
            )
    scores = []
    for spans in by_cluster.values():
        pats = [(e - s, {(b - s, z - s) for b, z in holds if s <= b < e}) for s, e in spans]
        for i in range(len(pats)):
            for j in range(i + 1, len(pats)):
                (li, pi), (lj, pj) = pats[i], pats[j]
                if li == lj and pi | pj:
                    scores.append(len(pi & pj) / len(pi | pj))
    return float(np.mean(scores)) if scores else None


def hold_rows(
    chart: dict,
    by_id: dict[str, dict],
    doc: dict,
    sustains: list[tuple] | None,
    beat_map: dict | None = None,
    scored: set[str] | None = None,
) -> dict:
    """The hold metrics of one tier; with truth sustains, also the counts behind precision,
    recall, coverage and spill (pooled over songs by aggregate_bench). Sounds are matched,
    covered and spilled within their stem family (sound_family). `beat_map` (the truth's
    tempo map) measures the sounds against the tier's minimum length; default the chart's.
    `scored` (default: scored_families of the sustains; a set: those families) leaves the
    holds of the other families out of precision and spill: `holds_unscored` counts them."""
    sr = doc["audio"]["sample_rate"]
    tm = doc["tempo_map"]
    stats = chart.get("stats", {})
    span = stats.get("span_s", 0.0)
    spans = hold_spans(chart, by_id, tm)
    held_s = math.fsum(e - s for s, e, *_r in spans) / sr
    count = len(chart["notes"]) + math.fsum(
        float(e - b) / HOLD_BEATS_PER_NOTE for *_t, b, e in spans
    )
    row: dict = {
        "holds": len(spans),
        "hold_time_share": held_s / span if span else None,
        "hold_overlap": hold_overlap(chart, by_id),
        "hold_lane_overlap": hold_lane_overlap(chart, by_id),
        "hold_repeat_consistency": hold_repeat_consistency(chart, by_id, doc["sections"]),
        "density_err_holds": metrics.density_err(count, span, stats.get("target_nps", 0.0)),
    }
    if sustains is None:
        return row
    t = TempoMap((beat_map or tm)["anchors"])
    min_beats = Fraction(str(HOLD_MIN_BEATS.get(chart.get("tier", chart["id"]), 1)))
    fams = hold_families(chart, by_id)
    if scored is None:
        scored = scored_families(sustains)
    row["holds_unscored"] = 0
    if scored is not None:
        keep = [f in scored for f in fams]
        row["holds_unscored"] = keep.count(False)
        spans = [h for h, k in zip(spans, keep, strict=True) if k]
        fams = [f for f, k in zip(fams, keep, strict=True) if k]
        sustains = [x for x in sustains if x[3] in scored]
    long_ = [x for x in sustains if t.beat_exact(x[1]) - t.beat_exact(x[0]) >= min_beats]
    hold_time = math.fsum(e - s for s, e, *_r in spans)
    sustain_time = covered = in_truth = 0.0
    for f in sorted(set(fams) | {x[3] for x in sustains}):
        sus_u = _union((x[0], x[1]) for x in long_ if x[3] == f)
        all_u = _union((x[0], x[1]) for x in sustains if x[3] == f)
        hold_u = _union((h[0], h[1]) for h, g in zip(spans, fams, strict=True) if g == f)
        sustain_time += math.fsum(b - a for a, b in sus_u)
        covered += _overlap(sus_u, hold_u)
        in_truth += _overlap(hold_u, all_u)
    raw = {
        "n_holds": len(spans),
        "n_sustains": len(long_),
        "precision": {tol: hold_match(spans, sustains, sr, tol, fams) for tol in TOLERANCES_MS},
        "recall": {tol: hold_match(spans, long_, sr, tol, fams) for tol in TOLERANCES_MS},
        "sustain_time": sustain_time,
        "covered": covered,
        "hold_time": hold_time,
        "spill": hold_time - in_truth,
    }
    row["_hold_match"] = raw
    row.update(aggregate_hold_match([raw]))
    return row


def aggregate_hold_match(rows: list[dict], suffix: str = "") -> dict:
    n_h = sum(r["n_holds"] for r in rows)
    n_s = sum(r["n_sustains"] for r in rows)
    out: dict[str, float | None] = {}
    for tol in TOLERANCES_MS:
        out[f"hold_precision_{tol}ms{suffix}"] = (
            sum(r["precision"][tol] for r in rows) / n_h if n_h else None
        )
        out[f"hold_recall_{tol}ms{suffix}"] = (
            sum(r["recall"][tol] for r in rows) / n_s if n_s else None
        )
    st = math.fsum(r["sustain_time"] for r in rows)
    ht = math.fsum(r["hold_time"] for r in rows)
    out[f"sustain_coverage{suffix}"] = math.fsum(r["covered"] for r in rows) / st if st else None
    out[f"hold_spill{suffix}"] = math.fsum(r["spill"] for r in rows) / ht if ht else None
    return out


def chart_song(
    doc: dict,
    env: Envelope | None,
    truth_events: list[dict] | None = None,
    *,
    truth: dict | None = None,
    case_spec: dict | None = None,
) -> dict[str, dict]:
    """Per tier: the track C metrics plus stage 6's, for one chart document. `truth` (the
    truth chart document) supersedes `truth_events`: its tempo map then measures sustained
    sounds against a tier's minimum hold length, and `case_spec` (the case's synthesis spec,
    case.json "spec") derives the 808s of track S's 808 set (truth_sustains)."""
    sr = doc["audio"]["sample_rate"]
    by_id = {e["id"]: e for e in doc["events"]}
    tm = doc["tempo_map"]
    charts = sorted(doc["charts"], key=lambda c: c["level"])
    if truth is not None:
        truth_events = truth["events"]
    onsets = (
        np.array([e["sample"] for e in truth_events], dtype=np.float64) if truth_events else None
    )
    sustains = (
        truth_sustains(
            truth_events,
            case_spec,
            (truth or doc)["audio"]["sample_rate"],
            (truth or doc)["audio"]["num_samples"],
        )
        if truth_events
        else None
    )
    beat_map = truth["tempo_map"] if truth is not None else None
    out: dict[str, dict] = {}
    for c in charts:
        c = metrics.one_per_event(c)  # a keys chord is one onset (one note per event)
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
        row.update(hold_rows(c, by_id, doc, sustains, beat_map))
        out[c["id"]] = row
    for easier, harder in split.consecutive_tiers(charts):  # within one instrument
        out[easier["id"]]["subset_consistency"] = metrics.subset_consistency(easier, harder)
    return out


# ------------------------------------------------------------------------------------ #
# Corruptions (bench/BENCHMARK.md, "Validate each chart metric before trusting it")
# ------------------------------------------------------------------------------------ #


def _with_new_events(doc: dict, tier_notes: dict[str, list[tuple]]) -> dict:
    """A copy of doc whose listed tiers are replaced by notes on new events (sample, beat, src,
    and optionally the hold's end beat).

    The copy is for metrics only: its new events are judged at their sample (time_basis
    measured) and do not satisfy the format's invariants."""
    out = copy.deepcopy(doc)
    k = 0
    for c in out["charts"]:
        if c["id"] not in tier_notes:
            continue
        notes = []
        for sample, beat, src, *end in sorted(tier_notes[c["id"]], key=lambda x: x[0]):
            eid = f"x{k:06d}"
            k += 1
            out["events"].append(
                {**src, "id": eid, "sample": int(round(sample)), "beat": fraction_to_beat(beat)}
            )
            note = {"event": eid, "type": "tap", "lane": None}
            if end and end[0] is not None:
                note["type"], note["end_beat"] = "hold", fraction_to_beat(end[0])
            notes.append(note)
        c["notes"], c["time_basis"] = notes, "measured"
    return out


def _hold_end(n: dict) -> Fraction | None:
    return beat_to_fraction(n["end_beat"]) if n["type"] == "hold" else None


def corrupt_shift(doc: dict, shift_ms: float) -> dict:
    sr = doc["audio"]["sample_rate"]
    by_id = {e["id"]: e for e in doc["events"]}
    d = shift_ms * sr / 1000.0
    tiers = {}
    for c in doc["charts"]:
        t = note_times(c, by_id, doc["tempo_map"])
        tiers[c["id"]] = [
            (s + d, beat_to_fraction(by_id[n["event"]]["beat"]), by_id[n["event"]], _hold_end(n))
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
            end = _hold_end(n)
            per_bar[start].append((b - start, e, None if end is None else end - start))
        src_bar = max(sorted(per_bar), key=lambda s: len(per_bar[s]))
        pattern = per_bar[src_bar]
        starts = bars.bar_lines(min(per_bar), max(per_bar))
        tiers[c["id"]] = [
            (tm.grid_sample(s + rel), s + rel, e, None if end is None else s + end)
            for s in starts
            for rel, e, end in pattern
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


def corrupt_holds_to_taps(doc: dict) -> dict:
    out = copy.deepcopy(doc)
    for c in out["charts"]:
        for n in c["notes"]:
            n["type"] = "tap"
            n.pop("end_beat", None)
    return out


def corrupt_hold_ends(doc: dict, factor: Fraction) -> dict:
    """Every hold's length times `factor` (its start stays)."""
    out = copy.deepcopy(doc)
    by_id = {e["id"]: e for e in out["events"]}
    for c in out["charts"]:
        for n in c["notes"]:
            if n["type"] == "hold":
                b = beat_to_fraction(by_id[n["event"]]["beat"])
                n["end_beat"] = fraction_to_beat(b + (beat_to_fraction(n["end_beat"]) - b) * factor)
    return out


def corrupt_holds_on_drums(doc: dict, beats: Fraction = Fraction(2)) -> dict:
    """Every tap on a drum event becomes a hold `beats` long."""
    out = copy.deepcopy(doc)
    by_id = {e["id"]: e for e in out["events"]}
    drums = {"kick", "snare", "hihat", "tom", "cymbal", "click"}
    for c in out["charts"]:
        for n in c["notes"]:
            e = by_id[n["event"]]
            if n["type"] == "tap" and e["class"] in drums:
                n["type"] = "hold"
                n["end_beat"] = fraction_to_beat(beat_to_fraction(e["beat"]) + beats)
    return out


def corrupt_holds_cross_family(doc: dict) -> dict:
    """Every hold's event moves to another stem family, times unchanged: a melodic sound
    becomes a kick (whose length is a bass sound), a bass or drum sound a pad on `other`."""
    out = copy.deepcopy(doc)
    by_id = {e["id"]: e for e in out["events"]}
    held = {n["event"] for c in out["charts"] for n in c["notes"] if n["type"] == "hold"}
    for i in held:
        e = by_id[i]
        if sound_family(e["stem"], e["class"]) == "melodic":
            e["stem"], e["class"] = "drums", "kick"
        else:
            e["stem"], e["class"] = "other", "pad"
    return out


def corrupt_thin_repeat_holds(doc: dict) -> dict:
    """In every repeat cluster, the second section's holds become taps."""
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
        for n in c["notes"]:
            b = beat_to_fraction(by_id[n["event"]]["beat"])
            if n["type"] == "hold" and any(a <= b < z for a, z in spans):
                n["type"] = "tap"
                n.pop("end_beat", None)
    return out


def corruption_table(
    doc: dict,
    env: Envelope | None,
    truth_events: list[dict] | None = None,
    *,
    truth: dict | None = None,
    case_spec: dict | None = None,
) -> dict[str, dict[str, dict]]:
    """{corruption: {tier: metrics}} for the original and each corruption (truth arguments
    as chart_song's)."""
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
        "holds_to_taps": corrupt_holds_to_taps(doc),
        "hold_ends_half": corrupt_hold_ends(doc, Fraction(1, 2)),
        "hold_ends_double": corrupt_hold_ends(doc, Fraction(2)),
        "holds_on_drums": corrupt_holds_on_drums(doc),
        "holds_cross_family": corrupt_holds_cross_family(doc),
        "thin_repeat_holds": corrupt_thin_repeat_holds(doc),
    }
    table = {}
    for name, d in variants.items():
        rows = chart_song(d, env, truth_events, truth=truth, case_spec=case_spec)
        for r in rows.values():
            r.pop("_onset_match", None)
            r.pop("_hold_match", None)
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


HOLD_MEAN_KEYS = ("holds", "hold_time_share", "hold_repeat_consistency", "density_err_holds")


def aggregate_bench(tier_rows: dict[str, list[dict]]) -> dict[str, float | None]:
    """Per-chart keys ('note_precision_10ms.easy', 'density_err.drums.easy') and keys pooled
    over the whole-song tiers and songs. Split charts (ids "<instrument>.<tier>") have their
    per-chart keys only: pooled with the whole-song tiers they would make a split profile's
    pooled keys differ from its whole-song charts' (the default's, since it writes split
    charts).

    Note precision pools matched notes over every note, and the hold keys pool holds, sustained
    sounds and time the same way (hold_overlap over holds); the other keys are means over
    (song, tier) rows that have a value."""
    out: dict[str, float | None] = {}
    all_match = []
    for tier, rows in sorted(tier_rows.items()):
        matches = [r["_onset_match"] for r in rows if "_onset_match" in r]
        if is_whole_song(tier):
            all_match += matches
        if matches:
            out.update(aggregate_onset_match(matches, f".{tier}"))
        held = [r["_hold_match"] for r in rows if "_hold_match" in r]
        if held:
            out.update(aggregate_hold_match(held, f".{tier}"))
        n_h = sum(r.get("holds", 0) for r in rows)
        for k in ("hold_overlap", "hold_lane_overlap"):
            hit = math.fsum((r.get(k) or 0.0) * r.get("holds", 0) for r in rows)
            out[f"{k}.{tier}"] = hit / n_h if n_h else None
        for k in HOLD_MEAN_KEYS:
            vals = [r[k] for r in rows if r.get(k) is not None]
            out[f"{k}.{tier}"] = float(np.mean(vals)) if vals else None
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
        vals = [
            r[k]
            for tier, rows in tier_rows.items()
            if is_whole_song(tier)
            for r in rows
            if r.get(k) is not None
        ]
        out[k] = float(np.mean(vals)) if vals else None
    return out
