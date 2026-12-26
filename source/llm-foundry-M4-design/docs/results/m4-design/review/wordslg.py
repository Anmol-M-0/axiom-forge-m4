import re,json,collections,sys,random
import numpy as np, en_core_web_lg as m
n=m.load(disable=['ner','parser','tagger','lemmatizer']); Vc=n.vocab
# vectors for every word the probes need
src=open('../m4probe/probe2.py').read(); ns={}; a=src.index("W={'max'"); exec(src[a:src.index("OPS=list")],ns)
ws=set(re.findall(r'[a-z]+',' '.join(ns['W'].values()).lower()))|{'parameters','target','cap','floor'}
np.savez('veclg.npz',words=np.array(sorted(ws)),vec=np.stack([Vc[w].vector for w in sorted(ws)]).astype(np.float32)); print('words',len(ws),'missing',[w for w in ws if not Vc[w].has_vector])
# routing: word overlap vs soft match, no training at all
seen={}
for l in open('/home/user/llm-foundry/data/decisions/train.tsv'):
    f=l.rstrip('\n').split('\t')
    if f[1]=='domain_routing': seen.setdefault((f[4].split('\\n')[0]),[]).append((f[4],f[6:],int(f[3])))
stop=set('and of the for to a an or in with on by other across'.split()); tok=lambda t:[w for w in re.findall(r'[a-z]+',t.lower()) if w not in stop]
df=collections.Counter(w for k in seen for w in set(tok(seen[k][0][0]))); N=len(seen); import math
idf=lambda w:math.log((N+1)/(df[w]+1))+.1
C={}
def u(w):
    if w not in C: v=Vc[w].vector; C[w]=v/(np.linalg.norm(v)+1e-8)
    return C[w]
def sc(st,o,kind):
    S=tok(st);O=tok(o)
    if kind=='overlap': return len(set(S)&set(O))/max(len(set(O)),1)
    if kind=='idf overlap': return sum(idf(w) for w in set(O) if w in S)/sum(idf(w) for w in set(O))
    M=np.stack([u(w) for w in O])@np.stack([u(w) for w in S]).T
    if kind=='soft match': return M.max(1).mean()
    x=lambda T:sum(idf(w)*u(w) for w in T); a,b=x(S),x(O); return a@b/np.linalg.norm(a)/(np.linalg.norm(b)+1e-8)
rng=random.Random(1); cs=[rng.choice(v) for v in seen.values()]
for k in('overlap','idf overlap','soft match','idf mean vector'):
    ok=0
    for st,o,y in cs:
        st=st.replace('\\n',' '); s=[float(sc(st,x,k)) for x in o]; b=max(s); t=[i for i,z in enumerate(s) if z>b-1e-9]; ok+=(y in t)/len(t)
    print('routing',k,round(100*ok/len(cs),1),'of',len(cs),'distinct workflows, chance',round(100*sum(1/len(o) for _,o,_ in cs)/len(cs),1))
