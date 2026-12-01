import {recoverOutcomes,recoverRuns,openArchive,saveRun,readRuns} from './opportunity-archive.mjs';
import {newJournal,observeSetups} from './opportunity-journal.mjs';
import {initChart} from './chart-view.mjs';
import {professionalChart} from './pro-chart.mjs';
import {parsePrecision,quoteFormat} from './quote-precision.mjs';
import {arrivalBuckets} from './trade-flow.mjs';
import {OPTIONAL,readPreferences,savePreferences} from './desk-preferences.mjs';
import {researchContext} from './strategy-context.mjs';
import {sessionLatency} from './chart-core.mjs';
import {info,mergeHistory,reconcileTrades} from './feed-integrity.mjs';
import {createRenderCache} from './render-cache.mjs';
import {updatePaper,paperEligibility,paperLevels} from './paper-view.mjs';
import {researchSnapshot} from './analytics.mjs';
import {createAnalyticsRunner} from './analytics-runner.mjs';
import {COINS,createMarket,ingest,metrics,kalman,subscriptions,isFresh,priceQuotes} from './market.mjs';
const $=id=>document.getElementById(id), state=createMarket(), colors={amber:'#f5cc65',copper:'#f18751',green:'#35d39a',red:'#f46172',muted:'#bfa590',line:'#593124'};
const drawCache=createRenderCache();
let renderDelays=[],queuedAt=null;
let latestResearch=null, pendingFrame=0, lastAnalytics=0, lastLive=null, chartKey='', activeWorkspace='overview', historyAbort, checkAbort;
const setText=(id,value)=>{const e=$(id);if(e.textContent!==value)e.textContent=value;};
let precision={},prefs=readPreferences(localStorage);for(const id of OPTIONAL){$('pref-'+id).checked=prefs[id];$('pref-'+id).onchange=()=>{prefs[id]=$('pref-'+id).checked;setText('pref-status',savePreferences(localStorage,prefs)?'Overview preferences saved.':'Session only · preferences could not be saved.');setWorkspace(activeWorkspace);};}
const workspaceIds=['watchlist-panel','market-panel','opportunity-panel','book-panel','heat-panel','network-panel','feature-panel','rank-panel','tape-panel','chart-panel','filter-panel','trace-panel','flow-panel','health-panel','liquidity-panel','analytics-panel','volatility-panel','research-panel','paper-panel','inference-panel','public-panel'];
const groups={overview:['watchlist-panel','market-panel','chart-panel','book-panel','opportunity-panel','tape-panel'],markets:['watchlist-panel','market-panel','chart-panel','book-panel','tape-panel','rank-panel'],opportunities:['opportunity-panel','feature-panel','liquidity-panel'],analytics:['heat-panel','network-panel','filter-panel','flow-panel','liquidity-panel','analytics-panel','volatility-panel','feature-panel'],paper:['paper-panel'],research:['research-panel','inference-panel','public-panel'],health:['health-panel','trace-panel']};
function setWorkspace(name){activeWorkspace=groups[name]?name:'overview';for(const id of workspaceIds)$(id).hidden=!groups[activeWorkspace].includes(id)||(activeWorkspace==='overview'&&OPTIONAL.includes(id)&&!prefs[id]);for(const b of document.querySelectorAll('[data-workspace]'))b.setAttribute('aria-current',b.dataset.workspace===activeWorkspace?'page':'false');$('overview-settings').hidden=activeWorkspace!=='overview';chartKey='';drawCache.clear();render();}
for(const b of document.querySelectorAll('[data-workspace]'))b.addEventListener('click',()=>setWorkspace(b.dataset.workspace));
function scheduleQuote(){
 if(!pendingFrame){queuedAt=performance.now();pendingFrame=requestAnimationFrame(()=>{
  pendingFrame=0;renderQuotes($('coin').value,Date.now(),connected);
  if(connected&&queuedAt!==null){renderDelays.push(performance.now()-queuedAt);if(renderDelays.length>300)renderDelays.shift();}
  queuedAt=null;
 });}
}
function renderTiming(){const a=[...renderDelays].sort((a,b)=>a-b);return a.length?`Browser queue → quote DOM update: p95 ${a[Math.ceil(a.length*.95)-1].toFixed(1)} ms · ${a.length} frames · not display paint`:'Browser quote update timing unavailable';}
async function loadPrecision(socket){const ctrl=new AbortController(),timer=setTimeout(()=>ctrl.abort(),10000);try{const meta=await info({type:'meta'},ctrl.signal);if(ws===socket&&connected){precision=parsePrecision(meta,COINS);renderQuotes($('coin').value,Date.now(),true);}}catch{if(ws===socket){precision={};setText('precision-status','Metadata unavailable · unrounded observation display');}}finally{clearTimeout(timer);}}
async function backfill(socket){historyAbort?.abort();const ctrl=new AbortController();historyAbort=ctrl;const timeout=setTimeout(()=>ctrl.abort(),12000);try{const end=Math.floor(Date.now()/60000)*60000,start=end-120*60000;const results=await Promise.allSettled(COINS.map(async coin=>{const rows=await info({type:'candleSnapshot',req:{coin,interval:'1m',startTime:start,endTime:end-1}},ctrl.signal);if(ws!==socket||ctrl.signal.aborted)return;return mergeHistory(state,coin,rows,start,end); }));if(ws===socket&&connected){const good=results.filter(x=>x.status==='fulfilled'&&x.value).length;const missing=results.reduce((n,x)=>n+(x.status==='fulfilled'&&x.value?x.value.missing:0),0);setText('history-status',`Historical backfill: ${good}/5 markets · ${missing} missing intervals in received histories`);chartKey='';render();}}finally{clearTimeout(timeout);}}
async function checkTrade(){if(!connected)return;const coin=$('coin').value, socket=ws;checkAbort?.abort();const ctrl=new AbortController();checkAbort=ctrl;const timeout=setTimeout(()=>ctrl.abort(),10000);setText('reconcile-status','Checking recent trades via REST…');try{const rows=await info({type:'recentTrades',coin},ctrl.signal);if(ws!==socket||$('coin').value!==coin||ctrl.signal.aborted)return;const r=reconcileTrades(state.trades[coin],rows,coin);if(r.status==='MISMATCH'){state.tradeFaults[coin]='REST / WS trade mismatch';analyticsRunner.invalidate();analyticsGeneration++;lastAnalytics=0;render();}setText('reconcile-status',`${coin} REST vs WS: ${r.status} · ${r.matches} matching identities · not TradingView parity`);}catch{if(ws===socket&&connected&&$('coin').value===coin)setText('reconcile-status','REST reconciliation unavailable');}finally{clearTimeout(timeout);}}

let subscribedAt=0,ws, retry, connectTimer, lastMessage=0, attempts=0, connected=false, stopped=false;
for(const c of COINS){const o=document.createElement('option');o.value=c;o.textContent=c+'-PERP';$('coin').append(o);}
const num=(n,d=2)=>Number.isFinite(n)?n.toLocaleString('en-US',{maximumFractionDigits:d}):'—';const pct=n=>Number.isFinite(n)?num(n*100,3)+'%':'—';
function log(s){const e=document.createElement('div');e.textContent=new Date().toISOString().slice(11,19)+' '+s;$('log').prepend(e);while($('log').children.length>50)$('log').lastChild.remove();}
function connect(){clearTimeout(retry);clearTimeout(connectTimer);if(ws){ws.onclose=null;ws.close();}connected=false;renderDelays=[];queuedAt=null;subscribedAt=0;precision={};analyticsRunner.invalidate();analyticsGeneration++;lastAnalytics=0;lastMessage=0;updatePaper(state,Date.now(),false);historyAbort?.abort();checkAbort?.abort();setText('history-status','Historical backfill pending');setText('reconcile-status','REST comparison pending');const retained=state.candles;Object.assign(state,createMarket());state.candles=retained;renderQuotes($('coin').value,Date.now(),false);const socket=new WebSocket('wss://api.hyperliquid.xyz/ws');ws=socket;connectTimer=setTimeout(()=>{if(ws===socket&&socket.readyState===WebSocket.CONNECTING){log('Connection timeout');socket.close();}},15000);log('Connecting to public exchange WebSocket');socket.onopen=()=>{if(ws!==socket)return;clearTimeout(connectTimer);connected=true;lastMessage=Date.now();subscribedAt=lastMessage;for(const sub of subscriptions())socket.send(JSON.stringify({method:'subscribe',subscription:sub}));log('Socket open; waiting for validated market messages');void backfill(socket);void loadPrecision(socket);};socket.onmessage=e=>{if(ws!==socket)return;lastMessage=Date.now();try{const message=JSON.parse(e.data),faults=Object.keys(state.tradeFaults).length;if(ingest(state,message)){attempts=0;if(Object.keys(state.tradeFaults).length!==faults){analyticsRunner.invalidate();analyticsGeneration++;lastAnalytics=0;render();}else scheduleQuote();}}catch{log('Malformed message ignored');}};socket.onerror=()=>{if(ws===socket)log('Socket error');};socket.onclose=()=>{if(ws!==socket)return;clearTimeout(connectTimer);connected=false;analyticsRunner.invalidate();analyticsGeneration++;lastAnalytics=0;historyAbort?.abort();checkAbort?.abort();setText('reconcile-status','Feed offline');renderQuotes($('coin').value,Date.now(),false);updatePaper(state,Date.now(),false);log('Disconnected; current prices unavailable');if(!stopped)retry=setTimeout(connect,Math.min(30000,1000*2**Math.min(attempts++,5)));};}
$('reconnect').onclick=()=>{attempts=0;connect();};
function table(id,rows){const root=$(id);while(root.rows.length>rows.length)root.deleteRow(-1);rows.forEach((row,i)=>{const tr=root.rows[i]||root.insertRow();row.forEach((v,j)=>{const td=tr.cells[j]||tr.insertCell();if(td.textContent!==String(v))td.textContent=String(v);});});}
function canvas(id){const c=$(id),g=c.getContext('2d');g.clearRect(0,0,c.width,c.height);g.font='12px monospace';return [g,c.width,c.height];}
function line(g,x,y,X,Y,c){g.strokeStyle=c;g.beginPath();g.moveTo(x,y);g.lineTo(X,Y);g.stroke();}function txt(g,x,y,s,c=colors.muted){g.fillStyle=c;g.fillText(s,x,y);}function empty(g,h){txt(g,12,h/2,'Waiting for valid exchange data');}
function series(id,arrays){const [g,w,h]=canvas(id);const all=arrays.flatMap(x=>x.v);if(all.length<2){empty(g,h);return;}const lo=Math.min(...all),hi=Math.max(...all),r=hi-lo||1;for(let i=1;i<5;i++)line(g,0,h*i/5,w,h*i/5,colors.line);for(const a of arrays)for(let i=1;i<a.v.length;i++)line(g,8+(i-1)*(w-16)/(a.v.length-1),h-8-(a.v[i-1]-lo)/r*(h-16),8+i*(w-16)/(a.v.length-1),h-8-(a.v[i]-lo)/r*(h-16),a.c);}
const chart=initChart(),proChart=professionalChart(),journal=newJournal();
const runId=globalThis.crypto?.randomUUID?.()||`${Date.now()}-${Math.random()}`;
let archiveDb=null, archiveBusy=false, archiveKey='',archiveError=false, savedOutcomes=new Map(), recoveryBusy=false, recoveryAt=0;
void openArchive().then(db=>{archiveDb=db;setText('journal-storage','Local archive ready · up to 20 page runs');}).catch(()=>{archiveError=true;setText('journal-storage','Local archive unavailable · export this session');});
function updateArchive(now){
 const rows=recoverOutcomes({events:journal.events,outcomes:[...savedOutcomes.values()]},state.candles,now);
 savedOutcomes=new Map(rows.map(x=>[x.id,x]));
 if(archiveDb&&!archiveError&&!recoveryBusy&&now-recoveryAt>=15000&&connected){
  recoveryBusy=true;recoveryAt=now;
  void recoverRuns(archiveDb,state.candles,now,runId).then(x=>setText('journal-history',`Prior sessions: ${x.runs} · ${x.observed} observed · ${x.pending} pending · ${x.unresolved} unresolved`)).catch(()=>setText('journal-history','Prior session recovery unavailable')).finally(()=>{recoveryBusy=false;});
 }
 const outcomes=[...savedOutcomes.values()],observed=outcomes.filter(x=>x.status==='OBSERVED').length;
 setText('journal-outcomes',`${observed} observed · ${outcomes.filter(x=>x.status==='PENDING').length} pending · ${outcomes.filter(x=>x.status==='UNRESOLVED').length} unresolved`);
 if(!archiveDb||archiveBusy||archiveError||!journal.events.length)return;
 const key=JSON.stringify([journal.events,outcomes]);if(key===archiveKey)return;
 archiveBusy=true;const run={id:runId,updated:now,events:structuredClone(journal.events),outcomes:structuredClone(outcomes)};
 void saveRun(archiveDb,run).then(()=>{archiveKey=key;setText('journal-storage','Local archive saved · up to 20 page runs');}).catch(()=>{archiveError=true;setText('journal-storage','Archive write failed · export this session');}).finally(()=>{archiveBusy=false;});
}
$('journal-export').onclick=async()=>{const current={id:runId,updated:Date.now(),events:journal.events,outcomes:[...savedOutcomes.values()]};let runs=[];try{if(archiveDb)runs=await readRuns(archiveDb);}catch{setText('journal-storage','Archive read failed · exporting this session only');}const data={mode:'observed setup research only / no execution performance',runs:[current,...runs.filter(r=>r.id!==runId)]};const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='ferrari-opportunity-journal.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
function renderWatchlist(ms,now,online){
 const order=$('watchlist-sort').value;const rows=ms.map(m=>({...m,quote:priceQuotes(state,m.coin,now,online).last}));if(order==='momentum')rows.sort((a,b)=>(b.mom??-Infinity)-(a.mom??-Infinity));else if(order==='spread')rows.sort((a,b)=>(a.spread??Infinity)-(b.spread??Infinity));
 const body=$('watchlist');for(const [i,m] of rows.entries()){const tr=body.rows[i]||body.insertRow();let td=tr.cells[0]||tr.insertCell();let button=td.firstElementChild;if(!button){button=document.createElement('button');button.className='watchlist-market';td.append(button);button.onclick=()=>{$('coin').value=button.dataset.coin;$('coin').dispatchEvent(new Event('change'));};}button.dataset.coin=m.coin;button.textContent=m.coin+'-PERP';button.setAttribute('aria-pressed',String(m.coin===$('coin').value));const values=[m.quote?.ambiguous?'Ambiguous':formatQuote(m.quote?.value,m.coin,true),pct(online?m.mom:null),num(online?m.spread:null,3),online&&m.valid?'READY':'WAIT'];values.forEach((v,j)=>{const cell=tr.cells[j+1]||tr.insertCell();if(cell.textContent!==v)cell.textContent=v;});}
}
$('watchlist-sort').onchange=render;

function render(){setText('render-timing',renderTiming());const now=Date.now(),c=$('coin').value,ms=COINS.map(k=>metrics(state,k,now)),m=ms.find(x=>x.coin===c);const live=connected&&isFresh(state.lastMid,now), selectedLive=live&&m.price!==null;$('status').textContent=connected&&state.tradeFaults[c]?'INTEGRITY FAULT / PAPER BLOCKED':selectedLive?'LIVE MIDS / '+(m.valid?'BOOK LIVE':'BOOK STALE'):live?'SELECTED MARKET STALE':connected?'WAITING / STALE':'DISCONNECTED';$('clock').textContent=new Date(now).toISOString().slice(11,19)+' UTC';$('ticker').textContent=live?ms.map(x=>x.coin+' MID '+num(x.price,8)).join('  //  '):'NO CURRENT FEED · No synthetic fallback';renderQuotes(c,now,connected);{const coin=c,online=connected;const latency=online?sessionLatency(state.trades[coin]||[],now,subscribedAt):null;setText('feed-latency',latency?.observed.n?`Post-subscription event → receipt: p50 ${latency.observed.p50} ms · p95 ${latency.observed.p95} ms · ${latency.observed.n} samples (clock-dependent)`:'Post-subscription trade latency unavailable');setText('feed-latency-all',latency?.all.n?`All retained events: p95 ${latency.all.p95} ms · ${latency.all.n} samples; may include replay`:'All-event latency unavailable');}if(!$('watchlist-panel').hidden)renderWatchlist(ms,now,connected);renderOpportunities(ms,now,connected);$('snapshot').textContent=selectedLive?'MARKET '+c+'-PERP\nSPREAD '+num(m.spread,3)+' bp\nBOOK IMBALANCE '+pct(m.imbalance)+'\n60S TRADES '+m.count:'Waiting for live market data';
 if(now-lastAnalytics>=2000||lastAnalytics===0||lastLive!==live){lastAnalytics=now;lastLive=live;renderResearch(now,live);}
 const rows=live?ms.filter(x=>x.price!==null):[];table('features',rows.map(x=>[x.coin,pct(x.mom),pct(x.imbalance),num(x.spread,3)]));table('rank',[...rows].sort((a,b)=>b.buy+b.sell-a.buy-a.sell).map(x=>[x.coin,'$'+num(x.buy+x.sell),x.count]));table('tape',live?(state.trades[c]||[]).filter(x=>x.t>=now-60000&&x.t<=now).slice(-8).reverse().map(x=>[new Date(x.t).toISOString().slice(11,19),x.side==='B'?'BUY':'SELL',num(x.px),num(x.sz,5)]):[]);
 if(!$('book-panel').hidden&&drawCache.changed('book',[c,selectedLive,m.valid,m.imbalance,state.books[c]?.bids,state.books[c]?.asks])){const [g,w,h]=canvas('book');if(selectedLive&&m.valid&&m.imbalance!==null){const b=state.books[c],max=Math.max(...b.bids.map(x=>x.sz),...b.asks.map(x=>x.sz));for(const [side,a,col] of [[-1,b.bids,colors.green],[1,b.asks,colors.red]])a.slice(0,15).forEach((v,i)=>{g.fillStyle=col;const width=v.sz/max*(w/2-10);g.fillRect(side<0?w/2-width:w/2, i*11+8,width,8);});}else empty(g,h);}
 if(!$('heat-panel').hidden&&drawCache.changed('heat',[live,...COINS.map(k=>arrivalBuckets(state.trades[k],now))])){const [g,w,h]=canvas('heat');if(live){COINS.forEach((k,i)=>{txt(g,0,22+i*31,k);const bins=arrivalBuckets(state.trades[k],now);for(let j=0;j<20;j++){let n=bins[j];g.fillStyle=n?`rgba(245,204,101,${Math.min(1,.2+n*.1)})`:colors.line;g.fillRect(45+j*(w-45)/20,10+i*31,(w-45)/20-3,23);}});}else empty(g,h);}
 if(!$('network-panel').hidden&&drawCache.changed('network',[live,...ms.map(x=>[x.coin,x.valid,x.imbalance])])){const [g,w,h]=canvas('ring');const valid=live?ms.filter(x=>x.valid&&x.imbalance!==null):[];if(!valid.length)empty(g,h);else valid.forEach((x,i)=>{const a=i*2*Math.PI/valid.length,xx=w/2+Math.cos(a)*w*.35,yy=h/2+Math.sin(a)*h*.34;g.strokeStyle=x.imbalance>=0?colors.green:colors.red;g.globalAlpha=.5;for(let j=0;j<20;j++){g.beginPath();g.moveTo(xx,yy);g.quadraticCurveTo(w/2+Math.sin(j)*w*.25,h/2+Math.cos(j)*h*.35,w/2,h/2);g.stroke();}g.globalAlpha=1;txt(g,xx-20,yy,x.coin+' '+pct(x.imbalance),colors.amber);});}
 const cs=selectedLive?(state.candles[c]||[]):[];if(!$('chart-panel').hidden){const overlay=paperLevels(state,m,now,connected);setText('chart-levels',overlay?`${overlay.kind==='position'?'Committed virtual position':'Hypothetical watch levels'} · Entry ${num(overlay.entry,8)} · Stop threshold ${num(overlay.stop,8)} · Target threshold ${num(overlay.target,8)}`:'No paper levels for selected market');chart.update(cs,c,now,overlay);proChart.update(cs,c,now,overlay);}const close=cs.filter(x=>x.t+60000<=now).map(x=>x.c);const closed=cs.filter(x=>x.t+60000<=now);const contiguous=closed.every((x,i)=>i===0||x.t-closed[i-1].t===60000);if(!$('filter-panel').hidden&&drawCache.changed('filter',[c,contiguous,close]))series('filter',contiguous?[{v:close,c:colors.muted},{v:kalman(close),c:colors.amber}]:[]);
 if(!$('flow-panel').hidden&&drawCache.changed('flow',[live,...ms.map(x=>[x.coin,x.buy,x.sell])])){const [g,w,h]=canvas('flow');if(!live)empty(g,h);else{const max=Math.max(1,...ms.flatMap(x=>[x.buy,x.sell]));ms.forEach((x,i)=>{txt(g,0,20+i*31,x.coin);g.fillStyle=colors.green;g.fillRect(w/2-x.buy/max*(w/2-45),i*31+8,x.buy/max*(w/2-45),18);g.fillStyle=colors.red;g.fillRect(w/2,i*31+8,x.sell/max*(w/2-45),18);});}}
}

const quoteLabels={last:'LATEST RECEIVED TRADE',mid:'EXCHANGE MID / allMids (fallback possible)',mark:'MARK PRICE',oracle:'ORACLE PRICE'};
const formatQuote=(v,coin=null,order=false)=>quoteFormat(v,precision[coin]??null,order);
function renderQuotes(coin,now,online){
 const q=priceQuotes(state,coin,now,online),type=$('price-type').value,selected=q[type];
 setText('instrument',`HYPERLIQUID · ${coin} PERPETUAL · USDC SETTLEMENT`);
 $('tv-symbol').href='https://www.tradingview.com/chart/?symbol='+encodeURIComponent(`HYPERLIQUID:${coin}USDC.P`);
 setText('price-label',quoteLabels[type]+' · USD QUOTED');
 setText('precision-status',Number.isInteger(precision[coin])?`Exchange metadata: up to ${precision[coin]} order-price decimals; 5 significant figures (integers exempt)`:'Exchange precision metadata unavailable · observation precision retained');
 setText('price',selected?.ambiguous?'—':selected?formatQuote(selected.value,coin,type==='last'):'—');
 const age=type==='last'&&state.tradeFaults[coin]?'Integrity fault · '+state.tradeFaults[coin]+' · reconnect required':selected?.ambiguous?`Same-block order unverified · ${formatQuote(selected.range[0])}–${formatQuote(selected.range[1])} USD`:selected?`${new Date(selected.at).toISOString().slice(11,23)} UTC · ${Math.max(0,(now-selected.at)/1000).toFixed(1)}s old (${type==='last'?'exchange event time':'receipt time'})`:online?'Unavailable / no fresh '+quoteLabels[type].toLowerCase():'Disconnected · quote unavailable';
 setText('price-age',age);
 for(const [key,v] of Object.entries(q)){setText('q-'+key,v?.ambiguous?`${formatQuote(v.range[0])}–${formatQuote(v.range[1])}`:v?formatQuote(v.value,coin,['last','bid','ask'].includes(key)):'—');$('q-'+key).title=v?new Date(v.at).toISOString():'No fresh quote';}
}
function renderOpportunities(markets,now,online){
 const setups=markets.map(m=>paperEligibility(state,m,now,online));
 if(!$('opportunity-panel').hidden)table('strategy-context',markets.map(m=>{const x=researchContext(online&&m.valid?(state.candles[m.coin]||[]):[],now);return [m.coin,pct(x.trend5),pct(x.trend15),pct(x.volatility),pct(x.band),x.status];}));
 if(!$('opportunity-panel').hidden){const selected=setups.find(x=>x.coin===$('coin').value);setText('decision-market',selected?selected.coin+' · '+selected.status+' · '+selected.reason:'No selected market');table('decision-checks',(selected?.checks||[]).map(g=>[g.name,g.pass?'PASS':'BLOCKED',typeof g.observed==='number'?num(g.observed,8):g.observed??'Unavailable',g.required]));}
 observeSetups(journal,setups,now);updateArchive(now);if(!$('opportunity-panel').hidden)table('opportunity-journal',journal.events.slice(0,20).map(x=>[new Date(x.at).toISOString().slice(11,19),x.coin,x.event,x.reason]));
 const count=setups.filter(x=>x.status==='PAPER ELIGIBLE').length;
 $('opportunity-summary').textContent=!online?'FEED OFFLINE · no current setups':count?`${count} eligible paper setup${count===1?'':'s'} · paper research only`:setups.some(x=>x.status==='BLOCKED')?'MARKET WATCH · portfolio blocked':'NO SETUP · waiting for qualifying market conditions';
 table('opportunities',setups.map(x=>[x.coin+'-PERP',x.status,num(x.entry,8),num(x.stop,8),num(x.target,8),x.reason]));
 [...$('opportunities').children].forEach((r,i)=>{r.children[1].classList.toggle('watch-ready',setups[i].status==='PAPER ELIGIBLE');r.children[1].classList.toggle('watch-wait',setups[i].status!=='PAPER ELIGIBLE');});
}
$('price-type').onchange=render;
const analyticsRunner=createAnalyticsRunner();
let analyticsGeneration=0;
function renderResearch(now,live){
 const notional=Number($('notional').value),generation=++analyticsGeneration;
 $('export').disabled=!live;
 if(!live){analyticsRunner.invalidate();applyResearch(researchSnapshot(createMarket(),now,notional),false);return;}
 analyticsRunner.request(state,now,notional,snap=>{if(generation===analyticsGeneration&&connected&&isFresh(state.lastMid,Date.now())&&Number($('notional').value)===notional)applyResearch(snap,true);});
}
function applyResearch(snap,live){latestResearch=snap;
 const age=v=>v===null?'—':num(v,1)+'s';const coverage=v=>v?pct(v.coverage):'—';
 table('quality',snap.health.map(x=>[x.coin,age(x.midAge),age(x.bookAge),age(x.candleAge),x.candleAge===null?'—':x.gaps,x.capped?'2000 / CAPPED':x.retained,x.ready?'READY':'WAITING']));
 table('liquidity',snap.markets.map((x,i)=>{const ok=snap.health[i].ready;return [x.coin,ok?num(x.buy?.impactBps,2):'—',ok?num(x.sell?.impactBps,2):'—',ok?coverage(x.buy):'—',ok?coverage(x.sell):'—'];}));
 table('volatility',snap.markets.map(x=>[x.coin,pct(x.volatility),x.observations]));
 if(!$('corr-head').rows.length){const head=document.createElement('tr');for(const v of ['MARKET',...COINS]){const th=document.createElement('th');th.textContent=v;head.append(th);}$('corr-head').append(head);}
 table('corr',snap.correlations.map((row,i)=>[COINS[i],...row.map(x=>num(x,2))]));
 [...$('corr').children].forEach((tr,i)=>[...tr.children].slice(1).forEach((td,j)=>{const v=snap.correlations[i][j];td.classList.remove('corr-positive','corr-negative','corr-neutral');if(v!==null)td.classList.add(v>=.5?'corr-positive':v<=-.5?'corr-negative':'corr-neutral');}));
 $('export').disabled=!live;
}
$('notional').onchange=()=>{analyticsRunner.invalidate();lastAnalytics=0;render();};
$('export').onclick=()=>{if(!latestResearch||!connected||!isFresh(state.lastMid,Date.now()))return;const snap=researchSnapshot(state,Date.now(),Number($('notional').value));const url=URL.createObjectURL(new Blob([JSON.stringify(snap,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='ferrari-quant-research.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};

setInterval(()=>{if(ws?.readyState===WebSocket.OPEN){if(Date.now()-lastMessage>45000){log('Socket idle; reconnecting');ws.close();}else ws.send('{"method":"ping"}');}},15000);setInterval(render,1000);setInterval(()=>updatePaper(state,Date.now(),connected),1000);setInterval(()=>{if(connected)void checkTrade();},30000);$('reconcile-now').onclick=checkTrade;$('coin').onchange=()=>{chartKey='';render();void checkTrade();};window.addEventListener('pagehide',()=>{stopped=true;clearTimeout(retry);clearTimeout(connectTimer);ws?.close();});window.addEventListener('pageshow',e=>{if(e.persisted){stopped=false;connect();}});connect();setWorkspace('overview');
