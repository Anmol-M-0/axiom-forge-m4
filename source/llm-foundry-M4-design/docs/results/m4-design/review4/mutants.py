"""Fourth review: does the case list notice a broken executor? Breaks the prototype in one place at a time and reruns the cases.
usage: mutants.py PROTOTYPE.py CASES.json      a mutant that survives is a rule no case tests"""
import sys,json
src=open(sys.argv[1]).read(); C=json.load(open(sys.argv[2]))['cases']
M=[("not does nothing","return not v[0]","return v[0]"),
("neg does nothing","Num(-x[0].v","Num(x[0].v"),("abs does nothing","Num(abs(x[0].v)","Num((x[0].v)"),
("clamp ignores the low limit","min(max(a1,lo),hi)","min(a1,hi)"),("clamp ignores the high limit","min(max(a1,lo),hi)","max(a1,lo)"),("clamp accepts swapped limits","if lo>hi:","if False:"),
("add subtracts","p_+q if k=='add'","p_-q if k=='add'"),("sub adds","else p_-q)","else p_+q)"),
("unit times unit allowed","if x[0].unit and x[1].unit: raise","if False: raise"),("mul drops the unit","x[0].unit or x[1].unit","None"),
("equal-unit division keeps a unit","Num(chk(p_/q))","Num(chk(p_/q),'ms')"),("plain division drops the unit","Num(chk(x[0].v/x[1].v),x[0].unit)","Num(chk(x[0].v/x[1].v))"),
("< acts as <=","a<b if k=='<'","a<=b if k=='<'"),("<= acts as <","a<=b if k=='<='","a<b if k=='<='"),("> acts as >=","a>b if k=='>'","a>=b if k=='>'"),(">= acts as >","else a>=b","else a>b"),
("and acts as or","return all(v)","return any(v)"),("or acts as and","return any(v)","return all(v)"),
("and/or stop early","            v=[ev(x,o) for x in a] ","            if k in('and','or'): return (all if k=='and' else any)(ev(x,o) for x in a)\n            v=[ev(x,o) for x in a] "),
("limit direction ignored","if y.op!=k: raise","if False: raise"),("within accepts a plain number","if not isinstance(v[1],Num) or v[1].op=='=': raise","if False: raise"),
("limit usable as a value","if x.op!='=': raise","if False: raise"),
("unit mismatch allowed","if u!=w: raise","if False: raise"),("amount ignores the unit","if x.unit!=u: raise","if False: raise"),
("an hour is a minute","F(3600000)","F(60000)"),("a minute is a second","F(60000)","F(1000)"),
("unknown node is no path","if x not in nodes: raise Stop('Missing','node '+x)","if x not in nodes: raise Stop('NoPath',x)"),
("state's node list ignored","nodes=set(case.get('nodes',[]))","nodes=set()"),
("duplicate link accepted","raise Stop('Duplicate',a+'->'+b)","pass"),("links go both ways","links[a][b]=c; nodes","links[a][b]=c; links.setdefault(b,{})[a]=c; nodes"),
("negative link accepted","if c<0: raise","if False: raise"),("link unit ignored","if c.unit: raise","if False: raise"),
("first route, not cheapest","heapq.heappush(h,(chk(c+w),y))","h.append((chk(c+w),y)) or h.sort(key=lambda z:0)"),
("ids compared as numbers","if any(isinstance(x,Name) for x in v) or all","if all"),
("numbers in names rejected","x.raw if isinstance(x,Num)","None if isinstance(x,Num)"),
("const allowed from a reader","if origin=='reader': raise","if False: raise"),("missing origin means caller","case.get('origin','reader')","case.get('origin','caller')"),("any origin accepted","if origin not in('caller','reader'): raise","if False: raise"),
("band order unchecked","if any(y.v>=z.v","if any(False and y.v>=z.v"),("score unit ignored","if x.unit: raise Stop('TypeError','band","if False: raise Stop('TypeError','band"),("bound unit ignored","if any(y.unit for y in b): raise","if False: raise"),
("bound itself is in the lower band","if x.v>=y.v]","if x.v>y.v]"),("label twice accepted","if len({fold(b[0]) for b in p[2]})<len(p[2]): raise","if False: raise"),
("abstain option can be named","for o in opts if fold(o['id'])==fold(l)","for o in case['options'] if fold(o['id'])==fold(l)"),("abstain option is scored","if not o.get('abstain')]\n        if any","]\n        if any"),
("no options is none feasible","if not opts: raise","if False: raise"),
("judge range unchecked","0<=o['j']<=10**6","True"),("missing judge is 0","if o['j'] is None: raise Stop('Missing','judge')","o['j']=o['j'] or 0"),("score against a unit","y.unit is None and y.op=='='","y.op=='='"),
("score mixes with a number in arithmetic","if not isinstance(x,Num): raise Stop('TypeError','needs a number')","if isinstance(x,Score): return Num(x.v)\n            if not isinstance(x,Num): raise Stop('TypeError','needs a number')"),
("missing literal is 0","raise Stop('Missing','literal')","return Num(F(0))"),
("missing field rules the option out","if e.kind!='NoPath': raise ","if e.kind not in('NoPath','Missing'): raise "),("type error rules the option out","if e.kind!='NoPath': raise ","if e.kind not in('NoPath','TypeError'): raise "),
("names differing in case accepted","if fold(k) in seen:","if k in d:"),("field called id accepted","fields(o.get('fields',[]),['id'])","fields(o.get('fields',[]))"),
("text compare is exact","fold=lambda t:' '.join(t.lower().split())","fold=lambda t:t"),
("min acts as max","sg=1 if p[1]=='max' else -1","sg=1"),("tie broken by order","return ('Ok' if len(win)==1 else 'Tie'),win,exc","return 'Ok',win[:1],exc"),
("later values ignored","for x,y in zip(k,first):","for x,y in list(zip(k,first))[:1]:"),
("one size too large accepted","LIM=2**127-1","LIM=2**127"),("largest number refused","LIM=2**127-1","LIM=2**127-2"),
("leading zeros read","|0|[1-9][0-9]*)","|[0-9]+)"),("scale of 0 read","if m[4] and n(m[5])==0: return t","if False: return t"),
("depth limit one lower","DEPTH=64","DEPTH=63"),("depth limit one higher","DEPTH=64","DEPTH=65"),
("no step limit","if left[0]<0: raise","if False: raise"),
("comparison overflows","return a<b if k=='<' else","chk(F(a.numerator*b.denominator)) if not isinstance(x,Score) else 0\n            return a<b if k=='<' else")]
live=0
for n,a,b in M:
    if src.count(a)!=1: print('NOT APPLICABLE',n,src.count(a)); live+=1; continue
    g={'__name__':'mutant'}; exec(src.replace(a,b),g); bad=0
    for c in C:
        try:
            k,w,x=g['run'](c['program'],c); r=dict(outcome=k,picked=w)
            if 'excluded' in c['expect']: r['excluded']=x
            bad+=r!=c['expect']
        except Exception: bad+=1
    if not bad: live+=1; print('SURVIVES',n)
print('mutants',len(M),'| caught',len(M)-live,'| not caught or not applicable',live)
