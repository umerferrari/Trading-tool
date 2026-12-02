import test from 'node:test';import assert from 'node:assert/strict';import {mkdtempSync,rmSync,appendFileSync} from 'node:fs';import {join} from 'node:path';import {tmpdir} from 'node:os';import {createMarket,ingest,COINS} from './docs/market.mjs';import {createObserver} from './shadow_scanner.mjs';import {ShadowJournal,readJournal} from './shadow_journal.mjs';import {replayRows} from './shadow_replay.mjs';
const T=1800000000000;
function fixture(){
 const state=createMarket(),observer=createObserver({started:T}),rows=[{kind:'start',started:T,begin:T-120*60000,end:T,backfill:[]}];let messages=0;
 function send(channel,data,at){const msg={channel,data};rows.push({kind:'message',received:at,raw:JSON.stringify(msg)});ingest(state,msg,at);messages++;}
 function feed(at,exit=false){
  send('allMids',{mids:Object.fromEntries(COINS.map(c=>[c,exit&&['BTC','ETH'].includes(c)?103:100]))},at);
  for(const coin of COINS){
   const short=coin==='ETH',mid=exit&&['BTC','ETH'].includes(coin)?103:100;
   send('l2Book',{coin,time:at,levels:[[{px:mid-.05,sz:short?10:100}],[{px:mid+.05,sz:short?100:10}]]},at);
   if(!exit)send('candle',Array.from({length:6},(_,i)=>{const c=100+(coin==='BTC'?.2:short?-.2:0)*(i-5);return {s:coin,i:'1m',t:T-(6-i)*60000,o:c,h:c+.1,l:c-.1,c,v:3};}),at);
  }
  rows.push({kind:'tick',now:at,connected:true});observer.tick(state,at,true);
 }
 feed(T);feed(T+1000,true);rows.push({kind:'end',now:T+1000,connected:true});
 return {rows,report:{...observer.report(state,T+1000,true),received_messages:messages}};
}
test('reproduces actual opposing scanner decisions and both fee-adjusted exits',()=>{const {rows,report}=fixture();const r=replayRows(rows,report);assert.equal(r.replay_exact,true);assert.equal(r.closed_outcomes['baseline-both'],2);assert.equal(report.portfolios['baseline-both'].positions.length,0);assert.throws(()=>replayRows(rows,{...report,healthy_ticks:0}),/differs/);});
test('replay rejects clock rewind and missing final tick',()=>{const {rows,report}=fixture();const copy=structuredClone(rows);copy[1].received=T-1;assert.throws(()=>replayRows(copy,report),/clock/);assert.throws(()=>replayRows(rows.filter((r,i)=>i!==rows.length-2),report),/final/);});
test('bounded journal has exact size/digest and fails on appended bytes',()=>{const d=mkdtempSync(join(tmpdir(),'shadow-'));try{const path=join(d,'a.ndjson'),j=new ShadowJournal(path);const {rows,report}=fixture();for(const row of rows)j.append(row);const meta=j.finish();assert.equal(replayRows(readJournal(path,meta),report).replay_exact,true);appendFileSync(path,'x');assert.throws(()=>readJournal(path,meta),/size/);const b=new ShadowJournal(join(d,'b'),{maxBytes:1024,maxRecords:2});b.append({kind:'start'});assert.throws(()=>b.append({raw:'x'.repeat(1024)}),/limit/);b.abort();}finally{rmSync(d,{recursive:true,force:true});}});
