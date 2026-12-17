"""A result's licence class covers every component a run records (track A, proposal P4).

bench.profile_license_class walks the stage backends, the selector's inner ones, the lattice's
(refinement rule, 808 notes, ring-outs) and the stage 0 decoder, so a non-commercial lattice
backend or decoder cannot go unnoticed.
"""

from dataclasses import replace

import pytest

from m2m import bench, lattice, ring, stage0, sustain, synth
from m2m.jsonio import read_json
from m2m.pipeline import Pipeline, load_profile, with_overrides

ORACLES = ("stems", "tempo", "events", "structure")
SONG = synth.CaseSpec(
    "song_short", "song", ((0, "128"),), form=(("intro", 1), ("verse", 2)), seed=3
)
NON_COMMERCIAL = {"license": "CC-BY-NC-4.0", "license_class": "non_commercial"}


@pytest.fixture(scope="module")
def song(tmp_path_factory):
    root = tmp_path_factory.mktemp("tier_a")
    synth.generate(root, (SONG,), log=lambda m: None)
    return root / SONG.id


def oracle_profile(name: str = "default"):
    """Every analysis stage from ground truth: quick and permissive. The default's lattice
    still switches on the 808 notes and the ring-outs, and its selector runs heuristic_v1."""
    return with_overrides(load_profile(name), oracle=ORACLES)


@pytest.mark.parametrize("name", ["default", "permissive_only"])
def test_components_are_what_a_run_records(tmp_path, song, name):
    profile = oracle_profile(name)
    Pipeline(profile, tmp_path / "work", truth=song / "truth.chart.json", log=lambda m: None).run(
        song / "mix.flac", tmp_path / "out"
    )
    models = read_json(tmp_path / "out" / "chart.json")["provenance"]["models"]
    # merged duplicate events (`a+b`) carry their parts' licences
    recorded = {k: (m["version"], m["license"]) for k, m in models.items() if "+" not in k}
    _, components, _ = bench.profile_license_class(profile)
    assert {c["name"]: (c["version"], c["license"]) for c in components} == recorded
    assert {"audio.ffmpeg", lattice.refine_model_id(profile.lattice)} <= set(recorded)
    if name == "default":
        assert {sustain.BASS_MODEL_ID, ring.MODEL_ID, "select.heuristic_v1"} <= set(recorded)


@pytest.mark.parametrize("part", ["refine", "bass808", "ring"])
def test_a_non_commercial_lattice_backend_changes_the_class(monkeypatch, part):
    profile = oracle_profile()
    assert bench.profile_license_class(profile)[0] == "permissive"
    cfg, off = profile.lattice, None
    if part == "refine":  # always runs
        mid, rule = lattice.refine_model_id(cfg), cfg["refine_rule"]
        info = replace(lattice.refine_info(cfg), **NON_COMMERCIAL)
        monkeypatch.setitem(lattice.REFINE_RULES, rule, (mid, info))
    elif part == "bass808":
        mid = sustain.BASS_MODEL_ID
        monkeypatch.setattr(sustain, "BASS_INFO", replace(sustain.BASS_INFO, **NON_COMMERCIAL))
        off = {**cfg, "sustain": {**cfg["sustain"], "bass_events": False}}
    else:
        mid = ring.MODEL_ID
        monkeypatch.setattr(ring, "INFO", replace(ring.INFO, **NON_COMMERCIAL))
        off = {**cfg, "ring": None}

    license_class, components, _ = bench.profile_license_class(profile)
    assert license_class == "non_commercial"
    assert next(c for c in components if c["name"] == mid)["license"] == "CC-BY-NC-4.0"
    if off is not None:  # switched off, a run does not record it, and it does not count
        license_class, components, _ = bench.profile_license_class(replace(profile, lattice=off))
        assert license_class == "permissive"
        assert mid not in {c["name"] for c in components}


def test_the_decoder_counts(monkeypatch):
    profile = oracle_profile()
    license_class, components, _ = bench.profile_license_class(profile)
    ffmpeg = next(c for c in components if c["name"] == "audio.ffmpeg")
    assert ffmpeg["license"] == stage0.ffmpeg_license() in bench.FFMPEG_PERMISSIVE
    assert ffmpeg["version"] == stage0.ffmpeg_version().removeprefix("ffmpeg ")
    assert license_class == "permissive"
    # a licence outside the four stage0 reports is not taken on trust
    monkeypatch.setattr(stage0, "ffmpeg_license", lambda binary=None: "unredistributable")
    assert bench.profile_license_class(profile)[0] == "unverified"
