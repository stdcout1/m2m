"""Metric definitions, and the corruption checks bench/BENCHMARK.md requires for chart metrics:
a chart metric that does not react to its corruption is not reported."""

import copy
from fractions import Fraction as F

import numpy as np
import pytest

from m2m import metrics
from m2m.dsp import Envelope
from m2m.timebase import TempoMap, fraction_to_beat

SR = 44100


def tm(bpm="120", s0=10000, beats=64, bpb=4, shift=0):
    period = 60 * F(SR) / F(bpm)
    return {
        "kind": "piecewise_constant",
        "anchors": [
            {"beat": [0, 0, 1], "sample": s0 + shift},
            {"beat": [beats, 0, 1], "sample": round(s0 + shift + beats * period)},
        ],
        "time_signatures": [{"beat": [0, 0, 1], "numerator": bpb, "denominator": 4}],
    }


N = 10000 + 64 * 22050


def test_tempo_perfect_and_shifted():
    t = metrics.tempo_song(tm(), tm(), SR, N)
    assert t["offset_err_ms"] == 0 and t["bpm_abs_err"] == 0 and max(t["grid_errs_ms"]) == 0
    assert t["downbeat_phase_ok"] and t["meter_ok"] and t["octave_ok"]
    t = metrics.tempo_song(tm(shift=441), tm(), SR, N)
    assert t["offset_err_ms"] == pytest.approx(10.0)
    assert t["beat_offset_err_ms"] == pytest.approx(10.0)


def test_tempo_grid_hits_at_every_tolerance():
    # 7 ms late on one song, exact on the other: half the pooled beats miss 5 ms.
    late = metrics.tempo_song(tm(shift=round(0.007 * SR)), tm(), SR, N)
    exact = metrics.tempo_song(tm(), tm(), SR, N)
    agg = metrics.aggregate_tempo([late, exact])
    assert agg["grid_hit_5ms"] == pytest.approx(0.5)
    assert agg["grid_hit_10ms"] == agg["grid_hit_20ms"] == agg["grid_hit_50ms"] == 1.0
    assert [k for k in agg if k.startswith("grid_hit_") and not k.startswith("grid_hit_t_")] == [
        f"grid_hit_{t}ms" for t in metrics.TOLERANCES_MS
    ]
    assert [k for k in agg if k.startswith("grid_hit_t_")] == [
        f"grid_hit_t_{t}ms" for t in metrics.TOLERANCES_MS
    ]
    assert agg["grid_hit_t_5ms"] == pytest.approx(0.5) and agg["grid_hit_t_10ms"] == 1.0


def test_tempo_time_matched_grid_ignores_beat_numbering():
    # A grid numbered one beat later (as on a real song with a pickup or an intro): by index
    # every beat is a whole period (500 ms) off, by time it is exact; a 7 ms shift shows in both.
    renumbered = metrics.tempo_song(tm(shift=22050), tm(), SR, N)
    assert min(renumbered["grid_errs_ms"]) == pytest.approx(500.0)
    assert max(renumbered["grid_errs_t_ms"]) == 0
    late = metrics.tempo_song(tm(shift=22050 + round(0.007 * SR)), tm(), SR, N)
    assert max(late["grid_errs_t_ms"]) == pytest.approx(7.0, abs=0.03)
    agg = metrics.aggregate_tempo([renumbered, late])
    assert agg["grid_hit_5ms"] == 0.0 and agg["grid_hit_t_5ms"] == pytest.approx(0.5)
    assert agg["grid_err_t_ms_median"] is not None and agg["grid_err_t_ms_p95"] <= 7.03


def test_tempo_wrong_phase_metre_and_octave():
    one_beat_late = tm(shift=22050)
    t = metrics.tempo_song(one_beat_late, tm(), SR, N)
    assert not t["downbeat_phase_ok"] and t["beat_offset_err_ms"] == 0
    assert not metrics.tempo_song(tm(bpb=3), tm(), SR, N)["meter_ok"]
    assert not metrics.tempo_song(tm("60", beats=32), tm(), SR, N)["octave_ok"]


def ev(i, sample, cls="kick", **kw):
    return {
        "id": f"e{i}",
        "sample": sample,
        "raw_sample": kw.get("raw", sample),
        "class": cls,
        "beat": [0, 0, 1],
        "confidence": kw.get("confidence", 1.0),
    }


def test_event_matching_agnostic_and_class_aware():
    truth = [ev(0, 1000), ev(1, 1000, "note"), ev(2, 50000, "snare"), ev(3, 90000)]
    generic = [{**ev(0, 1000 + 88), "class": "onset"}, {**ev(1, 50000 + 600), "class": "onset"}]
    s = metrics.events_song(truth, generic, SR)
    assert not s["class_aware"]
    assert s["counts"][5] == (1, 1, 2)  # truth at 1000 counted once; 600 samples = 13.6 ms
    assert s["counts"][20] == (2, 0, 1)
    agg = metrics.aggregate_events([s])
    assert agg["f1_20ms"] == pytest.approx(0.8)
    assert agg["recall_20ms.kick"] == pytest.approx(0.5) and agg["precision_20ms.kick"] is None
    assert agg["timing_bias_ms"] == pytest.approx((88 + 600) / 44.1 / 2)

    classed = [ev(0, 1000 + 44, "kick"), ev(1, 50000, "kick")]
    s = metrics.events_song(truth, classed, SR)
    assert s["class_aware"]
    assert s["counts"][5] == (1, 1, 3)


def chart_fixture():
    """A song with two 4-bar sections of the same cluster and a perfect envelope."""
    t = tm()
    T = TempoMap(t["anchors"])
    beats = [F(k, 2) for k in range(0, 64)]
    events = [
        {
            "id": f"e{i:03d}",
            "sample": T.grid_sample(b),
            "beat": fraction_to_beat(b),
            "confidence": 0.9,
        }
        for i, b in enumerate(beats)
    ]
    sections = [
        {"id": "s0", "start_beat": [0, 0, 1], "end_beat": [16, 0, 1], "repeat_cluster": "A"},
        {"id": "s1", "start_beat": [16, 0, 1], "end_beat": [32, 0, 1], "repeat_cluster": "A"},
    ]
    hard = {"id": "hard", "time_basis": "grid", "notes": [{"event": e["id"]} for e in events]}
    easy = {
        "id": "easy",
        "time_basis": "grid",
        "notes": [
            {"event": e["id"]} for e, b in zip(events, beats, strict=True) if b.denominator == 1
        ],
    }
    env_vals = np.zeros(N // 44 + 10)
    for e in events:
        env_vals[int(round(e["sample"] / 44))] = 1.0
    return t, events, sections, hard, easy, Envelope(env_vals, 44, 0)


def test_anchored_offset_follows_a_shift():
    t, events, _, hard, _, env = chart_fixture()
    by_id = {e["id"]: e for e in events}
    base = metrics.note_samples(hard, by_id, t)
    assert abs(metrics.anchored_offset_ms(base, env, SR)) < 0.5
    for shift_ms in (15, 30, 60):
        got = metrics.anchored_offset_ms(base + shift_ms * SR / 1000, env, SR)
        assert got == pytest.approx(shift_ms, abs=0.6), shift_ms


def test_repeat_consistency_reacts_to_a_looped_bar():
    _, events, sections, hard, _, _ = chart_fixture()
    by_id = {e["id"]: e for e in events}
    assert metrics.repeat_consistency(hard, by_id, sections) == 1.0
    looped = copy.deepcopy(hard)
    # Loop bar 0 over section s1: s1 now holds only bar 0's pattern four times over at bar 4.
    bar0 = [n for n in hard["notes"] if by_id[n["event"]]["beat"][0] < 4]
    keep = [n for n in hard["notes"] if by_id[n["event"]]["beat"][0] < 16]
    looped["notes"] = keep + [
        {"event": events[32 + (i % len(bar0))]["id"]} for i in range(len(bar0))
    ]
    assert metrics.repeat_consistency(looped, by_id, sections) < 0.5


def test_subset_density_and_support_react_to_deleted_downbeats():
    t, events, _, hard, easy, _ = chart_fixture()
    by_id = {e["id"]: e for e in events}
    assert metrics.subset_consistency(easy, hard) == 1.0
    broken = copy.deepcopy(hard)
    broken["notes"] = [
        n for n in hard["notes"] if by_id[n["event"]]["beat"][0] % 4 or by_id[n["event"]]["beat"][1]
    ]
    assert metrics.subset_consistency(easy, broken) < 1.0
    assert metrics.density_err(len(broken["notes"]), 16.0, 4.0) != metrics.density_err(
        len(hard["notes"]), 16.0, 4.0
    )
    weak = {k: {**v, "confidence": 0.1} for k, v in by_id.items()}
    assert metrics.supported_notes(hard, by_id, 0.5) == 1.0
    assert metrics.supported_notes(hard, weak, 0.5) == 0.0


def test_bootstrap_interval_is_repeatable():
    vals = [1.0, 2.0, 3.0, 4.0]
    assert metrics.bootstrap_ci(vals) == metrics.bootstrap_ci(vals)
    lo, hi = metrics.bootstrap_ci(vals)
    assert lo < 2.5 < hi


# --- one-to-one matching: maximum pairs, then minimum total error, order-independent ---


def test_match_prefers_the_closer_prediction():
    sr = 1000  # 1 sample = 1 ms
    for est in ([-40.0, 5.0], [5.0, -40.0]):
        pairs = metrics._match(np.array([0.0]), np.array(est), sr, 50)
        assert [est[j] for _, j in pairs] == [5.0]


def test_match_keeps_the_maximum_count_before_closeness():
    sr = 1000
    ref, est = np.array([0.0, 40.0]), np.array([30.0, -15.0])
    # Truth 0 can take 30 or -15; truth 40 can take only 30. Two pairs force 0 to -15 and
    # 40 to 30: total error 25 ms.
    pairs = metrics._match(ref, est, sr, 50)
    assert len(pairs) == 2
    assert sum(abs(est[j] - ref[i]) for i, j in pairs) == 25.0


def test_match_is_independent_of_order_and_matches_a_brute_force():
    import itertools

    rng = np.random.default_rng(7)
    sr = 1000
    for _ in range(200):
        ref = np.round(rng.uniform(0, 400, rng.integers(1, 6)))
        est = np.round(rng.uniform(0, 400, rng.integers(1, 6)))
        tol = float(rng.choice([5, 10, 20, 50]))

        def key(pairs, ref=ref, est=est):
            return (len(pairs), sum(abs(est[j] - ref[i]) for i, j in pairs))

        best = (0, 0.0)
        for k in range(min(len(ref), len(est)), 0, -1):
            costs = [
                sum(abs(est[j] - ref[i]) for i, j in zip(rs, js, strict=True))
                for rs in itertools.combinations(range(len(ref)), k)
                for js in itertools.permutations(range(len(est)), k)
                if all(abs(est[j] - ref[i]) <= tol for i, j in zip(rs, js, strict=True))
            ]
            if costs:
                best = (k, min(costs))
                break
        got = metrics._match(ref, est, sr, tol)
        assert key(got)[0] == best[0] and abs(key(got)[1] - best[1]) < 1e-9
        perm = rng.permutation(len(est))
        got2 = metrics._match(ref, est[perm], sr, tol)
        assert key(got2, est=est[perm]) == key(got)


def test_per_stem_breakdown_splits_a_shared_class_by_true_stem():
    sr = 1000
    truth = [
        {"sample": 0, "stem": "bass", "class": "note"},
        {"sample": 500, "stem": "bass", "class": "note"},
        {"sample": 250, "stem": "other", "class": "note"},
        {"sample": 100, "stem": "drums", "class": "kick"},
    ]
    pred = [
        {"sample": 3, "stem": "mix", "class": "note"},  # bass, 3 ms late
        {"sample": 245, "stem": "mix", "class": "note"},  # other, 5 ms early
        {"sample": 100, "stem": "mix", "class": "kick"},
    ]
    song = metrics.events_song(truth, pred, sr)
    m = metrics.aggregate_events([song])
    assert m["recall_10ms.note@bass"] == 0.5
    assert m["recall_10ms.note@other"] == 1.0
    assert m["timing_bias_ms.note@bass"] == 3.0
    assert m["timing_bias_ms.note@other"] == -5.0
    assert not any("kick@" in k for k in m)  # one stem only: no breakdown


def test_pooled_f1_interval_contains_the_pooled_point():
    """m2m bench reports F1 pooled over songs; its interval must resample songs and pool each
    draw. One large song that is good and many small songs that are bad: the per-song mean's
    interval lies far below the pooled F1, the pooled bootstrap's contains it."""
    counts = [(900, 50, 50)] + [(2, 8, 8)] * 9
    tp, fp, fn = (sum(c[i] for c in counts) for i in range(3))
    pooled = 2 * tp / (2 * tp + fp + fn)
    lo, hi = metrics.bootstrap_pooled_f1(counts)
    assert lo <= pooled <= hi
    per_song = [2 * a / (2 * a + b + c) for a, b, c in counts]
    mlo, mhi = metrics.bootstrap_ci(per_song)
    assert mhi < pooled  # the bug H found: the old interval missed its own point
    assert metrics.bootstrap_pooled_f1([(5, 1, 1)]) is None
    assert metrics.bootstrap_pooled_f1([(0, 0, 0), (0, 0, 0)]) is None
