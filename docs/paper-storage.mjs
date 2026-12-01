// SPDX-License-Identifier: MIT
// Durable local checkpoint, one writer enforced by Web Locks in the view.
import {COINS} from './market.mjs';
import {INITIAL,newPaper,POLICIES,FEE,supportsShort,isAdaptivePolicy} from './paper.mjs';
export const KEY='ferrari-quant-paper-v1';
const finite=n=>typeof n==='number'&&Number.isFinite(n);
const pos=n=>finite(n)&&n>0;
const id=n=>Number.isSafeInteger(n)&&n>0;
const stamp=n=>Number.isSafeInteger(n)&&n>=0&&n<=8640000000000000;
const obj=x=>x!==null&&typeof x==='object'&&!Array.isArray(x);
const near=(a,b)=>Math.abs(a-b)<=1e-6*Math.max(1,Math.abs(a),Math.abs(b));
export function decodeCheckpoint(raw){
 if(typeof raw!=='string'||raw.length>4000000)throw Error('Checkpoint size invalid');
 const d=JSON.parse(raw),p=d?.paper;
 if(d?.version!==1||!obj(p)||!finite(p.cash)||(p.cash<0&&!p.halted)||!pos(p.peak)||p.peak<INITIAL||typeof p.halted!=='boolean'||!id(p.nextId)||!obj(p.positions)||!obj(p.last)||!Array.isArray(p.closed)||!Array.isArray(p.events)||p.events.length>100||p.closed.length>10000)throw Error('Invalid checkpoint');
 const policy=p.policy??'baseline';if(!POLICIES.includes(policy))throw Error('Invalid policy');
 const seen=new Set();let invested=0,pnl=0;
 for(const [coin,v] of Object.entries(p.positions)){
  if(!COINS.includes(coin)||!obj(v)||!id(v.id)||seen.has(v.id)||v.id>=p.nextId||!pos(v.quantity)||!pos(v.cost)||v.cost>251||!pos(v.entry)||!stamp(v.opened)||!near(v.cost,v.quantity*v.entry*1.0005))throw Error('Invalid position');
  const direction=v.direction??'long';if(!['long','short'].includes(direction)||(direction==='short'&&!supportsShort(policy)))throw Error('Invalid position direction');
  if(v.policy!==undefined||v.risk!==undefined||v.reward!==undefined){
   if(v.policy!==policy||!pos(v.risk)||v.risk<.003||v.risk>.01||!pos(v.reward)||!near(v.reward,v.risk*2)||(!isAdaptivePolicy(policy)&&v.risk!==.01))throw Error('Invalid frozen position policy');
  }else if(policy!=='baseline'||direction==='short')throw Error('Missing frozen position risk');
  seen.add(v.id);invested+=v.cost;
 }
 if(Object.keys(p.positions).length>3)throw Error('Position limit');
 for(const v of p.closed){if(!obj(v)||!COINS.includes(v.coin)||!id(v.id)||seen.has(v.id)||v.id>=p.nextId||!pos(v.entry)||!pos(v.exit)||!finite(v.pnl)||!stamp(v.time))throw Error('Invalid closed trade');const direction=v.direction??'long';if(!['long','short'].includes(direction))throw Error('Invalid closed direction');
  if(v.quantity!==undefined||v.cost!==undefined||direction==='short'){if(!pos(v.quantity)||!pos(v.cost)||v.cost>251||!near(v.cost,v.quantity*v.entry*(1+FEE)))throw Error('Invalid closed collateral');const expected=direction==='short'?v.entry*v.quantity*(1-FEE)-v.exit*v.quantity*(1+FEE):v.exit*v.quantity*(1-FEE)-v.cost;if(!finite(expected)||!near(v.pnl,expected))throw Error('Closed P&L mismatch');}else if(v.pnl< -251)throw Error('Invalid legacy closed trade');
  seen.add(v.id);pnl+=v.pnl;}
 if(!finite(pnl)||!near(p.cash+invested,INITIAL+pnl))throw Error('Cash ledger mismatch');
 if(Object.entries(p.last).some(([c,t])=>!COINS.includes(c)||!stamp(t))||p.events.some(e=>!obj(e)||!stamp(e.time)||typeof e.message!=='string'||e.message.length>300))throw Error('Invalid audit history');
 // Never restore enabled state. Existing exits can resume with valid depth.
 return {...newPaper(),policy,cash:p.cash,positions:p.positions,closed:p.closed,last:p.last,peak:p.peak,halted:p.halted,events:p.events,nextId:p.nextId,status:p.halted?'HALTED · recovered checkpoint':'PAUSED · recovered checkpoint'};
}
export function encodeCheckpoint(p){const raw=JSON.stringify({version:1,paper:p});decodeCheckpoint(raw);return raw;}
export function readCheckpoint(storage){const raw=storage.getItem(KEY);return raw===null?newPaper():decodeCheckpoint(raw);}
export function saveCheckpoint(storage,p){const raw=encodeCheckpoint(p);storage.setItem(KEY,raw);return raw;}
