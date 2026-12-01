"""Bounded offline directional snapshot replay; no exchange orders. MIT."""
import argparse
import json
import math
import time
from urllib.request import Request,urlopen
from pathlib import Path
from book_replay import Book, replay_order
from market_history import COINS, URL

LIMITATIONS = ('Hypothetical sampled-depth replay only; receipt clock uncalibrated; '
               'no funding, liquidation, own impact, queue, stop/target ordering or actual fills.')

def positive(v):
    if isinstance(v,bool) or not isinstance(v,(str,int,float)):raise ValueError('Invalid number')
    n=float(v)
    if not math.isfinite(n) or n<=0:raise ValueError('Invalid number')
    return n

def parse_capture(data,coin):
    if not isinstance(data,dict) or data.get('schema')!=1 or data.get('market')!=coin or data.get('source')!='Hyperliquid public l2Book REST':
        raise ValueError('Expected market-bound public depth capture')
    rows=data.get('snapshots')
    if not isinstance(rows,list) or not 1<=len(rows)<=3600:raise ValueError('Invalid capture size')
    books=[]
    for row in rows:
        raw=row['book'];t=raw['time'];received=row['received_at_ms']
        if raw.get('coin')!=coin or type(t) is not int or type(received) is not int or t<=0 or received<=0 or not -1000<=received-t<=20000:
            raise ValueError('Wrong market or unusable clock')
        levels=raw['levels']
        if not isinstance(levels,list) or len(levels)!=2 or any(not isinstance(s,list) or not 1<=len(s)<=100 for s in levels):
            raise ValueError('Invalid depth')
        books.append(Book(received,*(tuple((positive(x['px']),positive(x['sz'])) for x in side) for side in levels)))
    if any(b.ts<=a.ts for a,b in zip(books,books[1:])):raise ValueError('Receipt times not strictly ordered')
    return books

def observation(journal,key):
    runs=journal.get('runs')
    if not isinstance(runs,list) or len(runs)>21:raise ValueError('Invalid journal')
    found=[]
    for r in runs:
        events=r.get('observations',r.get('events',[]))
        if not isinstance(events,list) or len(events)>250:raise ValueError('Invalid observations')
        found.extend(e for e in events if isinstance(e,dict) and e.get('event')=='DETECTED' and e.get('id')==key)
    if not found:raise ValueError('Observation not retained')
    fields=('id','coin','direction','firstSeen','entry','stop','target')
    first={k:found[0].get(k) for k in fields}
    if any({k:x.get(k) for k in fields}!=first for x in found):raise ValueError('Conflicting observation')
    return first

def roundtrip(event,capture,notional=250.,latency_ms=100,max_delay_ms=1000,fee_bps=5.,exit_policy='horizon',max_gap_ms=2000,max_source_age_ms=2000):
    coin,direction,t=event.get('coin'),event.get('direction'),event.get('firstSeen')
    if coin not in COINS or direction not in ('long','short') or type(t) is not int or not 0<t<8_640_000_000_000_000:
        raise ValueError('Invalid directional observation')
    if type(latency_ms) is not int or type(max_delay_ms) is not int or not 0<=latency_ms<=max_delay_ms<=10000:
        raise ValueError('Invalid latency')
    if isinstance(fee_bps,bool) or not isinstance(fee_bps,(int,float)) or not math.isfinite(fee_bps) or not 0<=fee_bps<=1000:
        raise ValueError('Invalid fee')
    notional=positive(notional);quantity=notional/positive(event.get('entry'))
    if notional>100000 or not 1e-12<=quantity<=1e12:raise ValueError('Invalid quantity')
    end=(t//60000+1)*60000+300000
    if type(max_source_age_ms) is not int or not 250<=max_source_age_ms<=10000:raise ValueError('Invalid source age limit')
    if exit_policy not in ('horizon','observed-thresholds') or type(max_gap_ms) is not int or not 250<=max_gap_ms<=10000:raise ValueError('Invalid exit policy or sampling gap')
    stop=target=None
    if exit_policy=='observed-thresholds':
        ref=positive(event.get('entry'));stop=positive(event.get('stop'));target=positive(event.get('target'))
        if not (stop<ref<target if direction=='long' else target<ref<stop):raise ValueError('Invalid frozen directional thresholds')
    books=parse_capture(capture,coin)
    ages={r['received_at_ms']:r['received_at_ms']-r['book']['time'] for r in capture['snapshots']}
    result={'schema':1,'mode':'hypothetical snapshot round-trip only','observation_id':event.get('id'),'market':coin,
            'direction':direction,'entry_decision_ms':t,'exit_decision_ms':end,'quantity':quantity,
            'reference_notional_usd':notional,'fee_bps_per_side':fee_bps,'latency_ms':latency_ms,
            'max_snapshot_delay_ms':max_delay_ms,'exit_policy':exit_policy,'max_gap_ms':max_gap_ms if exit_policy=='observed-thresholds' else None,'exit_reason':None,'trigger_snapshot_ts':None,'entry':None,'exit':None,'net_pnl_usd':None,'net_return':None,
            'limitations':LIMITATIONS,'source_provenance':'Operator-provided capture, not independently authenticated','max_source_age_ms':max_source_age_ms,'funding_excluded':True,'funding_boundary_crossed':None}
    entry=replay_order(books,t,'buy' if direction=='long' else 'sell',quantity,latency_ms,max_delay_ms,fee_bps)
    result['entry']=entry
    if entry['status']!='filled':return {**result,'status':'UNRESOLVED ENTRY / missing or partial depth'}
    if ages[entry['snapshot_ts']]>max_source_age_ms:return {**result,'status':'UNRESOLVED ENTRY / stale source snapshot'}
    exit_side='sell' if direction=='long' else 'buy';decision=end;trigger=None;reason='fixed horizon';eligible=books
    if exit_policy=='observed-thresholds':
        result['limitations']='Sampled observed threshold order only, not intrainterval order; no funding, liquidation, own impact, queue or actual fills.'
        result['frozen_stop']=stop;result['frozen_target']=target
        previous=entry['snapshot_ts']
        if ages[previous]>min(max_gap_ms,max_source_age_ms):return {**result,'status':'UNRESOLVED ENTRY / stale source snapshot'}
        observed=False
        for book in books:
            if book.ts<=previous:continue
            if book.ts-previous>max_gap_ms or ages[book.ts]>min(max_gap_ms,max_source_age_ms):
                return {**result,'status':'UNRESOLVED THRESHOLD ORDER / missing or stale depth coverage','coverage_break_at_ms':book.ts}
            if book.ts>=end:
                observed=True;break
            estimate=replay_order([book],book.ts,exit_side,quantity,0,0,fee_bps)
            if estimate['status']!='filled':return {**result,'status':'UNRESOLVED THRESHOLD ORDER / partial liquidation depth','coverage_break_at_ms':book.ts}
            px=estimate['vwap'];stop_hit=px<=stop if direction=='long' else px>=stop;target_hit=px>=target if direction=='long' else px<=target
            previous=book.ts
            if stop_hit or target_hit:
                decision=trigger=book.ts;reason='observed stop' if stop_hit else 'observed target';eligible=[b for b in books if b.ts>trigger];observed=True;break
        if not observed:return {**result,'status':'UNRESOLVED THRESHOLD ORDER / capture ended before outcome'}
    result['exit_decision_ms']=decision;result['exit_reason']=reason;result['trigger_snapshot_ts']=trigger
    exit=replay_order(eligible,decision,exit_side,quantity,latency_ms,max_delay_ms,fee_bps)
    result['exit']=exit
    if exit_policy=='observed-thresholds' and exit['status']=='filled' and (ages[exit['snapshot_ts']]>min(max_gap_ms,max_source_age_ms) or exit['snapshot_ts']-previous>max_gap_ms):
        return {**result,'status':'UNRESOLVED EXIT / stale or missing post-trigger coverage'}
    if exit['status']!='filled':return {**result,'status':'UNRESOLVED EXIT / missing or partial depth'}
    if ages[exit['snapshot_ts']]>max_source_age_ms:return {**result,'status':'UNRESOLVED EXIT / stale source snapshot'}
    result['funding_boundary_crossed']=entry['snapshot_ts']//3600000!=exit['snapshot_ts']//3600000
    net=(exit['vwap']-entry['vwap'])*quantity*(1 if direction=='long' else -1)-entry['fee']-exit['fee']
    capital=entry['vwap']*quantity+entry['fee']
    if not all(math.isfinite(x) for x in (net,capital,net/capital)):raise ValueError('Invalid replay result')
    return {**result,'status':'HYPOTHETICAL FULL SNAPSHOT ROUND TRIP','net_pnl_usd':net,'net_return':net/capital,'net_pnl_excluding_funding_usd':net,'net_return_excluding_funding':net/capital}

def capture_books(coin,count=2,period_ms=500,fetch=None,clock=None,pause=None):
    """Collect bounded read-only depth at receipt time. No trading credentials."""
    if coin not in COINS or type(count) is not int or not 1<=count<=3600 or type(period_ms) is not int or not 250<=period_ms<=10000:
        raise ValueError('Invalid bounded capture configuration')
    clock=clock or (lambda:int(time.time()*1000));pause=pause or time.sleep
    def public_fetch(c):
        request=Request(URL,data=json.dumps({'type':'l2Book','coin':c}).encode(),headers={'Content-Type':'application/json'},method='POST')
        with urlopen(request,timeout=15) as response:raw=response.read(256001)
        if len(raw)>256000:raise ValueError('Oversized public response')
        return json.loads(raw)
    fetch=fetch or public_fetch
    rows=[]
    capture={'schema':1,'source':'Hyperliquid public l2Book REST','market':coin,'snapshots':rows,
             'limitations':'Bounded sampled REST depth; not continuous exchange history. Receipt clock uncalibrated.'}
    for i in range(count):
        raw=fetch(coin);received=clock()
        row={'received_at_ms':received,'book':raw}
        parse_capture({**capture,'snapshots':[row]},coin)
        if rows and received<=rows[-1]['received_at_ms']:raise ValueError('Receipt clock did not advance')
        rows.append(row)
        if i+1<count:pause(period_ms/1000)
    return capture

def read_json(path):
    if path.stat().st_size>20_000_000:raise ValueError('Input exceeds 20 MB')
    return json.loads(path.read_text(encoding='utf-8'))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--capture-market',choices=COINS);p.add_argument('--count',type=int,default=2);p.add_argument('--period-ms',type=int,default=500)
    p.add_argument('--journal',type=Path);p.add_argument('--observation-id')
    p.add_argument('--capture',type=Path);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--notional',type=float,default=250.);p.add_argument('--latency-ms',type=int,default=100)
    p.add_argument('--max-delay-ms',type=int,default=1000);p.add_argument('--fee-bps',type=float,default=5.)
    p.add_argument('--exit-policy',choices=['horizon','observed-thresholds'],default='horizon');p.add_argument('--max-gap-ms',type=int,default=2000);p.add_argument('--max-source-age-ms',type=int,default=2000)
    a=p.parse_args()
    if a.capture_market:
        if a.journal or a.capture or a.observation_id:p.error('Choose capture or replay, not both')
        result=capture_books(a.capture_market,a.count,a.period_ms)
        message=f"Captured {len(result['snapshots'])} actual public {a.capture_market} depth snapshots; no orders."
    else:
        if not all((a.journal,a.capture,a.observation_id)):p.error('Replay requires --journal, --capture, --observation-id')
        result=roundtrip(observation(read_json(a.journal),a.observation_id),read_json(a.capture),a.notional,a.latency_ms,a.max_delay_ms,a.fee_bps,a.exit_policy,a.max_gap_ms,a.max_source_age_ms)
        message=result['status']
    with a.output.open('x',encoding='utf-8') as out:json.dump(result,out,indent=2,allow_nan=False)
    print(message)
if __name__=='__main__':main()
