"""Trivial structure backends: the Phase 0 bar novelty floor, oracle.

`bars_phase0` (the Phase 0 floor, kept for comparison; it was called `bars_selfsim` until
track R moved that name to m2m.backends.structure_selfsim):
1. bar-synchronous features: mean log band energies plus onset density per bar;
2. novelty from a checkerboard kernel on the bar self-similarity matrix, boundaries only on
   bar lines at multiples of `grid_bars` bars, sections at least `min_bars` long;
3. repeat clusters by cosine similarity of section feature means;
4. intensity from loudness and onset density, normalised within the song;
5. labels from position and intensity, marked label_source "heuristic".
"""

from __future__ import annotations

from fractions import Fraction
from pathlib import Path

import numpy as np

from m2m import dsp
from m2m.stages import BackendInfo, StageInputs, StructureBackend, register
from m2m.timebase import BarGrid, TempoMap, fraction_to_beat


def bar_lines_over_audio(tempo_map: dict, num_samples: int) -> list[Fraction]:
    """Bar lines from beat 0 up to the first bar line at or after the end of the audio."""
    tm = TempoMap(tempo_map["anchors"])
    bars = BarGrid(tempo_map["time_signatures"])
    end_beat = tm.beat_exact(num_samples)
    last = bars.bar_start(end_beat)
    if last < end_beat:
        last += bars.numerator_at(last)
    return bars.bar_lines(Fraction(0), max(last, Fraction(bars.numerator_at(0))))


@register
class BarsPhase0(StructureBackend):
    key = "bars_phase0"
    info = BackendInfo(
        name="bar-level novelty (Phase 0 floor)",
        version="0.1.0",
        role="sections, repeats, intensity",
        license="MIT",
        license_class="permissive",
    )
    defaults = {
        "grid_bars": 4,
        "min_bars": 4,
        "kernel_bars": 4,
        "repeat_similarity": 0.9,
        "n_fft": 4096,
        "hop_ms": 20.0,
    }

    def segment(self, inp: StageInputs, out_dir: Path) -> list[dict]:
        p = self.params
        if inp.tempo_map is None:
            raise ValueError("structure needs a tempo map")
        sr, n = inp.audio.sample_rate, inp.audio.num_samples
        tm = TempoMap(inp.tempo_map["anchors"])
        lines = bar_lines_over_audio(inp.tempo_map, n)
        if len(lines) < 2:
            return []
        bounds = [min(max(tm.grid_sample(b), 0), n) for b in lines]
        n_bars = len(lines) - 1

        hop = max(1, round(sr * p["hop_ms"] / 1000))
        bands = dsp.band_energy_frames(inp.audio.mono(), p["n_fft"], hop, sr)
        frame_samples = np.arange(len(bands)) * hop
        event_samples = np.array([e["sample"] for e in (inp.events or [])], dtype=np.int64)
        feats, loud, density = [], [], []
        for j in range(n_bars):
            sel = (frame_samples >= bounds[j]) & (frame_samples < bounds[j + 1])
            f = bands[sel].mean(axis=0) if sel.any() else np.full(bands.shape[1], -10.0)
            dur = max(bounds[j + 1] - bounds[j], 1) / sr
            cnt = int(((event_samples >= bounds[j]) & (event_samples < bounds[j + 1])).sum())
            feats.append(np.append(f, cnt / dur))
            loud.append(float(np.max(f)))
            density.append(cnt / dur)
        X = np.array(feats)
        X = (X - X.mean(axis=0)) / (X.std(axis=0) + 1e-9)

        # Novelty at bar lines on the grid.
        norms = np.linalg.norm(X, axis=1) + 1e-9
        S = (X @ X.T) / np.outer(norms, norms)
        k = int(p["kernel_bars"])
        novelty = np.zeros(n_bars + 1)
        for j in range(1, n_bars):
            a, b = max(0, j - k), min(n_bars, j + k)
            past, future = S[a:j, a:j], S[j:b, j:b]
            cross = S[a:j, j:b]
            novelty[j] = past.mean() + future.mean() - 2 * cross.mean()
        grid, min_bars = int(p["grid_bars"]), int(p["min_bars"])
        cand = [j for j in range(grid, n_bars, grid)]
        thresh = novelty[cand].mean() + 0.5 * novelty[cand].std() if cand else 0
        cuts = [0]
        for j in sorted(cand, key=lambda j: (-novelty[j], j)):
            if novelty[j] < thresh:
                break
            if all(abs(j - c) >= min_bars for c in cuts) and n_bars - j >= min_bars:
                cuts.append(j)
        cuts = sorted(cuts) + [n_bars]

        segs = [(cuts[i], cuts[i + 1]) for i in range(len(cuts) - 1)]
        means = [X[a:b].mean(axis=0) for a, b in segs]
        clusters: list[int] = []
        reps: list[np.ndarray] = []
        for m in means:
            sims = [float(m @ r / (np.linalg.norm(m) * np.linalg.norm(r) + 1e-9)) for r in reps]
            if sims and max(sims) >= p["repeat_similarity"]:
                clusters.append(int(np.argmax(sims)))
            else:
                reps.append(m)
                clusters.append(len(reps) - 1)
        counts = np.bincount(clusters)

        def norm01(v):
            v = np.asarray(v, dtype=float)
            return (
                (v - v.min()) / (v.max() - v.min()) if v.max() > v.min() else np.full_like(v, 0.5)
            )

        seg_loud = norm01([np.mean(loud[a:b]) for a, b in segs])
        seg_dens = norm01([np.mean(density[a:b]) for a, b in segs])
        intensity = 0.5 * seg_loud + 0.5 * seg_dens
        cluster_intensity = {
            c: float(np.mean([intensity[i] for i in range(len(segs)) if clusters[i] == c]))
            for c in set(clusters)
        }
        repeated = [c for c in cluster_intensity if counts[c] > 1]
        chorus = max(repeated, key=lambda c: (cluster_intensity[c], -c)) if repeated else None

        sections = []
        for i, ((a, b), c) in enumerate(zip(segs, clusters, strict=True)):
            if i == 0 and len(segs) > 2 and intensity[i] < 0.5:
                label = "intro"
            elif i == len(segs) - 1 and len(segs) > 2 and intensity[i] < 0.5:
                label = "outro"
            elif c == chorus:
                label = "chorus"
            else:
                label = "verse"
            sections.append(
                {
                    "id": f"s{i}",
                    "start_beat": fraction_to_beat(lines[a]),
                    "end_beat": fraction_to_beat(lines[b]),
                    "label": label,
                    "label_source": "heuristic",
                    "repeat_cluster": chr(ord("A") + c) if counts[c] > 1 else None,
                    "intensity": float(intensity[i]),
                    "confidence": 0.5,
                    "raw_start_sample": bounds[a],
                }
            )
        return sections


@register
class OracleStructure(StructureBackend):
    key = "oracle"
    uses_truth = True
    info = BackendInfo(
        name="ground truth sections",
        version="0.1.0",
        role="sections (oracle)",
        license="MIT",
        license_class="permissive",
    )

    def segment(self, inp: StageInputs, out_dir: Path) -> list[dict]:
        if inp.truth is None:
            raise ValueError("structure.oracle needs ground truth (--truth)")
        return inp.truth["sections"]
