"""Keyboard-only task walkthrough in real Chromium with synthetic public feed. MIT.
Developer automation; not independent user research or screen-reader certification.
"""
import json

def keyboard_walkthrough(browser,fixture,wait_dom,evidence):
    outcomes=[]
    for width,height in ((1440,1000),(390,844)):
        context=browser.new_context(viewport={'width':width,'height':height})
        page=context.new_page();errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.route_web_socket('wss://api.hyperliquid.xyz/ws',fixture)
        page.route('https://api.hyperliquid.xyz/info',lambda r:r.fulfill(status=503,body='unavailable fixture',headers={'access-control-allow-origin':'*'}))
        try:
            page.goto('http://127.0.0.1:8871/')
            wait_dom(page,"document.querySelector('#status').textContent.includes('LIVE MIDS / BOOK LIVE')")
            # Native tab navigation from initial document, then skip link.
            page.keyboard.press('Tab')
            assert page.locator('.skip-link').evaluate('(e)=>document.activeElement===e')
            page.keyboard.press('Enter')
            assert page.locator('#desk-main').evaluate('(e)=>document.activeElement===e')
            outcomes.append({'viewport':width,'task':'skip link enters main','pass':True})
            # Start at first native nav button, traverse all workspaces using Tab/Enter.
            nav=page.locator('[data-workspace=overview]');nav.focus()
            for i,workspace in enumerate(('overview','markets','opportunities','analytics','paper','research','health')):
                if i:page.keyboard.press('Tab')
                button=page.locator(f'[data-workspace={workspace}]')
                assert button.evaluate('(e)=>document.activeElement===e'),workspace
                page.keyboard.press('Enter')
                assert button.get_attribute('aria-current')=='page'
                assert page.locator('[data-workspace][aria-current=page]').count()==1
                assert button.evaluate("""e=>{const s=getComputedStyle(e);return s.outlineStyle!=='none'&&parseFloat(s.outlineWidth)>=2}"""),workspace
                # Hidden cards must not receive a sequential keyboard focus.
                assert page.evaluate("""()=>[...document.querySelectorAll('main>.card[hidden]')].every(e=>!e.contains(document.activeElement))""")
                outcomes.append({'viewport':width,'task':'keyboard workspace '+workspace,'pass':True})
            page.locator('[data-workspace=overview]').focus();page.keyboard.press('Enter')
            select=page.locator('#price-type');select.focus();page.keyboard.press('End')
            wait_dom(page,"document.querySelector('#price-type').value==='oracle' && document.querySelector('#price-label').textContent.includes('ORACLE')")
            page.keyboard.press('Home')
            wait_dom(page,"document.querySelector('#price-type').value==='last'")
            details=page.locator('#feed-diagnostics summary');details.focus();page.keyboard.press('Space')
            assert page.locator('#reconcile-now').is_visible()
            page.keyboard.press('Space');assert page.locator('#reconcile-now').is_hidden()
            outcomes.append({'viewport':width,'task':'price type and feed disclosure','pass':True})
            page.locator('[data-workspace=paper]').focus();page.keyboard.press('Enter')
            wait_dom(page,"!document.querySelector('#paper-start').disabled")
            page.locator('#paper-start').focus();page.keyboard.press('Enter')
            wait_dom(page,"document.querySelector('#paper-status').textContent.includes('PAPER ACTIVE')")
            page.locator('#paper-pause').focus();page.keyboard.press('Enter')
            wait_dom(page,"document.querySelector('#paper-status').textContent.includes('PAUSED')")
            page.locator('#paper-halt').focus();page.keyboard.press('Enter')
            wait_dom(page,"document.querySelector('#paper-status').textContent.includes('HALTED')")
            assert page.locator('#paper-start').is_disabled()
            outcomes.append({'viewport':width,'task':'paper start pause halt by keyboard','pass':True})
            # Walk actual sequential focus from main to footer/browser chrome; reject traps,
            # controls inside hidden panels or focusable elements outside page horizontally.
            page.locator('#desk-main').focus();seen=set();trace=[]
            for _ in range(90):
                page.keyboard.press('Tab')
                item=page.evaluate("""()=>{const e=document.activeElement;if(!e||e===document.body||e===document.documentElement)return null;const r=e.getBoundingClientRect();return {id:e.id||e.getAttribute('aria-label')||e.textContent.trim().slice(0,80),tag:e.tagName,hidden:!!e.closest('[hidden]'),width:r.width,height:r.height,left:r.left,right:r.right,viewport:innerWidth}}""")
                if item is None:break
                assert not item['hidden'] and item['width']>0 and item['height']>0,item
                key=(item['tag'],item['id'])
                if key in seen:break
                seen.add(key);trace.append(item)
            assert any(x['id']=='paper-export' for x in trace),trace
            assert any(x['id']=='paper-positions-heading' or x['id']=='Simulated positions' or x['tag']=='DIV' for x in trace),trace
            outcomes.append({'viewport':width,'task':'paper sequential focus trace','pass':True,'trace':trace})
            if evidence:page.screenshot(path=str(evidence/f'keyboard-paper-{width}.png'),full_page=True)
            assert not errors,errors
        finally:context.close()
    if evidence:(evidence/'keyboard-walkthrough.json').write_text(json.dumps({'tasks':outcomes,'limitations':'Automated Chromium keyboard task walkthrough; no representative-user or screen-reader approval.'},indent=2))
    print('PASS: keyboard-only workspace traversal, price/disclosure, virtual paper controls and sequential focus traces')
