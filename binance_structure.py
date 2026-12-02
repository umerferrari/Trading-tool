"""Closed-candle structure research; deterministic proxies, not a validated edge."""
from dataclasses import dataclass
from math import isfinite
from statistics import median

@dataclass(frozen=True)
class Candle:
    t: int
    o: float
    h: float
    l: float
    c: float
    v: float

def validate(rows, step, now, count=60):
    if len(rows)<count or step<=0: raise ValueError("insufficient history")
    for i,x in enumerate(rows):
        if type(x.t) is not int or x.t%step or x.t+step>now:
            raise ValueError("unclosed or misaligned candle")
        if not all(isfinite(a) for a in (x.o,x.h,x.l,x.c,x.v)) or min(x.o,x.h,x.l,x.c)<=0 or x.v<0 or x.h<max(x.o,x.c,x.l) or x.l>min(x.o,x.c):
            raise ValueError("bad OHLCV")
        if i and x.t!=rows[i-1].t+step: raise ValueError("gap or duplicate")
    if rows[-1].t+step!=now//step*step: raise ValueError("stale history")

def ema(values,n):
    x=values[0]
    for y in values[1:]: x+=(y-x)*2/(n+1)
    return x

def pivots(rows, width=2):
    highs=[]; lows=[]
    for i in range(width,len(rows)-width):
        x=rows[i]; neighbors=rows[i-width:i]+rows[i+1:i+width+1]
        if all(x.h>y.h for y in neighbors): highs.append((i,x.h))
        if all(x.l<y.l for y in neighbors): lows.append((i,x.l))
    return highs,lows

def features(rows):
    # Exclude event candle from pivot discovery to prevent look-ahead.
    prior=rows[:-1]; x=rows[-1]; prev=prior[-1]
    highs,lows=pivots(prior)
    hi=highs[-1][1] if highs else None
    lo=lows[-1][1] if lows else None
    trend="mixed"
    if len(highs)>=2 and len(lows)>=2:
        if highs[-1][1]>highs[-2][1] and lows[-1][1]>lows[-2][1]: trend="up"
        if highs[-1][1]<highs[-2][1] and lows[-1][1]<lows[-2][1]: trend="down"
    up=hi is not None and prev.c<=hi<x.c
    down=lo is not None and prev.c>=lo>x.c
    tr=[max(b.h-b.l,abs(b.h-a.c),abs(b.l-a.c)) for a,b in zip(prior[-15:-1],prior[-14:])]
    atr=sum(tr)/len(tr)
    base=median(y.v for y in prior[-20:])
    ratio=x.v/base if base>0 else 0
    # FVG: three-candle nonoverlap. Sweeps are wick-through and close-back proxies.
    fvg_up=x.l>rows[-3].h; fvg_down=x.h<rows[-3].l
    return {"trend":trend,"swing_high":hi,"swing_low":lo,
            "bos_up":up and trend=="up","bos_down":down and trend=="down",
            "choch_up":up and trend=="down","choch_down":down and trend=="up",
            "break_up":up,"break_down":down,
            "sweep_high":hi is not None and x.h>hi and x.c<hi,
            "sweep_low":lo is not None and x.l<lo and x.c>lo,
            "fvg_up":fvg_up,"fvg_down":fvg_down,
            "volume_ratio":ratio,"atr":atr,
            "ema20":ema([y.c for y in prior],20),"ema50":ema([y.c for y in prior],50),
            "displacement":abs(x.c-x.o)>=atr if atr>0 else False,
            "discount":lo is not None and hi is not None and lo<hi and x.c<(lo+hi)/2,
            "premium":lo is not None and hi is not None and lo<hi and x.c>(lo+hi)/2}

def context_features(rows):
    """Descriptive ICT proxies. No claims about hidden institutional orders."""
    x=rows[-1]
    prior=rows[:-1]
    highs,lows=pivots(prior)
    # Equal highs/lows within 0.1% are observable potential liquidity pools.
    def equal(points):
        return len(points)>=2 and abs(points[-1][1]-points[-2][1])/points[-1][1]<=.001
    # Last opposite candle before a directional displacement/break proxy.
    a=features(rows)
    bullish=next((y for y in reversed(prior[-10:]) if y.c<y.o),None)
    bearish=next((y for y in reversed(prior[-10:]) if y.c>y.o),None)
    block=bullish if a["break_up"] and a["displacement"] else bearish if a["break_down"] and a["displacement"] else None
    # OTE retracement band from confirmed ordered pivot leg, not a trade signal.
    ote=None
    if highs and lows:
        i,h=highs[-1]; j,l=lows[-1]
        if h>l and i!=j:
            d=h-l
            ote={"direction":"up","low":h-.79*d,"high":h-.62*d} if i>j else {"direction":"down","low":l+.62*d,"high":l+.79*d}
    # Internal liquidity proxy: latest confirmed minor swing within previous 20 bars.
    ih,il=pivots(prior[-20:],width=1)
    internal_high=ih[-1][1] if ih else None
    internal_low=il[-1][1] if il else None
    return {"equal_highs":equal(highs),"equal_lows":equal(lows),
            "order_block_proxy":[block.l,block.h] if block else None,
            "ote_proxy":ote,"internal_high":internal_high,"internal_low":internal_low,
            "inducement_proxy_high":internal_high is not None and x.h>internal_high>x.c,
            "inducement_proxy_low":internal_low is not None and x.l<internal_low<x.c}

def candidate(fast,slow,now,capital=20.0,risk_fraction=.01):
    validate(fast,900000,now);validate(slow,3600000,now)
    if not 0<capital<=1000000 or not 0<risk_fraction<=.02: raise ValueError("risk bounds")
    a,b=features(fast),features(slow); x=fast[-1]
    side="LONG" if a["break_up"] and b["ema20"]>b["ema50"] else "SHORT" if a["break_down"] and b["ema20"]<b["ema50"] else None
    if not side or a["volume_ratio"]<1.5 or not a["displacement"] or a["atr"]<=0: return None
    sign=1 if side=="LONG" else -1
    swing=a["swing_low"] if sign==1 else a["swing_high"]
    if swing is None: return None
    entry=x.c
    stop=min(x.l,swing)-.1*a["atr"] if sign==1 else max(x.h,swing)+.1*a["atr"]
    distance=abs(entry-stop)
    if stop<=0 or not .002<=distance/entry<=.05: return None
    targets=[entry+sign*distance*k for k in (2,3,4)]
    if min(targets)<=0: return None
    # Illustrative cost budget, not exchange-verified fees or order sizes.
    cost_rate=.002
    notional=min(capital*2,capital*risk_fraction/(distance/entry+cost_rate))
    return {"side":side,"entry":entry,"stop":stop,"targets":targets,
            "illustrative_notional":notional,"illustrative_cost_rate":cost_rate,
            "planned_loss":notional*(distance/entry+cost_rate),
            "estimated_net_targets":[notional*(abs(t-entry)/entry-cost_rate) for t in targets],
            "closed_at":x.t+900000,"fast":a,"slow":b,"ict_context":context_features(fast),"status":"WATCHLIST_ONLY",
            "win_probability":None,"execution_allowed":False}
