"""Read-only metadata audit. No download/decryption, no token or per-match data in logs."""
import json,os,urllib.request,collections,re,importlib.util,urllib.error,time
_original_urlopen=urllib.request.urlopen
def retry_urlopen(*args,**kwargs):
 for attempt in range(5):
  try:return _original_urlopen(*args,**kwargs)
  except urllib.error.HTTPError as e:
   if e.code not in (429,500,502,503,504) or attempt==4:raise
   time.sleep(2**attempt)
  except (TimeoutError,urllib.error.URLError):
   if attempt==4:raise
   time.sleep(2**attempt)
urllib.request.urlopen=retry_urlopen
base="https://api.github.com/repos/nm0137nm-blip/mahjong-lab/actions/runs/45530376491"
spec=importlib.util.spec_from_file_location("split","handoff/learning-extension-split.py")
split=importlib.util.module_from_spec(spec);spec.loader.exec_module(split);parts=split.split()
def get(url):
 assert url.startswith(base+"/") or url==base
 req=urllib.request.Request(url,headers={"Authorization":"Bearer "+os.environ["GH_TOKEN"],"Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28"})
 with urllib.request.urlopen(req,timeout=30) as r:return json.load(r)
def all_pages(endpoint,key):
 out=[];page=1
 while True:
  data=get(base+"/"+endpoint+("?filter=latest&" if key=="jobs" else "?")+"per_page=100&page="+str(page))
  batch=data[key];out.extend(batch)
  if len(batch)<100:break
  page+=1;assert page<=10
 assert len({x["id"] for x in out})==len(out)
 # Counts may change while a run is active; refuse inconsistent snapshot.
 assert len(out)==data["total_count"]
 return out
# Artifact creation may cross a pagination boundary. Require an identical artifact snapshot twice, or fail closed.
jobs=all_pages("jobs","jobs");arts=all_pages("artifacts","artifacts")
arts_check=all_pages("artifacts","artifacts")
assert sorted((a["id"],a["name"],a["expired"],a.get("digest")) for a in arts)==sorted((a["id"],a["name"],a["expired"],a.get("digest")) for a in arts_check)
ranges=[(n,n+1) for n in range(1,11,2)]+[(n,min(n+63,9030)) for n in range(11,9031,64)]
expected={f'{"pilot" if a<=10 else "bulk"} ({a}, {b})':(a,b) for a,b in ranges}
assert len(expected)==146
byname={}
for j in jobs:
 assert j["name"] not in byname
 byname[j["name"]]=j
assert set(byname)<=set(expected)|{"rule_qa"}
artifact_names=collections.defaultdict(list)
for a in arts:
 if not a["expired"] and a["size_in_bytes"]>0:artifact_names[a["name"]].append(a)
confirmed=set();missing=[];unmatched=[];nominal=set()
for name,(a,b) in expected.items():
 an=f"tenhou-corpus-extension-{a}-{b}"
 ok=artifact_names.get(an,[])
 assert len(ok)<=1
 if ok:nominal.update(range(a,b+1))
 if byname.get(name,{}).get("conclusion")=="success":
  if ok:confirmed.update(range(a,b+1))
  else:missing.append(name)
 elif ok:unmatched.append(an)
assert set(artifact_names)<=set(f"tenhou-corpus-extension-{a}-{b}" for a,b in ranges)
assert len(jobs)==147
import hashlib
split_hash=hashlib.sha256(json.dumps(parts,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode("utf-8")).hexdigest()
assert split_hash=="04d92496cfec64cbc02fe971ab4cdebff2c81859716b1ad2e865da05f5bd6d06"
status=collections.Counter((j.get("conclusion") or j["status"]) for j in jobs)
print("EXTENSION_FULL_METADATA="+json.dumps({"split_hash":split_hash,"expected_jobs":147,"returned_jobs":len(jobs),"job_status":status,"failed_jobs":[{"id":j["id"],"name":j["name"],"conclusion":j.get("conclusion")} for j in jobs if j.get("conclusion") in ("failure","cancelled","timed_out","action_required")],"active_artifacts":sum(map(len,artifact_names.values())),"confirmed_extension_range":len(confirmed),"cumulative_saved_lower":970+len(confirmed),"nominal_range":970+len(nominal),"missing_success_artifact":missing,"artifact_without_success":unmatched,"partition_saved":{k:len(confirmed.intersection(parts[k])) for k in ("qa","development","confirmation")},"scope":"metadata only; local content intake is tracked separately"},ensure_ascii=False,sort_keys=True))

# Final immutable archive audit: read encrypted transport + summaries, never decrypt.
import io,zipfile,concurrent.futures,urllib.error
root="https://api.github.com/repos/nm0137nm-blip/mahjong-lab"
assert status=={"success":145,"failure":2}, dict(status)
assert {j["id"] for j in jobs if j["conclusion"]=="failure"}=={138925873673,138925887544}
assert not missing and set(unmatched)=={"tenhou-corpus-extension-2763-2826","tenhou-corpus-extension-7819-7882"}
assert len(arts)==146 and len(nominal)==9030
def api(url):
 assert url.startswith(root+"/")
 req=urllib.request.Request(url,headers={"Authorization":"Bearer "+os.environ["GH_TOKEN"],"Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28"})
 with urllib.request.urlopen(req,timeout=30) as r:return json.load(r)
repair=api(root+"/actions/runs/45571397958/artifacts")["artifacts"]
assert len(repair)==1 and repair[0]["id"]==15003311615 and repair[0]["name"]=="tenhou-corpus-extension-repair-2818-2826"
assert api(root+"/actions/runs/45571397958")["conclusion"]=="success"
assert api(root+"/actions/runs/45530376491")["status"]=="completed"
initial=api(root+"/actions/runs/45502831152/artifacts?per_page=100")["artifacts"]
initial+=api(root+"/actions/runs/45519978000/artifacts?per_page=100")["artifacts"]
initial_ids={14971366545,14971399453,14971649913,14971951565,14972624707,14972715804,14972775190,14973544851,14973736153,14973742025,14974245227,14974368683,14974429594,14974549341,14974792896,14974948260,14975010585,14975253194,14975256115,14975556946,14976101238,14976103514,14976479124,14976569071,14976858806,14977378284,14977491525,14977530021,14977637945,14977854742,14977909336,14977935465,14978990467,14979273901,14979394486,14979396507}
initial=[a for a in initial if a["id"] in initial_ids]
assert len(initial)==36 and {a["id"] for a in initial}==initial_ids
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs): return None
def download(a):
 assert not a["expired"] and a["digest"].startswith("sha256:") and a["size_in_bytes"]>0
 url=root+"/actions/artifacts/"+str(a["id"])+"/zip"
 req=urllib.request.Request(url,headers={"Authorization":"Bearer "+os.environ["GH_TOKEN"],"Accept":"application/vnd.github+json"})
 try:
  with urllib.request.build_opener(NoRedirect).open(req,timeout=60) as r:b=r.read()
 except urllib.error.HTTPError as e:
  assert e.code in (301,302,303,307,308)
  loc=e.headers["Location"];assert loc.startswith("https://")
  with urllib.request.urlopen(urllib.request.Request(loc),timeout=90) as r:b=r.read()
 assert len(b)==a["size_in_bytes"] and hashlib.sha256(b).hexdigest()==a["digest"][7:]
 with zipfile.ZipFile(io.BytesIO(b)) as z:
  assert z.testzip() is None and len(z.namelist())==2
  cms,=[n for n in z.namelist() if n.endswith(".cms")]
  s=json.loads(z.read("summary.json"))
  assert hashlib.sha256(z.read(cms)).hexdigest()==s["encryptedSha256"]
  rows=s["rows"];assert len(rows)==s["completed"] and rows
  for r in rows:
   assert r["fallbacks"]==0 and r["ruleProfile"]=="tenhou-ranked-4p-red-hanchan-v1"
   assert set(r["files"])=={"public.json","paipu.json","oracle.json","wallOrder.json","reference.json","manifest.json"}
   assert all(re.fullmatch("[0-9a-f]{64}",h) for h in r["files"].values())
   assert re.fullmatch("[0-9a-f]{64}",r["logHash"])
  actual=[r["shard"] for r in rows]
  if a["name"].startswith("tenhou-corpus-extension-"):
   span=re.search(r"(\d+)-(\d+)$",a["name"]);assert span
   assert (s["first"],s["last"])==tuple(map(int,span.groups()))
  assert actual==list(range(s["first"],s["first"]+s["completed"])) and s["planned"]==s["last"]-s["first"]+1
  if a["id"] in (14975010585,15000888076,15040921816):
   expected_partial={14975010585:1,15000888076:55,15040921816:50}
   assert s["failed"] and s["completed"]==expected_partial[a["id"]]
  else:assert s["failed"] is None and s["completed"]==s["planned"]
  return rows,len(b)
all_arts=initial+arts+repair
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
 res=list(pool.map(download,all_arts))
old=[r for rs,_ in res[:len(initial)] for r in rs]
new=[r for rs,_ in res[len(initial):] for r in rs]
assert sorted(r["shard"] for r in old)==[i for i in range(1,1001) if not 427<=i<=456]
assert sorted(r["shard"] for r in new)==[i for i in range(1,9031) if not 7869<=i<=7882]
pre=old+new
assert len(pre)==9986 and len({r["seed"] for r in pre})==9986 and len({r["logHash"] for r in pre})==9986
print("EXISTING_9986_ENCRYPTED_ARCHIVE_AUDIT="+json.dumps({"matches":len(pre),"archives":len(all_arts),"archive_bytes":sum(n for _,n in res),"missing":14,"seed_duplicates":0,"loghash_duplicates":0,"recorded_files":59916,"scope":"encrypted transport plus summary commitments only; no decryption"}),flush=True)
import time
repair2_url=root+"/actions/runs/45704583778"
for attempt in range(80):
 run=api(repair2_url)
 if run["status"]=="completed":break
 time.sleep(15)
else:raise RuntimeError("second repair not complete within audit wait limit")
assert run["head_sha"]=="a9701894a27322e8c8521513fe75c9187039eee8"
assert run["conclusion"]=="success"
repair2=api(repair2_url+"/artifacts?per_page=100")["artifacts"]
assert len(repair2)==4 and {a["name"] for a in repair2}=={f"tenhou-corpus-extension-repair-{a}-{b}" for a,b in [(7869,7872),(7873,7876),(7877,7880),(7881,7882)]}
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
 res2=list(pool.map(download,repair2))
new.extend(r for rs,_ in res2 for r in rs)
all_arts.extend(repair2);res.extend(res2)
assert sorted(r["shard"] for r in new)==list(range(1,9031))
both=old+new
assert len(both)==10000 and len({r["seed"] for r in both})==10000 and len({r["logHash"] for r in both})==10000
print("FULL_ENCRYPTED_ARCHIVE_AUDIT="+json.dumps({"status":"PASS","matches":10000,"initial":len(old),"extension":len(new),"archives":len(all_arts),"archive_bytes":sum(n for _,n in res),"archive_sha_crc_cms_hash_mismatch":0,"seed_duplicates":0,"loghash_duplicates":0,"missing_shards":0,"recorded_files":60000,"split":{k:len(parts[k])+(970 if k=="development" else 0) for k in ("qa","development","confirmation")},"scope":"outer archives and summary metadata only; no decryption, independent content validation not performed"},sort_keys=True))

# Only development identities are exported; no confirmation or QA rows, no raw data.
from pathlib import Path
dev_ids=set(parts["development"])
def identity(r,namespace):
 return {"namespace":namespace,"shard":r["shard"],"seed":r["seed"],"logHash":r["logHash"],"paipuSha256":r["files"]["paipu.json"],"wallSha256":r["files"]["wallOrder.json"]}
manifest=[identity(r,"initial") for r in old]+[identity(r,"extension") for r in new if r["shard"] in dev_ids]
manifest.sort(key=lambda r:(r["namespace"],r["shard"]))
assert len(manifest)==6990 and len({(r["namespace"],r["shard"]) for r in manifest})==6990
assert {r["shard"] for r in manifest if r["namespace"]=="extension"}==dev_ids
assert not dev_ids.intersection(parts["confirmation"]+parts["qa"])
# Verify partial archive prefixes of second corpus separately (no decryption).
rolling=[(15071174802,651,714,26),(15091401737,4939,5002,1),(15093651084,5387,5450,3),(15094459982,5771,5834,24),(15119967352,8779,8842,43)]
missing_ranges=[]
for aid,first,last,count in rolling:
 a=api(root+"/actions/artifacts/"+str(aid))
 assert a["workflow_run"]["id"]==45709695837 and a["name"]==f"tenhou-corpus-rolling-20000-{first}-{last}"
 # Reuse authenticated download logic, but allow known partials via explicit verification below.
 assert not a["expired"] and a["digest"].startswith("sha256:")
 req=urllib.request.Request(root+"/actions/artifacts/"+str(aid)+"/zip",headers={"Authorization":"Bearer "+os.environ["GH_TOKEN"],"Accept":"application/vnd.github+json"})
 try:
  with urllib.request.build_opener(NoRedirect).open(req,timeout=60) as response:b=response.read()
 except urllib.error.HTTPError as err:
  assert err.code in (301,302,303,307,308)
  loc=err.headers["Location"];assert loc.startswith("https://")
  with urllib.request.urlopen(urllib.request.Request(loc),timeout=90) as response:b=response.read()
 assert len(b)==a["size_in_bytes"] and hashlib.sha256(b).hexdigest()==a["digest"][7:]
 with zipfile.ZipFile(io.BytesIO(b)) as z:
  assert z.testzip() is None and len(z.namelist())==2
  cms,=[n for n in z.namelist() if n.endswith(".cms")]
  s=json.loads(z.read("summary.json"))
  assert hashlib.sha256(z.read(cms)).hexdigest()==s["encryptedSha256"]
  assert (s["first"],s["last"],s["completed"],s["planned"])==(first,last,count,last-first+1)
  assert s["failed"] and [r["shard"] for r in s["rows"]]==list(range(first,first+count))
  assert all(r["fallbacks"]==0 for r in s["rows"])
 missing_ranges.append([first+count,last])
assert sum(b-a+1 for a,b in missing_ranges)==223
output=Path("cloud-identity-output");output.mkdir(mode=0o700)
raw=json.dumps({"schema":"cloud-development-identity-v1","splitHash":split_hash,"rows":manifest},sort_keys=True,separators=(",",":")).encode()
(output/"development-identities.json").write_bytes(raw)
receipt={"development":6990,"qaExported":0,"confirmationExported":0,"manifestSha256":hashlib.sha256(raw).hexdigest(),"rollingPartialVerified":97,"rollingMissingRanges":missing_ranges,"rollingMissing":223,"scope":"encrypted archive commitments, not content or feature certification"}
(output/"receipt.json").write_text(json.dumps(receipt,sort_keys=True))
print("CLOUD_IDENTITY_MANIFEST_PASS="+json.dumps(receipt,sort_keys=True),flush=True)
