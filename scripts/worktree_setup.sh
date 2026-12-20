#!/usr/bin/env bash
set -euo pipefail
cd -P "$(dirname "$0")/.."
IFS= read -r -d '' first < <(git worktree list --porcelain -z)
root=${first#worktree }

if [[ ! . -ef $root && -e shared && ! -L shared ]]; then
  echo "worktree_setup: refusing to replace $PWD/shared" >&2
  exit 1
fi
mkdir -p "$root"/shared/{datasets,models,results,envs,cache}
if [[ ! . -ef $root ]]; then
  ln -sfn "$root/shared" shared
fi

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
