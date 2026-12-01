// SPDX-License-Identifier: MIT
// Bounded local CSV comparison against exact closed Hyperliquid candles. No order path.
const COINS=['BTC','ETH','SOL','HYPE','AVAX'],STEPS={'1m':60000,'5m':300000,'15m':900000,'1h':3600000,'4h':14400000,'1d':86400000};
function csv(text){
 if(typeof text!=='string'||text.length>1000000)throw Error('CSV exceeds 1 MB');
 text=text.replace(/^\uFEFF/,'');let rows=[],row=[],field='',quoted=false,closed=false;
 const fieldEnd=()=>{row.push(field);field='';closed=false;};
 const rowEnd=()=>{fieldEnd();if(row.some(x=>x.trim()!==''))rows.push(row);row=[];if(rows.length>501)throw Error('At most 500 reference rows');};
 for(let i=0;i<text.length;i++){const c=text[i];if(quoted){if(c==='"'){if(text[i+1]==='"'){field+='"';i++;}else{quoted=false;closed=true;}}else field+=c;continue;}
  if(c==='"'){if(field||closed)throw Error('Malformed CSV quote');quoted=true;}
  else if(c===',')fieldEnd();else if(c==='\n'||c==='\r'){if(c==='\r'&&text[i+1]==='\n')i++;rowEnd();}
  else{if(closed)throw Error('Malformed CSV field');field+=c;}
 }
 if(quoted)throw Error('Unclosed CSV quote');if(field||row.length||closed)rowEnd();return rows;
}
export function utcMs(value){const x=String(value).trim();if(/^\d{10}$/.test(x))return Number(x)*1000;if(/^\d{13}$/.test(x))return Number(x);
 const m=x.match(/^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})(?::(\d{2})(?:\.(\d{1,3}))?)?(Z|[+-]\d{2}:\d{2})$/);
 if(!m)throw Error('Explicit timezone or Unix timestamp required');
 const [,Y,M,D,H,Min,S='0',ms='0',zone]=m,y=+Y,mo=+M,d=+D,h=+H,min=+Min,sec=+S,milli=Number(ms.padEnd(3,'0')),local=Date.UTC(y,mo-1,d,h,min,sec,milli),date=new Date(local);
 if(y<1970||date.getUTCFullYear()!==y||date.getUTCMonth()!==mo-1||date.getUTCDate()!==d||h>23||min>59||sec>59)throw Error('Invalid calendar time');
 let offset=0;if(zone!=='Z'){const a=Number(zone.slice(1,3)),b=Number(zone.slice(4));if(a>23||b>59)throw Error('Invalid timezone offset');offset=(zone[0]==='+'?1:-1)*(a*60+b)*60000;}
 return local-offset;
}
function decimal(value){const x=String(value).trim();if(!/^\d{1,20}(?:\.\d{1,18})?$/.test(x))throw Error('Invalid decimal close');const [a,b='']=x.split('.'),whole=a.replace(/^0+(?=\d)/,''),fraction=b.replace(/0+$/,'');const text=whole+(fraction?'.'+fraction:''),n=Number(text);if(!Number.isFinite(n)||n<=0||n>1e12)throw Error('Invalid reference close');return {text,n};}
export function parseReferenceCsv(text,symbol,interval,now=Date.now()){
 const coin=COINS.find(c=>symbol==='HYPERLIQUID:'+c+'USDC.P'),step=STEPS[interval];if(!coin||!step||!Number.isSafeInteger(now))throw Error('Exact Hyperliquid perpetual symbol and supported interval required');
 const [head,...rows]=csv(text);if(!head||!rows.length)throw Error('CSV requires time and close columns');
 const names=head.map(x=>x.trim().toLowerCase());if(new Set(names).size!==names.length||!names.includes('time')||!names.includes('close'))throw Error('CSV requires unique time and close columns');
 const ti=names.indexOf('time'),pi=names.indexOf('close'),seen=new Set(),ref=[];
 for(const row of rows){if(row.length!==head.length)throw Error('Malformed CSV row');const t=utcMs(row[ti]),p=decimal(row[pi]);if(!Number.isSafeInteger(t)||t<=0||t%step||t+step>now||seen.has(t))throw Error('Duplicate, open or misaligned reference candle');seen.add(t);ref.push({t,close:p.text});}
 ref.sort((a,b)=>a.t-b.t);const start=ref[0].t,end=ref.at(-1).t+step,count=(end-start)/step;if(count>500)throw Error('At most 500 interval span');
 return {symbol,coin,interval,step,start,end,count,ref};
}
export function compareReference(input,rows){
 if(!Array.isArray(rows)||rows.length>500)throw Error('Invalid exchange response');const prices=new Map();
 for(const r of rows){if(r?.s!==input.coin||r.i!==input.interval||!Number.isSafeInteger(r.t)||r.t%input.step||r.T!==r.t+input.step-1)throw Error('Wrong exchange candle identity');if(r.t<input.start||r.t>=input.end)continue;if(prices.has(r.t))throw Error('Duplicate exchange candle');const p=decimal(r.c);prices.set(r.t,p);}
 if(prices.size!==input.count)throw Error('Incomplete exchange comparison window');for(let t=input.start;t<input.end;t+=input.step)if(!prices.has(t))throw Error('Missing exchange candle');
 const compared=input.ref.map(r=>{const a=prices.get(r.t),p=decimal(r.close),exact=p.text===a.text;return {open_utc:new Date(r.t).toISOString(),reference_close:p.text,exchange_close:a.text,exact_match:exact,difference_bps:(p.n/a.n-1)*10000};});const exact=compared.filter(x=>x.exact_match).length;
 return {schema:1,symbol:input.symbol,interval:input.interval,reference_source:'Operator-supplied CSV; provenance not independently authenticated',compared:compared.length,exact_matches:exact,different:compared.length-exact,max_abs_difference_bps:Math.max(...compared.map(x=>Math.abs(x.difference_bps))),rows:compared,limitations:'Closed-candle comparison only, not simultaneous last-trade parity. Bps are floating-point estimates; exact match uses canonical decimal text. No market price is modified.'};
}
