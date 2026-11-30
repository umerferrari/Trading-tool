import {scanSetup} from './paper.mjs';
import {updatePaper} from './paper-view.mjs';
import {researchSnapshot} from './analytics.mjs';
import {COINS,createMarket,ingest,metrics,kalman,subscriptions,isFresh,priceQuotes} from './market.mjs';
const $=id=>document.getElementById(id), state=createMarket(), colors={amber:'#f5cc65',copper:'#f18751',green:'#35d39a',red:'#f46172',muted:'#bfa590',line:'#593124'};
let latestResearch=null;
let ws, retry, connectTimer, lastMessage=0, attempts=0, connected=false, stopped=false;
for(const c of COINS){const o=document.createElement('option');o.value=c;o.textContent=c+'-PERP';$('coin').append(o);}
const num=(n,d=2)=>Number.isFinite(n)?n.toLocaleString('en-US',{maximumFractionDigits:d}):'—';const pct=n=>Number.isFinite(n)?num(n*100,3)+'%':'—';
function log(s){const e=document.createElement('div');e.textContent=new Date().toISOString().slice(11,19)+' '+s;$('log').prepend(e);while($('log').children.length>50)$('log').lastChild.remove();}
function connect(){clearTimeout(retry);clearTimeout(connectTimer);if(ws){ws.onclose=null;ws.close();}connected=false;lastMessage=0;updatePaper(state,Date.now(),false);Object.assign(state,createMarket());const socket=new WebSocket('wss://api.hyperliquid.xyz/ws');ws=socket;connectTimer=setTimeout(()=>{if(ws===socket&&socket.readyState===WebSocket.CONNECTING){log('Connection timeout');socket.close();}},15000);log('Connecting to public exchange WebSocket');socket.onopen=()=>{if(ws!==socket)return;clearTimeout(connectTimer);connected=true;lastMessage=Date.now();for(const sub of subscriptions())socket.send(JSON.stringify({method:'subscribe',subscription:sub}));log('Socket open; waiting for validated market messages');};socket.onmessage=e=>{if(ws!==socket)return;lastMessage=Date.now();try{if(ingest(state,JSON.parse(e.data)))attempts=0;}catch{log('Malformed message ignored');}};socket.onerror=()=>{if(ws===socket)log('Socket error');};socket.onclose=()=>{if(ws!==socket)return;clearTimeout(connectTimer);connected=false;updatePaper(state,Date.now(),false);log('Disconnected; current prices unavailable');if(!stopped)retry=setTimeout(connect,Math.min(30000,1000*2**Math.min(attempts++,5)));};}
$('reconnect').onclick=()=>{attempts=0;connect();};
function table(id,rows){const root=$(id);root.replaceChildren();for(const row of rows){const tr=document.createElement('tr');for(const v of row){const td=document.createElement('td');td.textContent=v;tr.append(td);}root.append(tr);}}
function canvas(id){const c=$(id),g=c.getContext('2d');g.clearRect(0,0,c.width,c.height);g.font='12px monospace';return [g,c.width,c.height];}
function line(g,x,y,X,Y,c){g.strokeStyle=c;g.beginPath();g.moveTo(x,y);g.lineTo(X,Y);g.stroke();}function txt(g,x,y,s,c=colors.muted){g.fillStyle=c;g.fillText(s,x,y);}function empty(g,h){txt(g,12,h/2,'Waiting for valid exchange data');}
function series(id,arrays){const [g,w,h]=canvas(id);const all=arrays.flatMap(x=>x.v);if(all.length<2){empty(g,h);return;}const lo=Math.min(...all),hi=Math.max(...all),r=hi-lo||1;for(let i=1;i<5;i++)line(g,0,h*i/5,w,h*i/5,colors.line);for(const a of arrays)for(let i=1;i<a.v.length;i++)line(g,8+(i-1)*(w-16)/(a.v.length-1),h-8-(a.v[i-1]-lo)/r*(h-16),8+i*(w-16)/(a.v.length-1),h-8-(a.v[i]-lo)/r*(h-16),a.c);}
function drawCandles(a){const [g,w,h]=canvas('candle');if(!a.length){empty(g,h);return;}a=a.slice(-60);let lo=Math.min(...a.map(x=>x.l)),hi=Math.max(...a.map(x=>x.h)),r=hi-lo||1,step=(w-20)/a.length,y=p=>h-12-(p-lo)/r*(h-24);for(let i=1;i<5;i++)line(g,0,h*i/5,w,h*i/5,colors.line);a.forEach((v,i)=>{let x=10+(i+.5)*step,c=v.c>=v.o?colors.green:colors.red;line(g,x,y(v.h),x,y(v.l),c);g.fillStyle=c;g.fillRect(x-step*.28,Math.min(y(v.o),y(v.c)),step*.56,Math.max(1,Math.abs(y(v.o)-y(v.c))));});}
function render(){const now=Date.now(),c=$('coin').value,ms=COINS.map(k=>metrics(state,k,now)),m=ms.find(x=>x.coin===c);const live=connected&&isFresh(state.lastMid,now), selectedLive=live&&m.price!==null;$('status').textContent=selectedLive?'LIVE MIDS / '+(m.valid?'BOOK LIVE':'BOOK STALE'):live?'SELECTED MARKET STALE':connected?'WAITING / STALE':'DISCONNECTED';$('clock').textContent=new Date(now).toISOString().slice(11,19)+' UTC';$('ticker').textContent=live?ms.map(x=>x.coin+' MID '+num(x.price,8)).join('  //  '):'NO CURRENT FEED · No synthetic fallback';renderQuotes(c,now,connected);renderOpportunities(ms,now,connected);$('snapshot').textContent=selectedLive?'MARKET '+c+'-PERP\nSPREAD '+num(m.spread,3)+' bp\nBOOK IMBALANCE '+pct(m.imbalance)+'\n60S TRADES '+m.count:'Waiting for live market data';
 renderResearch(now,live);
 updatePaper(state,now,connected);
 const rows=live?ms.filter(x=>x.price!==null):[];table('features',rows.map(x=>[x.coin,pct(x.mom),pct(x.imbalance),num(x.spread,3)]));table('rank',[...rows].sort((a,b)=>b.buy+b.sell-a.buy-a.sell).map(x=>[x.coin,'$'+num(x.buy+x.sell),x.count]));table('tape',live?(state.trades[c]||[]).filter(x=>x.t>=now-60000&&x.t<=now).slice(-8).reverse().map(x=>[new Date(x.t).toISOString().slice(11,19),x.side==='B'?'BUY':'SELL',num(x.px),num(x.sz,5)]):[]);
 {const [g,w,h]=canvas('book');if(selectedLive&&m.valid&&m.imbalance!==null){const b=state.books[c],max=Math.max(...b.bids.map(x=>x.sz),...b.asks.map(x=>x.sz));for(const [side,a,col] of [[-1,b.bids,colors.green],[1,b.asks,colors.red]])a.slice(0,15).forEach((v,i)=>{g.fillStyle=col;const width=v.sz/max*(w/2-10);g.fillRect(side<0?w/2-width:w/2, i*11+8,width,8);});}else empty(g,h);}
 {const [g,w,h]=canvas('heat');if(live){COINS.forEach((k,i)=>{txt(g,0,22+i*31,k);for(let j=0;j<20;j++){let n=(state.trades[k]||[]).filter(t=>t.t>=now-(20-j)*3000&&t.t<now-(19-j)*3000).length;g.fillStyle=n?`rgba(245,204,101,${Math.min(1,.2+n*.1)})`:colors.line;g.fillRect(45+j*(w-45)/20,10+i*31,(w-45)/20-3,23);}});}else empty(g,h);}
 {const [g,w,h]=canvas('ring');const valid=live?ms.filter(x=>x.valid&&x.imbalance!==null):[];if(!valid.length)empty(g,h);else valid.forEach((x,i)=>{const a=i*2*Math.PI/valid.length,xx=w/2+Math.cos(a)*w*.35,yy=h/2+Math.sin(a)*h*.34;g.strokeStyle=x.imbalance>=0?colors.green:colors.red;g.globalAlpha=.5;for(let j=0;j<20;j++){g.beginPath();g.moveTo(xx,yy);g.quadraticCurveTo(w/2+Math.sin(j)*w*.25,h/2+Math.cos(j)*h*.35,w/2,h/2);g.stroke();}g.globalAlpha=1;txt(g,xx-20,yy,x.coin+' '+pct(x.imbalance),colors.amber);});}
 const cs=selectedLive?(state.candles[c]||[]):[];drawCandles(cs);const close=cs.filter(x=>x.t+60000<=now).map(x=>x.c);const closed=cs.filter(x=>x.t+60000<=now);const contiguous=closed.every((x,i)=>i===0||x.t-closed[i-1].t===60000);series('filter',contiguous?[{v:close,c:colors.muted},{v:kalman(close),c:colors.amber}]:[]);
 {const [g,w,h]=canvas('flow');if(!live)empty(g,h);else{const max=Math.max(1,...ms.flatMap(x=>[x.buy,x.sell]));ms.forEach((x,i)=>{txt(g,0,20+i*31,x.coin);g.fillStyle=colors.green;g.fillRect(w/2-x.buy/max*(w/2-45),i*31+8,x.buy/max*(w/2-45),18);g.fillStyle=colors.red;g.fillRect(w/2,i*31+8,x.sell/max*(w/2-45),18);});}}
}

const quoteLabels={last:'LAST TRADE',mid:'EXCHANGE MID / allMids',mark:'MARK PRICE',oracle:'ORACLE PRICE'};
const formatQuote=v=>num(v,8);
function renderQuotes(coin,now,online){
 const q=priceQuotes(state,coin,now,online),type=$('price-type').value,selected=q[type];
 $('instrument').textContent=`HYPERLIQUID · ${coin} PERPETUAL · USDC SETTLEMENT`;
 $('tv-symbol').href='https://www.tradingview.com/chart/?symbol='+encodeURIComponent(`HYPERLIQUID:${coin}USDC.P`);
 $('price-label').textContent=quoteLabels[type]+' · USD QUOTED';
 $('price').textContent=selected?formatQuote(selected.value):'—';
 $('price-age').textContent=selected?`${new Date(selected.at).toISOString().slice(11,23)} UTC · ${Math.max(0,(now-selected.at)/1000).toFixed(1)}s old (${type==='last'?'exchange time':'receipt time'})`:'Unavailable / no fresh '+quoteLabels[type].toLowerCase();
 for(const [key,v] of Object.entries(q)){$('q-'+key).textContent=v?formatQuote(v.value):'—';$('q-'+key).title=v?new Date(v.at).toISOString():'No fresh quote';}
}
function renderOpportunities(markets,now,online){
 const setups=markets.map(m=>scanSetup(state,m,now,online));
 const count=setups.filter(x=>x.status==='LONG WATCH').length;
 $('opportunity-summary').textContent=!online?'FEED OFFLINE · no current setups':count?`${count} long-watch setup${count===1?'':'s'} · paper research only`:'NO SETUP · waiting for qualifying market conditions';
 table('opportunities',setups.map(x=>[x.coin+'-PERP',x.status,formatQuote(x.entry),formatQuote(x.stop),formatQuote(x.target),x.reason]));
 [...$('opportunities').children].forEach((r,i)=>{r.children[1].classList.add(setups[i].status==='LONG WATCH'?'watch-ready':'watch-wait');});
}
$('price-type').onchange=render;
function renderResearch(now,live){
 const notional=Number($('notional').value);const snap=researchSnapshot(live?state:createMarket(),now,notional);latestResearch=snap;
 const age=v=>v===null?'—':num(v,1)+'s';const coverage=v=>v?pct(v.coverage):'—';
 table('quality',snap.health.map(x=>[x.coin,age(x.midAge),age(x.bookAge),age(x.candleAge),x.candleAge===null?'—':x.gaps,x.capped?'500 / CAPPED':x.retained,x.ready?'READY':'WAITING']));
 table('liquidity',snap.markets.map((x,i)=>{const ok=snap.health[i].ready;return [x.coin,ok?num(x.buy?.impactBps,2):'—',ok?num(x.sell?.impactBps,2):'—',ok?coverage(x.buy):'—',ok?coverage(x.sell):'—'];}));
 table('volatility',snap.markets.map(x=>[x.coin,pct(x.volatility),x.observations]));
 const head=document.createElement('tr');for(const v of ['MARKET',...COINS]){const th=document.createElement('th');th.textContent=v;head.append(th);}$('corr-head').replaceChildren(head);
 table('corr',snap.correlations.map((row,i)=>[COINS[i],...row.map(x=>num(x,2))]));
 [...$('corr').children].forEach((tr,i)=>[...tr.children].slice(1).forEach((td,j)=>{const v=snap.correlations[i][j];if(v!==null)td.classList.add(v>=.5?'corr-positive':v<=-.5?'corr-negative':'corr-neutral');}));
 $('export').disabled=!live;
}
$('notional').onchange=render;
$('export').onclick=()=>{if(!latestResearch||!connected||!isFresh(state.lastMid,Date.now()))return;const snap=researchSnapshot(state,Date.now(),Number($('notional').value));const url=URL.createObjectURL(new Blob([JSON.stringify(snap,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='ferrari-quant-research.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};

setInterval(()=>{if(ws?.readyState===WebSocket.OPEN){if(Date.now()-lastMessage>45000){log('Socket idle; reconnecting');ws.close();}else ws.send('{"method":"ping"}');}},15000);setInterval(render,1000);$('coin').onchange=render;window.addEventListener('pagehide',()=>{stopped=true;clearTimeout(retry);clearTimeout(connectTimer);ws?.close();});window.addEventListener('pageshow',e=>{if(e.persisted){stopped=false;connect();}});connect();render();
