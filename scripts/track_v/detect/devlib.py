"""Development harness for track V's vocal note timing (docs/tracks/V/detect.md).

Not a benchmark: no selector, no lattice, no calibrated bias. It loads the vocal signal and
the vocal truth of each item, runs Basic Pitch once per signal (cached, with onset context),
and scores any list of note times per item the way m2m.splitmetrics scores an expert chart
(onsets merged at 20 ms, one-to-one matching, `*_tight` on tight truth only). The formal
numbers come from scripts/split_bench.py.

Datasets:
- `rwc`: tier_b_rwc_p_split, the separated vocal stem from a work directory of a separating
  run (bs_roformer_sw); tight truth = the F0-timed notes (truth.rwc_f0).
- `proxy`: vocal_proxy, `vox` items (the voice alone) and `mix` items (voice plus backing),
  with the true vocal stem (`true`) or the mixture (`mix`) as the signal; every note is
  tight (exact by construction).
"""

from __future__ import annotations

import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from m2m import metrics
from m2m import splitmetrics as sm
from m2m.audio import read_pcm16
from m2m.backends import events_split_notes as esn
from m2m.jsonio import read_json, sha256_file, write_json
from m2m.paths import datasets_dir, shared_dir

CACHE = shared_dir() / "cache" / "track_v" / "detect"
RWC = datasets_dir() / "tier_b_rwc_p_split"
PROXY = datasets_dir() / "vocal_proxy"
WORK_RWC = CACHE / "work_rwc_p"
BP_PARAMS = {k: esn.BP_DEFAULTS[k] for k in esn.BP_DEFAULTS if k != "chord"}
TOLS = metrics.TOLERANCES_MS


@dataclass
class Item:
    id: str
    x: np.ndarray  # the vocal signal, float64 mono
    sr: int
    truth: list[sm.Onset]  # vocal truth onsets (splitmetrics.truth_onsets)
    events: list[dict]  # vocal truth events
    mix: np.ndarray | None = None
    notes: list = field(default_factory=list)  # Basic Pitch notes (esn.Note)
    meta: dict = field(default_factory=dict)


def _mono(path: Path) -> tuple[np.ndarray, int]:
    pcm, sr = read_pcm16(path)
    return pcm.astype(np.float64).mean(axis=1) / 32768.0, sr


def bp_notes(x: np.ndarray, sr: int, key: str) -> list:
    """Basic Pitch's notes on one signal (cached under CACHE/bp/<key>.json)."""
    f = CACHE / "bp" / f"{key}.json"
    if f.exists():
        result = read_json(f)
    else:
        f.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as tmp:
            result = esn.run_basic_pitch(
                {"vocals": x}, sr, BP_PARAMS, Path(tmp), esn.CONTEXT_FRAMES
            )
        write_json(f, result)
    return esn.parse_notes(result, sr).get("vocals", [])


def load_rwc(work: Path = WORK_RWC, cases: list[str] | None = None, with_bp=True) -> list[Item]:
    index = read_json(RWC / "index.json")
    out = []
    for it in index["items"]:
        if cases and it["case"] not in cases:
            continue
        song_id = sha256_file(RWC / it["file"])[:16]
        stem = work / song_id / "10_stems" / "bs_roformer_sw" / "vocals.flac"
        x, sr = _mono(stem)
        truth = read_json(RWC / it["truth"])
        evs = [e for e in truth["events"] if e["stem"] == "vocals"]
        item = Item(it["case"], x, sr, sm.truth_onsets(evs, "vocals", sr), evs)
        item.meta = {"song_id": song_id, "work": str(work / song_id)}
        if with_bp:
            item.notes = bp_notes(x, sr, f"rwc_{it['case']}_{song_id}")
        out.append(item)
    return out


def load_proxy(variant: str = "vox", signal: str = "true", with_bp=True) -> list[Item]:
    """vocal_proxy items of one variant; signal `true` (the vocal stem) or `mix`."""
    index = read_json(PROXY / "index.json")
    out = []
    for it in index["items"]:
        if it["variant"] != variant:
            continue
        d = PROXY / it["case"] / variant
        x, sr = _mono(d / "stems" / "vocals.flac" if signal == "true" else d / "mix.flac")
        mix, _ = _mono(d / "mix.flac")
        truth = read_json(d / "truth.chart.json")
        evs = [e for e in truth["events"] if e["stem"] == "vocals"]
        item = Item(it["id"], x, sr, sm.truth_onsets(evs, "vocals", sr), evs, mix)
        item.meta = {"phrasing": read_json(d / "case.json")["phrasing"]}
        if with_bp:
            item.notes = bp_notes(x, sr, f"proxy_{it['id'].replace('/', '_')}_{signal}")
        out.append(item)
    return out


# ------------------------------------------------------------------------------------ #
# Scoring: as splitmetrics.score_chart on one expert chart of these times
# ------------------------------------------------------------------------------------ #


def score_item(item: Item, times) -> dict:
    """splitmetrics.score_chart of an expert chart whose notes sit at `times` (onsets grouped
    at 20 ms from the first, as chart_onsets does)."""
    w = sm.MERGE_MS * item.sr / 1000.0
    groups: list[float] = []
    for t in sorted(float(t) for t in times):
        if not groups or t - groups[-1] > w:
            groups.append(t)
    c = sm.ChartOnsets("vocals", "expert", 1.0, [sm.Onset(sample=t) for t in groups])
    return sm.score_chart(c, item.truth, [], item.sr, None)


def pooled(rows: list[dict]) -> dict:
    return sm.pooled(rows)


def bootstrap(rows: list[dict], key: str, boot: int = 1000, seed: int = 0):
    """Percentile 95 % interval over songs of a pooled key."""
    rng = np.random.default_rng(seed)
    n = len(rows)
    vals = []
    for _ in range(boot):
        idx = rng.integers(0, n, size=n)
        v = sm.pooled([rows[i] for i in idx]).get(key)
        if v is not None:
            vals.append(v)
    if not vals:
        return (None, None)
    return (float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5)))


def paired(rows_a: list[dict], rows_b: list[dict], key: str, boot: int = 1000, seed: int = 0):
    """Paired bootstrap over songs of pooled(a)[key] - pooled(b)[key]: (diff, lo, hi)."""
    rng = np.random.default_rng(seed)
    n = len(rows_a)
    d0 = sm.pooled(rows_a)[key] - sm.pooled(rows_b)[key]
    vals = []
    for _ in range(boot):
        idx = rng.integers(0, n, size=n)
        a = sm.pooled([rows_a[i] for i in idx]).get(key)
        b = sm.pooled([rows_b[i] for i in idx]).get(key)
        if a is not None and b is not None:
            vals.append(a - b)
    return (float(d0), float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5)))


HEAD = (
    "f1_tight_5ms",
    "f1_tight_10ms",
    "f1_tight_20ms",
    "f1_tight_50ms",
    "timing_p95_ms_tight",
    "timing_bias_ms_tight",
    "timing_p50_ms_tight",
)


def line(name: str, rows: list[dict], keys=HEAD) -> str:
    p = sm.pooled(rows)
    vals = []
    for k in keys:
        v = p.get(k)
        vals.append("   -  " if v is None else (f"{v:6.3f}" if "f1" in k else f"{v:6.1f}"))
    return f"{name:28s} n={p['n_chart']:5d} " + " ".join(vals)


def header(keys=HEAD) -> str:
    short = [
        k.replace("f1_tight_", "F1t").replace("timing_", "").replace("_ms_tight", "t") for k in keys
    ]
    return f"{'method':28s} {'':7s} " + " ".join(f"{s:>6s}" for s in short)
