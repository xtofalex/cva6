# keplertech/ — verification kit for the `insn_sizedep` change

Evidence for commit 2d36e6d1 *core: Remove useless (?) IS_XLEN64 guards* (branch `insn_sizedep`),
built with the Kepler/Naja tools. The status report is **[STATUS.md](STATUS.md)**.

| Tool | Version | Used for |
|---|---|---|
| kepler-formal | 1.4.0 (PyPI), with its bundled najaeda | sequential equivalence (SEC) of the old vs new RTL |
| najaeda | the copy bundled in kepler-formal 1.4.0 for SEC; 0.8.12 (PyPI) for the synthesis flow | SystemVerilog elaboration, structural Verilog export |
| Yosys | 0.70 | synthesis of the naja export to generic gates (`synth -flatten`) |
| Verilator | 5.052 | CVA6 `rtl-lint` |

## Layout

```
scripts/common.py        reference / candidate source sets (file overlays on Flist.cva6), raw najaeda loading
scripts/sec_units.py     kepler-formal SEC of alu, mult, multiplier (wrapped as in cva6_pipeline), per target
scripts/area.py          naja export + Yosys synthesis, gate counts ref vs cand, per unit or whole core
scripts/alu_variant.py   alu.sv with some guards restored: RV32 gate counts, SEC of the suggested variant
scripts/sec_core.py      kepler-formal SEC of the whole core (cva6_example_<hier>), per target
scripts/core_summary.py  merges the per-target whole-core results into results/sec_core.json
scripts/lint_compare.py  CVA6 rtl-lint per-rule counts, reference vs candidate
scripts/undriven_nets.py nets read but never driven, per elaborated module
run_core.sh              the full-core SEC runs
run_lint.sh              CVA6 rtl-lint on every target, reference and commit
results/                 JSON results (build/ holds the scratch, untracked)
```

Two source sets are compared: **ref** (2c4f9f45, the parent of the commit, on `main`) and **cand**
(2d36e6d1). Only the three files the commit touches differ: `core/alu.sv`, `core/mult.sv`,
`core/multiplier.sv`.

## Reproduce

```sh
python3 -m venv .venv && .venv/bin/pip install kepler-formal==1.4.0 najaeda==0.8.12
./cook.py git-dependencies     # submodules + their patches (HPDcache needs one)
cd keplertech/scripts
../../.venv/bin/python sec_units.py fpga_linux_cv32a6        # and fpga_linux_cv64a6
../../.venv/bin/python area.py fpga_linux_cv32a6 alu         # mult, multiplier; fpga_linux_cv64a6
../../.venv/bin/python area.py cv32a65x cva6_example_obi     # whole core, long
../../.venv/bin/python alu_variant.py                        # after area.py fpga_linux_cv32a6 alu
cd ..
./run_lint.sh <python with flows/requirements.txt>
./run_core.sh ../.venv 2       # long: full-core SEC on two RV32 targets
../.venv/bin/python scripts/core_summary.py
../.venv/bin/python scripts/undriven_nets.py cv32a65x [--standalone]
```

The scripts use only the raw naja API: each design is elaborated into its own `NLDB` and passed to
`verify_designs` as a raw `SNLDesign`. `area.py` uses the standalone najaeda: the
`applyConstantPropagation` of the naja bundled in kepler-formal 1.4.0 (0.8.5) crashes on these
designs, and the synthesis flow only needs elaboration and `dumpGateLevelVerilog`.

## Known CVA6 issue: `ypb_zcmt_req_o` is undriven when `RVZCMT` = 0

This is in CVA6 `main`, not in the commit, and is present in both ref and cand. It is
listed here because it keeps 83 `noc_req_o` outputs out of the whole-core equivalence proof.

**What happens**

1. `core/id_stage.sv:223–254` instantiates `zcmt_decoder`, the only driver of the `ypb_zcmt_req_o` output
   port, under `if (CVA6Cfg.RVZCMT)`. The `else` branch (line 248) ties the other zcmt signals
   (`instruction_zcmt`, `is_illegal_zcmt`, `is_compressed_zcmt`, `stall_macro_deco_zcmt`, `jump_address`)
   but not `ypb_zcmt_req_o`, so with `RVZCMT` = 0 the whole port is left undriven.
2. `core/cva6.sv:329` connects it to `ypb_zcmt_req`. Two blocks read that signal:
   - with `MemSubsystem` = `MEM_OBI`, `cva6_obi_adapter_subsystem` (`core/cva6.sv:378`) copies its fields
     (`preq`, `paddr`, `we`, `be`, `wdata`, `aid`, `bufferable`, `cacheable`, `access_type`, `rready`, and the
     parity bits `!preq`, `!rready`) into `obi_zcmt_req`
     (`core/cache_subsystem/cva6_obi_adapter_subsystem.sv:299–319`), which drives the top-level output
     `noc_req_o.obi_zcmt_req` (line 176);
   - `perf_counters` (`core/cva6_pipeline.sv:1274`), on every memory subsystem, ORs `ypb_zcmt_req_i.vreq`
     into the L1 D-cache access event (`core/perf_counters.sv:138`); in 4-state simulation that event can be X whenever
     the other requests are idle.
3. So on these targets part of `noc_req_o` is X, including the OBI `req` of the zcmt port.

**Affected targets** (`MEM_OBI` and `RVZCMT` = 0): cv32a60x, cv32a65x, profile_perf32_obi,
profile_rvi20u32, profile_rvi20u64, summit_barredesecrins, summit_dammastock, summit_grandparadis.
Targets with `RVZCMT` = 1 drive the port. On the HPDcache targets the zcmt requester only exists when
`RVZCMT` = 1 (`core/cache_subsystem/cva6_hpdcache_subsystem.sv:309`), so the undriven request should not
reach their outputs; that was not checked formally. The `perf_counters` event above is affected on every
target with `RVZCMT` = 0 and performance counters.

**Evidence**

- `scripts/undriven_nets.py cv32a65x` reports `id_stage.ypb_zcmt_req_o: 130 bit(s)` read but never
  driven ([results/undriven_cv32a65x.json](results/undriven_cv32a65x.json)). The naja bundled in
  kepler-formal (0.8.5) and najaeda 0.8.12 (`--standalone`) give identical results, so this comes from the
  RTL, not from the elaboration.
- In whole-core SEC (`run_core.sh`), kepler-formal skips 83 `noc_req_o` bits on cv32a65x and
  profile_perf32_obi with "its iso has no drivers"; their cones end at the parity inverters and field
  copies in `cva6_obi_adapter_subsystem`. X on both sides cannot be proved equal, so no tool update will
  cover these outputs.

**Suggested fix (upstream CVA6, separate from this change)**: tie the port in the `else` branch
of `core/id_stage.sv`:

```systemverilog
    end else begin
      assign instruction_zcmt      = instruction_rvc;
      assign is_illegal_zcmt       = is_illegal_rvc;
      assign is_compressed_zcmt    = is_compressed_rvc;
      assign stall_macro_deco_zcmt = '0;
      assign jump_address          = '0;
      assign ypb_zcmt_req_o        = '0;  // no zcmt request without Zcmt
    end
```

With `preq` = 0 the OBI zcmt port then shows a defined idle request.
