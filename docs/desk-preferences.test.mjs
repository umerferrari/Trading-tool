import test from 'node:test';
import assert from 'node:assert/strict';
import {normalizePreferences,readPreferences,savePreferences} from './desk-preferences.mjs';
test('only known optional panels can be hidden',()=>{assert.deepEqual(normalizePreferences({'watchlist-panel':false,'book-panel':'false','market-panel':false}),{'watchlist-panel':false,'book-panel':true,'tape-panel':true});});
test('invalid or inaccessible storage defaults to visible',()=>{assert.equal(readPreferences({getItem(){throw Error();}})['book-panel'],true);assert.equal(readPreferences({getItem(){return '{';}})['book-panel'],true);});
test('save failure is explicit',()=>{assert.equal(savePreferences({setItem(){throw Error();}},{}),false);let value;assert.equal(savePreferences({setItem(k,v){value=v;}},{'tape-panel':false}),true);assert.equal(JSON.parse(value)['tape-panel'],false);});
