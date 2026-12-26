"""Feasibility probe for M4 (JAX, not project code). Training split only; dev = held-out content groups.
usage: probe.py ARM SEED STEPS   ARM in digits | typed | typed-loop"""
import sys,re,math,json,random,time,hashlib,collections
import numpy as np, jax, jax.numpy as jnp, optax
ARM,SEED,STEPS=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]); MIX=len(sys.argv)>4
FAM=['tree_branch','ordinal_score','numeric_choice','ranking','binary_gate','constrained_choice']
un=lambda s:s.replace('\\n','\n').replace('\\t','\t').replace('\\\\','\\')
rows={f:[] for f in FAM}; dev=[]
for l in open('/home/user/llm-foundry/data/decisions/train.tsv'):
    f=l.rstrip('\n').split('\t')
    if f[1] in rows:
        r=(f[1],un(f[4]),un(f[5]),[un(o) for o in f[6:]],int(f[3]))
        (dev if int(hashlib.sha256(f[2].encode()).hexdigest(),16)%12==0 else rows[f[1]]).append(r)
rs=random.Random(7); rs.shuffle(dev); cnt=collections.Counter(); d2=[]
for r in dev:
    if cnt[r[0]]<400: cnt[r[0]]+=1; d2.append(r)
dev=d2
def rand_tree(rng,anti):
    # random tree; keep it when the most-children rule is wrong (anti) and the goal is not a direct option
    while True:
        n=rng.randint(12,26); ids=rng.sample(range(10,100),n); par=[None]+[rng.randrange(max(0,i-6),i) for i in range(1,n)]
        kid=[[j for j in range(n) if par[j]==i] for i in range(n)]
        if max(map(len,kid))>6: continue
        cur=rng.choice([i for i in range(n) if len(kid[i])>=2] or [0]); ch=kid[cur]
        if len(ch)<2: continue
        def sub(x): return [x]+[y for k in kid[x] for y in sub(k)]
        a=rng.randrange(len(ch)); deep=[y for y in sub(ch[a]) if y!=ch[a]]
        if not deep: continue
        if anti and len(kid[ch[a]])>=max(len(kid[c]) for c in ch): continue
        g=rng.choice(deep); hops=0; x=g
        while x!=ch[a]: x=par[x]; hops+=1
        order=list(range(n)); rng.shuffle(order); nm=lambda i:f'n{ids[i]}'
        st=f'Goal node: {nm(g)}. Current node: {nm(cur)}. Directed tree adjacency:'+''.join('\n'+nm(i)+' -> '+(','.join(map(nm,kid[i])) or 'LEAF') for i in order)
        return ('tree_free',st,TQ,[f'Take branch to child node {nm(c)}' for c in ch],a),hops
TQ=rows['tree_branch'][0][2]
rg=random.Random(99); anti=[rand_tree(rg,True) for _ in range(400)]
TOK=re.compile(r'\n|n\d+(?=\W|$)|-?\d+(?:\.\d+)?|[A-Za-z_]+|[^\w\s]')
vocab={'<pad>':0,'<num>':1,'<ent>':2,'<unk>':3,**{str(d):4+d for d in range(10)},'.d':14,'n':15}
def scan(t):
    for m in TOK.finditer(t): yield m[0]
for f in FAM:
    for r in rows[f][:400]:
        for t in [r[1],r[2],*r[3]]:
            for w in scan(t):
                if not re.fullmatch(r'n\d+|-?\d+(\.\d+)?',w): vocab.setdefault(w.lower(),len(vocab))
NF=24
import functools
@functools.lru_cache(None)
def nfeat(v):
    s=math.copysign(math.log1p(abs(v)),v); return [v/100,v/10 if abs(v)<30 else 0,s/5,1]+[f(v*math.pi/p) for p in (1.,4,16,64,256,1024,.25,.0625,4096,16384) for f in (math.sin,math.cos)]
def enc(t,ents):
    """-> (id, place, entity slot, row-head slot, value or nan)"""
    out=[]; head=0
    for line in t.split('\n'):
        head=0
        for w in scan(line):
            if re.fullmatch(r'n\d+',w):
                if ARM=='digits': out.append((15,0,0,0,None)); out+=[(4+int(c),0,0,0,None) for c in w[1:]]; continue
                e=ents.setdefault(w,len(ents)+1)
                if '->' in line and head==0: head=e
                out.append((2,0,e,head,None))
            elif re.fullmatch(r'-?\d+(\.\d+)?',w):
                if ARM=='digits':
                    a,_,b=w.lstrip('-').partition('.')
                    out+=[(4+int(c),min(len(a)-i,7),0,0,None) for i,c in enumerate(a)]
                    if b: out.append((14,0,0,0,None)); out+=[(4+int(c),min(8+i,10),0,0,None) for i,c in enumerate(b)]
                else: out.append((1,0,0,0,float(w)))
            else: out.append((vocab.get(w.lower(),3),0,0,head,None))
        out.append((vocab.setdefault('\n',len(vocab)),0,0,0,None))
    return out[:-1]
def case(r):
    e={}; c=enc(r[2]+'\n'+r[1],e); return c,[enc(o,e) for o in r[3]],r[4],r[0]
T0=time.time(); tr={f:[case(r) for r in rows[f]] for f in FAM}; DV=[case(r) for r in dev]; AN=[case(r) for r,_ in anti]; V=len(vocab)
def pad(seqs,L):
    a=np.zeros((len(seqs),L,4),np.int32); x=np.zeros((len(seqs),L,NF),np.float32); m=np.zeros((len(seqs),L),bool)
    for i,s in enumerate(seqs):
        for j,t in enumerate(s): a[i,j]=t[:4]; m[i,j]=1; x[i,j]=nfeat(t[4]) if t[4] is not None else 0
    return a,x,m
up=lambda n,g:-(-n//g)*g
def batch(cs,rng):
    n=max(len(c[1]) for c in cs); n=up(n,4); Lc=up(max(len(c[0]) for c in cs),64); Lo=up(max(len(o) for c in cs for o in c[1]),8)
    return pad([c[0] for c in cs],Lc),pad([o for c in cs for o in c[1]+[[]]*(n-len(c[1]))],Lo),np.array([[i<len(c[1]) for i in range(n)] for c in cs]),np.array([c[2] for c in cs])
D,H,NL,NE=64,4,2,64
LOOPS=6 if ARM=='typed-loop' else 1
def init(k):
    ks=iter(jax.random.split(k,200)); g=lambda *s,sd=None:jax.random.normal(next(ks),s)*(sd or s[0]**-.5)
    at=lambda:dict(q=g(D,D),k=g(D,D),v=g(D,D),o=g(D,D)*.5); ml=lambda:dict(a=g(D,128),b=g(D,128),c=g(128,D)*.5)
    return dict(e=g(V,D,sd=.02),p=g(11,D,sd=.02),n=dict(a=g(NF,64),b=g(64,D)*.3),eh=g(NE,D)*.3,rh=g(NE,D)*.3,enc=[(at(),ml()) for _ in range(NL)],cr=(at(),ml()),de=(at(),ml()),s=jnp.zeros(D))
nrm=lambda x:x/jnp.sqrt((x*x).mean(-1,keepdims=True)+1e-5)
def rope(x):
    L,h=x.shape[2],x.shape[3]//2; w=jnp.arange(L)[:,None]*10000.**(-jnp.arange(h)/h); a,b=x[...,:h],x[...,h:]; c,s=jnp.cos(w),jnp.sin(w); return jnp.concatenate([a*c-b*s,a*s+b*c],-1)
def att(p,x,m,mask,r):
    n=nrm(x); m=n if m is None else m; f=lambda y,w:(y@w).reshape(y.shape[0],y.shape[1],H,D//H).swapaxes(1,2); q,k,v=f(n,p['q']),f(m,p['k']),f(m,p['v'])
    if r:q,k=rope(q),rope(k)
    a=q@k.swapaxes(2,3)/math.sqrt(D//H)+jnp.where(mask[:,None,None],0,-1e9); return x+(jax.nn.softmax(a,-1)@v).swapaxes(1,2).reshape(x.shape)@p['o']
def mlp(p,x): n=nrm(x); return x+(jax.nn.silu(n@p['a'])*(n@p['b']))@p['c']
def emb(P,a,x,codes,rep):
    y=P['e'][a[...,0]]+P['p'][a[...,1]]
    if ARM=='digits': return y
    c=codes.repeat(rep,0); t=lambda s:jnp.take_along_axis(c,a[...,s][...,None],1)
    return y+(jax.nn.silu(x@P['n']['a'])@P['n']['b'])*x[...,3:4]+t(2)@P['eh']+t(3)@P['rh']
def fwd(P,C,O,key):
    B=C[0].shape[0]; n=O[0].shape[0]//B; Lo=O[0].shape[1]
    codes=jax.random.normal(key,(B,64,NE)); codes/=jnp.linalg.norm(codes,axis=-1,keepdims=True)*.5; codes=codes.at[:,0].set(0)
    def E(x,m):
        for _ in range(LOOPS):
            for a,l in P['enc']: x=mlp(l,att(a,x,None,m,True))
        return x
    c=E(emb(P,C[0],C[1],codes,1),C[2]); o=E(emb(P,O[0],O[1],codes,n),O[2])
    x=mlp(P['cr'][1],att(P['cr'][0],o.reshape(B,n*Lo,D),c,C[2],False)).reshape(B*n,Lo,D)
    w=O[2][...,None]/jnp.maximum(O[2].sum(1),1)[:,None,None]; h=(x*w).sum(1).reshape(B,n,D)
    for _ in range(LOOPS): h=mlp(P['de'][1],att(P['de'][0],h,c,C[2],False))
    return nrm(h)@P['s']
def loss(P,C,O,m,y,k): s=jnp.where(m,fwd(P,C,O,k),-1e9); return -jnp.take_along_axis(jax.nn.log_softmax(s),y[:,None],1).mean()
sch=optax.warmup_cosine_decay_schedule(0,2e-3,200,STEPS,1e-4); opt=optax.chain(optax.clip_by_global_norm(1.),optax.adamw(sch,weight_decay=.01))
@jax.jit
def step(P,st,C,O,m,y,k): l,g=jax.value_and_grad(loss)(P,C,O,m,y,k); u,st=opt.update(g,st,P); return optax.apply_updates(P,u),st,l
pred=jax.jit(lambda P,C,O,m,k:jnp.where(m,fwd(P,C,O,k),-1e9).argmax(-1))
P=init(jax.random.PRNGKey(SEED)); st=opt.init(P); rng=random.Random(SEED); np_=sum(x.size for x in jax.tree.leaves(P)); print(ARM,SEED,'params',np_,'vocab',V,'prep',round(time.time()-T0),flush=True)
def ev(cs):
    o=sorted(range(len(cs)),key=lambda i:(len(cs[i][1]),len(cs[i][0]))); ok=[0]*len(cs)
    for i in range(0,len(o),32):
        ix=o[i:i+32]; C,O,m,y=batch([cs[j] for j in ix],rng); p=np.asarray(pred(P,C,O,m,jax.random.PRNGKey(5)))
        for j,a,b in zip(ix,p,y): ok[j]=int(a==b)
    return ok
def report(s):
    ok=ev(DV); by=collections.defaultdict(list); [by[c[3]].append(k) for c,k in zip(DV,ok)]; a=ev(AN); h=collections.defaultdict(list); [h[x[1]].append(k) for x,k in zip(anti,a)]
    print(json.dumps(dict(arm=ARM,seed=SEED,step=s,sec=round(time.time()-T1),dev={k:round(100*sum(v)/len(v),1) for k,v in sorted(by.items())},shortcut_free_tree=round(100*sum(a)/len(a),1),by_hops={k:(round(100*sum(v)/len(v)),len(v)) for k,v in sorted(h.items())})),flush=True)
T1=time.time()
for s in range(1,STEPS+1):
    f=FAM[s%len(FAM)]                       # one family per batch: tight padding, equal family weight
    if MIX and f=='tree_branch': cs=[case(rand_tree(rng,False)[0]) if rng.random()<.5 else c for c in rng.sample(tr[f],32)]
    else: cs=rng.sample(tr[f],32)
    P,st,l=step(P,st,*batch(cs,rng),jax.random.PRNGKey(s*7919+SEED))
    if s==20: print('20 steps',round(time.time()-T1,1),'s',flush=True)
    if s%(STEPS//3)==0: report(s)
