"""Explicit manual testnet-only place/query/cancel exercise. No mainnet, no automatic retries. MIT."""
import argparse
import getpass
import json
import math
import os
from pathlib import Path
import re
import secrets
import time
import tempfile

TESTNET='https://api.hyperliquid-testnet.xyz'
MAX_NOTIONAL=25.0


def validate_order(coin,qty,price,mid):
    if coin not in ('BTC','ETH','SOL','HYPE','AVAX') or any(not math.isfinite(v) or v<=0 for v in (qty,price,mid)) or not 10<=qty*price<=MAX_NOTIONAL or not .95*mid<=price<=.995*mid:
        raise ValueError('Use a $10..$25 testnet-only buy limit 0.5..5% below current mid; exchange precision rules apply')


def write_journal(path,record,exclusive=False):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    if path.is_symlink():raise ValueError('Symlink journal refused')
    if exclusive:
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            json.dump(record,f,allow_nan=False);f.flush();os.fsync(f.fileno())
    else:
        fd,tmp=tempfile.mkstemp(prefix='.testnet-journal-',dir=path.parent)
        try:
            with os.fdopen(fd,'w',encoding='utf-8') as f:
                json.dump(record,f,allow_nan=False);f.flush();os.fsync(f.fileno())
            os.replace(tmp,path)
        finally:
            if os.path.exists(tmp):os.unlink(tmp)
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)



def reconcile(api,record,path):
    """Only query/cancel the journaled client ID; never submit again."""
    if Path(path).is_symlink():raise ValueError('Symlink journal refused')
    if record['network']!=TESTNET or record['address'].lower()!=api.address.lower() or record['coin'] not in ('BTC','ETH','SOL','HYPE','AVAX') or not re.fullmatch(r'0x[0-9a-f]{32}',record['cloid']):raise ValueError('Invalid testnet journal binding')
    try:
        api.cancel(record['coin'],record['cloid'])
    except Exception:
        # Cancellation response may be lost. Query remains mandatory.
        pass
    try:
        state=api.query(record['cloid']);positions=api.positions();orders=api.orders()
        # Accept only explicit canceled status, no residual exposure or open orders.
        status=state.get('order',{}).get('status') if state.get('status')=='order' else None
        result='verified canceled / flat' if status=='canceled' and not positions and not orders else 'manual reconciliation required'
        record.update({'result':result,'order_status':status,'open_order_count':len(orders),'nonzero_position_count':len(positions)})
    except Exception as exc:
        record.update({'result':'manual reconciliation required','error_type':type(exc).__name__})
    write_journal(path,record);return record


def exercise(api,coin,qty,price,path):
    # A dedicated empty test account only. No leverage changes or other wallet actions.
    if Path(path).exists(): raise FileExistsError('Existing journal; reconcile it instead of submitting again')
    validate_order(coin,qty,price,float(api.mid(coin)))
    if api.positions() or api.orders():raise ValueError('Dedicated flat testnet account required')
    record={'network':TESTNET,'address':api.address,'coin':coin,'cloid':'0x'+secrets.token_hex(16),'quantity':qty,'limit_price':price,'result':'intent recorded; outcome unknown'}
    write_journal(path,record,exclusive=True)
    try:
        response=api.place(coin,qty,price,record['cloid'])
        states=response.get('response',{}).get('data',{}).get('statuses',[]) if response.get('status')=='ok' else []
        record['submission']='resting acknowledged' if len(states)==1 and 'resting' in states[0] else 'not confirmed resting'
    except Exception as exc:
        record['submission']='unknown';record['error_type']=type(exc).__name__
    # Persist acknowledgment before cancellation; on journal failure still reconcile.
    try:write_journal(path,record)
    finally:result=reconcile(api,record,path)
    return result


class SDK:
    def __init__(self,key):
        from eth_account import Account
        from hyperliquid.exchange import Exchange
        from hyperliquid.info import Info
        from hyperliquid.utils.types import Cloid
        from hyperliquid.utils.constants import TESTNET_API_URL
        if TESTNET_API_URL!=TESTNET:raise RuntimeError('SDK testnet URL changed; review required')
        self.wallet=Account.from_key(key);self.address=self.wallet.address;self.cloid=Cloid.from_str
        self.info=Info(TESTNET,skip_ws=True,timeout=10);self.exchange=Exchange(self.wallet,TESTNET,timeout=10)
    def mid(self,coin):return self.info.all_mids()[coin]
    def positions(self):return [x for x in self.info.user_state(self.address)['assetPositions'] if float(x['position']['szi'])!=0]
    def orders(self):return self.info.open_orders(self.address)
    def place(self,coin,qty,price,cloid):
        # Testnet post-only limit. Time-limited signed action. No market orders.
        self.exchange.set_expires_after(int(time.time()*1000)+15000)
        return self.exchange.order(coin,True,qty,price,{'limit':{'tif':'Alo'}},cloid=self.cloid(cloid))
    def cancel(self,coin,cloid):
        self.exchange.set_expires_after(int(time.time()*1000)+15000)
        return self.exchange.cancel_by_cloid(coin,self.cloid(cloid))
    def query(self,cloid):return self.info.query_order_by_cloid(self.address,self.cloid(cloid))


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--execute-testnet-only',action='store_true');p.add_argument('--reconcile',action='store_true');p.add_argument('--coin',default='ETH');p.add_argument('--quantity',type=float);p.add_argument('--limit-price',type=float);p.add_argument('--journal',type=Path,default=Path('data/testnet-order.json'));a=p.parse_args()
    if not a.execute_testnet_only:p.error('Explicit --execute-testnet-only required; use a dedicated testnet wallet, never a mainnet key')
    if not a.reconcile and (a.quantity is None or a.limit_price is None):p.error('Quantity and limit price required')
    if input('Type TESTNET ONLY to confirm one simulated-token lifecycle: ')!='TESTNET ONLY':p.error('Confirmation declined')
    os.umask(0o077);api=SDK(getpass.getpass('Dedicated testnet wallet private key (local input only): '))
    result=reconcile(api,json.loads(a.journal.read_text()),a.journal) if a.reconcile else exercise(api,a.coin,a.quantity,a.limit_price,a.journal)
    print(json.dumps(result,indent=2));return 0 if result['result']=='verified canceled / flat' else 1
if __name__=='__main__':raise SystemExit(main())
