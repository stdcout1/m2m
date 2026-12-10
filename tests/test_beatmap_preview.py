"""Track G preview tooling: `m2m audition PKG --map ID` and preview.html (`m2m preview`).

The packages are exported from the golden fixture charts (tests/fixtures/beatmap/) beside
synthesized audio whose pcm_sha256 the chart is given: no dependency on shared/.
"""

from __future__ import annotations

import copy
import json
import re
import shutil
import subprocess
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from m2m import audio as audio_io
from m2m import audition, split
from m2m.beatmap.audition import (
    ACCENT_TOL_MS,
    PackageAuditionError,
    ms_to_sample,
    note_accents,
    note_spans,
    render_map,
)
from m2m.beatmap.conformance import FIXTURES
from m2m.beatmap.export import ExportOptions, export_package
from m2m.beatmap.loader import load_package
from m2m.beatmap.preview import (
    EVENT_COLUMNS,
    FLAG_ACCENT,
    FLAG_HOLD,
    NOTE_COLUMNS,
    render_page,
    write_preview,
)
from m2m.cli import main
from m2m.jsonio import read_json, write_json

HARNESS = Path(__file__).with_name("beatmap_preview_harness.js")
NODE = shutil.which("node") or (
    "/etc/profiles/per-user/nasir/bin/node"
    if Path("/etc/profiles/per-user/nasir/bin/node").exists()
    else None
)
needs_node = pytest.mark.skipif(NODE is None, reason="node is not installed")


def _song_dir(root: Path, name: str) -> Path:
    """The fixture chart beside synthesized audio of its length (pcm_sha256 updated)."""
    chart = read_json(FIXTURES / name / "chart.json")
    a = chart["audio"]
    n, ch, sr = int(a["num_samples"]), int(a["channels"]), int(a["sample_rate"])
    t = np.arange(n) / sr
    tone = 0.55 * np.sin(2 * np.pi * 110 * t) + 0.3 * np.sin(2 * np.pi * 277 * t)  # loud: k > 16384
    noise = np.random.default_rng(0).standard_normal((n, ch)) * 0.01
    pcm = np.round(np.clip(tone[:, None] + noise, -1, 1) * 32767).astype(np.int16)
    root.mkdir(parents=True)
    sf.write(str(root / "audio.flac"), pcm, sr, format="FLAC", subtype="PCM_16")
    a["pcm_sha256"] = audio_io.pcm_sha256(pcm)
    write_json(root / "chart.json", chart)
    return root


@pytest.fixture(scope="module")
def song(tmp_path_factory):
    root = _song_dir(tmp_path_factory.mktemp("preview") / "song_34", "song_34")
    export_package(root / "chart.json", root / "pkg", ExportOptions(title="Tier A song_34"))
    return root


def _pcm(path: Path) -> np.ndarray:
    return audio_io.read_pcm16(path)[0]


# -- audition ------------------------------------------------------------------------------ #


@pytest.mark.parametrize("map_id", ["full.expert", "drums.hard", "bass.expert"])
@pytest.mark.parametrize("mode", ["mix", "split"])
def test_package_audition_is_sample_identical_to_the_chart_audition(song, tmp_path, map_id, mode):
    """The package carries the canonical times: same clicks, accents, hold tones, ticks."""
    pkg = load_package(song / "pkg")
    source = pkg.load_map(map_id).doc["source"]["chart"]
    a = audition.render(song / "chart.json", source, tmp_path / "chart.flac", mode)
    b = render_map(song / "pkg", map_id, tmp_path / "pkg.flac", mode)
    assert np.array_equal(_pcm(a), _pcm(b))


def test_piece_map_audition_is_its_kit_tier_filtered_to_the_piece(song, tmp_path):
    """drums.kick.hard sounds exactly the kick notes of drums.hard (its two 808 holds too)."""
    chart = read_json(song / "chart.json")
    kit = next(c for c in chart["charts"] if c["id"] == "drums.hard")
    kick = list(split.DRUM_LANES).index("kick")
    only = copy.deepcopy(chart)
    c = next(c for c in only["charts"] if c["id"] == "drums.hard")
    c["notes"] = [n for n in kit["notes"] if n.get("lane") == kick]
    assert any(n["type"] == "hold" for n in c["notes"])
    write_json(tmp_path / "chart.json", only)
    shutil.copyfile(song / "audio.flac", tmp_path / "audio.flac")
    a = audition.render(tmp_path / "chart.json", "drums.hard", tmp_path / "chart.flac")
    b = render_map(song / "pkg", "drums.kick.hard", tmp_path / "pkg.flac")
    assert np.array_equal(_pcm(a), _pcm(b))


def test_piece_maps_sound_their_kit_map_note_for_note(song):
    pkg = load_package(song / "pkg")
    s = pkg.song()
    sr = pkg.manifest["audio"]["sample_rate"]

    def sounds(map_id):
        bm = pkg.load_map(map_id)
        starts, ends = note_spans(bm, sr)
        return sorted(zip(starts, ends, note_accents(bm, s, sr, starts), strict=True), key=str)

    for kit in (e for e in pkg.maps if e["part"] == "drums" and e["piece"] is None):
        pieces = [e for e in pkg.maps if e["piece"] and e["tier"] == kit["tier"]]
        union = sorted((x for p in pieces for x in sounds(p["id"])), key=str)
        assert union == sounds(kit["id"])


def test_core_detail_audition_is_within_the_stated_rounding(song, tmp_path):
    """Without sample and beat a note sounds at its time_ms (within 0.5 ms of its exact sample)
    and is accented by the nearest downbeat: the same accents as the full detail."""
    export_package(song / "chart.json", tmp_path / "core", ExportOptions(detail="core"))
    full, core = load_package(song / "pkg"), load_package(tmp_path / "core")
    sr = full.manifest["audio"]["sample_rate"]
    half_ms = Fraction(sr, 2000)
    for entry in full.maps:
        f, c = full.load_map(entry["id"]), core.load_map(entry["id"])
        assert "sample" not in c.notes[0].detail if c.notes else True
        fs, fe = note_spans(f, sr)
        cs, ce = note_spans(c, sr)
        assert all(abs(a - b) <= half_ms for a, b in zip(fs, cs, strict=True))
        assert all(
            (a is None and b is None) or abs(a - b) <= half_ms for a, b in zip(fe, ce, strict=True)
        )
        assert note_accents(c, core.song(), sr, cs) == note_accents(f, full.song(), sr, fs)
    out = render_map(tmp_path / "core", "bass.expert", tmp_path / "core.flac")
    assert _pcm(out).shape == _pcm(song / "audio.flac").shape


def test_ms_to_sample_rounds_half_to_even():
    assert ms_to_sample(600, 44100) == 26460
    assert ms_to_sample(1, 22050) == 22  # 22.05
    assert ms_to_sample(10, 22050) == 220  # 220.5 -> even
    assert ms_to_sample(30, 22050) == 662  # 661.5 -> even
    assert ACCENT_TOL_MS == 12.0


def test_audition_refuses_missing_or_foreign_audio(song, tmp_path):
    export_package(song / "chart.json", tmp_path / "none", ExportOptions(audio="none"))
    with pytest.raises(PackageAuditionError, match="no audio"):
        render_map(tmp_path / "none", "drums.kick.easy", tmp_path / "x.flac")
    other = tmp_path / "other.flac"
    pcm = _pcm(song / "audio.flac").copy()
    pcm[1000, 0] ^= 1
    sf.write(str(other), pcm, 44100, format="FLAC", subtype="PCM_16")
    with pytest.raises(PackageAuditionError, match="pcm_sha256"):
        render_map(tmp_path / "none", "drums.kick.easy", tmp_path / "x.flac", audio=other)
    with pytest.raises(PackageAuditionError, match="no map"):
        render_map(song / "pkg", "drums.cowbell.easy", tmp_path / "x.flac")
    # The right samples under another name are accepted.
    out = render_map(
        tmp_path / "none", "drums.kick.easy", tmp_path / "ok.flac", audio=song / "audio.flac"
    )
    want = render_map(song / "pkg", "drums.kick.easy", tmp_path / "want.flac")
    assert np.array_equal(_pcm(out), _pcm(want))


def test_cli_audition_package(song, tmp_path, capsys):
    out = tmp_path / "kick.flac"
    assert main(["audition", str(song / "pkg"), "--map", "drums.kick.easy", "--out", str(out)]) == 0
    assert out.exists()
    assert main(["audition", str(song / "pkg")]) == 2  # lists the maps
    assert "drums.kick.easy" in capsys.readouterr().err
    assert main(["audition", str(song / "pkg"), "--tier", "expert"]) == 2
    chart = str(song / "chart.json")
    assert main(["audition", chart, "--map", "drums.kick.easy"]) == 2
    assert main(["audition", chart, "--tier", "expert", "--out", str(tmp_path / "c.flac")]) == 0


# -- preview page -------------------------------------------------------------------------- #


def _parts(page: str) -> tuple[dict, str]:
    data = re.search(r'<script type="application/json" id="m2m-data">(.*?)</script>', page, re.S)
    script = re.search(r"<script>\n(.*)\n</script>", page, re.S)
    return json.loads(data.group(1)), script.group(1)


def _check_embedded(pkg_dir: Path, data: dict) -> None:
    pkg = load_package(pkg_dir)
    assert data["manifest"] == pkg.manifest
    assert data["song"] == pkg.song()
    assert data["page"]["note_columns"] == list(NOTE_COLUMNS)
    assert data["events"]["columns"] == list(EVENT_COLUMNS)
    assert [m["id"] for m in data["maps"]] == pkg.map_ids()
    sr = pkg.manifest["audio"]["sample_rate"]
    events = data["events"]["rows"]
    for m in data["maps"]:
        bm = pkg.load_map(m["id"])
        assert m["lanes"] == bm.doc["lanes"] and m["checks"] == bm.doc["checks"]
        starts, _ = note_spans(bm, sr)
        accents = note_accents(bm, pkg.song(), sr, starts)
        assert len(m["notes"]) == len(bm.notes)
        for row, n, acc in zip(m["notes"], bm.notes, accents, strict=True):
            t, lane, flags, end, sample, end_sample, ev, merged = row
            assert (t, lane, end) == (n.time_ms, n.lane, n.end_time_ms)
            assert bool(flags & FLAG_HOLD) == n.is_hold and bool(flags & FLAG_ACCENT) == acc
            assert (sample, end_sample) == (n.detail.get("sample"), n.detail.get("end_sample"))
            assert merged == len(n.detail.get("merged", []))
            if "event" in n.detail:
                e = dict(zip(EVENT_COLUMNS, events[ev], strict=True))
                assert e["id"] == n.detail["event"]
                for k in ("beat", "pitch", "strength", "on_grid", "piece"):
                    assert e[k] == n.detail.get(k), (m["id"], k)
            else:
                assert ev == -1


def test_preview_is_deterministic_and_embeds_every_map(song, tmp_path):
    p = write_preview(song / "pkg")
    assert p == song / "pkg" / "preview.html"
    first = p.read_bytes()
    assert write_preview(song / "pkg").read_bytes() == first
    page = first.decode("utf-8")
    data, script = _parts(page)
    _check_embedded(song / "pkg", data)
    assert data["page"]["audio_href"] == "audio.flac"
    assert "<title>Tier A song_34 · m2m preview</title>" in page
    # Self-contained: nothing fetched from the network.
    assert not re.search(r"""(src|href)=["']?(https?:)?//""", page)
    assert "@import" not in page and "http://" not in script and "https://" not in script
    assert len(first) < 400_000
    # Elsewhere, the audio is referenced relative to the page.
    other = write_preview(song / "pkg", tmp_path / "sub" / "p.html")
    assert _parts(other.read_text())[0]["page"]["audio_href"].endswith("pkg/audio.flac")


@pytest.mark.parametrize("name", ["example", "song_34", "song_tempo_change"])
def test_preview_of_golden_packages(name, tmp_path):
    """Packages without audio (and the example's core-only notes) still give a page."""
    page = render_page(FIXTURES / name / "package", tmp_path / "preview.html")
    data, _ = _parts(page)
    _check_embedded(FIXTURES / name / "package", data)
    assert data["page"]["audio_href"] is None
    assert render_page(FIXTURES / name / "package", tmp_path / "preview.html") == page


def test_preview_escapes_text_inside_the_script(song, tmp_path):
    shutil.copytree(song / "pkg", tmp_path / "pkg")
    m = read_json(tmp_path / "pkg" / "manifest.json")
    m["song"]["title"] = "</script><b>&@@SCRIPT@@"
    (tmp_path / "pkg" / "manifest.json").write_text(json.dumps(m))
    page = render_page(tmp_path / "pkg")
    assert page.count("</script>") == 2  # the data block's and the script's
    assert "<title>&lt;/script&gt;&lt;b&gt;&amp;@@SCRIPT@@ · m2m preview</title>" in page
    data, _ = _parts(page)
    assert data["manifest"]["song"]["title"] == "</script><b>&@@SCRIPT@@"


def test_cli_preview_and_export_preview(song, tmp_path, capsys):
    out = tmp_path / "pkg"
    args = ["export", str(song / "chart.json"), "--out", str(out)]
    assert main([*args, "--preview"]) == 0
    first = (out / "preview.html").read_bytes()
    assert main(args) == 0  # an existing preview is refreshed with the package
    assert (out / "preview.html").read_bytes() == first
    assert "preview:" in capsys.readouterr().out
    assert main(["preview", str(out), "--out", str(tmp_path / "p.html")]) == 0
    assert main(["preview", str(tmp_path / "nothing")]) == 1
    # The page is beside the package, not part of it: the reader still verifies every file.
    assert load_package(out).verify_files() == []


@needs_node
def test_preview_script_parses(song, tmp_path):
    _, script = _parts(write_preview(song / "pkg").read_text())
    (tmp_path / "page.js").write_text(script)
    r = subprocess.run([NODE, "--check", str(tmp_path / "page.js")], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def _harness(tmp_path: Path, html: Path, maps: list[str], audio: Path | None) -> dict:
    opts = {"html": str(html), "decoded": None, "channels": 0, "frames": 0, "maps": maps}
    if audio is not None:
        a = audio_io.load(audio)
        (a.pcm.astype(np.float32) / 32768.0).T.copy().tofile(tmp_path / "decoded.f32")
        opts.update(
            decoded=str(tmp_path / "decoded.f32"), channels=a.channels, frames=a.num_samples
        )
    (tmp_path / "opts.json").write_text(json.dumps(opts))
    r = subprocess.run(
        [NODE, str(HARNESS), str(tmp_path / "opts.json")],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert r.returncode == 0, r.stderr
    report = json.loads(r.stdout)
    assert report["errors"] == []
    return report


def _check_schedule(pkg: Path, map_id: str, got: dict) -> None:
    """Every click at its note's sample frame (accent where the page's data says), every hold
    tone from its start for its length, every release tick at its end: exact integers."""
    p = load_package(pkg)
    bm = p.load_map(map_id)
    sr = p.manifest["audio"]["sample_rate"]
    n = p.manifest["audio"]["num_samples"]
    starts, ends = note_spans(bm, sr)
    accents = note_accents(bm, p.song(), sr, starts)
    assert got["ctx_rate"] == sr

    def song_frame(row):
        f = row["when_frames"]
        assert abs(f - round(f)) < 1e-6  # on a sample frame
        return round(f) - got["start_frame"] + got["off_frames"]

    clicks = sorted((song_frame(c), c["accent"]) for c in got["clicks"])
    assert clicks == sorted(zip(starts, accents, strict=True))
    holds = sorted((song_frame(h), h["length"]) for h in got["holds"])
    want = sorted((s, min(e, n) - s) for s, e in zip(starts, ends, strict=True) if e is not None)
    assert holds == want
    releases = sorted(song_frame(r) for r in got["releases"])
    assert releases == sorted(e for e in ends if e is not None and e < n)
    mid = got.get("mid_hold")
    if mid:  # resumed inside a hold: the rest of its tone, from the frame playback starts
        (h,) = [x for x in mid["holds"] if x["offset_frames"] > 0]
        assert round(h["when_frames"]) == mid["start_frame"]
        assert h["offset_frames"] == pytest.approx(mid["off_frames"] - mid["note_start"], abs=1e-6)
        assert h["length"] == mid["note_end"] - mid["note_start"]


@needs_node
def test_preview_page_logic_in_node(song, tmp_path):
    """The page's script under node (stub DOM, fake Web Audio): every map selects, draws and
    inspects; decoded audio is verified against pcm_sha256 (either int16 scaling; a changed
    sample or a missing frame is caught); music and clicks are scheduled on exact frames.
    A browser's own decoding and output are not covered."""
    html = write_preview(song / "pkg")
    maps = ["bass.expert", "drums.hard", "drums.kick.hard", "full.expert"]
    rep = _harness(tmp_path, html, maps, song / "audio.flac")
    assert rep["initial_mode"] == "element" and rep["badge"] == "sync: approximate"
    assert set(rep["maps"]) == set(load_package(song / "pkg").map_ids())
    for mid, r in rep["maps"].items():
        assert r["drawn"] == 5, mid
        assert r["hover_ok"] is (True if r["notes"] else None), mid
    assert rep["element_scheduled"] > 0  # approximate clicks on the element's clock
    assert rep["after_keys"] == {"map": "full.easy", "clicks": False, "holds": True}
    s = rep["sync"]
    assert s["short_refused"] and s["mode"] == "buffer" and s["hash"] == "ok"
    assert s["scale_32767"] == {"ok": True, "scale": 32767}
    assert s["altered"]["ok"] is False
    assert s["badge"] == "sync: sample-accurate"
    assert not s["clicks_on"]  # the keys toggled clicks: loading audio keeps the user's choice
    for mid in maps:
        got = rep["schedule"][mid]
        assert len(got["music"]) == 1 and got["music"][0]["offset_frames"] == 0
        assert round(got["music"][0]["when_frames"]) == got["start_frame"]
        _check_schedule(song / "pkg", mid, got)


@needs_node
def test_preview_page_without_audio_in_node(tmp_path):
    """A package exported without audio: the page runs on the Web Audio clock alone, clicks
    still on exact frames (the example package: spec/example.chart.json)."""
    for name, maps in (("song_tempo_change", ["drums.expert", "bass.hard"]), ("example", [])):
        pkg = FIXTURES / name / "package"
        html = write_preview(pkg, tmp_path / name / "preview.html")
        if not maps:
            maps = load_package(pkg).map_ids()[:2]
        rep = _harness(tmp_path / name, html, maps, None)
        assert rep["initial_mode"] == "silent" and rep["badge"] == "no audio"
        for mid in maps:
            assert rep["schedule"][mid]["music"] == []
            _check_schedule(pkg, mid, rep["schedule"][mid])
