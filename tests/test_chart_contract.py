"""The chart format 1.0's requirements that live outside the validator (spec/FORMAT.md,
"Conformance"): readers verify the audio's PCM before use, `m2m validate` reads files with the
validator's rules, and FIELDS.md is what the schema generates."""

from __future__ import annotations

import numpy as np
import pytest
import soundfile as sf

from m2m import audio as audio_io
from m2m import schemadoc
from m2m.beatmap.export import ExportError, ExportOptions, export_package
from m2m.cli import main
from m2m.jsonio import read_json, write_json
from m2m.paths import repo_root

FIXTURE = repo_root() / "tests" / "fixtures" / "beatmap" / "song_34" / "chart.json"


def _song(root, pcm_seed: int):
    """The fixture chart beside synthesized audio; the chart's pcm_sha256 is seed 0's."""
    chart = read_json(FIXTURE)
    a = chart["audio"]
    n, ch, sr = int(a["num_samples"]), int(a["channels"]), int(a["sample_rate"])

    def pcm(seed):
        x = np.random.default_rng(seed).standard_normal((n, ch)) * 0.1
        return np.round(np.clip(x, -1, 1) * 32767).astype(np.int16)

    root.mkdir(parents=True)
    sf.write(str(root / a["canonical_file"]), pcm(pcm_seed), sr, format="FLAC", subtype="PCM_16")
    a["pcm_sha256"] = audio_io.pcm_sha256(pcm(0))
    write_json(root / "chart.json", chart)
    return root / "chart.json"


def test_export_refuses_audio_of_another_pcm(tmp_path):
    good = _song(tmp_path / "good", 0)
    export_package(good, tmp_path / "pkg_good", ExportOptions())
    bad = _song(tmp_path / "bad", 1)
    with pytest.raises(ExportError, match="pcm_sha256"):
        export_package(bad, tmp_path / "pkg_bad", ExportOptions())


def test_m2m_validate_reads_files_strictly(tmp_path, capsys):
    example = (repo_root() / "spec" / "example.chart.json").read_bytes()
    ok, bom = tmp_path / "ok.json", tmp_path / "bom.json"
    ok.write_bytes(example)
    bom.write_bytes(b"\xef\xbb\xbf" + example)
    assert main(["validate", str(ok)]) == 0
    assert main(["validate", str(ok), str(bom)]) == 1
    err = capsys.readouterr().err
    assert f"{bom}: J1 /: starts with a byte order mark" in err
    assert main(["validate", str(tmp_path / "missing.json")]) == 1
    assert "cannot read" in capsys.readouterr().err


def test_fields_reference_matches_the_schema(capsys):
    assert any(f[0] == "spec/FIELDS.md" for f in schemadoc.FILES)
    assert schemadoc.main([]) == 0, capsys.readouterr().err
