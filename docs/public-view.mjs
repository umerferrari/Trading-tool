// SPDX-License-Identifier: MIT
import {parsePublicReport} from './public-report.mjs';
const $=id=>document.getElementById(id);
async function load(){const status=$('public-status'),out=$('public-data');status.textContent='Loading scheduled research';out.textContent='';try{const res=await fetch('public-research.json',{cache:'no-store'});if(!res.ok)throw Error();const r=parsePublicReport(await res.text());status.textContent=r.status;if(r.report){const a=r.report;out.textContent=`BTC / 5m · data through ${new Date(r.asOf).toISOString()}\nModels: ${a.models.join(' + ')}\nHoldout observations: ${a.scores.calibrated.n}\nBrier: ${a.scores.calibrated.brier.toFixed(4)} / baseline ${a.scores.base_rate.brier.toFixed(4)}\nSimulated fixed-notional net: ${a.holdout.net.toFixed(4)}\nResearch gates: ${a.passed?'passed / not approved':'not passed'}`;}}catch{status.textContent='UNAVAILABLE / no valid scheduled research report';}}
$('public-refresh').onclick=load;load();
