"""Fixture-only automated accessibility and responsive evidence; no claim of WCAG certification. MIT."""
import json
from pathlib import Path

def audit(page,evidence,axe_path):
    evidence=Path(evidence);evidence.mkdir(parents=True,exist_ok=True)
    # Same-origin test-only script route; production CSP stays intact.
    page.route('**/qa-axe.js',lambda r:r.fulfill(path=str(axe_path),content_type='text/javascript'))
    page.add_script_tag(url='/qa-axe.js')
    findings=[]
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
            findings.append(result)
            page.screenshot(path=str(evidence/f'{workspace}-{width}.png'),full_page=True)
    (evidence/'accessibility.json').write_text(json.dumps(findings,indent=2))
    bad=[(r['width'],r['workspace'],v['id'],v['impact']) for r in findings for v in r['violations'] if v['impact'] in ('serious','critical')]
    overflow=[(r['width'],r['workspace']) for r in findings if r['horizontal_page_overflow']]
    print('Accessibility serious/critical findings:',json.dumps(bad))
    print('Responsive overflow findings:',json.dumps(overflow))
    assert not bad and not overflow, 'Review accessibility.json and screenshots; do not publish as accepted.'
