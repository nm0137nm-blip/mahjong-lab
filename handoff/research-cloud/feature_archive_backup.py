import os,hashlib,json,pathlib,zipfile,io,urllib.request,urllib.error,concurrent.futures,time
root='https://api.github.com/repos/nm0137nm-blip/mahjong-lab'
raw=pathlib.Path('/tmp/feature-audit/feature-encrypted-archive-index.json').read_bytes()
assert hashlib.sha256(raw).hexdigest()=='7bf72820ed09ec80c4caa7e15dd242569382e8b156699734d4e8ddd1cc56c54e'
idx=json.loads(raw);assert len(idx)==len({a['artifactId'] for a in idx})==244 and sum(a['matches'] for a in idx)==6990
identity='bbf7e5dfef463ff1111efa44ed87fed2746fd1c00f41bd38e5ef3c2400b3527d'
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs):return None
def download(a):
 for attempt in range(5):
  try:
   req=urllib.request.Request(root+'/actions/artifacts/'+str(a['artifactId'])+'/zip',headers={'Authorization':'Bearer '+os.environ['GH_TOKEN'],'Accept':'application/vnd.github+json'})
   try:
    with urllib.request.build_opener(NoRedirect).open(req,timeout=60) as r:b=r.read()
   except urllib.error.HTTPError as e:
    if e.code not in (301,302,303,307,308):raise
    loc=e.headers['Location'];assert loc.startswith('https://')
    with urllib.request.urlopen(loc,timeout=120) as r:b=r.read()
   assert len(b)==a['archiveBytes'] and hashlib.sha256(b).hexdigest()==a['archiveSha256']
   with zipfile.ZipFile(io.BytesIO(b)) as z:
    assert set(z.namelist())=={'receipt.json','features.zip.cms'} and z.testzip() is None
    r=json.loads(z.read('receipt.json'));cms=z.read('features.zip.cms')
    assert r['identityManifestSha256']==identity and r['columns']==637 and r['mismatch']==0
    assert len(cms)==a['cmsBytes']==r['bytes'] and hashlib.sha256(cms).hexdigest()==a['cmsSha256']==r['cmsSha256'] and r['matches']==a['matches']
   return a,b
  except (TimeoutError,urllib.error.URLError) as e:
   if attempt==4:raise
   time.sleep(2**attempt)
groups=[[] for _ in range(6)];sizes=[0]*6
for a in sorted(idx,key=lambda a:-a['archiveBytes']):
 i=min(range(6),key=lambda i:sizes[i]);groups[i].append(a);sizes[i]+=a['archiveBytes']
assert max(sizes)<500_000_000
out=pathlib.Path('feature-backup');out.mkdir(mode=0o700)
parts=[]
for i,group in enumerate(groups,1):
 p=out/f'mahjong_features_6990_part{i:02d}.zip'
 with zipfile.ZipFile(p,'w',compression=zipfile.ZIP_STORED,allowZip64=True) as z:
  with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
   for start in range(0,len(group),6):
    for a,b in pool.map(download,group[start:start+6]):z.writestr(f"originals/{a['artifactId']}_{a['name']}.zip",b)
  z.writestr('index.json',json.dumps({'schema':'feature-archive-backup-v1','part':i,'parts':6,'sourceAuditRun':46535475785,'sourceIndexSha256':hashlib.sha256(raw).hexdigest(),'entries':group,'scope':'development only, encrypted archives; no recovery key included'},sort_keys=True))
 with zipfile.ZipFile(p) as z:assert z.testzip() is None
 with p.open('rb') as f:h=hashlib.file_digest(f,'sha256').hexdigest()
 parts.append({'name':p.name,'sha256':h,'bytes':p.stat().st_size,'archives':len(group),'matches':sum(a['matches'] for a in group)})
assert sum(a['matches'] for a in parts)==6990 and sum(a['archives'] for a in parts)==244
receipt={'status':'PASS','matches':6990,'archives':244,'parts':parts,'scope':'verified encrypted backup packaging only; no plaintext, no key, no modeling'}
(out/'backup-index.json').write_text(json.dumps(receipt,indent=2))
print('FEATURE_BACKUP_PASS='+json.dumps(receipt),flush=True)
