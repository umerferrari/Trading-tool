// SPDX-License-Identifier: MIT
// Read-only local report viewer. Reports are untrusted and never activate trading.
const object=x=>x!==null&&typeof x==='object'&&!Array.isArray(x);
const finite=x=>typeof x==='number'&&Number.isFinite(x);
const fraction=x=>finite(x)&&x>=0&&x<=1;
const count=x=>Number.isSafeInteger(x)&&x>=0;
function fail(){throw new Error('Invalid or unsupported research report');}
export function parseModelReport(text){
 if(typeof text!=='string'||text.length>250000)fail();
 const r=JSON.parse(text);
 if(!object(r)||r.status!=='candidate only / no automatic promotion'||!Array.isArray(r.models)||r.models.join(',')!=='XGBoost,LightGBM'||typeof r.provenance!=='string'||r.provenance.length>500||!(/^[a-f0-9]{64}$/).test(r.data_sha256))fail();
 const names=['train','calibration','validation','holdout'];let previous=-2;
 for(const key of names){const a=r.split?.[key];if(!Array.isArray(a)||a.length!==3||!a.every(count)||a[0]<=previous+1||a[1]<a[0]||a[2]!==a[1]-a[0]+1)fail();previous=a[1];}
 const scores={};for(const k of ['calibrated','raw','base_rate']){const a=r.scores?.[k];if(!object(a)||!fraction(a.brier)||!fraction(a.ece)||!finite(a.log_loss)||a.log_loss<0||a.n!==r.split.holdout[2])fail();scores[k]={brier:a.brier,ece:a.ece,log_loss:a.log_loss,n:a.n};}
 const h=r.holdout;if(!object(h)||!count(h.trades)||h.trades>scores.calibrated.n||!finite(h.net_fixed_notional)||!finite(h.max_drawdown)||h.max_drawdown<0||!finite(r.cost_bps)||r.cost_bps<0||r.cost_bps>1000||!fraction(r.model_disagreement_mean)||!(r.threshold===null||(finite(r.threshold)&&r.threshold>.5&&r.threshold<1)))fail();
 if(r.threshold===null&&h.trades!==0)fail();
 const gates={positive_net:h.net_fixed_notional>0,beats_base_brier:scores.calibrated.brier<scores.base_rate.brier,minimum_holdout_trades:h.trades>=20,drawdown_under_5pct:h.max_drawdown<=.05};
 if(!object(r.research_gates)||Object.keys(gates).some(k=>r.research_gates[k]!==gates[k])||r.gates_passed!==Object.values(gates).every(Boolean))fail();
 return {provenance:r.provenance,hash:r.data_sha256,models:[...r.models],scores,holdout:{trades:h.trades,net:h.net_fixed_notional,drawdown:h.max_drawdown},threshold:r.threshold,cost:r.cost_bps,disagreement:r.model_disagreement_mean,gates,passed:Object.values(gates).every(Boolean)};
}
