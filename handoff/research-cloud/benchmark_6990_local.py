"""Full-corpus coverage, block-local grouped OOF benchmark.
NOT a global 6990-game fitted model. No row data or parameters exported.
All model variants share identical held-out decisions and fixed folds.
"""
import os,sys,pathlib,json,collections,hashlib,warnings
import numpy as np
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge,LogisticRegression
from sklearn.exceptions import ConvergenceWarning
from lightgbm import LGBMClassifier,LGBMRegressor
from compute_6990_plan import make,digest
import compute_6990_worker as w
warnings.filterwarnings('error',category=ConvergenceWarning)
def req(b,m):
 if not b:raise ValueError(m)
def emit(stage,d):
 print('BENCH6990 '+stage+' '+json.dumps(d,sort_keys=True,allow_nan=False,default=int),flush=True)
VARIANTS=('frequency','ridge40','ridge637','logit40','logit637','two_stage40','two_stage637','lightgbm40','lightgbm637','lightgbm_two_stage40','lightgbm_two_stage637')
def pipe(est):
 return make_pipeline(SimpleImputer(strategy='constant',fill_value=0,add_indicator=True,keep_empty_features=True),StandardScaler(),est)
def logistic():
 return pipe(LogisticRegression(C=.01,max_iter=1500,solver='lbfgs'))
def ridge():
 return pipe(Ridge(alpha=100))
def tree(cls,seed):
 kw=dict(n_estimators=100,learning_rate=.05,num_leaves=15,min_child_samples=100,reg_lambda=5.,colsample_bytree=.8,random_state=seed,n_jobs=2,verbosity=-1,deterministic=True,force_col_wise=True)
 return LGBMClassifier(**kw) if cls else LGBMRegressor(**kw)
def probs(model,X,labels):
 req(list(model.classes_)==labels,'class order')
 p=model.predict_proba(X)
 req(p.shape==(len(X),len(labels)) and np.isfinite(p).all() and np.min(p)>=0 and np.max(np.abs(p.sum(1)-1))<1e-6,'probabilities')
 return p
def square(v):return float(np.sum(v*v,dtype=np.float64))
def point_metrics(y,p):
 y=np.asarray(y,dtype=np.float64);p=np.asarray(p,dtype=np.float64)
 return {'sse':square(p-y),'sum_error':float(np.sum(p-y))}
def multiclass(y,p):
 n=len(y);d=np.eye(p.shape[1])[y]
 return {'brier_sum':square(p-d),'logloss_sum':float(-np.log(np.maximum(1e-15,p[np.arange(n),y])).sum())}
def bins(y,p):
 a=[]
 for k in range(10):
  ix=(np.minimum(9,(p*10).astype(int))==k);a.append([int(ix.sum()),float(y[ix].sum()),float(p[ix].sum())] if ix.sum()>=200 else None)
 return a
def evaluate(net,cls,imm,rank,ev,pc,pi,pr,groups,turns):
 n=len(net);req(np.isfinite(ev).all(),'ev finite')
 result={'rows':n,'ev':point_metrics(net,ev)}
 if pc is not None:
  result.update(outcome=multiclass(cls,pc),immediate=multiclass(imm,pi),rank=multiclass(rank-1,pr),immediate_bins=bins(imm,pi[:,1]),fourth_bins=bins(rank==4,pr[:,3]))
 # Per-fold, per-turn summary only for well-supported cells.
 summary=[]
 for t in np.unique(turns):
  ix=turns==t;ng=len(np.unique(groups[ix]))
  if ng<10 or ix.sum()<200:continue
  z={'turn':int(t),'rows':int(ix.sum()),'ev':point_metrics(net[ix],ev[ix])}
  if pi is not None:
   z.update(immediate=multiclass(imm[ix],pi[ix]),fourth=point_metrics(rank[ix]==4,pr[ix,3]))
  summary.append(z)
 result['turns']=summary
 return result
def main():
 block=os.environ['BLOCK'];ns=os.environ['NAMESPACE'];ids=json.loads(os.environ['BLOCK_SHARDS'])
 plan={b['block']:b for b in make()}
 req(block in plan and plan[block]['namespace']==ns and json.loads(plan[block]['shards'])==ids,'frozen block')
 x,y=w.registry();m=json.loads(pathlib.Path('/tmp/cloud-identities/development-identities.json').read_text())['rows']
 req(set(w.e.FOLD)=={('ext' if r['namespace']=='extension' else 'initial',r['shard']) for r in m},'fold allowlist')
 groups=[];folds=[];features=[];labels=[];turns=[];tot=collections.Counter()
 chunks=w.chunks(ids,ns)
 for a in chunks:
  w.replay(a,ns)
  g,f,Z,T,r=w.batch(a,ns,x,y)
  X=Z[:,1:638].astype(np.float32);X[Z[:,638:]>0]=np.nan
  stem=f'cloud_{ns}_{a[0]:04d}_{a[-1]:04d}'
  with np.load(w.e.OUT/(stem+'.npz'),allow_pickle=False) as z:
   turn=z['rows'][:,w.e.COLS.index('turn')]
  groups.append(g);folds.append(f);features.append(X);labels.append(T);turns.append(turn)
  for k in ('matches','decisions','ordinary','reach'):tot[k]+=r[k]
  emit('CHUNK_PASS',{'block':block,'counts':dict(tot)});del Z,T
 w.sampled_audits(len(chunks))
 groups=np.concatenate(groups);folds=np.concatenate(folds);X=np.concatenate(features);T=np.concatenate(labels);turns=np.concatenate(turns);del features,labels
 req(len(np.unique(groups))==len(ids)==tot['matches'] and len(groups)==tot['decisions'] and X.shape==(len(groups),637),'block coverage')
 req(len(np.unique(groups))==sum(len(np.unique(groups[folds==f])) for f in range(5)),'group split')
 net=T[:,0];cls=np.argmax(T[:,1:6],axis=1);imm=T[:,11].astype(int);rank=np.argmax(T[:,12:16],axis=1)+1
 req(np.array_equal(T[:,1:6],np.eye(5)[cls]) and np.array_equal(T[:,12:16],np.eye(4)[rank-1]),'label one-hot')
 basic=['common_round','common_turn','common_remaining','common_dealer','common_honba','common_kyotaku','common_score','common_rank','common_top_gap','common_last_gap','common_closed','common_melds','common_riichi_count','shape_shanten','shape_ukeire','shape_ukeire_types','is_reach','is_tsumogiri','tile_rank_group','self_yakuhai_value','phys_total_dora_post','norm_riichi_common_safe_count']+[f'norm_opp{k}_{v}' for k in range(3) for v in ('genbutsu','suji_lower','suji_upper','wall_lower','wall_upper','safe_count')]
 req(len(basic)==40 and set(basic)<=set(x),'basic schema')
 output={k:[] for k in VARIANTS};fold_counts=[]
 for f in range(5):
  tr=folds!=f;te=~tr;n=int(te.sum());ng=len(np.unique(groups[te]))
  req(ng>=10 and n>=1000 and not set(groups[tr])&set(groups[te]),'fold support')
  req(set(np.unique(cls[tr]))==set(range(5)) and set(np.unique(imm[tr]))=={0,1} and set(np.unique(rank[tr]))==set(range(1,5)),'training support')
  fold_counts.append([ng,n])
  def add(name,ev,pc=None,pi=None,pr=None):
   output[name].append(evaluate(net[te],cls[te],imm[te],rank[te],ev,pc,pi,pr,groups[te],turns[te]))
  pc0=np.tile(np.bincount(cls[tr],minlength=5)/tr.sum(),(n,1));pi0=np.tile(np.bincount(imm[tr],minlength=2)/tr.sum(),(n,1));pr0=np.tile(np.bincount(rank[tr],minlength=5)[1:]/tr.sum(),(n,1))
  add('frequency',np.full(n,net[tr].mean()),pc0,pi0,pr0)
  for tag,indices in [('40',[x.index(k) for k in basic]),('637',list(range(637)))]:
   a=X[tr][:,indices];b=X[te][:,indices]
   r=ridge();r.fit(a,net[tr]);ev=r.predict(b);add('ridge'+tag,ev)
   models=[logistic() for _ in range(3)]
   for model,label in zip(models,(cls,imm,rank)):model.fit(a,label[tr])
   pc,pi,pr=[probs(model,b,lab) for model,lab in zip(models,([0,1,2,3,4],[0,1],[1,2,3,4]))]
   mu=np.array([net[tr&(cls==k)].mean() for k in range(5)])
   add('logit'+tag,pc@mu,pc,pi,pr)
   # Conditional EV fitted only on training rows in each observed outcome class.
   cond=[]
   for k in range(5):
    ix=cls[tr]==k;req(ix.sum()>=10,'conditional support')
    m=ridge();m.fit(a[ix],net[tr][ix]);cond.append(m.predict(b))
   add('two_stage'+tag,np.sum(pc*np.column_stack(cond),axis=1),pc,pi,pr)
   seed=2900+f
   models=[tree(True,seed) for _ in range(3)]
   for model,label in zip(models,(cls,imm,rank)):model.fit(a,label[tr])
   pc,pi,pr=[probs(model,b,lab) for model,lab in zip(models,([0,1,2,3,4],[0,1],[1,2,3,4]))]
   m=tree(False,seed);m.fit(a,net[tr]);add('lightgbm'+tag,m.predict(b),pc,pi,pr)
   cond=[]
   for k in range(5):
    ix=cls[tr]==k;m=tree(False,seed);m.fit(a[ix],net[tr][ix]);cond.append(m.predict(b))
   add('lightgbm_two_stage'+tag,np.sum(pc*np.column_stack(cond),axis=1),pc,pi,pr)
   del a,b,models,cond
  emit('FOLD_PASS',{'block':block,'fold':f,'matches':ng,'rows':n,'variants':len(VARIANTS)})
 req(all(len(v)==5 and sum(r['rows'] for r in v)==len(groups) for v in output.values()),'OOF completeness')
 out=pathlib.Path('benchmark-only');out.mkdir(exist_ok=False)
 report={'schema':'benchmark6990-local-oof-v1','block':block,'namespace':ns,'identityDigest':digest(ids),'registry':w.REGISTRY,'counts':dict(tot),'fold_counts':fold_counts,'variants':output,'scope':'block-local training on four folds, held-out fifth; full corpus evaluation only after reconciliation; not pooled fitted models. Fixed hyperparameters, no selection claim, Y08 excluded. No row-level export.'}
 p=out/'metrics.json';p.write_text(json.dumps(report,separators=(',',':'),allow_nan=False))
 req(p.stat().st_size<2*1024*1024,'metric artifact bound')
 emit('BLOCK_PASS',{'block':block,'counts':dict(tot),'metricsSha256':hashlib.sha256(p.read_bytes()).hexdigest(),'variants':len(VARIANTS)})
if __name__=='__main__':main()
