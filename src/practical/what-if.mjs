// Deliberately narrow first-turn counterfactual: swap public opponents' scores.
// No alteration to hidden tiles, events after decision, or fixed legal actions.
export function scoreSwap(round,record){
 const events=round?.events?.slice(0,record.eventCount);
 if(!events||events.length!==3||events[0].type!=='start_game'||events[1].type!=='start_kyoku'||events[2].type!=='tsumo')throw Error('対象は親の第一ツモのみ');
 const k=events[1],d=events[2],seat=record.seat;
 if(!Number.isInteger(seat)||seat<0||seat>3||d.actor!==seat||k.oya!==seat||round.seat!==seat||d.pai==='?')throw Error('視点不一致');
 if(k.bakaze==='E'&&k.kyoku===1&&k.honba===0)throw Error('東1局開始時の点数は変更しない');
 if(!Array.isArray(k.scores)||k.scores.length!==4||k.scores.some(x=>!Number.isInteger(x)||x<0||x%100!==0)||!Number.isInteger(k.kyotaku)||k.kyotaku<0||k.scores.reduce((a,b)=>a+b,0)+1000*k.kyotaku!==100000)throw Error('点棒整合未確認');
 if(!Array.isArray(k.tehais)||k.tehais.length!==4||k.tehais.some((h,i)=>!Array.isArray(h)||h.length!==13||h.some(x=>i===seat?x==='?':x!=='?')))throw Error('非公開牌を含む');
 if(record.evaluation?.status!=='ok'||record.evaluation.chosen===record.evaluation.recommended)throw Error('比較可能な異なる2行動が必要');
 const rivals=[0,1,2,3].filter(i=>i!==seat).sort((a,b)=>k.scores[a]-k.scores[b]||a-b),a=rivals[0],b=rivals[2];
 if(k.scores[a]===k.scores[b])throw Error('交換可能な点差なし');
 const changed=JSON.parse(JSON.stringify(events));[changed[1].scores[a],changed[1].scores[b]]=[k.scores[b],k.scores[a]];
 return {original:events,changed,seat,swapped:[a,b],actions:[record.evaluation.chosen,record.evaluation.recommended],legal:record.coreLegal};
}
export function compareSwap(spec,baseline,changed,logged){
 const ids=spec.legal.slice().sort((a,b)=>a-b),valid=r=>Array.isArray(r.legal)&&r.legal.length===46&&Array.from({length:46},(_,i)=>r.legal[i]).every(v=>v===0||v===1||v===false||v===true)&&Array.isArray(r.q)&&r.q.length===46&&JSON.stringify(r.legal.flatMap((v,i)=>v?[i]:[]))===JSON.stringify(ids)&&ids.every(i=>Number.isFinite(r.q[i]));
 if(!valid(baseline)||!valid(changed)||!ids.every(i=>Number.isFinite(logged.q[i])&&Math.abs(baseline.q[i]-logged.q[i])<=1e-4))throw Error('合法マスク又は元Qの再現不一致');
 const [a,b]=spec.actions,calc=r=>({gap:r.q[a]-r.q[b],ranks:[a,b].map(i=>1+ids.filter(j=>r.q[j]>r.q[i]).length)});
 return {before:calc(baseline),after:calc(changed),swapped:spec.swapped};
}
let serial=0;
export async function evaluateEvents(client,events,seat,{kan=false}={}){
 const w=client.wasm,worker=client.worker;if(!w||!worker||!client.workerReady||client.broken)throw Error('推論利用不可');
 let state=0,obs=0,mask=0,data,legal;
 try{
  state=w.new_state(seat);if(!state)throw Error('state allocation');
  for(const ev of events){const bytes=new TextEncoder().encode(JSON.stringify(ev)),p=w.alloc_bytes(bytes.length);if(!p)throw Error('event allocation');try{new Uint8Array(w.memory.buffer,p,bytes.length).set(bytes);if(w.apply_event(state,p,bytes.length)<0)throw Error('event rejected');}finally{w.free_bytes(p,bytes.length);}}
  const encode=kan?w.encode_kan_state:w.encode_state;if(typeof encode!=='function')throw Error('native detail encoder unavailable');
  obs=w.alloc_bytes(1012*34*4);mask=w.alloc_bytes(46);if(!obs||!mask||encode(state,obs,mask)!==0)throw Error('encode failed');
  data=new Float32Array(w.memory.buffer,obs,1012*34).slice();legal=new Uint8Array(w.memory.buffer,mask,46).slice();
 }finally{if(obs)w.free_bytes(obs,1012*34*4);if(mask)w.free_bytes(mask,46);if(state)w.drop_state(state);}
 const expectedMask=Array.from(legal);
 return new Promise((resolve,reject)=>{const id='cpu-whatif-'+(++serial);let timer;const done=(err,v)=>{clearTimeout(timer);worker.removeEventListener('message',receive);err?reject(err):resolve(v);};const receive=({data})=>{if(data?.id!==id)return;if(data.type==='result'){if(!Array.isArray(data.legal)||data.legal.length!==46||expectedMask.some((v,i)=>data.legal[i]!==v))done(Error('worker mask mismatch'));else done(null,data);}else if(data.type==='error')done(Error(data.reason));};worker.addEventListener('message',receive);timer=setTimeout(()=>done(Error('推論時間超過')),20000);try{worker.postMessage({type:'eval',id,obs:data,mask:legal},[data.buffer,legal.buffer]);}catch(e){done(e);}});
}
export async function runSwap(client,round,record){const spec=scoreSwap(round,record);const before=await evaluateEvents(client,spec.original,spec.seat),after=await evaluateEvents(client,spec.changed,spec.seat);return {...compareSwap(spec,before,after,record.evaluation),scoresBefore:spec.original[1].scores,scoresAfter:spec.changed[1].scores,actions:spec.actions};}
