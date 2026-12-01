"""naja_probe.py <flist> <hier path> <leaf-name substring> [top]

Loads the design with najaeda (the build shipped with kepler-formal: put
<kepler-formal>/build/src/bin and <kepler-formal>/thirdparty/naja/src/najaeda on
PYTHONPATH), goes down <hier path> (dot-separated instance names), and for each
child whose name contains the substring prints its model, its RTL source, and
for each bit of each input term the leaf drivers of its net (none = undriven).
"""
import os, sys
from najaeda import netlist

flist, path, sub = sys.argv[1:4]
top_name = sys.argv[4] if len(sys.argv) > 4 else "cva6_example_obi"
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "probe")
os.makedirs(out, exist_ok=True)
cfg = netlist.SystemVerilogConfig(flist=os.path.abspath(flist), top=top_name,
        diagnostics_report_path=os.path.join(out, "naja_sv_diagnostics.log"))
inst = netlist.load_system_verilog([], cfg)
for n in path.split("."):
    inst = next(c for c in inst.get_child_instances() if c.get_name() == n)
print("parent:", path, ":", inst.get_model_name())
kids = list(inst.get_child_instances())
print("children:", len(kids), "sample names:", [c.get_name() for c in kids[:5]])
sel = [inst.get_child_instance_by_id(int(sub))] if sub.isdigit() else [c for c in kids if sub in c.get_name()]
for c in sel:
    if c is None: print("no child with id", sub); continue
    print(f"child {c.get_name()!r} model={c.get_model_name()} source={c.get_source_range()} origins={c.get_source_origins()}")
    for t in c.get_terms():
        bits = list(t.get_bits()) if t.get_width() > 1 else [t]
        und = []
        if t.is_input():
            for k, b in enumerate(bits):
                eq = b.get_equipotential()
                if not list(eq.get_leaf_drivers()) and not list(eq.get_top_terms()):
                    und.append(k)
        print(f"  term {t.get_name()} {t.get_direction()} w={len(bits)} undriven bits ({len(und)}): {und[:60]}{' ...' if len(und) > 60 else ''}")
