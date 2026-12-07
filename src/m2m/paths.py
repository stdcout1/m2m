"""Where things live. Environment variables override every default."""

from __future__ import annotations

import os
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent


def repo_root() -> Path:
    """The checkout this package was installed from (editable install): src/m2m -> repo."""
    if env := os.environ.get("M2M_REPO"):
        return Path(env)
    return PACKAGE_DIR.parents[1]


def shared_dir() -> Path:
    """Datasets, weights, backend environments, caches and results (handoff, Phase 0 step 1)."""
    if env := os.environ.get("M2M_SHARED"):
        return Path(env)
    return repo_root() / "shared"


def profiles_dir() -> Path:
    return Path(os.environ.get("M2M_PROFILES", repo_root() / "profiles"))


def results_dir() -> Path:
    return shared_dir() / "results"


def datasets_dir() -> Path:
    return shared_dir() / "datasets"


def tier_a_dir() -> Path:
    return datasets_dir() / "tier_a"


def calibration_dir() -> Path:
    """Measured backend biases, versioned with the code."""
    return Path(os.environ.get("M2M_CALIBRATION", PACKAGE_DIR / "calibration"))


def default_work_dir() -> Path:
    return Path(os.environ.get("M2M_WORK", "work"))
