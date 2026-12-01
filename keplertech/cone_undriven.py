"""cone_undriven.py <flist> <hier path to parent> <child id> <D bit> [top]

Walks the combinational fan-in cone of bit <D bit> of term D of the leaf
instance <child id> under <hier path> (najaeda build of kepler-formal on
PYTHONPATH), stopping at sequential cells (naja_dff*) and primary inputs, and
prints every leaf input bit in the cone whose net has neither a leaf driver nor
a top-level input: those are the nets kepler-formal reports as "iso has no
drivers during cloud expansion".
"""
import os, sys
from najaeda import netlist

flist, path, cid, dbit = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
top_name = sys.argv[5] if len(sys.argv) > 5 else "cva6_example_obi"
cfg = netlist.SystemVerilogConfig(flist=os.path.abspath(flist), top=top_name,
        diagnostics_report_path="/dev/null")
inst = netlist.load_system_verilog([], cfg)
for n in path.split("."):
    inst = next(c for c in inst.get_child_instances() if c.get_name() == n)
ff = inst.get_child_instance_by_id(cid)
start = list(ff.get_term("D").get_bits())[dbit]

seen_inst, seen_eq, todo, undriven, n_cells = set(), set(), [start], [], 0
while todo:
    bit = todo.pop()
    eq = bit.get_equipotential()
    drivers = list(eq.get_leaf_drivers())
    # key a net by its (path-named, stable) driver terminals, or by the reader
    key = tuple(sorted(str(d) for d in drivers)) or ("reader", str(bit))
    if key in seen_eq: continue
    seen_eq.add(key)
    if not drivers:
        if not list(eq.get_top_terms()) and not eq.is_const():
            undriven.append(bit)
        continue
    for d in drivers:
        di = d.get_instance()
        k = str(di)
        if k in seen_inst: continue
        seen_inst.add(k); n_cells += 1
        if di.get_model_name().startswith("naja_dff") or di.get_model_name().startswith("naja_latch"):
            continue
        for t in di.get_terms():
            if t.is_input():
                todo.extend(list(t.get_bits()))
print(f"cone: {n_cells} cells, {len(seen_eq)} nets, {len(undriven)} undriven input bits")
import collections
groups = collections.Counter()
example = {}
for b in undriven:
    i = b.get_instance(); r = i.get_source_range()
    k = (f"{r.file}:{r.line}-{r.end_line}" if r else "?", i.get_model_name(), str(b).rsplit("/", 1)[-1].split("[")[0])
    groups[k] += 1; example.setdefault(k, str(b))
for k, n in groups.most_common():
    print(f"  {n:5d}  {k[0]}  {k[1]}  pin {k[2]}   e.g. {example[k]}")
