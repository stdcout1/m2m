"""`heuristic_v1`: rule-based note selection (track C baseline).

Stands in for a learned selector until charts exist in this project's own format. It only
chooses among lattice events; it never creates or moves a time (AGENT.md, invariant 2).

1. Eligible events: `on_grid`, `timing_confidence` at least 0.1 and `confidence` at least 0.5
   (the support threshold: on track E's events, expert notes on less confident events were
   2% true onsets; 1.1.0, was 0.0 in 1.0.0).
   Events inside a section labelled `silence` are dropped (track R: "silence" is measured,
   not guessed).
2. Slots: eligible events grouped by exact grid position (`beat`). Each slot is scored from
   its best event: instrument weight (kick, snare, lead vocal and melody above bass, pads and
   hats), `strength`, `confidence`, `timing_confidence`, metric weight (bar line above beat
   above half beat above finer), and novelty (a sound not heard in the previous bar, or a note
   after a rest).
3. Phrases: each section split into `phrase_bars`-bar spans from its first bar line. Per
   phrase one layer (stem) is chosen: the one whose best K slots score highest, K being the
   hardest tier's budget for that phrase, so a layer must both sound good and be dense enough
   to carry the phrase. A layer is kept from the previous phrase unless another beats it by
   `layer_switch_margin`. Slots containing an event of the chosen layer get `layer_bonus`,
   and the layer's event represents the slot.
4. Density: a tier's mean target (notes per second over the span of eligible slots) is
   spread over phrases in proportion to duration times an intensity weight,
   `intensity_floor + (1 - intensity_floor) * I`, I being the section's intensity rescaled
   within the song (track R: intensity is reliable as an order within a song, and a flat
   master compresses its range, so the rescaling divides by at least
   `intensity_min_range`). A phrase that cannot fill its share hands the rest to the others,
   each capped at `max_overfill` times its own share. Each phrase's share rounds to whole
   notes (`alloc_rounding: phrase`), or the tier's total does and the largest remainders take
   the rest (`total`, 1.4.0).
5. Tiers, hardest first: greedy by score within each phrase under its budget, the tier's
   finest subdivision (a slot's grid denominator at most `max_divisor`, and consecutive notes
   at least 1/max_divisor beat apart) and an optional `min_gap_ms`. Each easier tier is chosen
   the same way from the notes of the tier above, so it is a strict subset of it. A tier with
   `all` (1.4.0; m2m.backends.derive.ladder_targets' expert) takes every slot of its pool
   within its `max_divisor`, with no pacing. A tier with `part_min_confidence` (1.5.0) takes
   a slot whose events all carry `from_part` (split_v1's whole-song pool: a part's onset where
   the lattice has none) only when one of them is at least that confident; a tier with
   `part_offbeat: false` sets aside the events whose `from_part` is `offbeat` (a sparse part's
   onset between beats, split_v1's `mix_pool_offbeat_max`): it takes no slot of such events
   alone and ranks a slot holding one by its other events (their score, and the layer bonus
   if one is the phrase's layer). A tier with `part_fill` (1.6.0; `_fill`) takes, after the
   holds (7), the tier above's slots in its stretches without a note longer than `gap_s`
   seconds, longest stretch first, the best-ranked slot of the stretch's middle half (1.6.1);
   a slot of `from_part` events alone only on the grid levels `divisors` and at
   `min_confidence`, under the tier's `part_min_confidence`; with `parts: false` (1.7.0) no
   such slot, and with `slot_residual_ms` (1.7.0) only slots with an event measured that close
   to their grid time. The holds are planned before it, so the other tiers do not change.
6. Repeats: sections of one `repeat_cluster` with the same bar count and length (track R:
   copy bar k to bar k only then) whose slots line up (Jaccard of (position, stem, class) at
   least `repeat_min_jaccard`) share one layer per phrase and one score per section-relative
   position, so the same material gets the same notes and only differing material differs.
7. Holds (`hold_mode`; docs/tracks/C.md, "Long notes"). `legacy` (the default, 1.1.0's rule):
   a note whose own event is a pitched or vocal sound lasting at least `hold_min_beats` becomes
   a hold to the event's `end_beat`, unless that would overlap the tier's next note. The other
   modes plan holds after the taps, hardest tier first, from each slot's best sustained event
   (any holdable event in the slot, not only the one representing it, scored with
   `hold_instrument_weights` and a length term), with a minimum length per tier:
   - `fit`: a tap becomes a hold where no other note of the tier starts inside its span.
   - `replace`: as `fit`; in `hold_replace_tiers` a hold may also start on a slot of the tier
     above and remove the taps inside its span, when its score times its length cost
     (1 + length / `hold_beats_per_note`) is at least the scores of the notes it displaces;
     with `hold_budget`, only when it displaces at least as many notes as that cost.
   - `anchor`: one hold per phrase on its longest strong sustained sound (the phrase's layer
     first), in every tier; easy removes the taps inside it, harder tiers keep them.
   `hold_overlap` per tier: `none` (no note starts inside a hold) or `lanes` (notes may start
   inside a hold: a game needs a second lane for them). Taps inside a hold, per tier (1.3.0):
   - `hold_density_floor` (a share, or null): the tier replaces the taps inside its holds as
     a `hold_replace_tiers` tier does, without the score test: holds go in score order while
     the tier keeps at least that share of the notes it had before holds;
   - `hold_absorb`: a drum hold continues through inner hits on its own kit lane, which is the
     held event's class (a kick inside a kick's 808; 1.3.1: drum holds only, a pitched note
     inside a pitched hold is a new note). With `ride_lane` (1.4.1) a ride is its own piece on
     the hi-hat's lane: a crash's hold does not absorb it, and a ride never holds. With `lanes`, those events are dropped and the
     rest stay (other lanes); a note left without events goes. Easier tiers drop them too, so
     each tier's events stay a subset of the next's, and a dropped event never holds. In a
     single-lane replace tier, an inner note with such an event costs nothing in the score
     test (it still goes: one lane);
   - `hold_refill`: after its holds, the tier takes back as many taps per phrase as they
     displaced, from the positions it could choose (its pool, the tier above's), outside every
     hold and under the tier's spacing rules, best score first; the pacing and the density
     target keep, as far as the phrase has positions left;
   - `hold_budget` may be given per tier.
   Holds never overlap each other. A hold
   ends at its event's `end_beat`, or with `hold_truncate` at the next note's beat; a slot that
   is a hold in any tier is represented by its sustained event in every tier, so each tier
   stays a subset of the next, and repeated sections decide their holds together.
   `sustain_only` (event classes or `stem:*`) are hold candidates only, never taps.
   `hold_require` (1.4.0): drum class -> event fields a hit needs to hold, beside its end (for
   track E's 808 test: a kick under a bass guitar's note stays a tap).

Lanes stay null. Tiers and densities are the placeholder table of the track brief, or with
`ladder` (1.4.0) m2m.ladder's targets over the song's eligible slots per second. The
selector writes selection.json (layers, budgets, repeat groups) beside charts.json.
"""

from __future__ import annotations

import math
from bisect import bisect_left, bisect_right, insort
from collections import defaultdict
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path

from m2m import ladder, split
from m2m.jsonio import write_json
from m2m.ladder import ladder_targets
from m2m.stages import BackendInfo, SelectorBackend, StageInputs, register
from m2m.timebase import BarGrid, TempoMap, beat_to_fraction, fraction_to_beat

DEFAULT_TIERS = [
    {"tier": "easy", "level": 2, "nps": 1.5, "max_divisor": 2},
    {"tier": "normal", "level": 4, "nps": 3.0, "max_divisor": 2},
    {"tier": "hard", "level": 7, "nps": 5.0, "max_divisor": 4},
    {"tier": "expert", "level": 9, "nps": 7.5, "max_divisor": None},
]

# Lookup order: "stem:class", "stem:*", "class", then `default`.
DEFAULT_INSTRUMENT_WEIGHTS = {
    "kick": 1.0,
    "snare": 1.0,
    "click": 1.0,
    "vocal_note": 0.9,
    "vocals:*": 0.9,
    "note": 0.8,
    "tom": 0.75,
    "bass:*": 0.6,
    "onset": 0.6,
    "cymbal": 0.5,
    "hihat": 0.3,
    "bowed": 0.25,
    "pad": 0.2,
    "default": 0.4,
}

# Grid denominator -> weight; a bar line is above all of them.
DEFAULT_METRIC_WEIGHTS = {
    "bar": 1.0,
    "1": 0.8,
    "2": 0.6,
    "3": 0.5,
    "4": 0.45,
    "6": 0.4,
    "finer": 0.35,
}

# Hold scoring: a sustained sound's weight as a hold, not as a tap (a pad is a weak tap and a
# good hold). Same lookup order as DEFAULT_INSTRUMENT_WEIGHTS.
DEFAULT_HOLD_INSTRUMENT_WEIGHTS = {
    "vocal_note": 1.0,
    "vocals:*": 1.0,
    "pad": 0.9,
    "bowed": 0.9,
    "note": 0.7,
    "bass:*": 0.6,
    "default": 0.5,
}

DEFAULT_SCORE_WEIGHTS = {
    "instrument": 0.3,
    "strength": 0.2,
    "confidence": 0.1,
    "timing": 0.1,
    "metric": 0.2,
    "novelty": 0.1,
}

FAR_PAST = Fraction(-(10**9))  # lookup start of the first section: pickups belong to it

DRUM_CLASSES = frozenset({"kick", "snare", "hihat", "tom", "cymbal", "click"})
HOLD_CLASSES = frozenset({"note", "vocal_note", "pad", "bowed"})


@dataclass
class Slot:
    beat: Fraction
    sample: int  # grid_sample(beat): the time the slot is judged at
    events: list[dict]
    section: int = 0
    phrase: int = 0
    rel: Fraction = Fraction(0)  # beat relative to its section's start
    metric: float = 0.0
    novelty: float = 0.0
    base: float = 0.0  # score without the layer bonus
    score: float = 0.0
    rep: dict | None = None
    in_layer: bool = False
    sustains: list[dict] = field(default_factory=list)  # sustain_only events at this beat
    hold: dict | None = None  # best sustained event (hold modes other than legacy)
    hold_end: Fraction | None = None
    hold_score: float = 0.0


@dataclass
class Phrase:
    index: int
    section: int
    k: int  # phrase number within its section
    start: Fraction
    end: Fraction
    slots: list[Slot] = field(default_factory=list)
    duration_s: float = 0.0  # on the grid, inside the audio (the first from its first slot)
    weight: float = 1.0  # intensity weight
    layer: str | None = None
    salience: dict[str, float] = field(default_factory=dict)


def _clamp01(x) -> float:
    return min(1.0, max(0.0, float(x)))


@register
class HeuristicSelector(SelectorBackend):
    key = "heuristic_v1"
    info = BackendInfo(
        name="heuristic selector v1",
        # 1.8.0: `unsure_residual` (events under a confidence need a small residual to be
        #        eligible; the same charts without it);
        # 1.7.0: `part_fill`'s `parts` and `slot_residual_ms` (the fill may take lattice
        #        positions only, each measured near its grid time; the same charts without
        #        them);
        # 1.6.1: `part_fill` takes a stretch's best-ranked slot in its middle half (1.6.0 took
        #        its best-ranked slot anywhere, and could walk along one end of it);
        # 1.6.0: a tier's `part_fill` (the tier above's slots in the tier's long stretches,
        #        after the holds; the same charts without it);
        # 1.5.0: a tier's `part_min_confidence` (slots of `from_part` events alone) and
        #        `part_offbeat` (the same charts without them);
        # 1.4.2: with `ride_lane`, a tier with no second lane (`hold_overlap: none`) absorbs
        #        by class as before (easy changes only lanes);
        # 1.4.1: `ride_lane` (a ride never holds; a drum hold absorbs the hits on its own kit
        #        lane, which without it is its own class: the same charts without it);
        # 1.4.0: `ladder` (tier targets from the song's activity), a tier with `all` takes
        #        every eligible position, `alloc_rounding: total`, `hold_require` (the same
        #        charts without them);
        # 1.3.1: hold_absorb on drum holds only (the same charts without it);
        # 1.3.0: hold_density_floor, hold_absorb, hold_refill, per-tier hold_budget (the same
        # charts without them)
        version="1.8.0",
        role="note selection: layer per phrase, intensity pacing, subset tiers, repeats",
        license="MIT",
        license_class="permissive",
    )
    defaults = {
        "tiers": DEFAULT_TIERS,
        "time_basis": "grid",
        "min_timing_confidence": 0.1,
        "min_confidence": 0.5,  # = support_threshold; see docs/tracks/C.md
        "support_threshold": 0.5,
        # 1.8.0: {confidence, max_residual_ms}: an event under that confidence is eligible only
        # when measured at most that far from its grid time ({}: no such rule)
        "unsure_residual": {},
        "instrument_weights": DEFAULT_INSTRUMENT_WEIGHTS,
        "metric_weights": DEFAULT_METRIC_WEIGHTS,
        "score_weights": DEFAULT_SCORE_WEIGHTS,
        "novelty_beats": 4,
        "novelty_gap_beats": 2,
        "phrase_bars": 4,
        "follow_layer": True,
        "layer_bonus": 0.25,
        "layer_switch_margin": 0.1,
        "layer_prior": {},
        "intensity_floor": 0.35,
        "intensity_min_range": 0.3,
        "max_overfill": 1.5,
        "alloc_rounding": "phrase",  # phrase | total (1.4.0): how phrase budgets round
        "ladder": None,  # 1.4.0: {easy_nps, min_ratio, expert_cap}: m2m.ladder over `tiers`
        "share_repeats": True,
        "repeat_min_jaccard": 0.5,
        "holds": True,
        "hold_mode": "legacy",  # legacy | fit | replace | anchor
        "hold_min_beats": 1,  # a number, or per tier {"easy": 2, ...}
        "hold_overlap": "none",  # none | lanes, or per tier
        "hold_replace_tiers": [],
        "hold_beats_per_note": 2,
        "hold_min_score": 0.0,
        "hold_length_weight": 0.2,
        "hold_length_ref_beats": 4,
        "hold_instrument_weights": DEFAULT_HOLD_INSTRUMENT_WEIGHTS,
        "hold_drum_classes": [],  # drum classes that may hold when they carry an end (808s)
        # drum class -> {event field: value} it needs to hold (1.4.0), e.g. track E's 808 test
        "hold_require": {},
        "hold_truncate": False,
        "hold_budget": False,  # replace tiers: a hold displaces at least the notes it counts for
        "hold_density_floor": None,  # per tier: replace inner taps down to this share of notes
        "hold_absorb": False,  # per tier: holds continue through inner hits of their class
        # 1.4.1: the ride is its own kit piece on the hi-hat's lane (m2m.split, track E's E20):
        # it never holds, and a crash's hold does not absorb it (holds absorb their own lane)
        "ride_lane": False,
        "hold_refill": False,  # per tier: take back the displaced taps' count per phrase
        "sustain_only": [],
    }

    # ---------------------------------------------------------------------------------- #

    def code_files(self) -> list[Path]:
        """m2m.ladder sets the tiers' targets too (`ladder`): part of the cache key."""
        return sorted({*super().code_files(), Path(ladder.__file__)})

    def select(self, inp: StageInputs, out_dir: Path) -> list[dict]:
        p = self.params
        tm = TempoMap(inp.tempo_map["anchors"])
        bars = BarGrid(inp.tempo_map["time_signatures"])
        sr = inp.audio.sample_rate
        sections = self._sections(inp.sections or [], tm, inp.audio.num_samples)

        eligible = [
            e
            for e in inp.events or []
            if e["on_grid"]
            and e["timing_confidence"] >= p["min_timing_confidence"]
            and e["confidence"] >= p["min_confidence"]
            and _sure(e, p["unsure_residual"], sr)
        ]
        legacy = p["hold_mode"] == "legacy"
        sustain_only = set(p["sustain_only"]) if not legacy else set()
        by_beat: dict[Fraction, list[dict]] = defaultdict(list)
        sustains: dict[Fraction, list[dict]] = defaultdict(list)
        for e in eligible:
            if sustain_only & {e["class"], f"{e['stem']}:*"}:
                sustains[beat_to_fraction(e["beat"])].append(e)
            else:
                by_beat[beat_to_fraction(e["beat"])].append(e)
        slots = [
            Slot(
                b,
                tm.grid_sample(b),
                sorted(evs, key=lambda e: e["id"]),
                sustains=sorted(sustains.get(b, []), key=lambda e: e["id"]),
            )
            for b, evs in sorted(by_beat.items())
        ]
        starts = [s["start"] for s in sections]
        kept = []
        for s in slots:
            i = max(0, bisect_right(starts, s.beat) - 1)
            if sections[i]["silent"]:
                continue
            s.section, s.rel = i, s.beat - sections[i]["start_beat"]
            kept.append(s)
        slots = kept
        if not slots:
            write_json(out_dir / "selection.json", {"phrases": [], "note": "no eligible events"})
            return [self._chart(t, [], 0.0, 0) for t in p["tiers"]]

        span_start, span_end = slots[0].sample, slots[-1].sample
        span_s = max((span_end - span_start) / sr, 1.0)
        all_tiers = p["tiers"]
        if p["ladder"] is not None:  # 1.4.0: targets from this song's activity (m2m.ladder)
            all_tiers = ladder_targets(len(slots) / span_s, p["tiers"], **p["ladder"])

        self._score(slots, bars)
        self._adjust(inp, slots)
        phrases = self._phrases(sections, slots, bars, tm, span_start, inp.audio.num_samples, sr)
        groups = self._repeat_groups(sections, slots) if p["share_repeats"] else []
        hardest = max(all_tiers, key=lambda t: t["level"])
        self._layers(phrases, sections, groups, hardest, span_s)
        self._share_scores(slots, groups)

        tiers = sorted(all_tiers, key=lambda t: -t["level"])  # hardest first
        pool = slots
        charts, budgets, chosen_by = {}, {}, {}
        for t in tiers:
            if t.get("all"):  # every eligible position (1.4.0: the ladder's expert)
                limit = t.get("max_divisor")
                chosen = [
                    s
                    for s in pool
                    if (limit is None or s.beat.denominator <= limit) and _part_ok(s, t)
                ]
                budget = {"target_notes": t["nps"] * span_s, "all": True}
            else:
                chosen, budget = self._choose(t, pool, phrases, span_s, tm, sr)
            chosen_by[t["tier"]] = chosen
            budgets[t["tier"]] = budget
            pool = chosen

        hold_plan = None
        n = inp.audio.num_samples
        if legacy or not p["holds"]:
            filled = self._fill_tiers(tiers, chosen_by, {}, {}, phrases, tm, sr, n)
            for t in tiers:
                chosen = chosen_by[t["tier"]]
                charts[t["tier"]] = self._chart(t, self._notes(chosen, t, tm), span_s, len(chosen))
        else:
            final, holds, pinned, hold_plan, absorbed = self._plan_holds(
                tiers, chosen_by, phrases, groups, slots, tm, sr
            )
            filled = self._fill_tiers(tiers, final, holds, absorbed, phrases, tm, sr, n)
            for t in tiers:
                name = t["tier"]
                notes = self._planned_notes(final[name], holds[name], pinned, absorbed[name])
                charts[t["tier"]] = self._chart(t, notes, span_s, len(notes))

        diag = self._diagnostics(sections, phrases, groups, budgets, charts, span_s)
        if hold_plan is not None:
            diag["holds"] = hold_plan
        if filled:
            diag["part_fill"] = filled
        write_json(out_dir / "selection.json", diag)
        return [charts[t["tier"]] for t in all_tiers]

    # -- sections and phrases ----------------------------------------------------------- #

    def _sections(self, raw: list[dict], tm: TempoMap, num_samples: int) -> list[dict]:
        p = self.params
        if not raw:
            end = tm.beat_exact(num_samples)
            return [
                {
                    "id": "all",
                    "start": FAR_PAST,
                    "start_beat": Fraction(0),
                    "end": max(end, Fraction(1)),
                    "cluster": None,
                    "intensity": 1.0,
                    "silent": False,
                }
            ]
        vals = [float(s.get("intensity", 1.0)) for s in raw]
        lo, hi = min(vals), max(vals)
        rng = max(hi - lo, p["intensity_min_range"])
        out = []
        for s, v in zip(raw, vals, strict=True):
            start = beat_to_fraction(s["start_beat"])
            out.append(
                {
                    "id": s["id"],
                    "start": start,  # for lookup
                    "start_beat": start,
                    "end": beat_to_fraction(s["end_beat"]),
                    "cluster": s.get("repeat_cluster"),
                    "intensity": (v - lo) / rng,
                    "silent": s.get("label") == "silence",
                }
            )
        out[0]["start"] = FAR_PAST  # slots before the first section (pickups) belong to it
        return out

    def _phrases(self, sections, slots, bars, tm, span_start, num_samples, sr) -> list[Phrase]:
        p = self.params
        phrases: list[Phrase] = []
        for i, sec in enumerate(sections):
            first = sec["start_beat"]
            lines = bars.bar_lines(first, sec["end"])
            lines = [b for b in lines if b < sec["end"]] or [first]
            cuts = lines[:: max(1, int(p["phrase_bars"]))]
            if cuts[0] != first:
                cuts.insert(0, first)
            bounds = [*cuts, sec["end"]]
            for k, (a, b) in enumerate(zip(bounds, bounds[1:], strict=False)):
                if k == 0:
                    a = sec["start"]  # pickups belong to the first phrase
                phrases.append(Phrase(len(phrases), i, k, a, b))
        starts = [ph.start for ph in phrases]
        for s in slots:
            ph = phrases[max(0, bisect_right(starts, s.beat) - 1)]
            s.phrase = ph.index
            ph.slots.append(s)
        for ph in phrases:
            a = span_start if ph.start == FAR_PAST else tm.grid_sample(ph.start)
            b = tm.grid_sample(ph.end)
            # Grid length, clipped to the audio only: repeated phrases get equal shares.
            a, b = max(a, 0), min(b, num_samples)
            ph.duration_s = max(0.0, (b - a) / sr)
            sec = sections[ph.section]
            ph.weight = p["intensity_floor"] + (1 - p["intensity_floor"]) * sec["intensity"]
        return phrases

    # -- scoring ------------------------------------------------------------------------ #

    def instrument_weight(self, e: dict) -> float:
        w = self.params["instrument_weights"]
        for key in (f"{e['stem']}:{e['class']}", f"{e['stem']}:*", e["class"]):
            if key in w:
                return float(w[key])
        return float(w.get("default", 0.4))

    def _metric_weight(self, beat: Fraction, bars: BarGrid) -> float:
        w = self.params["metric_weights"]
        if bars.is_bar_line(beat):
            return float(w["bar"])
        return float(w.get(str(beat.denominator), w["finer"]))

    def _event_score(self, e: dict, slot: Slot) -> float:
        w = self.params["score_weights"]
        return (
            w["instrument"] * self.instrument_weight(e)
            + w["strength"] * _clamp01(e["strength"])
            + w["confidence"] * _clamp01(e["confidence"])
            + w["timing"] * _clamp01(e["timing_confidence"])
            + w["metric"] * slot.metric
            + w["novelty"] * slot.novelty
        )

    def _best(self, slot: Slot, stem: str | None = None) -> dict | None:
        evs = [e for e in slot.events if stem is None or e["stem"] == stem]
        if not evs:
            return None
        return max(evs, key=lambda e: (self._event_score(e, slot), -_id_key(e)))

    def _score(self, slots: list[Slot], bars: BarGrid) -> None:
        p = self.params
        window = Fraction(p["novelty_beats"])
        gap_beats = Fraction(p["novelty_gap_beats"])
        recent: list[tuple[Fraction, tuple]] = []  # (beat, signature) inside the window
        lo = 0
        prev_beat = None
        for s in slots:
            s.metric = self._metric_weight(s.beat, bars)
            while lo < len(recent) and recent[lo][0] < s.beat - window:
                lo += 1
            seen = {sig for _b, sig in recent[lo:]}
            sigs = {(e["stem"], e["class"], e.get("pitch_midi")) for e in s.events}
            new = 1.0 if sigs - seen else 0.0
            gap = 1.0 if prev_beat is None else float(min(1, (s.beat - prev_beat) / gap_beats))
            s.novelty = max(new, gap)
            recent.extend((s.beat, sig) for sig in sorted(sigs, key=str))
            prev_beat = s.beat
            s.rep = self._best(s)
            s.base = self._event_score(s.rep, s)
            s.score = s.base

    def _adjust(self, inp: StageInputs, slots: list[Slot]) -> None:
        """Hook for variants that add a prior to the base scores (select_hybrid)."""

    # -- repeats ------------------------------------------------------------------------ #

    def _repeat_groups(self, sections, slots) -> list[list[int]]:
        """Sections of one cluster with equal length whose slots line up."""
        p = self.params
        sigs: dict[int, set] = defaultdict(set)
        for s in slots:
            for e in s.events:
                sigs[s.section].add((s.rel, e["stem"], e["class"]))
        by_key: dict[tuple, list[int]] = defaultdict(list)
        for i, sec in enumerate(sections):
            if sec["cluster"] is not None and not sec["silent"]:
                by_key[(sec["cluster"], sec["end"] - sec["start_beat"])].append(i)
        groups = []
        for members in by_key.values():
            ref, rest = members[0], members[1:]
            group = [ref]
            for m in rest:
                a, b = sigs[ref], sigs[m]
                if a | b and len(a & b) / len(a | b) >= p["repeat_min_jaccard"]:
                    group.append(m)
            if len(group) > 1:
                groups.append(group)
        return groups

    def _share_scores(self, slots: list[Slot], groups: list[list[int]]) -> None:
        member_of = {m: gi for gi, g in enumerate(groups) for m in g}
        pooled: dict[tuple[int, Fraction], list[Slot]] = defaultdict(list)
        for s in slots:
            if s.section in member_of:
                pooled[(member_of[s.section], s.rel)].append(s)
        for same in pooled.values():
            mean = math.fsum(s.score for s in same) / len(same)
            for s in same:
                s.score = mean

    # -- layers ------------------------------------------------------------------------- #

    def _layers(self, phrases, sections, groups, hardest, span_s) -> None:
        p = self.params
        if not p["follow_layer"]:
            return
        weight_sum = math.fsum(ph.weight * ph.duration_s for ph in phrases) or 1.0
        target = hardest["nps"] * span_s
        group_of = {m: g for g in groups for m in g}
        by_pos = {(ph.section, ph.k): ph for ph in phrases}
        prev = None
        for ph in phrases:
            g = group_of.get(ph.section)
            if g is not None and g[0] != ph.section:  # follow the group's first member
                ref = by_pos.get((g[0], ph.k))
                if ref is not None and ref.layer is not None:
                    ph.layer, ph.salience = ref.layer, ref.salience
                    self._apply_layer(ph)
                    prev = ph.layer
                    continue
            peers = [by_pos[(m, ph.k)] for m in (g or [ph.section]) if (m, ph.k) in by_pos]
            k = max(1, round(target * ph.weight * ph.duration_s / weight_sum))
            sal: dict[str, float] = defaultdict(float)
            for peer in peers:
                stems = sorted({e["stem"] for s in peer.slots for e in s.events})
                for stem in stems:
                    vals = sorted(
                        (self._event_score(b, s) for s in peer.slots if (b := self._best(s, stem))),
                        reverse=True,
                    )
                    prior = float(p["layer_prior"].get(stem, 1.0))
                    sal[stem] += prior * math.fsum(vals[:k]) / k
            if not sal:
                continue
            best = max(sorted(sal), key=lambda st: sal[st])
            if prev in sal and sal[prev] >= (1 - p["layer_switch_margin"]) * sal[best]:
                best = prev
            ph.layer, ph.salience = best, {k2: round(v, 4) for k2, v in sorted(sal.items())}
            self._apply_layer(ph)
            prev = best

    def _apply_layer(self, ph: Phrase) -> None:
        for s in ph.slots:
            rep = self._best(s, ph.layer)
            if rep is not None:
                s.rep, s.in_layer = rep, True
                s.score = s.base + self.params["layer_bonus"]

    # -- choosing ----------------------------------------------------------------------- #

    def _choose(self, tier, pool, phrases, span_s, tm, sr) -> tuple[list[Slot], dict]:
        limit = tier.get("max_divisor")
        step = Fraction(1, limit) if limit else Fraction(0)
        gap = round((tier.get("min_gap_ms") or 0) * sr / 1000.0)
        cands = [
            s for s in pool if (limit is None or s.beat.denominator <= limit) and _part_ok(s, tier)
        ]
        rank = self._tier_rank(tier, phrases)
        per_phrase: dict[int, list[Slot]] = defaultdict(list)
        for s in cands:
            per_phrase[s.phrase].append(s)
        for ph in per_phrase:
            per_phrase[ph].sort(key=lambda s: (-rank(s), s.rel, s.beat))

        # Capacity: how many a phrase could take with no budget (gap rules only).
        capacity = {i: len(self._greedy(c, None, step, gap, [], [])) for i, c in per_phrase.items()}
        alloc = self._allocate(tier["nps"] * span_s, phrases, capacity)

        beats: list[Fraction] = []
        samples: list[int] = []
        chosen: list[Slot] = []
        counts = self._counts(alloc)
        for ph in phrases:
            c = per_phrase.get(ph.index, [])
            chosen += self._greedy(c, counts.get(ph.index, 0), step, gap, beats, samples)
        chosen.sort(key=lambda s: s.beat)
        budget = {
            "target_notes": tier["nps"] * span_s,
            "allocated": {str(k): round(v, 3) for k, v in sorted(alloc.items()) if v},
        }
        return chosen, budget

    def _tier_rank(self, tier: dict, phrases: list[Phrase]):
        """1.5.0: a slot's score as `tier` sees it: its own, or under `part_offbeat: false`,
        for a slot holding an `offbeat` part event, its other events' best score plus the layer
        bonus if one of them is on its phrase's layer."""
        if tier.get("part_offbeat") is not False:
            return lambda s: s.score
        layer = {ph.index: ph.layer for ph in phrases}
        bonus = self.params["layer_bonus"]

        def rank(s: Slot) -> float:
            evs = _tier_events(s, tier)
            if len(evs) == len(s.events):
                return s.score
            best = max(self._event_score(e, s) for e in evs)
            on = s.in_layer and any(e["stem"] == layer.get(s.phrase) for e in evs)
            return best + (bonus if on else 0.0)

        return rank

    def _counts(self, alloc: dict[int, float]) -> dict[int, int]:
        """Whole notes per phrase. `phrase` rounds each phrase's share; `total` (1.4.0) rounds
        the tier's total and gives the rest to the largest remainders, so a sparse part whose
        shares are all under half a note still gets its notes."""
        if self.params["alloc_rounding"] != "total":
            return {i: int(math.floor(a + 0.5)) for i, a in alloc.items()}
        out = {i: int(math.floor(a + 1e-9)) for i, a in alloc.items()}
        left = int(math.floor(math.fsum(alloc.values()) + 0.5)) - sum(out.values())
        rest = sorted(alloc, key=lambda i: (-(alloc[i] - out[i]), i))
        for i in rest[: max(0, left)]:
            out[i] += 1
        return out

    @staticmethod
    def _greedy(cands, n, step, gap, beats, samples) -> list[Slot]:
        """Take slots in score order while they keep `step` beats and `gap` samples apart."""
        out = []
        for s in cands:
            if n is not None and len(out) >= n:
                break
            if step:
                i = bisect_left(beats, s.beat)
                if i < len(beats) and beats[i] - s.beat < step:
                    continue
                if i > 0 and s.beat - beats[i - 1] < step:
                    continue
            if gap:
                j = bisect_left(samples, s.sample)
                if j < len(samples) and samples[j] - s.sample < gap:
                    continue
                if j > 0 and s.sample - samples[j - 1] < gap:
                    continue
            insort(beats, s.beat)
            insort(samples, s.sample)
            out.append(s)
        return out

    def _allocate(self, total: float, phrases: list[Phrase], capacity: dict[int, int]) -> dict:
        """Share `total` notes by weight * duration; phrases short of capacity pass it on."""
        wd = {ph.index: ph.weight * ph.duration_s for ph in phrases}
        wsum = math.fsum(wd.values())
        if wsum <= 0:
            wd = {ph.index: 1.0 for ph in phrases if ph.slots}
            wsum = math.fsum(wd.values()) or 1.0
        ideal = {i: total * w / wsum for i, w in wd.items()}
        cap = {
            i: min(capacity.get(i, 0), self.params["max_overfill"] * ideal[i] + 1e-9) for i in ideal
        }
        alloc = {i: min(ideal[i], cap[i]) for i in ideal}
        for _ in range(20):
            left = total - math.fsum(alloc.values())
            room = {i: cap[i] - alloc[i] for i in alloc if cap[i] - alloc[i] > 1e-9}
            if left <= 1e-9 or not room:
                break
            rsum = math.fsum(wd[i] for i in room) or 1.0
            for i, r in room.items():
                alloc[i] += min(r, left * wd[i] / rsum)
        return alloc

    # -- the fill in long stretches (1.6.0) --------------------------------------------- #

    def _fill_tiers(self, tiers, final, holds, gone, phrases, tm, sr, n) -> dict:
        """`part_fill` (1.6.0), after the holds, hardest tier first, so a tier's fill sees the
        tier above's: `final` (tier -> slots) is updated in place. Returns tier -> slots added."""
        added: dict[str, int] = {}
        upper = None
        for t in tiers:
            name = t["tier"]
            if t.get("part_fill") and upper is not None:
                before = len(final[name])
                final[name] = self._fill(
                    t,
                    final[name],
                    upper,
                    holds.get(name, {}),
                    gone.get(name, {}),
                    phrases,
                    tm,
                    sr,
                    n,
                )
                added[name] = len(final[name]) - before
            upper = final[name]
        return added

    def _fill(self, tier, kept, upper, held, gone, phrases, tm, sr, n) -> list[Slot]:
        """1.6.0 `part_fill` ({gap_s, divisors, min_confidence}): in a stretch of the tier with
        no note longer than `gap_s` seconds (from one note's start, or its hold's end, to the
        next note's start; the audio's start and end bound the first and the last), the tier
        takes one of the tier above's slots inside it, and again, longest stretch first, until
        every stretch is at most `gap_s` long or has no slot left. The slot is the best-ranked
        of those in the stretch's middle half, or with none there the one nearest its middle:
        each slot then splits its stretch, so few slots close it (1.6.0's best-ranked slot
        anywhere could walk along one end, four notes where two would do). A slot of `from_part` events
        alone (a position only the parts offer) qualifies at a grid level in `divisors` ([1]:
        beats only) with one of them at least `min_confidence` confident, below the tier's
        `part_min_confidence`, and with `max_residual_ms` measured at most that far from its
        grid time; any other slot as the tier's own rules take it (with `lattice: false`,
        none: the fill takes positions only the parts offer). With `parts: false` (1.7.0) no
        slot of `from_part` events alone qualifies: the fill takes lattice positions only. With
        `slot_residual_ms` (1.7.0) every slot needs one of its events measured at most that far
        from its grid time, the time the whole-song tiers are judged at. The tier's
        spacing holds. Every slot is the tier above's, so the tier stays a subset of it; the
        holds are planned before, so no other tier changes."""
        cfg = tier["part_fill"]
        span = round(float(cfg["gap_s"]) * sr)
        divs = {int(d) for d in cfg.get("divisors", [1])}
        floor = float(cfg.get("min_confidence", 0.0))
        lattice = bool(cfg.get("lattice", True))
        res = cfg.get("max_residual_ms")
        res = None if res is None else float(res) * sr / 1000.0
        parts = bool(cfg.get("parts", True))
        near = cfg.get("slot_residual_ms")
        near = None if near is None else float(near) * sr / 1000.0
        limit = tier.get("max_divisor")
        step = Fraction(1, limit) if limit else Fraction(0)
        gap = round((tier.get("min_gap_ms") or 0) * sr / 1000.0)

        def ok(s: Slot) -> bool:
            if limit is not None and s.beat.denominator > limit:
                return False
            evs = [e for e in _tier_events(s, tier) if e["id"] not in gone.get(s.beat, ())]
            if not evs:
                return False
            if near is not None and not any(abs(e["sample"] - s.sample) <= near for e in evs):
                return False
            if any(not e.get("from_part") for e in evs):
                return lattice
            if not parts:
                return False
            return s.beat.denominator in divs and any(
                float(e["confidence"]) >= floor
                and (res is None or abs(e["sample"] - s.sample) <= res)
                for e in evs
            )

        have = {s.beat for s in kept}
        rank = self._tier_rank(tier, phrases)
        cands = [s for s in upper if s.beat not in have and ok(s)]
        out = list(kept)
        beats = sorted(have)
        samples = sorted(s.sample for s in kept)
        cover = sorted(
            (s.sample, tm.grid_sample(held[s.beat]) if s.beat in held else s.sample) for s in kept
        )
        while cands:
            best, reach = None, 0
            for a_b in [*cover, (n, n)]:
                a, b = reach, a_b[0]
                reach = max(reach, a_b[1])
                if b - a <= span or (best is not None and b - a <= best[0]):
                    continue
                inside = [
                    s for s in cands if a < s.sample < b and _spaced(s, step, gap, beats, samples)
                ]
                if inside:
                    best = (b - a, _middle(inside, a, b, rank))
            if best is None:
                break
            s = best[1]
            out.append(s)
            cands.remove(s)
            insort(beats, s.beat)
            insort(samples, s.sample)
            insort(cover, (s.sample, s.sample))
        return sorted(out, key=lambda s: s.beat)

    # -- holds (hold_mode other than legacy) -------------------------------------------- #

    def _per_tier(self, key: str, tier: str, default):
        v = self.params[key]
        return v.get(tier, default) if isinstance(v, dict) else v

    def _holdable(self, e: dict) -> bool:
        if "end_beat" not in e:
            return False
        if e["class"] in DRUM_CLASSES:
            # its kit piece (a crash is the cymbal; with ride_lane a ride is `ride`)
            piece = split.drum_piece(e, bool(self.params["ride_lane"])) or e["class"]
            if piece not in set(self.params["hold_drum_classes"]):
                return False
            need = (self.params["hold_require"] or {}).get(e["class"]) or {}
            return all(e.get(k) == v for k, v in need.items())
        return _is_holdable(e)

    def _hold_weight(self, e: dict) -> float:
        w = self.params["hold_instrument_weights"]
        for key in (f"{e['stem']}:{e['class']}", f"{e['stem']}:*", e["class"]):
            if key in w:
                return float(w[key])
        return float(w.get("default", 0.5))

    def _hold_event_score(self, e: dict, slot: Slot, length: Fraction, layer) -> float:
        p = self.params
        w = p["score_weights"]
        return (
            w["instrument"] * self._hold_weight(e)
            + w["strength"] * _clamp01(e["strength"])
            + w["confidence"] * _clamp01(e["confidence"])
            + w["timing"] * _clamp01(e["timing_confidence"])
            + w["metric"] * slot.metric
            + w["novelty"] * slot.novelty
            + p["hold_length_weight"] * min(1.0, float(length) / float(p["hold_length_ref_beats"]))
            + (p["layer_bonus"] if layer is not None and e["stem"] == layer else 0.0)
        )

    def _hold_cost(self, length: Fraction) -> float:
        """Notes a hold counts for: its head plus its length (idea 4 of the brief)."""
        return 1.0 + float(length) / float(self.params["hold_beats_per_note"])

    def _hold_candidates(self, slots: list[Slot], phrases: list[Phrase], member_of) -> None:
        """Each slot's best sustained event, its end and its score (pooled across repeats)."""
        for s in slots:
            layer = phrases[s.phrase].layer
            best = None
            for e in [*s.events, *s.sustains]:
                if not self._holdable(e):
                    continue
                end = beat_to_fraction(e["end_beat"])
                if end <= s.beat:
                    continue
                sc = self._hold_event_score(e, s, end - s.beat, layer)
                k = (sc, end - s.beat, -_id_key(e))
                if best is None or k > best[0]:
                    best = (k, e, end, sc)
            if best is not None:
                _k, s.hold, s.hold_end, s.hold_score = best
        pooled: dict[tuple, list[Slot]] = defaultdict(list)
        for s in slots:
            if s.hold is not None and s.section in member_of:
                pooled[(member_of[s.section], s.rel)].append(s)
        for same in pooled.values():
            mean = math.fsum(x.hold_score for x in same) / len(same)
            for x in same:
                x.hold_score = mean

    def _anchors(self, slots, phrases, groups, min_len: Fraction) -> set[Fraction]:
        """Per phrase, the slot of its longest strong sustained sound, its layer first;
        a repeated phrase takes its reference phrase's position when it has a candidate there."""
        p = self.params
        by_phrase: dict[int, list[Slot]] = defaultdict(list)
        for s in slots:
            if (
                s.hold is not None
                and s.hold_end - s.beat >= min_len
                and s.hold_score >= p["hold_min_score"]
            ):
                by_phrase[s.phrase].append(s)
        group_of = {m: g for g in groups for m in g}
        by_pos = {(ph.section, ph.k): ph for ph in phrases}
        chosen: dict[int, Slot] = {}
        for ph in phrases:
            cands = by_phrase.get(ph.index, [])
            if not cands:
                continue
            g = group_of.get(ph.section)
            if g is not None and g[0] != ph.section:
                ref = by_pos.get((g[0], ph.k))
                a = chosen.get(ref.index) if ref is not None else None
                same = [s for s in cands if a is not None and s.rel == a.rel]
                if same:
                    chosen[ph.index] = same[0]
                    continue
            chosen[ph.index] = max(
                cands,
                key=lambda s: (
                    ph.layer is not None and s.hold["stem"] == ph.layer,
                    s.hold_end - s.beat,
                    s.hold_score,
                    -s.beat,
                ),
            )
        return {s.beat for s in chosen.values()}

    def _plan_holds(self, tiers, chosen_by, phrases, groups, slots=None, tm=None, sr=None):
        """Holds per tier, hardest first. Returns each tier's slots, its holds (beat -> end),
        the event each held slot follows in every tier, and diagnostics."""
        p = self.params
        mode = p["hold_mode"]
        if mode not in ("fit", "replace", "anchor"):
            raise ValueError(f"unknown hold_mode {mode!r}")
        member_of = {m: gi for gi, g in enumerate(groups) for m in g}
        self._hold_candidates(chosen_by[tiers[0]["tier"]], phrases, member_of)
        easiest_min = Fraction(str(self._per_tier("hold_min_beats", tiers[-1]["tier"], 1)))
        anchors = (
            self._anchors(chosen_by[tiers[0]["tier"]], phrases, groups, easiest_min)
            if mode == "anchor"
            else set()
        )
        final: dict[str, list[Slot]] = {}
        holds: dict[str, dict[Fraction, Fraction]] = {}
        absorbed: dict[str, dict[Fraction, set[str]]] = {}
        upper: list[Slot] | None = None
        gone: dict[Fraction, set[str]] = {}  # events the harder tiers dropped (hold_absorb)
        for t in tiers:
            name = t["tier"]
            if upper is None:
                base, pool = chosen_by[name], chosen_by[name]
            else:
                kept = {s.beat for s in upper}
                base, pool = [s for s in chosen_by[name] if s.beat in kept], upper
            final[name], holds[name], gone = self._tier_holds(
                name, base, pool, anchors, member_of, gone
            )
            if slots is not None and self._per_tier("hold_refill", name, False):
                refill_pool = slots if upper is None else upper
                final[name] = self._refill(t, base, final[name], holds[name], refill_pool, gone, sr)
            absorbed[name] = gone
            upper = final[name]
        pinned: dict[Fraction, dict] = {}
        by_beat = {s.beat: s for s in chosen_by[tiers[0]["tier"]]}
        for held in holds.values():
            for b in held:
                pinned[b] = by_beat[b].hold
        plan = {
            "mode": mode,
            "anchors": [fraction_to_beat(b) for b in sorted(anchors)],
            "tiers": {
                name: [
                    [fraction_to_beat(b), fraction_to_beat(e), pinned[b]["id"]]
                    for b, e in sorted(held.items())
                ]
                for name, held in holds.items()
            },
        }
        if any(absorbed.values()):
            plan["absorbed"] = {
                name: sorted(i for ids in a.values() for i in ids) for name, a in absorbed.items()
            }
        return final, holds, pinned, plan, absorbed

    def _refill(self, tier, base, kept, held, pool, gone, sr) -> list[Slot]:
        """hold_refill: per phrase, as many taps back as the holds displaced (base minus
        kept), from `pool` outside every hold, under the tier's spacing, best score first."""
        limit = tier.get("max_divisor")
        step = Fraction(1, limit) if limit else Fraction(0)
        gap = round((tier.get("min_gap_ms") or 0) * (sr or 0) / 1000.0)
        spans = sorted(held.items())
        have = {s.beat for s in kept}
        deficit: dict[int, int] = defaultdict(int)
        for s in base:
            deficit[s.phrase] += 1
        for s in kept:
            deficit[s.phrase] -= 1

        def free(s: Slot) -> bool:
            if s.beat in have or (limit is not None and s.beat.denominator > limit):
                return False
            if not _part_ok(s, tier):
                return False
            if any(b < s.beat < e for b, e in spans):
                return False
            return bool({e["id"] for e in s.events} - gone.get(s.beat, set()))

        cands: dict[int, list[Slot]] = defaultdict(list)
        for s in pool:
            if deficit.get(s.phrase, 0) > 0 and free(s):
                cands[s.phrase].append(s)
        beats = sorted(have)
        samples = sorted(s.sample for s in kept)
        out = list(kept)
        for ph, c in cands.items():
            c.sort(key=lambda s: (-s.score, s.rel, s.beat))
            out += self._greedy(c, deficit[ph], step, gap, beats, samples)
        return sorted(out, key=lambda s: s.beat)

    def _tier_holds(self, name, base, pool, anchors, member_of, inherited=None):
        """One tier's holds. Returns its slots, its holds (beat -> end) and the events its
        holds and the harder tiers' dropped (hold_absorb), per beat."""
        p = self.params
        mode = p["hold_mode"]
        min_len = Fraction(str(self._per_tier("hold_min_beats", name, 1)))
        lanes = self._per_tier("hold_overlap", name, "none") == "lanes"
        floor = self._per_tier("hold_density_floor", name, None)
        replace = name in p["hold_replace_tiers"] or floor is not None
        absorb = bool(self._per_tier("hold_absorb", name, False))
        budget = bool(self._per_tier("hold_budget", name, False))
        notes = {s.beat: s for s in base}
        gone: dict[Fraction, set[str]] = {b: set(ids) for b, ids in (inherited or {}).items()}
        n_before = len(notes)
        if mode == "anchor":
            cands = [s for s in pool if s.beat in anchors]
        else:
            cands = [
                s
                for s in (pool if replace else base)
                if s.hold is not None
                and s.hold_end - s.beat >= min_len
                and s.hold_score >= p["hold_min_score"]
                and s.hold["id"] not in gone.get(s.beat, ())
            ]
        # Repeated sections decide together: one group per section-relative position.
        by_key: dict[tuple, list[Slot]] = defaultdict(list)
        for s in cands:
            key = (member_of[s.section], s.rel) if s.section in member_of else (-1, s.beat)
            by_key[key].append(s)

        def value(group):
            return math.fsum(s.hold_score * self._hold_cost(s.hold_end - s.beat) for s in group)

        order = sorted(by_key.values(), key=lambda g: (-value(g), min(s.beat for s in g)))
        spans: list[tuple[Fraction, Fraction]] = []
        held: dict[Fraction, Fraction] = {}
        for group in order:
            plan, removed, displaced, ok = [], set(), 0.0, True
            n_out, cost = 0, 0.0  # notes displaced; notes the holds count for (hold_budget)
            soaked: dict[Fraction, set[str]] = defaultdict(set)  # hold_absorb
            for s in group:
                end = s.hold_end
                if any(a <= s.beat < e or s.beat < a < end for a, e in spans):
                    ok = False  # holds never overlap each other
                    break
                inside = sorted(b for b in notes if s.beat < b < end)
                new = s.beat not in notes
                # Only a drum hit is the held sound going on (a kick inside its 808); a
                # pitched note inside a pitched hold is a new note.
                soak = absorb and s.hold["class"] in DRUM_CLASSES
                if inside and soak and lanes:
                    for b in inside:
                        soaked[b] |= {
                            e["id"] for e in notes[b].events if self._same_pad(e, s.hold, lanes)
                        }
                if inside and not lanes:
                    if replace:
                        removed |= set(inside)
                        n_out += len(inside)
                        displaced += math.fsum(
                            notes[b].score
                            for b in inside
                            if not (
                                soak
                                and any(self._same_pad(e, s.hold, lanes) for e in notes[b].events)
                            )
                        )
                    elif p["hold_truncate"] and inside[0] - s.beat >= min_len:
                        end = inside[0]
                    else:
                        ok = False
                        break
                if mode != "anchor":
                    if new and not (replace and inside and not lanes):
                        ok = False  # a hold adds no note unless it replaces taps
                        break
                    if not new and (replace and inside and not lanes):
                        displaced += s.score
                        n_out += 1
                cost += self._hold_cost(end - s.beat)
                plan.append((s, end))
            if not ok:
                continue
            if mode != "anchor" and removed and floor is None and value(group) < displaced:
                continue
            if budget and replace and removed and cost > n_out + 1e-9:
                continue  # the holds would cost more of the density budget than they free
            if floor is not None and removed:
                added = sum(1 for s, _e in plan if s.beat not in notes)
                if len(notes) - len(removed) + added < float(floor) * n_before - 1e-9:
                    continue  # the tier would fall under its share of notes
            for b in removed:
                notes.pop(b, None)
            for b, ids in soaked.items():
                gone.setdefault(b, set()).update(ids)
                if b in notes and not {e["id"] for e in notes[b].events} - gone[b]:
                    notes.pop(b)  # only the held class was there: the hold's own lane
            for s, end in plan:
                notes[s.beat] = s
                held[s.beat] = end
                spans.append((s.beat, end))
        gone = {b: ids for b, ids in gone.items() if b in notes and ids}
        return sorted(notes.values(), key=lambda s: s.beat), held, gone

    def _same_pad(self, e: dict, held: dict, lanes: bool = True) -> bool:
        """Whether a hit sounds on a drum hold's own pad, which the hold absorbs: its kit lane
        (m2m.split.drum_lane: its class, with ride_lane a ride on the hi-hat's), or its class
        for a drum without a kit lane. In a tier with no second lane (`hold_overlap: none`,
        `lanes` False) every note inside a hold goes anyway, and a hit of the held class
        costs the hold nothing (a ride under a crash's ring), as without ride_lane: the
        option changes only what a second lane can carry."""
        ride = bool(self.params["ride_lane"]) and lanes
        lane = split.drum_lane(held, ride)
        if lane is None:
            return e["class"] == held["class"]
        return split.drum_lane(e, ride) == lane

    def _planned_notes(self, slots, held, pinned, gone=None) -> list[dict]:
        notes = []
        for s in slots:
            out = (gone or {}).get(s.beat, set())
            ev = pinned.get(s.beat, s.rep)
            if ev["id"] in out:  # dropped inside a hold (hold_absorb): the slot's best other
                rest = [e for e in s.events if e["id"] not in out]
                ev = max(rest, key=lambda e: (self._event_score(e, s), -_id_key(e)))
            note = {"event": ev["id"], "type": "tap", "lane": None}
            if s.beat in held:
                note["type"] = "hold"
                note["end_beat"] = fraction_to_beat(held[s.beat])
            merged = [e["id"] for e in s.events if e["id"] != ev["id"] and e["id"] not in out]
            if merged:
                note["merged_events"] = merged
            notes.append((ev["sample"], ev["id"], note))
        notes.sort(key=lambda x: (x[0], x[1]))
        return [n for _s, _id, n in notes]

    # -- notes and charts --------------------------------------------------------------- #

    def _notes(self, chosen: list[Slot], tier: dict, tm: TempoMap) -> list[dict]:
        p = self.params
        notes = []
        for i, s in enumerate(chosen):
            rep = s.rep
            note = {"event": rep["id"], "type": "tap", "lane": None}
            if p["holds"] and "end_beat" in rep and _is_holdable(rep):
                end = beat_to_fraction(rep["end_beat"])
                nxt = chosen[i + 1].beat if i + 1 < len(chosen) else None
                if end - s.beat >= Fraction(p["hold_min_beats"]) and (nxt is None or end <= nxt):
                    note["type"] = "hold"
                    note["end_beat"] = fraction_to_beat(end)
            merged = [e["id"] for e in s.events if e["id"] != rep["id"]]
            if merged:
                note["merged_events"] = merged
            notes.append((rep["sample"], rep["id"], note))
        notes.sort(key=lambda x: (x[0], x[1]))
        return [n for _s, _id, n in notes]

    def _chart(self, tier: dict, notes: list[dict], span_s: float, n: int) -> dict:
        return {
            "id": tier["tier"],
            "tier": tier["tier"],
            "level": tier["level"],
            "time_basis": self.params["time_basis"],
            "selector": self.model_id,
            "notes": notes,
            "stats": {
                "notes": n,
                "holds": sum(1 for x in notes if x["type"] == "hold"),
                "target_nps": tier["nps"],
                "nps": n / span_s if span_s else 0.0,
                "span_s": span_s,
                "max_divisor": tier.get("max_divisor"),
                "support_threshold": self.params["support_threshold"],
            },
        }

    def _diagnostics(self, sections, phrases, groups, budgets, charts, span_s) -> dict:
        in_chart = {t: {n["event"] for n in c["notes"]} for t, c in charts.items()}
        rows = []
        for ph in phrases:
            row = {
                "phrase": ph.index,
                "section": sections[ph.section]["id"],
                "k": ph.k,
                "start_beat": fraction_to_beat(max(ph.start, sections[ph.section]["start_beat"])),
                "end_beat": fraction_to_beat(ph.end),
                "duration_s": round(ph.duration_s, 3),
                "weight": round(ph.weight, 4),
                "eligible_slots": len(ph.slots),
                "layer": ph.layer,
                "salience": ph.salience,
                "notes": {
                    t: sum(
                        1
                        for s in ph.slots
                        if (s.rep and s.rep["id"] in ids) or (s.hold and s.hold["id"] in ids)
                    )
                    for t, ids in in_chart.items()
                },
            }
            rows.append(row)
        return {
            "selector": self.model_id,
            "span_s": span_s,
            "repeat_groups": [[sections[m]["id"] for m in g] for g in groups],
            "budgets": budgets,
            "phrases": rows,
        }


def _middle(inside: list, a: int, b: int, rank) -> Slot:
    """`part_fill`'s slot in the stretch (a, b): the best-ranked in its middle half, or with
    none there the one nearest its middle (ties: the earlier)."""
    mid, quarter = (a + b) / 2, (b - a) / 4
    core = [s for s in inside if abs(s.sample - mid) <= quarter]
    if core:
        return max(core, key=lambda s: (rank(s), -s.sample))
    return min(inside, key=lambda s: (abs(s.sample - mid), s.sample))


def _spaced(s: Slot, step: Fraction, gap: int, beats: list, samples: list) -> bool:
    """Whether `s` keeps `step` beats and `gap` samples from the sorted `beats` and `samples`
    (heuristic_v1's spacing, as _greedy applies it)."""
    if step:
        i = bisect_left(beats, s.beat)
        if i < len(beats) and beats[i] - s.beat < step:
            return False
        if i > 0 and s.beat - beats[i - 1] < step:
            return False
    if gap:
        j = bisect_left(samples, s.sample)
        if j < len(samples) and samples[j] - s.sample < gap:
            return False
        if j > 0 and s.sample - samples[j - 1] < gap:
            return False
    return True


def _sure(e: dict, rule: dict, sr: int) -> bool:
    """1.8.0 `unsure_residual`: whether the event is confident enough, or measured close enough
    to its grid time, to be eligible. An unsure event far from the grid is often mistimed."""
    if not rule or e["confidence"] >= rule["confidence"]:
        return True
    return abs(e["residual_samples"]) * 1000.0 / sr <= rule["max_residual_ms"]


def _part_ok(slot: Slot, tier: dict) -> bool:
    """1.5.0: whether `tier` may take `slot`: under `part_offbeat: false` not when its events
    are all `offbeat` part events (the rest are the ones it sees); under
    `part_min_confidence`, a slot with an event it sees not marked `from_part` always, one of
    `from_part` events alone only when one of them is at least that confident."""
    evs = _tier_events(slot, tier)
    if not evs:
        return False
    floor = tier.get("part_min_confidence")
    if floor is None or any(not e.get("from_part") for e in evs):
        return True
    return any(float(e["confidence"]) >= float(floor) for e in evs)


def _tier_events(slot: Slot, tier: dict) -> list[dict]:
    """1.5.0: the slot's events `tier` sees: under `part_offbeat: false` none marked
    `from_part: offbeat`."""
    if tier.get("part_offbeat") is not False:
        return slot.events
    return [e for e in slot.events if e.get("from_part") != "offbeat"]


def _is_holdable(e: dict) -> bool:
    if e["class"] in DRUM_CLASSES:
        return False
    return e["class"] in HOLD_CLASSES or e.get("pitch_midi") is not None or e["stem"] == "vocals"


def _id_key(e: dict) -> int:
    """Stable tie-break: lattice ids are e00000-style; fall back to a hash-free order."""
    digits = "".join(ch for ch in e["id"] if ch.isdigit())
    return int(digits) if digits else 0
