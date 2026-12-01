"""Compare an authorized, operator-supplied chart CSV with exact closed exchange candles.
No scraping, credentials, orders, interpolated prices or cross-market substitution. MIT.
"""
import argparse
import csv
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, localcontext
import json
import hashlib
from pathlib import Path
import re
import time
from market_history import COINS, INTERVALS, download_exact

def utc_ms(value):
    text=str(value).strip()
    if re.fullmatch(r'[0-9]{10}',text): return int(text)*1000
    if re.fullmatch(r'[0-9]{13}',text): return int(text)
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d{1,3})?)?(?:Z|[+-]\d{2}:\d{2})',text):raise ValueError('Explicit timezone and millisecond precision required')
    if text[-1]!='Z' and (int(text[-5:-3])>23 or int(text[-2:])>59):raise ValueError('Invalid timezone offset')
    dt=datetime.fromisoformat(text.replace('Z','+00:00'))
    delta=dt.astimezone(timezone.utc)-datetime(1970,1,1,tzinfo=timezone.utc)
    return delta.days*86400000+delta.seconds*1000+delta.microseconds//1000

def reference_price(value):
    text=format(value,'f') if isinstance(value,Decimal) and value.is_finite() else str(value).strip()
    if not re.fullmatch(r'\d{1,20}(?:\.\d{1,18})?',text):raise ValueError('Invalid decimal close')
    try: p=Decimal(text)
    except InvalidOperation as e: raise ValueError('Invalid reference close') from e
    if not p.is_finite() or not Decimal('0')<p<=Decimal('1e12'):raise ValueError('Invalid reference close')
    return p

def reconcile(symbol,interval,records,fetch=download_exact,now_ms=None):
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
        with localcontext() as ctx:
            ctx.prec=64;diff=p-a;bps=float(diff/a*10000)
        matches.append({'open_utc':datetime.fromtimestamp(t/1000,timezone.utc).isoformat(),'reference_close':str(p),'exchange_close':str(a),'difference_usd':str(diff),'difference_bps':bps,'exact_match':p==a})
    exact=sum(m['exact_match'] for m in matches)
    return {'schema':1,'symbol':symbol,'interval':interval,'compared_at_ms':now_ms,'reference_source':'operator-supplied CSV (not authenticated by this tool)','compared':len(matches),'exact_matches':exact,'different':len(matches)-exact,'max_abs_difference_bps':max(abs(m['difference_bps']) for m in matches),'rows':matches,'limitations':'Closed-candle comparison, not live last-trade parity. Reference provenance and display precision must be established independently; no prices are changed to force a match.'}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--symbol',required=True);p.add_argument('--interval',required=True,choices=INTERVALS);p.add_argument('--csv',required=True,type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args()
    if a.csv.stat().st_size>1_000_000:p.error('CSV exceeds 1 MB')
    raw=a.csv.read_bytes()
    if len(raw)>1_000_000:p.error('CSV exceeds 1 MB')
    import io
    reader=csv.reader(io.StringIO(raw.decode('utf-8-sig'),newline=''),strict=True)
    header=next(reader,[])
    names=[n.strip().lower() for n in header]
    if len(set(names))!=len(names) or not {'time','close'}.issubset(names):p.error('CSV requires unique time and close columns')
    records=[]
    for row in reader:
        if not row or not any(x.strip() for x in row):continue
        if len(row)!=len(names):p.error('Malformed CSV row')
        records.append(dict(zip(names,row)))
        if len(records)>500:p.error('At most 500 rows')
    result=reconcile(a.symbol,a.interval,records)
    result['reference_csv_sha256']=hashlib.sha256(raw).hexdigest()
    with a.output.open('x',encoding='utf-8') as f:json.dump(result,f,indent=2,allow_nan=False)
    print(f"Compared {result['compared']} closed candles; exact matches {result['exact_matches']}; differences {result['different']}.")
if __name__=='__main__':main()
