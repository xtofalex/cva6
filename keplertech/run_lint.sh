#!/bin/sh
# CVA6 rtl-lint on every target with an expected_lint.yml, for the commit (build/lint/) and for the
# reference (build/lint_ref/: the files the commit touches checked out from the main side of the branch merge, then restored).
# Usage: keplertech/run_lint.sh <python with flows/requirements.txt installed>

PY=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
cd "$(dirname "$0")/.."
REF=$(git rev-parse HEAD~1^2)          # main side of the branch tip merge (HEAD is the keplertech commit)
FILES=$(git diff --name-only "$REF" HEAD~1 -- '*.sv')
lint() {
  mkdir -p "keplertech/build/$1"
  for d in config/target/*/; do
    t=$(basename "$d"); [ -f "$d/expected_lint.yml" ] || continue
    rm -f "build/$t/rtl_lint/cook_report.yml"
    "$PY" cook.py rtl-lint -t "$t" > "keplertech/build/$1/$t.log" 2>&1
    cp "build/$t/rtl_lint/cook_report.yml" "keplertech/build/$1/$t.yml" ||
      { echo "rtl-lint did not run for $t, see keplertech/build/$1/$t.log" >&2; git checkout HEAD -- $FILES; exit 1; }
  done
}
lint lint
git checkout "$REF" -- $FILES && lint lint_ref
git checkout HEAD -- $FILES
cd keplertech/scripts && "$PY" lint_compare.py
