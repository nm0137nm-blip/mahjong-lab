import os,json,hashlib,pathlib
root=pathlib.Path('/tmp/initial-artifacts')
seen=set();count=0
for d in root.iterdir():
 r=json.loads((d/'receipt.json').read_text())
 assert r['namespace']=='initial' and r['mismatch']==0 and r['columns']==637
 assert r['identityManifestSha256']=='bbf7e5dfef463ff1111efa44ed87fed2746fd1c00f41bd38e5ef3c2400b3527d'
 assert r['featureSource']=='65d69389f045929d989e3c8a523c351e04f1b2fc'
 ids=set(range(r['first'],r['last']+1))
 assert d.name==f"cloud-feature-initial-{r['first']}-{r['last']}" and len(ids)==r['matches'] and not seen.intersection(ids)
 b=(d/'features.zip.cms').read_bytes();assert len(b)==r['bytes'] and hashlib.sha256(b).hexdigest()==r['cmsSha256']
 seen.update(ids);count+=1
assert count==32 and seen==set(range(1,1001))-set(range(427,457))
raw=pathlib.Path('/tmp/cloud-identities/development-identities.json').read_bytes()
assert hashlib.sha256(raw).hexdigest()=='bbf7e5dfef463ff1111efa44ed87fed2746fd1c00f41bd38e5ef3c2400b3527d'
m=json.loads(raw);ids=sorted(r['shard'] for r in m['rows'] if r['namespace']=='extension')
assert len(ids)==len(set(ids))==6020 and min(ids)>=11
# Two small batches, then exactly 6010 remaining development matches.
pilot=[ids[:2],ids[-8:]]
remaining=ids[2:-8]
bulk=[remaining[i:i+32] for i in range(0,len(remaining),32)]
assert len(bulk)<=256 and sorted(x for b in pilot+bulk for x in b)==ids
def matrix(batches):return json.dumps({'include':[{'first':b[0],'last':b[-1],'shards':json.dumps(b,separators=(',',':'))} for b in batches]},separators=(',',':'))
with open(os.environ['GITHUB_OUTPUT'],'a') as f:
 f.write('pilot='+matrix(pilot)+'\n'+'bulk='+matrix(bulk)+'\n')
print('INITIAL_970_CIPHERTEXT_RECEIPT_AUDIT_PASS; EXTENSION_PLAN 6020, pilot 10, bulk 6010',flush=True)
