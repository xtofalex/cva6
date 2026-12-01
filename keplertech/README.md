# Formal equivalence checking of CVA6 commits with Kepler-Formal

**Status:** incomplete. The tool currently checks only part of the core's outputs, because
of a tool bug ([kepler-formal#335](https://github.com/keplertech/kepler-formal/issues/335)).

## The question

[CVA6](https://github.com/openhwgroup/cva6) is one RISC-V core RTL, built into many
configurations (*targets*). Most commits change a feature that only some targets have:
the hypervisor, the MMU, the FPU, a cache. For a given target, a question that review
and simulation answer only indirectly is:

> **Does this commit change the behaviour of my configuration at all?**

[Kepler-Formal](https://github.com/keplertech/kepler-formal) is an open-source
equivalence checker. Its *sequential equivalence check* (SEC) takes two versions of a
design, starts both from reset, and tries to **prove** that their outputs are identical
on every clock cycle, for every possible input sequence. For each output, the result is
one of:

- **proved**: the two versions can never differ on this output;
- **counterexample**: an input sequence that makes them differ, i.e. a behaviour change;
- **skipped / inconclusive**: the tool could not decide.

Applied to a commit and its parent, SEC answers the question above: everything proved
means the commit does not change that configuration; a counterexample shows how it does.

This directory tries that on recent CVA6 history, and records what works and what does not.

## Setup

- **Design:** unmodified CVA6, `main` at `f6a6b9d5b` (2026-12-01), with its submodules.
- **Configuration:** `cv32a65x`, the superscalar 32-bit embedded core maintained by Thales:
  RV32IMC with bit manipulation (B) and Zcb, machine mode only, 8 PMP entries (physical
  memory protection), OBI memory bus, no caches. It has **no** MMU, no supervisor/user
  modes, no hypervisor, no atomics (A), no FPU, no Zcmp/Zcmt, no debug module.
- **Top module:** `cva6_example_obi`, the one CVA6's own lint flow uses for this target.
  Its outputs are the memory requests (`noc_req_o`, 778 bits), the coprocessor
  interface (`cvxif_req_o`, 257 bits), alarms (`dcls_alarm_o`, 4 bits) and a 2-bit
  verification port: 1041 output bits in total.
- **Sources:** the target's own file list (`config/target/cv32a65x/Flist.cva6`, 232 files).
- **Reset:** 3 cycles with `rst_ni` low, then free inputs.
- **Tool:** Kepler-Formal `main` `3f1648b` (naja `cb142398`).

## Results

### Reading the design

The 232 files load without any change: **0 errors, 0 unsupported constructs**, about
40 s per version.

### Latest version against itself

Comparing a design with itself must prove every output. It does not:

| | Outputs proved | Skipped | Time | Memory |
|---|---|---|---|---|
| `f6a6b9d5b` vs `f6a6b9d5b` | **602 / 1041** | 439 | 135 s | 2.6 GB |

All 439 skipped outputs (312 bits of `noc_req_o`, 127 of `cvxif_req_o`) depend on a
single register bit: `mem_q[0].sbe.ex.valid` in the scoreboard
(`core/scoreboard.sv:319-328`, the "exception valid" flag of entry 0). The tool reports
that the logic feeding this bit has no driver ("iso has no drivers during cloud
expansion") and drops every output that depends on it.

This is a bug in Kepler-Formal, not in CVA6: in the netlist the tool builds from the RTL,
that bit is driven, and its whole input logic (9625 cells, back to registers and
primary inputs) has no undriven signal. The driver is lost later, inside the tool.
Reported as [kepler-formal#335](https://github.com/keplertech/kepler-formal/issues/335);
notes in [`kf_issues/sb_d_nodriver/REPRO.md`](kf_issues/sb_d_nodriver/REPRO.md).

### 18 recent commits, each against its parent

For each commit, the expected outcome on `cv32a65x` was written down **before** running
(`commits.txt`), from what the commit changes and what the configuration contains.

| Commit | Date | Change | Expected on `cv32a65x` | Result |
|---|---|---|---|---|
| `68f31ecb4` | 2026-11-30 | abort a cancelled multiply in the second issue slot on a mispredict | **changes** (superscalar) | 602 proved, no counterexample |
| `ad99b0f6e` | 2026-12-01 | flush the pipeline after a PMP register write | **changes** (has PMP) | 602 proved, no counterexample |
| `00bb5e087` | 2026-11-26 | priority of unlocked PMP entries in machine mode | **changes** (has PMP) | 602 proved, no counterexample |
| `03a9cd39f` | 2026-10-13 | store data reported on the verification port | changes the verification port only | 650 proved, no counterexample |
| `9a21a9310` | 2026-11-26 | report a bus error only for a load that retires | unknown | 602 proved, no counterexample |
| `f6a6b9d5b` | 2026-12-01 | HPDcache write-buffer timeout | unchanged (no cache) | 602 proved, no counterexample |
| `e8747559e` | 2026-12-01 | HFENCE illegal in virtualised mode | unchanged (no hypervisor) | 602 proved, no counterexample |
| `4e6e8b371` | 2026-12-01 | exception code of a misaligned LR | unchanged (no atomics) | 602 proved, no counterexample |
| `a8ba697c4` | 2026-12-01 | page fault reported before a PMP fault | unchanged (no MMU) | 602 proved, no counterexample |
| `172187fb7` | 2026-12-01 | MPRV/MPV address translation | unchanged (no MMU, no user mode) | 602 proved, no counterexample |
| `e8bcc633d` | 2026-12-01 | stale JVT register after a CSR write | unchanged (no Zcmt) | 602 proved, no counterexample |
| `34f21833c` | 2026-12-01 | LR checked as a load by MMU and PMP | unchanged (no atomics) | 602 proved, no counterexample |
| `715ca9588` | 2026-11-24 | FPU decoding gated on the FPU configuration | unchanged (no FPU) | 602 proved, no counterexample |
| `b6b0319c0` | 2026-11-24 | reserved field of `aes64ks1i` | unchanged (32-bit) | 602 proved, no counterexample |
| `0994825cb` | 2026-11-24 | fixed fields of HLV/HSV and CBO instructions | unchanged (no hypervisor, no Zicbom) | 602 proved, no counterexample |
| `a045ac6d3` | 2026-10-19 | ALU operands read through local signals | unchanged (refactoring) | 650 proved, no counterexample |
| `673e15b4d` | 2026-10-16 | reset assignments of the load buffer | unchanged (refactoring) | 650 proved, no counterexample |
| `306db18c4` | 2026-10-23 | remove the accelerator dispatcher and unused ports | unchanged (unused logic) | 650 proved, no counterexample |

**What this shows: nothing yet, in either direction.**

- The commits expected to change `cv32a65x` (PMP, multiply abort) act on which memory
  requests the core issues. Those are exactly the outputs the bug above removes from the
  check, so "no counterexample" on the remaining outputs says nothing about them.
- For the same reason, the commits expected to leave `cv32a65x` unchanged cannot be
  confirmed: 439 outputs are not checked.
- The verification-port change (`03a9cd39f`) cannot be seen at this top, where the
  verification port is only 2 bits wide.
- Commits from October get 650 outputs checked instead of 602: how many outputs are lost
  to the bug depends on the version.

Runs took about 15 min each with a debug build of the tool; the release build takes
about 2.5 min for the same comparison.

## Next steps

1. Once kepler-formal#335 is fixed, rerun the same 18 comparisons (`run_history.sh`,
   unchanged). With all 1041 outputs checked, each commit gets a definite answer for
   `cv32a65x`, and the predictions in the table can be confirmed or refuted.
2. Use a top that exposes the full verification port (RVFI), so that changes visible
   only there can be checked.
3. Repeat on other targets (`cv32a60x`, `cv64a6_openpiton`), and check the commits
   expected to leave `cv32a65x` unchanged on a target that has the feature: there,
   they must show a counterexample.

## Files and reproduction

| Path | Content |
|---|---|
| `gen_flist.py <checkout> <target> <Flist> <out.f>` | flattens a CVA6 file list (expands `${CVA6_REPO_DIR}`, `${HPDCACHE_DIR}`, `${TARGET_CFG}`, inlines nested `-F` lists) |
| `prepare_rev.sh <rev> [target]` | checks out a commit in `worktrees/` with its submodules and writes its file list `cfg/<hash>_<target>.f` |
| `run_sec.sh <name> <f1> <f2> [args]` | one comparison; writes `results/<name>/run.log` and `status.txt` (command, tool version, time, memory, verdict). `KF=` tool binary, `CAP=` time limit in s, `TOP=` top module |
| `commits.txt`, `run_history.sh` | the commit list with expected outcomes; runs each commit against its parent |
| `naja_probe.py`, `cone_undriven.py` | netlist inspection scripts (najaeda) used to locate the bug: source line and drivers of a cell, undriven signals in the input logic of a register bit |
| `kf_issues/sb_d_nodriver/` | notes for kepler-formal#335, and `sb.sv`, a small model of the scoreboard logic that the tool proves fully (it does not reproduce the bug) |
| `results/` | one directory per comparison |

Generated file lists (`cfg/*.f`), worktrees and the tool build (`tools/`) are not committed.

```sh
cd keplertech
python3 gen_flist.py .. cv32a65x Flist.cva6 cfg/head_cv32a65x.f
KF=<path to kepler-formal> ./run_sec.sh head_vs_head_cv32a65x_kfmain cfg/head_cv32a65x.f cfg/head_cv32a65x.f
./run_history.sh        # all of commits.txt, one at a time, 1 h limit each
```

The netlist scripts need najaeda on `PYTHONPATH`, for example the build shipped with
Kepler-Formal: `<kepler-formal>/build/src/bin` and `<kepler-formal>/thirdparty/naja/src/najaeda`.

**Results directories:** `head_vs_head_cv32a65x_kfmain` is the release build of
Kepler-Formal `main`. `head_vs_head_cv32a65x` and `hist_*` used an earlier debug build of
the same revision with an unmerged addition (counterexample reports,
[kepler-formal#333](https://github.com/keplertech/kepler-formal/pull/333)); it skips
exactly the same 439 outputs. Each run's `boundary_terms.txt` and
`skipped_no_driver_pos.txt` are stored compressed (`.xz`).
