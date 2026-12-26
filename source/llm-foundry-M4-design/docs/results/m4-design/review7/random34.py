"""Random programs for the version 3.4 language that are mostly valid, so that they reach decisions, links included.
usage: random34.py lang34.py [HOW MANY] [SEED]     crash check, how often each step takes part in a decision, routes checked by a second method
       random34.py lang34.py --requests HOW MANY SEED     prints one JSON request per line, about one in ten damaged as text, for compare.sh"""
import sys,random,collections,json
OPS=['<','<=','>','>=']
def make(seed):
    r=random.Random(seed); R=r.random; ch=r.choice
    N=['a','b','c','d','e','f','7c'][:r.randint(3,7)]
    links=[[x,y,ch(['0','1','1','2','3','0.5','1,000'])] for x in N for y in N if x!=y and R()<.35]
    form=ch(['pick']*5+['only','yes_no','bucket'])
    num={'n':lambda:ch(['0','1','2','3','-1','2.5']),'t':lambda:ch(['0 ms','1 s','2 s','900 ms','1000 ms','1 min','0.5 h','30 min']),'s':lambda:ch(['0/10','3/10','5/10','10/10']),'m':lambda:ch(['$1','$2','$2.0','$30'])}
    word=lambda:ch(['red','Red','blue','7c','1.10','1.1','9'])
    def rec(pre): return [[pre+k,f()] for k,f in num.items()]+[[pre+'w',ch(['red','Red ','blue'])],[pre+'code',word(),'name'],[pre+'node',ch(N)]]
    inp=dict(origin='caller',facts=rec('')+[['lim'+k,ch(OPS)+' '+f()] for k,f in num.items()],params=[['p'+k,f()] for k,f in num.items()],literals=[f() for f in num.values()]+['red'],links=links)
    if R()<.8: inp['nodes']=N
    if R()<.5: inp['values']=[['w',['red','blue']]]
    if form in('yes_no','bucket'): ids=['yes','no']
    else: ids=r.sample(N,r.randint(2,len(N)))
    inp['options']=[dict(id=i,fields=rec(''),judge=ch([0,1,5,10**6])) for i in ids]
    if R()<.4: inp['options'].insert(r.randrange(len(ids)+1),dict(id='Abstain',abstain=True))
    opt=form in('pick','only'); K=list(num)
    def leaf(u):
        c=[['fact',u],['param','p'+u],['literal',K.index(u)],['const',num[u]()]]+([['field',u]]*4 if opt else [])
        return ch(c)
    node=lambda:ch([['fact','node']]*2+([['field','id']]*3+[['field','node']] if opt else []))
    def val(u,d):
        if d<=0 or R()<.35: return leaf(u)
        k=ch(['add','sub','abs','neg','clamp','mul','div']+(['ratio','amount','edge','path','path'] if u=='n' else []))
        if k in('add','sub'): return [k,val(u,d-1),val(u,d-1)]
        if k in('abs','neg'): return [k,val(u,d-1)]
        if k=='clamp': return [k,val(u,d-1)]+[['const',x] for x in dict(n=['0','2'],t=['1 s','1 min'],s=['3/10','5/10'],m=['$1','$2'])[u]]
        if k=='mul': return ch([[k,val(u,d-1),leaf('n')],[k,leaf('n'),val(u,d-1)]])
        if k=='div': return [k,val(u,d-1),['const',ch(['1','2','3','4'])]]
        if k=='ratio': v=ch(K[1:]); return ['div',val(v,d-1),leaf(v)]
        if k=='amount': v=ch(['t','s','m']); return [k,val(v,d-1),dict(t=ch(['ms','s','min','h']),s='/10',m='$')[v]]
        return [k,node(),node()]
    def test(d):
        if d>0 and R()<.45:
            k=ch(['and','or','not']); return [k]+[test(d-1) for _ in range(1 if k=='not' else ch([2,2,3]))]
        k=ch(OPS+['is','words','code','within','limit','reaches','reaches','judge'] if opt else OPS+['is','words','code','within','limit','reaches']); u=ch(K)
        if k=='words': return ['is',['field' if opt else 'fact','w'],ch([['fact','w'],['literal',4]])]
        if k=='code': return ['is',ch([['fact','code'],['field','id'] if opt else ['fact','code']]),['fact',ch(['code','node'])]]
        if k=='within': return [k,val(u,d-1),['fact','lim'+u]]
        if k=='limit': s=next(x[1] for x in inp['facts'] if x[0]=='lim'+u).split()[0]; return [s,val(u,d-1),['fact','lim'+u]]
        if k=='reaches': return [k,node(),node()]
        if k=='judge': return [ch(OPS),['judge'],['const',ch(['1','5'])]]
        return [k,val(u,d-1),val(u,d-1)]
    d=r.randint(0,3)
    if form=='pick': p=[form,ch(['max','min']),[['judge'] if R()<.1 else val(ch('nnts'),d) for _ in range(r.randint(1,2))],test(d) if R()<.6 else None,ch([None,'abstain'])]
    elif form=='only': p=[form,test(d),ch([None,'abstain'])]
    elif form=='yes_no': p=[form,test(d)]
    else: p=[form,val('n',d),[['no',['const',ch(['0','-1','1'])]],['yes',ch([['const',ch(['1','2'])],['literal',0],['param','pn']])]]]
    if R()<.12:                                              # one fault, so that errors are compared too
        k=r.randrange(15); o=ch(inp['options'])
        if k==0: ch(inp['facts'])[0]+='x'
        elif k==1 and o.get('fields'): o['fields'].pop(r.randrange(len(o['fields'])))
        elif k==2 and links: ch(links)[r.randrange(2)]+='x'
        elif k==3: ch(inp['facts'])[1]=ch(['5 kg','007','<= 3','9'*50,'word'])
        elif k==4: o['abstain']=ch(['false',True,None])
        elif k==5: inp['origin']='reader'
        elif k==6: inp['budget']=r.randint(1,40)
        elif k==7 and links: ch(links)[2]=ch(['-1','2 ms','x'])
        elif k==8: inp['options'].append(dict(o))
        elif k==9 and o.get('fields'): o['fields']=[[a,'rad' if a=='w' else b,*m] for a,b,*m in o['fields']]
        elif k==11: ch(inp['facts'])[1]=ch(['170141183460469231731687303715884105727','170141183460469231731687303715884105728','-170141183460469231731687303715884105727','85070591730234615865843651857942052864','0.'+'0'*36+'7','0.'+str(5**ch([75,76])).zfill(76),'1/3.50'])
        elif k==12: inp['values']=[[ch(['w','code','node']),['red','blue','7c','9','1.1','1.10',*N]]]
        elif k==13 and links:
            for l in r.sample(links,(len(links)+1)//2): l[2]=ch([str(2**126),str(2**126-1),str(2**125),'0.'+'0'*37+'1'])
        elif k==14: inp['facts'][0][1]=ch(['x'*4096,'x'*4097,'é'*2048,'é'*2049])
        elif k==10: inp['values']=[ch([['ww',['red']],['id',['a']],['w',['red']],['w',['red','RED']],['w','red']])]
    return p,inp
def plain(v):
    """a cost as a decimal, exactly"""
    from fractions import Fraction as F
    k=next(k for k in range(99) if F(v)*10**k%1==0); s=str(int(F(v)*10**k)).zfill(k+1); return s[:-k]+'.'+s[-k:] if k else s
def damage(b,r):
    """one or two bytes of a request changed, dropped, doubled or swapped"""
    b=bytearray(b)
    for _ in range(r.randint(1,2)):
        i=r.randrange(len(b)); k=r.randrange(4)
        if k==0: b[i]=r.choice(b'{}[]",:\\0123456789.-eEtfn \x01\xc3\xff/u')
        elif k==1: del b[i]
        elif k==2: b[i:i]=b[i:i+r.randint(1,12)]
        else: j=r.randrange(len(b)); b[i],b[j]=b[j],b[i]
    return bytes(b).replace(b'\n',b' ')
def load(path):
    g={'__name__':'m'}; exec(compile(open(path).read(),path,'exec'),g); return g
def steps(p): return {p[0]}|{k for x in p for k in steps(x)} if isinstance(p,list) and p and isinstance(p[0],str) else {k for x in p for k in steps(x)} if isinstance(p,list) else set()
if __name__=='__main__':
    if sys.argv[2:3]==['--requests']:
        for s in range(int(sys.argv[4]),int(sys.argv[4])+int(sys.argv[3])):
            p,c=make(s); b=json.dumps(dict(language='3.4',program=p,input=c),ensure_ascii=s%2>0).encode(); r=random.Random(-s-1)
            sys.stdout.buffer.write((damage(b,r) if s%10==0 else b)+b'\n')
        sys.exit()
    L=load(sys.argv[1]); n=int(sys.argv[2]) if len(sys.argv)>2 else 200000; s0=int(sys.argv[3]) if len(sys.argv)>3 else 0
    out=collections.Counter(); use=collections.Counter(); routes=0
    for s in range(s0,s0+n):
        p,c=make(s); k,w,x,_=L['run'](p,c); out[k]+=1
        assert k in L['OUT'] and ((k=='Ok')==(len(w)==1) or k=='NoneFeasible') and (k!='Tie' or len(w)>1)
        if k in('Ok','Tie','NoneFeasible'): use.update(steps(p)&set(L['ARITY'])|steps(p)&{'and','or'})
        if s%20==0 and c['links']:                           # cheapest routes against plain repeated relaxation
            try: _,_,_,nodes,links,*_=L['read'](c)
            except L['Stop']: continue
            t=sorted(nodes)[s//20%len(nodes)]; d={t:0}
            for _ in nodes:
                for a in links:
                    for b,v in links[a].items():
                        if b in d and d[b]+v<d.get(a,10**99): d[a]=d[b]+v
            over=any(b in d and not L['fits'](d[b]+v) for a in links for b,v in links[a].items())     # every link into a node with a route counts
            for a in nodes:
                q=['yes_no',['is',['path',['fact','a'],['fact','t']],['const',plain(d.get(a,0))]]]
                r=L['run'](q,dict(origin='caller',facts=[['a',a],['t',t]],links=c['links'],options=[dict(id='yes'),dict(id='no')]+([]),**({'nodes':c['nodes']} if 'nodes' in c else {})))
                assert (r[0],r[1])==(('NoPath',[]) if a not in d else ('Overflow',[]) if over else ('Ok',['yes'])),(q,c,r); routes+=1
    dec=sum(out[k] for k in('Ok','Tie','NoneFeasible'))
    print('programs',n,'no crash | reached a decision',dec,f'({100*dec/n:.0f}%)'); print('outcomes',dict(sorted(out.items())))
    print('decisions using each step',dict(use.most_common())); print('routes equal to a second method',routes)
