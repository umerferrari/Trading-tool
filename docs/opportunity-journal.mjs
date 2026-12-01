// SPDX-License-Identifier: MIT
// Bounded observation journal. No orders, fills or strategy-performance claims.
const coins=['BTC','ETH','SOL','AVAX','HYPE'];
const policies=['baseline','adaptive','baseline-both','adaptive-both'];
const states=['BLOCKED','PAPER ELIGIBLE'];
function identity(v){
 const policy=v.policy??'baseline',direction=v.direction??'long';
 if(!coins.includes(v.coin)||!Number.isSafeInteger(v.candle)||v.candle<0||!policies.includes(policy)||!['long','short'].includes(direction))return null;
 return [v.coin,v.candle,policy,direction].join(':');
}
function validLevels(v){return [v.entry,v.stop,v.target].every(x=>Number.isFinite(x)&&x>0)&&(v.direction==='short'?v.target<v.entry&&v.entry<v.stop:v.stop<v.entry&&v.entry<v.target);}
function current(v,now){return v.candle+60000<=now&&now<v.candle+180000;}
export function newJournal(){return {active:{},events:[],observations:[],known:new Map(),ordinal:0};}
// Keep detections independent of transition churn and carry current identities across bounded run eviction.
export function journalCheckpoint(journal){return [...journal.known.values()].map(row=>({...row,active:journal.active[row.coin]===row})).slice(0,100);}
// Restore only the still-current identities; old observations stay in their original run.
export function restoreJournal(journal,runs,now){
 if(!Number.isSafeInteger(now)||now<0)throw Error('Invalid observation time');
 const latest=[...runs].sort((a,b)=>(b.updated??0)-(a.updated??0))[0];
 if(Array.isArray(latest?.known)){
  for(const e of latest.known.slice(0,100)){if(!e)continue;const key=identity(e);if(!key||!current(e,now)||!validLevels(e)||typeof e.id!=='string'||e.id.length>200||!Number.isSafeInteger(e.firstSeen)||e.firstSeen<e.candle+60000||e.firstSeen>now||!states.includes(e.status))continue;
   const row={id:e.id,key,coin:e.coin,candle:e.candle,policy:e.policy??'baseline',direction:e.direction??'long',firstSeen:e.firstSeen,entry:e.entry,stop:e.stop,target:e.target,status:e.status,reason:String(e.reason??'Recovered observation').slice(0,300)};
   journal.known.set(key,row);if(e.active===true)journal.active[e.coin]=row;
  }return journal;
 }
 const events=[...runs].sort((a,b)=>(a.updated??0)-(b.updated??0)).flatMap(r=>Array.isArray(r?.events)?r.events.slice(0,250).reverse():[]).filter(e=>e&&Number.isSafeInteger(e.at)&&e.at<=now).sort((a,b)=>a.at-b.at);
 for(const e of events){
  const key=identity(e);if(!key||!current(e,now))continue;
  if(e.event==='DETECTED'&&!journal.known.has(key)&&typeof e.id==='string'&&e.id.length<=200&&Number.isSafeInteger(e.firstSeen)&&e.firstSeen>=e.candle+60000&&e.firstSeen<=e.at&&validLevels(e)){
   const row={id:e.id,coin:e.coin,candle:e.candle,policy:e.policy??'baseline',direction:e.direction??'long',firstSeen:e.firstSeen,entry:e.entry,stop:e.stop,target:e.target,status:states.includes(e.status)?e.status:'BLOCKED',reason:String(e.reason??'Recovered observation').slice(0,300),key};
   journal.known.set(key,row);journal.active[e.coin]=row;
  }
  const row=journal.known.get(key);if(!row||row.id!==e.id)continue;
  if(e.event==='EXPIRED'){if(journal.active[e.coin]===row)delete journal.active[e.coin];}
  else if(states.includes(e.event)||e.event==='REAPPEARED'){
   row.status=states.includes(e.status)?e.status:states.includes(e.event)?e.event:row.status;row.reason=String(e.reason??row.reason).slice(0,300);journal.active[e.coin]=row;
  }
 }
 return journal;
}
export function observeSetups(journal,setups,now){
 if(!Number.isSafeInteger(now)||now<0)throw Error('Invalid observation time');
 const add=(row,event,reason)=>{const e={id:row.id,coin:row.coin,at:now,ordinal:++journal.ordinal,event,reason,status:row.status,firstSeen:row.firstSeen,candle:row.candle,policy:row.policy,direction:row.direction,entry:row.entry,stop:row.stop,target:row.target};journal.events.unshift(e);journal.events=journal.events.slice(0,250);if(event==='DETECTED'){journal.observations.unshift(e);journal.observations=journal.observations.slice(0,250);}};
 for(const setup of setups){
  if(!coins.includes(setup.coin))continue;
  const c=setup.coin,previous=journal.active[c],key=identity(setup),valid=key&&states.includes(setup.status)&&current(setup,now)&&validLevels(setup);
  if(previous&&(!valid||previous.key!==key)){add(previous,'EXPIRED',valid?'New setup identity':setup.reason||'Conditions expired');delete journal.active[c];}
  if(!valid)continue;
  let row=journal.active[c];
  if(!row){
   row=journal.known.get(key);
   if(row){row.status=setup.status;row.reason=setup.reason;journal.active[c]=row;add(row,'REAPPEARED',setup.reason);}
   else{row={id:key,key,coin:c,candle:setup.candle,policy:setup.policy??'baseline',direction:setup.direction??'long',firstSeen:now,entry:setup.entry,stop:setup.stop,target:setup.target,status:setup.status,reason:setup.reason};journal.known.set(key,row);journal.active[c]=row;add(row,'DETECTED',setup.reason);}
  }else if(row.status!==setup.status||row.reason!==setup.reason){row.status=setup.status;row.reason=setup.reason;add(row,setup.status,setup.reason);}
 }
 for(const [key,row] of journal.known)if(!current(row,now))journal.known.delete(key);
 return journal;
}
