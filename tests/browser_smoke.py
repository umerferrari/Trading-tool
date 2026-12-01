"""Playwright fixture smoke test. No exchange connection or actual orders."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from urllib.request import urlopen
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
COINS = ('BTC', 'ETH', 'SOL', 'HYPE', 'AVAX')


def fixture(ws, fixed_now=None):
    subs = []

    def publish(sub):
        now = fixed_now if fixed_now is not None else int(time.time() * 1000)
        minute = now // 60000 * 60000
        kind, coin = sub['type'], sub.get('coin')
        if kind == 'allMids':
            payload = {'mids': {c: '100' for c in COINS}}
        elif kind == 'l2Book':
            payload = {'coin': coin, 'time': now, 'levels': [
                [{'px': '99', 'sz': '1000'}], [{'px': '101', 'sz': '1000'}]]}
        elif kind == 'activeAssetCtx':
            payload = {'coin': coin, 'ctx': {'markPx': '100.25', 'oraclePx': '100.50'}}
        elif kind == 'candle':
            payload = [{'s': coin, 'i': '1m', 't': minute-(22-i)*60000,
                        'o': 100+i, 'h': 103+i, 'l': 99+i, 'c': 101+i+(i % 2), 'v': 3}
                       for i in range(22)]
        elif kind == 'trades':
            payload = [{'coin': coin, 'time': now, 'tid': 42, 'side': 'B', 'px': '100', 'sz': '2'}]
        else:
            raise AssertionError(f'Unexpected subscription: {kind}')
        ws.send(json.dumps({'channel': kind, 'data': payload}))

    def receive(raw):
        msg = json.loads(raw)
        if msg.get('method') == 'subscribe':
            subs.append(msg['subscription'])
            publish(subs[-1])
        elif msg.get('method') == 'ping':
            for sub in subs:
                publish(sub)

    ws.on_message(receive)


def wait_dom(page, expression, timeout=30000):
    """Poll a direct browser evaluation; retain the page's strict CSP."""
    end = time.monotonic() + timeout / 1000
    while time.monotonic() < end:
        if page.evaluate("() => (" + expression + ")"):
            return
        page.wait_for_timeout(100)
    raise AssertionError("DOM condition timed out: " + expression)


def main():
    proc = subprocess.Popen([sys.executable, '-m', 'http.server', '8871', '--bind', '127.0.0.1',
                             '--directory', str(ROOT/'docs')])
    try:
        for _ in range(40):
            try:
                with urlopen('http://127.0.0.1:8871/', timeout=1):
                    break
            except OSError:
                time.sleep(.1)
        else:
            raise RuntimeError('Fixture server not reachable')
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            context = browser.new_context(viewport={'width': 1440, 'height': 1000})
            page = context.new_page()
            evidence = Path(os.environ['QA_EVIDENCE_DIR']) if os.environ.get('QA_EVIDENCE_DIR') else None
            if evidence:
                evidence.mkdir(parents=True, exist_ok=True)
                page.add_init_script("window.qaLongTasks=[];try{new PerformanceObserver(l=>window.qaLongTasks.push(...l.getEntries().map(e=>e.duration))).observe({type:'longtask',buffered:true})}catch{}")
            errors = []
            page.on('pageerror', lambda err: errors.append(str(err)))
            sockets = []
            hold_reconnect = False

            def route(ws):
                sockets.append(ws)
                if not hold_reconnect: fixture(ws)

            page.route_web_socket('wss://api.hyperliquid.xyz/ws', route)
            page.route('https://api.hyperliquid.xyz/info', lambda r: r.fulfill(status=503, headers={'access-control-allow-origin':'*'}, body='unavailable fixture'))
            page.route('https://api.hyperliquid.xyz/info', lambda r: r.fulfill(json={'universe':[{'name':c,'szDecimals':3} for c in COINS]}, headers={'access-control-allow-origin':'*'}) if r.request.post_data_json.get('type')=='meta' else r.fulfill(status=503, headers={'access-control-allow-origin':'*'}, body='unavailable fixture'))
            page.add_init_script("""if(!localStorage.getItem('ferrari-quant-paper-v1-indexeddb')&&!localStorage.getItem('ferrari-quant-paper-v1'))localStorage.setItem('ferrari-quant-paper-v1',JSON.stringify({version:1,paper:{cash:10000,positions:{},closed:[],last:{},enabled:false,halted:false,peak:10000,status:'PAUSED',events:[{time:0,message:'legacy migration fixture'}],nextId:1}}));""")
            page.goto('http://127.0.0.1:8871/')
            wait_dom(page, "document.querySelector('#status').textContent.includes('LIVE MIDS / BOOK LIVE')")
            assert page.locator('#quality tr').count()==0 and page.locator('#corr tr').count()==0
            page.locator('[data-workspace=health]').click()
            wait_dom(page, "[...document.querySelectorAll('#quality tr')].filter(r=>r.textContent.includes('READY')).length===5")
            assert page.locator('#corr tr').count()==0
            page.locator('[data-workspace=overview]').click()
            wait_dom(page, "document.querySelector('#q-mark').textContent==='100.25' && document.querySelector('#q-last').textContent==='100'")
            assert page.locator('#price').inner_text()=='100'
            assert 'exchange event time' in page.locator('#price-age').inner_text()
            wait_dom(page, "document.querySelector('#render-timing').textContent.includes('quote DOM update')")
            page.locator('#price-type').select_option('mid')
            assert 'receipt time' in page.locator('#price-age').inner_text()
            page.locator('#price-type').select_option('last')
            assert 'No paper levels' in page.locator('#chart-levels').inner_text()
            assert page.locator('a.skip-link').get_attribute('href')=='#desk-main'
            page.locator('a.skip-link').focus()
            page.keyboard.press('Enter')
            assert page.evaluate("document.activeElement.id==='desk-main'")
            wait_dom(page, "document.querySelector('#precision-status').textContent.includes('Exchange metadata:')")
            assert page.locator('#watchlist tr').count()==5
            page.locator('#decision-evidence summary').click()
            assert page.locator('#decision-market').inner_text().startswith('BTC')
            assert page.locator('#decision-checks tr').count()>0
            assert 'Market integrity' in page.locator('#decision-checks').inner_text()
            assert 'BLOCKED' in page.locator('#decision-checks').inner_text()
            page.locator('#decision-evidence summary').click()
            # Previous page run with a pending observation, still inside the fixture's retained history.
            await_seed = """async () => {
              const db=await new Promise((resolve,reject)=>{const r=indexedDB.open('ferrari-opportunity-archive');r.onupgradeneeded=()=>r.result.createObjectStore('runs',{keyPath:'id'});r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(r.error);});
              const firstSeen=Math.floor(Date.now()/60000)*60000-8*60000+1;
              await new Promise((resolve,reject)=>{const tx=db.transaction('runs','readwrite');tx.objectStore('runs').put({id:'qa-prior-run',updated:firstSeen,events:[{id:'qa-prior-observation',event:'DETECTED',coin:'BTC',firstSeen,entry:100}],outcomes:[]});tx.oncomplete=resolve;tx.onabort=()=>reject(tx.error);tx.onerror=()=>reject(tx.error);});
              db.close();
            }"""
            page.evaluate(await_seed)
            page.reload()
            wait_dom(page, "document.querySelector('#status').textContent.includes('LIVE MIDS / BOOK LIVE')")
            wait_dom(page, "document.querySelector('#journal-history').textContent.includes('1 observed')",timeout=30000)
            if os.environ.get('REQUIRE_PRO_CHART') == '1':
                wait_dom(page, "document.querySelector('#chart-engine').value==='professional' && document.querySelector('#pro-chart canvas')!==null")
                page.locator('#chart-period').select_option('5')
                wait_dom(page, "document.querySelector('#pro-chart-detail').textContent.includes('BTC ·')")
                assert page.locator('#chart-in').is_enabled() and page.locator('#chart-reset').is_enabled()
                page.locator('#chart-in').click()
                page.locator('#chart-reset').click()
                page.locator('#chart-engine').select_option('canvas')
                assert page.locator('#candle').is_visible()
            if evidence:
                page.screenshot(path=str(evidence/'overview-desktop.png'), full_page=True)
            page.locator('#overview-settings summary').click()
            page.locator('#pref-watchlist-panel').uncheck()
            assert page.locator('#watchlist-panel').is_hidden()
            page.locator('[data-workspace=markets]').click()
            assert page.locator('#watchlist-panel').is_visible()
            page.locator('[data-workspace=overview]').click()
            assert page.locator('#watchlist-panel').is_hidden()
            page.locator('#pref-watchlist-panel').check()
            assert page.locator('#watchlist-panel').is_visible()
            page.locator('#overview-settings summary').click()
            page.locator('#watchlist button[data-coin=ETH]').click()
            assert page.locator('#coin').input_value()=='ETH'
            page.locator('#watchlist button[data-coin=BTC]').click()
            page.locator('#watchlist-sort').select_option('spread')
            page.locator('#chart-period').select_option('5')
            wait_dom(page, "document.querySelector('#chart-detail').textContent.includes('BTC ·')")
            page.locator('#chart-in').click()
            page.locator('#chart-reset').click()
            page.locator('#chart-period').select_option('1')
            page.locator('#candle').focus()
            page.keyboard.press('+')
            page.locator('#strategy-context').locator('xpath=ancestor::details').locator('summary').click()
            assert page.locator('#strategy-context tr').count()==5
            assert 'UNAVAILABLE' in page.locator('#strategy-context').inner_text()
            page.locator('#strategy-context').locator('xpath=ancestor::details').locator('summary').click()
            page.locator('#session-journal summary').click()
            with page.expect_download() as journal_dl:
                page.locator('#journal-export').click()
            assert journal_dl.value.suggested_filename=='ferrari-opportunity-journal.json'
            exported=json.loads(Path(journal_dl.value.path()).read_text())
            assert isinstance(exported['runs'],list) and 'outcomes' in exported['runs'][0]
            recovered=next(x for x in exported['runs'] if x['id']=='qa-prior-run')
            assert recovered['outcomes'][0]['status']=='OBSERVED' and recovered['outcomes'][0]['close']>100
            wait_dom(page, "!document.querySelector('#journal-storage').textContent.includes('Opening')")
            page.locator('#session-journal summary').click()

            page.locator('#price-type').select_option('mark')
            assert page.locator('#price').inner_text()=='100.25'
            page.locator('#price-type').select_option('last')
            assert page.locator('#opportunities tr').count()==5
            wait_dom(page, "document.querySelector('#raw-tape-status').textContent.includes('Local archive:')")
            wait_dom(page, "new Promise(resolve=>{const r=indexedDB.open('ferrari-raw-tape-v1',1);r.onsuccess=()=>{const db=r.result;const q=db.transaction('events').objectStore('events').getAll();q.onsuccess=()=>{const found=q.result.some(x=>x.kind==='trades'&&JSON.parse(x.raw).channel==='trades');db.close();resolve(found)};q.onerror=()=>{db.close();resolve(false)}};r.onerror=()=>resolve(false)})", timeout=15000)
            page.locator('[data-workspace=markets]').click()
            page.locator('#raw-tape-replay').locator('xpath=ancestor::details').locator('summary').click()
            page.locator('#raw-tape-replay').click()
            wait_dom(page, "document.querySelector('#raw-tape-replay-status').textContent.includes('Retained diagnostic replay:')")
            page.locator('[data-workspace=overview]').click()
            wait_dom(page, "document.querySelector('#chart-profile').textContent.includes('cache hits')")
            stats=page.evaluate("""() => {const p=document.querySelector('#chart-profile'),sel=document.querySelector('#price-type');const stamp=Math.floor(Date.now()/60000);const before=p.textContent;sel.dispatchEvent(new Event('change'));const a=p.textContent;sel.dispatchEvent(new Event('change'));return {a,b:p.textContent,before,same:stamp===Math.floor(Date.now()/60000)}}""")
            if stats['same']:
                import re
                a1=re.search(r'Canvas (\d+) draws / (\d+) skips · Professional (\d+) conversions / (\d+) series writes',stats['a'])
                a2=re.search(r'Canvas (\d+) draws / (\d+) skips · Professional (\d+) conversions / (\d+) series writes',stats['b'])
                assert a1 and a2 and a1[1]==a2[1] and int(a2[2])>int(a1[2]) and a1[3]==a2[3] and a1[4]==a2[4]
            retained=page.evaluate("""async () => {const {openArchive,saveRun,readArchiveInfo}=await import('/opportunity-archive.mjs');const {openTapeArchive,appendTape,readTape}=await import('/raw-tape-archive.mjs');const db=await openArchive(indexedDB,'qa-retention');for(let i=0;i<22;i++)await saveRun(db,{id:'r'+i,updated:i+1,events:[],observations:[],known:[],outcomes:[]});let rejected=false;try{await saveRun(db,{id:'bad',updated:1000,events:[()=>{}]});}catch{rejected=true;}const x=await readArchiveInfo(db);if(!rejected||x.runs.some(r=>r.id==='bad'))throw Error('Failed archive write changed committed records');let aborted=false;const original=IDBObjectStore.prototype.put;IDBObjectStore.prototype.put=function(value,...rest){const req=original.call(this,value,...rest);if(this.name==='runs'&&value?.id==='abort-run'){const tx=this.transaction;req.addEventListener('success',()=>tx.abort(),{once:true});}return req;};try{await saveRun(db,{id:'abort-run',updated:2000,events:[],observations:[],known:[],outcomes:[]});}catch{aborted=true;}finally{IDBObjectStore.prototype.put=original;}const after=await readArchiveInfo(db);if(!aborted||JSON.stringify(after)!==JSON.stringify(x))throw Error('Aborted archive transaction changed committed data or eviction counter');db.close();const raw=await openTapeArchive(indexedDB,'qa-raw-retention');await appendTape(raw,Array.from({length:1002},(_,i)=>({run:'qa',kind:'attempt',received:i,raw:null})));const r=await readTape(raw);raw.close();return {runs:x.runs.length,evicted:x.evictedRuns,first:x.runs[0].id,raw:r.retained,rawEvicted:r.evicted,rawFirst:r.records[0].received};}""")
            assert retained=={'runs':20,'evicted':2,'first':'r21','raw':1000,'rawEvicted':2,'rawFirst':2}
            assert 'WAIT' in page.locator('#opportunities').inner_text()
            assert page.locator('#paper-panel').is_hidden()
            page.locator('[data-workspace=paper]').click()
            assert page.locator('#market-panel').is_hidden() and page.locator('#paper-panel').is_visible()
            page.locator('[data-workspace=overview]').click()
            assert 'HYPERLIQUID%3ABTCUSDC.P' in page.locator('#tv-symbol').get_attribute('href')
            page.locator('[data-workspace=analytics]').click()
            wait_dom(page, "document.querySelector('#corr tr td:nth-child(2)')?.textContent==='1'")
            page.locator('#notional').select_option('50000')
            wait_dom(page, "document.querySelector('#liquidity').textContent.includes('100%')")
            with page.expect_download() as dl:
                page.locator('#export').click()
            assert dl.value.suggested_filename == 'ferrari-quant-research.json'
            data = json.loads(Path(dl.value.path()).read_text())
            assert data['notional'] == 50000 and len(data['markets']) == 5
            page.locator('[data-workspace=research]').click()
            page.route('**/public-research-ETH.json', lambda r: r.fulfill(json={'schema':1,'status':'unavailable','market':'ETH','collected_at_ms':int(time.time()*1000)}))
            page.locator('#public-coin').select_option('ETH')
            wait_dom(page, "document.querySelector('#public-status').textContent.includes('UNAVAILABLE')")
            if evidence:
                page.screenshot(path=str(evidence/'research-desktop.png'), full_page=True)
            page.locator('#model-file').set_input_files({'name':'invalid.json','mimeType':'application/json','buffer':b'{}'})
            wait_dom(page, "document.querySelector('#model-status').textContent.includes('Invalid report')")
            page.locator('#model-clear').click()
            assert page.locator('#model-status').inner_text() == 'No report loaded'
            assert page.locator('#model-status').get_attribute('data-state')=='empty'
            page.locator('#continuous-refresh').click()
            wait_dom(page, "document.querySelector('#continuous-status').textContent.includes('UNAVAILABLE')")
            page.locator('#inference-file').set_input_files({'name':'invalid.json','mimeType':'application/json','buffer':b'{}'})
            wait_dom(page, "document.querySelector('#inference-status').textContent.includes('Invalid')")
            page.locator('#inference-clear').click()
            assert page.locator('#inference-status').inner_text()=='No snapshot loaded'
            assert page.locator('#inference-status').get_attribute('data-state')=='empty'
            # Populated research fixtures, explicitly not real model acceptance.
            base_score={'brier':.25,'ece':.1,'log_loss':.7,'n':50}
            report={'status':'candidate only / no automatic promotion','models':['XGBoost','LightGBM'],'provenance':'synthetic fixture','data_sha256':'a'*64,'split':{'train':[20,139,120],'calibration':[141,180,40],'validation':[182,220,39],'holdout':[222,271,50]},'scores':{'raw':base_score,'base_rate':base_score,'calibrated':{**base_score,'brier':.2}},'holdout':{'trades':30,'net_fixed_notional':.02,'max_drawdown':.01},'threshold':.6,'cost_bps':12,'model_disagreement_mean':.1,'research_gates':{'positive_net':True,'beats_base_brier':True,'minimum_holdout_trades':True,'drawdown_under_5pct':True},'gates_passed':True}
            page.locator('#model-file').set_input_files({'name':'fixture.json','mimeType':'application/json','buffer':json.dumps(report).encode()})
            wait_dom(page, "document.querySelector('#model-status').dataset.state==='ready'")
            closed=int(time.time()*1000)//300000*300000
            snapshot={'market':'BTC','interval':'5m','closed_at_ms':closed,'target_close_ms':closed+300000,'generated_at_ms':closed,'probability_up':.6,'raw_xgboost':.7,'raw_lightgbm':.5,'disagreement':.2,'research_gates_passed':False,'data_sha256':'a'*64}
            page.locator('#inference-file').set_input_files({'name':'fixture-inference.json','mimeType':'application/json','buffer':json.dumps(snapshot).encode()})
            wait_dom(page, "document.querySelector('#inference-status').dataset.state==='ready'")
            page.route('**/public-research-BTC.json',lambda r:r.fulfill(json={'schema':1,'status':'historical candidate only','market':'BTC','interval':'5m','as_of_ms':closed,'collected_at_ms':closed,'report':{**report,'provenance':f'Hyperliquid public closed candles BTC 5m 0..{closed}'}}))
            page.locator('#public-coin').select_option('BTC')
            wait_dom(page, "document.querySelector('#public-status').dataset.state==='ready'")
            if evidence:
                for width,height in [(1440,1000),(768,1024),(390,844)]:
                    page.set_viewport_size({'width':width,'height':height})
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                    page.screenshot(path=str(evidence/f'research-populated-{width}.png'),full_page=True)
                page.set_viewport_size({'width':1440,'height':1000})
            page.locator('#model-clear').click()
            page.locator('#inference-clear').click()
            page.locator('[data-workspace=health]').click()
            page.locator('#reference-panel summary').click()
            start=int(time.time()*1000)//60000*60000-120000
            def ref_route(route):
                req=route.request.post_data_json
                if req.get('type')=='candleSnapshot' and req.get('req',{}).get('startTime')==start:
                    route.fulfill(json=[{'s':'BTC','i':'1m','t':start+i*60000,'T':start+(i+1)*60000-1,'c':'100'} for i in range(2)],headers={'access-control-allow-origin':'*'})
                else:route.fallback()
            page.route('https://api.hyperliquid.xyz/info',ref_route)
            csv=f'time,close\n{start},100.00\n{start+60000},101\n'
            page.locator('#reference-file').set_input_files({'name':'reference.csv','mimeType':'text/csv','buffer':csv.encode()})
            assert page.locator('#reference-compare').is_disabled()
            page.locator('#reference-confirm').check()
            page.locator('#reference-compare').click()
            wait_dom(page, "document.querySelector('#reference-status').textContent.includes('Compared 2 · exact 1 · different 1')")
            with page.expect_download() as ref_dl:page.locator('#reference-export').click()
            ref_result=json.loads(Path(ref_dl.value.path()).read_text())
            assert ref_result['exact_matches']==1 and ref_result['different']==1
            page.locator('[data-workspace=paper]').click()
            wait_dom(page, "localStorage.getItem('ferrari-quant-paper-v1-indexeddb')==='1'")
            assert 'legacy migration fixture' in page.locator('#paper-events').inner_text()
            page.locator('#paper-policy').select_option('adaptive')
            wait_dom(page, "document.querySelector('#paper-policy').value==='adaptive' && !document.querySelector('#paper-policy').disabled")
            page.locator('#paper-start').click()
            wait_dom(page, "document.querySelector('#paper-status').textContent.includes('PAPER ACTIVE')")
            assert page.locator('#paper-policy').is_disabled()
            page.locator('#paper-pause').click()
            wait_dom(page, "document.querySelector('#paper-status').textContent.includes('PAUSED')")
            with page.expect_download() as paper_dl:
                page.locator('#paper-export').click()
            assert paper_dl.value.suggested_filename == 'ferrari-paper-session.json'
            page.locator('#paper-halt').click()
            wait_dom(page, "document.querySelector('#paper-status').textContent.includes('HALTED')")
            assert page.locator('#paper-start').is_disabled()
            page.reload()
            page.locator('[data-workspace=paper]').click()
            wait_dom(page, "document.querySelector('#paper-status').textContent.includes('HALTED')")
            assert page.locator('#paper-policy').input_value()=='adaptive'
            assert page.locator('#paper-start').is_disabled()
            second = page.context.new_page()
            second.route_web_socket('wss://api.hyperliquid.xyz/ws', fixture)
            second.route('https://api.hyperliquid.xyz/info', lambda r: r.fulfill(status=503, headers={'access-control-allow-origin':'*'}, body='unavailable fixture'))
            second.goto('http://127.0.0.1:8871/')
            wait_dom(second, "document.querySelector('#paper-status').textContent.includes('locked by another tab')")
            wait_dom(second, "document.querySelector('#journal-storage').textContent.includes('Read-only archive')")
            assert second.locator('#paper-start').is_disabled()
            second.close()
            wait_dom(page, "document.querySelector('#status').textContent.includes('LIVE MIDS / BOOK LIVE')")
            page.locator('[data-workspace=overview]').click()
            page.locator('#coin').select_option('ETH')
            assert 'ETH' in page.locator('#snapshot').inner_text()
            page.set_viewport_size({'width': 390, 'height': 844})
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            assert page.get_by_role('table',name='Paper setup candidates').get_by_role('row').count()==6
            page.set_viewport_size({'width':320,'height':844})
            page.evaluate("document.documentElement.style.fontSize='200%'")
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            page.evaluate("document.documentElement.style.fontSize=''")
            page.set_viewport_size({'width':390,'height':844})
            assert page.evaluate("[...document.querySelectorAll('[data-workspace]')].every(b=>{const r=b.getBoundingClientRect();return r.left>=0&&r.right<=innerWidth&&r.width>0&&r.height>=44})")
            assert not page.locator('#feed-diagnostics').evaluate('(d)=>d.open')
            page.locator('#feed-diagnostics summary').click()
            assert page.locator('#reconcile-now').is_visible()
            page.locator('#feed-diagnostics summary').click()
            assert page.locator('#reconcile-now').is_hidden()
            page.locator('[data-workspace=paper]').click()
            regions=page.locator('.paper-table-region')
            assert regions.count()==2
            for region in regions.all():
                assert region.get_attribute('tabindex')=='0' and region.get_attribute('aria-labelledby')
                region.focus()
                assert region.evaluate('(r)=>document.activeElement===r')
                assert region.evaluate('(r)=>r.getBoundingClientRect().right<=innerWidth')
            page.locator('[data-workspace=overview]').click()
            if evidence:
                page.screenshot(path=str(evidence/'overview-mobile.png'), full_page=True)
                stats=page.evaluate("({viewport:{width:innerWidth,height:innerHeight},longTaskMs:window.qaLongTasks||[],domNodes:document.querySelectorAll('*').length,navigation:performance.getEntriesByType('navigation').map(x=>({domContentLoaded:x.domContentLoadedEventEnd,load:x.loadEventEnd}))})")
                (evidence/'fixture-performance.json').write_text(json.dumps(stats,indent=2))
            page.locator('[data-workspace=analytics]').click()
            wait_dom(page, "!document.querySelector('#export').disabled")
            # Hold incoming data on automatic retries until the explicit user reconnect.
            # Record the disconnect transition before the one-second retry, without weakening the assertion.
            page.evaluate("""() => {window.qaDisconnect=null;const status=document.querySelector('#status');new MutationObserver(()=>{if(status.textContent==='DISCONNECTED')window.qaDisconnect={state:status.dataset.state,price:document.querySelector('#price').textContent,exportDisabled:document.querySelector('#export').disabled};}).observe(status,{childList:true,subtree:true,attributes:true});}""")
            hold_reconnect = True
            sockets[-1].close()
            wait_dom(page, 'window.qaDisconnect!==null')
            assert page.evaluate('window.qaDisconnect')=={'state':'unavailable','price':'—','exportDisabled':True}
            assert page.locator('#export').is_disabled()
            hold_reconnect = False
            page.locator('#reconnect').click()
            wait_dom(page, "document.querySelector('#status').textContent.includes('LIVE MIDS / BOOK LIVE')")
            page.locator('[data-workspace=overview]').click()
            from keyboard_walkthrough import keyboard_walkthrough
            keyboard_walkthrough(browser,fixture,wait_dom,evidence)
            from directional_paper_acceptance import directional_paper_acceptance
            directional_paper_acceptance(browser,wait_dom,evidence)
            if evidence and os.environ.get('QA_AXE_PATH'):
                from accessibility_audit import audit
                audit(page,evidence,Path(os.environ['QA_AXE_PATH']).resolve())
            if os.environ.get('REQUIRE_PRO_CHART') == '1':
                from chart_overlay_acceptance import chart_overlay_acceptance
                chart_overlay_acceptance(browser,fixture,wait_dom,evidence)
            assert not errors, errors
            print('PASS: fixture data, analytics, export, mobile layout, disconnect, reconnect')
            browser.close()
    finally:
        proc.terminate()
        proc.wait()


if __name__ == '__main__':
    main()
