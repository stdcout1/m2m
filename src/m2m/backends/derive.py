"""Derived charts: one chart made from other charts' notes (track C, version 3).

The human's design (docs/DECISIONS.md, "Version 2: the human's game design"): "a one way
relation, where the 4 lanes's maps get mapped into a full one which holds the most
significant/changing notes", at two levels. The drum-piece charts make the drums chart, and the
instrument charts make the whole-song chart (split_v1 `piece_charts`, `mix_rule`).

Every note of a derived chart is a note of one of its source charts of the same tier, with the
same event, so the same time (the sources' time basis). The derivation only chooses among those
notes; it never creates or moves a time (CLAUDE.md, invariant 2).

1. Slots. The hardest tier's source notes, grouped by their event's grid position (`beat`), are
   the slots; a slot's events are its source notes' events. A tier chooses among the slots of
   the tier above where a source note of its own tier sits, so each tier is a subset of the
   next, and of its own tier's sources.
2. Scores and pacing are heuristic_v1's: the slot score (instrument, strength, confidence,
   timing confidence, metric weight, novelty) of its best event, phrases with intensity
   weights, repeats sharing scores (the rule's lift too), each tier's target and finest
   subdivision. A tier with `all` takes every slot of its pool (the ladder's expert: every
   note one can hear).
3. A rule says which notes come first (`rule`): its notes lift their slot's score by
   `rule_lift`, more than any score, so a phrase's budget takes them before any other, best
   score first, and a chosen slot plays the rule's note.
   - `layered`: heuristic_v1's own: per phrase one part (layer), the one whose best slots score
     highest, kept unless another beats it by `layer_switch_margin`; its notes represent their
     slots and score `layer_bonus` higher. Nothing else comes first.
   - `prominent`: per beat (`prominent_window`; or per bar), the part heard loudest at that
     moment: the A-weighted level of its stems' loudest 1024-sample frame in the beat
     (`prominent_measure: peak`; or the mean power), from StageInputs.stems, or without them
     the sum of its notes' strength times confidence, among the parts with notes in the
     beat; the last leader stays while it is within `switch_db` of the loudest. Its notes come
     first. (Per bar by mean power, the vocals led 94 to 96 % of the bars of user song 1 and
     RWC_P037, the same chart as `melody`; per beat by peak, 60 %.)
   - `pulse_changes`: the pulse, every kick and snare note, and every note where something new
     starts in its part: a sound (class and pitch) the part has not played in the previous
     `novelty_beats`, or a note after `change_gap_beats` or more of the part's silence. They
     come first.
   - `melody`: per bar, the vocals when they have notes in it, else the pitched part of
     `melody_parts` with the most strength times confidence there (kept unless another beats
     it by `layer_switch_margin`). Its notes come first.
   - `pulse_lead` (version 4: the human's ear picked `pulse_changes` on user song 1, `layered` on
     RWC_P037, and "a mix" of the two on user song 2): the pulse, every note of
     `pulse_classes` (kick, snare, crash), under the leader, per phrase layered's leader among
     the stems that are not drums (`lead_exclude`; no layer bonus). Both come first, and per
     phrase they take turns: the pulse has `lead_share` (half) of the first slots and the
     leader the rest, each its best-scored slots first (`_interleave`); a slot plays the note
     of the one that placed it.
4. Notes. Each names its source note, `from: {chart, event}` (spec/FORMAT.md, charts).
   - Single lane (`lanes: null`, the whole song): one note per chosen slot, the source note the
     rule puts first, then a hold, then the best event score; the slot's other source events
     go to `merged_events`. A hold keeps its source's end but stops at the tier's next note
     ("on the full it should get cut ... same logic to 808s on the full, it should stop"); it
     is a tap when that leaves less than the tier's `hold_min_beats`.
   - Lanes (`lanes: "drum_kit"`, the drums chart from its piece charts): every source note of
     the slot on its piece's lane (`kit_lanes`; with split_v1's `ride_lane` the ride shares the
     hi-hat's), at most `drum_max_hits[tier]` of them: those an easier tier played there (so
     tiers nest), then a held lane, then `drum_priority`. A second piece on a lane merges into
     that lane's note. Holds keep their source's end: a piece chart has no note of its own
     inside its holds, and the other lanes play on inside ("on the lane splitting, there is
     value of it").

Tier targets come from m2m.ladder (`ladder` in split_v1 and heuristic_v1).
"""

from __future__ import annotations

import math
from bisect import bisect_right
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

import numpy as np

from m2m.backends.select_heuristic import HeuristicSelector, Slot, _id_key
from m2m.jsonio import write_json
from m2m.stages import StageInputs
from m2m.timebase import BarGrid, TempoMap, beat_to_fraction, fraction_to_beat

RULES = ("layered", "prominent", "pulse_changes", "melody", "pulse_lead")
DRUM_LANES = {"kick": 0, "snare": 1, "hihat": 2, "tom": 3, "cymbal": 4}  # m2m.split's
PULSE = ("kick", "snare")
INTERLEAVE = 1000.0  # pulse_lead: the priority span of a phrase's first slots (>> any score)


@dataclass
class Source:
    """One note of a source chart."""

    part: str  # the instrument (whole song) or the drum piece (drums chart)
    chart: str  # the source chart's id
    note: dict
    event: dict


class Deriver(HeuristicSelector):
    """heuristic_v1's pacing over source notes (not a registered backend: split_v1 runs it)."""

    defaults = {
        **HeuristicSelector.defaults,
        "rule": "layered",
        "rule_lift": 10.0,
        "lanes": None,  # None (one lane) | "drum_kit"
        # drum_kit: piece -> lane (split_v1's ride_lane puts the ride on the hi-hat's lane)
        "kit_lanes": dict(DRUM_LANES),
        "switch_db": 2.0,
        "prominent_window": "beat",  # beat | bar
        "prominent_measure": "peak",  # peak (loudest frame) | mean (mean power)
        "change_gap_beats": 2,
        "melody_parts": ["vocals", "guitar", "piano", "other", "lead"],
        "drum_max_hits": {"easy": 1, "normal": 2, "hard": 3, "expert": 3},
        "drum_priority": {
            "easy": ["snare", "cymbal", "ride", "kick", "hihat", "tom"],
            "default": ["kick", "snare", "cymbal", "ride", "hihat", "tom"],
        },
        "stems_of": {},  # part -> stems (prominent); default: the stem of the same name
        # pulse_lead: the pulse's drum classes, the stems that never lead (they are the
        # pulse), and the pulse's share of each phrase's first notes (the leader has the rest)
        "pulse_classes": ["kick", "snare", "cymbal"],
        "lead_exclude": ["drums"],
        "lead_share": 0.5,
    }

    def derive(
        self, inp: StageInputs, sources: dict[str, list[Source]], tiers: list[dict], out_dir=None
    ) -> dict[str, dict]:
        """tier -> {"notes": [...], "stats": {...}} for `tiers`, from each tier's sources."""
        p = self.params
        if p["rule"] not in RULES:
            raise ValueError(f"unknown rule {p['rule']!r} (one of {', '.join(RULES)})")
        tm = TempoMap(inp.tempo_map["anchors"])
        bars = BarGrid(inp.tempo_map["time_signatures"])
        sr = inp.audio.sample_rate
        order = sorted(tiers, key=lambda t: -t["level"])  # hardest first
        hardest = order[0]
        at: dict[str, dict[Fraction, list[Source]]] = {}
        for t in tiers:
            per: dict[Fraction, list[Source]] = defaultdict(list)
            for s in sources.get(t["tier"], []):
                per[beat_to_fraction(s.event["beat"])].append(s)
            at[t["tier"]] = per
        top = at[hardest["tier"]]
        slots = []
        for b in sorted(top):
            evs = {s.event["id"]: s.event for s in top[b]}
            slots.append(Slot(b, tm.grid_sample(b), sorted(evs.values(), key=lambda e: e["id"])))
        empty = {t["tier"]: {"notes": [], "stats": self._stats(t, [], 0.0, {})} for t in tiers}
        if not slots:
            return empty
        sections = self._sections(inp.sections or [], tm, inp.audio.num_samples)
        starts = [s["start"] for s in sections]
        kept = []
        for s in slots:
            i = max(0, _bisect(starts, s.beat) - 1)
            if sections[i]["silent"]:
                continue
            s.section, s.rel = i, s.beat - sections[i]["start_beat"]
            kept.append(s)
        slots = kept
        if not slots:
            return empty
        span_start, span_end = slots[0].sample, slots[-1].sample
        span_s = max((span_end - span_start) / sr, 1.0)
        self._score(slots, bars)
        phrases = self._phrases(sections, slots, bars, tm, span_start, inp.audio.num_samples, sr)
        groups = self._repeat_groups(sections, slots) if p["share_repeats"] else []
        diag: dict = {"rule": p["rule"]}
        if p["rule"] == "layered":
            self._layers(phrases, sections, groups, hardest, span_s)
        elif p["rule"] == "pulse_lead":
            self._leaders(phrases, sections, groups, hardest, span_s, diag)
        self._share_scores(slots, groups)
        first = self._firsts(inp, top, slots, bars, tm, diag, phrases)
        sets = diag.pop("sets", None)
        shared = {s.beat: s.score for s in slots}

        out: dict[str, dict] = {}
        budgets = {}
        chosen_by: dict[str, list[Slot]] = {}
        member_of = {m: gi for gi, g in enumerate(groups) for m in g}
        pool = slots
        prefer_by: dict[str, dict[Fraction, set[str]]] = {}
        for t in order:
            name = t["tier"]
            mine = at[name]
            pool = [s for s in pool if s.beat in mine]
            if p["rule"] == "pulse_lead":
                lift, prefer_by[name] = self._interleave(pool, mine, shared, sets)
            else:
                lift = {
                    s.beat: p["rule_lift"]
                    if any(x.event["id"] in first for x in mine[s.beat])
                    else 0.0
                    for s in pool
                }
            # Repeats share the lift as they share scores, so they keep the same positions.
            pooled: dict[tuple[int, Fraction], list[Slot]] = defaultdict(list)
            for s in pool:
                if s.section in member_of:
                    pooled[(member_of[s.section], s.rel)].append(s)
            for same in pooled.values():
                mean = math.fsum(lift[s.beat] for s in same) / len(same)
                for s in same:
                    lift[s.beat] = mean
            for s in pool:
                s.score = shared[s.beat] + lift[s.beat]
            if t.get("all"):
                limit = t.get("max_divisor")
                chosen = [s for s in pool if limit is None or s.beat.denominator <= limit]
                budget = {"target_notes": t["nps"] * span_s, "all": True}
            else:
                chosen, budget = self._choose(t, pool, phrases, span_s, tm, sr)
            budgets[name] = budget
            chosen_by[name] = pool = chosen
        # A slot plays one source note in every tier that has it, chosen in the easiest of
        # them: the sources nest, so it is a source of each harder tier too (tiers nest).
        pick: dict[Fraction, Source] = {}
        for t in reversed(order):
            name = t["tier"]
            prefer = prefer_by.get(name, {})
            for s in chosen_by[name]:
                if s.beat not in pick:
                    pick[s.beat] = self._pick(
                        s, at[name][s.beat], first, phrases, prefer.get(s.beat)
                    )
        # Kit lanes: a slot keeps the piece notes an easier tier played there (tiers nest).
        kept: dict[Fraction, set[str]] = defaultdict(set)
        made = {}
        for t in reversed(order):
            name = t["tier"]
            chosen = chosen_by[name]
            notes, parts = self._derived_notes(name, chosen, at[name], first, phrases, pick, kept)
            made[name] = {"notes": notes, "stats": self._stats(t, notes, span_s, parts, chosen)}
        for t in order:
            out[t["tier"]] = made[t["tier"]]
        if out_dir is not None:
            diag["budgets"] = budgets
            diag["firsts"] = len(first)
            write_json(Path(out_dir) / "derive.json", diag)
        return out

    # -- rules ------------------------------------------------------------------------- #

    def _leaders(self, phrases, sections, groups, hardest, span_s, diag: dict) -> None:
        """Rule `pulse_lead`: per phrase, layered's leader among the stems not in
        `lead_exclude` (their layer prior 0), without its layer bonus (the scores stay)."""
        p = self.params
        keep = dict(p["layer_prior"]), p["layer_bonus"]
        try:
            p["layer_prior"] = {**keep[0], **dict.fromkeys(p["lead_exclude"], 0.0)}
            p["layer_bonus"] = 0.0
            self._layers(phrases, sections, groups, hardest, span_s)
        finally:
            p["layer_prior"], p["layer_bonus"] = keep
        for ph in phrases:  # an excluded stem leads only where nothing else plays
            if ph.layer in p["lead_exclude"]:
                ph.layer = None
        diag["leaders"] = [[fraction_to_beat(ph.start), ph.layer] for ph in phrases]

    def _firsts(
        self, inp, top, slots, bars: BarGrid, tm: TempoMap, diag: dict, phrases=()
    ) -> set[str]:
        """Event ids the rule puts first (from the hardest tier's source notes)."""
        rule = self.params["rule"]
        srcs = [x for s in slots for x in top[s.beat]]
        if rule == "layered":
            return set()
        if rule == "pulse_lead":
            classes = set(self.params["pulse_classes"])
            pulse = {x.event["id"] for x in srcs if x.event["class"] in classes}
            lead = {
                x.event["id"]
                for s in slots
                for x in top[s.beat]
                if phrases[s.phrase].layer is not None
                and x.event["stem"] == phrases[s.phrase].layer
            }
            diag["pulse"], diag["lead"] = len(pulse), len(lead)
            diag["sets"] = {"pulse": pulse, "lead": lead}
            return pulse | lead
        if rule == "pulse_changes":
            pulse = {x.event["id"] for x in srcs if x.event["class"] in PULSE}
            change = self._changes(srcs)
            diag["pulse"], diag["changes"] = len(pulse), len(change)
            return pulse | change
        by_bar: dict[Fraction, dict[str, list[Source]]] = defaultdict(lambda: defaultdict(list))
        per_beat = rule == "prominent" and self.params["prominent_window"] == "beat"
        for x in srcs:
            b = beat_to_fraction(x.event["beat"])
            w = Fraction(math.floor(b)) if per_beat else bars.bar_start(b)
            by_bar[w][x.part].append(x)
        if rule == "prominent":
            lead = self._prominent(inp, by_bar, bars, tm, diag)
        else:
            lead = self._melody(by_bar)
        diag["leaders"] = [[fraction_to_beat(b), part] for b, part in sorted(lead.items())]
        return {x.event["id"] for b, part in lead.items() for x in by_bar[b][part]}

    def _changes(self, srcs: list[Source]) -> set[str]:
        """Notes where something new starts in their part (rule `pulse_changes`)."""
        p = self.params
        window = Fraction(p["novelty_beats"])
        gap = Fraction(p["change_gap_beats"])
        by_part: dict[str, list[tuple[Fraction, dict]]] = defaultdict(list)
        for x in srcs:
            by_part[x.part].append((beat_to_fraction(x.event["beat"]), x.event))
        out = set()
        for items in by_part.values():
            items.sort(key=lambda be: (be[0], _id_key(be[1])))
            heard: list[tuple[Fraction, tuple]] = []
            prev = None
            for b, e in items:
                sig = (e["class"], e.get("pitch_midi"))
                seen = {g for hb, g in heard if b - window <= hb < b}
                if prev is None or b - prev >= gap or sig not in seen:
                    out.add(e["id"])
                heard.append((b, sig))
                if prev is None or b > prev:
                    prev = b
        return out

    def _prominent(self, inp, by_bar, bars: BarGrid, tm: TempoMap, diag: dict) -> dict:
        """Window -> the part heard loudest among those with notes in it (rule `prominent`)."""
        p = self.params
        parts = sorted({part for row in by_bar.values() for part in row})
        loud = self._loudness(inp, parts, sorted(by_bar), bars, tm)
        diag["loudness"] = "stems" if loud is not None else "notes"
        lead: dict[Fraction, str] = {}
        prev = None
        for b in sorted(by_bar):
            row = by_bar[b]
            if loud is not None:
                val = {part: loud[part][b] for part in row}
            else:
                val = {part: _salience(xs) for part, xs in row.items()}
            best = max(sorted(val), key=lambda k: val[k])
            if prev in val:
                if loud is not None:
                    keep = val[prev] >= val[best] - p["switch_db"]
                else:
                    keep = val[prev] >= (1 - p["layer_switch_margin"]) * val[best]
                if keep:
                    best = prev
            lead[b] = prev = best
        return lead

    def _melody(self, by_bar) -> dict:
        """Bar -> the melody part: the vocals, else the strongest pitched part (rule `melody`)."""
        p = self.params
        allowed = list(p["melody_parts"])
        lead: dict[Fraction, str] = {}
        prev = None
        for b in sorted(by_bar):
            row = by_bar[b]
            if "vocals" in row and "vocals" in allowed:
                lead[b] = prev = "vocals"
                continue
            val = {part: _salience(xs) for part, xs in row.items() if part in allowed}
            if not val:
                continue
            best = max(sorted(val), key=lambda k: val[k])
            if prev in val and val[prev] >= (1 - p["layer_switch_margin"]) * val[best]:
                best = prev
            lead[b] = prev = best
        return lead

    def _loudness(self, inp, parts, starts, bars: BarGrid, tm: TempoMap):
        """part -> window -> A-weighted level (dB) of the part's stems in the window (a beat or
        a bar, `prominent_window`): its loudest 1024-sample frame (`peak`) or its mean power
        (`mean`). None when a part with notes has no stem."""
        p = self.params
        stems = inp.stems or {}
        of = {part: list(p["stems_of"].get(part, [part])) for part in parts}
        if not parts or any(not [s for s in of[part] if s in stems] for part in parts):
            return None
        import soundfile as sf

        sr = inp.audio.sample_rate
        beat = p["prominent_window"] == "beat"
        bounds = [
            (b, tm.grid_sample(b), tm.grid_sample(b + (1 if beat else bars.numerator_at(b))))
            for b in starts
        ]
        peak = p["prominent_measure"] == "peak"
        out: dict[str, dict[Fraction, float]] = {}
        cache: dict[str, tuple[np.ndarray, int]] = {}
        for part in parts:
            energy = defaultdict(float)
            for stem in of[part]:
                if stem not in stems:
                    continue
                if stem not in cache:
                    x, ssr = sf.read(str(stems[stem]), dtype="float32", always_2d=True)
                    cache[stem] = (x.mean(axis=1), ssr)
                x, ssr = cache[stem]
                for b, a, z in bounds:
                    i, j = max(0, round(a * ssr / sr)), max(0, round(z * ssr / sr))
                    f = _a_weighted_peak if peak else _a_weighted_energy
                    energy[b] += f(x[i:j], ssr)
            out[part] = {b: 10 * math.log10(energy[b] + 1e-20) for b, _a, _z in bounds}
        return out

    # -- notes ------------------------------------------------------------------------- #

    def _interleave(self, pool, mine, shared, sets) -> tuple[dict, dict]:
        """Rule `pulse_lead`: per phrase, the pulse slots and the leader's slots each in score
        order, merged so that the pulse has `lead_share` w of every phrase's first slots: rank
        i of a class with share q comes at (i + 1/2) / q. The lift is rule_lift plus a priority
        by that order wide enough to outweigh any score; a slot plays the note of the class
        that placed it (`prefer`)."""
        p = self.params
        w = float(p["lead_share"])
        lift = {s.beat: 0.0 for s in pool}
        prefer: dict[Fraction, set[str]] = {}
        by_phrase: dict[int, list[Slot]] = defaultdict(list)
        for s in pool:
            by_phrase[s.phrase].append(s)
        for slots in by_phrase.values():
            keys: dict[Fraction, tuple[float, str]] = {}
            for name, q in (("pulse", w), ("lead", 1.0 - w)):
                if q <= 0:
                    continue
                mem = [s for s in slots if any(x.event["id"] in sets[name] for x in mine[s.beat])]
                mem.sort(key=lambda s: (-shared[s.beat], s.beat))
                for i, s in enumerate(mem):
                    k = (i + 0.5) / q
                    if s.beat not in keys or k < keys[s.beat][0]:
                        keys[s.beat] = (k, name)
            if not keys:
                continue
            top = max(k for k, _n in keys.values()) + 1.0
            for b, (k, name) in keys.items():
                lift[b] = p["rule_lift"] + INTERLEAVE * (1.0 - k / top)
                prefer[b] = sets[name]
        return lift, prefer

    def _pick(self, s: Slot, cands: list[Source], first: set[str], phrases, prefer=None) -> Source:
        """The source note a slot plays: the rule's first (of the class that placed the slot,
        `pulse_lead`), then the phrase's layer (`layered`, `pulse_lead`), then a hold, then the
        best event score."""
        layer = (
            phrases[s.phrase].layer if self.params["rule"] in ("layered", "pulse_lead") else None
        )

        def key(x: Source):
            return (
                x.event["id"] in first,
                prefer is not None and x.event["id"] in prefer,
                layer is not None and x.event["stem"] == layer,
                x.note["type"] == "hold",
                self._event_score(x.event, s),
                -_id_key(x.event),
            )

        return max(cands, key=key)

    def _derived_notes(self, tier, chosen, mine, first, phrases, pick, kept):
        p = self.params
        parts: dict[str, int] = defaultdict(int)
        rows = []
        min_hold = Fraction(str(self._per_tier("hold_min_beats", tier, 1)))
        beats = [s.beat for s in chosen]
        for i, s in enumerate(chosen):
            cands = mine[s.beat]
            if p["lanes"] == "drum_kit":
                for src, note in self._kit_notes(tier, cands, kept[s.beat]):
                    rows.append((src.event["sample"], src.event["id"], note))
                    parts[src.part] += 1
                    kept[s.beat].add(src.event["id"])
                continue
            want = pick[s.beat].event["id"]
            src = next((x for x in cands if x.event["id"] == want), None)
            if src is None:  # sources that do not nest: this tier's own choice
                src = self._pick(s, cands, first, phrases)
            note = {"event": src.event["id"], "type": "tap", "lane": None}
            if src.note["type"] == "hold":
                end = beat_to_fraction(src.note["end_beat"])
                nxt = beats[i + 1] if i + 1 < len(beats) else None
                if nxt is not None and nxt < end:  # it stops at the next note
                    end = nxt
                if end - s.beat >= min_hold:
                    note["type"] = "hold"
                    note["end_beat"] = fraction_to_beat(end)
            merged = [*src.note.get("merged_events", [])]
            for x in cands:
                if x is not src:
                    merged += [x.event["id"], *x.note.get("merged_events", [])]
            merged = list(dict.fromkeys(m for m in merged if m != src.event["id"]))
            if merged:
                note["merged_events"] = merged
            note["from"] = _link(src)
            rows.append((src.event["sample"], src.event["id"], note))
            parts[src.part] += 1
        rows.sort(key=lambda r: (r[0], r[1], r[2]["lane"] if r[2]["lane"] is not None else -1))
        return [n for _s, _i, n in rows], dict(parts)

    def _kit_notes(
        self, tier: str, cands: list[Source], before: set[str] = frozenset()
    ) -> list[tuple[Source, dict]]:
        """The drums chart's notes at one slot: its piece notes on their lanes. The notes an
        easier tier played here (`before`) come first and always stay."""
        p = self.params
        prio = p["drum_priority"].get(tier, p["drum_priority"]["default"])
        limit = int(p["drum_max_hits"].get(tier, 3))

        def rank(x: Source):
            piece = x.part
            return (
                x.event["id"] not in before,
                x.note["type"] != "hold",
                list(prio).index(piece) if piece in prio else len(prio),
                _id_key(x.event),
            )

        lane_of = p["kit_lanes"]
        order = sorted((x for x in cands if x.part in lane_of), key=rank)
        keep, lanes = [], {}
        for x in order:
            if len(keep) >= limit and x.event["id"] not in before:
                break
            if lane_of[x.part] in lanes:  # a second piece on a lane (hi-hat, ride): merged
                continue
            keep.append(x)
            lanes[lane_of[x.part]] = x
        out = []
        for x in keep:
            note = {"event": x.event["id"], "type": x.note["type"], "lane": lane_of[x.part]}
            if x.note["type"] == "hold":
                note["end_beat"] = x.note["end_beat"]
            if x.note.get("merged_events"):
                note["merged_events"] = list(x.note["merged_events"])
            note["from"] = _link(x)
            out.append((x, note))
        if not out:
            return out
        note_of = {id(x): note for x, note in out}
        kept = set(note_of)
        for x in cands:  # the rest: into its lane's note, else into the first
            if id(x) in kept:
                continue
            on = lanes.get(lane_of.get(x.part))
            target = note_of[id(on)] if on is not None else out[0][1]
            ids = [x.event["id"], *x.note.get("merged_events", [])]
            target["merged_events"] = list(dict.fromkeys([*target.get("merged_events", []), *ids]))
        return out

    def _stats(self, tier: dict, notes: list[dict], span_s: float, parts: dict, chosen=None):
        n = len(chosen) if chosen is not None else 0
        return {
            "notes": len(notes),
            "positions": n,
            "holds": sum(1 for x in notes if x["type"] == "hold"),
            "target_nps": tier["nps"],
            "nps": n / span_s if span_s else 0.0,
            "span_s": span_s,
            "max_divisor": tier.get("max_divisor"),
            "support_threshold": self.params["support_threshold"],
            "rule": self.params["rule"],
            "parts": dict(sorted(parts.items())),
        }


def _link(src: Source) -> dict:
    """The derived note's `from` (spec/FORMAT.md, charts: notes[].from): its source note."""
    return {"chart": src.chart, "event": src.event["id"]}


def _clamp(x) -> float:
    return min(1.0, max(0.0, float(x)))


def _salience(xs: list[Source]) -> float:
    """Sum of strength times confidence of a part's notes (without stems)."""
    return math.fsum(_clamp(x.event["strength"]) * _clamp(x.event["confidence"]) for x in xs)


def _bisect(starts: list, beat) -> int:
    return bisect_right(starts, beat)


def _a_weighting(freqs: np.ndarray) -> np.ndarray:
    """IEC 61672 A-weighting as a power gain (relative; the constant cancels between parts)."""
    f2 = freqs.astype(np.float64) ** 2
    ra = (12194.0**2 * f2**2) / (
        (f2 + 20.6**2) * np.sqrt((f2 + 107.7**2) * (f2 + 737.9**2)) * (f2 + 12194.0**2)
    )
    return ra**2


def _a_weighted_peak(x: np.ndarray, sr: int, n: int = 1024) -> float:
    """The A-weighted power of the loudest n-sample frame of a stretch of audio."""
    k = len(x) // n
    if k < 1:
        return _a_weighted_energy(x, sr)
    frames = x[: k * n].reshape(k, n).astype(np.float64)
    w = _a_weighting(np.fft.rfftfreq(n, 1.0 / sr))
    return float(((np.abs(np.fft.rfft(frames, axis=1)) ** 2 * w).sum(axis=1) / n**2).max())


def _a_weighted_energy(x: np.ndarray, sr: int) -> float:
    """Mean A-weighted power of a stretch of audio."""
    if len(x) < 2:
        return 0.0
    spec = np.fft.rfft(x.astype(np.float64))
    w = _a_weighting(np.fft.rfftfreq(len(x), 1.0 / sr))
    return float(np.sum(np.abs(spec) ** 2 * w) / len(x) ** 2)
