"""Persistent, offline-first paper research extension. No exchange order API."""
import argparse
import json
import math
import sqlite3
import statistics
import time
from collections import deque
from contextlib import closing, contextmanager
from pathlib import Path
from app import BASE, START, Desk, serve


def kalman(values, q=1e-7, r=1e-5):
    """One-dimensional random-walk filter on log prices; fixed research parameters."""
    if not values:
        return []
    if q <= 0 or r <= 0 or any(not math.isfinite(v) or v <= 0 for v in values):
        raise ValueError('Invalid filter inputs')
    x, covariance = math.log(values[0]), r
    out = [values[0]]
    for value in values[1:]:
        covariance += q
        gain = covariance / (covariance + r)
        x += gain * (math.log(value) - x)
        covariance *= 1 - gain
        out.append(math.exp(x))
    return out


def sample_features(values):
    if len(values) < 20:
        return None
    returns = [math.log(b/a) for a, b in zip(values, values[1:])]
    recent = returns[-19:]
    return {'momentum': values[-1]/values[-20]-1,
            'volatility': statistics.stdev(recent),
            'mean_return': statistics.mean(recent),
            'filter_gap': values[-1]/kalman(values)[-1]-1}


class Store:
    """One database per feed; tick and state are committed atomically."""
    def __init__(self, path, mode):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.mode = mode
        with self.connect() as db:
            db.executescript('''CREATE TABLE IF NOT EXISTS metadata(k TEXT PRIMARY KEY,v TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS ticks(id INTEGER PRIMARY KEY,ts REAL NOT NULL,prices TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS checkpoint(id INTEGER PRIMARY KEY CHECK(id=1),payload TEXT NOT NULL);''')
            db.execute('INSERT OR IGNORE INTO metadata VALUES(?,?)', ('mode', mode))
            if db.execute('SELECT v FROM metadata WHERE k=?', ('mode',)).fetchone()[0] != mode:
                raise ValueError('Database feed mode mismatch; use a separate database')

    @contextmanager
    def connect(self):
        with closing(sqlite3.connect(self.path, timeout=5)) as db, db:
            yield db

    def save(self, payload, tick=None):
        encoded = json.dumps(payload, allow_nan=False)
        with self.connect() as db:
            if tick is not None:
                db.execute('INSERT INTO ticks(ts,prices) VALUES(?,?)', (tick[0], json.dumps(tick[1], allow_nan=False)))
            db.execute('INSERT INTO checkpoint VALUES(1,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload', (encoded,))

    def load(self):
        with self.connect() as db:
            row = db.execute('SELECT payload FROM checkpoint WHERE id=1').fetchone()
        return json.loads(row[0]) if row else None

    def last_timestamp(self):
        with self.connect() as db:
            return db.execute("SELECT COALESCE(MAX(ts),0) FROM ticks").fetchone()[0]

    def ticks(self):
        with self.connect() as db:
            for ts, prices in db.execute('SELECT ts,prices FROM ticks ORDER BY id'):
                yield ts, json.loads(prices)


class PersistentDesk(Desk):
    def __init__(self, mode, path):
        super().__init__(mode)
        self.store = Store(path, mode)
        self.storage_failed = False
        saved = self.store.load()
        if saved:
            for field in ('prices', 'positions', 'cash', 'peak', 'halted'):
                setattr(self, field, saved[field])
            self.history = {s: deque(h, maxlen=120) for s,h in saved['history'].items()}
            self.closed = deque(saved['closed'], maxlen=100)
            self.events = deque(saved['events'], maxlen=80)
            self.log('SYSTEM', 'Recovered checkpoint; new entries paused pending fresh data')
        self.enabled = False
        self.last = self.store.last_timestamp()
        self.status = 'waiting for fresh feed'

    def checkpoint(self):
        return {**{k:getattr(self,k) for k in ('prices','positions','cash','peak','halted')},
                'history':{s:list(h) for s,h in self.history.items()},
                'closed':list(self.closed), 'events':list(self.events)}

    def persist(self, tick=None):
        try:
            self.store.save(self.checkpoint(), tick)
        except (sqlite3.Error, OSError, ValueError):
            self.storage_failed = True
            self.enabled = False
            self.halted = True
            self.status = 'storage failure; restart and inspect database'
            self.log('RISK', 'Storage failure: entries permanently halted for this process')
            raise

    def ingest(self, prices, now=None):
        with self.lock:
            ts = time.time() if now is None else now
            if not math.isfinite(ts) or ts <= self.last:
                self.enabled = False
                raise ValueError('Non-monotonic sample timestamp')
            if self.storage_failed:
                raise RuntimeError('Storage failure latch')
            super().ingest(prices, ts)
            self.persist((ts, prices))

    def command(self, action):
        with self.lock:
            if self.storage_failed:
                return False
            result = super().command(action)
            if result:
                try:
                    self.persist()
                except (sqlite3.Error, OSError, ValueError):
                    return False
            return result

    def snapshot(self):
        with self.lock:
            state = super().snapshot()
            state['persistent'] = True
            state['storage_failed'] = self.storage_failed
            state['features'] = {s:sample_features(list(h)) for s,h in self.history.items()}
            state['filtered'] = {s:kalman(list(h)) for s,h in self.history.items()}
            return state


def replay(store):
    """Forward-only replay of the exact recorded sample sequence, no model fitting."""
    desk = Desk('replay')
    count, last, peak, max_dd = 0, -math.inf, START, 0.
    for ts, prices in store.ticks():
        if ts <= last:
            raise ValueError('Recorded timestamps must increase')
        desk.ingest(prices, ts)
        desk.enabled = not desk.halted
        count += 1
        last = ts
        equity = desk.equity()
        peak = max(peak, equity)
        max_dd = max(max_dd, 1-equity/peak)
    for s in list(desk.positions):
        desk.close(s, 'end of replay')
    max_dd = max(max_dd, 1-desk.equity()/peak)
    return {'mode':'historical sample replay / paper only', 'samples':count,
            'initial_equity':START, 'final_equity':desk.equity(),
            'net_pnl':desk.equity()-START, 'max_drawdown':max_dd,
            'recent_closed_trades':list(desk.closed), 'halted':desk.halted,
            'limitations':'Sampled mids, assumed fees/slippage, no funding or order-book fills; not evidence of live profitability.'}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mode', choices=['demo','public'], default='demo')
    p.add_argument('--db', type=Path)
    p.add_argument('--port', type=int, default=8765)
    p.add_argument('--replay', action='store_true')
    a = p.parse_args()
    path = a.db or Path('data') / (a.mode+'.sqlite3')
    if a.replay:
        if not path.is_file():
            p.error('Replay database does not exist')
        print(json.dumps(replay(Store(path, a.mode)), indent=2, allow_nan=False))
    else:
        serve(PersistentDesk(a.mode, path), a.port)


if __name__ == '__main__':
    main()
