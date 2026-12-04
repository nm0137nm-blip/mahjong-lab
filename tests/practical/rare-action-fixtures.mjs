// Independently constructed, non-user synthetic rare action situations.
// Expected legal categories are enumerated from tile/rule facts, not model output.
import {evaluateEvents} from '../../src/practical/what-if.mjs?v=4';
import {validatedDecision} from '../../src/practical/match-policy.mjs?v=7';
import {turnOptions,reactionOptions,resolveAction} from '../../src/mortal/mortal-cpu.mjs?v=practical-reach2';
const baseHand=['1m','2m','3m','4m','5m','6m','7m','8m','9m','1p','2p','3p','E'];
const discards=['m1','m2','m3','m4','m5','m6','m7','m8','m9','p1','p2','p3','z1','z1_'];
const make=(seat,hand,extra)=>[{type:'start_game',names:['A','B','C','D']},{type:'start_kyoku',bakaze:'E',kyoku:1,honba:0,kyotaku:0,oya:0,dora_marker:'8p',scores:[25000,25000,25000,25000],tehais:Array.from({length:4},(_,i)=>i===seat?hand:Array(13).fill('?'))},...extra];
export async function runRareActionFixtures(client){
 const cases=[
  {name:'dealer-tsumo-ittsu',seat:0,events:make(0,baseHand,[{type:'tsumo',actor:0,pai:'E'}]),options:turnOptions(discards,discards,[],true,false),choices:[43,37]},
  {name:'nondealer-ron-ittsu',seat:1,events:make(1,baseHand,[{type:'tsumo',actor:0,pai:'?'},{type:'dahai',actor:0,pai:'E',tsumogiri:false}]),options:reactionOptions([],true),choices:[43,45]},
  {name:'nine-terminals-abort',seat:0,events:make(0,['1m','9m','1p','9p','1s','9s','E','S','W','N','P','F','2m'],[{type:'tsumo',actor:0,pai:'3m'}]),options:turnOptions(['m1','m9','p1','p9','s1','s9','z1','z2','z3','z4','z5','z6','m2','m3_'],[],[],false,true),choices:[44,2]}
 ];
 const results=[];
 for(const c of cases){
  const raw=await evaluateEvents(client,c.events,c.seat),legal=[...c.options.keys()].sort((a,b)=>a-b);
  const got=raw.legal.flatMap((x,i)=>x?[i]:[]);
  if(JSON.stringify(legal)!==JSON.stringify(got))throw Error(c.name+': expected '+JSON.stringify(legal)+' actual '+JSON.stringify(got));
  const qLegal=raw.q.map((q,i)=>raw.legal[i]?q:null),rows=[];
  const cpu=resolveAction(c.options,raw);
  for(const chosen of c.choices){const d=validatedDecision({coreLegal:legal,chosen,op:{best:raw.best,qLegal}});if(d.status!=='ok')throw Error(c.name+' '+d.status);rows.push({chosen,rank:d.rank,gap:d.gap});}
  results.push({name:c.name,legal,best:raw.best,cpu:cpu.action,rows});
 }
 return results;
}
