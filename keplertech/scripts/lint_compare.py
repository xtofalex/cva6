"""Compare CVA6 rtl-lint per-rule counts, reference sources vs the commit.
Reads build/lint_ref/<t>.yml and build/lint/<t>.yml (cook reports), writes results/lint.json."""
import yaml
from common import BUILD, save


def counts(p):
    rep = yaml.safe_load(p.read_text())
    out, gate = {}, None
    for m in rep.get("metrics", []):
        if m.get("name") == "Lint baseline comparison":
            gate = m.get("status")
            for row in m["data"]:
                out[f'{row["tool"]}:{row["rule"]}'] = row["count"]
    return out, gate


if __name__ == "__main__":
    rows = {}
    for cand in sorted((BUILD / "lint").glob("*.yml")):
        t = cand.stem
        r, rg = counts(BUILD / "lint_ref" / f"{t}.yml")
        c, cg = counts(cand)
        delta = {k: (r.get(k, 0), c.get(k, 0)) for k in sorted(set(r) | set(c)) if r.get(k, 0) != c.get(k, 0)}
        rows[t] = {"baseline_gate_ref": rg, "baseline_gate_cand": cg, "ref_to_cand": delta}
        print(f"{t:24s} gate ref={rg:4s} cand={cg:4s} delta={delta}")
    save("lint", rows)
