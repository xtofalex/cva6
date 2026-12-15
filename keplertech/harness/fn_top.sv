// Function-level harness for ariane_pkg::be_gen / size_gen.
// Elaborated twice: with REF defined against the pre-refactoring ariane_pkg
// (be_gen/be_gen_32, size_gen/size_gen_32), without it against the new one.
module fn_top
  import ariane_pkg::*;
#(
    localparam int XLEN = cva6_config_pkg::CVA6ConfigXlen,
    localparam int BW   = XLEN / 8,
    localparam int AW   = $clog2(BW)
) (
    input  logic [AW-1:0] addr_i,
    input  logic [   1:0] size_i,
    input  logic [BW-1:0] be_i,
    output logic [BW-1:0] be_o,          // be_gen, all inputs
    output logic [   1:0] size_o,        // size_gen, any byte enable
    output logic [BW-1:0] be_aligned_o,  // be_gen, naturally aligned accesses only
    output logic [   1:0] size_rt_o,     // size_gen(be_gen(addr, size)), all inputs
    output logic [   1:0] size_rt_aligned_o  // same, naturally aligned accesses only
);
  logic [BW-1:0] be;
  logic aligned;
`ifdef REF
  if (XLEN == 64) begin : g64
    assign be = be_gen(addr_i, size_i);
  end else begin : g32
    assign be = be_gen_32(addr_i, size_i);
  end
`else
  assign be = be_gen(addr_i, size_i);
`endif

  // NO_SIZE (set on both sides) keeps size_gen out of a be_gen-only check.
`ifdef NO_SIZE
  assign size_o    = '0;
  assign size_rt_o = '0;
`elsif REF
  if (XLEN == 64) begin : s64
    assign size_o    = size_gen(be_i);
    assign size_rt_o = size_gen(be);
  end else begin : s32
    assign size_o    = size_gen_32(be_i);
    assign size_rt_o = size_gen_32(be);
  end
`else
  assign size_o    = size_gen(be_i);
  assign size_rt_o = size_gen(be);
`endif
  // Natural alignment, as checked by load_store_unit's data_misaligned_detection.
  assign aligned      = (size_i <= 2'(AW)) && ((addr_i & AW'((1 << size_i) - 1)) == '0);
  assign be_o         = be;
  assign be_aligned_o = aligned ? be : '0;
  assign size_rt_aligned_o = aligned ? size_rt_o : '0;
endmodule
