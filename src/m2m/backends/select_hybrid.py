"""`hybrid_teacher`: heuristic_v1 with an end-to-end generator's note choices as a prior.

The brief's stretch variant: the generator decides *which* moments deserve notes, the lattice
keeps deciding *when* (CLAUDE.md, invariant 2). Mapperatorinator is run on the same canonical
audio (the cached run of m2m.backends.e2e_mapperatorinator, same settings), its hit-object
times are corrected by the calibrated bias of events.mapperatorinator, and every lattice slot
within `teacher_tol_ms` of a generated note gains

    teacher_bonus * (number of generated difficulties with a note there) / (number of difficulties)

on its base score. Everything else is heuristic_v1: layers, intensity pacing, subset tiers,
repeats, holds. Slots the generator ignores can still be chosen; generated notes with no
lattice event nearby are not added.
"""

from __future__ import annotations

import inspect
from pathlib import Path

import numpy as np

from m2m import osu
from m2m.backends import e2e_mapperatorinator as e2e
from m2m.backends.select_heuristic import HeuristicSelector, Slot
from m2m.stages import BackendInfo, StageInputs, load_bias, register


@register
class HybridTeacherSelector(HeuristicSelector):
    key = "hybrid_teacher"
    info = BackendInfo(
        name="heuristic selector v1 with an end-to-end teacher",
        version="1.0.0",
        role="note selection: heuristic_v1 plus Mapperatorinator v32 note choices as a prior",
        license="MIT",
        license_class="permissive",
        environment="shared/envs/mapperatorinator",
        weights_sha256=e2e.WEIGHTS_SHA256,
        notes="teacher: Mapperatorinator v32 (code d31a634 MIT, weights 74f2258 MIT)",
    )
    defaults = {
        **HeuristicSelector.defaults,
        "teacher": {k: v for k, v in e2e.DEFAULTS.items() if k != "time_basis"},
        "teacher_bias_model": "events.mapperatorinator",
        "teacher_bonus": 0.3,
        "teacher_tol_ms": 30.0,
    }

    def code_files(self) -> list[Path]:
        extra = {
            Path(inspect.getfile(HeuristicSelector)),
            Path(inspect.getfile(e2e)),
            Path(osu.__file__),
        }
        return sorted(set(super().code_files()) | extra)

    def _adjust(self, inp: StageInputs, slots: list[Slot]) -> None:
        p = self.params
        teacher = {**e2e.DEFAULTS, **p["teacher"]}
        files, rec = e2e.generate(inp, teacher)
        sr = inp.audio.sample_rate
        bias = load_bias(p["teacher_bias_model"], e2e.INFO["version"])
        shift = bias.samples(sr) if bias.status == "measured" else 0
        tol = p["teacher_tol_ms"] * sr / 1000.0
        n_tiers = len(files)
        times = {
            tier: np.array([s - shift for s, _d, _h in osu.objects(osu.read(path), sr)], float)
            for tier, path in sorted(files.items())
        }
        votes = np.zeros(len(slots))
        at = np.array([s.sample for s in slots], dtype=float)
        for t in times.values():
            if len(t) == 0:
                continue
            idx = np.clip(np.searchsorted(t, at), 1, len(t)) - 1
            near = np.minimum(np.abs(t[idx] - at), np.abs(t[np.minimum(idx + 1, len(t) - 1)] - at))
            votes += near <= tol
        for s, v in zip(slots, votes, strict=True):
            bonus = p["teacher_bonus"] * v / max(1, n_tiers)
            s.base += bonus
            s.score = s.base
        self._teacher = {
            "generation": rec["key"],
            "bias_status": bias.status,
            "bias_samples": shift,
            "slots_with_votes": int((votes > 0).sum()),
            "slots": len(slots),
            "generated_notes": {k: len(v) for k, v in times.items()},
        }

    def _diagnostics(self, *args) -> dict:
        out = super()._diagnostics(*args)
        out["teacher"] = getattr(self, "_teacher", None)
        return out
