"""The scorecard's playability family (m2m.scorecard.playability): definitions on hand-made
charts, and every key moving the right way under the corruption that guards it, on a small
synthetic chart (always) and on real charts (skipped where the Tier H data is absent)."""

from __future__ import annotations

import json
import time
from dataclasses import replace
from fractions import Fraction

import numpy as np
import pytest

from m2m import paths
from m2m.scorecard import core, corrupt
from m2m.scorecard import playability as P

SR = 48000


# ------------------------------------------------------------------------------------ #
# Charts
# ------------------------------------------------------------------------------------ #


def chart(rows, lanes=4, bpm=120.0, tier="hard", sr=SR, source="human"):
    """rows: (beat, [lanes], hold_beats or None); samples from the beat at `bpm`."""
    spb = 60.0 * sr / bpm
    start, end, lane, beat = [], [], [], []
    for b, ls, hold in rows:
        b = Fraction(b)
        for x in ls:
            start.append(round(float(b) * spb))
            end.append(round(float(b + Fraction(hold)) * spb) if hold else -1)
            lane.append(x)
            beat.append(b)
    order = np.lexsort((lane, start))
    return core.Notes(
        id="t",
        source=source,
        sample_rate=sr,
        start=np.array(start, dtype=np.int64)[order],
        end=np.array(end, dtype=np.int64)[order],
        lane=np.array(lane, dtype=np.int64)[order],
        beat=[beat[i] for i in order],
        n_lanes=lanes,
        tier=tier,
    )


def song_for(n: core.Notes, seconds: float = 60.0) -> core.Song:
    return core.Song(
        item="x",
        sample_rate=n.sample_rate,
        num_samples=int(seconds * n.sample_rate),
        audio_path=None,
    )


def stream(n_rows=96, lanes=4, step=Fraction(1, 4), chord_every=8, hold_every=12, tier="hard"):
    """A 4-lane stream at 120 BPM: lanes 0 1 2 3 ..., a two-note chord every `chord_every`
    rows, a quarter-beat hold every `hold_every` rows (never on a chord row)."""
    rows = []
    for i in range(n_rows):
        ls = [i % lanes]
        if chord_every and i % chord_every == 0:
            ls.append((i + 2) % lanes)
        hold = Fraction(1, 4) if hold_every and i % hold_every == 6 else None
        rows.append((step * i + 4, ls, hold))
    return chart(rows, lanes=lanes, tier=tier)


def laneless(n: core.Notes) -> core.Notes:
    import copy

    out = copy.copy(n)
    out.lane = np.full(len(n), -1, dtype=np.int64)
    out.n_lanes = None
    return out


def halve(n: core.Notes, times: int) -> core.Notes:
    for _ in range(times):
        n = corrupt.halve_holds(n)
    return n


def keys(fn, n, song):
    return fn(n, song)


# ------------------------------------------------------------------------------------ #
# Real charts (skipped on a fresh clone)
# ------------------------------------------------------------------------------------ #


def _read(path, tries=10):
    for k in range(tries):
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:  # the runner may be rewriting it
            if k == tries - 1:
                raise
            time.sleep(1)
    return None


@pytest.fixture(scope="module")
def ours_doc():
    root = paths.shared_dir() / "cache" / "track_h" / "work_sm"
    found = sorted(root.glob("*/chart.json")) if root.exists() else []
    for p in found:
        doc = _read(p)
        ids = {c["id"] for c in doc["charts"]}
        if {"expert", "drums.expert", "piano.expert", "easy"} <= ids:
            return doc
    pytest.skip("no chart of ours with per-part maps under shared/cache/track_h/work_sm")


def _human_set(name):
    d = paths.datasets_dir() / name
    if not (d / "index.json").exists():
        pytest.skip(f"{name} absent")
    index = _read(d / "index.json")
    items = sorted((it for it in index["items"] if it["split"] == "train"), key=lambda i: i["id"])
    return d, items


@pytest.fixture(scope="module")
def sm_charts():
    """StepMania charts (4 lanes) with holds, jumps and no hard violation, densest first."""
    d, items = _human_set("tier_h_sm")
    out = []
    for it in items[:6]:
        hdoc = _read(d / it["human"])
        song = core.Song(it["id"], hdoc["sample_rate"], hdoc["num_samples"], d / it["file"])
        for n in core.humans(hdoc):
            parts = P.hard_parts(n, song)
            jumps = P.lane_patterns(n, song)["chord_share"] or 0.0
            if sum(parts.values()) == 0 and n.holds.sum() >= 3 and jumps > 0 and n.tier:
                out.append((n, song))
    if not out:
        pytest.skip("no clean StepMania chart with holds and jumps")
    return sorted(out, key=lambda x: -len(x[0]))


@pytest.fixture(scope="module")
def sm_low():
    """StepMania easy and normal charts."""
    d, items = _human_set("tier_h_sm")
    out = []
    for it in items[:6]:
        hdoc = _read(d / it["human"])
        song = core.Song(it["id"], hdoc["sample_rate"], hdoc["num_samples"], d / it["file"])
        out += [(n, song) for n in core.humans(hdoc) if n.tier in ("easy", "normal")]
    if not out:
        pytest.skip("no StepMania easy or normal chart")
    return out


@pytest.fixture(scope="module")
def bms_chart():
    """A dense BMS 7-key chart (8 lanes with the scratch)."""
    d, items = _human_set("tier_h_bms")
    best = None
    for it in items[:10]:
        hdoc = _read(d / it["human"])
        song = core.Song(it["id"], hdoc["sample_rate"], hdoc["num_samples"], d / it["file"])
        for n in core.humans(hdoc, modes=("bms-7k",)):
            if best is None or len(n) > len(best[0]):
                best = (n, song)
    if best is None:
        pytest.skip("no BMS 7-key chart")
    return best


def _ours(doc, cid):
    n = core.ours(doc, cid)
    song = core.Song(
        "ours", n.sample_rate, doc["audio"]["num_samples"], None, tempo_map=doc["tempo_map"]
    )
    return n, song


# ------------------------------------------------------------------------------------ #
# Registry
# ------------------------------------------------------------------------------------ #


def test_every_key_registered_with_a_corruption():
    mine = {k for k, v in core.KEYS.items() if v.family == "playability"}
    assert mine == set(P.ALL_KEYS)
    for m in core.REGISTRY.values():
        if m.family == "playability":
            assert m.corruption, m.name
            assert m.kind == "chart"
    assert core.KEYS["hard_ok"].headline and core.KEYS["hard_ok"].direction == "check"
    assert core.KEYS["flam_rate"].direction == "down"
    for k in (
        "jack_rate",
        "anchor_rate",
        "chord_share",
        "hand_balance",
        "peak_nps",
        "density_spike",
    ):
        assert (core.KEYS[k].direction, core.KEYS[k].ref) == ("band", "B")
    lane_metrics = {"hard_limits", "check_rates", "lane_patterns"}
    for name in lane_metrics:
        assert core.REGISTRY[name].needs == ("lanes",)
    assert core.REGISTRY["snap"].needs == ("beats",)
    for name in ("flams", "gaps", "density"):
        assert core.REGISTRY[name].needs == ()


# ------------------------------------------------------------------------------------ #
# Definitions on hand-made charts
# ------------------------------------------------------------------------------------ #


def test_rows_group_within_one_ms():
    s = np.array([0, 10, 47, 48, 200], dtype=np.int64)  # 48 samples = 1 ms at 48 kHz
    assert P.rows(s, 48.0).tolist() == [0, 0, 0, 1, 2]


def test_flam_definition():
    ms = SR // 1000
    base = chart([(0, [0, 2], None)], lanes=4)
    # A chord, then a note 10 ms later on another lane: one flam of 10 ms.
    n = core.Notes(
        "f",
        "human",
        SR,
        np.array([0, 0, 10 * ms, 500 * ms]),
        np.full(4, -1),
        np.array([0, 2, 1, 3]),
        n_lanes=4,
    )
    assert P.flam_gaps(n).tolist() == [-1, -1, 10 * ms, -1]
    out = P.flams(n, song_for(n))
    assert out["flam_rate"] == pytest.approx(25.0)
    assert out["flam_rate_10_20ms"] == pytest.approx(25.0)
    # On one lane it is no flam (a same-lane gap instead), and under 1 ms it is a chord.
    same = core.Notes(
        "f", "human", SR, np.array([0, 10 * ms]), np.full(2, -1), np.array([1, 1]), n_lanes=4
    )
    assert P.flams(same, song_for(same))["flam_rate"] == 0
    assert P.gap_parts(same, song_for(same))["objects"] == 1
    chord = core.Notes(
        "f", "human", SR, np.array([0, ms // 2]), np.full(2, -1), np.array([0, 1]), n_lanes=4
    )
    assert P.flams(chord, song_for(chord))["flam_rate"] == 0
    # Two lanes at one grid position 10 ms apart are a chord; at two positions, a flam.
    spread = core.Notes(
        "f",
        "ours",
        SR,
        np.array([0, 10 * ms]),
        np.full(2, -1),
        np.array([0, 1]),
        n_lanes=4,
        beat=[Fraction(4), Fraction(4)],
    )
    assert P.flams(spread, song_for(spread))["flam_rate"] == 0
    spread.beat = [Fraction(4), Fraction(4) + Fraction(1, 48)]
    assert P.flams(spread, song_for(spread))["flam_rate"] == pytest.approx(50.0)
    spread.beat = [Fraction(4), None]  # unknown beat: the times decide
    assert P.flams(spread, song_for(spread))["flam_rate"] == pytest.approx(50.0)
    one = laneless(spread)  # on one lane every pair counts, beats or not
    one.beat = [Fraction(4), Fraction(4)]
    assert P.flams(one, song_for(one))["flam_rate"] == pytest.approx(50.0)
    # Without lanes any two onsets 1 to 35 ms apart flam; 35 ms is in, 36 ms out.
    free = laneless(
        core.Notes(
            "f",
            "ours",
            SR,
            np.array([0, 35 * ms, 1000 * ms, 1036 * ms]),
            np.full(4, -1),
            np.zeros(4, dtype=np.int64),
            n_lanes=4,
        )
    )
    out = P.flams(free, song_for(free))
    assert out["flam_rate"] == pytest.approx(25.0) and out["flam_rate_20_35ms"] == 25.0
    assert P.flams(base, song_for(base))["flam_rate"] == 0


def test_hard_limit_definitions():
    clean = stream()
    assert P.hard_limits(clean, song_for(clean)) == {
        "hard_ok": 1.0,
        "hard_violations": 0,
        "hard_lane_overlap": 0,
        "hard_note_in_hold": 0,
        "hard_short_hold": 0,
        "hard_over_6_keys": 0,
        "hard_empty_lanes": 0,
    }
    # A hold of 20 ms, a note inside a hold on its lane, an empty lane of four.
    spb = SR // 2
    n = core.Notes(
        "h",
        "human",
        SR,
        start=np.array([0, spb, spb + spb // 4, 2 * spb]),
        end=np.array([960, 2 * spb - 1, -1, -1]),
        lane=np.array([0, 1, 1, 2]),
        n_lanes=4,
    )
    parts = P.hard_parts(n, song_for(n))
    assert parts == {
        "hard_lane_overlap": 0,
        "hard_note_in_hold": 1,
        "hard_short_hold": 1,
        "hard_over_6_keys": 0,
        "hard_empty_lanes": 1,
    }
    # Seven keys: a five-note chord while two holds on other lanes are held.
    keys7 = chart([(0, [0], 4), (0, [1], 4), (1, [2, 3, 4, 5, 6], None)], lanes=8)
    assert P.over_keys(keys7) == 1
    assert P.over_keys(chart([(0, [0], 4), (1, [2, 3, 4, 5, 6], None)], lanes=8)) == 0
    # Fewer than four lanes: an empty lane is no violation.
    assert P.empty_lanes(chart([(0, [0], None)], lanes=3)) == 0


def test_snap_scales_with_tempo():
    """1/4 at 90 BPM is 1/2 at 180 BPM (Scaling BPM): the same violations."""
    rows4 = [(Fraction(i, 4), [i % 4], None) for i in range(24)]
    rows2 = [(Fraction(i, 2), [i % 4], None) for i in range(24)]
    slow = chart(rows4, bpm=90.0, tier="easy")
    fast = chart(rows2, bpm=180.0, tier="easy")
    assert P.scale_of(slow)[0] == 2 and P.scale_of(fast)[0] == 1
    assert P.snap_parts(slow) == P.snap_parts(fast)
    # 24 rows at 1/2: the run is 19 rows past "at most 5 consecutive 1/2".
    assert P.snap_parts(fast) == {"runs": 19, "chord": 0, "hold": 0}
    # At one beat apart nothing is violated; a chord of three and a half-beat hold are.
    calm = chart([(i, [i % 4], None) for i in range(16)], tier="easy")
    assert P.snap_parts(calm) == {"runs": 0, "chord": 0, "hold": 0}
    bad = chart([(0, [0, 1, 2], None), (1, [3], Fraction(1, 2)), (2, [0], None)], tier="easy")
    assert P.snap_parts(bad) == {"runs": 0, "chord": 1, "hold": 1}
    # No tier, no beats: no value.
    assert P.snap(chart(rows2, tier=None), None) == {"snap_violations": None}


def test_lane_pattern_definitions():
    run = chart([(Fraction(i, 4), [i % 4], None) for i in range(32)])  # 0 1 2 3, 125 ms
    out = P.lane_patterns(run, song_for(run))
    assert out == {"jack_rate": 0.0, "anchor_rate": 0.0, "chord_share": 0.0, "hand_balance": 1.0}
    jacks = chart([(Fraction(i, 4), [0], None) for i in range(8)])
    assert P.lane_patterns(jacks, song_for(jacks))["jack_rate"] == pytest.approx(87.5)
    slow = chart([(i, [0], None) for i in range(8)])  # 500 ms apart: no jack
    assert P.lane_patterns(slow, song_for(slow))["jack_rate"] == 0
    anchor = chart(
        [(Fraction(i, 4), [0 if i % 2 == 0 else 1 + (i // 2) % 3], None) for i in range(16)]
    )  # 0 1 0 2 0 3 0 1 ...
    trill = chart([(Fraction(i, 4), [i % 2], None) for i in range(16)])  # 0 1 0 1 ...
    a = P.lane_patterns(anchor, song_for(anchor))["anchor_rate"]
    t = P.lane_patterns(trill, song_for(trill))["anchor_rate"]
    assert a > 40 and t < 10
    # Left lanes only: no balance. A chart of one lane: no lane keys.
    left = chart([(i, [i % 2], None) for i in range(8)])
    assert P.lane_patterns(left, song_for(left))["hand_balance"] == 0.0
    one = chart([(i, [0], None) for i in range(8)], lanes=1)
    assert set(P.lane_patterns(one, song_for(one)).values()) == {None}


def test_density_follows_chartgeneval():
    """2 s windows every 0.5 s from the first onset; the maximum and the 95th percentile step."""
    ms = SR // 1000
    starts = (
        np.concatenate(
            [np.arange(0, 4000, 500), np.arange(4000, 6000, 100), np.arange(6000, 10001, 500)]
        )
        * ms
    )
    n = core.Notes(
        "d",
        "human",
        SR,
        starts.astype(np.int64),
        np.full(len(starts), -1),
        np.zeros(len(starts), dtype=np.int64),
        n_lanes=4,
    )
    local = P.local_density(n)
    assert len(local) == 17  # windows at 0, 0.5 .. 8 s
    assert local[0] == 2.0  # 0, 0.5, 1, 1.5 s: four onsets in 2 s
    out = P.density(n, song_for(n))
    assert out["peak_nps"] == 10.0  # [4, 6) s: twenty onsets
    steps = np.abs(np.diff(local))
    assert out["density_spike"] == pytest.approx(np.percentile(steps, 95))
    # A chord counts once (closeness's onsets).
    chord = core.Notes(
        "d",
        "human",
        SR,
        np.repeat(starts, 2).astype(np.int64),
        np.full(2 * len(starts), -1),
        np.tile([0, 1], len(starts)),
        n_lanes=4,
    )
    assert P.density(chord, song_for(chord)) == out


# ------------------------------------------------------------------------------------ #
# Corruptions: synthetic charts
# ------------------------------------------------------------------------------------ #


def _hard_moves(n, song, lanes8=None):
    base = P.hard_parts(n, song)
    assert P.hard_parts(corrupt.mirror_lanes(n), song) == base
    assert (
        P.hard_parts(corrupt.double(n, gap_ms=0), song)["hard_lane_overlap"]
        > base["hard_lane_overlap"]
    )
    assert P.hard_parts(corrupt.double(n), song)["hard_note_in_hold"] > base["hard_note_in_hold"]
    assert P.hard_parts(P.cut_holds(n), song)["hard_short_hold"] > base["hard_short_hold"]
    assert P.hard_parts(P.fold_lanes(n, 2), song)["hard_empty_lanes"] > base["hard_empty_lanes"]
    full = P.hard_limits(n, song)
    worse = P.hard_limits(corrupt.double(n, gap_ms=0), song)
    assert worse["hard_violations"] > full["hard_violations"]
    assert worse["hard_ok"] == 0.0
    if lanes8 is not None:
        m, s8 = lanes8
        assert P.over_keys(P.merge_rows(m, 4)) > P.over_keys(m)


def test_hard_limits_corruptions_synthetic():
    n = stream()
    wide = chart([(Fraction(i, 4) + 4, [i % 8, (i + 4) % 8], None) for i in range(64)], lanes=8)
    _hard_moves(n, song_for(n), (wide, song_for(wide)))
    assert P.hard_limits(n, song_for(n))["hard_ok"] == 1.0


def test_flam_corruptions_synthetic():
    n = stream()
    song = song_for(n)
    base = P.flams(n, song)
    assert base["flam_rate"] == 0
    assert P.flams(corrupt.shift(n, 30), song) == base
    assert P.flams(P.jitter(n, 20, keep_beats=False), song)["flam_rate"] > base["flam_rate"]
    split = P.flams(P.split_chords(n, 10, keep_beats=False), song)
    assert split["flam_rate"] > 0 and split["flam_rate"] == split["flam_rate_10_20ms"]
    # One grid position is one chord, whatever the measured spread (coordinator, 2026-12-12).
    assert P.flams(P.split_chords(n, 10), song) == base
    assert P.flams(P.jitter(n, 20), song)["flam_rate"] == base["flam_rate"]
    free = laneless(n)
    for gap, key in (
        (3, "flam_rate_1_5ms"),
        (7, "flam_rate_5_10ms"),
        (15, "flam_rate_10_20ms"),
        (30, "flam_rate_20_35ms"),
    ):
        out = P.flams(corrupt.double(free, gap_ms=gap), song)
        assert out[key] > P.flams(free, song)[key]
        assert out["flam_rate"] == pytest.approx(out[key])


def test_gap_corruptions_synthetic():
    n = stream()
    song = song_for(n)
    base = P.gaps(n, song)["gap_violations_per_min"]
    assert base == 0
    assert P.gaps(corrupt.double(n, gap_ms=20), song)["gap_violations_per_min"] > base
    assert P.gaps(P.cut_holds(n), song)["gap_violations_per_min"] > base
    assert P.gaps(laneless(corrupt.double(n, gap_ms=20)), song)["gap_violations_per_min"] > base


def test_snap_corruptions_synthetic():
    easy = chart([(i, [i % 4], 1 if i % 4 == 0 else None) for i in range(4, 40)], tier="easy")
    song = song_for(easy)
    base = P.snap(easy, song)["snap_violations"]
    assert base == 0
    doubled = P.double_beats(easy)
    assert all(b is not None for b in doubled.beat) and len(doubled) == 2 * len(easy) - 1
    assert P.snap(doubled, song)["snap_violations"] > base
    assert P.snap(halve(easy, 2), song)["snap_violations"] > base
    hard = stream(tier="hard")  # 1/4 rows
    assert P.snap(hard, song)["snap_violations"] == 0
    assert P.snap(P.double_beats(P.double_beats(hard)), song)["snap_violations"] > 0


def test_check_rate_corruptions_synthetic():
    n = stream()
    song = song_for(n)
    base = P.check_rates(n, song)
    assert set(base.values()) == {0.0}
    assert P.check_rates(corrupt.double(n, gap_ms=30), song)["check_rate_short_gap"] > 0
    assert P.check_rates(corrupt.double(n, gap_ms=0), song)["check_rate_lane_overlap"] > 0
    assert P.check_rates(corrupt.double(n), song)["check_rate_note_in_hold"] > 0


def _lane_moves(n, song):
    base = P.lane_patterns(n, song)
    assert P.lane_patterns(corrupt.mirror_lanes(n), song) == pytest.approx(base)
    folded = P.lane_patterns(P.fold_lanes(n, 1), song)
    assert folded["jack_rate"] > base["jack_rate"]
    assert folded["chord_share"] < base["chord_share"]
    assert P.lane_patterns(P.anchor_rows(n), song)["anchor_rate"] > base["anchor_rate"]
    half = P.lane_patterns(P.fold_lanes(n, n.n_lanes // 2), song)
    assert half["hand_balance"] < base["hand_balance"]
    assert P.lane_patterns(P.merge_rows(n, 2), song)["chord_share"] > base["chord_share"]


def test_lane_pattern_corruptions_synthetic():
    n = stream()
    _lane_moves(n, song_for(n))


def _density_moves(n, song, at_s):
    base = P.density(n, song)
    assert P.density(corrupt.double(n), song)["peak_nps"] > base["peak_nps"]
    assert P.density(corrupt.drop(n, 0.5), song)["peak_nps"] < base["peak_nps"]
    assert P.density(P.burst(n, at_s), song)["density_spike"] > base["density_spike"]


def test_density_corruptions_synthetic():
    n = stream(n_rows=240, step=Fraction(1, 2))  # 60 s of 1/2 rows
    _density_moves(n, song_for(n), at_s=20.0)


# ------------------------------------------------------------------------------------ #
# Corruptions: real charts
# ------------------------------------------------------------------------------------ #


def test_hard_limits_corruptions_real(sm_charts, bms_chart, ours_doc):
    for n, song in sm_charts[:3]:
        _hard_moves(n, song, bms_chart)
    n, song = _ours(ours_doc, "piano.expert")
    if n.holds.sum():
        _hard_moves(n, song)


def test_flam_corruptions_real(sm_charts, ours_doc):
    for n, song in sm_charts[:3]:
        base = P.flams(n, song)["flam_rate"]
        assert P.flams(P.split_chords(n, 10, keep_beats=False), song)["flam_rate"] > base
        assert P.flams(P.split_chords(n, 10), song)["flam_rate"] == base
        assert P.flams(P.jitter(n, 20, keep_beats=False), song)["flam_rate"] > base
        assert P.flams(corrupt.shift(n, 15), song)["flam_rate"] == base
    n, song = _ours(ours_doc, "expert")
    # The whole-song charts have 4 keys since C31; this part is about a chart without lanes.
    n = replace(n, lane=np.full(len(n), -1, dtype=np.int64), n_lanes=None)
    assert not P.has_lanes(n)
    base = P.flams(n, song)
    for gap, key in (
        (3, "flam_rate_1_5ms"),
        (7, "flam_rate_5_10ms"),
        (15, "flam_rate_10_20ms"),
        (30, "flam_rate_20_35ms"),
    ):
        assert P.flams(corrupt.double(n, gap_ms=gap), song)[key] > base[key]
    d, dsong = _ours(ours_doc, "drums.expert")
    assert P.flams(corrupt.shift(d, 60), dsong) == P.flams(d, dsong)
    d_base = P.flams(d, dsong)["flam_rate"]
    assert P.flams(P.split_chords(d, 10, keep_beats=False), dsong)["flam_rate"] > d_base
    assert P.flams(P.split_chords(d, 10), dsong)["flam_rate"] <= d_base


def test_gap_corruptions_real(sm_charts, ours_doc):
    for n, song in [*sm_charts[:3], _ours(ours_doc, "expert"), _ours(ours_doc, "piano.expert")]:
        base = P.gaps(n, song)["gap_violations_per_min"]
        assert P.gaps(corrupt.double(n, gap_ms=20), song)["gap_violations_per_min"] > base
        if n.holds.sum():
            assert P.gaps(P.cut_holds(n), song)["gap_violations_per_min"] > base


def test_snap_corruptions_real(sm_low, ours_doc):
    checked = 0
    for n, song in [*sm_low, _ours(ours_doc, "easy"), _ours(ours_doc, "normal")]:
        base = P.snap(n, song)["snap_violations"]
        dense = n
        for _ in range(3):  # a sparse easy chart (a note a bar) needs three halvings
            dense = P.double_beats(dense)
        assert P.snap(dense, song)["snap_violations"] > base
        checked += 1
    assert checked >= 2


def test_check_rate_corruptions_real(sm_charts, ours_doc):
    for n, song in [*sm_charts[:3], _ours(ours_doc, "piano.expert")]:
        base = P.check_rates(n, song)
        assert (
            P.check_rates(corrupt.double(n, gap_ms=30), song)["check_rate_short_gap"]
            > base["check_rate_short_gap"]
        )
        assert (
            P.check_rates(corrupt.double(n, gap_ms=0), song)["check_rate_lane_overlap"]
            > base["check_rate_lane_overlap"]
        )
        if n.holds.sum():
            assert (
                P.check_rates(corrupt.double(n), song)["check_rate_note_in_hold"]
                > base["check_rate_note_in_hold"]
            )


def test_lane_pattern_corruptions_real(sm_charts, ours_doc):
    _lane_moves(*sm_charts[0])
    _lane_moves(*_ours(ours_doc, "piano.expert"))


def test_density_corruptions_real(sm_charts, ours_doc):
    for n, song in [sm_charts[0], _ours(ours_doc, "expert"), _ours(ours_doc, "drums.expert")]:
        _density_moves(n, song, at_s=float(n.start[len(n) // 2]) / n.sample_rate - 4.0)
