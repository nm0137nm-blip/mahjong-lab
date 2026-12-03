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
