// SPDX-License-Identifier: MIT
// Browser-only, cash-funded simulation. No exchange orders, wallet or secrets.
import {COINS,metrics,isFresh} from './market.mjs';
import {researchContext} from './strategy-context.mjs';
export const POLICIES=['baseline','adaptive','baseline-both','adaptive-both'];
export const isAdaptivePolicy=p=>p==='adaptive'||p==='adaptive-both';
export const supportsShort=p=>p==='baseline-both'||p==='adaptive-both';
export const INITIAL=10000, FEE=.0005;
export function newPaper(){return {cash:INITIAL,policy:'baseline',positions:{},closed:[],last:{},enabled:false,halted:false,peak:INITIAL,status:'PAUSED',events:[],nextId:1};}
function event(p,message,now){p.events.unshift({time:now,message});p.events=p.events.slice(0,100);}
export function quoteFill(levels,quantity){
 if(!Number.isFinite(quantity)||quantity<=0||!Array.isArray(levels))return null;
 let remaining=quantity,total=0;for(const x of levels){if(!Number.isFinite(x.px)||x.px<=0||!Number.isFinite(x.sz)||x.sz<=0)return null;const take=Math.min(remaining,x.sz);total+=take*x.px;remaining-=take;if(remaining<=quantity*1e-10)break;}
 return remaining<=quantity*1e-10&&Number.isFinite(total)?{total,avg:total/quantity,fee:total*FEE}:null;
}
// Fully collateralized simulated short: reserve entry gross plus entry fee, never credit sale proceeds as spendable cash.
// A gap can exceed collateral; negative simulated balances are possible and latch the desk halt. No leverage, funding or liquidation model.
export function positionThresholds(v){const {entry,cost,quantity}=v,risk=v.risk??.01,reward=v.reward??.02,direction=v.direction??'long';
 if(![entry,cost,quantity,risk,reward].every(x=>Number.isFinite(x)&&x>0)||risk>=1||!['long','short'].includes(direction))return null;
 if(direction==='long')return {stop:cost*(1-risk)/(quantity*(1-FEE)),target:cost*(1+reward)/(quantity*(1-FEE))};
 const netSale=entry*quantity*(1-FEE),stop=(netSale+cost*risk)/(quantity*(1+FEE)),target=(netSale-cost*reward)/(quantity*(1+FEE));
 return Number.isFinite(stop)&&Number.isFinite(target)&&target>0?{stop,target}:null;
}
function positionValue(v,q){if(!q)return null;const short=v.direction==='short',pnl=short?v.entry*v.quantity*(1-FEE)-q.total-q.fee:q.total-q.fee-v.cost,mark=v.cost+pnl,exposure=short?q.total:q.total-q.fee;return [pnl,mark,exposure].every(Number.isFinite)?{pnl,mark,exposure}:null;}
function liquidation(s,coin,v,now,connected){const b=s.books[coin];return connected&&isFresh(b?.at,now)&&isFresh(s.mids[coin]?.at,now)?quoteFill(v.direction==='short'?b.asks:b.bids,v.quantity):null;}
// Single source of truth for scanner and paper entries. Rules are illustrative, not ML predictions.
export function scanSetup(s,m,now,connected,policy='baseline'){
 const checks=[];
 const gate=(name,pass,observed,required)=>{checks.push({name,pass:!!pass,observed,required});return pass;};
 const reject=reason=>({coin:m.coin,status:'WAIT',reason,entry:null,stop:null,target:null,quote:null,quantity:null,candle:null,checks});
 if(!gate('Market integrity',!s.tradeFaults?.[m.coin],s.tradeFaults?.[m.coin]||'No latched fault','No latched fault'))return reject('Market trade integrity fault; reconnect and reconcile');
 if(!gate('Fresh mid and book',connected&&m.valid&&Number.isFinite(m.spread),connected&&m.valid?'Connected / valid':'Unavailable','Connected / valid / finite spread'))return reject('Fresh mid and book required');
 const closed=(s.candles[m.coin]||[]).filter(c=>c.t+60000<=now),t=closed.at(-1)?.t;
 if(!gate('Closed history',Number.isFinite(t)&&t>=now-180000&&Number.isFinite(m.mom),Number.isFinite(t)?Math.round((now-t)/1000)+'s since bucket open':'Unavailable','Six contiguous closed candles; latest open age ≤180s'))return reject('Need six contiguous closed candles');
 const direction=supportsShort(policy)&&m.mom<-.002?'short':'long',short=direction==='short';
 if(!gate('5m momentum',short?m.mom<-.002:m.mom>.002,m.mom,supportsShort(policy)?'Magnitude > 0.002 fraction':'> 0.002 fraction'))return reject(supportsShort(policy)?'5m momentum magnitude not above 0.20%':'5m momentum not above +0.20%');
 if(!gate('Spread',m.spread<=20,m.spread,'≤ 20 bp'))return reject('Spread above 20 bp');
 if(!gate(short?'Ask notional imbalance':'Bid notional imbalance',short?m.imbalance<0:m.imbalance>0,m.imbalance,short?'< 0 fraction':'> 0 fraction'))return reject(short?'Ask notional imbalance not dominant':'Bid notional imbalance not positive');
 let risk=.01,reward=.02;
 if(!gate('Research policy',POLICIES.includes(policy),policy,POLICIES.join(' or ')))return reject('Unknown research policy');
 if(isAdaptivePolicy(policy)){
  const ctx=researchContext(s.candles[m.coin]||[],now);
  if(!gate('Adaptive context',ctx.status===(short?'ALIGNED DOWN':'ALIGNED UP')&&Number.isFinite(ctx.band)&&ctx.band>0,ctx.status+' / band '+(ctx.band??'unavailable'),(short?'Aligned down':'Aligned up')+'; positive finite volatility band'))return reject('Adaptive paper: complete aligned 5m/15m context and nonzero volatility required');
  risk=Math.max(.003,Math.min(.01,2*ctx.band));reward=2*risk;
 }
 const b=s.books[m.coin],best=short?b.bid:b.ask,quantity=250/best,q=quoteFill(short?b.bids:b.asks,quantity),impact=q?(short?1-q.avg/best:q.avg/best-1):null;
 if(!gate('Displayed depth / cost',q&&impact<=.002&&q.total+q.fee<=251,q?'Impact '+(impact*10000).toFixed(3)+' bp; cost USD '+(q.total+q.fee).toFixed(4):'Incomplete depth','≤20 bp impact, ≤USD 251 collateral/cost, complete displayed depth'))return reject('Insufficient depth or cost limit');
 const cost=q.total+q.fee,levels=positionThresholds({entry:q.avg,cost,quantity,risk,reward,direction});if(!levels)return reject('Invalid threshold');
 return {coin:m.coin,status:short?'SHORT WATCH':'LONG WATCH',reason:isAdaptivePolicy(policy)?'Adaptive paper: trend, volatility, momentum and depth pass':'Momentum, spread, imbalance and depth pass',policy,direction,risk,reward,entry:q.avg,...levels,quote:q,quantity,candle:t,checks};
}
export function eligibility(p,s,m,now,connected,ready=true){
 const setup=scanSetup(s,m,now,connected,p?.policy??'baseline');if(!setup.quote)return setup;
 const gate=(name,pass,observed,required)=>{setup.checks.push({name,pass:!!pass,observed,required});return pass;};
 const block=reason=>({...setup,status:'BLOCKED',reason});
 if(!gate('Portfolio available',ready&&p,ready&&p?'Ready':'Unavailable','Ready'))return block('Paper portfolio unavailable');
 if(!gate('Risk halt',!p.halted,p.halted?'Halted':'Clear','Clear'))return block('Emergency or risk halt');
 if(!gate('Paper entry permission',p.enabled,p.enabled?'Enabled':'Paused','Enabled'))return block('Paper desk paused');
 const healthy=COINS.filter(c=>metrics(s,c,now).valid).length;
 if(!gate('Global feed',healthy===COINS.length,healthy+' / '+COINS.length,'All markets valid'))return block('Global market feed incomplete');
 if(!gate('Existing market position',!p.positions[m.coin],p.positions[m.coin]?'Open':'None','None'))return block('Position already open');
 const count=Object.keys(p.positions).length;
 if(!gate('Position cap',count<3,count,'< 3 positions'))return block('Portfolio position cap');
 if(!gate('Candle eligibility',setup.candle>(p.last[m.coin]??-1),setup.candle>(p.last[m.coin]??-1)?'New':'Already evaluated','New closed candle'))return block('Candle already evaluated');
 if(!gate('Virtual cash',setup.quote.total+setup.quote.fee<=p.cash,p.cash,'≥ estimated cost '+(setup.quote.total+setup.quote.fee).toFixed(4)))return block('Insufficient virtual cash');
 const equity=paperSnapshot(p,s,now,connected).equity;
 if(!gate('Portfolio valuation',equity!==null,equity,'Fresh liquidation value'))return block('Portfolio valuation unavailable');
 const floor=Math.max(INITIAL*.98,p.peak*.98);
 if(!gate('Loss / ledger limit',equity>floor&&p.closed.length<9990,'Equity '+equity.toFixed(4)+'; '+p.closed.length+' exits','Equity > '+floor.toFixed(4)+'; < 9990 exits'))return block('Portfolio loss or ledger limit');
 return {...setup,status:'PAPER ELIGIBLE',reason:'Market and portfolio checks pass; subject to next paper tick'};
}
export function paperSnapshot(p,s,now,connected){
 let equity=p.cash,exposure=0,stale=false;const positions=[];
 for(const [coin,v] of Object.entries(p.positions)){const value=positionValue(v,liquidation(s,coin,v,now,connected));if(!value)stale=true;else{equity+=value.mark;exposure+=value.exposure;}positions.push({...v,coin,direction:v.direction??'long',mark:value?.mark??null,pnl:value?.pnl??null});}
 if(!Number.isFinite(equity)||!Number.isFinite(exposure))stale=true;
 return {cash:p.cash,policy:p.policy??'baseline',equity:stale?null:equity,exposure:stale?null:exposure,positions,closed:p.closed,events:p.events,status:p.status,enabled:p.enabled,halted:p.halted,stale,realized:p.closed.reduce((a,x)=>a+x.pnl,0)};
}
export function setPaperPolicy(p,policy,now=Date.now()){
 if(!POLICIES.includes(policy)||p.enabled||p.halted||Object.keys(p.positions).length||p.policy===policy)return false;
 p.policy=policy;event(p,'Research policy: '+policy,now);return true;
}
export function controlPaper(p,action,now=Date.now()){
 if(action==='halt'){p.halted=true;p.enabled=false;p.status='HALTED · new entries locked';}
 else if(action==='pause'){p.enabled=false;p.status=p.halted?'HALTED':'PAUSED';}
 else if(action==='start'&&!p.halted&&!p.enabled){p.enabled=true;p.status='PAPER / awaiting fresh feed';}
 else return false;event(p,p.status,now);return true;
}
export function paperTick(p,s,now,connected){
 const markets=COINS.map(coin=>metrics(s,coin,now));const healthy=connected&&markets.every(m=>m.valid&&Number.isFinite(m.spread));
 if(!healthy&&p.enabled){p.enabled=false;p.status='PAUSED · incomplete feed; restart manually';event(p,p.status,now);}
 // Existing simulated exits are evaluated whenever fresh depth is present, even while paused.
 for(const [coin,v] of Object.entries(p.positions)){const q=liquidation(s,coin,v,now,connected),value=positionValue(v,q);if(!value)continue;const r=value.pnl/v.cost;
  if(p.halted||r<=-(v.risk??.01)||r>=(v.reward??.02)||now-v.opened>=300000){const cash=p.cash+value.mark;if(!Number.isFinite(cash)){controlPaper(p,'halt',now);continue;}p.cash=cash;delete p.positions[coin];p.closed.push({id:v.id,coin,direction:v.direction??'long',entry:v.entry,exit:q.avg,quantity:v.quantity,cost:v.cost,pnl:value.pnl,time:now});event(p,`PAPER exit ${coin} ${v.direction??'long'}`,now);if(p.cash<0&&!p.halted)controlPaper(p,'halt',now);}}
 let snap=paperSnapshot(p,s,now,connected);if(snap.equity!==null){p.peak=Math.max(p.peak,snap.equity);if(snap.equity<=INITIAL*.98||snap.equity<=p.peak*.98){if(!p.halted)controlPaper(p,'halt',now);}}
 if(p.closed.length>=9990&&!p.halted)controlPaper(p,'halt',now);
 if(!healthy||!p.enabled||p.halted||snap.equity===null)return paperSnapshot(p,s,now,connected);
 p.status='PAPER ACTIVE · no real orders';
 // Illustrative momentum screen, not a trained model or verified edge. Each market considered once per closed candle.
 for(const m of markets){const cs=(s.candles[m.coin]||[]).filter(c=>c.t+60000<=now);const t=cs.at(-1)?.t;if(!Number.isFinite(t)||t<now-180000||t<=(p.last[m.coin]??-1)||m.mom===null)continue;p.last[m.coin]=t;
  if(p.positions[m.coin]||Object.keys(p.positions).length>=3)continue;
  const setup=scanSetup(s,m,now,connected,p.policy??'baseline'),q=setup.quote,quantity=setup.quantity;if(!q||q.total+q.fee>p.cash)continue;
  const valuation=paperSnapshot(p,s,now,connected).equity;if(valuation===null||valuation<=INITIAL*.98||valuation<=p.peak*.98){controlPaper(p,'halt',now);break;}
  const cost=q.total+q.fee;p.cash-=cost;p.positions[m.coin]={id:p.nextId++,quantity,cost,entry:q.avg,opened:now,policy:setup.policy,direction:setup.direction,risk:setup.risk,reward:setup.reward};event(p,`PAPER entry ${m.coin} ${setup.direction}`,now);
 }
 return paperSnapshot(p,s,now,connected);
}
+(q.total+q.fee).toFixed(4):'Incomplete depth','≤20 bp impact, ≤$251 collateral/cost, complete displayed depth'))return reject('Insufficient depth or cost limit');
 const cost=q.total+q.fee,levels=positionThresholds({entry:q.avg,cost,quantity,risk,reward,direction});if(!levels)return reject('Invalid threshold');
 return {coin:m.coin,status:short?'SHORT WATCH':'LONG WATCH',reason:isAdaptivePolicy(policy)?'Adaptive paper: trend, volatility, momentum and depth pass':'Momentum, spread, imbalance and depth pass',policy,direction,risk,reward,entry:q.avg,...levels,quote:q,quantity,candle:t,checks};
}
export function eligibility(p,s,m,now,connected,ready=true){
 const setup=scanSetup(s,m,now,connected,p?.policy??'baseline');if(!setup.quote)return setup;
 const gate=(name,pass,observed,required)=>{setup.checks.push({name,pass:!!pass,observed,required});return pass;};
 const block=reason=>({...setup,status:'BLOCKED',reason});
 if(!gate('Portfolio available',ready&&p,ready&&p?'Ready':'Unavailable','Ready'))return block('Paper portfolio unavailable');
 if(!gate('Risk halt',!p.halted,p.halted?'Halted':'Clear','Clear'))return block('Emergency or risk halt');
 if(!gate('Paper entry permission',p.enabled,p.enabled?'Enabled':'Paused','Enabled'))return block('Paper desk paused');
 const healthy=COINS.filter(c=>metrics(s,c,now).valid).length;
 if(!gate('Global feed',healthy===COINS.length,healthy+' / '+COINS.length,'All markets valid'))return block('Global market feed incomplete');
 if(!gate('Existing market position',!p.positions[m.coin],p.positions[m.coin]?'Open':'None','None'))return block('Position already open');
 const count=Object.keys(p.positions).length;
 if(!gate('Position cap',count<3,count,'< 3 positions'))return block('Portfolio position cap');
 if(!gate('Candle eligibility',setup.candle>(p.last[m.coin]??-1),setup.candle>(p.last[m.coin]??-1)?'New':'Already evaluated','New closed candle'))return block('Candle already evaluated');
 if(!gate('Virtual cash',setup.quote.total+setup.quote.fee<=p.cash,p.cash,'≥ estimated cost '+(setup.quote.total+setup.quote.fee).toFixed(4)))return block('Insufficient virtual cash');
 const equity=paperSnapshot(p,s,now,connected).equity;
 if(!gate('Portfolio valuation',equity!==null,equity,'Fresh liquidation value'))return block('Portfolio valuation unavailable');
 const floor=Math.max(INITIAL*.98,p.peak*.98);
 if(!gate('Loss / ledger limit',equity>floor&&p.closed.length<9990,'Equity '+equity.toFixed(4)+'; '+p.closed.length+' exits','Equity > '+floor.toFixed(4)+'; < 9990 exits'))return block('Portfolio loss or ledger limit');
 return {...setup,status:'PAPER ELIGIBLE',reason:'Market and portfolio checks pass; subject to next paper tick'};
}
export function paperSnapshot(p,s,now,connected){
 let equity=p.cash,exposure=0,stale=false;const positions=[];
 for(const [coin,v] of Object.entries(p.positions)){const b=s.books[coin];const q=connected&&isFresh(b?.at,now)&&isFresh(s.mids[coin]?.at,now)?quoteFill(b.bids,v.quantity):null;const mark=q?q.total-q.fee:null;if(mark===null)stale=true;else{equity+=mark;exposure+=mark;}positions.push({...v,coin,mark,pnl:mark===null?null:mark-v.cost});}
 return {cash:p.cash,policy:p.policy??'baseline',equity:stale?null:equity,exposure:stale?null:exposure,positions,closed:p.closed,events:p.events,status:p.status,enabled:p.enabled,halted:p.halted,stale,realized:p.closed.reduce((a,x)=>a+x.pnl,0)};
}
export function setPaperPolicy(p,policy,now=Date.now()){
 if(!POLICIES.includes(policy)||p.enabled||p.halted||Object.keys(p.positions).length||p.policy===policy)return false;
 p.policy=policy;event(p,'Research policy: '+policy,now);return true;
}
export function controlPaper(p,action,now=Date.now()){
 if(action==='halt'){p.halted=true;p.enabled=false;p.status='HALTED · new entries locked';}
 else if(action==='pause'){p.enabled=false;p.status=p.halted?'HALTED':'PAUSED';}
 else if(action==='start'&&!p.halted&&!p.enabled){p.enabled=true;p.status='PAPER / awaiting fresh feed';}
 else return false;event(p,p.status,now);return true;
}
export function paperTick(p,s,now,connected){
 const markets=COINS.map(coin=>metrics(s,coin,now));const healthy=connected&&markets.every(m=>m.valid&&Number.isFinite(m.spread));
 if(!healthy&&p.enabled){p.enabled=false;p.status='PAUSED · incomplete feed; restart manually';event(p,p.status,now);}
 // Existing simulated exits are evaluated whenever fresh depth is present, even while paused.
 for(const [coin,v] of Object.entries(p.positions)){const b=s.books[coin];if(!connected||!isFresh(b?.at,now)||!isFresh(s.mids[coin]?.at,now))continue;const q=quoteFill(b.bids,v.quantity);if(!q)continue;const proceeds=q.total-q.fee;const r=proceeds/v.cost-1;
  if(p.halted||r<=-(v.risk??.01)||r>=(v.reward??.02)||now-v.opened>=300000){p.cash+=proceeds;delete p.positions[coin];p.closed.push({id:v.id,coin,entry:v.entry,exit:q.avg,pnl:proceeds-v.cost,time:now});event(p,`PAPER exit ${coin}`,now);}}
 let snap=paperSnapshot(p,s,now,connected);if(snap.equity!==null){p.peak=Math.max(p.peak,snap.equity);if(snap.equity<=INITIAL*.98||snap.equity<=p.peak*.98){if(!p.halted)controlPaper(p,'halt',now);}}
 if(p.closed.length>=9990&&!p.halted)controlPaper(p,'halt',now);
 if(!healthy||!p.enabled||p.halted||snap.equity===null)return paperSnapshot(p,s,now,connected);
 p.status='PAPER ACTIVE · no real orders';
 // Illustrative momentum screen, not a trained model or verified edge. Each market considered once per closed candle.
 for(const m of markets){const cs=(s.candles[m.coin]||[]).filter(c=>c.t+60000<=now);const t=cs.at(-1)?.t;if(!Number.isFinite(t)||t<now-180000||t<=(p.last[m.coin]??-1)||m.mom===null)continue;p.last[m.coin]=t;
  if(p.positions[m.coin]||Object.keys(p.positions).length>=3)continue;
  const setup=scanSetup(s,m,now,connected,p.policy??'baseline'),q=setup.quote,quantity=setup.quantity;if(!q||q.total+q.fee>p.cash)continue;
  const valuation=paperSnapshot(p,s,now,connected).equity;if(valuation===null||valuation<=INITIAL*.98||valuation<=p.peak*.98){controlPaper(p,'halt',now);break;}
  const cost=q.total+q.fee;p.cash-=cost;p.positions[m.coin]={id:p.nextId++,quantity,cost,entry:q.avg,opened:now,policy:setup.policy,risk:setup.risk,reward:setup.reward};event(p,`PAPER entry ${m.coin}`,now);
 }
 return paperSnapshot(p,s,now,connected);
}
