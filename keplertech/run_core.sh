#!/bin/sh
# Full-core SEC (cva6_example_<hier> top), reference vs the commit, and summit_dammastock again with its SRAMs cut (the other targets have none).
# Usage: keplertech/run_core.sh <venv> [parallel jobs]
# Each job gets its own scratch directory: the jobs write reference sources that the others would read.
cd "$(dirname "$0")/.."
PY=$1/bin/python; P=${2:-2}
mkdir -p keplertech/build
printf '%s\n' \
  "summit_dammastock cva6_example_obi" \
  "summit_dammastock cva6_example_obi --sram-boundary" \
  "profile_perf32_obi cva6_example_obi" \
  "cv32a65x cva6_example_obi" |
xargs -P "$P" -L 1 sh -c '
  n=$0${2:+_sramcut}
  KT_BUILD="$PWD/keplertech/build/core_$n" "'"$PY"'" keplertech/scripts/sec_core.py "$0" "$1" $2 > "keplertech/build/log_core_$n.txt" 2>&1
  echo "done $n exit=$? $(tail -2 keplertech/build/log_core_$n.txt | head -1 | cut -c1-120)"'
