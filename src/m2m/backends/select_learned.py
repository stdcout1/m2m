"""L2 ranking on the split_wide_pool analysis, with its part charts unchanged.

The default's selector since 2026-12-23. Its weights ship in the package (WEIGHTS_DIR); another
fit's go under the shared directory, `weights/learned_select/<sha256>/`. A tempo the user gives
or an oracle stage leaves out the activations the model reads, so `m2m.pipeline.with_overrides`
puts `split_wide_pool`'s selector back for those runs."""

from __future__ import annotations

import re
from dataclasses import replace
from pathlib import Path

from m2m import keys, learned_features, learned_rank
from m2m.backends.select_heuristic import HeuristicSelector
from m2m.backends.select_split import SplitSelector
from m2m.jsonio import sha256_bytes, sha256_file, sha256_json
from m2m.paths import PACKAGE_DIR, shared_dir
from m2m.pipeline import load_profile
from m2m.stages import BackendInfo, SelectorBackend, StageInputs, register


WEIGHTS_DIR = PACKAGE_DIR / "weights" / "learned_select"


class _FixedOnsets(HeuristicSelector):
    """Use the usual layer, representative-event and hold planner on L2's fixed slots."""

    def __init__(self, params: dict, name: str, chosen: dict[str, set[int]], duration: float):
        self.chosen = chosen
        tiers = [
            {"tier": t["tier"], "level": t["level"], "nps": len(chosen[t["tier"]]) / duration}
            for t in params["tiers"]
        ]
        # No part_fill or easy replacements: neither may add or displace a ranked onset.
        super().__init__(
            {
                **params,
                "tiers": tiers,
                "min_timing_confidence": 0,
                "min_confidence": 0,
                "unsure_residual": {},
                "hold_mode": "fit",
                "hold_replace_tiers": [],
            },
            name,
        )

    def _sections(self, raw, tm, num_samples):
        # Silence labels are evidence for L2, not a second veto on the model's choices.
        return [{**s, "silent": False} for s in super()._sections(raw, tm, num_samples)]

    def _choose(self, tier, pool, phrases, span_s, tm, sr):
        samples = self.chosen[tier["tier"]]
        return [s for s in pool if s.sample in samples], {"target_notes": len(samples)}

    def _holdable(self, e):
        # As in split_v1, parts contribute taps; only a kick can carry its 808.
        return e["class"] == "kick" and super()._holdable(e)


@register
class LearnedSelector(SelectorBackend):
    key = "learned_select"
    info = BackendInfo(
        name="L2 whole-song selector",
        version="1.2.0",
        role="note selection: grid-slot trees and audio evidence MLP",
        license="unverified",
        license_class="unverified",
        notes="Weights fitted on human charts (BMS, StepMania, osu!mania); no songs or charts in them.",
    )
    defaults = {"weights_sha256": None}

    def __init__(self, params=None, instance_name=None):
        super().__init__(params, instance_name)
        self.info = replace(self.info, weights_sha256=self.params["weights_sha256"])
        # Chords multiply keys but not onsets. Run the exact baseline up to key assignment
        # for the four budgets, and only assign keys once, to the final whole-song charts.
        base = load_profile("split_wide_pool").select.params
        self.keys = base["keys"]
        self.base = SplitSelector({**base, "keys": None})

    def inner_backends(self):
        return [self.base, *self.base.inner_backends()]

    def code_files(self):
        return sorted(
            {
                *super().code_files(),
                *self.base.code_files(),
                Path(learned_features.__file__),
                Path(learned_rank.__file__),
            }
        )

    def _weights(self) -> tuple[bytes, bytes]:
        sha = self.info.weights_sha256
        if not re.fullmatch("[0-9a-f]{64}", sha or ""):
            raise ValueError("learned_select requires a profile with weights_sha256")
        root = WEIGHTS_DIR / sha
        if not root.is_dir():
            root = shared_dir() / "weights" / "learned_select" / sha
        try:
            trees = (root / "gbdt.txt").read_bytes()
            detector = (root / "detect.npz").read_bytes()
        except FileNotFoundError as exc:
            raise FileNotFoundError(
                f"learned_select: missing weights: {exc.filename}"
            ) from exc
        if sha256_bytes(trees + detector) != sha:
            raise ValueError(f"learned_select: weights SHA-256 mismatch in {root}")
        return trees, detector

    @staticmethod
    def _activations(inp: StageInputs) -> tuple[Path, Path]:
        def required(model: str, name: str) -> Path:
            folder = inp.analysis_dirs.get(model)
            if not folder or not (folder / name).is_file():
                raise FileNotFoundError(
                    f"learned_select requires {model}/{name} from this run; "
                    "use the default analysis without tempo or event overrides"
                )
            return folder / name

        return required("events.adtof_mix", "activations.npy"), required(
            "tempo.beat_this", "beat_this_activations.npz"
        )

    def cache_inputs(self, inp: StageInputs) -> dict:
        self._weights()  # the pinned digest is already in params; verify on hits as well
        adtof, beat_this = self._activations(inp)
        return {
            "baseline": sha256_json([self.base.params, self.keys]),
            "stems": {k: sha256_file(v) for k, v in inp.stems.items()},
            "adtof": sha256_file(adtof),
            "beat_this": sha256_file(beat_this),
        }

    def select(self, inp: StageInputs, out_dir: Path) -> list[dict]:
        trees, detector = self._weights()
        adtof, beat_this = self._activations(inp)
        baseline = self.base.select(inp, out_dir / "baseline")
        parts = [c for c in baseline if c.get("instrument")]
        counts = {c["tier"]: len(c["notes"]) for c in baseline if not c.get("instrument")}
        sr, duration = inp.audio.sample_rate, inp.audio.duration_s
        grid = learned_features.event_grid(inp)
        chosen = {tier: set() for tier in counts}
        if len(grid.samples) and sum(counts.values()):
            x, bps = learned_features.tree_features(inp, grid)
            tree_p = learned_rank.tree_scores(trees, x, bps, duration, counts["expert"])
            x, bps, event = learned_features.detector_features(inp, grid, adtof, beat_this)
            detector_p = learned_rank.detector_scores(detector, x, bps, event)
            chosen = learned_rank.choose(
                grid.samples, sr, duration, sum(counts.values()), tree_p, detector_p
            )

        # As for split_v1's off-grid part events, admit copies to the planner. The original
        # lattice, event IDs and exact grid positions are untouched.
        pool = [
            dict(e, on_grid=True)
            for e, i in zip(grid.events, grid.slot, strict=True)
            if grid.samples[i] in chosen["expert"]
        ]
        planner = _FixedOnsets(self.base._mix().params, self.dir_name, chosen, duration)
        whole = planner.select(replace(inp, events=pool, split_events=None), out_dir / "mix")
        events = [*(inp.events or []), *(inp.split_events or [])]
        charts = [
            keys.assign(c, events, inp.tempo_map, sr, self.keys, whole + parts) for c in whole
        ]
        # I9 requires measured-event order even for grid-judged notes. Off-grid events
        # can trade places when keys.assign walks their grid positions.
        measured = {e["id"]: e["sample"] for e in events}
        for chart in charts:
            chart["notes"].sort(key=lambda note: measured[note["event"]])
        return charts + parts
