"""Stream existing authenticated development feature archives into one disk-backed
selected-action matrix. No deterministic replay; no model fit or row export.
Only run on an explicitly authorized private host (not public hosted CI).
"""
import argparse,collections,hashlib,json,os,pathlib,shutil,subprocess,sys,tempfile
import numpy as np
TOTAL={'matches':6990,'decisions':3205698,'ordinary':35435373,'reach':230946,'files':7076}
REG='e49ea2c2fef6996d37fbe82f42bf06f7fd14a56a7a0b1257af7aae26d3acaebc'
P=pathlib.Path('/tmp/mlab_feature_v3')
def req(b,m):
 if not b:raise ValueError(m)
def sha(path):
 with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
class Matrix:
 def __init__(self,root,n,cols,ycols):
  self.root=root;self.n=n;self.pos=0;self.keys=set();self.folds=collections.Counter()
  root.mkdir(mode=0o700,exist_ok=False)
  self.x=np.lib.format.open_memmap(root/'X.npy',mode='w+',dtype='float32',shape=(n,cols))
  self.y=np.lib.format.open_memmap(root/'Y.npy',mode='w+',dtype='int32',shape=(n,ycols))
  self.ids=np.lib.format.open_memmap(root/'ids.npy',mode='w+',dtype='int64',shape=(n,5))
  self.turn=np.lib.format.open_memmap(root/'turn.npy',mode='w+',dtype='int16',shape=(n,))
 def append(self,ids,x,y,turn,expected):
  n=len(ids);end=self.pos+n
  req(n>0 and end<=self.n and ids.shape==(n,5) and x.shape==(n,self.x.shape[1]) and y.shape==(n,self.y.shape[1]) and turn.shape==(n,),'array dimensions')
  req(np.isfinite(x).all() and np.isfinite(y).all() and np.isfinite(ids).all() and np.isfinite(turn).all(),'nonfinite')
  req(np.array_equal(ids,ids.astype(np.int64)) and np.array_equal(y,y.astype(np.int32)) and np.array_equal(turn,turn.astype(np.int16)),'integer target contract')
  g=set(map(int,np.unique(ids[:,0])));req(g==set(expected) and not self.keys&g,'group coverage')
  req(len(np.unique(ids[:,[0,2,3,4]],axis=0))==n,'duplicate decision')
  for group,f in expected.items():req(np.all(ids[ids[:,0]==group,1]==f) and 0<=f<5,'fold identity')
  self.x[self.pos:end]=x;self.y[self.pos:end]=y;self.ids[self.pos:end]=ids;self.turn[self.pos:end]=turn
  self.keys.update(g);self.folds.update(expected.values());self.pos=end
 def finish(self,expected):
  req(self.pos==self.n and self.keys==set(expected) and self.folds==collections.Counter(expected.values()),'matrix incomplete')
  for a in (self.x,self.y,self.ids,self.turn):a.flush()
  return {'rows':self.pos,'matches':len(self.keys),'fold_matches':{str(k):v for k,v in sorted(self.folds.items())}}
def join_archive(verified,rec,e,selected,observed,xcols,ycols):
 # Stage only manifest-verified arrays under the pinned module paths.
 # Existing code or other output must never be overwritten.
 m=rec['manifest'];ns=m['namespace'];shards=m['shards'];stem=f"cloud_{ns}_{shards[0]:04d}_{shards[-1]:04d}"
 roots=[P,e.OUT];staged=[]
 try:
  for f in m['files']:
   parts=pathlib.PurePosixPath(f['path']).parts
   req(len(parts)>=3 and parts[0]=='results' and parts[1] in ('0','1'),'result path')
   dst=roots[int(parts[1])].joinpath(*parts[2:]);src=verified/f['path']
   req(not dst.exists() and not dst.is_symlink() and src.is_file() and not src.is_symlink(),'staging collision')
   req(sha(src)==f['sha256'] and src.stat().st_size==f['bytes'],'member hash')
   dst.parent.mkdir(parents=True,exist_ok=True,mode=0o700);shutil.copyfile(src,dst);staged.append(dst)
  ids,X=selected.build(stem)
  with np.load(e.OUT/(stem+'.npz'),allow_pickle=False) as z:a=z['rows']
  with np.load(P/'observed_outcome'/(stem+'.npz'),allow_pickle=False) as z:Y=z['values'];yids=z['ids']
  F={k:i for i,k in enumerate(e.COLS)};G={k:i for i,k in enumerate(ycols)}
  req(np.array_equal(ids,a[:,[F[k] for k in ('group','fold','seat','hand_index','event_index')]]) and np.array_equal(ids,yids),'observed join identity')
  req(X.shape==(len(ids),637) and Y.shape==(len(ids),52) and len(ids)==rec['receipt']['decisions'],'joined shape')
  r=json.loads((P/'audit_all_candidates_v6'/(stem+'.json')).read_text())
  req(all(r[k]==rec['receipt'][k] for k in ('matches','decisions','ordinary','reach','columns','mismatch')) and r['selected_checks']==len(ids),'candidate receipt')
  for v,k in [('y','terminal_type'),('net','net_rel0'),('immediate','immediate'),('final_rank','actual_final_rank')]:
   req(np.array_equal(a[:,F[v]],Y[:,G[k]]),'observed target mismatch')
  req(np.array_equal(Y[:,G['actual_final_rank']],Y[:,G['final_rank_rel0']]) and np.array_equal(Y[:,G['net_rel0']],Y[:,G['settlement_rel0']]-Y[:,G['riichi_after_rel0']]),'score conservation')
  offset=10000 if ns=='extension' else 0;fns='ext' if offset else 'initial'
  expected={i+offset:e.FOLD[fns,i] for i in shards}
  return ids,X,Y,a[:,F['turn']],expected
 finally:
  for dst in reversed(staged):dst.unlink(missing_ok=True)
def run(args):
 req(not os.environ.get('GITHUB_ACTIONS'),'real key/plaintext path disabled on hosted CI; provision separate authorized private host first')
 os.umask(0o077)
 sys.path[:0]=[str(P),'/mnt/data/mahjong_allseat_dev',str(args.intake_code)]
 from single_archive_intake import load_frozen,intake
 import extract_candidates as e
 import join_candidate_v5 as j
 import join_selected_v5 as selected
 import observed_outcome as observed
 allowed,ledger=load_frozen(args.identities,args.index)
 req(set(e.FOLD)=={('ext' if ns=='extension' else ns,i) for ns,i in allowed},'fold allowlist')
 x=list(j.COLS);y=list(observed.COLS)
 req(len(x)==len(set(x))==637 and len(y)==len(set(y))==52,'schema counts')
 req(hashlib.sha256(json.dumps({'X':x,'Y':y},sort_keys=True,separators=(',',':')).encode()).hexdigest()==REG,'schema digest')
 req(not set(x)&(set(y)|{'group','fold','seat','hand_index','event_index','seed','y','net','immediate','final_rank'}),'metadata/label exclusion')
 req(args.key.is_file() and args.cert.is_file(),'offline key unavailable')
 req(args.out.parent.is_dir() and shutil.disk_usage(args.out.parent).free>=12*1024**3,'at least 12 GiB free for matrix and scratch')
 files={p.name:p for p in args.archives.glob('*.zip')}
 req(len(files)==244,'expected exactly 244 original archive files')
 mat=Matrix(args.out,TOTAL['decisions'],637,52);tot=collections.Counter()
 for aid,entry in sorted(ledger.items()):
  name=f"{aid}_{entry['name']}.zip";req(name in files,'original absent')
  with tempfile.TemporaryDirectory(prefix='verified-batch-',dir=args.out.parent) as td:
   root=pathlib.Path(td);intake(files[name],entry,allowed,args.cert,args.key,root)
   verified=root/str(aid);rec=json.loads((verified/'intake-record.json').read_text())
   ids,X,Y,turn,expected=join_archive(verified,rec,e,selected,observed,x,y)
   mat.append(ids,X,Y,turn,expected)
   for k in TOTAL:tot[k]+=rec['receipt'][k]
  print(json.dumps({'stage':'PRIVATE_MATRIX_PROGRESS','matches':tot['matches'],'decisions':tot['decisions']}),flush=True)
 expected={(i+10000 if ns=='ext' else i):f for (ns,i),f in e.FOLD.items()}
 result=mat.finish(expected);req(dict(tot)==TOTAL and result['fold_matches']=={str(f):1398 for f in range(5)},'global totals')
 result.update(schema='private-selected-matrix-v1',counts=dict(tot),registry=REG,feature_names=x,label_names=y,scope='authenticated development selected actions only; not independent semantic or model gate')
 (args.out/'COMPLETE.json').write_text(json.dumps(result,sort_keys=True))
 print(json.dumps({'stage':'PRIVATE_MATRIX_COMPLETE','counts':dict(tot),'fold_matches':result['fold_matches']}))
if __name__=='__main__':
 p=argparse.ArgumentParser()
 for k in ('identities','index','archives','cert','key','out','intake-code'):p.add_argument('--'+k,type=pathlib.Path,required=True)
 run(p.parse_args())
