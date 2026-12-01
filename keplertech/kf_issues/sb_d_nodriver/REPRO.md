# kepler-formal: "iso has no drivers during cloud expansion" on CVA6, self-SEC

**Status:** open, reported as [kepler-formal#335](https://github.com/keplertech/kepler-formal/issues/335) (request: name the driverless iso). Seen first with a Debug build of `3f1648b` plus uncommitted #333 work; confirmed on plain `main` `3f1648b` (naja `cb142398`, Release, `tools/kepler-formal`): same 439 skipped outputs, same root, 135 s, 2.6 GB (`results/head_vs_head_cv32a65x_kfmain`).

## Symptom

SEC of CVA6 `cva6_example_obi` (target `cv32a65x`, upstream `f6a6b9d5b`) against
itself proves 602/1041 outputs; the other 439 (all 312 bits of `noc_req_o`, the
OBI memory request, and 127 bits of `cvxif_req_o`) are skipped:

    Sequential terminal `D` was skipped because its iso has no drivers during cloud expansion

Every skip chain ends at one state bit: `Q[42]` of the 2200-bit register
`issue_stage_i.i_scoreboard` instance id 6873 (`naja_dffrn__w2200`,
`core/scoreboard.sv:319-328`, `mem_q`). Bit 42 is `mem_q[0].sbe.ex.valid`.

## What is ruled out

* The SV frontend: in the naja netlist (najaeda from the same kepler-formal build),
  `D[42]` is driven (assign <- `naja_mux2__w2200` from `scoreboard.sv:173-183`),
  and the whole combinational fan-in cone of `D[42]` (9625 cells, 23995 nets, up to
  flops and primary inputs) has **no** undriven net once constant nets are excluded
  (`cone_undriven.py`, output in `results/probe/cone_undriven_sb6873_D42.txt`).
  The driverless iso therefore appears in kepler-formal's own netlist
  processing (DNL isos after its pre-SEC transformations), not in the elaboration.
* The RTL pattern alone: `sb.sv` here (packed-struct array, `mem_n = mem_q`
  default, indexed whole-entry and sub-struct writes, flush loop, `always_ff` with
  `mem_q <= mem_n` plus an indexed partial override) proves 18/18 outputs.

## Reproduce (public design)

    cd cva6/keplertech
    python3 gen_flist.py .. cv32a65x Flist.cva6 cfg/head_cv32a65x.f
    KF=$PWD/tools/kepler-formal/build/src/bin/kepler-formal ./run_sec.sh head_vs_head_cv32a65x_kfmain cfg/head_cv32a65x.f cfg/head_cv32a65x.f   # Release: 135 s, 2.6 GB

The message comes from `src/clauses/SNLLogicCloud.cpp:1552`.
Next step: print the DNL iso id and terminal reported by `reportCloudSkippedRoot`
for this cone (the reported `input`, not only the seed) to find which net loses its driver.
