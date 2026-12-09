"""Snapping rules (handoff, stage 3) and refinement."""

from fractions import Fraction as F

import numpy as np

from m2m import lattice, synth
from m2m.audio import CanonicalAudio
from m2m.timebase import TempoMap

SR = 44100


def tempo_map(bpm: str, s0: int = 10000, beats: int = 64, bpb: int = 4) -> dict:
    period = 60 * F(SR) / F(bpm)
    return {
        "kind": "piecewise_constant",
        "anchors": [
            {"beat": [0, 0, 1], "sample": s0},
            {"beat": [beats, 0, 1], "sample": round(s0 + beats * period)},
        ],
        "time_signatures": [{"beat": [0, 0, 1], "numerator": bpb, "denominator": 4}],
    }


def snapper(bpm="120", **cfg):
    return lattice.Snapper(tempo_map(bpm), SR, lattice.settings(cfg)), TempoMap(
        tempo_map(bpm)["anchors"]
    )


def test_coarsest_divisor_within_tolerance():
    sn, tm = snapper()
    beat, d, residual, on_grid = sn.snap_all([tm.grid_sample(F(5, 2)) + 30])[0]
    assert (beat, d, residual, on_grid) == (F(5, 2), 2, 30, True)
    beat, d, residual, on_grid = sn.snap_all([tm.grid_sample(F(7)) - 100])[0]
    assert (beat, d, on_grid) == (F(7), 1, True)


def test_three_tau_rule_excludes_fine_grids():
    # 174 BPM: a 1/12 beat is 28.7 ms < 3 * 12 ms, so 12 and 16 are not candidates.
    sn, tm = snapper("174")
    assert sn.candidates(tm.grid_sample(F(3))) == [1, 2, 3, 4, 6, 8]
    s = tm.grid_sample(F(1, 12) + 8)
    beat, d, residual, on_grid = sn.snap_all([s])[0]
    assert d in (1, 2, 4, 8) and not on_grid
    assert d == 8  # finest candidate of the (binary) bar's family
    assert residual == s - tm.grid_sample(beat)


def test_triplet_feel_is_voted_per_bar():
    sn, tm = snapper("100")
    triplets = [tm.grid_sample(F(4) + F(k, 3)) for k in (1, 2, 4, 5)]  # bar 1: triplet 8ths
    straight = [tm.grid_sample(F(8) + F(k, 2)) for k in (1, 3, 5)]  # bar 2: straight 8ths
    out = sn.snap_all(triplets + straight)
    assert [d for _, d, _, _ in out[:4]] == [3, 3, 3, 3]
    assert [d for _, d, _, _ in out[4:]] == [2, 2, 2]
    assert all(on for *_, on in out)


def test_off_family_event_still_snaps_when_it_fits():
    sn, tm = snapper("100")
    samples = [tm.grid_sample(F(k, 2)) for k in (1, 3, 5)] + [tm.grid_sample(F(1, 3))]
    out = sn.snap_all(samples)
    assert out[-1][:2] == (F(1, 3), 3) and out[-1][3]


def test_refinement_lands_on_true_attack():
    spec = synth.CaseSpec("t", "click", ((0, "120"),), click_beats=8, seed=7)
    r = synth.render(spec)
    pcm = np.round(np.clip(r.mix, -1, 32767 / 32768) * 32768).astype(np.int16)
    audio = CanonicalAudio(None, pcm, SR)
    truth = [n.sample for n in r.notes]
    cands = [
        {
            "sample": s + off,
            "stem": "mix",
            "class": "onset",
            "strength": 1.0,
            "confidence": 1.0,
            "source": "events.test",
        }
        for s, off in zip(truth, [7 * 44, -9 * 44, 3, -150] * 2, strict=True)
    ]
    events, stats = lattice.build(audio, r.tempo_map, cands, {}, lattice.settings(None))
    assert len(events) == len(truth)
    errors_ms = [(e["sample"] - s) * 1000 / SR for e, s in zip(events, sorted(truth), strict=True)]
    assert max(abs(x) for x in errors_ms) < 1.0, errors_ms  # calibrated refine bias applied
    assert all(e["timing_source"] == "mixture" and e["on_grid"] for e in events)


def _click_case():
    spec = synth.CaseSpec("t", "click", ((0, "120"),), click_beats=8, seed=7)
    r = synth.render(spec)
    pcm = np.round(np.clip(r.mix, -1, 32767 / 32768) * 32768).astype(np.int16)
    return r, CanonicalAudio(None, pcm, SR), sorted(n.sample for n in r.notes)


def test_every_refinement_rule_lands_on_true_attack():
    r, audio, truth = _click_case()
    for rule in lattice.REFINE_RULES:
        cands = [
            {
                "sample": s + off,
                "stem": "mix",
                "class": "onset",
                "strength": 1.0,
                "confidence": 1.0,
                "source": "events.test",
            }
            for s, off in zip(truth, [7 * 44, -9 * 44, 3, -150] * 2, strict=True)
        ]
        cfg = lattice.settings({"refine_rule": rule})
        events, stats = lattice.build(audio, r.tempo_map, cands, {}, cfg)
        assert stats["refine_bias"]["model_id"] == lattice.refine_model_id(cfg)
        errors_ms = [(e["sample"] - s) * 1000 / SR for e, s in zip(events, truth, strict=True)]
        assert max(abs(x) for x in errors_ms) < 1.5, (rule, errors_ms)


def test_merged_duplicates_keep_both_sources():
    r, audio, truth = _click_case()
    cands = []
    for s in truth:
        for src, off in (("events.a", 5 * 44), ("events.b", -6 * 44)):
            cands.append(
                {
                    "sample": s + off,
                    "stem": "drums",
                    "class": "kick",
                    "strength": 0.8,
                    "confidence": 0.9,
                    "source": src,
                }
            )
    events, stats = lattice.build(audio, r.tempo_map, cands, {}, lattice.settings(None))
    assert len(events) == len(truth)
    assert {e["source"] for e in events} == {"events.a+events.b"}
    assert stats["merged_models"] == {"events.a+events.b": ["events.a", "events.b"]}


def test_refine_classes_keeps_detector_time_for_other_classes():
    r, audio, truth = _click_case()
    cands = []
    for s in truth:
        cands.append(
            {
                "sample": s + 300,
                "stem": "mix",
                "class": "kick",
                "strength": 1.0,
                "confidence": 1.0,
                "source": "events.test",
            }
        )
        cands.append(
            {
                "sample": s + 300,
                "stem": "mix",
                "class": "hihat",
                "strength": 1.0,
                "confidence": 1.0,
                "source": "events.test",
            }
        )
    cfg = lattice.settings({"refine_classes": ["hihat"]})
    events, _stats = lattice.build(audio, r.tempo_map, cands, {}, cfg)
    kicks = [e for e in events if e["class"] == "kick"]
    hats = [e for e in events if e["class"] == "hihat"]
    assert all(e["sample"] == e["raw_sample"] and e["timing_source"] == "detector" for e in kicks)
    assert all(e["timing_source"] == "mixture" for e in hats)
    assert max(abs(e["sample"] - s) for e, s in zip(hats, truth, strict=True)) < 44


def _cand(at, stem, cls, source, tm, split_only=False, **extra):
    c = {
        "sample": tm.grid_sample(at) if isinstance(at, F) else at,
        "stem": stem,
        "class": cls,
        "strength": 0.8,
        "confidence": 0.9,
        "source": source,
        **extra,
    }
    if split_only:
        c["split_only"] = True
    return c


def _beat(e) -> F:
    whole, num, den = e["beat"]
    return whole + F(num, den)


def test_split_only_candidates_leave_the_others_as_they_were():
    """Step 4: the split-only layer changes none of the other events (merges, feel votes, ids),
    while its own events snap with every event's votes and continue the ids."""
    tm_doc = tempo_map("100")
    tm = TempoMap(tm_doc["anchors"])
    audio = CanonicalAudio(None, np.zeros((tm.grid_sample(F(40)), 1), dtype=np.int16), SR)
    cfg = lattice.settings({"refine_classes": []})  # detector times: snapping alone decides
    # Bar 1 (beats 4 to 8): two straight hi-hats vote binary; a kick fits no grid point, so
    # its divisor and beat follow the bar's feel (binary: 1/16, triplet: 1/12).
    off_grid_kick = tm.grid_sample(F(629, 100))
    others = [
        _cand(F(9, 2), "drums", "hihat", "events.a", tm),
        _cand(F(11, 2), "drums", "hihat", "events.a", tm),
        _cand(off_grid_kick, "drums", "kick", "events.a", tm),
        _cand(F(12), "drums", "kick", "events.a", tm),
    ]
    # Split-only: five triplet guitar notes in bar 1 (a triplet majority with them), and a
    # second detector's hi-hat that would merge with the first one in a single layer.
    split = [
        _cand(b, "guitar", "note", "events.b", tm, True, pitch_midi=60)
        for b in (F(13, 3), F(14, 3), F(16, 3), F(17, 3), F(20, 3))
    ]
    split.append(_cand(F(9, 2), "drums", "hihat", "events.b", tm, True))

    alone, _ = lattice.build(audio, tm_doc, others, {}, cfg)
    events, split_events, stats = lattice.build_layers(audio, tm_doc, others + split, {}, cfg)
    assert events == alone  # ids, beats, divisors, sources: as without the split-only layer
    kick = next(e for e in events if e["sample"] == off_grid_kick)
    assert (_beat(kick), kick["snap_divisor"], kick["on_grid"]) == (F(101, 16), 16, False)
    assert [e["id"] for e in split_events] == [f"e{len(events) + j:05d}" for j in range(6)]
    assert {e["snap_divisor"] for e in split_events if e["stem"] == "guitar"} == {3}
    assert {e["source"] for e in events} == {"events.a"} and stats["merged_models"] == {}
    assert stats["n_events"] == 10 and stats["n_split_only"] == 6
    everything, _ = lattice.build(audio, tm_doc, others + split, {}, cfg)
    assert everything == lattice.sorted_events(events + split_events)
    # One layer (no split_only flags): the guitar's votes turn the bar triplet and the
    # second hi-hat merges into the first, so the other events change.
    plain = [{k: v for k, v in c.items() if k != "split_only"} for c in others + split]
    single, stats1 = lattice.build(audio, tm_doc, plain, {}, cfg)
    kick1 = next(e for e in single if e["sample"] == off_grid_kick and e["class"] == "kick")
    assert (_beat(kick1), kick1["snap_divisor"]) == (F(25, 4), 12)
    assert stats1["merged_models"] == {"events.a+events.b": ["events.a", "events.b"]}
