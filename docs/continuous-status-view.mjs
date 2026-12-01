// SPDX-License-Identifier: MIT
import {setStatus} from './ui-state.mjs';
import {continuousStatus,FEATURE_NAMES} from './continuous-status.mjs';
const status=document.getElementById('continuous-status'),detail=document.getElementById('continuous-detail'),refresh=document.getElementById('continuous-refresh');
const evidence=document.getElementById('continuous-explanation');
let snapshot=null,busy=false;
function render(){const x=continuousStatus(snapshot);setStatus(status,!x.market?'unavailable':x.probability===null?'stale':'ready',x.status);detail.textContent=x.market?x.market+' / '+x.interval+' · '+(x.probability===null?'No current probability':'Candidate probability up '+(x.probability*100).toFixed(2)+'%')+' · Resolved '+(x.resolved??'—')+' · Long observations '+(x.long??'—')+' · Short observations '+(x.short??'—')+(x.quality?.coverage!=null?' · Matured coverage '+(x.quality.coverage*100).toFixed(1)+'%':'')+' · Current pending '+(x.quality?.pending??'—')+' · Expired unresolved '+(x.quality?.expired??'—')+' · Missed windows '+(x.quality?.missing??'—')+' · Prediction lag p95 '+(x.quality?.lag??'—')+' ms':'';const e=x.explanation;const fmt=v=>v.toFixed(6);const value=e?FEATURE_NAMES.map((name,i)=>name+': '+fmt(e.values[i])+' | XGB '+fmt(e.xgboost.contributions[i])+' | LGB '+fmt(e.lightgbm.contributions[i])).concat(['XGB bias '+fmt(e.xgboost.bias)+' / raw margin '+fmt(e.xgboost.margin),'LGB bias '+fmt(e.lightgbm.bias)+' / raw margin '+fmt(e.lightgbm.margin)]).join('\n'):'No current model-specific contribution evidence';if(evidence.textContent!==value)evidence.textContent=value;}
async function poll(){if(busy)return;busy=true;const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),5000);try{const r=await fetch('continuous-status.json',{cache:'no-store',signal:controller.signal});if(!r.ok)throw Error();const text=await r.text();if(text.length>65536)throw Error();snapshot=JSON.parse(text);}catch{snapshot=null;}finally{busy=false;clearTimeout(timer);render();}}
refresh.addEventListener('click',poll);
if(['localhost','127.0.0.1'].includes(location.hostname)){poll();setInterval(poll,15000);}
else render();
setInterval(render,1000);
