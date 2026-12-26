"""Fifth review, kept up to date since: breaks the prototype everywhere a small slip is possible, one at a time, and asks who notices.
usage: mutate.py lang34.py CASES.json                      by the cases
       mutate.py lang34.py CASES.json random N [lang31.py]  also by N random programs from random34.py (and from the 3.1 generator)
Kinds of break: comparison or arithmetic sign swapped, part of a condition dropped, and/or swapped, not removed, condition never true,
whole number one higher, True/False swapped, min/max swapped. 'breaks.py' adds slips of meaning written by hand."""
import ast,sys,json,copy,signal,os,random
from multiprocessing import Pool
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from random34 import make
import limits
S={ast.Lt:ast.LtE,ast.LtE:ast.Lt,ast.Gt:ast.GtE,ast.GtE:ast.Gt,ast.Eq:ast.NotEq,ast.NotEq:ast.Eq,ast.In:ast.NotIn,ast.NotIn:ast.In,ast.Is:ast.IsNot,ast.IsNot:ast.Is}
A={ast.Add:ast.Sub,ast.Sub:ast.Add,ast.Mult:ast.Div,ast.Div:ast.Mult}
def sites(t):
    for n in ast.walk(t):
        if isinstance(n,ast.Compare):
            for k in range(len(n.ops)): yield n,('sign',k)
        elif isinstance(n,ast.BoolOp):
            yield n,('and/or',)
            for k in range(len(n.values)): yield n,('part dropped',k)
        elif isinstance(n,(ast.If,ast.IfExp)): yield n,('never',)
        elif isinstance(n,ast.Constant) and type(n.value) is int: yield n,('one higher',)
        elif isinstance(n,ast.Constant) and type(n.value) is bool: yield n,('flipped',)
        elif isinstance(n,ast.UnaryOp) and isinstance(n.op,ast.Not): yield n,('not removed',)
        elif isinstance(n,ast.BinOp) and type(n.op) in A: yield n,('arithmetic',)
        elif isinstance(n,ast.Name) and n.id in('min','max'): yield n,('min/max',)
def apply(n,m):
    k=m[0]
    if k=='sign': n.ops[m[1]]=S[type(n.ops[m[1]])]()
    elif k=='and/or': n.op=ast.Or() if isinstance(n.op,ast.And) else ast.And()
    elif k=='part dropped': n.values.pop(m[1]); n.values=n.values if len(n.values)>1 else n.values*2
    elif k=='never': n.test=ast.Constant(False)
    elif k=='one higher': n.value+=1
    elif k=='flipped': n.value=not n.value
    elif k=='not removed': n.op=ast.UAdd(); n.operand=ast.Call(ast.Name('bool',ast.Load()),[n.operand],[])
    elif k=='arithmetic': n.op=A[type(n.op)]()
    elif k=='min/max': n.id='max' if n.id=='min' else 'min'
def tree(path):
    t=ast.parse(open(path).read()); t.body=[n for n in t.body if not(isinstance(n,ast.If) and '__main__' in ast.dump(n.test)) and not(isinstance(n,ast.FunctionDef) and n.name in('agrees',))]; return t
class Slow(BaseException): pass
def alarm(*_): raise Slow
def old31(path,n):
    """the programs that lang31.py made for itself"""
    s=open(path).read(); a=s.index('    r=random.Random(7)'); b=s.index('        k,w,_=run(p,c)'); g={'__name__':'m'}; exec(s[:s.index("if __name__")],g)
    out=[]; g['out']=out; exec('if 1:\n'+s[a:b].replace('range(200000)',f'range({n})')+'        out.append((p,c))\n',g); return out
def outcome(run,p,c):
    try: return run(p,c)
    except Slow: raise
    except Exception as e: return 'crash'
def job(a):
    i,src=a; signal.signal(signal.SIGALRM,alarm); seen=[False]*(1+len(W['rand']))
    try: signal.alarm(8); g={'__name__':'m'}; exec(src,g)
    except (Slow,Exception): return i,[True]*len(seen)
    for c in W['cases']:
        try: r=outcome(g['run'],c['program'],c['input'])
        except Slow: r='slow'
        if r in('crash','slow') or any(dict(outcome=r[0],picked=r[1],excluded=r[2],warnings=r[3])[k]!=v for k,v in c['expect'].items()): seen[0]=True; break
    if not seen[0]:
        try:
            signal.alarm(30)
            for b,want in W['requests']:
                try: t=g['decide'](b); x={**json.loads(t),'raw':t}
                except Slow: raise
                except Exception: x={}
                if any(x.get(k)!=v for k,v in want.items()): seen[0]=True; break
        except Slow: seen[0]=True
    for j,(progs,want) in enumerate(W['rand'],1):
        signal.alarm(8)
        try:
            for (p,c),w in zip(progs,want):
                if outcome(g['run'],p,c)!=w: seen[j]=True; break
        except Slow: seen[j]=True
    signal.alarm(0); return i,seen
if __name__=='__main__':
    T=tree(sys.argv[1]); base={'__name__':'m'}; exec(compile(copy.deepcopy(T),'m','exec'),base)
    from breaks import HAND
    W=dict(cases=json.load(open(sys.argv[2]))['cases'],requests=limits.requests(os.path.dirname(sys.argv[2])),rand=[])
    if len(sys.argv)>4:
        n=int(sys.argv[4]); sets=[[make(10**6+s) for s in range(n)]]+([old31(sys.argv[5],n)] if len(sys.argv)>5 else [])
        W['rand']=[(q,[outcome(base['run'],p,c) for p,c in q]) for q in sets]
    J=[]; info=[]; src=open(sys.argv[1]).read()
    for name,a,b in HAND:
        assert src.count(a)==1,(name,src.count(a)); J.append((len(J),src.replace(a,b).split("if __name__=='__main__'")[0])); info.append(('hand',name))
    h=len(J)
    for i in range(len(list(sites(T)))):
        t=copy.deepcopy(T); n,m=list(sites(t))[i]; b=ast.unparse(n)[:80]; ln=n.lineno; apply(n,m); ast.fix_missing_locations(t)
        J.append((len(J),ast.unparse(t))); info.append(('auto',f'line {ln}: {" ".join(map(str,m))}: {b!r}'.replace('\\n',' ')))
    if job((0,ast.unparse(T)))[1][0]: sys.exit('the unbroken prototype does not pass, so nothing can be concluded')
    with Pool(4) as pool: res=[s for _,s in sorted(pool.imap_unordered(job,J,chunksize=4))]
    for w,lo,hi in(('by hand',0,h),('automatic',h,len(J))):
        print(w,hi-lo,'| noticed by the cases',sum(s[0] for s in res[lo:hi]),''.join(f' | by {t} {sum(s[j] for s in res[lo:hi])}' for j,t in enumerate(['random34.py','the 3.1 generator'][:len(W['rand'])],1)))
    for (w,t),s in zip(info,res):
        if not s[0]: print('NOT NOTICED BY CASES',w,t,('(random notices)' if len(s)>1 and s[1] else ''))
