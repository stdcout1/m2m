#!/usr/bin/env bash
# Checks that must pass before a branch is merged (workmux pre_merge) and before any
# work is called done. Phase 0 extends this as the code base grows.
set -euo pipefail
cd "$(dirname "$0")/.."

py=python3
[ -x .venv/bin/python ] && py=.venv/bin/python
ruff_cmd=()
if [ -x .venv/bin/ruff ]; then ruff_cmd=(.venv/bin/ruff)
elif command -v ruff >/dev/null 2>&1; then ruff_cmd=(ruff)
fi

# The shared contract changes only on the main branch (handoff.md, "Parallel work").
target="${WM_TARGET_BRANCH:-main}"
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
"$py" spec/validate_chart.py --snap-tolerance-ms 12 spec/example.chart.json

if [ ${#ruff_cmd[@]} -gt 0 ]; then
  echo "== lint"
  "${ruff_cmd[@]}" check .
  "${ruff_cmd[@]}" format --check .
else
  echo "== lint skipped (ruff not installed)"
fi

if "$py" -c "import pytest" >/dev/null 2>&1; then
  echo "== tests"
  "$py" -m pytest -q spec
  [ -d tests ] && "$py" -m pytest -q tests
else
  echo "== tests skipped (pytest not installed)"
fi

echo "all checks passed"
