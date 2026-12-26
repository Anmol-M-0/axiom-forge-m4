"""Sixth review: one end of one link is mistyped as ANOTHER LISTED node. How often does the winner change, and does the result say so?
usage: typo.py LANG.py [HOW MANY]      lang32.py or lang33.py; made-up route questions with 6 to 12 nodes"""
import sys,random,copy,collections
L={'__name__':'m'}; exec(open(sys.argv[1]).read(),L); run=L['run']; r=random.Random(1); n=int(sys.argv[2]) if len(sys.argv)>2 else 20000
g=['pick','min',[['add',['edge',['fact','c'],['field','id']],['path',['field','id'],['fact','d']]]],None,None]
c=collections.Counter()
while sum(c.values())<n:
    k=r.randint(6,12); N=[f'n{i}' for i in range(k)]
    E=[[N[i],N[j],str(r.randint(1,9))] for i in range(k) for j in range(i+1,min(k,i+4)) if r.random()<.8 or j==i+1]; O=[e[1] for e in E if e[0]=='n0']
    if len(O)<2: continue
    I=dict(facts=[['c','n0'],['d',N[-1]]],nodes=N,links=E,options=[dict(id=o) for o in O]); a=run(g,I)
    if a[0]!='Ok': continue
    J=copy.deepcopy(I); e=r.choice(J['links']); k=r.randrange(2); e[k]=r.choice([x for x in N if x!=e[k]]); b=run(g,J)
    c['same winner' if b[:2]==a[:2] else 'stopped: '+b[0] if b[0]!='Ok' else 'another winner, with a warning' if b[3] else 'another winner, NO warning']+=1
for k,v in c.most_common(): print(f'{k:32}{v:7}{100*v/n:7.1f}%')
