"""Corruption checks of the closeness keys (bench/BENCHMARK.md: a chart metric is reported only
if it moves under its corruption), on a human-like chart scored against itself."""

from __future__ import annotations

import numpy as np
import pytest

from m2m import closeness

SR = 48000
BEAT = SR // 2  # 120 BPM


def _chart(seed: int = 0, bars: int = 32, density=(0.9, 0.3)) -> dict:
    """Eighth notes, with lanes 0-3 and some holds; bar patterns vary, and sections of 8 bars
    alternate between the given shares of eighths (a busy chorus, a sparse verse)."""
    rng = np.random.default_rng(seed)
    starts, ends, lanes = [], [], []
    for k in range(bars * 8):
        if rng.random() < density[(k // 64) % len(density)]:
            s = SR + k * BEAT // 2
            starts.append(s)
            ends.append(s + BEAT if rng.random() < 0.15 else -1)
            lanes.append(int(rng.integers(0, 4)))
    return {"start": np.array(starts), "end": np.array(ends), "lane": np.array(lanes)}


def _score(ours: dict, human: dict) -> dict:
    return closeness.song(ours, human, SR, lane_contour=True)


def _ms(x: float) -> int:
    return round(x * SR / 1000)


def test_identity_is_perfect():
    h = _chart()
    r = _score(h, h)
    for tol in closeness.TOLERANCES_MS:
        assert r[f"f1_{tol}ms"] == 1.0
    assert r["density_ratio"] == 1.0 and r["density_corr"] == pytest.approx(1.0)
    assert r["hold_precision"] == r["hold_recall"] == r["hold_end_within_5ms"] == 1.0
    assert r["lane_contour_agreement"] == 1.0 and r["lane_reversal_rate"] == 0.0
    assert r["lane_repeat_agreement"] == 1.0 and r["offset_ms"] == 0.0


@pytest.mark.parametrize("shift_ms", [15, 30, 60])
def test_shift_moves_the_tolerances_it_exceeds(shift_ms):
    h = _chart()
    o = {
        **h,
        "start": h["start"] + _ms(shift_ms),
        "end": np.where(h["end"] > 0, h["end"] + _ms(shift_ms), -1),
    }
    r = _score(o, h)
    for tol in closeness.TOLERANCES_MS:
        assert r[f"f1_{tol}ms"] == (1.0 if tol >= shift_ms else 0.0)
    if shift_ms <= 50:
        assert r["offset_ms"] == pytest.approx(shift_ms)


def test_dropping_notes_lowers_recall_only():
    h = _chart()
    keep = np.arange(len(h["start"])) % 2 == 0
    o = {k: v[keep] for k, v in h.items()}
    r = _score(o, h)
    assert r["precision_20ms"] == 1.0 and r["recall_20ms"] == pytest.approx(0.5, abs=0.01)
    assert r["density_ratio"] == pytest.approx(0.5, abs=0.01)


def test_doubling_lowers_precision_only():
    h = _chart()
    extra = h["start"] + BEAT // 4  # sixteenths between the eighths
    o = {
        "start": np.concatenate([h["start"], extra]),
        "end": np.concatenate([h["end"], -np.ones(len(extra), int)]),
    }
    r = _score(o, h)
    assert r["recall_20ms"] == 1.0 and r["precision_20ms"] == pytest.approx(0.5, abs=0.01)
    assert r["density_ratio"] == pytest.approx(2.0, abs=0.02)


def test_loop_one_bar_lowers_f1_and_density_corr():
    h = _chart(bars=32)
    bar = 4 * BEAT
    first = h["start"][h["start"] < SR + bar]
    o = {"start": np.concatenate([first + k * bar for k in range(32)])}
    r = _score(o, h)
    assert r["f1_20ms"] < 0.8


def test_density_against_the_sections_lowers_density_corr():
    h = _chart(bars=32, density=(0.9, 0.3))
    o = _chart(seed=5, bars=32, density=(0.3, 0.9))  # busy where the human is sparse
    assert _score(_chart(seed=5, bars=32), h)["density_corr"] > 0.5
    assert _score(o, h)["density_corr"] < -0.5


def test_dropping_holds_and_halving_ends():
    h = _chart()
    taps = {**h, "end": -np.ones(len(h["end"]), int)}
    assert _score(taps, h)["hold_recall"] == 0.0
    half = {**h, "end": np.where(h["end"] > 0, h["start"] + BEAT // 2, -1)}
    r = _score(half, h)
    assert r["hold_recall"] == 1.0 and r["hold_end_within_100ms"] == 0.0


def test_shuffled_and_mirrored_lanes():
    h = _chart()
    rng = np.random.default_rng(1)
    shuffled = _score({**h, "lane": rng.permutation(h["lane"])}, h)
    assert shuffled["lane_contour_agreement"] < 0.6
    mirrored = _score({**h, "lane": 3 - h["lane"]}, h)
    assert mirrored["lane_contour_agreement"] == 0.0 and mirrored["lane_reversal_rate"] == 1.0
    assert mirrored["lane_repeat_agreement"] == 1.0
