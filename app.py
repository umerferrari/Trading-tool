"""Ferrari Quant Desk: local-only research and paper execution. MIT."""
import argparse, json, math, random, threading, time, urllib.request
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE = {'BTC': 96000., 'ETH': 3200., 'SOL': 168., 'HYPE': 47., 'AVAX': 38.}
START, FEE, SLIP = 10000., .0005, .0005


def public_mids():
    req = urllib.request.Request('https://api.hyperliquid.xyz/info',
        data=b'{"type":"allMids"}', headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req, timeout=8) as response:
        raw = json.load(response)
    result = {s: float(raw[s]) for s in BASE}
    if any(not math.isfinite(v) or v <= 0 for v in result.values()):
        raise ValueError('Invalid price')
    return result


class Desk:
    def __init__(self, mode='demo'):
        self.mode, self.enabled, self.halted = mode, False, False
        self.prices = BASE.copy()
        self.history = {s: deque(maxlen=120) for s in BASE}
        self.positions, self.closed, self.events = {}, deque(maxlen=100), deque(maxlen=80)
        self.cash, self.peak, self.last, self.status = START, START, 0., 'warming up'
        self.rng, self.lock = random.Random(42), threading.RLock()
        self.log('SYSTEM', 'Paper only; no exchange order interface')

    def log(self, kind, message):
        self.events.appendleft({'time':time.strftime('%H:%M:%S', time.gmtime()), 'kind':kind, 'message':message})

    def equity(self):
        return self.cash + sum(p['qty'] * p['side'] * (self.prices[s]-p['entry']) for s,p in self.positions.items())

    def candidates(self):
        rows = []
        for s,h in self.history.items():
            if len(h)<20: continue
            v=list(h); fast=sum(v[-5:])/5; slow=sum(v[-20:])/20
            momentum=fast/slow-1; score=abs(momentum)-2*(FEE+SLIP)
            rows.append({'symbol':s,'side':1 if momentum>0 else -1,'score':score,'momentum':momentum})
        return sorted(rows,key=lambda r:r['score'],reverse=True)

    def close(self, s, reason):
        p=self.positions.pop(s); price=self.prices[s]*(1-SLIP*p['side'])
        pnl=p['qty']*p['side']*(price-p['entry'])-p['qty']*price*FEE
        self.cash+=pnl
        self.closed.appendleft({'symbol':s,'side':p['side'],'pnl':pnl-p['fee'],'reason':reason})
        self.log('EXIT',f'{s} {reason} net {pnl-p["fee"]:+.2f}')

    def ingest(self, prices, now=None):
        with self.lock:
            if set(prices)!=set(BASE) or any(not math.isfinite(v) or v<=0 for v in prices.values()):
                raise ValueError('Invalid or incomplete feed')
            ts=time.time() if now is None else now
            if not math.isfinite(ts) or ts<=0 or (self.last and ts<self.last):
                self.enabled=False
                raise ValueError('Invalid sample timestamp')
            if self.last and ts-self.last>=15 and self.mode!='replay':
                self.enabled=False
                self.log('RISK','Feed gap: entries paused until manually resumed')
            self.prices=prices.copy(); self.last=ts; self.status='connected'
            for s,v in prices.items(): self.history[s].append(v)
            for s,p in list(self.positions.items()):
                move=p['side']*(prices[s]/p['entry']-1)
                if move<=-.01 or move>=.02: self.close(s,'stop' if move<0 else 'target')
            self.peak=max(self.peak,self.equity())
            if self.equity()<=START*.97 or self.equity()<=self.peak*.95:
                self.halted=True; self.enabled=False
                for s in list(self.positions): self.close(s,'risk halt')
                self.log('RISK','Session loss or drawdown limit reached')
            if not self.enabled or self.halted: return
            for r in self.candidates():
                s=r['symbol']; side=r['side']
                if r['score']<=0 or s in self.positions or len(self.positions)>=3: continue
                gross=sum(p['qty']*prices[k] for k,p in self.positions.items())
                notional=min(500.,max(0.,self.equity()*.15-gross))
                if notional<50: continue
                entry=prices[s]*(1+SLIP*side); qty=notional/entry; fee=notional*FEE
                self.cash-=fee; self.positions[s]={'side':side,'entry':entry,'qty':qty,'fee':fee}
                self.log('ENTRY',f'{s} paper {"LONG" if side>0 else "SHORT"} notional {notional:.2f}')

    def command(self, action):
        with self.lock:
            if action=='pause': self.enabled=False; self.log('CONTROL','New entries paused; exits remain active')
            elif action=='halt': self.enabled=False; self.halted=True; self.log('RISK','Emergency latch; no new entries')
            elif action=='start' and not self.halted and self.status=='connected' and 0<=time.time()-self.last<15:
                self.enabled=True; self.log('CONTROL','Paper entries enabled')
            else: return False
            return True

    def snapshot(self):
        with self.lock:
            fresh=self.status=='connected' and 0<=time.time()-self.last<15
            return {'mode':self.mode,'fresh':fresh,'status':self.status if fresh else 'stale / '+self.status,'enabled':self.enabled,'halted':self.halted,
                'equity':self.equity(),'pnl':self.equity()-START,'drawdown':max(0,1-self.equity()/self.peak),
                'prices':self.prices.copy(),'history':{s:list(h) for s,h in self.history.items()},'ranked':self.candidates(),
                'positions':[{'symbol':s,**p,'mark':self.prices[s],'pnl':p['qty']*p['side']*(self.prices[s]-p['entry'])-p['fee']} for s,p in self.positions.items()],
                'closed':list(self.closed),'events':list(self.events)}

    def tick(self):
        try:
            prices=public_mids() if self.mode=='public' else {s:v*math.exp(self.rng.gauss(0,.0018)) for s,v in self.prices.items()}
            self.ingest(prices)
        except Exception as exc:
            with self.lock:
                self.status='feed unavailable'; self.enabled=False; self.log('FEED',type(exc).__name__+'; entries paused')


def serve(desk, port):
    class Handler(BaseHTTPRequestHandler):
        def reply(self, code, body, mime):
            self.send_response(code); self.send_header('Content-Type',mime); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('X-Frame-Options','DENY'); self.end_headers(); self.wfile.write(body)
        def valid_host(self):
            return self.headers.get('Host') in (f'127.0.0.1:{port}',f'localhost:{port}')
        def do_GET(self):
            if not self.valid_host(): self.reply(403,b'Forbidden','text/plain'); return
            if self.path=='/': self.reply(200,Path(__file__).with_name('index.html').read_bytes(),'text/html; charset=utf-8')
            elif self.path=='/api/state': self.reply(200,json.dumps(desk.snapshot(),allow_nan=False).encode(),'application/json')
            else: self.reply(404,b'Not found','text/plain')
        def do_POST(self):
            if not self.valid_host() or self.headers.get('Origin') not in (None,f'http://127.0.0.1:{port}',f'http://localhost:{port}') or self.headers.get('X-Desk-Control')!='paper':
                self.reply(403,b'Forbidden','text/plain'); return
            ok=self.path.startswith('/api/control/') and desk.command(self.path.rsplit('/',1)[-1])
            self.reply(200 if ok else 409,json.dumps({'ok':ok}).encode(),'application/json')
    def worker():
        while True: desk.tick(); time.sleep(2 if desk.mode=='demo' else 5)
    threading.Thread(target=worker,daemon=True).start()
    ThreadingHTTPServer(('127.0.0.1',port),Handler).serve_forever()


def self_test():
    d=Desk(); d.ingest(BASE); assert d.command('start')
    for i in range(25): d.ingest({s:v*(1+i*.001) for s,v in BASE.items()})
    assert 0<len(d.positions)<=3
    assert sum(p['qty']*d.prices[s] for s,p in d.positions.items())<1600
    d.command('pause'); d.ingest({s:v*.97 for s,v in d.prices.items()}); assert not d.positions and d.closed
    assert d.command('halt') and not d.command('start')
    try: d.ingest({'BTC':float('nan')}); raise AssertionError('Accepted invalid feed')
    except ValueError: pass
    x=Desk(); x.ingest(BASE,now=1); assert not x.command('start')
    x.cash=9600; x.ingest(BASE); assert x.halted
    y=Desk(); y.ingest(BASE); y.enabled=True; y.mode='public'
    from unittest.mock import patch
    with patch(__name__+'.public_mids',side_effect=OSError): y.tick()
    assert not y.enabled and y.status=='feed unavailable'
    print('PASS: paper entries, exposure, exits, halt, invalid/stale feed, loss cap, feed failure')

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--mode',choices=['demo','public'],default='demo'); p.add_argument('--port',type=int,default=8765); p.add_argument('--self-test',action='store_true'); a=p.parse_args()
    self_test() if a.self_test else serve(Desk(a.mode),a.port)
