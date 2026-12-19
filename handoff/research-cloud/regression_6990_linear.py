"""Pooled linear regression from frozen 6990 fold moments; no row-level data.
Nested group-fold tuning and held-out error evaluation; not calibrated probability
models, not exact logistic or nonlinear regression, not a causal estimate.
"""
import pathlib,json,hashlib,os,sys,collections
import numpy as np
P=pathlib.Path('/tmp/mlab_feature_v3')
sys.path[:0]=[str(P),'/mnt/data/mahjong_allseat_dev']
import join_candidate_v5 as j
import observed_outcome as observed
N=1275
REG='e49ea2c2fef6996d37fbe82f42bf06f7fd14a56a7a0b1257af7aae26d3acaebc'
TOTAL={'matches':6990,'decisions':3205698,'ordinary':35435373,'reach':230946}
TARGETS=['net']+[f'class_{k}' for k in range(5)]+[f'net_times_class_{k}' for k in range(5)]+['immediate']+[f'rank_{k}' for k in range(1,5)]+[f'net_rel{k}' for k in range(1,4)]
K=len(TARGETS)
def req(b,msg):
 if not b:raise ValueError(msg)
def emit(stage,d):
 print('LINEAR6990 '+stage+' '+json.dumps(d,sort_keys=True,allow_nan=False),flush=True)
def load():
 p=pathlib.Path('/tmp/pooled-input');r=json.loads((p/'receipt.json').read_text())
 req(r['schema']=='compute6990-pooled-linear-v1' and r['registry']==REG and r['dimension']==N and r['targets']==TARGETS and r['counts']==TOTAL,'receipt')
 req(len(r['blocks'])==48 and len({x['block'] for x in r['blocks']})==48,'block coverage')
 tot=collections.Counter()
 for x in r['blocks']:tot.update(x['counts'])
 req(dict(tot)==TOTAL,'block totals')
 m=p/'moments.npz';req(m.stat().st_size<40*1024*1024 and hashlib.sha256(m.read_bytes()).hexdigest()==r['momentsSha256'],'inner hash')
 with np.load(m,allow_pickle=False) as z:
  req(set(z.files)=={'gram_upper','cross','target_ss','counts'},'arrays')
  g,c,s,n=(z[k] for k in ('gram_upper','cross','target_ss','counts'))
 req(g.shape==(5,N*(N+1)//2) and c.shape==(5,N,K) and s.shape==(5,K) and n.shape==(5,2),'dimensions')
 req(np.isfinite(g).all() and np.isfinite(c).all() and np.isfinite(s).all() and np.issubdtype(n.dtype,np.integer),'finite')
 req(n.tolist()==r['fold_counts'] and n[:,0].tolist()==[1398]*5 and n[:,1].sum()==TOTAL['decisions'],'fold counts')
 G=np.zeros((5,N,N));a,b=np.triu_indices(N);G[:,a,b]=g;G[:,b,a]=g
 req(np.array_equal(G[:,0,0],n[:,1]),'intercept')
 req(np.allclose(c[:,0,1:6].sum(1),n[:,1]) and np.allclose(c[:,0,12:16].sum(1),n[:,1]),'target conservation')
 req(np.allclose(c[:,:,6:11].sum(2),c[:,:,0],rtol=1e-10,atol=.1),'net conservation')
 x=list(j.COLS);y=list(observed.COLS)
 req(len(x)==len(set(x))==637 and len(y)==len(set(y))==52,'registry')
 req(hashlib.sha256(json.dumps({'X':x,'Y':y},sort_keys=True,separators=(',',':')).encode()).hexdigest()==REG,'registry digest')
 emit('INPUT_PASS',{'counts':TOTAL,'fold_counts':n.tolist(),'moments_sha256':r['momentsSha256']})
 return G,c,s,n,x
def subset(G,C,idx):
 return G[:,idx][:,:,idx],C[:,idx]
def fit(g,c,alpha):
 # Center and scale from training moments only. Intercept unpenalized.
 n=g[0,0];mu=g[0,1:]/n
 v=np.diag(g)[1:]/n-mu**2
 active=np.flatnonzero(v>np.maximum(1e-12,1e-12*np.diag(g)[1:]/n))
 sd=np.sqrt(v[active]);ix=active+1
 a=(g[np.ix_(ix,ix)]-n*np.outer(mu[active],mu[active]))/np.outer(sd,sd)
 d=(c[ix]-mu[active,None]*c[0])/sd[:,None]
 a=(a+a.T)*.5
 q=np.linalg.solve(a+alpha*np.eye(len(ix)),d)
 b=np.zeros_like(c);b[ix]=q/sd[:,None];b[0]=c[0]/n-mu@b[1:]
 req(np.isfinite(b).all(),'finite coefficients')
 return b,len(ix)
def loss(g,c,s,b):
 e=s-2*np.sum(c*b,axis=0)+np.sum(b*(g@b),axis=0)
 req(np.all(e>=-np.maximum(1e-5,np.abs(s)*1e-9)),'negative SSE')
 return np.maximum(e,0)
def metrics(e,n,bias):
 return {'direct_ev_rmse':float(np.sqrt(e[0]/n)),'direct_ev_bias':float(bias[0]/n),'outcome_raw_score_mse_sum':float(e[1:6].sum()/n),'outcome_net_contribution_rmse':dict(zip(TARGETS[6:11],map(float,np.sqrt(e[6:11]/n)))),'immediate_raw_score_mse':float(e[11]/n),'fourth_raw_score_mse':float(e[15]/n),'opponent_net_rmse':dict(zip(TARGETS[16:],map(float,np.sqrt(e[16:]/n))))}
def main():
 G,C,S,n,x=load()
 basic=['common_round','common_turn','common_remaining','common_dealer','common_honba','common_kyotaku','common_score','common_rank','common_top_gap','common_last_gap','common_closed','common_melds','common_riichi_count','shape_shanten','shape_ukeire','shape_ukeire_types','is_reach','is_tsumogiri','tile_rank_group','self_yakuhai_value','phys_total_dora_post','norm_riichi_common_safe_count']+[f'norm_opp{k}_{v}' for k in range(3) for v in ('genbutsu','suji_lower','suji_upper','wall_lower','wall_upper','safe_count')]
 req(len(basic)==40 and set(basic)<=set(x),'basic40 schema')
 models={'intercept':[0],'basic40':[0]+[1+x.index(k) for k in basic]+[638+x.index(k) for k in basic],'full637':list(range(N))}
 alphas=[100.,1000.,10000.,100000.]
 results={}
 for name,idx in models.items():
  g,c=subset(G,C,idx);total_g=g.sum(0);total_c=c.sum(0);err=np.zeros(K);bias=np.zeros(K);fold_reports=[]
  for f in range(5):
   train_g=total_g-g[f];train_c=total_c-c[f]
   if name=='intercept':
    b=train_c/train_g[0,0];chosen=None;active=0
   else:
    scores=np.zeros(len(alphas));m=0
    for inner in range(5):
     if inner==f:continue
     ig=train_g-g[inner];ic=train_c-c[inner]
     for a,alpha in enumerate(alphas):
      b,_=fit(ig,ic,alpha);scores[a]+=loss(g[inner],c[inner],S[inner],b)[0]
     m+=n[inner,1]
    chosen=alphas[int(np.argmin(scores/m))]
    b,active=fit(train_g,train_c,chosen)
   e=loss(g[f],c[f],S[f],b);bi=g[f][0]@b-c[f,0]
   err+=e;bias+=bi
   d={'model':name,'fold':f,'test_matches':int(n[f,0]),'test_rows':int(n[f,1]),'alpha_selected_by_inner_ev_mse':chosen,'active_encoded_features':active,'metrics':metrics(e,n[f,1],bi)}
   fold_reports.append(d);emit('FOLD_PASS',d)
  results[name]={'feature_count':(len(idx)-1)//2,'metrics':metrics(err,n[:,1].sum(),bias),'folds':fold_reports}
  emit('MODEL_PASS',{'model':name,'metrics':results[name]['metrics']})
 result={'schema':'linear6990-nested-oof-v1','counts':TOTAL,'registry':REG,'models':results,'scope':'selected-action linear raw-score regressions; nested EV-based penalty choice, no calibrated class probabilities, exact multinomial, conditional mean, Y08, nonlinear model, row-wise calibration, causal validity, or final independent audit'}
 out=pathlib.Path('linear-report');out.mkdir(exist_ok=False)
 (out/'report.json').write_text(json.dumps(result,sort_keys=True,indent=2,allow_nan=False))
 emit('REGRESSION_PASS',{'counts':TOTAL,'models':{k:v['metrics'] for k,v in results.items()},'scope':result['scope']})
if __name__=='__main__':main()
