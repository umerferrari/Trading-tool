// SPDX-License-Identifier: MIT
// Acceptance of bounded capture quality, not evidence of independent strategy edge.
import {readFileSync,statSync,writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
const COINS=['BTC','ETH','SOL','HYPE','AVAX'];
const integer=x=>Number.isSafeInteger(x)&&x>=0;
const sha=x=>typeof x==='string'&&/^[a-f0-9]{40}$/.test(x);
const ratio=(n,d)=>d?n/d:0;
export function assessCapture(report,verification,{seconds=360,sourceCommit}={}){
 if(!Number.isSafeInteger(seconds)||seconds<30||seconds>600||!sha(sourceCommit))throw Error('Invalid acceptance configuration');
 const {ticks,observations,portfolios,policies}=report??{};
 if(report?.schema!==1||!Array.isArray(ticks)||!ticks.length||ticks.length>720||!Array.isArray(observations)||observations.length>500||!Array.isArray(policies)||!policies.length||policies.length>2||new Set(policies).size!==policies.length||policies.some(p=>!['baseline-both','adaptive-both'].includes(p))||!portfolios)throw Error('Invalid capture report');
 const failures=[];
 const require=(ok,reason)=>{if(!ok)failures.push(reason);};
 const elapsed=report.finished_ms-report.started_ms;
 require(integer(report.started_ms)&&report.started_ms>0&&integer(report.finished_ms)&&elapsed>=seconds*1000-1000&&elapsed<=seconds*1000+5000,'capture-duration');
 require(ticks.length>=Math.floor(seconds*.9)&&ticks.length<=seconds+5,'decision-tick-count');
 let last=report.started_ms-1,healthy=0,maxGap=0;
 const markets=Object.fromEntries(COINS.map(c=>[c,0]));
 for(const tick of ticks){
  if(!integer(tick.now)||tick.now<=last||tick.now>report.finished_ms||typeof tick.connected!=='boolean'||typeof tick.healthy!=='boolean'||!Array.isArray(tick.markets)||tick.markets.length!==COINS.length||new Set(tick.markets.map(m=>m.coin)).size!==COINS.length||tick.markets.some(m=>!COINS.includes(m.coin)||typeof m.fresh!=='boolean'))throw Error('Invalid decision tick');
  maxGap=Math.max(maxGap,tick.now-last);last=tick.now;
  const valid=tick.connected&&tick.markets.every(m=>m.fresh&&Number.isFinite(m.spread_bps));
  require(tick.healthy===valid,'inconsistent-health');
  if(valid)healthy++;
  for(const m of tick.markets)if(tick.connected&&m.fresh&&Number.isFinite(m.spread_bps))markets[m.coin]++;
 }
 require(last===report.finished_ms,'terminal-tick');
 require(maxGap<=5000,'decision-gap');
 require(healthy===report.healthy_ticks&&ratio(healthy,ticks.length)>=.9,'healthy-tick-fraction');
 require(COINS.every(c=>ratio(markets[c],ticks.length)>=.9),'market-freshness');
 require(report.malformed_messages===0,'malformed-messages');
 require(report.transport_error===null,'transport-error');
 require(report.dropped_observations===0&&observations.length===report.observation_count,'observation-retention');
 require(integer(report.received_messages)&&report.received_messages>0,'no-market-messages');
 require(report.no_exchange_orders===true&&report.automatic_promotion===false,'safety-flags');
 require(verification?.schema===1&&verification.replay_exact===true&&verification.no_exchange_orders===true&&verification.decision_ticks===ticks.length&&verification.received_messages===report.received_messages&&verification.observation_count===observations.length,'replay-binding');
 const m=report.journal,v=verification?.journal;
 require(m?.schema===1&&typeof m.sha256==='string'&&/^[a-f0-9]{64}$/.test(m.sha256)&&integer(m.bytes)&&m.bytes>0&&m.bytes<=48*1024*1024&&integer(m.records)&&m.records===ticks.length+report.received_messages+2&&m.records<=120000&&v?.schema===m.schema&&v.sha256===m.sha256&&v.bytes===m.bytes&&v.records===m.records,'journal-binding');
 const directional=Object.fromEntries(policies.map(p=>[p,{long:{observations:0,closed:0,open:0},short:{observations:0,closed:0,open:0}}]));
 const seen=new Set();
 for(const o of observations){
  if(!directional[o.policy]?.[o.direction]||!COINS.includes(o.coin)||typeof o.id!=='string'||seen.has(o.id))throw Error('Invalid or duplicate observation');
  seen.add(o.id);directional[o.policy][o.direction].observations++;
 }
 for(const policy of policies){
  const p=portfolios[policy];
  if(!p||!Array.isArray(p.closed)||!Array.isArray(p.positions)||p.closed.length>500||p.positions.length>20)throw Error('Invalid portfolio evidence');
  require(verification?.closed_outcomes?.[policy]===p.closed.length,'closed-outcome-binding');
  for(const [key,rows] of [['closed',p.closed],['open',p.positions]])for(const row of rows){
   if(!directional[policy][row.direction]||!COINS.includes(row.coin))throw Error('Invalid portfolio direction');
   directional[policy][row.direction][key]++;
  }
 }
 return {schema:1,source_commit:sourceCommit,requested_seconds:seconds,elapsed_ms:elapsed,decision_ticks:ticks.length,healthy_ticks:healthy,healthy_fraction:ratio(healthy,ticks.length),market_freshness:Object.fromEntries(COINS.map(c=>[c,ratio(markets[c],ticks.length)])),max_decision_gap_ms:maxGap,received_messages:report.received_messages,journal_sha256:m?.sha256??null,directional,disconnected_after_enable:report.disconnected_after_enable===true,thresholds:{minimum_healthy_fraction:.9,maximum_decision_gap_ms:5000},capture_quality_pass:failures.length===0,failures:[...new Set(failures)],independent_strategy_validation:false,continuous_uptime_validated:false,no_exchange_orders:report.no_exchange_orders===true,limitations:'Bounded same-code replay and capture quality only. Zero setups or missing direction are valid observations, not strategy validation.'};
}
function load(path){if(statSync(path).size>8*1024*1024)throw Error('Oversized evidence report');return JSON.parse(readFileSync(path,'utf8'));}
if(process.argv[1]&&import.meta.url===pathToFileURL(resolve(process.argv[1])).href){
 try{const [report,verification,out,commit,seconds='360']=process.argv.slice(2);if(!report||!verification||!out)throw Error('Usage: node shadow_quality.mjs report.json verification.json quality.json SOURCE_SHA SECONDS');const result=assessCapture(load(report),load(verification),{seconds:Number(seconds),sourceCommit:commit});writeFileSync(out,JSON.stringify(result,null,2),{flag:'wx',mode:0o600});console.log(JSON.stringify(result));if(!result.capture_quality_pass)process.exitCode=1;}catch(e){console.error(e.message);process.exitCode=1;}
}
