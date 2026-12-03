import test from 'node:test';import assert from 'node:assert/strict';
import {replayReachState} from '../../src/mortal/mortal-cpu.mjs';
function mock(fail=false){let id=0;const applied=[],dropped=[];const memory={buffer:new ArrayBuffer(8192)};
return {applied,dropped,memory,new_state:()=>++id,drop_state:h=>dropped.push(h),alloc_bytes:()=>1,free_bytes:()=>{},apply_event:(h,p,n)=>{const ev=JSON.parse(new TextDecoder().decode(new Uint8Array(memory.buffer,p,n)));applied.push({h,ev});return fail&&ev.type==='reach'?-3:1;}}}
test('reach detail reconstructs separate private state without clone export',()=>{const w=mock(),events=[{type:'start_game'},{type:'tsumo',actor:2,pai:'1m'}];const snapshot=JSON.stringify(events);const h=replayReachState(w,2,events);assert.equal(h,1);assert.deepEqual(w.applied.map(x=>x.ev),[...events,{type:'reach',actor:2}]);assert.equal(JSON.stringify(events),snapshot);assert.deepEqual(w.dropped,[]);});
test('failed reach reconstruction releases state',()=>{const w=mock(true);assert.throws(()=>replayReachState(w,0,[{type:'tsumo',actor:0,pai:'1m'}]),/rejected/);assert.deepEqual(w.dropped,[1]);});
