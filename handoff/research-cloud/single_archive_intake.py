"""One-original-at-a-time private feature intake. Real keys/plaintext stay offline.
A locally trusted output directory is required; finalization rechecks member bytes.
No model or independent semantic certification follows from this gate.
"""
import argparse, collections, hashlib, io, json, os, pathlib, shutil, subprocess, tempfile, zipfile
from private_feature_intake import IDENTITY, SOURCE, INDEX, CERT, require, sha, members, unpack_plain

TOTALS={'matches':6990,'decisions':3205698,'ordinary':35435373,'reach':230946,'files':7076}
def load_frozen(identities,index):
 raw=identities.read_bytes();require(sha(raw)==IDENTITY,'identity hash')
 rows=json.loads(raw)['rows'];allowed={(r['namespace'],r['shard']) for r in rows}
 require(len(rows)==len(allowed)==6990 and collections.Counter(n for n,i in allowed)=={'initial':970,'extension':6020},'identity coverage')
 raw=index.read_bytes();require(sha(raw)==INDEX,'ledger hash')
 rows=json.loads(raw);ledger={a['artifactId']:a for a in rows}
 require(len(rows)==len(ledger)==244 and sum(a['matches'] for a in rows)==6990,'ledger count')
 return allowed,ledger

def receipt_keys(r,a,allowed):
 require(r['identityManifestSha256']==IDENTITY and r['featureSource']==SOURCE,'receipt provenance')
 require(r['namespace'] in ('initial','extension') and r['columns']==637 and r['mismatch']==0,'receipt contract')
 ids=list(range(r['first'],r['last']+1)) if r['namespace']=='initial' else r['shards']
 require(ids==sorted(set(ids)) and len(ids)==r['matches']==a['matches'] and ids[0]==r['first'] and ids[-1]==r['last'],'receipt shard list')
 require(a['name']==f"cloud-feature-{r['namespace']}-{ids[0]}-{ids[-1]}" or (a['name'].startswith('cloud-feature-'+r['namespace']+'-') and a['name'].endswith(f"-{ids[0]}-{ids[-1]}")),'archive name')
 keys={(r['namespace'],i) for i in ids};require(keys<=allowed,'non-development identity')
 require(all(type(r[k]) is int and r[k]>0 for k in ('matches','decisions','ordinary','files','bytes')) and type(r['reach']) is int and r['reach']>=0,'receipt counts')
 require(r['cmsSha256']==a['cmsSha256'] and r['bytes']==a['cmsBytes'],'receipt CMS commitment')
 return keys

def verify_original(path,a,allowed):
 require(path.stat().st_size==a['archiveBytes'],'original size')
 with path.open('rb') as f:require(hashlib.file_digest(f,'sha256').hexdigest()==a['archiveSha256'],'original SHA')
 with zipfile.ZipFile(path) as z:
  require(members(z)=={'receipt.json','features.zip.cms'},'archive members')
  r=json.loads(z.read('receipt.json'));keys=receipt_keys(r,a,allowed)
  cms=z.read('features.zip.cms');require(len(cms)==a['cmsBytes'] and sha(cms)==a['cmsSha256'],'CMS bytes')
 return r,keys,cms

def intake(path,a,allowed,cert,key,out):
 require(not os.environ.get('GITHUB_ACTIONS'),'real intake prohibited on hosted CI')
 require(sha(cert.read_bytes())==CERT and key.is_file(),'cert/key unavailable')
 r,keys,cms=verify_original(path,a,allowed)
 dest=out/str(a['artifactId']);require(not dest.exists(),'already received; do not overwrite')
 with tempfile.TemporaryDirectory(prefix='.intake-',dir=out) as td:
  tmp=pathlib.Path(td);inp=tmp/'encrypted.cms';plain=tmp/'plain.zip';inp.write_bytes(cms)
  p=subprocess.run(['openssl','cms','-decrypt','-binary','-inform','DER','-in',str(inp),'-recip',str(cert),'-inkey',str(key),'-out',str(plain)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
  require(p.returncode==0,'CMS authentication/decryption failed')
  stage=tmp/'verified';stage.mkdir(mode=0o700)
  blob=plain.read_bytes();require(unpack_plain(blob,r,allowed,stage)==keys,'plaintext/receipt identity mismatch')
  with zipfile.ZipFile(io.BytesIO(blob)) as z:manifest=json.loads(z.read('manifest.json'))
  (stage/'intake-record.json').write_text(json.dumps({'artifact':a,'receipt':r,'manifest':manifest},sort_keys=True))
  stage.rename(dest)
 return {'status':'PASS_SINGLE_PRIVATE_INTAKE','artifactId':a['artifactId'],'matches':len(keys)}

def finalize(out,allowed,ledger):
 require(not os.environ.get('GITHUB_ACTIONS'),'real finalization prohibited on hosted CI')
 expected={str(i) for i in ledger}
 actual={p.name for p in out.iterdir()}
 require(actual==expected,'incomplete or unexpected intake directories')
 seen=set();counts=collections.Counter()
 for i,a in ledger.items():
  root=out/str(i);require(root.is_dir() and not root.is_symlink(),'invalid intake directory')
  rec=json.loads((root/'intake-record.json').read_text());require(rec['artifact']==a,'local record ledger mismatch')
  r=rec['receipt'];keys=receipt_keys(r,a,allowed);require(not seen.intersection(keys),'duplicate identity')
  m=rec['manifest'];require(m['identityManifestSha256']==IDENTITY and m['featureSource']==SOURCE and m['namespace']==r['namespace'] and m['schema']==f"cloud-{r['namespace']}-feature-batch-v1",'local manifest provenance')
  require({(m['namespace'],j) for j in m['shards']}==keys and len(m['shards'])==len(keys),'local manifest identities')
  require(all(m['audit'][k]==r[k] for k in ('matches','decisions','ordinary','reach','columns','mismatch')),'local manifest counts')
  paths={f['path'] for f in m['files']};require(len(paths)==len(m['files'])==r['files'],'local file count')
  require({str(p.relative_to(root)) for p in root.rglob('*') if p.is_file()}==paths|{'intake-record.json'},'local member coverage')
  for f in m['files']:
   name=f['path'];require(name.startswith(('results/0/','results/1/')) and name.endswith(('.npz','.npy','.json')) and all(x not in ('','.','..') for x in name.split('/')) and chr(92) not in name,'unsafe local member')
   p=root/name;require(not any(q.is_symlink() for q in [p,*p.parents] if q!=root.parent and root in [q,*q.parents]),'symlink member')
   require(p.stat().st_size==f['bytes'],'local member size')
   with p.open('rb') as h:require(hashlib.file_digest(h,'sha256').hexdigest()==f['sha256'],'local member hash')
  seen.update(keys)
  for k in TOTALS:counts[k]+=r[k]
 require(seen==allowed and dict(counts)==TOTALS,'global coverage/totals')
 return {'status':'PASS_SINGLE_ARCHIVE_PRIVATE_INTAKE_TOTALS','archives':len(ledger),'counts':dict(counts),'scope':'locally trusted prior authenticated intake records and byte recheck; not independent feature/model certification'}

def main():
 p=argparse.ArgumentParser()
 for k in ('identities','index'):p.add_argument('--'+k,type=pathlib.Path,required=True)
 for k in ('archive','cert','key','out'):p.add_argument('--'+k,type=pathlib.Path)
 p.add_argument('--artifact-id',type=int);p.add_argument('--ciphertext-only',action='store_true');p.add_argument('--finalize',action='store_true')
 a=p.parse_args();os.umask(0o077);allowed,ledger=load_frozen(a.identities,a.index)
 if a.finalize:
  require(a.out is not None and not a.ciphertext_only and a.archive is None,'finalize arguments')
  result=finalize(a.out,allowed,ledger)
 else:
  require(a.archive is not None and a.artifact_id in ledger,'single archive arguments');entry=ledger[a.artifact_id]
  if a.ciphertext_only:
   r,keys,_=verify_original(a.archive,entry,allowed);result={'status':'PASS_SINGLE_CIPHERTEXT_ONLY','artifactId':a.artifact_id,'matches':len(keys)}
  else:
   require(all(x is not None for x in (a.cert,a.key,a.out)),'private intake arguments')
   require(not os.environ.get('GITHUB_ACTIONS'),'real intake prohibited on hosted CI')
   a.out.mkdir(mode=0o700,exist_ok=True);result=intake(a.archive,entry,allowed,a.cert,a.key,a.out)
 print(json.dumps(result,sort_keys=True))
if __name__=='__main__':main()
