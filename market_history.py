"""Read-only Hyperliquid candle history collector, no authentication required.
SPDX-License-Identifier: MIT
"""
import argparse
import csv
import json
import math
import time
from pathlib import Path
from urllib.request import Request, urlopen

URL = 'https://api.hyperliquid.xyz/info'
INTERVALS = {'1m':60000, '5m':300000, '15m':900000, '1h':3600000, '4h':14400000, '1d':86400000}
COINS = ('BTC','ETH','SOL','HYPE','AVAX')


def validate(rows, coin, interval, start, end):
    step = INTERVALS[interval]
    if not isinstance(rows, list): raise ValueError('Expected candle list')
    result = {}
    for row in rows:
        if row['s'] != coin or row['i'] != interval: raise ValueError('Unexpected market or interval')
        t, close = int(row['t']), int(row['T'])
        if t % step or close != t+step-1: raise ValueError('Invalid candle boundaries')
        if t < start or close >= end: continue
        p = tuple(float(row[k]) for k in ('o','h','l','c','v'))
        o,h,l,c,v = p
        if not all(math.isfinite(x) for x in p) or min(o,h,l,c)<=0 or v<0 or h<max(o,l,c) or l>min(o,h,c):
            raise ValueError('Invalid candle values')
        if t in result and result[t] != p: raise ValueError('Conflicting duplicate candle')
        result[t] = p
    ordered = sorted(result.items())
    if not ordered or any(b[0]-a[0] != step for a,b in zip(ordered,ordered[1:])):
        raise ValueError('No complete contiguous history; refusing to interpolate gaps')
    if ordered[0][0] != start or ordered[-1][0]+step != end:
        raise ValueError('Incomplete requested history')
    return [(t+step,c) for t,(_,_,_,c,_) in ordered]


def download(coin, interval, count, now=None):
    if coin not in COINS or interval not in INTERVALS or not 1<=count<=500:
        raise ValueError('Unsupported market, interval or count (1..500)')
    step = INTERVALS[interval]
    end = int(time.time()*1000 if now is None else now)//step*step
    start = end-count*step
    payload = {'type':'candleSnapshot','req':{'coin':coin,'interval':interval,'startTime':start,'endTime':end-1}}
    req = Request(URL, data=json.dumps(payload).encode(), headers={'Content-Type':'application/json'}, method='POST')
    with urlopen(req, timeout=15) as response:
        raw=response.read(2_000_001)
    if len(raw)>2_000_000: raise ValueError('Oversized response')
    return validate(json.loads(raw),coin,interval,start,end)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--coin',choices=COINS,default='BTC')
    p.add_argument('--interval',choices=INTERVALS,default='5m')
    p.add_argument('--count',type=int,default=500)
    p.add_argument('--output',required=True,type=Path)
    a=p.parse_args()
    rows=download(a.coin,a.interval,a.count)
    # Exclusive creation prevents overwriting earlier data.
    with a.output.open('x',newline='',encoding='utf-8') as f:
        writer=csv.writer(f); writer.writerow(['timestamp','price']); writer.writerows(rows)
    print(f'Exported {len(rows)} closed {a.coin} {a.interval} candles; timestamps are close times in epoch ms.')


if __name__=='__main__': main()
