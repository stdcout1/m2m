"""`split_v1`: one chart set per instrument (track SPLIT, docs/tracks/SPLIT.md).

Charts are written within m2m-chart/0.1 as m2m.split describes ("bass.hard", stats.instrument).
The selector only chooses among lattice events (invariant 2); every choice of positions is
heuristic_v1's (track C), run once per instrument on that instrument's events:

1. Instruments. An instrument's events are the lattice events of its stems (`stems_of`),
   the profile's split-only events included (StageInputs.split_events). It gets charts when
   at least one of its stems has energy (the separator's stems not flagged empty, when the
   run has stems) and its eligible events (heuristic_v1's eligibility: on grid, confidence
   and timing confidence floors) number at least `min_slots` distinct grid positions and
   `min_nps` per second over the song's eligible span (presence; split.json records every
   decision).
2. Density per instrument. Each tier's target is relative to the instrument's own activity:
   min(`cap` notes per second, `frac` times the instrument's eligible positions per second),
   with the tier's finest subdivision as in heuristic_v1. A sparse bass part keeps its shape
   on every tier instead of being filled to a whole-song target it cannot reach.
   `tier_targets` (instrument -> tier -> notes per second) replaces a relative target with an
   absolute one. When that lifts a tier above its relative target, each harder tier without
   its own keeps its relative spacing between the lifted one and the instrument's activity:
   lifted + (frac - lifted frac) / (1 - lifted frac) * (activity - lifted), if that is more
   than its relative target. A part no denser than the lifted tier leaves no room to spread:
   its harder tiers take their caps and play the whole part, as the default's harder tiers
   do (0.6.1; at the lifted target they were one chart with it). A tier's target is never
   below the easier tier's. By default the drums' easy tier takes the default profile's easy
   target (heuristic_v1's DEFAULT_TIERS, 1.5 per second; 0.6.0): the drums chart is the
   default's whole-song chart's material, its easy tier then mostly the default's easy
   positions, and the 808s the default holds in easy are held there too (rule 5). A busy
   part (from 6 positions per second) keeps its relative ladder; a sparse one (bladee's
   drums, 3.1) gets the default's easy and its harder tiers spread above it.
3. Positions per tier: heuristic_v1 with those targets on the instrument's events alone
   (phrases, intensity pacing, repeats, strict subset tiers; one stem, so no layer switching).
4. Notes per chosen position. Without lanes: heuristic_v1's note (one per position, the other
   events in `merged_events`). With lanes (`lanes: true`), a position may become a chord:
   - drums: one note per kit lane (m2m.split.DRUM_LANES), at most `drum_max_hits[tier]`,
     kick and snare first;
   - pitched: at most `max_chord[tier]` notes, the representative first, then the highest and
     the lowest pitch; lanes from the pitch's rank among the distinct pitches the tier plays
     in its `lane_window_bars`-bar window, `lanes_per_tier[tier]` lanes, so the same pitch
     keeps its lane and the contour keeps its direction within a window (Rock Band authoring:
     frets follow the relative contour, re-mapped per section). Notes landing on one lane
     merge.
   Events of the position left out are listed in a kept note's `merged_events`. Easier tiers
   pick from the same ordered list, so chord tones stay subsets of the tier above.
5. Holds (0.3.0): heuristic_v1's hold planner (track C, docs/tracks/C.md "Long notes"), run
   per instrument with the default profile's settings (`heuristic`, DEFAULT_HOLDS: `replace`,
   minimum 1.5 / 1.5 / 1 / 1 beats from easy to expert, taps replaced in easy only, kicks may
   hold, and in easy an 808 holds through the kicks inside it, `hold_absorb`). It chooses which positions hold and until when: a hold ends at its event's measured
   end (`end_beat`), and no other note of the tier starts inside it. A kick holds when the
   lattice gave it a length (track E's `sustain`: the 808 it starts in the bass stem), so the
   drums chart holds the 808s where the default's whole-song chart does (in easy, on the
   default's easy target, rule 2), and the bass chart holds the bass stem's own long notes.
   With lanes, the hold goes to the held event's lane;
   chord tones and other pads at its position stay taps, and a held drum lane is kept before
   `drum_priority` (easy: snare and cymbal before the kick) picks the others.
   `instrument_holds` (instrument -> heuristic_v1 settings over `heuristic`) changes how taps
   sit inside an instrument's holds, e.g. for drums `hold_overlap: lanes` with `hold_absorb`:
   a kick inside a kick's 808 goes (the hold's own lane), the snare and hi-hats stay on
   theirs. By default (0.7.0, DEFAULT_INSTRUMENT_HOLDS) the drums chart does that from normal
   up and absorbs in easy too; every other instrument is as `heuristic`. (0.2.x used
   Rock Band Network holds on pitched notes only: longer than a dotted 8th above 100 BPM and a
   gap before the next position.)
6. Time basis. Split charts are judged on `time_basis` (default grid, as heuristic_v1).
   With `off_grid: true` an event off the grid is eligible too (its `beat` is still the
   nearest grid position; heuristic_v1 alone takes on-grid events only); meant for
   `time_basis: measured`, where a note is judged at its measured sample, so an instrument
   that sits behind the beat (a renderer's latency, a laid-back bass) keeps its own time.
   `off_grid` may also list instruments: only their events are eligible off the grid (an
   event's instrument is the one whose stems hold it), e.g. every pitched part but the drums.
7. Optional charts: `mix_charts` adds the whole-song charts (plain tier ids): heuristic_v1
   with `heuristic` (the default profile's selector settings) on the lattice's `events`
   alone, never on split-only events (m2m.lattice, step 4). On the default's lattice they
   are the default profile's charts, byte for byte, `selector` heuristic_v1 included (the
   pipeline records it through `inner_backends`). `lead_chart` adds a LEAD chart set: per
   `lead_window_bars` window the pitched instrument
   (of `lead_instruments`) with the most salient eligible events (sum of strength times
   confidence), kept unless another beats it by `lead_switch_margin`; heuristic_v1 then
   chooses among those events only.
"""

from __future__ import annotations

import copy
from collections import defaultdict
from dataclasses import replace
from fractions import Fraction
from pathlib import Path

from m2m import split
from m2m.backends import select_heuristic
from m2m.backends.select_heuristic import DEFAULT_TIERS, HeuristicSelector
from m2m.jsonio import write_json
from m2m.stages import BackendInfo, SelectorBackend, StageInputs, register
from m2m.timebase import BarGrid, TempoMap, beat_to_fraction

# frac: share of the instrument's own eligible positions per second; cap: notes per second.
SPLIT_TIERS = [
    {"tier": "easy", "level": 2, "frac": 0.25, "cap": 1.5, "max_divisor": 2},
    {"tier": "normal", "level": 4, "frac": 0.45, "cap": 3.0, "max_divisor": 2},
    {"tier": "hard", "level": 7, "frac": 0.7, "cap": 5.0, "max_divisor": 4},
    {"tier": "expert", "level": 9, "frac": 1.0, "cap": 8.0, "max_divisor": None},
]
DRUM_PRIORITY = ("kick", "snare", "cymbal", "hihat", "tom")
# The default profile's easy target (heuristic_v1's tiers): the drums' easy tier (rule 2).
DEFAULT_EASY_NPS = next(t["nps"] for t in DEFAULT_TIERS if t["tier"] == "easy")
# The default profile's hold settings (profiles/holds_kick808_absorb.yaml), for the inner
# heuristic_v1 runs. `heuristic` replaces them as a whole: repeat them when setting it.
DEFAULT_HOLDS = {
    "hold_mode": "replace",
    "hold_min_beats": {"easy": 1.5, "normal": 1.5, "hard": 1, "expert": 1},
    "hold_replace_tiers": ["easy"],
    "hold_drum_classes": ["kick"],
    "hold_absorb": {"easy": True},  # 0.7.0: easy's 808s hold through the kicks inside them
}
# 0.7.0 (track C, "Taps inside a long note"): the drums chart's 808s continue through the kicks
# inside them in every tier, and from normal up the other pieces stay inside on their lanes.
DEFAULT_INSTRUMENT_HOLDS = {
    "drums": {
        "hold_overlap": {"easy": "none", "normal": "lanes", "hard": "lanes", "expert": "lanes"},
        "hold_absorb": {"easy": True, "normal": True, "hard": True, "expert": True},
    }
}


@register
class SplitSelector(SelectorBackend):
    key = "split_v1"
    info = BackendInfo(
        name="split selector v1 (heuristic_v1 per instrument)",
        # 0.7.0: holds continue through the kicks inside them (the human: "it should
        #        continue"): `hold_absorb` in easy (whole-song and every part), and the drums
        #        chart holds its 808s on the kick lane from normal up (DEFAULT_INSTRUMENT_HOLDS);
        # 0.6.1: a part no denser than a lifted tier: its harder tiers at their caps;
        # 0.6.0: drums' easy tier at the default's easy target, harder tiers spread above
        #        it (`tier_targets`), so it holds the default's easy 808s;
        # 0.5.0: whole-song charts are heuristic_v1's own on the lattice's events alone (no
        #        split-only events, grid time basis, selector heuristic_v1); an instrument
        #        whose stems are all flagged empty gets no charts;
        # 0.4.0: `instrument` and `lanes` fields (the contract's split charts);
        # 0.3.0: holds from heuristic_v1's planner (the default's settings), kicks included;
        # 0.2.1: `off_grid` may list instruments (same charts otherwise)
        version="0.7.0",
        role="note selection: one chart set per instrument, relative density, lanes",
        license="MIT",
        license_class="permissive",
    )
    defaults = {
        "instruments": list(split.INSTRUMENTS),
        "stems_of": {},  # instrument -> stems; default: the stem of the same name
        "tiers": SPLIT_TIERS,
        "min_slots": 16,
        "min_nps": 0.2,
        "lanes": True,
        "lanes_per_tier": {"easy": 3, "normal": 4, "hard": 5, "expert": 5},
        "max_chord": {"easy": 1, "normal": 2, "hard": 2, "expert": 3},
        "drum_max_hits": {"easy": 1, "normal": 2, "hard": 3, "expert": 3},
        "drum_priority": {
            "easy": ["snare", "cymbal", "kick", "hihat", "tom"],
            "default": list(DRUM_PRIORITY),
        },
        "lane_window_bars": 4,
        "time_basis": "grid",
        "off_grid": False,
        "mix_charts": True,
        "lead_chart": False,
        "lead_instruments": ["vocals", "guitar", "piano", "other"],
        "lead_window_bars": 4,
        "lead_switch_margin": 0.2,
        "heuristic": dict(DEFAULT_HOLDS),  # parameters for the inner heuristic_v1 runs
        # instrument -> heuristic_v1 settings over `heuristic` for that instrument's charts
        # (rule 5: how taps sit inside holds on its lanes); replaced as a whole when set
        "instrument_holds": DEFAULT_INSTRUMENT_HOLDS,
        # instrument -> tier -> absolute notes per second (rule 2)
        "tier_targets": {"drums": {"easy": DEFAULT_EASY_NPS}},
    }

    # ---------------------------------------------------------------------------------- #

    def code_files(self) -> list[Path]:
        """heuristic_v1 and m2m.split decide these charts too: part of the cache key."""
        files = {*super().code_files(), Path(select_heuristic.__file__), Path(split.__file__)}
        return sorted(files)

    def inner_backends(self) -> list:
        """The whole-song charts' selector (rule 7), for provenance.models."""
        return [self._inner()] if self.params["mix_charts"] else []

    def _inner(self, tiers: list[dict] | None = None, inst: str | None = None) -> HeuristicSelector:
        """heuristic_v1 with this selector's settings; `tiers=None` gives the whole-song
        (MIX) selector, exactly heuristic_v1 with `heuristic` parameters. An instrument's
        `instrument_holds` go over `heuristic` for its charts."""
        params = copy.deepcopy(self.params["heuristic"])
        if inst is not None:
            params.update(copy.deepcopy(self.params["instrument_holds"].get(inst) or {}))
        if tiers is not None:
            params["tiers"] = tiers
            params["time_basis"] = self.params["time_basis"]
        return HeuristicSelector(params)

    def _stems(self, inst: str) -> set[str]:
        return set(self.params["stems_of"].get(inst, [inst]))

    def select(self, inp: StageInputs, out_dir: Path) -> list[dict]:
        p = self.params
        tm = TempoMap(inp.tempo_map["anchors"])
        bars = BarGrid(inp.tempo_map["time_signatures"])
        sr = inp.audio.sample_rate
        events = sorted(
            [*(inp.events or []), *(inp.split_events or [])], key=lambda e: (e["sample"], e["id"])
        )
        probe = self._inner()
        hp = probe.params
        inst_of = {s: i for i in (*split.INSTRUMENTS, *p["instruments"]) for s in self._stems(i)}

        def off(e: dict) -> bool:
            """Whether this event may be charted off the grid (`off_grid`, rule 6)."""
            og = p["off_grid"]
            if isinstance(og, bool):
                return og
            return inst_of.get(e["stem"], e["stem"]) in og

        def eligible(e: dict) -> bool:
            return (
                (e["on_grid"] or off(e))
                and e["timing_confidence"] >= hp["min_timing_confidence"]
                and e["confidence"] >= hp["min_confidence"]
            )

        elig = [e for e in events if eligible(e)]
        span = (
            max((max(e["sample"] for e in elig) - min(e["sample"] for e in elig)) / sr, 1.0)
            if elig
            else 1.0
        )
        charts: list[dict] = []
        report: dict = {
            "span_s": span,
            "events": len(inp.events or []),
            "split_only_events": len(inp.split_events or []),
            "instruments": {},
        }

        if p["mix_charts"]:  # rule 7: heuristic_v1's own charts on inp.events alone
            d = out_dir / "mix"
            d.mkdir(parents=True, exist_ok=True)
            charts += self._inner().select(replace(inp, split_events=None), d)

        # Stems with energy (rule 1); None when the run has no separated stems to judge.
        energy = None
        if inp.stems_meta and inp.stems_meta.get("stems"):
            energy = {n: bool(m.get("energy", True)) for n, m in inp.stems_meta["stems"].items()}

        groups: dict[str, list[dict]] = {}
        for inst in p["instruments"]:
            stems = self._stems(inst)
            groups[inst] = [e for e in events if e["stem"] in stems]
        if p["lead_chart"]:
            groups[split.LEAD] = self._lead_events(events, eligible, bars, tm, report)

        for inst, evs in groups.items():
            positions = {beat_to_fraction(e["beat"]) for e in evs if eligible(e)}
            nps = len(positions) / span
            row = {"events": len(evs), "eligible_positions": len(positions), "nps": nps}
            row["charted"] = len(positions) >= p["min_slots"] and nps >= p["min_nps"]
            if energy is not None and inst != split.LEAD:
                row["stems_with_energy"] = sorted(s for s in self._stems(inst) if energy.get(s))
                if not row["stems_with_energy"]:
                    row["charted"] = False  # every stem of it flagged empty, or absent
            report["instruments"][inst] = row
            if not row["charted"]:
                continue
            tiers = self._targets(inst, nps)
            row["target_nps"] = {t["tier"]: t["nps"] for t in tiers}
            d = out_dir / inst
            d.mkdir(parents=True, exist_ok=True)
            pool = [{**e, "on_grid": True} if off(e) else e for e in evs]
            sub = self._inner(tiers, inst).select(replace(inp, events=pool), d)
            by_id = {e["id"]: e for e in evs}
            for c in sub:
                c = self._own(c)
                c["id"] = split.chart_id(inst, c["tier"])
                c["stats"]["instrument"] = inst
                c["instrument"] = inst  # FORMAT.md, charts: instrument (since d9a6710)
                if p["lanes"]:
                    self._lanes(c, inst, by_id, bars)
                charts.append(c)
        write_json(out_dir / "split.json", report)
        return charts

    def _targets(self, inst: str, nps: float) -> list[dict]:
        """The instrument's tiers for heuristic_v1 (rule 2), in `tiers` order."""
        p = self.params
        fixed = p["tier_targets"].get(inst, {})
        target: dict[str, float] = {}
        floor = 0.0
        pin = None  # (frac, target) of the last tier an absolute target lifted
        for t in sorted(p["tiers"], key=lambda t: t["level"]):
            v = fixed.get(t["tier"])
            frac, cap = float(t["frac"]), float(t["cap"])
            rel = min(cap, frac * nps)
            if v is not None:
                value = float(v)
                if value > rel and frac < 1:
                    pin = (frac, value)
            elif pin is not None:  # keep the relative spacing between the pin and the top
                f0, t0 = pin
                if nps <= t0:  # no room above the pin: the whole part, as the default plays it
                    value = cap
                else:
                    value = max(rel, min(cap, t0 + (frac - f0) / (1 - f0) * (nps - t0)))
            else:
                value = rel
            target[t["tier"]] = floor = max(round(value, 4), floor)
        return [
            {
                "tier": t["tier"],
                "level": t["level"],
                "nps": target[t["tier"]],
                "max_divisor": t.get("max_divisor"),
            }
            for t in p["tiers"]
        ]

    def _own(self, chart: dict) -> dict:
        chart = copy.deepcopy(chart)
        chart["selector"] = self.model_id
        return chart

    # -- lead ----------------------------------------------------------------------------- #

    def _lead_events(self, events, eligible, bars: BarGrid, tm: TempoMap, report: dict):
        p = self.params
        insts = [i for i in p["lead_instruments"]]
        stems = {i: self._stems(i) for i in insts}
        windows: dict[Fraction, dict[str, float]] = defaultdict(lambda: defaultdict(float))
        win_of = {}
        n = max(1, int(p["lead_window_bars"]))
        for e in events:
            inst = next((i for i in insts if e["stem"] in stems[i]), None)
            if inst is None or not eligible(e):
                continue
            b = beat_to_fraction(e["beat"])
            w = self._window_start(b, bars, n)
            win_of[e["id"]] = w
            windows[w][inst] += float(e["strength"]) * float(e["confidence"])
        chosen: dict[Fraction, str] = {}
        prev = None
        for w in sorted(windows):
            sal = windows[w]
            best = max(sorted(sal), key=lambda i: sal[i])
            if prev in sal and sal[best] <= sal[prev] * (1 + p["lead_switch_margin"]):
                best = prev
            chosen[w] = prev = best
        report["lead"] = [
            {"window_beat": str(w), "instrument": i} for w, i in sorted(chosen.items())
        ]
        out = []
        for e in events:
            w = win_of.get(e["id"])
            if w is not None and e["stem"] in stems[chosen[w]]:
                out.append(e)
        return out

    @staticmethod
    def _window_start(beat: Fraction, bars: BarGrid, n_bars: int) -> Fraction:
        """Start of the n-bar window holding `beat`, counting bars from beat 0."""
        start = bars.bar_start(beat)
        k = 0
        b = Fraction(0)
        lines = []
        while b <= start:  # bar lines from 0 to the beat's bar
            lines.append(b)
            b = b + bars.numerator_at(b)
            k += 1
        idx = len(lines) - 1
        return lines[idx - idx % n_bars] if beat >= 0 else start

    # -- lanes and chords ------------------------------------------------------------------ #

    def _lanes(self, chart: dict, inst: str, by_id: dict, bars: BarGrid) -> None:
        p = self.params
        tier = chart["tier"]
        drums = inst == "drums"
        out = []
        positions = []
        for note in chart["notes"]:
            ids = [note["event"], *note.get("merged_events", [])]
            evs = [by_id[i] for i in ids if i in by_id]
            positions.append((beat_to_fraction(by_id[note["event"]]["beat"]), note, evs))
        if drums:
            limit = int(p["drum_max_hits"].get(tier, 3))
            prio = p["drum_priority"].get(tier, p["drum_priority"]["default"])
            for _b, note, evs in positions:
                out += self._drum_notes(note, evs, limit, prio)
            chart["stats"]["lanes"] = {"scheme": "drum_kit", "map": dict(split.DRUM_LANES)}
            chart["lanes"] = {"count": len(split.DRUM_LANES), "scheme": "drum_kit"}
        else:
            limit = int(p["max_chord"].get(tier, 1))
            n_lanes = int(p["lanes_per_tier"].get(tier, 5))
            picked = [(b, note, self._chord(note, evs, limit)) for b, note, evs in positions]
            lane_of = self._lane_map(picked, n_lanes, bars)
            for _b, note, chord in picked:
                out += self._pitched_notes(note, chord, lane_of)
            chart["stats"]["lanes"] = {
                "scheme": "pitch_rank",
                "count": n_lanes,
                "window_bars": int(p["lane_window_bars"]),
            }
            chart["lanes"] = {"count": n_lanes, "scheme": "pitch_rank"}
        out.sort(key=lambda x: (x[0], x[1], x[2]["lane"] if x[2]["lane"] is not None else -1))
        chart["notes"] = [n for _s, _i, n in out]
        chart["stats"]["chord_notes"] = len(chart["notes"]) - len(positions)
        chart["stats"]["holds"] = sum(1 for n in chart["notes"] if n["type"] == "hold")

    @staticmethod
    def _held(note: dict, e: dict) -> dict:
        """The lane note of event `e`: heuristic_v1's hold when `e` is the held event."""
        n = {"event": e["id"], "type": "tap", "lane": None}
        if note["type"] == "hold" and e["id"] == note["event"]:
            n["type"] = "hold"
            n["end_beat"] = note["end_beat"]
        return n

    @classmethod
    def _drum_notes(cls, note: dict, evs: list[dict], limit: int, prio) -> list[tuple]:
        rep = evs[0] if evs else None
        by_lane: dict[int, list[dict]] = defaultdict(list)
        other = []
        for e in evs:
            lane = split.DRUM_LANES.get(e["class"])
            (by_lane[lane] if lane is not None else other).append(e)
        if not by_lane:  # a generic onset: no kit lane
            return [(rep["sample"], rep["id"], note)] if rep else []
        order = sorted(
            by_lane,
            key=lambda ln: list(prio).index(
                next(c for c, v in split.DRUM_LANES.items() if v == ln)
            ),
        )
        held_lane = split.DRUM_LANES.get(rep["class"]) if note["type"] == "hold" else None
        if held_lane is not None:  # the held hit's pad first: the hold is the position's note
            order = [held_lane] + [ln for ln in order if ln != held_lane]
        keep = order[:limit]
        notes = []
        for ln in keep:
            first = rep if ln == held_lane else sorted(by_lane[ln], key=lambda e: e["id"])[0]
            n = {**cls._held(note, first), "lane": ln}
            notes.append([first, n])
        rest = [e["id"] for e in evs if e["id"] not in {x[0]["id"] for x in notes}]
        if rest:
            notes[0][1]["merged_events"] = rest
        return [(e["sample"], e["id"], n) for e, n in notes]

    @staticmethod
    def _chord(note: dict, evs: list[dict], limit: int) -> list[dict]:
        """The position's events in chord order: the representative, then the highest and
        the lowest pitch, alternately; the first `limit` play."""
        if not evs:
            return []
        rep = evs[0]
        rest = sorted(
            (e for e in evs[1:] if e.get("pitch_midi") is not None),
            key=lambda e: (e["pitch_midi"], e["id"]),
        )
        order = [rep]
        lo, hi = 0, len(rest) - 1
        take_hi = True
        while lo <= hi:
            if take_hi:
                order.append(rest[hi])
                hi -= 1
            else:
                order.append(rest[lo])
                lo += 1
            take_hi = not take_hi
        order += [e for e in evs[1:] if e.get("pitch_midi") is None]
        return order[: max(1, limit)] + [{"_merged": e} for e in order[max(1, limit) :]]

    def _lane_map(self, picked, n_lanes: int, bars: BarGrid) -> dict[str, int]:
        """event id -> lane: the pitch's rank among the distinct pitches played in its
        window, spread over n_lanes (centred when there are fewer pitches than lanes)."""
        n_bars = max(1, int(self.params["lane_window_bars"]))
        win: dict[Fraction, list[dict]] = defaultdict(list)
        for b, _note, chord in picked:
            w = self._window_start(b, bars, n_bars)
            win[w] += [e for e in chord if "_merged" not in e]
        lane_of: dict[str, int] = {}
        for evs in win.values():
            pitches = sorted({e["pitch_midi"] for e in evs if e.get("pitch_midi") is not None})
            k = len(pitches)
            for e in evs:
                if e.get("pitch_midi") is None:
                    lane_of[e["id"]] = n_lanes // 2
                    continue
                r = pitches.index(e["pitch_midi"])
                if k <= n_lanes:
                    lane_of[e["id"]] = (n_lanes - k) // 2 + r
                else:
                    lane_of[e["id"]] = min(n_lanes - 1, r * n_lanes // k)
        return lane_of

    def _pitched_notes(self, note: dict, chord: list[dict], lane_of: dict) -> list[tuple]:
        """One note per lane; the held event (the representative, first in chord order)
        keeps heuristic_v1's hold, the other chord tones are taps."""
        plays = [e for e in chord if "_merged" not in e]
        merged = [e["_merged"]["id"] for e in chord if "_merged" in e]
        notes: dict[int, list] = {}
        for e in plays:
            lane = lane_of.get(e["id"], 0)
            if lane in notes:  # same lane: one note
                merged.append(e["id"])
                continue
            notes[lane] = [e, {**self._held(note, e), "lane": lane}]
        if not notes:
            return []
        first = min(notes.values(), key=lambda x: x[0]["id"] != note["event"])
        if merged:
            first[1]["merged_events"] = sorted(set(merged))
        return [(e["sample"], e["id"], n) for e, n in notes.values()]
