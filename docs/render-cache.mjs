// SPDX-License-Identifier: MIT
// Only skip drawing when all actual drawing inputs are unchanged.
export function createRenderCache(){
 const previous=new Map(),counts=new Map();
 return {changed(id,inputs){const key=JSON.stringify(inputs),n=counts.get(id)||{draws:0,skips:0};counts.set(id,n);if(previous.get(id)===key){n.skips++;return false;}previous.set(id,key);n.draws++;return true;},clear(){previous.clear();},stats(){return Object.fromEntries([...counts].map(([id,n])=>[id,{...n}]));}};
}
