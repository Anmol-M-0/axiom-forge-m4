"""Does ONE general front end + ONE small language cover the seven computable families? Training split.
The labeller (question template -> program) is per template; front end and evaluator know no dataset."""
import re,collections,heapq
from fractions import Fraction as F
un=lambda s:s.replace('\\n','\n')
NUM=r'-?\d+(?:\.\d+)?'
VAL=re.compile(rf'^({NUM})(?:/({NUM}))?(?: ?(ms|%|units))?$')
class Q(tuple): pass            # Q(numerator, denominator or None)
def val(t):
    t=t.strip().strip("'"); m=VAL.match(t); return Q((F(m[1]),F(m[2]) if m[2] else None)) if m else t
def record(text):
    """'Head: k v; k=v' -> name, fields. Falls back to: a lone value, or the last identifier as the name."""
    r={'text':text}; ids=re.findall(r'\b[a-z]\d+\b',text); r['name']=ids[-1] if ids else None
    if VAL.match(text.strip()): r['self']=val(text); return r
    body=text.split(': ',1)[1] if re.match(r'^[^:;=]+: ',text) else text
    for p in re.split(r'; |\. |\.$',body):
        m=re.match(r'^(.+?)\s*=\s*(.+)$',p) or re.match(rf'^([A-Za-z_ ]+?) ({NUM}(?:/{NUM})?(?: ?\w+)?)$',p)
        if m: r[m[1].strip()]=val(m[2])
    return r
def doc(state,opts):
    d={'facts':{},'links':collections.defaultdict(dict),'opts':[record(o) for o in opts]}
    head=[]
    for line in state.split('\n'):
        m=re.match(r'^(\w+) -> (.+)$',line)
        if m: d['links'][m[1]]={k:F(1) for k in m[2].split(',') if k!='LEAF'}; continue
        m=re.match(r'^(\w+): (\w+\(\w+=.*)$',line)
        if m: d['links'][m[1]]={a:F(b) for a,b in re.findall(rf'(\w+)\(\w+=({NUM})\)',m[2])}; continue
        head.append(line)
    t=' '.join(head)
    V=r"((?:[^;.:,=<>]|\.\d)+)(?=[;.,]|$)"
    for sep in (r'\s*(?:=|<=|>=)\s*', r': '):      # assignments first; "Heading: x" only if x is no assignment
        for k,v in re.findall(r'([A-Za-z_][\w ]*?)'+sep+V,t): d['facts'].setdefault(k.strip(),val(v))
    return d
class Fail(Exception): pass
def num(x):
    if isinstance(x,Q): return x[0]
    if isinstance(x,(F,int)): return F(x)
    raise Fail('TypeError')
def dist(L,a,b):
    h=[(F(0),a)];seen=set()
    while h:
        c,x=heapq.heappop(h)
        if x==b:return c
        if x in seen:continue
        seen.add(x)
        for y,w in L.get(x,{}).items(): heapq.heappush(h,(c+w,y))
def ev(e,d,o):
    if not isinstance(e,tuple) or isinstance(e,Q): return e
    k,a=e[0],e[1:]
    if k=='field':
        if a[0] not in o: raise Fail('Missing')
        return o[a[0]]
    if k=='fact':
        if a[0] not in d['facts']: raise Fail('Missing')
        return d['facts'][a[0]]
    v=[ev(x,d,o) for x in a]
    if k in('add','sub','mul','div'):
        x,y=map(num,v); return x+y if k=='add' else x-y if k=='sub' else x*y if k=='mul' else x/y
    if k=='abs': return abs(num(v[0]))
    if k=='neg': return -num(v[0])
    if k=='clamp': return min(max(num(v[0]),num(v[1])),num(v[2]))
    if k in('<=','>=','>'): x,y=map(num,v); return x<=y if k=='<=' else x>=y if k=='>=' else x>y
    if k=='is': return v[0]==v[1]
    if k=='and': return all(v)
    if k=='or': return any(v)
    if k=='edge':
        r=d['links'].get(v[0],{}).get(v[1])
        if r is None: raise Fail('NoPath')
        return r
    if k=='path':
        r=dist(d['links'],v[0],v[1])
        if r is None: raise Fail('NoPath')
        return r
    if k=='reaches': return dist(d['links'],v[0],v[1]) is not None
    raise Fail('op '+k)
def run(p,d):
    O=d['opts']; ab=[i for i,o in enumerate(O) if 'abstain' in o['text'].lower()]
    if p[0]=='pick':
        _,dr,e,w,els=p; s={}
        for i,o in enumerate(O):
            try:
                if w is None or ev(w,d,o): s[i]=tuple(num(ev(x,d,o)) for x in e)
            except Fail: pass            # an option that lacks a field is not feasible
        if not s: return ab if els=='abstain' else []
        b=(max if dr=='max' else min)(s.values()); return [i for i,x in s.items() if x==b]
    if p[0]=='yes_no': w='yes' if ev(p[1],d,{}) else 'no'; return [i for i,o in enumerate(O) if o['text'].lower()==w]
    if p[0]=='bucket':
        x=num(ev(p[1],d,{})); n=[l for l,b in p[2] if x>=b][-1]; return [i for i,o in enumerate(O) if o['text']==n]
def label(f,q):
    n=[F(x) for x in re.findall(rf'(?<![a-z\d.]){NUM}',q)]; fi=lambda k:('field',k); fa=lambda k:('fact',k)
    if f=='numeric_choice':
        s=('self',); s=fi('self')
        if 'largest value.' in q: return('pick','max',(s,),None,None)
        if 'numerically smallest' in q: return('pick','min',(s,),None,None)
        if 'distance' in q: return('pick','min',(('abs',('sub',s,n[0])),s),None,None)
        if 'threshold' in q: return('pick','min',(s,),('>=',s,n[0]),None)
        return('pick','max',(s,),('<=',s,n[0]),'abstain')
    if f in('ranking','constrained_choice'):
        T=re.search(r'utility = (.*?)\.(?: |$)',q)[1].split(' - '); e=None
        for t in T:
            m=re.search(r'\((\w+)/(\d+)\)',t); x=('div',fi(m[1]),F(m[2])) if m else fi(re.search(r'[a-z]+',t)[0])
            for c in re.findall(NUM,re.sub(r'\(.*','',t)): x=('mul',F(c),x)
            e=x if e is None else ('sub',e,x)
        w=('and',)+tuple(('<=',fi(k),fa(k)) for k in('cost','risk','latency')) if f[0]=='c' else None
        return('pick','max',(e,),w,'abstain' if w else None)
    if f=='ordinal_score':
        e=('clamp',('div',('add',('add',('mul',F('0.55'),fa('severity')),('mul',F(3),fa('repeat_occurrences'))),('mul',F('0.25'),fa('affected_scope'))),F('1.1')),F(0),F(100))
        return('bucket',e,[('very_low',0),('low',20),('moderate',40),('high',60),('critical',80)])
    if f=='binary_gate':
        if 'latency' in q: return('yes_no',('and',('>',fa('p95_latency_ms'),n[0]),('is',fa('impact'),re.search(r"'(.*?)'",q)[1])))
        if ' OR ' in q: return('yes_no',('or',('>=',fa('error_rate'),n[0]),('is',fa('impact'),'many users')))
        return('yes_no',('and',('>=',fa('retries'),n[0]),('>=',fa('error_rate'),n[1])))
    if f=='tree_branch': return('pick','max',(F(1),),('reaches',fi('name'),fa('Goal node')),None)
    if f=='graph_navigation': return('pick','min',(('add',('edge',fa('current'),fi('name')),('path',fi('name'),fa('destination'))),),None,None)
size=lambda p:1+sum(map(size,p)) if isinstance(p,(tuple,list)) else 1
c=collections.defaultdict(collections.Counter); sh=collections.defaultdict(list); bad={}
for l in open('/home/user/llm-foundry/data/decisions/train.tsv'):
    f=l.rstrip('\n').split('\t'); q=un(f[5]); 
    if f[1] in('mcq_grounded','domain_routing','abstention','multi_question'): continue
    try: r=run(label(f[1],q),doc(un(f[4]),[un(x) for x in f[6:]]))
    except Exception as x: r='crash '+repr(x)[:60]
    y=int(f[3]); k='right' if r==[y] else 'tie' if isinstance(r,list) and y in r else 'wrong'; c[f[1]][k]+=1; sh[f[1]].append(size(label(f[1],q)))
    if k=='wrong': bad.setdefault(f[1],(r,y,f[4][:200],q[:120],f[6:9]))
for k,v in c.items(): print(k,dict(v),'program nodes max',max(sh[k]),bad.get(k,''))
