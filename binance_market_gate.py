"""Conservative public market feasibility filter. Never authorize execution."""
from decimal import Decimal, ROUND_FLOOR, ROUND_CEILING

def dec(x):
    v=Decimal(str(x))
    if not v.is_finite() or abs(v)>Decimal("1e15"): raise ValueError("invalid decimal")
    return v

def floor(x, step): return (x/step).to_integral_value(rounding=ROUND_FLOOR)*step
def ceil(x, step): return (x/step).to_integral_value(rounding=ROUND_CEILING)*step

def market_gate(p, meta, book, mark, oi, now, capital=20):
    """Reject missing/stale data, excess spread, bad rules and impractical sizes."""
    symbol=meta["symbol"]
    def reject(reason): return {"eligible":False,"reason":reason,"grade":"NO_TRADE"}
    if meta.get("status")!="TRADING" or meta.get("contractType")!="PERPETUAL" or meta.get("quoteAsset")!="USDT" or meta.get("marginAsset")!="USDT":
        return reject("instrument")
    for row in (book,mark,oi):
        if row.get("symbol")!=symbol or type(row.get("time")) is not int or not 0<=now-row["time"]<=15000:
            return reject("market_data_stale_or_mismatched")
    bid,ask,mp,idx,interest=map(dec,(book["bidPrice"],book["askPrice"],mark["markPrice"],mark["indexPrice"],oi["openInterest"]))
    funding=dec(mark["lastFundingRate"])
    if not 0<bid<ask or min(mp,idx,interest)<=0: return reject("invalid_market")
    mid=(bid+ask)/2
    spread=(ask-bid)/mid
    if spread>dec(".001") or abs(mp-idx)/idx>dec(".003") or abs(funding)>dec(".001"):
        return reject("spread_basis_or_funding")
    if p["side"] not in ("LONG","SHORT"): return reject("direction")
    long=p["side"]=="LONG"
    entry=ask if long else bid
    ref=dec(p["entry"])
    if ref<=0 or abs(entry-ref)/ref>dec(".002"):return reject("entry_drift")
    filters={x["filterType"]:x for x in meta["filters"]}
    pf=filters["PRICE_FILTER"];lot=filters["MARKET_LOT_SIZE"];limitlot=filters["LOT_SIZE"]
    tick,step,lstep,minnot=map(dec,(pf["tickSize"],lot["stepSize"],limitlot["stepSize"],filters["MIN_NOTIONAL"]["notional"]))
    if min(tick,step,lstep,minnot)<=0 or step!=lstep: return reject("unsupported_exchange_rule")
    stop=(floor if long else ceil)(dec(p["stop"]),tick)
    targets=[(floor if long else ceil)(dec(t),tick) for t in p["targets"]]
    sign=1 if long else -1
    if any(not dec(pf["minPrice"])<=v<=dec(pf["maxPrice"]) for v in [entry,stop,*targets]):return reject("price_filter")
    distance=sign*(entry-stop)
    if distance<=0 or any(sign*(t-entry)<=0 for t in targets):return reject("invalid_levels")
    # Explicit illustrative friction; budget one funding event at absolute current rate.
    cost=dec(".002")+spread+abs(funding)
    loss_per_unit=distance+entry*cost
    equity=dec(capital)
    if equity<=0:return reject("capital")
    qty=floor(min(equity*2/entry,equity*dec(".01")/loss_per_unit,dec(lot["maxQty"]),dec(limitlot["maxQty"])),step)
    # Do not round size upward to force an order through.
    if qty<max(dec(lot["minQty"]),dec(limitlot["minQty"])) or qty<=0 or qty*min(entry,mp,stop,*targets)<minnot:
        return reject("exchange_minimum_exceeds_risk_budget")
    net=[qty*(sign*(t-entry)-entry*cost) for t in targets]
    risk=qty*loss_per_unit
    if net[0]<risk*dec("1.5"):return reject("net_reward_too_small")
    # Observed conditions and assumed costs, not an executable order guarantee.
    return {"eligible":True,"grade":"RESEARCH_ONLY","entry":str(entry),"stop":str(stop),"targets":list(map(str,targets)),
            "quantity":str(qty),"notional":str(qty*entry),"planned_risk":str(risk),"net_targets":list(map(str,net)),
            "spread_fraction":str(spread),"funding_rate":str(funding),"open_interest":str(interest),
            "estimated_round_trip_cost":str(cost),"max_leverage_assumption":2,
            "a_plus":False,"validated_probability":None,"execution_allowed":False}
