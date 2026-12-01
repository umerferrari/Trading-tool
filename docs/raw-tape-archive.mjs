// SPDX-License-Identifier: MIT
// Local bounded raw public-trade recording; never a complete exchange archive.
export const ARCHIVE_LIMIT=1000, MAX_RAW_CHARS=32768, PENDING_LIMIT=100;
export function tapeRecord(run,kind,received,raw=null){
 if(typeof run!=='string'||!run||!Number.isSafeInteger(received)||received<0||!['attempt','connected','disconnected','trades'].includes(kind))throw Error('Invalid archive record');
 if(kind==='trades'&&(typeof raw!=='string'||raw.length>MAX_RAW_CHARS))return null;
 return {run,kind,received,raw:kind==='trades'?raw:null};
}
export function openTapeArchive(factory=globalThis.indexedDB,name='ferrari-raw-tape-v1'){
 return new Promise((resolve,reject)=>{if(!factory){reject(Error('IndexedDB unavailable'));return;}const r=factory.open(name,1);r.onupgradeneeded=()=>{r.result.createObjectStore('events',{autoIncrement:true});r.result.createObjectStore('meta');};r.onsuccess=()=>{const db=r.result;db.onversionchange=()=>db.close();resolve(db);};r.onerror=()=>reject(r.error);r.onblocked=()=>reject(Error('Archive blocked'));});
}
export function appendTape(db,records){
 return new Promise((resolve,reject)=>{const tx=db.transaction(['events','meta'],'readwrite'),events=tx.objectStore('events'),meta=tx.objectStore('meta');let result;
 for(const row of records)events.add(row);
 const keys=events.getAllKeys();keys.onsuccess=()=>{const removed=Math.max(0,keys.result.length-ARCHIVE_LIMIT);for(const key of keys.result.slice(0,removed))events.delete(key);
 const prior=meta.get('evicted');prior.onsuccess=()=>{const evicted=(prior.result??0)+removed;meta.put(evicted,'evicted');result={retained:keys.result.length-removed,evicted};};};
 tx.oncomplete=()=>resolve(result);tx.onabort=()=>reject(tx.error||Error('Archive transaction aborted'));tx.onerror=()=>reject(tx.error||Error('Archive transaction failed'));});
}
export function readTape(db){
 return new Promise((resolve,reject)=>{const tx=db.transaction(['events','meta'],'readonly'),events=tx.objectStore('events').getAll(),meta=tx.objectStore('meta').get('evicted');tx.oncomplete=()=>resolve({schema:1,source:'Hyperliquid public WebSocket raw trade messages and connection markers',retained:events.result.length,evicted:meta.result??0,records:events.result,limitations:'Local bounded archive; not exchange-wide coverage. Connection markers and local loss markers describe known gaps only. Browser storage may be evicted. Receipt clock uncalibrated.'});tx.onerror=()=>reject(tx.error);tx.onabort=()=>reject(tx.error||Error('Archive read aborted'));});
}
export function createTapeRecorder(run,onStatus=()=>{},factory=globalThis.indexedDB){
 let db=null,queue=[],lost=0,busy=null,retained=0,evicted=0,failed=false;
 const report=()=>onStatus({retained,evicted,pending:queue.length,lost,available:!!db,failed});
 const ready=openTapeArchive(factory).then(x=>{db=x;report();}).catch(()=>{failed=true;report();});
 function record(kind,received,raw=null){const row=tapeRecord(run,kind,received,raw);if(!row||queue.length>=PENDING_LIMIT){lost++;return;}queue.push(row);}
 async function flush(){await ready;if(busy)return busy;if(!db){lost+=queue.length;queue=[];report();return;}if(!queue.length&&!lost)return;
  const batch=queue;queue=[];const dropped=lost;lost=0;if(dropped)batch.push({run,kind:'local-loss',received:Date.now(),count:dropped,raw:null});
  busy=appendTape(db,batch).then(x=>{retained=x.retained;evicted=x.evicted;failed=false;}).catch(()=>{lost+=dropped+batch.filter(x=>x.kind!=='local-loss').length;failed=true;}).finally(()=>{busy=null;report();});return busy;
 }
 return {record,flush,async exportData(){await flush();await flush();if(!db)throw Error('Archive unavailable');return {...await readTape(db),unpersistedLoss:lost,pending:queue.length};}};
}
