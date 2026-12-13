"""The scorecard's difficulty family (m2m.scorecard.difficulty): the star-rating port against
rosu-pp-py's values, and every key under the corruption that guards it, on synthetic charts
(always) and on a real StepMania song's charts (skipped where the data is absent)."""

import json
import time
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest

from m2m.scorecard import core, corrupt, difficulty

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "shared" / "cache" / "track_h" / "work_sm"
SM = ROOT / "shared" / "datasets" / "tier_h_sm"
SR = 48000
SPB = 24000  # 120 BPM


# ------------------------------------------------------------------------------------ #
# The port
# ------------------------------------------------------------------------------------ #


def pinned_maps():
    """Small charts (keys, [(start ms, column, end ms or None)]) in file order."""
    m = {}
    m["stream_4k"] = (4, [(1000 + i * 110, (i * 3) % 4, None) for i in range(120)])
    m["jack_7k"] = (7, [(1000 + i * 130, 3, None) for i in range(90)])
    chords = []
    for i in range(80):
        cols = []
        for c in ((i * 3 + 1) % 4, i % 4, (i * 7 + 2) % 4):
            if c not in cols:
                cols.append(c)
        chords += [(1000 + i * 190, c, None) for c in cols]
    m["chords_4k"] = (4, chords)
    rel = []
    for i in range(60):
        t = 1000 + i * 400
        rel += [(t, 0, t + 800), (t + 100, 1, t + 800 + (0, 10, 25, 30, 35, 60, 120)[i % 7])]
        rel.append((t + 200, 2, None))
    m["ln_releases_4k"] = (4, sorted(rel))
    mixed = []
    for i in range(140):
        t = 1000 + i * 250
        c = (i * 5) % 7
        mixed.append((t, c, t + 100 + (i * 137) % 1100 if i % 3 == 0 else None))
        if i % 4 == 0:
            mixed.append((t, (c + 3) % 7, None))
    m["ln_mixed_7k"] = (7, mixed)
    m["breaks_4k"] = (
        4,
        [(1000 + i * 100, i % 4, None) for i in range(50)]
        + [(20000 + i * 90, (i * 2) % 4, None) for i in range(80)],
    )
    return m


# rosu-pp-py 4.0.2 on these maps written as .osu files (scripts/track_h/difficulty_crosscheck.py).
ROSU_STARS = {
    "breaks_4k": 2.6603100659379737,
    "chords_4k": 3.150338796233467,
    "jack_7k": 2.620567920572746,
    "ln_mixed_7k": 1.7552145813794269,
    "ln_releases_4k": 2.859607845647149,
    "stream_4k": 1.9825182721092087,
}


@pytest.mark.parametrize("name", sorted(ROSU_STARS))
def test_port_matches_rosu_pp(name):
    keys, notes = pinned_maps()[name]
    stars = difficulty.star_rating(
        [n[0] for n in notes],
        [n[2] if n[2] is not None else n[0] for n in notes],
        [n[1] for n in notes],
        keys,
    )
    assert stars == pytest.approx(ROSU_STARS[name], abs=1e-9)


def test_port_edge_cases():
    assert difficulty.star_rating([], [], [], 4) == 0.0
    assert difficulty.star_rating([1000.0], [1000.0], [0], 4) == 0.0
    # The legacy sort orders by rounded start whatever the input order.
    a = difficulty._legacy_sort(list(range(200, 0, -1)), lambda x: x // 3)
    assert [x // 3 for x in a] == sorted(x // 3 for x in a)


# ------------------------------------------------------------------------------------ #
# Synthetic charts
# ------------------------------------------------------------------------------------ #


def _chart(beats, lanes=None, hold_beats=None, n_lanes=4, tier=None, **kw) -> core.Notes:
    """Notes at exact beats, 120 BPM, starting 1 s in; lanes None: no lanes."""
    beats = [Fraction(b) for b in beats]
    start = np.array([SR + int(b * SPB) for b in beats], dtype=np.int64)
    hold_beats = hold_beats or [None] * len(beats)
    end = np.array(
        [SR + int((b + h) * SPB) if h else -1 for b, h in zip(beats, hold_beats, strict=True)],
        dtype=np.int64,
    )
    lane = np.array(lanes if lanes is not None else [-1] * len(beats), dtype=np.int64)
    n = core.Notes(
        id=kw.pop("id", tier or "x"),
        source=kw.pop("source", "ours"),
        sample_rate=SR,
        start=start,
        end=end,
        lane=lane,
        beat=beats,
        n_lanes=n_lanes if lanes is not None else None,
        tier=tier,
        **kw,
    )
    return corrupt._sorted(n)


def _song():
    return core.Song(item="t", sample_rate=SR, num_samples=SR * 70, audio_path=None)


def _ladder_charts(lanes=True, source="ours", mode=None):
    """easy one note per second, normal 2, hard 4, expert 8 with chords; holds on easy."""
    steps = {"easy": Fraction(2), "normal": Fraction(1), "hard": Fraction(1, 2)}
    out = {}
    for t, step in steps.items():
        beats = [i * step for i in range(int(120 / step))]
        out[t] = _chart(
            beats,
            [i % 4 for i in range(len(beats))] if lanes else None,
            [Fraction(1) if (t == "easy" and i % 4 == 0) else None for i in range(len(beats))],
            tier=t,
            source=source,
            mode=mode,
            difficulty=t.capitalize(),
        )
    beats, ls = [], []
    for i in range(480):
        b = Fraction(i, 4)
        beats.append(b)
        ls.append(i % 4)
        if i % 8 == 0:
            beats.append(b)
            ls.append((i + 2) % 4)
    out["expert"] = _chart(
        beats,
        ls if lanes else None,
        tier="expert",
        source=source,
        mode=mode,
        difficulty="Expert",
    )
    return out


def test_one_lane_merges_chords_and_cuts_holds():
    n = _chart([0, 0, 1, 2], [0, 1, 2, 3], [None, Fraction(3), None, None])
    s, e = difficulty.one_lane(n)
    assert len(s) == 3  # the chord at beat 0 is one onset
    assert e[0] == s[1]  # its hold (to beat 3) is cut at the next onset
    assert e[1] == s[1] and e[2] == s[2]  # taps end where they start
    assert difficulty.sr_lanes(_chart([0, 1, 2])) is None  # no lanes
    assert difficulty.sr_one_lane(_chart([0, 1, 2])) > 0


def test_star_rating_onset_rate_under_double_and_drop():
    lad = _ladder_charts()
    for t, n in lad.items():
        for key, fn in (
            ("sr", difficulty.sr_lanes),
            ("sr_1lane", difficulty.sr_one_lane),
            ("onset_rate", difficulty.onset_rate),
        ):
            v = fn(n)
            assert fn(corrupt.double(n)) > v, (t, key)
            assert fn(corrupt.drop(n, 0.5)) < v, (t, key)
    # Registered as band keys, guarded by these corruptions.
    for k in ("sr", "sr_1lane", "onset_rate"):
        assert core.KEYS[k].direction == "band" and core.KEYS[k].family == "difficulty"


def test_groove_radar_under_corruptions():
    song = _song()
    lad = _ladder_charts()
    ex, easy = lad["expert"], lad["easy"]
    r = difficulty.radar_time(ex, song)
    assert difficulty.radar_time(corrupt.double(ex), song)["radar_stream"] > r["radar_stream"]
    assert difficulty.radar_time(corrupt.drop(ex, 0.5), song)["radar_stream"] < r["radar_stream"]
    assert r["radar_air"] > 0
    assert difficulty.radar_time(corrupt.drop(ex, 0.5), song)["radar_air"] < r["radar_air"]
    assert difficulty.radar_time(easy, song)["radar_freeze"] > 0
    assert difficulty.radar_time(corrupt.drop_holds(easy), song)["radar_freeze"] == 0
    b = difficulty.radar_beats(ex, song)
    # Expert's densest 8 beats, both ends in: 33 sixteenths and 5 chord notes, 2 beats a second.
    assert b["radar_voltage"] == pytest.approx(38 / 8 * 2 / 10, rel=1e-3)
    assert b["radar_chaos"] == pytest.approx(240 / 70 * 0.5)  # its 16ths off the 8th grid
    dropped = difficulty.radar_beats(corrupt.drop(ex, 0.5), song)
    assert dropped["radar_voltage"] < b["radar_voltage"]
    assert dropped["radar_chaos"] < b["radar_chaos"]
    hard = lad["hard"]  # every 8th: no chaos until notes move off the grid
    assert difficulty.radar_beats(hard, song)["radar_chaos"] == 0
    assert difficulty.radar_beats(difficulty.offgrid(hard), song)["radar_chaos"] > 0


def test_sr_gap_under_corruptions():
    song = _song()
    ours, human = _ladder_charts()["hard"], _ladder_charts(source="human")["hard"]
    g = difficulty.star_rating_gap(ours, human, song)
    assert g["sr_gap"] == pytest.approx(0) and g["sr_gap_lanes"] == pytest.approx(0)
    up = difficulty.star_rating_gap(corrupt.double(ours), human, song)
    down = difficulty.star_rating_gap(corrupt.drop(ours, 0.5), human, song)
    assert up["sr_gap"] > 0 and up["sr_gap_lanes"] > 0
    assert down["sr_gap"] < 0 and down["sr_gap_lanes"] < 0
    # Our expert where our easy should be: the easy pair's gap grows.
    sw = corrupt.swap_tiers(_ladder_charts())
    easy_h = _ladder_charts(source="human")["easy"]
    assert difficulty.star_rating_gap(sw["easy"], easy_h, song)["sr_gap"] > 1
    lane_less = difficulty.star_rating_gap(_ladder_charts(lanes=False)["hard"], human, song)
    assert lane_less["sr_gap"] == pytest.approx(0) and lane_less["sr_gap_lanes"] is None


@pytest.fixture
def step_limit(monkeypatch):
    bands = {"sources": {"sm": {"ladder": {"step_log_rate": {"p90": 0.8}}}}}
    monkeypatch.setattr(difficulty, "bands", lambda: bands)


def test_ladder_under_corruptions(step_limit):
    song = _song()
    ours = _ladder_charts(lanes=False)
    humans = list(_ladder_charts(source="human", mode="dance-single").values())
    out = difficulty.tier_ladder(ours, humans, song)
    assert out["tier_order_ok"] == 1.0
    assert out["tier_spread"] == pytest.approx(np.log(8), rel=0.05)
    for t in core.TIERS:
        assert out[f"ladder_ratio_{t}"] == pytest.approx(1.0)
    assert out["ladder_log_err"] == pytest.approx(0.0)
    sw = difficulty.tier_ladder(corrupt.swap_tiers(ours), humans, song)
    assert sw["tier_order_ok"] == 0.0 and sw["tier_spread"] < 0
    assert sw["ladder_log_err"] > 1
    doubled = difficulty.tier_ladder({t: corrupt.double(n) for t, n in ours.items()}, humans, song)
    dropped = difficulty.tier_ladder(
        {t: corrupt.drop(n, 0.5) for t, n in ours.items()}, humans, song
    )
    for t in core.TIERS:
        assert doubled[f"ladder_ratio_{t}"] == pytest.approx(2.0, rel=0.02)
        assert 0.4 < dropped[f"ladder_ratio_{t}"] < 0.6  # a chord survives either note's drop
    assert doubled["ladder_log_err"] > 0.6 and dropped["ladder_log_err"] > 0.6
    # A step wider than the human ladders show fails the check: drop most of easy.
    thin = dict(ours, easy=corrupt.drop(ours["easy"], 0.75))
    assert difficulty.tier_ladder(thin, humans, song)["tier_order_ok"] == 0.0


def test_rank_corr_under_swapped_tiers():
    song = _song()
    humans = []
    for level, n in zip((2, 4, 7, 10), _ladder_charts(source="human").values(), strict=True):
        n.mode, n.level = "dance-single", float(level)
        humans.append(n)
    v = difficulty.rating_validity({}, humans, song)
    assert v["sr_rank_corr"] == pytest.approx(1.0)
    assert v["sr_1lane_rank_corr"] == pytest.approx(1.0)
    # The easy and expert charts' notes exchanged under their labels.
    sw = [*humans]
    sw[0], sw[3] = corrupt.swap_tiers({"easy": humans[0], "expert": humans[3]}).values()
    sw[0].level, sw[3].level = 2.0, 10.0
    w = difficulty.rating_validity({}, sw, song)
    assert w["sr_rank_corr"] < 0.5 and w["sr_1lane_rank_corr"] < 0.5


def test_every_key_is_registered_with_a_corruption():
    mine = [m for m in core.REGISTRY.values() if m.family == "difficulty"]
    keys = {k.name for m in mine for k in m.keys}
    assert {"sr", "sr_1lane", "sr_gap", "tier_order_ok", "tier_spread", "sr_rank_corr"} <= keys
    assert {f"ladder_ratio_{t}" for t in core.TIERS} <= keys
    assert {f"radar_{r}" for r in ("stream", "voltage", "air", "freeze", "chaos")} <= keys
    assert all(m.corruption for m in mine)


# ------------------------------------------------------------------------------------ #
# A real song: our v3_layered charts and the human StepMania charts
# ------------------------------------------------------------------------------------ #


def _read(path: Path) -> dict:
    for _ in range(5):  # the track H runner may be rewriting the file
        try:
            return json.loads(path.read_text())
        except json.JSONDecodeError:
            time.sleep(1)
    pytest.skip(f"{path} is being rewritten")


@pytest.fixture(scope="module")
def real():
    if not (WORK / "runs.jsonl").exists() or not (SM / "index.json").exists():
        pytest.skip("track H's StepMania work dirs are absent")
    index = {i["id"]: i for i in json.loads((SM / "index.json").read_text())["items"]}
    for line in (WORK / "runs.jsonl").read_text().splitlines():
        r = json.loads(line)
        chart = WORK / Path(r.get("work", "")).name / "chart.json"
        # Train songs only: no test reads a held-out song's run.
        if r.get("ok") and index.get(r["item"], {}).get("split") == "train" and chart.exists():
            doc = _read(chart)
            item = index[r["item"]]
            hdoc = _read(SM / item["human"])
            song = core.Song(
                item=item["id"],
                sample_rate=doc["audio"]["sample_rate"],
                num_samples=doc["audio"]["num_samples"],
                audio_path=SM / item["file"],
            )
            return doc, core.humans(hdoc, ("dance-single",)), song
    pytest.skip("no StepMania song has a chart yet")


def test_real_star_rating_and_rate(real):
    doc, humans, song = real
    tiers = core.whole_song(doc)
    assert set(tiers) == set(core.TIERS)
    for t, n in tiers.items():
        for fn in (difficulty.sr_one_lane, difficulty.onset_rate):
            v = fn(n)
            assert fn(corrupt.double(n)) > v and fn(corrupt.drop(n, 0.5)) < v, (t, fn.__name__)
    drums = core.ours(doc, "drums.expert")
    v = difficulty.sr_lanes(drums)
    assert (
        difficulty.sr_lanes(corrupt.double(drums))
        > v
        > difficulty.sr_lanes(corrupt.drop(drums, 0.5))
    )
    for h in humans:  # the human charts collapse to one lane and keep their lanes
        assert difficulty.sr_lanes(h) > 0 and difficulty.sr_one_lane(h) > 0


def test_real_radar(real):
    doc, _, song = real
    ex = core.whole_song(doc)["expert"]
    r = difficulty.radar_time(ex, song)
    assert difficulty.radar_time(corrupt.double(ex), song)["radar_stream"] > r["radar_stream"]
    assert difficulty.radar_time(corrupt.drop(ex, 0.5), song)["radar_stream"] < r["radar_stream"]
    if r["radar_freeze"]:
        assert difficulty.radar_time(corrupt.drop_holds(ex), song)["radar_freeze"] == 0
    b = difficulty.radar_beats(ex, song)
    d = difficulty.radar_beats(corrupt.drop(ex, 0.5), song)
    assert d["radar_voltage"] < b["radar_voltage"] and d["radar_chaos"] <= b["radar_chaos"]
    assert difficulty.radar_beats(difficulty.offgrid(ex), song)["radar_chaos"] > b["radar_chaos"]


def test_real_pairs_and_ladder(real):
    doc, humans, song = real
    tiers = core.whole_song(doc)
    named = [h for h in humans if h.tier in tiers]
    assert named
    for h in named:
        g = difficulty.star_rating_gap(tiers[h.tier], h, song)["sr_gap"]
        assert difficulty.star_rating_gap(corrupt.double(tiers[h.tier]), h, song)["sr_gap"] > g
        assert difficulty.star_rating_gap(corrupt.drop(tiers[h.tier], 0.5), h, song)["sr_gap"] < g
    out = difficulty.tier_ladder(tiers, humans, song)
    sw = difficulty.tier_ladder(corrupt.swap_tiers(tiers), humans, song)
    assert sw["tier_order_ok"] == 0.0
    assert sw["tier_spread"] < 0 < out["tier_spread"]
    doubled = difficulty.tier_ladder({t: corrupt.double(n) for t, n in tiers.items()}, humans, song)
    for t in core.TIERS:
        if out[f"ladder_ratio_{t}"] is not None:
            assert doubled[f"ladder_ratio_{t}"] > out[f"ladder_ratio_{t}"]


def test_real_rank_corr(real):
    _, humans, song = real
    v = difficulty.rating_validity({}, humans, song)["sr_rank_corr"]
    if v is None or len(humans) < 3:
        pytest.skip("too few labelled charts in this song")
    lo = min(humans, key=lambda h: h.level)
    hi = max(humans, key=lambda h: h.level)
    sw = corrupt.swap_tiers({"a": lo, "b": hi}, "a", "b")
    sw["a"].level, sw["b"].level = lo.level, hi.level
    sw["a"].mode = sw["b"].mode = "dance-single"
    swapped = [sw["a"] if h is lo else sw["b"] if h is hi else h for h in humans]
    assert difficulty.rating_validity({}, swapped, song)["sr_rank_corr"] < v
