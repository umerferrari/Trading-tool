// SPDX-License-Identifier: MIT
export const OPTIONAL=['watchlist-panel','book-panel','tape-panel'];
export const PREF_KEY='ferrari-quant-overview-v1';
export function normalizePreferences(value){
 const defaults=Object.fromEntries(OPTIONAL.map(id=>[id,true]));
 if(value&&typeof value==='object'&&!Array.isArray(value))for(const id of OPTIONAL)if(typeof value[id]==='boolean')defaults[id]=value[id];
 return defaults;
}
export function readPreferences(storage){try{return normalizePreferences(JSON.parse(storage.getItem(PREF_KEY)));}catch{return normalizePreferences(null);}}
export function savePreferences(storage,prefs){try{storage.setItem(PREF_KEY,JSON.stringify(normalizePreferences(prefs)));return true;}catch{return false;}}
