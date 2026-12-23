"""L2 on a synthetic 16-bar lattice and local, non-pickle toy weights."""

from dataclasses import replace
from io import BytesIO

import numpy as np
import pytest

from m2m import audio, jsonio, learned_features, learned_rank, replay
from m2m.pipeline import load_profile, with_overrides
from m2m.stages import StageInputs, make_backend
from m2m.timebase import TempoMap, beat_to_fraction
from m2m.validate import validate
from test_selection import N_BEATS, ORIGIN, SPB, SR, sections, tempo_map
from test_split import kick_808_events, split_doc


@pytest.fixture
def model(tmp_path, monkeypatch):
    # Prefer even beats (column 4 = even metric position); ties break by sample.
    tree = b"""tree
objective=cross_entropy

Tree=0
split_feature=4
threshold=0.5
decision_type=2
left_child=-1
right_child=-2
leaf_value=0 2
"""
    detector = BytesIO()
    np.savez(
        detector,
        mu=np.zeros(186, "f"),
        sd=np.ones(186, "f"),
        w0=np.zeros((188, 1), "f"),
        b0=np.ones(1, "f"),
        w1=np.ones((1, 1), "f"),
        b1=np.zeros(1, "f"),
        w2=np.ones((1, 1), "f"),
        b2=np.array([-1], "f"),
    )
    sha = jsonio.sha256_bytes(tree + detector.getvalue())
    monkeypatch.setenv("M2M_SHARED", str(tmp_path))
    root = tmp_path / "weights" / "learned_select" / sha
    root.mkdir(parents=True)
    (root / "gbdt.txt").write_bytes(tree)
    (root / "detect.npz").write_bytes(detector.getvalue())
    return make_backend("select", "learned_select", {"weights_sha256": sha}), root


@pytest.fixture
def inputs(tmp_path):
    events = kick_808_events()
    n = ORIGIN + N_BEATS * SPB + SR
    path = tmp_path / "audio.flac"
    audio.write_flac16(path, np.zeros(n), SR)
    np.save(tmp_path / "activations.npy", np.zeros((100, 5), "f"))
    np.savez(
        tmp_path / "beat_this_activations.npz",
        beat_logits=np.zeros(50),
        downbeat_logits=np.zeros(50),
        fps=50,
    )
    return StageInputs(
        audio=audio.load(path),
        audio_meta={},
        work_dir=tmp_path,
        events=[e for e in events if e["stem"] == "drums"],
        split_events=[e for e in events if e["stem"] == "vocals"],
        tempo_map=tempo_map(),
        sections=[dict(s, repeat_cluster=None) for s in sections()],
        analysis_dirs={"events.adtof_mix": tmp_path, "tempo.beat_this": tmp_path},
    )


def test_profiles_only_replace_selection():
    base = load_profile("split_wide_pool")
    learned = load_profile("learned_select")
    noosu = load_profile("learned_select_noosu")
    assert base.select.backend == "split_v1"
    assert learned.select.params != noosu.select.params
    for p in (learned, noosu):
        assert p.select.backend == "learned_select"
        assert replace(p, name=base.name, description=base.description, select=base.select) == base


def test_the_default_is_learned_select_with_its_weights_in_the_package():
    """Since 2026-12-23 (the human: "yes the pace is better too"; docs/DECISIONS.md)."""
    d, learned = load_profile(), load_profile("learned_select")
    assert replace(d, name=learned.name, description=learned.description) == learned
    trees, detector = make_backend("select", d.select.backend, d.select.params)._weights()
    assert trees.startswith(b"tree") and detector


@pytest.mark.parametrize(
    "over", [{"bpm": "128"}, {"oracle": ("tempo",)}, {"oracle": ("events",)}], ids=str
)
def test_a_replaced_tempo_or_drum_backend_selects_with_the_rules(over):
    p = with_overrides(load_profile(), **over)
    assert p.select == load_profile("split_wide_pool").select


def test_a_scaled_tempo_or_other_oracles_keep_the_model():
    for over in ({"tempo_scale": "2"}, {"oracle": ("stems", "structure")}):
        assert with_overrides(load_profile(), **over).select.backend == "learned_select"


def test_deterministic_nested_onsets_and_identical_parts(tmp_path, model, inputs):
    selector, root = model
    baseline = replay.select(inputs, "split_wide_pool")
    charts = selector.select(inputs, tmp_path / "one")
    again = replay.select(inputs, "learned_select", selector.params)
    assert jsonio.dumps(charts) == jsonio.dumps(again)
    assert len(charts) > 4
    assert jsonio.dumps(charts[4:]) == jsonio.dumps(baseline[4:])
    doc = split_doc(charts, inputs)
    doc["provenance"]["models"][selector.model_id] = selector.provenance(None)
    assert selector.provenance(None)["weights_sha256"] == root.name
    assert validate(doc, strict=True) == []
    tm = TempoMap(inputs.tempo_map["anchors"])
    grid = {e["id"]: tm.grid_sample(beat_to_fraction(e["beat"])) for e in doc["events"]}
    total = sum(c["stats"]["keys"]["positions"] for c in baseline[:4])
    before = set()
    for chart in charts[:4]:
        assert chart["selector"] == selector.model_id and chart["time_basis"] == "grid"
        assert chart["lanes"]["count"] == 4 and chart["stats"]["keys"]["rule"] == "pattern"
        starts = {grid[n["event"]] for n in chart["notes"]}
        assert before <= starts <= set(grid.values())
        assert len(starts) == min(
            len(set(grid.values())), round(total * 1.1 * learned_rank.SHARES[chart["tier"]])
        )
        assert np.all(np.diff(sorted(starts)) >= 0.035 * SR)
        before = starts
    assert charts[0]["stats"]["holds"] > 0


def test_gap_ties_and_probability_floor():
    samples = np.array([0, 34, 35, 70, 105])
    tree = np.tile([0.5, 0.5, 0.5, 0.49, 0.5], (len(learned_rank.TREE_RATES), 1))
    detector = np.full((len(learned_rank.DETECTOR_RATES), 5), 0.5)
    chosen = learned_rank.choose(samples, 1000, 10, 10, tree, detector)
    assert chosen["easy"] == {0}
    assert chosen["expert"] == {0, 35, 105}


def test_easy_and_normal_fill_their_budget_below_the_floor():
    samples = np.arange(0, 2000, 100)
    tree = np.full((len(learned_rank.TREE_RATES), len(samples)), 0.1)
    detector = np.full((len(learned_rank.DETECTOR_RATES), len(samples)), 0.1)
    chosen = learned_rank.choose(samples, 1000, 10, 40, tree, detector)
    assert len(chosen["easy"]) == round(40 * 1.1 * 0.09)
    assert len(chosen["normal"]) == round(40 * 1.1 * 0.185)
    assert chosen["hard"] == chosen["expert"] == chosen["normal"]


def test_empty_grid(model, inputs, tmp_path):
    selector, _ = model
    charts = selector.select(replace(inputs, events=[], split_events=[]), tmp_path)
    assert len(charts) == 4 and all(not c["notes"] for c in charts)


def test_missing_and_corrupt_weights_fail_even_on_cache_lookup(model, inputs, tmp_path):
    selector, root = model
    (root / "detect.npz").unlink()
    with pytest.raises(FileNotFoundError, match="missing weights.*detect.npz"):
        selector.select(inputs, tmp_path)
    (root / "detect.npz").write_bytes(b"broken")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        selector.cache_inputs(inputs)


def test_cache_tracks_stems_and_active_analysis_outputs(model, inputs, tmp_path):
    selector, _ = model
    before = selector.cache_inputs(inputs)
    inputs.stems["drums"] = inputs.audio.path
    np.save(tmp_path / "activations.npy", np.ones((100, 5)))
    np.savez(tmp_path / "beat_this_activations.npz", fps=60)
    after = selector.cache_inputs(inputs)
    for field in ("stems", "adtof", "beat_this"):
        assert before[field] != after[field]
    # A stale activation file left by a previous profile is not a valid override input.
    del inputs.analysis_dirs["tempo.beat_this"]
    with pytest.raises(FileNotFoundError, match="tempo.beat_this"):
        selector.cache_inputs(inputs)


def test_pickup_window_uses_the_fitted_feature_projection(inputs):
    # The fitted model used whole + numerator/denominator, not float(ticks)/48.
    # For a negative pickup the two give different ties at the window boundary.
    events = [dict(inputs.events[0], beat=b) for b in ([-1, 1, 3], [0, 1, 3])]
    inp = replace(inputs, events=events, split_events=[])
    grid = learned_features.event_grid(inp)
    features, _ = learned_features.tree_features(inp, grid)
    assert features.shape == (2, 193)
    assert features[0, 95] == 1  # slots_window1 excludes the second slot, as in training
