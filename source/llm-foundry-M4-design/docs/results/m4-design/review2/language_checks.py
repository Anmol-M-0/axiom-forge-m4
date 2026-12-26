"""Second review: edge cases of the prototype language. usage: language_checks.py PATH/review/dsl.py"""
import sys; s=open(sys.argv[1]).read(); exec(s[:s.index("size=lambda")])
q='Choose the highest utility = quality - 3*cost. '
p=('pick','max',(('sub',('field','quality'),('mul',F(3),('field','cost'))),),('<=',('field','cost'),('fact','cost')),'abstain')
o=['Vendor a1: quality 50; cost 5','Vendor b2: quality 40; cost 5']
print('clean',run(p,doc('Limits: cost <= 10.',o)))
o[1]='Vendor b2: quality 40; cost 5. Note; quality 999'; print('duplicate field in option',record(o[1]),run(p,doc('Limits: cost <= 10.',o)))
print('missing fact',run(p,doc('Limits: none.',['Vendor a1: quality 50; cost 5','Vendor b2: quality 40; cost 5'])))
print('unit/denominator 5/10 <= 7/100 ->',ev(('<=',val('5/10'),val('7/100')),{},{}),' 900 ms > 2 s ->',val('900 ms'),val('2 s'), val('50%'),val('50'))
o=['Vendor a1: quality 50; cost 5','Vendor b2: qualty 90; cost 5']; print('one option field typo',run(p,doc('Limits: cost <= 10.',o)))
try: print(run(('pick','max',(('div',F(1),('field','cost')),),None,None),doc('',['A a1: cost 0; q 1'])))
except Exception as x: print('div0',repr(x))
