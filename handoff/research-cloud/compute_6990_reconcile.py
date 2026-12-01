"""Sequentially reconcile aggregate-only artifacts and pool fold moments.
This is a computation coverage gate, not a regression or final independent audit.
"""
import collections,hashlib,io,json,os,pathlib,urllib.request,urllib.error,zipfile,tempfile
import numpy as np
from compute_6990_plan import make
N=1275;K=19
REG='e49ea2c2fef6996d37fbe82f42bf06f7fd14a56a7a0b1257af7aae26d3acaebc'
TARGETS=['net']+[f'class_{k}' for k in range(5)]+[f'net_times_class_{k}' for k in range(5)]+['immediate']+[f'rank_{k}' for k in range(1,5)]+[f'net_rel{k}' for k in range(1,4)]
TOTAL={'matches':6990,'decisions':3205698,'ordinary':35435373,'reach':230946}
API='https://api.github.com/repos/'+os.environ['GITHUB_REPOSITORY']+'/actions/'
HEADERS={'Authorization':'Bearer '+os.environ['GH_TOKEN'],'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28'}
def req(b,m):
 if not b:raise ValueError(m)
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*a,**k):return None
def download(i,path,limit):
 req0=urllib.request.Request(API+'artifacts/'+str(i)+'/zip',headers=HEADERS)
 try:r=urllib.request.build_opener(NoRedirect).open(req0,timeout=60)
 except urllib.error.HTTPError as e:
  req(e.code in (301,302,303,307,308),'artifact redirect')
  loc=e.headers['Location'];req(loc.startswith('https://'),'redirect protocol')
  r=urllib.request.urlopen(loc,timeout=120)
 with r,path.open('wb') as f:
  n=0
  while True:
   b=r.read(1024*1024)
   if not b:break
   n+=len(b);req(n<=limit,'archive size limit');f.write(b)
 req(n>0,'empty download')
def main():
 plan={b['block']:b for b in make()}
 url=API+'runs/'+os.environ['GITHUB_RUN_ID']+'/artifacts?per_page=100'
 with urllib.request.urlopen(urllib.request.Request(url,headers=HEADERS),timeout=60) as r:listing=json.load(r)
 docs=[a for a in listing['artifacts'] if a['name'].startswith('compute6990-block-')]
 expected={'compute6990-block-'+b for b in plan}
 req(len(docs)==len(expected)==48 and {a['name'] for a in docs}==expected,'artifact block coverage')
 u=N*(N+1)//2
 G=np.zeros((5,u));C=np.zeros((5,N,K));S=np.zeros((5,K));counts=np.zeros((5,2),np.int64);total=collections.Counter();receipts=[]
 for a in sorted(docs,key=lambda x:x['name']):
  block=a['name'].removeprefix('compute6990-block-');b=plan[block]
  req(not a['expired'] and 0<a['size_in_bytes']<=42*1024*1024,'artifact availability/size')
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d)/'block.zip';download(a['id'],p,42*1024*1024)
   h=hashlib.sha256(p.read_bytes()).hexdigest()
   if a.get('digest'):req(a['digest']=='sha256:'+h,'outer hash')
   with zipfile.ZipFile(p) as z:
    req(len(z.namelist())==2 and set(z.namelist())=={'moments.npz','receipt.json'},'artifact members')
    req(z.getinfo('moments.npz').file_size<=40*1024*1024 and z.getinfo('receipt.json').file_size<=32768,'member size')
    r=json.loads(z.read('receipt.json'));m=z.read('moments.npz')
   req(r['schema']=='compute6990-moments-v1' and r['block']==block and r['namespace']==b['namespace'] and r['identityDigest']==b['identityDigest'] and r['registry']==REG,'receipt identity')
   req(r['dimension']==N and r['targets']==TARGETS and r['counts']['matches']==b['matches'],'receipt contract')
   req(r['bytes']==len(m) and hashlib.sha256(m).hexdigest()==r['sha256'],'moments hash')
   with np.load(io.BytesIO(m),allow_pickle=False) as z:
    req(set(z.files)=={'gram_upper','cross','target_ss','counts'},'moment members')
    g=z['gram_upper'];c=z['cross'];s=z['target_ss'];cnt=z['counts']
   req(g.shape==(5,u) and c.shape==(5,N,K) and s.shape==(5,K) and cnt.shape==(5,2),'array dimensions')
   req(np.isfinite(g).all() and np.isfinite(c).all() and np.isfinite(s).all() and np.issubdtype(cnt.dtype,np.integer),'moment values')
   req(np.array_equal(cnt,np.asarray(r['fold_counts'])) and np.all(cnt[:,0]>=10) and np.all(cnt[:,1]>=1000),'fold counts')
   req(cnt[:,0].sum()==b['matches'] and cnt[:,1].sum()==r['counts']['decisions'],'receipt totals')
   req(np.array_equal(g[:,0],cnt[:,1]) and np.allclose(c[:,0,1:6].sum(1),cnt[:,1]) and np.allclose(c[:,0,12:16].sum(1),cnt[:,1]),'moment conservation')
   G+=g;C+=c;S+=s;counts+=cnt;total.update(r['counts'])
   receipts.append({'block':block,'artifactId':a['id'],'archiveSha256':h,'momentsSha256':r['sha256'],'counts':r['counts'],'fold_counts':r['fold_counts']})
  print('COMPUTE6990 RECONCILE '+json.dumps({'blocks':len(receipts),'matches':total['matches'],'decisions':total['decisions']}),flush=True)
 req(dict(total)==TOTAL and counts[:,0].tolist()==[1398]*5 and counts[:,1].sum()==TOTAL['decisions'],'global totals')
 req(np.isfinite(G).all() and np.isfinite(C).all() and np.isfinite(S).all(),'pooled finite')
 out=pathlib.Path('pooled-compute');out.mkdir(exist_ok=False)
 np.savez_compressed(out/'moments.npz',gram_upper=G,cross=C,target_ss=S,counts=counts)
 m=out/'moments.npz';req(m.stat().st_size<=40*1024*1024,'pooled size')
 result={'schema':'compute6990-pooled-linear-v1','registry':REG,'dimension':N,'targets':TARGETS,'counts':dict(total),'fold_counts':counts.tolist(),'blocks':receipts,'momentsSha256':hashlib.sha256(m.read_bytes()).hexdigest(),'scope':'complete pooled linear sufficient statistics for selected-action 637 registry with fixed missing indicators; no regression performed; no Y08, exact multinomial likelihood, nonlinear model or independent final audit'}
 (out/'receipt.json').write_text(json.dumps(result,sort_keys=True,separators=(',',':')))
 print('COMPUTE6990 COMPUTATION_PASS '+json.dumps({k:v for k,v in result.items() if k!='blocks'},sort_keys=True),flush=True)
if __name__=='__main__':main()
