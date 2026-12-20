#!/usr/bin/env bash
# Run this worktree's copy, even when the caller has another checkout's shell active.
set -euo pipefail
cd -P "$(dirname "$0")/.."
IFS= read -r -d '' first < <(git worktree list --porcelain -z)
root=${first#worktree }

# Link directly to the primary checkout so removing another worktree cannot break shared/.
if [[ ! . -ef $root && -e shared && ! -L shared ]]; then
  echo "worktree_setup: refusing to replace $PWD/shared" >&2
  exit 1
fi
mkdir -p "$root"/shared/{datasets,models,results,envs,cache}
if [[ ! . -ef $root ]]; then
  ln -sfn "$root/shared" shared
fi

# Shell entry syncs this checkout's venv without granting direnv permission.
nix develop --accept-flake-config --no-pure-eval -c bash -eu <<'SHELL'
[[ $VIRTUAL_ENV -ef .devenv/state/venv ]] || { echo "worktree_setup: wrong venv" >&2; exit 1; }
index=shared/datasets/tier_a/index.json
if [[ -f $index ]]; then exit 0; fi
exec 9>shared/datasets/.tier_a.lock
flock 9
if [[ ! -f $index ]]; then
  echo "worktree_setup: generating Tier A in shared/datasets/tier_a"
  m2m synth >/dev/null
fi
SHELL
