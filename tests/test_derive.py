"""Track C, version 3: charts made from other charts (m2m.backends.derive), the tier ladder
(m2m.ladder) and their split_v1 settings (`piece_charts`, `mix_rule`, `ladder`).

The human's design (docs/DECISIONS.md, "Version 2: the human's game design"): the drum-piece
charts make the drums chart, and the instrument charts make the whole-song chart; every note of
a derived chart is a note of its sources of the same tier, with the same event and time; in the
whole-song (single-lane) chart a long note stops at the next note, and in lane charts it goes on.
Uses test_split's 16-bar lattice with 808s under the section-A kicks and a crash.
"""

from fractions import Fraction

import pytest

from m2m import split
from m2m.backends.derive import RULES, Deriver, Source
from m2m.beatmap.export import ExportOptions, build_maps
from m2m.ladder import ladder_targets
from m2m.pipeline import load_profile
from m2m.stages import make_backend
from m2m.timebase import beat_to_fraction, fraction_to_beat
from m2m.validate import validate
from test_selection import SPB, run_selector
from test_split import POOL_TRIM, kick_808_events, run_split, split_doc

TIERS = ["easy", "normal", "hard", "expert"]
V3 = {k: v for k, v in load_profile("v3_layered").select.params.items() if k != "mix_rule"}


def v3_params(rule: str) -> dict:
    return {**V3, "mix_rule": rule}


def ids(c: dict) -> set[str]:
    return {n["event"] for n in c["notes"]}


def by_inst(charts: list[dict]) -> dict[str, dict[str, dict]]:
    """{instrument or drums.<piece>: {tier: chart}}."""
    out: dict[str, dict[str, dict]] = {}
    for c in charts:
        key = ".".join(x for x in (split.chart_instrument(c), c.get("piece")) if x)
        out.setdefault(key, {})[c["tier"]] = c
    return out


# -- the ladder ------------------------------------------------------------------------------- #

TIER_ROWS = [
    {"tier": "easy", "level": 2, "max_divisor": 2},
    {"tier": "normal", "level": 4, "max_divisor": 2},
    {"tier": "hard", "level": 7, "max_divisor": 4},
    {"tier": "expert", "level": 9, "max_divisor": None},
]


def test_ladder_spreads_four_tiers_in_equal_ratios():
    t = {r["tier"]: r for r in ladder_targets(6.0, TIER_ROWS)}
    assert t["easy"]["nps"] == 1.0 and t["expert"]["nps"] == 6.0 and t["expert"]["all"]
    r = t["normal"]["nps"] / t["easy"]["nps"]
    assert t["hard"]["nps"] / t["normal"]["nps"] == pytest.approx(r, rel=1e-3)
    assert t["expert"]["nps"] / t["hard"]["nps"] == pytest.approx(r, rel=1e-3)
    assert "all" not in t["hard"] and t["hard"]["max_divisor"] == 4
    sparse = {r["tier"]: r["nps"] for r in ladder_targets(1.5, TIER_ROWS)}
    assert sparse["easy"] == 0.5 and sparse["expert"] == 1.5  # easy a third of the part
    capped = {r["tier"]: r for r in ladder_targets(12.0, TIER_ROWS, expert_cap=8)}
    assert capped["expert"]["nps"] == 8 and "all" not in capped["expert"]
    assert [r["tier"] for r in ladder_targets(3.0, TIER_ROWS[::-1])] == TIERS[::-1]


def test_ladder_curve_moves_the_middle_tiers_only():
    flat = {r["tier"]: r["nps"] for r in ladder_targets(8.0, TIER_ROWS)}
    assert {r["tier"]: r["nps"] for r in ladder_targets(8.0, TIER_ROWS, curve=1.0)} == flat
    dense = {r["tier"]: r["nps"] for r in ladder_targets(8.0, TIER_ROWS, curve=0.5)}
    sparse = {r["tier"]: r["nps"] for r in ladder_targets(8.0, TIER_ROWS, curve=2.0)}
    for t in ("easy", "expert"):
        assert dense[t] == sparse[t] == flat[t]
    for t in ("normal", "hard"):
        assert sparse[t] < flat[t] < dense[t]
    assert dense["easy"] < dense["normal"] < dense["hard"] < dense["expert"]
    assert dense["normal"] == pytest.approx(8.0 ** ((1 / 3) ** 0.5), rel=1e-3)
    with pytest.raises(ValueError):
        ladder_targets(8.0, TIER_ROWS, curve=0)


def test_all_tier_takes_every_eligible_position(tmp_path):
    """heuristic_v1 1.4.0: a tier with `all` (the ladder's expert) plays every eligible slot."""
    tiers = ladder_targets(4.0, TIER_ROWS)
    charts, inp, _ = run_selector(tmp_path / "a", params={"tiers": tiers})
    expert = next(c for c in charts if c["tier"] == "expert")
    eligible = {
        tuple(e["beat"])
        for e in inp.events
        if e["on_grid"] and e["timing_confidence"] >= 0.1 and e["confidence"] >= 0.5
    }
    played = {tuple(e["beat"]) for e in inp.events if e["id"] in ids(expert)}
    assert played == eligible
    plain, _, _ = run_selector(
        tmp_path / "b", params={"tiers": [{**t, "all": False} for t in tiers]}
    )
    assert len(next(c for c in plain if c["tier"] == "expert")["notes"]) <= len(expert["notes"])


def test_heuristic_ladder_sets_targets_from_the_songs_activity(tmp_path):
    charts, _, _ = run_selector(tmp_path, params={"ladder": {"easy_nps": 1.0, "min_ratio": 3.0}})
    st = {c["tier"]: c["stats"] for c in charts}
    assert st["easy"]["target_nps"] <= 1.0
    assert st["easy"]["target_nps"] < st["normal"]["target_nps"] < st["hard"]["target_nps"]
    assert st["hard"]["target_nps"] < st["expert"]["target_nps"]


def test_total_rounding_keeps_a_sparse_tiers_notes(tmp_path):
    """Phrase shares under half a note round to nothing (`phrase`); `total` (1.4.0) rounds the
    tier's total and hands the rest to the largest remainders. Here the shares are 0.496 and
    1.417 notes in two phrases each: 0 + 1 per pair by phrase, 4 of 3.82 by total."""
    tiers = [{"tier": "expert", "level": 9, "nps": 0.12, "max_divisor": 2}]
    a, _, _ = run_selector(tmp_path / "a", params={"tiers": tiers})
    b, _, _ = run_selector(tmp_path / "b", params={"tiers": tiers, "alloc_rounding": "total"})
    span = b[0]["stats"]["span_s"]
    assert len(a[0]["notes"]) == 2
    assert len(b[0]["notes"]) == round(0.12 * span) == 4


def test_hold_require_needs_the_event_field(tmp_path):
    """heuristic_v1 1.4.0: `hold_require` (track E's 808 test): a kick with an end holds only
    when it carries the required field."""
    events = [e for e in kick_808_events() if e["stem"] == "drums"]
    base = {
        "hold_mode": "replace",
        "hold_min_beats": 1,
        "hold_replace_tiers": ["easy"],
        "hold_drum_classes": ["kick"],
    }

    def kick_holds(evs, extra):
        charts, _, _ = run_selector(
            tmp_path / str(len(extra)), events=evs, params={**base, **extra}
        )
        kick = {e["id"] for e in evs if e["class"] == "kick"}
        return sum(n["type"] == "hold" and n["event"] in kick for c in charts for n in c["notes"])

    assert kick_holds(events, {}) > 0
    need = {"hold_require": {"kick": {"bass_type": "808"}}}
    assert kick_holds(events, need) == 0
    tagged = [{**e, "bass_type": "808"} if "end_beat" in e else e for e in events]
    assert kick_holds(tagged, need) > 0


# -- derived charts --------------------------------------------------------------------------- #


@pytest.fixture(scope="module", params=RULES)
def derived(request, tmp_path_factory):
    events = kick_808_events()
    charts, inp, report = run_split(
        tmp_path_factory.mktemp(request.param), events, v3_params(request.param)
    )
    return request.param, charts, inp, report


def test_derived_charts_validate(derived):
    _rule, charts, inp, report = derived
    assert validate(split_doc(charts, inp), strict=True) == []
    assert report["mix"]["rule"] == _rule
    assert {c["id"] for c in charts} >= set(TIERS) | {f"drums.{t}" for t in TIERS}


def test_whole_song_notes_are_instrument_chart_notes(derived):
    """Every whole-song note is a note of an instrument chart of its tier (same event, so the
    same time), which its `from` names; a hold keeps its source's end or stops at the next
    note."""
    _rule, charts, inp, _ = derived
    by_id = {e["id"]: e for e in [*inp.events, *(inp.split_events or [])]}
    groups = by_inst(charts)
    min_beats = V3["heuristic"]["hold_min_beats"]
    for tier, mix in groups[split.MIX].items():
        assert mix["time_basis"] == V3["time_basis"]
        src = {
            n["event"]: n
            for inst, cs in groups.items()
            if inst in split.INSTRUMENTS
            for n in cs[tier]["notes"]
        }
        chart_of = {
            n["event"]: cs[tier]["id"]
            for inst, cs in groups.items()
            if inst in split.INSTRUMENTS
            for n in cs[tier]["notes"]
        }
        beats = sorted({beat_to_fraction(by_id[n["event"]]["beat"]) for n in mix["notes"]})
        for n in mix["notes"]:
            assert n["event"] in src, (tier, n)
            assert n["from"] == {"chart": chart_of[n["event"]], "event": n["event"]}
            assert n["lane"] is None
            if n["type"] != "hold":
                continue
            s = src[n["event"]]
            assert s["type"] == "hold"
            b = beat_to_fraction(by_id[n["event"]]["beat"])
            nxt = [x for x in beats if x > b]
            want = beat_to_fraction(s["end_beat"])
            if nxt and nxt[0] < want:
                want = nxt[0]
            assert beat_to_fraction(n["end_beat"]) == want
            assert want - b >= Fraction(str(min_beats[tier]))


def test_tiers_nest_by_event_everywhere(derived):
    _rule, charts, _, _ = derived
    for inst, cs in by_inst(charts).items():
        for easier, harder in zip(TIERS, TIERS[1:], strict=False):
            assert ids(cs[easier]) <= ids(cs[harder]), (inst, easier)


def test_drums_chart_is_made_from_its_piece_charts(derived):
    """The piece charts are charts of the file (`drums.<piece>.<tier>`, `piece`), after the
    drums charts. Every drums-chart note is its piece chart's note at the same tier (event,
    type, end), which its `from` names, on its piece's lane; the piece charts nest; a held
    kick keeps its whole 808 on its lane."""
    _rule, charts, inp, report = derived
    by_id = {e["id"]: e for e in inp.events}
    groups = by_inst(charts)
    drums = groups["drums"]
    assert report["instruments"]["drums"]["pieces"]["cymbal"]["charted"]  # one crash is enough
    pieces = [k.split(".")[1] for k in groups if k.startswith("drums.")]
    assert {"kick", "snare", "hihat", "cymbal"} <= set(pieces)
    ids_in_order = [c["id"] for c in charts]
    assert max(ids_in_order.index(f"drums.{t}") for t in TIERS) < min(
        ids_in_order.index(f"drums.{p}.{t}") for p in pieces for t in TIERS
    )
    for piece in pieces:
        for tier in TIERS:
            pc = groups[f"drums.{piece}"][tier]
            assert (pc["id"], pc["instrument"], pc["piece"]) == (
                f"drums.{piece}.{tier}",
                "drums",
                piece,
            )
            assert pc["level"] == drums[tier]["level"]
            assert all(by_id[n["event"]]["class"] == piece for n in pc["notes"])
    for tier, c in drums.items():
        assert c["lanes"] == {"count": 5, "scheme": "drum_kit"}
        assert "pieces" not in c["stats"]
        own = {
            n["event"]: (piece, n)
            for piece in pieces
            for n in groups[f"drums.{piece}"][tier]["notes"]
        }
        for n in c["notes"]:
            piece, pn = own[n["event"]]
            assert n["from"] == {"chart": f"drums.{piece}.{tier}", "event": n["event"]}
            assert (
                n["lane"] == split.DRUM_LANES[piece] == split.DRUM_LANES[by_id[n["event"]]["class"]]
            )
            assert (n["type"], n.get("end_beat")) == (pn["type"], pn.get("end_beat"))
    holds = [n for c in drums.values() for n in c["notes"] if n["type"] == "hold"]
    assert holds and all(n["lane"] == split.DRUM_LANES["kick"] for n in holds)
    for n in holds:
        assert n["end_beat"] == by_id[n["event"]]["end_beat"]  # lanes: the 808 goes on


def test_whole_song_holds_stop_where_the_drums_chart_holds_on():
    """`pulse_changes` puts the 808 kicks first; in the whole song a note inside an 808 cuts
    it (or leaves a tap), while the drums chart holds it to its end on the kick lane."""
    import tempfile
    from pathlib import Path

    events = kick_808_events()
    with tempfile.TemporaryDirectory() as d:
        charts, inp, _ = run_split(Path(d), events, v3_params("pulse_changes"))
    by_id = {e["id"]: e for e in events}
    groups = by_inst(charts)
    cut = 0
    for tier, mix in groups[split.MIX].items():
        held = {n["event"]: n for n in groups["drums"][tier]["notes"] if n["type"] == "hold"}
        for n in mix["notes"]:
            if n["event"] in held and (
                n["type"] == "tap" or n["end_beat"] != held[n["event"]]["end_beat"]
            ):
                cut += 1
    assert cut > 0
    assert any(beat_to_fraction(by_id[e]["end_beat"]) for e in by_id if "end_beat" in by_id[e])


def test_rules_put_different_notes_first(tmp_path):
    """The rules differ: `melody` plays the vocals where `pulse_changes` plays the drums."""
    events = kick_808_events()
    easy = {}
    for rule in ("melody", "pulse_changes"):
        charts, inp, _ = run_split(tmp_path / rule, events, v3_params(rule))
        mix = by_inst(charts)[split.MIX]["easy"]
        stem = {e["id"]: e["stem"] for e in inp.events}
        easy[rule] = [stem[n["event"]] for n in mix["notes"]]
    assert easy["melody"].count("vocals") > easy["pulse_changes"].count("vocals")
    assert easy["pulse_changes"].count("drums") > easy["melody"].count("drums")


def test_without_the_new_settings_the_charts_are_as_before(tmp_path):
    """split_v1 0.8.2 and heuristic_v1 1.4.0 change nothing unless asked."""
    events = kick_808_events()
    charts, _, report = run_split(tmp_path, events)
    assert "mix" not in report and "pieces" not in report["instruments"]["drums"]
    for c in charts:
        assert "pieces" not in c["stats"] and "rule" not in c["stats"]
    mix = make_backend("select", "split_v1", {}).inner_backends()
    assert [b.key for b in mix] == ["heuristic_v1"]
    assert make_backend("select", "split_v1", v3_params("melody")).inner_backends() == []


def test_v3_profiles_repeat_splits_settings():
    """A profile's `select` replaces its parent's whole: the candidates repeat split's settings
    and differ from each other only in the rule."""
    base = load_profile("split").select.params
    for rule in ("layered", "prominent", "pulse_changes", "melody"):
        cand = load_profile(f"v3_{rule}").select.params
        assert cand["mix_rule"] == rule
        for k, v in base.items():
            # split's cymbal holds and guitar floor (instrument_holds), its bass late window, its
            # ride lane and its 4 keys (2026-12-11, tracks E, B and C), and the piano's onset gap
            # and the osu! winner's whole-song targets and the parts' whole-song pool
            # (2026-12-12, tracks C and H) came after the v3 runs; v3 holds by its own
            # `heuristic`
            later = (
                "instrument_holds",
                "late_window",
                "ride_lane",
                "keys",
                "heuristic",
                "mix_pool",
                "mix_pool_divisors",
                *POOL_TRIM,
                "mix_pool_fill",
            )
            if k not in later and not k.startswith("onset_gap"):
                assert cand[k] == v, (rule, k)
        assert {k: v for k, v in cand.items() if k != "mix_rule"} == V3
    whole = load_profile("v3_whole_cut").select.params
    assert whole["hold_mode"] == "fit" and whole["hold_truncate"] and whole["ladder"]


def test_v4_profile_is_v3_with_pulse_lead_on_v3s_events():
    """v4_pulse_lead: v3_layered's selection with the rule `pulse_lead`, over the event
    backends of the v3 runs (split_vocal_fluxpair), so it reuses their Basic Pitch caches."""
    v4 = load_profile("v4_pulse_lead")
    assert {k: v for k, v in v4.select.params.items() if k != "mix_rule"} == V3
    assert v4.select.params["mix_rule"] == "pulse_lead"
    assert v4.resolved()["events"] == load_profile("split_vocal_fluxpair").resolved()["events"]


def _slot(beat, phrase=0):
    from m2m.backends.select_heuristic import Slot

    return Slot(Fraction(beat), 0, [], phrase=phrase)


def test_pulse_lead_takes_turns_per_phrase():
    """`_interleave`: per phrase the pulse has `lead_share` of the first slots, each class in
    its own score order; a slot plays the note of the class that placed it; whatever is in
    neither class comes after both."""
    pool = [_slot(b) for b in range(10)]
    ev = {b: {"id": f"e{b}"} for b in range(10)}
    mine = {Fraction(b): [Source("x", "c", {}, ev[b])] for b in range(10)}
    pulse = {f"e{b}" for b in range(4)}  # the best scores
    lead = {f"e{b}" for b in range(4, 8)}
    shared = {Fraction(b): 5.0 - 0.1 * b for b in range(10)}
    sets = {"pulse": pulse, "lead": lead}
    for share, want in ((0.5, 2), (0.75, 3), (0.25, 1)):
        d = Deriver({"rule": "pulse_lead", "lead_share": share})
        lift, prefer = d._interleave(pool, mine, shared, sets)
        order = sorted(pool, key=lambda s: -(shared[s.beat] + lift[s.beat]))
        top4 = [f"e{s.beat}" for s in order[:4]]
        assert sum(e in pulse for e in top4) == want, share
        assert [f"e{s.beat}" for s in order[-2:]] == ["e8", "e9"]  # neither: last
        assert all(prefer[Fraction(b)] is pulse for b in range(4))
        assert all(prefer[Fraction(b)] is lead for b in range(4, 8))
        # within a class, its own score order
        assert [e for e in map(lambda s: f"e{s.beat}", order) if e in lead] == sorted(lead)


def test_pulse_lead_plays_the_pulse_and_a_part_that_is_not_drums(tmp_path):
    """On the fixture: every easy whole-song note is the pulse (kick, snare, crash) or the
    phrase's leader, never the drums as leader; both have notes."""
    charts, inp, _ = run_split(tmp_path, kick_808_events(), v3_params("pulse_lead"))
    by_id = {e["id"]: e for e in [*inp.events, *(inp.split_events or [])]}
    mix = by_inst(charts)[split.MIX]["easy"]
    pulse = [n for n in mix["notes"] if by_id[n["event"]]["class"] in ("kick", "snare", "cymbal")]
    rest = [by_id[n["event"]]["stem"] for n in mix["notes"] if n not in pulse]
    assert pulse and rest and "drums" not in rest


def test_deriver_single_lane_merges_the_other_sources(tmp_path):
    """One note per slot; the other source events at the slot are its merged events."""
    charts, inp, _ = run_split(tmp_path, kick_808_events(), v3_params("layered"))
    groups = by_inst(charts)
    for tier, mix in groups[split.MIX].items():
        src_at: dict = {}
        by_id = {e["id"]: e for e in inp.events}
        for inst, cs in groups.items():
            if inst != split.MIX:
                for n in cs[tier]["notes"]:
                    src_at.setdefault(tuple(by_id[n["event"]]["beat"]), set()).add(n["event"])
        for n in mix["notes"]:
            here = src_at[tuple(by_id[n["event"]]["beat"])]
            assert here == {n["event"], *n.get("merged_events", [])} & here


def test_nest_chords_merges_what_the_harder_tier_merged():
    b = make_backend("select", "split_v1", {})
    events = {
        "a": {"id": "a", "beat": [4, 0, 1]},
        "b": {"id": "b", "beat": [4, 0, 1]},
        "c": {"id": "c", "beat": [5, 0, 1]},
    }
    hard = {
        "level": 9,
        "notes": [{"event": "a", "lane": 1, "type": "tap", "merged_events": ["b"]}]
        + [{"event": "c", "lane": 0, "type": "tap"}],
        "stats": {},
    }
    easy = {
        "level": 7,
        "notes": [
            {"event": "a", "lane": 1, "type": "tap"},
            {"event": "b", "lane": 2, "type": "tap"},
            {"event": "c", "lane": 0, "type": "tap"},
        ],
        "stats": {"chord_notes": 1},
    }
    assert b._nest_chords([easy, hard], events) == 1
    assert [n["event"] for n in easy["notes"]] == ["a", "c"]
    assert easy["notes"][0]["merged_events"] == ["b"] and easy["stats"]["chord_notes"] == 0


def test_kit_lanes_keep_what_an_easier_tier_played():
    """Easy plays the cymbal alone (no snare in easy's piece charts, its priority snare >
    cymbal > kick); normal ranks kick > snare > cymbal with two hits, so the cymbal stays only
    because easy played it (the case of two Slakh songs at 74a8fa7)."""
    d = Deriver({"lanes": "drum_kit"})

    def src(piece, i, tier):
        ev = {"id": f"{piece}{i}", "beat": [4, 0, 1], "sample": 100}
        return Source(piece, f"drums.{tier}", {"event": ev["id"], "type": "tap"}, ev)

    easy = d._kit_notes("easy", [src("cymbal", 1, "easy"), src("kick", 2, "easy")])
    played = {x.event["id"] for x, _n in easy}
    assert played == {"cymbal1"}
    cands = [src("cymbal", 1, "normal"), src("kick", 2, "normal"), src("snare", 3, "normal")]
    assert {x.event["id"] for x, _n in d._kit_notes("normal", cands)} == {"kick2", "snare3"}
    normal = d._kit_notes("normal", cands, played)
    assert {x.event["id"] for x, _n in normal} == {"cymbal1", "kick2"}


def test_repeats_share_the_rules_lift(tmp_path, monkeypatch):
    """A rule that puts first the off-beats of the first chorus only: the slots a tier ranks
    still score the same in both choruses, as repeated sections share the lift as they share
    scores, so a repeat keeps its positions."""

    def first_chorus_offbeats(self, inp, top, slots, bars, tm, diag, phrases=()):
        return {
            x.event["id"]
            for s in slots
            if 16 <= s.beat < 32 and s.beat.denominator == 2
            for x in top[s.beat]
        }

    seen: list[dict] = []
    choose = Deriver._choose

    def spy(self, tier, pool, *a):
        scores: dict = {}
        for s in pool:
            scores.setdefault(s.rel, {})[s.section] = s.score
        seen.append(scores)
        return choose(self, tier, pool, *a)

    monkeypatch.setattr(Deriver, "_firsts", first_chorus_offbeats)
    monkeypatch.setattr(Deriver, "_choose", spy)
    run_split(tmp_path, kick_808_events(), v3_params("melody"))
    lifted = 0
    for scores in seen:
        for rel, by_sec in scores.items():
            if 1 in by_sec and 3 in by_sec:  # the two choruses (one repeat cluster)
                assert by_sec[1] == pytest.approx(by_sec[3]), rel
                lifted += rel.denominator == 2
    assert lifted


def test_export_takes_the_selected_piece_charts(tmp_path):
    """The beatmap's drum-piece maps are the selector's piece charts: every kit note is in its
    piece's map at the same tier (same time, type and end), and a piece map may hold more."""
    charts, inp, _ = run_split(tmp_path, kick_808_events(), v3_params("layered"))
    doc = split_doc(charts, inp)
    maps, _ = build_maps(doc, ExportOptions(min_piece_notes=1))
    by = {m["id"]: m for m in maps}
    for tier in TIERS:
        kit = by[f"drums.{tier}"]
        names = kit["lanes"]["names"]
        for n in kit["notes"]:
            pm = by[f"drums.{names[n['lane']]}.{tier}"]
            assert pm["source"]["chart"] == pm["id"] and "filter" not in pm["source"]
            assert n["from"] == {"map": pm["id"], "event": n["event"]}
            same = [
                x for x in pm["notes"] if x["event"] == n["event"] and x["time_ms"] == n["time_ms"]
            ]
            assert same and same[0]["type"] == n["type"]
            assert same[0].get("end_time_ms") == n.get("end_time_ms")
        pieces = {m["piece"] for m in maps if m["part"] == "drums" and m["piece"]}
        total = sum(len(by[f"drums.{p}.{tier}"]["notes"]) for p in pieces)
        assert total >= len(kit["notes"])


def test_deriver_rejects_an_unknown_rule(tmp_path):
    _charts, inp, _ = run_split(tmp_path, kick_808_events())
    d = Deriver({"rule": "loudest"})
    ev = inp.events[0]
    src = {"easy": [Source("drums", "drums.easy", {"event": ev["id"], "type": "tap"}, ev)]}
    with pytest.raises(ValueError, match="unknown rule"):
        d.derive(inp, src, [{"tier": "easy", "level": 2, "nps": 1.0}])


def test_spb_is_whole_beats():
    assert SPB == int(SPB) and fraction_to_beat(Fraction(1, 2)) == [0, 1, 2]
