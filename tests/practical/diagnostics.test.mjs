import test from 'node:test';
import assert from 'node:assert/strict';
import {percentile,summarizeTimings,validateFixtureResult,memoryObservation,priorRunObservation} from '../../src/practical/diagnostics.mjs';
test('nearest rank, no mutation, no fabricated timings',()=>{
 const a=[100,10,20,30,40];assert.equal(percentile(a,.5),30);assert.equal(percentile(a,.95),100);assert.equal(a[0],100);assert.equal(percentile([], .95),null);assert.throws(()=>percentile([NaN],.5));
 assert.deepEqual(summarizeTimings([{status:'failed'}]),{attempted:1,succeeded:0,failed:1,workerMs:{p50:null,p95:null},roundTripMs:{p50:null,p95:null}});
});
test('rejects illegal, missing and nonfinite Q, validates fixture best',()=>{
 const mask=new Uint8Array(46);mask[37]=1;mask[45]=1;
 const valid={type:'result',legal:Array.from(mask),q:Array(46).fill(-1),best:37,elapsed:3};valid.q[37]=2;
 assert.equal(validateFixtureResult(valid,mask,37),true);
 assert.throws(()=>validateFixtureResult({...valid,best:45},mask,37));
 const bad={...valid,q:[...valid.q]};bad.q[45]=NaN;assert.throws(()=>validateFixtureResult(bad,mask,37));
 assert.throws(()=>validateFixtureResult({...valid,legal:Array(46).fill(1)},mask,37));
 assert.throws(()=>validateFixtureResult({...valid,elapsed:-1},mask,37));
});
test('memory unsupported is not zero, prior unfinished is not diagnosed as crash',()=>{
 assert.equal(memoryObservation({}).available,false);assert.equal(memoryObservation({memory:{usedJSHeapSize:0}}).available,true);
 assert.match(priorRunObservation({getItem:()=>JSON.stringify({status:'running'})},'x').previous,/cause unknown/);
 assert.equal(priorRunObservation({getItem:()=>{throw Error('blocked')}},'x').available,false);
});
