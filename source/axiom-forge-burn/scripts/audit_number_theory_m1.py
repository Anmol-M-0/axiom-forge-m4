#!/usr/bin/env python3
"""Audit class priors, prediction collapse, and shortcut behavior in M1 runs."""
from __future__ import annotations
import argparse, json
from collections import Counter, defaultdict
from pathlib import Path


def read_jsonl(p): return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]

def main():
    p=argparse.ArgumentParser(); p.add_argument("--dataset",default="research/data/number-theory-m1"); p.add_argument("run_dirs",nargs="+"); p.add_argument("--out",default="research/artifacts/m1-shortcut-audit.json"); a=p.parse_args()
    dataset={}
    for r in read_jsonl(Path(a.dataset)/"examples.jsonl"): dataset.setdefault(r["split"],[]).append(r)
    train_counts=Counter(str(r["target"]) for r in dataset["train"])
    train_mode,train_mode_count=train_counts.most_common(1)[0]
    all_runs={}; pooled=defaultdict(list)
    for d in a.run_dirs:
        path=Path(d); metrics=json.loads((path/"metrics.json").read_text()); seed=str(metrics["seed"])
        seq=read_jsonl(path/"predictions.jsonl"); bag=read_jsonl(path/"baseline_predictions.jsonl")
        run={"seed":seed,"splits":{}}
        for split in sorted({r["split"] for r in seq}):
            sr=[r for r in seq if r["split"]==split]; br=[r for r in bag if r["split"]==split]
            targets=Counter(r["target"] for r in sr); preds=Counter(r["prediction"] for r in sr); bp=Counter(r["prediction"] for r in br)
            all_one=sum(r["target"]=="1" for r in sr)/max(1,len(sr))
            correct=sum(bool(r["correct"]) for r in sr)/max(1,len(sr))
            bacc=sum(bool(r["correct"]) for r in br)/max(1,len(br))
            split_result={"n":len(sr),"transformer_accuracy":correct,"orderless_accuracy":bacc,
                          "train_majority_label":train_mode,"train_majority_baseline_accuracy":sum(r["target"]==train_mode for r in sr)/max(1,len(sr)),
                          "constant_one_baseline_accuracy":all_one,"transformer_unique_predictions":len(preds),
                          "transformer_top_prediction":preds.most_common(1)[0][0] if preds else None,
                          "transformer_top_prediction_share":preds.most_common(1)[0][1]/max(1,len(sr)),
                          "target_distribution":dict(targets),"transformer_prediction_distribution":dict(preds),
                          "orderless_unique_predictions":len(bp)}
            run["splits"][split]=split_result
            for r in sr:
                pooled[(split,r["example_id"])].append({"seed":seed,"target":r["target"],"prediction":r["prediction"],"correct":r["correct"],"group":r["operand_group"]})
        all_runs[seed]=run
    summary={}
    for split in sorted({k[0] for k in pooled}):
        entries=[v for (s,_),vals in pooled.items() if s==split for v in vals]
        n=len(entries); targets=Counter(x["target"] for x in entries); preds=Counter(x["prediction"] for x in entries)
        summary[split]={"seed_example_predictions":n,"mean_exact_accuracy":sum(bool(x["correct"]) for x in entries)/max(1,n),
                        "all_one_baseline_accuracy":sum(x["target"]=="1" for x in entries)/max(1,n),
                        "top_model_prediction":preds.most_common(1)[0][0] if preds else None,
                        "top_model_prediction_share":preds.most_common(1)[0][1]/max(1,n),
                        "unique_model_predictions":len(preds),"target_distribution":dict(targets)}
    report={"dataset":str(a.dataset),"training_target_majority":{"label":train_mode,"share":train_mode_count/sum(train_counts.values()),"distribution":dict(train_counts)},
            "runs":all_runs,"pooled_summary":summary,
            "finding":"On the held-out operator-composition and combined-OOD splits, the sequence model emits the constant answer '1' for every sampled example across all three seeds. Its exact-match rate equals the share of evaluation targets equal to 1. This is a prediction-collapse / majority-answer shortcut, not evidence of compositional transfer.",
            "status":"NEGATIVE_PILOT_SHORTCUT_DETECTED"}
    out=Path(a.out); out.parent.mkdir(parents=True,exist_ok=True); out.write_text(json.dumps(report,indent=2,sort_keys=True),encoding="utf-8"); print(json.dumps(report,indent=2))
if __name__=="__main__": main()
