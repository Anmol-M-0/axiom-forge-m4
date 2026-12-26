"""Reader + exact executor vs end-to-end, numeric choice, held-out wording. usage: probe2.py reader|direct FOLD STEPS"""
import sys; MODE,FOLD,ST2=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]); NW=int(sys.argv[4]) if len(sys.argv)>4 else 7; sys.argv=['p','typed',str(FOLD),str(ST2)]
src=open('probe.py').read(); exec(src[:src.index("P=init(")]); exec(src[src.index("def ev("):src.index("def report(")])
W={'max':"choose the numerically largest value|pick the biggest number|select the maximum|which option is the highest|take the greatest of the numbers|return the top value|the largest figure wins|give me the number that no other option exceeds|prefer more over less: choose the extreme|find the peak amount",
'min':"choose the numerically smallest value|pick the lowest number|select the minimum|which option is the least|take the smallest of the numbers|return the bottom value|the lowest figure wins|give me the number that no other option is below|prefer less over more: choose the extreme|find the cheapest amount",
'cap':"choose the largest value not exceeding the hard cap|pick the biggest number that stays within the cap|select the maximum that is at most the cap|which option is highest without going over the cap|take the greatest number no larger than the cap|return the top value under or equal to the cap|go as high as the cap allows|the largest figure wins, but anything above the cap is out|use up as much of the cap as possible without breaking it|find the peak amount permitted by the cap",
'floor':"choose the smallest value greater than or equal to the floor|pick the lowest number that still reaches the floor|select the minimum that is at least the floor|which option is least without dropping below the floor|take the smallest number no less than the floor|return the bottom value above or equal to the floor|go as low as the floor allows|the lowest figure wins, but anything under the floor is out|meet the floor with as little extra as possible|find the cheapest amount permitted by the floor",
'near':"choose the value with the smallest absolute distance from the target|pick the number closest to the target|select the option nearest the target|which option is least far from the target|take the number that best matches the target|return the value with minimum error against the target|get as near the target as you can, either side|the closest figure to the target wins|miss the target by as little as possible|find the amount that deviates least from the target"}
OPS=list(W); W={k:v.split('|') for k,v in W.items()}; HOLD={(FOLD*3+i)%10 for i in range(3)}; SEEN=[(FOLD*3+3+i)%10 for i in range(7)][:NW]
for v in W.values():
    for i,t in enumerate(v):
        if i in SEEN: [vocab.setdefault(w.lower(),len(vocab)) for w in scan(t)]
V=len(vocab)+4
def ex(op,v,p):
    ok=[x for x in v if (op!='cap' or x<=p['cap']) and (op!='floor' or x>=p['floor'])]
    return None if not ok else max(ok) if op in('max','cap') else min(ok) if op in('min','floor') else min(ok,key=lambda x:(abs(x-p['target']),x))
def gen(rng,hold,big):
    while True:
        op=rng.choice(OPS); hi,n=(200000,rng.randint(12,18)) if big else (1000,rng.randint(4,8)); v=rng.sample(range(hi),n); p={k:rng.randrange(hi) for k in('target','cap','floor')}; a=ex(op,v,p)
        if a is None: continue
        t=rng.choice([x for i,x in enumerate(W[op]) if (i in HOLD if hold else i in SEEN)]); ks=list(p); rng.shuffle(ks)
        c=[(vocab.get(w.lower(),3),0,0,0,None) if not w[0].isdigit() else (1,0,0,0,0.0 if MODE=='blind' else float(w)) for w in scan(t+'. Parameters: '+'; '.join(f'{k}={p[k]}' for k in ks)+'.')]
        num=[i for i,z in enumerate(c) if z[4] is not None]; ptr=num[ks.index({'cap':'cap','floor':'floor','near':'target'}.get(op,ks[0]))]
        vals=[float(p[k]) for k in ks]; return (c,[[(1,0,0,0,float(x))] for x in v],v.index(a),op),(op,ptr,v,a,dict(zip(num,vals)))
def hdr(P,C,k):
    B=C[0].shape[0]; codes=jnp.zeros((B,64,NE)); c=emb(P,C[0],C[1],codes,1)
    for a,l in P['enc']: c=mlp(l,att(a,c,None,C[2],True))
    c=nrm(c); m=C[2][...,None]; return ((c*m).sum(1)/m.sum(1))@P['op'], jnp.where(C[0][...,0]==1,c@P['pt'],-1e9)
def rl(P,C,op,pt): a,b=hdr(P,C,0); need=op>=2; return -(jnp.take_along_axis(jax.nn.log_softmax(a),op[:,None],1)[:,0]+need*jnp.take_along_axis(jax.nn.log_softmax(b),pt[:,None],1)[:,0]).mean()
@jax.jit
def rstep(P,st,C,op,pt): l,g=jax.value_and_grad(rl)(P,C,op,pt); u,st=opt.update(g,st,P); return optax.apply_updates(P,u),st,l
rh=jax.jit(lambda P,C:hdr(P,C,0)); P=init(jax.random.PRNGKey(FOLD))
if MODE!='direct': k=jax.random.PRNGKey(FOLD+50); P['op']=jax.random.normal(k,(D,5))*.02; P['pt']=jnp.zeros(D)
st=opt.init(P); rng=random.Random(FOLD); T1=time.time()
for s in range(1,ST2+1):
    g=[gen(rng,False,False) for _ in range(32)]
    if MODE!='direct': C=pad([x[0][0] for x in g],64); P,st,l=rstep(P,st,C,np.array([OPS.index(x[1][0]) for x in g]),np.array([x[1][1] for x in g]))
    else: P,st,l=step(P,st,*batch([x[0] for x in g],rng),jax.random.PRNGKey(s))
out={}
for nm,h,b in[('seen wording',0,0),('new wording',1,0),('seen wording, big numbers',0,1),('new wording, big numbers',1,1)]:
    r2=random.Random(1234); g=[gen(r2,bool(h),bool(b)) for _ in range(640)]
    if MODE=='direct': ok=ev([x[0] for x in g])
    else:
        ok=[]
        for i in range(0,640,32):
            z=g[i:i+32]; a,p=map(np.asarray,rh(P,pad([x[0][0] for x in z],64)))
            for x,u,q in zip(z,a,p):
                val=x[1][4].get(int(q.argmax()),0); ok.append(ex(OPS[int(u.argmax())],x[1][2],dict(cap=val,floor=val,target=val))==x[1][3])
    out[nm]=round(100*sum(ok)/len(ok),1)
print(json.dumps(dict(mode=MODE,fold=FOLD,wordings=NW,steps=ST2,sec=round(time.time()-T1),**out)))
