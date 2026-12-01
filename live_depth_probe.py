"""Bounded read-only prospective depth probe, not a strategy signal or actual fill. MIT."""
import argparse
import hashlib
import json
from pathlib import Path
import time
from roundtrip_replay import capture_books,roundtrip

def write(path,data):
    with path.open('x',encoding='utf-8') as out:json.dump(data,out,indent=2,allow_nan=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output-dir',type=Path,required=True)
    a=p.parse_args();a.output_dir.mkdir(parents=True,exist_ok=False)
    capture=capture_books('BTC',1,500);first=capture['snapshots'][0];t=first['received_at_ms']
    level=first['book']['levels'];mid=(float(level[0][0]['px'])+float(level[1][0]['px']))/2
    end=(t//60000+1)*60000+300000
    events=[{'id':'predeclared-depth-probe-'+direction,'coin':'BTC','direction':direction,'firstSeen':t,'entry':mid} for direction in ('long','short')]
    manifest={'schema':1,'mode':'Predeclared fixed-horizon hypothetical probe on real public depth; not strategy-generated observations',
              'observations':events,'exit_decision_ms':end,'notional_per_independent_probe':250,
              'latency_ms':100,'max_delay_ms':3000,'max_source_age_ms':2500,'fee_bps':5,'no_orders':True}
    write(a.output_dir/'manifest.json',manifest)
    print('Predeclared probe manifest SHA256:',hashlib.sha256((a.output_dir/'manifest.json').read_bytes()).hexdigest(),flush=True)
    error=None;started=time.monotonic()
    try:
        while capture['snapshots'][-1]['received_at_ms']<end+100 and len(capture['snapshots'])<900 and time.monotonic()-started<420:
            time.sleep(.75)
            row=capture_books('BTC',1,500)['snapshots'][0]
            if row['received_at_ms']<=capture['snapshots'][-1]['received_at_ms']:raise ValueError('Receipt clock did not advance')
            capture['snapshots'].append(row)
    except Exception as exc:error=str(exc)
    write(a.output_dir/'capture.json',capture)
    results=[roundtrip(e,capture,250,100,3000,5,max_source_age_ms=2500) for e in events]
    report={'schema':1,'manifest_sha256':hashlib.sha256((a.output_dir/'manifest.json').read_bytes()).hexdigest(),
            'capture_sha256':hashlib.sha256((a.output_dir/'capture.json').read_bytes()).hexdigest(),
            'samples':len(capture['snapshots']),'capture_error':error,'results':results,
            'limitations':'Two independent hypothetical fixed probes, no concurrent order interaction, no funding, edge or live fill claims.'}
    write(a.output_dir/'report.json',report)
    print(json.dumps({'samples':report['samples'],'statuses':[r['status'] for r in results],'capture_error':error}),flush=True)
    return 0 if not error and all(r['status']=='HYPOTHETICAL FULL SNAPSHOT ROUND TRIP' for r in results) else 1
if __name__=='__main__':raise SystemExit(main())
