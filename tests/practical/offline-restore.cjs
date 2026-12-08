const {chromium,webkit}=require('/tmp/probe/node_modules/playwright-core');
const assert=require('node:assert/strict');
const {spawn}=require('node:child_process');const {once}=require('node:events');
const origin='http://127.0.0.1:8789';
(async()=>{
 const engine=process.env.LAB_BROWSER||'chromium',browser=engine==='webkit'?await webkit.launch({headless:true}):await chromium.launch({headless:true,executablePath:'/usr/bin/google-chrome',args:['--no-sandbox','--disable-dev-shm-usage']});
 const server=spawn('python3',['-m','http.server','8789','--bind','127.0.0.1'],{stdio:'ignore'});let stopped=false;
 try{
  for(let i=0;i<50;i++){try{if((await fetch(origin+'/index.html')).ok)break;}catch{}await new Promise(r=>setTimeout(r,100));}
  assert.ok((await fetch(origin+'/index.html')).ok);
  const context=await browser.newContext({viewport:{width:393,height:852}}),page=await context.newPage();
  const errors=[],outside=[];page.on('pageerror',e=>errors.push(String(e)));page.on('request',r=>{if(!['http:','https:'].includes(new URL(r.url()).protocol))return;if(new URL(r.url()).origin!==origin)outside.push(r.url());});
  await page.goto(origin+'/index.html',{waitUntil:'load'});
  await page.waitForFunction(()=>typeof window.MahjongLabS42Debug==='function');
  await page.locator('#mortalModelFile').setInputFiles('/tmp/lab-model.onnx');
  await page.waitForFunction(()=>MahjongLabS42Debug().ready&&MahjongLabS42Debug().persisted,{}, {timeout:120000});
  await page.waitForFunction(()=>!!navigator.serviceWorker.controller,{}, {timeout:60000});
  // Verify the actual shell and module cache before removing the HTTP server.
  const cacheState=await page.evaluate(async()=>{const keys=await caches.keys(),k=keys.find(x=>x.startsWith('mahjong-lab-iphone-practical-'));const c=await caches.open(k);const urls=(await c.keys()).map(r=>r.url);return {keys,urls};});
  console.log('OFFLINE_CACHE_'+engine+'='+JSON.stringify(cacheState));assert.ok(cacheState.urls.includes(origin+'/index.html'));assert.ok(cacheState.urls.includes(origin+'/assets/mortal/encoder_bg.wasm'));
  // Real network unavailability, not Playwright WebKit's offline emulation.
  // Keep same browser context and close original document; no server fallback.
  await page.close();const closed=once(server,'exit');server.kill('SIGTERM');await closed;stopped=true;
  await assert.rejects(fetch(origin+'/index.html'));
  const restored=await context.newPage();
  restored.on('pageerror',e=>errors.push(String(e)));
  await restored.goto(origin+'/index.html',{waitUntil:'domcontentloaded'});
  await restored.waitForFunction(()=>typeof window.MahjongLabS42Debug==='function'&&MahjongLabS42Debug().ready,{}, {timeout:120000});
  assert.equal((await restored.evaluate(()=>MahjongLabS42Debug())).persisted,true);
  try{await restored.waitForFunction(()=>typeof MahjongLabPracticalModules==='function'&&Object.values(MahjongLabPracticalModules()).every(Boolean),{}, {timeout:30000});}
  catch(e){console.error('OFFLINE_MODULE_FAILURE',JSON.stringify(await restored.evaluate(()=>({modules:window.MahjongLabPracticalModules?.(),errors:window.MahjongLabPracticalModuleErrors?.()}))),errors);throw e;}
  console.log('OFFLINE_ALL_REVIEW_MODULES_'+engine+'=PASS');
  await restored.locator('input[name="recordMode"][value="real"]').check();await restored.locator('#startBtn').click();await restored.locator('#gameScreen:not(.hidden)').waitFor();
  await restored.evaluate(()=>MahjongLabDebug.testDwell(0));
  const until=Date.now()+90000;
  while(Date.now()<until){const d=await restored.evaluate(()=>MahjongLabDebug.state());if(d.finished)throw Error('offline match aborted');if(d.decisions>=3&&d.pending==='turn')break;if(await restored.locator('#resultOverlay:not(.hidden)').count()){if(await restored.locator('#continueBtn').isEnabled())await restored.locator('#continueBtn').click({force:true});}else if(await restored.locator('#drawPreview:not(.hidden)').count()){if(await restored.locator('#drawScoresBtn').isEnabled())await restored.locator('#drawScoresBtn').click({force:true});}else if(d.pending==='turn'||d.pending==='reaction')await restored.evaluate(()=>MahjongLabDebug.testStep(false));await restored.waitForTimeout(60);}
  await restored.waitForFunction(()=>MahjongLabS42Debug().pending===0,{}, {timeout:60000});
  const v=await restored.evaluate(()=>({audit:MahjongLabPracticalAudit(),cpu:MahjongLabMortalCpuAudit(),model:MahjongLabS42Debug()}));console.log('OFFLINE_RESTORE_'+engine+'='+JSON.stringify(v));assert.ok(v.audit.summary.valid>=3);assert.equal(v.cpu.fallbacks,0);assert.equal(v.audit.errors['mask-or-q-mismatch']??0,0);assert.equal(v.model.broken,false);assert.deepEqual(errors,[]);assert.deepEqual(outside,[]);
 }finally{if(!stopped)server.kill('SIGTERM');await browser.close();}
})().catch(e=>{console.error(e.stack||e);process.exit(1)});

