"""Track C version 6: the whole-song chart on 4 keys (m2m.keys, split_v1's `keys`)."""

from __future__ import annotations

import copy
import itertools
from fractions import Fraction

import pytest

from m2m import keys
from m2m.beatmap.checks import check_links
from m2m.beatmap.export import ExportOptions, build_maps
from m2m.timebase import TempoMap, fraction_to_beat
from m2m.validate import validate
from test_derive import v3_params
from test_selection import SR, tempo_map
from test_split import POOL_TRIM, events_with_guitar, run_split, split_doc

TIERS = ("easy", "normal", "hard", "expert")
RULES = tuple(keys.RULES)


def whole(charts: list[dict]) -> dict[str, dict]:
    return {c["tier"]: c for c in charts if c.get("instrument") is None}


def sounds(chart: dict) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for n in chart["notes"]:
        out.setdefault(n["event"], set()).update([n["event"], *n.get("merged_events", [])])
    return out


@pytest.fixture(scope="module")
def plain(tmp_path_factory):
    return run_split(tmp_path_factory.mktemp("plain"), events_with_guitar())


@pytest.fixture(scope="module", params=RULES)
def keyed(request, tmp_path_factory):
    rule = request.param
    charts, inp, report = run_split(
        tmp_path_factory.mktemp(rule), events_with_guitar(), {"keys": {"rule": rule}}
    )
    return rule, charts, inp, report


def test_off_by_default(plain):
    charts, _inp, report = plain
    assert all(n["lane"] is None for c in whole(charts).values() for n in c["notes"])
    assert all("lanes" not in c for c in whole(charts).values())
    assert "keys" not in report


def test_lanes_only(plain, keyed):
    """Every position keeps its event and its sounds; no other chart changes."""
    rule, charts, inp, report = keyed
    base = whole(plain[0])
    for tier, c in whole(charts).items():
        assert c["lanes"] == {"count": 4, "scheme": "keys"}
        assert all(n["lane"] in range(4) for n in c["notes"])
        b = base[tier]
        assert list(dict.fromkeys(n["event"] for n in c["notes"])) == [
            n["event"] for n in b["notes"]
        ]
        assert sounds(c) == sounds(b)
        holds = [(n["event"], n.get("end_beat")) for n in c["notes"] if n["type"] == "hold"]
        assert holds == [(n["event"], n.get("end_beat")) for n in b["notes"] if n["type"] == "hold"]
        assert c["stats"]["keys"]["rule"] == rule
        assert report["keys"][tier]["positions"] == len(b["notes"])
    others = {c["id"]: c for c in plain[0] if c.get("instrument") is not None}
    assert {c["id"]: c for c in charts if c.get("instrument") is not None} == others


def test_valid_and_playable(keyed):
    rule, charts, inp, _ = keyed
    assert validate(split_doc(charts, inp), strict=True) == []
    events = [*inp.events, *(inp.split_events or [])]
    s = keys.settings({"rule": rule})
    for tier, c in whole(charts).items():
        m = keys.measure(c, events, inp.tempo_map, SR, {"rule": rule})
        assert m["lane_gap_violations"] == 0 and m["held_lane_taps"] == 0, (tier, m)
        assert m["chord_violations"] == 0 and m["hard_violations"] == 0, (tier, m)
        assert c["stats"]["keys"]["violations"] == 0
        assert m["chord_share"] <= s["chord_share"][tier] + 1e-9
        # a chord's keys follow the position's own event: one judged time
        first = {}
        for n in c["notes"]:
            if n["event"] in first:
                assert n["type"] == "tap" and n["lane"] != first[n["event"]]["lane"]
                assert n["merged_events"]
            else:
                first[n["event"]] = n
        sizes = {}
        for n in c["notes"]:
            sizes[n["event"]] = sizes.get(n["event"], 0) + 1
        assert max(sizes.values()) <= s["max_keys"][tier]


def test_chords_appear(keyed):
    """The drums and guitar parts give positions of several voices: easy has chords."""
    _rule, charts, _inp, _ = keyed
    for tier, c in whole(charts).items():
        assert c["stats"]["keys"]["chords"] > 0, tier


def test_deterministic(keyed, tmp_path):
    rule, charts, _inp, _ = keyed
    again, _, _ = run_split(tmp_path, events_with_guitar(), {"keys": {"rule": rule}})
    assert again == charts


def test_derived_charts_link_chord_keys_to_their_parts(tmp_path):
    params = {**v3_params("layered"), "keys": {"rule": "contour"}}
    charts, inp, _ = run_split(tmp_path, events_with_guitar(), params)
    assert validate(split_doc(charts, inp), strict=True) == []
    by_id = {c["id"]: c for c in charts}
    linked = 0
    for c in whole(charts).values():
        seen = set()
        for n in c["notes"]:
            if n["event"] in seen and "from" in n:
                linked += 1
                src = by_id[n["from"]["chart"]]
                assert n["from"]["event"] in n["merged_events"]
                assert sum(1 for x in src["notes"] if x["event"] == n["from"]["event"]) == 1
                # a derived note never moves: its part's note is at the key's own time
                ev = {e["id"]: e for e in inp.events}
                assert ev[n["from"]["event"]]["sample"] == ev[n["event"]]["sample"]
            seen.add(n["event"])
    assert linked > 0


def test_export_carries_keys_and_links(tmp_path):
    """Track G's exporter: the whole-song maps keep 4 keys and the scheme, chord keys sound
    with their position, and every derived link resolves to a note at the same time."""
    charts, inp, _ = run_split(
        tmp_path, events_with_guitar(), {**v3_params("layered"), "keys": {"rule": "pattern"}}
    )
    doc = split_doc(charts, inp)
    maps, _notices = build_maps(doc, ExportOptions())
    check_links(maps)  # raises on a moved derived note
    full = [m for m in maps if m["id"] in ("full.easy", "full.normal", "full.hard", "full.expert")]
    assert len(full) == 4
    for m in full:
        assert m["lanes"]["count"] == 4 and m["lanes"]["scheme"] == "keys"
        assert {n["lane"] for n in m["notes"]} <= set(range(4))
        at: dict[int, set[int]] = {}
        for n in m["notes"]:
            assert n["lane"] not in at.setdefault(n["sample"], set())
            at[n["sample"]].add(n["lane"])
        assert any(len(v) > 1 for v in at.values())


def melody(pitches: list[int], step: Fraction, stem: str = "guitar") -> list[dict]:
    tm = TempoMap(tempo_map()["anchors"])
    out = []
    for k, pitch in enumerate(pitches):
        beat = step * k
        s = tm.grid_sample(beat)
        out.append(
            {
                "id": f"m{k:04d}",
                "sample": s,
                "raw_sample": s,
                "beat": fraction_to_beat(beat),
                "snap_divisor": beat.denominator,
                "residual_samples": 0,
                "on_grid": True,
                "stem": stem,
                "class": "note",
                "pitch_midi": pitch,
                "strength": 0.7,
                "confidence": 0.9,
                "timing_confidence": 0.8,
                "timing_source": "detector",
                "source": "events.test",
            }
        )
    return out


def single_chart(events: list[dict], tier: str = "hard") -> dict:
    return {
        "id": tier,
        "tier": tier,
        "level": 7,
        "time_basis": "grid",
        "selector": "select.split_v1",
        "notes": [{"event": e["id"], "type": "tap", "lane": None} for e in events],
        "stats": {},
    }


def test_contour_follows_the_melody():
    # a slow scale up and down: the lanes rise and fall with it
    pitches = [60, 62, 64, 67, 64, 62] * 10  # four pitches: one lane each
    evs = melody(pitches, Fraction(1))
    for rule in ("contour", "piece_melody"):
        c = keys.assign(single_chart(evs), evs, tempo_map(), SR, {"rule": rule})
        m = keys.measure(c, evs, tempo_map(), SR, {"rule": rule})
        assert m["contour_agree"] >= 0.9 and m["contour_reversal"] == 0.0, (rule, m)
        lane = {n["event"]: n["lane"] for n in c["notes"]}
        assert lane["m0000"] < lane["m0004"]


def test_a_fast_repeated_note_never_jacks_under_the_gap():
    # one pitch on every 16th at 120 BPM (125 ms): expert's gap is 120 ms, normal's 250 ms
    evs = melody([60] * 64, Fraction(1, 4))
    for tier in ("expert", "normal"):
        for rule in RULES:
            c = keys.assign(single_chart(evs, tier), evs, tempo_map(), SR, {"rule": rule})
            m = keys.measure(c, evs, tempo_map(), SR, {"rule": rule})
            assert m["lane_gap_violations"] == 0 and m["hard_violations"] == 0, (tier, rule, m)
            assert len({n["lane"] for n in c["notes"]}) >= 2


def triplet_chords(tier: str = "expert") -> tuple[dict, list[dict]]:
    """Guitar and bass together on every 32nd triplet (42 ms at 120 BPM): 3 positions in any
    120 ms, so chords on all of them would need 6 keys within expert's lane gap on 4 lanes."""
    pitches = [60, 64, 67, 72] * 12
    gtr = melody(pitches, Fraction(1, 12))
    bass = [
        {**e, "id": "b" + e["id"][1:], "pitch_midi": e["pitch_midi"] - 24}
        for e in melody(pitches, Fraction(1, 12), "bass")
    ]
    chart = single_chart(gtr, tier)
    for n in chart["notes"]:
        n["merged_events"] = ["b" + n["event"][1:]]
    return chart, gtr + bass


def test_chords_never_force_a_lane_gap_violation():
    # beam 1 (greedy) takes every chord it can at once: the chord cap alone keeps the gap
    chart, evs = triplet_chords()
    for rule, beam in itertools.product(RULES, (1, 24)):
        k = {"rule": rule, "chord_share": {"expert": 1.0}, "beam": beam}
        c = keys.assign(chart, evs, tempo_map(), SR, k)
        m = keys.measure(c, evs, tempo_map(), SR, k)
        assert m["lane_gap_violations"] == 0 and m["hard_violations"] == 0, (rule, m)
        assert 0 < m["chord_share"] < 1, (rule, m)


def test_a_held_lane_is_free_only_after_release():
    evs = melody([60, 60, 60, 60, 60, 60], Fraction(1))
    chart = single_chart(evs, "easy")
    chart["notes"][0] = {
        **chart["notes"][0],
        "type": "hold",
        "end_beat": fraction_to_beat(Fraction(1)),
    }
    c = keys.assign(chart, evs, tempo_map(), SR, {"rule": "contour"})
    assert c["notes"][1]["lane"] != c["notes"][0]["lane"]
    m = keys.measure(c, evs, tempo_map(), SR, {"rule": "contour"})
    assert m["lane_gap_violations"] == 0 and m["held_lane_taps"] == 0


def drum_groove(bars: int = 16) -> list[dict]:
    """Kick, hi-hat, snare, hi-hat on every 8th at 120 BPM (250 ms), for `bars` bars."""
    out = []
    for e, cls in zip(
        melody([60] * (8 * bars), Fraction(1, 2), "drums"),
        ["kick", "hihat", "snare", "hihat"] * (2 * bars),
        strict=True,
    ):
        e = {**e, "class": cls}
        del e["pitch_midi"]
        out.append(e)
    return out


def test_piece_melody_keeps_the_pieces_lanes_in_every_window():
    evs = drum_groove()
    c = keys.assign(single_chart(evs, "hard"), evs, tempo_map(), SR, {"rule": "piece_melody"})
    cls = {e["id"]: e["class"] for e in evs}
    lanes = {x: {n["lane"] for n in c["notes"] if cls[n["event"]] == x} for x in cls.values()}
    assert lanes["kick"] == {0} and lanes["snare"] == {2}, lanes
    assert lanes["hihat"] <= {1, 3}, lanes


def test_contour_keeps_the_hands_even_when_one_low_sound_dominates():
    # a bass note on 6 of every 9 keys: by height rank it would crowd the left hand
    evs = melody(([40] * 6 + [60, 64, 67]) * 8, Fraction(1, 2))
    c = keys.assign(single_chart(evs, "hard"), evs, tempo_map(), SR, {"rule": "contour"})
    m = keys.measure(c, evs, tempo_map(), SR, {"rule": "contour"})
    assert 0.4 <= m["hand_balance"] <= 0.6, m
    assert m["contour_reversal"] == 0.0 and m["lane_gap_violations"] == 0, m


def test_piece_melody_puts_the_kick_on_lane_0(keyed):
    rule, charts, inp, _ = keyed
    if rule != "piece_melody":
        pytest.skip("piece_melody only")
    by_id = {e["id"]: e for e in inp.events}
    kicks = []
    for c in whole(charts).values():
        seen = set()
        for n in c["notes"]:  # a position's first key: its own event's
            if n["event"] not in seen and by_id.get(n["event"], {}).get("class") == "kick":
                kicks.append(n["lane"])
            seen.add(n["event"])
    assert kicks and sum(1 for ln in kicks if ln == 0) / len(kicks) >= 0.6


def test_voices_position_takes_the_part_charts_sounds_at_the_position(plain, tmp_path):
    """`voices: position`: a position's chord may also take the sounds the same tier's part
    charts play on its grid position. Here the whole-song notes name no sound but their own
    event: `named` makes no chord, `position` makes chords of the part charts' sounds there."""
    charts, inp, _ = plain
    events = [*inp.events, *(inp.split_events or [])]
    by_id = {e["id"]: e for e in events}
    every = dict.fromkeys(TIERS, 1.0)
    for tier, c in whole(charts).items():
        bare = {
            **c,
            "notes": [{k: v for k, v in n.items() if k != "merged_events"} for n in c["notes"]],
        }
        k = {"rule": "pattern", "chord_share": every}
        a = keys.assign(bare, events, inp.tempo_map, SR, k, charts)
        b = keys.assign(bare, events, inp.tempo_map, SR, {**k, "voices": "position"}, charts)
        assert a["stats"]["keys"]["chords"] == 0
        assert b["stats"]["keys"]["chords"] > 0, tier
        part = {
            i
            for x in charts
            if x.get("instrument") and x.get("tier") == tier and not x.get("piece")
            for n in x["notes"]
            for i in (n["event"], *n.get("merged_events", []))
        }
        first = {}
        for n in b["notes"]:
            if n["event"] not in first:
                first[n["event"]] = n
                assert "merged_events" not in n
                continue
            assert n["merged_events"]
            for i in n["merged_events"]:
                assert i in part and by_id[i]["beat"] == by_id[n["event"]]["beat"]
        assert list(first) == [n["event"] for n in bare["notes"]]
        m = keys.measure(b, events, inp.tempo_map, SR, {**k, "voices": "position"})
        assert m["lane_gap_violations"] == 0 and m["hard_violations"] == 0, (tier, m)
        assert m["chord_violations"] == 0
    # through split_v1: valid, and no other chart changes
    k = {"rule": "pattern", "chord_share": every, "voices": "position"}
    keyed, inp2, _ = run_split(tmp_path, events_with_guitar(), {"keys": k})
    assert validate(split_doc(keyed, inp2), strict=True) == []
    others = {c["id"]: c for c in charts if c.get("instrument") is not None}
    assert {c["id"]: c for c in keyed if c.get("instrument") is not None} == others
    with pytest.raises(ValueError):
        keys.settings({"voices": "all"})


def test_settings():
    s = keys.settings({"rule": "pattern", "max_keys": {"hard": 2}, "weights": {"jack": 5}})
    assert s["max_keys"] == {"easy": 2, "normal": 2, "hard": 2, "expert": 3}
    assert s["weights"] == {**keys.RULES["pattern"]["weights"], "jack": 5}
    with pytest.raises(ValueError):
        keys.settings({"rule": "nope"})
    with pytest.raises(ValueError):
        keys.settings({"lanes": 4})
    with pytest.raises(ValueError):
        keys.settings({"weights": {"nope": 1}})
    assert keys.settings(None) == keys.settings({}) == keys.settings(copy.deepcopy({}))


def test_profiles_the_default_is_pattern():
    from m2m.pipeline import load_profile

    split_p = load_profile("split")
    params = split_p.select.params
    # since 2026-12-12 with track H's osu! winner's chord shares and weights
    assert params["keys"] == {
        "rule": "pattern",
        "chord_share": {"easy": 0.17, "normal": 0.32, "hard": 0.43, "expert": 0.45},
        "weights": {"balance": 2.4, "one_hand": 1.2},
    }
    # split_keys_v7: the 4-key whole-song charts of before (pattern's own settings, heuristic_v1's
    # tier targets, the lattice's pool)
    v7 = load_profile("split_keys_v7").select.params
    assert v7 == {
        **{
            k: v
            for k, v in params.items()
            if k not in ("heuristic", "mix_pool", "mix_pool_divisors", "mix_pool_fill")
            and k not in POOL_TRIM
        },
        "keys": {"rule": "pattern"},
    }
    one = load_profile("split_one_lane")
    assert one.select.params == {k: v for k, v in params.items() if k != "keys"}
    assert one.lattice == split_p.lattice and one.events == split_p.events
    for rule in ("contour", "piece_melody"):
        p = load_profile(f"split_keys_{rule}")
        assert p.select.params == {**params, "keys": {"rule": rule}}
    for name in ("split_late_floor_off", "split_ridden_taps"):  # kept in step with split
        assert load_profile(name).select.params["keys"] == params["keys"]


@pytest.mark.parametrize("base", ["split", "layered"])
def test_metrics_count_a_chord_once(tmp_path, base):
    """One onset is one onset: with keys, every chart metric of a whole-song tier is the
    one-lane chart's, but `hold_lane_overlap` (a tap under a hold may move off its lane)."""
    from m2m import chartmetrics, metrics

    params = v3_params("layered") if base == "layered" else {}
    one, inp, _ = run_split(tmp_path / "one", events_with_guitar(), params)
    four, _, _ = run_split(
        tmp_path / "four", events_with_guitar(), {**params, "keys": {"rule": "pattern"}}
    )
    chords = sum(len(c["notes"]) for c in whole(four).values())
    assert chords > sum(len(c["notes"]) for c in whole(one).values())
    for t in TIERS:
        a, b = whole(one)[t], metrics.one_per_event(whole(four)[t])
        assert [n["event"] for n in a["notes"]] == [n["event"] for n in b["notes"]]
    truth = [{"sample": e["sample"]} for e in inp.events[::3]]
    rows = [
        chartmetrics.chart_song(split_doc(c, inp), None, truth)
        for c in ([x for x in one if x.get("instrument") is None], whole(four).values())
    ]
    for t in TIERS:
        x, y = (dict(r[t]) for r in rows)
        for r in (x, y):
            r.pop("hold_lane_overlap", None)
        assert x == y, t
