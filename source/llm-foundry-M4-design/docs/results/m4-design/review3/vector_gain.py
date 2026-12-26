"""Third review: gain from word vectors, paired by wording, with a range from resampling the 50 wordings.
Run from the folder holding the unpacked rows."""
import json,numpy as np
L=lambda n:[r for r in json.load(open(n)) if r[0]]
ref=[L(f'r6-lgvec-s0-{f}.json') for f in range(5)]
def by(ps):
    d={}
    for p in ps:
        for f in range(5):
            A=L(p%f); assert len(A)==len(ref[f])
            for r,q in zip(A,ref[f]): assert r[1]==q[1]; d.setdefault((r[1],q[6]),[]).append(r[2])
    return {k:np.mean(v) for k,v in d.items()}
v=by([f'r6-lgvec-s{s}-%d.json' for s in range(3)]); rng=np.random.default_rng(0)
for n,ps in {'from scratch':['rows-scratch-%d.json','rows-scratch-s1-%d.json'],'from scratch, 20% of words hidden':[f'r6-scratch-drop-s{s}-%d.json' for s in(0,1)]}.items():
    b=by(ps); x=np.array([v[k]-b[k] for k in v]); q=np.quantile([rng.choice(x,50).mean() for _ in range(20000)],[.025,.975])
    print('word vectors minus',n,round(x.mean()*100,1),'points, 95% range',(q*100).round(1))
