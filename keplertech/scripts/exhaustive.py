"""Exhaustive Verilator comparison of the byte-enable helpers.

The function text is cut verbatim out of ariane_pkg.sv (reference commit and
candidate commit) and compiled in stand-alone packages, so every (addr, size)
and every byte-enable value is simulated, for XLEN 32 and 64.
Writes results/exhaustive.json.
"""
import json
import re
import subprocess
import sys
from common import BUILD, REPO, git, REF_COMMIT, save

MARK_BEGIN = "  // LSU Functions\n"
MARK_END = "  // ----------------------\n  // Extract"


def lsu_block(text):
    i = text.index(MARK_BEGIN)
    j = text.index(MARK_END, i)
    return text[i:j]


ref_src = lsu_block(git("show", f"{REF_COMMIT}:core/include/ariane_pkg.sv"))
cand_src = lsu_block((REPO / "core/include/ariane_pkg.sv").read_text())


def pkg(name, body, xlen):
    body = body.replace("cva6_config_pkg::CVA6ConfigXlen", str(xlen))
    return f"package {name};\n{body}\nendpackage\n"


def run(xlen):
    bw = xlen // 8
    aw = (bw - 1).bit_length()
    d = BUILD / f"exh_{xlen}"
    d.mkdir(parents=True, exist_ok=True)
    srcs = [pkg("cand_pkg", cand_src, xlen), pkg("ref_pkg", ref_src, xlen)]
    ref_be = ("ref_pkg::be_gen(a, s)" if xlen == 64 else "ref_pkg::be_gen_32(a, s)")
    ref_sz = ("ref_pkg::size_gen(b)" if xlen == 64 else "ref_pkg::size_gen_32(b)")
    tb = f"""
module tb;
  localparam int BW = {bw};
  localparam int AW = {aw};
  initial begin
    logic [AW-1:0] a; logic [1:0] s; logic [BW-1:0] b;
    for (int ai = 0; ai < (1 << AW); ai++)
      for (int si = 0; si < 4; si++) begin
        a = AW'(ai); s = 2'(si);
        $display("BE %0d %0d %0h %0h", ai, si, {ref_be}, cand_pkg::be_gen(a, s));
      end
    for (longint bi = 0; bi < (64'd1 << BW); bi++) begin
      b = BW'(bi);
      $display("SZ %0h %0d %0d", b, {ref_sz}, cand_pkg::size_gen(b));
    end
    $finish;
  end
endmodule
"""
    (d / "tb.sv").write_text("".join(srcs) + tb)
    subprocess.run(["verilator", "--binary", "-Wno-fatal", "-Wno-lint", "--top-module", "tb",
                    "-Mdir", str(d / "obj"), str(d / "tb.sv")],
                   check=True, capture_output=True)
    out = subprocess.run([str(d / "obj/Vtb")], check=True, capture_output=True, text=True).stdout
    be_diff, sz_diff = [], []
    n_be = n_sz = 0
    for line in out.splitlines():
        f = line.split()
        if f[0] == "BE":
            n_be += 1
            a, s, r, c = int(f[1]), int(f[2]), f[3], f[4]
            if r != c:
                be_diff.append({"addr": a, "size": s, "ref": r, "new": c})
        elif f[0] == "SZ":
            n_sz += 1
            b, r, c = f[1], int(f[2]), int(f[3])
            if r != c:
                sz_diff.append({"be": b, "ref": r, "new": c})
    return {"xlen": xlen, "be_gen_inputs": n_be, "size_gen_inputs": n_sz,
            "be_gen_ref_vs_new_diffs": be_diff,
            "size_gen_ref_vs_new_diffs_count": len(sz_diff),
            "size_gen_ref_vs_new_diffs_sample": sz_diff[:12],
            "size_gen_ref_vs_new_all_noncontiguous": all(
                not re.fullmatch(r"0*1+0*", bin(int(x["be"], 16))[2:]) for x in sz_diff)}


res = {str(x): run(x) for x in (32, 64)}
save("exhaustive", res)
for x, r in res.items():
    print(x, "be diffs:", r["be_gen_ref_vs_new_diffs"], "| size diffs:",
          r["size_gen_ref_vs_new_diffs_count"], "noncontig-only:",
          r["size_gen_ref_vs_new_all_noncontiguous"])
