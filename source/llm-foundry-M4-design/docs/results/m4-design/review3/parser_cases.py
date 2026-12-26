"""Third review: inputs that the prototype front end and language accept wrongly.
usage: parser_cases.py PATH/review/dsl.py"""
import sys; s=open(sys.argv[1]).read(); exec(s[:s.index("size=lambda")])
def t(n,f):
    try: print(n,'->',f())
    except Exception as e: print(n,'-> CRASH',repr(e))
p=('pick','max',(('sub',('field','quality'),('mul',F(3),('field','cost'))),),('<=',('field','cost'),('fact','cost')),'abstain')
o=['Vendor a1: quality 50; cost 5','Vendor b2: quality 90; cost 12']
for st in('Limits: cost <= 10.','Limits: cost >= 10.','Limits: cost = 10.'): t(st,lambda:(doc(st,o)['facts'],'picks',run(p,doc(st,o))))
t('fact given twice',lambda:doc('cost=10; cost=99',o)['facts'])
t('score below the lowest band',lambda:run(('bucket',F(5),[('low',20),('high',60)]),doc('',['low','high'])))
t('band label not among the options',lambda:run(('bucket',F(25),[('low',20),('high',60)]),doc('',['x','high'])))
t('yes/no rule, options approve/reject',lambda:run(('yes_no',('>',F(2),F(1))),doc('',['approve','reject'])))
for v in('1,000','$48','48 USD','900ms','5%'): print('value',v,'->',repr(val(v)))
t('record with 1,000',lambda:record('Vendor a1: quality 1,000; cost 5'))
t('two options reach the goal',lambda:run(('pick','max',(F(1),),('reaches',('field','name'),('fact','Goal node')),None),doc('Goal node: g1\na1 -> b1\nb1 -> g1',['Branch a1','Branch b1'])))
t('option that mentions abstain',lambda:run(('pick','max',(('field','self'),),('<=',('field','self'),F(1)),'abstain'),doc('',['5','9','Vendor that may abstain','Abstain'])))
