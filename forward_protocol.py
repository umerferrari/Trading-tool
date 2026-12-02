"""Pre-register a bounded, frozen prospective review window; never promote models. MIT."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import time
from market_history import INTERVALS
from prospective_review import verify_review,ARTIFACTS,bytes_of
from directional_validation import direction_report

DAYS=7
MIN_COVERAGE=.95
DAY_MS=86400000
MAX_WINDOWS=10080

def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def valid_sha(value):
    return isinstance(value,str) and re.fullmatch('[0-9a-f]{40}',value)

def register(review,source_sha,now):
    if not valid_sha(source_sha) or type(now) is not int or now<=0 or not 0<=now-review['as_of_ms']<=600000:
        raise ValueError('Require recent frozen review and exact source commit')
    step=INTERVALS[review['interval']]
    start=(now//step+1)*step
    count=DAYS*DAY_MS//step
    if count<200 or count>MAX_WINDOWS:
        raise ValueError('Unsupported window count for fixed review protocol')
    return {'schema':1,'registered_ms':now,'source_sha':source_sha,'model_id':review['model_id'],'market':review['market'],'interval':review['interval'],
            'artifact_sha256':{n:review['file_sha256'][n] for n in ARTIFACTS},'start_closed_ms':start,'end_exclusive_ms':start+count*step,
            'expected_windows':count,'minimum_resolved_coverage':MIN_COVERAGE,'minimum_trades_per_direction':100,
            'automatic_promotion':False,'independent_acceptance':False}

def evaluate(plan,review,rows,now):
    if plan.get('schema')!=1 or not valid_sha(plan.get('source_sha')) or plan.get('minimum_resolved_coverage')!=MIN_COVERAGE or plan.get('minimum_trades_per_direction')!=100 or plan.get('automatic_promotion') is not False or plan.get('independent_acceptance') is not False:
        raise ValueError('Invalid registered protocol')
    step=INTERVALS[plan['interval']]
    start,end,registered=map(plan.get,('start_closed_ms','end_exclusive_ms','registered_ms'))
    expected=DAYS*DAY_MS//step
    if any(type(v) is not int for v in (start,end,registered,now)) or registered<=0 or start!=(registered//step+1)*step or end!=start+expected*step or plan['expected_windows']!=expected or not 200<=expected<=MAX_WINDOWS:
        raise ValueError('Invalid fixed forward window')
    if any(plan[k]!=review[k] for k in ('model_id','market','interval')) or plan['artifact_sha256']!={n:review['file_sha256'][n] for n in ARTIFACTS}:
        raise ValueError('Frozen model or market changed')
    cutoff=review['as_of_ms']
    if type(cutoff) is not int or cutoff>now or cutoff<registered:raise ValueError('Invalid review cutoff')
    resolved=[];seen=set();prior=start-1
    for closed,target,generated,p,b,t,c,r in rows:
        if type(closed) is not int or not start<=closed<end or closed%step or closed<=prior or target!=closed+step or not closed<=generated<target or generated>cutoff:
            raise ValueError('Invalid forward ledger timestamp')
        prior=closed;seen.add(closed)
        if r is not None:
            if target>cutoff:raise ValueError('Unmatured label')
            resolved.append((p,b,t,c,r))
    matured=min(expected,max(0,(cutoff-start)//step))
    coverage=len(resolved)/expected
    directional=direction_report(resolved,max_rows=expected)
    complete=cutoff>=end
    failures=[]
    if not complete:failures.append('window-not-mature')
    if coverage<MIN_COVERAGE:failures.append('resolved-coverage')
    for side in ('long','short'):
        if not directional[side]['research_review_gate']:failures.append(side+'-research-gate')
    return {'schema':1,'plan_sha256':digest(plan),'source_sha':plan['source_sha'],'model_id':plan['model_id'],'as_of_ms':cutoff,
            'expected_windows':expected,'matured_windows':matured,'recorded_windows':len(seen),'resolved_windows':len(resolved),'resolved_coverage':coverage,
            'directional':directional,'window_complete':complete,'internal_review_gate_pass':not failures,'failures':failures,
            'independent_acceptance':False,'continuous_uptime_validated':False,'automatic_promotion':False,
            'limitations':'Fixed forward window, internal candle-close estimates with assumed costs. Does not establish fills, independent label provenance, host uptime or strategy edge. Register once before the window; retain failed results.'}

def save(path,obj):
    with Path(path).open('x',encoding='utf-8') as f:json.dump(obj,f,indent=2,allow_nan=False);f.write('\n')

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='command',required=True)
    a=sub.add_parser('register');a.add_argument('review',type=Path);a.add_argument('plan',type=Path);a.add_argument('--source-sha',required=True)
    b=sub.add_parser('evaluate');b.add_argument('plan',type=Path);b.add_argument('review',type=Path);b.add_argument('output',type=Path)
    args=p.parse_args();os.umask(0o077);now=int(time.time()*1000)
    review=verify_review(args.review)
    if args.command=='register':
        result=register(review,args.source_sha,now);save(args.plan,result);code=0
    else:
        plan=json.loads(bytes_of(args.plan))
        with closing(sqlite3.connect((args.review/'ledger.sqlite3').resolve().as_uri()+'?mode=ro&immutable=1',uri=True)) as db:
            rows=db.execute('SELECT closed,target,generated,p,baseline,threshold,cost,realized FROM predictions WHERE closed>=? AND closed<? ORDER BY closed',(plan['start_closed_ms'],plan['end_exclusive_ms'])).fetchall()
        result=evaluate(plan,review,rows,now);save(args.output,result);code=0 if result['internal_review_gate_pass'] else 1
    print(json.dumps(result,allow_nan=False));return code
if __name__=='__main__':raise SystemExit(main())
