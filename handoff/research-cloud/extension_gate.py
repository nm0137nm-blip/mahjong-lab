import os,sys,json,hashlib,pathlib,time,urllib.request,collections
base='https://api.github.com/repos/nm0137nm-blip/mahjong-lab/actions/runs/46336901428'
def get(url):
 req=urllib.request.Request(url,headers={'Authorization':'Bearer '+os.environ['GH_TOKEN'],'Accept':'application/vnd.github+json'})
 with urllib.request.urlopen(req,timeout=30) as r:return json.load(r)
for i in range(180):
 r=get(base)
 assert r['head_sha']=='f51acb9cb2852ad2a829eb1ac956595ab522c4f6'
 if r['status']=='completed':
  assert r['conclusion']=='success','initial sweep not successful'
  break
 time.sleep(20)
else:raise RuntimeError('initial sweep still incomplete; no extension launched')
ranges=[(1,2),(3,10)]+[(i,i+31) for a,b in [(11,426),(457,1000)] for i in range(a,b+1,32)]
expected={f'cloud-feature-initial-{a}-{b}' for a,b in ranges}
assert len(expected)==32
arts=get(base+'/artifacts?per_page=100')['artifacts']
assert len(arts)==32 and {a['name'] for a in arts}==expected and all(not a['expired'] and a['size_in_bytes']>0 and a['digest'].startswith('sha256:') for a in arts)
print('INITIAL_970_SUCCESS_AND_ALL_ARTIFACTS_PRESENT',flush=True)
