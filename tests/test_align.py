"""m2m.align on synthetic tones: the DTW map and the per-onset refinement (track B)."""

from __future__ import annotations

import numpy as np

from m2m import align

SR = 44100


def tone(pitch: int, seconds: float, sr: int = SR) -> np.ndarray:
    t = np.arange(int(seconds * sr)) / sr
    f0 = 440.0 * 2 ** ((pitch - 69) / 12)
    y = sum(np.sin(2 * np.pi * h * f0 * t) / h for h in range(1, 5))
    env = np.minimum(1.0, t / 0.002) * np.exp(-t / 0.25)
    env *= np.minimum(1.0, (seconds - t) / 0.05)  # no click at the end
    return y * env


def song(onsets: list[tuple[float, int]], length_s: float) -> np.ndarray:
    y = np.zeros(int(length_s * SR))
    for t, p in onsets:
        k = int(round(t * SR))
        s = tone(p, 1.5)
        y[k : k + len(s)] += s[: len(y) - k]
    return 0.2 * y


def make_pair(seed: int = 0, jitter_ms: float = 0.0):
    rng = np.random.default_rng(seed)
    melody = [60, 62, 64, 65, 67, 69, 71, 72, 67, 64, 60, 55, 57, 59]
    notes = [(0.5 + 0.3 * k, melody[k % len(melody)] + 12 * ((k // 14) % 2)) for k in range(80)]

    def warp(t: float) -> float:
        return 0.8 + 1.05 * t + 0.1 * np.sin(2 * np.pi * t / 8.0)

    jit = rng.normal(0.0, jitter_ms / 1000.0, len(notes))
    xs = [(warp(t) + j, p) for (t, p), j in zip(notes, jit, strict=True)]
    return song(notes, 26.0), song(xs, 30.0), notes, xs


def test_dtw_path_is_monotone_and_ends_at_corners():
    rng = np.random.default_rng(1)
    cost = rng.random((40, 55)).astype(np.float32)
    path = align.dtw(cost)
    assert tuple(path[0]) == (0, 0) and tuple(path[-1]) == (39, 54)
    d = np.diff(path, axis=0)
    assert (d >= 0).all() and (d.sum(axis=1) >= 1).all()


def test_coarse_map_follows_the_warp():
    yr, yx, notes, xs = make_pair()
    al = align.coarse_align(yr, yx, SR)
    err = [float(al.tmap(t * SR)) / SR - x for (t, _), (x, _) in zip(notes, xs, strict=True)]
    assert np.percentile(np.abs(err), 90) < 0.030
    assert not align.accept(al.diagnostics)


def test_refinement_finds_each_jittered_onset():
    yr, yx, notes, xs = make_pair(seed=3, jitter_ms=8.0)
    al = align.coarse_align(yr, yx, SR)
    onsets = [
        align.Onset("guitar", t * SR, (p,), members=[k], offsets=[0.0])
        for k, (t, p) in enumerate(notes)
    ]
    placed = align.place_onsets(
        onsets, yr, yx, al.tmap, SR, search_ms=40.0, parts=frozenset({"guitar"})
    )
    err_ms = np.array([(p.t_x / SR - x) * 1000 for p, (x, _) in zip(placed, xs, strict=True)])
    coarse_ms = np.array(
        [(p.coarse_x / SR - x) * 1000 for p, (x, _) in zip(placed, xs, strict=True)]
    )
    assert np.mean([p.refined for p in placed]) > 0.9
    assert np.percentile(np.abs(err_ms), 90) < 3.0
    assert np.percentile(np.abs(err_ms), 90) < np.percentile(np.abs(coarse_ms), 90)


def test_another_song_is_rejected():
    yr, _, _, _ = make_pair()
    rng = np.random.default_rng(5)
    other = song([(0.5 + 0.21 * k, int(rng.integers(40, 80))) for k in range(120)], 27.0)
    al = align.coarse_align(yr, other, SR)
    assert align.accept(al.diagnostics)


def test_only_refine_parts_are_refined():
    yr, yx, notes, _ = make_pair(seed=3, jitter_ms=8.0)
    al = align.coarse_align(yr, yx, SR)
    onsets = [align.Onset("bass", t * SR, (p - 24,)) for t, p in notes[:10]]
    placed = align.place_onsets(onsets, yr, yx, al.tmap, SR)
    assert not any(p.refined for p in placed)
    assert all(p.t_x == p.coarse_x for p in placed)
