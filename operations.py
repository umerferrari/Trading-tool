"""Read-only health checks and consistent SQLite backup/restore for local research. MIT."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import time


def health(path, now_ms=None, max_age_ms=120000):
    now_ms = int(time.time()*1000) if now_ms is None else now_ms
    try:
        x = json.loads(Path(path).read_text())
        stamp = x['checked_at_ms']
        if type(stamp) is not int or not 0 <= now_ms-stamp <= max_age_ms:
            return {'ok':False, 'state':'stale or invalid heartbeat'}
        if x.get('status') != 'shadow research only':
            return {'ok':False, 'state':'worker unavailable'}
        return {'ok':True,'state':'fresh research heartbeat','age_ms':now_ms-stamp,'market':x.get('market'),'interval':x.get('interval')}
    except (OSError, ValueError, KeyError, TypeError):
        return {'ok':False,'state':'heartbeat unreadable'}


def digest(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def backup(source, target, expected_digest=None):
    """SQLite online backup to a new file. No overwrite; verify integrity before returning."""
    src, dst = Path(source).resolve(), Path(target).resolve()
    if not src.is_file() or src==dst: raise ValueError('Valid source and separate destination required')
    if expected_digest is not None and digest(src)!=expected_digest: raise ValueError('Backup checksum mismatch')
    fd=os.open(dst,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600);os.close(fd)
    try:
        with closing(sqlite3.connect(src.as_uri()+'?mode=ro',uri=True,timeout=5)) as a, closing(sqlite3.connect(dst,timeout=5)) as b:
            a.backup(b)
            if b.execute('PRAGMA integrity_check').fetchall()!=[('ok',)]: raise ValueError('SQLite integrity failure')
        return {'sha256':digest(dst),'bytes':dst.stat().st_size,'path':str(dst)}
    except BaseException:
        dst.unlink(missing_ok=True)
        raise


def main():
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='cmd',required=True)
    h=s.add_parser('health');h.add_argument('status');h.add_argument('--max-age-ms',type=int,default=120000)
    b=s.add_parser('backup');b.add_argument('source');b.add_argument('destination')
    r=s.add_parser('restore');r.add_argument('source');r.add_argument('destination');r.add_argument('--sha256',required=True)
    a=p.parse_args()
    if a.cmd=='health':
        x=health(a.status,max_age_ms=a.max_age_ms);print(json.dumps(x));return 0 if x['ok'] else 1
    print(json.dumps(backup(a.source,a.destination,a.sha256 if a.cmd=='restore' else None)));return 0

if __name__=='__main__':raise SystemExit(main())
