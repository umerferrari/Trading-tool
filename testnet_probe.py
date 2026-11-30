"""Read-only testnet reachability probe, no wallet or orders. MIT."""
import json
import math
from urllib.request import Request, urlopen

URL='https://api.hyperliquid-testnet.xyz/info'


def validate(payload):
    if not isinstance(payload,dict) or 'BTC' not in payload: raise ValueError('Missing testnet BTC mid')
    v=float(payload['BTC'])
    if not math.isfinite(v) or v<=0: raise ValueError('Invalid testnet price')
    return {'testnet_read_only':True,'btc_mid':v,'order_interface':False}


def probe():
    req=Request(URL,data=b'{"type":"allMids"}',headers={'Content-Type':'application/json'},method='POST')
    with urlopen(req,timeout=15) as r: raw=r.read(2_000_001)
    if len(raw)>2_000_000: raise ValueError('Oversized response')
    return validate(json.loads(raw))

if __name__=='__main__': print(json.dumps(probe(),indent=2))
