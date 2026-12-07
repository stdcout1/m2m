"""`bars_selfsim`: label-free, licence-free structure from bar-level self-similarity (track R).

The algorithm is in m2m.structure (its docstring lists the steps). This backend wires it to
the stage interface and writes a review file beside sections.json:

  structure_detail.json   per-bar features, novelty curves, the chosen bar lines, segment
                          similarities and the bar self-similarity matrix (rounded), for
                          `m2m structreview` and for selectors that want phrase-level detail.
"""

from __future__ import annotations

import inspect
from pathlib import Path

import numpy as np

from m2m import structure as st
from m2m.audio import read_pcm16
from m2m.jsonio import write_json
from m2m.stages import BackendInfo, StageInputs, StructureBackend, register


def load_stems(inp: StageInputs) -> dict[str, np.ndarray]:
    out = {}
    for name, path in sorted(inp.stems.items()):
        pcm, sr = read_pcm16(path)
        if sr == inp.audio.sample_rate and pcm.shape[0] == inp.audio.num_samples:
            out[name] = pcm.astype(np.float64).mean(axis=1) / 32768.0
    return out


def analyse(inp: StageInputs, params: dict) -> dict:
    """Bars, features, similarity, intensity and novelty: everything before segmentation."""
    if inp.tempo_map is None:
        raise ValueError("structure needs a tempo map")
    sr = inp.audio.sample_rate
    bars = st.bar_grid(inp.tempo_map, inp.audio.num_samples)
    stems = load_stems(inp) if params.get("use_stems", True) else {}
    events = inp.events if params.get("use_events", True) else None
    f = st.bar_features(bars, inp.audio.mono(), sr, events, stems)
    sims = st.similarity(f, params.get("sim_weights"))
    bar_int = st.bar_intensity(f)
    k = phrase_scale(bars, sr, params)
    nov = st.novelty(
        sims["all"],
        bar_int,
        f.silent,
        tuple(params["novelty_weights"]),
        params["break_bonus"],
        scale=k,
    )
    return {
        "bars": bars,
        "features": f,
        "sims": sims,
        "bar_int": bar_int,
        "novelty": nov,
        "scale": k,
    }


def phrase_scale(bars: st.Bars, sr: int, params: dict) -> int:
    """Bars per phrase unit: 2 when the median bar is shorter than short_bar_s, else 1.

    The novelty kernels, the length prior and min_bars were set for bars of about 2 s.
    On a map at a fast beat level (bladee.mp3 at 150 BPM: 1.6 s bars) the 4-bar loops
    inside a section then looked like sections. With 2 the kernels widen and the prior
    counts in bar pairs; boundaries stay on any bar line (an odd one pays the odd-length
    prior), so a phrase that starts on an odd bar is still found.
    """
    k = params.get("phrase_scale", "auto")
    if k != "auto":
        return int(k)
    if bars.n < 2:
        return 1
    bar_s = float(np.median(np.diff(bars.bounds))) / sr
    return 2 if bar_s < float(params.get("short_bar_s", 1.75)) else 1


def finish(
    a: dict,
    cuts: list[int],
    params: dict,
    out_dir: Path,
    raw_samples: dict[int, int] | None = None,
    extra: dict | None = None,
) -> list[dict]:
    """Clusters, intensity, labels and the sections array for given bar-line cuts."""
    bars, f, S, bar_int, nov = (
        a["bars"],
        a["features"],
        a["sims"]["all"],
        a["bar_int"],
        a["novelty"],
    )
    segs = [(cuts[i], cuts[i + 1]) for i in range(len(cuts) - 1)]
    clusters, P = st.cluster(S, segs, params["cluster_frac"], params["cluster_min"], f.silent)
    if params.get("split_repeats", True):
        thr = st.cluster_threshold(S, params["cluster_frac"], params["cluster_min"], f.silent)
        split = st.split_repeats(S, cuts, clusters, thr)
        if split != cuts:
            cuts = split
            segs = [(cuts[i], cuts[i + 1]) for i in range(len(cuts) - 1)]
            clusters, P = st.cluster(
                S, segs, params["cluster_frac"], params["cluster_min"], f.silent
            )
    inten = st.section_intensity(bar_int, segs)
    labels = st.label_sections(segs, clusters, inten, f, bar_int)
    med, p90 = st.song_scale(S, f.silent)
    conf = []
    for i, (a0, _) in enumerate(segs):
        b_conf = 1.0 if a0 == 0 else float(min(1.0, nov["all"][a0] / 2.0))
        same = [P[i, j] for j in range(len(segs)) if j != i and clusters[j] == clusters[i]]
        r_conf = float(np.clip((np.mean(same) - med) / (1.0 - med + 1e-9), 0, 1)) if same else 0.5
        conf.append(0.5 * b_conf + 0.5 * r_conf)
    sections = st.build_sections(bars, cuts, clusters, inten, labels, conf, raw_samples)
    detail = {
        "n_bars": bars.n,
        "phrase_scale": a.get("scale", 1),
        "bar_lines": [st.fraction_to_beat(b) for b in bars.lines],
        "bar_samples": bars.bounds.tolist(),
        "cuts": cuts,
        "clusters": clusters,
        "bar_intensity": np.round(bar_int, 4).tolist(),
        "loud_db": np.round(f.loud_db, 2).tolist(),
        "density": np.round(f.density, 3).tolist(),
        "stem_db": {k: np.round(v, 2).tolist() for k, v in f.stem_db.items()},
        "novelty": {k: np.round(v, 4).tolist() for k, v in nov.items()},
        "segment_similarity": np.round(P, 4).tolist(),
        "song_scale": [med, p90],
        "ssm": {k: np.round(v, 3).tolist() for k, v in a["sims"].items()},
        **(extra or {}),
    }
    write_json(out_dir / "structure_detail.json", detail)
    return sections


@register
class BarsSelfSim(StructureBackend):
    key = "bars_selfsim"
    info = BackendInfo(
        name="bar-level self-similarity (track R)",
        version="0.4.0",  # 0.4.0: phrase scale (bar pairs when bars are short)
        role="sections, repeats, intensity",
        license="MIT",
        license_class="permissive",
        notes="Label-free; labels are heuristics from position, repetition and intensity.",
    )
    defaults = {
        "boundary_cost": 1.0,
        "novelty_weights": [1.0, 1.0, 0.5],
        "break_bonus": 0.5,  # None: no fill/stop handling
        "sim_weights": None,
        "prior": None,  # overrides of m2m.structure.DEFAULT_PRIOR
        "min_bars": 2,
        "cluster_frac": 0.5,
        "cluster_min": 0.5,
        "split_repeats": True,
        "use_stems": True,
        "use_events": True,
        "phrase_scale": "auto",
        "short_bar_s": 1.75,
    }

    def code_files(self) -> list[Path]:
        return sorted({*super().code_files(), Path(inspect.getfile(st))})

    def segment(self, inp: StageInputs, out_dir: Path) -> list[dict]:
        p = self.params
        a = analyse(inp, p)
        if a["bars"].n < 1:
            return []
        cuts = st.segment(
            a["novelty"]["all"],
            p["boundary_cost"],
            p["prior"],
            forbidden=st.tail_line(a["bars"], inp.audio.num_samples),
            min_bars=int(p["min_bars"]),
            scale=a["scale"],
        )
        return finish(a, cuts, p, out_dir)
