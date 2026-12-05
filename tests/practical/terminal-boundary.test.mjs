// Test the actual bundled core, not a reimplemented terminal-rule function.
// Synthetic boundary states; no model, hidden research data or user histories.
import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
const html=readFileSync(new URL('../../index.html',import.meta.url),'utf8');
const start=html.indexOf('(function(root){'),end=html.indexOf('})(typeof window!=="undefined"?window:globalThis);',start);
assert.ok(start>=0&&end>start,'engine extraction');
const closing='})(typeof window!=="undefined"?window:globalThis);';
const sandbox={};vm.runInNewContext(html.slice(start,end+closing.length),sandbox);
const M=sandbox.MajiangCore;
const profile=()=>M.rule({'配給原点':25000,'赤牌':{m:1,p:1,s:1},'場数':2,'延長戦方式':2,'オーラス止めあり':true,'オーラス単独トップ止め':false,'トビ終了あり':true,'順位点':['20.0','10.0','-10.0','-20.0'],'ダブル役満あり':false,'Tenhou研究ルール':true});
const arr=x=>Array.from(x);
function terminal({scores,wind=1,round=3,continuation=true,noGame=false,initial=0,max=7,oya=0}){
 const g=Object.create(M.Game.prototype);let route=null;
 g._model={zhuangfeng:wind,jushu:round,qijia:initial,player_id:[oya,(oya+1)%4,(oya+2)%4,(oya+3)%4],defen:scores.slice(),lunban:2};
 g._rule=profile();g._max_jushu=max;g._lianzhuang=continuation;g._no_game=noGame;
 g.delay=fn=>fn();g.jieju=()=>{route='end';};g.qipai=()=>{route='continue';};
 g.last();return {route,wind:g._model.zhuangfeng,round:g._model.jushu,max:g._max_jushu};
}
test('actual all-last dealer stop, score floor, initial seat tie and abortive draw',()=>{
 assert.equal(terminal({scores:[31000,27000,22000,20000]}).route,'end');
 assert.equal(terminal({scores:[28000,27000,24000,21000]}).route,'continue');
 assert.equal(terminal({scores:[31000,31000,19000,19000],initial:0}).route,'end');
 assert.equal(terminal({scores:[31000,31000,19000,19000],initial:1}).route,'continue');
 assert.equal(terminal({scores:[31000,27000,22000,20000],noGame:true}).route,'continue');
});
test('actual bankruptcy boundary and west extension limit',()=>{
 assert.equal(terminal({scores:[-100,40100,35000,25000],wind:0,round:0}).route,'end');
 assert.equal(terminal({scores:[0,40000,35000,25000],wind:0,round:0}).route,'continue');
 assert.deepEqual(terminal({scores:[27000,26000,24000,23000],continuation:false}),{route:'continue',wind:2,round:0,max:8});
 assert.equal(terminal({scores:[30000,26000,24000,20000],continuation:false}).route,'end');
 assert.equal(terminal({scores:[27000,26000,24000,23000],wind:2,round:3,max:11,continuation:false}).route,'end');
});
function ronGame(winners){
 const g=Object.create(M.Game.prototype);
 // Three physically compatible tanki waits on East: each winner holds one East,
 // the discard is the fourth. Each hand has a closed ittsu and no dora.
 g._model={zhuangfeng:0,jushu:0,qijia:0,player_id:[0,1,2,3],lunban:0,
   shoupai:['m456789p456789s4','m123456789p123z1','p123456789s123z1','m123s123456789z1'].map(x=>M.Shoupai.fromString(x)),
   shan:{paishu:50,baopai:['z6'],close(){}},defen:[24000,25000,25000,25000],changbang:1,lizhibang:1};
 g._rule=profile();g._status='dapai';g._dapai='z1';g._hule=[];g._neng_rong=[true,true,true,true];g._lizhi=[0,0,0,0];g._yifa=[false,false,false,false];g._diyizimo=false;g._lianzhuang=false;g._changbang=1;
 g._reply=Array.from({length:4},(_,i)=>winners.includes(i)?{hule:true}:{});
 g.say=()=>{};g.delay=fn=>fn();g.last=()=>{};g.records=[];g.add_paipu=p=>g.records.push(p);
 g.call_players=(status)=>{assert.equal(status,'hule');g._status=status;g.reply_hule();};
 return g;
}
test('actual double ron settlement: ordered winners, one honba and one deposit award',()=>{
 const g=ronGame([1,2]);
 for(const l of [1,2,3])assert.equal(g.allow_hule(l),true);
 g.reply_dapai();
 assert.deepEqual(arr(g.records.map(r=>r.hule.l)),[1,2]);
 assert.deepEqual(arr(g.records[0].hule.fenpei),[-2900,3900,0,0]);
 assert.deepEqual(arr(g.records[1].hule.fenpei),[-2600,0,2600,0]);
 assert.deepEqual(g._model.defen,[18500,28900,27600,25000]);
 assert.equal(g._model.lizhibang,0);assert.equal(g._model.changbang,0);
 assert.equal(g._neng_rong[3],false,'third player missed ron');
});
test('actual triple ron routing is abortive under current unverified Tenhou profile',()=>{
 const g=ronGame([1,2,3]);let abort=null;
 g.pingju=(name,hands)=>{abort={name,hands:arr(hands)};};
 g.reply_dapai();
 assert.equal(abort?.name,'三家和');assert.equal(abort.hands.filter(Boolean).length,3);
 assert.equal(g.records.length,0);
 assert.deepEqual(g._model.defen,[24000,25000,25000,25000]);
});
