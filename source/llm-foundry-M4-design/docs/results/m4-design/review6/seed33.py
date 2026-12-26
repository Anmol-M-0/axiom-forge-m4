"""Runs the version 3.3 language on the seed decisions and answers the open questions about them.
usage: seed33.py DECISIONS.tsv --expect train|val|none [--write OUT.jsonl]      e.g. data/decisions/train.tsv --expect train
Exit code 0 only if acceptance check 2 passes, 1 if it fails, 2 if there were no totals to compare with (--expect none).
Reads the file only. --write saves every row as program, input and expected answer, for the Rust.
Answers are checked twice: against the seed's label, and against ceiling.py, which shares no code with the language.
Columns as in ceiling.py: id, family, group, label, state, question, options..."""
import sys,re,json,collections,os
H=os.path.dirname(os.path.abspath(__file__)); L={'__name__':'m'}; exec(open(H+'/lang33.py').read(),L)
s=open(H+'/../ceiling.py').read(); X={}; exec(s[:s.index("c=collections.defaultdict(collections.Counter)")],X)
un=lambda s:s.replace('\\n','\n')
NUM=r'-?\d+(?:\.\d+)?'; LONE=re.compile(rf'{NUM}(?:/{NUM})?(?: ?(?:ms|%|units))?'); ID=r'[A-Za-z]+\d+'
FAM={'numeric_choice','ranking','constrained_choice','ordinal_score','binary_gate','tree_branch','graph_navigation'}
note=collections.defaultdict(collections.Counter)            # answers to the open questions
def record(t):
    if LONE.fullmatch(t.strip()): return None,[['value',t.strip()]]
    ids=re.findall(rf'\b{ID}\b',t); body=t.split(': ',1)[1] if re.match(r'^[^:;=]+: ',t) else t; f=[]
    for p in re.split(r'; |\. |\.$',body):
        m=re.match(r'^(.+?)\s*=\s*(.+)$',p) or re.match(rf'^([A-Za-z_ ]+?) ({NUM}(?:/{NUM})?(?: ?[\w%]+)?)$',p)
        if m: f.append([m[1].strip(),m[2].strip()])
    return (ids[-1] if ids else None),f
def read_state(st):
    """-> facts, links, nodes with a line of their own"""
    links=[]; own=[]; head=[]
    for n,line in enumerate(st.split('\n')):
        m=re.match(rf'^({ID}) -> (.+)$',line)
        if m: own.append(m[1]); links+=[[m[1],k.strip(),'1'] for k in m[2].split(',') if k.strip()!='LEAF']; continue
        m=re.match(rf'^({ID}):(.*)$',line) if n else None
        if m:
            e=re.findall(rf'(\w+)\(\w+=({NUM})\)',m[2]); own.append(m[1]); links+=[[m[1],a,b] for a,b in e]
            if not e: note['line of a node without links reads'][m[2].strip()]+=1
            continue
        head.append(line)
    t=' '.join(head); V=r"((?:[^;.:,=<>]|\.\d)+)(?=[;.,]|$)"; facts=[]
    for k,op,v in re.findall(r'([A-Za-z_][\w ]*?)\s*(<=|>=|=)\s*'+V,t): facts.append([k.strip(),('' if op=='=' else op+' ')+v.strip().strip("'")])
    have={k for k,_ in facts}
    for k,v in re.findall(r'([A-Za-z_][\w ]*?): '+V,t):
        if k.strip() not in have: facts.append([k.strip(),v.strip().strip("'")])
    return facts,links,own
def build(fam,st,q,O):
    """question template -> program; what a caller would write"""
    facts,links,own=read_state(st); opts=[]; lits=[]; fd=dict(facts)
    for i,t in enumerate(O):
        name,f=record(t); a='abstain' in t.lower() and not f
        if a: note['abstain wording'][t]+=1
        elif 'abstain' in t.lower(): note['other option that mentions abstain'][t[:60]]+=1
        o=dict(id=t if fam in('ordinal_score','binary_gate') or a else (name or f'?{i}') if fam in('tree_branch','graph_navigation') else f'option {i+1}')
        if f and fam not in('ordinal_score','binary_gate'): o['fields']=f
        if a: o['abstain']=True
        opts.append(o)
    inp=dict(origin='caller',facts=facts,literals=lits,options=opts)
    if links or own:
        inp['links']=links; loose={b for _,b,_ in links}-set(own)
        if loose: note['graph with link targets that have no line of their own, so typos cannot be seen'][fam]+=1
        else: inp['nodes']=own
        if set(own)-{x for l in links for x in l[:2]}: note['graph with nodes that have no links'][fam]+=1
    def lit(x): lits.append(x); return ['literal',len(lits)-1]
    fi=lambda k:['field',k]; fa=lambda k:['fact',k]
    def plain(e,text,who):                                   # the rule wants a bare number: name the unit if the data has one
        v=L['value'](text) if text is not None else None; u=getattr(v,'unit',None)
        if not u: return e
        note['needs amount'][f'{fam}: {who} in {u}']+=1; return ['amount',e,u]
    n=re.findall(rf'(?<![a-z\d.]){NUM}',q)
    if fam=='numeric_choice':
        v=fi('value')
        if 'largest value.' in q: p=['pick','max',[v],None,None]
        elif 'numerically smallest' in q: p=['pick','min',[v],None,None]
        elif 'distance' in q: p=['pick','min',[['abs',['sub',v,lit(n[0])]],v],None,None]
        elif 'threshold' in q: p=['pick','min',[v],['>=',v,lit(n[0])],None]
        else: p=['pick','max',[v],['<=',v,lit(n[0])],'abstain']
    elif fam in('ranking','constrained_choice'):
        e=None
        for t in re.search(r'utility = (.*?)\.(?: |$)',q)[1].split(' - '):
            m=re.search(r'\((\w+)/(\d+)\)',t); k=m[1] if m else re.search(r'[a-z]+',t)[0]
            x=plain(fi(k),next((v for o in opts for a,v in o.get('fields',[]) if a==k),None),k)
            if m: x=['div',x,lit(m[2])]
            for c in re.findall(NUM,re.sub(r'\(.*','',t)): x=['mul',lit(c),x]
            e=x if e is None else ['sub',e,x]
        w=['and']+[['<=',fi(k),fa(k)] for k in('cost','risk','latency')] if fam[0]=='c' else None
        p=['pick','max',[e],w,'abstain' if w else None]
    elif fam=='ordinal_score':
        note['ordinal question states the weights']['yes' if '0.55' in q and '1.1' in q else 'no']+=1
        a=lambda k:plain(fa(k),fd.get(k),k); c=lambda x:['const',x]
        e=['add',['add',['mul',c('0.55'),a('severity')],['mul',c('3'),a('repeat_occurrences')]],['mul',c('0.25'),a('affected_scope')]]
        p=['bucket',['clamp',['div',e,c('1.1')],c('0'),c('100')],[[l,c(b)] for l,b in zip('very_low low moderate high critical'.split(),('0','20','40','60','80'))]]
    elif fam=='binary_gate':
        a=lambda k:plain(fa(k),fd.get(k),k)
        if 'latency' in q: p=['yes_no',['and',['>',a('p95_latency_ms'),lit(n[0])],['is',fa('impact'),lit(re.search(r"'(.*?)'",q)[1])]]]
        elif ' OR ' in q: p=['yes_no',['or',['>=',a('error_rate'),lit(n[0])],['is',fa('impact'),['literal',1]]]]; lits.append('many users')
        else: p=['yes_no',['and',['>=',a('retries'),lit(n[0])],['>=',a('error_rate'),lit(n[1])]]]
    elif fam=='tree_branch': p=['only',['reaches',fi('id'),fa('Goal node')],None]
    else: p=['pick','min',[['add',['edge',fa('current'),fi('id')],['path',fi('id'),fa('destination')]]],None,None]
    for k,v in facts+[f for o in opts for f in o.get('fields',[])]:
        if re.match(r'^0\d',v): note['value with a leading zero'][f'{k} {v}']+=1
    want=[{k for k,_ in o.get('fields',[])} for o in opts if not o.get('abstain') and o.get('fields')]
    if want and any(w!=want[0] for w in want): note['options do not all have the same fields'][fam]+=1
    return p,inp
OTHER={'domain_routing','mcq_grounded','abstention'}         # families that need meaning, not this language
# (rows, ties that contain the label) per family, from ceiling.txt and review/dsl-val.txt, and the rows whose label is known to be wrong
WANT={'train':(dict(numeric_choice=(11340,0),constrained_choice=(9072,1),binary_gate=(7560,0),ordinal_score=(4421,0),ranking=(7560,12),tree_branch=(7417,0),graph_navigation=(4536,134)),
               {'dm1-042932','dm1-043546','dm1-044382','dm1-044727'}),
      'val':({f:(100,int(f=='graph_navigation')) for f in FAM},set())}
def verdict(T,wrong,skipped,expect):
    """every reason to fail; T: family -> counts, wrong: ids whose label differs while both methods agree"""
    rows,known=WANT.get(expect,({},set())); why=[]
    for f,n in skipped.items():
        if f not in OTHER: why.append(f'{n} rows not read: {f}')
    for f,c in T.items():
        ok=c['right']+c['tie with the label']+c['label differs, second method agrees with the language']
        if ok!=c['rows']: why.append(f"{f}: {c['rows']-ok} rows with another outcome")
        if c['differs from the second method']: why.append(f"{f}: {c['differs from the second method']} rows differ from the second method")
    if set(wrong)!=known: why.append(f'labels that differ: {len(set(wrong)-known)} not known before, {len(known-set(wrong))} known ones not seen')
    for f in sorted(set(rows)|set(T)):
        got=(T[f]['rows'],T[f]['tie with the label']) if f in T else (0,0)
        if rows and got!=rows.get(f,(0,0)): why.append(f'{f}: (rows, ties) {got}, expected {rows.get(f,(0,0))}')
    if not T: why.append('no rows')
    return why
def main(path,expect,out=None):
    T=collections.defaultdict(collections.Counter); ex={}; wrong=[]; skipped=collections.Counter()
    for l in open(path,encoding='utf-8'):
        f=l.rstrip('\n').split('\t')
        if len(f)<7 or not f[3].isdigit(): skipped['wrong shape']+=1; continue
        if f[1] not in FAM: skipped[f[1]]+=1; continue
        fam,y,st,q,O=f[1],int(f[3]),un(f[4]),un(f[5]),[un(x) for x in f[6:]]
        try: truth=X['run'](fam,st,q,O)
        except Exception as e: truth=None
        try: p,inp=build(fam,st,q,O); k,w,_,_=L['run'](p,inp); ids=[o['id'] for o in inp['options']]; got=[ids.index(x) for x in w]
        except Exception as e: p=inp=None; k,got='not converted: '+repr(e)[:60],[]
        fine=k in('Ok','NoneFeasible') and got==[y]
        c='right' if fine else 'tie with the label' if k=='Tie' and y in got else 'label differs, second method agrees with the language' if truth is not None and got==truth else 'WRONG' if k in('Ok','Tie','NoneFeasible') else k
        T[fam][c]+=1; T[fam]['rows']+=1
        if truth is None or sorted(got)!=sorted(truth): T[fam]['differs from the second method']+=1; ex.setdefault((fam,'second method'),(f[0],k,got,truth))
        if c not in('right','tie with the label'):
            ex.setdefault((fam,c),(f[0],k,got,y))
        if c.startswith('label differs'): wrong.append(f[0])
        if out and p: out.write(json.dumps(dict(name=f[0],program=p,input=inp,expect=dict(outcome=k,picked=w)))+'\n')
    for k,v in T.items(): print(k,dict(v))
    print('rows not covered by the language',dict(skipped))
    for k,v in ex.items(): print('first example',*k,v)
    print('--- open questions')
    for k in('needs amount','ordinal question states the weights','abstain wording','other option that mentions abstain','options do not all have the same fields','value with a leading zero','graph with nodes that have no links','graph with link targets that have no line of their own, so typos cannot be seen','line of a node without links reads'):
        print(k+':',dict(note[k].most_common(12)) or 'none')
    why=verdict(T,wrong,skipped,expect)
    for w in why: print('FAULT',w)
    print('ACCEPTANCE CHECK 2','FAILS' if why else 'PASSES' if expect in WANT else 'NOT DECIDED: no faults, but no totals to compare with')
    return 1 if why else 0 if expect in WANT else 2
if __name__=='__main__':
    a=sys.argv; e=a[a.index('--expect')+1] if '--expect' in a else None
    if len(a)<2 or e not in('train','val','none'): sys.exit(__doc__)
    if '--write' in a:
        with open(a[a.index('--write')+1],'w') as out: sys.exit(main(a[1],e,out))
    sys.exit(main(a[1],e))
