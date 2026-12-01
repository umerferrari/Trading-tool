// SPDX-License-Identifier: MIT
// Browser-only, cash-funded simulation. No exchange orders, wallet or secrets.
import {COINS,metrics,isFresh} from './market.mjs';
import {researchContext} from './strategy-context.mjs';
export const POLICIES=['baseline','adaptive'];
export const INITIAL=10000, FEE=.0005;
export function newPaper(){return {cash:INITIAL,policy:'baseline',positions:{},closed:[],last:{},enabled:false,halted:false,peak:INITIAL,status:'PAUSED',events:[],nextId:1};}
function event(p,message,now){p.events.unshift({time:now,message});p.events=p.events.slice(0,100);}
export function quoteFill(levels,quantity){
 if(!Number.isFinite(quantity)||quantity<=0||!Array.isArray(levels))return null;
 let remaining=quantity,total=0;for(const x of levels){if(!Number.isFinite(x.px)||x.px<=0||!Number.isFinite(x.sz)||x.sz<=0)return null;const take=Math.min(remaining,x.sz);total+=take*x.px;remaining-=take;if(remaining<=quantity*1e-10)break;}
 return remaining<=quantity*1e-10&&Number.isFinite(total)?{total,avg:total/quantity,fee:total*FEE}:null;
}
// Single source of truth for scanner and paper entries. Rules are illustrative, not ML predictions.
export function scanSetup(s,m,now,connected,policy='baseline'){
 const reject=reason=>({coin:m.coin,status:'WAIT',reason,entry:null,stop:null,target:null,quote:null,quantity:null,candle:null});
 if(s.tradeFaults?.[m.coin])return reject('Market trade integrity fault; reconnect and reconcile');
 if(!connected||!m.valid||!Number.isFinite(m.spread))return reject('Fresh mid and book required');
 const closed=(s.candles[m.coin]||[]).filter(c=>c.t+60000<=now),t=closed.at(-1)?.t;
 if(!Number.isFinite(t)||t<now-180000||!Number.isFinite(m.mom))return reject('Need six contiguous closed candles');
 if(m.mom<=.002)return reject('5m momentum not above +0.20%');
 if(m.spread>20)return reject('Spread above 20 bp');
 if(!(m.imbalance>0))return reject('Bid notional imbalance not positive');
 let risk=.01,reward=.02;
 if(!POLICIES.includes(policy))return reject('Unknown research policy');
 if(policy==='adaptive'){
  const ctx=researchContext(s.candles[m.coin]||[],now);
  if(ctx.status!=='ALIGNED UP'||!Number.isFinite(ctx.band)||ctx.band<=0)return reject('Adaptive paper: complete aligned 5m/15m context and nonzero volatility required');
  risk=Math.max(.003,Math.min(.01,2*ctx.band));reward=2*risk;
 }
 const b=s.books[m.coin],quantity=250/b.ask,q=quoteFill(b.asks,quantity);
 if(!q||q.avg/b.ask-1>.002||q.total+q.fee>251)return reject('Insufficient depth or cost limit');
 const cost=q.total+q.fee;
 return {coin:m.coin,status:'LONG WATCH',reason:policy==='adaptive'?'Adaptive paper: trend, volatility, momentum and depth pass':'Momentum, spread, imbalance and depth pass',policy,risk,reward,entry:q.avg,stop:cost*(1-risk)/(quantity*(1-FEE)),target:cost*(1+reward)/(quantity*(1-FEE)),quote:q,quantity,candle:t};
}
export function eligibility(p,s,m,now,connected,ready=true){
 const setup=scanSetup(s,m,now,connected,p?.policy??'baseline');if(!setup.quote)return setup;
 const block=reason=>({...setup,status:'BLOCKED',reason});
 if(!ready||!p)return block('Paper portfolio unavailable');
 if(p.halted)return block('Emergency or risk halt');
 if(!p.enabled)return block('Paper desk paused');
 if(!COINS.every(c=>metrics(s,c,now).valid))return block('Global market feed incomplete');
 if(p.positions[m.coin])return block('Position already open');
 if(Object.keys(p.positions).length>=3)return block('Portfolio position cap');
 if(setup.candle<=(p.last[m.coin]??-1))return block('Candle already evaluated');
 if(setup.quote.total+setup.quote.fee>p.cash)return block('Insufficient virtual cash');
 const equity=paperSnapshot(p,s,now,connected).equity;if(equity===null)return block('Portfolio valuation unavailable');if(equity<=INITIAL*.98||equity<=p.peak*.98||p.closed.length>=9990)return block('Portfolio loss or ledger limit');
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
