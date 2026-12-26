"""Third review: phrase memory when the stored phrase includes the order of the parameter list.
Run from the folder holding the unpacked rows: phrase_keys.py PATH/m4-design
Reuses review2/phrase_memory.py, whose rebuilt questions match all 14,400 scored readings."""
import sys
D=sys.argv[1]; s=open(D+'/review2/phrase_memory.py').read()
def sub(a,b):
    global s
    assert s.count(a)==1,a; s=s.replace(a,b)
sub("D=sys.argv[1]","D="+repr(D))
sub("return op,wi,v,a,dict(zip(num,[p[k] for k in ks]))","return op,wi,v,a,dict(zip(num,[p[k] for k in ks])),tuple(ks)")
sub("op,wi,v,a,vals=gen","op,wi,v,a,vals,ks=gen"); sub("stream.append((op,wi,","stream.append(((op,ks),wi,")
i=s.index("print('regeneration"); exec(s[:i]); print('regeneration mismatches',bad,'of',N)
print('distinct phrases: order ignored',len({(x[0][0],x[1]) for x in stream}),'| order counted',len({x[:2] for x in stream}))
print('ORDER COUNTED:'); exec(s[s.index("print('decisions |"):])
real={'cap':'cap','floor':'floor','near':'target'}
print('PARAMETER NAMES BLANKED, number stored by position:')
for size in(250,1000,4800):
    al=[];pa=[]
    for sd in range(100):
        m={};e=u=up=0
        for (op,ks),wi,*_ in random.Random(sd).sample(stream,size):
            pos=ks.index(real[op]) if op in real else 0
            if (op,wi) in m: u+=1; up+=op in real; e+=m[op,wi]!=pos
            else: m[op,wi]=pos
        al.append(e/u); pa.append(e/up)
    print(size,'decisions: reuse points at the wrong number, % of all reuses',round(100*np.mean(al),1),'| of reuses that need a number',round(100*np.mean(pa),1))
print('AGREED ERRORS, how each reader took the wording:')
z=collections.Counter()
for f in range(5):
    for sd in range(3):
        for r in json.load(open(f'r6-lgvec-s{sd}-{f}.json')):
            if r[0] and r[1]=='max' and r[6] in(5,7,8): z[r[6],sd,OPS[r[7]]]+=1
for (w,sd,o),n in sorted(z.items()): print(repr(W['max'][w]),'| seed',sd,'| read as',o,'|',n)
