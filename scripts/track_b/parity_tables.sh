#!/usr/bin/env bash
# Track B parity tables (docs/tracks/B.md section 2): one profile, true stems and separated stems,
# every genre set beside the band sets. Usage: scripts/track_b/parity_tables.sh [PROFILE] [BOOT]
# Rows whose result file is missing are left out. SPLIT's `split` results at de07f9c serve for the
# Slakh test split and RWC-P (no chart code changed between de07f9c and track B's runs).
set -euo pipefail
P=${1:-split}
BOOT=${2:-1000}
R=shared/results
D=shared/datasets
latest() { ls "$1"/*.split.json 2>/dev/null | sort | tail -1 || true; }
row() {  # NAME VARIANT_DIR DATASET
  local f
  f=$(latest "$2")
  if [ -n "$f" ]; then echo "$1=$f@$D/$3"; fi
}
band() {  # NAME SUFFIX DATASET: track B's run of P, else SPLIT's split at de07f9c
  local f
  f=$(latest "$R/B/$P+$2")
  if [ -z "$f" ] && [ "$P" = split ]; then f=$(ls "$R/SPLIT/split+$2"/*de07f9c.split.json 2>/dev/null | tail -1 || true); fi
  if [ -n "$f" ]; then echo "$1=$f@$D/$3"; fi
}
true_rows=()
for s in rock rock_live pop electronic rap; do
  r=$(row "$s" "$R/B/$P+$s+oracle_stems" "tier_b_$s"); [ -n "$r" ] && true_rows+=("$r")
done
r=$(band slakh_test slakhtest+oracle_stems tier_b_slakh_test_split); [ -n "$r" ] && true_rows+=("$r")
sep_rows=()
for s in rock rock_live pop electronic rap; do
  r=$(row "$s" "$R/B/$P+$s+sep" "tier_b_$s"); [ -n "$r" ] && sep_rows+=("$r")
done
r=$(band slakh_test slakhtest+sep tier_b_slakh_test_split); [ -n "$r" ] && sep_rows+=("$r")
r=$(band rwc_p rwcp+sep tier_b_rwc_p_split); [ -n "$r" ] && sep_rows+=("$r")
if [ ${#true_rows[@]} -gt 0 ]; then
  echo "### Profile \`$P\`, true stems"; echo
  python -I scripts/split_bench.py parity --boot "$BOOT" "${true_rows[@]}"
fi
if [ ${#sep_rows[@]} -gt 0 ]; then
  echo "### Profile \`$P\`, separated stems"; echo
  python -I scripts/split_bench.py parity --boot "$BOOT" "${sep_rows[@]}"
fi
