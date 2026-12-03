// Phase 0: device-only diagnostics. No gameplay/hidden information or network upload.
export function percentile(values,p) {
  if(!Number.isFinite(p)||p<0||p>1)throw new RangeError('percentile');
  if(!Array.isArray(values)||values.some(v=>!Number.isFinite(v)||v<0))throw new TypeError('invalid duration');
  const a=[...values].sort((x,y)=>x-y);
  return a.length?a[Math.max(0,Math.ceil(p*a.length)-1)]:null;
}
export function summarizeTimings(rows) {
  const valid=rows.filter(r=>r.status==='ok');
  const stat=k=>({p50:percentile(valid.map(x=>x[k]),.5),p95:percentile(valid.map(x=>x[k]),.95)});
  return {attempted:rows.length,succeeded:valid.length,failed:rows.length-valid.length,workerMs:stat('workerMs'),roundTripMs:stat('roundTripMs')};
}
export function validateFixtureResult(result,mask,expectedBest) {
  if(!result||result.type!=='result'||!Array.isArray(result.q)||result.q.length!==46||!Array.isArray(result.legal)||result.legal.length!==46||mask.length!==46)throw Error('invalid result shape');
  if(!Array.from(mask).every((v,i)=>(v===0||v===1)&&result.legal[i]===v))throw Error('legal mask mismatch');
  const legal=Array.from(mask).flatMap((v,i)=>v?[i]:[]);
  if(!legal.length||legal.some(i=>!Number.isFinite(result.q[i])))throw Error('nonfinite legal Q');
  const best=legal.reduce((a,b)=>result.q[b]>result.q[a]?b:a);
  if(result.best!==best||best!==expectedBest)throw Error('fixture best mismatch');
  if(!Number.isFinite(result.elapsed)||result.elapsed<0)throw Error('invalid worker timing');
  return true;
}
export function memoryObservation(perf=globalThis.performance) {
  const bytes=perf?.memory?.usedJSHeapSize;
  return Number.isFinite(bytes)&&bytes>=0?{available:true,kind:'nonstandard JS heap only; excludes WASM/native/process memory',bytes}:{available:false,kind:'process/heap memory not exposed'};
}
export function priorRunObservation(storage,key) {
  try {
    const raw=storage.getItem(key);
    if(!raw)return {available:true,previous:'none'};
    const state=JSON.parse(raw);
    return {available:true,previous:state?.status==='running'?'prior run unfinished; cause unknown':state?.status==='complete'?'complete':state?.status==='failed'?'failed':'unknown'};
  }catch{return {available:false,previous:'unknown'};}
}
