"""Compare an operator-observed TradingView CLOSED candle with Hyperliquid REST.
Read-only, exact symbol and UTC bucket binding; never scrape or assert live parity. MIT.
"""
import argparse
from datetime import datetime, timezone
import json
import math
import time
from market_history import COINS, INTERVALS, download

def compare(symbol, interval, open_ms, observed_close, fetch=download, now_ms=None):
    now_ms = int(time.time()*1000) if now_ms is None else now_ms
    if symbol not in [f'HYPERLIQUID:{c}USDC.P' for c in COINS] or interval not in INTERVALS:
        raise ValueError('Exact Hyperliquid perpetual symbol and supported interval required')
    coin = symbol.split(':')[1].removesuffix('USDC.P')
    step = INTERVALS[interval]
    if type(open_ms) is not int or open_ms<=0 or open_ms%step or open_ms+step>now_ms:
        raise ValueError('Observation must identify a completed UTC candle')
    if not math.isfinite(observed_close) or observed_close<=0:
        raise ValueError('Invalid observed chart close')
    rows = fetch(coin, interval, 1, open_ms+step)
    if len(rows)!=1 or rows[0][0]!=open_ms+step or not math.isfinite(rows[0][1]) or rows[0][1]<=0:
        raise ValueError('No matching exchange candle')
    actual=rows[0][1]
    return {'symbol':symbol,'interval':interval,'open_ms':open_ms,'close_ms':open_ms+step,
            'operator_observed_close':observed_close,'exchange_close':actual,
            'difference_usd':observed_close-actual,'difference_bps':(observed_close/actual-1)*10000,
            'exact_match':observed_close==actual,
            'limitations':'Operator supplied reference; display rounding and data revisions possible. Closed-candle comparison only, not continuous last-trade parity.'}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--symbol',required=True);p.add_argument('--interval',default='1m',choices=INTERVALS);p.add_argument('--open-utc',required=True,help='ISO 8601 UTC candle opening timestamp, with Z');p.add_argument('--close',type=float,required=True);a=p.parse_args()
    t=datetime.fromisoformat(a.open_utc.replace('Z','+00:00'))
    if t.tzinfo is None or t.utcoffset()!=timezone.utc.utcoffset(t):p.error('UTC timestamp required')
    print(json.dumps(compare(a.symbol,a.interval,int(t.timestamp()*1000),a.close),indent=2,allow_nan=False))
if __name__=='__main__':main()
