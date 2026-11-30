"""Offline walk-forward probability research; no exchange orders or keys.
SPDX-License-Identifier: MIT
"""
import argparse
import csv
import json
import math
import statistics
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Example:
    index: int
    features: tuple
    change: float

    @property
    def label(self):
        return int(self.change > 0)


def sigmoid(x):
    return 1 / (1 + math.exp(-max(-35, min(35, x))))


def examples(prices):
    """Features known at t, target next sample return; no current target feature."""
    if any(not math.isfinite(p) or p <= 0 for p in prices):
        raise ValueError('Prices must be finite and positive')
    out = []
    for i in range(20, len(prices)-1):
        r = [math.log(prices[j]/prices[j-1]) for j in range(i-19, i+1)]
        features = (math.log(prices[i]/prices[i-5]), math.log(prices[i]/prices[i-20]),
                    statistics.stdev(r), r[-1])
        out.append(Example(i, features, prices[i+1]/prices[i]-1))
    return out


@dataclass(frozen=True)
class Model:
    means: tuple
    scales: tuple
    weights: tuple
    intercept: float

    def contributions(self, features):
        return tuple(w*(x-m)/s for x,m,s,w in zip(features,self.means,self.scales,self.weights,strict=True))

    def predict(self, features):
        return sigmoid(self.intercept+sum(self.contributions(features)))


def fit(rows, epochs=100, lr=.1, l2=.05):
    if len(rows)<30 or len({x.label for x in rows})<2:
        raise ValueError('Training requires >=30 rows and both classes')
    columns = tuple(zip(*(x.features for x in rows)))
    means = tuple(statistics.mean(c) for c in columns)
    scales = tuple(max(statistics.pstdev(c),1e-12) for c in columns)
    xs = [tuple((v-m)/s for v,m,s in zip(x.features,means,scales)) for x in rows]
    w, b = [0.]*len(means), 0.
    for _ in range(epochs):
        errors = [sigmoid(b+sum(a*c for a,c in zip(w,x)))-row.label for x,row in zip(xs,rows)]
        b -= lr*statistics.mean(errors)
        w = [v-lr*(statistics.mean(e*x[j] for e,x in zip(errors,xs))+l2*v) for j,v in enumerate(w)]
    return Model(means,scales,tuple(w),b)


def walk_forward(rows, train=120, test=40, embargo=1):
    """Rolling training, disjoint test blocks; one-row purge for next-step label."""
    if train<30 or test<1 or embargo<1:
        raise ValueError('Invalid split sizes; embargo must be >=1')
    for start in range(train+embargo, len(rows)-test+1, test):
        yield rows[start-embargo-train:start-embargo], rows[start:start+test]


def evaluate(prices, train=120, test=40, cost_bps=12., threshold=.60):
    """Illustrative one-sample round trips; no orderbook fills or funding simulation."""
    if not math.isfinite(cost_bps) or not 0<=cost_bps<=1000 or not .5<threshold<1:
        raise ValueError('Invalid research parameters')
    rows = examples(prices)
    predictions, folds = [], []
    for a,b in walk_forward(rows,train,test):
        try:
            model=fit(a)
        except ValueError as exc:
            folds.append({'train_end':a[-1].index,'test_start':b[0].index,'skipped':str(exc)})
            continue
        base=statistics.mean(r.label for r in a)
        folds.append({'train_end':a[-1].index,'test_start':b[0].index,'test_end':b[-1].index})
        for row in b:
            p=model.predict(row.features)
            direction=1 if p>=threshold else -1 if p<=1-threshold else 0
            net=direction*row.change-cost_bps/10000 if direction else 0.
            predictions.append((p,row.label,base,net,direction))
    report={'folds':folds,'samples':len(predictions),'round_trip_cost_bps':cost_bps,
            'confidence_threshold':threshold,'mode':'offline research only',
            'limitations':'One-sample price changes, assumed fixed round-trip costs, no fills, latency, funding or market impact. No live execution or validated edge.'}
    if not predictions:
        return {**report,'status':'insufficient evaluable data','metrics':None}
    n=len(predictions)
    brier=statistics.mean((p-y)**2 for p,y,*_ in predictions)
    baseline=statistics.mean((b-y)**2 for p,y,b,*_ in predictions)
    equity=peak=1.; dd=0.; returns=[]
    for _,_,_,net,d in predictions:
        # Fixed unit of starting notional; no compounding or leverage assumption.
        equity+=net; peak=max(peak,equity); dd=max(dd,(peak-equity)/peak)
        if d: returns.append(net)
    # Fixed-notional returns can exceed a cash budget; never interpret as funded portfolio.
    return {**report,'status':'evaluated / not approved','metrics':{
        'brier':brier,'base_rate_brier':baseline,'direction_accuracy':sum((p>=.5)==bool(y) for p,y,*_ in predictions)/n,
        'round_trips':len(returns),'net_per_unit_starting_notional':sum(returns),
        'max_drawdown_fixed_notional':dd,'mean_net_round_trip':statistics.mean(returns) if returns else None,
        'positive_net_round_trips':sum(x>0 for x in returns)}}


def read_csv(path):
    """Input: timestamp,price; strictly ascending finite numeric epoch timestamps."""
    prices=[]; last=-math.inf
    with open(path,newline='',encoding='utf-8') as f:
        for row in csv.DictReader(f):
            t,p=float(row['timestamp']),float(row['price'])
            if not math.isfinite(t) or t<=last or not math.isfinite(p) or p<=0:
                raise ValueError('Invalid price or non-increasing timestamp')
            last=t; prices.append(p)
    return prices


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--csv',type=Path)
    group.add_argument('--db',type=Path)
    parser.add_argument('--coin',default='BTC')
    parser.add_argument('--mode',choices=['demo','public'],default='public')
    parser.add_argument('--train',type=int,default=120)
    parser.add_argument('--test',type=int,default=40)
    parser.add_argument('--cost-bps',type=float,default=12.)
    a=parser.parse_args()
    if a.csv: prices=read_csv(a.csv); source='user supplied CSV (provenance unverified)'
    else:
        from quantlab import Store
        if not a.db.is_file(): parser.error('Database not found')
        prices=[]; last=-math.inf
        for ts,values in Store(a.db,a.mode).ticks():
            if not math.isfinite(ts) or ts<=last or a.coin not in values: raise ValueError('Invalid database sample sequence or missing market')
            last=ts; prices.append(float(values[a.coin]))
        source=f'{a.mode} recorded samples / {a.coin}'
    print(json.dumps({'source':source,**evaluate(prices,a.train,a.test,a.cost_bps)},indent=2,allow_nan=False))


if __name__=='__main__': main()
