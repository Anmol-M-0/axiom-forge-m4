#!/usr/bin/env python3
"""Evaluate a saved M1 checkpoint on a separately generated challenge JSONL."""
from __future__ import annotations
import argparse, collections, json, sys
from pathlib import Path
import torch
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT))
from scripts.train_number_theory_m1 import TinyCausalTransformer, generate_batch, metrics


def main():
    p=argparse.ArgumentParser(); p.add_argument("--checkpoint",required=True); p.add_argument("--dataset",required=True); p.add_argument("--out",required=True); p.add_argument("--batch-size",type=int,default=128)
    a=p.parse_args(); device=torch.device("cpu"); ckpt=torch.load(a.checkpoint,map_location=device,weights_only=False)
    vocab_itos=ckpt["vocab"]; vocab={t:i for i,t in enumerate(vocab_itos)}
    class V:
        itos=vocab_itos; stoi=vocab; pad_id=vocab["<PAD>"]; bos_id=vocab["<BOS>"]; eos_id=vocab["<EOS>"]
        @staticmethod
        def encode(s): return [vocab[c] for c in s]
    cfg=ckpt["config"]; model=TinyCausalTransformer(len(vocab_itos),cfg["d_model"],4,cfg["layers"],0.1,cfg["max_len"]).to(device)
    model.load_state_dict(ckpt["model"]); model.eval()
    rows=[json.loads(x) for x in Path(a.dataset).read_text(encoding="utf-8").splitlines() if x.strip()]
    preds=[]
    for st in range(0,len(rows),a.batch_size): preds.extend(generate_batch(model,rows[st:st+a.batch_size],V,device))
    result=metrics(rows,preds); outrows=[]
    for r,pred in zip(rows,preds): outrows.append({"example_id":r["example_id"],"template_family":r["template_family"],"expression":r["expression"],"target":r["target"],"prediction":pred,"correct":pred==r["target"]})
    for fam in sorted({r["template_family"] for r in rows}):
        ix=[i for i,r in enumerate(rows) if r["template_family"]==fam]
        result.setdefault("by_template_family",{})[fam]=metrics([rows[i] for i in ix],[preds[i] for i in ix])
    target_share=sum(r["target"]=="1" for r in rows)/max(1,len(rows))
    result["constant_one_baseline_accuracy"]=target_share
    result["prediction_diversity"]={"unique_values":len(set(preds)),"top_prediction":collections.Counter(preds).most_common(1)[0][0],"top_prediction_share":collections.Counter(preds).most_common(1)[0][1]/max(1,len(preds))}
    out=Path(a.out); out.parent.mkdir(parents=True,exist_ok=True); out.write_text(json.dumps({"metrics":result,"predictions":outrows},indent=2,sort_keys=True),encoding="utf-8")
    print(json.dumps(result,indent=2))
if __name__=="__main__": main()
