import assert from 'node:assert/strict';
import {readFileSync,writeFileSync,openSync,writeSync,closeSync} from 'node:fs';
import init from '../../assets/mortal/encoder.js';
const e=await init(readFileSync(new URL('../../assets/mortal/encoder_bg.wasm',import.meta.url)));
const scenes=JSON.parse(readFileSync(process.argv[2],'utf8'));
const fd=openSync('/tmp/s42-rich-obs.bin','w');
const width=1012*34*4+46;
let count=0,all=0;
try{
 for(const scene of scenes){
  const h=e.new_state(scene.seat);scene.decisions=[];scene.selected=[];
  try{
   for(let i=0;i<scene.events.length;i++){
    const event=scene.events[i];const bytes=new TextEncoder().encode(JSON.stringify(event)),ptr=e.alloc_bytes(bytes.length);
    new Uint8Array(e.memory.buffer,ptr,bytes.length).set(bytes);
    const rc=e.apply_event(h,ptr,bytes.length);e.free_bytes(ptr,bytes.length);
    assert.ok(rc>=0,scene.name+' event '+i+' '+event.type+' rejected: '+rc);
    if(rc!==1)continue;
    scene.decisions.push(i);all++;
    const obs=e.alloc_bytes(1012*34*4),mask=e.alloc_bytes(46);
    assert.equal(e.encode_state(h,obs,mask),0);
    const m=new Uint8Array(e.memory.buffer,mask,46);
    // Fixed every fifth decision, plus rare actions. No Q-based selection.
    const special=m[37]||m[42]||m[43]||m[44]||event.type==='chi'||event.type==='pon'||event.type==='reach';
    if(all%5===0||special){
     const raw=Buffer.concat([Buffer.from(new Uint8Array(e.memory.buffer,obs,1012*34*4)),Buffer.from(m)]);
     assert.equal(raw.length,width);
     assert.equal(writeSync(fd,raw),width);
     scene.selected.push({eventIndex:i,index:count++});
    }
    e.free_bytes(obs,1012*34*4);e.free_bytes(mask,46);
   }
  }finally{e.drop_state(h);}
 }
}finally{closeSync(fd);}
assert.ok(count>100);
writeFileSync(process.argv[3],JSON.stringify(scenes));
console.log('S42_RICH_WASM '+JSON.stringify({all_decisions:all,selected:count,seat_rounds:scenes.length}));
