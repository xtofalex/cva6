"""naja-scope: where do the outputs of be_gen / size_gen go in the elaborated core?

Usage: python scope_be.py <target> [top]
Loads the candidate with naja-scope and records, for the LSU:
  * the fan-out frontier (flops / ports) of be_i, the be_gen result;
  * the fan-in frontier of the load request size computed by size_gen.
Writes results/scope_<target>.json.
"""
import json
import sys
from naja_scope import api
from common import flist, save

target = sys.argv[1]
top = sys.argv[2] if len(sys.argv) > 2 else "cva6_example_obi"
api.load_systemverilog(flist=str(flist(target, "cand", name="scope")), top=top)


def first(pattern, kind):
    r = api.find(pattern, kind=kind, limit=5)
    items = r.get("items") or r.get("matches") or r.get("results") or []
    if not items:
        raise SystemExit(f"not found: {pattern} ({kind}) -> {json.dumps(r)[:400]}")
    it = items[0]
    return it.get("path") if isinstance(it, dict) else it


lsu = first(["**", "lsu_i"], "instance")
print("LSU:", lsu)
out = {"target": target, "top": top, "lsu": lsu}
for name, path, direction in [
        ("be_i_fanout", lsu + ["be_i"], "fanout"),
        ("misaligned_fanout", lsu + ["data_misaligned"], "fanout")]:
    try:
        c = api.trace_cone(path, direction, max_frontier=200)
    except Exception as e:  # report, do not guess
        c = {"error": str(e)}
    out[name] = c
    keys = {k: (len(v) if isinstance(v, (list, dict)) else v) for k, v in c.items()}
    print(name, keys)
lu = first(["**", "lsu_i", "**", "i_load_unit"], "instance")
out["load_unit"] = lu
out["stats_lsu"] = api.get_stats(lsu, limit=10)
save(f"scope_{target}", out)
