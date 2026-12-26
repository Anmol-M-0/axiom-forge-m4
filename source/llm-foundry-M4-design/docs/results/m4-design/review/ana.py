import json,numpy as np
print('arm | seen prog | new prog by fold | mean | new answer right | new-wording: share answered at conf>=t (t keeps 95% of seen) & prog error there | AUROC conf right/wrong')
for a in('scratch','vectors','scratch-drop','vectors-drop'):
    R=[json.load(open(f'rows-{a}-{f}.json')) for f in range(5)]
    n=[[r for r in x if r[0]] for x in R]; s=[[r for r in x if not r[0]] for x in R]
    m=lambda q:np.mean([r[2] for r in q]); cov=[];err=[];au=[]
    for x,y in zip(n,s):
        t=np.quantile([r[4] for r in y],.05); k=[r for r in x if r[4]>=t]; cov.append(len(k)/len(x)); err.append(1-m(k) if k else np.nan)
        g=np.array([r[4] for r in x if r[2]]);b=np.array([r[4] for r in x if not r[2]]); au.append((g[:,None]>b).mean() if len(b) and len(g) else np.nan)
    print(a,round(100*np.mean([m(x) for x in s]),1),[round(100*m(x),1) for x in n],round(100*np.mean([m(x) for x in n]),1),round(100*np.mean([r[3] for x in n for r in x]),1),round(100*np.mean(cov)),round(100*np.nanmean(err)),round(np.nanmean(au),2))
