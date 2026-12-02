// SPDX-License-Identifier: MIT
// Optional persistent read-only public WS archive. Node 22+. No authentication/orders.
import {DatabaseSync} from 'node:sqlite';
import {randomUUID} from 'node:crypto';
import {mkdirSync,writeFileSync} from 'node:fs';
import {dirname,resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {COINS} from './docs/market.mjs';
import {replayTape} from './docs/tape-replay.mjs';
const LOSS_REASONS=new Set(['non-text-frame','oversized-frame','invalid-json','invalid-trades-envelope']);
const MAX_RAW_BYTES=32768, SOURCE='Hyperliquid public WebSocket raw trade messages and connection markers';
export class HostTape{
 constructor(path,{maxRecords=10000,maxBytes=16777216}={}){
  if(!Number.isSafeInteger(maxRecords)||maxRecords<2||maxRecords>100000||!Number.isSafeInteger(maxBytes)||maxBytes<65536||maxBytes>134217728)throw Error('Invalid retention budget');
  this.path=path;this.maxRecords=maxRecords;this.maxBytes=maxBytes;
  mkdirSync(dirname(resolve(path)),{recursive:true,mode:0o700});
  this.db=new DatabaseSync(path);this.db.exec("PRAGMA journal_mode=WAL; PRAGMA synchronous=FULL; PRAGMA busy_timeout=5000; PRAGMA wal_autocheckpoint=256; PRAGMA journal_size_limit=1048576; CREATE TABLE IF NOT EXISTS records(id INTEGER PRIMARY KEY AUTOINCREMENT,run TEXT NOT NULL,received INTEGER NOT NULL,kind TEXT NOT NULL,payload TEXT NOT NULL,bytes INTEGER NOT NULL); CREATE INDEX IF NOT EXISTS by_run ON records(run,id); CREATE TABLE IF NOT EXISTS config(id INTEGER PRIMARY KEY CHECK(id=1),cap INTEGER NOT NULL,bytecap INTEGER NOT NULL,retained INTEGER NOT NULL,bytes INTEGER NOT NULL,evicted INTEGER NOT NULL);");
  this.db.prepare('INSERT OR IGNORE INTO config VALUES(1,?,?,0,0,0)').run(maxRecords,maxBytes);
  const c=this.db.prepare('SELECT * FROM config WHERE id=1').get();
  if(c.cap!==maxRecords||c.bytecap!==maxBytes){this.db.close();throw Error('Retention changed; use separate database');}
  const actual=this.db.prepare('SELECT COUNT(*) n,COALESCE(SUM(bytes),0) bytes FROM records').get();
  if(actual.n!==c.retained||actual.bytes!==c.bytes){this.db.close();throw Error('Archive metadata mismatch; manual review required');}
 }
 append(run,kind,received,raw=null,count=null,diagnostic=null){
  if(typeof run!=='string'||!run||run.length>128||!Number.isSafeInteger(received)||received<0||!['attempt','connected','disconnected','trades','local-loss'].includes(kind))throw Error('Invalid archive event');
  if(kind==='trades'){
   if(typeof raw!=='string'||Buffer.byteLength(raw)>MAX_RAW_BYTES)throw Error('Oversized raw trade message');
   const x=JSON.parse(raw);if(x?.channel!=='trades'||!Array.isArray(x.data))throw Error('Invalid trade envelope');
  }else raw=null;
  const record={run,kind,received,raw};if(kind==='local-loss'){if(!Number.isSafeInteger(count)||count<1)throw Error('Invalid local loss count');record.count=count;if(diagnostic!==null){if(!LOSS_REASONS.has(diagnostic.reason)||!(diagnostic.bytes===null||Number.isSafeInteger(diagnostic.bytes)&&diagnostic.bytes>=0))throw Error('Invalid local loss diagnostic');record.reason=diagnostic.reason;record.frame_bytes=diagnostic.bytes;}}
  const payload=JSON.stringify(record),bytes=Buffer.byteLength(payload);
  this.db.exec('BEGIN IMMEDIATE');
  try{
   const c=this.db.prepare('SELECT * FROM config WHERE id=1').get();
   this.db.prepare('INSERT INTO records(run,received,kind,payload,bytes) VALUES(?,?,?,?,?)').run(run,received,kind,payload,bytes);
   let n=c.retained+1,total=c.bytes+bytes,evicted=c.evicted;
   while(n>this.maxRecords||total>this.maxBytes){const x=this.db.prepare('SELECT id,bytes FROM records ORDER BY id LIMIT 1').get();this.db.prepare('DELETE FROM records WHERE id=?').run(x.id);n--;total-=x.bytes;evicted++;}
   this.db.prepare('UPDATE config SET retained=?,bytes=?,evicted=? WHERE id=1').run(n,total,evicted);this.db.exec('COMMIT');
  }catch(e){this.db.exec('ROLLBACK');throw e;}
 }
 summary(){const c=this.db.prepare('SELECT * FROM config WHERE id=1').get();return {retained:c.retained,retained_payload_bytes:c.bytes,evicted:c.evicted,record_cap:c.cap,payload_byte_cap:c.bytecap,limitations:'Bounded durable payload retention, not file-size or uninterrupted exchange coverage. WAL/page overhead is separate.'};}
 exportRun(run){
  if(typeof run!=='string'||!run)throw Error('Run required');
  this.db.exec('BEGIN');
  try{
   const c=this.summary(),n=this.db.prepare('SELECT COUNT(*) n FROM records WHERE run=?').get(run).n;
   const records=this.db.prepare('SELECT payload FROM records WHERE run=? ORDER BY id DESC LIMIT 1000').all(run).reverse().map(x=>JSON.parse(x.payload));
   if(!records.length)throw Error('Run not retained');
   const completeTail=records.at(-1).kind==='disconnected';
   const out={schema:1,source:SOURCE,retained:records.length,evicted:c.evicted+Math.max(0,n-records.length),records,unpersistedLoss:completeTail?0:1,pending:0,run,host_archive:c,limitations:'Bounded selected run export; missing tail means possible crash or active capture. Receipt clock uncalibrated, no exchange-wide completeness.'};
   this.db.exec('COMMIT');return out;
  }catch(e){this.db.exec('ROLLBACK');throw e;}
 }
 close(){this.db.exec('PRAGMA wal_checkpoint(TRUNCATE)');this.db.close();}
}
export async function capture(tape,{seconds=0,coins=COINS,clock=Date.now,makeSocket=url=>new WebSocket(url),signal}={}){
 if(!Number.isSafeInteger(seconds)||seconds<0||seconds>3600||!Array.isArray(coins)||!coins.length||new Set(coins).size!==coins.length||coins.some(c=>!COINS.includes(c)))throw Error('Invalid capture configuration');
 const run=randomUUID();let connected=false,ws=null,done=false,tradeBatches=0,losses=0,attempts=0,retry=null,timer=null,heartbeat=null,deadline=null,last=0;
 return await new Promise((resolvePromise,reject)=>{
  function record(kind,raw=null,count=null,diagnostic=null){tape.append(run,kind,clock(),raw,count,diagnostic);}
  function loss(reason,bytes){record('local-loss',null,1,{reason,bytes});losses++;}
  function finish(error=null){if(done)return;done=true;clearTimeout(retry);clearTimeout(timer);clearTimeout(deadline);clearInterval(heartbeat);signal?.removeEventListener('abort',onAbort);
   try{if(connected)record('disconnected');connected=false;}catch(e){error=error||e;}
   try{ws?.close();}catch{}
   if(error)reject(error);else resolvePromise({run,attempts,tradeBatches,losses,...tape.summary()});
  }
  const onAbort=()=>finish();
  function guard(fn){return (...args)=>{if(done)return;try{fn(...args);}catch(e){finish(e);}};}
  function connect(){if(done)return;record('attempt');attempts++;connected=false;const socket=makeSocket('wss://api.hyperliquid.xyz/ws');ws=socket;last=clock();
   deadline=setTimeout(guard(()=>{if(ws===socket&&socket.readyState===0)socket.close();}),15000);
   socket.addEventListener('open',guard(()=>{if(ws!==socket)return;clearTimeout(deadline);record('connected');connected=true;last=clock();for(const coin of coins)socket.send(JSON.stringify({method:'subscribe',subscription:{type:'trades',coin}}));}));
   socket.addEventListener('message',guard(e=>{if(ws!==socket||!connected)return;last=clock();const raw=e.data;let msg;
    if(typeof raw!=='string'){loss('non-text-frame',null);return;}
    const bytes=Buffer.byteLength(raw);if(bytes>MAX_RAW_BYTES){loss('oversized-frame',bytes);return;}
    try{msg=JSON.parse(raw);}catch{loss('invalid-json',bytes);return;}
    if(msg?.channel==='trades'){if(!Array.isArray(msg.data)){loss('invalid-trades-envelope',bytes);return;}record('trades',raw);tradeBatches++;}
   }));
   socket.addEventListener('error',guard(()=>{if(ws===socket)try{socket.close();}catch{finish(Error('Public socket failed'));}}));
   socket.addEventListener('close',guard(()=>{if(ws!==socket)return;clearTimeout(deadline);if(connected)record('disconnected');connected=false;retry=setTimeout(guard(connect),Math.min(10000,1000*attempts));}));
  }
  signal?.addEventListener('abort',onAbort,{once:true});if(signal?.aborted){finish();return;}
  if(seconds)timer=setTimeout(onAbort,seconds*1000);
  heartbeat=setInterval(guard(()=>{if(ws?.readyState===1){if(clock()-last>45000)ws.close();else ws.send('{"method":"ping"}');}}),15000);
  guard(connect)();
 });
}
async function main(){
 process.umask(0o077);
 const [mode,path,arg,out]=process.argv.slice(2);
 if(!['capture','export'].includes(mode)||!path)throw Error('Usage: node host_tape.mjs capture DB [seconds, 0=until stopped] [export.json] OR export DB RUN export.json');
 const tape=new HostTape(path);
 try{
  if(mode==='capture'){
   const ctrl=new AbortController();const stop=()=>ctrl.abort();process.once('SIGINT',stop);process.once('SIGTERM',stop);
   try{const r=await capture(tape,{seconds:arg===undefined?0:Number(arg),signal:ctrl.signal});console.log(JSON.stringify(r));
    if(out){const archive=tape.exportRun(r.run);const replay=replayTape(archive,r.run);writeFileSync(out,JSON.stringify({archive,replay},null,2),{flag:'wx',mode:0o600});}
    if(!r.tradeBatches)process.exitCode=1;
   }finally{process.removeListener('SIGINT',stop);process.removeListener('SIGTERM',stop);}
  }else{if(!arg||!out)throw Error('Run and output required');const archive=tape.exportRun(arg);writeFileSync(out,JSON.stringify({archive,replay:replayTape(archive,arg)},null,2),{flag:'wx',mode:0o600});}
 }finally{tape.close();}
}
if(process.argv[1]&&import.meta.url===pathToFileURL(resolve(process.argv[1])).href)main().catch(e=>{console.error(e.message);process.exitCode=1;});
