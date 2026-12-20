#!/usr/bin/env bash
# Run from the main checkout in Herdr. DRY_RUN=1 needs only Git.
set -euo pipefail
cd -P "$(dirname "$0")/.."

tracks=(T-tempo-sync S-separation-timing E-events R-structure C-selection-and-e2e)
if [ $# -gt 0 ]; then tracks=("$@"); fi
dry_run=${DRY_RUN:-0}

fail() { echo "launch_tracks: $*" >&2; exit 1; }

# Each brief must be a regular file here and on main, where the new worktrees start.
branches=()
for track in "${tracks[@]}"; do
  [[ $track =~ ^[A-Z]+(-[a-z0-9]+)+$ ]] || fail "invalid track: $track"
  brief="tracks/$track.md"
  [[ -f $brief && ! -L $brief && $(git ls-tree main -- "$brief") == 100* ]] ||
    fail "no such brief: $brief"
  branch="track-$(printf '%s' "$track" | tr '[:upper:]' '[:lower:]')"
  [[ " ${branches[*]-} " != *" $branch "* ]] || fail "duplicate track: $track"
  if [[ $dry_run != 1 ]]; then
    [[ ! -e .worktrees/$branch && ! -L .worktrees/$branch ]] || fail "path occupied: .worktrees/$branch"
    if git show-ref --verify --quiet "refs/heads/$branch"; then
      fail "branch already exists: $branch"
    fi
  fi
  branches+=("$branch")
done

if [[ $dry_run != 1 ]]; then
  [[ ! -L .worktrees && ( ! -e .worktrees || -d .worktrees ) ]] || fail 'unsafe .worktrees path'
  [[ ${HERDR_ENV:-} == 1 ]] || fail 'run inside Herdr or use DRY_RUN=1'
  command -v herdr >/dev/null || fail 'herdr not found on PATH'
fi

run() {
  if [[ $dry_run == 1 ]]; then
    printf '%q ' "$@"
    printf '\n'
  else
    "$@"
  fi
}

for i in "${!tracks[@]}"; do
  branch=${branches[i]}
  tree="$PWD/.worktrees/$branch"
  echo "launching $branch"
  run git worktree add -b "$branch" "$tree" main
  run "$tree/scripts/worktree_setup.sh"
  run herdr worktree open --cwd "$PWD" --path "$tree" --label "m2m-$branch" --no-focus
  echo "Start your agent in $tree with tracks/_COMMON.md and tracks/${tracks[i]}.md"
done
