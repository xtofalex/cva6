"""Shared helpers: reference/candidate source sets for the byte_enable refactoring.

The candidate is the working tree (the commit).  The reference is the same tree
with the files touched by the commit replaced by their content at REF_COMMIT, so
both designs are elaborated from identical sources everywhere else.
"""
import json
import os
import re
import subprocess
from pathlib import Path

KT = Path(__file__).resolve().parents[1]          # keplertech/
REPO = KT.parent                                  # cva6 checkout
BUILD = Path(os.environ.get("KT_BUILD", KT / "build"))      # untracked scratch
RESULTS = Path(os.environ.get("KT_RESULTS", KT / "results"))  # override to keep previews apart

# main side of the merge whose other side is "include/ariane_cfg: Unify be_gen and size_gen" (b4508d7f).
REF_COMMIT = os.environ.get("REF_COMMIT", "5e35003ee998bbffcfea10921aee08e308e0b0bf")
CAND_COMMIT = os.environ.get("CAND_COMMIT", "f4b5c48720ecd10703e0b819e54b3a2004a5b13f")


def git(*args):
    return subprocess.check_output(["git", "-C", str(REPO), *args], text=True)


def changed_files():
    return [f for f in git("diff", "--name-only", REF_COMMIT, CAND_COMMIT).split()
            if f.endswith(".sv")]


def ref_overlay():
    """Write the reference version of every changed file under build/ref/."""
    out = {}
    for f in changed_files():
        dst = BUILD / "ref" / f
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(git("show", f"{REF_COMMIT}:{f}"))
        out[f] = dst
    return out


def flist(target, side, extra_files=(), stop_after=None, name="flist"):
    """Expand core/Flist.cva6 for `target`.
    side: 'ref' (before the commit) or 'cand' (the commit).
    stop_after: keep only the files up to (and including) this basename."""
    env = {"CVA6_REPO_DIR": str(REPO), "TARGET_CFG": target,
           "HPDCACHE_DIR": str(REPO / "core/cache_subsystem/hpdcache")}
    overlay = ref_overlay() if side == "ref" else {}
    lines = []

    def expand(fl):
        for raw in Path(fl).read_text().splitlines():
            line = raw.split("//")[0].strip()
            if not line:
                continue
            line = re.sub(r"\$\{(\w+)\}", lambda m: env[m.group(1)], line)
            if line.startswith(("-F ", "-f ")):
                if expand(line[3:].strip()):
                    return True
                continue
            if not line.startswith("+"):
                rel = os.path.relpath(line, REPO)
                if rel in overlay:
                    line = str(overlay[rel])
            lines.append(line)
            if stop_after and line.endswith("/" + stop_after):
                return True
        return False

    expand(REPO / "core/Flist.cva6")
    lines += [str(p) for p in extra_files]
    path = BUILD / f"{name}_{target}_{side}.f"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n")
    return path


def versions():
    import importlib.metadata as md
    out = {}
    for p in ("najaeda", "kepler-formal", "naja-scope", "naja-schematic"):
        try:
            out[p] = md.version(p)
        except md.PackageNotFoundError:
            out[p] = None  # not installed in this environment
    n = _naja()
    out["naja used by kepler-formal"] = f"{n.getVersion()} ({n.getGitHash()})"
    return out


def save(name, data):
    RESULTS.mkdir(exist_ok=True)
    p = RESULTS / f"{name}.json"
    p.write_text(json.dumps(data, indent=2, default=str))
    return p


def result_dict(res):
    d = {}
    for k in dir(res):
        if k.startswith("_"):
            continue
        v = getattr(res, k)
        if callable(v):
            continue
        d[k] = v if isinstance(v, (int, float, str, bool, type(None), list, dict)) else str(v)
    return d


# --- Raw naja API --------------------------------------------------------------
# The scripts deliberately avoid najaeda.netlist handles (Instance/Net/Term): those
# are ID paths resolved against whatever top design is *current*, so loading a
# second design silently retargets them (keplertech/naja#624).  Every design is
# kept as a raw naja.SNLDesign, each in its own NLDB.

def _naja():
    """The naja module kepler-formal works on: its bundled copy (kepler-formal >= 1.4.0), else najaeda."""
    try:
        from kepler_formal.najaeda import naja
    except ImportError:
        from najaeda import naja
    return naja


def naja_reset():
    """Destroy the naja universe (raw equivalent of netlist.reset())."""
    naja = _naja()
    u = naja.NLUniverse.get()
    if u is not None:
        u.destroy()


def load_sv(top, *, flist=None, files=(), defines=(), library="DESIGN", diag=None):
    """Elaborate SystemVerilog into a fresh NLDB and return its top as a raw SNLDesign."""
    naja = _naja()
    u = naja.NLUniverse.get() or naja.NLUniverse.create()
    db = naja.NLDB.create(u)
    u.setTopDB(db)
    BUILD.mkdir(parents=True, exist_ok=True)
    opts = BUILD / f"top_{library}_{top}.f"        # slang options: --top, then the flist
    opts.write_text(f"--top {top}\n" + (f'-f "{flist}"\n' if flist else ""))
    db.loadSystemVerilog(list(map(str, files)), flist=str(opts), defines=list(defines),
                         library=library,
                         diagnostics_report_path=None if diag is None else str(diag))
    design = u.getTopDesign()
    if design is None or design.getName() != top or design.getDB() != db:
        raise RuntimeError(f"loading {top!r} did not produce it as the new top design")
    return design


def count_leaves(design):
    """Number of leaf-instance occurrences below `design` (flattened)."""
    n = 0
    for inst in design.getInstances():
        m = inst.getModel()
        n += 1 if m.isLeaf() else count_leaves(m)
    return n
