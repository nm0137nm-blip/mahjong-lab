"""Small, prospective cloud-only smoke. No per-row/coefficients exported.
Replay identity gate and full selected/candidate equality are prerequisites.
Independent sampled checks do not certify all 49 groups, leakage, or causal validity.
"""
import os,sys,pathlib,json,hashlib,subprocess,collections,traceback
import numpy as np
P=pathlib.Path('/tmp/mlab_feature_v3');sys.path[:0]=[str(P),'/mnt/data/mahjong_allseat_dev']
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression,Ridge
import extract_candidates as e
import join_candidate_v5 as j
import join_selected_v5 as selected
import observed_outcome as observed
import independent_score_v5 as indscore
from sklearn.metrics import log_loss
FIRST,LAST=1,10
def req(b,msg):
 if not b:raise ValueError(msg)
def emit(stage,info):
 print('REGRESSION_PILOT '+stage+' '+json.dumps(info,sort_keys=True,default=int),flush=True)
def digest_json(x):
 return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def sampled_audits():
 # Fixed original algorithms, only sample-size parameter substituted for this one-archive pilot.
 for name,old,new,receipt,counts in [
  ('independent_shape_v5.py','rng.choice(len(files),36,replace=False)','rng.choice(len(files),1,replace=False)','independent_shape_v5_audit.json',('candidate_checks','ukeire_checks','wait_checks')),
  ('audit_candidate_public_v5.py','rng.choice(len(files),48,replace=False)','rng.choice(len(files),1,replace=False)','audit_candidate_public_v5.json',('normalized_candidates','opponent_candidate_checks','physical_checks'))]:
  src=(P/name).read_text();req(src.count(old)==1,'sampling source changed');src=src.replace(old,new)
  if name.startswith('independent_shape'):src=src.replace('rng.choice(len(a),8,replace=False)','rng.choice(len(a),40,replace=False)')
  else:src=src.replace('rng.choice(len(a),5,replace=False)','rng.choice(len(a),40,replace=False)')
  # exec with original __file__ path and module context, never print private examples in CI.
  exec(compile(src,str(P/name),'exec'),{'__file__':str(P/name),'__name__':'__main__'})
  raw=json.loads((P/receipt).read_text());d=raw.get('stats',raw)
  req(all(d.get(k,0)>0 for k in counts),'empty independent sample')
  mism=sum(v for k,v in d.items() if 'mismatch' in k)
  emit(name,{'checks':{k:d[k] for k in counts},'mismatch':mism})
  req(mism==0,'independent sample mismatch')
 indscore.run(nfiles=1,nmatches=10,step=12)
 d=json.loads((P/'independent_score_v5_audit.json').read_text())
 req(d.get('matches')==10 and d.get('checks',0)>0 and d.get('ron',0)>0 and d.get('tsumo',0)>0,'empty score sample')
 emit('independent_score',{'matches':d['matches'],'checks':d['checks'],'ron':d['ron'],'tsumo':d['tsumo'],'mismatch':d.get('mismatch',0)})
 req(d.get('mismatch',0)==0,'independent score mismatch')
def pipe(est):
 return make_pipeline(SimpleImputer(strategy='median',add_indicator=True,keep_empty_features=True),StandardScaler(),est)
def main():
 stem='cloud_initial_0001_0010'
 p=e.OUT/(stem+'.npz')
 receipt=json.loads((P/'audit_all_candidates_v6'/(stem+'.json')).read_text())
 req(receipt['matches']==10 and receipt['columns']==637 and receipt['mismatch']==0 and receipt['decisions']==receipt['selected_checks'],'candidate equality gate')
 # Use actual runtime registry, not incomplete static AST reconstruction.
 xcols=list(j.COLS);ycols=list(observed.COLS)
 emit('schema_counts',{'X':len(xcols),'X_unique':len(set(xcols)),'Y':len(ycols),'Y_unique':len(set(ycols))})
 req(len(xcols)==len(set(xcols))==637 and len(ycols)==len(set(ycols))==52,'schema count mismatch')
 req(not set(xcols)&(set(ycols)|{'group','fold','seat','hand_index','event_index','seed','y','net','immediate','final_rank'}),'metadata or target in feature registry')
 emit('schema',{'X':len(xcols),'Y':len(ycols),'registry_sha256':digest_json({'X':xcols,'Y':ycols}),'scope':'actual named assembly contract; not semantic certification'})
 sampled_audits()
 ids,X=selected.build(stem)
 with np.load(p,allow_pickle=False) as z:a=z['rows'];states=z['states']
 with np.load(P/'observed_outcome'/(stem+'.npz'),allow_pickle=False) as z:Y=z['values'];yids=z['ids']
 F={k:i for i,k in enumerate(e.COLS)};G={k:i for i,k in enumerate(ycols)}
 ids0=a[:,[F[k] for k in ['group','fold','seat','hand_index','event_index']]]
 req(np.array_equal(ids,ids0) and np.array_equal(ids,yids),'row identity disagreement')
 req(X.shape==(len(ids),637) and Y.shape==(len(ids),52) and len(ids)==receipt['decisions'],'row shape')
 req(len(np.unique(ids[:,[0,2,3,4]],axis=0))==len(ids),'duplicate decision')
 groups=ids[:,0];folds=ids[:,1];req(set(map(int,np.unique(groups)))==set(range(FIRST,LAST+1)),'development identity')
 req(all(np.all(folds[groups==i]==e.FOLD['initial',int(i)]) for i in np.unique(groups)),'frozen fold discrepancy')
 cls=a[:,F['y']];net=a[:,F['net']];imm=a[:,F['immediate']];rank=a[:,F['final_rank']]
 for v,k in [(cls,'terminal_type'),(net,'net_rel0'),(imm,'immediate'),(rank,'actual_final_rank')]:
  req(np.array_equal(v,Y[:,G[k]]),'observed target mismatch')
 req(set(np.unique(cls))==set(range(5)) and set(np.unique(rank))<=set(range(1,5)) and set(np.unique(imm))=={0,1},'label support')
 req(np.array_equal(rank,Y[:,G['final_rank_rel0']]),'rank mismatch')
 req(np.array_equal(net,Y[:,G['settlement_rel0']]-Y[:,G['riichi_after_rel0']]),'score transfer mismatch')
 req(np.all(np.isfinite(X)),'feature nonfinite')
 # X includes only selected legal action features; unselected rows receive no teacher.
 # -99 is the frozen inapplicable sentinel; imputation and scaling fit per training fold.
 X=X.astype(np.float64);X[X==-99]=np.nan
 emit('selected_join',{'rows':len(ids),'matches':len(np.unique(groups)),'fold_counts':{int(f):int(len(np.unique(groups[folds==f]))) for f in np.unique(folds)},'label_join_mismatch':0,'scope':'observed selected actions only; Y08 omitted pending teacher registry'})
 # Exploratory plumbing only: no promotion, ranking claims, feature selection, or full model certification.
 pred=np.full((len(ids),5),np.nan);ev=np.full(len(ids),np.nan);direct=np.full(len(ids),np.nan);risk=np.full(len(ids),np.nan);rpred=np.full((len(ids),4),np.nan);baseline=np.full((len(ids),5),np.nan)
 req(len(np.unique(folds))>=2,'too few frozen folds')
 for f in sorted(np.unique(folds)):
  tr=folds!=f;te=~tr;req(not set(groups[tr])&set(groups[te]),'group leak')
  req(set(np.unique(cls[tr]))==set(range(5)) and set(np.unique(rank[tr]))==set(range(1,5)) and set(np.unique(imm[tr]))=={0,1},'training fold class support')
  model=pipe(LogisticRegression(C=0.01,max_iter=1000));model.fit(X[tr],cls[tr]);req(list(model[-1].classes_)==list(range(5)),'class order');pred[te]=model.predict_proba(X[te])
  baseline[te]=np.bincount(cls[tr],minlength=5)/tr.sum()
  means=[]
  for c in range(5):
   ix=tr&(cls==c);m=pipe(Ridge(alpha=100));m.fit(X[ix],net[ix]);means.append(m.predict(X[te]))
  ev[te]=np.sum(pred[te]*np.column_stack(means),axis=1)
  m=pipe(Ridge(alpha=100));m.fit(X[tr],net[tr]);direct[te]=m.predict(X[te])
  m=pipe(LogisticRegression(C=0.01,max_iter=1000));m.fit(X[tr],imm[tr]);risk[te]=m.predict_proba(X[te])[:,1]
  m=pipe(LogisticRegression(C=0.01,max_iter=1000));m.fit(X[tr],rank[tr]);rpred[te]=m.predict_proba(X[te])
 req(all(np.isfinite(z).all() for z in (pred,ev,direct,risk,rpred,baseline)),'incomplete OOF')
 req(np.max(np.abs(pred.sum(1)-1))<1e-9 and np.max(np.abs(rpred.sum(1)-1))<1e-9,'invalid probability')
 emit('OOF_TRANSPORT_SMOKE_PASS',{'matches':10,'rows':len(ids),'folds':len(np.unique(folds)),'models':['multinomial logistic','conditional ridge','direct ridge','immediate logistic','rank logistic'],'frequency_logloss':float(log_loss(cls,baseline,labels=list(range(5)))),'logistic_logloss':float(log_loss(cls,pred,labels=list(range(5)))),'ev_rmse':float(np.sqrt(np.mean((ev-net)**2))),'direct_rmse':float(np.sqrt(np.mean((direct-net)**2))),'immediate_brier':float(np.mean((risk-imm)**2)),'fourth_brier':float(np.mean((rpred[:,3]-(rank==4))**2)),'scope':'ten-match grouped development plumbing only; no full semantic gate, Y08, model coefficients, holdout, causal or production claim'})
if __name__=='__main__':main()
