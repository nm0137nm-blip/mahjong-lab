const {chromium,webkit}=require('/tmp/probe/node_modules/playwright-core');
const assert=require('node:assert/strict');
(async()=>{
 const engine=process.env.LAB_BROWSER||'chromium',browser=engine==='webkit'?await webkit.launch({headless:true}):await chromium.launch({headless:true,executablePath:'/usr/bin/google-chrome',args:['--no-sandbox','--disable-dev-shm-usage']});
 try{
  const context=await browser.newContext({viewport:{width:393,height:852}}),page=await context.newPage();
  const errors=[],outside=[];page.on('pageerror',e=>errors.push(String(e)));page.on('request',r=>{if(!['http:','https:'].includes(new URL(r.url()).protocol))return;if(new URL(r.url()).origin!=='http://127.0.0.1:8788')outside.push(r.url());});
  await page.goto('http://127.0.0.1:8788/index.html',{waitUntil:'load'});
  await page.waitForFunction(()=>typeof window.MahjongLabS42Debug==='function');
  await page.locator('#mortalModelFile').setInputFiles('/tmp/lab-model.onnx');
  await page.waitForFunction(()=>MahjongLabS42Debug().ready&&MahjongLabS42Debug().persisted,{}, {timeout:120000});
  await page.waitForFunction(()=>!!navigator.serviceWorker.controller,{}, {timeout:60000});
  // Release the original page and WASM heap; reopen in the same storage context offline.
  await page.close();await context.setOffline(true);const restored=await context.newPage();
  restored.on('pageerror',e=>errors.push(String(e)));
  await restored.goto('http://127.0.0.1:8788/index.html',{waitUntil:'domcontentloaded'});
  await restored.waitForFunction(()=>typeof window.MahjongLabS42Debug==='function'&&MahjongLabS42Debug().ready,{}, {timeout:120000});
  assert.equal((await restored.evaluate(()=>MahjongLabS42Debug())).persisted,true);
  await restored.locator('input[name="recordMode"][value="real"]').check();await restored.locator('#startBtn').click();await restored.locator('#gameScreen:not(.hidden)').waitFor();
  await restored.evaluate(()=>MahjongLabDebug.testDwell(0));
  const until=Date.now()+90000;
  while(Date.now()<until){const d=await restored.evaluate(()=>MahjongLabDebug.state());if(d.finished)throw Error('offline match aborted');if(d.decisions>=3&&d.pending==='turn')break;if(await restored.locator('#resultOverlay:not(.hidden)').count()){if(await restored.locator('#continueBtn').isEnabled())await restored.locator('#continueBtn').click({force:true});}else if(await restored.locator('#drawPreview:not(.hidden)').count()){if(await restored.locator('#drawScoresBtn').isEnabled())await restored.locator('#drawScoresBtn').click({force:true});}else if(d.pending==='turn'||d.pending==='reaction')await restored.evaluate(()=>MahjongLabDebug.testStep(false));await restored.waitForTimeout(60);}
  await restored.waitForFunction(()=>MahjongLabS42Debug().pending===0,{}, {timeout:60000});
  const v=await restored.evaluate(()=>({audit:MahjongLabPracticalAudit(),cpu:MahjongLabMortalCpuAudit(),model:MahjongLabS42Debug()}));console.log('OFFLINE_RESTORE_'+engine+'='+JSON.stringify(v));assert.ok(v.audit.summary.valid>=3);assert.equal(v.cpu.fallbacks,0);assert.equal(v.audit.errors['mask-or-q-mismatch']??0,0);assert.equal(v.model.broken,false);assert.deepEqual(errors,[]);assert.deepEqual(outside,[]);
 }finally{await browser.close();}
})().catch(e=>{console.error(e.stack||e);process.exit(1)});
