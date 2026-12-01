// SPDX-License-Identifier: MIT
// Bounded forward-only public-feed observation of existing paper scanner. No orders.
import {writeFileSync,mkdirSync} from 'node:fs';
import {resolve,dirname} from 'node:path';
import {pathToFileURL} from 'node:url';
import {COINS,createMarket,ingest,metrics,subscriptions} from './docs/market.mjs';
import {mergeHistory} from './docs/feed-integrity.mjs';
import {newPaper,setPaperPolicy,controlPaper,scanSetup,paperTick,paperSnapshot} from './docs/paper.mjs';
import {encodeCheckpoint} from './docs/paper-storage.mjs';
import {ShadowJournal} from './shadow_journal.mjs';
const POLICIES=['baseline-both','adaptive-both'];
const MAX_TICKS=720,MAX_DETECTIONS=500;
export function createObserver({started,policies=POLICIES}){
 if(!Number.isSafeInteger(started)||started<=0||!Array.isArray(policies)||!policies.length||new Set(policies).size!==policies.length||policies.some(p=>!POLICIES.includes(p)))throw Error('Invalid frozen observation configuration');
 const desks=Object.fromEntries(policies.map(policy=>{const p=newPaper();setPaperPolicy(p,policy,started);return [policy,p];}));
 const known=new Set(),observations=[],ticks=[];let last=started-1,enabledOnce=false,disconnected=false,evicted=0;
 function tick(state,now,connected){
  if(!Number.isSafeInteger(now)||now<=last)throw Error('Nonmonotonic observation clock');last=now;
  const ms=COINS.map(c=>metrics(state,c,now)),healthy=connected&&ms.every(m=>m.valid&&Number.isFinite(m.spread));
  if(enabledOnce&&!healthy)disconnected=true;
  if(healthy&&!enabledOnce&&!disconnected){enabledOnce=true;for(const p of Object.values(desks))controlPaper(p,'start',now);}
  for(const [policy,p] of Object.entries(desks)){
   for(const m of ms){
    const s=scanSetup(state,m,now,connected,policy);
    if(!s.quote)continue;
    const id=[policy,s.coin,s.direction,s.candle].join(':');
    if(known.has(id))continue;known.add(id);
    const observation={id,policy,coin:s.coin,direction:s.direction,candle_ms:s.candle,first_seen_ms:now,entry:s.entry,stop:s.stop,target:s.target,quantity:s.quantity,risk:s.risk,reward:s.reward,quote:s.quote,checks:s.checks,all_markets_healthy:healthy};
    if(observations.length<MAX_DETECTIONS)observations.push(observation);else evicted++;
   }
   paperTick(p,state,now,connected);
   encodeCheckpoint(p); // Actual application accounting validation, fail closed.
  }
  if(ticks.length>=MAX_TICKS)throw Error('Bounded observation tick budget exceeded');
  ticks.push({now,connected,healthy,markets:ms.map(m=>({coin:m.coin,fresh:m.valid,spread_bps:m.spread,momentum:m.mom,imbalance:m.imbalance})),desks:Object.fromEntries(Object.entries(desks).map(([k,p])=>[k,{enabled:p.enabled,halted:p.halted,positions:Object.keys(p.positions).length,closed:p.closed.length}]))});
 }
 return {tick,report(state,now,connected){return {schema:1,started_ms:started,finished_ms:now,policies,mode:'actual public feed, independent virtual desks, no orders',no_exchange_orders:true,automatic_promotion:false,
  ticks:ticks.slice(),healthy_ticks:ticks.filter(x=>x.healthy).length,observation_count:observations.length,dropped_observations:evicted,observations:observations.slice(),disconnected_after_enable:disconnected,portfolios:Object.fromEntries(Object.entries(desks).map(([k,p])=>[k,paperSnapshot(p,state,now,connected)])),
  limitations:'Bounded forward-only scanner observations and virtual displayed-depth fills, independent policy ledgers; no actual execution, funding, full exchange coverage or validated strategy edge. Zero qualifying observations is a valid outcome. No forced entries.'};}};
}
async function publicInfo(payload){
 const res=await fetch('https://api.hyperliquid.xyz/info',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload),signal:AbortSignal.timeout(15000),redirect:'error'});
 if(!res.ok)throw Error('Public REST unavailable '+res.status);const reader=res.body.getReader(),chunks=[];let size=0;try{while(true){const x=await reader.read();if(x.done)break;size+=x.value.length;if(size>2000000){await reader.cancel();throw Error('Oversized public response');}chunks.push(Buffer.from(x.value));}}finally{reader.releaseLock();}
 return JSON.parse(Buffer.concat(chunks).toString('utf8'));
}
export async function liveShadow(seconds=180,journal=null){
 if(!Number.isSafeInteger(seconds)||seconds<30||seconds>600)throw Error('Duration must be 30..600 seconds');
 const state=createMarket(),history=[],backfill=[],start=Date.now(),end=Math.floor(start/60000)*60000,begin=end-120*60000;
 // Only already-closed exchange candles, validated against a fixed UTC window.
 for(const coin of COINS){
  try{const raw=await publicInfo({type:'candleSnapshot',req:{coin,interval:'1m',startTime:begin,endTime:end-1}});const received=Date.now();history.push({coin,...mergeHistory(state,coin,raw,begin,end,received)});backfill.push({coin,rows:raw,received});}
  catch(e){history.push({coin,error:String(e.message).slice(0,160)});}
 }
 const started=Date.now(),observer=createObserver({started});
 journal?.append({kind:'start',started,begin,end,backfill});
 const socket=new WebSocket('wss://api.hyperliquid.xyz/ws');
 let connected=false,done=false,messages=0,malformed=0,transportError=null,last=0,timer=null,tickTimer=null,pingTimer=null;
 return await new Promise((resolvePromise,reject)=>{
  function observe(now){journal?.append({kind:'tick',now,connected});observer.tick(state,now,connected);}
  function finish(error=null){if(done)return;done=true;clearTimeout(timer);clearInterval(tickTimer);clearInterval(pingTimer);
   try{const now=Math.max(Date.now(),last+1);if(error){socket.close();reject(error);return;}if(now>last)observe(now);const report=observer.report(state,now,connected);journal?.append({kind:'end',now,connected});report.history=history;report.received_messages=messages;report.malformed_messages=malformed;report.transport_error=transportError;socket.close();if(error)reject(error);else resolvePromise(report);}catch(e){reject(e);}}
  socket.addEventListener('open',()=>{if(done)return;connected=true;for(const sub of subscriptions())socket.send(JSON.stringify({method:'subscribe',subscription:sub}));});
  socket.addEventListener('message',e=>{if(done||!connected)return;let x;try{if(typeof e.data!=='string'||Buffer.byteLength(e.data)>262144){malformed++;return;}x=JSON.parse(e.data);}catch{malformed++;return;}try{const received=Date.now();messages++;journal?.append({kind:'message',received,raw:e.data});ingest(state,x,received);}catch(error){finish(error);}});
  socket.addEventListener('error',()=>{transportError='public WebSocket error';connected=false;});
  socket.addEventListener('close',()=>{connected=false;});
  tickTimer=setInterval(()=>{try{const now=Date.now();if(now<=last)throw Error('Clock did not advance');last=now;observe(now);}catch(e){finish(e);}},1000);
  pingTimer=setInterval(()=>{if(socket.readyState===1)socket.send('{"method":"ping"}');},15000);
  timer=setTimeout(()=>finish(),seconds*1000);
 });
}
async function main(){
 process.umask(0o077);const [duration,out,journalPath]=process.argv.slice(2);
 if(!out)throw Error('Usage: node shadow_scanner.mjs SECONDS OUTPUT.json');
 const seconds=Number(duration);mkdirSync(dirname(resolve(out)),{recursive:true,mode:0o700});
 const journal=journalPath?new ShadowJournal(journalPath):null;let r;try{r=await liveShadow(seconds,journal);if(journal)r.journal=journal.finish();}catch(e){journal?.abort();throw e;}
 writeFileSync(out,JSON.stringify(r,null,2),{flag:'wx',mode:0o600});
 console.log(JSON.stringify({healthy_ticks:r.healthy_ticks,total_ticks:r.ticks.length,observations:r.observation_count,dropped:r.dropped_observations,policy_results:Object.fromEntries(Object.entries(r.portfolios).map(([k,p])=>[k,{open:p.positions.length,closed:p.closed.length,enabled:p.enabled,halted:p.halted}])),no_exchange_orders:true,automatic_promotion:false}));
 if(!r.healthy_ticks||!r.received_messages||r.dropped_observations)process.exitCode=1;
}
if(process.argv[1]&&import.meta.url===pathToFileURL(resolve(process.argv[1])).href)main().catch(e=>{console.error(e.message);process.exitCode=1;});
