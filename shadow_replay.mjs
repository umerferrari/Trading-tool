// SPDX-License-Identifier: MIT
// Reproduce same scanner decisions from bounded observed inputs; not independent edge.
import {readFileSync,statSync,writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {createMarket,ingest,COINS} from './docs/market.mjs';
import {mergeHistory} from './docs/feed-integrity.mjs';
import {createObserver} from './shadow_scanner.mjs';
import {readJournal} from './shadow_journal.mjs';
const integer=x=>Number.isSafeInteger(x)&&x>0;
export function replayRows(rows,expected){
 const first=rows[0],end=rows.at(-1);
 if(first?.kind!=='start'||end?.kind!=='end'||!integer(first.started)||!integer(first.begin)||!integer(first.end)||first.begin>=first.end||first.end-first.begin!==120*60000||first.end>first.started||!Array.isArray(first.backfill)||first.backfill.length>COINS.length)throw Error('Invalid evidence start or end');
 const state=createMarket(),seen=new Set();
 for(const b of first.backfill){
  if(!COINS.includes(b.coin)||seen.has(b.coin)||!integer(b.received)||b.received>first.started)throw Error('Invalid backfill binding');
  seen.add(b.coin);mergeHistory(state,b.coin,b.rows,first.begin,first.end,b.received);
 }
 const observer=createObserver({started:first.started});let last=first.started,ticks=0,messages=0,connected=null;
 for(const row of rows.slice(1,-1)){
  if(row.kind==='message'){
   if(!integer(row.received)||row.received<last||typeof row.raw!=='string'||Buffer.byteLength(row.raw)>262144)throw Error('Invalid message clock or payload');
   last=row.received;ingest(state,JSON.parse(row.raw),last);messages++;
  }else if(row.kind==='tick'){
   if(!integer(row.now)||row.now<last||typeof row.connected!=='boolean')throw Error('Invalid decision tick clock');
   last=row.now;connected=row.connected;observer.tick(state,last,connected);ticks++;
  }else throw Error('Unexpected evidence event');
 }
 if(!ticks||rows.at(-2)?.kind!=='tick'||end.now!==last||end.connected!==connected)throw Error('Evidence has no final observed decision tick');
 const actual=observer.report(state,end.now,end.connected);
 const keys=['schema','started_ms','finished_ms','policies','ticks','healthy_ticks','observation_count','dropped_observations','observations','disconnected_after_enable','portfolios','no_exchange_orders','automatic_promotion'];
 for(const k of keys)if(JSON.stringify(actual[k])!==JSON.stringify(expected[k]))throw Error('Replayed '+k+' differs from recorded result');
 if(messages!==expected.received_messages)throw Error('Observed message count differs');
 return {schema:1,replay_exact:true,decision_ticks:ticks,received_messages:messages,observation_count:actual.observation_count,closed_outcomes:Object.fromEntries(Object.entries(actual.portfolios).map(([k,p])=>[k,p.closed.length])),no_exchange_orders:true,limitations:'Same code replay of retained observed inputs; not independent data provenance, full coverage, real fills, or profitability validation.'};
}
export function verifyCapture(reportPath,journalPath){
 if(statSync(reportPath).size>8*1024*1024)throw Error('Oversized scanner report');
 const expected=JSON.parse(readFileSync(reportPath,'utf8')),rows=readJournal(journalPath,expected.journal);
 return {...replayRows(rows,expected),journal:expected.journal};
}
if(process.argv[1]&&import.meta.url===pathToFileURL(resolve(process.argv[1])).href){
 try{const [report,journal,out]=process.argv.slice(2);if(!report||!journal||!out)throw Error('Usage: node shadow_replay.mjs report.json journal.ndjson verification.json');const r=verifyCapture(report,journal);writeFileSync(out,JSON.stringify(r,null,2),{flag:'wx',mode:0o600});console.log(JSON.stringify(r));}catch(e){console.error(e.message);process.exitCode=1;}
}
