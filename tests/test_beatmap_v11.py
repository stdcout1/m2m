"""m2m-beatmap 1.1 (track G, version 2): derived-from links, drum-piece charts, release
windows, band slots, pitch lines (m2m.vocal_pitch) and their audition.

The `derived` golden fixture (m2m.beatmap.conformance.derived_chart) carries the canonical
shape proposed in docs/tracks/G/derivation-contract.diff; until the coordinator applies it, a
chart with `piece` or `from` does not validate, so these exports pass allow_invalid."""

from __future__ import annotations

import copy
import math
import shutil
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from m2m import audio as audio_io
from m2m import vocal_pitch as vp
from m2m.beatmap import schema
from m2m.beatmap.conformance import FIXTURES, synthetic_contour
from m2m.beatmap.export import (
    END_ACCURACY,
    ExportError,
    ExportOptions,
    _end_kind,
    _release_windows,
    _Song,
    export_package,
    ms,
)
from m2m.beatmap.loader import BeatmapError, load_package
from m2m.jsonio import read_json, write_json

DERIVED = FIXTURES / "derived"


def _export(chart: dict, root: Path, **kw):
    root.mkdir(parents=True, exist_ok=True)
    write_json(root / "chart.json", chart)
    opts = ExportOptions(audio="none", allow_invalid=True, **kw)
    return export_package(root / "chart.json", root / "pkg", opts)


# -- derived-from links ---------------------------------------------------------------- #


def test_links_resolve_one_way_and_the_manifest_names_their_sources():
    pkg = load_package(DERIVED / "package")
    assert pkg.check_links() > 0
    for e in pkg.maps:
        bm = pkg.load_map(e["id"])
        sources = {n.detail["from"]["map"] for n in bm.notes if "from" in n.detail}
        assert sorted(sources) == e["derived_from"], e["id"]
        if e["part"] == "drums" and e["piece"] is None:  # a kit note names its piece note
            assert bm.notes and all("from" in n.detail for n in bm.notes)
            for n in bm.notes:
                assert n.detail["from"] == {
                    "map": f"drums.{n.detail['piece']}.{e['tier']}",
                    "event": n.detail["event"],
                }
        if e["piece"] is not None or e["part"] in ("bass", "vocals"):
            assert e["derived_from"] == []  # sources name nothing: links are one way
        if e["part"] == "full":
            assert e["derived_from"] and all(not m.startswith("full.") for m in e["derived_from"])


def test_canonical_piece_charts_are_exported_not_filtered():
    pkg = load_package(DERIVED / "package")
    pieces = [e for e in pkg.maps if e["piece"]]
    assert {e["piece"] for e in pieces} == {"kick", "snare", "hihat"}
    for e in pieces:
        source = pkg.load_map(e["id"]).doc["source"]
        assert source["chart"] == e["id"] and "filter" not in source
    # They still partition the kit map of their tier (by construction of the fixture).
    for kit in (e for e in pkg.maps if e["part"] == "drums" and not e["piece"]):
        km = pkg.load_map(kit["id"])
        seen = sorted(
            (n.detail["event"], n.time_ms)
            for e in pieces
            if e["tier"] == kit["tier"]
            for n in pkg.load_map(e["id"]).notes
        )
        assert seen == sorted((n.detail["event"], n.time_ms) for n in km.notes)


def _chart() -> dict:
    return copy.deepcopy(read_json(DERIVED / "chart.json"))


def _charts(c: dict) -> dict:
    return {x["id"]: x for x in c["charts"]}


def test_exporter_refuses_links_it_cannot_resolve(tmp_path):
    c = _chart()
    _charts(c)["drums.hard"]["notes"][0]["from"]["chart"] = "drums.cowbell.hard"
    with pytest.raises(ExportError, match="not in the file"):
        _export(c, tmp_path / "a")

    c = _chart()
    _charts(c)["drums.hard"]["notes"][0]["from"]["event"] = "e99999"
    with pytest.raises(ExportError, match="0 notes of it"):
        _export(c, tmp_path / "b")

    c = _chart()  # a kit note naming another sound of its piece chart: a moved time
    kit = _charts(c)["drums.hard"]
    first = kit["notes"][0]
    piece = _charts(c)[first["from"]["chart"]]
    other = next(n["event"] for n in piece["notes"] if n["event"] != first["event"])
    first["from"]["event"] = other
    with pytest.raises(ExportError, match="never moves"):
        _export(c, tmp_path / "c")

    c = _chart()  # a piece note naming its kit note back: a cycle
    kit = _charts(c)["drums.hard"]
    first = kit["notes"][0]
    piece_note = next(
        n for n in _charts(c)[first["from"]["chart"]]["notes"] if n["event"] == first["event"]
    )
    piece_note["from"] = {"chart": "drums.hard", "event": first["event"]}
    with pytest.raises(ExportError, match="cycle"):
        _export(c, tmp_path / "d")


def test_a_derived_hold_longer_than_its_source_is_reported(tmp_path):
    c = _chart()
    full = _charts(c)["hard"]
    n = next(n for n in full["notes"] if "from" in n)
    src = next(m for m in _charts(c)[n["from"]["chart"]]["notes"] if m["event"] == n["event"])
    assert src["type"] == "tap"
    ev = next(e for e in c["events"] if e["id"] == n["event"])
    n["type"], n["end_beat"] = "hold", [ev["beat"][0] + 1, ev["beat"][1], ev["beat"][2]]
    res = _export(c, tmp_path)
    checks = {x["check"]: x for x in res.maps["full.hard"]["checks"]}
    assert checks["link_end"]["count"] == 1
    entry = next(e for e in res.manifest["maps"] if e["id"] == "full.hard")
    assert entry["checks"]["link_end"] == 1


# -- release windows ------------------------------------------------------------------- #


def test_every_hold_carries_its_suggested_release_window():
    """The larger of 100 ms and a quarter beat, plus the margin of the hold's kind of end
    (track E's measured accuracy); early within the hold, late up to the next note on the
    lane. Each part's release block counts its holds per kind."""
    from collections import Counter

    for name in ("derived", "split_v1"):
        pkg = load_package(FIXTURES / name / "package")
        beat_ms = Fraction(60_000, 138)  # song_34: 138 BPM throughout
        base = max(Fraction(100), beat_ms / 4)  # the larger of 100 ms and a quarter beat
        assert math.ceil(base) == 109
        kinds: dict[str, Counter] = {}
        for e in pkg.maps:
            notes = pkg.load_map(e["id"]).notes
            for n in notes:
                if not n.is_hold:
                    assert "release_window_ms" not in n.detail
                    assert "end_kind" not in n.detail
                    continue
                kind = n.detail.get("end_kind")
                kinds.setdefault(e["part"], Counter())[kind] += 1
                margin = (END_ACCURACY.get(kind) or {}).get("margin_ms") or 0
                w = math.ceil(base + Fraction(str(margin)))
                nxt = min(
                    (m.time_ms for m in notes if m.lane == n.lane and m.time_ms > n.time_ms),
                    default=None,
                )
                late = w if nxt is None else max(0, min(w, nxt - n.end_time_ms))
                assert n.detail["release_window_ms"] == [min(w, n.end_time_ms - n.time_ms), late]
        for p in pkg.manifest["parts"]:
            r, got = p["release"], kinds.get(p["id"], Counter())
            assert (r["base_ms"], r["beat_fraction"]) == (100, [1, 4])
            assert r["holds"] == sum(got.values())
            assert {a["kind"]: a["holds"] for a in r["end_accuracy"]} == {
                k: v for k, v in got.items() if k in END_ACCURACY
            }
            assert r["holds_ended_by_selector"] == got.get("selector", 0)
            assert r["holds_unmeasured"] == got.get(None, 0)
            for a in r["end_accuracy"]:
                assert a["margin_ms"] == END_ACCURACY[a["kind"]]["margin_ms"]
                assert a["measured"] and r["end_accuracy_source"].startswith("docs/tracks/E.md")
    # split_v1 has kick, 808 and Basic Pitch bass holds: each kind's margin shows.
    assert {a["kind"] for p in pkg.manifest["parts"] for a in p["release"]["end_accuracy"]} >= {
        "kick",
        "808",
        "bass_note",
    }


def test_end_kind_follows_the_length_s_source():
    ev = {"end_beat": [2, 0, 1], "stem": "drums", "class": "kick", "source": "events.adtof_mix"}
    note = {"end_beat": [2, 0, 1]}
    assert _end_kind(ev, note) == "kick"
    assert _end_kind({**ev, "class": "cymbal"}, note) == "cymbal"
    assert _end_kind({**ev, "class": "hihat"}, note) is None  # no measurement yet
    bass = {**ev, "stem": "bass", "class": "note"}
    assert _end_kind({**bass, "source": "lattice.bass808"}, note) == "808"
    assert _end_kind({**bass, "source": "events.bp_attack+lattice.bass808"}, note) == "808"
    assert _end_kind({**bass, "source": "events.bp_attack"}, note) == "bass_note"
    assert _end_kind({**bass, "stem": "vocals", "source": "events.bp_attack"}, note) is None
    assert _end_kind(ev, {"end_beat": [1, 1, 2]}) == "selector"  # stopped at the next note
    assert END_ACCURACY["bass_note"]["margin_ms"] is None  # 73-76 % within 100 ms: no margin
    assert END_ACCURACY["kick"]["margin_ms"] == 4.7


def test_a_hold_cut_at_the_next_note_releases_on_that_press():
    song = _Song(read_json(DERIVED / "chart.json"))
    ev = next(e for e in song.events.values() if e.get("end_beat") is None)
    hold = {
        "time_ms": 1000,
        "end_time_ms": 1400,
        "lane": 0,
        "type": "hold",
        "end_beat": [4, 0, 1],
        "event": ev["id"],
    }
    m = {"part": "full", "notes": [hold, {"time_ms": 1400, "lane": 0, "type": "tap"}]}
    assert _release_windows(m, song) == {"selector": 1}
    assert hold["release_window_ms"] == [109, 0]
    assert hold["end_kind"] == "selector"


# -- split_v1's derived charts (track C, version 3) ---------------------------------------- #


def test_split_v1_derived_notes_link_to_their_sources():
    """A chart in split_v1's shape validates today and carries no link; the exporter links
    every whole-song note to the same-tier instrument note of its event and every kit note
    to its piece note, at the same time."""
    from m2m.validate import validate

    chart = read_json(FIXTURES / "split_v1" / "chart.json")
    assert validate(chart, strict=True) == []
    assert not any("from" in n for c in chart["charts"] for n in c["notes"])
    pkg = load_package(FIXTURES / "split_v1" / "package")
    maps = {mid: pkg.load_map(mid) for mid in pkg.map_ids()}
    linked = 0
    for mid, bm in maps.items():
        e = pkg.entry(mid)
        derived = e["part"] == "full" or (e["part"] == "drums" and not e.get("piece"))
        for n in bm.notes:
            link = n.detail.get("from")
            assert (link is not None) == derived, (mid, n.time_ms)
            if link is None:
                continue
            linked += 1
            src = pkg.entry(link["map"])
            assert src["tier"] == e["tier"]
            if e["part"] == "full":
                assert src["part"] == n.detail["part"] and not src.get("piece")
            else:
                assert src["piece"] == n.detail["piece"]
                assert maps[link["map"]].doc["source"]["piece_chart"] == link["map"]
    assert linked == pkg.check_links() > 0


def test_split_v1_piece_maps_are_exported_however_few_their_notes(tmp_path):
    """The kit is made from its piece charts, so every one is exported (the links need them),
    with a warning where the min_piece_notes rule of filtered piece maps would drop it."""
    chart = read_json(FIXTURES / "split_v1" / "chart.json")
    res = _export(chart, tmp_path, min_piece_notes=1000)
    pieces = {m["piece"] for m in res.manifest["maps"] if m.get("piece")}
    kit = _charts(chart)["drums.expert"]["stats"]["pieces"]
    assert pieces == {p for p, x in kit.items() if x["notes"]}
    assert any("exported as the drums maps' source" in w for w in res.manifest["warnings"])
    assert load_package(tmp_path / "pkg").check_links() > 0


def test_a_derived_note_without_a_source_is_refused(tmp_path):
    chart = read_json(FIXTURES / "split_v1" / "chart.json")
    full = _charts(chart)["hard"]
    victim = full["notes"][0]["event"]
    for c in chart["charts"]:
        if c.get("instrument") and c["tier"] == "hard":
            c["notes"] = [n for n in c["notes"] if n["event"] != victim]
    with pytest.raises(ExportError, match="note of 0 source maps"):
        _export(chart, tmp_path)


# -- sync points ------------------------------------------------------------------------ #


def test_each_part_carries_its_sync_point():
    """sync_convention.per_instrument: vocals mark the vowel onset; every other part the
    chart's own point. A whole-song note names its part, whose point it marks."""
    pkg = load_package(FIXTURES / "split_v1" / "package")
    t = pkg.manifest["timing"]
    assert (t["sync_reference"], t["sync_bias_ms"]) == ("attack_start", 0)
    assert set(t["sync_per_part"]) == {"vocals"}
    rows = {p["id"]: p["sync"] for p in pkg.manifest["parts"]}
    assert rows["vocals"]["reference"] == "perceptual_attack"
    assert {k: v["reference"] for k, v in rows.items() if k != "vocals"} == dict.fromkeys(
        ("full", "drums", "bass"), "attack_start"
    )
    assert pkg.sync_point("vocals")["reference"] == "perceptual_attack"
    assert pkg.sync_point("full")["reference"] == "attack_start"
    parts = {
        n.detail["part"]
        for e in pkg.maps
        if e["part"] == "full"
        for n in pkg.load_map(e["id"]).notes
    }
    assert "vocals" in parts  # its notes mark the vowel onset, as the vocals map's do


def test_a_contradictory_sync_point_is_refused(tmp_path):
    shutil.copytree(FIXTURES / "split_v1" / "package", tmp_path / "pkg")
    m = read_json(tmp_path / "pkg" / "manifest.json")
    next(p for p in m["parts"] if p["id"] == "drums")["sync"]["reference"] = "perceptual_attack"
    write_json(tmp_path / "pkg" / "manifest.json", m)
    with pytest.raises(BeatmapError, match="sync point of part 'drums'"):
        load_package(tmp_path / "pkg")


# -- band ------------------------------------------------------------------------------ #


def test_band_slots_hold_every_map_of_each_part_but_the_whole_song():
    pkg = load_package(DERIVED / "package")
    slots = {s["part"]: s for s in pkg.band_slots}
    assert list(slots) == ["drums", "bass", "vocals"]
    assert pkg.manifest["band"]["not_in_band"] == ["full"]
    for part, s in slots.items():
        assert s["maps"] == [e["id"] for e in pkg.maps if e["part"] == part]
    assert slots["vocals"]["inputs"] == ["buttons", "microphone"]
    assert slots["vocals"]["microphone"] == "pitch/vocals.json"
    assert slots["drums"]["inputs"] == ["buttons"] and slots["drums"]["microphone"] is None
    no_vocals = load_package(FIXTURES / "song_34" / "package")
    assert [s["part"] for s in no_vocals.band_slots] == ["drums", "bass"]
    assert no_vocals.manifest["pitch"] == []


# -- pitch lines ----------------------------------------------------------------------- #


def test_pitch_lines_document():
    pkg = load_package(DERIVED / "package")
    lines = pkg.load_pitch("vocals")
    doc = lines.doc
    assert schema.errors(doc, strict_mode=True) == []
    assert doc["unit"] == "midi" and doc["time_basis"] == "measured"
    sr, hop = doc["sample_rate"], doc["hop_samples"]
    assert lines.phrases
    frames = 0
    for ph in lines.phrases:
        f = ph.frames
        assert all(b - a == hop for a, b in zip(f.sample, f.sample[1:], strict=False))
        assert f.time_ms == [ms(s, sr) for s in f.sample]
        assert all((p is None) == (v == 0) for p, v in zip(f.pitch, f.voiced, strict=True))
        assert f.voiced[0] == 1 and f.voiced[-1] == 1  # first to last voiced frame
        assert (ph.doc["start_sample"], ph.doc["end_sample"]) == (f.sample[0], f.sample[-1])
        voiced = [p for p in f.pitch if p is not None]
        assert (ph.doc["pitch_min"], ph.doc["pitch_max"]) == (min(voiced), max(voiced))
        frames += len(f.sample)
    assert doc["stats"]["frames"] == frames and doc["stats"]["phrases"] == len(lines.phrases)
    entry = pkg.manifest["pitch"][0]
    assert entry["phrases"] == len(lines.phrases) and entry["tracker"] == "synthetic"


def _contour(voiced: list[int], hop: int = 441, sr: int = 44100, bias_ms: float = 0.0):
    v = np.array(voiced, dtype=bool)
    return vp.Contour(
        tracker="pyin",
        sample_rate=sr,
        hop=hop,
        first=-round(bias_ms * sr / 1000),
        f0_hz=np.where(v, 220.0, 0.0),
        voiced=v,
        confidence=np.where(v, 0.9, 0.1),
        bias_ms=bias_ms,
        bias_status="given",
    )


def test_phrases_split_at_long_gaps_and_drop_blips():
    # 10 ms frames: 300 ms voiced, 200 ms gap (same phrase), 300 ms voiced, 500 ms gap
    # (new phrase), 400 ms voiced, 600 ms gap, a 100 ms blip (dropped: < 150 ms voiced).
    pattern = [1] * 30 + [0] * 20 + [1] * 30 + [0] * 50 + [1] * 40 + [0] * 60 + [1] * 10 + [0] * 5
    c = _contour(pattern)
    got = [(p.first, p.last) for p in vp.phrases(c)]
    assert got == [(0, 79), (130, 169)]


def test_the_bias_moves_every_frame_by_the_same_samples():
    c = _contour([1] * 5, bias_ms=2.0)
    assert list(c.samples) == [-88, 353, 794, 1235, 1676]  # 2 ms = 88.2 -> 88 samples


def test_gate_unvoices_quiet_frames_and_short_runs():
    sr, hop = 44100, 441
    x = np.zeros(sr)
    x[: sr // 2] = 0.5 * np.sin(2 * np.pi * 220 * np.arange(sr // 2) / sr)
    x[sr // 2 :] = 1e-4 * np.sin(2 * np.pi * 220 * np.arange(sr // 2) / sr)  # 74 dB under
    voiced = np.ones(len(x) // hop + 1, dtype=bool)
    voiced[5:7] = False  # with the hole at 10..12, frames 7..9 are a 30 ms run
    voiced[10:13] = False
    v = vp._gate(x, hop, voiced.copy(), sr, {"rms_floor_db": 45.0, "min_run_ms": 50.0})
    assert not v[60:].any()  # the quiet half
    assert not v[7:10].any()  # the 30 ms run
    assert v[20:45].all()


def test_export_warns_without_a_vocal_stem(tmp_path):
    res = _export(_chart(), tmp_path)
    assert res.manifest["pitch"] == []
    assert any("no vocal stem" in w for w in res.manifest["warnings"])
    vocals = next(s for s in res.manifest["band"]["slots"] if s["part"] == "vocals")
    assert vocals["inputs"] == ["buttons"] and vocals["microphone"] is None


def _sung(sr: int = 44100) -> tuple[np.ndarray, list[tuple[int, int, int]]]:
    """Two sung notes (harmonics 1..8), 200 ms apart: (signal, [(start, end, midi)])."""
    x = np.zeros(int(2.0 * sr))
    notes = [(int(0.3 * sr), int(0.9 * sr), 60), (int(1.1 * sr), int(1.7 * sr), 67)]
    for a, z, m in notes:
        t = np.arange(z - a) / sr
        f = 440.0 * 2 ** ((m - 69) / 12)
        y = sum(np.sin(2 * np.pi * k * f * t) / k for k in range(1, 9))
        y *= np.minimum(1.0, np.minimum(t, t[::-1]) / 0.02)
        x[a:z] = 0.3 * y
    return x, notes


needs_pyin = pytest.mark.skipif(
    not vp.env_python("pyin").exists(), reason="shared/envs/basic_pitch is not installed"
)


@pytest.mark.parametrize("tracker", sorted(vp.TRACKERS))
def test_trackers_follow_sung_notes_and_carry_their_calibrated_bias(tracker):
    if not vp.env_python(tracker).exists():
        pytest.skip(f"{vp.env_python(tracker).parents[1]} is not installed")
    x, notes = _sung()
    c = vp.track(x, 44100, tracker)
    assert c.bias_status == "measured"  # calibration/pitch.<tracker>.json, current version
    midi, s = c.midi, c.samples
    for a, z, m in notes:
        inner = (s > a + 2205) & (s < z - 2205)  # 50 ms inside the note
        assert c.voiced[inner].mean() > 0.95
        assert np.nanmax(np.abs(midi[inner] - m)) < 0.3
    silent = (s < notes[0][0] - 2205) | ((s > notes[0][1] + 2205) & (s < notes[1][0] - 2205))
    assert not c.voiced[silent].any()
    assert len(vp.phrases(c)) == 1  # two notes 200 ms apart: one phrase


@needs_pyin
def test_track_file_caches_by_content_and_tracker(tmp_path, monkeypatch):
    x, _notes = _sung()
    pcm = np.round(x * 32767).astype(np.int16)
    sf.write(str(tmp_path / "vocals.flac"), pcm, 44100, format="FLAC", subtype="PCM_16")
    first = vp.track_file(tmp_path / "vocals.flac", "pyin", tmp_path / "cache")
    assert len(list((tmp_path / "cache").glob("*.json"))) == 1

    def no_tracking(*_a, **_k):
        raise AssertionError("tracked again despite the cache")

    monkeypatch.setattr(vp, "track", no_tracking)
    again = vp.track_file(tmp_path / "vocals.flac", "pyin", tmp_path / "cache")
    assert (again.first, again.hop, again.bias_ms) == (first.first, first.hop, first.bias_ms)
    assert np.array_equal(again.voiced, first.voiced)
    assert np.allclose(again.f0_hz, first.f0_hz, atol=1e-3)


# -- audition -------------------------------------------------------------------------- #


def test_pitch_audition_sounds_inside_phrases_only(tmp_path):
    from m2m.beatmap.audition import render_pitch

    chart = _chart()
    a = chart["audio"]
    n, ch, sr = int(a["num_samples"]), int(a["channels"]), int(a["sample_rate"])
    pcm = (np.random.default_rng(0).standard_normal((n, ch)) * 300).astype(np.int16)
    (tmp_path / "s").mkdir()
    sf.write(str(tmp_path / "s" / "audio.flac"), pcm, sr, format="FLAC", subtype="PCM_16")
    a["pcm_sha256"] = audio_io.pcm_sha256(pcm)
    write_json(tmp_path / "s" / "chart.json", chart)
    opts = ExportOptions(allow_invalid=True, pitch_contour=synthetic_contour(chart))
    export_package(tmp_path / "s" / "chart.json", tmp_path / "pkg", opts)
    out = render_pitch(tmp_path / "pkg", "vocals", mode="split")
    assert out.name == "audition_vocals.pitch.flac"
    tone = audio_io.read_pcm16(out)[0][:, 1].astype(np.float64)
    lines = load_package(tmp_path / "pkg").load_pitch("vocals")
    inside = np.zeros(n, dtype=bool)
    for ph in lines.phrases:
        f = ph.frames
        for s, v in zip(f.sample, f.voiced, strict=True):
            if v:
                inside[max(0, s - 256) : s + 256] = True
    assert np.abs(tone[inside]).mean() > 100 * max(np.abs(tone[~inside]).mean(), 1e-3)
    shutil.rmtree(tmp_path / "pkg")


# -- the proposed canonical contract --------------------------------------------------- #


def test_the_derivation_contract_diff_applies_and_accepts_the_derived_fixture(tmp_path):
    """docs/tracks/G/derivation-contract.diff, applied to a copy of spec/, accepts the derived
    fixture chart and refuses a broken link; the current spec refuses `from` and `piece`."""
    import importlib.util
    import subprocess

    root = Path(__file__).resolve().parents[1]
    shutil.copytree(root / "spec", tmp_path / "spec")
    diff = root / "docs" / "tracks" / "G" / "derivation-contract.diff"
    subprocess.run(["git", "apply", str(diff)], cwd=tmp_path, check=True)

    def validator(path: Path):
        spec = importlib.util.spec_from_file_location(f"v{abs(hash(path))}", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    proposed = validator(tmp_path / "spec" / "validate_chart.py")
    current = validator(root / "spec" / "validate_chart.py")
    chart = read_json(DERIVED / "chart.json")
    assert proposed.validate(chart, strict=True) == []
    assert current.validate(chart, strict=True)  # until the coordinator applies the diff

    broken = copy.deepcopy(chart)
    kit = _charts(broken)["drums.hard"]["notes"][0]
    piece_note = next(
        n for n in _charts(broken)[kit["from"]["chart"]]["notes"] if n["event"] == kit["event"]
    )
    piece_note["from"] = {"chart": "drums.hard", "event": kit["event"]}
    assert any("cycle" in e for e in proposed.validate(broken, strict=True))
