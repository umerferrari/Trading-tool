"""Separate prospective long and short research statistics. No execution. MIT."""
import math
import random

def direction_report(rows, max_rows=2000, iterations=400, block=8):
    # Rows are chronologically ordered frozen-model predictions with resolved labels:
    # (probability, baseline, threshold, cost_bps, next-candle return).
    recent=list(rows)[-max_rows:]
    if any(not all(math.isfinite(v) for v in (p,b,c,r)) or not 0<=p<=1 or not 0<=b<=1 or not 0<=c<=1000 or r<=-1 or (t is not None and not .5<t<1) for p,b,t,c,r in recent):
        raise ValueError('Invalid prospective rows')
    n=len(recent)
    result={}
    for name,sign in [('long',1),('short',-1)]:
        active=[t is not None and (p>=t if sign==1 else p<=1-t) for p,b,t,c,r in recent]
        series=[sign*r-c/10000 if a else 0. for a,(p,b,t,c,r) in zip(active,recent)]
        count=sum(active);net=sum(series);eq=peak=1.;dd=0.
        for v in series:
            eq+=v;peak=max(peak,eq);dd=max(dd,(peak-eq)/peak)
        lower=None
        if n>=30 and count>=30:
            rng=random.Random(42);means=[]
            for _ in range(iterations):
                chosen=[]
                while len(chosen)<n:
                    start=rng.randrange(n)
                    chosen.extend(series[(start+i)%n] for i in range(block))
                means.append(sum(chosen[:n])/n)
            means.sort();lower=means[int(.025*len(means))]
        result[name]={'trades':count,'net_fixed_notional':net,'max_drawdown':dd,'mean_per_observation_lower95':lower,
                      'research_review_gate':count>=100 and net>0 and dd<=.05 and lower is not None and lower>0}
    return {'observations':n,'long':result['long'],'short':result['short'],'automatic_promotion':False,
            'limitations':'Illustrative side-specific fixed-notional candle-close estimates, assumed costs, circular block bootstrap of latest 2000 resolved observations. No funding, fills, leverage, or established edge.'}
