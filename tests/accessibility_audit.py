"""Fixture-only automated accessibility and responsive evidence; no claim of WCAG certification. MIT."""
import json
from pathlib import Path

def audit(page,evidence,axe_path):
    evidence=Path(evidence);evidence.mkdir(parents=True,exist_ok=True)
    # Same-origin test-only script route; production CSP stays intact.
    page.route('**/qa-axe.js',lambda r:r.fulfill(path=str(axe_path),content_type='text/javascript'))
    page.add_script_tag(url='/qa-axe.js')
    findings=[];layouts=[];contrast_evidence=[]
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
            targets=[n['target'][0] for v in result['incomplete_details'] if v['id']=='color-contrast' for n in v['nodes'] if len(n['target'])==1 and isinstance(n['target'][0],str)]
            # Independently compute CSS foreground/opaque-background contrast for
            # axe's manual-review targets. Does not certify actual occlusion or AT.
            checks=page.evaluate("""selectors=>{
              const rgb=s=>{const m=s.match(/^rgba?\\(([^)]+)\\)$/);if(!m)return null;const a=m[1].split(',').map(Number);return a.length>=3&&a.every(Number.isFinite)?[...a.slice(0,3),a[3]??1]:null;};
              const lum=c=>c.slice(0,3).map(v=>{const x=v/255;return x<=.04045?x/12.92:((x+.055)/1.055)**2.4;}).reduce((a,x,i)=>a+x*[.2126,.7152,.0722][i],0);
              return selectors.map(selector=>{const e=document.querySelector(selector);if(!e)return {selector,status:'unavailable'};const s=getComputedStyle(e),fg=rgb(s.color);let bg=null,unknown=false;
               for(let n=e;n;n=n.parentElement){const q=getComputedStyle(n),c=rgb(q.backgroundColor);if(q.backgroundImage!=='none'||Number(q.opacity)!==1){unknown=true;break;}if(c&&c[3]===1){bg=c;break;}if(c&&c[3]>0){unknown=true;break;}}
               if(!fg||fg[3]!==1||!bg||unknown)return {selector,status:'manual'};
               const l1=lum(fg),l2=lum(bg),ratio=(Math.max(l1,l2)+.05)/(Math.min(l1,l2)+.05),size=parseFloat(s.fontSize),weight=parseInt(s.fontWeight),required=size>=24||size>=18.66&&weight>=700?3:4.5;
               return {selector,status:ratio>=required?'pass':'fail',ratio:Math.round(ratio*100)/100,required,foreground:s.color,background:bg.slice(0,3)};});}""",targets)
            contrast_evidence.append({'width':width,'workspace':workspace,'checks':checks})
            assert not any(c['status']=='fail' for c in checks),checks
            findings.append(result)
            page.screenshot(path=str(evidence/f'{workspace}-{width}.png'),full_page=True)
    (evidence/'accessibility.json').write_text(json.dumps(findings,indent=2))
    (evidence/'layout-contract-evidence.json').write_text(json.dumps(layouts,indent=2))
    (evidence/'computed-contrast.json').write_text(json.dumps(contrast_evidence,indent=2))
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
