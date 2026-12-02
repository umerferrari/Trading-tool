"""Read-only deployed-site E2E test; no fixtures, secrets, or order submission. MIT."""
import json
import time
from playwright.sync_api import sync_playwright
from live_release import read_release

URL = 'https://umerferrari.github.io/Trading-tool/'
COINS = ('BTC','ETH','SOL','HYPE','AVAX')


def wait_dom(page, expression, timeout=30000):
    """Poll a direct browser evaluation; retain the page's strict CSP."""
    end = time.monotonic() + timeout / 1000
    while time.monotonic() < end:
        if page.evaluate("() => (" + expression + ")"):
            return
        page.wait_for_timeout(100)
    raise AssertionError("DOM condition timed out: " + expression)


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page(viewport={'width': 1440, 'height': 1000})
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        response = page.goto(URL, wait_until='domcontentloaded', timeout=60000)
        assert response and response.ok, 'Website did not return HTTP success'
        release=read_release(page,URL)
        page.locator('[data-workspace=research]').wait_for(timeout=15000)
        wait_dom(page, "document.querySelector('#status').textContent.includes('LIVE MIDS / BOOK LIVE')", timeout=90000)
        for coin in COINS:
            page.locator('#coin').select_option(coin)
            wait_dom(page, "document.querySelector('#status').textContent.includes('LIVE MIDS / BOOK LIVE')", timeout=45000)
            page.locator('#price-type').select_option('mid')
            assert page.locator('#price').inner_text() not in ('—','')
            assert coin+'USDC.P' in page.locator('#tv-symbol').get_attribute('href')
            assert page.locator('#opportunities tr').count()==5
            assert coin in page.locator('#snapshot').inner_text()
        page.locator('#coin').select_option('BTC')
        assert page.locator('#watchlist tr').count()==5
        wait_dom(page, "document.querySelector('#chart-engine').value==='professional' && document.querySelector('#pro-chart canvas')!==null", timeout=30000)
        page.locator('#chart-period').select_option('5')
        wait_dom(page, "document.querySelector('#pro-chart-detail').textContent.includes('BTC ·')", timeout=90000)
        page.locator('#chart-engine').select_option('canvas')
        page.locator('#chart-period').select_option('5')
        wait_dom(page, "document.querySelector('#chart-detail').textContent.includes('BTC ·')", timeout=90000)
        page.locator('#chart-in').click()
        page.locator('#chart-reset').click()
        page.locator('#chart-period').select_option('1')

        page.locator('#price-type').select_option('last')
        wait_dom(page, "document.querySelector('#q-last').textContent!=='—' && (document.querySelector('#price').textContent!=='—' || document.querySelector('#price-age').textContent.includes('Same-block order unverified'))", timeout=90000)
        page.locator('#price-type').select_option('mark')
        wait_dom(page, "document.querySelector('#price').textContent!=='—' && document.querySelector('#q-mark').textContent!=='—'", timeout=90000)
        page.locator('#price-type').select_option('last')
        if page.locator('#feed-diagnostics').count() and not page.locator('#feed-diagnostics').evaluate('(d)=>d.open'):
            page.locator('#feed-diagnostics summary').click()
        page.locator('#reconcile-now').click()
        wait_dom(page, "document.querySelector('#reconcile-status').textContent.includes('OVERLAP MATCH')", timeout=30000)
        wait_dom(page, "document.querySelector('#history-status').textContent.includes('5/5 markets')", timeout=30000)
        # Real public trade tape and candle stream must arrive, not synthetic fixtures.
        wait_dom(page, "document.querySelectorAll('#tape tr').length>0", timeout=90000)
        page.locator('[data-workspace=health]').click()
        wait_dom(page, "document.querySelectorAll('#quality tr').length===5 && [...document.querySelectorAll('#quality tr')].every(r=>r.cells[3].textContent!=='—')", timeout=90000)
        page.locator('[data-workspace=analytics]').click()
        page.locator('#notional').select_option('1000')
        with page.expect_download() as download:
            page.locator('#export').click()
        with open(download.value.path(), encoding='utf-8') as f:
            result = json.load(f)
        assert result['notional']==1000 and len(result['markets'])==5
        wait_dom(page,"['heat','network','filter','flow'].every(k=>JSON.parse(document.querySelector('#analytics-render-profile').textContent)[k]?.draws>0)")
        page.locator('[data-workspace=overview]').click()
        profile=lambda:json.loads(page.locator('#analytics-render-profile').text_content())
        before=profile();page.wait_for_timeout(3100);after=profile()
        assert all(before[k]==after[k] for k in ('heat','network','filter','flow')), 'Hidden analytics canvas work continued'
        print('PASS: live hidden analytics redraw counters stable across three seconds')
        page.locator('[data-workspace=research]').click()
        page.locator('#model-file').set_input_files({'name':'invalid.json','mimeType':'application/json','buffer':b'{}'})
        wait_dom(page, "document.querySelector('#model-status').textContent.includes('Invalid report')")
        page.locator('#model-clear').click()
        assert page.locator('#model-status').inner_text()=='No report loaded'
        page.locator('#inference-file').set_input_files({'name':'invalid.json','mimeType':'application/json','buffer':b'{}'})
        wait_dom(page, "document.querySelector('#inference-status').textContent.includes('Invalid')")
        page.locator('#inference-clear').click()
        assert page.locator('#inference-status').inner_text()=='No snapshot loaded'
        page.locator('[data-workspace=paper]').click()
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
        page.locator('[data-workspace=research]').click()
        page.locator('#public-coin').select_option('ETH')
        page.locator('#public-refresh').click()
        wait_dom(page, "/HISTORICAL|UNAVAILABLE/.test(document.querySelector('#public-status').textContent)")
        page.set_viewport_size({'width':390,'height':844})
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'Mobile horizontal overflow'
        page.locator('#reconnect').click()
        wait_dom(page, "document.querySelector('#status').textContent.includes('LIVE MIDS / BOOK LIVE')", timeout=90000)
        assert not errors, errors
        print('PASS: deployed HTML, actual market mids/books, candles, trade tape, export, report rejection, mobile width, reconnect; no orders.')
        assert read_release(page,URL,release)==release
        print('Browser acceptance bound to release:',release)
        browser.close()


if __name__=='__main__': main()
