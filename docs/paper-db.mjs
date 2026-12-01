// SPDX-License-Identifier: MIT
// One writer is held by the existing document Web Lock. No synchronous per-tick writes.
import {KEY,decodeCheckpoint,encodeCheckpoint} from './paper-storage.mjs';
import {newPaper} from './paper.mjs';
export const MIGRATED=KEY+'-indexeddb';
export async function openPaperDb(factory=globalThis.indexedDB){
 if(!factory)throw Error('IndexedDB unavailable');
 const db=await new Promise((resolve,reject)=>{const r=factory.open('ferrari-paper-ledger',1);r.onupgradeneeded=()=>r.result.createObjectStore('checkpoint');r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(r.error);r.onblocked=()=>reject(Error('Ledger blocked'));});
 db.onversionchange=()=>db.close();return db;
}
export function readRaw(db){return new Promise((resolve,reject)=>{const tx=db.transaction('checkpoint','readonly'),r=tx.objectStore('checkpoint').get('current');let raw;r.onsuccess=()=>{raw=r.result;};tx.oncomplete=()=>resolve(raw??null);tx.onabort=()=>reject(tx.error||Error('Read aborted'));tx.onerror=()=>reject(tx.error);});}
export function writeRaw(db,raw){
 decodeCheckpoint(raw);
 return new Promise((resolve,reject)=>{const tx=db.transaction('checkpoint','readwrite',{durability:'strict'});tx.objectStore('checkpoint').put(raw,'current');tx.oncomplete=()=>resolve(raw);tx.onabort=()=>reject(tx.error||Error('Write aborted'));tx.onerror=()=>reject(tx.error);});
}
export async function recoverCheckpoint(db,storage){
 const raw=await readRaw(db), marker=storage.getItem(MIGRATED);
 if(raw!==null){const paper=decodeCheckpoint(raw);if(marker!=='1')storage.setItem(MIGRATED,'1');return {paper,raw};}
 if(marker!==null)throw Error('Migrated checkpoint missing; no stale rollback');
 const old=storage.getItem(KEY),paper=old===null?newPaper():decodeCheckpoint(old);
 const encoded=encodeCheckpoint(paper);await writeRaw(db,encoded);
 storage.setItem(MIGRATED,'1'); // Keep legacy bytes as recovery evidence, never silently reuse them.
 return {paper,raw:encoded};
}
