import test from 'node:test';import assert from 'node:assert/strict';import {aggregateCandles,viewWindow,closestBar,latencySummary} from './chart-core.mjs';
const base=1800000,rows=Array.from({length:20},(_,i)=>({t:base+i*60000,o:100+i,h:102+i,l:99+i,c:101+i,v:2}));
test('aggregate UTC closed bars exactly',()=>{const a=aggregateCandles(rows,5,base+20*60000);assert.equal(a.length,4);assert.deepEqual(a[0],{t:base,o:100,h:106,l:99,c:105,v:10});});
test('missing constituent or open bar never creates a complete bucket',()=>{const a=aggregateCandles(rows.filter((_,i)=>i!==2),5,base+18*60000);assert.deepEqual(a.map(x=>x.t),[base+300000,base+600000]);});
test('15m aggregation does not fabricate history',()=>{assert.equal(aggregateCandles(rows,15,base+20*60000).length,1);});
test('zoom window and gaps',()=>{assert.equal(viewWindow(rows,5,2)[0].t,rows[13].t);assert.equal(closestBar([rows[0],rows[3]],base+90000,60000),null);assert.equal(closestBar(rows,base+30000,60000),rows[0]);});
test('latency ignores future, negative, missing and stale receipt values',()=>{const now=100000;assert.deepEqual(latencySummary([{t:now-100,received:now-50},{t:now-200,received:now},{t:now-10,received:now-20},{t:now-70000,received:now},{t:now-1,received:now+1}],now),{n:2,p50:50,p95:200});});
