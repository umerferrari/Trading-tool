import test from 'node:test';
import assert from 'node:assert/strict';
import {collectSamples,OFFSETS} from './host_tape_paired.mjs';
import {compareArchive} from './host_tape_verify.mjs';
import {COINS} from './docs/market.mjs';
const T=1800000000000,run='paired';
const trade=(coin,tid=1)=>({coin,time:T,tid,px:'100.01',sz:'2',side:'B'});
const records=[{run,kind:'attempt',received:T},{run,kind:'connected',received:T},{run,kind:'trades',received:T+1,raw:JSON.stringify({channel:'trades',data:COINS.map(c=>trade(c))})},{run,kind:'disconnected',received:T+20000}];
const archive={schema:1,run,records,retained:records.length,evicted:0};
function fixture(){return {schema:1,run,started_ms:T,rounds:OFFSETS.map((offset_ms,i)=>({offset_ms,started_ms:T+offset_ms,results:COINS.map(coin=>({coin,received_ms:T+offset_ms+100,rows:[trade(coin,i===2&&coin==='HYPE'?2:1)]}))}))};}
test('fixed samples preserve earlier HYPE overlap lost by final snapshot',()=>{const e=fixture(),last=Object.fromEntries(e.rounds.at(-1).results.map(x=>[x.coin,x.rows]));assert.equal(compareArchive(archive,last).all_markets_overlap,false);const {samples,failures}=collectSamples(e,archive);assert.deepEqual(failures,[]);assert.equal(compareArchive(archive,samples).all_markets_overlap,true);assert.equal(samples.HYPE.length,3);});
test('never discard conflicting identity across rounds',()=>{const e=fixture();e.rounds[1].results[0].rows[0].px='101';assert.throws(()=>compareArchive(archive,collectSamples(e,archive).samples),/Conflicting/);});
test('report every transport failure instead of silently retrying',()=>{const e=fixture(),row=e.rounds[1].results[0];delete row.rows;row.error='timeout';const q=collectSamples(e,archive);assert.deepEqual(q.failures,[{round:1,coin:COINS[0],error:'timeout'}]);assert.equal(compareArchive(archive,q.samples).all_markets_overlap,true);});
test('reject invalid run binding, missing rounds, duplicated market and delayed sample',()=>{const e=fixture();assert.throws(()=>collectSamples({...e,run:'other'},archive),/Invalid paired/);assert.throws(()=>collectSamples({...e,rounds:e.rounds.slice(1)},archive),/Invalid paired/);const duplicate=fixture();duplicate.rounds[1].results[0].coin=duplicate.rounds[1].results[1].coin;assert.throws(()=>collectSamples(duplicate,archive),/schedule/);const delayed=fixture();delayed.rounds[0].started_ms+=20000;assert.throws(()=>collectSamples(delayed,archive),/schedule/);});
