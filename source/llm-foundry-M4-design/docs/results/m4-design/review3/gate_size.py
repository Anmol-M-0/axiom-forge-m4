"""Third review: how many answered questions a "wrong at most 5%" gate needs (one-sided 95%, independent questions)."""
from math import comb
cdf=lambda k,n,p:sum(comb(n,i)*p**i*(1-p)**(n-i) for i in range(k+1))
print('answered | most wrong allowed | chance to pass if the true rate is 2% | 3%')
for n in(59,100,180,240,300,400):
    k=max(k for k in range(n) if k<40 and cdf(k,n,.05)<=.05); print(n,'|',k,'|',round(cdf(k,n,.02),2),'|',round(cdf(k,n,.03),2))
