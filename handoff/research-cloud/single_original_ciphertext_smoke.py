"""Real encrypted-original smoke of the new sequential verifier. No decrypt."""
import hashlib,json,os,pathlib,tempfile,urllib.request,urllib.error
from single_archive_intake import load_frozen,verify_original,require
API='https://api.github.com/repos/nm0137nm-blip/mahjong-lab/actions/artifacts/'
CASES=(15340097721,15412180028,15430597911)
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs):return None
def transfer(i,path,limit):
 req=urllib.request.Request(API+str(i)+'/zip',headers={'Authorization':'Bearer '+os.environ['GH_TOKEN'],'Accept':'application/vnd.github+json'})
 try:r=urllib.request.build_opener(NoRedirect).open(req,timeout=60)
 except urllib.error.HTTPError as e:
  require(e.code in (301,302,303,307,308),'artifact HTTP failure')
  loc=e.headers['Location'];require(loc.startswith('https://'),'insecure redirect')
  r=urllib.request.urlopen(loc,timeout=120)
 with r,path.open('wb') as f:
  n=0
  while True:
   b=r.read(1024*1024)
   if not b:break
   n+=len(b);require(n<=limit,'download exceeds frozen size');f.write(b)
 require(n==limit,'short artifact')
def main():
 allowed,ledger=load_frozen(pathlib.Path('/tmp/feature-identities/development-identities.json'),pathlib.Path('/tmp/feature-audit/feature-encrypted-archive-index.json'))
 seen=set();rows=[]
 for i in CASES:
  a=ledger[i]
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d)/'original.zip';transfer(i,p,a['archiveBytes'])
   r,keys,cms=verify_original(p,a,allowed);del cms
   require(not seen.intersection(keys),'overlapping smoke cases');seen.update(keys)
   row={'artifactId':i,'matches':len(keys),'bytes':a['archiveBytes'],'namespace':r['namespace'],'decisions':r['decisions'],'ordinary':r['ordinary'],'reach':r['reach'],'columns':r['columns']}
   rows.append(row);print('SINGLE_ORIGINAL_PASS '+json.dumps(row,sort_keys=True),flush=True)
 print('SINGLE_CIPHERTEXT_SMOKE_PASS '+json.dumps({'archives':len(rows),'matches':len(seen),'scope':'real encrypted originals only; no Library readback, decryption, semantic audit or model'},sort_keys=True))
if __name__=='__main__':main()
