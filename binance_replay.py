"""Chronological paper replay of the fixed Binance watchlist heuristic.
No training, optimization, probability calibration or exchange order route.
Input CSV: t,o,h,l,c,v, with UTC candle open time in integer milliseconds.
"""
import argparse
import csv
import json
import hashlib
import io
from pathlib import Path
from math import isfinite
from bisect import bisect_left
from binance_structure import Candle, candidate, validate

FAST=900000
SLOW=3600000
HORIZON=16

def load(path):
    with open(path,newline="",encoding="utf-8") as f:
        return [Candle(int(r["t"]),*(float(r[k]) for k in ("o","h","l","c","v"))) for r in csv.DictReader(f)]

def load_verified(path, interval):
    """Verify local archive identity and boundaries before CLI replay.
    A self-authored manifest detects accidental corruption, not malicious forgery.
    """
    path=Path(path)
    step={"15m":FAST,"1h":SLOW}[interval]
    raw=path.read_bytes()
    manifest=json.loads(path.with_suffix(path.suffix+".json").read_text(encoding="utf-8"))
    if (manifest.get("source")!="Binance USD-M public REST klines"
            or manifest.get("interval")!=interval
            or not isinstance(manifest.get("symbol"),str) or not manifest["symbol"]
            or hashlib.sha256(raw).hexdigest()!=manifest.get("sha256")):
        raise ValueError("archive identity or checksum mismatch")
    rows=[Candle(int(r["t"]),*(float(r[k]) for k in ("o","h","l","c","v")))
          for r in csv.DictReader(io.StringIO(raw.decode("utf-8"),newline=""))]
    if (not 60<=len(rows)<=40000 or manifest.get("rows")!=len(rows)
            or manifest.get("start_ms")!=rows[0].t
            or manifest.get("end_exclusive_ms")!=rows[-1].t+step):
        raise ValueError("archive range or row count mismatch")
    validate(rows,step,rows[-1].t+step)
    return rows,manifest

def simulate(p, bars, cost_rate=.002):
    """Next open entry; stop first if both levels touched; no synthetic favorable fills."""
    if not bars or not isfinite(cost_rate) or cost_rate<0: raise ValueError("invalid simulation")
    sign=1 if p["side"]=="LONG" else -1
    entry=bars[0].o
    stop=p["stop"]; target=p["targets"][0]
    if not (sign*(entry-stop)>0 and sign*(target-entry)>0): return None
    distance=abs(entry-stop)
    if abs(entry-p["entry"])/p["entry"]>.002 or sign*(target-entry)/distance<1.5:return None
    exit_price=bars[-1].c; reason="timeout"; used=len(bars)
    for i,b in enumerate(bars):
        stop_hit=b.l<=stop if sign==1 else b.h>=stop
        target_hit=b.h>=target if sign==1 else b.l<=target
        if stop_hit:
            exit_price=min(b.o,stop) if sign==1 else max(b.o,stop)
            reason="stop";used=i+1;break
        if target_hit:
            exit_price=target;reason="target";used=i+1;break
    # Includes assumed round-trip friction, not an observed funding or fill ledger.
    net=sign*(exit_price-entry)/entry-cost_rate
    return {"entry":entry,"exit":exit_price,"reason":reason,"bars":used,"net_return":net,
            "notional":p["illustrative_notional"],"net_usdt":p["illustrative_notional"]*net}

def replay(fast,slow,start_ms,end_ms,capital=20.0,cost_rate=.002):
    if not (0<capital<=1000000 and 0<=cost_rate<=.05 and start_ms<end_ms):raise ValueError("invalid protocol")
    validate(fast,FAST,fast[-1].t+FAST)
    validate(slow,SLOW,slow[-1].t+SLOW)
    closes=[x.t+SLOW for x in slow]
    outcomes=[]; signals=0; skipped=0; i=99
    equity=capital; peak=equity; drawdown=0.
    while i<len(fast)-HORIZON:
        closed=fast[i].t+FAST
        if closed<start_ms:i+=1;continue
        if closed+HORIZON*FAST>end_ms:break
        j=bisect_left(closes,closed//SLOW*SLOW)
        if j>=len(slow) or closes[j]!=closed//SLOW*SLOW or j<99:i+=1;continue
        if equity<=0:break
        p=candidate(fast[i-99:i+1],slow[j-99:j+1],closed,capital=equity)
        if not p:i+=1;continue
        signals+=1
        # Recompute risk at actual next open using the configured friction.
        nxt=fast[i+1].o
        risk=abs(nxt-p["stop"])/nxt+cost_rate
        p["illustrative_notional"]=min(equity*2,equity*.01/risk)
        result=simulate(p,fast[i+1:i+1+HORIZON],cost_rate)
        if result is None:skipped+=1;i+=1;continue
        equity+=result["net_usdt"];peak=max(peak,equity);drawdown=max(drawdown,(peak-equity)/peak)
        outcomes.append({"closed_at":closed,"side":p["side"],**result})
        i+=result["bars"]+1
    def summarize(rows):
        n=len(rows); wins=sum(x["net_usdt"]>0 for x in rows)
        return {"trades":n,"wins":wins,"observed_win_fraction":wins/n if n else None,
                "net_usdt":sum(x["net_usdt"] for x in rows)}
    return {"start_ms":start_ms,"end_ms":end_ms,"starting_equity":capital,"ending_equity":equity,
            "max_realized_drawdown":drawdown,"signals":signals,"skipped":skipped,
            "total":summarize(outcomes),"long":summarize([x for x in outcomes if x["side"]=="LONG"]),
            "short":summarize([x for x in outcomes if x["side"]=="SHORT"]),
            "assumed_round_trip_cost_rate":cost_rate,"horizon_bars":HORIZON,
            "validated_probability":None,"production_accepted":False,
            "limitations":"Single instrument; no funding, bid/ask, liquidation or exchange min size. Candle ambiguity stop first; gap stops use open. Fixed research heuristic, no independent holdout or proof of edge.","outcomes":outcomes}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fast",required=True);p.add_argument("--slow",required=True)
    p.add_argument("--start-ms",type=int,required=True);p.add_argument("--end-ms",type=int,required=True)
    p.add_argument("--cost-rate",type=float,default=.002)
    a=p.parse_args()
    fast,fm=load_verified(a.fast,"15m")
    slow,sm=load_verified(a.slow,"1h")
    if fm["symbol"]!=sm["symbol"]:
        p.error("15m and 1h archives must identify the same symbol")
    if not (fast[0].t+100*FAST<=a.start_ms and slow[0].t+100*SLOW<=a.start_ms
            and a.end_ms<=fast[-1].t+FAST
            and a.end_ms//SLOW*SLOW<=slow[-1].t+SLOW):
        p.error("archives must cover requested range and warmup")
    report=replay(fast,slow,a.start_ms,a.end_ms,cost_rate=a.cost_rate)
    report["archive_identity"]={"symbol":fm["symbol"],"fast_sha256":fm["sha256"],"slow_sha256":sm["sha256"]}
    print(json.dumps(report,allow_nan=False,indent=2))

if __name__=="__main__":main()
