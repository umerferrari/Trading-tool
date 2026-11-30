import test from 'node:test';import assert from 'node:assert/strict';import {parsePublicReport} from './public-report.mjs';
const n=1800000000000;
test('unavailable report never displays metrics',()=>{assert.deepEqual(parsePublicReport(JSON.stringify({schema:1,status:'unavailable',collected_at_ms:n}),n),{status:'UNAVAILABLE / last build could not collect research'});});
test('future timestamp rejected',()=>{assert.throws(()=>parsePublicReport(JSON.stringify({schema:1,status:'unavailable',collected_at_ms:n+61000}),n));});
test('invalid candidate and wrong market rejected',()=>{const x={schema:1,status:'historical candidate only',market:'BTC',interval:'5m',as_of_ms:n,collected_at_ms:n,report:{}};assert.throws(()=>parsePublicReport(JSON.stringify(x),n));x.market='ETH';assert.throws(()=>parsePublicReport(JSON.stringify(x),n));});
