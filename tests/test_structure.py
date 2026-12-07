"""Track R: structure metrics (with corruption checks), tempo-map perturbations, the
bars_selfsim backend on a small synthetic song, the review image and the structure set."""

import copy
from fractions import Fraction as F
from types import SimpleNamespace

import numpy as np
import pytest

from m2m import structeval
from m2m import structure as st
from m2m.audio import write_flac16
from m2m.backends.structure_selfsim import BarsSelfSim, loop_runs, phrase_scale
from m2m.stages import StageInputs
from m2m.timebase import TempoMap, fraction_to_beat
from m2m.validate import validate

SR = 44100
BPM = 120
SPB = SR * 60 // BPM  # 22050 samples per beat, exact


def tempo_map(n_beats=64, bpb=4, s0=SR // 2):
    return {
        "kind": "piecewise_constant",
        "anchors": [
            {"beat": [0, 0, 1], "sample": s0},
            {"beat": [n_beats, 0, 1], "sample": s0 + n_beats * SPB},
        ],
        "time_signatures": [{"beat": [0, 0, 1], "numerator": bpb, "denominator": 4}],
    }


def section(i, a, b, label, cluster=None, intensity=0.5):
    return {
        "id": f"s{i}",
        "start_beat": fraction_to_beat(F(a)),
        "end_beat": fraction_to_beat(F(b)),
        "label": label,
        "repeat_cluster": cluster,
        "intensity": intensity,
    }


# intro 2 bars, A 4, B 4, A 4, B 4, outro 2 (beats 0..80)
TRUTH_SECTIONS = [
    section(0, 0, 8, "intro", None, 0.2),
    section(1, 8, 24, "verse", "A", 0.5),
    section(2, 24, 40, "chorus", "B", 0.9),
    section(3, 40, 56, "verse", "A", 0.5),
    section(4, 56, 72, "chorus", "B", 0.9),
    section(5, 72, 80, "outro", None, 0.1),
]


def truth_doc():
    return {"tempo_map": tempo_map(80), "sections": copy.deepcopy(TRUTH_SECTIONS)}


# ------------------------------------------------------------------------------------ #
# Metrics, and that each one reacts to its corruption
# ------------------------------------------------------------------------------------ #


def test_perfect_prediction_scores_one():
    m = structeval.structure_song(truth_doc(), truth_doc(), SR)
    for k in ("boundary_f_bar0", "boundary_f_bar1", "repeat_pair_f", "repeat_aligned_f"):
        assert m[k] == pytest.approx(1.0), k
    assert m["label_acc"] == 1.0 and m["peak_f"] == 1.0
    assert m["intensity_spearman"] == pytest.approx(1.0)
    assert m["n_sections_ratio"] == 1.0


def test_boundaries_one_bar_late_miss_bar0_but_hit_bar1():
    pred = truth_doc()
    for s in pred["sections"][1:]:
        s["start_beat"] = fraction_to_beat(F(s["start_beat"][0] + 4))
    for a, b in zip(pred["sections"][:-1], pred["sections"][1:], strict=True):
        a["end_beat"] = b["start_beat"]
    m = structeval.structure_song(truth_doc(), pred, SR)
    assert m["boundary_f_bar0"] == 0.0
    assert m["boundary_f_bar1"] == pytest.approx(1.0)
    assert m["repeat_aligned_f"] < 1.0  # offsets inside sections no longer line up


def test_merged_clusters_lower_pair_precision():
    pred = truth_doc()
    for s in pred["sections"][1:5]:
        s["repeat_cluster"] = "A"
    m = structeval.structure_song(truth_doc(), pred, SR)
    assert m["repeat_pair_r"] == pytest.approx(1.0)
    assert m["repeat_pair_p"] < 0.7


def test_no_clusters_zero_aligned_recall():
    pred = truth_doc()
    for s in pred["sections"]:
        s["repeat_cluster"] = None
    m = structeval.structure_song(truth_doc(), pred, SR)
    assert m["repeat_aligned_r"] == 0.0


def test_labels_and_intensity_react():
    pred = truth_doc()
    for s in pred["sections"]:
        s["label"] = "verse"
        s["intensity"] = 1.0 - s["intensity"]
    m = structeval.structure_song(truth_doc(), pred, SR)
    assert m["label_acc"] < 0.6
    assert m["peak_f"] == 0.0
    assert m["intensity_spearman"] < 0


def test_prediction_on_another_tempo_map_is_scored_in_samples():
    # The same sections on a double-tempo map (beats doubled) are the same audio spans.
    pred = truth_doc()
    pred["tempo_map"] = structeval.perturb_tempo_map(pred["tempo_map"], "double_tempo")
    for s in pred["sections"]:
        for k in ("start_beat", "end_beat"):
            s[k] = fraction_to_beat(2 * F(s[k][0]))
    m = structeval.structure_song(truth_doc(), pred, SR)
    assert m["boundary_f_bar0"] == pytest.approx(1.0)
    assert m["repeat_pair_f"] == pytest.approx(1.0)
    # Bar offsets are counted in the prediction's bars (twice as many), still consistent.
    assert m["repeat_aligned_f"] == pytest.approx(1.0)


@pytest.mark.parametrize("kind", structeval.PERTURBATIONS)
def test_perturbations_are_valid_maps(kind):
    tm = tempo_map(64)
    p = structeval.perturb_tempo_map(tm, kind)
    a, b = TempoMap(tm["anchors"]), TempoMap(p["anchors"])
    if kind == "shift_beat":
        assert b.grid_sample(F(0)) == a.grid_sample(F(1))
    elif kind == "wrong_meter":
        assert p["time_signatures"][0]["numerator"] == 3
    elif kind == "double_tempo":
        assert b.grid_sample(F(2)) == a.grid_sample(F(1))
    else:
        assert b.grid_sample(F(1)) == a.grid_sample(F(2))


# ------------------------------------------------------------------------------------ #
# Segmentation pieces
# ------------------------------------------------------------------------------------ #


def test_length_prior_prefers_phrases():
    p = st.DEFAULT_PRIOR
    assert st.length_prior(8, p) == st.length_prior(16, p) == 0.0
    assert st.length_prior(8, p) > st.length_prior(4, p) > st.length_prior(6, p)
    assert st.length_prior(6, p) > st.length_prior(5, p)


def test_segment_picks_strong_lines_only():
    nov = np.zeros(33)
    nov[[8, 16, 24]] = 2.0
    nov[[3, 12, 20]] = 0.4  # phrase-level noise below the boundary cost
    assert st.segment(nov, 1.0) == [0, 8, 16, 24, 32]


def test_short_bars_count_phrases_in_bar_pairs():
    # lines every 4 bars just above the cost: on 1.6 s bars these are loops inside a section
    nov = np.zeros(33)
    nov[4::4] = 1.2
    nov[16] = 3.0
    assert st.segment(nov, 1.0, min_bars=2) == [0, 4, 8, 12, 16, 20, 24, 28, 32]
    assert st.segment(nov, 1.0, min_bars=2, scale=2) == [0, 8, 16, 24, 32]
    nov[9] = 3.0  # a strong line on an odd bar (a phrase after a pickup bar) still cuts
    assert st.segment(nov, 1.0, min_bars=2, scale=2) == [0, 9, 16, 24, 32]
    p = BarsSelfSim.defaults
    assert phrase_scale(st.bar_grid(tempo_map(64), 64 * SPB + SR), SR, p) == 1  # 2.0 s bars
    fast = tempo_map(64)
    fast["anchors"][1]["sample"] = SR // 2 + 64 * (SR * 60 // 150)  # 150 BPM: 1.6 s bars
    assert phrase_scale(st.bar_grid(fast, 64 * SR // 2), SR, p) == 2
    assert phrase_scale(st.bar_grid(fast, 64 * SR // 2), SR, {**p, "phrase_scale": 1}) == 1


def test_loop_runs_tell_loops_from_short_sections():
    # 16 bars; with cuts every 4 bars: A A B B (a section cut into its loops) has 2 runs,
    # A B A B (real 4-bar sections, Tier A's song_34) has none
    def sims(pattern):
        lab = np.repeat(list(pattern), 4)
        S = np.where(lab[:, None] == lab[None, :], 0.95, 0.3)
        return {"sims": {"all": S}, "features": SimpleNamespace(silent=np.zeros(16, bool))}

    p = BarsSelfSim.defaults
    assert loop_runs(sims("AABB"), [0, 4, 8, 12, 16], p) == 2
    assert loop_runs(sims("ABAB"), [0, 4, 8, 12, 16], p) == 0


def test_split_repeats_splits_doubled_section():
    # Bars: A(0-8) B(8-16) A A (16-32) as one segment: split at 24.
    n = 32
    lab = ["A"] * 8 + ["B"] * 8 + ["A"] * 16
    pos = list(range(8)) * 4
    S = np.array(
        [
            [1.0 if lab[i] == lab[j] and pos[i] == pos[j] else 0.3 for j in range(n)]
            for i in range(n)
        ]
    )
    cuts = [0, 8, 16, 32]
    clusters = [0, 1, 0]
    assert st.split_repeats(S, cuts, clusters, 0.8) == [0, 8, 16, 24, 32]


def test_break_bar_detection():
    n = 12
    S = np.full((n, n), 0.9)
    S[5, :] = S[:, 5] = 0.3
    np.fill_diagonal(S, 1.0)
    brk = st.break_bars(S)
    assert brk[5] == 1.0 and brk[[4, 6]].max() == 0.0


# ------------------------------------------------------------------------------------ #
# The backend on a small synthetic A B A B song
# ------------------------------------------------------------------------------------ #


def _abab_audio(n_bars=16, tail_s=1.0):
    """Bars alternate every 4 bars between A (low tone, kicks on quarters, chord I) and
    B (bright tone, hats on 8ths, chord IV). Beat 0 at SR // 2."""
    rng = np.random.default_rng(0)
    s0 = SR // 2
    n = s0 + n_bars * 4 * SPB + int(tail_s * SR)
    x = np.zeros(n)
    t_click = np.arange(int(0.05 * SR)) / SR
    kick = np.sin(2 * np.pi * 60 * t_click) * np.exp(-t_click / 0.02)
    hat = rng.standard_normal(len(t_click)) * np.exp(-t_click / 0.005) * 0.3
    for bar in range(n_bars):
        kind = "A" if (bar // 4) % 2 == 0 else "B"
        start = s0 + bar * 4 * SPB
        t = np.arange(4 * SPB) / SR
        freqs = (220.0, 277.2, 329.6) if kind == "A" else (293.7, 370.0, 440.0)
        x[start : start + 4 * SPB] += sum(0.08 * np.sin(2 * np.pi * f * t) for f in freqs)
        if kind == "A":
            for k in range(4):
                p = start + k * SPB
                x[p : p + len(kick)] += 0.6 * kick
        else:
            for k in range(8):
                p = start + k * SPB // 2
                x[p : p + len(hat)] += hat
    return np.clip(x, -1, 1)


@pytest.fixture(scope="module")
def abab(tmp_path_factory):
    d = tmp_path_factory.mktemp("abab")
    x = _abab_audio()
    write_flac16(d / "audio.flac", np.stack([x, x], axis=1), SR)
    from m2m.audio import load

    audio = load(d / "audio.flac")
    inp = StageInputs(audio=audio, audio_meta={}, work_dir=d, tempo_map=tempo_map(64))
    return d, inp


def test_bars_selfsim_finds_abab(abab):
    d, inp = abab
    out = d / "out"
    out.mkdir(exist_ok=True)
    secs = BarsSelfSim().segment(inp, out)
    starts = [s["start_beat"][0] // 4 for s in secs]
    assert starts[:4] == [0, 4, 8, 12]
    clusters = [s["repeat_cluster"] for s in secs[:4]]
    assert clusters[0] == clusters[2] and clusters[1] == clusters[3] and clusters[0] != clusters[1]
    assert clusters[0] is not None
    assert all(s["label_source"] == "heuristic" for s in secs)
    assert (out / "structure_detail.json").exists()
    # Valid inside a chart document: bar-aligned, ordered, non-overlapping.
    doc = {
        "format": "m2m-chart/0.1",
        "audio": {
            "canonical_file": "audio.flac",
            "pcm_sha256": "0" * 64,
            "sample_rate": SR,
            "channels": 2,
            "num_samples": inp.audio.num_samples,
            "source": {"filename": "x", "sha256": "0" * 64, "codec": "flac", "decoder": "none"},
        },
        "sync_convention": {"reference": "attack_start", "bias_ms": 0},
        "tempo_map": inp.tempo_map,
        "sections": secs,
        "events": [],
        "charts": [],
        "provenance": {
            "pipeline": {"name": "m2m", "version": "0", "profile": "t", "config_sha256": "0" * 64},
            "models": {},
            "created_utc": "2026-12-07T00:00:00Z",
        },
    }
    assert validate(doc, strict=True) == []


def test_bars_selfsim_is_repeatable(abab):
    d, inp = abab
    a = BarsSelfSim().segment(inp, d)
    b = BarsSelfSim().segment(inp, d)
    assert a == b


def test_structreview_writes_png_svg_txt(abab, tmp_path):
    from m2m import structreview
    from m2m.jsonio import write_json

    d, inp = abab
    secs = BarsSelfSim().segment(inp, tmp_path)
    (tmp_path / "audio.flac").write_bytes((d / "audio.flac").read_bytes())
    write_json(
        tmp_path / "chart.json",
        {
            "audio": {
                "canonical_file": "audio.flac",
                "num_samples": inp.audio.num_samples,
                "source": {"filename": "abab"},
            },
            "tempo_map": inp.tempo_map,
            "sections": secs,
            "events": [],
            "provenance": {
                "pipeline": {"profile": "test"},
                "models": {"structure.bars_selfsim": {}},
            },
        },
    )
    out = structreview.render(tmp_path)
    assert out["png"].read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    assert "<svg" in out["svg"].read_text()
    txt = out["txt"].read_text()
    assert "label" in txt and "s0" in txt and "longest repeated runs" in txt


# ------------------------------------------------------------------------------------ #
# The synthetic structure set
# ------------------------------------------------------------------------------------ #


def test_structure_case_truth_validates(tmp_path):
    from m2m import synth_structure as ss

    case = ss.StructCase(
        "tiny",
        "140",
        "edm",
        (("intro", 2, 0), ("build", 2, 0), ("drop", 2, 0), ("build", 2, 0), ("drop", 2, 1)),
        seed=7,
        reverb=0.0,
    )
    info = ss.generate_case(case, tmp_path)
    assert info["n_bars"] == 10
    from m2m.jsonio import read_json

    truth = read_json(tmp_path / "tiny" / "truth.chart.json")
    assert [s["repeat_cluster"] for s in truth["sections"]] == [
        None,
        "build",
        "drop",
        "build",
        "drop",
    ]
    assert validate(truth, strict=True, snap_tolerance_ms=12.0) == []


# ------------------------------------------------------------------------------------ #
# Tier C references from the human's answers
# ------------------------------------------------------------------------------------ #


def test_tierc_reference_from_answers():
    from m2m.tierc_struct import build_truth

    tm = tempo_map(80)  # bar = 2 s, bar 0 at 0.5 s; 20 bars of audio
    ref = {
        "boundaries_s": [4.5, 12.5, 20.5, 28.5],
        "rejected_s": [36.5],
        "same_part": [[[4.5, 12.5], [20.5, 28.5]]],
        "high_points": [[4.5, 12.5]],
        "answered": "test",
        "tempo_map_source": "test",
    }
    truth = build_truth(ref, tm, int(40.5 * SR), SR)
    secs = truth["sections"]
    assert [s["start_beat"][0] for s in secs] == [0, 8, 24, 40, 56]
    assert secs[-1]["end_beat"][0] == 80
    assert [s["repeat_cluster"] for s in secs] == [None, "A", None, "A", None]
    # the high point's cluster carries the peak label to its repeat
    assert [s["label"] for s in secs] == ["section", "chorus", "section", "chorus", "section"]
    # the reference scores perfectly against itself on what it defines
    m = structeval.structure_song(truth, truth, SR)
    assert m["boundary_f_bar0"] == 1.0 and m["repeat_aligned_f"] == 1.0 and m["peak_f"] == 1.0
    with pytest.raises(ValueError, match="not on a bar line"):
        build_truth({**ref, "boundaries_s": [5.5]}, tm, int(40.5 * SR), SR)
    with pytest.raises(ValueError, match="also a confirmed"):
        build_truth({**ref, "rejected_s": [12.5]}, tm, int(40.5 * SR), SR)
