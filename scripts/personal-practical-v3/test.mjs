import {chromium,webkit} from '/tmp/probe/node_modules/playwright-core/index.mjs';
import assert from 'node:assert/strict';import fs from 'node:fs';import {spawn} from 'node:child_process';import {once} from 'node:events';
const engine=process.env.LAB_BROWSER||'chromium',browser=engine==='webkit'?await webkit.launch({headless:true}):await chromium.launch({headless:true,executablePath:'/usr/bin/google-chrome',args:['--no-sandbox','--disable-dev-shm-usage']});
const origin='http://127.0.0.1:8794',base=origin+'/personal-practical-v3/';
const server=spawn('python3',['-m','http.server','8794','--bind','127.0.0.1','--directory','/tmp/gate-test'],{stdio:'ignore'});let stopped=false;
try{
 for(let i=0;i<60;i++){try{if((await fetch(base)).ok)break;}catch{}await new Promise(r=>setTimeout(r,100));}
 assert.ok((await fetch(base)).ok);
 const c=await browser.newContext({viewport:{width:393,height:852}}),p=await c.newPage(),errors=[],outside=[];
 p.on('pageerror',e=>errors.push(String(e)));p.on('request',r=>{if(/^https?:/.test(r.url())&&new URL(r.url()).origin!==origin)outside.push(r.url());});
 await p.goto(base);try{await p.locator('#unlock').waitFor({state:'visible',timeout:90000});}catch(e){console.error('UNLOCK_DIAGNOSTIC',await p.locator('body').innerText(),await p.evaluate(async()=>({regs:(await navigator.serviceWorker.getRegistrations()).map(r=>({scope:r.scope,active:r.active?.scriptURL,installing:r.installing?.state,waiting:r.waiting?.state})),controller:navigator.serviceWorker.controller?.scriptURL})),errors);throw e;}
 await p.goto(base+'app/index.html');assert.ok((await p.locator('body').innerText()).includes('個人用鍵が必要'));
 await p.goto(base+'#key='+fs.readFileSync('/tmp/test-private.der').toString('base64url'));await p.waitForURL('**/app/index.html',{timeout:120000});
 await p.locator('#mortalModelFile').setInputFiles('/tmp/lab-model.onnx');
 await p.waitForFunction(()=>MahjongLabS42Debug().ready&&MahjongLabS42Debug().persisted&&Object.values(MahjongLabPracticalModules()).every(Boolean),{},{timeout:180000});
 assert.ok((await p.locator('#startScreen').innerText()).includes('対局成績・S42学習指標'));assert.equal(await p.locator('#statsRecordMode').inputValue(),'real');
 const faces=await p.evaluate(async()=>{const a=Object.values(window.MAHJONG_INLINE_IMAGES);if(a.some(src=>!src.startsWith('data:image/gif;base64,')))throw Error('original GIF faces not restored');if(!document.body.textContent.includes('Copyright(c)2004 silvia'))throw Error('missing tile credit');return Promise.all(a.map(src=>new Promise(resolve=>{const i=new Image();i.onload=()=>resolve(i.naturalWidth===80&&i.naturalHeight===112);i.onerror=()=>resolve(false);i.src=src;})));});
 assert.equal(faces.length,37);assert.ok(faces.every(Boolean));
 const closed=once(server,'exit');server.kill('SIGTERM');await closed;stopped=true;await assert.rejects(fetch(base));
 await p.reload({waitUntil:'domcontentloaded'});
 await p.waitForFunction(()=>MahjongLabS42Debug().ready&&Object.values(MahjongLabPracticalModules()).every(Boolean),{},{timeout:120000});
 await p.locator('input[name="recordMode"][value="real"]').check();await p.locator('#startBtn').click();await p.locator('#gameScreen:not(.hidden)').waitFor();
 await p.evaluate(()=>MahjongLabDebug.testDwell(0));
 const until=Date.now()+90000;
 while(Date.now()<until){const d=await p.evaluate(()=>MahjongLabDebug.state());if(d.finished)throw Error('offline match aborted');if(d.decisions>=3&&d.pending==='turn')break;if(await p.locator('#resultOverlay:not(.hidden)').count()){if(await p.locator('#continueBtn').isEnabled())await p.locator('#continueBtn').click({force:true});}else if(await p.locator('#drawPreview:not(.hidden)').count()){if(await p.locator('#drawScoresBtn').isEnabled())await p.locator('#drawScoresBtn').click({force:true});}else if(d.pending==='turn'||d.pending==='reaction')await p.evaluate(()=>MahjongLabDebug.testStep(false));await p.waitForTimeout(60);}
 await p.waitForFunction(()=>MahjongLabS42Debug().pending===0,{},{timeout:60000});
 const result=await p.evaluate(()=>({audit:MahjongLabPracticalAudit(),cpu:MahjongLabMortalCpuAudit(),modules:MahjongLabPracticalModules()}));
 assert.ok(result.audit.summary.valid>=3);assert.ok(result.audit.summary.referenceMetrics.count>=3);assert.equal(result.cpu.fallbacks,0);assert.equal(result.audit.policy.formalEligible,false);assert.deepEqual(errors,[]);assert.deepEqual(outside,[]);
 console.log('GATED_OFFLINE_PASS '+JSON.stringify({engine,valid:result.audit.summary.valid,model:result.cpu.model,faces:faces.length,modules:result.modules}));
}finally{if(!stopped)server.kill('SIGTERM');await browser.close();}
