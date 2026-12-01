// SPDX-License-Identifier: MIT
// Paper commands replace records rather than mutate them. Freeze existing audit rows
// and positions to make shared history safe; clone only mutable containers.
function frozenRecord(x){return Object.isFrozen(x)?x:Object.freeze(x);}
export function draftPaper(p){
 const positions=Object.fromEntries(Object.entries(p.positions).map(([k,v])=>[k,frozenRecord(v)]));
 return {...p,positions,last:{...p.last},closed:p.closed.map(frozenRecord),events:p.events.map(frozenRecord)};
}
function sameRecord(a,b){
 if(a===b)return true;
 if(!a||!b)return false;
 const keys=Object.keys(a);return keys.length===Object.keys(b).length&&keys.every(k=>Object.hasOwn(b,k)&&Object.is(a[k],b[k]));
}
function sameMap(a,b){
 const keys=Object.keys(a);return keys.length===Object.keys(b).length&&keys.every(k=>Object.hasOwn(b,k)&&sameRecord(a[k],b[k]));
}
function sameArray(a,b){return a.length===b.length&&a.every((v,i)=>sameRecord(v,b[i]));}
export function samePaper(a,b){
 if(a===b)return true;
 const containers=new Set(['positions','last','closed','events']);
 const keys=Object.keys(a);
 if(keys.length!==Object.keys(b).length||!keys.every(k=>Object.hasOwn(b,k)&& (containers.has(k)||Object.is(a[k],b[k]))))return false;
 return sameMap(a.positions,b.positions)&&sameRecord(a.last,b.last)&&sameArray(a.closed,b.closed)&&sameArray(a.events,b.events);
}
