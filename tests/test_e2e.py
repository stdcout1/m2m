"""The Phase 0 exit test (handoff, "Phase 0"), on a short Tier A dataset:

- `m2m run` on a Tier A MP3 writes a chart that validates;
- `m2m bench` writes a result file that validates;
- a second run is byte-identical (with the timestamp pinned);
plus stage 0 alignment, overrides, oracles, leaderboard and audition.
"""

import json
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import pytest
import yaml

from m2m import audio as audio_io
from m2m import leaderboard, stage0, synth
from m2m.audition import render as audition
from m2m.bench import run_bench
from m2m.jsonio import read_json, sha256_file
from m2m.pipeline import Pipeline, load_profile, with_overrides
from m2m.stages import make_backend
from m2m.timebase import TempoMap
from m2m.validate import result_errors, validate

# The tests run the Phase 0 profile: fast, no model weights, permissive. `default` is the
# Phase 2 winner (BS-RoFormer separation, minutes per song on CPU); see test_default_profile.
FAST = "dsp_only"

SHORT = (
    synth.CaseSpec("click_120", "click", ((0, "120"),), click_beats=16, seed=1),
    synth.CaseSpec(
        "song_short",
        "song",
        ((0, "128"),),
        form=(("intro", 1), ("verse", 2), ("chorus", 2)),
        seed=3,
        reverb=0.1,
        compress=True,
    ),
)


@pytest.fixture(scope="module")
def dataset(tmp_path_factory):
    root = tmp_path_factory.mktemp("tier_a")
    synth.generate(root, SHORT, log=lambda m: None)
    return root


def m2m_cli(*args, env=None):
    return subprocess.run(
        [sys.executable, "-m", "m2m.cli", *args], capture_output=True, text=True, env=env
    )


def test_synth_is_deterministic(tmp_path, dataset):
    synth.generate(tmp_path, SHORT[:1], log=lambda m: None)
    for name in ("mix.flac", "mix.128.mp3", "truth.chart.json", "stems/drums.flac"):
        assert sha256_file(tmp_path / "click_120" / name) == sha256_file(
            dataset / "click_120" / name
        )


def test_stage0_decodes_mp3_in_alignment_and_caches(tmp_path, dataset):
    case = dataset / "song_short"
    meta = stage0.run(case / "mix.320.mp3", tmp_path / "a")
    original, _ = audio_io.read_pcm16(case / "mix.flac")
    decoded, sr = audio_io.read_pcm16(tmp_path / "a" / "audio.flac")
    assert sr == 44100 and decoded.shape == original.shape
    assert synth.decode_alignment(original, decoded)["lag_samples"] == 0
    assert meta["audio"]["pcm_sha256"] == audio_io.pcm_sha256(decoded)
    assert meta["audio"]["source"]["decoder"].startswith("ffmpeg ")
    again = stage0.run(case / "mix.320.mp3", tmp_path / "b")
    assert sha256_file(tmp_path / "a" / "audio.flac") == sha256_file(tmp_path / "b" / "audio.flac")
    assert again["audio"] == meta["audio"]


def test_run_validates_and_repeats_byte_for_byte(tmp_path, dataset, monkeypatch):
    monkeypatch.setenv("M2M_CREATED_UTC", "2026-12-06T00:00:00Z")
    song = dataset / "song_short" / "mix.128.mp3"
    outs = []
    for i in range(2):
        out = tmp_path / f"out{i}"
        res = Pipeline(load_profile(FAST), tmp_path / f"work{i}").run(song, out)
        assert res.valid, res.errors
        outs.append(out)
    for name in ("chart.json", "validation.json", "audio.flac"):
        assert (outs[0] / name).read_bytes() == (outs[1] / name).read_bytes(), name
    chart = read_json(outs[0] / "chart.json")
    assert validate(chart, strict=True, snap_tolerance_ms=12) == []
    spec_check = subprocess.run(
        [
            sys.executable,
            "spec/validate_chart.py",
            "--strict",
            "--snap-tolerance-ms",
            "12",
            str(outs[0] / "chart.json"),
        ],
        capture_output=True,
        text=True,
    )
    assert spec_check.returncode == 0, spec_check.stderr
    assert chart["audio"]["canonical_file"] == "audio.flac"
    assert set(chart["provenance"]["models"]) >= {
        "audio.ffmpeg",
        "tempo.comb",
        "events.flux",
        "lattice.refine",
        "select.density",
    }
    # Easier tiers are strict subsets of harder ones.
    tiers = sorted(chart["charts"], key=lambda c: c["level"])
    for easy, hard in zip(tiers, tiers[1:], strict=False):
        assert {n["event"] for n in easy["notes"]} <= {n["event"] for n in hard["notes"]}


def test_cli_run_with_tempo_override(tmp_path, dataset):
    truth = read_json(dataset / "song_short" / "truth.chart.json")
    s0 = truth["tempo_map"]["anchors"][0]["sample"]
    r = m2m_cli(
        "run",
        str(dataset / "song_short" / "mix.flac"),
        "--out",
        str(tmp_path / "o"),
        "--work",
        str(tmp_path / "w"),
        "--profile",
        FAST,
        "--bpm",
        "128",
        "--offset-ms",
        str(s0 * 1000 / 44100),
        "-q",
    )
    assert r.returncode == 0, r.stderr
    chart = read_json(tmp_path / "o" / "chart.json")
    assert chart["provenance"]["models"]["tempo.override"]["role"].startswith("tempo map")
    P, T = TempoMap(chart["tempo_map"]["anchors"]), TempoMap(truth["tempo_map"]["anchors"])
    assert P.samples[0] == T.samples[0]
    assert abs(float(P.segment_bpm(0, 44100)) - 128) < 1e-4
    assert "tempo: 128 BPM, user tempo" in r.stdout


def test_cli_double_tempo_reuses_the_detected_map(tmp_path, dataset):
    def run(*extra):
        r = m2m_cli(
            "run",
            str(dataset / "song_short" / "mix.flac"),
            "--out",
            str(tmp_path / ("o" + "".join(extra))),
            "--work",
            str(tmp_path / "w"),
            "--profile",
            FAST,
            "-q",
            *extra,
        )
        assert r.returncode == 0, r.stderr
        return r, read_json(tmp_path / ("o" + "".join(extra)) / "chart.json")

    r1, c1 = run()
    assert "BPM detected" in r1.stdout
    r2, c2 = run("--double-tempo")
    a1, a2 = c1["tempo_map"]["anchors"], c2["tempo_map"]["anchors"]
    assert [a["sample"] for a in a2] == [a["sample"] for a in a1]  # no time moved
    T1, T2 = TempoMap(a1), TempoMap(a2)
    assert T2.segment_bpm(0, 44100) == 2 * T1.segment_bpm(0, 44100)
    assert all(T2.grid_sample(Fraction(2 * b)) == T1.grid_sample(Fraction(b)) for b in range(8))
    assert "twice the detected" in r2.stdout and "(--double-tempo)" in r2.stdout
    (run_path,) = (tmp_path / "w").glob("*/run.json")
    run_json = read_json(run_path)
    assert "tempo" not in run_json["stage_seconds"]  # the detected map was reused
    r3, c3 = run("--half-tempo")
    assert TempoMap(c3["tempo_map"]["anchors"]).segment_bpm(0, 44100) * 2 == T1.segment_bpm(
        0, 44100
    )
    bad = m2m_cli("run", "x.mp3", "--out", str(tmp_path / "z"), "--double-tempo", "--half-tempo")
    assert bad.returncode != 0


def test_oracle_profile_reproduces_truth(tmp_path, dataset):
    case = dataset / "song_short"
    profile = with_overrides(load_profile(FAST), oracle=("tempo", "events", "structure", "stems"))
    res = Pipeline(profile, tmp_path / "w", truth=case / "truth.chart.json").run(case / "mix.flac")
    truth = read_json(case / "truth.chart.json")
    assert res.valid, res.errors
    assert res.chart["tempo_map"] == truth["tempo_map"]
    assert sorted(e["sample"] for e in res.chart["events"]) == sorted(
        e["sample"] for e in truth["events"]
    )
    assert [s["start_beat"] for s in res.chart["sections"]] == [
        s["start_beat"] for s in truth["sections"]
    ]


def _whole_and_parts(tmp_path) -> tuple[Path, Path]:
    """Two profiles (track SPLIT): `whole`, the fast DSP profile with the default's selector
    settings, and `parts`, the same with a split_only event backend and split_v1. The
    split-only backend is a second, more sensitive flux: in one lattice layer its onsets would
    merge with the first's or shift their ids, and every tier would change (checked when the
    tests were written; m2m.lattice, step 4)."""
    from m2m.backends.select_split import DEFAULT_HOLDS

    whole = tmp_path / "whole.yaml"
    whole.write_text(
        yaml.safe_dump(
            {
                "name": "whole",
                "extends": FAST,
                "select": {"backend": "heuristic_v1", "params": DEFAULT_HOLDS},
            }
        )
    )
    parts = tmp_path / "parts.yaml"
    parts.write_text(
        yaml.safe_dump(
            {
                "name": "parts",
                "extends": str(whole),
                "events": [
                    {"backend": "flux"},
                    {
                        "backend": "flux",
                        "name": "flux_parts",
                        "split_only": True,
                        "params": {"rel_threshold": 0.005, "min_distance_ms": 10.0},
                    },
                ],
                "select": "split_v1",
            }
        )
    )
    return whole, parts


def test_split_only_events_leave_the_whole_song_charts_alone(tmp_path, dataset):
    """Track SPLIT: a profile with a split_only event backend writes, beside its parts' charts,
    the whole-song charts and sections the profile without it writes, byte for byte."""
    whole, parts = _whole_and_parts(tmp_path)
    song = dataset / "song_short" / "mix.128.mp3"
    a_res = Pipeline(load_profile(str(whole)), tmp_path / "wa").run(song)
    a = a_res.chart
    b_res = Pipeline(load_profile(str(parts)), tmp_path / "wb").run(song)
    assert b_res.valid, b_res.errors
    b = b_res.chart
    assert a_res.split_event_ids == frozenset()
    assert b_res.split_event_ids == {
        e["id"] for e in b["events"] if e["source"] == "events.flux_parts"
    }
    assert [c for c in b["charts"] if "instrument" not in c] == a["charts"]
    assert b["sections"] == a["sections"]
    assert [e for e in b["events"] if e["source"] == "events.flux"] == a["events"]
    assert any(e["source"] == "events.flux_parts" for e in b["events"])
    models = b["provenance"]["models"]
    assert models["select.heuristic_v1"] == a["provenance"]["models"]["select.heuristic_v1"]
    assert "select.split_v1" in models and "events.flux_parts" in models


def test_bench_scores_a_split_profile_on_its_whole_song_events(tmp_path, dataset):
    """bench/BENCHMARK.md, decision rule 1: split charts take the event gate per instrument,
    so a result file's event metrics and gate are the whole-song charts'. The split-only
    events are in the file (the split charts use them) and stay out of both."""
    whole, parts = _whole_and_parts(tmp_path)
    runs = {}
    for name, profile in (("whole", whole), ("parts", parts)):
        path, result = run_bench(
            str(profile),
            dataset=dataset,
            variants=("mp3_128",),
            out_root=tmp_path / f"results_{name}",
            log=lambda m: None,
        )
        assert result_errors(json.loads(path.read_text())) == []
        items = json.loads(path.with_name(path.stem + ".items.json").read_text())["items"]
        runs[name] = result, items
    (a, a_items), (b, b_items) = runs["whole"], runs["parts"]
    event_keys = [
        k
        for k in a["metrics"]
        if k.startswith(("precision_", "recall_", "f1_", "timing_", "raw_", "gate_"))
    ]
    assert "gate_timing_p99_ms" in event_keys and "f1_10ms" in event_keys
    assert {k: b["metrics"][k] for k in event_keys} == {k: a["metrics"][k] for k in event_keys}
    assert b.get("gates_passed") == a.get("gates_passed")
    assert [i["n_events"] for i in b_items] == [i["n_events"] for i in a_items]
    assert all(i["n_split_only_events"] > 0 for i in b_items)


def test_bench_writes_a_valid_result_and_leaderboard(tmp_path, dataset):
    path, result = run_bench(
        FAST,
        dataset=dataset,
        variants=("mp3_128",),
        out_root=tmp_path / "results",
        log=lambda m: None,
    )
    assert result_errors(json.loads(path.read_text())) == []
    assert path.parent == tmp_path / "results" / "P" / FAST
    m = result["metrics"]
    for tol in (5, 10, 20, 50):
        assert f"f1_{tol}ms" in m and f"raw_f1_{tol}ms" in m
    assert result["dataset"]["n_items"] == 2 and result["license_class"] == "permissive"
    assert "gates_passed" in result
    oracle_path, oracle = run_bench(
        FAST,
        dataset=dataset,
        variants=("flac",),
        oracle=("tempo",),
        track="E",
        out_root=tmp_path / "results",
        log=lambda m: None,
    )
    assert oracle["metrics"]["offset_err_ms"] == 0 and oracle["metrics"]["grid_err_ms_p95"] == 0
    text = leaderboard.generate(tmp_path / "results", tmp_path / "LEADERBOARD.md")
    assert "Track P" in text and "Track E" in text and f"{FAST}+oracle_tempo" in text


def test_bench_reuse_work_shares_stages_and_keeps_cost(tmp_path, dataset):
    work = tmp_path / "work"
    kw = dict(dataset=dataset, variants=("flac",), out_root=tmp_path / "r", log=lambda m: None)
    _, first = run_bench(FAST, keep_work=work, **kw)
    _, again = run_bench(FAST, keep_work=work, reuse_work=True, **kw)
    assert again["metrics"] == first["metrics"]
    assert "stages reused" in again["notes"] and "lower bound" not in again["notes"]
    # the reused stages' recorded time is added back, so cost is not near zero
    assert again["cost"]["wall_s_per_audio_min"] > 0.5 * first["cost"]["wall_s_per_audio_min"]
    with pytest.raises(ValueError):
        run_bench(FAST, reuse_work=True, **kw)


def test_unreadable_stage_manifest_is_a_cache_miss(tmp_path, dataset):
    song = dataset / "song_short" / "mix.flac"
    pipe = Pipeline(load_profile(FAST), tmp_path / "w")
    first = pipe.run(song)
    manifests = sorted((tmp_path / "w").rglob("stage.json"))
    assert manifests
    manifests[0].write_bytes(b"\0" * 64)  # what a power cut leaves
    again = Pipeline(load_profile(FAST), tmp_path / "w").run(song)
    assert json.loads(manifests[0].read_text())["key"]
    assert again.chart["events"] == first.chart["events"]


def test_audition_renders_click_overlay(tmp_path, dataset):
    out = tmp_path / "out"
    Pipeline(load_profile(FAST), tmp_path / "w").run(dataset / "click_120" / "mix.320.mp3", out)
    rendered = audition(out / "chart.json", "easy")
    pcm, sr = audio_io.read_pcm16(rendered)
    canonical, _ = audio_io.read_pcm16(out / "audio.flac")
    assert rendered.name == "audition_easy.flac" and pcm.shape == canonical.shape and sr == 44100
    assert not (pcm == canonical).all()


def test_default_profile_is_the_phase2_decision():
    from m2m import cli

    # docs/DECISIONS.md: since 2026-12-10 the default writes split charts (`split`), beside
    # whole-song charts that are cli.WHOLE_SONG_PROFILE's (holds_kick808_absorb from split_v1
    # 0.7.0, holds_kick808_absorb_osu since the osu! winner's tier targets on 2026-12-12;
    # holds_kick808_replace_easy1p5, the whole-song default of before, stays selectable).
    default, whole = load_profile("default"), load_profile(cli.WHOLE_SONG_PROFILE)
    split = load_profile("split")
    for k in ("stems", "tempo", "events", "structure", "select", "lattice", "sync_convention"):
        assert getattr(default, k) == getattr(split, k), k
    assert default.select.backend == "split_v1"
    inner = make_backend("select", "split_v1", default.select.params).params["heuristic"]
    assert inner == whole.select.params
    assert [e for e in default.events if not e.split_only] == list(whole.events)
    lat = dict(default.lattice)
    assert lat["sustain"]["bass_events"] is True  # split-only notes: the second layer
    lat["sustain"] = {**lat["sustain"], "bass_events": False}
    # crash ring-outs (track E, 2026-12-11): the whole-song charts hold kicks only, so the
    # lengths reach the drum charts alone
    assert lat.pop("ring")["crash"] and whole.lattice["ring"] is None
    lat["ring"] = None
    assert lat == whole.lattice
    # Phase 2 integration: the whole-song charts are modular_drums, with track S's band guard
    # (version 2 task 1) and level gate (task 2): modular_drums_guard_gate
    r = whole.resolved()
    assert r["lattice"]["timing_band_floor_db"] == -20
    assert r["lattice"]["timing_level_gate_db"] == 15
    # version 2 long notes: 808 lengths on kicks (track E), held from 1.5 beats in easy (track C)
    assert r["lattice"]["sustain"]["classes"] == ["kick"]
    assert r["lattice"]["sustain"]["stem"] == "bass"
    sel = r["select"]["params"]
    assert sel["hold_mode"] == "replace" and sel["hold_drum_classes"] == ["kick"]
    assert sel["hold_min_beats"]["easy"] == 1.5
    assert r["stems"]["backend"] == "bs_roformer_sw"
    assert r["tempo"]["backend"] == "beat_this"
    assert [e["backend"] for e in r["events"]] == ["adtof_mix"]
    assert r["lattice"]["timing_source"] == "stem_band"
    assert r["structure"]["backend"] == "bars_selfsim" and r["select"]["backend"] == "heuristic_v1"


def test_run_names_missing_environments_before_it_starts(tmp_path, monkeypatch, dataset):
    """A fresh checkout without shared/envs/basic_pitch: `m2m run` with the default stops
    before decoding, names the environment and says how to set it up (handoff.md, "Backend
    environments", which must carry the same commands)."""
    from m2m import cli

    for var in ("M2M_BEAT_THIS_PYTHON", "M2M_AUDIO_SEPARATOR_PYTHON"):
        monkeypatch.delenv(var, raising=False)
    shared = tmp_path / "shared"
    for env in ("adtof", "audio-separator", "beat_this"):
        (shared / "envs" / env / "bin").mkdir(parents=True)
        (shared / "envs" / env / "bin" / "python").touch()
    monkeypatch.setenv("M2M_SHARED", str(shared))
    missing = cli.missing_environments(load_profile("default"))
    # Since 2026-12-11 the vocals' backend (track V) needs Basic Pitch too.
    assert missing == [
        ("shared/envs/basic_pitch", "events.bp_attack", True),
        ("shared/envs/basic_pitch", "events.vocal_bp_periodic", True),
    ]
    assert cli.missing_environments(load_profile(cli.WHOLE_SONG_PROFILE)) == []
    text = cli.environment_help("default", missing)
    assert "shared/envs/basic_pitch/bin/python" in text and cli.WHOLE_SONG_PROFILE in text
    handoff = " ".join((Path(__file__).parents[1] / "handoff.md").read_text().split())
    handoff = handoff.replace(" \\ ", " ")  # shell line continuations
    for line in text.splitlines():
        if line.startswith("  uv "):
            assert line.strip() in handoff, line
    song, work = dataset / "click_120" / "mix.320.mp3", tmp_path / "w"
    argv = ["run", str(song), "--out", str(tmp_path / "o"), "--work", str(work)]
    assert cli.main(argv) == 2 and not work.exists()
