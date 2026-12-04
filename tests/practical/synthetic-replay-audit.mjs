// Development-only audit of generated browser matches. No actual user logs or research/QA.
import {evaluateEvents} from '../../src/practical/what-if.mjs?v=3';
import {validatedDecision,decisionContext} from '../../src/practical/match-policy.mjs?v=5';
export async function auditSyntheticMatch(client,log){
 if(!log?.complete||!log.synthetic||!Array.isArray(log.rounds)||!Array.isArray(log.decisions))throw Error('synthetic terminal match required');
 const out={total:log.decisions.length,checked:0,failed:0,leaks:0,maxQError:0,legalQ:0,contexts:{},available:Array(46).fill(0),chosen:Array(46).fill(0),failures:[]};
 const fail=(d,why)=>{out.failed++;if(out.failures.length<30)out.failures.push({sequence:d.sequence,round:d.round,eventCount:d.eventCount,why:String(why).slice(0,180)});};
 for(const d of log.decisions){
  const context=decisionContext(d);out.contexts[context]=(out.contexts[context]||0)+1;
  for(const i of d.coreLegal||[])if(Number.isInteger(i)&&i>=0&&i<46)out.available[i]++;
  if(Number.isInteger(d.chosen)&&d.chosen>=0&&d.chosen<46)out.chosen[d.chosen]++;
  try{
   const round=log.rounds[d.round],events=round?.events?.slice(0,d.eventCount);
   if(!events?.length||round.seat!==d.seat||!Number.isInteger(d.eventCount)||d.eventCount!==events.length)throw Error('invalid event prefix');
   for(const ev of events){
    if(ev.type==='start_kyoku'&&(!Array.isArray(ev.tehais)||ev.tehais.length!==4||ev.tehais.some((h,i)=>!Array.isArray(h)||h.length!==13||h.some(p=>i===d.seat?p==='?':p!=='?')))){out.leaks++;throw Error('private initial hand contract');}
    if(ev.type==='tsumo'&&ev.actor!==d.seat&&ev.pai!=='?'){out.leaks++;throw Error('private draw contract');}
   }
   if(d.evaluation?.status!=='ok')throw Error('original evaluation '+d.evaluation?.status);
   const result=await evaluateEvents(client,events,d.seat);
   if(!Array.isArray(result.legal)||result.legal.length!==46||result.legal.some(x=>x!==0&&x!==1&&x!==true&&x!==false))throw Error('replayed mask malformed');
   const checked=validatedDecision({coreLegal:d.coreLegal,chosen:d.chosen,op:{best:result.best,qLegal:result.q.map((q,i)=>result.legal[i]?q:null)}});
   if(checked.status!=='ok')throw Error(checked.status);
   const original=d.evaluation;
   if(JSON.stringify(checked.mask)!==JSON.stringify(original.mask))throw Error('original mask differs');
   for(const i of d.coreLegal){if(!Number.isFinite(original.q[i]))throw Error('original Q invalid');const error=Math.abs(checked.q[i]-original.q[i]);out.maxQError=Math.max(out.maxQError,error);out.legalQ++;if(error>1e-4)throw Error('Q replay parity exceeded');}
   if(checked.recommended!==original.recommended&&Math.abs(original.q[checked.recommended]-original.q[original.recommended])>1e-4)throw Error('best action differs outside tie tolerance');
   out.checked++;
  }catch(e){fail(d,e?.message||e);}
 }
 return out;
}
