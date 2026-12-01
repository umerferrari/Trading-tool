import test from 'node:test';import assert from 'node:assert/strict';import {recoverOutcomes} from './opportunity-archive.mjs';
const t=1800000000000, e={id:'BTC:a',event:'DETECTED',coin:'BTC',firstSeen:t,entry:100};
const rows=Array.from({length:5},(_,i)=>({t:t+60000+i*60000,c:101+i}));
test('recover pending previous-session outcome from complete historical bars',()=>{const r=recoverOutcomes({id:'old',events:[e],outcomes:[]},{BTC:rows},t+360000);assert.equal(r[0].status,'OBSERVED');assert.equal(r[0].close,105);});
test('preserve previously observed outcome through missing or revised history',()=>{const old={id:e.id,coin:e.coin,firstSeen:t,entry:100,status:'OBSERVED',end:t+360000,close:102,change:.02};assert.deepEqual(recoverOutcomes({events:[e],outcomes:[old]},{BTC:[]},t+720000),[old]);assert.deepEqual(recoverOutcomes({events:[e],outcomes:[old]},{BTC:rows},t+720000),[old]);});
test('gaps remain unresolved and invalid historical outcome cannot override',()=>{const x=recoverOutcomes({events:[e],outcomes:[{id:e.id,status:'OBSERVED',close:999}]},{BTC:rows.slice(1)},t+360000);assert.equal(x[0].status,'UNRESOLVED');});

test('recovery retains first observed close and recomputes its fee scenario from original direction',()=>{const event={...e,direction:'short'},old={id:e.id,coin:e.coin,firstSeen:t,entry:100,status:'OBSERVED',end:t+360000,close:98,change:-.02,scenario:{netReturn:999}};const r=recoverOutcomes({events:[event],outcomes:[old]},{BTC:rows},t+720000)[0];assert.equal(r.close,98);assert.ok(Math.abs(r.scenario.netReturn-(2-.099)/100.05)<1e-12);});

test('independent retained observations survive transition churn and preserve frozen outcome',()=>{const run={events:Array.from({length:250},()=>({event:'REAPPEARED'})),observations:[e],outcomes:[]};const first=recoverOutcomes(run,{BTC:rows},t+360000);assert.equal(first.length,1);assert.equal(first[0].close,105);assert.deepEqual(recoverOutcomes({...run,outcomes:first},{BTC:[]},t+720000),first);});
