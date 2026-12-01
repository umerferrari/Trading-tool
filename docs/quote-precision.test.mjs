import test from 'node:test';
import assert from 'node:assert/strict';
import {parsePrecision,quoteFormat} from './quote-precision.mjs';
test('metadata binds exact market and decimal rule',()=>{assert.deepEqual(parsePrecision({universe:[{name:'BTC',szDecimals:5},{name:'ETH',szDecimals:4}]},['BTC','ETH']),{BTC:1,ETH:2});});
test('reject ambiguous, missing or invalid metadata',()=>{for(const universe of [[],[{name:'BTC',szDecimals:7}],[{name:'BTC',szDecimals:5},{name:'BTC',szDecimals:5}]])assert.throws(()=>parsePrecision({universe},['BTC']));});
test('never silently round nonconforming observations or mark prices',()=>{assert.equal(quoteFormat(101.2345,1,true),'101.2345');assert.equal(quoteFormat(101.2345,1,false),'101.2345');assert.equal(quoteFormat(100001,1,true),'100,001');assert.equal(quoteFormat(0.00000123456789),'0.00000123456789');assert.equal(quoteFormat(null),'—');});
