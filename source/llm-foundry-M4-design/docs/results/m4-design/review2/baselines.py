"""Second review: simple baselines, uncertainty by wording, voting against one reader.
Run from the folder holding the unpacked rows: baselines.py PATH/review/probe5.py"""
import json,re,sys,random,collections,numpy as np
src=open(sys.argv[1]).read(); ns={}; a=src.index("W={'max'"); exec(src[a:src.index("OPS=list")],ns)
W={k:v.split('|') for k,v in ns['W'].items()}; OPS=list(W)
L=lambda s,f:[r for r in json.load(open(f'r6-lgvec-s{s}-{f}.json')) if r[0]]
import glob
for arm,fs in dict(scratch=['rows-scratch-%d','rows-scratch-s1-%d'],scratchdrop5=['rows-scratch-drop-%d','rows-scratch-drop-s1-%d'],scratchdrop6=['r6-scratch-drop-s0-%d','r6-scratch-drop-s1-%d'],lgdrop=['r6-lgvec-drop-s0-%d','r6-lgvec-drop-s1-%d']).items():
    v=[100*np.mean([r[2] for r in json.load(open(p%f+'.json')) if r[0]]) for p in fs for f in range(5)]; print(arm,round(np.mean(v),1),round(min(v)),round(max(v)))
print('param word present:',{k:sum(w in t for t in W[k]) for k,w in dict(cap='cap',floor='floor',near='target').items()}, 'leaks in max/min', [t for k in('max','min') for t in W[k] if re.search('cap|floor|target',t)])
tok=lambda t:re.findall('[a-z]+',t)
# trained baselines: only the 40 training wordings per fold
def kw(tr,t):
    for o,w in dict(cap='cap',floor='floor',near='target').items():
        if w in tok(t): return o
    return None
def nb(tr,t,classes=OPS):
    voc={w for o in OPS for x in tr[o] for w in tok(x)}; best=[]
    for o in classes:
        c=collections.Counter(w for x in tr[o] for w in set(tok(x))); n=len(tr[o])
        best.append((sum(np.log((c[w]+.5)/(n+1)) for w in set(tok(t)) if w in voc),o))
    return max(best)[1]
P={}
for name in('naive bayes','keyword + naive bayes for max/min','keyword + always max'):
    ok={}
    for f in range(5):
        H={2*f,2*f+1}; tr={o:[t for i,t in enumerate(W[o]) if i not in H] for o in OPS}
        for o in OPS:
            for i in H:
                t=W[o][i]; p=nb(tr,t) if name=='naive bayes' else kw(tr,t) or ('max' if 'always' in name else nb(tr,t,('max','min')))
                ok[o,i]=p==o; P[name,o,i]=p
    print(name,'wordings right',sum(ok.values()),'/50',{o:sum(ok[o,i] for i in range(10)) for o in OPS},[k for k,v in ok.items() if not v])
rows=[(f,z) for f in range(5) for z in zip(*[L(s,f) for s in(0,1,2)])]
assert all(len({(r[1],r[6]) for r in z})==1 for _,z in rows)
nbn='keyword + naive bayes for max/min'
print('same row weighting',[ (n,round(100*np.mean([P[n,z[0][1],z[0][6]]==z[0][1] for _,z in rows]),1)) for n in('naive bayes',nbn,'keyword + always max')])
by=collections.defaultdict(list)
for f,z in rows: by[z[0][1]].append(np.mean([r[2] for r in z]))
print('reader by op',{k:round(100*np.mean(v),1) for k,v in by.items()})
agree=[len({(r[7],r[8]) for r in z})==1 for _,z in rows]; right=[z[0][2] for _,z in rows]
A=np.array(agree); G=np.array(right); print('agree',A.mean(),'wrong',1-G[A].mean(),'n wrong',(~G&A).sum())
cw=collections.Counter((z[0][1],z[0][6]) for (f,z),a,g in zip(rows,agree,right) if a and not g); print('agreed-wrong wordings',cw,[W[k[0]][k[1]] for k in cw])
# agreement at wording level
wd=collections.defaultdict(list)
for (f,z),a,g in zip(rows,agree,right): wd[z[0][1],z[0][6]].append((a,a and not g))
ks=list(wd); T=np.array([[len(wd[k]),sum(x[0] for x in wd[k]),sum(x[1] for x in wd[k])] for k in ks]); rng=np.random.default_rng(0)
b=[T[rng.integers(0,50,50)].sum(0) for _ in range(20000)]; b=np.array(b); print('cluster bootstrap coverage',np.quantile(b[:,1]/b[:,0],[.025,.975]).round(3),'wrong|agree',np.quantile(b[:,2]/b[:,1],[.025,.975]).round(3))
m=[np.mean([np.mean([r[2] for r in z]) for f,z in rows if (z[0][1],z[0][6])==k]) for k in ks]; bb=[np.mean(rng.choice(m,50)) for _ in range(20000)]; print('reader acc by wording',np.mean(m),np.quantile(bb,[.025,.975]).round(3))
# single reader at equal coverage
for cov in(.75,):
    e=[]
    for s in range(3):
        x=sorted([(z[s][4],z[s][2]) for f,z in rows],reverse=True)[:int(cov*len(rows))]; e.append(1-np.mean([y[1] for y in x]))
    print('single reader, oracle pooled threshold, coverage',cov,'wrong',np.round(e,3))
for tgt in(.043,.05):
    print('cross-fold thr target',tgt,end=' ')
    n=w=N=0
    for f in range(5):
        Q=sorted([(z[s][4],z[s][2]) for g,z in rows if g!=f for s in range(3)],reverse=True); er=1-np.cumsum([q[1] for q in Q])/np.arange(1,len(Q)+1); i=np.where(er<=tgt)[0]; t=Q[i[-1]][0] if len(i) else 2
        for g,z in rows:
            if g==f:
                for s in range(3): N+=1; n+=z[s][4]>=t; w+=(z[s][4]>=t) and not z[s][2]
    print('answers',round(n/N,3),'wrong',round(w/max(n,1),3))
# mean confidence among the agreed + seen agreement
d=[(f,z) for (f,z),a in zip(rows,agree) if not a]; print('disagree',len(d),'right reading among candidates',np.mean([any(r[2] for r in z) for f,z in d]).round(3))
print('per-fold agree cov/wrong',[(round(np.mean([a for (g,z),a in zip(rows,agree) if g==f]),2),round(1-np.mean([r for (g,z),a,r in zip(rows,agree,right) if g==f and a]),3)) for f in range(5)])
for o in OPS: q=[(a,r) for (f,z),a,r in zip(rows,agree,right) if z[0][1]==o]; print(o,'agree',round(np.mean([x[0] for x in q]),2),'wrong|agree',round(1-np.mean([x[1] for x in q if x[0]]),3))
def cdf(k,n,p):
    from math import comb; return sum(comb(n,i)*p**i*(1-p)**(n-i) for i in range(k+1))
def up(k,n):
    lo,hi=k/n,1
    for _ in range(60):
        m=(lo+hi)/2; lo,hi=(m,hi) if cdf(k,n,m)>.05 else (lo,m)
    return lo
print('180 answered: upper95 one-sided for 9 wrong',round(up(9,180),3),'max wrong with upper<=5%',max(k for k in range(10) if up(k,180)<=.05)); print('pass prob if true rate 7%, 8%',[round(cdf(9,180,p),2) for p in(.07,.08)])
print('float ordinal',(0.55*60+3*10+0.25*12)/1.1)
