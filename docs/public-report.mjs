// SPDX-License-Identifier: MIT
import {COINS} from './market.mjs';
import {parseModelReport} from './model-report.mjs';
export function parsePublicReport(text,now=Date.now(),coin='BTC'){
 if(typeof text!=='string'||text.length>250000)throw Error('Invalid report size');const x=JSON.parse(text);
 if(x?.schema!==1||!Number.isSafeInteger(x.collected_at_ms)||x.collected_at_ms<=0||x.collected_at_ms>now+60000)throw Error('Invalid collection time');
 if(!COINS.includes(coin)||(x.market!==undefined&&x.market!==coin))throw Error('Wrong market');
 if(x.status==='unavailable')return {status:'UNAVAILABLE / last build could not collect research'};
 if(x.status!=='historical candidate only'||x.market!==coin||x.interval!=='5m'||!Number.isSafeInteger(x.as_of_ms)||x.as_of_ms<=0||x.as_of_ms%300000!==0||x.collected_at_ms<x.as_of_ms||x.collected_at_ms-x.as_of_ms>=300000)throw Error('Invalid public report');
 const r=parseModelReport(JSON.stringify(x.report));if(!r.provenance.endsWith(`..${x.as_of_ms}`)||!r.provenance.startsWith(`Hyperliquid public closed candles ${coin} 5m `))throw Error('Invalid provenance');
 return {status:now-x.as_of_ms>86400000?'HISTORICAL / older than 24h':'HISTORICAL / scheduled candidate',asOf:x.as_of_ms,report:r};
}
