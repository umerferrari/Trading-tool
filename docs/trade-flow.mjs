// SPDX-License-Identifier: MIT
// Bounded incremental sums of the retained tape, not an exchange-wide archive.
// Store per-array cache privately, so worker structured clones remain plain data.
const cache=new WeakMap();
function weight(x){return x.px*x.sz;}
export function retainedFlow(rows,now){
 if(!Array.isArray(rows)||!rows.length)return {buy:0,sell:0,count:0};
 const cutoff=now-60000;
 let c=cache.get(rows);
 // Immutable replacement on ingest; for an unchanged sorted array move window edges only.
 if(!c||now<c.now){c={now,start:0,end:0,buy:0,sell:0};cache.set(rows,c);}
 const apply=(t,sign)=>{if(t.side==='B')c.buy+=sign*weight(t);else c.sell+=sign*weight(t);};
 while(c.end<rows.length&&rows[c.end].t<=now){apply(rows[c.end++],1);}
 while(c.start<c.end&&rows[c.start].t<cutoff){apply(rows[c.start++],-1);}
 c.now=now;
 return {buy:Math.max(0,c.buy),sell:Math.max(0,c.sell),count:c.end-c.start};
}
export function arrivalBuckets(rows,now,count=20,step=3000){
 const bins=Array(count).fill(0),start=now-count*step;
 for(const t of rows||[]){const i=Math.floor((t.t-start)/step);if(i>=0&&i<count)bins[i]++;}
 return bins;
}
