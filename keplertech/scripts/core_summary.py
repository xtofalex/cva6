"""Merge the per-target whole-core SEC results (results/sec_core_*.json) into results/sec_core.json.

Usage: python core_summary.py   (after run_core.sh; the per-target files are kept)
"""
import json
from common import RESULTS

NOTES = {
    "summit_dammastock": {"not_covered": {
        "opaque tc_sram_wrapper (shared TLB) in the cone": 302}},
    "profile_perf32_obi": {"not_covered": {
        "undriven noc_req_o.obi_zcmt_req bits (RVZCMT=0, id_stage leaves ypb_zcmt_req_o undriven)": 83,
        "rest: no reason given per output; the log also skips 64 internal points behind the "
        "out-of-range select at core/csr_regfile.sv:987 (X)": 232}},
}
ORDER = ("summit_dammastock", "profile_perf32_obi")

out = {"top": "cva6_example_obi", "candidate": "cand", "versions": None, "targets": {}}
for f in sorted(RESULTS.glob("sec_core_cva6_example_obi_*.json")):
    d = json.loads(f.read_text())
    r = d["result"]
    name = d["target"] + ("_sramcut" if d.get("boundary") else "")
    out["versions"] = d["versions"]
    e = {"status": r["status"], "bound": r["bound"], "seconds": r["seconds"]}
    if d.get("boundary"):
        e["boundary"] = f"{len(d['boundary'])} tc_sram_wrapper instances cut in both designs"
    if r["status"] == "error":
        e["reason"] = r["reason"]
    else:
        e.update(proven_outputs=r["proven_outputs"], total_outputs=r["total_outputs"],
                 mismatches=[str(m) for m in r["mismatches"]] if isinstance(r["mismatches"], list)
                 else ([] if str(r["mismatches"]) == "()" else [str(r["mismatches"])]))
    e.update(NOTES.get(name, {}))
    out["targets"][name] = e
out["targets"] = {k: out["targets"][k] for k in ORDER if k in out["targets"]}
(RESULTS / "sec_core.json").write_text(json.dumps(out, indent=2) + "\n")
for k, e in out["targets"].items():
    print(k, e["status"], e.get("proven_outputs", ""), e.get("total_outputs", ""), e.get("reason", ""))
