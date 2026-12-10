#!/usr/bin/env bash
# Track V (detect): benchmark vocal-timing profiles on one dataset with one command.
#
#   scripts/track_v/detect/bench.sh DATASET PROFILE...
#
# A profile's variant is vocal_<name>+<suffix>, <name> the profile's name without its
# `split_vocal_` prefix (`split` itself: vocal_split, the baseline run here). DATASET is one of:
#   rwc        tier_b_rwc_p_split, separated stems (reused), tempo detected; suffix rwcp+sep
#   proxy      vocal_proxy, true stems and tempo (--oracle tempo,stems); suffix proxy+oracle_stems
#   proxy_sep  vocal_proxy's mix cases, separated, tempo detected; suffix proxy+sep
#   tier_a     Tier A (the gate's run: separated stems reused from SPLIT's, tempo detected);
#              suffix tiera+sep; tier_a_struct likewise, suffix struct+sep
#   The construct cases read $CONSTRUCT, default $cache/tier_b_vocal_construct_020 (my own build
#   of tier_b_vocal_construct@0.2.0, vocal_ref 0.2.0; the audio is the shared copy's).
#   construct          tier_b_vocal_construct, flac items, true stems, tempo detected (--oracle
#                      stems); suffix construct+oracle_stems
#   construct_tempo    the same with true tempo too (--oracle tempo,stems);
#                      suffix construct+oracle_tempo_stems
#   construct_voice    its voice items (the vocal alone), --oracle tempo,stems (the oracle gives
#                      the case's stems: the vocal stem is the voice itself);
#                      suffix construct_voice+oracle_tempo_stems
#   construct_sep      flac items, separated stems reused from the truth sub-agent's split run
#                      (a `cp -al` copy of shared/cache/track_v/truth/split_work), tempo
#                      detected; suffix construct+sep
#   <path>     any split dataset (Tier A layout); WORK and SUFFIX from the environment
# CASES (comma-separated case ids), when set, restricts any dataset to those cases.
#
# Runs scripts/split_bench.py from BENCH_TREE (default: this checkout), so a detached checkout of
# a commit can bench while this worktree keeps changing (results are stamped with the commit;
# a dirty tree marks them). Each dataset has its own work directory under
# shared/cache/track_v/detect/ (rwc: a `cp -al` copy of shared/cache/split/work_rwc_p, made on
# first use). Profiles run one after another (split_bench reads each chart right after its run).
# While shared/cache/track_v/detect/STOP exists, a call exits at once (to drain a queue of calls).
set -euo pipefail

main() {  # one function, read whole before it runs: editing this file mid-run is then safe
here="$(cd "$(dirname "$0")/../../.." && pwd)"
tree="${BENCH_TREE:-$here}"
shared="${M2M_SHARED:-$(cd "$here/shared" && pwd -P)}"
cache="$shared/cache/track_v/detect"
ds="$1"
shift
if [ -e "$cache/STOP" ]; then
  echo "bench.sh $ds: skipped ($cache/STOP exists)"
  return 0
fi
oracle=()
variants=()
case "$ds" in
  rwc)
    data="$shared/datasets/tier_b_rwc_p_split"
    work="${WORK:-$cache/work_rwc_p}"
    suffix="${SUFFIX:-rwcp+sep}"
    if [ ! -e "$work" ]; then cp -al "$shared/cache/split/work_rwc_p" "$work"; fi
    ;;
  proxy)
    data="$shared/datasets/vocal_proxy"
    work="${WORK:-$cache/work_proxy_true}"
    suffix="${SUFFIX:-proxy+oracle_stems}"
    oracle=(--oracle tempo,stems)
    ;;
  proxy_sep)
    data="$shared/datasets/vocal_proxy"
    work="${WORK:-$cache/work_proxy_sep}"
    suffix="${SUFFIX:-proxy+sep}"
    variants=(--variants mix)
    ;;
  tier_a | tier_a_struct)
    data="$shared/datasets/$ds"
    work="${WORK:-$cache/work_a}"
    suffix="${SUFFIX:-${ds/tier_a_struct/struct}+sep}"
    suffix="${suffix/tier_a+/tiera+}"
    if [ ! -e "$work" ]; then cp -al "$shared/cache/split/work_a" "$work"; fi
    ;;
  construct)
    data="${CONSTRUCT:-$cache/tier_b_vocal_construct_020}"
    work="${WORK:-$cache/work_construct_stems}"
    suffix="${SUFFIX:-construct+oracle_stems}"
    oracle=(--oracle stems)
    variants=(--variants flac)
    ;;
  construct_tempo)
    data="${CONSTRUCT:-$cache/tier_b_vocal_construct_020}"
    work="${WORK:-$cache/work_construct_tempo_stems}"
    suffix="${SUFFIX:-construct+oracle_tempo_stems}"
    oracle=(--oracle tempo,stems)
    variants=(--variants flac)
    ;;
  construct_voice)
    data="${CONSTRUCT:-$cache/tier_b_vocal_construct_020}"
    work="${WORK:-$cache/work_construct_voice}"
    suffix="${SUFFIX:-construct_voice+oracle_tempo_stems}"
    oracle=(--oracle tempo,stems)
    variants=(--variants voice)
    ;;
  construct_sep)
    data="${CONSTRUCT:-$cache/tier_b_vocal_construct_020}"
    work="${WORK:-$cache/work_construct_sep}"
    suffix="${SUFFIX:-construct+sep}"
    variants=(--variants flac)
    if [ ! -e "$work" ]; then cp -al "$shared/cache/track_v/truth/split_work" "$work"; fi
    ;;
  *)
    data="$ds"
    work="${WORK:?set WORK for a dataset path}"
    suffix="${SUFFIX:?set SUFFIX for a dataset path}"
    ;;
esac
pre=()
if [ -z "${DEVENV_ROOT:-}" ]; then pre=(direnv exec "$here"); fi
for profile in "$@"; do
  name="vocal_${profile#split_vocal_}+$suffix"
  echo "== $profile on $ds as $name ($(date -u +%FT%TZ))"
  "${pre[@]}" env PYTHONPATH="$tree/src" M2M_SHARED="$shared" python \
    "$tree/scripts/split_bench.py" run --profile "$profile" --dataset "$data" --work "$work" \
    --variant "$name" "${oracle[@]}" "${variants[@]}" ${CASES:+--cases "$CASES"}
done
}

main "$@"
