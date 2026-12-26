"""Makes rows in the shape that ceiling.py and dsl.py read, to test seed33.py. THESE ARE NOT THE SEED: the wording and layout are
reconstructed from those scripts, and the labels come from ceiling.py.
usage: made_up_rows.py OUT.tsv [plain | faults]"""
import random,sys,os
H=os.path.dirname(os.path.abspath(__file__)); s=open(H+'/../ceiling.py').read(); X={}; exec(s[:s.index("c=collections.defaultdict(collections.Counter)")],X)
r=random.Random(5); out=[]; N=300
def row(fam,st,q,O,label=None):
    t=X['run'](fam,st,q,O); y=r.choice(t) if label is None else label; assert t
    out.append('\t'.join([f'made-up-{len(out):05d}',fam,'g',str(y)]+[x.replace('\n','\\n') for x in[st,q,*O]]))
def rec(n): return f'Vendor {n}: quality {r.randint(30,99)}; cost {r.randint(1,30)}; risk {r.randint(1,9)}/10; latency {r.randint(5,90)*10} ms'
U='utility = quality - 3*cost - 2*risk - 0.5*(latency/10). '
for _ in range(N):
    v=[str(x) for x in r.sample(range(1,1000),r.randint(3,7))]; k=r.randint(1,1000)
    for q in('Choose the option with the largest value.','Choose the numerically smallest option.',f'Choose the option with the smallest absolute distance to {k}.'): row('numeric_choice','Candidates below.',q,v)
    row('numeric_choice','Candidates below.',f'Choose the largest value not above the cap {k}, or abstain.',v+['Abstain'])
    m=sorted(int(x) for x in v)[r.randrange(len(v))]; row('numeric_choice','Candidates below.',f'Choose the smallest value at or above the threshold {m}.',v)
    ids=r.sample(range(10,99),4); O=[rec(f'v{i}') for i in ids]; row('ranking','Vendors are listed as options.','Pick the highest '+U+'Ties are possible.',O)
    row('constrained_choice',f'Limits: cost <= {r.randint(5,30)}; risk <= {r.randint(3,9)}/10; latency <= {r.randint(20,90)*10} ms.','Respect every limit, then pick the highest '+U+'Abstain if none fits.',O+['Abstain: no option is feasible'])
    lv='very_low low moderate high critical'.split(); e=f'Risk evidence: severity={r.randint(0,100)}/100; repeat_occurrences={r.randint(0,12)}; affected_scope={r.randint(0,100)}/100.'
    z=lv[X['run']('ordinal_score',e,'',lv)[0]]; O=[z]+r.sample([l for l in lv if l!=z],r.randint(2,4)); r.shuffle(O)      # some labels are not offered, as in the seed
    row('ordinal_score',e,'Rate the operational risk using the supplied rubric: very_low <20; low 20-39; moderate 40-59; high 60-79; critical >=80.',O)
    b=f"Service: retries={r.randint(0,6)}; error_rate={r.randint(0,99)/10}%; p95_latency_ms={r.randint(1,40)*50}; impact='{r.choice(['many users','one user'])}'."
    for q in(f"Escalate if latency is above {r.randint(1,40)*50} and impact is 'many users'?",f"Escalate if error rate is at least {r.randint(0,9)} OR impact is 'many users'?",f'Escalate if retries are at least {r.randint(0,6)} and error rate is at least {r.randint(0,9)}?'): row('binary_gate',b,q,r.sample(['Yes','No'],2))
    n=r.randint(8,16); I=[f'n{x}' for x in r.sample(range(10,99),n)]; par=[None]+[r.randrange(max(0,i-4),i) for i in range(1,n)]; kid=[[j for j in range(n) if par[j]==i] for i in range(n)]
    if len(kid[0])>1:
        o=list(range(n)); r.shuffle(o); g=r.randrange(1,n)
        row('tree_branch',f'Goal node: {I[g]}. Current node: {I[0]}. Directed tree adjacency:'+''.join(f'\n{I[i]} -> '+(','.join(I[j] for j in kid[i]) or 'LEAF') for i in o),'Which branch leads to the goal?',[f'Take branch to child node {I[c]}' for c in kid[0]])
    E={i:{j:r.randint(1,9) for j in range(i+1,min(n,i+4)) if r.random()<.8 or j==i+1} for i in range(n)}
    row('graph_navigation',f'Route planning: current={I[0]}; destination={I[-1]}.'+''.join(f'\n{I[i]}: '+(', '.join(f'{I[j]}(cost={c})' for j,c in e.items()) or 'none') for i,e in E.items()),'Choose the next move on the cheapest route.',[f'Move to {I[j]}' for j in E[0]])
if sys.argv[2:]==['faults']:
    out=out[:0]
    row('ordinal_score','Risk evidence: severity=60/100; repeat_occurrences=10; affected_scope=12/100.','Rate the risk.',['moderate','critical','high'],0)          # the seed's own wrong label
    row('numeric_choice','x','Choose the option with the largest value.',['7','012','9'])
    row('ranking','x','Pick the highest '+U,['Vendor a1: quality 50; cost 5; risk 1/10; latency 10 ms','Vendor b2: qualty 90; cost 5; risk 1/10; latency 10 ms','Vendor c3: quality 60; cost 5; risk 1/10; latency 10 ms'])
    row('graph_navigation','Route: current=n1; destination=n9.\nn1: n2(cost=1), n3(cost=1)\nn2: n9(cost=9)\nn33: n9(cost=2)\nn9: none','Choose.',['Move to n2','Move to n3'])
open(sys.argv[1],'w').write('\n'.join(out)+'\n'); print('rows made up',len(out))
