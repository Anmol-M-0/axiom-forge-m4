import json,numpy as np
# row: hold,op,prog_ok,answer_ok,conf,unk,wording,pred_op,pred_ptr
L=lambda a,s,f:json.load(open(f'r6-{a}-s{s}-{f}.json'))
A='lgvec';SD=(0,1,2)
for s in SD: print('seed',s,'new prog',[round(100*np.mean([r[2] for r in L(A,s,f) if r[0]]),1) for f in range(5)])
al=[np.mean([r[2] for r in L(A,s,f) if r[0]]) for s in SD for f in range(5)]; print('mean',round(100*np.mean(al),1),'min',round(100*min(al),1),'answer ok',round(100*np.mean([r[3] for s in SD for f in range(5) for r in L(A,s,f) if r[0]]),1))
print('per wording x op: share of 50 fully right / fully wrong (>=95% / <=5%, seeds pooled)')
c={}
for s in SD:
    for f in range(5):
        for r in L(A,s,f):
            if r[0]: c.setdefault((r[1],r[6]),[]).append(r[2])
m={k:np.mean(v) for k,v in c.items()}; print(len(m),sum(x>=.95 for x in m.values()),sum(x<=.05 for x in m.values())); print('worst',sorted((round(float(v),2),k) for k,v in m.items())[:12])
def rep(name,sel):   # sel: fn(rows by seed at i, f)->(answer?,right?)
    a=np.array([x for f in range(5) for x in sel(f)],float); print(name,'answers',round(100*a[:,0].mean()),'% ; wrong among answered',round(100*(1-a[a[:,0]==1,1].mean()),1),'%')
# threshold from trained wording (keeps 95%)
def one(f):
    for s in SD:
        R=L(A,s,f); t=np.quantile([r[4] for r in R if not r[0]],.05)
        for r in R:
            if r[0]: yield r[4]>=t,r[2]
rep('one reader, threshold set on trained wording',one)
def rn(f):
    for s in SD:
        for r in L(A,s,f):
            if r[0]: yield 1,r[2]
rep('one reader, always answers',rn)
def maj(k):
    def g(f):
        X=[[r for r in L(A,s,f) if r[0]] for s in SD]
        for z in zip(*X):
            p=[(r[7],r[8]) for r in z]; b=max(p,key=p.count); yield p.count(b)>=k, z[p.index(b)][2]
    return g
rep('three readers, all agree',maj(3)); rep('three readers, majority',maj(2))
# threshold fitted to <=10% error on held-out wordings of OTHER folds
def cross(f):
    P=sorted([(r[4],r[2]) for g in range(5) if g!=f for s in SD for r in L(A,s,g) if r[0]],reverse=True); ok=np.cumsum([p[1] for p in P]); e=1-ok/np.arange(1,len(P)+1); i=np.where(e<=.1)[0]; t=P[i[-1]][0] if len(i) else 2
    for s in SD:
        for r in L(A,s,f):
            if r[0]: yield r[4]>=t,r[2]
rep('one reader, threshold set on other unseen wordings (10% target)',cross)
