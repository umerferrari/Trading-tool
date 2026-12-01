"""Actual local Chromium process-tree smoke; synthetic workload, not live performance."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright
from process_profile import sample,summarize,assert_budget
with sync_playwright() as pw:
    browser=pw.chromium.launch(headless=True)
    try:
        page=browser.new_page()
        page.set_content('<canvas width="300" height="300"></canvas>')
        page.evaluate("""()=>{const c=document.querySelector('canvas').getContext('2d');window.run=setInterval(()=>{for(let i=0;i<100;i++)c.fillRect(i,i,10,10)},16)}""")
        samples=[sample()]
        for _ in range(4):
            page.wait_for_timeout(750);samples.append(sample())
        r=summarize(samples)
        out=Path('qa-evidence');out.mkdir(exist_ok=True)
        (out/'actual-local-process-profile.json').write_text(json.dumps(r,indent=2))
        print('Actual Chromium process profile:',json.dumps({k:v for k,v in r.items() if k!='samples'}))
        assert_budget(r)
    finally:browser.close()
