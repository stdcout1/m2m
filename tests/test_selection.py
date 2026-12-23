"""Track C: the heuristic_v1 selector and the chart metrics' corruption checks.

A hand-built 16-bar lattice at 120 BPM: sections A B A' B (A and A' share a repeat cluster,
the two B sections another). A sections have sparse drums and dense vocals with long notes;
B sections have dense drums and bass. A' has one extra crash, so it differs from A at
exactly one position.
"""

import copy
import json
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest

from m2m import chartmetrics as cm
from m2m.audio import CanonicalAudio
from m2m.backends.select_heuristic import DEFAULT_TIERS
from m2m.dsp import Envelope
from m2m.stages import StageInputs, make_backend
from m2m.timebase import BarGrid, TempoMap, beat_to_fraction, fraction_to_beat
from m2m.validate import validate

SR = 8000
SPB = 4000  # samples per beat at 120 BPM
ORIGIN = 4000
N_BEATS = 64
ROOT = Path(__file__).resolve().parents[1]


def tempo_map():
    return {
        "kind": "piecewise_constant",
        "anchors": [
            {"beat": [0, 0, 1], "sample": ORIGIN},
            {"beat": [N_BEATS, 0, 1], "sample": ORIGIN + N_BEATS * SPB},
        ],
        "time_signatures": [{"beat": [0, 0, 1], "numerator": 4, "denominator": 4}],
    }


def sections(silence_last=False):
    rows = [
        ("s0", 0, 16, "verse", "A", 0.4),
        ("s1", 16, 32, "chorus", "B", 1.0),
        ("s2", 32, 48, "verse", "A", 0.4),
        ("s3", 48, 64, "chorus", "B", 1.0),
    ]
    if silence_last:
        rows[-1] = ("s3", 48, 64, "silence", None, 0.0)
    return [
        {
            "id": i,
            "start_beat": [a, 0, 1],
            "end_beat": [b, 0, 1],
            "label": lab,
            "repeat_cluster": cl,
            "intensity": inten,
        }
        for i, a, b, lab, cl, inten in rows
    ]


def build_events():
    raw = []

    def add(beat, stem, cls, strength, dur_beats=None, **kw):
        beat = Fraction(beat)
        e = {"beat": beat, "stem": stem, "class": cls, "strength": strength, **kw}
        if dur_beats:
            e["dur"] = Fraction(dur_beats)
        raw.append(e)

    for bar in range(16):
        b0 = 4 * bar
        section_a = (bar // 4) % 2 == 0
        if section_a:
            add(b0, "drums", "kick", 0.7)
            for rel, dur in ((0, 2), (Fraction(3, 2), Fraction(1, 2)), (2, 1), (3, 1)):
                add(b0 + rel, "vocals", "vocal_note", 0.8, dur, pitch_midi=64)
            if bar == 8:  # the only difference between A and A'
                add(b0 + 1, "drums", "cymbal", 0.9)
        else:
            for k in range(4):
                add(b0 + k, "drums", "kick" if k % 2 == 0 else "snare", 0.9)
            for k in range(16):
                add(b0 + Fraction(k, 4), "drums", "hihat", 0.4)
            for k in range(8):
                add(b0 + Fraction(k, 2), "bass", "note", 0.6, Fraction(1, 2), pitch_midi=40)
    # Ineligible: off-grid, and on-grid with no timing confidence.
    add(Fraction(1, 2), "drums", "snare", 1.0, on_grid=False)
    add(Fraction(5, 2), "drums", "snare", 1.0, timing_confidence=0.0)

    tm = TempoMap(tempo_map()["anchors"])
    raw.sort(key=lambda e: (tm.grid_sample(e["beat"]), e["stem"], e["class"]))
    events = []
    for i, e in enumerate(raw):
        s = tm.grid_sample(e["beat"])
        ev = {
            "id": f"e{i:05d}",
            "sample": s,
            "raw_sample": s,
            "beat": fraction_to_beat(e["beat"]),
            "snap_divisor": e["beat"].denominator,
            "residual_samples": 0,
            "on_grid": e.get("on_grid", True),
            "stem": e["stem"],
            "class": e["class"],
            "strength": e["strength"],
            "confidence": 0.9,
            "timing_confidence": e.get("timing_confidence", 0.8),
            "timing_source": "detector",
            "source": "events.test",
        }
        if "dur" in e:
            ev["duration_samples"] = int(e["dur"] * SPB)
            ev["end_beat"] = fraction_to_beat(e["beat"] + e["dur"])
        if "pitch_midi" in e:
            ev["pitch_midi"] = e["pitch_midi"]
        events.append(ev)
    return events


def run_selector(tmp_path, events=None, secs=None, params=None):
    n = ORIGIN + N_BEATS * SPB + SR
    audio = CanonicalAudio(Path("none.flac"), np.zeros((n, 1), dtype=np.int16), SR)
    inp = StageInputs(
        audio=audio,
        audio_meta={},
        work_dir=tmp_path,
        tempo_map=tempo_map(),
        events=events if events is not None else build_events(),
        sections=secs if secs is not None else sections(),
    )
    b = make_backend("select", "heuristic_v1", params or {})
    out = tmp_path / "sel"
    out.mkdir(parents=True, exist_ok=True)
    return b.select(inp, out), inp, json.loads((out / "selection.json").read_text())


def doc_for(charts, inp):
    doc = json.loads((ROOT / "spec" / "example.chart.json").read_text())
    doc["audio"] = {
        **doc["audio"],
        "sample_rate": SR,
        "channels": 1,
        "num_samples": inp.audio.num_samples,
    }
    doc["tempo_map"] = inp.tempo_map
    doc["sections"] = inp.sections
    doc["events"] = inp.events
    doc["charts"] = charts
    doc["provenance"]["models"] = {
        "events.test": {"name": "test", "version": "0", "role": "events", "license": "MIT"},
        "select.heuristic_v1": {"name": "h", "version": "1", "role": "select", "license": "MIT"},
    }
    return doc


def note_beats(chart, events):
    by_id = {e["id"]: e for e in events}
    return [beat_to_fraction(by_id[n["event"]]["beat"]) for n in chart["notes"]]


@pytest.fixture(scope="module")
def selected(tmp_path_factory):
    return run_selector(tmp_path_factory.mktemp("sel"))


def test_charts_validate(selected):
    charts, inp, _ = selected
    assert validate(doc_for(charts, inp), strict=True) == []


def test_tiers_are_strict_subsets(selected):
    charts, _, _ = selected
    by_level = sorted(charts, key=lambda c: c["level"])
    for easier, harder in zip(by_level, by_level[1:], strict=False):
        a = {n["event"] for n in easier["notes"]}
        b = {n["event"] for n in harder["notes"]}
        assert a < b, (easier["id"], harder["id"])


def test_finest_subdivision(selected):
    charts, inp, _ = selected
    for c in charts:
        d = c["stats"]["max_divisor"]
        if d is None:
            continue
        beats = sorted(note_beats(c, inp.events))
        assert all(b.denominator <= d for b in beats), c["id"]
        assert all(y - x >= Fraction(1, d) for x, y in zip(beats, beats[1:], strict=False))


def test_ineligible_events_never_selected(selected):
    charts, inp, _ = selected
    by_id = {e["id"]: e for e in inp.events}
    for c in charts:
        for n in c["notes"]:
            e = by_id[n["event"]]
            assert e["on_grid"] and e["timing_confidence"] >= 0.1


def test_density_meets_target_where_material_allows(selected):
    charts, _, _ = selected
    for c in charts:
        if c["id"] in ("easy", "normal", "hard"):
            s = c["stats"]
            assert abs(s["notes"] / s["span_s"] - s["target_nps"]) / s["target_nps"] < 0.1


def test_intensity_paces_density(selected):
    charts, inp, _ = selected
    hard = next(c for c in charts if c["id"] == "hard")
    beats = note_beats(hard, inp.events)
    in_a = sum(1 for b in beats if (b // 16) % 2 == 0)
    in_b = len(beats) - in_a
    assert in_b > 1.3 * in_a


def test_layer_per_phrase(selected):
    charts, inp, diag = selected
    layers = {(r["section"], r["k"]): r["layer"] for r in diag["phrases"]}
    assert layers[("s0", 0)] == "vocals" and layers[("s1", 0)] == "drums"
    # In a vocal phrase the vocal event represents a slot it shares with the kick.
    by_id = {e["id"]: e for e in inp.events}
    easy = next(c for c in charts if c["id"] == "easy")
    first = by_id[easy["notes"][0]["event"]]
    assert first["beat"] == [0, 0, 1] and first["stem"] == "vocals"


def test_repeats_share_selection(selected):
    charts, inp, diag = selected
    assert sorted(map(sorted, diag["repeat_groups"])) == [["s0", "s2"], ["s1", "s3"]]
    for c in charts:
        beats = note_beats(c, inp.events)

        def rel(lo, hi, beats=beats):
            return {b - lo for b in beats if lo <= b < hi}

        assert rel(16, 32) == rel(48, 64), c["id"]
        # A and A' differ only where the music differs (the crash at beat 33).
        assert rel(0, 16) ^ rel(32, 48) <= {Fraction(1)}, c["id"]


def test_holds_follow_long_pitched_events(selected):
    charts, inp, _ = selected
    by_id = {e["id"]: e for e in inp.events}
    easy = next(c for c in charts if c["id"] == "easy")
    holds = [n for n in easy["notes"] if n["type"] == "hold"]
    assert holds
    beats = note_beats(easy, inp.events)
    for i, n in enumerate(easy["notes"]):
        if n["type"] != "hold":
            continue
        e = by_id[n["event"]]
        assert e["stem"] == "vocals" and n["end_beat"] == e["end_beat"]
        if i + 1 < len(beats):
            assert beat_to_fraction(n["end_beat"]) <= beats[i + 1]


def test_silence_gets_no_notes(tmp_path):
    charts, inp, _ = run_selector(tmp_path, secs=sections(silence_last=True))
    for c in charts:
        assert all(b < 48 for b in note_beats(c, inp.events))


def test_repeatable(tmp_path):
    a, _, _ = run_selector(tmp_path / "a")
    b, _, _ = run_selector(tmp_path / "b")
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def test_no_events_gives_empty_tiers(tmp_path):
    charts, _, _ = run_selector(tmp_path, events=[])
    assert [len(c["notes"]) for c in charts] == [0, 0, 0, 0]


# ------------------------------------------------------------------------------------ #
# Chart metrics react to their corruptions
# ------------------------------------------------------------------------------------ #


@pytest.fixture(scope="module")
def table(selected):
    charts, inp, _ = selected
    doc = doc_for(charts, inp)
    # An onset envelope with a 2 ms spike at every event (1 ms hop).
    hop = SR // 1000
    values = np.zeros(inp.audio.num_samples // hop + 1)
    for e in inp.events:
        values[e["sample"] // hop : e["sample"] // hop + 2] = 1.0
    env = Envelope(values, hop, 0)
    return cm.corruption_table(doc, env, inp.events)


def test_shift_moves_offset_precision_and_support(table):
    for shift in (15, 30, 60):
        row = table[f"shift_{shift}ms"]["hard"]
        orig = table["original"]["hard"]
        assert abs(row["anchored_offset_ms"] - orig["anchored_offset_ms"] - shift) < 1.5
        assert row["note_precision_10ms"] == 0.0 and orig["note_precision_10ms"] == 1.0
        assert row["onset_support_10ms"] < 0.5 * orig["onset_support_10ms"]


def test_dropped_downbeats_move_coverage_and_subset(table):
    assert table["drop_downbeats_expert"]["expert"]["downbeat_coverage"] == 0.0
    assert table["original"]["expert"]["downbeat_coverage"] > 0.9
    assert (
        table["drop_downbeats_expert"]["hard"]["subset_consistency"]
        < table["original"]["hard"]["subset_consistency"]
    )


def test_thinned_repeat_moves_repeat_consistency(table):
    for tier in ("easy", "hard"):
        assert table["original"][tier]["repeat_consistency"] > 0.9
        assert table["thin_repeats"][tier]["repeat_consistency"] < 0.8


def test_unsupported_moves_supported_notes(table):
    assert table["original"]["hard"]["supported_notes"] == 1.0
    assert table["unsupported"]["hard"]["supported_notes"] <= 0.5


def test_loop_moves_density_and_precision(table):
    orig, loop = table["original"]["hard"], table["loop_bar"]["hard"]
    assert loop["density_err"] != orig["density_err"]
    assert loop["note_precision_10ms"] < orig["note_precision_10ms"]


def test_ref_f1_agreement():
    a = np.array([0, 1000, 2000, 3000], dtype=float)
    assert cm.ref_f1(a, a, SR) == 1.0
    assert cm.ref_f1(a, a + 0.03 * SR, SR) == 0.0  # 30 ms off at 25 ms tolerance
    assert cm.ref_f1(a, a[:2], SR) == pytest.approx(2 / 3)


def test_downbeat_coverage_counts_bar_lines():
    bars = BarGrid(tempo_map()["time_signatures"])
    assert bars.is_bar_line(Fraction(4)) and not bars.is_bar_line(Fraction(2))
    doc_chart = {"notes": [{"event": "a"}, {"event": "b"}, {"event": "c"}]}
    by_id = {"a": {"beat": [0, 0, 1]}, "b": {"beat": [2, 0, 1]}, "c": {"beat": [8, 0, 1]}}
    # Bar lines 0, 4, 8; notes on 0 and 8.
    assert cm.downbeat_coverage(doc_chart, by_id, tempo_map()) == pytest.approx(2 / 3)


def test_corruptions_do_not_touch_the_original(selected):
    charts, inp, _ = selected
    doc = doc_for(charts, inp)
    before = copy.deepcopy(doc)
    cm.corruption_table(doc, None, None)
    assert doc == before


def test_swapped_layers_move_layer_purity(table):
    for tier in ("easy", "hard"):
        assert table["swap_layers"][tier]["layer_purity"] < table["original"][tier]["layer_purity"]


def test_thinned_loud_sections_move_pacing(table):
    assert table["original"]["hard"]["pacing_corr"] > 0.5
    assert table["thin_loud"]["hard"]["pacing_corr"] < table["original"]["hard"]["pacing_corr"]


# ------------------------------------------------------------------------------------ #
# hybrid_teacher, with the generator replaced by fixed .osu files
# ------------------------------------------------------------------------------------ #


def test_hybrid_teacher_prefers_generated_slots(tmp_path, monkeypatch):
    from m2m.backends import e2e_mapperatorinator as e2e

    # The teacher puts notes on the bass's off-beats (beat k + 1/2) of the first B section
    # (bars 4-7) and nowhere else. heuristic_v1 alone prefers kicks and snares on the beats.
    tm = TempoMap(tempo_map()["anchors"])
    favoured = [Fraction(16) + k + Fraction(1, 2) for k in range(16)]
    ms = [Fraction(tm.grid_sample(b) * 1000, SR) for b in favoured]
    hits = "".join(f"256,192,{float(t):.3f},1,0,0:0:0:0:\n" for t in ms)
    osu_text = (
        "osu file format v14\n\n[General]\nMode: 0\n\n[Difficulty]\nSliderMultiplier:1.4\n\n"
        "[TimingPoints]\n500,500,4,2,0,60,1,0\n\n[HitObjects]\n" + hits
    )
    files = {}
    for tier in ("easy", "hard"):
        files[tier] = tmp_path / f"{tier}.osu"
        files[tier].write_text(osu_text)
    monkeypatch.setattr(e2e, "generate", lambda inp, params, log=None: (files, {"key": "k"}))

    def easy_beats(backend, params):
        out = tmp_path / backend
        out.mkdir()
        inp = StageInputs(
            audio=CanonicalAudio(
                Path("none.flac"),
                np.zeros((ORIGIN + N_BEATS * SPB + SR, 1), dtype=np.int16),
                SR,
            ),
            audio_meta={},
            work_dir=tmp_path,
            tempo_map=tempo_map(),
            events=build_events(),
            sections=sections(),
        )
        charts = make_backend("select", backend, params).select(inp, out)
        sel = json.loads((out / "selection.json").read_text())
        chart = next(c for c in charts if c["id"] == "easy")
        return {b for b in note_beats(chart, inp.events) if 16 <= b < 32}, sel

    base, _ = easy_beats("heuristic_v1", {})
    hyb, sel = easy_beats("hybrid_teacher", {"teacher_bonus": 2.0})
    assert len(set(favoured) & hyb) > len(set(favoured) & base) + 4
    assert sel["teacher"]["slots_with_votes"] == 16
    assert sel["teacher"]["bias_status"] in ("missing", "stale", "measured")


# ------------------------------------------------------------------------------------ #
# Long notes (hold modes) and their metrics
# ------------------------------------------------------------------------------------ #

HOLD_MIN = {"easy": 2, "normal": 1.5, "hard": 1, "expert": 1}
LANES = {"easy": "none", "normal": "lanes", "hard": "lanes", "expert": "lanes"}
HOLD_MODES = {
    "fit": {"hold_mode": "fit", "hold_min_beats": HOLD_MIN},
    "fit_truncate": {"hold_mode": "fit", "hold_min_beats": HOLD_MIN, "hold_truncate": True},
    "replace": {"hold_mode": "replace", "hold_min_beats": HOLD_MIN, "hold_replace_tiers": ["easy"]},
    "replace_lanes": {
        "hold_mode": "replace",
        "hold_min_beats": HOLD_MIN,
        "hold_replace_tiers": ["easy"],
        "hold_overlap": LANES,
    },
    "anchor": {
        "hold_mode": "anchor",
        "hold_min_beats": HOLD_MIN,
        "hold_replace_tiers": ["easy"],
        "hold_overlap": LANES,
    },
    # 1.3.0: taps inside a hold, per tier
    "replace_floor": {
        "hold_mode": "replace",
        "hold_min_beats": HOLD_MIN,
        "hold_replace_tiers": ["easy"],
        "hold_density_floor": {"normal": 0.8, "hard": 0.8, "expert": 0.8},
    },
    "replace_refill": {
        "hold_mode": "replace",
        "hold_min_beats": HOLD_MIN,
        "hold_density_floor": {t: 0.0 for t in HOLD_MIN},
        "hold_refill": {t: True for t in HOLD_MIN},
    },
    "replace_absorb": {
        "hold_mode": "replace",
        "hold_min_beats": HOLD_MIN,
        "hold_replace_tiers": ["easy"],
        "hold_overlap": LANES,
        "hold_absorb": {"easy": True, "normal": True, "hard": True, "expert": True},
    },
}


def holds_of(chart, by_id):
    return [
        (beat_to_fraction(by_id[n["event"]]["beat"]), beat_to_fraction(n["end_beat"]), n)
        for n in chart["notes"]
        if n["type"] == "hold"
    ]


@pytest.mark.parametrize("mode", sorted(HOLD_MODES))
def test_hold_modes_keep_the_invariants(tmp_path, mode):
    params = HOLD_MODES[mode]
    charts, inp, sel = run_selector(tmp_path, params=params)
    assert validate(doc_for(charts, inp), strict=True) == []
    by_id = {e["id"]: e for e in inp.events}
    event_beats = {beat_to_fraction(e["beat"]) for e in inp.events}
    by_tier = {c["id"]: c for c in charts}
    order = ["easy", "normal", "hard", "expert"]
    for easier, harder in zip(order, order[1:], strict=False):
        a = {n["event"] for n in by_tier[easier]["notes"]}
        assert a <= {n["event"] for n in by_tier[harder]["notes"]}
    assert any(holds_of(c, by_id) for c in charts)
    for c in charts:
        holds = holds_of(c, by_id)
        beats = note_beats(c, inp.events)
        lanes = params.get("hold_overlap", {}).get(c["id"], "none") == "lanes"
        for b, end, n in holds:
            e = by_id[n["event"]]
            # A hold ends at its event's end or at another event's beat: never a new time.
            assert end == beat_to_fraction(e["end_beat"]) or end in event_beats
            assert end - b >= Fraction(str(HOLD_MIN[c["id"]]))
            if not lanes:
                assert not [x for x in beats if b < x < end]
        spans = sorted((b, end) for b, end, _n in holds)
        assert all(z <= a for (_a0, z), (a, _z1) in zip(spans, spans[1:], strict=False))
    assert sel["holds"]["mode"] == params["hold_mode"]
    doc = doc_for(charts, inp)
    assert cm.hold_repeat_consistency(by_tier["easy"], by_id, doc["sections"]) == 1.0


def test_fit_keeps_the_taps(tmp_path):
    legacy, inp, _ = run_selector(tmp_path / "a")
    fit, _, _ = run_selector(tmp_path / "b", params=HOLD_MODES["fit"])
    by_id = {e["id"]: e for e in inp.events}
    for a, b in zip(legacy, fit, strict=True):
        assert note_beats(a, inp.events) == note_beats(b, inp.events)
    easy = next(c for c in fit if c["id"] == "easy")
    holds = holds_of(easy, by_id)
    assert holds and all(by_id[n["event"]]["stem"] == "vocals" for _b, _e, n in holds)


def test_replace_removes_the_taps_inside_a_hold(tmp_path):
    fit, inp, _ = run_selector(tmp_path / "a", params={**HOLD_MODES["fit"]})
    rep, _, _ = run_selector(
        tmp_path / "b", params={**HOLD_MODES["replace"], "hold_replace_tiers": ["hard"]}
    )
    by_id = {e["id"]: e for e in inp.events}
    hard_fit = next(c for c in fit if c["id"] == "hard")
    hard_rep = next(c for c in rep if c["id"] == "hard")
    # The 2-beat vocal at each A bar line holds over the half-beat vocal inside it.
    starts = {b for b, _e, _n in holds_of(hard_rep, by_id)}
    assert Fraction(0) in starts and Fraction(0) not in {
        b for b, _e, _n in holds_of(hard_fit, by_id)
    }
    assert len(hard_rep["notes"]) < len(hard_fit["notes"])


def test_anchor_one_hold_per_phrase_in_every_tier(tmp_path):
    charts, inp, sel = run_selector(tmp_path, params=HOLD_MODES["anchor"])
    by_id = {e["id"]: e for e in inp.events}
    sets = [{(b, e) for b, e, _n in holds_of(c, by_id)} for c in charts]
    assert sets[0] and all(s == sets[0] for s in sets)
    phrases = [beat // 16 for beat, _e in sets[0]]  # 4-bar phrases of 16 beats
    assert len(phrases) == len(set(phrases))


def test_sustain_only_events_are_never_taps(tmp_path):
    params = {**HOLD_MODES["fit"], "sustain_only": ["vocal_note"]}
    charts, inp, _ = run_selector(tmp_path, params=params)
    by_id = {e["id"]: e for e in inp.events}
    assert any(holds_of(c, by_id) for c in charts)
    for c in charts:
        for n in c["notes"]:
            if by_id[n["event"]]["class"] == "vocal_note":
                assert n["type"] == "hold"


def test_hold_metrics_react_to_their_corruptions(tmp_path):
    charts, inp, _ = run_selector(tmp_path, params=HOLD_MODES["replace_lanes"])
    table = cm.corruption_table(doc_for(charts, inp), None, inp.events)
    orig = table["original"]["easy"]
    assert orig["holds"] > 0
    for tol in cm.TOLERANCES_MS:
        assert orig[f"hold_precision_{tol}ms"] == 1.0
        assert 0 < orig[f"hold_recall_{tol}ms"] <= 1.0
    assert orig["hold_overlap"] == 0.0 and orig["hold_spill"] == 0.0
    assert table["original"]["normal"]["hold_overlap"] > 0  # lanes: taps inside holds
    assert table["shift_15ms"]["easy"]["hold_precision_10ms"] == 0.0
    assert table["shift_15ms"]["easy"]["hold_precision_20ms"] == 1.0
    assert table["holds_to_taps"]["easy"]["hold_recall_50ms"] == 0.0
    assert table["holds_to_taps"]["easy"]["sustain_coverage"] == 0.0
    assert table["hold_ends_half"]["easy"]["hold_precision_50ms"] == 0.0
    assert table["hold_ends_half"]["easy"]["sustain_coverage"] < orig["sustain_coverage"]
    assert table["hold_ends_double"]["easy"]["hold_precision_50ms"] == 0.0
    assert table["hold_ends_double"]["easy"]["hold_overlap"] > 0  # the vocals run on
    assert table["holds_on_drums"]["easy"]["hold_precision_50ms"] < 0.5
    assert table["holds_on_drums"]["easy"]["hold_overlap"] > 0
    assert table["thin_repeat_holds"]["easy"]["hold_repeat_consistency"] < 1.0
    cross = table["holds_cross_family"]["easy"]
    assert cross["holds"] == orig["holds"]
    assert cross["hold_precision_50ms"] < orig["hold_precision_50ms"]
    assert cross["sustain_coverage"] < orig["sustain_coverage"]
    assert cross["hold_spill"] > orig["hold_spill"]


def test_hold_budget_keeps_the_density_budget(tmp_path):
    """With hold_budget a replacing hold frees at least the notes it counts for."""
    base = {**HOLD_MODES["replace"], "hold_replace_tiers": ["hard"]}
    fit, inp, _ = run_selector(tmp_path / "a", params=HOLD_MODES["fit"])
    rep, _, _ = run_selector(tmp_path / "b", params=base)
    bud, _, _ = run_selector(tmp_path / "c", params={**base, "hold_budget": True})
    by_id = {e["id"]: e for e in inp.events}

    def cost(chart):
        holds = holds_of(chart, by_id)
        taps = len(chart["notes"]) - len(holds)
        return taps + sum(1 + float(e - b) / 2 for b, e, _n in holds)

    hard = {
        name: next(c for c in run if c["id"] == "hard")
        for name, run in (("fit", fit), ("rep", rep), ("bud", bud))
    }
    assert holds_of(hard["bud"], by_id)
    # Replacing holds free what they cost, so the tier costs no more than fit's.
    assert cost(hard["bud"]) <= cost(hard["fit"]) + 1e-9
    assert cost(hard["bud"]) <= cost(hard["rep"])


def test_truth_sustains_count_a_chord_once_and_two_sounds_twice():
    ev = [
        {"sample": 100, "duration_samples": 400, "stem": "other", "class": "pad"},
        {"sample": 100, "duration_samples": 420, "stem": "other", "class": "pad"},
        {"sample": 100, "duration_samples": 200, "stem": "other", "class": "bowed"},
        {"sample": 100, "stem": "drums", "class": "kick"},
    ]
    assert cm.truth_sustains(ev) == [(100, 300, "other", "melodic"), (100, 520, "other", "melodic")]


def test_truth_sustains_derive_the_808s_from_the_case_spec():
    ev = [
        {"sample": 0, "stem": "drums", "class": "kick"},
        {"sample": 200, "stem": "drums", "class": "kick"},
        {"sample": 0, "duration_samples": 1000, "stem": "other", "class": "pad"},
    ]
    # Decay 10 ms at 10 kHz: 20 dB down after ln(10) decay times, 230 samples.
    spec = {"decay_s": 0.01, "layered": False, "drive": 0.0}
    got = cm.truth_sustains(ev, spec, 10_000, 5_000)
    # The first is cut by the second; the last rings out to 20 dB down.
    assert got == [
        (0, 200, "bass", "bass"),
        (0, 1000, "other", "melodic"),
        (200, 430, "bass", "bass"),
    ]
    # A long gap: the first fades out before the next 808 starts.
    far = [{**ev[0]}, {**ev[1], "sample": 900}]
    assert cm.truth_sustains(far, spec, 10_000, 5_000)[0] == (0, 230, "bass", "bass")
    # Layered: the bass notes are the 808s (their own durations ignored), not the kicks; the
    # kick at 200 starts no bass sound, so it does not end the 808 (it continues through it).
    ev_l = [*ev[:2], {"sample": 10, "duration_samples": 50, "stem": "bass", "class": "note"}]
    assert cm.truth_sustains(ev_l, {**spec, "layered": True}, 10_000, 5_000) == [
        (10, 240, "bass", "bass")
    ]
    # The audio's end caps a ring-out.
    assert cm.truth_sustains(ev[:1], spec, 10_000, 100) == [(0, 100, "bass", "bass")]


def test_decay_end_follows_the_rendered_envelope():
    import math

    assert cm.decay_end_s({"decay_s": 0.9}) == pytest.approx(0.9 * math.log(10))
    # Saturation (dist_140: drive 4, decay 0.7 s) holds the level up: 2.58 s, not 1.61.
    assert cm.decay_end_s({"decay_s": 0.7, "drive": 4.0}) == pytest.approx(2.58, abs=0.01)
    # Never past the 4 decay times the synthesizer renders.
    assert cm.decay_end_s({"decay_s": 0.5, "drive": 50.0}) == pytest.approx(2.0)


def test_a_kick_hold_matches_its_808_never_the_pad_on_its_downbeat():
    sr = 1000
    pad = (0, 2000, "other", cm.sound_family("other", "pad"))
    b808 = (0, 1500, "bass", cm.sound_family("bass", "808"))
    kick_family = cm.sound_family("drums", "kick")
    assert kick_family == "bass"
    on_pad = [(0.0, 2000.0)]
    assert cm.hold_match(on_pad, [pad], sr, 10, [kick_family]) == 0
    assert cm.hold_match(on_pad, [pad], sr, 10) == 1  # what a scorer without families says
    assert cm.hold_match([(0.0, 1500.0)], sorted([pad, b808]), sr, 10, [kick_family]) == 1


def test_pooled_chart_keys_are_the_whole_song_charts():
    """A split profile's pooled keys (note precision, pacing) are its whole-song charts', so the
    default, which writes split charts, keeps the whole-song-only profile's; split charts keep
    their per-chart keys."""
    sr = 1000
    hit = cm.onset_match(np.array([100.0, 200.0]), np.array([100.0, 200.0]), sr)
    miss = cm.onset_match(np.array([500.0, 700.0]), np.array([100.0, 200.0]), sr)
    whole = {"easy": [{"notes": 2, "pacing_corr": 1.0, "_onset_match": hit}]}
    both = {**whole, "drums.easy": [{"notes": 2, "pacing_corr": -1.0, "_onset_match": miss}]}
    a, b = cm.aggregate_bench(whole), cm.aggregate_bench(both)
    for k in ("pacing_corr", "note_precision_10ms", "note_precision_50ms", "notes.easy"):
        assert a[k] == b[k], k
    assert b["notes.drums.easy"] == 2 and b["note_precision_10ms.drums.easy"] == 0.0


def kick_808_events():
    """build_events with an 808 under the first kick of every B bar: 3 beats, through the kick
    at beat 2 (which starts no bass sound: m2m.sustain 0.3.0 gives it no length)."""
    events = build_events()
    for e in events:
        b = beat_to_fraction(e["beat"])
        if e["class"] == "kick" and b % 4 == 0 and (b // 16) % 2 == 1:
            e["duration_samples"] = 3 * SPB
            e["end_beat"] = fraction_to_beat(b + 3)
    return events


KICK_HOLDS = {**HOLD_MODES["replace"], "hold_drum_classes": ["kick"]}


def test_absorb_drops_the_inner_kick_and_keeps_the_other_pieces(tmp_path):
    events = kick_808_events()
    params = {
        **KICK_HOLDS,
        "hold_overlap": LANES,
        "hold_absorb": {"normal": True, "hard": True, "expert": True},
    }
    charts, inp, sel = run_selector(tmp_path, events=events, params=params)
    by_id = {e["id"]: e for e in inp.events}
    by_tier = {c["id"]: c for c in charts}
    expert = by_tier["expert"]
    kick_holds = [
        (b, end) for b, end, n in holds_of(expert, by_id) if by_id[n["event"]]["class"] == "kick"
    ]
    assert kick_holds
    for b, end in kick_holds:
        inner = [
            n for n in expert["notes"] if b < beat_to_fraction(by_id[n["event"]]["beat"]) < end
        ]
        assert inner  # the snare and hi-hats inside stay (other lanes)
        for n in inner:  # no kick inside, as a note or merged into one
            ids = [n["event"], *n.get("merged_events", [])]
            assert all(by_id[i]["class"] != "kick" for i in ids)
    assert sel["holds"]["absorbed"]["expert"]
    order = ["easy", "normal", "hard", "expert"]
    for easier, harder in zip(order, order[1:], strict=False):
        a = {i for n in by_tier[easier]["notes"] for i in [n["event"], *n.get("merged_events", [])]}
        h = {i for n in by_tier[harder]["notes"] for i in [n["event"], *n.get("merged_events", [])]}
        assert a <= h
    # Without hold_absorb the inner kicks stay (lanes alone). The kick shares its slot with a
    # hi-hat, so the note stays as the hi-hat: count kick events, not notes.
    lanes, _, _ = run_selector(
        tmp_path / "l", events=events, params={**KICK_HOLDS, "hold_overlap": LANES}
    )
    ex = next(c for c in lanes if c["id"] == "expert")

    def kicks(chart):
        ids = (i for n in chart["notes"] for i in [n["event"], *n.get("merged_events", [])])
        return {i for i in ids if by_id[i]["class"] == "kick"}

    assert kicks(expert) < kicks(ex)


def test_absorb_in_one_lane_lets_the_808_continue_through_its_kicks(tmp_path):
    """A single-lane replace tier (easy) with hold_absorb: the kick inside a kick's 808 (it
    starts no bass sound) costs nothing in the score test, so the 808 holds through it, as the
    human asked ("it should continue"); every note inside the hold still goes (one lane)."""
    events = kick_808_events()
    by_id = {e["id"]: e for e in events}
    base, inp, _ = run_selector(tmp_path / "a", events=events, params=KICK_HOLDS)
    absorb, _, _ = run_selector(
        tmp_path / "b", events=events, params={**KICK_HOLDS, "hold_absorb": {"easy": True}}
    )
    easy = {
        name: next(c for c in x if c["id"] == "easy")
        for name, x in (("base", base), ("absorb", absorb))
    }
    kick_holds = {
        name: [(b, e) for b, e, n in holds_of(c, by_id) if by_id[n["event"]]["class"] == "kick"]
        for name, c in easy.items()
    }
    assert not kick_holds["base"] and kick_holds["absorb"]
    kicks = {beat_to_fraction(e["beat"]) for e in events if e["class"] == "kick"}
    beats = note_beats(easy["absorb"], events)
    for b, end in kick_holds["absorb"]:
        assert end - b == 3 and b + 2 in kicks  # through the kick at beat 2
        assert not [x for x in beats if b < x < end]  # one lane
    # Other tiers are untouched (no absorb there; normal, hard and expert do not replace).
    for tier in ("normal", "hard", "expert"):
        a, b_ = (next(c for c in x if c["id"] == tier) for x in (base, absorb))
        assert a == b_


def test_absorb_leaves_pitched_holds_alone(tmp_path):
    """1.3.1: hold_absorb is for a drum hold (a kick inside its 808: the same sound goes on). A
    pitched note inside a pitched hold is a new note: the vocal at 1.5 inside the 2-beat vocal
    note at each A bar's start stays, on another lane or as a cost in the replace test."""
    every = {t: True for t in HOLD_MIN}
    for name, params in (
        ("lanes", {**HOLD_MODES["replace"], "hold_overlap": LANES}),
        ("one_lane", {**HOLD_MODES["replace"], "hold_replace_tiers": list(HOLD_MIN)}),
    ):
        base, inp, _ = run_selector(tmp_path / f"{name}_a", params=params)
        absorb, _, sel = run_selector(
            tmp_path / f"{name}_b", params={**params, "hold_absorb": every}
        )
        by_id = {e["id"]: e for e in inp.events}
        assert any(
            by_id[n["event"]]["class"] == "vocal_note"
            for c in base
            for _b, _e, n in holds_of(c, by_id)
        )
        assert absorb == base and "absorbed" not in sel["holds"]


def test_density_floor_bounds_what_holds_replace(tmp_path):
    events = kick_808_events()
    tiers = {"normal": 0.0, "hard": 0.0, "expert": 0.0}
    loose, inp, _ = run_selector(
        tmp_path / "a", events=events, params={**KICK_HOLDS, "hold_density_floor": tiers}
    )
    tight, _, _ = run_selector(
        tmp_path / "b",
        events=events,
        params={**KICK_HOLDS, "hold_density_floor": {k: 1.0 for k in tiers}},
    )
    base, _, _ = run_selector(tmp_path / "c", events=events, params=KICK_HOLDS)
    by_id = {e["id"]: e for e in inp.events}
    for tier in ("normal", "hard", "expert"):
        lo, ti, ba = (next(c for c in x if c["id"] == tier) for x in (loose, tight, base))
        # floor 0: every hold replaces the taps inside it; floor 1: no hold may remove a tap.
        assert len(holds_of(lo, by_id)) > len(holds_of(ba, by_id))
        assert len(lo["notes"]) < len(ba["notes"])
        assert len(ti["notes"]) >= len(ba["notes"])
        for c in (lo, ti):
            beats = note_beats(c, inp.events)
            for b, end, _n in holds_of(c, by_id):
                assert not [x for x in beats if b < x < end]  # single lane


def test_refill_takes_back_the_taps_holds_displace(tmp_path):
    """hold_refill: the holds of a floor-0 tier stay; the taps they displaced come back
    elsewhere in the phrase, outside every hold, as far as the positions allow. Half the
    default densities leave room: at full density the 16-bar lattice has none, and an easier
    tier refills only from what the tier above kept (each tier stays a subset of the next)."""
    events = kick_808_events()
    tiers = ("normal", "hard", "expert")
    half = [{**t, "nps": t["nps"] / 2} for t in DEFAULT_TIERS]
    floor = {**KICK_HOLDS, "tiers": half, "hold_density_floor": {t: 0.0 for t in tiers}}
    loose, inp, _ = run_selector(tmp_path / "a", events=events, params=floor)
    refill, _, _ = run_selector(
        tmp_path / "b", events=events, params={**floor, "hold_refill": {t: True for t in tiers}}
    )
    fit, _, _ = run_selector(
        tmp_path / "c", events=events, params={**KICK_HOLDS, "tiers": half, "hold_mode": "fit"}
    )
    by_id = {e["id"]: e for e in inp.events}
    for tier in tiers:
        lo, re, fi = (next(c for c in x if c["id"] == tier) for x in (loose, refill, fit))
        assert [h[:2] for h in holds_of(re, by_id)] == [h[:2] for h in holds_of(lo, by_id)]
        assert len(lo["notes"]) <= len(re["notes"]) <= len(fi["notes"])
        beats = note_beats(re, inp.events)
        for b, end, _n in holds_of(re, by_id):
            assert not [x for x in beats if b < x < end]
    count = {c["id"]: len(c["notes"]) for c in refill}
    assert count["expert"] > next(len(c["notes"]) for c in loose if c["id"] == "expert")
    order = ["easy", *tiers]
    for easier, harder in zip(order, order[1:], strict=False):
        ids = [{n["event"] for n in c["notes"]} for c in refill if c["id"] in (easier, harder)]
        assert ids[0] <= ids[1]


def test_tied_bass_notes_are_one_sound():
    """Agreed with track E (2026-12-10): a same-pitch bass note starting within 2 ms of the last
    one's end continues it where the renderer does not re-attack (synth, E-GMD), as trap's
    1.5 + 2-beat bass under the bar's first kick: one 3.5-beat sound, the kicks at 1.5 and
    2.5 inside it."""
    sr, spb = 1000, 500  # 120 BPM at 1 kHz

    def note(beat, dur, pitch=33, source="truth.synth", stem="bass", cls="note"):
        return {
            "sample": int(beat * spb),
            "duration_samples": int(dur * spb),
            "stem": stem,
            "class": cls,
            "pitch_midi": pitch,
            "source": source,
        }

    trap = [
        note(0, 1.5),
        note(1.5, 2),
        {"sample": 750, "stem": "drums", "class": "kick"},
        {"sample": 1250, "stem": "drums", "class": "kick"},
        note(4, 1.5),
        note(5.5, 2),
    ]
    assert cm.truth_sustains(trap, sr=sr) == [
        (0, 1750, "bass", "bass"),
        (2000, 3750, "bass", "bass"),
    ]
    # Within 2 ms on either side: still tied; 3 ms apart, another pitch or Slakh: two sounds.
    assert len(cm.truth_sustains([note(0, 1.5), {**note(1.5, 2), "sample": 752}], sr=sr)) == 1
    assert len(cm.truth_sustains([note(0, 1.5), {**note(1.5, 2), "sample": 753}], sr=sr)) == 2
    assert len(cm.truth_sustains([note(0, 1.5), note(1.5, 2, pitch=35)], sr=sr)) == 2
    slakh = [note(0, 1.5, source="truth.slakh"), note(1.5, 2, source="truth.slakh")]
    assert len(cm.truth_sustains(slakh, sr=sr)) == 2
    # Bass only for now: tied pads stay two sounds.
    pads = [note(0, 1.5, stem="other", cls="pad"), note(1.5, 2, stem="other", cls="pad")]
    assert len(cm.truth_sustains(pads, sr=sr)) == 2


def test_hold_lane_overlap_counts_the_holds_own_lane():
    by_id = {f"e{i}": {"beat": [i, 0, 1]} for i in range(4)}
    hold = {"event": "e0", "type": "hold", "end_beat": [3, 0, 1], "lane": 0}
    other = [{"event": "e1", "type": "tap", "lane": 2}, {"event": "e2", "type": "tap", "lane": 1}]
    chart = {"notes": [hold, *other]}
    assert cm.hold_overlap(chart, by_id) == 1.0 and cm.hold_lane_overlap(chart, by_id) == 0.0
    chart["notes"].append({"event": "e2", "type": "tap", "lane": 0})
    assert cm.hold_lane_overlap(chart, by_id) == 1.0
    whole = {"notes": [{**hold, "lane": None}, {"event": "e1", "type": "tap", "lane": None}]}
    assert cm.hold_lane_overlap(whole, by_id) == cm.hold_overlap(whole, by_id) == 1.0


def test_unsure_events_need_a_small_residual(tmp_path):
    """heuristic_v1 1.8.0 `unsure_residual`: under its confidence an event is eligible only when
    measured near its grid time; a confident one, and every event without the rule, is not
    asked."""
    ms = SR // 1000
    events = build_events()
    kinds = {}
    for i, e in enumerate(events):
        kind = i % 4
        kinds[e["id"]] = kind
        off = 4 * ms if kind < 2 else 9 * ms
        e["confidence"] = 0.9 if kind == 3 else 0.3
        e["sample"] += off
        e["residual_samples"] = off
    base = {"min_confidence": 0.25}

    def used(name, params):
        charts = run_selector(tmp_path / name, events=events, params=params)[0]
        notes = [n for c in charts for n in c["notes"]]
        return {kinds[i] for n in notes for i in (n["event"], *n.get("merged_events", []))}

    assert used("off", base) == {0, 1, 2, 3}
    rule = {"confidence": 0.5, "max_residual_ms": 6}
    assert used("on", {**base, "unsure_residual": rule}) == {0, 1, 3}
