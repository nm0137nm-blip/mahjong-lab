import test from 'node:test';import assert from 'node:assert/strict';import {rankActions,priorityDecisions,summarize,validatedDecision} from '../../src/practical/match-policy.mjs';
const q=Array(46).fill(null);q[0]=1;q[37]=2;
const ok=validatedDecision({coreLegal:[0,37],chosen:0,op:{qLegal:q,best:37}});
const rows=[{sequence:0,round:0,eventCount:3,type:'discard',coreLegal:[0,37],evaluation:ok},{sequence:1,round:0,eventCount:3,type:'discard',coreLegal:[0,37],evaluation:ok},{sequence:2,round:1,eventCount:2,type:'call',coreLegal:[45],evaluation:{status:'not-evaluated'}}];
test('all legal Q ranks, no false zero',()=>{assert.deepEqual(rankActions(ok).map(x=>x.index),[37,0]);assert.deepEqual(rankActions({status:'not-evaluated'}),[]);});
test('priorities deduplicate and metrics preserve denominators',()=>{assert.equal(priorityDecisions(rows).length,1);const s=summarize(rows);assert.equal(s.total,3);assert.equal(s.valid,2);assert.equal(s.byType.call.mean,null);assert.equal(s.byType.discard.mean,1);});
