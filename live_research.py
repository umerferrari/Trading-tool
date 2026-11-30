"""Read-only research snapshot from closed public candles, not an execution service. MIT."""
import argparse
import json
import math
import statistics
import time
from pathlib import Path
import numpy as np
from advanced import run_research, save_candidate, logit
from market_history import COINS, INTERVALS, download


def latest_features(prices):
    if len(prices)<21 or any(not math.isfinite(x) or x<=0 for x in prices[-21:]):
        raise ValueError('Need 21 finite positive prices')
    p=prices[-21:]
    r=[math.log(b/a) for a,b in zip(p,p[1:])]
    return (math.log(p[-1]/p[-6]),math.log(p[-1]/p[0]),statistics.stdev(r),r[-1])


def snapshot(rows, coin, interval, now):
    """Train/calibrate on chronological blocks; compute a next-sample estimate, not a signal."""
    if coin not in COINS or interval not in INTERVALS or not math.isfinite(now):raise ValueError('Invalid market or time')
    step=INTERVALS[interval];end=int(now)//step*step
    if len(rows)<261 or rows[-1][0]!=end or any(t%step or not math.isfinite(p) or p<=0 for t,p in rows) or any(b[0]-a[0]!=step for a,b in zip(rows,rows[1:])):raise ValueError('Incomplete/stale candle history')
    prices=[p for _,p in rows];report,models,cal=run_research(prices,provenance=f'public candle research {coin} {interval} {rows[0][0]}..{end}')
    z=np.asarray([latest_features(prices)])
    a=float(models[0].predict_proba(z)[0,1]);b=float(models[1].booster_.predict(z,num_threads=1)[0]);p=float(cal.predict_proba(logit(np.array([(a+b)/2]))) [0,1])
    inference={'status':'unapproved research estimate; never executes','market':coin,'interval':interval,'closed_at_ms':end,'target_close_ms':end+step,'generated_at_ms':int(now),'probability_up':p,'raw_xgboost':a,'raw_lightgbm':b,'disagreement':abs(a-b),'data_sha256':report['data_sha256'],'research_gates_passed':report['gates_passed'],'limitations':'Candidate trained in this run; holdout outcomes are known, next target is unknown. No proven edge, no fill modeling or trading approval. Expires at target close.'}
    return inference,report,models,cal


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--coin',choices=COINS,default='BTC');p.add_argument('--interval',choices=INTERVALS,default='5m');p.add_argument('--candidate-dir',required=True,type=Path);a=p.parse_args()
    now=time.time()*1000;rows=download(a.coin,a.interval,500,now);inference,report,models,cal=snapshot(rows,a.coin,a.interval,now)
    if time.time()*1000>=inference['target_close_ms']:raise RuntimeError('Research snapshot expired during collection/training; retry next interval')
    inference['generated_at_ms']=int(time.time()*1000)
    save_candidate(a.candidate_dir,report,models,cal)
    (a.candidate_dir/'inference.json').write_text(json.dumps(inference,indent=2,allow_nan=False)+'\n');print(json.dumps(inference,indent=2,allow_nan=False))

if __name__=='__main__':main()
