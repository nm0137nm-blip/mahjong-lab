import test from 'node:test';
import assert from 'node:assert/strict';
import {matchPolicy,validatedDecision} from '../../src/practical/match-policy.mjs';
test('real has no hints; coach never enters formal cohort; free length independent',()=>{
 for(const mode of ['real','coach','free'])for(const length of [1,2])for(const preHint of [true,false])for(const postReview of [true,false]){
  const p=matchPolicy({mode,length,preHint,postReview});assert.equal(p.length,mode==='free'?length:2);assert.equal(p.preHint,mode==='coach'&&preHint);assert.equal(p.postReview,mode==='coach'&&postReview);assert.equal(p.formalEligible,false);assert.equal(p.importanceWarning,false);
 }
 assert.throws(()=>matchPolicy({mode:'measure',length:2}));assert.throws(()=>matchPolicy({mode:'real',length:3}));
});
test('Q vector is fail closed and V is never fabricated',()=>{
 const q=Array(46).fill(null);q[0]=1;q[34]=2;q[37]=2;
 const input={coreLegal:[0,34,37],chosen:0,op:{qLegal:q,best:37}};
 const ok=validatedDecision(input);assert.equal(ok.status,'ok');assert.equal(ok.gap,1);assert.equal(ok.rank,3);assert.equal(ok.v,null);
 assert.equal(validatedDecision({...input,chosen:45}).status,'invalid-core-choice');
 assert.equal(validatedDecision({...input,op:null}).status,'not-evaluated');
 assert.equal(validatedDecision({...input,coreLegal:[0,34]}).status,'mask-or-q-mismatch');
 assert.equal(validatedDecision({...input,op:{qLegal:q,best:0}}).status,'invalid-recommendation');
});
