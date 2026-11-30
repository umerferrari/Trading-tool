// SPDX-License-Identifier: MIT
import {newPaper,controlPaper,paperTick,paperSnapshot,eligibility} from './paper.mjs';
import {KEY,readCheckpoint,saveCheckpoint,encodeCheckpoint} from './paper-storage.mjs';
const $=id=>document.getElementById(id);let paper=newPaper(),latest=null,ready=false,failed=false,lastSaved='',state=null,connected=false,now=Date.now();
const money=x=>Number.isFinite(x)?x.toFixed(2):'—';
function table(id,rows){const body=$(id);while(body.rows.length>rows.length)body.deleteRow(-1);rows.forEach((row,i)=>{const tr=body.rows[i]||body.insertRow();row.forEach((v,j)=>{const td=tr.cells[j]||tr.insertCell();if(td.textContent!==String(v))td.textContent=String(v);});});}
function controls(){for(const action of ['start','pause','halt','reset'])$('paper-'+action).disabled=!ready||failed||(action==='start'&&paper.halted)||(action==='reset'&&Object.keys(paper.positions).length>0);$('paper-status').textContent=paper.status;}
function fail(message){ready=false;failed=true;paper.enabled=false;paper.status=message;controls();}
function transaction(fn){if(!ready||failed)return false;const before=structuredClone(paper);try{fn();const raw=JSON.stringify({version:1,paper});if(raw!==lastSaved){lastSaved=saveCheckpoint(localStorage,paper);}return true;}catch{paper=before;fail('STORAGE ERROR · simulation stopped; last saved state retained');return false;}}
for(const action of ['start','pause','halt'])$('paper-'+action).onclick=()=>{transaction(()=>controlPaper(paper,action));controls();};
$('paper-reset').onclick=()=>{if(!ready||failed||Object.keys(paper.positions).length||!confirm('Start a new $10,000 virtual portfolio? This replaces the saved paper history. Export first if needed.'))return;transaction(()=>{paper=newPaper();});controls();};
export function paperEligibility(s,m,t,c){return eligibility(paper,s,m,t,c,ready&&!failed);}
export function updatePaper(s,t,c){state=s;now=t;connected=c;if(ready&&!failed&&(paper.enabled||Object.keys(paper.positions).length))transaction(()=>paperTick(paper,s,t,c));latest=paperSnapshot(paper,s,t,c&&ready&&!failed);controls();$('paper-summary').textContent=ready?`Cash $${money(latest.cash)} | Equity $${money(latest.equity)} | Closed P&L $${money(latest.realized)}`:'Portfolio unavailable · '+paper.status;table('paper-positions',ready?latest.positions.map(v=>[v.coin,money(v.entry),money(v.cost),money(v.mark),money(v.pnl)]):[]);table('paper-closed',ready?latest.closed.slice(-20).reverse().map(v=>[v.coin,money(v.entry),money(v.exit),money(v.pnl)]):[]);$('paper-events').textContent=ready?latest.events.slice(0,5).map(e=>new Date(e.time).toISOString().slice(11,19)+' '+e.message).join('\n'):'';}
$('paper-export').onclick=()=>{if(!latest||!ready)return;const url=URL.createObjectURL(new Blob([JSON.stringify({mode:'browser paper simulation only',...latest},null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='ferrari-paper-session.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
controls();
// A second tab never writes or runs a duplicate portfolio. Secure-context Web Locks required.
if(!navigator.locks){fail('Paper desk unavailable · browser does not support secure Web Locks');}
else navigator.locks.request(KEY,{mode:'exclusive',ifAvailable:true},async lock=>{
 if(!lock){fail('Paper desk locked by another tab · close it and reload');return;}
 try{paper=readCheckpoint(localStorage);lastSaved=saveCheckpoint(localStorage,paper);ready=true;controls();if(state)updatePaper(state,now,connected);}catch{fail('Invalid or unavailable saved portfolio · no automatic reset');return;}
 // Lock lifetime is the document; the browser releases it when the document closes.
 await new Promise(()=>{});
}).catch(()=>fail('Could not acquire paper desk lock'));
