"""Does synthesis remove the logic the commit un-guards?  Gate counts, reference vs the commit.

Usage: python area.py <target> <unit|top>
  unit: alu, mult or multiplier, wrapped as in sec_units.py with every operation reachable
        (inside the core the operation comes from issue registers, so a synthesizer
        cannot know that an RV32 decoder never produces the W operations);
  top:  any other name, e.g. cva6_example_obi, elaborated from the core flist.

Flow, per side: naja elaborates the SystemVerilog (slang) and dumps it as structural
Verilog with its primitive library; yosys `synth -flatten` maps it to generic gates
and flip-flops.  Writes results/area_<target>_<name>.json with the per-cell-type
counts of both sides and their difference.
Uses the standalone najaeda (the naja bundled in kepler-formal is not needed here).
"""
import json
import subprocess
import sys
import time
import common
from najaeda import naja as _standalone

common._naja = lambda: _standalone
from common import BUILD, flist, versions, save, load_sv, naja_reset  # noqa: E402

UNITS = ("alu", "mult", "multiplier")


def dump(target, name, side):
    naja_reset()
    if name in UNITS:
        from sec_units import wrapper
        f, top = flist(target, side, [wrapper(name)], name=f"area_{name}"), "chk"
    else:
        f, top = flist(target, side, name="area_core"), name
    d = load_sv(top, flist=f, library=side.upper(), diag=BUILD / f"diag_area_{target}_{name}_{side}.log")
    out = BUILD / f"area_{target}_{name}_{side}"
    out.mkdir(parents=True, exist_ok=True)
    d.dumpGateLevelVerilog(str(out), f"{top}.v")
    return out, top


def synth(out, top):
    stat = out / "stat.json"
    script = (f"read_verilog -sv naja_primitives.v {top}.v; synth -flatten -top {top}; "
              f"tee -q -o stat.json stat -json")
    t0 = time.time()
    with open(out / "yosys.log", "w") as log:
        subprocess.run(["yosys", "-p", script], cwd=out, stdout=log, stderr=subprocess.STDOUT, check=True)
    m = json.loads(stat.read_text())["modules"]
    cells = m[next(k for k in m if k.lstrip("\\") == top)]
    by_type = {k: v for k, v in cells["num_cells_by_type"].items() if k != "$scopeinfo"}  # hierarchy notes, not logic
    return {"cells": sum(by_type.values()), "by_type": by_type,
            "seconds": round(time.time() - t0, 1)}


if __name__ == "__main__":
    target, name = sys.argv[1], sys.argv[2]
    res = {}
    for side in ("ref", "cand"):
        res[side] = synth(*dump(target, name, side))
    yv = subprocess.run(["yosys", "-V"], capture_output=True, text=True).stdout.strip()
    r, c = res["ref"]["by_type"], res["cand"]["by_type"]
    delta = {k: (r.get(k, 0), c.get(k, 0)) for k in sorted(set(r) | set(c)) if r.get(k, 0) != c.get(k, 0)}
    print(target, name, "cells ref", res["ref"]["cells"], "cand", res["cand"]["cells"], "delta:", delta)
    save(f"area_{target}_{name}", {"target": target, "design": name,
                                    "versions": {**versions(), "yosys": yv},
                                    "ref": res["ref"], "cand": res["cand"],
                                    "cells_ref_cand": (res["ref"]["cells"], res["cand"]["cells"]),
                                    "delta_by_type_ref_cand": delta})
