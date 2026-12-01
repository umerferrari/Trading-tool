"""Export/verify a bounded frozen candidate and consistent SQLite review snapshot. MIT."""
import argparse
from contextlib import closing
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import sqlite3
import tempfile
import time
from operations import backup
from market_history import COINS,INTERVALS
from prospective_quality import quality
from directional_validation import direction_report
from model_explanation import validate_explanation

ARTIFACTS=('binding.json','report.json','xgboost.json','lightgbm.txt','calibration.json')
FILES=('ledger.sqlite3',)+ARTIFACTS
LIMIT=32_000_000
MAX_ROWS=100000
def bytes_of(path):
    if not path.is_file() or path.is_symlink() or path.stat().st_size>LIMIT:raise ValueError('Missing, symlinked or oversized review file')
    data=path.read_bytes()
    if len(data)>LIMIT:raise ValueError('Oversized review file')
    return data
def sha(data):return hashlib.sha256(data).hexdigest()
def inspect(folder,as_of):
    if type(as_of) is not int or as_of<=0:raise ValueError('Invalid review cutoff')
    content={n:bytes_of(folder/n) for n in FILES}
    binding=json.loads(content['binding.json']);report=json.loads(content['report.json']);model=sha(content['binding.json'])
    coin,interval=binding.get('coin'),binding.get('interval')
    if coin not in COINS or interval not in INTERVALS or binding.get('report_sha256')!=sha(content['report.json']):raise ValueError('Frozen candidate binding mismatch')
    step=INTERVALS[interval];trained=binding.get('trained_through');baseline=binding.get('baseline');threshold=report.get('threshold');cost=report.get('cost_bps')
    numeric=lambda v:type(v) in (int,float) and math.isfinite(v)
    if type(trained) is not int or trained<=0 or trained%step or trained>as_of or not numeric(baseline) or not 0<=baseline<=1 or threshold is not None and (not numeric(threshold) or not .5<threshold<1) or not numeric(cost) or not 0<=cost<=1000:raise ValueError('Invalid frozen policy')
    for name in ('xgboost.json','lightgbm.txt','calibration.json'):
        if report.get('artifacts',{}).get(name)!=sha(content[name]):raise ValueError('Frozen artifact digest mismatch')
    with closing(sqlite3.connect((folder/'ledger.sqlite3').resolve().as_uri()+'?mode=ro&immutable=1',uri=True)) as db:
        if db.execute('PRAGMA integrity_check').fetchall()!=[('ok',)] or db.execute('SELECT coin,interval FROM config WHERE id=1').fetchone()!=(coin,interval):raise ValueError('Ledger integrity or market mismatch')
        count=db.execute('SELECT COUNT(*) FROM predictions').fetchone()[0]
        if count>MAX_ROWS:raise ValueError('Review snapshot exceeds row budget; use a reviewed export procedure')
        rows=db.execute('SELECT closed,target,generated,model,price,p,baseline,threshold,cost,realized FROM predictions ORDER BY closed').fetchall()
        explanations=db.execute('SELECT closed,payload FROM prediction_explanations ORDER BY closed').fetchall()
    timing=[];resolved=[];identities=set()
    for closed,target,generated,mid,price,p,b,t,c,realized in rows:
        if mid!=model or type(closed) is not int or closed<trained or not numeric(price) or price<=0 or not numeric(p) or not 0<=p<=1 or b!=baseline or t!=threshold or c!=cost:
            raise ValueError('Prediction does not match frozen candidate/policy')
        if realized is not None and (not numeric(realized) or realized<=-1):raise ValueError('Invalid realized value')
        identities.add(closed);timing.append((closed,target,generated,realized))
        if realized is not None:resolved.append((p,b,t,c,realized))
    for closed,payload in explanations:
        if closed not in identities or len(payload)>16384 or validate_explanation(json.loads(payload)) is None:raise ValueError('Invalid persisted model explanation')
    coverage=quality(timing,step,as_of)
    return {'schema':1,'as_of_ms':as_of,'market':coin,'interval':interval,'model_id':model,'trained_through_ms':trained,
            'file_sha256':{n:sha(content[n]) for n in FILES},'prediction_count':len(rows),'explanation_count':len(explanations),'coverage':coverage,'directional':direction_report(resolved),
            'automatic_promotion':False,'independent_acceptance':False,
            'limitations':'Self-contained internal consistency review; not signed provenance, independent labels, sustained host uptime, actual fills or established strategy edge. File digests do not prove source truth.'}
def export_review(root,destination,clock=lambda:int(time.time()*1000)):
    root=Path(root);dest=Path(destination)
    if dest.exists() or dest.is_symlink():raise FileExistsError('Review destination exists')
    dest.parent.mkdir(parents=True,exist_ok=True)
    temp=Path(tempfile.mkdtemp(prefix='.review-',dir=dest.parent))
    try:
        backup(root/'ledger.sqlite3',temp/'ledger.sqlite3')
        for name in ARTIFACTS:
            data=bytes_of(root/'candidate'/name)
            (temp/name).write_bytes(data)
        report=inspect(temp,clock())
        # Verify original frozen artifacts did not change during copying.
        if any(sha(bytes_of(root/'candidate'/n))!=report['file_sha256'][n] for n in ARTIFACTS):raise ValueError('Candidate changed during export')
        (temp/'manifest.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n',encoding='utf-8')
        if dest.exists() or dest.is_symlink():raise FileExistsError('Review destination exists')
        temp.rename(dest)
        return report
    except BaseException:
        shutil.rmtree(temp,ignore_errors=True);raise
def verify_review(folder):
    folder=Path(folder)
    if {p.name for p in folder.iterdir()}!=set(FILES)|{'manifest.json'}:raise ValueError('Unexpected review package files')
    manifest=json.loads(bytes_of(folder/'manifest.json'))
    actual=inspect(folder,manifest.get('as_of_ms'))
    if manifest!=actual:raise ValueError('Review manifest mismatch')
    return actual
def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='command',required=True)
    e=sub.add_parser('export');e.add_argument('--root',type=Path,required=True);e.add_argument('--destination',type=Path,required=True)
    v=sub.add_parser('verify');v.add_argument('folder',type=Path)
    a=p.parse_args();os.umask(0o077)
    r=export_review(a.root,a.destination) if a.command=='export' else verify_review(a.folder)
    print(json.dumps(r,allow_nan=False));return 0
if __name__=='__main__':raise SystemExit(main())
