import pathlib,json,hashlib,os,urllib.request
raw=pathlib.Path('/tmp/cloud-identities/development-identities.json').read_bytes()
assert hashlib.sha256(raw).hexdigest()=='bbf7e5dfef463ff1111efa44ed87fed2746fd1c00f41bd38e5ef3c2400b3527d'
ids=sorted(r['shard'] for r in json.loads(raw)['rows'] if r['namespace']=='extension')
assert len(ids)==len(set(ids))==6020
batches=[ids[:2],ids[-8:]]+[ids[2:-8][i:i+32] for i in range(0,6010,32)]
expected={f'cloud-feature-extension-{b[0]}-{b[-1]}':b for b in batches}
base='https://api.github.com/repos/nm0137nm-blip/mahjong-lab/actions/runs/'
def get(url):
 with urllib.request.urlopen(urllib.request.Request(url,headers={'Authorization':'Bearer '+os.environ['GH_TOKEN'],'Accept':'application/vnd.github+json'}),timeout=45) as r:return json.load(r)
def artifacts(run,head,count):
 r=get(base+str(run));assert r['head_sha']==head and r['status']=='completed'
 out=[]
 for p in range(1,7):
  d=get(base+str(run)+f'/artifacts?per_page=50&page={p}')
  out.extend(d['artifacts'])
  if len(d['artifacts'])<50:break
 assert len(out)==count==d['total_count']==len({a['name'] for a in out})
 assert all(not a['expired'] and a['size_in_bytes']>0 and a['digest'].startswith('sha256:') for a in out)
 return {a['name'] for a in out}
present=artifacts(46372155218,'5c97244e22136c45d6c9a032931ccebacd86bfef',185)
assert present<=set(expected)
missing=set(expected)-present
assert len(missing)==5
todo=[expected[k] for k in sorted(missing)]
small=[b[i:i+8] for b in todo for i in range(0,len(b),8)]
repair={f'cloud-feature-extension-repair-{b[0]}-{b[-1]}':b for b in small}
done=artifacts(46520675822,'96356630cdfe17573407856d6269adba9355f1ec',19)
assert done<=set(repair)
left=set(repair)-done
assert len(left)==1
remain=repair[left.pop()]
assert remain==[2114,2115,2117,2118,2119,2120,2121,2123]
with open(os.environ['GITHUB_OUTPUT'],'a') as f:
 f.write('matrix='+json.dumps({'include':[{'first':i,'last':i,'shards':json.dumps([i])} for i in remain]},separators=(',',':'))+'\n')
print('FINAL_8_GATE_PASS exact_missing=8',flush=True)
