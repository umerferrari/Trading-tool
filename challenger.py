"""Offline paired frozen-model comparison; never promotes or trades. MIT.

Both candidates must share the exact training-through-holdout price history.
The holdout has already been used; only new appended outcomes are compared.
"""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
import lightgbm as lgb
import xgboost as xgb
from advanced import logit, probability_scores, outcome, read_regular_csv
from research import examples


def load_frozen(directory, prices):
    d=Path(directory);r=json.loads((d/'report.json').read_text())
    n=r['split']['holdout'][1]+2
    if n<240 or n>=len(prices) or hashlib.sha256(np.asarray(prices[:n],dtype='<f8').tobytes()).hexdigest()!=r['data_sha256']:
        raise ValueError('Original price history does not match candidate')
    for name in ('xgboost.json','lightgbm.txt','calibration.json'):
        if hashlib.sha256((d/name).read_bytes()).hexdigest()!=r['artifacts'][name]: raise ValueError('Artifact integrity mismatch')
    a=xgb.XGBClassifier(n_jobs=1);a.load_model(d/'xgboost.json')
    b=lgb.Booster(model_file=str(d/'lightgbm.txt'));c=json.loads((d/'calibration.json').read_text())
    def predict(z):
        raw=(a.predict_proba(z)[:,1]+b.predict(z,num_threads=1))/2
        return 1/(1+np.exp(-np.clip(c['coefficient']*logit(raw).ravel()+c['intercept'],-35,35)))
    return r,n,predict


def compare_probabilities(a,b,y,moves,threshold_a,threshold_b,cost_bps,block=10,replicates=400):
    """Paired block bootstrap of Brier difference (challenger minus champion).
    Illustrative uncertainty, not a formal multiple-testing-adjusted approval.
    """
    a,b,y,moves=map(lambda x:np.asarray(x,float),(a,b,y,moves))
    if a.shape!=b.shape or y.shape!=moves.shape or a.shape!=y.shape or a.ndim!=1 or len(a)<60 or not np.isfinite(moves).all() or not np.isfinite(cost_bps) or not 0<=cost_bps<=1000 or not isinstance(block,int) or not 2<=block<=len(a)//3 or not isinstance(replicates,int) or not 100<=replicates<=5000: raise ValueError('Invalid paired research data')
    sa,sb=probability_scores(a,y),probability_scores(b,y)
    delta=(b-y)**2-(a-y)**2;n=len(delta);rng=np.random.default_rng(19)
    vals=[]
    for _ in range(replicates):
        starts=rng.integers(0,n-block+1,size=(n+block-1)//block)
        idx=(starts[:,None]+np.arange(block)).ravel()[:n];vals.append(float(delta[idx].mean()))
    low,high=np.quantile(vals,[.025,.975]);null={'trades':0,'net_fixed_notional':0.,'max_drawdown':0.,'mean_net_per_sample':0.}
    oa=outcome(a,moves,threshold_a,cost_bps) if threshold_a is not None else null.copy()
    ob=outcome(b,moves,threshold_b,cost_bps) if threshold_b is not None else null.copy()
    gates={'paired_brier_interval_below_zero':bool(high<0),'positive_net':ob['net_fixed_notional']>0,'net_exceeds_champion':ob['net_fixed_notional']>oa['net_fixed_notional'],'at_least_20_round_trips':ob['trades']>=20,'drawdown_under_5pct':ob['max_drawdown']<=.05}
    return {'status':'research comparison / never promotes','samples':n,'champion':{'scores':sa,'outcome':oa},'challenger':{'scores':sb,'outcome':ob},'brier_delta':float(delta.mean()),'illustrative_block_bootstrap_95pct':[float(low),float(high)],'gates':gates,'candidate_for_review':all(gates.values()),'limitations':'Assumed costs, fixed-notional returns, unadjusted bootstrap, no executions. Same original prices do not prove market/time identity; operator must verify provenance. Repeated comparisons require independent validation.'}


def compare_candidates(champion,challenger,prices):
    a,n,pa=load_frozen(champion,prices);b,m,pb=load_frozen(challenger,prices)
    if n!=m or a['data_sha256']!=b['data_sha256'] or a['cost_bps']!=b['cost_bps'] or a['provenance']!=b['provenance']:raise ValueError('Candidates have incomparable source, history or cost assumptions')
    rows=[r for r in examples(prices) if r.index>=n];z=np.asarray([r.features for r in rows])
    if len(rows)<60:raise ValueError('Need at least 60 new labeled observations')
    return compare_probabilities(pa(z),pb(z),[r.label for r in rows],[r.change for r in rows],a['threshold'],b['threshold'],a['cost_bps'])


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--champion',required=True);p.add_argument('--challenger',required=True);p.add_argument('--csv',required=True);a=p.parse_args()
    print(json.dumps(compare_candidates(a.champion,a.challenger,read_regular_csv(a.csv)),indent=2,allow_nan=False))

if __name__=='__main__':main()
