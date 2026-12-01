import test from 'node:test';
import assert from 'node:assert/strict';
import {backendState,modelWatch} from './backend-state.mjs';
const now=1800000000000;
const p={schema:1,mode:'backend sampled-mid paper only',status:'available',checked_at_ms:now,sample_at_ms:now-1000,equity:10000,position_count:0,closed_retained:0,enabled:false,halted:false};
test('fresh typed backend projection',()=>{assert.deepEqual(backendState({schema:1,checked_at_ms:now,backend_paper:p},now).paper,{available:true,equity:10000,positions:0,closed:0,enabled:false,halted:false});});
test('stale or invalid state hides balances',()=>{for(const v of [{...p,sample_at_ms:now-15000},{...p,equity:'10000'},{...p,position_count:4},{...p,enabled:true,halted:true}])assert.equal(backendState({schema:1,checked_at_ms:now,backend_paper:v},now).paper.equity,null);});
test('model watch is market-bound and explicitly not approved',()=>{assert.match(modelWatch({market:'BTC',probability:.55,interval:'1m'},'BTC'),/SHADOW ONLY.*not approved/);assert.match(modelWatch({market:'BTC',probability:.55},'ETH'),/No current/);});
