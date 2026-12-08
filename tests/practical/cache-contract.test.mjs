import test from 'node:test';import assert from 'node:assert/strict';import {readFileSync} from 'node:fs';import {resolve,dirname} from 'node:path';
test('all production practical static imports use exact cached version URLs',()=>{
 const root=process.cwd(),sw=readFileSync('service-worker.js','utf8'),cache=new Set([...sw.matchAll(/'\.\/([^']+)'/g)].map(x=>x[1]));
 const entry=readFileSync('index.html','utf8');
 for(const m of entry.matchAll(/import\(['"]\.\/(src\/practical\/[^'"]+)['"]\)/g))assert.ok(cache.has(m[1]),'uncached entry '+m[1]);
 for(const file of ['src/practical/explanation.mjs','src/practical/detail-review.mjs','src/practical/what-if.mjs','src/practical/match-policy.mjs','src/practical/drill.mjs']){
  const src=readFileSync(file,'utf8');for(const m of src.matchAll(/from\s+['"](\.[^'"]+)['"]/g)){
   const url=resolve(dirname(resolve(root,file)),m[1]).slice(root.length+1);assert.ok(cache.has(url),'uncached dependency '+url);
  }
 }
});