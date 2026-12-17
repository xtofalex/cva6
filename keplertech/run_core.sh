#!/bin/sh
# Full-core SEC (cva6_example_obi top), reference vs the commit, on the two RV32 targets that reach a verdict.
# Usage: keplertech/run_core.sh <venv> [parallel jobs]
# Each job gets its own scratch directory: the jobs write reference sources that the others would read.
cd "$(dirname "$0")/.."
PY=$1/bin/python; P=${2:-2}
mkdir -p keplertech/build
printf '%s\n' \
  "summit_dammastock cva6_example_obi" \
  "profile_perf32_obi cva6_example_obi" |
xargs -P "$P" -L 1 sh -c '
  KT_BUILD="$PWD/keplertech/build/core_$0" "'"$PY"'" keplertech/scripts/sec_core.py "$0" "$1" > "keplertech/build/log_core_$0.txt" 2>&1
  echo "done $0 exit=$? $(tail -2 keplertech/build/log_core_$0.txt | head -1 | cut -c1-120)"'
