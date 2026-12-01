# CVA6 with Kepler-Formal (status: blocked by kepler-formal#335)

Is CVA6 a good candidate for [Kepler-Formal](https://github.com/keplertech/kepler-formal)
and kepler-formal-action? Method, as in the other studies: SEC of the latest version
against itself, then each recent commit against its parent, to see whether the tool
would have told something useful about past changes.

Design: unmodified CVA6 (fork of upstream, HEAD `f6a6b9d5b`, 2026-12-01), top
`cva6_example_obi` (the lint/Spyglass top), target **`cv32a65x`** (superscalar
RV32IMCB+Zcb, M-mode only, 8 PMP entries, OBI memory, no MMU/S/U/H/A/F/Zcmp/Zcmt/debug;
the configuration that reached TRL5 at `cv32a60x-v6.0.0`). File list: the target's own
`Flist.cva6`, flattened (232 files). Reset: 3 cycles `rst_ni=0`.

## Status

| Check | Result | Log |
|---|---|---|
| Elaboration (naja SV frontend) | 232 files, **0 errors, 0 unsupported constructs**; ~40 s per design | `results/*/naja_sv_diagnostics.log` |
| Latest vs latest, kepler-formal `main` `3f1648b` (Release) | **602/1041 outputs proved, 439 skipped**; 135 s, 2.6 GB | `results/head_vs_head_cv32a65x_kfmain` |
| Same, earlier binary (Debug, `3f1648b` + #333 WIP) | identical result; 916 s, 1.9 GB | `results/head_vs_head_cv32a65x` |
| 18 commits vs parent | all partial (602 or 650/1041), **no counterexample**, including the 4 expected to differ | `results/hist_*` |

**The 1041 outputs:** 778 bits `noc_req_o` (OBI memory request), 257 `cvxif_req_o`,
4 `dcls_alarm_o`, 2 `rvfi_probes_o` (RVFI is a 1-bit `logic` at this top).

**The 439 skipped outputs** (312 `noc_req_o`, 127 `cvxif_req_o`) all come from one
state bit, `mem_q[0].sbe.ex.valid` of the scoreboard (`core/scoreboard.sv:319-328`),
whose input kepler-formal reports as "iso has no drivers during cloud expansion". In
the naja netlist that bit is driven and its whole fan-in cone (9625 cells) has no
undriven net: the driver is lost inside kepler-formal. Reported as
[kepler-formal#335](https://github.com/keplertech/kepler-formal/issues/335);
details in [`kf_issues/sb_d_nodriver/REPRO.md`](kf_issues/sb_d_nodriver/REPRO.md).

## History: each commit vs its parent, `cv32a65x`

Expectations written in `commits.txt` before running. Binary: Debug, `3f1648b` + #333
WIP (same skip behaviour as `main`, see above); about 15 min per run (Release: ~2.5 min).

| Commit | Date | Change | Expected on cv32a65x | Result |
|---|---|---|---|---|
| `68f31ecb4` | 11-30 | abort cancelled slot-1 mult at mispredict | differs (superscalar) | 602 proved, no cex |
| `ad99b0f6e` | 12-01 | flush after PMP CSR writes | differs (PMP) | 602 proved, no cex |
| `00bb5e087` | 11-26 | PMP priority of unlocked entries in M-mode | differs (PMP) | 602 proved, no cex |
| `03a9cd39f` | 10-13 | RVFI store data from the store access | differs on RVFI only | 650 proved, no cex |
| `9a21a9310` | 11-26 | HARDWARE_ERROR only for a retiring load | ? | 602 proved, no cex |
| `f6a6b9d5b` | 12-01 | HPDcache write-buffer timeout | equal (no HPDcache) | 602 proved, no cex |
| `e8747559e` | 12-01 | HFENCE illegal in V=1 | equal (no H) | 602 proved, no cex |
| `4e6e8b371` | 12-01 | misaligned LR exception code | equal (no A) | 602 proved, no cex |
| `a8ba697c4` | 12-01 | page fault before PMP fault | equal (no MMU) | 602 proved, no cex |
| `172187fb7` | 12-01 | MPRV/MPV translation | equal (no MMU, no U) | 602 proved, no cex |
| `e8bcc633d` | 12-01 | stale JVT | equal (no Zcmt) | 602 proved, no cex |
| `34f21833c` | 12-01 | LR checked as a load in MMU/PMP | equal (no A) | 602 proved, no cex |
| `715ca9588` | 11-24 | fpu_wrap gating on FPU config | equal (no FPU) | 602 proved, no cex |
| `b6b0319c0` | 11-24 | aes64ks1i rnum | equal (RV32) | 602 proved, no cex |
| `0994825cb` | 11-24 | HLV/HSV/CBO fixed fields | equal (no H, no Zicbom) | 602 proved, no cex |
| `a045ac6d3` | 10-19 | ALU operands through local signals | equal (refactor) | 650 proved, no cex |
| `673e15b4d` | 10-16 | reset assignments of the load buffer | equal (refactor) | 650 proved, no cex |
| `306db18c4` | 10-23 | remove accelerator dispatcher, unused ports | equal (dead logic) | 650 proved, no cex |

**Reading:** no commit can be called equal or different yet. The changes expected to
matter (PMP, mult abort) act on the memory requests, whose outputs are exactly the
skipped ones; "no counterexample on the proved outputs" says nothing about them. The
RVFI change cannot be seen at this top at all. Older commits (October) get 650
outputs checked instead of 602: the skipped set depends on the version.

## Assessment

- **Good candidate:** public, very active (186 RTL commits since September, 8 merged on
  2026-12-01 alone), one RTL for many configurations, and most fixes touch features
  absent from a given product. "Does this PR change `cv32a65x`?" is exactly the question
  a kepler-formal-action check would answer, at ~2–3 min per comparison (Release).
- **Not usable yet:** blocked by kepler-formal#335. Once fixed, rerun
  `run_history.sh` unchanged.
- **To add later:** a top that exposes RVFI (RVFI-only changes), other targets
  (`cv32a60x`, `cv64a6_openpiton`), and the expected-equal commits on a target where the
  feature is present (they must then differ).

## Layout and reproduction

| Path | Content |
|---|---|
| `gen_flist.py <checkout> <target> <Flist> <out.f>` | flattens a CVA6 file list (env vars, nested `-F`) |
| `prepare_rev.sh <rev> [target]` | worktree of a commit in `worktrees/` with its submodules (local clones), writes `cfg/<hash>_<target>.f` |
| `run_sec.sh <name> <f1> <f2> [args]` | one SEC run; `results/<name>/run.log`, `status.txt` (command, version, time, memory); `KF=`, `CAP=`, `TOP=` |
| `commits.txt`, `run_history.sh` | commit list with expectations; runs each commit vs its parent |
| `naja_probe.py`, `cone_undriven.py` | najaeda probes: instance source and drivers; undriven nets in a fan-in cone |
| `kf_issues/sb_d_nodriver/` | kepler-formal#335 notes and the reduced model `sb.sv` (proves fully) |
| `tools/kepler-formal/` | Release build of kepler-formal `main` (not committed) |

```sh
python3 gen_flist.py .. cv32a65x Flist.cva6 cfg/head_cv32a65x.f
KF=$PWD/tools/kepler-formal/build/src/bin/kepler-formal \
  ./run_sec.sh head_vs_head_cv32a65x_kfmain cfg/head_cv32a65x.f cfg/head_cv32a65x.f
./run_history.sh            # all of commits.txt, one at a time, CAP=3600 s each
```

najaeda scripts: `PYTHONPATH=<kepler-formal>/build/src/bin:<kepler-formal>/thirdparty/naja/src/najaeda`.

**Compressed reports:** `boundary_terms.txt` and `skipped_no_driver_pos.txt` of each run are stored as `.xz`.
