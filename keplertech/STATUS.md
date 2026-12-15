# Status: `be_gen` / `size_gen` unification (commit b4508d7f)

Checked: branch `byte_enable` at f4b5c487, which merges `main` (5e35003e) into commit b4508d7f
*include/ariane_cfg: Unify be_gen and size_gen*. **ref** is 5e35003e and **cand** is f4b5c487, so the two
differ only by the commit.

## Summary

1. **`size_gen` is unchanged.** On RV32 and RV64 the new `size_gen` is formally equivalent to the old
   `size_gen`/`size_gen_32` for every byte enable.
2. **`be_gen` is unchanged for every access CVA6 issues.** It is formally equivalent to the old
   `be_gen`/`be_gen_32` for all naturally aligned accesses. It differs only on misaligned full-width accesses,
   which the LSU traps: it now returns 0 where the old version returned all-ones.
3. **Lint improves slightly.** CVA6 `rtl-lint` reports 1–3 fewer Verilator width warnings on every target,
   and no new ones. All 36 targets pass the lint baseline before and after the commit.
4. **Whole core: no difference found.** Sequential equivalence on complete cores finds no mismatch.
   The proof is not complete yet (see below).

## 1. Function behaviour

### Exhaustive simulation (Verilator, every input)

| XLEN | `be_gen` inputs | `size_gen` inputs | `be_gen` ref vs cand | `size_gen` ref vs cand |
|---|---|---|---|---|
| 32 | 16 | 16 | 3 differ | identical |
| 64 | 32 | 256 | 7 differ | identical |

Every `be_gen` difference is a misaligned full-width access:

| XLEN | Access | Old `be` | New `be` |
|---|---|---|---|
| 32 | word (`size` = 2) at address 1, 2, 3 | `4'hF` | `4'h0` |
| 64 | doubleword (`size` = 3) at address 1 … 7 | `8'hFF` | `8'h00` |

`load_store_unit` (`data_misaligned_detection`) raises a load or store address-misaligned exception for
exactly these accesses, so their byte enables never reach memory. The other two callers, `amo_buffer` and
`cva6_ptw`, only issue aligned accesses (a misaligned AMO traps in the LSU as well).

### Formal equivalence (kepler-formal SEC through `harness/fn_top.sv`)

| Output | What it checks | `fpga_linux_cv32a6` | `fpga_linux_cv64a6` |
|---|---|---|---|
| `be_o` | `be_gen`, all inputs | different | different |
| `size_o` | `size_gen`, any byte enable | **equivalent** | **equivalent** |
| `be_aligned_o` | `be_gen`, naturally aligned accesses | **equivalent** | **equivalent** |
| `size_rt_o` | `size_gen(be_gen(addr, size))`, all inputs | different | different |
| `size_rt_aligned_o` | the same, naturally aligned accesses | **equivalent** | **equivalent** |

"Naturally aligned" is the condition `load_store_unit` checks. The "different" verdicts are exactly the
misaligned full-width accesses above (`size_rt_o` differs because `size_gen` of the old all-ones mask is
the full size, and of the new 0 is 0).

## 2. CVA6 `rtl-lint` (Verilator), ref → cand

All 36 targets pass the lint baseline, both before and after the commit. On every target the commit removes
1 to 3 `WIDTHEXPAND`/`WIDTHTRUNC` warnings and adds none. A sample:

| Target | `WIDTHEXPAND` | `WIDTHTRUNC` |
|---|---|---|
| cv32a65x | 19 → 18 | – |
| profile_perf32_obi | 102 → 100 | 50 → 49 |
| profile_perf64_axi | 207 → 206 | 79 → 78 |
| fpga_linux_cv32a6 | 61 → 59 | 55 → 54 |
| fpga_linux_cv64a6 | 208 → 207 | 74 → 73 |
| summit_dammastock | 82 → 81 | – |

The run used Verilator 5.052; CVA6 pins 5.050. All targets are in [results/lint.json](results/lint.json).

## 3. Whole core (sequential equivalence, `cva6_example_obi`)

| Target | Result | Outputs proved |
|---|---|---|
| summit_dammastock | no mismatch | 741 / 1,043 |
| summit_dammastock, SRAMs cut | tool error (kepler-formal #341) | – |
| profile_perf32_obi | no mismatch | 738 / 1,053 |
| cv32a65x | tool error (kepler-formal #341) | – |

No output was found to differ. The function-level results above are the complete evidence for the change
itself. What keeps the remaining outputs unproved, none of it related to the commit:

- **SRAMs (summit_dammastock, 302 outputs).** Every unproved output depends on a `tc_sram_wrapper` in
  the shared TLB, which the checker cannot model. Cutting both designs at the four SRAMs
  (`sec_core.py --sram-boundary`) is the fix, but that run stops on kepler-formal #341 after about 4 minutes.
- **Undriven RTL (OBI targets, 83 outputs).** With `RVZCMT` = 0, `id_stage` leaves `ypb_zcmt_req_o`
  undriven, and `cva6_obi_adapter_subsystem` copies it to `noc_req_o.obi_zcmt_req`. Those bits are X in
  both designs, so they cannot be proved equal. najaeda 0.8.12 and the naja bundled with kepler-formal
  elaborate the same. Details and a suggested upstream fix: [README.md](README.md#known-cva6-issue-ypb_zcmt_req_o-is-undriven-when-rvzcmt--0).
- **Out-of-range select (profile_perf32_obi).** `core/csr_regfile.sv:987` can select past the end of a
  512-bit vector, which is X; the checker skips the 64 internal points behind it, in `perf_counters`.
- **cv32a65x** stops on kepler-formal #341 after about 55 minutes, before any verdict.

Verdicts are in [results/sec_core.json](results/sec_core.json).

## Suggestions for the pull request

- **Say so in the PR description:** for a misaligned full-width access, `be_gen` now returns 0 instead of
  all-ones. The access always traps, so this cannot be observed.
- **128-bit:** there is no older 128-bit version to compare against, so these checks cover XLEN 32
  and 64 only.

## Reproduce

See [README.md](README.md). Results are in [results/](results/).
