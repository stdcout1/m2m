#!/usr/bin/env bash
# Track V (detect): redo every number on the constructed set for one truth version, with one
# command.
#
#   scripts/track_v/detect/construct.sh REF [STEP...]
#
# REF is a commit of track-v-truth (the truth version to use). The STEPs, by default all of
# them in this order:
#   merge      git merge --no-edit REF (nothing when REF is already merged), then
#              scripts/check.sh, which must exit 0
#   build      python -m m2m.tier_b_vocal_construct build into
#              shared/cache/track_v/detect/tier_b_vocal_construct_<v> (<v>: the builder's version
#              without dots; kept when it exists at that version), then the calibration view
#              calib_construct_<v> (calib_view.py: the calibration group's true vocal stems).
#              With DATA=<dataset> set, that dataset is used as it is (<v> from its index) and
#              only the view is made.
#   calibrate  m2m calibrate events.<key> --dataset <view> for each key in KEYS
#   commit     commit the calibration files of KEYS when they changed
#   bench      a detached checkout of HEAD (under BENCH_ROOT); bench.sh construct,
#              construct_tempo and construct_voice for each profile in PROFILES and, with
#              SEP=1 (once the truth sub-agent's separated stems are complete), construct_sep on
#              the evaluation group's cases; variants vocal_<name>+construct<v>[_voice]+<oracle|sep>
#   score      per run: all songs and the evaluation group's, and with batch 2 (cases *_vs) each
#              batch's evaluation songs; each as measured and, where calibration songs were
#              run, with each variant's bias removed as measured on them; ci and BENCHMARK.md
#              rule 2 (rank: p95 tight, then F1 tight at 10 ms); cost per audio minute. Into
#              shared/cache/track_v/detect/construct_<v>_<sha>/.
#   landmarks  landmarks.py on the true vocal stems: each key of KEYS, bp_attack (the shipped
#              split's vocal timing) and bp_frame (Basic Pitch's own frame times: the raw times
#              the refiners start from) against every landmark, shift from the calibration
#              group, errors on the evaluation group; into the same directory.
#
# RUNS (default "construct construct_tempo construct_voice"; may be empty) chooses the true-stem
# runs of the bench step.
# TAG (default construct<v>) names the runs (variants vocal_<name>+<TAG>...): give a new TAG when
# the same truth version is benched on another set of songs, so kept charts are not overwritten.
#
# The tree must be clean for merge, calibrate and bench (no tracked edits while a bench runs).
set -euo pipefail

main() {  # read whole before it runs: editing this file mid-run is safe
here="$(cd "$(dirname "$0")/../../.." && pwd)"
cd "$here"
shared="$(cd "$here/shared" && pwd -P)"
cache="$shared/cache/track_v/detect"
ref="${1:?usage: construct.sh REF [STEP...]}"
shift
steps=("$@")
if [ ${#steps[@]} -eq 0 ]; then steps=(merge build calibrate commit bench score landmarks); fi
keys="${KEYS:-vocal_bp_periodic vocal_bp_periodic_broad vocal_voicing vocal_bp_vop}"
profiles="${PROFILES:-split split_vocal_periodic split_vocal_periodic_broad split_vocal_voicing split_vocal_vop}"
bench_root="${BENCH_ROOT:-${TMPDIR:-/tmp}}"
pre=()
if [ -z "${DEVENV_ROOT:-}" ]; then pre=(direnv exec "$here"); fi
py() { "${pre[@]}" python "$@"; }

clean() {
  if ! git diff --quiet || ! git diff --cached --quiet; then
    echo "construct.sh: tracked changes in $here; commit them first" >&2
    exit 1
  fi
}

for step in "${steps[@]}"; do
  echo "== construct.sh $step ($(date -u +%FT%TZ))"
  case "$step" in
    merge)
      clean
      if git merge-base --is-ancestor "$ref" HEAD; then
        echo "$ref is already merged"
      else
        git merge --no-edit "$ref"
        if scripts/check.sh > "$cache/check_$(git rev-parse --short HEAD).log" 2>&1; then
          echo "check.sh: exit 0"
        else
          echo "check.sh failed: $cache/check_$(git rev-parse --short HEAD).log" >&2
          exit 1
        fi
      fi
      ;;
    build | calibrate | commit | bench | score | landmarks)
      if [ -n "${DATA:-}" ]; then
        data="$(cd "$DATA" && pwd -P)"
        v="$(py -c 'import json,sys; print(json.load(open(sys.argv[1]))["generator_version"])' \
          "$data/index.json" | tail -n 1)"
      else
        v="$(py -c 'import m2m.tier_b_vocal_construct as t; print(t.BUILDER_VERSION)' | tail -n 1)"
        data="$cache/tier_b_vocal_construct_${v//./}"
      fi
      vv="${v//./}"
      tag="${TAG:-construct$vv}"
      view="$cache/calib_construct_$vv"
      ;;&
    build)
      if [ -n "${DATA:-}" ]; then
        echo "using $data ($v)"
      elif [ -e "$data/index.json" ]; then
        got="$(py -c 'import json,sys; print(json.load(open(sys.argv[1]))["generator_version"])' \
          "$data/index.json" | tail -n 1)"
        if [ "$got" != "$v" ]; then echo "$data holds $got, not $v" >&2; exit 1; fi
        echo "kept $data ($got)"
      else
        py -m m2m.tier_b_vocal_construct build "$data"
      fi
      rm -rf "$view"
      py scripts/track_v/detect/calib_view.py "$data" "$view"
      ;;
    calibrate)
      clean
      cases="$(py -c 'import json,sys; print(",".join(i["case"] for i in json.load(open(sys.argv[1]))["items"]))' \
        "$view/index.json" | tail -n 1)"
      for k in $keys; do
        "${pre[@]}" m2m calibrate "events.$k" --dataset "$view" --cases "$cases"
      done
      ;;
    commit)
      files=()
      for k in $keys; do files+=("src/m2m/calibration/events.$k.json"); done
      git add "${files[@]}"
      if git diff --cached --quiet; then
        echo "calibration unchanged"
      else
        git commit -q -m "Track V detect: calibration on tier_b_vocal_construct@$v's calibration group

Keys: $keys. Measured by scripts/track_v/detect/construct.sh $ref calibrate.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
        git log --oneline -1
      fi
      ;;
    bench)
      clean
      sha="$(git rev-parse --short HEAD)"
      tree="$bench_root/m2m_benchtree_$sha"
      if [ ! -e "$tree" ]; then git worktree add --detach "$tree" "$sha"; fi
      rm -f "$cache/STOP"
      export BENCH_TREE="$tree" CONSTRUCT="$data"
      for run in ${RUNS-construct construct_tempo construct_voice}; do
        case "$run" in
          construct) sfx="$tag+oracle_stems" ;;
          construct_tempo) sfx="$tag+oracle_tempo_stems" ;;
          construct_voice) sfx="${tag}_voice+oracle_tempo_stems" ;;
          *) echo "unknown run $run" >&2; exit 2 ;;
        esac
        # shellcheck disable=SC2086
        SUFFIX="$sfx" scripts/track_v/detect/bench.sh "$run" $profiles
      done
      if [ "${SEP:-0}" = 1 ]; then
        eval_cases="$(py -c 'import json,sys; print(",".join(json.load(open(sys.argv[1]))["groups"]["evaluation"]["cases"]))' \
          "$data/index.json" | tail -n 1)"
        # shellcheck disable=SC2086
        CASES="$eval_cases" SUFFIX="$tag+sep" scripts/track_v/detect/bench.sh construct_sep $profiles
      else
        echo "construct_sep skipped (SEP=1 once the separated stems are complete)"
      fi
      ;;
    score)
      sha="$(git rev-parse --short HEAD)"
      out="$cache/construct_${vv}_$sha"
      mkdir -p "$out"
      # shellcheck disable=SC2086
      py scripts/track_v/detect/construct_score.py --dataset "$data" --sha "$sha" --out "$out" \
        --suffixes "$tag+oracle_stems,$tag+oracle_tempo_stems,${tag}_voice+oracle_tempo_stems,$tag+sep" \
        --profiles "${profiles// /,}" --work "$cache/work_construct_stems"
      echo "scores: $out"
      ;;
    landmarks)
      sha="$(git rev-parse --short HEAD)"
      out="$cache/construct_${vv}_$sha"
      mkdir -p "$out"
      # shellcheck disable=SC2086
      py -u scripts/track_v/detect/landmarks.py $keys bp_attack bp_frame --dataset "$data" \
        --score-group evaluation > "$out/landmarks_evaluation.txt"
      echo "landmarks: $out/landmarks_evaluation.txt (code at $sha)"
      ;;
    *)
      echo "unknown step $step" >&2
      exit 2
      ;;
  esac
done
}

main "$@"
