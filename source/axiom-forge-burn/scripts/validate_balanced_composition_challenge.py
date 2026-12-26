#!/usr/bin/env python3
"""Independently validate the post-hoc balanced composition diagnostic."""
from __future__ import annotations
import argparse,json
from collections import Counter
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT))
from research.number_theory_oracle import verify

def main():
    p=argparse.ArgumentParser(); p.add_argument("dataset",nargs="?",default="research/data/number-theory-m1/ood_composition_balanced.jsonl"); a=p.parse_args()
    rows=[json.loads(x) for x in Path(a.dataset).read_text(encoding="utf-8").splitlines() if x.strip()]
    errors=[]; ids=set(); exprs=set(); by={}
    for r in rows:
        if r["example_id"] in ids: errors.append("duplicate id: "+r["example_id"])
        ids.add(r["example_id"])
        if r["expression"] in exprs: errors.append("duplicate expression: "+r["expression"])
        exprs.add(r["expression"])
        if not verify(r["program_ast"],r["target_integer"]): errors.append("oracle mismatch: "+r["expression"])
        by.setdefault(r["template_family"],Counter())[r["target"]]+=1
    report={"status":"PASS" if not errors else "FAIL","rows":len(rows),"errors":errors,
            "by_template_family":{k:{"count":sum(v.values()),"targets":dict(v)} for k,v in by.items()},
            "notice":"Post-hoc diagnostic only; not a pre-registered confirmatory evaluation."}
    print(json.dumps(report,indent=2)); raise SystemExit(0 if not errors else 2)
if __name__=="__main__": main()
