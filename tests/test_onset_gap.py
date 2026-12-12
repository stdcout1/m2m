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
    assert row == {"ms": 35.0, "left_out": n_flams + n_next, "same_position": n_flams}
    for c in _notes(gap, "guitar").values():
        assert all(not 1 <= g <= 35 for g in _gaps_ms(c, by_id)), c["id"]
        ids = {i for n in c["notes"] for i in (n["event"], *n.get("merged_events", []))}
        assert not any(i.endswith("n") for i in ids)  # another position: dropped
        for n in c["notes"]:
            assert not n["event"].endswith(("f", "n"))  # no left-out event plays
            if n["event"] + "f" in by_id and not n["event"].endswith("c"):
                assert n["event"] + "f" in n.get("merged_events", [])  # named, same position
    expert = _notes(gap, "guitar")["guitar.expert"]
    assert any(n["event"].endswith("c") for n in expert["notes"])  # chord tones stay notes
    # Other parts are untouched; the files still validate (tiers nest, links, I9).
    for inst in ("drums", "bass"):
        assert _notes(plain, inst) == _notes(gap, inst)
    assert validate(split_doc(gap, inp), strict=True) == []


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


@pytest.mark.parametrize("gap", [20, 35])
def test_the_profiles_set_the_gap_on_the_pitched_parts_only(gap):
    """split_onset_gap20/35 are split with the gap on bass, guitar, piano and vocals; split
    itself keeps every onset (the default goes in on rule 2's result)."""
    assert SplitSelector.defaults["onset_gap_ms"] == {}
    s = load_profile("split").select.params
    assert "onset_gap_ms" not in s
    p = load_profile(f"split_onset_gap{gap}").select.params
    assert p.pop("onset_gap_ms") == dict.fromkeys(("bass", "guitar", "piano", "vocals"), gap)
    assert p == s
