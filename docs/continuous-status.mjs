// SPDX-License-Identifier: MIT
export const FEATURE_NAMES=['5-bar log return','20-bar log return','20-bar volatility','1-bar log return'];
function explanation(x){
 if(x?.method!=='native_tree_raw_margin'||!Array.isArray(x.values)||x.values.length!==4||!x.values.every(Number.isFinite))return null;
 const out={method:x.method,values:x.values.slice()};
 for(const key of ['xgboost','lightgbm']){
  const r=x[key];if(!r||!Number.isFinite(r.margin)||!Number.isFinite(r.bias)||!Array.isArray(r.contributions)||r.contributions.length!==4||!r.contributions.every(Number.isFinite))return null;
  const sum=r.contributions.reduce((a,b)=>a+b,r.bias);
  if(!Number.isFinite(sum)||Math.abs(sum-r.margin)>Math.max(.0001,1e-5*Math.max(Math.abs(sum),Math.abs(r.margin))))return null;
  out[key]={margin:r.margin,bias:r.bias,contributions:r.contributions.slice()};
 }
 return out;
}
const steps={'1m':60000,'5m':300000,'15m':900000,'1h':3600000,'4h':14400000,'1d':86400000};
export function continuousStatus(x,now=Date.now()){
 const off={status:'UNAVAILABLE / continuous worker not connected',market:null,probability:null,explanation:null,resolved:null,long:null,short:null};
 if(x?.schema!==1||x.status!=='shadow research only'||!Number.isSafeInteger(x.checked_at_ms)||now<x.checked_at_ms||now-x.checked_at_ms>120000||!['BTC','ETH','SOL','HYPE','AVAX'].includes(x.market)||!steps[x.interval]||!/^[a-f0-9]{64}$/.test(x.model_id||''))return off;
 const v=x.validation||{},i=x.inference,step=steps[x.interval];
 const current=i&&[i.closed_at_ms,i.target_close_ms,i.generated_at_ms].every(Number.isSafeInteger)&&i.closed_at_ms>0&&i.closed_at_ms%step===0&&i.target_close_ms===i.closed_at_ms+step&&i.closed_at_ms<=i.generated_at_ms&&i.generated_at_ms<=x.checked_at_ms&&i.generated_at_ms<=now&&now<i.target_close_ms&&Number.isFinite(i.probability_up)&&i.probability_up>=0&&i.probability_up<=1;
 const count=n=>Number.isSafeInteger(n)&&n>=0?n:null;
 const q=v.quality||{};const coverage=Number.isFinite(q.resolved_coverage)&&q.resolved_coverage>=0&&q.resolved_coverage<=1?q.resolved_coverage:null;
 return {quality:{coverage,expired:count(q.expired_unresolved),missing:count(q.missing_prediction_windows),pending:count(q.current_pending),lag:count(q.generation_lag_p95_ms)},status:current?'SHADOW RESEARCH / current candidate only':'SHADOW RESEARCH / no current prediction',market:x.market,interval:x.interval,probability:current?i.probability_up:null,explanation:current?explanation(i.explanation):null,resolved:count(v.resolved),long:count(v.directional?.long?.trades),short:count(v.directional?.short?.trades)};
}
