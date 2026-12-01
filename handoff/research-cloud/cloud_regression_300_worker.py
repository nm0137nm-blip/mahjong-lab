"""100-game cloud-only research checkpoint, not final semantic/model certification.
Four fixed sequential replays, all retained in one ephemeral runner. No row/model export.
"""
import os,sys,pathlib,json,hashlib,collections
import numpy as np
P=pathlib.Path('/tmp/mlab_feature_v3');sys.path[:0]=[str(P),'/mnt/data/mahjong_allseat_dev']
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression,Ridge
from sklearn.metrics import log_loss
import extract_candidates as e
import join_candidate_v5 as j
import join_selected_v5 as selected
import observed_outcome as observed
import independent_score_v5 as indscore
START=int(os.environ['BLOCK_START']);req_start=START in (1,101,201)
if not req_start:raise ValueError('fixed block')
BATCHES=[(i,i+24) for i in range(START,START+100,25)]
EXPECTED_REGISTRY='e49ea2c2fef6996d37fbe82f42bf06f7fd14a56a7a0b1257af7aae26d3acaebc'
def req(b,msg):
 if not b:raise ValueError(msg)
def emit(stage,info):
 print('RESEARCH100 '+stage+' '+json.dumps(info,sort_keys=True,default=int),flush=True)
def digest_json(x):
 return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def sampled_audits():
 for name,old,new,receipt,counts in [
  ('independent_shape_v5.py','rng.choice(len(files),36,replace=False)','rng.choice(len(files),4,replace=False)','independent_shape_v5_audit.json',('candidate_checks','ukeire_checks','wait_checks')),
  ('audit_candidate_public_v5.py','rng.choice(len(files),48,replace=False)','rng.choice(len(files),4,replace=False)','audit_candidate_public_v5.json',('normalized_candidates','opponent_candidate_checks','physical_checks'))]:
  src=(P/name).read_text();req(src.count(old)==1,'sampling source changed');src=src.replace(old,new)
  if name.startswith('independent_shape'):
   old='rng.choice(len(a),8,replace=False)'
  else:old='rng.choice(len(a),5,replace=False)'
  req(src.count(old)==1,'row sampling source changed');src=src.replace(old,'rng.choice(len(a),25,replace=False)')
  exec(compile(src,str(P/name),'exec'),{'__file__':str(P/name),'__name__':'__main__'})
  raw=json.loads((P/receipt).read_text());d=raw.get('stats',raw)
  req(all(d.get(k,0)>0 for k in counts),'empty independent sample')
  mism=sum(v for k,v in d.items() if 'mismatch' in k)
  emit(name,{'checks':{k:d[k] for k in counts},'mismatch':mism})
  req(mism==0,'independent sample mismatch')
 indscore.run(nfiles=4,nmatches=6,step=12)
 d=json.loads((P/'independent_score_v5_audit.json').read_text())
 req(d.get('matches')==24 and d.get('checks',0)>0 and d.get('ron',0)>0 and d.get('tsumo',0)>0,'empty score sample')
 emit('independent_score',{'matches':d['matches'],'checks':d['checks'],'ron':d['ron'],'tsumo':d['tsumo'],'mismatch':d.get('mismatch',0)})
 req(d.get('mismatch',0)==0,'independent score mismatch')
def pipe(est):
 return make_pipeline(SimpleImputer(strategy='median',add_indicator=True,keep_empty_features=True),StandardScaler(),est)
def read_batch(first,last):
 stem=f'cloud_initial_{first:04d}_{last:04d}'
 p=e.OUT/(stem+'.npz')
 r=json.loads((P/'audit_all_candidates_v6'/(stem+'.json')).read_text())
 req(r['matches']==last-first+1 and r['columns']==637 and r['mismatch']==0 and r['decisions']==r['selected_checks'],'candidate equality gate')
 ids,X=selected.build(stem)
 with np.load(p,allow_pickle=False) as z:a=z['rows']
 with np.load(P/'observed_outcome'/(stem+'.npz'),allow_pickle=False) as z:Y=z['values'];yids=z['ids']
 F={k:i for i,k in enumerate(e.COLS)};G={k:i for i,k in enumerate(observed.COLS)}
 req(np.array_equal(ids,a[:,[F[k] for k in ['group','fold','seat','hand_index','event_index']]]) and np.array_equal(ids,yids),'row identity disagreement')
 req(X.shape==(len(ids),637) and Y.shape==(len(ids),52) and len(ids)==r['decisions'],'row shape')
 req(len(np.unique(ids[:,[0,2,3,4]],axis=0))==len(ids),'duplicate decision')
 groups=ids[:,0];folds=ids[:,1]
 req(set(map(int,np.unique(groups)))==set(range(first,last+1)),'development identity')
 req(all(np.all(folds[groups==i]==e.FOLD['initial',int(i)]) for i in np.unique(groups)),'frozen fold discrepancy')
 cls=a[:,F['y']];net=a[:,F['net']];imm=a[:,F['immediate']];rank=a[:,F['final_rank']]
 for v,k in [(cls,'terminal_type'),(net,'net_rel0'),(imm,'immediate'),(rank,'actual_final_rank')]:
  req(np.array_equal(v,Y[:,G[k]]),'observed target mismatch')
 req(np.array_equal(rank,Y[:,G['final_rank_rel0']]),'rank mismatch')
 req(np.array_equal(net,Y[:,G['settlement_rel0']]-Y[:,G['riichi_after_rel0']]),'score transfer mismatch')
 req(np.all(np.isfinite(X)),'feature nonfinite')
 emit('batch_gate',{'matches':r['matches'],'decisions':r['decisions'],'ordinary':r['ordinary'],'reach':r['reach'],'mismatch':0})
 return ids,X.astype(np.float32),np.column_stack([cls,net,imm,rank,a[:,F['turn']]]),r
def metrics(cls,net,imm,rank,pred,ev,direct,risk,rpred):
 return {'logloss':float(log_loss(cls,pred,labels=list(range(5)))),'brier':float(np.mean(np.sum((pred-np.eye(5)[cls])**2,axis=1))),'ev_rmse':float(np.sqrt(np.mean((ev-net)**2))),'ev_bias':float(np.mean(ev-net)),'direct_rmse':float(np.sqrt(np.mean((direct-net)**2))),'immediate_brier':float(np.mean((risk-imm)**2)),'fourth_brier':float(np.mean((rpred[:,3]-(rank==4))**2))}
def run_cv(name,X,cls,net,imm,rank,turn,groups,folds):
 n=len(cls);pred=np.full((n,5),np.nan);ev=np.full(n,np.nan);direct=np.full(n,np.nan);risk=np.full(n,np.nan);rpred=np.full((n,4),np.nan)
 for f in range(5):
  tr=folds!=f;te=~tr
  req(te.any() and tr.any() and not set(groups[tr])&set(groups[te]),'group leak or empty fold')
  req(set(np.unique(cls[tr]))==set(range(5)) and set(np.unique(rank[tr]))==set(range(1,5)) and set(np.unique(imm[tr]))=={0,1},'training fold class support')
  if name=='frequency':
   pred[te]=np.bincount(cls[tr],minlength=5)/tr.sum();ev[te]=direct[te]=np.mean(net[tr]);risk[te]=np.mean(imm[tr]);rpred[te]=np.bincount(rank[tr],minlength=5)[1:]/tr.sum()
  else:
   # All imputers/scalers are trained only on the training subset, never on held-out folds.
   model=pipe(LogisticRegression(C=0.01,max_iter=1000));model.fit(X[tr],cls[tr]);req(list(model[-1].classes_)==list(range(5)),'class order');pred[te]=model.predict_proba(X[te])
   means=[]
   for c in range(5):
    ix=tr&(cls==c);m=pipe(Ridge(alpha=100));m.fit(X[ix],net[ix]);means.append(m.predict(X[te]))
   ev[te]=np.sum(pred[te]*np.column_stack(means),axis=1)
   m=pipe(Ridge(alpha=100));m.fit(X[tr],net[tr]);direct[te]=m.predict(X[te])
   m=pipe(LogisticRegression(C=0.01,max_iter=1000));m.fit(X[tr],imm[tr]);risk[te]=m.predict_proba(X[te])[:,1]
   m=pipe(LogisticRegression(C=0.01,max_iter=1000));m.fit(X[tr],rank[tr]);req(list(m[-1].classes_)==list(range(1,5)),'rank order');rpred[te]=m.predict_proba(X[te])
  emit('fold_complete',{'model':name,'fold':f,'train_matches':len(np.unique(groups[tr])),'test_matches':len(np.unique(groups[te])),'test_rows':int(te.sum())})
 req(all(np.isfinite(z).all() for z in (pred,ev,direct,risk,rpred)),'incomplete OOF')
 req(np.max(np.abs(pred.sum(1)-1))<1e-6 and np.max(np.abs(rpred.sum(1)-1))<1e-6,'invalid probability')
 out=metrics(cls,net,imm,rank,pred,ev,direct,risk,rpred)
 # Resampling unit is the entire half-game. Weighted pooled row bias; not iid intervals.
 u=np.unique(groups);sums=np.array([np.sum((ev-net)[groups==g]) for g in u]);counts=np.array([np.sum(groups==g) for g in u]);rng=np.random.default_rng(6001);draw=rng.integers(0,len(u),size=(2000,len(u)));bias=sums[draw].sum(1)/counts[draw].sum(1);out['ev_bias_cluster95']=list(map(float,np.quantile(bias,[.025,.975])))
 by=[]
 for t in sorted(np.unique(turn)):
  ix=turn==t;ng=len(np.unique(groups[ix]))
  if ng<20 or ix.sum()<200:continue
  by.append({'turn':int(t),'matches':ng,'rows':int(ix.sum()),'ev_bias':float(np.mean(ev[ix]-net[ix])),'immediate_observed':float(np.mean(imm[ix])),'immediate_predicted':float(np.mean(risk[ix])),'fourth_observed':float(np.mean(rank[ix]==4)),'fourth_predicted':float(np.mean(rpred[ix,3]))})
 emit('model_result',{'model':name,'feature_columns':X.shape[1] if name!='frequency' else 0,'metrics':out,'turns_supported':by})
 return out
def main():
 xcols=list(j.COLS);ycols=list(observed.COLS)
 req(len(xcols)==len(set(xcols))==637 and len(ycols)==len(set(ycols))==52,'schema count mismatch')
 req(digest_json({'X':xcols,'Y':ycols})==EXPECTED_REGISTRY,'registry digest')
 req(not set(xcols)&(set(ycols)|{'group','fold','seat','hand_index','event_index','seed','y','net','immediate','final_rank'}),'metadata or target in registry')
 req(len(list(e.OUT.glob('*.npz')))==4,'unexpected archive count')
 sampled_audits()
 I=[];A=[];L=[];tot=collections.Counter()
 for lo,hi in BATCHES:
  ids,X,labels,r=read_batch(lo,hi);I.append(ids);A.append(X);L.append(labels)
  for k in ('matches','decisions','ordinary','reach'):tot[k]+=r[k]
 ids=np.concatenate(I);X=np.concatenate(A);label=np.concatenate(L);del I,A,L
 groups=ids[:,0];folds=ids[:,1];cls,net,imm,rank,turn=label.T
 cls=cls.astype(int);rank=rank.astype(int)
 req(set(groups)==set(range(START,START+100)) and len(np.unique(ids[:,[0,2,3,4]],axis=0))==len(ids) and tot['matches']==100 and tot['decisions']==len(ids),'global coverage')
 req(set(np.unique(cls))==set(range(5)) and set(np.unique(rank))==set(range(1,5)) and set(np.unique(imm))=={0,1},'global target support')
 # Baseline features selected by prior contract, not outcomes. Full joined registry is an
 # exploratory diagnostic, not certified model allowlist; no deployment or final holdout.
 basic=['common_round','common_turn','common_remaining','common_dealer','common_honba','common_kyotaku','common_score','common_rank','common_top_gap','common_last_gap','common_closed','common_melds','common_riichi_count','shape_shanten','shape_ukeire','shape_ukeire_types','is_reach','is_tsumogiri','tile_rank_group','self_yakuhai_value','phys_total_dora_post','norm_riichi_common_safe_count']+[f'norm_opp{k}_{v}' for k in range(3) for v in ('genbutsu','suji_lower','suji_upper','wall_lower','wall_upper','safe_count')]
 req(set(basic)<=set(xcols),'basic feature registry')
 X[X==-99]=np.nan
 emit('all_batches_gate',{'counts':dict(tot),'columns':637,'fold_matches':{int(f):int(len(np.unique(groups[folds==f]))) for f in range(5)},'labels':'Y01-07 and Y09 only; Y08 not fitted','scope':'sampled audit only, full semantics and causal inference pending'})
 # Fixed basic-feature map, with separate missingness indicators. No data-dependent
 # preprocessing in workers. Train-only centering/scaling is performed from sums.
 basic_x=X[:,[xcols.index(k) for k in basic]].astype(np.float64)
 missing=np.isnan(basic_x);basic_x[missing]=0
 Z=np.column_stack([np.ones(len(ids)),basic_x,missing.astype(float)])
 # Export only pooled moments per frozen fold, never rows, IDs, predictions or model.
 # Minimum support protects small fold cells; no class-specific cross-products.
 p=Z.shape[1];mom=[]
 for f in range(5):
  ix=folds==f;ng=len(np.unique(groups[ix]));req(ng>=10 and ix.sum()>=1000,'aggregate support insufficient')
  z=Z[ix];t=np.column_stack([net[ix],np.eye(5)[cls[ix]],imm[ix],(rank[ix]==4).astype(float)])
  mom.append({'fold':f,'matches':ng,'rows':int(ix.sum()),'gram':(z.T@z).tolist(),'cross':(z.T@t).tolist(),'target_ss':np.sum(t*t,axis=0).tolist()})
 out={'schema':'cloud-fold-moments-basic-v1','block':START,'registry':EXPECTED_REGISTRY,'features':basic,'counts':dict(tot),'folds':mom,'scope':'synthetic S42 dev only; no row/ID, no coefficients, no class-specific cells, pooled linear regression feasibility only'}
 pathlib.Path('aggregate-only').mkdir(exist_ok=True)
 pathlib.Path('aggregate-only/moments.json').write_text(json.dumps(out,separators=(',',':')))
 emit('BLOCK_PASS',{'block':START,'counts':dict(tot),'dimension':p,'scope':out['scope']})
if __name__=='__main__':main()
