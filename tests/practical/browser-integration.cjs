const {chromium}=require('/tmp/probe/node_modules/playwright-core');
const assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:'/usr/bin/google-chrome',args:['--no-sandbox','--disable-dev-shm-usage']});
 try{
 const page=await browser.newPage({viewport:{width:393,height:852}});
 const errors=[],origins=[];page.on('pageerror',e=>errors.push(String(e)));page.on('request',r=>{if(new URL(r.url()).origin!=='http://127.0.0.1:8788')origins.push(r.url());});
 await page.goto('http://127.0.0.1:8788/index.html',{waitUntil:'load'});
 await page.waitForFunction(()=>typeof window.MahjongLabS42Debug==='function');
 await page.locator('#mortalModelFile').setInputFiles('/tmp/lab-model.onnx');
 await page.waitForFunction(()=>window.MahjongLabS42Debug().ready,{}, {timeout:120000});
 async function play(mode){
 await page.locator('input[name="recordMode"][value="'+mode+'"]').check();
 if(mode==='free')await page.locator('input[name="length"][value="1"]').check();
 else assert.equal(await page.locator('input[name="length"][value="2"]').isChecked(),true);
 await page.locator('#startBtn').click();
 await page.locator('#gameScreen:not(.hidden)').waitFor();
 await page.evaluate(()=>MahjongLabDebug.testDwell(0));
 const deadline=Date.now()+90000;
 while(Date.now()<deadline){
  const d=await page.evaluate(()=>MahjongLabDebug.state());
  if(d.decisions>=8)break;
  if(d.finished)throw Error('Match ended or aborted before minimum sample: '+JSON.stringify({state:d,cpu:await page.evaluate(()=>MahjongLabMortalCpuAudit()),status:await page.locator('#cpuSetupStatus').textContent()}));
  if(await page.locator('#resultOverlay:not(.hidden)').count()){if(await page.locator('#continueBtn').isEnabled())await page.locator('#continueBtn').click({force:true});}
  else if(await page.locator('#drawPreview:not(.hidden)').count()){if(await page.locator('#drawScoresBtn').isEnabled())await page.locator('#drawScoresBtn').click({force:true});}
  else if(d.pending==='turn'||d.pending==='reaction')await page.evaluate(()=>MahjongLabDebug.testStep(false));
  // Poll actual progress with a wall-clock budget; disabled settlement buttons
  // must not consume a fixed iteration budget while the engine is waiting.
  await page.waitForTimeout(60);
 }
 await page.waitForFunction(()=>MahjongLabS42Debug().pending===0,{}, {timeout:60000});
 const a=await page.evaluate(()=>MahjongLabPracticalAudit());console.log('MODE_'+mode+'='+JSON.stringify(a));
 const cpu=await page.evaluate(()=>MahjongLabMortalCpuAudit());
 console.log('CPU_'+mode+'='+JSON.stringify(cpu));
 assert.equal(cpu.fallbacks,0);
 assert.equal(a.policy.mode,mode);assert.equal(a.policy.formalEligible,false);assert.ok(a.summary.total>=8,'Minimum 8 decisions not reached within wall-clock budget');assert.ok(a.summary.valid>0);assert.equal(a.errors['mask-or-q-mismatch']??0,0);assert.equal(a.errors['invalid-core-choice']??0,0);
 if(mode!=='coach'){assert.equal(await page.locator('#coachPanel').isVisible(),false);assert.equal(await page.locator('#coachFlash').isVisible(),false);}
 else assert.equal(await page.locator('#coachPanel').isVisible(),true);
 page.once('dialog',d=>d.accept());await page.locator('#exitBtn').click();
 await page.locator('#startScreen:not(.hidden)').waitFor();
 }
 await play('real');await play('coach');await play('free');
 assert.deepEqual(errors,[]);assert.deepEqual(origins,[]);
 }finally{await browser.close();}
})().catch(e=>{console.error(e.stack||e);process.exit(1)});
