"""Fourth review: faults in the version 3 prototype, and 17 deliberate breaks tried against its 52 cases.
usage: gaps.py PATH/review3/lang3.py PATH/history/cases-v3.json"""
import sys,json,importlib.util,collections
sp=importlib.util.spec_from_file_location('lang3',sys.argv[1]);L=importlib.util.module_from_spec(sp);sp.loader.exec_module(L)
def t(n,p,**c):
    try: r=L.run(p,c)
    except BaseException as e: r='CRASH '+type(e).__name__+' '+str(e)[:80]
    print(n,'=>',r)
O=lambda *a:[dict(id=i,fields=f) for i,f in a]; YN=O(('yes',[]),('no',[]))
G=["pick","min",[["add",["edge",["fact","current"],["field","id"]],["path",["field","id"],["fact","destination"]]]],None,None]
LK=[["s","a",1],["a","t",9],["s","b",1],["b","t",2]]; F=[["current","s"],["destination","t"]]
t('graph ok (b=3,a=10)',G,options=O(('a',[]),('b',[])),facts=F,links=LK)
t('graph, option b misspelled "bb"',G,options=O(('a',[]),('bb',[])),facts=F,links=LK)
t('graph, current misspelled',G,options=O(('a',[]),('b',[])),facts=[["current","zz"],["destination","t"]],links=LK)
R=["only",["reaches",["field","id"],["fact","goal"]],None]
t('tree numeric node names',R,options=O(('1',[]),('2',[])),facts=[["goal","9"]],links=[["1","9",1],["2","3",1]])
t('tree node names like 7c',R,options=O(('7a',[]),('7b',[])),facts=[["goal","7c"]],links=[["7a","7c",1],["7b","7d",1]])
t('tree option with no links',R,options=O(('a',[]),('b',[])),facts=[["goal","g"]],links=[["a","g",1]])
t('reader bands invented',["bucket",["fact","s"],[["low",0],["high",37]]],origin='reader',facts=[["s","40"]],options=O(('low',[]),('high',[])))
t('origin omitted, const',["yes_no",[">",["const","2"],["const","1"]]],options=YN)
t('band label not text',["bucket",["const","5"],[[1,0]]],options=O(('low',[])))
t('link cost text',R,options=O(('a',[])),facts=[["goal","g"]],links=[["a","g","5 ms"]])
t('data field called id ignored',["pick","max",[["field","v"]],["is",["field","id"],["const","1"]],None],options=O(('a',[["id","1"],["v","2"]])))
t('date 12/24 vs 1/24',["yes_no",[">",["fact","a"],["fact","b"]]],facts=[["a","12/24"],["b","1/24"]],options=YN)
t('scale 7/0',["yes_no",[">",["fact","a"],["fact","b"]]],facts=[["a","7/0"],["b","1/0"]],options=YN)
t('007 is 7',["yes_no",["is",["fact","a"],["fact","b"]]],facts=[["a","007"],["b","7"]],options=YN)
t('strict: cost < "<= 10"',["pick","max",[["field","cost"]],["<",["field","cost"],["fact","cost"]],None],options=O(('a',[["cost","5"]])),facts=[["cost","<= 10"]])
t('flipped: fact >= cost with "<= 10"',["pick","max",[["field","cost"]],[">=",["fact","cost"],["field","cost"]],None],options=O(('a',[["cost","5"]])),facts=[["cost","<= 10"]])
t('10% * 200',["yes_no",["is",["mul",["fact","p"],["fact","n"]],["fact","r"]]],facts=[["p","10%"],["n","200"],["r","2000%"]],options=YN)
t('ms vs MS',["yes_no",[">",["fact","a"],["fact","b"]]],facts=[["a","900 MS"],["b","2 s"]],options=YN)
t('-$5',["yes_no",[">",["fact","a"],["fact","b"]]],facts=[["a","-$5"],["b","$2"]],options=YN)
t('.5',["yes_no",[">",["fact","a"],["fact","b"]]],facts=[["a",".5"],["b","2"]],options=YN)
t('duplicate by case',["pick","max",[["field","quality"]],None,None],options=O(('a',[["quality","5"],["Quality","99"]]),('b',[["quality","6"]])))
t('no options',["pick","max",[["field","q"]],None,None],options=[])
t('judge range',["pick","max",[["judge"]],None,None],options=[dict(id='a',judge=5e9),dict(id='b',judge=1)])
t('number < judge',["pick","max",[["judge"]],["<",["const","1"],["judge"]],None],options=[dict(id='a',judge=5)])
t('bucket picks abstain option',["bucket",["const","5"],[["abstain",0]]],options=[dict(id='Abstain',abstain=True)])
e=["const","1"]
for _ in range(3000): e=["neg",e]
t('deep',["yes_no",[">",e,["const","0"]]],options=YN)
t('dead where hides Missing in value',["pick","max",[["field","q"]],["<=",["field","c"],["const","5"]],None],options=O(('a',[["q","1"],["c","1"]]),('b',[["qq","1"],["c","9"]])))
C=json.load(open(sys.argv[2]))['cases'];cnt=collections.Counter()
def w(e):
    if isinstance(e,list):
        if e and isinstance(e[0],str): cnt[e[0]]+=1
        for x in e: w(x)
for c in C:
    if c['expect']['outcome']!='BadProgram': w(c['program'])
print('steps never used in a non-BadProgram case',sorted((set(L.ARITY)|{'and','or'})-set(cnt)))
print({k:cnt[k] for k in L.ARITY})
# mutation test: flip one behaviour, see if cases notice
src=open(sys.argv[1]).read()
M=[("reach stop at missing node","if x not in nodes: raise Stop('Missing','node '+str(x))","if x not in nodes: return None"),
("not -> identity","if k=='not': return not v[0]","if k=='not': return v[0]"),
("neg -> identity","_replace(v=-x[0].v)","_replace(v=x[0].v)"),
("clamp ignores bounds","Num(min(max(a1,lo),hi),u)","Num(a1,u)"),
("unit*unit allowed","if x[0].unit and x[1].unit: raise","if False: raise"),
("equal-unit division keeps unit","return Num(chk(p_/q))","return Num(chk(p_/q),'x')"),
("strict < treated as <=","a<b if k=='<'","a<=b if k=='<'"),
("strict > treated as >=","a>b if k=='>'","a>=b if k=='>'"),
("duplicate link accepted","raise Stop('Duplicate',a+'->'+b)","pass"),
("within accepts plain number","if not isinstance(v[1],Num) or v[1].op=='=': raise","if False: raise"),
("score vs unit number","y.unit is None and y.op=='='","True"),
("missing judge = 0","if o['j'] is None: raise Stop('Missing','judge')","o['j']=o['j'] or 0"),
("missing literal","raise Stop('Missing','literal')","return Num(F(0))"),
("band value with unit ok","if x.unit: raise Stop('TypeError','band","if False: raise Stop('TypeError','band"),
("h=60s","'h':('ms',F(3600000))","'h':('ms',F(60000))"),
("abstain option scored","if not o.get('abstain')]\n","]\n"),
("error in one option skips it","if e.kind!='NoPath': raise ","if e.kind not in('NoPath','TypeError'): raise "),]
for n,a,b in M:
    if src.count(a)!=1: print('??',n,src.count(a)); continue
    g={'__name__':'m'}; exec(src.replace(a,b),g); bad=0
    for c in C:
        try:
            k,ww,x=g['run'](c['program'],c); r=dict(outcome=k,picked=ww)
            if 'excluded' in c['expect']: r['excluded']=x
            bad+=r!=c['expect']
        except Exception: bad+=1
    print('mutant',n,'->','caught by %d'%bad if bad else 'SURVIVES')
