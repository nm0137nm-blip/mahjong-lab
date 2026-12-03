// Independent public synthetic fixture; actual WASM and ONNX worker.
import {evaluateEvents,runSwap} from '../../src/practical/what-if.mjs?v=2';
import {validatedDecision} from '../../src/practical/match-policy.mjs?v=4';
export async function runSyntheticWhatif(client){
 const round={seat:0,events:[{type:'start_game',names:['A','B','C','D']},{type:'start_kyoku',bakaze:'S',kyoku:1,honba:0,kyotaku:0,oya:0,dora_marker:'7s',scores:[25000,15000,30000,30000],tehais:[['1m','2m','3m','4m','5m','6m','7m','8m','9m','1p','2p','3p','E'],Array(13).fill('?'),Array(13).fill('?'),Array(13).fill('?')]},{type:'tsumo',actor:0,pai:'5s'}]};
 const result=await evaluateEvents(client,round.events,0),coreLegal=[0,1,2,3,4,5,6,7,8,9,10,11,22,27,37];
 const chosen=coreLegal.find(i=>i!==result.best),evaluation=validatedDecision({coreLegal,op:{best:result.best,qLegal:result.q.map((q,i)=>result.legal[i]?q:null)},chosen});
 if(evaluation.status!=='ok')throw Error('synthetic baseline mask '+evaluation.status+' '+JSON.stringify(result.legal));
 return runSwap(client,round,{eventCount:3,seat:0,coreLegal,evaluation});
}
