"""Frozen 6990 development-only replay plan; no QA/confirmation or model fitting."""
import hashlib,json,pathlib,os
MANIFEST='bbf7e5dfef463ff1111efa44ed87fed2746fd1c00f41bd38e5ef3c2400b3527d'
def req(b,m):
 if not b:raise ValueError(m)
def digest(x):return hashlib.sha256(json.dumps(x,separators=(',',':')).encode()).hexdigest()
def load():
 raw=pathlib.Path('/tmp/cloud-identities/development-identities.json').read_bytes()
 req(hashlib.sha256(raw).hexdigest()==MANIFEST,'identity digest')
 rows=json.loads(raw)['rows'];req(len(rows)==6990,'identity count')
 groups={k:sorted(r['shard'] for r in rows if r['namespace']==k) for k in ('initial','extension')}
 req(len(groups['initial'])==970 and len(groups['extension'])==6020,'namespace counts')
 req(groups['initial']==[i for i in range(1,1001) if not 427<=i<=456],'initial identity')
 req(len(set(groups['extension']))==6020 and all(11<=i<=9030 for i in groups['extension']),'extension identity')
 return groups
def partition(a,n):
 return [a[i*len(a)//n:(i+1)*len(a)//n] for i in range(n)]
def make():
 g=load();blocks=[]
 for namespace,parts in [('initial',[g['initial'][:100]]+partition(g['initial'][100:],6)),('extension',partition(g['extension'],41))]:
  for a in parts:
   req(100<=len(a)<=150,'block size')
   blocks.append({'block':f'{namespace}-{a[0]}-{a[-1]}','namespace':namespace,'shards':json.dumps(a,separators=(',',':')),'matches':len(a),'identityDigest':digest(a)})
 req(len(blocks)==48 and sum(b['matches'] for b in blocks)==6990,'plan count')
 for k in g:
  req([x for b in blocks if b['namespace']==k for x in json.loads(b['shards'])]==g[k],'coverage')
 return blocks
if __name__=='__main__':
 b=make()
 with open(os.environ['GITHUB_OUTPUT'],'a') as f:
  f.write('pilot='+json.dumps({'include':b[:1]},separators=(',',':'))+'\n')
  f.write('bulk='+json.dumps({'include':b[1:]},separators=(',',':'))+'\n')
 print('COMPUTE_PLAN_PASS '+json.dumps({'blocks':len(b),'matches':6990,'pilot':100,'bulk':6890,'scope':'fixed development only; all subsequent blocks gated on pilot transport, not model results'}))
