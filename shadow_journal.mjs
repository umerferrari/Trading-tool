// SPDX-License-Identifier: MIT
// Bounded append-only decision input evidence. No auth, orders or claimed provenance.
import {createHash} from 'node:crypto';
import {openSync,writeSync,fsyncSync,closeSync,readFileSync,statSync} from 'node:fs';
export const LIMIT_BYTES=48*1024*1024, LIMIT_RECORDS=120000;
export class ShadowJournal{
 constructor(path,{maxBytes=LIMIT_BYTES,maxRecords=LIMIT_RECORDS}={}){
  if(!Number.isSafeInteger(maxBytes)||maxBytes<1024||maxBytes>LIMIT_BYTES||!Number.isSafeInteger(maxRecords)||maxRecords<2||maxRecords>LIMIT_RECORDS)throw Error('Invalid evidence limits');
  this.fd=openSync(path,'wx',0o600);this.bytes=0;this.count=0;this.maxBytes=maxBytes;this.maxRecords=maxRecords;this.hash=createHash('sha256');this.closed=false;
 }
 append(record){
  if(this.closed)throw Error('Evidence journal closed');
  if(!record||typeof record!=='object'||Array.isArray(record)||Object.hasOwn(record,'seq'))throw Error('Invalid journal event');
  const buf=Buffer.from(JSON.stringify({seq:this.count,...record})+'\n');
  if(this.bytes+buf.length>this.maxBytes||this.count>=this.maxRecords)throw Error('Evidence limit exceeded; incomplete capture');
  for(let n=0;n<buf.length;){const written=writeSync(this.fd,buf,n,buf.length-n);if(written<=0)throw Error('Journal write failed');n+=written;}
  this.hash.update(buf);this.bytes+=buf.length;this.count++;
 }
 finish(){
  if(this.closed)throw Error('Evidence journal closed');
  try{fsyncSync(this.fd);}finally{closeSync(this.fd);this.closed=true;}
  return {schema:1,sha256:this.hash.digest('hex'),bytes:this.bytes,records:this.count};
 }
 abort(){if(!this.closed){try{closeSync(this.fd);}finally{this.closed=true;}}}
}
export function readJournal(path,metadata){
 if(metadata?.schema!==1||!Number.isSafeInteger(metadata.bytes)||metadata.bytes<1||metadata.bytes>LIMIT_BYTES||!Number.isSafeInteger(metadata.records)||metadata.records<2||metadata.records>LIMIT_RECORDS||typeof metadata.sha256!=='string'||!/^[a-f0-9]{64}$/.test(metadata.sha256))throw Error('Invalid evidence manifest');
 if(statSync(path).size!==metadata.bytes)throw Error('Evidence size mismatch');
 const raw=readFileSync(path);if(raw.length!==metadata.bytes||createHash('sha256').update(raw).digest('hex')!==metadata.sha256)throw Error('Evidence digest mismatch');
 const lines=raw.toString('utf8').split('\n');if(lines.pop()!==''||lines.length!==metadata.records)throw Error('Evidence record count mismatch');
 return lines.map((line,i)=>{const row=JSON.parse(line);if(row?.seq!==i)throw Error('Evidence sequence mismatch');return row;});
}
