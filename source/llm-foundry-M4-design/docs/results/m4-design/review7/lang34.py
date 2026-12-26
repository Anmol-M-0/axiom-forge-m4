"""Prototype of the version 3.4 rule language (docs/M4-LANGUAGE.md): lang33.py with the fixes for the seventh review.
A record of the spec being run, not project code.
usage: lang34.py PATH/docs/spec/cases.json      the cases
       lang34.py --lines < REQUESTS             one JSON request per line -> one JSON result per line"""
import sys,json,re,heapq,collections
from fractions import Fraction as F
LANGUAGE='3.4'; LIM=2**127-1; BUDGET=100000; DEPTH=64; DIGITS=76
BYTES=4*2**20; NEST=100; TEXT=4096; STEPS=10000; NAMES=1000; OPTIONS=10000; NODES=10000; LINKS=100000; FIELDS=100000; TEXTS=100000   # section 5 of the spec
class Stop(Exception):
    def __init__(s,kind,why=''): super().__init__(kind,why); s.kind,s.why=kind,why
Num=collections.namedtuple('Num','v unit op raw',defaults=(None,'=',None))   # unit: None, 'ms', '%', '$', '/100', ...; v None: too large; raw: the text it came from, so it can serve as a name
Name=collections.namedtuple('Name','t')              # an option's id, or a value marked "name": never a number
Score=collections.namedtuple('Score','v')
CONV={'ms':('ms',F(1)),'s':('ms',F(1000)),'min':('ms',F(60000)),'h':('ms',F(3600000))}
SP=' \t\r\n'                                          # the only characters that count as space
D=r'(?:[1-9][0-9]{0,2}(?:,[0-9]{3})+|0|[1-9][0-9]*)(?:\.[0-9]+)?'   # no leading zeros: 007 is text
VAL=re.compile(rf'(<=|>=|<|>|=)?[{SP}]*(?:([$€£])(-?{D})|(-?{D})(?:[{SP}]*/[{SP}]*({D})|[{SP}]*(%|ms|s|min|h)|[{SP}]+([A-Za-z]+))?)')   # other units need a space: 7c is a code
fits=lambda x:abs(x.numerator)<=LIM and x.denominator<=LIM
def chk(x):
    if not fits(x): raise Stop('Overflow')
    return x
def long(s):
    """more than 76 digits, zeros at the end of a decimal part not counted: a reader with 256-bit integers never needs more"""
    w,_,d=s.lstrip('-').partition('.'); return len(w.replace(',','')+d.rstrip('0'))>DIGITS
def value(t):
    """text -> Num or text. A leading comparison sign is kept, not dropped."""
    t=t.strip(SP); m=VAL.fullmatch(t)
    if not m: return t
    op,cur,a,b,scale,u1,u2=m.groups(); op=op or '='
    n=lambda s:F(s.replace(',',''))
    if len(t)>200 or long(a or b) or scale and long(scale): return Num(None,None,op,t)
    if scale and n(scale)==0: return t                       # a scale of 0 is not a scale
    v=n(a or b)
    if scale and not fits(n(scale)): return Num(None,None,op,t)
    return Num(v if fits(v) else None,cur or ('/'+str(n(scale)) if scale else u1 or u2),op,t)
def text(x):
    """the name a value stands for; a computed number has none"""
    t=x.t if isinstance(x,Name) else x.raw if isinstance(x,Num) else x
    if not isinstance(t,str): raise Stop('TypeError','needs a name')
    return t
def fold(t):
    """case is ignored for A-Z only, so every implementation agrees"""
    return ' '.join(w for w in re.split(f'[{SP}]+',re.sub('[A-Z]',lambda m:m[0].lower(),t)) if w)
def base(x): c=CONV.get(x.unit); return (chk(x.v*c[1]),c[0]) if c else (x.v,x.unit)
ARITY=dict(field=1,fact=1,literal=1,param=1,const=1,add=2,sub=2,mul=2,div=2,abs=1,neg=1,clamp=3,amount=2,edge=2,path=2,reaches=2,judge=0,within=2,**{'is':2,'not':1,'<':2,'<=':2,'>':2,'>=':2})
TESTS={'<','<=','>','>=','is','within','reaches','and','or','not'}
def bad(why): raise Stop('BadProgram',why)
def check(p,origin):
    """static check: known steps, argument counts, tests where tests belong"""
    def ex(e,test,opt,d=1):
        if d>DEPTH: bad('too deep')
        if not isinstance(e,list) or not e or not isinstance(e[0],str): bad('not a step')
        k,a=e[0],e[1:]
        if k in('and','or'):
            if len(a)<2: bad(k)
        elif k not in ARITY or len(a)!=ARITY[k]: bad(k)
        if (k in TESTS)!=test: bad(k+' in the wrong place')
        if k in('field','judge') and not opt: bad(k+' outside pick')
        if k=='const':
            if origin=='reader': bad('const from a reader')
            x=value(a[0]) if isinstance(a[0],str) else None
            if not isinstance(x,Num) or x.op!='=' or x.raw[0]=='=': bad('const')
        elif k in('field','fact','param'):
            if not isinstance(a[0],str): bad(k)
        elif k=='literal':
            if type(a[0]) is not int or a[0]<0: bad(k)
        elif k=='amount':
            if not isinstance(a[1],str): bad(k)
            ex(a[0],False,opt,d+1)
        else:
            for x in a: ex(x,k in('and','or','not'),opt,d+1)
    if not isinstance(p,list) or not p: bad('form')
    f,n=p[0],len(p)
    if f=='pick':
        if n!=5 or p[1] not in('max','min') or not isinstance(p[2],list) or not p[2] or p[4] not in(None,'abstain'): bad('form')
        for x in p[2]: ex(x,False,True)
        if p[3] is not None: ex(p[3],True,True)
    elif f=='only':
        if n!=3 or p[2] not in(None,'abstain'): bad('form')
        ex(p[1],True,True)
    elif f=='yes_no':
        if n!=2: bad('form')
        ex(p[1],True,False)
    elif f=='bucket':
        if n!=3 or not isinstance(p[2],list) or not p[2]: bad('form')
        ex(p[1],False,False); seen=set()
        for b in p[2]:
            if not isinstance(b,list) or len(b)!=2 or not isinstance(b[0],str): bad('band')
            if fold(b[0]) in seen: bad('band label twice')
            seen.add(fold(b[0])); ex(b[1],False,False)       # so a const bound from a reader is refused here
            if b[1][0] not in('const','literal','param'): bad('a bound is a const, literal or param')
    else: bad('form')
def large(why): raise Stop('TooLarge',why)
def small(p,c):
    """counts and text lengths, before anything else looks at the program or the input. A part of the wrong shape is left for later checks"""
    def texts(x):
        q=[x]
        while q:
            y=q.pop()
            if isinstance(y,str):
                if len(y.encode('utf-8','surrogatepass'))>TEXT: large('text')
            elif isinstance(y,list): q.extend(y)
            elif isinstance(y,dict): q.extend(y); q.extend(y.values())
    q=[p]; n=1                                          # every list counts, the outermost too
    while q:
        for y in q.pop():
            if isinstance(y,list):
                n+=1; q.append(y)
                if n>STEPS: large('program')
    texts(p)
    if not isinstance(c,dict): return
    size=lambda x:len(x) if isinstance(x,list) else 0
    for k,m in dict(facts=NAMES,params=NAMES,literals=NAMES,values=NAMES,nodes=NODES,links=LINKS,options=OPTIONS).items():
        if size(c.get(k))>m: large(k)
    f=[size(o.get('fields')) for o in c.get('options',[]) if isinstance(o,dict)] if size(c.get('options')) else []
    if max(f,default=0)>NAMES or sum(f)>FIELDS: large('fields')
    if sum(size(x[1]) for x in c['values'] if isinstance(x,list) and len(x)==2)>TEXTS if size(c.get('values')) else False: large('listed texts')
    texts(c)
KEYS={'facts','params','literals','nodes','links','options','values','origin','budget'}
def shape(ok,why):
    if not ok: raise Stop('BadInput',why)
def pairs(l,taken=()):
    """[name, value] or [name, value, "name"]; names that differ only in case or spaces count as the same"""
    shape(isinstance(l,list),'a list of pairs'); d={}; seen=set(taken)
    for x in l:
        shape(isinstance(x,list) and len(x) in(2,3) and all(isinstance(y,str) for y in x) and x[2:] in([],['name']),'a pair of texts')
        if fold(x[0]) in seen: raise Stop('Duplicate',x[0])
        seen.add(fold(x[0])); d[x[0]]=Name(x[1].strip(SP)) if x[2:] else value(x[1])
    return d
def num(x):
    if not isinstance(x,Num): raise Stop('TypeError','needs a number')
    if x.op!='=': raise Stop('TypeError','a limit used as a value')
    if x.v is None: raise Stop('Overflow')
    return x
def listed(vals,name,x):
    """a listed set of values is final, like a listed set of nodes"""
    if name in vals and fold(text(x)) not in vals[name]: raise Stop('Missing',f'{text(x)} is not a listed value of {name}')
def read(c):
    """checks the whole input, in this order, before the rule runs"""
    shape(isinstance(c,dict),'an object'); shape(set(c)<=KEYS,'unknown key'); shape('budget' not in c or type(c['budget']) is int and 0<c['budget']<=BUDGET,'budget')
    facts=pairs(c.get('facts',[])); par=pairs(c.get('params',[]))
    shape(isinstance(c.get('literals',[]),list) and all(isinstance(x,str) for x in c.get('literals',[])),'literals are texts')
    given='nodes' in c; l=c.get('nodes',[]); shape(isinstance(l,list) and all(isinstance(x,str) for x in l),'nodes are texts')
    nodes={}                                            # folded -> exact: two spellings of one name are refused
    def node(x):
        if nodes.setdefault(fold(x),x)!=x: raise Stop('Duplicate','node '+x)
    for x in l:
        if fold(x) in nodes: raise Stop('Duplicate','node '+x)
        node(x)
    links={}; shape(isinstance(c.get('links',[]),list),'links')
    for x in c.get('links',[]):
        shape(isinstance(x,list) and len(x)==3 and all(isinstance(y,str) for y in x),'a link is three texts')
        a,b=x[:2]
        for y in(a,b):
            if given and nodes.get(fold(y))!=y: raise Stop('Missing','node '+y)   # a listed set of nodes is final
            node(y)
        w=num(value(x[2]))
        if w.unit: raise Stop('TypeError','link cost with a unit')
        if w.v<0: raise Stop('NegativeCost',a+'->'+b)
        if b in links.setdefault(a,{}): raise Stop('Duplicate',a+'->'+b)
        links[a][b]=w.v
    opts=[]; ab=[]; ids=set(); shape(isinstance(c.get('options',[]),list),'options')
    for o in c.get('options',[]):
        shape(isinstance(o,dict) and set(o)<={'id','fields','judge','abstain'} and isinstance(o.get('id'),str),'an option')
        shape(type(o.get('abstain',False)) is bool,'abstain is true or false')
        shape('judge' not in o or type(o['judge']) is int and 0<=o['judge']<=10**6,'judged score')
        if fold(o['id']) in ids: raise Stop('Duplicate','option '+o['id'])
        ids.add(fold(o['id'])); f=pairs(o.get('fields',[]),['id'])
        if o.get('abstain'): ab.append(o['id'])
        else: opts.append(dict(id=o['id'],f=f,j=o.get('judge')))
    if len(ab)>1: raise Stop('Duplicate','abstain option')
    if not opts: raise Stop('Missing','options')
    vals={}; seen={'id'}; shape(isinstance(c.get('values',[]),list),'values')      # name -> the only texts it may hold
    for x in c.get('values',[]):
        shape(isinstance(x,list) and len(x)==2 and isinstance(x[0],str) and isinstance(x[1],list) and all(isinstance(y,str) for y in x[1]),'a name and its texts')
        if fold(x[0]) in seen: raise Stop('Duplicate','values of '+x[0])
        seen.add(fold(x[0])); vals[x[0]]={fold(y) for y in x[1]}
        if len(vals[x[0]])<len(x[1]): raise Stop('Duplicate','a value of '+x[0])
        held=[d[x[0]] for d in[facts,par]+[o['f'] for o in opts] if x[0] in d]
        if not held: raise Stop('Missing','nothing is called '+x[0])       # a misspelled name here would check nothing
        for y in held: listed(vals,x[0],y)
    warn=['nodes not listed'] if links and not given else []
    return facts,par,[value(x) for x in c.get('literals',[])],set(nodes.values()),links,opts,ab,warn,vals
def run(p,c):
    """-> (outcome, picked option ids, excluded {id: reason}, warnings). After an error the last three are empty"""
    exc={}; warn=[]
    try:
        origin=c.get('origin','reader') if isinstance(c,dict) else 'reader'
        if origin not in('caller','reader'): bad('origin')
        small(p if isinstance(p,list) else [],c); check(p,origin); facts,par,lits,nodes,links,opts,ab,warn,vals=read(c); left=c.get('budget',BUDGET)
        def named(l):
            m=[o['id'] for o in opts if fold(o['id'])==fold(l)]
            if not m: raise Stop('Missing','option '+l)
            return 'Ok',m,exc,warn
        if p[0]=='yes_no': named('yes'); named('no')          # both must be offered, whichever is the answer
        def tick():
            nonlocal left
            left-=1
            if left<0: raise Stop('OverBudget')
        into=collections.defaultdict(list); reach={}; cost={}
        for a,m in links.items():
            for b,w in m.items(): into[b].append((a,w))
        def sources(b):
            """nodes with a route to b. Charged once per goal: one step per node and per link into it, whatever the search order"""
            if b not in reach:
                s={b}; q=[b]
                while q:
                    x=q.pop(); tick()
                    for a,_ in into[x]:
                        tick()
                        if a not in s: s.add(a); q.append(a)
                reach[b]=s
            return reach[b]
        def costs(b):
            """cheapest route to b from everywhere, no extra charge; a sum that does not fit is an error wherever it arises"""
            if b not in cost:
                d={}; h=[(F(0),b)]
                while h:
                    v,x=heapq.heappop(h)
                    if x in d: continue
                    d[x]=v
                    for a,w in into[x]: heapq.heappush(h,(chk(v+w),a))
                cost[b]=d
            return cost[b]
        def same(x,y):
            (a,u),(b,w)=base(x),base(y)
            if u!=w: raise Stop('TypeError',f'{u} against {w}')
            return a,b,u
        def cmp(k,x,y):
            if isinstance(x,Score):
                y=num(y)
                if y.unit: raise Stop('TypeError','a judged score compares only with a plain number')
                a,b=x.v,y.v
            else:
                x=num(x)
                if isinstance(y,Num) and y.op!='=':
                    if y.op!=k: raise Stop('TypeError',f'the state says {y.op}, the rule says {k}')
                    y=y._replace(op='=')
                a,b,_=same(x,num(y))
            return a<b if k=='<' else a<=b if k=='<=' else a>b if k=='>' else a>=b
        def get(d,k,w):
            if k not in d: raise Stop('Missing',f'{w} {k}')
            return d[k]
        def parts(es,o):
            """evaluates every part; any other error wins over NoPath, which stands for "unknown" (None)"""
            r=[]
            for e in es:
                try: r.append(ev(e,o))
                except Stop as s:
                    if s.kind!='NoPath': raise
                    r.append(None)
            return r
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
            v=parts(a[:1] if k=='amount' else a,o)
            if k=='and' and False in v: return False         # one false part settles "and", one true part settles "or"
            if k=='or' and True in v: return True
            if None in v: raise Stop('NoPath')
            if k in('and','or'): return k=='and'
            if k=='not': return not v[0]
            if k=='amount':
                x=num(v[0]); u=a[1]
                if x.unit in CONV and u in CONV: return Num(chk(base(x)[0]/CONV[u][1]))
                if x.unit!=u: raise Stop('TypeError',f'{x.unit} is not {u}')
                return Num(x.v)
            if k in('<','<=','>','>='): return cmp(k,*v)
            if k=='within':                              # the state supplies the direction: "cost <= 10"
                if not isinstance(v[1],Num) or v[1].op=='=': raise Stop('TypeError','no limit given')
                return cmp(v[1].op,*v)
            if k=='is':
                for x,y,z in((a[0],a[1],v[1]),(a[1],a[0],v[0])):
                    if x[0] in('field','fact','param') and (y[0]=='literal' or y[0] in('field','fact','param') and y!=['field','id'] and y[1] not in vals): listed(vals,x[1],z)
                if any(isinstance(x,Name) for x in v) or all(isinstance(x,str) for x in v): return fold(text(v[0]))==fold(text(v[1]))
                x,y,_=same(num(v[0]),num(v[1])); return x==y
            if k in('edge','path','reaches'):
                x,y=[text(z) for z in v]
                for z in(x,y):
                    if z not in nodes: raise Stop('Missing','node '+z)
                if k=='edge': r=links.get(x,{}).get(y)
                elif x not in sources(y): r=None
                else: r=0 if k=='reaches' else costs(y)[x]
                if k=='reaches': return r is not None
                if r is None: raise Stop('NoPath',x+'->'+y)
                return Num(F(r))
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
            if x[1].v==0: raise Stop('DivByZero')            # div
            if x[1].unit: p_,q,_=same(*x); return Num(chk(p_/q))
            return Num(chk(x[0].v/x[1].v),x[0].unit)
        if p[0] in('pick','only'):
            s={}; test=p[3] if p[0]=='pick' else p[1]
            for o in opts:
                t=[True] if test is None else parts([test],o)
                if t==[True]:
                    k=parts(p[2],o) if p[0]=='pick' else []
                    for x in k: x is None or isinstance(x,Score) or num(x)
                    if None not in k: s[o['id']]=k; continue
                exc[o['id']]='test' if t==[False] else 'NoPath'   # the only two reasons to rule an option out
                if t!=[False]: warn.append('no route: '+o['id'])  # may be a mistyped link
            if not s: return 'NoneFeasible',(ab if p[-1] else []),exc,warn
            win=list(s)
            if p[0]=='pick':
                sg=1 if p[1]=='max' else -1; first=s[win[0]]; key={}
                for i,k in s.items():
                    key[i]=[sg*(x.v if isinstance(x,Score) else same(x,y)[0]) for x,y in zip(k,first)]
                b=max(key.values()); win=[i for i,x in key.items() if x==b]
            return ('Ok' if len(win)==1 else 'Tie'),win,exc,warn
        if p[0]=='yes_no': return named('yes' if ev(p[1],None) else 'no')
        x=num(ev(p[1],None))
        if x.unit: raise Stop('TypeError','band needs a plain number')
        b=[num(ev(y,None)) for _,y in p[2]]
        if any(y.unit for y in b): raise Stop('TypeError','band bound with a unit')
        if any(y.v>=z.v for y,z in zip(b,b[1:])): raise Stop('BadProgram','bands out of order')
        n=[l for (l,_),y in zip(p[2],b) if x.v>=y.v]
        if not n: raise Stop('NoBand')
        return named(n[-1])
    except Stop as e: return e.kind,[],{},[]
def decide(raw):
    """one request as UTF-8 bytes -> one result as canonical JSON text"""
    def once(l):
        d=dict(l)
        if len(d)<len(l): raise ValueError('key twice')
        return d
    def no(_): raise ValueError('not JSON')
    def deep(s):
        d=0; q=esc=False
        for ch in s:
            if q: q,esc=(True,False) if esc else (ch!='"',ch=='\\')
            elif ch=='"': q=True
            elif ch in '[{':
                d+=1
                if d>NEST: return True
            elif ch in ']}': d-=1
        return False
    g=None
    if len(raw)>BYTES: g='TooLarge',[],{},[]
    else:
        try:
            s=raw.decode('utf-8'); shape(not deep(s),'nested too deeply')
            q=json.loads(s,object_pairs_hook=once,parse_constant=no,parse_int=lambda x:int(x) if len(x.lstrip('-'))<=18 else float('inf'))
            json.dumps(q,ensure_ascii=False).encode('utf-8')                     # half of a surrogate pair is not text
            shape(isinstance(q,dict) and set(q)=={'language','program','input'},'a request')
            if q['language']!=LANGUAGE: bad('language')
        except ValueError: g='BadInput',[],{},[]
        except Stop as e: g=e.kind,[],{},[]
    g=g or run(q['program'],q['input'])
    return json.dumps(dict(zip(('language','outcome','picked','excluded','warnings'),(LANGUAGE,)+tuple(g))),ensure_ascii=False,separators=(',',':'))
OUT={'TooLarge','Ok','Tie','NoneFeasible','Missing','Duplicate','TypeError','DivByZero','NoPath','NoBand','NegativeCost','Overflow','OverBudget','BadProgram','BadInput'}
def agrees(c,run=run):
    """one case: outcome and picked always; excluded and warnings where the case states them"""
    g=dict(zip(('outcome','picked','excluded','warnings'),run(c['program'],c['input']))); return all(g[k]==v for k,v in c['expect'].items()),g
if __name__=='__main__':
    if sys.argv[1]=='--lines':
        for l in sys.stdin.buffer: sys.stdout.buffer.write(decide(l.rstrip(b'\n')).encode()+b'\n')
        sys.exit()
    C=json.load(open(sys.argv[1]))['cases']; ok=0
    for c in C:
        a,g=agrees(c); ok+=a
        if not a: print('DIFFERS',c['name'],g,'expected',c['expect'])
    print('cases',len(C),'as expected',ok); print('outcomes not covered',sorted(OUT-{c['expect']['outcome'] for c in C}))
