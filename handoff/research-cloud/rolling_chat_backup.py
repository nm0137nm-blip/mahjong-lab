import os,json,hashlib,zipfile,urllib.request,urllib.error,concurrent.futures,pathlib,time,io
root="https://api.github.com/repos/nm0137nm-blip/mahjong-lab"
token=os.environ["GH_TOKEN"]
def retry(fn):
 for n in range(5):
  try:return fn()
  except urllib.error.HTTPError as e:
   if e.code not in (429,500,502,503,504) or n==4:raise
  except (TimeoutError,urllib.error.URLError):
   if n==4:raise
  time.sleep(2**n)
def get(url):
 def work():
  with urllib.request.urlopen(urllib.request.Request(url,headers={"Authorization":"Bearer "+token,"Accept":"application/vnd.github+json"}),timeout=45) as r:return json.load(r)
 return retry(work)
def pages(run):
 out=[]
 for p in range(1,5):
  r=get(root+f"/actions/runs/{run}/artifacts?per_page=50&page={p}")
  out+=r["artifacts"]
  if len(r["artifacts"])<50:break
 assert len(out)==r["total_count"]==len({a["id"] for a in out})
 return out
audit=get(root+"/actions/runs/46355943980")
assert audit["conclusion"]=="success" and audit["head_sha"]=="f907ebf5a9bc4f7bbf570217053f57f69c70029b"
idx=pathlib.Path("/tmp/audit-index/encrypted-archive-index.json").read_bytes()
assert hashlib.sha256(idx).hexdigest()=="e9c37805e1aaa559b92b7b2be804d042266ca57ea9c0867c0d2bcfc102b3dbd9"
ledger={a["id"]:a for a in json.loads(idx)}
assert len(ledger)==375
arts=pages(45709695837)+pages(46337486983)
assert len(arts)==188 and len({a["id"] for a in arts})==188
for a in arts:
 assert not a["expired"] and a["digest"].startswith("sha256:") and a["name"].startswith("tenhou-corpus-rolling-20000-")
 assert all(a[k]==ledger[a["id"]][k] for k in ("id","name","digest","size_in_bytes"))
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs):return None
def download(a):
 def work():
  req=urllib.request.Request(root+"/actions/artifacts/"+str(a["id"])+"/zip",headers={"Authorization":"Bearer "+token,"Accept":"application/vnd.github+json"})
  try:
   with urllib.request.build_opener(NoRedirect).open(req,timeout=60) as r:b=r.read()
  except urllib.error.HTTPError as e:
   assert e.code in (301,302,303,307,308)
   loc=e.headers["Location"];assert loc.startswith("https://")
   with urllib.request.urlopen(loc,timeout=120) as r:b=r.read()
  assert len(b)==a["size_in_bytes"] and hashlib.sha256(b).hexdigest()==a["digest"][7:]
  with zipfile.ZipFile(io.BytesIO(b)) as z:
   assert z.testzip() is None and len(z.namelist())==2
   cms,=[n for n in z.namelist() if n.endswith(".cms")]
   s=json.loads(z.read("summary.json"))
   assert hashlib.sha256(z.read(cms)).hexdigest()==s["encryptedSha256"]
   rows=s["rows"];assert len(rows)==s["completed"] and rows
   ids=[r["shard"] for r in rows]
   assert all(r["fallbacks"]==0 for r in rows)
   return a,b,ids
 return retry(work)
out=pathlib.Path("backup-output");out.mkdir(mode=0o700)
# Four independent ZIP files each below 400MB, to fit connector transfer limit.
arts.sort(key=lambda a:(int(a["name"].split("-")[-2]),int(a["name"].split("-")[-1]),a["id"]))
total=sum(a["size_in_bytes"] for a in arts)
groups=[[],[],[],[]];size=[0,0,0,0]
for a in arts:
 k=min(range(4),key=lambda i:size[i])
 groups[k].append(a);size[k]+=a["size_in_bytes"]
assert sum(size)==total and max(size)<400_000_000
seen=set();files=[]
for n,group in enumerate(groups,1):
 dest=out/f"mahjong_10001-20000_encrypted_part{n:02d}.zip"
 entries=[]
 with zipfile.ZipFile(dest,"w",compression=zipfile.ZIP_STORED,allowZip64=True) as z:
  with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
   # Batch downloads to bound memory.
   for i in range(0,len(group),6):
    for a,b,ids in pool.map(download,group[i:i+6]):
     assert not seen.intersection(ids);seen.update(ids)
     name=f'originals/{a["id"]}_{a["name"]}.zip'
     z.writestr(name,b)
     entries.append({"path":name,"artifactId":a["id"],"sha256":a["digest"][7:],"bytes":len(b),"matches":len(ids)})
  z.writestr("index.json",json.dumps({"schema":"rolling-original-backup-v1","part":n,"parts":4,"entries":entries,"namespace":"mahjong-lab:tenhou-corpus-rolling-20000:20261126:v1","auditRun":46355943980,"sourceArchiveIndexSha256":"e9c37805e1aaa559b92b7b2be804d042266ca57ea9c0867c0d2bcfc102b3dbd9","recovery":"Preserve original private recipient key separately; fixed holdout split must be reconstructed before research. Do not open confirmation outcomes."},sort_keys=True))
 with zipfile.ZipFile(dest) as z:assert z.testzip() is None
 h=hashlib.file_digest(dest.open("rb"),"sha256").hexdigest()
 files.append({"name":dest.name,"sha256":h,"bytes":dest.stat().st_size,"archives":len(entries),"matches":sum(e["matches"] for e in entries)})
assert seen==set(range(1,10001)) and sum(f["matches"] for f in files)==10000
receipt={"status":"PASS","matches":10000,"archives":188,"originalBytes":total,"parts":files,"split":{"development":8667,"confirmation":1333},"scope":"encrypted original archives, hashes and exact coverage; no decryption or keys"}
(out/"backup-index.json").write_text(json.dumps(receipt,indent=2))
print("ROLLING_CHAT_BACKUP_PASS="+json.dumps(receipt),flush=True)
