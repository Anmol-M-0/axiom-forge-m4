#!/usr/bin/env python3
"""Aggregate M1 seed runs and paired cluster-bootstrap the orderless comparison."""
from __future__ import annotations
import argparse, json, random, statistics
from collections import defaultdict
from pathlib import Path


def read(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]

def main():
    p=argparse.ArgumentParser(); p.add_argument("run_dirs",nargs="+"); p.add_argument("--split",default="ood_composition"); p.add_argument("--bootstrap",type=int,default=2000); p.add_argument("--seed",type=int,default=1729); p.add_argument("--out",default="research/artifacts/m1-replication-analysis.json"); a=p.parse_args()
    by_seed={}; pooled=defaultdict(list)
    for d in a.run_dirs:
        path=Path(d); m=json.loads((path/"metrics.json").read_text())
        seed=str(m["seed"])
        seq={r["example_id"]:r for r in read(path/"predictions.jsonl") if r["split"]==a.split}
        bag={r["example_id"]:r for r in read(path/"baseline_predictions.jsonl") if r["split"]==a.split}
        common=sorted(set(seq)&set(bag))
        if not common: raise SystemExit(f"no paired predictions in {path}")
        if len(common)!=len(seq) or len(common)!=len(bag): raise SystemExit(f"prediction alignment mismatch in {path}")
        diffs=[]
        pred_counts={}
        for eid in common:
            x,y=seq[eid],bag[eid]
            if x["target"]!=y["target"] or x["operand_group"]!=y["operand_group"]: raise SystemExit(f"pair mismatch: {eid}")
            dlt=int(x["correct"])-int(y["correct"])
            pred_counts[x["prediction"]]=pred_counts.get(x["prediction"],0)+1
            diffs.append((eid,x["operand_group"],int(x["correct"]),int(y["correct"]),dlt))
            pooled[eid].append((int(x["correct"]),int(y["correct"]),x["operand_group"]))
        by_seed[seed]={"count":len(common),"transformer_accuracy":sum(x[2] for x in diffs)/len(diffs),"orderless_accuracy":sum(x[3] for x in diffs)/len(diffs),"paired_difference":sum(x[4] for x in diffs)/len(diffs),"unique_transformer_predictions":len(pred_counts),"top_transformer_prediction":max(pred_counts,key=pred_counts.get),"top_prediction_share":max(pred_counts.values())/len(common),"prediction_collapsed":len(pred_counts)<=1}
    # Average model correctness over seeds for each fixed example, then cluster by operand group.
    clusters=defaultdict(list)
    for eid,vals in pooled.items():
        acc_t=sum(v[0] for v in vals)/len(vals); acc_b=sum(v[1] for v in vals)/len(vals)
        clusters[vals[0][2]].append((acc_t,acc_b,acc_t-acc_b))
    group_values={g:(sum(v[2] for v in vs)/len(vs),sum(v[0] for v in vs)/len(vs),sum(v[1] for v in vs)/len(vs),len(vs)) for g,vs in clusters.items()}
    observed_diff=sum(v[0] for v in group_values.values())/len(group_values)
    observed_t=sum(v[1] for v in group_values.values())/len(group_values)
    observed_b=sum(v[2] for v in group_values.values())/len(group_values)
    rng=random.Random(a.seed); keys=list(group_values); boot=[]
    for _ in range(a.bootstrap):
        chosen=[rng.choice(keys) for __ in keys]
        boot.append(sum(group_values[k][0] for k in chosen)/len(chosen))
    boot.sort(); lo=boot[int(0.025*(len(boot)-1))]; hi=boot[int(0.975*(len(boot)-1))]
    collapse_guard=all(v["prediction_collapsed"] is False for v in by_seed.values())
    report={"split":a.split,"seeds":by_seed,"unique_examples":len(pooled),"operand_group_clusters":len(clusters),
            "cluster_macro_transformer_accuracy":observed_t,"cluster_macro_orderless_accuracy":observed_b,
            "cluster_macro_paired_difference":observed_diff,"paired_cluster_bootstrap_95_ci":[lo,hi],
            "positive_gate":{"accuracy_at_least_0_60":observed_t>=0.60,"advantage_at_least_0_10":observed_diff>=0.10,"ci_lower_above_zero":lo>0},
            "prediction_diversity_guard_passed":collapse_guard,
            "positive_gate_passed":observed_t>=0.60 and observed_diff>=0.10 and lo>0 and collapse_guard,
            "warning":"This compares only the common sampled evaluation cases. The model's prediction-collapse guard is mandatory; an apparent advantage over a weak baseline is not evidence if the model emits a constant answer."}
    out=Path(a.out); out.parent.mkdir(parents=True,exist_ok=True); out.write_text(json.dumps(report,indent=2,sort_keys=True),encoding="utf-8")
    print(json.dumps(report,indent=2))
if __name__=="__main__": main()
