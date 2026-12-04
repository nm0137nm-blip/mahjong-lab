const {chromium,webkit}=require('/tmp/probe/node_modules/playwright-core');
const assert=require('node:assert/strict');
(async()=>{
 const browser=process.env.LAB_BROWSER==='webkit'?await webkit.launch({headless:true}):await chromium.launch({headless:true,executablePath:'/usr/bin/google-chrome',args:['--no-sandbox','--disable-dev-shm-usage']});
 try{
 const page=await browser.newPage({viewport:{width:393,height:852}});
 // Fixed synthetic seed; no research/holdout data.
 const seed=Number(process.env.LAB_SEED||20261204);assert.ok(Number.isInteger(seed)&&seed>0&&seed<=0xffffffff);
 await page.addInitScript(initial=>{let s=initial;Math.random=()=>{s=(Math.imul(s,1664525)+1013904223)>>>0;return s/4294967296;};},seed);
 const errors=[],origins=[];page.on('pageerror',e=>errors.push(String(e)));page.on('console',m=>{if(m.text().startsWith('S42 CPU stopped:'))console.error(m.text());});page.on('request',r=>{if(new URL(r.url()).origin!=='http://127.0.0.1:8788')origins.push(r.url());});
 await page.goto('http://127.0.0.1:8788/index.html',{waitUntil:'load'});
 await page.waitForFunction(()=>typeof window.MahjongLabS42Debug==='function');
 await page.locator('#mortalModelFile').setInputFiles('/tmp/lab-model.onnx');
 await page.waitForFunction(()=>window.MahjongLabS42Debug().ready,{}, {timeout:120000});
 await page.locator('input[name="recordMode"][value="real"]').check();
 await page.locator('#startBtn').click();
 await page.locator('#gameScreen:not(.hidden)').waitFor();
 await page.evaluate(()=>MahjongLabDebug.testDwell(0));
 const deadline=Date.now()+360000;let lastRound=-1;
 while(Date.now()<deadline){
   const d=await page.evaluate(()=>MahjongLabDebug.state());
   if(d.finished)break;
   const a=await page.evaluate(()=>MahjongLabPracticalAudit());
   if(a.rounds!==lastRound){lastRound=a.rounds;console.log('ROUND='+JSON.stringify({rounds:a.rounds,summary:a.summary}));}
   assert.equal(await page.locator('#coachPanel').isVisible(),false);
   assert.equal(await page.locator('#coachFlash').isVisible(),false);
   if(await page.locator('#resultOverlay:not(.hidden)').count()){
      assert.equal(await page.locator('#resultDecisionReview').isVisible(),false);
      if(await page.locator('#continueBtn').isEnabled())await page.locator('#continueBtn').click({force:true});
   }else if(await page.locator('#drawPreview:not(.hidden)').count()){
      if(await page.locator('#drawScoresBtn').isEnabled())await page.locator('#drawScoresBtn').click({force:true});
   }else if(d.pending==='turn'||d.pending==='reaction')await page.evaluate(()=>MahjongLabDebug.testStep(true));
   await page.waitForTimeout(60);
 }
 await page.waitForFunction(()=>MahjongLabS42Debug().pending===0,{}, {timeout:60000});
 const result=await page.evaluate(()=>({state:MahjongLabDebug.state(),audit:MahjongLabPracticalAudit(),cpu:MahjongLabMortalCpuAudit(),status:document.querySelector('#cpuSetupStatus').textContent,client:MahjongLabS42Debug()}));
 console.log('FULL_MATCH='+JSON.stringify(result));
 assert.equal(result.cpu.fallbacks,0);assert.equal(result.audit.complete,true,'match did not reach a genuine engine terminal');assert.equal(result.audit.synthetic,true);
 assert.equal(await page.evaluate(()=>localStorage.getItem('mahjonglab-practical-last-match-v1')),null);
 assert.equal(await page.evaluate(()=>localStorage.getItem('mahjonglab-practical-reference-history-v1')),null);assert.equal(result.client.broken,false);
 assert.equal(await page.locator('#endOverlay').isVisible(),true);
 assert.ok(result.audit.rounds>=1);assert.ok(result.audit.summary.valid>0);assert.equal(result.audit.errors['mask-or-q-mismatch']??0,0);assert.equal(result.audit.errors['invalid-core-choice']??0,0);
 await page.locator('#allReviewBtn').click();
 await page.locator('#s42ReviewOverlay:not(.hidden)').waitFor();
 assert.ok((await page.locator('#s42ReviewBody').innerText()).includes('ΔQ'));
 await page.locator('.practical-explanation').waitFor({state:'visible'});const explanation=await page.locator('.practical-explanation').innerText();for(const label of ['観測事実・計算値','S42評価','What-if実測','一般戦術原則','理由は未特定'])assert.ok(explanation.includes(label),label);
 const wf=await page.evaluate(()=>MahjongLabWhatifFixture());console.log('REAL_WHATIF='+JSON.stringify(wf));
 assert.deepEqual(wf.scoresBefore,[25000,15000,30000,30000]);assert.deepEqual(wf.scoresAfter,[25000,30000,30000,15000]);assert.ok(Number.isFinite(wf.before.gap)&&Number.isFinite(wf.after.gap));
 const nd=await page.evaluate(()=>MahjongLabNondealerSwapFixture());console.log('NONDEALER_WHATIF='+JSON.stringify(nd));assert.deepEqual(nd.scoresBefore,[15000,30000,25000,30000]);assert.deepEqual(nd.scoresAfter,[30000,30000,25000,15000]);assert.ok(Number.isFinite(nd.before.gap)&&Number.isFinite(nd.after.gap));
 const reach=await page.evaluate(()=>MahjongLabReachFixture());console.log('NATIVE_REACH_REAL='+JSON.stringify(reach));assert.equal(reach.status,'ok');assert.deepEqual(reach.legal,[22,27]);assert.equal(reach.chosen,22);assert.ok(Number.isFinite(reach.gap));
 const kan=await page.evaluate(()=>MahjongLabKanFixture());console.log('NATIVE_KAN_REAL='+JSON.stringify(kan));
 if(process.env.LAB_REQUIRE_NATIVE_KAN==='1')assert.equal(kan.supported,true);
 if(kan.supported){assert.deepEqual(kan.detailLegal,[0,10]);assert.equal(kan.payload.gang,kan.detailBest===0?'m1111':'p2222');assert.equal(kan.human.status,'ok');assert.equal(kan.human.chosen,0);assert.equal(kan.human.recommended,kan.detailBest);}
 const rare=await page.evaluate(()=>MahjongLabRareActionFixtures());console.log('RARE_ACTIONS_REAL='+JSON.stringify(rare));assert.equal(rare.length,6);assert.deepEqual(rare.map(x=>x.rows.map(y=>y.chosen)),[[43,37],[43,45],[44,2],[43,41,45],[41,45],[41,45]]);
 if(process.env.LAB_REPLAY_AUDIT==='1'){
  const v=await page.evaluate(()=>MahjongLabSyntheticReplayAudit());console.log('SYNTHETIC_REPLAY='+JSON.stringify({seed,...v}));
  assert.equal(v.failed,0,JSON.stringify(v.failures));assert.equal(v.checked,v.total);assert.ok(v.checked>0);assert.ok(v.maxQError<=1e-4);assert.equal(v.leaks,0);
 }
 assert.deepEqual(errors,[]);assert.deepEqual(origins,[]);
 }finally{await browser.close();}
})().catch(e=>{console.error(e.stack||e);process.exit(1)});
