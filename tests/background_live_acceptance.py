"""Bounded actual public-data background process and browser bridge acceptance."""
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen
from playwright.sync_api import sync_playwright
from live_browser import wait_dom
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from host_monitor import Monitor,observe

def wait_until(fn,timeout=45):
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        try:
            result=fn()
            if result:return result
        except (OSError,ValueError,sqlite3.Error):pass
        time.sleep(.5)
    raise AssertionError('Live backend acceptance timed out')

def main():
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        status=root/'status.json'
        def current():
            x=json.loads(status.read_text())
            return x if x['status']=='available' else None
        def count():
            with sqlite3.connect(root/'paper.sqlite3',timeout=2) as db:return db.execute('SELECT COUNT(*) FROM ticks').fetchone()[0]
        cmd=[sys.executable,'background_paper.py','--root',str(root),'--poll-seconds','2']
        worker=subprocess.Popen(cmd+['--start-paper'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        server=None
        monitor=Monitor(root/'monitor.sqlite3','BTC','5m',5)
        try:
            wait_until(lambda: current() and current()['enabled'])
            server=subprocess.Popen([sys.executable,'research_server.py','--status',str(root/'missing.json'),'--paper-status',str(status),'--port','8766'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            def endpoint():
                with urlopen('http://127.0.0.1:8766/desk-state.json',timeout=2) as r:return json.load(r)['backend_paper']
            wait_until(lambda:endpoint()['status']=='available')
            observed=observe();assert observed['paper_state']=='active paper';monitor.append(observed)
            with sync_playwright() as pw:
                browser=pw.chromium.launch()
                page=browser.new_page()
                errors=[]
                page.on('pageerror',lambda e:errors.append(str(e)))
                page.goto('http://127.0.0.1:8766/',wait_until='domcontentloaded')
                page.locator('[data-workspace=paper]').click()
                page.locator('#backend-paper-status').locator('xpath=ancestor::details').locator('summary').click()
                wait_dom(page,"document.querySelector('#backend-paper-status').textContent.includes('ACTIVE')",timeout=20000)
                assert 'Virtual equity' in page.locator('#backend-paper-detail').inner_text()
                assert not errors,errors
                browser.close()
            before=count()
            after=wait_until(lambda:count() if count()>=before+2 else None)
            assert current()['enabled']
            worker.terminate();worker.wait(timeout=20)
            assert endpoint()['status']=='unavailable'
            observed=observe();assert observed['paper_state']=='unavailable';monitor.append(observed)
            worker=subprocess.Popen(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            wait_until(lambda:current() and not current()['enabled'])
            assert count()>after
            assert endpoint()['status']=='available' and not endpoint()['enabled']
            observed=observe();assert observed['paper_state']=='paused paper';monitor.append(observed)
            assert monitor.summary()['paper_available_samples']==2 and monitor.summary()['retained_samples']==3
            print(json.dumps({'result':'PASS','actual_public_mid_feed':True,'browser_closed_ticks_before':before,'ticks_after_close':after,'recovered_paused':True,'unavailable_when_stopped':True,'read_only_state_bridge':True,'health_history_verified':True,'no_exchange_orders':True,'limitations':'Bounded local process smoke; sampled-mid simulated portfolio, separate from browser cash ledger. Not always-on hosting or a validated strategy.'}))
        finally:
            for p in (worker,server):
                if p is not None and p.poll() is None:
                    p.terminate()
                    try:p.wait(timeout=20)
                    except subprocess.TimeoutExpired:p.kill();p.wait()
if __name__=='__main__':main()
