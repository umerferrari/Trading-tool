import test from 'node:test';
import assert from 'node:assert/strict';
import {retainedFlow,arrivalBuckets} from './trade-flow.mjs';
const a=[{t:1000,px:10,sz:2,side:'B'},{t:2000,px:20,sz:3,side:'A'},{t:62000,px:5,sz:1,side:'B'}];
test('moving window includes endpoints and excludes future',()=>{assert.deepEqual(retainedFlow(a,61000),{buy:20,sell:60,count:2});assert.deepEqual(retainedFlow(a,62000),{buy:5,sell:60,count:2});assert.deepEqual(retainedFlow(a,123000),{buy:0,sell:0,count:0});assert.deepEqual(retainedFlow(a,1000),{buy:20,sell:0,count:1});});
test('replacement array does not reuse invalid cache',()=>{assert.deepEqual(retainedFlow(a.slice(1),2000),{buy:0,sell:60,count:1});});
test('arrival histogram single pass half-open buckets',()=>{assert.deepEqual(arrivalBuckets([{t:0},{t:1},{t:3000},{t:6000}],6000,2,3000),[2,1]);});
