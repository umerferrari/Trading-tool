// SPDX-License-Identifier: MIT
// Exchange perpetual order-price precision: maximum 5 significant figures,
// maximum 6 - szDecimals fractional digits; integer prices exempt.
// Mark/oracle/derived mids are not order ticks: preserve their source precision.
export function parsePrecision(meta,coins){
 if(!Array.isArray(meta?.universe)||meta.universe.length>10000)throw Error('Invalid market metadata');
 const out={};
 for(const coin of coins){
  const rows=meta.universe.filter(x=>x?.name===coin);
  if(rows.length!==1||!Number.isInteger(rows[0].szDecimals)||rows[0].szDecimals<0||rows[0].szDecimals>6)throw Error('Invalid precision for '+coin);
  out[coin]=6-rows[0].szDecimals;
 }
 return out;
}
export function quoteFormat(value,maxDecimals=null,orderPrice=false){
 if(!Number.isFinite(value)||value<=0)return '—';
 // Do not round a nonconforming exchange observation into a seemingly valid tick.
 if(orderPrice&&Number.isInteger(maxDecimals)&&maxDecimals>=0&&maxDecimals<=6&&!Number.isInteger(value)){
  const tick=Number(value.toFixed(maxDecimals));
  if(Math.abs(tick-value)<=Math.max(Number.EPSILON*value*4,1e-12)&&Number(value.toPrecision(5))===value)
   return value.toLocaleString('en-US',{maximumFractionDigits:maxDecimals,useGrouping:true});
 }
 return value.toLocaleString('en-US',{maximumSignificantDigits:15,useGrouping:true});
}
