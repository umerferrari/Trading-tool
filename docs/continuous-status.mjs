// SPDX-License-Identifier: MIT
const steps={'1m':60000,'5m':300000,'15m':900000,'1h':3600000,'4h':14400000,'1d':86400000};
export function continuousStatus(x,now=Date.now()){
 const off={status:'UNAVAILABLE / continuous worker not connected',market:null,probability:null,resolved:null,long:null,short:null};
 if(x?.schema!==1||x.status!=='shadow research only'||!Number.isSafeInteger(x.checked_at_ms)||now<x.checked_at_ms||now-x.checked_at_ms>120000||!['BTC','ETH','SOL','HYPE','AVAX'].includes(x.market)||!steps[x.interval]||!/^[a-f0-9]{64}$/.test(x.model_id||''))return off;
 const v=x.validation||{},i=x.inference,step=steps[x.interval];
 const current=i&&[i.closed_at_ms,i.target_close_ms,i.generated_at_ms].every(Number.isSafeInteger)&&i.closed_at_ms>0&&i.closed_at_ms%step===0&&i.target_close_ms===i.closed_at_ms+step&&i.closed_at_ms<=i.generated_at_ms&&i.generated_at_ms<=x.checked_at_ms&&i.generated_at_ms<=now&&now<i.target_close_ms&&Number.isFinite(i.probability_up)&&i.probability_up>=0&&i.probability_up<=1;
 const count=n=>Number.isSafeInteger(n)&&n>=0?n:null;
 const q=v.quality||{};const coverage=Number.isFinite(q.resolved_coverage)&&q.resolved_coverage>=0&&q.resolved_coverage<=1?q.resolved_coverage:null;
 return {quality:{coverage,expired:count(q.expired_unresolved),missing:count(q.missing_prediction_windows),pending:count(q.current_pending),lag:count(q.generation_lag_p95_ms)},status:current?'SHADOW RESEARCH / current candidate only':'SHADOW RESEARCH / no current prediction',market:x.market,interval:x.interval,probability:current?i.probability_up:null,resolved:count(v.resolved),long:count(v.directional?.long?.trades),short:count(v.directional?.short?.trades)};
}
