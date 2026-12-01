"""Bounded real public-data worker/restart/API acceptance. No order execution. MIT."""
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from host_monitor import Monitor,observe
from prospective_review import export_review,verify_review
from urllib.request import urlopen, Request
from urllib.error import HTTPError

def main():
    with tempfile.TemporaryDirectory(prefix='quant-live-') as tmp:
        root=Path(tmp)
        cmd=[sys.executable,'continuous.py','--root',str(root),'--coin','BTC','--interval','1m','--once']
        status=root/'status.json'
        def cycle():
            subprocess.run(cmd,check=True,timeout=50,stdout=subprocess.DEVNULL)
            return json.loads(status.read_text())
        # Run with a frozen candidate and restart the process for each cycle.
        deadline=time.monotonic()+150
        first=None
        while time.monotonic()<deadline:
            try:
                x=cycle()
                if x.get('inference') is not None:
                    first=x
                    break
            except subprocess.CalledProcessError:
                pass
            time.sleep(5)
        assert first is not None,'No live prospective prediction'
        model=first['model_id']
        target=first['inference']['target_close_ms']
        assert first['inference']['generated_at_ms']<target
        assert first['inference']['explanation'] is not None
        deadline=time.monotonic()+150
        latest=None
        while time.monotonic()<deadline:
            try:
                x=cycle()
                assert x['model_id']==model,'Model changed on restart'
                if x['validation']['resolved']>=1:
                    latest=x
                    break
            except subprocess.CalledProcessError:
                pass
            time.sleep(5)
        assert latest is not None,'No prospective outcome resolved before timeout'
        with sqlite3.connect(root/'ledger.sqlite3') as db:
            rows=db.execute('SELECT closed,target,generated,realized FROM predictions ORDER BY closed').fetchall()
            recorded=db.execute('SELECT payload FROM prediction_explanations WHERE closed=?',(first['inference']['closed_at_ms'],)).fetchone()
        assert recorded and json.loads(recorded[0])==first['inference']['explanation']
        assert all(c<=g<t for c,t,g,r in rows)
        assert any(t==target and r is not None for c,t,g,r in rows)
        assert latest['validation']['automatic_promotion'] is False
        quality=latest['validation']['quality']
        assert quality['resolved']==latest['validation']['resolved']
        assert quality['expected_matured']==quality['matured_recorded']+quality['missing_prediction_windows']
        assert quality['matured_recorded']==quality['resolved']+quality['expired_unresolved']
        assert 0<quality['resolved_coverage']<=1
        evidence=Path(os.environ.get('QA_WORKER_EVIDENCE_DIR',str(root/'review-evidence')));evidence.mkdir(parents=True,exist_ok=True)
        review=export_review(root,evidence/'prospective-review');assert verify_review(evidence/'prospective-review')==review and review['coverage']['resolved']>=1 and not review['independent_acceptance']
        monitor=Monitor(evidence/'health.sqlite3','BTC','1m',5)
        server=subprocess.Popen([sys.executable,'research_server.py','--status',str(status),'--port','8766'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            deadline=time.monotonic()+10
            while True:
                try:
                    with urlopen('http://127.0.0.1:8766/continuous-status.json',timeout=2) as r:
                        payload=json.load(r)
                    break
                except OSError:
                    if time.monotonic()>deadline:raise
                    time.sleep(.2)
            assert payload['model_id']==model and payload['validation']['resolved']>=1
            assert payload['status']=='shadow research only'
            sample=observe(8766,'BTC','1m');monitor.append(sample);assert sample['research_state']=='healthy heartbeat' and sample['model_id']==model
            try:
                urlopen(Request('http://127.0.0.1:8766/continuous-status.json',headers={'Host':'untrusted.example'}),timeout=2)
                raise AssertionError('Host protection failed')
            except HTTPError as e:
                assert e.code==403
            from playwright.sync_api import sync_playwright
            with sync_playwright() as pw:
                browser=pw.chromium.launch(headless=True)
                page=browser.new_page()
                errors=[]
                page.on('pageerror',lambda e:errors.append(str(e)))
                page.goto('http://127.0.0.1:8766/',wait_until='domcontentloaded')
                page.locator('[data-workspace=research]').click()
                from live_browser import wait_dom
                wait_dom(page,"document.querySelector('#continuous-status').textContent.includes('SHADOW RESEARCH')",timeout=20000)
                assert 'Resolved ' in page.locator('#continuous-detail').inner_text()
                assert 'Matured coverage ' in page.locator('#continuous-detail').inner_text()
                assert 'Expired unresolved ' in page.locator('#continuous-detail').inner_text()
                assert not errors,errors
                browser.close()
        finally:
            server.terminate()
            server.wait(timeout=10)
        time.sleep(.05);off=observe(8766,'BTC','1m');monitor.append(off);assert not off['endpoint_reachable']
        health_report=monitor.summary();assert health_report['research_healthy_samples']==1 and health_report['retained_samples']==2
        (evidence/'health-summary.json').write_text(json.dumps(health_report,indent=2,allow_nan=False))
        print(json.dumps({'result':'PASS','market':'BTC','interval':'1m','resolved':latest['validation']['resolved'],'model_id':model,'restart_frozen_model':True,'prospective_timestamps_verified':True,'loopback_host_protection':True,'browser_status_bridge':True,'native_explanation_persisted':True,'review_snapshot_verified':True,'loopback_health_history_verified':True,'coverage_diagnostics':quality,'automatic_promotion':False,'limitations':'Bounded live smoke only; not continuous hosted uptime or strategy validation.'},allow_nan=False))
if __name__=='__main__':main()
