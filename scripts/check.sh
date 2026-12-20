#!/usr/bin/env bash
# Run explicitly in the candidate worktree before merging.
set -euo pipefail
cd "$(dirname "$0")/.."
here="$(pwd -P)"

# An inherited dev shell may have a different worktree's m2m installed.
devenv_root="$(cd "${DEVENV_ROOT:-/nonexistent}" 2>/dev/null && pwd -P || true)"
if [ "$devenv_root" != "$here" ] && [ -z "${M2M_CHECK_REEXEC:-}" ] && [ -f .envrc ] \
   && command -v direnv >/dev/null 2>&1; then
  export M2M_CHECK_REEXEC=1
  exec direnv exec "$here" bash "$here/scripts/check.sh" "$@"
fi
if [ -n "${DEVENV_ROOT:-}" ] && [ "$devenv_root" != "$here" ]; then
  echo "Run 'nix develop --accept-flake-config --no-pure-eval -c scripts/check.sh' in $here" >&2
  exit 1
fi

py=python3
ruff_cmd=()
if command -v ruff >/dev/null 2>&1; then ruff_cmd=(ruff); fi

# The shared contract changes only on the main branch (handoff.md, "Parallel work").
target=main
branch="$(git rev-parse --abbrev-ref HEAD 2>/dev/null || true)"
if [ -n "$branch" ] && [ "$branch" != "$target" ] && [ "$branch" != "HEAD" ] \
   && git rev-parse --verify -q "$target" >/dev/null 2>&1; then
  echo "== contract unchanged against $target"
  if ! git diff --quiet "$target"...HEAD -- spec bench/BENCHMARK.md bench/result.schema.json; then
    echo "This branch changed the shared contract:" >&2
    git diff --stat "$target"...HEAD -- spec bench/BENCHMARK.md bench/result.schema.json >&2
    echo "Contract changes are made on $target by the coordinator. Revert them here." >&2
    exit 1
  fi
fi

echo "== format contract"
"$py" spec/validate_chart.py --strict --snap-tolerance-ms 12 spec/example.chart.json

if [ ${#ruff_cmd[@]} -gt 0 ]; then
  echo "== lint"
  "${ruff_cmd[@]}" check .
  "${ruff_cmd[@]}" format --check .
else
  echo "== lint skipped (ruff not installed)"
fi

# Every timing backend has a bias measured for its current version (AGENT.md, invariant 5).
echo "== calibration"
"$py" -m m2m.cli backends --check

# spec/ pins the contract; tests/ covers the package, including the Phase 0 exit test
# (a Tier A MP3 runs end to end, validates, repeats byte for byte, and benches).
echo "== tests"
"$py" -m pytest -q spec tests

echo "all checks passed"
