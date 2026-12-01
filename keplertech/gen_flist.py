#!/usr/bin/env python3
"""gen_flist.py <cva6-checkout> <target> <flist-name> <out.f>

Flattens a CVA6 file list (config/target/<target>/<flist-name>, e.g. Flist.cva6
or Flist.cva6_synth) into one file list with absolute paths, the way the CVA6
flows read it: ${CVA6_REPO_DIR}, ${HPDCACHE_DIR} and ${TARGET_CFG} expanded,
nested -F/-f lists inlined, comments dropped. Duplicate files are kept once.
"""
import os, re, sys

repo, target, name, out = sys.argv[1:5]
repo = os.path.abspath(repo)
env = {"CVA6_REPO_DIR": repo, "TARGET_CFG": target,
       "HPDCACHE_DIR": os.path.join(repo, "core/cache_subsystem/hpdcache")}

def expand(s):
    return re.sub(r"\$\{?(\w+)\}?", lambda m: env.get(m.group(1), m.group(0)), s)

seen, lines = set(), []
def read(path):
    for raw in open(path):
        line = raw.split("//")[0].strip()
        if not line:
            continue
        line = expand(line)
        if line.startswith(("-F ", "-f ")):
            read(line[3:].strip())
        elif line.startswith("+incdir+") or line.startswith("+define+"):
            if line not in seen:
                seen.add(line); lines.append(line)
        else:
            p = os.path.normpath(line)
            if p not in seen:
                if not os.path.exists(p):
                    print(f"warning: missing {p}", file=sys.stderr)
                seen.add(p); lines.append(p)

read(os.path.join(repo, "config/target", target, name))
with open(out, "w") as f:
    f.write("\n".join(lines) + "\n")
print(f"{out}: {sum(not l.startswith('+') for l in lines)} files, "
      f"{sum(l.startswith('+incdir') for l in lines)} incdirs")
