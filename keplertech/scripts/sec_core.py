"""kepler-formal SEC of a whole CVA6 core (or a sub-module top), reference vs candidate.

Usage: python sec_core.py <target> [top] [--elab-only] [--sram-boundary]
--sram-boundary: cut both designs at every tc_sram_wrapper leaf (kepler-formal
set_as_boundary, paired by identical path): the SRAM inputs become proof
obligations and their outputs matched free inputs, so the logic behind the
otherwise opaque SRAMs is covered too.
The reference is the tree before the commit, the candidate the commit.
Async active-low reset rst_ni is asserted for one cycle, then all inputs are free.
"""
import os
import sys
import time
from kepler_formal import VerificationOptions, verify_designs
from common import BUILD, flist, versions, save, result_dict, load_sv, naja_reset

args = [a for a in sys.argv[1:] if not a.startswith("--")]
target, side = args[0], "cand"
top_name = args[1] if len(args) > 1 else "cva6"
elab_only = "--elab-only" in sys.argv
sram_cut = "--sram-boundary" in sys.argv
tag = f"{top_name}_{target}_{side}" + ("_sramcut" if sram_cut else "")
leaves = {}
BOUNDARY_MODELS = ("tc_sram_wrapper",)


def boundary_leaves(design, prefix=()):
    """Top-relative paths of the instances whose model is in BOUNDARY_MODELS (raw SNL walk)."""
    out = []
    for c in design.getInstances():
        path = prefix + (c.getName(),)
        model = c.getModel()
        if model.getName().startswith(BOUNDARY_MODELS):
            out.append("/".join(path))
        elif not model.isLeaf():
            out += boundary_leaves(model, path)
    return out
timing = {}


def load(s):
    f = flist(target, s, name="core")
    t0 = time.time()
    design = load_sv(top_name, flist=f, library=s.upper(),
                     diag=BUILD / f"diag_core_{target}_{s}.log")
    timing[f"elab_{s}_s"] = round(time.time() - t0, 1)
    if sram_cut:
        leaves[s] = boundary_leaves(design)
        print(f"{s}: {len(leaves[s])} boundary leaves", leaves[s][:4], flush=True)
    return design


naja_reset()
ref, cand = load("ref"), load(side)
print("elaborated", timing, flush=True)
if elab_only:
    sys.exit(0)
boundary = []
if sram_cut:
    a, b = leaves["ref"], leaves[side]
    assert sorted(a) == sorted(b), "SRAM leaf paths differ between the designs"
    boundary = [(x, x) for x in sorted(a)]
    print(f"boundary: {len(boundary)} tc_sram_wrapper leaves", flush=True)
out = BUILD / f"kf_{tag}"
opts = VerificationOptions(
    mode="sec", sec_reset_ports=[("rst_ni", False)], sec_reset_cycles=1,
    set_as_boundary=boundary,
    report_skipped_outputs=True, log_file=str(out) + ".log", log_level="info",
    cex_report=str(out) + "_cex.json", output_dir=str(out))
t0 = time.time()
os.chdir(BUILD)  # kepler-formal drops boundary_terms.txt etc. in the cwd
res = verify_designs(ref, cand, options=opts)
r = result_dict(res)
r.update(timing, seconds=round(time.time() - t0, 1))
save(f"sec_core_{tag}", {"target": target, "candidate": side, "top": top_name,
                         "boundary": [a for a, _ in boundary],
                         "versions": versions(), "result": r})
print(r["status"], "mismatches:", str(r["mismatches"])[:600])
print("unproven:", str(r.get("unproven_outputs"))[:300], "skipped:", str(r.get("skipped_observed_outputs"))[:300])
