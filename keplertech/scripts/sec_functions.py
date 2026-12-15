"""kepler-formal SEC of the byte-enable helpers, old vs new, per target.

Usage: python sec_functions.py <target> [output ...]
Outputs of fn_top are checked one by one so each gets its own verdict.
"""
import os
import sys
import time
from kepler_formal import VerificationOptions, verify_designs
from common import KT, BUILD, flist, versions, save, result_dict, load_sv, naja_reset

target, side = sys.argv[1], "cand"
outputs = sys.argv[2:] or ["be_o", "size_o", "be_aligned_o", "size_rt_o", "size_rt_aligned_o"]
harness = KT / "harness/fn_top.sv"


WIDTH = {"be_o": "BW", "size_o": "2", "be_aligned_o": "BW", "size_rt_o": "2",
         "size_rt_aligned_o": "2"}


def load(side, keep):
    """Elaborate fn_top under a wrapper `chk` that exposes only output `keep`."""
    BUILD.mkdir(parents=True, exist_ok=True)
    w = BUILD / f"chk_{keep}.sv"
    w.write_text(f"""module chk #(
    localparam int BW = cva6_config_pkg::CVA6ConfigXlen / 8,
    localparam int AW = $clog2(BW)
) (
    input  logic [AW-1:0] addr_i,
    input  logic [   1:0] size_i,
    input  logic [BW-1:0] be_i,
    output logic [{WIDTH[keep]}-1:0] {keep}
);
  fn_top u_fn (.addr_i, .size_i, .be_i, .{keep}({keep}));
endmodule
""")
    f = flist(target, side, [harness, w], stop_after="ariane_pkg.sv", name=f"fn_{keep}")
    return load_sv("chk", flist=f, library=side.upper(),
                   defines=(["REF"] if side == "ref" else []) + ([] if keep.startswith("size") else ["NO_SIZE"]),
                   diag=BUILD / f"diag_fn_{target}_{side}.log")


rows = {}
for o in outputs:
    naja_reset()
    ref, cand = load("ref", o), load(side, o)
    out = BUILD / f"kf_fn_{target}_{side}_{o}"
    opts = VerificationOptions(mode="sec", report_skipped_outputs=True,
                               log_file=str(out) + ".log", log_level="info",
                               cex_report=str(out) + "_cex.json", output_dir=str(out))
    t0 = time.time()
    os.chdir(BUILD)  # kepler-formal drops boundary_terms.txt etc. in the cwd
    res = verify_designs(ref, cand, options=opts)
    r = result_dict(res)
    r["seconds"] = round(time.time() - t0, 2)
    rows[o] = r
    print(o, r["status"], "mismatches:", r["mismatches"][:300])

save(f"sec_functions_{target}_{side}", {"target": target, "candidate": side, "versions": versions(), "outputs": rows})
