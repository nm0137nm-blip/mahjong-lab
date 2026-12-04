/* Experimental CPU controller. Each seat consumes ONLY its own core packets.
 * Shares the human review worker/session, not the human WASM state.
 * 46-action model: exact riichi/kan/red call detail is resolved legally, not by a second S42 head.
 */
import {MortalMjaiBridge} from './mjai-bridge.mjs?v=2601';
import {actionForDiscard,actionForCall} from './s42-analytics.mjs?v=2561';
let sequence=0;
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const add=(map,i,value)=>{if(!Number.isInteger(i)||i<0||i>45)throw Error('unknown core action');if(!map.has(i))map.set(i,[]);map.get(i).push(value);};
export function turnOptions(discard,riichi,kan,win,nine){
 const m=new Map();
 for(const p of discard)add(m,actionForDiscard(p),{dapai:p});
 for(const p of riichi)add(m,37,{dapai:p+'*'});
 for(const k of kan)add(m,42,{gang:k});
 if(win)add(m,43,{hule:'-'});
 if(nine)add(m,44,{daopai:'-'});
 return m;
}
export function reactionOptions(calls,win){
 const m=new Map([[45,[{}]]]);
 for(const k of calls)add(m,actionForCall(k),{fulou:k});
 if(win)add(m,43,{hule:'-'});
 return m;
}
// Deterministic resolution of grouped details. Prefer retaining red on discard;
// use the available ordinary discard Q to resolve a riichi declaration tile.
// For grouped calls prefer red already in the meld (remaining value is unchanged).
export function resolveAction(options,result){
 const legal=[...options.keys()].sort((a,b)=>a-b);
 if(!Array.isArray(result.q)||result.q.length!==46||!Array.isArray(result.legal)||result.legal.length!==46)throw Error('invalid S42 result');
 if(Array.from(result.legal).some(v=>v!==true&&v!==false&&v!==0&&v!==1))throw Error('invalid S42 mask');
 const mask=result.legal.flatMap((v,i)=>v?[i]:[]);
 if(!same(legal,mask))throw Error('legal_mask_mismatch');
 const i=result.best;
 if(!options.has(i)||legal.some(k=>!Number.isFinite(result.q[k]))||legal.some(k=>result.q[k]>result.q[i]))throw Error('illegal S42 recommendation');
 const details=options.get(i);
 let payload=details[0];
 if(i===37){
  const score=p=>{const k=actionForDiscard(p.dapai);return result.legal[k]&&Number.isFinite(result.q[k])?result.q[k]:-Infinity;};
  payload=details.slice().sort((a,b)=>score(b)-score(a)||Number(a.dapai[1]==='0')-Number(b.dapai[1]==='0')||a.dapai.localeCompare(b.dapai))[0];
 }
 return {action:i,payload,grouped:details.length>1};
}

// Native greedy (guard off) detail contract. Separate from legacy learned resolver.
const preferDraw=ds=>ds.find(p=>p.dapai?.includes('_'))||ds[0];
const consumedRed=m=>Array.from(m).reduce((n,c,i)=>n+Number(c==='0'&&!/[+=-]/.test(m[i+1]||'')),0);
export async function resolveNativeAction(options,result,seatEval){
 const initial=resolveAction(options,result),i=initial.action,ds=options.get(i);
 let payload=initial.payload;
 if(i<=36)payload=preferDraw(ds);
 else if(i===37){
  const next=await seatEval.evaluateDetail('reach');
  const sub=new Map();
  for(const p of ds)add(sub,actionForDiscard(p.dapai),p);
  const selected=resolveAction(sub,next);
  payload=preferDraw(sub.get(selected.action));
 }else if(i===42&&ds.length>1&&ds.every(p=>p.gang)){
  const next=await seatEval.evaluateDetail('kan');
  const sub=new Map();
  for(const p of ds){const m=p.gang;const key=m[0]+m[1].replace('0','5');add(sub,actionForDiscard(key),p);}
  // Native kan mask is tile-type only; require exact group coverage.
  payload=resolveAction(sub,next).payload;
 }else if(i>=38&&i<=41){
  payload=ds.slice().sort((a,b)=>consumedRed(b.fulou)-consumedRed(a.fulou))[0];
 }
 return {...initial,payload};
}

export function assertPrivatePacket(msg,bridge){
 if(msg.qipai){
  const h=msg.qipai.shoupai;
  if(!Array.isArray(h)||h.length!==4||h.filter(x=>typeof x==='string'&&x.length>0).length!==1||h.some(x=>typeof x!=='string'))throw Error('private qipai contract');
 }
 const z=msg.zimo||msg.gangzimo;
 if(z&&bridge.round&&bridge.actor(z.l)!==bridge.seat&&z.p!=='')throw Error('private draw contract');
}
export function replayReachState(w,seat,events){
 if(!Number.isInteger(seat)||seat<0||seat>3||!events.length)throw Error('invalid reach replay');
 const h=w.new_state(seat);if(!h)throw Error('reach state allocation failed');
 try{
  for(const ev of [...events,{type:'reach',actor:seat}]){
   const bytes=new TextEncoder().encode(JSON.stringify(ev)),p=w.alloc_bytes(bytes.length);
   if(!p)throw Error('reach event allocation failed');
   try{
    new Uint8Array(w.memory.buffer,p,bytes.length).set(bytes);
    const n=w.apply_event(h,p,bytes.length);
    if(n<0)throw Error('reach replay event rejected: '+ev.type+' '+n);
    if(ev===events[events.length-1]&&n!==1)throw Error('reach replay base not actionable');
    // reach acceptance status is separately checked by actual encoded legal mask
    // against the legal declaration discards, not inferred from a stale Q.
   }finally{w.free_bytes(p,bytes.length);}
  }
  return h;
 }catch(e){w.drop_state(h);throw e;}
}
export class SeatEvaluator{
 constructor(client){this.client=client;this.bridge=new MortalMjaiBridge();this.state=0;this.broken=false;this.ready=false;this.jobs=new Set();this.events=[];}
 feed(msg){
  this.ready=false;
  if(this.broken||msg.jieju)return;
  const w=this.client.wasm;
  try{
   assertPrivatePacket(msg,this.bridge);
   const {events,reset,seat}=this.bridge.receive(msg);
   if(reset){
    this.events=[];
    if(this.state)w.drop_state(this.state);
    this.state=w.new_state(seat);
    if(!this.state)throw Error('CPU state allocation');
   }
   if(!this.state)return;
   for(const ev of events){
    const b=new TextEncoder().encode(JSON.stringify(ev)),p=w.alloc_bytes(b.length);
    if(!p)throw Error('CPU event allocation');
    try{
     new Uint8Array(w.memory.buffer,p,b.length).set(b);
     const n=w.apply_event(this.state,p,b.length);
     if(n<0)throw Error('CPU event '+ev.type+' '+n);
     this.events.push(JSON.parse(JSON.stringify(ev)));
     this.ready=n===1;
    }finally{w.free_bytes(p,b.length);}
   }
  }catch(e){this.broken=true;this.ready=false;this.error=String(e.message||e);}
 }
 evaluate(handle=this.state,kan=false,detail=false){
  if(!this.ready||this.broken||!this.state||!this.client.workerReady||this.client.broken)throw Error(this.error||'CPU encoder unavailable');
  const w=this.client.wasm,worker=this.client.worker;
  let obs=0,mask=0,data,legal;
  try{
   obs=w.alloc_bytes(1012*34*4);mask=w.alloc_bytes(46);
   if(!obs||!mask||(kan?w.encode_kan_state(handle,obs,mask):w.encode_state(handle,obs,mask))!==0)throw Error('CPU encoding failed');
   data=new Float32Array(w.memory.buffer,obs,1012*34).slice();
   legal=new Uint8Array(w.memory.buffer,mask,46).slice();
  }finally{if(obs)w.free_bytes(obs,1012*34*4);if(mask)w.free_bytes(mask,46);}
  const id='cpu-'+(++sequence);
  return new Promise((resolve,reject)=>{
   let timer;
   const finish=(error,result)=>{
    clearTimeout(timer);worker.removeEventListener('message',receive);this.jobs.delete(cancel);
    if(error)reject(error);else resolve(result);
   };
   const cancel=()=>finish(Error('CPU cancelled'));
   const receive=({data})=>{if(data?.id!==id)return;if(data.type==='result')finish(null,data);else if(data.type==='error')finish(Error(data.reason));};
   this.jobs.add(cancel);worker.addEventListener('message',receive);
   timer=setTimeout(()=>finish(Error('CPU inference timeout')),20000);
   try{worker.postMessage({type:'eval',id,obs:data,mask:legal},[data.buffer,legal.buffer]);}
   catch(e){finish(e);}
  });
 }
 async evaluateDetail(kind){
  const w=this.client.wasm;
  if(kind==='kan')return this.evaluate(this.state,true,true);
  if(kind!=='reach')throw Error('unknown detail');
  // The preview WASM has no clone_state export. Rebuild an independent
  // state from this seat's already validated event prefix; never use other seats.
  const h=replayReachState(w,this.bridge.seat,this.events);
  try{return await this.evaluate(h,false,true);}finally{w.drop_state(h);}
 }
 close(){this.broken=true;this.ready=false;this.events=[];for(const cancel of [...this.jobs])cancel();if(this.state){this.client.wasm.drop_state(this.state);this.state=0;}}
}
export function createMortalCpuClass(AI){
 return class MortalCpu extends AI {
  constructor(client,audit,onFallback){super();this.evalSeat=new SeatEvaluator(client);this.audit=audit;this.onFallback=onFallback;this.closed=false;}
  close(){this.closed=true;this.evalSeat.close();}
  action(msg,cb){if(this.closed)return;this.evalSeat.feed(msg);return super.action(msg,cb);}
  decide(options,fallback){
   const cb=this._callback;this.audit.decisions++;
   const reply=p=>{if(!this.closed)cb(p);};
   const fail=e=>{
    if(this.closed)return;
    this.audit.fallbacks++;const reason=String(e?.message||e);this.audit.reasons[reason]=(this.audit.reasons[reason]||0)+1;
    this.onFallback(reason);reply(fallback);
   };
   if(this.evalSeat.broken)return fail(Error(this.evalSeat.error||'CPU state broken'));
   if(options.size===1&&[...options.values()][0].length===1){this.audit.forced++;return reply([...options.values()][0][0]);}
   if(!options.size)return fail(Error('empty options'));
   try{this.evalSeat.evaluate().then(async result=>{
    if(this.closed)return;
    let choice;try{choice=await resolveNativeAction(options,result,this.evalSeat);}catch(e){return fail(e);}
    this.audit.model++;this.audit.grouped+=Number(choice.grouped);this.audit.totalMs+=result.elapsed||0;
    this.audit.maxMs=Math.max(this.audit.maxMs,result.elapsed||0);
    this.audit.actions[choice.action]=(this.audit.actions[choice.action]||0)+1;
    reply(choice.payload);
   },fail);}catch(e){fail(e);}
  }
  turn({afterCall=false,rinshan=false}={}){
   const h=this.shoupai;
   const discards=this.get_dapai(h)||[];
   const riichi=afterCall?[]:this.allow_lizhi(h)||[];
   const kan=afterCall?[]:this.get_gang_mianzi(h)||[];
   const win=!afterCall&&this.allow_hule(h,null,rinshan);
   const nine=!afterCall&&this.allow_pingju(h);
   const opts=turnOptions(discards,riichi,kan,win,nine);
   // Compute a legal fallback before the core updates any state.
   const fallback=win?{hule:'-'}:discards.length?{dapai:discards[0]}:nine?{daopai:'-'}:{gang:kan[0]};
   this.decide(opts,fallback);
  }
  action_zimo(zimo,gangzimo){if(zimo.l!==this._menfeng)return this._callback({});this.turn({rinshan:!!gangzimo});}
  action_fulou(f){if(f.l!==this._menfeng||/^[mpsz]\d{4}/.test(f.m))return this._callback({});this.turn({afterCall:true});}
  action_dapai(d){
   if(d.l===this._menfeng)return super.action_dapai(d);
   const p=d.p.slice(0,2)+['','+','=','-'][(4+d.l-this._menfeng)%4];
   const h=this.shoupai,win=this.allow_hule(h,p);
   const calls=[...(this.get_chi_mianzi(h,p)||[]),...(this.get_peng_mianzi(h,p)||[]),...(this.get_gang_mianzi(h,p)||[])];
   if(!win&&!calls.length)return super.action_dapai(d);
   this.decide(reactionOptions(calls,win),win?{hule:'-'}:{});
  }
  action_gang(g){
   if(g.l===this._menfeng||/^[mpsz]\d{4}$/.test(g.m))return this._callback({});
   const p=g.m[0]+g.m.slice(-1)+['','+','=','-'][(4+g.l-this._menfeng)%4];
   if(!this.allow_hule(this.shoupai,p,true))return this._callback({});
   this.decide(reactionOptions([],true),{hule:'-'});
  }
 };
}
export function newCpuAudit(){return {decisions:0,model:0,forced:0,fallbacks:0,grouped:0,totalMs:0,maxMs:0,reasons:{},actions:{}};}
