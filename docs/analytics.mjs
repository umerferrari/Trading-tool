// SPDX-License-Identifier: MIT
// Descriptive research analytics only. No predictions, orders, or account access.
import {COINS, isFresh} from './market.mjs';
const MINUTE=60000;
export function closedReturns(candles,now=Date.now(),limit=20){
 const a=(candles||[]).filter(x=>x.t+MINUTE<=now).slice(-(limit+1));
 if(a.length<2||now-a.at(-1).t>3*MINUTE)return [];
 const out=[];
 for(let i=1;i<a.length;i++){
  const p=a[i-1],q=a[i];
  if(q.t-p.t!==MINUTE||!Number.isFinite(p.c)||!Number.isFinite(q.c)||p.c<=0||q.c<=0){out.length=0;continue;}
  const r=Math.log(q.c)-Math.log(p.c);if(!Number.isFinite(r)){out.length=0;continue;}out.push({t:q.t,r});
 }
 return out;
}
export function volatility(rows,min=10){
 if(rows.length<min)return null;
 const a=rows.map(x=>x.r),mean=a.reduce((s,x)=>s+x,0)/a.length;
 return Math.sqrt(a.reduce((s,x)=>s+(x-mean)**2,0)/(a.length-1));
}
export function correlation(a,b,min=10){
 const lookup=new Map(b.map(x=>[x.t,x.r]));const pairs=a.filter(x=>lookup.has(x.t)).map(x=>[x.r,lookup.get(x.t)]);
 if(pairs.length<min)return null;
 const n=pairs.length, mx=pairs.reduce((s,p)=>s+p[0],0)/n,my=pairs.reduce((s,p)=>s+p[1],0)/n;
 let xx=0,yy=0,xy=0;for(const [x,y] of pairs){xx+=(x-mx)**2;yy+=(y-my)**2;xy+=(x-mx)*(y-my);}
 const denom=Math.sqrt(xx*yy);return denom>0&&Number.isFinite(denom)?Math.max(-1,Math.min(1,xy/denom)):null;
}
export function sweep(book,side,notional,now=Date.now()){
 if(!book||!isFresh(book.at,now)||!['buy','sell'].includes(side)||!Number.isFinite(notional)||notional<=0)return null;
 const mid=(book.bid+book.ask)/2,levels=side==='buy'?book.asks:book.bids;
 if(!Number.isFinite(mid)||mid<=0||!Array.isArray(levels))return null;
 let remaining=notional,qty=0,filled=0;
 for(const {px,sz} of levels){if(!Number.isFinite(px)||!Number.isFinite(sz)||px<=0||sz<=0)return null;const value=Math.min(remaining,px*sz);qty+=value/px;filled+=value;remaining-=value;if(remaining<=1e-8*notional)break;}
 const complete=remaining<=1e-8*notional,average=qty>0?filled/qty:null;
 return {complete,coverage:Math.min(1,filled/notional),average,impactBps:complete&&average!==null?(side==='buy'?average/mid-1:1-average/mid)*10000:null};
}
export function feedHealth(s,coin,now=Date.now()){
 const m=s.mids[coin],b=s.books[coin],c=(s.candles[coin]||[]).filter(x=>x.t+MINUTE<=now),t=s.trades[coin]||[];
 const age=x=>Number.isFinite(x)&&x>0?Math.max(0,(now-x)/1000):null;
 const gaps=c.slice(1).filter((x,i)=>x.t-c[i].t!==MINUTE).length;
 return {coin,midAge:age(m?.at),bookAge:age(b?.at),candleAge:age(c.at(-1)?.t+MINUTE),gaps,retained:t.length,capped:t.length>=2000,discarded:s.tradeCoverage?.[coin]?.discarded??0,truncatedThrough:s.tradeCoverage?.[coin]?.truncatedThrough??null,ready:!s.tradeFaults?.[coin]&&isFresh(m?.at,now)&&isFresh(b?.at,now)};
}
export function researchSnapshot(s,now=Date.now(),notional=1000){
 const health=COINS.map(c=>feedHealth(s,c,now));
 const returns=Object.fromEntries(COINS.map(c=>[c,closedReturns(s.candles[c],now)]));
 return {schema:1,source:'Hyperliquid public browser session',at:new Date(now).toISOString(),notional,health,markets:COINS.map((c,i)=>({coin:c,observations:returns[c].length,volatility:volatility(returns[c]),buy:health[i].ready?sweep(s.books[c],'buy',notional,now):null,sell:health[i].ready?sweep(s.books[c],'sell',notional,now):null})),correlations:COINS.map(c=>COINS.map(k=>correlation(returns[c],returns[k])))};
}
