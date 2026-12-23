"""Frozen L1 feature columns, in model order. Only existing event slots get scored.

The detector also measures context at empty 32nd-note positions. Its global statistics
and density inputs use that extended grid; those positions never become candidates.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.fft import rfft
from scipy.ndimage import uniform_filter1d
from scipy.stats import rankdata

from m2m.stages import StageInputs
from m2m.timebase import TempoMap, beat_to_fraction

SOURCES = (
    "other",
    "piano",
    "guitar",
    "bass",
    "vocals",
    "kick",
    "snare",
    "hihat",
    "tom",
    "cymbal",
)


STEMS = ("mix", "drums", "bass", "other", "vocals", "piano", "guitar")


@dataclass
class Grid:
    events: list[dict]
    samples: np.ndarray  # distinct, sorted grid samples
    slot: np.ndarray  # event -> index in samples
    ticks: np.ndarray  # exact 48ths of a beat for the default lattice


def event_grid(inp: StageInputs) -> Grid:
    tm = TempoMap(inp.tempo_map["anchors"])
    events, samples, ticks = [], [], []
    for event in [*(inp.events or []), *(inp.split_events or [])]:
        beat = beat_to_fraction(event["beat"])
        sample = tm.grid_sample(beat)
        if 0 <= sample < inp.audio.num_samples:
            if 48 % beat.denominator:
                raise ValueError("learned_select requires the split_wide_pool subdivisions")
            events.append(event)
            samples.append(sample)
            ticks.append(int(beat * 48))
    samples, first, slot = np.unique(
        np.asarray(samples, dtype=int), return_index=True, return_inverse=True
    )
    return Grid(events, samples, slot, np.asarray(ticks, dtype=int)[first])


def tree_features(inp: StageInputs, grid: Grid) -> tuple[np.ndarray, float]:
    ev, samples, slot, tick = grid.events, grid.samples, grid.slot, grid.ticks
    sr, duration = inp.audio.sample_rate, inp.audio.duration_s
    times = samples / sr
    # Numeric model inputs, not the timing authority. Preserve training's floating-point
    # whole + remainder projection for window boundaries (negative pickup triplets
    # round differently if the entire tick is divided in one operation).
    b = tick // 48 + (tick % 48) / 48
    den = 48 // np.gcd(tick, 48)
    ts = inp.tempo_map["time_signatures"]
    starts = np.array([int(48 * beat_to_fraction(t["beat"])) for t in ts])
    meter_idx = np.maximum(starts.searchsorted(tick, side="right") - 1, 0)
    meter = np.array([t["numerator"] for t in ts])[meter_idx]
    phase = (tick - starts[meter_idx]) % (48 * meter)
    n = len(samples)
    bps = (
        (b[-1] - b[0]) / (times[-1] - times[0])
        if n > 1
        else float(TempoMap(inp.tempo_map["anchors"]).bpm_at_sample(int(samples[0]), sr) / 60)
    )
    x = {}

    def put(name, vals):
        x[name] = np.broadcast_to(vals, (n,))

    def pool(vals, which=slot):
        a = np.zeros(n)
        np.maximum.at(a, which, vals)
        return a

    strength = np.array([e["strength"] for e in ev])
    conf = np.array([e["confidence"] for e in ev])
    tc = np.array([e["timing_confidence"] for e in ev])
    residual = np.array([e["residual_samples"] for e in ev]) * (1000 / sr)
    source = np.array([e["class"] if e["stem"] == "drums" else e["stem"] for e in ev])
    length = np.array([e.get("duration_samples", 0) for e in ev]) / sr
    pitch = np.array([e.get("pitch_midi", 0) for e in ev])
    put("den", den)
    put("binary", den & (den - 1) == 0)
    put("phase", phase)
    put("subbeat", phase % 48)
    put("even", phase % 96 == 0)
    put("bps", bps)
    put("slots", n / duration)
    put("count", np.bincount(slot))
    put("grid", np.bincount(slot, weights=[e["on_grid"] for e in ev]))
    put("strength", pool(strength))
    put("conf", pool(conf))
    put("timeconf", pool(tc))
    put("dur", pool(length))
    put("pitch", pool(pitch))
    put("res", 40 - pool(40 - abs(residual)))
    put("signed", np.bincount(slot, weights=residual) / x["count"])
    put("sum", np.bincount(slot, weights=strength * conf))
    put("tight", np.bincount(slot, weights=abs(residual) < 6))
    put("good", pool(conf * strength))
    put("aligned", pool(conf * strength / (1 + abs(residual) * 0.1)))
    for key in SOURCES:
        sel = source == key
        put(key, pool(strength[sel], slot[sel]))
        put(key + "_c", pool(conf[sel], slot[sel]))
        put(key + "_r", pool(40 - abs(residual[sel]), slot[sel]))

    # Window ranks among active slots, and summaries over fixed beat ranges.
    def bounds(radius, vec=b):
        return vec.searchsorted(vec - radius), vec.searchsorted(vec + radius, "right")

    def wsum(a, lr):
        z = np.r_[0, np.cumsum(a)]
        return z[lr[1]] - z[lr[0]]

    lr = bounds(4.0)
    for key in (*SOURCES, "sum", "aligned", "strength", "conf"):
        v = x[key]
        active = v > 0
        rank = np.zeros(n)
        rank[active] = rankdata(v[active]) / max(1, active.sum())
        put(key + "_rank", rank)
        local = np.zeros(n)
        for i in np.flatnonzero(active):
            vals = v[lr[0][i] : lr[1][i]]
            local[i] = np.count_nonzero(vals >= v[i]) / np.count_nonzero(vals)
        put(key + "_local", local)
        put(key + "_rate", active.sum() / duration)
    put("head", times)
    put("tail", duration - times)
    for name, vals in [
        ("slots", np.ones(n)),
        ("sum", x["sum"]),
        ("acc", x["tight"]),
        ("q", den <= 1),
        ("e", den <= 2),
        ("s", den == 4),
        ("trip", den % 3 == 0),
        ("snare", x["snare"]),
        ("kick", x["kick"]),
    ]:
        put(name + "_global", vals.sum() / duration)
        for d in (1, 4, 16):
            put(f"{name}_window{d}", wsum(vals, bounds(d)))
    # Competing and supporting events, including other candidates in the 35ms exclusion zone.
    for sign in (-1, 1):
        for d in (1, 2):
            ix = np.clip(np.arange(n) + sign * d, 0, n - 1)
            put(f"gap{sign * d}", abs(times[ix] - times))
            for key in ("den", "sum", "aligned"):
                put(f"{key}_near{sign * d}", x[key][ix])

    def at(j, vals):
        i = np.minimum(tick.searchsorted(j), n - 1)
        return np.where(tick[i] == j, vals[i], 0.0)

    for key in ("aligned", "sum"):
        for d in (6, 12, 24, 48, 96, 192):
            left, right = (at(tick + sign * d, x[key]) for sign in (-1, 1))
            put(f"{key}_either{d}", np.maximum(left, right))
            put(f"{key}_both{d}", np.minimum(left, right))
        put(
            key + "_phase",
            np.bincount(phase, weights=x[key])[phase] / (1 + np.ptp(b) / meter),
        )
    put("phase_freq", np.bincount(phase)[phase] / (1 + np.ptp(b) / meter))
    for key in ("kick", "snare", "hihat", "bass", "other", "piano", "vocals", "guitar"):
        v = x[key]
        put(key + "_bar", at(tick + meter * 48, v) + at(tick - meter * 48, v))
        put(
            key + "_phase",
            np.bincount(phase, weights=v)[phase] / (1 + np.ptp(b) / meter),
        )
    sec = inp.sections or [{"start_beat": [0, 0, 1], "intensity": 1.0, "repeat_cluster": None}]
    st = np.array([int(48 * beat_to_fraction(a["start_beat"])) for a in sec])
    ix = np.maximum(st.searchsorted(tick, "right") - 1, 0)
    put("sec_pos", tick - st[ix])
    put("intensity", np.array([a.get("intensity", 1.0) for a in sec])[ix])
    rep = np.zeros(n)
    rep_n = np.zeros(n)
    for i, a in enumerate(sec):
        if a.get("repeat_cluster") is None:
            continue
        here = ix == i
        for j, c in enumerate(sec):
            if j == i or a["repeat_cluster"] != c.get("repeat_cluster"):
                continue
            rep[here] += at(tick[here] - st[i] + st[j], x["sum"])
            rep_n[here] += 1
    put("repeat", rep)
    put("repeat_n", rep_n)
    return np.stack(list(x.values()), axis=1).astype(np.float32), bps


def _attacks(path: Path, sr: int, x: np.ndarray) -> np.ndarray:
    audio, fs = sf.read(path, dtype="float32", always_2d=True)
    if fs != sr:
        raise ValueError("learned_select: non-canonical sample rate")
    y = audio[:, 0] + audio[:, -1]
    y = 0.25 * (y[0 : len(y) - 1 : 2] + y[1::2])
    hop = round(sr / 400)
    win = 1024
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(y, win // 2), win)[::hop]
    mag = np.abs(rfft(frames * np.hanning(win).astype(np.float32), axis=1))
    # Spectral novelty: compare frames 30 ms apart, centred on the putative attack.
    bands = np.array([0, 150, 350, 750, 1500, 3000, 6000])
    cuts = np.round(bands * (2 * win / sr)).astype(int)
    energy = np.sqrt(np.mean(mag**2, axis=1))
    ref = np.percentile(energy, 90).astype(np.float32) + 0.0001
    np.log1p(mag * (20 / ref), out=mag)
    flux = np.pad(mag[6:] - mag[:-6], ((3, 3), (0, 0)))
    neg = np.sum(np.maximum(-flux, 0), axis=1)
    np.maximum(flux, 0, out=flux)
    # Empty high bands at lower sample rates (training: 44.1 and 48 kHz).
    valid = cuts < flux.shape[1]
    spec = np.zeros((len(flux), len(cuts)), dtype=flux.dtype)
    spec[:, valid] = np.add.reduceat(flux, cuts[valid], axis=1)
    total = spec.sum(axis=1)
    # Combine short isolated impulses with sustained attacks (local background subtraction).
    floor = uniform_filter1d(total, 31)
    strength = np.maximum(0, total - floor)
    index = np.rint(x / (2 * hop)).astype(int).clip(0, len(strength) - 1)

    def at(a, left, right):
        idx = (index[:, None] + np.arange(left, right + 1)).clip(0, len(a) - 1)
        return a[idx]

    near = at(strength, -3, 3)
    peak = near.max(axis=1)
    off = near.argmax(axis=1) - 3
    base = np.maximum(0.01, np.percentile(strength, 95))
    pre = at(energy, -10, -4).mean(axis=1)
    post = at(energy, 4, 10).mean(axis=1)
    score = np.column_stack(
        [
            peak / base,
            peak,
            off * peak / base,
            at(strength, -11, -4).max(axis=1) / base,
            at(strength, 4, 11).max(axis=1) / base,
            at(total, -2, 2).mean(axis=1),
            at(neg, -2, 2).mean(axis=1),
            floor[index],
            post,
            post / ref,
            np.log((post + 0.01 * ref) / (pre + 0.01 * ref)),
            at(spec, -2, 2).mean(axis=1),
        ]
    )
    return score.astype(np.float32)


def _event_data(grid: Grid, idx: np.ndarray, n: int, sr: int):
    # confidence, strength, grid error, timing reliability, on grid
    d = np.array(
        [
            [
                e["confidence"],
                e["strength"],
                abs(e["residual_samples"]) * 1000 / sr,
                e["timing_confidence"],
                float(e["on_grid"]),
            ]
            for e in grid.events
        ]
    )
    conf, strength, resid, timing, on = d.T
    elig = (conf >= 0.5) & (on > 0)
    inst = np.array([STEMS.index(e["stem"]) for e in grid.events])
    precise = np.exp(-resid / 6)

    def agg(v, mode=np.maximum):
        a = np.zeros((n, *v.shape[1:]), np.float32)
        mode.at(a, idx, v)
        return a

    feats = [
        agg(np.column_stack((conf, strength, precise, timing, on, elig))),
        agg(np.column_stack((conf, strength, precise, on, elig)), np.add),
    ]
    for k in range(1, len(STEMS)):
        yes = inst == k
        feats.append(agg(np.column_stack((conf * yes, strength * yes, precise * yes))))
    return np.column_stack(feats), agg(elig).sum()


def detector_features(
    inp: StageInputs, grid: Grid, adtof: Path, beat_this: Path
) -> tuple[np.ndarray, float, np.ndarray]:
    tm = TempoMap(inp.tempo_map["anchors"])
    sr, dur = inp.audio.sample_rate, inp.audio.duration_s
    lo = int(tm.beat_exact(0) * 8) * 6 - 6
    hi = int(tm.beat_exact(inp.audio.num_samples) * 8) * 6 + 12
    ticks = np.union1d(grid.ticks, np.arange(lo, hi, 6))
    x = np.array([tm.grid_sample(Fraction(int(t), 48)) for t in ticks])
    valid = (x >= 0) & (x < inp.audio.num_samples)
    ticks, x = ticks[valid], x[valid]
    event = x.searchsorted(grid.samples)
    ec, eligible = _event_data(grid, event[grid.slot], len(x), sr)
    audio = [_attacks(inp.audio.path, sr, x)]
    for stem in STEMS[1:]:
        path = inp.stems.get(stem)
        audio.append(_attacks(path, sr, x) if path else np.zeros_like(audio[0]))
    a = np.stack(audio, 1)

    def activations(v, fps):
        idx = np.rint(x * fps / sr).astype(int)
        near = v[(idx[:, None] + np.arange(-2, 3)).clip(0, len(v) - 1)]
        return np.column_stack([near[:, 2], near.max(1), near[:, 0], near[:, -1]])

    ad = activations(np.load(adtof, allow_pickle=False), 100)
    with np.load(beat_this, allow_pickle=False) as data:
        beat = activations(
            np.column_stack([data["beat_logits"], data["downbeat_logits"]]), float(data["fps"])
        )
    den = 48 // np.gcd(ticks, 48)
    bps = (
        (ticks[-1] - ticks[0]) / 48 / dur if len(ticks) > 1 else float(tm.bpm_at_sample(0, sr) / 60)
    )
    metric = np.column_stack([ticks % d == 0 for d in (192, 96, 48, 24, 12, 6, 16)])
    global_stats = np.array(
        [
            bps,
            len(event) / dur,
            eligible / dur,
            *(ad[:, 5:10].mean(0)),
            *[(ad[den == d, 5:10].max(1).mean() if (den == d).any() else 0) for d in (1, 2, 4, 8)],
        ]
    )
    # Detector probabilities at the grid and within +/-20 ms. Log to expand low activations.
    blocks = [
        metric,
        np.log2(den),
        ec,
        np.log(0.005 + ad[:, :10]),
        ad[:, 5:10],
        beat[:, :4],
        np.broadcast_to(global_stats, (len(x), len(global_stats))),
    ]
    # relative peak / offset / flanks, loudness and growth, log spectral novelty by band
    basic = a[:, :, [0, 2, 3, 4, 10]]
    spec = np.log1p(a[:, :, [1, 5, 6, 7, 8, 9, 11, 12, 13, 14, 15, 16, 17]])
    # Keep detail for mixture, drums, bass and the 'other' stem, summarize other melodic stems.
    blocks += [
        basic.reshape(len(a), -1),
        spec[:, :4, :].reshape(len(a), -1),
        spec[:, 4:, :6].reshape(len(a), -1),
        spec[:, 3:, :].max(1),
    ]
    return np.column_stack(blocks).astype(np.float32), bps, event
