"""Compute-only, full-registry selected-action fold moments.
No model fitting; no raw rows, IDs, predictions, or keys are exported.
Moments support pooled linear/ridge models only, not exact logistic likelihood.
"""
import os,sys,json,pathlib,hashlib,collections,subprocess,shutil,runpy
import numpy as np
from compute_6990_plan import make,digest
P=pathlib.Path('/tmp/mlab_feature_v3')
sys.path[:0]=[str(P),'/mnt/data/mahjong_allseat_dev']
import extract_candidates as e
import join_candidate_v5 as j
import join_selected_v5 as selected
import observed_outcome as observed
import independent_score_v5 as indscore
REGISTRY='e49ea2c2fef6996d37fbe82f42bf06f7fd14a56a7a0b1257af7aae26d3acaebc'
N=1275
TARGETS=['net']+[f'class_{k}' for k in range(5)]+[f'net_times_class_{k}' for k in range(5)]+['immediate']+[f'rank_{k}' for k in range(1,5)]+[f'net_rel{k}' for k in range(1,4)]
K=len(TARGETS)
def req(x,m):
 if not x:raise ValueError(m)
def emit(stage,x):
 print('COMPUTE6990 '+stage+' '+json.dumps(x,sort_keys=True,default=int),flush=True)
def registry():
 x=list(j.COLS);y=list(observed.COLS)
 req(len(x)==len(set(x))==637 and len(y)==len(set(y))==52,'schema')
 req(hashlib.sha256(json.dumps({'X':x,'Y':y},sort_keys=True,separators=(',',':')).encode()).hexdigest()==REGISTRY,'registry hash')
 req(not set(x)&(set(y)|{'group','fold','seat','hand_index','event_index','seed','y','net','immediate','final_rank'}),'metadata leak')
 return x,y
def run_logged(cmd,env,log,marker):
 with open(log,'wb') as f:r=subprocess.run(cmd,env=env,stdout=f,stderr=subprocess.STDOUT)
 # Log only approved aggregates or exception types, not raw replay rows.
 for line in pathlib.Path(log).read_text(errors='replace').splitlines():
  if line.startswith(marker):print(line,flush=True)
 if r.returncode:
  raise RuntimeError('private child failed: '+str(r.returncode))
def chunks(ids,ns):
 out=[]
 for i in ids:
  if not out or len(out[-1])>=25 or (ns=='initial' and i!=out[-1][-1]+1):out.append([])
  out[-1].append(i)
 return out
def clear_stage():
 for s in ['/tmp/corpus-stage','/tmp/development','/tmp/corpus-batch.zip','corpus-output','/tmp/cloud-feature-results.zip','cloud-feature-output']:
  p=pathlib.Path(s)
  if p.is_dir():shutil.rmtree(p)
  elif p.exists():p.unlink()
def replay(ids,ns):
 clear_stage()
 for source,dest in [('runner.cjs','tests/next/run-p1-v2-dev.cjs'),('index.html','index.html'),('coach.mjs','src/coach/phoenix-coach.mjs')]:
  shutil.copyfile('/tmp/replay-pristine/'+source,'/tmp/lab/'+dest)
 if ns=='extension':
  p=pathlib.Path('/tmp/lab/tests/next/run-p1-v2-dev.cjs');s=p.read_text()
  a='MahjongLabS42Debug().ready,null,{timeout:120000}'
  req(s.count(a)==1,'timeout patch anchor')
  p.write_text(s.replace(a,'MahjongLabS42Debug().ready,null,{timeout:240000}'))
 env={**os.environ,'SHARDS_JSON':json.dumps(ids)}
 if ns=='initial':
  collect=['python3','handoff/learning-corpus/collect-1000.py',str(ids[0]),str(ids[-1])]
  feature=[sys.executable,'batch/handoff/research-cloud/initial_batch.py',str(ids[0]),str(ids[-1])]
 else:
  collect=['python3','batch/handoff/research-cloud/extension_collect.py']
  feature=[sys.executable,'batch/handoff/research-cloud/extension_batch.py']
 run_logged(collect,env,'/tmp/private-collect.log','completed ')
 run_logged(feature,env,'/tmp/private-feature.log','CLOUD_STAGE CLOUD_FULL_FEATURE_BATCH_PASS ')
 clear_stage()
def batch(ids,ns,xcols,ycols):
 stem=f'cloud_{ns}_{ids[0]:04d}_{ids[-1]:04d}'
 r=json.loads((P/'audit_all_candidates_v6'/(stem+'.json')).read_text())
 req(r['matches']==len(ids) and r['columns']==637 and r['mismatch']==0 and r['decisions']==r['selected_checks'],'candidate equality')
 index,X=selected.build(stem)
 with np.load(e.OUT/(stem+'.npz'),allow_pickle=False) as z:a=z['rows']
 with np.load(P/'observed_outcome'/(stem+'.npz'),allow_pickle=False) as z:Y=z['values'];yids=z['ids']
 F={k:i for i,k in enumerate(e.COLS)};G={k:i for i,k in enumerate(ycols)}
 req(np.array_equal(index,a[:,[F[k] for k in ['group','fold','seat','hand_index','event_index']]]) and np.array_equal(index,yids),'label identity')
 req(X.shape==(len(index),637) and Y.shape==(len(index),52) and len(index)==r['decisions'],'shape')
 req(len(np.unique(index[:,[0,2,3,4]],axis=0))==len(index),'duplicate decision')
 groups=index[:,0];folds=index[:,1];offset=10000 if ns=='extension' else 0;key='ext' if offset else 'initial'
 req(set(map(int,np.unique(groups)))=={i+offset for i in ids},'group coverage')
 req(all(np.all(folds[groups==i+offset]==e.FOLD[key,i]) for i in ids),'fold assignment')
 cls=a[:,F['y']].astype(int);net=a[:,F['net']].astype(float);imm=a[:,F['immediate']];rank=a[:,F['final_rank']].astype(int)
 for v,k in [(cls,'terminal_type'),(net,'net_rel0'),(imm,'immediate'),(rank,'actual_final_rank')]:
  req(np.array_equal(v,Y[:,G[k]]),'target mismatch')
 req(np.array_equal(rank,Y[:,G['final_rank_rel0']]) and np.array_equal(net,Y[:,G['settlement_rel0']]-Y[:,G['riichi_after_rel0']]),'settlement')
 req(set(np.unique(cls))<=set(range(5)) and set(np.unique(rank))<=set(range(1,5)) and set(np.unique(imm))<={0,1},'target support')
 req(np.isfinite(X).all(),'nonfinite feature')
 # Fixed zero plus missingness encoding, identical on all blocks, no data-fitted transformation.
 X=X.astype(np.float64);missing=X==-99;X[missing]=0
 Z=np.column_stack([np.ones(len(index)),X,missing.astype(np.float64)])
 one=np.eye(5)[cls];T=np.column_stack([net,one,net[:,None]*one,imm,np.eye(4)[rank-1],Y[:,[G[f'net_rel{k}'] for k in range(1,4)]]])
 req(Z.shape==(len(index),N) and T.shape==(len(index),K) and np.isfinite(T).all(),'moment input')
 return groups,folds,Z,T,r
def sampled_audits(n):
 # Every chunk contributes a sample; independent implementations, no model fits.
 for name,old,receipt,counts in [
  ('independent_shape_v5.py','rng.choice(len(files),36,replace=False)','independent_shape_v5_audit.json',('candidate_checks','ukeire_checks','wait_checks')),
  ('audit_candidate_public_v5.py','rng.choice(len(files),48,replace=False)','audit_candidate_public_v5.json',('normalized_candidates','opponent_candidate_checks','physical_checks'))]:
  src=(P/name).read_text();req(src.count(old)==1,'audit source changed');src=src.replace(old,f'rng.choice(len(files),{n},replace=False)')
  old='rng.choice(len(a),8,replace=False)' if name.startswith('independent_shape') else 'rng.choice(len(a),5,replace=False)'
  req(src.count(old)==1,'sample anchor');src=src.replace(old,'rng.choice(len(a),25,replace=False)')
  exec(compile(src,str(P/name),'exec'),{'__file__':str(P/name),'__name__':'__main__'})
  raw=json.loads((P/receipt).read_text());d=raw.get('stats',raw)
  req(all(d.get(k,0)>0 for k in counts),'empty audit')
  req(sum(v for k,v in d.items() if 'mismatch' in k)==0,'independent mismatch')
  emit('sample_audit',{'name':name,'checks':{k:d[k] for k in counts},'mismatch':0})
 # Some initial chunks near the gap may have fewer than 6 matches.
 indscore.run(nfiles=n,nmatches=4,step=12)
 d=json.loads((P/'independent_score_v5_audit.json').read_text())
 req(d.get('matches',0)>0 and d.get('checks',0)>0 and d.get('ron',0)>0 and d.get('tsumo',0)>0 and d.get('mismatch',0)==0,'score audit')
 emit('sample_audit',{'name':'independent_score','matches':d['matches'],'checks':d['checks'],'mismatch':0})
def main():
 block=os.environ['BLOCK'];ns=os.environ['NAMESPACE'];ids=json.loads(os.environ['BLOCK_SHARDS'])
 plan={b['block']:b for b in make()}
 req(block in plan and plan[block]['namespace']==ns and json.loads(plan[block]['shards'])==ids,'block not in frozen plan')
 x,y=registry();manifest=json.loads(pathlib.Path('/tmp/cloud-identities/development-identities.json').read_text())['rows']
 req(set(e.FOLD)=={('ext' if r['namespace']=='extension' else 'initial',r['shard']) for r in manifest},'frozen fold allowlist')
 G=np.zeros((5,N,N));C=np.zeros((5,N,K));S=np.zeros((5,K));cnt=np.zeros((5,2),dtype=np.int64);tot=collections.Counter();seen=set()
 cs=chunks(ids,ns)
 for a in cs:
  replay(a,ns)
  groups,folds,Z,T,r=batch(a,ns,x,y)
  u=set(map(int,np.unique(groups)));req(not seen&u,'duplicate group');seen|=u
  for f in range(5):
   ix=folds==f
   z=Z[ix];t=T[ix]
   G[f]+=z.T@z;C[f]+=z.T@t;S[f]+=np.sum(t*t,axis=0);cnt[f]+=[len(np.unique(groups[ix])),int(ix.sum())]
  for k in ('matches','decisions','ordinary','reach'):tot[k]+=r[k]
  emit('chunk_pass',{'block':block,'matches_so_far':tot['matches'],'decisions_so_far':tot['decisions'],'mismatch':0})
  del groups,folds,Z,T
 req(len(seen)==len(ids)==tot['matches'] and cnt[:,0].sum()==len(ids) and cnt[:,1].sum()==tot['decisions'],'block coverage')
 req(np.all(cnt[:,0]>=10) and np.all(cnt[:,1]>=1000),'aggregate support')
 req(np.isfinite(G).all() and np.isfinite(C).all() and np.isfinite(S).all(),'nonfinite moments')
 req(np.array_equal(G[:,0,0],cnt[:,1]),'gram intercept')
 req(np.allclose(G,G.transpose(0,2,1),rtol=1e-12,atol=1e-6),'gram symmetry')
 req(np.allclose(C[:,0,1:6].sum(1),cnt[:,1]) and np.allclose(C[:,0,12:16].sum(1),cnt[:,1]),'class/rank conservation')
 req(np.allclose(C[:,:,6:11].sum(2),C[:,:,0],rtol=1e-10,atol=1e-3),'score contribution conservation')
 req(len(list(e.OUT.glob('*.npz')))==len(cs),'archive count')
 sampled_audits(len(cs))
 out=pathlib.Path('compute-only');out.mkdir(exist_ok=False)
 tri=np.triu_indices(N)
 np.savez_compressed(out/'moments.npz',gram_upper=G[:,tri[0],tri[1]],cross=C,target_ss=S,counts=cnt)
 p=out/'moments.npz';req(p.stat().st_size<=40*1024*1024,'aggregate size bound')
 receipt={'schema':'compute6990-moments-v1','block':block,'namespace':ns,'identityDigest':digest(ids),'registry':REGISTRY,'counts':dict(tot),'fold_counts':cnt.tolist(),'dimension':N,'targets':TARGETS,'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'scope':'full 637-column selected-action fixed zero+missing pooled linear moments only; no model fitted; Y08 excluded; no row-level or key export'}
 (out/'receipt.json').write_text(json.dumps(receipt,sort_keys=True,separators=(',',':')))
 emit('BLOCK_PASS',receipt)
if __name__=='__main__':main()
