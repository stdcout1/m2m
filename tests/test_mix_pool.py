"""split_v1 rule 7's pool options (0.13.0): `mix_pool` (`lattice` or `parts`) and
`mix_heuristic` (track C, docs/tracks/C.md "Version 8"). Fixture: test_split's song with the
drums as the lattice's events and the bass, vocals and guitar as split-only events (as on a real
song, where the lattice's own events are the drum transcriber's); some guitar notes off the
grid, some under the guitar's onset floor, some with a length."""

from __future__ import annotations

from fractions import Fraction

import numpy as np
import pytest

from m2m import split
from m2m.backends.select_split import DEFAULT_INSTRUMENT_HOLDS, SplitSelector
from m2m.pipeline import load_profile
from m2m.timebase import TempoMap, beat_to_fraction, fraction_to_beat
from m2m.validate import validate
from test_selection import SPB, SR, tempo_map
from test_split import events_with_guitar, run_split, split_doc

MS = SR // 1000
FLOOR = 0.65
PARAMS = {"instrument_holds": {**DEFAULT_INSTRUMENT_HOLDS, "guitar": {"min_confidence": FLOOR}}}


def layers() -> tuple[list[dict], list[dict]]:
    """(the lattice's events: drums; split-only events: bass, vocals, guitar)."""
    tm = TempoMap(tempo_map()["anchors"])
    drums, parts = [], []
    for e in events_with_guitar():
        if e["stem"] == "drums":
            drums.append(e)
            continue
        if e["stem"] == "guitar":
            k = int(e["id"][-1]) + 8 * int(e["id"][1:3])
            if k % 5 == 1:  # late, off the grid (a part's late onset)
                d = 20 * MS
                e = {**e, "sample": e["sample"] + d, "residual_samples": d, "on_grid": False}
            elif k % 7 == 2:  # under the guitar's onset floor
                e = {**e, "confidence": 0.6}
            elif k % 3 == 0:  # a note with a length
                end = beat_to_fraction(e["beat"]) + 1
                e = {**e, "end_beat": fraction_to_beat(end), "duration_samples": SPB}
            assert tm.grid_sample(beat_to_fraction(e["beat"])) <= e["sample"]
        parts.append(e)
    return drums, parts


def _run(tmp_path, name, **params):
    drums, parts = layers()
    return run_split(tmp_path / name, drums, {**PARAMS, **params}, split_events=parts)


def _whole(charts):
    return {c["id"]: c for c in charts if split.chart_instrument(c) == split.MIX}


def _parts(charts):
    return {c["id"]: c for c in charts if split.chart_instrument(c) != split.MIX}


def _named(chart):
    return {i for n in chart["notes"] for i in (n["event"], *n.get("merged_events", []))}


@pytest.fixture(scope="module")
def runs(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("mix_pool")
    return {
        "default": _run(tmp, "default"),
        "lattice": _run(tmp, "lattice", mix_pool="lattice", mix_heuristic={}),
        "parts": _run(tmp, "parts", mix_pool="parts"),
    }


def test_the_default_pool_is_the_lattice(runs):
    """`mix_pool: lattice` and an empty `mix_heuristic` are rule 7 as before: the same charts."""
    assert SplitSelector.defaults["mix_pool"] == "lattice"
    assert SplitSelector.defaults["mix_heuristic"] == {}
    assert runs["lattice"][0] == runs["default"][0]
    whole = _whole(runs["default"][0])
    drums = {e["id"] for e in layers()[0]}
    assert all(_named(c) <= drums for c in whole.values())
    assert "mix_pool" not in runs["default"][2]


def test_parts_adds_the_parts_events_on_the_grid_as_taps(runs):
    """With `parts`, the whole-song pool takes each part's split-only events that the part's
    own charts could choose and that sit on the grid; they are taps, on the grid time basis,
    and the parts' charts do not change."""
    drums, parts = layers()
    by_id = {e["id"]: e for e in [*drums, *parts]}
    charts, inp, report = runs["parts"]
    base = _whole(runs["default"][0])
    whole = _whole(charts)
    assert whole.keys() == base.keys()
    allowed = {
        e["id"]
        for e in parts
        if e["on_grid"] and e["confidence"] >= (FLOOR if e["stem"] == "guitar" else 0.5)
    }
    named = set().union(*(_named(c) for c in whole.values()))
    assert named <= {e["id"] for e in drums} | allowed
    assert named & allowed  # the parts' events are there
    # the off-grid and under-the-floor guitar onsets never are
    assert not named & {e["id"] for e in parts if not e["on_grid"]}
    assert not named & {e["id"] for e in parts if e["confidence"] < FLOOR}
    for tier, c in whole.items():
        assert c["time_basis"] == "grid" and c["selector"] == "select.heuristic_v1"
        positions = {n["event"] for n in c["notes"]}
        assert len(positions) >= len({n["event"] for n in base[tier]["notes"]})
        for n in c["notes"]:  # a part's event is a tap: only the lattice's kicks hold
            if n["type"] == "hold":
                assert by_id[n["event"]]["stem"] == "drums"
    lengths = {e["id"] for e in parts if "end_beat" in e and e["id"] in allowed}
    assert lengths & named  # a part's note with a length is in the pool, as a tap
    expert = whole["expert"]
    assert len({n["event"] for n in expert["notes"]}) > len(
        {n["event"] for n in base["expert"]["notes"]}
    )
    assert _parts(charts) == _parts(runs["default"][0])
    row = report["mix_pool"]
    assert row["pool"] == "parts" and row["positions_without_a_lattice_event"] > 0
    assert set(row["events_from_parts"]) >= {"bass", "vocals", "guitar"}
    assert row["events_from_parts"]["guitar"] == len(
        {i for i in allowed if by_id[i]["stem"] == "guitar"}
    )
    assert validate(split_doc(charts, inp), strict=True) == []


def test_parts_leaves_out_what_the_onset_gap_leaves_out(tmp_path):
    """A part's onset that its onset gap leaves out is not a whole-song candidate either (any
    grid level admitted, so only the gap decides)."""
    drums, parts = layers()
    tm = TempoMap(tempo_map()["anchors"])
    near = []
    for e in parts:  # a second guitar onset 1/16 beat (31.25 ms) later, on the grid
        if e["stem"] == "guitar" and e["on_grid"] and e["confidence"] >= FLOOR:
            b = beat_to_fraction(e["beat"]) + Fraction(1, 16)
            s = tm.grid_sample(b)
            near.append(
                {
                    **e,
                    "id": e["id"] + "n",
                    "sample": s,
                    "raw_sample": s,
                    "beat": fraction_to_beat(b),
                    "snap_divisor": 16,
                    "confidence": 0.7,
                }
            )
    every = sorted([*parts, *near], key=lambda e: (e["sample"], e["id"]))
    ids = {e["id"] for e in near}

    def named(**params):
        charts, _, _ = run_split(
            tmp_path / str(len(params)),
            drums,
            {**PARAMS, "mix_pool": "parts", "mix_pool_divisors": None, **params},
            split_events=every,
        )
        return set().union(*(_named(c) for c in _whole(charts).values()))

    assert named() & ids
    assert not named(onset_gap_ms={"guitar": 35}, onset_gap_keep="confidence") & ids


def test_mix_pool_divisors_limit_the_grid_levels(runs, tmp_path):
    """`mix_pool_divisors` lets a part's event join only on those grid levels (its beat's
    denominator): with [1], only the parts' events on beats."""
    assert SplitSelector.defaults["mix_pool_divisors"] == [1, 2]
    drums, parts = layers()
    by_id = {e["id"]: e for e in parts}
    charts, _, report = _run(tmp_path, "beats", mix_pool="parts", mix_pool_divisors=[1])
    named = set().union(*(_named(c) for c in _whole(charts).values()))
    joined = named & by_id.keys()
    assert joined
    assert {beat_to_fraction(by_id[i]["beat"]).denominator for i in joined} == {1}
    every = set().union(*(_named(c) for c in _whole(runs["parts"][0]).values())) & by_id.keys()
    assert {beat_to_fraction(by_id[i]["beat"]).denominator for i in every} > {1}
    n = sum(report["mix_pool"]["events_from_parts"].values())
    assert n < sum(runs["parts"][2]["mix_pool"]["events_from_parts"].values())


def test_mix_pool_divisors_per_part(runs, tmp_path):
    """`mix_pool_divisors` per part (0.13.2): a dict gives each named part its levels and the
    rest `default` ([1, 2] without one); an empty list leaves a part out; naming every part
    with the list of before gives the charts of before."""
    drums, parts = layers()
    by_id = {e["id"]: e for e in parts}

    def joined(charts):
        return set().union(*(_named(c) for c in _whole(charts).values())) & by_id.keys()

    every = {"bass": [1, 2], "vocals": [1, 2], "guitar": [1, 2]}
    same, _, _ = _run(tmp_path, "same", mix_pool="parts", mix_pool_divisors=every)
    assert same == runs["parts"][0]
    charts, _, report = _run(
        tmp_path, "bass_beats", mix_pool="parts", mix_pool_divisors={"bass": [1], "guitar": []}
    )
    got = joined(charts)
    stems = {by_id[i]["stem"] for i in got}
    assert "guitar" not in stems and report["mix_pool"]["events_from_parts"]["guitar"] == 0
    assert {
        beat_to_fraction(by_id[i]["beat"]).denominator for i in got if by_id[i]["stem"] == "bass"
    } == {1}
    vocals = {
        beat_to_fraction(by_id[i]["beat"]).denominator for i in got if by_id[i]["stem"] == "vocals"
    }
    assert vocals and vocals <= {1, 2}
    base = {k: v for k, v in report["mix_pool"]["events_from_parts"].items()}
    _, _, rep2 = _run(
        tmp_path,
        "default_key",
        mix_pool="parts",
        mix_pool_divisors={"default": [1], "vocals": [1, 2]},
    )
    assert rep2["mix_pool"]["events_from_parts"]["vocals"] == base["vocals"]
    assert rep2["mix_pool"]["events_from_parts"]["guitar"] > 0


def _beats(chart, by_id):
    return {beat_to_fraction(by_id[n["event"]]["beat"]) for n in chart["notes"]}


def _eighths(evs, stem):
    return {
        beat_to_fraction(e["beat"])
        for e in evs
        if e["stem"] == stem and beat_to_fraction(e["beat"]).denominator == 2
    }


def test_offbeat_max_keeps_a_sparse_parts_8ths(runs, tmp_path):
    """`mix_pool_offbeat_max` (0.14.0): a part whose candidates between beats number more than
    that share of the song's beats joins on beats alone; under it the charts are those without
    the setting. The report gives the test."""
    assert SplitSelector.defaults["mix_pool_offbeat_max"] == {}
    drums, parts = layers()
    by_id = {e["id"]: e for e in [*drums, *parts]}
    base = dict(mix_pool="parts", mix_pool_divisors=[1, 2])
    kept, _, rep = _run(tmp_path, "kept", **base, mix_pool_offbeat_max={"bass": 0.6})
    assert kept == runs["parts"][0]
    test = rep["mix_pool"]["offbeat"]["bass"]
    assert test["between_beats"] == 32 and not test["beats_only"]
    assert 0.4 < test["per_beat"] < 0.6 and test["max"] == 0.6
    charts, _, rep = _run(tmp_path, "beats", **base, mix_pool_offbeat_max={"bass": 0.4})
    assert rep["mix_pool"]["offbeat"]["bass"]["beats_only"]
    bass = {e["id"] for e in parts if e["stem"] == "bass"}
    named = set().union(*(_named(c) for c in _whole(charts).values())) & bass
    assert named and {beat_to_fraction(by_id[i]["beat"]).denominator for i in named} == {1}
    assert rep["mix_pool"]["events_from_parts"]["bass"] == 32
    assert _parts(charts) == _parts(runs["default"][0])


def test_offbeat_tiers_take_a_sparse_parts_8ths(tmp_path):
    """`mix_pool_offbeat_tiers` (0.14.0): only those whole-song tiers take a position that a
    kept part's 8ths alone offer; the others rank a position by its other events."""
    drums, parts = layers()
    alone = _eighths(parts, "bass")  # the bass's 8ths, with nothing else on them

    def free(e):
        return e["stem"] == "bass" or beat_to_fraction(e["beat"]) not in alone

    drums, parts = [e for e in drums if free(e)], [e for e in parts if free(e)]
    by_id = {e["id"]: e for e in [*drums, *parts]}
    params = {**PARAMS, "mix_pool": "parts", "mix_pool_offbeat_max": {"bass": 0.6}}

    def run(name, **over):
        return _whole(run_split(tmp_path / name, drums, {**params, **over}, split_events=parts)[0])

    whole, before = run("expert_only", mix_pool_offbeat_tiers=["expert"]), run("every")
    assert whole["expert"] == before["expert"]
    assert _beats(before["hard"], by_id) & alone  # without it, hard takes some
    for tier in ("easy", "normal", "hard"):
        assert not _beats(whole[tier], by_id) & alone, tier


def test_tier_confidence_floors_the_positions_only_the_parts_offer(runs, tmp_path):
    """`mix_pool_tier_confidence` (0.14.0): a whole-song tier named takes a position with no
    lattice event only when a part's event there is at least that confident; the tiers above
    it are unchanged."""
    assert SplitSelector.defaults["mix_pool_tier_confidence"] == {}
    drums, parts = layers()
    by_id = {e["id"]: e for e in [*drums, *parts]}
    lattice = {beat_to_fraction(e["beat"]) for e in drums}
    before = _whole(runs["parts"][0])
    assert _beats(before["normal"], by_id) - lattice
    floor = {"easy": 1.01, "normal": 1.01}
    charts, _, rep = _run(tmp_path, "floor", mix_pool="parts", mix_pool_tier_confidence=floor)
    whole = _whole(charts)
    for tier in ("easy", "normal"):
        assert _beats(whole[tier], by_id) <= lattice, tier
    for tier in ("hard", "expert"):
        assert whole[tier] == before[tier], tier
    assert rep["mix_pool"]["tier_confidence"] == floor
    # 0.9 lets the confident guitar onsets (0.9) stay where the drums are not
    charts, _, _ = _run(
        tmp_path, "floor09", mix_pool="parts", mix_pool_tier_confidence={"normal": 0.9}
    )
    got = {
        by_id[n["event"]]["stem"]
        for n in _whole(charts)["normal"]["notes"]
        if beat_to_fraction(by_id[n["event"]]["beat"]) not in lattice
    }
    assert got and all(
        by_id[i]["confidence"] >= 0.9
        for n in _whole(charts)["normal"]["notes"]
        for i in [n["event"]]
        if beat_to_fraction(by_id[i]["beat"]) not in lattice
    )


def test_gap_grid_lets_a_group_kept_off_the_grid_join(tmp_path):
    """`mix_pool_gap_grid` (0.14.0): a close group whose kept onset is off the grid joins the
    whole-song pool through its most confident on-grid member; without it the group is not
    there. The parts' charts do not change."""
    drums, parts = layers()
    tm = TempoMap(tempo_map()["anchors"])
    near = []
    for e in parts:  # an on-grid onset 20 ms before each late guitar onset, less confident
        if e["stem"] == "guitar" and not e["on_grid"] and e["confidence"] >= FLOOR:
            s = tm.grid_sample(beat_to_fraction(e["beat"]))
            near.append(
                {**e, "id": e["id"] + "g", "sample": s, "raw_sample": s, "residual_samples": 0}
                | {"on_grid": True, "confidence": 0.7}
            )
    assert near
    every = sorted([*parts, *near], key=lambda e: (e["sample"], e["id"]))
    ids = {e["id"] for e in near}
    gap = dict(
        mix_pool="parts",
        time_basis="measured",
        off_grid=["guitar"],
        onset_gap_ms={"guitar": 35},
        onset_gap_keep="confidence",
    )

    def run(name, **params):
        charts, _, _ = run_split(
            tmp_path / name, drums, {**PARAMS, **gap, **params}, split_events=every
        )
        return charts, set().union(*(_named(c) for c in _whole(charts).values()))

    without, named = run("without")
    assert not named & ids
    charts, named = run("with", mix_pool_gap_grid=True)
    assert named & ids
    assert _parts(charts) == _parts(without)


def test_fill_takes_the_tier_above_in_long_stretches(tmp_path):
    """`mix_pool_fill` (0.15.1; heuristic_v1 1.6.1 `part_fill`): where only the parts play and
    the floors leave easy and normal empty, each tier takes the tier above's positions until no
    stretch without a note is longer than its `gap_s`; a position only the parts offer only on
    a beat and at `min_confidence`. It only adds positions of the tier above, so the tiers stay
    subsets; hard, expert and the parts' charts do not change, and no time moves."""
    assert SplitSelector.defaults["mix_pool_fill"] == {}
    drums, parts = layers()
    drums = [e for e in drums if not 16 <= beat_to_fraction(e["beat"]) < 32]  # parts alone
    by_id = {e["id"]: e for e in [*drums, *parts]}
    lattice = {beat_to_fraction(e["beat"]) for e in drums}
    tm = TempoMap(tempo_map()["anchors"])
    floors = {"easy": 1.01, "normal": 1.01}

    def run(name, **over):
        params = {**PARAMS, "mix_pool": "parts", "mix_pool_tier_confidence": floors, **over}
        return run_split(tmp_path / name, drums, params, split_events=parts)[0]

    def hole(chart):
        return {b for b in _beats(chart, by_id) if 16 <= b < 32}

    before = run("floors")
    gaps = {"easy": 2.0, "normal": 1.5}
    after = run("fill", mix_pool_fill={t: {"gap_s": g} for t, g in gaps.items()})
    wb, wa = _whole(before), _whole(after)
    for tier in ("hard", "expert"):
        assert wa[tier] == wb[tier], tier
    assert _parts(after) == _parts(before)
    assert _beats(wa["easy"], by_id) <= _beats(wa["normal"], by_id) <= _beats(wa["hard"], by_id)
    for tier, g in gaps.items():
        got, old = _beats(wa[tier], by_id), _beats(wb[tier], by_id)
        assert old <= got and not hole(wb[tier]) and hole(wa[tier]), tier
        assert {b.denominator for b in got - old - lattice} == {1}, tier
        times = sorted(tm.grid_sample(b) for b in got if 15 <= b <= 32)
        assert max(np.diff(times)) <= g * SR, tier
        for n in wa[tier]["notes"]:  # every note an event's own position
            e = by_id[n["event"]]
            assert e["sample"] == tm.grid_sample(beat_to_fraction(e["beat"]))
    # a position only the parts offer needs `min_confidence`: here none qualifies
    strict = run(
        "strict", mix_pool_fill={t: {"gap_s": g, "min_confidence": 1.01} for t, g in gaps.items()}
    )
    assert all(not hole(_whole(strict)[t]) for t in gaps)


def test_the_fill_can_take_lattice_positions_only(tmp_path):
    """heuristic_v1 1.7.0 (split_v1 0.15.2): with `parts: false` the fill takes no position
    only the parts offer, so where only the parts play easy and normal stay empty, and the
    lattice positions it adds elsewhere are the plain fill's. With `slot_residual_ms` a
    position needs an event measured that close to its grid time: every event 8 ms late, 6 ms
    keeps them all out and 10 ms lets them in (C33: pool A's stray notes were parts-only)."""
    drums, parts = layers()
    drums = [e for e in drums if not 16 <= beat_to_fraction(e["beat"]) < 32]  # parts alone
    lattice = {beat_to_fraction(e["beat"]) for e in drums}
    floors = {"easy": 1.01, "normal": 1.01}
    gaps = {"easy": 0.3, "normal": 0.3}

    def run(name, drums, others, **fill):
        params = {
            **PARAMS,
            "mix_pool": "parts",
            "mix_pool_tier_confidence": floors,
            "mix_pool_fill": {t: {"gap_s": g, **fill} for t, g in gaps.items()} if fill else {},
        }
        by_id = {e["id"]: e for e in [*drums, *others]}
        return _whole(run_split(tmp_path / name, drums, params, split_events=others)[0]), by_id

    before, by_id = run("floors", drums, parts)
    plain, _ = run("fill", drums, parts, min_confidence=0.0)
    only, _ = run("lattice", drums, parts, min_confidence=0.0, parts=False)
    for tier in ("hard", "expert"):
        assert only[tier] == before[tier], tier
    for tier in gaps:
        old = _beats(before[tier], by_id)
        add, add_plain = _beats(only[tier], by_id) - old, _beats(plain[tier], by_id) - old
        assert add <= lattice and add == add_plain & lattice, tier
        assert add_plain - lattice, tier  # the plain fill does take parts-only positions
        assert not {b for b in _beats(only[tier], by_id) if 16 <= b < 32}, tier
    assert _beats(only["easy"], by_id) - _beats(before["easy"], by_id)

    def late(events):
        d = 8 * MS
        return [
            {**e, "sample": e["sample"] + d, "residual_samples": e.get("residual_samples", 0) + d}
            for e in events
        ]

    d8, p8 = late(drums), late(parts)
    base, by8 = run("late", d8, p8)
    for limit, adds in ((6, False), (10, True)):
        got, _ = run(f"late{limit}", d8, p8, parts=False, slot_residual_ms=limit)
        assert bool(_beats(got["easy"], by8) - _beats(base["easy"], by8)) is adds, limit


def test_the_fill_splits_its_stretch():
    """heuristic_v1 1.6.1: `part_fill` takes the best-ranked slot of the stretch's middle half,
    or with none there the one nearest its middle, not the best-ranked anywhere: 1.6.0 walked
    along the stretch's best-ranked end, four notes in a 2.4 s hole where two would do."""
    from m2m.backends.select_heuristic import Slot, _middle

    def slot(x):
        return Slot(beat=Fraction(x), sample=x * 1000, events=[])

    inside = [slot(x) for x in (1, 4, 5, 6, 9)]

    def rank(s):
        return s.sample

    # the stretch (0, 10000): the middle half is 2500..7500, the best-ranked there is 6
    assert _middle(inside, 0, 10000, rank).sample == 6000
    # none in the middle half: the nearest the middle, whatever its rank; the earlier of two
    assert _middle([slot(1), slot(8)], 0, 10000, rank).sample == 8000
    assert _middle([slot(1), slot(9)], 0, 10000, rank).sample == 1000


def test_mix_heuristic_changes_the_whole_song_charts_only(runs, tmp_path):
    """`mix_heuristic` goes over `heuristic` for the whole-song charts alone: a floor above
    every event's confidence empties them; the parts' charts stay; provenance records it."""
    charts, _, _ = _run(tmp_path, "floor", mix_heuristic={"min_confidence": 0.95})
    assert all(not c["notes"] for c in _whole(charts).values())
    assert _parts(charts) == _parts(runs["default"][0])
    b = SplitSelector({**PARAMS, "mix_heuristic": {"min_confidence": 0.95}})
    (mix,) = b.inner_backends()
    assert mix.params["min_confidence"] == 0.95
    assert SplitSelector(PARAMS).inner_backends()[0].params == b._inner().params


def test_mix_pool_is_lattice_or_parts(tmp_path):
    with pytest.raises(ValueError, match="mix_pool"):
        _run(tmp_path, "bad", mix_pool="stems")


# split's trim (C30 part 2, 2026-12-13) and its fill (C33, 2026-12-18): the profiles keeping an
# older pool take neither
TRIM = (
    "mix_pool_offbeat_max",
    "mix_pool_offbeat_tiers",
    "mix_pool_gap_grid",
    "mix_pool_tier_confidence",
    "mix_pool_fill",
)


def _untrimmed(s: dict) -> dict:
    return {k: v for k, v in s.items() if k not in TRIM}


@pytest.mark.parametrize(
    "name,over,trimmed",
    [
        ("split_mix_parts", {"mix_pool_divisors": [1, 2]}, False),
        ("split_pool_bass_beats", {"mix_pool_divisors": {"bass": [1], "default": [1, 2]}}, False),
        ("split_mix_parts16", {"mix_pool_divisors": {"bass": [1, 2], "default": [1, 2, 4]}}, True),
        ("split_mix_floor03", {"mix_heuristic": {"min_confidence": 0.3}}, True),
        (
            "split_pool_fill",
            {
                "mix_pool_fill": {
                    "easy": {"gap_s": 1.0, "min_confidence": 0.65, "max_residual_ms": 6},
                    "normal": {"gap_s": 0.75, "min_confidence": 0.65, "max_residual_ms": 6},
                }
            },
            True,
        ),
    ],
)
def test_the_pool_profiles_are_split_with_their_option(name, over, trimmed):
    """Each pool profile is split with its option, over split's trim (C30 part 2) and fill (C33)
    or without them: split_mix_parts is track H's `win_mix`, split_pool_bass_beats the pool of
    2026-12-12, split_pool_fill C32's first fill (easy and normal fill their long stretches,
    from positions only the parts offer too)."""
    s = load_profile("split").select.params
    assert "mix_heuristic" not in s
    assert load_profile(name).select.params == {**(s if trimmed else _untrimmed(s)), **over}


def test_split_fills_easy_and_normal_at_lattice_positions():
    """Since 2026-12-18 split, and so the default, fills easy and normal's long stretches from
    the tier above at lattice positions measured within 6 ms of their grid time (C33,
    docs/tracks/C.md "Version 16"; its confirmatory run on pool B passed the rule fixed in
    docs/DECISIONS.md). split_no_fill keeps the charts of before; split_pool_fill_lattice,
    which this was, is gone."""
    s = load_profile("split").select.params
    assert s["mix_pool_fill"] == {
        t: {
            "gap_s": g,
            "min_confidence": 0.65,
            "max_residual_ms": 6,
            "parts": False,
            "slot_residual_ms": 6,
        }
        for t, g in (("easy", 1.0), ("normal", 0.75))
    }
    d = load_profile("split_wide_pool").select.params
    assert d["mix_pool_fill"] == s["mix_pool_fill"]
    before = load_profile("split_no_fill").select.params
    assert before == {k: v for k, v in s.items() if k != "mix_pool_fill"}
    with pytest.raises(FileNotFoundError):
        load_profile("split_pool_fill_lattice")


def _split_part(profile):
    """A profile's selector parameters without split_wide_pool's own change (2026-12-23)."""
    return {k: v for k, v in profile.select.params.items() if k != "mix_heuristic"}


def test_the_default_keeps_split_wide_pools_analysis():
    """Since 2026-12-23 (the human: "split wide pool is fine"; docs/accuracy.md); learned_select
    then took over its selection (tests/test_learned_select.py)."""
    d, w = load_profile("default"), load_profile("split_wide_pool")
    assert (d.events, d.lattice) == (w.events, w.lattice)
    assert "mix_heuristic" not in load_profile("split").select.params


def test_the_default_pool_takes_the_parts():
    """Since 2026-12-12 split, and so the default, lets the charted parts' onsets on beats and
    8ths join the whole-song pool (the human, on clips 5 to 7: "make it the default", then "All
    tiers now, trim later"; track H's `mix_b_beats`, C30). Since 2026-12-13 it is trimmed (C30
    part 2, split_pool_sparse; the human on clip 5: "Fix it but dont comprimise the others";
    track H's confirmatory run, H14): the bass's 8ths only where the bass has at most 0.1 per
    beat, in hard and expert; onset groups kept off the grid through their on-grid onset;
    confidence floors 0.9 and 0.8 in easy and normal at positions only the parts offer.
    split_pool_bass_beats keeps the pool of 2026-12-12, split_lattice_pool the pool of before,
    split_mix_parts (`win_mix`) every bass 8th; split_mix_bass_beats and split_pool_sparse are
    gone. The whole-song-only profile is heuristic_v1 alone, with no parts to pool."""
    from m2m import cli
    from m2m.stages import make_backend

    s = load_profile("split").select.params
    assert s["mix_pool"] == "parts"
    b = make_backend("select", "split_v1", s).params
    assert b["mix_pool_divisors"] == [1, 2]
    assert b["mix_pool_offbeat_max"] == {"bass": 0.1}
    assert b["mix_pool_offbeat_tiers"] == ["hard", "expert"]
    assert b["mix_pool_gap_grid"] is True
    assert b["mix_pool_tier_confidence"] == {"easy": 0.9, "normal": 0.8}
    assert b["mix_heuristic"] == {}
    assert _split_part(load_profile("split_wide_pool")) == s
    lattice = load_profile("split_lattice_pool").select.params
    assert lattice == {
        k: v for k, v in _untrimmed(s).items() if k not in ("mix_pool", "mix_pool_divisors")
    }
    assert make_backend("select", "split_v1", lattice).params["mix_pool"] == "lattice"
    for gone in ("split_mix_bass_beats", "split_pool_sparse"):
        with pytest.raises(FileNotFoundError):
            load_profile(gone)
    whole = load_profile(cli.WHOLE_SONG_PROFILE).select
    assert whole.backend == "heuristic_v1" and "mix_pool" not in whole.params


def test_split_wide_pool_changes_the_whole_song_selector_alone():
    """docs/accuracy.md: split_wide_pool is split with `mix_heuristic`, whose tiers are split's
    with a 35 ms gap."""
    s = load_profile("split").select.params
    w = load_profile("split_wide_pool").select.params
    assert {k: v for k, v in w.items() if k != "mix_heuristic"} == s
    m = w["mix_heuristic"]
    assert m["tiers"] == [{**t, "min_gap_ms": 35} for t in s["heuristic"]["tiers"]]
    assert m["min_confidence"] == 0.25
    assert m["unsure_residual"] == {"confidence": 0.5, "max_residual_ms": 6}
