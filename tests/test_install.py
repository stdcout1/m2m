"""Running outside a checkout (track N): the paths' defaults, `m2m setup`'s plan and locks,
and `m2m backends --check` naming what a profile is missing."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

import pytest

from m2m import cli, envsetup, paths
from m2m.pipeline import load_profile

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def installed(tmp_path, monkeypatch):
    """The package as if installed (not in a checkout): no M2M_* overrides."""
    for var in ("M2M_SHARED", "M2M_WORK", "M2M_PROFILES", "M2M_REPO", "M2M_GIT_SHA"):
        monkeypatch.delenv(var, raising=False)
    from m2m import pipeline

    monkeypatch.setattr(paths, "in_checkout", lambda: False)
    monkeypatch.setattr(pipeline, "in_checkout", lambda: False)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    return tmp_path


def test_checkout_defaults_unchanged(monkeypatch):
    """In a checkout the defaults are what they always were: shared/, profiles/, ./work."""
    for var in ("M2M_SHARED", "M2M_WORK", "M2M_PROFILES", "M2M_REPO"):
        monkeypatch.delenv(var, raising=False)
    if not paths.in_checkout():
        pytest.skip("the package under test is installed, not a checkout's src/m2m")
    assert paths.shared_dir() == ROOT / "shared"
    assert paths.profiles_dir() == ROOT / "profiles"
    assert paths.default_work_dir() == Path("work")
    assert paths.spec_dir() == ROOT / "spec"


def test_installed_defaults(installed, monkeypatch):
    home = installed / "home"
    assert paths.shared_dir() == home / ".local" / "share" / "m2m"
    assert paths.default_work_dir() == home / ".local" / "share" / "m2m" / "work"
    monkeypatch.setenv("XDG_DATA_HOME", str(installed / "xdg"))
    assert paths.shared_dir() == installed / "xdg" / "m2m"
    monkeypatch.setenv("XDG_DATA_HOME", "relative/dir")  # XDG: ignored unless absolute
    assert paths.shared_dir() == home / ".local" / "share" / "m2m"
    monkeypatch.setenv("M2M_SHARED", str(installed / "s"))
    assert paths.shared_dir() == installed / "s"
    assert paths.default_work_dir() == installed / "s" / "work"
    monkeypatch.setenv("M2M_WORK", str(installed / "w"))
    assert paths.default_work_dir() == installed / "w"
    assert paths.profiles_dir() == paths.PACKAGE_DIR / "profiles"


def test_git_sha_outside_a_checkout(installed, monkeypatch):
    from m2m import pipeline

    pipeline.git_sha.cache_clear()
    try:
        assert pipeline.git_sha() == "unknown"
        pipeline.git_sha.cache_clear()
        monkeypatch.setenv("M2M_GIT_SHA", "abc1234")
        assert pipeline.git_sha() == "abc1234"
    finally:
        pipeline.git_sha.cache_clear()


def test_wheel_ships_profiles_and_spec():
    """pyproject.toml puts profiles/ and the spec's validator into the wheel, under the
    paths m2m.paths reads outside a checkout."""
    import tomllib

    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text())
    forced = pyproject["tool"]["hatch"]["build"]["targets"]["wheel"]["force-include"]
    assert forced["profiles"] == "m2m/profiles"
    for name in ("FORMAT.md", "canonical-chart.schema.json", "validate_chart.py"):
        assert forced[f"spec/{name}"] == f"m2m/spec/{name}"
    assert pyproject["project"]["license"] == "MIT"


def test_locks_pin_every_wheel_by_hash():
    for env in envsetup.ENVS.values():
        text = env.lock.read_text()
        pins = re.findall(r"^([A-Za-z0-9_.-]+)==(\S+) \\$", text, re.M)
        assert pins and len(pins) == env.lock_count(), env.name
        blocks = text.strip().split("\n" + pins[1][0] + "==")[0]
        assert "--hash=sha256:" in blocks
        for block in re.split(r"\n(?=\S)", text.strip()):
            assert re.search(r"--hash=sha256:[0-9a-f]{64}", block), block.splitlines()[0]
        assert "diffq" not in dict(pins), "diffq has no wheel"
    torch = dict(re.findall(r"^(torch)==(\S+) ", envsetup.ENVS["beat_this"].lock.read_text(), re.M))
    assert torch["torch"] == "2.11.0+cpu"


def test_default_profile_needs():
    need = envsetup.needs(["default"])
    assert set(need.envs) == {"audio-separator", "beat_this", "adtof", "basic_pitch", "crepe"}
    assert not need.unsupported
    paths_needed = {w.path for ws in need.weights.values() for w in ws}
    assert "models/audio-separator/BS-Roformer-SW.ckpt" in paths_needed
    assert "models/beat_this/final0.ckpt" in paths_needed
    for ws in need.weights.values():
        for w in ws:
            assert re.fullmatch(r"[0-9a-f]{64}", w.sha256) and w.size > 0 and w.license
    # a core-only profile: nothing to set up, and no pitch tracker (no vocal stem to track)
    assert envsetup.needs(["dsp_only"], pitch="off").envs == {}
    assert envsetup.needs(["dsp_only"]).envs == {}
    assert set(envsetup.needs(["no_separation"]).envs) == {"beat_this", "adtof"}
    assert "crepe" in envsetup.needs(["dsp_only"], pitch="crepe").envs
    assert "crepe" in envsetup.needs(["dsp_only", "default"]).envs
    # pYIN runs in Basic Pitch's environment
    assert set(envsetup.needs(["dsp_only"], pitch="pyin").envs) == {"basic_pitch"}


def test_recorded_weights_match_the_backends():
    """The setup's records repeat the backends' own (they are not imported, so a stage's
    cache key never depends on this module)."""
    from m2m.backends import events_adtof, stems_audio_separator, tempo_beat_this

    assert (
        envsetup.BACKEND_WEIGHTS["stems.bs_roformer_sw"][0].sha256
        == stems_audio_separator.BSRoformerSW.info.weights_sha256
    )
    bt = envsetup.BACKEND_WEIGHTS["tempo.beat_this"][0]
    assert bt.sha256 == tempo_beat_this.CHECKPOINT_SHA256["final0"]
    assert bt.url == tempo_beat_this.CHECKPOINT_URL.format(name="final0")
    assert envsetup.ENVS["adtof"].weights[0].sha256 == events_adtof.WEIGHTS_SHA256
    assert "85c192e" in events_adtof.__doc__ and envsetup.ADTOF_COMMIT.startswith("85c192e")


def test_problems_and_weights_from(tmp_path, monkeypatch):
    """backends --check lists what is missing; setup takes a weight from another shared
    directory by hard link, after checking its SHA-256."""
    shared, other = tmp_path / "shared", tmp_path / "other"
    monkeypatch.setenv("M2M_SHARED", str(shared))
    blob = b"weights" * 100
    w = envsetup.Weight(
        label="test weight",
        path="models/test/w.bin",
        size=len(blob),
        sha256=hashlib.sha256(blob).hexdigest(),
        license="MIT",
        source="a test",
    )
    need = envsetup.Need(envs={"beat_this": ["tempo.beat_this"]}, weights={"tempo.x": [w]})
    assert envsetup.problems(need) == [
        "envs/beat_this: missing (for tempo.beat_this)",
        "models/test/w.bin: missing (test weight, for tempo.x)",
    ]
    (other / "models" / "test").mkdir(parents=True)
    (other / "models" / "test" / "w.bin").write_bytes(blob)
    lines = []
    envsetup.fetch_weights(envsetup.Need(weights={"tempo.x": [w]}), other, lines.append)
    assert lines == [f"models/test/w.bin: linked from {other / 'models/test/w.bin'}"]
    assert (shared / w.path).stat().st_ino == (other / w.path).stat().st_ino
    assert envsetup.weight_state(w, verify=True) == "present"
    (shared / w.path).unlink()
    (shared / w.path).write_bytes(blob[:-1] + b"X")
    assert envsetup.weight_state(w, verify=True) == "mismatch"
    with pytest.raises(envsetup.SetupError, match="SHA-256"):
        envsetup._verify(w)


def test_backends_check_names_what_is_missing(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("M2M_SHARED", str(tmp_path / "shared"))
    assert cli.main(["backends", "--check", "--profile", "dsp_only", "--pitch", "off"]) == 0
    assert cli.main(["backends", "--check"]) == 1
    err = capsys.readouterr().err
    assert "envs/audio-separator: missing (for stems.bs_roformer_sw)" in err
    assert "models/beat_this/final0.ckpt: missing" in err
    assert "run: m2m setup --profile default" in err


def test_setup_dry_run_changes_nothing(tmp_path, monkeypatch, capsys):
    import platform

    if (platform.system(), platform.machine()) != ("Linux", "x86_64"):
        pytest.skip("the locks are for x86_64 Linux")
    shared = tmp_path / "shared"
    monkeypatch.setenv("M2M_SHARED", str(shared))
    monkeypatch.setattr(envsetup, "_would_download", lambda env, py: None)
    assert cli.main(["setup", "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "envs/audio-separator: to create" in out
    assert "CC-BY-NC-SA-4.0" in out and "699 MB" in out
    assert re.search(r"to download: up to [\d,]+ MB of wheels .* and 784 MB of weights", out)
    assert not shared.exists()


def test_unknown_environment_is_refused(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("M2M_SHARED", str(tmp_path / "shared"))
    monkeypatch.setattr(envsetup, "check_platform", lambda: None)
    assert cli.main(["setup", "--profile", "dsp_only", "--pitch", "off", "--envs", "nope"]) == 2
    assert "unknown environments ['nope']" in capsys.readouterr().err


def test_missing_environments_agree_with_setup(tmp_path, monkeypatch):
    """`m2m run`'s check and `m2m setup` name the same environments for every profile they
    both know."""
    monkeypatch.setenv("M2M_SHARED", str(tmp_path / "shared"))
    for var in ("M2M_BEAT_THIS_PYTHON", "M2M_AUDIO_SEPARATOR_PYTHON"):
        monkeypatch.delenv(var, raising=False)
    for name in ("default", "split", "no_separation", "permissive_only", "dsp_only"):
        run_envs = {
            e.removeprefix("shared/envs/")
            for e, _, _ in cli.missing_environments(load_profile(name))
        }
        assert run_envs == set(envsetup.needs([name], pitch="off").envs), name


def test_run_refuses_a_missing_song_or_profile(tmp_path, capsys):
    """Exit 2 and one line, before any work, for a song or a profile that does not exist."""
    song = tmp_path / "song.mp3"
    argv = ["run", str(song), "--out", str(tmp_path / "o"), "--work", str(tmp_path / "w")]
    assert cli.main(argv) == 2
    assert capsys.readouterr().err == f"run: no such file: {song}\n"
    song.write_bytes(b"")
    assert cli.main([*argv, "--profile", "no_such_profile"]) == 2
    assert "run: no profile 'no_such_profile'" in capsys.readouterr().err
    assert not (tmp_path / "w").exists()


def test_code_hash_order_is_the_checkouts_and_install_independent(tmp_path, monkeypatch):
    """Backend code hashes concatenate files in package order: in a checkout that is the sorted
    order of their absolute paths (so no cache key moved), and it does not depend on where the
    files are installed or on which of their paths are symbolic links."""
    import m2m
    from m2m.stages import REGISTRY, load_backends, package_order

    load_backends()
    seen = 0
    from_source = paths.PACKAGE_DIR.parent.name == "src"  # an installed package sorts otherwise
    for backends in REGISTRY.values():
        for cls in backends.values():
            try:
                files = cls().code_files()
            except Exception:  # needs parameters or an environment to construct
                continue
            assert package_order(files) == sorted(files) or not from_source, cls
            seen += 1
    assert seen > 20

    # An installed package: the venv's modules are links into the package's store path, and a
    # runner's path is resolved. Ordered by absolute path, the store hashes would decide.
    pkg = tmp_path / "b-store" / "m2m"
    venv = tmp_path / "a-venv" / "m2m"
    (pkg / "envs").mkdir(parents=True)
    venv.mkdir(parents=True)
    for name in ("__init__.py", "audio.py", "envs/runner.py", "timebase.py"):
        (pkg / name).write_text(name)
    for name in ("__init__.py", "audio.py", "timebase.py"):
        (venv / name).symlink_to(pkg / name)
    mixed = [venv / "audio.py", venv / "timebase.py", pkg / "envs" / "runner.py"]
    assert sorted(mixed) == mixed  # by absolute path: the runner last
    monkeypatch.setattr(m2m, "__file__", str(venv / "__init__.py"))
    order = [p.resolve().relative_to(pkg).as_posix() for p in package_order(mixed)]
    assert order == ["audio.py", "envs/runner.py", "timebase.py"]  # the checkout's order
