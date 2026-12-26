"""Fourth review: is the right rule among the suggestions a user would be shown? New wording only, no training.
Run from the folder holding the unpacked rows: suggestions.py PATH/review/probe5.py"""
import json,re,sys,collections,numpy as np
src=open(sys.argv[1]).read(); ns={}; a=src.index("W={'max'"); exec(src[a:src.index("OPS=list")],ns); W={k:v.split('|') for k,v in ns['W'].items()}; OPS=list(W)
L=lambda s,f:[r for r in json.load(open(f'r6-lgvec-s{s}-{f}.json')) if r[0]]
rows=[z for f in range(5) for z in zip(*[L(s,f) for s in(0,1,2)])]
OPP=dict(max='min',min='max',cap='floor',floor='cap'); rng=np.random.default_rng(0)
def word(t):
    w=re.findall('[a-z]+',t); return next((o for o,k in dict(cap='cap',floor='floor',near='target').items() if k in w),None)
def report(name,f):          # f(row) -> (right rule offered, number offered)
    d=collections.defaultdict(list)
    for z in rows: d[z[0][1],z[0][6]].append(f(z))
    T=np.array([[len(v),sum(x[0] for x in v),sum(x[1] for x in v)] for v in d.values()]); b=T[rng.integers(0,len(T),(20000,len(T)))].sum(1); q=100*np.quantile(b[:,1]/b[:,0],[.025,.975]); t=T.sum(0)
    print(name,'| right rule offered',round(100*t[1]/t[0],1),'% | range by wording',q.round(1),'| rules shown on average',round(t[2]/t[0],2))
n=lambda z:len({(r[7],r[8]) for r in z}); right=lambda z:any(r[2] for r in z)
report('three readers',lambda z:(right(z),n(z)))
def opp(z):
    p={OPS[r[7]] for r in z}; add={OPP[o] for o in p if o in OPP}-p
    return right(z) or z[0][1] in add, n(z)+len(add)
report('three readers + opposite of each',opp)
report('keyword rule, both max and min when no keyword',lambda z:(lambda k:(k==z[0][1],1) if k else (z[0][1] in('max','min'),2))(word(W[z[0][1]][z[0][6]])))
one=[z for z in rows if n(z)==1]; print('only one rule shown',round(100*len(one)/len(rows),1),'% of questions | wrong in',round(100*np.mean([not right(z) for z in one]),1),'% of those')
