"""m2m-beatmap export (track G): golden packages, round trip, schema, piece maps, checks,
reader conformance (docs/formats/m2m-beatmap.md)."""

from __future__ import annotations

import hashlib
import json
import shutil
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest

from m2m import audio as audio_io
from m2m.beatmap import FORMAT_VERSION, schema
from m2m.beatmap.checks import check_map, map_stats
from m2m.beatmap.conformance import FIXTURES, GOLDEN, ROOT, core_sha256, export_golden
from m2m.beatmap.export import ExportOptions, build_maps, export_package, ms
from m2m.beatmap.loader import BeatmapError, load_package
from m2m.jsonio import read_json
from m2m.metrics import note_samples
from m2m.timebase import TempoMap, beat_to_fraction

TOLERANCES = (5, 10, 20, 50)


def _files(root: Path) -> dict[str, bytes]:
    return {
        str(p.relative_to(root)): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()
    }


@pytest.mark.parametrize("name", list(GOLDEN))
def test_golden_package_is_reproduced_byte_for_byte(name, tmp_path):
    """Deterministic output; a deliberate change rebuilds the fixtures
    (python -m m2m.beatmap.conformance --write) and goes in the format's changelog."""
    export_golden(name, tmp_path / "pkg")
    assert _files(tmp_path / "pkg") == _files(FIXTURES / name / "package")


@pytest.mark.parametrize("name", list(GOLDEN))
def test_round_trip_within_the_stated_rounding(name):
    """canonical -> export -> parse: every time is within 0.5 ms of its canonical sample
    (reported at 5/10/20/50 ms as well: invariant 6)."""
    chart = read_json(ROOT / GOLDEN[name][0])
    sr = chart["audio"]["sample_rate"]
    by_id = {e["id"]: e for e in chart["events"]}
    tm = TempoMap(chart["tempo_map"]["anchors"])
    pkg = load_package(FIXTURES / name / "package")
    charts = {c["id"]: c for c in chart["charts"]}
    errors = []
    for entry in pkg.maps:
        bm = pkg.load_map(entry["id"])
        c = charts[bm.doc["source"]["chart"]]
        judged = note_samples(c, by_id, chart["tempo_map"])
        exact = defaultdict(list)  # event -> [(start, end)]
        for n, s in zip(c["notes"], judged, strict=True):
            end = tm.grid_sample(beat_to_fraction(n["end_beat"])) if n["type"] == "hold" else None
            exact[n["event"]].append((int(s), end))
        for n in bm.notes:
            (start, end) = exact[n.detail["event"]][0]
            errors.append(abs(Fraction(n.time_ms) - Fraction(start * 1000, sr)))
            if n.is_hold:
                errors.append(abs(Fraction(n.end_time_ms) - Fraction(end * 1000, sr)))
            assert n.detail["sample"] == start
    lines = pkg.load_pitch("vocals")  # 1.1: pitch-line frames and phrase bounds are times too
    for ph in lines.phrases if lines else []:
        pairs = [(ph.start_ms, ph.doc["start_sample"]), (ph.end_ms, ph.doc["end_sample"])]
        for t, s in [*pairs, *zip(ph.frames.time_ms, ph.frames.sample, strict=True)]:
            errors.append(abs(Fraction(t) - Fraction(s * 1000, sr)))
    assert errors
    assert max(errors) <= Fraction(1, 2)
    for tol in TOLERANCES:
        assert sum(e <= tol for e in errors) / len(errors) == 1.0
    measured = pkg.manifest["timing"]["measured"]
    assert measured["max_error_ms"] == pytest.approx(float(max(errors)), abs=1e-6)


@pytest.mark.parametrize("name", list(GOLDEN))
def test_every_document_validates_against_the_strict_schema(name):
    root = FIXTURES / name / "package"
    docs = [root / "manifest.json", root / "song.json", *sorted((root / "maps").glob("*.json"))]
    for p in docs:
        assert schema.errors(read_json(p), strict_mode=True) == [], p


def test_published_schemas_match_the_package_copies():
    for doc in schema.DOCUMENTS:
        pkg = json.loads((ROOT / f"src/m2m/schemas/beatmap/{doc}.schema.json").read_text())
        pub = json.loads((ROOT / f"docs/formats/m2m-beatmap/{doc}.schema.json").read_text())
        assert pkg == pub, doc


@pytest.mark.parametrize("name", ["song_34", "song_tempo_change"])
def test_piece_maps_partition_their_kit_map(name):
    pkg = load_package(FIXTURES / name / "package")
    kits = [m for m in pkg.maps if m["part"] == "drums" and m["piece"] is None]
    assert kits
    for kit in kits:
        km = pkg.load_map(kit["id"])
        pieces = [
            m for m in pkg.maps if m["part"] == "drums" and m["piece"] and m["tier"] == kit["tier"]
        ]
        seen = []
        for p in pieces:
            pm = pkg.load_map(p["id"])
            assert pm.lane_count == 1 and {n.lane for n in pm.notes} <= {0}
            for n in pm.notes:
                assert n.detail["piece"] == p["piece"]
                seen.append((n.detail["event"], n.time_ms, n.type, n.end_time_ms))
        kit_notes = sorted((n.detail["event"], n.time_ms, n.type, n.end_time_ms) for n in km.notes)
        assert sorted(seen) == kit_notes  # disjoint, and together the kit map


def test_tier_subset_relation_counts_merged_events():
    pkg = load_package(FIXTURES / "song_34" / "package")
    for e in pkg.maps:
        if e["subset_of"]:
            a = {n.detail["event"] for n in pkg.load_map(e["id"]).notes}
            b = pkg.load_map(e["subset_of"]).notes
            plays = {n.detail["event"] for n in b} | {
                m for n in b for m in n.detail.get("merged", [])
            }
            assert a <= plays


def test_same_as_names_identical_tiers():
    pkg = load_package(FIXTURES / "song_34" / "package")

    def played(mid):
        return sorted((n.time_ms, n.lane, n.type, n.end_time_ms) for n in pkg.load_map(mid).notes)

    named = 0
    for e in pkg.maps:
        if e["same_as"]:
            named += 1
            assert e["subset_of"] == e["same_as"] and played(e["id"]) == played(e["same_as"])
        elif e["subset_of"]:
            assert played(e["id"]) != played(e["subset_of"])
    assert named  # song_34 has identical tiers (full.hard and full.expert, 104 notes each)


# The reference loader's message for each reject case's reason.
REASONS = {
    "version": r"is not readable by a 1\.x reader",
    "format": r"not an m2m-beatmap document",
    "checksum": r"sha256 does not match the manifest",
    "hold_end": r"hold without end_time_ms",
    "lane": r"lane \d+ outside",
    "integer": r"is not an integer",
    "note_type": r"is not tap or hold",
    "path": r"leaves the package",
    "band": r"band slot .* names no map",
    "pitch": r"pitch frame",
    "link": r"link to",
    "sync": r"sync point of part",
    # format 1.2
    "encoding": r"byte order mark|not UTF-8|unpaired surrogate|appears twice",
    "number": r"not a JSON number|not a finite number|outside \+-\(2\^53 - 1\)",
    "limit": r"over the limit|nested deeper than",
    "order": r"out of order",
    "beat": r"not in canonical form",
    "duplicate": r"duplicate map id",
    "symlink": r"leaves the package through a symbolic link",
}


def test_conformance_cases_with_the_reference_loader():
    doc = read_json(FIXTURES / "conformance.json")
    assert doc["format_version"] == FORMAT_VERSION
    for case in doc["cases"]:
        root = FIXTURES / case["package"]
        if case["expect"] == "ok":
            pkg = load_package(root)
            assert set(pkg.map_ids()) == set(case["maps"]), case["id"]
            for mid, want in case["maps"].items():
                bm = pkg.load_map(mid)
                raw = [
                    {
                        "time_ms": n.time_ms,
                        "lane": n.lane,
                        "type": n.type,
                        "end_time_ms": n.end_time_ms,
                    }
                    for n in bm.notes
                ]
                assert core_sha256(raw) == want["core_sha256"], (case["id"], mid)
                assert bm.lane_count == want["lane_count"]
            assert pkg.song()["format"] == "m2m-beatmap"
            assert pkg.audio_path is None or pkg.audio_path.is_file()
            if "links" in case:  # format 1.1
                assert pkg.check_links() == case["links"], case["id"]
                for part, want in case["pitch"].items():
                    lines = pkg.load_pitch(part)
                    assert len(lines.phrases) == want["phrases"]
                    assert sum(len(ph.frames.sample) for ph in lines.phrases) == want["frames"]
                for part, want in case["sync"].items():
                    got = pkg.sync_point(part)
                    assert (got["reference"], got["bias_ms"]) == (
                        want["reference"],
                        want["bias_ms"],
                    ), (case["id"], part)
        elif case["stage"] == "manifest":
            with pytest.raises(BeatmapError, match=REASONS[case["reason"]]):
                load_package(root)
        else:
            pkg = load_package(root)  # the manifest is fine; the rest is not
            with pytest.raises(BeatmapError, match=REASONS[case["reason"]]):
                if case["stage"] == "map":
                    pkg.load_map(case["map"])
                elif case["stage"] == "audio":
                    pkg.audio_path  # noqa: B018 (the property checks the audio's sha256)
                elif case["stage"] == "pitch":
                    pkg.load_pitch(case["part"])
                else:
                    assert case["stage"] == "links"
                    pkg.check_links()
    reasons = {c["reason"] for c in doc["cases"] if c["expect"] == "reject"}
    assert reasons == set(REASONS)


def test_loader_refuses_with_beatmap_error_only(tmp_path):
    """Malformed input never escapes as KeyError, JSONDecodeError or FileNotFoundError, and
    nothing is rounded: 1000.0 is an integer, 1000.5 is refused."""
    from m2m.beatmap.loader import check_relative_path, parse_map, parse_note

    assert parse_note({"time_ms": 1000.0, "lane": 0, "type": "tap"}).time_ms == 1000
    for bad in (
        {"time_ms": True, "lane": 0, "type": "tap"},
        {"time_ms": "1000", "lane": 0, "type": "tap"},
        {"time_ms": 1000, "lane": 0.5, "type": "tap"},
        {"time_ms": 1000, "lane": 0, "type": "hold", "end_time_ms": 1200.25},
        {"lane": 0, "type": "tap"},
        [1000, 0, "tap"],
    ):
        with pytest.raises(BeatmapError):
            parse_note(bad)
    header = {"format": "m2m-beatmap", "format_version": "1.0.0", "document": "map"}
    with pytest.raises(BeatmapError, match="lanes.count 0"):
        parse_map(
            {
                **header,
                "id": "x",
                "part": "full",
                "tier": "easy",
                "level": 1,
                "lanes": {"count": 0},
                "notes": [],
            }
        )
    with pytest.raises(BeatmapError, match="malformed map"):
        parse_map({**header, "lanes": {"count": 1}, "notes": []})  # no id
    for rel in ("/etc/passwd", "../x.json", "maps/../../x.json", "C:/x.json", "maps\\x.json", ""):
        with pytest.raises(BeatmapError, match="leaves the package"):
            check_relative_path(rel)
    assert check_relative_path("maps/drums.kick.easy.json") == "maps/drums.kick.easy.json"

    pkg_dir = tmp_path / "pkg"
    import shutil

    shutil.copytree(FIXTURES / "example" / "package", pkg_dir)
    pkg = load_package(pkg_dir)
    (pkg_dir / "maps" / "full.hard.json").unlink()
    with pytest.raises(BeatmapError, match="missing"):
        pkg.load_map("full.hard")
    (pkg_dir / "manifest.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(BeatmapError, match="not JSON"):
        load_package(pkg_dir)


def test_future_minor_documents_validate_against_the_open_schema():
    root = FIXTURES / "cases" / "future_minor"
    for p in [root / "manifest.json", root / "song.json", *sorted((root / "maps").glob("*.json"))]:
        assert schema.errors(read_json(p)) == [], p


# -- checks ----------------------------------------------------------------------------- #


def _n(t_ms, lane=0, end_ms=None, sr=1000):
    n = {"time_ms": t_ms, "sample": t_ms * sr // 1000, "lane": lane, "type": "tap"}
    if end_ms is not None:
        n.update(type="hold", end_time_ms=end_ms, end_sample=end_ms * sr // 1000)
    return n


def _checks(notes, **kw):
    return {c["check"]: c["count"] for c in check_map(notes, 1000, 100_000, **kw)}


def test_checks_fire_on_their_cases_only():
    assert _checks([]) == {"empty": 1}
    assert _checks([_n(1000), _n(1000)]) == {"lane_overlap": 1}
    assert _checks([_n(1000), _n(1000, lane=1)]) == {}  # a chord is not an overlap
    assert _checks([_n(1000, end_ms=2000), _n(1500)]) == {"note_in_hold": 1}
    assert _checks([_n(1000, end_ms=2000), _n(1500, lane=1)]) == {}
    assert _checks([_n(1000, end_ms=2000), _n(1995)]) == {"hold_release": 1}  # 5 ms early
    assert _checks([_n(1000, end_ms=2000), _n(2000)]) == {"hold_release": 1}
    assert _checks([_n(1000, end_ms=2000), _n(2030)]) == {"hold_release": 1}
    assert _checks([_n(1000, end_ms=2000), _n(2100)]) == {}
    assert _checks([_n(1000), _n(1050)]) == {"short_gap": 1}
    assert _checks([_n(1000), _n(1050)], gap_ms=40) == {}
    assert _checks([_n(1000, end_ms=1000)]) == {"degenerate_hold": 1}
    # With beats, inside a hold is decided on beats: a measured note 15 ms early of the
    # hold's end beat is a release, one a beat inside is not.
    hold = {**_n(1000, end_ms=2000), "beat": [0, 0, 1], "end_beat": [2, 0, 1]}
    early = {**_n(1985), "beat": [2, 0, 1]}
    inner = {**_n(1985), "beat": [1, 1, 2]}
    assert _checks([hold, early]) == {"hold_release": 1}
    assert _checks([hold, inner]) == {"note_in_hold": 1}
    assert _checks([_n(99_990, end_ms=100_500)]) == {"outside_audio": 1}


def test_stats():
    notes = [_n(0), _n(100, lane=1), _n(100, lane=0), _n(900, end_ms=1500), _n(2500)]
    notes.sort(key=lambda n: (n["sample"], n["lane"]))
    s = map_stats(notes, 1000, 3000)
    assert (s["notes"], s["holds"], s["chords"], s["lanes_used"]) == (5, 1, 1, 2)
    assert s["peak_nps"] == 4.0 and s["nps"] == 2.0
    assert s["min_lane_gap_ms"] == 100.0
    assert s["density"]["counts"] == [4, 0, 1]
    assert s["hold_ms"] == 600.0


def test_ms_rounds_half_to_even():
    assert ms(1, 2000) == 0  # 0.5 ms
    assert ms(3, 2000) == 2  # 1.5 ms
    assert ms(5, 2000) == 2  # 2.5 ms
    assert ms(Fraction(-1, 1), 2000) == 0


# -- audio, stems, CLI ------------------------------------------------------------------ #


@pytest.fixture
def chart_with_audio(tmp_path):
    """spec/example.chart.json beside a generated canonical audio file (a few clicks)."""
    chart = read_json(ROOT / "spec" / "example.chart.json")
    sr, n, ch = (
        chart["audio"]["sample_rate"],
        chart["audio"]["num_samples"],
        chart["audio"]["channels"],
    )
    rng = np.random.default_rng(0)
    x = np.zeros((n, ch))
    for e in chart["events"]:
        k = np.arange(min(2000, n - e["sample"]))
        x[e["sample"] + k, :] = (0.5 * np.exp(-k / 300) * rng.standard_normal(len(k)))[:, None]
    pcm = np.round(x * 32767).astype(np.int16)
    audio_io.write_flac16(tmp_path / "audio.flac", pcm, sr)
    chart["audio"]["pcm_sha256"] = audio_io.pcm_sha256(
        audio_io.read_pcm16(tmp_path / "audio.flac")[0]
    )
    (tmp_path / "chart.json").write_text(json.dumps(chart))
    stems = tmp_path / "stems"
    stems.mkdir()
    audio_io.write_flac16(stems / "drums.flac", pcm, sr)
    audio_io.write_flac16(stems / "bass.flac", pcm[:-1], sr)  # wrong length: left out
    audio_io.write_flac16(stems / "other.flac", pcm, sr)  # no maps: comes, not charted
    return tmp_path / "chart.json"


@pytest.mark.parametrize("mode", ["copy", "wav"])
def test_audio_is_the_canonical_pcm(chart_with_audio, tmp_path, mode):
    res = export_package(chart_with_audio, tmp_path / "pkg", ExportOptions(audio=mode))
    a = res.manifest["audio"]
    pcm, sr = audio_io.read_pcm16(tmp_path / "pkg" / a["file"])
    assert audio_io.pcm_sha256(pcm) == a["pcm_sha256"]
    song = read_json(tmp_path / "pkg" / "song.json")
    assert len(song["energy"]["values"]) == -(-a["num_samples"] // (sr // 10))
    assert max(song["energy"]["values"]) == 1.0
    assert load_package(tmp_path / "pkg").verify_files() == []


def test_stems_of_charted_parts_with_the_canonical_length(chart_with_audio, tmp_path):
    chart = read_json(chart_with_audio)
    chart["charts"].append(
        {
            "id": "drums.easy",
            "tier": "easy",
            "level": 2,
            "time_basis": "measured",
            "selector": chart["charts"][0]["selector"],
            "instrument": "drums",
            "lanes": {"count": 5, "scheme": "drum_kit"},
            "notes": [{"event": "e0000", "type": "tap", "lane": 0}],
        }
    )
    chart_with_audio.write_text(json.dumps(chart))
    opts = ExportOptions(stems_dir=chart_with_audio.parent / "stems", min_piece_notes=1)
    res = export_package(chart_with_audio, tmp_path / "pkg", opts)
    stems = {s["part"]: s["charted"] for s in res.manifest["stems"]}
    assert stems == {"drums": True, "other": False}  # bass has the wrong length
    drums = next(p for p in res.manifest["parts"] if p["id"] == "drums")
    assert drums["stem"] == "stems/drums.flac" and drums["pieces"] == ["kick"]
    assert {m["id"] for m in res.manifest["maps"]} >= {"drums.easy", "drums.kick.easy"}
    slot = next(x for x in res.manifest["band"]["slots"] if x["part"] == "drums")
    assert slot["stem"] == "stems/drums.flac" and slot["maps"] == ["drums.easy", "drums.kick.easy"]

    # `m2m run --export` finds the run's stems (for the vocal stem) but copies them only with
    # --export-stems: copy_stems=False leaves no stems in the package.
    opts = ExportOptions(
        stems_dir=chart_with_audio.parent / "stems", copy_stems=False, min_piece_notes=1
    )
    res = export_package(chart_with_audio, tmp_path / "bare", opts)
    assert res.manifest["stems"] == [] and not (tmp_path / "bare" / "stems").exists()
    assert all(x["stem"] is None for x in res.manifest["band"]["slots"])


def test_export_refuses_a_foreign_directory_and_replaces_its_own(chart_with_audio, tmp_path):
    from m2m.beatmap.export import ExportError

    other = tmp_path / "other"
    other.mkdir()
    (other / "notes.txt").write_text("mine")
    with pytest.raises(ExportError):
        export_package(chart_with_audio, other)
    out = tmp_path / "pkg"
    export_package(chart_with_audio, out)
    (out / "maps" / "stale.json").write_text("{}")
    for derived in ("preview.html", "audition_drums.easy.flac"):  # would show the old maps
        (out / derived).write_text("old")
    (out / "notes.txt").write_text("mine")
    export_package(chart_with_audio, out, ExportOptions(audio="wav"))
    assert not (out / "maps" / "stale.json").exists() and not (out / "audio.flac").exists()
    assert not (out / "preview.html").exists() and not (out / "audition_drums.easy.flac").exists()
    assert (out / "notes.txt").read_text() == "mine"


def test_core_detail_writes_only_the_core(chart_with_audio, tmp_path):
    res = export_package(chart_with_audio, tmp_path / "pkg", ExportOptions(detail="core"))
    for doc in res.maps.values():
        for n in doc["notes"]:
            assert set(n) <= {"time_ms", "lane", "type", "end_time_ms"}
    assert res.manifest["maps"][0]["subset_of"] == "full.hard"


def test_cli_export(tmp_path, capsys):
    from m2m.cli import main

    assert (
        main(
            [
                "export",
                str(ROOT / "spec/example.chart.json"),
                "--out",
                str(tmp_path / "p"),
                "--audio",
                "none",
            ]
        )
        == 0
    )
    assert "2 maps" in capsys.readouterr().out
    assert (
        main(["export", str(ROOT / "spec/example.chart.json"), "--out", str(tmp_path / "q")]) == 1
    )


def test_whole_song_charts_without_lanes_get_one_lane():
    chart = read_json(ROOT / "spec" / "example.chart.json")
    maps, _ = build_maps(chart, ExportOptions())
    for m in maps:
        assert m["lanes"] == {"count": 1, "scheme": "single", "names": ["full"]}
        assert {n["lane"] for n in m["notes"]} == {0}


def test_limits_too_large_for_fixtures(tmp_path, monkeypatch):
    """Format 1.2's limits on a document's bytes and on notes per map (the conformance cases
    cover the string and nesting limits): checked with the limits lowered."""
    from m2m.beatmap import loader

    pkg_dir = tmp_path / "pkg"
    shutil.copytree(FIXTURES / "example" / "package", pkg_dir)
    pkg = load_package(pkg_dir)
    size = (pkg_dir / "maps" / "full.hard.json").stat().st_size
    monkeypatch.setattr(loader, "MAX_DOCUMENT_BYTES", size - 1)
    with pytest.raises(BeatmapError, match=f"{size} bytes, over the limit of {size - 1}"):
        pkg.load_map("full.hard")
    monkeypatch.setattr(loader, "MAX_DOCUMENT_BYTES", size)
    notes = len(pkg.load_map("full.hard").notes)
    monkeypatch.setattr(loader, "MAX_NOTES", notes - 1)
    with pytest.raises(BeatmapError, match=f"{notes} notes, over the limit of {notes - 1}"):
        pkg.load_map("full.hard")


def test_audio_checksum_verified_before_use(tmp_path):
    from m2m.beatmap import loader

    pkg_dir = tmp_path / "pkg"
    shutil.copytree(FIXTURES / "example" / "package", pkg_dir)
    m = read_json(pkg_dir / "manifest.json")
    data = b"bytes standing in for audio"
    sha = hashlib.sha256(data).hexdigest()
    m["audio"].update(file="audio.wav", sha256=sha)
    m["files"].append({"file": "audio.wav", "sha256": sha, "bytes": len(data)})
    (pkg_dir / "manifest.json").write_text(json.dumps(m), encoding="utf-8")
    (pkg_dir / "audio.wav").write_bytes(data)
    assert load_package(pkg_dir).audio_path == (pkg_dir / "audio.wav").resolve()
    (pkg_dir / "audio.wav").write_bytes(data + b"!")
    with pytest.raises(BeatmapError, match="sha256 does not match"):
        load_package(pkg_dir).audio_path  # noqa: B018
    assert load_package(pkg_dir, verify=False).audio_path is not None
    (pkg_dir / "audio.wav").unlink()
    (pkg_dir / "audio.wav").symlink_to(tmp_path / "elsewhere.wav")
    (tmp_path / "elsewhere.wav").write_bytes(data)
    with pytest.raises(BeatmapError, match="symbolic link"):
        load_package(pkg_dir).audio_path  # noqa: B018
    assert loader.MAX_DOCUMENT_BYTES == 64 * 2**20


def test_exporter_refuses_to_break_the_limits(monkeypatch, tmp_path):
    from m2m.beatmap import loader
    from m2m.beatmap.export import ExportError, check_document

    doc = {"document": "map", "notes": [{"t": 1}, {"t": 2}]}
    check_document(json.dumps(doc).encode(), doc, "m.json")
    monkeypatch.setattr(loader, "MAX_NOTES", 1)
    with pytest.raises(ExportError, match="2 notes, over the limit of 1"):
        check_document(json.dumps(doc).encode(), doc, "m.json")
    with pytest.raises(ExportError, match="byte order mark"):
        check_document(b"\xef\xbb\xbf{}", {}, "m.json")
