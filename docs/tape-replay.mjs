// SPDX-License-Identifier: MIT
// Diagnostic replay of retained public trade records, not exchange-wide history or execution replay.
import {createMarket,ingest,COINS,priceQuotes} from './market.mjs';
import {ARCHIVE_LIMIT,MAX_RAW_CHARS} from './raw-tape-archive.mjs';
export function replayTape(archive,run){
 if(archive?.schema!==1||!Array.isArray(archive.records)||archive.records.length>ARCHIVE_LIMIT||archive.retained!==archive.records.length||!Number.isSafeInteger(archive.evicted)||archive.evicted<0||typeof run!=='string'||!run)throw Error('Invalid bounded archive');
 let state=createMarket(),connected=false,knownLoss=false,received=null,attempts=0,accepted=0,ignored=0,gaps=0,records=0,backwardClock=0;
 for(const row of archive.records){
  if(row?.run!==run)continue;records++;
  if(!Number.isSafeInteger(row.received)||row.received<0)throw Error('Invalid receipt timestamp');
  if(received!==null&&row.received<received){backwardClock++;knownLoss=true;}
  received=row.received;
  if(row.kind==='attempt'){state=createMarket();connected=false;knownLoss=false;attempts++;continue;}
  if(row.kind==='connected'){state=createMarket();connected=true;knownLoss=false;continue;}
  if(row.kind==='disconnected'){connected=false;gaps++;continue;}
  if(row.kind==='local-loss'){if(!Number.isSafeInteger(row.count)||row.count<=0)throw Error('Invalid loss marker');knownLoss=true;gaps++;continue;}
  if(row.kind!=='trades'||typeof row.raw!=='string'||row.raw.length>MAX_RAW_CHARS)throw Error('Invalid trade record');
  const msg=JSON.parse(row.raw);if(msg?.channel!=='trades'||!Array.isArray(msg.data))throw Error('Invalid trade message');
  if(!connected){ignored++;knownLoss=true;continue;}
  if(ingest(state,msg,row.received))accepted++;else ignored++;
 }
 if(!records)throw Error('Run not retained');
 if((archive.unpersistedLoss??0)>0||(archive.pending??0)>0)knownLoss=true;
 const trustworthy=connected&&!knownLoss;
 return {schema:1,run,records,attempts,accepted,ignored,gaps,backwardClock,connected,knownLoss,evicted:archive.evicted,
  markets:COINS.map(coin=>({coin,retained:(state.trades[coin]||[]).length,discarded:state.tradeCoverage[coin]?.discarded??0,fault:state.tradeFaults[coin]??null,last:trustworthy?priceQuotes(state,coin,received,true).last:null})),
  limitations:'Retained diagnostic replay only; no complete exchange coverage, execution, calibrated clock or current prices.'};
}
