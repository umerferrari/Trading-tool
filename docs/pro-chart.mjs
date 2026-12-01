// SPDX-License-Identifier: MIT
import {cachedClosedCandles} from './chart-core.mjs';
// Build-time self-hosted standalone bundle. No third-party runtime requests.
// Existing accessible canvas remains available as an alternate engine.
export function professionalChart(){
 const host=document.getElementById('pro-chart'),mode=document.getElementById('chart-engine'),note=document.getElementById('pro-chart-status'),detail=document.getElementById('pro-chart-detail'),legacy=document.getElementById('candle'),legacyDetail=document.getElementById('chart-detail'),offscreen=document.getElementById('pro-chart-offscreen');
 let chart,prices,volume,lines=[],rows=[],raw=[],symbol='',renderedSymbol='',now=0,overlay=null,signature='',prev=[],lastOverlay='',period=1,conversions=0,seriesWrites=0,fitEpoch=0,needsFit=false,measuredW=0,measuredH=0;
 const format=v=>Number.isFinite(v)?v.toLocaleString('en-US',{maximumFractionDigits:8}):'—';
 const selected=()=>mode.value==='professional'&&!!chart;
 function controls(){if(selected())for(const id of ['chart-earlier','chart-later','chart-in','chart-out','chart-reset'])document.getElementById(id).disabled=!rows.length;}
 function visibility(){const active=selected();offscreen.hidden=!active;document.getElementById('chart-offscreen').hidden=active;host.hidden=!active;detail.hidden=!active;legacy.hidden=active;legacyDetail.hidden=active;note.textContent=chart?(active?'TradingView Lightweight Charts · closed exchange candles':'Accessible canvas chart selected'):'Local canvas chart · professional bundle not loaded';}
 function showOffscreen(){
  let value='';
  if(selected()&&rows.length&&overlay&&host.clientWidth){
   const height=chart.panes?.()[0]?.getHeight?.();
   if(Number.isFinite(height)&&height>0){
    const outside=[],unknown=[];
    for(const [label,price] of [['Entry',overlay.entry],['Stop',overlay.stop],['Target',overlay.target]]){
     const y=prices.priceToCoordinate(price);
     if(!Number.isFinite(y))unknown.push(label);else if(y<0||y>height)outside.push(label+' '+(y<0?'above':'below')+' visible price range');
    }
    value=[...outside,...(unknown.length?[unknown.join(', ')+' visibility unavailable']:[])].join(' · ');
   }else value='Price-line visibility unavailable; see thresholds below.';
  }
  if(offscreen.textContent!==value)offscreen.textContent=value;
 }
 // Defer initial fit until the library has measured its actual visible pane.
 // Never refit ordinary feed updates or override a user's pan/zoom.
 function sizePane(){if(!selected()||!host.clientWidth||!host.clientHeight)return false;const w=host.clientWidth,h=host.clientHeight;if(w!==measuredW||h!==measuredH){chart.resize(w,h,true);measuredW=w;measuredH=h;}return true;}
 function requestFit(){needsFit=true;const epoch=++fitEpoch;requestAnimationFrame(()=>requestAnimationFrame(()=>{
  if(epoch!==fitEpoch||!needsFit||!sizePane()||!rows.length)return;
  const ts=chart.timeScale();if(!ts.width())return;ts.fitContent();needsFit=false;showOffscreen();
 }));}
 function cancelFit(){needsFit=false;fitEpoch++;}
 function describe(bar){detail.textContent=bar?symbol+' · '+new Date(bar.time*1000).toISOString().slice(11,16)+' UTC | O '+format(bar.open)+' · H '+format(bar.high)+' · L '+format(bar.low)+' · C '+format(bar.close):'Waiting for complete closed candles';}
 function sync(reset=false){
  if(!sizePane())return;
  reset=reset||renderedSymbol!==symbol;renderedSymbol=symbol;
  const step=period*60,next=cachedClosedCandles(raw,period,now);
  if(reset||next!==rows){conversions++;rows=next;const points=[],vol=[];
  for(let i=0;i<rows.length;i++){const r=rows[i],t=r.t/1000;if(i&&t-rows[i-1].t/1000>step){for(let missing=rows[i-1].t/1000+step;missing<t;missing+=step){if(points.length>3000)break;points.push({time:missing});vol.push({time:missing});}}points.push({time:t,open:r.o,high:r.h,low:r.l,close:r.c});vol.push({time:t,value:r.v,color:r.c>=r.o?'#35d39a70':'#f4617270'});}
  const key=JSON.stringify([symbol,period,points,vol]);
  if(key!==signature){seriesWrites++;const zipped=points.map((p,i)=>JSON.stringify([p,vol[i]]));const append=!reset&&prev.length&&zipped.length>=prev.length&&prev.every((p,i)=>p===zipped[i]);if(append){for(let i=prev.length;i<points.length;i++){prices.update(points[i]);volume.update(vol[i]);}}else{prices.setData(points);volume.setData(vol);}if((reset||!prev.length)&&rows.length)requestFit();prev=zipped;signature=key;describe(points.filter(p=>p.close!==undefined).at(-1));}}
  const shown=rows.length?overlay:null,k=JSON.stringify(shown);if(k!==lastOverlay){for(const line of lines)prices.removePriceLine(line);lines=[];for(const [title,price,color] of [[(overlay?.kind==='position'?'Position':'Watch')+' entry',overlay?.entry,'#f5cc65'],[(overlay?.kind==='position'?'Position':'Watch')+' stop',overlay?.stop,'#f46172'],[(overlay?.kind==='position'?'Position':'Watch')+' target',overlay?.target,'#35d39a']])if(shown&&Number.isFinite(price)&&price>0)lines.push(prices.createPriceLine({price,title,color,lineWidth:1,lineStyle:2,axisLabelVisible:true}));lastOverlay=k;}controls();showOffscreen();
 }
 mode.addEventListener('change',()=>{visibility();if(selected()){sizePane();sync(true);requestFit();requestAnimationFrame(showOffscreen);}});
 document.getElementById('chart-period').addEventListener('change',()=>{period=Number(document.getElementById('chart-period').value);signature='';prev=[];sync(true);});
 for(const [id,action] of [['chart-earlier','earlier'],['chart-later','later'],['chart-in','in'],['chart-out','out'],['chart-reset','reset']])document.getElementById(id).addEventListener('click',()=>{if(!selected())return;cancelFit();const ts=chart.timeScale(),r=ts.getVisibleLogicalRange();if(action==='reset'||!r){ts.fitContent();return;}const span=Math.max(8,r.to-r.from),mid=(r.from+r.to)/2;if(action==='in'||action==='out'){const width=action==='in'?Math.max(8,span*.7):span/ .7;ts.setVisibleLogicalRange({from:mid-width/2,to:mid+width/2});}else{const shift=(action==='earlier'?-1:1)*span/3;ts.setVisibleLogicalRange({from:r.from+shift,to:r.to+shift});}});
 visibility();
 import('./vendor/lightweight-charts.mjs').then(lib=>{
  if(typeof lib.createChart!=='function'||!lib.CandlestickSeries||!lib.HistogramSeries)throw Error('Unexpected chart API');
  host.hidden=false;chart=lib.createChart(host,{width:host.clientWidth||320,height:host.clientHeight||340,autoSize:false,layout:{background:{type:'solid',color:'#17100e'},textColor:'#e0c7b1',attributionLogo:true},grid:{vertLines:{color:'#39251c'},horzLines:{color:'#39251c'}},timeScale:{timeVisible:true,secondsVisible:false},rightPriceScale:{borderColor:'#593124'}});
  prices=chart.addSeries(lib.CandlestickSeries,{upColor:'#35d39a',downColor:'#f46172',borderVisible:false,wickUpColor:'#35d39a',wickDownColor:'#f46172'});
  volume=chart.addSeries(lib.HistogramSeries,{priceFormat:{type:'volume'},priceScaleId:'',lastValueVisible:false,priceLineVisible:false});volume.priceScale().applyOptions({scaleMargins:{top:.82,bottom:0}});prices.priceScale().applyOptions({scaleMargins:{top:.08,bottom:.23}});
  chart.timeScale().subscribeVisibleLogicalRangeChange(()=>requestAnimationFrame(showOffscreen));
  new ResizeObserver(()=>{if(!sizePane())return;sync();if(needsFit)requestFit();requestAnimationFrame(showOffscreen);}).observe(host);
  chart.subscribeCrosshairMove(p=>{if(selected())describe(p.seriesData.get(prices)||rows.length&&{time:rows.at(-1).t/1000,open:rows.at(-1).o,high:rows.at(-1).h,low:rows.at(-1).l,close:rows.at(-1).c});});
  mode.querySelector('option[value=professional]').disabled=false;mode.value='professional';visibility();sync(true);
 }).catch(()=>{chart?.remove();chart=null;mode.value='canvas';visibility();});
 return {update(data,coin,t,levels){const reset=symbol!==coin;raw=data;symbol=coin;now=t;overlay=levels;sync(reset);},stats:()=>({conversions,seriesWrites,activeLines:selected()&&host.clientWidth?lines.length:0})};
}
