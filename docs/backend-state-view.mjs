// SPDX-License-Identifier: MIT
import {backendState,modelWatch} from './backend-state.mjs';
const $=id=>document.getElementById(id);
let payload=null,busy=false;
const local=['localhost','127.0.0.1'].includes(location.hostname);
function render(){
 const x=backendState(payload),p=x.paper;
 $('backend-paper-status').textContent=p.available?(p.halted?'HALTED':p.enabled?'ACTIVE · virtual only':'PAUSED'):'UNAVAILABLE · local worker not connected';
 $('backend-paper-detail').textContent=p.available?'Virtual equity $'+p.equity.toFixed(2)+' · Open '+p.positions+' · Retained exits '+p.closed:'No fresh backend balance';
 $('model-watch').textContent=modelWatch(x.research,$('coin').value);
}
async function poll(){
 if(!local||busy)return;
 busy=true;const ctl=new AbortController(),timer=setTimeout(()=>ctl.abort(),4000);
 try{const r=await fetch('desk-state.json',{cache:'no-store',signal:ctl.signal});if(!r.ok)throw Error();const t=await r.text();if(t.length>65536)throw Error();payload=JSON.parse(t);}catch{payload=null;}finally{busy=false;clearTimeout(timer);render();}
}
$('backend-refresh').disabled=!local;$('backend-refresh').addEventListener('click',poll);
$('coin').addEventListener('change',render);
if(local){void poll();setInterval(poll,5000);}
setInterval(render,1000);render();
