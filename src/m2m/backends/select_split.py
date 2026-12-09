"""`split_v1`: one chart set per instrument (track SPLIT, docs/tracks/SPLIT.md).

Charts are written within m2m-chart/0.1 as m2m.split describes ("bass.hard", stats.instrument).
The selector only chooses among lattice events (invariant 2); every choice of positions is
heuristic_v1's (track C), run once per instrument on that instrument's events:

1. Instruments. An instrument's events are the lattice events of its stems (`stems_of`).
   It gets charts when its eligible events (heuristic_v1's eligibility: on grid, confidence
   and timing confidence floors) number at least `min_slots` distinct grid positions and
   `min_nps` per second over the song's eligible span (presence; selection.json records
   every decision).
2. Density per instrument. Each tier's target is relative to the instrument's own activity:
   min(`cap` notes per second, `frac` times the instrument's eligible positions per second),
   with the tier's finest subdivision as in heuristic_v1. A sparse bass part keeps its shape
   on every tier instead of being filled to a whole-song target it cannot reach.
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
5. Holds (Rock Band Network rules): a pitched note becomes a hold when its event lasts
   longer than a dotted 8th above 100 BPM, an 8th at or below (`hold_min_beats`), and its end
   leaves a gap before the next chosen position (`hold_gap_beats`: a quarter of a beat on hard
   and expert, a beat on easy and normal); otherwise it stays a tap (the hold is dropped,
   never shortened). Drums: `drum_priority` per tier (easy: snare and cymbal before the kick).
   (0.1.0 used heuristic_v1's rule: at least a beat, ending at or before the next position.)
6. Time basis. Split charts are judged on `time_basis` (default grid, as heuristic_v1).
   With `off_grid: true` an event off the grid is eligible too (its `beat` is still the
   nearest grid position; heuristic_v1 alone takes on-grid events only); meant for
   `time_basis: measured`, where a note is judged at its measured sample, so an instrument
   that sits behind the beat (a renderer's latency, a laid-back bass) keeps its own time.
   `off_grid` may also list instruments: only their events are eligible off the grid (an
   event's instrument is the one whose stems hold it), e.g. every pitched part but the drums.
7. Optional charts: `mix_charts` adds heuristic_v1's whole-song charts (plain tier ids);
   `lead_chart` adds a LEAD chart set: per `lead_window_bars` window the pitched instrument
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
from m2m.backends.select_heuristic import (
    DEFAULT_TIERS,
    HOLD_CLASSES,
    HeuristicSelector,
)
from m2m.jsonio import write_json
from m2m.stages import BackendInfo, SelectorBackend, StageInputs, register
from m2m.timebase import BarGrid, TempoMap, beat_to_fraction, fraction_to_beat

# frac: share of the instrument's own eligible positions per second; cap: notes per second.
SPLIT_TIERS = [
    {"tier": "easy", "level": 2, "frac": 0.25, "cap": 1.5, "max_divisor": 2},
    {"tier": "normal", "level": 4, "frac": 0.45, "cap": 3.0, "max_divisor": 2},
    {"tier": "hard", "level": 7, "frac": 0.7, "cap": 5.0, "max_divisor": 4},
    {"tier": "expert", "level": 9, "frac": 1.0, "cap": 8.0, "max_divisor": None},
]
DRUM_PRIORITY = ("kick", "snare", "cymbal", "hihat", "tom")


@register
class SplitSelector(SelectorBackend):
    key = "split_v1"
    info = BackendInfo(
        name="split selector v1 (heuristic_v1 per instrument)",
        version="0.2.1",  # 0.2.1: `off_grid` may list instruments (same charts otherwise)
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
        "hold_min_beats": {"bpm": 100, "slow": 0.5, "fast": 0.75},
        "hold_gap_beats": {"easy": 1, "normal": 1, "hard": 0.25, "expert": 0.25},
        "lane_window_bars": 4,
        "time_basis": "grid",
        "off_grid": False,
        "mix_charts": True,
        "lead_chart": False,
        "lead_instruments": ["vocals", "guitar", "piano", "other"],
        "lead_window_bars": 4,
        "lead_switch_margin": 0.2,
        "heuristic": {},  # parameters for the inner heuristic_v1 runs
    }

    # ---------------------------------------------------------------------------------- #

    def _inner(self, tiers: list[dict] | None = None) -> HeuristicSelector:
        """heuristic_v1 with this selector's settings; `tiers=None` gives the whole-song
        (MIX) selector, exactly heuristic_v1 with `heuristic` parameters."""
        params = copy.deepcopy(self.params["heuristic"])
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
        self._sr = sr
        events = list(inp.events or [])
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
        report: dict = {"span_s": span, "instruments": {}}

        if p["mix_charts"]:
            d = out_dir / "mix"
            d.mkdir(parents=True, exist_ok=True)
            for c in self._inner(DEFAULT_TIERS).select(inp, d):
                charts.append(self._own(c))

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
            report["instruments"][inst] = row
            if not row["charted"]:
                continue
            tiers = [
                {
                    "tier": t["tier"],
                    "level": t["level"],
                    "nps": round(min(float(t["cap"]), float(t["frac"]) * nps), 4),
                    "max_divisor": t.get("max_divisor"),
                }
                for t in p["tiers"]
            ]
            row["target_nps"] = {t["tier"]: t["nps"] for t in tiers}
            d = out_dir / inst
            d.mkdir(parents=True, exist_ok=True)
            pool = [{**e, "on_grid": True} if off(e) else e for e in evs]
            sub = self._inner(tiers).select(replace(inp, events=pool), d)
            by_id = {e["id"]: e for e in evs}
            for c in sub:
                c = self._own(c)
                c["id"] = split.chart_id(inst, c["tier"])
                c["stats"]["instrument"] = inst
                if p["lanes"]:
                    self._lanes(c, inst, by_id, tm, bars)
                charts.append(c)
        write_json(out_dir / "split.json", report)
        return charts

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

    def _lanes(self, chart: dict, inst: str, by_id: dict, tm: TempoMap, bars: BarGrid) -> None:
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
        else:
            limit = int(p["max_chord"].get(tier, 1))
            n_lanes = int(p["lanes_per_tier"].get(tier, 5))
            picked = [(b, note, self._chord(note, evs, limit)) for b, note, evs in positions]
            lane_of = self._lane_map(picked, n_lanes, bars)
            nxt = [b for b, _n, _e in picked][1:] + [None] * bool(picked)
            gap = Fraction(p["hold_gap_beats"].get(tier, 0.25))
            for (b, note, chord), b_next in zip(picked, nxt, strict=True):
                min_len = self._hold_min(tm, by_id[note["event"]]["sample"])
                out += self._pitched_notes(note, chord, lane_of, b, b_next, min_len, gap)
            chart["stats"]["lanes"] = {
                "scheme": "pitch_rank",
                "count": n_lanes,
                "window_bars": int(p["lane_window_bars"]),
            }
        out.sort(key=lambda x: (x[0], x[1], x[2]["lane"] if x[2]["lane"] is not None else -1))
        chart["notes"] = [n for _s, _i, n in out]
        chart["stats"]["chord_notes"] = len(chart["notes"]) - len(positions)

    def _hold_min(self, tm: TempoMap, sample: int) -> Fraction:
        h = self.params["hold_min_beats"]
        bpm = tm.bpm_at_sample(sample, self._sr)
        return Fraction(h["fast"] if bpm > h["bpm"] else h["slow"])

    @staticmethod
    def _drum_notes(note: dict, evs: list[dict], limit: int, prio) -> list[tuple]:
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
        keep = order[:limit]
        notes = []
        for ln in keep:
            first = sorted(by_lane[ln], key=lambda e: e["id"])[0]
            n = {"event": first["id"], "type": "tap", "lane": ln}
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

    def _pitched_notes(
        self, note, chord, lane_of, beat, beat_next, min_len: Fraction, gap: Fraction
    ) -> list[tuple]:
        hp = self._inner().params
        plays = [e for e in chord if "_merged" not in e]
        merged = [e["_merged"]["id"] for e in chord if "_merged" in e]
        notes: dict[int, list] = {}
        for e in plays:
            lane = lane_of.get(e["id"], 0)
            if lane in notes:  # same lane: one note
                merged.append(e["id"])
                continue
            n = {"event": e["id"], "type": "tap", "lane": lane}
            if hp["holds"] and "end_beat" in e and e["class"] in HOLD_CLASSES:
                end = beat_to_fraction(e["end_beat"])
                if end - beat > min_len and (beat_next is None or end + gap <= beat_next):
                    n["type"] = "hold"
                    n["end_beat"] = fraction_to_beat(end)
            notes[lane] = [e, n]
        if not notes:
            return []
        first = min(notes.values(), key=lambda x: x[0]["id"] != note["event"])
        if merged:
            first[1]["merged_events"] = sorted(set(merged))
        return [(e["sample"], e["id"], n) for e, n in notes.values()]
