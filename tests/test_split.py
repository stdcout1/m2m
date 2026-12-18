"""Track SPLIT: per-instrument charts (m2m.split, split_v1) and their metrics (m2m.splitmetrics).

Uses test_selection's hand-built 16-bar lattice (drums, bass, vocals), plus a rising guitar
line for lanes. The metric checks follow bench/BENCHMARK.md: a metric is kept only if it
moves under the corruption it is meant to catch.
"""

import copy
import json
from dataclasses import replace
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest

from m2m import chartmetrics as cm
from m2m import split
from m2m import splitmetrics as sm
from m2m.audio import CanonicalAudio
from m2m.backends.select_split import DEFAULT_HOLDS, DEFAULT_INSTRUMENT_HOLDS
from m2m.pipeline import BackendSpec, load_profile
from m2m.stages import StageInputs, make_backend
from m2m.timebase import TempoMap, beat_to_fraction, fraction_to_beat
from m2m.validate import validate
from test_selection import ORIGIN, SPB, SR, build_events, doc_for, sections, tempo_map

# Since 2026-12-12 split's whole-song tiers are track H's osu! winner (`win_keys_e7.5`; the
# human: "Yes, make it the default"); split_keys_v7 keeps the 4-key charts of before.
WINNER_TIERS = [
    {"tier": "easy", "level": 2, "nps": 1.875, "max_divisor": 2},
    {"tier": "normal", "level": 4, "nps": 3.75, "max_divisor": 2},
    {"tier": "hard", "level": 7, "nps": 6.25, "max_divisor": 4},
    {"tier": "expert", "level": 9, "nps": 7.5, "max_divisor": None},
]
# split's onset gaps (rule 13): piano since 2026-12-12, guitar and vocals later that day
GAPS = {"piano": 35, "guitar": 35, "vocals": 35}
SAME_POSITION = {"piano": "keep", "guitar": "merge", "vocals": "merge"}
GAP_KEEP = {"piano": "confidence", "guitar": "confidence", "vocals": "first"}  # since C28
POOL_DIVISORS = [1, 2]  # since C30 part 2 (2026-12-13; part 1: {"bass": [1], "default": [1, 2]})
POOL_TRIM = {  # since C30 part 2 (split_pool_sparse, docs/tracks/C.md "Version 13")
    "mix_pool_offbeat_max": {"bass": 0.1},
    "mix_pool_offbeat_tiers": ["hard", "expert"],
    "mix_pool_gap_grid": True,
    "mix_pool_tier_confidence": {"easy": 0.9, "normal": 0.8},
}
# since C33 (2026-12-18; docs/tracks/C.md "Version 16"): easy and normal fill their long
# stretches from the tier above, at lattice positions within 6 ms of their grid time
POOL_FILL = {
    t: {
        "gap_s": g,
        "min_confidence": 0.65,
        "max_residual_ms": 6,
        "parts": False,
        "slot_residual_ms": 6,
    }
    for t, g in (("easy", 1.0), ("normal", 0.75))
}
WINNER_KEYS = {
    "rule": "pattern",
    "chord_share": {"easy": 0.17, "normal": 0.32, "hard": 0.43, "expert": 0.45},
    "weights": {"balance": 2.4, "one_hand": 1.2},
}

N_BEATS = 64
GUITAR_LINE = (60, 62, 64, 65, 67, 69, 71, 72)


def events_with_guitar(n_guitar_bars: int = 16) -> list[dict]:
    events = build_events()
    tm = TempoMap(tempo_map()["anchors"])
    for bar in range(n_guitar_bars):
        for k, pitch in enumerate(GUITAR_LINE):
            beat = Fraction(4 * bar) + Fraction(k, 2)
            s = tm.grid_sample(beat)
            events.append(
                {
                    "id": f"g{bar:02d}{k}",
                    "sample": s,
                    "raw_sample": s,
                    "beat": fraction_to_beat(beat),
                    "snap_divisor": beat.denominator,
                    "residual_samples": 0,
                    "on_grid": True,
                    "stem": "guitar",
                    "class": "note",
                    "pitch_midi": pitch,
                    "strength": 0.7,
                    "confidence": 0.9,
                    "timing_confidence": 0.8,
                    "timing_source": "detector",
                    "source": "events.test",
                }
            )
    events.sort(key=lambda e: (e["sample"], e["id"]))
    return events


def run_split(tmp_path, events=None, params=None, split_events=None, stems_meta=None):
    n = ORIGIN + N_BEATS * SPB + SR
    audio = CanonicalAudio(Path("none.flac"), np.zeros((n, 1), dtype=np.int16), SR)
    inp = StageInputs(
        audio=audio,
        audio_meta={},
        work_dir=tmp_path,
        stems_meta=stems_meta,
        tempo_map=tempo_map(),
        events=events if events is not None else events_with_guitar(),
        split_events=split_events,
        sections=sections(),
    )
    b = make_backend("select", "split_v1", params or {})
    out = tmp_path / "sel"
    out.mkdir(parents=True, exist_ok=True)
    charts = b.select(inp, out)
    return charts, inp, json.loads((out / "split.json").read_text())


def split_doc(charts, inp):
    doc = doc_for(charts, inp)
    doc["events"] = sorted(
        [*inp.events, *(inp.split_events or [])], key=lambda e: (e["sample"], e["id"])
    )
    doc["provenance"]["models"]["select.split_v1"] = {
        "name": "s",
        "version": "0",
        "role": "select",
        "license": "MIT",
    }
    return doc


@pytest.fixture(scope="module")
def selected(tmp_path_factory):
    return run_split(tmp_path_factory.mktemp("split"))


def test_ids_instruments_and_validation(selected):
    charts, inp, report = selected
    ids = {c["id"] for c in charts}
    for tier in ("easy", "normal", "hard", "expert"):
        assert tier in ids  # the whole-song charts stay
        for inst in ("drums", "bass", "vocals", "guitar"):
            assert f"{inst}.{tier}" in ids
    for c in charts:
        inst = split.chart_instrument(c)
        assert c["id"] == split.chart_id(inst, c["tier"])
        # the whole-song charts are heuristic_v1's own (split_v1 rule 7)
        assert c["selector"] == ("select.heuristic_v1" if inst == split.MIX else "select.split_v1")
    assert not report["instruments"]["piano"]["charted"]
    assert validate(split_doc(charts, inp), strict=True) == []


def test_notes_follow_their_own_stem(selected):
    charts, inp, _ = selected
    by_id = {e["id"]: e for e in inp.events}
    for c in charts:
        inst = split.chart_instrument(c)
        if inst == split.MIX:
            continue
        for n in c["notes"]:
            for eid in [n["event"], *n.get("merged_events", [])]:
                assert by_id[eid]["stem"] == inst, (c["id"], eid)


def test_tiers_nest_within_each_instrument(selected):
    charts, _, _ = selected
    pairs = split.consecutive_tiers(charts)
    assert pairs
    for easier, harder in pairs:
        assert split.chart_instrument(easier) == split.chart_instrument(harder)
        a = {e for n in easier["notes"] for e in [n["event"], *n.get("merged_events", [])]}
        b = {e for n in harder["notes"] for e in [n["event"], *n.get("merged_events", [])]}
        assert a <= b, (easier["id"], harder["id"])
    assert split.main_chart(charts)["id"] == "expert"


def test_drum_lanes_and_hit_limits(selected):
    charts, inp, _ = selected
    by_id = {e["id"]: e for e in inp.events}
    limits = {"easy": 1, "normal": 2, "hard": 3, "expert": 3}
    for c in charts:
        if split.chart_instrument(c) != "drums":
            continue
        per_beat: dict = {}
        for n in c["notes"]:
            e = by_id[n["event"]]
            assert n["lane"] == split.DRUM_LANES[e["class"]]
            per_beat.setdefault(tuple(e["beat"]), []).append(n["lane"])
        assert max(len(v) for v in per_beat.values()) <= limits[c["tier"]]
        assert all(len(set(v)) == len(v) for v in per_beat.values())


def test_easy_drums_prefer_snare_and_cymbal(selected):
    charts, inp, _ = selected
    by_id = {e["id"]: e for e in inp.events}
    easy = next(c for c in charts if c["id"] == "drums.easy")
    for n in easy["notes"]:
        here = {by_id[i]["class"] for i in [n["event"], *n.get("merged_events", [])]}
        if here & {"snare", "cymbal"}:
            assert by_id[n["event"]]["class"] in {"snare", "cymbal"}


# The drum charts whose holds share the chart with other lanes by default (0.7.0).
LANE_CHARTS = frozenset(
    f"drums.{tier}"
    for tier, mode in DEFAULT_INSTRUMENT_HOLDS["drums"]["hold_overlap"].items()
    if mode == "lanes"
)


def assert_holds_well_formed(charts, events, lanes=LANE_CHARTS) -> dict[str, int]:
    """Every hold ends at its own event's measured end, at least the tier's minimum length
    after its start, and no other note of its chart starts inside it; in a chart of `lanes`,
    none on the hold's own lane and no event of the held class (hold_absorb). Returns holds
    per chart."""
    by_id = {e["id"]: e for e in events}
    min_beats = DEFAULT_HOLDS["hold_min_beats"]
    count = {}
    for c in charts:
        count[c["id"]] = 0
        for n in c["notes"]:
            if n["type"] != "hold":
                continue
            count[c["id"]] += 1
            e = by_id[n["event"]]
            b, end = beat_to_fraction(e["beat"]), beat_to_fraction(n["end_beat"])
            assert end == beat_to_fraction(e["end_beat"]), (c["id"], n)
            assert end - b >= Fraction(str(min_beats[c["tier"]])), (c["id"], n)
            inside = [
                x for x in c["notes"] if b < beat_to_fraction(by_id[x["event"]]["beat"]) < end
            ]
            if c["id"] in lanes:
                assert not [x for x in inside if x["lane"] == n["lane"]], (c["id"], n)
                ids = [i for x in inside for i in [x["event"], *x.get("merged_events", [])]]
                assert all(by_id[i]["class"] != e["class"] for i in ids), (c["id"], n)
            else:
                assert not inside, (c["id"], n)
    return count


def test_holds_follow_the_default_planner(selected):
    charts, inp, _ = selected
    count = assert_holds_well_formed(charts, inp.events)
    assert count["vocals.expert"] > 0 and count["vocals.easy"] > 0
    assert sum(count[c] for c in count if c.startswith("drums.")) == 0  # no kick lengths here
    # The whole-song charts are heuristic_v1's with the same settings.
    mix = make_backend("select", "heuristic_v1", dict(DEFAULT_HOLDS))
    out = inp.work_dir / "mix_ref"
    out.mkdir(exist_ok=True)
    ref = {c["id"]: c["notes"] for c in mix.select(inp, out)}
    for c in charts:
        if split.chart_instrument(c) == split.MIX:
            assert c["notes"] == ref[c["id"]]


def kick_808_events() -> list[dict]:
    """The test lattice with an 808 under every section-A kick (2 beats, as track E's sustain
    gives a kick in the bass stem), and a crash on the first one."""
    events = events_with_guitar()
    for e in events:
        if e["class"] == "kick" and e["strength"] == 0.7:
            e["duration_samples"] = 2 * SPB
            e["end_beat"] = fraction_to_beat(beat_to_fraction(e["beat"]) + 2)
    first = next(e for e in events if e["class"] == "kick")
    crash = {**first, "id": "crash0", "class": "cymbal", "strength": 0.9}
    for k in ("duration_samples", "end_beat"):
        crash.pop(k, None)
    events.append(crash)
    events.sort(key=lambda e: (e["sample"], e["id"]))
    return events


def test_kick_808_holds_in_the_drums_chart(tmp_path):
    events = kick_808_events()
    by_id = {e["id"]: e for e in events}
    charts, inp, _ = run_split(tmp_path / "a", events)
    count = assert_holds_well_formed(charts, events)
    assert count["drums.expert"] > 0 and count["drums.easy"] > 0
    for c in charts:
        if split.chart_instrument(c) != "drums":
            continue
        for n in c["notes"]:
            if n["type"] == "hold":
                assert by_id[n["event"]]["class"] == "kick"
                assert n["lane"] == split.DRUM_LANES["kick"]
    # Easy keeps the held kick where the crash would otherwise win the single pad.
    easy = next(c for c in charts if c["id"] == "drums.easy")
    first = next(n for n in easy["notes"] if "crash0" in [n["event"], *n.get("merged_events", [])])
    assert first["type"] == "hold" and by_id[first["event"]]["class"] == "kick"
    assert validate(split_doc(charts, inp), strict=True) == []
    # Without kick holds (`hold_drum_classes` empty) the drums chart has none.
    params = {"heuristic": {**DEFAULT_HOLDS, "hold_drum_classes": []}}
    charts, _, _ = run_split(tmp_path / "b", events, params)
    count = assert_holds_well_formed(charts, events)
    assert sum(count[c] for c in count if c.startswith("drums.")) == 0


def test_drum_targets_lift_easy_to_the_default_and_spread_the_rest():
    """Rule 2 (0.6.0): drums' easy tier takes the default's easy target; the harder tiers keep
    their relative spacing above it; other instruments and busy drum parts are unchanged.
    0.6.1: a part no denser than the easy target leaves no room to spread, so the harder tiers
    take their caps (the whole part), not easy's target (one chart with it)."""
    b = make_backend("select", "split_v1", {})
    plain = make_backend("select", "split_v1", {"tier_targets": {}})

    def targets(backend, inst, nps):
        return {t["tier"]: t["nps"] for t in backend._targets(inst, nps)}

    sparse = targets(b, "drums", 3.1)  # user song 1's drums: 3.1 positions per second
    assert sparse == {"easy": 1.5, "normal": 1.9267, "hard": 2.46, "expert": 3.1}
    assert targets(plain, "drums", 3.1) == {
        "easy": 0.775,
        "normal": 1.395,
        "hard": 2.17,
        "expert": 3.1,
    }
    assert targets(b, "bass", 3.1) == targets(plain, "bass", 3.1)
    assert targets(b, "drums", 6.0) == targets(plain, "drums", 6.0)  # relative easy is 1.5
    whole = {"easy": 1.5, "normal": 3.0, "hard": 5.0, "expert": 8.0}
    assert targets(b, "drums", 1.0) == whole
    assert targets(b, "drums", 1.5) == whole
    assert targets(b, "drums", 1.6)["normal"] == 1.5267  # room again: spread, at least easy
    pinned = make_backend("select", "split_v1", {"tier_targets": {"drums": {"hard": 0.5}}})
    assert targets(pinned, "drums", 3.1)["expert"] == 3.1  # a lowered tier lifts nothing
    assert targets(pinned, "drums", 3.1)["hard"] == 1.395  # and is never below the easier one


def test_easy_drums_hold_the_default_easy_808s(tmp_path):
    """The drums' easy tier is the default's easy tier on drum-only material (as the default
    charts drums alone): the same positions and the same 808 holds, now with kit lanes."""
    events = kick_808_events()
    drums = [e for e in events if e["stem"] == "drums"]
    charts, inp, report = run_split(tmp_path / "s", events)
    assert report["instruments"]["drums"]["target_nps"]["easy"] == 1.5
    ref_dir = tmp_path / "ref"
    ref_dir.mkdir()
    ref = make_backend("select", "heuristic_v1", dict(DEFAULT_HOLDS)).select(
        replace(inp, events=drums), ref_dir
    )
    by_id = {e["id"]: e for e in events}

    def held(c):
        return {(n["event"], tuple(n["end_beat"])) for n in c["notes"] if n["type"] == "hold"}

    def starts(c):
        return {tuple(by_id[n["event"]]["beat"]) for n in c["notes"]}

    d_easy = next(c for c in ref if c["id"] == "easy")
    s_easy = next(c for c in charts if c["id"] == "drums.easy")
    assert held(d_easy) and held(s_easy) == held(d_easy)
    assert starts(s_easy) == starts(d_easy)
    assert_holds_well_formed(charts, events)
    # Relative targets alone (0.5.0) give a sparser easy tier (34 starts against 46 here;
    # on user song 1 it held 86 of the default's 142 easy 808s).
    rel, _, _ = run_split(tmp_path / "rel", events, {"tier_targets": {}})
    assert len(starts(next(c for c in rel if c["id"] == "drums.easy"))) < len(starts(d_easy))


def test_hold_metrics_match_within_the_part(tmp_path):
    """Track C's hold metrics per split chart: a drum chart's kick holds against the bass
    part's sustains (the 808s), a vocal chart's against the vocals'; never across parts."""
    events = kick_808_events()
    charts, inp, _ = run_split(tmp_path, events)
    doc = split_doc(charts, inp)
    sub_808 = [
        {**e, "stem": "bass", "class": "note", "pitch_midi": 36}
        for e in events
        if e["class"] == "kick" and "end_beat" in e
    ]
    vocals = [e for e in events if e["stem"] == "vocals"]

    def truth(evs):
        return {"audio": doc["audio"], "events": evs, "tempo_map": doc["tempo_map"]}

    both = sm.hold_scores(doc, truth(sub_808 + vocals))
    for inst in ("drums", "vocals"):
        row = both[inst]["expert"]
        assert row["holds"] > 0
        assert row["hold_precision_10ms"] == 1.0 and row["hold_spill"] < 0.01, inst
    assert both["drums"]["easy"]["hold_recall_50ms"] == 1.0  # every 808 of 2 beats is held
    # Each part only against its own sustains: swap them away and nothing matches.
    only_808 = sm.hold_scores(doc, truth(sub_808))
    only_vocals = sm.hold_scores(doc, truth(vocals))
    assert only_808["vocals"]["expert"]["hold_precision_50ms"] == 0.0
    assert only_vocals["drums"]["expert"]["hold_precision_50ms"] == 0.0
    # Holds turned into taps: no holds, recall falls to zero (C's own corruption).
    tapped = split_doc(charts, inp)
    for c in tapped["charts"]:
        for n in c["notes"]:
            if n["type"] == "hold":
                n["type"] = "tap"
                del n["end_beat"]
    gone = sm.hold_scores(tapped, truth(sub_808 + vocals))
    assert gone["drums"]["easy"]["holds"] == 0 and gone["drums"]["easy"]["hold_recall_50ms"] == 0
    # Pooled over songs as the split tables show them.
    rows = [{"holdm": both["drums"]["expert"]}, {"holdm": only_vocals["drums"]["expert"]}]
    p = sm.pooled_holds(rows)
    assert p["n_holds"] == 2 * both["drums"]["expert"]["holds"]
    assert p["hold_precision_10ms"] == 0.5


def test_a_drum_charts_crash_holds_match_the_drum_parts_rings(tmp_path):
    """bench/BENCHMARK.md, `part_hold_*`: a drum chart's kick holds match the bass part's
    sustains, its cymbal holds the drum part's crash rings (track H's finding: they were
    matched to the bass part's alone, so every crash hold was spill). A truth that measures no
    ring (Tier B's) leaves the crash holds unscored, never spill."""
    events = kick_808_events()
    crash = next(e for e in events if e["id"] == "crash0")
    crash["duration_samples"] = 2 * SPB  # its ring (m2m.ring's length)
    crash["end_beat"] = fraction_to_beat(beat_to_fraction(crash["beat"]) + 2)
    charts, inp, _ = run_split(tmp_path, events, load_profile("split").select.params)
    doc = split_doc(charts, inp)
    by_id = {e["id"]: e for e in doc["events"]}
    expert = next(c for c in doc["charts"] if c["id"] == "drums.expert")
    held = [by_id[n["event"]]["class"] for n in expert["notes"] if n["type"] == "hold"]
    assert "cymbal" in held and "kick" in held  # the default holds crashes and 808 kicks
    sub_808 = [
        {**e, "stem": "bass", "class": "note", "pitch_midi": 36}
        for e in events
        if e["class"] == "kick" and "end_beat" in e
    ]

    def truth(evs):
        return {"audio": doc["audio"], "events": evs, "tempo_map": doc["tempo_map"]}

    # Tier B: the truth gives no cymbal a length. The crash hold is unscored, not spill.
    row = sm.hold_scores(doc, truth(sub_808))["drums"]["expert"]
    before = row["_hold_match"]
    assert row["holds_unscored"] == held.count("cymbal")
    assert row["hold_precision_10ms"] == 1.0 and row["hold_spill"] < 0.01
    assert row["holds"] == len(held)  # still a hold of the chart
    # The ring in the truth (tier_a_ring): the crash hold matches it, the kicks their 808s.
    ring = {**crash, "id": "t_crash"}
    row = sm.hold_scores(doc, truth(sub_808 + [ring]))["drums"]["expert"]
    assert row["holds_unscored"] == 0
    assert row["hold_precision_10ms"] == 1.0 and row["hold_spill"] < 0.01
    raw = row["_hold_match"]  # one sound more, and matched
    assert raw["n_sustains"] == before["n_sustains"] + 1
    assert raw["recall"][10] == before["recall"][10] + 1
    # A ring that ends a beat early: the crash hold misses it and spills past it.
    short = {**ring, "duration_samples": SPB}
    row = sm.hold_scores(doc, truth(sub_808 + [short]))["drums"]["expert"]
    assert row["hold_precision_10ms"] == (len(held) - 1) / len(held)
    assert row["hold_spill"] > 0.05
    # Families still apart: the crash's ring is no 808 for a kick hold starting with it, and
    # an 808 none for the crash hold (the ring alone, as a bass note: neither matches).
    assert cm.sound_family("drums", "cymbal") == "drums"
    assert cm.sound_family("drums", "kick") == "bass"
    as_808 = {**ring, "stem": "bass", "class": "note", "pitch_midi": 36}
    row = sm.hold_scores(doc, truth(sub_808 + [as_808]))["drums"]["expert"]
    assert row["holds_unscored"] == held.count("cymbal")  # no drum ring in the truth
    # Whole-song charts follow the same families (chartmetrics.hold_rows).
    assert cm.scored_families([(0, 1, "bass", "bass")]) == {"bass", "melodic"}
    assert cm.scored_families([(0, 1, "drums", "drums")]) is None


def test_ring_truth_beside_the_truth_scores_tier_bs_crash_holds(tmp_path):
    """Tier B's truths give no cymbal a length, so a drums chart's crash holds are unscored
    there; track E's ring truth beside the case's truth (truth.rings.json) gives the truth's
    cymbal events their rings (splitmetrics.with_ring_truth), and the crash holds are scored."""
    events = kick_808_events()
    crash = next(e for e in events if e["id"] == "crash0")
    crash["duration_samples"] = 2 * SPB
    crash["end_beat"] = fraction_to_beat(beat_to_fraction(crash["beat"]) + 2)
    charts, inp, _ = run_split(tmp_path / "s", events, load_profile("split").select.params)
    doc = split_doc(charts, inp)
    pcm = "ab" * 32
    sub_808 = [
        {**e, "stem": "bass", "class": "note", "pitch_midi": 36}
        for e in events
        if e["class"] == "kick" and "end_beat" in e
    ]
    t_crash = {k: v for k, v in crash.items() if k not in ("duration_samples", "end_beat")}
    t_crash["id"] = "t_crash"
    truth = {
        "audio": {**doc["audio"], "pcm_sha256": pcm},
        "events": [*sub_808, t_crash],
        "tempo_map": doc["tempo_map"],
    }
    case = tmp_path / "case"
    case.mkdir()
    # no ring truth: the truth as it is, the crash hold unscored
    same, n = sm.with_ring_truth(truth, case)
    assert same is truth and n == 0
    assert sm.hold_scores(doc, truth)["drums"]["expert"]["holds_unscored"] == 1
    rings = {"truth_pcm_sha256": pcm, "events": {"t_crash": {"duration_samples": 2 * SPB}}}
    (case / sm.RING_TRUTH).write_text(json.dumps(rings))
    ringed, n = sm.with_ring_truth(truth, case)
    assert n == 1 and "duration_samples" not in t_crash  # the truth itself is not changed
    row = sm.hold_scores(doc, ringed)["drums"]["expert"]
    assert row["holds_unscored"] == 0 and row["hold_precision_10ms"] == 1.0
    assert row["hold_spill"] < 0.01
    # measured, and no crash ring in the song: the crash hold is scored, a false one
    (case / sm.RING_TRUTH).write_text(json.dumps({**rings, "events": {}}))
    empty, n = sm.with_ring_truth(truth, case)
    row = sm.hold_scores(doc, empty)["drums"]["expert"]
    assert n == 0 and row["holds_unscored"] == 0
    assert row["hold_precision_10ms"] < 1.0 and row["hold_spill"] > 0.05
    # written for other audio, or naming an event that is no drum cymbal: refused
    (case / sm.RING_TRUTH).write_text(json.dumps({**rings, "truth_pcm_sha256": "cd" * 32}))
    with pytest.raises(ValueError, match="other audio"):
        sm.with_ring_truth(truth, case)
    kick = next(e["id"] for e in sub_808)
    bad = {**rings, "events": {kick: {"duration_samples": SPB}}}
    (case / sm.RING_TRUTH).write_text(json.dumps(bad))
    with pytest.raises(ValueError, match="no drum cymbal"):
        sm.with_ring_truth(truth, case)


def test_whole_song_charts_ignore_split_only_events(tmp_path):
    """Split-only events (a profile's split_only event backends) feed the instruments' charts
    only: the whole-song charts are heuristic_v1's own on `events`, as the profile without
    them gives (rule 7)."""
    every = events_with_guitar()
    guitar = [e for e in every if e["stem"] == "guitar"]
    rest = [e for e in every if e["stem"] != "guitar"]
    charts, inp, report = run_split(tmp_path / "split", rest, split_events=guitar)
    assert report["events"] == len(rest) and report["split_only_events"] == len(guitar)
    ref_dir = tmp_path / "ref"
    ref_dir.mkdir()
    ref = make_backend("select", "heuristic_v1", dict(DEFAULT_HOLDS)).select(
        replace(inp, split_events=None), ref_dir
    )
    mix = [c for c in charts if split.chart_instrument(c) == split.MIX]
    assert mix == ref  # whole charts: notes, holds, stats, time basis, selector
    assert {c["selector"] for c in mix} == {"select.heuristic_v1"}
    assert {c["time_basis"] for c in mix} == {"grid"}
    # The guitar's charts come from the split-only events.
    g = [c for c in charts if split.chart_instrument(c) == "guitar"]
    assert len(g) == 4 and all(c["notes"] for c in g)
    assert {n["event"] for c in g for n in c["notes"]} <= {e["id"] for e in guitar}
    # With the guitar among `events`, the whole-song charts would choose it too.
    charts_all, _, _ = run_split(tmp_path / "all", every)
    mix_all = [c for c in charts_all if split.chart_instrument(c) == split.MIX]
    assert mix_all != mix
    assert validate(split_doc(charts, inp), strict=True) == []
    # Measured time for the instruments does not reach the whole-song charts.
    timed, _, _ = run_split(tmp_path / "m", rest, {"time_basis": "measured"}, guitar)
    assert [c for c in timed if split.chart_instrument(c) == split.MIX] == ref
    # The pipeline records the whole-song charts' selector in provenance.models.
    b = make_backend("select", "split_v1", {})
    assert [x.model_id for x in b.inner_backends()] == ["select.heuristic_v1"]
    assert make_backend("select", "split_v1", {"mix_charts": False}).inner_backends() == []


def test_instruments_whose_stems_are_empty_get_no_charts(tmp_path):
    meta = {
        "stems": {
            "drums": {"energy": False},
            "bass": {"energy": True},
            "vocals": {"energy": True},
            "guitar": {"energy": True},
            "piano": {"energy": False},
        }
    }
    charts, _, report = run_split(tmp_path, stems_meta=meta)
    charted = {split.chart_instrument(c) for c in charts}
    assert "drums" not in charted and {"bass", "vocals", "guitar", split.MIX} <= charted
    row = report["instruments"]["drums"]
    assert row["eligible_positions"] >= 16 and not row["charted"]
    assert row["stems_with_energy"] == []
    assert report["instruments"]["bass"]["stems_with_energy"] == ["bass"]
    # Without separated stems there is nothing to judge: the drums are charted.
    charts, _, report = run_split(tmp_path / "none", stems_meta={"stems": {}})
    assert "drums" in {split.chart_instrument(c) for c in charts}
    assert "stems_with_energy" not in report["instruments"]["drums"]


def test_split_profile_is_bp_only_with_bass_808s():
    """`split` (docs/DECISIONS.md, "Version 2: split beatmaps") is split_bp_only with track E's
    bass-stem 808 notes and, since 2026-12-11, track V's vowel-onset vocals (events and the vocals'
    sync convention), track E's crash lengths, and track B's bass late window and guitar onset
    floor, and nothing else. split_vocal_fluxpair keeps the vocals of before, split_ring_off the
    cymbals, split_late_floor_off the bass and guitar."""
    split, b808, bp_only, periodic, flux = (
        load_profile(n)
        for n in (
            "split",
            "split_bass808",
            "split_bp_only",
            "split_vocal_periodic",
            "split_vocal_fluxpair",
        )
    )
    for k in ("stems", "tempo", "structure"):
        assert getattr(split, k) == getattr(b808, k), k
    # Since 2026-12-11 crash ring-outs (track E): split_bass808's lattice plus `ring` (its
    # defaults: crashes only), and the drums chart holds cymbal lengths (split_v1's drum
    # defaults otherwise; the whole-song charts hold kicks only). split_ring_off keeps the
    # lattice and selector of before.
    # Since 2026-12-11 track B's late window for the bass (split_v1 `late_window`) and guitar
    # onset floor (instrument_holds.guitar.min_confidence). split_late_floor_off keeps the bass
    # and guitar of before, and is split otherwise.
    params = copy.deepcopy(split.select.params)
    holds = params.pop("instrument_holds")
    drums = holds.pop("drums")
    assert drums == {**DEFAULT_INSTRUMENT_HOLDS["drums"], "hold_drum_classes": ["kick", "cymbal"]}
    assert holds == {"guitar": {"min_confidence": 0.65}}
    assert params.pop("late_window") == ["bass"]
    # Since 2026-12-11 (clip 3) the ride on the hi-hat's lane (track C); split_ridden_taps keeps
    # the cymbals of before.
    assert params.pop("ride_lane") is True
    # Since 2026-12-11 the whole-song charts on 4 keys, lane rule pattern (track C, split_v1
    # `keys`); split_one_lane keeps the one-lane whole-song charts of before.
    assert params.pop("keys") == WINNER_KEYS
    # Since 2026-12-12 the whole-song tiers at the osu! winner's targets (split_keys_v7: before)
    assert params.pop("heuristic") == {**DEFAULT_HOLDS, "tiers": WINNER_TIERS}
    # Since 2026-12-12 piano, guitar and vocal onsets at different grid positions within 35 ms
    # are one (track C, split_v1 rule 13); split_no_onset_gap keeps the parts of before.
    assert params.pop("onset_gap_ms") == GAPS
    assert params.pop("onset_gap_keep") == GAP_KEEP
    assert params.pop("onset_gap_same_position") == SAME_POSITION
    # Since 2026-12-12 the parts' onsets on beats and 8ths in the whole-song pool (track C,
    # split_v1 rule 7), trimmed since 2026-12-13 (a sparse bass's 8ths in hard and expert, gap
    # groups on the grid, floors in easy and normal); split_pool_bass_beats keeps the pool of
    # 2026-12-12, split_lattice_pool the pool of before.
    assert params.pop("mix_pool") == "parts"
    assert params.pop("mix_pool_divisors") == POOL_DIVISORS
    assert {k: params.pop(k) for k in POOL_TRIM} == POOL_TRIM
    # Since 2026-12-18 easy and normal fill their long stretches at lattice positions (C33);
    # split_no_fill keeps the charts of before.
    assert params.pop("mix_pool_fill") == POOL_FILL
    assert params == b808.select.params and split.select.backend == b808.select.backend
    before = load_profile("split_late_floor_off")
    assert before.select.params == {
        **params,
        "ride_lane": True,
        "keys": WINNER_KEYS,
        "heuristic": {**DEFAULT_HOLDS, "tiers": WINNER_TIERS},
        "onset_gap_ms": GAPS,
        "onset_gap_keep": GAP_KEEP,
        "onset_gap_same_position": SAME_POSITION,
        "mix_pool": "parts",
        "mix_pool_divisors": POOL_DIVISORS,
        **POOL_TRIM,
        "mix_pool_fill": POOL_FILL,
        "instrument_holds": {"drums": drums},
    }
    taps = load_profile("split_ridden_taps")
    assert taps.select.params == {k: v for k, v in split.select.params.items() if k != "ride_lane"}
    assert taps.lattice["ring"]["crash"]["sustain_db"] is None
    assert taps.lattice["ring"]["crash"]["restrike_db"] == 5.0
    assert {k: v for k, v in taps.lattice.items() if k != "ring"} == {
        k: v for k, v in split.lattice.items() if k != "ring"
    }
    for k in ("stems", "tempo", "events", "lattice", "structure", "sync_convention"):
        assert getattr(before, k) == getattr(split, k), k
    ring_off = load_profile("split_ring_off")
    assert split.lattice == {**b808.lattice, "ring": load_profile("long_ring").lattice["ring"]}
    assert split.lattice["ring"]["classes"] == ["cymbal"] and split.lattice["ring"]["crash"]
    assert ring_off.lattice == b808.lattice
    assert ring_off.events == split.events and ring_off.sync_convention == split.sync_convention
    ring_params = dict(ring_off.select.params)
    assert ring_params.pop("instrument_holds") == {
        "drums": DEFAULT_INSTRUMENT_HOLDS["drums"],
        "guitar": {"min_confidence": 0.65},
    }
    assert ring_params == {**params, "late_window": ["bass"]}
    one_lane = load_profile("split_one_lane")
    assert one_lane.select.params == {k: v for k, v in split.select.params.items() if k != "keys"}
    for k in ("stems", "tempo", "events", "lattice", "structure", "sync_convention"):
        assert getattr(one_lane, k) == getattr(split, k), k
    assert split.events == periodic.events
    assert [e.backend for e in split.events] == ["adtof_mix", "bp_attack", "vocal_bp_periodic"]
    assert "vocals" not in split.events[1].params["stems"]
    assert split.sync_convention["per_instrument"]["vocals"]["reference"] == "perceptual_attack"
    assert flux.events == b808.events
    assert flux.sync_convention == b808.sync_convention | {"per_instrument": {}}
    for k in ("stems", "tempo", "events", "structure", "select", "sync_convention"):
        assert getattr(b808, k) == getattr(bp_only, k), k
    lat = dict(b808.lattice)
    assert lat["sustain"]["bass_events"] is True
    assert bp_only.lattice["sustain"]["bass_events"] is False
    lat["sustain"] = {**lat["sustain"], "bass_events": False}
    assert lat == bp_only.lattice


def test_split_bp_only_is_the_winner_without_other():
    """`split_bp_only` (the shipped `split` until track E's bass 808s): split_bp_attack_mixed,
    the per-instrument winner, charting drums, bass, guitar, piano and vocals; its whole-song
    charts take everything from the whole-song profile (the default's whole-song charts;
    holds_kick808_absorb since split_v1 0.7.0)."""
    prof, winner, default = (
        load_profile(n) for n in ("split_bp_only", "split_bp_attack_mixed", "holds_kick808_absorb")
    )
    sel = prof.select.params
    assert prof.select.backend == "split_v1" and winner.select.backend == "split_v1"
    assert sel["instruments"] == ["drums", "bass", "guitar", "piano", "vocals"]
    assert sel["off_grid"] == [i for i in winner.select.params["off_grid"] if i != "other"]
    assert sel["time_basis"] == winner.select.params["time_basis"] == "measured"
    assert prof.events == winner.events
    for k in ("stems", "tempo", "structure", "lattice", "sync_convention"):
        assert getattr(prof, k) == getattr(default, k), k
    assert [e for e in prof.events if not e.split_only] == list(default.events)
    assert [e.backend for e in prof.events if e.split_only] == ["bp_attack"]
    assert default.select == BackendSpec("heuristic_v1", DEFAULT_HOLDS)
    b = make_backend("select", "split_v1", sel)
    assert b.params["heuristic"] == default.select.params


def test_split_only_is_for_event_backends():
    assert BackendSpec.parse({"backend": "x", "split_only": True}).as_dict()["split_only"]
    assert "split_only" not in BackendSpec.parse({"backend": "x"}).as_dict()  # hashes keep
    with pytest.raises(ValueError):
        BackendSpec.parse({"backend": "x", "split_only": "yes"})


def test_pitched_lanes_follow_the_contour(selected):
    charts, inp, _ = selected
    by_id = {e["id"]: e for e in inp.events}
    expert = next(c for c in charts if c["id"] == "guitar.expert")
    assert expert["stats"]["lanes"]["count"] == 5
    lane_of_pitch: dict = {}
    for n in expert["notes"]:
        e = by_id[n["event"]]
        lane_of_pitch.setdefault(e["pitch_midi"], set()).add(n["lane"])
    # 8 pitches over 5 lanes: lanes never go down as pitch goes up, and use the full range.
    lanes = [min(lane_of_pitch[p]) for p in sorted(lane_of_pitch)]
    assert lanes == sorted(lanes) and lanes[0] == 0 and lanes[-1] == 4
    easy = next(c for c in charts if c["id"] == "guitar.easy")
    assert {n["lane"] for n in easy["notes"]} <= {0, 1, 2}


def test_presence_needs_enough_notes(tmp_path):
    events = events_with_guitar(n_guitar_bars=1)  # 8 guitar notes: below min_slots
    charts, _, report = run_split(tmp_path, events)
    assert not report["instruments"]["guitar"]["charted"]
    assert not any(split.chart_instrument(c) == "guitar" for c in charts)


def test_lead_follows_the_most_salient_line(tmp_path):
    charts, _, report = run_split(tmp_path, params={"lead_chart": True, "mix_charts": False})
    assert {c["id"] for c in charts if split.chart_instrument(c) == split.LEAD}
    # Vocals play only in the A sections; the guitar plays throughout at higher salience.
    assert {w["instrument"] for w in report["lead"]} <= {"vocals", "guitar"}
    assert all(split.chart_instrument(c) != split.MIX for c in charts)


def test_off_grid_events_with_measured_time(tmp_path):
    charts, inp, _ = run_split(
        tmp_path, params={"off_grid": True, "time_basis": "measured", "mix_charts": False}
    )
    by_id = {e["id"]: e for e in inp.events}
    expert = next(c for c in charts if c["id"] == "drums.expert")
    assert expert["time_basis"] == "measured"
    assert any(not by_id[n["event"]]["on_grid"] for n in expert["notes"])
    assert validate(split_doc(charts, inp), strict=True) == []


def test_off_grid_per_instrument(tmp_path):
    """A list takes off-grid events for those instruments only; each instrument's charts
    equal those of the run that sets `off_grid` the same way for every instrument."""
    base = {"time_basis": "measured", "mix_charts": False}
    pitched = ["bass", "guitar", "vocals"]
    runs = {
        k: run_split(tmp_path / k, params={**base, "off_grid": v})[:2]
        for k, v in (("all", True), ("none", False), ("drums", ["drums"]), ("pitched", pitched))
    }

    def notes(run, inst):
        return {c["id"]: c["notes"] for c in runs[run][0] if split.chart_instrument(c) == inst}

    assert notes("all", "drums") != notes("none", "drums")  # the fixture has off-grid drums
    assert notes("drums", "drums") == notes("all", "drums")
    assert notes("pitched", "drums") == notes("none", "drums")
    for inst in pitched:
        assert notes("drums", inst) == notes("none", inst)
        assert notes("pitched", inst) == notes("all", inst)
    charts, inp = runs["pitched"]
    by_id = {e["id"]: e for e in inp.events}
    drums = next(c for c in charts if c["id"] == "drums.expert")
    assert all(by_id[n["event"]]["on_grid"] for n in drums["notes"])
    assert validate(split_doc(charts, inp), strict=True) == []


def _late_bass(events: list[dict], late_ms: float) -> list[dict]:
    """The fixture with its bass played `late_ms` behind the beat (off the grid), except every
    fourth note, which is 45 ms late, and every seventh, 20 ms early."""
    out, k = [], 0
    for e in events:
        if e["stem"] == "bass":
            ms = -20.0 if k % 7 == 3 else 45.0 if k % 4 == 1 else late_ms
            d = round(ms * SR / 1000)
            e = {**e, "sample": e["sample"] + d, "raw_sample": e["raw_sample"] + d}
            e["residual_samples"] = e["residual_samples"] + d
            e["on_grid"] = abs(e["residual_samples"]) <= round(12 * SR / 1000)
            k += 1
        out.append(e)
    return sorted(out, key=lambda e: (e["sample"], e["id"]))


def test_late_window_adds_a_late_part_only(tmp_path):
    """`late_window` (track B): a bass that sits 20 ms behind the beat is charted at its
    measured times within its lag plus tau; notes later than that, or early, stay out; a
    bass on the beat gets the charts it gets without the window."""
    base = {"time_basis": "measured", "mix_charts": False}
    late = _late_bass(events_with_guitar(), 20.0)
    by_id = {e["id"]: e for e in late}
    assert sum(1 for e in late if e["stem"] == "bass") >= 16

    def bass(charts):
        return {c["id"]: c["notes"] for c in charts if split.chart_instrument(c) == "bass"}

    plain, _inp, _r = run_split(tmp_path / "plain", events=late, params=base)
    win, inp, report = run_split(
        tmp_path / "win", events=late, params={**base, "late_window": ["bass"]}
    )
    row = report["late_window"]["bass"]
    assert row["lag_ms"] == pytest.approx(20.0, abs=0.1)
    assert row["limit_ms"] == pytest.approx(32.0, abs=0.1)
    assert row["added"] > 0
    assert not bass(plain)  # no bass event is on the grid: too few positions to chart
    expert = next(c for c in win if c["id"] == "bass.expert")
    res = [by_id[n["event"]]["residual_samples"] * 1000 / SR for n in expert["notes"]]
    assert res and all(19.0 < r < 21.0 for r in res)  # neither the 45 ms nor the early ones
    assert validate(split_doc(win, inp), strict=True) == []
    # Other instruments are untouched.
    others = {c["id"]: c["notes"] for c in plain if split.chart_instrument(c) != "bass"}
    assert others == {c["id"]: c["notes"] for c in win if split.chart_instrument(c) != "bass"}
    # On the beat: the lag is not positive, so the charts are those without the window.
    on = events_with_guitar()
    a = run_split(tmp_path / "on_plain", events=on, params=base)
    b = run_split(tmp_path / "on_win", events=on, params={**base, "late_window": ["bass"]})
    assert [c["notes"] for c in a[0]] == [c["notes"] for c in b[0]]
    assert b[2]["late_window"]["bass"]["limit_ms"] is None


# ------------------------------------------------------------------------------------ #
# Metrics and their corruption checks
# ------------------------------------------------------------------------------------ #


def truth_doc(inp) -> dict:
    return {"audio": {"sample_rate": SR}, "events": inp.events}


@pytest.fixture(scope="module")
def scored(tmp_path_factory):
    charts, inp, _ = run_split(
        tmp_path_factory.mktemp("m"), params={"time_basis": "measured", "mix_charts": False}
    )
    doc = split_doc(charts, inp)
    truth = truth_doc(inp)
    parts = ("drums", "bass", "vocals", "guitar")
    return doc, truth, parts, sm.score_song(doc, truth, parts)


def test_perfect_charts_score_perfectly(scored):
    _doc, _truth, _parts, song = scored
    for inst in ("drums", "bass", "guitar"):
        row = sm.pooled([song[inst]["tiers"]["expert"]])
        assert row["precision_5ms"] == 1.0, inst
        assert row["bleed_rate"] == 0.0
    g = sm.pooled([song["guitar"]["tiers"]["expert"]])
    # 8 pitches on 5 lanes: some steps flatten, none reverses, repeats keep their lane.
    assert g["lane_reversal_rate"] == 0.0 and g["lane_contour_agreement"] >= 0.5
    d = sm.pooled([song["drums"]["tiers"]["expert"]])
    assert d["drum_lane_accuracy"] == 1.0
    assert sm.presence([song])["presence_f1"] == 1.0


def _expert(doc, inst):
    return next(c for c in sm.song_charts(doc)[inst] if c.tier == "expert")


def test_metrics_move_under_their_corruptions(scored):
    doc, truth, _parts, _song = scored
    tev = truth["events"]
    for inst in ("drums", "guitar", "bass"):
        own = sm.truth_onsets(tev, inst, SR)
        others = sm.truth_onsets(tev, {"drums", "bass", "vocals", "guitar"} - {inst}, SR)
        c = _expert(doc, inst)
        base = sm.pooled([sm.score_chart(c, own, others, SR)])
        # A whole-chart shift: precision at the tolerances it exceeds, and the bias.
        for ms, tol in ((15, 10), (30, 20), (60, 50)):
            r = sm.pooled([sm.score_chart(sm.corrupt_shift(c, ms, SR), own, others, SR)])
            assert r[f"precision_{tol}ms"] < base[f"precision_{tol}ms"], (inst, ms)
        r = sm.pooled([sm.score_chart(sm.corrupt_shift(c, 3, SR), own, others, SR)])
        assert r["timing_bias_ms"] == pytest.approx(base["timing_bias_ms"] + 3, abs=0.2)
        # Jitter of +-10/20/30 ms costs F1 at 5 ms, and at 10 ms once it can exceed 10 ms
        # (ChartGenEval's check); the timing spread grows with it.
        p95 = base["timing_p95_ms"]
        for ms in (10, 20, 30):
            r = sm.pooled([sm.score_chart(sm.corrupt_jitter(c, ms, SR), own, others, SR)])
            assert r["f1_5ms"] < base["f1_5ms"], (inst, ms)
            assert ms == 10 or r["f1_10ms"] < base["f1_10ms"], (inst, ms)
            assert r["timing_p95_ms"] > p95, (inst, ms)
            p95 = r["timing_p95_ms"]
        # Dropping notes costs recall, not precision.
        r = sm.pooled([sm.score_chart(sm.corrupt_drop(c, 0.5), own, others, SR)])
        assert r["recall_50ms"] < base["recall_50ms"]
        assert r["precision_50ms"] == base["precision_50ms"]
    # Another instrument's chart scored as this one: precision falls, bleed rises.
    g = _expert(doc, "guitar")
    own = sm.truth_onsets(tev, "bass", SR)
    others = sm.truth_onsets(tev, {"drums", "vocals", "guitar"}, SR)
    r = sm.pooled([sm.score_chart(g, own, others, SR)])
    assert r["precision_50ms"] < 0.6 and r["bleed_rate"] > 0.3
    # Random lanes: contour agreement and drum lane accuracy fall.
    own_g = sm.truth_onsets(tev, "guitar", SR)
    base_g = sm.pooled([sm.score_chart(g, own_g, [], SR)])
    r = sm.pooled([sm.score_chart(sm.corrupt_lanes(g, seed=1), own_g, [], SR)])
    assert r["lane_contour_agreement"] < base_g["lane_contour_agreement"]
    assert r["lane_reversal_rate"] > 0.2
    d = _expert(doc, "drums")
    own_d = sm.truth_onsets(tev, "drums", SR)
    r = sm.pooled([sm.score_chart(sm.corrupt_lanes(d, seed=1), own_d, [], SR)])
    assert r["drum_lane_accuracy"] < 0.7
    # Holds where the truth is short: hold precision falls.
    r = sm.pooled([sm.score_chart(sm.corrupt_holds(d, 2 * SPB), own_d, [], SR)])
    assert r["holds"] > 0 and r["hold_precision"] < 0.2


def test_presence_counts_missing_and_extra_charts(scored):
    doc, truth, parts, _song = scored
    d2 = copy.deepcopy(doc)
    d2["charts"] = [c for c in d2["charts"] if split.chart_instrument(c) != "guitar"]
    p = sm.presence([sm.score_song(d2, truth, parts)])
    assert p["presence_recall"] < 1.0 and p["presence_precision"] == 1.0
    t2 = {**truth, "events": [e for e in truth["events"] if e["stem"] != "bass"]}
    p = sm.presence([sm.score_song(doc, t2, parts)])
    assert p["presence_precision"] < 1.0


def test_truth_onsets_merge_and_tightness():
    evs = [
        {
            "sample": 1000,
            "stem": "guitar",
            "class": "note",
            "pitch_midi": 60,
            "source": "truth.slakh",
        },
        {
            "sample": 1050,
            "stem": "guitar",
            "class": "note",
            "pitch_midi": 64,
            "source": "truth.slakh",
        },
        {
            "sample": 5000,
            "stem": "guitar",
            "class": "note",
            "pitch_midi": 62,
            "source": "truth.slakh_loose",
        },
        {
            "sample": 9000,
            "stem": "other",
            "class": "pad",
            "pitch_midi": 50,
            "source": "truth.slakh",
        },
    ]
    on = sm.truth_onsets(evs, "guitar", SR)  # 50 samples at 8 kHz = 6 ms: one strum
    assert [o.sample for o in on] == [1000, 5000]
    assert on[0].pitches == (60, 64) and on[0].tight and not on[1].tight
    assert not sm.truth_onsets(evs, "other", SR)[0].tight  # a soft attack


def test_chart_notes_within_the_merge_window_are_one_onset():
    # Judged on measured time, a kick and a hi-hat of one hit sit 3 ms apart: one onset, as
    # the truth counts it, not a second, false one.
    def ev(i, sample, cls):
        return {"id": i, "sample": sample, "beat": fraction_to_beat(Fraction(0)), "class": cls}

    by_id = {"a": ev("a", 1000, "kick"), "b": ev("b", 1024, "hihat"), "c": ev("c", 5000, "snare")}
    chart = {
        "id": "drums.expert",
        "tier": "expert",
        "level": 9,
        "time_basis": "measured",
        "notes": [
            {"event": "a", "type": "tap", "lane": 0},
            {"event": "b", "type": "tap", "lane": 2},
            {"event": "c", "type": "tap", "lane": 1},
        ],
        "stats": {"instrument": "drums"},
    }
    co = sm.chart_onsets(chart, by_id, tempo_map(), SR)
    assert [o.sample for o in co.onsets] == [1000, 5000]
    assert co.onsets[0].lanes == (0, 2) and co.onsets[0].classes == ("hihat", "kick")


def test_beats_are_exact():
    assert beat_to_fraction(fraction_to_beat(Fraction(7, 3))) == Fraction(7, 3)


def test_an_empty_tier_still_gets_its_lane_scheme():
    from m2m.timebase import BarGrid

    b = make_backend("select", "split_v1", {})
    tm = tempo_map()
    chart = {"id": "bass.easy", "tier": "easy", "level": 2, "notes": [], "stats": {}}
    b._lanes(chart, "bass", {}, BarGrid(tm["time_signatures"]))
    assert chart["notes"] == [] and chart["stats"]["lanes"]["count"] == 3


ABSORB_DRUMS = {
    "drums": {
        "hold_overlap": {"easy": "none", "normal": "lanes", "hard": "lanes", "expert": "lanes"},
        "hold_absorb": {"normal": True, "hard": True, "expert": True},
    }
}


def test_drum_holds_continue_through_inner_kicks_on_other_lanes(tmp_path):
    """A kick's 808 that continues through the next kick (m2m.sustain 0.3.0): with kit lanes
    and `hold_absorb`, the drums chart holds it on the kick lane, drops the kick inside it
    (the hold's own lane) and keeps the snare and hi-hats inside on theirs. The whole-song
    charts stay heuristic_v1's with `heuristic`."""
    events = events_with_guitar()
    for e in events:
        b = beat_to_fraction(e["beat"])
        if e["class"] == "kick" and b % 4 == 0 and (b // 16) % 2 == 1:
            e["duration_samples"] = 3 * SPB
            e["end_beat"] = fraction_to_beat(b + 3)
    by_id = {e["id"]: e for e in events}
    charts, inp, _ = run_split(tmp_path / "a", events, {"instrument_holds": ABSORB_DRUMS})
    plain, _, _ = run_split(tmp_path / "b", events, {"instrument_holds": {}})  # 0.6.1's drums
    default, _, _ = run_split(tmp_path / "c", events)  # 0.7.0: absorbs in easy too
    drums = {c["tier"]: c for c in charts if split.chart_instrument(c) == "drums"}
    for tier in ("normal", "hard", "expert"):
        c = drums[tier]
        holds = [n for n in c["notes"] if n["type"] == "hold"]
        assert holds and all(n["lane"] == split.DRUM_LANES["kick"] for n in holds)
        assert cm.hold_lane_overlap(c, by_id) == 0.0
        assert cm.hold_overlap(c, by_id) == 1.0  # other pieces play inside on their lanes
        lanes_inside = set()
        for h in holds:
            b, end = beat_to_fraction(by_id[h["event"]]["beat"]), beat_to_fraction(h["end_beat"])
            lanes_inside |= {
                n["lane"]
                for n in c["notes"]
                if b < beat_to_fraction(by_id[n["event"]]["beat"]) < end
            }
        assert split.DRUM_LANES["kick"] not in lanes_inside
        assert {split.DRUM_LANES["snare"], split.DRUM_LANES["hihat"]} <= lanes_inside
    plain_drums = {c["tier"]: c for c in plain if split.chart_instrument(c) == "drums"}
    assert not [n for n in plain_drums["expert"]["notes"] if n["type"] == "hold"]

    def ids(c):
        return {i for n in c["notes"] for i in [n["event"], *n.get("merged_events", [])]}

    order = ["easy", "normal", "hard", "expert"]
    for easier, harder in zip(order, order[1:], strict=False):
        assert ids(drums[easier]) <= ids(drums[harder])
    for c in charts:  # the whole-song charts are `heuristic`'s alone
        if split.chart_instrument(c) == split.MIX:
            assert c == next(x for x in plain if x["id"] == c["id"])
    by_chart = {c["id"]: c for c in default}
    for tier in ("normal", "hard", "expert"):  # easy never changes a harder tier
        assert by_chart[f"drums.{tier}"] == drums[tier]
    assert_holds_well_formed(default, events)
    assert validate(split_doc(charts, inp), strict=True) == []


@pytest.mark.parametrize(
    "name", ["split_drums_absorb", "split_absorb", "split_floor90_drums_absorb", "split_no_absorb"]
)
def test_split_hold_candidates_keep_splits_settings(name):
    """A profile's `select` replaces its parent's whole: the hold candidates must repeat
    split's split_v1 settings and change only the hold settings."""
    base = load_profile("split").resolved()["select"]
    cand = load_profile(name).resolved()["select"]
    assert cand["backend"] == base["backend"]
    # `ride_lane` (2026-12-11, the ride on the hi-hat's lane), `keys` (2026-12-11, the
    # whole-song charts on 4 keys), the onset gaps and the parts' whole-song pool (2026-12-12)
    # came after these candidates.
    holds = (
        "heuristic",
        "instrument_holds",
        "ride_lane",
        "keys",
        "onset_gap_ms",
        "onset_gap_keep",
        "onset_gap_same_position",
        "mix_pool",
        "mix_pool_divisors",
        *POOL_TRIM,
        "mix_pool_fill",
    )
    rest = {k: v for k, v in cand["params"].items() if k not in holds}
    assert rest == {k: v for k, v in base["params"].items() if k not in holds}


def test_split_no_absorb_keeps_the_holds_of_before():
    """split_v1 0.7.0 made hold_absorb the default (whole-song easy, every tier of the drums
    chart); `split_no_absorb` keeps 0.6.1's hold settings, whole-song charts included
    (holds_kick808_replace_easy1p5's), and `split_absorb` names the new defaults."""
    old = make_backend("select", "split_v1", load_profile("split_no_absorb").select.params)
    new = make_backend("select", "split_v1", load_profile("split").select.params)
    named = make_backend("select", "split_v1", load_profile("split_absorb").select.params)
    whole = load_profile("holds_kick808_replace_easy1p5").select.params
    assert old.params["heuristic"] == whole and old.params["instrument_holds"] == {}
    # since 2026-12-12 at the osu! winner's tier targets (track H; split_keys_v7: before)
    holds = {k: v for k, v in new.params["heuristic"].items() if k != "tiers"}
    assert holds == load_profile("holds_kick808_absorb").select.params
    assert new.params["heuristic"]["tiers"] == WINNER_TIERS
    # since 2026-12-11 split's drums chart also holds cymbal lengths (crashes only)
    cymbal = {
        "drums": {**DEFAULT_INSTRUMENT_HOLDS["drums"], "hold_drum_classes": ["kick", "cymbal"]}
    }
    # and, since track B's round 2 (2026-12-11), its guitar onset floor
    assert new.params["instrument_holds"] == {**cymbal, "guitar": {"min_confidence": 0.65}}
    assert named.params["heuristic"] == holds
    assert named.params["instrument_holds"] == DEFAULT_INSTRUMENT_HOLDS
