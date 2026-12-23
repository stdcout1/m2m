"""split_v1 rule 11 (`ride_lane`): the ride on the hi-hat's lane, a crash on the cymbal's.

The human, on track E's Dream On clip (2026-12-11): "Long notes, ride stays": a crash of a
ridden pattern holds to the next crash and the ride taps under it stay taps. On a keyboard a
tap cannot sit on a lane being held, so the ride moves to the hi-hat's lane. Track E's E20
names each cymbal hit a crash or a ride: the class stays `cymbal`, with a field `cymbal`, or
for now a map in the lattice stats (m2m.split.cymbal_labels).
"""

from __future__ import annotations

import copy
import json
from collections import Counter
from fractions import Fraction

import pytest

from m2m import split
from m2m.backends.select_split import SplitSelector
from m2m.beatmap.export import ExportOptions, build_maps
from m2m.timebase import TempoMap, beat_to_fraction, fraction_to_beat
from m2m.validate import validate
from test_selection import SPB, tempo_map
from test_split import run_split, split_doc

TIERS = ("easy", "normal", "hard", "expert")


def ridden_events(field: bool = True) -> tuple[list[dict], dict[str, str]]:
    """64 beats of a ridden crash (Dream On's pattern): kick on 1 and 3, snare on 2 and 4, a
    crash on 1 and 3 ringing to the next crash (2 beats), the ride on every other eighth, the
    hi-hat pedal on 2 and 4 with the ride. Returns the events (the E20 field on the cymbal
    hits when `field`) and the names by event id (the lattice-stats stub)."""
    tm = TempoMap(tempo_map()["anchors"])
    events, kinds = [], {}

    def add(i, beat, cls, strength, dur=None, kind=None):
        beat = Fraction(beat)
        s = tm.grid_sample(beat)
        e = {
            "id": i,
            "sample": s,
            "raw_sample": s,
            "beat": fraction_to_beat(beat),
            "snap_divisor": beat.denominator,
            "residual_samples": 0,
            "on_grid": True,
            "stem": "drums",
            "class": cls,
            "strength": strength,
            "confidence": 0.9,
            "timing_confidence": 0.8,
            "timing_source": "detector",
            "source": "events.test",
        }
        if dur is not None:
            e["duration_samples"] = int(dur * SPB)
            e["end_beat"] = fraction_to_beat(beat + dur)
        if kind is not None:
            kinds[i] = kind
            if field:
                e["cymbal"] = kind
        events.append(e)

    for bar in range(16):
        b0 = 4 * bar
        for k in range(4):
            b = b0 + k
            if k % 2 == 0:
                add(f"k{b:03d}", b, "kick", 0.8)
                add(f"c{b:03d}", b, "cymbal", 0.9, Fraction(2), "crash")
            else:
                add(f"s{b:03d}", b, "snare", 0.8)
                add(f"r{b:03d}", b, "cymbal", 0.5, kind="ride")
                add(f"h{b:03d}", b, "hihat", 0.3)
            add(f"r{b:03d}h", b + Fraction(1, 2), "cymbal", 0.5, kind="ride")
    events.sort(key=lambda e: (e["sample"], e["id"]))
    return events, kinds


def drums_params(**kw) -> dict:
    """The default profile's selection (`split`: crash holds on the drums chart), drums only."""
    from m2m.pipeline import load_profile

    base = copy.deepcopy(load_profile("split").select.params)
    return {**base, "instruments": ["drums"], "mix_charts": False, **kw}


def drum_charts(charts: list[dict]) -> dict[str, dict]:
    return {c["id"]: c for c in charts if split.chart_instrument(c) == "drums"}


def same_lane_overlaps(chart: dict, by_id: dict) -> int:
    """Notes that start strictly inside a hold on their own lane."""
    holds = [
        (n["lane"], beat_to_fraction(by_id[n["event"]]["beat"]), beat_to_fraction(n["end_beat"]))
        for n in chart["notes"]
        if n["type"] == "hold"
    ]
    return sum(
        1
        for n in chart["notes"]
        for lane, a, b in holds
        if n["lane"] == lane and a < beat_to_fraction(by_id[n["event"]]["beat"]) < b
    )


def under_crash(chart: dict, by_id: dict, kind_of) -> int:
    """Ride notes that start inside a crash's hold (on any lane)."""
    holds = [
        (beat_to_fraction(by_id[n["event"]]["beat"]), beat_to_fraction(n["end_beat"]))
        for n in chart["notes"]
        if n["type"] == "hold" and kind_of(n["event"]) == "crash"
    ]
    return sum(
        1
        for n in chart["notes"]
        if kind_of(n["event"]) == "ride"
        and any(a < beat_to_fraction(by_id[n["event"]]["beat"]) < b for a, b in holds)
    )


# -- the shared helpers ----------------------------------------------------------------------- #


def test_kit_pieces_and_lanes():
    crash = {"class": "cymbal", "cymbal": "crash"}
    ride = {"class": "cymbal", "cymbal": "ride"}
    unnamed = {"class": "cymbal"}
    assert [split.cymbal_kind(e) for e in (crash, ride, unnamed)] == ["crash", "ride", None]
    assert split.cymbal_kind({"class": "hihat", "cymbal": "ride"}) is None
    assert split.drum_piece(ride) == "ride" and split.drum_piece(ride, ride=False) == "cymbal"
    assert split.drum_piece(crash) == split.drum_piece(unnamed) == "cymbal"
    assert split.drum_lane(ride, ride=True) == split.DRUM_LANES["hihat"]
    assert split.drum_lane(ride) == split.drum_lane(crash, True) == split.DRUM_LANES["cymbal"]
    assert split.drum_lane({"class": "note"}, True) is None
    assert split.kit_lanes(False) == split.DRUM_LANES
    assert split.kit_lanes(True) == {**split.DRUM_LANES, "ride": 2}


def test_labels_come_from_the_lattice_stats_onto_copies(tmp_path):
    events, kinds = ridden_events(field=False)
    assert split.cymbal_labels(tmp_path) == {}
    (tmp_path / "35_lattice").mkdir()
    stats = {"ring": {"cymbal": {**kinds, "x": "bell"}}}
    (tmp_path / "35_lattice" / "lattice.json").write_text(json.dumps(stats))
    labels = split.cymbal_labels(tmp_path)
    assert labels == kinds  # "bell" is no kind
    out = split.with_cymbal_kinds(events, labels)
    assert all("cymbal" not in e for e in events)  # the lattice's events are untouched
    assert Counter(split.cymbal_kind(e) for e in out) == Counter(kinds.values()) + Counter(
        {None: len(events) - len(kinds)}
    )


# -- the drums chart ------------------------------------------------------------------------ #


@pytest.fixture(scope="module")
def ridden(tmp_path_factory):
    events, _kinds = ridden_events()
    out = {}
    for name, ride in (("off", False), ("on", True)):
        charts, inp, _ = run_split(
            tmp_path_factory.mktemp(name), events, drums_params(ride_lane=ride)
        )
        out[name] = drum_charts(charts)
    return events, out


def test_crash_holds_over_ride_taps_on_two_lanes(ridden):
    events, out = ridden
    by_id = {e["id"]: e for e in events}

    def kind(i):
        return split.cymbal_kind(by_id[i])

    for tier in TIERS:
        on, off = out["on"][f"drums.{tier}"], out["off"][f"drums.{tier}"]
        for c in (on, off):
            assert same_lane_overlaps(c, by_id) == 0
        for n in on["notes"]:
            e = by_id[n["event"]]
            if kind(n["event"]) == "ride":
                assert n["lane"] == split.DRUM_LANES["hihat"] and n["type"] == "tap"
            if kind(n["event"]) == "crash":
                assert n["lane"] == split.DRUM_LANES["cymbal"]
            if e["class"] == "hihat":
                assert n["lane"] == split.DRUM_LANES["hihat"]
        assert on["stats"]["lanes"]["map"] == split.kit_lanes(True)
        assert off["stats"]["lanes"]["map"] == split.DRUM_LANES
    expert_on, expert_off = out["on"]["drums.expert"], out["off"]["drums.expert"]
    crash_holds = [
        n for n in expert_on["notes"] if n["type"] == "hold" and kind(n["event"]) == "crash"
    ]
    assert len(crash_holds) >= 16
    # The ride stays under the crash: before, the crash's hold took its lane's taps in.
    assert under_crash(expert_on, by_id, kind) >= 16
    assert under_crash(expert_off, by_id, kind) == 0


def test_easy_changes_only_lanes(ridden):
    """Easy has no second lane under a hold (hold_overlap none): a ride cannot stay under a
    crash's hold there, so the option moves the ride's lane and nothing else in easy."""
    events, out = ridden
    by_id = {e["id"]: e for e in events}
    on, off = out["on"]["drums.easy"], out["off"]["drums.easy"]

    def plan(c):
        return [
            (n["event"], n["type"], n.get("end_beat"), sorted(n.get("merged_events", [])))
            for n in c["notes"]
        ]

    assert plan(on) == plan(off)
    assert any(n["type"] == "hold" for n in on["notes"])
    for a, b in zip(on["notes"], off["notes"], strict=True):
        if split.cymbal_kind(by_id[a["event"]]) == "ride":
            assert (a["lane"], b["lane"]) == (split.DRUM_LANES["hihat"], split.DRUM_LANES["cymbal"])
        else:
            assert a["lane"] == b["lane"]


def test_a_hihat_and_a_ride_together_are_one_note(ridden):
    events, out = ridden
    by_id = {e["id"]: e for e in events}
    expert = out["on"]["drums.expert"]
    pairs = 0
    for n in expert["notes"]:
        merged = n.get("merged_events", [])
        if split.cymbal_kind(by_id[n["event"]]) == "ride" and any(
            by_id[m]["class"] == "hihat" for m in merged
        ):
            pairs += 1
            assert n["lane"] == split.DRUM_LANES["hihat"]
    assert pairs > 0  # the ride is the note (drum_priority), the hi-hat in its merged_events
    lanes = Counter((n["event"], n["lane"]) for n in expert["notes"])
    assert max(lanes.values()) == 1
    beats = Counter(
        (by_id[n["event"]]["beat"][0], tuple(by_id[n["event"]]["beat"][1:]), n["lane"])
        for n in expert["notes"]
    )
    assert max(beats.values()) == 1  # one note per lane and position


def test_the_field_and_the_lattice_stats_give_the_same_charts(tmp_path):
    events, kinds = ridden_events(field=False)
    lat = tmp_path / "b" / "35_lattice"
    lat.mkdir(parents=True)
    (lat / "lattice.json").write_text(json.dumps({"ring": {"cymbal": kinds}}))
    a, _, _ = run_split(tmp_path / "a", ridden_events()[0], drums_params(ride_lane=True))
    b, _, _ = run_split(tmp_path / "b", events, drums_params(ride_lane=True))
    assert [c["notes"] for c in a] == [c["notes"] for c in b]


def test_without_the_option_a_named_ride_changes_nothing(tmp_path):
    named, _ = ridden_events(field=True)
    plain, _ = ridden_events(field=False)
    a, _, _ = run_split(tmp_path / "a", named, drums_params(ride_lane=False))
    b, _, _ = run_split(tmp_path / "b", plain, drums_params(ride_lane=False))
    assert [c["notes"] for c in a] == [c["notes"] for c in b]
    assert SplitSelector.defaults["ride_lane"] is False


def test_the_default_profile_sets_it():
    """Since 2026-12-11 (the human on Dream On's clip 3) `split`, and so the default, sets
    `ride_lane`; split_ridden_taps keeps the cymbals of before."""
    from m2m.pipeline import load_profile

    split = load_profile("split")
    assert split.select.params["ride_lane"] is True
    default = load_profile("split_wide_pool").select.params
    assert {k: v for k, v in default.items() if k != "mix_heuristic"} == split.select.params
    taps = load_profile("split_ridden_taps")
    assert "ride_lane" not in taps.select.params
    assert taps.events == split.events


# -- piece charts and the export ------------------------------------------------------------ #


@pytest.fixture(scope="module")
def pieces(tmp_path_factory):
    """Rule 9 with the ride lane, the names in the lattice stats (the chart's events stay
    the lattice's, as the contract has them today)."""
    events, kinds = ridden_events(field=False)
    d = tmp_path_factory.mktemp("pieces")
    (d / "35_lattice").mkdir()
    (d / "35_lattice" / "lattice.json").write_text(json.dumps({"ring": {"cymbal": kinds}}))
    params = drums_params(ride_lane=True, piece_charts=True, ladder={})
    charts, inp, _ = run_split(d, events, params)
    return events, kinds, charts, inp


def test_the_ride_has_its_own_piece_chart(pieces):
    events, kinds, charts, _inp = pieces
    by_id = {e["id"]: e for e in events}
    got = drum_charts(charts)
    for tier in TIERS:
        ride, crash = got[f"drums.ride.{tier}"], got[f"drums.cymbal.{tier}"]
        assert ride["piece"] == "ride" and crash["piece"] == "cymbal"
        for c, kind in ((ride, "ride"), (crash, "crash")):
            for n in c["notes"]:
                for i in [n["event"], *n.get("merged_events", [])]:
                    assert kinds.get(i) == kind
        assert all(n["type"] == "tap" for n in ride["notes"])
        kit = got[f"drums.{tier}"]
        assert same_lane_overlaps(kit, by_id) == 0
        for n in kit["notes"]:
            if kinds.get(n["event"]) == "ride":
                assert n["lane"] == 2 and n["from"]["chart"] == f"drums.ride.{tier}"
            if kinds.get(n["event"]) == "crash":
                assert n["lane"] == 4 and n["from"]["chart"] == f"drums.cymbal.{tier}"
    order = [c["id"] for c in charts if c.get("piece") and c["tier"] == "expert"]
    assert order == [f"drums.{p}.expert" for p in split.DRUM_PIECES if f"drums.{p}.expert" in got]
    expert = got["drums.expert"]
    assert under_crash(expert, by_id, kinds.get) >= 16


def test_piece_charts_validate_but_for_the_ride_piece(pieces):
    """Strictly valid except the contract's piece enum and I9's class rule, which do not have
    the ride yet (spec diff sent to the coordinator): no other error."""
    _events, _kinds, charts, inp = pieces
    errors = validate(split_doc(charts, inp), strict=True)
    assert all("ride" in e for e in errors), [e for e in errors if "ride" not in e][:5]


def test_export_makes_ride_maps(pieces):
    _events, kinds, charts, inp = pieces
    doc = split_doc(charts, inp)
    maps, _notices = build_maps(doc, ExportOptions())
    ride = [m for m in maps if m["piece"] == "ride"]
    assert [m["id"] for m in ride] == [f"drums.ride.{t}" for t in TIERS]
    assert all(n["piece"] == "ride" for m in ride for n in m["notes"])
    kit = next(m for m in maps if m["id"] == "drums.expert")
    named = [n for n in kit["notes"] if kinds.get(n["event"]) == "ride"]
    assert named and all(n["piece"] == "ride" and n["lane"] == 2 for n in named)
    crash = [n for n in kit["notes"] if kinds.get(n["event"]) == "crash"]
    assert crash and all(n["piece"] == "cymbal" and n["lane"] == 4 for n in crash)


def test_export_filters_a_ride_map_from_the_kit_chart(tmp_path):
    """Without piece charts (the default's shape) the piece maps are a filter of the kit
    chart: the ride's notes on the hi-hat's lane make the ride's maps."""
    events, kinds = ridden_events(field=False)
    (tmp_path / "35_lattice").mkdir()
    (tmp_path / "35_lattice" / "lattice.json").write_text(json.dumps({"ring": {"cymbal": kinds}}))
    charts, inp, _ = run_split(tmp_path, events, drums_params(ride_lane=True))
    doc = split_doc(charts, inp)
    assert validate(doc, strict=True) == []
    maps, _notices = build_maps(doc, ExportOptions())
    by_piece = Counter(m["piece"] for m in maps if m["piece"])
    assert by_piece["ride"] == 4 and by_piece["cymbal"] == 4
    assert "hihat" not in by_piece  # every hi-hat hit here is with a ride: merged into its note
    for tier in TIERS:
        kit = next(m for m in maps if m["id"] == f"drums.{tier}")
        parts = [m for m in maps if m["piece"] and m["tier"] == tier]
        assert sum(len(m["notes"]) for m in parts) == len(kit["notes"])  # a partition
        ride = next(m for m in parts if m["piece"] == "ride")
        assert all(kinds.get(n["event"]) == "ride" for n in ride["notes"])
