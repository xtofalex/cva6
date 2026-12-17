"""kepler-formal SEC of alu, mult and multiplier, reference vs the commit, per target.

Usage: python sec_units.py <target> [unit ...]
Each unit is wrapped in a top `chk` that builds CVA6Cfg and fu_data_t exactly as
cva6_example_obi / cva6_pipeline do, then checked twice:
  * all_ops: every fu_op value reaches the unit;
  * rv32_reachable: the operations the commit un-guards (ADDW ... MULW, which the
    decoder only emits under CVA6Cfg.IS_XLEN64) are replaced by ADD on both sides
    when IS_XLEN64 = 0, i.e. the unit only sees what an RV32 decoder can issue.
    On RV64 the mapping is a no-op, so the two checks coincide.
"""
import os
import sys
import time
from kepler_formal import VerificationOptions, verify_designs
from common import BUILD, flist, versions, save, result_dict, load_sv, naja_reset

# Operations whose handling the commit un-guards; decoder.sv emits them only under IS_XLEN64.
UNGUARDED = ["ADDW", "SUBW", "SH1ADDUW", "SH2ADDUW", "SH3ADDUW", "SLLW", "SRLW", "SRAW",
             "MULW", "DIVW", "DIVUW", "REMW", "REMUW"]

HEAD = """module chk
  import ariane_pkg::*;
#(
    localparam config_pkg::cva6_cfg_t CVA6Cfg = build_config_pkg::build_config(cva6_config_pkg::cva6_cfg),
    localparam type fu_data_t = struct packed {
      fu_t                              fu;
      fu_op                             operation;
      logic [CVA6Cfg.XLEN-1:0]          operand_a;
      logic [CVA6Cfg.XLEN-1:0]          operand_b;
      logic [CVA6Cfg.XLEN-1:0]          imm;
      logic [CVA6Cfg.TRANS_ID_BITS-1:0] trans_id;
    }
) (
"""
REACH = """  function automatic fu_op reach(fu_op op);
`ifdef RV32_REACHABLE
    if (!CVA6Cfg.IS_XLEN64 && op inside {%s}) return ADD;
`endif
    return op;
  endfunction
""" % ", ".join(UNGUARDED)

BODY = {
    "alu": """    input  logic                    clk_i,
    input  logic                    rst_ni,
    input  fu_data_t                fu_data_i,
    input  fu_data_t                fu_data_cpop_i,
    output logic [CVA6Cfg.XLEN-1:0] result_o,
    output logic                    alu_branch_res_o
);
%s  fu_data_t d, dc;
  always_comb begin
    d = fu_data_i;      d.operation  = reach(fu_data_i.operation);
    dc = fu_data_cpop_i; dc.operation = reach(fu_data_cpop_i.operation);
  end
  alu #(.CVA6Cfg(CVA6Cfg), .fu_data_t(fu_data_t)) u (
      .clk_i, .rst_ni, .fu_data_i(d), .fu_data_cpop_i(dc), .result_o, .alu_branch_res_o);
endmodule
""",
    "mult": """    input  logic                             clk_i,
    input  logic                             rst_ni,
    input  logic                             flush_i,
    input  fu_data_t                         fu_data_i,
    input  logic                             mult_valid_i,
    output logic [CVA6Cfg.XLEN-1:0]          result_o,
    output logic                             mult_valid_o,
    output logic                             mult_ready_o,
    output logic [CVA6Cfg.TRANS_ID_BITS-1:0] mult_trans_id_o
);
%s  fu_data_t d;
  always_comb begin
    d = fu_data_i; d.operation = reach(fu_data_i.operation);
  end
  mult #(.CVA6Cfg(CVA6Cfg), .fu_data_t(fu_data_t)) u (
      .clk_i, .rst_ni, .flush_i, .fu_data_i(d), .mult_valid_i, .result_o, .mult_valid_o,
      .mult_ready_o, .mult_trans_id_o);
endmodule
""",
    "multiplier": """    input  logic                             clk_i,
    input  logic                             rst_ni,
    input  logic [CVA6Cfg.TRANS_ID_BITS-1:0] trans_id_i,
    input  logic                             mult_valid_i,
    input  fu_op                             operation_i,
    input  logic [CVA6Cfg.XLEN-1:0]          operand_a_i,
    input  logic [CVA6Cfg.XLEN-1:0]          operand_b_i,
    output logic [CVA6Cfg.XLEN-1:0]          result_o,
    output logic                             mult_valid_o,
    output logic [CVA6Cfg.TRANS_ID_BITS-1:0] mult_trans_id_o
);
%s  multiplier #(.CVA6Cfg(CVA6Cfg)) u (
      .clk_i, .rst_ni, .trans_id_i, .mult_valid_i, .operation_i(reach(operation_i)),
      .operand_a_i, .operand_b_i, .result_o, .mult_valid_o, .mult_trans_id_o);
endmodule
""",
}


def wrapper(unit):
    w = BUILD / f"chk_{unit}.sv"
    BUILD.mkdir(parents=True, exist_ok=True)
    w.write_text(HEAD + BODY[unit] % REACH)
    return w


def load(target, s, unit, mode):
    f = flist(target, s, [wrapper(unit)], name=f"unit_{unit}")
    return load_sv("chk", flist=f, library=s.upper(),
                   defines=["RV32_REACHABLE"] if mode == "rv32_reachable" else [],
                   diag=BUILD / f"diag_unit_{target}_{unit}_{s}.log")


if __name__ == "__main__":
    target, side = sys.argv[1], "cand"
    units = sys.argv[2:] or ["alu", "mult", "multiplier"]
    rows = {}
    for unit in units:
        for mode in ("all_ops", "rv32_reachable"):
            naja_reset()
            ref, cand = load(target, "ref", unit, mode), load(target, side, unit, mode)
            out = BUILD / f"kf_unit_{target}_{unit}_{mode}"
            opts = VerificationOptions(mode="sec", sec_reset_ports=[("rst_ni", False)], sec_reset_cycles=1,
                                       report_skipped_outputs=True,
                                       log_file=str(out) + ".log", log_level="info",
                                       cex_report=str(out) + "_cex.json", output_dir=str(out))
            t0 = time.time()
            os.chdir(BUILD)  # kepler-formal drops boundary_terms.txt etc. in the cwd
            r = result_dict(verify_designs(ref, cand, options=opts))
            r["seconds"] = round(time.time() - t0, 2)
            rows[f"{unit}/{mode}"] = r
            print(unit, mode, r["status"], "mismatches:", str(r["mismatches"])[:300], flush=True)
    save(f"sec_units_{target}", {"target": target, "unguarded_ops": UNGUARDED,
                                 "versions": versions(), "results": rows})
