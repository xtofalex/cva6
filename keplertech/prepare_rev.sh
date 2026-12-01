#!/bin/sh
# prepare_rev.sh <rev> [target]
#   Detached worktree of the CVA6 repo at <rev> in worktrees/<short-hash>/, with
#   the submodules the core file list needs (core/cvfpu and its
#   src/fpu_div_sqrt_mvp, core/cache_subsystem/hpdcache) checked out at the commit <rev> records,
#   from the local submodule clones (no network). Then writes the flat file list
#   cfg/<short-hash>_<target>.f (default target cv32a65x). Prints the flist path.
set -e
here=$(cd "$(dirname "$0")" && pwd); repo=$(cd "$here/.." && pwd)
rev=$1; target=${2:-cv32a65x}
h=$(git -C "$repo" rev-parse --short=9 "$rev")
wt=$here/worktrees/$h
if [ ! -d "$wt" ]; then
  git -C "$repo" worktree add -q --detach "$wt" "$h"
  # submodules (nested ones after their parent), recorded commit read from the
  # parent tree of the worktree
  for sm in core/cvfpu core/cvfpu/src/fpu_div_sqrt_mvp core/cache_subsystem/hpdcache; do
    case $sm in core/cvfpu/src/*) par=core/cvfpu; rel=${sm#core/cvfpu/};; *) par=.; rel=$sm;; esac
    c=$(git -C "$wt/$par" ls-tree HEAD "$rel" | awk '{print $3}')
    [ -z "$c" ] && continue
    rm -rf "$wt/$sm"
    git -C "$repo/$sm" worktree add -q --detach "$wt/$sm" "$c" 2>/dev/null || {
      git -C "$repo/$sm" fetch -q origin "$c" && git -C "$repo/$sm" worktree add -q --detach "$wt/$sm" "$c"; }
  done
fi
f=$here/cfg/${h}_$target.f
[ -f "$f" ] || python3 "$here/gen_flist.py" "$wt" "$target" Flist.cva6 "$f" >&2
echo "$f"
