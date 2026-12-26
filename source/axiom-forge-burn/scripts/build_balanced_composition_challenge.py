#!/usr/bin/env python3
"""Build a post-hoc target-balanced diagnostic for withheld number-theory compositions.

This is a shortcut audit for M1b, not a replacement for the original frozen
M1 test split. Sampling is balanced within each hidden composition family.
"""
from __future__ import annotations
import argparse, hashlib, json, random, sys
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT))
from research.number_theory_oracle import evaluate


def render(node):
    if isinstance(node,int): return str(node)
    return f"{node[0]}("+",".join(render(x) for x in node[1:])+")"

def make_rows(seed:int, pair_cap:int, unary_cap:int):
    rng=random.Random(seed); families={"phi_gcd":[],"omega_gcd":[],"tau_phi":[]}
    def add(family,node,group):
        val=evaluate(node); expr=render(node)
        eid=hashlib.sha256(("axiom-m1-balanced|"+expr).encode()).hexdigest()[:20]
        families[family].append({"example_id":"NTB-"+eid,"domain_id":"number_theory","split":"ood_composition_balanced",
            "regime":"posthoc_target_balanced_diagnostic","template_family":family,"expression":expr,
            "program_ast":node,"target":str(val),"target_integer":val,"operand_group":group,
            "source_kind":"exact_oracle_target_stratified","generator_version":"axiom-number-theory-balanced-m1b"})
    for a in range(2,61):
        for b in range(a+1,61):
            add("phi_gcd",["PHI",["GCD",a,b]],f"pair:{a}:{b}")
            add("omega_gcd",["OMEGA",["GCD",a,b]],f"pair:{a}:{b}")
    for n in range(2,61): add("tau_phi",["TAU",["PHI",n]],f"unary:{n}")
    sampled=[]
    for fam,rows in families.items():
        by_target={}
        for r in rows: by_target.setdefault(r["target"],[]).append(r)
        cap=pair_cap if fam in ("phi_gcd","omega_gcd") else unary_cap
        for target,bucket in sorted(by_target.items(),key=lambda x:int(x[0])):
            rng.shuffle(bucket); sampled.extend(bucket[:cap])
    sampled.sort(key=lambda r:(r["template_family"],int(r["target"]),r["expression"]))
    return sampled

def main():
    p=argparse.ArgumentParser(); p.add_argument("--out",default="research/data/number-theory-m1/ood_composition_balanced.jsonl")
    p.add_argument("--seed",type=int,default=20261225); p.add_argument("--pair-cap",type=int,default=8); p.add_argument("--unary-cap",type=int,default=4)
    a=p.parse_args(); rows=make_rows(a.seed,a.pair_cap,a.unary_cap); path=Path(a.out); path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text("".join(json.dumps(r,sort_keys=True)+"\n" for r in rows),encoding="utf-8")
    dist={}
    for fam in sorted({r["template_family"] for r in rows}):
        c=Counter(r["target"] for r in rows if r["template_family"]==fam)
        dist[fam]={"count":sum(c.values()),"targets":dict(c)}
    manifest={"dataset":"posthoc-balanced-number-theory-composition-diagnostic","seed":a.seed,"rows":len(rows),"families":dist,
              "purpose":"shortcut audit only; post-hoc diagnostic and not confirmatory evidence for the frozen M1 hypothesis test",
              "sampling":"cap examples per target integer separately within each withheld composition family"}
    mp=path.with_name("ood_composition_balanced.manifest.json"); mp.write_text(json.dumps(manifest,indent=2,sort_keys=True),encoding="utf-8")
    print(json.dumps(manifest,indent=2))
if __name__=="__main__": main()
