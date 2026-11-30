// SPDX-License-Identifier: MIT
import {researchSnapshot} from './analytics.mjs';
// One in-flight job and one latest pending snapshot. No trade execution in worker.
export function createAnalyticsRunner(makeWorker=()=>new Worker(new URL('./analytics-worker.mjs',import.meta.url),{type:'module'})){
 let worker=null,busy=null,queued=null,id=0,timer=null;
 const fallback=j=>{if(j&&j.id===id)j.callback(researchSnapshot(j.state,j.now,j.notional));};
 function drain(){if(busy||!queued)return;const j=queued;queued=null;if(!worker){fallback(j);return;}busy=j;timer=setTimeout(fail,3000);try{worker.postMessage({id:j.id,state:j.state,now:j.now,notional:j.notional});}catch{fail();}}
 function fail(){clearTimeout(timer);worker?.terminate();worker=null;const j=queued||busy;busy=null;queued=null;fallback(j);}
 try{worker=makeWorker();worker.onmessage=({data})=>{if(!busy||data.id!==busy.id)return;clearTimeout(timer);const j=busy;busy=null;if(j.id===id){if(data.error)fallback(j);else j.callback(data.snapshot);}drain();};worker.onerror=fail;worker.onmessageerror=fail;}catch{worker=null;}
 return {request(state,now,notional,callback){const snapshot={...state,trades:Object.fromEntries(Object.entries(state.trades).map(([coin,rows])=>[coin,{length:rows.length}]))}; // only retained counts are needed by analytics
 queued={id:++id,state:structuredClone(snapshot),now,notional,callback};drain();},invalidate(){id++;queued=null;},close(){id++;clearTimeout(timer);worker?.terminate();worker=null;busy=null;queued=null;}};
}
