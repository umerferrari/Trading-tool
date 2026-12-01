// SPDX-License-Identifier: MIT
import {continuousStatus} from './continuous-status.mjs';
export function backendState(x,now=Date.now()){
 const off={available:false,equity:null,positions:null,closed:null,enabled:false,halted:null};
 const unavailable={paper:off,research:continuousStatus(null,now)};
 if(x?.schema!==1||!Number.isSafeInteger(x.checked_at_ms)||now<x.checked_at_ms||now-x.checked_at_ms>=15000)return unavailable;
 const p=x.backend_paper;
 const valid=p?.schema===1&&p.mode==='backend sampled-mid paper only'&&p.status==='available'&&Number.isSafeInteger(p.checked_at_ms)&&Number.isSafeInteger(p.sample_at_ms)&&0<=now-p.checked_at_ms&&now-p.checked_at_ms<15000&&0<=p.checked_at_ms-p.sample_at_ms&&now-p.sample_at_ms<15000&&Number.isFinite(p.equity)&&p.equity>0&&Number.isInteger(p.position_count)&&p.position_count>=0&&p.position_count<=3&&Number.isInteger(p.closed_retained)&&p.closed_retained>=0&&p.closed_retained<=100&&typeof p.enabled==='boolean'&&typeof p.halted==='boolean'&&!(p.enabled&&p.halted);
 return {paper:valid?{available:true,equity:p.equity,positions:p.position_count,closed:p.closed_retained,enabled:p.enabled,halted:p.halted}:off,research:continuousStatus(x.research,now)};
}
export function modelWatch(research,coin){
 if(research?.market!==coin||!Number.isFinite(research.probability)||research.probability<0||research.probability>1)return 'No current local model observation';
 return 'SHADOW ONLY · '+(research.probability*100).toFixed(2)+'% candidate probability up · '+research.interval+' · not approved for entry';
}
