// SPDX-License-Identifier: MIT
import {positionThresholds} from './paper.mjs';
// Distinguish committed simulated positions from hypothetical levels.
export function positionOverlay(position,setup){
 if(position){const levels=positionThresholds(position);if(!levels)return null;return {kind:'position',direction:position.direction??'long',entry:position.entry,...levels};}
 const direction=setup?.direction??'long';if(!setup?.quote||!['long','short'].includes(direction)||![setup.entry,setup.stop,setup.target].every(x=>Number.isFinite(x)&&x>0))return null;
 if(direction==='short'?!(setup.target<setup.entry&&setup.entry<setup.stop):!(setup.stop<setup.entry&&setup.entry<setup.target))return null;
 return {kind:'watch',direction,entry:setup.entry,stop:setup.stop,target:setup.target};
}
