// Reduced from CVA6 core/scoreboard.sv (issue_fifo always_comb + regs always_ff).
// SEC of this module against itself should prove every output.
module sb #(parameter int N = 4, parameter int W = 2) (
  input  logic          clk_i, rst_ni, flush_i,
  input  logic          issue_i,        input logic [W-1:0] issue_ptr_i,
  input  logic [7:0]    issue_pc_i,
  input  logic          wb_i,           input logic [W-1:0] wb_id_i,
  input  logic          ex_valid_i,     input logic         ex_timing_i,
  input  logic [3:0]    ex_cause_i,
  input  logic          x_acc_i,        input logic [W-1:0] x_id_i,
  input  logic [W-1:0]  rd_sel_i,
  output logic [17:0]   entry_o
);
  typedef struct packed { logic [3:0] cause; logic valid; logic timing; } ex_t;
  typedef struct packed { logic [7:0] pc; logic [4:0] rd; ex_t ex; logic flag; } sbe_t;
  typedef struct packed { logic issued; sbe_t sbe; } mem_t;
  mem_t [N-1:0] mem_q, mem_n;

  always_comb begin : issue_fifo
    mem_n = mem_q;
    if (issue_i) mem_n[issue_ptr_i] = '{issued: 1'b1, sbe: '{pc: issue_pc_i, rd: 5'd1, ex: '0, flag: 1'b0}};
    if (wb_i && mem_q[wb_id_i].issued) begin
      if (ex_valid_i || ex_timing_i) mem_n[wb_id_i].sbe.ex = '{cause: ex_cause_i, valid: ex_valid_i, timing: ex_timing_i};
    end
    if (flush_i) begin
      for (int unsigned i = 0; i < N; i++) begin
        mem_n[i].issued       = 1'b0;
        mem_n[i].sbe.ex.valid = 1'b0;
      end
    end
  end

  always_ff @(posedge clk_i or negedge rst_ni) begin : regs
    if (!rst_ni) begin
      mem_q <= '{default: mem_t'(0)};
    end else begin
      mem_q <= mem_n;
      mem_q[x_id_i].sbe.rd <= x_acc_i ? 5'b0 : mem_n[x_id_i].sbe.rd;
    end
  end

  assign entry_o = mem_q[rd_sel_i][17:0];
endmodule
