"""Bounded unmocked public-site feed soak. No authentication or order submission. MIT."""
import json
from pathlib import Path
import re
import os
import platform
import statistics
import time
from playwright.sync_api import sync_playwright
from live_browser import URL, wait_dom
from live_release import read_release
from process_profile import sample as process_sample,summarize as summarize_processes,assert_budget as assert_process_budget

def main():
    count=int(os.environ.get('QA_SOAK_SAMPLES','120'))
    if not 120<=count<=600:raise ValueError('QA_SOAK_SAMPLES must be 120..600')
    samples=[];errors=[];resource_samples=[];process_samples=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=os.environ.get('QA_HEADED')!='1')
        page=browser.new_page(viewport={'width':1440,'height':1000})
        page.add_init_script("window.soakLongTasks=[];try{new PerformanceObserver(l=>window.soakLongTasks.push(...l.getEntries().map(e=>e.duration))).observe({type:'longtask',buffered:true})}catch{}")
        page.on('pageerror',lambda e:errors.append(str(e)))
        response=page.goto(URL,wait_until='domcontentloaded',timeout=60000)
        assert response and response.ok
        release=read_release(page,URL)
        wait_dom(page,"document.querySelector('#status').textContent.includes('LIVE MIDS / BOOK LIVE')",timeout=90000)
        wait_dom(page,"document.querySelector('#precision-status').textContent.includes('Exchange metadata:')",timeout=30000)
        page.locator('#price-type').select_option('mid')
        # Validate saved overview layout against the actual deployed browser, not a fixture.
        page.locator('#overview-settings summary').click()
        page.locator('#pref-watchlist-panel').uncheck()
        assert page.locator('#watchlist-panel').is_hidden()
        page.reload(wait_until='domcontentloaded')
        wait_dom(page,"document.querySelector('#status').textContent.includes('LIVE MIDS / BOOK LIVE')",timeout=90000)
        assert page.locator('#watchlist-panel').is_hidden()
        page.locator('#overview-settings summary').click()
        page.locator('#pref-watchlist-panel').check()
        assert page.locator('#watchlist-panel').is_visible()
        page.locator('#overview-settings summary').click()
        page.locator('#price-type').select_option('mid')
        if page.locator('#feed-diagnostics').count() and not page.locator('#feed-diagnostics').evaluate('(d)=>d.open'):
            page.locator('#feed-diagnostics summary').click()
        cdp=page.context.new_cdp_session(page);cdp.send('Performance.enable')
        def resource_sample():
            values={x['name']:x['value'] for x in cdp.send('Performance.getMetrics')['metrics']}
            return {k:values[k] for k in ('JSHeapUsedSize','JSHeapTotalSize','Nodes','TaskDuration','ScriptDuration','LayoutDuration','RecalcStyleDuration') if k in values}
        resource_samples.append(resource_sample());process_samples.append(process_sample());start=time.monotonic()
        for i in range(count):
            if i==count//2:page.set_viewport_size({'width':390,'height':844})
            page.wait_for_timeout(1000)
            status=page.locator('#status').inner_text()
            latency=page.locator('#feed-latency').inner_text()
            match=re.search(r'p95 (\d+(?:\.\d+)?) ms',latency)
            quote=page.locator('#price').inner_text()
            timing=page.locator('#render-timing').inner_text()
            dom=re.search(r'DOM execution p95 (\d+(?:\.\d+)?) ms',timing)
            queue=re.search(r'quote DOM update: p95 (\d+(?:\.\d+)?) ms',timing)
            if (i+1)%10==0 or i==count-1:
                resource_samples.append(resource_sample());process_samples.append(process_sample())
            samples.append({'elapsed_s':round(time.monotonic()-start,3),'status':status,'mid_display_available':quote not in ('—',''),'event_to_receipt_p95_ms':float(match[1]) if match else None,'viewport':'desktop' if i<count//2 else 'mobile','dom_execution_p95_ms':float(dom[1]) if dom else None,'queue_to_dom_p95_ms':float(queue[1]) if queue else None,'horizontal_page_overflow':page.evaluate('document.documentElement.scrollWidth>innerWidth')})
        longtasks=page.evaluate('window.soakLongTasks||[]')
        assert all('JSHeapUsedSize' in x and 'Nodes' in x and 'TaskDuration' in x for x in resource_samples),'Missing CDP resource metrics'
        heap_max=max(x['JSHeapUsedSize'] for x in resource_samples);nodes_max=max(x['Nodes'] for x in resource_samples)
        renderer_task_ratio=(resource_samples[-1]['TaskDuration']-resource_samples[0]['TaskDuration'])/max(.001,time.monotonic()-start)
        resources={'samples':resource_samples,'max_js_heap_bytes':heap_max,'max_dom_nodes':nodes_max,'renderer_task_duration_ratio':renderer_task_ratio,'runner':platform.platform(),'logical_cpu_count':os.cpu_count(),'budgets':{'max_js_heap_bytes':134217728,'max_dom_nodes':12000,'max_renderer_task_duration_ratio':.85},'limitations':'Chromium headless CDP metrics on CI, not OS RSS, full CPU utilization or physical devices.'}
        assert heap_max<=134217728 and nodes_max<=12000 and 0<=renderer_task_ratio<=.85,resources
        healthy=sum('LIVE MIDS / BOOK LIVE' in x['status'] and x['mid_display_available'] for x in samples)
        latency_values=[x['event_to_receipt_p95_ms'] for x in samples if x['event_to_receipt_p95_ms'] is not None]
        dom_values=[x['dom_execution_p95_ms'] for x in samples if x['dom_execution_p95_ms'] is not None]
        queue_values=[x['queue_to_dom_p95_ms'] for x in samples if x['queue_to_dom_p95_ms'] is not None]
        page.set_viewport_size({'width':390,'height':844})
        page.locator('[data-workspace=opportunities]').click()
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        folder=Path('qa-live-evidence');folder.mkdir(exist_ok=True)
        page.screenshot(path=str(folder/'mobile-opportunities-live.png'),full_page=True)
        assert read_release(page,URL,release)==release
        result={'release_commit':release,'sample_count':len(samples),'healthy_samples':healthy,'elapsed_seconds':samples[-1]['elapsed_s'],'latency_samples':len(latency_values),'median_of_window_p95_ms':statistics.median(latency_values) if latency_values else None,'long_task_count':len(longtasks),'maximum_long_task_ms':max(longtasks,default=0),'page_errors':errors,'preferences_persisted':True,'samples':samples,'dom_execution_window_p95_median_ms':statistics.median(dom_values) if dom_values else None,'queue_to_dom_window_p95_median_ms':statistics.median(queue_values) if queue_values else None,'overflow_samples':sum(x['horizontal_page_overflow'] for x in samples),'headless_budgets':{'minimum_healthy_samples':(count*9+9)//10,'maximum_long_task_count':12,'maximum_single_long_task_ms':500,'median_window_dom_p95_ms':50,'median_window_queue_to_dom_p95_ms':100},'limitations':f'{count}-sample desktop/mobile-viewport Chromium smoke; no physical mobile-device or display-paint measurement. Event-to-receipt latency depends on clock; not exchange-to-screen or 24h uptime.'}
        (folder/'live-feed-soak.json').write_text(json.dumps(result,indent=2))
        (folder/'live-resource-profile.json').write_text(json.dumps(resources,indent=2))
        process_report=summarize_processes(process_samples)
        process_report['browser_headless']=os.environ.get('QA_HEADED')!='1'
        (folder/'live-os-process-profile.json').write_text(json.dumps(process_report,indent=2))
        print('Linux Chromium OS process summary:',json.dumps({k:v for k,v in process_report.items() if k!='samples'}))
        if platform.system()=='Linux':assert_process_budget(process_report)
        print('CDP resource summary:',json.dumps({k:v for k,v in resources.items() if k!='samples'}))
        print(json.dumps({k:v for k,v in result.items() if k!='samples'}))
        assert healthy>=(count*9+9)//10,'Less than 90% healthy sampled intervals'
        assert len(longtasks)<=12 and max(longtasks,default=0)<=500,'Headless long-task budget exceeded'
        assert dom_values and statistics.median(dom_values)<=50,'Headless DOM budget exceeded or missing'
        assert queue_values and statistics.median(queue_values)<=100,'Headless queue-to-DOM budget exceeded or missing'
        assert not any(x['horizontal_page_overflow'] for x in samples),'Responsive overflow during soak'
        assert latency_values,'No measured trade latency samples'
        assert not errors,errors
        browser.close()
if __name__=='__main__':main()
