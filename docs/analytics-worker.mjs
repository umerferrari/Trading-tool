// SPDX-License-Identifier: MIT
import {researchSnapshot} from './analytics.mjs';
self.onmessage=({data})=>{const {id,state,now,notional}=data;try{self.postMessage({id,snapshot:researchSnapshot(state,now,notional)});}catch{self.postMessage({id,error:true});}};
