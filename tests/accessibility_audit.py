"""Fixture-only automated accessibility and responsive evidence; no claim of WCAG certification. MIT."""
import json
from pathlib import Path

def audit(page,evidence,axe_path):
    evidence=Path(evidence);evidence.mkdir(parents=True,exist_ok=True)
    # Same-origin test-only script route; production CSP stays intact.
    page.route('**/qa-axe.js',lambda r:r.fulfill(path=str(axe_path),content_type='text/javascript'))
    page.add_script_tag(url='/qa-axe.js')
    findings=[];layouts=[]
    expected=json.loads(Path(__file__).with_name('workspace-layout-contract.json').read_text())
    for width,height in [(1440,1000),(768,1024),(390,844)]:
        page.set_viewport_size({'width':width,'height':height})
        for workspace in ('overview','markets','opportunities','analytics','paper','research','health'):
            page.locator(f'[data-workspace={workspace}]').click()
            page.wait_for_timeout(150)
            overflow=page.evaluate('document.documentElement.scrollWidth > innerWidth')
            result=page.evaluate("""async () => {
              const r=await window.axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}});
              return {violations:r.violations.map(v=>({id:v.id,impact:v.impact,description:v.description,helpUrl:v.helpUrl,nodes:v.nodes.map(n=>({target:n.target,summary:n.failureSummary}))})),passes:r.passes.length,incomplete:r.incomplete.length,incomplete_details:r.incomplete.map(v=>({id:v.id,description:v.description,nodes:v.nodes.map(n=>({target:n.target,summary:n.failureSummary}))}))};
            }""")
            result.update({'width':width,'workspace':workspace,'horizontal_page_overflow':overflow})
            layouts.append(page.evaluate("""() => ({width:innerWidth,workspace:document.querySelector('[data-workspace][aria-current=page]').dataset.workspace,cards:[...document.querySelectorAll('main>.card:not([hidden])')].map(e=>({id:e.id,heading:e.querySelector('h2')?.textContent.trim(),x:Math.round(e.getBoundingClientRect().x),width:Math.round(e.getBoundingClientRect().width)}))})"""))
            found=layouts[-1]
            assert found['workspace']==workspace and sorted(c['id'] for c in found['cards'])==sorted(expected[workspace]),found
            assert all(c['heading'] and c['width']>0 and c['x']>=0 and c['x']+c['width']<=width+1 for c in found['cards']),found
            findings.append(result)
            page.screenshot(path=str(evidence/f'{workspace}-{width}.png'),full_page=True)
    (evidence/'accessibility.json').write_text(json.dumps(findings,indent=2))
    (evidence/'layout-contract-evidence.json').write_text(json.dumps(layouts,indent=2))
    page.set_viewport_size({'width':320,'height':844});page.evaluate("document.documentElement.style.fontSize='200%'")
    enlarged=[]
    for workspace in ('overview','markets','opportunities','analytics','paper','research','health'):
        page.locator(f'[data-workspace={workspace}]').click()
        page.wait_for_timeout(150)
        overflow=page.evaluate('document.documentElement.scrollWidth>innerWidth')
        enlarged.append({'workspace':workspace,'width':320,'root_text_scale':2,'horizontal_page_overflow':overflow})
        page.screenshot(path=str(evidence/f'{workspace}-320-text200.png'),full_page=True)
    (evidence/'text-enlargement.json').write_text(json.dumps(enlarged,indent=2))
    assert not any(x['horizontal_page_overflow'] for x in enlarged),enlarged
    page.evaluate("document.documentElement.style.fontSize=''")
    bad=[(r['width'],r['workspace'],v['id'],v['impact']) for r in findings for v in r['violations'] if v['impact'] is not None]
    overflow=[(r['width'],r['workspace']) for r in findings if r['horizontal_page_overflow']]
    print('Accessibility reported findings:',json.dumps(bad))
    print('Responsive overflow findings:',json.dumps(overflow))
    assert not bad and not overflow, 'Review accessibility.json and screenshots; do not publish as accepted.'
