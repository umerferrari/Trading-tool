// SPDX-License-Identifier: MIT
// Fixed-schedule paired public transport sample, retaining all sampled REST observations.
import {mkdirSync,writeFileSync} from 'node:fs';
import {join,resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {setTimeout as delay} from 'node:timers/promises';
import {COINS} from './docs/market.mjs';
import {replayTape} from './docs/tape-replay.mjs';
import {HostTape,capture} from './host_tape.mjs';
import {rest,compareArchive,checkDatabase} from './host_tape_verify.mjs';
export const OFFSETS=[2000,10000,20000];
const int=x=>Number.isSafeInteger(x)&&x>=0;
export function collectSamples(evidence,archive){
 if(evidence?.schema!==1||!int(evidence.started_ms)||!Array.isArray(evidence.rounds)||evidence.rounds.length!==OFFSETS.length||archive?.run!==evidence.run)throw Error('Invalid paired evidence');
 const samples=Object.fromEntries(COINS.map(c=>[c,[]]));
 const failures=[];
 for(const [i,round] of evidence.rounds.entries()){
  if(round.offset_ms!==OFFSETS[i]||!int(round.started_ms)||round.started_ms<evidence.started_ms+round.offset_ms||round.started_ms>evidence.started_ms+round.offset_ms+15000||!Array.isArray(round.results)||round.results.length!==COINS.length||new Set(round.results.map(x=>x.coin)).size!==COINS.length)throw Error('Invalid paired sampling schedule');
  for(const row of round.results){
   if(!COINS.includes(row.coin)||!int(row.received_ms)||row.received_ms<round.started_ms||row.received_ms-round.started_ms>20000)throw Error('Invalid REST observation');
   if(row.error!==undefined){if(typeof row.error!=='string'||row.rows!==undefined)throw Error('Invalid REST error record');failures.push({round:i,coin:row.coin,error:row.error});continue;}
   if(!Array.isArray(row.rows)||row.rows.length>5000||samples[row.coin].length+row.rows.length>5000)throw Error('Invalid REST sample budget');
   samples[row.coin].push(...row.rows);
  }
 }
 return {samples,failures};
}
export async function pairedCapture(folder){
 process.umask(0o077);mkdirSync(folder,{recursive:false,mode:0o700});
 const db=join(folder,'trades.sqlite3'),tape=new HostTape(db),controller=new AbortController(),started=Date.now(),rounds=[];
 const capturePromise=capture(tape,{seconds:20,signal:controller.signal}).then(value=>({value}),error=>({error}));
 let archive,summary;
 try{
  for(const offset of OFFSETS){
   await delay(Math.max(0,started+offset-Date.now()));
   const roundStart=Date.now();
   const results=await Promise.all(COINS.map(async coin=>{
    try{return {coin,rows:await rest(coin),received_ms:Date.now()};}
    catch(error){return {coin,error:String(error.message).slice(0,160),received_ms:Date.now()};}
   }));
   rounds.push({offset_ms:offset,started_ms:roundStart,results});
  }
  const result=await capturePromise;if(result.error)throw result.error;summary=result.value;archive=tape.exportRun(summary.run);
 }finally{controller.abort();await capturePromise;tape.close();}
 const evidence={schema:1,run:summary.run,started_ms:started,rounds},replay=replayTape(archive,summary.run);
 const save=(name,value)=>writeFileSync(join(folder,name),JSON.stringify(value,null,2),{flag:'wx',mode:0o600});
 save('rest-samples.json',evidence);save('replay.json',{archive,replay});
 const {samples,failures}=collectSamples(evidence,archive);
 const storage=checkDatabase(db,archive);
 const report={...compareArchive(archive,samples),storage,rest_sample_rounds:rounds.length,rest_sample_failures:failures,rest_sampling_offsets_ms:OFFSETS,ws_accepted_batches:replay.accepted};
 save('overlap-and-storage.json',report);console.log(JSON.stringify(report));
 if(!replay.accepted||!archive.records.some(r=>r.kind==='disconnected')||failures.length||!report.all_markets_overlap||report.local_loss_count||report.backward_receipt_count||report.possible_unpersisted_loss||report.archive_evictions)process.exitCode=1;
}
if(process.argv[1]&&import.meta.url===pathToFileURL(resolve(process.argv[1])).href){
 const [folder]=process.argv.slice(2);if(!folder){console.error('Usage: node host_tape_paired.mjs NEW_OUTPUT_DIRECTORY');process.exitCode=1;}
 else pairedCapture(folder).catch(e=>{console.error(e.message);process.exitCode=1;});
}
