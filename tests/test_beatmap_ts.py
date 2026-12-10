"""The TypeScript reference reader (docs/formats/m2m-beatmap/reference/typescript/) passes the
m2m-beatmap conformance cases: runs its `node --test` suite when Node with TypeScript type
stripping is installed (22.6 or later), and skips otherwise. Node is not in the dev shell."""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TS_DIR = ROOT / "docs" / "formats" / "m2m-beatmap" / "reference" / "typescript"


def _node_command() -> list[str]:
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    out = subprocess.run([node, "--version"], capture_output=True, text=True, check=True).stdout
    m = re.match(r"v(\d+)\.(\d+)", out.strip())
    if m is None:
        pytest.skip(f"unrecognised node version {out.strip()!r}")
    version = (int(m[1]), int(m[2]))
    if version < (22, 6):
        pytest.skip(f"node {out.strip()} cannot run .ts files (needs 22.6 or later)")
    # Type stripping is on by default from 22.18 and 23.6; before that it takes a flag.
    flagged = version < (22, 18) or (23, 0) <= version < (23, 6)
    return [node, *(["--experimental-strip-types"] if flagged else [])]


def test_typescript_reader_passes_conformance():
    cmd = [*_node_command(), "--test", "--test-reporter=spec", "conformance.test.ts"]
    proc = subprocess.run(cmd, cwd=TS_DIR, capture_output=True, text=True, timeout=300)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert re.search(r"^ℹ fail 0$", proc.stdout, re.M), proc.stdout
