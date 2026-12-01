#!/bin/sh
# run_history.sh [commits-file] [target]
#   For each commit of the list (commits.txt format), SEC of <commit>~1 vs <commit>
#   on the target (default cv32a65x), one at a time, via prepare_rev.sh and
#   run_sec.sh. Runs are named hist_<commit>_<target>; existing results are kept
#   (delete the directory to rerun). CAP defaults to 3600 s per run.
here=$(cd "$(dirname "$0")" && pwd)
list=${1:-$here/commits.txt}; target=${2:-cv32a65x}
export CAP=${CAP:-3600}
grep -v '^#' "$list" | while read -r c exp why; do
  [ -z "$c" ] && continue
  name=hist_${c}_$target
  [ -f "$here/results/$name/status.txt" ] && grep -q '^exit:' "$here/results/$name/status.txt" && continue
  f1=$("$here/prepare_rev.sh" "$c~1" "$target" 2>/dev/null) && f2=$("$here/prepare_rev.sh" "$c" "$target" 2>/dev/null) || { echo "$c: prepare failed"; continue; }
  echo "=== $c (expected $exp: $why)"
  "$here/run_sec.sh" "$name" "$f1" "$f2" | tail -4
done
