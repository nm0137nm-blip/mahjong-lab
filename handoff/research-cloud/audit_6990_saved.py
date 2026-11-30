import pathlib,json,hashlib,os,urllib.request,urllib.error,zipfile,io,concurrent.futures,time,collections
base='https://api.github.com/repos/nm0137nm-blip/mahjong-lab/actions/runs/'
api='https://api.github.com/repos/nm0137nm-blip/mahjong-lab'
raw=pathlib.Path('/tmp/cloud-identities/development-identities.json').read_bytes()
identity_sha='bbf7e5dfef463ff1111efa44ed87fed2746fd1c00f41bd38e5ef3c2400b3527d'
assert hashlib.sha256(raw).hexdigest()==identity_sha
m=json.loads(raw);expected={(r['namespace'],r['shard']) for r in m['rows']};assert len(expected)==6990 and len(m['rows'])==6990
assert collections.Counter(k for k,i in expected)=={'initial':970,'extension':6020}
def retry(fn):
 for i in range(5):
  try:return fn()
  except urllib.error.HTTPError as e:
   if e.code not in (429,500,502,503,504) or i==4:raise
  except (TimeoutError,urllib.error.URLError):
   if i==4:raise
  time.sleep(2**i)
def get(url):
 def work():
  with urllib.request.urlopen(urllib.request.Request(url,headers={'Authorization':'Bearer '+os.environ['GH_TOKEN'],'Accept':'application/vnd.github+json'}),timeout=45) as r:return json.load(r)
 return retry(work)
def artifacts(run,head,count,current=False):
 r=get(base+str(run));assert r['head_sha']==head, f'run {run}: head mismatch'
 if not current:assert r['status']=='completed'
 out=[]
 for p in range(1,8):
  d=get(base+str(run)+f'/artifacts?per_page=50&page={p}');out.extend(d['artifacts'])
  if len(d['artifacts'])<50:break
 assert len(out)==count==d['total_count']==len({a['name'] for a in out})
 assert all(not a['expired'] and a['size_in_bytes']>0 and a['digest'].startswith('sha256:') for a in out)
 return out
arts=artifacts(46336901428,'f51acb9cb2852ad2a829eb1ac956595ab522c4f6',32)+artifacts(46372155218,'5c97244e22136c45d6c9a032931ccebacd86bfef',185)+artifacts(46520675822,'96356630cdfe17573407856d6269adba9355f1ec',19)+artifacts(46527725163,'cf4144b5d1e5c92f9f5c120a3097bbfbce3e90dc',8)
assert len(arts)==244==len({a['id'] for a in arts})==len({a['name'] for a in arts})
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs):return None
def verify(a):
 def work():
  req=urllib.request.Request(api+'/actions/artifacts/'+str(a['id'])+'/zip',headers={'Authorization':'Bearer '+os.environ['GH_TOKEN'],'Accept':'application/vnd.github+json'})
  try:
   with urllib.request.build_opener(NoRedirect).open(req,timeout=60) as r:b=r.read()
  except urllib.error.HTTPError as err:
   assert err.code in (301,302,303,307,308)
   loc=err.headers['Location'];assert loc.startswith('https://')
   with urllib.request.urlopen(loc,timeout=120) as r:b=r.read()
  assert len(b)==a['size_in_bytes'] and hashlib.sha256(b).hexdigest()==a['digest'][7:]
  with zipfile.ZipFile(io.BytesIO(b)) as z:
   assert set(z.namelist())=={'receipt.json','features.zip.cms'} and z.testzip() is None
   r=json.loads(z.read('receipt.json'));cms=z.read('features.zip.cms')
   assert len(cms)==r['bytes'] and hashlib.sha256(cms).hexdigest()==r['cmsSha256']
   assert r['identityManifestSha256']==identity_sha and r['featureSource']=='65d69389f045929d989e3c8a523c351e04f1b2fc'
   assert r['namespace'] in ('initial','extension') and r['columns']==637 and r['mismatch']==0
   ids=list(range(r['first'],r['last']+1)) if r['namespace']=='initial' else r['shards']
   assert ids==sorted(set(ids)) and len(ids)==r['matches'] and ids[0]==r['first'] and ids[-1]==r['last']
   assert a['name'].endswith(f"-{ids[0]}-{ids[-1]}") and a['name'].startswith('cloud-feature-'+r['namespace']+'-')
   assert all(type(r[k]) is int and r[k]>0 for k in ('matches','decisions','ordinary','files','bytes')) and type(r['reach']) is int and r['reach']>=0 and r['files']>=10
   return r
 return retry(work)
seen=set();total=collections.Counter();index=[]
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
 for a,r in zip(arts,pool.map(verify,arts)):
  ids=list(range(r['first'],r['last']+1)) if r['namespace']=='initial' else r['shards']
  keys={(r['namespace'],i) for i in ids};assert keys<=expected and not seen.intersection(keys);seen.update(keys)
  for k in ('matches','decisions','ordinary','reach','files','bytes'):total[k]+=r[k]
  index.append({'artifactId':a['id'],'name':a['name'],'archiveSha256':a['digest'][7:],'archiveBytes':a['size_in_bytes'],'cmsSha256':r['cmsSha256'],'cmsBytes':r['bytes'],'matches':r['matches']})
assert seen==expected and total['matches']==6990
out=pathlib.Path('feature-final-audit');out.mkdir(mode=0o700)
idx=json.dumps(sorted(index,key=lambda x:x['artifactId']),sort_keys=True,separators=(',',':')).encode()
(out/'feature-encrypted-archive-index.json').write_bytes(idx)
receipt={'status':'PASS','matches':6990,'initial':970,'extension':6020,'archives':244,'columns':637,'missing':0,'duplicate':0,'transportMismatch':0,'batchReportedMismatch':0,'totals':dict(total),'identityManifestSha256':identity_sha,'indexSha256':hashlib.sha256(idx).hexdigest(),'scope':'exact development-only receipt coverage and encrypted archive byte integrity; in-run feature/candidate checks reported; no decryption, no independent plaintext/model/semantic certification'}
(out/'receipt.json').write_text(json.dumps(receipt,sort_keys=True))
print('FULL_6990_FEATURE_RECEIPT_AUDIT_PASS='+json.dumps(receipt,sort_keys=True),flush=True)
