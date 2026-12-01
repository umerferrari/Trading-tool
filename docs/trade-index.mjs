// SPDX-License-Identifier: MIT
// Per-state, per-market identity index; only retained trades are indexed.
export const TAPE_LIMIT=2000;
const indices=new WeakMap();
const identity=x=>x.t+':'+x.id;
export function tradeIndex(state,coin,rows){
 let markets=indices.get(state);if(!markets){markets=new Map();indices.set(state,markets);}
 let index=markets.get(coin);
 if(!index||index.rows!==rows){index={rows,byId:new Map(rows.map(x=>[identity(x),x]))};markets.set(coin,index);}
 return index;
}
export function mergeTradeBatch(index,added,limit=TAPE_LIMIT){
 const a=index.rows,b=[...added].sort((x,y)=>x.t-y.t),merged=[];let i=0,j=0;
 while(i<a.length||j<b.length){if(j===b.length||(i<a.length&&a[i].t<=b[j].t))merged.push(a[i++]);else merged.push(b[j++]);}
 const cut=Math.max(0,merged.length-limit),removed=merged.slice(0,cut);
 for(const x of removed)index.byId.delete(identity(x));
 const rows=merged.slice(cut);index.rows=rows;
 return {rows,discarded:cut,truncatedThrough:removed.at(-1)?.t??null};
}
