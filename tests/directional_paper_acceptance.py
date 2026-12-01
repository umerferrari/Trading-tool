"""Browser paper lifecycle with scanner-generated opposing directions. Synthetic public feed, no orders."""
import json
import math
import time
from pathlib import Path
from browser_smoke import COINS

def directional_paper_acceptance(browser,wait_dom,evidence):
    context=browser.new_context(viewport={'width':1440,'height':1000})
    page=context.new_page();errors=[];sockets=[]
    phase={'value':'entry'}
    page.on('pageerror',lambda e:errors.append(str(e)))
    def publish(ws,sub):
        now=int(time.time()*1000);minute=now//60000*60000
        kind=sub['type'];coin=sub.get('coin');short=coin=='ETH'
        # At entry: 10 bp spread, opposite depth imbalance, enough full depth
        # across two levels. Other markets have zero momentum.
        mid=100
        if phase['value']=='exit':
            mid=103 if coin=='BTC' else 103 if coin=='ETH' else 100
        if kind=='allMids':
            payload={'mids':{c:'103' if phase['value']=='exit' and c in ('BTC','ETH') else '100' for c in COINS}}
        elif kind=='l2Book':
            bid=mid-.05;ask=mid+.05
            if phase['value']=='entry':
                # entry side: 1 unit at best, sufficient second level;
                # opposite side: much larger, to satisfy imbalance.
                bids=[{'px':str(bid),'sz':'1' if short else '100'},{'px':str(bid-.02),'sz':'10'}]
                asks=[{'px':str(ask),'sz':'100' if short else '1'},{'px':str(ask+.02),'sz':'10'}]
            else:
                bids=[{'px':str(bid),'sz':'1'},{'px':str(bid-.02),'sz':'100'}]
                asks=[{'px':str(ask),'sz':'1'},{'px':str(ask+.02),'sz':'100'}]
            payload={'coin':coin,'time':now,'levels':[bids,asks]}
        elif kind=='candle':
            payload=[]
            for i in range(22):
                c=100+(.2 if coin=='BTC' else -.2 if short else 0)*(i-21)
                payload.append({'s':coin,'i':'1m','t':minute-(22-i)*60000,'o':c,'h':c+.1,'l':c-.1,'c':c,'v':3})
        elif kind=='activeAssetCtx':
            payload={'coin':coin,'ctx':{'markPx':str(mid),'oraclePx':str(mid)}}
        elif kind=='trades':
            payload=[{'coin':coin,'time':now,'tid':int(now//1000),'side':'B','px':str(mid),'sz':'2'}]
        else:raise AssertionError(kind)
        ws.send(json.dumps({'channel':kind,'data':payload}))
    def route(ws):
        subs=[];sockets.append((ws,subs))
        def recv(raw):
            msg=json.loads(raw)
            if msg.get('method')=='subscribe':
                subs.append(msg['subscription']);publish(ws,subs[-1])
            elif msg.get('method')=='ping':
                for s in subs:publish(ws,s)
        ws.on_message(recv)
    def export():
        wait_dom(page,"!document.querySelector('#paper-export').disabled")
        with page.expect_download() as d:page.locator('#paper-export').click()
        return json.loads(Path(d.value.path()).read_text())
    def near(a,b):return math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-8)
    try:
        page.route_web_socket('wss://api.hyperliquid.xyz/ws',route)
        page.route('https://api.hyperliquid.xyz/info',lambda r:r.fulfill(status=503,body='fixture unavailable',headers={'access-control-allow-origin':'*'}))
        page.goto('http://127.0.0.1:8871/')
        wait_dom(page,"document.querySelector('#status').textContent.includes('LIVE MIDS / BOOK LIVE')")
        page.locator('[data-workspace=paper]').click()
        wait_dom(page,"!document.querySelector('#paper-policy').disabled")
        page.locator('#paper-policy').select_option('baseline-both')
        wait_dom(page,"document.querySelector('#paper-policy').value==='baseline-both' && !document.querySelector('#paper-start').disabled")
        page.locator('#paper-start').click()
        wait_dom(page,"document.querySelectorAll('#paper-positions tr').length===2")
        entered=export();positions={p['coin']:p for p in entered['positions']}
        assert set(positions)=={'BTC','ETH'} and positions['BTC']['direction']=='long' and positions['ETH']['direction']=='short',positions
        assert positions['BTC']['entry']>100.05 and positions['ETH']['entry']<99.95
        assert near(entered['cash']+sum(p['cost'] for p in positions.values()),10000)
        assert all(250<=p['cost']<=251 for p in positions.values())
        assert entered['enabled'] and entered['equity']<10000
        if evidence:page.screenshot(path=str(evidence/'scanner-mixed-direction-entries.png'),full_page=True)
        page.reload();page.locator('[data-workspace=paper]').click()
        wait_dom(page,"document.querySelectorAll('#paper-positions tr').length===2 && document.querySelector('#paper-status').textContent.includes('PAUSED')")
        recovered=export();assert not recovered['enabled']
        assert {p['coin']:p['id'] for p in recovered['positions']}=={c:p['id'] for c,p in positions.items()}
        assert near(recovered['cash'],entered['cash'])
        phase['value']='exit'
        ws,subs=sockets[-1]
        for sub in subs:publish(ws,sub)
        wait_dom(page,"document.querySelectorAll('#paper-positions tr').length===0 && document.querySelectorAll('#paper-closed tr').length===2")
        result=export();closed={p['coin']:p for p in result['closed']}
        assert closed['BTC']['pnl']>0 and closed['ETH']['pnl']<0
        for coin,c in closed.items():
            v=positions[coin]
            expected=v['quantity']*(v['entry']*(1-.0005)-c['exit']*(1+.0005)) if c['direction']=='short' else v['quantity']*c['exit']*(1-.0005)-v['cost']
            assert near(c['pnl'],expected),(coin,c,expected)
        assert near(result['cash'],10000+sum(c['pnl'] for c in closed.values()))
        assert near(result['equity'],result['cash']) and not result['enabled']
        page.reload();page.locator('[data-workspace=paper]').click()
        wait_dom(page,"document.querySelectorAll('#paper-closed tr').length===2 && document.querySelector('#paper-status').textContent.includes('PAUSED')")
        final=export();assert final['closed']==result['closed'] and near(final['cash'],result['cash'])
        assert not final['positions'] and not errors,errors
        if evidence:
            page.screenshot(path=str(evidence/'scanner-mixed-direction-exits.png'),full_page=True)
            (evidence/'directional-paper-lifecycle.json').write_text(json.dumps({'source':'synthetic deterministic market fixture, actual browser state and exports','entries':entered,'recovered':recovered,'exits':result,'final':final,'no_exchange_orders':True},indent=2))
        print('PASS: scanner-generated mixed long/short entries, multi-level depth, fees, restart pause, opposite P&L and durable exits')
    finally:context.close()
