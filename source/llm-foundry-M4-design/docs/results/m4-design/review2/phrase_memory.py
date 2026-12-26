"""Second review: rebuild the test questions from their seed, then compare answer voting and phrase memory.
Run from the folder holding the unpacked rows: phrase_memory.py PATH/m4-design
Phrase memory assumes the user always settles a phrase correctly."""
import re,sys,json,random,collections,numpy as np
D=sys.argv[1]; p=open(D+'/probe.py').read(); s6=open(D+'/review/probe6.py').read()
ns={'re':re}
L_=p.split('\n'); i=[k for k,l in enumerate(L_) if l.startswith('def scan')][0]; j=i+1
while L_[j].startswith((' ','\t')): j+=1
for l in L_[:i]:
    if re.match(r'[A-Z_]+ *= *re\.|[A-Z_]+ *= *r[\'"]',l): exec(l,ns)
exec('\n'.join(L_[i:j]),ns)
scan=ns['scan']; a=s6.index("W={'max'"); exec(s6[a:s6.index("OPS=list")],ns); W={k:v.split('|') for k,v in ns['W'].items()}; OPS=list(W)
def ex(op,v,p):
    ok=[x for x in v if (op!='cap' or x<=p['cap']) and (op!='floor' or x>=p['floor'])]
    return None if not ok else max(ok) if op in('max','cap') else min(ok) if op in('min','floor') else min(ok,key=lambda x:(abs(x-p['target']),x))
def gen(rng,H):
    while True:
        op=rng.choice(OPS); n=rng.randint(12,18); v=rng.sample(range(200000),n); p={k:rng.randrange(200000) for k in('target','cap','floor')}; a=ex(op,v,p)
        if a is None: continue
        wi=rng.choice([i for i in range(10) if i in H]); ks=list(p); rng.shuffle(ks)
        c=scan(W[op][wi]+'. Parameters: '+'; '.join(f'{k}={p[k]}' for k in ks)+'.'); num=[i for i,w in enumerate(c) if w[0].isdigit()]
        return op,wi,v,a,dict(zip(num,[p[k] for k in ks]))
bad=N=0; tot=collections.Counter(); wr=collections.Counter(); cand=[]; stream=[]
for f in range(5):
    R=[[r for r in json.load(open(f'r6-lgvec-s{s}-{f}.json')) if r[0]] for s in range(3)]
    rng=random.Random(1234)
    for z in zip(*R):
        op,wi,v,a,vals=gen(rng,{2*f,2*f+1}); assert (op,wi)==(z[0][1],z[0][6])
        A=[]
        for r in z:
            x=vals.get(r[8],0); y=ex(OPS[r[7]],v,dict(cap=x,floor=x,target=x)); A.append(y); N+=1; bad+=(y==a)!=r[3]
        prog=len({(r[7],r[8]) for r in z})==1; ans=len(set(A))==1 and A[0] is not None
        k='same program' if prog else 'programs differ, same answer' if ans else 'answers differ'
        tot[k]+=1; wr[k]+=(A[0]!=a) if k!='answers differ' else 0
        if k=='answers differ': cand.append((a in A,len(set(A)-{None})))
        stream.append((op,wi,k,A[0]==a,z[0][2] if prog else None))
print('regeneration mismatches',bad,'of',N); n=len(stream)
for k in tot: print(k,tot[k],round(tot[k]/n,3),'answer wrong',wr[k])
print('answer-level: answered',round((tot['same program']+tot['programs differ, same answer'])/n,3),'wrong',round(sum(wr.values())/(n-tot['answers differ']),3),'| program-vote: wrong answer',round(wr['same program']/tot['same program'],3))
print('right answer among candidates when asked',np.mean([c[0] for c in cand]).round(3),'distinct answers',collections.Counter(c[1] for c in cand))
# phrase memory: first time a wording triggers a question, user settles it (oracle); later uses are exact
print('decisions | ask when answers differ: questions, answered %, wrong % | confirm every new phrase: questions, answered %')
for size in (50,100,250,500,1000,4800):
    res=[]
    for sd in range(200):
        st=random.Random(sd).sample(stream,size); mem=set(); q=w=an=0
        for op,wi,k,ok,_ in st:
            if (op,wi) in mem: an+=1
            elif k=='answers differ': q+=1; mem.add((op,wi))
            else: an+=1; w+=not ok
        u=len({x[:2] for x in st}); res.append((q,100*an/size,100*w/max(an,1),u,100*(size-u)/size))
    print(size,'|',*np.mean(res,0).round(1))
