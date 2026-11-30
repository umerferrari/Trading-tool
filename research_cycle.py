"""Repeatable candidate-only research and forward monitoring; never places orders. MIT."""
import argparse
import hashlib
import json
import time
from pathlib import Path
import numpy as np
import lightgbm as lgb
import xgboost as xgb
from advanced import run_research, save_candidate, probability_scores, outcome, logit, read_regular_csv
from research import examples
from market_history import download, COINS, INTERVALS


def forward_check(directory, prices, min_samples=20):
    """Evaluate a frozen candidate only on appended observations, no re-training."""
    d=Path(directory); report=json.loads((d/'report.json').read_text())
    for name in ('xgboost.json','lightgbm.txt','calibration.json'):
        if hashlib.sha256((d/name).read_bytes()).hexdigest()!=report['artifacts'][name]: raise ValueError('Artifact integrity check failed')
    n=report['split']['holdout'][1]+2
    if len(prices)<n+min_samples or hashlib.sha256(np.asarray(prices[:n],dtype='<f8').tobytes()).hexdigest()!=report['data_sha256']:
        raise ValueError('Need identical original history plus sufficient new samples')
    rows=[r for r in examples(prices) if r.index>=n]
    if len(rows)<min_samples: raise ValueError('Insufficient new labeled samples')
    z=np.asarray([r.features for r in rows]); y=[r.label for r in rows]; moves=[r.change for r in rows]
    m=xgb.XGBClassifier(n_jobs=1); m.load_model(d/'xgboost.json'); b=lgb.Booster(model_file=str(d/'lightgbm.txt'))
    raw=(m.predict_proba(z)[:,1]+b.predict(z,num_threads=1))/2
    cal=json.loads((d/'calibration.json').read_text()); logits=cal['coefficient']*logit(raw).ravel()+cal['intercept']; p=1/(1+np.exp(-np.clip(logits,-35,35)))
    scores=probability_scores(p,y); prior=report['scores']['calibrated']['brier']; policy=report['threshold']
    return {'status':'shadow only','scores':scores,'brier_increase':scores['brier']-prior,'drift_alert':scores['brier']-prior>.05,'outcome':outcome(p,moves,policy,report['cost_bps']) if policy is not None else None,'never_promotes':True}


def cycle(root, coin, interval):
    # Fresh public candles, no authentication. Every execution creates a new candidate, never overwrites/promotes.
    rows=download(coin,interval,500); prices=[v for _,v in rows]
    report,models,cal=run_research(prices,provenance=f'Hyperliquid closed {coin} {interval} candles {rows[0][0]}..{rows[-1][0]}')
    directory=Path(root)/f'{coin}-{interval}-{time.time_ns()}'
    return save_candidate(directory,report,models,cal)


def main():
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='cmd',required=True)
    c=s.add_parser('collect-train');c.add_argument('--root',default='data/candidates');c.add_argument('--coin',choices=COINS,default='BTC');c.add_argument('--interval',choices=INTERVALS,default='5m')
    f=s.add_parser('shadow');f.add_argument('--candidate',required=True);f.add_argument('--csv',required=True)
    a=p.parse_args(); r=cycle(a.root,a.coin,a.interval) if a.cmd=='collect-train' else forward_check(a.candidate,read_regular_csv(a.csv));print(json.dumps(r,indent=2,allow_nan=False))

if __name__=='__main__': main()
