"""Sixth review: does seed34.py fail when it should? Tests verdict() with the expected seed totals and one fault at a time, and whole files of made-up rows.
usage: seed_check.py      needs only this folder and ../ceiling.py"""
import os,sys,copy,collections,subprocess,tempfile
H=os.path.dirname(os.path.abspath(__file__)); G={'__name__':'m','__file__':H+'/seed34.py'}; exec(open(H+'/seed34.py').read(),G)
rows,known=G['WANT']['train']; bad=0
def T0():
    T=collections.defaultdict(collections.Counter)
    for f,(n,t) in rows.items(): d=4 if f=='ordinal_score' else 0; T[f].update({'rows':n,'tie with the label':t,'right':n-t-d,'label differs, second method agrees with the language':d})
    return T
def case(name,want_pass,T=None,wrong=known,skipped={'domain_routing':9}):
    global bad
    w=G["verdict"](T0() if T is None else T,list(wrong),skipped,'train'); ok=(not w)==want_pass; bad+=not ok; print('ok ' if ok else 'BAD',name,'->','passes' if not w else 'fails: '+w[0])
case('the expected totals',True)
case('a line that cannot be read',False,skipped={'wrong shape':1}); case('a family nobody knows',False,skipped={'rankng':1})
t=T0(); t['ranking']['rows']-=1; t['ranking']['right']-=1; case('one row missing',False,t)
t=T0(); del t['tree_branch']; case('a family missing',False,t)
t=T0(); t['ranking']['right']+=1; t['ranking']['tie with the label']-=1; case('one tie fewer',False,t)
t=T0(); t['ranking']['right']-=1; t['ranking']['WRONG']+=1; case('one wrong answer',False,t)
t=T0(); t['ranking']['differs from the second method']=1; case('the second method disagrees once',False,t)
case('a fifth wrong label',False,wrong=known|{'dm1-000001'}); case('another wrong label instead of a known one',False,wrong=(known-{'dm1-042932'})|{'dm1-000001'}); case('no rows at all',False,collections.defaultdict(collections.Counter))
with tempfile.TemporaryDirectory() as d:
    subprocess.run([sys.executable,H+'/made_up_rows.py',d+'/p.tsv','plain'],check=True,stdout=subprocess.DEVNULL); L=open(d+'/p.tsv').read().splitlines()
    def shift(l): f=l.split('\t'); f[3]=str((int(f[3])+1)%len(f[6:])); return '\t'.join(f)
    for name,ls,want in(('made-up rows, no totals to compare',L,2),('one good row and 1,000 lines of garbage',L[:1]+['garbage']*1000,1),('every label moved to another option',[shift(l) for l in L],1)):
        open(d+'/x.tsv','w').write('\n'.join(ls)+'\n'); c=subprocess.run([sys.executable,H+'/seed34.py',d+'/x.tsv','--expect','none'],capture_output=True,text=True).returncode
        bad+=c!=want; print('ok ' if c==want else 'BAD',name,'-> exit code',c)
print('all as they should be' if not bad else f'{bad} WRONG'); sys.exit(bool(bad))
