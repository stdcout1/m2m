#!/usr/bin/env bash
# workmux post_create hook: runs inside a new worktree before its agent starts.
# Safe to run by hand from a worktree root, and safe to run twice.
set -euo pipefail

here="${WM_WORKTREE_PATH:-$(pwd)}"
cd "$here"
root="${WM_PROJECT_ROOT:-$(git worktree list --porcelain | sed -n '1s/^worktree //p')}"

# shared/ is a real folder in the main checkout and a link to it in every worktree. workmux's
# files.symlink links it to whichever checkout `workmux add` ran in; point it at the main
# checkout instead, so removing an older worktree never breaks the chain.
mkdir -p "$root"/shared/{datasets,models,results,envs,cache}
if [ "$(pwd -P)" != "$(cd "$root" && pwd -P)" ] && { [ -L shared ] || [ ! -e shared ]; }; then
  ln -sfn "$root/shared" shared
fi

# Development shell (flake.nix + devenv.nix + .envrc). Allow this checkout's .envrc and build
# the shell now, so the agent starts with its own venv synced (uv sync runs on shell entry and
# installs this worktree's m2m, not the main checkout's).
if command -v direnv >/dev/null 2>&1; then
  direnv allow .
  if ! direnv exec . true >/dev/null; then
    echo "worktree_setup: building the dev shell failed; run 'direnv exec . true' here" >&2
    exit 0
  fi
  # Tier A is deterministic and shared by every worktree: generate it once if it is missing.
  # The lock keeps two worktrees created at the same time from writing it together.
  if [ ! -f "$root/shared/datasets/tier_a/index.json" ]; then
    echo "worktree_setup: generating the Tier A dataset in shared/datasets/tier_a"
    flock "$root/shared/datasets/.tier_a.lock" bash -c \
      "[ -f '$root/shared/datasets/tier_a/index.json' ] || direnv exec . m2m synth >/dev/null" \
      || echo "worktree_setup: m2m synth failed; run it by hand" >&2
  fi
else
  echo "worktree_setup: direnv not found; enter the shell with 'nix develop --no-pure-eval'" >&2
fi
