"""Prototype of the version 3.1 rule language (docs/M4-LANGUAGE.md): lang3.py with the fourth review's fixes.
A record of the spec being run, not project code.
usage: lang31.py PATH/docs/spec/cases.json      runs the cases, then random programs"""
import sys,json,re,heapq,random,collections
from fractions import Fraction as F
LIM=2**127-1; BUDGET=10000; DEPTH=64
class Stop(Exception):
    def __init__(s,kind,why=''): super().__init__(kind,why); s.kind,s.why=kind,why
Num=collections.namedtuple('Num','v unit op raw',defaults=(None,'=',None))   # unit: None, 'ms', '%', '$', '/100', ...; v None: too large; raw: the text it came from, so it can serve as a name
Name=collections.namedtuple('Name','t')              # an option's id: always a name, never a number
Score=collections.namedtuple('Score','v')
CONV={'ms':('ms',F(1)),'s':('ms',F(1000)),'min':('ms',F(60000)),'h':('ms',F(3600000))}
D=r'(?:[1-9][0-9]{0,2}(?:,[0-9]{3})+|0|[1-9][0-9]*)(?:\.[0-9]+)?'   # no leading zeros: 007 is text
def chk(x):
    if abs(x.numerator)>LIM or x.denominator>LIM: raise Stop('Overflow')
    return x
def value(t):
    """text -> Num or text. A leading comparison sign is kept, not dropped."""
    if not isinstance(t,str): raise Stop('BadInput','a value must be text')
    t=t.strip(); m=re.fullmatch(rf'(<=|>=|<|>|=)?\s*([$€£])?(-?{D})(?:\s*(/)\s*({D})|\s*(%|[A-Za-z]+))?',t)
    if not m or (m[2] and (m[4] or m[6])): return t
    if len(t)>200: return Num(None,None,m[1] or '=',t)
    n=lambda s:F(s.replace(',',''))
    if m[4] and n(m[5])==0: return t                         # a scale of 0 is not a scale
    v=n(m[3]); big=abs(v.numerator)>LIM or v.denominator>LIM
    return Num(None if big else v,m[2] or ('/'+str(n(m[5])) if m[4] else m[6]),m[1] or '=',t)
def text(x):
    """the name a value stands for; a computed number has none"""
    t=x.t if isinstance(x,Name) else x.raw if isinstance(x,Num) else x
    if not isinstance(t,str): raise Stop('TypeError','needs a name')
    return t
fold=lambda t:' '.join(t.lower().split())
def base(x): c=CONV.get(x.unit); return (chk(x.v*c[1]),c[0]) if c else (x.v,x.unit)
def fields(pairs,taken=()):
    """names that differ only in case or spaces count as the same name; an option's own id cannot be a field"""
    d={}; seen=set(taken)
    for k,v in pairs:
        if not isinstance(k,str): raise Stop('BadInput','a name must be text')
        if fold(k) in seen: raise Stop('Duplicate',k)
        seen.add(fold(k)); d[k]=value(v)
    return d
ARITY=dict(field=1,fact=1,literal=1,param=1,const=1,add=2,sub=2,mul=2,div=2,abs=1,neg=1,clamp=3,amount=2,edge=2,path=2,reaches=2,judge=0,within=2,**{'is':2,'not':1,'<':2,'<=':2,'>':2,'>=':2})
TESTS={'<','<=','>','>=','is','within','reaches','and','or','not'}
def check(p,origin='reader'):
    """static check: known steps, argument counts, tests where tests belong, bands in order"""
    if origin not in('caller','reader'): raise Stop('BadProgram','origin')
    def ex(e,test,opt,d=1):
        if d>DEPTH: raise Stop('BadProgram','too deep')
        if not(isinstance(e,list) and e and isinstance(e[0],str)): raise Stop('BadProgram','not a step')
        k,a=e[0],e[1:]
        if k in('and','or'):
            if len(a)<2 or not test: raise Stop('BadProgram',k)
            [ex(x,True,opt,d+1) for x in a]; return
        if k not in ARITY or len(a)!=ARITY[k]: raise Stop('BadProgram',str(k))
        if (k in TESTS)!=test: raise Stop('BadProgram',k+' in the wrong place')
        if k in('field','judge') and not opt or k=='self': raise Stop('BadProgram',k+' outside pick')
        if k=='const':
            if origin=='reader': raise Stop('BadProgram','const from a reader')
            if not isinstance(a[0],str) or not isinstance(value(a[0]),Num): raise Stop('BadProgram','const')
            return
        if k in('field','fact','param'):
            if not isinstance(a[0],str): raise Stop('BadProgram',k)
            return
        if k=='literal':
            if type(a[0]) is not int or a[0]<0: raise Stop('BadProgram',k)
            return
        if k=='amount':
            if not isinstance(a[1],str): raise Stop('BadProgram',k)
            ex(a[0],False,opt,d+1); return
        for x in a: ex(x,k=='not',opt,d+1)
    if not(isinstance(p,list) and p): raise Stop('BadProgram')
    if p[0]=='pick' and len(p)==5 and p[1] in('max','min') and isinstance(p[2],list) and p[2] and p[4] in(None,'abstain'):
        [ex(x,False,True) for x in p[2]]; p[3] is None or ex(p[3],True,True)
    elif p[0]=='only' and len(p)==3 and p[2] in(None,'abstain'): ex(p[1],True,True)
    elif p[0]=='yes_no' and len(p)==2: ex(p[1],True,False)
    elif p[0]=='bucket' and len(p)==3 and isinstance(p[2],list) and p[2]:
        ex(p[1],False,False)
        for b in p[2]:
            if not(isinstance(b,list) and len(b)==2 and isinstance(b[0],str)): raise Stop('BadProgram','band')
            if not(isinstance(b[1],list) and b[1] and b[1][0] in('const','literal','param')): raise Stop('BadProgram','a bound is a const, literal or param')
            ex(b[1],False,False)                             # so a const bound from a reader is refused here
        if len({fold(b[0]) for b in p[2]})<len(p[2]): raise Stop('BadProgram','band label twice')
    else: raise Stop('BadProgram','form')
def run(p,case):
    """-> (outcome, picked option ids, excluded {id: reason})"""
    exc={}
    try:
        check(p,case.get('origin','reader')); facts=fields(case.get('facts',[])); par=fields(case.get('params',[])); lits=[value(x) for x in case.get('literals',[])]
        def num(x):
            if not isinstance(x,Num): raise Stop('TypeError','needs a number')
            if x.op!='=': raise Stop('TypeError','a limit used as a value')
            if x.v is None: raise Stop('Overflow')
            return x
        links={}; nodes=set(case.get('nodes',[]))           # nodes: names known to exist, with or without links
        for a,b,c in case.get('links',[]):
            c=num(value(c))
            if c.unit: raise Stop('TypeError','link cost with a unit')
            c=c.v
            if c<0: raise Stop('NegativeCost',a+'->'+b)
            if b in links.setdefault(a,{}): raise Stop('Duplicate',a+'->'+b)
            links[a][b]=c; nodes|={a,b}
        ids=[o['id'] for o in case.get('options',[])]
        if not all(isinstance(x,str) for x in ids+list(nodes)): raise Stop('BadInput','a name must be text')
        if len(set(ids))<len(ids): raise Stop('Duplicate','option id')
        opts=[dict(id=o['id'],f=fields(o.get('fields',[]),['id']),j=o.get('judge')) for o in case.get('options',[]) if not o.get('abstain')]
        if any(o['j'] is not None and (type(o['j']) is not int or not 0<=o['j']<=10**6) for o in opts): raise Stop('BadInput','judged score')
        if not opts: raise Stop('Missing','options')
        ab=[o['id'] for o in case.get('options',[]) if o.get('abstain')]
        left=[case.get('budget',BUDGET)]
        def tick():
            left[0]-=1
            if left[0]<0: raise Stop('OverBudget')
        def known(a,b):
            for x in(a,b):
                if x not in nodes: raise Stop('Missing','node '+x)
        def dist(a,b):
            h=[(F(0),a)]; seen=set()
            while h:
                tick(); c,x=heapq.heappop(h)
                if x==b: return c
                if x in seen: continue
                seen.add(x)
                for y,w in links.get(x,{}).items(): tick(); heapq.heappush(h,(chk(c+w),y))
        def same(x,y):
            (a,u),(b,w)=base(x),base(y)
            if u!=w: raise Stop('TypeError',f'{u} against {w}')
            return a,b,u
        def cmp(k,x,y):
            if isinstance(x,Score) or isinstance(y,Score):
                if isinstance(x,Score) and isinstance(y,Num) and y.unit is None and y.op=='=': a,b=x.v,num(y).v
                else: raise Stop('TypeError','a judged score compares only with a plain number')
            else:
                if isinstance(x,Num) and isinstance(y,Num) and y.op!='=':
                    if y.op!=k: raise Stop('TypeError',f'the state says {y.op}, the rule says {k}')
                    y=y._replace(op='=')
                a,b,_=same(num(x),num(y))
            return a<b if k=='<' else a<=b if k=='<=' else a>b if k=='>' else a>=b
        def get(d,k,w):
            if k not in d: raise Stop('Missing',f'{w} {k}')
            return d[k]
        def ev(e,o):
            tick(); k,a=e[0],e[1:]
            if k=='field': return Name(o['id']) if a[0]=='id' else get(o['f'],a[0],'field')
            if k=='fact': return get(facts,a[0],'fact')
            if k=='param': return get(par,a[0],'param')
            if k=='literal':
                if a[0]>=len(lits): raise Stop('Missing','literal')
                return lits[a[0]]
            if k=='const': return value(a[0])
            if k=='judge':
                if o['j'] is None: raise Stop('Missing','judge')
                return Score(F(o['j']))
            if k=='amount':
                x=num(ev(a[0],o)); u=a[1]
                if x.unit in CONV and u in CONV: v,_=base(x); return Num(chk(v/CONV[u][1]))
                if x.unit!=u: raise Stop('TypeError',f'{x.unit} is not {u}')
                return Num(x.v)
            v=[ev(x,o) for x in a]                       # every part is evaluated: no short cut in and/or
            if k=='and': return all(v)
            if k=='or': return any(v)
            if k=='not': return not v[0]
            if k in('<','<=','>','>='): return cmp(k,*v)
            if k=='within':                              # the state supplies the direction: "cost <= 10"
                if not isinstance(v[1],Num) or v[1].op=='=': raise Stop('TypeError','no limit given')
                return cmp(v[1].op,*v)
            if k=='is':
                if any(isinstance(x,Name) for x in v) or all(isinstance(x,str) for x in v): return fold(text(v[0]))==fold(text(v[1]))
                x,y,_=same(num(v[0]),num(v[1])); return x==y
            if k in('edge','path','reaches'):
                v=[text(x) for x in v]; known(*v)
                if k=='edge': r=links.get(v[0],{}).get(v[1])
                else: r=dist(*v)
                if k=='reaches': return r is not None
                if r is None: raise Stop('NoPath',v[0]+'->'+v[1])
                return Num(r)
            x=[num(y) for y in v]
            if k=='abs': return Num(abs(x[0].v),x[0].unit)
            if k=='neg': return Num(-x[0].v,x[0].unit)
            if k=='clamp':
                a1,lo,u=same(x[0],x[1]); a1,hi,u=same(x[0],x[2])
                if lo>hi: raise Stop('TypeError','clamp range')
                return Num(min(max(a1,lo),hi),u)
            if k in('add','sub'): p_,q,u=same(*x); return Num(chk(p_+q if k=='add' else p_-q),u)
            if k=='mul':
                if x[0].unit and x[1].unit: raise Stop('TypeError','unit times unit')
                return Num(chk(x[0].v*x[1].v),x[0].unit or x[1].unit)
            if k=='div':
                if x[1].v==0: raise Stop('DivByZero')
                if x[1].unit: p_,q,_=same(*x); return Num(chk(p_/q))
                return Num(chk(x[0].v/x[1].v),x[0].unit)
        def none(els): return 'NoneFeasible',(ab if els else []),exc
        def named(l):
            m=[o['id'] for o in opts if fold(o['id'])==fold(l)]
            if len(m)!=1: raise Stop('Missing','option '+l)
            return 'Ok',m,exc
        if p[0] in('pick','only'):
            s={}
            for o in opts:
                try:
                    if not(p[0]=='only' and ev(p[1],o) or p[0]=='pick' and (p[3] is None or ev(p[3],o))): exc[o['id']]='test'; continue
                    k=[ev(x,o) for x in p[2]] if p[0]=='pick' else []
                    for x in k: isinstance(x,Score) or num(x)
                    s[o['id']]=k
                except Stop as e:
                    if e.kind!='NoPath': raise            # only "no path" rules an option out; anything else stops the program
                    exc[o['id']]='NoPath'
            if not s: return none(p[-1])
            if p[0]=='pick':
                sg=1 if p[1]=='max' else -1; first=next(iter(s.values())); key={}
                for i,k in s.items():
                    r=[]
                    for x,y in zip(k,first):
                        if isinstance(x,Score)!=isinstance(y,Score): raise Stop('TypeError','score against number')
                        r.append(sg*(x.v if isinstance(x,Score) else same(x,y)[0]))
                    key[i]=r
                b=max(key.values()); win=[i for i,x in key.items() if x==b]
            else: win=list(s)
            return ('Ok' if len(win)==1 else 'Tie'),win,exc
        if p[0]=='yes_no': return named('yes' if ev(p[1],None) else 'no')
        x=num(ev(p[1],None))
        if x.unit: raise Stop('TypeError','band needs a plain number')
        b=[num(ev(y,None)) for _,y in p[2]]
        if any(y.unit for y in b): raise Stop('TypeError','band bound with a unit')
        if any(y.v>=z.v for y,z in zip(b,b[1:])): raise Stop('BadProgram','bands out of order')
        n=[l for (l,_),y in zip(p[2],b) if x.v>=y.v]
        if not n: raise Stop('NoBand')
        return named(n[-1])
    except Stop as e: return e.kind,[],exc
OUT={'Ok','Tie','NoneFeasible','Missing','Duplicate','TypeError','DivByZero','NoPath','NoBand','NegativeCost','Overflow','OverBudget','BadProgram','BadInput'}
if __name__=='__main__':
    C=json.load(open(sys.argv[1]))['cases']; bad=0
    for c in C:
        k,w,x=run(c['program'],c); g=dict(outcome=k,picked=w)
        if 'excluded' in c['expect']: g['excluded']=x
        if g!=c['expect']: bad+=1; print('DIFFERS',c['name'],g,'expected',c['expect'])
    print('cases',len(C),'as expected',len(C)-bad); print('outcomes covered',sorted({c['expect']['outcome'] for c in C}),'not covered',sorted(OUT-{c['expect']['outcome'] for c in C}))
    r=random.Random(7); steps=[k for k in ARITY]+['and','or']; cnt=collections.Counter()
    leaf=lambda:r.choice([['field',r.choice('abcz')],['fact',r.choice('xyn')],['const',r.choice(['0','1','2.5','3 ms','1/10','9'*30])],['param','p'],['literal',r.randrange(3)],['judge']])
    def val(d):
        if d<=0 or r.random()<.25: return leaf()
        k=r.choice(['add','sub','mul','div','abs','neg','clamp','amount','path','edge'])
        return ['amount',val(d-1),r.choice(['ms','/10','s'])] if k=='amount' else [k]+[val(d-1) for _ in range(ARITY[k])]
    def tst(d):
        if d>0 and r.random()<.4: k=r.choice(['and','or','not']); return [k]+[tst(d-1) for _ in range(1 if k=='not' else 2)]
        k=r.choice(['<','<=','>','>=','is','within','reaches']); return [k,val(d-1),val(d-1)]
    r_=r.random
    def deep(n):
        e=['const','1']
        for _ in range(n): e=['abs',e]
        return e
    vs=['1','2','3','-4','5 ms','2 s','7/10','<= 4','n1','n2','word','0','1,000','007','7/0','9'*300,'7c']
    for i in range(200000):
        d=r.randint(0,4); f=r.randrange(4)
        p=['pick',r.choice(['max','min']),[val(d) for _ in range(r.randint(1,2))],r.choice([None,tst(d)]),r.choice([None,'abstain'])] if f==0 else ['only',tst(d),None] if f==1 else ['yes_no',tst(d)] if f==2 else ['bucket',val(d),[[r.choice(['yes','yes','yes',3]),['const','0']],['no',r.choice([['const','5'],['const','5'],['literal',0],5])]]]
        if r.random()<.03: p[r.randrange(1,len(p))]=r.choice([None,[],'x',3,['nope'],['add',['const','1']]])
        simple=r.random()<.6; pool=vs[:3] if simple else vs
        c=dict(facts=[[k,r.choice(pool)] for k in 'xyn'],params=[['p',r.choice(pool)]],literals=[r.choice(pool) for _ in range(3)],origin='reader' if r_()<.1 else 'caller',nodes=['n9'] if r_()<.5 else [],links=[['n1','n2',r.choice(['0','1','3'] if simple else ['-1','2','5 ms','x',4])],['n2','n3','1'],['n1','7c','2']],
            options=[dict(id=i,fields=[[k,r.choice(pool)] for k in 'abc'],judge=r.randint(0,9) if r_()<.99 else r.choice([-1,2.5,None])) for i in('yes','no','n1')])
        if r_()<.01: p=['yes_no',['is',deep(r.randint(50,5000)),['const','1']]]
        k,w,_=run(p,c); assert k in OUT; assert (k=='Ok')==(len(w)==1) or k=='NoneFeasible'; cnt[k]+=1
    print('random programs 200000, no crash or hang; outcomes',dict(sorted(cnt.items())))
