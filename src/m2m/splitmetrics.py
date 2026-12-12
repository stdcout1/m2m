"""Metrics for split charts: each instrument's charts against that instrument's truth.

m2m.bench matches events by class across all stems, so a bass note found in the guitar stem
counts as found. A split chart must play its own instrument, so here a chart of instrument
X is matched only against truth events whose `stem` is X (the dataset's parts: Tier A's
true stems, tier_b_slakh_split's summed Slakh parts).

Onsets. Chart notes and truth events of one part within MERGE_MS of the first are one onset
at the first one's time (the lattice merges at 20 ms too), so a chord, a kick with a hi-hat,
a strummed chord or a flam is one thing to hit. On the grid a chord's notes share one time;
judged on measured time they sit a few ms apart, and without the same merge as the truth each
of them but one would count as a false onset. Times are what a player is judged against: the
note's `time_basis` (grid or measured sample).

Tight truth. Timing statistics at 5 and 10 ms mean something only where the truth is timed
that well: an onset is tight unless one of its events comes from a stem whose audio start
is only approximately known (tier_b_slakh_split's truth.slakh_loose and
truth.slakh_unaligned; tier_b_rwc_p_split's truth.rwc_midi, MIDI warped onto a recording by
DTW; tier_b_vocal_construct's truth.vocal_ref_loose, a vocal note whose relative-level
onset is not robust or that one annotator lacks) or is a soft attack
(metrics.SOFT_CLASSES). `*_tight` metrics drop loose truth onsets and the chart onsets matched to them at 50 ms (ignored regions).

Per (song, instrument, tier), from `score_chart`:

| key | meaning |
|---|---|
| counts[tol] | (tp, fp, fn) of chart onsets against the part's truth onsets, one-to-one |
| counts_tight[tol] | the same on tight truth only |
| counts_pitched[tol] | pitched charts: against every pitched part's truth (drums aside), so precision_pitched minus precision is the share of real notes given to the wrong instrument |
| errors_ms / errors_tight_ms | signed error (chart minus truth) of pairs matched at 50 ms |
| bleed | chart onsets unmatched at 50 ms that lie within 50 ms of another part's truth |
| lane_steps, lane_agree, lane_reversals | pitched charts, successive matched single-note onsets with a single truth pitch where the true pitch changes: steps, steps whose lane moves the same way, steps whose lane moves the other way |
| lane_repeat_steps, lane_repeat_agree | the same where the true pitch repeats: steps, and steps that keep the lane |
| drum_lane_notes, drum_lane_ok | drum charts: notes at matched onsets, and those whose lane's class sounds there (the hi-hat lane's ride, with split_v1's ride_lane: a `cymbal`) |
| holds, holds_ok | hold notes at matched onsets, and those whose truth note lasts at least half the hold |

Holds, the way track C measures them (m2m.chartmetrics: hold_precision/recall at 5, 10, 20
and 50 ms, sustain_coverage, hold_spill, hold_overlap, hold_time_share; `hold_scores`), but
per instrument: each split chart's holds against the sustained sounds of its own part only.
A drum chart's kick holds are kicks held for the 808 each one starts, which chartmetrics counts
as a bass sound (sound_family), so they are matched to the bass part's sustains (track S's 808
set: the 808s its case spec derives); its cymbal and hi-hat holds (a crash's ring, an open
hi-hat's) to the drum part's own rings, where the truth measures them (track E's tier_a_ring),
and are unscored where it does not (every Tier B truth: chartmetrics.scored_families), never
spill. Rows carry them under `holdm`. On Tier B the drum part's crash rings come from track E's
ring truth beside the case's truth (`truth.rings.json`, scripts/track_e/ring_truth.py: the
ring bench's crash rings, bounded by each crash note alone on B's renders), merged by
`with_ring_truth`; a case without one keeps its crash holds unscored.

`aggregate` pools counts over songs (precision, recall, F1 per tolerance; timing bias, p50,
p95, p99 of |error| after removing the bias, as bench/BENCHMARK.md defines timing_p95_ms).
Corruptions (`corrupt_*`) act on the parsed onsets; tests/test_splitmetrics.py checks that
each metric moves under its corruption (bench/BENCHMARK.md, "Validate each chart metric").
"""

from __future__ import annotations

import copy
import random
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from m2m import chartmetrics, metrics, split
from m2m.jsonio import read_json
from m2m.timebase import TempoMap, beat_to_fraction

TOLERANCES_MS = metrics.TOLERANCES_MS
MERGE_MS = 20.0
# Truth not known to 3 ms: Slakh stems a constant fits loosely or not at all, RWC-P's aligned MIDI,
# rendered notes whose attack rises slowly (m2m.tier_b_gigamidi), aligned MIDI (m2m.align), and
# vocal notes the labeller cannot time to 3 ms (m2m.vocal_ref, track V).
LOOSE_SOURCES = frozenset(
    {
        "truth.slakh_loose",
        "truth.slakh_unaligned",
        "truth.rwc_midi",
        "truth.render_soft",
        "truth.aligned_midi",
        "truth.vocal_ref_loose",
    }
)
PRESENT_MIN_ONSETS = 16  # a part with fewer truth onsets in a song is "absent"
# Track E's crash rings of a case's truth, beside truth.chart.json (with_ring_truth).
RING_TRUTH = "truth.rings.json"
RINGS_MEASURED = "_rings_measured"  # in memory only: the truth knows every drum ring
ALL_FAMILIES = frozenset({"bass", "drums", "melodic"})


@dataclass
class Onset:
    sample: float
    tight: bool = True
    pitches: tuple[int, ...] = ()
    classes: tuple[str, ...] = ()
    duration: int | None = None  # truth: longest duration_samples
    lanes: tuple[int | None, ...] = ()  # chart: lanes of its notes
    holds: tuple[int, ...] = ()  # chart: hold lengths in samples


@dataclass
class ChartOnsets:
    instrument: str
    tier: str
    level: float
    onsets: list[Onset] = field(default_factory=list)
    # drum charts: lane -> the truth classes its pieces sound (stats.lanes.map; the ride on
    # the hi-hat's lane with split_v1's ride_lane is a truth `cymbal`); empty: DRUM_LANES
    lane_classes: dict[int, frozenset[str]] = field(default_factory=dict)


# ------------------------------------------------------------------------------------ #
# Parsing
# ------------------------------------------------------------------------------------ #


def truth_onsets(events: list[dict], part: str | set[str], sr: int) -> list[Onset]:
    parts = {part} if isinstance(part, str) else set(part)
    evs = sorted((e for e in events if e["stem"] in parts), key=lambda e: e["sample"])
    w = MERGE_MS * sr / 1000.0
    out: list[Onset] = []
    group: list[dict] = []

    def flush():
        if not group:
            return
        out.append(
            Onset(
                sample=float(group[0]["sample"]),
                tight=all(
                    e.get("source") not in LOOSE_SOURCES and e["class"] not in metrics.SOFT_CLASSES
                    for e in group
                ),
                pitches=tuple(sorted({e["pitch_midi"] for e in group if "pitch_midi" in e})),
                classes=tuple(sorted({e["class"] for e in group})),
                duration=max((e.get("duration_samples") or 0 for e in group), default=0) or None,
            )
        )

    for e in evs:
        if group and e["sample"] - group[0]["sample"] > w:
            flush()
            group = []
        group.append(e)
    flush()
    return out


def chart_onsets(chart: dict, by_id: dict[str, dict], tempo_map: dict, sr: int) -> ChartOnsets:
    tm = TempoMap(tempo_map["anchors"])
    times = metrics.note_samples(chart, by_id, tempo_map) if chart["notes"] else np.array([])
    w = MERGE_MS * sr / 1000.0
    groups: list[tuple[float, list[tuple[dict, dict]]]] = []
    for t, n in sorted(
        zip((float(x) for x in times), chart["notes"], strict=True), key=lambda x: x[0]
    ):
        if not groups or t - groups[-1][0] > w:
            groups.append((t, []))
        groups[-1][1].append((n, by_id[n["event"]]))
    out = ChartOnsets(split.chart_instrument(chart), chart["tier"], chart["level"])
    lane_map = ((chart.get("stats") or {}).get("lanes") or {}).get("map")
    if isinstance(lane_map, dict) and split.RIDE in lane_map:
        classes: dict[int, set[str]] = {}
        for piece, lane in lane_map.items():
            classes.setdefault(int(lane), set()).add("cymbal" if piece == split.RIDE else piece)
        out.lane_classes = {k: frozenset(v) for k, v in classes.items()}
    for t, notes in groups:
        holds = []
        for n, e in notes:
            if n["type"] == "hold" and "end_beat" in n:
                start = tm.grid_sample(beat_to_fraction(e["beat"]))
                holds.append(int(tm.grid_sample(beat_to_fraction(n["end_beat"])) - start))
        out.onsets.append(
            Onset(
                sample=t,
                pitches=tuple(sorted({e["pitch_midi"] for _n, e in notes if "pitch_midi" in e})),
                classes=tuple(sorted({e["class"] for _n, e in notes})),
                lanes=tuple(n["lane"] for n, _e in notes),
                holds=tuple(holds),
            )
        )
    return out


def song_charts(doc: dict) -> dict[str, list[ChartOnsets]]:
    """Parsed charts per instrument (MIX included), easiest first."""
    by_id = {e["id"]: e for e in doc["events"]}
    sr = doc["audio"]["sample_rate"]
    return {
        inst: [chart_onsets(c, by_id, doc["tempo_map"], sr) for c in group]
        for inst, group in split.group_by_instrument(doc["charts"]).items()
    }


# ------------------------------------------------------------------------------------ #
# Scoring
# ------------------------------------------------------------------------------------ #


def _pairs(ref: list[Onset], est: list[Onset], sr: int, tol: float) -> list[tuple[int, int]]:
    return metrics._match(
        np.array([o.sample for o in ref]), np.array([o.sample for o in est]), sr, tol
    )


def _sign(x: float) -> int:
    return (x > 0) - (x < 0)


def score_chart(
    chart: ChartOnsets,
    truth: list[Onset],
    others: list[Onset],
    sr: int,
    pitched: list[Onset] | None = None,
) -> dict:
    est = chart.onsets
    out: dict = {"n_chart": len(est), "n_truth": len(truth)}
    out["counts"] = {}
    for tol in TOLERANCES_MS:
        tp = len(_pairs(truth, est, sr, tol))
        out["counts"][tol] = (tp, len(est) - tp, len(truth) - tp)
    if pitched is not None:  # any pitched part: a real note, whichever instrument plays it
        out["counts_pitched"] = {}
        for tol in TOLERANCES_MS:
            tp = len(_pairs(pitched, est, sr, tol))
            out["counts_pitched"][tol] = (tp, len(est) - tp, len(pitched) - tp)
    p50 = _pairs(truth, est, sr, 50.0)
    out["errors_ms"] = [(est[j].sample - truth[i].sample) * 1000.0 / sr for i, j in p50]

    # Tight truth: drop loose truth onsets and the chart onsets matched to them.
    loose_est = {j for i, j in p50 if not truth[i].tight}
    t_ref = [o for o in truth if o.tight]
    t_est = [o for j, o in enumerate(est) if j not in loose_est]
    out["counts_tight"] = {}
    for tol in TOLERANCES_MS:
        tp = len(_pairs(t_ref, t_est, sr, tol))
        out["counts_tight"][tol] = (tp, len(t_est) - tp, len(t_ref) - tp)
    out["errors_tight_ms"] = [
        (est[j].sample - truth[i].sample) * 1000.0 / sr for i, j in p50 if truth[i].tight
    ]

    matched_est = {j for _i, j in p50}
    unmatched = [o for j, o in enumerate(est) if j not in matched_est]
    near = _pairs(others, unmatched, sr, 50.0) if others and unmatched else []
    out["bleed"] = len(near)
    out["unmatched"] = len(unmatched)

    # Lanes and holds, on onsets matched at 50 ms, in time order.
    pairs = sorted(p50, key=lambda ij: est[ij[1]].sample)
    drums = chart.instrument == "drums"
    steps = agree = rev = rsteps = ragree = 0
    prev = None
    for i, j in pairs if not drums else []:
        o, t = est[j], truth[i]
        single = len(o.lanes) == 1 and o.lanes[0] is not None and len(t.pitches) == 1
        if single and prev is not None:
            dl, dp = _sign(o.lanes[0] - prev[0]), _sign(t.pitches[0] - prev[1])
            if dp:
                steps += 1
                agree += dl == dp
                rev += dl == -dp
            else:
                rsteps += 1
                ragree += dl == 0
        prev = (o.lanes[0], t.pitches[0]) if single else None
    out["lane_steps"], out["lane_agree"], out["lane_reversals"] = steps, agree, rev
    out["lane_repeat_steps"], out["lane_repeat_agree"] = rsteps, ragree
    lane_classes = chart.lane_classes or {v: frozenset({k}) for k, v in split.DRUM_LANES.items()}
    dn = dok = 0
    for i, j in pairs if drums else []:
        for lane in est[j].lanes:
            if lane is None or lane not in lane_classes:
                continue
            dn += 1
            dok += any(c in truth[i].classes for c in lane_classes[lane])
    out["drum_lane_notes"], out["drum_lane_ok"] = dn, dok
    holds = hok = 0
    for i, j in pairs:
        for length in est[j].holds:
            holds += 1
            hok += (truth[i].duration or 0) >= 0.5 * length
    out["holds"], out["holds_ok"] = holds, hok
    return out


def with_ring_truth(truth_doc: dict, case_dir: Path) -> tuple[dict, int]:
    """The truth with track E's crash rings (RING_TRUTH in `case_dir`, if any) as the
    `duration_samples` of its cymbal events, and how many it gave. The rings are measured on
    the case's own audio: a file written for other audio (another pcm_sha256) or naming an
    event the truth lacks or that is no drum cymbal fails. An event with a length keeps it.
    The returned truth is marked as measuring the drum rings (RINGS_MEASURED), so a song
    without a crash ring scores its crash holds too (hold_scores), as false ones."""
    path = Path(case_dir) / RING_TRUTH
    if not path.exists():
        return truth_doc, 0
    rings = read_json(path)
    if rings["truth_pcm_sha256"] != truth_doc["audio"]["pcm_sha256"]:
        raise ValueError(f"{path}: written for other audio than {case_dir}'s truth")
    out = copy.copy(truth_doc)
    by_id = {e["id"]: e for e in truth_doc["events"]}
    events, given = [], 0
    for eid in rings["events"]:
        e = by_id.get(eid)
        if e is None or e["stem"] != "drums" or e["class"] != "cymbal":
            raise ValueError(f"{path}: {eid!r} is no drum cymbal event of the truth")
    for e in truth_doc["events"]:
        r = rings["events"].get(e["id"])
        if r is not None and not e.get("duration_samples"):
            e = {**e, "duration_samples": int(r["duration_samples"])}
            given += 1
        events.append(e)
    out["events"] = events
    out[RINGS_MEASURED] = True
    return out, given


def hold_scores(doc: dict, truth_doc: dict, case_spec: dict | None = None) -> dict:
    """{instrument: {tier: chartmetrics.hold_rows}}: each split chart's holds against the
    sustained sounds of its own part, with the truth's tempo map for the tiers' minimum
    lengths. A drum chart's: the bass part's (its kicks' 808s) and the drum part's rings (its
    crashes and open hi-hats), each hold in its own family; cymbal and hi-hat holds unscored
    where the truth measures no ring."""
    sr = truth_doc["audio"]["sample_rate"]
    sustains = chartmetrics.truth_sustains(
        truth_doc["events"], case_spec, sr, truth_doc["audio"].get("num_samples")
    )
    # a truth with track E's ring truth judges every hold, a song without a crash ring too
    scored = set(ALL_FAMILIES) if truth_doc.get(RINGS_MEASURED) else None
    by_id = {e["id"]: e for e in doc["events"]}
    out: dict = {}
    for c in doc["charts"]:
        inst = split.chart_instrument(c)
        if inst in (split.MIX, split.LEAD) or c.get("piece"):
            continue
        if inst == "drums":
            ring = chartmetrics.DRUM_RING_FAMILY
            own = [
                x
                for x in sustains
                if x[2] == chartmetrics.DRUM_SUSTAIN_STEM or (x[2] == "drums" and x[3] == ring)
            ]
        else:
            own = [x for x in sustains if x[2] == inst]
        row = chartmetrics.hold_rows(
            {**c, "id": c["tier"]},
            by_id,
            doc,
            own,
            beat_map=truth_doc.get("tempo_map"),
            scored=scored,
        )
        out.setdefault(inst, {})[c["tier"]] = row
    return out


def score_song(
    doc: dict, truth_doc: dict, parts: tuple[str, ...], case_spec: dict | None = None
) -> dict:
    """{instrument: {"present": bool, "charted": bool, "tiers": {tier: score_chart}}} for
    the parts the truth knows, plus LEAD (scored against every pitched part but bass). Each
    tier's row carries its hold metrics under `holdm` (hold_scores)."""
    sr = truth_doc["audio"]["sample_rate"]
    tev = truth_doc["events"]
    charts = song_charts(doc)
    holds = hold_scores(doc, truth_doc, case_spec)
    out: dict = {}
    # Every part the truth knows, every instrument charted (a chart of a part that does not
    # play is a presence error), and the lead.
    extra = [i for i in charts if i not in parts and i not in (split.MIX, split.LEAD)]
    pitched_parts = {p for p in parts if p != "drums"}
    pitched = truth_onsets(tev, pitched_parts, sr) if pitched_parts else []
    for inst in (*parts, *extra, split.LEAD):
        if inst == split.LEAD:
            own: set[str] = {p for p in parts if p in split.PITCHED and p != "bass"}
            if not own or inst not in charts:
                continue
        else:
            own = {inst}
        truth = truth_onsets(tev, own, sr)
        others = truth_onsets(tev, set(parts) - own, sr)
        row = {
            "present": len(truth) >= PRESENT_MIN_ONSETS,
            "charted": any(c.onsets for c in charts.get(inst, [])),
            "n_truth": len(truth),
            "tiers": {},
        }
        for c in charts.get(inst, []):
            row["tiers"][c.tier] = score_chart(
                c, truth, others, sr, pitched if inst != "drums" else None
            )
            if c.tier in holds.get(inst, {}):
                row["tiers"][c.tier]["holdm"] = holds[inst][c.tier]
        out[inst] = row
    return out


def fix_hold_keys(holdm: dict) -> dict:
    """JSON turns the tolerance keys of `_hold_match` into strings; chartmetrics wants ints."""
    raw = holdm.get("_hold_match")
    if raw:
        for key in ("precision", "recall"):
            raw[key] = {int(k): v for k, v in raw[key].items()}
    return holdm


def pooled_holds(rows: list[dict]) -> dict:
    """Track C's hold metrics pooled over songs (chartmetrics.aggregate_hold_match), with the
    hold count, and hold_overlap and hold_time_share averaged over songs with charts."""
    hm = [fix_hold_keys(r["holdm"]) for r in rows if r.get("holdm")]
    if not hm:
        return {}
    raw = [h["_hold_match"] for h in hm if "_hold_match" in h]
    out = chartmetrics.aggregate_hold_match(raw) if raw else {}
    out["n_holds"] = sum(h["holds"] for h in hm)
    out["n_holds_unscored"] = sum(h.get("holds_unscored", 0) for h in hm)
    out["n_sustains"] = sum(r["n_sustains"] for r in raw)
    for key in ("hold_overlap", "hold_time_share"):
        vals = [h[key] for h in hm if h.get(key) is not None]
        out[key] = float(np.mean(vals)) if vals else None
    return out


# ------------------------------------------------------------------------------------ #
# Aggregation
# ------------------------------------------------------------------------------------ #


def _timing(errors: list[float]) -> dict:
    if not errors:
        return {
            "timing_bias_ms": None,
            "timing_p50_ms": None,
            "timing_p95_ms": None,
            "timing_p99_ms": None,
        }
    e = np.asarray(errors, dtype=float)
    bias = float(np.mean(e))
    a = np.abs(e - bias)
    return {
        "timing_bias_ms": bias,
        "timing_p50_ms": float(np.percentile(a, 50)),
        "timing_p95_ms": float(np.percentile(a, 95)),
        "timing_p99_ms": float(np.percentile(a, 99)),
    }


def pooled(rows: list[dict]) -> dict:
    """Pooled metrics over score_chart rows (songs of one instrument and tier)."""
    out: dict = {"n_songs": len(rows)}
    for suffix, key in (("", "counts"), ("_tight", "counts_tight")):
        for tol in TOLERANCES_MS:
            tp = sum(r[key][tol][0] for r in rows)
            fp = sum(r[key][tol][1] for r in rows)
            fn = sum(r[key][tol][2] for r in rows)
            out[f"precision{suffix}_{tol}ms"] = tp / (tp + fp) if tp + fp else None
            out[f"recall{suffix}_{tol}ms"] = tp / (tp + fn) if tp + fn else None
            out[f"f1{suffix}_{tol}ms"] = 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else None
    if all("counts_pitched" in r for r in rows) and rows:
        for tol in TOLERANCES_MS:
            tp = sum(r["counts_pitched"][tol][0] for r in rows)
            fp = sum(r["counts_pitched"][tol][1] for r in rows)
            out[f"precision_pitched_{tol}ms"] = tp / (tp + fp) if tp + fp else None
    out.update(_timing([x for r in rows for x in r["errors_ms"]]))
    out.update(
        {
            f"{k}_tight": v
            for k, v in _timing([x for r in rows for x in r["errors_tight_ms"]]).items()
        }
    )
    n = sum(r["n_chart"] for r in rows)
    out["n_chart"], out["n_truth"] = n, sum(r["n_truth"] for r in rows)
    out["bleed_rate"] = sum(r["bleed"] for r in rows) / n if n else None
    steps = sum(r["lane_steps"] for r in rows)
    out["lane_contour_agreement"] = sum(r["lane_agree"] for r in rows) / steps if steps else None
    out["lane_reversal_rate"] = sum(r["lane_reversals"] for r in rows) / steps if steps else None
    rs = sum(r["lane_repeat_steps"] for r in rows)
    out["lane_repeat_agreement"] = sum(r["lane_repeat_agree"] for r in rows) / rs if rs else None
    dn = sum(r["drum_lane_notes"] for r in rows)
    out["drum_lane_accuracy"] = sum(r["drum_lane_ok"] for r in rows) / dn if dn else None
    h = sum(r["holds"] for r in rows)
    out["holds"] = h
    out["hold_precision"] = sum(r["holds_ok"] for r in rows) / h if h else None
    out.update(pooled_holds(rows))
    return out


def presence(songs: list[dict]) -> dict:
    """Precision, recall and F1 of charting exactly the parts that play, over (song, part)."""
    tp = fp = fn = 0
    for s in songs:
        for inst, row in s.items():
            if inst == split.LEAD:
                continue
            tp += row["present"] and row["charted"]
            fp += (not row["present"]) and row["charted"]
            fn += row["present"] and not row["charted"]
    return {
        "presence_precision": tp / (tp + fp) if tp + fp else None,
        "presence_recall": tp / (tp + fn) if tp + fn else None,
        "presence_f1": 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else None,
    }


# ------------------------------------------------------------------------------------ #
# Corruptions (on parsed onsets)
# ------------------------------------------------------------------------------------ #


def corrupt_shift(c: ChartOnsets, ms: float, sr: int) -> ChartOnsets:
    out = copy.deepcopy(c)
    for o in out.onsets:
        o.sample += ms * sr / 1000.0
    return out


def corrupt_jitter(c: ChartOnsets, ms: float, sr: int, seed: int = 0) -> ChartOnsets:
    """Each onset moved by a uniform random amount in [-ms, +ms] (ChartGenEval's jitter)."""
    rng = random.Random(seed)
    out = copy.deepcopy(c)
    for o in out.onsets:
        o.sample += rng.uniform(-ms, ms) * sr / 1000.0
    out.onsets.sort(key=lambda o: o.sample)
    return out


def corrupt_drop(c: ChartOnsets, frac: float, seed: int = 0) -> ChartOnsets:
    rng = random.Random(seed)
    out = copy.deepcopy(c)
    out.onsets = [o for o in out.onsets if rng.random() >= frac]
    return out


def corrupt_lanes(c: ChartOnsets, n_lanes: int = 5, seed: int = 0) -> ChartOnsets:
    """Random lanes (same count per onset)."""
    rng = random.Random(seed)
    out = copy.deepcopy(c)
    for o in out.onsets:
        o.lanes = tuple(rng.randrange(n_lanes) if ln is not None else None for ln in o.lanes)
    return out


def corrupt_holds(c: ChartOnsets, length: int, seed: int = 0) -> ChartOnsets:
    """Every onset becomes a hold of `length` samples."""
    out = copy.deepcopy(c)
    for o in out.onsets:
        o.holds = tuple(length for _ in o.lanes) or (length,)
    return out
