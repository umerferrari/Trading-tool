"""Deterministic snapshot replay of simulated market orders; no live exchange access.
SPDX-License-Identifier: MIT
"""
import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Book:
    ts: int
    bids: tuple
    asks: tuple

    def __post_init__(self):
        if not isinstance(self.ts,int) or self.ts<0: raise ValueError('Invalid timestamp')
        for side,sign in ((self.bids,-1),(self.asks,1)):
            if not side or any(not all(math.isfinite(v) and v>0 for v in (p,q,p*q)) for p,q in side): raise ValueError('Invalid depth')
            if any(sign*(b[0]-a[0])<=0 for a,b in zip(side,side[1:])): raise ValueError('Unsorted depth')
        if self.bids[0][0]>=self.asks[0][0]: raise ValueError('Locked/crossed book')


def replay_order(books, decision_ts, side, quantity, latency_ms=100, max_delay_ms=1000, fee_bps=5.):
    """One independent market order. Never reuse this for concurrent orders: snapshots do not model own impact."""
    if side not in ('buy','sell') or not math.isfinite(quantity) or quantity<=0 or not 0<=latency_ms<=max_delay_ms or not math.isfinite(fee_bps) or not 0<=fee_bps<=1000: raise ValueError('Invalid order')
    if any(b.ts<=a.ts for a,b in zip(books,books[1:])): raise ValueError('Snapshots not strictly ordered')
    arrival=decision_ts+latency_ms
    b=next((b for b in books if b.ts>=arrival),None)
    if b is None or b.ts-decision_ts>max_delay_ms: return {'status':'unfilled / missing timely snapshot','filled':0.,'remaining':quantity,'fee':0.,'vwap':None}
    remaining=quantity; notional=0.
    for price,size in (b.asks if side=='buy' else b.bids):
        take=min(size,remaining); notional+=take*price; remaining-=take
        if remaining<=0: break
    filled=quantity-remaining
    if not math.isfinite(notional): raise ValueError('Invalid notional')
    mid=(b.bids[0][0]+b.asks[0][0])/2
    return {'status':'filled' if remaining<=1e-12*quantity else 'partial','snapshot_ts':b.ts,'filled':filled,'remaining':remaining,'vwap':notional/filled if filled else None,'fee':notional*fee_bps/10000,'cost_vs_arrival_mid_bps':(notional/filled/mid-1)*(1 if side=='buy' else -1)*10000 if filled else None,'limitations':'Independent snapshot fill approximation, no queue, own impact, funding or order persistence.'}
