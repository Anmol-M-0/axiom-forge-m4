"""Exact programs per family on the training split: are the labels computable from the text?"""
import re,collections,heapq
from fractions import Fraction as F
un=lambda s:s.replace('\\n','\n'); N=lambda s:[F(x) for x in re.findall(r'\d+(?:\.\d+)?',s)]
def field(o,k): m=re.search(k+r'[ =](\d+)',o); return F(m[1]) if m else None
def argbest(v): b=max(x for x in v if x is not None); return [i for i,x in enumerate(v) if x==b]
def run(fam,s,q,o):
    ab=[i for i,x in enumerate(o) if 'abstain' in x.lower()]
    if fam=='numeric_choice':
        v=[F(x) if re.fullmatch(r'\d+',x) else None for x in o]; n=N(q)
        if 'largest value.' in q: return argbest(v)
        if 'numerically smallest' in q: return argbest([None if x is None else -x for x in v])
        if 'absolute distance' in q: return argbest([None if x is None else (-abs(x-n[0]),-x) for x in v])
        if 'threshold' in q: return argbest([-x if x is not None and x>=n[0] else None for x in v]+[F(-10**12)])
        w=[x if x is not None and x<=n[0] else None for x in v]
        return argbest(w) if any(x is not None for x in w) else ab
    if fam=='ordinal_score':
        a=N(s); x=min(100,max(0,(F('0.55')*a[0]+3*a[2]+F('0.25')*a[3])/F('1.1'))); l='very_low low moderate high critical'.split()[min(4,int(x//20))]; return [i for i,y in enumerate(o) if y==l]
    if fam=='binary_gate':
        r,e=F(re.search(r'retries=(\d+)',s)[1]),F(re.search(r'error_rate=([\d.]*\d)',s)[1]); l=F(re.search(r'latency_ms=(\d+)',s)[1]); m=(re.search(r"impact is '([^']*)'",q) or [0,'many users'])[1] in s; n=[F(x) for x in re.findall(r'(?<![a-z\d])\d+(?:\.\d+)?',q)]
        y=(l>n[0] and m) if 'latency' in q else (e>=n[0] or m) if ' OR ' in q else (r>=n[0] and e>=n[1]); return [i for i,x in enumerate(o) if x.lower()==('yes' if y else 'no')]
    if fam in('ranking','constrained_choice'):
        c=[a for a in re.search(r'utility = (.*?)\.(?: |$)',q)[1].split(' - ')]
        def w(t): 
            r=F(1)
            for x in re.findall(r'\d+(?:\.\d+)?',t): r*=F(x)
            return r
        W=[w(c[0]),w(c[1]),w(c[2]),w(re.sub(r'\(.*','',c[3]))/10 if '/' in c[3] else w(c[3])]
        lim=None
        if fam[0]=='c': a=re.search(r'cost <= (\d+); risk <= (\d+)/10; latency <= (\d+)',s); lim=[F(x) for x in a.groups()]
        v=[]
        for x in o:
            z=[field(x,k) for k in('quality','cost','risk','latency')]
            v.append(None if z[0] is None or lim and any(p>m for p,m in zip(z[1:],lim)) else W[0]*z[0]-W[1]*z[1]-W[2]*z[2]-W[3]*z[3])
        return argbest(v) if any(x is not None for x in v) else ab
    if fam=='tree_branch':
        adj={a:[] if b=='LEAF' else b.split(',') for a,b in(l.split(' -> ') for l in s.split('\n')[1:])}; g=re.search(r'Goal node: (\w+)',s)[1]
        has=lambda x:x==g or any(map(has,adj[x])); return [i for i,x in enumerate(o) if has(x.split()[-1])]
    if fam=='graph_navigation':
        G={l.split(':')[0]:[(a,int(c)) for a,c in re.findall(r'(\w+)\(cost=(\d+)\)',l.split(':',1)[1])] for l in s.split('\n')[1:]}; t=re.search(r'destination=(\w+)',s)[1]; cur=re.search(r'current=(\w+)',s)[1]
        def d(a):
            h=[(0,a)];seen=set()
            while h:
                c,x=heapq.heappop(h)
                if x==t:return c
                if x in seen:continue
                seen.add(x); [heapq.heappush(h,(c+w,y)) for y,w in G.get(x,[])]
        e=dict(G[cur]); v=[]
        for x in o: k=re.search(r'Move to (\w+)',x)[1]; r=d(k); v.append(None if r is None else -(e[k]+r))
        return argbest(v)
c=collections.defaultdict(collections.Counter)
for l in open('/home/user/llm-foundry/data/decisions/train.tsv'):
    f=l.rstrip('\n').split('\t')
    try: r=run(f[1],un(f[4]),un(f[5]),f[6:])
    except Exception as e: r='err'; c[f[1]]['e:'+repr(e)[:50]]+=1
    if r is None: continue
    y=int(f[3]); c[f[1]]['n']+=1; c[f[1]]['unique and right' if r==[y] else 'tie incl. label' if r!='err' and y in r else 'wrong']+=1
for k,v in c.items(): print(k,dict(v))
