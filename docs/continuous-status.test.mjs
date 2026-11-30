import test from 'node:test';
import assert from 'node:assert/strict';
import {continuousStatus} from './continuous-status.mjs';
const status={schema:1,status:'shadow research only',checked_at_ms:301000,market:'BTC',interval:'5m',model_id:'a'.repeat(64),inference:{closed_at_ms:300000,generated_at_ms:300100,target_close_ms:600000,probability_up:.64},validation:{resolved:12,directional:{long:{trades:5},short:{trades:2}}}};
test('fresh prospective status',()=>{const x=continuousStatus(status,302000);assert.equal(x.probability,.64);assert.equal(x.long,5);assert.equal(x.short,2);});
test('stale and malformed predictions hidden',()=>{assert.equal(continuousStatus(status,600000).probability,null);assert.equal(continuousStatus({...status,inference:{...status.inference,target_close_ms:610000}},302000).probability,null);assert.equal(continuousStatus({...status,checked_at_ms:303000},302000).market,null);});
