/* Device-local Mortal-S42 bridge.
 * Reads ONLY the human's visible Majiang game messages.
 * Does not transmit hands, rounds, scores, ONNX weights, or private identifiers.
 */
import {MortalMjaiBridge,toMjai} from './mjai-bridge.mjs?v=2601';
import initEncoder from '../../assets/mortal/encoder.js';

const EXPECTED_HASH='30381bf21389e2d25d3edf48fed11bf772336ef3daeee67d1bdae7fb9dd30cb4';
const EXPECTED_SIZE=43673425;
// User-initiated, one-time download from the published ONNX model repository.
// The SHA-256 check below is mandatory, even if the hosting URL changes.
export const MODEL_URL='https://huggingface.co/xzhe121/Mortal-S42-onnx/resolve/main/model.onnx?download=true';
const STORAGE='mahjong-lab-s42-local-weights';
const errorText=e=>{
  if(e==null)return 'ブラウザ内部エラー（詳細なし）';
  const value=typeof e==='object'&&'message' in e?e.message:e;
  return String(value??'ブラウザ内部エラー（詳細なし）').slice(0,180);
};
const ACTIONS=['1m','2m','3m','4m','5m','6m','7m','8m','9m','1p','2p','3p','4p','5p','6p','7p','8p','9p',
 '1s','2s','3s','4s','5s','6s','7s','8s','9s','E','S','W','N','P','F','C','5mr','5pr','5sr'];
const HONORS={E:'東',S:'南',W:'西',N:'北',P:'白',F:'發',C:'中'};
export function labelAction(index){
  if(index>=0&&index<37){
    const tile=ACTIONS[index];
    if(!tile)return null;
    const red=tile.endsWith('r');
    const base=tile[1];
    return '打 '+(HONORS[tile]||tile[0]+({m:'萬',p:'筒',s:'索'}[base]||''))+(red?'（赤）':'');
  }
  return ({37:'リーチ',38:'チー（下）',39:'チー（中）',40:'チー（上）',41:'ポン',42:'カン',43:'和了',44:'九種九牌',45:'スルー'})[index]||null;
}
export function actionToMajiangTile(index){
  if(index<0||index>=37)return null;
  const tile=ACTIONS[index];
  const honor={E:'z1',S:'z2',W:'z3',N:'z4',P:'z5',F:'z6',C:'z7'};
  return honor[tile]||(tile[1]+' '+(tile.endsWith('r')?'0':tile[0])).replace(' ','');
}
function openDB(){
  return new Promise((resolve,reject)=>{
    const req=indexedDB.open(STORAGE,1);
    req.onupgradeneeded=()=>req.result.createObjectStore('files');
    req.onerror=()=>reject(req.error);
    req.onsuccess=()=>resolve(req.result);
  });
}
async function getStored(){
  const db=await openDB();
  try{return await new Promise((resolve,reject)=>{
    const tx=db.transaction('files','readonly'),req=tx.objectStore('files').get('s42');
    req.onsuccess=()=>resolve(req.result||null);req.onerror=()=>reject(req.error);
  });}finally{db.close();}
}
async function putStored(bytes){
  // A 43MB File is not structured-clonable to IndexedDB in some WebKit builds.
  // Save the verified raw ArrayBuffer instead. This copy is strictly local.
  if(!(bytes instanceof ArrayBuffer)||bytes.byteLength!==EXPECTED_SIZE)throw Error('保存するモデルのサイズが不正です');
  const db=await openDB();
  try{await new Promise((resolve,reject)=>{
    const tx=db.transaction('files','readwrite');
    tx.objectStore('files').put({version:2,data:bytes},'s42');
    tx.oncomplete=()=>resolve();
    tx.onerror=()=>reject(tx.error||Error('S42モデルの端末保存エラー'));
    tx.onabort=()=>reject(tx.error||Error('S42モデルの端末保存が中断されました'));
  });}finally{db.close();}
}
export class MortalClient {
  constructor({onStatus=()=>{},onOpinion=()=>{},onVisibleEvents=()=>{},onEvaluationFailure=()=>{}}={}){
    this.onStatus=onStatus;this.onOpinion=onOpinion;this.onVisibleEvents=onVisibleEvents;this.onEvaluationFailure=onEvaluationFailure;this.failedDecisions=new Map();
    this.bridge=new MortalMjaiBridge();this.wasm=null;this.state=0;
    this.worker=null;this.workerReady=false;this.pending=new Map();
    this.serial=0;this.decision=0;this.current=null;this.currentPhase=null;this.lastEligiblePhase=null;
    this.eventQueue=[];this.broken=false;this.encoderPromise=null;
  }
  status(msg){this.onStatus(msg);}
  reportEvaluationFailure(decision,reason){if(!Number.isInteger(decision))return;const text=errorText(reason);this.failedDecisions.set(decision,text);if(this.failedDecisions.size>512)this.failedDecisions.delete(this.failedDecisions.keys().next().value);this.onEvaluationFailure({id:decision,reason:text});}
  decisionFailure(id){return this.failedDecisions.get(id)||null;}
  async loadEncoder(){
    if(this.encoderPromise)return this.encoderPromise;
    this.encoderPromise=(async()=>{
      const response=await fetch(new URL('../../assets/mortal/encoder_bg.wasm',import.meta.url));
      if(!response.ok)throw Error('encoder download '+response.status);
      const bytes=await response.arrayBuffer();
      const {sha256Fallback}=await import('./sha256.mjs?v=2561');
      try{this.encoderSha256=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),v=>v.toString(16).padStart(2,'0')).join('');}catch{this.encoderSha256=await sha256Fallback(new Uint8Array(bytes));}
      this.wasm=await initEncoder(bytes);
      this.encoderKanSupported=typeof this.wasm.encode_kan_state==='function';
      const queue=this.eventQueue.splice(0);
      for(const p of queue)this._feed(p);
      this.status(this.workerReady?'Mortal-S42 準備完了':'局面変換器の準備完了');
    })().catch(e=>{this.broken=true;this.status('局面変換器の起動に失敗: '+errorText(e));throw e;});
    return this.encoderPromise;
  }
  _feed(packet){
    if(this.broken)return;
    try{
      if(packet.qipai&&(!Array.isArray(packet.qipai.shoupai)||packet.qipai.shoupai.length!==4||packet.qipai.shoupai.filter(x=>typeof x==='string'&&x.length>0).length!==1||packet.qipai.shoupai.some(x=>typeof x!=='string')))throw Error('private hand contract');
      const draw=packet.zimo||packet.gangzimo;
      if(draw&&this.bridge.round&&this.bridge.actor(draw.l)!==this.bridge.seat&&draw.p!=='')throw Error('private draw contract');
      const {events,reset,seat}=this.bridge.receive(packet);
      this.onVisibleEvents({events,reset,seat});
      if(reset){
        if(this.state)this.wasm.drop_state(this.state);
        this.state=this.wasm.new_state(seat);
        if(!this.state)throw Error('局面初期化に失敗');
      }
      if(!this.state)return;
      for(const ev of events){
        const bytes=new TextEncoder().encode(JSON.stringify(ev)),p=this.wasm.alloc_bytes(bytes.length);
        if(!p)throw Error('局面データの確保に失敗');
        try{
          new Uint8Array(this.wasm.memory.buffer,p,bytes.length).set(bytes);
          const res=this.wasm.apply_event(this.state,p,bytes.length);
          if(res<0)throw Error('非対応の局面通知 '+ev.type+' ('+res+')');
          // The old eligible phase must not leak into the next player's action.
          this.currentPhase=null;
          this.lastEligiblePhase=null;
          if(res===1){
            const own=ev.actor===this.bridge.seat;
            const phase=!own&&['dahai','kakan'].includes(ev.type)?'reaction':
              own&&['tsumo','chi','pon'].includes(ev.type)?'turn':null;
            this.lastEligiblePhase=phase;
            if(phase&&this.workerReady)this.evaluate(phase);
          }
        }finally{this.wasm.free_bytes(p,bytes.length);}
      }
    }catch(e){
      this.broken=true;this.status('S42解析停止：対局は従来どおり続行できます');
      console.warn('Mortal局面変換を安全停止:',errorText(e));
    }
  }
  ingest(packet){
    if(this.broken)return;
    if(!this.wasm){
      if(this.eventQueue.length>800){this.broken=true;this.status('S42初期化が間に合いませんでした');return;}
      this.eventQueue.push(JSON.parse(JSON.stringify(packet)));
    }else this._feed(packet);
  }
  async verifyFile(file){
    const size=file instanceof ArrayBuffer?file.byteLength:file?.size;
    if(size!==EXPECTED_SIZE)throw Error('正しいMortal-S42モデルを選択してください（43.7MB）');
    // Localhost is a secure context in browser integration tests as well.
    if(typeof isSecureContext!=='undefined'&&!isSecureContext)
      throw Error('モデル検証にはHTTPSが必要です');
    const bytes=file instanceof ArrayBuffer?file:await file.arrayBuffer();
    let hex;
    // WebKit has been observed to reject a large WebCrypto digest with a
    // null reason; do not mistake that runtime error for a corrupt model.
    try{
      if(!crypto?.subtle)throw Error('WebCrypto unavailable');
      const digest=await crypto.subtle.digest('SHA-256',bytes);
      hex=Array.from(new Uint8Array(digest),b=>b.toString(16).padStart(2,'0')).join('');
    }catch(e){
      this.status('Safari互換の方式でモデルのSHA-256を検証中...');
      const {sha256Fallback}=await import('./sha256.mjs?v=2561');
      hex=await sha256Fallback(new Uint8Array(bytes));
    }
    if(hex!==EXPECTED_HASH)throw Error('モデルのSHA-256が公開値と一致しません');
    return bytes;
  }
  async importModel(file){
    this.status('モデルを検証中...');
    try{
      const bytes=await this.verifyFile(file);
      // IndexedDB may reject large files under Safari private/storage quotas.
      // Being unable to persist must not prevent verified in-session inference.
      let saved=true;
      try{await putStored(bytes);}
      catch(e){saved=false;console.warn('S42モデルの端末保存をスキップ:',errorText(e));}
      this.modelPersisted=saved;
      this.initWorker(bytes);
      return true;
    }catch(e){this.status('S42モデルの読込失敗: '+errorText(e));throw e;}
  }
  async downloadModel(){
    if(this.downloading)throw Error('モデルを取得中です');
    this.downloading=true;
    this.status('公開済みS42モデルを取得中（約44MB）...');
    try{
      const res=await fetch(MODEL_URL,{mode:'cors',cache:'no-store'});
      if(!res.ok||res.type==='opaque')throw Error('配布元に接続できません（HTTP '+res.status+'）');
      const length=Number(res.headers.get('content-length'));
      if(length>0&&length!==EXPECTED_SIZE)throw Error('公開モデルのサイズが検証値と異なります');
      let bytes;
      if(res.body?.getReader){
        const reader=res.body.getReader(),chunks=[];let loaded=0,lastPercent=-10;
        while(true){
          const {done,value}=await reader.read();
          if(done)break;
          loaded+=value.byteLength;
          if(loaded>EXPECTED_SIZE)throw Error('モデルが想定サイズを超えました');
          chunks.push(value);
          const percent=Math.floor(loaded/EXPECTED_SIZE*100);
          if(percent-lastPercent>=10){lastPercent=percent;this.status('S42モデル取得中 '+Math.min(percent,100)+'%');}
        }
        if(loaded!==EXPECTED_SIZE)throw Error('取得サイズが不一致です');
        bytes=new Uint8Array(loaded);
        let pos=0;for(const chunk of chunks){bytes.set(chunk,pos);pos+=chunk.length;}
      }else{
        bytes=new Uint8Array(await res.arrayBuffer());
      }
      if(bytes.byteLength!==EXPECTED_SIZE)throw Error('S42ファイルのサイズが不正です');
      const file=new File([bytes],'model.onnx',{type:'application/octet-stream'});
      await this.importModel(file);
      return true;
    }catch(e){
      const reason=errorText(e);
      this.status('S42取得失敗：'+reason+'。配布元から model.onnx を保存して下のファイル選択で読み込んでください');
      throw new Error('S42モデル取得失敗: '+reason);
    }
    finally{this.downloading=false;}
  }
  async restoreModel(){
    try{
      const file=await getStored();
      if(file){
        this.status('保存済みモデルを再確認中...');
        const payload=file?.version===2?file.data:file;
        const bytes=await this.verifyFile(payload);
        this.modelPersisted=true;
        this.initWorker(bytes);
        return true;
      }
      this.status('S42未設定：モデルファイルを読み込んでください');return false;
    }catch(e){this.status('保存モデルの再読込失敗：'+errorText(e)+'。モデルを再選択してください');return false;}
  }
  initWorker(bytes){
    if(this.worker)this.worker.terminate();
    this.workerReady=false;
    this.worker=new Worker(new URL('./mortal-worker.mjs?v=2561',import.meta.url),{type:'module'});
    this.worker.onmessage=({data})=>{
      if(data?.type==='ready'){
        this.workerReady=true;this.status('Mortal-S42 準備完了（端末内推論）'+(this.modelPersisted===false?'／端末への保存はできませんでした':''));
        // A model loaded mid-turn must evaluate the CURRENT legal actions too.
        this.evaluate(this.lastEligiblePhase);
        return;
      }
      if(typeof data?.id==='string'&&data.id.startsWith('cpu-'))return; // CPU requests have dedicated listeners
      if(data?.type==='error'){
        this.status('S42推論エラー：'+String(data.reason||'内部エラー').slice(0,120));
        const info=this.pending.get(data.id);this.pending.delete(data.id);if(info)this.reportEvaluationFailure(info.decision,data.reason||'worker inference error');return;
      }
      if(data?.type==='result'){
        const info=this.pending.get(data.id);this.pending.delete(data.id);
        if(!info)return;
        const {best,q,legal,elapsed}=data;
        if(!Array.isArray(legal)||!Array.isArray(q)||legal.length!==46||q.length!==46||!legal[best]){this.reportEvaluationFailure(info.decision,'invalid worker output');return;}
        const opinion={id:info.decision,best,label:labelAction(best),tile:actionToMajiangTile(best),
          qBest:Number(q[best]),elapsed,source:'Mortal-S42',
          qLegal:q.map((v,i)=>legal[i]&&Number.isFinite(v)?v:null)};
        this.current=opinion;this.onOpinion(opinion);
      }
    };
    this.worker.onerror=e=>{this.workerReady=false;for(const info of this.pending.values())this.reportEvaluationFailure(info.decision,e);this.pending.clear();this.status('S42推論ワーカーの起動に失敗: '+errorText(e));console.warn('S42 worker',e);};
    const id=++this.serial;
    this.worker.postMessage({type:'init',id,model:bytes},[bytes]);
    this.status('Mortal-S42 モデルを読み込み中...');
  }
  activeDecision(phase){
    return this.workerReady&&!this.broken&&this.currentPhase===phase?this.decision:null;
  }
  evaluate(phase=null){
    if(!phase||!this.state||!this.workerReady||this.broken)return null;
    const decision=++this.decision,id=++this.serial;this.currentPhase=phase;this.current=null;
    let obs=0,mask=0;
    try{
      obs=this.wasm.alloc_bytes(1012*34*4);mask=this.wasm.alloc_bytes(46);
      if(!obs||!mask)throw Error('encoder allocation failed');
      if(this.wasm.encode_state(this.state,obs,mask)!==0)throw Error('encoder rejected state');
      const data=new Float32Array(this.wasm.memory.buffer,obs,1012*34).slice();
      const legal=new Uint8Array(this.wasm.memory.buffer,mask,46).slice();
      if(!legal.some(x=>x))throw Error('empty legal mask');
      if(this.pending.size>=192)throw Error('evaluation queue full');
      this.pending.set(id,{decision});
      this.worker.postMessage({type:'eval',id,obs:data,mask:legal},[data.buffer,legal.buffer]);
    }catch(e){this.pending.delete(id);this.reportEvaluationFailure(decision,e);this.status('S42局面評価に失敗しました');}
    finally{if(obs)this.wasm.free_bytes(obs,1012*34*4);if(mask)this.wasm.free_bytes(mask,46);}
    return decision;
  }
}
