"""Requests at every size limit and one past it, built here because they are too large for cases.json, plus those in spec/requests.json.
usage: limits.py SPEC-FOLDER lang34.py          checks the prototype
       limits.py SPEC-FOLDER --write OUT.jsonl  writes {"request": text or hex, "expect": {...}} lines, for the Rust"""
import json,os,sys
YN=[dict(id='yes'),dict(id='no')]; T=['is',['literal',0],['literal',0]]; TL=dict(outcome='TooLarge',picked=[],excluded={},warnings=[]); OK=dict(outcome='Ok',picked=['yes'],warnings=[])
def req(p,i): return json.dumps(dict(language='3.4',program=p,input=i),separators=(',',':')).encode()
def yn(t=T,**k): return req(['yes_no',t],{**dict(literals=['1'],options=YN),**k})
def pairs(n,p='f'): return [[f'{p}{i}','1'] for i in range(n)]
def requests(spec):
    r=[]
    for x in json.load(open(os.path.join(spec,'requests.json')))['requests']: r.append((x['name'],x['text'].encode() if 'text' in x else bytes.fromhex(x['hex']),x['expect']))
    def both(name,make,n,ok=OK): r.append((name+' at the limit',make(n),ok)); r.append((name+' past the limit',make(n+1),TL))
    both('facts',lambda n:yn(facts=pairs(n)),1000); both('params',lambda n:yn(params=pairs(n)),1000); both('literals',lambda n:yn(literals=['1']*n),1000)
    both('listed names',lambda n:yn(facts=pairs(1000)[:n],values=[[f'f{i}',['1']] for i in range(n)]),1000)
    both('nodes',lambda n:yn(nodes=[f'n{i}' for i in range(n)]),10000)
    both('links',lambda n:yn(nodes=[f'n{i}' for i in range(400)],links=[[f'n{i//400}',f'n{i%400}','1'] for i in range(n)]),100000)
    both('options',lambda n:yn(options=YN+[dict(id=str(i)) for i in range(n-2)]),10000)
    both('fields of one option',lambda n:yn(options=YN+[dict(id='x',fields=pairs(n))]),1000)
    both('fields together',lambda n:yn(options=YN+[dict(id=str(i),fields=pairs(1000)) for i in range(99)]+[dict(id='u',fields=pairs(999)),dict(id='v',fields=pairs(n-99999))]),100000)
    both('listed texts',lambda n:yn(facts=[['a','0'],['b','0']],values=[['a',[str(i) for i in range(50000)]],['b',[str(i) for i in range(n-50000)]]]),100000)
    count=lambda x:1+sum(count(y) for y in x if isinstance(y,list))
    def steps(n):
        """a valid true program of exactly n lists: yes_no(and(is...)), one side wrapped in abs until the count fits"""
        k=(n-2)//3; t=[T]*k; more=n-2-3*k; a=['literal',0]
        for _ in range(more): a=['abs',a]
        p=['yes_no',['and']+t[:-1]+[['is',a,['literal',0]]]]; assert count(p)==n; return req(p,dict(literals=['1'],options=YN))
    both('steps in a program',steps,10000)
    b=yn(literals=['1']); pad=4*2**20-len(b); r+=[('bytes at the limit',b+b' '*pad,OK),('bytes past the limit',b+b' '*(pad+1),TL)]
    one=dict(outcome='BadInput'); r.append(('one option past the limit, but not a list',yn(options={'a':1}),one))
    return [(b,w) for _,b,w in r] if not NAMES else r
NAMES=False
if __name__=='__main__':
    NAMES=True; R=requests(sys.argv[1])
    if sys.argv[2]=='--write':
        with open(sys.argv[3],'w') as f:
            for n,b,w in R: f.write(json.dumps(dict(name=n,hex=b.hex(),expect=w))+'\n')
        sys.exit()
    G={'__name__':'m'}; exec(open(sys.argv[2]).read(),G); bad=0
    for n,b,w in R:
        t=G['decide'](b); g={**json.loads(t),'raw':t}; ok=all(g[k]==v for k,v in w.items()); bad+=not ok
        if not ok: print('DIFFERS',n,{k:str(v)[:80] for k,v in g.items()},w)
    print('requests',len(R),'as expected',len(R)-bad); sys.exit(bool(bad))
