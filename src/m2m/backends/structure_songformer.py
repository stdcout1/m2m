"""`songformer_snap`: SongFormer's sections, snapped to bar lines (track R challenger).

SongFormer (ASLP-lab, 2025) predicts functional sections (intro, verse, chorus, bridge,
inst, outro, silence, pre-chorus) from MuQ and MusicFM self-supervised features. It runs in
its own environment, shared/envs/songformer, through m2m/songformer_worker.py; this module
is the core-side adapter.

- Boundaries: each SongFormer segment start is snapped to the nearest bar line of the
  tempo map (m2m.structure.snap_to_bars); the model's time is kept as raw_start_sample.
- Labels: SongFormer's, for the segment overlapping each bar section most. Its pop labels
  scored 0.148 accuracy zero-shot on EDM in one study (EDMFormer, 2026): a prior, not truth.
- Repeat clusters: `clusters: label` (default) gives sections with the same repeatable
  label (verse, chorus, pre-chorus, bridge, inst) one cluster; `clusters: selfsim` groups
  the snapped sections by bar-aligned self-similarity, exactly as bars_selfsim does.
- Intensity: from the bar features of bars_selfsim (SongFormer has none).

Licences: SongFormer code and head weights CC BY 4.0 (model card badge); MuQ weights
CC BY-NC 4.0 (OpenMuQ/MuQ-large-msd-iter model card and the MuQ README); MusicFM's MSD
checkpoint licence is not stated (unverified). The bundle is non-commercial.
Weights: Hugging Face ASLP-lab/SongFormer at revision a75880ed1b73 (model.safetensors,
2.76 GB, MuQ + MusicFM + head), fetched into shared/models/songformer/a75880e.

measures_time is false: the model's boundaries only choose a bar line, so its frame-centre
and resampling delays (milliseconds) never reach a chart time.
"""

from __future__ import annotations

import contextlib
import fcntl
import inspect
import os
import subprocess
from pathlib import Path

import numpy as np

from m2m import structure as st
from m2m.backends import structure_selfsim as ss
from m2m.jsonio import read_json, write_json
from m2m.paths import PACKAGE_DIR, shared_dir
from m2m.stages import BackendInfo, StageInputs, StructureBackend, register

WORKER = PACKAGE_DIR / "songformer_worker.py"
REVISION = "a75880e"
REPEATABLE = ("verse", "chorus", "pre-chorus", "bridge", "inst")


def model_dir() -> Path:
    return Path(os.environ.get("M2M_SONGFORMER_DIR", shared_dir() / "models/songformer" / REVISION))


def env_python() -> Path:
    return Path(
        os.environ.get("M2M_SONGFORMER_PYTHON", shared_dir() / "envs/songformer/bin/python")
    )


def memo_path(pcm_sha256: str) -> Path:
    """Raw SongFormer output for one canonical PCM, model revision and worker version.

    The model is deterministic on CPU (checked: docs/tracks/R.md), so variants that differ
    only in what the core does with its segments share one inference."""
    from m2m.jsonio import sha256_file

    worker = sha256_file(WORKER)[:12]
    name = f"{pcm_sha256[:24]}_{REVISION}_{worker}.json"
    return shared_dir() / "cache" / "track_r" / "songformer" / name


def run_worker(audio_path: Path, out_path: Path, threads: int, heavy_lock: bool) -> dict:
    py, md = env_python(), model_dir()
    if not py.exists():
        raise FileNotFoundError(
            f"{py} not found; see docs/tracks/R.md, 'SongFormer environment', to create it"
        )
    if not (md / "model.safetensors").exists():
        raise FileNotFoundError(f"SongFormer weights not found in {md}")
    cmd = [
        str(py),
        "-I",
        str(WORKER),
        "--audio",
        str(audio_path),
        "--model-dir",
        str(md),
        "--out",
        str(out_path),
        "--threads",
        str(threads),
    ]
    env = {**os.environ, "OMP_NUM_THREADS": str(threads), "HF_HUB_OFFLINE": "1"}
    with contextlib.ExitStack() as stack:
        if heavy_lock:  # the shared heavy-inference lock (tracks/_COMMON.md, rule 10)
            lock = shared_dir() / "cache" / "heavy.lock"
            lock.parent.mkdir(parents=True, exist_ok=True)
            fh = stack.enter_context(open(lock, "a"))  # noqa: SIM115
            fcntl.flock(fh, fcntl.LOCK_EX)
        r = subprocess.run(cmd, capture_output=True, text=True, env=env)
    if r.returncode != 0:
        raise RuntimeError(f"songformer worker failed:\n{r.stderr[-3000:]}")
    return read_json(out_path)


@register
class SongFormerSnap(StructureBackend):
    key = "songformer_snap"
    info = BackendInfo(
        name="SongFormer + bar snap",
        version="0.1.0",
        role="sections and labels (SongFormer), snapped to bar lines",
        license="CC-BY-4.0 (SongFormer code, head); CC-BY-NC-4.0 (MuQ weights); "
        "MusicFM MSD weights unverified",
        license_class="non_commercial",
        environment="songformer",
        measures_time=False,
        weights_sha256="8dcabf4ea19973edd51b9e5794004775fa7e8de3ecfa07eb1dbce00f516ce7f7",
        notes="Weights: huggingface.co/ASLP-lab/SongFormer@a75880ed1b73, model.safetensors.",
    )
    defaults = {
        "clusters": "label",  # label | selfsim
        "threads": 6,
        "heavy_lock": True,
        "memo": True,  # reuse raw output for the same PCM (shared/cache/track_r/songformer)
        **{k: v for k, v in ss.BarsSelfSim.defaults.items() if k.startswith("cluster")},
        "use_stems": True,
        "use_events": True,
        "phrase_scale": 1,  # novelty only feeds confidence here: keep it per bar
        "novelty_weights": [1.0, 1.0, 0.5],
        "break_bonus": 0.5,
        "sim_weights": None,
    }

    def code_files(self) -> list[Path]:
        return sorted(
            {*super().code_files(), Path(inspect.getfile(st)), Path(inspect.getfile(ss)), WORKER}
        )

    def segment(self, inp: StageInputs, out_dir: Path) -> list[dict]:
        from m2m.audio import pcm_sha256

        p = self.params
        memo = memo_path(pcm_sha256(inp.audio.pcm))
        if p["memo"] and memo.exists():
            raw = read_json(memo)
            write_json(out_dir / "songformer.json", raw)
        else:
            raw = run_worker(
                inp.audio.path, out_dir / "songformer.json", int(p["threads"]), p["heavy_lock"]
            )
            if p["memo"]:
                write_json(memo, raw)
        a = ss.analyse(inp, p)
        bars = a["bars"]
        if bars.n < 1:
            return []
        sr = inp.audio.sample_rate
        segs = raw["segments"]
        starts = [int(round(s["start"] * sr)) for s in segs]
        cuts = st.snap_to_bars(bars, starts[1:], st.tail_line(bars, inp.audio.num_samples))
        raw_at = {}
        for s in starts[1:]:
            k = int(np.argmin(np.abs(bars.bounds - s)))
            if k in cuts and k not in raw_at:
                raw_at[k] = s
        # Label per bar section: the SongFormer segment with the largest overlap.
        labels = []
        for i in range(len(cuts) - 1):
            a0, a1 = int(bars.bounds[cuts[i]]), int(bars.bounds[cuts[i + 1]])
            best, lab = -1.0, "inst"
            for s in segs:
                ov = min(a1, s["end"] * sr) - max(a0, s["start"] * sr)
                if ov > best:
                    best, lab = ov, s["label"]
            labels.append(lab)
        if p["clusters"] == "selfsim":
            # SongFormer's cuts stay as they are (no split_repeats), so labels align 1:1.
            sections = ss.finish(
                a, cuts, {**p, "split_repeats": False}, out_dir, raw_at, {"songformer": segs}
            )
            for sec, lab in zip(sections, labels, strict=True):
                sec["label"], sec["label_source"] = lab, "songformer"
            return sections
        # clusters from labels
        segs_b = [(cuts[i], cuts[i + 1]) for i in range(len(cuts) - 1)]
        inten = st.section_intensity(a["bar_int"], segs_b)
        names = {lab: k for k, lab in enumerate(sorted(set(labels)))}
        clusters = [names[lab] for lab in labels]
        repeat = [lab in REPEATABLE and labels.count(lab) >= 2 for lab in labels]
        # build_sections names clusters used twice or more; give unrepeatable labels their own
        clusters = [
            c if r else len(names) + i
            for i, (c, r) in enumerate(zip(clusters, repeat, strict=True))
        ]
        conf = [0.5] * len(labels)
        sections = st.build_sections(bars, cuts, clusters, inten, labels, conf, raw_at)
        for sec in sections:
            sec["label_source"] = "songformer"
        write_json(out_dir / "structure_detail.json", {"cuts": cuts, "songformer": segs})
        return sections
