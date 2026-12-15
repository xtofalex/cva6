"""Nets that are read but never driven, per elaborated module, in the candidate core.

Usage: python undriven_nets.py <target> [top] [--standalone]
--standalone: elaborate with the najaeda package instead of the naja bundled in kepler-formal.
A net bit counts as driven by a module input, a child instance output or a constant.
"""
import sys
import common

args = [a for a in sys.argv[1:] if not a.startswith("--")]
target = args[0]
top = args[1] if len(args) > 1 else "cva6_example_obi"
if "--standalone" in sys.argv:
    from najaeda import naja
    common._naja = lambda: naja
naja = common._naja()
common.naja_reset()
design = common.load_sv(top, flist=common.flist(target, "cand", name="undriven"), library="CAND",
                        diag=common.BUILD / f"diag_undriven_{target}.log")
IN, OUT = naja.SNLBitTerm.Direction.Input, naja.SNLBitTerm.Direction.Output
seen, report = set(), {}


def check(model):
    if model.getName() in seen or model.isLeaf():
        return
    seen.add(model.getName())
    bad = {}
    for net in model.getNets():
        for b in net.getBits():
            if b.isConstant():
                continue
            drivers = sum(t.getDirection() == IN for t in b.getBitTerms()) + \
                sum(t.getDirection() == OUT for t in b.getInstTerms())
            readers = sum(t.getDirection() != IN for t in b.getBitTerms()) + \
                sum(t.getDirection() != OUT for t in b.getInstTerms())
            if readers and not drivers:
                bad[net.getName()] = bad.get(net.getName(), 0) + 1
    if bad:
        report[model.getName()] = bad
    for inst in model.getInstances():
        check(inst.getModel())


check(design)
out = {"target": target, "top": top, "naja": f"{naja.getVersion()} ({naja.getGitHash()})",
       "undriven_bits_by_module": report}
common.save(f"undriven_{target}", out)
for module, nets in report.items():
    for net, n in nets.items():
        print(f"{module}.{net}: {n} bit(s)")
