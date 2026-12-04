// Independent public synthetic fixture; actual WASM and ONNX worker.
import {evaluateEvents,runSwap} from '../../src/practical/what-if.mjs?v=5';
import {validatedDecision} from '../../src/practical/match-policy.mjs?v=7';
export async function runSyntheticWhatif(client){
 const round={seat:0,events:[{type:'start_game',names:['A','B','C','D']},{type:'start_kyoku',bakaze:'S',kyoku:1,honba:0,kyotaku:0,oya:0,dora_marker:'7s',scores:[25000,15000,30000,30000],tehais:[['1m','2m','3m','4m','5m','6m','7m','8m','9m','1p','2p','3p','E'],Array(13).fill('?'),Array(13).fill('?'),Array(13).fill('?')]},{type:'tsumo',actor:0,pai:'5s'}]};
 const result=await evaluateEvents(client,round.events,0),coreLegal=[0,1,2,3,4,5,6,7,8,9,10,11,22,27,37];
 const chosen=coreLegal.find(i=>i!==result.best),evaluation=validatedDecision({coreLegal,op:{best:result.best,qLegal:result.q.map((q,i)=>result.legal[i]?q:null)},chosen});
 if(evaluation.status!=='ok')throw Error('synthetic baseline mask '+evaluation.status+' '+JSON.stringify(result.legal));
 return runSwap(client,round,{eventCount:3,seat:0,coreLegal,evaluation});
}

export async function runSyntheticKan(client){
 if(!client.encoderKanSupported)return {supported:false};
 const events=[{type:'start_game',names:['A','B','C','D']},{type:'start_kyoku',bakaze:'E',kyoku:1,honba:0,kyotaku:0,oya:0,dora_marker:'9s',scores:[25000,25000,25000,25000],tehais:[['1m','1m','1m','1m','2p','2p','2p','2p','3s','4s','5s','E','E'],Array(13).fill('?'),Array(13).fill('?'),Array(13).fill('?')]},{type:'tsumo',actor:0,pai:'6s'}];
 const normal=await evaluateEvents(client,events,0),detail=await evaluateEvents(client,events,0,{kan:true});
 const {turnOptions,resolveNativeAction}=await import('../../src/mortal/mortal-cpu.mjs?v=practical-reach2');
 const options=turnOptions(['m1','p2','s3','s4','s5','s6_','z1'],[],['m1111','p2222'],false,false);
 // Exercise native branch explicitly. Do not change the reported model recommendation.
 const selected=await resolveNativeAction(options,{...normal,best:42},{evaluateDetail:async kind=>{if(kind!=='kan')throw Error('wrong detail');return detail;}});
 const q=detail.q.map((v,i)=>detail.legal[i]?v:null),legal=detail.legal.flatMap((v,i)=>v?[i]:[]);
 if(JSON.stringify(legal)!=='[0,10]'||!legal.every(i=>Number.isFinite(q[i]))||!legal.includes(detail.best))throw Error('invalid native kan result');
 const coreLegal=[0,10,20,21,22,23,27,42],evaluation=validatedDecision({coreLegal,op:{best:normal.best,qLegal:normal.q.map((v,i)=>normal.legal[i]?v:null)},chosen:42});
 const {runDetailReview}=await import('../../src/practical/detail-review.mjs?v=4');
 const human=await runDetailReview(client,{seat:0,events},{eventCount:3,seat:0,coreLegal,chosen:42,chosenDetail:'m1111',legalChoices:{phase:'turn',riichiDiscards:[],kan:['m1111','p2222']},evaluation},'kan');
 return {supported:true,normalBest:normal.best,detailBest:detail.best,detailLegal:legal,detailQ:legal.map(i=>q[i]),payload:selected.payload,human:{status:human.status,chosen:human.chosen,recommended:human.recommended,gap:human.gap}};
}

export async function runSyntheticReach(client){
 const round={seat:0,events:[{type:'start_game',names:['A','B','C','D']},{type:'start_kyoku',bakaze:'E',kyoku:1,honba:0,kyotaku:0,oya:0,dora_marker:'7s',scores:[25000,25000,25000,25000],tehais:[['1m','2m','3m','4m','5m','6m','7m','8m','9m','1p','2p','3p','E'],Array(13).fill('?'),Array(13).fill('?'),Array(13).fill('?')]},{type:'tsumo',actor:0,pai:'5s'}]};
 const raw=await evaluateEvents(client,round.events,0),coreLegal=[0,1,2,3,4,5,6,7,8,9,10,11,22,27,37];
 const evaluation=validatedDecision({coreLegal,op:{best:raw.best,qLegal:raw.q.map((q,i)=>raw.legal[i]?q:null)},chosen:37});
 const {runDetailReview}=await import('../../src/practical/detail-review.mjs?v=4');
 const d=await runDetailReview(client,round,{eventCount:3,seat:0,coreLegal,chosen:37,chosenDetail:'s5_',legalChoices:{phase:'turn',riichiDiscards:['s5_','z1'],kan:[]},evaluation},'reach');
 return {status:d.status,legal:d.mask.flatMap((v,i)=>v?[i]:[]),chosen:d.chosen,recommended:d.recommended,gap:d.gap};
}

export async function runSyntheticNondealerSwap(client){
 const hand=['1m','2m','3m','4m','5m','6m','7m','8m','9m','1p','2p','3p','E'];
 const round={seat:2,events:[{type:'start_game',names:['A','B','C','D']},{type:'start_kyoku',bakaze:'S',kyoku:1,honba:0,kyotaku:0,oya:0,dora_marker:'7s',scores:[15000,30000,25000,30000],tehais:Array.from({length:4},(_,i)=>i===2?hand:Array(13).fill('?'))},{type:'tsumo',actor:0,pai:'?'},{type:'dahai',actor:0,pai:'9p',tsumogiri:true},{type:'tsumo',actor:1,pai:'?'},{type:'dahai',actor:1,pai:'8p',tsumogiri:false},{type:'tsumo',actor:2,pai:'5s'}]};
 const raw=await evaluateEvents(client,round.events,2),coreLegal=[0,1,2,3,4,5,6,7,8,9,10,11,22,27,37],chosen=coreLegal.find(i=>i!==raw.best);
 const evaluation=validatedDecision({coreLegal,op:{best:raw.best,qLegal:raw.q.map((v,i)=>raw.legal[i]?v:null)},chosen});
 if(evaluation.status!=='ok')throw Error('nondealer initial mask '+evaluation.status);
 return runSwap(client,round,{eventCount:7,seat:2,coreLegal,evaluation});
}
