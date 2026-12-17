"""Where things live. Environment variables override every default.

The defaults depend on where the package runs from:
- a checkout (src/m2m in a clone, the dev shell's editable install): the checkout's profiles/
  and shared/ (in a worktree, a link to the main checkout's), and work directories in ./work;
- an installed package (the Nix package, a wheel): the profiles shipped inside the package,
  the shared directory $XDG_DATA_HOME/m2m (~/.local/share/m2m), and work directories under it.

| Variable | Overrides |
|---|---|
| M2M_SHARED | the shared directory: backend environments, weights, caches, datasets, results |
| M2M_WORK | the per-song work directories (`m2m run --work`) |
| M2M_PROFILES | the profiles directory |
| M2M_CALIBRATION | the measured timing biases (default: the package's own) |
| M2M_REPO | the checkout (and treats the package as running from it) |
"""

from __future__ import annotations

import os
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent


def in_checkout() -> bool:
    """True when the package runs from a checkout's src/m2m, or M2M_REPO names one."""
    if os.environ.get("M2M_REPO"):
        return True
    return (
        PACKAGE_DIR.parent.name == "src" and (PACKAGE_DIR.parents[1] / "pyproject.toml").is_file()
    )


def repo_root() -> Path:
    """The checkout this package was installed from (editable install): src/m2m -> repo."""
    if env := os.environ.get("M2M_REPO"):
        return Path(env)
    return PACKAGE_DIR.parents[1]


def user_data_dir() -> Path:
    """$XDG_DATA_HOME/m2m, or ~/.local/share/m2m (the XDG default, also for a relative value)."""
    base = os.environ.get("XDG_DATA_HOME", "")
    root = Path(base) if os.path.isabs(base) else Path.home() / ".local" / "share"
    return root / "m2m"


def shared_dir() -> Path:
    """Datasets, weights, backend environments, caches and results (handoff, Phase 0 step 1)."""
    if env := os.environ.get("M2M_SHARED"):
        return Path(env)
    if in_checkout():
        return repo_root() / "shared"
    return user_data_dir()


def profiles_dir() -> Path:
    if env := os.environ.get("M2M_PROFILES"):
        return Path(env)
    if in_checkout():
        return repo_root() / "profiles"
    return PACKAGE_DIR / "profiles"


def spec_dir() -> Path:
    """The chart contract: FORMAT.md, its schema, example and reference validator."""
    if in_checkout():
        return repo_root() / "spec"
    return PACKAGE_DIR / "spec"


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
    if env := os.environ.get("M2M_WORK"):
        return Path(env)
    if in_checkout():
        return Path("work")
    return shared_dir() / "work"
