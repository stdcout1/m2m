"""split_v1 rule 13, `onset_gap_ms`: a part's onsets closer than the gap are one onset
(track C, docs/tracks/C.md "Version 7"). Fixture: test_split's guitar line, every note
detected twice (a flam), with chord tones and notes on the next grid slot."""

from __future__ import annotations

from fractions import Fraction

import pytest

from m2m import split
from m2m.backends.select_split import SplitSelector
from m2m.pipeline import load_profile
from m2m.timebase import TempoMap, beat_to_fraction, fraction_to_beat
from m2m.validate import validate
from test_selection import SR, tempo_map
from test_split import events_with_guitar, run_split, split_doc

MS = SR // 1000
BASE = {"time_basis": "measured", "off_grid": ["guitar"], "mix_charts": False}


def flammed() -> list[dict]:
    """The fixture's guitar, each note followed by its own second onset 25 ms later on its
    grid position (off the grid); every fourth note has a chord tone 0.5 ms after it and
    every fifth a note on the next 16th, 31.25 ms after it (on the grid)."""
    tm = TempoMap(tempo_map()["anchors"])
    out = []
    for e in events_with_guitar():
        out.append(e)
        if e["stem"] != "guitar":
            continue
        k = int(e["id"][-1]) + 8 * int(e["id"][1:3])
        d = 25 * MS
        out.append(
            {
                **e,
                "id": e["id"] + "f",
                "sample": e["sample"] + d,
                "raw_sample": e["raw_sample"] + d,
                "residual_samples": d,
                "on_grid": False,
                "pitch_midi": e["pitch_midi"] + 4,
                "strength": 0.5,
            }
        )
        if k % 4 == 0:
            h = MS // 2
            out.append(
                {
                    **e,
                    "id": e["id"] + "c",
                    "sample": e["sample"] + h,
                    "raw_sample": e["raw_sample"] + h,
                    "residual_samples": e["residual_samples"] + h,
                    "pitch_midi": 55,
                }
            )
        if k % 5 == 0:
            beat = beat_to_fraction(e["beat"]) + Fraction(1, 16)
            s = tm.grid_sample(beat)
            out.append(
                {
                    **e,
                    "id": e["id"] + "n",
                    "sample": s,
                    "raw_sample": s,
                    "beat": fraction_to_beat(beat),
                    "snap_divisor": 16,
                    "pitch_midi": 79,
                }
            )
    return sorted(out, key=lambda e: (e["sample"], e["id"]))


def _notes(charts, inst):
    return {c["id"]: c for c in charts if split.chart_instrument(c) == inst}


def _gaps_ms(chart, by_id):
    t = sorted(by_id[n["event"]]["sample"] for n in chart["notes"])
    return [(b - a) / MS for a, b in zip(t, t[1:], strict=False)]


def test_the_gap_leaves_flams_out_and_keeps_chords(tmp_path):
    events = flammed()
    by_id = {e["id"]: e for e in events}
    plain, _inp, _r = run_split(tmp_path / "plain", events=events, params=BASE)
    gap, inp, report = run_split(
        tmp_path / "gap", events=events, params={**BASE, "onset_gap_ms": {"guitar": 35}}
    )
    before = _notes(plain, "guitar")["guitar.expert"]
    assert any(1 <= g <= 35 for g in _gaps_ms(before, by_id))  # the fixture flams
    row = report["instruments"]["guitar"]["onset_gap"]
    n_flams = sum(1 for e in events if e["id"].endswith("f"))
    n_next = sum(1 for e in events if e["id"].endswith("n"))
    assert row == {
        "ms": 35.0,
        "keep": "first",
        "same_position_rule": "merge",
        "left_out": n_flams + n_next,
        "same_position": n_flams,
    }
    for c in _notes(gap, "guitar").values():
        assert all(not 1 <= g <= 35 for g in _gaps_ms(c, by_id)), c["id"]
        ids = {i for n in c["notes"] for i in (n["event"], *n.get("merged_events", []))}
        assert not any(i.endswith("n") for i in ids)  # another position: dropped
        named = {m for n in c["notes"] for m in n.get("merged_events", [])}
        for n in c["notes"]:
            assert not n["event"].endswith(("f", "n"))  # no left-out event plays
            if n["event"] + "f" in by_id and not n["event"].endswith("c"):
                assert n["event"] + "f" in named  # named on its position (root or chord tone)
    expert = _notes(gap, "guitar")["guitar.expert"]
    assert any(n["event"].endswith("c") for n in expert["notes"])  # chord tones stay notes
    # Other parts are untouched; the files still validate (tiers nest, links, I9).
    for inst in ("drums", "bass"):
        assert _notes(plain, inst) == _notes(gap, inst)
    assert validate(split_doc(gap, inp), strict=True) == []


def test_the_most_confident_onset_of_a_group_stays(tmp_path):
    """`onset_gap_keep: confidence`: where the second onset is the more confident it stays
    and the first (with its chord tone) is named in its note; elsewhere the first stays.
    Either way no two notes are 1 to 35 ms apart."""
    events = []
    for e in flammed():
        if e["id"].endswith("f") and int(e["id"][-2]) % 2 == 0:
            e = {**e, "confidence": 0.95}
        events.append(e)
    by_id = {e["id"]: e for e in events}
    params = {**BASE, "onset_gap_ms": {"guitar": 35}, "onset_gap_keep": "confidence"}
    charts, inp, report = run_split(tmp_path, events=events, params=params)
    assert report["instruments"]["guitar"]["onset_gap"]["keep"] == "confidence"
    expert = _notes(charts, "guitar")["guitar.expert"]
    plays = {n["event"] for n in expert["notes"]}
    named = {m for n in expert["notes"] for m in n.get("merged_events", [])}
    louder = [e["id"] for e in events if e["id"].endswith("f") and e["confidence"] > 0.9]
    assert louder and all(f in plays and f[:-1] in named for f in louder)
    quiet = [e["id"][:-1] for e in events if e["id"].endswith("f") and e["confidence"] <= 0.9]
    assert quiet and all(g in plays and g + "f" in named for g in quiet if g in plays | named)
    for c in _notes(charts, "guitar").values():
        assert all(not 1 <= g <= 35 for g in _gaps_ms(c, by_id)), c["id"]
    with pytest.raises(ValueError):
        run_split(tmp_path / "bad", events=events, params={**params, "onset_gap_keep": "x"})
    assert validate(split_doc(charts, inp), strict=True) == []


def _shift(e: dict, d: int, on_grid: bool) -> dict:
    return {
        **e,
        "sample": e["sample"] + d,
        "raw_sample": e["raw_sample"] + d,
        "residual_samples": e["residual_samples"] + d,
        "on_grid": on_grid,
    }


def test_the_onset_nearest_the_grid_stays(tmp_path):
    """`onset_gap_keep: grid`: where a note comes 25 ms early (off the grid) and its second
    onset is on the grid, the second stays; elsewhere the note on the grid stays and its flam,
    25 ms late, goes. `first` keeps the early note."""
    d = 25 * MS
    events = []
    for e in flammed():
        if e["stem"] == "guitar" and e["id"][-1] == "3":  # each bar's fourth note
            e = _shift(e, -d, False)
        elif e["stem"] == "guitar" and e["id"].endswith("3f"):
            e = _shift(e, -d, True)
        events.append(e)
    events.sort(key=lambda e: (e["sample"], e["id"]))
    by_id = {e["id"]: e for e in events}
    early = [i for i, e in by_id.items() if e["stem"] == "guitar" and i[-1] == "3"]

    def expert(keep):
        params = {**BASE, "onset_gap_ms": {"guitar": 35}, "onset_gap_keep": keep}
        charts, inp, _ = run_split(tmp_path / keep, events=events, params=params)
        return charts, inp, {n["event"] for n in _notes(charts, "guitar")["guitar.expert"]["notes"]}

    charts, inp, plays = expert("grid")
    assert not any(g in plays for g in early)
    assert any(g + "f" in plays for g in early)
    assert not any(i.endswith("f") and i[:-1] not in early for i in plays)
    for c in _notes(charts, "guitar").values():
        assert all(not 1 <= g <= 35 for g in _gaps_ms(c, by_id)), c["id"]
    assert validate(split_doc(charts, inp), strict=True) == []
    _c, _i, first = expert("first")
    assert any(g in first for g in early) and not any(g + "f" in first for g in early)


def test_keep_leaves_one_position_as_a_chord(tmp_path):
    """`onset_gap_same_position: keep`: a second onset on its note's grid position (the
    fixture's flams, 25 ms late) is a chord tone and stays; the note on the next 16th, within
    35 ms of both, leaves. No two notes at different positions are 1 to 35 ms apart."""
    events = flammed()
    by_id = {e["id"]: e for e in events}
    params = {**BASE, "onset_gap_ms": {"guitar": 35}, "onset_gap_same_position": "keep"}
    charts, inp, report = run_split(tmp_path, events=events, params=params)
    row = report["instruments"]["guitar"]["onset_gap"]
    assert row["same_position_rule"] == "keep"
    assert row["same_position"] == 0
    assert row["left_out"] == sum(1 for e in events if e["id"].endswith("n"))
    for c in _notes(charts, "guitar").values():
        ids = {i for n in c["notes"] for i in (n["event"], *n.get("merged_events", []))}
        assert not any(i.endswith("n") for i in ids), c["id"]
        on = sorted((by_id[n["event"]]["sample"], by_id[n["event"]]["beat"]) for n in c["notes"])
        for (sa, ba), (sb, bb) in zip(on, on[1:], strict=False):
            assert not (1 <= (sb - sa) / MS <= 35 and ba != bb), c["id"]
    # the flams stay candidates: expert plays as many as without the gap (its chord cap and
    # tier choice leave a few out either way)
    plain, _inp, _r = run_split(tmp_path / "plain", events=events, params=BASE)
    flams = [e["id"] for e in events if e["id"].endswith("f")]

    def played(cs):
        ex = _notes(cs, "guitar")["guitar.expert"]
        plays = {i for n in ex["notes"] for i in (n["event"], *n.get("merged_events", []))}
        return sum(f in plays for f in flams)

    assert played(charts) >= played(plain) > 0.9 * len(flams)
    with pytest.raises(ValueError):
        run_split(
            tmp_path / "bad", events=events, params={**params, "onset_gap_same_position": "x"}
        )
    assert validate(split_doc(charts, inp), strict=True) == []


def test_same_position_per_part(tmp_path):
    """`onset_gap_same_position` per part (0.13.1): a dict naming the guitar gives the guitar
    charts of that rule's string; a part it does not name merges; a rule other than merge or
    keep is refused."""
    events = flammed()
    gap = {**BASE, "onset_gap_ms": {"guitar": 35}}

    def run(name, same):
        charts, _inp, report = run_split(
            tmp_path / name, events=events, params={**gap, "onset_gap_same_position": same}
        )
        return _notes(charts, "guitar"), report["instruments"]["guitar"]["onset_gap"]

    keep, keep_row = run("keep", "keep")
    merge, merge_row = run("merge", "merge")
    assert keep != merge
    named, named_row = run("named", {"guitar": "keep", "piano": "merge"})
    assert named == keep and named_row == keep_row
    assert named_row["same_position_rule"] == "keep"
    other, other_row = run("other", {"piano": "keep"})
    assert other == merge and other_row == merge_row
    assert other_row["same_position_rule"] == "merge"
    with pytest.raises(ValueError):
        run("bad", {"guitar": "keep", "vocals": "x"})


def test_keep_per_part(tmp_path):
    """`onset_gap_keep` per part (0.13.2): a dict naming the guitar gives the guitar charts of
    that order's string; a part it does not name keeps the first; an order other than first,
    confidence or grid is refused. Half the flams are the more confident (as in
    test_the_most_confident_onset_of_a_group_stays), so the two orders differ."""
    events = [
        {**e, "confidence": 0.95} if e["id"].endswith("f") and int(e["id"][-2]) % 2 == 0 else e
        for e in flammed()
    ]
    gap = {**BASE, "onset_gap_ms": {"guitar": 35}}

    def run(name, keep):
        charts, _inp, report = run_split(
            tmp_path / name, events=events, params={**gap, "onset_gap_keep": keep}
        )
        return _notes(charts, "guitar"), report["instruments"]["guitar"]["onset_gap"]

    conf, conf_row = run("confidence", "confidence")
    first, first_row = run("first", "first")
    assert conf != first
    named, named_row = run("named", {"guitar": "confidence", "vocals": "first"})
    assert named == conf and named_row == conf_row and named_row["keep"] == "confidence"
    other, other_row = run("other", {"piano": "confidence"})
    assert other == first and other_row == first_row and other_row["keep"] == "first"
    with pytest.raises(ValueError):
        run("bad", {"guitar": "confidence", "vocals": "x"})


def test_on_the_grid_a_position_is_one_time(tmp_path):
    """Judged on the grid, a position's events share its time: only the next 16th (31 ms
    after) is a flam there."""
    events = flammed()
    params = {**BASE, "time_basis": "grid", "onset_gap_ms": {"guitar": 35}}
    _charts, _inp, report = run_split(tmp_path, events=events, params=params)
    row = report["instruments"]["guitar"]["onset_gap"]
    assert row["same_position"] == 0
    assert row["left_out"] == sum(1 for e in events if e["id"].endswith("n"))


def test_without_the_option_nothing_changes(tmp_path):
    events = flammed()
    a = run_split(tmp_path / "a", events=events, params=BASE)
    b = run_split(tmp_path / "b", events=events, params={**BASE, "onset_gap_ms": {}})
    assert a[0] == b[0]
    assert "onset_gap" not in a[2]["instruments"]["guitar"]


GAP_KEYS = ("onset_gap_ms", "onset_gap_keep", "onset_gap_same_position")
KEPT_IN_STEP = (
    "split_one_lane",
    "split_keys_contour",
    "split_keys_piece_melody",
    "split_late_floor_off",
    "split_ridden_taps",
    "split_mix_parts",
    "split_mix_parts16",
    "split_mix_floor03",
    "split_pool_bass_beats",
    "split_pool_fill",
    "split_no_fill",
    "split_wide_pool",
    "split_keys_v7",
)


def _without_gap(params: dict) -> dict:
    return {k: v for k, v in params.items() if k not in GAP_KEYS}


@pytest.mark.parametrize(
    "name,gap,keep,same",
    [
        ("split_onset_gap20", 20, None, None),
        ("split_onset_gap35", 35, None, None),
        ("split_onset_gap35_confident", 35, "confidence", None),
        ("split_onset_gap35_grid", 35, "grid", None),
        ("split_onset_gap35_confident_chords", 35, "confidence", "keep"),
        ("split_onset_gap35_grid_chords", 35, "grid", "keep"),
    ],
)
def test_the_profiles_set_the_gap_on_the_pitched_parts_only(name, gap, keep, same):
    """The gap profiles are split with their own gap on bass, guitar, piano and vocals."""
    assert SplitSelector.defaults["onset_gap_ms"] == {}
    assert SplitSelector.defaults["onset_gap_keep"] == "first"
    assert SplitSelector.defaults["onset_gap_same_position"] == "merge"
    s = load_profile("split").select.params
    p = load_profile(name).select.params
    assert p.pop("onset_gap_ms") == dict.fromkeys(("bass", "guitar", "piano", "vocals"), gap)
    assert p.pop("onset_gap_keep", None) == keep
    assert p.pop("onset_gap_same_position", None) == same
    assert p == _without_gap(s)


def test_the_default_gaps_piano_guitar_and_vocals():
    """Since 2026-12-12 split, and so the default, makes piano onsets at different grid
    positions within 35 ms one onset, the more confident staying, one position staying a chord
    (rule 2 won; docs/DECISIONS.md); guitar and vocals take the same gap, an onset on a kept
    one's position merging into it (track H's Clone Hero search). split_onset_gap_piano gives
    the piano's gap alone, split_no_onset_gap the parts without any gap, and every profile kept
    in step with split carries the same gaps. Since C28 the vocals keep the first onset of a
    close group (track H's train songs); split_onset_gap_v9 keeps version 9's gaps."""
    s = load_profile("split").select.params
    assert s["onset_gap_ms"] == {"piano": 35, "guitar": 35, "vocals": 35}
    assert s["onset_gap_keep"] == {"piano": "confidence", "guitar": "confidence", "vocals": "first"}
    assert load_profile("split_onset_gap_v9").select.params == {**s, "onset_gap_keep": "confidence"}
    assert s["onset_gap_same_position"] == {"piano": "keep", "guitar": "merge", "vocals": "merge"}
    d = load_profile("split_wide_pool").select.params
    assert {k: v for k, v in d.items() if k != "mix_heuristic"} == s
    assert load_profile("split_no_onset_gap").select.params == _without_gap(s)
    assert load_profile("split_onset_gap_piano").select.params == {
        **_without_gap(s),
        "onset_gap_ms": {"piano": 35},
        "onset_gap_keep": "confidence",
        "onset_gap_same_position": "keep",
    }
    for name in KEPT_IN_STEP:
        p = load_profile(name).select.params
        assert {k: p.get(k) for k in GAP_KEYS} == {k: s[k] for k in GAP_KEYS}, name
