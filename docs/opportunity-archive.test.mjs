import test from 'node:test';import assert from 'node:assert/strict';import {outcomeFor,archiveSummary} from './opportunity-archive.mjs';
const e={id:'btc-1',coin:'BTC',event:'DETECTED',firstSeen:61000,entry:100};
const candles=Array.from({length:5},(_,i)=>({t:120000+i*60000,c:101+i}));
test('no scoring until all forward candles close',()=>{assert.equal(outcomeFor(e,candles,419999).status,'PENDING');});
test('scores only complete future bars, not detection bar',()=>{const r=outcomeFor(e,[{t:60000,c:900},...candles],420000);assert.equal(r.status,'OBSERVED');assert.equal(r.close,105);assert.ok(Math.abs(r.change-.05)<1e-12);});
test('missing, invalid or duplicated bars unresolved',()=>{for(const x of [candles.slice(1),[...candles,candles[0]],candles.map((x,i)=>i===0?{...x,c:NaN}:x)])assert.equal(outcomeFor(e,x,420000).status,'UNRESOLVED');});
test('deduplicates detected IDs, ignores transitions',()=>{assert.equal(archiveSummary([e,e,{...e,event:'EXPIRED'}],{BTC:candles},420000).length,1);});

test('directional hypothetical close returns subtract both fees and preserve raw observed movement',()=>{const l=outcomeFor({...e,direction:'long'},candles,420000),s=outcomeFor({...e,direction:'short'},candles,420000);assert.equal(l.change,s.change);assert.ok(Math.abs(l.scenario.netReturn-(5-.1025)/100.05)<1e-12);assert.ok(Math.abs(s.scenario.netReturn-(-5-.1025)/100.05)<1e-12);assert.equal(outcomeFor(e,candles,420000).scenario,undefined);});
