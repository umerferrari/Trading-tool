"""Pinned, same-run offline visual regression against a reviewed source revision. MIT."""
import base64
from contextlib import contextmanager
from datetime import datetime,timezone
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile
from threading import Thread
from playwright.sync_api import sync_playwright
from browser_smoke import fixture,wait_dom,COINS

ROOT=Path(__file__).resolve().parents[1]
CONTRACT=json.loads(Path(__file__).with_name('visual-baseline.json').read_text())

class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass

@contextmanager
def server(root):
    httpd=ThreadingHTTPServer(('127.0.0.1',0),partial(QuietHandler,directory=str(root)))
    thread=Thread(target=httpd.serve_forever,daemon=True);thread.start()
    try:yield f'http://127.0.0.1:{httpd.server_port}/'
    finally:httpd.shutdown();httpd.server_close();thread.join()

def reference_docs(folder):
    sha=CONTRACT['reference_commit']
    if not re.fullmatch(r'[0-9a-f]{40}',sha):raise ValueError('Pinned full commit required')
    archive=subprocess.check_output(['git','archive','--format=tar',sha,'docs'],cwd=ROOT)
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:tar.extractall(folder,filter='data')
    # Refuse mismatched chart builds; baseline updates must be explicit and reviewed.
    script=subprocess.check_output(['git','show',sha+':scripts/vendor-chart.sh'],cwd=ROOT)
    if script!=(ROOT/'scripts/vendor-chart.sh').read_bytes():raise ValueError('Chart vendor recipe changed; review baseline explicitly')
    for name in ('lightweight-charts.mjs','lightweight-charts-LICENSE.txt'):
        shutil.copyfile(ROOT/'docs/vendor'/name,folder/'docs/vendor'/name)
    return folder/'docs'

# Require actual series paint, not merely an initialized canvas or textual OHLC.
# Green candlestick pixels are stable in the pinned fixture and present on the
# pane itself; legend text and axis labels are not counted.
PAINTED="""[...document.querySelectorAll('#pro-chart canvas')].some(c=>{
 if(c.width<100||c.height<100)return false;
 const ctx=c.getContext('2d');if(!ctx)return false;
 const a=ctx.getImageData(0,0,c.width,c.height).data;let green=0;
 for(let i=0;i<a.length;i+=4)if(a[i]===53&&a[i+1]===211&&a[i+2]===154&&a[i+3]===255&&++green>=40)return true;
 return false;})"""
def capture(browser,url,folder,reference=False):
    folder.mkdir(parents=True,exist_ok=True)
    records=[]
    for viewport in CONTRACT['viewports']:
        context=browser.new_context(viewport=viewport,locale='en-US',timezone_id='UTC',device_scale_factor=1,reduced_motion='reduce')
        page=context.new_page();errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        now=CONTRACT['fixture_utc_ms']
        page.clock.set_fixed_time(datetime.fromtimestamp(now/1000,tz=timezone.utc))
        page.route_web_socket('wss://api.hyperliquid.xyz/ws',lambda ws:fixture(ws,now))
        def rest(route):
            data=route.request.post_data_json
            if data.get('type')=='meta':
                route.fulfill(json={'universe':[{'name':c,'szDecimals':3} for c in COINS]},headers={'access-control-allow-origin':'*'})
            else:route.fulfill(status=503,body='unavailable fixture',headers={'access-control-allow-origin':'*'})
        page.route('https://api.hyperliquid.xyz/info',rest)
        page.route('**/public-research-*.json',lambda r:r.fulfill(status=503,body='unavailable fixture'))
        page.route('**/continuous-status.json',lambda r:r.fulfill(status=503,body='unavailable fixture'))
        page.route('**/desk-state.json',lambda r:r.fulfill(status=503,body='unavailable fixture'))
        try:
            page.goto(url,wait_until='domcontentloaded')
            wait_dom(page,"document.querySelector('#status').textContent.includes('LIVE MIDS / BOOK LIVE') && document.querySelector('#q-last').textContent==='100' && document.querySelector('#q-mark').textContent==='100.25'")
            wait_dom(page,"document.querySelector('#chart-engine').value==='professional' && document.querySelector('#pro-chart-detail').textContent.includes('BTC ·')")
            wait_dom(page,"document.querySelector('#history-status').textContent.includes('0/5 markets') && document.querySelector('#precision-status').textContent.includes('Exchange metadata:')")
            wait_dom(page,"document.querySelector('#paper-status').textContent.includes('PAUSED') && document.querySelector('#public-status').dataset.state==='unavailable'")
            for workspace in CONTRACT['workspaces']:
                page.locator('[data-workspace='+workspace+']').click()
                if workspace in ('overview','markets') and not reference:wait_dom(page,PAINTED)
                if workspace in ('opportunities','analytics'):
                    wait_dom(page,"document.querySelectorAll('#liquidity tr').length===5")
                if workspace=='analytics':
                    wait_dom(page,"document.querySelectorAll('#corr tr').length===5 && document.querySelectorAll('#volatility tr').length===5")
                if workspace=='health':
                    wait_dom(page,"[...document.querySelectorAll('#quality tr')].filter(r=>r.textContent.includes('READY')).length===5")
                # Explicit full-document viewport avoids the screenshot API changing
                # layout dimensions while the canvas compositor is painting.
                page.evaluate('window.scrollTo(0,0)')
                height=page.evaluate('Math.max(innerHeight,document.documentElement.scrollHeight)')
                page.set_viewport_size({'width':viewport['width'],'height':height})
                page.evaluate('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))')
                if workspace in ('overview','markets'):
                    if not reference:wait_dom(page,PAINTED)
                    page.locator('#chart-reset').click()
                    wait_dom(page,PAINTED)
                page.evaluate('window.scrollTo(0,0)')
                page.mouse.move(0,0)
                page.wait_for_timeout(350)
                if workspace in ('overview','markets'):wait_dom(page,PAINTED)
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth && document.documentElement.scrollHeight<=innerHeight')
                name=f"{workspace}-{viewport['width']}.png"
                masks=[page.locator(s) for s in CONTRACT['masked_selectors'] if page.locator(s).is_visible()]
                page.screenshot(path=str(folder/name),full_page=False,animations='disabled',caret='hide',mask=masks,mask_color='#20110e')
                records.append(name)
                page.set_viewport_size(viewport)
            assert not errors,errors
        finally:context.close()
    return records

def compare(page,a,b,diff):
    def encoded(path):return base64.b64encode(path.read_bytes()).decode('ascii')
    data=page.evaluate("""async ([a,b,threshold])=>{
      async function load(s){const i=new Image();i.src='data:image/png;base64,'+s;await i.decode();return i;}
      const x=await load(a),y=await load(b);
      if(x.width!==y.width||x.height!==y.height)return {dimension_mismatch:true,reference:[x.width,x.height],candidate:[y.width,y.height]};
      const c=document.createElement('canvas');c.width=x.width;c.height=x.height;
      const g=c.getContext('2d',{willReadFrequently:true});g.drawImage(x,0,0);const p=g.getImageData(0,0,c.width,c.height);
      g.clearRect(0,0,c.width,c.height);g.drawImage(y,0,0);const q=g.getImageData(0,0,c.width,c.height);
      const out=g.createImageData(c.width,c.height);let changed=0,total=0;
      for(let i=0;i<p.data.length;i+=4){let largest=0;for(let k=0;k<3;k++){const d=Math.abs(p.data[i+k]-q.data[i+k]);total+=d;largest=Math.max(largest,d);}
       if(largest>threshold){changed++;out.data[i]=255;out.data[i+1]=60;out.data[i+2]=90;}else{for(let k=0;k<3;k++)out.data[i+k]=Math.floor(q.data[i+k]*.30);}out.data[i+3]=255;}
      g.putImageData(out,0,0);return {dimension_mismatch:false,width:x.width,height:x.height,changed_fraction:changed/(x.width*x.height),mean_channel_difference:total/(x.width*x.height*3),diff:c.toDataURL('image/png').split(',')[1]};
    }""",[encoded(a),encoded(b),CONTRACT['pixel_channel_threshold']])
    if 'diff' in data:diff.write_bytes(base64.b64decode(data.pop('diff')))
    return data

def passes(r):
    return not r['dimension_mismatch'] and r['changed_fraction']<=CONTRACT['max_changed_fraction'] and r['mean_channel_difference']<=CONTRACT['max_mean_channel_difference']

def main():
    output=ROOT/'qa-evidence'/'visual-regression';output.mkdir(parents=True,exist_ok=True)
    diffs=output/'diff';diffs.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as temp,sync_playwright() as pw:
        reference=reference_docs(Path(temp));browser=pw.chromium.launch(headless=True)
        try:
            with server(reference) as url:expected=capture(browser,url,output/'reference',reference=True)
            with server(ROOT/'docs') as url:actual=capture(browser,url,output/'candidate')
            assert expected==actual and len(expected)==21
            page=browser.new_page(viewport={'width':32,'height':32})
            # Prove the pixel comparator rejects an intentional strong visual mutation.
            page.set_content('<body style="margin:0;background:#000"></body>')
            black=Path(temp)/'black.png';page.screenshot(path=str(black))
            page.set_content('<body style="margin:0;background:#fff"></body>')
            white=Path(temp)/'white.png';page.screenshot(path=str(white))
            assert passes(compare(page,black,black,Path(temp)/'same.png'))
            assert not passes(compare(page,black,white,Path(temp)/'mutation.png'))
            rows=[]
            for name in actual:
                r=compare(page,output/'reference'/name,output/'candidate'/name,diffs/name)
                rows.append({'image':name,**r,'pass':passes(r)})
            report={'contract':CONTRACT,'comparisons':rows,'passed':sum(r['pass'] for r in rows),'total':len(rows),
                    'limitations':'Same-run pinned source baseline, synthetic offline feed, one headless browser; no independent visual acceptance or device certificate.'}
            (output/'comparison.json').write_text(json.dumps(report,indent=2))
            print('Visual regression comparisons:',report['passed'],'/',report['total'],flush=True)
            assert report['passed']==report['total'],[r for r in rows if not r['pass']]
        finally:browser.close()
if __name__=='__main__':main()
