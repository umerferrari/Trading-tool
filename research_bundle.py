"""Offline frozen-model and prospective-ledger recovery bundle. No order path. MIT.
Stop the worker before backup/restore. Checksums detect corruption, not authenticity.
Use only locally trusted bundles; native model files are not a safe untrusted import format.
"""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
from operations import backup, digest
from market_history import COINS, INTERVALS

ARTIFACTS=('binding.json','report.json','xgboost.json','lightgbm.txt','calibration.json')
FILES=('ledger.sqlite3',)+tuple('candidate/'+x for x in ARTIFACTS)

def checked_file(root,name):
    p=root/name
    if p.is_symlink() or any(q.is_symlink() for q in p.parents if q!=root and q.is_relative_to(root)) or not p.is_file():
        raise ValueError('Missing or unsafe bundle file: '+name)
    return p

def validate(root):
    root=Path(root)
    if root.is_symlink() or not root.is_dir():raise ValueError('Invalid bundle root')
    for name in FILES:checked_file(root,name)
    c=root/'candidate'
    binding=json.loads((c/'binding.json').read_text())
    report=json.loads((c/'report.json').read_text())
    coin,interval=binding['coin'],binding['interval']
    if coin not in COINS or interval not in INTERVALS or binding['report_sha256']!=digest(c/'report.json'):
        raise ValueError('Invalid model binding')
    for name in ARTIFACTS[2:]:
        if digest(c/name)!=report['artifacts'][name]:raise ValueError('Candidate artifact checksum mismatch')
    model=digest(c/'binding.json')
    with closing(sqlite3.connect((root/'ledger.sqlite3').resolve().as_uri()+'?mode=ro',uri=True,timeout=5)) as db:
        if db.execute('PRAGMA integrity_check').fetchall()!=[('ok',)]:raise ValueError('Ledger integrity failure')
        if db.execute('SELECT coin,interval FROM config WHERE id=1').fetchone()!=(coin,interval):raise ValueError('Ledger market mismatch')
        if {r[0] for r in db.execute('SELECT DISTINCT model FROM predictions')}-{model}:raise ValueError('Ledger model mismatch')
        step=INTERVALS[interval]
        bad=db.execute('SELECT COUNT(*) FROM predictions WHERE closed<=0 OR closed%?!=0 OR target!=closed+? OR generated<closed OR generated>=target',(step,step)).fetchone()[0]
        if bad:raise ValueError('Invalid prospective ledger timestamps')
        count=db.execute('SELECT COUNT(*) FROM predictions').fetchone()[0]
    return {'model_id':model,'coin':coin,'interval':interval,'predictions':count}

def copy_payload(source,destination):
    (destination/'candidate').mkdir(mode=0o700)
    backup(source/'ledger.sqlite3',destination/'ledger.sqlite3')
    for name in ARTIFACTS:shutil.copyfile(checked_file(source,'candidate/'+name),destination/'candidate'/name)

def manifest(root):
    return {'schema':1,'identity':validate(root),'files':{n:digest(checked_file(root,n)) for n in FILES}}

def new_destination(source,target):
    src=Path(source).resolve();dst=Path(target).absolute()
    if dst.resolve().is_relative_to(src) or src.is_relative_to(dst.resolve()):raise ValueError('Separate source and destination required')
    dst.mkdir(mode=0o700,exist_ok=False)
    return dst

def create_bundle(source,target):
    import fcntl
    src=Path(source)
    if src.is_symlink() or not src.is_dir():raise ValueError('Invalid worker directory')
    # Nonblocking: a running worker must be stopped, not interrupted.
    with (src/'worker.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        validate(src)
        dst=new_destination(src,target)
        try:
            copy_payload(src,dst)
            info=manifest(dst)
            (dst/'manifest.json').write_text(json.dumps(info,indent=2,allow_nan=False)+'\n')
            return info
        except BaseException:
            shutil.rmtree(dst)
            raise

def restore_bundle(source,target):
    src=Path(source)
    info=json.loads(checked_file(src,'manifest.json').read_text())
    if info!=manifest(src):raise ValueError('Bundle checksum or identity mismatch')
    dst=new_destination(src,target)
    try:
        copy_payload(src,dst)
        if validate(dst)!=info['identity']:raise ValueError('Restored identity mismatch')
        # Never restore heartbeat or active process state.
        return info['identity']
    except BaseException:
        shutil.rmtree(dst)
        raise

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=['backup','restore']);p.add_argument('source',type=Path);p.add_argument('destination',type=Path)
    a=p.parse_args();os.umask(0o077)
    result=create_bundle(a.source,a.destination) if a.command=='backup' else restore_bundle(a.source,a.destination)
    print(json.dumps(result,indent=2,allow_nan=False))
if __name__=='__main__':main()
