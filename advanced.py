"""Offline quantitative research. No wallet, network or exchange-order interface.
SPDX-License-Identifier: MIT
"""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from sklearn.linear_model import LogisticRegression
from xgboost import XGBClassifier
from lightgbm import LGBMClassifier
from research import examples


def probability_scores(p, y):
    p, y = np.asarray(p, float), np.asarray(y, float)
    if p.shape != y.shape or p.ndim != 1 or not len(p) or not np.isfinite(p).all() or not np.isin(y,[0,1]).all() or np.any((p<0)|(p>1)):
        raise ValueError('Invalid probabilities or labels')
    q = np.clip(p, 1e-8, 1-1e-8)
    bins = np.minimum((p*10).astype(int),9)
    ece = sum(np.mean(bins==b)*abs(p[bins==b].mean()-y[bins==b].mean()) for b in range(10) if np.any(bins==b))
    return {'brier':float(np.mean((p-y)**2)), 'log_loss':float(-np.mean(y*np.log(q)+(1-y)*np.log1p(-q))), 'ece':float(ece), 'n':len(p)}


def split_rows(rows):
    n=len(rows)
    if n<240: raise ValueError('Need at least 240 labeled examples; collect more contiguous history')
    a,b,c=int(n*.5),int(n*.65),int(n*.8)
    return rows[:a-1], rows[a:b-1], rows[b:c-1], rows[c:]


def arrays(rows):
    return np.asarray([r.features for r in rows]),np.asarray([r.label for r in rows]),np.asarray([r.change for r in rows])


def outcome(p, moves, threshold, cost_bps):
    if not .5<threshold<1 or not math.isfinite(cost_bps) or not 0<=cost_bps<=1000: raise ValueError('Invalid policy')
    p=np.asarray(p,float); moves=np.asarray(moves,float)
    if p.shape!=moves.shape or not len(p) or not np.isfinite(p).all() or not np.isfinite(moves).all() or np.any((p<0)|(p>1)): raise ValueError('Invalid sample')
    direction=np.where(p>=threshold,1,np.where(p<=1-threshold,-1,0))
    net=direction*moves-np.abs(direction)*cost_bps/10000
    equity=np.r_[1.,1+np.cumsum(net)]; peak=np.maximum.accumulate(equity)
    return {'trades':int(np.count_nonzero(direction)),'net_fixed_notional':float(net.sum()),'max_drawdown':float(np.max((peak-equity)/peak)),'mean_net_per_sample':float(net.mean())}


def logit(p):
    p=np.clip(p,1e-6,1-1e-6)
    return np.log(p/(1-p)).reshape(-1,1)


def run_research(prices, cost_bps=12., provenance='unverified user data'):
    """Train, calibrate, tune on distinct chronological blocks, then score locked holdout.
    Candidate only. Fixed-notional one-step research, not execution backtest.
    """
    if not math.isfinite(cost_bps) or not 0<=cost_bps<=1000: raise ValueError('Invalid cost')
    train,cal,val,test=split_rows(examples(prices))
    x,y,_=arrays(train); xc,yc,_=arrays(cal); xv,yv,rv=arrays(val); xt,yt,rt=arrays(test)
    if len(set(y))<2 or len(set(yc))<2: raise ValueError('Training and calibration each need two classes')
    models=[XGBClassifier(n_estimators=48,max_depth=3,learning_rate=.06,n_jobs=1,random_state=19,verbosity=0),LGBMClassifier(n_estimators=48,num_leaves=7,learning_rate=.06,n_jobs=1,random_state=19,verbosity=-1)]
    for model in models: model.fit(x,y)
    # LightGBM sklearn wrapper emits feature-name warnings on arrays; native booster is equivalent.
    def votes(z): return np.column_stack([models[0].predict_proba(z)[:,1],models[1].booster_.predict(z)])
    def raw(z): return votes(z).mean(axis=1)
    calibrator=LogisticRegression(C=1.,random_state=19).fit(logit(raw(xc)),yc)
    def predict(z): return calibrator.predict_proba(logit(raw(z)))[:,1]
    pv,pt=predict(xv),predict(xt)
    grid=[(t,outcome(pv,rv,t,cost_bps)) for t in (.55,.60,.65,.70,.75)]
    eligible=[(t,m) for t,m in grid if m['trades']>=5 and m['net_fixed_notional']>0]
    # Abstention is a valid outcome; never select a losing policy just to create trades.
    threshold=max(eligible,key=lambda a:a[1]['net_fixed_notional'])[0] if eligible else None
    selected=outcome(pt,rt,threshold,cost_bps) if threshold is not None else {'trades':0,'net_fixed_notional':0.,'max_drawdown':0.,'mean_net_per_sample':0.}
    base=probability_scores(np.full(len(yt),float(y.mean())),yt)
    calibrated=probability_scores(pt,yt); uncalibrated=probability_scores(raw(xt),yt)
    gates={'positive_net':selected['net_fixed_notional']>0,'beats_base_brier':calibrated['brier']<base['brier'],'minimum_holdout_trades':selected['trades']>=20,'drawdown_under_5pct':selected['max_drawdown']<=.05}
    report={'status':'candidate only / no automatic promotion','provenance':provenance,'data_sha256':hashlib.sha256(np.asarray(prices,dtype='<f8').tobytes()).hexdigest(),'models':['XGBoost','LightGBM'],'split':{k:[a[0].index,a[-1].index,len(a)] for k,a in zip(('train','calibration','validation','holdout'),(train,cal,val,test))},'cost_bps':cost_bps,'validation_grid':[{ 'threshold':t,**m} for t,m in grid],'threshold':threshold,'holdout':selected,'scores':{'calibrated':calibrated,'raw':uncalibrated,'base_rate':base},'model_disagreement_mean':float(np.mean(np.abs(np.diff(votes(xt),axis=1)))),'research_gates':gates,'gates_passed':all(gates.values()),'limitations':'Single chronological holdout; repeated experimentation invalidates independence. Assumed cost, no funding, queue, latency or actual orders. Research gates are illustrative, not trading approval.'}
    return report,models,calibrator


def save_candidate(directory, report, models, calibrator):
    directory=Path(directory); directory.mkdir(parents=True,exist_ok=False)
    models[0].save_model(directory/'xgboost.json')
    models[1].booster_.save_model(str(directory/'lightgbm.txt'))
    (directory/'calibration.json').write_text(json.dumps({'coefficient':float(calibrator.coef_[0,0]),'intercept':float(calibrator.intercept_[0])},allow_nan=False))
    report={**report,'artifacts':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in directory.iterdir()}}
    (directory/'report.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    return report


def optimize_portfolio(returns, cap=.4, gross=.8):
    """Long-only minimum variance research allocation, remainder in simulated cash."""
    x=np.asarray(returns,float)
    if x.ndim!=2 or x.shape[0]<30 or x.shape[1]<2 or not np.isfinite(x).all() or np.any(x<=-1) or not 0<cap<=1 or not 0<gross<=1 or gross>cap*x.shape[1]+1e-10: raise ValueError('Invalid portfolio constraints or returns')
    c=np.cov(x,rowvar=False); c=.8*c+.2*np.diag(np.diag(c))+np.eye(x.shape[1])*1e-12
    scale=max(float(np.max(np.diag(c))),1e-12); c=c/scale
    r=minimize(lambda w:float(w@c@w),np.full(x.shape[1],gross/x.shape[1]),jac=lambda w:2*c@w,method='SLSQP',bounds=[(0,cap)]*x.shape[1],constraints=[{'type':'eq','fun':lambda w:w.sum()-gross}],options={'ftol':1e-12,'maxiter':300})
    w=r.x
    if not r.success or abs(w.sum()-gross)>1e-7 or np.any(w< -1e-8) or np.any(w>cap+1e-8): raise RuntimeError('No feasible allocation')
    historical=x@w; losses=-historical; var=float(np.quantile(losses,.95)); tail=losses[losses>=var]
    return {'weights':w.tolist(),'cash':float(1-w.sum()),'historical_volatility':float(historical.std(ddof=1)),'historical_var_95_loss':var,'historical_expected_shortfall_95_loss':float(tail.mean()),'uniform_20pct_down_scenario':float(-.2*w.sum()),'limitations':'In-sample minimum variance and historical stress estimates; not a forecast or recommendation.'}


def read_regular_csv(path):
    """Strict fixed-interval epoch samples; no silently imputed data."""
    with open(path,newline='',encoding='utf-8') as f:
        rows=[(float(r['timestamp']),float(r['price'])) for r in csv.DictReader(f)]
    if len(rows)<2 or any(not math.isfinite(t) or not math.isfinite(p) or p<=0 for t,p in rows): raise ValueError('Invalid samples')
    step=rows[1][0]-rows[0][0]
    if step<=0 or any(b[0]-a[0]!=step for a,b in zip(rows,rows[1:])): raise ValueError('Samples must be strictly increasing at a fixed interval')
    return [p for _,p in rows]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--csv',required=True);p.add_argument('--cost-bps',type=float,default=12);p.add_argument('--candidate-dir',required=True);a=p.parse_args()
    prices=read_regular_csv(a.csv);report,models,cal=run_research(prices,a.cost_bps);report=save_candidate(a.candidate_dir,report,models,cal);print(json.dumps(report,indent=2,allow_nan=False))


if __name__=='__main__': main()
