import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
const [js,wasm]=process.argv.slice(2);
const {default:init}=await import(pathToFileURL(js).href);const w=await init(readFileSync(wasm));
assert.equal(typeof w.encode_kan_state,'function');
const h=w.new_state(0);assert.ok(h);
function apply(ev){const raw=new TextEncoder().encode(JSON.stringify(ev)),p=w.alloc_bytes(raw.length);assert.ok(p);try{new Uint8Array(w.memory.buffer,p,raw.length).set(raw);const n=w.apply_event(h,p,raw.length);assert.ok(n>=0,ev.type);return n;}finally{w.free_bytes(p,raw.length);}}
function encode(kan){const a=w.alloc_bytes(1012*34*4),m=w.alloc_bytes(46);assert.ok(a&&m);try{assert.equal((kan?w.encode_kan_state:w.encode_state)(h,a,m),0);return {legal:[...new Uint8Array(w.memory.buffer,m,46)].flatMap((x,i)=>x?[i]:[]),obs:new Float32Array(w.memory.buffer,a,1012*34).slice()};}finally{w.free_bytes(a,1012*34*4);w.free_bytes(m,46);}}
try{
 apply({type:'start_game',names:['A','B','C','D']});
 apply({type:'start_kyoku',bakaze:'E',kyoku:1,honba:0,kyotaku:0,oya:0,dora_marker:'9s',scores:[25000,25000,25000,25000],tehais:[['1m','1m','1m','1m','2p','2p','2p','2p','3s','4s','5s','E','E'],Array(13).fill('?'),Array(13).fill('?'),Array(13).fill('?')]});
 assert.equal(apply({type:'tsumo',actor:0,pai:'6s'}),1);
 const before=encode(false),detail=encode(true),after=encode(false);
 assert.ok(before.legal.includes(42));assert.deepEqual(detail.legal,[0,10]);
 assert.ok(detail.obs.every(Number.isFinite));assert.notDeepEqual(detail.obs,before.obs);assert.deepEqual(after,before);
 console.log('NATIVE_KAN_MASK_PASS '+JSON.stringify({normal:before.legal,detail:detail.legal}));
}finally{w.drop_state(h);}
