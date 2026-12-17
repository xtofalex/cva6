# Status: `IS_XLEN64` guard removal (commit 2d36e6d1)

Checked: branch `insn_sizedep` at 2d36e6d1 *core: Remove useless (?) IS_XLEN64 guards*. **ref** is its
parent 2c4f9f45 (on `main`) and **cand** is 2d36e6d1, so the two differ only by the commit: `core/alu.sv`,
`core/mult.sv`, `core/multiplier.sv`.

## Summary

1. **RV64: no change.** `alu`, `mult` and `multiplier` are formally equivalent to the reference.
2. **RV32: no change for any instruction the core can issue.** `mult` and `multiplier` are equivalent for
   every operation. The `alu` differs only on the W operations (`ADDW` … `SRAW`, `SH1ADDUW` … `SH3ADDUW`),
   which `decoder.sv` emits only under `CVA6Cfg.IS_XLEN64`; with those excluded it is equivalent.
3. **RV32 synthesis does not remove the ALU code.** After synthesis the RV32 `alu` is 157 gates (4%) larger.
   `mult` and `multiplier` synthesize to exactly the same gate count: their guards were indeed useless.
4. **A guarded `alu.sv` keeps the flat `case` at no cost:** putting `CVA6Cfg.IS_XLEN64` back into six terms
   of the commit's `alu.sv` gives the reference gate count, and is proved equivalent to the reference
   on RV32 and RV64.
5. **Whole core: no difference found.** Sequential equivalence of complete RV32 cores finds no mismatch.
   Whole-core RV32 synthesis (cv32a65x) is 132 gates (0.4%) larger with the commit.
6. **Lint: two new width warnings on RV64.** All 36 targets pass the CVA6 lint baseline before and after
   the commit. The two new `$signed(x[31:0])` assignments in `alu.sv` add one `WIDTHEXPAND` each on every
   RV64 target; an explicit `CVA6Cfg.XLEN'()` cast removes them.

## 1. Unit behaviour (kepler-formal SEC, `scripts/sec_units.py`)

Each unit is wrapped with `CVA6Cfg` and `fu_data_t` built as in `cva6_example_obi` / `cva6_pipeline`, then
checked twice: with every `fu_op` value at its input (*all ops*), and with the 13 operations the commit
un-guards replaced by `ADD` when `IS_XLEN64` = 0 (*RV32-reachable*: what an RV32 decoder can issue).

| Unit | `fpga_linux_cv32a6`, all ops | RV32-reachable | `fpga_linux_cv64a6`, all ops | RV32-reachable |
|---|---|---|---|---|
| `alu` | different | **equivalent** | **equivalent** | **equivalent** |
| `mult` (with `serdiv`, `multiplier`) | **equivalent** | **equivalent** | **equivalent** | **equivalent** |
| `multiplier` | **equivalent** | **equivalent** | **equivalent** | **equivalent** |

The RV32 `alu` counterexample is `SH1ADDUW`: the reference returns 0, the commit returns the adder result.
The un-guarded operations are reachable only from `decoder.sv`'s `OpcodeOp32` and `OpcodeOpImm32` blocks,
both inside `if (CVA6Cfg.IS_XLEN64)`, so on RV32 they never reach the ALU.
On RV32, `mult` is equivalent even with every operation reachable: there `$signed(x[31:0])` and `x` have the
same width, so the word paths compute what the full-width paths compute.

## 2. Does synthesis remove it? (`scripts/area.py`)

naja elaborates each side and exports structural Verilog; Yosys 0.70 `synth -flatten` maps it to generic
gates and flip-flops. The units are wrapped as above with every operation reachable: inside the core the
operation comes from the issue registers, and synthesis does not know which values they can hold.

| Unit | `fpga_linux_cv32a6` ref → cand | `fpga_linux_cv64a6` ref → cand |
|---|---|---|
| `alu` | 3,961 → **4,118 (+157)** | 10,158 → 10,124 (−34) |
| `mult` | 10,696 → 10,696 | 36,376 → 36,376 |
| `multiplier` | 8,673 → 8,673 | 32,634 → 32,634 |

The RV32 `alu` growth is not a synthesis weakness: section 1 shows that the commit's RV32 `alu` computes
something new for the W operations, so any correct synthesis of the module must keep it. Removing it would
need the knowledge that the operation register never holds a W operation, which synthesis does not derive.
(The −34 on RV64 is synthesis noise between two proved-equivalent ALUs.)

Whole core, `cva6_example_obi` on cv32a65x (`area.py cv32a65x cva6_example_obi`): 32,568 → **32,700 gates
(+132, +0.4%)**, of which 1,549 → 1,557 flip-flops. This is the same order as the ALU growth; synthesis
does not remove the code at core level either. The flip-flop count moves by 8 although none of the three
units gains a flip-flop: an indirect effect of the different logic on Yosys's register optimizations,
not investigated further.

## 3. Which ALU guards are needed (`scripts/alu_variant.py`)

Variants of the commit's `alu.sv`, RV32 gate counts:

| `alu.sv` | Gates |
|---|---|
| ref (2c4f9f45) | 3,961 |
| cand (the commit) | 4,118 |
| cand + guards on `SLLW`/`SRAW` in `shift_left`/`shift_arithmetic` | 4,126 |
| cand + `if (CVA6Cfg.IS_XLEN64)` in the W items of the result `case` | 4,059 |
| cand + both | **3,956** |

Both are needed. The last variant ([results/alu_guarded.diff](results/alu_guarded.diff)) keeps the commit's
single flat `case` and is proved **equivalent to the reference** with every operation reachable, on
`fpga_linux_cv32a6` and `fpga_linux_cv64a6`:

```systemverilog
  assign shift_left = (fu_data_i.operation == SLL) | (CVA6Cfg.IS_XLEN64 && fu_data_i.operation == SLLW);
  assign shift_arithmetic = (fu_data_i.operation == SRA) | (CVA6Cfg.IS_XLEN64 && fu_data_i.operation == SRAW);
  ...
      ADDW, SUBW: if (CVA6Cfg.IS_XLEN64) result_o = CVA6Cfg.XLEN'($signed(adder_result[31:0]));
      SH1ADDUW, SH2ADDUW, SH3ADDUW: if (CVA6Cfg.IS_XLEN64) result_o = adder_result;
      SLLW, SRLW, SRAW:
      if (CVA6Cfg.IS_XLEN64) result_o = CVA6Cfg.XLEN'($signed(shift_result32[31:0]));
```

The `CVA6Cfg.XLEN'()` casts do not change the logic; they remove the two lint warnings of section 4.

## 4. CVA6 `rtl-lint` (Verilator), ref → cand

All 36 targets pass the lint baseline, before and after the commit. RV32 targets are unchanged. Each of
the 19 RV64 targets gets 2 more `WIDTHEXPAND` warnings (for example fpga_linux_cv64a6 208 → 210,
profile_perf64_axi 207 → 209), both from the commit's new lines in `core/alu.sv`:

- line 304, `ADDW, SUBW: result_o = $signed(adder_result[31:0]);`
- line 308, `result_o = $signed(shift_result32[31:0]);`

Verilator warns that a 32-bit signed value is assigned to the 64-bit `result_o`. The sign extension is
intended and correct (RV64 is proved equivalent); writing it as `CVA6Cfg.XLEN'($signed(...))`, as
`amo_buffer.sv:146` does, removes both warnings: with the suggested `alu.sv` of section 3,
fpga_linux_cv64a6 is back to 208 and fpga_linux_cv32a6 is unchanged.

The run used Verilator 5.052; CVA6 pins 5.050. All targets are in [results/lint.json](results/lint.json).

## 5. Whole core (sequential equivalence, `cva6_example_obi`)

| Target | Result | Outputs proved |
|---|---|---|
| summit_dammastock | no mismatch | 741 / 1,043 |
| profile_perf32_obi | no mismatch | 738 / 1,053 |

No output was found to differ. Both are RV32 targets, where the W operations would matter; on RV64 the
units are proved equivalent outright (section 1). What keeps the remaining outputs unproved is the same
as for the reference itself and unrelated to the commit:

- **SRAMs (summit_dammastock, 302 outputs).** Every unproved output depends on a `tc_sram_wrapper` in
  the shared TLB, which the checker cannot model. Cutting at the SRAMs (`sec_core.py --sram-boundary`)
  stops on kepler-formal #341, as does cv32a65x; those runs are left out of `run_core.sh`.
- **Undriven RTL (profile_perf32_obi, 83 outputs).** With `RVZCMT` = 0, `id_stage` leaves `ypb_zcmt_req_o`
  undriven, and `cva6_obi_adapter_subsystem` copies it to `noc_req_o.obi_zcmt_req`: X in both designs.
  Details and a suggested upstream fix: [README.md](README.md#known-cva6-issue-ypb_zcmt_req_o-is-undriven-when-rvzcmt--0).
- **Out-of-range select (profile_perf32_obi, 232 outputs).** `core/csr_regfile.sv:987` can select past
  the end of a 512-bit vector, which is X; the outputs behind it, through `perf_counters`, are skipped.

Verdicts are in [results/sec_core.json](results/sec_core.json).

## Suggestions for the pull request

- **Keep the `mult.sv` and `multiplier.sv` changes:** proved equivalent on RV32 and RV64, and gate-for-gate
  identical after RV32 synthesis.
- **In `alu.sv`, keep the flat `case` but restore the guards** as in section 3, or the RV32 ALU grows by about
  4% (0.4% of a whole cv32a65x core). The same change adds the `CVA6Cfg.XLEN'()` casts that keep RV64 lint
  at its current count. The commit message asks exactly this question; the answer is that synthesis cannot remove this code
  on its own.
- **Say in the PR** that on RV32 the ALU's result for a W operation changes only for operations the decoder
  never issues (with the guarded variant it does not change at all).

## Reproduce

See [README.md](README.md). Results are in [results/](results/).
