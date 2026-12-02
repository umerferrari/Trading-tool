// SPDX-License-Identifier: MIT
// Independent transport comparison within the same exchange; never TradingView or full coverage.
import {DatabaseSync} from 'node:sqlite';
import {readFileSync,statSync,writeFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
import {COINS} from './docs/market.mjs';
const canonical=x=>{if(typeof x!=='string'||!/^\d{1,20}(?:\.\d{1,18})?$/.test(x))throw Error('Noncanonical trade decimal');const [a,b='']=x.split('.'),n=a.replace(/^0+(?=\d)/,''),d=b.replace(/0+$/,'');if(!Number.isFinite(Number(x))||Number(x)<=0)throw Error('Nonpositive trade decimal');return n+(d?'.'+d:'');};
function identity(x,coin){
 if(!x||x.coin!==coin||!COINS.includes(coin)||!Number.isSafeInteger(x.time)||x.time<=0||!Number.isSafeInteger(x.tid)||x.tid<0||!['A','B'].includes(x.side))throw Error('Invalid trade identity');
 return [x.time+':'+x.tid,{time:x.time,tid:x.tid,coin,px:canonical(x.px),sz:canonical(x.sz),side:x.side}];
}
function index(rows,coin){
 const out=new Map();
 for(const row of rows){const [key,value]=identity(row,coin),old=out.get(key);if(old&&JSON.stringify(old)!==JSON.stringify(value))throw Error('Conflicting trade identity');out.set(key,value);}
 return out;
}
export function compareArchive(archive,restByCoin){
 if(archive?.schema!==1||!Array.isArray(archive.records)||archive.records.length>1000||archive.retained!==archive.records.length)throw Error('Invalid archive');
 const ws=Object.fromEntries(COINS.map(c=>[c,[]]));let connected=false,losses=0,backwards=0,prior=-1;const lossReasons={};let largestDroppedFrameBytes=null;
 for(const record of archive.records){
  if(record.run!==archive.run||!Number.isSafeInteger(record.received)||record.received<0)throw Error('Invalid receipt/run');
  if(record.received<prior)backwards++;prior=record.received;
  if(record.kind==='attempt'||record.kind==='disconnected'){connected=false;continue;}
  if(record.kind==='connected'){connected=true;continue;}
  if(record.kind==='local-loss'){if(!Number.isSafeInteger(record.count)||record.count<1)throw Error('Invalid loss marker');losses+=record.count;const reason=record.reason??'legacy-unspecified';if(!['legacy-unspecified','non-text-frame','oversized-frame','invalid-json','invalid-trades-envelope'].includes(reason)||!(record.frame_bytes===undefined||record.frame_bytes===null||Number.isSafeInteger(record.frame_bytes)&&record.frame_bytes>=0))throw Error('Invalid loss diagnostic');lossReasons[reason]=(lossReasons[reason]??0)+record.count;if(Number.isSafeInteger(record.frame_bytes))largestDroppedFrameBytes=Math.max(largestDroppedFrameBytes??0,record.frame_bytes);continue;}
  if(record.kind!=='trades'||typeof record.raw!=='string'||Buffer.byteLength(record.raw)>32768)throw Error('Invalid raw record');
  const m=JSON.parse(record.raw);if(m.channel!=='trades'||!Array.isArray(m.data))throw Error('Invalid trade envelope');
  if(!connected){losses++;continue;}
  for(const trade of m.data){if(!COINS.includes(trade.coin))throw Error('Unknown market');ws[trade.coin].push(trade);}
 }
 const rows=COINS.map(coin=>{
  const a=index(ws[coin],coin),raw=restByCoin[coin];if(!Array.isArray(raw)||raw.length>5000)throw Error('Invalid REST sample');const b=index(raw,coin);
  let matches=0,mismatches=0;for(const [k,x] of a){const y=b.get(k);if(y){if(JSON.stringify(x)===JSON.stringify(y))matches++;else mismatches++;}}
  let first=Infinity,last=-Infinity;for(const x of a.values()){first=Math.min(first,x.time);last=Math.max(last,x.time);}
  const restWithin=b.size&&a.size?[...b.values()].filter(x=>x.time>=first&&x.time<=last):[];
  const restOnly=restWithin.filter(x=>!a.has(x.time+':'+x.tid)).length;
  return {coin,ws_unique:a.size,rest_unique:b.size,matched:matches,mismatched:mismatches,rest_only_within_ws_timestamp_range:restOnly,ws_first_ms:a.size?first:null,ws_last_ms:a.size?last:null,
   state:mismatches?'MISMATCH':matches?'OVERLAP MATCH':'NO OVERLAP'};
 });
 return {schema:1,run:archive.run,markets:rows,local_loss_count:losses,local_loss_reasons:lossReasons,largest_dropped_frame_bytes:largestDroppedFrameBytes,backward_receipt_count:backwards,archive_evictions:archive.evicted,possible_unpersisted_loss:archive.unpersistedLoss??0,all_markets_overlap:rows.every(r=>r.matched>0&&r.mismatched===0),complete_exchange_coverage:false,limitations:'Exact identity/value overlap between public REST and WS on same exchange. REST-only rows are observations, not a calibrated completeness metric; independent venue parity and continuous coverage remain unverified.'};
}
export function checkDatabase(path,archive){
 const db=new DatabaseSync(path,{readOnly:true});try{
  if(db.prepare('PRAGMA integrity_check').get().integrity_check!=='ok')throw Error('Database integrity check failed');
  const cfg=db.prepare('SELECT * FROM config WHERE id=1').get(),tot=db.prepare('SELECT COUNT(*) n,COALESCE(SUM(bytes),0) bytes FROM records').get();
  if(!cfg||tot.n!==cfg.retained||tot.bytes!==cfg.bytes||tot.n>cfg.cap||tot.bytes>cfg.bytecap)throw Error('Database retention metadata mismatch');
  const records=db.prepare('SELECT payload FROM records WHERE run=? ORDER BY id DESC LIMIT 1000').all(archive.run).reverse().map(r=>JSON.parse(r.payload));
  if(JSON.stringify(records)!==JSON.stringify(archive.records))throw Error('Raw database/export mismatch');
  const size=statSync(path).size;
  return {integrity:'ok',export_exact:true,retained_records:tot.n,retained_payload_bytes:tot.bytes,database_file_bytes:size,record_cap:cfg.cap,payload_byte_cap:cfg.bytecap,evicted:cfg.evicted,limitations:'File size measured after clean close on test host; long-running filesystem capacity must be monitored separately.'};
 }finally{db.close();}
}
export async function rest(coin){
 const res=await fetch('https://api.hyperliquid.xyz/info',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({type:'recentTrades',coin}),signal:AbortSignal.timeout(15000),redirect:'error'});
 if(!res.ok)throw Error('Public REST HTTP '+res.status);
 const reader=res.body.getReader(),chunks=[];let size=0;try{while(true){const x=await reader.read();if(x.done)break;size+=x.value.length;if(size>2000000){await reader.cancel();throw Error('Oversized REST sample');}chunks.push(Buffer.from(x.value));}}finally{reader.releaseLock();}
 return JSON.parse(Buffer.concat(chunks).toString('utf8'));
}
async function main(){
 const [db,source,out]=process.argv.slice(2);if(!db||!source||!out)throw Error('Usage: node host_tape_verify.mjs DB replay.json report.json');
 if(statSync(source).size>40_000_000)throw Error('Oversized archive export');
 const {archive}=JSON.parse(readFileSync(source,'utf8'));const storage=checkDatabase(db,archive);
 const snapshots={};for(const coin of COINS)snapshots[coin]=await rest(coin);
 const report={...compareArchive(archive,snapshots),storage};
 writeFileSync(out,JSON.stringify(report,null,2),{flag:'wx',mode:0o600});
 console.log(JSON.stringify(report));
 if(!report.all_markets_overlap||report.local_loss_count||report.backward_receipt_count||report.possible_unpersisted_loss)process.exitCode=1;
}
if(process.argv[1]&&import.meta.url===pathToFileURL(resolve(process.argv[1])).href)main().catch(e=>{console.error(e.message);process.exitCode=1;});
