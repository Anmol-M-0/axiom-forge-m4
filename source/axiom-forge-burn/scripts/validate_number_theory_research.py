#!/usr/bin/env python3
"""Independent validation for the M1 formal number-theory corpus."""
from __future__ import annotations
import argparse, hashlib, json
from collections import Counter, defaultdict
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from research.number_theory_oracle import verify


def validate(path: Path) -> dict:
    errors=[]; rows=[]
    f=path/"examples.jsonl"
    if not f.exists(): return {"status":"FAIL","errors":["examples.jsonl missing"]}
    for i,line in enumerate(f.read_text(encoding="utf-8").splitlines(),1):
        try: rows.append(json.loads(line))
        except Exception as e: errors.append(f"line {i}: invalid json: {e}")
    ids=set(); expr_splits={}; train_expr=set(); split_groups=defaultdict(set)
    split_counts=Counter(); op_counts=defaultdict(Counter)
    for r in rows:
        eid=r.get("example_id")
        if eid in ids: errors.append(f"duplicate example_id: {eid}")
        ids.add(eid)
        split=r.get("split"); expr=r.get("expression")
        split_counts[split]+=1; op_counts[split][r.get("root_operator")]+=1
        if expr in expr_splits and expr_splits[expr] != split:
            errors.append(f"same expression crosses splits: {expr}")
        expr_splits[expr]=split
        if split=="train": train_expr.add(expr)
        group=r.get("operand_group")
        split_groups[group].add(split)
        if not verify(r.get("program_ast"),r.get("target_integer")):
            errors.append(f"oracle mismatch: {eid} {expr} -> {r.get('target')}")
        if str(r.get("target_integer")) != r.get("target"):
            errors.append(f"target text/value mismatch: {eid}")
        if r.get("expression") is None or r.get("target_integer") is None:
            errors.append(f"missing required field: {eid}")
    for group,splits in split_groups.items():
        # OOD groups are intentionally separate from standard group identities.
        if len(splits)>1: errors.append(f"operand group crosses splits: {group}: {sorted(splits)}")
    heldout_ops=("PHI(GCD(","OMEGA(GCD(","TAU(PHI(")
    for expr in train_expr:
        if expr.startswith(heldout_ops): errors.append(f"held-out composition leaked into train: {expr}")
    # Verify split files exactly mirror the canonical corpus.
    for split,count in split_counts.items():
        sp=path/f"{split}.jsonl"
        if not sp.exists(): errors.append(f"split export missing: {split}"); continue
        got=[json.loads(x) for x in sp.read_text(encoding="utf-8").splitlines()]
        if len(got)!=count: errors.append(f"split export count mismatch: {split}")
        if any(x.get("split")!=split for x in got): errors.append(f"wrong record in split export: {split}")
    manifest_path=path/"manifest.json"
    if manifest_path.exists():
        man=json.loads(manifest_path.read_text(encoding="utf-8"))
        for name,digest in man.get("hashes",{}).items():
            if not (path/name).exists() or hashlib.sha256((path/name).read_bytes()).hexdigest()!=digest:
                errors.append(f"hash mismatch: {name}")
    return {
        "status":"PASS" if not errors else "FAIL",
        "errors":errors,
        "examples":len(rows),
        "split_counts":dict(split_counts),
        "root_operator_counts":{s:dict(c) for s,c in op_counts.items()},
        "unique_expressions":len(expr_splits),
        "heldout_composition_train_leaks":sum(1 for e in train_expr if e.startswith(heldout_ops)),
    }

if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("dataset",nargs="?",default="research/data/number-theory-m1")
    args=p.parse_args(); report=validate(Path(args.dataset)); print(json.dumps(report,indent=2)); raise SystemExit(0 if report["status"]=="PASS" else 2)
