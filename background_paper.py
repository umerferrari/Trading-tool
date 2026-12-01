"""Independent local persistent sampled-mid PAPER research worker. No wallet/order API.
Separate from the browser's cash-funded depth simulator. Explicit opt-in per process.
"""
import argparse
from contextlib import contextmanager
import json
import math
import os
from pathlib import Path
import signal
import time
from app import public_mids, BASE
from quantlab import PersistentDesk

@contextmanager
def writer_lock(root):
    import fcntl
    with (Path(root)/'paper.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield

def publish(path, payload):
    path=Path(path)
    tmp=path.with_suffix('.tmp')
    with tmp.open('w') as f:
        json.dump(payload,f,allow_nan=False)
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(path)

class BackgroundPaper:
    def __init__(self,root,fetch=public_mids,clock=time.time):
        self.root=Path(root);self.root.mkdir(parents=True,exist_ok=True)
        self.desk=PersistentDesk('public',self.root/'paper.sqlite3')
        self.fetch=fetch;self.clock=clock
        self.started=False

    def cycle(self,enable=False):
        d=self.desk
        try:
            prices=self.fetch()
            # Never manufacture observations after transport failure.
            d.ingest(prices,self.clock())
            if enable and not self.started and not d.halted and not d.storage_failed:
                self.started=d.command('start')
            # An automatic feed-gap pause is sticky for the rest of this process.
            fresh=not d.storage_failed and d.status=='connected'
        except Exception:
            d.enabled=False
            d.status='unavailable'
            fresh=False
        return self.status(fresh)

    def status(self,fresh=False):
        d=self.desk
        checked=int(self.clock()*1000)
        ready=fresh and not d.storage_failed and 0<=checked-int(d.last*1000)<15000
        equity=d.equity() if ready else None
        payload={'schema':1,'mode':'backend sampled-mid paper only','status':'available' if ready else 'unavailable',
                 'checked_at_ms':checked,'sample_at_ms':int(d.last*1000) if ready else None,
                 'enabled':bool(ready and d.enabled),'halted':bool(d.halted),
                 'equity':equity,'position_count':len(d.positions),'closed_retained':len(d.closed),
                 'limitations':'Separate virtual ledger; assumed fees/slippage, no actual fills, funding, wallet or orders.'}
        publish(self.root/'status.json',payload)
        return payload

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path('data/backend-paper'))
    p.add_argument('--poll-seconds',type=int,default=5)
    p.add_argument('--start-paper',action='store_true',help='Explicitly enable experimental simulated entries for this process only')
    p.add_argument('--once',action='store_true')
    a=p.parse_args()
    if not 2<=a.poll_seconds<=10:p.error('Poll interval must be 2..10 seconds')
    os.umask(0o077);a.root.mkdir(parents=True,exist_ok=True)
    stop=False
    def request_stop(*_):
        nonlocal stop
        stop=True
    signal.signal(signal.SIGTERM,request_stop);signal.signal(signal.SIGINT,request_stop)
    with writer_lock(a.root):
        w=BackgroundPaper(a.root)
        # Remove stale success on startup. Recovered portfolio always pauses.
        w.status()
        try:
            while not stop:
                result=w.cycle(enable=a.start_paper)
                print(json.dumps(result,allow_nan=False),flush=True)
                if a.once:return 0 if result['status']=='available' else 1
                time.sleep(a.poll_seconds)
        finally:
            w.desk.enabled=False
            w.status()
    return 0
if __name__=='__main__':raise SystemExit(main())
