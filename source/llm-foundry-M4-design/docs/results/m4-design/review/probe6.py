"""Reader + exact executor vs end-to-end, numeric choice, held-out wording. usage: probe2.py reader|direct FOLD STEPS"""
import sys; ARMX,FOLD,ST2=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]); MODE='blind'; NW=int(sys.argv[4]) if len(sys.argv)>4 else 7; sys.argv=['p','typed',str(FOLD),str(ST2)]
src=open('../m4probe/probe.py').read(); exec(src[:src.index("P=init(")]); exec(src[src.index("def ev("):src.index("def report(")])
W={'max':"choose the numerically largest value|pick the biggest number|select the maximum|which option is the highest|take the greatest of the numbers|return the top value|the largest figure wins|give me the number that no other option exceeds|prefer more over less: choose the extreme|find the peak amount",
'min':"choose the numerically smallest value|pick the lowest number|select the minimum|which option is the least|take the smallest of the numbers|return the bottom value|the lowest figure wins|give me the number that no other option is below|prefer less over more: choose the extreme|find the cheapest amount",
'cap':"choose the largest value not exceeding the hard cap|pick the biggest number that stays within the cap|select the maximum that is at most the cap|which option is highest without going over the cap|take the greatest number no larger than the cap|return the top value under or equal to the cap|go as high as the cap allows|the largest figure wins, but anything above the cap is out|use up as much of the cap as possible without breaking it|find the peak amount permitted by the cap",
'floor':"choose the smallest value greater than or equal to the floor|pick the lowest number that still reaches the floor|select the minimum that is at least the floor|which option is least without dropping below the floor|take the smallest number no less than the floor|return the bottom value above or equal to the floor|go as low as the floor allows|the lowest figure wins, but anything under the floor is out|meet the floor with as little extra as possible|find the cheapest amount permitted by the floor",
'near':"choose the value with the smallest absolute distance from the target|pick the number closest to the target|select the option nearest the target|which option is least far from the target|take the number that best matches the target|return the value with minimum error against the target|get as near the target as you can, either side|the closest figure to the target wins|miss the target by as little as possible|find the amount that deviates least from the target"}
OPS=list(W); W={k:v.split('|') for k,v in W.items()}; HOLD={FOLD*2,FOLD*2+1}; SEEN=[i for i in range(10) if i not in HOLD]
for v in W.values():
    for i,t in enumerate(v):
        if i in SEEN: [vocab.setdefault(w.lower(),len(vocab)) for w in scan(t)]
Z=np.load('veclg.npz'); VEC=dict(zip(Z['words'],Z['vec'])); KNOWN=set(vocab)
for v in W.values():
    for t in v: [vocab.setdefault(w.lower(),len(vocab)) for w in scan(t)]   # ids for new words too; only vectors can know them
V=len(vocab)+4; GV=np.zeros((V,300),np.float32)
for w,i_ in vocab.items():
    if w in VEC: GV[i_]=VEC[w]/np.linalg.norm(VEC[w])*4
UNK=np.array([0]*V)
for w,i_ in vocab.items(): UNK[i_]=w not in KNOWN
def ex(op,v,p):
    ok=[x for x in v if (op!='cap' or x<=p['cap']) and (op!='floor' or x>=p['floor'])]
    return None if not ok else max(ok) if op in('max','cap') else min(ok) if op in('min','floor') else min(ok,key=lambda x:(abs(x-p['target']),x))
def gen(rng,hold,big):
    while True:
        op=rng.choice(OPS); hi,n=(200000,rng.randint(12,18)) if big else (1000,rng.randint(4,8)); v=rng.sample(range(hi),n); p={k:rng.randrange(hi) for k in('target','cap','floor')}; a=ex(op,v,p)
        if a is None: continue
        wi=rng.choice([i for i in range(10) if (i in HOLD if hold else i in SEEN)]); t=W[op][wi]; ks=list(p); rng.shuffle(ks)
        c=[(vocab.get(w.lower(),3),0,0,0,None) if not w[0].isdigit() else (1,0,0,0,0.0 if MODE=='blind' else float(w)) for w in scan(t+'. Parameters: '+'; '.join(f'{k}={p[k]}' for k in ks)+'.')]
        num=[i for i,z in enumerate(c) if z[4] is not None]; ptr=num[ks.index({'cap':'cap','floor':'floor','near':'target'}.get(op,ks[0]))]
        vals=[float(p[k]) for k in ks]; return (c,[[(1,0,0,0,float(x))] for x in v],v.index(a),op),(op,ptr,v,a,dict(zip(num,vals)),wi)
def emb(P,a,x,codes,rep):
    i=a[...,0]; num=(i==1)[...,None]*P['e'][1]
    if ARMX[:7]=='scratch': return jnp.where(jnp.asarray(UNK==1)[i][...,None],P['e'][3],P['e'][i])
    return jnp.asarray(GV)[i]@P['gp']+jnp.where(jnp.asarray(UNK==1)[i][...,None],0,P['e'][i])
def hdr(P,C,k):
    B=C[0].shape[0]; codes=jnp.zeros((B,64,NE)); c=emb(P,C[0],C[1],codes,1)
    for a,l in P['enc']: c=mlp(l,att(a,c,None,C[2],True))
    c=nrm(c); m=C[2][...,None]; return ((c*m).sum(1)/m.sum(1))@P['op'], jnp.where(C[0][...,0]==1,c@P['pt'],-1e9)
def rl(P,C,op,pt): a,b=hdr(P,C,0); need=op>=2; return -(jnp.take_along_axis(jax.nn.log_softmax(a),op[:,None],1)[:,0]+need*jnp.take_along_axis(jax.nn.log_softmax(b),pt[:,None],1)[:,0]).mean()
@jax.jit
def rstep(P,st,C,op,pt): l,g=jax.value_and_grad(rl)(P,C,op,pt); u,st=opt.update(g,st,P); return optax.apply_updates(P,u),st,l
rh=jax.jit(lambda P,C:hdr(P,C,0)); import os; SD=int(os.environ.get('SD','0')); P=init(jax.random.PRNGKey(FOLD+100*SD))
if MODE!='direct': k=jax.random.PRNGKey(FOLD+50); P['op']=jax.random.normal(k,(D,5))*.02; P['pt']=jnp.zeros(D); P['gp']=jax.random.normal(jax.random.PRNGKey(9),(300,D))*.06
st=opt.init(P); rng=random.Random(FOLD+100*SD); T1=time.time()
for s in range(1,ST2+1):
    g=[gen(rng,False,False) for _ in range(32)]
    if 'drop' in ARMX: g=[(([(3,)+c[1:] if c[4] is None and rng.random()<.2 else c for c in x[0][0]],)+x[0][1:],x[1]) for x in g]
    if MODE!='direct': C=pad([x[0][0] for x in g],64); P,st,l=rstep(P,st,C,np.array([OPS.index(x[1][0]) for x in g]),np.array([x[1][1] for x in g]))
    else: P,st,l=step(P,st,*batch([x[0] for x in g],rng),jax.random.PRNGKey(s))
rows=[]
for hold in(False,True):
    r2=random.Random(1234); g=[gen(r2,hold,True) for _ in range(960)]
    for i in range(0,960,32):
        z=g[i:i+32]; a,p=map(np.asarray,rh(P,pad([x[0][0] for x in z],64))); a=np.exp(a-a.max(-1,keepdims=True)); a/=a.sum(-1,keepdims=True); p=np.exp(p-p.max(-1,keepdims=True)); p/=p.sum(-1,keepdims=True)
        for x,u,q in zip(z,a,p):
            op,ptr,v,ans,vals,wi=x[1]; o=int(u.argmax()); t=int(q.argmax()); val=vals.get(t,0); prog=OPS[o]==op and (OPS.index(op)<2 or t==ptr)
            uk=sum(UNK[c[0]] for c in x[0][0]); rows.append((hold,op,prog,ex(OPS[o],v,dict(cap=val,floor=val,target=val))==ans,float(u.max()*(q.max() if o>=2 else 1)),int(uk),wi,o,t if o>=2 else -1))
json.dump(rows,open(f'r6-{ARMX}-s{SD}-{FOLD}.json','w')); print(ARMX,SD,FOLD,round(time.time()-T1),'s program right: seen',np.mean([r[2] for r in rows if not r[0]]).round(3),'new',np.mean([r[2] for r in rows if r[0]]).round(3))
