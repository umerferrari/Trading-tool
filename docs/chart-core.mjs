// SPDX-License-Identifier: MIT
// Complete UTC-aligned buckets only. No imputation or look-ahead.
export function aggregateCandles(rows,minutes=1,now=Date.now()){
 if(![1,5,15].includes(minutes))throw Error('Unsupported interval');
 const step=minutes*60000, groups=new Map();
 for(const r of rows){if(!Number.isSafeInteger(r.t)||r.t%60000||r.t+60000>now||![r.o,r.h,r.l,r.c].every(v=>Number.isFinite(v)&&v>0)||r.h<Math.max(r.o,r.c,r.l)||r.l>Math.min(r.o,r.c)||!Number.isFinite(r.v)||r.v<0)continue;const t=Math.floor(r.t/step)*step;let g=groups.get(t);if(!g)groups.set(t,g=new Map());g.set(r.t,r);}
 return [...groups].sort((a,b)=>a[0]-b[0]).flatMap(([t,g])=>{if(t+step>now||g.size!==minutes)return [];const a=Array.from({length:minutes},(_,i)=>g.get(t+i*60000));if(a.some(x=>!x))return [];return [{t,o:a[0].o,h:Math.max(...a.map(x=>x.h)),l:Math.min(...a.map(x=>x.l)),c:a.at(-1).c,v:a.reduce((n,x)=>n+x.v,0)}];});
}
export function viewWindow(rows,count,offset){const end=Math.max(0,rows.length-Math.max(0,Math.min(Math.max(0,rows.length-1),Math.floor(offset))));return rows.slice(Math.max(0,end-Math.max(1,Math.floor(count))),end);}
export function closestBar(rows,time,step){let best=null,delta=Infinity;for(const r of rows){const d=Math.abs(r.t+step/2-time);if(d<delta){delta=d;best=r;}}return delta<=step/2?best:null;}
export function latencySummary(trades,now=Date.now()){
 const values=trades.filter(t=>t.t>=now-60000&&t.t<=now&&Number.isFinite(t.received)&&t.received>=t.t&&t.received<=now).map(t=>t.received-t.t).sort((a,b)=>a-b);const q=p=>values.length?values[Math.max(0,Math.ceil(p*values.length)-1)]:null;return {n:values.length,p50:q(.5),p95:q(.95)};
}

// Historical replay arriving on subscription is not evidence of live transport latency.
// Preserve the all-message measure as well as a separately qualified session measure.
export function sessionLatency(trades,now,subscribedAt){
 const all=latencySummary(trades,now);
 const observed=Number.isFinite(subscribedAt)&&subscribedAt>0?latencySummary(trades.filter(t=>t.t>=subscribedAt),now):{n:0,p50:null,p95:null};
 const recent=trades.filter(t=>t.t>=now-60000&&t.t<=now);
 const diagnostics={recent:recent.length,preSubscription:recent.filter(t=>Number.isFinite(subscribedAt)&&subscribedAt>0&&t.t<subscribedAt).length,negativeClock:recent.filter(t=>Number.isFinite(t.received)&&t.received<t.t).length,futureReceipt:recent.filter(t=>Number.isFinite(t.received)&&t.received>now).length,missingReceipt:recent.filter(t=>!Number.isFinite(t.received)).length};
 return {all,observed,diagnostics};
}

// Chart consumers share closed-candle aggregation for immutable source snapshots.
// Ingest and history merge replace candle arrays rather than mutating them.
// A new UTC minute invalidates the cached result even without an incoming candle.
// Weak keys permit obsolete source snapshots to be garbage collected.
export function createClosedCandleCache(){
 const sources=new WeakMap();let hits=0,computations=0;
 return {get(rows,minutes,now){
  if(!Array.isArray(rows)||!Number.isFinite(now)||![1,5,15].includes(minutes))throw Error('Invalid chart cache input');
  const bucket=Math.floor(now/60000);let periods=sources.get(rows);
  if(!periods){periods=new Map();sources.set(rows,periods);}
  const prior=periods.get(minutes);if(prior?.bucket===bucket){hits++;return prior.rows;}
  const result=aggregateCandles(rows,minutes,now);computations++;
  periods.set(minutes,{bucket,rows:result});return result;
 },stats(){return {hits,computations};}};
}
const sharedClosedCandleCache=createClosedCandleCache();
export const cachedClosedCandles=sharedClosedCandleCache.get;
export const chartCacheStats=sharedClosedCandleCache.stats;
export function visibleLevels(levels,lo,hi){if(!levels||!Number.isFinite(lo)||!Number.isFinite(hi)||lo>=hi)return {visible:[],offscreen:[]};const all=[['Entry',levels.entry],['Stop',levels.stop],['Target',levels.target]].filter(([,v])=>Number.isFinite(v)&&v>0);return {visible:all.filter(([,v])=>v>=lo&&v<=hi),offscreen:all.filter(([,v])=>v<lo||v>hi).map(([name,v])=>({name,side:v<lo?'below':'above'}))};}
