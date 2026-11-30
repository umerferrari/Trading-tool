"""Generate historical public-candle candidate report for static Pages; never submits orders. MIT."""
import argparse
import json
import math
import time
from pathlib import Path
from market_history import download, INTERVALS, COINS


def build_report(coin='BTC', interval='5m', now=None, fetch=download, train=None):
    now=int(time.time()*1000 if now is None else now)
    if coin not in COINS or interval not in INTERVALS or now<=0: raise ValueError('Invalid research request')
    step=INTERVALS[interval]; end=now//step*step
    rows=fetch(coin,interval,500,now)
    if len(rows)!=500 or any(t!=end-(499-i)*step or not math.isfinite(p) or p<=0 for i,(t,p) in enumerate(rows)):
        raise ValueError('Incomplete/stale candle history')
    if train is None:
        from advanced import run_research
        train=run_research
    source=f'Hyperliquid public closed candles {coin} {interval} {rows[0][0]}..{end}'
    report,_,_=train([p for _,p in rows],provenance=source)
    return {'schema':1,'status':'historical candidate only','market':coin,'interval':interval,'as_of_ms':end,'collected_at_ms':now,'report':report}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--coin',choices=COINS,default='BTC');a=p.parse_args()
    try: result=build_report(a.coin)
    except Exception as exc:
        # Publish explicit unavailability, never reuse stale report or fabricate numbers.
        result={'schema':1,'status':'unavailable','market':a.coin,'collected_at_ms':int(time.time()*1000)}
        print(f'Research unavailable: {type(exc).__name__}: {exc}')
    a.output.parent.mkdir(parents=True,exist_ok=True)
    tmp=a.output.with_suffix('.tmp');tmp.write_text(json.dumps(result,allow_nan=False,indent=2)+'\n');tmp.replace(a.output)
    print(result['status'])

if __name__=='__main__':main()
