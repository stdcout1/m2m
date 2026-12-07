#!/usr/bin/env bash
# workmux post_create hook: runs inside a new worktree before its agent starts.
# Safe to run by hand and safe to run twice.
set -euo pipefail

main="${WM_PROJECT_ROOT:-}"

# shared/ lives in the main worktree and is linked into every other worktree.
if [ -n "$main" ]; then
  mkdir -p "$main"/shared/{datasets,models,results,envs,cache}
  if [ ! -e shared ] && [ "$(pwd -P)" != "$(cd "$main" && pwd -P)" ]; then
    ln -s "$main/shared" shared
  fi
else
  mkdir -p shared/{datasets,models,results,envs,cache}
fi

# Keep model downloads in the shared folder so each worktree does not fetch its own copy.
shared_dir="$(cd shared && pwd -P)"
cat > .env.m2m <<ENV
export M2M_SHARED="$shared_dir"
export HF_HOME="$shared_dir/models/huggingface"
export TORCH_HOME="$shared_dir/models/torch"
ENV

# Core environment. Phase 0 creates pyproject.toml; before that there is nothing to install.
if [ -f pyproject.toml ]; then
  if command -v uv >/dev/null 2>&1; then
    uv sync --quiet || echo "worktree_setup: uv sync failed; run it by hand" >&2
  else
    python3 -m venv .venv
    .venv/bin/pip install --quiet -e ".[dev]" || echo "worktree_setup: pip install failed; run it by hand" >&2
  fi
fi
