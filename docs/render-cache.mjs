// SPDX-License-Identifier: MIT
// Only skip drawing when all actual drawing inputs are unchanged.
export function createRenderCache(){
 const previous=new Map();
 return {changed(id,inputs){const key=JSON.stringify(inputs);if(previous.get(id)===key)return false;previous.set(id,key);return true;},clear(){previous.clear();}};
}
