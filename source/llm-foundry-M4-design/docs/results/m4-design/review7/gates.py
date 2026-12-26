"""Sixth review: can the stage 3 gates be passed? Exact binomial figures, then made-up people whose answers go together.
A gate is passed when the one-sided 95% Clopper-Pearson bound is on the right side. usage: gates.py"""
import random
from math import lgamma,log,exp
def cdf(k,n,p): return sum(exp(lgamma(n+1)-lgamma(i+1)-lgamma(n-i+1)+i*log(p)+(n-i)*log(1-p)) for i in range(k+1))
def most(n,p):
    """most misses that still show a miss rate of at most p"""
    lo,hi=-1,int(n*p)+1
    while hi-lo>1:
        m=(lo+hi)//2; lo,hi=(m,hi) if cdf(m,n,p)<=.05 else (lo,m)
    return lo
print('independent answers or wordings needed for an 80% chance to pass')
for gate,ts in((.05,(.97,.98,.99)),(.10,(.91,.93,.95,.97))):
    for t in ts: print(f'  gate {1-gate:.0%}, really {t:.0%}:',next(n for n in range(20,20000,10) if (k:=most(n,gate))>=0 and cdf(k,n,1-t)>=.8))
print('20 people, 6 answers each, taken as independent: misses allowed',most(120,.05),'| chance to pass if really 98%:',round(cdf(most(120,.05),120,.02),2))
print('20 people without one mistake, counted by person: shows only',round(.05**(1/20),2))
r=random.Random(6); MIN=1.5
def trial(people,m,right,rho,gate=.05):
    """each person has their own miss rate; rho: how alike one person's answers are. Answers are divided by the design effect, at least MIN"""
    q=1-right; s=(1-rho)/rho; x=[sum(r.random()<u for _ in range(m)) for u in(r.betavariate(q*s,(1-q)*s) for _ in range(people))]
    n=people*m; p=sum(x)/n; d=MIN
    if 0<p<1:
        between=sum((v-m*p)**2 for v in x)/(m*(people-1)); d=max(MIN,between/(p*(1-p)))
    k=most(int(n/d),gate); return -(-sum(x)//d)<=k
print(f'people whose answers go together (rho 0.1); answers divided by the measured design effect, at least {MIN}; 2,000 trials each')
print('  people x questions | chance to pass if really 95% (should be at most 5%), 97%, 98%, 99%')
for people,m in((20,8),(40,8),(60,8),(80,8)): print(f'  {people} x {m}:',*(f'{sum(trial(people,m,t,.1) for _ in range(2000))/20:.0f}%' for t in(.95,.97,.98,.99)))
