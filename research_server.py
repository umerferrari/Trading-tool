"""Read-only loopback dashboard and sanitized continuous research status. MIT.
Never bind publicly. Serve via a separately reviewed authenticated gateway if needed.
"""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
from pathlib import Path
import re
import time
from urllib.parse import urlsplit, unquote
import mimetypes
from model_explanation import validate_explanation
from market_history import INTERVALS

def status_payload(path, now=None):
    now=int(time.time()*1000) if now is None else now
    unavailable={'schema':1,'status':'unavailable','checked_at_ms':now,'inference':None}
    try:
        with Path(path).open('rb') as f: raw=f.read(65537)
        if len(raw)>65536:return unavailable
        x=json.loads(raw)
        if x.get('schema')!=1 or x.get('status')!='shadow research only' or type(x.get('checked_at_ms')) is not int or not 0<=now-x['checked_at_ms']<=120000:
            return unavailable
        if x.get('market') not in ('BTC','ETH','SOL','HYPE','AVAX') or x.get('interval') not in ('1m','5m','15m','1h','4h','1d') or not re.fullmatch('[0-9a-f]{64}',x.get('model_id','')):
            return unavailable
        # Project fixed public scalar fields only, including nested values.
        numeric=lambda v: v if type(v) in (int,float) and math.isfinite(v) else None
        count=lambda v: v if type(v) is int and v>=0 else None
        raw_i=x.get('inference');i=None
        if isinstance(raw_i,dict):
            c,t,g,p=(raw_i.get(k) for k in ('closed_at_ms','target_close_ms','generated_at_ms','probability_up'))
            step=INTERVALS[x['interval']]
            if all(type(v) is int for v in (c,t,g)) and c>0 and c%step==0 and t==c+step and c<=g<=x['checked_at_ms']<=now<t and type(p) in (int,float) and math.isfinite(p) and 0<=p<=1:
                i={'closed_at_ms':c,'target_close_ms':t,'generated_at_ms':g,'probability_up':p,'explanation':validate_explanation(raw_i.get('explanation'))}
        raw_v=x.get('validation')
        raw_v=raw_v if isinstance(raw_v,dict) else {}
        raw_d=raw_v.get('directional')
        raw_d=raw_d if isinstance(raw_d,dict) else {}
        v={'resolved':count(raw_v.get('resolved')),'directional':{side:{'trades':count(raw_d[side].get('trades')) if isinstance(raw_d.get(side),dict) else None} for side in ('long','short')}}
        q=raw_v.get('quality')
        if isinstance(q,dict):
            coverage=numeric(q.get('resolved_coverage'))
            v['quality']={k:count(q.get(k)) for k in ('expected_matured','expired_unresolved','current_pending','missing_prediction_windows','generation_lag_p95_ms')}
            v['quality']['resolved_coverage']=coverage if coverage is not None and 0<=coverage<=1 else None
        return {**{k:x[k] for k in ('schema','status','checked_at_ms','market','interval','model_id')},'inference':i,'validation':v}
    except (OSError,ValueError,TypeError,AttributeError,OverflowError):return unavailable

def paper_payload(path, now=None):
    now=int(time.time()*1000) if now is None else now
    off={'schema':1,'mode':'backend sampled-mid paper only','status':'unavailable','checked_at_ms':now,'sample_at_ms':None,'equity':None,'enabled':False,'halted':None,'position_count':None,'closed_retained':None}
    if path is None:return off
    try:
        with Path(path).open('rb') as f: raw=f.read(8193)
        if len(raw)>8192:return off
        x=json.loads(raw)
        if x.get('schema')!=1 or x.get('mode')!=off['mode'] or x.get('status')!='available':return off
        checked=x.get('checked_at_ms');sample=x.get('sample_at_ms');equity=x.get('equity')
        if type(checked) is not int or type(sample) is not int or not 0<=now-checked<15000 or not 0<=checked-sample<15000 or not 0<=now-sample<15000:return off
        if type(equity) not in (int,float) or not math.isfinite(equity) or equity<=0:return off
        if type(x.get('enabled')) is not bool or type(x.get('halted')) is not bool or (x['enabled'] and x['halted']):return off
        if type(x.get('position_count')) is not int or not 0<=x['position_count']<=3 or type(x.get('closed_retained')) is not int or not 0<=x['closed_retained']<=100:return off
        return {k:x[k] for k in off}
    except (OSError,ValueError,TypeError,AttributeError,KeyError,OverflowError):return off

def handler_for(docs, status_path, paper_path=None):
    root=Path(docs).resolve()
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            host=self.headers.get('Host','')
            allowed={f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}'}
            if host not in allowed or (self.headers.get('Origin') and self.headers['Origin'] not in {'http://'+h for h in allowed}):
                self.send_error(403);return
            path=unquote(urlsplit(self.path).path)
            if path in ('/continuous-status.json','/desk-state.json'):
                now=int(time.time()*1000)
                payload=status_payload(status_path,now)
                if path=='/desk-state.json':payload={'schema':1,'checked_at_ms':now,'research':payload,'backend_paper':paper_payload(paper_path,now)}
                data=json.dumps(payload,allow_nan=False).encode()
                self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(data);return
            if path=='/':path='/index.html'
            if any(part.startswith('.') for part in path.split('/') if part):
                self.send_error(404);return
            target=(root/path.lstrip('/')).resolve()
            if not target.is_relative_to(root) or not target.is_file() or target.suffix not in ('.html','.css','.mjs','.js','.json','.txt','.png','.svg','.ico'):
                self.send_error(404);return
            if target.stat().st_size>5_000_000:self.send_error(413);return
            data=target.read_bytes()
            self.send_response(200);self.send_header('Content-Type', 'text/javascript' if target.suffix=='.mjs' else mimetypes.guess_type(target)[0] or 'application/octet-stream');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(data)
    return Handler

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--status',default='data/continuous/status.json');p.add_argument('--paper-status',default='data/backend-paper/status.json');p.add_argument('--port',type=int,default=8766);a=p.parse_args()
    with ThreadingHTTPServer(('127.0.0.1',a.port),handler_for(Path(__file__).parent/'docs',a.status,a.paper_status)) as server:
        print(f'Read-only loopback desk: http://127.0.0.1:{server.server_port}/',flush=True);server.serve_forever()
if __name__=='__main__':main()
