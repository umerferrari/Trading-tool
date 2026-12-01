import test from 'node:test';import assert from 'node:assert/strict';import {researchContext} from './strategy-context.mjs';
const now=1800000000000;
const rows=Array.from({length:90},(_,i)=>{const c=100+i*.1;return {t:now-(90-i)*60000,o:c,h:c,l:c,c,v:1};});
test('aligned closed multi-timeframe context',()=>{const r=researchContext(rows,now);assert.equal(r.status,'ALIGNED UP');assert.ok(r.trend5>0&&r.trend15>0);assert.ok(r.band>=0);});
test('future candle ignored and gap fails closed',()=>{assert.deepEqual(researchContext([...rows,{t:now,o:1,h:1,l:1,c:1,v:1}],now),researchContext(rows,now));assert.equal(researchContext(rows.filter((r,i)=>i!==89),now).status,'UNAVAILABLE');});
test('down context symmetric, no eligibility',()=>{const a=rows.map((r,i)=>({...r,o:200-i,h:200-i,l:200-i,c:200-i}));const r=researchContext(a,now);assert.equal(r.status,'ALIGNED DOWN');assert.equal(r.entry,undefined);});
