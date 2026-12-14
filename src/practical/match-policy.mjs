import {analyzeAction,aggregateDecisions,combineAggregates} from '../mortal/s42-analytics.mjs?v=2561';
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
 if(mask.some((legal,i)=>legal?!Number.isFinite(op.qLegal[i]):op.qLegal[i]!==null))return {status:'mask-or-q-mismatch',q:null,v:null};
 const ordered=coreLegal.slice().sort((a,b)=>op.qLegal[b]-op.qLegal[a]||a-b);
 if(!coreLegal.includes(op.best)||op.qLegal[op.best]!==op.qLegal[ordered[0]])return {status:'invalid-recommendation',q:null,v:null};
 const chosenQ=op.qLegal[chosen],bestQ=op.qLegal[op.best];
 return {status:'ok',mask,q:op.qLegal.slice(),v:null,chosen,recommended:op.best,gap:bestQ-chosenQ,rank:1+coreLegal.filter(i=>op.qLegal[i]>chosenQ).length};
}

export const VERSIONS=Object.freeze({app:'practical-dev-6',rules:'tenhou-target-4p-red-v1-unverified',reward:'S42-rank-6-4-2-0-GRP',modelSha256:'30381bf21389e2d25d3edf48fed11bf772336ef3daeee67d1bdae7fb9dd30cb4',encoder:'libriichi-v4-native-0cff2b5',encoderSha256:null});
export function rankActions(v){if(v?.status!=='ok')return [];return v.q.flatMap((q,index)=>Number.isFinite(q)?[{index,q,gap:v.q[v.recommended]-q,rank:1+v.q.filter(a=>Number.isFinite(a)&&a>q).length}]:[]).sort((a,b)=>a.rank-b.rank||a.index-b.index);}
export function priorityDecisions(rows){
 const seen=new Set(),contexts=new Set(),first=[],rest=[];
 const sorted=rows.filter(x=>x.evaluation?.status==='ok'&&x.coreLegal.length>1).sort((a,b)=>b.evaluation.gap-a.evaluation.gap||a.sequence-b.sequence);
 for(const x of sorted){const key=x.round+':'+x.eventCount;if(seen.has(key))continue;seen.add(key);const type=decisionContext(x);if(!contexts.has(type)){contexts.add(type);first.push(x);}else rest.push(x);}
 return [...first,...rest].slice(0,5);
}
// Descriptive raw-Q bins only. They are not calibrated severity thresholds.
export const GAP_BINS=Object.freeze(['0','(0,0.1]','(0.1,0.5]','(0.5,1]','(1,2]','(2,5]','>5']);
const emptyStats=()=>({total:0,valid:0,forced:0,missing:0,sum:0,agree:0,mean:null,bins:Array(7).fill(0)});
const gapBin=x=>x===0?0:x<=0.1?1:x<=0.5?2:x<=1?3:x<=2?4:x<=5?5:6;
export function decisionContext(row){
 const legal=row.coreLegal||[];
 if(row.type==='call')return legal.includes(43)?'ron-option':'call-option';
 const flags=[[37,'reach'],[42,'kan'],[43,'win'],[44,'abort']].filter(([i])=>legal.includes(i)).map(([,name])=>name);
 return flags.length?flags.join('+')+'-option':'discard-only';
}
function addStats(v,row){
 v.total++;
 const e=row.evaluation;
 if(row.coreLegal.length===1){v.forced++;return;}
 if(e?.status!=='ok'||!Number.isFinite(e.gap)||e.gap<0||row.coreLegal.length<2){v.missing++;return;}
 v.valid++;v.sum+=e.gap;v.agree+=Number(e.chosen===e.recommended);v.mean=v.sum/v.valid;v.bins[gapBin(e.gap)]++;
}
// Keep familiar reviewer metrics as descriptive reference values only.
function referenceMetrics(rows){
 const evaluated=[];
 for(const row of rows){
  const e=row.evaluation;
  if(e?.status!=='ok'||row.coreLegal.length<2)continue;
  const v=validatedDecision({coreLegal:row.coreLegal,op:{qLegal:e.q,best:e.recommended},chosen:e.chosen});
  if(v.status!=='ok')continue;
  const review=analyzeAction({qLegal:v.q,best:v.recommended},v.chosen);
  if(review)evaluated.push({type:row.type,s42Review:review});
 }
 return aggregateDecisions(evaluated);
}
export function summarize(rows){
 const byType={},byContext={},all=emptyStats();
 for(const row of rows){addStats(all,row);addStats(byType[row.type]??=emptyStats(),row);addStats(byContext[decisionContext(row)]??=emptyStats(),row);}
 return {schema:2,total:all.total,valid:all.valid,forced:all.forced,missing:all.missing,byType,byContext,all,referenceMetrics:referenceMetrics(rows)};
}

export function upsertHistory(history,row){return [...history.filter(x=>x.id!==row.id),row].slice(-500);}
// Only actual terminal results enter outcome statistics. Earlier summaries remain useful for S42 metrics.
export function validMatchResult(r){
 if(!r||r.schema!==1||!Number.isInteger(r.rank)||r.rank<1||r.rank>4||!Number.isInteger(r.score)||!Number.isInteger(r.hands)||r.hands<1)return false;
 for(const k of ['wins','tsumoWins','dealIns','openHands','riichiHands'])if(!Number.isInteger(r[k])||r[k]<0||r[k]>r.hands)return false;
 return r.tsumoWins<=r.wins&&Number.isInteger(r.winPoints)&&r.winPoints>=0&&(r.wins>0||r.winPoints===0);
}
export function referenceCohorts(history){
 const groups=new Map();
 for(const row of history){
  if(!row?.versions||!MODES.includes(row.mode)||![1,2].includes(row.length)||row.summary?.schema!==2)continue;
  const key=JSON.stringify([row.mode,row.length,row.hints,row.versions,row.ruleConfig,row.summary.referenceMetrics?.version??null]);
  if(!groups.has(key))groups.set(key,{key,mode:row.mode,length:row.length,hints:row.hints,versions:row.versions,matches:0,byType:{},byContext:{},referenceRows:[],results:[]});
  const g=groups.get(key);g.matches++;if(validMatchResult(row.result))g.results.push(row.result);if(row.summary.referenceMetrics)g.referenceRows.push(row.summary.referenceMetrics);
  for(const scope of ['byType','byContext'])for(const [type,v] of Object.entries(row.summary[scope]||{})){
   const a=g[scope][type]??=emptyStats();
   for(const k of ['valid','total','forced','missing','sum','agree'])a[k]+=v[k];
   for(let i=0;i<a.bins.length;i++)a.bins[i]+=v.bins[i];
   a.mean=a.valid?a.sum/a.valid:null;
  }
 }
 return [...groups.values()].map(({referenceRows,...g})=>({...g,referenceMetrics:referenceRows.length?combineAggregates(referenceRows):null}));
}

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

export function discardTile(i){if(!Number.isInteger(i)||i<0||i>36)return null;if(i>=34)return ['m0','p0','s0'][i-34];if(i>=27)return 'z'+(i-26);return ['m','p','s'][Math.floor(i/9)]+(i%9+1);}
