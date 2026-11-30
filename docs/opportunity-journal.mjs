// SPDX-License-Identifier: MIT
// Observation journal only: no orders, fill assumptions, or strategy performance claims.
export function newJournal(){return {active:{},events:[]};}
export function observeSetups(journal,setups,now){
 if(!Number.isSafeInteger(now)||now<0)throw Error('Invalid observation time');
 const add=(row,event,reason)=>{journal.events.unshift({id:row.id,coin:row.coin,at:now,event,reason,firstSeen:row.firstSeen,candle:row.candle,entry:row.entry,stop:row.stop,target:row.target});journal.events=journal.events.slice(0,250);};
 for(const setup of setups){const c=setup.coin,previous=journal.active[c];const valid=['BLOCKED','PAPER ELIGIBLE'].includes(setup.status)&&Number.isSafeInteger(setup.candle)&&[setup.entry,setup.stop,setup.target].every(x=>Number.isFinite(x)&&x>0)&&now<setup.candle+180000;
  if(previous&&(!valid||previous.candle!==setup.candle)){add(previous,'EXPIRED',valid?'New closed candle':setup.reason||'Conditions expired');delete journal.active[c];}
  if(!valid)continue;
  let row=journal.active[c];if(!row){row={id:`${c}:${setup.candle}:${now}`,coin:c,candle:setup.candle,firstSeen:now,entry:setup.entry,stop:setup.stop,target:setup.target,status:setup.status,reason:setup.reason};journal.active[c]=row;add(row,'DETECTED',setup.reason);}
  else if(row.status!==setup.status||row.reason!==setup.reason){row.status=setup.status;row.reason=setup.reason;add(row,setup.status,setup.reason);}
 }
 return journal;
}
