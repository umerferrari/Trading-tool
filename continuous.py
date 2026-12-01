"""Persistent, forward-only public candle shadow research worker. No order path. MIT."""
import argparse
from contextlib import closing
import hashlib
import json
import math
import os
import re
from pathlib import Path
import sqlite3
import time

from market_history import COINS, INTERVALS, download
from directional_validation import direction_report
from prospective_quality import quality
from model_explanation import explain, validate_explanation


def validate_rows(rows, end, step):
    if len(rows)!=500 or any(t!=end-(499-i)*step or not math.isfinite(p) or p<=0 for i,(t,p) in enumerate(rows)):
        raise ValueError('Incomplete or stale public history')


def write_json(path, value):
    path=Path(path); tmp=path.with_suffix('.tmp')
    with tmp.open('w',encoding='utf-8') as out:
        out.write(json.dumps(value,allow_nan=False,indent=2)+'\n');out.flush();os.fsync(out.fileno())
    tmp.replace(path)


class Ledger:
    def __init__(self, path, coin, interval):
        self.path=Path(path); self.path.parent.mkdir(parents=True,exist_ok=True)
        self.coin,self.interval=coin,interval; self.step=INTERVALS[interval]
        with closing(self.connect()) as db, db:
            db.executescript('''CREATE TABLE IF NOT EXISTS config(id INTEGER PRIMARY KEY CHECK(id=1),coin TEXT NOT NULL,interval TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS predictions(closed INTEGER PRIMARY KEY,target INTEGER NOT NULL,generated INTEGER NOT NULL,model TEXT NOT NULL,price REAL NOT NULL,p REAL NOT NULL,baseline REAL NOT NULL,threshold REAL,cost REAL NOT NULL,realized REAL);
            CREATE TABLE IF NOT EXISTS prediction_explanations(closed INTEGER PRIMARY KEY REFERENCES predictions(closed),payload TEXT NOT NULL);
            ''')
            db.execute('INSERT OR IGNORE INTO config VALUES(1,?,?)',(coin,interval))
            if db.execute('SELECT coin,interval FROM config').fetchone()!=(coin,interval): raise ValueError('Ledger market mismatch')
    def connect(self): return sqlite3.connect(self.path,timeout=5)
    def has(self, closed):
        with closing(self.connect()) as db: return db.execute('SELECT 1 FROM predictions WHERE closed=?',(closed,)).fetchone() is not None
    def models(self):
        with closing(self.connect()) as db: return {r[0] for r in db.execute('SELECT DISTINCT model FROM predictions')}
    def record(self, closed, generated, model, price, p, baseline, threshold, cost, explanation=None):
        number=lambda v:type(v) in (int,float) and math.isfinite(v)
        if type(closed) is not int or type(generated) is not int or closed<=0 or closed%self.step or not closed<=generated<closed+self.step or not number(price) or price<=0 or not all(number(x) and 0<=x<=1 for x in (p,baseline)) or (threshold is not None and (not number(threshold) or not .5<threshold<1)) or not number(cost) or not 0<=cost<=1000 or not isinstance(model,str) or not re.fullmatch(r'[0-9a-f]{64}',model):
            raise ValueError('Invalid prospective prediction')
        clean=validate_explanation(explanation)
        if explanation is not None and clean is None:raise ValueError('Invalid model explanation')
        with closing(self.connect()) as db, db:
            db.execute('INSERT INTO predictions VALUES(?,?,?,?,?,?,?,?,?,NULL)',(closed,closed+self.step,generated,model,price,p,baseline,threshold,cost))
            if clean is not None:db.execute('INSERT INTO prediction_explanations VALUES(?,?)',(closed,json.dumps(clean,allow_nan=False)))
    def explanation(self, closed, model):
        with closing(self.connect()) as db:
            row=db.execute('SELECT e.payload FROM prediction_explanations e JOIN predictions p ON p.closed=e.closed WHERE e.closed=? AND p.model=?',(closed,model)).fetchone()
        try:return validate_explanation(json.loads(row[0])) if row else None
        except (ValueError,TypeError):return None
    def resolve(self, rows):
        rows=list(rows)
        if any(type(t) is not int or t<=0 or t%self.step or type(p) not in (int,float) or not math.isfinite(p) or p<=0 for t,p in rows) or any(a[0]>=b[0] for a,b in zip(rows,rows[1:])):raise ValueError('Invalid or unordered outcome history')
        lookup=dict(rows)
        with closing(self.connect()) as db, db:
            for closed,target,price,realized in db.execute('SELECT closed,target,price,realized FROM predictions WHERE closed>=? AND closed<=?',(rows[0][0] if rows else 0,rows[-1][0] if rows else 0)):
                if closed in lookup and lookup[closed]!=price:raise ValueError('Archived candle revised; manual review required')
                if target in lookup and closed in lookup:
                    actual=lookup[target]/price-1
                    if not math.isfinite(actual) or actual<=-1:raise ValueError('Invalid resolved return')
                    if realized is None:db.execute('UPDATE predictions SET realized=? WHERE closed=?',(actual,closed))
                    elif not math.isclose(realized,actual,rel_tol=1e-12,abs_tol=1e-12):raise ValueError('Resolved target revised; manual review required')
    def summary(self, model, as_of=None):
        as_of=int(time.time()*1000) if as_of is None else as_of
        with closing(self.connect()) as db:
            rows=list(db.execute('SELECT p,baseline,threshold,cost,realized FROM predictions WHERE model=? AND realized IS NOT NULL ORDER BY closed',(model,)))
            timing=quality(db.execute('SELECT closed,target,generated,realized FROM predictions WHERE model=? ORDER BY closed',(model,)),self.step,as_of)
            pending=timing['expired_unresolved']+timing['current_pending']
        n=len(rows); brier=base=None; net=0.; trades=0; eq=peak=1.; dd=0.
        if n:
            brier=sum((p-(r>0))**2 for p,b,t,c,r in rows)/n; base=sum((b-(r>0))**2 for p,b,t,c,r in rows)/n
            for p,b,t,c,r in rows:
                direction=0 if t is None else 1 if p>=t else -1 if p<=1-t else 0
                delta=direction*r-abs(direction)*c/10000; trades+=bool(direction); net+=delta; eq+=delta; peak=max(peak,eq); dd=max(dd,(peak-eq)/peak)
        gates={'minimum_200_resolved':n>=200,'minimum_20_trades':trades>=20,'beats_frozen_base_rate':n>0 and brier<base,'positive_net':net>0,'drawdown_under_5pct':dd<=.05,'no_unresolved_targets':pending==0,'no_expired_unresolved_targets':timing['expired_unresolved']==0,'complete_matured_coverage':timing['resolved_coverage']==1}
        # Keep current pending targets separate from missed or expired observations. No promotion decision.
        return {'resolved':n,'unresolved':pending,'quality':timing,'brier':brier,'baseline_brier':base,'trades':trades,'net_fixed_notional':net,'max_drawdown':dd,'review_gates':gates,'directional':direction_report(rows),'automatic_promotion':False,'limitations':'Prospective candle-close labels; assumed cost, fixed-notional research, no actual orders. Missing outcomes remain unresolved.'}


class Worker:
    def __init__(self, root, coin='BTC', interval='5m', fetch=download, clock=lambda:int(time.time()*1000)):
        if coin not in COINS or interval not in INTERVALS: raise ValueError('Unsupported market')
        self.root=Path(root);self.root.mkdir(parents=True,exist_ok=True);self.coin=coin;self.interval=interval;self.step=INTERVALS[interval];self.fetch=fetch;self.clock=clock
        self.ledger=Ledger(self.root/'ledger.sqlite3',coin,interval);self.candidate=self.root/'candidate';self.frozen=None
    def load(self, rows):
        import numpy as np
        import xgboost as xgb
        import lightgbm as lgb
        from advanced import run_research,save_candidate
        from research import examples
        if not self.candidate.exists():
            if self.ledger.models(): raise ValueError('Frozen model missing; refusing to replace it')
            prices=[p for _,p in rows]; report,models,cal=run_research(prices,provenance=f'Hyperliquid {self.coin} {self.interval} through {rows[-1][0]}')
            save_candidate(self.candidate,report,models,cal)
            train=examples(prices)[:report['split']['train'][2]]
            write_json(self.candidate/'binding.json',{'coin':self.coin,'interval':self.interval,'trained_through':rows[-1][0],'baseline':sum(r.label for r in train)/len(train),'report_sha256':hashlib.sha256((self.candidate/'report.json').read_bytes()).hexdigest()})
        report=json.loads((self.candidate/'report.json').read_text());binding=json.loads((self.candidate/'binding.json').read_text())
        if (binding['coin'],binding['interval'])!=(self.coin,self.interval) or binding['trained_through']>rows[-1][0] or not 0<=binding['baseline']<=1 or binding['report_sha256']!=hashlib.sha256((self.candidate/'report.json').read_bytes()).hexdigest(): raise ValueError('Invalid candidate binding')
        for name in ('xgboost.json','lightgbm.txt','calibration.json'):
            if hashlib.sha256((self.candidate/name).read_bytes()).hexdigest()!=report['artifacts'][name]: raise ValueError('Candidate artifact changed')
        model_id=hashlib.sha256((self.candidate/'binding.json').read_bytes()).hexdigest()
        if self.ledger.models()-{model_id}: raise ValueError('Frozen model changed; use a new ledger')
        a=xgb.XGBClassifier(n_jobs=1);a.load_model(self.candidate/'xgboost.json');b=lgb.Booster(model_file=str(self.candidate/'lightgbm.txt'));cal=json.loads((self.candidate/'calibration.json').read_text())
        self.frozen=(model_id,report,binding,a,b,cal)
    def verify_frozen(self):
        model_id,report,_,*_=self.frozen
        if hashlib.sha256((self.candidate/'binding.json').read_bytes()).hexdigest()!=model_id:raise ValueError('Frozen binding changed while running')
        binding=json.loads((self.candidate/'binding.json').read_text())
        if hashlib.sha256((self.candidate/'report.json').read_bytes()).hexdigest()!=binding['report_sha256']:raise ValueError('Frozen report changed while running')
        for name in ('xgboost.json','lightgbm.txt','calibration.json'):
            if hashlib.sha256((self.candidate/name).read_bytes()).hexdigest()!=report['artifacts'][name]:raise ValueError('Frozen artifact changed while running')
    def cycle(self):
        from live_research import latest_features
        from advanced import logit
        import numpy as np
        now=self.clock();end=now//self.step*self.step;rows=self.fetch(self.coin,self.interval,500,now);validate_rows(rows,end,self.step)
        if self.frozen is None:self.load(rows)
        self.verify_frozen()
        self.ledger.resolve(rows)
        mid,report,binding,a,b,cal=self.frozen
        snapshot=None
        if not self.ledger.has(end):
            z=np.asarray([latest_features([p for _,p in rows])]);pa=float(a.predict_proba(z)[0,1]);pb=float(b.predict(z,num_threads=1)[0]);logits=cal['coefficient']*float(logit(np.array([(pa+pb)/2])).ravel()[0])+cal['intercept'];p=1/(1+math.exp(-max(-35,min(35,logits))))
            try:explanation=explain(a,b,z)
            except Exception:explanation=None
            generated=self.clock()
            if generated<end+self.step:
                self.ledger.record(end,generated,mid,rows[-1][1],p,binding['baseline'],report['threshold'],report['cost_bps'],explanation)
                snapshot={'closed_at_ms':end,'target_close_ms':end+self.step,'generated_at_ms':generated,'probability_up':p,'disagreement':abs(pa-pb),'explanation':explanation}
        # Duplicate polls must not erase a still-current prediction; recover from durable record.
        if snapshot is None:
            with closing(self.ledger.connect()) as db:
                row=db.execute('SELECT target,generated,p FROM predictions WHERE closed=? AND model=?',(end,mid)).fetchone()
            if row and self.clock()<row[0]:snapshot={'closed_at_ms':end,'target_close_ms':row[0],'generated_at_ms':row[1],'probability_up':row[2],'explanation':self.ledger.explanation(end,mid)}
        status={'schema':1,'status':'shadow research only','market':self.coin,'interval':self.interval,'checked_at_ms':self.clock(),'model_id':mid,'inference':snapshot,'validation':self.ledger.summary(mid,self.clock())}
        write_json(self.root/'status.json',status);return status
    def attempt(self):
        try:return self.cycle()
        except Exception as exc:
            status={'schema':1,'status':'unavailable','market':self.coin,'interval':self.interval,'checked_at_ms':self.clock(),'error_type':type(exc).__name__,'inference':None}
            write_json(self.root/'status.json',status);return status


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,default=Path('data/continuous'));p.add_argument('--coin',choices=COINS,default='BTC');p.add_argument('--interval',choices=INTERVALS,default='5m');p.add_argument('--once',action='store_true');p.add_argument('--poll-seconds',type=int,default=30);a=p.parse_args()
    if not 10<=a.poll_seconds<=300:p.error('Poll seconds must be 10..300')
    os.umask(0o077);a.root.mkdir(parents=True,exist_ok=True)
    # Linux single-writer lock prevents concurrent service instances.
    import fcntl
    with (a.root/'worker.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        w=Worker(a.root,a.coin,a.interval)
        while True:
            result=w.attempt();print(json.dumps(result,allow_nan=False),flush=True)
            if a.once: return 0 if result['status']!='unavailable' else 1
            time.sleep(a.poll_seconds)

if __name__=='__main__':raise SystemExit(main())
