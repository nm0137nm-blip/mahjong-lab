import pathlib,json,hashlib,os,urllib.request
raw=pathlib.Path('/tmp/cloud-identities/development-identities.json').read_bytes()
assert hashlib.sha256(raw).hexdigest()=='bbf7e5dfef463ff1111efa44ed87fed2746fd1c00f41bd38e5ef3c2400b3527d'
ids=sorted(r['shard'] for r in json.loads(raw)['rows'] if r['namespace']=='extension')
assert len(ids)==len(set(ids))==6020
batches=[ids[:2],ids[-8:]]+[ids[2:-8][i:i+32] for i in range(0,6010,32)]
expected={f'cloud-feature-extension-{b[0]}-{b[-1]}':b for b in batches}
base='https://api.github.com/repos/nm0137nm-blip/mahjong-lab/actions/runs/46372155218'
def get(url):
 with urllib.request.urlopen(urllib.request.Request(url,headers={'Authorization':'Bearer '+os.environ['GH_TOKEN'],'Accept':'application/vnd.github+json'}),timeout=45) as r:return json.load(r)
r=get(base);assert r['head_sha']=='5c97244e22136c45d6c9a032931ccebacd86bfef' and r['status']=='completed' and r['run_attempt']==2
arts=[]
for page in range(1,5):
 a=get(base+f'/artifacts?per_page=50&page={page}');arts.extend(a['artifacts'])
assert len(arts)==185==len({x['name'] for x in arts})
assert all(not a['expired'] and a['size_in_bytes']>0 and a['digest'].startswith('sha256:') for a in arts)
missing=set(expected)-{a['name'] for a in arts}
assert missing=={f'cloud-feature-extension-{a}-{b}' for a,b in [(497,543),(2114,2157),(4666,4713),(5380,5432),(8474,8525)]}
todo=[expected[k] for k in sorted(missing)]
assert sum(map(len,todo))==160
small=[b[i:i+8] for b in todo for i in range(0,len(b),8)]
assert len(small)==20 and len(set(x for b in small for x in b))==160
with open(os.environ['GITHUB_OUTPUT'],'a') as f:f.write('matrix='+json.dumps({'include':[{'first':b[0],'last':b[-1],'shards':json.dumps(b,separators=(',',':'))} for b in small]},separators=(',',':'))+'\n')
print('REPAIR_PLAN_PASS missing=160 batches=20',flush=True)
