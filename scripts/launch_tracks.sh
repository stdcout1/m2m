#!/usr/bin/env bash
# Start the parallel tracks: one git worktree, one tmux window and one agent per track,
# each given its brief from tracks/. Run from the main worktree, inside tmux, after
# Phase 0 is committed on main.
#
#   scripts/launch_tracks.sh                 # all five tracks
#   scripts/launch_tracks.sh T-tempo-sync    # only the named ones
#   DRY_RUN=1 scripts/launch_tracks.sh       # show what workmux would do
#
# Flags were checked against the workmux 0.1.286 source (2026-12-01) but not run
# against your installed version: -b opens the window in the background, -P passes a
# prompt file to the agent, --base sets the branch point.
set -euo pipefail
cd "$(dirname "$0")/.."

tracks=(T-tempo-sync S-separation-timing E-events R-structure C-selection-and-e2e)
if [ $# -gt 0 ]; then tracks=("$@"); fi

mkdir -p shared/{datasets,models,results,envs,cache}

extra=()
[ "${DRY_RUN:-0}" = "1" ] && extra+=(--dry-run)

for track in "${tracks[@]}"; do
  brief="tracks/$track.md"
  [ -f "$brief" ] || { echo "no such brief: $brief" >&2; exit 1; }
  branch="track-$(printf '%s' "$track" | tr '[:upper:]' '[:lower:]')"
  echo "launching $branch"
  # ${extra[@]+...} keeps this working under "set -u" on the bash 3.2 that ships with macOS
  workmux add "$branch" --base main -b -P "$brief" ${extra[@]+"${extra[@]}"}
done

echo "watch them with: workmux dashboard   (or: workmux list)"
