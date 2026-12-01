#!/bin/sh
# run_sec.sh <run-name> <flist1> <flist2> [extra kepler-formal args...]
#   SEC of cva6_example_obi (TOP=... to change) built from flist1 vs flist2
#   (flat file lists from gen_flist.py). Reset bootstrap: 3 cycles rst_ni=0.
# Environment: KF=<kepler-formal binary> (default tools/kepler-formal build, else PATH); CAP=<s> wall-clock cap (SIGALRM,
#   recorded in status.txt: then the result is the depth reached, not a
#   verdict); KEPLER_* variables are passed through and recorded.
# Output: results/<run-name>/ with run.log (stdout+stderr, then /usr/bin/time -l)
#   and status.txt (command, tool version, exit code, wall/CPU, peak RSS, verdict).
set -e
here=$(cd "$(dirname "$0")" && pwd)
# default: the Release build of kepler-formal main in tools/, else kepler-formal in PATH
kf_local=$here/tools/kepler-formal/build/src/bin/kepler-formal
[ -x "$kf_local" ] || kf_local=kepler-formal
KF=${KF:-$kf_local}
TOP=${TOP:-cva6_example_obi}
# --cex-report only with a binary that has it (kepler-formal#333)
cex=""; "$KF" --help 2>&1 | grep -q -- --cex-report && cex=" --cex-report cex.txt"
name=$1; f1=$(cd "$(dirname "$2")" && pwd)/$(basename "$2"); f2=$(cd "$(dirname "$3")" && pwd)/$(basename "$3"); shift 3
out=$here/results/$name; rm -rf "$out"; mkdir -p "$out"; cd "$out"
args="-sv -v sec --sv_design1_flist $f1 --sv_design1_top $TOP --sv_design2_flist $f2 --sv_design2_top $TOP --sec-reset-cycles 3 --sec-reset-port rst_ni=0 --report-skipped-pos$cex $*"
{
  echo "cmd (cwd = results/$name): kepler-formal $args" | sed "s#$here/##g"
  echo "kepler-formal: $("$KF" --version 2>&1 | grep -E 'version|hash' | sed 's/.*\] //' | tr '\n' ' ')"
  env | grep '^KEPLER_' || true
  [ -n "$CAP" ] && echo "wall-clock cap: $CAP s"
} > status.txt
start=$(date +%s)
set +e
if [ -n "$CAP" ]; then /usr/bin/time -l perl -e 'alarm shift; exec @ARGV' "$CAP" "$KF" $args > run.log 2>&1
else /usr/bin/time -l "$KF" $args > run.log 2>&1; fi
rc=$?
set -e
end=$(date +%s)
cpu=$(grep -E '^ *[0-9.,]+ real' run.log | tail -1 | sed 's/,/./g' | awk '{print "user " $3 " s, sys " $5 " s"}')
rss=$(grep 'maximum resident set size' run.log | tail -1 | awk '{printf "%.0f MB", $1/1048576}')
{
  [ -n "$CAP" ] && [ $((end-start)) -ge "$CAP" ] && echo "STOPPED by wall-clock cap ($CAP s): not a verdict"
  echo "exit: $rc  wall: $((end-start)) s  cpu: $cpu  peak RSS: $rss"
  grep -E 'SEC (proved|partially|found|verification|disproved)|checked-output coverage|counterexample at|first bad frame|not equivalent' run.log | grep -v '^\s*- ' | sed 's/^\[[^]]*\] \[[^]]*\] \[[^]]*\] //' | tail -6
} >> status.txt
cat status.txt
