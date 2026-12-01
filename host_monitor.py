"""Bounded, read-only loopback health observation ledger. Not an uptime guarantee. MIT."""
import argparse
from contextlib import closing
import json
import math
from pathlib import Path
import re
import sqlite3
import time
from urllib.request import build_opener,ProxyHandler,HTTPRedirectHandler
from market_history import COINS,INTERVALS

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def fetch_local(port):
    if type(port) is not int or not 1024<=port<=65535:raise ValueError('Invalid loopback port')
    opener=build_opener(ProxyHandler({}),NoRedirect())
    with opener.open(f'http://127.0.0.1:{port}/desk-state.json',timeout=3) as r:raw=r.read(65537)
    if len(raw)>65536:raise ValueError('Oversized local status')
    return json.loads(raw)

def observe(port=8766,coin='BTC',interval='5m',fetch=fetch_local,clock=lambda:int(time.time()*1000)):
    if coin not in COINS or interval not in INTERVALS:raise ValueError('Invalid market binding')
    try:payload=fetch(port)
    except Exception:payload=None
    now=clock()
    if type(now) is not int or now<=0:raise ValueError('Invalid monitor clock')
    sample={'observed_ms':now,'endpoint_reachable':False,'research_state':'unavailable','paper_state':'unavailable',
            'research_age_ms':None,'paper_age_ms':None,'model_id':None,'current_prediction':False}
    if not isinstance(payload,dict) or payload.get('schema')!=1:return sample
    stamp=payload.get('checked_at_ms')
    if type(stamp) is not int or not 0<=now-stamp<=10000:return sample
    sample['endpoint_reachable']=True
    r=payload.get('research');p=payload.get('backend_paper')
    if isinstance(r,dict) and r.get('schema')==1 and r.get('status')=='shadow research only':
        t=r.get('checked_at_ms');m=r.get('model_id')
        if (r.get('market'),r.get('interval'))!=(coin,interval):sample['research_state']='binding mismatch'
        elif type(t) is int and 0<=now-t<=120000 and isinstance(m,str) and re.fullmatch('[0-9a-f]{64}',m):
            sample.update(research_state='healthy heartbeat',research_age_ms=now-t,model_id=m)
            i=r.get('inference')
            if isinstance(i,dict):
                c,end,g,prob=(i.get(k) for k in ('closed_at_ms','target_close_ms','generated_at_ms','probability_up'))
                step=INTERVALS[interval]
                sample['current_prediction']=all(type(v) is int for v in (c,end,g)) and c>0 and c%step==0 and end==c+step and c<=g<=t<=now<end and type(prob) in (int,float) and math.isfinite(prob) and 0<=prob<=1
    if isinstance(p,dict) and p.get('schema')==1 and p.get('mode')=='backend sampled-mid paper only' and p.get('status')=='available':
        t=p.get('checked_at_ms');sample_at=p.get('sample_at_ms');eq=p.get('equity')
        enabled=p.get('enabled');halted=p.get('halted')
        if type(t) is int and type(sample_at) is int and 0<=now-t<15000 and 0<=t-sample_at<15000 and 0<=now-sample_at<15000 and type(eq) in (int,float) and math.isfinite(eq) and eq>0 and type(enabled) is bool and type(halted) is bool and not(enabled and halted):
            sample.update(paper_state='halted' if halted else 'active paper' if enabled else 'paused paper',paper_age_ms=now-sample_at)
    return sample

class Monitor:
    def __init__(self,path,coin='BTC',interval='5m',period_seconds=30,limit=20000):
        if coin not in COINS or interval not in INTERVALS or type(period_seconds) is not int or not 5<=period_seconds<=300 or type(limit) is not int or not 2<=limit<=100000:
            raise ValueError('Invalid monitor configuration')
        self.path=Path(path);self.path.parent.mkdir(parents=True,exist_ok=True)
        self.coin,self.interval,self.period_ms,self.limit=coin,interval,period_seconds*1000,limit
        with closing(self.connect()) as db,db:
            db.executescript('''CREATE TABLE IF NOT EXISTS config(id INTEGER PRIMARY KEY CHECK(id=1),coin TEXT,interval TEXT,period INTEGER,cap INTEGER,evicted INTEGER);
            CREATE TABLE IF NOT EXISTS observations(observed INTEGER PRIMARY KEY,payload TEXT NOT NULL);''')
            db.execute('INSERT OR IGNORE INTO config VALUES(1,?,?,?,?,0)',(coin,interval,self.period_ms,limit))
            if db.execute('SELECT coin,interval,period,cap FROM config WHERE id=1').fetchone()!=(coin,interval,self.period_ms,limit):raise ValueError('Monitor configuration changed; use new ledger')
    def connect(self):return sqlite3.connect(self.path,timeout=5)
    def append(self,sample):
        # Accept only the monitor's projected fields, never arbitrary raw response data.
        keys={'observed_ms','endpoint_reachable','research_state','paper_state','research_age_ms','paper_age_ms','model_id','current_prediction'}
        if not isinstance(sample,dict) or set(sample)!=keys or type(sample['observed_ms']) is not int or sample['observed_ms']<=0 or type(sample['endpoint_reachable']) is not bool or type(sample['current_prediction']) is not bool or sample['research_state'] not in ('unavailable','binding mismatch','healthy heartbeat') or sample['paper_state'] not in ('unavailable','halted','active paper','paused paper'):
            raise ValueError('Invalid projected monitor sample')
        if any(sample[k] is not None and (type(sample[k]) is not int or sample[k]<0) for k in ('research_age_ms','paper_age_ms')):raise ValueError('Invalid age')
        model=sample['model_id']
        if model is not None and (not isinstance(model,str) or not re.fullmatch('[0-9a-f]{64}',model)):raise ValueError('Invalid model identity')
        if not sample['endpoint_reachable'] and (sample['research_state']!='unavailable' or sample['paper_state']!='unavailable'):raise ValueError('Contradictory endpoint state')
        if (sample['research_state']=='healthy heartbeat')!=(model is not None and sample['research_age_ms'] is not None) or sample['current_prediction'] and sample['research_state']!='healthy heartbeat':raise ValueError('Contradictory research state')
        if (sample['paper_state']!='unavailable')!=(sample['paper_age_ms'] is not None):raise ValueError('Contradictory paper state')
        with closing(self.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            previous=db.execute('SELECT MAX(observed) FROM observations').fetchone()[0]
            if previous is not None and sample['observed_ms']<=previous:raise ValueError('Monitor clock did not advance')
            db.execute('INSERT INTO observations VALUES(?,?)',(sample['observed_ms'],json.dumps(sample,allow_nan=False,sort_keys=True)))
            count=db.execute('SELECT COUNT(*) FROM observations').fetchone()[0];remove=max(0,count-self.limit)
            if remove:
                db.execute('DELETE FROM observations WHERE observed IN (SELECT observed FROM observations ORDER BY observed LIMIT ?)',(remove,))
                db.execute('UPDATE config SET evicted=evicted+? WHERE id=1',(remove,))
    def summary(self,now=None):
        now=int(time.time()*1000) if now is None else now
        with closing(self.connect()) as db:
            evicted=db.execute('SELECT evicted FROM config WHERE id=1').fetchone()[0]
            rows=[json.loads(x[0]) for x in db.execute('SELECT payload FROM observations ORDER BY observed')]
        latest=rows[-1] if rows else None
        gaps=[b['observed_ms']-a['observed_ms'] for a,b in zip(rows,rows[1:])]
        return {'schema':1,'market':self.coin,'interval':self.interval,'sample_period_ms':self.period_ms,'retained_samples':len(rows),'evicted_samples':evicted,
                'first_observed_ms':rows[0]['observed_ms'] if rows else None,'last_observed_ms':latest['observed_ms'] if latest else None,
                'monitor_stale':not latest or not 0<=now-latest['observed_ms']<=2*self.period_ms,
                'reachable_samples':sum(r['endpoint_reachable'] for r in rows),'research_healthy_samples':sum(r['research_state']=='healthy heartbeat' for r in rows),
                'paper_available_samples':sum(r['paper_state']!='unavailable' for r in rows),'current_prediction_samples':sum(r['current_prediction'] for r in rows),
                'gaps_over_two_periods':sum(x>2*self.period_ms for x in gaps),'largest_gap_ms':max(gaps,default=None),'latest':latest,
                'limitations':'Observed retained local samples only. Missing intervals, evictions and monitor downtime are not proof of host availability; no continuous uptime or edge claim.'}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('command',choices=['sample','summary']);p.add_argument('--database',type=Path,default=Path('data/monitor/health.sqlite3'))
    p.add_argument('--port',type=int,default=8766);p.add_argument('--market',choices=COINS,default='BTC');p.add_argument('--interval',choices=INTERVALS,default='5m');p.add_argument('--period-seconds',type=int,default=30);p.add_argument('--limit',type=int,default=20000)
    a=p.parse_args()
    import os
    os.umask(0o077)
    m=Monitor(a.database,a.market,a.interval,a.period_seconds,a.limit)
    if a.command=='sample':m.append(observe(a.port,a.market,a.interval))
    r=m.summary();print(json.dumps(r,allow_nan=False))
    # A sample of an outage is valid evidence, not a failed database write.
    return 0
if __name__=='__main__':raise SystemExit(main())
