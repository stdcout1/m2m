"""Trivial selector: density-targeted, strict subsets from the hardest tier down.

Phase 0 floor for track C (whose `heuristic_v1` adds layers, phrases and repeats):
1. eligible events: on_grid, timing_confidence and confidence above thresholds;
2. one slot per grid position; the best-scoring event represents it, the others are listed
   in merged_events; score = strength * confidence * metric weight;
3. the hardest tier takes the top slots under its density target and finest subdivision;
   each easier tier takes the top slots of the tier above under its own limits, so easier
   tiers are strict subsets of harder ones.
Lanes stay null. Placeholder tiers and densities are track C's table.
"""

from __future__ import annotations

from collections import defaultdict
from fractions import Fraction
from pathlib import Path

from m2m.stages import BackendInfo, SelectorBackend, StageInputs, register
from m2m.timebase import BarGrid, beat_to_fraction

DEFAULT_TIERS = [
    {"tier": "easy", "level": 2, "nps": 1.5, "max_divisor": 2},
    {"tier": "normal", "level": 4, "nps": 3.0, "max_divisor": 2},
    {"tier": "hard", "level": 7, "nps": 5.0, "max_divisor": 4},
    {"tier": "expert", "level": 9, "nps": 7.5, "max_divisor": None},
]


def metric_weight(beat: Fraction, bars: BarGrid) -> float:
    if bars.is_bar_line(beat):
        return 1.0
    d = Fraction(beat).denominator
    return {1: 0.8, 2: 0.6, 4: 0.45}.get(d, 0.35)


@register
class DensitySelector(SelectorBackend):
    key = "density"
    info = BackendInfo(
        name="density selector",
        version="0.1.0",
        role="note selection",
        license="MIT",
        license_class="permissive",
    )
    defaults = {
        "tiers": DEFAULT_TIERS,
        "min_timing_confidence": 0.1,
        "min_confidence": 0.0,
        "support_threshold": 0.5,
        "time_basis": "grid",
    }

    def select(self, inp: StageInputs, out_dir: Path) -> list[dict]:
        p = self.params
        events = inp.events or []
        sr = inp.audio.sample_rate
        bars = BarGrid(inp.tempo_map["time_signatures"])
        eligible = [
            e
            for e in events
            if e["on_grid"]
            and e["timing_confidence"] >= p["min_timing_confidence"]
            and e["confidence"] >= p["min_confidence"]
        ]
        if not eligible:
            return [self._chart(t, [], 0.0) for t in p["tiers"]]

        slots: dict[Fraction, list[dict]] = defaultdict(list)
        for e in eligible:
            slots[beat_to_fraction(e["beat"])].append(e)
        scored = []
        for beat, evs in slots.items():
            w = metric_weight(beat, bars)
            ranked = sorted(evs, key=lambda e: (-e["strength"] * e["confidence"], e["id"]))
            best = ranked[0]
            score = best["strength"] * best["confidence"] * w
            scored.append((score, beat, best, [e["id"] for e in ranked[1:]]))
        span_s = max(
            (max(e["sample"] for e in eligible) - min(e["sample"] for e in eligible)) / sr, 1.0
        )

        tiers = sorted(p["tiers"], key=lambda t: -t["level"])  # hardest first
        pool = sorted(scored, key=lambda s: (-s[0], s[1]))
        charts = {}
        for t in tiers:
            limit = t.get("max_divisor")
            allowed = [s for s in pool if limit is None or s[1].denominator <= limit]
            pool = allowed[: max(0, round(t["nps"] * span_s))]
            charts[t["tier"]] = self._chart(t, pool, span_s)
        return [charts[t["tier"]] for t in p["tiers"]]

    def _chart(self, tier: dict, chosen: list, span_s: float) -> dict:
        chosen = sorted(chosen, key=lambda s: (s[2]["sample"], s[2]["id"]))
        notes = []
        for _score, _beat, best, merged in chosen:
            note = {"event": best["id"], "type": "tap", "lane": None}
            if merged:
                note["merged_events"] = merged
            notes.append(note)
        return {
            "id": tier["tier"],
            "tier": tier["tier"],
            "level": tier["level"],
            "time_basis": self.params["time_basis"],
            "selector": self.model_id,
            "notes": notes,
            "stats": {
                "notes": len(notes),
                "target_nps": tier["nps"],
                "nps": len(notes) / span_s if span_s else 0.0,
                "span_s": span_s,
                "max_divisor": tier.get("max_divisor"),
                "support_threshold": self.params["support_threshold"],
            },
        }
