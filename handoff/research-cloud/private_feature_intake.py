"""Private offline feature intake. Never run real keys or plaintext on hosted CI."""
import argparse, collections, hashlib, io, json, os, pathlib, subprocess, tempfile, zipfile
IDENTITY='bbf7e5dfef463ff1111efa44ed87fed2746fd1c00f41bd38e5ef3c2400b3527d'
SOURCE='65d69389f045929d989e3c8a523c351e04f1b2fc'
INDEX='7bf72820ed09ec80c4caa7e15dd242569382e8b156699734d4e8ddd1cc56c54e'
CERT='1debc2c919b3279acb0281e625b4fdb355454e713e45ca2357b9492a213cfd7a'
def require(condition,message):
 if not condition:raise ValueError(message)
def sha(b):return hashlib.sha256(b).hexdigest()
def members(z):
 names=z.namelist()
 require(len(names)==len(set(names)),'duplicate zip member')
 require(all(not n.startswith('/') and '\\' not in n and all(p not in ('','..','.') for p in n.split('/')) for n in names),'unsafe member path')
 require(z.testzip() is None,'zip CRC')
 return set(names)
def unpack_plain(blob,receipt,allowed,out):
 with zipfile.ZipFile(io.BytesIO(blob)) as z:
  names=members(z);m=json.loads(z.read('manifest.json'))
  ns=receipt['namespace'];ids=m['shards']
  require(ns in ('initial','extension') and m['schema']==f'cloud-{ns}-feature-batch-v1','manifest schema')
  require(m['namespace']==ns and m['identityManifestSha256']==IDENTITY and m['featureSource']==SOURCE,'provenance')
  require(ids==sorted(set(ids)) and len(ids)==receipt['matches'] and ids[0]==receipt['first']==m['first'] and ids[-1]==receipt['last']==m['last'],'shard range')
  require(ids==receipt.get('shards',list(range(receipt['first'],receipt['last']+1))),'receipt shard list')
  keys={(ns,i) for i in ids};require(keys<=allowed,'non-development match')
  a=m['audit']
  require(all(a[k]==receipt[k] for k in ('matches','decisions','ordinary','reach','columns','mismatch')) and a['columns']==637 and a['mismatch']==0,'receipt/manifest disagreement')
  fs=m['files'];paths=[f['path'] for f in fs]
  require(len(paths)==len(set(paths))==receipt['files'] and names==set(paths)|{'manifest.json'},'file coverage')
  require(all(p.startswith(('results/0/','results/1/')) and p.endswith(('.npz','.npy','.json')) for p in paths),'unexpected payload')
  for f in fs:
   data=z.read(f['path']);require(len(data)==f['bytes'] and sha(data)==f['sha256'],'plaintext member hash')
   if out is not None:
    dst=out/f['path'];dst.parent.mkdir(parents=True,exist_ok=True,mode=0o700);dst.write_bytes(data)
  return keys
def run(args):
 require(not os.environ.get('GITHUB_ACTIONS'),'real intake prohibited on hosted CI')
 os.umask(0o077)
 raw=args.identities.read_bytes();require(sha(raw)==IDENTITY,'identity hash')
 allowed={(r['namespace'],r['shard']) for r in json.loads(raw)['rows']}
 require(len(allowed)==6990 and collections.Counter(ns for ns,_ in allowed)=={'initial':970,'extension':6020},'identity coverage')
 raw=args.index.read_bytes();require(sha(raw)==INDEX,'audit index hash')
 ledger={a['artifactId']:a for a in json.loads(raw)};require(len(ledger)==244,'ledger count')
 require(sha(args.cert.read_bytes())==CERT,'recipient cert hash')
 require(args.key.is_file(),'private key unavailable')
 require(len(args.parts)==6,'six backup parts required')
 args.out.mkdir(mode=0o700,parents=False,exist_ok=False)
 seen=set();keys=set();counts=collections.Counter();partnos=set()
 for part in args.parts:
  with zipfile.ZipFile(part) as outer:
   names=members(outer);require(len(names)==1,'expected outer Actions wrapper')
   with zipfile.ZipFile(io.BytesIO(outer.read(next(iter(names))))) as z:
    names=members(z);idx=json.loads(z.read('index.json'))
    require(idx['schema']=='feature-archive-backup-v1' and idx['sourceIndexSha256']==INDEX and idx['parts']==6 and idx['part'] not in partnos,'backup index')
    partnos.add(idx['part']);expected={'index.json'}
    for a in idx['entries']:
     i=a['artifactId'];require(i not in seen and a==ledger[i],'archive ledger mismatch')
     name=f"originals/{i}_{a['name']}.zip";expected.add(name)
     b=z.read(name);require(len(b)==a['archiveBytes'] and sha(b)==a['archiveSha256'],'outer artifact digest')
     with zipfile.ZipFile(io.BytesIO(b)) as batch:
      require(members(batch)=={'receipt.json','features.zip.cms'},'batch members')
      receipt=json.loads(batch.read('receipt.json'));cms=batch.read('features.zip.cms')
      require(len(cms)==a['cmsBytes']==receipt['bytes'] and sha(cms)==a['cmsSha256']==receipt['cmsSha256'],'CMS digest')
      require(receipt['identityManifestSha256']==IDENTITY and receipt['featureSource']==SOURCE and receipt['matches']==a['matches'],'receipt provenance')
      with tempfile.TemporaryDirectory(dir=args.out) as tmp:
       inp=pathlib.Path(tmp)/'encrypted.cms';dst=pathlib.Path(tmp)/'plain.zip';inp.write_bytes(cms)
       p=subprocess.run(['openssl','cms','-decrypt','-binary','-inform','DER','-in',str(inp),'-recip',str(args.cert),'-inkey',str(args.key),'-out',str(dst)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
       require(p.returncode==0,'CMS authentication/decryption failed')
       k=unpack_plain(dst.read_bytes(),receipt,allowed,args.out/str(i))
      require(not keys.intersection(k),'duplicate development match');keys.update(k);seen.add(i)
      for x in ('matches','decisions','ordinary','reach','files'):counts[x]+=receipt[x]
    require(names==expected,'unexpected archive members')
 require(seen==set(ledger) and keys==allowed and partnos==set(range(1,7)),'incomplete global coverage')
 require(counts=={'matches':6990,'decisions':3205698,'ordinary':35435373,'reach':230946,'files':7076},'global totals')
 result={'status':'PASS_PRIVATE_INTAKE','counts':dict(counts),'archives':len(seen),'scope':'authenticated plaintext manifest and member hashes; independent semantic and model gates NOT passed'}
 (args.out/'intake-receipt.json').write_text(json.dumps(result,sort_keys=True))
 print(json.dumps(result,sort_keys=True))
if __name__=='__main__':
 p=argparse.ArgumentParser()
 for k in ('identities','index','cert','key','out'):p.add_argument('--'+k,type=pathlib.Path,required=True)
 p.add_argument('--parts',type=pathlib.Path,nargs=6,required=True)
 run(p.parse_args())
