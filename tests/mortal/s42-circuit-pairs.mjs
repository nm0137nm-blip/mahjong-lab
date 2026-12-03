// Matched synthetic endpoints, same source fixtures as the frozen replay audit.
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync} from 'node:fs';
import init from '../../assets/mortal/encoder.js';
const e=await init(readFileSync(new URL('../../assets/mortal/encoder_bg.wasm',import.meta.url)));
const scenes=JSON.parse(readFileSync(process.argv[2],'utf8'));
const get=n=>{const s=scenes.find(s=>s.name===n);assert.ok(s,n);return structuredClone(s)};
const base='round-0-0-seat-0-scores-25000-25000-25000-25000';
const late='round-1-3-seat-0-scores-25000-25000-25000-25000';
const river='round-0-0-seat-1-scores-25000-25000-25000-25000';
const modify=(name,f)=>{let s=get(name);f(s.events);return s};
const pairs=[
 ['score_early',get(base),get('round-0-0-seat-0-scores-42000-12000-26000-20000')],
 ['score_late',get(late),get('round-1-3-seat-0-scores-31000-21000-31000-17000')],
 ['round',get(base),get('round-1-0-seat-0-scores-25000-25000-25000-25000')],
 ['dora_indicator',get(base),modify(base,es=>{es.find(x=>x.type==='start_kyoku').dora_marker='8s'})],
 ['concealed_tile',get(base),modify(base,es=>{const h=es.find(x=>x.type==='start_kyoku').tehais[0];assert.ok(h.includes('9m'));h[h.indexOf('9m')]='8m'})],
 ['opponent_discard',get(river),modify(river,es=>{const d=es.find(x=>x.type==='dahai');assert.equal(d.pai,'S');d.pai='W'})],
 ['opponent_tedashi',get(river),modify(river,es=>{const d=es.find(x=>x.type==='dahai');assert.equal(d.tsumogiri,true);d.tsumogiri=false})]
];
function encode(s){
 const h=e.new_state(s.seat);let last=null;
 try{
  for(let i=0;i<s.events.length;i++){
   const bytes=new TextEncoder().encode(JSON.stringify(s.events[i])),ptr=e.alloc_bytes(bytes.length);
   new Uint8Array(e.memory.buffer,ptr,bytes.length).set(bytes);
   const rc=e.apply_event(h,ptr,bytes.length);e.free_bytes(ptr,bytes.length);
   assert.ok(rc>=0,'WASM event rejected '+i);if(rc!==1)continue;
   const o=e.alloc_bytes(1012*34*4),m=e.alloc_bytes(46);
   assert.equal(e.encode_state(h,o,m),0);
   last={eventIndex:i,raw:Buffer.concat([Buffer.from(new Uint8Array(e.memory.buffer,o,1012*34*4)),Buffer.from(new Uint8Array(e.memory.buffer,m,46))]).toString('base64')};
   e.free_bytes(o,1012*34*4);e.free_bytes(m,46);
  }
 }finally{e.drop_state(h)}
 assert.ok(last);assert.equal(last.eventIndex,s.events.length-1);
 // All endpoints selected at the focal player's last decision.
 return {seat:s.seat,events:s.events,...last};
}
writeFileSync(process.argv[3],JSON.stringify(pairs.map(([kind,a,b])=>({kind,a:encode(a),b:encode(b)}))));
console.log('S42_MATCHED_WASM_PAIRS_PASS '+pairs.length);
