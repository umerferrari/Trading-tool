// SPDX-License-Identifier: MIT
// Research observation archive. This does not authorize or simulate a fill.
export const HORIZON_MS=300000;
export const SCENARIO_FEE=.0005;
// Directional close-only scenario, not an executed order or a stop/target outcome.
function scenario(e,close){if(!['long','short'].includes(e.direction))return null;const signed=(e.direction==='long'?1:-1)*(close-e.entry),cost=(e.entry+close)*SCENARIO_FEE,net=(signed-cost)/(e.entry*(1+SCENARIO_FEE));return Number.isFinite(net)?{direction:e.direction,feePerSide:SCENARIO_FEE,netReturn:net,basis:'hypothetical entry to future candle close; no exit depth, slippage or funding'}:null;}
export function outcomeFor(event,candles,now){
 if(event.event!=='DETECTED'||!Number.isSafeInteger(event.firstSeen)||!Number.isFinite(event.entry)||event.entry<=0)return null;
 // Use the first complete minute starting strictly after detection, never the partially observed bar.
 const start=(Math.floor(event.firstSeen/60000)+1)*60000,end=start+HORIZON_MS;
 if(now<end)return {status:'PENDING',end};
 const rows=(candles||[]).filter(x=>x.t>=start&&x.t<end).sort((a,b)=>a.t-b.t);
 if(rows.length!==5||rows.some((x,i)=>x.t!==start+i*60000||!Number.isFinite(x.c)||x.c<=0))return {status:'UNRESOLVED',end};
 const close=rows.at(-1).c,s=scenario(event,close);return {status:'OBSERVED',end,close,change:close/event.entry-1,...(s?{scenario:s}:{})};
}
export function archiveSummary(events,candles,now){
 const seen=new Set(),rows=[];
 for(const e of events){if(e.event!=='DETECTED'||seen.has(e.id))continue;seen.add(e.id);const x=outcomeFor(e,candles[e.coin],now);if(x)rows.push({id:e.id,coin:e.coin,firstSeen:e.firstSeen,entry:e.entry,...x});}
 return rows;
}
// Independent page runs avoid cross-tab overwrites. Archive writes are async and bounded.
export async function openArchive(factory=globalThis.indexedDB,name='ferrari-opportunity-archive'){
 if(!factory)throw Error('IndexedDB unavailable');
 const db=await new Promise((resolve,reject)=>{const r=factory.open(name,2);r.onupgradeneeded=()=>{if(!r.result.objectStoreNames.contains('runs'))r.result.createObjectStore('runs',{keyPath:'id'});if(!r.result.objectStoreNames.contains('meta'))r.result.createObjectStore('meta');};r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(r.error);r.onblocked=()=>reject(Error('Archive blocked'));});
 db.onversionchange=()=>db.close();return db;
}
export function saveRun(db,run){
 return new Promise((resolve,reject)=>{const tx=db.transaction(['runs','meta'],'readwrite',{durability:'strict'}),store=tx.objectStore('runs'),meta=tx.objectStore('meta');let result;store.put(run);const req=store.getAll();req.onsuccess=()=>{const rows=req.result.sort((a,b)=>b.updated-a.updated||a.id.localeCompare(b.id));const removed=rows.slice(20);for(const old of removed)store.delete(old.id);const count=meta.get('evictedRuns');count.onsuccess=()=>{const evicted=(count.result??0)+removed.length;meta.put(evicted,'evictedRuns');result={retained:rows.length-removed.length,evicted};};};tx.oncomplete=()=>resolve(result);tx.onerror=()=>reject(tx.error);tx.onabort=()=>reject(tx.error||Error('Archive aborted'));});
}
export function readArchiveInfo(db){return new Promise((resolve,reject)=>{const tx=db.transaction(['runs','meta'],'readonly'),r=tx.objectStore('runs').getAll(),m=tx.objectStore('meta').get('evictedRuns');tx.oncomplete=()=>resolve({runs:r.result.sort((a,b)=>b.updated-a.updated),evictedRuns:m.result??0});tx.onerror=()=>reject(tx.error);tx.onabort=()=>reject(tx.error||Error('Archive read aborted'));});}
export async function readRuns(db){return (await readArchiveInfo(db)).runs;}

// Re-evaluate unresolved observations from previous page runs without inventing fills.
// Preserve the first completed observation, including when exchange history later changes.
export function recoverOutcomes(run,candles,now){
 const events=Array.isArray(run?.observations)?run.observations.slice(0,250):Array.isArray(run?.events)?run.events.slice(0,250):[];
 const prior=new Map((Array.isArray(run?.outcomes)?run.outcomes.slice(0,250):[]).map(x=>[x?.id,x]));
 return archiveSummary(events,candles,now).map(row=>{
  const old=prior.get(row.id);
  if(old?.status==='OBSERVED'&&old.coin===row.coin&&old.firstSeen===row.firstSeen&&old.entry===row.entry&&old.end===row.end&&now>=row.end&&Number.isFinite(old.close)&&old.close>0&&Number.isFinite(old.change)&&Math.abs(old.change-(old.close/row.entry-1))<1e-10){const e=events.find(x=>x.id===row.id&&x.event==='DETECTED'),s=e&&scenario(e,old.close),{scenario:ignored,...frozen}=old;return {...frozen,...(s?{scenario:s}:{})};}
  return row;
 });
}
export function recoverRuns(db,candles,now,currentId){
 return new Promise((resolve,reject)=>{
  const tx=db.transaction('runs','readwrite',{durability:'strict'}),store=tx.objectStore('runs'),req=store.getAll();
  let summary={runs:0,observed:0,pending:0,unresolved:0};
  req.onsuccess=()=>{
   try{
    for(const run of req.result){
     if(run.id===currentId)continue;
     const outcomes=recoverOutcomes(run,candles,now);
     if(JSON.stringify(outcomes)!==JSON.stringify(run.outcomes))store.put({...run,outcomes});
     summary.runs++;
     for(const x of outcomes)if(x.status==='OBSERVED')summary.observed++;else if(x.status==='PENDING')summary.pending++;else summary.unresolved++;
    }
   }catch(e){tx.abort();reject(e);}
  };
  tx.oncomplete=()=>resolve(summary);tx.onerror=()=>reject(tx.error);tx.onabort=()=>reject(tx.error||Error('Archive recovery aborted'));
 });
}
