"""Which ALU guards does RV32 synthesis need?  Variants of the commit's alu.sv, synthesized and proved.

Usage: python alu_variant.py            (runs everything, writes results/alu_variant.json and
                                         results/alu_guarded.diff)
Variants put CVA6Cfg.IS_XLEN64 back into the commit's alu.sv, keeping its single flat case:
  shift_guards_only:  on the SLLW / SRAW terms of shift_left / shift_arithmetic;
  result_guard_only:  inside the W items of the result case (`if (CVA6Cfg.IS_XLEN64) result_o = ...`);
  both:               the two together (the suggested alu.sv, see results/alu_guarded.diff).
  `--lint <python>`   (with a python that has flows/requirements.txt, after run_lint.sh) puts `both`
                      in core/alu.sv, runs CVA6 rtl-lint on the two targets, restores the file.
Each variant is synthesized on fpga_linux_cv32a6 as in area.py; `both` is also proved equivalent
to the reference alu (all operations reachable) on fpga_linux_cv32a6 and fpga_linux_cv64a6.
The internal modes `--area <variant> <target>` and `--sec <target>` run in their own process:
area needs the standalone najaeda, SEC the naja bundled in kepler-formal.
"""
import difflib
import json
import os
import subprocess
import sys
import common
from common import BUILD, REPO, save

CAND = (REPO / "core/alu.sv").read_text()
SHIFT = {"(fu_data_i.operation == SLL) | (fu_data_i.operation == SLLW)":
         "(fu_data_i.operation == SLL) | (CVA6Cfg.IS_XLEN64 && fu_data_i.operation == SLLW)",
         "(fu_data_i.operation == SRA) | (fu_data_i.operation == SRAW)":
         "(fu_data_i.operation == SRA) | (CVA6Cfg.IS_XLEN64 && fu_data_i.operation == SRAW)"}
# The explicit CVA6Cfg.XLEN'() casts (as in amo_buffer.sv) silence the two Verilator WIDTHEXPAND
# warnings the commit adds on RV64; they do not change the logic.
RESULT = {"      ADDW, SUBW: result_o = $signed(adder_result[31:0]);":
          "      ADDW, SUBW: if (CVA6Cfg.IS_XLEN64) result_o = CVA6Cfg.XLEN'($signed(adder_result[31:0]));",
          "SH1ADDUW, SH2ADDUW, SH3ADDUW: result_o =":
          "SH1ADDUW, SH2ADDUW, SH3ADDUW: if (CVA6Cfg.IS_XLEN64) result_o =",
          "      result_o = $signed(shift_result32[31:0]);":
          "      if (CVA6Cfg.IS_XLEN64) result_o = CVA6Cfg.XLEN'($signed(shift_result32[31:0]));"}
TARGET32, TARGET64 = "fpga_linux_cv32a6", "fpga_linux_cv64a6"


def variant(name):
    s = CAND
    for group in {"shift_guards_only": [SHIFT], "result_guard_only": [RESULT], "both": [SHIFT, RESULT]}[name]:
        for old, new in group.items():
            assert s.count(old) == 1, f"{old!r} not found once in core/alu.sv"
            s = s.replace(old, new)
    return s


def variant_flist(name, target, tag):
    from sec_units import wrapper
    p = BUILD / f"alu_{name}.sv"
    BUILD.mkdir(parents=True, exist_ok=True)
    p.write_text(variant(name))
    f = common.flist(target, "cand", [wrapper("alu")], name=f"{tag}_{name}")
    f.write_text(f.read_text().replace(str(REPO / "core/alu.sv"), str(p)))
    return f


def area_mode(name, target):
    import area  # switches common to the standalone najaeda
    common.naja_reset()
    d = common.load_sv("chk", flist=variant_flist(name, target, "va"), library="VAR")
    out = BUILD / f"alu_variant_{name}_{target}"
    out.mkdir(parents=True, exist_ok=True)
    d.dumpGateLevelVerilog(str(out), "chk.v")
    print(json.dumps(area.synth(out, "chk")))


def sec_mode(target):
    from kepler_formal import VerificationOptions, verify_designs
    from sec_units import load
    common.naja_reset()
    ref = load(target, "ref", "alu", "all_ops")
    var = common.load_sv("chk", flist=variant_flist("both", target, "vs"), library="VAR")
    out = BUILD / f"kf_alu_variant_{target}"
    os.chdir(BUILD)
    r = common.result_dict(verify_designs(ref, var, options=VerificationOptions(
        mode="sec", sec_reset_ports=[("rst_ni", False)], sec_reset_cycles=1, report_skipped_outputs=True,
        log_file=str(out) + ".log", cex_report=str(out) + "_cex.json", output_dir=str(out))))
    print(json.dumps({k: r[k] for k in ("status", "mismatches")}))


def lint_mode(py):
    """CVA6 rtl-lint with the suggested alu.sv in place; compares with run_lint.sh's build/lint* reports."""
    import shutil
    from lint_compare import counts
    alu = REPO / "core/alu.sv"
    rows = {}
    try:
        alu.write_text(variant("both"))
        for t in (TARGET64, TARGET32):
            subprocess.run([py, "cook.py", "rtl-lint", "-t", t], cwd=REPO, check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            rep = BUILD / "lint_variant" / f"{t}.yml"
            rep.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(REPO / f"build/{t}/rtl_lint/cook_report.yml", rep)
            v, gate = counts(rep)
            r, _ = counts(BUILD / "lint_ref" / f"{t}.yml")
            c, _ = counts(BUILD / "lint" / f"{t}.yml")
            keys = sorted(set(r) | set(c) | set(v))
            rows[t] = {"gate": gate, "ref_cand_variant": {k: (r.get(k, 0), c.get(k, 0), v.get(k, 0))
                                                          for k in keys if len({r.get(k, 0), c.get(k, 0), v.get(k, 0)}) > 1}}
            print(t, rows[t], flush=True)
    finally:
        alu.write_text(CAND)
    p = common.RESULTS / "alu_variant.json"
    d = json.loads(p.read_text())
    d["lint_ref_cand_variant"] = rows
    p.write_text(json.dumps(d, indent=2, default=str))


def run(*args):
    out = subprocess.run([sys.executable, __file__, *args], capture_output=True, text=True, check=True).stdout
    return json.loads(out.strip().splitlines()[-1])


if __name__ == "__main__":
    if sys.argv[1:2] == ["--area"]:
        area_mode(sys.argv[2], sys.argv[3])
    elif sys.argv[1:2] == ["--lint"]:
        lint_mode(sys.argv[2])
    elif sys.argv[1:2] == ["--sec"]:
        sec_mode(sys.argv[2])
    else:
        ref_cand = json.loads((common.RESULTS / f"area_{TARGET32}_alu.json").read_text())["cells_ref_cand"]
        cells = {"ref": ref_cand[0], "cand (the commit)": ref_cand[1]}
        for v in ("shift_guards_only", "result_guard_only", "both"):
            cells[v] = run("--area", v, TARGET32)["cells"]
            print(v, cells[v], flush=True)
        sec = {t: run("--sec", t) for t in (TARGET32, TARGET64)}
        print("both vs ref:", sec)
        diff = "".join(difflib.unified_diff(CAND.splitlines(True), variant("both").splitlines(True),
                                            "a/core/alu.sv", "b/core/alu.sv"))
        (common.RESULTS / "alu_guarded.diff").write_text(diff)
        save("alu_variant", {"target_area": TARGET32, "cells": cells,
                             "both_vs_ref_all_ops": sec, "diff": "results/alu_guarded.diff"})
