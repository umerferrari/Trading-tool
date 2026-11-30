// SPDX-License-Identifier: MIT
// Research observation archive. This does not authorize or simulate a fill.
export const HORIZON_MS=300000;
export function outcomeFor(event,candles,now){
 if(event.event!=='DETECTED'||!Number.isSafeInteger(event.firstSeen)||!Number.isFinite(event.entry)||event.entry<=0)return null;
 // Use the first complete minute starting strictly after detection, never the partially observed bar.
 const start=(Math.floor(event.firstSeen/60000)+1)*60000,end=start+HORIZON_MS;
 if(now<end)return {status:'PENDING',end};
 const rows=(candles||[]).filter(x=>x.t>=start&&x.t<end).sort((a,b)=>a.t-b.t);
 if(rows.length!==5||rows.some((x,i)=>x.t!==start+i*60000||!Number.isFinite(x.c)||x.c<=0))return {status:'UNRESOLVED',end};
 return {status:'OBSERVED',end,close:rows.at(-1).c,change:rows.at(-1).c/event.entry-1};
}
export function archiveSummary(events,candles,now){
 const seen=new Set(),rows=[];
 for(const e of events){if(e.event!=='DETECTED'||seen.has(e.id))continue;seen.add(e.id);const x=outcomeFor(e,candles[e.coin],now);if(x)rows.push({id:e.id,coin:e.coin,firstSeen:e.firstSeen,entry:e.entry,...x});}
 return rows;
}
// Independent page runs avoid cross-tab overwrites. Archive writes are async and bounded.
export async function openArchive(factory=globalThis.indexedDB){
 if(!factory)throw Error('IndexedDB unavailable');
 const db=await new Promise((resolve,reject)=>{const r=factory.open('ferrari-opportunity-archive',1);r.onupgradeneeded=()=>r.result.createObjectStore('runs',{keyPath:'id'});r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(r.error);r.onblocked=()=>reject(Error('Archive blocked'));});
 db.onversionchange=()=>db.close();return db;
}
export function saveRun(db,run){
 return new Promise((resolve,reject)=>{const tx=db.transaction('runs','readwrite'),store=tx.objectStore('runs');store.put(run);const req=store.getAll();req.onsuccess=()=>{const rows=req.result.sort((a,b)=>b.updated-a.updated||a.id.localeCompare(b.id));for(const old of rows.slice(20))store.delete(old.id);};tx.oncomplete=()=>resolve();tx.onerror=()=>reject(tx.error);tx.onabort=()=>reject(tx.error||Error('Archive aborted'));});
}
export function readRuns(db){return new Promise((resolve,reject)=>{const tx=db.transaction('runs','readonly'),r=tx.objectStore('runs').getAll();r.onsuccess=()=>resolve(r.result.sort((a,b)=>b.updated-a.updated));r.onerror=()=>reject(r.error);});}
