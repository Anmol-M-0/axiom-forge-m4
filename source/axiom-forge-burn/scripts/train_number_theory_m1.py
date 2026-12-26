#!/usr/bin/env python3
"""Train a tiny randomly initialized character Transformer and an orderless baseline.

This is a research pilot, not a production model. The Transformer receives a
formal expression and autoregressively emits an integer result. The orderless
baseline receives only character counts and predicts log(1 + result).
"""
from __future__ import annotations
import argparse, json, math, random, sys, time
from collections import defaultdict, Counter
from pathlib import Path
from typing import Any
import torch
from torch import nn
from torch.utils.data import Dataset, DataLoader

ROOT=Path(__file__).resolve().parents[1]
PAD="<PAD>"; BOS="<BOS>"; EOS="<EOS>"


def seed_everything(seed:int):
    random.seed(seed); torch.manual_seed(seed)
    if torch.cuda.is_available(): torch.cuda.manual_seed_all(seed)


def read_rows(path:Path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]

class CharVocab:
    def __init__(self, rows):
        chars=sorted({c for r in rows for c in r["expression"]+"="+r["target"]})
        self.itos=[PAD,BOS,EOS]+chars; self.stoi={s:i for i,s in enumerate(self.itos)}
        self.pad_id=self.stoi[PAD]; self.bos_id=self.stoi[BOS]; self.eos_id=self.stoi[EOS]
    def encode(self,s): return [self.stoi[c] for c in s]

class SeqDataset(Dataset):
    def __init__(self,rows,vocab): self.rows=rows; self.vocab=vocab
    def __len__(self): return len(self.rows)
    def __getitem__(self,i):
        r=self.rows[i]
        prompt=r["expression"]+"="
        target=r["target"]
        full=[self.vocab.bos_id]+self.vocab.encode(prompt+target)+[self.vocab.eos_id]
        x=torch.tensor(full[:-1],dtype=torch.long)
        y=torch.tensor(full[1:],dtype=torch.long)
        # Ignore prompt prediction; optimize only answer characters and EOS.
        y[:len(prompt)]=-100
        return x,y

def collate_seq(batch,pad_id):
    maxlen=max(len(x) for x,_ in batch)
    xs=torch.full((len(batch),maxlen),pad_id,dtype=torch.long)
    ys=torch.full((len(batch),maxlen),-100,dtype=torch.long)
    for i,(x,y) in enumerate(batch): xs[i,:len(x)]=x; ys[i,:len(y)]=y
    return xs,ys

class TinyCausalTransformer(nn.Module):
    def __init__(self,vocab_size,d_model=64,nhead=4,layers=2,dropout=0.1,max_len=64):
        super().__init__(); self.max_len=max_len
        self.tok=nn.Embedding(vocab_size,d_model)
        self.pos=nn.Embedding(max_len,d_model)
        enc=nn.TransformerEncoderLayer(d_model,nhead,dim_feedforward=4*d_model,dropout=dropout,batch_first=True,activation="gelu",norm_first=True)
        self.blocks=nn.TransformerEncoder(enc,num_layers=layers,enable_nested_tensor=False)
        self.norm=nn.LayerNorm(d_model); self.head=nn.Linear(d_model,vocab_size)
    def forward(self,x):
        b,l=x.shape
        if l>self.max_len: raise ValueError(f"sequence length {l} exceeds {self.max_len}")
        pos=torch.arange(l,device=x.device).unsqueeze(0)
        h=self.tok(x)+self.pos(pos)
        mask=torch.triu(torch.ones(l,l,device=x.device,dtype=torch.bool),diagonal=1)
        h=self.blocks(h,mask=mask,src_key_padding_mask=(x==0))
        return self.head(self.norm(h))

class OrderlessRegressor(nn.Module):
    """Bag-of-character control: order and token positions are unavailable."""
    def __init__(self,vocab_size):
        super().__init__()
        self.net=nn.Sequential(nn.Linear(vocab_size,128),nn.GELU(),nn.Linear(128,128),nn.GELU(),nn.Linear(128,1))
    def forward(self,x): return self.net(x).squeeze(-1)

def bag_features(rows,vocab,device):
    x=torch.zeros((len(rows),len(vocab.itos)),dtype=torch.float32)
    for i,r in enumerate(rows):
        for ch in r["expression"]+"=": x[i,vocab.stoi[ch]]+=1.0
        x[i]/=max(1.0,float(x[i].sum()))
    return x.to(device)

def train_transformer(train_rows,val_rows,vocab,args,device,out_dir):
    train_ds=SeqDataset(train_rows,vocab); val_ds=SeqDataset(val_rows,vocab)
    train_dl=DataLoader(train_ds,batch_size=args.batch_size,shuffle=True,collate_fn=lambda b:collate_seq(b,vocab.pad_id))
    val_dl=DataLoader(val_ds,batch_size=args.batch_size,shuffle=False,collate_fn=lambda b:collate_seq(b,vocab.pad_id))
    model=TinyCausalTransformer(len(vocab.itos),args.d_model,4,args.layers,args.dropout,args.max_len).to(device)
    opt=torch.optim.AdamW(model.parameters(),lr=args.lr,weight_decay=0.01)
    best=float("inf"); best_path=out_dir/"transformer.pt"; history=[]; patience=args.patience; stale=0
    for epoch in range(1,args.epochs+1):
        model.train(); total=0.0; count=0; t0=time.time()
        for x,y in train_dl:
            x=x.to(device); y=y.to(device); opt.zero_grad(set_to_none=True)
            logits=model(x); loss=nn.functional.cross_entropy(logits.reshape(-1,logits.size(-1)),y.reshape(-1),ignore_index=-100)
            loss.backward(); nn.utils.clip_grad_norm_(model.parameters(),1.0); opt.step()
            total+=loss.item(); count+=1
        model.eval(); vtotal=0.0; vcount=0
        with torch.no_grad():
            for x,y in val_dl:
                x=x.to(device); y=y.to(device); logits=model(x)
                loss=nn.functional.cross_entropy(logits.reshape(-1,logits.size(-1)),y.reshape(-1),ignore_index=-100)
                vtotal+=loss.item(); vcount+=1
        vloss=vtotal/max(1,vcount); tloss=total/max(1,count)
        history.append({"epoch":epoch,"train_loss":tloss,"validation_loss":vloss,"seconds":time.time()-t0})
        print(f"[transformer] epoch={epoch} train={tloss:.4f} val={vloss:.4f} sec={history[-1]['seconds']:.1f}",flush=True)
        if vloss<best:
            best=vloss; stale=0
            torch.save({"model":model.state_dict(),"vocab":vocab.itos,"config":{"d_model":args.d_model,"layers":args.layers,"max_len":args.max_len}},best_path)
        else:
            stale+=1
            if stale>=patience: break
    ckpt=torch.load(best_path,map_location=device,weights_only=False)
    model.load_state_dict(ckpt["model"]); model.eval()
    return model,history

def generate_batch(model,rows,vocab,device,max_output=8):
    sequences=[[vocab.bos_id]+vocab.encode(r["expression"]+"=") for r in rows]
    prefix_lengths=[len(s) for s in sequences]
    finished=[False]*len(rows)
    for _ in range(max_output):
        maxlen=max(len(s) for s in sequences)
        x=torch.full((len(rows),maxlen),vocab.pad_id,dtype=torch.long,device=device)
        for i,s in enumerate(sequences): x[i,:len(s)]=torch.tensor(s,device=device)
        with torch.no_grad(): logits=model(x)
        last=torch.tensor([len(s)-1 for s in sequences],device=device)
        next_ids=logits[torch.arange(len(rows),device=device),last].argmax(-1).tolist()
        for i,nxt in enumerate(next_ids):
            if not finished[i]:
                sequences[i].append(nxt)
                if nxt==vocab.eos_id: finished[i]=True
        if all(finished): break
    outs=[]
    for seq,prefix_len in zip(sequences,prefix_lengths):
        vals=[]
        for idx in seq[prefix_len:]:
            if idx==vocab.eos_id: break
            if idx==vocab.pad_id: continue
            vals.append(vocab.itos[idx])
        outs.append("".join(vals))
    return outs

def metrics(rows,preds):
    exact=0; abs_err=[]; valid=0
    target_counts=Counter(str(r["target"]) for r in rows)
    pred_counts=Counter(str(p) for p in preds)
    for r,p in zip(rows,preds):
        try: n=int(p); valid+=1; abs_err.append(abs(n-r["target_integer"]))
        except Exception: continue
        if n==r["target_integer"]: exact+=1
    total=max(1,len(rows)); top_pred,top_count=pred_counts.most_common(1)[0] if pred_counts else (None,0)
    target_mode,target_mode_count=target_counts.most_common(1)[0] if target_counts else (None,0)
    return {"count":len(rows),"exact_match":exact/total,"valid_integer_rate":valid/total,
            "mean_absolute_error":sum(abs_err)/max(1,len(abs_err)),
            "unique_predictions":len(pred_counts),"top_prediction":top_pred,
            "top_prediction_share":top_count/total,"prediction_collapsed":len(pred_counts)<=1,
            "target_mode":target_mode,"target_mode_share":target_mode_count/total,
            "constant_one_baseline_accuracy":target_counts.get("1",0)/total,
            "target_distribution":dict(target_counts),"prediction_distribution":dict(pred_counts)}

def evaluate_transformer(model,rows,vocab,device,batch_size=128,limit=256,seed=0):
    # Deterministic random sample keeps the first pilot within a small CPU budget.
    if len(rows)>limit:
        rng=random.Random(seed)
        rows=sorted(rng.sample(rows,limit),key=lambda r:r["example_id"])
    outputs=[]
    for start in range(0,len(rows),batch_size): outputs.extend(generate_batch(model,rows[start:start+batch_size],vocab,device))
    out=metrics(rows,outputs)
    by_op={}
    for op in sorted({r["root_operator"] for r in rows}):
        ix=[i for i,r in enumerate(rows) if r["root_operator"]==op]
        by_op[op]=metrics([rows[i] for i in ix],[outputs[i] for i in ix])
    by_depth={}
    for d in sorted({r["expression_depth"] for r in rows}):
        ix=[i for i,r in enumerate(rows) if r["expression_depth"]==d]
        by_depth[str(d)]=metrics([rows[i] for i in ix],[outputs[i] for i in ix])
    out["by_root_operator"]=by_op; out["by_expression_depth"]=by_depth
    return out,outputs

def train_bag(train_rows,val_rows,eval_splits,vocab,args,device):
    model=OrderlessRegressor(len(vocab.itos)).to(device)
    xtr=bag_features(train_rows,vocab,device); ytr=torch.tensor([math.log1p(r["target_integer"]) for r in train_rows],device=device)
    xva=bag_features(val_rows,vocab,device); yva=torch.tensor([math.log1p(r["target_integer"]) for r in val_rows],device=device)
    opt=torch.optim.AdamW(model.parameters(),lr=args.lr,weight_decay=0.001)
    best=float("inf"); best_state=None; history=[]; stale=0
    for epoch in range(1,args.bag_epochs+1):
        model.train(); perm=torch.randperm(len(train_rows),device=device); total=0.0
        for ix in perm.split(args.bag_batch_size):
            opt.zero_grad(set_to_none=True); pred=model(xtr[ix]); loss=nn.functional.mse_loss(pred,ytr[ix]); loss.backward(); opt.step(); total+=loss.item()
        model.eval()
        with torch.no_grad(): vloss=nn.functional.mse_loss(model(xva),yva).item()
        history.append({"epoch":epoch,"train_loss":total/max(1,math.ceil(len(train_rows)/args.batch_size)),"validation_loss":vloss})
        print(f"[bag-baseline] epoch={epoch} train={history[-1]['train_loss']:.4f} val={vloss:.4f}",flush=True)
        if vloss<best: best=vloss; best_state={k:v.detach().cpu().clone() for k,v in model.state_dict().items()}; stale=0
        else:
            stale+=1
            if stale>=args.bag_patience: break
    model.load_state_dict(best_state); model.eval(); results={}; predictions={}
    for split,rows in eval_splits.items():
        x=bag_features(rows,vocab,device)
        with torch.no_grad(): pred=model(x).cpu().tolist()
        pred_int=[str(max(0,int(round(math.expm1(p))))) for p in pred]
        results[split]=metrics(rows,pred_int)
        predictions[split]=pred_int
    return model,history,results,predictions

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--dataset",default="research/data/number-theory-m1")
    p.add_argument("--out",default="research/artifacts/m1")
    p.add_argument("--seed",type=int,default=20261225)
    p.add_argument("--epochs",type=int,default=12)
    p.add_argument("--patience",type=int,default=3)
    p.add_argument("--batch-size",type=int,default=128)
    p.add_argument("--d-model",type=int,default=64)
    p.add_argument("--layers",type=int,default=2)
    p.add_argument("--dropout",type=float,default=0.1)
    p.add_argument("--max-len",type=int,default=64)
    p.add_argument("--lr",type=float,default=0.001)
    p.add_argument("--threads",type=int,default=2)
    p.add_argument("--eval-limit",type=int,default=256,help="randomly sampled examples per split for autoregressive pilot evaluation")
    p.add_argument("--bag-epochs",type=int,default=20)
    p.add_argument("--bag-patience",type=int,default=5)
    p.add_argument("--bag-batch-size",type=int,default=128)
    args=p.parse_args()
    seed_everything(args.seed); torch.set_num_threads(args.threads)
    device=torch.device("cpu") # pinned for reproducibility in this pilot
    data=Path(args.dataset); out=Path(args.out); out.mkdir(parents=True,exist_ok=True)
    all_rows=read_rows(data/"examples.jsonl")
    split_rows={s:[r for r in all_rows if r["split"]==s] for s in sorted({r["split"] for r in all_rows})}
    train=split_rows["train"]; val=split_rows["validation"]
    vocab=CharVocab(all_rows)
    print(f"rows={len(all_rows)} train={len(train)} validation={len(val)} vocab={len(vocab.itos)} device={device}",flush=True)
    start=time.time()
    transformer,th=train_transformer(train,val,vocab,args,device,out)
    eval_splits={s:(sorted(random.Random(731091+len(s)).sample(rs,min(len(rs),args.eval_limit)),key=lambda r:r["example_id"]) if len(rs)>args.eval_limit else rs) for s,rs in split_rows.items()}
    tm={}; transformer_outputs={}
    for split in ("validation","test","ood_composition","ood_magnitude","ood_combined"):
        if split not in eval_splits: continue
        tm[split],transformer_outputs[split]=evaluate_transformer(transformer,eval_splits[split],vocab,device,args.batch_size,len(eval_splits[split]),731091+len(split))
        print(f"[transformer-eval] {split}: exact={tm[split]['exact_match']:.4f} valid={tm[split]['valid_integer_rate']:.4f}",flush=True)
    # Include train accuracy only as a diagnostic, not a model-selection metric.
    train_diag=sorted(random.Random(731999).sample(train,min(len(train),args.eval_limit)),key=lambda r:r["example_id"])
    tm["train_diagnostic"],_=evaluate_transformer(transformer,train_diag,vocab,device,args.batch_size,len(train_diag),731999)
    bag,bh,bm,bag_outputs=train_bag(train,val,eval_splits,vocab,args,device)
    summary={
        "experiment":"Axiom Forge Number Theory M1",
        "hypothesis":"Joint exposure to exact number-theory operators and their relations supports held-out operator composition beyond orderless input statistics.",
        "null":"Performance can be explained by memorization, surface/character statistics, or shortcuts without useful compositional representations.",
        "status":"COMPLETED_PILOT",
        "seed":args.seed,"device":str(device),"config":vars(args),"dataset_rows":len(all_rows),
        "train_rows":len(train),"validation_rows":len(val),"evaluation_limit_per_split":args.eval_limit,"vocab_size":len(vocab.itos),
        "transformer_parameters":sum(p.numel() for p in transformer.parameters()),
        "bag_parameters":sum(p.numel() for p in bag.parameters()),
        "transformer_history":th,"transformer_metrics":tm,
        "orderless_baseline_history":bh,"orderless_baseline_metrics":bm,
        "interpretation_guardrails":[
            "Formal expression tasks isolate operator composition; they do not measure natural-language understanding.",
            "Held-out composition evaluates zero-shot combinations of operators learned individually.",
            "Magnitude OOD evaluates extrapolation beyond the training operand range.",
            "A probe or accuracy score alone does not establish a causal or uniquely internalized world representation.",
            "This pilot uses one seed and a deterministic random sample per evaluation split; replication and full evaluation are required before a positive scientific claim."
        ],
        "wall_seconds":time.time()-start,
    }
    (out/"metrics.json").write_text(json.dumps(summary,indent=2,sort_keys=True),encoding="utf-8")
    with (out/"predictions.jsonl").open("w",encoding="utf-8") as f:
        for split,outs in transformer_outputs.items():
            for r,pred in zip(eval_splits[split],outs):
                f.write(json.dumps({"model":"transformer","split":split,"example_id":r["example_id"],"operand_group":r["operand_group"],"expression":r["expression"],"target":r["target"],"prediction":pred,"correct":pred==r["target"]},sort_keys=True)+"\n")
    with (out/"baseline_predictions.jsonl").open("w",encoding="utf-8") as f:
        for split,outs in bag_outputs.items():
            for r,pred in zip(eval_splits[split],outs):
                f.write(json.dumps({"model":"orderless_baseline","split":split,"example_id":r["example_id"],"operand_group":r["operand_group"],"expression":r["expression"],"target":r["target"],"prediction":pred,"correct":pred==r["target"]},sort_keys=True)+"\n")
    print(json.dumps({"status":summary["status"],"transformer":tm,"orderless":bm,"wall_seconds":summary["wall_seconds"]},indent=2),flush=True)

if __name__=="__main__": main()
