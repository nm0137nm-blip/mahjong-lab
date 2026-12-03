// Product development: no formal metrics until a separate audited rule gate.
export const MODES=Object.freeze(['real','coach','free']);
export const FORMAL_RULE_GATE=false;
export function matchPolicy({mode,length,preHint=false,postReview=false}) {
 if(!MODES.includes(mode)||![1,2].includes(length))throw Error('invalid match profile');
 return Object.freeze({mode,length:mode==='free'?length:2,preHint:mode==='coach'&&preHint===true,postReview:mode==='coach'&&postReview===true,importanceWarning:false,ruleCertified:FORMAL_RULE_GATE,formalEligible:false});
}
// 46-action model categories only. Grouped red/call/kan/reach details are not
// independently evaluated by this head. Unknown V stays null.
export function validatedDecision({coreLegal,op,chosen}) {
 if(!Array.isArray(coreLegal)||coreLegal.some(i=>!Number.isInteger(i)||i<0||i>=46)||new Set(coreLegal).size!==coreLegal.length||!coreLegal.includes(chosen))return {status:'invalid-core-choice',q:null,v:null};
 if(!op||!Array.isArray(op.qLegal)||op.qLegal.length!==46)return {status:'not-evaluated',q:null,v:null};
 const mask=Array.from({length:46},(_,i)=>coreLegal.includes(i));
 if(op.qLegal.some((q,i)=>mask[i]?!Number.isFinite(q):q!==null))return {status:'mask-or-q-mismatch',q:null,v:null};
 const ordered=coreLegal.slice().sort((a,b)=>op.qLegal[b]-op.qLegal[a]||a-b);
 if(!coreLegal.includes(op.best)||op.qLegal[op.best]!==op.qLegal[ordered[0]])return {status:'invalid-recommendation',q:null,v:null};
 const chosenQ=op.qLegal[chosen],bestQ=op.qLegal[op.best];
 return {status:'ok',mask,q:op.qLegal.slice(),v:null,chosen,recommended:op.best,gap:bestQ-chosenQ,rank:1+coreLegal.filter(i=>op.qLegal[i]>chosenQ).length};
}

export const VERSIONS=Object.freeze({app:'practical-dev-4',rules:'tenhou-target-4p-red-v1-unverified',reward:'S42-rank-6-4-2-0-GRP',modelSha256:'30381bf21389e2d25d3edf48fed11bf772336ef3daeee67d1bdae7fb9dd30cb4',encoder:'libriichi-v4-preview-25b01ddb',encoderSha256:null});
export function rankActions(v){if(v?.status!=='ok')return [];return v.q.flatMap((q,index)=>Number.isFinite(q)?[{index,q,gap:v.q[v.recommended]-q,rank:1+v.q.filter(a=>Number.isFinite(a)&&a>q).length}]:[]).sort((a,b)=>a.rank-b.rank||a.index-b.index);}
export function priorityDecisions(rows){const seen=new Set();return rows.filter(x=>x.evaluation?.status==='ok'&&x.coreLegal.length>1).sort((a,b)=>b.evaluation.gap-a.evaluation.gap||a.sequence-b.sequence).filter(x=>{const k=x.round+':'+x.eventCount;if(seen.has(k))return false;seen.add(k);return true;}).slice(0,5);}
export function summarize(rows){const byType={};let valid=0;for(const row of rows){const v=byType[row.type]??={total:0,valid:0,sum:0,agree:0,mean:null};v.total++;if(row.evaluation?.status!=='ok'||row.coreLegal.length<2)continue;valid++;v.valid++;v.sum+=row.evaluation.gap;v.agree+=Number(row.evaluation.chosen===row.evaluation.recommended);v.mean=v.sum/v.valid;}return {total:rows.length,valid,byType};}

export function upsertHistory(history,row){return [...history.filter(x=>x.id!==row.id),row].slice(-500);}
export function referenceCohorts(history){const groups=new Map();for(const row of history){if(!row?.versions||!MODES.includes(row.mode)||![1,2].includes(row.length))continue;const key=JSON.stringify([row.mode,row.length,row.versions]);if(!groups.has(key))groups.set(key,{mode:row.mode,length:row.length,versions:row.versions,matches:0,byType:{}});const g=groups.get(key);g.matches++;for(const [type,v] of Object.entries(row.summary?.byType||{})){const a=g.byType[type]??={valid:0,total:0,sum:0,agree:0};for(const k of ['valid','total','sum','agree'])a[k]+=v[k];}}return [...groups.values()];}

// Explicit viewpoint-only review projection; no raw game model or duplicated event prefix.
const fields=(obj,keys)=>Object.fromEntries(keys.filter(k=>obj?.[k]!==undefined).map(k=>[k,obj[k]]));
export function reviewSnapshot(entry){
 const s=entry.scene;if(!s)return null;
 const scene={...fields(s,['snapshotVersion','round','mode','ownWind','ownSeat','honba','kyotaku','hand','drawn','selfMelds','dora','remaining','ownDiscards','activeSeat','latestDiscard','initialOrder','pendingReach']),
 rivers:(s.rivers||[]).map(r=>({...fields(r,['name','wind','tiles','melds','riichi']),discards:(r.discards||[]).map(d=>fields(d,['tile','tsumogiri','riichi','called']))})),
 scores:(s.scores||[]).map(r=>fields(r,['name','wind','points','rank']))};
 const candidates=(entry.candidates||[]).filter(v=>Number.isFinite(v.shanten)&&Number.isFinite(v.ukeire)).map(v=>({...fields(v,['p','shanten','ukeire','handTiles','melds']),usefulDetails:(v.usefulDetails||[]).map(d=>fields(d,['p','count']))}));
 return JSON.parse(JSON.stringify({...fields(entry,['round','type','discard','choiceLabel','shanten','ukeire','riichi']),scene,candidates}));
}
export function archiveRows(log){
 if(!log?.complete||log.synthetic||!Array.isArray(log.decisions)||!log.versions)return [];
 return log.decisions.filter(d=>d.review?.scene).map(d=>({...d.review,practical:d,archiveLog:log}));
}
