"""Actual browser rendering of committed virtual long/short overlays. Synthetic feed only."""
import json
import time

def chart_overlay_acceptance(browser,fixture,wait_dom,evidence):
    context=browser.new_context(viewport={'width':1440,'height':1000})
    page=context.new_page();sockets=[];hold=False;errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    def route(ws):
        sockets.append(ws)
        if not hold:fixture(ws)
    page.route_web_socket('wss://api.hyperliquid.xyz/ws',route)
    page.route('https://api.hyperliquid.xyz/info',lambda r:r.fulfill(status=503,headers={'access-control-allow-origin':'*'},body='fixture unavailable'))
    positions={}
    for i,(coin,direction,entry) in enumerate([('BTC','long',99.5),('ETH','short',100.5)],1):
        positions[coin]={'id':i,'quantity':2,'cost':entry*2*1.0005,'entry':entry,
                         'opened':int(time.time()*1000),'policy':'baseline-both','direction':direction,'risk':.01,'reward':.02}
    checkpoint={'version':1,'paper':{'cash':10000-sum(p['cost'] for p in positions.values()),'positions':positions,
                'closed':[],'last':{},'enabled':False,'halted':False,'peak':10000,'status':'PAUSED',
                'events':[],'nextId':3,'policy':'baseline-both'}}
    page.add_init_script("if(!localStorage.getItem('ferrari-quant-paper-v1-indexeddb'))localStorage.setItem('ferrari-quant-paper-v1',"+json.dumps(json.dumps(checkpoint))+");")
    try:
        page.goto('http://127.0.0.1:8871/')
        wait_dom(page,"document.querySelector('#status').textContent.includes('LIVE MIDS / BOOK LIVE')")
        wait_dom(page,"document.querySelector('#chart-engine').value==='professional' && document.querySelector('#pro-chart canvas')!==null")
        wait_dom(page,"document.querySelector('#chart-levels').textContent.includes('Committed virtual position · LONG') && document.querySelector('#chart-profile').textContent.includes('Active professional lines 3')")
        page.locator('#chart-period').select_option('5')
        wait_dom(page,"document.querySelector('#pro-chart-detail').textContent.includes('BTC ·')")
        for name in ('chart-in','chart-earlier','chart-later','chart-out','chart-reset'):
            assert page.locator('#'+name).is_enabled()
            page.locator('#'+name).click()
        if evidence:page.locator('#chart-panel').screenshot(path=str(evidence/'committed-long-professional.png'))
        page.locator('#coin').select_option('ETH')
        wait_dom(page,"document.querySelector('#chart-levels').textContent.includes('Committed virtual position · SHORT') && document.querySelector('#pro-chart-detail').textContent.includes('ETH ·') && document.querySelector('#chart-profile').textContent.includes('Active professional lines 3')")
        page.locator('#chart-engine').select_option('canvas')
        page.locator('#chart-period').select_option('1')
        wait_dom(page,"document.querySelector('#chart-detail').textContent.includes('ETH ·')")
        for _ in range(6):
            if page.locator('#chart-in').is_enabled():page.locator('#chart-in').click()
        wait_dom(page,"document.querySelector('#chart-detail').textContent.includes('ETH ·') && document.querySelector('#chart-offscreen').textContent.includes('Target below visible price range')")
        if evidence:page.locator('#chart-panel').screenshot(path=str(evidence/'committed-short-canvas.png'))
        page.set_viewport_size({'width':390,'height':844})
        page.locator('#chart-engine').select_option('professional')
        wait_dom(page,"document.querySelector('#chart-profile').textContent.includes('Active professional lines 3')")
        for _ in range(3):page.locator('#chart-in').click()
        wait_dom(page,"document.querySelector('#pro-chart-offscreen').textContent.includes('Target below visible price range')")
        if evidence:page.locator('#chart-panel').screenshot(path=str(evidence/'committed-short-mobile-professional.png'))
        page.locator('[data-workspace=paper]').click()
        position_region=page.get_by_role('region',name='Simulated positions')
        assert position_region.get_by_role('table').get_by_role('row').count()==3
        assert position_region.get_by_role('columnheader',name='MARKET').count()==1
        assert 'BTC LONG' in position_region.aria_snapshot() and 'ETH SHORT' in position_region.aria_snapshot()
        page.locator('[data-workspace=overview]').click()
        page.locator('#coin').select_option('SOL')
        wait_dom(page,"document.querySelector('#chart-levels').textContent==='No paper levels for selected market' && document.querySelector('#chart-profile').textContent.includes('Active professional lines 0')")
        page.locator('#coin').select_option('ETH')
        wait_dom(page,"document.querySelector('#chart-profile').textContent.includes('Active professional lines 3')")
        hold=True;sockets[-1].close()
        wait_dom(page,"document.querySelector('#chart-levels').textContent.includes('stored thresholds; current market unavailable') && document.querySelector('#chart-profile').textContent.includes('Active professional lines 0')")
        assert 'Waiting for complete closed candles' in page.locator('#pro-chart-detail').inner_text()
        if evidence:page.locator('#chart-panel').screenshot(path=str(evidence/'committed-short-disconnected.png'))
        hold=False;page.locator('#reconnect').click()
        wait_dom(page,"document.querySelector('#status').textContent.includes('LIVE MIDS / BOOK LIVE') && document.querySelector('#chart-profile').textContent.includes('Active professional lines 3')")
        assert not errors,errors
        print('PASS: committed long/short overlays, both engines, offscreen target, market isolation, disconnect and recovery')
    finally:context.close()
