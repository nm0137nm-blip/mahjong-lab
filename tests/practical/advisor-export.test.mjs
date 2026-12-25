import test from 'node:test';import assert from 'node:assert/strict';import fs from 'node:fs';import vm from 'node:vm';
const s=fs.readFileSync(new URL('../../index.html',import.meta.url),'utf8');
const code=s.slice(s.indexOf('  const ADVISOR_KEY='),s.indexOf('  function renderExternalAdvisor('));
const ctx={URL,URLSearchParams,location:{hash:'',pathname:'/',search:''},localStorage:{getItem(){return null},setItem(){}},buildPhoenixPrompt:()=> 'prefix【判断時点の記録】\n'+JSON.stringify({手牌_選択前:['m1'],S42:{old:true}}),s42ActionLabel:i=>'action'+i,practicalCore:{rankActions:()=>[{index:1,q:0.3,rank:1,gap:0},{index:2,q:0.1,rank:2,gap:0.2}]},practicalLog:null};
vm.createContext(ctx);vm.runInContext(code+'\nthis.f={advisorUrl,advisorPrompt,advisorRoundPrompt,advisorPublicEvents,advisorRoundReady};',ctx);
test('only exact ChatGPT project URLs accepted',()=>{assert.equal(ctx.f.advisorUrl('https://chatgpt.com/g/g-p-test/'),'https://chatgpt.com/g/g-p-test');for(const u of ['https://chatgpt.com.evil.test/g/g-p-test','javascript:alert(1)','https://chatgpt.com/g/g-p-test?q=1','https://a@chatgpt.com/g/g-p-test','https://chatgpt.com/'])assert.equal(ctx.f.advisorUrl(u),null)});
test('archived Q and rule metadata survive, only snapshot and explicit question sent',()=>{const prompt=ctx.f.advisorPrompt({practical:{evaluation:{status:'ok',q:[null,0.3,0.1],chosen:2,recommended:1,rank:2,gap:0.2}},archiveLog:{ruleConfig:{red:1},versions:{app:'test'},private:'SECRET'}},'なぜ？');assert.match(prompt,/action1/);assert.match(prompt,/action2/);assert.match(prompt,/なぜ？/);assert.match(prompt,/"red": 1/);assert.doesNotMatch(prompt,/SECRET|old/);});
test('invalid Q cannot fall back to stale Q',()=>{const prompt=ctx.f.advisorPrompt({practical:{evaluation:{status:'inference-failed'}}});assert.match(prompt,/"S42": null/);assert.match(prompt,/inference-failed/);assert.doesNotMatch(prompt,/old/);});
test('both review paths wired, no real-mode gate removal',()=>{assert.equal((s.match(/renderExternalAdvisor\(x,body\)/g)||[]).length,2);assert.ok(s.includes('function liveReviewBlocked(){return !gameEnded&&!coachPost();}'));assert.ok(s.includes('if(!lastFeedback||liveReviewBlocked())return;'));});

test('conversational guidance prioritizes explicit question, preserves uncertainty and avoids fixed rubric',()=>{const p=ctx.f.advisorPrompt({},'鳴くべき？');for(const x of ['個別の質問があればそれを最優先','どちらも十分あり','S42に合わせて結論を作らず','実際に確認できる場合だけ','固定の採点・章立て・全項目の羅列','未計算の和了率・放銃率・期待点などは作らない','判断時点の公開情報と合法行動だけ','鳴くべき？'])assert.ok(p.includes(x),x);});

test('round export isolates honba, masks opponent draws and concealed hands, uses chronological decisions and distinct result',()=>{
 const initial={type:'start_kyoku',bakaze:'E',kyoku:1,honba:1,oya:0,scores:[25000,25000,25000,25000],tehais:[['1m'],['SECRET'],['SECRET'],['SECRET']]};
 const r={seat:0,events:[initial,{type:'tsumo',actor:1,pai:'SECRET'},{type:'tsumo',actor:0,pai:'2m'},{type:'hora',actor:1,target:0,deltas:[-1000,1000,0,0],hidden:'SECRET'},{type:'end_kyoku'}],publicResults:[{type:'ron',winnerWind:'南',loserWind:'東',deltasByWind:[-1000,1000,0,0],private:'SECRET'}]};
 const row=(sequence,round)=>({sequence,round,eventCount:3,review:{scene:{ownDiscards:1}},evaluation:{status:'not-evaluated'}});
 const source={rounds:[{...r,events:[{...initial,honba:0},{type:'end_kyoku'}]},r],decisions:[row(4,0),row(3,1),row(2,1)],ruleConfig:{red:1}};
 const p=ctx.f.advisorRoundPrompt(source,1,'局収支？');assert.ok(p.includes('局収支？'));assert.ok(p.includes('最終順位率'));assert.ok(p.includes('Q差を合算'));assert.doesNotMatch(p,/SECRET/);
 const data=JSON.parse(p.split('【1局の記録】\n')[1].split('\n\n【質問】')[0]);assert.equal(data.局開始.honba,1);assert.deepEqual(data.判断履歴.map(x=>x.sequence),[2,3]);assert.equal(data.公開イベント[1].pai,'?');assert.equal(data.公開イベント[2].pai,'2m');assert.equal(data.終局時の公開結果[0].type,'ron');
 assert.equal(ctx.f.advisorRoundPrompt({rounds:[{seat:0,events:[initial]}]},0),null);
});
test('round review available at coach result and all completed match ends, no live real-mode gate removal',()=>{assert.ok(s.includes('if(coachPost()&&advisorRoundReady'));assert.ok(s.includes('renderRoundAdvisorSelector(practicalLog,roundArea)'));assert.ok(s.includes('if(gameEnded||x.archiveLog)renderRoundAdvisorSelector'));});

test('both modes require concrete verified book examples and independent advice, not generic references',()=>{
 const decision=ctx.f.advisorPrompt({},'');
 const round=ctx.f.advisorRoundPrompt({rounds:[{seat:0,events:[{type:'start_kyoku',bakaze:'E',kyoku:1,tehais:[[],[],[],[]]},{type:'end_kyoku'}]}],decisions:[]},0,'');
 for(const p of [decision,round])for(const phrase of ['麻雀アドバイザー 解説ガイド・模範解答集','解説者自身ならどうするか','私の実際の判断に対するアドバイス','具体的な牌姿・実戦例・比較表・グラフ・統計値','共通点・相違点','関連する具体例を確認できない場合','数値・牌姿・出典を捏造しない'])assert.ok(p.includes(phrase),phrase);
 assert.ok(round.includes('解説者自身なら配牌から何を狙い'));
});
