// SPDX-License-Identifier: MIT
import {retainedFlow} from './trade-flow.mjs';
import {tradeIndex,mergeTradeBatch} from './trade-index.mjs';
export const COINS = ['BTC','ETH','SOL','HYPE','AVAX'];
export const FRESH_MS = 20000;
const positive = x => (typeof x==='number'||(typeof x==='string'&&x.trim()!=='')) && Number.isFinite(Number(x)) && Number(x)>0;
const nonnegative = x => (typeof x==='number'||(typeof x==='string'&&x.trim()!=='')) && Number.isFinite(Number(x)) && Number(x)>=0;
const validTime = (t,now) => Number.isFinite(t) && t>0 && t<=now+5000;
export function createMarket(){return {mids:{},books:{},candles:{},trades:{},tradeCoverage:{},contexts:{},tradeFaults:{},lastMid:0};}
export function ingest(s,msg,now=Date.now()){
  if(!msg || typeof msg!=='object')return false;
  const d=msg.data;
  if(msg.channel==='allMids' && d?.mids){let count=0;for(const c of COINS)if(positive(d.mids[c])){s.mids[c]={price:Number(d.mids[c]),at:now};count++;}if(count)s.lastMid=now;return !!count;}
  if(msg.channel==='activeAssetCtx' && COINS.includes(d?.coin) && d.ctx && positive(d.ctx.markPx) && positive(d.ctx.oraclePx)){
    s.contexts[d.coin]={mark:Number(d.ctx.markPx),oracle:Number(d.ctx.oraclePx),at:now};return true;
  }
  if(msg.channel==='l2Book' && COINS.includes(d?.coin) && validTime(Number(d.time),now) && Array.isArray(d.levels) && d.levels.length===2){
    if(d.levels.some(side=>!Array.isArray(side)||!side.length||side.some(x=>!x||!positive(x.px)||!positive(x.sz))))return false;
    const sides=d.levels.map(side=>side.map(x=>({px:Number(x.px),sz:Number(x.sz)}))); 
    if(!sides[0].length||!sides[1].length||sides.some((side,i)=>side.some((x,j)=>j>0&&(i===0?x.px>=side[j-1].px:x.px<=side[j-1].px))))return false;
    if(sides.some(side=>side.some(x=>!Number.isFinite(x.px*x.sz))))return false;
    const bid=sides[0][0].px,ask=sides[1][0].px;if(bid>=ask || Number(d.time)<(s.books[d.coin]?.at||0))return false;
    s.books[d.coin]={bid,ask,bids:sides[0],asks:sides[1],at:Number(d.time)};return true;
  }
  if(msg.channel==='candle'){
    let changed=false;for(const c of Array.isArray(d)?d:[d]){if(!COINS.includes(c?.s)||c.i!=='1m'||!validTime(Number(c.t),now)||![c.o,c.h,c.l,c.c].every(positive)||Number(c.h)<Math.max(Number(c.o),Number(c.c),Number(c.l))||Number(c.l)>Math.min(Number(c.o),Number(c.c))||!nonnegative(c.v))continue;
      let a=s.candles[c.s]||[];const row={t:Number(c.t),o:Number(c.o),h:Number(c.h),l:Number(c.l),c:Number(c.c),v:Number(c.v)};const prior=a.find(x=>x.t===row.t);if(prior&&['o','h','l','c','v'].every(k=>prior[k]===row[k]))continue;a=a.filter(x=>x.t!==row.t);a.push(row);a.sort((a,b)=>a.t-b.t);s.candles[c.s]=a.slice(-180);changed=true;}return changed;
  }
  if(msg.channel==='trades' && Array.isArray(d)){
    let changed=false;
    const batches=new Map();
    for(const t of d){
      if(!COINS.includes(t?.coin)||!['B','A'].includes(t.side)||!positive(t.px)||!positive(t.sz)||!Number.isFinite(Number(t.px)*Number(t.sz))||!validTime(Number(t.time),now)||!Number.isSafeInteger(t.tid)||t.tid<0)continue;
      let batch=batches.get(t.coin);
      if(!batch){const old=s.trades[t.coin]||[];const index=tradeIndex(s,t.coin,old);batch={index,byId:index.byId,added:[]};batches.set(t.coin,batch);}
      const id=String(t.tid),time=Number(t.time),key=time+':'+id,prior=batch.byId.get(key);
      if(prior){if(prior.px!==Number(t.px)||prior.sz!==Number(t.sz)||prior.side!==t.side){s.tradeFaults[t.coin]='Conflicting trade identity';changed=true;}continue;}
      const row={id,t:time,side:t.side,px:Number(t.px),sz:Number(t.sz),received:now};
      batch.byId.set(key,row);batch.added.push(row);changed=true;
    }
    for(const [coin,b] of batches){if(!b.added.length)continue;
      const merged=mergeTradeBatch(b.index,b.added);s.trades[coin]=merged.rows;
      const coverage=s.tradeCoverage[coin]||{discarded:0,truncatedThrough:null};coverage.discarded+=merged.discarded;if(merged.truncatedThrough!==null)coverage.truncatedThrough=Math.max(coverage.truncatedThrough??0,merged.truncatedThrough);s.tradeCoverage[coin]=coverage;
    }
    return changed;
  }return false;
}
export const isFresh=(at,now=Date.now())=>Number.isFinite(at)&&at>0&&now-at<=FRESH_MS&&at<=now+5000;
export function metrics(s,c,now=Date.now()){
 const b=s.books[c],m=s.mids[c],cs=(s.candles[c]||[]).filter(x=>x.t+60000<=now),flow=retainedFlow(s.trades[c],now);
 const valid=!s.tradeFaults?.[c]&&isFresh(b?.at,now)&&isFresh(m?.at,now);const sum=a=>a.reduce((v,x)=>v+x.px*x.sz,0);
 const bid=valid?sum(b.bids):0,ask=valid?sum(b.asks):0, buy=flow.buy,sell=flow.sell;
 const mom=cs.length>=6&&cs.slice(-6).every((x,i,a)=>i===0||x.t-a[i-1].t===60000)&&now-cs.at(-1).t<180000?cs.at(-1).c/cs.at(-6).c-1:null;
 const imbalance=valid&&Number.isFinite(bid+ask)&&bid+ask>0?(bid-ask)/(bid+ask):null;
 const spread=valid?(b.ask-b.bid)/((b.ask+b.bid)/2)*10000:null;
 return {coin:c,price:isFresh(m?.at,now)?m.price:null,valid,mom,imbalance,spread,buy,sell,count:flow.count};
}
export function kalman(a){if(!a.length)return [];let x=Math.log(a[0]),p=1e-5;return a.map((v,i)=>{if(i){p+=1e-7;const k=p/(p+1e-5);x+=k*(Math.log(v)-x);p*=1-k;}return Math.exp(x);});}
export function subscriptions(){return [{type:'allMids'},...COINS.flatMap(coin=>[{type:'l2Book',coin},{type:'activeAssetCtx',coin},{type:'trades',coin},{type:'candle',coin,interval:'1m'}])];}

// Never substitute another price type for an unavailable one. Last trades use exchange event time.
export function priceQuotes(s,coin,now=Date.now(),connected=true){
 const m=s.mids[coin],b=s.books[coin],ctx=s.contexts[coin];
 const t=(s.trades[coin]||[]).filter(x=>x.t<=now).at(-1);
 const quote=(v,at)=>connected&&isFresh(at,now)&&Number.isFinite(v)&&v>0?{value:v,at}:null;
 // A cap that cuts through the latest block invalidates even the retained price range.
 const clipped=t&&Number.isFinite(s.tradeCoverage?.[coin]?.truncatedThrough)&&t.t<=s.tradeCoverage[coin].truncatedThrough;
 const last=s.tradeFaults?.[coin]||clipped?null:quote(t?.px,t?.t);if(last){const same=(s.trades[coin]||[]).filter(x=>x.t===t.t).map(x=>x.px);last.ambiguous=same.some(x=>x!==t.px);last.range=[Math.min(...same),Math.max(...same)];last.received=same.length===1?t.received??null:null;if(last.ambiguous)last.value=null;}
 return {last,mid:quote(m?.price,m?.at),bid:quote(b?.bid,b?.at),ask:quote(b?.ask,b?.at),mark:quote(ctx?.mark,ctx?.at),oracle:quote(ctx?.oracle,ctx?.at)};
}
