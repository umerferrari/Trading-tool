// SPDX-License-Identifier: MIT
import {setStatus} from './ui-state.mjs';
import {newPaper,controlPaper,paperTick,paperSnapshot,eligibility,setPaperPolicy} from './paper.mjs';
import {draftPaper,samePaper} from './paper-draft.mjs';
import {positionOverlay} from './position-overlay.mjs';
import {KEY,encodeCheckpoint} from './paper-storage.mjs';
import {openPaperDb,recoverCheckpoint,writeRaw} from './paper-db.mjs';
const $=id=>document.getElementById(id);let paper=newPaper(),latest=null,ready=false,failed=false,busy=false,lastSaved='',state=null,connected=false,now=Date.now(),db=null;
const money=x=>Number.isFinite(x)?x.toFixed(2):'—';
function text(id,value){const n=$(id);if(n.textContent!==value)n.textContent=value;}
function table(id,rows){const body=$(id);body.closest('table').hidden=!rows.length;while(body.rows.length>rows.length)body.deleteRow(-1);rows.forEach((row,i)=>{const tr=body.rows[i]||body.insertRow();row.forEach((v,j)=>{const td=tr.cells[j]||tr.insertCell();if(td.textContent!==String(v))td.textContent=String(v);});});}
function controls(){for(const action of ['start','pause','halt','reset'])$('paper-'+action).disabled=!ready||failed||busy||(action==='start'&&paper.halted)||(action==='reset'&&Object.keys(paper.positions).length>0);$('paper-export').disabled=!ready||failed||busy;$('paper-policy').disabled=!ready||failed||busy||paper.enabled||paper.halted||Object.keys(paper.positions).length>0;$('paper-policy').value=paper.policy??'baseline';setStatus($('paper-status'),failed?'error':!ready||busy?'loading':paper.halted?'blocked':paper.enabled?'ready':'empty',failed?paper.status:!ready?'Loading saved portfolio':busy?'SAVING · checkpoint pending':paper.status);}
function fail(message){ready=false;failed=true;paper.enabled=false;paper.status=message;controls();}
function display(){if(!state){controls();return;}latest=paperSnapshot(paper,state,now,connected&&ready&&!failed);controls();$('paper-summary').textContent=ready? `Cash $${money(latest.cash)} | Equity $${money(latest.equity)} | Closed P&L $${money(latest.realized)}`:'Portfolio unavailable · '+paper.status;text('paper-positions-state',!ready?'Positions unavailable':latest.positions.length?'Open virtual positions: '+latest.positions.length:'No open virtual positions');text('paper-exits-state',!ready?'Exits unavailable':latest.closed.length?'Showing up to 20 retained exits':'No simulated exits yet');table('paper-positions',ready?latest.positions.map(v=>[v.coin+' '+(v.direction??'long').toUpperCase(),money(v.entry),money(v.cost),money(v.mark),money(v.pnl),((v.risk??.01)*100).toFixed(2)+'% / '+((v.reward??.02)*100).toFixed(2)+'%']):[]);table('paper-closed',ready?latest.closed.slice(-20).reverse().map(v=>[v.coin+' '+(v.direction??'long').toUpperCase(),money(v.entry),money(v.exit),money(v.pnl)]):[]);$('paper-events').textContent=ready?latest.events.slice(0,5).map(e=>new Date(e.time).toISOString().slice(11,19)+' '+e.message).join('\n'):'';}
async function transaction(fn){
 if(!ready||failed||busy)return false;
 busy=true;
 try{
  const next=fn(draftPaper(paper));
  if(!samePaper(paper,next)){const raw=encodeCheckpoint(next);if(raw!==lastSaved){controls();await writeRaw(db,raw);lastSaved=raw;}}
  paper=next;return true;
 }catch{fail('STORAGE ERROR · simulation stopped; last committed checkpoint retained');return false;}
 finally{busy=false;display();}
}
$('paper-policy').onchange=()=>{const value=$('paper-policy').value;void transaction(p=>{setPaperPolicy(p,value);return p;});};
for(const action of ['start','pause','halt'])$('paper-'+action).onclick=()=>{void transaction(p=>{controlPaper(p,action);return p;});};
$('paper-reset').onclick=()=>{if(!ready||failed||busy||Object.keys(paper.positions).length||!confirm('Start a new $10,000 virtual portfolio? This replaces the saved paper history. Export first if needed.'))return;void transaction(()=>newPaper());};
export function paperEligibility(s,m,t,c){return eligibility(paper,s,m,t,c,ready&&!failed&&!busy);}
export function paperLevels(s,m,t,c){return positionOverlay(ready&&!failed?paper.positions[m.coin]:null,paperEligibility(s,m,t,c));}
export function updatePaper(s,t,c){state=s;now=t;connected=c;if(ready&&!failed&&!busy&&(paper.enabled||Object.keys(paper.positions).length))void transaction(p=>{paperTick(p,s,t,c);return p;});display();}
$('paper-export').onclick=()=>{if(!latest||!ready||failed||busy)return;const url=URL.createObjectURL(new Blob([JSON.stringify({mode:'browser paper simulation only',...latest},null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='ferrari-paper-session.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
controls();
if(!navigator.locks){fail('Paper desk unavailable · browser does not support secure Web Locks');}
else navigator.locks.request(KEY,{mode:'exclusive',ifAvailable:true},async lock=>{
 if(!lock){fail('Paper desk locked by another tab · close it and reload');return;}
 try{db=await openPaperDb();const recovered=await recoverCheckpoint(db,localStorage);paper=recovered.paper;lastSaved=recovered.raw;ready=true;display();if(state)updatePaper(state,now,connected);}catch{fail('Invalid or unavailable saved portfolio · no automatic reset');return;}
 await new Promise(()=>{});
}).catch(()=>fail('Could not acquire paper desk lock'));
