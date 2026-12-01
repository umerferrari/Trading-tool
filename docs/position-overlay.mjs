// SPDX-License-Identifier: MIT
import {FEE} from './paper.mjs';
// Distinguish an actual committed simulated position from a hypothetical setup.
export function positionOverlay(position,setup){
 if(position){
  const {entry,cost,quantity}=position,risk=position.risk??.01,reward=position.reward??.02;
  if(![entry,cost,quantity,risk,reward].every(x=>Number.isFinite(x)&&x>0)||risk>=1)return null;
  return {kind:'position',entry,stop:cost*(1-risk)/(quantity*(1-FEE)),target:cost*(1+reward)/(quantity*(1-FEE))};
 }
 if(!setup?.quote||![setup.entry,setup.stop,setup.target].every(x=>Number.isFinite(x)&&x>0)||!(setup.stop<setup.entry&&setup.entry<setup.target))return null;
 return {kind:'watch',entry:setup.entry,stop:setup.stop,target:setup.target};
}
