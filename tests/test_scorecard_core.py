"""The scorecard's shared core (m2m.scorecard.core): converters, registry, band scores."""

from fractions import Fraction

import numpy as np
import pytest

from m2m.scorecard import core


def test_band_score_inside_and_outside():
    b = core.band([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0])
    lo, hi = b
    assert core.band_score((lo + hi) / 2, b) == 1.0
    assert core.band_score(lo, b) == 1.0
    half = (hi - lo) / 2
    assert core.band_score(hi + half, b) == pytest.approx(0.5)
    assert core.band_score(lo - 2 * half, b) == pytest.approx(0.2)
    assert core.band([1.0, 2.0]) is None  # too few charts for a band
    assert core.band_score(None, b) is None


def test_registry_rejects_duplicates_and_bad_specs():
    @core.metric("cost", "chart", {"_test_key_a": ("down", "I")})
    def _a(notes, song):
        return {"_test_key_a": 0.0}

    assert core.KEYS["_test_key_a"].family == "cost"
    assert core.REGISTRY["_a"].kind == "chart"
    with pytest.raises(ValueError):
        core.metric("cost", "chart", {"_test_key_a": ("down", "I")})(lambda n, s: {})
    with pytest.raises(ValueError):
        core.metric("cost", "chart", {"_test_key_b": ("sideways", "I")})(lambda n, s: {})
    with pytest.raises(ValueError):
        core.metric("nonsense", "chart", {"_test_key_c": ("up", "I")})(lambda n, s: {})
    del core.REGISTRY["_a"], core.KEYS["_test_key_a"]


def test_from_human_sorts_and_keeps_exact_beats():
    c = {
        "id": "x",
        "mode": "dance-single",
        "difficulty": "Hard",
        "level": 7,
        "lanes": 4,
        "notes": [
            [2000, 1, "tap", None, "1/2", None, None],
            [1000, 3, "hold", 1500, "1/4", None, None],
            [1000, 0, "tap", None, "1/4", None, None],
        ],
    }
    n = core.from_human(c, 44100, "hard")
    assert n.start.tolist() == [1000, 1000, 2000]
    assert n.lane.tolist() == [0, 3, 1]
    assert n.end.tolist() == [-1, 1500, -1]
    assert n.holds.tolist() == [False, True, False]
    assert n.beat == [Fraction(1, 4), Fraction(1, 4), Fraction(1, 2)]
    assert (n.n_lanes, n.tier, n.level) == (4, "hard", 7)


def test_from_ours_times_by_basis_and_holds_on_the_grid():
    # 120 BPM at 48 kHz: one beat is 24000 samples.
    tempo_map = {
        "anchors": [{"beat": [0, 0, 1], "sample": 0}, {"beat": [4, 0, 1], "sample": 96000}]
    }
    events = [
        {"id": "e1", "sample": 24010, "beat": [1, 0, 1], "stem": "drums"},
        {"id": "e2", "sample": 47990, "beat": [2, 0, 1], "stem": "bass"},
    ]
    chart = {
        "id": "hard",
        "tier": "hard",
        "time_basis": "measured",
        "lanes": None,
        "notes": [
            {"event": "e2", "type": "hold", "lane": None, "end_beat": [3, 0, 1]},
            {"event": "e1", "type": "tap", "lane": None},
        ],
    }
    n = core.from_ours(chart, events, tempo_map, 48000)
    assert n.start.tolist() == [24010, 47990]
    assert n.end.tolist() == [-1, 72000]
    assert n.part == ["drums", "bass"]
    assert n.lane.tolist() == [-1, -1]
    grid = core.from_ours({**chart, "time_basis": "grid"}, events, tempo_map, 48000)
    assert grid.start.tolist() == [24000, 48000]
    assert np.all(grid.end[grid.holds] == 72000)


def _toy(n=64, sr=1000, lanes=4):
    start = np.arange(n, dtype=np.int64) * 250 + 1000
    return core.Notes(
        id="t",
        source="ours",
        sample_rate=sr,
        start=start,
        end=np.where(np.arange(n) % 8 == 0, start + 200, -1),
        lane=np.arange(n) % lanes,
        beat=[Fraction(i, 2) for i in range(n)],
        n_lanes=lanes,
        tier="hard",
    )


def test_corruptions_do_what_they_say():
    from m2m.scorecard import corrupt

    n = _toy()
    assert np.all(corrupt.shift(n, 15).start - n.start == 15)
    assert len(corrupt.drop(n, 0.5)) == 32
    assert len(corrupt.double(n)) == 128
    looped = corrupt.loop_bar(n, 1000)
    assert len(looped) == len(n) and len(set(np.diff(looped.start[looped.lane == 0]))) == 1
    assert not corrupt.drop_holds(n).holds.any()
    assert np.all(corrupt.halve_holds(n).end[n.holds] - n.start[n.holds] == 100)
    assert np.all(corrupt.mirror_lanes(n).lane == 3 - n.lane[np.lexsort((3 - n.lane, n.start))])
    assert sorted(corrupt.shuffle_lanes(n).start.tolist()) == n.start.tolist()
    dense = core.Notes(
        id="d",
        source="ours",
        sample_rate=1000,
        start=np.concatenate([np.arange(0, 8000, 100), np.arange(8000, 16000, 1000)]),
        end=np.full(88, -1),
        lane=np.zeros(88, dtype=np.int64),
    )
    rev = corrupt.reverse_density(dense)
    assert (rev.start < 8000).sum() < (rev.start >= 8000).sum()
    swapped = corrupt.swap_tiers({"easy": n, "expert": corrupt.drop(n, 0.5)})
    assert len(swapped["easy"]) == 32 and swapped["easy"].tier == "easy"


def test_unmet_needs():
    n = _toy()
    song = core.Song(item="x", sample_rate=1000, num_samples=100000, audio_path=None)
    assert core.unmet(("lanes", "beats", "holds", "audio"), n, song) == []
    assert core.unmet(("tempo_map", "truth"), n, song) == ["tempo_map", "truth"]
    n.lane[0] = -1
    assert core.unmet(("lanes",), n, song) == ["lanes"]
