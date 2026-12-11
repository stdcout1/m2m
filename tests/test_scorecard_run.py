"""The scorecard's runner pieces, the timing and closeness families, and the table."""

import numpy as np
import pytest

from m2m.scorecard import closeness as sc_close  # noqa: F401 - registers the family
from m2m.scorecard import core, corrupt, run, table, timing

SR = 1000


def notes(start, tier=None, lanes=None, sr=SR):
    start = np.asarray(start, dtype=np.int64)
    return core.Notes(
        id=tier or "h",
        source="ours",
        sample_rate=sr,
        start=start,
        end=np.full(len(start), -1),
        lane=np.full(len(start), -1) if lanes is None else np.asarray(lanes),
        tier=tier,
    )


def test_pairings_by_name_and_by_density():
    tiers = {
        t: notes(np.arange(0, 60000, 1000 // r), t)
        for t, r in zip(core.TIERS, (1, 2, 4, 8), strict=True)
    }
    human = notes(np.arange(0, 60000, 250), "hard")  # 4 per second, named Hard
    human.tier = "easy"  # its name says easy; its density says hard
    got = run.pairings(tiers, [human], SR)
    assert ("name", "easy") in [(how, t) for _h, how, t in got]
    assert ("density", "hard") in [(how, t) for _h, how, t in got]


def test_keysound_timing_moves_under_a_shift():
    attacks = np.arange(1000, 60000, 400)
    est = notes(attacks)
    sr = SR
    base = timing._timing(est.start, attacks, sr, "k_")
    assert base["k_precision_5ms"] == 1.0 and base["k_timing_bias_ms"] == 0.0
    late = corrupt.shift(est, 15)
    r = timing._timing(late.start, attacks, sr, "k_")
    assert r["k_precision_10ms"] == 0.0 and r["k_precision_20ms"] == 1.0
    assert r["k_timing_bias_ms"] == pytest.approx(15.0)
    assert r["k_timing_p95_ms"] == pytest.approx(15.0)


def test_close_pair_metric_and_ceiling():
    song = core.Song(item="x", sample_rate=SR, num_samples=70000, audio_path=None)
    h = notes(np.arange(2000, 60000, 300))
    ours = notes(np.arange(2000, 60000, 300))
    r = sc_close.close(ours, h, song)
    assert r["close_f1_5ms"] == 1.0 and r["close_density_ratio"] == pytest.approx(1.0)
    r2 = sc_close.close(corrupt.shift(ours, 30), h, song)
    assert r2["close_f1_20ms"] < 0.1 and r2["close_f1_50ms"] == 1.0
    easy = notes(np.arange(2000, 60000, 600))
    easy.level, h.level = 1, 2
    c = sc_close.human_ceiling([h, easy], song)
    assert c["close_ceiling_f1_50ms"] == pytest.approx(2 * 1 * 0.5 / 1.5, abs=0.01)


def _doc():
    rows = []
    for k, item in enumerate(("a", "b", "c")):
        base = {"item": item, "split": "train", "song": item}
        rows.append(
            {**base, "variant": None, "kind": "humans", "values": {"close_ceiling_f1_50ms": 0.8}}
        )
        for v, f1 in (("default", 0.4 + 0.01 * k), ("layered", 0.6 + 0.01 * k)):
            rows.append(
                {
                    **base,
                    "variant": v,
                    "kind": "pair",
                    "group": "whole",
                    "pairing": "density",
                    "tier": "hard",
                    "values": {"close_f1_50ms": f1},
                }
            )
            rows.append({**base, "variant": v, "kind": "cost", "values": {"replay_s": 0.3}})
    return {
        "dataset": "t",
        "split": "train",
        "profile": "p",
        "families": ["closeness"],
        "variants": ["default", "layered"],
        "items": ["a", "b", "c"],
        "keys": run.key_table(),
        "rows": rows,
    }


def test_table_headline_is_a_share_of_the_ceiling():
    res = table.Results(_doc())
    hd = table.headline_per_song(res, "closeness", "layered")
    assert hd["a"] == pytest.approx(0.75)
    assert table.headline_per_song(res, "timing", "layered") == {}
    md = table.render(_doc())
    assert "| layered |" in md and "overall (of 7)" in md
    m, ci, n = table.paired(
        res.per_song("close_f1_50ms", kind="pair", variant="layered", pairing="density"),
        res.per_song("close_f1_50ms", kind="pair", variant="default", pairing="density"),
    )
    assert n == 3 and m == pytest.approx(0.2)


def test_part_maps_pair_by_instrument_and_the_part_ceiling():
    maps = {}
    for t, r in zip(core.TIERS, (1, 2, 4, 8), strict=True):
        for inst in ("drums", "bass"):
            n = notes(np.arange(0, 60000, 1000 // r), t)
            n.instrument, n.id = inst, f"{inst}.{t}"
            maps[n.id] = n
    kick = notes(np.arange(0, 60000, 500), "hard")
    kick.instrument, kick.piece = "drums", "kick"
    maps["drums.kick.hard"] = kick
    drums = run.part_tiers(maps, "drums")
    assert sorted(drums) == sorted(core.TIERS) and drums["hard"].piece is None
    song = core.Song(item="x", sample_rate=SR, num_samples=70000, audio_path=None)
    a = notes(np.arange(2000, 60000, 300))
    b = notes(np.arange(2000, 60000, 600))
    a.level, b.level = 2, 1
    a.instrument = b.instrument = "drums"
    c = sc_close.human_ceiling([a, b], song)
    assert c["close_ceiling_f1_50ms"] is None
    assert c["close_part_ceiling_f1_50ms"] == pytest.approx(2 * 0.5 / 1.5, abs=0.01)
