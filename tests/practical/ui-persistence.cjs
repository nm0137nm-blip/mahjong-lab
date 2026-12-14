// Fresh ephemeral browser context. All selections go through normal UI;
// synthetic test data remains only in this isolated context, never user storage.
const {chromium}=require('/tmp/probe/node_modules/playwright-core');
const assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:'/usr/bin/google-chrome',args:['--no-sandbox','--disable-dev-shm-usage']});
 try{
 const ctx=await browser.newContext({viewport:{width:393,height:852}}),page=await ctx.newPage();
 const errors=[],origins=[];page.on('pageerror',e=>errors.push(String(e)));page.on('request',r=>{if(new URL(r.url()).origin!=='http://127.0.0.1:8788')origins.push(r.url());});
 await page.addInitScript(()=>{let s=20261205;Math.random=()=>{s=(Math.imul(s,1664525)+1013904223)>>>0;return s/4294967296;};});
 await page.goto('http://127.0.0.1:8788/index.html',{waitUntil:'load'});
 await page.waitForFunction(()=>typeof window.MahjongLabS42Debug==='function');
 await page.locator('#mortalModelFile').setInputFiles('/tmp/lab-model.onnx');
 await page.waitForFunction(()=>MahjongLabS42Debug().ready&&MahjongLabPracticalAudit().summary,{}, {timeout:120000});
 await page.locator('input[name="recordMode"][value="free"]').check();
 await page.locator('input[name="length"][value="1"]').check();
 await page.locator('#startBtn').click();await page.locator('#gameScreen:not(.hidden)').waitFor();
 await page.locator('#speedSelect').selectOption('300');
 const deadline=Date.now()+480000;
 while(Date.now()<deadline){
   const d=await page.evaluate(()=>MahjongLabDebug.state());if(d.finished)break;
   const acted=await page.evaluate(()=>{
    const visible=e=>!!e&&e.getClientRects().length>0&&!e.disabled;
    const first=(sel)=>[...document.querySelectorAll(sel)].find(visible);
    let b;
    if(visible(document.querySelector('#resultOverlay')))b=first('#continueBtn');
    else if(visible(document.querySelector('#drawPreview')))b=first('#drawScoresBtn');
    else if(visible(document.querySelector('#callTray')))b=first('#callTrayOptions .important')||first('#callTrayOptions .pass');
    else if(document.querySelector('#turnHint')?.textContent==='捨てる牌をタップ')b=first('#actionBar .important')||first('#myHand button:not(:disabled)');
    if(!b)return false;b.click();return true;
   });
   await page.waitForTimeout(acted?100:60);
 }
 await page.waitForFunction(()=>MahjongLabS42Debug().pending===0,{}, {timeout:60000});
 const result=await page.evaluate(()=>({audit:MahjongLabPracticalAudit(),cpu:MahjongLabMortalCpuAudit(),log:JSON.parse(localStorage.getItem('mahjonglab-practical-last-match-v1')||'null'),history:JSON.parse(localStorage.getItem('mahjonglab-practical-reference-history-v1')||'[]')}));
 assert.equal(result.audit.complete,true);assert.equal(result.audit.synthetic,false);assert.equal(result.cpu.fallbacks,0);assert.ok(result.log?.complete);assert.ok(result.log.result?.hands>0);assert.ok([1,2,3,4].includes(result.log.result.rank));assert.ok(result.history.find(x=>x.id===result.log.matchId)?.result?.hands>0);assert.equal(result.log.policy.formalEligible,false);assert.ok(result.log.versions.encoderSha256);assert.ok(result.history.some(x=>x.id===result.log.matchId&&x.mode==='free'));assert.ok(result.audit.summary.referenceMetrics.count>0);assert.ok((await page.locator('#s42EndSummary').innerText()).includes('Mortal Rating'));assert.ok(result.log.decisions.some(x=>x.review?.scene&&x.evaluation.status==='ok'));
 console.log('UI_PERSISTENCE='+JSON.stringify({rounds:result.audit.rounds,decisions:result.audit.summary.total,valid:result.audit.summary.valid,cpu:result.cpu.decisions,bytes:JSON.stringify(result.log).length}));
 await page.reload({waitUntil:'load'});await page.waitForFunction(()=>typeof MahjongLabPracticalAudit==='function'&&!!MahjongLabPracticalAudit().summary);
 await page.locator('#statsRecordMode').selectOption('free');await page.locator('#statsEast').click();assert.ok((await page.locator('#statsCoverage').innerText()).includes('完了対局 1戦 ／ 順位・局別成績の取得 1戦'));assert.ok((await page.locator('#homeStats').innerText()).includes('平均順位'));assert.ok((await page.locator('#detailStats').innerText()).includes('和了率'));await page.locator('#statsRecordMode').selectOption('real');assert.ok((await page.locator('#statsCoverage').innerText()).includes('完了対局 0戦'));await page.locator('#practicalLastReplayBtn').click();await page.locator('#s42ReviewOverlay:not(.hidden)').waitFor();
 const eligible=result.log.decisions.filter(x=>x.review?.scene).findIndex(x=>x.evaluation.status==='ok'&&x.coreLegal.length>1);
 assert.ok(eligible>=0);await page.locator('#s42ReviewBody select').selectOption(String(eligible));
 assert.ok((await page.locator('#s42ReviewBody').innerText()).includes('ΔQ'));
 await page.getByRole('button',{name:'マイ何切るに追加',exact:true}).click();
 await page.locator('#s42ReviewClose').click();
 await page.locator('#practicalDrillBtn').click();
 await page.locator('#practicalDrillArea .action-btn').first().click();
 const deck=await page.evaluate(()=>JSON.parse(localStorage.getItem('mahjonglab-practical-drills-v1')||'[]'));
 assert.equal(deck.length,1);assert.equal(deck[0].schema,3);assert.equal(deck[0].attempts,1);assert.ok(deck[0].due>Date.now());assert.equal(deck[0].source.policy.mode,'free');assert.ok(Number.isFinite(deck[0].lastGap));await page.getByRole('button',{name:'次の復習',exact:true}).click();assert.ok((await page.locator('#practicalDrillArea').innerText()).includes('復習期限の問題なし'));
 await page.locator('#practicalHistoryBtn').click();assert.ok((await page.locator('#practicalHistoryArea').innerText()).includes('正式'));assert.ok((await page.locator('#practicalHistoryArea').innerText()).includes('Mortal Rating'));
 assert.deepEqual(errors,[]);assert.deepEqual(origins,[]);
 console.log('UI_ARCHIVE_DRILL_PASS');
 await ctx.close();
 }finally{await browser.close();}
})().catch(e=>{console.error(e.stack||e);process.exit(1)});
