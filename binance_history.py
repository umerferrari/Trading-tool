"""Bounded closed Binance futures candle export for reproducible offline replay."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import time
from urllib.parse import urlencode
from urllib.error import HTTPError
from binance_watch import request, REST, SYMBOLS
from binance_structure import Candle, validate

STEPS={"15m":900000,"1h":3600000}
MAX_ROWS=40000

def collect(symbol,interval,start,end,fetch=request,pause=time.sleep,now=None):
    step=STEPS[interval]
    now=int(time.time()*1000) if now is None else now
    if symbol not in SYMBOLS or start<0 or start%step or end%step or end>now or not 60<=(end-start)//step<=MAX_ROWS:
        raise ValueError("invalid bounded closed history window")
    rows=[];cursor=start
    while cursor<end:
        limit=min(1000,(end-cursor)//step)
        url=REST+"/klines?"+urlencode({"symbol":symbol,"interval":interval,"startTime":cursor,"endTime":end-1,"limit":limit})
        data=fetch(url)
        if not isinstance(data,list) or len(data)!=limit:raise ValueError("incomplete history page")
        for i,r in enumerate(data):
            if not isinstance(r,list) or len(r)<7 or type(r[0]) is not int or r[0]!=cursor+i*step or r[6]!=r[0]+step-1:
                raise ValueError("gap, duplicate, or bad close time")
            rows.append(Candle(r[0],*map(float,r[1:6])))
        cursor+=limit*step
        if cursor<end:pause(.5)
    validate(rows,step,end)
    return rows

def save(path,rows,symbol,interval):
    path=Path(path)
    manifest=path.with_suffix(path.suffix+".json")
    if path.exists() or manifest.exists():raise FileExistsError("refuse overwrite")
    with path.open("x",newline="",encoding="utf-8") as f:
        w=csv.writer(f);w.writerow(("t","o","h","l","c","v"))
        for x in rows:w.writerow((x.t,x.o,x.h,x.l,x.c,x.v))
        f.flush();os.fsync(f.fileno())
    m={"source":"Binance USD-M public REST klines","symbol":symbol,"interval":interval,
       "rows":len(rows),"start_ms":rows[0].t,"end_exclusive_ms":rows[-1].t+STEPS[interval],
       "sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"retrieved_ms":int(time.time()*1000)}
    with manifest.open("x",encoding="utf-8") as f:json.dump(m,f,indent=2,allow_nan=False);f.write("\n")
    return m

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--symbol",choices=SYMBOLS,required=True);p.add_argument("--interval",choices=STEPS,required=True)
    p.add_argument("--start-ms",type=int,required=True);p.add_argument("--end-ms",type=int,required=True)
    p.add_argument("--output",required=True);a=p.parse_args()
    os.umask(0o077)
    rows=collect(a.symbol,a.interval,a.start_ms,a.end_ms)
    print(json.dumps(save(a.output,rows,a.symbol,a.interval),indent=2))

if __name__=="__main__":main()
