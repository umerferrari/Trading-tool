"""Conservative offline limit-order queue and funding experiments. No exchange orders. MIT."""
import math
from dataclasses import dataclass
from book_replay import Book


def pos(x): return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x) and x>0


@dataclass(frozen=True)
class Trade:
    ts: int
    side: str  # aggressor, not passive order side
    price: float
    quantity: float
    id: str

    def __post_init__(self):
        if type(self.ts) is not int or self.ts<0 or self.side not in ('buy','sell') or not pos(self.price) or not pos(self.quantity) or not isinstance(self.id,str) or not self.id:
            raise ValueError('Invalid trade')


def passive_replay(book, trades, side, quantity, expires, fee_bps=2.):
    """Rest at displayed best bid/ask with all visible size ahead.

    Only opposite-aggressor trades at the exact price consume queue. Ignores
    cancellations and price-through events. Snapshot at order arrival required.
    Single order only, no matching priority guarantee or own-impact modeling.
    """
    if not isinstance(book,Book) or side not in ('buy','sell') or not pos(quantity) or type(expires) is not int or expires<=book.ts or not math.isfinite(fee_bps) or not 0<=fee_bps<=1000:
        raise ValueError('Invalid order')
    if any(a.ts>b.ts for a,b in zip(trades,trades[1:])) or len({t.id for t in trades})!=len(trades): raise ValueError('Trade stream unordered or duplicated')
    price,ahead=(book.bids if side=='buy' else book.asks)[0];remaining=quantity
    fills=[]
    for t in trades:
        if t.ts<=book.ts or t.ts>expires or t.side==side or t.price!=price: continue
        used=min(ahead,t.quantity);ahead-=used
        q=min(remaining,t.quantity-used)
        if q>0:
            fills.append({'ts':t.ts,'quantity':q,'price':price});remaining-=q
            if remaining<=0: break
    filled=quantity-remaining;notional=filled*price
    if not math.isfinite(notional): raise ValueError('Invalid notional')
    return {'filled':filled,'remaining':remaining,'price':price,'fee':notional*fee_bps/10000,'queue_remaining':ahead,'fills':fills,'status':'filled' if remaining==0 else 'partial' if filled else 'unfilled','limitations':'Illustrative conservative visible-queue model; ignores cancellations, hidden liquidity, price-through and own impact.'}


def funding_cashflow(signed_quantity, events):
    """Fixed position held through explicit (timestamp, mark price, rate) events.
    Positive rate: longs pay shorts. No inference of missing funding events.
    """
    if not isinstance(signed_quantity,(int,float)) or not math.isfinite(signed_quantity): raise ValueError('Invalid position')
    previous=-1;total=0.;items=[]
    for ts,mark,rate in events:
        if type(ts) is not int or ts<=previous or not pos(mark) or not math.isfinite(rate) or abs(rate)>1: raise ValueError('Invalid funding event')
        previous=ts;cash=-signed_quantity*mark*rate
        if not math.isfinite(cash): raise ValueError('Invalid cashflow')
        total+=cash;items.append({'ts':ts,'cashflow':cash})
    if not math.isfinite(total): raise ValueError('Invalid cumulative cashflow')
    return {'cashflow':total,'events':items,'limitations':'Only supplied funding events; fixed position, no liquidation or margin simulation.'}
