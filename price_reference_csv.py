"""Compare an authorized, operator-supplied chart CSV with exact closed exchange candles.
No scraping, credentials, orders, interpolated prices or cross-market substitution. MIT.
"""
import argparse
import csv
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import re
import time
from market_history import COINS, INTERVALS, download

def utc_ms(value):
    text=str(value).strip()
    if re.fullmatch(r'[0-9]{10}',text): return int(text)*1000
    if re.fullmatch(r'[0-9]{13}',text): return int(text)
    dt=datetime.fromisoformat(text.replace('Z','+00:00'))
    if dt.tzinfo is None or dt.microsecond%1000: raise ValueError('Explicit timezone and millisecond precision required')
    return int(dt.timestamp()*1000)

def reference_price(value):
    try: p=Decimal(str(value).strip())
    except InvalidOperation as e: raise ValueError('Invalid reference close') from e
    if not p.is_finite() or not Decimal('0')<p<=Decimal('1e12'):raise ValueError('Invalid reference close')
    return p

def reconcile(symbol,interval,records,fetch=download,now_ms=None):
    now_ms=int(time.time()*1000) if now_ms is None else now_ms
    if symbol not in [f'HYPERLIQUID:{c}USDC.P' for c in COINS] or interval not in INTERVALS:
        raise ValueError('Exact Hyperliquid perpetual symbol and supported interval required')
    coin=symbol.split(':')[1].removesuffix('USDC.P');step=INTERVALS[interval]
    ref={}
    for row in records:
        t=utc_ms(row['time']);p=reference_price(row['close'])
        if t<=0 or t%step or t+step>now_ms:raise ValueError('Invalid/open candle UTC bucket')
        if t in ref:raise ValueError('Duplicate reference timestamp')
        ref[t]=p
        if len(ref)>500:raise ValueError('At most 500 reference candles')
    if not ref:raise ValueError('Empty reference')
    times=sorted(ref);start=times[0];end=times[-1]+step;count=(end-start)//step
    if count>500:raise ValueError('At most 500 interval span; split larger CSV files')
    rows=fetch(coin,interval,count,end)
    if len(rows)!=count or any(t!=start+(i+1)*step for i,(t,p) in enumerate(rows)):
        raise ValueError('Incomplete exchange comparison window')
    exchange={t-step:reference_price(p) for t,p in rows}
    matches=[]
    for t in times:
        p,a=ref[t],exchange[t]
        diff=p-a
        matches.append({'open_utc':datetime.fromtimestamp(t/1000,timezone.utc).isoformat(),'reference_close':str(p),'exchange_close':str(a),'difference_usd':str(diff),'difference_bps':float(diff/a*10000),'exact_match':diff==0})
    exact=sum(m['exact_match'] for m in matches)
    return {'symbol':symbol,'interval':interval,'reference_source':'operator-supplied CSV (not authenticated by this tool)','compared':len(matches),'exact_matches':exact,'different':len(matches)-exact,'max_abs_difference_bps':max(abs(m['difference_bps']) for m in matches),'rows':matches,'limitations':'Closed-candle comparison, not live last-trade parity. Reference provenance and display precision must be established independently; no prices are changed to force a match.'}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--symbol',required=True);p.add_argument('--interval',required=True,choices=INTERVALS);p.add_argument('--csv',required=True,type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args()
    if a.csv.stat().st_size>1_000_000:p.error('CSV exceeds 1 MB')
    with a.csv.open(encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f)
        if not reader.fieldnames or not {'time','close'}.issubset(reader.fieldnames):p.error('CSV requires time and close columns')
        result=reconcile(a.symbol,a.interval,reader)
    with a.output.open('x',encoding='utf-8') as f:json.dump(result,f,indent=2,allow_nan=False)
    print(f"Compared {result['compared']} closed candles; exact matches {result['exact_matches']}; differences {result['different']}.")
if __name__=='__main__':main()
