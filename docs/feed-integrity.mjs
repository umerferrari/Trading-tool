// SPDX-License-Identifier: MIT
import {COINS,ingest,createMarket} from './market.mjs';
export const INFO='https://api.hyperliquid.xyz/info';
export async function info(payload,signal){
 const r=await fetch(INFO,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload),signal});
 if(!r.ok)throw Error(`Exchange HTTP ${r.status}`);return r.json();
}
export function mergeHistory(s,coin,rows,start,end,now=Date.now()){
 if(!COINS.includes(coin)||!Array.isArray(rows)||rows.length>500||start%60000||end%60000||end<=start)throw Error('Invalid history request');
 const temp=createMarket(), seen=new Map();
 for(const r of rows){if(r?.s!==coin||r.i!=='1m'||!Number.isSafeInteger(r.t)||r.t%60000||r.T!==r.t+59999)throw Error('Invalid candle identity');if(r.t<start||r.t>=end)continue;
  if(!ingest(temp,{channel:'candle',data:r},now))throw Error('Invalid candle');const v=JSON.stringify([r.o,r.h,r.l,r.c,r.v].map(Number));if(seen.has(r.t)&&seen.get(r.t)!==v)throw Error('Conflicting historical candle');seen.set(r.t,v);
 }
 if(!seen.size)throw Error('No historical candles');
 // REST closed bars replace old closed bars; never overwrite the streaming open bar.
 const map=new Map((s.candles[coin]||[]).map(x=>[x.t,x]));for(const x of temp.candles[coin]||[])map.set(x.t,x);
 s.candles[coin]=[...map.values()].sort((a,b)=>a.t-b.t).slice(-180);
 return {received:seen.size,missing:(end-start)/60000-seen.size};
}
export function reconcileTrades(stream,rest,coin,now=Date.now()){
 if(!COINS.includes(coin)||!Array.isArray(rest)||rest.length>5000)return {status:'UNAVAILABLE',matches:0};
 const map=new Map(), same=(a,b)=>a.px===b.px&&a.sz===b.sz&&a.side===b.side;
 for(const x of rest){
  if(x?.coin!==coin||!Number.isSafeInteger(x.tid)||x.tid<0||!Number.isSafeInteger(x.time)||x.time<=0||x.time>now+5000||!Number.isFinite(Number(x.px))||Number(x.px)<=0||!Number.isFinite(Number(x.sz))||Number(x.sz)<=0||!['A','B'].includes(x.side))return {status:'UNAVAILABLE',matches:0};
  const k=`${x.time}:${x.tid}`,value={px:Number(x.px),sz:Number(x.sz),side:x.side};
  if(map.has(k)&&!same(map.get(k),value))return {status:'MISMATCH',matches:0};
  map.set(k,value);
 }
 let matches=0;for(const x of stream||[]){const k=`${x.t}:${x.id}`;if(map.has(k)){if(!same(map.get(k),x))return {status:'MISMATCH',matches};matches++;}}
 return {status:matches?'OVERLAP MATCH':'NO OVERLAP',matches};
}
