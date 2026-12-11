"""The scorecard's corruptions (docs/tracks/H/scorecard.md, "Noise"): each takes a chart's Notes
and returns a damaged copy. A score is reported only after its test shows it moves the right
way under the corruption it names (`metric(..., corruption=...)`).

These damage charts for tests; they are never applied to a chart we ship. Times move here only
to build a wrong chart on purpose.
"""

from __future__ import annotations

import copy

import numpy as np

from m2m.scorecard.core import Notes

PER_NOTE = ("beat", "end_beat", "part", "sound", "attrs")


def _reindex(n: Notes, out: Notes, idx: np.ndarray) -> None:
    """Per-note lists follow `idx`; a list whose length no longer matches the notes (a
    corruption that added notes without it) is dropped."""
    for f in PER_NOTE:
        v = getattr(n, f)
        ok = v is not None and len(v) == len(n.start)
        setattr(out, f, [v[i] for i in idx] if ok else None)


def _take(n: Notes, idx: np.ndarray) -> Notes:
    idx = np.asarray(idx, dtype=np.int64)
    out = copy.copy(n)
    out.start, out.end, out.lane = n.start[idx], n.end[idx], n.lane[idx]
    _reindex(n, out, idx)
    return _sorted(out)


def _sorted(n: Notes) -> Notes:
    order = np.lexsort((n.lane, n.start))
    out = copy.copy(n)
    out.start, out.end, out.lane = n.start[order], n.end[order], n.lane[order]
    _reindex(n, out, order)
    return out


def shift(n: Notes, ms: float) -> Notes:
    """Every note (and hold end) later by `ms`."""
    d = int(round(ms * n.sample_rate / 1000))
    out = copy.copy(n)
    out.start = n.start + d
    out.end = np.where(n.end >= 0, n.end + d, -1)
    return out


def drop(n: Notes, share: float, seed: int = 0) -> Notes:
    """Remove a random `share` of the notes."""
    rng = np.random.default_rng(seed)
    keep = np.sort(rng.permutation(len(n))[: int(round(len(n) * (1 - share)))])
    return _take(n, keep)


def double(n: Notes, gap_ms: float | None = None) -> Notes:
    """A second note after each note: half way to the next later start (a chord's notes share
    one next start), or `gap_ms` after it."""
    out = copy.copy(n)
    starts = n.start
    if gap_ms is None:
        uniq = np.unique(starts)
        k = np.searchsorted(uniq, starts, side="right")
        later = uniq[np.minimum(k, len(uniq) - 1)]
        nxt = np.where(k < len(uniq), later, starts + n.sample_rate // 2)
        extra = starts + np.maximum((nxt - starts) // 2, 1)
    else:
        extra = starts + int(round(gap_ms * n.sample_rate / 1000))
    out.start = np.concatenate([starts, extra])
    out.end = np.concatenate([n.end, np.full(len(n), -1)])
    out.lane = np.concatenate([n.lane, n.lane])
    for f in ("beat", "end_beat", "part", "sound", "attrs"):
        v = getattr(n, f)
        setattr(out, f, None if v is None else [*v, *([None] * len(n))])
    return _sorted(out)


def loop_bar(n: Notes, bar_samples: int, first: int | None = None) -> Notes:
    """The chart's first full bar (from `first`, default the first note) repeated to the end:
    a chart that loops one bar."""
    s0 = int(n.start[0] if first is None else first)
    in_bar = (n.start >= s0) & (n.start < s0 + bar_samples)
    proto = np.flatnonzero(in_bar)
    if not len(proto):
        return n
    reps = int((n.start[-1] - s0) // bar_samples) + 1
    starts, ends, lanes = [], [], []
    for k in range(reps):
        off = k * bar_samples
        starts.append(n.start[proto] + off)
        ends.append(np.where(n.end[proto] >= 0, n.end[proto] + off, -1))
        lanes.append(n.lane[proto])
    out = copy.copy(n)
    out.start = np.concatenate(starts)
    out.end = np.concatenate(ends)
    out.lane = np.concatenate(lanes)
    keep = out.start <= n.start[-1]
    out.start, out.end, out.lane = out.start[keep], out.end[keep], out.lane[keep]
    out.beat = out.end_beat = out.part = None
    return _sorted(out)


def reverse_density(n: Notes, window_s: float = 8.0) -> Notes:
    """The chart's windows in reverse order: window k's notes move, with their offsets in the
    window, to window K-1-k, so the busy end becomes the quiet one."""
    w = int(window_s * n.sample_rate)
    s0 = int(n.start[0])
    win = (n.start - s0) // w
    last = int(win.max())
    move = (last - 2 * win) * w
    out = copy.copy(n)
    out.start = n.start + move
    out.end = np.where(n.end >= 0, n.end + move, -1)
    out.beat = out.end_beat = None
    return _sorted(out)


def drop_holds(n: Notes) -> Notes:
    out = copy.copy(n)
    out.end = np.full(len(n), -1)
    out.end_beat = None
    return out


def halve_holds(n: Notes) -> Notes:
    out = copy.copy(n)
    out.end = np.where(n.end > n.start, n.start + (n.end - n.start) // 2, -1)
    out.end_beat = None
    return out


def shuffle_lanes(n: Notes, seed: int = 0) -> Notes:
    """Every note on a random lane (chords may collide: that is part of the damage)."""
    if not n.n_lanes:
        return n
    rng = np.random.default_rng(seed)
    out = copy.copy(n)
    out.lane = rng.integers(0, n.n_lanes, len(n))
    return _sorted(out)


def mirror_lanes(n: Notes) -> Notes:
    if not n.n_lanes:
        return n
    out = copy.copy(n)
    out.lane = np.where(n.lane >= 0, n.n_lanes - 1 - n.lane, -1)
    return _sorted(out)


def into_silence(n: Notes, mono: np.ndarray, share: float = 0.5, seed: int = 0) -> Notes:
    """Move a `share` of the notes to the quietest 50 ms frames of the audio."""
    hop = n.sample_rate // 20
    frames = len(mono) // hop
    rms = np.sqrt(np.mean(mono[: frames * hop].reshape(frames, hop) ** 2, axis=1))
    quiet = np.argsort(rms)[: max(1, frames // 10)] * hop
    rng = np.random.default_rng(seed)
    pick = rng.permutation(len(n))[: int(round(len(n) * share))]
    out = copy.copy(n)
    out.start = n.start.copy()
    out.start[pick] = rng.choice(quiet, len(pick))
    out.end = np.where(np.isin(np.arange(len(n)), pick), -1, n.end)
    out.beat = out.end_beat = None
    return _sorted(out)


def swap_tiers(tiers: dict[str, Notes], a: str = "easy", b: str = "expert") -> dict[str, Notes]:
    """Two tiers' charts exchanged under their names."""
    out = dict(tiers)
    out[a], out[b] = copy.copy(tiers[b]), copy.copy(tiers[a])
    out[a].tier, out[b].tier = a, b
    return out
