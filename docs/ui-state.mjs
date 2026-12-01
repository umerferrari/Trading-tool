// SPDX-License-Identifier: MIT
export const STATES=['loading','ready','empty','unavailable','stale','blocked','error'];
export function setStatus(node,state,message){if(!STATES.includes(state)||typeof message!=='string')throw Error('Invalid presentation state');if(node.dataset.state!==state)node.dataset.state=state;if(node.textContent!==message)node.textContent=message;return node;}
export function feedState(connected,live,selectedLive,valid,fault){return connected&&fault?'blocked':!connected?'unavailable':!selectedLive||!valid?'stale':'ready';}
export function inferenceState(status){return status.startsWith('IMPORTED')?'ready':status.startsWith('EXPIRED')||status.startsWith('CLOCK')?'stale':status.startsWith('Invalid')?'error':'empty';}
