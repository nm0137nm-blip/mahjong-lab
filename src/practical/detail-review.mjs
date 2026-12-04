// Exact conditional action heads, not an approximation or additive Q decomposition.
import {actionForDiscard} from '../mortal/s42-analytics.mjs?v=2561';
import {validatedDecision} from './match-policy.mjs?v=7';
import {evaluateEvents} from './what-if.mjs?v=5';
export function detailPlans(round,row){
 if(row?.evaluation?.status!=='ok'||row.legalChoices?.phase!=='turn'||!Number.isInteger(row.eventCount)||row.eventCount<3)return [];
 const prefix=round?.events?.slice(0,row.eventCount),seat=row.seat;
 if(!prefix||prefix.length!==row.eventCount||round.seat!==seat||!Number.isInteger(seat)||seat<0||seat>3)return [];
 const start=prefix[1],last=prefix.at(-1);
 if(prefix[0]?.type!=='start_game'||start?.type!=='start_kyoku'||last?.actor!==seat||last.type!=='tsumo')return [];
 if(!Array.isArray(start.tehais)||start.tehais.length!==4||start.tehais.some((h,i)=>!Array.isArray(h)||h.length!==13||h.some(t=>i===seat?t==='?':t!=='?')))return [];
 if(prefix.some(e=>e.type==='tsumo'&&e.actor!==seat&&e.pai!=='?'))return [];
 const plans=[];
 function add(kind,group,payloads,indexFor,events,kan){
  const options={};for(const p of payloads){const i=indexFor(p);if(!Number.isInteger(i)||i<0||i>36)return; (options[i]??=[]).push(p);}
  const legal=Object.keys(options).map(Number).sort((a,b)=>a-b);if(!legal.length)return;
  const chosen=row.chosen===group?indexFor(row.chosenDetail||''):null;
  if(row.chosen===group&&(!legal.includes(chosen)||!options[chosen].includes(row.chosenDetail)))return;
  plans.push({kind,group,options,legal,chosen,events,kan,seat});
 }
 if(row.coreLegal.includes(37))add('reach',37,row.legalChoices.riichiDiscards||[],p=>actionForDiscard(p),[...prefix,{type:'reach',actor:seat}],false);
 if(row.coreLegal.includes(42)&&Array.isArray(row.legalChoices.kan)&&row.legalChoices.kan.length>1)add('kan',42,row.legalChoices.kan,p=>actionForDiscard(p[0]+(p[1]||'').replace('0','5')),prefix,true);
 return plans;
}
const opFrom=r=>({best:r.best,qLegal:r.q.map((v,i)=>r.legal[i]?v:null)});
export async function runDetailReview(client,round,row,kind){
 const plan=detailPlans(round,row).find(p=>p.kind===kind);
 if(!plan)throw Error('合法な詳細評価対象ではありません');
 if(plan.kan&&!client.encoderKanSupported)throw Error('複数カン用エンコーダ未導入');
 const before=await evaluateEvents(client,round.events.slice(0,row.eventCount),row.seat);
 const b=validatedDecision({coreLegal:row.coreLegal,op:opFrom(before),chosen:row.chosen});
 if(b.status!=='ok'||!row.coreLegal.every(i=>Number.isFinite(row.evaluation.q[i])&&Math.abs(b.q[i]-row.evaluation.q[i])<=1e-4))throw Error('元のQまたは合法マスク再現不一致');
 const raw=await evaluateEvents(client,plan.events,plan.seat,{kan:plan.kan});
 const d=validatedDecision({coreLegal:plan.legal,op:opFrom(raw),chosen:plan.chosen??raw.best});
 if(d.status!=='ok')throw Error('詳細合法マスクまたはQ不一致: '+d.status);
 return {...d,kind,options:plan.options,chosen:plan.chosen,gap:plan.chosen===null?null:d.gap,rank:plan.chosen===null?null:d.rank};
}
