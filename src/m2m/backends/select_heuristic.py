"""`heuristic_v1`: rule-based note selection (track C baseline).

Stands in for a learned selector until charts exist in this project's own format. It only
chooses among lattice events; it never creates or moves a time (CLAUDE.md, invariant 2).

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
   each capped at `max_overfill` times its own share.
5. Tiers, hardest first: greedy by score within each phrase under its budget, the tier's
   finest subdivision (a slot's grid denominator at most `max_divisor`, and consecutive notes
   at least 1/max_divisor beat apart) and an optional `min_gap_ms`. Each easier tier is chosen
   the same way from the notes of the tier above, so it is a strict subset of it.
6. Repeats: sections of one `repeat_cluster` with the same bar count and length (track R:
   copy bar k to bar k only then) whose slots line up (Jaccard of (position, stem, class) at
   least `repeat_min_jaccard`) share one layer per phrase and one score per section-relative
   position, so the same material gets the same notes and only differing material differs.
7. Holds: a note whose event is a pitched or vocal sound lasting at least `hold_min_beats`
   becomes a hold to the event's `end_beat`, unless that would overlap the tier's next note.

Lanes stay null. Tiers and densities are the placeholder table of the track brief. The
selector writes selection.json (layers, budgets, repeat groups) beside charts.json.
"""

from __future__ import annotations

import math
from bisect import bisect_left, bisect_right, insort
from collections import defaultdict
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path

from m2m.jsonio import write_json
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
        version="1.1.0",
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
        "share_repeats": True,
        "repeat_min_jaccard": 0.5,
        "holds": True,
        "hold_min_beats": 1,
    }

    # ---------------------------------------------------------------------------------- #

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
        ]
        by_beat: dict[Fraction, list[dict]] = defaultdict(list)
        for e in eligible:
            by_beat[beat_to_fraction(e["beat"])].append(e)
        slots = [
            Slot(b, tm.grid_sample(b), sorted(evs, key=lambda e: e["id"]))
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

        self._score(slots, bars)
        self._adjust(inp, slots)
        phrases = self._phrases(sections, slots, bars, tm, span_start, inp.audio.num_samples, sr)
        groups = self._repeat_groups(sections, slots) if p["share_repeats"] else []
        hardest = max(p["tiers"], key=lambda t: t["level"])
        self._layers(phrases, sections, groups, hardest, span_s)
        self._share_scores(slots, groups)

        tiers = sorted(p["tiers"], key=lambda t: -t["level"])  # hardest first
        pool = slots
        charts, budgets = {}, {}
        for t in tiers:
            chosen, budget = self._choose(t, pool, phrases, span_s, tm, sr)
            charts[t["tier"]] = self._chart(t, self._notes(chosen, t, tm), span_s, len(chosen))
            budgets[t["tier"]] = budget
            pool = chosen

        write_json(
            out_dir / "selection.json",
            self._diagnostics(sections, phrases, groups, budgets, charts, span_s),
        )
        return [charts[t["tier"]] for t in p["tiers"]]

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
        cands = [s for s in pool if limit is None or s.beat.denominator <= limit]
        per_phrase: dict[int, list[Slot]] = defaultdict(list)
        for s in cands:
            per_phrase[s.phrase].append(s)
        for ph in per_phrase:
            per_phrase[ph].sort(key=lambda s: (-s.score, s.rel, s.beat))

        # Capacity: how many a phrase could take with no budget (gap rules only).
        capacity = {i: len(self._greedy(c, None, step, gap, [], [])) for i, c in per_phrase.items()}
        alloc = self._allocate(tier["nps"] * span_s, phrases, capacity)

        beats: list[Fraction] = []
        samples: list[int] = []
        chosen: list[Slot] = []
        for ph in phrases:
            c = per_phrase.get(ph.index, [])
            n = int(math.floor(alloc.get(ph.index, 0.0) + 0.5))
            chosen += self._greedy(c, n, step, gap, beats, samples)
        chosen.sort(key=lambda s: s.beat)
        budget = {
            "target_notes": tier["nps"] * span_s,
            "allocated": {str(k): round(v, 3) for k, v in sorted(alloc.items()) if v},
        }
        return chosen, budget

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
                    t: sum(1 for s in ph.slots if s.rep and s.rep["id"] in ids)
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


def _is_holdable(e: dict) -> bool:
    if e["class"] in DRUM_CLASSES:
        return False
    return e["class"] in HOLD_CLASSES or e.get("pitch_midi") is not None or e["stem"] == "vocals"


def _id_key(e: dict) -> int:
    """Stable tie-break: lattice ids are e00000-style; fall back to a hash-free order."""
    digits = "".join(ch for ch in e["id"] if ch.isdigit())
    return int(digits) if digits else 0
