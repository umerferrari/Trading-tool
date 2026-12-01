// SPDX-License-Identifier: MIT
// Closed-candle diagnostics for research and optional paper-only simulation; no exchange order path.
import {aggregateCandles} from './chart-core.mjs';
export function researchContext(rows,now){
 const fail=reason=>({status:'UNAVAILABLE',reason,trend5:null,trend15:null,volatility:null,band:null});
 const minute=aggregateCandles(rows,1,now).slice(-46),end=Math.floor(now/60000)*60000;
 if(minute.length!==46||minute.at(-1).t!==end-60000||minute.some((r,i)=>i&&r.t-minute[i-1].t!==60000))return fail('Need 46 fresh contiguous closed minutes');
 const trend=period=>{const bars=aggregateCandles(rows,period,now).slice(-3),step=period*60000,close=Math.floor(now/step)*step;
 return bars.length===3&&bars.at(-1).t===close-step&&bars.every((b,i)=>!i||b.t-bars[i-1].t===step)?bars.at(-1).c/bars[0].c-1:null;};
 const trend5=trend(5),trend15=trend(15);
 if(trend5===null||trend15===null)return fail('Need complete UTC 5m and 15m histories');
 const returns=minute.slice(-21).slice(1).map((r,i)=>Math.log(r.c/minute.slice(-21)[i].c));
 const mean=returns.reduce((a,b)=>a+b,0)/returns.length;
 const volatility=Math.sqrt(returns.reduce((a,b)=>a+(b-mean)**2,0)/(returns.length-1));
 if(!Number.isFinite(volatility))return fail('Invalid volatility');
 // Descriptive one-standard-deviation five-minute scaling; paper policy may use it.
 const band=volatility*Math.sqrt(5);
 return {status:trend5>0&&trend15>0?'ALIGNED UP':trend5<0&&trend15<0?'ALIGNED DOWN':'MIXED / FLAT',reason:'Closed-candle context only; no execution approval',trend5,trend15,volatility,band};
}
